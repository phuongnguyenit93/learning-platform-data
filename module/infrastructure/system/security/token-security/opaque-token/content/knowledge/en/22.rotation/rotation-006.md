# Grace Periods

## 1. The problem: why discuss a grace period?

In OAuth 2.0, a **refresh token** allows the Client to obtain a new access token from the **Authorization Server (AS)** without restarting the entire authorization flow each time an access token expires. To limit the ability for a stolen refresh token to be used multiple times, the AS may implement **refresh token rotation**: on each successful refresh token exchange, the AS issues a successor refresh token and makes the previous refresh token no longer usable under normal rules.

This mechanism creates a very practical operational problem:

1. The Client sends refresh token `RT-A` to the token endpoint.
2. The AS verifies it, **has already recorded the consumption of RT-A**, and issues `RT-B` along with a new access token.
3. The network is interrupted right as the response is on its way back.
4. The Client does not receive or has not yet stored `RT-B`; it only still has `RT-A`.
5. The Client tries resending `RT-A`. Under the strict rotation model, `RT-A` **has already been used**, and its second appearance may be treated as **reuse/replay**.

Some systems introduce the concept of a **grace period**: a very short window after rotation that is handled specially to reduce errors caused by duplicate requests, lost responses, or multiple Client processes refreshing concurrently. However, if `RT-A` is simply allowed to continue exchanging for tokens within that window, an attacker who stole `RT-A` can also exploit this time interval.

**This lesson focuses on the design and enforcement decisions for a grace period in refresh token rotation**, not general cache TTL or revocation delay. This is part of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: understanding opaque access tokens in OAuth 2.0, differences from JWTs, how a Resource Server (RS) verifies tokens via introspection, and managing scope, audience, expiration, revocation, caching, and fault tolerance.

> **Foundational takeaway:** A grace period is a **trade-off between request recoverability and token replay detection**. It is not a "free right to reuse a refresh token", not a mandatory OAuth 2.0 specification, and must not extend lifetime, escalate scope, or bypass Client/sender binding checks.

## 2. Learning objectives

After this lesson, the learner should be able to:

- Explain the **current**, **consumed**, **replaced**, **expired**, and **revoked** states of a refresh token and token family.
- Distinguish **network retry**, **concurrent refresh**, and **lost response** from **malicious replay** — while understanding that the AS cannot always tell them apart.
- Read a rotation timeline to determine the exact point at which `RT-A` is no longer accepted.
- Analyze three approaches: **strict rotation**, **strongly constrained idempotent retry**, and **overlap grace for the old token**.
- State clearly why unconditional grace weakens replay detection in the spirit of RFC 9700.
- Design time bounds, atomic transactions, state storage, idempotency, cache invalidation, revocation, and operational observability.
- Implement a **single-flight refresh** mechanism on the Client to reduce the need for grace at the source.
- Test races between retry, rotation, attacker, revocation, expiration, and failover across multiple AS nodes.

## 3. Terminology and responsibility boundaries

| Term | Meaning |
|---|---|
| **Access token** | Credential presented to the RS to call an API; can be opaque or JWT. |
| **Refresh token** | Credential presented to the AS token endpoint to request a new access token; **not** used in place of an access token at the RS. |
| **Rotation** | Issuing a successor refresh token after a valid refresh and invalidating the previous token according to policy. |
| **Token family** | The relationship among refresh tokens within the same rotation/grant/device chain according to the AS model. |
| **Consumed token** | A refresh token that has already been used successfully and is no longer the current token. |
| **Replay/reuse** | Resubmitting a consumed token or an old token in violation of one-time-use rules. |
| **Grace period** | A short time window after rotation with a special policy for duplicates/retries. |
| **Idempotent retry** | Handling a retry so that **no additional transition/successor branch** is generated beyond the already committed one. |
| **Sender constraint** | A token bound to proof of possession of a key/certificate, e.g., DPoP/mTLS according to the profile. |
| **Absolute expiry** | The maximum expiration deadline of a refresh token/family, not automatically extended by rotation. |
| **Idle expiry** | An expiration deadline due to lack of policy-recognized activity. |
| **Revocation** | The AS proactively invalidating a token/family/grant before its natural expiration. |

The **AS** is where it is decided whether a refresh token is valid, unexpired, or revoked/consumed. The **RS** only accepts an access token matching the API's resource/audience, verified via introspection for opaque access tokens. The RS **does not apply a refresh token grace period** when accepting a bearer token for API calls.

### 3.1. Grace period is not clock skew leeway

- **Clock skew leeway** is a finite tolerance for clock differences when checking timestamps/claims in permitted circumstances.
- **Refresh rotation grace** is handling the **reappearance of the same consumed refresh token** within a window.

Allowing `RT-A` to appear after it has been exchanged for `RT-B` is not merely "clock skew". It is a change to the **one-time use/replay detection** policy and requires its own threat model.

### 3.2. Grace is not access-token expiration

An access token expiring after `300` seconds does not mean `RT-A` is allowed to be reused for 300 seconds. Access token TTL, refresh family lifetime, and rotation grace are **three independent durations**.

## 4. Recap of the standard rotation flow

For example, the Client currently has `RT-A`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-confidential-client>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=RT-A
```

If all conditions are met, the AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_access_v2_demo",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "RT-B",
  "scope": "tasks:read"
}
```

**All token strings in the examples are symbolic**, not valid tokens used in production.

After the AS **commits the rotation**:

```text
Family F:
  generation=1, RT-A -> CONSUMED
  generation=2, RT-B -> CURRENT
  absolute_expires_at -> giữ theo policy của family
```

The Client needs to **safely replace RT-A with RT-B** in token storage. Subsequent refresh attempts should only send `RT-B`. From the moment RT-A is consumed, a resubmission of RT-A could be a Client error or a sign of token compromise.

### 4.1. Baseline diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authoritative Token Store
    C->>AS: Refresh grant với RT-A
    AS->>DB: Kiểm RT-A current, client/grant/deadlines
    DB-->>AS: Cho phép transition
    AS->>DB: Atomic consume RT-A + tạo RT-B
    DB-->>AS: Commit thành công
    AS-->>C: Access token mới + RT-B
    Note over C,AS: Từ đây RT-A đã consumed
    C->>C: Atomic replace RT-A bằng RT-B
    C->>AS: Lần sau gửi RT-B
```

Rotation only reduces replay risk when **two presentations of RT-A are not both treated as normal refreshes**. If the AS keeps accepting RT-A without restriction, rotation loses a significant part of its effect.

## 5. Why do duplicate requests happen even with a legitimate Client?

### 5.1. Lost response after commit

The AS has committed RT-A → RT-B, but the TLS connection closes or the response is lost. The Client does not know whether the request succeeded. This is an **ambiguous commit**: the Client side cannot infer the outcome solely from the network error.

### 5.2. Two API calls requesting refresh simultaneously

An application calls `GET /tasks` and `GET /projects` concurrently. Both detect that the access token is about to expire and both send `RT-A`. The AS may receive the two requests close together on two different instances.

### 5.3. Multiple tabs or processes

An SPA opens two browser tabs; each tab has a copy of RT-A in storage. Or a backend BFF runs multiple replicas that all read RT-A from shared store. A lock scoped to a single tab/process **does not** resolve contention across all actors.

### 5.4. HTTP client timeouts and retries

An HTTP library, reverse proxy, or job queue may retry a POST on timeout. If the Client application does not recognize that a refresh token is a **one-time credential**, a generic retry mechanism may unintentionally resend RT-A.

### 5.5. Out-of-order responses

Requests 1 and 2 are sent close together; the response from the older refresh arrives later than the newer response. If the Client stores "last response wins" without checking generation, it can **overwrite the new RT with the old RT**.

### 5.6. An attacker possessing a copy of the refresh token

An attacker obtains RT-A from a device, logs, browser storage, or backups. They also send RT-A within a few seconds after the legitimate Client has refreshed. From the AS's perspective, many signals can look **very similar to a legitimate retry**.

**Key point:** The causes differ, but the input signal can overlap: "an already consumed refresh token reappears". It is impossible to prove that every retry within grace is harmless solely from the token value and timestamp.

## 6. Three grace period policy models to distinguish

| Model | When RT-A appears a 2nd time | Benefits | Risks / trade-offs |
|---|---|---|---|
| **A. Strict rotation, no grace** | Reject and trigger the reuse policy. | Simple boundary, strong replay detection, fits one-time semantics. | Network errors and duplicate requests may force the user to log in again. |
| **B. Idempotent retry with binding evidence** | May confirm an **already committed transaction** with the same trusted context; does not create a new successor. | Reduces duplicate errors while keeping a single state transition. | Very difficult to make safe with a plain bearer RT; returning RT-B can leak the new credential. |
| **C. Overlap grace for old token** | Accepts RT-A for W seconds after rotation, per policy. | Simpler implementation, fewer Client errors. | Reduces replay detection capability during W; an attacker with RT-A can exploit it. |

**Models B and C are not features mandated or allowed by default as a safe exception by RFC 9700.** When using rotation to meet the replay detection requirement for public clients, a grace that allows reusing a consumed token **can weaken the detection property**. The architecture needs a security review to verify whether the actual mechanism still satisfies the applicable profile/BCP.

### 6.1. Model A: strict rotation

A refresh token can complete only **one successful transition**. Once `RT-A` is consumed:

```text
refresh(RT-A) lần 1 -> thành công, RT-B là current
refresh(RT-A) lần 2 -> từ chối, đánh giá reuse/replay
```

Under the rotation threat model, the AS may revoke the **active token in the family** when seeing a reused RT-A, because the AS cannot know whether the Client or an attacker sent either request.

This model provides strong security, but requires the Client to have single-flight, safe storage of the new RT, and UX handling for lost responses.

### 6.2. Model B: idempotent retry handling

The goal is not "RT-A stays alive for W seconds", but rather "this request has sufficient evidence that it is **the same already-accepted transaction**, so a second rotation is not performed".

A retry record may link:

```text
family_id
consumed_token_generation
client_id
verified_sender_binding
opaque_request_id
committed_operation_id
result_generation
committed_at
retry_deadline
```

However, a **Client-sent Idempotency-Key is not authentication proof**. An attacker who has RT-A can send a key themselves; a key leaked alongside a request can also be replayed. Returning **RT-B** merely for providing `RT-A` and a key is a potential way to help an attacker trade an old credential for the current credential.

Only consider replaying a response containing a new credential when there is already **strong binding to the Client/sender/session and the original transaction**, copy/replay protections, a very short deadline, and a threat review. If safety cannot be proven, the right choice may be to **reject the retry and require reauthorization**.

### 6.3. Model C: overlap grace

Example of an **illustrative-only** policy:

```text
RT-A consumed_at = 10:00:00
grace_window      = 3 giây
retry_deadline    = 10:00:03
```

If the AS allows old RT-A to continue being used until 10:00:03, an attacker who has RT-A and arrives during that exact interval can try as well. **There is no "absolutely safe" number W**; the longer W is, the greater the attacker's opportunity, yet a W of a few seconds does not by itself eliminate attacks.

An especially dangerous design is **issuing a new RT-C every time RT-A reappears within W**. It creates multiple successor branches and invalidates the property that "each generation is consumed only once".

## 7. What does RFC 9700 specify and not specify?

**RFC 9700 — Best Current Practice for OAuth 2.0 Security** requires protecting refresh tokens, especially for public clients. When a refresh token is issued to a public Client, the AS must deploy **sender-constrained refresh tokens or refresh token rotation** to detect/mitigate replay risk.

Under the rotation model:

1. The AS issues a new refresh token upon a successful refresh.
2. The previous refresh token **is invalidated**.
3. The AS retains the relationship information between the previous token and its successor token.
4. If an already invalidated token is used again, this is a sign of possible compromise; the AS does not necessarily distinguish which party is legitimate, so it may revoke the current token to block both.
5. The AS binds the refresh token to the Client/grant; the new scope/resource must not exceed the granted permissions.
6. If there is a **predefined expiration time** for the refresh token, rotation must not automatically extend the lifetime past the established deadline.

**RFC 9700 does not establish a standard grace period like "allow 5-second reuse"**. Therefore, integration documentation should not claim that "standard OAuth allows retrying any old RT within W seconds".

### 7.1. Compliance warning

If an AS applies strict rotation to satisfy replay detection but then **ignores reused tokens within a grace window without other evidence**, detection capability is weakened during that exact window. It is necessary to check whether the profile/system still meets the applicable security requirements.

A sender-constrained refresh token can provide additional proof of key possession, but **does not automatically turn an already consumed RT-A into a current token**, and the case where both the token and the key are stolen must still be guarded against.

## 8. Timeline: boundaries before, during, and after grace

Suppose a risk-assessed deployment allows retry handling within W = 2 seconds.

```text
10:00:00.000  RT-A được consumed; RT-B trở thành current.
10:00:00.100  Client retry RT-A do response mất.
10:00:01.900  Một request khác gửi RT-A.
10:00:02.000  Grace deadline chính xác.
10:00:02.100  Một request nữa gửi RT-A.
```

Evaluation logic must clearly define:

| Point in time | RT-A | Security decision to evaluate |
|---|---|---|
| Before rotation commit | CURRENT if no other transition has occurred. | May perform **one** atomic transition. |
| After commit, before retry deadline | CONSUMED, may fall within a special retry-handling window. | Only evaluate under a **constrained retry policy**; not active by default. |
| Exactly at retry deadline | No longer granted the exception under the `now >= deadline` model. | Reject / apply reuse policy. |
| After retry deadline | CONSUMED, unusable. | Reject, investigate replay, may revoke family. |
| Any time after family revoke | REVOKED. | Do not accept even within grace. |
| Any time after absolute/idle expiry | EXPIRED. | Do not refresh, regardless of grace. |

**W = 2 seconds is only a number for reasoning.** It is not a default recommendation and not an SLO or an RFC limit.

### 8.1. Which timestamp starts the grace?

A trusted reference point must be defined, usually the **authoritative commit time** of the RT-A → RT-B transition. If measured from when the Client sends the request or when the AS returns the response, different instances may observe different times.

```text
retry_deadline = rotation_committed_at + policy_grace_duration
```

Do not reset `retry_deadline` after each retry; doing so allows a Client/attacker to maintain an infinite "sliding grace".

### 8.2. Grace must not override hard limits

An unexpired retry window must still not override:

```text
now >= family.absolute_expires_at
now >= family.idle_deadline
family.revoked_at != null
client.disabled == true
sender_binding_failed == true
grant.no_longer_allowed == true
```

Hard policies on state and deadlines must be evaluated **before** choosing a retry exception.

## 9. State machine: representing the current token and old tokens

A logical state model:

```mermaid
stateDiagram-v2
    [*] --> CURRENT: AS phát refresh token
    CURRENT --> CONSUMED: Refresh commit thành công
    CURRENT --> EXPIRED: Absolute / idle deadline
    CURRENT --> REVOKED: Thu hồi token/family/grant
    CONSUMED --> REJECTED_REUSE: Trình lại không đủ chứng cứ retry
    CONSUMED --> RECOGNIZED_RETRY: Trùng giao dịch có chứng cứ mạnh theo policy
    CONSUMED --> EXPIRED: Family hết hạn
    CONSUMED --> REVOKED: Family bị thu hồi
    RECOGNIZED_RETRY --> CONSUMED: Không tạo transition mới
    REJECTED_REUSE --> REVOKED: Reuse policy thu hồi family nếu áp dụng
    EXPIRED --> [*]
    REVOKED --> [*]
```

`RECOGNIZED_RETRY` is a **request-handling branch**, not a state saying the old refresh token has become `CURRENT` again. When retries are permitted in a specific design, the AS must avoid **creating a new successor**, avoid rolling back the generation, and not clear the `consumed` marker.

### 9.1. A minimal record model

```yaml
# Schema nội bộ minh họa, không phải định dạng OAuth bắt buộc.
refresh_family:
  family_id: family-42
  client_id: tasks-web-bff
  issuer_id: auth-main
  tenant_id: tenant-A
  grant_id: grant-17
  current_generation: 2
  current_refresh_digest: hmac-digest-RT-B
  absolute_expires_at: 1893456000
  idle_deadline: 1893000000
  revoked_at: null
  state_version: 15

consumed_refresh:
  generation: 1
  refresh_digest: hmac-digest-RT-A
  consumed_at: 1892999900
  successor_generation: 2
  rotation_operation_id: rot-op-42
  retry_deadline: 1892999902
  consumed_state_version: 15
```

All timestamps are illustrative only. `current_generation` and the `consumed` marker must be kept in an **authoritative state store**, not only in a volatile cache. Do not write raw RT-A/RT-B to logs, audit records, Redis keys, or request tracing.

## 10. Defining "a retry identical to the original request" is a security problem

When considering idempotent retry, separate three concepts:

1. **Same token:** the new request has the same RT-A as the old request.
2. **Same Client ID:** the new request claims or has authenticated as the same Client.
3. **Same original operation:** there is strong evidence that this is a repetition of the **exact committed transaction**, not someone with an old token issuing a new request.

Having only condition 1 or condition 2 is insufficient to distinguish an attacker from a legitimate Client in many bearer token models.

### 10.1. Idempotency-Key is not a secret

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credential>
Idempotency-Key: refresh-request-79
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=RT-A
```

`Idempotency-Key` is a **custom header in the system example**, not a required field in RFC 6749. It helps correlate requests, however:

- The key can be copied/replayed; it does not replace Client authentication.
- The same key with a different payload must be rejected.
- The key must be bound to the Client/sender/issuer/family and transaction according to policy.
- The key must not cause the AS to **accept an already consumed RT-A as current**.
- Do not return RT-B simply because an attacker guessed/knows the key; there must be evidence the caller is authorized to retrieve the result.

A **Bearer RT-A** remains a credential that can be re-presented if leaked. Even if an attacker does not know the original idempotency key, they can try a new key. The AS needs to treat that as a **new attempted use of a consumed token**, not as a retry by default.

### 10.2. Replaying the response can expose the successor

If the AS stores the full response containing `refresh_token=RT-B` and hands that response to any request carrying RT-A during grace, an attacker only needs RT-A to obtain **RT-B**, causing rotation to fail in its goal of reducing the value of a stolen token.

One way to mitigate this risk is **not supporting replay of responses containing a successor** for bearer-only refresh tokens, or only considering it when there is genuine sender-bound identity and a reviewed replay-protection design. Even then, **the token and key can be compromised together**; monitoring and blocking mechanisms are still required.

### 10.3. Legitimate retries that cannot be proven

A system may choose the outcome **reject + require re-login/re-authorization**. This is an intentional UX trade-off to preserve the one-time-use boundary. There is no OAuth requirement forcing an AS to rescue a retry that cannot be distinguished from an attacker.

## 11. Designing the AS with atomic state transitions

A refresh token generation may only be **successfully consumed once**. The current/consumed decision must not rely solely on a stale Redis entry or an in-memory variable on a single node.

### 11.1. Conceptual processing flow

```text
function handleRefresh(request):
    client = authenticateOrIdentifyClient(request)
    if not acceptable(client):
        return OAUTH_CLIENT_ERROR

    tokenDigest = secureDigest(request.refreshToken, trustedPartition)
    family, token = authoritativeLookup(tokenDigest)

    if lookup is unavailable or cannot prove state:
        return SERVICE_UNAVAILABLE_FAIL_CLOSED

    if binding/issuer/tenant/permissions invalid:
        return OAUTH_ERROR_AS_APPROPRIATE

    if family.revoked or deadlinePassed(family) or client.disabled:
        return INVALID_GRANT

    if token.state == CURRENT:
        return atomicConsumeAndIssueSuccessor(
            token, family, validatedClient, request
        )

    if token.state == CONSUMED:
        return evaluateReplayOrBoundedRetryPolicy(
            token, family, validatedClient, request
        )

    return INVALID_GRANT
```

The code snippets are **pseudocode** only; concrete decisions must depend on the OAuth profile, Client type, and architecture. **There is no logic that allows a refresh token lacking reliable state to become active**.

### 11.2. Transaction/CAS for first-time use

```text
transaction:
    current = lockOrCAS(family_id, expected_version)

    require current_generation == token.generation
    require token is CURRENT
    require not revoked / not expired
    require client + sender + grant + rights acceptable

    nextRT = cryptographicallyRandomRefreshToken()
    nextAccess = issueAccessTokenWithinGrant()

    mark token CONSUMED
    persist nextRT digest as CURRENT
    advance family generation and version
    keep original absolute deadline
    persist one rotation operation/audit record

    COMMIT

only after commit:
    send successful token response
```

If the transaction aborts, **do not return the new refresh token as if issued successfully**. In a real implementation, access token creation and token metadata persistence must be handled so that the returned token can be introspected consistently by the RS.

### 11.3. Conditional retry branch pseudocode

```text
function evaluateReplayOrBoundedRetryPolicy(token, family, client, request):
    if now >= token.retryDeadline:
        recordSuspectedReuse()
        applyFamilyRevocationPolicy()
        return INVALID_GRANT

    if family.revoked or family.expired or client.disabled:
        return INVALID_GRANT

    if policy.mode == STRICT:
        recordSuspectedReuse()
        applyFamilyRevocationPolicy()
        return INVALID_GRANT

    if policy.mode == BOUNDED_IDEMPOTENT_RETRY:
        if not stronglyProvenSameCommittedOperation(
            request,
            client,
            verifiedSenderContext,
            token.rotationOperation
        ):
            recordSuspectedReuse()
            applyFamilyRevocationPolicy()
            return INVALID_GRANT

        // Tuyệt đối KHÔNG rotate thêm một lần.
        // Chỉ trả kết quả được policy cho phép, và không làm lộ RT-B.
        return safeRetryResultUnderReviewedPolicy()

    // Không có implicit 'old token still valid'.
    return INVALID_GRANT
```

`stronglyProvenSameCommittedOperation` and `safeRetryResultUnderReviewedPolicy` are **security requirement placeholders**, not built-in library APIs. If a product has no way to prove this safely, **do not implement the branch that returns RT-B**. Consider whether a "grace" that only returns a result without a successor solves the UX problem; if not, it is better to use strict mode and Client coordination.

### 11.4. Atomicity of transition and retry record

If the retry record is committed separately after RT-A is already consumed, a failure between the two writes can leave the request without context. If idempotency is to be supported, the retry record and consumed state must be designed to be **consistent in commit, version, and retention**, without creating a window with two current generations.

## 12. Client-side single-flight: resolving contention before reaching the AS

The **preferred measure** is usually to reduce duplicate refresh requests at the Client rather than opening additional permission to use old tokens at the AS.

### 12.1. Single process

```typescript
// Pseudocode TypeScript, bỏ qua chi tiết HTTP/client SDK và storage.
let refreshInFlight: Promise<TokenPair> | null = null;

async function getFreshTokens(): Promise<TokenPair> {
  if (accessTokenIsFresh()) {
    return readStoredTokenPair();
  }

  if (refreshInFlight !== null) {
    return refreshInFlight;
  }

  refreshInFlight = refreshAndAtomicallyStoreCurrentPair();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}
```

**Point to check:** the check for whether the token is still fresh and the creation of `refreshInFlight` must sit inside the **exact critical section**. In a multi-worker/thread environment, real concurrency primitives are needed; the code snippet does not automatically resolve every race.

### 12.2. Multiple browser tabs

A `refreshInFlight` variable in tab A is not shared by tab B. Options may include:

- A **BFF** architecture that holds the refresh token and performs rotation on the backend, avoiding multiple tabs directly holding the RT.
- Web Locks/BroadcastChannel or platform-supported coordination mechanisms, with handling for when a tab crashes.
- A shared worker/central token manager if the architecture supports it and it has been security-reviewed.
- Checking generation/version on write so as **not to overwrite a new RT with an old token**.

Do not store refresh tokens in a public broadcast channel or postMessage to an untrusted origin merely to synchronize.

### 12.3. Multiple BFF replicas

A backend may have dozens of instances simultaneously serving one session. A mutex inside one pod is not enough. Needed:

- **Distributed single-flight** or a transaction lock per session/family.
- Shared storage with **compare-and-swap** when updating the current token pair.
- Generation/version to discard late-arriving responses.
- Timeout/lease bounds and a fencing mechanism so an old lock holder cannot overwrite state.
- Recovery when a pod crashes between the refresh request and writing the successor token.

**Do not use a Redis lock as the sole proof that an AS rotation was valid**; the AS still needs its own atomic state transition. Client coordination helps reduce errors, but does not replace the AS's security checks.

## 13. Out-of-order responses and preventing overwriting the new RT

A Client storage record should have a version/generation if the design supports it:

```json
{
  "session_id": "session-42",
  "refresh_generation": 8,
  "access_token_expiry": 1893456000,
  "storage_version": 31
}
```

The refresh response is applied conditionally:

```text
read current session record (version=31, generation=8)
perform one refresh to generation=9
CAS write only if current version still 31 and generation still 8

if another process already committed generation=9:
    discard stale response, reload latest
```

If the Client does not know the server generation, it can still use a **local monotonically increasing storage version** to prevent out-of-order overwrites. However, a local version only protects Client storage; the AS remains the authority deciding which refresh token is truly CURRENT.

### 13.1. Losing RT-B after the AS has committed

This is not a situation that can always be rescued with local CAS. If the RT-B response never reached the device, the Client has no new credential to continue. The safe option may be **re-login**.

The system may seek to improve UX through a reviewed network retry protocol, sender binding, and state recovery, but must not unconditionally return RT-B to every request carrying RT-A.

## 14. Grace period and sender constraints: mTLS/DPoP

### 14.1. Bearer-only refresh token

With a Bearer refresh token, **anyone holding the token string can attempt to use it** at the token endpoint, subject to Client/grant conditions. For a public Client, `client_id` alone does not prove the sender is the legitimate device. A grace window for an old RT can create a window for an attacker to race for the successor.

### 14.2. Sender-constrained refresh token

If the token is bound to a key/certificate, the request needs to provide proof that the AS can verify. Examples:

- **mTLS** per RFC 8705 with a certificate/key registered and bound according to the profile.
- **DPoP** per RFC 9449, where a proof demonstrates possession of the key and must pass checks for method/URL, lifetime, `jti`, and nonce when applicable.

A stolen `RT-A` token **without the key** will be harder to use. However:

- The key itself can also be compromised.
- Proof replay can occur if the AS does not check replay protection.
- Two requests from **the legitimate device itself** can still be concurrent refreshes.
- Sender constraint does not solve out-of-order responses and lost RT-B.
- The AS must still check expiry, revocation, Client/grant binding, and rotation semantics.

**Do not define "same IP = same sender".** NAT, mobile networks, proxies, and attackers on the same network make IP address a weak signal that cannot substitute for cryptographic binding.

### 14.3. For confidential Clients using a secret

A Client secret authenticates the application/backend, but if multiple instances share the same secret, it **does not distinguish which request is a legitimate retry and which is an attacker who obtained both the secret and RT-A**. Therefore, the same Client authentication alone does not qualify for returning the successor.

## 15. Grace duration, refresh family, and expiration policy

A policy schema may define the limits:

```yaml
# Config minh họa, không phải YAML OAuth chuẩn.
refreshRotation:
  mode: STRICT
  absoluteFamilyLifetimeSeconds: 2592000
  inactivityTimeoutSeconds: 604800
  duplicateHandling:
    enabled: false
    maximumWindowSeconds: 0
    requireVerifiedSenderBinding: true
  replayResponse:
    revokeFamilyOnConfirmedReuse: true
```

If an application already has a security-reviewed **bounded retry mode**, the configuration must specify:

- Maximum W, measured in **server time**, not extended upon retries.
- Mandatory Client/sender/transaction evidence.
- Whether replaying a response containing a new credential is permitted; default **no** when strong protection mechanisms are lacking.
- State when the window expires or the family is revoked.
- Retention duration for consumed token relationship/reuse evidence.
- Behavior when DB/cache/clock are inconsistent.
- Metrics and alert thresholds to know whether grace is being exploited.

### 15.1. Validity limits

The decision boundary can be described as:

```text
effective_retry_deadline = min(
    committed_at + max_grace_window,
    absolute_family_expires_at,
    idle_deadline_if_applicable
)
```

**Do not use W to add extra time to a refresh token's expiry.** If the family is already expired/revoked, a retry must not be valid simply because it is still within W.

### 15.2. Using accurate time

- Store timestamps in UTC or Unix epoch with explicit units.
- Compare `now >= retry_deadline` to handle boundaries under a single convention.
- Do not take a `Date` header or Client-declared timestamp to extend grace.
- If AS nodes have clock skew, it may be necessary to use the commit timestamp or a trusted storage clock.
- For multi-region, ensuring ordering/consistency matters more than "all nodes having NTP".

## 16. Must not escalate scope, audience, or lifetime through grace

A token family holds the permissions granted to the Client. Upon refresh, the AS continues checking grant constraints.

Example:

```text
family F:
    client_id   = tasks-web
    scope       = tasks:read
    audience    = https://tasks-api.example.com
    absolute_at = 2027-01-01T00:00:00Z
```

A retry within grace **must not**:

- Request `tasks:delete` when the family was only granted `tasks:read`.
- Switch audience to `billing-api` without appropriate authorization.
- Extend the absolute family deadline.
- Bypass grant revocation or Client disablement.
- Convert a refresh token type into an access token used at the RS.

Even the initial refresh must not expand scope beyond the original grant per RFC 6749. **Grace is duplicate-request handling**, not a new authorization grant.

## 17. Impact on opaque access tokens and introspection at the RS

When a refresh succeeds, the AS may issue a new **opaque access token**. The RS cannot infer the refresh generation solely from the shape of the opaque string; it must verify the token via AS introspection or a contracted trust mechanism.

### 17.1. Access token introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_access_v2_demo&token_type_hint=access_token
```

Illustrative response:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

The RS must check **active, trusted issuer/AS, audience, scope, expiration, and object/tenant policy**. An `active=true` result does not permit sending a refresh token directly to the RS.

### 17.2. Grace for refresh tokens is not grace for access tokens

- If the old access token has expired, the RS must not automatically extend `exp` by W seconds just because the Client is refreshing.
- If the refresh response is lost, a new access token may already have been issued by the AS; it simply may not have reached the Client.
- If a replay causes the AS to revoke the family/grant, existing access tokens may also be invalidated under a **cascade policy**; RS introspection caching can delay revocation enforcement.
- If the AS cannot query token state due to an outage, the RS must **fail closed** when there is no cache still valid under policy; do not infer "grace is open so let it pass".

**The RS does not need to know the refresh request's idempotency key** to protect Tasks API endpoints. The RS only needs to check trusted metadata/token state and permission to perform the operation.

## 18. Grace versus JWT access tokens and sender-constrained tokens

| Topic | Opaque access token | JWT access token |
|---|---|---|
| Verification at RS | Introspection (may be cached) or equivalent trust mechanism. | Local verification of signature/claims/profile, optionally combined with online state. |
| Where does rotation grace apply? | **Refresh token at AS**, not opaque access token at RS. | Still **refresh token at AS**, not JWT access token. |
| Access token revocation after family compromise | AS can flip `active`; RS cache introduces delay. | Offline JWT may remain usable until `exp` without status check/blocklist/epoch. |
| Audience/scope | RS checks independently of grace. | RS checks independently of grace. |

If the AS issues a JWT access token per RFC 9068, the RS must not accept a JWT signed for the wrong audience to call another API, even if the Client's refresh grant has a grace period.

### 18.1. Sender-constrained access tokens differ from refresh token binding

Token binding at the RS (DPoP/mTLS) helps reduce the abuse of a leaked **access token**. Refresh token binding at the AS is a separate concern: the AS must verify proof when the Client **refreshes**. Do not assume "the access token is DPoP-bound" means the refresh endpoint has verified DPoP properly.

## 19. Multi-node AS, Redis, and consistency

A production system may run multiple AS pods and distributed Redis/databases:

```text
Client A --> AS Node 1 --> DB primary
Client A --> AS Node 2 --> Redis replica / DB replica
```

If Node 1 has committed RT-A as consumed but Node 2 reads an un-updated replica, Node 2 might think RT-A is still `CURRENT` and issue RT-C. **A grace period does not fix this consistency bug**, and can even mask a double-use bug.

### 19.1. Mandatory state source

- The **authoritative store** determines family generation/current digest/consumed state.
- The RT-A → RT-B transition must be atomic per family key/partition.
- Cache is only an acceleration layer; new tokens must not be issued based on a stale cache hit.
- In multi-region setups, use leader/partition routing or a consistency model strong enough for one-time consumption.
- Replication lag and failover must be tested under realistic concurrent refresh traffic.

### 19.2. Compare-and-set and fencing

One protective approach:

```text
UPDATE refresh_family
SET current_generation = current_generation + 1,
    current_digest = :digest_of_RT_B,
    version = version + 1
WHERE family_id = :F
  AND current_generation = :expected_generation
  AND current_digest = :digest_of_RT_A
  AND version = :expected_version
  AND revoked_at IS NULL
  AND absolute_expires_at > :trusted_now;
```

This SQL statement **illustrates only part of the conditions**: the implementation needs to enforce idle expiry, Client binding, grant policy, persistence of the consumed relation, and the transaction for the new token. The core point is **a single successful CAS**, while other requests receive a conflict/re-read state instead of issuing RT-C on their own.

If a distributed lock is used, it must have **lease/fencing** and be fail-safe, yet a lock does not replace a transaction/CAS. When an old lock holder wakes up after a pause, it must not overwrite new state.

### 19.3. Retry records also need consistency

If the AS wants to recognize a duplicate request within W seconds, the mapping from the consumed token to the rotation operation must be read consistently. If the retry record exists only in Node 1's L1 memory, a retry hitting Node 2 may yield a different result; the architecture must define this handling path.

## 20. Grace, cache TTL, and revocation are not the same window

Three windows are often confused:

| Window | Question | Control point |
|---|---|---|
| **Rotation grace W** | Should a consumed RT just re-presented receive special handling? | AS token endpoint, family state. |
| **AS token-store cache TTL** | How stale can the copy of token metadata at the AS be? | AS store/read/invalidation. |
| **RS introspection cache TTL** | How long can the RS use an old `active` result? | RS validation/revocation SLO. |

A family revocation command must **override all three** per policy: disallow retries within grace after revocation, make the AS see the new grant state, and block access tokens at the RS within the committed limit.

### 20.1. Revocation mid-grace window

```text
T0   RT-A -> RT-B, bắt đầu retry window W.
T0+1 Admin revoke family F.
T0+2 Client retry RT-A, vẫn dưới W.
```

**Result:** Disallow the refresh. Family revocation is a stronger boundary than a retry exception. Do not return RT-B from a cached response once the family has been revoked.

### 20.2. Invalidation and stale reads

If the cache still shows RT-A in `CURRENT` state after consumed commit, a subsequent request can be processed as a first-time refresh. There must be **state version/consumed marker/CAS** in the authoritative store; merely calling `DEL` on a Redis key during rotation does not prevent an old read from writing back stale state.

### 20.3. Negative cache and AS errors

A DB timeout or Redis miss is not proof that `RT-A` is invalid or still current. The AS should return an appropriate service error and **not issue new tokens by guessing**. Do not create a special grace "accept all RTs when cache fails".

## 21. Handling responses, timeouts, and OAuth error codes

Errors from the token endpoint can fall into multiple classes. The Client should distinguish:

| Situation | Typical error/response | What the Client should do |
|---|---|---|
| First refresh valid | HTTP 200, new access token and successor RT if rotating. | Store atomically, replace old RT. |
| RT already consumed, outside grace | Typically `invalid_grant`. | Stop retrying old RT; handle family/re-auth per policy. |
| RT already consumed, in strict mode | Typically `invalid_grant`; may trigger reuse policy. | Do not assume it is merely a network error; reauthorization may be needed. |
| Strongly recognized idempotent retry | Response **depends on reviewed contract**, no new mandatory OAuth code. | Do not treat it as a second rotation. |
| Wrong Client secret/authentication credential | `invalid_client`. | Fix credential/method; do not rotate RT to solve auth errors. |
| Client not permitted to use refresh grant | `unauthorized_client`. | Check Client registration/policy. |
| Requested scope invalid | `invalid_scope`. | Do not request scope exceeding grant. |
| AS/token store timeout or 5xx | No reliable result. | Retry in a controlled manner, aware of ambiguous commit risk. |
| Client request timeout after sending | Unknown whether AS committed. | Check recovery policy; do not infinitely retry RT-A. |
| Family already revoked/expired | Typically `invalid_grant`. | End session or re-authorize per product. |

Example response rejecting RT-A:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

The AS should not disclose "RT-A was already used by an attacker at IP address X at 10:00:01" in the public error response. Detailed reasons belong in **access-controlled internal audit logs**.

### 21.1. Do not mechanically turn timeouts into `invalid_grant`

If the AS has not returned a result due to a timeout, the Client has no proof that the RT was consumed or invalid. Conversely, immediately retrying the old RT is not guaranteed safe. The Client should have a policy:

- Single-flight; do not generate parallel retries.
- Backoff/jitter for transient connection errors when the profile permits.
- A cap on attempts and the ability to fall back to reauthorization.
- Do not repeat the old refresh token after a new successor token has already been stored.
- Do not use an expired access token at the RS just because refresh is failing.

### 21.2. HTTP POST retries must be controlled

A middleware that automatically retries every POST upon seeing a 502 can unintentionally replay refresh requests. Retries must be configured according to the **refresh rotation protocol**, not a generic HTTP retry policy.

## 22. DPoP proof, replay window, and grace: avoid confusing multiple "windows"

A system using DPoP has additional time and replay constraints on the **proof JWT**, such as `iat`, `jti`, and a nonce if required by the AS. These limits are **not identical** to refresh token grace.

| Mechanism | What needs to be protected? |
|---|---|
| Refresh rotation | Prevent an old refresh token from creating multiple valid transitions. |
| Grace/retry handling | Whether to handle a duplicate request very close to commit; on what verification basis? |
| DPoP proof replay prevention | Prevent the same copied proof from being reused outside policy. |
| Token lifetime | RT/family is no longer valid after deadline or revocation. |

A DPoP proof that is valid by `iat`/`jti` does not by itself allow an already consumed RT-A to be reused. If an attacker can sign a new proof with the **same compromised key**, the AS must still rely on family state and reuse policy.

### 22.1. Binding Client/session is not just by User-Agent

IP, User-Agent, language, geolocation, and cookies can assist anomaly detection, but are **insufficient** to prove a request is a duplicate from the legitimate party. Do not enable bypassing replay detection based solely on "looking like the same device" from easily spoofed fields.

## 23. Threat model: what does the attacker possess?

When evaluating grace, it is necessary to state clearly which assets an attacker may possess.

| Attacker has | Risk when grace exists | What needs checking |
|---|---|---|
| Only knows Client ID | Insufficient to use RT without credential. | Do not treat Client ID as an authentication secret. |
| Has a copy of Bearer RT-A | Can send requests within W after rotation. | Strict mode or sender constraint; do not return successor for plain old RT. |
| Has RT-A and Idempotency-Key | Can forge a retry with the same key. | Key is not authentication; restrict response replay. |
| Has RT-A and shared Client secret | Can pass backend Client authentication. | Secret compromise response, binding, rotate credentials, revoke family. |
| Has RT-A and DPoP private key | Can generate new proofs despite sender constraint. | Reuse detection and incident policy are still required. |
| Controls a browser tab | Can trigger concurrent refreshes or steal storage via XSS. | BFF, XSS defenses, coordination, and session isolation. |
| Controls an AS replica/cache path | Can cause stale reads/overwrites if trust boundaries are weak. | CAS, versioning, least privilege, and auditing. |

### 23.1. Attacker uses old token right inside W

If policy gives RT-A "continued usability for 3 seconds", the attacker does not need to crack the token; they only need to **send RT-A quickly**. A short duration reduces the window of opportunity but does not make it zero, especially if the attacker has automated the abuse.

### 23.2. Attacker obtains the successor during grace

This is a very dangerous case: the system inadvertently uses `RT-A` as a "ticket to retrieve RT-B". If the attacker receives RT-B and the Client also holds RT-B, both sides can race to refresh afterward. Rotation may detect reuse in the future, but **the vulnerability has already enabled access to the successor**.

### 23.3. Grace erases security signals

If the system logs every reused RT during grace as a "normal retry", the SIEM cannot see a cluster of anomalous events. Even when deciding not to revoke the family within a bounded window, **telemetry is still required to distinguish retry, duplicate, and suspected replay** at the permitted granularity.

## 24. Risk assessment across the three policies

| Criterion | Strict rotation | Bounded idempotent handling | Unconditional overlap |
|---|---|---|---|
| One-time transition | Clear. | Must be preserved. | Easy to create branches if implemented wrongly. |
| Reuse detection | Strongest in the bearer rotation model. | Can degrade if retries are misclassified. | Delayed/ignored during W. |
| Lost-response recovery | Poor, often requires reauth. | Can be better with sufficiently strong evidence and a recovery protocol. | Better UX but high risk. |
| AS complexity | Moderate. | High: idempotency, binding, result protection, consistency. | Looks simple, but full of race/security traps. |
| Suitability for public bearer Clients | Solid baseline. | Only with clear threat review and no lowering of replay detection standards. | Usually a risky choice; should not be the default. |
| Client single-flight needed | Strongly recommended. | Still needed. | Still needed to avoid abuse and state divergence. |
| Audit/metrics | Reuse is easy to identify. | Must distinguish proven duplicates from suspicious reuse. | Needs monitoring for risks ignored during W. |

**Preferred design direction:** fix Client concurrency first; use strict rotation combined with sender constraints when appropriate; only consider specialized retry grace when there is a threat model, verification criteria, a policy not to return credentials to untrusted callers, and strong testing. Do not use "users frequently get logged out" as sufficient reason to bypass replay detection.

## 25. Case study: multi-replica BFF and mobile Client

### 25.1. Architecture

Illustrative system:

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Web BFF Client: `tasks-web-bff`, confidential Client.
- Mobile Client: `tasks-mobile`, public Client using Authorization Code + PKCE.
- Access token: opaque, 5-minute TTL, Tasks API audience.
- Refresh token: family-based rotation, 30-day absolute expiry, 7-day idle timeout.
- RS verifies opaque tokens via introspection, with positive caching per revocation SLO.

Numbers are **illustrative scenarios**, not default parameters recommended by standards.

### 25.2. Two BFF replicas refresh simultaneously

```text
10:00:00.000  BFF-1 lấy RT-A cho session-42.
10:00:00.001  BFF-2 cũng lấy RT-A từ bản sao cache.
10:00:00.020  BFF-1 gửi refresh RT-A.
10:00:00.021  BFF-2 gửi refresh RT-A.
10:00:00.040  AS commit RT-A consumed, RT-B current.
10:00:00.042  BFF-2 tới AS sau commit.
```

If the AS enforces strict rotation, BFF-2's request is reuse. The AS cannot be certain this is merely a duplicate from BFF-1, especially if credentials were compromised.

**Root fix:** the BFF uses distributed single-flight and shared-storage CAS per session/family, avoiding two refresh requests reaching the AS. If the Client architecture still needs a retry protocol, the design must be security-reviewed and must not let BFF-2 create RT-C using only RT-A.

### 25.3. Mobile loses response

```text
Mobile gửi RT-M1.
AS commit RT-M1 -> RT-M2.
Network rớt, response RT-M2 không tới mobile.
Mobile chỉ còn RT-M1.
```

Mobile cannot compute RT-M2 itself. A grace allowing RT-M1 to retrieve RT-M2 could rescue UX, but **if an attacker ever copied RT-M1 they could also request RT-M2**, a serious risk. The AS may require mobile to reauthorize when recovery lacks sufficiently strong guarantees.

### 25.4. Reuse outside the window

If RT-M1 is resubmitted after being consumed and after the retry deadline, the AS handles it according to the reuse policy. It may revoke the active family token RT-M2 because it does not know which request is legitimate.

A system with sender constraints and sufficient evidence might evaluate the situation differently, yet must not silently ignore the event.

### 25.5. When the user/admin revokes the family

If mobile loses the device, an admin revokes the family right in the middle of the grace window. **RT-M2 must no longer be returned**, even if the retry request is still within W. The AS must check family/grant status at the final decision.

### 25.6. How does the RS handle access tokens?

Tasks API only accepts access tokens with the right audience/scope. It does not accept RT-M1/RT-M2 and does not open an access-token grace tied to refresh retries. If family revocation cascades to access tokens, a fresh introspection may return `active=false`; RS caching must be bounded by the revocation SLO.

## 26. Test design: beyond the happy path

### 26.1. Test matrix

| # | Scenario | Security expectation |
|---|---|---|
| 1 | RT-A current, valid Client/grant. | One valid transition to RT-B. |
| 2 | Two RT-A requests to the same AS instance. | Does not create two valid successors. |
| 3 | Two RT-A requests to two AS instances. | CAS/transaction allows only one commit. |
| 4 | Second RT-A request after commit, strict mode. | Reuse policy; do not issue RT-C. |
| 5 | Retry RT-A within grace, no evidence of same operation. | Reject; do not issue successor. |
| 6 | Retry RT-A within grace, idempotency evidence accepted per policy. | Do not rotate again; response does not leak RT-B to an unauthorized caller. |
| 7 | Retry exactly at `retry_deadline`. | Window has expired per `now >= deadline`. |
| 8 | Retry 1 ms after deadline. | Reuse policy, do not extend W. |
| 9 | Multiple retries within W. | Do not extend deadline, do not create multiple successor responses. |
| 10 | Attacker knows RT-A, does not know idempotency key. | Must not receive RT-B using a self-generated key. |
| 11 | Attacker knows RT-A **and** key. | Must not receive RT-B solely via the key. |
| 12 | Attacker has RT-A but lacks the bound DPoP key. | AS rejects proof/binding. |
| 13 | Attacker has both RT-A and DPoP key. | Rotation/reuse policy still protects; do not treat sender constraint as absolute. |
| 14 | Wrong Client secret, valid RT-A. | `invalid_client`, do not issue token. |
| 15 | Token does not match Client/grant. | Reject, do not leak token ownership. |
| 16 | RT-A revoked during grace. | Do not issue, do not return cached successor. |
| 17 | Family hits absolute expiry during grace. | Do not issue. |
| 18 | Family exceeds idle timeout during grace. | Do not issue. |
| 19 | Client disabled between two requests. | Do not issue based on old cached result. |
| 20 | Requested scope expands beyond grant. | Do not escalate permissions. |
| 21 | Requested resource/audience not permitted. | Do not shift authorization to another API. |
| 22 | AS commits RT-A→RT-B then response is lost. | Do not automatically accept RT-A; recover per policy. |
| 23 | AS crashes before commit. | Do not return successful token; state is not half-rotated. |
| 24 | AS crashes after commit, before response. | RT-B is current; do not spawn a second successor on retry. |
| 25 | DB unavailable and only stale cache remains. | Fail closed, do not decide current using stale data. |
| 26 | Redis replica has not yet seen RT-A consumed. | Atomic authoritative check blocks double-use. |
| 27 | AS node clocks skewed by 2 seconds. | Do not extend W beyond policy; check against trusted clock/commit source. |
| 28 | Out-of-order refresh responses. | Client storage does not overwrite new token with old token. |
| 29 | Two browser tabs refresh concurrently. | Client coordination/single-flight reduces duplicates; AS still blocks double-use. |
| 30 | BFF replica crashes while holding distributed lock. | Lease/fencing and CAS allow recovery without producing wrong state. |
| 31 | Admin revokes family concurrently with refresh. | Commit order is clear; do not issue successor after revoke boundary. |
| 32 | Grant revoked after rotation. | Retry does not restore revoked permissions. |
| 33 | Stale AS cache overwrites consumed marker. | Version/CAS prevents resurrecting RT-A. |
| 34 | Backup restored from before rotation. | Do not restore RT-A as current if reliable consumed state already exists. |
| 35 | Access token introspection after family revoke. | RS satisfies cascade/TTL per SLO. |
| 36 | Client sends refresh token to RS. | RS rejects wrong token type/profile. |
| 37 | Client retry storm from continuous 502s. | Backoff, rate limit, do not issue infinitely. |
| 38 | Observability under high load. | Log reason codes, do not log raw tokens/secrets. |

### 26.2. Barrier race test

```text
Arrange:
    Family F, RT-A CURRENT, generation 1

Task 1:
    enter refresh(RT-A)
    pause just before authoritative commit

Task 2:
    enter refresh(RT-A) on a different AS node

Release both:
    assert exactly one commit RT-A -> RT-B
    assert no second successor generation from RT-A
    assert replay policy applied to losing request
    assert family state/version monotonic
```

### 26.3. Lost response test

```text
AS commits consume RT-A and persist RT-B
Drop HTTP response after commit
Client retries RT-A

Strict mode:
    assert no RT-B is disclosed to replay solely via RT-A
    assert reuse handling follows configured policy

Reviewed idempotent mode:
    assert strong same-operation proof is required
    assert no new successor is created
    assert no response credential leaks across sender/client context
```

### 26.4. Real replay test within grace

Create a request from an attacker context carrying a copy of RT-A at a timestamp within W. If the system only checks the time window and allows it, the test must **FAIL as a security design risk finding**, not be treated as an expected happy path.

If the system intentionally permits overlap, the test must clearly reflect the accepted residual risk, compensating controls, and threat-model sign-off; do not hide this behavior under the label "retry recovery".

## 27. Observability and alerting when grace exists

Metrics must be sufficient to distinguish UX incidents from signs of token compromise:

| Metric / audit | Why it is needed |
|---|---|
| `refresh_rotation_success_total` | Track the number of valid transitions. |
| `refresh_reuse_detected_total` | Measure reused consumed tokens. |
| `refresh_duplicate_candidate_total` | Measure duplicate requests near commit. |
| `refresh_idempotent_retry_accepted_total` | Count retries accepted by policy, not merged with fresh refreshes. |
| `refresh_grace_window_reject_total` | Detect expired requests or requests lacking evidence. |
| `refresh_family_revoked_on_reuse_total` | Assess security and UX impact. |
| `refresh_concurrent_conflict_total` | Find Clients performing parallel refreshes. |
| `refresh_network_ambiguous_total` | Estimate lost responses/timeouts. |
| `refresh_sender_binding_failure_total` | Detect DPoP/mTLS mismatches or attacks. |
| `refresh_store_cas_conflict_total` | Measure transaction and replication contention. |
| `refresh_absolute_idle_expired_total` | Distinguish natural expiration from replay. |
| `refresh_reauth_required_total` | Assess user impact. |

**Do not log raw refresh tokens, access tokens, Client secrets, private keys, live JWT proofs, or the full `Authorization` header.** Operation IDs, permitted internal family IDs, state versions, Client types, reason codes, and UTC timestamps with access controls may be used.

### 27.1. Priority alerts

- Reuse rate spikes sharply after a Client or AS deployment.
- A family has a reused RT from multiple sender contexts violating policy.
- Accepted idempotent retries increase unusually without a corresponding increase in Client concurrency.
- Rotation count > 1 for the same token generation.
- The system returns a successor RT to a request lacking sufficient evidence within grace.
- The grace deadline is extended due to consecutive retries.
- Revocation/expiry fails to block requests within the retry window.
- AS failover causes consumed state to roll back in version.

## 28. Grace period design review checklist

Before deploying, security and product teams should answer:

1. **Is grace at the AS truly necessary?** Have single-flight and atomic client storage been tried?
2. **Which Client types are affected?** Public bearer, confidential backend, sender-constrained?
3. **What exactly does grace mean?** Only detecting duplicates, returning the same result, or accepting the old RT for reuse?
4. **Who is considered the same request?** Is there cryptographic proof, or only IP/User-Agent/idempotency key?
5. **Is RT-B ever returned to a party who only knows RT-A?** If yes, the risk is very high.
6. **Can one generation spawn multiple successors?** Must be no, unless a special model designed with corresponding security reasoning.
7. **What is W, and how does it start and end?** Are server commit timestamp and an immutable deadline used?
8. **Do absolute/idle expiry and revocation override grace?** Must be yes.
9. **Are Client/grant/sender bindings re-verified?** Must be yes.
10. **Does the AS transaction/CAS prevent multi-node double-use?** Verify with race tests.
11. **Can a stale AS cache/replica make an old token current again?** Must be prevented.
12. **Is there a safe recovery solution for a lost response after commit?** If not, require reauth.
13. **Is the family revoked after reuse?** Detection and handling rules must be consistent.
14. **Does telemetry avoid leaking tokens?** It must distinguish retry, suspicious replay, and error.
15. **Has conformance to RFC 9700/committed profiles been assessed?** Do not label as compliant based solely on intent.
16. **Is there a procedure to tighten/remove grace if exploited?** Configuration, rollout, and rollback must be tested.
17. **Does the RS still verify opaque access tokens via introspection, audience/scope/expiry?** It must not be affected by the refresh grant's grace.

## 29. Misconceptions that easily cause vulnerabilities

| Misconception | Correct understanding |
|---|---|
| "A grace period is an OAuth 2.0 requirement." | There is no mandatory standard W in RFC 6749/9700. |
| "Letting RT-A live 5 more seconds is completely safe." | An attacker with RT-A can also use it within W. |
| "Grace only applies to legitimate user requests." | The AS may not distinguish legitimate retries from malicious replays. |
| "Having the same Client ID means the same sender." | Client ID is not cryptographic proof; secrets can also be leaked. |
| "Idempotency-Key makes old RT-A safe." | The key is not authentication; it can be copied or forged. |
| "If they have RT-A, return RT-B to recover UX." | This may hand the successor to an attacker who stole RT-A. |
| "Grace allows rotating RT-A to RT-C again." | Creating multiple successors breaks one-time transition and replay detection. |
| "Retries reset the grace timer." | The deadline must be fixed at commit; it must not slide indefinitely. |
| "PKCE protects a stolen RT-A." | PKCE protects the authorization code, not replacing sender constraint/rotation of refresh tokens. |
| "DPoP/mTLS makes every retry safe." | Keys can be compromised; family state and replay protection are still needed. |
| "A Redis cache hit showing RT-A active is enough to rotate." | An authoritative atomic state transition is required. |
| "When the AS errors, let old RT-A pass via grace." | An outage is not proof of a valid token; fail closed. |
| "Grace can exceed the absolute deadline." | Expiration/grant revocation are hard boundaries. |
| "Grace lets old access tokens remain usable." | The RS verifies access tokens independently; expiration is not extended. |
| "Every timeout must be retried immediately." | It may already have committed; retrying risks becoming reuse. |
| "Last arriving response writes the latest token." | Response order does not guarantee generation; version/CAS is required. |
| "Reused tokens within grace do not need logging." | It could be an attacker; access-controlled telemetry is still needed. |

## 30. Self-check questions

**1.** The AS committed RT-A → RT-B, but the Client lost the response. Why might retrying RT-A be treated as a replay?  
**Answer:** RT-A is already consumed; the AS only sees an old token reappearing. It cannot always distinguish a legitimate request caused by network loss from an attacker who copied RT-A.

**2.** Is a grace period a mandatory standard parameter in OAuth 2.0?  
**Answer:** No. RFC 9700 describes refresh token rotation and replay detection, but does not define a default duration allowing reuse of an old RT.

**3.** If RT-A is freely accepted for an extra 10 seconds after rotation, what is the risk?  
**Answer:** An attacker possessing RT-A can exploit those 10 seconds to request new tokens, while replay detection is weakened.

**4.** Can `Idempotency-Key` be treated as proof of a legitimate Client?  
**Answer:** No. The key is a request-correlation tool; it is not a credential and can be copied/replayed.

**5.** When a retry is recognized under policy, may the AS create RT-C from RT-A?  
**Answer:** It should not. Idempotency must preserve **one transition** of RT-A; it must not create a second independent successor.

**6.** RT-A is already consumed, but the family was just revoked by an admin within W. May RT-B be returned from a cached response?  
**Answer:** No. Revocation overrides all retry exceptions; do not issue or disclose credentials of a revoked family.

**7.** Does PKCE automatically protect a refresh token on an SPA after the code exchange completes?  
**Answer:** No. Rotation policy or sender constraint and secure storage/architecture appropriate to the Client type are required.

**8.** Two BFF pods use the same RT-A. Does a mutex in pod A resolve contention?  
**Answer:** Not yet. Cross-pod coordination and CAS/shared store are needed; the AS must still enforce one-time consumption.

**9.** An AS replica reads RT-A as active from a stale Redis after another node already committed RT-B. What must prevent it from issuing RT-C?  
**Answer:** Authoritative transaction/CAS/version and consistency routing, rather than relying on cache hits or grace.

**10.** The token family has 1 second left until absolute expiry, while W has 5 seconds left. May a refresh happen after the absolute deadline?  
**Answer:** No. Grace does not extend the family lifetime.

**11.** For an opaque access token past its `exp`, will the RS grant an extra W seconds because the refresh token is retrying?  
**Answer:** No. RS validation is independent; opaque access tokens must be checked via introspection/trusted metadata and expiration.

**12.** An attacker has RT-A but does not have the DPoP private key when the AS requires binding. Can they use RT-A?  
**Answer:** No, if the AS implements and verifies proofs properly. However, if both RT-A and the key are compromised, rotation/reuse detection is still necessary.

**13.** Why is "confirmed same IP/User-Agent" not enough to return RT-B?  
**Answer:** Those attributes can be shared/spoofed and do not prove the same transaction or valid key possession.

**14.** Can a lost response after commit always be resolved safely?  
**Answer:** No. In some cases reauthorization is the right choice if the successor cannot be recovered without exposing credentials.

## 31. Standards references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, Client binding, token response, and `invalid_grant` error.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security requirements for refresh tokens, rotation and sender constraint, replay detection, expiry limits.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): invalidating refresh/access tokens, impact on related tokens.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE for Authorization Code; does not replace protection of stolen refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS verifying opaque access tokens via `active` and metadata, distinct from refresh token rotation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access tokens and RS errors, do not send refresh tokens as access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and sender constraint when using mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof of key possession, replay protection, and binding tokens to the sender.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting access tokens to resources/audiences approved by the AS.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying JWT access tokens at the RS, distinct from refresh token family state at the AS.

**Summary:** A **grace period** in refresh token rotation is an optional mechanism intended to handle retry/duplicate situations close to when the AS has consumed a refresh token. A secure design must preserve **atomic one-time transition, Client/grant/sender binding, absolute/idle expiry, revocation, replay detection, and an immutable time limit**. In particular, **a successor refresh token must not be returned by default to someone who only holds the old token**, as that could be an attacker. Improving the Client with **single-flight, atomic token storage, and out-of-order response protection** is generally safer than widening the acceptance window for an old RT. After a refresh, the RS still verifies the **opaque access token** via introspection and checks audience, scope, expiration, revocation status, and resource permissions as normal.
