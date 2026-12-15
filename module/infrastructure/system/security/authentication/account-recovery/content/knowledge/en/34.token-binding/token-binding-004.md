# Binding token to channel

## 1. What is binding a token to a recovery channel?

An account has a verified recovery email and a backup phone number. The system sends a password reset link via email. Upon receiving the token, the API reads a client-sent `channel` field to decide the next step. If merely changing `channel` from `EMAIL` to `SMS` causes the token to be accepted as proof of controlling the phone number, the system has allowed proof from one channel to be used under the name of another channel.

**Binding a token to a recovery channel** means the server associates the token with a specific channel and destination, and checks that binding when the token is used. In this article's examples, the token is also bound to the account, recovery request, purpose, and channel configuration version. Clients must not unilaterally alter the meaning of these values.

The acceptance condition can be expressed as:

```text
Token has valid secret
AND matches recovery request and account
AND matches purpose of the current step
AND matches channel and destination version bound at issuance
AND that channel is still permitted by current policy
AND token is unexpired, unused, and unrevoked
AND attempt limit has not been exceeded
```

This binding prevents cross-context misuse and helps invalidate tokens when recovery contact details change. It does not by itself prevent someone who stole the token from using it within that exact context. Mitigating that scenario requires additional proof-of-possession mechanisms or independent evidence commensurate with the risk level.

The data structures and rules below form an illustrative design for an account recovery system, not a literal protocol specification for every product.

## 2. Distinguishing different meanings of "channel"

| Concept | Example | What is bound |
| --- | --- | --- |
| Delivery channel and destination | Recovery email A, phone number B, registered app C | Token belongs to proof of that exact channel and destination |
| Business context | Password reset, new channel verification, MFA recovery | Token may only be used for the issued purpose |
| Browser or device context | A recovery session with its own secret | Continuing the flow may require an additional secret or key from that context |
| Protocol-layer cryptographic channel binding | An authentication protocol using data tied to a TLS connection | Authentication proof is linked to the secure channel per a specific protocol |

Sending a token via email is a delivery-channel choice. Storing `channel_kind = EMAIL` is metadata and part of server-side checks. Neither of these creates cryptographic channel binding.

Similarly, a token traveling over HTTPS is protected in transit between the corresponding TLS endpoints, but is not implicitly bound to the same device or same connection upon reuse. A user might open email on their phone and click the link on a computer; that is valid behavior if recovery policy permits it.

Throughout most of this article's examples, "channel" means **the recovery channel and destination established by the server**. The section on TLS near the end explains the pitfalls of conflating these two concepts.

## 3. What does it protect, and what limits remain?

| Scenario | How binding helps | Remaining limitations |
| --- | --- | --- |
| Client changes label `EMAIL` to `SMS` | Server reads channel from the challenge record, not client-declared labels | A leaked token can still be used as an email token without extra proof |
| Email destination changes after token dispatch | Channel version in token no longer matches current configuration | Version must be checked at execution time |
| Same short code appears in two challenges | Looks up exact challenge and compares in its isolated context | Short codes still need attempt limits and anti-guessing |
| Password reset token sent to MFA change API | Checks `purpose` and expected flow state | Owning email alone may be insufficient for MFA recovery |
| Recovery mailbox is compromised | Binding still identifies this as email proof | Does not prove the actor is the legitimate account owner |
| SMS provider reports delivery success | Delivery status is stored separately from verification status | "Sent" or "delivered" does not mean the user proved control |

OWASP recommends exchanging password reset info over a side channel using cryptographically random, time-limited, single-use tokens. For recovery after suspected compromise, one should not rely solely on recently added or modified recovery info. These principles are foundational; specific binding policies must still be designed per flow. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

## 4. Data model: binding to a specific destination

Storing only channel type `EMAIL` is insufficient. An account may have multiple emails, and the same email may be replaced, disabled, or re-registered over the account's lifecycle.

Example separating two record types:

```text
RecoveryChannelBinding
    tenant_id
    subject_id
    binding_id
    channel_kind
    destination_reference
    version
    state
    established_at
    policy_attributes

RecoveryChallenge
    challenge_id
    tenant_id
    subject_id
    recovery_flow_id
    purpose
    binding_id
    binding_version
    channel_kind
    generation
    token_verifier
    verifier_key_id
    issued_at
    expires_at
    failed_attempts
    state
```

`destination_reference` points to the destination in a protected store rather than placing full emails or phone numbers in every payload. `binding_id` is a stable internal identifier for the binding record; knowing this identifier is not proof of channel ownership.

`version` increments when changes affect channel usage rights: changing destination, revocation, or security-status changes. `generation` distinguishes challenge issuances within the same flow under resend policy. These two values address two distinct kinds of change.

Key points of the model:

- `tenant_id`, `subject_id`, and `binding_id` must belong to the same server-verified relationship. Do not merely check that `binding_id` exists.
- `channel_kind` is derived from the binding. Clients must not write the channel kind into the challenge as an authoritative attribute.
- `binding_version` snapshots the channel version at token issuance. During verification, it must be checked against the current state.
- `purpose` separates password reset, new email verification, MFA recovery, or request cancellation. Do not use one token for every action.
- `policy_attributes` can hold trust level or channel usage constraints. A single `verified = true` flag does not adequately describe whether a channel is permitted for high-risk operations.

If the destination changes from A to B, the example's choice is to increment the version and invalidate challenges tied to version A. Do not mutate an old token record so it suddenly means it was sent to and verified at B.

For emails or phone numbers, destination normalization must follow system-defined rules. Do not arbitrarily strip dots, remove subaddressing, or alter addresses assuming universal provider behavior. Bindings should reference an established internal binding rather than comparing strings repeatedly submitted by clients.

## 5. Issuing tokens: the server decides context

A challenge issuance can follow these steps:

1. Receive recovery initiation request and apply appropriate abuse limits.
2. Identify the account and channels currently permitted by policy for this flow.
3. If channel selection is offered, the client picks only a handle scoped to the flow's choices. The server re-checks usage rights and does not accept an arbitrary new address as a recovery destination.
4. Snapshot `binding_id`, `binding_version`, channel type, purpose, and challenge generation.
5. Generate a random secret, store the verifier and expiration, and link the challenge to the flow.
6. Dispatch the secret to the destination fetched from the binding. Record delivery status separately from verification status.

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery Service
    participant D as Recovery State Store
    participant P as Delivery Service
    U->>R: Request recovery, select channel handle
    R->>D: Verify binding belongs to account and is allowed
    D-->>R: binding_id, version, destination
    R->>D: Store challenge bound to binding and purpose
    R->>P: Send secret to established destination
    P-->>U: Recovery link or code
    U->>R: Submit challenge_id and received secret
    R->>D: Verify token, current binding, and flow state
    R->>D: Consume challenge and record channel-accurate proof
```

Public responses should not expose the full list of emails or phone numbers for an unauthenticated account. If a product displays partially masked destinations, evaluate how much information is safe to reveal in that context. The API must not become an enumeration tool for other users' recovery channels.

### Long tokens and short codes

A long random token can store its verifier using an appropriate cryptographic hash function. For short codes like OTPs, an unkeyed hash still lets anyone possessing the verifier exhaustively search the small code space. The illustrative design uses HMAC with a server-side key managed specifically for this code type.

Context can be included in the verifier input:

```text
context = encodeLengthPrefixed(
    tenant_id,
    subject_id,
    recovery_flow_id,
    challenge_id,
    purpose,
    binding_id,
    binding_version,
    generation
)

verifier = HMAC(server_key, context || secret_code)
```

This is pseudocode demonstrating context separation, not a standard protocol format. The encoding function must have no ambiguity between fields. The HMAC key must not be stored alongside challenge data; a key identifier is needed to manage key lifecycle and the lifetime of associated challenges.

Including context in the HMAC does not enlarge the space of possible OTP values and does not stop online guessing. For example, a six-digit code has only one million possibilities if uniformly distributed. Attempt limits, expiration, resend rates, and limits per account, flow, channel, and source must still be enforced. Verifier comparisons must use an appropriate comparison method to avoid timing leaks.

## 6. Using tokens: bindings must be checked on the server

A simple verification request might contain only:

```json
{
  "challenge_id": "challenge_demo_1",
  "proof": "<secret-received-by-user>"
}
```

These values are illustrative. `challenge_id` is a record selector, not an authentication secret. The server loads the account, flow, channel, and purpose from stored state. If an endpoint also accepts `channel` or `destination` for UI convenience, those fields must not override the existing binding.

The verification procedure can be expressed in pseudocode:

```text
verifyRecoveryChallenge(challengeId, proof, expectedPurpose):
    apply rate limits to the request
    look up challenge and flow by selector, not across all OTPs
    open transaction with consistent lock ordering:
        lock relevant security state, binding, flow, and challenge
        verify same tenant, same account, and valid binding relation
        verify flow is at a step accepting this proof type
        verify purpose == expectedPurpose from endpoint logic
        verify binding is still permitted by policy
        verify binding.version == challenge.binding_version
        verify generation and active challenge status
        verify expiration and attempt budget
        compare proof against the exact challenge's verifier
        if valid:
            conditionally transition challenge ACTIVE -> CONSUMED
            record proof of exact channel on the flow
            grant continuation authority strictly for the completed step
    commit appropriate state
```

Wrong-code branches must increment attempt counts in a way that is not rolled back alongside the business-failure branch. If the system throws an error and rolls back the counter on every mismatch, UI attempt limits lose practical effect.

Challenge consumption and evidence recording must be consistent. Do not record `email_verified_for_recovery` first and then fail while consuming the token, or consume the token without persisting the state needed to resume the rest of the flow.

Example server-recorded evidence:

```json
{
  "evidence_type": "RECOVERY_EMAIL_PROOF",
  "binding_id": "binding_demo_email",
  "binding_version": 4,
  "challenge_id": "challenge_demo_1",
  "recovery_flow_id": "flow_demo_1",
  "purpose": "PASSWORD_RESET",
  "verified_at": "2026-11-23T04:00:00Z"
}
```

This evidence only states that the corresponding email challenge was completed under the flow's rules. It is not proof of controlling a phone number, presenting legacy MFA, or qualifying to enroll a new passkey. The policy evaluation component must decide which next steps the aggregate current evidence authorizes.

If issuing a recovery grant after this step, the grant needs a narrow scope, a policy-governed short lifetime, and binding to the flow and accepted evidence. Do not turn a recovery token into a full login session merely because the token was entered correctly.

## 7. Resending, switching channels, and changing destinations

### Resending on the same channel

In the example, each challenge resend for the same flow and binding increments `generation` and renders the prior challenge unacceptable. Issuance and generation checking must be coordinated so two concurrent requests do not both create generations considered current.

If a user receives a delayed email and clicks an older link, the system can explain how to use the latest message without exposing detailed state to unauthorized callers. Multiple coexisting tokens can be designed, provided the rules clearly define how using one token affects the remaining ones; never let behavior depend arbitrarily on delivery order.

Resend policies must also prevent abuse. Someone who has not proven account ownership must not be able to continuously invalidate all of a victim's legitimate flows just via the "resend" button. Replacement limits within the flow, rate controls, and flow-creation conditions are options that should be designed together.

### Switching from email to SMS

Switching channels is a fresh server decision:

```text
Challenge E1: EMAIL, binding B-email, version 4
User requests channel switch
Server evaluates whether SMS is permitted for this flow
If permitted: issue challenge S1 for B-sms, version 2
Token E1 does not become SMS proof
```

Depending on policy, E1 may be revoked or remain as an independent email challenge. What is mandatory is that the server does not relabel E1 and treat it as sent to the phone number. If an MFA recovery step requires stronger proof than SMS, the user failing to receive an email is not a reason to automatically downgrade proof requirements.

### Changing address or phone number

A new address entered by someone undergoing recovery is not yet a trusted recovery channel for the account. Sending a code to that address can only prove deliverability at the new destination per the corresponding verification workflow; it does not by itself prove authority over the old account.

A channel-change flow must distinguish permission to propose a change, proof of controlling the new destination, and the decision to activate the new destination. Tokens verifying a new channel must have a distinct purpose. Tokens bound to the old channel version must be handled per chosen revocation policy, not automatically rebound to the new destination.

If a recovery grant was issued based on a channel that is later revoked, do not check the version only at the OTP entry step. The grant must be re-checked at the final operation, or invalidated upon that change. Otherwise, an old token may have already been exchanged for an intermediate grant that outlives the binding the system intended to terminate.

## 8. Race conditions between verification and channel changes

Suppose challenge C was issued for binding version 4. Two operations run close together:

```text
Request A: verify challenge C
Request B: invalidate binding or move to version 5
```

If A reads version 4, B commits version 5, and A proceeds to grant authority based on stale data, version checking becomes purely cosmetic.

One way to address this in the illustrative design is requiring both mutation paths to use the same security-record locking mechanism or the same version condition at the commit boundary. When B finishes first, A must observe the change and reject the old proof. When A finishes first, the intermediate grant A just created must still be subject to the relevant revocation rules when B completes afterward.

Lock ordering must stay consistent across token issuance, resends, verification, and channel updates so execution paths do not hold conflicting views of current state. If data spans multiple services, explicit coordination contracts and consistency guarantees are required; a slow channel-change event is insufficient to ensure sensitive operations immediately stop using the old version.

### User changes browser or network

Binding to a delivery channel is not synonymous with binding to IP or User-Agent. Users who lost a device often must switch devices; mobile networks can also change addresses mid-flow.

IP and device signals can inform risk evaluation. They are not cryptographic proof of controlling an email or phone number. If a product requires a recovery session secret or an extra device key, treat that as a distinct condition, cleanly handle opening links on another device, and provide a recovery path when the original device is lost.

Do not silently drop binding requirements when cookies are missing, yet do not add a "must match IP" rule and assume it makes a recovery channel safer.

## 9. How does cryptographic TLS channel binding differ?

RFC 9266 defines the `tls-exporter` channel binding type, compatible with TLS 1.3. This data is derived from the TLS connection for use by authentication protocols per channel-binding rules; it is not a secret to be arbitrarily used as an encryption or HMAC key for recovery tokens. [RFC 9266, Sections 2 and 4](https://www.rfc-editor.org/rfc/rfc9266.html#section-2)

In typical email flows, the email-request step and the link-click step occur over two different TLS connections. Hard-binding a token to the first connection does not naturally fit the user's need to open the link later. Standard web JavaScript also lacks a universal standard API for applications to extract the HTTPS connection's TLS exporter and complete a custom channel-binding protocol.

Therefore, real channel binding cannot be implemented by:

- Adding `channel = HTTPS` to a JWT and checking only the signature.
- Hashing an IP address or User-Agent and calling the result TLS binding.
- Trusting an `X-TLS-Channel` header from a public request without authenticating its origin and semantics.
- Treating a TLS connection from a reverse proxy to the backend as the end user's direct secure connection.

If TLS terminates at a gateway, the backend sees a different boundary. A design relying on TLS-layer evidence must define where evidence is verified, how trusted results reach the backend, and how clients are prevented from spoofing metadata. Merely forwarding a header string does not create an end-to-end cryptographic link.

### Certificate binding and proof of possession

There are mechanisms that bind a token to the presenter rather than to a recovery email connection:

| Mechanism | Primary binding | What should not be inferred |
| --- | --- | --- |
| OAuth mutual-TLS certificate-bound token | Certificate and possession of corresponding private key | Token is restricted strictly to the exact initial TLS connection |
| OAuth DPoP | Proof-of-possession key and application-layer proof | User controls an email, phone number, or passed an identity workflow |
| Email-bound recovery token | Binding and destination selected by the system to send the challenge | Token presenter is necessarily using the device that received the email |

RFC 8705 describes certificate-bound OAuth tokens, where the caller must prove possession of the corresponding private key via mutual TLS. RFC 9449 describes application-layer DPoP. These are protocol contracts requiring complete implementation, not properties achieved by adding a `binding` field to a recovery token. [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html#section-3), [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html#section-3)

When a user is recovering because they lost a device or key, forcing presentation of that exact lost key can render the recovery path unusable. Products should separate proving alternative evidence from revoking old keys and enrolling new ones; do not waive identity verification requirements just to bypass a binding failure.

## 10. Coordinating multiple channels and recovery purposes

Suppose policy requires two proofs for an MFA reset: one proof from an established recovery channel and another independent proof. The system must explicitly record which evidence types were completed, rather than merely summing successful challenge counts.

Two different tokens sent to the same mailbox do not constitute two independent channels. Email and SMS tied to the same compromised device can also share a common risk. Independence must be evaluated by control boundaries and threat models, not merely by `EMAIL` or `SMS` labels.

Similarly, verifying a new email destination does not automatically authorize resetting an account's password just because the user claims that account belongs to them. A piece of evidence is only valid when linked to the exact flow and business role for which it was issued.

Three distinct purposes can be pictured:

```text
VERIFY_NEW_RECOVERY_EMAIL -> prove delivery at new email
PASSWORD_RESET            -> complete a password reset step
MFA_RECOVERY              -> provide evidence for an MFA recovery workflow
```

Transitioning from one proof to permission for another action must go through server-side policy evaluation. If a token exchange step exists, the new token must reflect the exact permitted scope, purpose, lifetime, and bindings that must remain enforced.

For passkeys, a token sent via email does not prove possession of the old passkey's private key. It can be one component in a designed recovery flow, yet decisions to revoke old authenticators or enroll new authenticators still need separate control.

## 11. A concrete progression

Account A has email binding B at version 4. The system issues challenge C1 for flow F1, purpose `PASSWORD_RESET`, bound to B version 4.

| Subsequent action | Illustrative design decision |
| --- | --- |
| User enters valid C1 secret at password reset step of F1; binding B still valid | Consume C1 and record email proof for F1; proceed only within policy-permitted rights |
| Client sends C1 with `channel = SMS` | Do not treat as SMS proof; use server-stored binding and handle context mismatch per endpoint contract |
| Client sends C1 for flow F2 | Reject due to flow mismatch; do not reassign challenge to F2 |
| C1 is sent to MFA recovery endpoint | Reject due to unsuitable purpose |
| Binding B was revoked or moved to version 5 | Reject C1 even if secret and expiry remain valid |
| C1 was already used successfully once | Reject subsequent uses; do not issue another grant |
| User opens C1 in another browser; policy does not require browser binding | Do not reject solely for browser change; still verify all remaining conditions |
| Attacker intercepts C1 before use and presents it in valid context | Email binding alone does not distinguish attacker from legitimate user |

The last scenario highlights the need to accurately state assurance levels: which channel a token was delivered to and bound to is an important condition, yet possessing the token can still amount to bearer proof without supplementary mechanisms.

## 12. Operating without leaking tokens or destinations

Internal logs can record `challenge_id`, `recovery_flow_id`, channel kind, binding ID, version, and reason codes like `BINDING_VERSION_MISMATCH`. Do not log token secrets, OTPs, intact recovery links, or full destination addresses when unnecessary.

Internal IDs can still correlate user activity, so log access permissions and retention windows must be controlled. Public error messages should not let outsiders accurately distinguish whether an account exists, which channels it has, or when a phone number was just changed.

For email links, the server constructs URLs from trusted origin configuration; do not arbitrarily take `Host` or a client `redirect_uri` as where to send tokens. Token-handling pages should minimize URL leakage via logs, third-party resources, and referrer headers. A GET page load—including from an email previewer—should not automatically execute sensitive operations like resetting a password or enrolling an authenticator.

Useful observability metrics include binding version mismatch rates, wrong-purpose token usage, channel-switch frequency, excessive resends, and challenges revoked upon channel updates. Do not interpret every anomaly as an attack: delayed emails, users clicking old notifications, and device changes can also produce these signals.

A channel binding is valuable when established by the server from a trusted source, preserved in meaning throughout the flow, and checked at the actual authorization moment. Every channel switch, destination change, or token exchange must preserve the link between **account, recovery request, purpose, and proof of the exact channel**.
