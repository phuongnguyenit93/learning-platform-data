# Synthetic Transaction Monitoring and Active Checks

In **DEVOPS_ALERTING_STRATEGY**, operational alerts must reflect users' ability to get their work done. Metrics from real traffic show what happened to requests already flowing through the system; active checks help detect issues even when no users are sending requests, traffic is too low, or an outage affects only one specific access path.

An **active check** is a probe proactively triggered by a monitoring system on a schedule or upon an event to verify that a component or flow works properly. A **synthetic transaction** is a form of active check that simulates part of a real user journey—such as opening a page, logging in with a test account, searching for an item, and completing a test order confirmation step.

These checks do not replace real-traffic monitoring. They provide a controlled, repeatable perspective that runs even with zero users. For alerts to be useful, checks must represent an important capability, have clear success criteria, cause no unintended side effects, and supply enough context for on-call investigation.

## 1. Distinguishing types of active checks

Not every check needs to simulate a browser or an entire business workflow. Choose the check type based on the question you need to answer:

| Check type | How it runs | What it can detect | Key limitations |
|---|---|---|---|
| Connectivity and endpoint check | Sends requests to a health endpoint, network port, or DNS | Unresponsive service, DNS resolution failures, refused connections | Endpoint may report healthy while real business logic is broken |
| API check | Sends authenticated requests and verifies status, body, headers, or response contract | Broken APIs, auth issues, malformed response payloads | Can miss UI, browser, or multi-step workflow failures |
| Multi-step synthetic transaction | Executes a sequence of actions representing a user journey | Broken business step, disrupted cross-service dependencies, broken sessions | Higher resource cost; sensitive to test data and UI changes |
| Browser check | Uses an automated browser to open pages, interact, and assert outcomes | Page load failures, JavaScript errors, broken UI assets, navigation or interaction issues | Slower execution and requires maintenance when UI changes |
| Multi-location check | Runs the same test from multiple regions or networks | DNS, routing, CDN, firewall, or regional issues | Must distinguish a single probe failure from an outage for users in that region |

A `/health` endpoint returning success only confirms the conditions that endpoint checks. If the endpoint only verifies the process is alive, it does not prove users can log in or create transactions. Conversely, a multi-step synthetic transaction crossing many components detects end-to-end issues but can struggle to pinpoint the failing component. Combining low-level checks with a few critical business journeys balances detection speed and diagnostic precision.

## 2. Selecting journeys to simulate

Start from the critical tasks users must complete, not from the list of endpoints the engineering team happens to have. For example, on a commerce platform:

1. Open the home page or product page.
2. Search for a known test product.
3. Add the product to the shopping cart.
4. Review the cart and calculate the total.
5. Proceed to the test order confirmation step.
6. Confirm the system creates the expected state and record the transaction ID for correlation.

You do not have to run the entire journey on every check. You can break out smaller checks to pinpoint failing steps quickly while running a full end-to-end transaction less frequently to verify that combined steps still work together.

Prioritize journeys by these criteria:

- **Business value:** login, payment, form submission, order creation, data retrieval, or core job execution.
- **Criticality:** if the journey breaks, are users completely blocked or is there a safe workaround?
- **Representativeness:** the check traverses the components and dependencies real users rely on.
- **Testability:** clear expected outcomes, stable test data, and safe post-run cleanup.
- **Operational cost:** execution time, service call volume, resource cost, and maintenance effort.

A good check does not need to simulate every user variant. Pick a small number of high-value journeys, then expand when evidence shows another flow carries significant risk.

## 3. Defining success criteria for each step

Checking only for HTTP 200 is not enough. A request can return 200 while the payload is wrong, the user gets redirected to an error page, or the action was never actually saved. Each step must verify an observable outcome matching the business intent.

Example for a login check:

| Step | Condition to assert | Possible failures |
|---|---|---|
| Open login page | Page loads, form is present, no critical asset load errors | DNS, CDN, frontend, or JavaScript errors |
| Submit test credentials | Authentication request finishes within allowed time | API unavailable, timeout, or expired credentials |
| Receive result | Valid session exists and redirects to the proper logged-in area | Authentication succeeded but session creation or redirect failed |
| Read test user data | Returned content matches expected account and fixture data | Backend, authorization, or data store errors |

For each step, record:

- Expected outcome and actual outcome.
- Execution duration, maximum wait time, and failing step.
- Correlation ID or run ID to join with logs and traces.
- Execution location, environment, version, or relevant configuration.
- Screenshots or sanitized response snippets, if needed for diagnosis.

Set per-step timeouts as well as an overall transaction time limit. If you set only a full-journey timeout, one hanging step can consume the entire budget and hide where the failure occurred. If timeouts are too tight, checks may raise false failures while the system still responds within user-acceptable limits.

## 4. Designing safe test data and test accounts

Synthetic transactions can create login sessions, records, notifications, or state mutations. Design test data from the start so checks do not pollute real users or operational metrics.

- Use dedicated test accounts with least-privilege permissions; never use personal accounts or shared admin accounts.
- Store credentials in an appropriate secrets vault; rotate them before expiration and never log passwords, tokens, or cookies.
- Use identifiable test data, such as order IDs prefixed with `SYNTH-` or a dedicated monitoring tenant.
- Create data reproducibly and clean up safely. Use unique run IDs to prevent collisions between two runs.
- For actions with real-world side effects—such as payments, emails, SMS, or invoicing—use sandboxes, mock gateways, or test flows engineered not to trigger real transactions.
- Never run arbitrary delete or rollback operations if they could affect other data. Cleanup must target only resources created by that specific run.
- If a real transaction cannot be executed safely, test up to the step right before the irreversible action and verify the system is ready to perform it.

Checks must prevent overlapping runs. If a previous run has not finished when the next starts, two runs can contend over the same data, create duplicate records, or corrupt results. Use per-journey/account locks, lock TTLs, and idempotency keys if supported by the API. Locks must expire automatically so a crashed process does not halt checks indefinitely.

## 5. Choosing run locations and frequencies

Run locations determine which portion of the path is observed. A check running inside the same internal network as the service can verify backend operation, yet miss public DNS, certificate, CDN, or Internet routing failures.

Consider these locations:

- **Outside the service network:** verifies users can reach the service through public DNS, TLS, CDN, gateway, and edge layers.
- **Inside each deployment region:** checks internal paths, regional dependencies, and local serving capacity.
- **From networks or regions representing users:** catches geographic, ISP, or access-path issues.
- **From a controlled environment:** probes internal dependencies privately without exposing endpoints or credentials publicly.

You do not need to run every transaction from every location. Pick locations based on user distribution and the failure modes you want to catch. If a service runs in a single region yet serves global users, run at least one check from outside the deployment region to evaluate the end-to-end access path.

Frequency should balance target detection time, journey stability, and cost. A lightweight endpoint check can run more often than a multi-step browser transaction. Reference schedule:

| Check | Reference frequency | Purpose |
|---|---|---|
| Simple endpoint or DNS/TLS check | 30–60 seconds | Quickly detect connectivity loss or unresponsive endpoints |
| Lightweight business API check | 1–5 minutes | Confirm authentication and processing of a key operation |
| Multi-step end-to-end transaction | 5–15 minutes | Verify components coordinate into a complete journey |
| Deep browser check | 10–30 minutes or on demand | Detect UI and user-interaction failures |

These are design reference ranges, not default configurations. Tune them to detection RTO, SLOs, runtime, generated load, and environment tolerance. Avoid having multiple vantage points fire at the exact same fixed instant; add jitter to reduce load spikes. Also avoid frequencies so high that synthetic traffic itself causes overload or masks real errors.

## 6. Distinguishing service failures from check failures

A single failed run does not automatically mean the service is broken. The culprit could be the service, the probe's network, the test account, test data, UI changes, or the script itself. Before using results as alert signals, classify and verify them.

Signals to distinguish:

| Symptom | Likely area to investigate |
|---|---|
| Multiple locations fail at the same step | Service outage or shared dependency failure |
| Only one location fails while others succeed | Network, DNS, routing, or configuration specific to that vantage point |
| All transactions using one account fail | Expired credentials, locked account, or changed account data |
| API check succeeds while browser check fails | Frontend, JavaScript, static assets, cookies, or browser interactions |
| Failures start right after a script change | Element selectors, test data, or assertion logic may be broken |
| Failures happen only at a random step | Timeouts, variable load, race conditions, or flaky dependencies |

Verify using these steps:

1. Save details of the failed run, failing step, timestamp, location, and correlation ID.
2. Perform a bounded re-run to rule out transient blips; never retry infinitely.
3. Cross-check against other locations and concurrent real traffic, logs, metrics, or traces.
4. If failures cluster around an account or script, check credentials, fixture data, and check version.
5. If multiple independent signals confirm the failure, treat it as strong evidence of a service incident and trigger the appropriate alert.

Retries must be bounded and spaced with backoff. Continuous retries when a service is overloaded can worsen the outage and turn one incident into multiple alerts. Retain both initial and retry results so on-call knows whether the error self-recovered.

## 7. Turning check results into alert signals

Do not blindly alert on every failed run. Convert check outcomes into meaningful signals:

- **Success ratio:** passing runs over total valid runs within a time window.
- **Transaction latency:** total journey completion duration and per-step duration, tracked via p50, p95, or p99.
- **Failure rate by step:** pinpoints steps that fail repeatedly to expose a specific dependency.
- **Location coverage:** count of passing or failing locations, separating local from widespread issues.
- **Age of latest result:** detects when the check runner stops reporting, an agent crashes, or monitoring data is disrupted.

Alert conditions should combine consecutive failures or windowed failure ratios with journey criticality and the number of confirming independent locations. For example, a single failure from one vantage point might raise a low-severity alert for investigation; consecutive failures across multiple vantage points on the payment journey might warrant a page.

Illustrative logic example:

```text
synthetic_transaction:
  name: checkout_smoke
  environment: production
  interval: 5m
  timeout: 45s
  locations:
    - region-a
    - region-b
  assertions:
    - product_search_returns_expected_item
    - cart_total_matches_test_fixture
    - checkout_reaches_confirmation
  test_data:
    account: synthetic_checkout_account
    order_prefix: SYNTH-
  cleanup: remove_only_run_owned_test_order

alert_condition:
  page_when:
    consecutive_failed_runs >= 2
    AND independent_locations_failed >= 2
    AND journey_criticality == "high"
  notify: checkout_service_on_call
  include:
    - failed_step
    - location
    - run_id
    - correlation_id
    - dashboard
    - runbook
```

This is pseudocode to express intent, not configuration syntax for a specific monitoring product. Thresholds like two failed runs and two locations must be calibrated to run frequency, target detection time, and impact severity. For high-consequence failures, one failure corroborated by an independent signal may suffice to page; for less critical journeys, require stronger evidence.

Every alert should identify itself as a synthetic check, state the journey name, environment, location, failing step, consecutive failure count, response time, and correlation ID. Attach a dashboard showing run history and a runbook explaining how to check the vantage point, test account, fixture data, and related services.

## 8. Keeping synthetic metrics separated and correlatable

Traffic generated by checks must be clearly tagged, such as with an `X-Synthetic: true` header, a dedicated user agent, or equivalent trace attributes. Tagging makes log queries and incident analysis much easier.

When calculating SLIs from real user traffic, explicitly decide how to handle synthetic traffic. Typically, synthetic transactions are tracked as a separate signal and excluded from the real-user SLI denominator so probes do not artificially inflate or deflate figures. If an SLO explicitly includes synthetic checks, keep the methodology consistent and document the calculation. Never silently mix the two traffic types.

Correlate synthetic checks with Real User Monitoring (RUM) and server-side metrics:

- Synthetic passes while RUM fails: the issue may affect only a subset of user devices, browsers, accounts, or network paths.
- Synthetic fails while real traffic looks normal: check the vantage point, credentials, test data, or how representative the test journey is.
- Both synthetic and real traffic degrade together: stronger evidence of a service or shared dependency outage.
- Synthetic produces no fresh results: the monitoring system itself may have stopped; configure a separate alert for agent liveness and collection pipeline health.

## 9. Testing and operating an active check system

A monitoring check is software that must be maintained. Before putting one on a regular schedule, verify:

- [ ] The journey represents a critical user capability and has a clear owner.
- [ ] Every step has explicit success assertions, timeouts, and diagnostic details.
- [ ] Test accounts, secrets, and fixture data follow least privilege and are managed and rotated safely.
- [ ] No unintended real payments, notifications, orders, or mutations occur.
- [ ] Test-generated data is identifiable, free of run-to-run contention, and cleaned up safely.
- [ ] Locations and frequencies fit user access paths, detection goals, and cost.
- [ ] Retry limits, overlap prevention, and alerts for missing agents or results are in place.
- [ ] Results are tagged separately from real traffic and correlatable via logs/traces.
- [ ] Alert conditions have been tested under success, service failure, and check-self-failure scenarios.
- [ ] Alerts route to the right team with dashboards and runbooks sufficient to act.

After deployment, track check success rate, false-positive rate, execution duration, retry count, latest result age, and script maintenance effort. When UI or APIs change, update checks alongside those changes and re-verify assertions. If a check fails frequently due to scripts or test data, fix the root cause instead of increasing retries or muting alerts indefinitely.

Active monitoring is valuable when it proves a critical journey still works and warns early when that journey breaks. A small, stable, safe check suite with clear signals helps operations teams catch issues before users have to report them.
