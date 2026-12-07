# Serving Prometheus text or OpenMetrics based on client capability

Micrometer can export metrics via the Prometheus registry as either Prometheus text exposition or OpenMetrics. Both formats share the goal of representing metric names, types, labels, and samples, yet differ in content type, exposition rules, and metadata representation capabilities. Applications must select a format supported by both the registry/client and the scraping system.

In a Spring Boot environment, the Actuator endpoint typically handles most of the serialization and format negotiation. With a custom-built endpoint, the application must return the right Content-Type corresponding to the payload and only select a format that the client can generate. Do not change the header to label a payload as OpenMetrics if the actual content is still Prometheus text.

## 1. What is an exposition format?

Prometheus does not directly read Micrometer's MeterRegistry object. Prometheus scrapes an HTTP endpoint and parses the metrics content exported in an agreed exposition format.

Basic data flow:

~~~text
Counter / Gauge / Timer / DistributionSummary
                    |
                    v
              MeterRegistry
                    |
                    v
          PrometheusMeterRegistry
                    |
                    v
          Serialize exposition format
                    |
             HTTP response
                    |
                    v
          Prometheus scrape target
                    |
                    v
          Time series database
                    |
                    v
          PromQL / dashboard / alert
~~~

The Prometheus registry converts Micrometer meters and tags into metric names, labels, metadata, and samples. The HTTP endpoint serves the payload to Prometheus on the scrape interval.

An exposition format is the contract between the metrics exporter and the metrics reader. This contract includes:

- Metadata line structure such as HELP and TYPE.
- Metric names and label names.
- Sample values and timestamps if present.
- How histograms, summaries, and exemplars are represented.
- Content-Type in the HTTP response.
- Payload termination rules of the chosen format.

Prometheus text and OpenMetrics can both represent common metrics, yet you cannot assume every client or every version supports both.

## 2. Prometheus text exposition

Prometheus text exposition is the widely used traditional text format. The common version is text format 0.0.4, typically identified by the content type:

~~~text
text/plain;version=0.0.4;charset=utf-8
~~~

An illustrative payload:

~~~text
# HELP orders_created_total Total number of created orders
# TYPE orders_created_total counter
orders_created_total{channel="web"} 42
orders_created_total{channel="mobile"} 17
~~~

Components:

- HELP describes the meaning of the metric.
- TYPE declares the metric type, e.g., counter, gauge, or histogram.
- Samples contain the metric name, labels, and value.
- Each label combination creates a distinct time series in the backend.

Histograms can be exported as multiple samples for buckets, sum, and count:

~~~text
# HELP api_request_duration_seconds Request duration
# TYPE api_request_duration_seconds histogram
api_request_duration_seconds_bucket{le="0.1"} 80
api_request_duration_seconds_bucket{le="0.5"} 96
api_request_duration_seconds_bucket{le="+Inf"} 100
api_request_duration_seconds_sum 18.2
api_request_duration_seconds_count 100
~~~

The example only illustrates the exposition structure. Actual metric names depend on the meter name, base unit, and normalization rules of the Prometheus registry.

Prometheus text format is easy to inspect with curl or a browser, is broadly supported, and is often the compatible choice for legacy systems. If the client only supports text 0.0.4, the endpoint should return this exact format.

## 3. OpenMetrics

OpenMetrics is an exposition format with its own specification, evolved from the Prometheus metrics model to improve interoperability and metadata representation. The current common version is OpenMetrics 1.0.0, typically using content type:

~~~text
application/openmetrics-text;version=1.0.0;charset=utf-8
~~~

An OpenMetrics text payload may look like:

~~~text
# HELP orders_created_total Total number of created orders
# TYPE orders_created_total counter
orders_created_total{channel="web"} 42
# EOF
~~~

An easily recognizable feature is the # EOF end marker. OpenMetrics has additional metadata and representation rules, such as units, metric families, and exemplars when supported by both the client and backend.

OpenMetrics is useful when the scraping ecosystem and client already support this protocol, especially when needing the extended capabilities of the specification. However, the fact that a server can return OpenMetrics does not mean every Prometheus server, proxy, or intermediary tool along the path can parse it.

Do not manually append # EOF to a Prometheus text payload to turn it into OpenMetrics. The serializer must generate the exact structure, metadata, and content type of the selected format.

## 4. Comparing Prometheus text and OpenMetrics

| Criterion | Prometheus text 0.0.4 | OpenMetrics 1.0.0 |
|---|---|---|
| Content-Type | text/plain; version=0.0.4 | application/openmetrics-text; version=1.0.0 |
| Compatibility | Broad, suitable for many legacy clients | Requires client and scraper support |
| Payload termination | No EOF marker required | Has # EOF marker |
| Metadata | HELP, TYPE, and samples per text format | Has richer metadata rules |
| Exemplars | Limited representation capability in old format | Can represent exemplars per specification |
| Selection | Compatibility and simplicity | Ecosystem supports OpenMetrics |

Format selection needs to be based on the shared capabilities of the components:

1. Whether the Micrometer Prometheus registry supports the format.
2. Whether the Prometheus Java client used by the registry has the corresponding serializer.
3. Whether the endpoint or framework can select the format per request.
4. Whether the Prometheus server accepts that format in the scrape configuration.
5. Whether any proxy or gateway in between preserves Content-Type and body.

If one link in the chain does not support OpenMetrics, use Prometheus text to ensure reliable scraping.

## 5. Capabilities depend on the Prometheus client and Micrometer registry

Micrometer provides registries integrating with different generations of the Prometheus Java client. The new registry based on Prometheus Java client 1.x and the legacy simpleclient-compatible registry differ in capabilities, APIs, and packages.

In Micrometer versions that support both options, common artifacts include:

- micrometer-registry-prometheus: registry based on the new Prometheus Java client.
- micrometer-registry-prometheus-simpleclient: registry compatible with the legacy Prometheus simpleclient.

Artifact names and packages can vary across Micrometer/Spring Boot versions. Use Spring Boot dependency management or the corresponding BOM, check documentation for the exact version, and avoid pulling in both registry implementations unintentionally.

Dependency example with Spring Boot:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Spring Boot manages compatible Micrometer versions through dependency management. If the project uses the legacy simpleclient registry, choose the artifact corresponding to the Micrometer version in use instead of manually adding a mismatched client set.

Do not infer OpenMetrics support solely from the endpoint name /actuator/prometheus. Verify the registry implementation, scrape API, framework version, and actual response.

## 6. Exporting Prometheus text with PrometheusMeterRegistry

In a plain Micrometer application, you can call PrometheusMeterRegistry's scrape() method to obtain the default payload:

~~~java
String body = prometheusMeterRegistry.scrape();
~~~

The default scrape() method typically returns Prometheus text format. This is the compatible choice when the endpoint does not need format negotiation or when the client registry only supports text.

When the registry supports OpenMetrics, some versions provide an overload accepting a content type to select the format:

~~~java
String contentType =
    "application/openmetrics-text;version=1.0.0;charset=utf-8";

String body = prometheusMeterRegistry.scrape(contentType);
~~~

Exact APIs and supported content types depend on the registry version. Verify the overload in the Micrometer version you are using. If the registry does not support the requested content type, do not assume it will automatically convert the payload into a compliant format.

### Creating an HTTP endpoint manually

If implementing an HTTP handler manually, the response needs to keep content type consistent with the body:

~~~java
String contentType = "text/plain;version=0.0.4;charset=utf-8";
String body = prometheusMeterRegistry.scrape(contentType);

byte[] payload = body.getBytes(StandardCharsets.UTF_8);

exchange.getResponseHeaders().set("Content-Type", contentType);
exchange.sendResponseHeaders(200, payload.length);

try (OutputStream output = exchange.getResponseBody()) {
    output.write(payload);
}
~~~

The example above fixes on Prometheus text. Import StandardCharsets and OutputStream according to the HTTP server API in use. To support OpenMetrics, the endpoint must choose a content type matching the Accept header, verify the registry supports that format, invoke the corresponding serializer, and return the matching Content-Type.

Do not return an OpenMetrics body with a text/plain header or vice versa. Scrapers can pick parsers based on Content-Type and reject mismatched payloads.

## 7. Format negotiation via the Accept header

In HTTP content negotiation, the client sends Accept to describe the formats it can read. The server selects one format supported by both sides and returns the corresponding Content-Type.

Example request:

~~~http
GET /actuator/prometheus HTTP/1.1
Host: orders-service:8080
Accept: application/openmetrics-text;version=1.0.0;charset=utf-8, text/plain;version=0.0.4;charset=utf-8
~~~

If the registry and endpoint support OpenMetrics, the server may respond:

~~~http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text;version=1.0.0;charset=utf-8
~~~

If only Prometheus text is supported, the server should select text format if that is an acceptable common format. If no compatible format exists, the endpoint should handle it per the designed HTTP contract rather than returning an unparseable body.

When implementing content negotiation:

1. Read the request's Accept header.
2. Determine the list of formats requested by the client and priority order if present.
3. Intersect with the list of formats the registry actually supports.
4. Choose a suitable common format.
5. Serialize the body with the matching serializer.
6. Return a Content-Type matching the selected format exactly.

Do not write a naive Accept parser that only checks for the substring "openmetrics" if you need to support q-values, multiple media types, or wildcards. Use the content negotiation mechanism of your framework or HTTP library.

### Prometheus scrape protocol

Prometheus can negotiate the scrape protocol based on its configuration and the Accept header it sends. Supported protocols and priority order depend on the Prometheus version.

Therefore, verify both the Prometheus server's scrape protocol configuration and the exporter's capabilities. If you want to migrate all targets to OpenMetrics, test on one target first and inspect Content-Type and scrape logs before rolling out broadly.

## 8. Integrating the Prometheus endpoint with Spring Boot Actuator

With Spring Boot Actuator and the Prometheus registry, the endpoint is typically provided at /actuator/prometheus.

Configuration to expose the endpoint:

~~~properties
management.endpoints.web.exposure.include=health,info,prometheus
management.metrics.tags.application=orders-service
~~~

Prometheus can scrape the endpoint via job configuration:

~~~yaml
scrape_configs:
  - job_name: "orders-service"
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "orders-service:8080"
~~~

The Actuator endpoint eliminates writing an HTTP serializer yourself and typically integrates content negotiation based on the capabilities of the registry and Spring Boot version. Nevertheless, inspect the actual response because framework and registry versions can differ.

If you want to support both formats, do not restrict the endpoint with a produces configuration allowing only text/plain at a controller or reverse proxy. Such a configuration can prevent OpenMetrics negotiation even when the registry supports it.

The metrics endpoint can leak information about application structure, service names, routes, dependency states, and load levels. Only expose it on the monitoring network or protect it with an appropriate access control mechanism. Do not put secrets, tokens, or personal data in labels.

## 9. Naming and label rules during serialization

The Prometheus registry converts Micrometer meter names and tags into Prometheus metric name and label conventions. Names with dots are typically normalized to underscores; units can appear in the metric name suffix.

Illustrative examples:

| Micrometer | Common Prometheus form |
|---|---|
| orders.created | orders_created_total |
| http.server.requests (Timer) | http_server_requests_seconds |
| process.memory.usage (bytes) | process_memory_usage_bytes |
| Tag channel=web | Label channel="web" |

Actual exported names depend on meter type, base unit, registry, and version. Always inspect the scraped payload before writing PromQL or dashboards.

Important principles:

- Keep metric names stable and describing a single clear quantity.
- Use consistent base units, such as seconds and bytes.
- Tags must have a finite set of values.
- Do not put user IDs, request IDs, order IDs, or full URLs into labels.
- Avoid using label keys reserved for histogram or summary structures.
- Let the serializer handle escaping for HELP, labels, and samples.

Do not manually concatenate metrics strings. The registry's serializer is responsible for normalizing names, escaping labels, outputting HELP/TYPE, and structuring histograms according to the format.

## 10. Verifying the payload with HTTP and scrape tools

You can inspect the endpoint directly with curl:

~~~bash
curl -i http://localhost:8080/actuator/prometheus
~~~

Observe:

- HTTP status must be successful.
- Content-Type must be the corresponding Prometheus text or OpenMetrics type.
- Body has valid HELP, TYPE, and samples.
- Histograms have buckets, sum, and count if histograms are enabled.
- OpenMetrics text has the # EOF marker.
- No login page HTML, error page, or JSON in place of exposition.

Try requesting OpenMetrics if the endpoint supports it:

~~~bash
curl -i \
  -H "Accept: application/openmetrics-text;version=1.0.0;charset=utf-8" \
  http://localhost:8080/actuator/prometheus
~~~

If the server still returns Prometheus text, verify whether that is an intentional fallback or whether the endpoint does not yet support OpenMetrics. Do not conclude solely from the Accept header; check both Content-Type and the payload.

If Prometheus reports a parse error, compare three things:

1. The format Prometheus requested.
2. The Content-Type the endpoint returned.
3. The actual payload structure.

All three must align. If a proxy alters Content-Type or transforms the body, inspect the response at both the exporter side and the Prometheus side.

## 11. Testing formats in the application

You can use PrometheusMeterRegistry to verify payloads generated in formats supported by the registry.

The following snippets assume the test creates a PrometheusMeterRegistry using the implementation and client version deployed by the application; registry initialization differs across client generations.

Example testing Prometheus text:

~~~java
import io.micrometer.core.instrument.Counter;

Counter.builder("orders.created")
    .description("Total number of created orders")
    .tag("channel", "web")
    .register(prometheusMeterRegistry)
    .increment();

String text = prometheusMeterRegistry.scrape();

assertTrue(text.contains("# HELP"));
assertTrue(text.contains("# TYPE"));
assertTrue(text.contains("orders_created"));
~~~

For OpenMetrics, if the registry version supports the content type overload:

~~~java
String openMetrics = prometheusMeterRegistry.scrape(
    "application/openmetrics-text;version=1.0.0;charset=utf-8"
);

assertTrue(openMetrics.contains("# EOF"));
~~~

The assertions only illustrate basic structural checks. In real tests, verify metric names, types, labels, sample values, and content types at the HTTP layer. For OpenMetrics, verify that the serializer produces a compliant payload; merely seeing the string # EOF is not sufficient to prove all metadata is valid.

You should have integration tests for the endpoint:

- Send Prometheus text Accept and verify Content-Type/body.
- Send OpenMetrics Accept when the client supports it and verify Content-Type/body.
- Send an unsupported Accept and verify fallback or error behavior.
- Verify proxies/gateways do not alter the body or Content-Type.
- Scrape the endpoint with the target Prometheus version in a test environment.

## 12. Common pitfalls

- **Attaching an OpenMetrics Content-Type to a Prometheus text body:** parsers may reject the payload.
- **Assuming every Prometheus client supports OpenMetrics:** capability depends on the registry and client version.
- **Changing only the Accept header without changing the serializer:** the body can still be in the old format.
- **Manually appending # EOF:** does not turn text format into valid OpenMetrics.
- **Restricting endpoint produces to only text/plain:** can disable content negotiation.
- **Using incompatible registries/clients simultaneously:** causes dependency conflicts or API differences.
- **Failing to check normalized metric names:** PromQL references the wrong series.
- **Serializing metrics manually via string building:** prone to escaping, HELP/TYPE, histogram, and label errors.
- **Letting a proxy alter Content-Type or compress improperly:** Prometheus fails to parse the response.
- **Exposing the endpoint without controls:** metrics can leak internal information.

## 13. Implementation checklist

- [ ] Identify the Prometheus registry and Java client version in use.
- [ ] Verify whether the client supports Prometheus text, OpenMetrics, or both.
- [ ] Select the content type corresponding to the serializer.
- [ ] If negotiating formats, handle Accept according to HTTP rules.
- [ ] Return a Content-Type matching the body.
- [ ] Do not manually modify the payload by adding markers or swapping headers.
- [ ] Use the Spring Boot Actuator endpoint when appropriate.
- [ ] Check dependencies and avoid mixing registry implementations unintentionally.
- [ ] Inspect metric names, labels, units, HELP/TYPE, and histograms.
- [ ] Test both the HTTP endpoint and the Prometheus scraper.
- [ ] Verify proxies/gateways preserve the format.
- [ ] Secure the endpoint and control label data.

Prometheus text is the broadly compatible option, while OpenMetrics provides an extended exposition specification when supported by the registry and scraper. Select the format based on the common capabilities of all components, negotiate via Accept when needed, and always return a Content-Type matching the payload. Inspecting the response directly with the deployed Prometheus version catches protocol errors before putting the endpoint into operation.
