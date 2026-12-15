# Message header

In integration systems, a message typically consists of a payload holding business data and headers holding metadata describing how the message should be handled. Headers can specify content type, schema version, message ID, correlation ID, tenant, origin, expiration, routing key, priority, trace context, or authentication credentials. Intermediaries such as API gateways, reverse proxies, message brokers, service meshes, and consumers can read, add, strip, or transform these fields.

A **message header** is the collection of metadata accompanying a message or request used to format, route, authenticate, trace, classify, and control processing. Depending on the protocol, headers may be HTTP headers, webhook headers, email headers, AMQP properties/headers, Kafka record headers, or event envelope metadata.

Headers sit on trust boundaries because many components act on them before inspecting the payload. If a consumer trusts a `tenant-id`, `role`, `source`, `routing-key`, or `content-type` self-asserted by the sender, an attacker can spoof identity, steer messages to another queue, invoke an unsafe parser, or corrupt audit trails. If proxies and applications interpret headers differently, one request can be processed in two conflicting ways.

Secure design defines which headers are trusted, which are merely hints, which are system-generated, which may cross each hop, and which must be stripped. Headers do not replace payload authentication, authorization, schema validation, or network controls.

## 1. Role of message headers

Headers carry control information and context so components can coordinate without parsing entire payloads.

Common header groups:

- **Identity and security:** `Authorization`, token audiences, source identities, signatures, key IDs, or security contexts.
- **Routing:** destinations, topics, queues, routing keys, partition keys, or tenant routes.
- **Content:** `Content-Type`, `Content-Encoding`, schema IDs, versions, or serialization formats.
- **Message lifecycle:** message IDs, timestamps, expiration, delivery modes, priority, retry counts, or idempotency keys.
- **Observability:** `traceparent`, `tracestate`, correlation IDs, request IDs, and baggage.
- **Application metadata:** locale, feature versions, producer names, or event types.

Not every field carries the same trust level. Client-sent headers are generally untrusted input. Headers injected by a gateway post-authentication may be more trustworthy, yet only when consumers verify the gateway as the origin and the path blocks clients from spoofing those fields.

### 1.1. Headers vs. payloads

| Component | Role | Examples |
|---|---|---|
| Header | Metadata controlling or describing the message | `Content-Type`, message ID, trace ID |
| Payload | Transmitted business data | Order, invoice, payment event |
| Envelope | Wrapper structure around a message, potentially holding headers and payload | Event schema, CloudEvents-style envelope |
| Transport metadata | Information managed by the protocol or broker | Delivery tag, partition, offset |

Some systems place metadata inside JSON envelopes rather than transport headers. From a security standpoint, you must still distinguish sender-controlled fields from system-verified fields.

### 1.2. Headers are not proof of identity

Fields like `X-User`, `X-Role`, `tenant-id`, or `producer-name` do not by themselves prove the sender holds that user, role, tenant, or producer identity. They are merely sender-supplied strings unless bound to a trustworthy authentication mechanism.

Identity must be verified using credentials, signatures, mutual TLS, workload identity, or equivalent mechanisms. Only then can servers construct internal security contexts and propagate them across controlled hops.

## 2. Headers across integration protocols

Header semantics vary across protocols. Never apply identical assumptions regarding field names, ordering, repetition, or encoding across all of them.

### 2.1. HTTP APIs and webhooks

HTTP headers carry request and response metadata. Examples:

- `Authorization`: authentication credential.
- `Content-Type`: request/response content type.
- `Content-Encoding`: body encoding or compression.
- `Host` or `:authority`: request target.
- `Origin`: web page origin in certain browser flows.
- `Forwarded` and `X-Forwarded-*`: proxy forwarding metadata.
- `Idempotency-Key`: application-level deduplication key.
- Signature and timestamp: metadata used in webhook verification.
- `traceparent` and `tracestate`: distributed trace propagation context.

HTTP headers follow normalization rules and limits across HTTP versions, proxies, and servers. Some headers may be merged, stripped, or normalized by proxies. Verify end-to-end behavior across the entire chain before relying on headers for security decisions.

### 2.2. Message brokers

Message brokers provide message properties, application headers, attributes, or record headers. Examples:

- AMQP supports properties like `message_id`, `correlation_id`, `content_type`, `expiration`, `reply_to`, and application headers.
- Kafka records carry key, value, headers, timestamp, topic, partition, and offset.
- Cloud queues provide message attributes, system attributes, group IDs, and deduplication IDs.

Producer-assigned fields remain untrusted input. While brokers authenticate producers at the connection layer, that alone does not ensure header contents or producer tenant claims are accurate.

### 2.3. Email

Email headers include `From`, `To`, `Cc`, `Subject`, `Reply-To`, `Message-ID`, `Received`, `Authentication-Results`, and MIME headers. Display fields like `From` can be spoofed unless verified via mail authentication mechanisms and domain policies.

When generating emails from user input, prevent header injection. Never concatenate user strings into `To`, `Cc`, `Subject`, or arbitrary headers. Use email libraries offering dedicated APIs for addresses, subjects, and bodies.

### 2.4. Event envelopes

Event envelopes typically contain event ID, source, type, subject, time, schema version, tenant, and correlation metadata. These aid routing and consumer compatibility, yet they must be verified against provenance and schema contracts.

An event asserting `source: billing-service` did not necessarily come from `billing-service`. Verify producer identity via broker ACLs, mTLS, signatures, or workload identity.

## 3. Trust boundaries and header provenance

To evaluate headers, track who can create, modify, strip, and observe them at every hop.

### 3.1. Header propagation chain

~~~mermaid
flowchart LR
  client["External client"] --> gateway["API gateway / edge proxy"]
  gateway --> service["Application service"]
  service --> broker["Message broker"]
  broker --> consumer["Consumer"]
  consumer --> downstream["Downstream service"]
  gateway -. "normalize / add trusted context" .-> service
  broker -. "transport metadata" .-> consumer
~~~

At each hop, determine:

- Which headers arrive from the client?
- Which headers are generated by the gateway or broker?
- Which headers are verified and translated into security contexts?
- Which headers are stripped or overwritten?
- Which headers are forwarded verbatim?
- Which components can alter routing or tenant fields?
- Can consumers determine the true origin of the message?

### 3.2. Trust classification

Headers can be classified into:

- **Untrusted input:** sent directly by clients or producers.
- **Verified transport metadata:** issued by the broker or protocol and verifiable.
- **Trusted internal context:** created by an authenticated internal component and transmitted over protected channels.
- **Derived metadata:** computed by consumers from verified data.

Do not promote a header from untrusted to trusted merely by renaming it. Authenticate the source, strip spoofed values, and mint fresh fields at the trust boundary.

### 3.3. Stripping and overwriting headers

Gateways should strip sensitive internal headers sent by clients before minting them anew. For instance, if the system relies on `X-Authenticated-User`, the gateway must strip incoming values of that name, authenticate the user, and emit a fresh header over a protected internal channel.

If incoming client headers are forwarded untouched, attackers can self-assert identities. If gateways and services disagree on field names, one layer may trust a header that another treats as raw input.

### 3.4. Do not trust the internal network by default

Headers arriving over private networks may still come from compromised workloads, misconfigured proxies, or other tenants. Bind trust to identity and policy rather than IP addresses or cluster proximity alone.

## 4. Duplicate headers and inconsistent interpretation

Some protocols allow repeated headers; some libraries fold values together; some proxies pick the first or last value. If components diverge, a single message carries conflicting semantics at the gateway versus the backend.

### 4.1. Duplicate headers

For example, a request contains two `Content-Length` values or two `Authorization` headers. One proxy may read the first, the backend the last, or a library may join them. Depending on protocol and implementation, this inconsistency can cause request smuggling, authentication bypasses, or misrouting.

Mitigations:

- Define which headers are permitted to repeat.
- Reject duplicates on sensitive headers when semantics are ambiguous.
- Use maintained, protocol-compliant parsers and proxies.
- Normalize at the edge under one uniform rule.
- Never allow proxies and backends to differ on first- vs. last-value selection.
- Test end-to-end across exact proxy, gateway, and application server versions.

### 4.2. Header name casing and whitespace

HTTP header names are case-insensitive by standard, yet application code or middleware can mishandle casing. Unusual whitespace, delimiters, or invalid characters can also trigger parser differentials.

Never hand-roll header parsers using regexes or naive string splitting. Use vetted protocol libraries and reject malformed input.

### 4.3. Header folding and line breaks

Legacy line folding or CR/LF characters inside header values can be parsed differently across implementations. Header injection occurs when newline characters inject extra headers or alter message framing.

Mitigations:

- Reject CR, LF, and disallowed control characters in header values.
- Use library APIs to set headers.
- Never interpolate raw input into HTTP, email, or protocol frames.
- Normalize encoding before validation.
- Re-validate after decoding or canonicalization if multiple layers transform values.

## 5. Header injection

Header injection arises when untrusted data enters header values without proper validation and encoding. Impacts depend on the protocol.

### 5.1. HTTP response splitting

If an application injects user input into response headers while allowing CR/LF, attackers can inject forged headers or responses in vulnerable implementations.

Never construct response headers via string concatenation. Use framework APIs, restrict characters per header rules, and reject CR/LF and control characters.

### 5.2. Email header injection

If user input flows unchecked into `Subject`, `To`, `Cc`, or `Reply-To`, newline characters can add new headers or recipients. This can trigger unauthorized sends, metadata spoofing, or mail system abuse.

Use email libraries, parse and validate mailbox addresses, block input from setting header names, and constrain recipients per policy.

### 5.3. Broker metadata injection

Broker headers are typically stored as key-value byte pairs or typed attributes. If applications feed headers into SQL, log formats, routing expressions, or commands, malicious values can cause downstream injection.

Validate against schemas and usage context; never assume broker headers are safe merely because the broker accepted the message.

## 6. Authentication headers and message signatures

Some integrations pass tokens or signatures in headers. These are sensitive fields because they grant access or attest message origin.

### 6.1. Authorization headers

Tokens inside `Authorization` headers are credentials. Requirements:

- Transmit strictly over TLS.
- Never log tokens in logs, traces, errors, or analytics.
- Validate issuer, audience, signature, expiry, and required claims.
- Constrain scopes and lifetimes.
- Never forward tokens downstream unless required.
- Avoid reusing one token across unrelated services.

When a gateway validates a token and propagates internal identity, use authenticated service-to-service channels and mint a fresh context. Never blindly copy client-supplied tokens or claims.

### 6.2. Webhook signatures

Webhook providers may sign requests using HMAC or asymmetric signatures. Consumers must verify signatures over exact signed content per the provider's canonicalization contract.

Standard flow:

1. Read the raw request body before parsers or middleware alter it.
2. Extract timestamp/signature headers in the expected format.
3. Construct signing input matching the provider standard.
4. Compute or verify the signature using securely managed secrets/keys.
5. Compare HMAC signatures in constant time.
6. Confirm timestamps lie within the permitted window.
7. Check event IDs or nonces to stop replays.
8. Only afterward parse and process the payload.

Never invent custom canonicalization if the provider specifies one. When signing raw bodies, never parse and re-serialize before verifying, as whitespace, field ordering, or encoding may shift.

### 6.3. Which fields must signatures cover?

If routing or tenant fields sit in headers outside the signing input, attackers can swap metadata while preserving a valid payload signature. Signing contracts should cover every field influencing security decisions, or consumers must pull those fields independently from verified sources.

Document:

- Algorithm version.
- Key ID and key selection rules.
- Covered headers.
- Ordering and canonicalization rules.
- Timestamps and nonces/event IDs.
- Key rotation procedures.
- Behavior when signatures are missing or invalid.

### 6.4. Replay protection

Valid signatures do not prevent messages from being replayed. Enforce timestamp windows, nonces, or unique event IDs paired with processed-state storage. Deduplication windows must span retry horizons and broker delivery semantics.

## 7. Routing headers and tenant context

Headers can direct messages to queues, topics, partitions, consumers, or tenants. This is high-risk because misrouting causes cross-tenant access or misdirected data.

### 7.1. Routing keys and destinations

Prevent clients from picking internal queues/topics or arbitrary routing keys when doing so bypasses policies. Resolve allowed destinations server-side from event type and verified identity.

For example, a request creating `invoice.created` must not be allowed to set `routing-key: admin.events`. Producers must be restricted by broker ACLs, and services must assign routing per validated business rules.

### 7.2. Tenant IDs

A `tenant-id` header can assist partitioning or filtering, yet it does not prove authorization. Servers must:

- Derive the tenant from verified identity or record ownership.
- Verify the producer is permitted to emit events for that tenant.
- Bind tenant context into signed content or trusted internal contexts.
- Re-verify tenant ownership at the consumer before accessing data.
- Never use tenant headers as sole authorization proof.

### 7.3. Partition keys

Partition keys influence ordering, locality, and load balancing. Unbounded client control lets callers skew partitions, disrupt balance, or create hot partitions.

Assign partition keys server-side from verified IDs; cap size and cardinality; monitor distribution; and enforce per-producer quotas.

### 7.4. Reply-to and callback destinations

`Reply-To` headers or callback URLs can cause consumers to send data to sender-chosen targets, creating SSRF or data exfiltration paths.

Never transmit sensitive data to arbitrary destinations. Use registered destination registries, allowlist hosts and schemes, verify ownership, restrict redirects, check resolved IPs, and apply egress policies.

## 8. Content-Type, encoding, and schema headers

Content headers guide parsers and payload interpretation.

### 8.1. Content-Type

Never trust client-declared `Content-Type` blindly. Verify actual formats, schemas, and payload bounds. Avoid selecting dangerous parsers solely from spoofable headers.

If an endpoint expects JSON, allowlist `application/json` and reject unsupported types. For files or binaries, verify magic bytes, structure, and appropriate decompression bounds.

### 8.2. Content-Encoding

Compression cuts bandwidth yet creates decompression-bomb and resource-exhaustion risks. Cap decompressed sizes, compression ratios, CPU duration, and nested encoding layers. Accept only supported encodings.

### 8.3. Schema IDs and versions

Schema IDs or versions in headers help consumers select parsing schemas. If consumers trust arbitrary schema IDs, attackers can force wrong schemas, trigger legacy code paths, or probe out-of-scope registry schemas.

Controls:

- Allowlist schema registries and subjects.
- Bind schema IDs to topics/event types.
- Enforce compatibility and version policies.
- Never fetch schemas from arbitrary header URLs.
- Validate payloads against schemas after authenticating provenance.
- Define policies for unknown or revoked schemas.

### 8.4. Content-Type confusion

If a gateway trusts one `Content-Type` while the backend performs format sniffing, identical payloads can be handled inconsistently. Define explicit parsers, prevent unintended content sniffing, and preserve consistent semantics across hops.

## 9. Timestamps, expiry, priority, and retry metadata

Headers controlling lifetimes and scheduling can be abused to replay, delay, or overload processing.

### 9.1. Timestamps and clock skew

Producer-sent timestamps do not prove true wall-clock occurrence. When verifying signatures or stopping replays, specify clock sources, timezones, formats, and skew windows.

Never let client-controlled timestamps decide authorization or bypass expiry checks. In message brokers, distinguish producer-declared event time from broker append or receive time.

### 9.2. Expiration and TTL

TTL/expiration headers can drop or expire messages. Prevent senders from setting excessive TTLs on sensitive data or ultra-short TTLs to skip workflows. Enforce bounds per message type and business rules.

### 9.3. Priority

Priority fields affect processing order and resources. If all producers can claim high priority, queues can starve. Grant elevated priority privileges only to approved producers or event types.

### 9.4. Retry counts and dead-letter metadata

Never trust sender-asserted retry counts when brokers provide reliable delivery counts. Rely on broker metadata or server-side state. Cap retries, backoff, and dead-letter policies to prevent infinite message loops.

## 10. Trace context and correlation metadata

Trace IDs and correlation IDs trace messages across services. They can also leak information or pollute observability if misused.

### 10.1. Traceparent and tracestate

Distributed tracing uses W3C Trace Context fields like `traceparent` and `tracestate`. These propagate observability context, not credentials or authorization proof.

Never grant permissions or infer tenants from trace IDs. Validate format, length, and field counts; avoid trusting client baggage for security decisions.

### 10.2. Baggage and PII

Baggage can propagate across numerous services and exporters. Never store emails, access tokens, customer data, session IDs, or sensitive values inside baggage. Cap sizes, allowed keys, and hop counts.

### 10.3. Correlation IDs

Correlation IDs link requests and events, yet clients can supply them. When indexing logs, never treat them as access keys. Mint fresh internal IDs and retain external correlation IDs strictly as untrusted metadata.

## 11. Headers in message brokers

Brokers enforce connection authentication, per-topic/queue ACLs, and transport metadata. However, a producer's publish permission does not make every embedded application header trustworthy.

### 11.1. Producer identity and broker ACLs

- Authenticate producers with dedicated identities.
- Scope publish permissions by topic/queue.
- Separate publish and consume rights.
- Never share credentials across multiple services.
- Audit producer identities in broker logs.
- Prevent external clients from publishing directly to internal topics unless needed.

### 11.2. Header size and count

Cap total header bytes, field counts, key/value lengths, and encodings. Oversized headers inflate memory, network, and log costs; repeated headers create parser ambiguity.

### 11.3. Header filtering

Brokers or gateways can allowlist permitted headers and drop others. Apply allowlists for metadata crossing trust domains. Never forward extraneous headers to consumers or downstream services.

### 11.4. Consumer validation

Consumers must verify:

- Producer or source identity.
- Event type and schema.
- Tenant and resource scope.
- Message ID and replay status.
- Timestamp and expiration.
- Content type and encoding.
- Header sizes and valid values.
- Permission to execute the requested action.

Broker ACLs do not substitute for consumer authorization. Even a legitimate producer can emit off-purpose payloads or headers if applications fail to validate.

## 12. HTTP proxies and header forwarding

Reverse proxies and load balancers routinely inject or edit headers forwarding client details. If backends trust headers from uncontrolled sources, attackers can spoof IPs, schemes, hosts, or identities.

### 12.1. X-Forwarded-For and Forwarded

These headers carry client addresses across proxies. Never blindly trust the first or last entry. Configure trusted proxy lists and extract only hops recorded by trusted proxies.

Never rely on client-supplied `X-Forwarded-For` as identity proof or sole authorization basis. Rely on network policies, authentication, and configured proxy chains.

### 12.2. X-Forwarded-Host and X-Forwarded-Proto

These fields alter generated URLs, redirects, callbacks, and cookie security. Without host/proto validation, attackers can poison password-reset links, trigger wrong redirects, or forge callbacks to unintended domains.

Use configured canonical public hosts or allowlists; trust only identified proxies; never build security links from arbitrary `Host` headers.

### 12.3. Internal headers

Strip headers like `X-Authenticated-User`, `X-Internal-Role`, or `X-Original-Tenant` from external requests and mint them fresh at the gateway post-authentication. Backends must trust them only on authenticated gateway links with zero bypass paths.

### 12.4. Hop-by-hop headers

HTTP defines hop-by-hop headers scoped to single connections that should not be forwarded verbatim through proxies. Proxies must process `Connection` and related fields per protocol specs. Misconfiguration causes leaks, broken semantics, or parser errors.

## 13. Header leakage and privacy

Headers frequently end up in access logs, broker logs, traces, error reports, and analytics. Some headers contain credentials or sensitive metadata.

Never log verbatim:

- `Authorization`, `Cookie`, and `Set-Cookie`.
- Webhook signatures or secret-derived tokens.
- Signed URLs and query tokens.
- API keys and session credentials.
- PII inside baggage or custom metadata.
- Internal hostnames, tenant IDs, or routing metadata unless required.

Apply allowlist-based log redaction. Set retention and access controls on broker metadata and traces. Stripped headers still need sufficient audit metadata for investigations—such as key ID, verification outcome, and message ID.

## 14. Header limits and resource exhaustion

Headers represent sender-influenced size and count inputs. Without bounds, messages can exhaust memory, slow parsers, or flood logs.

### 14.1. Limits to enforce

- Total header bytes per message/request.
- Header field counts.
- Key and value lengths.
- Repeated value counts.
- Trace baggage sizes.
- Custom attribute sizes.
- Retry counts and dead-letter chain depths.
- Parsing and processing timeouts.

Limits must align across gateways, brokers, and consumers. If gateways accept larger headers than backends, errors or processing discrepancies emerge.

### 14.2. Backpressure and rate limits

Rate-limit messages by producer identity, tenant, and event type. Enforce quotas, queue depth alerts, consumer concurrency caps, and backpressure. Never let sender-set priority or routing keys bypass quotas.

## 15. Header inventory

Inventories document which headers the system uses, who creates them, who trusts them, and which decisions they drive.

### 15.1. Fields to include

| Field | Purpose |
|---|---|
| Header name | Field name |
| Protocol | HTTP, webhook, AMQP, Kafka, email, or event envelope |
| Producer | Component capable of emitting it |
| Consumer | Component reading or acting on it |
| Trust level | Untrusted, verified transport, trusted internal, or derived |
| Purpose | Authentication, routing, content, lifecycle, tracing |
| Validation | Schema, allowlist, signature, or canonicalization |
| Mutability | Whether proxies/brokers may alter it |
| Propagation | Hops permitted to forward it |
| Sensitive data | Credentials, PII, or internal metadata |
| Logging policy | Redaction and retention |
| Size limit | Maximum length and count |
| Failure behavior | Reject, ignore, default, or quarantine |
| Owner | Responsible team |
| Last reviewed | Review date |

### 15.2. Example header contract

~~~yaml
message_type: invoice.created
headers:
  message-id:
    source: producer
    trust: untrusted_until_deduplicated
    required: true
    max_length: 128
  content-type:
    source: producer
    allowed:
      - application/json
  schema-version:
    source: producer
    allowed:
      - "3"
  tenant-id:
    source: verified_identity_context
    trust: trusted_internal
    mutable_by_client: false
  traceparent:
    source: external_or_internal
    trust: observability_only
    max_length: 256
  signature:
    source: webhook_provider
    validation: hmac_over_raw_body_and_timestamp
    required: true
~~~

This is a conceptual contract example. Actual field names and syntax must match the specific protocol, provider, and libraries used.

### 15.3. Header allowlists

Define accepted headers per endpoint or message type. Unsupported fields should be rejected or dropped per explicit policy; never allow custom headers to silently turn into configuration or control directives.

## 16. Secure header design workflow

### Step 1: Define protocol and contract

Specify HTTP, webhook, broker, or email; list required/optional headers, types, lengths, and semantics.

### Step 2: Identify origins and trust boundaries

For every header, identify the producer, proxy, broker, consumer, and components capable of modifying values.

### Step 3: Classify by purpose

Distinguish identity, routing, content, lifecycle, tracing, and application metadata. Never overload one field across unrelated security roles.

### Step 4: Validate and canonicalize

Use standard parsers, reject duplicate/invalid values per contract, verify signatures over exact byte sequences, and normalize once at the trust boundary.

### Step 5: Enforce authorization

Derive principals and tenants from verified identities. Confirm consumers hold rights to handle messages and destinations are permitted.

### Step 6: Bound and redact

Apply size/count caps, strip headers not meant to propagate, and redact credentials or PII from logs.

### Step 7: End-to-end testing

Test across live proxies, gateways, brokers, middleware, and consumers rather than testing parsers only in isolated unit tests.

### Step 8: Audit and contract changes

Version schemas/header contracts, track producers and consumers, and maintain migration and rollback plans on updates.

## 17. Message header security testing

Test only approved endpoints, brokers, producers, and consumers. Use message fixtures and test tenants; avoid sending malicious payloads into production systems without an approved plan.

### 17.1. Test matrix

| Category | Scenario | Expected result |
|---|---|---|
| Identity spoofing | Client sets `X-Authenticated-User` or role | Gateway strips/overwrites; backend rejects client value |
| Tenant spoofing | Producer sets another tenant ID | Consumer verifies and rejects |
| Duplicate headers | Repeated `Authorization` or `Content-Length` | Rejected or handled consistently per contract |
| Case variation | Mixed-case header names | Semantics remain consistent |
| CR/LF injection | Value contains newlines/control chars | Request/message rejected |
| Header size | Oversized headers | Rejected before heavy resource consumption |
| Content-Type | Declared header mismatches payload | Validation fails |
| Content-Encoding | Compression bomb or unsupported encoding | Bounded/rejected |
| Schema ID | Out-of-allowlist schema | Consumer rejects or quarantines |
| Signature | Invalid HMAC/signature | Payload not processed |
| Replay | Resending processed event | Deduplication prevents duplicate side effects |
| Timestamp | Out-of-window timestamp | Rejected per policy |
| Routing | Producer tries ungranted topic/queue | Blocked by broker ACL or app policy |
| Reply-To | Unauthorized destination | No callback sent there |
| Proxy forwarding | Client spoofs `X-Forwarded-For`/`Host` | Only trusted proxy hops honored |
| Trace baggage | Baggage carries PII or tokens | Filtered/redacted |
| Logging | `Authorization`/signature in logs | Credentials masked |
| Retry metadata | Sender spoofs retry count or priority | Consumer uses broker metadata/policy |
| Propagation | Unauthorized header crosses trust boundary | Stripped |
| Compatibility | Mismatched producer/consumer versions | Explicit contract rejection; no unsafe fallback |

### 17.2. Testing proxies and backends

Send fixtures through the exact proxy/gateway/backend chain. Compare how each hop interprets duplicate headers, whitespace, casing, `Content-Length`/`Transfer-Encoding`, and forwarded fields. Confirm requests are rejected uniformly rather than parsed differently at each layer.

### 17.3. Testing webhook signatures

Construct a valid test request, then mutate body, timestamp, signature, key ID, and event ID. Only valid, in-window, unprocessed requests may succeed.

### 17.4. Testing brokers

Use distinct producer identities to test publish ACLs, header allowlists, tenant contexts, message sizes, and consumer authorization. Confirm broker retries, dead-lettering, and duplicate deliveries never bypass idempotency.

## 18. Monitoring and incident response

### 18.1. Anomalous signals

- Rising rates of invalid or duplicate headers.
- Producers emitting new out-of-contract headers.
- Messages carrying tenant or routing keys mismatched with identity.
- Spikes in signature failures or replays.
- Unusual spikes in header sizes or baggage.
- Producers attempting to send to ungranted topics/queues.
- Discrepancies between proxies and backends on host, source IP, or content length.
- Credentials appearing in logs or traces.
- Consumers receiving out-of-allowlist schema IDs or content types.
- Anomalous priority, retry, or TTL values.

### 18.2. When header tampering is suspected

1. Identify message ID, producer identity, topic/queue, and consumer.
2. Preserve raw messages or requests per evidence handling without logging extra secrets.
3. Determine which hop created, modified, or forwarded the header.
4. Compare header values across gateway, broker, and consumer.
5. Verify signatures, timestamps, issuers, audiences, and replay state.
6. Identify affected routing, tenants, or actions.
7. Block compromised producers or credentials.
8. Isolate affected messages in quarantine/dead-letter queues where appropriate.
9. Revoke or rotate keys if signing secrets were exposed.
10. Patch header contracts, proxy normalization, or consumer validation.
11. Retest across the entire chain and review logs.
12. Update inventories and owners.

## 19. Common mistakes

- **Trusting client-sent identity headers:** lets callers spoof users or roles.
- **Using tenant headers as authorization:** opens cross-tenant access paths.
- **Authenticating only the broker connection:** legitimate producers can still send bad metadata.
- **Ignoring duplicate headers:** proxies and backends can interpret values differently.
- **Hand-rolling header parsers:** invites spec bugs and injection.
- **Signing payloads while omitting routing headers:** attackers swap destinations or tenants.
- **Skipping replay protection:** validly signed messages can be replayed.
- **Trusting `Content-Type` blindly:** parsers can handle unexpected formats.
- **Allowing arbitrary `Reply-To`:** consumers can exfiltrate data to attacker hosts.
- **Forwarding all headers:** leaks credentials or internal metadata across services.
- **Granting permissions via trace IDs:** turns observability metadata into flawed security controls.
- **Leaving header sizes unbounded:** invites resource exhaustion.
- **Logging `Authorization` or signed URLs:** leaks credentials.
- **Trusting client-sent `X-Forwarded-For`:** enables source spoofing.
- **Failing to version contracts:** producer updates break consumer parsing.

## 20. Design and operations checklist

Before promoting a message integration to production, verify:

- [ ] Every header has an explicit purpose, data type, owner, and origin.
- [ ] Trust levels are defined for every hop.
- [ ] Client-supplied identity/tenant headers are verified or overwritten at trust boundaries.
- [ ] Backends cannot be reached bypassing the gateway if they trust internal headers.
- [ ] Header allowlists are defined per endpoint or message type.
- [ ] Duplicate and invalid headers are handled consistently.
- [ ] CR/LF and invalid control characters are rejected.
- [ ] Standard parsers are used across every protocol.
- [ ] Signatures cover metadata influencing routing and authorization.
- [ ] Timestamps, nonces, or event IDs block replays.
- [ ] `Content-Type`, `Content-Encoding`, and schema IDs are validated.
- [ ] Routing keys, tenants, and `Reply-To` are not arbitrarily sender-chosen.
- [ ] Broker ACLs constrain producers and consumers per topic/queue.
- [ ] Header sizes, counts, and value lengths are capped.
- [ ] Trace baggage excludes PII and credentials.
- [ ] `Authorization`, `Cookie`, signatures, and signed URLs are redacted from logs.
- [ ] Proxy forwarding trusts only explicitly configured hops.
- [ ] Contracts are versioned with migration plans.
- [ ] End-to-end tests cover proxies, brokers, and consumers.
- [ ] Audits and response procedures exist for header tampering.

## 21. Practical example: `invoice.created` webhook

Suppose a system receives `invoice.created` webhooks from a payment provider. The provider sends HTTP requests with JSON payloads and headers for message ID, timestamp, signature, and content type.

### 21.1. Header contract

| Header | Purpose | Handling |
|---|---|---|
| `Content-Type` | Payload format | Accept `application/json` only |
| `X-Provider-Event-Id` | Deduplication | Validate format and persist dedupe state |
| `X-Provider-Timestamp` | Anti-replay | Validate format and time window |
| `X-Provider-Signature` | Origin verification | Verify over raw body and timestamp |
| `traceparent` | Correlation | Observability only |

Tenant ID and account mappings resolve from verified integration configs or signed provider data; never derive tenants from arbitrary headers.

### 21.2. Request processing

1. Edge accepts HTTPS only and caps request size.
2. Gateway strips any client-supplied internal identity headers.
3. Webhook service reads raw body and validates `Content-Type`.
4. Service verifies signature, timestamp, and key ID.
5. Service checks whether the event ID was already processed.
6. Service maps the provider account to the internal tenant.
7. Payload is parsed against the approved schema.
8. Event publishes to an internal topic via a dedicated producer identity.
9. Consumer verifies producer context, event type, tenant, and schema before updating data.
10. Audits log verification outcome and event ID without raw secrets or signatures.

### 21.3. Testing

- Modifying the body while retaining the old signature must be rejected.
- Overly old or far-future timestamps must be rejected.
- Previously processed event IDs must trigger zero repeated side effects.
- Spoofed tenant headers must not alter tenant mapping.
- Unsupported `Content-Type` values must be rejected.
- Clients cannot send `X-Authenticated-User` to spoof identity.
- Producers cannot publish to out-of-ACL topics.
- `traceparent` must never drive authorization decisions.

This example demonstrates that headers must be verified according to their role. Signatures attest authenticity of signed content; event IDs block replays; tenant mappings come from trusted identities and configurations; and trace contexts serve observability exclusively.

## 22. Self-check

1. Why are message headers treated as untrusted input?
2. Under what conditions do gateway-added headers become trustworthy?
3. How can duplicate headers cause processing discrepancies between proxies and backends?
4. Why is signing the payload alone insufficient if routing headers remain unprotected?
5. What is needed alongside webhook signatures to prevent replays?
6. Why should tenant IDs and `Reply-To` never be trusted directly?
7. How can `Content-Type` and schema IDs affect parsers?
8. What are the roles of `traceparent` and baggage, and what must they never be used for?
9. Which headers must be redacted from logs?

Message headers can steer authentication, routing, parsers, retries, and observability, making them a direct part of the integration attack surface. Secure design identifies origin and trust levels per field; normalizes and validates consistently; signs critical metadata; blocks replays; restricts routing and sizes; filters headers across trust boundaries; and redacts sensitive data. Header contracts, inventories, and end-to-end testing catch discrepancies early in how proxies, brokers, and consumers interpret identical messages.
