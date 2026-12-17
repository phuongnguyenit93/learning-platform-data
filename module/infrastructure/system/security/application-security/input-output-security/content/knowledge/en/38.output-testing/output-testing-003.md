# Testing JSON, XML, and Content-Type

An API can return business-correct data yet remain unsafe if the wire representation is malformed, uses the wrong media type, or causes the client and server to interpret the same bytes differently. JSON can contain out-of-contract fields, wrong data types, or overly deep structures. XML can trigger external entities if the parser is weakly configured. A `Content-Type` header that mismatches the body can cause clients to pick an unintended parser; missing charsets or content sniffing can also introduce compatibility bugs and security risks.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **Output Testing** chapter and focuses on testing JSON, XML, and `Content-Type` at the HTTP boundary. Testing must verify both the serialized body and the actual response headers, while exercising malformed data, wrong media types, charsets, resource limits, and parser behavior. Do not inspect only the controller object or DTO before framework serialization; observe the actual response bytes that the client receives.

## 1. Testing the Wire Representation

An HTTP response consists of several interrelated parts:

- Status code: processing outcome and request semantics.
- Content-Type: media type and parameters such as charset.
- Content-Encoding: how the body is compressed on the wire, such as gzip or br.
- Content-Length or transfer framing: message size/framing per the HTTP version.
- Body bytes: the actual serialized representation.
- Other security headers: `X-Content-Type-Options`, `Cache-Control`, `Content-Disposition`, and CSP depending on the use case.

A unit test calling a controller method and comparing a DTO only proves the logic returns an object. It does not prove the serializer produces valid JSON/XML, that headers are configured properly, or that a reverse proxy does not alter the response. For critical APIs, test through the framework's HTTP test client or integration tests against a running server.

### 1.1. Minimum Test Matrix

| Component | What to Verify |
|---|---|
| Status | Status code matches success, validation error, authorization failure, and not found cases. |
| Content-Type | Correct media type for the response body, independent of filename or client-guessed content. |
| Charset | Actual encoding matches the declaration; Unicode data round-trips accurately. |
| JSON/XML syntax | Body parses cleanly with an independent parser and has no trailing garbage. |
| Schema/contract | Fields, types, required/optional flags, nullability, enums, and nesting match the contract. |
| Field exposure | No secrets, internal fields, or properties the actor is not authorized to view are exposed. |
| Resource limits | Body size, depth, element/token count, and processing time stay within budget. |
| Error response | Errors have a consistent format without exposing stack traces or parser internals. |
| Security headers | Appropriate headers are returned on the right routes and statuses. |
| Negotiation | `Accept` and `Content-Type` are handled according to documented rules. |

## 2. Content-Type and Accept Do Not Serve the Same Role

Two headers are frequently confused:

- **Content-Type** describes the media type of the current representation. For a request, it describes the body sent by the client; for a response, it describes the body returned by the server.
- **Accept** indicates which media types the client prefers to receive in the response.

Example:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
~~~

The request body is sent as JSON and the client wants a JSON response. The server must check the request `Content-Type` against the endpoint contract; when selecting the response, the server must handle `Accept` according to published content negotiation rules.

Do not use `Accept` to pick the parser for the request body. Do not use the request's `Content-Type` to decide the response format unless the API contract specifies it. If a client sends an unsupported media type, the server can return `415 Unsupported Media Type`. If a client requests a representation the server cannot provide, it can return `406 Not Acceptable` per API semantics.

### 2.1. Media Types Must Be Compared Structurally

Do not compare headers by substring matching such as checking whether the string contains `json`. Parse the media type according to its grammar, compare type/subtype and parameter names case-insensitively, and apply a specific allowlist.

Examples of media types an API might support:

- `application/json`
- `application/problem+json` for error representations per contract
- `application/xml` if the API supports XML
- `application/vnd.example.order+json` for vendor-specific representations

Do not blindly accept every media type ending in `+json` or `+xml` if the API only supports a specific set of types. The suffix indicates the format family structure, but it does not authorize arbitrary schemas or handlers.

### 2.2. Wrong or Missing Content-Type

Test these cases:

- Request with a JSON body and `Content-Type: text/plain`.
- Request with an XML body and `Content-Type: application/json`.
- Missing `Content-Type` on an endpoint requiring a body.
- `Content-Type` with unsupported parameters.
- Malformed media type syntax or duplicate/conflicting values.
- Valid `Content-Type` with a malformed or out-of-schema body.

The server must respond per contract and must not arbitrarily try multiple parsers in sequence. Auto-detecting bodies by trying JSON and then XML can create parser differentials, make behavior unpredictable, and widen the attack surface. If an endpoint supports multiple formats, select the parser from the parsed, allowlisted media type.

## 3. Testing JSON Responses

JSON is the standard format for APIs. Tests should verify syntax, schema, semantics, and absence of data leaks:

- Body parses as a single JSON value; no unexpected prefix or suffix.
- Field names and casing match the schema.
- Types are not unexpectedly altered, e.g., large IDs converted into floating-point numbers.
- Missing, null, empty, and default values preserve their intended semantics.
- Enums and timestamps match the expected format.
- Arrays/objects stay within element count and depth limits.
- Internal fields, password hashes, tokens, secrets, or cross-tenant data are not exposed.
- Strings containing quotes, backslashes, control characters, and Unicode serialize validly.

### 3.1. The JSON Serializer Must Handle Escaping

Do not build JSON through manual string concatenation. Use Jackson or the framework's serializer:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
String body = mapper.writeValueAsString(responseDto);
~~~

The serializer handles JSON syntax such as quotes, backslashes, and control characters. However, the serializer does not decide which fields are allowed to be exposed. Use explicit response DTOs instead of directly serializing entities containing internal fields or lazy relationships.

Do not HTML-escape JSON prior to serialization. Do not treat JSON output as an HTML fragment. If JSON is embedded into HTML, protect the HTML parsing boundary additionally; loading JSON via a dedicated endpoint is usually safer.

### 3.2. Testing JSON Parsing and Contract

Example body check with Jackson:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderResponseTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void responseHasExpectedShape() throws Exception {
        String body = """
            {
              "id": "ord-123",
              "status": "accepted",
              "items": []
            }
            """;

        JsonNode root = mapper.readTree(body);

        assertTrue(root.get("id").isTextual());
        assertEquals("accepted", root.get("status").asText());
        assertTrue(root.get("items").isArray());
        assertFalse(root.has("accessToken"));
        assertFalse(root.has("passwordHash"));
    }
}
~~~

In endpoint tests, obtain the body from the actual HTTP response rather than hard-coding it as in the example. Parse using an independent mapper or differently configured parser whenever possible, then verify the schema/contract. If a test uses the exact same serializer and model on both sides, configuration bugs can be masked.

### 3.3. Duplicate JSON Object Keys

Some parsers accept JSON objects where the same key appears multiple times, picking the first value, the last value, or exhibiting implementation-dependent behavior. This can create discrepancies between the gateway, validator, logger, and application.

Example payload that should not be accepted if the contract requires unique keys:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Test parser configuration to detect duplicate keys and enforce a clear rejection policy at the input boundary. Never let one layer validate the first value while the processing layer uses the last value. For server-generated output, standard serializers normally do not emit duplicate properties from an ordinary DTO, but regression tests remain valuable when using custom serializers or dynamic maps.

### 3.4. JSON Numbers and Precision

JSON numbers do not mandate identical precision limits across all runtimes. JavaScript `Number` cannot accurately represent all very large integers. If an API sends 64-bit database IDs or monetary amounts where precision matters, the contract must specify the representation clearly:

- Large IDs may be serialized as strings per contract.
- Currency should have clear decimal semantics, avoiding unsuitable binary floating-point math.
- Ranges and scales must be validated prior to serialization.
- Client and server must test round-tripping across supported runtimes.

Do not silently change a number into a string within an existing API version; that is a breaking contract change. Test min/max values, negative numbers if allowed, exponent notation, and precision boundaries.

## 4. Testing XML Responses

XML has element structure, attributes, namespaces, encoding declarations, and potentially DTDs/entities. XML testing must verify:

- Well-formedness: exactly one document element, valid opening/closing tags, and valid namespaces.
- Schema: elements/attributes match the contract, ordering if schema-mandated, types, and cardinality.
- Encoding declaration and byte encoding are consistent.
- No internal fields or nodes outside the contract.
- No unnecessary DTDs or external entities are emitted.
- The serializer escapes text/attributes accurately for the XML context.
- No unexpected processing instructions or input-controlled namespaces.
- Size and depth stay within budget.

### 4.1. Use an XML Serializer Instead of String Concatenation

Do not construct XML via string concatenation:

~~~java
// Avoid building XML by concatenating raw values.
String xml = "<name>" + userName + "</name>";
~~~

Characters such as ampersands or less-than signs can make the document malformed; data inserted into attributes can break the structure further. Use an XML library or framework marshaller API to construct elements, text nodes, and attributes.

In Java, you can use JAXB, Spring OXM, or `XMLStreamWriter` depending on architecture. When using `XMLStreamWriter`, write data via `writeCharacters` or `writeAttribute` rather than concatenating markup. Test the final body with an independent XML parser.

### 4.2. XMLStreamWriter Example

~~~java
import java.io.StringWriter;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamWriter;

String toXml(String displayName) throws Exception {
    StringWriter output = new StringWriter();
    XMLStreamWriter writer = XMLOutputFactory
        .newFactory()
        .createXMLStreamWriter(output);

    writer.writeStartDocument("UTF-8", "1.0");
    writer.writeStartElement("profile");
    writer.writeStartElement("displayName");
    writer.writeCharacters(displayName);
    writer.writeEndElement();
    writer.writeEndElement();
    writer.writeEndDocument();
    writer.close();

    return output.toString();
}
~~~

`writeCharacters` handles text according to XML rules; it does not replace business validation or output policies of another context. In real applications, use a byte output stream with a defined encoding and configure the response `Content-Type` accordingly. Do not rely on `StringWriter` to prove byte charset handling because `StringWriter` holds only characters.

## 5. XML Parser Hardening and XXE Regression Tests

If the API accepts XML, the parser must be configured not to process external entities or load unintended DTDs. XML External Entity (XXE) vulnerabilities can cause the parser to read local files, call internal URLs, or exhaust resources depending on configuration and library.

Common controls required:

- Disable DOCTYPE if the use case does not need DTDs.
- Disable external general entities and external parameter entities.
- Disable external DTD loading.
- Disallow XInclude if unnecessary.
- Limit entity expansion, document size, depth, and processing time.
- Configure an XML resolver to reject external resources.
- Use up-to-date XML libraries and verify configuration on the exact parser instance actually used by the framework.

Example JAXP configuration to verify against your provider and Java version:

~~~java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

This configuration template must be verified against the actual parser provider; some providers may not support a given feature/property and may throw an exception. Do not swallow configuration exceptions and continue parsing as if hardened. If the framework instantiates parsers itself, configure the factory at the exact integration point used by the framework.

### 5.1. Testing XXE and External Access

Tests should run in an isolated environment using a test-controlled, harmless marker endpoint/file. Verify the parser rejects DTDs/external entities or performs zero network/file access per policy. Never use production metadata addresses, secret files, or real internal services as test targets.

Beyond XXE, test entity expansion and deep nesting to confirm the parser stops at the configured limits without exhausting CPU/memory budgets. Do not merely assert HTTP 400; verify there is no unexpected outbound request or file access.

## 6. Content-Type, Charset, and Byte Encoding

`Content-Type` may contain a `charset` parameter. For JSON in modern systems, UTF-8 is the interoperable default; do not rely on arbitrary charsets unless the contract explicitly supports them. XML encoding declarations and byte-order mark behavior must be handled consistently.

Test:

- JSON responses carry `Content-Type: application/json` per contract.
- XML responses carry `Content-Type: application/xml` or the published vendor media type.
- Declared charset matches the actual byte encoding.
- Vietnamese Unicode, non-BMP characters, combining marks, and special characters round-trip accurately.
- Malformed byte sequences are not silently replaced with substitution characters if doing so alters semantics.
- No double encoding or decoding using the host's default charset occurs.
- `Content-Encoding` and `Content-Length`/framing remain valid when responses are compressed or streamed.

Do not infer charset from headers if the framework has serialized the body into bytes using a different encoding. Tests must inspect raw bytes or decode using the declared charset, rather than relying only on strings already decoded by an HTTP test client.

## 7. Content-Type Sniffing and X-Content-Type-Options

Browsers may sometimes sniff content types in certain contexts. For responses containing user-controlled data or files, do not rely on sniffing for the browser to decide interpretation. The `X-Content-Type-Options: nosniff` header instructs browsers not to sniff certain response types under applicable rules, particularly for script/style requests.

Test:

- JSON APIs return exact `application/json`.
- XML APIs return exact `application/xml` if XML is supported.
- Downloaded files carry an appropriate `Content-Type` or `application/octet-stream` when a type cannot be safely determined.
- `X-Content-Type-Options: nosniff` is present on responses requiring protection.
- `Content-Disposition: attachment` is used when files should not render inline.
- Static assets and API responses do not have their `Content-Type` altered out-of-contract by proxies.

`nosniff` is not a content filter and does not replace validation, sanitizers, or output encoding. Nor does it guarantee every navigation or file type cannot be rendered by browsers; `Content-Disposition`, origin isolation, and CSP must be chosen per resource type.

## 8. Accept Negotiation and Response Variants

If an endpoint supports both JSON and XML, test content negotiation:

- `Accept` with only `application/json`.
- `Accept` with only `application/xml`.
- `Accept` listing multiple media types with differing q-values.
- Wildcard `Accept` such as `application/*` or `*/*`.
- `Accept` containing no supported media types.
- Malformed `Accept` or invalid parameters.
- Clients sending duplicate `Accept` headers or conflicting values that proxies/frameworks might interpret differently.

The server must pick the representation per contract and return the matching `Content-Type`. If responses vary by `Accept`, caches must handle `Vary: Accept` properly so a JSON representation is never served to a client requesting XML or vice versa.

Do not choose response formats based on `User-Agent` or undocumented query parameters. If an endpoint only supports JSON, state that clearly in the contract and return consistent responses; do not generate XML simply because the client sent `Accept: application/xml`.

## 9. Header and Body Must Be Consistent

Testing that the body parses is not enough. A JSON body with `Content-Type: text/html` can be handled differently by clients; an XML body with a JSON media type can cause clients to misparse it. Reverse proxies, API gateways, or middleware may modify headers after the application produces a response.

For every response:

1. Determine the serializer and media type from the endpoint/negotiation.
2. Serialize the body in the matching format.
3. Set `Content-Type` via the framework response API.
4. Check charset and `Content-Encoding`.
5. Verify security headers.
6. Test responses through the gateway/proxy if present.

Do not manually compute `Content-Length` from a `String` character count; length must reflect the actual byte representation and should usually be managed by the server/container. Never construct headers by concatenating user data. `Content-Type` is server-determined metadata derived from the selected handler/representation, never taken directly from a filename or request body.

## 10. Testing Error Responses and Parser Failures

JSON/XML parse errors need stable responses that do not leak parser internals:

- Return status and error codes per contract.
- Do not return stack traces, internal class names, file paths, or parser implementation details.
- Do not echo the entire malformed payload back in the response.
- Do not log unbounded raw bodies; use request IDs and bounded error locations.
- Do not return overly granular differences that reveal sensitive schema details if the threat model forbids it.
- Ensure error responses also carry a valid `Content-Type` and stable schema.

Example JSON error representation:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST_BODY",
    "message": "Invalid request body.",
    "requestId": "req-7f2a"
  }
}
~~~

If a request asks for XML but sends a malformed body, the API may still return errors in JSON or XML depending on the contract; this rule must be documented and tested. Never allow exception handlers to return default HTML error pages on API endpoints when clients expect JSON/XML.

## 11. Java Integration Tests with Spring MockMvc

MockMvc can verify response status, headers, and body after Spring MVC performs content negotiation and serialization:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(get("/api/v1/orders/ord-123")
        .accept("application/json"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith("application/json"))
    .andExpect(jsonPath("$.id").value("ord-123"))
    .andExpect(jsonPath("$.accessToken").doesNotExist());
~~~

This test verifies several response properties. Add assertions for charset, security headers, schema, and disallowed fields. `contentTypeCompatibleWith` checks compatible media types; if the contract mandates specific parameters, verify the full header using a media-type parser or explicit assertions.

For requests with the wrong media type:

~~~java
mockMvc.perform(post("/api/v1/orders")
        .contentType("text/plain")
        .content("{\"quantity\":1}"))
    .andExpect(status().isUnsupportedMediaType());
~~~

This test illustrates an endpoint accepting only JSON. If the application uses custom exception advice, check both the error body and `Content-Type` of the error response. For XML, use `contentTypeCompatibleWith("application/xml")` and parse the body using a hardened XML parser inside the test.

MockMvc does not traverse the network stack, reverse proxy, or CDN. For header rewriting, compression, TLS termination, and cache behavior, add integration tests against the actual server/gateway.

## 12. Boundary Testing JSON/XML

Create deliberate boundary test data:

| Category | JSON | XML | Expected Result |
|---|---|---|---|
| Syntax | Missing braces, trailing commas, trailing garbage | Unclosed tags, multiple root elements | Rejected per error contract. |
| Encoding | Valid UTF-8, malformed byte sequences | Declaration mismatching byte encoding, unusual BOM | Not misparsed or silently substituted. |
| Unicode | Vietnamese, emoji, combining marks, surrogate edge cases | Text/attributes with Unicode and entities | Round-trips accurately per contract. |
| Duplicate fields | Duplicate object keys | Duplicate attributes or out-of-schema repeated elements | Rejected or handled per schema; no parser differential. |
| Type | String instead of integer, null instead of object | Element with wrong type per XSD | Controlled validation failure. |
| Range | Numbers exceeding min/max, high precision | Numeric values exceeding range/scale | Rejected before business side effects. |
| Structure | Deep objects, large arrays, many properties | Deep elements, many nodes/attributes | Stopped by depth/count budget. |
| Size | Body just under and over threshold | Body just under and over threshold | Exact boundary; no resource exhaustion. |
| External references | Entities not applicable to JSON | DOCTYPE, external entities, XInclude | No out-of-policy file/network access. |
| Schema | Unknown fields, new enums | Unknown namespaces/schema locations | Handled per contract; no arbitrary URL schema fetching. |
| Content mismatch | JSON body with XML Content-Type | XML body with JSON Content-Type | No arbitrary parser fallback; proper error returned. |

Boundary tests must include values immediately below, equal to, and above thresholds. Verify that rejected requests occur prior to creating side effects. For responses, verify data is not silently truncated and headers accurately reflect the representation.

## 13. Testing Content-Type and Security Headers by Endpoint

Build an endpoint × media type matrix:

| Endpoint | Request Content-Type | Accept | Expected Outcome |
|---|---|---|---|
| JSON-only API | `application/json` | `application/json` | Processes request, returns JSON response. |
| JSON-only API | `text/plain` | `application/json` | 415 or matching contract error; no auto-parsing. |
| JSON-only API | `application/json` | `application/xml` | 406 or JSON response per published policy. |
| XML-enabled API | `application/xml` | `application/xml` | Safely parses XML, returns XML response. |
| XML-enabled API | `application/xml` | `application/json` | Parses XML, returns JSON response if negotiation supported. |
| Bodyless read-only API | No body | `application/json` | Returns JSON response; does not needlessly demand Content-Type. |
| File download | Not applicable or per contract | `*/*` | Accurate Content-Type/Disposition and appropriate `nosniff`. |

Do not mechanically enforce 415 on requests without a body. A GET endpoint that takes no body may not need a `Content-Type`. Conversely, a POST endpoint requiring a JSON body must reject unsupported media types.

Verify related headers:

- `X-Content-Type-Options: nosniff` on applicable responses.
- `Cache-Control` appropriate for sensitive data.
- `Content-Disposition: attachment` for files that should not render inline.
- `Content-Security-Policy` for HTML pages or preview documents when required by the use case.
- `Vary: Accept` when the response representation varies by `Accept`.

Do not add CSP to every JSON response as a substitute for `Content-Type`. Choose headers according to representation type and how browsers consume the response.

## 14. Fuzzing and Property-Based Tests

Parsers are complex input-processing surfaces. Beyond fixed fixtures, use fuzzing/property-based tests to generate:

- Unicode strings, control characters, and malformed encodings.
- Deeply nested JSON objects/arrays or objects with many properties.
- XML namespace, entity, attribute, and element combinations.
- Media types with unusual parameters, whitespace, case variations, or duplicates.
- Payloads near size/token/depth limits.
- Large numeric strings, exponents, decimal precision, and boundary values.

The goal is not merely finding crashes. Tests must confirm the parser rejects safely, performs no unintended outbound requests, produces no side effects prior to validation, and does not cause workers to exceed resource budgets. Configure timeouts, memory limits, and reproducible seeds for fuzzing; do not run unbounded fuzzers in standard CI.

## 15. Common Implementation Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Testing only DTOs, not HTTP responses | Fails to catch broken serializers or headers. | Check wire responses via an HTTP test client. |
| Comparing `Content-Type` via substring | Can accept unsupported media types. | Parse the media type and apply an allowlist. |
| Using `Accept` to choose the request parser | Selects the wrong parser for the body. | Use `Content-Type` for the request representation. |
| Auto-detecting JSON/XML by trying multiple parsers | Parser differentials and unpredictable behavior. | Select parser based on verified media type. |
| Manually concatenating JSON/XML | Escaping and syntax are easily broken. | Use standard serializers/marshallers. |
| Checking only XML well-formedness | XXE or external resource access may remain possible. | Harden the parser, disable external entities/DTDs, and test outbound access. |
| Limiting only compressed size | Decompressed payloads can expand massively. | Limit decoded bytes, depth, node count, and time. |
| Ignoring charset | Corrupted Unicode or parser misinterpretation. | Specify encoding explicitly and test raw bytes. |
| Not checking duplicate JSON keys | Gateway and application may read different values. | Reject duplicate keys per policy. |
| Treating `nosniff` as a sanitizer | Dangerous content can still be returned and handled in other contexts. | Proper validation, sanitizers/encoding, and media types. |
| Error handler returning HTML for an API | Clients get an out-of-contract representation; debug pages may leak. | Consistent error DTOs and `Content-Type`. |
| Not testing through proxies/CDNs | Headers or compression may change downstream of the application. | Integration tests through the actual deployment path. |

## 16. Design and Review Checklist

1. Do tests retrieve response bytes through the HTTP layer instead of calling controllers/serializers directly?
2. Does `Content-Type` match the media type and parameters specified by the endpoint contract?
3. Does `Accept` negotiation handle wildcards, q-values, unsupported types, and `Vary: Accept`?
4. Is the request parser selected from parsed, allowlisted `Content-Type` rather than arbitrary auto-detection?
5. Is JSON valid, matching schema/types/nullability, and free of internal field leaks?
6. Are duplicate JSON keys detected or rejected consistently?
7. Are number precision, Unicode, string length, depth, token count, and array count boundary-tested?
8. Are XML serializers/parsers hardened, with DTD, external entities, XInclude, and external schema access controlled?
9. Does the declared charset match the raw bytes, and do tests cover Unicode and malformed encodings?
10. Are `X-Content-Type-Options`, `Cache-Control`, `Content-Disposition`, and CSP applied properly per response type?
11. Do error responses maintain a stable `Content-Type`/schema and avoid stack traces/parser details?
12. Do tests verify zero outbound file/network access from the XML parser?
13. Are there integration tests through the gateway/proxy/CDN covering headers, compression, and content negotiation?
14. Do fuzz/property-based tests have proper timeouts and resource budgets?

Testing JSON, XML, and `Content-Type` must verify the representation clients actually receive: parseable body, valid schema, consistent byte encoding, and headers accurately describing the body. JSON requires checking duplicate keys, precision, Unicode, and structural limits; XML requires parser hardening against XXE and external resource access. `Content-Type` and `Accept` must be handled in their distinct roles, while `nosniff` and supplementary security headers protect how browsers use responses. Test both error paths and proxy paths to ensure no layer alters representations outside the contract.
