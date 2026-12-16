# Distinguishing Application Version, Contract Version, and Pact Specification

In contract testing, the phrase **"Pact version"** can refer to three different things: the application version that generated or verified the contract, the version/content of the contract stored in Pact Broker, or the **Pact Specification version** defining how the Pact file is represented. Mixing them up can cause a system to publish verification results for the wrong build, miss a running consumer, or mistake a Pact format parsing failure for an API failure.

This lesson belongs to the **Versions and Branches** chapter of the Java/Spring contract testing practice module using Pact, Pact Broker, and Spring Cloud Contract. We will distinguish each version type, model a consumer–provider example, read metadata in Pact JSON, manage branches/deployments, illustrate Pact JVM/JUnit 5 configuration, and build a CI/CD workflow that avoids confusing versions when evaluating breaking changes.

## 1. One contract, multiple types of versions

Suppose:

- `checkout-app` version `c81f90a` is the **consumer**.
- `order-service` version `p52e4bc` is the **provider**.
- Consumer tests generate a Pact describing `GET /orders/{id}` with a `200` response containing `orderId` and `status`.
- The Pact file uses **Pact Specification V3**.
- Consumer tests and the provider verifier use **Pact JVM library versions** corresponding to the project's toolchain.

We can simultaneously state:

```text
Consumer application version:  c81f90a
Provider application version:  p52e4bc
Pact content:                  HTTP contract GET /orders/{id} + matching rules
Pact Specification:            V3 (metadata.pactSpecification.version)
Pact JVM library:              dependency version used by the build
Business API version:          e.g., /v1/orders, if the API is versioned
```

**These are not six names for the same number.** Each value has its own owner, purpose, lifecycle, and question it answers. A consumer can bump its application version without changing the Pact; a provider can bump its application version while keeping responses identical; a Pact file can be generated under a newer specification even when business behavior is unchanged.

## 2. Quick comparison table of version types

| Type | Identifies | Who creates/manages it? | When does it usually change? | Does NOT mean |
|---|---|---|---|---|
| **Consumer application version** | Consumer build/commit | Consumer team, CI | Consumer has a new release/build | Pact format version |
| **Provider application version** | Provider build/commit | Provider team, CI | Provider has a new release/build | Contract version for all consumers |
| **Pact contract content/version** | Interaction contents between consumer and provider | Consumer tests; Broker stores and identifies content | Interactions, matchers, or contract metadata change | A SemVer automatically incremented by Pact |
| **Pact Specification version** | Structure and features of the Pact format | Pact standard and generator/reader tools | Toolchain specification is chosen or upgraded | Deployed application version |
| **Pact JVM/library version** | Release of Pact JVM dependencies | Library maintainers; chosen by project build | Dependency upgrade | Pact Specification version must match the number |
| **Business API/schema version** | Public contract or business event format | API/event owning team | Version changes per API policy | Pact Broker consumer/provider version |
| **Git branch** | Development line with a moving head | Git and CI | New commits added to the branch | Immutable ID of a build |
| **Environment deployment version** | Application version actually running in an environment | Deployment process | Upon successful deployment/release | Latest version on a branch |

When communicating across teams, use full terms like **provider application version** or **Pact Specification V4** rather than saying "version 4" without context.

## 3. Consumer and provider application versions are two independent axes

Two applications do not necessarily release together. For example, `checkout-app` updates its UI and releases a new version while `order-service` keeps serving the existing API. Then:

```text
checkout-app:  C1 -> C2 -> C3
order-service: P1 -------> P2
```

The **consumer application version** identifies the code that produced the Pact via consumer tests. The **provider application version** identifies the exact code/binary run during provider verification. Pact Broker uses these two axes to record compatibility results against specific contracts.

Example for the same `checkout-app`:

| Consumer version | Application change | Pact toward `order-service` |
|---|---|---|
| `C1` | Calls GET order, reads `orderId` | Contract A |
| `C2` | Changes checkout screen colors | **Still Contract A** |
| `C3` | Requires additional `deliveryWindow` field in response | Contract B |

**C2 is a new application build, not necessarily a new contract.** If the generated Pact has identical content to C1, the Broker can associate consumer version C2 with the existing Pact content according to the Broker's storage/versioning mechanism. There is no need to manually edit a `contractVersion` field just because the consumer incremented its build number.

Similarly, `order-service` might release P2 solely to improve logging. P2 is a new **provider application version** that must still be verified and have its result published under P2; P1's result does not implicitly prove the P2 binary passed tests.

### Choosing unambiguous application identifiers

CI typically uses a commit SHA, immutable build ID, or artifact digest. SemVer like `2.4.1` also works if the pipeline guarantees each label corresponds to a single meaningful artifact.

```text
Right:  providerVersion = actual Git commit/artifact verified
Wrong:  providerVersion = "latest"
Wrong:  providerVersion = "main"
Wrong:  verify artifact P1 but publish under version P2
```

**A branch does not replace a version:** `main` designates a branch and moves with each commit; a SHA or artifact identifier represents one specific build. Never re-query the branch HEAD after tests to assign the version if HEAD might have moved.

## 4. A Pact contract version is content, not simply a release number

A **Pact** describes the interactions between a consumer and a provider. For HTTP, interactions can include requests, expected responses, matching rules, provider states, and generators. For asynchronous messaging, a Pact can describe the message body and metadata a consumer requires.

When a consumer test changes from:

```json
{
  "orderId": "O-700",
  "status": "CREATED"
}
```

to expecting an additional field needed by the consumer:

```json
{
  "orderId": "O-700",
  "status": "CREATED",
  "deliveryWindow": "MORNING"
}
```

then **the contract content has changed**. However, Pact does not require teams to manually increment a `pactVersion: 2.0.0` field in JSON after consumer tests generate the file. The Broker receives the Pact published by the consumer **along with the consumer application version**, stores the contract content and version relationships, and uses them for Pact selection and storing verification results.

Some UIs, logs, or APIs may refer to a **Pact version/content hash**: that is how the Broker identifies contract content for management and linking results. Never equate this value with the **consumer version** or **Pact Specification version**.

### Contract changes do not always break integration

Situations to distinguish:

- Consumer adds a requirement for a **mandatory field**: older providers may not satisfy it; verification is needed.
- Consumer tightens a matcher from "any string" to "string matching regex": even if the JSON example is unchanged, **contract content may have changed**.
- Consumer drops an **unused field**: contract requirements may relax, though compatibility still depends on other interactions and deployed versions.
- Consumer only updates UI without changing requests or expectations: new application version, while Pact content can stay identical.
- Provider adds fields beyond what the consumer cares about: often compatible when matching rules and response policies allow, but let provider verification prove it rather than guessing.

Do not judge compatibility by comparing consumer SemVer numbers or Pact filenames; **run the contract verification and inspect results for the exact versions**.

## 5. What is the Pact Specification version?

The **Pact Specification** defines the **format and data semantics of Pact files**: how interactions are structured, how matching rules and generators are represented, which message interaction types are supported, and what features a verifier must understand.

Specification generations are commonly referred to as **V1, V2, V3, V4**. The version number in file metadata may appear as a version string such as `"3.0.0"` or a V4 version per tooling conventions. Read the metadata accurately rather than guessing from the filename.

### Example reading Pact file metadata

```json
{
  "consumer": {
    "name": "checkout-app"
  },
  "provider": {
    "name": "order-service"
  },
  "interactions": [
    {
      "description": "get an existing order",
      "request": {
        "method": "GET",
        "path": "/orders/O-700"
      },
      "response": {
        "status": 200
      }
    }
  ],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    },
    "pact-jvm": {
      "version": "EXAMPLE_LIBRARY_VERSION"
    }
  }
}
```

This is a **condensed example for identifying metadata fields**, not a complete Pact file replacing consumer test output. `EXAMPLE_LIBRARY_VERSION` is intentionally a placeholder, not a real dependency version. In real projects, the metadata key for the Pact-generating library may vary by tool and version; however, `metadata.pactSpecification.version` always denotes the **contract format version**, not an application version.

**Do not manually edit `pactSpecification.version`** just to make a file look newer. A file labeled V4 but generated with V3 structure does not automatically gain full V4 semantics. Let the Pact SDK generate proper content for the specification version it supports.

### Upgrading the Specification differs from upgrading the API

Suppose a consumer keeps business requests/responses unchanged but switches its Pact generation tool from V3 to V4 format. The Pact file may change in structure, metadata, or representation even though `GET /orders/{id}` stays the same. In that case:

- **Pact Specification version changes**.
- **Pact content/representation may change**.
- **Business API does not necessarily change**.
- The consumer/provider toolchain must support that specification to read and verify it.

Conversely, if the provider changes `GET /orders/{id}` to `GET /v2/orders/{id}`, it can break the contract even if every file remains on Pact Specification V3.

## 6. Pact JVM library version is not the Pact Specification

A Java/Spring project uses Pact JVM dependencies such as consumer JUnit 5, provider JUnit 5, or messaging support modules. A **dependency version** (e.g., a `4.x.y` release of Pact JVM) does not automatically mean a Pact file uses **Pact Specification V4**. The two release tracks belong to different layers:

| Question | Where to look? |
|---|---|
| Which library version is the project using? | `pom.xml`/`build.gradle(.kts)` or dependency lock |
| Which specification is the Pact file written in? | `metadata.pactSpecification.version` of the generated file |
| Does the verifier understand that Pact? | Pact JVM provider version and supported features/specifications |
| Is the API still compatible? | Provider verification against the corresponding Pact and real application |

**Conceptual** Java dependency declaration example:

```kotlin
dependencies {
    testImplementation("au.com.dius.pact.consumer:junit5:PACT_JVM_VERSION")
    testImplementation("au.com.dius.pact.provider:junit5:PACT_JVM_VERSION")
}
```

`PACT_JVM_VERSION` is a placeholder to be replaced with your chosen version, not runnable build coordinates as-is. In practice, consumer and provider usually live in **two separate repositories**; this example only illustrates dependency names. Java, Spring Boot, JUnit Platform/Jupiter, and Pact JVM versions must be compatible with each other.

A library upgrade can change serialization behavior, matchers/generators, or Pact file generation. Therefore, re-run **consumer tests, provider verification, and relevant integration tests** when upgrading dependencies; do not infer API safety merely because "the library version increased."

## 7. An example spanning all three version layers

Suppose `checkout-app` runs three builds and `order-service` has two builds:

| Consumer version | Pact content | Pact Specification | Verified provider version | Result |
|---|---|---|---|---|
| `C1` | Contract A: read order | V3 | `P1` | PASS |
| `C2` | Contract A: read order, new UI | V3 | `P1` | Can reference evidence for the same content per Broker mechanism |
| `C3` | Contract B: needs `deliveryWindow` | V3 | `P1` | FAIL |
| `C3` | Contract B | V3 | `P2` | PASS |

Visualizing the relationships:

```mermaid
flowchart LR
    C1[Consumer C1] --> A[Pact content A / V3]
    C2[Consumer C2] --> A
    C3[Consumer C3] --> B[Pact content B / V3]
    A --> P1[Provider P1: PASS]
    B --> P1F[Provider P1: FAIL]
    B --> P2[Provider P2: PASS]
```

Takeaways:

1. **C1 and C2** have different app versions but can generate the same Pact content.
2. **C3** creates new contract content; that does not require changing the Pact Specification.
3. **P1 and P2** are different provider versions; P2's result does not automatically apply to P1.
4. **V3** in all rows only states the Pact format, **not which versions are compatible**.
5. A verification result is meaningful when you know **which provider version**, **which Pact content**, and the **relevant consumer versions**.

An incremented app or specification version does not prove directional compatibility. That is why Pact Broker requires linking builds, contracts, and verification results rather than relying solely on version numbers in documentation.

## 8. Where do Git branch, tag, release, and environment sit?

In CI/CD there is also important metadata that **should not be called a contract version**:

| Metadata | Example | Role |
|---|---|---|
| Consumer branch | `main`, `feature/checkout-v2` | Indicates the development stream that generated the Pact |
| Provider branch | `main`, `release/2.4` | Indicates the source code verified |
| Git tag | `v2.4.0` | Label attached to a commit or release per Git rules |
| Environment | `test`, `staging`, `production` | Where the app build is deployed or considered for deployment |
| Commit/artifact ID | `a81fc2d...` | Identifier of the actual build |

**A branch is a moving pointer**, whereas a commit SHA identifies one specific commit. A tag can be a release label, though tag immutability depends on repository policy; control tag mutation if tags are used as release versions.

### Why does the Broker need branches?

Pact Broker can help select consumer Pacts on branches or deployed versions, as well as support pending/WIP Pacts per system capabilities. For example, `checkout-app` branch `feature/checkout-v2` has a new Pact not yet implemented by `order-service`. Provider CI can test that Pact early to spot new requirements without necessarily treating a pending failure as blocking all provider builds.

Branches help **select verification scope**, not replace **app version identity**. To make deployment decisions, you must identify **the consumer versions running in the target environment**, rather than assuming "latest on main" suffices.

## 9. Pact Broker links application versions to contracts

Basic consumer-driven flow:

```text
Consumer CI (checkout-app):
  1. Check out exact commit C3.
  2. Run Pact consumer tests with production HTTP client.
  3. Generate Pact content B per SDK-configured Specification.
  4. Publish Pact B with consumer version C3 + corresponding branch.

Provider CI (order-service):
  1. Check out/build exact commit P2.
  2. Fetch relevant Pacts from Broker using appropriate selectors.
  3. Start Spring provider and state fixtures.
  4. Run provider verification against Pact B.
  5. Publish result with provider version P2 + corresponding branch.

Before deploy:
  1. Identify app versions that are and will be running together.
  2. Check compatibility results of the exact version pairs.
  3. Deploy the exact tested artifact.
  4. Record deployment/release with the actual version.
```

Pact Broker stores these relationships to support decisions like `can-i-deploy` when environments and deployment/release records are properly configured. **The Broker does not run consumer tests, provider states, or HTTP requests itself.** Those belong to the applications and CI; the Broker stores published Pacts and verification results.

If the provider verifier reads Pacts from a local directory and does not publish results to the Broker, passing tests on a developer's laptop **do not automatically create versioned evidence** for `can-i-deploy` to use.

## 10. Java/Spring Pact JVM example: separating provider name from provider version

A Spring Boot provider verification test can use Pact Broker as its source:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker(url = "https://broker.example.invalid")
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        // Setup via project fixtures and test database.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an **illustrative skeleton**; you must supply provider state fixtures, imports/dependencies, Broker credentials and selectors, and Spring/database test configuration. The domain `example.invalid` is unreachable. These classes and annotations illustrate Pact JVM JUnit 5 provider testing in versions supporting this API; use the configuration matching your project's version.

**Two key points:**

- `@Provider("order-service")` is the **service name**, not a SHA/build version. Do not change the annotation name per commit.
- The **provider version** is passed separately to the verifier during CI execution; it must match the exact **artifact/commit under test**, not the Pact Specification version in metadata.

Example of common system properties in Pact JVM versions supporting result publication:

```text
pact.verifier.publishResults = true
pact.provider.version        = p52e4bc
pact.provider.branch         = main
```

These are **example values**, not a mandatory config file; how they are passed via Maven/Gradle/CI depends on the library version. `p52e4bc` represents the provider application version under test, not `3.0.0` from `metadata.pactSpecification.version`.

## 11. Specification version and toolchain compatibility

A Pact file can only be fully verified when **both the generator and the verifier** understand the data format and features used. Upgrading from V3 to V4 (or using features exclusive to a newer specification) may require upgrading the SDK/verifier.

| Symptom | Possible issue | Do NOT jump to concluding |
|---|---|---|
| Verifier cannot parse Pact file | Format/specification mismatch or metadata/library support | Provider API broke the contract |
| Verifier does not understand generator or matcher | New contract feature not yet supported by verifier | Provider returned wrong data |
| Consumer test generates different file after Pact JVM upgrade | Toolchain may have changed representation/metadata | Consumer application business logic definitely changed |
| Provider returns `404` instead of `200` | Provider state, request path, or API behavior | Specification version is definitely wrong |
| Pact Broker rejects upload format | Broker/specification compatibility or invalid payload | Consumer version is wrong |

**Error classification example:** a consumer uses a new generator in the request path, while an older verifier does not understand that generator structure. Even though the Spring provider would return the right response given the right request, verification cannot run properly. This is a **tooling/Specification compatibility issue**, resolved by aligning SDK/verifier versions and contract generation.

Do not "fix" it by changing `metadata.pactSpecification.version` from V4 back to V3 in JSON. The proper fix is to select a **specification supported by both producer and verifier**, regenerate the Pact from consumer tests, and verify against the real provider.

## 12. Pact Specification V3 and V4 generally differ in expressive scope

Later specifications add or change how interactions and matching/generation capabilities are described. **Pact V4** notably relates to representing newer interaction types such as synchronous/asynchronous messages within supported tooling scope. However, do not assume every library with version `4.x` enables V4 by default or that every V4 implementation supports all features fully.

If a project only has simple HTTP request–response calls, upgrading the Specification just to "have the latest version" may not be necessary. If you need an interaction feature not supported by the current spec, check all of the following:

1. Does the consumer Pact SDK support the required feature and format?
2. Can the Pact JVM provider verifier read/verify that format?
3. Does the running Pact Broker version store/serve that content and metadata?
4. Are CI and related libraries compatible with your current Java/JUnit/Spring versions?
5. Have consumer and provider tests regenerated/re-verified the Pact against **real code**?

In short, **Pact Specification version is a format capability**, not a business compatibility check. Evaluating the API still relies on interactions and matchers.

## 13. Case study: three changes, three different version layers

### Scenario A — New consumer release, unchanged contract

`checkout-app` releases `C2` for a UI fix while continuing to call `GET /orders/O-700` and use the exact same fields. Consumer CI re-runs tests, produces the same Pact content A, and publishes under consumer version C2.

**Conclusion:** application version increases; Pact content stays the same; Specification is unchanged. If the Broker recognizes the Pact has identical content, it can associate consumer versions with that same content per the Broker's model. No need to manually force generating "Pact A v2."

### Scenario B — Consumer needs an additional field

`checkout-app` C3 requires `deliveryWindow` to display delivery times. Pact content changes to B while still generated under Specification V3.

**Conclusion:** contract content changes; app version changes; Specification **does not need to change**. Provider P1 may FAIL and P2 may PASS depending on implementation. This is where contract testing catches a **breaking change or new integration requirement** across versions.

### Scenario C — Upgrading tooling to support new features

The team upgrades Pact JVM and chooses to generate Pacts under Specification V4 for new message interaction capabilities. The `GET /orders/{id}` API is unchanged.

**Conclusion:** Specification/toolchain changes; file contents may change; do not infer an API breaking change. Verify SDK, Broker, and verifier compatibility and re-run tests. If the verifier cannot read the file, that is first and foremost a format/tooling issue.

### Scenario D — Provider changes API while consumer stays unchanged

`order-service` P2 removes the `orderId` field from JSON, while `checkout-app` C1 still needs it. Pact C1 is unchanged and the Specification remains V3.

**Conclusion:** bumping only the **provider application version** can still introduce a breaking change. Provider verification of P2 against C1's Pact must catch the mismatch; do not assume safety because the Contract/Specification is "still v3."

## 14. CI/CD: keeping versions consistent from build to deploy

A good practice is to determine these values right when the job begins:

```text
CONSUMER_VERSION = commit/artifact running consumer tests
PROVIDER_VERSION = commit/artifact running provider verification
CONSUMER_BRANCH  = branch checked out in consumer CI
PROVIDER_BRANCH  = branch checked out in provider CI
PACT_SPEC_VERSION = specification actually written in generated Pact

consumer CI -> publish Pact with CONSUMER_VERSION
provider CI -> verify Pact on PROVIDER_VERSION
provider CI -> publish result with PROVIDER_VERSION
deploy gate -> check exact PROVIDER_VERSION intended for deployment
deployment -> deploy exact verified artifact, record actual environment
```

This is **workflow pseudocode**, not an executed script. `PACT_SPEC_VERSION` can serve as tooling compatibility info; it must **never** replace `pact.provider.version` or `consumerVersion`.

### Typical example of mislabeling a version

A provider job checks out P1 and verification PASSES. Meanwhile, `main` receives commit P2. If the publish step re-queries `origin/main`'s HEAD and tags the result `P2`, the Broker stores PASS **for an untested version**. When deploying P2, the compatibility gate may rely on false evidence.

Solution: pass the **immutable provider version determined from the verified checkout/artifact** through build, verification, publish, and deploy; store branch separately, without recomputing the SHA from a moving HEAD.

### What does `can-i-deploy` need to know?

When full results and deployment/release records are present, Pact Broker supports commands like `can-i-deploy` to evaluate a **specific application version** against partner versions currently or soon to be running in the target environment. It does not merely compare SemVer, nor does it treat "Pact Specification V4" as the provider's version.

Logic example:

```text
Want to deploy order-service P2 to production:
  - production is running checkout-app C1
  - production is running admin-console A7
  - need verification results of P2 against relevant consumers' Pacts
  - if any FAIL or missing evidence per policy => do not deploy yet
```

Do not substitute P1's PASS for P2, nor treat the latest C3 Pact content as sufficient representation for C1 still running in production. After a successful deploy, record the exact **application version** just deployed per Broker workflow so subsequent evaluations know the real context.

## 15. Comparison with Spring Cloud Contract and stub versions

In Spring Cloud Contract, contracts can be managed in a DSL, and the tool typically generates **provider tests** and **stub artifacts** distributed via a build repository. The stub artifact version (e.g., Maven coordinates) is usually tied to the build/provider artifact as defined by the team.

Pact follows a consumer-driven model: consumer tests create the Pact, Pact Broker stores contract content by consumer application version, and provider verification produces compatibility results tied to the provider application version.

| Question | Pact/Pact Broker | Spring Cloud Contract |
|---|---|---|
| Who usually generates the contract? | Consumer tests | Team-managed DSL contracts |
| Artifacts to version? | Consumer/provider apps; Pact content managed by Broker | DSL contract/stub/provider builds per project workflow |
| Provider-side testing? | Verify interactions from Pact | Generated provider tests |
| How does the consumer test dependencies? | Pact mock server for consumer tests | Stub Runner/stub artifacts or equivalent |
| Uses Pact Specification V3/V4? | **Yes**, in Pact data | **No** by default; SCC has its own DSL |

The shared principle is that **the version of the verified artifact must match the deployed version**, and contracts/stubs must reflect real agreements. Never attach `pactSpecification.version` to a Spring Cloud Contract stub just because both belong to contract testing.

## 16. Diagnosing confusing statements

| Statement | What is wrong with it? | Accurate phrasing |
|---|---|---|
| "Consumer moved to Pact v4." | Unclear if referring to SDK, spec, or app | "Consumer SDK generates Pact Specification V4" or "consumer app C4" |
| "Provider is on version V3 so it only reads Pact V3." | Provider app version does not determine spec support | "Which Specifications does the Pact JVM verifier support?" |
| "C1 and C2 are different contracts because app versions differ." | They may share the same Pact content | Compare generated Pacts and Broker associations |
| "Pact Specification bumped so API has a breaking change." | Format difference does not mean API behavior changed | Verify request/response against real provider |
| "Pact JVM library 4.x always produces Pact V4 files." | Dependency version and Specification are two independent layers | Inspect Pact metadata and SDK config |
| "One PASS result for P1 applies to every new provider version." | No evidence for P2 | Run verification and publish under exact provider version |
| "Branch `main` is `providerVersion`." | Branch moves with commits | Use SHA/artifact version; store branch separately |
| "`can-i-deploy` reads SemVer to decide compatibility." | Broker relies on Pact evidence and deployment records | Record Pacts/verifications/deployments accurately by version |
| "An event's `schemaVersion` is the Pact Specification." | Event schema version belongs to domain | Separate business `schemaVersion` from `metadata.pactSpecification` |

If a build fails, ask at the right layer: **parse/specification error**, **Pact interaction/matching error**, **app version selection error**, or **Broker publish/metadata error**? This fixes the root cause instead of arbitrarily tweaking versions.

## 17. Short scenario exercises

**Question 1.** Consumer `C12` changes UI colors; the Pact remains identical to `C11` and still uses Specification V3. How many version types necessarily changed?

*Answer hint:* consumer application version changed; Pact content and Specification did not necessarily change.

**Question 2.** Consumer uses a matcher/generator supported only in a newer specification, which the old provider verifier cannot understand. Is this evidence that the API response changed?

*Answer hint:* not yet. This is first a toolchain/specification barrier; align or upgrade both ends to compatible versions, then run verification to evaluate the API.

**Question 3.** Provider `P7` PASSED against `C4`'s Pact, then `P8` changes serialization. Can P7's result be used for `can-i-deploy` on P8?

*Answer hint:* do not treat P7 PASS as verification evidence for P8; P8 must be tested and have results published under P8 in the pipeline.

**Question 4.** An event contains `"schemaVersion": 3` while the Pact file has `"pactSpecification": {"version": "4.0"}`. What do the two numbers mean?

*Answer hint:* `schemaVersion` is the business-managed event data version; Pact Specification defines the Pact file format. They can differ and should not be used interchangeably.

## 18. Checklist before concluding version management is correct

- [ ] Distinguished **consumer application version**, **provider application version**, **Pact content**, **Pact Specification**, **Pact JVM dependency**, and **business schema/API version**.
- [ ] Consumer version is taken from the exact build/commit that ran consumer contract tests.
- [ ] Provider version is taken from the exact artifact/commit that ran provider verification, not branch `main` or `latest`.
- [ ] Pacts are generated from tests using a **real HTTP client or message handler**, without hand-editing JSON to alter content.
- [ ] Pact files contain SDK-generated Specification metadata matching SDK/verifier/Broker capabilities.
- [ ] Pact JVM library version is not treated as the Pact Specification version.
- [ ] Branches and deployment environments are recorded separately, not in place of immutable application versions.
- [ ] Broker received Pacts under the right consumer version/branch, and verification results under the right provider version/branch.
- [ ] Provider verification runs the right set of Pacts for consumer versions needing protection; `0 interactions` is never treated as PASS evidence.
- [ ] Matching rules and provider states/generators are supported by the verifier, preventing format errors from being mistaken for business errors.
- [ ] CI records FAIL/pending/unverified statuses accurately; PASS is never inferred from missing data.
- [ ] `can-i-deploy` checks the exact **app version and target environment**, not just SemVer numbers.
- [ ] The deployed artifact is the exact verified artifact; deployment/release records are updated after successful deployment.
- [ ] When upgrading Pact SDK/Specification, consumer/provider tests are regenerated and re-verified rather than just changing metadata numbers.

**Conclusion:** **application version** answers *"Which code build is running or being tested?"*; **Pact contract content/version** answers *"Which interactions does that consumer version require?"*; **Pact Specification** answers *"Which format and capabilities represent the contract?"*. When these three layers are clearly separated—along with library versions, branches, and environments—Pact Broker can accurately link **consumer versions, Pact content, provider verifications, and provider versions** to catch breaking changes and support reliable CI/CD decisions in Java/Spring.
