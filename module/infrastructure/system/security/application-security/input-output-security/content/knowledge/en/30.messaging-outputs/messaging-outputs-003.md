# Do Not Trust Headers or Metadata from Producers

In messaging systems, producers send payloads accompanied by headers or metadata describing the event, routing, schema version, tenant, trace, or downstream handling instructions. Consumers typically receive messages via a broker and may inspect these fields before executing business logic. Because a producer may have bugs, be compromised, or forward user-controlled data, every header and metadata field set by a producer must be treated as untrusted data.

The broker accepting a message or authenticating the producer at the connection layer only partially proves the sender's origin. It does not prove every value inside the message is accurate, that the producer is authorized to assert the tenant or role written in a header, or that the data is safe when written to logs, queries, UIs, or system commands. Consumers must verify the origin and independently enforce their data contracts and policies.

## 1. Distinguishing Metadata Provenance

A message can carry multiple groups of information with different trust levels:

| Group | Examples | Handling approach |
|---|---|---|
| Producer-set metadata | **tenant-id**, **role**, **is-admin**, **event-type**, **schema-version**, **filename**, **redirect-url** | Treat as input data; validate against consumer contract and policy |
| Broker-supplied transport metadata | Partition ID, offset, delivery attempt, or authenticated connection identity | Trust only after confirming the field is genuinely broker-managed and protected by broker APIs |
| Business payload | Order contents, profiles, update commands | Validate structure, types, authorization, and business rules like any external input |
| Observability metadata | **traceparent**, **correlation-id**, baggage, request ID | Use for correlation and diagnostics; never use as authentication or authorization evidence |

A header name does not prove its origin. For example, a field named **producer-name** does not prove the producer is actually that service. Consumers should obtain producer identity from connection authentication credentials or configured signature verification mechanisms. If a broker library merges broker metadata and producer-set metadata into a single map, explicitly identify the namespace and source of each field before using it.

A producer might be allowed to publish to a topic without having authority to decide every business attribute inside the message. For example, permission to emit payment events does not automatically permit a producer to self-assert **is-admin=true**, pick any tenant, or instruct the consumer to skip quota checks.

## 2. Risks of Trusting Producer Metadata

Short headers are often processed early and checked less thoroughly than payloads. This creates multiple attack vectors:

- **Identity or privilege spoofing:** a producer sends **role=admin**, **verified=true**, or **is-internal=true**; the consumer directly trusts the value to bypass authorization checks.
- **Tenant confusion:** a producer sets another customer's **tenant-id**. The consumer queries or updates data for that tenant, causing cross-tenant access bugs.
- **Routing manipulation:** **destination**, **reply-to**, or **routing-key** fields divert messages to unintended queues, services, or callback targets.
- **Decoding mismatches:** **content-type**, **encoding**, or **schema-version** disagrees with the payload, causing the consumer to pick the wrong parser, interpret data dangerously, or fall into an unsafe compatibility branch.
- **Injection into downstream systems:** values containing CR/LF forge log lines; strings concatenated into SQL, shell, URLs, HTML, or JavaScript cause injection or XSS.
- **Denial of service:** oversized headers, excessive field counts, repeated values, or anomalous structures inflate memory usage, parsing cost, and log volume.
- **Data leakage:** a producer puts tokens, cookies, email addresses, or personal data into headers; the consumer dumps all headers into logs or returns them via APIs.

The producer does not even need to be malicious. Version skew, misconfiguration, improper retries, or verbatim forwarding of user input can trigger the same failures.

## 3. Processing Pipeline at the Consumer Boundary

Handle metadata right at the message ingestion boundary, before it influences business decisions.

~~~mermaid
flowchart TD
    A[Message from broker] --> B[Verify channel and producer identity]
    B --> C[Read headers per protocol rules]
    C --> D[Enforce size and count limits]
    D --> E[Controlled normalization]
    E --> F[Check allowlist, type, and value]
    F --> G[Verify permissions and trusted context]
    G --> H[Build validated internal context]
    H --> I[Execute business logic]
    I --> J[Safe encoding per output destination]
~~~

A practical workflow should include these steps:

1. **Verify sender origin at the transport layer.** Use broker authentication, TLS, or workload identity alongside topic/queue ACLs. Attach the authenticated identity to the internal context. Do not take this identity from a self-declared producer header.
2. **Bound inputs before deep parsing.** Set limits on total header size, field count, key and value lengths, payload size, and processing time. Reject messages exceeding limits instead of arbitrarily truncating strings, since truncation can alter meaning or produce values different from what the producer sent.
3. **Normalize strictly per protocol.** Convert case, whitespace, or encodings only where the protocol specification explicitly dictates. Do not blindly lowercase all header names if the protocol is case-sensitive. Do not decode percent-encoding multiple times. If two different representations can be interpreted as the same name by a parser, normalize once at the boundary and reject ambiguous cases.
4. **Detect duplicate and conflicting fields.** If the protocol or library allows multiple values under the same name, define which fields may repeat and how they are interpreted. For single-valued fields like **tenant-id** or **schema-version**, reject duplicate values instead of silently taking the first or last one. Differing first-wins vs. last-wins behavior across components can enable request smuggling or policy bypasses.
5. **Validate against allowlists and schemas.** Accept only the keys the consumer needs. Validate data types, allowed value sets, lengths, counts, formats, and cross-field relationships. Unknown keys should be ignored or rejected per published contract; never let them dynamically trigger new behavior.
6. **Verify against actual permissions.** Confirm the authenticated producer is permitted to emit the requested event type, topic, and tenant. Permission-impacting values must come from authoritative sources or be verified via signed tokens/claims with valid issuer, audience, expiration, and scope.
7. **Construct a strongly typed internal context.** Pass only validated values into business logic. Keep raw data separate for controlled investigation and validated data separate for decision-making. Do not let downstream functions re-read raw headers and reinterpret them independently.
8. **Encode when data leaves the application.** Even valid data can be dangerous in a specific output context. Use serializers, parameter binding, and encoding mechanisms suited to the destination.

If a critical check fails, reject the message or route it to a dead-letter queue per operational policy. Never automatically downgrade protections, fall back to high-privilege defaults, or continue processing with ambiguous metadata.

## 4. Validation, Canonicalization, Sanitization, and Output Encoding

These four concepts solve different problems and must be placed in their proper roles.

| Technique | Purpose | Metadata example |
|---|---|---|
| Validation | Decide whether data satisfies the contract and policy | Accept only **schema-version** values supported by the consumer; constrain **correlation-id** format and length |
| Canonicalization | Convert data to a single representation using defined rules to avoid differing interpretations | Normalize header names per protocol rules; normalize ID formats before comparison |
| Sanitization | Transform or strip unsuitable parts for a specific purpose | Strip control characters from a field displayed in an admin UI if business rules permit |
| Output encoding | Safely represent data in the target context | HTML-escape when rendering in HTML; use a JSON serializer when generating JSON |

Canonicalization must follow explicit rules and typically precedes validation so checks run on the exact representation the application will actually use. However, never modify data by guessing. If a value has multiple interpretations or requires repeated decoding to make sense, reject it rather than guessing intent.

Validation does not mean a string "looks safe." A **correlation-id** may pass format validation while still containing content unsuitable for HTML. Generic sanitization also does not replace output encoding: a string stripped of certain characters can still form dangerous JavaScript or URLs. Keep data as raw values, then apply context-specific encoding at the point of emission.

- **HTML:** use templates with auto-escaping or HTML-escape appropriately for text/attribute positions. Never concatenate metadata directly into markup.
- **JavaScript:** avoid injecting data into JavaScript code. When passing data is required, use safe serialization and appropriate DOM APIs; never build script blocks via string concatenation.
- **URL:** parse URLs with a library and validate scheme, host, port, and allowed targets. URL encoding only encodes URL components; it does not prove a destination is safe. Never use producer-supplied URLs as arbitrary callbacks or redirects.
- **JSON:** use the platform serializer rather than concatenating strings or escaping quotes manually. Validate schema and enforce depth and element limits before processing.
- **SQL:** use prepared statements/parameterized queries. Never concatenate headers into SQL statements, even after regex filtering.
- **Shell:** pass arguments via a process-creation API with a fixed argument list; avoid shell interpolation. Preferably, never allow metadata to drive system commands.
- **Log:** use structured logging and a safe serializer. Limit lengths, strip or escape control characters per log format, and mask tokens and sensitive data.

## 5. Fields That Must Never Automatically Serve as Trust Evidence

| Field | Common mistake | Safe handling |
|---|---|---|
| **tenant-id**, **account-id** | Used directly to scope records or data | Cross-check against authenticated producer identity and permission to publish for that tenant; obtain tenant from authoritative context |
| **role**, **is-admin**, **verified** | Used to bypass authorization | Ignore privilege assertions from producers; enforce authorization at the consumer or verify claims signed by a trusted issuer |
| **producer-name**, **source** | Used as identity or to escalate privileges | Derive identity from broker/workload identity; header is merely a descriptive label |
| **schema-version**, **content-type** | Letting producer pick arbitrary parsers or deserialization classes | Support only registered versions; map version to a fixed parser; reject unsupported types |
| **routing-key**, **reply-to**, **destination** | Forwarding messages or calling back arbitrary targets | Enforce destination allowlists and routing policies managed by consumer/broker |
| **retry-count**, **delivery-attempt** | Trusting producer-set retry counts | Use broker-verified delivery metadata; enforce retry limits at the consumer |
| **filename**, **file-type** | Used as storage path or trusting extension | Generate server-side storage names; inspect file content, size, actual type, and scan for malware when appropriate |
| **traceparent**, **correlation-id** | Used as identity or authorization key | Use strictly for observability correlation; validate format and bound size before logging |

If business logic requires a producer to select a tenant or processing target, treat that field as a **selection request**, not proof of permission. The consumer must verify which scope the producer is permitted to select. For claims passing across services, signed tokens or digitally signed messages can be used; consumers must verify signature, issuer, audience, expiration, scope, and replay protection. A signature verifies origin and integrity, but does not by itself prove the business content is valid or that the producer is authorized to make every decision.

## 6. Example: Building a Validated Context

The example below illustrates separating producer-sent headers from consumer-controlled identity and policy. Verification and policy lookup functions belong to the application, not values taken from headers.

~~~python
ALLOWED_HEADERS = {"event-type", "schema-version", "tenant-id"}
MAX_HEADERS = 12
MAX_VALUE_LENGTH = 256

def build_trusted_context(message, authenticated_producer, policy):
    # Read as pairs so duplicate keys can be detected before converting to dict.
    pairs = message.header_pairs
    if len(pairs) > MAX_HEADERS:
        raise InvalidMessage("too many headers")

    checked = {}
    for raw_name, raw_value in pairs:
        name = canonicalize_name_using_protocol_rules(raw_name)

        if name not in ALLOWED_HEADERS:
            raise InvalidMessage("unsupported header")
        if name in checked:
            raise InvalidMessage("duplicate header")
        if not isinstance(raw_value, str):
            raise InvalidMessage("invalid header type")
        if len(raw_value) > MAX_VALUE_LENGTH:
            raise InvalidMessage("header value too long")
        if contains_disallowed_control_characters(raw_value):
            raise InvalidMessage("invalid header characters")

        checked[name] = raw_value

    event_type = require_allowed_event_type(checked.get("event-type"))
    schema_version = require_supported_schema_version(
        event_type, checked.get("schema-version")
    )

    # tenant-id is a request from the producer; policy must verify producer authorization.
    requested_tenant = checked.get("tenant-id")
    tenant_id = policy.resolve_authorized_tenant(
        producer_id=authenticated_producer.id,
        requested_tenant=requested_tenant,
        event_type=event_type,
    )

    return TrustedContext(
        producer_id=authenticated_producer.id,
        tenant_id=tenant_id,
        event_type=event_type,
        schema_version=schema_version,
    )
~~~

Key takeaways from the example:

- **authenticated_producer** comes from connection/broker authentication, not from **producer-name** inside the message.
- Headers are read as pairs to detect duplicate keys. If a library already collapses them into a map and loses duplicate information, configure it or use an API that preserves raw entries.
- Header names are canonicalized strictly per protocol rules. The function does not decode or mutate values until they "look valid."
- **tenant-id** remains a producer-requested value. The policy function must verify the relationship between producer, tenant, and event type; never echo the raw value simply because it is present.
- Business logic receives a strongly typed **TrustedContext** with clear trust provenance rather than reading headers directly in multiple places.

## 7. Safe Logging and Error Handling

Do not dump all headers or payloads into logs for debugging convenience. Producers may place secrets or personal data in any field, even ones with seemingly harmless names. Select only necessary fields, mask credentials, bound lengths, and use a structured logger.

For example, logging a rejection event with an error code and authenticated producer identity is far safer than logging raw header strings:

~~~python
logger.warning(
    "message_rejected",
    extra={
        "producer_id": authenticated_producer.id,
        "reason_code": "duplicate_header",
        "topic": broker_delivery.topic,
    },
)
~~~

Never put raw header values into metric names, metric labels, or client-facing error messages. High-cardinality values can overload monitoring systems; control sequences can corrupt log formatting; sensitive data can be replicated into observability pipelines. If raw evidence must be retained for investigation, restrict access, bound retention, and enforce redaction workflows.

For invalid messages, record the reason under a stable code, increment aggregate metrics, and route to a dead-letter queue if policy permits. Avoid retrying a definitively invalid message indefinitely. Never display raw dangerous metadata in a dead-letter dashboard without enforcing size limits and proper UI output encoding.

## 8. Testing and Operations

The message contract should specify the owner, source of each field, data type, required/optional status, repetition rules, size limits, semantics, version, and trust level. Consumers must still verify the contract independently because producers can have implementation bugs or be compromised.

Test suites at the message ingestion boundary should cover:

- Missing required fields, unknown fields, wrong types, unsupported versions, and out-of-allowlist values.
- Header names differing in casing, whitespace, or anomalous encoding under protocol rules.
- Duplicate headers, conflicting values, and cases where libraries choose differing values.
- Oversized values, excessive header counts, invalid bytes, CR/LF, control characters, and ambiguous Unicode.
- Tenants or routing keys the producer is not permitted to select.
- **content-type** or **schema-version** incompatible with the payload.
- Metadata containing tokens, personal data, or injection strings targeting logs, dashboards, or UIs.
- Replayed, out-of-order, or expired-claim messages.

Test both happy paths and rejection paths. Fuzz parsers at protocol boundaries where appropriate, and verify that all consumers apply identical rules for duplicate or differently formatted field names. Monitor rejection rates, reasons by stable error code, and associated producers; never use arbitrary header values as metric labels.

## 9. Pre-Decision Header Review Checklist

- [ ] Identified which fields are broker-managed and which are producer-set.
- [ ] Producer identity comes from an authenticated channel or verified signature, not self-declared headers.
- [ ] Limits enforced on size, count, length, and parsing time.
- [ ] Protocol-compliant canonicalization rules and explicit handling of duplicate/ambiguous fields.
- [ ] Only required keys accepted; types, formats, values, and versions validated.
- [ ] Tenant, role, permissions, routing, and callbacks checked against authoritative policies.
- [ ] Parser/deserializer selected from a supported list; metadata cannot trigger arbitrary class or type loading.
- [ ] Internal context holds only validated values with clear trust provenance.
- [ ] Logs, HTML, JavaScript, URLs, JSON, SQL, and shell handled according to output context.
- [ ] Tests cover duplicates, malformed data, privilege spoofing, injection, replay, and rejection cases.

The operational rule is: **metadata from a producer can describe a message or suggest handling, but the consumer must verify it before turning it into a trusted decision**. The consumer boundary is where contracts, permissions, resource limits, and output encoding are enforced so untrusted data cannot escalate into unauthorized access or command execution.
