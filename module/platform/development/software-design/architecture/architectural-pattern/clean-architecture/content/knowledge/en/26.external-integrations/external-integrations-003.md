# Using an Anti-Corruption Layer When External Languages or Models Differ

## 1. The problem: technically successful integration that corrupts the internal model

A learning platform integrates with a partner's LMS system. The LMS calls a learner a `student`, a lesson a `module`, and completion states have values `passed`, `done`, `in_progress`; its API returns timestamps in its own timezone and uses partner-managed course codes. In the internal system, however, the concepts are `Learner`, `Lesson`, `CompletionStatus`, `CourseId`, and UTC instants.

If LMS DTOs, enums, IDs, and rules are brought directly into the domain/application, the internal model gradually becomes dominated by the partner's terminology. When the provider renames fields, adds statuses, or changes time representations, those changes propagate into use cases, entities, APIs, and tests.

An **anti-corruption layer (ACL)** is a translation and boundary-protection layer between two models. It translates the language, structure, semantics, and errors of the external system into the contract owned by the application; in the reverse direction, it converts internal requests into a representation the partner understands. The goal is for the internal model to continue reflecting the product's own business domain.

In Clean Architecture, the ACL typically resides in **external integration adapters**. It depends on ports/models owned by the application and can use vendor SDKs, HTTP clients, schemas, or DTOs on the outside. The domain and use cases do not import those types.

## 2. When is an ACL needed?

Not every integration needs a complex translation layer. A simple adapter may suffice when the external API already has semantics nearly identical to the internal contract, changes infrequently, and involves no significant translation rules.

| Warning sign | Risk without an ACL |
| --- | --- |
| Same concept name, different meaning | Partner's `completed` may not mean completed under internal policy |
| One external status maps to multiple internal statuses | Information loss or misapplied rules |
| Multiple external statuses must be consolidated | Mapping rules duplicated across use cases |
| External IDs differ from internal IDs | Domain becomes coupled to vendor identifiers |
| Units, timezones, currencies, or precision differ | Rounding errors, wrong timestamps, or wrong business values |
| External API has distinct lifecycle/error semantics | Retries, timeouts, and vendor errors leak into the core |
| Vendor frequently changes schemas or versions | Technical changes cascade through the application |
| Multiple external systems represent the same concept differently | Domain must know about each individual provider |

Invest in an ACL when **semantic differences or change-propagation costs are significant**. If it is only a field rename with a stable one-to-one mapping, a small mapper inside the adapter can be enough. An ACL is not a reason to build abstractions for every DTO.

### 2.1. Distinguishing adapter, mapper, and anti-corruption layer

- **Adapter** converts an interface so two components can communicate; this is the architectural role at the boundary.
- **Mapper** transforms structure/values between two data types.
- **Anti-corruption layer** handles broader responsibilities when two models differ in language or meaning: mapping, normalizing statuses, converting units, resolving identities, interpreting errors, and protecting internal invariants.

An ACL is commonly implemented inside one or more adapters and uses mappers. Not every class needs to be named `AntiCorruptionLayer`; what matters is the translation responsibility and dependency direction.

## 3. Where an ACL sits in Clean Architecture

There are two primary integration directions:

1. **Inbound integration:** a partner calls a webhook or sends a message into the system. The adapter authenticates the sender, parses the external schema, translates it into an internal command, and calls an input port.
2. **Outbound integration:** a use case needs to call an external service. The application defines an output port in internal terminology; the adapter converts the request to the vendor API and translates the response/errors back to internal types.

```mermaid
flowchart LR
    EXT["External LMS / API"] --> IN["Inbound adapter + ACL"]
    IN --> IP["Application input port"]
    IP --> UC["Use case"]
    UC --> OP["Application output port"]
    OP --> OUT["Outbound adapter + ACL"]
    OUT --> EXT2["External service"]
    UC --> DOM["Domain model / policies"]
```

Arrows show communication flow. The key rule is that **source dependencies point inward**: the application defines ports; outer adapters implement them. The domain knows nothing of vendor SDKs, payloads, status codes, or exceptions.

### 3.1. Responsibility placement principles

| Responsibility | Appropriate place |
| --- | --- |
| HTTP signature, auth headers, webhook envelope | Inbound adapter |
| Vendor-defined DTOs/schemas | Adapter/ACL |
| Translating external IDs to internal IDs | ACL via an identity mapping port/repository |
| Converting statuses and units | ACL when bridging model differences |
| Deciding whether a learner qualifies for completion | Domain/application policy |
| Persisting internal completion status | Output port and persistence adapter |
| Retry/timeout/circuit breaker when calling vendor | Outbound adapter or integration orchestration |
| Converting business outcomes into internal HTTP responses | Presenter/API adapter |

The ACL must not decide internal policy just to make a vendor integration work. For example, if a vendor sends `passed`, the ACL can translate it into a defined internal assessment result; however, whether that result grants a certificate remains the decision of the use case/domain policy.

## 4. Protecting internal language with application-owned contracts

Consider a use case that records lesson completion results. The internal contract uses the product's terminology:

```java
// domain/completion/CompletionStatus.java
package vn.edu.learning.completion.domain;

public enum CompletionStatus {
    IN_PROGRESS,
    COMPLETED,
    PASSED,
    FAILED
}
```

```java
// application/completion/RecordLessonCompletion.java
package vn.edu.learning.completion.application;

public interface RecordLessonCompletion {
    void execute(RecordLessonCompletionCommand command);
}
```

```java
// application/completion/RecordLessonCompletionCommand.java
package vn.edu.learning.completion.application;

import java.time.Instant;
import java.util.Objects;
import java.util.Optional;
import vn.edu.learning.completion.domain.CompletionStatus;
import vn.edu.learning.completion.domain.LearnerId;
import vn.edu.learning.completion.domain.LessonId;

public record RecordLessonCompletionCommand(
        LearnerId learnerId,
        LessonId lessonId,
        CompletionStatus status,
        Optional<Instant> completedAt) {
    public RecordLessonCompletionCommand {
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(lessonId);
        Objects.requireNonNull(status);
        completedAt = completedAt == null
                ? Optional.empty() : completedAt;
    }
}
```

`LearnerId` and `LessonId` are value types belonging to the internal model (for example, record wrappers around IDs). The command contains no `VendorXWebhook`, `student_ref`, `module_code`, `OffsetDateTime`, or SDK responses. Those types appear only in the adapter.

The output port for persistence also uses internal terminology:

```java
// application/completion/CompletionRepository.java
package vn.edu.learning.completion.application;

public interface CompletionRepository {
    void record(RecordLessonCompletionCommand command);
}
```

The use case can check current state, validate state transitions, and save via the repository. The ACL only translates external data into a command; it must not bypass the use case and write directly to domain tables.

## 5. Inbound ACL example: webhook from a partner LMS

Suppose a vendor sends the payload:

```json
{
  "event": "module.progress.changed",
  "student_ref": "stu-9081",
  "module_ref": "mod-221",
  "state": "passed",
  "completed_at": "2026-11-20T17:30:00+07:00",
  "score_percent": 87.5
}
```

This is the partner's language and schema. The internal system needs mapped learner/lesson IDs, an internal status, and an absolute instant. Use cases should not parse `student_ref` or interpret the string `passed` directly.

### 5.1. External DTOs exist only in the adapter

```java
// adapters/lms/vendorx/VendorXProgressWebhook.java
package vn.edu.learning.adapters.lms.vendorx;

import java.math.BigDecimal;

public record VendorXProgressWebhook(
        String event,
        String student_ref,
        String module_ref,
        String state,
        String completed_at,
        BigDecimal score_percent) {}
```

Field names match the vendor schema for accurate deserialization. Never reuse this DTO as a domain entity or application command.

### 5.2. Identity mapping is an explicit capability

An external ID is not an internal ID. A mapping port can be owned by the application when use cases or adapters need to look up partner identities:

```java
// application/integrations/ExternalIdentityLookup.java
package vn.edu.learning.integrations;

import java.util.Optional;
import vn.edu.learning.completion.domain.LearnerId;
import vn.edu.learning.completion.domain.LessonId;

public interface ExternalIdentityLookup {
    Optional<LearnerId> learnerId(String partnerCode, String externalId);
    Optional<LessonId> lessonId(String partnerCode, String externalId);
}
```

The implementation may query a mapping table or an identity service. `partnerCode` is a configured/allowlisted partner identifier, not an arbitrary string self-declared by the webhook. A missing mapping is an integration error to be quarantined or handled by a workflow; never auto-create internal learners/lessons for every unknown ID.

### 5.3. Controlled translation of statuses and timestamps

```java
// adapters/lms/vendorx/VendorXCompletionTranslator.java
package vn.edu.learning.adapters.lms.vendorx;

import vn.edu.learning.completion.application.*;
import vn.edu.learning.completion.domain.CompletionStatus;
import vn.edu.learning.completion.domain.LearnerId;
import vn.edu.learning.completion.domain.LessonId;
import vn.edu.learning.integrations.ExternalIdentityLookup;

import java.time.OffsetDateTime;
import java.util.Optional;

final class VendorXCompletionTranslator {
    private static final String PARTNER = "vendor-x";
    private final ExternalIdentityLookup identities;

    VendorXCompletionTranslator(ExternalIdentityLookup identities) {
        this.identities = identities;
    }

    RecordLessonCompletionCommand translate(
            VendorXProgressWebhook payload) {
        LearnerId learner = identities.learnerId(
                PARTNER, payload.student_ref())
            .orElseThrow(() -> new UnknownExternalIdentity("student"));
        LessonId lesson = identities.lessonId(
                PARTNER, payload.module_ref())
            .orElseThrow(() -> new UnknownExternalIdentity("module"));

        CompletionStatus status = switch (payload.state()) {
            case "in_progress" -> CompletionStatus.IN_PROGRESS;
            case "done" -> CompletionStatus.COMPLETED;
            case "passed" -> CompletionStatus.PASSED;
            case "failed" -> CompletionStatus.FAILED;
            default -> throw new UnsupportedVendorValue(
                    "state", payload.state());
        };

        Optional<java.time.Instant> completedAt =
                Optional.ofNullable(payload.completed_at())
                        .map(OffsetDateTime::parse)
                        .map(OffsetDateTime::toInstant);

        return new RecordLessonCompletionCommand(
                learner, lesson, status, completedAt);
    }
}
```

This example mapping assumes the vendor contract confirms that `done` and `passed` are distinct outcomes. If the product has only a single `COMPLETED` status, decide explicitly whether to preserve the assessment outcome in another model; do not merge `passed` and `done` if doing so loses business meaning.

`OffsetDateTime` parses the offset in the payload and converts it to an `Instant`, avoiding timezone loss. If the vendor sends timestamps without an offset, specify the source timezone in the contract; do not default to the host machine's timezone.

`UnknownExternalIdentity` and `UnsupportedVendorValue` are ACL error types caught by the adapter and routed to appropriate quarantine/alerting. Do not let vendor exceptions or unknown status strings reach the domain.

`DateTimeParseException` from a malformed timestamp is also an external payload error; the handler should quarantine and increment an error-type metric rather than substituting the current time. Choosing a default timestamp can corrupt completion history.

The example omits `score_percent` from the command because the illustrative use case only records status. If scores are meaningful to the business, create an internal value object (such as `Score` in range `0..100`), validate precision/range, and pass it in the command; if unused, document it as an external field outside the internal contract. Similarly, if a terminal status requires `completed_at`, the application/domain must reject commands missing that timestamp per defined invariants.

## 6. Inbound adapter: authentication, translation, and deduplication

A webhook adapter does more than deserialize payloads. The intake pipeline should clearly separate:

1. Verify the signature against the raw request body according to vendor rules; check timestamp/nonce if supported by the protocol.
2. Identify the partner from the configured endpoint/credential; do not trust a partner field inside the body.
3. Parse schema/version; reject or quarantine unsupported versions.
4. Check the event ID and enforce idempotency.
5. Translate the DTO via the ACL into an internal command.
6. Call the use case's input port.
7. Record the outcome so webhook retries do not trigger duplicate side effects.

### 6.1. Orchestrating adapter example

The snippet below is pseudocode clarifying order; the verifier, decoder, and inbox are adapter components:

```java
final class VendorXWebhookHandler {
    private final WebhookSignatureVerifier signatures;
    private final VendorXDecoder decoder;
    private final VendorXCompletionTranslator translator;
    private final RecordLessonCompletion useCase;
    private final EventInbox inbox;

    WebhookResponse handle(byte[] rawBody, String signature, String eventId) {
        signatures.verify(rawBody, signature);
        VendorXProgressWebhook payload = decoder.decode(rawBody);
        RecordLessonCompletionCommand command = translator.translate(payload);

        inbox.processOnce("vendor-x", eventId, () -> useCase.execute(command));
        return WebhookResponse.accepted();
    }
}
```

The pseudocode assumes `inbox` guarantees a unique key for the partner/event ID pair and coordinates processing state with business execution via a transaction or reconcilable workflow. If checking and recording are two separate unlocked operations, two concurrent webhooks can both pass the check. A common implementation is an inbox table with a unique key, `RECEIVED/PROCESSING/PROCESSED/FAILED` statuses, and a lease/retry mechanism.

Do not return 2xx before the event is durably persisted to the inbox or successfully processed per the chosen contract. Returning a transient error lets the vendor retry; therefore the consumer still needs idempotency. The event ID must come from the partner contract, not be generated from a JSON string whose serialization might vary.

### 6.2. Unknown values and unmatched identities

If a new status appears, do not automatically map it to `COMPLETED`, `IN_PROGRESS`, or a default value. There are three options:

- **Reject/quarantine:** store partner, event ID, and reason; alert so the mapping can be updated.
- **Defer:** hold the event for later processing once the identity mapping or configuration is added.
- **Controlled ignore:** only when the contract states the event is irrelevant to the business; record metrics/audits to detect changes.

Never silently drop events that could represent lost progress. Also do not write untrusted raw payloads into logs; persist raw payloads only under proper security, retention, and access policies.

## 7. Outbound ACL: application calls services in internal language

Suppose a use case needs to issue a digital certificate via a credential provider. The application defines the port in product terminology:

```java
// application/certificates/CredentialPublisher.java
package vn.edu.learning.certificates.application;

public interface CredentialPublisher {
    PublishCredentialResult publish(CredentialPublication publication);
}
```

`CredentialPublication` contains the internal data required for issuance, such as certificate ID, subject, issuer, and validity period. It does not contain vendor SDK request objects.

The adapter converts to the external schema:

```java
// adapters/credentials/vendorz/VendorZCredentialAdapter.java
package vn.edu.learning.adapters.credentials.vendorz;

import vn.edu.learning.certificates.application.*;

final class VendorZCredentialAdapter implements CredentialPublisher {
    private final VendorZClient client;
    private final VendorZRequestMapper mapper;

    VendorZCredentialAdapter(VendorZClient client, VendorZRequestMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public PublishCredentialResult publish(CredentialPublication publication) {
        VendorZCreateRequest request = mapper.toVendorRequest(publication);
        VendorZResponse response = client.createCredential(request);
        return mapper.toApplicationResult(response);
    }
}
```

`VendorZ` types may be used only in the adapter package. The mapper must translate both values and semantics: an `accepted` status may only mean the request was received, not that the certificate has been durably issued. The application result should distinguish `SUBMITTED`, `PUBLISHED`, `REJECTED`, or `UNKNOWN` as needed; do not map every HTTP 2xx to `PUBLISHED`.

### 7.1. Do not let the adapter decide policy

The ACL can convert `valid_until` to `Instant`, map provider statuses, and normalize errors. However, whether a certificate is eligible to be issued, revoked, or renewed must be decided by use case/domain policy. The adapter must not bypass internal validation merely because the vendor API accepts the request.

## 8. Normalizing errors, retries, and unknown states

Vendors can return errors in many forms: HTTP 400 with body error codes, HTTP 429, 5xx, timeouts, signature failures, conflicts, or unparseable responses. Never pass `VendorZException` or `WebClientResponseException` into the application.

The ACL/outbound adapter should classify errors:

| External error | Possible internal meaning | Handling |
| --- | --- | --- |
| 400 due to unsupported data | Request rejected by partner per contract | Do not retry blindly; inspect mapping |
| 401/403 from credential service | Integration credential/configuration error | Alert operations; do not treat as a learner error |
| 404 external identity | External mapping/resource not found | Reconcile or return not-found per use case |
| 409 duplicate/existing | May already have been created | Lookup/reconcile by idempotency key |
| 429 | Rate limited | Bounded backoff, respect `Retry-After` |
| 5xx or timeout | External service temporarily unavailable | Controlled retry if operation is safe |
| Timeout after sending request | Result may have committed | `UNKNOWN` state; query/reconcile before resending |
| Unrecognized response schema | Incompatible contract/version | Quarantine, alert; do not assume success |

**A timeout does not mean the request was not executed.** If the vendor already created the certificate while the response was lost, retrying can create duplicates. Use a stable idempotency key if the API supports it; otherwise, use lookup/reconciliation or an unknown-state workflow.

Retry belongs to integration policy: bounded attempts, exponential backoff with jitter, an overall deadline, circuit breakers when needed, and separating retryable from permanent errors. Never retry infinitely on a request thread or turn vendor errors into learner validation errors.

## 9. Schema evolution and versioning

External systems may add fields, change enums, or release new API versions. The ACL absorbs these differences, but clear rules are needed:

- **New optional field:** can be ignored if it does not affect semantics; log/note when relevant.
- **New required field:** update decoder/mapper and contract tests before enabling the version.
- **New enum value:** do not map to a default; quarantine or handle per an approved policy.
- **Field meaning changed:** treat as a breaking contract change, not just a rename.
- **Field removed:** determine whether internal data is still sufficient to fulfill the use case.
- **Old/new API versions side by side:** separate decoders can both translate into one stable internal contract.

The domain does not need to support every vendor version. Each version's translator/adapter can be isolated while producing the same internal contract. When a version is retired, remove its adapter without having to scrub vendor logic out of the domain.

### 9.1. Preserving data and provenance

Some external information has no counterpart in the domain. Do not stuff every field into entities just "to avoid losing data". Distinguish:

- Data needed for business decisions: translate into meaningful internal models.
- Data needed for audit/reconciliation: store as integration metadata in an appropriate place with retention/access policies.
- Unneeded data: omit intentionally.

If provenance needs to be stored, keep partner, external reference, external event ID, and schema version in an integration record. Never let an external ID replace an internal ID as the primary key.

## 10. Security and operations at the boundary

The ACL receives data not fully controlled by the application. Ensure:

- Verify webhook signatures over raw bodies, with replay protection if the protocol supports it.
- Use partner/endpoint allowlists and least-privilege credential scopes.
- Validate size, encoding, content type, and schema before processing.
- Never trust external IDs to authorize internal access rights.
- Never log tokens, signatures, secrets, or verbatim payloads containing PII.
- Enforce timeouts, rate limits, and concurrency limits on outbound calls.
- Record correlation IDs, partner codes, external event IDs, and error categories safely.
- Monitor unknown statuses, unmapped identities, schema parse failures, retry counts, quarantine backlogs, and commit-unknown occurrences.

If one partner fails, a circuit breaker or bulkhead can stop the incident from spreading to other use cases. These mechanisms belong in integration adapters/orchestration; the domain does not need to know a circuit is open.

## 11. Testing the ACL

Testing does not merely verify that JSON maps to an object. It must prove that **internal meaning is preserved** and vendor changes do not leak into the core.

| Test level | Scope |
| --- | --- |
| Mapper unit | Fields, enums, timezones, units, and nulls/defaults translate accurately |
| Identity mapping | External IDs map accurately; nonexistent IDs do not auto-create internal records |
| Contract test | Realistic versioned schema payloads are accepted or rejected accurately |
| Adapter integration | Auth, HTTP client, timeouts, status codes, and response parsing |
| Idempotency | Duplicate events do not record completion or publish credentials twice |
| Fault test | 429, 5xx, pre-/post-commit timeouts, malformed responses |
| Application test | Use cases receive only internal commands and enforce policies identically across partners |
| Security test | Invalid signatures, replays, and tenant/learner mismatches are rejected |

Example mapping unit test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import vn.edu.learning.completion.application.RecordLessonCompletionCommand;
import vn.edu.learning.completion.domain.CompletionStatus;

@Test
void translatesVendorStateAndOffsetTimestamp() {
    var payload = new VendorXProgressWebhook(
            "module.progress.changed",
            "stu-9081",
            "mod-221",
            "passed",
            "2026-11-20T17:30:00+07:00",
            new BigDecimal("87.5"));

    RecordLessonCompletionCommand command = translator.translate(payload);

    assertEquals(CompletionStatus.PASSED, command.status());
    assertEquals(
            Instant.parse("2026-11-20T10:30:00Z"),
            command.completedAt().orElseThrow());
}
```

This example uses JUnit; place the test in the same package as the adapter to invoke the package-private translator and inject a fake identity lookup returning valid `LearnerId`/`LessonId`. Add tests for unsupported statuses to guarantee the translator rejects/quarantines rather than assigning defaults.

### 11.1. Contract tests protecting multiple providers

If two LMS systems implement the same internal port, the same application contract suite can run against each adapter. Verify invariants such as:

- The same external event ID does not produce side effects twice.
- Timestamps are normalized to identical time semantics.
- Unknown statuses are never treated as completed.
- An external identity cannot resolve to a different learner outside the mapping.
- Transient and permanent errors are classified properly.

Do not assume two vendors have equivalent features. If a vendor lacks a required capability, the adapter must return a clear unsupported status or the application must use a dedicated capability; never fake success.

## 12. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Using vendor DTOs as commands | Core depends on external schemas | Translate to internal models |
| Bringing vendor enums into domain | New external values break policies | Map via allowlist in the ACL |
| Mapping unknown statuses to default | Data loss / wrong business logic | Reject/quarantine/explicit decision |
| Using external ID as internal primary key | Internal identity coupled to partner | Separate identity mapping |
| Merging adapter and domain policy | Vendor dictates product rules | ACL translates; use case/domain decides |
| Catching all exceptions and returning success | Lost events and hidden incidents | Classify errors, retry/reconcile |
| Retrying every failure | Duplicate side effects and retry storms | Idempotency + retry policy |
| Treating HTTP 2xx as business completion | Confuses accepted with committed/published | Map lifecycle explicitly |
| Copying entire payload into domain | Internal model bloats around vendor | Select meaningful data; store metadata separately |
| Creating an ACL for every 1-to-1 DTO | Excessive abstraction | Add translation layers only where differences matter |

## 13. Steps to build an anti-corruption layer

1. Identify the internal bounded context and canonical product terminology.
2. Collect partner schemas, enums, identities, units, lifecycles, and error semantics.
3. Build a bidirectional mapping table; flag one-to-one, one-to-many, lossy, and ambiguous cases.
4. Define input/output ports using internal models without importing SDK/vendor types.
5. Create separate DTOs/decoders per provider/version.
6. Write translators for identities, statuses, time, units, and errors.
7. Decide policies for unknown values, unmapped identities, retries, idempotency, and quarantine.
8. Let the composition root wire adapters to ports; never instantiate vendor clients in domain/use cases.
9. Write mapper, contract, integration, security, and fault tests.
10. Monitor schema drift/unknown values and remove old translators/versions once retired.

## 14. Conclusion

An anti-corruption layer protects the internal model when external systems have differing languages, identities, lifecycles, or semantics. It goes beyond renaming fields: an ACL translates meaning, converts units/timezones, maps identities, normalizes errors, and keeps business decisions in the domain/application.

In Clean Architecture, place the ACL in integration adapters. The application owns ports and neutral models; adapters are permitted to know SDKs, DTOs, and vendor schemas. For inbound events, authenticate and parse before translating into commands; for outbound calls, translate internal requests into external contracts and convert responses/errors into meaningful outcomes. Unknown values, post-commit timeouts, and duplicate events require explicit policies and must never be silently mapped to success.

**Self-assessment question:** If you replaced the LMS or credential provider tomorrow, could changes to field names, statuses, IDs, and errors be absorbed inside adapters/ACLs without forcing the domain to learn the new provider's language? If yes, the integration boundary is protecting your application's model properly.
