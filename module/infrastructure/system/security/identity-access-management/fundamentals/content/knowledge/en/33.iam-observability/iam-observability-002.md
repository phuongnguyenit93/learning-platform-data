# Authentication failure rate

## 1. What does authentication failure rate tell us?

**Authentication failure rate** is the proportion of unsuccessful authentications within a clearly defined set of authentication attempts. This metric helps identify issues in the sign-in experience, identity configuration, workload credentials, or the health of the authentication service.

A chart displaying “failure rate = 12%” is not enough to draw conclusions without knowing:

- Is an authentication attempt counted as a password check request, an MFA step, or an entire login transaction?
- Do failures include credential rejections, locked accounts, and system errors, or only certain categories?
- Which attempts make up the denominator?
- What are the measurement window and service scope?
- Is the data duplicated, missing, or delayed?

For example, many users entering wrong passwords can raise the rate while the service is still processing properly. Conversely, an identity provider timeout also prevents users from signing in, but requires a different investigation and response path.

Therefore, authentication failure rate must be accompanied by outcome classification, absolute counts, latency, and telemetry quality. It is an observational signal and does not by itself prove the system is under attack or operating securely.

## 2. Choosing the unit of measurement before computing the rate

In IAM, several activities are easily lumped together as an “authentication attempt”:

| Unit | Example | What to avoid |
|---|---|---|
| Complete login transaction | Start login, check password and MFA, end with a terminal outcome | Mixing internal steps with whole-flow outcomes |
| Credential check | A single verification of a password or certificate | Treating every check as a separate user |
| MFA step | A single verification of a code or additional factor | Counting challenge issuance as a failure |
| Token refresh | Using a refresh token to obtain new credentials | Arbitrarily folding into interactive login rates |
| API request authentication | Validating an access token on a request | Letting high API traffic mask login issues |
| Workload authentication | A workload presenting credentials for access | Combining machines and humans with different behaviors |

In this lesson, the primary illustrative metric uses a **login transaction that has reached a terminal outcome**. Each transaction has one final outcome in the chosen measurement source.

An MFA transaction may have several wrong code entries and ultimately succeed. In the transaction-level metric, this is one successful transaction; the wrong entries can still be measured by an MFA-step-specific metric.

Do not sum password steps, MFA steps, and session issuances into the same denominator and call them the number of user logins.

## 3. Defining outcomes and formulas

Completed transactions can be divided into three groups:

| Outcome | Meaning | Example |
|---|---|---|
| SUCCESS | Met authentication requirements and completed according to the flow contract | Session established successfully |
| REJECTED | System made a meaningful denial decision | Invalid credentials or account not permitted to authenticate |
| ERROR | Did not complete successfully due to a processing or dependency error | Identity source timeout, infrastructure verification failure |

For window W and the same measurement scope:

```text
N = SUCCESS(W) + REJECTED(W) + ERROR(W)

authentication_failure_rate =
    (REJECTED(W) + ERROR(W)) / N

authentication_rejection_rate =
    REJECTED(W) / N

authentication_error_rate =
    ERROR(W) / N
```

In this illustrative definition, failure rate is the ratio of all non-successful terminal outcomes. An organization may use the name “failure” only for REJECTED, provided it publishes the definition and labels dashboards clearly. Do not compare two systems that share the same metric name but use different numerators or denominators.

To present as a percentage, multiply the ratio by 100%.

### Calculation example

In 10 minutes:

```text
SUCCESS  = 990
REJECTED = 8
ERROR    = 2
N        = 1,000

failure rate   = (8 + 2) / 1,000 = 1%
rejection rate = 8 / 1,000       = 0.8%
error rate     = 2 / 1,000       = 0.2%
```

The three numbers have different meanings. Looking only at 1% does not show how much comes from rejected credentials versus how much comes from the system failing to process.

If N equals 0, the ratio is undefined. Dashboards should display “no completed transactions” or “insufficient data”, rather than automatically showing 0% as if there were evidence of healthy authentication.

## 4. Cases that should not be misclassified

### 4.1. Authentication differs from authorization

A request with a valid identity that is denied from reading a document is an authorization decision, not automatically an authentication failure.

Measure separately:

```text
Token validation failed     -> authentication
Valid token, missing perms  -> authorization
```

HTTP response codes can aid classification, but should not be the sole source. The same code may be used by multiple layers for different reasons.

### 4.2. A challenge is not yet a terminal outcome

Requiring MFA or redirecting a user to an SSO source is not an authentication rejection. The transaction is still in progress.

A rejected MFA verification may be terminal or may allow retries depending on the workflow. Instrumentation must rely on actual state, not infer outcomes from a challenge screen having appeared.

### 4.3. Cancellations and timeouts

Users may close the browser, abandon the flow, or not return from the identity provider. There are two common modeling approaches:

- Track them with dedicated terminal states, with clear completion and abandonment formulas.
- Measure completed outcomes at a single point while also tracking transactions that started but have not finished.

If choosing a denominator of completed transactions only, as in this lesson, publish the limitation: the ratio may not reflect users who never reach the completion point.

Do not pair starts by initiation time with completions by completion time in the same window and assume they belong to the same set of transactions. When computing by start cohort, wait for or account for unfinished transactions.

### 4.4. Rate limiting and early-blocked traffic

Requests blocked before entering the authentication flow may not belong to the denominator of admitted login transactions. There should be a separate metric for requests blocked at protection layers.

If the system defines them as terminal outcomes of a login transaction, classify and include them consistently in the formula. Do not change counting rules between versions while comparing ratios as if nothing changed.

## 5. Designing the measurement source and instrumentation

A multi-tier system can log the same failure at the gateway, identity service, SSO connector, and application. Summing all error logs can count a single transaction multiple times.

Designate an **authoritative source for the terminal outcome** of the measurement unit. Other layers provide their own metrics, but must not be summed directly into the total transaction count.

A conceptual flow:

```text
Login transaction with correlation ID
        |
        v
Password / SSO / MFA steps
        |
        v
Authoritative terminal outcome determination
        |
        +--> increment counter by outcome and reason group
        |
        +--> emit event with correlation ID and minimal info
```

Principles to uphold:

- Each logical transaction records a terminal outcome strictly according to the counting contract.
- Transport retries of the same event do not become new authentication transactions.
- Business retries that trigger a new check must be represented accurately for the chosen unit.
- Distinguish transactions that authenticated successfully but failed at another stage of the application.
- Do not log passwords, OTPs, or tokens to identify causes.

In-memory counters and durable audit events have different properties. Do not assume they always match exactly when processes crash or telemetry is lost. Know the limitations and have ways to detect gaps, rather than claiming a counter callback guarantees no drops or duplicates under every failure.

### Pseudocode

```text
onLoginTransactionFinalized(transaction):
    result = classifyTerminalOutcome(transaction)

    recordCompletedCounter(
        flow = "interactive_login",
        methodClass = transaction.methodClass,
        outcome = result.outcome,
        reasonGroup = result.reasonGroup
    )

    recordSanitizedEvent(
        transactionReference = transaction.internalReference,
        outcome = result.outcome,
        reasonGroup = result.reasonGroup,
        producer = trustedProducerIdentity
    )
```

This function only illustrates the recording point. Ensuring the terminal outcome is not invoked repeatedly, is classified accurately, and handles restarts must be designed into the actual workflow.

## 6. Useful reason groupings

A system can use a taxonomy such as:

| Reason group | Illustrative outcome | Investigation direction |
|---|---|---|
| CREDENTIAL_INVALID | REJECTED | Wrong or stale credentials, or credential-guessing traffic |
| ACCOUNT_NOT_ALLOWED | REJECTED | Disabled account, status not eligible |
| MFA_VERIFICATION_REJECTED | REJECTED when terminal | Additional verification step rejected |
| FEDERATION_RESPONSE_INVALID | Depends on cause and contract | Check message, mapping, configuration, and source |
| IDENTITY_PROVIDER_TIMEOUT | ERROR | Latency or outage of dependency source |
| INTERNAL_PROCESSING_ERROR | ERROR | Application, session store, or required service error |
| WORKLOAD_CREDENTIAL_REJECTED | REJECTED in workload flow | Credential, target audience, or workload lifecycle |

Not every invalid federation response has the same root cause. It may stem from misconfiguration, invalid input data, or unacceptable behavior. The taxonomy should reflect actual observability and avoid labeling events as an “attack” without evidence.

Reason group should be a controlled set of values. Do not use full exception messages as labels because they are hard to aggregate and may contain sensitive data.

More detailed information can reside in filtered, access-controlled logs linked via an internal ID. Messages returned to users can be less detailed than internal logs to limit account-state disclosure.

## 7. Metric labels and cardinality

An illustrative counter:

```text
iam_auth_completed_total{
    environment="production",
    flow="interactive_login",
    method_class="password_mfa",
    outcome="rejected",
    reason_group="credential_invalid"
}
```

These metric and label names are defined by this lesson and are not a mandatory schema of any library.

Useful dimensions may include:

- Environment.
- Flow type.
- Authentication method class.
- Identified application or client group.
- Operational region.
- Identity source group.
- Outcome and reason group.

Each label set creates separate time series. Limit the number of values and control their generation sources.

Do not default to using the following as labels:

- Username, email, or subject ID.
- Session ID, transaction ID, or request ID.
- Tokens or per-token fingerprints.
- Per-request IP addresses.
- Full URLs or arbitrary exception messages.
- Tenant ID in a system with a large and rapidly changing number of tenants.

Even a hashed ID can produce a huge number of distinct values; hashing does not solve cardinality.

If per-tenant or per-subject analysis is needed, use access-controlled logs, investigative queries, or an appropriate grouping and bounding strategy. Do not let cardinality avoidance completely blind you to problems in a small but critical group.

## 8. Windowing and proper aggregation

### 8.1. Using occurrences within the same window

A cumulative counter since process startup is not the rate of the last 5 or 10 minutes.

Conceptually:

```text
failed_in_window =
    total REJECTED and ERROR occurrences in W

completed_in_window =
    total occurrences of all terminal outcomes in W

failure_rate = failed_in_window / completed_in_window
```

When using counters, the mechanism for computing occurrences must handle resets, restarts, and instance changes. Typically, increments need to be computed per series appropriately before aggregation; do not take two raw counter totals and assume restarts have no effect.

Numerator and denominator must share the same scope, window, flow type, and missing-data handling.

### 8.2. Do not arbitrarily average ratios

Example:

| Group | Completed transactions | Unsuccessful | Failure rate |
|---|---:|---:|---:|
| Application A | 1,000 | 5 | 0.5% |
| Application B | 10 | 9 | 90% |
| Total | 1,010 | 14 | About 1.39% |

The simple average of 0.5% and 90% is 45.25%, not the overall rate.

The overall rate must sum the numerators and divide by the sum of denominators. However, looking only at 1.39% can hide a severe outage in Application B. Dashboards should show both the overview and key slices.

### 8.3. Data latency and sampling

If logs are used to compute metrics, know whether events are bucketed by occurrence time or ingestion time. Late-arriving events can shift charts or skew alert timing.

If sampling uses different rates by outcome, do not divide observed log counts directly to calculate the overall ratio. Use an appropriate estimation mechanism or a counting source without that bias.

Sampled traces are useful for investigating flows, but are not automatically a representative sample for calculating authentication failure rate.

## 9. Interpreting alongside volume and other signals

A high ratio on a small sample has low stability. Two failures out of three transactions may just be one person mistyping twice; that differs from thousands of failures on a widely used application.

However, small samples do not mean low importance. An emergency admin flow or a critical workload may have few requests but still require dedicated monitoring.

Signals to place side by side:

| Signal | Complementary value |
|---|---|
| Transaction count and occurrence rate | Distinguishes ratio swings from traffic swings |
| Separate SUCCESS, REJECTED, ERROR | Separates denial decisions from technical failures |
| Latency and timeouts | Identifies slow dependencies or processing |
| Started but unfinished transactions | Detects abandonment and blind spots in completion denominator |
| Pre-authentication blocked requests | Understands the impact of anti-abuse layers |
| Method class and identity source | Isolates an affected flow |
| Ingestion latency, dropped events, scrape failures | Evaluates the health of telemetry itself |

A ratio can drop merely because successful traffic grows, even while failure counts still rise. It can also rise because successful traffic drops rather than errors increasing.

A low failure rate does not prove there is no account takeover. Compromised credentials can be used successfully; combine session, behavior, and permission-change signals according to monitoring objectives.

## 10. Designing alerts by objective

At least two objectives should be distinguished:

**Operations.** Detect technical errors preventing users or workloads from completing authentication.

**Security.** Detect rejection patterns or behaviors warranting investigation, even when the technical service responds properly.

An illustrative alert condition might evaluate:

```text
rate exceeds chosen threshold for the flow
AND transaction volume is sufficient for the required confidence
AND condition persists over an appropriate window
```

Conditions for absolute error counts or both short and long windows can be added. Thresholds have no universal value; base them on baselines, criticality, traffic volume, and response capacity.

Do not exclude every low-traffic group merely for failing a generic sample threshold. For critical flows, use event-based alerts or tailored synthetic checks.

### Failure rate and SLOs

If the goal is to measure the reliability of the authentication platform, users entering wrong credentials typically need to be separated from errors the service is responsible for handling.

An SLO must clearly define eligible transactions, good outcomes, and the measurement source. Do not mechanically count all REJECTED as downtime; conversely, do not label every configuration error or timeout as a “user error” to make numbers look better.

Login experience and infrastructure health may require two distinct metrics. Separating them helps identify the right party to act.

### Avoid excessive automated reactions

A rising failure rate should not directly trigger mass account lockouts. A broken SSO source or a new configuration can generate many observationally valid rejections that are not the account owner's behavior.

Response actions must be grounded in policy and appropriate evidence, with blast-radius limits and outcome monitoring.

## 11. Workflow for investigating a rate spike

You can follow this sequence:

1. Verify telemetry is working and the formula was not recently changed.
2. Inspect numerator, denominator, and absolute traffic volume.
3. Separate REJECTED and ERROR.
4. Scope down by flow, method, application, identity source, and region.
5. Correlate timing with deployments, configuration changes, credential rotations, or dependency changes.
6. Open authorized logs and traces to pinpoint the specific cause.
7. Apply a proportionate fix, then re-check both the ratio and counts.

Some examples:

| Observation | Hypothesis to check |
|---|---|
| ERROR rises with timeouts on one SSO source | Dependency or connectivity issue |
| REJECTED rises on a workload after credential change | Credential, audience, or deployment out of sync |
| Rejections rise for certain groups while technical errors are normal | Account, mapping, or policy change |
| Error count rises while overall ratio stays steady | Denominator also grew; inspect absolute counts |
| Dashboard drops to 0 transactions while login traffic still exists | Gap in instrumentation or observability pipeline |
| MFA completions drop without terminal errors rising | Users may be abandoning or flows are stalling before terminal outcome |

These are hypotheses, not automatic conclusions. If abuse is suspected, investigate within the scope of granted data and permissions rather than inferring solely from a ratio.

Do not fix an incident by disabling authentication or granting access to every request. The goal is to restore valid flows while preserving security boundaries.

## 12. Data protection and measurement verification

Authentication telemetry can contain information about accounts, access sources, and protective controls. Restrict dashboards, logs, and data exports on a need-to-know basis.

Do not log passwords, OTPs, recovery codes, access tokens, or cookies. If correlation is needed, use non-credential internal IDs and control query permissions.

Values such as IP or client headers must have a clear source and trust level. A self-reported value should not be presented as a verified source identity. Detailed logs must be data-minimized, retention-limited, and access-controlled according to defined policy.

Verification scenarios should include:

| Scenario | Expected measurement outcome |
|---|---|
| Login completes successfully | One terminal SUCCESS outcome in primary measurement source |
| Credential rejected at terminal outcome | One REJECTED with appropriate reason group |
| Identity source times out | ERROR separated from credential rejection |
| MFA issues challenge | Does not by itself create an authentication failure |
| MFA fails once then login succeeds | Step metrics and whole-transaction metrics preserve distinct meanings |
| User abandons flow | Does not vanish from all observation; has appropriate completion or abandoned/pending signal |
| API denies resource permission | Not automatically counted as authentication failure |
| Event forwarded repeatedly | Not counted as a new transaction outside contract |
| Instance restarts | Window calculation handles counter reset properly |
| No completed transactions | Ratio is undefined, not interpreted as 0% failure |
| A small group has a severe outage | Slices still reveal it despite low overall ratio |
| Telemetry stops ingesting | Data-quality signal fires, not treated as zero errors |

Authentication failure rate is useful when the counting unit, outcomes, window, and scope are all clear. By separating rejections from technical errors and tracking both denominators and observation gaps, the metric helps operators and security teams understand what is actually happening instead of reacting to a contextless percentage.
