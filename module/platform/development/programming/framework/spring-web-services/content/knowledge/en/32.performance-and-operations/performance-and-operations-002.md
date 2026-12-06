# Payload Size, JAXB, DOM, and Memory Usage

> **Chapter:** Performance and Operations  
> **Module:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, building endpoints and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing for stable enterprise system integration.

## 1. Why Network XML Size Does Not Reflect Heap Usage

A SOAP message may take only a few megabytes over HTTP yet consume significantly more memory inside the JVM. Upon receiving a message, the application may simultaneously hold transport byte buffers, decoded XML characters, SOAP message structures, a DOM tree, a JAXB object graph, strings/collections in the business layer, and copies created during data transformation.

Therefore, the operational question is not only "how many KB is the request?" but also:

- How many bytes is the HTTP body before and after decompression?
- How many characters and how many elements/attributes does the XML have?
- How many binary bytes are embedded as Base64 or sent via MIME attachments?
- Do the parser/builders construct a DOM tree or read via streaming?
- How many Java objects does JAXB allocate and how long are they kept alive?
- Does any step copy the entire payload or re-serialize the response?
- How many large requests can run concurrently?

In enterprise SOAP, a single large payload can increase allocation rate, garbage collection, latency, and the risk of OutOfMemoryError. When multiple large requests arrive together, the issue often shows up under concurrency rather than from the size of a single message alone.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish wire size, compressed size, decoded XML size, binary size, and heap footprint.
2. Explain the memory cost of the SOAP Envelope, Base64, DOM, and JAXB object graphs.
3. Choose DOM, SAX, or StAX based on how data is processed.
4. Recognize when JAXB object graphs are appropriate and when streaming is needed.
5. Reduce memory amplification with MTOM/attachments and streaming processing.
6. Set safe limits on size, depth, element count, and concurrency.
7. Measure heap, allocations, GC, and latency using reproducible workloads.
8. Optimize Spring-WS without weakening XSD validation, XML security, or the contract.

**Principle:** Measure memory across the full pipeline and concurrency level. Do not use Content-Length as a proxy for heap usage.

## 2. Size Metrics to Distinguish

| Quantity | Meaning | Used to Control |
|---|---|---|
| Wire bytes | Bytes transferred over HTTP/TLS, possibly compressed | Bandwidth, ingress request limits |
| Compressed bytes | Body size after compression | Network quota, decompression ratio |
| Decompressed bytes | Bytes after gzip/deflate | Decompression bomb protection |
| XML characters | XML character count after decoding | Parser input and text limits |
| XML structural size | Elements, attributes, depth, namespaces | Parser CPU/heap |
| Attachment bytes | Binary parts in MIME/MTOM | Disk/memory/stream limits |
| Java heap footprint | Live objects/buffers/strings/arrays | GC and heap capacity |
| Retained heap | Objects still reachable after processing | Leaks and long-lived caches |

For example, a 1 MB gzipped HTTP body can decompress into 40 MB of XML. That XML may contain Base64 binary; once decoded, the binary creates another byte array. JAXB mapping may then retain additional Strings or collections. These figures describe different layers and cannot be arbitrarily added or subtracted because sharing/copying varies by implementation.

### 2.1. Recording Metrics at the Right Point

On the server, record:
- Compressed and decompressed request bytes if ingress supports measuring them.
- Processing time by phase.
- Categorized payload type/operation, without attaching full XML to metric labels.
- Attachment count and bytes.
- Validation/parse outcomes.
- Concurrent in-flight requests.

Heap usage is measured at the JVM/process level, not from an isolated single request. Converting request size into memory cost requires benchmarking/profiling against real payload shapes and concurrency.

## 3. SOAP Envelope and XML Structure Overhead

A SOAP message consists of an Envelope, an optional Header, and a Body. The business payload is only one part of the document. The Header may contain WS-Security, WS-Addressing, correlation metadata, or custom headers; each section adds elements, attributes, namespaces, and potentially cryptographic material.

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="...">
  <soap:Header>
    <!-- Security, addressing, correlation metadata -->
  </soap:Header>
  <soap:Body>
    <ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
      <ord:orderId>ORD-1001</ord:orderId>
      <ord:quantity>2</ord:quantity>
    </ord:SubmitOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

A small payload can allocate many objects if it contains deeply nested elements. Conversely, a single very large text node can create one huge String/char array even with few elements. Thus, both text size and structure must be bounded.

## 4. Base64 Inflates Data Size

When binary data is embedded directly in XML using Base64, text size increases by roughly one-third over the original binary, before counting whitespace and XML markup. Approximate formula:

[
L_{base64}=4\times\lceil N/3\rceil
]

Where N is the number of binary bytes and L is the number of Base64 characters.

For instance, a 15 MiB file encoded in Base64 becomes roughly 20 MiB of characters before Envelope/markup. If the XML parser builds a String/char representation and JAXB allocates a decoded byte[], the application may hold multiple representations of the same data concurrently.

### 4.1. When Base64 Remains Appropriate

Base64 inside XML is acceptable when:
- Binary sizes are small and strictly bounded.
- Payload simplicity for consumers matters.
- Interoperability with clients that do not support MTOM is required.
- Independent attachment streaming is unnecessary.

Do not choose Base64 for large files merely because JAXB mapping is convenient. Measure both peak heap and concurrency before deciding.

## 5. MTOM and MIME Attachments Reduce XML Expansion

MTOM lets a SOAP message reference binary data via xop:Include and transmit raw bytes in a MIME attachment instead of embedding all Base64 text inside the XML. This reduces XML text expansion and lets the transport handle attachments separately.

~~~xml
<ord:Document>
  <ord:fileName>invoice.pdf</ord:fileName>
  <ord:content>
    <xop:Include
        href="cid:attachment-001"
        xmlns:xop="http://www.w3.org/2004/08/xop/include"/>
  </ord:content>
</ord:Document>
~~~

The MIME package contains the root SOAP part and attachment parts with matching Content-IDs.

### 5.1. MTOM Does Not Automatically Guarantee Streaming

MTOM eliminates Base64 expansion, yet implementations may still buffer attachments in memory or spool them to disk. Verify:
- The SOAP message factory and attachment support in use.
- Marshaller mapping for binary content.
- HTTP sender/receiver buffering behavior.
- Attachment threshold and disk-spooling behavior if present.
- Stream lifecycle and cleanup when client or server throws an exception.
- Signature/encryption policy covering attachments.
- Whether real consumers actually support MTOM.

### 5.2. Verifying Attachment Integrity

Do not merely assert that an attachment exists. Test bytes/length/checksums on both ends, Content-ID/references, filename metadata, and handling when streams are truncated. For sensitive files, ensure authorization is checked before writing to disk or forwarding downstream.

## 6. DOM: Convenient but Memory-Intensive

DOM represents XML as a tree of objects with random access. Every element, attribute, text node, namespace, and parent-child relationship carries object and metadata overhead. A contiguous XML text payload can turn into numerous heap objects.

DOM is appropriate when:
- Messages are small/medium and require random access across multiple positions.
- Many nodes must be modified before serialization.
- An API/framework requires a Source/DOM representation.
- Data is tightly bounded and fits within the heap budget.

DOM is poorly suited for very large payloads that only need sequential reading, especially under high concurrency. Avoid creating a second DOM document after the message factory has already built an equivalent representation.

## 7. SAX: Event-Driven Processing

A SAX parser emits events such as startElement, characters, and endElement while traversing the document. The application can process each record, keep only necessary state, and discard already-processed parts.

~~~java
public final class OrderLineHandler
        extends org.xml.sax.helpers.DefaultHandler {

    private boolean inLine;
    private final List<OrderLine> lines = new ArrayList<>();

    @Override
    public void startElement(
            String uri, String localName, String qName,
            org.xml.sax.Attributes attributes) {
        if ("line".equals(localName)) {
            inLine = true;
        }
    }

    @Override
    public void endElement(
            String uri, String localName, String qName) {
        if ("line".equals(localName)) {
            inLine = false;
        }
    }

    @Override
    public void characters(char[] ch, int start, int length) {
        if (inLine) {
            // Accumulate or process text according to the actual schema.
        }
    }
}
~~~

This is an illustrative skeleton. In SAX, a single text node can be split across multiple callbacks; never assume one `characters()` call delivers the entire content. Handlers require a state machine for nested elements, namespaces, escaping, and boundaries.

SAX suits large sequential data, but makes random access difficult and handler code can grow complex. If full JAXB-generated DTOs are needed, raw SAX alone will not materialize the whole object graph.

## 8. StAX: Pull Parsing and Read-Flow Control

StAX provides a pull API: the application actively reads events from XMLStreamReader. It is useful when sequential traversal is needed while retaining clearer control flow than SAX.

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();

// Configure protection against external entities according to provider and policy.
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        "javax.xml.stream.isSupportingExternalEntities", false);

try (InputStream input = requestBodyStream) {
    XMLStreamReader reader =
            factory.createXMLStreamReader(input);

    try {
        while (reader.hasNext()) {
            int event = reader.next();

            if (event == XMLStreamConstants.START_ELEMENT) {
                String localName = reader.getLocalName();
                // Process the current element, keeping only necessary state.
            }
        }
    } finally {
        reader.close();
    }
}
~~~

This is an illustrative JAXP/StAX example. Always verify property names, defaults, and behavior on your specific XML provider; do not assume an unsupported property means protection is active. Close streams according to the API's ownership contract, and avoid closing container-managed input streams if the application does not own them.

StAX does not automatically turn a Spring-WS endpoint into streaming. If an earlier layer already buffered the entire HTTP body or built a DOM/SOAPMessage, the heap benefits of a pull parser may be limited.

## 9. JAXB: Convenient Object Graphs and Allocation Cost

JAXB converts XML into a Java object graph. This lets business code work with strongly typed DTOs rather than manually traversing XML, but every field/element can allocate objects, Strings, collections, or wrappers.

~~~java
SubmitOrderRequest request =
        (SubmitOrderRequest) marshaller.unmarshal(source);

for (OrderLine line : request.getLines()) {
    process(line);
}
~~~

If the request contains hundreds of thousands of lines, JAXB can allocate the collection and objects for all lines before business code even begins processing. Even when iterating line by line, the graph remains reachable from `request` until the reference is released.

### 9.1. JAXB Is Suitable When

- Payloads have bounded size.
- Business logic needs the whole request to validate the transaction.
- Explicit DTOs improve type safety and maintainability.
- Collection sizes are capped.
- Heap budget and concurrent load have been measured.

### 9.2. When Is Another Approach Needed?

Consider streaming or paging when:
- XML contains a vast number of independent repeating elements.
- Business logic processes records individually without needing the whole request in memory.
- Peak memory scales nearly linearly with record count and causes GC pressure.
- Payloads exceed practical consumer/partner limits.
- The contract can be designed around batches/chunks or attachment streams.

Do not switch to SAX/StAX simply because "streaming is faster". Measure the actual bottleneck first; many small/medium workloads are simpler and fast enough with JAXB.

## 10. End-to-End Streaming: Bottlenecks Can Sit Upstream of the Parser

A pipeline may look like:

~~~text
HTTP socket
  → HTTP server/container buffer
  → compression/decompression
  → SOAP MessageFactory
  → SOAP Header/Body representation
  → validation/interceptors
  → JAXB unmarshal
  → business mapper
  → database/downstream
~~~

If the HTTP layer reads the full body into memory, the message factory builds a DOM, or a security interceptor needs all signed parts, using StAX at the business layer will not eliminate upstream buffers.

Check every stage:
1. Does the transport stream or buffer the whole body?
2. Does MessageFactory materialize DOM/attachments?
3. Does XSD validation need to re-read or buffer the payload?
4. Which parts must WS-Security canonicalize/verify signatures on?
5. Does JAXB construct the entire DTO or use a streaming binding path?
6. How many records does the business layer retain simultaneously?
7. Does logging/tracing copy the payload into a String?

Do not claim a system is "streaming" just because a method accepts an InputStream. Streaming is an end-to-end property of the entire pipeline and data lifecycle.

## 11. Spring-WS Message Factory and OXM Choices

Spring-WS provides different message factory and transport abstractions. SAAJ typically works with a SOAPMessage representation; implementations such as Axiom have differing materialization/lazy/streaming behaviors depending on version and configuration. Do not assume switching message factories will cut heap usage by a fixed percentage.

When choosing:
- Verify compatibility with SOAP version, WS-Security, attachments, and interceptors.
- Read the behavior of your Spring-WS version and underlying implementation.
- Test with real payload sizes and concurrency.
- Measure memory with validation/security enabled, not just a bare parser benchmark.
- Compare correctness and interoperability before and after.

Jaxb2Marshaller also incurs context/model initialization cost. Reuse configured marshallers/contexts where your version's thread-safety contract allows; do not create a new JAXBContext/Jaxb2Marshaller per request when startup/metadata cost is significant. Avoid unbounded caches of schema contexts keyed by user input.

## 12. Measuring Memory: Heap, Allocations, GC, and Retained Objects

Do not measure by calling System.gc() once or glancing at Task Manager heap usage. You must observe allocation rate, retained heap, GC pauses, CPU, and throughput together.

### 12.1. Sources of Evidence

- Java Flight Recorder (JFR): allocation samples, object allocations, GC pauses, thread activity.
- Java Mission Control or a compatible profiler: heap/object analysis.
- Heap dump: retained objects, dominator tree, and reference paths.
- GC logs: allocation pressure, young/old collections, pause times.
- Micrometer/application metrics: request sizes, latency, in-flight count, error rates.
- Load test tool: throughput and p95/p99 latency by payload profile.

### 12.2. Questions When Reading a Heap Dump

- Are many large byte[]/char[] arrays alive?
- Are Strings holding entire SOAP XML or Base64 blocks?
- What share is occupied by DOM Node/Text objects?
- Are JAXB DTO collections holding too many elements?
- Are attachment buffers/temporary buffers being retained?
- Are request/response objects still held in async queues or logs?
- Is there an unbounded cache keyed by message/user?
- Is a large object referenced by a singleton, retry queue, or ThreadLocal?

### 12.3. Safe Instrumentation

Record aggregate metrics by operation/version; avoid putting full SOAP bodies into metric labels or logs. Do not create tags with orderId, unbounded partner IDs, or payload snippets, as they cause high cardinality and data exposure. Use controlled correlation IDs for traces and redact captures before storing them.

## 13. Fair and Reproducible Benchmarks

Comparing DOM, JAXB, SAX, or StAX is meaningful only when workload and environment are identical.

Keep constant:
- JDK/vendor/version and heap settings.
- Spring-WS/JAXB/XML provider versions.
- Schema, message factory, and interceptors.
- Payload fixtures: small, medium, large; shallow/deep; text-heavy; many-elements; binary.
- Concurrent request count and warm-up.
- Whether validation/security are enabled or disabled.
- Response behavior and downstream latency.

Measure:
- Throughput (requests/second).
- p50/p95/p99 latency.
- Allocation bytes/request.
- Peak/retained heap.
- GC count/pause time.
- CPU utilization.
- Error/rejection rate.

Do not benchmark a raw StAX parser against an end-to-end JAXB+WS-Security pipeline and conclude StAX makes the application faster. Compare identical work and identical checks. Use multiple runs and report variance.

## 14. Controlling Payload Size and Complexity at Ingress

Limits at HTTP ingress/container/gateway generally need to apply before the parser allocates many objects. Put appropriate controls in place:
- Maximum compressed request bytes.
- Maximum decompressed bytes.
- Maximum XML document bytes/chars.
- Maximum element depth.
- Maximum attributes per element.
- Maximum text node size if supported by the provider.
- Maximum number of elements/records.
- Maximum attachments and total attachment bytes.
- Decompression ratio or CPU budget when compression is used.
- Per-request timeout and concurrent in-flight limit.

Exact property names depend on the servlet container, message factory, XML parser, proxy, and Spring-WS version. Do not add checks only inside the endpoint, as most parsing/allocation may already have occurred by then.

### 14.1. Reject Early and Clearly

Payloads exceeding limits must be rejected with a defined error mapping, without returning stack traces or heap details. Log size/phase/reason code rather than the full message. Apply limits to both requests and response generation; oversized responses can also exhaust server heap.

### 14.2. Do Not Loosen Limits Just to Patch Integration Issues

If a partner sends files that are too large, consider MTOM, business-level chunking, pagination, asynchronous document exchange, or authorized object storage references. Relaxing payload limits increases exposure for every request hitting that endpoint.

## 15. Concurrency Multiplies Peak Memory

A 30 MB heap footprint per request may seem harmless at concurrency 1, but becomes heavy pressure when 40 requests parse simultaneously. In-flight requests, transport buffering, response overlap, and GC pauses compound one another.

Rough estimate:

[
M_{inflight} \approx C \times M_{request,peak}
]

Where C is concurrent requests and M_request,peak is measured via profiling. This is only a budgeting heuristic, not an exact heap sizing formula, because allocations have varying lifetimes, buffers may be shared, and the JVM needs headroom for baseline/application/GC.

Mitigations:
- Cap concurrency for heavy-payload operations.
- Use bounded executors/queues; avoid unbounded queues holding full requests.
- Apply admission control/load shedding.
- Isolate large workloads from latency-sensitive endpoints.
- Monitor heap occupancy and GC pauses.
- Enforce backpressure/queue limits downstream.

Do not increase heap size indefinitely to mask memory amplification; doing so can lengthen GC pauses and worsen incidents.

## 16. Logging and Tracing Can Also Duplicate Payloads

Logging interceptors sometimes read/copy the SOAP Body into a String to log it. Under large requests and concurrent calls, logging can retain extra byte[], char[], and String objects on the heap. Logging Base64 attachments bloats storage and leaks data.

Recommendations:
- Log operation, duration, status, message ID, and payload byte counts.
- Enable full payload logging only in sandboxes with redaction/size caps/short retention.
- Never log credentials, tokens, signatures, personal data, or file contents.
- Bound log event sizes; truncation must be clearly marked.
- Do not use payloads/XML as metric labels.
- Tracing should propagate correlation metadata, not copy the whole Body.

## 17. Structuring Large-Payload Processing

If business semantics allow record-by-record processing, avoid constructing huge lists:

~~~java
for (OrderLine line : request.getLines()) {
    repository.save(map(line));
}
~~~

This snippet is still not streaming if the JAXB `request` already holds the entire List. For true streaming, the contract/transport/parser must deliver records incrementally; the business layer processes and releases references in batches.

Design options:
- Split requests into batches with maximum record/byte caps.
- Use an asynchronous job that accepts metadata and attachments.
- Transfer large files via MTOM or object storage with short-lived tokens/access control.
- Paginate large list responses.
- Maintain checkpoints/idempotency when processing batches.
- Define partial failure semantics and retry boundaries.

Do not switch a contract to streaming unless client and server agree on framing, ordering, faults, and resume semantics.

## 18. Case Study: Memory Spike After Enabling Audit Logging

### 18.1. Symptoms

A SOAP endpoint receives XML documents containing Base64-encoded binary scans. Throughput was previously normal; after enabling request logging, p99 latency climbed, young GC ran frequently, and a heap dump showed many large char[] arrays and Strings retaining the SOAP Body.

### 18.2. Analysis

- The HTTP body was buffered on receipt.
- MessageFactory created the SOAP message representation.
- JAXB allocated DTOs and byte[] arrays from Base64 decoding.
- The logging interceptor serialized/copied the payload into a large String.
- The log appender's async queue retained that String longer than the request lifecycle.
- Concurrent requests created many simultaneous copies.

### 18.3. Remediation

1. Replace full-body logging with metrics for byte counts and operation.
2. Cap log event size and skip attachments.
3. Adopt MTOM for large binaries if consumers support it.
4. Inspect HTTP/message factory buffering.
5. Limit concurrent requests and file sizes.
6. Re-profile with logging enabled since that is the real production path.
7. Maintain regression load tests for p95/p99, allocations/request, and GC.

### 18.4. Acceptance Criteria

- Valid payloads still parse and validate accurately.
- Rejected oversized requests produce no side effects.
- Heap/allocations and p99 return within budget under the same load profile.
- Logging does not retain the full SOAP Body or attachments.
- Attachment bytes/checksums remain unchanged.
- Security/validation/interoperability tests continue to pass.

## 19. Self-Check Exercises

**Exercise 1 — Wire size:** Can a 2 MB HTTP body consume more than 2 MB of heap?

**Answer:** Yes. Decoding, parser structures, DOM, JAXB objects, copies, and business representations can make the heap footprint significantly larger than wire size.

**Exercise 2 — Compression:** Does a small compressed body prove the payload is memory-safe?

**Answer:** No. You must bound decompressed bytes/ratios and XML structural complexity.

**Exercise 3 — Base64:** Roughly how many characters does a 12 MiB binary produce when Base64-encoded?

**Answer:** Approximately 16 MiB of Base64 characters, excluding XML markup/whitespace.

**Exercise 4 — DOM:** Why does DOM use more memory than streaming reads?

**Answer:** DOM holds node objects, attributes, text, namespaces, and parent/child links for the entire document; streaming only retains current state/buffers if upstream layers do not buffer first.

**Exercise 5 — JAXB:** Does iterating item by item after unmarshalling guarantee streaming?

**Answer:** No. JAXB may have already constructed the entire object graph/list before the loop runs.

**Exercise 6 — StAX:** Does using XMLStreamReader guarantee Spring-WS will not buffer the message?

**Answer:** No. MessageFactory, transport, validation, and interceptors may already buffer/materialize before the parser.

**Exercise 7 — MTOM:** Does using MTOM eliminate all attachment buffering?

**Answer:** No. It depends on message factory, sender, marshaller, and threshold/spooling configuration; you must profile it.

**Exercise 8 — Concurrency:** Why can the same payload size trigger OOM under higher load?

**Answer:** Multiple requests hold buffers/DOM/JAXB objects concurrently; peak memory grows with in-flight work and object lifetimes.

**Exercise 9 — Logging:** Can simply logging the SOAP body raise heap usage?

**Answer:** Yes. String/char[] copies and async logging queues can retain large payloads.

**Exercise 10 — Benchmarking:** Is comparing a bare StAX parser against an end-to-end JAXB+WS-Security pipeline fair?

**Answer:** No. You need identical workload, validation/security, warm-up, JDK, payloads, and concurrency.

**Exercise 11 — Limits:** Should XML byte limits only be enforced inside the endpoint method?

**Answer:** No. Parsers/transports may already have allocated memory before the endpoint is invoked; enforce ingress/message limits early.

**Exercise 12 — Heap:** Can we keep raising Xmx indefinitely to handle large SOAP payloads?

**Answer:** No. You need concurrency budgets, bounded queues, payload limits, and profiling; a larger heap does not eliminate memory amplification.

## 20. Performance and Operations Checklist

### Payload measurements
- [ ] Distinguish wire/compressed/decompressed/XML/attachment bytes.
- [ ] Measure elements, depth, attributes, and repeated-item counts.
- [ ] Maintain small/medium/large and valid worst-case payload profiles.
- [ ] Estimate memory by concurrent in-flight requests from profiler data.

### Parser and binding
- [ ] Identify actual MessageFactory and buffering behavior.
- [ ] Quantify JAXB object graph/collection sizes.
- [ ] Use DOM only when random access is required and payloads are bounded.
- [ ] Choose SAX/StAX only when the pipeline truly streams end-to-end.
- [ ] Avoid creating unnecessary new parsers/marshallers/contexts per request.
- [ ] Verify thread-safety/lifecycle of validators and marshallers for your version.

### Binary/attachments
- [ ] Evaluate Base64 expansion.
- [ ] Use MTOM for large binaries when consumers support it.
- [ ] Test attachment byte integrity/checksums.
- [ ] Check memory/disk spooling and cleanup on exceptions.
- [ ] Ensure signature/encryption policy covers attachments where required.

### Resource limits
- [ ] Limit compressed and decompressed HTTP bodies.
- [ ] Limit XML bytes/depth/elements/text and attachment bytes.
- [ ] Configure timeouts, concurrency limits, and bounded queues.
- [ ] Reject oversized/decompression-heavy payloads before business processing.
- [ ] Implement load shedding/admission control for heavy workloads.
- [ ] Do not relax limits just to mask poor contract design.

### Profiling and observability
- [ ] Collect JFR/GC logs/heap dumps across payload profiles.
- [ ] Measure allocations/request, retained heap, throughput, p95/p99, and GC pauses.
- [ ] Benchmark with identical JDK/dependency/security/schema settings.
- [ ] Ensure logging does not copy full SOAP Bodies/attachments in production.
- [ ] Ensure metrics do not use payloads or unbounded IDs as tags.
- [ ] Maintain regression load tests and memory budgets in CI/performance environments.

**Key Takeaway:** HTTP payload size is only one input to the memory equation. SOAP parsing can build DOM trees, JAXB allocates object graphs, Base64 inflates binaries into text, and logging plus concurrency retain extra buffers/copies. Measure the full pipeline, bound payload size and complexity at ingress, use MTOM for large binaries where appropriate, and only move to SAX/StAX when transport/message factory/validation layers truly support streaming. Every optimization must preserve XSD validation, XML security, WS-Security, and contract semantics.
