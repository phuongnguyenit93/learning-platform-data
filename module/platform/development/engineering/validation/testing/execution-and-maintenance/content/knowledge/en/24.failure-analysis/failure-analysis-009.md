# Distinguishing Temporal Correlation from Causal Evidence

When a test fails, teams often spot multiple nearby events: a service just deployed, database latency spiked, a container restarted, or a worker started retrying. Those events deserve investigation, yet occurring around the same time does not prove one caused the other.

Temporal correlation signals that two events may be related. Causal evidence must establish the mechanism of impact: which component the suspect event affected, along which path, over what time window, and how it produced the observed outcome. Sound root cause analysis combines timelines, correlation-ID logs, traces, system state, competing hypotheses, and controlled checks.

This lesson helps analysts avoid jumping to conclusions from a chart or timestamp, formulate falsifiable hypotheses, and draw conclusions proportional to available evidence. The approach applies across API tests, UI tests, integration tests, asynchronous systems, CI/CD, flaky tests, and defect investigations.

## Learning Outcomes

After completing this lesson, learners can:

- Distinguish correlation, chronological order, and causal relationships.
- Explain why two concurrent events are insufficient to prove causation.
- Build a unified timeline across test runners, applications, containers, and dependencies.
- Identify common causes, confounding factors, reverse causality, and coincidence.
- Use traces, correlation IDs, request IDs, and system state to verify mechanisms of impact.
- Write falsifiable causal hypotheses.
- Choose tests or interventions that differentiate competing hypotheses.
- Use counterfactual reasoning and controlled comparisons without over-interpreting.
- Distinguish direct evidence, indirect evidence, and correlation indicators.
- Record conclusions, confidence levels, and open unknowns in failure analysis reports.

## 1. Temporal Correlation and Causality

Two events can occur together or back-to-back without any causal link. A service deploying at 10:02 and tests starting to fail at 10:03 is a lead worth checking, not proof that the deployment broke the tests.

Multiple explanations could fit:

- The deployment genuinely introduced a faulty change.
- Another configuration change rolled out at the same time.
- The database or network was degrading, impacting both deployment and tests.
- The test suite kicked off right as system load peaked.
- Clocks between the runner and service were skewed.
- The deployment merely coincided with a pre-existing bug.

### 1.1. What Is Correlation?

Correlation describes two variables or events varying together in an observable way. For example, retry count climbs as CPU climbs. That shows the two metrics move together in the data, yet it does not show whether rising CPU causes retries, retries drive up CPU, or a third factor drives both.

Temporal correlation is an even simpler observation: two events sit close together on a timeline. Shorter gaps may raise suspicion, yet proximity alone creates no evidence of mechanism.

### 1.2. What Is Causality?

A factor has a causal relationship with an outcome when changing that factor under suitable conditions changes the likelihood or value of the outcome. In failure analysis, the practical question is: if the suspect event had not happened while other relevant conditions held steady, would the failure still have occurred?

You cannot always observe that counterfactual directly. Instead, combine:

- Ordering evidence: the supposed cause must precede its effect along a plausible mechanism.
- Path evidence: a concrete path connects the event to the affected component.
- State evidence: intermediate components genuinely entered a fault-inducing state.
- Counterfactual or interventional evidence: removing or altering the suspect factor shifts the result as predicted.
- Reasonable elimination of competing hypotheses.

### 1.3. Chronological Order Is Necessary, Not Sufficient

If a test times out at 10:05, a container restart at 10:06 cannot cause a timeout that already completed at 10:05—unless timestamps or event definitions are inaccurate. Conversely, a restart at 10:04 could be causal, yet you must still prove the test depended on that container and lost connectivity during that window.

Distinguish:

- When an event started.
- When an event was detected.
- When a log was written.
- When a log reached the collector.
- When a dashboard rendered it.

These timestamps often differ. A container may crash earlier while an alert fires later; never treat alert time as the moment the process actually died.

## 2. Common Reasoning Fallacies

### 2.1. Post Hoc: Assuming "After" Means "Because Of"

The post hoc fallacy concludes B was caused by A merely because B happened after A.

Example: the team upgrades browser versions, then UI tests fail. The new browser may have shifted behavior, or test data, feature flags, or backend services changed around then. Verify whether the failure relates to the browser update and reproduce by changing only the browser version.

### 2.2. Common Cause

A third factor can drive both events simultaneously. Examples:

- Runner load spikes, slowing tests while overloading co-located dependency containers.
- Heavy traffic raises database latency and increases test timeouts.
- A bad environment config slows deployments and breaks service connectivity for tests.

Looking only at CPU and timeout graphs climbing together risks missing workload or resource limits as the shared root driver.

### 2.3. Reverse Causality

Sometimes what looks like the cause is actually the effect. For instance, retries increase alongside CPU. Retries might be driving CPU up, or high CPU might be slowing the service so clients start retrying. Inspect the sequence of individual attempts and requests rather than comparing per-minute totals.

### 2.4. Confounding Factors

A confounder influences both the suspected cause and the outcome, skewing observed relationships. For example, a heavy CI job can raise runner CPU and lengthen test durations simultaneously. Without controlling for job type or background load, teams may blame an unrelated code edit for timeouts.

### 2.5. Selection Bias After Observing Outcomes

Inspecting logs solely for failed tests may reveal an event appearing before most failures, tempting teams to blame it. Yet that same event might occur across thousands of passing runs. Compare failing runs against passing runs under comparable conditions.

### 2.6. Mistaking Indicators for Mechanisms

High CPU, high memory, growing queue depth, or near-limit connection pools are indicators. They point toward where to look, not why a specific test failed. Demonstrate exactly how that indicator impacted the specific request or test.

## 3. Building a Reliable Timeline

A timeline anchors order and gaps between events. However, it helps only when timestamps and identities are normalized.

### 3.1. Gathering Relevant Data Sources

For a test failure, you may need:

| Source | Events to Capture |
|---|---|
| Test runner | Test start/end, timeouts, assertions, retries, worker ID |
| Application logs | Request receipt, state transitions, exceptions, downstream calls |
| Container runtime | Container start/stop/restart, exit code, OOM, health status |
| Orchestrator | Pod scheduling, readiness/liveness failures, evictions, rollouts |
| Database | Connection failures, deadlocks, slow queries, transaction rollbacks |
| Message broker | Publishes, deliveries, retries, acks, dead-letters |
| CI platform | Job start/end, cancellations, runner allocation, resource limits |
| Deploy/config system | Versions, image digests, config revisions, feature flag updates |

You do not need every source for every failure. Start along the test's execution path and expand as hypotheses demand data.

### 3.2. Normalizing Timestamps

Store timestamps in UTC using a consistent format such as ISO 8601 / RFC 3339. Record timezones/hosts where needed and sync clocks across runners, services, and dependencies using infrastructure time services.

For in-process durations, use a monotonic clock. Wall clocks can jump during NTP adjustments or system changes; monotonic clocks measure elapsed intervals reliably within one machine, though never directly across separate machines.

### 3.3. Accounting for Clock Skew

If runner and service clocks drift, a request can appear logged after its response. Rely on correlation IDs, trace parent-child links, sequence numbers, and single-process logs to establish order. Note estimated clock offsets whenever they impact conclusions.

### 3.4. Example Timeline

Suppose an API test times out:

| UTC Time | Source | Event |
|---|---|---|
| 10:00:00.000 | Test runner | Test starts |
| 10:00:01.120 | Test runner | Sends request `req-42` |
| 10:00:01.135 | API gateway | Receives `req-42` |
| 10:00:01.160 | Orders service | Initiates database call |
| 10:00:03.000 | Database | Connection pool runs out of available slots |
| 10:00:06.120 | Test runner | Client timeout |
| 10:00:06.140 | Orders service | Request ends with downstream error |

The timeline shows the request reached the service before client timeout and stalled at the database. This is stronger evidence than seeing DB latency and test duration rise together, though you must still verify pool exhaustion actually blocked `req-42`.

## 4. Constructing Causal Chains and Impact Mechanisms

A causal hypothesis should spell out a testable chain of steps from input event to observed failure.

Example:

~~~text
Database connection pool is constrained
    -> request cannot acquire a connection
    -> Orders service waits until downstream timeout expires
    -> API response fails to arrive before deadline
    -> test runner marks test as timed out
~~~

Each arrow is a claim requiring evidence. Having only a test timeout log and a metric showing 100% pool utilization does not yet prove this specific request waited on the pool. You need traces or logs showing the request blocked on connection acquisition, or a controlled test showing changing pool capacity alters the outcome.

### 4.1. Defining Start and End Points

Clearly define:

- Suspect event: the change or condition proposed as the cause.
- Intermediate components: affected services, queues, pools, filesystems, browsers, or runners.
- Proximate result: the immediate error observed at intermediate components.
- Final outcome: test failure, timeout, or bad report.

Avoid broad descriptions like "CI is unstable." Replace them with testable statements such as "worker experienced CPU throttling while request X awaited response, pushing completion past the 5-second deadline."

### 4.2. Using Correlation IDs and Traces

Correlation IDs stitch a request across multi-service logs. Distributed traces reveal which span started, ended, errored, or waited longest. Together they examine an individual request path instead of comparing aggregate metrics.

For asynchronous tests, link message IDs, operation IDs, and trace context across producers and consumers. A test may finish after publishing while a consumer is still running; producer logs alone never prove consumer completion.

### 4.3. Verifying Intermediate States

If a hypothesis claims a database restart caused the error, verify:

- Did the database process genuinely restart, or did only a health check fail?
- Did in-flight requests drop connections?
- Did the connection pool evict broken connections and recover?
- Was the test targeting that exact database instance?
- Did the failure occur before or after the restart?

If a hypothesis blames a browser upgrade for UI errors, check actual worker browser version, console errors, network events, DOM snapshots, and test locators. Do not infer browser versions from repo config if runners pull cached or mismatched images.

## 5. Using Causal Diagrams

Causal diagrams articulate hypotheses about drivers and confounders. They do not prove causality themselves; they clarify what must be tested.

### 5.1. Common Cause Example

~~~mermaid
flowchart TD
    L["Background load on runner"] --> C["CPU contention"]
    L --> D["Concurrent job count"]
    C --> T["Increased test duration"]
    D --> R["Load on dependent services"]
    R --> Q["Increased Queue/DB latency"]
    Q --> T
    T --> F["Test timeout"]
~~~

Seeing CPU and timeouts climb together might mislead you into blaming CPU alone. The diagram exposes how background load operates along multiple paths and prompts measuring dependency latency too.

### 5.2. Deployment as a Candidate Cause Example

~~~mermaid
flowchart TD
    V["New version deployed"] --> C["Connection pool config changed"]
    C --> P["Reduced pool capacity"]
    P --> W["Requests wait for connections"]
    W --> T["Slow API response"]
    T --> F["Test timeout"]
    X["Increased test load"] --> W
~~~

This diagram also includes test load as another contributing factor. To confirm deployment as causal, compare pre- and post-deploy config and test whether changing only that version/config toggles the failure.

### 5.3. Confounders, Mediators, and Colliders

In practical terms:

- Confounder: a factor affecting both the suspected cause and the outcome.
- Mediator: an intermediate variable on the causal path from cause to outcome.
- Collider: a variable caused jointly by two independent factors; filtering data on a collider can create spurious correlations between those factors.

You do not need complex diagrams for every bug. Apply these concepts when observational data involves overlapping events or when filtering subsets of passes/failures risks biasing analysis.

## 6. Comparing Failures Against Passing Runs

An event preceding a failure may also precede passing runs. Comparing cases evaluates whether the event actually discriminates failures.

### 6.1. Selecting Comparable Control Runs

Keep key conditions as aligned as possible when comparing:

- Same test case or test group.
- Same application and dependency versions.
- Same runner image/JDK/browser when investigating environment factors.
- Same configuration, feature flags, and test data.
- Equivalent or documented background load.
- Same worker/shard type and parallelism level.

If a passing run used a different runner, version, and load, you cannot attribute outcome differences to a single variable.

### 6.2. Comparison Table

| Condition | Passing Run | Failing Run | Significance to Verify |
|---|---|---|---|
| Application version | 4.8.1 | 4.8.1 | No version difference |
| JDK | 21 | 21 | No JDK difference |
| Runner CPU throttling | Low | High | May contribute to slowdown |
| DB pool wait | 2 ms | 4.8 s | Directly tied to request stall |
| Test duration | 1.2 s | 6.1 s | Observed outcome |

Here, DB pool wait sits closer to the timeout path than CPU throttling. Still verify metrics belong to the exact request/attempt and determine why the pool blocked.

### 6.3. Do Not Compare Averages Alone

Averages mask tail latencies and sparse failures. Inspect distributions, percentiles, outliers, and individual attempts. For rare flaky tests, a single pass does not refute a hypothesis; gather sufficient repetitions under equivalent conditions.

### 6.4. Maintaining Baselines

Keep baselines for test duration, failure rates, resource usage, and dependency latencies. Baselines flag shifts, yet a metric drifting from baseline remains an investigation clue rather than causal proof.

## 7. Writing Testable Causal Hypotheses

A solid hypothesis specifies conditions, mechanism, and observable predictions. It must also be falsifiable.

Template:

~~~text
When [condition/event X] occurs,
[component Y] enters [state Z]
via [mechanism M],
causing [specific test/request] to hit [failure F].
If X is removed or altered while holding other conditions steady,
then [predicted indicator/outcome] will change.
~~~

Example:

~~~text
When tests run with more than 8 workers,
the database connection pool exhausts because workers hold connections longer than expected,
causing order-creation requests to wait over 5 seconds for a connection
and the test to time out.
If worker count is lowered to 4 or pool capacity is raised in a test environment,
request connection wait time must drop.
~~~

This hypothesis is testable via pool metrics, request traces, and single-variable experiments. If pool wait stays flat during failures, the hypothesis weakens or is refuted.

### 7.1. Separating Observations from Interpretations

| Statement | Type |
|---|---|
| Test timed out after 5,000 ms | Observation |
| Database pool wait recorded 4.8 seconds | Observation |
| Pool wait caused the test timeout | Causal hypothesis |
| Reducing workers lowered pool wait under equivalent conditions | Interventional result supporting hypothesis |

Clearly label facts vs. interpretations in reports. Never state a hypothesis as verified fact.

### 7.2. Ranking Competing Hypotheses

Evaluate each hypothesis by:

- Alignment with the timeline.
- Whether mechanism evidence exists.
- Whether logs/traces match the exact request and attempt.
- Whether it explains both passes and failures.
- Whether a competing hypothesis fits better.
- Whether a discriminating test can separate them.

Do not invent arbitrary percentages when data is sparse. A qualitative rating (strong/moderate/weak) with clear reasoning is more honest than fabricated precision.

## 8. Testing Hypotheses via Controlled Interventions

Observation reveals what happened. Intervention tests whether altering one factor shifts outcomes as predicted.

### 8.1. Changing One Variable at a Time

When suspecting worker count exhausts connection pools:

1. Hold code, JDK, browser, test data, and dependency versions constant.
2. Run at current parallelism and record pool wait.
3. Reduce worker count while holding everything else steady.
4. Repeat enough trials to observe failure rate and latency distributions.
5. Restore original worker count to verify the failure returns.

If fewer workers lowers failures and more workers brings them back, the hypothesis gains support. Still check whether changing worker count simultaneously alters service load, scheduling, or shared data contention.

### 8.2. Reproduction and Rollback

For a deployment-caused hypothesis:

- Run the suspect version with identical test data and environment.
- Run the prior version under equivalent conditions.
- Keep all other dependencies/configs constant.
- Compare request traces, error rates, and intermediate states.
- Where safe, toggle between versions to confirm repeatability.

A rollback eliminating the error supports the hypothesis, yet does not prove the deployment alone caused it if rollback also altered config, cache, or data.

### 8.3. Negative Controls

A negative control is a test or indicator that should remain unaffected if your hypothesis is true. For instance, if you suspect a checkout endpoint edit, check an unrelated endpoint sharing no code path. If both fail together, re-evaluate the checkout-specific hypothesis and inspect shared causes like networking or the database.

Pick controls with comparable conditions. An endpoint using completely different dependencies is not always a suitable control.

### 8.4. Never Change Multiple Factors at Once

If you upgrade the JDK, raise timeouts, cut workers, swap database images, and tweak test data together and the bug vanishes, you have no idea which change made the difference. Split changes into isolated trials or design a controlled test matrix.

### 8.5. Intervention Safety

Run interventions in isolated test environments. Never inject load, kill services, or alter production to prove a hypothesis without proper authorization. When direct intervention is impossible, use replays, staging, or appropriate historical data and state inferential limitations clearly.

## 9. Counterfactuals: What If the Cause Had Not Occurred?

A counterfactual asks about the unexecuted alternative: if factor X had not happened, would the test still have failed?

You cannot run the exact same test attempt simultaneously with and without a deployment or restart. Estimate counterfactuals by:

- Rerunning in an equivalent environment without the suspect factor.
- Comparing adjacent attempts under matching conditions.
- Replaying requests or test data in isolation.
- Toggling a feature flag within the exact same build.
- Restoring prior version/config and observing results.

### 9.1. Counterfactuals Are Not Idle Speculation

Do not write "without the deploy the test would definitely pass" merely because failure followed deployment. Ground claims in prior-version runs, rollback trials, or closely matched controls.

### 9.2. Limits of Before/After Comparisons

Before-and-after deployment comparisons can be skewed by traffic, time of day, cache warm-up, test data, runner images, or concurrent edits. Document those differences and avoid claiming stronger causality than the data supports.

## 10. Analyzing Flaky Tests with Causal Thinking

A flaky test passes and fails when code and conditions appear unchanged. That does not mean random failures lack causes; unmeasured or uncontrolled variables are usually shifting.

### 10.1. Common Varying Factors

- Scheduling and parallelism.
- Thread or process race conditions.
- Shared test data.
- Test order and leaked state.
- Timing, fixed sleeps, and eventual consistency.
- Network latency or service dependencies.
- Browser rendering, animations, and font loading.
- Clocks, timezones, locales, and random seeds.
- Incomplete retries or cleanup.

### 10.2. Recording Conditions for Every Attempt

For each attempt, preserve:

- Run ID, test ID, worker ID, and attempt ID.
- Test order and shard.
- Random seed if applicable.
- Worker count and concurrency level.
- JDK, browser, OS, container image.
- Locale, timezone, and clock source.
- Test data namespace.
- Dependency versions and feature flags.
- Logs, traces, and failure timestamps.

Without these records, two runs that look identical on paper may differ significantly in execution environment.

### 10.3. Targeted Repetition

Repeating a test under fixed conditions estimates its failure rate. Varying one suspect parameter—worker count, seed, or test order—probes the mechanism. Never mask failures with automatic retries; preserve every attempt's result.

### 10.4. Do Not Conclude Just Because Retry Passed

If attempt 1 fails and attempt 2 passes, that proves outcome instability across observed runs. It does not identify whether networking, a race condition, or test data caused it. Compare logs and conditions across both attempts.

## 11. Examples of Analyzing Common Scenarios

### 11.1. Test Fails Right After Deployment

**Observation:** after deploying version 4.8.2, checkout tests start timing out.

**Competing hypotheses:**

1. New code slows requests down.
2. Connection pool config changed in the same deploy.
3. Traffic spiked concurrently.
4. Test runner moved to a new image.

**Evidence to gather:** image digest, config revision, request traces, pool wait, runner image, and prior-version test results.

**Experiment:** holding runner and load constant, run the same test against prior and new versions; compare effective config and traces. If the new version raises pool wait under identical conditions, the mechanism is supported.

### 11.2. Test Times Out Alongside a Container Restart

**Observation:** test timed out at 14:02:10; container restart count incremented in the same minute.

**Insufficient to conclude:** per-minute dashboard metrics do not show whether the restart preceded or followed the request.

**Evidence to gather:** container event timestamps, pod/container ID, request correlation ID, test start/end, and service logs.

**Verification:** determine which instance served the request; check whether connection resets or request failures aligned with container termination. If the container restarted after the test timed out, it cannot explain that timeout.

### 11.3. High CPU Alongside Rising Test Duration

**Observation:** runner CPU climbs alongside test duration.

**Hypothesis:** CPU contention slows test execution.

**Evidence:** CPU throttling, run queues, process CPU, GC pauses, worker counts, and step timings.

**Experiment:** run the same suite on a runner with ample resources and the same image while keeping service dependencies constant. If duration drops alongside CPU throttling with everything else unchanged, the hypothesis is supported.

### 11.4. One Test Fails After Another Runs

**Observation:** Test B fails frequently after Test A, yet passes standalone.

**Hypothesis:** Test A leaves behind state or data breaking Test B.

**Evidence:** test order, data namespaces, transaction cleanup, static state, caches, and setup/teardown logs.

**Experiment:** run B after A, B alone, then A with verified cleanup before B. If only A→B fails and proper cleanup eliminates the failure, evidence links A's state to B's failure.

### 11.5. Retry Passes After a Network Error

**Observation:** first attempt hits connection reset; second attempt passes.

**Hypothesis:** transient network error caused the failure.

**Evidence:** request ID, connection events, retry timing, service health, DNS/TLS logs, and network metrics.

**Experiment:** inspect error rates by timestamp and node; replay the same request in isolation or inspect service/network health during the fault window. One passing retry does not prove network was the root cause.

## 12. Distinguishing Strong from Weak Evidence

Not all data carries equal weight. Evidence tied directly to the specific request/test and a clear mechanism is far stronger.

| Evidence | Typical Value | Limitations |
|---|---|---|
| Two metrics rise in the same minute | Correlation signal | Identifies neither specific requests nor directionality |
| Deploy event precedes failure | Chronological order | Concurrent changes may be present |
| Logs sharing correlation ID show dependency rejected request | Stronger direct link | Requires verifying log completeness and source |
| Trace shows downstream span stalled until timeout | Path-of-impact evidence | Sampling or missing spans may obscure details |
| Reproduces only when suspect change is enabled | Supporting interventional evidence | Must control other variables |
| Rollback removes fault and reapplying restores it equivalently | Stronger causal evidence | Still check for bundled simultaneous changes |

### 12.1. Direct Evidence Is Not Infallible

Logs can be wrong, missing, or emitted at layers misrepresenting true events. Traces can be sampled; metrics aggregated; event collectors delayed. Verify sources, completeness, clocks, and instrumentation before trusting them.

### 12.2. Multiple Independent Sources

A hypothesis gains stronger support when independent sources converge on one mechanism: test reports, application traces, container events, and controlled experiments. However, multiple dashboards reading from the same collector or log stream do not count as independent sources just because they appear on separate screens.

## 13. Repeatable Causal Analysis Workflow

A practical workflow:

1. **Describe the failure:** which test, which attempt, what expected vs. actual?
2. **Freeze evidence:** save reports, logs, traces, artifacts, and metadata before cleanup.
3. **Build the timeline:** normalize to UTC, check clock skew, and separate event time from ingest time.
4. **Trace the path:** which requests, services, containers, databases, or messages participated?
5. **List hypotheses:** include common causes, confounders, and reverse causality.
6. **Specify mechanisms:** detail each step from suspect factor to failure.
7. **Find discriminating data:** define what evidence supports or refutes each hypothesis.
8. **Compare controls:** examine passing runs or equivalent environments.
9. **Intervene safely:** vary one factor, replay, or roll back in an appropriate environment.
10. **Evaluate results:** check whether predictions held and explain the failure.
11. **Record confidence:** confirmed, likely, insufficient evidence, or refuted.
12. **Monitor post-fix:** run regressions and track whether failures return under similar conditions.

Diagram:

~~~mermaid
flowchart TD
    A["Test failure recorded"] --> B["Preserve logs, traces, and metadata"]
    B --> C["Build timeline and request path"]
    C --> D["List competing hypotheses"]
    D --> E["Define mechanism and predictions"]
    E --> F["Compare pass/fail and controls"]
    F --> G["Run controlled test or intervention"]
    G --> H{"Does evidence support hypothesis?"}
    H -->|Yes| I["Record cause with confidence level"]
    H -->|No| J["Refute or refine hypothesis"]
    J --> D
    I --> K["Fix, add regression, and monitor"]
~~~

Not every failure demands all steps. Simple deterministic assertion failures often resolve cleanly from the test report and code path. Distributed or rare flaky errors require deeper rigor.

## 14. Recording Conclusions and Confidence Levels

Failure analysis reports must separate facts, hypotheses, tests, and conclusions. Avoid writing "the cause is X" solely from two nearby timestamps.

### 14.1. Report Template

~~~text
Failure:
  Test:
  Run ID / Attempt ID:
  Expected:
  Actual:

Observed facts:
  - ...

Timeline:
  - UTC time / source / event

Hypotheses:
  - H1:
  - H2:

Evidence:
  - Supporting:
  - Contradicting:
  - Missing:

Validation:
  - Controlled change or reproduction:
  - Result:

Conclusion:
  - Confirmed / likely / inconclusive / rejected
  - Causal mechanism:
  - Confidence and limitations:

Follow-up:
  - Fix:
  - Regression coverage:
  - Monitoring:
~~~

### 14.2. Conclusion Confidence Levels

- **Confirmed:** direct evidence of the mechanism backed by matching controlled checks.
- **Likely:** multiple consistent sources and plausible mechanism, though intervention was not possible or minor alternatives remain unexcluded.
- **Insufficient evidence:** correlation only, unclear timeline, or competing hypotheses remain unseparated.
- **Refuted:** predicted outcomes failed to appear, or evidence contradicts the proposed mechanism.

Avoid assigning percentages without an underlying statistical model. Stating clear limitations prevents readers from mistaking partial confidence for absolute certainty.

### 14.3. Recording Contradicting Evidence

Strong reports document data that clashes with the leading hypothesis. For example, if a deployment is suspected yet the exact version passes on an equivalent runner, note that explicitly and investigate other variables. Logging only supporting evidence invites confirmation bias.

## 15. Common Mistakes

- **Concluding causality from nearby events:** temporal correlation is only an initial lead.
- **Ignoring true ordering:** event time, log write time, and ingest time can differ.
- **Treating multi-host timestamps as a single absolute clock:** clock skew warps timelines.
- **Inspecting only aggregate metrics:** obscures which specific request/test was hit.
- **Overlooking common causes:** background load can drive both metrics and failures.
- **Confusing effect with cause:** retries may react to latency rather than cause latency.
- **Reading only failure logs:** hides whether the same event happens during passes.
- **Writing unfalsifiable hypotheses:** without predictions, nothing can be tested.
- **Changing multiple variables at once:** hides which edit altered results.
- **Treating a passing retry as causal proof:** proves only cross-attempt instability.
- **Relying on a single rollback as final proof:** rollbacks often bundle multiple changes.
- **Ignoring trace sampling and log drops:** missing data does not prove an event never occurred.
- **Omitting contradicting evidence:** breeds confirmation bias.
- **Overstating certainty:** reports hide limits and confidence levels.
- **Failing to monitor after fixes:** leaves unclear whether the cause was fixed or temporarily masked.

## Checklist for Distinguishing Correlation from Causality

- [ ] Failure is identified by run, test, worker, and attempt.
- [ ] Logs, reports, and traces preserved prior to cleanup.
- [ ] UTC timestamps, event time, and ingest time distinguished.
- [ ] Clock skew between runners and services accounted for.
- [ ] Timeline cites sources and correlation IDs for key events.
- [ ] Request path or async flow mapped end to end.
- [ ] Hypotheses articulate mechanisms from event to failure.
- [ ] Common causes, confounders, and reverse causality considered.
- [ ] Compared against passing runs or equivalent controls.
- [ ] Testable, falsifiable predictions defined.
- [ ] Interventions varied only the target variable in a suitable environment.
- [ ] Experimental trials repeated sufficiently to assess stability.
- [ ] Both supporting and contradicting evidence recorded.
- [ ] Conclusion states explicit confidence level and limitations.
- [ ] Regression tests and post-fix monitoring defined.

## Conclusion

Events coinciding with a test failure indicate only where to start looking. Proving causation requires building a trustworthy timeline, linking events via request/test identities, specifying an impact mechanism, and testing competing hypotheses. Comparing against passes, using controls, and running controlled interventions clarify what genuinely shifts outcomes. When evidence falls short, state "insufficient evidence" rather than elevating correlation into causation. Doing so keeps failure analysis reports verifiable, repeatable, and effective for fixing faults and preventing recurrence.
