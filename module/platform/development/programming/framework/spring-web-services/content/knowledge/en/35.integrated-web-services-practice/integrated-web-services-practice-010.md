# Measuring the Performance Impact of Payload Size, Connections, and Security

In **contract-first** SOAP systems built with **Spring Web Services (Spring-WS)**, performance does not depend solely on business processing time. Under the exact same XSD/WSDL, a small request over a reused HTTP connection can exhibit vastly different latency from a large request that opens a fresh TLS session and verifies a WS-Security signature. JAXB XML processing, schema validation, interceptors, SOAP Faults, and the SOAP client also consume CPU, memory, and connection resources.

This lab in the **Integrated Practice** chapter guides you through designing and executing measurements to answer three questions:

1. As **SOAP request/response** size grows, how do latency, throughput, and memory change?
2. How does **connection reuse** compare with opening new connections in terms of TCP/TLS setup cost and sustainable request rate?
3. How much overhead do **TLS, mTLS, and WS-Security** add, and does that cost sit on the client, on the wire, or on the server?

Your output must consist of repeatable measurements with explicit units and test conditions; never draw performance conclusions from a single API call or from timing one Java method in isolation.

## 1. Understanding the Path of a SOAP Request

A typical SOAP call through `WebServiceTemplate` spans multiple stages:

```mermaid
flowchart LR
    A["Client builds data"] --> B["JAXB marshals XML"]
    B --> C["WS-Security signs/encrypts (if enabled)"]
    C --> D["HTTP client: pool, TCP, TLS"]
    D --> E["Proxy / network"]
    E --> F["Spring-WS message factory"]
    F --> G["Interceptors: security, validation"]
    G --> H["@Endpoint + business logic"]
    H --> I["JAXB marshals response"]
    I --> J["SOAP response over HTTP"]
    J --> K["Client verifies / unmarshals"]
```

Distinguish **three perspectives**:

| Perspective | Start and End Points | What It Establishes |
| --- | --- | --- |
| Caller (end-to-end) | Before client marshalling/signing until after client verification/unmarshalling | Integrating application experience, including client-side security costs |
| HTTP/wire | Time to send request, await response, receive body; connect/TLS timed separately | Transport overhead, connection reuse, and message byte size |
| Server | From Spring-WS request intake until response completion | JAXB, security, validation, business logic, and queue/thread costs |

An *approximate* breakdown is:

\[
T_{\text{end-to-end}} \approx T_{\text{client XML}} + T_{\text{client security}} +
T_{\text{connect/TLS}} + T_{\text{network}} + T_{\text{server}} +
T_{\text{client response}}.
\]

Intervals can overlap due to streaming, buffering, or queuing, so **never sum independently gathered metrics and treat the sum as an exact measurement**. Capture end-to-end timing directly as your reference, then use the component metrics to attribute causes.

## 2. Defining the Contract and Measurement Dataset

With Spring-WS, `@PayloadRoot` dispatches by the root element's QName; the JAXB model and `Jaxb2Marshaller` map objects to XML per the XSD. Every request used in performance comparisons must be **valid against the same contract**; never inject arbitrary data that violates `xs:sequence`, `minOccurs`, `maxOccurs`, namespaces, or data types.

Example of a small SOAP 1.1 request (operation name and namespace are illustrative):

```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="urn:example:orders:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:SubmitBatchRequest>
      <ord:batchId>BATCH-1001</ord:batchId>
      <ord:item>
        <ord:sku>SKU-001</ord:sku>
        <ord:quantity>1</ord:quantity>
      </ord:item>
    </ord:SubmitBatchRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

This example is valid only when the XSD defines the corresponding elements, including a repeatable `item` element. If an existing contract permits only one item, **never replicate elements illegally** to inflate payload size. You may use a dedicated benchmark schema versioned alongside the benchmark suite, keeping that schema unchanged across all measured configurations.

Construct payload tiers **measured in actual wire bytes** rather than guessing from object counts:

| Tier | Reference Target | How to Construct | What to Control |
| --- | --- | --- | --- |
| Small | Around 5 KiB XML | Few child elements, short fields | Fixed contract and structure |
| Medium | Around 50 KiB XML | Multiple `item` entries within `maxOccurs` | Consistent data types and realistic values |
| Large | Around 500 KiB XML | Many valid items or binary data if permitted by schema | Stay within server/client limits, memory bounds, and SOAP policy |

These are **experimental design checkpoints**, not Spring-WS defaults. Measure both **requests** and **responses**; a search service with tiny requests and huge responses hits different bottlenecks than a large-batch ingestion service.

When binary documents are involved:

- Inline `xs:base64Binary` incurs Base64 encoding overhead and typically inflates text size relative to raw bytes.
- MTOM/XOP moves eligible binary data into MIME attachments, which can shrink the XML parsed. However, it adds multipart overhead; measure both actual wire size and compatibility with clients and WS-Security.
- Comparing "inline Base64" versus "MTOM" is a **separate experiment** from comparing payload sizes; never mix both variables in a single run.

**Important note:** increasing the number of `item` entries usually increases business processing and validation work too. To observe *total real-world impact*, measure on the business endpoint. To isolate *XML/transport overhead alone*, additionally measure a test endpoint with constant processing work, no database/remote calls, and a valid contract structure. Always document which endpoint was tested.

## 3. Experimental Design: Vary One Factor at a Time and Check Interactions

First lock a fixed configuration as the **baseline**:

- Same Spring-WS build, XSD/WSDL, JAXB provider, `Jaxb2Marshaller`, XML parser/message factory, and interceptors (except the security feature under test).
- Same JDK, JVM heap/GC settings, thread counts, HTTP client, pool, timeouts, network path, proxy, and certificates.
- Same business data, response bodies, caching strategy, database state, and load level.
- Use **HTTPS/TLS** with an organization-approved protocol/cipher suite as the baseline; measure WS-Security layered on top of that TLS baseline. Do not downgrade an enterprise environment to plaintext HTTP just to capture a baseline number.

Three independent variables to measure:

| Variable | Test Levels | Hypothesis to *Verify*, Not Assume |
| --- | --- | --- |
| Payload `P` | 5, 50, 500 KiB | More XML bytes can increase serialization/parsing, network transfer, allocations, and GC |
| Connection `C` | Reuse/pool vs. fresh TCP+TLS connection | Fresh connections typically add handshakes and consume CPU/sockets |
| SOAP security `S` | Baseline TLS vs. TLS + WS-Security sign/verify | Signatures, canonicalization, and header processing can increase CPU and memory |

The core matrix has **3 × 2 × 2 = 12 configurations** at the same offered load. Running the full matrix reveals **interactions**: WS-Security signing may weigh disproportionately more on large XML payloads, whereas fresh connections may dominate latency on small requests.

Next, run focused follow-up rounds:

1. **mTLS:** compare server-authenticated TLS against mTLS verifying client certificates as well, keeping WS-Security and application auth policies constant.
2. **TLS handshakes:** separate fresh connections with full handshakes, fresh connections with session resumption (when enabled and verified to occur), and HTTP keep-alive on an existing socket.
3. **HTTP compression or MTOM:** compare only when client, proxy, and server support it and wire captures confirm compression or MTOM is active; never compare a compressed run against an uncompressed run while attributing the difference to payload size.
4. **Schema validation:** using the same valid request, toggle the validation interceptor on/off to quantify the XML CPU share spent on validation; keep production security posture intact outside the benchmark.

Never reuse a **single pre-generated SOAP security header containing a fixed Timestamp/Nonce/Signature** across thousands of benchmark calls and label it valid WS-Security load: replay caches and token expiration will reject requests, and reusing a header skips client-side signing cost. In end-to-end WS-Security benchmarks, every request must be freshly timestamped and signed per system policy.

## 4. Preparing the Environment for Fair Comparisons

### 4.1. Capturing Run Conditions

Record at minimum in the test log:

| Category | Details to Record |
| --- | --- |
| Software build | Commit/build ID, versions of Spring-WS, Spring Framework, JDK, JAXB API/provider, SAAJ |
| Contract | XSD/WSDL version, SOAP 1.1/1.2, operation, namespace, schema validation state |
| Client | `WebServiceMessageSender`/HTTP client type, version, keep-alive, pool max total/per route, retries, timeouts |
| Server | CPU/cores, RAM, JVM heap, GC, thread pool, container limits, replica count |
| Network | Same host vs. over network, proxy/LB, TLS version/cipher, RTT, bandwidth, MTU if relevant |
| Security | TLS vs. mTLS, certificate chain, WS-Security policy, signature algorithm, signed XML parts |
| Workload | Request/response bytes, concurrency, offered RPS, warm-up and measurement durations, trial count |

Verify the load generator does **not saturate CPU, sockets, or bandwidth** before the server does. If client and server share a CPU-constrained host, measured latency reflects resource contention from the load tool itself.

### 4.2. Load Control and Warm-Up

Distinguish two load-generation modes:

- **Closed-loop:** keeps a fixed number of concurrent workers/clients; each worker sends the next request only after the previous one finishes. When the server slows down, offered RPS drops automatically, masking overload.
- **Open-loop:** targets a fixed arrival rate (requests per second). This mode is suited for comparing SLO compliance at identical demand; monitor any iterations dropped due to insufficient virtual users.

A basic execution protocol:

1. Boot and warm up the JVM, JIT, pools, TLS, and caches; **exclude warm-up numbers** from main results.
2. Pick offered-load tiers: low (ample server headroom), medium, and near-SLO capacity. Keep each tier fixed across variable comparisons.
3. Run each configuration long enough for statistically meaningful samples; repeat multiple trials and **randomize or alternate run order** to reduce drift from thermal throttling, GC, or noisy neighbors.
4. Between runs, confirm connection pools, heap, CPU, and backpressure have settled; reset only components intended by the experimental design.
5. If error rates spike or the load generator reports falling behind arrival rate, record that point as the **load limit** rather than treating surviving latencies as representative.

Running unscheduled background jobs concurrently, or changing datasets between configurations, invalidates the comparison.

## 5. Selecting Metrics and Analysis Formulas

### 5.1. Required Metrics

| Metric | Unit | Interpretation |
| --- | --- | --- |
| End-to-end latency | ms/request, p50/p95/p99 | Latency observed by the caller; key for SLOs |
| HTTP request duration | ms/request | HTTP timing as defined by the tool; check whether **handshakes are included** |
| TCP connect / TLS handshake | ms/connection | Impact of pooling, session reuse, and mTLS |
| Successful throughput | requests/s, MiB/s | Valid requests/responses completed per second; distinct from offered RPS |
| Error & SOAP Fault rate | % or errors/s | Separate HTTP 4xx/5xx, timeouts, TLS failures, and `soap:Fault` |
| Server/client CPU | % core, CPU time/request | Exposes cost of JAXB, XSD validation, signatures, TLS |
| Heap, allocation rate, and GC | MiB, MB/s, pause ms | Especially critical when DOM parses large messages |
| Active connections, wait queue, thread count | count | Reveals pool exhaustion, queuing, and socket churn |
| Wire bytes | B/request, B/response | Shows overhead of SOAP headers, signatures, compression, MTOM |

A p95 figure means **95% of requests in the sample had latency at or below that threshold**; p99 is sensitive to tail spikes, so collect enough successful samples and always report sample size alongside it. Never cite a "low average latency" to dismiss p99 spikes, especially when handshakes or GC pauses occur.

Use precise definitions:

\[
\text{success throughput}=\frac{\text{number of successful SOAP requests}}{\text{measurement duration (seconds)}}
\]

\[
\text{relative overhead (\%)} =
 \frac{M_{\text{candidate}}-M_{\text{baseline}}}
 {M_{\text{baseline}}}\times 100
\]

In the second formula, `M` must be the **exact same metric** at the same workload, such as p95 latency. For throughput, a negative delta indicates degraded performance; never blindly label a negative number "better."

A **hypothetical** illustration, not live measured data: at identical offered load, if p95 rises from 120 ms to 165 ms when SOAP signing is enabled, the relative increase is `(165 - 120) / 120 × 100 = 37.5%`. To attribute that increase *to WS-Security*, you must ensure payload, TLS, pooling, CPU state, and error rates remained equivalent.

When analyzing **marginal cost per payload byte**, compare the latency slope between two payload tiers under fixed connection and security settings. Keep in mind that if business logic also scales per item, this slope reflects **whole-system** cost rather than parsing/serialization alone.

### 5.2. Separating TLS Time from HTTP Duration

Not every tool includes connection establishment inside `request duration`. For example, k6 reports `http_req_connecting`, `http_req_tls_handshaking`, `http_req_sending`, `http_req_waiting`, `http_req_receiving`, and `http_req_duration`; connect/TLS times live in dedicated metrics. To report consistent **end-to-end latency**, also wrap the entire call with an outer timer and state explicitly whether serialization/signing is included.

With TLS session resumption, opening a new connection still executes a TCP handshake and an abbreviated TLS handshake; it is not the same as reusing an existing keep-alive socket. Claim session resumption only when logs or traces confirm it actually occurred.

## 6. Practice: Measuring SOAP Traffic with k6

An HTTP load generator like **k6** is convenient for measuring SOAP network/server behavior once valid XML requests exist. It **does not automatically perform JAXB marshalling or generate WS-Security signatures like a Java application**, so label k6 results as **HTTP/wire load tests** and cross-check them with end-to-end tests using a real SOAP client.

Prepare pre-generated, pre-validated XML request files (e.g., `requests/small.xml`, `requests/medium.xml`, `requests/large.xml`) matching the contract. Measure the exact byte size of each file.

Example script `soap-load.js`:

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Trend, Rate } from 'k6/metrics';

const body = open(__ENV.SOAP_FILE || './requests/small.xml');
const e2e = new Trend('soap_http_call_ms', true);
const soapFaults = new Rate('soap_fault_rate');

export const options = {
  scenarios: {
    soap_load: {
      executor: 'constant-arrival-rate',
      rate: Number(__ENV.RATE || 20),
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 30,
      maxVUs: 100,
    },
  },
  noConnectionReuse: __ENV.NO_CONNECTION_REUSE === '1',
};

export default function () {
  const endpoint = __ENV.SOAP_ENDPOINT;
  const headers = {
    'Content-Type': 'text/xml; charset=utf-8',
    SOAPAction: '"urn:example:orders:v1/SubmitBatch"',
  };

  // Covers k6 HTTP call duration, excluding JAXB/WS-Security
  // because the request body was prepared ahead of the run.
  const started = Date.now();
  const result = http.post(endpoint, body, {
    headers,
    timeout: '30s',
  });
  e2e.add(Date.now() - started);

  const hasFault = /<(?:[A-Za-z_][\w.-]*:)?Fault(?:\s|>)/.test(result.body || '');
  soapFaults.add(hasFault);
  check(result, {
    'HTTP 200': (r) => r.status === 200,
    'no SOAP Fault': () => !hasFault,
    'response element present': (r) =>
      /<(?:[A-Za-z_][\w.-]*:)?SubmitBatchResponse(?:\s|>)/.test(r.body || ''),
  });
}
```

Example commands comparing both connection modes **under identical security and data conditions**:

```bash
# Reuse connections (k6 default where possible):
k6 run -e SOAP_ENDPOINT=https://localhost:8443/ws \
  -e SOAP_FILE=./requests/small.xml -e RATE=20 \
  -e NO_CONNECTION_REUSE=0 soap-load.js

# Disable connection reuse:
k6 run -e SOAP_ENDPOINT=https://localhost:8443/ws \
  -e SOAP_FILE=./requests/small.xml -e RATE=20 \
  -e NO_CONNECTION_REUSE=1 soap-load.js
```

URL, `SOAPAction`, namespace, response element name, and HTTP status checks in this example **must be adapted to your actual WSDL/endpoint**. The script targets SOAP 1.1; SOAP 1.2 uses `application/soap+xml` and handles actions per binding.

Notes when interpreting results:

- `noConnectionReuse` helps isolate fresh-connection overhead, though proxies, TLS resumption, and server keep-alive policies can alter behavior.
- `http_req_duration` in k6 excludes full TCP/TLS setup times; read it alongside connect/handshake metrics and `soap_http_call_ms`.
- Failed `checks` do not automatically increment `http_req_failed`; inspect `checks`, SOAP Faults, timeouts, and HTTP statuses together.
- Regexes in the script are only a **quick smoke filter on sample data**; production SOAP responses must be verified by a namespace-aware/schema-aware XML parser. Never treat `includes` or regex checks as proof of contract compliance.
- The k6 script above **does not sign each request**. For WS-Security, use a real client/harness that constructs and verifies per-request security headers, then re-measure end-to-end. Never compare unsigned k6 calls against signed Java client calls to deduce WS-Security overhead.
- Whenever `dropped_iterations` is non-zero or the client saturates, adjust machine/harness capacity, re-run, and document the observed saturation point.

## 7. End-to-End Measurement via `WebServiceTemplate`

To measure true integration cost, use the system's actual Java SOAP client with its configured `Jaxb2Marshaller`, `WebServiceTemplate`, `WebServiceMessageSender`, and security interceptors. Explicitly control HTTP sender settings (connection pooling, timeouts, TLS) per run; never assume every sender uses the same pooling behavior.

Timing wrapper around a single call:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.ws.client.core.WebServiceTemplate;

public final class SoapCallProbe {
    private final WebServiceTemplate template;

    public SoapCallProbe(WebServiceTemplate template) {
        this.template = template;
    }

    public Object sendAndMeasure(Object generatedRequest) {
        long started = System.nanoTime();
        boolean success = false;
        try {
            Object response = template.marshalSendAndReceive(generatedRequest);
            success = true;
            return response;
        } finally {
            long elapsedNs = System.nanoTime() - started;
            recordObservation(
                TimeUnit.NANOSECONDS.toMicros(elapsedNs),
                success
            );
        }
    }

    private void recordObservation(long elapsedMicros, boolean success) {
        // Push samples into a bounded histogram/metrics sink.
        // Never log full SOAP XML or sensitive keys/certificates.
    }
}
```

`marshalSendAndReceive` encompasses marshalling, configured interceptors, SOAP transport, and unmarshalling; if the SOAP client hits `SoapFaultClientException` or a TLS error, the `finally` block still records duration and failure status. A realistic benchmark also requires concurrency control, warm-up, latency histograms, and response validation. Never extrapolate throughput from a single `System.nanoTime()` call.

To isolate JAXB cost specifically, run a separate microbenchmark covering:

- Marshalling objects to XML in memory on the same JVM and JAXB provider.
- Unmarshalling XML back to objects, including schema validation if that component is under study.
- Isolating WS-Security signing/verification if the harness matches the exact policy.

Such microbenchmarks explain CPU and allocation hotspots, yet **never replace** end-to-end SOAP testing because they exclude networking, queuing, and full interceptor chains. If using JMH, follow proper JVM benchmarking configuration (warm-up/forks) instead of naive loops easily skewed by JIT optimizations.

## 8. Observing Server Behavior and Typical Bottlenecks

Measure client and server simultaneously, synchronize system clocks, and attach correlation IDs to trace specific calls in logs or distributed traces when needed. Use **Micrometer, JFR, and container/HTTP-server/pool metrics** at an aggregated level; avoid logging raw XML for every request since it adds heavy I/O and risks leaking business data.

| Symptom | What to Inspect | Likely Explanation |
| --- | --- | --- |
| p95 spikes mainly with keep-alive disabled | TCP connect, TLS handshakes, connection rate, socket states | Connection churn and TLS handshakes dominate |
| p99 climbs with large payloads | Heap usage, allocation rate, GC pauses, XML parser mode | JAXB/DOM allocates many objects or buffers multiple XML copies |
| CPU spikes sharply with WS-Security enabled | CPU profile, signature verification, canonicalization, XML transforms | Signing and security-header processing are CPU-intensive |
| Target RPS missed while server CPU stays low | Pool wait, client CPU, proxy, bandwidth, TLS, `dropped_iterations` | Bottleneck sits upstream of the endpoint |
| Latency rises with high concurrency | Executor queue, busy threads, connection pool, database pool | Queuing, contention, or downstream saturation |
| HTTP 200 yet invalid business result | SOAP body, QName, schema validation, `Fault` | HTTP success does not guarantee SOAP success |
| SOAP Fault occurs only when signing large requests | XML Signature references, IDs/QNames, policy limits, Timestamp, parser | WS-Security compatibility issue rather than pure performance |

**XML security is part of performance testing too.** Never disable signature checks, schema validation, XML size bounds, entity expansion limits, XXE protections, or production certificate verification just to boost numbers. Those shortcuts speed things up by altering the system's security guarantees; benchmarks must use deployable security configurations.

With `Wss4jSecurityInterceptor` or equivalent WS-Security mechanisms, remember that **message-level security** differs from **transport-level TLS**. Signing the entire SOAP body makes XML node count, algorithms, and canonicalization cost decisive; mTLS primarily affects connection-level handshakes and authentication, and does not replace message signatures when end-to-end integrity across intermediaries is required.

## 9. Recording Results and Comparing Configurations

Each row in your results table must represent **an independent run with a complete configuration**; never average or add p95 values from separate runs and present them as a combined p95. If an aggregate distribution is needed, compute it from raw histograms or captured request samples and document the aggregation method.

Results template to fill in after running the matrix:

| Payload | Connection | Security | Offered RPS | Success RPS | p50 / p95 / p99 (ms) | Fault/timeout (%) | CPU server (%) | Heap peak (MiB) |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: |
| 5 KiB | Reuse | TLS | … | … | … / … / … | … | … | … |
| 5 KiB | New | TLS | … | … | … / … / … | … | … | … |
| 5 KiB | Reuse | TLS + WS-Security | … | … | … / … / … | … | … | … |
| 5 KiB | New | TLS + WS-Security | … | … | … / … / … | … | … | … |
| 50 KiB | Reuse | TLS | … | … | … / … / … | … | … | … |
| 50 KiB | New | TLS | … | … | … / … / … | … | … | … |
| 50 KiB | Reuse | TLS + WS-Security | … | … | … / … / … | … | … | … |
| 50 KiB | New | TLS + WS-Security | … | … | … / … / … | … | … | … |
| 500 KiB | Reuse | TLS | … | … | … / … / … | … | … | … |
| 500 KiB | New | TLS | … | … | … / … / … | … | … | … |
| 500 KiB | Reuse | TLS + WS-Security | … | … | … / … / … | … | … | … |
| 500 KiB | New | TLS + WS-Security | … | … | … / … / … | … | … | … |

The `…` markers indicate **unpopulated cells**, not measured results. Accompany the table with successful request counts, measurement duration, trial count, wire request/response sizes, TLS handshake rates, and build metadata so others can reproduce the test.

Once you have data, analyze in order:

1. **Correctness first:** identical contract, all SOAP responses valid, and Faults/timeouts classified. Never treat ultra-low latency from security-rejected requests as good performance.
2. **Payload effect:** holding connection, security, and load fixed, compare 5 → 50 → 500 KiB. Quantify how p95, CPU, allocation/GC, and MiB/s scale.
3. **Connection effect:** holding payload, security, and load fixed, compare reuse vs. new; place connect/TLS handshake metrics alongside to explain the delta.
4. **Security effect:** holding payload, connection, and load fixed, compare TLS vs. TLS+WS-Security; break out client signing, server verification, and response protection if enabled.
5. **Interactions:** compare the security delta on small vs. large payloads and the connection delta at low vs. high load to spot non-linear effects.
6. **SLO limits:** for each configuration, identify the highest offered load that still satisfies agreed p95/p99, error-rate, and CPU headroom targets.

Example of a *measurement-backed* conclusion: "At identical 50 KiB requests, HTTPS/TLS, 100 RPS across 4 runs, enabling WS-Security increased p95 by X ms (Y%) and server CPU by Z percentage points, with zero additional SOAP Faults; raw metrics and build ID are attached." Replace X/Y/Z only with numbers observed in your test environment.

## 10. Translating Measurements into Optimization Decisions

Do not optimize immediately on seeing one poor metric; pinpoint the exact bottleneck layer first.

| Observed Result | Verifiable Optimization | Invariants That Must Hold |
| --- | --- | --- |
| Handshakes cause significant latency | Enable connection pooling/keep-alive, tune TTL and pool size, evaluate TLS session resumption | TLS verification, timeouts, and certificates remain intact |
| Large XML drives allocations/GC | Trim unneeded fields per contract, paginate/size batches sensibly, review JAXB/provider/message factory, use MTOM for binaries | XSD/WSDL and client compatibility |
| Security signatures dominate CPU | Profile canonicalization, scope processed elements per **approved policy**, use supported algorithms/libraries | Never weaken policy or skip signature checks |
| Pool exhaustion or deep thread queues | Tune concurrency and pool bounds, scale capacity with verification, profile downstream dependencies | Do not push overload onto downstream services |
| Bandwidth saturation | Evaluate HTTP compression, MTOM, batch design, and contract-aligned data formats | SOAP interoperability, signing/encryption, proxy support |
| Business logic delays responses | Inspect DB/remote calls, caching, and queries; separate SOAP latency from domain work | Data correctness and consistency |

After every change, re-run **the exact same matrix and baseline**, plus regression tests covering XSD/WSDL, JAXB mapping, SOAP Faults, interceptors, WS-Security, TLS/certificates, and the SOAP client. Accept an optimization only when security and integration compatibility remain fully satisfied.

## 11. Capstone Lab

Suppose a team is upgrading a `SubmitBatch` SOAP endpoint in Spring-WS. Partners report large batch requests slow down noticeably when WS-Security is enabled; the team wants to determine whether the culprit is the XML payload, TLS handshakes, or signature verification.

Complete the lab in these steps:

1. **Freeze the contract:** take a `SubmitBatch` XSD/WSDL, generate valid XML payloads around 5, 50, and 500 KiB, and prepare sample SOAP responses and SOAP Faults.
2. **Verify correctness:** send each request via `WebServiceTemplate`/JAXB, validate responses against namespace/QName, test Faults on invalid inputs, and confirm client/server WS-Security actually runs.
3. **Test all 12 configurations:** three payload sizes × two connection modes × two security modes over TLS at the same offered RPS. Add a high-load sweep to find the SLO ceiling.
4. **Measure both sides:** use k6 or an equivalent HTTP tool to observe the wire, a real Spring-WS client for full end-to-end (including JAXB/security), and server metrics for CPU, heap/GC, TLS/connections, and interceptor/endpoint latency.
5. **Repeat and analyze:** run multiple independent trials, fill the comparison table, compare p95/p99, success throughput, errors, bytes, and CPU, and cite concrete evidence identifying which layer creates the overhead.
6. **Propose and verify one optimization:** for example enabling connection pooling, tuning batch size, or adjusting XML processing; re-run with identical data and prove XSD/WSDL compliance, SOAP Faults, WS-Security, and client compatibility still hold.

**Lab deliverables** include: environment and contract descriptions, three measured sample request sets, benchmark configs, raw metrics, the 12-configuration comparison table, latency/throughput/CPU charts (if available), root-cause analysis, and regression test results. If data is missing for any configuration, mark it **not measured** and explain why; never fill in guessed numbers.

A trustworthy SOAP performance study proves **XML contract correctness**, **valid authentication/signatures/certificates**, and **load capacity** simultaneously. That grounds optimization decisions in real Spring-WS service telemetry instead of trading stable enterprise integration for a few unverified milliseconds.
