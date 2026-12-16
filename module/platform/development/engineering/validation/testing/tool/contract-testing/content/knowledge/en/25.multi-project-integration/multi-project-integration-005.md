# Checking Pact Specification Compatibility Across Languages

## 1. Why does multi-language integration require checking Pact Specification compatibility?

In a multi-project system, consumers and providers do not have to be written in the same language or use the same library. For example:

- `catalog-service` written in Java/Spring Boot calls `pricing-service` written in Go.
- `mobile-backend` written in Kotlin calls an API provided by `identity-service` written in .NET.
- A Node.js worker sends commands to a Java provider via HTTP or a message broker.

Teams can use Pact to describe interactions between consumer and provider. The consumer SDK produces a Pact artifact; the provider verifier reads that artifact and tests the real implementation. Both sides, however, must understand the same contract format and the same semantics for matching rules.

**The Pact Specification is a language-independent exchange format.** Java, JavaScript, .NET, Go, Ruby, or other SDKs can generate and verify Pacts provided the corresponding implementations support both the specification version and the features used by the contract.

This does not mean every SDK supports every version and every feature equally. A consumer SDK may emit Pact Specification v4 while an older provider verifier reads only v2/v3. Both sides may share the name "Pact" yet remain incompatible at the artifact or matching-semantics level.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, learners use Pact JVM, Pact Broker, and Spring Cloud Contract to automate contract testing in Java/Spring. When integrating multiple projects, you need to understand how consumer SDKs emit specifications, how provider SDKs in other languages read them, and how CI proves the tool pair is compatible.

## 2. Separating three compatibility layers

When evaluating a cross-language consumer/provider pair, do not ask only "Does the SDK support Pact?". Three layers must be checked:

| Layer | Question | Example failure |
|---|---|---|
| Artifact/specification compatibility | Can the provider verifier parse the Pact JSON version emitted by the consumer? | Consumer emits spec v4, verifier supports only spec v2/v3 |
| Feature compatibility | Do both SDKs understand the same matching rules, generators, provider states, and interaction types? | Consumer uses a matcher or message interaction unsupported by the verifier |
| Runtime/semantic compatibility | Are requests and responses serialized and interpreted identically across both languages? | One side distinguishes missing fields from `null`; the other converts large integers to floating point |

The three layers are related yet do not substitute for one another. A verifier parsing JSON does not guarantee it understands every matcher. A verifier understanding a matcher does not guarantee the provider runtime returns the right content type, encoding, or data.

A trustworthy cross-language pipeline verifies all three layers using a representative contract and a real provider run.

## 3. What is the Pact Specification?

The Pact Specification defines the structure and meaning of a Pact artifact: consumer, provider, interactions, request/response or message contents, provider states, matching rules, generators, and metadata.

A Pact is typically stored as JSON. The metadata section indicates which specification version was used to produce the artifact. Excerpt example:

~~~json
{
  "consumer": {
    "name": "catalog-service"
  },
  "provider": {
    "name": "pricing-service"
  },
  "interactions": [
    {
      "description": "read price for SKU-42",
      "request": {
        "method": "GET",
        "path": "/v1/prices/SKU-42"
      },
      "response": {
        "status": 200
      }
    }
  ],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    }
  }
}
~~~

This is an abbreviated example for recognizing structure, not a complete Pact artifact for every SDK. Real files can also include headers, bodies, provider states, matching rules, generators, and metadata from the generating implementation.

Language name does not equal specification version. A Pact generated from Java is not spec v3 by default; a Pact generated from JavaScript is not spec v4 by default. The version depends on the capabilities and configuration of the specific SDK/DSL.

## 4. Distinguishing Pact Specification version from SDK version

Two distinct versions must be tracked separately:

- **SDK/library version:** the version of Pact JVM, Pact JS, Pact .NET, Pact Go, or verifier installed in the project.
- **Pact Specification version:** the format version used by the generated artifact.

An inventory table might record:

| Project | Language | SDK version | Specification produced/read |
|---|---|---|---|
| `catalog-service` | Java | Pact JVM version pinned in build | v3 or v4 depending on configuration and API |
| `pricing-service` | Go | Pact Go/verifier version pinned | Spec versions supported by that verifier |
| `mobile-backend` | .NET | PactNet version pinned | According to the capabilities of the version in use |

The v3/v4 entries in the example are choices to verify for a specific library version, not a guarantee that every SDK release supports both.

You cannot conclude "Pact JVM is newer than PactNet, so it can definitely read every file" from package version numbers alone. Each implementation has its own release history and feature coverage.

### Build a compatibility matrix before upgrading

Create a table per boundary:

| Consumer SDK | Spec artifact generated | Provider verifier | What to confirm |
|---|---|---|---|
| Pact JVM/JUnit 5 | Actual spec version in Pact JSON | Go verifier | Parsing, matching rules, and provider states |
| Pact JS | Actual spec version in Pact JSON | .NET verifier | Parsing, HTTP matching, and result publishing |
| PactNet | Actual spec version in Pact JSON | Pact JVM provider test | Parsing, body matching, and metadata |

Never mark an entry "compatible" based on SDK names alone. Check the versioned documentation of each library, then run a representative Pact through the exact verifier in use.

## 5. Key changes across specification generations

The Pact Specification has evolved across multiple generations. Use the following high-level view:

| Generation | Key conceptual capabilities | Cross-language considerations |
|---|---|---|
| v2 | Consumer/provider structure and basic HTTP request/response | Some older matching/metadata representations differ from newer specs |
| v3 | Richer matching rules and generators; parameterized provider states; message contract support | SDK/verifier must understand the extensions used by the artifact |
| v4 | Expanded interaction and plugin model supporting additional transports/interaction patterns | Must verify that the verifier and corresponding plugins support the interaction type |

This table is a guide, not a substitute for the specification schema. Certain capabilities have differing implementation histories and support across SDKs. When choosing a version, consult the relevant Pact Specification and implementation release notes.

### Do not compare version numbers alone

An artifact carrying v4 metadata does not mean every interaction inside uses v4-only features. Conversely, a v3 artifact can include matching rules that an older verifier or specific SDK handles incorrectly.

Determine:

1. The specification version recorded in the artifact.
2. The features actually used across interactions.
3. The verifier version and its feature support.
4. Required plugins/transports if any.
5. End-to-end test results.

## 6. Identically parsed JSON may still differ semantically

JSON is the common interchange format across SDKs, yet each language has a different runtime type system. A Pact can parse cleanly while the provider still returns responses diverging from expectations.

| Data | Potential discrepancy | How to check |
|---|---|---|
| Integer and decimal | One runtime uses fixed-width integers; another parses into floating point | Check JSON numbers, matchers, and value bounds |
| Missing and `null` | Absent field differs from field with `null` value | Create separate interactions for both cases |
| Boolean/string | Serializer may coerce types unexpectedly | Check actual JSON types |
| Array | Element ordering or per-element matching rules differ from expectation | Specify ordering and matchers |
| Object | Key order may vary | Compare by JSON semantics, independent of key order |
| Date/time | Format, timezone, and precision differ | Use agreed formats and appropriate matching rules |
| Unicode | Normalization or encoding may differ | Check UTF-8 and actual character values |
| Binary/content | Base64, MIME type, and charset may differ | Check content type, encoding, and bytes |

Do not paper over differences by making matchers overly permissive. Matchers should express what the consumer truly accepts while still catching integration-breaking changes.

## 7. Integers, decimals, and cross-language precision

JSON has only one number token, yet runtimes map it differently:

- Java has `int`, `long`, `BigInteger`, `float`, `double`, and `BigDecimal`.
- JavaScript generally represents ordinary numbers as IEEE-754 `Number`.
- Go has fixed-width integer types and `float64`; JSON decoding depends on the decoder API used.
- .NET has `int`, `long`, `decimal`, and `double`.

Example response:

~~~json
{
  "quantity": 9007199254740993,
  "ratio": 0.125
}
~~~

An integer exceeding JavaScript `Number`'s safe precision range can be rounded if a consumer parses it directly into a standard number. The provider may emit exact JSON bytes while the consumer loses precision upon deserialization.

To check compatibility:

1. Define the value domain promised by the API.
2. Use data types with sufficient range and precision in each language.
3. Where large values or monetary amounts require exact precision, consider decimal/string representations per an agreed API contract.
4. Write consumer tests deserializing boundary values.
5. Verify Pact matchers do not inadvertently accept the wrong type.

Never assume every JSON number maps safely to every numeric type.

## 8. Missing, `null`, and optional fields

The following three responses differ:

~~~json
{
  "sku": "SKU-42"
}
~~~

~~~json
{
  "sku": "SKU-42",
  "description": null
}
~~~

~~~json
{
  "sku": "SKU-42",
  "description": ""
}
~~~

A Java consumer may map nullable fields to reference types; a Go consumer may use pointers or custom unmarshalling; a .NET consumer may use nullable reference/value types. Choosing types does not make these three responses equivalent.

In Pact, clarify what the consumer truly requires:

- The field is required to be present.
- The field may be absent.
- The field may be present with `null`.
- The field must be a string but may be empty.

Author representative interactions for meaningful branches. Do not write a broad matcher accepting missing, `null`, and empty interchangeably if business logic treats them differently.

## 9. Matching rules need consistent semantics

Pact supports matching rules to express the flexibility of consumer expectations. Depending on spec version and SDK, artifact representation and DSL configuration vary.

Common expectation types:

- **Exact value:** the consumer requires a fixed value, such as status `200` or currency code `VND`.
- **Type matcher:** the consumer accepts any value of the same type, such as `quantity` being an integer.
- **Regex matcher:** the consumer accepts strings matching a defined pattern.
- **Array matcher:** the consumer requires list structure/elements following defined rules.
- **Date/time matcher:** the consumer requires a specific temporal format or type.

Sample response example:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "currency": "VND",
  "description": "Compact keyboard"
}
~~~

The consumer may require:

| Field | Expectation | Reason |
|---|---|---|
| `sku` | Exact or appropriate pattern | Product code must follow API-defined format |
| `quantity` | Integer/type | Consumer performs quantity arithmetic |
| `currency` | Exact `VND` in this interaction or matching enum | Business behavior depends on currency |
| `description` | String/type or optional per contract | Content may vary while type stays stable |

If consumer and provider SDKs interpret a matcher differently, outcomes can diverge. Verify a representative Pact artifact using the provider language's verifier rather than relying solely on matcher unit tests in the consumer SDK.

## 10. Regex and escaping across SDKs

Regexes are stored as strings inside Pact JSON. That string can pass through multiple layers:

1. Source code literal of the consumer language.
2. SDK regex engine.
3. JSON serialization.
4. Provider verifier's JSON parser.
5. Regex engine executing the match.

Languages have different string literal syntax and regex engines. The same intent—such as "SKU starts with letters followed by digits"—must be expressed using a pattern supported by Pact matchers without assuming every engine supports identical extensions.

Simple pattern example:

~~~regex
^[A-Z]{3}-[0-9]{2,8}$
~~~

When using patterns:

- Avoid regex-engine-specific extensions when a cross-language verifier is needed.
- Check backslash escaping in source code and JSON.
- Test with both valid and invalid examples.
- Do not make regexes overly broad just to avoid mismatches.
- Confirm the SDK and provider verifier support that matcher type and pattern.

## 11. Headers, URIs, and HTTP semantics

HTTP rules are language-independent, yet client libraries and frameworks represent them differently.

### Headers

HTTP header names are case-insensitive under HTTP semantics. Still, verify:

- Is the header actually sent?
- Do values differ in whitespace or formatting?
- How are multiple values for the same header represented?
- Does `Content-Type` have the expected media type and charset?
- Do headers added by proxies or frameworks affect matchers?

Do not enforce exact matching on every header if the consumer cares only about presence or part of a value.

### URIs and query parameters

Common pitfalls:

- Percent-encoding of special characters.
- Spaces encoded as `%20` or according to client library behavior.
- Query parameter ordering.
- Repeated query parameters.
- Unicode in paths or queries.
- Trailing slashes and path normalization.

Pact matchers should reflect API semantics. If query parameter order is insignificant, do not write tests tied to raw URL string ordering.

### HTTP methods and statuses

Methods and status codes are usually critical expectations. A consumer might accept a defined set of statuses, yet should never use a permissive matcher that treats `401`, `404`, or `500` as a success response.

## 12. Body content type and serialization

SDKs can serialize JSON differently regarding whitespace, key ordering, escaping, and numeric formatting. JSON object semantics are independent of key order and whitespace, whereas raw text bodies and binary content may require stricter comparison.

Check:

- `Content-Type` and charset.
- UTF-8 encoding.
- JSON object/array structure.
- Decimal and integer values.
- Null/missing fields.
- Date/time formats.
- Binary payloads or base64 where applicable.

JSON examples:

~~~json
{"sku":"SKU-42","quantity":5}
~~~

and:

~~~json
{
  "quantity": 5,
  "sku": "SKU-42"
}
~~~

have identical members structurally. A contract test should rely on structure and matching rules rather than demanding identical whitespace or key ordering, unless the API truly exchanges raw text the consumer depends on.

## 13. Provider states across languages

A provider state in Pact describes the data preconditions a provider must prepare before an interaction. Consumer SDKs can produce state descriptions and parameters; the provider verifier in another language must map them to corresponding setup logic.

Example consumer Pact state declaration:

~~~json
{
  "description": "SKU exists with requested stock",
  "params": {
    "sku": "SKU-42",
    "quantity": 5
  }
}
~~~

A Java provider might use:

~~~java
@State("SKU exists with requested stock")
void skuExists(Map<String, Object> params) {
    fixture.reset();
    fixture.createSku(
        (String) params.get("sku"),
        ((Number) params.get("quantity")).intValue()
    );
}
~~~

A Go or .NET provider uses its SDK's corresponding handler mechanism, yet must honor the exact same state name and parameter contract.

Cross-language conventions:

1. Keep state names stable and descriptive of business state rather than class/method names.
2. Agree on parameter names and JSON types.
3. Handlers validate required parameters and fail clearly when missing or mistyped.
4. Data is reset/seeded independently per interaction.
5. State setup does not depend on execution order or production data.

Do not treat provider state parameters as HTTP request parameters. They are instructions for test setup, not payloads sent by the consumer to the provider.

## 14. HTTP Pacts and message Pacts do not share the same runtime

The Pact Specification can represent different interaction kinds depending on generation and feature support. HTTP request/response and asynchronous messages have distinct verification models:

| Contract kind | What does the consumer need? | Provider verification |
|---|---|---|
| HTTP request/response | Calls an endpoint and reads response | Sends HTTP request to provider |
| Asynchronous message | Receives a published payload | Invokes message producer/handler as supported by verifier |
| Synchronous message or plugin-based interaction | Communicates over supported transport/interaction | Requires matching verifier/plugin |

Do not assume a standard HTTP verifier can handle every message interaction simply because it parses Pact JSON. Confirm interaction type, plugins, transport, and SDK support on both sides.

If a multi-language project uses HTTP at one boundary and Kafka messages at another, maintain a separate compatibility matrix for each boundary. Never collapse everything into a single "Pact v4 compatible" claim.

## 15. Java/Spring consumer and Go provider: example

Suppose `catalog-service` written in Java/Spring reads prices from `pricing-service` written in Go.

Consumer client:

~~~java
public PriceView getPrice(String sku) {
    return restClient.get()
        .uri("/v1/prices/{sku}", sku)
        .retrieve()
        .body(PriceView.class);
}
~~~

The consumer Pact test runs this client against the Pact Mock Server and verifies deserialization:

~~~java
assertThat(price.sku()).isEqualTo("SKU-42");
assertThat(price.amount()).isEqualByComparingTo("12.50");
assertThat(price.currency()).isEqualTo("VND");
~~~

The Pact artifact is published to the Broker with a consumer version tied to `catalog-service`'s commit/build. The Go provider pipeline fetches the Pact via selectors, prepares state `SKU-42`, and calls `pricing-service`'s real HTTP server.

The provider might return:

~~~json
{
  "sku": "SKU-42",
  "amount": 12.5,
  "currency": "VND"
}
~~~

As a JSON number, `12.50` and `12.5` have the same numeric value. If the consumer domain requires fixed scale/precision, agree on how decimals are deserialized and represented; do not assume JSON preserves lexical numeric scale.

The Go provider verifier must read the Pact spec version and matching rules emitted by Pact JVM. After verification, the provider publishes results tagged with the provider commit/version and branch. The consumer does not need to know the provider is written in Go; the provider does not need a JVM just to read the Pact.

## 16. Java/Spring consumer and .NET provider

Another boundary could be a Java/Spring `mobile-backend` calling a .NET `identity-service`. Consumer Pact describes:

~~~http
GET /v1/users/42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "42",
  "active": true
}
~~~

The .NET provider pipeline must:

1. Install a Pact verifier version supporting the specification artifact produced by the consumer.
2. Read Pacts from the Broker using the provider job's credentials.
3. Select the consumer versions that must be protected.
4. Start the .NET application and test dependencies.
5. Set up provider state for user 42.
6. Send HTTP requests to the running application.
7. Compare responses against Pact matching rules.
8. Publish verification results tagged with the exact provider version.

Exact package names and settings depend on the PactNet/verifier version. Never copy Pact JVM annotations and assume .NET works identically.

## 17. What role does Pact Broker play in multi-language integration?

Pact Broker stores and links Pact artifacts, consumer/provider versions, verification results, and deployment/release metadata according to its version capabilities. It helps teams using different languages share artifacts and inspect compatibility outcomes.

The Broker does not automatically do any of the following:

- It does not downgrade an unsupported Pact spec version into an older version.
- It does not rewrite matching rules to fit another runtime.
- It does not prove a provider implementation works without verification.
- It does not guarantee an older verifier understands a new feature merely because Pact upload succeeded.
- It does not replace consumer client tests.

When the Broker accepts a Pact file, that proves only that the artifact was stored/accepted via the API. Whether the provider verifier can read and execute the file must still be verified independently.

### Notes on publishing results

Provider results must accurately attach:

- Provider pacticipant name.
- Immutable provider version.
- Provider branch metadata if used.
- Consumer Pact version that was verified.
- Verification outcome.

Never use a branch name as a version. Never publish results from provider build `P41` under `P42`. Even when provider SDKs use different languages, metadata must follow the same convention so the Broker and release gates interpret them consistently.

## 18. Using the CLI verifier vs. a language-native verifier

You can pick a verifier matching the provider's runtime/project or a compatible CLI verifier. The choice depends on feature support and integration style.

| Option | Advantage | What must be verified |
|---|---|---|
| Verifier SDK in provider's language | Easy integration with provider states, test fixtures, and app framework | Spec version, feature support, Broker integration |
| CLI verifier | Decouples contract verification from the provider's test framework | CLI version, transport, provider state callbacks, and publish metadata |
| Integrated provider test framework | Reuses existing fixtures and lifecycle | Tests genuinely hit real implementation and publish results |

No single option fits every project. With Spring Boot, Pact JVM commonly integrates directly into JUnit 5. With Go or .NET, use the native verifier if it fully supports required contract features. A CLI is useful when there is a clean HTTP runtime and suitable state setup.

## 19. Practical compatibility test matrix

A multi-language organization should maintain a matrix by boundary rather than only by team:

| Consumer | Provider | Spec version | Features used | Verifier | Status |
|---|---|---|---|---|---|
| Java/Pact JVM | Go/Pact verifier | Version published in Pact | HTTP, type matcher, provider states | Pinned Go verifier version | Run compatibility test |
| Java/Pact JVM | .NET verifier | Version published in Pact | HTTP, regex, null/missing | Pinned .NET verifier version | Run compatibility test |
| Node/Pact JS | Java/Pact JVM | Version published in Pact | HTTP, generators | Pinned Pact JVM version | Run compatibility test |
| .NET consumer | Java/Spring provider | Version published in Pact | Message or plugin if used | Matching verifier/plugin | Feature check required |

Statuses must be backed by evidence:

- **PASS:** the representative test artifact was parsed and verified successfully by the specific verifier.
- **FAIL:** the verifier could not parse the spec/feature or responses mismatched.
- **UNSUPPORTED:** the SDK/verifier does not yet support a required feature.
- **NOT TESTED:** no compatibility test has run; must never be treated as PASS.

Record the test date, package versions, and fixture commit so future upgrades can reproduce the run.

## 20. Designing a cross-language compatibility fixture

Do not pick only the simplest Pact with a single status code. The fixture should represent the features your organization actually uses:

1. HTTP method/path/query/header.
2. JSON object with string, boolean, integer, and decimal.
3. Optional field and `null`.
4. Array matcher.
5. Simple regex matcher.
6. Parameterized provider state.
7. Error response status if consumed.
8. Message interaction or plugin if used on the boundary.

A compact fixture might include:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "available": true,
  "description": null,
  "tags": ["featured", "clearance"]
}
~~~

Not every feature must appear in every Pact. The fixture's purpose is to confirm an SDK pair handles the structures and matchers your organization actually permits.

### Running the same artifact through multiple verifiers

When you have multiple provider implementations or verifier languages, publish one fixed Pact fixture and run that exact artifact file through each verifier version. Do not give each verifier a different Pact generated separately by consumer tests; otherwise results no longer compare identical inputs.

Store the hash or immutable artifact reference of the tested Pact alongside test reports.

## 21. Safely upgrading specification versions

When a new consumer SDK emits a higher spec generation, never upgrade across the board without checking provider verifiers first.

Process:

1. Inventory all consumer/provider language pairs.
2. Record currently used spec versions and feature sets.
3. Identify provider verifier versions that support the target generation.
4. Upgrade the verifier in an experimental branch/pipeline.
5. Run the compatibility fixture and consumer/provider integration tests.
6. Publish the new Pact in a test environment or a dedicated consumer version.
7. Confirm provider results publish under the right version.
8. Roll out consumer SDK/spec generation upgrades gradually per plan.
9. Drop support for the older generation only once all required provider verifiers have upgraded.

Never hand-edit `metadata.pactSpecification.version` in JSON to force a verifier to accept a file. Changing metadata does not transform the artifact's structure or semantics.

### When a verifier does not yet support a new spec

There are three practical options:

- Upgrade the verifier SDK/CLI to a version with support.
- Temporarily configure the consumer SDK to emit a lower spec generation if interactions/features can be expressed fully in that generation.
- Defer using the new feature until both sides are ready.

Never downgrade if the contract uses matchers, interaction types, or plugins that do not exist in the older generation. Verify actual behavior rather than merely swapping version numbers.

## 22. Managing multiple consumer languages in a single provider

A single provider may be called by Java, JavaScript, Go, and .NET consumers. The provider pipeline should:

- Select Pacts for all consumer versions within policy scope.
- Not assume every Pact was generated by the same SDK.
- Ensure the verifier reads every spec version and feature in use.
- Standardize provider state names and parameters across consumer teams.
- Use isolated fixtures per interaction.
- Publish results under the single running provider version.
- Distinguish compatibility errors from Broker, network, or configuration errors.

If a Pact is unsupported because the verifier is too old, that is a toolchain compatibility issue. If the verifier reads the Pact yet the response mismatches, that is a provider contract failure. Classify accurately so teams do not edit business code when the root cause is an SDK mismatch.

## 23. Common pitfalls in cross-language integration

| Symptom | Possible cause | Resolution |
|---|---|---|
| Verifier reports unsupported specification version | Consumer emits a newer spec generation than verifier supports | Upgrade verifier or use a lower common generation if sufficient |
| JSON parses cleanly yet matching fails | Matcher/feature semantics differ or are unsupported | Build a minimal reproducer fixture and check the feature matrix |
| Integer corrupted after deserialization | Runtime numeric mapping/precision mismatch | Check target types and value bounds |
| Optional field behaves differently | Inconsistent missing/`null`/default semantics | Split interactions and clarify schema behavior |
| Regex fails in only one verifier | Different regex engine or escaping | Use portable patterns and inspect the JSON artifact |
| Provider state handler does not run | State name or parameter contract mismatch | Standardize state names and parameters |
| HTTP header mismatch | `Content-Type`, charset, or multi-value handling | Compare actual request/response with matchers |
| Path mismatch | URL encoding or trailing-slash normalization | Normalize URIs and inspect raw requests |
| Message Pact fails to verify | Verifier lacks interaction/transport/plugin support | Use a matching verifier/plugin or adjust boundary strategy |
| Broker has Pact yet provider misses it | Wrong selectors, auth, or provider name | Verify retrieval independently of matching |
| Provider result attached to wrong version | CI pulls version from a branch or different artifact | Use commit/build ID of the real artifact |
| One language passes while another fails | Different SDK/verifier support or serialization | Run the same Pact fixture and compare reports |

## 24. Example cross-language compatibility test pipeline

~~~mermaid
flowchart TD
    A["Consumer Java Pact JVM"] --> B["Publish Pact artifact + spec metadata"]
    B --> C["Pact Broker"]
    C --> D["Provider Go verifier"]
    C --> E["Provider .NET verifier"]
    C --> F["Provider Java verifier"]
    D --> G["Compatibility fixture/report"]
    E --> G
    F --> G
    G --> H{"All verifiers supported?"}
    H -->|No| I["Upgrade SDK/verifier or adjust feature/version"]
    H -->|Yes| J["Run provider verification on real implementation"]
    J --> K["Publish result under provider version"]
    K --> L["Environment release gate"]
~~~

This illustrates a toolchain validation model. In practice, each provider project runs its own verifier against its own implementation; a single Pact does not always need to run across every language if there is only one provider.

### Separate tool compatibility tests from application CI

A compatibility fixture can run periodically or when upgrading SDKs, verifiers, or Pact specification generations. Application provider CI continues running real consumer Pacts. Separating the two goals helps:

- Catch SDK/toolchain regressions prior to broad rollouts.
- Keep provider CI focused on application compatibility.
- Reproduce parser/matcher bugs independently of business logic.

Do not substitute fixture tests for real consumer Pacts. A fixture proves the toolchain reads and verifies a feature set, not that all consumer integrations are compatible.

## 25. Criteria for choosing a specification version

Choose a version based on the common capabilities required, not the desire to use the newest version:

1. List the interaction types and matching features genuinely needed.
2. Identify consumer SDK versions generating artifacts.
3. Identify verifier versions across all providers.
4. Pick a generation supported by every participating side.
5. If a feature requires a higher generation, plan verifier upgrades ahead of or alongside consumer upgrades.
6. Run the compatibility fixture and provider tests on published artifacts.

If a boundary requires a plugin or message interaction, verify support specifically for that plugin/transport. Specification support for a feature does not mean every SDK implements it yet.

## 26. Hands-on exercise: Java consumer calling Go provider

**Context:** `catalog-service` uses Java/Spring and Pact JVM. `pricing-service` uses Go. The consumer requires:

~~~http
GET /v1/prices/SKU-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "amount": 12.50,
  "currency": "VND"
}
~~~

The Go provider verifier reads the Pact from the Broker. The consumer team wants a type matcher on `amount`, exact match on `currency`, and a provider state taking parameters `sku` and `amount`.

### Requirements

1. Identify which metadata field in Pact JSON indicates the specification version.
2. Explain why SDK version and specification version must be recorded separately.
3. Build a compatibility matrix for the Pact JVM consumer and Go provider verifier.
4. List the features to confirm: HTTP interaction, type matcher, exact matcher, and provider state parameters.
5. Explain how the Go provider state handler receives `sku`/`amount` and seeds an isolated fixture.
6. Analyze the difference between `12.50` and `12.5` across JSON and runtime numeric types.
7. If the Go verifier reports an unsupported spec version, propose resolution paths without editing metadata manually.
8. Design a cross-language fixture covering missing/`null`, arrays, and regex.
9. Describe how to publish verification results tied to the provider version/branch.
10. Explain why a Broker accepting a Pact does not prove the provider verifier is compatible.

### Sample result table

| Check | Consumer SDK | Provider verifier | Result to record |
|---|---|---|---|
| Parse spec artifact | Pact JVM | Go verifier | PASS/FAIL |
| HTTP interaction | Pact JVM | Go verifier | PASS/FAIL |
| Matching rules | Pact JVM | Go verifier | PASS/FAIL |
| Provider state parameters | Pact JVM | Go state handler | PASS/FAIL |
| Numeric semantics | Java deserialization | Go response serialization | PASS/FAIL |
| Publish verification | Consumer Pact + Broker | Provider result + Broker | PASS/FAIL |

Never mark `PASS` without actually running that specific SDK/verifier version pair.

## 27. Checklist before multi-language integration

- [ ] Consumer/provider pairs and owners are identified in each repository.
- [ ] SDK versions and Pact Specification versions are recorded separately.
- [ ] Feature sets actually used in Pact artifacts are identified.
- [ ] Provider verifiers support that spec version and feature set.
- [ ] The same Pact fixture has been run through the verifiers requiring support.
- [ ] Missing, `null`, numeric, array, regex, and date/time semantics are verified.
- [ ] HTTP headers, URI encoding, and content types are verified.
- [ ] Provider state names and parameters follow cross-language conventions.
- [ ] Each interaction uses isolated, order-independent fixtures.
- [ ] Message/plugin interactions have matching verifier and transport support.
- [ ] Broker auth, selectors, and provider names are configured properly.
- [ ] Provider versions/branches attach accurately to the artifact under test.
- [ ] Verification results are published and traceable.
- [ ] Spec/SDK upgrades have a migration plan and compatibility fixture.
- [ ] Version metadata is never edited manually to spoof an artifact downgrade.

## 28. Summary

**Checking Pact Specification compatibility across languages** means confirming that consumer SDKs and provider verifiers understand the same artifacts, the same matching features, and the same exchanged data semantics. Pact JSON enables Java/Spring, Go, .NET, JavaScript, and other teams to share contracts, yet compatibility depends on the exact specification generation, implementation versions, and feature set.

When integrating across languages, track SDK versions and Pact Specification versions separately; check matching rules, provider states, numeric precision, missing/`null`, regexes, headers, URI encoding, and interaction types. Use a pinned representative Pact fixture run through real verifiers to catch toolchain differences before wide rollouts.

The Pact Broker stores artifacts and verification results, but does not convert specifications or guarantee every verifier understands every feature. Provider pipelines must still run against real implementations, publish results tagged with accurate provider versions/branches, and feed that evidence into release gates. Maintaining a compatibility matrix alongside CI lets projects release independently while understanding the exact compatibility boundaries across languages.
