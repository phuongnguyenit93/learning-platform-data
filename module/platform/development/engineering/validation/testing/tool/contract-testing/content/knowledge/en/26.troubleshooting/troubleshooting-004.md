# Pact File Not Found or No Interactions to Verify

In Pact contract testing, provider verification must obtain a Pact file containing the interactions published by the consumer, select the right Pacts for the provider under test, and execute each interaction against the provider implementation. When the process reports "Pact file not found" or "no interactions to verify," those two messages can originate at very different layers:

- **Pact file not found:** the verifier cannot read the configured contract source—such as a wrong local folder, file not yet generated, artifact not published, or Pact Broker unreachable.
- **No interactions to verify:** the verifier may have connected to the contract source yet failed to select any Pact matching the provider/version selectors, or the downloaded Pact contains zero interactions in the current execution scope.
- **Pact exists yet test did not run:** the test template was not discovered by JUnit, the provider name does not match, tests were filtered/skipped, or provider verification was misconfigured.
- **Consumer contract not generated/published:** consumer tests did not generate a valid Pact file or the build did not publish the Pact to the Broker, leaving the provider with nothing to verify.

Do not resolve any of these by creating an empty JSON file or disabling verification. Trace the Pact source, consumer/provider identities, version/branch selection, interaction contents, and test execution. This lesson guides you through diagnosing those layers in Java/Spring with Pact JVM and Pact Broker, while contrasting them with Spring Cloud Contract. Annotations, properties, and plugins can change by Pact JVM version; verify against the version pinned in your project.

## 1. Understand the error message accurately

Provider verification can read Pacts from a local folder or from a Pact Broker. It then selects Pacts matching the provider name, consumer versions/branches, and verification policy. If nothing is selected, the outcome is typically no interactions or no Pacts to verify.

| Symptom | What happened | First layer to inspect |
|---|---|---|
| File path does not exist | Local source has no file at requested path | `@PactFolder`, working directory, output path |
| No pact files found | Folder may exist yet contains no matching files | File naming, extension, generation/publish |
| Failed to load pact | File exists yet JSON/spec cannot be read | JSON format, encoding, Pact specification |
| Could not connect to Pact Broker | Remote source is unreachable | URL, DNS, TLS, credentials |
| No pacts found for provider | Broker/local source has no Pacts selected for provider | Provider name, published Pacts, selectors |
| No interactions to verify | Pact selection is empty or Pact has no in-scope interactions | Interaction contents, filters, selectors |
| Provider test not discovered | JUnit did not run the verification template | Test engine, annotations, test task/filter |
| Verification passes with zero tests | Pipeline executed zero interactions yet stayed green | Test count, CI gate, report validation |

The same "no interactions" line can be a valid outcome if selectors legitimately match no Pacts, or a misconfiguration if the project expects the consumer to have published a Pact. Check actual Pact and interaction counts before concluding.

## 2. Distinguishing local Pact sources from Pact Broker

Pact JVM can load contracts from multiple sources. Two common approaches in provider verification:

1. **Local Pact folder:** JSON files provided on the filesystem, typically via annotations/configuration like `@PactFolder`.
2. **Pact Broker:** provider verifier fetches published Pacts from the Broker, typically via annotations/configuration like `@PactBroker` or verifier plugins.

These two sources are debugged differently. When using a Broker, there does not need to be a Pact file inside the provider repository. The verifier can download contracts directly from the Broker at runtime. Consequently, looking for a JSON file in the source tree is not always the right direction.

| Question | Local folder | Pact Broker |
|---|---|---|
| Where is the contract? | Directory on filesystem | Broker server |
| Key requirement | File really exists, right path and format | Pact published, Broker reachable |
| Provider identity | Name in Pact must match provider verifier | Provider name and selection policy must match |
| Version selection | Usually based on loaded file set | Consumer version selectors, branch/tag/deployment policy |
| Common errors | Wrong working directory, file not generated | Not published, wrong URL/auth, selector excludes Pact |
| Evidence | File loaded and interactions read | Broker response, selected Pact list, verification record |

### 2.1. Do not confuse Pact Broker with a message broker

Pact Broker stores Pact contracts and verification/deployment records. Kafka, RabbitMQ, or ActiveMQ transport business messages. If the provider verifier cannot find a Pact on Pact Broker, inspecting Kafka topics will not solve the issue.

Similarly, a Maven repository containing SCC stub JARs does not automatically serve as a Pact Broker. Identify the exact tool/source the verifier uses.

## 3. Local Pact folder: check the path first

A JUnit 5 provider test might use configuration similar to:

```java
@Provider("orders-api")
@PactFolder("pacts")
class OrdersProviderVerificationTest {

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This follows Pact JVM JUnit 5 conventions. Package imports, annotation placement, and target configuration depend on the Pact JVM version. The key point is that the verifier is instructed to look for Pacts in the `pacts` folder according to the runner's working directory/classpath conventions.

Common path errors:

- The `pacts` folder sits in a different module from the test's working directory.
- Pact files are generated in `build/pacts`, yet the provider test looks in `src/test/resources/pacts`.
- CI runs tests from a subproject so relative paths resolve differently than locally.
- The folder was not checked out or included in test resources.
- Files have a different extension or names not matching the loader's convention.
- Files are generated after the test task already ran.
- Case sensitivity differences between Windows/macOS and Linux runners.
- Files exist yet the test process lacks read permissions.

### 3.1. Check the working directory and effective path

Relative paths resolve according to the loader and process rules; do not assume they are always relative to the annotation's source file. In CI, print the working directory and the Pact root/folder configuration the test actually uses. If using an absolute path, ensure that path exists on the runner and does not depend on a developer's local machine.

### 3.2. File naming convention

Pact JVM typically names files by consumer-provider, for example:

```text
checkout-service-orders-api.json
```

This is a common convention, not the sole basis for verifying identity. Open the JSON and check the two fields `consumer.name` and `provider.name`. Do not rename a file to hide an incorrect `provider.name` inside the Pact; filename and metadata must be consistent.

### 3.3. Verify the Pact file was actually generated

If the local Pact folder is empty:
1. Check whether consumer Pact tests ran.
2. Check whether tests invoked methods attached to Pact interactions.
3. Verify Pact consumer/provider names.
4. Check the Pact JVM output directory.
5. Check write permissions of the test process.
6. Check that the build does not clean outputs before the provider test reads them.
7. Confirm the consumer build generates JSON artifacts rather than running only other unit tests.

Do not manually create an empty Pact JSON file just to silence verifier errors. A file with zero interactions cannot provide evidence of provider compatibility.

## 4. Did the consumer test generate the Pact file?

Pact files are usually generated by consumer-side Pact tests. A test can declare interactions with `@Pact` and run the client against the Pact mock server.

Conceptual example:

```java
@ExtendWith(PactConsumerTestExt.class)
class CheckoutOrderClientPactTest {

    @Pact(consumer = "checkout-service", provider = "orders-api")
    RequestResponsePact getOrder(PactDslWithProvider builder) {
        return builder
            .given("order ord-100 exists")
            .uponReceiving("a request for order ord-100")
                .method("GET")
                .path("/api/orders/ord-100")
            .willRespondWith()
                .status(200)
                .body(new PactDslJsonBody()
                    .stringValue("orderId", "ord-100")
                    .stringValue("status", "CONFIRMED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "getOrder")
    void readsOrder(MockServer mockServer) {
        // Configure real client pointing to mockServer.
        // Call client and assert application outcome.
    }
}
```

This is an illustrative skeleton; the `MockServer` signature, extension, and annotations must match your Pact JVM version. The consumer test must execute the interaction through the mock server to test the client. Merely declaring a `@Pact` method without the test being discovered or executed produces no evidence that the consumer contract was exercised as intended.

### 4.1. Reasons a consumer build fails to produce a Pact

- The test class was not discovered by JUnit.
- The Pact consumer extension was not registered.
- The method annotated with `@Pact` is not referenced by any test.
- The test task excludes the package/tag/class.
- The test is disabled or skipped.
- The build runs only a different unit test task, not the Pact test source set.
- The Pact output directory is configured elsewhere.
- The consumer test fails before the Pact is written.
- The file is written to the workspace, yet artifact publication fails to upload it.

Read the test reports and logs of the consumer build. Do not conclude the file was never generated just because it is missing from the default directory; the output path may be customized.

## 5. Confirm the Pact file contains interactions

A Pact file has consumer/provider metadata and a list of interactions. Simplified example:

```json
{
  "consumer": {
    "name": "checkout-service"
  },
  "provider": {
    "name": "orders-api"
  },
  "interactions": [
    {
      "description": "a request for order ord-100",
      "providerStates": [
        {
          "name": "order ord-100 exists"
        }
      ],
      "request": {
        "method": "GET",
        "path": "/api/orders/ord-100"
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
```

This example only illustrates structure; actual files may contain matching rules, generators, headers, bodies, plugin metadata, and other fields. Check:
- `consumer.name`.
- `provider.name`.
- `interactions` exists and is non-empty.
- Each interaction has a description and appropriate request/response or message content.
- Pact specification version supported by the verifier.
- JSON parses cleanly and is not truncated.

### 5.1. A Pact without interactions is not a useful Pact

A Pact JSON with empty `interactions` or lacking interactions applicable to provider verification cannot test behavior. Reading metadata alone must not count as PASS. Trace back to consumer tests to see where the expected interactions are.

For message Pacts, interaction structures may hold message contents/metadata instead of HTTP request/response. Use the verifier matching the Pact type and do not read a message contract as an HTTP Pact missing a request.

## 6. Provider name must match the Pact

Pact selection relies on provider identity. Suppose the Pact states:

```json
{
  "consumer": { "name": "checkout-service" },
  "provider": { "name": "orders-api" }
}
```

Yet the provider test declares:

```java
@Provider("order-service")
class OrderProviderTest {
    // ...
}
```

The two names differ: `orders-api` vs. `order-service`. The verifier may fail to select the Pact as expected or report no matching contract found.

Rules:
- Use the exact provider name published in the Pact.
- Keep names stable across builds.
- Do not use different display names across modules/repositories.
- If renaming a participant, treat it as a planned identity migration, not just an annotation edit.
- Inspect Broker/provider configuration to confirm the exact provider name queried.

Consumer names also matter when using selectors. A Pact can exist on the Broker yet be excluded because its consumer version/branch falls outside the selected set.

## 7. Pact Broker: verify publication before checking the provider

When the provider verifier fetches Pacts from a Broker, the consumer build must publish the Pact successfully. A consumer test PASS without publishing leaves the provider with no new contract to download.

Verification steps:
1. Did consumer Pact tests run and generate the Pact?
2. Does the consumer build have a publish Pact step?
3. Is the Broker URL in the publisher right?
4. Do credentials have publish permissions?
5. Do publish logs confirm consumer/provider/version?
6. Does Pact Broker store the corresponding Pact?
7. Does the provider verifier query the exact same Broker instance?

### 7.1. Consumer version and branch metadata

Pact Broker stores Pacts attached to consumer versions, and workflows may attach branches/tags. If publishing omits version or branch metadata, provider selectors filtering by branch/deployed/released may fail to select that Pact.

The version should be a traceable build/commit identifier, not an arbitrary string changing every time. Branch names must also be standardized between the consumer publisher and provider selectors.

### 7.2. Publishing Pacts from the consumer build

Some Pact JVM setups publish via a Gradle/Maven plugin or dedicated task. Illustrative summary of information to configure:

```text
Pact Broker URL
Consumer application version
Consumer branch
Authentication / token
Pact file source directory
Publish task wired after consumer Pact tests
```

Property names and task names vary across Pact JVM plugin versions. Do not copy an old Gradle configuration into a new plugin without consulting that version's docs. The critical point is that the publish task receives the generated Pact files and attaches the right consumer version/branch.

### 7.3. Unreachable Broker vs. no Pacts

Distinguish:
- DNS/TLS/connection timeout: the verifier cannot reach the Broker.
- 401: missing/invalid credentials.
- 403: authenticated yet lacks permissions.
- 404: wrong URL/path or nonexistent resource; check endpoint and API route.
- HTTP succeeds yet selected Pact list is empty: query worked yet selection found no matching Pacts.

Do not handle connection errors by switching the verifier to an old local folder without noting the contract source changed. Silent fallbacks can cause the provider to verify a stale Pact.

## 8. Consumer version selectors can exclude Pacts

Pact Broker can store many Pact versions for a provider. Provider verification usually uses selectors to choose which consumer versions to verify. If selectors are too narrow or metadata is inconsistent, the verifier may find no Pacts.

Common selection policies:
- Latest Pact per consumer.
- Pacts of consumer branches under active development.
- Pacts of consumer versions currently deployed/released in environments.
- Pacts from a specific branch.
- Pacts by tag or migration policy.
- Pending/WIP Pacts per configuration to support newly developing contracts.

Exact selector names/APIs depend on the Pact JVM and Broker versions. Verify the selectors are serialized/sent properly to the Broker.

### 8.1. Branch mismatch

Example:
- Consumer publishes a Pact on branch `feature/new-checkout`.
- Provider verifier only selects branch `main`.
- The new Pact exists on the Broker yet is excluded from selection.

How to fix:
- Verify the branch attached by the consumer publisher to the Pact version.
- Verify the provider's branch selectors.
- If you want to verify feature branches, add the appropriate selector.
- Do not broaden to "fetch all Pacts from all branches" if the pipeline cannot handle noise/duplicate versions.

### 8.2. Deployed/released selectors

A provider release gate often needs to check consumer versions currently deployed or released in an environment. If consumer deployment records have not been published, deployment-based selectors may find no Pacts. Check deployment metadata and the queried environment; do not blindly substitute `latest` since `latest` may not be deployed yet.

### 8.3. Pending and WIP Pacts

Pending/WIP can help the provider become aware of newly developing Pacts and handle verification failures according to policy. They do not replace ensuring Pacts are selected. If zero Pacts are retrieved, enabling pending cannot conjure up nonexistent interactions.

## 9. Consumer/provider selection and provider version

The provider verifier also needs to know which provider version is being verified. This version ties verification results to the actual build and supports compatibility/deployment decisions.

Check:
- Is the provider version passed to the verifier the current commit/build?
- Is provider branch metadata declared?
- Do Broker selectors require a matching provider branch?
- Are verification results published after tests run?
- Does the provider test use the right Broker URL and provider name?

If the provider version is missing or wrong, Pacts might load yet evidence attaches to the wrong identity. That is a provenance error, distinct from a missing Pact.

### 9.1. Do not use a placeholder version

Using `0.0.0` or a constant version across all provider builds prevents the Broker from distinguishing builds. Use a build number/commit SHA or the project's versioning strategy. Maintain stability within the same pipeline run.

## 10. JUnit 5 provider verification: confirm the test template ran

A provider test can use `@TestTemplate` and `PactVerificationInvocationContextProvider`. If JUnit Platform does not discover the class/template, the verifier will not run even when Pact files exist.

Example structure:

```java
@Provider("orders-api")
@PactBroker
class OrdersProviderVerificationTest {

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a common conceptual structure for Pact JVM JUnit 5. Check package/imports and extension dependencies for the version in use. With local file sources, the loader annotation may be `@PactFolder`; with Broker sources, use the appropriate Broker loader/configuration.

Test discovery errors:
- Missing JUnit Jupiter engine.
- Test task not using JUnit Platform.
- Test class placed outside the executed source set.
- Class/method excluded by tag/filter.
- Incorrect `@TestTemplate` or extension.
- Pact provider JUnit dependency missing from test runtime.
- Mismatched versions across multiple Pact JVM modules.
- Test disabled or aborted by assumption.

Inspect JUnit XML and test reports. If there are no invocations per interaction, there is no verification evidence yet.

## 11. Distinguishing "no Pact" from "tests did not run"

Track three counts:
1. Number of Pact files/contracts loaded.
2. Number of interactions selected for verification.
3. Number of interaction test invocations actually executed.

Examples:
- 0 Pacts loaded → source/local path/Broker selection.
- 2 Pacts loaded, 0 interactions → empty file, unsupported interaction type, or selection/filter.
- 2 Pacts, 5 interactions, 0 invocations → JUnit/template/engine/test filtering.
- 2 Pacts, 5 interactions, 5 invocations, 1 fail → real provider behavior mismatch or provider state/target issue.

CI should report these counts separately rather than just printing "verification task completed."

## 12. Pact file exists yet the provider receives no interactions

A Pact can contain multiple interactions yet the provider test verifies only a subset due to filters/selection. Causes:
- Consumer version selectors pick a different Pact than the file the developer is viewing.
- Provider name does not match.
- Pact specification/interaction type is unsupported by the verifier version.
- Provider verification config filters interactions by description or source.
- Test task runs a subset of classes/methods.
- Pact file contains HTTP interactions while the verifier is configured for a message provider, or vice versa.
- Provider state/test setup causes the interaction to fail before the request is sent; that is a failure, not zero selection.

Inspect logs for loaded Pacts, selected Pacts, interaction descriptions, and JUnit invocations. Exact log names vary by version, yet evidence must be found for every layer.

### 12.1. HTTP Pact and message Pact

HTTP Pacts have request/response interactions. Message Pacts have message contents and metadata without needing HTTP endpoints. If a provider test uses an HTTP target for a message provider or vice versa, interactions may not process properly. Choose the appropriate verifier module/test harness.

### 12.2. Plugin-based Pact interactions

Pact plugins can extend interaction/transport formats. The verifier needs the corresponding plugin and a compatible version. If a Pact file uses plugin content while the provider verifier lacks or fails to resolve the plugin, the file might load yet interactions fail to execute as expected. Check plugin metadata and verifier logs; do not delete interactions just to avoid errors.

## 13. Corrupted files or incompatible Pact specifications

If a file exists yet loading fails, check:
- JSON syntax and encoding.
- File truncated during artifact upload/download.
- Merge conflict markers or manual edits.
- Pact specification version.
- Interaction structure.
- Matching rules/generators.
- Plugin metadata and plugin version.
- Pact JVM verifier version.

Do not hand-edit JSON by deleting fields/interactions without knowing the source. Prefer regenerating the Pact from consumer tests and publishing a new artifact. A Pact file is a contract artifact; manual edits corrupt evidence and hinder traceability.

### 13.1. Do not create empty files to cure missing Pacts

A minimal JSON file with `consumer`, `provider`, and `interactions: []` cannot prove the provider satisfies consumer behavior. It merely turns a "not found" error into "zero interactions" or another validation error. Restore consumer contract generation/publication instead of creating placeholders.

## 14. Local folder and Broker coexisting: avoid reading the wrong source

A project might support both a local Pact folder and a Broker. If local environments configure `@PactFolder` while CI uses `@PactBroker`, results can diverge:
- Developer verifies the latest Pact in the workspace.
- CI verifies a Pact published from an earlier build.
- Local file has a new branch yet the Broker has not received it.
- Broker has multiple versions while the local folder has only one file.
- Different annotations/profiles between local and CI.

Log the exact source used in every run. Do not fall back to local files when the Broker is unavailable without marking the run as using a local source. Verification evidence must record the exact contract source/version.

## 15. Consumer/provider names and version selectors: full example

Suppose:
- Consumer name: `checkout-service`.
- Provider name: `orders-api`.
- Consumer version: `cmt-8f32a1`.
- Consumer branch: `main`.
- Provider version: `pmt-a91d44`.

Pact Broker stores the Pact published from the consumer build. Provider verification needs to:
1. Query provider `orders-api`.
2. Select Pacts from consumer `checkout-service` per selector policy.
3. Read interactions inside the Pact.
4. Send requests or invoke the corresponding message provider.
5. Evaluate responses/messages.
6. Publish verification results attached to provider version `pmt-a91d44`.

If the consumer publishes with provider name `order-service` instead of `orders-api`, querying for `orders-api` may find no Pacts. If the consumer publishes branch `feature/checkout` while the provider selects only `main`, the new Pact may be excluded.

Do not change participant names just to force an old file to match. Establish the canonical identities agreed upon by both repositories.

## 16. Checking the consumer publish pipeline

A consumer pipeline typically needs to:
- Run consumer Pact tests.
- Generate Pact files.
- Publish Pacts to the Broker.
- Attach consumer version.
- Attach branch metadata if using branch selectors.
- Store publish results and artifact links.

If the test task and publish task lack proper dependencies, the pipeline might publish before new files are generated or publish stale files lingering in the output directory.

### 16.1. Avoid publishing stale files

Before publishing, ensure the output directory contains only Pact files from the intended build. Run a clean build or isolate output directories per module/run. If workspaces are reused, old files can be uploaded alongside new Pacts and create ambiguous selections.

### 16.2. Publish results must be checked

Do not just observe a publish task in the pipeline. Verify:
- Broker received the right consumer/provider pair.
- Version/branch are accurate.
- Pact revision/content was stored.
- Publish task was not skipped.
- Authentication and response succeeded.

## 17. Checking the provider verification pipeline

The provider build needs:
- Accurate provider name.
- Accurate Pact source (folder or Broker).
- Consumer selectors matching policy.
- Provider version/branch attached.
- Test framework/engine discovering verification tests.
- Provider target configured.
- Provider states preparing required data.
- Interaction counts recorded.
- Verification results published if required by workflow.

A provider verification run finding zero Pacts can finish without checking the implementation. CI must distinguish "no contracts selected" from "all selected interactions PASSED."

### 17.1. Do not let zero interactions default to PASS

If the project expects at least one consumer Pact for the provider, add guards/checks on selected Pact and interaction counts. If a module genuinely has no consumer contracts in an environment, record that state explicitly per policy; do not label the provider verified.

### 17.2. Publish verification results after tests run

If the provider test ran zero interactions, do not publish results assuming PASS. Verification records must attach to the Pact version/provider version actually tested.

## 18. Logs needed for fast diagnostics

A helpful log answers:

| Question | Data to find |
|---|---|
| What is the Pact source? | Local folder/Broker/plugin |
| Which path was read? | Resolved Pact root/file paths |
| Which Broker was called? | Broker URL/environment |
| Which provider name was queried? | Provider participant |
| Which Pacts were selected? | Consumer/provider pair and version |
| Which selectors were applied? | Branch/tag/deployed/released/latest policy |
| How many Pacts were loaded? | Pact count |
| How many interactions were selected? | Interaction count |
| How many test invocations ran? | JUnit report/count |
| What is the provider target? | Host/port/context or message provider |
| Was the result published? | Verification publish status/provider version |

Do not enable full debug logging in production if logs might expose sensitive payloads. In CI tests, use appropriate logging and redact tokens/PII.

## 19. Error and remediation matrix

| Symptom | Possible cause | First check |
|---|---|---|
| Local folder does not exist | Wrong relative path/working directory | Print working directory and Pact folder |
| Folder is empty | Consumer tests did not generate Pacts | Consumer test report/output directory |
| JSON file fails to parse | Corrupted file/unsupported spec | JSON/spec/plugin version |
| Broker connection timeout | Network/DNS/TLS | Broker URL and runner connectivity |
| Broker 401/403 | Credentials/permissions | Token, user role, read permission |
| Broker returns 0 Pacts | Not published or wrong provider name | Pact list/provider identity |
| Pact exists yet selector skips it | Branch/version/deployment selector | Consumer metadata and selector policy |
| Pact has empty interactions | Consumer Pact recorded no behavior | Consumer test definition/execution |
| Pact has HTTP interactions yet verifier is message-only | Wrong verifier type | HTTP/message provider setup |
| JUnit shows zero interaction invocations | Engine/template/filter | Test discovery/report |
| Provider name mismatch | Different participant identities | Pact JSON and `@Provider` |
| Consumer branch not selected | Missing/wrong branch metadata | Publisher and Broker selectors |
| Local passes, CI finds no Pacts | Different source/working directory | Compare local/CI config |
| Test green with zero interactions | Overly loose gate | Interaction count guard |
| Pact loads yet plugin interaction fails | Missing plugin/version mismatch | Plugin metadata/runtime |

## 20. Troubleshooting runbooks by scenario

### A. Local Pact file not found

1. Confirm whether the test uses `@PactFolder` or another loader.
2. Print working directory and resolved folder.
3. Confirm the consumer build generated Pacts.
4. Check file names, extensions, and JSON.
5. Verify `consumer.name`/`provider.name`.
6. Run the provider test with the right folder and verify loaded Pact count.
7. If CI uses a Broker, do not switch sources without documenting it.

### B. Pact Broker has no Pacts

1. Confirm consumer Pact tests ran.
2. Confirm Pact files were generated.
3. Confirm publish task ran and succeeded.
4. Check Broker URL, credentials, and publish/read permissions.
5. Check consumer version/branch metadata.
6. Query the exact provider name.
7. Check Pact pairs and versions in the Broker.
8. Re-run provider selectors and confirm selected Pact count.

### C. Pact exists yet has no interactions

1. Inspect `interactions` in Pact JSON.
2. Determine HTTP vs. message Pact.
3. Confirm consumer tests exercised the interactions.
4. Check whether the Pact file was truncated/has merge conflicts.
5. Regenerate the Pact from consumer tests rather than creating empty JSON.
6. Publish a new Pact version and trace the revision.

### D. Interactions exist yet provider tests do not run

1. Verify JUnit Jupiter/runner dependencies.
2. Check `@TestTemplate` and Pact extension.
3. Check test source sets/filters/tags.
4. Inspect JUnit XML and interaction invocation counts.
5. Check provider target/base class.
6. Confirm test results are recorded and published under the right version.

### E. Interactions exist yet provider verification fails

This is no longer "Pact not found." Check:
- Request/response or message payload.
- Provider state.
- Test database/fixtures.
- Matching rules.
- Security/tenant setup.
- Provider target/context path.
- Serializers/deserializers.

Do not narrow selectors or delete interactions to turn a failure into zero tests.

## 21. Classification exercise

### Scenario A — Empty local folder

Provider test uses `@PactFolder("pacts")`. The folder exists yet contains no JSON files.

**Conclusion:** local source lacks Pact files. Check the consumer build, output directory, and artifact handoff; do not create placeholder files.

### Scenario B — File exists yet provider name differs

Pact JSON states provider `orders-api`, while the test annotation declares `order-service`.

**Conclusion:** participant identity mismatch. Standardize the canonical provider name and query again.

### Scenario C — Broker has Pact yet branch is not selected

Consumer published Pact from branch `feature/new-flow`, while provider selectors only pick branch `main`.

**Conclusion:** the Pact exists yet the selection policy excludes it. Check branch metadata and add selectors aligned with the run's purpose.

### Scenario D — Pact has `interactions: []`

JSON is readable and consumer/provider names are right, yet there are zero interactions.

**Conclusion:** the file contains no behavior to verify. Investigate consumer Pact tests/generation and publish a new artifact.

### Scenario E — JUnit report has zero tests

Broker query returns a Pact with three interactions, yet the JUnit report shows 0 invocations.

**Conclusion:** test discovery/template/engine/filter issue. No provider verification evidence exists yet.

### Scenario F — Broker unavailable yet stale local Pact exists

Developer runs locally against a folder and PASSES; CI uses Broker and hits a network error.

**Conclusion:** the two runs use different sources. Do not treat local PASS as proof CI verified the Pact version selected on the Broker.

### Scenario G — Consumer publishes without attaching branch

Provider selectors require a matching branch; Pact Broker has the Pact version yet lacks matching branch metadata.

**Conclusion:** fix consumer publish metadata or selection policy per release process; do not change the provider name to match a different Pact.

### Scenario H — Message Pact executed with HTTP verifier

The Pact contains message contents/metadata, while the provider test configures an HTTP target and has no request interactions.

**Conclusion:** pick the appropriate message provider verification harness. Do not artificially convert a message Pact into an HTTP Pact.

## 22. Checklist before concluding the provider was verified

- [ ] Identified Pact source: local folder or Pact Broker.
- [ ] If local, folder exists and holds Pact files at the exact path.
- [ ] Consumer build generated Pacts from executed tests.
- [ ] Pact JSON parses cleanly and specification is supported by the verifier.
- [ ] `consumer.name` and `provider.name` match canonical identities.
- [ ] `interactions` is non-empty and uses the right interaction type.
- [ ] If using Broker, consumer published the Pact successfully.
- [ ] Broker URL, credentials, and permissions are valid.
- [ ] Consumer version/branch metadata is attached.
- [ ] Provider selectors pick the right consumer versions/branches.
- [ ] Provider version/branch is attached to the build under verification.
- [ ] Provider JUnit test template is discovered.
- [ ] Loaded Pact count and selected interaction count are recorded.
- [ ] Actual invocation count aligns with interaction count.
- [ ] Provider target/base class/message harness is right.
- [ ] Provider states and test data are prepared.
- [ ] No tests are unintentionally skipped/filtered.
- [ ] Zero Pacts/zero interactions are classified explicitly, not defaulted to PASS.
- [ ] Verification results publish only after interactions run and pass.
- [ ] Evidence attaches to the right Pact revision and provider build.
- [ ] No empty files or stale Pact fallbacks used to mask errors.
- [ ] Pact Broker is not confused with Kafka/RabbitMQ or an SCC stub repository.

## Conclusion

"Pact file not found" is usually a data-source issue: local path, consumer generation, publication, Broker URL/credentials, or artifact handoff. "No interactions to verify" is usually a selection/content issue: consumer-provider identity, branch/version selectors, empty Pacts, mismatched interaction types, or test filtering/discovery. A provider test that runs zero interactions cannot be considered a provider verification PASS.

With Pact JVM and Java/Spring, track three numbers: **Pacts loaded, interactions selected, and test invocations actually executed**. Cross-check the local folder or Pact Broker source, verify participant names, consumer version/branch, provider version, test engine, and reports. Record verification only when the exact Pact revision was selected, all required interactions actually executed, and results attach to the corresponding provider build. This keeps CI/CD transparent, prevents zero-test false greens, and helps teams separate contract publication errors from implementation defects.
