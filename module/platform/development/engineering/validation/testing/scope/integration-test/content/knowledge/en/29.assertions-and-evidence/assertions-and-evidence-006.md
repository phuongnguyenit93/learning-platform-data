# Attaching Redacted Requests, Responses, or Messages

An integration test creates an order over HTTP, writes to PostgreSQL, and emits an `OrderCreated` event to Kafka. In CI, the test fails because the response returns `409` instead of `201`. To find the root cause, the team enables full logging of requests, responses, and Kafka messages. The artifact reveals why the transaction was rejected, yet simultaneously leaks `Authorization: Bearer ...`, buyer email, shipping address, session cookie, and payment notes. A minor business-logic failure turns into a data exposure incident across a widely accessible CI system.

The lesson **"Attaching Redacted Requests, Responses, or Messages"** belongs to the **Assertions and Evidence** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. Within integration testing, the goal is to verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and CI data isolation. When tests fail, evidence must **explain why the assertion failed** without becoming a channel that leaks secrets or personal data.

**Learning objectives:**

- Distinguish **assertion**, **observation**, **evidence**, **test artifact**, **diagnostic log**, and **source of truth**.
- Collect requests/responses/messages with business context, correlation ID, HTTP status, message key, topic, partition, and observation timestamp.
- Classify secrets, tokens, cookies, PII, payment/card data, identifiers, and binary payloads; apply **data minimization** and **allowlist projection** before saving.
- Build a `capture → sanitize → validate → attach` pipeline ensuring raw payloads are never written to poorly protected channels.
- Write JUnit/Spring MVC/WebTestClient tests where assertions inspect **real in-memory data** while diagnostics retain only **redacted** views.
- Structure evidence for Kafka/RabbitMQ, databases, external HTTP stubs, Redis/object storage, and Testcontainers logs.
- Prevent leaks via nested JSON, query strings, stack traces, binary multiparts, Base64/JWTs, filenames, screenshots, or exception messages.
- Design masking tests with canary secrets verifying zero data leaks while retaining enough clues to debug.
- Govern CI artifacts: access permissions, size caps, retention windows, deletion/revocation, and alerting when collection fails.
- Distinguish tests that received a response/ack from tests that proved side effects **committed**.

## 1. Running Scenario: An `OrderCreated` Failure Hard to Investigate

Suppose the `ordering-api` service follows this flow:

```mermaid
sequenceDiagram
    participant T as JUnit integration test
    participant API as Ordering API
    participant DB as PostgreSQL
    participant RELAY as Outbox relay
    participant K as Kafka
    T->>API: POST /orders (JSON + bearer token)
    API->>DB: INSERT order + outbox in transaction
    DB-->>API: Commit / rollback
    API-->>T: HTTP response
    RELAY->>DB: Poll committed outbox
    RELAY->>K: Publish OrderCreated
    K-->>T: Test consumer receives message
    T->>DB: Assert committed order/outbox
    Note over T,K: Evidence must be sanitized before persisted
```

When the test fails, we need to answer:

- Did the request hit the right endpoint, tenant, and business operation?
- Which HTTP status, content type, and error code did the server return?
- Did the order and outbox **commit**?
- Was the event published, or does only a durable outbox intent exist?
- Which message did the Kafka consumer receive, on which topic/partition/offset?
- Which correlation ID links the boundaries?
- Was there a real retry, timeout, duplicate delivery, or conflict?

A raw body answers some of these while leaking everything. Conversely, a "test failed" log line gives too little to diagnose. The task is designing **minimal, protected, semantically accurate evidence**.

### 1.1. A Good Failure Report

```text
scenarioId  = it-2d7c (test-owned alias)
testId      = CreateOrderIT.publishesEventAfterCommit
method      = POST
path        = /api/v1/orders
requestId   = req-7f20 (validated correlation alias)
status      = 409
errorCode   = ORDER_VERSION_CONFLICT
contentType = application/problem+json
itemCount   = 3
amountBand  = 10k..100k minor units
dbOrderRows = 0
outboxRows  = 0
kafkaEvents = 0
attempt     = 1
evidence    = sanitized
```

These values are **illustrative**, not real output from a test run. No tokens, emails, shipping addresses, or user-supplied notes appear. The report preserves the violated invariant and the signals required for debugging.

## 2. Assertions and Evidence Are Not the Same Thing

| Component | Role | Example |
|---|---|---|
| **Assertion** | Decides pass/fail per contract | `assertThat(status).isEqualTo(201)` |
| **Observation** | What the test saw at a boundary | HTTP response `409` |
| **Evidence** | Data explaining what the assertion saw | Sanitized error code, response time |
| **Artifact** | File/object preserving evidence post-test | `evidence.json`, sanitized logs |
| **Source of truth** | System determining real business outcome | Committed PostgreSQL row |
| **Correlation** | Links observations within a scenario | Run/test request ID |
| **Redaction** | Removes/masks info not meant to be exposed | `Authorization: [REDACTED]` |
| **Pseudonymization** | Replaces linkable IDs with aliases/keyed digests | `user#A` |
| **Minimization** | Avoids collecting data unnecessary for the goal | Item count only |
| **Retention** | Rules for storing/deleting artifacts | Expires per CI policy |

**Evidence does not replace assertions.** A JSON file containing a request body does not prove the order committed; a `201` response does not prove an event reached downstream consumers. Tests need assertions at the right transaction/broker boundaries, and then decide **which slice of observations may be attached**.

### 2.1. Do Not Turn Evidence into an Untrustworthy Oracle

If a log records `outboxRows=1` from a query executed **before commit**, it cannot support concluding the outbox is durable. When reporting evidence, state timing and observation type:

```text
outboxIntentPersisted = true (committed DB read)
eventPublished        = unknown (producer future timed out)
consumerApplied       = false (processed-event ledger)
```

Never collapse those three stages into `eventSent=true`.

## 3. Where Raw Data Leaks in Integration Tests

| Channel | Risk | Must protect |
|---|---|---|
| HTTP request | Bearer tokens, cookies, emails, JSON fields | Headers, query, body |
| HTTP response | Profiles, accounts, payment details | Both error and success payloads |
| Kafka/RabbitMQ message | PII, business IDs, credentials in headers | Key, value, headers, metadata |
| Testcontainers logs | Driver URLs, connection credentials, payload logs | Container log consumers |
| PostgreSQL SQL logs | SQL bind parameters, raw query literals | SQL text, parameter logging |
| WireMock/mock server | Recorded raw requests, headers/bodies | Request journal, diff output |
| Assertion failure | `expected`/`actual` dumping entire DTOs | Custom assertions/messages |
| Stack trace | Exception messages embedding secrets/bodies | Sanitized diagnostics |
| CI console/stdout | All test and build output | Redacting log pipeline |
| Attachments | JSON, XML, screenshots, HAR, PCAP | Artifact creation/upload |
| Report dashboards | Failure summaries, labels, test names | Metadata classification |
| Multipart/file upload | Filenames, document contents, image EXIF | Binary/file metadata |
| Metrics/traces | High-cardinality labels, exception attributes | Attribute allowlist |
| Dead-letter queue | Raw event carrying failed payload | DLQ ACL/retention/redaction |
| Test snapshot/golden file | Personal data committed into repo | Synthetic data and reviews |

**Common mistake:** the sanitizer scrubs only file attachments, while the test framework already printed raw DTOs in assertion messages, HTTP client debug logs, or stack traces before the sanitizer ran. Examine the entire **data path**, not just a final string-replacement step.

## 4. Data Classification and Appropriate Disclosure Levels

| Data | Examples | Appropriate evidence pattern |
|---|---|---|
| **Secret/token** | Bearer JWT, API key, password, session cookie | Omit value; record `present=true` |
| **Connection credentials** | JDBC URL with user/pass, SASL config | Mask or use service alias only |
| **Direct PII** | Email, phone, address, citizen ID | Field presence, type, length band |
| **Financial/regulated** | Card number, CVV, bank account | Do not record; schema/status only |
| **Free text** | Notes, descriptions, user-supplied text | Do not record raw; content length at most |
| **Business identifiers** | Tenant ID, customer ID, order ID | Scenario alias or controlled HMAC |
| **Operational metadata** | HTTP status, sanitized method/path | Keep if not user-controlled |
| **Schema metadata** | Content type, field set, message type | Allowlist and validate/truncate |
| **Timing** | Duration, retry count, commit timestamp | Keep when non-sensitive |
| **Source text/binary** | PDF, image, multipart attachment | Size, media family, digest if permitted |
| **Sensitive derived info** | Account balance, health status, fraud flag | Classify by domain, never assume safe |

Never assume "test data" is harmless by default. An integration test could accidentally point at staging with real data, receive a provider sandbox response containing emails, or upload a real user file as a fixture. **Do not collect raw payloads by default**; allow raw synthetic data only in controlled environments under an explicit policy.

### 4.1. Hashing Does Not Equal Anonymization

`SHA-256(email)` is not reliable anonymization for small or guessable input spaces: an attacker can hash common emails and match digests. When you need to correlate a subject across events, use **HMAC with a managed secret key** and proper scope/rotation, keeping in mind the output remains pseudonymous data requiring protection. Within a single test, a short scenario alias like `customer-A` carries far less risk.

## 5. Secure Evidence Architecture: capture → project → attach

```mermaid
flowchart TD
    SRC["HTTP / message / DB observation"] --> MEM["Ephemeral in-memory observation"]
    MEM --> CL{"Field classification known?"}
    CL -- No --> DROP["Drop / mark omitted"]
    CL -- Yes --> SAFE["Allowlisted typed projection"]
    SAFE --> LIMIT["Bound lengths, sanitize text, normalize IDs"]
    LIMIT --> VERIFY["Validate no forbidden markers, schema and size"]
    VERIFY -- Pass --> STORE["Write failure artifact with restricted access"]
    VERIFY -- Fail --> CLOSED["Fail closed: no raw upload"]
    STORE --> TTL["Retention + deletion"]
    MEM -. Forbidden .-> RAW["Raw console / global logger / CI artifact"]
```

**Principle:** Build evidence as a **typed, safe projection** directly from in-memory observations, rather than serializing raw requests and trying to scrub sensitive strings afterward. Whenever unsure whether a field is safe, drop it.

### 5.1. Schema-Backed Evidence Record

```json
{
  "schemaVersion": "http-evidence-v1",
  "scenarioAlias": "scenario-7",
  "boundary": "ordering-api",
  "direction": "response",
  "http": {
    "method": "POST",
    "routeTemplate": "/api/v1/orders",
    "status": 409,
    "contentType": "application/problem+json",
    "durationMs": 87
  },
  "payload": {
    "fieldNames": ["type", "code", "message"],
    "errorCode": "ORDER_VERSION_CONFLICT",
    "messagePresent": true,
    "rawBodyOmitted": true
  },
  "sanitized": true
}
```

`messagePresent=true` is safer than recording raw `message`, as server error messages may accidentally embed emails, tokens, or request bodies. `routeTemplate` is safer than full URLs where path segments or query strings carry user-controlled IDs or secrets. Every field entering evidence needs a known source, type, and privacy classification.

### 5.2. When to Construct Evidence

- **Before assertions:** keep observations in memory if assertions inspect them; project safely only as needed.
- **On assertion failure:** attach safe projections of relevant boundaries.
- **On test pass:** generally keep only metrics/summaries; avoid writing every payload as an artifact.
- **On infrastructure failure before assertions:** at minimum record the stage/error category and connection alias; do not dump full raw exception stacks that might embed credentials.

If failure hooks run after teardown once HTTP mocks/test containers have closed, create **sanitized snapshots while observations are still available** and retain them in a per-test store. Keep snapshots small and free of indefinitely retained raw bytes.

## 6. Prefer Allowlist Projections Over Denylist String Replacement

A denylist sanitizer like:

```java
String safe = raw
    .replaceAll("password\":\"[^\"]+\"", "password\":\"***\"")
    .replaceAll("token\":\"[^\"]+\"", "token\":\"***\"");
```

is flawed: JSON escaping, arrays, nested objects, casing variations, URL encoding, renamed fields, Base64, cookies, and secrets inside `notes` slip straight through. Regex is not a full JSON parser; replacing strings after raw data hit the console is also too late.

### 6.1. Allowlists by Business Use Case

| Observation type | May retain | Must omit |
|---|---|---|
| Create order request | Method, route template, `itemCount`, currency, amount band | Auth headers, email, address, notes, full items |
| Error response | Status, stable error code, field names | Raw message/detail/stack trace |
| Kafka `OrderCreated` | Event type, schema version, partition, offset, `itemCount` | Customer contacts, raw payload, header credentials |
| SQL verification | Entity count, version, outcome, commit state | Full row values, bind params |
| File upload | Media family, size, SHA if policy permits | Filename/path, bytes, EXIF |
| External HTTP stub | Operation alias, HTTP status, latency, attempt | Request body, bearer key, response payload |

### 6.2. Choosing Redaction Granularity per Field

- **Omit:** exclude the value from artifacts; usually best for secrets.
- **Presence:** `authorizationPresent=true`, `emailPresent=true`.
- **Type/shape:** `bodyType=object`, `lineItemCount=4`.
- **Category/enum:** `currency=VND`, `errorCode=ORDER_CONFLICT` once validated.
- **Band:** `bodySizeBand=1..8KiB`; avoid overly granular values if sensitive.
- **Alias:** `tenant-A`, `order-17` owned by the test.
- **Controlled digest/HMAC:** only when correlation is required and privacy-reviewed.
- **`[REDACTED]`:** keep field name while stripping content entirely, omitting even the last 4 characters unless needed.

**There is no universal "mask except last 4 chars" rule for every token/ID.** Four trailing characters can still enable linking or leak info over small domains.

## 7. HTTP Requests: Sensitive Data Lives Outside the Body Too

An HTTP request can carry secrets in:

```text
POST /api/v1/orders?coupon=REDACT&userEmail=REDACT
Authorization: Bearer REDACT
Cookie: SESSION=REDACT
X-Api-Key: REDACT
X-Correlation-ID: req-07
Content-Type: application/json

{
  "customerEmail": "REDACT",
  "deliveryAddress": "REDACT",
  "items": [{"sku":"SKU-1","quantity":2}],
  "notes": "REDACT"
}
```

**Note:** even `X-Correlation-ID` and `User-Agent` can be client-controlled. Validate length/characters and map to a test-owned alias before recording; never assume a header is safe merely because its name sounds operational.

### 7.1. Use Route Templates Instead of Full URLs

`POST /api/v1/orders/{id}` is a route template; `POST /api/v1/orders/user-123?token=...` is a raw URL. Artifacts should record the route template or operation ID `create-order`, never raw `URI.toString()`. Watch especially for query params like `access_token`, `api_key`, `email`, `session`, `redirect_uri`, and unknown keys.

### 7.2. Query Parameters Can Repeat

`?tag=a&tag=b`, empty values, URL-encoded keys, and duplicate keys trip up naive single-value map sanitizers. If you only need parameter count, keep `queryParameterCount`. If field names matter, allowlist **parsed/canonicalized names** and cap list length; never retain raw values. Never pass raw `HttpServletRequest.getQueryString()` into assertion messages.

## 8. HTTP Responses: Error Bodies Are Especially Risky

Server error responses may contain:

- `detail` produced by JDBC/provider exceptions, embedding database URLs or SQL parameters.
- `message` echoing original inputs (email, address).
- `debugTrace`/`stackTrace` if debug profiles are enabled.
- JWTs/tokens in diagnostic echo headers.
- HTML error pages reflecting user input.
- Response cookies and `Set-Cookie`.
- Rate-limit metadata or correlation headers supplied by untrusted upstreams.

In evidence, favor **HTTP status**, **content type**, **stable machine-readable error code**, **field path**, and **elapsed time**. Never store raw `ProblemDetail.detail` or `ResponseEntity.toString()` without classification. If a response fails JSON parsing, record `bodyParseStatus=INVALID_JSON` with size/type rather than dumping raw bytes.

## 9. Java: Build Typed Safe Projections Instead of Serializing Full DTOs

Instead of saving raw `HttpServletRequest` or `MvcResult.getResponse().getContentAsString()`, construct a DTO holding only safe fields. Example response projector for `CreateOrder`:

```java
record SafeHttpEvidence(
    String operation,
    int status,
    String errorCode,
    String mediaFamily,
    int responseBytes,
    boolean bodyOmitted
) {}

final class HttpEvidenceProjector {

    private static final Pattern SAFE_CODE =
        Pattern.compile("[A-Z][A-Z0-9_]{0,47}");

    private final ObjectMapper mapper;

    HttpEvidenceProjector(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    SafeHttpEvidence fromResponse(
            int status,
            String contentType,
            byte[] rawBody) {

        String code = "UNAVAILABLE";
        String media = safeMediaFamily(contentType);

        if ("json".equals(media) && rawBody.length <= 65536) {
            try {
                JsonNode tree = mapper.readTree(rawBody);
                JsonNode candidate = tree.path("code");

                if (candidate.isTextual()) {
                    String value = candidate.textValue();
                    code = SAFE_CODE.matcher(value).matches()
                        ? value : "UNCLASSIFIED";
                }
            } catch (JsonProcessingException ignored) {
                code = "INVALID_JSON";
            }
        }

        return new SafeHttpEvidence(
            "create-order",
            status,
            code,
            media,
            rawBody.length,
            true
        );
    }

    private static String safeMediaFamily(String raw) {
        if (raw == null) return "absent";

        String value = raw.toLowerCase(Locale.ROOT);

        if (value.startsWith("application/json")
                || value.startsWith("application/problem+json")) {
            return "json";
        }
        if (value.startsWith("text/")) {
            return "text";
        }
        if (value.startsWith("application/octet-stream")) {
            return "binary";
        }
        return "other";
    }
}
```

**Key point:** the method reads raw bytes **in memory** and returns only a fixed 6-field DTO. It puts no raw body into the DTO and suppresses parser exception messages. `errorCode` is restricted by character set and length, preventing the server from stuffing emails/JWTs or control characters into `code`. `responseBytes` is quantitative, yet still warrants privacy review if response size itself reveals sensitive domain facts.

This is an educational example needing imports and real handling for media types like `application/vnd.acme+json`; do not assume `startsWith("text/")` accurately handles every parsed Content-Type. You can use Spring `MediaType.parseMediaType`, catch parse errors, and map into **predefined groups**, avoiding raw user-controlled strings.

### 9.1. Do Not Log Truncated Raw Secrets

```java
// Anti-pattern: even a token prefix is sensitive data.
String tokenHint = token.substring(0, 8);

// Preferred:
boolean authorizationPresent = headers.containsKey(
    HttpHeaders.AUTHORIZATION
);
```

Even `authorizationPresent` metadata should only be logged when investigating auth failures. Never keep `Authorization` substrings, partial JWTs, Base64 fragments, or request dumps in public CI artifacts.

### 9.2. Body Parse Failures Must Not Trigger Raw Dumps

```java
try {
    mapper.readTree(responseBytes);
} catch (JsonProcessingException e) {
    // Do not log e.getOriginalMessage() by default:
    // parser errors sometimes embed fragments of raw input.
    evidence.record("bodyParseStatus", "INVALID_JSON");
}
```

If byte/line offsets are needed, store only **validated numeric positions**; never store `sourceRef` or JSON excerpts around the error in artifacts.

## 10. Nested JSON, Arrays, and Unknown Fields: Do Not Scrub by Key Name Alone

A JSON request can hide secrets in many shapes:

```json
{
  "customer": {
    "email": "private@example.invalid",
    "profile": {
      "contacts": [
        {"kind": "phone", "value": "+00-000-000"}
      ]
    }
  },
  "items": [
    {"sku": "SKU-1", "quantity": 2},
    {"sku": "SKU-2", "quantity": 1}
  ],
  "metadata": {
    "notes": "Authorization: Bearer secret-value",
    "customUnknownField": "sensitive"
  }
}
```

A naive `replace("email", "***")` misses `contacts[*].value`, `metadata.notes`, and unknown fields. Logging all JSON key names lets attackers smuggle PII inside dynamic map **field names**.

### 10.1. Project Only What Assertions Need

```java
record SafeOrderRequest(
    String operation,
    int itemCount,
    boolean hasCustomerContact,
    boolean hasFreeText,
    boolean rawPayloadOmitted
) {}

static SafeOrderRequest project(OrderRequest request) {
    return new SafeOrderRequest(
        "create-order",
        request.items().size(),
        request.customer() != null
            && request.customer().email() != null,
        request.notes() != null
            && !request.notes().isBlank(),
        true
    );
}
```

`OrderRequest` is an assumed domain DTO. The projection drops raw `customer.email`, `items[*].sku`, and `notes`; if `sku` is a non-sensitive product code in a domain, it can be added as a safe enum/category after classification review—never assume all SKUs are harmless.

### 10.2. No Generic Sanitizer Covers Every Unknown Schema

For unknown schemas, record only structural metadata:

```json
{
  "bodyKind": "json-object",
  "bodyByteCount": 1048,
  "arrayCountBand": "2-8",
  "schemaValid": false,
  "rawPayloadOmitted": true
}
```

Never log unknown fields by default. When schemas evolve, allowlists fail safe because new fields do not leak automatically into artifacts, at the cost of missing debug details for the new field. The fix is extending the **typed safe projection** and test policy—not turning on raw dumps in CI.

### 10.3. Sensitivity Is Not Limited to Known JSON Paths

`message`, `description`, `reason`, and `metadata` are free text; values can contain emails, credentials, or card numbers even when keys aren't denylisted. Path variables, dynamic query keys, event headers, and exception messages require the same classification discipline as payload bodies.

## 11. Headers and Cookies: Allowlists Must Check Both Names and Values

A safe header snapshot might look like:

```json
{
  "contentTypeFamily": "json",
  "hasAuthorizationHeader": true,
  "hasCookieHeader": true,
  "hasCorrelationId": true,
  "correlationAlias": "req-7f20",
  "rawHeaderValuesOmitted": true
}
```

**Never attach:** `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, `X-Api-Key`, signed URL headers, `Forwarded`, or any unclassified custom headers. `X-Request-ID`/`traceparent` may be retained after format/length validation, or better converted to a test-owned alias.

### 11.1. Presence-Based Header Projection Helper

```java
record SafeRequestHeaders(
    boolean authPresent,
    boolean cookiePresent,
    String contentTypeFamily
) {}

static SafeRequestHeaders projectHeaders(
        HttpHeaders headers) {

    String contentType = headers
        .getFirst(HttpHeaders.CONTENT_TYPE);

    return new SafeRequestHeaders(
        headers.containsKey(HttpHeaders.AUTHORIZATION),
        headers.containsKey(HttpHeaders.COOKIE),
        safeMediaFamily(contentType)
    );
}
```

`safeMediaFamily` from section 9 can be extracted as a shared utility. The helper never serializes `HttpHeaders` directly: `headers.toString()` can print secrets even if intended for debugging. Multi-valued headers must be parsed properly by the framework; never assume a header carries a single value.

### 11.2. Signed URLs and Redirect Headers

`Location`, `Referer`, `X-Original-URI`, or presigned object URLs can carry query signatures. Do not save full `Location` values just because status is 302; record `redirect=true` and `targetHostAlias` or an allowed route template. If hostnames themselves expose tenant/internal infrastructure, omit the hostname too.

## 12. Redaction and Pseudonymization: Stable Correlation Across Events

Sometimes you need to prove a subject across the request, DB row, and Kafka message is the same user without recording their original user ID or email:

```text
HTTP request:  customerAlias = customer-A
DB observation: customerAlias = customer-A
Kafka event:   customerAlias = customer-A
```

### 12.1. Within One Scenario, Use a Local In-Memory Alias Map

A test-owned `userId → customer-A` map in **memory** links boundaries and is then discarded. Never persist the raw-ID mapping to artifacts. Under concurrent tests, scope the map per scenario with proper thread-safety. Do not use `identityHashCode`, process hashes, or random thread order for aliases if replay requires stable aliases.

### 12.2. When HMAC Is Truly Needed

```java
static String shortPseudonym(
        SecretKey hmacKey,
        String scope,
        String originalId) {

    try {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);

        byte[] msg = (scope + "\u0000" + originalId)
            .getBytes(StandardCharsets.UTF_8);

        byte[] digest = mac.doFinal(msg);

        return "subject-" + HexFormat.of()
            .formatHex(digest, 0, 8);
    } catch (GeneralSecurityException e) {
        throw new IllegalStateException(
            "Pseudonymization unavailable"
        );
    }
}
```

Using Java 17+ `HexFormat`, this uses a **separately managed** HMAC key never saved in test artifacts. `scope + separator + originalId` must be unambiguously encoded; if `scope` can contain the separator, use length-prefixed fields. An 8-byte truncated HMAC has collision probability; never use this alias as a unique DB primary key or authorization ID. Where threat models demand strong unlinkability/rotation, design key scope and alias lifetime per policy.

**Emphasis:** an HMAC alias can still qualify as personal data in linkable contexts; never treat pseudonymization as magic that turns all logs public.

## 13. Binary, Multipart, and Object Storage Evidence

In file upload/download tests, easily overlooked leak sources include:

- `filename` containing real names, medical IDs, or full local paths.
- Multipart form fields holding tokens/emails.
- File bytes containing contracts, documents, images, OCR text, or malware samples.
- Image EXIF containing GPS/location/device details.
- PDF metadata containing author/title/email.
- Object keys or presigned URLs exposing tenant names and signatures.
- Response `Content-Disposition` echoing sensitive filenames.
- Base64 text dumps of files, which remain **decodable raw content**.

### 13.1. File Evidence Should Start from Minimal Metadata

```json
{
  "operation": "upload-document",
  "requestMediaFamily": "multipart",
  "partCount": 2,
  "fileSizeBand": "1-8MiB",
  "declaredMediaFamily": "pdf",
  "detectedMediaFamily": "pdf",
  "contentIntegrityChecked": true,
  "rawBytesOmitted": true,
  "fileNameOmitted": true,
  "presignedUrlOmitted": true
}
```

If checksums are needed to confirm upload/download identity, record digests **only when policy permits**. SHA-256 of common documents can be dictionary-matched; never assume binary file hashes are harmless. For secret-bearing files, check digests in memory assertions and attach only `digestMatch=true`.

### 13.2. Previews and Screenshots Are Not Safe by Default

Do not attach image thumbnails, PDF page previews, screenshots, or "cropped" HAR files without auditing metadata, headers, URLs, cookies, and hidden regions. Screenshots can capture avatars, emails, balances, and notifications outside the test panel. When genuinely needed, render a **test-only synthetic view** or apply verified blur/cropping and protect the artifact accordingly. Screenshots never substitute for metadata/DB state assertions.

## 14. Messaging: Message Envelopes Need Sanitization Too

A Kafka message has multiple layers:

```text
topic = ordering.events.v1
partition = 2
offset = 811
timestamp = 2026-12-12T02:00:00Z
key = customer-PRIVATE
headers = {traceparent, tenantId, Authorization?, custom...}
value = {
  eventId, eventType, schemaVersion,
  customerEmail, shippingAddress, paymentReference, ...
}
```

Even the message **key** can hold email, phone, or tenant ID, so avoid recording raw keys. Topic names can also embed tenant/company IDs in multi-tenant topologies.

### 14.1. Safe Kafka Evidence Model

```java
record SafeMessageEvidence(
    String topicAlias,
    int partition,
    long offset,
    String eventType,
    int schemaVersion,
    boolean keyPresent,
    boolean payloadOmitted
) {}

static SafeMessageEvidence project(
        ConsumerRecord<String, OrderEvent> record) {

    OrderEvent event = record.value();

    return new SafeMessageEvidence(
        "orders-events",
        record.partition(),
        record.offset(),
        safeEventType(event.type()),
        event.schemaVersion(),
        record.key() != null,
        true
    );
}
```

`OrderEvent` and `safeEventType` are domain-specific; allowlist enums such as `ORDER_CREATED`, `ORDER_CANCELLED`, and `UNKNOWN`. Validate `schemaVersion` bounds before serializing. Kafka offsets/partitions help debug ordering in **one specific broker log** yet vary across environments/replays; never treat them as business IDs. If the message value is null/tombstone, record `tombstone=true` without dereferencing `event.type()`.

### 14.2. RabbitMQ and DLQ

RabbitMQ evidence may need exchange aliases, routing key aliases, delivery tags, redelivered flags, allowlisted headers, and ack/nack outcomes. Dead-letter messages commonly hold the **raw failing payload**, so never enable full-message logging to debug them. Record sanitized error categories, event aliases, and retry/dead-letter states; raw DLQ payloads require ACLs and retention matching their sensitivity.

## 15. Database Evidence: Query Exact State, Surface Minimal Data

A test wants to prove HTTP `201` led to one committed order, outbox intent, and zero duplicate rows. DB query:

```sql
SELECT
    COUNT(*) AS row_count,
    COALESCE(SUM(total_minor), 0) AS total_minor
FROM orders
WHERE tenant_id = :test_tenant
  AND external_order_id = :test_order;
```

`tenant_id`/`external_order_id` are **test-owned parameters**; do not print them raw in failure messages. If `total_minor` is sensitive, log only `matchesExpected=true/false` or a band. Another query checks outbox `event_type` against allowlisted enums and publish/consume counts.

### 15.1. Do Not Dump SQL Bind Values or JPA Entities

`repository.findAll().toString()` can invoke entity `toString()` and print every field, including lazy relationships or token fields. Hibernate SQL parameter tracing prints emails/cookies/payloads into CI logs. Keep bind-value logging off by default; when SQL debugging is needed, keep query shape/operation aliases, timing, row counts, and SQLSTATE categories—not values.

### 15.2. Commit Evidence Needs the Right Transaction Boundary

```text
Response status          = 201
Order exists in DB       = true (new committed transaction)
Outbox intent count      = 1 (committed read)
Kafka published events   = 0 or unknown
Consumer applied events  = 0 or unknown
```

Never report `messageDelivered=true` just because an outbox row exists. In tests marked `@Transactional`, uncommitted seeded data may be invisible to workers, while queries inside the test transaction see uncommitted state. To prove durability, read from an independent transaction/connection after the business operation commits.

## 16. Stack Traces, Assertion Diffs, and Test Framework Logs

An assertion like:

```java
assertThat(actualResponse)
    .isEqualTo(expectedResponse);
```

can print entire DTOs on failure. If the DTO contains customer email, account token, or nested payments, secrets reach the console **before** attachment sanitizers run.

### 16.1. Replace Raw-Object Diffs with Targeted Assertions

```java
assertThat(actual.status())
    .as("HTTP status for scenario=%s", safeAlias)
    .isEqualTo(201);

assertThat(actual.errorCode())
    .as("Sanitized error code for scenario=%s", safeAlias)
    .isEqualTo("NONE");

assertThat(actual.customerEmail())
    .as("Customer email must not appear in public response")
    .isNull();
```

Assertions can compare raw values in memory while **keeping raw values out of failure messages**. For example, `assertThat(secret).isEqualTo(expectedSecret)` prints both secrets on failure; for secrets, use `assertThat(MessageDigest.isEqual(actualBytes, expectedBytes)).isTrue()` or boolean/property assertions with safe messages. `MessageDigest.isEqual` does not replace all cryptographic validation requirements; it simply avoids dumping bytes in assertion diffs.

### 16.2. Exceptions Can Carry Raw Payloads

`HttpClientErrorException` or `WebClientResponseException` expose body bytes, and `e.getMessage()` may embed status/body/URL. Log only `exceptionClass` or an allowlisted safe category, never raw `exception.toString()`, `getResponseBodyAsString()`, or `getCause().getMessage()` in public artifacts. Stack traces can embed URLs/SQL params via messages; if deep stacks are required, route them to restricted/redacted channels.

### 16.3. Do Not Treat CI Console Masking as Your Last Line of Defense

CI platforms mask registered secret strings verbatim, yet may **miss** values that were URL-encoded, Base64-encoded, split in half, hashed, or case-folded. Nor is every secret registered in the CI secret store. Designing code to "never log raw" is the primary defense; platform secret masking is defense in depth.

## 17. JUnit 5: Attach Safe Evidence Only When Tests Fail

A practical pattern records **safe snapshots** into a test-scoped collector, and a JUnit 5 `TestWatcher` writes an artifact when a test fails. The collector **must never accept raw request/response DTOs**, because a single caller passing a raw DTO breaks the policy.

### 17.1. Safe Observation Is a Constrained Structure

```java
enum EvidenceBoundary {
    HTTP_REQUEST, HTTP_RESPONSE,
    DATABASE, OUTBOX, BROKER_CONSUMER
}

record SafeObservation(
    EvidenceBoundary boundary,
    String operation,
    String outcome,
    int count
) {
    private static final Pattern SAFE_LABEL =
        Pattern.compile("[a-zA-Z][a-zA-Z0-9_-]{0,63}");

    SafeObservation {
        Objects.requireNonNull(boundary);

        if (!SAFE_LABEL.matcher(operation).matches()
                || !SAFE_LABEL.matcher(outcome).matches()) {
            throw new IllegalArgumentException(
                "Unsafe evidence label"
            );
        }
        if (count < 0) {
            throw new IllegalArgumentException(
                "Negative evidence count"
            );
        }
    }
}
```

Safeguard: `operation`/`outcome` must come from **predefined, low-cardinality names** such as `create-order`/`conflict`, never emails, raw URLs, or truncated tokens. Regex only filters characters/length; a secret could still match the regex. Use **typed enums/allowlisted constants** for sensitive contexts rather than relying on regex alone.

### 17.2. `TestWatcher` Saves Sanitized DTOs, Never Raw Payloads

```java
final class EvidenceOnFailure implements TestWatcher {

    private final List<SafeObservation> safe =
        new CopyOnWriteArrayList<>();

    private final ObjectMapper mapper = new ObjectMapper();

    void record(SafeObservation observation) {
        safe.add(Objects.requireNonNull(observation));
    }

    @Override
    public void testFailed(
            ExtensionContext context,
            Throwable cause) {

        try {
            Path root = Path.of("build", "it-evidence");
            Files.createDirectories(root);

            // System-generated file name avoids path traversal from test IDs.
            Path artifact = Files.createTempFile(
                root, "evidence-", ".json"
            );

            Map<String, Object> payload = Map.of(
                "schemaVersion", "safe-evidence-v1",
                "testResult", "FAILED",
                "observations", List.copyOf(safe),
                "exceptionClass",
                    cause.getClass().getSimpleName()
            );

            mapper.writeValue(artifact.toFile(), payload);
        } catch (IOException evidenceFailure) {
            // Never fall back to raw body or exception message.
            System.err.println(
                "Safe evidence attachment was unavailable"
            );
        }
    }
}
```

`Map.of` rejects null values; `cause` is normally present on failure callbacks, though production-quality adapters should still guard against null. Never use `cause.getMessage()` or serialize the full `Throwable`: exceptions can hold raw HTTP/SQL values. `Files.createTempFile` creates a system-selected filename; **file permissions and CI uploaders** must still be configured per organizational policy. Errors inside a watcher do not reliably fail the test due to callback semantics; **sanitizers and artifact pipelines** themselves need dedicated tests.

### 17.3. Usage in Tests

```java
class CreateOrderIT {

    @RegisterExtension
    final EvidenceOnFailure evidence =
        new EvidenceOnFailure();

    @Test
    void createsOrderAndOutboxIntent() {
        // Application setup and action omitted.
        int status = performCreateOrder();

        evidence.record(
            new SafeObservation(
                EvidenceBoundary.HTTP_RESPONSE,
                "create-order",
                status == 201 ? "created" : "unexpected",
                1
            )
        );

        assertThat(status).isEqualTo(201);
    }
}
```

`performCreateOrder()` is an assumed helper. With JUnit's default `PER_METHOD` lifecycle, each test method gets a fresh collector instance. With `@TestInstance(PER_CLASS)` or static extensions, scope observations by `ExtensionContext.getUniqueId()` and clean up accordingly, especially under parallel execution.

### 17.4. `TestWatcher` Does Not Guarantee CI Uploads the Artifact

A JUnit extension only writes local files; the CI workflow must upload **only the controlled directory** when needed. Never configure uploaders to archive entire `build/logs`, `target`, or workspace trees: they can sweep up raw wire dumps or credentials from other plugins. When a test fails before recording observations, the watcher should emit safe metadata such as exception class, canonicalized test ID, and failure stage rather than falling back to raw stacks.

## 18. Spring `MockMvc`: Keep Real Responses for Assertions, Sanitized Evidence for Artifacts

In `@SpringBootTest` + `@AutoConfigureMockMvc`, tests inspect `MvcResult`:

```java
@Test
void createOrderResponseIsCreated() throws Exception {
    UUID tenant = UUID.randomUUID();
    String scenarioAlias = "scenario-a";

    byte[] requestBytes = mapper.writeValueAsBytes(
        syntheticOrderRequest()
    );

    MvcResult result = mvc.perform(
            post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBytes)
                .with(jwt().jwt(token -> token
                    .claim("tenant_id", tenant.toString())))
        ).andReturn();

    int status = result.getResponse().getStatus();
    byte[] body = result.getResponse()
        .getContentAsByteArray();

    SafeHttpEvidence safe =
        projector.fromResponse(
            status,
            result.getResponse().getContentType(),
            body
        );

    evidence.record(
        new SafeObservation(
            EvidenceBoundary.HTTP_RESPONSE,
            "create-order",
            status == 201 ? "created" : "unexpected",
            1
        )
    );

    assertThat(status)
        .as("HTTP status scenario=%s", scenarioAlias)
        .isEqualTo(201);

    // Check DB committed state via test-owned tenant/operation key.
}
```

`syntheticOrderRequest`, `projector`, `evidence`, `mapper`, and `mvc` are application/test support components to implement. `jwt()` is a Spring Security test request post-processor, **not** a real token signature check. Tests must use synthetic/owned fixtures and DB/outbox assertions. The `safe` variable illustrates projection; in real integrations, feed **the safe projection into your collector** or use a common evidence schema for HTTP metadata. Never embed raw `body` into error messages when `status != 201`.

### 18.1. Avoid `andDo(print())` on Sensitive Payloads

`MockMvcResultHandlers.print()` prints request headers, parameters, body, and response. Enabling it class-wide or on failure without sanitization leaks data straight to stdout. Replace it with a safe `ResultHandler` projecting only allowlisted metadata; never call `result.getRequest().getContentAsString()` to log verbatim.

### 18.2. Never Derive Artifact Names from Raw Requests

`artifactName = request.getParameter("email") + ".json"` both leaks PII and creates path-traversal/invalid-character vulnerabilities. Use test-owned generated `scenarioId`s or `Files.createTempFile`; never use raw multipart filenames/paths in artifact names.

## 19. `WebTestClient` and Reactive Streams: Tie Evidence to Real Completion Signals

In Spring WebFlux, `WebTestClient` asserts HTTP status/JSON bodies, yet avoid logging raw `ExchangeResult`: it holds headers, cookies, response bytes, and tokens.

```java
webTestClient.post()
    .uri("/api/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(syntheticOrderRequest())
    .exchange()
    .expectStatus().isCreated()
    .expectBody()
    .jsonPath("$.status").isEqualTo("ACCEPTED");
```

On failure, built-in client diagnostics may print bodies/headers depending on API/version. With sensitive data, review how the test client builds failure messages and use custom safe checks/projections where needed; never assume disabling debug logs prevents frameworks from printing bodies on error.

### 19.1. Asynchronous Processing Differs from HTTP Exchange Completion

HTTP `202 Accepted` can return before Kafka consumers/DB jobs finish. Evidence must distinguish:

```text
HTTP exchange = completed, status=202
Outbox commit = completed, rows=1
Kafka publish = pending/unknown
Consumer apply = pending
```

Use `StepVerifier` for Reactor publishers or Awaitility on committed business markers when in scope. Never `Thread.sleep` and dump response bodies; never equate a `Mono` emission with database commit if side effects remain async.

## 20. WireMock, `MockWebServer`, and Client Instrumentation

External HTTP tests commonly use WireMock, `MockWebServer`, or provider sandboxes. While valuable for verifying request mapping, retries, and error handling, their request journals/recorded calls can retain:

- URLs with query tokens.
- `Authorization`/cookies/headers.
- Raw JSON or form bodies.
- Full response payloads.
- Request diffs and "closest matching requests" in verification errors.
- Exception messages embedding raw requests on verify failures.

### 20.1. Use Stub Expectations Without Exporting Raw Journals

Configure stubs to match expected method, path, header **presence**, and body field types. Still, verification error messages themselves may print raw near-miss requests. When tests involve sensitive data, wrap verification exceptions into safe assertion paths or use synthetic test-owned values. Never serialize `wireMockServer.getAllServeEvents()` wholesale into artifacts.

### 20.2. Describing Safe Request History

```json
{
  "dependency": "tax-service-stub",
  "operation": "calculate-tax",
  "attemptCount": 2,
  "httpStatusSequence": [503, 200],
  "authorizationPresent": true,
  "requestBodyBytesOmitted": true,
  "responseBodyBytesOmitted": true
}
```

On failure, use the sequence of HTTP statuses and attempt counts to debug retry/backoff—you do not need customer addresses or exact coupon codes. Afterward, reset journals/requests only on **test-owned stubs**; never reset shared provider mocks affecting other workers.

## 21. Kafka Consumer Evidence and Exactly-Once Assertions

An integration test sending `OrderCreated` and reading from Kafka Testcontainers can verify event type, logical key, schema version, and idempotency. Separate evidence across stages:

1. **Producer intent:** outbox entry committed in PostgreSQL.
2. **Broker append:** broker-level producer send completion/ack.
3. **Consumer observed:** consumer polled the record.
4. **Consumer applied:** one committed business effect/processed-event ledger.
5. **Consumer acknowledged:** offset/ack per consumer group policy.

```text
eventAlias     = event-A
eventType      = ORDER_CREATED
schemaVersion  = 3
topicAlias     = orders-events
partition      = 1
offset         = 1032
outboxRows     = 1
consumerSeen   = true
consumerEffect = committed
rawMessage     = omitted
```

### 21.1. Do Not Treat a Polled Record as a Successful Effect

A Kafka consumer can poll a message and fail before DB commit. Asserting `consumer.poll()` returned a record does not prove business state updated. Inspect the `processed_events` inbox or domain row from a **committed transaction**. When testing duplicate delivery, wait for both delivery attempts to reach a terminal point rather than asserting after the first while the second hasn't occurred.

### 21.2. Headers Can Carry Auth or Trace Details

Kafka `Headers` can carry tokens, tenant IDs, correlation values, user metadata, or binary credentials. `header.value()` is raw bytes; decoding it to UTF-8 for logs does not make it safe. Log only allowlisted header names and schema-specific safe projections; scope topic/key aliases per test.

### 21.3. Dead-Letter Evidence

For DLT/DLQ, store `errorCategory=INVALID_SCHEMA`, original event alias, `attemptCount`, DLQ state, and consumer group alias. Never store raw malformed payloads or stack traces with source fragments. If raw DLQ payload inspection is mandatory, use a separate restricted system with permissions/retention matching data sensitivity, never general CI uploads.

## 22. Failure Evidence Remains Useful Without Bodies

| Situation | Minimum evidence | Why it suffices |
|---|---|---|
| Expected `201`, actual `409` | Method, operation, status, error code | Exposes policy conflict |
| JSON deserialization `400` | Content type, allowlisted schema field path, error kind | Pinpoints binding failure |
| SQL unique violation | Constraint alias, SQLSTATE class, owner scenario | Identifies race/idempotency |
| DB transaction rollback | Attempt, tx outcome, committed row counts | No raw rows needed |
| Kafka timeout | Topic alias, producer attempt, timeout category | Isolates broker/network |
| Outbox unpublished | Outbox count, oldest pending age band | Isolates relay lag |
| Two messages instead of one | Event alias, count, partition/offset | Exposes duplicates |
| Wrong monetary total | Expected/actual match boolean, amount band | Avoids logging real accounts/amounts |
| S3 upload mismatch | Size band, content digest match boolean | No file bytes needed |
| HTTP wrong tenant | Auth present, tenant alias, authz outcome | Avoids logging raw JWT/tenant IDs |
| Invalid multipart | Part count, MIME family, parser error category | Avoids logging filename/content |
| Connection pool starvation | Active/pending counts, wait duration | Avoids logging SQL parameters |
| Flaky async test | Correlation alias, stage timestamps, attempts | Shows premature test assertions |

Select evidence fields based on **the question that needs answering**. Never add a "100-character raw sample" by default: the first 100 characters of a payload are frequently the credential, email, or card number.

## 23. Canary Tests: Stressing Sanitizers with Intentionally Malicious Inputs

A sanitizer that looks fine on happy-path samples can still leak secrets in deeply nested fields, odd keys, non-JSON bodies, or URL-encoded values.

### 23.1. Synthetic Canaries in Unit Tests

```java
@Test
void evidenceDoesNotContainSyntheticSecrets() {
    String secret = "CANARY_TEST_TOKEN_NEVER_LOG";
    String email = "canary@example.invalid";

    byte[] raw = ("""
        {
          "code": "ORDER_CONFLICT",
          "customerEmail": "%s",
          "nested": {
            "notes": "Bearer %s"
          }
        }
        """).formatted(email, secret)
        .getBytes(StandardCharsets.UTF_8);

    SafeHttpEvidence sanitized =
        projector.fromResponse(
            409, "application/problem+json", raw
        );

    String safeJson = mapper.writeValueAsString(sanitized);

    assertThat(safeJson)
        .doesNotContain(secret)
        .doesNotContain(email)
        .doesNotContain("Bearer");

    assertThat(sanitized.status()).isEqualTo(409);
    assertThat(sanitized.errorCode())
        .isEqualTo("ORDER_CONFLICT");
}
```

Use only **synthetic canaries**; never feed real tokens/emails into sanitizer tests. Note that `doesNotContain(secret)` itself can print the canary in failure output; canaries are designed to be fake and non-sensitive. For tests guarding real secrets, use boolean assertions or safe comparators that do not print the input.

### 23.2. Fuzz Easily Missed Encoding Paths

Canary matrix to test:

- Raw `Bearer CANARY` and `Authorization: CANARY` in headers.
- URL query `token=CANARY`, URL-encoded, and double-encoded forms.
- Nested JSON objects, arrays, arbitrary map keys, and unusual casing.
- Base64 of canary, JWT-like segments, multiline values.
- CRLF/log injection, JSON escapes, and Unicode normalization.
- Multipart filenames, PDF metadata, object keys.
- Unexpected content types, binary payloads, invalid JSON.
- Exception messages, assertion diffs, and HTTP client debug logs.
- Kafka keys, values, and header bytes.
- SQL bind parameter diagnostics in ORM logs.

**Do not test only one sanitizer method's output.** Add integration tests capturing **console logs**, JUnit XML reports, HTTP stub journal exports, and artifact uploader outputs (in sandboxes) to prove no side channel leaks the canary.

## 24. Fail Closed on New Formats or Sanitizer Errors

Define fallback rules explicitly:

```text
UNKNOWN_CONTENT_TYPE   -> omit body, keep safe metadata
JSON_TOO_LARGE         -> omit body, size bucket / rejected status
JSON_PARSE_ERROR       -> omit body, parsing category
NEW_UNCLASSIFIED_FIELD -> do not include in projection
SAFE_CODE_INVALID      -> replace with UNCLASSIFIED
SANITIZER_EXCEPTION    -> do not attach raw content
ARTIFACT_WRITE_FAILURE -> record sanitized write-failed state
```

If the sanitizer throws an exception, **never** fall back to `Files.writeString(path, rawBody)`. Some organizations fail the test/build when evidence policy cannot be upheld; others drop the artifact and emit a sanitized infrastructure alert. That choice belongs to policy; the invariant is **zero sensitive data leakage**.

### 24.1. Check Size Before Buffering the Whole Body

A test might upload a 500 MB file or receive an unbounded response stream. If `getContentAsByteArray()` buffers all 500 MB first, truncating the artifact to 10 KB afterward will not stop OOMs. For untrusted data, enforce size caps at the client/stub/transport layer or via streaming projection, retaining bounded metadata. Never Base64-encode an entire file just to "filter" it later.

## 25. Evidence Registry, Exception Paths, and Concurrency

Integration tests involve worker threads, schedulers, and Spring `@Async` listeners. A `ThreadLocal<EvidenceCollector>` on the JUnit thread **does not follow** worker threads, causing:

- Workers writing to the wrong or null collector.
- Static singleton collectors mixing evidence across parallel CI tests.
- Late async events arriving after teardown writing into already-uploaded artifacts.
- JVM-wide loggers capturing test A's data into test B's report.

### 25.1. Scope by Scenario Correlation

```text
JUnit test invocation:
    scenarioId = generated test-owned UUID
    evidenceSink = small typed safe store

HTTP request:
    correlation alias/reference to scenario

Background worker / Kafka:
    scenario alias (test context or event metadata)

Evidence append:
    only allowed if scenario is active
    no raw payload
    bounded record count and size

Test ends:
    await terminal worker outcomes
    snapshot safe evidence
    close collector
    upload only sanitized artifact on failure
```

If `scenarioId` travels through Kafka headers, keep raw PII out of it. On shared topics, control header/test-context propagation so it cannot become a production spoofing vector. Disable/no-op test hooks outside tests, with no public API letting users intercept requests by scenario ID.

## 26. Verifying Negative Evidence: "No Message" Requires Completion Conditions

A classic integration bug: the transaction rolls back, yet the event still gets published. A test waits 200 ms, sees no Kafka event, and passes. That does not prove an event wasn't sent at 201 ms.

To assert **nothing was emitted**:

1. Wait for transaction rollback completion or terminal FAILED job status per contract.
2. Ensure the outbox relay/producer for **that exact scenario** had a chance to run or reached quiescence per checkpoint/ack policy.
3. Inspect broker/consumer/outbox history with proper bounds rather than after an arbitrary sleep.
4. Assert no event alias or durable intent exists outside the contract.
5. Record safe evidence like `outboxRows=0`, `producerAttempts=0`, `consumerApplied=0`, and terminal markers.

When observation is limited to a finite window, state the conclusion strictly as **"not observed within window X after quiescence"**, never "never happens".

## 27. CI Artifacts: Secure Creation, Upload, Viewing, and Deletion

Even a sanitized `evidence.json` can reveal sensitive operational facts: endpoint aliases, failure patterns, timestamps, topology, transaction volumes, or correlation aliases. Govern artifacts as lifecycle-managed data:

```mermaid
flowchart LR
    T["JUnit test execution"] --> P["Safe evidence projection"]
    P --> F["Restricted local artifact"]
    F --> U["CI artifact uploader"]
    U --> A["Artifact store (ACL + encryption)"]
    A --> V["Authorized viewer"]
    A --> D["Expiry / deletion"]
    P -. "forbidden" .-> C["Raw console/debug dump"]
```

### 27.1. Artifact Control Matrix

| Stage | Mandatory question | Example control |
|---|---|---|
| **Creation** | Are only safe fields written? | Typed allowlist, negative canary tests |
| **Local write** | Is the path inside the allowed directory? | Generated names, path ownership |
| **Permissions** | Who can read files on the runner? | File/runner ACLs, isolated workspace |
| **Upload** | Does the workflow grab raw logs? | Explicit safe artifact paths |
| **Storage** | Is the artifact encrypted and access-restricted? | Private project artifact settings |
| **Sharing** | Are public links or guest access enabled? | Least privilege, no public exposure |
| **Retention** | How long must it be kept? | Policy TTL, shorter for sensitive data |
| **Deletion** | Can leaked artifacts be purged? | Artifact purge + incident procedure |
| **Fork PRs** | Can untrusted code read/upload secrets? | Separate permissions, no privileged secrets |
| **Audit** | Who viewed/downloaded artifacts? | Platform access logging |
| **Backups** | Do deleted artifacts linger in backups? | Retention/deletion contract |
| **Reproduction** | Enough clues without raw PII? | Seed + safe trace + synthetic fixture |

**Note:** a "redacted" artifact is not automatically safe to make public. Classify it by residual sensitivity, authorized viewers, and linkage risk.

### 27.2. Never Upload the Entire Workspace on Failure

A CI script doing:

```text
on_failure:
    upload everything from build/
```

can sweep up raw wire logs, test dumps, database backups, compiled test resources, credentials, or tool-generated `.env` files. Specify **only the safe artifact directory** and bounded file patterns; optionally run a canary/policy scan before uploading. Even if upload fails, never fall back to zipping the whole workspace.

### 27.3. Fork PRs and Runner Permissions

Untrusted pull requests might try editing tests to print secrets or write unintended artifacts. Never expose production tokens to builds running untrusted code, never grant high-privilege artifact credentials to untrusted jobs, and restrict PR actors from downloading sensitive artifacts per policy. Sanitizers in test code **are not enough** if the runner allows someone to edit the sanitizer or read CI secrets directly.

## 28. Retention, Data Minimization, and Size Limits

Evidence helps short-term debugging, not indefinite hoarding. A policy might define:

- Passing test artifacts: no payloads stored; summary/metrics only.
- Failing test artifacts: bounded safe projections capped by record count and bytes.
- Replay fixtures: synthetic/minimized inputs; real data handled under separate classification.
- Security incidents: follow legal/investigative hold/purge rules without extending public retention.
- Logs and traces: separate retention policies adhering to the same redaction rules.
- CI retries: tag each attempt with its own ID/alias and outcome without overwriting the first failure's artifact.

### 28.1. Bound by Stage, Not Just Final File Size

```text
HTTP capture limit:
    max bytes accepted into diagnostic buffer

JSON parser limit:
    max depth, max tokens, max text length

Projection limit:
    allowed fields, values, items

Collector limit:
    max observations per test

Artifact limit:
    max encoded size and safe file count

Uploader limit:
    explicit paths and retention
```

If a service returns a huge payload, record `responseByteCountBand`/`bodyOmitted=true` rather than buffering the entire content just to discard it. Streaming test clients must avoid auto-logging full streams.

### 28.2. Failure Artifacts Are Not Database Backups

A test failing on a "weird" row can tempt engineers to dump the entire table/database. That creates severe risk. Export **synthetic fixture seed + schema version + SQL row count + constrained business invariants**, then reproduce locally with fake datasets. If real data is strictly required for an incident, use a separate restricted channel—never default CI artifacts.

## 29. OpenTelemetry, Logs, and Metrics: One Classification Policy Across All Channels

Distributed tracing links HTTP spans, SQL spans, and Kafka producer/consumer spans. Yet trace attributes can expose:

- `http.request.header.authorization`.
- Full `url.full` containing query tokens.
- `db.statement` containing literals/bindings.
- `messaging.message.body` or message keys with emails.
- Exception `message` embedding request payloads.
- Tenant/customer IDs stored as resource attributes.
- Client-supplied baggage carrying untrusted data.

### 29.1. Keep Only Safe Span Attributes

```text
service.name             = ordering-api
test.scenario_alias      = scenario-A
http.route               = /api/v1/orders
http.request.method      = POST
http.response.status     = 409
db.operation.name        = INSERT
db.outcome               = ROLLBACK
messaging.operation      = publish
messaging.destination    = orders-events-alias
error.category           = OPTIMISTIC_CONFLICT
```

Attribute names here are illustrative; OpenTelemetry semantic conventions evolve across versions. Audit **default instrumentation** to ensure it does not capture headers, query strings, SQL statements, or exception messages. Manual sanitization of `evidence.json` cannot protect you if the telemetry exporter already shipped raw values elsewhere.

### 29.2. Correlation IDs Are Not Tags for Everything

A test scenario alias can link spans to evidence. Validate client-supplied IDs; avoid putting emails, JWTs, phones, or customer IDs into span names/tags. Metric labels must stay low-cardinality; never attach unique per-request order IDs to metrics where they blow up cardinality and leak sensitive data.

### 29.3. When Telemetry Already Captured Raw Data

Disable or scope down the offending instrumentation, restrict access/purge via the incident process, and add canary regressions—never patch only the artifact sanitizer and assume the leak is closed. Check sampling, exporters, and collector backends too, since data may have left the test runner before JUnit finished.

## 30. Proving Redaction Does Not Weaken Assertions

A subtle trap: to avoid logging secrets, an author stops comparing sensitive fields altogether:

```java
// Weak: checks only status, failing to verify contract mapping.
assertThat(response.statusCode()).isEqualTo(201);
```

Check real data **in memory** and emit only booleans/safe metadata into messages:

```java
boolean customerEmailMatches =
    Objects.equals(
        expectedEmail,
        actualEmailFromCommittedDatabase
    );

assertThat(customerEmailMatches)
    .as("Committed customer contact matches fixture")
    .isTrue();
```

This stops AssertJ from printing raw expected/actual values. For security-sensitive secret bytes, use comparators suited to your threat model; a boolean test equality does not make production code constant-time.

### 30.1. Evidence-Level Fields Do Not Replace Domain Assertions

```text
Domain assertion:
    DB row contains correct, authorized customer contact
    and proper tenant ownership

Safe evidence:
    customerContactMatch = false
    tenantOwnershipMatch = true
    requestAlias = req-A
    committedOrderRows = 1
```

If `customerContactMatch=false`, debug with synthetic fixtures/reference IDs in a test-owned environment without printing raw customer emails to CI. Even a boolean signal carries domain information and should be classified, though it carries far less risk than raw PII.

### 30.2. Exact Sets, Ordering, and Race Assertions Still Matter

A Kafka test receiving two events instead of one must assert exact IDs/unique business operations **in memory**, not merely count sanitized event types. Evidence can record `duplicateLogicalEffects=1` and `eventAlias=event-A`. If assertions check only counts or `contains("ORDER_CREATED")`, the sanitizer didn't cause the false positive—the oracle was too weak.

## 31. Failure Responses/Messages Must Be Tied to Transactions and Attempts

Many integration flows involve retries. Attaching a `503` response, an `OrderCreated` Kafka event, and `exists=true` DB row without recording attempt numbers misleads readers into thinking they came from the same attempt.

### 31.1. Evidence Chain with Attempts and Stages

```json
{
  "scenarioAlias": "scenario-a",
  "operation": "create-order",
  "observations": [
    {
      "attempt": 1,
      "boundary": "http-response",
      "status": 503
    },
    {
      "attempt": 2,
      "boundary": "http-response",
      "status": 201
    },
    {
      "attempt": 2,
      "boundary": "database",
      "orderCountCommitted": 1,
      "outboxIntentCommitted": 1
    },
    {
      "boundary": "broker",
      "eventAlias": "event-a",
      "observedCount": 1
    }
  ],
  "rawPayloadsOmitted": true
}
```

If attempt 1 timed out waiting for HTTP response, do not record `status=503` when no HTTP status arrived. Record `transportOutcome=TIMEOUT`, `serverOutcome=UNKNOWN`. Attempt 2 returning 201 may have succeeded because attempt 1's idempotency key already committed; DB/outbox evidence clarifies which happened.

### 31.2. Time Fields Can Mislead Across Clocks

If app logs use UTC, the DB uses `now()`, and tests use `Clock.fixed`, record the clock source; never deduce latencies or causal ordering across unsynchronized clocks. Use monotonic elapsed timers for in-process durations and explicit operation IDs/commits for logical event ordering.

## 32. When Raw Evidence Is Unavoidable

Some parsing/serialization bugs are hard to reproduce from field counts alone: malformed UTF-8, CSV escaping, canonical JSON signatures, content negotiation, or binary corruption. Yet "needing byte-for-byte replay" **does not mean uploading raw bytes to general CI**.

Alternatives:

1. Regenerate **synthetic inputs** from a deterministic fixture seed and generator revision.
2. Save a minimized/sanitized structural counterexample containing zero PII.
3. Record hash/length/encoding parameters to verify reproduced inputs match.
4. Where real payloads must be preserved, use a restricted incident store with encryption, ACLs, auditing, and short retention.
5. When raw payloads cannot be stored, document reproduction limits and build a synthetic equivalent for regression tests.

### 32.1. Seed + Request Fingerprint Cannot Replace Every Byte

Seeds reproduce data only if generator version and call order match; SHA-256 confirms reproduced bytes match, **not allowing recovery of original bytes**. If a parser bug hinges on a single special byte, capture at least a **synthetic failing input** or a classified reduced corpus file. A digest alone cannot explain the byte error.

### 32.2. Do Not Turn Checksums into User Tracking IDs

SHA-256 of an email, phone, or personal file can reveal membership or allow cross-linking. When digests only verify equality on sensitive inputs, attach `checksumMatched=false` while keeping raw digests inside restricted in-memory assertions. Where reproducibility requires real hashes, evaluate input predictability/classification and scope viewer permissions.

## 33. Hands-On Exercise: HTTP → PostgreSQL → Kafka with Redacted Evidence

**Context:** `POST /api/v1/orders` accepts orders, authenticates tenants, writes `orders` and `order_outbox` in one PostgreSQL transaction, and the relay emits `OrderCreated` to Kafka. CI needs to diagnose `409`/`500` errors without leaking emails, addresses, JWTs, cookies, or raw messages.

### 33.1. Test-Owned Fixtures and Scope

```text
Test: CreateOrderEvidenceIT
Scenario alias: scenario-17
Tenant: test-owned UUID, never exported raw in artifacts
Operation key: generated synthetic test business key
Request:
  Authorization: test-only synthetic JWT
  email: synthetic-person@example.invalid
  deliveryAddress: synthetic test-only address
  notes: synthetic redaction canary
  itemCount: 3
Dependencies:
  Spring Boot MockMvc/RANDOM_PORT
  PostgreSQL Testcontainers
  Kafka Testcontainers or test-owned broker
  Test-owned outbox relay
```

A synthetic bearer token **is still a valid credential in the test environment** and must not be logged. Each CI worker uses its own namespace/tenant/operation ID so fixtures never collide.

### 33.2. Given–When–Then

```text
Given:
  Tenant T, order K, 3 synthetic items.
  Migrations and unique constraints have run.

When:
  POST /api/v1/orders (request bytes B) with T's auth.
  Service validates and commits order/outbox intent.
  Relay publishes OrderCreated; test consumer observes.

Then:
  HTTP status = 201.
  Order committed rows for (T,K) = 1.
  Order line count = 3, values match test input.
  Outbox intent committed rows = 1.
  One logical OrderCreated event for (T,K).
  No duplicate terminal consumer effect.
  No cross-tenant state.
```

### 33.3. Attachable Evidence Schema

```json
{
  "schemaVersion": "integration-evidence-v1",
  "testAlias": "CreateOrderEvidenceIT",
  "scenarioAlias": "scenario-17",
  "observations": [
    {
      "boundary": "http-request",
      "method": "POST",
      "routeTemplate": "/api/v1/orders",
      "contentTypeFamily": "json",
      "itemCount": 3,
      "authorizationPresent": true,
      "rawBodyOmitted": true
    },
    {
      "boundary": "http-response",
      "status": 201,
      "errorCode": "NONE",
      "rawBodyOmitted": true
    },
    {
      "boundary": "postgresql",
      "orderRowsCommitted": 1,
      "outboxRowsCommitted": 1
    },
    {
      "boundary": "kafka-consumer",
      "topicAlias": "orders-events",
      "eventType": "ORDER_CREATED",
      "observedCount": 1,
      "rawMessageOmitted": true
    }
  ],
  "sanitized": true
}
```

This is an **example schema**, not output from an executed test. When Kafka has not received the message yet, record `NOT_REACHED` or `UNKNOWN`—never fake `observedCount=1` for a clean report.

### 33.4. Skeleton Checking Assertions and Evidence Independently

```java
@Test
void orderCommitProducesOutboxIntent() throws Exception {
    UUID tenantId = UUID.randomUUID();
    OrderRequest request =
        fixtures.syntheticOrderForTenant(tenantId);

    MvcResult result = mvc.perform(
            post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(mapper.writeValueAsBytes(request))
                .with(jwt().jwt(token -> token
                    .claim("tenant_id", tenantId.toString())))
        ).andReturn();

    int status = result.getResponse().getStatus();

    evidence.record(new SafeObservation(
        EvidenceBoundary.HTTP_RESPONSE,
        "create-order",
        status == 201 ? "created" : "unexpected",
        1
    ));

    assertThat(status)
        .as("Create order status for scenario-17")
        .isEqualTo(201);

    long orders = readCommittedOrderCount(
        tenantId, request.externalId()
    );

    long outbox = readCommittedOutboxCount(
        tenantId, request.externalId()
    );

    evidence.record(new SafeObservation(
        EvidenceBoundary.DATABASE,
        "create-order",
        "committed-state-checked",
        Math.toIntExact(orders)
    ));

    assertThat(orders).isEqualTo(1L);
    assertThat(outbox).isEqualTo(1L);

    // Consumer stage is a separate bounded async assertion.
}
```

`OrderRequest`, fixtures, DB helpers, and `evidence` are app/test support code to implement. The code writes no raw request/response to disk, does not verify Kafka publishing itself, and Spring Security's `jwt()` does not replace real signature checks. If HTTP fails before the DB assertions, attach only the safe observations recorded so far.

### 33.5. Simulating 409 Failure and Timeouts

When `201` was expected but `409` occurred, a good report includes:

```text
status=409
errorCode=ORDER_VERSION_CONFLICT
authPresent=true
requestShape=json/items=3
committedOrders=0
outboxIntent=0
consumerObservation=NOT_REACHED
requestBody=OMITTED
responseBody=OMITTED
```

When HTTP times out and the server outcome is unknown, record `transportOutcome=TIMEOUT`, `serverOutcome=UNKNOWN`, never inventing HTTP status 500. Query committed DB/outbox and idempotency ledgers to distinguish whether the server committed before the client timed out. If byte-exact replay is required, use protected synthetic fixture seeds/minimal corpora rather than publicizing raw data.

### 33.6. Kafka Consumer Arrives After the HTTP Response

`201`/`202` per contract does not mean the Kafka consumer has committed its effect. Tests should await the event-specific processed ledger via bounded polling/Awaitility or a test probe, then compare exact business event IDs **in memory**. Evidence records each stage and actual outcome. Never use `Thread.sleep(1000)` and conclude no message exists.

## 34. Redaction and Evidence Correctness Test Matrix

| ID | Case | Assertion/evidence |
|---|---|---|
| E01 | Bearer Authorization | No token in artifact |
| E02 | Cookie, Set-Cookie | Presence only |
| E03 | API key custom header | Unknown header omitted |
| E04 | Query `access_token` | No raw full URL |
| E05 | URL-encoded canary | No decoded secret |
| E06 | Double-encoded canary | Avoid regex-based safety claims |
| E07 | Client-controlled correlation ID | Validate/alias |
| E08 | Presigned redirect Location | Omit signature |
| E09 | Nested JSON email | Omit raw value |
| E10 | Phone/address in arrays | Omit nested values |
| E11 | Unknown JSON fields | Default drop |
| E12 | Secret inside JSON field name | No raw keys |
| E13 | Free-text notes with token | No raw notes |
| E14 | Invalid JSON parse | Safe error category |
| E15 | Error detail echoing email | Stable code only |
| E16 | Unexpected content type | Safe family/unknown |
| E17 | Oversized body | Size limit before capture |
| E18 | DTO assertion diff | No raw object dump |
| E19 | Exception embedding DB URL | Safe category only |
| E20 | HTTP client debug logging | No auth/body |
| E21 | MockMvc print handler | Safe handler replacement |
| E22 | WebTestClient assertion failure | No sensitive body diagnostics |
| E23 | WireMock near-miss diff | No raw journal export |
| E24 | MockWebServer recording | Sanitized metadata |
| E25 | Kafka key containing email | Alias/presence only |
| E26 | Kafka binary token header | No header bytes |
| E27 | Nested Kafka payload PII | Event type/count only |
| E28 | Kafka tombstone null value | Null-safe projection |
| E29 | RabbitMQ tenant routing key | Alias |
| E30 | DLQ containing malformed raw payload | Restricted policy |
| E31 | JDBC parameter logging | No sensitive values |
| E32 | JPA entity `toString` leaks | Do not dump entities |
| E33 | Uncommitted DB transaction | Do not label committed |
| E34 | HTTP 202, outbox pending | Distinguish stages |
| E35 | Outbox retry | Stable event alias/attempt |
| E36 | Duplicate consumer delivery | Await both terminal |
| E37 | Negative no-message assertion | Quiescence/observation boundary |
| E38 | Multipart filename containing PII | Omit filename/path |
| E39 | PDF/EXIF metadata containing PII | No raw preview |
| E40 | Base64-encoded file bytes | Encoding is not redaction |
| E41 | Object presigned URL | No URL/signature |
| E42 | SHA-256 of email | Privacy review/omit |
| E43 | HMAC secret key in logs | Never expose key |
| E44 | HMAC pseudonym scope | Key/rotation policy |
| E45 | `TestWatcher` failure artifact | Safe observations only |
| E46 | `TestWatcher` artifact write fails | No raw fallback |
| E47 | JUnit `PER_CLASS`/parallel | Collector per invocation |
| E48 | Async worker after teardown | Close collector/quiesce |
| E49 | AssertJ full DTO equality | Targeted safe assertions |
| E50 | Boolean correctness assertion | No raw expected/actual |
| E51 | Canary in CI console | Pipeline canary scan |
| E52 | Canary in JUnit report XML | Check report content |
| E53 | Canary in trace exporter | Attribute allowlist |
| E54 | New unclassified schema field | Default omit |
| E55 | Sanitizer throws | Fail closed |
| E56 | CI uploader selects whole workspace | Restrict paths |
| E57 | Fork PR requests artifacts | Least privilege |
| E58 | Artifact retention expires | Deletion policy |
| E59 | Binary artifact too large | Metadata only |
| E60 | Two CI workers share collector | Scenario isolation |

### 34.1. Choosing the Right Execution Layer

- E01–E19: unit tests for sanitizers and parser/error projections.
- E20–E24 and E31–E37: HTTP/DB integration with Spring TestContext and PostgreSQL Testcontainers.
- E25–E30 and E38–E44: messaging/storage integration.
- E45–E60: JUnit extensions, console/XML/traces, artifact upload, and CI parallelism.

Do not turn every case into E2E. Combine fast unit canary checks with targeted pipeline integration tests at real boundaries to keep the suite both deep and stable.

## 35. Diagnosing Missing, Wrong, or Leaking Evidence

| Symptom | Possible cause | Check |
|---|---|---|
| Artifact masked yet CI console has token | Logger ran before sanitizer | HTTP/client debug config |
| Token inside JUnit XML | Assertion diff dumped raw DTO | Targeted safe assertions |
| Body leak from WireMock verify failure | Journal/near-miss dump | Safe stub verification |
| Raw JWT in trace span | Header instrumentation | Attribute filter/exporter |
| Email leaked in nested metadata | Weak denylist/regex | Typed allowlist |
| Base64 canary appeared | Only encoded, not omitted | Binary evidence policy |
| Token prefix left in logs | Partial masking | Omit value completely |
| Event attached to wrong test | Global collector | Scenario ownership |
| Evidence says COMMITTED yet no row exists | Read before commit | Fresh committed transaction |
| HTTP 201 yet message pending | Async publish unfinished | Outbox/consumer stage |
| No-message test passes yet message arrives later | Didn't await quiescence | Completion marker |
| HMAC alias collides/wrong scope | Truncation/rotation bug | Pseudonym policy |
| Request SHA present yet cannot replay | Digest can't reconstruct bytes | Synthetic fixture |
| Duplicate artifact filenames | User-derived/static path | Generated temp name |
| CI upload pulls `*.har`/`*.dump` | Overly broad glob | Explicit safe paths |
| Sanitizer error triggers raw fallback | Fail-open logic | Negative canary |
| Setup fails, empty artifact | No pre-failure observation | Minimal safe failure stage |
| Failure not reproducible | Different seed/state/timing | Replay artifact + traces |
| File upload triggers OOM | Buffered raw before capping | Streaming caps |
| Container logs contain credentials | Startup/driver logging | Container log policy |
| Fork PR sees restricted evidence | Misconfigured ACLs | Runner trust settings |

### 35.1. Ordered Investigation Procedure

1. Identify the leak surface: console, JUnit XML, artifact, trace, DLQ, screenshot.
2. Find **the very first point raw data exited memory**.
3. Determine whether the data is real or synthetic, who viewed it, and its retention window.
4. Halt spread / revoke access / purge via incident process when needed.
5. Replace raw capture with typed allowlist projections rather than regexes at the end of the pipeline.
6. Add canary regressions covering all output channels, not just sanitizer unit tests.
7. Confirm domain assertions still catch HTTP status, DB commit, and duplicate-message bugs.

## 36. Hands-On Labs with Acceptance Criteria

### 36.1. Lab A — Write a Safe Projection for HTTP Responses

**Prompt:** API returns `application/problem+json` with `code`, `message`, `details`, and `requestId`. Write an `HttpEvidenceProjector` permitting only:

```json
{
  "operation": "create-order",
  "status": 409,
  "errorCode": "ORDER_CONFLICT",
  "mediaFamily": "json",
  "messagePresent": true,
  "bodyOmitted": true
}
```

**Adversarial input:** `message` containing email, JWT, line breaks, unknown nested maps; `code` containing long strings and control characters.

**Acceptance criteria:** output contains no canary, every non-allowlisted field is dropped, invalid `code` becomes `UNCLASSIFIED`, malformed/oversized JSON triggers no raw dump, and status/operation alias remain preserved for debugging.

### 36.2. Lab B — JUnit `TestWatcher` Emits Only Safe Artifacts

**Prompt:** Implement a collector/test extension like `EvidenceOnFailure`. When a test fails after HTTP `500`, evidence records request operation, status, and committed DB outcome; passing tests write no raw artifacts.

**Acceptance criteria:** filenames never derive from user input; no raw `Throwable` stored; artifacts carry schema/version, output size cap, and test-invocation scope; I/O failure triggers no raw fallback; CI uploader collects only the sanitized directory; parallel tests never mix observations.

### 36.3. Lab C — MockMvc + PostgreSQL Testcontainers

**Prompt:** Send a synthetic request containing email/address to `POST /orders` and verify committed order/outbox rows against real PostgreSQL. On assertion failure, evidence retains only `operation/status/errorCode/rowCount` and test-owned aliases.

**Acceptance criteria:** assertions check exact tenant, business rows, and committed outbox rather than status alone; raw request body never hits console, `TestWatcher`, SQL bind logs, or artifacts; cleanup scopes by tenant without deleting other CI workers' data.

### 36.4. Lab D — Kafka Duplicate Delivery

**Prompt:** Send two `OrderCreated` events sharing a logical event ID through broker/handler with inbox deduplication. Collect safe evidence: topic alias, event type, partition/offset, delivery count, and committed effect count.

**Acceptance criteria:** await completion of both invocations, inbox/DB business effect applies once, raw headers/keys/values omitted; do not infer "processed" from a single polled record. Include negative rollback and DLT policy tests.

### 36.5. Lab E — Multipart with Sensitive Metadata

**Prompt:** Upload a synthetic PDF whose `filename` contains a canary email, `Content-Disposition`, form field notes, and binary metadata. Return contract checksum/metadata.

**Acceptance criteria:** evidence records only media family, part count, size band, `integrityMatch`, and error category. Zero filename, bytes, EXIF/PDF metadata, or presigned URLs in artifacts. Size limits block large buffers at capture time rather than truncating output files at the end.

### 36.6. Lab F — Protecting CI Artifacts End-to-End

**Prompt:** In a sandbox, run tests placing synthetic canaries in HTTP headers/body, Kafka headers/key, JPA entities/exceptions, and a mock server journal. Collect console output, JUnit XML, evidence files, and uploader-selected logs.

**Acceptance criteria:** canaries appear in **zero output channels**; leak checks fail independently even if business assertions pass. Whenever a channel leaks, locate the pre-sanitizer capture point, fix it, and add a regression test. Never use real tokens/PII.

### 36.7. Lab G — Retry with Unknown External Outcome

**Prompt:** Provider stub accepts a request successfully while the client times out; application retries with the same idempotency key and reconciles DB/outbox. Record only attempt number, transport outcome, operation alias, and committed state.

**Acceptance criteria:** never print provider requests/tokens; never invent an HTTP status on timeout; one logical downstream effect; evidence distinguishes `UNKNOWN`, `CONFIRMED`, and `RETRIED`. Never use arbitrary sleeps to assert absence.

### 36.8. Lab H — Incident Drill When an Artifact Leaks a Secret

**Prompt:** Drill with a synthetic canary accidentally uploaded to a public artifact. Write a playbook: block new uploads, restrict access, purge artifacts, assess backups, audit logs/traces, rotate secrets if real, patch the pipeline, and re-test.

**Acceptance criteria:** address leak paths outside `evidence.json`, omit raw incident payloads from incident reports, assign owners/permissions, and attach post-fix verification evidence.

## 37. Self-Assessment Questions

1. How does evidence differ from assertions and observations?
2. Why does HTTP `201` not prove a Kafka consumer applied an event?
3. Why is a raw request dump not a good default artifact?
4. What is the risk when `assertThat(actualDto).isEqualTo(expectedDto)` fails?
5. Why should `response.toString()` not be called to debug every failure?
6. Which HTTP headers must typically be excluded from artifacts?
7. Why can a full URL expose secrets even when the body is redacted?
8. What challenge do duplicate/URL-encoded query parameters pose for sanitizers?
9. Why is a route template better than a full URI in evidence?
10. Why must even `X-Request-ID` be validated or aliased?
11. What differentiates omit, presence, alias, mask, and pseudonymization?
12. Does a SHA-256 hash of an email automatically produce anonymous data?
13. When is an HMAC pseudonym preferable to an unsalted hash?
14. Why should unknown JSON fields be omitted by default?
15. How can a `notes` field hold a token even though the key is not `password`?
16. Why is regex redaction insufficient for nested JSON or multipart data?
17. On JSON parsing failure, why avoid logging the raw exception message?
18. For oversized responses, why is truncating the artifact **after** buffering insufficient?
19. How should unexpected or attacker-controlled `Content-Type` values appear in evidence?
20. Is Base64-encoded binary data considered redacted content?
21. What sensitive data can a `Content-Disposition` filename leak?
22. What sensitive data can PDF thumbnails, screenshots, and EXIF hide?
23. Which components of a Kafka message envelope require classification?
24. Are Kafka keys and headers always safer than values?
25. How does a committed outbox row differ from broker ack and consumer applied?
26. Why must a duplicate-message test wait for both invocations to reach terminal state?
27. Does "no message after 200 ms" prove an event will never be sent?
28. How can SQL bind logging leak data even when JUnit attaches no rows?
29. How can `@Transactional` on a JUnit test thread distort DB evidence?
30. When does `TestWatcher` write failure artifacts, and why must collectors be scoped?
31. Should a JUnit extension attach raw `Throwable`s?
32. If artifact writing fails, should sanitizers fail open or fail closed?
33. Why is CI secret masking insufficient when values are encoded or split?
34. Why inspect JUnit XML and trace exporters in addition to `evidence.json`?
35. Which gaps do canary tests uncover?
36. Why use synthetic canaries instead of real credentials?
37. If a sanitizer scrubs only the final file, which channels may already have leaked?
38. How do static and instance `@RegisterExtension` differ in state isolation?
39. On HTTP response timeout, what status should evidence record?
40. Why should attempt IDs appear in a retry evidence chain?
41. When should you record `checksumMatched=false` instead of raw SHA-256?
42. Is an artifact marked `sanitized=true` automatically safe to make public?
43. How should artifact/secret permissions be scoped for CI runners on fork PRs?
44. Why must retention/deletion account for backups and external log collectors?
45. When a sensitive body is required to reproduce a bug, what alternatives exist?
46. Do a fixture seed and request SHA let you recover the original raw bytes?
47. How do you keep strong domain assertions without printing expected/actual PII?
48. If an event was only polled without a DB commit, which state should evidence record?
49. Why do tests use `testId`/`scenarioAlias` rather than user emails as correlation IDs?
50. How do you prove a leak was fixed across the entire pipeline rather than only in JUnit attachments?

## 38. Pre-CI Checklist for Integration Test Evidence

- [ ] Purpose of each evidence field is justified; no raw collection by default.
- [ ] Secrets, tokens, cookies, PII, financial data, free text, and business identifiers are classified.
- [ ] Requests/responses/messages project into typed allowlisted DTOs.
- [ ] Unknown fields/schema additions are omitted by default.
- [ ] Redaction occurs **before writing** to console/files/traces/artifacts.
- [ ] `toString()` on requests/responses/entities/`Throwable`s is never logged automatically.
- [ ] In-memory raw assertions use safe failure messages without printing secret-bearing DTOs.
- [ ] Raw expected/actual tokens never enter AssertJ/JUnit diffs.
- [ ] HTTP method, route template, status, and stable error code retained where useful.
- [ ] Full URIs/queries, Authorization, Cookie, Set-Cookie, and API keys never recorded raw.
- [ ] Duplicate/encoded query parameters and path variables accounted for.
- [ ] Correlation IDs/user-controlled headers validated/aliased and length-bounded.
- [ ] Response `detail/message` dropped when it might echo input.
- [ ] Invalid/malformed/oversized JSON yields only safe error categories.
- [ ] Nested arrays/maps and free text covered by canary redaction tests.
- [ ] Unknown JSON keys/values never logged accidentally via parser/debug output.
- [ ] Multipart filenames, object keys, and presigned URLs excluded from attachments.
- [ ] File bytes, Base64, thumbnails, and EXIF/PDF metadata never assumed safe.
- [ ] Binary/file capture enforces size/memory/streaming limits prior to buffering.
- [ ] Hash/HMAC artifacts privacy-reviewed; no casual unsalted email hashing.
- [ ] HMAC keys, scopes, and rotation managed outside artifacts; keys never logged.
- [ ] Kafka topics/keys/headers/values all classified.
- [ ] RabbitMQ routing keys/DLQ payloads covered by matching policies.
- [ ] Evidence distinguishes outbox intent, broker ack, consumer observed, and applied.
- [ ] Negative assertions await quiescence or state explicit observation windows.
- [ ] SQL/JPA logs omit bind parameters and sensitive entities.
- [ ] DB evidence reflects committed state at the proper transaction boundary.
- [ ] Spring `@Transactional` test threads never misused to infer worker commits.
- [ ] Spring MockMvc never enables `andDo(print())` on sensitive requests.
- [ ] WebTestClient/RestAssured error diagnostics audited and constrained.
- [ ] WireMock/MockWebServer recorded journals never uploaded raw.
- [ ] Testcontainers startup/driver logs expose no credentials.
- [ ] OpenTelemetry attributes, HTTP URLs, SQL statements, and exception messages filtered.
- [ ] JUnit `TestWatcher`/test reporters accept only safe observations.
- [ ] Test artifact filenames generated by the system, never from requests.
- [ ] Collectors scoped per test invocation/scenario ID.
- [ ] Workers/async callbacks never write to closed collectors or other tests' collectors.
- [ ] Evidence rows/bytes/files bounded.
- [ ] Artifact serialization/write failures never fall back to raw bodies.
- [ ] Artifacts include schema version, safe test alias, and observed stage.
- [ ] When tests fail prior to capture, attach only safe minimal failure metadata.
- [ ] Synthetic canaries cover headers, bodies, nested JSON, message headers, filenames, and exceptions.
- [ ] Canary tests verify artifacts, CI console, JUnit XML, and traces.
- [ ] Real secrets/PII never used as canaries.
- [ ] Artifact uploaders select only explicit sanitized directories/file patterns.
- [ ] CI runners/fork PR trust boundaries enforce least privilege.
- [ ] Artifacts have proper ACLs, never auto-published simply for being masked.
- [ ] Retention/deletion/backups and leak-response procedures defined.
- [ ] Screenshot/HAR/PCAP/full-workspace uploads restricted or governed separately.
- [ ] Tests include synthetic fixtures and replay info sufficient to debug without raw PII.
- [ ] HTTP/database/message assertions verify exact domain invariants alongside evidence.
- [ ] CI workers use isolated tenants/scenarios/topics/prefixes and owner-scoped cleanup.
- [ ] Background producers/consumers stop before cleanup and attachment finalization.
- [ ] Tests pass isolated, full-suite, and parallel without mixing evidence.
- [ ] Reports separate observed facts, unobserved paths, and boundary-accurate conclusions.

## Conclusion

**Good evidence is not the most data—it is the minimum data that proves which boundary failed an assertion.** An integration test must verify requests, responses, database commits, and message deliveries with strong assertions, while artifacts keep only **safe projections** such as HTTP status, allowlisted error codes, operation aliases, item counts, transaction outcomes, and event types. Never treat raw bodies, tokens, cookies, emails, filenames, or exception messages as the default debugging strategy.

In **JUnit, Spring TestContext, and Testcontainers**, wire the path **in-memory capture → allowlisted projection → canary validation → bounded artifact → controlled CI upload**, while auditing consoles, JUnit XML, traces, mock server journals, and broker logs. Scope watchers/collectors per scenario, keep workers from cross-contaminating or attaching post-teardown payloads, and separate returned responses, committed outboxes, broker acks, and consumer applications.

When facing hard-to-reproduce bugs, prefer **synthetic fixture seeds, minimized counterexamples, safe event correlation, and committed-state evidence**; if raw inputs are strictly required, route them through a dedicated policy-protected channel. This preserves the diagnostic power of CI integration tests without turning a business bug into **a sensitive data leak across your test infrastructure**.
