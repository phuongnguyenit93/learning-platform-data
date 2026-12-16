# Local Verification Succeeds Yet Publishing Results Fails

A confusing situation in contract testing occurs when provider verification passes on a developer's machine or in CI, yet Pact Broker does not record the verification result. Logs may show all interactions PASSING while the publish step fails with a connection, authentication, or metadata error. In that state, **the provider may have met the contract during that run, yet the Broker has no corresponding verification evidence**.

These are two distinct steps:

1. **Verify:** fetch Pacts, start or call the provider, run each interaction, and compare requests/responses or messages against the contract.
2. **Publish verification result:** send the verified result to Pact Broker, attached to the exact provider version and Pact/consumer version.

If the second step fails, do not treat the local result as shared team evidence or usable in compatibility gates. This lesson belongs to the **Troubleshooting** chapter of the practical Java/Spring contract testing module with Pact, Pact Broker, and Spring Cloud Contract. It focuses on separating verification errors from publication errors, checking provider identity/version, Broker URL, credentials, TLS/network, JUnit/Maven/Gradle configuration, reading logs, and recovering safely in CI/CD.

## 1. Understand the two states: verification and publication

The provider verification flow can be visualized as:

```mermaid
flowchart TD
    A[Provider verification starts]
    B[Load Pact interactions]
    C[Prepare provider state]
    D[Call provider and compare interactions]
    E{All interactions pass?}
    F[Build verification result]
    G[Publish result to Pact Broker]
    H{Broker accepts result?}
    I[Verification PASS and result recorded]
    J[Verification FAIL]
    K[Local verification PASS, publication FAIL]
    A --> B --> C --> D --> E
    E -->|No| J
    E -->|Yes| F --> G --> H
    H -->|Yes| I
    H -->|No| K
```

The bottom branch has a specific meaning: the test runner compared interactions successfully in the current environment, yet the Broker did not confirm storing the verification result. The Broker may never have received the request, rejected the request, or received it while the client missed the response due to a network error. You must verify storage status before concluding.

| Local verify | Publish result | Meaning |
|---|---|---|
| PASS | PASS | Interactions passed and Broker recorded the verification result |
| PASS | FAIL | Local evidence exists, Broker evidence is unconfirmed |
| FAIL | Not run/FAIL | Provider failed one or more interactions |
| Not run | Stale PASS | Broker may show results from an earlier build; does not represent current code |

**Never infer successful publication merely from a line saying "all pact tests passed."** Look for logs confirming publication and verify the result inside the Broker under the exact provider version/Pact pair.

## 2. Distinguishing publishing Pacts from publishing verification results

The two operations differ in data direction and purpose:

| Operation | Typical actor | Data sent | Purpose |
|---|---|---|---|
| Publish Pact | Consumer build | Consumer Pact file | Upload consumer-generated contract to Broker |
| Publish verification result | Provider verification build | Provider verification outcome against Pact | Record whether provider version meets or fails the Pact |
| Record deployment/release | Deployment pipeline | Participant version and environment | Inform Broker which version is deployed/released |

The `pact-broker publish` command is typically used to publish consumer-generated Pact files. It **does not replace** the provider verifier publishing verification results. Provider verification in Pact JVM can publish results via verifier configuration, such as enabling `pact.verifier.publishResults` and supplying the provider version.

Similarly, publishing a stub artifact from Spring Cloud Contract or running generated SCC provider tests does not automatically create Pact verification results in Pact Broker. Both ecosystems can coexist in one module, yet their evidence and artifacts must be kept distinct.

## 3. Symptoms and error scope

Common signs:

- JUnit reports all provider verification invocations PASSED.
- Logs show publication starting, followed by HTTP 401/403, 404, timeout, or TLS errors.
- Build process exits non-zero after test assertions already PASSED.
- Pact Broker does not display a new verification result for the provider version just run.
- `can-i-deploy` still reports missing verification results or uses stale results.
- Developer laptops publish fine, yet CI runners fail to publish.
- Some Pact results published while others are missing because the job aborted midway.

Before editing configuration, record four facts: provider name, provider version, Pact/consumer version, and Broker URL. Missing any of these makes it easy to inspect an old result or the wrong provider.

## 4. Checking provider name and provider version

The Broker attaches verification results to participants and versions. A local run can PASS while publication lacks enough metadata for the Broker to know which version owns the result.

Example:

```text
Provider name:    inventory-service
Provider version: 4f83a21... (immutable commit/build identity)
Consumer name:    checkout-app
Consumer version: b12c7d9...
Broker:           https://pact.example.com
```

Common configuration errors:

- Provider name in tests differs from the participant name used in Pact/Broker.
- Provider version is left blank.
- Using fixed strings like `local`, `dev`, or `latest` across every build.
- Accidentally using a module's Maven artifact version rather than the version of the provider artifact actually verified.
- Two different builds publish results under the same provider version.
- Branch metadata placed in the version or tag field by mistake.

### Use immutable versions

The provider version should uniquely identify the exact artifact/commit verified—typically a commit SHA or non-reusable build identity. Never use a shared `SNAPSHOT` across commits when builds change contents under the same version. The Broker needs to distinguish which provider implementation produced each verification result.

If the build verifies a packaged artifact, tie the provider version to that exact artifact. If verifying a source checkout, ensure the recorded commit matches the source actually tested.

### Branch and build URL are supplementary metadata

Provider branch helps the Broker know which branch a version belongs to when applying branch-aware selectors. Build URL lets developers jump straight to the job that produced the result. They do not replace provider version. Branch configuration must reflect the build's true branch; never assign one constant value across all branches.

Some Pact JVM versions have dedicated properties for provider branch, provider build URL, and provider version. Check the exact property names for your library version; do not confuse branches with legacy tags or application versions.

## 5. Enabling verification result publication in Pact JVM

In Pact JVM, the provider verifier must be configured to publish results. A common setup uses system properties:

```properties
pact.verifier.publishResults=true
pact.provider.version=4f83a21
pact.provider.branch=main
pact.provider.buildUrl=https://ci.example.com/job/inventory/482
pactbroker.url=https://pact.example.com
```

These properties illustrate common configuration names in Pact JVM. Exact property transmission and metadata support vary by version and verifier setup (JUnit 4/5, Spring integration, Maven/Gradle plugins). The critical step is confirming the verifier process actually receives `publishResults=true`, provider version, and Broker URL at test runtime.

If result publishing is not enabled, provider verification can run purely locally and send nothing to the Broker. That is an especially deceptive case because tests are green yet the Broker has zero new records.

### JUnit 5 provider test

A test class might look like:

```java
@Provider("inventory-service")
@PactBroker
@ExtendWith(PactVerificationInvocationContextProvider.class)
class InventoryProviderPactTest {

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @TestTemplate
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-42 has sufficient stock")
    void stockExists() {
        fixture.prepareStock("SKU-42", 5);
    }
}
```

This is an illustrative skeleton; imports, targets, state handlers, and Pact Broker configuration must match your project's Pact JVM version. `@Provider` identifies the provider under verification; `@PactBroker` indicates Pacts come from the Broker; the verification context executes each interaction. Simply having these annotations does not prove result publication is enabled.

## 6. Passing configuration via Maven Surefire

When provider tests run via Maven Surefire, system properties must reach the forked test JVM. Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <systemPropertyVariables>
            <pact.verifier.publishResults>true</pact.verifier.publishResults>
            <pact.provider.version>${env.GIT_COMMIT}</pact.provider.version>
            <pact.provider.branch>${env.GIT_BRANCH}</pact.provider.branch>
            <pact.provider.buildUrl>${env.BUILD_URL}</pact.provider.buildUrl>
            <pactbroker.url>${env.PACT_BROKER_URL}</pactbroker.url>
        </systemPropertyVariables>
    </configuration>
</plugin>
```

This is a Maven example; confirm CI supplies the environment variables, Maven interpolates values properly, and Surefire actually forwards properties to the forked test JVM. Never put tokens directly in `pom.xml`. Credentials can come from secret environment variables or corresponding Pact Broker auth mechanisms.

A common pitfall is setting properties in `MAVEN_OPTS` of the Maven runner shell without the Surefire test fork inheriting them as expected, or placing configuration in a Maven profile not active in CI. Verify properties at test runtime by logging non-sensitive values (provider version, branch, Broker host) and confirming the publish flag is enabled; never log tokens.

## 7. Passing configuration via Gradle

In Gradle, pass system properties into the test task:

```groovy
tasks.withType(Test).configureEach {
    systemProperty "pact.verifier.publishResults", "true"
    systemProperty "pact.provider.version",
        System.getenv("GIT_COMMIT") ?: "local"
    systemProperty "pact.provider.branch",
        System.getenv("GIT_BRANCH") ?: "local"
    systemProperty "pact.provider.buildUrl",
        System.getenv("BUILD_URL") ?: ""
    systemProperty "pactbroker.url",
        System.getenv("PACT_BROKER_URL") ?: ""
}
```

This illustrates Groovy Gradle DSL configuration; Kotlin DSL syntax differs. In release/CI jobs, do not fall back to `"local"` if `GIT_COMMIT` is missing: fail fast or retrieve the commit SHA from the CI environment officially. Fallback strings belong only to non-publishing local verification.

Do not assume every `Test` task should publish. If the build separates unit tests, integration tests, and provider Pact tests, only the provider verification task should publish results. Configure a dedicated task or filter so an unrelated test suite never publishes misleading metadata.

## 8. Checking the Broker URL and verified Pact source

The provider verifier can fetch Pacts from a Broker or from a local folder/file. These two sources do not carry identical metadata:

| Pact source | What to verify |
|---|---|
| Pact Broker | Broker URL, provider/consumer selectors, Pact read credentials, and selected consumer version |
| Local Pact file | Right file, right participant names, and linkage to a published Pact/version if sending results back to Broker |

If running with `@PactBroker` or Broker source configuration, verify the URL points to the right Broker instance/environment. If running with `@PactFolder` or local Pact files, do not assume reading a local file means the Broker knows that exact Pact version. Verification results must link to a published contract; verify the Broker holds that Pact and the verifier has enough metadata to record the result.

### Wrong URL or path rewritten by reverse proxy

A Broker may be exposed behind a reverse proxy with a base path. Common issues:

- Using the UI URL instead of the Broker API base URL.
- Pointing at the staging Broker when CI uses production contracts.
- Missing base path due to reverse proxy routing.
- DNS resolving to a different instance than viewed in a browser.
- TLS termination/certificate differences between local and CI.

Log host, scheme, and base path (without credentials) from the exact test JVM. Compare against your team's Broker URL and read HTTP response bodies to tell whether errors come from the Broker, proxy, or gateway.

## 9. Credentials and write permissions for verification results

Reading Pacts from the Broker and writing verification results can require different permissions. Consumer/provider runners usually need:

- Read access to selected Pacts for verification.
- Write access to publish verification results for the corresponding provider participant.
- Potentially read access to participant/version metadata depending on workflow.

A read-only token can download Pacts and execute verification cleanly, yet get rejected when posting results. That is the classic root cause of **local verification PASS, publication 401/403**.

### Checking by HTTP status

| HTTP response | Investigation direction |
|---|---|
| 401 Unauthorized | Token missing, invalid, expired, not passed to test JVM, or wrong auth scheme |
| 403 Forbidden | Valid token yet lacks publish/write permission for that participant or endpoint |
| 404 Not Found | Wrong Broker URL/base path, nonexistent Pacticipant/Pact version, or wrong proxy route |
| 400 Bad Request | Invalid payload/metadata; inspect response body and provider/consumer versions |
| 5xx | Broker, proxy, or server-side dependency issue |
| Timeout/no response | Network, DNS, firewall, proxy, or overloaded Broker; unknown if server saved the result |

Do not infer solely from the status code when a proxy may return its own errors. Inspect response bodies and correlation/request IDs if supplied by the Broker.

### Least-privilege permissions

Tokens used in provider verification CI should only carry permissions required to read Pacts and publish verification results for the appropriate participant/repository. Do not use a broad admin token when a pipeline only writes verification outcomes. Store tokens in the CI secret store, pass them via protected environment/system properties, and never print them to logs.

Example common property name in Pact JVM:

```properties
pactbroker.auth.token=REDACTED_TOKEN_FROM_SECRET_STORE
```

Some setups use username/password or another auth mechanism; exact configuration depends on Broker and Pact JVM versions. If the token does not reach the test fork, setting a secret in the shell environment alone may not suffice; check how the build task forwards properties.

## 10. TLS, proxies, and networking: local vs. CI

A developer laptop may trust internal certificates, connect via VPN, or pick up system proxy settings; a CI runner may not. Provider verification might still run against cached/local Pacts while the publish request fails connecting to the Broker.

Check:

1. Does the Broker hostname resolve via DNS from the runner?
2. Does the runner have routing/egress to the Broker port?
3. Do firewall/network policies allow outbound HTTPS?
4. Does the Java test process trust the Broker's CA/certificate chain?
5. Are proxy settings forwarded to the forked JVM?
6. Does a reverse proxy enforce body size limits or timeouts on API requests?
7. Are Broker health and server dependencies stable at publication time?

A `PKIX path building failed` error typically points to the Java trust chain, not a Pact mismatch. `UnknownHostException` points to DNS; `Connect timed out` points to network routing/firewalls or an unresponsive server; HTTP 502/503 can originate from a proxy/gateway.

Never disable TLS verification just to turn the pipeline green. Install the right CA into the runner's trust store or configure networking per organizational policy. Never commit certificates, private keys, or tokens into repositories.

## 11. Verify provider version and branch metadata reach the right JVM

A common bug is defining properties in Maven/Gradle config without the test process receiving them. Inspect values inside the exact JVM running Pact provider verification:

```text
provider.name    = inventory-service
provider.version = <commit-sha>
provider.branch  = <actual-branch>
broker.host      = pact.example.com
publish.enabled  = true
build.url        = <CI-job-url>
```

These example fields are non-sensitive metadata; never print tokens or passwords. If provider version shows up blank or `local`, fix CI variable wiring before publishing.

### Branch names can differ across CI providers

Some CI systems expose branch variables as `GIT_BRANCH`, others as `BRANCH_NAME`, `CI_COMMIT_REF_NAME`, or equivalents. Pull request builds may expose special branch refs or merge refs. Map to the true branch name per CI provider and keep the commit SHA as version identity.

Never use the branch string as the provider version when multiple commits on the same branch may be verified. Branch metadata lets the Broker select versions by branch; version must identify one specific build.

## 12. Confirm the corresponding Pact exists in the Broker

If the provider verifier fetches Pacts from a Broker, check:

- Is the consumer participant name accurate?
- Did the consumer version publish the Pact?
- Does the Pact belong to the provider participant under verification?
- Does the Pact version/content in the Broker match the local interaction that PASSED?
- Is the published provider version the current commit/artifact?

A common trap: a developer runs locally against a new Pact file in the workspace while the consumer build has not published that file to the Broker yet. Local PASS only proves the provider meets the local file. It does not prove the Broker holds that Pact version or can link results to the right contract revision.

If the Broker holds an older Pact, provider verification may pull older interactions and publish PASS against an unintended consumer version. Check version/branch selectors and publication timestamps—not just consumer/provider names.

## 13. Distinguishing failed publication from saved result with client timeout

A network timeout after sending the request leaves an ambiguous state:

1. Provider verifier sends the verification result.
2. Broker may already have received and saved the result.
3. The response gets lost or times out in transit.
4. Client reports publication failed even though the Broker recorded it.

Therefore, **do not immediately retry blindly**. First:

- Open the Broker and look up the exact provider version and Pact/consumer version.
- Check the result timestamp and build URL.
- Confirm the result belongs to the current run rather than an earlier build reusing the same version.
- If no result exists, inspect Broker/server logs or request IDs if available.
- Once status is confirmed, rerun publication/verification per team procedure.

Immutable provider versions and build URLs prevent confusing results across builds. When two builds share one version string, telling old results from new becomes hard and destroys traceability.

### Avoid rerunning the entire suite when only publication recovery is needed

Some workflows support re-publishing results from a verification run, while others require rerunning the verifier to submit a valid request. Never craft synthetic JSON results or call internal APIs with guessed payloads. Use the official Pact JVM/CI mechanism; if rerunning verification, use the exact same provider artifact/version and Pact set.

## 14. Tool-specific causes in JUnit/Maven/Gradle

| Setup | Issue | Remedy |
|---|---|---|
| JUnit 5 | `@PactBroker` downloads Pacts yet publishing is disabled | Check verifier publish flag and provider version |
| JUnit 4 | Rules/runners use separate configuration | Check how properties are read by that exact runner |
| Maven Surefire | Properties set on Maven JVM do not reach forked test JVM | Pass via `systemPropertyVariables` or appropriate fork settings |
| Maven Failsafe | Provider tests run in `integration-test` phase yet config sits only on Surefire | Configure the plugin/task actually running integration tests |
| Gradle | Properties applied only to `test` while provider tests use a custom task | Configure the corresponding custom `Test` task |
| Multi-module Maven | Provider module misses root env/properties | Inspect effective configuration of the test-running module |
| CI matrix | Each shard publishes the same provider version for different Pact subsets | Use consistent version and ensure complete results without conflict |
| Parallel tests | Multiple processes publish the same provider version | Prevent ambiguous overwrites; coordinate jobs or bind version identity to artifact |

Do not assume `mvn test` and `mvn verify` always run the same provider test task. Inspect phases/lifecycles and reports of the specific plugin. Likewise, custom Gradle tasks may not automatically inherit system properties from the `test` task.

## 15. Logs to retain and how to read them

To separate verification from publication, CI logs should show:

```text
[provider] name=inventory-service
[provider] version=4f83a21
[provider] branch=main
[pact] source=broker
[pact] consumer=checkout-app
[pact] consumerVersion=b12c7d9
[verify] interactions=12 passed=12 failed=0
[publish] enabled=true
[publish] broker=https://pact.example.com
[publish] response=...
```

This is an illustrative target format, not literal tool output. Never log tokens, passwords, private headers, or sensitive payloads. Response status/bodies can expose system details; keep logging aligned with security policies.

### Classifying log lines

- No publish line: verifier may not have publishing enabled or the test runner skipped publication.
- Publish skipped: inspect publish flag, missing provider version, or local-mode settings.
- Publish started then 401/403: check credentials/permissions.
- Publish started then timeout: inspect network and Broker state before retrying.
- Publish succeeded yet absent in Broker UI: check filters/version/branch, refresh, or query the exact participant; do not immediately conclude upload loss.
- Build red after publish: inspect separate assertions and lifecycle; another test task may have failed after the result was recorded.

## 16. Checking verification results in the Broker

After the verifier reports successful publication, inspect the Broker by the exact tuple:

- Provider participant: matching provider name.
- Provider version: matching commit/build just verified.
- Consumer participant: matching consumer whose Pact was checked.
- Consumer version/Pact revision: matching selected contract.
- Verification status: PASS or FAIL matching the run.
- Build URL/branch metadata: pointing to the current job and branch if configured.

Do not search solely by provider name. A provider can have many versions, consumers, and Pact revisions. The Broker UI may filter by branch/environment; viewing the wrong filter can hide newly recorded results.

### A new result does not mean deployment was recorded

Verification results and deployment records are two separate metadata types. Publishing a verification result only tells the Broker that a provider version verified a given Pact. For `can-i-deploy` to evaluate environment readiness, deployment pipelines must also record deployed/released versions per organizational workflow.

If the Broker shows a verification result yet compatibility gates still fail, check:

1. Is the provider version recorded in the environment the one just verified?
2. Does the deployed consumer version have the corresponding Pact?
3. Do branch selectors pick the right consumer/provider versions?
4. Is there a newer unverified Pact?
5. Were deployment/release records updated cleanly after deployment?

Do not fix missing deployment metadata by re-publishing the same verification result.

## 17. Partial publication when a provider verifies multiple Pacts

A provider may verify Pacts from multiple consumers. If a job aborts or one publish request fails after some interactions finish, the Broker may hold only partial results.

Example:

| Consumer | Verified Pact | Local result | Broker result |
|---|---|---|---|
| `checkout-app` | Pact A | PASS | PASS recorded |
| `warehouse-app` | Pact B | PASS | Missing result |
| `returns-app` | Pact C | PASS | Publish timed out |

Do not assume full provider evidence exists merely because one consumer result appeared. Cross-check the full list of Pacts selected by the provider verifier against verification results stored in the Broker.

### Controlled sharding

If provider verification is split across multiple CI jobs:

- Every job must record the exact set of Pacts/consumer versions it verifies.
- Provider version must identify the exact artifact tested; never share one version across different artifacts.
- Do not let shards publish conflicting metadata competitively.
- Release gates must await all required shards and confirm zero Pacts were missed.
- When retrying a shard, use the original provider artifact and Pact subset.

If multiple shards verify the exact same provider artifact/version across disjoint Pact subsets, they can share the provider version when it truly denotes one unique artifact identity; however, coordinate jobs so the Broker gets complete results without cross-build confusion. Attach distinct build URLs per job if metadata supports it.

## 18. Never turn publication errors into false PASSES

A dangerous anti-pattern is catching publication exceptions and logging only a warning so the build stays green:

```java
try {
    publishVerificationResult();
} catch (Exception ex) {
    log.warn("Could not publish verification result", ex);
    // Build continues as if Broker had recorded PASS.
}
```

If pipelines rely on the Broker as the source of compatibility evidence, this destroys the guarantee: local verification PASSED yet the Broker knows nothing about it. Consumer/provider teams may proceed to deploy based on stale or missing data.

Track two separate statuses:

- **Verification result:** PASS/FAIL across interactions.
- **Publication result:** PUBLISHED/FAILED/UNKNOWN.

Release gates must require successful publication or an independent check confirming the Broker holds the exact record. If publication is intentionally omitted for exploratory local runs, mark those runs local-only and never use them to authorize deployments.

Never alter Pacts or change provider versions to work around publish errors. Fix the endpoint, credentials, metadata, or network; if contract verification genuinely fails, handle the mismatch in its proper flow.

## 19. Recovery workflow from local PASS, Broker publish FAIL

```mermaid
flowchart TD
    A[Local provider verification PASS]
    B[Check publish flag and test task]
    C{Publish enabled in test JVM?}
    D[Set verifier publish configuration]
    E[Check provider name/version and Broker URL]
    F[Check Pact source/version in Broker]
    G[Check token permission and TLS/network]
    H[Retry or rerun using same artifact/version]
    I[Verify result appears in Broker]
    J[Allow compatibility gate to evaluate]
    A --> B --> C
    C -->|No| D --> E
    C -->|Yes| E
    E --> F --> G --> H --> I --> J
```

Operational steps:

1. Save local verification logs and provider artifact identity.
2. Confirm the publish flag is enabled inside the exact JVM running provider tests.
3. Confirm provider name/version, branch, build URL, and Broker URL.
4. Verify the Pact is published and the provider verifier selected the right Pact version.
5. Verify credentials hold result-publishing permissions and tokens reach the test process.
6. Check DNS/TLS/proxy/firewall connectivity from the CI runner.
7. On request timeout, inspect the Broker before retrying to avoid duplicating or misattributing saved results.
8. If missing, rerun the official verifier mechanism with the exact same artifact/version/Pact set.
9. Confirm the new result appears in the Broker under the exact participant/version pair.
10. Only then let compatibility/deployment gates evaluate the candidate.

### Recording recovery evidence

A minimal incident record should contain:

```text
Provider: inventory-service
Provider version: 4f83a21
Consumer/Pact: checkout-app / b12c7d9
Local verification: PASS
Publication attempt: HTTP 403
Cause: CI token lacked verification-result write permission
Correction: read + verification publish scope granted to CI identity
Broker confirmation: result visible for the expected pair
```

This is an illustrative template. Never store tokens or response bodies containing secrets in incident records.

## 20. Distinguishing Pact Broker errors from Spring Cloud Contract publication

This module practices both Pact/Pact Broker and Spring Cloud Contract. Identify which result type you are trying to publish:

| Outcome | Publication destination | Evidence produced |
|---|---|---|
| Consumer Pact | Pact Broker | Consumer contract file and consumer version |
| Pact provider verification result | Pact Broker | Provider verification outcome for Pact/version pair |
| Spring Cloud Contract stub artifact | Maven-compatible artifact repository | Stub JAR/mappings with coordinates/classifier |
| Spring Cloud Contract generated provider test result | Provider CI build/test reporting | Test report from generated tests |

If SCC generated provider tests PASS yet uploading the stub JAR to Nexus/Artifactory fails, that is an artifact publication error, not a Pact Broker verification result failure. Conversely, if Pact JVM provider verification PASSES yet `pact.verifier.publishResults` is disabled or the Broker rejects the request, that is a Pact verification-result publication error.

Both errors can share underlying infrastructure causes (credentials, TLS, networking), yet endpoints, artifacts, and metadata differ. Diagnose the right destination system before fixing.

## 21. Checklist before closing the incident

- [ ] Distinguished local verification PASS from Broker publication PASS.
- [ ] Confirmed `pact.verifier.publishResults` is enabled inside the right test JVM.
- [ ] Provider name matches the participant in the Broker.
- [ ] Provider version is an immutable identity of the artifact/commit actually tested.
- [ ] Branch/build URL metadata reflects the actual build if used.
- [ ] Broker URL/base path points to the right instance and API endpoint.
- [ ] Pact source and consumer/Pact version are selected accurately.
- [ ] CI token has permissions to read Pacts and publish verification results.
- [ ] Token reaches the test fork and never appears in logs.
- [ ] TLS trust, DNS, proxies, firewalls, and network egress work from the CI runner.
- [ ] Inspected response status/body or request ID when publication failed.
- [ ] On timeouts, inspected the Broker before retrying.
- [ ] Reconciled partial results against the full required Pact set.
- [ ] Broker displays the new result for the exact provider/consumer version pair.
- [ ] Checked deployment records and `can-i-deploy` separately if required by release gates.
- [ ] Did not treat SCC stub artifacts or generated test reports as Pact verification results.
- [ ] CI does not swallow publish errors and mark pipelines PASS when Broker evidence is mandatory.

**Remember:** a provider verification PASS proves interactions ran cleanly during that test run; a publish verification result PASS proves Pact Broker received and bound the outcome to the exact provider version and Pact. When publication fails, check the publish flag, provider identity/version, Pact source, Broker URL, credentials, and network inside the exact test JVM. Verify the result in the Broker before rerunning or opening deployment gates. Keeping these two states separate prevents teams from mistaking green local tests for shared compatibility evidence.
