# Saving Reports, Logs, and Configuration Sufficient to Reproduce Failures

A failed contract test is only useful when the team can identify **which code revision ran, which interaction failed, and what conditions are required to run it again**. A log line saying "Pact verification failed" does not tell you which commit, Pact revision, provider state, Spring profile, or dependency version was used. Once CI finishes and containers are destroyed, missing evidence can make a failure impossible to reproduce.

In Java/Spring with **Pact, Pact Broker, and Spring Cloud Contract**, save an evidence package linking source commit, build ID, application version, toolchain, test configuration, contract artifact, test reports, verifier logs, and test data identity. This package is often called an **evidence bundle**. It enables someone else to triage the failure, locate the exact test, and recreate the conditions in a safe environment.

This lesson explains how to collect reports and logs from Maven/Gradle, record effective configuration, preserve Pact/SCC revisions, capture container and provider state info, upload evidence even when CI fails, protect secrets/PII, and write accurate reproduction instructions. The goal is connecting the chain **source → build → test → contract → verification result → reproduction**.

## 1. What evidence needs to be saved?

| Category | Examples | Question answered |
|---|---|---|
| Source/build identity | Commit SHA, branch, build ID, artifact digest | Which code and artifact ran? |
| Toolchain | JDK, Maven/Gradle, Pact JVM, Spring Boot, SCC plugin | Which tool versions produced the result? |
| Test report | JUnit XML, Surefire/Failsafe, Gradle XML/HTML | Which tests passed, failed, or were skipped? |
| Runtime log | Spring startup, provider state, request/response, stack trace | What happened right before failure? |
| Contract artifact | Pact JSON or SCC contract revision | Which expectations were checked? |
| Verification evidence | Participant versions, interaction, Broker result | Which consumer/provider pair was verified? |
| Configuration | Spring profile, selectors, test mode, feature flags | Under which conditions did tests run? |
| Test data | Synthetic IDs, namespace, random seed, fixed clock | Which data produced the failure scenario? |
| Infrastructure | Container images, DB migrations, broker topology | Which test dependencies ran? |
| Reproduction recipe | Commands, class/method, required env variables | How can someone else re-run it? |

**Test reports, logs, and contract artifacts are three different things.** Reports record test runner outcomes; logs record timestamped events; Pact/SCC contracts record expectations under test. A Pact file does not prove the provider verified it; a report does not explain the environment without a manifest; a console line cannot substitute for results published to the Broker.

## 2. Per-build evidence bundle

Organize evidence by service and build ID, avoiding mixing outputs across runs:

~~~text
evidence/
  order-service/
    build-1842/
      manifest.json
      toolchain/
        java-version.txt
        maven-version.txt
        dependency-summary.txt
      reports/
        surefire/
        failsafe/
      logs/
        provider-test.log
        pact-verifier.log
        testcontainers.log
      contracts/
        pact/
          checkout-service-order-service.json
        scc/
          contract-revision.txt
      config/
        test-profile-sanitized.yml
        selectors-sanitized.json
      infrastructure/
        image-digests.txt
        migration-version.txt
      reproduction/
        README.md
        commands.txt
~~~

This is an illustrative layout. Consumer builds typically archive Pact outputs and consumer test reports; provider builds archive verifier reports, generated test reports, and provider configurations. Create only folders relevant to actual tests run.

### 2.1. Manifest linking evidence pieces

Each bundle should include a manifest holding build identity and relative paths to artifacts:

~~~json
{
  "service": "order-service",
  "buildId": "1842",
  "applicationVersion": "93a4f2d7-full-commit-sha",
  "branch": "main",
  "artifactDigest": "sha256:example-digest",
  "javaVersion": "21",
  "buildTool": "Maven Wrapper",
  "pactJvmVersion": "pinned-project-version",
  "springBootVersion": "pinned-project-version",
  "testProfile": "contract-test",
  "result": "FAILED",
  "failedTest": "OrderProviderPactTest.verify",
  "evidence": {
    "testReport": "reports/surefire/TEST-OrderProviderPactTest.xml",
    "providerLog": "logs/provider-test.log",
    "verifierLog": "logs/pact-verifier.log",
    "pactArtifact": "contracts/pact/checkout-service-order-service.json",
    "reproduction": "reproduction/README.md"
  }
}
~~~

Values are placeholders. Manifests must never contain tokens, passwords, credential-bearing connection strings, or real data. Relative paths allow anyone downloading the bundle into another folder to locate files intact.

### 2.2. Versions must identify the exact build

Record the full commit SHA or immutable build ID, branch separately, and artifact digest if present. Never attach logs to mutable names like `main`, `latest`, or reusable `SNAPSHOT`. If two builds from the same commit use different dependencies or configs, the manifest must distinguish build IDs and artifact digests.

The Pact Broker stores participant versions and verification results. CI manifests supplement job provenance; they do not replace Broker data and do not prove local results were published.

## 3. Saving test reports from Maven and Gradle

Test reports capture test classes/methods, duration, pass/fail/skip counts, and stack traces.

### 3.1. Maven Surefire and Failsafe

Maven Surefire typically writes unit/test-phase reports to:

~~~text
target/surefire-reports/
~~~

Maven Failsafe typically writes integration-test/verify reports to:

~~~text
target/failsafe-reports/
~~~

Paths can differ if the POM configures custom output directories. If Pact provider tests run in Surefire, archive XML and text reports. If integration verification runs in Failsafe, collect that exact folder. Uploading only Surefire drops evidence from failures in Failsafe.

XML helps CI dashboards and querying specific tests; text reports or console output add context. Never save only the summary "Tests run" count; capture **which test failed and the first mismatch**.

### 3.2. Gradle

Gradle typically generates:

~~~text
build/reports/tests/test/
build/test-results/test/
~~~

HTML reports are convenient for human readers; XML feeds CI integrations. If a project has multiple test tasks or source sets, collect reports from the exact task. Never assume all reports reside in the default `test` folder.

### 3.3. Upload reports even when tests fail

If the upload step runs only on job success, the most critical evidence is lost. Skeleton GitHub Actions example:

~~~yaml
- name: Run tests
  run: ./mvnw -B clean verify

- name: Upload test evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: contract-evidence
    path: |
      target/surefire-reports/
      target/failsafe-reports/
      target/pacts/
      logs/
      evidence/
    if-no-files-found: warn
    retention-days: 14
~~~

Adjust paths per project and pin actions per repository policy. `always()` ensures the upload step is evaluated even when tests fail, while the job keeps its failed status so branch protection works. Uploading artifacts is not a way to turn pipelines green.

If a process is killed before flushing logs, reports might not exist. Save console output and runner diagnostics; note explicitly that reports are missing due to timeout/process termination rather than fabricating files.

## 4. Writing investigable logs

Provider verification logs should capture these milestones:

1. Build/test start and application version.
2. Provider participant, Broker source, and chosen selectors; never print tokens.
3. Pact revision and interaction being processed.
4. Provider state start and completion.
5. HTTP target/port or message provider method setup.
6. Redacted request and response status/headers/body.
7. Matching outcome and mismatch path.
8. Whether the verification result was published.
9. Test teardown and resource cleanup.

### 4.1. Using per-build correlation IDs

Important log lines should carry a build ID or test run ID. Requests/responses can carry synthetic correlation IDs linking consumer, provider, and fake dependency logs. Never reuse one fixed ID across concurrent jobs.

Example:

~~~text
2026-12-12T10:15:02Z build=1842 testRun=ct-1842
  provider=order-service version=93a4... branch=main
  interaction="a request for a paid order"
  state="order TEST-ORD-42 is paid"

2026-12-12T10:15:03Z build=1842 testRun=ct-1842
  request.method=GET
  request.path=/v1/orders/TEST-ORD-42
  response.status=200
  response.contentType=application/json

2026-12-12T10:15:03Z build=1842 testRun=ct-1842
  verification=FAILED
  mismatch=$.body.totalCents
  expected=integer
  actual=string
~~~

Log only fields needed to explain the mismatch. Use synthetic fixtures and redaction; never dump raw responses containing real data into CI logs.

### 4.2. Choosing log levels

| Level | Use for | Avoid |
|---|---|---|
| ERROR | Mismatches, exceptions, publish failures | Logging merely "test failed" |
| WARN | Retries, incomplete cleanup, missing config | Noisy unactionable repeats |
| INFO | Build/version, interaction, provider state, summary | Dumping full payloads per request |
| DEBUG | Matcher details, request mapping, dependency diagnostics | Enabling globally all the time |
| TRACE | Deep internal details during controlled investigation | Long retention or unfiltered sharing |

DEBUG/TRACE can be enabled during a controlled rerun. Never enable them by default across all jobs if logs could capture sensitive request headers or bodies.

## 5. Preserving Pact artifacts and verification evidence

When a consumer/provider interaction fails, preserve the exact Pact file used during that verification run. Useful metadata:

- Consumer/provider participants and application versions.
- Pact content revision/version or Broker identifier.
- Consumer branch and provider branch if workflow uses branch metadata.
- Interaction description and provider state.
- Pact Specification version.
- Matching rules and relevant plugin/content types.
- Broker source/selector or revision reference, free of credentials.
- Verification result and publication timestamp.
- Redacted mismatch path, expected, and actual values.

**Never edit Pact JSON after fetching from the Broker to make tests pass.** If a redacted shareable copy is needed, fix fixture sources and generate a new Pact. Keep original artifacts under proper access control; mutating them breaks the link between what was verified and what the Broker holds.

### 5.1. Consumer output

Pact JVM is normally configured to write Pact files into build outputs such as Maven `target/pacts/` or Gradle `build/pacts/`. Confirm the actual output path. Never publish stale cached files or an empty directory.

If consumer tests fail, Pact outputs can be kept for debugging while clearly marked as not publishable as official contracts when policy requires passing tests.

### 5.2. Provider verification

One job may verify multiple Pacts. Save per-consumer/pact/interaction summaries, not just an aggregate result. If interaction A passes and B fails, reports must pinpoint the failing pair.

If matching passes yet Broker publication fails due to network/token issues, record two separate statuses: **matching result** and **publication result**. Never claim the Broker recorded verification when only a local report exists.

## 6. Recording configuration sufficient to reproduce

Bugs may surface only under a specific combination of Spring profile, timezone, locale, feature flag, migration, Broker version, or selector. Record configuration safely.

### 6.1. Toolchain and dependencies

Capture:

- JDK vendor/version and Java runtime.
- Maven Wrapper or Gradle Wrapper version.
- Spring Boot and Spring Cloud Contract versions.
- Pact JVM modules/version and Pact Specification version if known.
- JUnit/test engine, Surefire/Failsafe, or Gradle test plugin.
- Testcontainers version and container image tags/digests.
- Dependency lockfile or dependency summary.
- OS/architecture if relevant.

With Maven, save `./mvnw -version` output and an appropriately filtered dependency summary. With Gradle, save wrapper version and dependency lock/report. You need exact resolved dependencies; recording only POM-declared versions can miss transitive conflicts.

### 6.2. Application and test configuration

Record non-sensitive values affecting behavior:

- Active Spring profile.
- Web stack and test mode: MockMvc, WebTestClient, HTTP target, or message target.
- Provider base URL/port of the test instance.
- Relevant feature flags and config switches.
- Locale, timezone, and clock strategy.
- Random seed if tests generate random data.
- Database engine/version, migration revision, and isolation strategy.
- Broker type/version and topic/queue namespace if testing messaging transport.
- Pact Broker selectors, pending/WIP options, and provider branch.
- Provider state names/parameters.
- Timeout, retry, and concurrency settings.

Never dump the entire Spring Environment or Actuator `/env` into artifacts. Those sources may contain passwords, tokens, internal endpoints, or secrets. Produce a **sanitized configuration snapshot** strictly from an allowlist of needed properties.

### 6.3. Effective configuration and override sources

`application-contract-test.yml` alone is insufficient if CI overrides via environment variables or command-line properties. Record loaded profiles/config files, resolved relevant properties, override sources, and dynamic values like random ports/container endpoints.

Example snapshot:

~~~yaml
spring:
  profiles:
    active: contract-test

contractTest:
  targetMode: HTTP_RANDOM_PORT
  database:
    engine: PostgreSQL
    image: postgres:16-alpine
    migrationRevision: V42
  clock:
    mode: FIXED
    instant: "2026-12-12T10:00:00Z"
  data:
    namespace: "ct-order-1842"
  broker:
    mode: DISABLED
~~~

This is an illustrative configuration. Never place URLs with usernames/passwords, secrets, or production data into snapshots.

## 7. Saving ephemeral infrastructure and test data identities

Provider verification may use Testcontainers, temporary database schemas, isolated Kafka topics, or WireMock. Once containers disappear, metadata lets others rebuild equivalent dependencies.

| Component | Evidence |
|---|---|
| PostgreSQL/MySQL | Image tag/digest, engine version, migration revision |
| Kafka/RabbitMQ | Broker image/version, topic/queue namespace, consumer group |
| Redis | Image/version, key prefix, relevant config |
| WireMock/fake HTTP | Mapping revision, dynamic port, request journal summary |
| Test data | Synthetic IDs, namespace, seed, provider state |
| Clock | Fixed instant/timezone or clock mode |
| Docker/Testcontainers | Runtime version, image digest, filtered container logs |

No need to archive every log line of every container on every build. Keep relevant dependency logs on failure; passing jobs can use shorter retention.

### 7.1. Reproducible test data

If provider state creates an order, the manifest records the state name and synthetic identifier, e.g., `order TEST-ORD-42 is paid`. If data is randomized, save the seed and data builder version. Avoid fixed IDs in shared databases where other jobs could modify the same record.

Namespace data per build/test run and record the namespace in the bundle. Never copy real customer data just to simulate schemas or business states.

### 7.2. Never record production credentials

Reproducing a failure never means reusing production credentials. Use isolated databases/containers, test accounts, broker namespaces, dummy credentials, and least-privilege Pact Broker tokens when needed. In the README, list only required variable names and how to fetch them from the secret store, never literal values.

## 8. Reproducing Pact consumer failures

Consumer Pact tests typically run independently of the real provider. Record consumer commit/version, JDK/build tool, Pact JVM/JUnit version, test class/method, pact method, mock server config, output directory, test data/seed, profile, reports, and commands.

Maven example:

~~~bash
./mvnw -B -Dtest=OrderClientPactTest test
~~~

Gradle example:

~~~bash
./gradlew test --tests "com.acme.checkout.OrderClientPactTest"
~~~

Take class/package names directly from the failing build's report. Check out the exact commit, use the repository wrapper, and use saved dependency locks/versions. If tests depend on timezone or clock, apply identical settings.

After rerunning, compare the new Pact JSON against the failing run's artifact. If they differ, inspect fixtures, matchers, dependencies, locale/timezone, and commits. Never manually edit Pact files to force them to match; find the source of divergence.

## 9. Reproducing provider verification failures

Provider verification requires extra details because it executes the real implementation and may fetch Pacts from the Broker. Save provider commit/version and artifact digest, participant names, pact revision, provider branch, consumer selectors, provider states, HTTP/message target, profile, fixtures, mismatch details, and publication status.

Maven example:

~~~bash
./mvnw -B -Dtest=OrderProviderPactTest test
~~~

If provider tests pull Pacts from the Broker, a naive rerun might select a newer pact instead of the older revision. To reproduce faithfully, pinpoint **the exact pact revision used in the failing run**. Save downloaded Pact artifacts alongside Broker metadata per policy, or target the specific selector/version if tooling permits. Avoid `latest` selectors when investigating historical failures.

### 9.1. Classifying provider failures

| Layer | Symptom |
|---|---|
| Pact fetch | Broker/network/auth/selector error; no interactions reached verification |
| Provider startup | Spring context, profile, database, or bean failure |
| Provider state | Fixture failed to prepare precondition |
| Request execution | Target, port, endpoint, or transport error |
| Matching | Status/header/body/metadata mismatch |
| Publish result | Matching ran yet Broker did not accept results |

Reports should show the last successful step and first failing step. Never collapse all cases into "Pact failed."

## 10. Reproducing Spring Cloud Contract failures

SCC provider builds can generate tests from Groovy/YAML contracts. To reproduce, capture contract source revision or dependency coordinates/version, SCC Maven/Gradle plugin version, Spring Boot/Cloud alignment, test framework/mode, base class, generated test sources or regeneration inputs, Surefire/Failsafe reports, and stub mapping outputs if relevant.

Example:

~~~bash
./mvnw -B clean verify
~~~

To debug one generated test, extract class/method from the report and run with matching Surefire settings. Avoid editing generated sources; modify the contract or base class and regenerate. Record contract revision and plugin version so it is clear which inputs produced the code.

### 10.1. Consumer Stub Runner failures

If a consumer cannot resolve stubs, record stub coordinates (`groupId`, `artifactId`, `version`, `classifier`), repository/mode, Stub Runner version, and resolution logs. Never store repository passwords/tokens. Pin stub versions when reproducing; avoid dynamic versions. Capture checksum/artifact metadata if the repository provides it.

## 11. Failure reproduction README

The README inside an evidence bundle should answer:

1. Failure summary: test class/method, interaction, and first mismatch.
2. Build identity: service, commit, application version, branch, build ID.
3. Toolchain: JDK, Maven/Gradle, Pact/SCC/JUnit versions.
4. Required configuration: profile, timezone, selectors, test mode, container images.
5. Required secrets: variable names only and how to obtain them via secret store.
6. Exact command: command executed and how to run the single test.
7. Expected outcome: expected error and artifacts/logs to compare.
8. Evidence map: where reports, logs, Pact/contract, and manifest reside.
9. Limitations: any Broker revision or dependency no longer available.

Example:

~~~text
Service: order-service
Commit: full SHA is recorded in manifest
Build: 1842
Test: OrderProviderPactTest.verify
Interaction: a request for a paid order
Failure: $.body.totalCents expected integer, actual string

Toolchain:
  JDK: 21
  Build: Maven Wrapper version recorded in toolchain/
  Profile: contract-test
  Database: PostgreSQL image recorded in manifest

Reproduce:
  1. Checkout the recorded commit.
  2. Use the repository Maven Wrapper.
  3. Obtain test-only Broker read credentials from the approved secret store if needed.
  4. Run the command in commands.txt.
  5. Compare the new report with reports/surefire/.

Secrets: no secret values are stored in this bundle.
~~~

The README must accurately describe what actually ran. If a Broker revision expired per retention or a dependency is unreachable, state the limitation explicitly; never claim full reproducibility when inputs are missing.

## 12. Uploading evidence even when CI fails

~~~mermaid
flowchart TD
  A["Checkout + record build identity"] --> B["Run consumer/provider tests"]
  B --> C{"Test result"}
  C -->|"Pass"| D["Collect reports, logs, contracts"]
  C -->|"Fail"| E["Collect partial reports, logs, contracts"]
  D --> F["Sanitize + write manifest"]
  E --> F
  F --> G["Upload evidence artifact"]
  G --> H{"Contract gate"}
  H -->|"Pass"| I["Continue release policy"]
  H -->|"Fail"| J["Keep job failed; create actionable report"]
~~~

Uploading evidence and deciding pass/fail are separate concerns. Collection should run regardless of test outcome; afterward, the job retains its appropriate exit status. If artifact upload fails, report the missing evidence clearly while preserving the original test failure.

If a runner is killed or times out, XML reports may not have been written. Collect console logs and runner diagnostics; note in the manifest that reports are missing because the process terminated before flushing.

## 13. Redaction, access control, and retention

Evidence bundles may contain internal source paths, payloads, stack traces, test endpoints, and fixtures. Apply appropriate access policies.

Exclude from bundles:

- Pact Broker tokens, passwords, private keys, or client secrets.
- Real `Authorization` headers, cookies, or session IDs.
- PII and production transactions.
- Database URLs containing usernames/passwords.
- Private email/SMS contents.
- Cloud credentials or active signed URLs.
- Unfiltered full environment dumps.

Use an allowlist to record required properties. If raw logs might contain secrets, sanitize before uploading. Redaction must not strip critical evidence: if a mismatch is `Content-Type`, keep the media type; if a mismatch is a JSON field type, keep the field and synthetic type; if an error involves an `Authorization` scheme, log the scheme and header presence while masking credentials.

Retention depends on investigation needs and data policies:

| Artifact | Reference policy |
|---|---|
| Passing build reports/logs | Short retention |
| Failing build evidence bundles | Retained longer while tickets are investigated |
| Published Pacts | Per Broker governance/retention |
| Source/build provenance | Per release/audit policy |
| Secrets | Never stored in bundles |
| Container logs | Kept when needed or when suites fail |

No single day count fits every organization. Balance investigability, storage cost, access controls, and data governance.

## 14. Reproducing in a safe environment

Reproduction workflow:

1. Check out the exact commit/build source.
2. Use the recorded JDK and Maven/Gradle Wrapper.
3. Restore pinned dependencies and contract revisions.
4. Use the test profile and synthetic fixtures.
5. Start isolated databases/brokers/containers or fake services.
6. Use test-only credentials if Pact Broker access is needed.
7. Run the exact test class/method and provider state.
8. Compare reports, mismatch paths, and redacted logs.
9. Note if outcomes differ due to changed dependencies or Broker history.

Never pull production database dumps, production tokens, or production endpoints to reproduce failures. If a bug occurs solely in production due to configuration, construct an approved representative test config stripped of secrets; if unsimulatable, document the limitation clearly.

## 15. Triaging failures before filing tickets

| Failure category | Symptoms | Evidence to attach |
|---|---|---|
| Consumer behavior | Client sends wrong method/path/header or deserializes wrongly | Consumer report, Pact file, client log |
| Contract mismatch | Provider response differs in status/header/body/metadata | Pact revision, verifier mismatch, provider version |
| Provider state | Fixture/setup failed to create data | State name/parameters, setup log, DB/container log |
| Environment/config | Different profile, timezone, feature flag, or endpoint | Sanitized config snapshot, toolchain |
| Dependency/toolchain | Different JDK, plugin, library, or generated code | Wrapper version, dependency lock/tree |
| Infrastructure | Broker, DB, Kafka, Docker, or fake server unavailable | Container logs, health/startup timestamps |
| Broker publication | Tests pass/fail yet results not published | CLI output, Broker response, version metadata |
| Non-determinism | Same commit passes and fails intermittently | Seed, namespace, timestamps, parallel job IDs |
| Artifact provenance | Tests ran one binary yet report attaches another version | Commit, digest, build manifest |

A strong ticket states a confirmed root cause or an evidence-backed hypothesis. If root cause is unknown yet, state the last successful step and first failing step.

## 16. Example investigation of a `totalCents` mismatch

~~~text
Consumer: checkout-service
Consumer version: C102
Provider: order-service
Provider version: P204
Interaction: a request for a paid order
Provider state: order TEST-ORD-42 is paid

Mismatch:
  path: $.body.totalCents
  expected: integer
  actual: string
~~~

The evidence bundle needs the Pact JSON at exact revision C102, provider report/log, P204's commit SHA and digest, provider state setup logs, test profile, JDK/dependency versions, migration version if the endpoint reads a DB, and reproduction commands.

If a DTO uses `String` for `totalCents` instead of a numeric type, fix the DTO/mapper so JSON returns a number, re-run tests, and publish new verification results under the new provider version. Never relax the Pact matcher from integer to string if the consumer relies on a number for calculations.

## 17. Example CI failure caused by timezone

A consumer test builds timestamps and exact-matches sample values. Local machines run UTC while CI uses another timezone, changing assertions or generated Pact output.

Required evidence includes OS/runner image, Java timezone/locale, clock strategy, synthetic timestamps, Pact artifact, test report, and reproduction command. Fixes include injecting a fixed `Clock`, standardizing on UTC, and using format matchers when the consumer does not require an exact timestamp. Never edit Pact files manually to change timestamps.

## 18. Example: Pact publish succeeds yet provider result is missing

The consumer pipeline successfully publishes Pact C102. Provider CI runs verification yet no new result appears in the Broker because the token lacks permission.

Record two distinct outcomes:

~~~text
Consumer Pact publication:
  result = SUCCESS
  consumer version = C102

Provider matching:
  result = SUCCESS
  provider version = P204

Provider verification publication:
  result = FAILED
  reason = Broker authorization denied
~~~

Never conclude the Broker recorded P204 as compatible just because local provider tests passed. Fix token/participant permissions, publish results using the exact provider version that ran the tests, and confirm the Broker received the result. Never put tokens into evidence bundles.

## 19. Evidence bundle checklist for Pact/SCC CI

### Build and provenance
- [ ] Service, full commit SHA, branch, build ID, and application version recorded.
- [ ] Artifact digest/checksum included if JAR/container was built.
- [ ] JDK, Maven/Gradle Wrapper, and runner image recorded.
- [ ] Pact JVM, JUnit, Spring Boot/Cloud, and SCC plugin versions recorded.
- [ ] Dependency lock/report sufficient to know resolved versions.

### Tests and contracts
- [ ] JUnit XML, Surefire/Failsafe, or Gradle reports saved.
- [ ] Logs capture interactions, provider states, and exact mismatches.
- [ ] Pact artifact or SCC contract revision from the exact run saved/referenced.
- [ ] Verification results distinguished from publication status.
- [ ] Generated SCC test/stub outputs retained when relevant.
- [ ] Test data, namespace, seed, clock, and provider states are reproducible.

### Configuration and infrastructure
- [ ] Active Spring profile, test mode, selectors, and relevant feature flags recorded.
- [ ] Property snapshot sanitized of secrets.
- [ ] DB/broker/container versions and image digests recorded when used.
- [ ] Migration revisions, topic/queue namespaces, or fake mappings recorded when needed.
- [ ] Dynamic endpoints and ports stored as safe test info.

### Reproduction and security
- [ ] README specifies test class/method and exact command.
- [ ] Instructions rely solely on synthetic data and test credentials.
- [ ] Tokens, passwords, PII, and production payloads excluded from bundles.
- [ ] Artifacts uploaded even when tests fail.
- [ ] Retention/access policies aligned.
- [ ] Missing evidence documented explicitly; never claim full reproducibility with missing inputs.

## 20. Tool-specific references

- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Gradle test reporting](https://docs.gradle.org/current/userguide/java_testing.html)
- [Pact JVM consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact JVM provider JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact Broker provider verification results](https://docs.pact.io/pact_broker/advanced_topics/provider_verification_results)
- [Spring Cloud Contract producer](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Testcontainers for Java](https://java.testcontainers.org/)

Specific property names and configurations vary by Pact JVM, Pact Broker CLI, Spring Cloud Contract, Maven/Gradle, and CI provider versions. Pin toolchain versions and record the exact versions used by the build; never rely on documentation from another release without checking.

**Conclusion:** To reproduce a contract test failure, preserve the link between **source/build identity, test reports, logs, contract revisions, configuration, and test data**. Consumer pipelines save Pact artifacts with version/branch; provider pipelines save verifier reports, provider states, and publication results; both record toolchain versions and secret-sanitized configuration. Upload evidence even on test failure, provide exact re-run commands, and use synthetic data in isolated environments. With complete evidence, teams distinguish real mismatches from environment glitches, pinpoint the offending version, and reproduce outcomes without production data or guesswork.
