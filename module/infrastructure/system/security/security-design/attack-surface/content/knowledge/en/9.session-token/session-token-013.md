# Replay Surface

A replay attack is a type of attack in which a previously recorded valid message, credential, or request is re-sent to repeat access rights or side effects. For example, an attacker steals a session cookie and resends it in a new request; an already-used OTP code is submitted again; a valid webhook is replayed to recreate a transaction; or an authorization code that already completed a login flow is reused.

In session and token management, the replay surface is the set of points where a system re-accepts previously issued authentication evidence or requests. This surface can appear in session cookies, access tokens, refresh tokens, MFA codes, account recovery links, OAuth/OIDC callbacks, signed API requests, webhooks, and event queues. Each type has a distinct lifecycle, verification method, and replay window.

Transport encryption protects data in transit, yet does not by itself prevent replaying a credential stolen from a browser, log, device, or intermediary system. Even short-lived tokens can be reused within their validity window if the system lacks sender binding, single-use consumption, or replay detection. Therefore, defenses must be designed per message type and action.

This lesson guides you through identifying the replay surface, determining what can be replayed, designing nonces and timestamps, enforcing single-use tokens, rotating refresh tokens, using sender-constrained tokens, protecting webhooks and APIs, handling retries safely, monitoring, and testing within an approved scope.

## Learning Objectives

After this lesson, you will be able to:

- Explain replay attacks and distinguish replay from legitimate retries, credential stuffing, or CSRF.
- Inventory sessions, tokens, challenges, codes, and requests that can be replayed.
- Determine the time window, permission scope, and impact of each replay type.
- Design single-use enforcement, nonces, timestamps, `jti`, sequence numbers, and replay caches.
- Protect refresh tokens with rotation and reuse detection.
- Apply sender-constrained tokens such as DPoP or mutual TLS where appropriate.
- Protect OTPs, WebAuthn challenges, OAuth/OIDC flows, and recovery links.
- Design signature verification and replay protection for webhooks and API requests.
- Distinguish idempotency from authentication and replay protection.
- Build traceable logs, alerts, and test scenarios.

## 1. What is a Replay Attack?

A replay attack occurs when an actor captures a message or proof previously accepted by a system and resends it in a different context or at a later time. If the server only verifies that the signature, token, or verification code is valid without checking freshness, consumption state, or sender, the old message can be accepted again.

Examples:

- A user logs in on a public computer. The session cookie is copied and sent again from another device.
- A valid OTP code is observed during its validity window and submitted again after the user has already verified.
- An old refresh token is reused after already being exchanged for a new refresh token.
- A valid payment webhook is replayed to trigger duplicate processing.
- A digitally signed API request with an old timestamp is re-sent to repeat the operation.
- An already-used password reset link continues to be accepted by the server.

Replay does not necessarily require breaking cryptography. If a bearer token is valid, anyone holding it can use it like the original owner until the token expires or is revoked. The weakness typically lies in the lifecycle and acceptance context of the message.

### 1.1. Distinguishing Replay from Similar Scenarios

| Scenario | Nature | Control Question |
|---|---|---|
| Replay attack | Resending a previously accepted message or credential | Does the server recognize the message was already used or is stale? |
| Legitimate retry | Client resends due to timeout or missing response | Is the operation safe when executed multiple times? |
| Credential stuffing | Trying username/password pairs leaked elsewhere | Are automated logins and reused credentials detected? |
| Brute force | Trying many credential values to guess the right one | Are rate limits and failed-attempt controls enforced? |
| CSRF | Browser sends an unintended request carrying a valid cookie | Is the request bound to user intent? |
| Duplicate delivery | Queue or webhook system delivers the same event multiple times | Does the consumer process events idempotently? |

A retry can look like replay at the network layer. Systems must distinguish them using request IDs, idempotency keys, transaction state, and retry policies. Do not blindly block every duplicate request, as doing so can break legitimate retries or produce inconsistent outcomes.

## 2. Identifying the Replay Surface

Inventory every piece of data capable of proving identity, granting permissions, or triggering actions. For each item, record its issuer, storage location, verification point, lifetime, and consumption mechanism.

| Component | Example Replayable Message | Possible Consequence |
|---|---|---|
| Session cookie | Cookie containing session ID | Session takeover and acting as the user |
| Access token | Bearer token sent to APIs | Calling APIs within token scope and lifetime |
| Refresh token | Token used to obtain new access tokens | Maintaining or extending access capability |
| Remember-me token | Token preserving login state | Creating a new session without re-entering a password |
| OTP/TOTP | One-time or time-based verification code | Re-verifying MFA within the validity window |
| WebAuthn challenge | Signed challenge | Replay if challenge is not bound and consumed properly |
| OAuth authorization code | Code from authorization server | Re-completing token exchange if code is not single-use |
| OIDC ID token | Login confirmation token | Re-attaching a session if nonce, issuer, or audience is unchecked |
| Password reset/magic link | Token in email link | Changing password or logging in again |
| Signed API request | Request body, timestamp, and signature | Repeating a signed operation |
| Webhook | Event payload with signature | Re-processing an event or transaction |
| Queue/event message | Message ID and payload | Re-executing side effects at the consumer |
| TLS 1.3 early data | Request sent in 0-RTT | Some requests may be replayed at the transport layer |

Not every component needs the same solution. Session cookies require bearer credential protection and session revocation; OTPs require single-use enforcement; signed requests require timestamps, nonces, and signature verification; webhooks require event identity and deduplication; queue consumers require idempotency.

### 2.1. Fields to Record in the Inventory

For each replay surface, record:

- Asset ID, endpoint, or related service.
- Credential or message type.
- Issuer or message-generating system.
- Principal, client, tenant, and audience.
- Storage location or places where the message may appear.
- Lifetime and acceptance window.
- Whether single-use enforcement is required.
- Replay detection mechanism and replay cache scope.
- Revocation, rotation, or invalidation mechanism.
- Actions that can be triggered.
- Owner, operations team, and review date.

Never place real tokens, OTPs, session IDs, private keys, or signed URLs in the inventory. Record only types, safe identifiers, secret-vault references, and necessary metadata.

## 3. Threat Model and Impact

A replay assessment must answer four questions: which messages can be captured, who can resend them, what the server checks, and what impact occurs if the message is accepted again.

### 3.1. Message Exposure Sources

- Compromised devices or browsers.
- Cookies, tokens, or URLs appearing in logs, traces, analytics, or crash reports.
- Clipboards, emails, chats, support tickets, or screenshots.
- Proxies, gateways, or monitoring systems recording requests.
- Secrets exposed in repositories, artifacts, or configurations.
- Overly permissive webhook endpoints or queue consumers.
- A compromised internal service capable of reading messages or credentials.

### 3.2. Impact

Replay can cause:

- Accessing data or APIs using another person's session.
- Re-executing payments, refunds, order creation, or state transitions.
- Bypassing MFA verification while a code remains valid.
- Minting new sessions from stolen refresh or remember-me tokens.
- Re-executing signed administrative requests.
- Recording duplicate events and corrupting business state.
- Generating load or exhausting resources via replayed valid requests.

Impact depends on the privileges attached to the message. A data-read request may cause information disclosure; a money-transfer or privilege-change request may cause irreversible impact. Therefore, prioritize replay surfaces with high privileges, sensitive data, or state-changing operations.

## 4. Anti-Replay Principles

An anti-replay design typically combines multiple layers. No single nonce field or short lifetime solves the entire problem by itself.

### 4.1. Freshness

Messages must be bound to current time or state. Timestamps, challenges, sequence numbers, or versions can be used. The server must verify the message falls within an accepted window.

### 4.2. Uniqueness

Each message or challenge carries a unique identifier within an appropriate scope. The server records consumed identifiers and rejects subsequent uses.

### 4.3. Sender Binding

Messages should be bound to the intended device, key, or client when supported by the model. DPoP and mutual TLS are ways to bind tokens to proof of possessing a key or certificate.

### 4.4. Least Privilege

Even if a credential is replayed, its permissions and lifetime must be narrow enough to bound impact. Restrict audience, scope, resource, method, and tenant.

### 4.5. Revocation and Rotation

Provide mechanisms to invalidate tokens or sessions upon reuse detection, lost devices, permission changes, or security incidents. Rotation must update server-side state and detect reuse of old credentials.

### 4.6. Safe Duplicate Handling

For business operations, use idempotency and state checks so retries do not create duplicate side effects. Idempotency does not replace authentication or credential replay protection, yet mitigates consequences when the same request is processed multiple times.

## 5. Nonces, Timestamps, `jti`, and Sequence Numbers

These values help the server determine whether a message is fresh and previously unused. Understand the distinct role of each.

| Mechanism | Role | Implementation Requirement |
|---|---|---|
| Nonce | Single-use value, typically randomly generated | Unpredictable, bound to session or request, consumed once |
| Timestamp | Message creation time | Acceptance window, controlled clock skew |
| `jti` | JWT ID, token identifier | Must store or check state if detecting used tokens |
| Sequence number | Ordering number in a stream | Server validates sequence, blocks duplicates, handles packet loss |
| Challenge | Server-issued value for one verification ceremony | Bound to principal, purpose, session, and lifetime |
| Event ID | Business event identifier | Consumer stores processing state to prevent duplicate side effects |

### 5.1. Nonce

A nonce (number used once) is a unique value generated for a single request or challenge. The server must record accepted nonces within the required scope and duration. If the same nonce appears again, the request must be rejected or handled per defined retry policy.

A nonce is effective only when bound to the protected data. For example, signatures must cover the nonce alongside method, URI, body, or body hash; if the nonce sits outside the signature, an attacker can alter or detach it from the request.

### 5.2. Timestamp and Clock Skew

Timestamps help reject requests that are too old or too far in the future. Servers typically accept a bounded time window around current time. The window must balance network latency and clock drift.

Requirements:

- Synchronize server clocks using trusted time sources.
- Specify timestamp units and format explicitly.
- Bound acceptable clock skew.
- Reject timestamps too far in the past or future.
- Combine timestamps with nonces or request IDs to block duplicates within the same window.
- Never rely solely on timestamps because a request can still be replayed multiple times within the valid window.

### 5.3. JWT ID (`jti`)

The `jti` claim provides a unique identifier for a JWT. It helps record, revoke, or detect reuse of a token in flows requiring single-use enforcement. However, the presence of `jti` alone does not stop replay. The server must persist or query related state and decide how to handle an already-seen `jti`.

For bearer access tokens used across multiple API requests, marking `jti` as consumed on the first request is usually unsuitable since those tokens are designed for multi-use within their lifetime. In those cases, use short lifetimes, narrow scopes, sender constraints, introspection, or denylists as required. Apply single-use semantics only to tokens designed to be used once.

### 5.4. Sequence Numbers

Sequence numbers are useful in ordered protocols or event streams. The server or consumer stores the latest processed number and rejects older or duplicate numbers. Account for out-of-order messages, dropped messages, counter resets, and multiple producers emitting events.

## 6. Protecting Session Cookies Against Replay

Session cookies are bearer credentials. If an attacker obtains a cookie, they can resend it from another client until the server revokes it or the session expires.

Key measures:

- Use HTTPS and appropriate `Secure`, `HttpOnly`, and `SameSite` cookie attributes.
- Never log cookies or session IDs in logs, URLs, analytics, or telemetry.
- Use high-entropy random session IDs.
- Rotate session IDs after login, MFA completion, and privilege elevation.
- Enforce server-side idle timeout and absolute timeout.
- Revoke sessions on logout, password reset, account disablement, or indicators of compromise.
- Monitor anomalous sessions by device, location, network, and behavior as appropriate.
- Require re-authentication for high-impact actions.
- Consider binding sessions to devices or keys when supported by the application model without risking locking out legitimate users accidentally.

IP addresses or User-Agents are not strong evidence for session binding because they can change or be shared. Never automatically lock an account solely because an IP address changes. Use combined risk signals and appropriate step-up mechanisms.

### 6.1. Detecting Replayed Sessions

Monitor for:

- The same session fingerprint appearing concurrently in implausible contexts.
- A session active from a new device or region combined with sensitive actions.
- Session activity continuing after user logout or a revocation event.
- An old session ID used after rotation.
- Sudden spikes in data-read requests or administrative actions.

When indicators appear, the system can prompt for re-authentication, revoke the session, or escalate alerts to SOC. Avoid treating every network shift as replay; retain evidence and evaluate by confidence level.

## 7. Access Tokens and Sender-Constrained Tokens

Bearer access tokens can be used by any party holding a valid token. If exposed, short lifetimes and narrow scopes shrink the impact window and blast radius, yet do not prevent another party from using the token while it remains valid.

### 7.1. Reducing Bearer Token Impact

- Restrict `aud` to the exact API or resource server.
- Restrict scopes and permissions to need.
- Use risk-appropriate lifetimes.
- Never place tokens in URLs or logs.
- Protect token storage on clients and servers.
- Revoke or introspect tokens when architecture requires immediate state control.
- Rotate signing keys and protect keys at the issuer.

Never assume a signed JWT cannot be replayed. Signatures verify origin and integrity; they do not prove the current sender is the client originally issued the token.

### 7.2. DPoP

Demonstrating Proof of Possession (DPoP) binds a token to a client's public key. The client generates a signed proof for the request containing details such as method, URI, timestamp, `jti`, and optionally a server nonce. The resource server verifies the proof and links the key to the token.

Checks typically required:

- Proof signature is valid and key matches the token.
- Method and URI match the actual request.
- Timestamp falls within the acceptable window.
- `jti` or proof ID has not been seen within the anti-replay window.
- Server nonce is valid when nonces are required.
- Token is bound to the exact key thumbprint.

DPoP reduces usability of tokens stolen independently of the private key, yet does not fully protect when the device or process holding the key is compromised.

### 7.3. Mutual TLS

Mutual TLS (mTLS) authenticates both server and client using certificates. Tokens can be bound to client certificates, preventing a party holding only the token without the corresponding private key from using the token as intended.

Manage certificate and private key issuance, renewal, and revocation; verify certificate binding at resource servers; protect traffic through proxies; and define handling when certificates expire or are revoked.

## 8. Refresh Token Rotation and Reuse Detection

Refresh tokens typically outlive access tokens and can mint new access tokens. Hence, they are high-value targets if stolen.

With refresh token rotation, on each successful use, the authorization server issues a new refresh token and invalidates the old one. If the old token is used again, it may indicate the token was copied.

Reference flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server
    participant D as Token Store
    C->>A: Send refresh token R1
    A->>D: Check status of R1
    D-->>A: R1 is valid
    A->>D: Mark R1 used, create R2
    A-->>C: New access token and refresh token R2
    C->>A: Later resend R1
    A->>D: Check R1
    D-->>A: R1 already used
    A->>D: Revoke token family per policy
    A-->>C: Reject and require re-authentication
~~~

Implementation requirements:

- Store token or token-family state server-side.
- Execute consuming the old token and creating the new token atomically.
- Bind tokens to the appropriate client, grant, principal, and session.
- Detect reuse of superseded tokens.
- Enforce a policy to revoke the token family upon confirmed reuse.
- Never log raw refresh tokens.
- Protect tokens on clients and provide logout/revocation mechanisms.

Handle race conditions when a client sends two refresh requests nearly simultaneously. If both requests use `R1`, the system must have clear rules so two valid token branches are not issued unintentionally. Serialize per token family, use versioning, or use transaction/compare-and-swap semantics.

Reuse detection can trigger false positives if a client retries after a timeout while the server already processed the first request. Design systems to distinguish legitimate retries from old tokens reused by another client, log adequate context, and enforce appropriate policies.

## 9. OTP, TOTP, and One-Time Verification Codes

OTPs are commonly used for MFA, transaction verification, or account recovery. A code having a time limit does not mean it is single-use.

### 9.1. TOTP

TOTP generates codes from a secret and a time step. Within a time window, the same code can remain valid. If the server accepts that code multiple times, an observer who sees the code could resubmit it within the same window.

Mitigations:

- Limit the accepted time-step window.
- Store the latest accepted time step per credential.
- Reject reuse of the same time step per policy.
- Update acceptance state atomically.
- Rate-limit attempts and record anomalies.
- Protect TOTP secrets in a secret vault.

### 9.2. HOTP

HOTP relies on a counter. The server must check the counter within an allowed window and atomically update the consumed counter. Never accept the same counter again after successful verification.

### 9.3. OTP Sent via SMS or Email

Codes must be bound to a specific principal, purpose, and challenge. Upon successful verification, mark the code used and reject any reuse. Restrict lifetime, attempt count, and resend frequency. Never log OTPs or display them again after issuance.

### 9.4. Recovery Codes

Recovery codes should have high entropy, be stored hashed, be single-use, and be marked consumed atomically. After use, safely show remaining status to the user and offer regeneration of a fresh set.

## 10. WebAuthn and Challenge-Response

WebAuthn uses a server-generated challenge signed by an authenticator. The challenge binds the assertion to a specific verification ceremony.

The server must:

- Generate a random challenge with high entropy.
- Bind the challenge to principal, session, RP ID, and purpose.
- Set a short lifetime.
- Store pending state and consume the challenge once.
- Verify origin, RP ID hash, signature, user presence, and user verification per policy.
- Reject used, expired, or cross-session challenges.
- Update consumption state atomically.

Never verify the signature while ignoring the challenge. A validly signed assertion from an earlier session must never be accepted for a new login.

## 11. OAuth and OpenID Connect

OAuth/OIDC flows contain multiple values requiring replay protection. Each value serves a distinct function.

### 11.1. Authorization Code

Authorization codes must be short-lived, bound to client and redirect URI, and exchangeable only once. The authorization server must mark the code used atomically so two concurrent requests cannot exchange the same code for two token sets.

PKCE binds the code to the client's verifier and reduces code interception risk. PKCE does not replace the requirement that authorization codes be single-use.

### 11.2. State and Nonce

- `state` binds the authorization response to the initiated login request and helps prevent CSRF.
- `nonce` in OIDC binds the ID token to the initial authentication request and helps detect replayed tokens or flow mix-ups.

The server must store `state`/`nonce` in an appropriate context, verify values on callback, and consume the state upon completion. Never accept arbitrary client-supplied `state` or reuse completed states.

### 11.3. ID Tokens and Access Tokens

When validating ID tokens, check signature, issuer, audience, lifetime, `nonce`, and mandatory claims. ID tokens confirm login outcomes; never use them instead of access tokens to call APIs.

Bearer access tokens are multi-use by design. Restrict audience, scope, and lifetime; apply sender constraints or introspection when risk demands.

## 12. Password Reset, Magic Links, and Recovery Links

Tokens in emails or SMS can authorize password changes or logins. If exposed and still valid, they can be replayed.

Secure design requires:

- Sufficiently random tokens bound to one principal and one purpose.
- Short lifetimes suited to the usage flow.
- Storing hashes of tokens where appropriate.
- Single-use consumption after the operation succeeds.
- Atomic token state updates to block two concurrent requests.
- Never logging full tokens in logs, analytics, or referrers.
- Revoking old tokens when issuing a new token per policy.
- Revoking or re-evaluating sessions after password resets.
- Notifying users of completed changes.

Login magic links must be bound to account, client, and purpose. Avoid automatically completing login simply because an email security scanner opens the URL before the user. Require an in-browser confirmation step or appropriate mechanism to prevent scanners from accidentally consuming links.

## 13. Anti-Replay for Signed API Requests

Some APIs require clients to sign requests using a private key or shared secret. Signatures protect integrity and authenticate origin, yet valid requests can still be replayed unless the server checks freshness.

A design pattern may include:

- HTTP method.
- Canonical URI and query per standardized rules.
- Hash of the request body.
- Timestamp.
- Unique nonce or request ID.
- Key ID identifying the authorized key.
- Signature covering all fields above.

The server verifies signature, timestamp, nonce, and actual request content. Never sign ambiguously such that identical content could be interpreted as different requests.

### 13.1. Verification Workflow

1. Identify client and key from registered key ID.
2. Canonicalize method, URI, headers, and body per specification.
3. Compute body hash and reconstruct the string-to-sign.
4. Verify signature.
5. Verify timestamp falls within the accepted window.
6. Verify nonce or request ID has not been accepted within the relevant scope.
7. Record consumed nonce atomically.
8. Enforce resource authorization and execute business logic.
9. Record an audit event containing no secrets or private keys.

Nonces must be scoped to client/key ID and endpoint or resource when needed. Using one uncontrolled global nonce namespace across the entire system can cause collisions or cross-client denial of service.

## 14. Webhooks and Event Delivery

Webhooks are often re-sent when recipients fail to return success responses or when providers retry. This can be a legitimate retry, yet can also be abused if signatures do not bind payloads or event IDs are untracked.

### 14.1. Webhook Signature Verification

- Use HMAC or asymmetric signatures as supported by the provider.
- Verify against the raw request body or specified canonical representation.
- Compare signatures in constant time where appropriate.
- Verify timestamp and time window.
- Verify the secret or key ID belongs to the right provider and endpoint.
- Rotate secrets and support controlled transition windows.

Never verify signatures over parsed and re-serialized JSON if the specification requires the raw body; differences in whitespace, field ordering, or encoding can invalidate signatures.

### 14.2. Event ID and Deduplication

Each webhook should carry a stable event ID. Consumers store the event ID with processing status and reject or return the recorded result upon receiving duplicate events.

Recording event IDs and applying business side effects must be coordinated using transactions or appropriate inbox/outbox patterns. Marking an event processed before business logic completes risks losing events on mid-flight failures. Executing business logic before marking risks duplicate side effects on retries. Design transactions or idempotent operations to close this gap.

### 14.3. Legitimate Retries

A provider may resend a webhook on timeout even after the consumer finished processing. Responses for duplicate events must be consistent so providers stop retrying. Do not treat every duplicate event as an attack; inspect signature, event ID, timestamp, and processing history before classifying.

## 15. Idempotency and Preventing Duplicate Side Effects

Idempotency ensures multiple executions of the same logical request yield an outcome equivalent to a single execution. It is especially useful for payments, order creation, command submission, and webhooks.

For instance, a client sends a payment creation request that times out before receiving a response. The client retries with the same idempotency key. The server returns the recorded result instead of creating a new transaction.

An idempotency record is typically tied to:

- Principal or client.
- Endpoint and operation type.
- Idempotency key.
- Hash of the request payload.
- Processing state.
- Outcome or outcome reference.
- Creation and expiration timestamps.

If the same key is used with a different payload, the server should reject it or require the client to generate a new key. An idempotency key is not a credential and does not prove sender authorization. Every request still requires authentication, authorization, and integrity checks.

### 15.1. Distinguishing Protection Layers

| Control | Question Answered |
|---|---|
| Authentication | Who is sending the request? |
| Authorization | Is the sender permitted to perform the action? |
| Signature/MAC | Was the request altered and is its origin valid? |
| Anti-replay | Has this request or proof been used before, and is it fresh? |
| Idempotency | If the same operation is re-sent, will business side effects repeat? |
| Audit | Can decisions and outcomes be traced? |

A system may require all of these layers on the same high-impact endpoint.

## 16. TLS 1.3 0-RTT and Transport-Layer Replay Risks

TLS 1.3 supports early data (0-RTT) on certain reconnections to reduce latency. 0-RTT data can be replayed in certain deployment models and lacks the same anti-replay guarantees as post-handshake data.

For endpoints performing state changes, payments, permission updates, logins, or credential issuance, evaluate 0-RTT policies. Early data can be disabled for those endpoints, or permitted only for requests engineered to be replay-safe.

Never assume every `GET` is safe: some systems implement `GET` handlers that trigger side effects. Classify by actual endpoint behavior, not solely HTTP method.

## 17. Replay Caches and Storing Consumed State

When guaranteeing a nonce, challenge, code, or event ID is used only once, servers typically need a store of consumed states.

A replay cache must define:

- Key comprising message type, issuer/client, principal, and nonce or ID.
- Namespace isolation to avoid collisions across tenants or systems.
- Retention at least equal to the acceptance window plus clock skew and operational margin.
- Atomicity when checking and recording first use.
- Multi-instance and multi-region operation.
- Behavior when the cache or store is unavailable.
- Capacity limits and protection against cache exhaustion using bogus IDs.

A check-if-absent-then-write operation must execute atomically. If two concurrent requests check the same nonce before either writes, both could be accepted. Use unique constraints, atomic set-if-absent, transactions, or equivalent primitives.

### 17.1. Behavior When the Replay Store Fails

For sensitive operations, if nonces or consumed states cannot be verified, temporarily reject or require safe retries. Never bypass anti-replay merely to maintain availability if doing so removes controls over critical transactions or authentication.

Maintain failover, replication, and latency observability plans. For multi-region systems, clearly define uniqueness scope: global, per tenant, per issuer, or per client. Consistent design must ensure the same nonce cannot be accepted concurrently in two regions.

## 18. Logging and Replay Detection

Logs should help determine whether requests were used, replayed, or caused duplicate effects without storing credentials.

Fields that can be logged:

- Safe event ID or request ID.
- Principal/client, tenant, and key ID.
- Endpoint, method, and resource ID.
- Request timestamp and server receipt time.
- Verification results for signature, nonce, `jti`, or challenge.
- Rejection reason: expired, duplicate, wrong audience, invalid binding, or reused token.
- Fingerprinted idempotency key if needed.
- Correlation ID across gateway, API, and consumer.
- Business outcome and processing status.

Never log session cookies, access tokens, refresh tokens, OTPs, authorization codes, signed URLs, secrets, or private keys. Use keyed fingerprints or reference IDs unusable as credentials.

### 18.1. Signals to Alert On

- Reused nonce, `jti`, challenge, or event ID.
- Old refresh token used after rotation.
- Consumed authorization code or reset token reappearing.
- Same session fingerprint appearing in implausible contexts.
- Request timestamps drifting too far or spiking anomalously.
- A client generating abnormal volumes of nonces or request IDs.
- Sudden spikes in duplicate webhook events.
- Multiple validly signed requests with unusual payloads or sequences.
- Consumers reprocessing the same event or producing duplicate side effects.

A duplicate event is not automatically an attack. Retries, queue redeliveries, and timeouts are normal operational behavior. Correlate event ID, signature, timing, client, and business status before concluding.

## 19. Testing the Replay Surface Within Approved Scope

Testing must use only provisioned test accounts, tokens, challenges, webhook secrets, and test data. Never copy real users' cookies or tokens; never replay requests against production or third-party systems without separate authorization.

### 19.1. Sessions and Access Tokens

- Resend a test session cookie after logout and verify server rejection.
- Use an old session ID after rotation and verify it is no longer valid.
- Verify expired or wrong-audience tokens are rejected.
- Verify revoked bearer tokens are no longer accepted per the designed mechanism.
- If using DPoP/mTLS, verify proofs mismatched to keys or certificates are rejected.

### 19.2. Refresh Tokens

- Use a test refresh token once and verify a new token is issued.
- Resend the old token after rotation and check reuse detection.
- Send two concurrent refresh requests to verify race condition handling.
- Verify the token family is revoked per policy upon confirmed reuse.
- Verify logs contain no raw refresh tokens.

### 19.3. OTPs and Challenges

- Resend an already-accepted OTP within the same time step.
- Submit a consumed or expired challenge.
- Use a challenge belonging to another principal or session.
- Send two concurrent requests with the same challenge to test atomicity.
- Verify attempt limits and lifetimes are enforced.

### 19.4. OAuth/OIDC and Reset Tokens

- Exchange an authorization code a second time.
- Send callbacks with mismatched `state` or `nonce`.
- Reuse a consumed password reset token or magic link.
- Verify expired codes, states, and tokens are rejected.
- Verify callbacks reject wrong issuers or audiences.

### 19.5. Signed Requests, Webhooks, and Idempotency

- Resend a signed request with the same nonce and timestamp.
- Send a request with a timestamp outside the allowed window.
- Modify the body after signing and verify signature validation fails.
- Resend a webhook carrying an already-processed event ID.
- Send the same idempotency key with a different payload and verify rejection.
- Verify two consumers processing the same event concurrently do not cause duplicate side effects.

### 19.6. Stop Conditions

Stop testing if requests touch real data, real user tokens, out-of-scope endpoints, cause elevated system errors, or trigger unintended business effects. Record safe request IDs, timestamps, environment, and outcomes; never store credentials. Report to the point of contact per Rules of Engagement.

## 20. Example: Payment Status Update Webhook

A payment provider sends a webhook when a transaction completes. The payload includes event ID, transaction ID, status, timestamp, and signature. The receiving system updates the order accordingly.

A controlled design:

1. Receive the raw request body over HTTPS.
2. Identify the provider's key/secret by endpoint.
3. Verify the signature over the exact data per specification.
4. Check the timestamp falls within the permitted window.
5. Extract event ID and transaction ID.
6. Check whether the event ID was already processed.
7. Inside an appropriate transaction, record the event ID and update order state per valid state-transition rules.
8. If the event was already processed, return success or duplicate status per integration contract without repeating side effects.
9. Log an audit event with event ID, transaction reference, and outcome; never log raw secrets or signatures.
10. Route failed events to retry or dead-letter queue mechanisms per policy.

If the same event ID is resent with a different payload, do not treat it as a normal retry. Log the discrepancy, reject processing, and escalate for investigation because event identity is being used inconsistently.

## 21. Sample Replay Control Profile

The following YAML illustrates how to document an API receiving signed requests. Values must be adjusted to actual protocols, state stores, and policies.

~~~yaml
replay_control:
  id: signed-payment-api-v1
  endpoint:
    method: POST
    path: /api/v1/payments/confirm
    environment: production
    owner: payment_platform_team
  authentication:
    client_identity: registered_service_client
    token_audience: payment_api
    scope:
      - payment.confirm
  request_integrity:
    signature_required: true
    signed_fields:
      - method
      - canonical_uri
      - body_hash
      - timestamp
      - nonce
  freshness:
    timestamp_required: true
    accepted_clock_skew_seconds: policy_defined
    nonce_required: true
    nonce_single_use: true
  replay_detection:
    store: distributed_replay_store
    atomic_consume: true
    namespace:
      - client_id
      - endpoint_id
    retention: accepted_window_plus_clock_skew
    fail_behavior: reject_sensitive_operation
  idempotency:
    required: true
    key_scope:
      - principal
      - endpoint
    payload_hash_match_required: true
  audit:
    log_request_reference: true
    log_client_id: true
    log_nonce_value: false
    log_signature: false
    log_secret: false
  review:
    last_verified: "2026-11-28"
    test_suite: replay-control-regression
~~~

Fields `policy_defined` and `accepted_window_plus_clock_skew` are values to determine in real design. Never copy windows or retention directly from examples without assessing latency, clocks, request volume, and business requirements.

## 22. Operational Metrics

Track these metrics to evaluate anti-replay effectiveness:

| Metric | Meaning |
|---|---|
| Duplicate nonce rejection | Requests rejected due to already-used nonce |
| Reused `jti` count | JWT IDs or proof IDs detected as reused |
| Refresh token reuse events | Instances of old tokens used after rotation |
| OTP replay rejection | Already-accepted codes submitted again |
| Challenge replay rejection | Used or expired challenges resubmitted |
| Authorization code reuse | Instances of already-exchanged codes reappearing |
| Webhook duplicate rate | Proportion of duplicate events received |
| Idempotency conflict rate | Keys reused with differing payloads |
| Replay store availability | Availability and latency of the replay-protection store |
| Clock skew rejection | Requests rejected due to out-of-window timestamps |
| Duplicate side-effect incidents | Business side effects executed repeatedly |

Break down metrics by endpoint, client, issuer, tenant, and environment. Spikes in duplicate rates may stem from provider retries, timeouts, or queue redeliveries; cross-check processing status before concluding an attack.

## 23. Common Mistakes

**Assuming HTTPS stops all replay.** TLS protects data in transit, yet tokens captured from endpoints, logs, or devices can still be reused. Protect credential lifecycles and acceptance contexts.

**Assuming short-lived tokens suffice.** Tokens can still be replayed within their validity window. Combine sender binding, revocation, or reuse detection as needed.

**Adding `jti` without storing state.** The claim only provides an identifier. Without reuse-checking logic, it does not prevent replay by itself.

**Using timestamps without nonces.** Requests can be replayed multiple times inside a valid time window. Combine timestamps with unique identifiers.

**Checking a nonce and writing afterward in two separate operations.** Concurrent requests can both pass the check. Use atomic operations or unique constraints.

**Marking every access token consumed after its first request.** Bearer access tokens are normally multi-use. Apply single-use semantics only to credentials designed for single use.

**Rotating refresh tokens without reuse detection.** Old tokens may continue to be accepted. Store token-family state and detect reuse of superseded tokens.

**Validating OTPs solely by time.** TOTP codes can remain valid multiple times within the same time step. Track accepted time steps and consume atomically.

**Treating every duplicate webhook as an attack.** Providers routinely retry on timeouts. Verify signatures, event IDs, and processing state; build idempotent consumers.

**Confusing idempotency with authorization.** Idempotency keys only control duplicate effects. Every request still needs authentication, authorization, and integrity checks.

**Ignoring clock skew and retries.** Overly narrow windows break valid requests; overly wide windows expand replay windows. Synchronize clocks and measure operational data before tuning parameters.

**Logging sensitive tokens or nonces.** Logs can become a new source of credentials. Record fingerprints or safe references instead of reusable values.

## 24. Replay Surface Review Process

A review cycle can follow this sequence:

1. List session cookies, access/refresh tokens, OTPs, challenges, OAuth codes, reset links, signed requests, webhooks, and message queues.
2. Identify issuer, principal, client, audience, endpoint, resource, and granted permissions.
3. Map issuance, transmission, storage, verification, consumption, and revocation flows.
4. Determine replay windows, credential lifetimes, and impact if accepted again.
5. Verify whether nonces, timestamps, `jti`, sequence numbers, or event IDs are validated and persisted.
6. Verify check-and-consume operations execute atomically across multiple instances.
7. Review refresh token rotation, sender constraints, single-use codes, and session revocation.
8. Check webhooks, signed requests, idempotency, and queue consumer retries.
9. Check TLS 1.3 early data settings for state-changing endpoints.
10. Review logs, alerts, replay caches, clock synchronization, and store failure behavior.
11. Test using test credentials and data within approved scope.
12. Record findings, evidence, Owner, priority, and remediation deadline; update the attack surface inventory.

Each replay surface needs an owner, anti-replay mechanism, acceptance window, state storage, revocation policy, retry behavior, and test evidence. When these details are maintained alongside the inventory, security teams can identify which credentials remain replayable and where controls must be strengthened.

## Conclusion

The replay surface emerges wherever a system re-accepts sessions, tokens, challenges, or requests carrying authentication value or triggering actions. Effective defense requires identifying exactly which messages can be replayed, binding them to time, nonces, senders, and permission scopes, and recording consumption state atomically. Refresh token rotation, single-use OTPs, OAuth `state`/`nonce`, signed requests, webhook event IDs, and idempotency address distinct parts of the problem. When mechanisms are tailored to message types, paired with safe logging, and tested within permitted scope, organizations reduce session takeover, duplicate transactions, and credential reuse risks.
