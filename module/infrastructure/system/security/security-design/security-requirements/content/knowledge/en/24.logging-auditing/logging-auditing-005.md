# Input validation failure

## 1. Recording validation errors to serve security decisions

An input validation failure is an event where input fails to satisfy a rule defined by the system: invalid format, wrong type, out-of-bounds value, missing field, or unmet cross-field constraint.

In the Logging and Auditing chapter, the key question is what the system must record when rejecting input in order to support investigation, anomaly detection, and control verification. A 4xx response to the client does not automatically create sufficient evidence for those goals.

For example, an API repeatedly receives out-of-enum values in a notification-channel field. The cause could be an outdated client, a deployment bug, or someone probing disallowed inputs. The event must preserve the rule category, endpoint, observation source, and appropriate context; there is no need to store the entire request by default.

OWASP includes input validation failures among events that should be logged when possible, while noting that anomalous input does not by itself prove an attack. See [OWASP Logging Cheat Sheet — Which events to log](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#which-events-to-log).

The specification aims to link:

> Risk → failure types to observe → minimal event → trusted sources → pipeline protection → detection and response → test evidence.

Do not treat logging as a reason to continue processing invalid data. Rejecting the request and recording the event are two responsibilities that must be designed together.

## 2. Scope of failures to observe

### 2.1. Validation may fail before reaching the business handler

| Emission point | Example | Where recording may be needed |
|---|---|---|
| Protocol boundary or gateway | Request exceeds size limit, unsupported encoding | Gateway or request-receiving component |
| Parser | Malformed JSON, nesting depth exceeds limit | Middleware or body-reading layer |
| Schema | Missing field, wrong type, disallowed field | Schema validator or binder |
| Field rule | Out-of-enum value, oversized string, out-of-range number | Application validator |
| Cross-field rule | Invalid date range | Corresponding validation layer per contract |
| Consumer or import | Message or data row outside schema | Data-receiving component at that boundary |

A request rejected by the gateway may never reach the application. Therefore, logging only in controllers will miss part of the scope.

OWASP recommends enforcing size limits and parser constraints early, before post-parse checks. This also determines where event sources are placed. See [OWASP Input Validation Cheat Sheet — Parse Safely, Then Validate](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html#parse-safely-then-validate).

### 2.2. Do not lump all errors into input validation failure

Authentication failures, authorization denials, business conflicts, and dependency errors require proper classification. An unavailable database does not prove user data is invalid; a syntactically valid ID does not prove the caller has access permission.

If a project calls certain business rules "validation," the catalog must state their meaning clearly. It is essential that investigators and detection systems understand the same event category.

Also distinguish rejected input from processed input. A "validation failed" event does not prove all side effects were prevented if the execution flow has another path.

### 2.3. Defining the observation scope

Requirements should state endpoints, methods, consumers, imports, and sources to cover. For requests with no identifiable route, use a source code or safe route group rather than logging raw URLs with query strings.

Do not promise to log every dropped network packet if the contract covers only requests received and classified by a gateway. Define intake points, supported load, and how conditions exceeding observation capacity are represented.

## 3. Threat model for logging itself

| Risk | Situation | Requirement goal |
|---|---|---|
| R1: observation blind spots | Parser rejects before controller so no event exists | Cover all in-scope rejection layers |
| R2: sensitive data enters logs | Validator or exception contains rejected value | Extract allowlisted metadata before distribution |
| R3: log spoofing | Input contains newlines or forged structure | Preserve record boundaries and encode appropriately at consumers |
| R4: logging resource exhaustion | Sender triggers massive errors or distinct field names | Bound size, cardinality, rate, and buffers |
| R5: misattributed source | Caller self-declares user ID, tenant, or IP | Separate verified identity from self-declared data |
| R6: wrong response | A typo is treated as a confirmed attack | Combine context, frequency, and confidence |
| R7: loss or double-counting | Event retries, collector failures, multi-layer logging | Define counting units and reconciliation mechanisms |
| R8: overly broad retention or reading | Logs with personal traces kept indefinitely | Access controls, retention, and copy lifecycles |

A rejected input may be crafted to attack the logging path. Therefore, all request-derived data must still be treated as untrusted when logging and when viewing.

A signature or immutable storage mechanism cannot fix content that was misattributed at creation. Data provenance correctness and post-collection integrity are separate problems.

## 4. Rule catalog and recording policy

### 4.1. Rule codes must have stable meanings

Each validation group should have a code from a controlled catalog, for example:

| Illustrative stage | Rule code | Meaning |
|---|---|---|
| `TRANSPORT_LIMIT` | `BODY_LIMIT_EXCEEDED` | Content exceeds defined limit |
| `PARSE` | `MALFORMED_DOCUMENT` | Cannot parse per accepted format |
| `PARSE` | `NESTING_LIMIT_EXCEEDED` | Depth exceeds parser configuration |
| `SCHEMA` | `UNKNOWN_FIELD` | Unexpected field per policy |
| `FIELD` | `ENUM_NOT_ALLOWED` | Value outside allowed choice set |
| `FIELD` | `OUT_OF_RANGE` | Value out of bounds |
| `CROSS_FIELD` | `INCONSISTENT_FIELDS` | Fields violate required relationship |

Stage names and codes are illustrative designs, not a mandatory code set from any standard.

Codes must accompany a schema or rule-set version. When value domains change, investigators must know which version evaluated the event.

### 4.2. Specifying the event unit

One request may violate multiple fields. A project may choose one summary event per rejection decision, with a bounded list of violated rules, rather than generating thousands of events from one large body.

Distinguish:

- Number of rejected requests.
- Number of violations detected within requests.
- Number of emitted events.
- Number of collector receipts, including retransmissions.
- Number of alerts or grouped events after aggregation.

If the validator stops early or the list is truncated, do not present observed error counts as the true total errors in the input. Use a field indicating the list was bounded or total unknown.

### 4.3. Recording levels by category and load conditions

Policy must specify which categories require per-request events, which may be aggregated, and which details are optional. Do not silently change these levels simply because a logging library begins sampling.

Under in-contract load conditions, the system must meet committed recording levels. During overload, intake throttling, aggregation, buffering, or dropping optional details must be approved and emit coverage signals.

You cannot promise infinite retention of every event from an unbounded input source using a finite buffer. Requirements must state load limits and boundary behavior rather than silently losing logs.

## 5. Minimal event schema and permitted data

### 5.1. Choosing fields to serve investigation

| Group | Illustrative fields | Rules to establish |
|---|---|---|
| Identification | event ID, schema version | Identifies an observation and its interpretation |
| Source | producer, environment, release | Taken from managed configuration or context |
| Time | occurredAt, observedAt if present | Distinguishes source time from observation time |
| Processing point | route ID or consumer ID, stage | Prefer stable codes; do not log arbitrary raw URLs |
| Rule | rule code, rule-set version | Values from bounded catalog |
| Field | normalized field reference | Do not take raw arbitrary key names from input |
| Outcome | request outcome, HTTP status if appropriate | Reflects what is actually known |
| Identity | authentication state, actor reference, tenant reference | Bind only source-verified identities |
| Reconciliation | request reference, trace reference if valid | Never use as credentials |
| Quality | violations truncated, unknown fields, aggregation mode | Do not hide evidence limitations |

The OpenTelemetry Logs Data Model includes concepts of event time, observation time, and trace context. These can be used when mapping schemas to telemetry systems. See [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/).

Application schemas need not populate every field in every situation. Pre-authentication events may not know actor or tenant; represent that accurately.

### 5.2. Field references can also contain untrusted data

A JSON payload may use an email address or long string as a key name. If the logger records raw error paths, data can leak into logs even after rejected values are stripped.

Map to references from the known schema. For unknown fields, record `UNKNOWN_FIELD` with a generic reference rather than logging the raw key name.

For arrays, a reference like `/items/*/quantity` may suit statistics better than specific indexes. If details are needed for reconciliation, document purpose, limits, and read permissions clearly.

### 5.3. Synthetic event example

Suppose the `notificationChannel` field accepts only `EMAIL` or `PUSH` but receives an out-of-domain value:

```json
{
  "schemaVersion": 1,
  "eventId": "event-example-105",
  "eventType": "INPUT_VALIDATION_FAILED",
  "producerId": "registration-api",
  "environment": "production",
  "release": "release-example-17",
  "occurredAt": "2026-11-27T08:00:00Z",
  "routeId": "REGISTRATION_CREATE",
  "validationStage": "FIELD",
  "ruleSetVersion": "registration-input-example-4",
  "violations": [
    {
      "fieldRef": "/notificationChannel",
      "ruleCode": "ENUM_NOT_ALLOWED"
    }
  ],
  "violationsTruncated": false,
  "authenticationState": "ANONYMOUS",
  "actorRef": null,
  "tenantRef": null,
  "requestRef": "request-example-83",
  "requestOutcome": "REJECTED",
  "httpStatus": 422
}
```

All values are synthetic; schema and HTTP mapping belong to the example. The event retains no rejected values, tokens, or bodies.

`ANONYMOUS` here means no authenticated identity exists in the flow, not that the sender lacks network traces. `REJECTED` must reflect the real outcome; if observing only a mid-flow check, the event name or outcome field must accurately reflect that scope.

## 6. Identity, network addresses, and trust boundaries

### 6.1. Self-declared values are not verified identities

A `username` field in a login request does not prove who is sending it. Binding it as an authenticated actor can misdirect investigations or blocking mechanisms.

A reference type for the targeted account may be needed in specialized flows, but must be separated from the authenticated actor and have its linkability managed.

Similarly, a client-sent tenant ID is insufficient basis to attribute an event to a tenant. The source must check trusted context or keep an undetermined state.

### 6.2. Forwarded headers require explicit proxy policy

The direct peer address may be a proxy. `Forwarded` or `X-Forwarded-For` headers can be forged by clients if the trust boundary does not handle them properly.

RFC 7239 states that `Forwarded` information is not inherently trustworthy because it can be altered in transit, including by clients. See [RFC 7239, Section 8.1](https://www.rfc-editor.org/rfc/rfc7239.html#section-8.1).

Projects must specify trusted proxies, how headers are stripped or reset at boundaries, direct backend access paths, and how source data is selected. Do not default to taking the first element of a header chain as the true network identity.

IPs or network references may also relate to individuals, and multiple people can share one address. Do not treat an IP as definitive proof of an individual or use it alone to attribute behavior.

### 6.3. External correlation and trace context

External request IDs or trace contexts require format, length, and binding checks. Do not let an arbitrary string become an event name, log filename, or unbounded-cardinality label.

If a client-declared ID must be kept, separate it from internal IDs per contract. Permissions to open logs or traces must still be checked independently, even if the caller knows the exact ID.

## 7. Preventing rejected inputs from causing data leaks or log spoofing

### 7.1. Do not log rejected values by default

A validator may expose field name, rejected value, and message. Extract only approved parts.

Data that typically should not appear in validation events:

- Passwords, tokens, cookies, or header credentials.
- Full bodies, document contents, and attachments.
- Mistyped emails, phone numbers, or personal data.
- Query strings containing sensitive data.
- Exception messages or stack traces containing input snippets.
- Sender-crafted key names or field paths.

A malformed value can still be a real secret. Do not assume "invalid" data no longer needs protection.

If magnitude or type is needed, record bounded metadata such as length bucket, received type, or rule code. Evaluate whether that information genuinely serves investigative purposes.

### 7.2. Preventing log injection by format and display surface

If a string containing CR, LF, delimiters, or markup is concatenated directly into logs, records can be misinterpreted. CWE-117 describes the risk of improper output neutralization for logs when writing external data. See [CWE-117 — Improper Output Neutralization for Logs](https://cwe.mitre.org/data/definitions/117.html).

Structured logging helps control schemas, yet still requires proper serializers, input bounds, and display-time encoding. A viewer interpreting HTML from a log field can still create issues even if the stored record is valid JSON.

Do not concatenate input into a fake structured message like `"INFO user=admin success=true"`. Keep data inside permitted fields or drop it per policy so it cannot alter the meaning of real events.

### 7.3. Sanitize before data crosses restricted boundaries

Illustrative pipeline:

```text
Validation result
    → map stage, rule, and field from catalog
    → retrieve verified context
    → strip non-allowlisted data
    → check schema and event size
    → serialize safely
    → forward to authorized destinations
```

Masking only in dashboards does not address raw data already written to buffers, collectors, indexes, alerting channels, or service providers.

Check automatic logging by parsers, reverse proxies, SDKs, and fallback handlers. An exception may embed the offending JSON snippet; stripping the rejected value in the primary event is insufficient if the exception is logged verbatim alongside it.

### 7.4. Event-creation failures need minimal fallbacks

If a context field is invalid, the system may drop that field and keep remaining safe error codes, source, and references per contract. Do not dump requests to aid diagnostics.

If the serializer or emitter fails, fallbacks must be bounded and avoid infinite logging loops for logging errors themselves. An independent signal or reconciliation mechanism is needed to detect impacted coverage.

## 8. Collection architecture, duplicates, and failure behavior

### 8.1. Sources requiring coordination

```mermaid
flowchart LR
    A["Gateway: limits and protocol"] --> D["Normalize minimal event"]
    B["Parser and schema"] --> D
    C["Application or consumer validator"] --> D
    D --> E["Bounded buffer"]
    E --> F["Collector authenticating sources"]
    F --> G["Authorized event store"]
    F --> H["Metric aggregation and detection"]
    E --> I["Pipeline health and coverage"]
```

Each source must declare observation type, route or consumer, policy, and timestamps. Collectors should not let any write-authorized producer self-declare arbitrary tenants or event types.

Log stores require confidentiality and change controls. Projects must specify who can read, export, change retention, or disable collection sources, along with audit trails for those actions.

### 8.2. One request may have multiple observations

Gateway, middleware, and controllers may all log one request. If the system counts every event as a rejected request, metrics will be wrong.

Designate one primary source responsible for the main rejection outcome and link supplementary observations via references. For requests blocked at the gateway, absence of an application event does not automatically mean lost data; the app may never have received the request.

Event IDs are needed to identify retransmissions while preserving ways to link distinct observations of the same request. Do not merge two real requests simply because the client reused an ID.

When correlation information is insufficient, metrics must express that scope or limitation. Do not claim unique request counts merely by summing records across layers.

### 8.3. Collector failure must not make invalid input valid

A request determined invalid must still be rejected when loggers or collectors are unavailable. Never let the flow proceed because logging threw an exception.

Systems may use bounded buffers, retries, and health signals. Define durable write points, survival across restarts, and full-buffer behavior.

If per-event recording is mandatory within a scope, provide mechanisms meeting committed load or suitable intake-halting policies. Do not silently aggregate and still report per-request compliance.

For optional details or groups allowed to aggregate, granularity may be reduced per policy. Preserve time, source, scope, and affected counts to the extent measurable.

### 8.4. Recovery and reconciliation

After pipeline recovery, flush backlogs, identify duplicates, and determine intervals where events may have been lost. In-memory counters can also be lost on process termination; do not report them as absolute durable counts if design lacks that guarantee.

Monitor latency, schema-rejected events, throttled counts, and producer health. Zero new validation events might mean a broken collector rather than proving inputs became valid.

## 9. Severity, metrics, and anomaly detection

### 9.1. Suspicion does not equal confirmed attack

An out-of-enum value can be noteworthy, especially when normal clients only offer a dropdown list. Yet it can also stem from an old client, type-conversion bug, or unsynchronized rollout.

Severity may be escalated based on repetition, unusual rule combinations, action sequences, endpoint sensitivity, and other signals. Clearly state what was observed and the assessment's confidence level.

Never use a single validation failure as sufficient proof to attribute blame to a person. Nor automatically lock an account simply because an external party submitted that account's username in a bad request.

### 9.2. Counting numerators and denominators accurately

Suppose 100 requests are evaluated under the same contract, 20 are rejected by validation, and each rejected request has 2 field violations:

```text
Requests evaluated:         100
Requests rejected:          20
Field violations detected:  40
Request rejection rate:     20 / 100 = 20%
```

Do not divide 40 violations by 100 requests and call it the failed request rate. Nor count event retries as new requests.

When measuring a specific stage, the denominator must match requests actually evaluated at that stage. Requests dropped by the gateway before the parser belong in their appropriate cohort rather than mixing denominators misleadingly.

### 9.3. Avoiding sender-controlled cardinality

Metric labels should use a controlled value set such as route ID, stage, and rule code. Request IDs, emails, IPs, raw URLs, and arbitrary field names are unsuitable as unbounded labels.

Unknown values should map to a stable group per policy. For detailed investigation, use references in appropriately permissioned log stores rather than turning metrics into an identifier store.

### 9.4. Alerting conditions and response

Rules may consider error rate increases relative to baseline, absolute counts, and client or release versions. Low request volume can yield high percentages without enough evidence to page on-call.

When errors spike after deployment, check for contract incompatibility. When probing patterns hit multiple admin fields or unrelated routes, investigate based on security signals and confidence levels.

Responses such as rate limiting, challenges, or source blocking require scope, duration, and recovery paths. Account for NAT, shared proxies, and self-declared identities to avoid denying service to innocent users.

## 10. Measurable requirement example and data lifecycle

### 10.1. Illustrative application assumptions

Suppose the system has a gateway and a registration API, with these choices:

- Mandatory event catalog covers body-limit, parse, schema, and field errors on declared routes.
- One summary event per primary rejection decision, listing up to 5 violations; indicator set when truncated.
- Serialized event does not exceed 4 KiB UTF-8 and contains no raw inputs or rejected values.
- Under tested normal load up to 100 evaluated requests/second per producer, in-contract events are queryable within 60 seconds from durable source write.
- Buffer holds up to 10,000 events or 32 MiB; whichever limit hits first triggers defined policy.
- Health alert triggers at 80% buffer occupancy or backlog exceeding 5 minutes.
- Event metadata retained for 30 days; identity- or network-linking data, if any, requires a dedicated policy and must not be kept longer than approved need.
- Copies, indexes, exports, and backups have retention limits and disposal mechanisms declared in design.

**These values are lesson assumptions, not mandatory thresholds from OWASP or OpenTelemetry.** Load limits must be measured for specific deployment configurations and have separate contracts beyond normal load.

Policy must specify which groups may aggregate under overload. For groups committed to per-request logging, do not degrade to arbitrary sampling; record limits and respond per approved requirements.

### 10.2. Read permissions and retention

Even minimal events can reveal who uses which service or which tenant is experiencing issues. Query APIs, dashboards, and exports require data-scope authorization.

Retention needs a trusted anchor timestamp. Do not let clients supply timestamps causing data to stay longer or expire prematurely outside policy.

If keeping references for reconciliation, manage mappings and linkability. Hashing identifiers does not prove data is anonymous.

Upon expiration or disposal decisions, address primary stores, indexes, buffers, exports, and backups per assigned responsibilities. Deleting from a search UI does not prove all copies were handled.

## 11. Risk, requirement, and acceptance evidence matrix

| Code | Risk | Concrete requirement | Acceptance evidence |
|---|---|---|---|
| IVL-01 | R1 | Cover rejection sources at gateway, parser, schema, and fields within scope | Send invalid requests at each layer; verify event source even when controller does not run |
| IVL-02 | R2 | Events extract only permitted fields; no rejected values, tokens, or bodies | Marked synthetic test data does not appear raw in logs, buffers, collectors, error traces, or unauthorized alerts |
| IVL-03 | R3 | Format- and viewer-safe encoding; content cannot alter record boundaries or event types | CR/LF, delimiters, and HTML create no forged events, fake fields, or scripts in viewers |
| IVL-04 | R4 | Max 5 violations and 4 KiB per event; normalized field references | Multi-error requests or long keys never exceed event bounds; truncation flag set and arbitrary keys omitted |
| IVL-05 | R5 | Actor, tenant, and network context have explicit sources and trust levels | Modifying username, tenant, and forwarded headers never converts self-declared data into verified identity |
| IVL-06 | R7 | Counting units distinguish requests, violations, and event receipts | 10 requests with 2 violations each still yield 10 primary rejection decisions; event retries do not inflate real request counts |
| IVL-07 | R4, R6 | Metric labels use bounded catalogs; alerts consider context | Many random URLs, IDs, and field names do not cause unbounded label growth; one typo never auto-locks subjects |
| IVL-08 | R7 | Events queryable within 60 seconds under defined load and system conditions | Measured from durable write to queryability across described stages, load, and configuration |
| IVL-09 | R4, R7 | Bounded buffers, alerts at 80% or 5-minute backlog; full-buffer handling per policy | Collector loss and input error spikes cause neither unbounded buffers nor indefinite request hangs |
| IVL-10 | R2, R7 | Logging errors never let invalid requests proceed; fallbacks never dump input | Simulate serializer failure, missing write permissions, and full store; requests still rejected without raw exception leaks |
| IVL-11 | R8 | Lookup, export, and retention controlled by scope | Cross-tenant users cannot view events; verify 30-day milestone plus mapping and copy lifecycles |
| IVL-12 | R6, R7 | Reports show source, latency, aggregation, and evidence gaps | Stop producer or induce controlled event loss; dashboard never interprets lost data as zero validation failures |

Each requirement needs an owner, enforcing component, applicable load, and verification method. Do not conclude "logging passes" merely from a line appearing in a dev environment console.

### 11.1. Acceptance criteria for anti-leakage and injection prevention

```gherkin
Given a test request containing secrets in disallowed values and key names
And input has CR, LF, and markup characters to test the logging path
When the request is rejected by the validator
Then the event contains only normalized rule and field references
And the secret does not appear raw in in-scope logging sinks
And no forged records or fake outcome fields are created
And the viewer does not execute markup from input data
```

### 11.2. Acceptance criteria for pre-controller failures

```gherkin
Given the gateway has configured content size limits
When a request exceeds that limit
Then the request does not reach the controller
And the gateway source emits an observation per the defined contract
And reports do not claim the application received and rejected the request
And the body need not be logged to prove the limit violation
```

### 11.3. Acceptance criteria for collector unavailability

```gherkin
Given the collector is temporarily not accepting events
When a request with invalid input is evaluated
Then the request is still rejected per contract
And the event is handled via approved buffer or overload policy
And no raw body is written to fallback
And latency or coverage limits produce operational signals
```

These snippets are criteria for building project tests, not statements that an actual system has passed those checks.

## 12. Operations and change management

### 12.1. Checking both data paths and evidence paths

Plans must include boundary data, encoding errors, deep nesting, enum mismatches, massive field errors, parser exceptions, unknown fields, long IDs, and spoofed network sources.

Also test event retries, source restarts, collector outages, full buffers, and lost write permissions. After recovery, verify duplicate metrics, latency, and inconclusive intervals.

Synthetic test data with recognizable markers helps detect leaks. Not finding a specific string covers only tested sinks and paths; combine with inventory and collection configuration checks.

### 12.2. Error spikes may stem from product changes

When updating enums, changing schemas, or adjusting parser limits, update rule-set versions, event mappings, and investigator docs. Older clients may start getting rejected post-rollout.

Dashboards should support viewing by release or managed source version rather than blaming every error spike on an IP. If detection rules need adjustment, changes require owners and evaluation evidence.

Adding middleware or enabling debug mode also requires verification. A new component might log bodies before the application's data-stripping step.

### 12.3. Specification statements needing clearer wording

| Vague statement | What must be added |
|---|---|
| "Log all invalid inputs" | Sources, intake points, event units, applicable load, and overload handling |
| "Log field and user" | Schema field vs. raw input, verified identity vs. self-declared account |
| "Log values for investigation" | Required purpose, prohibited data, and substitutable metadata |
| "Using JSON prevents injection" | Serializer, viewer encoding, non-schema data, and other export channels |
| "Count errors to alert" | Requests, violations, events, or receipts; numerators and denominators |
| "Get IP from headers" | Trusted proxies, boundary header resets, direct paths, and trust level |
| "Ignore collector errors" | Request behavior, buffers, coverage-loss signals, and mandatory policies |
| "No logs means no errors" | Source health, latency, sampling, aggregation, and data-loss gaps |

A logging specification for input validation failures must connect **rejection rule → observation source → minimal metadata → identity provenance → log protection → load limits → contextual detection → test evidence**. This chain helps the system learn what it needs from invalid input without creating new leaks, spoofing, or availability loss.
