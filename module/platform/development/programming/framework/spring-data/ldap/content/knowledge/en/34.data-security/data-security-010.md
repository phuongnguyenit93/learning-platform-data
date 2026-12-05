# Logging Business Changes Without Exposing Private Data

Applications using Spring Data LDAP often must record who modified which entry, what kind of data changed, when it happened, and whether the operation succeeded or failed. These logs help investigate incidents, trace account changes, and satisfy audit requirements. However, LDAP entries can hold names, emails, phone numbers, employee IDs, authentication details, and other sensitive data. Writing raw DNs, search filters, entities, or full before-and-after values into logs creates an uncontrolled secondary store of personal data.

The solution is designing business audit events that contain only the details needed to explain the action. Technical operational logs are managed separately with appropriate detail levels and retention periods. Both log streams must avoid recording secrets and unnecessary personal data.

## Distinguishing Business Audits from Technical Logs

The two log types serve different purposes:

| Log type | Question it answers | Examples of appropriate data |
|---|---|---|
| Business audit | Who performed which business action on which target, when, and with what outcome? | Pseudonymous actor ID, pseudonymous target ID, operation type, changed attribute names, outcome, correlation ID. |
| Technical log | How did the system process the request and why did it fail? | Logical LDAP server name, duration, exception type, sanitized LDAP result code, request ID. |
| Metrics | At what level is the system operating? | Operation counts by type/outcome, latency, timeouts, bind failures, active connections. |

Business audits do not need full entry contents. Technical logs should also avoid recording raw LDAP request payloads just for debugging convenience. When deep investigation is needed, use an event ID or correlation ID to link separate log sources that have distinct access controls.

## Defining Allowed Audit Data

Before implementing auditing, classify LDAP data by intended use and sensitivity. A business-driven allowlist is easier to govern than logging everything and trying to mask fields afterward.

| Data | How to handle in audits |
|---|---|
| Operation type such as create, update, delete, rename DN, group membership change | Log standardized operation codes. |
| Changed attribute names such as `mail`, `telephoneNumber`, `memberOf` | Log attribute names only if the name itself does not reveal sensitive classifications; use an allowed catalog. |
| Actor and affected target | Use non-identifying internal IDs or keyed pseudonymous tokens. |
| Full DN | Do not log directly when RDNs may contain usernames, emails, or personal identifiers. |
| Old and new values | Omit by default. Include only with clear business justification and proper classification, minimization, or masking. |
| Passwords, credentials, access tokens, private keys, bind secrets | Never log under any circumstances. |
| LDAP filters, query strings, full `Attributes`, entities, or object `toString()` | Do not log directly; these can contain personal data and secrets. |
| Exception messages | Never pass verbatim into audits; map to safe error codes only. |

Never assume an attribute is low-sensitivity merely because its name does not look like `password`. For example, `memberOf` values can disclose work relationships; `mail` and `telephoneNumber` are contact details; `userCertificate` can contain identifying information. Logging decisions must rest on purpose and the system's data classification.

## Designing Minimal Audit Events

An event typically needs the following fields:

- `eventId`: unique identifier for deduplication and reconciliation.
- `occurredAt`: timestamp of the action in a timezone-explicit format such as ISO-8601 UTC.
- `actorRef`: pseudonymous reference to the person or service initiating the operation.
- `targetRef`: pseudonymous reference to the affected entry or business object.
- `directory`: logical name of the LDAP source, e.g., `employee-directory`; no need to log URLs or bind DNs.
- `operation`: standardized operation code such as `ENTRY_CREATED`, `ATTRIBUTE_CHANGED`, `ENTRY_DELETED`, or `DN_RENAMED`.
- `changedAttributes`: list of attributes permitted to be logged, without attribute values.
- `outcome`: status such as `ATTEMPTED`, `SUCCEEDED`, `FAILED`, or `UNKNOWN`.
- `correlationId`: correlation identifier containing no username, email, or arbitrary client-supplied data.
- `failureCode`: mapped error code, populated only when the operation fails.

Example event without email values or raw DNs:

```json
{
  "eventId": "0e57e8a5-0e85-4f2a-aad4-85f04d3c9911",
  "occurredAt": "2026-11-26T14:30:00Z",
  "actorRef": "hmac:v2:8b2d...",
  "targetRef": "hmac:v2:0f41...",
  "directory": "employee-directory",
  "operation": "ATTRIBUTE_CHANGED",
  "changedAttributes": ["mail"],
  "outcome": "SUCCEEDED",
  "correlationId": "req-4dca7a2e",
  "failureCode": null
}
```

The event states only that the `mail` attribute changed. An audit reader cannot deduce the old or new email address from this record. If business needs require knowing the exact changed content, separately evaluate access rights, retention, encryption, and legal basis before writing values into a restricted audit store.

## Pseudonymizing Actors and DNs

If logs must link multiple changes by the same actor or entry, using a random internal ID with no personal meaning is a strong choice. When no such ID exists, generate an HMAC token using a dedicated secret key. Never use plain SHA-256 on emails, usernames, or DNs: predictable value spaces can be reversed via dictionary attacks.

HMAC requires a key dedicated to auditing, managed in a secret manager or KMS with a key version identifier to support rotation. Never write keys to logs or commit them in config alongside source code. If tokens are derived from DNs, canonicalize the DN according to the LDAP schema's matching rules before signing; merely lowercasing a string is not safe DN canonicalization across all directories. Whenever possible, use an opaque domain target ID instead of a DN.

Pseudonymous tokens may still count as personal data if the system can link them back to a person. Therefore, restrict read access, enforce retention limits, encrypt in transit and at rest, and audit access to audit logs. Never expose a reverse-lookup endpoint for tokens to ordinary users.

## Recording Audits at Business Boundaries

Place auditing in the service executing the business action. That layer knows the actor, intent, target, and business meaning of the change. Avoid turning on verbose logging solely at the LDAP client or repository layer, which usually sees only technical operations and raw data.

The example below illustrates a service updating an employee's email. Events record only actor/target references and attribute names. `ActorReferenceProvider`, `TargetReferenceEncoder`, and `AuditRecorder` are application components to implement per system policy:

```java
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import javax.naming.Name;

import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

enum AuditOutcome {
    ATTEMPTED, SUCCEEDED, FAILED
}

record DirectoryChangeEvent(
        UUID eventId,
        Instant occurredAt,
        String actorRef,
        String targetRef,
        String directory,
        String operation,
        Set<String> changedAttributes,
        AuditOutcome outcome,
        String correlationId,
        String failureCode) {}

interface AuditRecorder {
    void append(DirectoryChangeEvent event);
}

interface ActorReferenceProvider {
    String currentActorRef();
}

interface TargetReferenceEncoder {
    String encode(Name distinguishedName);
}

interface CorrelationIdProvider {
    String currentCorrelationId();
}

interface SafeFailureCodeMapper {
    String map(DataAccessException exception);
}

@Service
public class EmployeeDirectoryService {

    private final EmployeeRepository repository;
    private final AuditRecorder audit;
    private final ActorReferenceProvider actors;
    private final TargetReferenceEncoder targets;
    private final CorrelationIdProvider correlations;
    private final SafeFailureCodeMapper failureCodes;

    public EmployeeDirectoryService(
            EmployeeRepository repository,
            AuditRecorder audit,
            ActorReferenceProvider actors,
            TargetReferenceEncoder targets,
            CorrelationIdProvider correlations,
            SafeFailureCodeMapper failureCodes) {
        this.repository = repository;
        this.audit = audit;
        this.actors = actors;
        this.targets = targets;
        this.correlations = correlations;
        this.failureCodes = failureCodes;
    }

    public void changeEmail(Name employeeDn, String newEmail) {
        Employee employee = repository.findById(employeeDn)
                .orElseThrow(() -> new IllegalArgumentException("Employee not found"));
        employee.setEmail(newEmail);

        UUID eventId = UUID.randomUUID();
        String actorRef = actors.currentActorRef();
        String targetRef = targets.encode(employeeDn);
        String correlationId = correlations.currentCorrelationId();

        audit.append(event(eventId, actorRef, targetRef, correlationId,
                AuditOutcome.ATTEMPTED, null));

        try {
            repository.save(employee);
        } catch (DataAccessException operationFailure) {
            try {
                audit.append(event(eventId, actorRef, targetRef, correlationId,
                        AuditOutcome.FAILED, failureCodes.map(operationFailure)));
            } catch (RuntimeException auditFailure) {
                operationFailure.addSuppressed(auditFailure);
            }
            throw operationFailure;
        }

        // If recording SUCCEEDED fails, the LDAP operation may already have succeeded.
        // Raise a separate audit error and enqueue eventId for reconciliation.
        try {
            audit.append(event(eventId, actorRef, targetRef, correlationId,
                    AuditOutcome.SUCCEEDED, null));
        } catch (RuntimeException auditFailure) {
            throw new AuditOutcomePendingException(eventId, auditFailure);
        }
    }

    private DirectoryChangeEvent event(
            UUID eventId,
            String actorRef,
            String targetRef,
            String correlationId,
            AuditOutcome outcome,
            String failureCode) {
        return new DirectoryChangeEvent(
                eventId,
                Instant.now(),
                actorRef,
                targetRef,
                "employee-directory",
                "ATTRIBUTE_CHANGED",
                Set.of("mail"),
                outcome,
                correlationId,
                failureCode);
    }
}

final class AuditOutcomePendingException extends RuntimeException {
    AuditOutcomePendingException(UUID eventId, Throwable cause) {
        super("LDAP change completed but audit outcome is pending; eventId=" + eventId, cause);
    }
}
```

This is a structural example; `Employee`, `EmployeeRepository`, and the providers are application components. `TargetReferenceEncoder` must produce a safe token without returning the raw DN. `SafeFailureCodeMapper` maps exceptions only to an approved error-code catalog, never returning `exception.getMessage()`.

The example uses Java 16+ `record` types; projects on earlier Java versions can replace event records with immutable POJOs. Replace the imports and `Employee` type with your application's actual model.

The example records `ATTEMPTED` before the change and `SUCCEEDED` after the repository finishes. If the LDAP operation fails, the service records `FAILED`. If writing `SUCCEEDED` to the audit store fails after LDAP already changed, the true state is pending reconciliation; never misreport it as an LDAP failure. The system should alert and use `eventId` to locate events missing a final outcome.

## Do Not Log Raw Data via Logging Frameworks

The following log statements easily expose data and must be avoided:

```java
// Unsafe: DN may contain uid or email.
log.info("Updating LDAP entry {}", employeeDn);

// Unsafe: entity may print all attributes.
log.debug("Employee before update: {}", employee);

// Unsafe: filter may contain user-supplied search values.
log.debug("LDAP filter: {}", filter.encode());

// Unsafe: exception message may contain DN, URL, or filter.
log.error("LDAP update failed: {}", exception.getMessage());
```

Replace them with structured logging containing only approved fields:

```java
log.info("LDAP operation completed: directory={}, operation={}, "
        + "outcome={}, durationMs={}, correlationId={}",
        "employee-directory",
        "ATTRIBUTE_CHANGED",
        "SUCCEEDED",
        duration.toMillis(),
        correlationId);
```

When technical errors must be recorded, log the exception class or mapped LDAP result code. Do not automatically write stack traces to broadly readable channels if exception messages can contain sensitive data. Detailed error-investigation channels must have restricted access and dedicated data-filtering policies.

For data placed in MDC, include only generated or format-validated correlation IDs with length caps and newline characters stripped. Never put emails, usernames, DNs, or arbitrary request data into MDC, as they appear on every log line emitted during that request.

Controls must span the entire logging pipeline: application loggers, APM agents, distributed tracing, reverse proxies, message brokers, dead-letter queues, SIEMs, and backups. Redacting in a single appender does not protect data if traces or other agents still capture raw requests/exceptions. Disable or reconfigure capture of sensitive bodies, queries, and headers across all those components.

## Ensuring Reliable Audits

A properly formatted event is still worthless if it can be lost, altered, or deleted undetected. Apply these measures:

- Write events to an audit store with append-only permissions or storage-level edit/delete controls.
- Restrict audit read access by role; directory administrators do not automatically need permission to read every audit event.
- Encrypt in transit and at rest, managing keys separately from audit data.
- Include `eventId`, `correlationId`, timestamp, and outcome to support deduplication, search, and reconciliation.
- Synchronize server clocks and store timestamps in timezone-explicit formats.
- Define retention and deletion workflows per policy; never retain logs indefinitely merely because they are handy for investigations.
- Monitor failed audit writes, pending/unfinished events, and delivery latency to the audit store.
- Test access controls and audit store recovery during operational drills.

Do not rely solely on plain application log files writable by general processes. For strict audit requirements, consider a dedicated audit store, write-once permissions, tamper-evident storage, or tamper-detection mechanisms like properly key-managed signatures/hash chains. Hash chains do not replace access control and backups.

## Consistency Boundary Between LDAP and the Audit Store

The LDAP directory and audit database are usually two independent systems. A successful `repository.save()` does not guarantee the subsequent audit write will succeed. Conversely, an `ATTEMPTED` event may exist even if the LDAP operation never ran. Never assume ordinary `@Transactional` creates an atomic transaction across LDAP and an audit database.

For high-reliability systems, use a two-phase pattern:

1. Persist a durable `ATTEMPTED` event with a unique `eventId` before calling LDAP. If the intent cannot be recorded, abort the change.
2. Execute the LDAP modification and retain outcome details in safe code form.
3. Write the final `SUCCEEDED` or `FAILED` event with the same `eventId`.
4. If writing the final outcome fails, flag the event for reconciliation and alert. A reconciliation worker checks LDAP state via controlled queries, then appends the final outcome or escalates for manual handling.

If audit events are saved in a database transaction alongside an outbox, the outbox reliably delivers events to the logging pipeline. However, because LDAP sits outside the database transaction, an outbox does not make LDAP updates and audits atomic together. Design pending states, idempotent retries, and reconciliation for crashes between steps.

If you write audits only after LDAP changes to lower latency, you must accept a window where the change succeeded without an audit record. Put mechanisms in place to detect that gap and never silently ignore audit failures. If recording intent first, events lacking a final outcome must be treated as unknown state, not success.

## Testing Data Protection in Logs

Audit tests must verify both what is logged and what is omitted. Use easily recognizable sentinel data such as dummy email `private-sentinel@example.test` or string `SECRET-SENTINEL` in fixtures. After performing a change, inspect audit events and technical logs to confirm the sentinels never appear.

Test cases should include:

1. Changing a log-permitted attribute: audit contains `actorRef`, `targetRef`, `operation`, attribute name, `eventId`, and `outcome`.
2. Changing a sensitive attribute: audit records only the operation code or approved category, never values.
3. Failed operation: records mapped `failureCode`; omits raw filters, DNs, and exception messages.
4. Audit store unavailable before `ATTEMPTED`: LDAP operation is blocked under fail-closed policy.
5. Audit store fails when writing final outcome: system flags pending reconciliation instead of falsely claiming LDAP did not change.
6. Log injection: correlation IDs containing newlines or excessive length are rejected or sanitized.
7. Authorization: unauthorized users cannot read events holding pseudonymous references or restricted audit data.
8. Retention: expired events are handled per policy and disappear from routine queries.

A simple test can verify the serialized event contains no sentinels:

```java
// Test sketch: objectMapper and auditFixtureForChange use the same encoder
// as production; AssertJ provides assertThat.
@Test
void auditEventDoesNotContainRawEmailOrDn() throws Exception {
    String rawEmail = "private-sentinel@example.test";
    String rawDn = "uid=private-sentinel,ou=employees,dc=example,dc=test";

    DirectoryChangeEvent event = auditFixtureForChange(rawDn, rawEmail);
    String serialized = objectMapper.writeValueAsString(event);

    assertThat(serialized).doesNotContain(rawEmail);
    assertThat(serialized).doesNotContain(rawDn);
    assertThat(serialized).contains("ATTRIBUTE_CHANGED");
}
```

In this test example, `auditFixtureForChange` must invoke the same mapper and encoder used in production. Tests should not fabricate pseudonymous events via manual string replacement, as that fails to verify the real implementation.

## Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging full entities or `Attributes` | Logs hold many personal fields and possibly credentials | Build an audit DTO with a field allowlist. |
| Logging raw DNs | Exposes usernames, emails, or org structure | Use opaque IDs or keyed HMAC. |
| Hashing emails with plain SHA-256 | Values can be reversed via dictionary attacks | Use HMAC with a dedicated secret key or random IDs. |
| Logging exception messages and raw filters | Can leak DNs, search values, and server details | Map errors to safe codes; log logical server and correlation ID. |
| Writing only `SUCCEEDED` afterward and ignoring audit errors | LDAP changes go unaudited | Track unfinished events, alert, and reconcile. |
| Using `@Transactional` assuming LDAP and audit commit together | Creates an illusion of consistency | Design attempt/outcome events, retries, and reconciliation. |
| Retaining audits indefinitely or granting wide read access | Increases leak and data-abuse risk | Enforce retention, access control, encryption, and access auditing. |

## Pre-Release Checklist

- [ ] Purpose and fields of every audit event are defined.
- [ ] Actors and targets use opaque IDs or safe pseudonymous tokens.
- [ ] Passwords, tokens, raw DNs, raw filters, entities, and full attributes are never logged.
- [ ] Old/new values are omitted by default and added only with explicit approval.
- [ ] Technical logs and business audits have separate schemas, access rights, and retention.
- [ ] Events include ID, timestamp, correlation ID, and outcome for reconciliation.
- [ ] LDAP errors map to failure codes without leaking exception messages.
- [ ] Audit store enforces tamper controls, encryption, access restrictions, and monitoring.
- [ ] Procedures exist for events missing outcomes or audit-store outages.
- [ ] Tests confirm PII and secret sentinels never appear in audits or logs.

A good change log enables authorized reviewers to understand what happened without turning logs into a replica of the LDAP directory. Record just enough to answer who, what, on which target, when, and with what outcome; strip or separately protect all other personal values by explicit policy decision.
