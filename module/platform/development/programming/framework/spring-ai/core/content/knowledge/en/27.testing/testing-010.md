# Managing Secrets, Costs, and Test Execution Conditions in CI

Testing Spring AI applications differs from testing ordinary services in one key respect: some tests may send data to external providers, use real credentials, consume billed tokens/images, and be affected by rate limits or network conditions. Running all such tests on every pull request can expose secrets in CI, generate unpredictable costs, or cause random failures whenever a provider is temporarily unavailable.

A well-structured pipeline cleanly separates provider-free tests, stub-based contract tests, controlled integration tests, and live-provider smoke tests. Credentials are supplied via the CI secret store, granted only to jobs that need them, and never appear in logs. Live tests require explicit opt-in flags, strict request/token limits, and synthetic data; when a live run is requested without credentials or beyond budget, the job must fail with a meaningful configuration error rather than silently reporting success.

This lesson focuses on managing secrets, controlling costs, and gating Spring AI test execution in CI: from test profiles, fake providers, credential isolation, and PR/fork security to quotas, rate limits, test gating, log redaction, and result reporting.

## Learning Objectives

After this lesson, you will be able to:

- Separate unit, contract, integration, and live-provider tests.
- Configure test profiles so unit tests make no network or real-provider calls.
- Manage API keys via CI secret stores and environment variables.
- Restrict secret access by job, branch, and environment.
- Protect credentials from leaking into logs, artifacts, exceptions, and test reports.
- Gate live tests explicitly and distinguish skipped from passed results.
- Bound requests, tokens, output size, concurrency, retries, and costs in CI.
- Use synthetic data, dedicated test projects/accounts, and provider allowlists.
- Handle rate limits, timeouts, and provider errors without making the unit suite flaky.
- Design CI pipelines with clear, auditable outcomes.

## 1. Why Do Spring AI Tests Need Dedicated Conditions?

A test calling a real model can depend on many factors outside application code:

- Provider API keys, projects, quotas, and permissions.
- Model IDs, deployments, regions, and endpoint availability.
- Internet connectivity, DNS, TLS, proxies, and rate limits.
- Provider queuing and processing latency.
- Model version changes or non-deterministic output.
- Costs per token, image, request, or media type.
- Provider data retention and processing policies.

Therefore, a test failure does not necessarily mean application logic is broken. Conversely, a unit test mocking `ChatModel` does not prove real credentials, adapters, or endpoints are configured properly.

### Separating Test Types by Goal

| Test Type | Real Provider? | Where It Runs | Goal |
|---|---|---|---|
| Unit test | No | Every pull request | Verify logic, mapping, policies, validation |
| Contract/adapter test | No, uses stub/mock server | Pull requests and `main` | Verify request/response mapping, headers, error handling |
| Internal integration test | Not required | Pull requests or `main` | Verify Spring context, wiring, database/vector store tests |
| Live provider integration | Yes | Controlled opt-in job | Verify real credentials, endpoints, models, and adapters |
| Scheduled smoke test | Yes | Scheduled or post-deploy | Detect expired credentials, model/deployment, or provider changes |

Never use live-provider tests to replace unit tests. Logic tests must be fast, deterministic, and offline; live tests verify only what cannot be reliably simulated.

## 2. Designing a Provider-Independent Test Profile

Spring Boot can use a dedicated test profile—such as `test`—to wire fake beans or test adapters. Unit tests should never need a real API key to start the application context.

Example `application-test.yml`:

```yaml
app:
  ai:
    live-provider-tests-enabled: false
    max-test-requests: 0
    max-output-tokens: 128

spring:
  main:
    banner-mode: off
```

These `app.ai.*` properties are application-defined, not built-in Spring AI properties. The test profile should supply test beans in place of provider beans whenever tests only check business logic.

### Using a Fake `ChatModel` or Mocked Service

Example service depending on `ChatModel`:

```java
@Service
public class AnswerService {
    private final ChatModel chatModel;

    public AnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        return chatModel.call(question);
    }
}
```

In unit tests, mock the model to verify the service calls the contract properly:

```java
@ExtendWith(MockitoExtension.class)
class AnswerServiceTest {
    @Mock
    ChatModel chatModel;

    @InjectMocks
    AnswerService answerService;

    @Test
    void returnsModelResponse() {
        when(chatModel.call("How does RAG work?"))
            .thenReturn("RAG retrieves context before generation.");

        String answer = answerService.answer("How does RAG work?");

        assertThat(answer)
            .isEqualTo("RAG retrieves context before generation.");
        verify(chatModel).call("How does RAG work?");
    }
}
```

This snippet illustrates the `ChatModel.call(String)` method; for tests using `Prompt`/`ChatResponse`, mock the corresponding overload or wrap the model behind an application interface so tests are less coupled to the API.

### Testing Adapters with a Stub Server

When verifying actual HTTP requests produced by a provider adapter, use a mock web server or stub server to verify:

- URL/path, HTTP method, and content type.
- Whether authentication headers are attached without printing secret values.
- Request body/options serialize properly.
- Response bodies map into Spring AI responses.
- HTTP 400, 401, 429, 5xx, timeouts, and error responses are handled properly.

A stub server incurs zero model cost and enables testing failures that are hard to reproduce against a real provider.

## 3. Partitioning Tests by Profile and Tag

Use JUnit tags or Maven/Gradle test tasks to split suites:

| Tag/Suite | Examples | Condition |
|---|---|---|
| `unit` | Prompt builder, router, quota policy | Always runs; no secrets/network needed |
| `contract` | Serialization and error mapping | Runs with stub server |
| `integration` | Spring wiring, persistence, vector store tests | Uses isolated dependencies or test containers |
| `live-ai` | Calls real `ChatModel`, embeddings, or moderation | Runs only when explicitly enabled and credentials are present |
| `smoke-ai` | One small request verifying provider post-deploy | Runs on schedule or controlled release gates |

JUnit example:

```java
@Tag("live-ai")
class LiveChatProviderTest {
    // This test calls a real provider; only run in jobs provisioned with credentials.
}
```

In Maven, tags can be selected via the project's Surefire/Failsafe configuration. Exact syntax depends on your build plugins and structure; do not assume every project uses identical task names.

### Distinguishing Skipped from Passed

If live tests are skipped because secrets are absent, reports must show `SKIPPED` or `NOT_RUN`, never `PASSED`. This makes clear to reviewers that local logic was tested while the live provider was not verified.

Conversely, if a job is explicitly configured to require live tests and credentials are missing, the job should fail fast with a message like `missing required CI secret` rather than silently skipping. That prevents environment misconfigurations from going unnoticed.

## 4. Managing API Keys with the CI Secret Store

Never store API keys in source code, `application.yml`, committed `.env` files, test fixtures, or command-line arguments. Use the CI secret store or a secret manager accessible to CI.

Spring Boot commonly reads configuration from environment variables. Illustrative provider property:

```yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY:}
```

Property and starter names must match the Spring AI version and adapter in use. An empty default value is appropriate only when the application context can start without a live provider; never treat it as a valid credential.

In CI, map secrets only into the environment of jobs/steps that genuinely need to call the provider:

```yaml
env:
  SPRING_AI_OPENAI_API_KEY: ${{ secrets.SPRING_AI_OPENAI_API_KEY }}
  AI_LIVE_TESTS_ENABLED: "true"
```

This illustrates GitHub Actions syntax. In other CI systems, use the corresponding secret variables or secret manager integration. Never write secret values into config files uploaded as build artifacts.

### Least-Privilege Principles

- Use a dedicated CI project or credential instead of a developer's personal key.
- Grant permissions only to the models/deployments needed for testing.
- Set low quotas and a separate budget for the test environment.
- Use separate credentials for dev, staging, and production.
- Rotate keys on a schedule and revoke them immediately if a runner/job is suspected compromised.
- Prefer short-lived credentials or OIDC federation when supported by the provider/cloud.
- Never grant production secrets to unit tests or untrusted pull requests.

Secrets should be injected at runtime. If CI supports OIDC, fetch short-lived tokens from a cloud secret manager instead of storing long-lived credentials in CI. Availability depends on your CI platform and provider.

## 5. Protecting Secrets in Logs, Artifacts, and Test Reports

CI logs are usually readable by far more people than the secret store. An API key printed to logs can persist in artifacts, log retention, or failure notification copies long after the job finishes.

Never do any of the following:

- `echo`, `Write-Host`, or `print` secret values.
- Run `env`, `printenv`, or dump the full process environment while a job holds secrets.
- Enable shell tracing like `set -x` around commands carrying credentials.
- Pass keys in command-line arguments that can appear in process listings.
- Log HTTP `Authorization` headers or full raw request objects.
- Upload config files with resolved placeholders as artifacts.
- Include secrets in assertion messages, exceptions, or test reports.

### Redaction and Safe Logging

Logs should record sufficient metadata for investigation:

- Provider/model profile.
- Test name and non-sensitive correlation ID.
- HTTP status/error category.
- Duration, attempt count, and usage if available.
- Outcome: `PASSED`, `FAILED`, `SKIPPED`.

Do not log raw prompts/responses if they could contain personal data or confidential content. When payload debugging is needed, use synthetic fixtures, schema-based redaction, and restricted access.

CI secret masking is only a secondary defense; it does not replace avoiding printing secrets in the first place. Maskers can fail to recognize transformed, encoded, or partial credentials.

## 6. Securing Pull Requests and Forks

Pull requests from forks or untrusted sources can modify test/build scripts to read environment variables or exfiltrate secrets. Never expose provider keys to jobs running untrusted code.

A typical safe policy includes:

- Unit/contract tests run on every pull request with zero provider secrets.
- Live-provider tests run on protected branches/releases or environments requiring approval.
- Pull requests from forks receive no secrets.
- Jobs with secrets only check out and run code that meets repository trust rules.
- CI token permissions and secret-read scopes are scoped per job.
- Workflows never execute scripts from untrusted artifacts or dependencies while secrets remain in the environment.

In GitHub Actions, never recklessly use `pull_request_target` to run fork code in a context with secret access. If a special workflow is required, strictly control the checkout ref and never execute untrusted PR content with credentials.

## 7. Conditions for Enabling Live-Provider Tests

Live tests should be gated behind an explicit flag, such as `AI_LIVE_TESTS_ENABLED=true`. Check all of the following together:

1. The job is running on an authorized branch/environment.
2. Live tests are explicitly enabled.
3. Required credentials are present.
4. The provider/model profile is on the test allowlist.
5. Request/token/cost budgets are sufficient.
6. The test dataset consists of synthetic or approved data.
7. Network/region satisfies provider requirements.

Example test guard:

```java
static void requireLiveTestConfiguration(
        boolean enabled,
        String apiKey,
        String modelProfile) {
    if (!enabled) {
        throw new TestAbortedException("Live AI tests are disabled");
    }
    if (apiKey == null || apiKey.isBlank()) {
        throw new IllegalStateException(
            "Live AI tests are enabled but the provider key is missing");
    }
    if (!Set.of("ci-small-chat", "ci-embedding").contains(modelProfile)) {
        throw new IllegalStateException(
            "Model profile is not allowlisted for CI live tests");
    }
}
```

`TestAbortedException` can mark a test aborted/skipped in JUnit 5. Distinguish between the feature being disabled (valid skip) and the feature being enabled with a missing secret (configuration failure). In practice, use a configuration object and never include the API key in exceptions or logs.

### Do Not Automatically Run Live Tests Just Because a Secret Exists

Having a secret in CI does not mean every job is permitted to use it. Enablement flags, branch protection, environment approvals, and provider allowlists should all gate execution together. This reduces the risk of an unintended workflow generating billed requests.

## 8. Limiting the Cost of Live Tests

Live tests should have a small, fixed budget. Before writing tests, define maximum requests, maximum tokens, model profiles, and run frequency.

Example budget table:

| Item | Illustrative CI Limit |
|---|---:|
| Chat calls per job | Max 3 |
| Output tokens per call | Max 128 |
| Input fixture | One short, synthetic paragraph |
| Embedding batch | Max 5 snippets |
| Image generation | Disabled on PRs; dedicated smoke test if needed |
| Retries | Disabled or max 1 for selected transient errors |
| Concurrency | 1 for small live-provider suites |
| Total cost cap | Bounded by CI project budget |

These are illustrative values; calculate real limits from current pricing and quotas. A job making few requests can still become expensive if prompts or outputs are huge.

### Reducing Costs

- Use small, low-cost models with sufficient capability for smoke tests.
- Set low output token limits.
- Use fixed, short, synthetic input fixtures.
- Do not re-run live tests across every pipeline retry.
- Do not invoke image generation or side-effecting tools if the test does not need them.
- Disable high concurrency to avoid bursts and rate limits.
- Run live tests on schedules, releases, or manual dispatch rather than on every commit.
- Cache dependencies/build artifacts, never provider responses in a way that skips endpoint verification.

### Hard Caps and Reconciliation

Limits in test code do not replace provider-side quotas. Use a dedicated test project/account with a hard quota or billing budget if supported by the provider. Monitor post-job usage and set account-level alerts. If the provider offers no hard spend cap, enforce request/token limits in CI and audit invoices/usage periodically.

## 9. Rate Limits, Retries, and Parallel Test Execution

Multiple tests running in parallel can share a single API key and exceed RPM/TPM limits even if each individual test is tiny.

To prevent this:

- Limit concurrency for the live test suite.
- Disable parallel execution for provider tests when quotas are tight.
- Coordinate tests sharing a provider quota through a single job/queue.
- Isolate credentials/projects when quota isolation is needed.
- Respect `Retry-After` when the provider returns 429.
- Enforce an overall deadline and low retry count.
- Never retry authentication failures, invalid models, or malformed inputs.

Retries increase both cost and request volume. Unit/contract tests can simulate 429/5xx to verify logic without a real provider. Live tests should verify a minimal happy path, never stress-test the provider.

## 10. Using Safe Test Data

Never feed production data, customer documents, or prompts containing secrets into CI just to test a model. Use synthetic fixtures structured similarly to real workloads.

For RAG:

- Create synthetic test documents and isolated vector stores.
- Never index production document repositories in CI.
- Test tenant filters with multi-tenant synthetic data.
- Clean up data after tests finish.

For moderation:

- Use an approved synthetic input set.
- Do not store sensitive raw content in reports.
- Test response structure and policy mapping via stubs for most cases.

For image/audio:

- Use small, licensed/permitted media in well-defined formats.
- Cap byte size, duration, and item count.
- Avoid uploading personal photos or customer data to test providers.

## 11. Example Multi-Stage CI Pipeline

A pipeline can be split into independent jobs:

```mermaid
flowchart TD
    A[Push / Pull request] --> B[Static checks]
    B --> C[Unit tests: no secrets, no network]
    C --> D[Contract tests: stub provider]
    D --> E[Integration tests: isolated dependencies]
    E --> F{Trusted branch and live tests enabled?}
    F -->|No| G[Report live tests as skipped/not run]
    F -->|Yes| H[Acquire scoped CI secret]
    H --> I[Check model allowlist and budget]
    I --> J[Run bounded live smoke tests]
    J --> K[Record usage and redact reports]
```

Jobs that do not need secrets should run first and must never inherit credentials. Live jobs can run separately after approval or on a schedule with minimal secret scope.

### Example GitHub Actions Workflow

This structure is illustrative; task names, test tags, and wrapper paths must match your project's build:

```yaml
name: spring-ai-tests

on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

jobs:
  unit-and-contract:
    runs-on: ubuntu-latest
    env:
      SPRING_PROFILES_ACTIVE: test
      AI_LIVE_TESTS_ENABLED: "false"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run tests without provider credentials
        run: ./mvnw -B test

  live-provider-smoke:
    if: github.event_name != 'pull_request' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: ai-integration
    env:
      SPRING_PROFILES_ACTIVE: ci-live
      AI_LIVE_TESTS_ENABLED: "true"
      SPRING_AI_OPENAI_API_KEY: ${{ secrets.SPRING_AI_OPENAI_API_KEY }}
      AI_TEST_MAX_REQUESTS: "3"
      AI_TEST_MAX_OUTPUT_TOKENS: "128"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Verify live test configuration
        run: ./mvnw -B -DskipTests=false -Dgroups=live-ai test
```

The example above uses GitHub Actions syntax and Maven for illustration. Actual configuration must verify how Surefire/Failsafe selects tags, provider property names, and repository branch/environment rules. For required tests on other branches, adjust gates according to branch protection and approval policies.

Never grant secrets to `pull_request` jobs from forks. The `if` condition in the example is only one gating layer; repositories must still audit workflow permissions, environment protections, token scopes, and checked-out code. Never use `pull_request_target` to run untrusted code in an environment with secrets.

## 12. Fail-Fast Live Test Configuration Checks

Before the suite starts, run a small preflight check:

- Is the live-test flag explicitly enabled?
- Is the API key present? Check boolean/blank only—never print the value.
- Is the model profile on the CI allowlist?
- Are request/token budgets valid and sufficient?
- Does the provider endpoint point to the right test environment?
- Was a production project/credential accidentally selected?

If live tests are not requested, the suite should be marked skipped. If live tests are requested while missing a key, model profile, or budget, the job must fail fast before sending any request. Never send a test request just to "see if the key works" before validating budgets and endpoints.

### Distinguishing Missing Secrets from Invalid Secrets

- **Missing:** environment variable absent or blank; CI configuration error.
- **Invalid:** provider rejects credential; credential/permission error.
- **Expired/revoked:** credential expired or was revoked.
- **Insufficient quota:** credential is valid, but the project ran out of quota.

Never log credentials or full response headers when diagnosing these cases. Log only the error category, safe status code, and provider-approved request/correlation IDs.

## 13. Managing Test Profiles and Spring Boot Configuration

Separate configuration by profile:

- `test`: fake model, stubs, no secrets required.
- `ci-live`: real test provider, secrets injected from CI.
- `local-live`: developer credentials via secret manager/local environment, manually enabled only.

Example application configuration:

```yaml
# application-ci-live.yml
app:
  ai:
    live-provider-tests-enabled: true
    test-max-requests: 3
    test-max-output-tokens: 128
    allowed-model-profiles:
      - ci-small-chat

spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY:}
```

`app.ai.*` are application-defined properties. Provider properties must be cross-checked against your actual starter and Spring AI version. Never put resolved secrets into `application-ci-live.yml`; keep placeholders only.

### Avoiding Unintended Profile Overlaps

Spring profiles can be activated from multiple configuration sources. CI should set profiles explicitly and verify active profiles during preflight. Avoid letting `test` and `ci-live` simultaneously activate real provider beans and fake beans unpredictably.

Use `@Profile`, `@ConditionalOnProperty`, or test bean configurations to select implementations. If required conditions are missing, the application context should fail clearly instead of silently falling back to a default provider.

## 14. Testing Non-Deterministic Outputs

A live model can return different content across runs even for identical inputs. Tests should not compare entire answers against a long fixed string unless testing a deterministic adapter contract.

Prefer checking:

- Response is non-empty and structurally valid.
- JSON/structured output parses cleanly and satisfies invariants.
- Results contain required fields.
- Moderation output has valid schema and categories.
- Streaming emits at least one chunk and terminates in the expected state.
- Embeddings have dimensionality matching the model profile.
- Image output has valid media type/dimensions.

For semantic quality, use rubrics, evaluation sets, and tolerances; never treat a single wording as an oracle. Record model/profile/version and options so changes can be explained.

## 15. Managing Test Parallelism and CI Caches

Unit tests can run in parallel if they share no mutable state. Live tests should use low concurrency or run sequentially to control provider quotas and costs.

Never cache:

- API keys or config files with resolved secrets.
- Responses containing sensitive data.
- Artifacts containing production prompts/responses.
- Quota or token-budget state across jobs in ways that skew accounting.

You may cache Maven/Gradle dependencies and build outputs using safe CI caching mechanisms. Dependency caching must never cause required tests to be skipped; test-result caching should be used only when the build system enforces accurate invalidation and live jobs remain gated separately.

## 16. Test Reporting and Auditing

A good CI report should distinguish:

| Status | Meaning |
|---|---|
| `PASSED` | Test ran and assertions succeeded |
| `FAILED` | Test ran and encountered an error/assertion failure |
| `SKIPPED` | Test did not run because opt-in condition was off or inapplicable |
| `NOT_RUN` | Suite was not invoked in the pipeline |
| `BLOCKED` | Suite was required but lacked prerequisites such as secrets/budget/approval |

For live tests, store sufficient metadata for auditing:

- Commit SHA and CI run ID.
- Provider/model profile and test suite version.
- Execution time and outcome.
- Request/attempt count and usage if returned by the provider.
- Applied budget cap.
- Reason for skip/block/fail.

Never store secrets, raw `Authorization` headers, or sensitive data in reports. If storing sample prompts/responses, use synthetic fixtures with short retention.

## 17. Testing Cost and Limit Guardrails in CI

Write tests for the guardrails themselves:

- When the live-test flag is off, zero provider requests are made.
- When live tests are enabled without secrets, execution fails before calling the provider.
- Models outside the allowlist are rejected.
- Request counts/tokens/outputs exceeding caps are rejected.
- Retries do not exceed max attempts.
- Parallel live tests do not exceed concurrency limits.
- Cost estimates exceeding budget are blocked.
- Actual usage is recorded or marked unavailable.
- Failed jobs still produce a summary free of secrets.

Use a fake provider to verify request counts and budget logic. Only minimal smoke tests need to call a real provider.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Committing API keys into configs/fixtures | Secret exposed and hard to revoke thoroughly | Use secret store and environment injection |
| Granting secrets to all PRs | Untrusted code can exfiltrate keys | Separate unit jobs from live jobs; protect fork PRs |
| Printing environment for debugging | Credentials appear in logs | Log only variable names/presence status |
| Unit tests calling real providers | Slow, costly, and flaky tests | Use fake models or stub servers |
| Live tests auto-skipping on missing keys while reporting green | CI fails to actually verify the provider | Distinguish valid skips from missing-secret failures |
| Running live tests in unbounded parallel | Exceeds RPM/TPM and quotas | Cap concurrency and request counts |
| Omitting output token caps | A single test can generate long, costly output | Cap output tokens and total budget |
| Using production data in CI | Risk of leaking data to providers/logs | Use synthetic fixtures and dedicated test tenants |
| Stacked multi-layer retries | Request counts and costs multiply | Enforce a single retry owner, attempt cap, and deadline |
| Matching model outputs verbatim | Tests become flaky due to non-determinism | Assert schemas, invariants, and rubrics |
| Using production secrets in CI | High blast radius if runner/job is compromised | Dedicated credential/project with least privilege |

## 19. Safe CI Rollout Workflow for Spring AI

When adopting Spring AI tests in CI, proceed in this order:

1. Classify tests into unit, contract, integration, live provider, and scheduled smoke suites.
2. Create a test profile using fakes/stubs so the unit suite needs no network or secrets.
3. Provision a dedicated test project/provider credential with minimal quota and permissions.
4. Store secrets in the CI secret store and inject them only into protected live jobs.
5. Block secrets from fork PRs and untrusted code.
6. Gate live suites behind an explicit flag, branch/environment gate, and provider allowlist.
7. Fail fast when live tests are required but missing secrets, model profiles, or budget.
8. Set request, token, output, concurrency, retry, and cost caps.
9. Use synthetic fixtures, log redaction, and secret-free reports.
10. Run unit/contract tests frequently; run live smoke tests on schedules, releases, or manual gates.
11. Clearly report passed/failed/skipped/blocked counts, usage, and model profile.
12. Rotate/revoke credentials and audit permissions/usage periodically.

## Conclusion

Testing Spring AI in CI requires separating logic verifiable via fakes/stubs from behavior that genuinely needs a provider. Unit and contract tests should run frequently with no secrets or network access; live tests should run only in explicitly enabled jobs with dedicated credentials, provider allowlists, and tight budgets.

Secrets must come from a secret store, be granted only to trusted jobs, and never appear in logs or artifacts. Every live suite needs request, token, output, concurrency, retry, and cost limits; synthetic data; and clear separation between passed, skipped, and blocked states. Under these conditions, CI can verify real integrations when needed while keeping pipelines reliable, protecting credentials, and controlling costs.
