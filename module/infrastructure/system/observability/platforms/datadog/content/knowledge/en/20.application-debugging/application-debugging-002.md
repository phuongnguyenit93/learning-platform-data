# Tracking New Issues, Regressions, and Affected Versions

An error needs to be handled differently depending on whether it just appeared in observational data, is continuing in an older version, or has returned after being marked resolved. Without version data or an understanding of how errors are grouped into issues, operations teams may miss regressions, open duplicate work for the same bug, or wrongly blame a newly deployed release.

This lesson shows how to use Datadog Error Tracking alongside APM, logs, and deployment context to recognize those situations. Examples use the backend service `orders-api`; Browser, Mobile, and Logs sources have their own ingestion, grouping, and impact measurement details that must be verified per product.

## 1. Distinguishing an Error Occurrence From an Issue

| Concept | How to Understand It |
| --- | --- |
| Error occurrence | A single error event captured by a data source and processed by Error Tracking |
| Issue | A group of errors considered by the grouping mechanism to relate to the same problem |
| First seen | When the issue/error was first observed within the feature's data scope |
| Last seen | The most recent observation present in the data |
| Affected version | A version with evidence of the error occurring within the investigated scope |
| Regression | An error from a `RESOLVED` issue that returns and satisfies regression detection logic |

Ten thousand occurrences do not necessarily mean ten thousand failed requests. One request can generate multiple logs or error spans; one error can be logged at multiple layers. Conversely, sampling or missing telemetry can make observed counts smaller than actual error counts.

An issue consolidates investigative work, but is not itself a confirmed root cause. Two occurrences in the same issue still require checking samples, stacks, and context to verify whether the grouping makes business sense.

## 2. Three Categories to Track Separately

| Category | Signals to Inspect | Analytical Action |
| --- | --- | --- |
| Newly observed | New issue or first appearance in the target environment/version | Verify grouping, impact, and relation to changes |
| Ongoing | Known issue still producing occurrences | Measure current impact and remaining scope running the buggy version |
| Reappearing after handling | Previously `RESOLVED` issue receiving matching new data | Check for regression, prior fix, and current release |

"New in Datadog" does not necessarily mean a bug was just introduced in code. Other reasons include enabling instrumentation, adding a new log source, changing a service name, changing grouping, or encountering a rare input for the first time.

"New in production" also differs from "new across the issue's entire history." An error seen in staging last week might affect production for the first time today. This is why you must record the environment and timestamp rather than looking only at global issue age.

## 3. Preparing Trustworthy Service, Env, and Version Tags

Datadog uses the three tags `service`, `env`, and `version` to tie telemetry to application identity and deployments. `version` should identify the running code/artifact, not a pod name or JVM startup timestamp. [Unified Service Tagging Documentation](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Example configuration for an instrumented Java process:

```text
DD_SERVICE=orders-api
DD_ENV=prod
DD_VERSION=2.7.1
```

You can use a release number or commit/build identifier following a convention traceable back to the artifact. Ensure two different code builds never declare the same static version value like `latest`.

Verify `version` in actual telemetry data:

- Do error spans or log samples carry the exact version of the process that emitted them?
- Are old and new instances distinguished during a rolling deployment?
- Do logs and traces share the same `service`/`env`/`version` identity by design?
- Is a legacy configuration source overriding the new value?

Do not retroactively tag historical data or data from old instances with a new version just to make rollout charts look cleaner. If some events lack `version`, keep an "unknown" bucket in your analysis and document the gap.

## 4. Understand Grouping Before Declaring a New Bug

Backend Error Tracking groups errors using attributes such as service, error type, message, and stack. It also supports custom fingerprints depending on source configuration. Changing the attributes used for grouping can cause the same problem to appear differently in the issue list. [Error Grouping Documentation](https://docs.datadoghq.com/tracing/error_tracking/error_grouping/).

When many new issues appear after a release, check:

| Possible Change | Question |
| --- | --- |
| Service name changed | Was the same error routed to a new service? |
| Meaningful location/frame refactored | Does the current stack still represent the same error path? |
| Exception wrapping changed | Did error type/message/stack change unintentionally? |
| Logging or SDK changed | Are error fields collected differently? |
| Custom fingerprint changed | Did the grouping policy create a new group or over-merge? |

Do not assume every message change guarantees a new issue, because grouping may normalize variable parts. Inspect samples and current behavior rather than guessing from display strings.

If using `error.fingerprint` for backend errors, choose a stable semantic identifier for the error group. Putting request ID, timestamp, or application version into the fingerprint can split the same problem into multiple issues and obscure history. Conversely, one shared value for all errors merges unrelated problems.

## 5. States Are Part of the Triage Workflow

Status labels in the Error Tracking UI carry operational meaning:

| State | Primary Meaning |
| --- | --- |
| `FOR REVIEW` | New or regressed issue needing review |
| `REVIEWED` | Triaged, with work remaining based on priority |
| `RESOLVED` | Considered resolved as a management state |
| `IGNORED` | Decided that no further action is needed in the current context |
| `EXCLUDED` | Stops tracking new occurrences of the error group per feature exclusion capability |

States may be updated manually or via automated rules/integrations. Check the Activity Timeline to see when and how a state changed. [Issue States in Error Tracking Documentation](https://docs.datadoghq.com/error_tracking/issue_states/).

A state does not substitute for proof that a fix is running in production. A merged PR, closed ticket, or temporary absence of errors can affect workflow state; you still must verify deployment, traffic, and the fixed failure case.

Do not use `IGNORED` or `EXCLUDED` just to shorten the New list before making an engineering decision on the error. Specifically, exclusion changes what data continues to be tracked, so document the reason and review criteria in your team's process.

## 6. Regressions Must Be Read Alongside Resolved History and Version

Datadog defines a regression as occurring when a `RESOLVED` issue sees the error return in a new version per detection logic, or sees a new occurrence when version data is absent. The issue is moved back to `FOR REVIEW` and labeled Regression. When versions are present, the logic considers versions already known to have the error rather than blindly treating any post-resolution occurrence as a regression. [Regression Detection Documentation](https://docs.datadoghq.com/error_tracking/regression_detection/).

This leads to distinct cases that need separation:

| Situation | Interpretation to Check |
| --- | --- |
| Known buggy old version still has serving instances | May be an ongoing error in the old build, not necessarily a new bug in the just-rolled-out build |
| New version after resolution shows similar error | Regression candidate to inspect |
| Missing version, new occurrence after resolution | May be flagged as a regression, but hard to pinpoint the affected artifact |
| Grouping change created a different issue | May be the same cause under a new group; compare samples |
| Fix never deployed even though issue was resolved | Workflow state moved ahead of system state |

Do not infer release ordering solely by string-comparing version values. Commit hashes or build names must be mapped back to the team's deployment history.

When a regression occurs, keep links to the prior fix, old error samples, and reproduction conditions. The goal is to understand why the earlier mitigation is no longer sufficient: code reverted, unhandled branch, new data, or changed dependency.

## 7. Triage a New Issue Using Samples and Impact

When opening an issue, record at minimum:

```text
Issue ID/link
Service and env
Error type, message, and meaningful stack
First seen / last seen
Occurrences in the selected window
Versions observed with errors
Related endpoint or job
Owner and priority
```

Read several samples instead of only the aggregated message. Check where the error originates, whether they share a cause, and whether the final request failed or recovered.

A dependency timeout on the first attempt can create an error span while a retry succeeds and the HTTP request returns success. It is still worth investigating if it spikes, yet its impact differs from every request failing.

Use APM traces, correlated logs, and runtime/dependency signals to connect occurrences to call paths. Do not treat the top framework stack line as the root cause if the underlying error lies in the cause chain or a dependency.

## 8. Identifying All Affected Versions

First-seen version and last-seen version are two observational markers, not necessarily the complete list of buggy versions. Inspect the occurrence distribution or samples by version within the appropriate window and data source.

Example investigation table:

| Version | Error Evidence | Still Serving Traffic? | Notes |
| --- | --- | --- | --- |
| 2.6.2 | Occurrences before fix | No longer in current rollout scope | Issue history |
| 2.7.0 | No errors observed in test cases and selected window | Yes | Candidate fixed build; still note observation limits |
| 2.7.1 | New occurrences present | Yes | Version to check for regression |
| Unknown | Samples missing version | Inconclusive | Metadata gap to address |

"Not observed" must never be written as "impossible." Rare errors or a seldom-used feature flag might simply not have triggered yet.

With rolling, canary, or blue/green deployments, multiple versions can serve simultaneously. Tie occurrences to the instance/artifact at the time of emission, not only to whatever version is marked active at the end of the day.

## 9. Compare Error Rates Rather Than Absolute Error Counts

A version receiving more traffic naturally generates more absolute errors. Compare using compatible request/error metrics, and do not equate an issue's occurrence count with failed-request count unless both units are proven equivalent.

Example request metrics in the same window:

| Version | Requests | Failed Requests | Error Rate |
| --- | ---: | ---: | ---: |
| Stable build | 90,000 | 1,800 | 2% |
| Canary build | 10,000 | 400 | 4% |

The canary has fewer failed requests in absolute numbers, yet double the rate. This table alone does not prove the canary has a new bug: verify whether endpoint mix, user cohort, data, region, and dependencies are comparable.

Then use Error Tracking to break down which issues appear in each version and pull samples for investigation. The two sources serve different roles:

```text
Metrics with proper denominators → measure impact by version
Issues and occurrences           → identify error shape and trace evidence
```

A client-side error or multiple error logs do not always equate to HTTP 5xx; choose a failure definition aligned with user goals.

## 10. Using Deployment Tracking to Check Correlations

Datadog Deployment Tracking lets you compare versions via request/error graphs, error comparison, and endpoint comparison. Detected error differences are based on observed data; a rare error may appear to have vanished simply because it has not been seen yet in the compared version. [Deployment Tracking Documentation](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Workflow:

1. Select the issue's `service` and `env`.
2. Choose the suspect version and a reasonable baseline version.
3. Identify when the version began receiving traffic.
4. Inspect changes in error rate, endpoints, and issues/error types.
5. Open corresponding traces/samples to inspect the error path.
6. Correlate with rollouts, feature flags, config, and dependency changes.

"Errors increased after deploy" is a temporal correlation. Confirming code caused the error requires additional evidence such as a reproduction case, stack/code diff, differences across comparable cohorts, or controlled rollback results.

If both old and new versions fail together after a downstream change, the caller's current version is where the impact is recorded, not necessarily where the root cause originated.

## 11. Tracking Regressions on a Verifiable Timeline

Illustrative example:

```text
Day 1:
  Issue E-42 occurs on 2.6.2
  Team confirms input condition causing the error

Day 2:
  Fix deployed on 2.7.0
  Reproduction passes, representative traffic observed
  Issue resolved with deployment evidence

Day 4:
  2.7.1 begins rollout
  Occurrences matching E-42 appear on 2.7.1
  Inspect Activity Timeline and Regression label
```

Questions to follow up with:

| Question | Required Evidence |
| --- | --- |
| Is it truly the same bug? | Fingerprint/grouping plus old and new samples |
| Was the prior fix included in the new artifact? | Commit/build/release mapping |
| Did reproduction conditions change? | Safe classified input data, features/config |
| Is only the new version affected? | Traffic and occurrences by version |
| Is the older buggy build still running? | Rollout/instance inventory at occurrence timestamp |
| Why was the resolved state set? | Activity Timeline and linked workflow |

If new samples show a different cause merged by a custom fingerprint, adjust classification via the grouping process rather than rushing to call everything the same regression.

## 12. Alerting on New Issues and Regressions

Error Tracking provides monitors for New Issue and High Impact. New Issue relies on issues in the `For Review` state meeting criteria; regressions returning to this state should fall within monitoring scope. High Impact tracks issues whose impact exceeds chosen conditions. [Error Tracking Monitor Documentation](https://docs.datadoghq.com/monitors/types/error_tracking/).

Illustrative query structure for a backend New Issue monitor:

```text
error-tracking("service:orders-api env:prod")
  .source("backend")
  .new()
  .rollup("count")
  .by("issue.id")
  .last("15m") > 5
```

This is an illustrative query showing scope and issue grouping, not a default threshold or production-ready setting for every system. In practice, use the supported UI/API to confirm the query, window, source, and threshold. `count` here must be understood according to the monitor's occurrence metric, not automatically as affected users.

Specify who the alert serves and include actionable context: issue, `service`/`env`, versions with evidence, impact level, links to traces/logs, and owner. Do not embed payloads or personal data in notifications just to identify one error case.

New Issue monitors also have their own lifecycle rules, including when an issue was created/regressed relative to the monitor. Do not pick an arbitrary historical issue to conclude a new monitor should alert retroactively; test with scenarios matching the feature's documentation.

## 13. Avoid Missing Issues Due to Issue Age Filters or Incomplete Triage

A filter like "issues new in the last few hours" can miss a bug affecting production for the first time that was already seen long ago in staging. Global issue age does not replace environment state and scope.

Datadog notes that New Issue monitors do not rely on issue age by default specifically to avoid such gaps. Issues left in `For Review` can also generate repeated alerts as conditions fluctuate if not properly triaged. [Error Tracking Monitors Guide](https://docs.datadoghq.com/tracing/error_tracking/monitors/).

To reduce noise:

- Triage issues with clear owners and decisions rather than just muting notifications.
- Choose windows and thresholds suited to traffic volume and urgency.
- Separate first-signal alerts from high-impact alerts when needs differ.
- Check `env`/`service` scoping so staging does not mask or pollute production.
- Keep tracking paths for rare but severe errors instead of blindly raising all thresholds.

Do not require multiple occurrences for every error type if a single occurrence can represent a severe outage in a critical flow. Criteria should come from business impact and real data.

## 14. Resolve Based on Deployment State and Evidence

A team's resolution criteria might include:

| Condition | Evidence |
| --- | --- |
| Cause or fix scope known | Linked investigation and change |
| Artifact containing fix deployed | Release/version and rollout |
| Reproduction case tested | Result on the previously failing path |
| Necessary traffic has flowed through | Requests/business flows in observation window |
| No unexpected residual impact | Metrics and samples by version |
| Remaining limitations documented | Rare errors, batch jobs, or cohorts not yet receiving traffic |

If a fix is merged but not yet deployed, mark it `Reviewed`/in progress per workflow rather than treating it as proof the system no longer fails.

If the error only occurs in an end-of-day batch, one quiet hour midday is not enough to verify the fix. If older versions remain live, decide how resolution and ongoing alerts should be managed during the rollout.

Status automation helps triage, but does not replace verification. When a state changes unexpectedly, inspect the history instead of repeatedly flipping the status without finding what triggered the change.

## 15. Choosing an Action When a Version Is Suspected

| Investigation Finding | Action to Consider per Deployment Workflow |
| --- | --- |
| Canary has new bug, significant impact, comparable baseline | Halt expansion, evaluate rollback or controlled fix |
| Error persists in old version | Complete rollout of verified build or remediate remaining instances |
| Both versions fail due to downstream | Focus on the dependency and mitigate at the caller if needed |
| New issue caused by grouping/metadata change | Fix data quality and keep investigation links; do not treat as a business fix |
| Confirmed regression | Reopen work, link prior fix, and add missing verification case |
| Insufficient traffic/data | Keep conclusion undetermined and continue targeted observation |

Rolling back code does not always revert changed schemas, configs, or feature state. Specific actions must fit the type of change; issue/version data is an input to the decision, not an automatic rollback button.

When users are impacted, mitigation may be needed before completing root cause analysis. Record mitigation separately from confirming the issue is permanently fixed.

## 16. What Should a Triage and Tracking Record Contain?

An example template for an existing work-tracking tool:

```yaml
issue_reference: E-42
scope:
  service: orders-api
  env: prod
classification: regression-candidate
observed_versions:
  - 2.7.1
unknown_version_samples: present
impact_evidence:
  request_metrics: link-to-approved-view
  issue_samples: link-to-issue
history:
  previously_resolved_version: 2.7.0
  prior_fix: link-to-change
next_check:
  hypothesis: verify-previous-fix-and-input-branch
  owner: owning-team
```

This is an illustrative note template, not a Datadog API schema or required configuration file. Replace links/names with actual values in your team's system.

Record at three levels:

- Observed: which versions had occurrences over what timeframe.
- Hypothesis: which release or condition might explain it.
- Confirmed: which reproduction case, code, or data proved the cause.

Preserve unknowns such as samples missing `version` or low coverage. A report that clearly states its limits is better than an "affected versions" list that looks complete only because unidentified records were dropped.

## 17. Common Premature Conclusions

| Premature Conclusion | What to Re-Check |
| --- | --- |
| New issue means the bug was just written | Instrumentation, grouping, and observation scope |
| First-seen version definitely introduced the bug | It is an observation marker; check code/deploy history |
| Last-seen version is the only affected version | Inspect the full distribution/samples across the window |
| Resolved means the fix is serving production | Deployment and verification test cases |
| Errors after resolved are always a new-build regression | Known versions, old instances, and state history |
| Fewer occurrences means a better version | Traffic, denominators, and collection methods |
| No more errors seen means no more errors exist | Rare paths, sampling, missing version, or telemetry gaps |
| One failed request equals one occurrence | Multiple logs/spans or sampling may exist |
| All errors with the same message share one cause | Stack, type, service, and context |
| Adding version to fingerprint helps track releases | It can fragment one bug's history across many issues |
| Small issue age is the only way to alert on new prod errors | The issue may already have been seen in another environment |
| Muting/excluding an issue means it is fixed | It alters tracking workflow, not application behavior |

## 18. Hands-On Exercise

Use a test environment with clear `service`/`version` tagging and properly configured Error Tracking. Generate errors using synthetic data and controlled test cases.

Steps:

1. Prepare two versions with traceable artifacts and tags.
2. Trigger an error with a stable sample/stack, verifying the issue and first/last seen.
3. Record impact using an appropriate request metrics source alongside observed occurrences.
4. Deploy a fix, run the reproduction case, and document evidence before resolving.
5. Reintroduce the error in a new version following a test-environment regression scenario.
6. Check the state, Activity Timeline, version, and grouping of the new occurrence.
7. Trigger an error on an older still-running build to distinguish it from a new-build regression.
8. Design a new/regression error monitor and an impact monitor with clear scope, thresholds, and owners.
9. Simulate a sample missing `version` and document the limitation in your conclusion.
10. Write a report distinguishing newly observed errors, ongoing errors, and confirmed regressions.

The exercise succeeds when you can answer which issue needs handling, which versions have evidence of impact, in what scope the error is new, why it counts as a regression, and what data supports the next deployment decision.