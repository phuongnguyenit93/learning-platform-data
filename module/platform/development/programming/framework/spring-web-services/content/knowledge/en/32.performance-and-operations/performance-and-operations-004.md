# Cost of Validation, XSLT Transformation, Signing, and Encryption

## 1. Why Can the XML Security Pipeline Become a Bottleneck?

In the **SPRING_WEB_SERVICES** module, contract-first SOAP applications use XSD/WSDL to define the contract, JAXB/OXM for XML–Java mapping, and Spring-WS to handle endpoints and clients. In enterprise systems, SOAP messages may also pass through XML Schema validation, XSLT transformation, XML Signature, and XML Encryption before reaching business logic or being sent to a partner.

Each step serves a distinct purpose, yet each carries a cost. Validation must read structure and check facets, cardinality, types, and imports; XSLT parses the source, builds an execution context, evaluates templates, and serializes output; XML signing identifies references, canonicalizes nodes, and computes digests/signatures; encryption canonicalizes or serializes selected elements, runs cryptographic operations, and updates the XML structure.

The cost is not just CPU time. The pipeline can allocate many DOM nodes, byte arrays, intermediate strings, namespace maps, and cryptographic objects. As payloads grow or concurrency rises, allocation/GC, lock contention, and connection waits can push latency up faster than load grows.

This lesson focuses on these four stages and how to measure and optimize them safely:

- **Validation:** verifying requests/responses against XSD.
- **XSLT transformation:** converting XML between contracts or partner formats.
- **XML Signature:** ensuring integrity and signer authenticity per trust policy.
- **XML Encryption:** protecting confidentiality of selected elements/content.

Optimizations must preserve contract outputs and security properties. Never drop validation, shrink signed parts, switch to weak algorithms, or remove encryption just to make benchmarks look prettier.

### Learning Objectives

1. Explain CPU, allocation, and latency costs of validation, XSLT, signatures, and encryption.
2. Separate cold-start cost from steady-state cost.
3. Measure individual stages and the full pipeline using realistic data benchmarks.
4. Understand how DOM, streaming, canonicalization, and serialization affect performance.
5. Reuse schema/stylesheet/crypto configurations in a thread-safe manner.
6. Optimize XML processing without altering semantics.
7. Evaluate algorithms, key sizes, and providers against security policy.
8. Control payload size, concurrency, queueing, timeouts, and memory.
9. Build performance regression tests and a capacity model.
10. Verify optimizations do not degrade security or interoperability.

## 2. XML Pipeline and Cost Drivers

A request may traverse the pipeline:

~~~mermaid
flowchart LR
    A["SOAP bytes"] --> B["Parse XML"]
    B --> C["XSD validation"]
    C --> D["XSLT transform"]
    D --> E["Canonicalize selected nodes"]
    E --> F["XML Signature"]
    F --> G["XML Encryption"]
    G --> H["JAXB / endpoint"]
    H --> I["SOAP response"]
~~~

This is an illustrative pipeline; actual signing/encryption order and validation placement depend on message flow, policy, and security processing order. Not every service runs all four stages in the same direction.

| Stage | Work Performed | Common Cost Drivers |
|---|---|---|
| XML parse | Tokenize XML, namespaces, attributes, tree construction | Payload bytes, nesting, node count, parser features |
| XSD validation | Resolve declarations/types, check order/facets/identity constraints | Schema graph, XPath-like constraints, document size |
| XSLT | Parse stylesheet/source, compile/evaluate templates | Template complexity, XPath evaluation, sorting, key lookups |
| Canonicalization | Normalize namespaces/attributes/nodes per algorithm | Selected subtree size, namespace context, node traversal |
| Signature | Digest references and sign SignedInfo | Signed bytes, number of references, key/provider |
| Encryption | Generate key/IV, encrypt content/key transport | Plaintext size, cipher/provider, recipient key operations |
| Serialization | Produce output XML/bytes | Output size, encoding, namespace declarations |
| Network | Send/receive | RTT, throughput, TLS, connection reuse |

### 2.1. Distinguishing Latency and Throughput

Latency is how long a single request takes to complete; throughput is the number of requests processed per second. Adding worker threads may raise throughput up to CPU/IO limits, yet can also worsen p95/p99 latency due to contention and GC.

### 2.2. Fixed Costs vs. Payload-Scaled Costs

Some costs are nearly fixed per request: context setup, policy lookups, or configuration loading if implemented poorly. Parsing, canonicalization, digesting, and encryption generally scale with data volume/selected nodes. XSLT depends on stylesheet structure and complexity rather than byte size alone.

### 2.3. Cost of Multiple Passes

A message may be parsed multiple times: once for schema validation, once for transformation, and again when the security engine builds a DOM and canonicalizes. You can optimize by reusing objects/contexts where APIs permit, but never omit independent checks or use a mutated tree out of order.

## 3. Validation: Cost and Optimization Points

XSD validation verifies that a document conforms to schema declarations, type constraints, sequences, occurrences, facets, and identity constraints.

Validation cost is influenced by:

- XML size and element/attribute counts.
- Depth and breadth of the document tree.
- Number of schema imports/includes.
- Complex types, choices, substitutions, and wildcards.
- Patterns, facets, and keys/keyrefs/unique constraints.
- Parser implementation and whether parsing/validation runs repeatedly.

### 3.1. Schema Compilation Differs from Per-Document Validation

Schema compilation/resolution is setup cost; validating each request is runtime cost. If every request recompiles the XSD, the service pays heavy overhead and depends on filesystem/network availability. Compile schemas once at startup or cache an immutable `Schema` object under an appropriate lifecycle.

### 3.2. Do Not Fetch XSDs Over the Network per Request

WSDL/XSD imports should be resolved in a controlled way at build/startup time. Use classpath resources, a local catalog, or an allowlisted resolver. Never let each SOAP request call the Internet to download schemas; that adds latency and creates availability/SSRF risks.

### 3.3. Reuse Schema, Create Validators Appropriately

In the Java XML Validation API, `Schema` is generally reusable; `Validator` is intended for a single validation run and must not be shared concurrently unless the API/provider guarantees thread safety. The standard safe pattern is caching an immutable `Schema` and creating a separate `Validator` per operation/request.

~~~java
public final class OrderSchemaValidator {
    private final Schema schema;

    public OrderSchemaValidator(Schema schema) {
        this.schema = schema;
    }

    public void validate(Source source) throws SAXException, IOException {
        Validator validator = schema.newValidator();
        validator.validate(source);
    }
}
~~~

This is a skeleton. `Schema` initialization, secure processing, resource resolvers, and error handlers must be configured where the object is constructed. Never cache a mutable `Validator` and share it concurrently without provider guarantees.

### 3.4. Validate Once or Multiple Times?

If the trust boundary requires the server to validate inbound messages, do not skip validation just because a gateway already validated—unless the architecture/security contract explicitly designates the gateway as the enforcing boundary and payloads cannot be altered afterward. Avoid pointless duplicate validation within the same trust boundary, but do not trade away defense-in-depth without evidence.

### 3.5. Fail-Fast vs. Diagnostic Cost

Stopping on the first error is usually cheaper than collecting every error, though developer diagnostics may want multiple validation events. Production should return bounded errors without echoing full XML or generating thousands of error objects from malicious payloads.

## 4. XSLT: Compilation and Transformation Cost

XSLT typically involves two operations:

1. Parsing and compiling the stylesheet into an executable/template representation.
2. Transforming each source document using the compiled templates.

Compiling stylesheets per request wastes CPU and allocations. Cache compiled `Templates` keyed by stylesheet identity/version and runtime configuration; create a separate `Transformer` per execution if the API specifies `Transformer` is mutable.

~~~java
public final class OrderTransformer {
    private final Templates templates;

    public OrderTransformer(Source stylesheet) throws TransformerConfigurationException {
        TransformerFactory factory = TransformerFactory.newInstance();
        this.templates = factory.newTemplates(stylesheet);
    }

    public void transform(Source input, Result output)
            throws TransformerException {
        Transformer transformer = templates.newTransformer();
        transformer.transform(input, output);
    }
}
~~~

This is a conceptual JAXP pattern. Configure `TransformerFactory` secure processing, `URIResolver`, `accessExternalDTD`/`accessExternalStylesheet` according to policy and test on the actual implementation.

### 4.1. Stylesheet Complexity

Factors that make transforms expensive:

- XPath expressions scanning many nodes.
- Deeply nested template calls or deep recursion.
- Sorting over large node sets.
- Keys/indexes and repeated lookups.
- Constructing intermediate result trees.
- Extension functions or external document calls.
- XSLT version features and implementation-specific optimizers.

### 4.2. Avoid `document()` Outside an Allowlist

Stylesheets using `document()` or URI resolution can access external resources. This adds network/filesystem latency and introduces security risks. Block external access by default; allow only approved URIs through a `URIResolver`.

### 4.3. Reduce Transformation Passes

Where possible, consolidate simple mappings into a single stylesheet or map directly via JAXB/domain models. Avoid building monstrous, hard-to-test stylesheets, and do not mix security-sensitive canonical XML transformations with arbitrary mappings.

### 4.4. XSLT Streaming

Some XSLT processors support streaming with version-specific conditions. Streaming can cut memory on large documents, though it restricts XPath/navigation and stylesheet design. Verify processor compatibility and semantics before choosing it.

## 5. XML Signature: Canonicalization and Digests Are Substantial

XML Signature does not sign arbitrary raw source text. Reference transforms may select node sets, apply transforms and canonicalization, and then compute digests; `SignedInfo` is also canonicalized before signing.

Cost drivers:

- Number of references.
- Size and complexity of each referenced subtree.
- Canonicalization algorithm.
- Enveloped-signature, XPath, or other transforms.
- Digest algorithm.
- Signature key type/size and crypto provider.
- XML parser/DOM allocations and ID resolution.

### 5.1. Canonicalization

Canonicalization produces a normalized XML representation so both parties compute the same digest despite insignificant serialization differences. Traversing nodes, namespace declarations, attributes, and text takes time proportional to subtree size.

### 5.2. Sign the Right Parts, Not Fewer Parts for Speed

Security policy may require signing the SOAP Body, Timestamp, WS-Addressing Action, To, or other headers. Never drop `SignedInfo` references just to save CPU. Changing signed parts alters the security contract and requires threat review and interoperability certification.

### 5.3. Avoid Re-Signing the Same Message Multiple Times

If a message is signed across multiple interceptors/layers, CPU increases and signature IDs/headers may be duplicated. Define clearly which component owns outbound signing; inspect the interceptor chain and final wire message.

### 5.4. Key Loading and Provider Setup

Do not read keystores, parse certificate chains, or rebuild complex cryptographic configurations on every request when an immutable configuration can be created/cached at startup. Still, key rotation and certificate validity must be managed; caches must never retain revoked private keys or outlive policy limits.

## 6. XML Encryption: Cost Depends on Payload and Recipients

XML Encryption can encrypt elements/content with a symmetric data encryption key, then encrypt that key with the recipient's public key or a key agreement mechanism per profile. Costs include:

- Serializing/canonicalizing selected XML content.
- Symmetric encryption proportional to byte count.
- IV/nonce generation per algorithm.
- Key wrapping/transport per recipient.
- Parsing and decryption at the receiver.
- Reconstructing the XML tree and namespace context.

### 6.1. Symmetric vs. Asymmetric Costs

Symmetric encryption is suited for bulk payloads; asymmetric cryptography protects/exchanges the data key. Never encrypt an entire XML payload directly using RSA-style operations. Follow the agreed XML Encryption profile and WS-Security policy of both parties.

### 6.2. Multiple Recipients

If the same encrypted data key must be protected for multiple recipients, extra key-wrapping operations and `EncryptedKey` structures are incurred. Measure by recipient count; do not assume cost scales solely with payload bytes.

### 6.3. Selecting Elements to Encrypt

Encrypt only parts dictated by confidentiality policy; do not encrypt every header/body indiscriminately, as that inflates payload/CPU and can break routing/monitoring. Conversely, never omit encryption for sensitive data. Policy must specify what is encrypted and what routers must read.

### 6.4. Signature/Encryption Order

Sign-then-encrypt and encrypt-then-sign carry different semantics regarding what intermediaries can read and what gets verified. Action ordering must match between client and server policies; never swap order casually for benchmarking.

## 7. DOM, SAX, StAX, and Memory Pressure

DOM holds the document tree in memory, convenient for XPath, XSLT, and XML Signature APIs, but can require far more heap than wire XML size due to object overhead. SAX/StAX process via events/streams, reducing memory, yet not every transform/signature workflow supports streaming directly.

| Model | Strengths | Limitations |
|---|---|---|
| DOM | Random access, namespace/node navigation, easy integration with many XML security APIs | High memory/allocations for large documents |
| SAX | Event-driven, minimal tree retention | Stateful, hard to revisit previous nodes |
| StAX | Pull parsing, stream pipelineable | API consumers must operate forward-only |
| Streaming XSLT | Can reduce intermediate trees | Depends on processor/version and stylesheet constraints |

### 7.1. Do Not Choose Streaming Based Only on Microbenchmarks

If the signature library still builds a full DOM after StAX parsing, memory savings may vanish. Benchmark end-to-end under the exact message security policy and SOAP stack.

### 7.2. Bound Payloads and Nesting

Enforce limits on request bytes, depth, node count, attributes, text length, attachment size, and transform execution time. This protects availability while capping cost.

### 7.3. Avoid Multiple Materializations

Do not convert DOM to String, String to byte[], and re-parse into DOM unnecessarily. Every materialization causes allocations/copies and raises peak heap. Use `Source`/`Result` or streaming APIs cleanly with explicit encoding.

## 8. Combined Cost: Stages Cannot Simply Be Added

If validation, XSLT, signature, and encryption run sequentially, total latency is the sum of stage times plus queueing/network/other work. Yet under concurrent load, GC, CPU saturation, and lock contention can make each stage slower than in isolated single-request benchmarks.

Illustrative example:

| Stage | p50 time (ms) | p95 time (ms) |
|---|---:|---:|
| Parse + XSD validation | 3 | 8 |
| XSLT | 2 | 6 |
| Signature | 5 | 15 |
| Encryption | 2 | 5 |
| Serialization/transport overhead | 3 | 9 |
| Approximate non-concurrent sum | 15 | Independent p95s cannot simply be added to get total p95 |

This table is not measured production data. Overall p95 must be measured at the transaction boundary; summing individual stage p95s does not necessarily equal overall p95 due to distributions and latency correlation.

### 8.1. Shifting Bottlenecks

After caching `Templates`, XSLT may become cheap and signing becomes the bottleneck. After tuning signing, GC from DOM allocations may dominate. Re-profile after every change; stop optimizing stages that no longer take significant time.

### 8.2. Amdahl's Law

Optimizing a small stage improves total latency bounded by that stage's share. If signing takes 50% of CPU, cutting signing cost by 20% does not speed up the whole request by 20%; the overall gain is smaller.

## 9. Proper Benchmarking

Benchmarks must reflect production workloads and security policies. Avoid timing a tiny XML on a single thread and extrapolating production throughput.

### 9.1. Match Benchmarks to Questions

- Stage microbenchmarks to understand CPU/allocations.
- Component benchmarks with real Spring-WS/JAXB/WSS4J.
- End-to-end load tests through transport, proxies, TLS, and partner simulators.
- Soak tests long enough to surface memory/GC/cache growth.

### 9.2. Warm-Up and JIT

The JVM has class loading, JIT compilation, provider initialization, and cache population. Skipping warm-up mixes cold-start overhead with steady-state performance. Measure cold startup separately if post-restart latency is a requirement.

### 9.3. Payload Corpus

Prepare varied payloads: small/medium/large, moderate depth, varying reference counts, optional fields, namespace complexity, XSLT branches, and encrypted recipient counts. Use synthetic data matching real distributions.

### 9.4. Concurrency Levels

Measure 1, 2, 4, 8… workers or levels matching deployment, while recording CPU, heap, GC, queue depth, and connection pool wait. Ramp concurrency until throughput plateaus or tail latency/error rate breaches SLO.

### 9.5. Avoid Dead-Code Benchmarks

Ensure transform/signature/encryption outputs are consumed and verified during benchmarks. If results are unused, the harness or JIT may optimize away work and skew measurements.

## 10. Metrics to Collect

| Metric | Used to Analyze |
|---|---|
| End-to-end latency p50/p95/p99 | User-visible performance |
| Per-stage duration | Bottleneck identification |
| CPU time/utilization | Compute saturation |
| Allocation rate | Temporary object pressure |
| Heap after GC | Retained memory |
| GC pause/frequency | Tail latency and throughput |
| Document bytes/node count | Workload complexity |
| XSLT compile/cache hit | Setup overhead |
| Schema compile/cache hit | Validation setup cost |
| Signature references/time | Crypto/XML transform cost |
| Encryption bytes/recipients/time | Payload/key wrapping cost |
| Queue wait and thread utilization | Concurrency pressure |
| Timeout/fault rate | Reliability |

### 10.1. Instrumenting Stages

Wrap each stage with timers/metrics; keep labels low-cardinality such as operation, contract version, and security profile. Never use raw customer ID, order ID, or certificate serial numbers as metric labels.

### 10.2. Correlation

Attach correlation/trace IDs to logs/spans per policy without logging raw XML or security tokens. Traces should expose stage boundaries so slow requests can be attributed to parser, transform, crypto, network, or partner.

### 10.3. Percentiles

Average latency can look healthy while a large-payload cohort ruins p99. Track percentiles and group by payload-size bucket/security profile without exposing sensitive data.

## 11. Caching: Benefits and Safety Boundaries

Objects typically worth caching:

- Immutable compiled `Schema`.
- Compiled XSLT `Templates`.
- Parsed trust anchors/certificate metadata.
- Crypto/provider configurations containing no mutable request state.
- Versioned/checksummed WSDL/XSD artifacts.

Do not cache indiscriminately:

- Mutable `Validator`/`Transformer` instances if not thread-safe.
- Per-request DOMs/messages.
- Authorization decisions ignoring context/expiry.
- Revocation status or certificate trust beyond freshness policy.
- Secrets/private key state past rotation/revocation without invalidation.

### 11.1. Cache Keys Must Include Version

Schema/stylesheet cache keys must reflect URI/version/checksum/resolver configuration and relevant processor settings. Do not key solely by filename if different environments use different schemas under the same name.

### 11.2. Cache Invalidation and Rotation

When deploying a new contract or rotating trust/certificates, reload configurations through a deterministic process. Test cache eviction/refresh so stale nodes do not keep enforcing retired policies.

### 11.3. Thread Safety

`Schema` and compiled `Templates` are generally designed to spawn per-execution objects; `Validator` and `Transformer` are typically mutable per use. Read the API/provider contract before sharing. When uncertain, use per-operation instances or a bounded pool.

## 12. Crypto Algorithms and Hardware/Providers

Signature/encryption duration depends on algorithm, key type/size, provider implementation, hardware acceleration, and input size. Benchmarks must use algorithms permitted by security policy.

### 12.1. Never Downgrade Algorithms for Performance

If RSA signing is slower than an alternative, do not unilaterally switch to weak or deprecated digest/signature algorithms. Review algorithm suites, partner interoperability, and organizational security policy before making changes.

### 12.2. Provider Initialization

Some crypto providers load native libraries, gather entropy, or initialize keystores. Measure startup and steady state separately. Avoid re-instantiating providers/configurations per request unnecessarily.

### 12.3. Hardware Acceleration

HSMs or hardware-backed keys improve security and alter latency/throughput; signing calls can be throttled by remote HSM throughput or session pools. Measure queueing, HSM latency, and failure behavior—not just JVM CPU.

### 12.4. Key Size and Operation Count

RSA signing cost typically differs from RSA verification; key wrapping differs from symmetric bulk encryption. Measure the exact operation direction (client sign/server verify; server encrypt/client decrypt) rather than a single crypto primitive.

## 13. Safe XSLT Optimization

Optimization avenues:

1. Compile stylesheets once, creating a separate `Transformer` per request.
2. Avoid XPath expressions that repeatedly scan the document; use `xsl:key` where appropriate.
3. Limit sorting/recursive templates on large data sets.
4. Eliminate unnecessary intermediate trees.
5. Block external document access; use an allowlisted `URIResolver`.
6. Use streaming only when both processor and stylesheet support exact semantics.
7. Version stylesheets and benchmark before/after against a fixed corpus.

### 13.1. Preserve Business Mapping

A stylesheet can affect whitespace, namespaces, default values, ordering, and date formats. Smaller or faster output does not prove equivalence. Compare XML using contract-aware semantic assertions and business regression fixtures.

### 13.2. Parameter Validation

Validate transform parameters; never let callers supply arbitrary URIs/paths for external documents. Bound input size and recursion according to policy.

## 14. Safe Validation Optimization

- Compile schemas prior to startup or lazy-once with synchronization.
- Use an immutable version-keyed `Schema` cache.
- Create an appropriate `Validator` per request.
- Use an allowlisted resolver for imports.
- Bound payload/nesting and diagnostic error collection.
- Avoid re-parsing the document if the pipeline offers a safe API to reuse the parsed representation.
- Keep validation at the defined trust boundary.

Never drop facets/identity constraints or use a "relaxed" schema in production merely for faster benchmarks. If contract validation is unnecessary on an internal flow, the change requires an architecture/security decision and tests proving no trust boundary was lost.

## 15. Safe Signature Optimization

- Cache trust/key configurations with proper lifecycle management.
- Eliminate duplicate signing caused by redundant interceptors.
- Reduce reference counts only when threat model/policy allows and after review.
- Avoid overly complex transforms if the contract does not need them.
- Use stable ID resolution and clean namespace handling.
- Select crypto providers/algorithms per approved policy.
- Measure canonicalization and digests separately if the library supports instrumentation.

Do not remove Timestamp/Action/Body from signed parts by guesswork. Security policy must remain the source of truth.

## 16. Safe Encryption Optimization

- Select encrypted parts strictly per confidentiality policy.
- Reuse provider/configuration; never reuse IVs/nonces in violation of algorithm requirements.
- Use hybrid encryption per the WS-Security/XML Encryption profile.
- Avoid re-encrypting the same data across multiple interceptors.
- Measure recipient key wrapping separately from symmetric payload encryption.
- Trim redundant payload data before encryption if the contract allows.
- Verify decrypted results with schema/business tests and test against unauthorized disclosure.

Never invent custom crypto protocols or misuse keys/IVs to shave costs.

## 17. Payload Size and Attachment Strategy

Large binary content bloats the XML envelope if inlined as Base64. MTOM/XOP sends binaries as MIME attachments referenced by XML, eliminating Base64 expansion over certain transports. However, WS-Security attachment protection and partner support must be verified; not all stacks handle MTOM/security identically.

### 17.1. Measuring Wire Size vs. Processing Size

Monitor compressed/uncompressed HTTP sizes, SOAP XML bytes, decoded attachments, and in-memory representations. Gzip shrinks network bytes but increases CPU and does not reduce parse/crypto work on logical XML content.

### 17.2. Compression and Security

Compressing payloads before encryption can be ineffective if ciphertext is incompressible; compressing after encryption typically yields no benefit. Avoid compression oracle/data-mixing risks when secrets and attacker-controlled inputs are compressed together. Enable only per threat review and gateway policy.

## 18. Concurrency, Queueing, and Backpressure

XML signature/encryption is CPU-intensive in many workloads; XSLT/validation can generate heavy allocations. Allowing too many concurrent transforms/security operations drives CPU saturation and GC, spiking latency.

### 18.1. Concurrency Limits

Configure bounded executors/queues in integration workers for async processing. For synchronous servlet requests, balance container thread pools and downstream pools. Avoid unbounded queues, which merely convert overload into memory growth and latency.

### 18.2. Backpressure

When workers/crypto services saturate, reject or throttle cleanly per API policy rather than accepting unbounded work. For JMS, tune consumer concurrency/prefetch/redelivery to broker and processing capacity.

### 18.3. Pooling

Pool HTTP connections, HSM sessions, or expensive resources per library guidance. Never pool mutable XML Validators/Transformers or security message objects in ways that risk cross-request state leakage.

### 18.4. Bulkheads by Workload Class

A single heavy partner/stylesheet/payload should not starve the worker pool for other SOAP operations. Separate pools/limits by operation class, partner, or cost tier while avoiding broken metric/tenant isolation.

## 19. Timeout Budgets and Failure Behavior

An end-to-end timeout must account for parse/validation, transform, signature/encryption, network, partner processing, and response mapping.

~~~text
total deadline
  = queue wait
  + XML processing
  + cryptographic processing
  + network/partner time
  + response processing
~~~

Do not set individual stage timeouts whose sum exceeds the caller deadline. Propagate deadlines/correlation across the flow if the architecture supports it.

### 19.1. Timeouts Must Never Bypass Security

If validation or signature verification exceeds its budget, fail according to policy; never skip a security stage to return a faster response. Timeouts should produce classifiable errors and per-stage metrics.

### 19.2. Cancellation

A client timeout does not guarantee server-side CPU work stops automatically. Verify cancellation behavior in HTTP workers, transform/crypto libraries, and async executors. Prevent tasks from holding heap/threads after the caller has disconnected.

### 19.3. Retries

Do not retry signature/encryption failures as transient errors. Retrying network errors can be safer, though side-effecting operations require idempotency keys. Never reuse nonces/timestamps in violation of WS-Security policy on retries.

## 20. Capacity Planning

Estimating resources requires a workload profile:

- Requests per second by operation.
- Payload size distribution.
- Percentage of requests requiring XSLT.
- Percentage using signing/encryption and reference/recipient counts.
- Concurrent requests/partners.
- p95/p99 latency targets.
- CPU/memory budget and GC behavior.
- HSM/provider throughput if applicable.
- Peak bursts, batch windows, and retries.

### 20.1. CPU Demand

Measure average CPU time per request for each workload class. Required CPU cores depend on arrival rate × CPU-seconds/request, plus headroom for GC, runtime, and bursts. Do not equate wall-clock latency with CPU demand when much of the time is spent waiting on network/HSM.

### 20.2. Memory Demand

Measure peak live heap and allocation rate under concurrency. DOM/intermediate trees can make memory per in-flight request far higher than wire size. Sizing must account for concurrency × per-request working set plus baseline/caches.

### 20.3. Headroom

Never size right at 100% steady-state CPU. Reserve capacity for bursts, JIT/GC, downstream slowdowns, failover, and rolling deployment restarts. Base headroom on observed load profiles/SLOs rather than a rigid percentage across all services.

## 21. Profiling and GC Analysis

Use JVM profiling/APM or Java Flight Recorder per policy to pinpoint hot CPU methods, allocation sites, lock contention, thread states, and GC pauses.

### 21.1. CPU Profile

Determine whether time sits in the XML parser, schema validator, XSLT engine, canonicalizer, MessageDigest/Signature/Cipher, TLS, or business code. Do not infer bottlenecks from a single counter.

### 21.2. Allocation Profile

Watch DOM Node objects, byte arrays, char arrays, Strings, Transformer contexts, and SOAP message wrappers. An optimization that trims CPU while increasing retained heap can worsen p99 during full GCs.

### 21.3. GC Correlation

Overlay GC pauses with p95/p99 request latency, queue depth, and throughput. If latency spikes align with allocation bursts, reducing object churn/payload/concurrency is often more effective than tuning GC flags first.

## 22. Performance Tests and Security Regression Tests Must Go Together

An optimization is accepted only when both performance and correctness/security gates pass.

| Change | Performance Evidence | Security/Correctness Evidence |
|---|---|---|
| Cache Schema | Compile cost no longer repeats | Schema versioning/invalidation accurate |
| Cache XSLT Templates | Compile latency eliminated | Output fixtures equivalent |
| Reduce DOM passes | Heap/CPU reduced | Signed nodes and QNames preserved |
| Choose crypto provider | Sign/verify throughput improved | Algorithm/provider approved, interoperable |
| Reduce references | Less canonicalization | Security policy review and threat coverage |
| Enable streaming | Lower heap on large payloads | Transform/sign/encrypt semantics equivalent |
| MTOM | Reduced wire bytes | Attachment protection/interoperability pass |
| Increase concurrency | Higher throughput | p99, memory, isolation, and failure behavior pass |

### 22.1. Differential XML Testing

Compare before/after outputs semantically: QNames, values, order, nil/defaults, business outcomes, and security references. Do not rely purely on byte-for-byte comparison if serializers legitimately vary prefixes or whitespace.

### 22.2. Negative Security Tests

After optimization, re-run tests for invalid schemas, tampered signed bodies, missing required signed headers, untrusted certificates, replays, unauthorized disclosures, and XXE protections. Speedups are unacceptable if security regressions appear.

### 22.3. Performance Regression Budgets

Establish baselines by workload class, JVM/runtime version, and security policy. Alert or block when latency, allocations, or throughput regress past chosen thresholds after accounting for noise. Do not apply one threshold across all payload sizes.

## 23. Example Component Architecture with Safe Caching

~~~java
@Configuration
public class XmlProcessingConfiguration {

    @Bean
    public OrderTransformer orderTransformer(
            ResourceLoader resourceLoader) throws Exception {
        Resource stylesheet =
            resourceLoader.getResource("classpath:xslt/order-to-partner.xsl");

        TransformerFactory factory = TransformerFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        Templates templates = factory.newTemplates(
            new StreamSource(stylesheet.getInputStream())
        );

        return new OrderTransformer(templates);
    }
}
~~~

This is a structural example. `TransformerFactory` attributes/features vary by provider; configure resolvers, close resource streams, and verify secure-processing behavior on your actual implementation.

### 23.1. Per-Request Transformer

~~~java
public final class OrderTransformer {
    private final Templates templates;

    public OrderTransformer(Templates templates) {
        this.templates = templates;
    }

    public void transform(Source source, Result result)
            throws TransformerException {
        Transformer transformer = templates.newTransformer();
        transformer.transform(source, result);
    }
}
~~~

Compiled `Templates` are shared if confirmed safe by the implementation; a fresh `Transformer` is created per execution to avoid sharing mutable state.

### 23.2. Startup Validation

Compile schemas/stylesheets during startup or health initialization. If a policy-critical stylesheet fails to compile, fail startup or mark readiness false instead of letting the first live request fail unexpectedly. Controlled lazy loading is possible if service requirements dictate.

## 24. Lab Exercise: Benchmarking an XML Security Pipeline

Design a Spring-WS flow that receives `SubmitOrder`, validates XSD, transforms to partner XML, signs SOAP Body/Timestamp/Action, and encrypts payment data per security policy.

### Tasks

1. Generate small, medium, large, and namespace/node-heavy synthetic payloads.
2. Pin XSD, XSLT, WSS4J, and crypto provider versions.
3. Measure one-time schema compilation vs. per-request compilation to quantify setup cost.
4. Measure validation latency and allocations across payload sizes.
5. Measure XSLT compilation and transformation separately.
6. Measure canonicalization/digest/signature across reference counts and subtree sizes.
7. Measure encryption across payload bytes and recipient counts.
8. Measure the full end-to-end pipeline per SOAP operation.
9. Run warm-up, then steady-state benchmarks.
10. Run concurrency sweeps and record CPU, heap, GC, and p95/p99.
11. Profile CPU/allocations to pinpoint the real bottleneck.
12. Test caching immutable `Schema` and `Templates`.
13. Create `Validator`/`Transformer` per request; verify thread safety.
14. Evaluate DOM vs. streaming approaches if supported by the stack.
15. Run regression fixtures comparing XML and business outputs.
16. Verify Signatures and decrypt messages using receiver test configuration.
17. Run negative tests: invalid schema, tampered Body, missing signed Action, untrusted signer, replay.
18. Test that external XSLT URI/DTD access is blocked.
19. Configure payload, nesting, concurrency, and timeout limits.
20. Write a performance report documenting workload, environment, baseline, results, and security gates.

**Pass Criteria:** Stage-level and end-to-end baselines established; optimizations cut latency/allocations on representative workloads; output/contract preserved; security tests show zero regressions; caching/threading introduces no cross-request leakage.

### 24.1. Scenario Questions

**A:** p95 is high when requests carry 20 signed references, while schema validation uses only a small slice of CPU. What should you profile before changing policy?

**B:** The team compiles XSLT on every request and plans to cache `Templates`. Which objects can be shared, which should be created per request, and which provider guarantees must be verified?

**C:** Switching to streaming lowered memory, yet the XML Signature library still builds a DOM. Which benchmark proves whether the optimization helps end-to-end?

**D:** Dropping the signed WS-Addressing Action lowers latency. Why is this an unacceptable optimization if security policy requires signing Action?

## 25. Pre-Production Optimization Checklist

- [ ] Identified actual schema/XSLT/signature/encryption stages in the flow.
- [ ] Collected baseline p50/p95/p99 latency, throughput, CPU, and allocations.
- [ ] Measured cold-start and steady-state separately.
- [ ] Payload corpus represents real sizes, nesting, references, and recipients.
- [ ] Schema compilation is not repeated per request unnecessarily.
- [ ] XSLT `Templates` are cached with proper versioning/configuration.
- [ ] Mutable `Validator`/`Transformer` instances are not unsafely shared across threads.
- [ ] External schema/stylesheet resolution uses an allowlist.
- [ ] DOM/streaming choices are benchmarked end-to-end.
- [ ] XML Signature canonicalization and references have been profiled.
- [ ] No signed parts removed or crypto downgraded for performance.
- [ ] XML Encryption still protects required parts/recipients.
- [ ] Payload/depth/attachment/concurrency limits are enforced.
- [ ] Crypto provider/HSM throughput and key rotation are accounted for.
- [ ] Timeout budgets/cancellation/retry policies are clear.
- [ ] Metrics contain no sensitive identifiers/secrets.
- [ ] Heap/GC/queueing monitored under load.
- [ ] Performance tests run alongside security regression tests.
- [ ] Output XML/business semantics verified before and after.
- [ ] Release report documents workload, environment, results, and exception approvals.

## 26. Key Takeaways

- **Validation, XSLT, signing, and encryption all have setup costs and per-request costs.** Separate them when measuring.
- **`Schema` and compiled XSLT `Templates` can be reused within a safe lifecycle; mutable `Validator` and `Transformer` instances must follow per-request/provider guarantees.**
- **Canonicalization and signed references can dominate XML Signature cost.** Never drop required parts for speed.
- **XML Encryption cost scales with payload, recipient count, and crypto operations.** Use standard hybrid profiles.
- **DOM is convenient for XML security but can cause large heap/allocations; streaming pays off only when the entire pipeline supports it.**
- **Benchmarks require warm-up, a representative payload corpus, concurrency, and end-to-end measurements.**
- **Optimizing a non-bottleneck stage may not improve SLOs.** Re-profile after every change.
- **Caching requires clear versioning, invalidation, rotation, and thread-safety.**
- **Payload/concurrency bounds and backpressure** protect availability when XML processing is resource-heavy.
- **Performance gains are acceptable only when contract, signature, encryption, and negative security tests still pass.**

**Self-Check Prompt:** A SOAP service's p99 spikes sharply on large payloads. Profiles show high DOM allocations, XSLT compiled per request, and heavy CPU in signature canonicalization. Design a benchmark separating each stage, propose thread-safe `Schema`/`Templates` caching, evaluate DOM vs. streaming, explain why signed parts or encryption strength must not be weakened to improve numbers, and define security/performance release gates.

## 27. Reference Materials

- Spring Web Services Reference: message processing, interceptors, marshalling, and SOAP security integration.
- Java API for XML Processing (JAXP): SchemaFactory, Schema, Validator, TransformerFactory, Templates, Transformer, and secure processing.
- W3C XML Schema specifications: validation, schema composition, and constraints.
- W3C XSL Transformations (XSLT) specifications: stylesheet processing, XPath evaluation, and streaming support by version.
- W3C XML Signature and XML Encryption specifications: references, transforms, canonicalization, digests, signatures, and encrypted data/keys.
- Apache WSS4J documentation: security actions, signed/encrypted parts, Crypto configuration, and processor behavior.
- Java Cryptography Architecture/JCA provider documentation: Signature, Cipher, MessageDigest, provider selection, and key handling.
- JVM/JFR/GC documentation: CPU profiling, allocations, heap, and pause analysis.

Thread safety, streaming support, secure-processing properties, and provider performance depend on implementation and version. Pin your JDK, Spring-WS, JAXB, XSLT processor, WSS4J, and crypto provider; benchmark on the exact deployed stack rather than extrapolating from isolated microbenchmarks.
