# Recovery provider tests

## 1. Purpose and scope

An account recovery flow may depend on an email delivery service, SMS, code verification service, identity verification provider, or an organization's directory system. In this lesson, a **recovery provider** is a component supplying a capability outside the recovery orchestration domain; it may be a remote service or an internal implementation behind the same interface.

Provider tests must answer two questions: does the integration exchange data per contract, and does the integration outcome make the system grant the right recovery authority? A successful HTTP response only answers a very small part of the first question.

For example, the provider accepted an email send request, but the user never received the message. An SMS was delivered, yet the person entering the code may not be the owner of the account being recovered. A passing identity verification record likewise does not by itself prove that record is bound to the right account, right tenant, and right recovery request.

Within the scope of recovering passwords, MFA, passkeys, or authentication devices, learners need to know how to:

- Distinguish delivery status from verification evidence.
- Test adapters, communication contracts, and effects on domain state.
- Simulate network errors, undetermined outcomes, retries, and provider failover.
- Verify authenticated callbacks, duplicate-processing prevention, and proper context binding.
- Verify that provider incidents do not accidentally bypass risk controls, modify credentials, or create privileged sessions.
- Keep the test suite deterministic, failures reproducible, and prevent sending notifications to real users.

This lesson uses an illustrative application-defined contract. State names, endpoints, error codes, and deadlines in the examples must all be mapped to the actual contract before implementation.

## 2. Separating provider responsibilities from recovery decisions

A common design mistake is collapsing every outcome into a boolean `success`. Then `success=true` can simultaneously mean "queued email for sending", "code matched", or "authorized to replace MFA". Test suites struggle to detect when these meanings get swapped.

| Role | What the provider outcome can confirm | What the application must still verify |
|---|---|---|
| Email or SMS delivery | Request was accepted, rejected, or has a delivery report | Whether the user actually supplied valid evidence |
| Code or challenge verification | Code matches a challenge per contract | Which attempt, tenant, account, purpose, and generation the challenge belongs to |
| Identity verification | Record or check meets a required level | By what rule the identity was linked to the account owner |
| Organization directory system | Authentication or administrative outcome from a trusted source | Whether that source has authority over the account and recovery action under review |
| Internal orchestrator | Applies policy and transitions recovery state | Whether bindings, transactions, and credential/session effects are correct |

Sending an email may end in `ACCEPTED` or `DELIVERED`. Neither state is sufficient evidence to change a password. A code verification result may produce `Evidence`, yet policy may still require additional independent evidence, a waiting period, or manual review.

For passkeys, an identity verification provider cannot regenerate the private key of a lost passkey. The permitted flow can lead to registering a new authenticator once conditions are met. Tests must verify the exact action granted; never treat "recovery approved" as permission to perform arbitrary security operations.

### Invariants to serve as oracles

A **test oracle** is the rule used to decide whether an outcome is correct. For this lesson, the illustrative application invariants are:

1. A delivery outcome alone never produces a recovery grant.
2. Evidence from a different tenant, subject, purpose, or challenge generation must not be used.
3. Expired, cancelled, or superseded attempts must not be resurrected by late responses.
4. Processing a valid event multiple times does not increase the count of grants issued or credential changes.
5. An undetermined provider outcome must not be converted into passed verification evidence.
6. Until policy permits, existing passwords, MFA, passkey lists, and existing session permissions remain in their prior state.
7. When recovery actually completes, credential changes and session controls must match the chosen policy.

These invariants are the example's design contract, not a claim that every product must use the exact same state machine.

## 3. Test data model and context bindings

A useful fixture must contain enough information to catch misbound outcomes. Creating only `userId=1` and a fake provider that always succeeds hides most dangerous bugs.

Example recovery attempt in the test data store:

```text
attemptId          = attempt-a7
tenantId           = tenant-blue
accountId          = account-17
purpose            = REPLACE_LOST_MFA
challengeGeneration= 4
providerBinding    = provider-p / provider-account-blue / test
providerOperationId= operation-91
trustedSubjectRef  = subject-blue-17
channelSnapshot    = channel-version-8
policyVersion      = policy-12
state              = AWAITING_EVIDENCE
expiresAt          = 2030-01-01T00:10:00Z
```

Date and time values are merely fixed data for tests. Never use the machine's current time as the expiration deadline.

Create additional "near-miss but wrong" fixtures:

- Same external `accountId` representation but belonging to a different tenant.
- Same provider but different service account or different environment.
- Same user but different attempt, different purpose, or old `challengeGeneration`.
- Contact channel changed after the attempt was created.
- Attempt in `CANCELLED`, `EXPIRED`, or completed state.

`providerOperationId` should not be assumed globally unique across all providers. The mapping store must reflect the contract's actual namespace, such as provider, provider account, and environment. If one provider account serves multiple tenants, the application must store a trusted mapping from operation to attempt and tenant; never rely solely on a `tenantId` field self-reported in a callback.

`trustedSubjectRef` also needs clear provenance. An external identifier is meaningful only when linked to an internal account via a controlled process. Tests need cases with the same display name or address but a different stable subject.

## 4. Splitting test layers by what needs to be proven

| Layer | Real components | Controlled components | Bugs detectable |
|---|---|---|---|
| Policy unit test | Evidence acceptance rules and state machine | Provider returning normalized results | Accepting wrong purpose, stale evidence, or missing conditions |
| Adapter test | Serializer, HTTP client, parser, error mapping | HTTP stub or local server | Wrong headers, dropped fields, misinterpreted statuses |
| Contract test | Adapter and contract sample set | Schemas, managed fixtures, or sandbox | Contract drift, new enums, changed required fields |
| Integration test | Repository, transactions, inbox/outbox, scheduler | Fake provider with fault scenarios | Race conditions, partial writes, retries causing duplicate effects |
| Controlled end-to-end | Flow from initiation to credential change and session control | Test channels and synthetic accounts | Miswired steps or overly broad grants |

Directly mocking an interface suits policy unit tests. It does not test HTTP timeouts, request encoding, TLS, redirects, or raw bytes used for signature verification. Thus you need at least one layer traversing the real adapter and one layer traversing real storage.

Sandboxes provide supplementary interoperability evidence. They usually cannot trigger every scenario like "provider recorded the effect but dropped the connection before responding". Those scenarios require fault injection in a local environment.

A consumer-written contract test suite alone only proves the adapter matches stored assumptions. Confidence is higher when fixtures/schemas are checked against specific version documentation, provider-supplied valid samples, or controlled sandbox checks.

## 5. Testing adapter requests and responses

Suppose an adapter calls an illustrative verification service:

```http
POST /v1/checks HTTP/1.1
Host: verification.example.test
Authorization: Bearer <test-injected-credential>
Idempotency-Key: operation-91

{
  "subject_reference": "subject-blue-17",
  "purpose": "replace_lost_mfa",
  "challenge_reference": "challenge-a7-g4",
  "callback_reference": "callback-binding-61"
}
```

This is a dummy endpoint. Local tests must map it to a controllable server or inject a local base URL without making external network calls.

### 5.1. Outbound assertions

Tests should verify method, path, required payload, and request constraints:

- Credentials are selected from trusted configuration for the right provider account.
- Operation retries reuse the stored identifier.
- Purpose and challenge reference match the attempt granted ownership.
- Callback URL, redirect URL, and recovery URL come from controlled configuration.
- Outbound data contains only fields the provider genuinely needs.
- Serialization preserves characters, data types, and length limits.
- Client does not automatically forward credentials to another host on unexpected redirects.

If the provider needs an email or phone number to send a message, verify the value comes from the policy-selected channel, not directly from a new address typed by the recovery requester. Changing contact channels requires its own flow and verification level.

For recovery links, fixtures can use a known synthetic token to check templates and URL encoding. Logs, traces, and failure reports must not retain that token. Never place valid tokens into committed snapshots or CI artifacts.

### 5.2. Inbound assertions

Define specific domain outcomes instead of a boolean:

```text
Accepted(providerOperationId)
Rejected(reasonCategory)
TemporarilyUnavailable(retryHint)
UnknownOutcome(operationId)
VerifiedEvidence(binding, evidenceType, observedAt)
InvalidProviderResponse(reasonCategory)
```

Not every provider supports all outcome types. The adapter translates data per its own contract, while orchestration decides the next step.

Minimum inbound matrix:

| Simulated response | Expected example outcome |
|---|---|
| 2xx, body says accepted with valid reference | Record only that the job was accepted |
| 2xx missing required operation reference | Protocol error; do not infer verified |
| 2xx, body says rejected | Map to business rejected state |
| 2xx with unknown enum | Grant no evidence; signal contract drift |
| 2xx with new optional field | Accept if contract permits extension |
| Malformed JSON, wrong content type, or oversized body | Reject within configured resource bounds |
| 401 or 403 per contract | Report configuration/permission error; do not retry aggressively |
| 429 or 5xx | Apply provider-specific retry rules and remaining budget |
| Redirect to another host | Do not leak credentials or broaden call targets automatically |

Whether an error code is retryable must depend on endpoint documentation and operation semantics. An HTTP code alone does not prove the operation had no effect on the provider side.

Also test malformed error responses. A buggy parser must not swallow exceptions and return a default success state. New fields should follow defined compatibility rules; missing required fields or unrecognized security-relevant values must halt evidence issuance.

## 6. Timeouts, retries, and undetermined outcomes

### 6.1. A timeout does not prove the provider did not act

Consider this sequence:

```text
Application                    Provider
    | POST operation-91            |
    |----------------------------->|
    |                              | creates challenge / sends message
    |              connection lost |
    |<------------- X -------------|
    | no response received         |
```

From the application's perspective, the outcome is undetermined. If every retry generates a new operation, the user may receive multiple different challenges or multiple messages while the system stores only partial history.

Test scenarios must intentionally make the mock provider **record the effect first**, then close the connection. Simulating only "throw exception before calling provider" does not test this bug.

With a provider-supported idempotency contract, tests verify retries of the same operation keep the same key, same payload semantics, and stay within the key's validity window. Reusing the same key while changing subject or purpose must be detected rather than treated as a valid retry. This applies the request-identification pattern described in [AWS Builders’ Library: Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

If the provider lacks idempotency or reliable status lookup, the application cannot claim exactly-once remote execution. Tests must reflect that limit: the operation can transition to awaiting reconciliation, expire safely, or escalate per defined policy.

### 6.2. A retry scenario with virtual time

Example test policy: maximum of three total sends, wait intervals controlled by a virtual scheduler, and no further sends once the attempt expires. This is an illustrative configuration, not a production default.

```text
Given:
  attempt is unexpired; operation-91 is persisted
  attempt 1: provider records effect, then read timeout
  attempt 2: provider receives same key, returns reference of prior effect

When:
  run attempt 1
  advance virtual time to retry schedule
  run attempt 2

Then:
  2 HTTP invocations occurred
  only 1 business effect exists at the mock provider
  both requests used operation-91
  local attempt still has no verified evidence
  no recovery grant or credential mutation occurred
```

Distinguish HTTP invocation counts from business effect counts. Asserting invocation count equals one is the wrong goal for a retry mechanism.

### 6.3. Variants to include

- Connect timeout, read timeout, and mid-body read error.
- Timeout after provider creates challenge but before local saves reference.
- 429 with valid, missing, or unparseable retry-after hint.
- Retry timestamp falling outside attempt lifetime or idempotency window.
- Two instances claiming the same outbox item simultaneously.
- SDK automatic retries stacked with application retries inflating total request count.
- Circuit breaker open, freshly closed, or half-open probing.
- Attempt cancelled while an invocation is in flight; late success response must re-check current state.

Inject clocks, schedulers, and seeded jitter sources so tests control ordering. An assertion using a long `Thread.sleep` hoping a callback ran is both slow and hard to distinguish from a busy CI runner.

## 7. Callbacks and webhooks: verify both provenance and context

Webhooks typically traverse multiple layers: reverse proxy, HTTP framework, body-parsing middleware, and business handler. Tests must pass through layers that could alter signed data, rather than calling a method directly with an already-validated object.

For payload-signing schemes, raw byte extraction, algorithm, signed payload subset, and time bounds must match the provider contract. After source authentication, the application still needs replay protection and verification of which attempt the operation belongs to. These principles are covered in the [OWASP Webhook Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html); the scenarios below provide test design for the illustrative application.

### 7.1. Callback verification matrix

| Scenario | What must be observed |
|---|---|
| Valid signature over raw bytes and allowed key | Callback allowed to proceed to context checks |
| Single byte modified in body after signing | No evidence created or state transitioned |
| Missing signature, malformed format, or wrong algorithm | Rejected per contract; no fallback to unauthenticated mode |
| Valid signature using another provider account's secret | Result not attached to current attempt |
| Body parsed and re-serialized by middleware | Verifier still uses exact data required by contract |
| Timestamp outside configured window | Handled per provider freshness rule; does not extend attempt lifetime |
| New key and old key during rotation window | Only active approved key set is accepted |
| Old key revoked | No longer accepted past effective cutoff |
| Body size exceeds limit | Aborts early without unbounded memory allocation |

Not every provider includes signed timestamps or identical authentication schemes. If the contract provides no timestamp-based freshness, test the alternative designed control, such as status reconciliation via authenticated API and single-use operation management. Never invent a header and treat it as a provider-supplied guarantee.

Key IDs or routing info in requests may only be used to look up entries in an already-trusted configuration set. Tests must prove they cannot trigger fetching keys from arbitrary URLs or selecting an arbitrary tenant's secret.

### 7.2. A valid signature is not enough

Craft a callback properly signed with a test secret but carrying an operation reference belonging to another tenant. This callback passes transport authentication yet must still be blocked before creating evidence for the target account.

Vary each component one by one:

```text
providerId
providerAccount
environment
operationId
attemptId or operation -> attempt mapping
account/subject binding
purpose
challengeGeneration
```

If callbacks do not carry all fields above, the application retrieves them from local mappings created when initiating the operation. Tests should not artificially inject fields a real provider never sends, as doing so creates a false sense of security.

A `DELIVERED` receipt for email or SMS cannot become `VerifiedEvidence`. Nor is a `VERIFIED` outcome for a normal login purpose automatically sufficient to remove MFA or register a new passkey. Tests must verify the mapping point between provider vocabulary and domain vocabulary.

### 7.3. Replay and duplicate processing

For providers with stable event IDs, a deduplication key might be:

```text
(providerId, providerAccount, environment, eventId)
```

Key scope must match the uniqueness advertised by the provider. Never assume event IDs are globally unique if the contract only guarantees uniqueness within one account.

Critical test scenario:

1. Send an unauthenticated event with a guessed event ID.
2. Send the genuine, validly authenticated event with the same ID.
3. Verify the spoofed submission did not pre-occupy the deduplication key and block the genuine event.
4. Redeliver the genuine event multiple times, including concurrently across two instances.
5. Verify evidence is applied once and at most one domain effect occurs per policy.

Two processing patterns are common. The handler may apply the domain change and mark the event in the same transaction. Or the handler authenticates and persists the event into a durable inbox; a consumer applies the change and marks processed in an appropriate transaction. Tests must reflect the exact pattern used.

Returning 2xx before persisting the event risks losing it on crash because the provider considers delivery finished. Marking "processed" before applying the domain change risks dropping the effect on crash. Inject faults between those steps to prove inbox recovery mechanisms.

### 7.4. Late and out-of-order events

Sequences to test include:

```text
ACCEPTED -> DELIVERED
DELIVERED -> ACCEPTED
VERIFIED -> duplicate VERIFIED redelivery
local CANCELLED -> late VERIFIED
local EXPIRED -> VERIFIED with observedAt before expiresAt
old operation -> callback after creating a new challengeGeneration
```

Do not order state purely by timestamps if the provider does not guarantee that ordering. If decisions require authoritative state, simulate both the reconciliation API and failures of that API.

In the illustrative contract, an attempt already expired at the moment the application accepts evidence cannot grant authority, even if the callback reports an earlier verification time. A product allowing a grace window for late results must define the window, time source, and extra conditions explicitly; tests will follow that policy.

## 8. Java example: testing evidence eligibility conditions

The snippet below illustrates a unit test in Java 17 and JUnit 5. It does not call a real provider. The `Evidence` type represents data that has already passed callback authentication and operation lookup; in a real system, controllers must never construct "verified" data solely from caller-supplied fields.

The function under test only decides whether evidence is eligible for further policy consideration. It does not issue grants, change credentials, or replace transaction or signature tests.

```java
import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ProviderEvidencePolicyTest {
    enum State { AWAITING_EVIDENCE, CANCELLED, COMPLETED }
    enum Kind { DELIVERY_RECEIPT, VERIFIED_CHALLENGE }

    record Binding(
            String providerId,
            String providerAccount,
            String environment,
            String tenantId,
            String accountId,
            String attemptId,
            String operationId,
            String purpose,
            int generation) {}

    record Attempt(
            Binding binding,
            State state,
            Instant createdAt,
            Instant expiresAt) {}

    record Evidence(
            Binding binding,
            Kind kind,
            Instant observedAt) {}

    static final Instant START =
            Instant.parse("2030-01-01T00:00:00Z");
    static final Instant DEADLINE = START.plusSeconds(600);

    static Binding binding(String tenant, int generation) {
        return new Binding(
                "provider-p", "provider-account-blue", "test",
                tenant, "account-17", "attempt-a7", "operation-91",
                "REPLACE_LOST_MFA", generation);
    }

    static Attempt attempt(State state) {
        return new Attempt(
                binding("tenant-blue", 4), state, START, DEADLINE);
    }

    static boolean eligible(
            Attempt attempt, Evidence evidence, Instant now) {
        return attempt.state() == State.AWAITING_EVIDENCE
                && evidence.kind() == Kind.VERIFIED_CHALLENGE
                && attempt.binding().equals(evidence.binding())
                && !now.isBefore(attempt.createdAt())
                && now.isBefore(attempt.expiresAt())
                && !evidence.observedAt().isBefore(attempt.createdAt())
                && !evidence.observedAt().isAfter(now)
                && evidence.observedAt().isBefore(attempt.expiresAt());
    }

    static Evidence verified(String tenant, int generation) {
        return new Evidence(
                binding(tenant, generation),
                Kind.VERIFIED_CHALLENGE,
                START.plusSeconds(60));
    }

    @Test
    void matchingEvidenceCanBeConsideredBeforeDeadline() {
        assertTrue(eligible(
                attempt(State.AWAITING_EVIDENCE),
                verified("tenant-blue", 4),
                START.plusSeconds(90)));
    }

    @Test
    void deliveryReceiptDoesNotProveChallengeCompletion() {
        var receipt = new Evidence(
                binding("tenant-blue", 4),
                Kind.DELIVERY_RECEIPT,
                START.plusSeconds(60));

        assertFalse(eligible(
                attempt(State.AWAITING_EVIDENCE),
                receipt, START.plusSeconds(90)));
    }

    @Test
    void evidenceFromAnotherTenantIsRejected() {
        assertFalse(eligible(
                attempt(State.AWAITING_EVIDENCE),
                verified("tenant-red", 4),
                START.plusSeconds(90)));
    }

    @Test
    void previousChallengeGenerationIsRejected() {
        assertFalse(eligible(
                attempt(State.AWAITING_EVIDENCE),
                verified("tenant-blue", 3),
                START.plusSeconds(90)));
    }

    @Test
    void deadlineIsExclusiveEvenIfProviderVerifiedEarlier() {
        assertFalse(eligible(
                attempt(State.AWAITING_EVIDENCE),
                verified("tenant-blue", 4), DEADLINE));
    }

    @Test
    void terminalAttemptCannotBeReactivated() {
        for (var state : new State[] {
                State.CANCELLED, State.COMPLETED }) {
            assertFalse(eligible(
                    attempt(state),
                    verified("tenant-blue", 4),
                    START.plusSeconds(90)));
        }
    }
}
```

When expanding the test suite, use parameterized tests to vary provider account, environment, account, purpose, and operation one by one. Never write a single test changing tenant and assume all other bindings are verified.

The example uses strict time comparisons to make boundary conditions clear. If a provider contract permits clock skew, time normalization and validation must be tested separately with explicit bounds. Attempt expiration and signature verification windows are two distinct rules.

## 9. Testing transactions, inbox/outbox, and concurrency

Providers do not participate in local database transactions. Therefore, tests must deliberately create breakpoints between persisting an operation, calling the API, receiving callbacks, and recording state.

### 9.1. Operation initiation

One design pattern persists the attempt, operation, and outbox item in the same transaction. After commit, a dispatcher calls the provider.

Test:

- Rolling back the attempt-creation transaction leaves no outbox item eligible to be sent.
- Crashing after commit but before dispatch still allows a worker to pick up the job.
- Two competing dispatchers do not lose ownership of the operation.
- Stopping a dispatcher after the remote effect means re-running keeps the same operation identifier.
- Outbox lease expiration does not cause infinite retries past attempt lifetime.
- An attempt cancelled before dispatch is no longer sent merely because an old item sits in the queue.

An outbox guarantees outbound intent is persisted alongside local data in this design. It does not by itself provide exactly-once execution at the provider; that still depends on the remote contract.

### 9.2. Callback arriving before response

A real-world race occurs when a provider sends a callback very quickly before the initiating HTTP request finishes returning a response. If the application only creates the operation mapping after the response, the handler may fail to find the attempt.

Tests must control the schedule:

```text
1. Local persists operation and usable correlation reference.
2. Mock provider accepts request.
3. Mock provider emits callback before returning response.
4. Callback passes authentication, inbox, and context matching.
5. Initiating HTTP response is released.
6. Consumer processes to consistent state.
```

If the contract only reveals the operation ID in the response, the design needs a reconciliation mechanism or bounded storage for authenticated unmatched callbacks. Tests also cover callbacks that can never be matched: expiring, alerting, and granting no authority.

### 9.3. Two valid callbacks at the same time

Use a barrier or latch so two transactions observe the initial state together, then let them contend when updating. Run against the test environment's real database to verify the unique constraints, locking, or compare-and-set in use.

After both finish, verify:

- Exactly one valid business state transition is recorded.
- No two active recovery grants exist for the example's single-use decision.
- Credential version does not increment twice.
- Duplicate completion notifications or session revocation requests are not emitted beyond defined semantics.
- Failing transactions have a safe retry path without mistakenly marking events processed.

Never use an in-memory map repository to conclude production databases handle races properly. Conversely, do not force providers to send only one callback; the system must tolerate duplicate deliveries per contract.

### 9.4. Transaction scope on recovery completion

If changing credentials and marking the grant used are a local action, tests must verify rollbacks leave no half-finished state. If sessions live in another service, a single transaction spanning everything usually cannot be assumed.

Designs may use an auth version, restricted access state, or session revocation events via outbox. Assertions must verify the exact chosen mechanism: old sessions do not retain unauthorized access past the delay window, revocation messages are redelivered on failure, and APIs do not report completion in a stronger sense than actual guarantees.

## 10. Do provider failover and fallback preserve assurance levels?

When provider A fails, failing over to B can improve availability while also creating another path to attack the recovery flow. It is especially dangerous if "identity verification service is down" automatically degrades into "email only".

Separate two situations:

**Switching delivery route with equivalent capability.** For example, using another email provider to send the same message type to the already-selected channel. Test idempotency, content, references, callbacks, and duplicate-send cost. Two providers may not share idempotency keys, so one intent can produce two deliveries if A actually accepted before timing out.

**Switching proof method.** For example, moving from one combination of evidence to another method. Only permit this when policy approves an equivalent assurance level. Tests must prove a missing provider never turns into permission to skip MFA, skip waiting periods, or use an unverified new address.

A fallback matrix should cover:

| Fault point | Question to verify |
|---|---|
| A explicitly rejects before acting | Is B permitted by policy and given the right context? |
| A times out after acting | Is there reconciliation or handling for two coexisting operations? |
| A returns a result after B was selected | Is the old operation still eligible to contribute evidence? |
| A sends callback after a new challenge superseded it | Is the old generation rejected per policy? |
| B uses a different tenant provider account | Does routing keep the right credentials and namespace? |
| Both A and B fail | Does the flow wait, expire, or route to controlled support? |

In the example's operation-replacement design, a new operation carries a new `challengeGeneration` and the old operation is marked superseded. If a design intentionally allows multiple concurrent active operations, test evidence-aggregation rules so the same factor is not counted twice as two independent factors.

Fallback must also never disable rate limits. All routes serving one request must count toward the appropriate abuse budget, alongside per-provider quotas.

## 11. Provider outcomes must lead to proper account and session permissions

Integration tests should capture before-and-after snapshots of security state. Snapshots must not contain raw passwords, tokens, private keys, or full identity verification records.

Track verifiable values such as:

```text
credentialVersion
passwordHashChanged
mfaEnrollmentCount
activePasskeyIds
activeRecoveryGrantCount
authVersion
existingSessionAuthorizationResult
recoveryNotificationOutboxCount
```

For email-send-only operations, timeouts, invalidly signed callbacks, or mismatched evidence, verify no recovery grant is issued and no credential changes. For operations accepted by policy and completed by the user, verify the exact target credential changed, the spent grant cannot be reused, and sessions are handled per defined rules.

OWASP recommends that password recovery tokens be time-limited, single-use, and bound to the user; requesting recovery must not by itself alter account state. These points ground corresponding assertions in the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Specifically for MFA reset or new passkey enrollment, tests must also verify:

- The grant is scoped narrowly enough for the approved action.
- Purpose cannot be swapped in the final request to perform another action.
- Registering a new authenticator still enforces the corresponding verification/registration ceremony.
- Lost or suspected-compromised authenticators are handled per policy.
- A session created during recovery does not automatically carry full permissions of a normal login session.
- Callbacks arriving after credentials have changed cannot reopen a new modification window.

Checking that an endpoint returns 200 does not prove old sessions were revoked. Call a protected resource using the old session after the action and check authorization enforcement, or observe the auth version mechanism if that is the design used.

## 12. Notifications, sensitive data, and operational observability

Provider errors can include addresses, phone numbers, request payloads, or URLs containing tokens. Tests should use synthetic sentinel strings to check whether they appear in logs, traces, metric labels, dead-letter queues, and CI artifacts.

For example:

```text
syntheticEmail = recovery-sentinel-17@example.test
syntheticToken = TEST_ONLY_NEVER_VALID_TOKEN_17
syntheticOtp   = TEST_ONLY_CODE_17
```

Tests must cover both happy paths and exception paths. Redacting logs on success responses does not guarantee SDK exceptions avoid printing entire requests.

Useful observability data typically includes non-secret operation references, normalized error categories, provider accounts represented by internal IDs, and latencies. Never attach raw tokens, phone numbers, or identity documents to metric labels.

On public initiation APIs, check responses for existing and non-existing accounts against the product's anti-enumeration policy. Never return detailed provider errors solely on the real-account branch. For timing, avoid assertions expecting two requests to take strictly equal time; inspect asynchronous processing architecture and use designed distribution evaluations when timing side channels must be checked.

Other test branches:

- Provider reports an invalid address while the public API preserves an appropriate neutral message.
- Repeated user resend requests do not cause an email/SMS flood.
- Templates display the right purpose and language without injecting unescaped data.
- Recovery links use a trusted configured origin rather than arbitrary `Host` headers.
- Recovery completion notifications are generated per policy with a recovery path on delivery failure.
- Dead-letter queues do not become indefinite secret stores.

If payload tests genuinely require a verifiable token within the test system, scope it strictly to the needed test and destroy data afterward via fixture cleanup. Never export such contents to shared diagnostic artifacts.

## 13. Sandboxes, contract drift, and CI execution structure

A pragmatic pipeline has three groups:

1. **Every change:** policy tests, adapters with HTTP stubs, callback signature cases, and critical integration tests run locally.
2. **Scheduled or before integration changes:** contract/sandbox tests using synthetic accounts, scoped credentials, and controlled quotas.
3. **Before major releases:** crash recovery, race, outage, and fallback scenarios on an isolated integration environment.

Sandbox tests need safeguards against accidentally calling production: verify endpoints, provider accounts, environments, test credentials, and recipient allowlists. A single config variable named "test" does not prove outbound calls target the test environment.

Never make sandbox tests a mandatory dependency for every unit test. An external outage should be reported as an environment availability failure when true, but never use that label to mask reproducible adapter bugs.

To guard against contract drift, maintain versioned fixtures such as:

- Sanitized real success responses.
- Business error and authentication error responses.
- Callback samples signed with test keys and fixed body bytes.
- Samples with unknown enums, missing fields, and new fields.
- Schema/API versions, verification dates, and key assumptions.

Callback fixtures must preserve exact signed bytes; serializers altering whitespace can break signatures even when JSON objects are semantically identical. A dedicated test should prove signature verification actually fails when the payload is tampered with.

When upgrading SDKs or API versions, re-run adapter tests and retry scenarios. SDKs can change timeouts, retry behavior, or serialization even when domain interfaces remain unchanged.

## 14. End-to-end scenario: stale callback after user replaces MFA

Suppose a user loses their MFA device and creates attempt A:

```text
T0: A uses generation 4, provider operation P1.
T1: P1 times out after provider accepted it.
T2: Policy permits creating replacement operation P2, incrementing generation to 5.
T3: P2 returns valid evidence; other policy conditions are satisfied.
T4: User completes MFA replacement using a scoped grant.
T5: VERIFIED callback for P1, generation 4, finally arrives.
```

The test suite must hold callback P1 in a fixture-controlled queue and release it at T5. Never use random wait durations to orchestrate this scenario.

Assertions should focus on effects:

- Callback P1 may be recorded for audit, but produces no usable evidence.
- The completed attempt stays in a terminal state.
- Issued grant count does not increase.
- Newly enrolled MFA is not replaced, deleted, or supplemented with another authenticator.
- Old sessions remain subject to controls applied at T4.
- No duplicate "recovery succeeded" notification is emitted for the same decision.
- Redelivering callback P1 still causes no new effect.

Next, run a variant where P1 uses an event ID colliding with a callback from a different provider account. If deduplication keys only on event ID without necessary namespace fields, the test suite will catch legitimate events being dropped or misattributed.

## 15. Completing an evaluable recovery provider test suite

A valuable test catalog demonstrates clear traceability from risks to oracles, rather than merely counting tests or coverage percentages.

| Risk | Reproduction scenario | Primary oracle |
|---|---|---|
| Confusing delivery with verification | Receive only `DELIVERED` receipt | No recovery grant issued |
| Cross-tenant recovery | Valid callback for another tenant's operation | No changes on target account |
| Retry creates new operation | Provider executes then times out | Same operation/key; effects strictly per contract |
| Replay re-issues authorization | Concurrent duplicate callbacks | Single domain decision and no duplicate effects |
| Stale evidence resurrects attempt | Callback after cancel/expiry/generation bump | Attempt does not reopen |
| Lost event after crash | Kill process between inbox and processing | Safe reprocessing without losing durable intent |
| Fallback lowers assurance | Strong provider fails while weaker route available | Policy still enforces adequate evidence |
| Secret leakage on error | SDK exception containing sentinel | Logs and artifacts free of secrets |
| Session retains unauthorized permissions | Use old session after completion | Permissions restricted/revoked per design |

You can practice by disabling one check at a time in an illustrative adapter or policy: turning every 2xx into verified, dropping tenant binding, allowing old generations, generating a new key per retry, or marking inbox processed before the transaction. The test suite must fail at the corresponding oracle.

When a test fails, reports should include scenario, seed/execution schedule, before-and-after state, and sanitized references. A generic assertion "expected success but got error" is insufficient to distinguish provider bugs, contract bugs, and authorization bugs.

A complete recovery provider test suite must prove the application interprets evidence from dependent systems accurately and maintains recovery constraints when those systems are slow, failing, duplicating deliveries, or responding late. That is what directly connects integration reliability to preventing account takeover.
