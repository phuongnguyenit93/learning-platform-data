# Token replay

## 1. What is token replay?

**Token replay** is taking a previously generated token or proof and re-presenting it to achieve unauthorized access or impact.

For example, an access token leaks through logs. An attacker uses that copied token to call an API while the token remains valid. The token's signature can be completely valid because the attacker does not need to modify the token's contents.

Key distinction:

> An unexpired token with a valid signature and matching audience is not guaranteed to be presented by a party authorized to use it.

Not every token reuse is an attack. Access tokens are typically designed to be used across multiple requests. Conversely, authorization codes, password-reset tokens, or proofs for a single operation may require single-use properties.

Security requirements must explicitly specify **which objects may be reused, which may not, in what context, and how the server proves it**. Saying "all tokens must resist replay" is insufficient for implementation or acceptance.

This lesson focuses on turning these risks into requirements for credential lifecycles, sender constraints, consumption state, consistency, and test evidence. Deadlines and scales in examples reflect choices for a hypothetical system.

## 2. Classify before choosing controls

| Object | Illustrative legitimate usage | Risk to control |
|---|---|---|
| Bearer access token | Used across multiple requests within granted scope | Copy used by an unauthorized party at the target API |
| Authorization code | Exchanged once for tokens within the linked flow | Re-exchanging code or exchanging from an inappropriate client/context |
| Rotating refresh token | Current token used to obtain the next token | Old token reused; issuance chain hijacked |
| Password reset token | Completes a specific recovery action | Reused after completion or used on the wrong account |
| Per-request proof | Proves key possession for a specific request | Replaying the same proof or moving proof to another request |
| Action confirmation code | Approves the exact displayed operation | Using the same approval to execute a different operation |
| Idempotency key | Links retries of the same operation per contract | Causes duplicate business impact; does not solve token theft |

Do not mark an access token "used" right after the first request if the contract allows multiple requests. Conversely, checking only the expiration of a password-reset token without checking consumption will fail single-use requirements.

Distinguish longer-lived credentials from short-lived proofs accompanying each request. The same access token may legitimately be used many times, each time with a distinct proof.

## 3. Why signatures, TLS, and short lifetimes are insufficient

### 3.1. Signatures do not prove freshness of presentation

A signature confirms integrity and origin per the verification mechanism. An intact copy still has a valid signature.

A JWT with a unique `jti` claim also does not prevent replay on its own. If the server does not retain required state or have a protocol-equivalent mechanism, it does not know whether `jti` was previously accepted.

An identifier is data. **Consumption rules and rule enforcement** are what produce single-use semantics.

### 3.2. TLS protects the channel, not leaked credentials

TLS reduces the risk of intercepting tokens on protected transit paths. Tokens can still leak at clients, servers, proxies, observability tools, or data copies.

Bearer tokens let any holder access resources without proving possession of a separate cryptographic key. Therefore, tokens must be protected both at rest and in transit. See [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html).

### 3.3. Short lifetimes narrow the window without eliminating replay

Suppose an access token remains valid for 5 minutes. If stolen right after issuance, an attacker still has a substantial window to use it.

Allowed clock skew and revocation-state staleness can affect how long the system continues accepting it. Measure at the actual resource server, not merely by looking at the token's `exp` field.

For reusable tokens, short lifetimes cap damage. They provide no evidence on whether a second use is legitimate or unauthorized.

### 3.4. Audience limits where it is used, not who holds it

A valid audience blocks certain cross-resource token transfers. A copied token can still be used at the exact resource it was meant for if all other conditions pass.

Narrow scopes restrict which actions can be performed, yet likewise do not distinguish a legitimate user from an attacker holding a copied bearer token.

## 4. Threat model and control boundaries

A typical abuse sequence:

```mermaid
sequenceDiagram
    participant C as Legitimate client
    participant AS as Token issuer
    participant L as Credential leak source
    participant X as Unauthorized party
    participant API as Resource server
    C->>AS: Request authorization via valid flow
    AS-->>C: Issue token
    C->>API: Request with token
    C-->>L: Token exposed at some lifecycle point
    L-->>X: Token copy
    X->>API: Re-present copy
    API->>API: Validate validity, scope, and profile bindings
    Note over API: If merely an unexpired bearer token, hard to distinguish holder
```

Leak sources to examine include URLs, header logs, traces, crash reports, client memory or storage, credential stores, and debug endpoints.

Beyond the token, evaluate related keys. A proof-of-possession design only helps when the party stealing the token cannot also use the corresponding private key.

Client-asserted IP, User-Agent, or device ID data can act as signals. They are not cryptographic proof of the sender and should not be described as reliable anti-replay mechanisms.

## 5. Single-use tokens require atomic consumption

### 5.1. Preconditions before acceptance

For single-use action-confirmation tokens, the server must check:

- Token was issued by an authoritative source and remains unexpired.
- Token binds to the right purpose, principal, tenant, and object.
- Where required, token binds to the exact version of action data.
- Token has not been revoked or consumed.
- The actor meets additional workflow conditions.
- Consumption and business side effects coordinate to prevent race gaps.

For example, a token confirming a recovery address change to address A must not be accepted to confirm address B.

Merely reading a `used=false` flag and updating it to `true` in a separate step is insufficient if two requests can concurrently pass the check.

### 5.2. Invariant to preserve

> A confirmation token must produce at most one authorized business state transition, even when multiple concurrent requests present it to different nodes.

Pseudocode when token state and business data share the same transaction boundary:

```text
confirmAction(rawToken, requestedAction):
    begin transaction

    record = findTokenRecordWithConcurrencyProtection(rawToken)
    require record exists
    require tokenSecretMatches(rawToken, record)
    require record.state == ISSUED
    require currentTime < record.expiresAt
    require record.purpose == requestedAction.purpose
    require record.subject == requestedAction.subject
    require record.tenant == requestedAction.tenant
    require record.boundActionVersion == requestedAction.version

    apply authorized state transition
    change record.state from ISSUED to CONSUMED
    record durable audit evidence

    commit
```

This is pseudocode about consistency, not a complete implementation. Lookup, secret storage, and verification must be designed separately; never default to storing raw tokens in databases or logs.

If real side effects happen in an external service outside the transaction, coordination mechanisms such as durable processing state and downstream idempotency are required. Never claim "exactly once" simply because a flag flipped in a local database.

### 5.3. Expired differs from consumed

An unexpired token that has already been consumed must be handled per single-use policy. An unconsumed token that has expired must likewise be rejected.

Do not purge consumption records too early while the token could still be accepted within node time windows. For self-contained signed tokens, losing the consumption record can return an old token to an "unseen" state.

### 5.4. Authorization codes

OAuth authorization codes must obey a single-use contract bound to the client and flow conditions. PKCE adds binding to the code verifier for profiles using it; it does not replace single-use enforcement.

See [RFC 6749, Section 4.1.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.1.2). Full flow-protection requirements must also account for the deployed OAuth profile.

## 6. Refresh token rotation and reuse detection

### 6.1. Tracking the issuance chain

In a rotation design:

```text
RT-1 --successful refresh--> RT-2 --successful refresh--> RT-3
  consumed                     consumed                     active
```

Each successful refresh renders the prior token no longer acceptable as the current token, while retaining enough linkage to detect and handle reuse.

If `RT-1` later reappears, the server must recognize this is not a fresh refresh with the current token. Linkage to the grant or token family helps define handling scope.

RFC 9700 requires public clients with refresh tokens to use sender-constrained mechanisms or rotation to detect replay. With rotation, detecting reuse can lead to revoking the active refresh token since the server cannot be sure which party is legitimate. See [RFC 9700, Section 4.14](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

### 6.2. Do not ignore concurrency and retries

Two tabs or two requests may use `RT-2` simultaneously if the client fails to coordinate. One request wins, making the other look like reuse of an old token.

Specifications must decide handling while preserving anti-replay goals:

- Clients coordinate to avoid unintended concurrent refreshes.
- The server consumes the current token atomically.
- Retry policy is defined, including how a retry proves it belongs to the same valid operation if supported.
- Any compatibility or grace window, if chosen, must be bounded and impact-analyzed.

Never keep old tokens usable indefinitely merely to avoid network errors. A wide grace window can let an attacker keep fetching new tokens alongside the user.

### 6.3. Lost responses after refresh commit

The client may fail to receive `RT-3` even though the server finished replacing `RT-2`. If the client resends `RT-2`, the server sees an already consumed token.

This is an operational scenario to design for, not a reason to abandon rotation. Policy may require re-login or offer a tightly constrained retry recovery mechanism aligned with the risk model.

Never hand the next token to anyone presenting an old token merely because it belongs to the family. If the old token was stolen, doing so hands the active credential straight to the attacker.

### 6.4. Revoking a family does not necessarily revoke all access tokens

An invalidated refresh token does not necessarily invalidate previously issued access tokens immediately.

Requirements must separately state when new access token issuance stops and when resource servers stop honoring old access tokens. If access tokens are verified offline, an appropriate revocation design is needed or the expiration-window limit must be explicitly accepted.

## 7. Sender-constrained tokens: proving key possession

Bearer tokens only need to be presented. **Sender-constrained tokens** add binding to a key or certificate that the sender must prove authority to use.

The goal is: obtaining the token alone is insufficient to use it from a different environment.

### 7.1. DPoP at the application layer

DPoP uses a proof signed by the client's key and binds the token to that key. The recipient must verify the access token, the proof, and the relationship between them.

Verification checks include:

- Proof type and profile-allowed algorithms.
- Proof signature.
- Method and URI per protocol rules.
- Proof freshness and unique identifier for replay handling.
- Server-supplied nonce when required by the mechanism.
- Binding of the proof to the access token and the key confirmed by the token.

Never treat any JWT signed by a client-sent key as an eligible proof. That key must match the token's binding.

DPoP does not automatically protect the entire body and all headers. The URI in the proof also follows specific rules excluding query and fragment. Do not infer that DPoP signs every business field. See [RFC 9449, Sections 4.3 and 11.7](https://www.rfc-editor.org/rfc/rfc9449.html#section-4.3).

If protecting an action's payload is required, use an appropriate business-data binding mechanism beyond what the DPoP profile provides.

### 7.2. Forbid downgrade to bearer

A sample requirement:

> APIs requiring DPoP must reject tokens presented without a proof, with the wrong key, wrong binding, or wrong profile. They must never retry as bearer to let the request pass.

If the same API supports multiple profiles, specify exact routes, clients, and applicability conditions. Automatically dropping failed proofs defeats the protection objective.

Proofs can also be replayed if the server does not enforce chosen freshness and anti-reuse conditions. Sender-constrained tokens do not mean accompanying proofs can be reused indefinitely.

### 7.3. Certificate-bound tokens with mTLS

Another option binds tokens to client certificates and verifies the client actively proves key possession on the connection. Authenticating the client at the token endpoint alone does not prove the resource server verified the access token binding.

See [RFC 8705 — Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html).

If TLS terminates at a proxy, a contract protecting certificate metadata propagation and the backend link is required. Never trust a client-supplied fingerprint header as proof of mTLS.

### 7.4. Limits of key binding

If malware controls the client and can invoke signing operations with the valid key, inability to extract the raw private key may still fail to prevent abuse.

Therefore, distinguish:

- Token stolen alone.
- Token and old proof stolen.
- Private key stolen.
- Client compromised and able to mint fresh proofs.

Each threat model requires different protection expectations.

## 8. Nonces, timestamps, and replay caches

### 8.1. Timestamps only bound the acceptance window

A request carrying a timestamp inside a valid window can still be replayed multiple times within that window. Checking "not too old" alone does not prove the request has not already been used.

Specify past limits, future limits, clock skew, and behavior under anomalous clocks. Allowing arbitrary future timestamps can create proofs usable far longer than intended.

### 8.2. Nonces must bind to the exact context

A nonce helps only when recipients validate it per protocol or design rules. Merely adding a random nonce field without checking it does not stop replay.

For single-use action-confirmation challenges, nonces may need to bind to:

- Identified principal or session.
- Purpose.
- Resource and tenant.
- Action-content version.
- Expiration.
- Consumption state.

Do not claim every nonce in every protocol must be consumed strictly once. A server nonce may have different usage semantics per profile; preserve the semantics of the deployed protocol.

### 8.3. Replay caches must cover the entire cluster

If the system's profile requires a proof ID to be accepted only once within a verification context, recording must be atomic and consistent across all nodes capable of receiving the same proof.

```text
Wrong:
    if proofId not in cache:
        execute action
        write proofId

Invariant to achieve:
    at most one request wins the right to consume proofId
    within the exact context and entire acceptance window
```

Cache keys need sufficient namespacing to avoid collisions across issuers, client keys, proof types, or verification domains by design. Never use an arbitrary sender-chosen ID as a global collision vector.

Verify proofs before letting arbitrary input occupy the replay cache, or apply appropriate limits; otherwise attackers can use the cache as a resource-exhaustion vector.

### 8.4. TTLs and state loss

Never evict proof traces before the proof is guaranteed unaccepted by every node in scope. Account for freshness windows, clock skew, and profile nonce policies.

For example, if a proof can be accepted until time `T`, its anti-reuse record must not vanish before `T` due to a shorter default TTL.

Restarts, evictions, or failovers that drop cache state can let old proofs be accepted again. If requirements demand replay protection under those events, durable state, equivalent mechanisms, or rejecting verification when conditions cannot be preserved are required.

Never fall back to accepting all proofs when the cache fails.

## 9. Anti-replay differs from business idempotency

A legitimate client may resend a request after a timeout. The server may have processed the first request while the response was lost.

**Idempotency** controls the side effects of resending the same operation. It does not replace authentication, authorization, or sender binding.

For example, a disbursement order requires:

- Valid credential, right audience, and sufficient permissions.
- Additional proof if policy demands it.
- An idempotency key bound to the principal, operation, and confirmed payload.
- Durably persisted results so retries do not create a second payout.

If the same key arrives with different content, handle per contract—typically rejecting the conflict rather than executing the new payload.

With single-use proofs, a retry may need a fresh proof while retaining the same idempotency key. These are two identifiers with different purposes: the proof protects credential presentation; the idempotency key correlates a business intent.

An attacker holding a stolen bearer token can generate fresh idempotency keys. Thus idempotency alone does not stop an attacker from performing an unauthorized action the first time.

## 10. Designing time budgets and revocation

Separate these milestones:

| Milestone | Meaning |
|---|---|
| Detection | The system receives evidence or suspicion of replay |
| Revocation recorded | Authoritative source marks the token, family, or grant invalid |
| New issuance stopped | Token endpoint stops issuing successor credentials |
| Access acceptance stopped | Final resource server stops honoring related tokens |
| Side effects ended | In-flight operations handled per defined policy |

Sample requirement for a hypothetical system:

> After a family revocation decision is durably persisted, the token endpoint must reject new refreshes for that family within at most 2 seconds. Resource servers must stop accepting affected access tokens within at most 60 seconds if policy requires online revocation.

Numbers must have corresponding enforcement mechanisms. If access tokens are verified offline by signature only with a 10-minute lifetime, a 60-second revocation commitment cannot be met without an extra state channel or constraint.

In-flight requests and persistent connections need separate rules. Rejecting new requests does not automatically abort actions started prior to revocation.

## 11. Sample security requirement set

### REPLAY-01 — Reuse contract

> Every token or proof type must be classified as reusable, single-use, or rotating. Scope, lifetime, context, and reuse handling must be defined.

### REPLAY-02 — Consistent single-use consumption

> For action-confirmation tokens, the system must guarantee at most one authorized state transition, including under concurrent requests across multiple nodes. Consumption must coordinate with business side effects along specified transaction or protocol boundaries.

### REPLAY-03 — No bypassing sender constraints

> For routes mandating sender binding, the system must verify proof of possession and its binding to the token. Missing, wrong, or unverifiable proof must result in rejection; never fall back to bearer.

### REPLAY-04 — Preserving anti-reuse state

> Replay caches or consumption records must be retained for the entire period an object remains potentially acceptable. Behavior on state loss, failover, or dependency failure must not violate declared invariants.

### REPLAY-05 — Refresh and reuse response

> Rotation must consume current tokens atomically, store issuance linkage sufficient for reuse handling, define retries, and specify a revocation policy for related scope upon detecting unauthorized reuse.

### REPLAY-06 — Reduce exposure and blast radius

> Tokens must be protected in transit and at rest; never log raw credentials or put them in URLs. Audience, scope, lifetime, and revocation conditions must match risk levels.

### REPLAY-07 — Investigable evidence

> Replay rejections or revocation decisions must log object type, reason code, audit identifier, remediation scope, timestamp, and correlation ID—without logging raw tokens, replayable proofs, or private keys.

Requirements must bind to specific resources and flows. Never assume the whole system is replay-resistant merely because one endpoint uses a nonce.

## 12. Testing to prove the exact property

### 12.1. Isolate replay errors from other validation failures

A replay test requires a credential that was previously valid and still satisfies conditions where, if unused, it would be accepted.

If a token is already expired, has a bad signature, or has the wrong audience, rejection does not prove reuse detection works.

For bearer tokens designed for multiple uses, two successful calls can be correct behavior. Testing sender constraints requires presenting a copied token without the corresponding key or proof per profile.

### 12.2. Acceptance matrix

| Scenario | Expected result |
|---|---|
| Reusing an access token within contract allowances | Not flagged as replay merely for repeated token presentation |
| First use of a valid confirmation token | Produces exactly one state transition |
| Reusing an unexpired confirmation token after consumption | Produces no second side effect |
| Two requests with the same token sent concurrently to two nodes | At-most-once invariant holds |
| Using token for a different principal, purpose, or action payload | Rejected |
| JWT has `jti` but server stores no required consumption state | Does not satisfy single-use requirement |
| Current refresh token used validly then old token reappears | Triggers defined reuse and revocation policy |
| Refresh response lost then client retries | Behavior complies with policy without spawning multiple valid branches |
| DPoP-bound token missing proof or using wrong-key proof | Rejected |
| Reusing the same proof within valid window | Handled per deployed profile's replay protection |
| Proof moved to a method or URI violating rules | Rejected |
| Reusing proof with a different token when profile binds token | Rejected |
| Mandatory nonce missing or mismatched | Rejected per protocol |
| Certificate-bound token sent over a connection not proving the right key | Rejected |
| Sender-constrained token presented as bearer | Does not pass via fallback |
| Replay cache fails, drops data, or fails over | Does not violate specified guarantees |
| New request after revocation point and propagation budget | No longer accepted |
| Business retry with new proof and same idempotency key | Produces no duplicate side effect if contract requires |
| Inspecting logs of success, failure, and reuse flows | Evidence exists without replayable credentials |

Test cases execute in authorized test environments and accounts. These are criteria for implementation and acceptance, not test results from a concrete system.

### 12.3. Measure outcomes rather than just counting HTTP statuses

For a single-use token sent concurrently, do not merely count successful responses. Count actual state transitions or side effects at authoritative data sources.

A timed-out request may have committed. Two different responses may also mask two calls to an external service. Evidence must cover where real side effects occur.

For replay caches, test the same proof across different nodes, before and after restarts, and near time boundaries. A single-node test does not prove cluster-wide guarantees.

## 13. Operations and response upon detecting replay

An illustrative event:

```yaml
eventType: TOKEN_REUSE_DETECTED
credentialType: ROTATING_REFRESH_TOKEN
auditGrantId: grant-731
auditTokenFamilyId: family-48
reasonCode: PREVIOUS_TOKEN_PRESENTED
responseAction: REVOKE_ACTIVE_REFRESH_TOKEN
policyVersion: 5
correlationId: incident-915
```

Audit IDs are not raw credentials. Stored data requires appropriate access restrictions and retention limits.

Responses to consider:

- Revoke the appropriate scope and verify actual enforcement.
- Require re-authorization or re-authentication as needed.
- Handle already issued access tokens per separate policy.
- Investigate leak sources and anomalous changes during the affected window.
- Notify the subject via trusted channels per procedure.
- Distinguish valid retries, concurrency bugs, and compromise indicators using evidence.

Rate limiting and behavioral analytics can assist, yet do not replace atomic consumption or proof verification. An attacker needs only one successful replay for a sensitive action.

## 14. Design conclusion

Preventing token replay is not simply adding `exp`, `nonce`, or `jti`. Each field has meaning only when bound to the right context and backed by enforcement rules on the receiving side.

Good requirements separate multi-use tokens from single-use proofs, separate anti-replay from business idempotency, and clearly define what is guaranteed when concurrent requests collide or dependencies fail. Only then can you verify that a stale copy creates no extra permissions or impact beyond the granted contract.
