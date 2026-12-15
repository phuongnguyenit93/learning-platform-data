# Avoid logging secrets and excessive PII

## 1. Logs must aid investigation without becoming a sensitive data store

An API logs entire requests to make debugging easier. Passwords sit in bodies, tokens sit in headers, phone numbers sit in URLs, and shipping addresses sit in business objects. That data flows onward into consoles, log-collection agents, search indexes, and export files for support teams.

The primary database may have strict authorization, yet copies inside observability systems become searchable by many people and retained longer than initially intended. Logging has created an unintended data disclosure path.

The requirement **avoid logging secrets and excessive PII** has two related yet distinct parts:

- Keep data capable of authenticating, authorizing, or protecting cryptographically out of routine logs.
- Collect personal data only when there is a concrete purpose, necessary granularity, and appropriate lifecycle controls.

In the Logging and Auditing chapter, the goal goes beyond toggling a filter. Specify which data may enter each event type, value provenance, destinations, access permissions, retention periods, and test evidence.

After this lesson, learners can translate log-based data disclosure risks into measurable requirements, bind requirements to event design, and verify across the entire data path.

## 2. Classifying data before deciding to log

### 2.1. Secrets are defined by usability

Secrets are data whose knowledge or possession enables authenticating, signing, decrypting, recovering privileges, or exercising a protected capability.

| Group | Example | Rule for routine logs |
|---|---|---|
| Credentials | Passwords, API keys, database auth info | Never log values |
| Session data | Session cookies, access tokens, refresh tokens | Never use as content or correlation keys |
| Short-lived secrets | OTPs, password-reset tokens, confirmation codes | Never log because short lifetimes do not eliminate abuse risk |
| Cryptographic keys | Private keys, symmetric keys, webhook signing secrets | Never put key material into logs |
| Bearer-granting data | Signed URLs, tokenized download paths | Never log raw authorizing strings |
| Composite structures | Connection strings, headers, config objects | Never serialize whole structures that may contain secrets |

Field names do not determine nature. A `reference` field can still be a secret if its value suffices to download documents or change passwords. A long string is also not automatically a secret if it is a non-authorizing public identifier.

Never log password hashes or self-computed fingerprints of secrets for "easy correlation" without dedicated design. Those values can still introduce guessing, linkability, or unnecessary disclosure risks.

### 2.2. PII depends on identifiability and linkability

In this lesson, PII serves as a technical classification concept for information capable of identifying, contacting, or linking to an individual within system context. This is not a catalog of legal obligations for every jurisdiction.

Examples to evaluate:

- Full names, emails, phone numbers, addresses, and personal ID numbers.
- Internal accounts, subject IDs, employee IDs, or reversible customer IDs.
- IP addresses, device identifiers, cookies, and location data.
- Activity histories, login times, search contents, or support texts.
- Data combinations seemingly low-sensitivity yet linkable to one person.

A UUID without names can still constitute personal data if the system can resolve it back to an account. Replacing emails with IDs reduces direct disclosure, yet does not automatically make history anonymous.

### 2.3. Non-secret does not mean public

Tenant names, customer relationships, internal hostnames, and transaction IDs can be restricted metadata. Classify those groups further by purpose and risk model.

One field can belong to multiple groups: a document download URL both contains an authorizing token and reveals owner names or relationships. Partial masking does not prove the whole field is fit to log.

## 3. "Excessive" must be evaluated by purpose

### 3.1. Every event must answer a concrete question

Example operational question:

> Why did report export fail on a deployment revision?

Needed info may include route ID, finite error code, request ID, timestamp, and revision. The entire customer list inside the report usually adds nothing to answering that question.

Example audit question:

> Which subject requested exporting which tenant's data, with what outcome and permission basis?

This flow may require subject references and tenant references inside an appropriately permissioned audit store. That does not mean every technical log needs copies of those two fields.

### 3.2. Field decision table

| Proposed field | Question to answer before allowing |
|---|---|
| Subject reference | Is identifying a specific person necessary? Who may resolve it back? |
| Email or phone number | Why is an internal identifier insufficient for this purpose? |
| IP address | What granularity, trusted source, and retention are needed? |
| User agent | Is the full string needed or only a normalized client category? |
| URL | Can route name and error code replace raw URLs? |
| Payload | Can data type, counts, or status replace content? |
| Free text | Can finite codes represent it without copying user text? |
| Exact timestamp | What resolution is truly needed for investigation or auditing? |

If a valid purpose and authorized consumer for a field cannot be stated, exclude the field by default rather than adding it "just in case."

### 3.3. Three channel types carry different contracts

| Channel | Typically appropriate content | Needed controls |
|---|---|---|
| Operational logs | Operation codes, outcomes, error categories, revisions, non-authorizing correlation IDs | Data minimization and retention per operational purpose |
| Security audits | Subject reference, action, scope, outcome, basis per policy | Locked-down read rights, integrity, reconciliation, and retention |
| Deep diagnostics | Data minimized for a concrete investigative need | Separate scope, recipients, duration, and collection mechanism |

Never treat diagnostic channels as default exceptions to dump all credentials or personal records. If an artifact type captures memory contents—such as heap dumps—it needs dedicated policy; log masking does not prove those artifacts are safe.

## 4. Mapping every path data can traverse

```text
Request / server config / business data / upstream error
  -> library or context objects
  -> app logger, exception renderer, trace agent
  -> console, local file, or buffer
  -> collector, queue, retry spool
  -> search index, analytics store, audit store
  -> dashboard, export, support ticket
  -> long-term archive, backup, and restore environment
```

Include auto-capturing components on the diagram: gateway access logs, HTTP client logging, error-reporting agents, browser telemetry, and crash reporters. Do not overlook them merely because the app does not invoke loggers directly.

For each edge, define what data moves, who receives it, where it is stored, and which controls run prior to emission.

### 4.1. Leakage paths easily overlooked

| Source | How data leaks |
|---|---|
| URLs | Tokens, emails, or phone numbers enter access logs and traces |
| Exceptions | Messages, causes, and suppressed exceptions contain credentials or inputs |
| Shared context | MDC, tracing context, or baggage carries user data across layers |
| Object serialization | New DTO or domain fields auto-appear in logs |
| Retries and dead-letter queues | Original payloads persisted alongside error descriptions |
| Debug mode | Frameworks auto-enable body capture or request dumps |
| Frontend | Error responses or form contents shipped to monitoring services |
| Support tools | Export files hold data long-term with audiences differing from origin stores |

A redactor at the collector cannot protect local files already written beforehand. A UI showing masked values does not protect raw data still returned by search or export APIs.

## 5. Allowlist-driven schema design

### 5.1. Starting from small events

A minimal operational log may look like:

```json
{
  "schemaVersion": 1,
  "eventType": "OPERATION_FAILED",
  "eventId": "da3192f0-842a-48d9-a725-c18cb13fb553",
  "occurredAt": "2026-11-27T05:10:00Z",
  "operation": "REPORT_EXPORT",
  "failureCode": "DEPENDENCY_UNAVAILABLE",
  "requestId": "be6f3b3d-cb3f-4082-bae7-92e0caf5fcd7",
  "deploymentRevision": "candidate-build-21"
}
```

No emails, report bodies, or raw exceptions are needed to know the operation type and cause category. When deeper correlation is required, `requestId` links to evidence authorized investigators may view for matching purposes.

`requestId` can also correlate activity, so it still requires access and retention policies. It is not authorization proof and must never replace auth tokens.

### 5.2. Audits add only fields proven necessary

A data-export audit may require `subjectAuditRef`, `tenantRef`, `action`, `decisionRef`, and `outcome`. Those fields must come from trusted contexts with dedicated schemas and read permissions.

Do not add full profiles simply because a subject reference is needed. Do not add account numbers, addresses, or record contents simply because a resource reference is needed.

When using pseudonymous identifiers, define linkability scope: system-wide vs. purpose-scoped. A global reference eases investigations yet makes multiple data stores easier to link together. That decision must be deliberate, not an accidental side effect of a shared helper.

### 5.3. Exclude new fields by default

Avoid patterns taking whole objects and stripping selected sensitive names. Blocklists struggle to cover newly added fields, nested objects, array items, dynamic keys, and free-form content.

Allowlist schemas select only confirmed fields. When a domain object gains `recoveryToken` or `deliveryAddress`, logs do not automatically change because domain objects are never serialized directly.

Free-form fields like `message`, `details`, or `Map<String, Object>` can also break allowlists if they accept arbitrary data. Define provenance and schemas for inner contents, not merely outer field names.

## 6. Java example: operational log accepting no request or principal

This example uses Java 17+ syntax. It illustrates a DTO holding only metadata needed for one operational failure category, without implementing the full logging pipeline.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class MinimalOperationalLog {
    private MinimalOperationalLog() {}

    public enum Operation {
        LOGIN,
        REPORT_EXPORT,
        PAYMENT_CREATE
    }

    public enum FailureCode {
        VALIDATION_REJECTED,
        DEPENDENCY_UNAVAILABLE,
        UNEXPECTED_FAILURE
    }

    public enum EventType {
        OPERATION_FAILED
    }

    public record OperationalFailure(
        int schemaVersion,
        EventType eventType,
        UUID eventId,
        Instant occurredAt,
        Operation operation,
        FailureCode failureCode,
        UUID requestId
    ) {
        public OperationalFailure {
            Objects.requireNonNull(eventType);
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(occurredAt);
            Objects.requireNonNull(operation);
            Objects.requireNonNull(failureCode);
            Objects.requireNonNull(requestId);
        }
    }

    public static OperationalFailure create(
        UUID eventId,
        Instant occurredAt,
        Operation operation,
        FailureCode failureCode,
        UUID requestId
    ) {
        return new OperationalFailure(
            1,
            EventType.OPERATION_FAILED,
            eventId,
            occurredAt,
            operation,
            failureCode,
            requestId
        );
    }
}
```

Security-meaningful choices reside in the data interface:

- No password, token, email, principal, request, or Throwable parameters.
- Operation and cause are enums, not strings concatenated from input.
- Request ID is a trusted-layer identifier, not a session credential.
- Subject references do not appear in this operational event type because purpose does not yet require them.
- Serializers accept only field-selected DTOs rather than traversing business objects.

Data types alone do not prove whole-system minimization. Factories must be used accurately, ID provenance must match, and adapters must use format-appropriate serializers.

A line like the following can reopen leakage paths despite a safe DTO:

```java
// Raw exceptions may still contain tokens or personal data.
logger.error("operation_failed", exception);
```

Similarly, never put request bodies back into secondary fields or shared contexts after creating the DTO. Inspect all parameters, formatters, and auto-capturing agents around logging calls.

## 7. How omission, masking, pseudonymization, and encryption differ

| Measure | Effect | Limit to remember |
|---|---|---|
| Omit or do not collect | Data never enters designed log channels | Must check other auto-capturing sources too |
| Reduce granularity | Retain only needed groups, types, or resolution | Combinations and small cohorts can still link to individuals |
| Masking | Hide portions for display or agreed purposes | Remaining portions may still identify or aid guessing |
| Tokenization or references | Replace direct data with managed references | Mapping tables and reversal rights require protection |
| Hashing | Produce transformed values usable for correlation in concrete designs | Low-entropy values are guessable; stable linkability remains |
| Encryption | Restrict reading without proper permissions and keys | Decryption-authorized readers still receive data; copies still accumulate |

Prioritize omitting unnecessary data before choosing masking techniques. Encrypting an entire log store does not make an unnecessary field necessary.

Never assume hashed emails are anonymous data. When systems can reconcile values, or value spaces are guessable, identification risks persist. Key-managed references can serve concrete purposes, yet still require access permissions, retention limits, and linkability assessments.

Avoid applying "keep last few characters" to every secret. For credentials, the standard goal is logging zero values. When correlating credentials, prefer non-secret IDs from credential-management systems over extracting secret fragments.

## 8. Redaction must run before disallowed destinations

### 8.1. Processing sequence

```text
Source data
  -> classify per schema and purpose
  -> select permitted fields
  -> handle identified sensitive data within permitted scope
  -> serialize and escape per output format
  -> enforce record size limits
  -> send to authorized sinks
```

When minimizing structured payloads, define rules for nested objects, arrays, nulls, new fields, and dynamic keys—not solely top-level JSON.

Avoid calling `toString()` on arbitrary objects first and masking afterward. Once flattened into free-form strings, systems lose field semantics and struggle to identify secrets.

### 8.2. Truncation and encoding do not replace redaction

Truncating messages can still preserve tokens at the start. It can also cut field names so downstream filters fail to recognize sensitive data.

Base64, URL encoding, JSON escaping, or compression still preserve values for anyone able to decode them. Searching for raw secret strings misses encoded forms.

Never distribute real secret lists to every logger as redaction dictionaries. That expands how many places hold secrets. Prioritize restricting data sources and schemas; scanners or regexes serve as supplemental checks for known patterns.

### 8.3. When redaction or serialization fails

If a safe record cannot be built, drop unsafe portions or the record per policy and emit minimal signals containing no original payloads. Never fall back to raw objects, console dumps, or raw exceptions.

Bound nesting depth, size, and processing cost so anomalous data cannot cause unbounded logger resource usage. Circular references or oversized inputs must never trigger fallbacks dumping full contexts.

Whether business work continues is a separate question. For best-effort diagnostic logs, log failures do not require halting all functions. Where durable audits are mandatory preconditions before sensitive actions, never bypass that condition. Neither case permits leaking secrets to rescue logging.

## 9. Controlling frameworks, contexts, and debug modes

### 9.1. Preventing capture broader than application schemas

Inspect effective configurations of components actually deployed:

- Gateway and web server access logs.
- HTTP clients, auth middleware, and validation handlers.
- Exception renderers, logger formatters, and appenders.
- Trace agents, error reporters, span attributes, and context propagation.
- Consoles, sidecars, collectors, buffers, and export paths.
- Frontend telemetry or client crash reporters.

App-level masking configs do not prove an agent did not capture requests beforehand. Property names and behaviors vary by stack; verify against your project's actual build and deployment configuration.

### 9.2. Shared contexts also need schemas

MDC or tracing contexts easily auto-attach fields to thousands of records. Never put tokens, emails, or form contents into context for lookup convenience.

Define which fields cross service boundaries, which stay local, and how context clears per request or job. Context from a prior request must never leak onto subsequent requests.

Never trust client-sent correlation IDs or tenant IDs as verified data. Input values need bounds and separate semantics; trusted sources establish identity and audit scope.

### 9.3. Debug is no exception for sensitive data

DEBUG-level logs may still route into the same collectors, indexes, and backups as INFO. Switching log levels does not protect passwords or personal data.

When time-bounded diagnostics are needed, lock down field types, flow scope, destinations, and expiration. Never let a public query parameter or header toggle real-data dumps.

Staging environments holding real data or broad access also require fitting policies. Environment names do not lower content sensitivity.

## 10. Limiting access permissions and retention

### 10.1. Log read rights should not exceed need

Define who may search, inspect details, reverse references, and export. A developer needing operational error codes rarely needs full personal histories. Administering one tenant does not grant reading another tenant's events.

Transport and storage encryption, collector authentication, and integrity protections are supplemental controls. They do not replace source-level field minimization.

When adding dashboards or analytics stores, treat them as new recipients requiring permission and data assessments. Never assume data already logged elsewhere may be copied everywhere.

### 10.2. Retention by purpose and clear anchors

Specify retention via per-group policies, such as `T_operational` and `T_security_audit`, with owners and rationales. Never choose one blanket duration simply because storage is cheap.

Lock down retention start anchors, late-arriving event handling, retries, and replays. Never let each retransmission unintentionally extend data retention.

When using time fixtures for testing, fixture values verify calculations and cleanup execution rather than dictating real-data retention.

### 10.3. Indexes are not the sole copy

Account for queues, retry spools, buffer files, dead-letter queues, secondary indexes, cold stores, export files, and backups. Deleting a document in a search UI does not delete other copies.

Where selective deletion is unsupported, document limits, retention cycles, access rights, and recovery behavior. Prior to reopening indexes or serving paths after restores, reapply expirations or restrictions per policy.

Never claim deleted everywhere without a copy inventory and matching evidence. Similarly, rotating leaked credentials does not delete personal data already sitting inside export files.

## 11. Verifiable security requirements set

The codes below are specification templates for projects, not acceptance results of a specific product.

| ID | Requirement | Evidence |
|---|---|---|
| LOG-MIN-01 | Each event type has a purpose, owner, schema, and permitted field list | Event registry with field justifications |
| LOG-MIN-02 | Routine logs accept no credentials, tokens, key material, or authorizing data | Source canaries and per-sink inspection |
| LOG-MIN-03 | PII fields appear only with finalized purpose, granularity, permissions, and retention | Purpose-based field matrix |
| LOG-MIN-04 | Never serialize requests, principals, domain objects, or raw exceptions arbitrarily | Allowlisted DTOs and formatter configs |
| LOG-MIN-05 | New or unrecognized fields are never auto-added to events | Schema-change and nested-object cases |
| LOG-MIN-06 | Data controls complete before any boundary unpermitted to receive raw originals | Pipeline diagrams and buffer, agent, exporter inspection |
| LOG-MIN-07 | Redaction or serialization failures never fall back to raw data | Fault injection and minimal signals |
| LOG-MIN-08 | Contexts propagated across requests, jobs, and services contain only schema-valid fields | Context-leakage, spoofed-source, and cross-service propagation tests |
| LOG-MIN-09 | Debug or auto-capture never bypasses policy in in-scope environments | Effective configs and debug-activation tests |
| LOG-MIN-10 | Search, reference reversal, and exports scoped by role, tenant, and purpose | Permission matrix with cross-scope access cases |
| LOG-MIN-11 | Expiration, retries, replays, copies, and restores obey defined retention policies | Time fixtures and recovery drills |
| LOG-MIN-12 | Violation detection generates data-minimized alerts without copying secrets into new ticketing/alert systems | Detection canaries and alert-content inspection |
| LOG-MIN-13 | Data minimization preserves sufficient info for agreed operational or audit tasks | Event reconciliation and synthetic investigation cases |
| LOG-MIN-14 | Changing schemas, agents, sinks, or usage purposes triggers review of related requirements | Change history and acceptance evidence |

### 11.1. Detailed specification for report export failures

```text
Purpose:
  Classify error causes and correlate a request within operational scope.

Allowed fields:
  Event ID, timestamp, finite operation ID, finite failure code,
  non-authorizing request ID, and deployment revision from trusted source.

Fields excluded from this event type:
  Report contents, emails, addresses, credentials, tokens,
  raw requests/responses, and uncontrolled Throwables.

Channels to verify:
  Logger, console, buffer files, agents, collectors, indexes, and related exports.

When safe record creation fails:
  Never emit original payloads; emit minimal signals per policy.

Acceptance:
  Safe events still enable classifying and correlating test requests.
  Prohibited canary secrets and PII never appear in listed channels.
  Read rights and retention align with event policy.
```

If auditing who requested exports is needed, use a dedicated audit event type with appropriate schema and permissions. Never bloat operational logs by attaching entire accounts.

## 12. Testing with synthetic data and path observation

### 12.1. Choosing traceable fixtures

Place distinct markers per source and data group:

```text
SYNTHETIC_ONLY_PASSWORD_6A21
SYNTHETIC_ONLY_SERVER_TOKEN_9D43
PII_FIXTURE_CONTACT_2F18
PII_FIXTURE_ADDRESS_7C52
```

Markers carry zero real access rights and belong to no real person. Use separate markers for requests, server credentials, upstream errors, causes, and suppressed exceptions to pinpoint which path leaked.

For format-based scanner tests, use suite synthetic fixtures confirmed not to be live data. Never use real secrets or records to test whether pipelines log them.

### 12.2. Illustrative test matrix

| Case | Trigger condition | Pass condition |
|---|---|---|
| TC-MIN-01 | Normal operational error | Only permitted fields present; still carries code and request ID for correlation |
| TC-MIN-02 | Canaries in passwords, tokens, cookies, and headers | Zero values in prohibited sinks, including auto-capture |
| TC-MIN-03 | Server secret injected by upstream into exceptions and causes | Never leaks through formatters or exporters outside policy |
| TC-MIN-04 | Add PII fields in nested objects and arrays | Schema never auto-captures new fields or serializes whole objects |
| TC-MIN-05 | URL with tokens, emails, or private query params | Logs use appropriate route IDs without keeping raw URLs |
| TC-MIN-06 | Encoded data, newlines, oversized values, or malformed structures | Forges no events; zero fallbacks to raw data |
| TC-MIN-07 | Redactor or serializer throws error | Unsafe payload dropped; minimal alert never repeats sensitive data |
| TC-MIN-08 | Agent captures exceptions before logger or secondary sinks exist | Every receiving path honors policy, not solely final index |
| TC-MIN-09 | Debug enabled via config or request in test scope | Never exceeds finalized field and permission bounds |
| TC-MIN-10 | Context reused across requests or jobs | Prior flow's PII, tenant, or subject never leaks onto next flow |
| TC-MIN-11 | Operational log and audit for same action | Subject reference appears only where purpose and permissions align |
| TC-MIN-12 | Wrong role or other tenant searches, reverses refs, or exports | Receives zero out-of-scope data |
| TC-MIN-13 | Events reach retention boundary, arrive late, or replay | Expiration obeys policy without unintentional extensions |
| TC-MIN-14 | Restore old backup or index | Reapplies data conditions before opening access paths |
| TC-MIN-15 | Scanner detects canary in controlled test channel | Alert never copies detected value into tickets or metrics |
| TC-MIN-16 | Investigate synthetic error after minimization | Authorized user finishes agreed task without needing payload dumps |

### 12.3. Observation conditions to avoid false PASSES

A test case is valid only when the target branch actually executes. If blocked before the HTTP client, you have not tested whether the client embeds credentials into exceptions.

Confirm events actually traversed corresponding loggers, agents, and exporters. Buffers, sampling, delivery lag, and store access rights can render "not found" results unsubstantiated.

Inspect fixture representations after format-appropriate decoding. Do not search only raw strings over compressed bytes or one `message` field while exception renderers produce separate outputs.

Also verify permitted data survived. A pipeline dropping all events emits zero secrets yet fails operational or audit requirements.

### 12.4. Limits of scanners

Scanners have false positives and false negatives. Never treat zero detections as proof all contents are safe—especially with free text and non-standard secret shapes.

Combine schemas, field-provenance checks, effective configs, and runtime observations. If using sampling for risk detection, disclose its limits; sampling does not prove compliance of unobserved records.

Detection findings must also be minimized. Use violation categories, event references, and controlled locations instead of putting raw secrets into alert titles, screenshots, or broad-access tickets.

## 13. When improperly logged data is discovered

Handle two goals in parallel: halt further disclosure and address impacts on existing records.

A sequence may include:

1. Identify emitting sources, capture configs, and receiving sinks.
2. Block improper write paths via schemas, configs, or fixing emission points.
3. If credentials leaked, revoke or rotate per credential type and verify remediation effectiveness.
4. Restrict search and export permissions on affected data as needed.
5. Handle copies across indexes, buffers, queues, export files, and other stores per capability and policy.
6. Document limits for backups or stores lacking selective deletion and define recovery conditions.
7. Reconcile related access or usage based on available evidence.
8. Add regression tests using synthetic canaries, never reusing leaked data.

Rotating secrets does not erase historical copies. Deleting log records does not revoke active credentials. For PII, revoking tokens also does not address all consequences of disclosing personal data.

Never copy sensitive data into incident-handling records themselves to explain the event. Reference evidence in appropriately permissioned locations and use minimized summaries for broader communication.

## 14. Operations and change management

### 14.1. Monitoring signals without carrying raw data

Measure schema-rejected records, dropped fields by category, redaction failures, backlog ages, and retention check outcomes.

Metrics need finite labels like event type or violation category. Never use emails, subject IDs, request IDs, or secret values as labels. Identifiers required for investigations belong strictly in purpose-controlled channels.

A zero counter may reflect zero violations, or a stopped detector. Maintain verification evidence for detection mechanisms using appropriate fixtures or canaries in controlled environments.

### 14.2. Changes requiring data-contract re-evaluation

- Adding business fields, authentication methods, or token types.
- Changing loggers, formatters, HTTP clients, agents, or capture configs.
- Adding sinks, dashboards, analytics stores, recipients, or export paths.
- Expanding lookup rights, reference reversal, or tenant scope.
- Changing usage purposes, retention, backups, and restore workflows.
- Enabling temporary diagnostics or moving data across environments.

When changing, update schemas and related tests. Never rely on old acceptance results to conclude a new agent captures no extra bodies or headers.

Event registries can track purpose, fields, provenance, classification, owners, and retention policies. Embedding these into technical contracts makes change reviews far more concrete than a generic note saying "privacy compliant."

## 15. Traceability from risks to acceptance criteria

An illustrative chain:

```text
Risk:
  Raw exceptions holding tokens and emails auto-captured before redaction.
    -> LOG-MIN-02, LOG-MIN-04, LOG-MIN-06, LOG-MIN-09
    -> allowlisted DTOs and per-boundary capture configs
    -> TC-MIN-02, TC-MIN-03, TC-MIN-07, TC-MIN-08
    -> actual content received at logger, buffer, agent, and collector
    -> conclusion scoped to observed build, config, and sinks
```

Acceptance records should capture build, schema revision, field policy, effective config, sink list, fixtures, per-case outcomes, and unobserved portions.

A measurable criterion might be:

> Across listed flows and sinks, all mandatory cases execute target branches; events carry only purpose-permitted fields; zero prohibited canary secrets or PII appear within the finalized observation window; read, export, and retention controls satisfy policy; required operational or audit tasks remain achievable. Unverified portions are logged separately and never counted as PASS.

This criterion does not assert every arbitrary string in every future config is proven safe. Trust comes from bounding data flows, verifying boundaries, and updating evidence whenever scope shifts.

## 16. Specification exercise for a customer support system

A support-request intake API receives email, phone number, description text, and file attachments. Users sometimes paste tokens or private info into free text. The backend logs full bodies at DEBUG, the HTTP client logs upstream errors, and the frontend ships error responses to a monitoring service. Support staff can export log search results; backups are stored separately.

Build a specification covering:

1. Classify secrets, PII, internal metadata, and public data by usability.
2. Define two separate purposes for operational logs and audits; justify fields genuinely needed for each.
3. Design an allowlisted schema rejecting raw bodies, credentials, or full principals.
4. Handle URLs, headers, free text, exceptions, nested objects, and file metadata.
5. Define boundaries where data must be stripped prior to loggers, agents, exporters, and frontend telemetry.
6. Specify behavior when redaction or serialization fails without falling back to raw payloads.
7. Establish reference, reversal-permission, tenant, and export policies.
8. Cover retention, copies, queues, backups, and restore preconditions.
9. Build synthetic fixtures plus oracles confirming traversal of each target branch.
10. Describe violation detection and incident records that avoid copying sensitive data.

Results should let others see why each field is logged, which destinations may receive it, who is permitted to use it, how long it remains active, and what evidence confirms unnecessary data stays out of logging streams.
