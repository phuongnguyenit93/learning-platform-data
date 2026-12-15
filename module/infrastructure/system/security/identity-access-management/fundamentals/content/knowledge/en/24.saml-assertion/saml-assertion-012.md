# Replay protection

## 1. Why can a valid assertion still be abused?

Replay is the resubmission of a previously observed message so the system processes it an additional time. In SAML SSO, the target to protect is typically the assertion sent by the Identity Provider (IdP) to the Service Provider (SP) through the browser.

For example, an employee signs in to an admin portal using SSO. The IdP issues assertion `_assertion_demo_72`; the SP accepts it and creates a session. If someone obtains this message and resends it to the Assertion Consumer Service (ACS) while still valid, the SP must recognize that the assertion has already been used. A second successful signature verification does not prove this is a new sign-in attempt.

Signatures, encryption, and TLS protect different aspects of a message. They do not automatically create a memory that "this assertion has already been used". Replay protection requires coupling message validation with processing state at the SP. Fundamental threat analysis is presented in [OASIS SAML Security and Privacy Considerations, Section 6.4.5](https://docs.oasis-open.org/security/saml/v2.0/saml-sec-consider-2.0-os.pdf).

The goal of this article is to design the SAML ingestion path so that the same assertion does not create additional sign-in sessions when resent, even across different nodes or when two requests arrive nearly simultaneously.

## 2. Data elements to distinguish

| Data | Role during ingestion |
| --- | --- |
| `Assertion/@ID` | Identifies a used assertion |
| `Response/@ID` | Identifies the enclosing message |
| `InResponseTo` | Correlates `AuthnRequest` |
| `Recipient` | Restricts which ACS receives the assertion |
| `Audience` | Restricts which SP uses the assertion |
| `NotOnOrAfter` | Restricts acceptance time window |

For Web Browser SSO using HTTP POST, the profile requires the SP to record used assertion IDs for as long as the assertion remains acceptable under `SubjectConfirmationData/@NotOnOrAfter`. For flows with an `AuthnRequest`, `InResponseTo` in bearer subject confirmation must match the original request; unsolicited flows have separate rules. See [OASIS SAML Profiles, Sections 4.1.4.3–4.1.5](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

In the design below, assertion ID is the primary key of the replay cache. Response ID may also be tracked, but do not use it as a replacement for assertion ID: repackaging the same assertion should not create a new use.

`SessionIndex` serves to correlate IdP sessions, not as a one-time token per assertion. Similarly, using email or `NameID` as a replay key would mistakenly block other legitimate sign-ins by the same user.

## 3. Layered protection model

A practical configuration can combine three layers:

1. Message validation: confirm exact IdP, protected content, target SP, and acceptable timing.
2. Sign-in transaction correlation: locate a request that was issued, is pending, and belongs to the corresponding browser context.
3. Single-use recording: claim the right to use the assertion via an atomic operation before creating a session.

A replay cache cannot fix choosing the wrong XML element after signature verification. Therefore, the authentication flow must use the exact assertion validated by the library, rather than re-querying an element of the same name with arbitrary XML queries. Guidance on signature validation and XML handling is in [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html).

The diagram below is an illustrative design for SP-initiated SSO:

```mermaid
flowchart TD
    A[Receive SAMLResponse at ACS] --> B[Library validates message]
    B --> C{Valid and unexpired?}
    C -- No --> X[Reject sign-in]
    C -- Yes --> D{Request right context and pending?}
    D -- No --> X
    D -- Yes --> E[Claim assertion ID in shared store]
    E --> F{Claimed first time?}
    F -- No or store error --> X
    F -- Yes --> G[Consume request atomically]
    G --> H{Consumed successfully?}
    H -- No --> X
    H -- Yes --> I[Create application session]
```

Read-only checks can run first. The decisions "used for the first time" and "request still pending" must be enforced by concurrency-safe operations, not solely by an earlier read result.

## 4. Example of a transaction lifecycle

Suppose the SP creates request `_request_demo_41` at `09:00:00Z`. The SP stores server-side:

```text
requestId: _request_demo_41
expectedIdp: https://idp.example.test
spEntityId: https://portal.example.test/saml/metadata
acs: https://portal.example.test/saml/acs
browserBinding: <reference to sign-in context>
requestExpiresAt: 09:05:00Z
state: PENDING
```

This is an illustrative data model, not a SAML schema. Real request IDs must be generated using an appropriate random source; do not use predictable sequences like in the example.

The IdP returns assertion `_assertion_demo_72` at `09:00:20Z`. The validation library provides the application with validated data:

```text
issuer: https://idp.example.test
assertionId: _assertion_demo_72
inResponseTo: _request_demo_41
recipient: https://portal.example.test/saml/acs
audience: https://portal.example.test/saml/metadata
subjectConfirmationNotOnOrAfter: 09:03:00Z
conditionsNotOnOrAfter: 09:04:00Z
```

The application looks up the right sign-in transaction, performs checks, and marks the assertion as used. If the same message arrives again at `09:00:21Z`, the assertion still being unexpired does not make it a fresh use.

Three scenarios yield different outcomes:

| Submission | State at SP | Desired outcome |
| --- | --- | --- |
| First time, valid request | Request pending, assertion unused | May create session |
| Resending identical message | Assertion already used | Reject |
| New assertion for consumed request | Request no longer pending | Reject that transaction |

A user wanting to sign in again starts a new transaction. Do not restore a pending state on an old request to serve retries.

## 5. Key and replay store design

### 5.1. Key scoping

A key convention might be:

```text
saml-replay:v1:<security-domain>:<digest>
digest = SHA-256(lengthPrefixed(trustedIssuer, assertionId))
```

`trustedIssuer` here is the IdP identifier authenticated against trusted configuration. Do not write to the replay cache based on issuer and ID read directly from unvalidated XML.

`security-domain` defines the set of nodes that must jointly observe single-use state. If three replicas serve the same SP, all three must use the same key domain. Do not include each replica's hostname in the key, as that turns one assertion into three independent uses.

Including issuer in the key separates ID namespaces between IdPs. Hashing the tuple keeps key size bounded; unambiguous tuple encoding, such as length-prefixing each component, is still necessary. Key hashing does not replace checking issuer or signature.

### 5.2. Atomic operations

The following pattern has a race condition:

```text
if key not seen yet:
    write key
    create session
```

Two nodes can both read "not seen" before either writes. The result is both creating sessions.

Instead, the store needs an equivalent operation:

```text
tryClaim(key, expiresAt):
    write only if key does not exist
    write value and retention deadline in same operation
    return CLAIMED or ALREADY_USED
```

For example, Redis supports `SET key value NX PX <ttlMilliseconds>`: `NX` requires the key not to exist, and `PX` sets the expiration in milliseconds in the same command. See [Redis SET](https://redis.io/docs/latest/commands/set/).

```text
SET saml-replay:v1:portal:<digest> used NX PX <ttlMilliseconds>
```

The application must distinguish three outcomes:

| Store outcome | Sign-in handling |
| --- | --- |
| Write succeeded | Continue transaction |
| Key already exists | Reject replay |
| Timeout or connection error | Do not create session; return error retryable via a new transaction |

Do not interpret a timeout as "key did not exist". The server may have written the key before the client lost connection. Under uncertainty, preserving the single-use principle may require a legitimate sign-in attempt to start over.

### 5.3. Infrastructure guarantee boundaries

An atomic command on a storage node does not automatically prevent data loss during failover, eviction, or network partitions. The design must answer: after the SP has created a session, could another storage node forget the key just written?

If the answer is yes, the replay path could reopen. Depending on system requirements, choose a store with durable uniqueness constraints, an operational mode with appropriate guarantees, or pause accepting sign-ins during periods of lost consistency.

Sticky sessions are not a substitute: requests may hit another replica after restarts or when load-balancer configurations change.

## 6. Retention period must cover the full acceptable window

`NotOnOrAfter` is the exclusive upper bound of the time interval. `Conditions` and `SubjectConfirmationData` must be viewed in their proper context; do not equate assertion acceptance deadline with application session lifetime. Time semantics are defined in [OASIS SAML Core, Sections 2.4.1.2 and 2.5.1.2](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

For a defined ingestion policy, one can compute:

```text
acceptanceEnd =
    last instant at which the validator can still accept the assertion

retainUntil =
    acceptanceEnd + safety margin for drift between nodes and storage

ttl =
    retainUntil - current time
```

`acceptanceEnd` must accurately reflect the enforced limits: bearer confirmation deadline, Conditions deadline if present, assertion age limit if enforced by the SP, and allowed clock skew. Do not add clock skew twice in the validator yet only once in the replay cache.

Example created by this lesson:

```text
Bearer confirmation deadline:    09:03:00Z
Conditions deadline:             09:04:00Z
Configured clock skew:           30 seconds
Policy acceptance bound:         09:03:30Z
Additional retention margin:     10 seconds
Keep replay key at least until:  09:03:40Z
```

The numbers above only illustrate the calculation. In a real system, account for SP nodes with slow clocks and the storage system's clock. If there is no finite acceptance limit, reject per policy rather than picking an arbitrary TTL that lets assertions outlive the keys protecting them.

An assertion with multiple bearer confirmations creates an additional design requirement: the ID key must persist until no confirmation path remains acceptable to the validator. Do not compute TTL solely from the shortest confirmation deadline and let another confirmation extend the usage window.

Too short a TTL causes security flaws; longer-than-needed TTL increases storage usage. Capacity can be estimated:

```text
Active stored keys ≈ assertions accepted per second × average retention time
```

If an SP receives 200 assertions/second and retains them for an average of 240 seconds, steady-state capacity is around 48,000 keys, excluding headroom and overhead. Use these figures for capacity planning rather than enabling automatic eviction of still-valid keys from the cache.

## 7. Pseudocode for the SP ingestion path

The snippet below expresses ordering and processing contracts; it is not the API of a specific SAML library.

```text
function acceptSso(httpRequest):
    validated = samlLibrary.validate(httpRequest)

    # validated contains only data from the verified message.
    transaction = requests.findAndValidateBinding(
        validated.inResponseTo,
        currentBrowserContext
    )

    acceptanceEnd = policy.computeAcceptanceEnd(validated)
    if not policy.isCurrentlyAcceptable(validated, now):
        reject("INVALID_TIME")

    result = replayStore.tryClaim(
        keyFor(validated.trustedIssuer, validated.assertionId),
        retentionDeadline(acceptanceEnd)
    )

    if result == ALREADY_USED:
        reject("ASSERTION_ALREADY_USED")

    if result != CLAIMED:
        reject("REPLAY_STORE_UNAVAILABLE")

    # Checking conditions and transitioning state is one atomic operation:
    # matching browser binding, unexpired, state still PENDING.
    consumed = requests.consumePendingAtomically(
        transaction.id,
        currentBrowserContext,
        now
    )

    if not consumed:
        reject("REQUEST_NOT_PENDING")

    # Only now create authentication context and session cookie.
    return sessions.createFor(validated.subject)
```

The request store and replay cache may be two different systems. With the order above, if claiming the assertion succeeds but consuming the request or creating the session fails, the replay key is still retained. The user starts a new transaction; do not delete the key to reuse the assertion.

This approach prioritizes never accepting twice over trying to guarantee every single sign-in succeeds. If operations must be combined into a durable transaction, commit boundaries and session issuance must be explicitly designed. Two separate operations do not become a transaction simply by being placed next to each other in the same method.

Time checks at the final step must also happen sufficiently close to the consumption decision. Do not allow a request queued for a long time to rely on a time check result from minutes earlier.

## 8. OneTimeUse, IdP-initiated SSO, and protection limits

### 8.1. OneTimeUse does not implement single-use by itself

`<OneTimeUse/>` is a condition inside the assertion, not an attribute of Response. It expresses a reuse restriction; the SP still needs a mechanism to enforce and track used assertions. See [OASIS SAML Core, Section 2.5.1.5](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

Do not implement "enable replay cache only when OneTimeUse is seen". Anti-replay for the bearer HTTP POST flow must still operate on assertions received under that profile.

### 8.2. IdP-initiated flow requires a separate policy branch

IdP-initiated SSO does not start from a request issued by the SP, so the request-lookup step in the pseudocode cannot be applied verbatim. If supported, the SP must recognize that flow via explicit configuration, validate the message per the corresponding profile, and still enforce the replay cache.

Do not convert a response with a wrong `InResponseTo` into an IdP-initiated flow to let it pass. That is a bypass of sign-in transaction conditions.

[OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html) highlights the login CSRF risk of unsolicited responses. A replay cache only knows whether an assertion has appeared at the SP; it does not prove the user in the current browser actively initiated that sign-in.

### 8.3. Theft before first use

If an attacker obtains a bearer assertion before the SP records its first use, the replay cache may allow the attacker to claim the first use. Therefore, it is necessary to simultaneously protect transport, browser data, logs, and transaction context.

A new assertion ID issued by the IdP is a different assertion, even if the subject is identical. Controlling issuance at the IdP, protecting IdP sessions, and protecting application sessions are complementary layers that should not be confused with detecting the same assertion being resent.

## 9. Operations and scenarios to verify

Log enough events for investigation, while avoiding storing full `SAMLResponse`, assertion XML, cookies, or identity attribute contents. A minimal record can include event type, IdP identifier, SP, internal correlation ID, and an assertion ID fingerprint.

Useful signals include rejected replay counts, store errors, claim operation latency, capacity utilization, and clock drift. Do not label every duplicate submission an attack: a browser resubmitting a form also triggers replay, and still must be handled properly.

The table below lists design scenarios to verify during deployment, not proof that tests were executed on a specific product:

| Scenario | Required outcome |
| --- | --- |
| Valid assertion arrives first time | Creates at most one session for the transaction |
| Assertion resent while still valid | Rejected as already used |
| Two concurrent requests to two replicas | Only one claim operation succeeds |
| Same assertion in a different wrapper message | Still recognizes assertion as already used |
| New assertion attached to consumed request | Rejected because request is no longer pending |
| Request belonging to another browser context | Rejected before session creation |
| Expired or wrong-destination assertion | Rejected even if replay cache has no key yet |
| Replay store timeout | Does not create session from uncertain result |
| SP node restarts | Single-use state remains protected |
| Failover or eviction loses unexpired key | Detect guarantee limits and apply designed policy |
| Timestamp within allowed clock skew | Key not purged before acceptance window ends |
| Session creation fails after claim | Keep key; start a new sign-in transaction |

A design meets its goal when resending an assertion grants no additional access, single-use state is shared across the right scope, and infrastructure failures are not interpreted as permitting sign-in.
