# Streaming, Payload Caching, and Operations That Consume the Data Stream

In Spring Web Services, a SOAP payload can be accessed via `Source`, `Result`, DOM, StAX, or JAXB objects. These APIs can process the same XML, yet **how the payload is read determines whether the message can be read again, whether data gets materialized into memory, and whether the endpoint can continue processing after an interceptor**.

This lesson belongs to the **Performance and Operations** chapter of the `SPRING_WEB_SERVICES` module. The module covers contract-first SOAP development with XSD/WSDL, JAXB, endpoints, and SOAP clients, along with handling SOAP Faults, interceptors, XML security, WS-Security, TLS/certificates, and compatibility testing. Streaming optimizations must preserve the contract, security check ordering, and endpoint/client behavior.

**Three concepts to keep separate:**

- **Streaming API:** the consumer reads content incrementally via a stream/cursor instead of requiring a full DOM tree or byte array.
- **Payload caching:** the message implementation retains the read/materialized payload so subsequent accesses can read it again.
- **End-to-end streaming:** from HTTP transport to message factory, interceptors, endpoint, business sink, and response, nothing forces holding the entire payload in RAM. A single materializing layer is enough to defeat the end-to-end goal.

Examples target Java 17+, Spring-WS 4.1.x, Spring Framework 6.x, and Apache Axiom when using `AxiomSoapMessageFactory`. Verify APIs and configuration against your actual version. There is no additional SPECIAL_NOTE for this lesson.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Source`, `Result`, DOM, SAX, StAX, and JAXB in the SOAP processing path.
2. Explain why payloads can be one-shot or repeatable and why the first read consumes the stream.
3. Understand SAAJ vs. Axiom differences, especially `payloadCaching`, attachment caching, and cache thresholds.
4. Recognize operations that consume payloads: XPath, logging, validation, transforms, JAXB unmarshalling, interceptors, and endpoint mappers.
5. Design a single-pass payload reading pipeline while preserving security and validation invariants.
6. Decide when caching/re-reading is needed and when streaming can be used.
7. Use `WebServiceTemplate` callbacks/extractors and repeatable client resources with proper lifecycle management.
8. Measure heap, allocations, latency, GC, temp disk, and backpressure instead of guessing from API names.
9. Test read-once behavior, large payloads, mid-stream failures, concurrent load, and SOAP compatibility.

## 1. Which Layers Does a Payload Traverse?

~~~mermaid
flowchart LR
    A["HTTP socket / TLS"] --> B["Message sender / servlet"]
    B --> C["SOAP message factory"]
    C --> D["SOAP Envelope + Header + Payload"]
    D --> E["Endpoint interceptors"]
    E --> F["Endpoint mapping / adapter"]
    F --> G["JAXB / Source / DOM / StAX"]
    G --> H["Application service"]
    H --> I["Response marshalling"]
    I --> J["SOAP serialization"]
    J --> K["HTTP response"]
~~~

Each layer can hold HTTP buffers, parse Header/Body, materialize a DOM/OM tree, drain a Source during logging/validation/XPath, convert JAXB into an object graph, or copy into `byte[]`/`String`/`ByteArrayOutputStream`. Therefore, **you cannot look at an endpoint signature taking `Source` and conclude the entire path is streaming**.

### 1.1. Two Categories of Cost

| Category | Examples | Impact |
| --- | --- | --- |
| Memory | DOM nodes, Axiom OM tree, JAXB graph, byte[], log strings | Heap peak, allocations, GC |
| I/O and CPU | XML parsing, canonicalization, validation, copying, disk cache | Latency, throughput, thread occupancy |
| Re-read | Caching payload or serializing then re-parsing | Extra CPU/copying, enables multiple consumers |
| Backpressure | Slow client/backend holding stream open | Ties up request threads, sockets, buffers, or temp files |

With payload size `P` and `C` concurrent requests, if each request materializes the payload once, raw payload memory alone approximates `C × P`; DOM/JAXB representations and copies push actual usage higher. This is a capacity estimate, **not an exact heap prediction formula**.

### 1.2. Streaming Is More Than Small Buffers

True streaming requires bounding actual bytes, XML size/depth, concurrent requests, timeouts, attachment counts/bytes, temp storage, and how long consumers hold streams open. A stream reading in 8 KiB chunks can still cause a DoS if thousands of streams run concurrently or total bytes are unbounded.

## 2. Source, Result, and XML Reading Models

`Source` and `Result` are JAXP abstractions; they do not dictate a single memory strategy. The concrete implementation determines where the data lives and whether it can be re-read.

| Type | Role | Characteristics |
| --- | --- | --- |
| `StreamSource` | XML source from InputStream/Reader/system ID | Stream is typically one-shot; system ID can trigger a resolver if external access is not locked down |
| `SAXSource` | XML via SAX XMLReader/InputSource | Event-driven if the handler does not retain the whole tree |
| `StAXSource` | Source from XMLStreamReader/XMLEventReader | Forward-only cursor/event stream; usually cannot rewind |
| `DOMSource` | Source from a DOM Node | Payload is already materialized as an in-memory tree |
| `StreamResult` | Write XML to stream/writer | Can write incrementally; destination might still be an in-memory buffer |
| `DOMResult` | Write XML into DOM | Builds an in-memory tree |
| `SAXResult` | Write XML as events | Consumer can process sequentially |
| JAXB object | Object mapping | XML already parsed into an object graph; raw payload stream is gone |

### 2.1. StreamSource Does Not Guarantee a Repeatable Stream

~~~java
InputStream input = obtainRequestStream();
Source source = new StreamSource(input);

// The first consumer may read all the way to EOF.
transformer.transform(source, new StreamResult(output));

// Never assume source can be transformed a second time.
~~~

A typical `InputStream` only moves forward; `mark/reset` is not always supported and should not be relied upon as an implicit contract. If two consumers are needed, explicitly decide whether to cache/copy into storage or structure a single read that fans out safely.

### 2.2. DOMSource Is Convenient but Memory-Hungry

DOM is useful when you need random access, multiple XPath evaluations, node mutations, or signature processing requiring a tree. However, all nodes/attributes/text carry object overhead. With large payloads or high concurrency, DOM can consume several times the wire XML byte size. Use it when tree capabilities are needed and payloads are reasonably bounded; measure with production-like XML shapes.

### 2.3. StAX/SAX Suit Sequential Processing

A StAX cursor reads events step by step. A SAX handler processes start/text/end events. Both reduce the need to build an entire XML tree, though a handler can still accumulate all data into a list/String/byte array. Streaming parsers require namespace-aware logic, state machines, and limits; never parse XML using tag substring matching.

## 3. One-Shot, Repeatable, and Payload-Consuming Operations

### 3.1. Operations That Can Consume the Payload

- `Transformer.transform(source, result)`.
- JAXB `Unmarshaller.unmarshal(source)`.
- XPath evaluation on an uncached Source.
- Schema validators reading the input stream.
- Logging interceptors serializing the payload into a String/bytes.
- Custom interceptors calling `getPayloadSource()` and reading until EOF.
- Endpoint adapters converting the payload into a JAXB object.

Not every method call consumes the payload if it only inspects Headers/metadata; however, **never guess from the method name**. Check the concrete implementation and version.

### 3.2. Classification Table

| Operation | May Read Full Body? | Consequence |
| --- | --- | --- |
| Reading SOAP Header | Usually no need to consume payload | Often safe alongside body streaming |
| Reading attachment metadata | Does not necessarily read attachment bytes | Implementation-dependent |
| Payload logging | Usually reads/serializes payload | Risk of consuming or materializing |
| XPath on payload | Parses relevant XML portion | May read everything and cache a tree |
| XSD validation | Reads XML to validate | Can consume Source |
| JAXB unmarshalling | Reads document to build objects | One-shot Source is consumed |
| Transform Source → DOMResult | Reads source, builds DOM | Materializes full payload |
| Transform Source → StreamResult | Reads source, writes target | Can stream if transformer does not buffer |
| Endpoint receiving JAXB object | XML parsed before method call | Business method no longer sees raw stream |
| Endpoint receiving Source | May receive a consumptive source | Depends on adapter/message factory |

If the payload must pass through a validator, audit logger, and JAXB unmarshaller, three independent consumers might not be able to read the same one-shot Source. Calling `getPayloadSource()` multiple times does not prove each call yields a fresh stream.

### 3.3. Three Strategies When Multiple Consumers Are Needed

1. **Single consumer pipeline:** combine validation/inspection/transformation into one pass if ordering and security semantics permit.
2. **Bounded cache:** materialize the payload to memory/disk so consumers can re-read; enforce a hard size limit.
3. **Durable staging:** copy with a bounded buffer to private file/object storage, then open a fresh stream per consumer; manage ownership/cleanup.

Do not cache every request unboundedly just to avoid closed-stream errors. Nor should you drop validation/signature checks just to achieve streaming. Security and contract validation remain prerequisites before business processing.


## 4. SAAJ and Axiom: Where Does Payload Caching Happen?

Spring-WS uses `WebServiceMessageFactory` to create SOAP messages from the transport. Two common implementations are `SaajSoapMessageFactory` and `AxiomSoapMessageFactory`. Choosing a factory affects how XML is parsed, retained, and re-read.

### 4.1. SAAJ: Message Tree and DOM-Oriented Processing

SAAJ is based on the SOAP with Attachments API for Java. In common usage, the SOAP Envelope/Header/Body are represented by a tree-based SAAJ message model; payload access goes through DOM/SOAP APIs. This offers broad compatibility and fits many traditional interceptors/handlers.

- Getting a `Source` from a SAAJ message does not imply transport-to-endpoint zero-copy.
- When you need to inspect/modify SOAP nodes, SAAJ is generally straightforward to integrate.
- For large payloads, measure peak memory and allocations across the message factory, logging, JAXB, and serialization.
- There is no Axiom-equivalent `payloadCaching` setter on `SaajSoapMessageFactory`; do not copy Axiom configuration onto SAAJ.

### 4.2. Axiom: XML Model Supporting Deferred Building

Apache Axiom provides an object model supporting lazy/deferred building and streaming-oriented access. Spring-WS integrates with it via `AxiomSoapMessageFactory`. Axiom can keep the payload unbuilt until a consumer requests it; however, when an operation requires random access/serialization/re-reading, the model may need to build/cache the relevant portion.

Axiom is valuable when the processing path is designed for streaming. It **does not automatically** make every endpoint/interceptor streaming. XPath, JAXB unmarshalling, DOM conversion, or a payload logger can still force reading/building the payload.

### 4.3. payloadCaching Is SOAP Payload Caching

`AxiomSoapMessageFactory.setPayloadCaching(boolean)` controls whether the payload is cached to support multiple accesses. When enabled, Axiom retains/builds the payload so subsequent operations can re-access it. When disabled, payload access favors streaming/forward-only behavior; the first consumer can make the payload unavailable to subsequent consumers.

Java configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.axiom.AxiomSoapMessageFactory;

@Configuration(proxyBeanMethods = false)
class AxiomMessageConfig {

    @Bean
    AxiomSoapMessageFactory soapMessageFactory() {
        AxiomSoapMessageFactory factory =
            new AxiomSoapMessageFactory();

        // false: choose one-pass payload access.
        // Use only if interceptors/endpoints do not need to re-read.
        factory.setPayloadCaching(false);
        return factory;
    }
}
~~~

This is an illustrative config. The Axiom dependency must be compatible with your project's Spring-WS/Spring Framework version, and the message factory bean must actually be wired into the SOAP servlet/client. If Boot auto-configuration or another config creates a separate factory, editing a bean in the wrong place may not change runtime behavior.

### 4.4. When to Enable and When to Disable?

| Scenario | Recommended Direction |
| --- | --- |
| Multiple interceptors read the payload | Caching may be required |
| Endpoint mapping/validation/XPath relies on re-reads | Keep cache or redesign pipeline intentionally |
| Single endpoint consumer reads body sequentially | Consider turning cache off |
| Large payloads, high throughput, one-pass processing | Axiom payloadCaching off can reduce buffering |
| Logging interceptor reads body before endpoint | Cache or drop payload logging; do not disable cache blindly |
| Signature/validation needs multiple steps | Check WSS4J/parser behavior first; never drop security to stream |
| Code requires DOM/random access | Cache/tree model is a better fit |
| Client retries/re-reads same request | Use a repeatable source or rebuild message; server-side cache does not make source InputStream repeatable |

There is no universal default. Start from correct behavior and contract/security, then benchmark a representative profile. Do not disable payload caching simply because heap looked lower in a test without real validators/logging.

### 4.5. payloadCaching Differs from attachmentCaching and Thresholds

`AxiomSoapMessageFactory` provides separate settings for payloads and MIME attachments:

| Setting | Controls | Does Not Mean |
| --- | --- | --- |
| `payloadCaching` | Caching/read strategy for the SOAP XML payload | Not a payload size limit |
| `attachmentCaching` | Attachment content caching per Axiom mechanism | Not file scanning/security |
| `attachmentCacheThreshold` | Memory threshold before attachment cache spills to disk per implementation | Not a hard upload size limit |
| `attachmentCacheDir` | Directory used for attachment cache/spill when supported | Not a durable document store |

Do not confuse a threshold with a file size limit. A 200 MiB attachment can still be accepted if there is no hard limit in transport/application code, even when the threshold is 64 KiB. Always count actual decoded bytes and enforce total/single-part limits independently.

### 4.6. Disabling Payload Caching Can Break Subsequent Interceptors

Consider this chain:

~~~text
1. LoggingInterceptor reads payload into a String
2. PayloadValidatingInterceptor validates payload
3. Endpoint adapter unmarshals JAXB
~~~

If the message factory/payload access is forward-only and the logging interceptor already consumed the body, validation or JAXB may receive an empty payload/EOF. With some message factories/pipelines, providers may cache/copy differently; therefore, **reproduce with the exact factory, order, and version**, rather than treating this pseudocode as universal behavior.

When configuring `payloadCaching=false`, audit each component:

- Does it call `getPayloadSource()` or transform the payload?
- Does it read the Source more than once?
- Does endpoint mapping based on payload root read before interceptors?
- Do the validation interceptor and WSS4J need replay/canonicalization?
- Does logging serialize the body while still expecting the endpoint to read it again?
- Do response interceptors or client extractors have the same issue outbound?

If a second consumer exists, you must cache, redesign into a single pass, or copy into a bounded replayable representation.

## 5. Operations That Often Break Streaming Unintentionally

### 5.1. Logging the Full SOAP Payload

Anti-pattern example:

~~~java
Source source = message.getPayloadSource();
String xml = transformToString(source);
log.info("SOAP request: {}", xml);
~~~

Turning the payload into a String reads/serializes the payload and creates an extra heap copy. It can also leak PII, access tokens, UsernameTokens, payment data, or documents. Do not leave body logging enabled in production as a default diagnostic tool.

Replace it with non-sensitive structured metadata: operation QName, message size, elapsed time, correlation ID, and fault category. If payload sampling is truly required, use allowlists, masking, size caps, retention/access controls, and time-boxed activation.

### 5.2. XPath and DOM Conversion

XPath evaluation typically requires navigating an XML model. Depending on the implementation, it may build a payload tree or parse the entire source. Running multiple independent XPath queries can cause repeated work if the payload is not cached.

If only a few fields are needed for routing/metrics, consider a single-pass parser or defined SOAP Header metadata, but never parse raw XML via string matching. Do not use XPath/logging to read content holding security tokens before trust/authorization policy allows it.

### 5.3. XSD Validation and JAXB Unmarshalling

Both validation and unmarshalling must read the XML. If both run sequentially on a one-shot source, ensure the framework/provider manages caching/replay or design the pipeline explicitly. Do not remove `PayloadValidatingInterceptor` just to fix an EOF error; schema validation may be a contract requirement.

Sensible patterns:
- Use a caching message factory/pipeline when validation and JAXB are two separate consumers.
- Or use a single parse pipeline with integrated validation, only when explicitly supported by the framework and contract.
- Or stage the payload with a byte limit and open separate streams for validator and unmarshaller.

### 5.4. Interceptor Order Changes Semantics

Spring-WS endpoint interceptors run during request and response phases. If an interceptor reads the body, it can affect later interceptors. If an interceptor mutates the payload, the endpoint may see content different from what was logged or validated. Agree on ordering and invariants:

| Phase | Activity | Rule |
| --- | --- | --- |
| Inbound request | Authentication/security checks | Do not log secrets; verify before business processing |
| Request validation | XSD/contract checks | Downstream payload consumers must still work |
| Observability | Metadata/metrics | Prefer Headers/metadata over the whole Body |
| Endpoint | JAXB/Source mapping | Process only payloads that passed required checks |
| Response | Mapping/validation/signing | Do not consume response before serialization/transport |

This is a conceptual order; concrete ordering depends on your actual interceptor chain and endpoint mapping. WS-Security requires parsing, decrypting, and verifying parts; do not place logging ahead of security where it exposes plaintext or bypasses verification.


## 6. Streaming in SOAP Clients with WebServiceTemplate

`WebServiceTemplate` provides overloads for `Source`/`Result` and callbacks/extractors. These APIs give the application finer control over XML sources/targets than always marshalling the whole request into a JAXB object; however, **the message factory, transport sender, and transformer still dictate whether buffering/copying happens**.

### 6.1. Sending a Source and Writing Response to a Stream

Illustrative client example reading a request from a file and writing the response to a staging file:

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import org.springframework.ws.client.core.WebServiceTemplate;

public void exchangeXml(
        WebServiceTemplate template,
        Path requestXml,
        Path responseStaging) throws Exception {

    try (InputStream requestIn = Files.newInputStream(requestXml);
         OutputStream responseOut =
             Files.newOutputStream(responseStaging)) {

        var request = new StreamSource(requestIn);
        var response = new StreamResult(responseOut);

        boolean received = template.sendSourceAndReceiveToResult(
            "https://partner.example.test/soap/orders",
            request,
            null,
            response);

        if (!received) {
            throw new IllegalStateException(
                "SOAP response was not received");
        }
    }
}
~~~

This example uses the overload taking URI, request Source, callback, and Result; verify the exact overload signature against the Spring-WS version your project compiles against. `responseStaging` must be a private file with proper permissions, quotas, cleanup, and partial-output handling on failure. Never write directly to a caller-supplied path.

This is **not a zero-copy guarantee**: the framework may transform Source into a message payload, the message factory may build/cache, the HTTP sender may buffer, and the response Result does not reflect transport buffering. The example merely avoids forcing the application to construct a full JAXB graph or byte array.

### 6.2. Callbacks and Extractors

- `WebServiceMessageCallback` is used to customize the outgoing message, such as setting SOAP Action or custom headers.
- `WebServiceMessageExtractor<T>` processes the response message and returns an application value.
- If the extractor calls `getPayloadSource()` and transforms to a `StreamResult`, it must still manage one-shot Source and output lifecycles.
- Do not retain `WebServiceMessage`, `Source`, `InputStream`, or `Result` beyond the callback/extractor if the implementation only guarantees validity during the exchange.

Conceptual extractor example:

~~~java
WebServiceMessageExtractor<Path> extractor = message -> {
    Path staged = createPrivateStagingFile();

    try (OutputStream out = Files.newOutputStream(staged)) {
        transformer.transform(
            message.getPayloadSource(),
            new StreamResult(out));
    }

    return staged;
};

Path responseFile = template.sendSourceAndReceive(
    endpointUri,
    requestSource,
    requestCallback,
    extractor);
~~~

`createPrivateStagingFile`, `transformer`, `endpointUri`, `requestSource`, and `requestCallback` are assumed application dependencies/code. Production code needs staged-file cleanup on transform errors, quotas, and validation before promoting the file to durable storage. An extractor must not return an `InputStream` already closed by try-with-resources.

### 6.3. Repeatable Request Sources for Retries

A request Source backed by an `InputStream` can usually be read only once. If the HTTP sender or application needs to replay it:

- Re-open the input file for each send attempt; the source file must remain intact until the exchange completes.
- For dynamically generated payloads, recreate the Source from durable data or a factory capable of opening a fresh stream.
- For small bodies, a bounded byte array can work if a strict size cap is enforced.
- Do not reuse an already-consumed `InputStreamResource`/`StreamSource` as a retry source.
- Only retry idempotent operations or operations carrying a business idempotency key; a transport timeout does not prove the server did not commit.

**Repeatable input** means the ability to open a fresh stream from the same underlying data, not calling `reset()` on arbitrary streams.

### 6.4. Client JAXB vs. Source

| Invocation Style | Advantages | Cost / Considerations |
| --- | --- | --- |
| `marshalSendAndReceive(JAXB object)` | Easy to use, type-safe, clear contract mapping | XML/object graph and serialization overhead |
| `sendSourceAndReceive...` | Direct control of source/result and sequential XML handling | Stream, validation, error, and one-shot lifecycle management |
| `WebServiceMessageExtractor` | Full control over response reading | Extractor may consume payload; do not retain message after exchange |

Do not rewrite every SOAP client to raw Source just because some payloads are large. JAXB fits structured business requests/responses with reasonable bounds. Streaming XML fits large, opaque payloads or pass-through to a sink where a full object graph is unnecessary.


## 7. Server-Side Streaming and Endpoint Lifecycle

### 7.1. Endpoint Receiving a JAXB Object

~~~java
@PayloadRoot(
    namespace = "urn:example:documents:v1",
    localPart = "ImportDocumentRequest")
@ResponsePayload
public ImportDocumentResponse importDocument(
        @RequestPayload ImportDocumentRequest request) {

    // The framework has already unmarshalled XML into an object before calling this method.
    return service.importDocument(map(request));
}
~~~

This approach makes the contract explicit and simplifies validation/business mapping. However, if the request carries huge `byte[]`, `List`, nested JAXB objects, or giant text fields, the object graph can occupy significant heap. `@RequestPayload` by itself does not imply data is streamed into the service.

### 7.2. Endpoint Receiving Source Needs a One-Pass Contract

For opaque payloads or sequential XML processing, an endpoint can accept `Source`/a source type supported by the endpoint adapter:

~~~java
@PayloadRoot(
    namespace = "urn:example:documents:v1",
    localPart = "ImportDocumentRequest")
@ResponsePayload
public Source importDocument(@RequestPayload Source payload) {
    // Example: pass through a resource-bounded parser/transformer.
    // Do not read payload in an earlier interceptor if the factory is one-pass.
    return responseSourceFor(service.process(payload));
}
~~~

This is a **skeleton**, not a guarantee that every endpoint adapter/factory combination supports `Source` identically. Check mapping, argument resolvers, message factory, and Spring-WS version. `Source` may still be a `DOMSource` or a pre-built/cached source; inspect the runtime type and profile before concluding it streams.

### 7.3. Do Not Pass a Stream Out of Request Scope Without Staging

Never return an `InputStream` obtained from the request payload for a background job to read after the endpoint returns. The message context, HTTP request, or Axiom builder may already be closed or consumed. For asynchronous processing:

1. Copy the bounded stream into private staging/durable object storage within the request lifetime.
2. Compute size/hash and persist job metadata/state consistently.
3. Enqueue the job only after staging is durably stored.
4. Have the worker open a **new stream** from staging.
5. Clean up according to ownership/TTL and run crash reconciliation.

Do not place message-context `Source`/`InputStream` instances onto a queue.

### 7.4. Response Streaming Also Needs Control

Large responses can be materialized during JAXB marshalling, response interceptors, `DOMResult`, or the HTTP layer. Consider Source/streaming message support when allowed by the framework/provider, while preserving SOAP envelope, namespaces, fault handling, and security profiles. If the response is signed with WS-Security, the signature engine may need to canonicalize/reference parts, increasing buffering/CPU; **do not assume XML signing and zero-copy are always compatible**.

## 8. Backpressure, Cancellation, and Timeouts

Streaming lowers memory when consumers read/write incrementally, but can tie up resources for longer durations. Server threads may stay occupied while a slow client uploads or a slow storage backend drains.

| Control | Purpose |
| --- | --- |
| Max request/response bytes | Cap total payload size |
| Read/connection timeouts | Prevent streams from hanging indefinitely |
| Request concurrency/bulkhead | Limit simultaneous active streams |
| Bounded queue | Prevent unbounded job accumulation |
| Storage write timeout/quota | Handle slow or full disk/object store |
| Client disconnect/cancellation | Close streams and abort work when safe |
| Retry/idempotency | Avoid duplicating side effects when outcome is unclear |

An upload thread blocked waiting on slow storage still holds a socket, buffers, and request context. Measure **throughput by payload size and concurrency**, not only requests/second on tiny SOAP messages.


## 9. Attachment Streaming and MIME Caching

SOAP can carry binary data via SwA or MTOM/XOP. XML payloads and MIME attachments have separate caching and lifecycles.

### 9.1. Reading Attachments Without Allocating a Byte Array

With the Spring-WS MIME API, `Attachment.getInputStream()` allows streaming bytes:

~~~java
Attachment attachment = requireAttachment(message, contentId);

try (InputStream in = attachment.getInputStream()) {
    copyWithLimitAndDigest(
        in,
        privateStagingPath,
        maxAttachmentBytes);
}
~~~

`requireAttachment`, `copyWithLimitAndDigest`, `privateStagingPath`, and `maxAttachmentBytes` are assumed application helpers. `copyWithLimitAndDigest` needs a bounded buffer, counts actual bytes, aborts when exceeding the limit, computes a digest in the same pass, and cleans up partial files on error.

Do not use `attachment.getSize()` as a hard limit: size metadata can be unknown or differ from actual decoded bytes. Only a controlled stream read confirms true size.

### 9.2. Attachment Cache Differs from Payload Cache

- `payloadCaching` governs the SOAP XML Body.
- `attachmentCaching` and threshold govern attachment caching/spilling per Axiom implementation.
- The attachment cache directory must be private, quota/inode monitored, and cleaned up per lifecycle/provider.
- Threshold is merely a memory-to-disk policy; hard upload sizes, total request size, and file scanning must still be enforced by the application/gateway.

Do not assume an attachment stream can be re-opened multiple times when caching is off. If retries, scanning, and persistence must read independently, stage durably to file/object storage or use an application-managed repeatable source.

### 9.3. MTOM Does Not Automatically Mean Zero-Copy

MTOM/XOP avoids inline Base64 text in XML, cutting wire expansion and potentially improving memory/CPU. Still, serializers, SAAJ/Axiom, MIME parsers, `DataHandler`, HTTP senders, and attachment handlers can buffer or copy bytes. Always measure heap/disk with your exact provider, threshold, and attachment sizes.

## 10. Operational Profiles by Workload

| Profile | Characteristics | Guidance |
| --- | --- | --- |
| Small business messages | Small XML, JAXB, multiple validations/interceptors | Caching/re-read is usually simpler |
| Large XML document | Big body, sequential, little random access | Axiom one-pass if pipeline supports it |
| Binary attachment | Small XML metadata, large files | Attachment cache/spill + hard size quota + private staging |
| WS-Security heavy | Signing/encryption, multiple references | Prioritize correct security; benchmark tree/cache behavior |
| Pass-through gateway | Minimal business mapping, forwards payloads | Streaming Source/Result if transport/message factory support it |
| Audit/debug mode | Content visibility needed | Metadata-first; controlled sampling, never full Body by default |

A single `payloadCaching=false` setting cannot be applied app-wide if some operations still rely on XPath/JAXB re-reads. Separate message factory/endpoint profiles if your servlet topology permits; never mutate shared singleton configuration per request.


## 11. Measuring Performance and Tracking Resources

### 11.1. Metrics by Payload Size and Concurrency

Track at minimum:

| Metric | Why It Matters |
| --- | --- |
| Request/response bytes histogram | Actual payload size distribution |
| In-flight SOAP requests | Real concurrency |
| Heap used/committed and allocation rate | Peak memory and churn |
| GC pause/time | Latency impact |
| Process RSS/container memory | Native buffers and off-heap memory |
| Request/response duration histogram | p50/p95/p99 by size class |
| XML parse/validation duration | Parser and XSD cost |
| Bytes copied and copy duration | Detect multiple materializations |
| Temp disk bytes/inodes | Axiom attachment cache/staging |
| Open file descriptors | Stream/resource leaks |
| Fault count by layer | Validation, parse, timeout, transport, business |
| Executor/connection pool saturation | Backpressure and queue buildup |

Metric labels must remain low-cardinality: operation, schema version, payload size bucket, result class. Never use raw requestId, customerId, filename, tokens, or XML content as labels.

### 11.2. Benchmarks Must Simulate the Real Path

A benchmark calling only `StreamSource → StreamResult` on a transformer does not reflect Spring-WS end-to-end. Include:

1. Actual HTTP transport and SOAP message factory.
2. Exact SAAJ or Axiom implementation and payloadCaching profile.
3. Production-like interceptor chain including security, validation, and observability.
4. Endpoint mapping/JAXB or Source processing.
5. SOAP response marshalling and HTTP serialization.
6. Production-like payload size distribution and request concurrency.
7. Cold/warm key caches, TLS, WS-Security, and attachment profiles if used.

Compare cache on/off profiles, small/medium/large payloads, and 1/10/peak concurrency. Measure heap/RSS/GC/latency/throughput and temp I/O, not just single-request latency.

### 11.3. Rough Sizing Formula

~~~text
C = concurrent requests
P = average in-memory payload representation bytes per request
B = per-request stream buffer
T = temporary attachment spill/staging bytes
H = other heap (JAXB, XML nodes, application objects, runtime)

Approximate heap pressure ≈ C × (P + B) + H
Approximate temp pressure ≈ concurrent staged/spilled bytes + retained files
~~~

This is a directional model. `P` depends on tree/object overhead, encoding, and duplicate copies; `H` varies with load. Use load tests and heap profiles to establish empirical coefficients, leaving headroom for GC, bursts, and rolling deploys.

### 11.4. Signs That Streaming Is Broken

- Heap grows nearly linearly with payload size × concurrency.
- Allocation profiles show heavy `byte[]`, `char[]`, DOM nodes, or JAXB objects.
- p99 jumps sharply when SOAP body logging or an XPath interceptor is enabled.
- Disabling cache causes empty payload/EOF errors in downstream interceptors.
- Temp directory usage, inodes, or open file descriptors climb after every batch.
- Throughput drops when scanners/object stores slow down and in-flight requests pile up.
- Small payloads succeed while a few concurrent large requests trigger OOM.

## 12. Common Mistakes and How to Fix Them

| Anti-Pattern | Issue | Fix |
| --- | --- | --- |
| Calling `readAllBytes()` on request | Buffers entire payload | Bounded streaming/staging |
| Converting entire payload to String for logging | Duplicates heap, leaks PII/secrets | Metadata-first, redaction |
| Disabling payloadCaching while keeping multiple body consumers | Later consumer hits EOF/empty payload | Cache or redesign into one-pass |
| Treating payloadCaching as an upload size limit | Does not cap bytes | Independent hard limit |
| Treating attachmentCacheThreshold as a file-size limit | Threshold only controls cache/spill | Count actual decoded bytes |
| Using SAAJ and expecting zero-copy | Tree-oriented message model | Measure memory or evaluate Axiom |
| Using Axiom and assuming zero-copy | XPath/JAXB/DOM still materialize | Profile interceptors and endpoint |
| JAXB `byte[]` for very large files | Object retains full binary | DataHandler/attachment stream + staging |
| Retaining Source/Stream after endpoint returns | Message context may already be closed | Copy to durable storage |
| Retrying with an already-consumed stream | Empty/broken request body | Open a new stream from repeatable source |
| Using DOMResult for large payloads | Full tree in memory | StreamResult if downstream accepts it |
| Dropping XSD/WS-Security to optimize | Weakens contract/security | Safe pipeline, proper benchmarks |
| Logging SOAP plaintext before security verify | May expose untrusted data | Metadata/redaction and proper security order |
| Unbounded concurrency | Many streams hold buffers/sockets | Bulkheads/backpressure |
| Wiping shared temp dir after each request | Deletes another request's files | Per-request ownership + TTL reaper |

## 13. Testing Strategy for Streaming and Payload Caching

### 13.1. Test Matrix

| Test | Setup | Expected Outcome |
| --- | --- | --- |
| Payload cache on, multiple consumers | Logging/validation/JAXB chain | Every consumer receives valid payload |
| Payload cache off, single consumer | Axiom + one-pass endpoint | Sequential read succeeds |
| Payload cache off, two consumers | Validator then logger/mapper | Proves EOF or validates redesign/cache |
| Large payload | Stepwise size increases | Heap/RSS within budget |
| Concurrent uploads | Ramp concurrency to peak | Backpressure, no OOM |
| Client disconnect mid-stream | Abort upload/download | Stream/file cleanup |
| Disk full during spill | Small temp quota | Controlled failure, partial cleanup |
| SOAP Body logging | Compare on/off | Quantify duplicate allocations and latency |
| JAXB vs. Source | Identical payload | Compare memory, latency, behavior |
| MTOM attachment | Increasing binary sizes | Cache/staging honors quota |
| WS-Security enabled | Real signature/encryption | Measure CPU/memory, keep verification |
| Interceptor order | Controlled logger/validator swap | Detect stream consumption |
| Outbound retry | Repeatable file source | Re-sent payload matches original |
| Switching message factory | SAAJ vs. Axiom | Compare compatibility and resources |

### 13.2. Explicitly Testing One-Shot Payloads

Create a test Source/stream that detects a second read rather than relying on an InputStream that happens to support mark/reset. Example helper:

~~~java
final class ReadOnceInputStream extends FilterInputStream {
    private boolean opened;

    ReadOnceInputStream(InputStream delegate) {
        super(delegate);
    }

    @Override
    public int read(byte[] bytes, int offset, int length)
            throws IOException {
        return super.read(bytes, offset, length);
    }

    void assertConsumed() {
        // In tests, track EOF/close in a dedicated wrapper.
    }
}
~~~

This is only an illustrative skeleton; a complete test should wrap and track EOF/close and throw if the provider attempts to re-open the underlying source after consumption. Test two consumers in production order and assert the second payload remains intact **when** caching is enabled, or that the pipeline has only one consumer when caching is off.

### 13.3. Measuring Heap and Allocations

- Warm up the JVM, serializer, JAXB context, TLS, and crypto providers before measuring.
- Run multiple rounds with fixed payloads and increasing concurrency.
- Capture heap histograms/JFR allocations, GC pauses, and RSS/container memory.
- Record actual bytes read/written, temp file counts/sizes, and durations.
- Compare `payloadCaching=true/false` profiles on the same message factory and chain.
- Repeat across the matrix with body logging, XSD validation, XPath, and WS-Security toggled.
- Define acceptance thresholds before benchmarking; do not pick a profile based on a single favorable run.

## 14. Pre-Production Checklist

1. **Message factory:** Is runtime actually using SAAJ or Axiom? Did you verify the bean/message factory used by the real servlet/client?
2. **Payload cache:** Does payloadCaching match consumer count and interceptor order?
3. **One-shot:** Does any interceptor/logger/validator read the payload before the endpoint? Who is the first consumer?
4. **Attachments:** Are attachment caching/thresholds/temp directories separated from hard upload limits, quotas, and malware scanning?
5. **Bounds:** Are request bytes, XML depth/size, attachment counts, concurrency, and timeouts all bounded?
6. **JAXB:** Are large `byte[]`/`String`/`List` fields or object graphs materializing all data?
7. **Client source:** Do retries open fresh streams from a repeatable source? Does the source file stay alive until the send completes?
8. **Async:** Are message-context Sources/InputStreams never kept past the request? Is staged data durable before enqueueing?
9. **Security:** Have WS-Security, signature coverage, and XSD validation been preserved without shortcuts?
10. **Observability:** Are full SOAP bodies/credentials excluded from logs? Are metrics low-cardinality and tracking size/latency/heap?
11. **Backpressure:** Are bulkheads, bounded queues, disk quotas, and client-disconnect behavior in place?
12. **Benchmarks:** Did you test SAAJ/Axiom, cache on/off, payload size distributions, attachments, security, and peak concurrency?
13. **Recovery:** Do partial files, temp caches, and stream cleanup handle exceptions and process restarts?
14. **Compatibility:** Do SOAP 1.1/1.2, WSDL, QNames, JAXB, and Java/.NET partners remain compatible?

## 15. Self-Check Exercises

**Exercise 1.** Distinguish streaming API, payload caching, and end-to-end streaming. Why is using `Source` insufficient proof of zero-copy?

**Exercise 2.** An interceptor reads `getPayloadSource()` before the JAXB unmarshaller. What can happen when Axiom payload caching is off?

**Exercise 3.** Why does tree-oriented SAAJ typically require more memory for large XML payloads than a sequential StAX pipeline?

**Exercise 4.** Distinguish `payloadCaching`, `attachmentCaching`, and `attachmentCacheThreshold`. Which one is a hard upload size limit?

**Exercise 5.** A client uses `StreamSource` from an `InputStream`, the request times out, and the application retries with the same Source. Why might the second send be empty?

**Exercise 6.** A PayloadValidatingInterceptor and JAXB adapter both need the body. Propose three ways to organize the pipeline without losing the payload on read.

**Exercise 7.** Why can body logging simultaneously hurt throughput and expose sensitive data?

**Exercise 8.** An endpoint passes a Source to a background worker after the method returns. What lifetime risk occurs, and how should staging be designed?

**Exercise 9.** MTOM eliminates Base64 expansion, yet why might attachments still be buffered in full?

**Exercise 10.** Design a benchmark comparing SAAJ and Axiom with 1 MiB, 10 MiB, and 100 MiB payloads across concurrency levels. What should be measured?

**Exercise 11.** When should payloadCaching be enabled to support XPath/validation/logging? Why are hard limits still required?

**Exercise 12.** An attachment cache spills to disk after 64 KiB. Does that mean maximum file size is 64 KiB? Explain.

**Exercise 13.** If WS-Security signature processing must canonicalize XML, why shouldn't you disable signatures just to achieve streaming?

**Exercise 14.** How can a test detect that the first interceptor consumed a one-shot stream and the second interceptor received EOF?

**Exercise 15.** A slow-uploading client holds a request thread for 5 minutes. Beyond buffer size, how should concurrency, timeouts, backpressure, and cancellation be controlled?

### Core Answer Key

- **1–2:** Source describes an abstraction, not repeatability; a one-shot consumer can leave downstream consumers with EOF when caching is disabled.
- **3–4:** DOM/OM trees carry object overhead; payload cache applies to XML while attachment cache applies to MIME parts; threshold is a spill policy, not a hard limit.
- **5–6:** Streams typically do not rewind; reopen the source, use bounded caching/staging, or build a single-pass pipeline.
- **7–8:** Logging allocates Strings/copies and exposes PII; message context has request lifetime, so async work requires durable staging.
- **9–10:** MIME/parsers/providers may buffer; measure heap, RSS, GC, I/O, latency, throughput, concurrency, and temp disk.
- **11–12:** Caching enables re-reads but requires size limits; threshold only controls memory/disk cache placement.
- **13–15:** Preserve security invariants; test read-once behavior via wrappers; bound active streams and handle slow clients/backends.

## References

- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — message factories, SAAJ/Axiom, streaming payloads, client, and attachments.
- [Spring-WS API — AxiomSoapMessageFactory](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/axiom/AxiomSoapMessageFactory.html) — payloadCaching, attachment caching, thresholds, and cache directory.
- [Spring-WS API — WebServiceTemplate](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/client/core/WebServiceTemplate.html) — Source/Result, callbacks, extractors, and send/receive overloads.
- [Spring-WS API — Attachment](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/mime/Attachment.html) — attachment stream, DataHandler, and size metadata.
- [Apache Axiom](https://ws.apache.org/axiom/) — deferred building, OM model, and streaming-oriented XML processing.
- [Jakarta XML Binding](https://jakarta.ee/specifications/xml-binding/) — JAXB marshalling/unmarshalling.
- [Oracle — JAXP Streaming API for XML](https://www.oracle.com/java/technologies/jaxp-streaming-api.html) — pull parsing and cursor-based XML processing.
- [W3C — SOAP Message Transmission Optimization Mechanism](https://www.w3.org/TR/soap12-mtom/) — MTOM/XOP and binary optimization.

**Key Takeaway:** Streaming is a property of the **entire pipeline**, not the `Source` type name. Before disabling Axiom `payloadCaching`, inventory every consumer that may read the body (endpoint mapping, interceptors, validators, loggers, JAXB, security) and determine who reads first. Separate payload caching from attachment caching/thresholds, use repeatable sources for retries, use bounded staging for asynchronous processing, and benchmark with the exact production message factory, interceptors, and transport. Never sacrifice validation, WS-Security, or resource limits merely for a flattering throughput number in a simplified test.
