# Collecting Matching Reports and Creating a Minimal Reproducible Example

When a contract test fails, a message like "expected 201 but was 200" or "body did not match" is only the starting point. To fix the actual root cause, the team needs to know **which interaction failed, which contract version was used, which matcher failed to match, which provider build was verified, and what data and environment state were present**. Without this information, developers easily edit the wrong contract, loosen matchers excessively, change implementations by guesswork, or fail to reproduce the bug outside CI.

This lesson presents a repeatable diagnostic workflow for contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract. It centers on two outputs:

- **Matching report:** records the interaction, expected/actual values, matchers, provider/consumer versions, execution status, and relevant evidence.
- **Minimal reproducible example (MRE):** the smallest complete set of contract inputs, requests/messages, fixtures, configurations, and run commands enabling someone else to reproduce the exact same failure.

A good report explains what happened. A good MRE tests hypotheses and confirms fixes. The two complement each other: the report preserves evidence from the initial failure; the MRE turns that evidence into a small, stable, re-runnable test case.

## 1. Learning objectives

After this lesson, you will be able to:

1. Identify what data to collect immediately when Pact or Spring Cloud Contract verification fails.
2. Distinguish mismatches in requests, responses, headers, bodies, metadata, provider states, and environments.
3. Read expected/actual values alongside matchers to understand which exact assertion failed.
4. Tie reports to consumer version, provider version, contract artifact, commit, and toolchain.
5. Distinguish FAIL, SKIPPED, IGNORED, IN-PROGRESS, and NOT GENERATED.
6. Collect JUnit/XML/HTML logs and verification results without losing context.
7. Build an MRE from a failing interaction by stripping unrelated components.
8. Preserve critical reproduction conditions such as matchers, serializers, provider states, and concurrency.
9. Redact secrets/PII while keeping enough data for diagnosis.
10. Compare local and CI results to spot differences in dependencies, profiles, stub versions, or environments.
11. Write structured bug reports so consumer/provider teams can investigate together.
12. Confirm fixes by re-running the MRE and an appropriately scoped contract suite.

## 2. Why sending only the error line is insufficient

Suppose a consumer calls:

~~~http
POST /api/reservations
Content-Type: application/json
Accept: application/json

{
  "productId": "KB-42",
  "quantity": 2
}
~~~

Contract expects:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "R-900",
  "status": "RESERVED"
}
~~~

Provider actually returns HTTP 200:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "reservationId": "R-900",
  "status": "RESERVED"
}
~~~

The line "expected 201, got 200" fails to answer:
- Which provider build is the consumer verifying?
- Which consumer commit published the contract?
- Is `201` a genuine consumer requirement or an unagreed example?
- Did the provider intentionally change semantics, or is the controller mapping wrong?
- Did a proxy/gateway rewrite the status?
- Did local and CI run the same generated test?
- Was this an executed test or a stale cached result?

If you just edit the test to accept `200`, you may silently alter the contract without consulting the consumer. If you just change the controller to return `201`, you may mask a broader issue like endpoint versioning or error handling. Gather full context before deciding.

**A mismatch is evidence of a discrepancy between expectation and observation; it does not automatically dictate which side must change.**

## 3. Which questions must a matching report answer?

A useful report answers six groups of questions:

| Category | Questions to answer | Minimum data |
|---|---|---|
| Identity | Which interaction failed? | Contract ID, description, method/path, or message label |
| Expectation | What did the contract require? | Expected status, headers, body, matchers |
| Observation | What did the system actually return? | Actual status, headers, body, or message |
| Context | Against which versions did the test run? | Consumer/provider versions, commits, artifacts |
| Execution | Did the test actually run? | Task, test name, result, timestamp, exit code |
| Reproduction | How to re-run it? | Inputs, fixtures, configs, commands, and required environment |

Also record:
- Framework/plugin versions.
- JDK and build tool versions.
- Active Spring profiles.
- Provider state setup.
- Stub artifact coordinates or Pact identity.
- Retry/timeout/concurrency settings if applicable.
- Links to securely stored raw reports/logs.

Not every ticket needs full raw payloads inline. If bodies contain sensitive data, store raw evidence in access-controlled storage and paste redacted excerpts into the ticket.

## 4. Collecting evidence in the right order

When CI reports a contract verification failure, collect evidence before rerunning or changing configuration. Rerunning can overwrite logs, resolve a different dynamic stub version, create different provider states, or make intermittent failures disappear.

~~~mermaid
flowchart TD
    A["Failure signal"]
    B["Freeze run identity and artifacts"]
    C["Collect raw report and logs"]
    D["Identify exact interaction"]
    E["Capture expected and actual"]
    F["Capture versions, state and environment"]
    G["Build minimal reproducer"]
    H["Re-run and compare"]
    I["Record root cause and fix evidence"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

### Step 1 — Freeze run identity

Record build URL/ID, commit SHA, branch, job name, timestamp, and attempt number. If CI supports artifact retention, download reports from that exact build immediately.

Never write only "CI failed this morning." Separate runs can pull different dependency caches, stub versions, or provider deployments.

### Step 2 — Save raw reports

Keep the original report, not a single copied stack-trace line. For JUnit, save XML reports and relevant logs. For Pact provider verification, save verification outputs/results and metadata linking Pact/provider versions. For Spring Cloud Contract, save generated test results and build logs showing contract/test names.

### Step 3 — Isolate the exact interaction

Identify the contract ID, file/description, Pact interaction description, or generated test class/method. If a suite has 80 interactions and only one fails, the MRE should start from that one interaction.

### Step 4 — Capture expected/actual

Preserve exact data types and field locations. JSON number `2` differs from string `"2"`; an absent field differs from explicit `null`; an HTTP header differs from a JSON body property.

### Step 5 — Record versions and state

Record consumer/provider versions, stub artifact version, plugin version, branch/deployment metadata, and provider state. Never infer versions from branch names.

### Step 6 — Build the MRE

Trim inputs and setup while keeping every condition causing the mismatch. Never delete suspected matchers, headers, states, or serializers just to turn tests green.

## 5. Reports from Pact provider verification

Pact verification tests a provider version against consumer-published Pact interactions. When a mismatch occurs, the report must preserve links across:

- Consumer/pacticipant name and version.
- Pact document or Pact Broker identity.
- Interaction description.
- Provider/pacticipant name and version.
- Provider branch/build metadata if applicable.
- Provider state setup.
- Expected and actual request/response.
- Specific failing matching rule/path.
- Verification outcome and run timestamp.

Illustrative report:

~~~text
Pact verification
consumer: order-service
consumerVersion: 4.8.0+abc123
provider: catalog-service
providerVersion: 2.4.2+def456
interaction: Fetch product by identifier
providerState: product KB-42 exists
request: GET /api/products/KB-42
result: FAILED
mismatch: $.available
expected: boolean true
actual: string "true"
verificationRun: build-1842
~~~

This is a team-structured summary format, not Pact's single standard output. Retain raw verification outputs for complete mismatch paths and structures.

### Never save only an overall status

One Pact file can hold many interactions. When one interaction fails, the report should pinpoint:
- Interaction description.
- Request sent.
- Response received.
- Body path/header/status mismatch.
- Whether the provider state was invoked.
- Whether setup failed before the request ran or assertions failed after the response.

If the provider state handler never executed, the fault may lie in state setup rather than the endpoint. Separate those two cases before modifying contracts.

### What context does Pact Broker add?

When using Pact Broker, collect:
- Pacticipant names.
- Consumer/provider versions.
- Pact revision/content identity.
- Branch/tag metadata per workflow.
- Verification result for that provider version.
- Links to Pact/verification records.
- Deployment/release metadata if investigating compatibility gates.

The Broker links versions and evidence, yet does not supply all runtime details by itself. Raw test logs and provider state logs still need archiving as CI artifacts.

## 6. Reports from Spring Cloud Contract provider verification

Spring Cloud Contract typically generates provider tests from the contract DSL. Generated tests run in the test runtime and results normally appear in JUnit/Surefire/Gradle test reports.

Reports should capture:
- Contract source identity/description.
- Generated test class and method.
- Provider module/build/commit.
- SCC plugin and verifier dependency versions.
- JUnit engine/version.
- HTTP test mode or messaging adapter.
- Provider base class/configuration.
- Provider state/fixtures.
- Expected and actual request/response or message.
- Test outcome: passed, failed, skipped.
- Executed task/goal and report path.

Example:

~~~text
Spring Cloud Contract verification
providerModule: catalog-service
contract: get-product-by-id
generatedTest: ContractVerifierTest.validate_getProductById
providerCommit: def456
springCloudContractPlugin: pinned-version
testFramework: JUnit Jupiter
httpMode: MockMvc
providerState: product KB-42 exists
result: FAILED
mismatch: response JSON $.available
expected: boolean true
actual: string "true"
report: build/test-results/test/TEST-...xml
~~~

Class/path names in this example are illustrative. Actual generated class names, output folders, and tasks depend on plugin/build configuration. Pull real paths from build logs/test reports rather than assuming every project shares one folder layout.

### Distinguishing unexecuted generated tests from failed tests

| Status | Meaning | What report must capture |
|---|---|---|
| `PASS` | Test ran and assertions passed | Test identity, build/version, outcome |
| `FAIL` | Test ran and errored | Stack trace, mismatch, expected/actual |
| `SKIPPED`/`IGNORED` | Test discovered yet did not run normally | Skip/ignore reason and source |
| `NOT GENERATED` | No matching provider test exists | Contract flags/filters/generation evidence |
| `NOT DISCOVERED` | Source may exist yet runner missed it | Source set, engine, test task |
| `NOT EXECUTED` | Task never ran or was skipped | CI task/command and exit status |

A build with zero failures yet zero executed tests is not a provider verification PASS. Likewise, an in-progress contract may generate a stub without generating a provider test; record explicitly that evidence does not exist yet.

## 7. Capturing expected/actual without losing semantics

When copying requests/responses into reports, preserve:
- HTTP method.
- Path and query string.
- Header names and values.
- `Content-Type`.
- Status code.
- JSON/XML body and exact data types.
- Encoding if relevant.
- Message destination, key, headers, and payload for messaging.
- gRPC service/method, metadata, status, and Protobuf fields if the boundary is gRPC.

JSON mismatch example:

~~~json
{
  "expected": {
    "available": true,
    "quantity": 2
  },
  "actual": {
    "available": "true",
    "quantity": "2"
  }
}
~~~

Both fields in actual are strings whereas expected has a boolean and a number. When serializers or DTOs change types, type matchers catch it. Never convert actuals to string representations in tickets and omit their original types.

### Absent fields vs. null

Expected:

~~~json
{
  "description": null
}
~~~

Actual:

~~~json
{}
~~~

This can be a real mismatch. `description: null` indicates the field is present with value null; `{}` indicates the field is absent. If consumer PATCH logic distinguishes those two states, reports must preserve that difference. Never normalize both payloads into one form when collecting evidence.

### Arrays and ordering

If matchers report an array mismatch, keep:
- Expected array order.
- Actual array order.
- Element counts.
- Whether matchers apply by index or by type/contents.
- Fixtures creating the data.

Do not sort arrays before putting them into reports unless contract semantics state ordering is irrelevant and you explicitly mark the output as normalized. Keep raw evidence intact.

## 8. Reading mismatch paths and matchers

Matching reports usually pinpoint the path to the failing field. Common path forms:

~~~text
$.available
$.items[0].sku
$.customer.address.postalCode
header.Content-Type
status
request.query.page
~~~

Paths narrow the location yet do not explain the matcher on their own. Check:
- Expected literal vs. type matcher?
- Does a regex constrain format?
- Is the field required or optional?
- Is `null` accepted?
- Does the array require ordering?
- Are headers compared case-insensitively per HTTP semantics?
- Are queries encoded/normalized?
- Does numeric comparison require exact values or ranges?

Matcher example:

~~~groovy
bodyMatchers {
    jsonPath('$.id', byRegex('[A-Z]{2}-[0-9]+'))
    jsonPath('$.available', byType())
}
~~~

If actual `available` is string `"true"`, a type matcher can fail because the contract expects a boolean. Never alter the report to show actual as boolean; fix the serializer or contract if an intentional wire-type decision is made.

### Expected examples and matching rules are two different things

An example supplies a concrete illustrative value, while a matcher permits a broader set of values. Reports should capture all of:
- Example value.
- Actual applied matcher/rule.
- Actual observed value.
- Matcher outcome.

Recording only example and actual can mislead readers about how strict the contract really is.

## 9. Identifying whether the bug belongs to consumer, provider, or test setup

A mismatch is not automatically the provider's fault. Use this matrix to ask the right questions:

| Clue | Could belong to | Evidence to inspect |
|---|---|---|
| Consumer sends wrong method/path | Consumer or contract expectation | Captured request, consumer code, Pact interaction |
| Missing header | Consumer, interceptor, or contract | Raw headers, client config |
| Provider returns wrong status | Provider or outdated contract | Controller/service, consumer expectation, API decision |
| JSON field wrong type | Provider serializer/DTO or contract | Raw response, schema, generated DTO |
| Provider state fails setup | Test setup | State handler logs, fixtures, transactions |
| Tests miss contracts | Build/plugin config | Discovery logs, include/exclude patterns |
| Tests undiscovered by JUnit | Test infrastructure | Generated sources, engines, test tasks |
| Stub version differs local/CI | Artifact resolution | Coordinates, repositories, caches |
| Requests hit wrong provider | Environment/network config | Base URL, ports, service discovery |
| Intermittent timeouts | Runtime/test environment | Timings, resource contention, deadlines |

### Decision rule

1. Confirm whether consumer and provider agreed on the contract.
2. Confirm the right artifact/version loaded.
3. Confirm the actual request meets expectations.
4. Confirm provider state and environment are valid.
5. Only then decide whether to fix consumer, provider, contract, or test setup.

If contract expectations are wrong, fix contract sources and review with stakeholders. If the provider violates an agreed contract, fix the provider. If test setup fails to reflect production boundaries, fix test setup. Never edit generated tests or reports to make mismatches vanish.

## 10. Building an MRE: minimization principles

An MRE is not "the smallest test file at all costs." It is **the smallest complete setup that still reproduces the exact same failure mechanism**.

An MRE must retain anything capable of affecting the outcome:
- Relevant contract/Pact interaction or SCC DSL.
- Minimal consumer/provider code required.
- Matchers and serialization rules.
- Provider states/fixtures.
- Stub artifact/version or Pact file.
- Framework/plugin/runtime versions.
- Messaging destinations/headers if applicable.
- Active profiles/configurations.
- Test launch command and failing assertion.

You can omit:
- Unrelated endpoints.
- Business modules outside the call path.
- Fixture records untouched by the request.
- Logging/debug UIs not affecting behavior.
- Downstream integration dependencies replaceable by fakes outside the verified boundary.

Never drop the provider method under test, relevant serializers, failing matchers, or required adapters. If removing them makes the error vanish, you removed the cause rather than shrinking the example.

## 11. Workflow for shrinking from the initial failure

~~~mermaid
flowchart TD
    A["Original failing suite"]
    B["Select one failing interaction"]
    C["Freeze exact versions and input"]
    D["Remove unrelated tests and services"]
    E["Keep matcher, state and adapter"]
    F["Run isolated test"]
    G{"Same failure?"}
    H["MRE candidate"]
    I["Restore last removed dependency"]
    J["Document missing condition"]

    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No"| I --> J --> E
~~~

Practical workflow:

1. Pick one single failing interaction.
2. Copy the exact contract/Pact artifact and report.
3. Pin stub/provider/consumer/tool versions.
4. Run only that generated test or Pact verification.
5. Disable unrelated test cases while keeping required fixtures and base setup.
6. If it still fails, strip unrelated dependencies one by one.
7. If the failure vanishes, restore the last removed dependency to identify what was essential.
8. Document one single command that reproduces it.
9. Re-run in a clean workspace or CI-like environment.
10. Verify the new report displays the exact same mismatch path/reason as the original report.

If a failure triggers only when multiple tests run concurrently, you cannot shrink the MRE into a single sequential test and claim reproduction. In that case, concurrency/shared-resource conditions belong inside the MRE.

## 12. MRE for an HTTP contract error

Suppose a Pact interaction requires:

~~~http
GET /api/products/KB-42
Accept: application/json
~~~

Expected:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "KB-42",
  "available": true
}
~~~

Actual:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "KB-42",
  "available": "true"
}
~~~

An MRE may look like:

~~~text
mre/
  README.md
  contract/
    product-interaction.json
  provider/
    ProductController.java
    ProductResponse.java
  test/
    ProductContractReproductionTest.java
  fixtures/
    product-KB-42.json
  versions.txt
~~~

Not every file needs copying if dependencies resolve from immutable artifacts. The README should record:
- JDK/build tool versions.
- Plugin/framework versions.
- Run command.
- Expected mismatch.
- Actual mismatch.
- Contract/stub/provider versions.
- Required profiles/configs.

Illustrative command example:

~~~bash
./gradlew test --tests "*ProductContractReproductionTest"
~~~

Test names and tasks must match your actual project. With Maven, record the exact goal/profile for the provider module. Never send a broad command like `mvn test` that runs hundreds of tests without isolating the reproduction.

## 13. MRE for Spring Cloud Contract generated provider tests

With SCC, start from one specific generated test. Keep:
- Contract DSL source.
- Provider base class.
- Invoked provider controller/handler.
- Provider state fixture.
- Test dependencies and plugin versions.
- HTTP mode (`MockMvc`, `WebTestClient`, or explicit target).
- Generated test report.

Minimal layout:

~~~text
mre-scc/
  README.md
  contracts/
    get-product.groovy
  src/
    main/java/
      ProductController.java
    test/java/
      ContractVerifierBase.java
      ProductStateSetup.java
  build.gradle
~~~

Generated sources can be regenerated in build outputs. Do not commit hand-edited generated Java files. The README can specify the generate and test tasks/goals so recipients regenerate sources straight from the contract.

If the failure occurs inside the generated test, the report must record the plugin-generated class/method. If tests failed to generate at all, that requires a different MRE: keep the contract file, include/exclude configuration, and plugin discovery logs rather than writing a fake Java assertion in place of a discovery failure.

## 14. MRE for Pact consumer/provider verification

A Pact MRE must retain:
- Pact file or immutable Pact Broker identity.
- Consumer version.
- Provider version under verification.
- Interaction description.
- Provider state.
- Plugin/driver version if using Pact plugins.
- Provider test harness and base URL/transport.
- Raw verification mismatch.

Layout:

~~~text
mre-pact/
  README.md
  pacts/
    order-service-catalog-service.json
  provider/
    CatalogProviderApplication.java
    ProductStateHandler.java
  verification/
    CatalogPactVerificationTest.java
  versions.txt
~~~

When using Pact Broker, do not export a Pact copy and discard metadata. Record both the Pact identity/revision and the version/branch metadata selected by the verifier. When offline reproduction is required, store permitted artifacts with provenance while respecting Broker retention/access policies.

### Never hand-edit Pact JSON

Pact documents are artifacts generated by consumer tests and published by version. If request expectations are wrong, fix consumer tests and publish a new Pact. If the provider implementation is wrong, fix the provider. Never edit JSON directly and call it consumer-generated Pact; that breaks traceability.

## 15. MRE for messaging contracts

For events/messages, besides payloads keep:
- Label or interaction identifier.
- Destination/topic/queue.
- Message headers.
- Key/partition metadata if relevant.
- Serialization/content type.
- Consumer group/binding.
- Provider state or producer trigger on provider verification.
- Correlation/event ID.
- Async wait/timeout.
- Retry/ack behavior if implicated.

An MRE for a listener missing messages must distinguish:
1. Stub trigger failed to locate label.
2. Trigger found label yet adapter failed to emit.
3. Adapter published to a different destination.
4. Listener unsubscribed or consumer group/offset missed it.
5. Listener received message yet deserialization failed.
6. Listener processed message yet side-effect assertions ran too early.

Writing only "message timeout" fails to separate these layers. Archive trigger outcomes, destinations, received event/correlation IDs, and consumer logs along one timeline.

If a failure happens only when queues hold backlogs or consumer groups rebalance, keep the corresponding broker/testcontainer setup. Replacing a real broker with an in-memory channel can make the bug vanish and invalidate the MRE.

## 16. MRE for gRPC/Protobuf

For gRPC, retain:
- Exact-version `.proto` sources or descriptors.
- Service/package/method.
- Request/response Protobuf fields.
- gRPC metadata.
- Status codes/error details.
- Deadlines and streaming modes.
- Pact plugin version if using plugins.
- `grpc-java`/protobuf runtime versions.
- Provider state and server test setup.

`NOT_FOUND` can stem from missing fixtures; `UNIMPLEMENTED` can stem from an unregistered server method or stale schema/service version. Parse errors can stem from Protobuf field numbers/types rather than JSON bodies.

MREs should call the exact generated client stub or Pact plugin transport. Never replace native gRPC calls with fake HTTP endpoints when errors happen over the gRPC channel.

## 17. Preserve matchers when minimizing

A frequent mistake is simplifying an MRE by deleting the matcher that failed. Original example:

~~~groovy
bodyMatchers {
    jsonPath('$.available', byType())
    jsonPath('$.id', byRegex('[A-Z]{2}-[0-9]+'))
}
~~~

If the MRE strips `bodyMatchers` and checks only HTTP 200, tests pass yet no longer reproduce the original type/format error.

While shrinking, retain:
- Type/regex/equality matchers.
- Required/optional field semantics.
- Header matchers.
- Query parameter matchers.
- Array ordering/multiplicity.
- Null/absent semantics.
- Content type/encoding rules.

If the matcher itself is suspected, create a separate experimental variant to compare while keeping the original MRE baseline immutable.

## 18. Preserve minimal provider state and fixtures

A provider state may set up database rows, mock external dependencies, or domain states. When shrinking:
- Keep the exact state handler called by the interaction.
- Create only the data the request touches.
- Use stable, isolated IDs.
- Commit transactions if server threads read them.
- Avoid global fixtures dependent on other tests.
- Document cleanup explicitly.
- If the state handler calls an external service, verify whether that service participates in the failure or can be faked.

State example:

~~~java
@State("product KB-42 exists")
void productExists() {
    productRepository.save(
        new ProductEntity("KB-42", "Mechanical Keyboard", true)
    );
}
~~~

Examples require proper transaction/cleanup management. If the server handles requests on another thread, uncommitted transactions in the test thread can hide fixtures. The MRE must preserve that transaction boundary if it causes the bug.

## 19. Creating MREs without creating false failures

An over-minimized MRE can fail from missing setup rather than the original defect. Examples:
- Stripping security filters alters request routing vs. production.
- Stripping custom serializers changes JSON types.
- Stripping provider states causes artificial 404s.
- Mocking controllers replaces the real implementation.
- Replacing HTTP adapters with direct method calls.
- Running sequentially when the bug needs concurrency.
- Dropping required headers.
- Resolving a different stub artifact version.

After every minimization step, verify:
- Does the mismatch path/reason still match the original?
- Do expected/actual still have the exact same types and values?
- Are provider/consumer versions still accurate?
- Does the test still cross the boundary under verification?
- Does the failure occur in the exact same phase?

Otherwise, you created a brand-new failure rather than reproducing the original one.

## 20. Distinguishing deterministic and flaky failures

Deterministic errors repeat given identical inputs. Flaky failures appear depending on timing, scheduling, concurrency, or environmental state.

To classify:
- Run the MRE multiple times with identical versions and fixtures.
- Record durations and phases.
- Run sequentially, then in parallel.
- Test clean workspaces and warm caches separately.
- Record ports, consumer groups, queues/offsets, or database namespaces.
- Compare provider state setup/cleanup.
- Record retry counts and timeouts.

Never crank timeouts up indefinitely to paper over flakiness. For race conditions, MREs must preserve concurrency and timeline logs.

### Race condition example

Two tests both create order `O-901`:
- Test A triggers `OrderConfirmed`.
- Test B triggers `OrderCancelled`.
- The same listener updates one projection.
- Test A's assertion reads `CANCELLED`.

A faithful MRE keeps both triggers and the shared resource when that triggers the race. Giving each test unique IDs makes the bug vanish—a reasonable fix, yet you must prove the cause first with a reproducer retaining the shared ID.

## 21. Collecting logs along a timeline

When multiple services participate, order evidence chronologically:

~~~text
10:15:01.120 consumer build started
10:15:02.044 pact interaction selected
10:15:02.181 provider state setup: product KB-42 exists
10:15:02.310 request sent: GET /api/products/KB-42
10:15:02.344 provider response received: 200
10:15:02.345 response matcher failed at $.available
10:15:02.351 verification marked FAILED
~~~

This timeline is illustrative. In practice, normalize timezones/clock sources; container clocks can drift. Correlation IDs, trace IDs, and build/run IDs link logs more reliably than timestamps alone.

Never harvest unfiltered debug logs containing authorization tokens, cookies, PII, or secrets. Filter and redact purposefully; store raw logs under strict access control when needed for incident response.

## 22. Protecting secrets and sensitive data

Matching reports and MREs often contain request/response payloads. Before sharing:
- Remove or replace `Authorization`/Bearer tokens.
- Remove cookies/session IDs.
- Replace emails, phone numbers, addresses, and personal identifiers with synthetic fixtures.
- Never archive private keys, certificates, or passwords.
- Never share real database dumps.
- Avoid logging full customer payloads unnecessarily.
- Keep field names/types and relational links so behavior still reproduces.
- Document what was redacted.

Redaction example:

~~~http
Authorization: Bearer <REDACTED>
X-Tenant-Id: tenant-test-17
X-Correlation-Id: corr-mre-001
~~~

Use synthetic data rather than masking half of a real token. When uniqueness matters, replace with a stable fake ID and update all matching references.

### Redaction must not break semantics

If a bug depends on token length, claims, tenant mapping, or ID formatting, substituting `<REDACTED>` may hide the failure. Craft synthetic values with identical structure/properties containing zero real secrets, and document the substitution in the MRE README.

## 23. Comparing local and CI

An MRE may pass locally yet fail on CI due to:
- Different JDK or timezone.
- Different locale/encoding.
- Different Spring profile.
- Different dependency/plugin versions.
- Different stub artifact/Pact revision.
- Different test order/concurrency.
- Port conflicts.
- Different Broker/database state.
- Different caches or repository metadata.
- CI skipping/filtering tasks differently than local.

Build a comparison table:

| Property | Local | CI |
|---|---|---|
| Commit | SHA | SHA |
| JDK | version | version |
| Build tool | version | version |
| SCC/Pact version | version | version |
| Consumer/provider versions | versions | versions |
| Stub/Pact identity | coordinate/revision | coordinate/revision |
| Spring profiles | list | list |
| Test task | exact command | job command |
| Parallelism | forks/workers | forks/workers |
| Environment | local/test container | CI service/container |
| Outcome | PASS/FAIL | PASS/FAIL |

Never write "same code" and skip the rest of the columns. Identical code does not guarantee identical inputs or runtimes.

### Re-running on a clean workspace

When feasible, run the MRE from a fresh checkout with documented dependency lock/cache policies. If the bug disappears when clean, suspect generated outputs, stale local artifacts, or untracked configurations. Document the discrepancy before clearing caches without saving evidence.

## 24. Reading JUnit XML and test reports

JUnit XML typically contains:
- Suite/class name.
- Testcase name.
- Time/duration.
- Failure/error message.
- Stack trace.
- Skipped markers.

When extracting reports:
1. Pinpoint the exact test case.
2. Record suite/class/method.
3. Copy relevant failure messages and stack traces.
4. Retain test duration and skipped status.
5. Link to the build/task.
6. Never copy only total test counts.

Illustrative report summary:

~~~text
tests: 42
passed: 40
failed: 1
skipped: 1
errors: 0
duration: 18.4s

failed:
  class: ContractVerifierTest
  method: validate_getProduct
  reason: JSON mismatch at $.available
~~~

If tests were skipped, document why. Never lump skipped tests into passed or say "1 failure" while overlooking an unexecuted test.

## 25. Reporting mismatches by category

### 25.1. Status mismatch

Record expected/actual HTTP statuses, endpoint, response headers, and provider version. Confirm whether the status is a consumer contract requirement or a stale example.

### 25.2. Header mismatch

Record header name, expected/actual values, case/normalization, media type, and interceptor behavior. Redact auth data.

### 25.3. Body mismatch

Record JSON path, expected/actual types/values, matchers, and serializers. Preserve absent/null distinctions and array ordering.

### 25.4. Request mismatch

Record method/path/query/headers/body actually sent by the consumer. When provider verification sends generated requests, record contract source identity and generated test method.

### 25.5. Provider state failure

Record state name, setup handler, fixture ID, transaction/commit behavior, and exceptions. Never label state setup failures as response mismatches if the request never fired.

### 25.6. Message mismatch

Record label/interaction, destination, headers, payload, key, consumer group, trigger/producer source, and processing outcome. For timeouts, timestamp trigger/sent/received/handled milestones.

### 25.7. gRPC mismatch

Record fully qualified service/method, request/response fields, metadata, gRPC status, error details, deadlines, and plugin/runtime versions. Never record only HTTP/2 transport status.

## 26. MREs can contain variants, yet one baseline must stay clear

Sometimes you want to test hypotheses:
- Exact matcher vs. type matcher.
- Header present vs. header absent.
- Committed vs. uncommitted provider state.
- Old vs. new stub version.
- Sequential vs. parallel execution.

Preserve one baseline reproducer replicating the initial bug. Name and document variants separately:

~~~text
mre/
  baseline/
  variants/
    exact-vs-type-matcher/
    old-vs-new-stub/
    sequential-vs-parallel/
~~~

Never mutate the baseline mid-investigation without keeping a snapshot. Changing the MRE on every attempt hides which hypothesis was actually tested.

## 27. Confirming fixes with the exact same reproducer

After implementing a fix:
1. Re-run the original MRE with pinned inputs.
2. Confirm the mismatch disappeared.
3. Verify no secondary mismatch is masked by overly broad matchers.
4. Run module/suite-level tests.
5. Run provider verification or consumer Pact verification across affected boundaries.
6. Record the commit containing the fix.
7. Save the new PASS report linked to the original FAIL report.
8. Confirm CI uses the exact artifact/version.
9. If the fix altered contracts, publish new contract artifacts and verify required consumer/provider versions.
10. Close the incident/ticket with root cause and evidence.

**MRE PASS proves only that the specific failure was fixed under MRE conditions.** It does not prove the entire module or all consumers are compatible. Run appropriate regression scopes.

## 28. Complete example: JSON boolean serialized as string

### Initial failure

Contract:

~~~json
{
  "id": "KB-42",
  "available": true
}
~~~

Provider response:

~~~json
{
  "id": "KB-42",
  "available": "true"
}
~~~

Matching report:

~~~text
interaction: Fetch product by identifier
path: $.available
expected type: boolean
actual type: string
provider state: product KB-42 exists
provider version: catalog-2.4.2
consumer version: order-4.8.0
result: FAILED
~~~

### MRE

Keep only:
- One contract interaction.
- Product DTO/serializer.
- One provider state for `KB-42`.
- One generated provider test or Pact verification test.
- Pinned dependency versions.

### Hypothesis

The DTO field may be declared as `String`, or a custom serializer converts booleans into strings. Inspect the actual response before concluding.

### Fix and verification

If the contract requires a JSON boolean and the consumer relies on that type, fix the provider DTO/serializer. Regenerate/run tests, confirm actual JSON emits boolean `true`, and run the regression suite. Never alter the contract matcher to "any string or boolean" without an API change decision.

## 29. Complete example: 404 due to uncommitted provider state

### Initial failure

Generated provider test sends GET to the right path yet receives 404. State setup logs show the product was created inside a test transaction.

### MRE must keep

- State handler.
- Repository/database test setup.
- HTTP mode and server thread.
- Generated test.
- Transaction boundaries.

### Hypothesis

If HTTP requests run on another thread, uncommitted transactions in the test thread can hide fixtures from the provider endpoint.

### Investigation

1. Confirm state handler ran before the request.
2. Confirm fixture persisted.
3. Check transaction commit.
4. Check datasource/profile used by the server.
5. Check ID and tenant.
6. Inspect SQL query logs if needed.

### Fix and verification

Adjust state setup/transactions so fixtures become visible in time, while cleaning up test-owned data. Never change expected status to 404 and never build global order-dependent fixtures.

## 30. Complete example: message trigger fires yet consumer times out

### Initial failure

Stub Runner trigger label `order-confirmed` returns success, yet the consumer projection does not update before timeout.

Report must capture:
- Stub artifact/version.
- Label.
- Destination.
- Message headers/body.
- Trigger timestamp.
- Adapter publish evidence.
- Listener receive evidence.
- Consumer group/binding.
- Handler exceptions or deserialization logs.
- Timeout value.

### Minimization

Keep one label, one message, one listener, one fixture, and one assertion. If the failure occurs only with a broker container, keep the broker testcontainer instead of substituting an in-memory channel.

### Hypotheses

- Destination mismatch.
- Listener not subscribed.
- Consumer group/offset already consumed prior messages.
- Wrong `Content-Type`/schema.
- Handler failed before side effects.
- Assertion timeout too short.
- Message processed yet fixture ID differed.

MREs should distinguish hypotheses via logs/correlation IDs and observable side effects, not merely bumping timeouts.

## 31. Complete example: Pact verification passes locally, fails in CI

### Initial failure

Local tests provider stub/implementation version A; CI runs provider version B or a different Pact revision. A mismatch appears despite identical consumer commits.

### Evidence to lock

- Consumer version and Pact revision.
- Provider version.
- Branch/tag/deployed metadata if selectors use them.
- Plugin/driver version.
- Provider state.
- JDK/build tool.
- CI job selection/selector configuration.
- Raw verification mismatch.

### MRE

Fetch the exact Pact revision and run provider verification against the exact provider artifact/build. If the exact pair still fails on CI while passing locally, compare runtimes/profiles/fixtures. If the pairs differ, CI may rightly be checking a Pact/provider combination that local missed.

Never alter Pact selectors to exclude failing interactions just to turn CI green. Determine which consumer/provider versions need support and follow compatibility policies.

## 32. Matching report template

You can use this template in tickets or CI artifact summaries. This is a team-defined format, not default Pact or Spring Cloud Contract output.

~~~yaml
failure:
  id: "CT-1842"
  timestamp: "2026-12-12T10:15:02Z"
  pipeline:
    name: "provider-verification"
    run: "build-1842"
    commit: "def456"
    branch: "main"

contract:
  tool: "Pact"
  interaction: "Fetch product by identifier"
  artifact_or_revision: "pact-revision-or-artifact-id"
  consumer:
    name: "order-service"
    version: "4.8.0+abc123"
  provider:
    name: "catalog-service"
    version: "2.4.2+def456"

execution:
  result: "FAILED"
  test: "CatalogPactVerificationTest"
  provider_state: "product KB-42 exists"
  runtime:
    jdk: "17"
    build_tool: "Gradle"
    profile: "contractTest"

mismatch:
  location: "$.available"
  matcher: "type"
  expected:
    type: "boolean"
    value: true
  actual:
    type: "string"
    value: "true"

evidence:
  raw_report: "artifact://verification-report"
  logs: "artifact://provider-test-log"
  reproducer: "artifact://mre.zip"
  redacted: true
~~~

Values are illustrative. Never include credentials, tokens, or customer data in templates. If reports have multiple mismatches, list them explicitly instead of recording only the first one.

## 33. MRE README template

~~~markdown
# Minimal reproducer

## Failure
- Ticket:
- First failing build:
- Interaction:
- Exact mismatch:

## Versions
- Consumer commit/version:
- Provider commit/version:
- Contract/Pact revision:
- Stub artifact coordinates:
- JDK:
- Build tool:
- Pact/SCC plugin and runtime versions:

## Preconditions
- Active profile:
- Provider state:
- Fixture:
- Messaging destination or HTTP target:
- Required environment variables (names only):

## Reproduce
1. Checkout/pull the exact MRE revision.
2. Resolve the pinned artifacts.
3. Run the single test command below.

Command:
<exact command>

## Expected
<expected result>

## Actual
<actual result>

## Evidence
- Raw report:
- Relevant logs:
- Redaction notes:

## Fix verification
- Fix commit:
- MRE result after fix:
- Broader regression result:
~~~

An MRE README should be runnable by someone new to the incident. If environment variables are required, list names and how to supply synthetic values—never secret values.

## 34. What not to do when collecting reports

| Mistake | Why harmful | Right practice |
|---|---|---|
| Capturing only the last stack-trace line | Loses interaction and expected/actual | Save raw reports and context |
| Writing only "contract mismatch" | Omits path/matcher | Record interaction and mismatch location |
| Rerunning before saving artifacts | Risks losing original evidence | Freeze run identity and download reports first |
| Using `latest` stub when reproducing | Inputs may have changed | Pin exact artifact/revision |
| Editing generated tests to pass | Destroys source of truth | Fix contract/config/implementation |
| Dropping matchers from MRE | No longer reproduces same failure | Keep original matchers |
| Replacing real provider with mock | Removes suspected implementation | Keep boundary under verification |
| Dropping provider state | Creates artificial 404s | Keep minimal state |
| Running sequentially when bug needs concurrency | Fails to reproduce race | Preserve parallel conditions |
| Copying payloads with secrets | Data leak | Synthetic fixtures and redaction |
| Saving only altered redacted copies | May lose semantics | Keep controlled raw copy plus redacted copy |
| Merging `SKIPPED` into `PASS` | False confidence | Report every state separately |
| Running only the MRE and closing ticket | MRE lacks full suite coverage | Run appropriate regression scope |

## 35. Checklist before sending reports to another team

- [ ] Includes build/run ID, commit, and timestamp.
- [ ] Includes consumer/provider versions.
- [ ] Includes Pact revision or SCC contract identity.
- [ ] Includes stub artifact coordinates if using Stub Runner.
- [ ] Includes plugin/framework/JDK/build tool versions.
- [ ] Pinpoints exact interaction and test name.
- [ ] Includes expected and actual preserving exact data types.
- [ ] Includes mismatch path and matcher.
- [ ] Includes provider state/fixture evidence.
- [ ] Includes active profile, HTTP mode, or messaging adapter.
- [ ] Links to raw reports and relevant logs.
- [ ] Distinguishes `FAIL`/`SKIPPED`/`NOT GENERATED`.
- [ ] Links to MRE or reproduction command.
- [ ] MRE preserves original matchers and failure mechanism.
- [ ] MRE pins dependencies/stub/Pact versions.
- [ ] Secrets/PII safely redacted.
- [ ] Documents any transformations applied for redaction.
- [ ] Notes local/CI differences if present.
- [ ] Never hand-edits generated artifacts or Pact documents.
- [ ] Another engineer can re-run it and observe the exact same mismatch.

## 36. Case study exercises

### Scenario A — Expected boolean, actual string

Report states only "body mismatch." Consumer and provider disagree on which field failed.

**Analysis:** Collect JSON path, expected/actual types, matcher, serializer, and provider version. Build an MRE with one endpoint/interaction and its DTO; keep the type matcher intact.

### Scenario B — 404 occurring only in CI

Local passes, CI fails. Provider state setup creates the record yet test requests cannot find it.

**Analysis:** Collect datasource/profile, transaction boundaries, server mode, tenant, and fixture ID. The MRE must keep provider state and thread boundaries; check commit/visibility instead of changing status expectations.

### Scenario C — Pact mismatch disappears on rerun

First build fails, second passes. CI uses dynamic provider selectors.

**Analysis:** Save pre-rerun reports, exact Pact revision/provider version, and resolved artifacts. Compare version pairs; pin the pair to reproduce.

### Scenario D — Consumer message test times out

Stub trigger returns success yet projection never changes.

**Analysis:** Reports must separate trigger, dispatch, receive, deserialize, and handler completion. The MRE keeps label, destination, consumer group, correlation ID, and async timeout.

### Scenario E — A generated test was skipped

Build reports 0 failures so the team concludes the provider is verified.

**Analysis:** Collect test reports and skipped/ignored/in-progress statuses. Never count skipped as PASS. Check contract inventory and release policy.

### Scenario F — MRE passes after removing matcher

Developer removes the type matcher so the test turns green.

**Analysis:** The MRE lost the original failure mechanism. Restore the matcher, preserve the baseline reproducer, and build a separate variant if proving the matcher is at fault.

### Scenario G — Report contains Authorization token

CI logs captured raw request headers and got attached to a public ticket.

**Analysis:** Revoke/rotate credentials per incident response, restrict artifact access, and replace the token with a synthetic value. Keep raw evidence in protected storage if still needed.

### Scenario H — MRE fails to reproduce concurrency bug

Original suite ran 8 workers and failed; MRE runs one test sequentially and passes.

**Analysis:** Concurrency is part of the failure condition. Preserve shared resources, scheduling, or minimum parallelism needed to reproduce; record test IDs and timelines.

### Scenario I — Pact Broker selects different Pact than local

Local verifies one Pact revision while CI verifies a newer revision due to branch selectors.

**Analysis:** Record Pact identity/revision, consumer version, branch metadata, and selector policy. Reproduce with the exact revision/provider pair; never tweak selectors to dodge mismatches.

### Scenario J — MRE pulls a stale stub artifact

Provider fixed the contract yet the consumer MRE still fetches an old stub from the local repository.

**Analysis:** Record resolved coordinates/digest and `CLASSPATH`/`LOCAL`/`REMOTE` mode. Publish/pin the new artifact, re-run, and preserve both old and new reports to show the input change.

## Conclusion

A solid matching report connects **interaction, expectation, observation, versions, provider state, and execution outcome**. A solid MRE keeps the exact matchers, adapters, fixtures, and environmental conditions triggering the failure while stripping everything unrelated so others can reproduce it with one clear command.

In Java/Spring contract testing workflows, preserve raw Pact/SCC reports before rerunning, record exact consumer/provider/stub versions, distinguish failed tests from skipped or not-generated tests, and redact payloads without breaking semantics. Once fixed, re-run the exact same MRE and then run an appropriate regression scope. That moves teams from vague CI alerts to concrete evidence, reproducible examples, and reviewable fixes.
