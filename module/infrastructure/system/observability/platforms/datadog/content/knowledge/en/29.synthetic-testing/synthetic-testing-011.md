# Distinguishing application bugs, test environment errors, and flaky tests

Synthetic Monitoring detects when behavior fails expectations, yet a red result alone does not tell you which component to fix. The browser might have failed to launch, requests might have been blocked before reaching the API, or the app returned right data while assertions targeted the wrong element.

Triage must follow the chain of evidence from a specific run down to the relevant systems. Doing so routes failures to the right owner, preserves real incident signals, and avoids masking problems with retries or inflated timeouts.

This lesson uses a lab report-viewing flow as an example: a test user logs in, picks a sample report, opens the preview, and receives a ready state. All names, data, and scenarios in the example are hypothetical for learning how to investigate.

## 1. Identify what is being violated

Before saying "the app is broken" or "the test is broken," write the expectation as one verifiable statement:

> A valid lab account, from the designated network, can open the sample report preview and see data matching the current working session.

This expectation covers identity, access path, and outcome. If the test skips any of those conditions, pass/fail comparisons may no longer carry the same meaning.

Investigation conclusions can be split into three questions:

```text
Observation: Which condition did the test fail, and in which run?
Cause:       Which component or configuration does the evidence point to?
Impact:      Does it violate the user need the test represents?
```

For example, a corporate proxy blocks a public app: if the goal is employee experience through that proxy, it is a real service-delivery issue. If the worker accidentally uses a different proxy from the target path, that is a faulty execution condition. Never classify solely by whether the failing component lives in the app's source code.

### Separate cause from intermittency

| Description | Practical meaning |
|---|---|
| App/service error | The target flow fails its contract due to functional components or dependencies |
| Test environment error | The runner or test conditions prevent the measurement from running as designed |
| Test definition error | Target, selector, expected data, or test steps disagree with the contract |
| Flaky test results | Runs assumed equivalent show both passes and failures; cause still needs identification |

Intermittency can occur in all three initial groups. An app race condition, a worker occasionally running out of memory, and a fixture contended across runs can all appear as fail-then-pass.

Therefore, "retry passed" is an observation about what happened, not enough to conclude false positive. Only label flakiness as the root cause once you have evidence in the test mechanism or test conditions themselves.

### Allow an undetermined conclusion

Record confidence level alongside findings: confirmed, directional evidence, or insufficient data. A strong assessment states why it is credible and what evidence is still missing.

Example: "Failures cluster on one runner, accompanied by browser crashes at the same time and no corresponding API requests seen. Prioritize investigating that runner; do not yet conclude users outside that network are affected." That is a conclusion colleagues can verify and act upon.

## 2. Build a failure profile before editing configurations

Pick one result ID as the starting point. Record timestamp with timezone, test version, application release if known, location, browser/device, run type, account/fixture, and whether it was an initial attempt or retry. Never use test name alone as the evidence identifier, because the recording may have been edited after that run.

For browser tests, Datadog exposes failed steps, screenshots if saved, errors, resources, and linked traces when integrated. Compare against a passing run under equivalent conditions to locate the first divergence. [Browser test results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/).

A compact profile can record:

```text
Test and result ID:
Test version / app release:
Start, end time / timezone:
Location / browser / device / run type:
Account and fixture for this attempt:
First failing step / expected / actual:
Related request or state:
Passing run used for comparison:
Current hypothesis and confidence:
Additional evidence needed:
Owner for next step:
```

This template is an operational note, not a Datadog API schema. Store only redacted values. Screenshots, responses, or HAR files can contain app data even when passwords come from protected variables. [Synthetic Monitoring data security](https://docs.datadoghq.com/data_security/synthetics/).

### Prioritize evidence from the failed run

Re-running immediately can help after saving evidence, yet a new pass does not explain the older failed run. Accounts, caches, server instances, or report states may have changed between attempts.

Before re-recording, save links to the recording/version and expected state. Afterward, change only one factor with rationale. Fixing a locator, raising timeout, and resetting data all at once turns things green without showing which change fixed the root cause.

### Automated summaries are investigation hints

Datadog may provide AI failure summaries suggesting real bugs vs test config errors. Documentation requires treating these as starting points and verifying against run data; never treat an automated classification as proven root cause. [AI failure summaries](https://docs.datadoghq.com/synthetics/browser_tests/test_results/#ai-failure-summaries).

## 3. Read failures along the execution journey

```mermaid
flowchart LR
    A[Scheduled and launched] --> B[Resolve and connect to target]
    B --> C[TLS, auth, HTTP]
    C --> D[UI render and interaction]
    D --> E[Business outcome]
    E --> F[Assertion and result reporting]
```

Find the earliest stage showing anomalous facts. The final step reporting failure may simply be where symptoms surfaced. For instance, the preview API failed first, yet the test stopped only when the assertion did not see `ready`.

| Execution stage | Data to inspect | Common false inference |
|---|---|---|
| Schedule/launch | Fresh results, worker health, browser launch, queue | No run means the target returned an error |
| Resolve/connect | Hostname, resolved destination if shown, DNS/TCP, proxy | Opens on laptop so runner must open it too |
| TLS/auth/HTTP | Certificate, identity, status, response, error layer | One status code always maps to one fault domain |
| UI | Current URL/page, DOM, layout, loading, related resources | Missing element always means stale locator |
| Business | Report ID, status, content, attempt correlation | Clickable button means report is ready |
| Evaluation | Expected/actual, mandatory vs optional assertions | Green monitor means no attempt ever failed |

Separate the worker–Datadog flow from the test–application flow. An error fetching configs from Datadog differs from the reporting API returning 403; read the host and context of error messages first.

If data is missing because artifacts were disabled or steps never executed, note that boundary explicitly. Not seeing a request in one result screen does not prove the request never occurred across the system.

## 4. When evidence points toward the app or service

Strong indicators are that the request/state in the failed run itself violated the contract, related component telemetry explains what happened, and the cause is not simply the test sending bad input.

Hypothetical example:

```text
Preview request sends the lab account's exact report ID.
API receives the request and errors while reading that report's data.
Corresponding trace shows an error span on the query dependency.
UI receives no preview and the ready-state assertion fails.
```

This chain connects input, processing, and observed outcome. You still need scope checks to see whether it affects one fixture, one release, or many users, yet you have grounds to hand investigation to the service team rather than editing selectors.

### Connect Synthetic results with APM, logs, and metrics

APM integration requires instrumented endpoints and compatible distributed tracing. When a run links to a trace, use that request to locate slow/errored spans, then compare logs and service/dependency metrics in the same timeframe. [Synthetic APM](https://docs.datadoghq.com/synthetics/platform/apm/).

For browser tests, verify required URLs are allowed to receive APM integration headers in Synthetic Settings. Missing trace links can come from integration config, propagation, or instrumentation gaps; never use a missing link as proof the backend never received the request. [Browser APM integration settings](https://docs.datadoghq.com/synthetics/platform/settings/#apm-integration-for-browser-tests).

When inspecting logs, prefer request correlation over merely grabbing an error near the timestamp. Many unrelated errors can occur in the same minute; clock skew or timezone mismatches also make time-based matching unreliable.

Metrics clarify scope and trends: did a new release raise error rates, did a dependency saturate, or does one host group diverge from the rest? A coinciding spike is a clue to verify, not causation by itself.

### Network or edge errors can still be real incidents

An expired public certificate blocking users from connecting is a service-delivery issue even if application code did not change. Conversely, a private runner proxy injecting the wrong CA can be a measurement-environment error.

Similarly, an API gateway returning 502 must be tied to the specific gateway/upstream. Status 5xx alone cannot pinpoint which line of code errored; response headers, gateway logs, and trace/request evidence locate it.

### RUM scope complements Synthetic

If RUM shows errors or failed journeys on the same release/route, that is evidence of real user impact within collected data. If RUM shows no errors, check traffic volume, sampling, and which user cohort Synthetic represents.

A Synthetic account with special permissions or data may hit errors before typical users. Conversely, a fixed browser configuration may miss bugs occurring only on other devices. Use both perspectives to widen insight rather than dismissing one side just because the other is green.

## 5. When execution conditions distort the measurement

This group includes runners, browser runtimes, DNS/routing/proxies, trust stores, system clocks, and test preconditions that drifted from design. Pinpoint which exact condition broke instead of slapping on a generic "environment issue" label.

### Read pre-HTTP error layers

| Error type | Distinction to make |
|---|---|
| `DNS` | Wrong URL, wrong runner resolver, or broken service record? |
| `CONNREFUSED` | Port/listener missing or test pointing at wrong target? |
| `SSL` | Invalid service certificate or runner missing needed trust chain? |
| `TIMEOUT` | Waiting on DNS/connect/response or assertion evaluation limit? |
| `INCORRECT_ASSERTION` | Response broke contract or expected value is stale? |

Error codes represent observed failures; consult official descriptions and request data before concluding the fault domain. [API testing error reference](https://docs.datadoghq.com/synthetics/api_tests/errors/).

API timings break down into phases such as DNS, connect, TLS, first byte, and download. Slow DNS must not be reported as app processing time; omitted fields do not automatically equal 0. [API timing interpretation](https://docs.datadoghq.com/synthetics/guide/api_test_timing_variations/).

### Inspect from where the test executes

A target opening on a laptop does not prove a managed location or private container shares the same network path. Check hostname, DNS, NAT/routing, and proxies of the exact runtime under investigation.

Private locations have separate configs for Datadog proxies vs test-request proxies. API test DNS and browser DNS also have distinct configuration paths to separate. Inspect the exact failing piece rather than changing every proxy/DNS setting by trial and error. [Private location configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/).

For instance, errors fetching jobs from Datadog happen before any request hits the app. If worker logs report expired/invalid signatures, one possibility to verify is host clock synchronization per troubleshooting docs. [Private location troubleshooting](https://docs.datadoghq.com/synthetics/troubleshooting/).

Never solve TLS failures by broadly disabling certificate validation. First identify whether the certificate issue is at the target or in the proxy/worker–Datadog path, then fix the chain/trust per measurement goals. If internal CAs are needed, use platform-supported settings. [Private location root certificates](https://docs.datadoghq.com/synthetics/platform/private_locations/#root-certificates).

### Inspect resources and job pickup delays

A private worker process may still exist while nearly out of capacity. Monitor worker health, slots, queued tests, and polling lag alongside host/container CPU, memory, restarts/OOMs. [Private location monitoring](https://docs.datadoghq.com/synthetics/platform/private_locations/monitoring/).

Metrics like `synthetics.pl.worker.remaining_slots` and `synthetics.pl.time_to_poll` separate scheduling wait from request runtime. [Private location metrics](https://docs.datadoghq.com/synthetics/platform/metrics/#private-locations).

If multiple unrelated targets fail to launch browsers on one worker while other venues execute normally, prioritize runtime/capacity hypotheses. Browser crashes or memory pressure are key evidence to examine, yet you must still confirm the cause before resizing resources or claiming app performance dropped.

### Accounts and fixtures also have lifecycles

Lab accounts can expire, lose permissions, or lock out; sample data can be swept by cleanup. Verify initial run preconditions rather than assuming they never change.

An auth failure caused by an invalid test account belongs to test-condition management. Yet if the account remains valid while a new release mishandles permissions, that can be an app bug. Compare identity, expected rights, and auth logs; never treat every 401 as merely needing a password reset.

## 6. When the test itself lacks stability

Common design causes include non-unique locators, waiting on the wrong state, shared data, time/locale-sensitive expected values, or tests relying on a session pre-existing during recording.

### Locators must target the exact business object

Datadog uses multiple reference points to locate elements; custom CSS/XPath can be configured when needed. After UI changes, inspect the selected element and outcome assertions before re-recording everything. [Browser element locators](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#locate-an-element).

Suppose the lab app provides a preview region:

```html
<section data-testid="report-preview"
         data-report-id="LAB-DAILY"
         data-state="ready">
  <h2>Daily lab report</h2>
  <button data-testid="download-preview">Download preview</button>
</section>
```

This is an illustrative contract defined by the lab app; Datadog does not auto-add these attributes. A well-scoped locator can be:

```css
[data-testid="report-preview"][data-report-id="LAB-DAILY"]
```

Avoid picking the first "Download" button if the page lists multiple reports. Positional selectors like `nth-child(3)` or build-generated classes can still match after changes while pointing to the wrong item. Report ID/state assertions are needed to catch wrong selections.

### Wait for meaningful states

A preview shell appearing does not mean data is ready. Suitable conditions include right report ID, state transitioning to `ready`, and target content regions populated. Never put long fixed waits on every step instead of understanding what the app is waiting on.

If reports occasionally take long because the backend is genuinely slow, raising timeouts merely shifts when the test reports failure. Check performance requirements and resource/trace evidence before treating longer waits as a fix.

### Isolate state across runs

Two locations sharing an account can overwrite report filters or delete each other's fixtures. Retries can also start after a prior attempt created side effects without displaying results.

Test data design needs:

- Properly scoped accounts/rights managed via protected variables.
- Per-run identifiable data when needed, or stable read-only fixtures.
- Cleanup targeting only the run's resources without breaking other runs.
- Handling for leftover data when flows abort before teardown.
- Expected values matching the test run's locale/timezone and timestamp.

For login, record all steps or configure auth per contract. The recorder can reuse personal browser login state; use an isolated recording session appropriately so you do not accidentally omit login steps scheduled workers must run. [Authentication in browser tests](https://docs.datadoghq.com/synthetics/browser_tests/app-that-requires-login/).

A test using dynamic data may need dynamic expected values, yet never loosen assertions to accept any result. The contract must still distinguish the right report, right state, and right user context.

## 7. Run controlled comparisons to isolate what differs

A useful comparison holds key factors equal and varies one factor deliberately. Never put a desktop run from a managed region next to a manual mobile run inside a private network and blame the entire difference on an application release.

| Hold steady | Vary one factor | Helps test hypothesis |
|---|---|---|
| Test version, data, browser/device | Location | Network path or per-venue context |
| Test, location, account | Browser/device | Layout or runtime compatibility |
| Release and matrix | Dedicated vs shared fixture | Cross-run data collisions |
| Contract and data | Narrowed, properly scoped locator | Whether test picked the wrong object |
| Target and journey | Known-healthy worker in same context | Suspected runner capacity/runtime |

Every change must remain explainable. Switching to the origin's direct URL when a test measures a CDN is not merely "running from elsewhere"—it changes the measured path and requires documenting a separate contract.

When comparing screenshots in Datadog, the comparison tool expects matching attributes such as version, start URL, device, browser, and run type. When no matching pair exists, use available evidence and state differences clearly instead of assuming all passing runs are equal controls. [Compare browser screenshots](https://docs.datadoghq.com/synthetics/browser_tests/test_results/#compare-screenshots).

### Use retries to observe, not to decide for you

Final retry results play a role in overall test monitor evaluation. Therefore, when investigating stability, examine the full attempt chain rather than only the passing final outcome. [Synthetic retries and monitor status](https://docs.datadoghq.com/synthetics/guide/synthetic-test-retries-monitor-status/).

Hypothetical data across 100 cycles in the same scope:

```text
12 cycles had an initial attempt failure.
Among those 12 cycles, retries yielded 10 final passing outcomes.
2 cycles ended with a final failure.
```

Two distinct metrics can be reported:

```text
Rate of cycles with initial failure = 12 / 100 = 12%
Rate of cycles with final failure   =  2 / 100 =  2%
```

Never call the 10 recovered cycles "10 false positives" without investigating. They may reflect brief network glitches, fixture timing, caches, or app race conditions. Also never swap the denominator to total attempts and still call it the cycle failure rate.

If the 12 failures cluster on one account, one browser, or one worker, that is a pattern to inspect. If the sample is too small or mixes multiple test versions, note limits before claiming the test is stable.

## 8. Illustrative profiles and how to conclude

The scenarios below use hypothetical data. They illustrate going from evidence to assessment, not live results from a Datadog account.

### Profile A: preview unready due to service

The run reports the `ready` assertion failing. The matching resource sent the exact report ID yet returned 503. The trace with matching request ID shows a data-read span timing out; errors appear across two locations and began with the new app release.

Sound conclusion: the preview flow is violating its contract; prioritize investigating the service/dependency and bounding release impact. That the assertion failed in the UI does not make this a selector bug. After fixing the app, re-verify the same contract and check other scopes.

### Profile B: browser fails to launch on private worker

Multiple tests targeting unrelated apps fail before navigation. They share one private worker that is restarting; the host/container shows OOMs at the same time. Another worker in an equivalent context still runs its baseline cleanly.

Sound conclusion: worker execution conditions are unmet; fix runtime resources and capacity. No valid app measurement occurred in runs that never launched, so they cannot declare the app healthy or broken.

### Profile C: locator clicks a different report's button

The API returns the right list and the page shows both `LAB-DAILY` and `LAB-MONTHLY`. The locator clicked the first download button instead of the target item's button. The post-click request fetched the monthly report; the assertion expecting the daily report failed.

Conclusion: interaction definition violated the contract. Narrow the locator by report identity and preserve the outcome assertion. Weakening the assertion to accept either report destroys the ability to catch misclicks.

### Profile D: retry passes yet app has intermittent bug

The contract states `ready` means the file is downloadable. In the failed run, UI showed `ready`, the user clicked download, yet the API returned 404; correlated logs show the file appeared slightly later. The retry passed because the file then existed.

Conclusion: evidence points to a race or sync lag in the app or dependency. Adding a wait after `ready` may reduce test failures without fixing the `ready` promise made to users. Fix the app contract/behavior and re-verify.

### Profile E: lab account lost permissions

Only the flow using the lab reporting account returned 401. Auth logs note that account expired per policy; another authorized account passes the same contract. No relevant changes occurred in app releases.

Conclusion: test identity management needs fixing with a credential lifecycle owner. Evidence applies only to the tested account; do not infer all service auth failures are harmless.

### Profile F: one location fails DNS, another passes

No resolver logs or resolved-target evidence exist yet; a laptop opens the page but uses a VPN. Private tests pass while managed tests report DNS errors.

Conclusion: insufficient evidence to call the test flaky or the app down. Identify hostname/record, resolver, and path per venue, then align with the target user cohort. Keep a public DNS incident hypothesis alive while evidence fits it.

## 9. Choose fixes while preserving the measurement

| Identified cause | Appropriate fix | Evidence after change |
|---|---|---|
| App regression | Fix/roll back per service workflow | Old contract passes again; request/trace errors clear |
| Wrong worker or network context | Fix runtime, capacity, DNS/proxy/trust per design | Worker healthy and baseline runs along exact path |
| Invalid identity/fixture | Restore test preconditions and lifecycle management | Tests start from right data/account without collisions |
| Wrong selector/assertion | Fix target or expected value per confirmed contract | Right states pass; wrong states still fail |
| Intermittent app bug | Investigate race/timeout/dependency conditions | Verify under previously failing conditions, not one green retry |
| Unknown | Preserve evidence, assign owner, run next small test | Narrow hypotheses with fresh facts |

### Temporary measures must be documented as temporary

If a noisy test requires temporarily adjusting paging or execution, record owner, review deadline, lost coverage, and compensating signals. Fewer notifications are not proof the root cause disappeared.

Never turn temporary workarounds into fake fixes:

- Raising retries until brief errors vanish without inspecting initial attempts.
- Raising timeouts indefinitely while real latency breaks user needs.
- Marking critical auth or business assertions optional.
- Stripping certificate checks or widening allowlists to avoid understanding network paths.
- Letting assertions accept any response or any report.

Valid recording maintenance still preserves business intent. If the contract truly changed, save the rationale and link the change; never use the label "test maintenance" to wave past an unverified regression.

### Criteria for closing an investigation

A single passing run is narrow evidence. Closing criteria should match the cause: exact test version, previously failing conditions, adequate sample/scope, healthy runners, and assertions still catching wrong outcomes in the lab.

Do not declare a fixed run count as absolute proof for every bug. For rare intermittency, observe across meaningful conditions and timeframes while stating remaining limits.

## 10. Practice triaging evidence in a lab environment

Use your organization's sample app with synthetic report data, or walk through the illustrative profiles above to practice reading evidence. Never touch production or create real customer data.

### Step 1: Establish an explainable baseline

Specify report ID, account, access path, preview-opening steps, and success assertions. Start with one location/browser/device combination and record test/app versions.

Save a passing run with needed screenshots/resources/states. Baseline evidence must show the exact report opened, not merely the word `ready` anywhere on the page.

### Step 2: Verify a test definition error

On an isolated lab test, change one expected value to an intentionally wrong value. Run and record expected/actual, proving the app still returned contract-compliant data while assertions diverged from contract. Restore the expected value afterward.

This test verifies assertion-mismatch detection; it does not simulate all app error types. Never leave wrong expected values in active monitoring after the lab.

### Step 3: Read application-failure evidence

If the lab provides an isolated fault mode for the preview API, follow lab procedures to return an error response or invalid state. Capture corresponding resources/traces and explain why the failure belongs to the measured service.

If safe pre-built fault simulation is unavailable, use Profile A or D as hypothetical data and explicitly note it as scenario analysis. Never claim verification on live systems.

### Step 4: Inspect the runner without generating abnormal load

Check private location health, polling, slots, and runtime if present. Compare against a known-healthy baseline in the same window. Never induce OOMs or stop shared runners just to manufacture examples.

If real failures occur, separate schedule-pickup wait, browser launch, and request-to-target phases. Note where data is missing and which additional evidence is needed.

### Step 5: Run one small controlled comparison

Pick one hypothesis and change only one matching factor: a narrowed locator, a dedicated fixture, or a location with known context. Re-compare under the same contract and record the new test version.

Explain why the change supports or refutes the hypothesis. If multiple differences remain simultaneously, keep confidence lower rather than forcing a conclusion.

### Step 6: Hand over and restore state

Restore lab expected values, data, and policies after testing. Write findings in observable terms:

```text
Investigated failure:
Violated contract:
Evidence tied to run/request:
Fault domain and confidence level:
Reproducibility and trigger conditions:
Ruled-out hypotheses and open unknowns:
Changes applied / owner:
Re-verification results:
Remaining coverage gaps or limits:
Next actions and review date:
```

This practice succeeds when learners can explain a failure via a chain of evidence, separate intermittency from root cause, and apply fixes at the right layer. Synthetic Monitoring then serves as a trustworthy signal alongside metrics, logs, traces, and RUM—instead of a test suite merely re-run until green.
