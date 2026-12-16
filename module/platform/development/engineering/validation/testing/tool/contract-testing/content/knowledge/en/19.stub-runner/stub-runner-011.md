# Diagnosing Missing, Mismatched, or Unverified Stubs

In consumer contract tests, Spring Cloud Contract Stub Runner is responsible for locating stub artifacts, starting HTTP stub servers, and exposing endpoints for consumer clients. When tests fail, three distinct issues are frequently lumped together as "the stub isn't working":

1. **Missing stub:** the artifact cannot be found, cannot be downloaded, or no corresponding server started.
2. **Mismatched stub:** the server is running, yet consumer requests match no mapping—or match the wrong mapping and return an unexpected response.
3. **Unverified stub:** the artifact exists and consumer tests may even pass, yet no evidence proves the provider implementation passed tests against that contract.

These three situations have completely different root causes and fixes. If Stub Runner fails to resolve an artifact, investigate coordinates, versions, and repositories. If HTTP requests fail to match, compare method, path, query, headers, and body. If an artifact is unverified, inspect provider verification and publication pipelines—tweaking URLs or adding WireMock mappings will never supply missing evidence.

This lesson belongs to the **Stub Runner** chapter of the practical module automating Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract. It covers layered diagnostics from dependency resolution to HTTP matching and verification provenance, targeted use of logs/reports, verifying artifact coordinates, distinguishing test-setup bugs from incompatibilities, and establishing reproducible recovery workflows. Annotation/property syntax varies by SCC version; align examples with your project's pinned release train and dependencies.

## 1. Classify the failure before fixing

Start by asking: **Did Stub Runner resolve the artifact, start the server, and receive the request?**

| Failure category | Common symptoms | Evidence to gather |
|---|---|---|
| Missing stub / resolution failure | Artifact not found, download error, repository 401/404, no port | Dependency coordinates, resolver logs, repository URL, resolved version |
| Stub server fails to start | Artifact resolved yet startup/port failed | Stub Runner startup logs, port allocation, WireMock startup error |
| Request mismatch | Server running yet returns 404 or unmatched request | Actual request, mapping, mismatch report |
| Wrong mapping matched | Response returned with unexpected status/body | All competing mappings, priorities, request matchers |
| Stale stub | Consumer gets old response despite provider contract changes | Artifact version, resolved cache, contract commit/digest |
| Unverified stub | Stub JAR exists, consumer tests green, no provider verification report | CI runs, generated test count, test reports, publication gate |
| Wrong target | Tests hit live provider or wrong port | Base URL, Stub Runner port, HTTP client configuration |

Do not start by writing extra mappings. First determine whether failure happened during **artifact resolution**, **server startup**, **HTTP matching**, or **verification provenance**.

### 1.1. A short diagnostic flow

```text
Consumer test fails
  |
  +--> Did Stub Runner resolve the requested artifact?
  |       |
  |       +-- No -> coordinates / version / repository / auth / cache
  |       |
  |       +-- Yes
  |            |
  |            +--> Did the stub server start and expose a port?
  |                    |
  |                    +-- No -> startup / port / mapping parse / dependency
  |                    |
  |                    +-- Yes
  |                         |
  |                         +--> Did the consumer request reach that port?
  |                                |
  |                                +-- No -> base URL / client config / proxy
  |                                |
  |                                +-- Yes -> request matching / wrong mapping
  |
  +--> Separately: is this artifact backed by provider verification evidence?
```

The final check is independent. Consumer tests can pass against a stub even if provider verification never ran.

## 2. Stub not found: check artifact coordinates

Stub Runner does not locate stubs by service display name. It resolves artifacts by coordinates, typically consisting of:

- Group ID.
- Artifact ID.
- Version.
- Classifier, usually `stubs`.
- Extension/package type.
- Stub repository mode and repository configuration.

Illustrative coordinates:

```text
com.example.platform:orders-api:1.4.2:stubs
```

If the producer published `orders-api` version `1.4.2` while the consumer requests `1.4.1`, Stub Runner will not guess that a newer version should substitute. Likewise, never assume default classifiers match across every build.

### 2.1. Cross-checking publisher and consumer

| Component | Producer publication | Consumer Stub Runner |
|---|---|---|
| Group ID | Published namespace | Must match |
| Artifact ID | Stub artifact name | Must match |
| Version | Published version | Resolved version |
| Classifier | E.g. `stubs` | Must match convention |
| Repository | Upload destination | Search target for Stub Runner |
| Credentials | Publish permissions | Read/download permissions |
| Package | Actual stub JAR | Expected extension/resolver |

Verify coordinates directly from build outputs or CI publication logs. Never guess artifact IDs from service names or swap versions arbitrarily just to grab some JAR.

### 2.2. Consumer declaration example

Common annotation configuration:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {
    // Consumer test using Stub Runner.
}
```

This follows common SCC conventions; coordinate syntax, annotations, and packages must match your project version. Port `0` typically enables dynamic ports in corresponding Stub Runner setups. If your version uses a different DSL/property structure, follow that version's documentation.

Common mistakes:

- Off-by-one character typo in group or artifact ID.
- Requested consumer version has not been published yet.
- Classifier mismatches the actual artifact.
- Producer published application JAR while consumer requests stub JAR.
- Consumer uses a stale version in properties or test annotations.
- Repository URL missing from test runtime configuration.
- Repository credentials configured for Gradle yet never passed to Stub Runner's resolver.

## 3. Choosing the right Stub Runner mode and repository

SCC Stub Runner can locate artifacts from different sources, typically local repository, remote repository, or classpath. Exact mode names and properties depend on version.

| Source | When suitable | Common errors |
|---|---|---|
| Local repository | Developer installed stub artifact in local Maven repo | JAR not installed, local cache holds stale version |
| Remote repository | CI/consumer repo fetches artifacts from repository manager | URL/auth/network/metadata errors |
| Classpath | Stub resources packaged on test classpath | Missing resources or wrong package paths |

Do not assume local mode searches inside the producer's build output directory automatically. Artifacts must be published/installed in the layout expected by the resolver. Nor should you assume remote mode reuses Gradle dependency credentials; some setups use separate resolvers/clients.

### 3.1. Checking repository access

On 401/403 log errors:
- 401 usually indicates missing, wrong, or expired credentials.
- 403 usually indicates authenticated identity lacks read permissions for that artifact.
- Never open the repository to anonymous access just to make tests pass.
- Never put passwords or tokens in source, command history, or CI logs.

On 404 errors:
- Verify group/artifact/version/classifier.
- Verify repository path and metadata.
- Confirm the artifact actually published cleanly.
- Distinguish a missing artifact from a wrong repository endpoint.

On timeouts/TLS/DNS errors:
- Check runner network, proxy, certificate trust, and DNS.
- Use bounded retries for transient outages.
- Never silently switch versions, as doing so hides publication failures.

### 3.2. Inspecting the resolved dependency/artifact

During debugging, log the exact artifact Stub Runner resolved—not just what developers assume is configured. In Gradle, inspect dependency resolution or repository logs per project setup; in Maven, inspect effective dependency/repository configurations. These are practitioner checks inside the project, not conclusions inferred solely from annotations.

## 4. Distinguishing missing artifacts from stub server startup failures

An artifact may resolve cleanly yet fail to start a server.

Common causes:

- Stub JAR lacks mapping files in the expected layout.
- Mapping JSON fails to parse.
- Fixed port is already bound by another process.
- Stub Runner failed to launch the expected number of servers/IDs.
- Incompatible dependencies between Stub Runner and WireMock integration.
- Test context closed before consumer tests ran.
- Server startup exception masked by another context initialization error.

### 4.1. Reading logs by milestone

Look for events in order:

1. Stub artifact coordinates requested.
2. Artifact resolved/downloaded.
3. Mapping files discovered and loaded.
4. Stub server created.
5. Port bound.
6. Stub Runner announces port per producer ID.
7. Consumer test starts.

If logs stop at step 2, do not debug HTTP request matching. If mapping loading fails at step 3, do not edit client base URLs. If the server bound a port yet clients fail to connect, inspect target URLs and lifecycles.

### 4.2. Fixed vs. dynamic ports

Dynamic ports prevent collisions across test processes and CI workers. Consumers should fetch ports from Stub Runner APIs/annotations rather than hardcoding `8080` or `8090`.

Example:

```java
@StubRunnerPort("orders-api")
int ordersStubPort;

@Test
void usesTheResolvedStub() {
    String baseUrl = "http://localhost:" + ordersStubPort;
    // Construct the real client with baseUrl and send request.
}
```

The producer ID passed to `@StubRunnerPort` must match the ID/coordinate mapping recognized by your Stub Runner version. If the port stays uninjected, inspect test lifecycles and annotation scanning.

## 5. Requests reach the server yet fail to match mappings

This differs from "stub not found." The stub server is running properly, yet requests match no mapping. WireMock-compatible servers generally return 404 for unmatched requests, accompanied by closest-near-miss diagnostics if logging/extensions are enabled.

Expected mapping example:

```http
GET /api/orders/ord-100
Accept: application/json
```

Actual request sent by consumer:

```http
GET /orders/ord-100
Accept: application/json
```

The server received the request, yet the path lacks the `/api` prefix. Redownloading the JAR will not fix this while the mapping stays right and the request stays wrong.

### 5.1. Comparing request components one by one

| Component | Contract/stub | Actual request | What to check |
|---|---|---|---|
| Method | GET | POST | Client method annotation/builder |
| Path | `/api/orders/ord-100` | `/orders/ord-100` | Base path/context path |
| Query | `status=CONFIRMED` | `status=confirmed` | Case/value semantics |
| Header | `Accept: application/json` | `Accept` missing | Client interceptor |
| `Content-Type` | `application/json` | `application/json;charset=UTF-8` | Matcher/media type |
| Body | `orderId=ord-100` | `orderId` missing | Serializer/DTO mapping |

Do not compare raw URLs alone. Query parameters may vary in ordering; repeated, missing, and empty parameters carry distinct semantics.

### 5.2. Checking base URL and path composition

A client may configure a base URL already containing `/api` while the method path adds `/api/orders`, producing `/api/api/orders`. Another client may rely on a reverse proxy to add a prefix that stub mappings do not model.

Log the final URI emitted by the HTTP client. When consumer tests use the production client bean, swap only the base URL to Stub Runner's port while keeping path construction and interceptors intact.

### 5.3. Trailing slashes and encoding

`/orders/ord-100` and `/orders/ord-100/` are not always treated as identical by matchers. Path variables with special characters also require consistent encoding. Check:
- Trailing slashes.
- `%2F` vs. `%252F`.
- Spaces and `+` signs.
- Unicode.
- Query values containing `&` or `=`.
- Automatic client encoding vs. manual string concatenation.

Never loosen matchers into overly broad regexes accepting arbitrary paths. Mappings must reflect the published API boundary.

## 6. Query parameters: missing, empty, duplicate, and default

Stubs can fail to match due to differences in query serialization:

```text
?status=CONFIRMED
?status=confirmed
?status=
(no status parameter)
?tag=java&tag=spring
?tag=java,spring
```

These forms are not necessarily equivalent. Spring controllers may bind repeated params into lists, whereas comma-separated values need custom conversion. Empty parameters also differ from absent parameters; server-side defaults do not imply consumers sent identical requests.

On mismatches:
1. Inspect actual query names and values.
2. Check whether parameters repeat.
3. Check empty/missing/null handling.
4. Check whether defaults are appended client-side or applied server-side.
5. Relax matching rules only when the API genuinely accepts those variants.

## 7. Headers and bodies: right mapping path, yet still 404

Stub mappings often enforce header and body matchers. Failing any single condition prevents matching.

Headers commonly causing failures:
- `Accept`.
- `Content-Type`.
- `Authorization`.
- `X-Tenant-Id`.
- `API-Version`.
- `Accept-Language`.
- `Idempotency-Key`.

Body matching may depend on:
- Required/missing fields.
- String/number/boolean types.
- JSON paths.
- Exact values or regex/type matchers.
- Array ordering.
- Explicit `null` vs. absent fields.

Example contract request body:

```json
{
  "customerId": "cust-123",
  "amountMinor": 12500
}
```

Consumer sends:

```json
{
  "customerId": "cust-123",
  "amountMinor": "12500"
}
```

JSON numbers and JSON strings have distinct types. When a contract requires a number, the fact that provider code parses strings on another endpoint does not make the stub accept strings.

### 7.1. Authorization should not be dropped casually

If the production client attaches tokens via an interceptor while consumer tests build a different client, requests to the stub lack the header. Conversely, stub mappings may omit auth while the real provider requires it. Decide explicitly whether auth belongs in the protected contract interaction; never store real tokens in contracts or stub artifacts.

### 7.2. Tenant headers and isolation

If providers route data by tenant, mappings/tests must represent the tenant context consumers send. Dropping `X-Tenant-Id` from tests hides wrong-tenant bugs. Use fake tenant IDs and isolated provider states; never use real customer data.

## 8. When mappings have multiple conditions or match the wrong stub

One request can match multiple mappings if matchers are overly broad or overlap. The server then picks a response based on priority/order rules of the WireMock-compatible engine and generator config.

Example of two mappings:

```text
Mapping A: GET /api/orders/ord-100
Mapping B: GET /api/orders/.*
```

If broad mapping B holds higher configured priority, it can return a default response before specific mapping A gets selected. Consumers receive unexpected statuses/bodies even though requests appear contract-valid.

Investigate:
- List all mappings matching the same method/path.
- Compare exact/regex/path-template matchers.
- Check priority/ordering if supported by the mapping engine.
- Hunt for catch-all mappings.
- Check request headers/bodies disqualifying the specific mapping.
- Confirm the artifact version contains only expected mappings.

Prefer exact paths and narrow matchers for critical behaviors. Use catch-alls deliberately for fallbacks/error handling without letting them shadow specific interactions.

## 9. Distinguishing wrong responses from unmatched requests

When tests report unexpected statuses or bodies, determine whether:
- The request unmatched and got a default 404?
- The request matched a different mapping?
- The request matched the right mapping yet the response fixture is wrong?
- The consumer client hit the live provider instead of the stub?
- A client decoder/interceptor transformed the response?

Examples:
- HTTP 404 from a stub usually points to an unmatched request, though it could also be an intentional 404 response mapping.
- HTTP 200 with an old body can come from stale artifacts or matching the wrong mapping.
- HTTP 500 can come from stub server startup/runtime errors or an explicit 500 response mapping.
- Connection refused usually indicates port/server lifecycle issues, not request matchers.

Inspect the **request journal/near-miss report** or mock server diagnostics. Never guess root causes from HTTP status codes alone.

## 10. Stale stubs or unexpected versions

A consumer may download a stub yet receive an older version:

- Annotation pins `1.4.1` while producer already published `1.4.2`.
- Version property overridden by another profile.
- Local repository holds an old JAR under the same version.
- Remote repository rejects redeploys while the pipeline assumes it updated.
- Dynamic/latest selectors resolve differently between local and CI.
- Gradle/Maven caches retain previously resolved artifacts.
- Tests run with a different classifier.

### 10.1. Log resolved coordinates in test output

Every critical consumer test should identify:
- Producer artifact coordinates.
- Resolved version.
- Classifier.
- Repository/mode.
- Stub Runner server port.
- Consumer CI build/commit.
- Contract artifact digest or metadata if tracked.

Do not log merely "orders stub started." Record exact identities for reproducibility.

### 10.2. Never overwrite the same version

If a producer published stub `1.4.2` and later wants to alter mappings, publish a new version. Different contents under the same immutable coordinate break reproducibility, cause inconsistent cache behavior, and sever verification evidence from artifacts.

If repositories allow redeploying snapshots, understand snapshot metadata semantics thoroughly. For release artifacts serving as evidence, enforce immutable versions/digests.

## 11. Stub exists yet remains unverified

This is the most dangerous failure mode because consumer tests may stay green. Distinguish:

| State | Meaning |
|---|---|
| Contract source exists | Interaction description exists |
| Stub mappings generated | Requests/responses can be simulated |
| Stub JAR published | Consumers can download artifact |
| Consumer test PASSES | Client works with the used stub |
| Provider verification PASSES | Provider build tested against contract interactions |
| Verified publication gate PASSES | CI guarantees stub artifact published only after passing verification |

The first three rows alone never prove provider compatibility. Nor do passing consumer tests replace provider verification.

### 11.1. Causes of missing evidence

- Generated provider tests were never created.
- Wrong contract DSL directory.
- JUnit engine failed to discover tests.
- Test task skipped or filtered out generated classes.
- CI used `continue-on-error` and published anyway.
- Provider verification failed yet artifact publication wasn't blocked.
- Stubs built from a different commit than the commit running provider tests.
- Same artifact version overwritten.
- Test reports not archived or not linked to provider builds.
- Contract selection omitted deployed interactions/consumers.
- Tests ran 0 interactions while the job reported success.

### 11.2. How to verify verification evidence

Collect evidence from the producer pipeline:
1. Verified commit/contract revision.
2. Provider application build/version.
3. Generated test sources and discovered test count.
4. JUnit XML/Gradle test reports.
5. Confirmation tests were not skipped.
6. Provider test outcome PASS.
7. Published stub artifact coordinates/digest.
8. CI gate confirming publication depended on passing tests.

Never rely solely on the JAR name or a README saying "verified." Without evidence, classify the artifact as a **generated stub with unconfirmed verification**.

## 12. Stub Runner vs. Pact: never mix artifacts or evidence

The module covers both Pact and SCC. Distinguish:

| Aspect | SCC Stub Runner | Pact |
|---|---|---|
| Stub source | SCC DSL generates WireMock-compatible mappings | Pact interactions generated by consumer tests |
| Consumer runtime | Stub Runner starts stubs from artifacts | Pact mock server serves interactions |
| Provider verification | Generated tests from SCC DSL | Pact provider verifier replays Pacts |
| Artifact exchange | Stub JAR in Maven/Ivy repo or classpath | Pact Broker stores Pacts and verification records |
| Evidence | Provider test reports + publication gate | Verification results linked to participants/versions in Broker |
| Deployment gate | Per organizational release policy | Broker supports `can-i-deploy` with matching records |

A passing Pact consumer test proves only that the client matches the Pact mock server. Provider verification proves the provider satisfies selected Pacts. Likewise, a generated SCC stub JAR carries no provider evidence by default.

Never upload an SCC stub JAR pretending it is a Pact. Never infer Broker verification records from a generated stub artifact. The two workflows can complement each other while keeping origins and evidence distinct.

## 13. Ordered diagnostic workflow

Follow this order to avoid changing multiple layers simultaneously.

### Step 1 — Identify the test target

Record:
- Test class/method.
- Consumer participant.
- Provider/stub ID.
- Base URL/port.
- Stub Runner mode.
- Expected artifact version.

### Step 2 — Verify artifact resolution

- Did Stub Runner log coordinates?
- Did the repository return the artifact?
- Are classifier and version right?
- Does the artifact contain mapping files?
- Are there auth, TLS, DNS, or metadata errors?

### Step 3 — Verify server startup

- Did the server bind a port?
- Was the port injected into the test?
- Does the test context keep the server alive during requests?
- Any mapping parse or startup exceptions?

### Step 4 — Verify requests reach the right server

- Does the consumer client base URL use Stub Runner's port?
- No accidental calls to live/staging providers?
- Any proxy or environment variable overrides?
- What is the final URI?

### Step 5 — Compare requests to mappings

Compare method, path, query, headers, body, and matching rules. Inspect request journals/near misses if available.

### Step 6 — Inspect response mappings

Confirm which mapping matched, what status/headers/body it returns, and whether competing mappings exist.

### Step 7 — Verify version and provenance

Log resolved coordinates/digests; confirm provider verification ran on the exact contract revision and stubs published only after PASS.

### Step 8 — Reproduce once in a narrow scope

Rerun the single failing consumer test/interaction after logging resolved versions and requests. Never change contracts, matchers, dependency versions, and base URLs at the same time.

## 14. Java/Spring example: consumer calls the wrong port

A test annotated with Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {

    @StubRunnerPort("orders-api")
    int ordersPort;

    @Autowired
    CheckoutOrderClient client;

    @Test
    void loadsOrder() {
        // Client must have its base URL configured to the stub server.
        OrderDto order = client.find("ord-100");
        assertEquals("CONFIRMED", order.status());
    }
}
```

Suppose `CheckoutOrderClient` still holds `http://orders-api:8080` from application test properties while Stub Runner opened dynamic port `49152`. The test misses the stub and may:
- Fail with `Connection refused` if the hostname does not exist.
- Call an unrelated service if the hostname resolves.
- Falsely pass if staging returns matching data.

The fix is injecting the port into test client configuration or properly overriding the base URL. Never hardcode arbitrary ports in source and never allow fallbacks to production/staging.

### 14.1. Configuring base URL for tests

Conceptually via property overrides or test beans:

```java
@TestConfiguration
class StubTargetConfiguration {

    @Bean
    @Primary
    OrdersApiProperties ordersApiProperties(int port) {
        return new OrdersApiProperties("http://localhost:" + port);
    }
}
```

This skeleton depends on project property design; injecting the port may need lifecycle-aware wiring because ports exist only once Stub Runner starts. Use your SCC version's API/property support to wire in the right order. The goal is making the consumer client use the dynamic port—not copying the snippet verbatim into every application.

## 15. Mismatch example: path and headers

Contract stub expects:

```http
GET /api/orders/ord-100
Accept: application/json
X-Tenant-Id: tenant-10
```

Actual request:

```http
GET /orders/ord-100
Accept: application/json
```

Two discrepancies:
1. Path lacks `/api` prefix.
2. `X-Tenant-Id` header is missing.

Workflow:
- Inspect client base URL and method path to locate the dropped prefix.
- Check whether the tenant interceptor is registered in the consumer test context.
- Confirm the contract genuinely requires the tenant header.
- Use the production client bean with only the base URL swapped to Stub Runner's port.
- Rerun the interaction and inspect the request journal.

Never alter the stub to `/orders/...` and delete tenant matchers if consumers must call a tenant-scoped endpoint.

## 16. Stale artifact example: tests run against an old stub version

Situation:
- Consumer pins `orders-api:1.4.1:stubs`.
- Provider added `currency` in contract `1.4.2`.
- Consumer tests still receive responses lacking `currency`.
- Team assumes Stub Runner failed to pull the new artifact.

First verify which version the consumer actually requested. If tests pin `1.4.1`, Stub Runner is obeying configuration. Decisions required:
- Does the consumer need the new contract?
- Has provider `1.4.2` been verified and published?
- Should the consumer bump its dependency version?
- Do production consumers still rely on the old contract?

Never change versions mid-debug without logging resolved coordinates. If testing both versions, create explicit test scenarios pinning each artifact.

## 17. When generated stubs publish despite failing provider verification

A broken pipeline structure might look like:

```text
generateContractTests
verifierStubsJar
publish
test (optional / allowed to fail)
```

If publication runs before tests or test failures do not fail the job, stub artifacts still become downloadable. Green consumer tests reflect only stub mappings, not provider behavior.

A safer policy-aligned release flow:

```text
Resolve contract source revision
  -> Generate provider tests
  -> Compile and discover generated tests
  -> Run provider verification
  -> Confirm required tests PASS and are not skipped
  -> Generate/package stubs from the same contract revision
  -> Publish immutable artifact
  -> Record artifact coordinates and verification run
```

Actual task names/order depend on Gradle plugin version and build setup. Wire explicit task dependencies and gates rather than relying on incidental execution order. When provider tests fail, keep candidate artifacts unverified and block publication per policy.

### 17.1. Zero tests must fail the evidence gate

A CI job can exit 0 when zero tests are discovered. Whenever expected contract count exceeds zero, check generated test counts or report summaries and fail the gate if zero interactions executed outside explicitly approved exemptions.

### 17.2. Contract source and stub artifact must share the same revision

If CI verifies commit A while later generation/packaging runs on working-tree commit B, verification evidence no longer covers artifact B. Enforce clean checkouts, immutable commit references, and artifact digests to bind them together.

## 18. Logs needed for fast diagnostics

Structured diagnostic logs should capture:

| Field | Example | Why needed |
|---|---|---|
| Consumer test | `CheckoutOrderClientTest.loadsOrder` | Locates test |
| Provider ID | `orders-api` | Identifies stub server |
| Coordinates | `com.example.platform:orders-api:1.4.2:stubs` | Traces artifact |
| Repository mode | `REMOTE` | Identifies resolution source |
| Resolved version/digest | `1.4.2 / sha256:…` | Spots stale/overwritten artifacts |
| Stub port | `49152` | Verifies target |
| Request method/path | `GET /api/orders/ord-100` | Matches against mapping |
| Query/header summary | Redacted values | Spots mismatches |
| Matched mapping ID | `orders-get-by-id` | Identifies response source |
| Provider verification run | CI run/commit/provider version | Checks evidence |
| Publication status | `PUBLISHED_AFTER_PASS` | Audits gate |

Never log tokens, passwords, sensitive cookies, PII, or raw bodies containing customer data. Use correlation IDs and redaction. Good diagnostics enable request comparison without turning logs into secret storage.

## 19. Error matrix and first remedial action

| Symptom | Error category | First action |
|---|---|---|
| Artifact not found | Missing stub | Verify coordinates/version/classifier/repository |
| 401 downloading stub | Repository auth | Check secrets/identity/read permissions |
| 403 downloading stub | Repository authorization | Grant read permission for that artifact |
| Timeout/DNS/TLS | Repository/network | Check runner/proxy/certificates |
| Mapping file parse error | Corrupt stub package | Check JAR contents/generator/version |
| Port already in use | Startup | Use dynamic ports and isolate test contexts |
| Connection refused | Server/target | Confirm startup and port injection |
| HTTP 404 unmatched | Request mismatch | Inspect request journal/near misses |
| HTTP 200 wrong body | Wrong mapping/stale artifact | Check mapping priority and version |
| Tests hit staging | Wrong target | Override base URL and block fallbacks |
| Old stub version | Version/cache | Check resolved coordinates; use immutable versions |
| Consumer PASS, provider drift | Missing provider evidence | Inspect provider verification gate |
| Stub published after provider FAIL | Broken CI gate | Block publication and fix task dependencies |
| Provider test count 0 | Test discovery/contract selection | Check generated sources/reports |
| Missing provider verification report | Evidence retention/gate | Archive reports tied to commit/build/artifact |
| Matches every request | Overly broad matcher | Tighten path/query/header/body matchers |
| Matches another mapping | Mapping overlap/priority | Inspect all mappings and request conditions |

## 20. Diagnosing by HTTP status and connection errors

Status codes are symptoms, not root causes on their own:

| Outcome | Possible interpretation | How to distinguish |
|---|---|---|
| DNS error | Host failed to resolve | Request never reached stub |
| Connection refused | Nothing listening on port | Startup/port/target |
| Timeout | Slow server/network or hung request | Check stub health and request journal |
| 404 | Unmatched request or intentional 404 mapping | Read near-misses and mapping ID |
| 405 | Path matched yet method unsupported, or 405 mapping | Compare method and response source |
| 401/403 | Mapping requires auth or intentionally returns error; or hitting live provider | Verify target and mapping |
| 415 | `Content-Type` mismatch or declared response | Compare `Content-Type`/body |
| 406 | `Accept` negotiation or mapping condition | Compare `Accept` |
| 500 | Stub runtime/mapping error or intentional 500 response | Inspect server logs and matched mapping |

If a test uses Stub Runner yet actually targets the live provider, status codes reflect the provider. Always confirm target host/port before investigating mappings.

## 21. Habits that obscure root causes

Avoid these shortcuts while debugging:

- Switching to `latest` when unsure of the current version.
- Adding a fallback URL to staging when the stub fails to start.
- Removing all header/body matchers so every request passes.
- Adding a catch-all mapping returning 200.
- Allowing failing tests while still publishing "verified" artifacts.
- Relying on local artifacts from unknown commits.
- Clearing caches/repository state before recording resolved coordinates.
- Rerunning parallel tests on a shared fixed port.
- Modifying consumer DTOs to accept invalid payloads without verifying API semantics.
- Calling a generated stub "verified" merely because the JAR exists.
- Disabling security filters or tenant matchers to silence 401/403 without understanding the protected behavior.

A clean debugging step states one hypothesis, baseline evidence before the change, and observed outcome afterward. Changing multiple variables simultaneously hides which fix actually worked.

## 22. Recovery procedure after fixing

Once you pinpoint the cause, recover by category:

### If the stub was missing
1. Fix coordinates/version/repository/auth.
2. Confirm the right artifact resolves.
3. Log resolved coordinates/digest.
4. Rerun consumer tests against the right artifact.

### If the stub server failed to start
1. Fix mapping packaging/dependencies/port setup.
2. Confirm startup logs and port binding.
3. Confirm lifecycle stays active across requests.
4. Rerun a focused test.

### If requests failed to match
1. Capture the actual request.
2. Compare method/path/query/headers/body.
3. Fix the client or contract per API semantics.
4. Regenerate stubs from contract source if the contract changed.
5. Rerun consumer tests.

### If the stub was unverified
1. Identify contract source revision and provider build.
2. Generate and discover generated provider tests.
3. Run under the right test mode/base class/fixtures.
4. Confirm required tests PASS with zero skips and non-zero test count.
5. Package stubs from the same revision.
6. Publish an immutable new artifact past the gate.
7. Bump consumer version deliberately.

Never substitute passing consumer tests for provider verification.

## 23. Exercise: identifying the right failure class

### Scenario A — Stub not found

Logs show the consumer requests `orders-api:1.4.2:stubs`, and the repository returns 404. The provider already published `1.4.1`.

**Conclusion:** missing stub at requested coordinates. Confirm the intended version; publish `1.4.2` if ready or deliberately update the consumer. Never fall back silently to `1.4.1` without logging.

### Scenario B — Server runs yet returns 404

Stub Runner logs confirm port binding. Request journal records `GET /orders/ord-100`, while mapping expects `GET /api/orders/ord-100`.

**Conclusion:** request path mismatch. Inspect client base URL and path composition.

### Scenario C — Wrong response despite right path

Two mappings both match `GET /api/orders/ord-100`; a catch-all mapping returning a default body wins.

**Conclusion:** mapping overlap/priority. Tighten matchers or adjust priorities rather than adding an even broader third mapping.

### Scenario D — Green tests while provider removed a field

Consumer uses a stubs JAR built from an old contract. The new provider lacks `orderId`, and no provider verification report exists for the new build.

**Conclusion:** stale artifact and missing evidence. Create new contract/provider verification, gate publication, and upgrade the stub version.

### Scenario E — Generated provider tests report 0 tests

Gradle build is green, yet test reports show zero generated contract interactions.

**Conclusion:** unverified. Inspect DSL directory, generation, source sets, test discovery, and filters. Block the verified label.

### Scenario F — Stub works only on a developer's laptop

Developer installed the stub into local repository; CI remote repository lacks the artifact.

**Conclusion:** local state masking missing publication. Publish the artifact to a shared repository or configure explicit classpath artifacts; never rely on local caches.

### Scenario G — Request missing tenant header

Mapping requires `X-Tenant-Id`, yet the test client skips the interceptor.

**Conclusion:** test client configuration diverges from production client. Rewire beans/interceptors properly and preserve the tenant contract requirement if it reflects real behavior.

### Scenario H — Stub Runner started yet consumer calls live provider

Client reads its base URL from environment variable `ORDERS_API_URL`, ignoring test property overrides.

**Conclusion:** wrong target. Log host/port, fix property injection, and add assertions ensuring tests can never silently hit live URLs.

## 24. Checklist before concluding an issue is fixed

- [ ] Classified failure accurately as resolution, startup, request matching, version, or verification provenance.
- [ ] Artifact coordinates specify accurate group/artifact/version/classifier.
- [ ] Repository mode and URL match local/CI context.
- [ ] Credentials carry read permissions without exposing secrets.
- [ ] Resolved artifact version/digest logged.
- [ ] Stub JAR contains mappings and parses cleanly.
- [ ] Stub server binds port cleanly with stable lifecycle.
- [ ] Consumer client uses the Stub Runner-assigned port.
- [ ] Tests cannot fall back to staging/production providers.
- [ ] Request method/path/query/headers/body compared against mapping.
- [ ] Missing/empty/duplicate query semantics preserved.
- [ ] `Content-Type`/`Accept`/auth/tenant conditions tested intentionally.
- [ ] No overlapping/catch-all mapping shadows specific mappings.
- [ ] Response status/body originate from the expected mapping.
- [ ] Contract/stub version is neither stale nor overwritten.
- [ ] Generated provider tests generated and discovered.
- [ ] Interaction count matches expectations, never accidentally 0.
- [ ] Provider verification PASSES on the matching provider build and contract revision.
- [ ] Stub artifact packaged from the exact verified contract revision.
- [ ] CI blocks publication on verification failures/skips/missing evidence.
- [ ] Artifact version/digest immutable and traceable.
- [ ] Consumer tests exercise real clients and assert true behavior.
- [ ] Pact Broker evidence not confused with SCC stub artifacts.
- [ ] Logs/reports provide diagnostic detail with credentials/PII redacted.

## Conclusion

When Stub Runner reports missing stubs, unmatched requests, or unverified artifacts, address them across three separate layers. **Missing stubs** are coordinate, version, repository, credential, or packaging issues. **Mismatched stubs** are request-target and matching-rule issues: method, path, query, headers, body, encoding, or mapping overlap. **Unverified stubs** are provenance issues: generated provider tests didn't run or pass, artifacts came from different revisions, or CI published without evidence.

In Java/Spring, the chain of trust must link contract DSL, generated provider verification, immutable stub artifacts, and consumer tests using the right Stub Runner port and version. Stub Runner decouples consumer tests from provider runtimes, yet never verifies providers on its own. Record resolved coordinates, request diagnostics, and provider test reports; label an artifact verified only when corresponding provider evidence exists and the publication gate enforced it. This discipline fixes the right layer, avoids relaxing matchers or falling back to live services, and keeps consumer tests fast and reproducible.
