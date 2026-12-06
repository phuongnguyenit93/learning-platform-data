# What Token Rotation Is

> **Chapter:** Rotation  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Understand **token rotation** as the controlled lifecycle replacement of credentials; distinguish **refresh token rotation**, issuing a **new access token**, token revocation, expiration, and key/Client secret rotation. Be able to design a secure refresh flow with **opaque tokens**, token families, reuse detection, atomic transactions, multi-device setups, concurrency, introspection, caching, and incident handling.

## 1. What is token rotation?

**Token rotation** is a mechanism for **replacing a token with a new token** according to a predefined event or policy. In OAuth 2.0, the most important context is usually **refresh token rotation**: when a Client uses a valid refresh token to request a new access token, the Authorization Server (AS) may issue the **next refresh token** and **invalidate the refresh token that was just used**.

Illustrative example:

~~~text
Ban đầu:
  Access token:  AT-1  (hạn dùng 15 phút)
  Refresh token: RT-1  (đang hợp lệ)

Client refresh thành công bằng RT-1:
  Nhận access token mới:  AT-2
  Nhận refresh token mới: RT-2

AS cập nhật:
  RT-1 -> used / invalidated
  RT-2 -> active

Lần refresh kế tiếp:
  Client phải dùng RT-2, không dùng RT-1.
~~~

This mechanism **reduces the ability of an attacker to continue using a stolen refresh token without being detected**. When an old refresh token reappears after already having been used, the AS can recognize the sign of **replay/reuse** and apply a policy to invalidate the token family.

Key points to remember:

- **Rotation is not token encryption** and does not by itself turn a token into a proof-of-possession token.
- **Rotation is not synonymous with expiration**: a token can be invalidated **before expiration** once it has been replaced.
- **Rotation does not automatically imply revoking all old access tokens**: the lifecycle policies of access tokens and refresh tokens must be distinguished.
- **Not every API request has to rotate tokens**. Refresh tokens typically rotate when used at the token endpoint; API requests to a Resource Server use an access token to access resources.
- **Not every OAuth flow has a refresh token**. In client_credentials, the Client can usually request a new access token using appropriate Client authentication without needing a refresh token.

### 1.1. Why is the rotation topic important for opaque tokens?

In this module, an opaque access token is usually an unpredictable string that the Resource Server (RS) does not decode on its own. The AS holds the **active, client, scope, audience, expiration, revocation** state in a trusted store, and the RS checks it via **introspection**.

Similarly, a refresh token can be an **opaque reference credential** linked by the AS to a grant/token family. Precisely because the AS holds centralized state, the system can:

1. Know which refresh token is the **current version**.
2. Mark old tokens as **used**.
3. Detect when an old token **is presented again**.
4. Invalidate a token family when replay is suspected.
5. Record the event without storing raw tokens in logs.
6. Return the appropriate state to the Client and RS according to the OAuth contract.

**Important:** do not use the fact that a token has an opaque format as an excuse to skip anti-replay protection. A very hard-to-guess random string **can still be stolen and reused**.

## 2. Distinguishing easily confused terms

| Term | Meaning | Where is it usually applied? |
|---|---|---|
| **Refresh token rotation** | On each valid refresh, issue the next refresh token and invalidate the refresh token just used | AS token endpoint |
| **Access token renewal** | Issue a new access token when the old token is near expiration/expired | AS and OAuth Client |
| **Access token replacement** | Replace an old access token with a new token per policy; may be accompanied by revoking the old token | AS and RS |
| **Token revocation** | Proactively render a credential invalid before expiration | AS revocation endpoint/state |
| **Token expiration** | Token automatically expires at a point in time | AS/RS |
| **Token family** | Chain/generations of refresh tokens belonging to the same grant or rotation relationship | AS state store |
| **Token reuse / replay** | Re-presenting a credential that has already been used, consumed, or invalidated | AS / defense system |
| **Grant termination** | Cancel or invalidate an authorization grant | AS; can affect multiple tokens |
| **Client secret rotation** | Replace the OAuth Client authentication credential | Client registry/AS |
| **Signing key rotation** | Replace the key used to sign/verify a JWT or assertion | AS/RS/Client depending on profile |
| **Introspection cache rotation/invalidation** | Refresh or invalidate the RS metadata cache | Resource Server |

**"Rotation" always needs to specify the object being rotated.** Changing a JWT key does not mean refresh token rotation; an access token expiring on its own does not prove that a refresh token was replaced.

### 2.1. Does issuing a new token automatically invalidate the old token?

**No general conclusion can be drawn.**

Example when a Client uses a valid refresh token:

~~~text
Trước refresh:
  Access token A: active, exp=09:15
  Refresh token R1: active

Sau refresh lúc 09:10:
  Access token B: active, exp=09:25
  Refresh token R2: active
  Refresh token R1: invalidated

Access token A:
  Có thể tiếp tục active đến 09:15
  HOẶC bị AS thu hồi theo chính sách riêng.
~~~

Refresh token R1 being invalidated due to rotation **does not automatically force** access token A to become invalid. If the product needs "only one current access token", that is a **separate access token/session policy** and can affect in-flight requests, introspection caches, and availability.

### 2.2. Rotation and expiration are two different layers

A refresh token may still be before expiration yet have already been successfully used; in that case it **is no longer the current version**.

~~~text
R1 issued_at  = 09:00
R1 expires_at = 17:00

09:10: Client dùng R1 để đổi lấy R2.
09:10: R1 chuyển sang USED/INVALID.

09:11: Bên khác trình lại R1.
       Dù chưa tới 17:00, R1 KHÔNG được đổi token lần nữa.
~~~

The condition **now < exp** is necessary but **not sufficient** for refresh token rotation.

## 3. Participating components and responsibilities

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"HTTPS POST refresh_token grant"| A["Authorization Server"]
    A -->|"Đọc và cập nhật token family"| S[("Token State Store")]
    A -->|"AT mới và RT kế tiếp"| C
    C -->|"HTTPS + access token"| R["Resource Server"]
    R -->|"Introspection có caller authentication"| A
    A -->|"active, exp, scope, aud"| R
~~~

| Component | Responsibility |
|---|---|
| **OAuth Client** | Keep the refresh token safe, call refresh at the right time, replace the stored token atomically, avoid concurrent refreshes |
| **Authorization Server** | Authenticate Client/grant, check refresh token, rotate atomically, control family and reuse detection |
| **Token store** | Store current generation, consumed/revoked state, expiry, scope, audience, version, and anti-replay data |
| **Resource Server** | Accept only access tokens with the right audience/scope; introspect, respect exp and revocation |
| **Introspection cache** | Reduce AS load without extending token validity and without ignoring new state per SLO |
| **Security/operations** | Monitor reuse, investigate credential theft, adjust retention, handle incidents |

Refresh tokens **should not be sent to the Resource API**. The Resource Server uses the access token to make authorization decisions. Having the Client rotate the refresh token belongs to the **Client–AS** interaction; it must not be understood that the RS receives a refresh token and issues a new access token itself.

## 4. Basic refresh token rotation flow

Suppose a confidential Client has received access token AT-1 and refresh token RT-1 after a valid OAuth grant.

### 4.1. Successful sequence

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token Family Store
    participant R as Resource Server

    Note over C,S: R1 là refresh token hiện hành
    C->>A: POST /token: grant_type=refresh_token, refresh_token=R1
    A->>A: Xác thực Client theo đăng ký, kiểm tra grant
    A->>S: Tra R1 và khóa/kiểm tra phiên bản family
    S-->>A: R1 ACTIVE, chưa hết hạn, đúng Client
    A->>A: Kiểm tra scope/audience/policy và sinh AT-2, R2
    A->>S: Transaction: R1 USED, R2 ACTIVE, current=R2
    S-->>A: Commit thành công
    A-->>C: access_token=AT-2, refresh_token=R2, expires_in
    C->>C: Lưu R2 an toàn, ngừng sử dụng R1
    C->>R: Authorization Bearer AT-2
    R->>A: Introspection AT-2
    A-->>R: active, exp, aud, scope
    R->>R: Kiểm tra token và quyền tài nguyên
~~~

This is an illustrative model. Implementation details may differ regarding grant, Client authentication, sender-constraining, transactions, and response formatting. **The invariant is that R1 must not continue to issue additional tokens after a valid consumption**, unless the system uses a controlled exception profile with equivalent replay protection.

### 4.2. HTTP example at the token endpoint

Request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=RT1_PLACEHOLDER
~~~

Illustrative successful response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT2_OPAQUE_REFERENCE_EXAMPLE",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "RT2_OPAQUE_REFERENCE_EXAMPLE"
}
~~~

**Do not log raw values** of access_token or refresh_token. The values in the example are placeholders only.

According to OAuth 2.0, a successful refresh response may contain a new refresh token; **if the AS issues a new refresh token, the Client must discard the old token and replace it with the new token** per [RFC 6749, section 6](https://www.rfc-editor.org/rfc/rfc6749#section-6). With **refresh token rotation**, issuing R2 and invalidating R1 is the core behavior.

### 4.3. Why is an atomic update needed?

If the AS executes separate discrete steps:

~~~text
1. Kiểm tra R1 active.
2. Cấp R2, trả Client.
3. Sau đó mới đánh dấu R1 used.
~~~

then a second request could reuse R1 while step 3 has not yet completed, resulting in **two token branches that can both be valid**.

The flow needs a transaction boundary:

~~~text
Nếu R1 vẫn là phiên bản active/hiện hành
    -> chuyển R1 thành used
    -> tạo R2 active
    -> chuyển current generation sang R2
    -> commit tất cả
Ngược lại
    -> không phát token dựa trên R1
~~~

**Only return a success response after the state has been consistently committed.**

## 5. What is a token family?

A **token family** is a structure that manages successive refresh token versions belonging to the same authorization grant relationship or rotation chain.

~~~text
Grant G-42 / token family F-42

RT-1 (USED) --> RT-2 (USED) --> RT-3 (ACTIVE)
  g=1             g=2             g=3

Access token cấp qua các lượt:
  AT-1            AT-2            AT-3
~~~

The AS can store:

~~~yaml
refresh_token_family:
  family_id: "F-42"
  client_id: "order-web"
  grant_id: "G-42"
  subject: "user-42"
  allowed_audiences: ["orders-api"]
  allowed_scopes: ["orders:read"]
  current_generation: 3
  current_token_lookup_key: "<HMAC_OF_RT3>"
  status: "active"
  created_at: "2030-01-01T09:00:00Z"
  absolute_expires_at: "2030-02-01T09:00:00Z"
  inactivity_expires_at: "2030-01-08T09:10:00Z"

refresh_token_records:
  - generation: 1
    state: "used"
  - generation: 2
    state: "used"
  - generation: 3
    state: "active"
~~~

This is a **reference schema**, not a mandatory RFC schema. An AS may use a structure with fewer or more fields, but it must satisfy the rotation guarantees.

### 5.1. Why not store only the current refresh token?

If the AS completely deletes RT-1 as soon as it issues RT-2 and leaves no trace, a re-presentation of RT-1 may only appear as **token not found**. The AS will not necessarily know that it is **reuse of a token belonging to an active family**.

To detect replay, it is usually necessary to keep a **controlled trace** or some form of **version/family reference/deny state** for an appropriate period of time.

Example:

~~~text
lookup RT-1
   -> record tồn tại, state=used, family=F-42
   -> nhận biết đây là refresh token đã tiêu thụ
   -> xử lý theo chính sách phát hiện reuse
~~~

It is not mandatory to keep the raw token itself. A sufficiently secure **HMAC/digest** lookup key can help identify when an old token is presented again.

### 5.2. Does a family need a single current token?

In a sequential rotation flow, **there should only be one active current refresh token** in the same family at a time, unless the profile has a clearly defined exception.

If a user logs in on a laptop and a phone, there can be **two independent grants/families**, each with one current refresh token.

~~~text
User-42
  Laptop: Family F-L -> RT-L3 ACTIVE
  Phone:  Family F-P -> RT-P8 ACTIVE
~~~

**Do not merge all devices into a single family** unless there is a special need and policy, because rotation on one device would inadvertently cause other devices to lose the ability to refresh.

### 5.3. Managing lineage and generations

Commonly useful fields:

| Field | Purpose |
|---|---|
| **family_id / grant_id** | Group tokens and revocation scope |
| **generation** | Track rotation order |
| **parent_token_id** | Identify predecessor token |
| **state** | active/used/revoked/expired |
| **issued_at / used_at** | Lifecycle history |
| **expires_at** | Credential's own expiration |
| **client_id / subject** | Client and subject binding |
| **scopes / audiences** | Permissions do not expand across refreshes |
| **version / etag** | Protect concurrent updates |
| **replay_detected_at** | Security signal when an old token is reused |

Use safe identifiers and enforce data access controls; do not write raw tokens into events or metrics.

## 6. Lifecycle states and state transitions

A conceptual state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Refresh token phát hành
    Active --> Used: Refresh hợp lệ, cấp token kế tiếp
    Active --> Revoked: Client/AS revoke
    Active --> Expired: Hết hạn
    Used --> ReplayDetected: Token cũ được trình lại
    Used --> Purged: Hết thời gian lưu bằng chứng
    ReplayDetected --> FamilyInvalidated: Chính sách xử lý reuse
    FamilyInvalidated --> [*]
    Revoked --> [*]
    Expired --> [*]
    Purged --> [*]
~~~

**Only the current Active state** is allowed to generate the next token. **Used, Revoked, Expired** must not revert to Active due to an erroneous update operation.

### 6.1. Invariants to preserve

1. **No two successful consumptions of the same refresh token** to produce two independent valid branches.
2. **A used refresh token must not be reused** as an active credential.
3. **Client/grant binding does not change arbitrarily** across generations.
4. **Scope/audience does not exceed the permissions granted** initially and under current policy.
5. **Do not exceed the absolute limit of the grant/family** if policy applies that limit.
6. **Family/token state updates must be atomic**.
7. **Reusing an old token generates a security signal** for the AS to apply the reuse-detection policy.
8. **Do not resurrect a revoked family** due to replication, restore, or lost update.
9. **Do not return a new token** when the rotate transaction fails.

### 6.2. Why is using an old token twice dangerous?

If RT-1 can generate multiple new refresh tokens:

~~~text
               RT-2 -> Client thật
RT-1 --------<
               RT-2-ATTACKER -> Attacker
~~~

The AS has difficulty determining "which branch is legitimate" if both were validly issued. Token rotation needs **single-use enforcement and marking of the current version**, not just generating a new random token string and returning it to the caller.

## 7. Reuse detection: detecting a re-presented refresh token

**Reuse detection** is the most important part of anti-replay refresh token rotation.

### 7.1. Theft scenario

~~~text
09:00  Client giữ RT-1.
09:05  Attacker đánh cắp bản sao RT-1.
09:10  Client dùng RT-1, nhận RT-2; RT-1 -> used.
09:11  Attacker dùng lại RT-1.
09:11  AS phát hiện RT-1 đã được tiêu thụ.
~~~

The AS can determine that **at least one party** is holding an invalid token, but usually **cannot be certain which party is the legitimate Client** if both parties use bearer refresh tokens.

### 7.2. Safe action when reuse is detected

A commonly recommended policy:

~~~text
Reuse RT-1 của family F-42
  -> Reject request dùng RT-1.
  -> Đánh dấu family F-42 compromised/invalidated.
  -> Làm RT-2 (token active hiện hành) không còn dùng để refresh.
  -> Yêu cầu Client thực hiện authorization/grant phù hợp để phục hồi.
  -> Ghi sự kiện an ninh không chứa raw token.
~~~

For public Clients, [RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700) presents refresh token rotation as a way to detect replay; when reuse occurs, the AS typically needs to **invalidate the current refresh token of the family** because it cannot know which party holds the legitimate token.

**Do not just return invalid_grant for RT-1 and leave RT-2 unconditionally active** if the design requires detecting family compromise; doing so could allow an attacker holding the new version to continue refreshing.

### 7.3. What if the attacker uses the token before the Client?

~~~text
09:05  Attacker lấy RT-1 và dùng nó trước.
09:05  AS rotate RT-1 -> RT-2-ATTACKER.
09:06  Client thật thử RT-1.
09:06  AS thấy RT-1 đã USED.
~~~

The AS detects reuse but **cannot conclude that the legitimate Client was the first to use RT-1**. Therefore, the response mechanism usually has to **invalidate the entire family** to block the active branch as well.

This differs from a password being entered wrong multiple times: **an old, previously valid credential being used a second time** is a signal that may be related to replay, though it does not always prove an attack; network errors and concurrency can also cause it.

### 7.4. Does reuse detection prevent every type of theft?

**No.** If an attacker compromises the Client and always grabs the current refresh token before the Client uses it, or steals both the private key/sender proof, rotation may not detect it immediately.

Rotation helps **detect two parties asynchronously using the same token chain**, rather than guaranteeing every compromise case will be detected.

It must be combined with:

- Protecting tokens at the Client and AS.
- TLS, preventing credential logging.
- Least-privilege scope/audience.
- Binding the refresh token to the Client.
- Sender-constrained refresh tokens when supported by the profile.
- Absolute lifetime, inactivity timeout, and revocation.
- Anomaly monitoring, incident response.

## 8. RFC 9700 and requirements for refresh tokens on public Clients

In OAuth 2.0 Security Best Current Practice ([RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)), refresh tokens issued to **public Clients** must be protected against replay by one of the mechanisms such as:

1. **Sender-constrained refresh token:** the token is cryptographically bound to a Client key/instance and the AS verifies proof of possession upon use; or
2. **Refresh token rotation:** the old token is invalidated after use, and the AS tracks token linkage to detect reuse.

This **does not mean every public Client must necessarily be issued a refresh token**. The AS may **not issue a refresh token** if risk or policy does not permit it.

### 8.1. Public Client and client_secret

For browser/mobile apps, a shared secret embedded in the application can be extracted. Therefore, **putting client_secret into an SPA/mobile app does not make the refresh token sender-constrained**.

If the AS issues refresh tokens to a public Client and chooses rotation, Client storage, concurrency, and reuse detection must be designed appropriately.

### 8.2. Do confidential Clients need rotation?

Confidential Clients can use Client authentication and store secrets more securely in a server environment. Refresh tokens can still be stolen via log leaks, SSRF, infrastructure errors, or credential compromise.

**Rotation can still be a good control**, but it must not be interpreted that RFC 9700 mandates every refresh token of every confidential Client must always rotate in every situation. Appropriate replay protection must be profiled and evaluated.

### 8.3. Binding the refresh token to the Client and granted permissions

The AS must verify that the refresh token was issued to the **correct Client/grant**. Upon refresh:

- Do not issue **broader scopes** than the permissions already authorized.
- Do not issue tokens for a **resource/audience violating the grant or policy**.
- Do not ignore a **disabled Client** state or a revoked grant.
- Do not use a valid refresh token of Client A to issue an access token for Client B.

**Rotation changes the credential, not expand permissions.**

## 9. OAuth token endpoint and secure refresh controls

A typical refresh request is:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>

grant_type=refresh_token&refresh_token=<OPAQUE_RT1>
~~~

The AS needs to:

1. Process only over **HTTPS/TLS** with an endpoint verified by the Client.
2. Authenticate the Client **when required** by registration and grant.
3. Limit request-body, parameters, and rate; do not write refresh tokens into URLs/logs.
4. Look up the refresh token via **digest/HMAC** or a secure lookup mechanism.
5. Verify token existence, **refresh_token** type, state, and expiration.
6. Verify **Client/grant binding** and sender constraint if present.
7. Verify **scope, audience/resource**, and current policy.
8. Rotate **atomically** and only return tokens once state has committed.
9. Apply reuse detection if the token is already USED and the family can be identified.
10. Return appropriate OAuth errors without unnecessarily exposing state or raw tokens.

### 9.1. Do not confuse refresh tokens with authorization codes

An authorization code is also a short-lived/single-use credential, but **exchanging a code once** is not refresh token rotation. An authorization code is not used repeatedly to request multiple access tokens over a session lifecycle.

### 9.2. Do not confuse access tokens with refresh tokens

The RS uses the access token for API calls; the token endpoint uses the refresh token to request new tokens. An introspection endpoint may accept **token_type_hint=refresh_token**, but this is only a lookup hint and does not allow the RS to use a refresh token as an access token.

### 9.3. Do not put tokens in the URL query

Wrong:

~~~http
POST /oauth2/token?refresh_token=<SECRET> HTTP/1.1
Host: auth.example.vn
~~~

Query strings are easily logged by reverse proxies, tracing, browser history, and intermediary systems. **TLS does not remove tokens from server-side logs.**

Use **POST form body** per the OAuth grant, with corresponding Client authentication and redaction on every hop.

## 10. Mechanisms for protecting token data at the AS

### 10.1. Store raw tokens or store digests?

A reference design can generate refresh tokens using a CSPRNG, then store a lookup key:

~~~text
raw refresh token (chỉ Client giữ)
           │
           ▼
HMAC(server_lookup_secret, raw_token)
           │
           ▼
refresh_token_lookup_key
           │
           └──> token record + family state
~~~

Storing digests helps reduce the risk of bearer credentials leaking from database dumps or debug queries. However:

- The HMAC key must be protected in a key/secret manager.
- Rotating the HMAC key requires a migration/old-key procedure for unexpired tokens.
- Preventing raw token leaks in **HTTP logs, telemetry, and backups** is still necessary.
- Do not use simple hashing as an excuse to issue low-entropy tokens; refresh tokens still need to be generated unpredictably.

### 10.2. Sample schema

~~~yaml
refresh_token_record:
  lookup_key: "<PROTECTED_DIGEST_RT2>"
  token_class: "refresh_token"
  family_id: "F-42"
  generation: 2
  parent_lookup_key: "<PROTECTED_DIGEST_RT1>"
  client_id: "order-web"
  grant_id: "G-42"
  state: "active"
  issued_at: "2030-01-01T09:10:00Z"
  expires_at: "2030-01-08T09:10:00Z"
  used_at: null
  version: 1

refresh_token_family:
  family_id: "F-42"
  current_generation: 2
  status: "active"
  absolute_expires_at: "2030-02-01T09:00:00Z"
  last_rotated_at: "2030-01-01T09:10:00Z"
~~~

**This is not an OAuth data standard.** The AS can implement it with SQL, Redis, NoSQL, or another state machine; equivalent consistency and security are required.

### 10.3. TTL of USED/tombstone records

If the RT-1 record is deleted immediately upon use, the AS loses the ability to recognize that this token once belonged to family F-42 when it is re-presented.

Therefore, the system can retain **USED/tombstone** records for as long as reuse detection is still needed, at least long enough to cover the risk window set by policy.

**Do not use a 15-minute access token TTL for all refresh-token lineage.** Refresh tokens have longer lifecycles and distinct replay/retention requirements.

## 11. Atomic transactions: avoiding two active branches

### 11.1. SQL pseudocode

A relational design can use a transaction and locks on the family or current token record:

~~~sql
-- PSEUDOCODE: cấu trúc minh họa, không chạy trực tiếp production.
BEGIN;

SELECT family_id, current_lookup_key, current_generation, status
FROM refresh_family
WHERE family_id = :family_id
FOR UPDATE;

SELECT lookup_key, state, client_id, grant_id, expires_at
FROM refresh_token
WHERE lookup_key = :old_lookup_key
FOR UPDATE;

-- Ứng dụng kiểm tra:
-- family.status = 'active'
-- old.state = 'active'
-- old_lookup_key = family.current_lookup_key
-- now < old.expires_at
-- Client/grant/sender proof đúng
--
-- Nếu không đạt, ROLLBACK và xử lý trạng thái tương ứng.

UPDATE refresh_token
SET state = 'used', used_at = :now
WHERE lookup_key = :old_lookup_key
  AND state = 'active';

INSERT INTO refresh_token (
    lookup_key, family_id, generation, state, issued_at, expires_at
) VALUES (
    :new_lookup_key, :family_id, :next_generation, 'active',
    :now, :new_expires_at
);

UPDATE refresh_family
SET current_lookup_key = :new_lookup_key,
    current_generation = :next_generation,
    version = version + 1
WHERE family_id = :family_id
  AND status = 'active';

COMMIT;
~~~

The code only illustrates **which checks/updates need to be in the same transaction**. The schema and all predicates/unique constraints must be completely designed in the actual system. FOR UPDATE alone must not be considered sufficient if family lookup or condition updates are missing.

### 11.2. Compare-and-swap in Redis/NoSQL

A key-value store can use:

- Redis **Lua script** or a safe transaction, holding family/token state and updating atomically within the appropriate scope.
- NoSQL **conditional write** based on version/generation.
- SQL transactions with row locks and uniqueness constraints.

Conceptual logic:

~~~text
CAS family.current_token_digest == digest(R1)
  AND family.status == active
  AND R1.state == active

THEN:
  R1.state := used
  write R2 active
  family.current_token_digest := digest(R2)
  family.generation := generation + 1

ELSE:
  reject and evaluate reuse policy
~~~

**Do not** implement with two separate GET and SET calls when there are concurrent requests. If multiple data regions receive refreshes concurrently, appropriate cross-region transaction/consistency must be guaranteed.

### 11.3. Token response only after commit

If the AS returns R2 before committing R1→used and R2→active, the Client might:

- Receive R2 yet fail to refresh because the state does not exist yet.
- Encounter two active tokens during an interval.
- Lose reuse detection capability because the state update failed.

**Rule:** persist consistent state first, return success response afterwards. When part of the state is asynchronous such as events/audit, the invariant on token usage rights must still be preserved.

## 12. Lost response and retry: the hardest scenario

A very common scenario:

~~~text
1. Client gửi RT-1 để refresh.
2. AS commit rotation RT-1 -> RT-2.
3. AS gửi response chứa AT-2 và RT-2.
4. Mạng bị ngắt, Client không nhận response.
5. Client vẫn chỉ giữ RT-1.
6. Client thử lại RT-1.
7. AS thấy token đã USED.
~~~

The second use of RT-1 **looks like reuse** even though the Client did not have its token stolen. This is a trade-off that must be designed between **anti-replay** and **recovery from network errors**.

### 12.1. Do not allow unconditional reuse

Wrong approach:

~~~text
Nếu RT-1 được dùng trong 60 giây gần đây,
  cho bất kỳ ai có RT-1 xin token mới.
~~~

That creates a **replay window** for an attacker who stole RT-1. An attacker can exploit the "grace" to obtain a new refresh token, weakening rotation protection.

### 12.2. Design directions

Options must be weighed and documented:

1. **Strict rotation:** every reuse of RT-1 is rejected and may cause the family to be invalidated. Strong protection, but easily requires re-authorization when a response is lost.
2. **Constrained idempotent retry:** if the AS can safely identify **the exact original request** and the same Client instance/sender proof, it can return the **already committed result** under a very short-lived contract. Do not do this solely based on the attacker possessing RT-1.
3. **Sender-constrained refresh token:** with proof-of-possession, the risk of bearer replay is reduced, though retry and proof replay must still be handled according to profile.
4. **Recovery via authorization flow:** the Client requests a new grant through a valid flow when the next token is lost.

**There is no "free" retry mechanism for all bearer refresh tokens.** If grace is used, a threat model and a sufficiently strong method to distinguish valid requests from replays are required; if they cannot be distinguished, **strict invalidation** may be the more conservative approach.

### 12.3. What should the Client do on timeout?

The Client should not run multiple parallel retries with RT-1 on its own.

A safe approach:

- Do not log RT-1 or response details.
- Check whether another refresh request has already succeeded and updated the token store.
- If there is no new token, follow the AS contract to decide whether a safely bounded retry is possible or a new authorization must be started.
- When the AS returns **invalid_grant**, stop using that credential; do not retry infinitely.
- Do not switch back to RT-1 after having already received/stored RT-2.

## 13. Concurrency at the OAuth Client

### 13.1. Single-flight refresh

If the Client has 50 concurrent API requests that all see AT-1 nearing expiration:

~~~text
50 HTTP requests
     │
     ▼
Access token manager
     │
     ├─ A refresh operation đang chạy? Có -> chờ kết quả.
     └─ Chưa -> 1 request /token dùng RT-1
                   │
                   ▼
               RT-2 / AT-2
                   │
                   ▼
      Cập nhật token store một lần, giải phóng request
~~~

**Single-flight** limits the number of times the Client uses the same refresh token and reduces load on the token endpoint.

### 13.2. Multiple browser tabs

Two tabs belonging to the same application may both hold RT-1 and refresh simultaneously. Result:

- One tab succeeds and stores RT-2.
- The other tab sends the already USED RT-1.
- The AS detects reuse and may revoke the family.
- The user is logged out even with no attacker present.

**Cross-tab** coordination and secure storage must be designed according to the application architecture, such as locking/leader election in a trusted environment or moving refreshes to a backend session manager.

However, **do not put secrets in localStorage just to make sharing between tabs easy** if the threat model does not accept it. Any browser storage choice must consider XSS and lifecycle.

### 13.3. Multiple backend instances

If the same refresh token is stored in a shared database and multiple backend instances have permission to use it, an in-memory mutex **is not enough** because each instance has its own lock.

**Distributed single-flight/locking and compare-and-swap** on token state, or an authoritative Token Manager design, is required. Even with Client-side locking, the AS must still perform atomic rotation; Client-side locks do not replace server-side safety.

### 13.4. Independent devices

Phone and laptop should have separate families/grants if the application needs multi-device login:

~~~text
Laptop: RT-L1 -> RT-L2 -> RT-L3
Mobile: RT-M1 -> RT-M2 -> RT-M3
~~~

Reuse on the Laptop can invalidate the Laptop family without necessarily revoking the Mobile family. Whether the response scope is broader or narrower must be decided by security policy based on the level of compromise.

## 14. Expiration, inactivity, and absolute family limits

Rotation should not turn a refresh token into **uncontrolled indefinite** usage rights.

### 14.1. Three limits to distinguish

| Limit | How it works | Risk if confused |
|---|---|---|
| **Access token exp** | AT is rejected after the expiration mark | RS accepts an expired token |
| **Refresh token inactivity timeout** | RT/family becomes invalid if unused for the policy interval | Session persists too long while inactive |
| **Refresh token absolute lifetime** | Family/grant cannot continue past the ceiling mark | Continuous rotation keeps the grant alive forever |

Example:

~~~text
Family F created_at             = 2030-01-01
Family absolute_expires_at      = 2030-02-01
Inactivity limit                = 7 ngày
Access token TTL                = 15 phút

RT-1 used ngày 01 -> cấp RT-2
RT-2 used ngày 02 -> cấp RT-3
...

Dù refresh liên tục, family không được vượt 01/02
nếu policy đặt hạn tuyệt đối này.
~~~

**The durations are examples.** There are no universal fixed OAuth numbers.

### 14.2. Rotation can update the inactivity timer

If policy uses an inactivity timeout, the AS can update the "last used" timestamp/idle limit when a valid refresh occurs.

However, the **absolute family cap** must not be automatically extended simply because the Client is continuously active, if the system has set that cap.

One policy:

~~~text
next_refresh_expires_at = min(
    now + refresh_token_idle_lifetime,
    family_absolute_expires_at,
    grant_expires_at_if_applicable
)
~~~

This is a policy model; not a standard algorithm applicable to every grant.

### 14.3. Token record TTL differs from lifetime

A USED refresh token may need to be retained as a tombstone to detect reuse, even though it is no longer accepted.

~~~text
RT-1 active until used at 09:10
RT-1 state=USED from 09:10
RT-1 record retained until replay-detection window ends
~~~

**A record still existing in the database does not prove RT-1 is still valid.**

## 15. Scope of revocation when reuse is detected

A reuse situation can lead to multiple levels of response:

| Target | Action that may be needed | Trade-off |
|---|---|---|
| USED refresh token | Always reject reuse | Core of rotation |
| Active refresh token in the same family | Invalidate to cut off a potentially hijacked chain | Client needs re-authorization |
| Entire family/grant | Cancel permission to issue new tokens from that chain | Affects one session/device |
| Access tokens issued from the family | May proactively revoke depending on threat model | RS cache needs to recognize quickly |
| All sessions on all devices | Only when the level of compromise demands it | Broad UX impact |
| Client secret/key | Rotation/revoke if actually leaked | May disrupt multiple Client instances |

**Do not automatically assume** reuse on one device always forces logout on all devices, yet also do not overlook cases where related access tokens must be revoked because an attacker may still be using them.

### 15.1. If a family is revoked, what happens to old access tokens?

There are two common approaches depending on AS policy:

1. **Only block further refreshes:** the current RT and grant/family are invalidated; some already-issued ATs may remain active until exp if not implicated.
2. **Revoke all tokens issued from the grant/family:** the AS renders related ATs inactive per policy; the RS learns via fresh introspection or cache invalidation.

The second approach shrinks the abuse window but requires evaluating the impact on in-flight requests, consistency, and RS cache lag.

### 15.2. Revocation per RFC 7009

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) describes the token revocation endpoint. Rules for propagating revocation to related tokens may depend on token type and AS policy.

A **refresh token reuse** event can be handled directly inside the AS token endpoint and update internal state; it **does not have to** originate from a request to the revocation endpoint to count as a revocation.

## 16. Access token rotation: when and how does it differ from refresh rotation?

In practice, "rotate access token" may be used to describe **issuing a new access token** periodically or when the Client refreshes.

However, it is necessary to specify clearly:

- **Issue new AT:** issue a new token with its own expiration, scope, and audience.
- **Replace old AT:** issue a new token and invalidate the previous token per policy.
- **Rotate RT:** issue a new refresh token and invalidate the used refresh token.
- **Rotate signing keys:** replace the key used to sign/verify JWTs; does not necessarily replace individual access tokens.

### 16.1. With opaque access tokens

The AS can store:

~~~yaml
opaque_access_token_A:
  status: "active"
  aud: ["orders-api"]
  scope: "orders:read"
  expires_at: "2030-01-01T09:15:00Z"

opaque_access_token_B:
  status: "active"
  aud: ["orders-api"]
  scope: "orders:read"
  expires_at: "2030-01-01T09:25:00Z"
~~~

If B is issued at 09:10, A **may remain active until 09:15**. The AS must have a clear policy if single-active-AT or immediate revocation of the old token when issuing B is desired.

Do not assume "a new token means all old tokens automatically disappear" in Client or RS code.

### 16.2. Why not rotate the access token on every API request?

If every API request resulted in issuing a new AT, it could cause:

- Heavy load increase on the AS/token store.
- Synchronization complexity across Client, Gateway, and parallel requests.
- Difficulty handling retries, streaming, and caching.
- Races between replaced tokens and in-flight requests.
- Difficulty distinguishing expiration/revocation from synchronization errors.

Access tokens are typically designed to be used over an appropriate TTL interval, not necessarily "one request, one token".

### 16.3. JWT signing key rotation is a different problem

When the AS changes its JWT access token signing key:

- Old JWTs may remain valid until exp if the RS still trusts the old public key per policy.
- Key rotation requires publishing and managing **kid/JWKS**, key caching, rollback, and key compromise risks.
- If a private signing key is leaked, the response may require revoking the key and replacing tokens/sessions depending on risk.

With **opaque reference tokens**, the RS typically introspects AS state; changing a JWT signing key is not the primary mechanism for rotating opaque tokens.

## 17. Impact on the Resource Server and introspection

The RS does not participate directly in the Client's refresh token rotation. The RS only sees the **access token** presented by the Client to the API.

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

The RS can call:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

A response:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

The RS still must:

1. Trust the right **issuer/introspection endpoint** and authenticate the caller per contract.
2. Check **active=true**.
3. Ensure the right **access token class**, not a refresh token.
4. Check that **audience** matches the API.
5. Check that **scope** suits the action.
6. Check **now < exp** if exp is published/required.
7. Verify sender proof/certificate if the token is bound.
8. Check tenant, ownership, and resource permissions.

**Rotation does not replace authentication/authorization at the Resource Server.**

### 17.1. Introspection cache when AT is revoked

If the AS invalidates AT-A at 09:10 but the RS cached active=true at 09:09:58 with a 20-second TTL, the RS may not know immediately.

A **revocation-lag budget** is needed:

~~~text
AS revokes AT-A          09:10:00
RS cache active=true     có thể tồn tại trong vài giây
RS re-introspects        khi cache hết hạn/invalidation
RS rejects AT-A          theo trạng thái mới
~~~

The cache TTL must not exceed exp and must be chosen appropriately for the API's sensitivity.

### 17.2. RT rotation does not require the RS to store RT

The RS should not store raw refresh tokens, should not accept a refresh token in place of an access token, and should not call the token endpoint to "rotate on behalf of" the Client on incoming API requests.

The RS seeing that access token A has expired does not grant authority for the RS to issue token B. **The Client must use a valid grant/refresh token** with the AS.

### 17.3. Exp can be optional in introspection

According to RFC 7662, **active** is required; **exp** and **aud** are optional metadata.

If the AS does not return exp, the RS must have a clear contract on cache duration and verification, and never infer that the token lives forever. For APIs requiring strict expiration checks, exp or an equivalent documented guarantee from the AS may be required.

## 18. Cache, TTL, and token families in a multi-node environment

### 18.1. Cache keys must distinguish context

A key for the introspection cache may include:

~~~text
HMAC(cache_secret, raw_access_token)
+ trusted_issuer_id
+ resource_server_audience
+ tenant_if_applicable
+ validation_policy_version
~~~

Do not use raw bearer tokens in easily logged keys, nor shortened token prefixes. Two Resource Servers with different audiences must not reuse an **active=true decision for another RS** if the contexts are not equivalent.

### 18.2. Multi-region rotation

A dangerous race:

~~~text
Region A: nhận refresh RT-1, đọc ACTIVE.
Region B: cũng nhận refresh RT-1, đọc ACTIVE.
Region A: cấp RT-2A.
Region B: cấp RT-2B.
~~~

If each region writes to an independent replica without sufficiently strong consistency, **two refresh branches** can be created. Therefore, the AS needs a single authority or a transaction/consensus/CAS mechanism guaranteeing **one successful consumption** across the entire token-issuance scope.

Do not solve this by "picking whichever request arrived first according to local clocks" when clocks drift and replicas update asynchronously.

### 18.3. Replication and failover

When a family is revoked, failover must not restore an old snapshot that causes the current refresh token or a USED token to revert to ACTIVE.

You can use:

- Monotonically increasing record version / generation.
- Durable event log or deny state.
- Transactions replicated with an appropriate consistency level.
- Reconciliation on restore.
- Monitoring of replication/revocation lag.

**Availability and security must be tested together**, not just testing the happy path on a single node.

### 18.4. Redis TTL does not replace token-state checks

A refresh token key may still have a positive TTL while its state is already USED. A token family still existing in Redis does not mean the current refresh token is still valid.

**State, generation, client/grant binding, and expiration** must be checked; record TTL serves retention/cleanup, not anti-replay.

## 19. How does the Client store and replace refresh tokens safely?

### 19.1. Replace credentials like a Client-side transaction

If the AS returns RT-2:

~~~text
Before:
  access_token = AT-1
  refresh_token = RT-1

After successful refresh:
  access_token = AT-2
  refresh_token = RT-2
~~~

The Client should **save RT-2 before considering the refresh complete** and stop all requests using RT-1. With storage supporting transactions/CAS, the token pair can be replaced consistently.

Do not let a slow request save RT-1 back after a fast request has already updated RT-2.

### 19.2. Client-side optimistic lock example

~~~text
Read credential bundle:
  version = 7
  RT = RT-1

Call AS with RT-1
Receive RT-2, AT-2

CAS update only if stored version == 7:
  version = 8
  RT = RT-2
  AT = AT-2

If version already changed:
  Do NOT blindly overwrite current bundle.
  Reconcile according to single-flight and security policy.
~~~

Client-side CAS helps prevent lost updates, but **does not allow reusing RT-1** and does not replace AS transactions.

### 19.3. Protecting storage locations

- For backend: use a secret manager, encrypted store, or credential manager component with access control.
- For native app: use the platform's protected credential storage capabilities, with a threat model for lost/compromised devices.
- For browser: evaluate XSS, third-party scripts, session architecture, PKCE, and refresh token policy in public Clients.
- Do not place refresh tokens in **URLs, access logs, traces, console**, or exception messages.
- Do not share refresh tokens between Clients that do not share the same security boundary.

**Refresh tokens typically have the ability to request access tokens multiple times**, so losing a refresh token can be more severe than losing a short-lived access token.

## 20. Proper OAuth error handling

### 20.1. Invalid or already used refresh token

The AS can return the OAuth error **invalid_grant** when a refresh token is no longer valid:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
~~~

Causes may include expired, revoked, consumed, wrong grant binding, or replay. There is no need to reveal lineage/family details to unauthorized parties.

Upon receiving invalid_grant, the Client should **stop using that refresh token**. If there is no other current credential under a safe synchronization mechanism, the appropriate authorization flow must be restarted.

### 20.2. Client authentication failure

If a confidential Client sends a wrong Client secret or uses a disallowed method, the AS may return **invalid_client** per RFC 6749.

**Invalid_client differs from invalid_grant**: one reflects Client authentication, while the other relates to the value/permissions of the grant/token.

### 20.3. AS timeout or 5xx

If /token times out:

- It is uncertain whether the AS committed the rotation or not.
- Do not automatically run multiple parallel refresh requests.
- Apply retries according to an agreed safe policy.
- When the current version cannot be recovered, handle re-authorization instead of abandoning anti-replay protection.

**A timeout does not prove RT-1 is still active.**

### 20.4. Resource API 401 after rotation

If the Client calls the API with an expired AT-A:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

The Client can request a new token under a valid grant, but **not refresh infinitely**. 401 can also be due to wrong audience, revoked token, or wrong token class.

If the RS cannot introspect due to an AS/infrastructure error and has no valid cache, it should **fail closed** with an appropriate infrastructure error, such as 503, rather than concluding all tokens have expired.

## 21. AS pseudocode performing rotation with reuse detection

This is pseudocode illustrating the **invariants**, not production code. Transaction/locking, secure token generation, authentication, and storage functions must be implemented with trusted libraries.

~~~python
def refresh_and_rotate(raw_refresh_token, caller, now_epoch_seconds):
    # 1. TLS và token endpoint đã được bảo vệ ở tầng transport.
    # 2. Client auth theo profile; public Client có quy tắc riêng.
    client = authenticate_client_when_required(caller)
    if client is None:
        return oauth_error("invalid_client")

    if not valid_bounded_token_input(raw_refresh_token):
        return oauth_error("invalid_grant")

    lookup_key = hmac_lookup_digest(raw_refresh_token)

    # Transaction phải đảm bảo một bên được rotate thành công.
    with token_store.serializable_transaction() as tx:
        record = tx.find_refresh_token(lookup_key)
        if record is None:
            return oauth_error("invalid_grant")

        family = tx.lock_family(record.family_id)

        if not record.belongs_to_client(client):
            return oauth_error("invalid_grant")

        # Bảo vệ sender constraint theo profile/Client đăng ký.
        if not sender_constraint_valid(record, caller):
            return oauth_error("invalid_grant")

        if record.state == "used":
            # Dấu hiệu reuse: áp policy toàn family.
            tx.invalidate_refresh_family(
                family.id,
                reason="refresh_token_reuse",
                observed_at=now_epoch_seconds,
            )
            tx.commit()
            emit_security_event_without_raw_token(
                family_id=family.id,
                kind="refresh_token_reuse",
            )
            return oauth_error("invalid_grant")

        if (
            record.state != "active"
            or family.status != "active"
            or family.current_lookup_key != lookup_key
            or now_epoch_seconds >= record.expires_at
            or now_epoch_seconds >= family.absolute_expires_at
        ):
            return oauth_error("invalid_grant")

        grant = tx.require_valid_grant_bound_to_client(
            family.grant_id, client
        )
        scopes, audience = authorize_refresh_scope_and_resource(
            grant, family, caller.requested_scope, caller.requested_resource
        )

        at_lifetime = choose_access_token_lifetime(
            client, grant, scopes, audience
        )
        rt_expires_at = choose_next_refresh_expiration(
            now_epoch_seconds,
            family.absolute_expires_at,
            grant,
        )
        if at_lifetime <= 0 or rt_expires_at <= now_epoch_seconds:
            return oauth_error("invalid_grant")

        next_raw_rt = csprng_opaque_token(entropy_bits=256)
        next_raw_at = csprng_opaque_token(entropy_bits=256)
        next_rt_digest = hmac_lookup_digest(next_raw_rt)
        next_at_digest = hmac_lookup_digest(next_raw_at)

        # Tx updates cùng transaction:
        tx.mark_refresh_token_used(record.id, now_epoch_seconds)
        tx.insert_refresh_token(
            digest=next_rt_digest,
            family_id=family.id,
            generation=record.generation + 1,
            client_id=client.id,
            expires_at=rt_expires_at,
            state="active",
        )
        tx.set_family_current_token(
            family.id, next_rt_digest, record.generation + 1
        )
        tx.insert_access_token(
            digest=next_at_digest,
            issuer=grant.issuer,
            client_id=client.id,
            scopes=scopes,
            audience=audience,
            expires_at=now_epoch_seconds + at_lifetime,
            status="active",
        )

        tx.commit()

    # Chỉ sau commit thành công mới trả token mới.
    return oauth_token_success(
        access_token=next_raw_at,
        refresh_token=next_raw_rt,
        token_type="Bearer",
        expires_in=at_lifetime,
        no_store=True,
    )
~~~

### 21.1. Explaining what the pseudocode does not do yet

- Does not fully implement **JWT assertions, Client auth, authorization code, DPoP/mTLS, rate limit, token exchange, audit, error response**.
- **sender_constraint_valid** must verify an actual proof, not just a self-asserted Client flag.
- **Serializable transaction** is a conceptual name; the real system must have specific consistency levels and update conditions.
- **Returning inside a transaction** must be handled with proper rollback/cleanup by the framework; the pseudocode assumes early returns before updates do not commit, except for the reuse branch which explicitly commits.
- If an attacker attempts to present a token belonging to **another Client**, the AS must enforce binding checks and avoid leaking token information; the reuse response depends on the threat model.
- **emit_security_event** should be designed so that a committed transaction is not reversed solely because telemetry failed.
- When a family is invalidated due to reuse, policy may require revoking related access tokens; the illustrative code only handles the refresh family.
- Client/public key, grant, and scope/audience must be verified against trusted sources, not read arbitrarily from the form request.

### 21.2. No guarantee that "a random token alone is enough"

A 256-bit entropy token is hard to guess, but **does not prevent two parties from holding copies and reusing it**. Rotation requires a state machine, transactions, and reuse detection; CSPRNG only addresses credential value guessing risk.

## 22. Client pseudocode for coordinating safe refreshes

~~~python
def get_access_token_for_api(token_manager, now_epoch_seconds):
    bundle = token_manager.load_verified_bundle()

    if bundle.access_token_is_usable(now_epoch_seconds):
        return bundle.access_token

    # Chỉ một refresh operation trong cùng security boundary.
    with token_manager.single_flight_refresh():
        # Đọc lại sau khi nhận khóa để tránh refresh trùng.
        current = token_manager.load_verified_bundle()
        if current.access_token_is_usable(now_epoch_seconds):
            return current.access_token

        response = oauth_client.refresh(
            refresh_token=current.refresh_token,
            tls_verification=True,
            allow_cross_host_redirects=False,
            bounded_timeout=True,
        )

        if response.is_invalid_grant:
            token_manager.invalidate_local_refresh_state()
            raise ReauthorizationRequired()

        if response.is_uncertain_network_failure:
            # Không retry mù quáng token có thể đã USED.
            raise RefreshRecoveryRequired()

        if not response.has_valid_access_and_refresh_tokens():
            raise InvalidTokenResponse()

        # Ghi atomically bằng version/CAS theo thiết kế storage.
        success = token_manager.compare_and_swap_bundle(
            expected_version=current.version,
            new_access_token=response.access_token,
            new_refresh_token=response.refresh_token,
            new_expires_in=response.expires_in,
        )
        if not success:
            raise ConcurrentCredentialUpdate()

        return response.access_token
~~~

Notes:

- The token manager must protect refresh tokens against XSS/logs/traces appropriate for the environment.
- **current.access_token_is_usable** needs a safety window before exp; do not rely on the Client extending the expiration itself.
- In-memory single-flight only protects a single process. Multi-instance requires a distributed mechanism or a centralized token manager.
- **CAS failure** cannot be handled by overwriting unknown state with the new token; the update branch must be investigated and security policy followed.
- The snippet does not handle every retry/idempotency profile; that is a choice requiring a clear AS–Client contract.

## 23. Rotation, revocation, and system fault tolerance

### 23.1. If the AS is unavailable

- A Client with an unexpired current access token can continue using it within granted permissions if the Resource API can verify it.
- If the access token expires and the Client cannot refresh, the Client must not extend the credential on its own.
- When introspection times out, the Resource Server only uses verified cache **still valid per policy**, and does not fail open.
- When the AS recovers, the Client must obey current state/rotation and not use an old RT known to be USED.

### 23.2. If the token store fails

**Store unavailable** does not mean **token does not exist**. The AS needs to distinguish lookup/transaction errors from **invalid_grant** caused by a genuinely invalid token.

If the rotate transaction fails, do not return a new token as if it succeeded. If the commit succeeds but the HTTP response fails, an **uncertain outcome** handling procedure must be used rather than retrying blindly.

### 23.3. If system clocks drift

Access/refresh token expiration times need to be calculated from a trusted time source. Wrong units of epoch seconds/milliseconds, clock skew, or timezone mismatches can:

- Cause tokens to be treated as expired too early.
- Allow credentials past expiration.
- Cause record TTLs/tombstones to be purged early before the reuse-detection window.

Standardize on UTC/epoch, check schemas, and use fake clocks in boundary tests.

## 24. Monitoring and incident response when token reuse is detected

### 24.1. Metrics to have

| Signal | Why is it important? |
|---|---|
| Refresh requests/s | Detect load spikes or refresh storms |
| Refresh success/failure rate | Measure Client/AS stability |
| invalid_grant by internal category | Distinguish expired, consumed, revoked, binding mismatch |
| Refresh token reuse events | Detect potential credential theft |
| Family invalidations | Measure protection impact and false positives |
| Token generations per family | Detect anomalous behavior |
| Client single-flight contention | Measure concurrency and coordination issues |
| Uncertain token response rate | Detect post-commit timeouts |
| AS token-store transaction conflicts | Evaluate races and contention |
| Multi-region replication lag | Alert on replay due to stale state |
| Access token revocation propagation lag | Measure ability to block AT after an incident |
| Introspection cache TTL/hit ratio | Measure RS state freshness |
| Credential leaks in logging checks | Prevent raw tokens from being stored |
| Refresh family absolute/idle expiry | Verify rotation does not extend permissions indefinitely |

**Do not use raw tokens as labels or log keys.** Family IDs/opaque safe identifiers/HMAC identifiers with access control and limited retention can be used.

### 24.2. Sample incident response

1. Detect that a USED RT was presented again.
2. Identify family, Client, grant, and current state.
3. Invalidate the current family/RT per anti-replay policy.
4. Consider revoking related issued access tokens if risk requires.
5. Investigate the cause: token theft, multi-tab race, duplicate retry, lost response, poorly designed shared credential.
6. Assess affected tenant/audience/scope; review signs of anomalous API access.
7. Require re-authorization via an allowed flow, do not reuse the old RT.
8. Fix token storage/logging/Client synchronization and update tests.

**Do not put raw RTs or ATs into investigation tickets.** Events must be stored minimally with appropriate access controls.

### 24.3. False positives still have impact

If logic suspects every duplicate request is an attacker while the Client lacks single-flight, families can be revoked frequently. Users are forced to log in again and the system generates even more token requests.

Do not solve this simply by **allowing free reuse for 60 seconds**. Concurrency, retry semantics, and safe identification mechanisms must be fixed.

## 25. End-to-end example: from a leaked token to a locked family

### 25.1. Context

~~~text
Authorization Server: https://auth.example.vn
OAuth Client:          order-web
Resource Server:       orders-api
Access token format:   opaque reference
Access token TTL:      900 giây (ví dụ)
Refresh token policy:  rotate mỗi lần refresh
Sender binding:        theo profile riêng
~~~

### 25.2. Normal flow

~~~text
09:00  AS cấp AT-1 + RT-1 (family F-42)
09:10  Client dùng RT-1 -> AS cấp AT-2 + RT-2
09:10  RT-1 = USED, RT-2 = ACTIVE
09:20  Client dùng RT-2 -> AS cấp AT-3 + RT-3
09:20  RT-2 = USED, RT-3 = ACTIVE
~~~

### 25.3. Sign of replay

An attacker holds a copy of RT-1 and tries to use it at 09:21:

~~~text
09:21  Attacker trình RT-1.
09:21  AS thấy RT-1 USED, family=F-42.
09:21  AS từ chối request (invalid_grant).
09:21  AS đánh dấu F-42 invalidated theo reuse policy.
09:21  RT-3 không thể dùng để refresh tiếp.
09:21+ Client phải authorization lại theo policy.
~~~

**If the attacker is holding RT-3** while the AS only rejects RT-1, the attacker can continue using RT-3. Therefore, **family-level invalidation** is important in the rotation mechanism to detect and handle replay.

### 25.4. Impact on access tokens

The AS can choose to:

- Let AT-1/AT-2/AT-3 expire at their expiration if not implicated in revocation.
- Or proactively revoke ATs of family F-42 when compromise is suspected, depending on risk policy.

If ATs are revoked immediately, Resource Servers must learn via fresh introspection/cache invalidation and check active status. **A revoked refresh family does not guarantee that every RS immediately stops accepting previously cached ATs.**

### 25.5. How to test a network-error-equivalent scenario

Repeating RT-1 is not always by an attacker. A Client may fail to receive the first response and resend the request. Both must be tested:

~~~text
Case A:
  Attacker steals RT-1 and reuses after rotation
  -> AS detects reuse, applies family policy.

Case B:
  AS commits RT-1 -> RT-2; response lost
  Client retries RT-1
  -> AS applies documented recovery/reuse policy,
     never silently creates unrestricted new branch.
~~~

When there is no mechanism to determine that a retry request is safe, **do not disable reuse checks on your own just to avoid logouts**.

## 26. Common token rotation implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| **Issuing a new RT while leaving the old RT active** | Both tokens can be used together, losing replay protection | Invalidate the old token when rotating |
| **Only deleting the old RT without storing lineage** | Cannot recognize a USED token being reused | Family reference/used record/tombstone |
| **Two requests consuming an RT simultaneously** | Two valid refresh branches | Transaction/lock/CAS |
| **Client running parallel refreshes** | Self-triggers reuse detection | Single-flight and atomic credential storage |
| **Multi-tab using the same RT without coordination** | Family gets invalidated continuously | Cross-tab/session manager design |
| **Lost response followed by blind retry** | Reuse false positive or unsafe branch | Have a recovery contract, do not retry concurrently |
| **Grace period for anyone holding the old RT** | Creates a replay window for attackers | No broad exceptions unless proven safe |
| **Only returning invalid_grant for old RT, ignoring active family** | Attacker with new RT can refresh forever | Family invalidation per anti-replay policy |
| **Assuming reuse is definitely an attacker** | Misguided investigation, false positives | Distinguish concurrency/lost response from attack |
| **Rotation without absolute lifetime limit** | Continuous refresh keeps grant alive indefinitely | Absolute cap/idle policy |
| **Not checking Client/grant binding** | Tokens used across Clients | Authentication and binding |
| **Expanding scope/audience on refresh** | Privilege escalation | Constrain permitted permissions, do not auto-elevate |
| **Using RT at Resource API** | Wrong credential class, secret leak | Only use access tokens at RS |
| **Rotating RT makes old AT automatically considered revoked** | Wrong Client/RS expectations | Explicit AT policy |
| **Treating new AT as extending old AT's exp** | Inconsistent token lifecycle | Each AT has its own exp |
| **Deleting tombstones too early** | Loses ability to detect reuse | Retention matching replay window |
| **Restoring backup makes USED revert to ACTIVE** | Token replay succeeds | Durable version/generation/deny state |
| **HMAC key rotation causes lookup misses** | Legitimate Clients lose sessions | Manage key migration |
| **Logging raw refresh tokens for debugging** | Credential theft | HMAC identifiers and redaction |
| **RS caches active beyond exp** | Expired ATs still accepted | Bounded TTL, recheck exp |
| **RS does not check audience/scope after refresh** | Token used on wrong API/permissions | Introspection and domain authorization |
| **On AS outage, allowing refresh without checking state** | Fail open, forging tokens | Do not issue tokens when evidence is lacking |
| **Confidential Client secret leaked yet only rotating RT** | Attacker can request tokens via other grants | Incident response for Client credential |
| **Confusing JWT signing key rotation with RT rotation** | Lacks anti-replay protection on RT | Separate key and token processes |

## 27. Rotation and reuse detection test matrix

| Scenario | Expected result |
|---|---|
| RT-1 active, right Client, unexpired | Can refresh once |
| Refresh RT-1 succeeds | Issues RT-2, RT-1 becomes USED/INVALID |
| RT-1 presented again | Rejected, triggers appropriate reuse policy |
| RT-2 after RT-1 was reused | Rejected if family has been invalidated |
| Attacker uses RT-1 before Client | When Client presents RT-1 later, AS detects reuse |
| RT-1 expired yet record still exists | Do not refresh |
| RT-1 unexpired yet state=USED | Do not refresh |
| RT-1 has different Client binding | Do not issue token |
| RT-1 sender-constrained yet wrong proof | Do not refresh |
| Client sends higher scope than grant | Do not escalate permissions |
| Client requests audience violating policy | Do not grant new audience permissions |
| Two concurrent refresh requests with same RT-1 | At most one rotation succeeds |
| AS in two regions both receive RT-1 | Do not spawn two valid branches |
| AS commit succeeds yet response is lost | Follow recovery/reuse policy; do not open a wide replay window |
| Client retries RT-1 without retry constraints | Do not mint a new active RT uncontrollably |
| Client single-flight 100 API requests | Only one actual refresh request |
| Multi-tab in same session using RT-1 | Coordinate or fail safely |
| Two devices with separate families | Rotation on one device does not accidentally replace the other's token |
| Client saves RT-2 then process crashes | After restart uses RT-2, does not revert to RT-1 |
| Client CAS token write fails | Do not overwrite new bundle with old token |
| Family revoked | Do not issue new RT/AT from family |
| Family absolute expiration reached | Do not refresh even with latest generation |
| Family inactivity deadline reached | Do not refresh per idle policy |
| Token store cannot transact | AS does not return false success |
| AS failover after revoke | USED/revoked state does not resurrect |
| Redis TTL of RT-1 still positive yet USED | Do not refresh |
| RT-1 tombstone still present | AS identifies reuse in the right family |
| Tombstone deleted before replay window | Test detects loss of tracking capability |
| Raw refresh token appears in logs | Redaction test must FAIL |
| RT-2 issued alongside AT-2 | AT-2 has properly granted scope/audience/exp |
| AT-1 still before exp after RT rotate | Handle per AT policy, not by assumption |
| AT-1 revoked on family compromise | Fresh introspection returns inactive |
| RS introspection cache before revoke still has TTL | Lag within defined budget |
| AT-2 right audience yet missing scope | RS rejects operation |
| AT-2 expired | RS rejects even though RT-2 is still active |
| RS receives RT-2 instead of access token | Reject credential class |
| AS introspection timeout, RS cache expired | RS fails closed, infrastructure error |
| AS returns active=false | RS rejects access token |
| Access token exp missing when RS requires exp | RS rejects per policy |
| HMAC lookup key rotation | Does not lose ability to look up unexpired RT per migration |
| Refresh response contains new RT yet Client only saves AT | Test detects bug of losing next RT |
| Request to token endpoint over HTTP | Do not send credentials |
| Mass replay attack rate with old RTs | AS rate limits without leaking token family |

### 27.1. Testing races with a barrier

An illustrative concurrency test:

~~~text
Given RT-1 is ACTIVE and current for family F-42.
Start request A and request B at the same barrier.
Both try to refresh RT-1.

Expected:
  exactly one request commits rotation RT-1 -> RT-2.
  the other does not mint an independent active branch.
  resulting family state follows documented reuse policy.
  no two current refresh tokens exist for F-42.
~~~

Tests need to run against production-like storage/transactions; merely unit-testing a random token generator does not catch lock/replica bugs.

### 27.2. Testing with a fake clock

~~~text
family.absolute_expires_at = 1893489300

now = 1893489299 -> còn trước hạn, có thể tiếp tục kiểm tra quyền
now = 1893489300 -> đã tới hạn, không refresh
now = 1893489301 -> quá hạn, không refresh
~~~

Use a fake clock to test timestamp boundaries, inactivity timeouts, tombstone retention, and token TTLs. Do not use arbitrary sleep() as proof of time correctness.

### 27.3. End-to-end integration testing

~~~text
AS cấp grant -> RT-1 + AT-1
  -> Client lưu token an toàn
  -> Client refresh RT-1
  -> AS transaction: RT-1 used, RT-2 active, AT-2 issued
  -> Client lưu RT-2 atomically
  -> RS introspection AT-2
  -> RS kiểm tra active/exp/aud/scope
  -> Attacker hoặc request lỗi trình RT-1 lại
  -> AS phát hiện reuse và vô hiệu hóa family theo policy
  -> Client không refresh tiếp bằng RT-2
  -> RS từ chối những AT bị AS thu hồi theo policy
~~~

A test suite must confirm that **rotation at the AS** and **authorization decisions at the RS** are two separate layers that together reflect the security state.

## 28. Token rotation implementation checklist

- [ ] Distinguish **refresh token rotation**, access token renewal, revocation, expiration, and key rotation.
- [ ] Do not assume every OAuth flow has a refresh token.
- [ ] If issuing refresh tokens to public Clients, apply anti-replay mechanisms conforming to RFC 9700.
- [ ] RTs are generated by CSPRNG and stored/looked up with appropriate secret controls.
- [ ] AS verifies Client/grant binding and sender proof per profile.
- [ ] Each valid refresh consumes the current RT **only once**.
- [ ] Issue the next RT and mark the old RT USED in an **atomic transaction**.
- [ ] Do not return new tokens before state is consistently committed.
- [ ] Token family has clear current generation and state.
- [ ] Sufficient lineage/tombstones exist to detect reused old RTs.
- [ ] Reuse is rejected and the **active family** handled per security policy.
- [ ] AS does not assume it knows which party is the legitimate Client when a token is reused.
- [ ] Scope/audience of new tokens does not exceed grant/Client policy.
- [ ] Inactivity timeout and/or absolute lifetime exist if risk requires.
- [ ] Rotation does not automatically extend the family indefinitely if an absolute cap exists.
- [ ] Old access tokens are handled per separate policy, not inferred from RT.
- [ ] On family compromise, define whether related ATs are revoked.
- [ ] RS always checks active, token class, exp, audience, scope, and resource permissions.
- [ ] Positive introspection cache TTL is bounded by exp and the revocation budget.
- [ ] Client performs **single-flight refresh**, does not use old RT after receiving new RT.
- [ ] Multi-tab/multi-instance setups have appropriate safe credential synchronization.
- [ ] Client saves new RT atomically, preventing lost updates and races.
- [ ] Mechanism exists to handle post-commit timeouts/lost responses without opening an uncontrolled replay window.
- [ ] Multi-region AS has transactions/consistency guaranteeing one current RT per family.
- [ ] Backup/failover does not restore USED/revoked tokens back to ACTIVE.
- [ ] Tombstone TTL is sufficient for replay detection goals and audit data.
- [ ] Do not log raw AT, RT, Client secret, assertion, or sensitive proof.
- [ ] Distinguish invalid_grant, invalid_client, AS outage, and Resource API invalid_token.
- [ ] Monitor reuse, invalidated families, refresh storms, transaction conflicts, and revocation lag.
- [ ] Tests exist for concurrency, lost response, stolen RT, multi-device, expiry, failover, and RS cache.
- [ ] When trusted state is unavailable for verification, the system does not **fail open**.

## 29. Self-check questions

1. What is **token rotation** and why must the type of token being rotated be specified?
2. How does refresh token rotation differ from access token renewal?
3. Why is refresh token R1 with a future exp still rejected after being used once?
4. What is a token family, and what does current generation help protect?
5. Why does the AS need to keep lineage or tombstones instead of deleting all USED refresh tokens?
6. Why can reuse detection usually not determine which party using the token is the legitimate Client?
7. Why might it be necessary to invalidate the current refresh token after seeing an old RT reused?
8. What mechanisms does RFC 9700 require to protect refresh tokens issued to public Clients against replay?
9. Must a public Client necessarily be issued a refresh token by the AS?
10. For what risks might a confidential Client still need rotation?
11. Why does successful Client authentication not allow expanding scope/audience on refresh?
12. Why do two requests both using RT-1 need a transaction or compare-and-swap?
13. What errors are caused if the AS returns a response before committing?
14. What situation does the Client face when a response is lost after commit?
15. Why can a grace period for all holders of an old RT be dangerous?
16. What problem does single-flight solve on the Client?
17. Is an in-memory mutex sufficient when the Client has multiple backend instances?
18. Why should token families be separated across devices?
19. Does rotation automatically invalidate old access tokens immediately?
20. If an old access token is revoked while RS caches active=true, what controls are needed?
21. How does the TTL of a refresh family differ from access token expiration and record TTL?
22. Why is JWT signing key rotation not refresh token rotation?
23. If an RT is reused after AS failover, what must the system guarantee?
24. When the RS receives a refresh token instead of an access token, how must it handle it?
25. Why does an opaque token with very high entropy still need rotation/reuse detection?
26. When a Client receives invalid_grant, should it infinitely retry with the same refresh token?
27. If the introspection endpoint fails, is the RS allowed to authorize based on an unverified token?
28. Which metrics help distinguish refresh token theft from concurrency or network errors?
29. Which case demonstrates that a Client has a current RT yet lacks permission to access a specific API?
30. Why is rotation an additional layer of defense rather than the sole solution for the OAuth token lifecycle?

> **Takeaway:** **Refresh token rotation** replaces the **refresh token in use** with the next token and renders the old token unusable. **Token family, atomic updates, and reuse detection** are core to preventing two parties from continuing to use copies of a refresh token for a long period. Rotating a refresh token **does not automatically replace** expiration, revocation, scope, audience, or access token validation; an already-issued access token may remain valid until exp or until revoked per separate policy. With opaque access tokens, the **AS manages state** and the **RS verifies via introspection**, while caches must respect exp and the revocation budget. Transport protection, Client storage, concurrency, and network error handling are indispensable conditions for rotation to operate safely.

## Standards and further reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, handling new refresh tokens, Client binding, and token endpoint.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation, and anti-replay, especially for public Clients.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking refresh/access tokens and related tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Resource Server verifying opaque access tokens via active, scope, aud, and exp.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how to send and protect Bearer access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and replay control.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Client authentication and token binding with mTLS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): limiting resource/audience when issuing tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): issuing credentials for downstream Resource Server contexts per grant/policy.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT time claims when comparing JWT-formatted access tokens.
