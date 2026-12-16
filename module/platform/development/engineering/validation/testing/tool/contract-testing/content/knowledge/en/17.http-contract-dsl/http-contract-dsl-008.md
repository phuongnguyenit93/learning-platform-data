# Using Sample Files for Request or Response Content

In **Spring Cloud Contract (SCC)**, an HTTP contract usually describes method, URL, headers, request body, and response body in Groovy DSL or YAML. When a payload has only a few fields, writing the body inline inside the contract is very readable. However, for a multi-line order, a validation error form, an XML document, or binary content, embedding the entire payload in the DSL makes the contract long, hard to review, hard to reuse, and prone to bracket or escaping mistakes.

**External body sample files** (*external body file, fixture file*) move request/response contents into separate files while the contract DSL keeps the interaction definition. In Spring Cloud Contract Groovy DSL, the primary declarations are `bodyFromFile(...)` for text-readable contents and `bodyFromFileAsBytes(...)` for byte-level payloads. Files are versioned alongside the contract so generated provider tests and stubs share the same source of expectations.

However, moving bodies to external files **does not automatically turn every value into a type matcher**. A fixed JSON example can become too tight if IDs, timestamps, or correlation IDs vary; large files can also accidentally contain sensitive data. You must understand file resolution mechanics, how to combine matchers, paths, encoding, and test/stub generation behavior.

This lesson belongs to the **HTTP Contract DSL** section, within Java/Spring contract testing using **Spring Cloud Contract, Pact/Pact Broker, and CI/CD**. After this lesson, you can:

- Choose when to inline bodies versus when to use sample files.
- Organize contracts, JSON/XML/binary fixtures, and paths so CI can reproduce builds.
- Declare request and response bodies from files using Spring Cloud Contract.
- Distinguish text files from binary files; understand Content-Type and byte encoding.
- Combine static payloads with matching rules for dynamic data.
- Understand how generated provider tests, stubs, and consumer tests use files.
- Detect missing files, wrong paths, escaping issues, null/type errors, stale fixtures, and secret leaks.

---

## 1. What Problem Do Sample Files Solve?

Suppose `checkout-service` is the consumer sending an order-creation request to `order-service`:

~~~http
POST /v1/orders
Content-Type: application/json
Accept: application/json
~~~

The request has many fields:

~~~json
{
  "customerId": "CUS-TEST-91",
  "currency": "VND",
  "shippingAddress": {
    "city": "Da Nang",
    "countryCode": "VN"
  },
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 2,
      "unitPriceCents": 125000
    },
    {
      "sku": "SKU-NOTE-3",
      "quantity": 1,
      "unitPriceCents": 29000
    }
  ]
}
~~~

The 201 response also has multiple fields and nested structures. Writing the entire body as Groovy maps and lists inside a contract forces readers to scroll past dozens of lines of data before seeing status, headers, and business conditions.

Extracting bodies into `request.json` and `response.json` keeps the DSL focused on **how the two systems communicate**:

~~~groovy
Contract.make {
    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('request.json')
    }
    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('response.json')
    }
}
~~~

This is a basic **Groovy DSL** example. Files must be placed where the active SCC version's plugin can resolve them. The contract still describes one request and one response; bodies are simply moved to external resources.

### 1.1. Inline Body vs External Body

| Criterion | Inline body in DSL | Body from sample file |
|---|---|---|
| 2–5 field payload | Very readable | May create unnecessary files |
| Multi-level JSON, many elements | DSL gets long and hard to review | JSON gets independent syntax highlighting and formatting |
| Multi-line XML/HTML | Careful escaping/quoting required | Keeps sample close to real format |
| Binaries like PDF/PNG | Unsuitable for direct embedding | Use byte file |
| Comparing changes | DSL diff can get noisy | Payload diff is separate and focused |
| Dynamic matchers | Direct DSL is often convenient | Matchers must be placed outside the body file |
| Sample reuse | Can use helper code | Can use fixture files, but avoid mutable sharing |
| Contract traceability | One file holds everything | Multiple files must be versioned together |

**Pragmatic rule:** inline the body if it makes the contract clearer; use sample files if content is large enough or has a special format that makes inlining hard to manage. Do not split a single-field payload into an external file just because the tool allows it.

## 2. How Should Directory Structures Be Organized?

For a Spring Boot provider using the Maven plugin, an illustrative structure:

~~~text
order-service/
├── pom.xml
└── src/
    └── test/
        ├── java/
        │   └── com/acme/orders/contract/
        │       └── BaseContractTest.java
        └── resources/
            └── contracts/
                └── orders/
                    └── create-order/
                        ├── create-order.groovy
                        ├── request.json
                        ├── response.json
                        └── validation-error.json
~~~

Here:

- `create-order.groovy` describes the interaction.
- `request.json` is the body sent to the provider.
- `response.json` is the provider's success body.
- `validation-error.json` is an error body for a corresponding contract.
- `BaseContractTest.java` configures how generated tests call the real application.

Keeping related files close helps reviewers locate examples. File names should describe context; if a directory holds multiple interactions, use names like `create-order-request.json` or `create-order-201-response.json` to prevent mix-ups.

### 2.1. Paths in `bodyFromFile`

A declaration like:

~~~groovy
bodyFromFile('request.json')
~~~

references a body resource where the **contract converter** knows to look inside contract sources. In common setups, files sit next to the contract or at a plugin-supported relative path. However, path resolution, contract dependency mechanisms, and packaging targets can vary by **Spring Cloud Contract version and contract delivery method**.

Therefore:

1. Place files next to the contract in simple setups.
2. Use relative paths portable alongside sources.
3. Avoid absolute paths like `C:\Users\dev\Desktop\request.json`.
4. Never point to resources existing only on a developer's laptop.
5. Verify generated tests/stubs actually build properly from the files in real builds.
6. If contracts arrive from a separate artifact, body files must also be packaged inside that artifact in the structure supported by the converter.

**Do not think `bodyFromFile` reads the file at runtime when sending requests.** The plugin normally reads resources during contract processing/build; generated tests and stubs use generated/converted data. Editing the file after tests have already been generated will not automatically update old sources/stubs.

## 3. Complete Example: Request JSON from File

Suppose the endpoint accepts an order-creation request:

~~~http
POST /v1/orders
Content-Type: application/json
Accept: application/json
~~~

Create `request.json` next to `create-order.groovy`:

~~~json
{
  "customerId": "CUS-TEST-91",
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 2,
      "unitPriceCents": 125000
    }
  ]
}
~~~

Groovy contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create an order from an HTTP JSON request'

    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }
        bodyFromFile('request.json')
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('response.json')
    }
}
~~~

On the **provider** side, generated tests will send requests based on the contract to the implementation per configured test mode. On the **stub** side, mappings will simulate the interaction for consumers. Both are meaningful only when contracts are discovered by the plugin, tests are generated/executed, and stubs are packaged properly.

### 3.1. What to Keep Stable in Request Files

- JSON syntax must be valid.
- Data types must be accurate: `quantity` and `unitPriceCents` are numbers, not strings.
- Key names must match the wire contract: `customerId` is not `customerID`.
- Array contents must represent the scenario the consumer actually sends.
- Example data must be synthetic, never real customer data.

Do not use body files to describe every request field the provider API can possibly accept. Contracts should protect what **consumers actually use**, avoiding coupling providers to unnecessary details.

## 4. Complete Example: Response JSON from File

File `response.json`:

~~~json
{
  "orderId": "ORD-42",
  "status": "CREATED",
  "currency": "VND",
  "totalCents": 250000,
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 2,
      "lineTotalCents": 250000
    }
  ]
}
~~~

Response in contract:

~~~groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
        header('Location', '/v1/orders/ORD-42')
    }
    bodyFromFile('response.json')
}
~~~

Remember that response contracts also include **status and headers**. A JSON file cannot express that the endpoint must return 201 or a `Location` header. If the consumer reads `Location` to fetch the new order, declare the header in the DSL.

### 4.1. Sample Files and Real Values

Sample files usually hold **repeatable example values**. If the provider generates random `orderId` values at runtime, provider verification can fail when demanding exact `ORD-42`. There are two options:

- Isolate provider state/fixtures so the response produces the fixed example value, if that reflects the needed test.
- Combine response matchers to accept an ID of the right type/format, while keeping required business constants exact.

Do not turn every field into a flexible matcher. `status=CREATED`, `currency=VND`, or an error code may need exact matching if consumers rely on those values.

## 5. How Do `bodyFromFile` and `bodyFromFileAsBytes` Differ?

Two mechanisms commonly mentioned in Spring Cloud Contract Groovy DSL:

| Declaration | Purpose | Example |
|---|---|---|
| `bodyFromFile('request.json')` | Body content from file as text/JSON/XML | Order-creation JSON request |
| `bodyFromFile('response.xml')` | XML text body content | Invoice XML response |
| `bodyFromFileAsBytes('document.pdf')` | Body content as raw bytes | PDF download response |
| `bodyFromFileAsBytes('image.png')` | Binary payload | Image response |

Check the plugin/converter of your **pinned SCC version** to confirm syntax and applicability for requests/responses, especially regarding binaries and content types.

### 5.1. Using `bodyFromFile` for Text

For JSON/XML/text:

~~~groovy
request {
    method 'POST'
    url '/v1/orders'
    headers {
        contentType(applicationJson())
    }
    bodyFromFile('request.json')
}
~~~

Body format is interpreted alongside Content-Type and corresponding matchers. JSON files must be saved in the encoding expected by build/tooling, typically UTF-8.

### 5.2. Using `bodyFromFileAsBytes` for Binary

Example contract returning a PDF:

~~~groovy
Contract.make {
    description 'Download generated invoice PDF'

    request {
        method 'GET'
        url '/v1/invoices/INV-42/document'
    }

    response {
        status OK()
        headers {
            contentType('application/pdf')
        }
        bodyFromFileAsBytes('invoice-example.pdf')
    }
}
~~~

Here the body is **a sequence of bytes**, not a JSON tree. A single byte difference can have different implications depending on contract, encoding, and matching mechanism. Do not apply JSONPath matchers to a PDF. If the consumer only needs Content-Type, headers, PDF signature, or ability to open the document, consider adding dedicated tests for those goals; do not always enforce an exact full-byte PDF match when documents embed dynamic timestamps or metadata.

### 5.3. Do Not Use Binary to Dodge JSON Mismatches

If the content is JSON, use a JSON file with appropriate matchers to verify fields/types/shapes. Converting JSON into a byte fixture just to pass a test defeats structural checking or makes the expected body overly rigid. Choose representations according to **payload semantics**, not the easiest way to dodge a failure.

## 6. Request Body Files and Response Body Files Have Different Roles

An HTTP contract has two sides:

~~~mermaid
flowchart LR
  C["Consumer HTTP client"] -->|"Request body"| P["Provider endpoint"]
  P -->|"Response body"| C
  RQ["request.json"] -.-> C
  RS["response.json"] -.-> P
  DSL["Groovy/YAML contract<br/>method, URL, headers, status"] -.-> RQ
  DSL -.-> RS
~~~

On the **request** side:

- Provider verification checks whether the provider handles the example request.
- Consumers using stubs need to send requests matching contract specifications so the stub recognizes the interaction.
- If the request has dynamic IDs or timestamps, request matchers must allow intentional variation.

On the **response** side:

- Generated provider tests verify the implementation's response against expectations.
- Stub Runner returns the sample response so consumers test deserialization and handling logic.
- Response fields the consumer actually reads must be protected by expected values, types, or suitable matchers.

**Use the same file for request and response only when both bodies genuinely share schema/semantics.** Usually request DTOs and response DTOs differ: responses add generated IDs, statuses, links, and server timestamps. Splitting files avoids hiding those differences.

## 7. Combining Body Files with `bodyMatchers`

An important question: *If the body comes from a file, can matching rules be used instead of exact-matching the entire payload?*

In Spring Cloud Contract lines supporting JSON body matchers combined with files, bodies can be supplied via files while matching rules sit in the DSL. Illustrative example:

~~~groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
    }
    bodyFromFile('response.json')

    bodyMatchers {
        jsonPath('$.orderId', byRegex('ORD-[0-9]+'))
        jsonPath('$.totalCents', byType())
    }
}
~~~

The example expresses the **idea** of separating *example body* from *matching rules*. Verify matcher names, matcher direction (consumer/producer), and file-combination support in your **specific SCC Groovy DSL version**, as DSL APIs vary across releases. Do not copy an example into a POM assuming compatibility across every version.

### 7.1. Sample File Is an Example; Matchers Are Acceptance Conditions

Suppose the file contains:

~~~json
{
  "orderId": "ORD-42",
  "status": "CREATED",
  "totalCents": 250000,
  "currency": "VND"
}
~~~

Design rules:

| Field | In example | What to verify |
|---|---|---|
| `orderId` | `ORD-42` | String matching identifier format, not necessarily exact |
| `status` | `CREATED` | Exact if consumer branches on status |
| `totalCents` | `250000` | Number/integer; may need additional value-range constraints |
| `currency` | `VND` | Exact if consumer supports only VND |
| `createdAt` | Sample ISO timestamp | Format, without locking a specific instant if dynamic |

If no matchers are declared while the response file contains a fixed ID, generated provider tests may demand that exact value. If a matcher is too broad and permits arbitrary strings, the provider can return invalid business data while tests still pass. Find the balance based on client needs.

### 7.2. Request and Response Matchers Are Not Completely Symmetric

Request bodies are data **sent by the consumer**; stubs need to know which requests to accept. Response bodies are data **returned by the provider**; generated provider tests must verify provider outputs. Contract DSLs distinguish consumer-side/producer-side values and directional matching rules.

Therefore, do not blindly copy response matchers onto requests. Determine **which side generates real data and which side must accept variation**, and read generated tests/stub mappings to confirm semantics.

### 7.3. Files Are Not Arbitrary Template Engines

`bodyFromFile` normally reads sample content, meaning strings like `${orderId}` or `{{orderId}}` in JSON will not automatically interpolate. Do not expect the converter to substitute environment variables or bind fields from request to response unless using a documented DSL feature.

If responses need values derived from requests, look for dynamic value/expression mechanisms supported by your **SCC version**, or design explicit fixtures. Never insert placeholders only to have stubs return raw literal strings unexpectedly.

## 8. XML and Other Text-Based Bodies

Not just JSON — body files are useful for XML:

File `response.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
    <invoiceId>INV-42</invoiceId>
    <currency>VND</currency>
    <totalCents>250000</totalCents>
</invoice>
~~~

Contract:

~~~groovy
Contract.make {
    request {
        method 'GET'
        url '/v1/invoices/INV-42'
        headers {
            accept('application/xml')
        }
    }
    response {
        status OK()
        headers {
            contentType('application/xml')
        }
        bodyFromFile('response.xml')
    }
}
~~~

XML requires attention to **namespaces, attributes, text nodes, and encoding**. Two XML documents that look similar yet differ in namespaces may not be equivalent. If XPath matchers are needed, check DSL/test modes supported by your SCC version; avoid full-byte XML comparisons when only key structures and values matter.

### 8.1. `text/plain` and Special Characters

Text files preserve newlines, brackets, quotes, and Unicode without multi-layer DSL escaping. However, "looks identical in an editor" does not mean identical bytes: CRLF differs from LF, and UTF-8 BOM or trailing newlines may be present. If provider/client depend on exact bytes, specify encoding and line endings explicitly.

If text content represents a structured protocol (CSV, XML, NDJSON), add supplementary tests for grammar and semantics; do not assume matching a fixture string covers all risks.

## 9. JSON/YAML DSL: Do Not Confuse Contract Files with Body Files

Spring Cloud Contract can use Groovy DSL or YAML to define contracts. **`.groovy`/`.yml` files are interaction definitions**; `.json`/`.xml`/`.pdf` files are sample bodies.

Depending on SCC version, YAML DSL may declare body file references using a property corresponding to `bodyFromFile`. Conceptual syntax illustration:

~~~yaml
request:
  method: POST
  url: /v1/orders
  headers:
    Content-Type: application/json
  bodyFromFile: request.json

response:
  status: 201
  headers:
    Content-Type: application/json
  bodyFromFile: response.json
~~~

**This is a conceptual syntax sketch, not a guarantee that every YAML DSL release accepts these exact keys and format.** For projects using YAML, verify documentation for your pinned release and inspect real generated tests/stubs before applying. Do not invent YAML keys by guessing from Groovy `bodyFromFile`.

If a release's converter lacks the exact file-referencing feature a project needs, use Groovy DSL for that interaction or adjust packaging under supported APIs. Never add unknown YAML fields assuming a green build means they were processed.

## 10. Large Files, Nested JSON, and Data Arrays

A complex sample body can contain:

~~~json
{
  "orderId": "ORD-42",
  "customer": {
    "id": "CUS-TEST-91",
    "address": {
      "city": "Da Nang",
      "countryCode": "VN"
    }
  },
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 2,
      "discounts": [
        {
          "code": "WELCOME",
          "amountCents": 10000
        }
      ]
    }
  ],
  "totals": {
    "subtotalCents": 250000,
    "discountCents": 10000,
    "payableCents": 240000
  }
}
~~~

Extracting to a file makes reading structure intuitive, yet does not remove the duty to verify:

- `items` is an array; `customer` is an object.
- `quantity` and money fields are numbers, not strings.
- `discounts` is an array of objects; changing it to an object is breaking.
- `null` differs from a missing field.
- Key names must match, e.g., `totalCents` differs from `total_cents`.
- Extra fields usually differ from changing the path of a field required by consumers.
- Object key order should not be treated as a business rule; array element order may carry meaning.

### 10.1. Do Not Turn External Files into Snapshots of Entire Domain Models

If a fixture has hundreds of fields yet the consumer reads only 5, the contract risks locking the provider to implementation details. Use the minimal body sufficient for the interaction. Large files should have a clear rationale: complex schemas consumed by clients, validation errors, genuinely deep XML, or tested binaries.

An overly broad snapshot increases unnecessary failures when the provider adds fields. An overly loose snapshot misses deleted fields. Reviews must be guided by consumer behavior.

## 11. Null, Empty, and Missing Must Be Expressed Intentionally

In JSON files, these three cases:

~~~json
{ "notes": null }
~~~

~~~json
{ "notes": "" }
~~~

~~~json
{}
~~~

are not equivalent. When copying bodies from databases or API tools, verify which cases the contract truly allows.

For example:

- `notes: null`: field is present, value is null.
- `notes: ""`: field is present, value is empty string.
- No `notes`: field is absent.

If a consumer Java DTO uses `String notes`, both null and absent may map to Java `null`, yet that **does not prove the HTTP contracts are identical**. If business logic needs to distinguish presence, contracts and clients should make it explicit.

Similarly:

~~~json
{ "items": [] }
~~~

differs from:

~~~json
{ "items": null }
~~~

and differs from:

~~~json
{ "items": {} }
~~~

Sample files make payload shapes easier to inspect, but only when generated tests/stubs use the right files and tight-enough matchers. Do not tweak a fixture "just to match the response" without first asking what the consumer actually expects.

## 12. How Do Provider Tests Execute with `bodyFromFile`?

On the provider side, the Spring Cloud Contract plugin typically executes the sequence:

~~~mermaid
flowchart TD
  A["Groovy/YAML contract source"] --> B["Locate body resource files"]
  F["request.json / response.json"] --> B
  B --> C["Convert contract"]
  C --> D["Generate provider test"]
  D --> E["Base test class + Spring test context"]
  E --> G["Call implementation endpoint"]
  G --> H["Verify status, headers, body + matchers"]
  H --> I{"Result"}
  I -->|"Pass"| J["Provider satisfies tested contract"]
  I -->|"Fail"| K["Mismatch report / build gate"]
~~~

**Body from file does not replace the base test class.** Provider tests still require:

- Proper Spring profile/test mode.
- Appropriate HTTP target such as MockMvc, WebTestClient, or equivalent.
- Fixture/state data so requests yield the expected response.
- Aligned serializer/deserializer versions.
- Generated tests actually compiled and executed, not skipped.

If the sample request contains `customerId=CUS-TEST-91`, the provider needs matching data conditions. Fixtures existing only in staging make CI flaky. Use an isolated test database and synthetic data.

### 12.1. What Happens When Editing the File Without Regenerating?

If someone edits `response.json` after tests and stubs have already been generated, generated code or mappings may still contain old values. Running tests without regenerating can miss the new change. Therefore, CI should run the required lifecycle/goals from clean sources and verify outputs are updated.

Never edit generated Java or stub mappings to avoid fixing the contract; those are build outputs. The authoritative source is the contract source and body fixtures.

## 13. Stub Generation and Stub Runner

On the consumer side, Spring Cloud Contract can generate a stub artifact from the same contract source. In stub mappings, request matchers decide which requests match; sample response bodies are returned so consumer tests verify clients.

~~~text
Contract DSL + request.json + response.json
       ↓
Spring Cloud Contract Maven/Gradle plugin
       ├── Generated provider test
       └── Stub mappings / stub artifact
                 ↓
           Maven repository
                 ↓
           Spring Cloud Contract Stub Runner
                 ↓
           Consumer HTTP client test
~~~

Thus, an overly "ideal" response fixture that does not reflect what the real provider returns can make **consumer Stub Runner tests pass** while provider verification fails. Both sides must follow the proper lifecycle:

1. Consumer Stub Runner tests confirm the client handles the stub as intended.
2. Provider generated tests confirm the implementation returns responses conforming to the contract.
3. Stub artifacts and provider artifacts share provenance to the contract revision.
4. CI/CD must know verified versions before release.

### 13.1. Stub Runner Does Not Read Body Files on the Consumer Machine from Original Paths

Normally the consumer fetches the **packaged stub artifact**; it does not need access to `src/test/resources/contracts/.../response.json` from the provider repository. Hence, if a file was omitted during packaging/generation, running Stub Runner later will not magically locate the file on a developer's machine.

When debugging, inspect mappings and published artifacts, not just source files on the provider laptop.

## 14. Example: 422 Validation Error with Dedicated Body

Create a separate interaction for invalid requests. Example `invalid-request.json`:

~~~json
{
  "customerId": "CUS-TEST-91",
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 0,
      "unitPriceCents": 125000
    }
  ]
}
~~~

File `validation-error.json`:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Order validation failed",
  "status": 422,
  "code": "ORDER_VALIDATION_FAILED",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

Contract `invalid-order.groovy`:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Reject non-positive item quantity'

    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('invalid-request.json')
    }

    response {
        status 422
        headers {
            contentType('application/problem+json')
        }
        bodyFromFile('validation-error.json')
    }
}
~~~

Here **status 422 and Content-Type belong to the DSL**, while the detailed body lives in the file. The consumer can branch on `ORDER_VALIDATION_FAILED` and `MUST_BE_POSITIVE`; those error codes should be checked tightly enough. Fields `title` or `detail` can be more flexible if shown only to humans.

### 14.1. Avoid Coupling to Prose Messages

If the validation file contains `"title": "Order validation failed"`, consider whether the consumer genuinely depends on that exact phrasing. Language changes, punctuation tweaks, or localization should not break contracts if the consumer only needs error codes. Use appropriate matchers or trim fixture bodies per need.

## 15. Dynamic Data: IDs, Timestamps, UUIDs, and Correlation IDs

A body file may contain:

~~~json
{
  "orderId": "ORD-42",
  "createdAt": "2026-12-12T10:00:00Z",
  "correlationId": "test-correlation-42"
}
~~~

If the provider generates these values dynamically, exact matching easily fails. How to handle:

1. **Clarify intent:** does the consumer need an exact value or just type/format?
2. **Keep examples stable:** the file holds valid sample values.
3. **Declare matchers:** JSONPath regex/type/date-time matchers in the DSL supported by your version.
4. **Inspect generated tests and stubs:** provider responses are matched properly, stubs return valid samples.
5. **Check relationships:** if response ID must equal URL ID, type matchers alone are insufficient; add appropriate assertions/bindings.
6. **Do not overlook security:** correlation IDs must not carry tokens or PII.

### 15.1. Do Not Embed Random Data Directly in Fixtures

Do not generate a different file on every build by injecting current timestamps or unseeded random UUIDs, unless a workflow truly requires it and records provenance. Contract artifacts should come from reproducible sources. Dynamic data should be expressed via matchers and application code, not by randomizing examples and publishing a new contract on every run.

### 15.2. Related Fields

For example, `totalCents = sum(quantity * unitPriceCents)`. JSON type matchers do not prove this relation. Contracts can protect field shapes/types, while business tests assert calculations. Do not try to force one large snapshot file to solve all business invariants.

## 16. File Encoding, Newlines, and Content-Type

Subtle errors when using external body files often stem from **how bytes are read**.

| Issue | Symptom | Remediation |
|---|---|---|
| UTF-8 vs other encoding | Vietnamese diacritics garbled | Standardize fixture/build encoding |
| UTF-8 BOM | Parser or byte comparison anomalies | Enforce explicit BOM/no-BOM policy |
| CRLF vs LF | Exact text/byte mismatch | Use consistent line-ending conventions and editor config |
| Trailing newline | Response text differs from expected | Check final byte of file |
| Wrong Content-Type | Client uses wrong decoder | Declare exact media type in DSL |
| Charset in header | Client decodes differently | Specify charset when required by protocol |
| File path case sensitivity | Passes locally on Windows, fails on Linux CI | Match exact casing everywhere |
| Binary opened in text editor | Bytes altered | Never edit binary files with text tools |

For example, a file containing `"city": "Đà Nẵng"`. If saved in a non-UTF-8 encoding while the plugin/test defaults to UTF-8, responses may show corrupted characters. Do not blame Jackson before inspecting raw bytes and charset.

### 16.1. Content-Type Must Reflect the Body

- JSON: `application/json`.
- Problem Details: `application/problem+json`.
- XML: `application/xml` or contract-specified media type.
- PDF: `application/pdf`.
- PNG: `image/png`.
- Plain text: `text/plain` with charset when needed.

A `.json` file extension does not automatically force HTTP responses to use `application/json`. Headers in the contract/provider still govern what is advertised to consumers.

## 17. Differences Between Spring Cloud Contract and Pact Regarding Body Files

Pact JVM can also use fixture files inside **consumer tests**, though management differs:

| Question | Spring Cloud Contract | Pact JVM |
|---|---|---|
| Common contract source | Groovy/YAML DSL in repo/artifact | Consumer tests generate Pact JSON |
| Body fixtures | `bodyFromFile` / `bodyFromFileAsBytes` in supported DSL | Test code can read fixtures and pass into Pact DSL |
| Provider verification | Generated provider tests | Pact verifier reads Pact artifact |
| Stub/mock | SCC generates stub mappings; Stub Runner fetches artifact | Pact mock server runs from consumer-declared interactions |
| Matching rules | Body matchers in SCC DSL | Pact matching rules in interaction |
| Versioning | Contract source/stub artifact version | Consumer version/Pact content in Broker |
| CI publication | Maven artifact/stub repository per workflow | Pact Broker publishes Pacts and verification results |

Example reading a JSON file in a Java Pact consumer test:

~~~java
String sampleResponse = Files.readString(
    Path.of("src/test/resources/pact/fixtures/order-response.json"),
    StandardCharsets.UTF_8
);

// In the corresponding DSL, use sampleResponse as body
// if your Pact JVM version supports this body type.
~~~

Reading a file in Java is not equivalent to SCC's `bodyFromFile`, nor does it automatically create JSON type matchers. If Pact DSL receives a body as a plain string, dynamic fields may be matched more strictly than intended. When types/regexes are needed, prefer explicit matcher DSLs like `PactDslJsonBody` or version-supported APIs.

### 17.1. Do Not Treat SCC Stubs as Pact Artifacts

Stub Runner does not publish Pact JSON to Pact Broker. Nor does Pact Broker automatically read `bodyFromFile` files in Groovy DSL. If a project combines both, manage the two version/provenance streams explicitly; never mark `can-i-deploy` green for an SCC stub just because the consumer downloaded it.

## 18. Shared Sample Files: Benefits and Risks

A team may want to reuse `order-response.json` across multiple contracts. This reduces copy/paste yet increases coupling:

- Changing one field for interaction A can unintentionally alter expectations for B.
- The file turns into a "kitchen-sink sample" carrying every field, even fields consumer B never uses.
- Reviewers struggle to tell which contracts are affected by a fixture change.
- Build artifacts depending on a shared path can easily miss it when packaging contract dependencies.

**Recommendation:** prefer small, clearly owned fixtures colocated with their interaction. Share only when semantics are genuinely identical and impacts on all generated tests/stubs are visible.

If using file-generating helpers, helper code and seeds must belong to the same revision; CI must never run generators relying on unversioned external data.

### 18.1. Fixture Size Limits

Multi-megabyte sample bodies can slow conversion, test generation, stub packaging, and CI artifact uploads. If a contract needs only a few headers and part of a large file's content, consider testing size, media type, checksum, or key structure via dedicated tests. There is no need to store production-sized binaries in every contract.

## 19. Common Errors and Diagnostics

| Symptom | Possible cause | Check |
|---|---|---|
| Converter cannot find `request.json` | Wrong relative path or file not packaged | Contract directory, path, artifact contents |
| Passes locally, fails on Linux CI | File name casing mismatch | Case sensitivity |
| Generated test uses stale body | Not cleaned/regenerated | Build lifecycle, generated sources output |
| Stub returns different response from current file | Old stub artifact not republished | Stub version/checksum |
| Expected number, actual string | JSON fixture or provider serializer wrong type | Raw JSON tokens, DTO, `ObjectMapper` |
| Exact ID mismatch | Fixture locks dynamic value | Matchers or provider state |
| XML mismatch | Namespace/encoding/whitespace differs | XML parser, raw bytes, matchers |
| PDF returns corrupted data | Read binary as text or wrong content type | `bodyFromFileAsBytes`, media type, checksum |
| Test passes despite invalid body | Overly broad matcher or tests didn't run | Generated source, test count |
| JSONPath matcher has no effect | DSL syntax/version or matcher direction inverted | Generated tests/stub mappings |
| Null turned into missing | Jackson `NON_NULL` or wrong fixture | Raw response and nullability |
| CI does not pick up fixture | File omitted from commit/artifact | Git tracked files, packaging |
| Consumer Stub Runner cannot find mapping | Stub artifact lacks needed content | Maven classifier/version and JAR contents |
| Tests depend on real customers | Fixture contains PII or calls production | Synthetic data and sandbox |

### 19.1. Mismatch Triage Procedure

When provider verification fails:

1. Identify the **contract revision** and body file name.
2. Open the sample body to see expected tokens/paths; do not rely solely on screenshots.
3. Capture the raw response returned by the provider from sanitized reports/logs.
4. Compare status and headers first, then the body.
5. Check JSON number/string/null/array/object or binary bytes.
6. Check the matchers the generated test actually applies.
7. Check provider fixtures/state, mappers, and serializers.
8. Fix the **source contract/file** or provider implementation depending on which side is wrong.
9. Regenerate tests/stubs from clean sources, then run the right suite.
10. Record the new version and test results; never edit generated outputs manually.

A body-file error can originate from the source fixture, converter, generated test, provider implementation, or Stub Runner. Step-by-step triage prevents fixing the wrong layer.

## 20. CI/CD: Ensuring Sample Files Travel with Contracts

An SCC provider pipeline should include these steps:

~~~text
1. Check out immutable commit/build revision.
2. Resolve pinned JDK, Maven/Gradle, Spring Boot/SCC versions.
3. Fetch contract sources and sidecar fixtures from the same revision.
4. Convert contracts and resolve bodyFromFile references.
5. Generate provider tests / stub mappings.
6. Compile and run generated tests against provider implementation.
7. Archive test reports and failure logs.
8. Package stub artifact from the exact contract revision.
9. Publish immutable artifact after required gates pass.
10. Consumer uses exact stub version to test client.
~~~

**Builds must not depend on files existing on a developer's machine.** CI must fetch every resource from the repository or versioned contract artifact. An absolute path to a dev laptop is a reproducibility failure.

### 20.1. Conceptual POM Example

~~~xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>${spring-cloud-contract.version}</version>
    <extensions>true</extensions>
    <configuration>
        <contractsDirectory>
            ${project.basedir}/src/test/resources/contracts
        </contractsDirectory>
        <baseClassForTests>
            com.acme.orders.contract.BaseContractTest
        </baseClassForTests>
    </configuration>
</plugin>
~~~

This snippet illustrates the plugin and contract directory pointer; it is not a complete standalone buildable POM. Projects also need verifier dependencies, test framework/mode, Spring configuration, and version alignment. Pick goals/lifecycle phases per plugin version, avoiding duplicate executions that regenerate twice.

### 20.2. Evidence to Preserve When CI Fails

- Source commit and contract dependency revision.
- Contract name and referenced file names.
- SCC plugin version, JDK/build tool.
- Related generated test/stub mapping.
- Provider test report, mismatch path, and sanitized response.
- Test profile configuration and base class.
- Resolved fixture paths (free of secrets).
- Command to reproduce after checking out the exact revision.

Preserve logs without exposing personal data; fixture files must be synthetic.

## 21. Practice Exercises

### Exercise A — Extracting a Large JSON Body from Groovy DSL

Given an order-creation contract containing inline JSON with customer, items, and shipping address.

Tasks:

1. Move the request body to `request.json`.
2. Move the response body to `response.json`.
3. Keep method, URL, status, Content-Type, and Location in Groovy DSL.
4. Ensure the body preserves accurate number/boolean/array types.
5. Identify which fields need exact matches vs type/regex matchers.
6. Create synthetic provider state/fixtures without reading production data.
7. Generate tests and stubs, comparing outcomes against the contract before extraction.

**Expectation:** extracting files does not alter semantics required by consumers. If differences occur, explain clearly which stem from example data and which from matchers.

### Exercise B — Returning a PDF from a Body File

An endpoint `GET /v1/invoices/INV-42/document` must return a PDF.

Determine:

- Appropriate `Content-Type` header.
- Why `bodyFromFileAsBytes` fits better than a text body.
- Which parts of the PDF the consumer truly needs to verify.
- How to keep the PDF synthetic, reasonably sized, and free of real information.
- When to add file signature/parser tests instead of exact binary byte comparison.

### Exercise C — Diagnosing Passing Contract with Failing Consumer

Stub Runner returns `{"totalCents":"250000"}` while the consumer DTO requires `Long totalCents`.

Find the answers:

- Is the JSON file valid? Yes.
- Does the JSON type match the expected schema? No, the field is a string.
- Could an `ObjectMapper` coerce it automatically? Possibly, depending on configuration; do not rely on it.
- Where to fix? Check fixture, contract, and provider serializer; keep the numeric wire contract if the consumer expects a number.
- Which tests must re-run? Generated provider tests and consumer Stub Runner/client tests.

## 22. Review Checklist Before Merging Contracts with Body Files

- [ ] Body format fits: JSON/XML/text or binary.
- [ ] `bodyFromFile` used for text or `bodyFromFileAsBytes` for byte payloads per supported version.
- [ ] All sidecar files committed/versioned alongside contract sources.
- [ ] Valid relative paths, not tied to developer machines.
- [ ] File names and casing match on Linux CI.
- [ ] Content-Type/charset declared accurately in the DSL.
- [ ] Status and important headers remain inside the contract.
- [ ] JSON numbers/strings/booleans/null/arrays/objects match the wire schema.
- [ ] Nullable not confused with optional/missing.
- [ ] Examples use synthetic data, free of PII/tokens/production payloads.
- [ ] Dynamic IDs/timestamps have appropriate matchers, not overly strict exact matches.
- [ ] Required business enums/error codes checked tightly enough.
- [ ] Do not assume `bodyFromFile` interpolates placeholders automatically.
- [ ] JSONPath/XPath/body matchers verified against the active plugin version.
- [ ] Generated provider tests compiled and executed; test count reasonable.
- [ ] Stub mappings/responses generated from the exact contract revision.
- [ ] Stub artifact published with an immutable version.
- [ ] Consumer tests invoke the production client against Stub Runner rather than just reading files.
- [ ] On failure, archive file/revision, generated tests, logs, and mismatches.
- [ ] Never edit generated code to hide issues in source contracts.

## 23. Official Documentation to Cross-Check by Version

- [Spring Cloud Contract — HTTP contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)
- [Pact — Matching rules](https://docs.pact.io/getting_started/matching)
- [Pact JVM — Consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)

When applying, verify the **exact SCC release** pinned in Maven/Gradle: DSL property names, combining body files with matchers, binary handling, and resource resolution can change. An example working in a newer release may not work verbatim in an older one.

---

**Conclusion:** Sample files keep **HTTP contract DSLs concise and readable** when requests or responses have complex JSON/XML or binary content. In Spring Cloud Contract, `bodyFromFile` and `bodyFromFileAsBytes` separate sample bodies from status, headers, and interaction definitions; generated provider tests and stub mappings must be built from **the same contract revision and fixture files**. Files provide sample data only — they do not create matchers, substitute variables, or replace testing the real consumer client. By managing paths, encoding, Content-Type, dynamic values, synthetic data, and CI/CD provenance, Java/Spring teams can use body fixtures to protect integrations without turning contracts into unmaintainable snapshots.
