# Distinguishing regular verification runs from webhook-triggered runs

When doing contract testing between two Java/Spring applications, the `checkout-service` team might publish a new Pact to the Pact Broker at 10:00. Meanwhile, `catalog-api`'s CI may run only on provider code changes or on a schedule; the provider might not learn until 10:00 the next day that the consumer needs a new `availability.inStock` field. Configuring a **webhook** on the Pact Broker invokes the provider pipeline as soon as a relevant contract event occurs.

The problem is that **a regular verification run** (*normal/scheduled/change-driven provider verification*) and **a webhook-triggered verification run** (*webhook-triggered verification*) can use the exact same Pact JVM verifier, yet differ in **trigger source, Pact selection approach, feedback purpose, version metadata, and how results are interpreted**. Failing to distinguish them easily causes “false green CI”: a webhook receives HTTP 200 without verifying any Pact, or a webhook run PASSES against a provider build on `main` while a pipeline mistakenly applies that result to deploy a different binary.

This lesson belongs to the **Contract Selection** chapter in the Java/Spring module covering Pact, Pact Broker, Spring Cloud Contract, and CI/CD. The focus is reasoning accurately about Broker events, selectors, Pact URLs, provider verification, pending/WIP contracts, publication, release gates, and webhook security. The objective is designing **two complementary verification tracks**, rather than turning webhooks into an uncontrolled substitute for provider release verification.

## 1. Two run types: same verifier, different triggers and goals

**A regular verification run** is driven by the **provider's lifecycle**: push/PR to the provider repository, merge to `main`, release build, scheduled run, or a controlled manual trigger. The pipeline selects the **relevant Pact set** via Pact source and consumer version selectors, runs the real provider, and publishes results tied to that provider build.

**A webhook-triggered verification run** starts from an **event in the Pact Broker**, typically when a consumer publishes a new Pact and the Broker sees a contract needing provider attention. The Broker sends an HTTP request to a CI/provider integration endpoint; CI validates the event and runs provider verification for the **Pact/relationship the event asks to check**, or a Pact set defined by organizational workflow.

| Comparison dimension | Regular verification run | Webhook-triggered run |
|---|---|---|
| Who initiates it? | Provider CI, schedule, or operator | Broker emits webhook event, CI receives and launches job |
| Timing | Provider code changes or scheduled/release run | Consumer Pact/verification lifecycle emits configured event |
| Primary question | “Does this provider candidate satisfy the consumer set needing protection?” | “Does the current provider satisfy the newly published/needing-verification consumer contract?” |
| Pact scope | Selector set: main, matching branch, deployed/released, WIP... | Usually prioritizes the event-designated Pact; may expand per policy |
| Provider version | Exact build under test/release | Exact provider build the webhook job actually ran; must be explicit |
| Feedback | Provider regression feedback | Fast feedback to consumer team and Broker update |
| Role of pending | Per selector/verifier and Broker configuration | May also apply; never turns mismatch into PASS |
| Meaning of PASS | Selected Pacts PASSED on that build | Pacts executed by the webhook job PASSED on that build |
| Production protection | Must select full deployed/released consumer versions | Insufficient if testing only one new Pact |
| Risk areas | Wrong selectors, stale Pacts, 0 interactions | Duplicate events, spoofed/bad events, wrong build, retries, 200≠PASS |

The two run types **do not require different annotations or matching rules**. The most important difference lies in **orchestration and contract scope**.

## 2. A running scenario with three versions

Suppose `checkout-service` calls `catalog-api` to fetch product pricing:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

The consumer contract in production expects:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  }
}
```

The checkout team adds stock availability display on a feature branch. The new Pact expects:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  },
  "availability": {
    "inStock": true
  }
}
```

Versions at that point in time:

| Entity | Version | Branch/environment | Status |
|---|---|---|---|
| Running `checkout-service` | `c100` | production | Old Pact without availability |
| Feature `checkout-service` | `c101` | `feature/show-stock` | New Pact needing availability |
| Running `catalog-api` | `p200` | production | Does not return availability yet |
| Developing `catalog-api` | `p201` | `feature/add-stock` | Intended to support Pact c101 |

When the consumer publishes `c101`, a webhook can trigger the provider pipeline to run against `catalog-api@p200` or a specific chosen build. If `p200` does not support the new field yet, **a FAIL verification is valuable early feedback**. It does not necessarily mean production provider suffered a regression: running `checkout-service@c100` remains compatible with `p200`.

Conversely, `catalog-api@p201` may PASS verification of Pact `c101` on a feature branch, yet **checkout c101 still cannot deploy** to production while production runs provider `p200`. The release gate must check **the exact version pairs and target environment**.

## 3. Diagram of two complementary tracks

```mermaid
flowchart TD
    A["Consumer CI publishes Pact c101"] --> B["Pact Broker stores contract/version"]
    B --> C["Broker webhook event"]
    C --> D["Webhook receiver authenticates/validates event"]
    D --> E["Enqueue provider verification job"]
    E --> F["Select Pact designated by event"]
    F --> G["Verify against identified provider build"]
    G --> H["Publish result + provider version"]

    I["Provider commit / PR / release CI"] --> J["Select Pacts by selectors"]
    J --> K["Verify protective Pact set for build"]
    K --> L["Publish results + provider version"]

    H --> M["Pact Broker compatibility records"]
    L --> M
    M --> N["can-i-deploy for target environment"]
    N --> O["Deploy and record-deployment when passing"]
```

An organization can run both:

- **Webhook-triggered verification** for fast feedback when consumers change contracts.
- **Regular provider verification** to protect all supported consumers whenever the provider changes or prepares to deploy.

Using only webhooks without re-checking new provider builds can **miss regressions introduced by provider code changes**. Using only scheduled provider CI without webhooks can leave consumer feature branches **waiting slowly for feedback**.

## 4. In Pact Broker, what is a webhook?

A webhook is a configuration telling the **Broker to send an HTTP request** to another system when a qualifying event occurs. The target endpoint can be a CI server, a workflow dispatcher, or an internal adapter service responsible for translating events into jobs.

A webhook may include:

- **Event subscription**: e.g., Pact content changed, new contract requiring verification, or verification-result-related events—exact event types depend on Broker version/features.
- **HTTP request**: method, URL, headers, body/template carrying required info.
- **Authentication**: secret/token or security mechanism supported by Broker and receiver.
- **Target**: provider job or workflow matched to the consumer-provider pair.

Example **illustrative organization-defined webhook payload**, not the Pact Broker's default schema:

```json
{
  "event": "contract_requiring_verification",
  "consumer": "checkout-service",
  "consumerVersion": "c101",
  "consumerBranch": "feature/show-stock",
  "provider": "catalog-api",
  "pactUrl": "https://broker.example.internal/pacts/example-id",
  "deliveryId": "delivery-abc-123"
}
```

**Do not copy the payload above and assume the Broker emits these exact fields.** Pact Broker allows configuring webhook requests/templates in supporting versions/features; exact event names, template variables, authentication options, and available data depend on **actual configuration and version**. When reading a webhook event, the receiver must distinguish **fields supplied by the Broker** from **fields added by pipelines**.

### 4.1. Easily confused event types

Two distinct ideas:

1. **Contract content changed:** a pair's contract content changed relative to previously known content. This is a signal about **content**.
2. **Contract requiring verification published:** a new Pact/version needs provider verification per event rules. This is a signal about the **need to generate verification evidence**.

A new consumer version may publish a Pact with **identical content** to a prior version. If a webhook listens only for *content changed*, no notification may fire even though a **new application version** needs evaluation per policy. Conversely, a *requiring verification* event can fit consumer feedback better, though exact firing conditions depend on Broker metadata, existing results, and configuration.

Never equate both events and conclude “no webhook means all versions are verified.” When designing triggers, decide first whether you want to **react to content changes** or **react to missing verification evidence for a version**.

## 5. Regular verification flow: selecting Pacts with selectors

In regular provider CI, `catalog-api` typically wants to check:

- Pacts of **deployed or released consumer versions** across environments the provider must protect.
- New Pacts on **consumer main branch** to detect upcoming requirements.
- Pacts on a **branch matching the provider feature branch**, when two repos share naming conventions.
- Certain **work-in-progress pacts** if the organization enables that feature.

This is the problem of **selecting a contract set**, not defaulting to “pick the latest file.” Objectives depend on the job.

| Provider job | Pact selectors to consider | Purpose |
|---|---|---|
| `main` on every commit | Consumer main and active versions; WIP when appropriate | Block regressions and get feedback on new demands |
| Provider feature branch | Deployed/released consumers + matching/explicit feature branch | Ensure new code doesn't break old consumers and supports candidate |
| Release candidate | Consumer versions requiring protection in target environments | Pre-deployment evidence |
| Scheduled reconciliation | Explicitly defined selection set, possibly broader | Catch up on missed runs or metadata updates |
| Manual debugging | Specific Pact version and deterministic provider build | Reproduce mismatch; never replaces release gate |

Pseudo-configuration example **expressing intent only**, not JSON accepted directly by Pact JVM:

```json
{
  "provider": "catalog-api",
  "providerVersion": "p201",
  "providerBranch": "feature/add-stock",
  "selectPacts": [
    {"deployedOrReleased": true},
    {"mainBranch": true},
    {"branch": "feature/show-stock"}
  ],
  "includeWipWhenSupported": true
}
```

In real tooling, selectors differ in API/annotations/CLI across Pact JVM/Broker versions. Inspect **actual Pact versions downloaded** and executed interaction counts. A provider job exiting 0 while selecting zero Pacts is **insufficient to prove compatibility**.

## 6. Webhook flow: verifying the exact Pact mentioned by the event

When the Pact Broker announces a new consumer contract needing verification, a straightforward design is **targeted verification**:

1. Receiver accepts the event, authenticates the source, and validates payload.
2. Identify which provider participant owns the job.
3. Extract the **specific Pact reference** (e.g., Pact URL/contract identifier supplied by a valid event).
4. Determine which **provider build/version** serves as the test target.
5. Run the Pact provider verifier against the **specified Pact**, or a selection mode designed for events.
6. Publish verification results tied to the **exact Pact and provider version actually tested**.
7. Deliver job results to team visibility channels, without confusing them with the initial HTTP response.

### 6.1. Pact URL differs from Pact name and branch name

A webhook can supply a specific Pact URL/contract reference. Selecting this way avoids CI receiving an event for `checkout@c101` yet verifying `checkout@c100`'s Pact due to a `latest(main)` selector.

Example:

```text
Event claims:
  consumer = checkout-service
  consumer version = c101
  provider = catalog-api
  contract reference = Pact for c101 -> catalog-api

Wrong webhook job:
  selects latest Pact from consumer main
  runs 7 old interactions
  reports PASS

Correct targeted job:
  resolves intended Pact c101 -> catalog-api
  runs availability interaction
  detects p200 missing availability
```

Still, **do not assume a fixed JVM property like `pactbroker.pactUrl` works in every Pact JVM version**. APIs for selecting Pacts by URL, contract source annotations, Gradle/Maven provider plugins, or invocation mechanisms vary by version. Express the design around the **target contract capability**, then map it to what your project's tooling supports.

### 6.2. Selecting a specific Pact does not mean only one interaction

A Pact URL for a consumer-provider pair can contain **multiple interactions**, not solely the newly changed one. A webhook run may verify the entire referenced Pact, or the organizational workflow may select a subset of interactions if tooling supports it. Never assume one webhook event equals exactly one JUnit test.

### 6.3. A webhook can trigger a broader verification

Some teams choose to have webhooks simply **trigger regular provider CI**, keeping configured selectors and verifying the full Pact set. That is also a valid design if you want to avoid maintaining two Pact source configurations.

In exchange, the job output must be analyzed: was the Pact the consumer just sent actually selected? If not, the webhook only made CI run earlier without **achieving the feedback goal for the new Pact**. Thus, even when running the full suite, verify that the event's contract reference/version appears in the selected set.

## 7. Integrating Pact provider JUnit 5 in Spring Boot

Both regular and webhook runs can share the same provider verification code. Skeleton example:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("catalog-api")
@PactBroker
class CatalogPactProviderVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductRepository products;

    @BeforeEach
    void setupTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("product sku-42 has stock")
    void productHasStock() {
        // Seed only the isolated test database, never touch production.
        products.deleteAll();
        products.save(productFixture("sku-42", 12));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is **skeleton code**, needing imports, repositories, `productFixture` factory, selectors, Broker connection, and dependencies matching your Pact JVM version. `@PactBroker` here illustrates **standard Pact source configuration**. In a webhook-targeted workflow, Pact source/selection may need different configuration when tooling receives an event reference; simply adding a `PACT_URL` environment variable does not make the annotation magically read it.

Parts that should remain identical across both triggers:

- `@Provider("catalog-api")` is a stable participant name.
- `@State` prepares exact data per `given` of the Pact under verification.
- `HttpTestTarget` points to the **Spring Boot provider HTTP runtime** under test, not a consumer mock.
- `context.verifyInteraction()` compares requests/responses against Pact matching rules.
- The test target must be a build candidate with clear identity, not a random server running on localhost.
- Every verification must genuinely run expected interactions, never 0 tests.
- Result publishing must attach the exact provider application version.

### 7.1. Same test code, two input source profiles

You can organize two job wrappers:

```text
provider-verification-regular
  trigger: provider push/PR/release/schedule
  pact selection: selectors for consumer version set
  provider build: SHA of provider commit under test
  publish: results by provider version

provider-verification-webhook
  trigger: authenticated Broker webhook
  pact selection: event-designated Pact or set proven to include it
  provider build: SHA/artifact chosen and tested by webhook job
  publish: results by provider version
```

The difference lies in **orchestration**, without forcing two `@State` implementations or two Spring Boot controller test suites. If the test runner allows parameterizing Pact sources via build profiles, keep one source of truth for fixtures and matching behavior while logging selection mode for debugging.

## 8. Provider version in webhook jobs: the biggest trap

A webhook is usually triggered by a **consumer event**, yet verification still must run against a **specific provider build**.

Example:

```text
Event:
  checkout-service@c101 published Pact

Webhook job runs:
  catalog-api main HEAD = p205

Result:
  Pact c101 verified against provider p205 -> PASS
```

This **does not** prove `catalog-api@p200` running in production supports `c101`. The result applies solely to `p205` if the job actually tested the `p205` binary and published that exact version.

Scenarios to separate:

| Provider build source | What result can answer | What must not be claimed |
|---|---|---|
| Current provider `main` HEAD | Does latest main support the new Pact? | That production supports it if running a different build |
| Provider feature build | Are the two in-development features compatible? | That main/release builds are compatible |
| Production-deployed provider build | Does running build satisfy new Pact in equivalent test env? | That every future app version is compatible |
| Provider release candidate artifact | Does release candidate satisfy selected Pacts? | That another unverified build shares the same outcome |
| Build without immutable identity | Hard to trace conclusions | Should never publish PASS as release evidence |

Ideally, the job knows the **commit SHA, build ID, and/or artifact digest** matching the provider test target. Never take the consumer SHA from the webhook and pass it as `pact.provider.version`: those are two different applications.

### 8.1. Old evidence vs. new evidence

Suppose a webhook event introduces new Pact `c101` while provider verification of `p200` against `c100` still shows PASS. The Broker must not infer `p200` is compatible with `c101` merely because the participant pair matches. A verification result for the exact Pact content/consumer version is needed per the Broker model.

Conversely, if a new consumer version has unchanged Pact content, the Broker can reuse relationships based on the same contract content as supported; that differs from assuming any prior verification applies to brand-new content. Exact rules depend on Broker version and recorded data.

## 9. Publishing verification results: webhook HTTP response is not a test result

**There are three independent milestones** in a webhook run:

1. Broker sends webhook; CI endpoint returns HTTP `2xx`, meaning the request was received/accepted for processing at the HTTP layer.
2. CI job launches Pact provider verification and concludes `PASS`/`FAIL`/`ERROR`.
3. CI/verifier publishes verification results to the Broker with the verified provider version and Pact.

A webhook returning `200 OK` can happen **before the job even starts**. If the CI job later fails due to `@State` or Pact mismatch, the initial HTTP 200 response **does not become a verification PASS**.

Illustrative flow:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant W as Webhook receiver / CI
    participant P as Provider verifier
    C->>B: Publish new Pact c101
    B->>W: HTTP webhook (contract event)
    W-->>B: 202 Accepted (event queued)
    W->>W: Validate and enqueue provider job
    W->>P: Run provider p205 against intended Pact
    P-->>W: Verification PASS / FAIL
    W->>B: Publish result with provider version p205
    B-->>W: Result publication acknowledgment
```

`202 Accepted` here is an **illustrative receiver status code**, not a strict Pact Broker requirement for 202. Remember: **delivery acknowledgment, CI execution, and Broker result publication** are three separate checks.

### 9.1. Illustrative JVM properties

In supporting Pact JVM lines, provider CI typically enables result publication via properties like:

```text
pact.verifier.publishResults=true
pact.provider.version=<immutable-provider-build>
pact.provider.branch=<provider-branch>
```

Confirm exact property names, Broker auth, and Pact selection method for your **actual Pact JVM/CI plugin version**. Never enable publishing by default on a laptop with uncommitted code while tagging it with a released build's version.

### 9.2. Verification FAIL is also a useful signal

If `catalog-api@p200` lacks the `availability` field, the webhook job should record the mismatch clearly. It can publish a FAIL verification result per supported mechanics and notify the checkout team. **Never tweak matchers to turn FAIL into PASS** if the consumer genuinely requires the boolean.

More importantly, how CI decides whether to **mark the job red or allow continuing** can be governed by pending Pact semantics. That **does not alter the content of the verification result**.

## 10. Pending and WIP: applying differently with webhook triggers

In multi-team environments, two mechanisms often appear near webhooks:

- **Pending pacts:** semantics deciding whether a mismatch on a Pact not yet accepted by the relevant provider branch/context should fail the provider build per policy.
- **WIP pacts:** mechanism adding new Pacts into the selection set per Broker/verifier-supported rules so providers get early feedback.

Independent concepts:

| Factor | Question it answers |
|---|---|
| Webhook trigger | Why is the job starting **right now**? |
| Version selector | Which **Pacts** does this job **select**? |
| WIP selection | Are new Pacts outside selectors added? |
| Pending semantics | If a selected Pact mismatches, how does the **CI build handle the failure**? |
| Verification result | Did the provider actually **PASS or FAIL** against which Pact? |
| can-i-deploy | Is the candidate version **compatible with the target environment**? |

A webhook event feeds Pact `c101` into a job; `p200` verifies FAIL, yet pending handling may keep provider main CI unblocked. That remains a **real incompatibility between c101 and p200**, not deployment authorization.

### 10.1. A warning about WIP and targeted webhooks

If a webhook job already selects the **specific Pact** from the event, enabling WIP selection is not necessarily needed; adding WIP to a targeted run can pull in unrelated Pacts, delay feedback, and obscure which event failed. If the webhook is designed to trigger the **regular suite**, WIP can make sense, provided target Pact results are separated from extra Pacts.

Pending/WIP capabilities and behavior vary across Pact Broker, CLI, and Pact JVM versions. Never assume setting a variable like `PENDING=true` enables it; use tool-supported configuration and inspect real results.

## 11. When cannot webhooks replace regular verification?

There are at least four situations:

### 11.1. Provider changes code while consumer publishes no new Pact

`catalog-api` edits a serializer, turning `price.amount` from number to string. Without a new Pact, **there is no consumer-publish webhook** to wake up provider verification. Only regular provider CI running on new commits catches the regression.

### 11.2. One new feature Pact does not represent every production consumer

The webhook checks checkout feature Pact `c101` without checking `shipping-service@s50`'s Pact using `catalog-api` in production. The provider candidate might support checkout while breaking shipping. The release pipeline must still verify **the set of active consumer versions**.

### 11.3. Webhook job ran a build that is not the release candidate

A webhook may run against provider main `p205`; later, release build `p206` changes a dependency or feature flag. PASS on `p205` does not automatically carry over to `p206`.

### 11.4. Delivery failure or missed events

Webhooks may not reach CI due to DNS, proxy, network, quota, expired tokens, or receiver outages. **Safe deployability must never depend entirely on every webhook arriving exactly once.** Regular verification, scheduled reconciliation, and release-time `can-i-deploy` cover missed events.

**Summary:** webhooks optimize for *fast feedback*, while provider CI/release verification protects *candidate builds and real dependency sets*.

## 12. Webhook security: do not turn Pact URLs into arbitrary input

A webhook receiver endpoint is a security boundary. Any request from the Internet or internal network is **untrusted** until authenticated and validated. It may contain URLs, branch names, provider names, or fields attempting to alter commands.

### 12.1. Specific risks

- **Spoofed triggers:** attackers hit the endpoint and exhaust CI resources.
- **SSRF:** the receiver takes a request-supplied `pactUrl` and has the job fetch unauthorized internal addresses.
- **Command injection:** interpolating `branch`, URL, or participant names directly into shell commands without escaping/validation.
- **Secret leakage:** CI logs URLs containing tokens, Authorization headers, or event bodies holding credentials.
- **Privilege escalation:** a webhook from an untrusted consumer triggers a provider pipeline with deploy or repository-write permissions.
- **Resource exhaustion:** bursts of events/retries spawn hundreds of concurrent provider jobs.
- **Replay:** re-sending the same request causes redundant work or publishes results inaccurately if target build changed.

### 12.2. Minimum controls

1. Authenticate source using secrets, tokens, signatures, or Broker/receiver-supported mechanisms; enforce TLS.
2. Scope the endpoint strictly to intended providers/pairs and workflow-required event types.
3. Never fetch arbitrary URLs from requests. If using a Pact URL, validate scheme, host allowlist, path, and trusted Broker origin; better yet, resolve via trusted Broker API contract references rather than arbitrary URLs.
4. Validate participant, version, branch, and event identifiers; never concatenate raw strings into shell commands.
5. Issue CI tokens scoped strictly to reading Pacts and publishing verification results; keep production deploy permissions/secrets out of feedback jobs.
6. Never log credentials; use secret stores and masking.
7. Apply rate limiting, deduplication, and concurrency controls.
8. Reject invalid webhook payloads without launching jobs; log sanitized event metadata.

A webhook endpoint **must never automatically deploy a provider** just because a new Pact arrived. It should enqueue a **verification job**, while deployments pass through a separate release gate.

## 13. Retries, idempotency, and concurrency

Webhooks are typically delivered with **at-least-once semantics or system retries**: in practice, receivers must tolerate duplicate deliveries of the same event and out-of-order arrivals.

### 13.1. Identifying a verification run

A conceptual idempotency key may include:

```text
provider participant
provider build version
Pact contract reference/content digest
verification mode (targeted or regular)
```

If an identical combination is already running or finished with complete evidence, the receiver can avoid wasted duplicate runs per policy. Be careful: if a delayed event arrives after the provider build changed, that is **a different version pair** and must be tested separately; never use consumer version alone as the sole dedupe key.

### 13.2. Multiple events arriving in rapid succession

`checkout-service` publishes `c101` then `c102` in quick succession. You can:

- Keep both runs if c101/c102 have distinct deployment significance.
- Coalesce runs when aiming for *latest branch version* feedback, while logging which build was skipped and verifying release policy permits it.
- Serialize against a shared provider test environment to avoid fixture collisions.
- Use isolated test environments/containers to run in parallel when resources allow.

Never let an older `c101` job publish results under a newer provider SHA `p206` just because branch HEAD moved before execution; jobs must **pin the provider artifact/version at start time**.

### 13.3. Mid-flight failures

Example:

```text
T0: Broker sends webhook, receiver returns 202.
T1: CI job starts and fetches Pact c101.
T2: Provider verifier PASSES against p205.
T3: Publishing verification result fails with 503.
T4: Job marked failed or retried.
```

At T3, a local PASS exists, yet the Broker **has no evidence**. Retry the publish step or re-run the job under control; never report compatibility PASS to the release gate. If a webhook replays after results are already published, idempotency should throttle redundant work without corrupting result history.

## 14. Designing CI jobs clearly for both triggers

An easily maintainable design shares the **provider verification implementation** while exposing two **entrypoints** with distinct policies:

```text
REGULAR JOB
  trigger = provider commit / PR / release / schedule
  input = provider commit SHA + branch + selector policy
  pact selection = approved selector set
  validation = every required Pact/version selected, interactions > 0
  output = verification results + provider version
  gate = CI/release policy for this build

WEBHOOK JOB
  trigger = authenticated event from Pact Broker
  input = contract reference, consumer/provider identity, optional event id
  provider build = pinned SHA or artifact selected by policy
  pact selection = targeted Pact or suite proven to include it
  validation = intended contract actually verified; interactions > 0
  output = result associated with actual provider version and Pact
  gate = fast feedback; NOT an automatic production deployment
```

### 14.1. Pseudo-CI workflow for webhooks

```yaml
name: verify-pact-on-webhook
trigger:
  source: trusted-pact-broker-event
inputs:
  provider: catalog-api
  contract_reference: verified-reference-from-broker
  provider_build: immutable-provider-build
steps:
  - validate_source_and_event
  - pin_provider_artifact
  - resolve_contract_from_trusted_broker
  - run_spring_boot_provider_verifier
  - assert_target_contract_and_interactions_were_run
  - publish_verification_result_with_provider_version
  - confirm_broker_record
  - notify_consumer_and_provider_teams
```

This is **pseudo-YAML describing architecture**, not a valid GitHub Actions, GitLab CI, or Jenkins file. Do not copy it into CI without mapping event authentication, dependency installation, and actual Pact APIs.

### 14.2. Pseudo-CI regular workflow

```yaml
name: verify-provider-on-change
trigger:
  source: provider-push-pr-release-or-schedule
inputs:
  provider_commit: immutable-provider-build
  provider_branch: actual-git-branch
steps:
  - build_and_test_provider
  - select_pacts_for_deployed_released_main_or_matching_branch
  - run_spring_boot_provider_verifier
  - assert_required_contracts_were_run
  - publish_results_for_provider_build
  - confirm_broker_records
  - if_release: can_i_deploy_for_target_environment
```

The regular track enforces **coverage of the selected Pact set**; the webhook track enforces **verifying the exact contract event**. Both require exact versions and publication checks.

## 15. Case where webhook FAILS yet provider main stays green

Suppose:

```text
Production:
  checkout-service@c100
  catalog-api@p200

Feature Pact:
  checkout-service@c101 requires availability.inStock

Webhook run on provider p200:
  Pact c101: FAIL (missing availability)

Provider main regular run:
  Pact c100: PASS
  WIP/pending c101: FAIL but job not blocked by pending policy
  Overall build: may be green under its policy
```

There is no contradiction when **the webhook run FAILS** while **overall provider CI stays green** if the regular job configures pending semantics. Read carefully:

- **Verification result of c101 against p200:** FAIL.
- **Provider CI exit status:** may be 0 due to pending handling.
- **Deployability of checkout c101 with catalog p200:** unproven, mismatch exists.
- **Deployability of catalog p200 with checkout c100:** may remain safe if other Pacts pass.

Ignoring the FAIL word because provider CI looks green misreads pending's purpose: pending eases pressure when testing a new contract, **never fake compatibility evidence**.

## 16. Case where webhook PASSES yet release gate still blocks

`catalog-api` feature branch `p201` added availability, and the webhook verifies checkout Pact `c101` PASS. However:

```text
Verified pair:
  checkout-service@c101 <-> catalog-api@p201 = PASS

Production:
  checkout-service@c100
  catalog-api@p200

Candidate release:
  checkout-service@c101
  target environment: production
```

Webhook feedback shows **p201 supports c101**. Yet production does not run p201. Without evidence that `p200` supports c101, `can-i-deploy checkout-service@c101 --to-environment production` can block or report missing data.

Evidence-based workflow:

1. Provider p201 or an equivalent main release must be verified against **all active consumer versions**, not solely c101.
2. Provider release gate evaluates the `catalog-api` candidate before deployment.
3. Deploy the backward-compatible provider, record successful deployment.
4. Consumer c101 or the new main build checks deployability against the actual provider version in production.
5. Deploy the consumer and record deployment.

**Webhook PASS does not mean production is running the verified provider build.**

## 17. Relationship to can-i-deploy and record-deployment

The Pact Broker stores Pact/verification records by participant/version. Release pipelines can query:

```bash
pact-broker can-i-deploy --pacticipant catalog-api --version "$PROVIDER_SHA" --to-environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

After successful provider deployment, record it:

```bash
pact-broker record-deployment --pacticipant catalog-api --version "$PROVIDER_SHA" --environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

These are CLI examples requiring CLI/Broker versions supporting the flags; do not execute verbatim while reading. `PACT_BROKER_TOKEN` must come from CI's secret store.

Never confuse three distinct things:

1. Webhook delivery success.
2. Provider verification result recorded for a version pair.
3. Release gate permitted deployment and deployment actually completed.

A webhook helps **fill in verification evidence**, `can-i-deploy` checks **sufficient relevant evidence for the environment**, and `record-deployment` updates **post-rollout reality**.

## 18. Real-world failures: reading logs to see where the pipeline went wrong

| Symptom | Likely cause | Remediation |
|---|---|---|
| Consumer publishes Pact yet no webhook fires | Wrong event subscription, unchanged content, inactive webhook, event policy mismatch | Inspect Broker event types and firing conditions |
| Broker reports webhook sent successfully, no CI job runs | Receiver returned 200 without enqueueing or queue failed | Inspect receiver/dispatch logs; never assume PASS |
| Webhook CI runs yet verifies old main Pact | Job used regular selectors excluding event Pact | Check exact contract/version and selected Pact list |
| Webhook job PASSES with 0 tests | JUnit failed to discover tests or empty Pact selector | Check interaction count; fail job if target Pact is missing |
| Webhook verifies FAIL, provider main CI green | Pending handling or different selector sets | Separate verification result from CI exit policy |
| Webhook PASS, can-i-deploy UNKNOWN | Result unpublished, wrong version, or missing deployed-consumer evidence | Inspect Broker matrix; publish exact version |
| Webhook PASS with main p205, production has p200 | Job verified wrong target for release decision | Use exact provider candidate/environment; do not extrapolate |
| Webhook runs repeatedly for same Pact | Retries, duplicate events, multiple subscriptions | Dedupe by provider build + Pact reference |
| Webhook receives abnormal Pact URL | Unvalidated URL, spoofed source | Enforce authentication and allowlist; prevent SSRF |
| Publishing result fails with 401/403 | Missing secret/wrong permissions | Verify CI token scopes |
| Result published under different provider name | Wrong `@Provider` or metadata | Keep participant names consistent |
| Webhook job triggers yet checks out moving provider branch HEAD | Race between event and provider checkout | Pin provider SHA/artifact at job start |
| Regular run slow or overloaded by WIP | Too many Pacts selected/heavy fixtures | Partition, monitor coverage, optimize selection |
| Missing breaking changes from provider commits | Running consumer-event webhooks only | Add provider commit/release verification |
| Webhook logs sensitive data | Logging full headers/bodies or URL tokens | Redact and restrict log retention/permissions |

### 18.1. Layered troubleshooting runbook

```text
Did the event actually occur on Pact Broker?
  |
  +-- No -> inspect consumer publish/version/content
  |
  +-- Yes -> did webhook subscription send to CI?
                |
                +-- No -> check event config/network
                |
                +-- Yes -> did receiver authenticate and enqueue job?
                            |
                            +-- No -> fix auth/dispatch
                            |
                            +-- Yes -> did job use exact provider build?
                                       |
                                       +-- No -> pin SHA/artifact
                                       |
                                       +-- Yes -> did it select event's exact Pact?
                                                  |
                                                  +-- No -> fix selection/URL resolution
                                                  |
                                                  +-- Yes -> were interactions verified?
                                                             |
                                                             +-- No -> fix test discovery
                                                             |
                                                             +-- Yes -> published result with right version?
                                                                        |
                                                                        +-- No -> fix metadata/auth
                                                                        |
                                                                        +-- Yes -> inspect compatibility/release gate
```

This runbook separates **delivery**, **dispatch**, **selection**, **test execution**, **publication**, and **deployability** errors. Never edit provider code when the root cause is a firewall blocking the webhook URL.

## 19. Comparison with Spring Cloud Contract

In the Java/Spring ecosystem, Spring Cloud Contract (SCC) typically uses a DSL to generate provider tests/stubs, using artifact repositories and CI to react to contract changes.

However, **Pact Broker webhooks** are an event mechanism centered around **Pact contracts/versions and verification records**. Never assume publishing a new SCC stub JAR to a Maven repository will automatically emit a Pact Broker webhook event.

| Issue | Pact + Broker webhook | Spring Cloud Contract |
|---|---|---|
| Contract | Consumer Pact JSON per participant pair | Groovy/YAML DSL or configured contract source |
| Event source | Broker event on Pact/version/verification | CI/artifact repository event per system |
| Trigger | Broker webhook to provider CI | Pipeline configured from Git/build/artifact events |
| Provider verification | Pact verifier downloads selected Pacts | SCC Verifier generates provider tests from DSL |
| Result publication | Pact verification records attached to provider version | Does not auto-create Pact Broker results without integration |
| Selectors/pending/WIP | Pact Broker/verifier mechanisms when supported | No identical default semantics |
| Release gate | `can-i-deploy` via Broker + environment records | Requires appropriate CI/artifact/release policy |

You can use SCC for internal stub testing and Pact for cross-team integration. Yet establish a single source of truth to avoid maintaining two unsynchronized contracts on the same endpoint. Passing an SCC test does not substitute for Pact provider verification evidence published to the Broker.

## 20. Exercise: classifying five runs

### Scenario A — provider push to main

`catalog-api@p300` changes its Jackson serializer; CI runs the verifier against Pacts of deployed consumers and main branch. This is a **regular verification run**. The goal is catching regressions on **provider build p300**. If all required Pacts PASS and results publish under exact version, this provides valid evidence for the provider release gate.

### Scenario B — consumer feature publishes new Pact

`checkout-service@c400` publishes a Pact adding `availability.inStock`; a Broker webhook triggers a catalog job. The job verifies only Pact c400 against `catalog-api@p300` and reports FAIL.

This is a **webhook run**. It gives early feedback on a new demand; it does not mean p300 broke existing integrations. If c400 is undeployed and p300 remains compatible with production consumers, main release policy can differ from c400's demand.

### Scenario C — webhook 200 without verification

The Broker sends a webhook and the receiver returns 200. The queue dispatcher fails to enqueue a job; the Broker gets no new result.

This is **not a successful provider verification run**. Investigate the receiver/queue and retry safely; delivery OK reflects HTTP acceptance only.

### Scenario D — webhook test passes on feature build, different release candidate

`catalog-api@p301` on a feature branch verifies c400 PASS. Merging to main creates `p302` with a changed dependency. The release gate wants to deploy p302.

Never use p301's PASS as evidence for p302 when p302 is a different artifact. Verify p302 against relevant Pacts and publish results attached to p302 before querying `can-i-deploy`.

### Scenario E — WIP Pact fails while provider job stays green

Provider regular CI downloads production's Pact (PASS) plus a WIP Pact (FAIL). Pending policy lets the job succeed.

**Correct conclusion:** WIP feedback is FAIL, with no compatibility for that consumer candidate on the current provider build; CI pass policy only indicates release checks for committed contracts were unblocked. When the consumer wants to deploy, a matching provider version is required.

## 21. Checklist for building two reliable verification tracks

- [ ] Distinguished provider commit/PR/release triggers from Pact Broker webhook triggers.
- [ ] Defined each job's goal: protecting deployed consumers vs. feedback on new Pacts.
- [ ] Pact Broker webhook subscription selects exact event types and provider pairs.
- [ ] Do not confuse `contract content changed` with every new application version needing verification.
- [ ] Receiver authenticates sources, accepting only valid events/participants.
- [ ] Pact references/URLs from webhooks are validated by domain/origin; disallow arbitrary internal fetches.
- [ ] Webhook jobs only enqueue verification; never deploy automatically.
- [ ] Provider build/version is pinned clearly, avoiding a moving HEAD mid-job.
- [ ] Consumer SHA from event is never misused as provider version.
- [ ] Webhook jobs select the exact Pact referenced by the event or prove the suite includes it.
- [ ] Regular jobs select the exact Pact set per selectors and target environment.
- [ ] Both jobs check Pact/interaction counts; 0 interactions never counts as PASS.
- [ ] Provider states/fixtures are independent and isolated, never touching the production database.
- [ ] Matching rules preserve real consumer needs; never loosen matchers to force green tests.
- [ ] Pending/WIP semantics are documented and separated from verification outcomes.
- [ ] Result publishing is enabled where immutable build identity and proper access exist.
- [ ] Broker records results for exact Pact, provider name/version, and branch.
- [ ] Webhook HTTP 2xx, CI results, and Broker verification records are tracked separately.
- [ ] Retries/deduplication exist for duplicate events and out-of-order handling.
- [ ] Concurrency/rate limits prevent overloading provider CI.
- [ ] Consumer feature feedback never replaces regression checks on provider commits.
- [ ] Release pipelines run `can-i-deploy` with exact participant/version/environment.
- [ ] After successful deployment, Broker receives deployment record for exact version.
- [ ] Reconciliation/scheduled verification exists in case webhooks are missed.
- [ ] Secrets never appear in Pact payloads, webhook bodies, URL logs, or CI output.
- [ ] If using SCC, SCC artifact events are distinguished from Pact Broker webhook events.

## Conclusion

**Regular verification runs** originate from the provider lifecycle and answer compatibility of **one provider build against the set of consumer versions needing protection**. **Webhook-triggered runs** originate from contract events in the Pact Broker and optimize for **fast feedback on new consumer Pacts**, usually targeting the event-specified contract. Both tracks can execute the same Pact JVM provider verifier and provider state logic, yet must manage **triggers, contract selection, provider build identity, and required evidence** separately.

A trustworthy CI/CD flow is: consumer publishes Pact with immutable version → Broker emits appropriate event → receiver authenticates and runs real verification → result is published under exact provider version → regular provider CI continues protecting regressions via selectors → `can-i-deploy` evaluates the target environment → deployment is recorded after actual rollout. Specifically, **webhook 2xx is not test PASS; CI green via pending is not Pact compatibility; and PASS on another provider build is not deployment evidence**. Maintaining those three boundaries lets Java/Spring teams catch breaking changes early without creating false security from mis-scoped runs.
