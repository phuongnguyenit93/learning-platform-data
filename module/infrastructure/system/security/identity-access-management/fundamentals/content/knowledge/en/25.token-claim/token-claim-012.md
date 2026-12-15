# Token Replay

## 1. What Is Token Replay?

**Token replay** is the re-submission of a captured token or security proof by a party to trick a system into accepting an unauthorized request. An attacker can reuse the exact captured value without modifying claims, forging a new signature, or knowing the user's password.

With bearer tokens, possessing and presenting the token is a primary basis for exercising its permissions. If a token is stolen, its signature may still verify and its expiration window may remain valid. RFC 6750 describes token replay as an attacker attempting to reuse a token previously used at a resource server. [RFC 6750, Section 5.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-5.1)

For example, an employee's access token is written into request logs. Someone with log access sends that same token to the invoice API before expiration. The API sees the same subject, issuer, and scope as legitimate requests; checking only the signature will not reveal that the caller changed.

Not every reuse of a token is an attack. An access token is typically designed to be used across multiple requests during its validity period. What must be controlled is who can use the credential, in what context, and which proof must be fresh for each use.

## 2. How Can a Replay Attack Happen?

Consider an illustrative sequence of events:

```text
09:00:00  Client receives access token permitted to read invoices
09:00:05  Client calls API; token accidentally appears in logs
09:01:00  Attacker with log read access obtains a copy of the token
09:01:10  Attacker sends a new request with that token
09:01:11  API verifies signature, issuer, audience, and time; all pass
09:01:12  Without additional bindings, the request may be accepted
```

These timestamps show that a token can be misused without modifying its content. The attacker exploits permissions the system already granted, so detection cannot rely solely on signs that a token was "tampered with."

Tokens can leak through malware or XSS, unprotected storage, logs and traces, support tools, URLs, backups, or a service that mistakenly receives credentials. Every leak path must be evaluated where tokens are created, stored, transmitted, and consumed.

Even if an attacker uses a stolen token before the legitimate client does, the system still faces unauthorized credential use. A mechanism that merely detects "we saw this token before" cannot prove the first usage was legitimate.

## 3. Distinguishing Types of Reuse

| Situation | Implication for defense mechanisms |
| --- | --- |
| Client uses same access token to read multiple pages of data | May be completely valid by design |
| Attacker takes bearer token and calls API | Unauthorized credential use; prevent leaks and limit usability |
| Same proof intended to be fresh per request is re-sent | Requires freshness checks and duplicate-proof detection |
| A refresh token already replaced in rotation reappears | Possible sign of credential compromise or concurrency bug requiring handling |
| Client retries a payment request after losing response | Requires business deduplication, not only token validation |

Before building a replay cache, identify which artifacts are actually meant to be single-use. If you mark every access token as "used" right after the first request, the application can break when loading a second resource with the same token.

Conversely, if a password recovery token designed for single use is checked only for expiration, the same credential can be consumed multiple times while valid.

## 4. Why Standard Checks Alone Do Not Solve Replay

| Control | Effect | Limitation to understand |
| --- | --- | --- |
| Signature verification | Verifies integrity and issuer per config | An intact copied token still has a valid signature |
| Expiration check | Bounds the window a token can be accepted | Attacker can still use it while unexpired |
| Issuer and audience checks | Restricts trusted source and recipient | Does not distinguish two callers presenting the same bearer token |
| TLS | Protects transit when properly implemented | Does not stop tokens from being taken from logs or compromised devices |
| `jti` claim | Provides an identifier for a JWT | Having an ID does not automatically create "already used" state |
| Token encryption | Limits reading of contents | A copy of the credential can still be sent intact for use |

For example, adding a UUID to `jti` does not make a JWT single-use. The recipient must know the token type's policy and enforce appropriate state checks. For reusable access tokens, `jti` can support revocation lookups or event correlation without being consumed after every request.

Audience and scope limits still matter: they shrink where and how a copied token can be accepted. However, those are impact limits, not proof that the presenter is the legitimate client.

## 5. Defense in Depth

An IAM design should combine the following layers rather than relying on a single JWT property:

1. **Reduce opportunities to obtain tokens.** Protect transit, storage, client machines, and logging infrastructure; do not forward credentials to services that do not need them.
2. **Limit the value of a leaked token.** Choose appropriate permissions, audiences, and lifetimes; avoid overly broad, long-lived credentials.
3. **Bind usage when appropriate.** Require proof of sender key possession using a fully supported protocol.
4. **Detect reuse of proofs that must be fresh.** Apply state and atomic operations to proofs or tokens with single-use policies.
5. **Maintain ability to stop access and investigate.** Design revocation, state updates, auditing, and incident response matching acceptable latency.

For instance, a short-lived access token does not prevent a leaked refresh token from obtaining new access tokens. Protection plans must cover the entire credential chain, not just tokens sent to business APIs.

No single fixed token lifetime fits every application. Choose values based on client type, data accessed, revocation mechanisms, and credential protection capabilities.

## 6. Binding Tokens to the Sender

### 6.1. DPoP

DPoP binds a token to a key and requires the client to send a proof per request. When accessing a resource, the API validates the proof, key binding, method, URI, and access token hash. Proofs contain `jti`, creation timestamp, and may require a server-provided nonce. A copied proof still requires replay control within its acceptance window. [RFC 9449, Sections 4, 7, and 11.1](https://www.rfc-editor.org/rfc/rfc9449.html#section-4)

In the invoice example, obtaining the access token string alone is insufficient if the attacker cannot use the corresponding key. Yet if malware can command the client to sign requests—even without exporting the key—that risk must still be assessed.

DPoP does not sign the entire business payload of an HTTP request. Never assume amounts, queries, or bodies are fully bound just because the request has a valid proof. Content integrity and duplicate-transaction protection must be designed separately.

### 6.2. mTLS and Certificate-Bound Tokens

With mTLS certificate-bound access tokens, the resource server verifies that the caller proves possession of the private key corresponding to the certificate bound to the token. Merely authenticating a client via mTLS when requesting a token does not mean all access tokens are certificate-bound. [RFC 8705, Section 3](https://www.rfc-editor.org/rfc/rfc8705.html#section-3)

If TLS terminates at a reverse proxy, the application must receive certificate info over a designed trusted channel. Never trust a header sent directly from the Internet merely because its name resembles client certificate info.

Both DPoP and mTLS require consistent support at issuance and consumption points. An API must never silently accept a bound token as an ordinary bearer token when required proof is missing.

## 7. Replay Caches Must Match the Evidence Type

First, distinguish identifiers that may all carry the name `jti`:

| Artifact | Illustrative policy |
| --- | --- |
| Reusable access token | Do not consume the ID after the first request merely because the token has `jti` |
| Proof required fresh per request | Track proof IDs within the applicable window to detect replay |
| Single-use recovery token | Consume the token via an atomic operation in the recovery transaction |
| Rotated refresh token | Track token state and lineage per the rotation mechanism |

For single-use evidence, a "check not exists then write to cache" pattern has a race condition:

```text
Request A checks: ID not seen
Request B checks: ID not seen
Request A writes ID and is accepted
Request B writes ID and is also accepted
```

Design requires an atomic operation meaning "only the first one succeeds in recording." Cache keys must be scoped appropriately to the relevant protocol, cryptographic key, issuer, or endpoint, avoiding ambiguity across independent parties.

In a multi-node cluster, anti-replay state must be consistent across the entire scope where the same proof could be accepted. A cache residing on a single node can miss requests routed to another node.

Record retention must cover until the proof can no longer be accepted, including realistic clock skew. If an entry expires before the acceptance window closes, an old proof can be treated as fresh after the cache forgets it.

Before storing state, validate structure, size limits, and related security checks. Do not let untrusted arbitrary inputs generate unbounded keys or massive TTLs. If the anti-replay store fails, the system needs an explicit policy; an endpoint requiring strict replay protection should not silently skip the check and grant access.

## 8. Refresh Token Rotation and Reuse Detection

OAuth Security BCP requires authorization servers to use sender-constrained refresh tokens or refresh token rotation to detect refresh token replay for public clients. With rotation, each successful refresh receives a new refresh token, the previous token is invalidated, and token lineage is retained. Reappearance of an invalidated token signals potential credential compromise. [RFC 9700, Section 4.14.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2)

An illustrative chain:

```text
RT-A --successful refresh--> RT-B
RT-B --successful refresh--> RT-C

RT-A reappears:
  authorization server recognizes old token was already replaced
  handles event per reuse detection and related revocation controls
```

Rotation does not prevent an attacker who uses a stolen credential first. Its value also lies in detecting when one party continues using the old branch and halting further token issuance.

Clients must coordinate concurrent refresh requests. For example, multiple tabs or requests noticing an expired access token simultaneously must not all use the same refresh token and overwrite each other's new tokens. Maintain consistent refresh state management and handle errors per the provider's contract.

Do not add an unlimited reuse grace period for old tokens to mask concurrency bugs. Any retry or tolerance mechanism must be bounded, designed within the reuse-detection model, and must not defeat detection of stolen credentials.

Revoking a refresh token also does not automatically invalidate all already-issued access tokens immediately. Stopping access at resource servers depends on the system's access token verification and revocation mechanisms.

## 9. Credential Replay vs. Duplicate Business Transactions

A legitimate client may send the same request twice after losing connectivity following server processing. Even when each request has a fresh proof and valid token, the transaction could still execute twice.

For operations like payments or fund transfers, an idempotency key or server-managed transaction ID may be required. Designs must bind that key to the principal, action, and necessary request contents, and record outcomes atomically.

Two check layers answer different questions:

```text
Token and proof verification:
  Does this request carry acceptable credentials and required permissions?

Business deduplication control:
  Has this operation already been executed or is it currently executing?
```

An idempotency key does not replace access control. Someone with a stolen token can submit a new request with a different key; credential and permission limits remain essential. Conversely, DPoP does not by itself ensure a payment is debited only once.

## 10. Observability and Incident Response

When token replay is suspected, collect sufficient context without leaking credentials further. Useful fields include verified issuer, principal, client, target API, timestamp, proof verification result, and internal event codes.

Never write raw access tokens, refresh tokens, or proofs into investigative logs. If credential correlation is needed, use an identifier or trace designed for that purpose and properly protected.

Changes in IP, location, or user agent can be supplementary signals, not cryptographic proof of caller identity. Legitimate users switch networks; attackers can operate from similar infrastructure. Never replace sender constraints with a simple IP comparison.

In the token-leaked-in-logs example, response must include stopping related permissions per system capability, eliminating the credential-logging source, restricting access to exposed log data, and assessing business impact. Simply issuing new tokens while leaving the leak path intact will repeat the incident.

## 11. Scenarios to Verify

| Scenario | Design expectation |
| --- | --- |
| Client uses access token multiple times per contract | Not blocked solely because token appeared earlier |
| Copied bearer token still unexpired | Recognized as an inherent limit of the bearer model to mitigate |
| Access token expired or wrong audience | Not accepted merely because it was previously valid |
| Bound token missing proof or wrong key | Do not grant access |
| Old proof re-sent within acceptance window | Applicable anti-replay mechanism detects it per policy |
| Two nodes receive same single-use proof concurrently | Both cannot consume it successfully |
| Cache record near TTL expiration with clock skew remaining | Does not leave a gap for old proofs |
| Old refresh token appears after rotation | Executes reuse handling and related credential lifecycle properly |
| Client retries a transaction with a fresh proof | Business controls prevent duplicate execution per design |
| Anti-replay store fails | Enforces defined failure policy with observability |

Defending against token replay starts by identifying which credentials may be reused, which proofs must be fresh, and what the recipient relies on to trust the presenter. Only then can you coordinate token protection, lifetimes and permission scopes, sender binding, anti-replay state, and transaction controls to fit the IAM system.
