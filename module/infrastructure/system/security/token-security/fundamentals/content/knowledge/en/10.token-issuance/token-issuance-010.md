# Handling Repeated Token Issuance Requests

## 1. Why Can the Same Token Issuance Request Appear Multiple Times?

In the **Token issuance** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, the authorization server (AS) issues access tokens and, in applicable flows, refresh tokens after authentication and authorization checks. Tokens can be JWT or opaque; resource servers use JWT/JWKS or introspection to verify issuer, audience, expiration, scope, and status. Even before API token verification, the **token issuance** process faces a tricky problem: **what happens when the same request reaches the token endpoint twice?**

For example, the `orders-worker` system needs a token with `aud=inventory-api`, `scope=inventory.read`. The client POSTs to the token endpoint, the AS issues the token, yet the connection drops **after the AS commits the result, before the client receives the response**. The client does not know whether the request succeeded and may retry. Another scenario: two instances share a refresh token and simultaneously request a refresh. There are also attackers deliberately re-sending captured authorization codes or refresh tokens.

These situations look outwardly like "repeated requests," yet must be handled **differently depending on the grant and credential**:

- A repeated `client_credentials` request may yield **two valid access tokens**; there is no standard guarantee that both responses will be identical.
- An `authorization_code` **may be exchanged for tokens only once**; a second request with an already-used code must be rejected.
- A refresh token under **rotation** can typically be used for **only one exchange**, after which it is replaced by a new refresh token; re-sending the old one may be treated as a replay attempt.
- With the **device authorization grant**, polling the token endpoint repeatedly before user approval is an **expected part of the protocol**, yet must respect the polling interval and `slow_down` errors.

Therefore, the safe answer is neither "every POST request must be idempotent" nor "every repeated request is an attack." You must consider **grant type**, credential state, and committed results at the AS.

### Lesson Objectives

1. Distinguish **retry**, **duplicate**, **concurrent request**, **idempotency**, and **credential replay**.
2. Decide when to retry a token request and when to restart the authorization flow.
3. Explain the **single-use** requirement for authorization codes and refresh token rotation.
4. Design **single-flight** execution, secure token storage, and atomic update mechanisms to avoid refresh races.
5. Design an AS that handles token issuance correctly across multiple nodes and network failures.
6. Test repeated token issuance while preserving scope, audience, key material, and user/service permissions.

## 2. Distinguishing Easily Confused Concepts

| Concept | Meaning | Example | Typical Handling |
| --- | --- | --- | --- |
| **Retry** | Client actively tries again after an error or missing response | HTTP timeout requesting a token | Retry only per grant and error semantics; bounded attempts |
| **Duplicate request** | Two requests with identical or nearly identical payloads | User clicks login twice | Client deduplicates; AS protects single-use credentials |
| **Concurrent request** | Two requests arrive nearly simultaneously before either finishes | Two nodes both use the old refresh token | Client-side synchronization; AS atomic check/update |
| **Idempotency** | Repeating an operation yields an effect equivalent to one execution | System supports a custom `Idempotency-Key` | Do not assume OAuth token endpoints support this by default |
| **Replay** | Reusing a credential or proof to gain unauthorized privileges | Attacker re-exchanges a consumed authorization code | Deny; detect and respond per policy |
| **Refresh token rotation** | Issuing a new refresh token and invalidating the previous one after use | `RT-1 → RT-2` | Protect the replacement chain and handle reuse |
| **Token reuse at resource server** | Re-sending an access token across multiple valid API requests | Calling GET multiple times with a bearer access token | Normal as long as the token is valid and matches audience/scope |

**Repeating a token issuance request differs from repeating API requests with an access token.** Normal bearer access tokens are used multiple times until expired or revoked; do not force a "single-use access token" rule across all of OAuth unless the AS/RS were specifically designed that way.

### 2.1. "Same Request" Must Be Defined Carefully

Two token requests sharing `client_id` and `scope` are not necessarily the same **logical operation**: they may belong to two different users, tenants, audiences, DPoP keys, or login sessions.

Example:

~~~text
Request A: issuer=AS-1, client=orders-worker, audience=inventory-api,
           scope=inventory.read, grant=client_credentials

Request B: issuer=AS-1, client=orders-worker, audience=payments-api,
           scope=payments.read, grant=client_credentials
~~~

If caching/single-flight keys only on `client_id`, the client could mistakenly use an `inventory-api` access token to call `payments-api`. Synchronization/cache keys must include **sufficient authentication and authorization context** to avoid mixing tokens.

## 3. What Actually Happens at the Token Endpoint?

A token request traverses logical steps: authenticating the client when needed, validating the grant/credential, evaluating policy, deciding scope/audience/TTL, issuing tokens, and persisting state. For grants with single-use credentials, **checking and consuming the credential must be logically atomic**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant S as Token/Grant State Store
    C->>AS: POST /token
    AS->>AS: Authenticate client, verify grant, audience, and scope
    AS->>S: Atomic grant state check + update
    S-->>AS: Commit succeeds
    AS-->>C: Access token (+ refresh token if applicable)
    Note over C,AS: Response may be lost after server committed
    C->>AS: Re-POST /token due to timeout
    AS->>S: Check updated state
    S-->>AS: Credential already used / replaced
    AS-->>C: Outcome per grant: reject or custom idempotency handling
~~~

The hard part is that **the client cannot tell from a timeout alone whether the AS committed**. When a POST request fails over the network, three possibilities exist:

1. The request never reached the AS.
2. The AS received the request but did not finish or rolled back.
3. The AS committed, minted tokens, and sent the response, yet the response was lost.

Cases 1 and 2 might permit client retries depending on the grant; case 3 turns a retry into **reusing an already-consumed credential** if it involves an authorization code or refresh token rotation.

### 3.1. HTTP POST Idempotency Is Not an OAuth Default

An HTTP POST to `/token` is an operation that can **create new security state**. OAuth 2.0 **does not define a universal `Idempotency-Key`** and does not require the token endpoint to return the identical token for duplicate POST payloads. Therefore:

- Do not assume two identical token requests must yield identical responses.
- Do not automatically retry every HTTP 5xx/timeout indefinitely.
- Do not reuse an `authorization_code` or rotated refresh token and ask the AS to "ignore replay alerts."
- Rely on an AS's idempotency mechanism only if the **AS explicitly publishes and guarantees** that contract.

## 4. Behavior Matrix Across OAuth Grants

| Token Endpoint Request Type | Is the Credential Single-Use? | When Sent a Second Time | Recommended Client Behavior |
| --- | --- | --- | --- |
| `authorization_code` + PKCE | **Yes:** authorization code must be single-use | Used code must be rejected (commonly `invalid_grant`) | Do not loop indefinitely; handle callback state and restart authorization flow if outcome lost |
| `refresh_token` **with rotation** | Old refresh token is replaced after successful use | Reuse may trigger replay detection and revoke the token chain | Synchronize refreshes; store new token pair atomically; if state unknown, follow AS policy |
| `refresh_token` **without rotation** | Not necessarily single-use; AS-dependent | May issue multiple new access tokens while grant remains valid | Limit concurrency, protect refresh token, do not assume idempotency |
| `client_credentials` | Client credential is normally reusable | AS may issue another independent token | Cache valid tokens, single-flight, and back off on errors |
| `urn:ietf:params:oauth:grant-type:token-exchange` | Depends on profile and subject token type | May mint a new token; one-time policies/credentials may alter result | Do not assume subject token is replayable; follow STS/AS rules |
| `urn:ietf:params:oauth:grant-type:device_code` | `device_code` is used for polling per RFC 8628 | Deliberately polled multiple times prior to approval | Respect `interval`, `authorization_pending`, `slow_down`; stop on success/expiry |

**Scope note:** RFC 6749 requires authorization codes to be single-use; refresh-token rotation is a safeguard recommended by OAuth security standards under appropriate conditions and present in many ASs, yet **do not assume every AS rotates**. Clients must know the contract of the AS they integrate with.

## 5. Authorization Code + PKCE: How Must Repeated Requests Be Handled?

The Authorization Code flow involves two requests: the authorization request and exchanging the **authorization code** at the token endpoint. An authorization code is bound to the client, redirect URI, and flow conditions like PKCE; it must be short-lived and **never used more than once**.

### 5.1. User Reloads Callback or Two Threads Exchange the Same Code

Example callback:

~~~text
GET /callback?code=CODE-123&state=STATE-123
~~~

Client sends:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE-123&client_id=web-client&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&code_verifier=<pkce-verifier>
~~~

If two token requests carry `CODE-123`, the AS must guarantee **at most one code exchange succeeds**. Two AS nodes must not both read `UNUSED` and both issue tokens. One implementation approach is checking and transitioning `UNUSED → CONSUMED` via a transaction/CAS in shared storage.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Callback handler A
    participant B as Callback handler B
    participant AS as AS / Token endpoint
    participant DB as Authorization code store
    par Two requests with same code
        A->>AS: Redeem CODE-123
        B->>AS: Redeem CODE-123
    end
    AS->>DB: Atomic claim CODE-123
    DB-->>AS: Only one request wins claim
    AS-->>A: One request may receive tokens
    AS-->>B: Remaining request is rejected
~~~

The diagram emphasizes the **single-winner** principle; in practice, either request A or B may win. Token issuance and code state updates must coordinate transactionally to avoid half-completed states, without trading single-use guarantees for response replay after timeouts.

### 5.2. What If the First Response Is Lost?

If the AS exchanged the code and issued tokens yet the client lost the response, the client should not expect reusing the code to return the same tokens. RFC 6749 specifies codes are single-use; when the AS detects multiple uses of a code, it must reject and **should revoke tokens already issued from that code if feasible**.

On the client side:

1. Maintain callback-processing state keyed by session `state` and code, preventing multiple threads from firing requests simultaneously.
2. Upon receiving tokens, **persist session/token state securely before letting the callback flow finish**.
3. If the callback arrives again after already succeeding, redirect the user using the **saved session state** rather than re-POSTing the same code.
4. If no valid result exists and the code is rejected (`invalid_grant`), abort the failed login transaction and **initiate a new authorization request** per protocol.

Never log `code`, `code_verifier`, access tokens, or refresh tokens in URL logs, distributed traces, or error messages. `state` and PKCE protect against different threats (CSRF/code interception); they do not confer multi-use rights on codes.

### 5.3. AS Behavior When Seeing a Consumed Code

The AS must deny without revealing previously issued tokens; detect and record reuse in a controlled manner. When appropriate, execute a policy revoking tokens already issued from the reused code per RFC 6749. Distinguish benign double-clicks from attacks to aid investigation, **without relaxing the single-use rule** just to reduce user errors.

## 6. Refresh Token Rotation: The Most Dangerous Race Condition

A refresh token is a credential allowing the client to request new access tokens from the AS under an issued grant. With **rotation**, the AS issues a new refresh token on each valid refresh, invalidates the old refresh token, and records token lineage to detect reuse.

~~~text
Initial:   access=A1, refresh=RT-1
Refresh 1: use RT-1 → receive access=A2, refresh=RT-2
Refresh 2: use RT-2 → receive access=A3, refresh=RT-3
~~~

If two concurrent requests both use `RT-1`:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Browser tab A
    participant B as Browser tab B
    participant AS as Authorization Server
    A->>AS: refresh_token=RT-1
    B->>AS: refresh_token=RT-1
    AS->>AS: Rotate RT-1 → RT-2 (atomic)
    AS-->>A: access=A2, refresh=RT-2
    AS->>AS: Detect RT-1 already consumed
    AS-->>B: invalid_grant / replay handling
    Note over A,B: Depending on AS policy, reuse may affect RT-2 as well
~~~

At some ASs, the second request is flagged as suspicious reuse and can trigger **revoking the active refresh token or the entire token family**. At other ASs, responses may differ or include a purposefully designed very short tolerance window. **There is no single mandatory rotation/replay behavior across all OAuth providers for every race.**

### 6.1. Distinguishing Three Risks in Concurrent Refreshes

1. **Refresh reuse:** Both requests submit the old RT; the AS may trigger replay detection.
2. **Client-side lost update:** Request A saves the new RT, yet Request B overwrites it with an older token or stale response arriving later.
3. **Cross-session/tenant mix-up:** A cache or lock keyed solely by client ID lets user A's token overwrite user B's token.

Each risk requires its own control: AS rotation with atomic state, client **single-flight**, and versioned/CAS token storage scoped to the exact session/subject/audience.

### 6.2. How Should Clients Coordinate?

Within **one process**, requests needing a refresh for the same session should use **single-flight**: only one task calls the token endpoint while other callers wait on the **same result** instead of firing new requests.

Across **multiple processes or Pods**, in-memory locks are insufficient. Use distributed coordination scoped by user/session/grant, or a token store with version/CAS and solidly designed locks/fencing.

Workflow:

1. Read the token record from secure storage, including `access_token`, `refresh_token`, `expires_at`, and `version`.
2. If the access token still has plenty of lifetime left, use it directly.
3. If nearing expiration, acquire refresh coordination for the **matching grant/session**, then re-read the record.
4. If another instance already completed the refresh, use the new record; **never send the old RT**.
5. If this instance is the refresh worker, call the AS once per policy; upon success, save **the new access token and refresh token as a pair** conditional on the matching version.
6. Signal completion so waiting requests use the new record. On `invalid_grant`, do not keep retrying the old RT.

Never let a lock expire too early and allow another worker to refresh while the first request is still in flight. With distributed locks, handle leases/fencing, node crashes, and recovery when responses drop so two tasks never submit the old RT.

### 6.3. Races on the AS Side Must Still Be Handled

Even if clients implement single-flight, the AS must protect token state with atomic checks/updates across **all AS nodes**. Never assume "well-behaved clients will never send twice": attackers or proxy retries can always induce races.

Meaningful conditional update:

~~~text
UPDATE refresh_tokens
SET status = 'CONSUMED'
WHERE token_id = :id
  AND status = 'ACTIVE'
  AND client_binding = :client
  AND expires_at > :now
RETURNING family_id;

If not exactly 1 row updated: deny per replay policy.
If succeeded: issue and commit replacement token transactionally.
~~~

This is **pseudo-SQL** illustrating the single-winner requirement, not a mandatory schema. Updating the old token, creating the new token, recording token family lineage, and ensuring crash consistency must be designed holistically for your storage architecture. A bare `UPDATE` alone is unsafe if issuance in another step is not committed consistently.

### 6.4. Does a "Grace Period" Solve Retries?

Some ASs offer a very short **reuse interval/overlap** to reduce failures when clients lose responses or refresh concurrently. This is a **provider-specific implementation choice**, not a universal OAuth rule. If widened too far, an attacker holding an old RT gains extra time to exchange it; if returning previously issued tokens, the AS must bind the request to the right client/sender, grant context, idempotency key, and security policy.

Development teams must weigh UX goals against replay detection requirements and clearly understand what their AS does. **Do not invent unproven grace periods** and do not disable reuse detection just to mask client-side refresh race bugs.

## 7. Client Credentials: Avoiding Unnecessary Token Issuance

The `client_credentials` grant is typically for confidential clients or machine identities accessing APIs under their own permissions. Unlike authorization codes, client credentials **are not single-use proofs**: the client is allowed to re-authenticate for access tokens whenever needed.

Example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

If a client POSTs twice in rapid succession, the AS **may issue two distinct access tokens**, with different `jti`, `iat`, `exp`, or JWT bytes. This is not automatically a replay vulnerability. Yet firing unnecessary requests increases load and the number of active tokens, making monitoring, revocation, and rate limiting harder.

### 7.1. Caching Access Tokens Under the Right Context

For `orders-worker` calling only `inventory-api`, the client can cache access tokens under a logical key:

~~~text
(
  trusted_issuer,
  client_registration,
  principal_or_workload_identity,
  tenant,
  audience_or_resource,
  normalized_granted_scope,
  token_binding_identity
)
~~~

These are suggested distinguishing dimensions; actual keys depend on the framework/token profile. **Never** cache Alice's access token and hand it to Bob merely because the scope matches. Never use an `aud=inventory-api` token for `payments-api`. With DPoP/mTLS, tokens may bind to a specific key/certificate, so caches must partition by that key identity.

Reuse valid tokens matching the resource with a small safety buffer before `exp`, letting **a single task** fetch a fresh token. Do not assume `client_credentials` returns refresh tokens: RFC 6749 specifies refresh tokens **SHOULD NOT** be issued in this grant; the client can re-authenticate using its own credentials.

### 7.2. Single-Flight for Concurrent Requests

Suppose 100 requests hit `orders-worker` right as the token expires. If every thread POSTs `client_credentials`, the AS handles 100 authentications, JWT signings, and audit writes. Single-flight coalesces calls sharing the **same token issuance goal**:

~~~mermaid
flowchart TD
    A["100 requests need access token"] --> B{"Valid cached token exists?"}
    B -->|"Yes"| C["Use cached token"]
    B -->|"No"| D{"Token fetch already in flight?"}
    D -->|"Yes"| E["Await same result; do not POST again"]
    D -->|"No"| F["One worker POSTs /token"]
    F --> G{"Succeeded?"}
    G -->|"Yes"| H["Cache token + expires_at under exact key"]
    H --> E
    G -->|"Error"| I["Classify error and bounded backoff"]
~~~

Single-flight reduces load and duplication **on the client side**. It does not replace rate limiting and security policies **at the AS**.

## 8. When Is Retrying a Token Request Allowed?

"Retry all HTTP errors" is a dangerous policy, especially with single-use credentials. Classify by **grant type**, **HTTP/OAuth outcome**, and **whether the first request may have committed**.

| Outcome or Failure | Possible Meaning | Handling Direction |
| --- | --- | --- |
| `200 OK` with valid response | Token request succeeded | Persist token/token pair safely; never auto-resend |
| `invalid_client` or `401` on client authentication | Invalid client secret/assertion/cert | Fix configuration/credential; never continuously retry same credential |
| `invalid_grant` with authorization code | Expired, used, wrong redirect/PKCE, or invalid code | Never repeat same code; handle session and start new authorization flow when appropriate |
| `invalid_grant` with refresh token | Expired, revoked, rotated, or invalid refresh token | Stop using that token; follow AS re-auth/recovery policy |
| `invalid_scope`/`unauthorized_client` | Lacks permission for requested scope/grant | Fix request/permissions via valid flow; never back off and retry forever |
| `429 Too Many Requests` | Rate limited | Respect `Retry-After` if present, reduce concurrency; retry only if safe for grant |
| `503`, some `5xx` | AS outage or proxy failure | Back off and monitor; **issuance outcome may still be unknown** |
| Timeout before request definitely sent | AS may not have received it, yet client cannot assume | Retry only per transport guarantees and grant |
| Timeout/connection reset after sending POST | AS may have committed and response was lost | Treat as **unknown outcome**; never blindly retry single-use credentials |
| Malformed JSON response or TLS verification failure | No trustworthy result | Discard; log error safely and apply appropriate recovery |

`429` and the `Retry-After` header are common HTTP mechanisms, **not mandatory OAuth error codes** for the token endpoint. Clients must follow provider contracts and cap retry counts. A server returning `500` does not prove token issuance rolled back.

### 8.1. Retry Policy per Grant

**For client credentials:**

- On transient failures, retry a small number of times with exponential backoff, jitter, and a total deadline.
- Cache results on success and share with concurrent callers waiting on the same token.
- Re-check `aud`, `scope`, `expires_in`, and policy before use; the AS may issue narrower scopes than requested.

**For authorization code:**

- Guard callbacks against double-submit and attempt code exchange once per transaction.
- If the outcome is lost, never expect repeating the code to return the same tokens.
- If receiving `invalid_grant` or losing state, abort the failed transaction and guide the user to re-authorize.
- Use custom recovery/idempotency only if the AS documents, supports, and guarantees it without breaking single-use.

**For refresh token rotation:**

- First eliminate concurrent refreshes via single-flight/distributed coordination.
- If the first request has an unknown outcome, **never** let every worker retry with the old refresh token.
- If the token store already received a newer refresh token from another worker, adopt the new one.
- If state cannot be recovered, follow AS procedures—typically requiring re-login or re-authorization; never arbitrarily disable reuse detection.

### 8.2. Exponential Backoff and Jitter

Example for requests **permitted to retry per grant**:

~~~text
attempt 1: call token endpoint
attempt 2: wait random ~200-500 ms
attempt 3: wait random ~500-1000 ms
stop: max attempts or overall deadline reached
~~~

Values are illustrative; tune to AS quotas and app SLAs. Jitter mitigates **thundering herds** when thousands of instances hit an AS outage simultaneously. Never retry endlessly, never ignore rate limits, and never dump sensitive credentials into retry diagnostic logs.

## 9. `Idempotency-Key`: Use Only When Explicitly Supported by the AS

Some systems introduce custom idempotency mechanisms, e.g.:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Idempotency-Key: 3f7f7c8d-7fb2-4e39-b699-8d2dd56a2a1b
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

This is a **hypothetical header of an extended API contract**, not a mandatory or universal standard header for OAuth 2.0 token endpoints. If the AS ignores the header, two POSTs can still mint two distinct tokens.

### 9.1. Designing Idempotency for Token Issuance

An intentional implementation must:

1. **Bind key to authenticated client:** Never let client A retrieve client B's token outcome via a guessable key.
2. **Bind key to request fingerprint:** Distinguish grant type, token endpoint/issuer, resource/audience, scope, subject/grant, token binding, and other critical parameters.
3. **Generate high-entropy keys with bounded TTL:** Never reuse a static key over the client's lifetime.
4. **Record in-progress requests atomically:** Two requests sharing a key must commit at most one issuance; the other receives the stored result or an "in-progress" status per contract.
5. **Protect cached responses:** If storing access/refresh tokens to replay identical responses, encrypt them, restrict read access, limit retention, and bind strictly to client/session.
6. **Never weaken single-use guarantees:** Authorization codes and refresh-token rotation cannot become "keep resending to get tokens" in ways that break replay prevention.
7. **Reject key reuse with mismatched requests:** Same key with different payload/binding must fail, never returning the first request's token.

In sensitive contexts, re-returning a prior token response means **re-exposing credentials**. Idempotency is therefore not just HTTP response caching; it is a security decision the AS must enforce for the right grant/client/session, with revocation capability when needed.

### 9.2. Idempotency Key Differs From Replay Nonce

| Property | Idempotency Key (if AS supports) | Anti-Replay `jti`/Nonce |
| --- | --- | --- |
| Goal | Identify the same logical operation to avoid duplicate side effects | Detect replayed authentication proofs |
| Where used | Typically API/AS per custom contract | JWT client assertions, DPoP proofs, or specified mechanisms |
| When seen again | May return prior result, in-progress, or conflict | Normally rejects already-used proof/credential per profile |
| Can alter single-use code/RT rules? | Not automatically | No; must obey credential rules |

Do not repurpose a JWT's `jti` as a generic idempotency key; the two fields carry **different semantics**. With DPoP, a new proof for a new request must satisfy `htu`, `htm`, `iat`, `jti`, and nonce/`ath` rules. When token endpoints and clients use DPoP, preserve the access token's binding to its DPoP key; never cache and return a key-bound token to another client/key.

## 10. Authorization Server Side: Atomic State and Replay Prevention

A secure AS must produce **consistent results** even when multiple nodes receive the same credential simultaneously.

### 10.1. State Machine for Single-Use Credentials

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> CONSUMED: Successful redeem (atomic)
    ISSUED --> EXPIRED: Expired
    ISSUED --> REVOKED: Revoked
    CONSUMED --> REPLAY_DETECTED: Old credential reused
    EXPIRED --> [*]
    REVOKED --> [*]
    REPLAY_DETECTED --> [*]
~~~

This is a logical model for **single-use** authorization codes or refresh tokens. Non-rotating refresh tokens have a different lifecycle; token exchange or device polling has its own state machine. Internal state names may vary, yet a consumed state must never resurrect on retry.

The AS needs:

- **Binding checks:** Client ID and client authentication, redirect URI/PKCE for authorization codes, audience/resource, scope, session, and sender-constrained keys where present.
- **Atomicity:** Only one request may consume an authorization code or old RT; enforce cluster-wide across AS nodes, not just JVM-local locks.
- **Consistent storage:** Persist code/RT state, token family lineage, and issuance metadata sufficiently to recover or reject consistently after crashes.
- **Expiry/revocation:** Reject expired grants, revoked tokens, and misused tokens.
- **Rate limiting:** Throttle by client, IP, or appropriate risk signals without letting one misbehaving client starve the entire system.
- **Security telemetry:** Log replay events, client ID, grant type, outcome, and correlation ID; never log raw codes, refresh tokens, private keys, or access tokens.

### 10.2. Storing Token Hashes/Fingerprints

The AS can store a **hash or HMAC fingerprint** of high-entropy authorization codes/refresh tokens rather than raw credentials in lookup tables, depending on token design and operational needs. This reduces exposure if only the state database leaks; for lower-entropy tokens or offline-guessing defense, choose appropriate storage mechanisms. Never expose that hash/fingerprint externally as an API-usable secret.

### 10.3. Atomic Consume and Issuance in a Distributed System

Conceptual pseudocode:

~~~text
redeemAuthorizationCode(code, client, redirect, pkce):
    authenticateAndValidateClient()
    begin transaction
        grant = loadCodeForUpdate(code)
        require grant.status == UNUSED
        require grant.client == client
        require grant.redirectUri == redirect
        require pkceMatches(grant.challenge, pkce)
        require now < grant.expiry
        mark grant CONSUMED
        createAccessTokenRecord(boundTo = grant, audience = approvedResource)
        createRefreshTokenRecordIfPolicyAllows()
    commit transaction
    return securelySerializedTokenResponse()
~~~

This is a conceptual model. With self-contained JWTs, generating signature bytes may occur inside or outside the transaction depending on architecture; the AS must clearly design the **issuance commit point** and recovery flow so no two winners or conflicting grant states occur. `synchronized` on a single node is useless when the token endpoint scales horizontally.

### 10.4. When Refresh Token Reuse Is Detected

The AS must define its replay detection policy based on rotation, family tracking, sender constraints, and threat model. When an already-rotated RT is presented again, the AS can revoke the active RT in that family because it cannot tell which side is the legitimate client; already-issued access tokens may continue working until `exp` unless an additional revocation mechanism exists. Record a security event and require the client to re-login/re-authorize when needed.

Avoid **self-inflicted false alarms**: a frontend sending three parallel refresh requests can break its own session. That does not mean abandoning rotation; it means clients must synchronize and the AS must clearly document failure/recovery semantics.

## 11. Client-Side Coordination With Java/Spring

### 11.1. Avoid Issuing a Token Request per HTTP Call

With Spring Security OAuth2 Client, use `OAuth2AuthorizedClientManager` (or your version's equivalent utility) to manage authorized clients/tokens alongside appropriate caching/coordination. Example client credentials config:

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-as:
            token-uri: https://auth.example.test/oauth2/token
        registration:
          inventory:
            provider: company-as
            client-id: orders-worker
            client-secret: ${ORDERS_WORKER_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            client-authentication-method: client_secret_basic
            scope: inventory.read
~~~

`ORDERS_WORKER_CLIENT_SECRET` illustrates reading a secret from the environment; never hardcode credentials in repositories. For proxied requests, enforce bounded timeouts, redact tokens from logs, and configure grant-aware retries instead of attaching an interceptor that blindly replays every POST.

Manager example:

~~~java
@Bean
OAuth2AuthorizedClientManager authorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientService store) {

    var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
            registrations, store);

    manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                    .clientCredentials()
                    .build());

    return manager;
}
~~~

`OAuth2AuthorizedClientService` persists authorized clients/tokens per framework profile. Configuring the manager helps reuse issued tokens, yet **does not automatically guarantee cluster-wide single-flight** when multiple nodes share a refresh credential; verify concurrency semantics for your exact version and token store.

### 11.2. Java Single-Flight (Illustrating the Principle)

The snippet below shows how multiple threads in **one JVM** share a single token request for the same key:

~~~java
final class TokenSingleFlight {
    private final ConcurrentHashMap<TokenKey, CompletableFuture<TokenPair>>
            inFlight = new ConcurrentHashMap<>();

    TokenPair load(TokenKey key, Supplier<TokenPair> requestToken) {
        for (;;) {
            CompletableFuture<TokenPair> current = inFlight.get(key);
            if (current != null) {
                return current.join();
            }

            CompletableFuture<TokenPair> candidate = new CompletableFuture<>();
            if (inFlight.putIfAbsent(key, candidate) != null) {
                continue;
            }

            try {
                TokenPair result = requestToken.get();
                candidate.complete(result);
                return result;
            } catch (Throwable failure) {
                candidate.completeExceptionally(failure);
                throw failure;
            } finally {
                inFlight.remove(key, candidate);
            }
        }
    }
}
~~~

This is an algorithmic illustration assuming `TokenKey`, `TokenPair`, and `requestToken` are defined. `TokenKey` must include the exact grant/subject/tenant/audience/scope/key binding context; never share one key across users. For Java checked exceptions, add exception mapping; here `Supplier` throws only unchecked exceptions, so `catch (Throwable)` completes the future on errors too. In production, handle interruption/errors explicitly and avoid blocking event loops.

**Limitation:** `inFlight` deduplicates only **concurrent calls within a single JVM**. After completion, cache valid access tokens in a protected store; across multiple JVMs/Pods, use distributed coordination or a dedicated token broker. Do not treat this snippet as an absolute guarantee for refresh-token rotation in distributed systems.

### 11.3. Storing New Refresh Tokens With Versioning

Illustrative record:

~~~json
{
  "grant_key": "issuer|client|subject|tenant|resource",
  "version": 14,
  "access_token": "<encrypted-access-token>",
  "refresh_token": "<encrypted-refresh-token>",
  "expires_at": "2026-11-23T02:10:00Z"
}
~~~

When a worker finishes refreshing, it updates **both the access token and refresh token together** conditional on `version=14`, incrementing to 15. If CAS fails, the worker re-reads the current record, sees another worker updated it, and **must not overwrite it with the stale refresh token**. Whether tokens are stored encrypted or as secret references depends on your storage layer; this example omits real values.

Crucially: version/CAS at storage **is not enough to prevent two refresh POSTs from already firing**; it only prevents lost updates. To prevent reused RTs from triggering family revocation, coordinate **before** sending requests via locks/single-flight or a token broker.

## 12. Device Authorization Grant: Repeated Polling Is Valid

OAuth 2.0 Device Authorization Grant (RFC 8628) serves input-constrained devices. The client receives `device_code`, `user_code`, `verification_uri`, and a polling `interval`. While the user has not completed authn/authz on another device, the client must **send repeated token requests at the specified interval**.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&device_code=<device-code>&client_id=device-client
~~~

Responses may be:

~~~json
{
  "error": "authorization_pending"
}
~~~

or:

~~~json
{
  "error": "slow_down"
}
~~~

Per RFC 8628, clients must respect `interval` from the device authorization response or the spec default when absent; on `slow_down`, increase the polling interval as specified by the standard (adding at least 5 seconds). When the AS returns `access_denied` or `expired_token`, stop polling; once tokens are issued, stop polling and store tokens securely.

On connection timeouts, reduce polling frequency per RFC 8628 guidance rather than spawning dozens of concurrent polling requests. If tokens were issued yet the response was lost, continued polling may observe consumed state: follow the AS's semantics rather than expecting the same tokens to be replayed.

**Lesson:** Repeated requests are a *valid designed mechanism* in the device flow before grant completion. That is why servers must not apply a blanket "every repeated POST is a replay" rule across all grants.

## 13. Protecting Scope, Audience, and Identity When Handling Duplicate Requests

Every deduplication technique must preserve the **token trust model**. A buggy cache/idempotency implementation might avoid two POSTs while handing user A's token to user B or an `inventory-api` token to `payments-api`. The damage then far exceeds sending an extra request.

### 13.1. Never Merge Tokens Across Different Contexts

| Token Request A | Token Request B | Can They Share an Access Token? |
| --- | --- | --- |
| Same issuer, client credentials, scope/audience, key binding, and machine principal | Identical and token still valid | Possibly, if AS/client policy permits reuse |
| `aud=inventory-api` | `aud=payments-api` | **No** |
| Alice with `scope=orders.read` | Bob with `scope=orders.read` | **No** |
| Tenant `shop-a` | Tenant `shop-b` | **No**, unless a multi-tenant permission contract was explicitly designed |
| OAuth client A | OAuth client B | **No** |
| DPoP key A | DPoP key B | **No** if token is key-bound |
| Has `orders.read` | Has `orders.read orders.write` | Do not treat as identical privileges; use only tokens carrying policy-permitted scopes |
| Access token for same client and resource yet revoked | New request with same parameters | Never reuse a revoked token from cache |

Clients must not decide to "pick the highest-privilege token so it works everywhere." The AS may issue fewer scopes than requested; resource servers must validate the **granted** `scope`, `aud`, `iss`, and lifetime of each received token. Cached tokens do not bypass revocation/rotation policies merely because `exp` lies far ahead.

### 13.2. Refresh Tokens Are Also Bound to Trust Context

Refresh tokens may be bound to client, user/session, resource, consent, sender proof, or token family as defined by the AS. When persisting tokens in a database, **partition by identity and grant**. Never store or fetch refresh tokens under an overly broad key like `"global-refresh-token"` or a bare `client_id` for multi-user apps.

With sender-constrained access tokens, the RS must verify DPoP proofs or matching mTLS certificates; client caches must preserve the token–key association. Repeating token requests does not replace proof anti-replay mechanisms (e.g., `jti`/nonce per RFC 9449).

## 14. Observability, Log Security, and Incident Response

There must be enough visibility to distinguish **network-driven client retries**, **buggy-code refresh races**, and **credential replay attacks** while still protecting the tokens themselves.

### 14.1. Signals to Monitor

- Token request counts by **grant type**, registered client, tenant (where applicable), outcome, and error code.
- Sudden spikes in `invalid_grant` after a release, especially with refresh-token rotation.
- Rates of `authorization_pending`/`slow_down` in device polling versus expected bounds.
- Refresh attempts on the same session within very short windows and forced session re-logins.
- Token endpoint latency, timeouts, `429`, `5xx`, and in-flight requests.
- RT reuse events, code reuse, revoked token families, credential rotations, and AS policy changes.

Logs should use **correlation IDs**, grant type, and safely displayable client IDs; never write raw `Authorization`, `code`, `code_verifier`, `refresh_token`, `access_token`, signed assertions, or token responses. If correlating events by credential is required, use key-managed fingerprints/HMACs; never emit real credentials into telemetry.

### 14.2. A Client Bug Can Look Like an Attack

If after a frontend deployment `invalid_grant` spikes and sessions keep logging out, check whether multiple tabs are refreshing concurrently. Diagnosing the issue **does not mean** disabling AS replay detection. Fix single-flight, shared token stores, locking, and response handling. If genuine RT theft is indicated, protect the user and revoke grants/sessions per incident policy.

If the token endpoint is overloaded by client credentials requests, inspect token TTLs, cache hit rates, cache keys, clock skew, thundering herds, and retry storms. Simply raising AS quotas without curbing redundant requests masks operational bugs.

## 15. Repeated Token Issuance Test Suite

Meaningful tests must use an isolated AS environment, test keys, and test tokens; never dump real access/refresh tokens into logs or reports. For every case, assert **final token/grant state**, number of issued tokens, client responses, and multi-node consistency—not just HTTP status codes.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| I01 | First client credentials request | Issues token matching scope/audience/policy |
| I02 | Re-sending identical client credentials after success | May issue a fresh token; not guaranteed identical bytes |
| I03 | 100 concurrent client credentials requests with client single-flight | Most requests share one token fetch/cache entry appropriately |
| I04 | Different `aud` sharing cache key in client credentials | Test catches cross-audience token misuse; fix key before production |
| I05 | First authorization code exchange with valid PKCE | One request succeeds, code is consumed |
| I06 | Re-redeeming same authorization code after success | AS rejects; no new token issued from that code |
| I07 | Two AS nodes exchange same code simultaneously | At most one winner |
| I08 | Authorization code with wrong `redirect_uri` or `code_verifier` | No token issued; bindings never bypassed |
| I09 | Code token response lost after commit | No token re-emitted for same code; client runs new flow/supported recovery |
| I10 | Refresh token RT-1 rotated to RT-2 | RT-1 unusable per rotation policy; RT-2 saved |
| I11 | Two threads refresh RT-1 inside one JVM | Single-flight fires only one outbound refresh request |
| I12 | Two Pods refresh RT-1 | Distributed coordination/CAS verified; avoids two requests triggering replay |
| I13 | RT-1 already rotated yet requested again with RT-1 | AS handles reuse per policy; no unauthorized new privileges |
| I14 | Client receives RT-2 yet stale RT-1 write arrives late | CAS/version blocks lost update |
| I15 | Refresh request times out after AS commit | Never blindly retry with old RT; recover/re-auth per contract |
| I16 | RT revoked or expired | `invalid_grant` or matching error; client stops retrying |
| I17 | Alice's RT presented with Bob/another client | Rejected per binding |
| I18 | AS returns `invalid_client` | Never retry broken credentials endlessly |
| I19 | AS returns `429` and `Retry-After` | Throttles load; bounded retries when grant permits |
| I20 | Widespread AS timeouts/`503` | Backoff+jitter, circuit breaker, no retry storm |
| I21 | Two requests share idempotency key yet differ in scope/tenant | Supporting AS returns conflict/reject; no token leak |
| I22 | Client A's idempotency key used by client B | Never returns A's token |
| I23 | Device grant returns `authorization_pending` | Client polls at permitted interval |
| I24 | Device grant returns `slow_down` | Increases interval without parallel polling |
| I25 | Device grant `expired_token`/`access_denied` | Stops polling and reports outcome |
| I26 | Token `aud=inventory-api` sent to `payments-api` | Resource server rejects even with valid issuer/signature |
| I27 | Refresh succeeded yet new access token lacks desired scope | Client/API obeys granted scope without self-expanding |
| I28 | System logs token endpoint request/response on failure | Never leaks `code`, RT, AT, client secret, PKCE verifier |

### 15.1. Do Not Let Tests "Pass" Simply Because Everything Fails

Every negative test should have a positive counterpart:

- Same authorization code **succeeds the first time**, **fails the second time**.
- Same valid refresh token **rotates successfully the first time**, reusing the old token **fails**.
- Unexpired client credentials token **is validly reused** and **never** grabs a wrong-audience token.
- Device grant **polling at proper intervals** eventually receives tokens once the user approves.

Run tests across multi-node setups to catch races: server-side tests must fire **concurrent requests across multiple AS nodes** using the same code/RT, while client-side single-flight tests must verify **outbound POST counts drop**. Those are two distinct properties.

## 16. Three Application Scenarios

### Scenario A: User Double-Clicks Login

The browser hits the callback twice with the same authorization code. The first handler exchanges the code and saves the session; the second tries re-POSTing the code and receives `invalid_grant`.

**Right design:** The client checks whether `state`/transaction already completed and returns the valid session if present; if no session exists and recovery isn't possible, start a new authorization flow. The AS permits at most one code exchange. Never "fix" this by making codes multi-use.

### Scenario B: Two Tabs Refresh Concurrently

Tabs A and B both notice the access token expiring and both submit RT-1 for a new token. A receives RT-2; B triggers a reuse error, potentially causing the AS to revoke the family.

**Right design:** Tabs coordinate via a session/token manager designed for browsers or a backend-for-frontend so one active refresh is shared; the new token persists atomically and all tabs reuse it. If the AS flags RT-1 as replayed, follow the recovery policy rather than continuously retrying RT-1.

### Scenario C: Batch System Overloads the AS

Every `inventory-sync` job instantiates a new HTTP client and POSTs `client_credentials` before every API call. After scaling to 100 instances, the AS gets thousands of token requests per minute despite a 5-minute access token TTL.

**Right design:** Cache access tokens keyed by issuer, client, audience, scope, and key binding; use in-process single-flight and appropriate cross-instance coordination; add backoff/jitter, error caps, and metrics. Access tokens must still be verified properly at `inventory-api`; caches must never return tokens for another resource.

## 17. Checklist and Self-Check Questions

Before deploying token issuance that faces repeated requests:

1. **Grant semantics:** Have you identified whether each grant uses single-use credentials, rotation, or intentional polling?
2. **Single-use:** Does the AS atomically consume authorization codes/RT rotations across nodes while enforcing client/PKCE bindings?
3. **Unknown outcome:** Does the client handle responses lost after commit without blindly retrying single-use credentials?
4. **Client coordination:** Do you have in-process single-flight, cross-instance coordination where needed, and versioned/CAS token storage?
5. **Cache isolation:** Do cache keys distinguish principal, tenant, issuer, client, audience, granted scope, and sender binding?
6. **Retries:** Do you classify OAuth errors, `429`, `5xx`, and timeouts with backoff+jitter and deadlines rather than infinite retries?
7. **Token validation:** Do re-issued access tokens still bound `iss`, `aud`, `exp`, `scope`, profile, and business permissions?
8. **Idempotency:** If using `Idempotency-Key`, does the AS publish support and protect client/request binding, token responses, and TTL?
9. **Incident response:** For refresh reuse, have you defined token family revocation, session recovery, auditing, and alerts?
10. **Tests:** Do you test commit-before-timeout, double-submit, multi-node races, concurrent tabs, device polling, and log redaction?

### Question 1

**Must two identical client credentials requests return the exact same access token?**

No. OAuth does not require automatic idempotency at the token endpoint. The AS may issue two valid tokens; clients should cache and reduce duplicate requests per policy.

### Question 2

**An authorization code succeeded yet the client lost the response. Can the code be reused to retrieve the old token?**

Not by default. Codes are single-use; the AS must deny repeated uses, while the client finishes via saved session state or initiates a new authorization flow when no result exists.

### Question 3

**Two Pods both submit RT-1, and one receives RT-2. Is versioned/CAS database updates alone sufficient?**

No. CAS prevents lost updates after requests run, yet **does not stop** two POSTs carrying RT-1 from reaching the AS. Pre-refresh coordination or a token broker with proper semantics is required.

### Question 4

**Upon receiving `invalid_grant` because an RT rotated, should the client immediately retry the same RT?**

No. Stop using the old RT and follow the AS's recovery/re-auth mechanism; continuous retries may trigger replay detection or worsen the state.

### Question 5

**Can Alice and Bob share the same `Idempotency-Key` for token requests?**

No. If the AS supports idempotency, keys must be bound to client, subject/session, and request fingerprint so one party never receives another's token.

### Question 6

**Is a device authorization flow sending multiple token requests always a replay attack?**

No. Repeated polling is designed behavior prior to user grant completion, yet must obey `interval`, `authorization_pending`, `slow_down`, and stop once the grant concludes.

## Standard References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): single-use `authorization_code`, `invalid_grant`, `client_credentials`, and refresh tokens.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes with `code_verifier`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation, replay detection, and OAuth protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens as supported by the AS.
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): polling, `authorization_pending`, `slow_down`, and rate limits.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): issuing tokens from subject/actor tokens per policy.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting access tokens for specific target resources.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): using access tokens, bearer schemes, and authentication errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): access token status and caching effects.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof replay protection and sender-constrained tokens.

**Key takeaway:** "Repeated token issuance requests" have no single handling rule. **Authorization codes must be single-use**, refresh token rotation must avoid races and detect reuse, while client credentials can request multiple tokens yet should cache/single-flight to curb load. Over networks, **timeouts do not prove the AS failed to commit**; retries must follow the grant and explicit contract. Every mechanism must preserve issuer, client, subject, scope, audience, and token binding boundaries while protecting credentials from theft or replay.
