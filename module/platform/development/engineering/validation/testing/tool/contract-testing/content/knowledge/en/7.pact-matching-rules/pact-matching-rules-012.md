# Feature Limits by Pact Specification and Library Version

In contract testing with **Pact**, being able to write a matcher in Java code is not enough to confirm the entire test chain understands and executes that matcher properly. A consumer can use Pact JVM to generate a valid pact file under one **Pact Specification** version, yet an older provider verifier, a missing plugin, or a format conversion step may not fully support the rules in that file.

This is an especially important problem in **Java/Spring** systems with multiple teams developing and deploying independently. One side upgrades its Pact JVM version to use a new matcher; the other still runs an older verification library. Consumer tests can pass and the pact can publish to Pact Broker successfully, yet verification may fail to read the contract, misinterpret rules, or check only part of the integration requirements.

This lesson explains how to determine **actual feature boundaries** across Pact Specification, library versions, DSL, matching engines, plugins, and CI/CD infrastructure; how to choose compatible matchers; and how to record evidence before upgrading. The examples below illustrate design thinking, not a feature guarantee matrix for every Pact JVM version.

## 1. There are several different kinds of "Pact versions"

A single project can involve all of the following concepts simultaneously:

| Concept | Meaning | Example Risk |
|---|---|---|
| **Pact Specification version** | Convention for pact format and semantics of interactions, matching rules, generators, or extensions | New pact expresses interaction types an older verifier does not understand |
| **Pact JVM library version** | Consumer/provider library version used by the Java project | Consumer DSL has a new method; provider verifier lacks corresponding capability |
| **Pact file/artifact** | Contract file generated from consumer tests, storing interactions and metadata | An old pact is reused after the consumer changed how it calls the API |
| **Consumer application version** | Version of consumer code producing the pact and scheduled for deployment | Pact has right content yet is tagged with wrong build or commit |
| **Provider application version** | Version of provider code under verification | Verification result of build A is mistakenly tagged to build B |
| **Pact Broker version/capability** | Capability to store pacts, manage versions, selectors, verifications, and deployment data | CI uses a feature the Broker does not yet support |
| **Plugin version** | Extension version supporting content or transports not built into core | Consumer uses plugin to create contract; provider lacks matching plugin |
| **Java/Spring runtime and build plugin** | Test execution environment, Spring Boot, JUnit, Gradle/Maven, and related libraries | Incompatible dependency set even when Pact Specification aligns |

Do not conflate these versions. For instance, **Pact JVM 4.x** (if a project uses that library version line) does not by default mean all generated pacts follow **Pact Specification V4**; library version numbers and specification version numbers belong to two independent systems. The consumer application version is also not the Pact Specification version.

A statement like "we upgraded Pact to V4" is too ambiguous. State clearly whether you upgraded the **artifact specification**, **Java library**, **plugin**, or **Broker**.

## 2. View features across the whole chain, not a single DSL API

```mermaid
flowchart LR
  C["Consumer code + Pact JVM DSL"] --> P["Pact artifact<br/>specification + matching rules"]
  P --> B["Pact Broker / artifact store"]
  B --> V["Provider verifier<br/>parser + matching engine"]
  V --> R["Real Java/Spring provider"]
  V --> K["Versioned verification result"]
  K --> B
```

A feature must be checked across **at least these related layers**:

1. **Consumer DSL or API:** is there a way to declare the matcher/generator/interaction?
2. **Pact generator:** does it write that rule properly into the artifact per target specification?
3. **Pact Specification format:** how are structure and semantics represented in the file?
4. **Provider verifier parser:** can it parse the new specification version and structures?
5. **Matching engine:** does it actually apply the matcher's exact semantics when comparing provider responses?
6. **Plugin/transport if any:** are required extension components present on both sides?
7. **Pipeline:** are pacts and verification results published with exact application versions?

**Actual usable capability is the intersection of required capabilities along the path.** A feature documented in the DSL does not guarantee another project's verifier understands it. Conversely, a mechanism defined in the specification does not mean every library and language already exposes convenient APIs for it.

For example: the consumer produces a pact containing a matching rule for a list. Pact Broker can typically store the pact as an artifact, yet **the Broker storing the file is not proof that the provider applied the matching rule properly**. That proof comes from provider verification compatible with the rule in use.

## 3. Generations of Pact Specification and reading limits accurately

Pact has multiple specification generations (commonly named V1, V2, V3, and V4). Over time, formats and capabilities for interactions, matching rules, generators, and messages evolved. However, **exact matcher lists for each version must be checked against the documentation and capabilities of the libraries pinned in your project**.

Conceptual guide:

| Specification Family | How to Think About Integration | What to Verify Before Using a New Feature |
|---|---|---|
| V1/V2 and legacy artifacts | Primarily HTTP interactions with earlier-generation matching mechanisms | Which matcher formats and paths does the current parser/verifier understand? |
| V3 | Can express richer matching rules and generation, plus extended interaction capabilities | Does DSL generate the right matching rules/generators, and does verifier enforce them? |
| V4 | Organizes interactions under a more extensible model, supporting newer interaction cases and extension mechanisms | Do consumer/provider libraries support the exact interaction, transport, and plugin chosen? |

The table above is directional; it is **not an official support matrix**. Do not assume every matcher in current Pact documentation works on every runtime able to read V4 pacts, or that every library with "4" in its version uses the same specification.

A frequent source of confusion is that **readable version** and **generation version** can differ. A consumer library may default to outputting pacts in one spec, while a provider library can read multiple specs; configuration or feature flags may also select specs. Verify the effective settings of the exact build in use.

### 3.1. Version metadata inside the pact artifact

A pact file has metadata identifying the specification; an abridged structural example:

```json
{
  "consumer": {"name": "checkout-service"},
  "provider": {"name": "order-service"},
  "interactions": [],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    }
  }
}
```

This example illustrates how to inspect the **specification recorded in the artifact**. Do not manually insert or alter this metadata to force a version. A file with only a changed version label yet incompatible structures/matching rules does not become a valid pact of another version.

When investigating a failure, inspect the artifact **actually generated by consumer tests**, not just versions in `build.gradle` or `pom.xml`. If the library selects specs or generators differently via configuration, metadata in the published file is part of the evidence to inspect.

### 3.2. Simply "reading JSON" is not enough

There are three different outcomes when the provider verifier encounters a newer pact:

- **Fails to parse:** errors such as unsupported specification version, unknown new fields, or unrecognized interaction structure.
- **Parses yet matcher behaves unexpectedly:** dangerous because it can cause false positives or false negatives. Depending on library, an unrecognized rule can trigger an error, fallback behavior, or different handling.
- **Parses and applies accurately:** verifier checks responses per matcher semantics and reports helpful errors when the provider violates them.

Simply seeing "the verification job completed" does not prove the third outcome. An intentional negative test in an appropriate test environment confirms the matcher is sensitive to deviations it ought to catch.

## 4. Example: a basic matcher still needing two-sided checks

Suppose `checkout-service` needs to read an order:

```http
GET /v1/orders/ORD-42
Accept: application/json
```

Representative response:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
```

Consumer uses Pact JVM DSL (abbreviated code):

```java
PactDslJsonBody response = new PactDslJsonBody()
    .stringType("orderId", "ORD-42")
    .stringValue("status", "PAID")
    .integerType("totalCents", 125000L);

return builder
    .given("order ORD-42 is paid")
    .uponReceiving("checkout retrieves a paid order")
    .path("/v1/orders/ORD-42")
    .method("GET")
    .willRespondWith()
    .status(200)
    .body(response)
    .toPact();
```

This expresses the contract designer's **intent**:

- `orderId` must be a string, though the provider can return another valid ID differing from the example unless further constrained.
- `status` must be `PAID` in this interaction's provider state.
- `totalCents` must be an integer; `"125000"` as a string fails that intent.

In consumer tests, the mock server uses the pact to match requests and return the example response to **real HTTP client code**. In provider verification, the matching engine must verify the provider response against the **rules recorded in the pact**.

Compatibility checks go beyond `stringType` compiling:

| Step | Question |
|---|---|
| DSL compilation | Does the consumer Pact JVM version have the used methods? |
| Pact generation | Are `type` rule for `orderId` and `integer` rule for `totalCents` represented in the artifact? |
| Provider parsing | Does the provider verifier version understand that specification and those rules? |
| Provider matching | Does returning `"orderId": 100` make the verifier fail as expected? |
| Client testing | Does the real client deserialize the sample response properly? |

To use advanced matchers for timestamps, enums, or collections, the same chain of questions applies, potentially with added requirements on value generators and specification versions.

## 5. Feature groups requiring careful compatibility checks

### 5.1. Exact-value and type matchers

These are the most foundational matchers, yet distinctions still matter:

- **Exact:** a specific value is required, e.g., `status = "PAID"`.
- **Type:** a data type is required, e.g., `orderId` is a string.
- **Numbers:** distinguish integer, decimal, and number matching the contract; Java numeric types do not map one-to-one with JSON numeric forms.
- **Optional/null:** a field that can be absent or `null` is not synonymous with an ordinary type matcher.
- **Matcher placement:** matchers must bind to the exact field path in body, request, or response.

Even with basic matchers, determine which part is the **example value for the mock server** and which part is the **rule for the provider verifier**. If a verifier ignores a type matcher and falls back to comparing example values, a provider returning a different ID may fail despite consumer compatibility.

### 5.2. Regex, date/time, and format matchers

An API may require `orderId` to follow a pattern, or `createdAt` to have a time format. Checking only `string` can be too loose; comparing a fixed timestamp is too strict.

Intent example (exact syntax depends on DSL/version):

```text
orderId    : string matching pattern "ORD-[0-9]+"
createdAt  : ISO-8601 time that the consumer can parse
status     : exact value "PAID" for this interaction
```

Points to verify: whether the DSL supports the desired pattern/format, how the artifact stores the rule, and whether the provider verifier uses the same matching semantics. With regex, differences in regex engines or escaping can make an expression behave unexpectedly. With date/time, distinguish validating format strings from generating valid time data for consumer tests.

Do not conclude "any Java regex can be copied into Pact" without checking the engine and syntax used by the implementation.

### 5.3. Collections, repeating matchers, and element counts

Given:

```json
{
  "items": [
    {"sku": "BOOK-01", "quantity": 2}
  ]
}
```

The consumer may only need every element to have string `sku` and integer `quantity`, without locking array count or order. Pact DSLs offer collection mechanisms such as element-type matchers and count constraints; however, expressiveness for **min/max/exact counts**, empty array handling, or collection-level matching must be verified for your chosen library and specification.

An example using `eachLike` in DSL does not mean every `min`/`max` case or nested array is enforced identically by the verifier. When using advanced collection matching, verify:

1. Does the rule's JSON path point to the list or to elements?
2. Does the rule apply to **every element**?
3. Does sample data require at least one element to create an example?
4. Does the consumer accept empty lists or require at least one element?
5. Does the provider verifier understand count bounds, ordering, and child matchers?

A type matcher on the first array element does not prove all other elements conform to the schema unless the rule and matching engine have the intended repeating semantics.

### 5.4. Matching rules and generators are two different things

**Matchers** define how to accept or reject actual data. **Generators** define how to produce a suitable value during certain test phases.

For example, a contract may use a type matcher for an ID while a generator supplies a dynamic ID on one side. Do not assume a generator automatically imposes an assertion on ID format or consistency. Conversely, an example value in a pact is not necessarily a value the provider is forced to return when a matcher permits variation.

Points to examine:

- Can the DSL declare the used generator?
- Does the Pact artifact record the generator per the chosen specification?
- Do mock server, consumer runtime, and provider verifier process the generator at the **intended stage**?
- Is there a distinction between values used to trigger provider states, generated request values, and response expectations?
- If the generator is absent, do tests still work with example values or fail clearly?

Specifically, if using generated IDs to populate requests depending on data state, design provider states and parameter passing properly; generators do not replace test data isolation.

### 5.5. Parameterized provider states

Provider state describes a precondition for an interaction, e.g., `"order exists"`. Some pact forms/runtimes also allow state parameters so tests use dynamic data. Yet do not assume an older state handler receives parameters simply because the consumer DSL supports declaring them.

With Java/Spring, handlers may prepare fixtures in a test database or mock dependencies; annotation/callback/parameter support depends on the provider integration used. State handlers must be tested separately for preparing and cleaning up data, not merely checking that the pact contains a state name.

### 5.6. Messages and non-HTTP interaction types

A project may want to verify asynchronous messages, request/response messages, or transports like gRPC. Do not infer that "Pact supports messages" means **every plugin and every verifier** in the project is ready for these interaction types.

Capabilities to distinguish:

- Traditional HTTP contracts.
- Producer/consumer message contracts.
- Synchronous vs. asynchronous interactions under the applicable pact model.
- Non-JSON contents: Protobuf or other binary formats.
- Plugins defining custom content matchers, generators, or transports.

Each category may require matching specification versions, plugins, consumer/provider libraries, and runtimes. Identify the exact interaction type before selecting features or upgrading libraries.

### 5.7. Plugins: naming a plugin does not mean the runtime has it installed

Certain extensions are supported via **Pact plugins**. When a contract depends on a plugin, know:

- Which plugin and version does the pact reference?
- Is the plugin installed and accessible to the runtime in CI environments?
- Did the consumer generate the exact metadata and content for the plugin?
- Can the provider verifier start and communicate with the plugin?
- Does the plugin support the exact message/content/transport under test?

Upgrading the spec or Pact JVM library **does not automatically install plugins** across all developer machines and CI runners. Never silently replace a plugin matcher with plain string comparison just to get green results, as that loses breaking-change detection.

## 6. How to determine supported features in a Java/Spring project

To decide whether to use an advanced matcher, a team needs a **capability matrix for its deployed system**. Each row is a genuinely needed feature; each column is a layer that must support it.

Illustrative hypothetical matrix, **not representing real compatibility results for any specific version**:

| Need | Consumer DSL | Pact Artifact/Spec | Provider Verifier | Plugin | Conclusion |
|---|---|---|---|---|---|
| `status` must equal `PAID` | Unverified | Unverified | Unverified | No | Use only after three main columns are checked |
| `orderId` matches string type | Unverified | Unverified | Unverified | No | Include negative tests too |
| Each array element has schema | Unverified | Unverified | Unverified | Depends on implementation | Verify repeating matcher |
| Timestamp dynamically generated | Unverified | Unverified | Unverified | Depends on feature | Verify generator and application stage |
| Binary protocol via plugin | Unverified | Unverified | Unverified | Likely required | Pin plugin version too |
| New message interaction | Unverified | Unverified | Unverified | Likely required | Check interaction model and transport |

How to use: record **real versions of each dependency**, inspect read/write pact capabilities of those versions, and confirm with a representative interaction in a test environment. Never mark "Yes" merely because the *latest version's* documentation shows a similar example.

### 6.1. Minimum information to record in technical decisions

A compatibility note can be structured as:

```text
Consumer service/build   : checkout-service / <consumer-commit>
Provider service/build   : order-service / <provider-commit>

Consumer Pact library    : <pinned-version>
Provider Pact library    : <pinned-version>
Pact artifact metadata   : <specification-version-from-generated-pact>
Java runtime             : <runtime-version>
Spring/Gradle/Maven      : <relevant-versions>
Pact Broker              : <broker-version-or-hosted-capability>
Plugin(s), if any        : <name-and-version>

Feature under evaluation : array element type matcher
Consumer test            : pass/fail + generated artifact
Provider verification    : pass/fail on valid response
Negative verification    : fail/pass on wrong-type response
Decision                 : supported / unsupported / requires upgrade
```

Placeholders indicate **what kind of data to record**, not a prompt to substitute assumed versions or fabricated data.

### 6.2. Dependency configurations must separate roles

In Gradle, consumer Pact tests and provider verification use different dependencies. Illustrative structure:

```kotlin
dependencies {
    // In consumer module:
    testImplementation("au.com.dius.pact.consumer:junit5:<consumer-version>")

    // In separate provider module:
    // testImplementation("au.com.dius.pact.provider:junit5:<provider-version>")
}
```

This is a **dependency declaration outline**; placeholders are not runnable Gradle values. Both sides do not necessarily have to use the exact same library version, yet they must be compatible with the **specification and actual features used**. In multi-module projects, manage versions via standard build mechanisms to avoid pulling unintended transitive versions.

Besides Pact library versions, check JUnit, Spring Boot, Java runtime, and build plugin versions per the documentation of your pinned toolchain. A `ClassNotFoundException` or dependency conflict does not prove a matching rule is wrong; it is a runtime/build setup error.

## 7. Testing support with a controlled interaction

A practical way to confirm a rule works properly is a small interaction with both a **matching case** and an **intentional violation case**. This is a verification design method, not a requirement to run tests while authoring docs.

Suppose we need to protect the response:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
```

Expected matchers: `orderId` string type, `status` exact PAID, `totalCents` integer. Scenarios can be constructed:

| Provider Scenario | Expected Outcome | Reason |
|---|---|---|
| `orderId = "ORD-99"`, `status = PAID`, `totalCents = 200000` | Pass | Dynamic values change while types match; status remains right |
| `orderId = 99` | Fail | String type matcher must catch wrong type |
| `status = PENDING` | Fail | Exact matcher must catch wrong value |
| `totalCents = "125000"` | Fail | String instead of integer |
| Drop `totalCents` | Fail | Required field missing |
| Add field consumer does not read | Usually passes on response | Provider can extend response compatibly |

In consumer tests, call the **real client** against the Pact mock server, avoiding manually crafted HTTP requests solely to generate pacts. In provider verification, use a test provider instance with isolated states prepared.

If an intentionally wrong-typed change still lets the verifier pass, investigate whether the matcher was actually generated and enforced. If a valid provider with a different ID still fails, the type rule may not be understood or the matcher was attached to the wrong path. This is stronger evidence than "we upgraded the dependency successfully".

## 8. Do not confuse Pact Specification with Spring Cloud Contract

In Java/Spring, **Spring Cloud Contract (SCC)** can also describe contracts, generate provider-side tests, and generate stubs. However, SCC's DSL and artifacts belong to a separate mechanism. Do not assume:

- SCC Groovy/YAML DSL is valid Pact JSON.
- An SCC matcher has the exact same semantics as a Pact matcher just because both use names like `regex` or `type`.
- A stub JAR generated by SCC can be understood directly by a Pact provider verifier.
- Upgrading Pact Specification automatically changes SCC's stub generation capabilities.

For example, SCC Groovy has its own body and matcher declarations oriented around request/response generation; Pact JVM has its own DSL, Pact artifacts, and matching engine. If an organization uses both, clearly define the **contract source for each integration**, tool versions, and any conversion layer (if one truly exists). Any conversion step must be tested to ensure matcher and generator semantics are preserved.

A typical SCC flow is: versioned contract DSL → generated provider tests against provider code → versioned stub artifact → consumer tests running the real HTTP client against the stub. A typical Pact flow is: consumer Pact test → Pact JSON → Pact Broker → provider verification and result publication. **Different artifact workflows do not remove the principle of testing both sides.**

## 9. Which version problems does Pact Broker solve?

Pact Broker helps manage **application versions**, consumer-published contracts, provider verification results, and deployment records as pipelines update. It can support decisions like `can-i-deploy` based on recorded evidence.

Yet the Broker is not a guarantee that:

- A brand-new matching rule is executed accurately by both consumer and provider runtimes.
- Every Pact Specification is supported by the current Java libraries.
- Required plugins are installed on CI runners.
- Each interaction in a pact is written strictly enough for the consumer's real needs.
- Provider state data or production config matches the verification environment.

For example: a new consumer build publishes a pact using an advanced collection matcher, while an older provider verifier does not support it. The Broker can store the pact, yet **without a valid passing verification result** for that version pair, it should not be treated as readiness to deploy.

Similarly, if an older verifier mis-evaluates a matcher and CI still publishes "success", Broker data will reflect a flawed check. Therefore, checking tool compatibility should be a design gate before introducing new matchers into critical contracts.

### 9.1. Distinguish three compatibility questions

1. **Artifact compatibility:** can the verifier read the pact's specification/format?
2. **Semantic compatibility:** does the verifier execute matchers/generators/interactions in the pact accurately?
3. **Application compatibility:** given verified tool capabilities, does the provider version satisfy expectations of relevant consumer versions?

`can-i-deploy` primarily assists the third question **based on published test results**. If the first two questions are unassured, relying solely on the third conclusion can create a false sense of security.

## 10. Upgrading Pact libraries or specifications while preserving evidence

An upgrade can affect matchers, pact generation, mock server responses, verifier body comparisons, or result publication. When a team wants to adopt a new feature, organize the work in steps:

1. **Identify the desired capability.** E.g., "array elements must match schema and have at least one element", not just "we need Pact V4".
2. **Record current state.** Note consumer/provider Pact JVM versions, actual artifact specification, plugins if any, runtime versions, and current verification results.
3. **Read version-exact support.** Inspect documentation and release notes for the exact library versions used on both consumer and provider, plus Java/Spring requirements.
4. **Prepare a representative interaction.** Express one new rule, inspect the generated artifact, and verify the provider in a controlled environment.
5. **Test negative outcomes.** Deliberately produce a rule-violating response in a test environment to confirm the verifier actually catches it.
6. **Update CI environments.** Ensure runners, artifact repositories, plugins, and Pact Broker settings align; avoid upgrading locally while leaving CI verifiers behind.
7. **Publish exact versions.** Publish pacts and verification results for exact builds; check deployability when complete data exists.
8. **Monitor impact on older branches/consumers.** Providers may still need to verify pacts from deployed consumers even when those use older specifications.

Do not bump specification versions just to silence a message by loosening matchers, or downgrade versions by deleting matching rules the consumer needs. If a new feature is not yet compatible on the provider, pick a supported equivalent matcher, stay on the current version, or schedule upgrading the verifier before using the new feature.

### 10.1. Backward compatibility goes beyond the spec

A newer library may read multiple older pact versions, yet that does not guarantee **all runtime effects** stay identical. For instance, changes in how headers, queries, nulls, or JSON paths match can yield different results for an old contract when runtime versions change. Updating Java packages or plugins can also break JUnit/Spring setup before verification even starts.

Therefore, when upgrading any component in the chain, observe both **artifact compatibility** and **matching results of key interactions**, rather than checking only whether the build compiles.

## 11. Troubleshooting when a matcher behaves differently than expected

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Consumer test fails to compile due to missing DSL method | API absent in current library version | Check dependency version and version-specific docs |
| Pact generated yet missing matching rule | DSL/generator config differs from intent | Read pact artifact, inspect matching rules and spec metadata |
| Provider verifier reports unsupported pact version | Parser/verifier does not support specification | Identify actual spec and verifier version |
| Provider verifier does not understand an interaction | Unsupported message/transport/plugin form | Check interaction type, plugins, versions, and runtime |
| Wrong-typed response passes verification | Matcher not applied, wrong path, or too loose | Inspect rules in artifact and run negative test |
| Right-typed response fails verification due to differing example value | Unintended exact comparison or matcher ignored | Check rules, paths, fallbacks, and versions |
| Passes locally, fails in CI | Different versions or environment plugin/config | Pin dependencies and compare runtimes/runners |
| Broker has pact yet shows no compatibility evidence | Verification not run/published or wrong version/selector | Check consumer/provider versions and verification results |
| SCC stub runs yet Pact verification fails | Two contract systems do not share artifacts/semantics | Identify contract source and inspect each flow separately |

Failures should be categorized clearly: **dependency/build error**, **parser/spec error**, **matcher/generator error**, **provider state error**, **provider logic error**, or **versioning/CI error**. Changing a matcher is justified only when consumer requirements actually change; never loosen rules to mask a tooling capability gap.

## 12. Application scenario: adding matchers for a product list

The `catalog-service` team wants to return a dynamic product list to `web-shop`:

```json
{
  "items": [
    {"sku": "BOOK-01", "priceCents": 125000}
  ]
}
```

Consumer needs:

- `items` is a list that may have multiple elements.
- Each element has string `sku` and integer `priceCents`.
- An empty array is allowed when no products exist.
- Fixed SKUs or prices are not needed for every product.

A per-element matcher is the right design direction, **yet verify** that your Pact JVM version can express both the empty-array requirement and per-element types as desired, that the pact artifact stores rules in the right place, and that the verifier enforces them.

If an author accidentally uses a matcher requiring at least one element, the "no products" state can fail wrongly. If the provider verifier does not enforce rules on all elements, a response like this can slip through:

```json
{
  "items": [
    {"sku": "BOOK-01", "priceCents": 125000},
    {"sku": "BOOK-02", "priceCents": "99000"}
  ]
}
```

Here, the second element has `priceCents` as a string. This negative test determines whether collection rules and the matching engine catch the required error. Do not run only a sample response with one valid element and conclude the entire collection matcher works.

If a project must support an older provider verifier lacking the needed capability, the team can temporarily describe simplified interactions within its supported scope plus dedicated integration tests, or upgrade the verifier. Document evidence limits for whichever choice is made; **never claim all elements are checked if tests do not actually do so**.

## 13. Checklist for deciding to adopt a new feature

Before using a new matcher, generator, message type, or plugin in Java/Spring contract testing, answer:

- **Consumer need:** which integration bug must this feature catch?
- **Format:** which specification will the generated pact actually use; does artifact metadata confirm it?
- **Consumer JVM:** can the current library and DSL generate this rule with the intended semantics?
- **Provider JVM:** can the verifier read and enforce the rule against the real provider?
- **Matching:** is the difference between example values and exact/type/regex/collection rules clearly defined?
- **Generator:** if present, do you know which stage it runs at and avoid confusing it with assertions?
- **Plugin:** if needed, is the exact plugin version installed on both local and CI environments?
- **Test data:** are provider states isolated and reproducible?
- **Negative check:** does an intentionally violating response trigger the expected verification failure?
- **Artifact versions:** are pacts, verification results, and service builds/versions tagged consistently in Pact Broker?
- **CI/CD:** does the pipeline evaluate compatibility across relevant consumer/provider versions before deployment?
- **Other tools:** if also using Spring Cloud Contract, have you checked capabilities of its separate DSL/stub/verification rather than assuming parity with Pact?

**Conclusion:** Pact Specification defines how a contract is represented; Pact JVM libraries and plugins determine which features can be declared and executed; Pact Broker stores version and verification evidence. True compatibility must be proven **end-to-end from consumer test to pact artifact to provider verifier**. Choose matchers by integration need, pin and record versions in use, and verify both passing and failing cases before relying on results to block or allow independent deployments.
