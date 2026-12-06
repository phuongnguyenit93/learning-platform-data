# Synthetic Checks for Login and Critical Transaction Journeys

An API health endpoint returning HTTP 200 does not prove users can log in or complete a transaction. DNS and TLS can work while the authentication service fails; an API can return 2xx while tokens are unusable; checkout can load while order confirmation or payment fails. To test end-to-end experience, run synthetic journeys that simulate the critical steps users perform.

In `DEVOPS_ALERTING_STRATEGY`, synthetic journeys provide an independent signal when real traffic is low, catch failures before widespread user reports arrive, and verify that components work together. This lesson focuses on two core journeys: login and primary transactions. Each journey needs a clear goal, safe test data, meaningful verification steps, alertable metrics, and a triage workflow when a step fails.

## 1. What Synthetic Journeys Test

Synthetic monitoring proactively sends scheduled test requests and verifies outcomes. It answers the question: "If a user tried to run this journey right now, would the critical steps succeed?"

Distinguishing testing types:

| Type | Purpose | When Run | Operational Value |
| --- | --- | --- | --- |
| Unit/integration test | Verify logic and interactions in code or test environments | CI/CD, pre-release | Catches defects in software changes |
| Synthetic journey | Execute a user flow across live running components | Periodically in the target environment | Detects runtime, dependency, routing, auth, and transaction failures |
| Real-user monitoring (RUM) | Observe actual user experience | Continuously with real traffic | Shows real-world distributions across clients, devices, and networks |
| Health/readiness check | Check if a component is alive or ready for traffic | Continuously or by orchestrator | Supports workload orchestration; does not prove full journeys work |

Synthetic journeys complement RUM and real telemetry. They do not represent every device, account, network, or user behavior. A passing probe does not prove all users succeed; cross-check against real-traffic SLIs.

## 2. Selecting Critical Journeys by User Value

Do not build probes for every endpoint. Select journeys with high business value that can be tested safely and repeatedly under clear ownership.

Example two journeys:

**Login:**

1. Resolve DNS and establish a TLS connection to the public or user-facing endpoint.
2. Send the login initiation request to the identity service.
3. Authenticate using a dedicated synthetic account in an approved test tenant.
4. Receive the session/token and verify required properties such as status, audience, expiry, or scopes per API contract.
5. Call an authenticated endpoint, such as reading a test profile or fetching user settings.
6. Confirm the response belongs to the test account and leaks no out-of-scope data.
7. Log out or revoke the session if supported by the journey and system.

**Primary Transaction:**

1. Create or fetch a prepared test cart or object.
2. Calculate pricing, check inventory, or validate required business preconditions.
3. Create a test transaction using a unique idempotency key for the run.
4. Execute the payment step through an approved sandbox, test processor, or zero-charge mechanism.
5. Confirm the transaction moves to the expected state and receives a reference ID.
6. Read back the result from the API or relevant downstream system.
7. Void/cancel/refund the test transaction or clean up data per the designed workflow.

Exact steps depend on the product. The journey should reflect a genuinely meaningful user transaction rather than calling isolated endpoints separately.

## 3. Defining Success Criteria for Each Step

Never treat every HTTP 2xx as success. Each step must verify both protocol behavior and business semantics.

| Step | Technical Check | Semantic Check |
| --- | --- | --- |
| DNS/TLS | DNS resolves, handshake succeeds, certificate valid | Hostname and endpoint match target environment |
| Login | Response within timeout, status code matches contract | Valid session/token, right audience/scope, not expired |
| Authenticated API call | Request accepted, no timeout | Returns expected test object, no cross-tenant data |
| Create transaction | API returns valid transaction ID and status | Transaction bound to idempotency key and expected test data |
| Sandbox payment | Test processor responds per scenario | Authorization/capture status matches test case |
| Read-back check | Downstream API responds within limits | Transaction state persisted and consistent |
| Cleanup | Cleanup action completes | No test transactions left in states affecting operations |

Criteria should cover expected status, minimal schema, required fields, time limits, and business conditions. Avoid logging full response bodies when tokens, personal data, or sensitive fields exist; log only approved verification fields.

## 4. Designing Safe Test Accounts and Data

Synthetic journey quality depends on accounts and test data. A probe using real employee accounts or real customer data can cause side effects and security risks.

Use:

- Dedicated synthetic accounts per environment or approved test tenant.
- Least privilege, sufficient only to run the tested journey.
- Clearly identifiable dummy data containing no real PII.
- Secrets stored in a secret manager, issued via workload identity or short-lived credentials where possible.
- Unique idempotency keys per transaction run, without placing those keys in metric labels.
- Safe repeatable cleanup plus mechanisms to sweep interrupted runs.

Never hard-code passwords, client secrets, API keys, or tokens in source code, YAML alert rules, logs, or dashboards. Never put credentials in URLs. When credentials expire or are revoked, probes should emit a distinct auth/config signal so owners rotate secrets rather than retrying endlessly as a service outage.

In production, only run journeys with controlled impact. Payment transactions must use sandboxes, test processors, test cards, or zero-value/void mechanisms approved by business and finance teams. Never create real financial charges, hold funds, ship goods, issue invoices, or trigger customer notifications.

## 5. Isolating Side Effects and Guaranteeing Cleanup

A transaction probe can create orders, inventory reservations, payment intents, emails, or downstream messages. Without isolation, probes pollute data, consume inventory, incur costs, or trigger real business workflows.

Safe design requires:

1. A dedicated test tenant or data namespace identifiable via internal metadata.
2. Test accounts and products that cannot be confused with real users or real orders.
3. Idempotency keys so retries do not spawn unintended duplicate transactions.
4. Cleanup/void logic executed both on success and when an intermediate step fails.
5. A reconciliation job that finds orphaned test transactions and cleans them up per policy.
6. Caps on probe frequency and execution rate so probes add negligible load.
7. A kill switch to halt the journey immediately if tests cause unexpected impact.

Failed cleanup is a signal to monitor separately. A journey might test the API successfully yet leave behind an unclosed reservation or payment intent. Never mark the overall check successful if cleanup is a required step of the test case.

## 6. Running Probes from Multiple Perspectives

A journey running only inside the cluster can miss public DNS, CDN, WAF, ingress, or user-network failures. Conversely, running probes only externally makes it harder to tell application faults apart from intermediate network issues.

You can deploy:

- **External probes:** run from one or more network locations near users to check DNS, TLS, edge, gateway, and public APIs.
- **Internal probes:** run from internal networks or clusters to test service-to-service paths and internal dependencies.
- **Regional probes:** run in regions serving users, especially when traffic and dependencies vary by geography.
- **Canary probes:** target a specific deployment version or rollout lane to catch regressions after rollout.

Do not run every journey from excessive locations. Choose vantage points based on user geography, architecture, and detection goals. If multiple probes share a DNS resolver, cloud account, or secret backend, they can fail together from one shared dependency; keep those shared dependencies in mind when interpreting failures.

## 7. Setting Appropriate Frequency, Timeouts, and Retries

Running probes too infrequently misses brief outages; running them too frequently adds load, cost, and turns monitoring into a traffic source.

When designing, specify:

- Run interval aligned with journey criticality and detection time goals.
- Per-request timeouts and overall journey timeout.
- Spacing between runs and overlap prevention if a run hangs.
- Retry counts within a journey and how first-attempt outcomes are recorded.
- Consecutive failures or windowed failure thresholds to trigger alerts.
- Retention duration for results and debug artifacts.

Use retries carefully. If login fails on the first attempt and passes on retry, the journey eventually succeeds yet users may still encounter intermittent errors. Record both `first-attempt` and `final` results; do not let retries hide flakiness or degradation. For transaction creation, retries must use idempotency keys and respect API semantics.

An example schedule might run every minute for login and every few minutes for transaction journeys, though real intervals depend on load, SLOs, cost, and cleanup capacity. Total timeout should be shorter than the run interval to avoid overlapping runs piling up.

## 8. Measuring Outcomes with Bounded-Cardinality Metrics

Probes should export aggregatable, alertable metrics. Example metric schema:

| Metric | Suggested Type | Meaning |
| --- | --- | --- |
| `synthetic_journey_runs_total` | Counter | Run counts by journey and final outcome |
| `synthetic_journey_step_runs_total` | Counter | Execution counts per step and outcome |
| `synthetic_journey_duration_seconds` | Histogram | Total journey duration |
| `synthetic_journey_step_duration_seconds` | Histogram | Duration of each step |
| `synthetic_journey_last_success_timestamp_seconds` | Gauge | Unix timestamp of the most recent success |
| `synthetic_runner_up` | Gauge | Whether the runner/exporter is running and scraped |

Bounded labels may include `service`, `environment`, `region`, `journey`, `step`, and `result`. Never put `run_id`, email, username, token, order ID, trace ID, or URLs with dynamic parameters into labels, as cardinality explodes and data can leak. Per-run identifiers belong in access-controlled logs, not time-series labels.

Track at least `success`, `failed`, `timeout`, and `cleanup_failed` outcomes to distinguish causes. Do not collapse everything into a single boolean if responders need to know which step failed.

## 9. Example Instrumentation for Journey Outcomes

A runner can increment counters after each run and update the success timestamp:

```text
synthetic_journey_runs_total{
  service="customer-api",
  environment="production",
  region="ap-southeast-1",
  journey="login",
  result="success"
} 1250

synthetic_journey_runs_total{
  service="customer-api",
  environment="production",
  region="ap-southeast-1",
  journey="login",
  result="failed"
} 3

synthetic_journey_last_success_timestamp_seconds{
  service="customer-api",
  environment="production",
  region="ap-southeast-1",
  journey="login"
} 1796120000
```

These values are illustrative only. Counters must be initialized and scraped reliably; timestamps must update only after a journey completes successfully as defined. If a runner stops emitting metrics, configure separate target/runner alerts or `absent_over_time` to detect disappearing series.

Never put credentials or response bodies into metrics. For detailed errors, log standardized error codes linked from dashboards/runbooks rather than labeling by free-form error strings.

## 10. Designing Alerts for Login and Transaction Journeys

Good alerts catch both journey failures and stopped probes. Illustrative Prometheus rules:

```yaml
groups:
  - name: synthetic-critical-journeys
    rules:
      - alert: SyntheticLoginJourneyFailing
        expr: |
          sum by (service, environment, region) (
            increase(synthetic_journey_runs_total{
              journey="login",
              result="failed"
            }[5m])
          ) >= 2
        for: 1m
        labels:
          severity: page
          team: identity
        annotations:
          summary: "Synthetic login journey failing"
          description: "At least two login journey runs failed within 5 minutes in {{ $labels.region }}."

      - alert: SyntheticTransactionJourneyFailing
        expr: |
          sum by (service, environment, region) (
            increase(synthetic_journey_runs_total{
              journey="primary_transaction",
              result="failed"
            }[10m])
          ) >= 2
        for: 1m
        labels:
          severity: page
          team: transactions
        annotations:
          summary: "Synthetic primary transaction journey failing"
          description: "Consecutive synthetic transaction checks failed to complete in {{ $labels.region }}."

      - alert: SyntheticJourneyNoRecentSuccess
        expr: |
          time() - synthetic_journey_last_success_timestamp_seconds > 600
        for: 2m
        labels:
          severity: warning
          team: reliability
        annotations:
          summary: "Synthetic journey has no recent success"

      - alert: SyntheticRunnerMissing
        expr: |
          absent_over_time(synthetic_runner_up{environment="production"}[5m])
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Production synthetic runner metrics missing"
```

Thresholds in these examples must be tuned to probe cadence, SLOs, and criticality. Failure rules count failures in a window rather than reacting to a single isolated run. If a probe runs every 5 minutes, `>= 2` in 5 minutes will not work; align windows with schedules. Timestamp rules should scope label selectors to avoid firing unintentionally for out-of-scope environments. `absent_over_time` rules should be scoped per job/region if you need to pinpoint which runner disappeared.

Never use `SyntheticRunnerMissing` alone to conclude the API is down. It means the check source stopped reporting; the service may still be healthy. Likewise, if journeys fail while RUM and real traffic remain healthy, inspect test accounts, secrets, test fixtures, or probe network paths before concluding users are affected.

## 11. Combining Synthetics with Real-Traffic SLIs/SLOs

Synthetic journeys are proactive signals, whereas request-based SLIs measure real events per the SLO definition. Interpret them together:

| Synthetic | Real Traffic / SLI | Interpretation to Consider |
| --- | --- | --- |
| Fail | Error ratio or SLO burn rising | Strong evidence of user impact; page per policy |
| Fail | Real traffic normal | Possibly test account, fixture, probe path, or small cohort issue; verify scope before concluding |
| Success | Error ratio rising | Probe does not cover affected flow or real traffic fails for another client/cohort |
| Success | No traffic | Service may be idle; probe shows tested steps still work at run time |
| No data | SLI normal | Check runner/exporter/telemetry; do not assume service health |
| No data | SLI also missing | Possible multi-source observability outage; trigger telemetry-health workflow and independent checks |

Do not add synthetic requests into request-based SLO denominators unless the SLO explicitly includes them. If a probe-based or time-based availability SLI is needed, define its measurement source and formula separately. A synthetic pass is not a real user request.

## 12. Diagnosing Step Failures

Notifications should state the journey, step, region, run, and standardized error type. Investigation can proceed in order:

1. Determine whether one step or the entire journey is failing.
2. Compare results across regions and between external/internal probes.
3. Check DNS, TLS, gateway, and status codes before diving into application logic.
4. For login, inspect identity provider, token issuance, audience/scopes, session store, and protected endpoints.
5. For transactions, inspect cart/order, pricing, inventory, payment sandbox, idempotency, and downstream states.
6. Correlate logs/traces using the run's correlation ID; never put dynamic IDs into metric labels.
7. Check recent deploys, feature flags, certificates, secret rotations, and dependency changes.
8. Verify cleanup succeeded and no lingering side effects remain.
9. Cross-check RUM/real SLIs to establish real user scope.

A failure only in cleanup may not block users from logging in, yet still needs remediation to prevent test data accumulation. A token audience bug can make the login endpoint return 200 while the subsequent protected API call fails; always test the whole journey rather than stopping at the first response.

## 13. Controlling Probe Load and Impact

Probes are still traffic. If multiple regions run on identical schedules, runs can align into bursts. Make sure to:

- Stagger execution times (jitter) so runners do not all start on the exact same second.
- Cap concurrency and total requests per service.
- Enforce clear timeouts and cancel work when a journey expires.
- Avoid retries creating duplicate transactions; use idempotency on writes.
- Use endpoints and test data designed for synthetic traffic.
- Track synthetic traffic share of total requests and associated cost.
- Maintain a kill switch if probes cause unexpected load or side effects.

Do not run probes at high frequency just to make dashboards look continuously updated. Frequency needs to meet detection targets without straining the tested service.

## 14. Securing Synthetic Identities and Data

A synthetic account is still a privileged identity. Apply:

- Separate accounts per environment and purpose; never use customer or employee accounts.
- Least-privilege scopes, restricted to test tenants and test data.
- Credentials stored in a secret manager and rotated per policy.
- Never write tokens, cookies, passwords, payment data, or PII into logs, traces, screenshots, or alert annotations.
- Synthetic dummy data and approved payment sandboxes/test processors.
- Audit logging for side-effecting actions and restricted runner permissions.
- Deletion of test data per retention/cleanup policies.

If a probe can send outbound emails, SMS, or webhooks, route them to a sink/test destination or block delivery to real users. Never let a login or transaction check send real messages or execute real-value transactions.

## 15. Scenario Test Matrix

Before enabling production paging, test success paths, failure paths, and failures of the probe system itself:

| Scenario | Expected Result | Signal / Alert to Verify |
| --- | --- | --- |
| Valid login and protected API call succeed | Journey success | Success counter and duration update |
| Synthetic credential expired | Journey fails at auth step with clear classification | Auth/config alert; no secret leaked |
| Issued token has wrong scope/audience | Protected API step fails even if login returns 2xx | Login journey fail alert and error code logged |
| DNS/TLS endpoint fails in one region | That region's probe fails; others may succeed | Regional alert without losing scope |
| Sandbox transaction completes | Expected status and reference; cleanup succeeds | Journey success and zero leftover side effects |
| Payment sandbox declines per test case | Payment step fails per expected test outcome | Simulated decline not mistaken for real provider outage |
| API slows past journey timeout | Journey timeout | Latency/timeout alert and duration histogram |
| Runner stops or metrics unscraped | No new results | Independent runner/target missing alert |
| Probe retries then succeeds | Final result success while first-attempt failure recorded | Retry/intermittent-failure metric increments |
| Cleanup fails | Journey `cleanup_failed` or distinct state | Cleanup and reconciliation alert |
| Two runners execute concurrently | Idempotency prevents duplicate transactions | No duplicate orders/payments created |
| Single isolated probe fails then recovers | Does not page if policy requires multiple failures | Failure counter updates; alert obeys threshold |

Maintain test fixtures for each failure mode and verify notifications reach the right team, severity, dashboard, query, and runbook. Test stopped runners too so "no results" is never confused with "journey healthy."

## 16. Gradual Rollout and Calibration

Do not enable a new journey with paging on day one before knowing baselines and probe impact. Roll out in phases:

1. Run in sandbox to validate logic, fixtures, and cleanup.
2. Run in staging against components matching production as closely as possible.
3. Run as a production canary with approved safe accounts and transactions; send results only to dashboards or monitoring channels first.
4. Observe baseline success, duration, retries, cleanup, and regional differences.
5. Conduct controlled failure drills and verify alerts, routing, and notifications.
6. Enable paging only after failure criteria, consecutive-run thresholds, and runbooks are approved by owners.
7. Review false positives/negatives after deployments and dependency changes.

If probes frequently fail due to flaky fixtures or expired credentials, fix the test harness before raising severity. If probes pass steadily while RUM/real SLIs show outages the probes miss, expand the journey or add matching cohorts/regions/devices.

## 17. End-to-End Example: Login Followed by Test Transaction

An e-commerce platform wants to verify core journeys from a user's perspective in two regions. The runner logs in using a synthetic account, fetches the cart via API, creates a test order, pays through the sandbox, reads back order status, and runs cleanup.

On each run, the runner emits:

- `journey=login` or `journey=primary_transaction`.
- `step` from a bounded vocabulary: `authenticate`, `get_cart`, `create_order`, `sandbox_payment`, `verify_order`, `cleanup`.
- `result` as `success`, `failed`, `timeout`, or `cleanup_failed`.
- Total duration and per-step duration.
- Last-success timestamp and runner health status.

Metrics are grouped by service, environment, region, journey, and step. Correlation IDs stay in protected logs only. If login fails consecutively in both regions, the identity alert pages. If only sandbox payment fails in one region, the alert routes to the transactions team with a step-breakdown dashboard. If a runner stops reporting metrics, a telemetry alert routes to observability rather than claiming real transactions are down.

When the alert reaches on-call, the notification specifies the failed journey and step, region, failure count, last-success time, and dashboard/query/runbook links. The responder immediately knows whether the fault lies in identity, order service, payment sandbox, or the runner itself.

## 18. Principles to Remember

- Test end-to-end journeys instead of relying solely on health endpoints or HTTP 2xx.
- Choose login and transaction journeys by user value; define every step and success condition explicitly.
- Use synthetic accounts, dummy data, isolated tenants, and approved payment sandboxes/test processors.
- Isolate side effects via idempotency, cleanup, reconciliation, and kill switches.
- Run probes from external, internal, and regional perspectives matching your architecture.
- Record both first-attempt and final outcomes so retries do not hide intermittent faults.
- Use bounded-cardinality metric labels; keep credentials, PII, and per-run IDs out of labels.
- Alert on both journey failures and missing runners/telemetry; never treat no-data as success.
- Cross-check synthetics with RUM and real SLIs/SLOs; never fold synthetic requests into request-based SLOs unless defined.
- Bound frequency, timeouts, concurrency, retries, and cost so probes do not create load or unintended side effects.
- Test auth, token, DNS/TLS, payment, timeout, cleanup, runner failure, and duplicate-transaction cases before enabling paging.
