# Webhooks Triggering Verification of Contracts Needing Checks

## Lesson Objectives

In **consumer-driven contract testing**, Pact Broker does more than store Pact files and verification results. The Broker can also **fire webhooks when a contract needing provider verification appears**. Consequently, right after a consumer publishes a change, the provider's pipeline can run verification automatically without waiting for a developer to edit code or waiting for a fixed schedule.

This lesson focuses on webhooks tied to the **`contract_requiring_verification_published`** event in Pact Broker, integrating Java/Spring, Pact JVM, and CI/CD. After this lesson, you will be able to:

- Distinguish **Pact published**, **Pact content changed**, **contract requiring verification**, and **provider verification result**.
- Design webhooks that trigger the right provider pipeline and select the right contracts and provider version to test.
- Implement the flow **Broker → webhook receiver → provider CI → verifier → Broker** with error handling, retries, and deduplication.
- Use isolated provider states to test the real Spring Boot application, then publish verification results attached to the exact version.
- Understand webhooks are **not deploy gates**: verification results and `can-i-deploy` supply deployment-contextualized compatibility evidence.
- Protect webhook endpoints from untrusted payloads, credential leaks, arbitrary URL access, and unintended CI triggers.

## 1. The Problem: Provider Code Did Not Change Yet the Contract Did

Consider two services:

- **Checkout** is a consumer of the Pricing API.
- **Pricing** is a Spring Boot provider.
- **Pact Broker** stores Pacts created by Checkout and verification results from Pricing.

Initially, Checkout reads product prices:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

After a UI update, Checkout starts needing an extra `discountMinor` field to display promotional prices. Consumer tests are updated and publish a new Pact version:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "discountMinor": 20000,
  "currency": "VND"
}
~~~

**Question:** Who will know Pricing must verify the new expectation when the Pricing repository had zero commits that day?

If provider tests run only when Pricing code changes, Pricing CI may **never be triggered**. The new Pact sits on the Broker without evidence that running Pricing satisfies it. If Checkout deploys first, the new feature can break even though Checkout's own pipeline was green.

Webhooks solve the **coordination timing** problem: when the Broker receives an appropriate event, it sends a notification to Pricing's CI system **requesting a provider verification run**.

Keep separate:

> A webhook only signals "there is work to verify" and kicks off the process. It **does not confirm** Pricing is compatible. Only provider verification results attached to the exact versions constitute evidence.

## 2. Four Concepts That Must Not Be Equated

| Concept | Meaning | Why does it matter? |
| --- | --- | --- |
| **Pact publication** | Checkout publishes a Pact with consumer version/branch | A Pact can be republished without changing content |
| **Contract content change** | Contract content differs | May be a meaningful change for the provider, yet does not itself state which version needs verification |
| **Contract requiring verification** | Broker determines a contract requires verification under corresponding context/policy | Useful signal to trigger provider CI |
| **Provider verification result** | A provider build verifies a Pact and publishes PASS/FAIL | Linked to provider version and tested Pact content |

A webhook on `contract_published` can spawn many redundant jobs, since republishing unchanged content is still a publication. A webhook on `contract_content_changed` focuses more on content changes, yet does not fully capture "needs verification for the provider branch under consideration." Using `contract_requiring_verification_published` aims to invoke provider verification when the Broker determines a new contract **needs verification**.

**Exact conditions for when the Broker emits each event depend on Pact Broker version and branch/version/selector configuration.** Therefore, inspect the actual events of your operating Broker when configuring webhooks rather than assuming every publish emits exactly one webhook.

### 2.1. "Needs Checking" Does Not Mean "Definitely Breaking"

A new Pact may add expectations Pricing already satisfies. Verification will then PASS. Conversely, the Pact may require a new field Pricing does not yet return and verification FAILS.

Webhooks cannot predict outcomes ahead of time. They help providers receive verification requests **early**.

### 2.2. Why Do Provider Name and Branch Matter?

An organization may simultaneously have:

- Pricing `main` branch preparing for release.
- Pricing `feature/discounts` branch adding discount logic.
- Checkout `main` branch running in production.
- Checkout `feature/new-price-card` branch requesting `discountMinor`.

A webhook sent to "Pricing" without a branch-selection policy leaves ambiguous: **which Pricing version must verify the Pact from which Checkout version?** Define clearly upfront: e.g., trigger a verification job for **current Pricing main**, while Pricing PRs still run verification against Pacts selected by branch policy.

## 3. What Is a Webhook in Pact Broker?

A webhook is a configuration instructing the Broker to send an **HTTP request to a target URL** when a selected event type occurs. The target URL can be:

- A CI/CD system endpoint (if CI supports secure API triggers).
- A small internal **webhook receiver** responsible for authenticating, routing, and calling the CI API.
- An event queue / automation gateway receiving notifications and launching corresponding jobs.

Typical configuration fields include:

| Config item | Illustrative example |
| --- | --- |
| Event | `contract_requiring_verification_published` |
| Provider scope | `pricing` |
| Consumer scope | `checkout`, or left open if the provider serves multiple consumers |
| HTTP method | POST |
| Endpoint | `https://ci-gateway.example.test/hooks/pact/pricing` |
| Authorization | Token/credential stored in secret manager |
| Request body | Data identifying contract/consumer/provider and trigger context |
| Timeout/retry | Per actual Broker and CI receiver mechanism/configuration |
| Audit | Recording webhook deliveries and triggered jobs |

**Exact field names and webhook declaration syntax vary by Broker version, UI, and Pact Broker CLI/API.** The table is a configuration model, not a verbatim runnable CLI command.

### 3.1. Choosing the Right Event for the Purpose

| Signal | When useful | Risk if misused |
| --- | --- | --- |
| `contract_published` | Wanting to run work on every publish | Repeating jobs for identical content/versions |
| `contract_content_changed` | Wanting to react when new Pact content appears | Does not fully reflect branch/version context needing verification |
| `contract_requiring_verification_published` | Wanting to trigger **provider verification** of contracts needing checks | Must configure event support, provider scope, and branch policy properly |
| Verification result events | Wanting to send notifications, analyze quality, or run post-processing | Triggering the same verification from it can create an infinite loop |
| Provider source/build changed | Running CI on provider's own commits or PRs | Does not replace webhooks when consumer publishes a new Pact |

Do not pick an event by similar-sounding name alone. Each event has distinct semantics, and cases can occur where **no webhook fires** because a contract is already verified or does not meet Broker conditions. Provider CI must still run when **provider code changes**.

## 4. Real-World Flow From New Pact to Verification Evidence

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant W as Webhook receiver
    participant Q as Queue / CI orchestrator
    participant P as Pricing CI
    participant A as Pricing application test
    C->>B: Publish Pact + Checkout version/branch
    B->>B: Determine contract needs verification
    B->>W: POST webhook
    W->>W: Authenticate and normalize event
    W->>Q: Enqueue job (idempotent)
    W-->>B: HTTP 202 Accepted
    Q->>P: Trigger verification for selected Pricing branch
    P->>B: Fetch Pact via trusted selectors/pact URL
    P->>A: Start Pricing + provider states
    P->>A: Pact verifier calls real API
    A-->>P: HTTP response
    P->>P: Match against Pact
    P->>B: Publish PASS/FAIL + Pricing version
~~~

There are three **responsibility boundaries**:

1. **Broker** decides when to emit events and sends requests; it does not run Pricing code on behalf of CI.
2. **Webhook receiver/CI** authenticates, routes, deduplicates, and schedules jobs; HTTP 202 means only that the **request was accepted**, not that verification results exist yet.
3. **Provider job** fetches the right Pacts, runs the right Pricing version, verifies real responses, and publishes results back to the Broker.

If the receiver returns 200 without actually creating a job, the flow still **lacks verification evidence**. If the job passes yet publishing results fails, the Broker may also lack data for the deploy gate.

## 5. Selecting the Exact Contract to Verify

### 5.1. Illustrative Scenario

Suppose:

~~~text
Checkout:
  branch: feature/new-price-card
  commit/version: C107
  Pact provider: pricing
  new field: discountMinor

Pricing:
  branch policy for webhook: main
  checked-out commit/version: P205

Desired evidence:
  Pricing P205 verifies the relevant Pact content
  published by Checkout C107.
~~~

Webhooks can carry a link to the Pact needing verification or enough details for the job to select Pacts from the Broker. A safe principle:

> A webhook is a **trigger signal**; which Pact and provider version get verified must be resolved using controlled information (Broker, commit SHA, branch policy), rather than blindly trusting external payloads.

### 5.2. Illustrative Payload of an Internal Receiver

~~~json
{
  "event": "contract_requiring_verification_published",
  "consumer": "checkout",
  "provider": "pricing",
  "consumerVersion": "C107",
  "consumerBranch": "feature/new-price-card",
  "pactUrl": "https://broker.example.test/pacts/provider/pricing/consumer/checkout/version/C107",
  "triggerKey": "pricing:checkout:C107:pricing-main"
}
~~~

**This is a team-designed schema to explain a webhook receiver**, **not a claim that Pact Broker emits these exact JSON fields**. When implementing, check the template variables supported by your project's Broker; use only values actually supplied by the Broker or queried by the receiver from an authenticated Broker.

Never assume every webhook always includes:

- Consumer branch or provider branch.
- A Pact URL accessible without credentials.
- Provider commit SHA to verify.
- A unique event ID sufficient to deduplicate all retries.

Missing fields must be resolved via **predefined routing rules** or appropriate Broker/CI API queries, never guessed values.

### 5.3. Two Pact-Selection Strategies

**Strategy A — Verify the Exact Pact Pointed to by the Webhook**

The job fetches the specific contract (via a Pact URL/ID **validated and restricted by origin**) and verifies it against the Pricing candidate. Suitable for fast feedback when a consumer publishes a change.

**Limitation:** verifying one Pact does not prove the provider candidate satisfies **all other Pacts relevant to deployment**. Full checks via selectors are still needed at build/release time.

**Strategy B — Webhook Only Triggers; Provider CI Selects Pacts Itself**

The job runs the provider verifier using the organization's **consumer version selectors** and provider branch policy (e.g., consumer main, Pacts relevant to target environments, and Pacts needing attention). One run can thus cover multiple contracts needing verification.

**Limitation:** overly broad selectors waste resources; overly narrow selectors may miss the very Pact that triggered the webhook. Verify that the new Pact is actually selected and checked, or run a dedicated URL-targeted verify job.

**Pending pacts** and **WIP pacts** help manage how new consumer changes affect provider build status. They are **not event types replacing webhooks**; they govern Pact selection, failure interpretation, and new contract adoption. Never treat "CI green due to pending" as PASS verification evidence: the Broker must still reflect actual verification outcomes.

## 6. Designing a Secure Webhook Receiver

So the Broker does not need full CI credentials inside URLs, place an intermediary receiver:

~~~text
Pact Broker
   |
   | HTTPS POST + dedicated credential
   v
Webhook receiver
   |-- Authenticate sender
   |-- Accept only provider "pricing"
   |-- Verify Pact URL belongs to Broker allowlist
   |-- Normalize triggerKey, deduplicate repeats
   |-- Enqueue job
   v
CI service
   |-- Check out provider code at exact branch/commit
   |-- Fetch Pacts from Broker with separate credential
   |-- Run verifier and publish result
~~~

### 6.1. Spring Web Pseudocode for the Receiver

The code below illustrates **control points**, not a production-complete endpoint. `WebhookAuthenticator`, `PactUrlPolicy`, `VerificationJobQueue`, and `VerificationSignal` are project-defined components.

~~~java
@RestController
@RequestMapping("/internal/pact-hooks")
class PricingPactWebhookController {

    private final WebhookAuthenticator authenticator;
    private final PactUrlPolicy urlPolicy;
    private final VerificationJobQueue queue;

    PricingPactWebhookController(
            WebhookAuthenticator authenticator,
            PactUrlPolicy urlPolicy,
            VerificationJobQueue queue) {
        this.authenticator = authenticator;
        this.urlPolicy = urlPolicy;
        this.queue = queue;
    }

    @PostMapping("/pricing")
    ResponseEntity<Void> onEvent(
            @RequestHeader("Authorization") String authorization,
            @RequestBody VerificationSignal signal) {

        authenticator.requireValid(authorization);

        if (!"pricing".equals(signal.provider())) {
            return ResponseEntity.badRequest().build();
        }
        if (!"contract_requiring_verification_published"
                .equals(signal.event())) {
            return ResponseEntity.badRequest().build();
        }

        urlPolicy.requireTrustedBrokerResource(signal.pactUrl());
        queue.enqueueOnce(signal, "pricing-main");

        return ResponseEntity.accepted().build();
    }
}
~~~

**Important:** the snippet omits error handling, body size limits, telemetry, replay protection, and payload validation; do not deploy directly without completing those.

- `requireValid` must genuinely verify the Broker/automation gateway credential, using constant-time comparison where appropriate.
- `requireTrustedBrokerResource` must enforce an allowlist of HTTPS scheme, host/port, and URL shape; never allow SSRF via arbitrary `pactUrl`.
- `enqueueOnce` must be a **durable/idempotent** operation so redelivered webhooks do not spawn infinite jobs.
- CI job creation must use provider repo and workflow **fixed in internal config**. Never let payloads supply shell commands, repository URLs, checkout paths, or credentials.

### 6.2. Authentication and Protecting Secrets

Safeguards:

1. Use **HTTPS** and dedicated least-privilege credentials; never put tokens in query strings.
2. Configure authorization headers/secrets per Broker webhook and receiver capabilities.
3. If your infrastructure actually supports message signatures, verify signatures **via that mechanism**; **do not assume every Pact Broker webhook includes an HMAC signature by default**.
4. Restrict IPs/networks where appropriate, apply rate limiting, and monitor auth failures.
5. Never print raw tokens or JSON containing credentials into logs, test artifacts, or chat notifications.
6. Grant CI jobs only Pact-read and verification-publish permissions for their scope; never pass CI tokens with production deployment rights to a webhook receiver.

Webhook payloads are **untrusted input** until authenticated and validated. Even payloads from an authenticated source must never become arbitrary shell commands.

### 6.3. Which HTTP Status Should Be Returned?

- **202 Accepted:** receiver authenticated and **durably recorded** the job in the queue.
- **200 OK:** may suit if the endpoint finishes handling event intake immediately, yet never means provider verification PASSED.
- **4xx:** invalid or unauthorized request. Do not endlessly retry the same malformed payload.
- **5xx:** receiver could not ingest safely; Broker/automation layer may retry per policy.

Never return 202 before durable job recording succeeds; if queue persistence fails while returning success, the verification request can be silently lost.

## 7. Preventing Duplicate Runs, Retries, and Wrong-Version Verifications

Webhook deliveries can be resent after timeouts, network drops, policy retries, or manual replays. If every request spawns a new build, one publish can trigger dozens of identical jobs.

### 7.1. Idempotency Key Must Have the Right Scope

An illustrative key:

~~~text
provider = pricing
targetProviderBranch = main
targetProviderCommit = P205
pactContentIdentity = SHA256(<canonical pact content>)  // illustrative
selectionPolicy = webhook-v1

dedupeKey = hash(provider, targetProviderCommit,
                 pactContentIdentity, selectionPolicy)
~~~

This is an **internal key design model**, not a mandatory Pact Broker hash formula. If a contract spans multiple consumer versions sharing identical content, jobs can be coalesced by **Pact content** when policy permits; if per-version/branch reporting is needed, preserve that context.

Two critical conditions:

- **Provider commit changes → must allow re-verifying**, even if Pact content is unchanged. Never use `consumerVersion` alone as a global key.
- **Retrying a failed job → must have a controlled retry mechanism**, never permanently locked because a `"started"` record existed once.

### 7.2. Event Handling Strategy

~~~mermaid
flowchart TD
    A["Webhook arrives at receiver"] --> B{"Valid source and provider?"}
    B -- "No" --> R["Reject and audit log"]
    B -- "Yes" --> C["Resolve target commit + Pact identity"]
    C --> D{"Job with same key running or PASSED?"}
    D -- "Exists" --> E["ACK duplicate, skip new job"]
    D -- "Not exists" --> F["Write durable queue record"]
    F --> G["ACK 202"]
    G --> H["CI runs verification"]
    H --> I{"Outcome?"}
    I -- "PASS" --> J["Publish PASS + provider version"]
    I -- "FAIL" --> K["Publish FAIL; log actionable error"]
    I -- "Infra failure" --> L["Bounded retry / dead-letter queue"]
~~~

Avoid doing heavy synchronous work inside the HTTP receiver. Better to authenticate, persist the job durably, and respond; CI executes long-running tasks asynchronously. Nearby webhooks can be coalesced into one verification job provided no new contract required by policy gets **dropped**.

### 7.3. Race Conditions Across Multiple Webhooks

Example of two consecutive publications:

~~~text
10:00 Checkout publishes C107 -> job A for Pricing P205
10:01 Checkout publishes C108 -> job B for Pricing P205
10:02 job B finishes PASS
10:05 job A finishes FAIL
~~~

Never simply take the "most recent result" to overwrite global state. The Broker stores **results attached to Pact content/consumer version and provider version**, then evaluates deployability based on **the exact relevant versions**, not job completion order.

In CI, you can debounce/coalesce, yet check whether C108 supersedes all verification needs for C107. If C107 remains deployed in another environment, its compatibility cannot be arbitrarily ignored.

## 8. What Does Provider Verification Actually Do in Java/Spring?

Webhooks do not test endpoints; the **Pact JVM provider verifier** does. Suppose Pricing uses Spring Boot and a CI-dedicated test database.

### 8.1. Provider Test Skeleton

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingPactProviderTest {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository repository;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 is available for checkout")
    void skuAvailable() {
        repository.deleteBySku("sku-42");
        repository.save(
            new PriceEntity("sku-42", 199000L, "VND")
        );
    }

    @AfterEach
    void cleanup() {
        repository.deleteBySku("sku-42");
    }
}
~~~

**This is an illustrative skeleton**, not a standalone compilable Java file. Add imports and dependencies for Pact JVM JUnit 5, Spring Boot, test datasource, Broker config, and selection policy. Types like `PriceRepository` and `PriceEntity` belong to the application.

Points to keep accurate:

- `@Provider("pricing")` must match the provider name on the Broker.
- `@PactBroker` fetches Pacts per the job's Broker/selector config; **it does not automatically know a webhook's `pactUrl`** unless the job passes/selects it.
- `HttpTestTarget` sends HTTP calls to the running Pricing application.
- `@State` prepares data so Pricing produces real responses; do not return canned JSON bypassing controllers/services.
- `@AfterEach` cleans up fixtures; use an isolated test database to avoid deleting another worker's data.
- When hitting HTTP over a random port, rolling back on the test thread **does not automatically roll back** transactions committed on the HTTP server thread.

If Pricing calls downstream services, outbound dependencies can be stubbed; avoid mocking out the entire `PricingService` or controller and claiming the provider implementation was verified.

### 8.2. Goals of the CI Job

A webhook-triggered job typically needs to:

1. Identify the Pricing branch/commit to verify and check out exact code.
2. Provision dedicated test database, credentials, and service stubs.
3. Fetch **Pacts requiring verification** from trusted sources and agreed selectors.
4. Run provider verification against the target Pricing build.
5. Publish **actual verification results** with accurate **provider version** and **branch**.
6. Log enough to investigate without leaking tokens.
7. Tear down/clean up resources whether tests pass or fail.

Pseudo-pipeline example (not complete Jenkinsfile/GitHub Actions YAML):

~~~text
on verified webhook signal for provider "pricing":
    commit = resolveTargetCommit("pricing", branch="main")
    pacts = resolveRequiredPactsFromTrustedBroker(signal, policy)

    checkout pricing at commit
    start isolated test database
    configure broker URL and read-only verification credentials
    run Pact JVM provider verification for pacts

    publish actual verification results
      providerVersion = commit
      providerBranch = "main"
      consumerPactIdentity = each verified Pact

    record CI outcome
    cleanup test resources
~~~

**Important:** if a webhook run verifies only specific Pacts, full release jobs must still verify selectors covering deployed/released consumers. A single webhook does not replace the full provider verification suite.

### 8.3. Cases of "Looks Like It Ran, Yet No Evidence Exists"

| Symptom | Why insufficient | Fix |
| --- | --- | --- |
| Webhook delivery HTTP 200 | Only confirms receiver intake | Confirm CI job was enqueued and executed |
| CI job green because no Pacts found | Zero interactions verified | Check selectors/URL; missing Pacts must trigger investigation |
| Test only mocked controller returning JSON | Real provider implementation never ran | Verify real app, stub only downstream dependencies |
| Verification PASSED yet not published to Broker | Broker lacks needed compatibility matrix entry | Enable publishing, check credentials and provider version |
| Published result attached to old provider version | Does not prove new commit | Use commit SHA of the running build |
| Job verified only Checkout feature Pact | Does not prove compatibility with main/deployed consumers | Run full selector set before deploy |
| CI green due to pending Pact while verification actually FAILED | Pending alters whether build is blocked | Inspect actual Broker outcome; never equate build status with contract compatibility |

## 9. Using Pending/WIP Without Misreading Results

In consumer-driven contract testing, a producer may receive a new expectation before implementing it. If every new Pact immediately fails the provider main pipeline, the provider team can be blocked by changes sitting on consumer feature branches.

A controlled strategy:

- **Webhooks** announce Pacts needing verification, producing concrete jobs and results.
- **Pending pacts** control how a failed verification affects build status while a contract is not yet accepted by the provider, per policy/config.
- **WIP pacts** help pull newly eligible Pacts into verification rounds via Broker mechanisms and selectors.
- **`can-i-deploy`** evaluates the version matrix for the target environment, rather than looking solely at a CI job's green/red badge.

Example:

~~~text
C107 Checkout feature requires discountMinor.
P205 Pricing main does not return discountMinor.

Webhook -> Pricing verification job:
  actual contract verification: FAIL

If this is a pending contract:
  provider CI build policy may avoid blocking normal build,
  but verification result must still indicate incompatibility.

Deployment decision:
  Checkout C107 must not be assumed compatible with Pricing P205.
  Re-verify after Pricing implements discountMinor, then evaluate
  can-i-deploy for target environment.
~~~

The distinction between **build pass** and **contract verification pass** is especially vital. Never report "Pricing is compatible" just because a job exited 0 under pending mode.

## 10. Webhooks Do Not Replace Other CI Triggers

At least four event sources must be handled:

| What changed? | Appropriate trigger | Reason |
| --- | --- | --- |
| Consumer publishes Pact needing verification | Pact Broker webhook | Provider had no commit yet needs to know new expectations |
| Provider changes code | Provider PR/build CI | Old Pacts can break due to new provider code |
| Version prepared for deploy | Release/deployment gate | Must evaluate exact version pairs of environment |
| Infra/verifier/webhook failed or missed event | Reconciliation job / scheduled verification | Recover missing evidence |

### 10.1. Why Is Reconciliation Needed?

A webhook is an **event signal**, not an eternal guarantee the job ran. Receivers can go down, credentials expire, event configs break, or CI jobs cancel.

A **reconciliation job** can periodically compare policy-selected Pacts against existing verification results for target provider versions/branches and retrigger missing verifications. Avoid excessive polling frequency; pick an interval and scope fitting release cadence.

Also set alerts when:

- Webhooks consecutively return non-2xx.
- Delivery succeeds yet no CI job appears.
- Jobs run yet verify zero Pacts.
- A provider version has relevant Pacts without verification results.
- Broker/CI credentials near expiration.
- Duplicate job or retry rates spike abnormally.

### 10.2. Avoiding Event Loops

Never configure "whenever a verification result is published, unconditionally retrigger provider verification." This creates a loop:

~~~text
verification finishes
  -> result published
    -> webhook fires
      -> new verification job
        -> new result published
          -> ...
~~~

Use the right event (contract needing verification) and add post-processing on result events only with explicit guard conditions.

## 11. End-to-End Failure Analysis

When debugging, always pinpoint whether failure lies in **delivery, orchestration, verification, or publication**.

### 11.1. States to Observe

~~~mermaid
flowchart TD
    A["Consumer publishes Pact"] --> B{"Broker fires webhook?"}
    B -- "No" --> X["Check event type, scope, selector, config"]
    B -- "Yes" --> C{"Receiver accepts?"}
    C -- "No" --> Y["Check auth, URL, TLS, HTTP response"]
    C -- "Yes" --> D{"CI job created?"}
    D -- "No" --> Z["Check queue, idempotency, rate limit"]
    D -- "Yes" --> E{"Verifier picks right Pacts?"}
    E -- "No" --> Q["Check selectors and Broker credentials"]
    E -- "Yes" --> F["Run verification"]
    F --> G{"Result published?"}
    G -- "No" --> R["Check publish permission, version, network"]
    G -- "Yes" --> H["Evaluate compatibility by environment"]
~~~

### 11.2. Specific Symptom Table

| Symptom | Possible cause | Diagnostic step |
| --- | --- | --- |
| Checkout publishes yet Pricing CI never runs | Wrong webhook event, missing webhook, wrong provider scope | Check Broker delivery/event logs and trigger policy |
| Receiver returns 401/403 | Token expired or auth policy mismatch | Rotate credential and test request safely |
| Receiver returns 200 yet no job runs | Non-durable enqueue or wrong routing logic | Audit trace event → queue record → CI job ID |
| One publish spawns multiple jobs | Retries/replays not deduplicated | Build idempotency key including provider commit |
| Job runs yet finds no Pacts | Selectors exclude new consumer branch | Log selectors and selected Pact identities |
| Provider verification fails | Pricing lacks field, wrong state, or overly strict matcher | Compare actual response, fixture, and Pact |
| Provider verification passes yet Broker lacks it | Result publishing disabled or wrong credential | Check publication flag and provider version/branch |
| Old job FAILS after new job PASSES | Completion race, dashboard reading "latest job" | Rely on exact version/content matrix |
| `can-i-deploy` still blocks despite one Pact PASSING | Missing other pairs/versions or deployment metadata | Inspect full set of environment-relevant consumers/providers |
| Manual webhook test PASSES yet real publish never triggers | Manual test does not replicate real event firing conditions | Publish a real Pact needing verification and trace end-to-end |

## 12. A Scenario From FAIL to Safe Deployment

**Scenario:** Checkout C107 adds expectation `discountMinor`. Pricing P205 lacks this field.

### Step 1 — Checkout Publishes New Pact

Checkout CI runs Pact consumer tests, where the real client reads a sample response containing `discountMinor`. CI publishes the Pact to the Broker with consumer version C107 and an explicit branch.

### Step 2 — Broker Emits Verification-Needed Event

If the Pact meets firing criteria per Broker config, webhook `contract_requiring_verification_published` notifies Pricing's receiver.

**Prerequisites:** webhook registered for right provider/event; reachable URL; valid credential.

### Step 3 — Receiver Triggers Pricing CI

Receiver authenticates source, resolves commit P205 on Pricing main, stores triggerKey, enqueues job, and returns 202. It does not return Pact PASS/FAIL because CI has not run yet.

### Step 4 — Pricing Verifies and FAILS

Verifier calls Pricing Spring Boot build P205 with provider state `sku-42 has price 199000 VND`. Actual response lacks `discountMinor`; with matching rules requiring this field, Pact verification FAILS.

The job publishes a verification result reflecting failure, attached to P205 and Pact content. If the contract is pending, the build exit code may follow pending policy; that **does not alter the incompatibility** of the version pair.

### Step 5 — Pricing Fixes Code and Re-Verifies

Developers add discount calculation logic to the appropriate Pricing branch. Pricing P206 runs provider verification in provider's own CI (without waiting for Checkout to republish the Pact). If it satisfies the contract, verification PASSES and publishes under P206.

### Step 6 — Deployment Decision

Before releasing Checkout C107 or Pricing P206, pipelines use Pact Broker to evaluate `can-i-deploy` for the target environment and deployed/released versions. If compatibility evidence against another consumer/provider version is missing, eligibility is not met merely because C107/P206 PASSED.

**Takeaway:** webhooks solve **detection latency and work orchestration**; provider verification supplies **technical evidence**; deploy gates enforce **environment-aware compatibility decisions**.

## 13. Guided Hands-On Practice

Suppose you have:

- Checkout consumer tests written with Pact JVM.
- Pricing Spring Boot provider and provider states with an isolated test database.
- Pact Broker with active consumer/provider versions and branches.
- A CI system with a job-trigger API and a receiver accepting HTTPS POST.

### Part A — Configuring the Webhook

1. Register a webhook on event `contract_requiring_verification_published`, scoped to provider `pricing`; restrict consumer `checkout` if desired by policy.
2. Choose endpoint and dedicated credentials. Ensure receiver never executes shell commands directly from request bodies.
3. Establish Pricing branch/commit selection rules; e.g., webhook always verifies current Pricing main.
4. Log correlation from webhook to CI job ID and Pact identity, without logging secrets.
5. Test delivery in a test environment; distinguish testing the endpoint from actually triggering a **verification-needed event** in the Broker.

### Part B — Testing Functional Flow

6. Publish Checkout C107 Pact adding `discountMinor`.
7. Confirm receiver gets signal and creates exactly one Pricing job, even when delivery replays.
8. Run verifier over HTTP against the current Pricing build without mocking controllers/services to fake responses.
9. While Pricing lacks the field, record **verification FAIL** in the Broker. Confirm webhook HTTP 202 is not mistaken for PASS.
10. Add the field in Pricing P206, re-verify on provider code change, and publish results under the exact version.
11. Run compatibility check for the target environment, not just checking pending job exit code.

### Part C — Resilience

12. Simulate receiver returning 500 once; verify policy retry and deduplication on redelivery.
13. Simulate queue receiving signal while CI fails to start; prove alerting/reconciliation catches it.
14. Send payloads with a different provider, Pact URL outside Broker host, or branch with dangerous characters; receiver must reject/never execute untrusted shell commands.
15. Publish two Pacts back-to-back and let the newer job finish before the older one; verify dashboard/deploy logic relies on version/content rather than finish order.
16. Create two provider builds P205 and P206 for the same Pact; idempotency must not block P206's fresh verification.

**Completion criteria:** when a consumer publishes a Pact genuinely needing verification, a provider CI job is scheduled safely; the job checks the right Pact on the right provider version, publishes results, handles duplicates/retries, and deployment decisions rely solely on relevant compatibility evidence.

## 14. Production Deployment Checklist

Before enabling webhooks in production CI/CD, review:

- [ ] Event type is genuinely the **contract requiring verification** event supported by your Broker version.
- [ ] Webhook is scoped to the right provider/consumer and does not accidentally trigger system-wide.
- [ ] Receiver enforces HTTPS, auth, request limits, and URL allowlist policy.
- [ ] Credentials do not appear in URLs, logs, or Pact files; rotated per policy.
- [ ] Payloads are never allowed to choose arbitrary shell commands, repositories, or credentials.
- [ ] Triggers are idempotent; bounded retries, dead-letter, or manual replay supported when needed.
- [ ] Correlation ID traces from delivery to queue, CI job, Pact identity, and verification result.
- [ ] Job resolves exact Pricing source commit/branch and exact Pact(s) requiring checks.
- [ ] Provider verification calls the real Spring Boot implementation at the contract boundary.
- [ ] Provider states are isolated, resetting fixtures without using uncontrolled shared databases.
- [ ] PASS/FAIL results are published with exact provider version/branch.
- [ ] Pending/WIP is understood properly; green build does not automatically equal contract PASS.
- [ ] Provider commits still trigger verification even when consumer Pacts do not change.
- [ ] Release pipelines use compatibility evidence and `can-i-deploy` for the target environment.
- [ ] Alerts exist for delivery/job/publication failures plus reconciliation for missed webhooks.

## Summary

**Webhooks triggering verification of contracts needing checks** connect Pact Broker with provider CI when consumers publish new expectations requiring evaluation. The `contract_requiring_verification_published` event specifically serves this goal, though event firing and Pact selection must match Broker version, branch selectors, and project policies. In Java/Spring, triggered jobs must run Pact JVM provider verification against the real build with isolated provider states, then publish results attached to the exact provider version. Protect webhooks with authentication, allowlists, idempotency, bounded retries, and monitoring. Finally, **a successful webhook does not mean contracts are compatible**: only complete verification evidence and environment-scoped `can-i-deploy` checks support safe deployment decisions.
