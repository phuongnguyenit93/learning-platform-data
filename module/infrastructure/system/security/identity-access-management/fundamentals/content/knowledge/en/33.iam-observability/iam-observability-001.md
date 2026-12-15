# Authentication rate: observing authentication traffic and outcomes

## 1. What does authentication rate measure?

In IAM system observability, **authentication rate** usually refers to the rate at which authentication attempts are processed over a period of time, such as the number of attempts per second or per minute.

This name is easily confused with **authentication success rate**, which is the proportion of successful authentications. The two metrics answer different questions:

- Authentication rate: how many authentication attempts is the system receiving or completing over time?
- Authentication success rate: out of a defined set of attempts, what percentage succeeded?

A dashboard that only displays “Authentication rate = 95%” without stating the denominator is difficult to use. Readers do not know whether it represents the login success ratio, the MFA pass rate, or another metric.

Running example: An Binh's contract management application uses SSO and MFA for human users, alongside automated workloads requesting credentials. The operations team needs to know which traffic is increasing, which group is encountering errors, and whether a change affects valid sign-in capability.

The goal of this lesson is to build meaningful measurements before configuring alerts.

## 2. Choosing the unit of measurement: request, attempt, or authentication flow

A single login flow can consist of multiple requests:

```text
Open login flow
    -> redirect to identity provider
    -> verify first factor
    -> require MFA
    -> receive MFA result
    -> finalize application session
```

If every request is counted as one authentication attempt, a user going through MFA may generate more attempts than a user who does not need MFA. If network retries are also counted as independent attempts, observed traffic may rise even when the number of people actually signing in has not changed.

The unit must be chosen and explicitly documented:

| Unit | Appropriate question | Limitation |
| --- | --- | --- |
| HTTP request | How much load is the endpoint or gateway handling? | One authentication flow involves multiple requests |
| Single-factor check | How are the password, MFA, or authentication key components performing? | Does not represent the outcome of the entire flow |
| Authentication attempt | What outcome did an authentication attempt have according to the application's definition? | Requires a clear identifier and termination rules |
| Completed login flow | Which sign-in milestone did the user reach? | Must distinguish success at the IdP from an application session being ready |
| Unique principal | How many distinct users or workloads appeared? | A different metric from attempt count and has separate privacy requirements |

No single unit can replace every need. Multiple layers can be collected, but they must be named so that they are not summed or compared as the same quantity.

In the An Binh example, request rate at the gateway, MFA verification attempts, and completed application logins can be tracked separately.

## 3. Distinguishing input, in-flight processing, and outcomes

The authentication rate at one observation point does not necessarily equal the rate at another point.

```text
Traffic arriving at gateway
    -> rate-limited or blocked requests
    -> attempts admitted into authentication flow
    -> in-flight attempts
    -> attempts completed with an outcome
```

Metrics may include:

- **Incoming request rate**: requests arriving at the entry point.
- **Attempt start rate**: authentication attempts started according to the definition.
- **Attempt completion rate**: authentication attempts that have terminated.
- **In-flight attempts**: number of attempts currently being processed.
- **Blocked request rate**: requests blocked before or during a defined step.

If the gateway blocks many requests before they reach the application, application counters cannot show the full traffic arriving at the gateway.

If the start rate increases while the completion rate is low and in-flight attempts rise, there may be latency or a bottleneck. You should not conclude that logins dropped based solely on a completion counter.

Attempts started near the end of a window may finish in the next window. Therefore, a ratio of “successes in this minute divided by starts in this minute” can be misleading when completion duration fluctuates.

## 4. Formula for authentication rate over time

Suppose the chosen unit is a completed authentication attempt at the identity service:

```text
Authentication completion rate
    = number of completed attempts in the window
      / window length
```

If there are 600 completed attempts in 60 seconds:

```text
600 / 60 = 10 attempts/second
```

This is the average rate over that window; it does not mean every second received exactly 10 attempts.

It can be broken down by outcome:

```text
Successful authentication rate
    = number of successful attempts / time

Credential rejection rate
    = number of credential-rejected attempts / time

Authentication dependency error rate
    = number of dependency-error attempts / time
```

In this context, the word “rate” in each line still denotes a speed over time. If you want to express a percentage, explicitly call it a ratio over a specific set of attempts.

For cumulative counters, use the delta within the window while handling process restarts and counter resets. Do not take the total since startup and divide by a recent window.

## 5. Defining terminal outcomes before calculating success ratios

An attempt can terminate in several ways. An illustrative classification:

| Outcome | Meaning |
| --- | --- |
| `success` | Completed the defined authentication milestone |
| `credential_rejected` | Authentication evidence was checked and not accepted |
| `policy_denied` | A policy prevented the flow from completing |
| `dependency_error` | Did not complete due to a dependency or infrastructure error |
| `expired` | Flow expired according to defined rules |
| `cancelled` | System has evidence that the user or caller cancelled |

This is a classification model, not a mandatory schema.

Each attempt must be recorded with only one terminal outcome at the measurement point. Intermediate events such as a valid password or an MFA challenge sent are not success outcomes for the entire flow.

A browser closing a tab may not send a cancellation notice. Do not immediately record `cancelled` just because the next request has not arrived. It may be necessary to wait for expiration and classify under a different rule with a clear meaning.

A connection error to an identity source is not evidence that the user entered a wrong password. Merging these two situations makes it difficult for a dashboard to distinguish a service outage from normal failed login behavior.

## 6. Success ratios require a consistent denominator

If the denominator is all attempts that terminated within the window at the same measurement point:

```text
Authentication success ratio
    = number of attempts ending in success
      / total number of eligible terminated attempts
```

Example in a 60-second window:

| Outcome | Attempts |
| --- | ---: |
| Success | 490 |
| Credential rejected | 60 |
| Policy denied | 20 |
| Dependency error | 30 |
| Total terminated attempts | 600 |

Then:

```text
Completion rate = 600 / 60 = 10 attempts/second

Success rate = 490 / 60 ≈ 8.17 attempts/second

Success ratio = 490 / 600 ≈ 81.67%

Dependency error ratio = 30 / 600 = 5%
```

It should be stated explicitly that the example window contains only the four outcome groups above. If there are expired, cancelled, or other outcomes, they must be accounted for according to the metric contract.

A system may define an additional ratio excluding certain groups for a different purpose. In that case, rename it or state the exclusion criteria clearly; do not present two ratios with different denominators under the same label.

If there are no terminated attempts, the ratio has insufficient data to compute and should not automatically display as 100% success. Similarly, missing telemetry collection does not mean there were 0 authentication attempts.

## 7. Completion-window ratio vs. start-cohort ratio

Two perspectives often need to be distinguished.

### 7.1. Completion window

Count attempts that reached a terminal outcome within the window, and compute the ratio over those attempts.

This approach is useful for near-real-time operational monitoring. However, some of the attempts may have started before the window.

### 7.2. Start-time cohort

Take all attempts started during a time interval, then track how they terminate.

This approach is useful for analyzing the conversion of a login flow, but requires a waiting period for still-open attempts to finish or expire.

For example, to evaluate the impact of a new MFA UI, you may need to track the cohort of attempts started after release, not just outcomes completing immediately during the release minute.

Do not take a numerator based on completion time and a denominator based on start time and call it an accurate ratio of the same set of attempts.

## 8. Separating flow types and authentication sources

### 8.1. Human users and workloads

An automated job may request tokens far more frequently than a human user signs in. If both are combined, workload traffic can mask difficulties experienced by human users.

It should be possible to separate:

```text
flow = interactive
flow = workload
flow = refresh
flow = step_up
```

Group names depend on the design. Whether token refresh or step-up authentication counts as a separate type of authentication attempt must be explicitly defined.

Do not treat every API request presenting the same access token as a new user login. Validating an access token at a resource server is a different observation point, even though it also involves identity verification.

### 8.2. Identity providers and methods

If An Binh uses SSO while another tenant uses a different method, an outage at one source may be hidden in the platform-wide total.

Useful dimensions can include flow type, configured provider, authentication method, environment, and deployment region.

Do not turn an arbitrary issuer or method name sent by the client into a metric label. Map it to a controlled catalog, with an `unknown` bucket or invalid-input handling by design.

### 8.3. Success at the IdP vs. at the application

A successful authentication at the identity provider does not guarantee that the application created a session.

Errors in callback handling, identity mapping, tenant checks, or session storage can occur after the IdP finishes authenticating. Tracking milestones separately helps avoid a situation where the IdP dashboard looks healthy while users cannot get into the application.

## 9. Designing metrics without creating excessive time series

An illustrative set of names:

```text
iam_auth_attempts_started_total
iam_auth_attempts_completed_total
iam_auth_attempts_inflight
iam_auth_attempt_duration_seconds
iam_auth_dependency_failures_total
```

These names are illustrative only and do not claim adherence to a specific naming standard or tool.

Example labels with bounded cardinality:

```text
flow = interactive
outcome = dependency_error
provider = corporate_sso
environment = production
region = region_a
```

Labels such as user ID, email, token, request ID, or full URL typically cause the number of value combinations to explode. They also create privacy or secret-exposure risks.

Reconciliation details can be placed in access-controlled logs or traces, using appropriate references from observability tools when needed. Do not turn metrics into a store for every detail of each login.

Tenant ID can also generate many time series. If per-tenant analysis is required, evaluate scale, viewing permissions, and storage model; do not default to making every tenant an unbounded global label.

## 10. Aggregating properly across instances

When there are multiple instances, compute over the attempt counts from the same window and the same definition.

Example:

| Instance | Successes | Total terminated | Ratio |
| --- | ---: | ---: | ---: |
| A | 90 | 100 | 90% |
| B | 1 | 10 | 10% |

System-wide ratio:

```text
(90 + 1) / (100 + 10) = 91 / 110 ≈ 82.73%
```

Do not take a simple average:

```text
(90% + 10%) / 2 = 50%
```

The two instances have different attempt volumes and therefore do not carry equal weight.

Similarly, counter resets must be handled per series before aggregating deltas or rates in a manner appropriate for the metrics system. Improper summation can hide the fact that an instance recently restarted.

Also avoid double-counting a single attempt at the gateway, identity service, and application and summing them as the system-wide total attempts. Those are three different observation points of the same flow or of different units.

## 11. Linking metrics with logs and traces

Metrics show the magnitude and scope of a change; logs or traces help locate a specific execution path.

An illustrative event:

```json
{
  "eventType": "AUTHENTICATION_ATTEMPT_COMPLETED",
  "attemptReference": "auth-attempt-251",
  "flow": "interactive",
  "provider": "corporate_sso",
  "outcome": "dependency_error",
  "reasonCode": "SESSION_STORE_UNAVAILABLE",
  "durationMs": 840,
  "service": "identity-service",
  "environment": "production",
  "correlationId": "corr-92"
}
```

The attempt reference must not be a token, session cookie, or code that could be used to hijack the login flow.

Do not log passwords, MFA codes, access tokens, refresh tokens, or full callbacks in diagnostic data. Authentication errors often make operators want more detail; expand only the necessary fields instead of logging raw requests.

If metrics are built from events, consider duplicate events, dropped events, late arrivals, and schema changes. Do not assume event data automatically produces an exact counter.

If metrics are incremented at the source while logs are sampled, the number of logs may be lower than the metric count. This is a design difference to be aware of, not necessarily a bug.

## 12. Reading common change patterns

| Observation | Possibilities to cross-check |
| --- | --- |
| Start traffic rises, success ratio is stable | Peak hours, usage campaign, or workload schedule change |
| Traffic rises, credential rejections rise | Users having difficulty, misconfigured client, or login-probing activity |
| Dependency errors rise on one provider | Identity source, network, or integration issue |
| IdP succeeds but application session completion drops | Callback, identity mapping, tenant, or session store may be failing |
| High start rate, low completion rate, rising in-flight | Slow flow, hung dependency, or incomplete processing |
| Application rate drops while gateway blocks rise | Traffic is being blocked before the application measurement point |
| Unusually high success ratio | Could be an improvement, denominator shift, or bypassed control |
| Metrics stop appearing | Could be a collection failure; do not assume no one is signing in |

A high failure ratio does not by itself prove an attack. A high success ratio also does not prove the system is safe: unauthorized actors may be using valid stolen credentials, or a control may have been disabled.

Cross-check against deployment changes, policies, providers, traffic sources, and other security signals.

## 13. Alerts need context and next actions

A useful alert should clearly state:

- The metric, definition, and measurement window.
- Scope of flow, provider, environment, or region.
- Magnitude of change compared to a defined baseline or target.
- Minimum volume needed for a meaningful conclusion.
- Where to inspect detailed evidence.
- Responsible team and first verification step.

No single authentication rate threshold fits every product. Peak hours, job schedules, user scale, and change calendars must be considered.

A short window detects incidents quickly but is prone to noise. A long window is more stable but can mask brief error bursts. Multiple windows can be used depending on the goal, with clear contracts so on-call responders understand why an alert fired.

When attempt counts are very small, a few errors can cause the ratio to drop sharply. Combine volume and ratio; do not evaluate a percentage in isolation from its denominator.

Automated responses must also be scoped: do not lock out users en masse simply because dependency errors rose, and do not disable MFA to make the success ratio look better.

## 14. Authentication rate is not the entire authentication SLO

To evaluate service reliability, choose a metric that reflects the ability to complete valid requests under defined conditions.

The success ratio of all login attempts can be affected by wrong passwords, invalid requests, bots, or user cancellations. Therefore, it is not by itself the availability rate of the IAM infrastructure.

Additional measurements may be needed:

- System error ratio over the set of eligible requests.
- Processing latency of controlled milestones.
- Completion rate of a managed synthetic check flow.
- Dependency health and session-creation latency.
- Propagation delay of related security changes.

A synthetic check flow can detect that a specific login path is broken, but does not prove every provider, tenant, or method is working. Synthetic test accounts also require least privilege and proper credential management.

Distinguish server processing latency from the time a user spends waiting and entering MFA. Both are useful, but human interaction time should not be treated as backend service latency.

## 15. Verifying measurement correctness

| Test scenario | Expected result |
| --- | --- |
| One successful login with multiple requests | Attempt counter does not increment for every intermediate request |
| Correct password but MFA fails | Not recorded as overall flow success |
| IdP succeeds but application session creation fails | Difference between the two milestones is visible |
| Client retries due to lost response | Counting behavior matches attempt definition and is reconcilable |
| An instance restarts | No negative values or fake rate spikes from counter reset |
| Events arrive late or are duplicated | Aggregation reflects the defined rules |
| No attempts in the window | Does not automatically turn into 100% success |
| Collector loses connectivity | Shows missing data instead of 0 traffic |
| One provider fails while another remains healthy | Affected scope is visible |
| Heavy surge in workload traffic | Does not obscure human user login flows |
| Arbitrary client-supplied label values | Does not create unbounded metric series |
| Inspect metrics, logs, and traces | No passwords, tokens, or MFA codes appear |

Beyond testing counter values, compare against known sample flows and actual observation points. A chart that looks plausible can still be wrong if measurement starts or ends at a different milestone than its displayed name implies.

## 16. Applying to An Binh

The operations team separates interactive login, refresh, and workload traffic. For interactive logins, they clearly define an attempt and treat success as when the application completes the chosen session milestone.

When the success ratio drops, the team checks attempt volume, outcome categories, and providers. If `dependency_error` increases while credential rejections remain stable, they prioritize checking dependencies instead of forcing all users to change passwords.

If metrics at the identity service drop while gateway blocks increase, they do not conclude the system has no load. If the IdP remains healthy but application sessions are not created, they trace the flow from callback to session store.

Authentication rate becomes useful when readers know which unit is counted, at which point, over which window, and with which denominator. From that foundation, the metric can support both IAM operations and security behavior analysis.
