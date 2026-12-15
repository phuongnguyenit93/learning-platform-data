# Federation error rate

## 1. What does the federation error rate measure?

**Identity federation** enables one system to rely on authentication results provided by another identity system. In a federated login flow, the application does not merely receive an external response: it must verify the issuer, integrity, intended audience, validity period, and binding to the active login transaction before establishing a local session.

**Federation error rate** is the proportion of identity federation transactions encountering a defined error group within a specified scope and time window. This metric helps identify issues such as trust misconfiguration, code-exchange failures, mismatched certificates or signing keys, assertion/token validation errors, network disruptions, and session-completion failures at the application.

Common terms:

| Term | Role in the flow |
| --- | --- |
| Identity Provider, IdP | System providing authentication services and issuing identity assertions |
| Relying Party, RP | Application relying on identity results, commonly used in OpenID Connect |
| Service Provider, SP | Application consuming assertions from an IdP, commonly used in SAML |
| Identity broker | Intermediary connecting multiple IdPs with applications; may play different roles on each side |
| Trust configuration | Configuration specifying trusted parties, keys/certificates, issuer, audience, and related constraints |

For example, an employee logs into an internal portal through the corporate IdP using OpenID Connect. The user completes MFA at the IdP, yet the application still fails to create a login session due to a wrong audience setting. This is a federation-flow error occurring after authentication at the IdP; one cannot blame MFA or passwords as the cause.

Conversely, a user completing federated login successfully but lacking permission to approve invoices is an authorization issue. Combining both into one ratio makes it hard for operations to tell whether to check trust, login sessions, or permission policies.

## 2. Defining transaction boundaries

### 2.1. Measuring from the identity-consumer perspective

In this lesson, a federation transaction begins when the RP/SP accepts a federated login request and creates server-side correlation context. The transaction succeeds when the RP/SP accepts the identity result and completes local session establishment per the chosen flow.

```text
RP/SP creates login transaction
  → redirects user to IdP
  → user interacts and authenticates at IdP
  → RP/SP receives federation response
  → exchanges code if flow requires, verifies identity result
  → establishes local session
```

This is an illustrative observability contract; not every product places boundaries identically. Some systems measure only up to assertion/token verification, tracking session creation as a separate metric. When implementing, document start and end points clearly; do not directly compare ratios with differing boundaries.

`OAuth 2.0` by itself is an authorization mechanism, not an identity login protocol. For OpenID Connect logins, observe the proper OIDC flow and validate the ID token per the application contract. Do not treat receiving an arbitrary access token as proof that a federated login transaction completed.

### 2.2. Distinguishing transactions from requests and internal attempts

A single transaction can involve multiple HTTP requests: redirects, callbacks, token endpoint calls, metadata fetches, or key retrieval. Therefore, failed request count is not failed federation transaction count.

For instance, the first token endpoint call times out, a safe library-managed retry succeeds, and the transaction ultimately succeeds. At the transaction level, the outcome is one `success`; at the dependency level, there was still one timeout call. Maintain both views so dependency instability is not hidden without turning internal timeouts into extra failed transactions.

Do not assume every operation can be retried. Authorization codes typically have single-use constraints; after a timeout, the caller may not know whether the IdP already processed the request. Retry strategies must follow the protocol, library, and provider contract. Telemetry should reflect actual outcomes rather than resending callbacks or codes to probe.

If a user initiates a new login transaction, that is a separate transaction. To know how many users eventually sign in across multiple attempts, build a separate journey metric with appropriate correlation and data-protection rules.

## 3. Defining formulas with mutually exclusive outcomes

A number has no meaning without defining what counts as an “error.” In this lesson, each transaction has exactly one terminal outcome:

| `result` | Meaning | Included in federation error numerator? |
| --- | --- | --- |
| `success` | Identity result accepted and local session completed | No |
| `technical_error` | Did not complete due to processing, config, dependency, or protocol error | Yes |
| `validation_rejected` | Response failed trust, integrity, or correlation checks | Yes, though must be viewable separately |
| `provider_denied` | RP/SP received and accepted a valid denial response per flow, e.g., failing IdP access conditions | No |
| `user_cancelled` | Valid signal indicating the user cancelled or declined interaction | No |
| `expired` | Transaction expired without resolving into any group above | Excluded from primary formula; tracked separately |

These are system observation groups, not a mandatory error-name list of any protocol. Establish clear, stable mapping rules from library/protocol outcomes into each group. If an IdP provides insufficient signal to distinguish user cancellation from policy denial, do not guess: record the group supported by evidence and keep a general reason.

In time window `W`, let:

```text
S = count of success
E = count of technical_error
R = count of validation_rejected
D = count of provider_denied
C = count of user_cancelled

T = S + E + R + D + C

federation_error_rate = (E + R) / T
federation_error_percent = 100 × (E + R) / T
```

`T` is the number of transactions with classified outcomes in the window. `expired` and still-in-progress transactions are outside this denominator. Display that exclusion clearly on dashboards, because the primary ratio can stay steady while many users never return to the callback.

Also present:

```text
technical_error_rate     = E / T
validation_rejected_rate = R / T
federation_success_rate  = S / T
```

`1 - federation_error_rate` does not equal `federation_success_rate`, because the denominator includes valid denials and user cancellations. Similarly, a low error rate does not automatically prove a good login experience if many transactions expire or get denied by policy.

### 3.1. Numerical example

In 15 minutes, the system records:

| Classified outcome | Transactions |
| --- | ---: |
| `success` | 9,400 |
| `technical_error` | 200 |
| `validation_rejected` | 100 |
| `provider_denied` | 200 |
| `user_cancelled` | 100 |
| Total `T` | 10,000 |

The federation error rate is `(200 + 100) / 10,000 = 3%`. Of that, technical errors account for 2%, responses rejected during validation account for 1%, and the success rate over classified outcomes is 94%.

If another 300 `expired` transactions occur in the same window, show that count in a separate panel. Do not add them into the primary formula and keep comparing against a 3% baseline using a different denominator. You may create a separate metric over all closed transactions including `expired`, provided it has a distinct name and definition.

When `T = 0`, the ratio is undefined. Do not display 0% as though the system successfully processed all traffic; there may be no load, a hung flow, or a monitoring pipeline failing to receive data.

## 4. Counting by completion time and handling expired transactions

### 4.1. Do not mix starts and completions in the same window

A transaction started at 09:59 may end at 10:01. Dividing errors finishing in 10:00–10:05 by transactions starting in that same window uses two different sets for numerator and denominator. The skew widens when users take time entering MFA or when traffic ramps up or down quickly.

For the operational metric in this lesson, both numerator and denominator are recorded when the transaction reaches its terminal outcome. This is completion-time observation. To measure the success rate of transactions starting in a specific interval, run cohort analysis: track that exact set until completion or a defined observation cutoff, and also report the unresolved share.

Do not compute `started - success in 5 minutes` as the federation errors of those 5 minutes. The difference can include still-interacting transactions, transactions started before the window, or unclosed expired transactions.

### 4.2. Expiration does not automatically prove the IdP failed

Users may close browsers, lose connectivity, skip MFA, or decide not to continue. Browsers might also drop required cookies, callbacks could be blocked, or the IdP might not respond. Without additional evidence, `expired` only tells you the transaction context timed out.

Also monitor started transactions, pending counts, lifetime distribution, expirations, and completion latency. When calculating expiration rates by cohort, wait long enough for the cohort to mature; do not compare a brand-new cohort to one that has had time to finish.

### 4.3. Close each transaction exactly once

Duplicate callbacks, timeout workers, and expiration cleanup jobs can race concurrently. Transition terminal state atomically so only one outcome is recorded per transaction at the chosen boundary.

If a transaction has already closed as `expired`, a late-arriving callback must be handled under security policy with appropriate diagnostic logging. Do not increment another terminal outcome for the same transaction. Handling late responses must never bypass correlation checks or arbitrarily reopen transactions.

Internal identifiers used for deduplication must be independent of secret material. Do not place raw `state`, authorization codes, or assertions into metrics or logs as correlation keys.

## 5. Classifying errors by stage and evidence

### 5.1. Stages to observe

| Stage | Example issue | Investigation direction |
| --- | --- | --- |
| Initialization and connection selection | Wrong IdP, client, or trust relationship chosen | Application config and actual connection used |
| Redirect and interaction | URI mismatch, browser fails to return, user cancels | RP/IdP security logs, redirect config, and browser behavior |
| Callback/response receipt | Missing transaction context, duplicate response, correlation failure | Transaction store, required cookies, TTL, load-balancer layer |
| Code exchange | Timeouts, client authentication failure, code rejected | Token endpoint outcomes and client config; do not log codes/secrets |
| Result verification | Invalid signature, wrong issuer/audience, expired assertion/token | Keys/certificates and constraints configured for that exact connection |
| Local session completion | Cannot create session, state store error, or identity mapping failure | Session store, mapping rules, and local account constraints |

Not every stage appears in every protocol or flow. OIDC authorization code flows typically include code exchange at a token endpoint; SAML assertion flows do not have that same code-exchange step. Only include stages on dashboards that are meaningful for supported configurations.

### 5.2. Separating validation failures from infrastructure errors

Reasons like `signature_invalid`, `issuer_mismatch`, `audience_mismatch`, `correlation_failed`, or `replay_detected` should be separated in diagnostic events. They may stem from misconfiguration, stale metadata, mixed transactions, or untrustworthy responses.

`validation_rejected` does not automatically prove an attack. After key rotation, a subset of applications holding stale metadata can reject valid IdP responses. Still, never assume every rejected response is a library bug and disable signature verification to “restore login.”

For SAML, verification must match supported profiles and flows, covering issuer, signature, validity period, audience, and proper correlation rules. Do not mechanically apply an SP-initiated constraint to all IdP-initiated flows without checking the designed contract.

For OIDC, validating ID tokens and transaction bindings must align with the RP's flow, library, and configuration. Signals like issuer, audience, signature, expiration, `state`, and `nonce` serve distinct roles; do not replace them with merely decoding the payload or seeing HTTP 200.

### 5.3. Do not classify solely by HTTP status or error strings

A callback returning 200 might just be a login-failed page. A 302 redirect can lead either to a successful session or an error page. A token endpoint returning an error is also insufficient to conclude the IdP is down: the request may have used wrong client authentication or an expired code.

Similarly, a response carrying `access_denied` must be processed within the right transaction context before counting as a valid denial. If a response fails correlation checks, do not trust externally supplied error text to classify it as `provider_denied`.

Mapping should rely on the final processing outcome of the library and application, paired with standardized stage and reason. Do not use full upstream error messages as metric labels or display them directly to users.

## 6. Designing metrics and diagnostic events

### 6.1. Transaction counter

An illustrative metric:

```text
iam_federation_transactions_total{
  environment="production",
  service="employee-portal",
  protocol="oidc",
  connection="corporate",
  result="technical_error"
}
```

The counter increments once when the transaction closes, including `expired` if the system runs an expiration-closing job. Each label must have a managed value set: environment, application, protocol, and configured connection alias. For systems with thousands of customer connections, evaluate aggregation and label bounds instead of generating every combination globally by default.

Do not use email, subject ID, dynamic tenant ID, raw callback URL, arbitrary request-supplied issuer, or `transaction_id` as labels. Never let externally supplied data create unbounded new time series. When per-customer detail is needed, use access-controlled event systems and appropriate query mechanisms.

Include additional metrics for completion latency, pending transactions, and dependency health. Total transaction latency may include human password/MFA entry time; separate it from server latency, token-endpoint calls, or key fetching for accurate diagnosis.

### 6.2. Investigative events

Example of a sanitized event:

```json
{
  "event_type": "federation_transaction_closed",
  "timestamp": "2026-01-15T08:30:00Z",
  "environment": "production",
  "service": "employee-portal",
  "protocol": "oidc",
  "connection": "corporate",
  "transaction_ref": "fed-example-021",
  "trace_id": "trace-example-864",
  "result": "validation_rejected",
  "stage": "identity_validation",
  "reason_class": "audience_mismatch",
  "trust_config_version": "corporate-trust-v8",
  "application_version": "portal-example-v23",
  "elapsed_ms": 4280
}
```

`transaction_ref` is an internal observability identifier, not a copy of the authorization code or `state` value. Controlled operational fields like active key alias or metadata refresh timestamp can be stored, but avoid storing full identity documents just for debugging.

Do not log raw ID tokens, access tokens, refresh tokens, SAML assertions, client secrets, session cookies, or URLs containing codes. These may contain personal data or access material. Detailed provider error messages also need filtering before storage because they may echo request contents.

### 6.3. Telemetry completeness

Ratios computed from unequally sampled logs can be wrong. Keeping all errors while keeping only 1% of successes inflates error rates when dividing raw log counts. Complete transaction counters and controlled diagnostic logs typically serve two different purposes.

Monitor metric/event export errors, dropped events, pipeline latency, and instance coverage. For pipelines with redelivery, deduplicate when aggregating events into counters. Do not directly sum RP logs, broker logs, and IdP logs as if they were independent transactions at the same boundary.

## 7. PromQL ratio calculation examples

The queries below assume the metric has the exact six defined `result` groups. Numerator and denominator share the same aggregation label set.

### 7.1. Error rate by service and connection over 15 minutes

```promql
100 *
sum by (environment, service, connection, protocol) (
  rate(iam_federation_transactions_total{
    result=~"technical_error|validation_rejected"
  }[15m])
)
/
sum by (environment, service, connection, protocol) (
  rate(iam_federation_transactions_total{
    result=~"success|technical_error|validation_rejected|provider_denied|user_cancelled"
  }[15m])
)
```

The result is in percent. Using `rate()` on each counter before summing handles individual process counter resets. The `expired` group is explicitly excluded via the denominator filter.

Place classified transaction volume beside the rate:

```promql
sum by (environment, service, connection, protocol) (
  increase(iam_federation_transactions_total{
    result=~"success|technical_error|validation_rejected|provider_denied|user_cancelled"
  }[15m])
)
```

`increase()` relies on scrape data and can yield non-integer numbers; it serves operations and does not replace audit records requiring exact per-transaction reconciliation.

### 7.2. Inspecting errors by outcome group

```promql
sum by (environment, service, connection, protocol, result) (
  increase(iam_federation_transactions_total{
    result=~"technical_error|validation_rejected|expired"
  }[15m])
)
```

This query returns counts per group, not ratios. It helps spot a spike isolated to `validation_rejected`, or a steady main rate while `expired` climbs sharply. To inspect deeper stages or causes, query events by connection and corresponding time range.

If an outcome has never occurred, the metric series might not exist yet. Pre-initialize necessary bounded label combinations or handle missing series in dashboard design. Do not use default 0 values to mask missing data. Zero denominators and lost collection must have separate observability states.

### 7.3. Alert thresholds must pair with traffic and error semantics

An illustrative rule might require an error rate above 2%, at least 500 classified outcomes in 15 minutes, and a 10-minute persistence condition. This illustrates noise reduction, not a universal threshold for every system.

For low-traffic yet critical connections, a 500-transaction threshold can prevent a total outage from ever alerting. Add synthetic probes or consecutive-failure rules. A large `validation_rejected` spike also needs its own investigation track because it may involve trust or suspicious responses rather than availability loss.

Compare baselines by application, protocol, and connection. Do not take a simple average of percentages across multiple IdPs for a system-wide rate; sum matching numerators and denominators before dividing, while keeping detailed panels so a small broken connection is not hidden.

## 8. Fluctuation patterns and hypotheses to verify

| Observed pattern | Hypothesis | Evidence to cross-check |
| --- | --- | --- |
| Signature errors rise after key rotation | RP/SP still uses old key or new trust config is wrong | Config version, refresh timestamp, key verification results |
| Audience/issuer mismatch on only one app | Wrong client or trust relationship config | Actual connection, environment, configured audience/issuer |
| Timeouts across multiple apps sharing a connection | Network issue or IdP/broker dependency failure | DNS, TLS, latency, and errors of relevant endpoints |
| Correlation failed only in one browser group | Transaction context or cookies not preserved properly | Cookie attributes, redirects, transaction store, callback routing |
| Expirations rise with few error responses | Users not returning or callbacks not arriving | Pending transactions, callback access, IdP-side signals if available |
| Provider denied rises, technical errors steady | IdP policy, consent, or access conditions changed | Policy events and confirmed outcomes from IdP |
| Federation succeeds yet API returns 403 | App permissions or role mapping broken post-login | Authorization decisions and expected permissions |
| Errors only under rising load | Transaction/session store bottleneck or dependency limit | Latency, timeouts, completeness, and load distribution across instances |

Each row is a hypothesis to investigate. Do not claim the IdP is down just because the RP logs many errors, and do not claim an attack just because invalid signatures appear. Evidence must align with stage, scope, and change timing.

In brokered architectures, keep an end-to-end view at the RP alongside hop-by-hop views at the broker. One failing end-to-end transaction can cause multiple hops to emit events; those counts aid correlation and must never be summed into affected users. Appropriate internal correlation IDs can be used without forwarding credentials or unnecessary identifying data across all logging systems.

## 9. Runbook for investigating federation errors

### Step 1: Verify definitions and data

Check the exact counter, transaction boundary, outcome filters, denominator, and time window. Inspect errors, successes, valid denials, and expirations together. Check for scrape drops, schema changes, log sampling, or telemetry export errors before concluding a login outage.

### Step 2: Isolate connection and stage

Identify the application, environment, protocol, connection, and rising outcome group. If only one RP is affected while other RPs sharing the same IdP still work, check configuration and version at that RP first. If multiple RPs fail together, broaden checks to shared dependencies while still gathering hop-level evidence.

### Step 3: Correlate changes and representative events

Correlate error onset with app deployments, redirect URI changes, secret/key/certificate rotations, metadata refreshes, IdP policy changes, or network infrastructure changes. Pull a few representative transactions and follow `transaction_ref`/traces without pasting raw tokens or assertions into tickets.

### Step 4: Verify trust and transaction state

Confirm the application uses the intended connection, issuer, audience, keys/certificates, and flow settings. Check system clocks, transaction TTLs, correlation stores, and state persistence across callbacks. For expirations, separate user interaction time from server processing latency.

Do not arbitrarily widen clock skew or transaction lifetimes to clear errors. If clocks drifted, fix time synchronization; if trust config is wrong, fix the trust relationship properly. Any tolerance must fit approved design and scope.

### 5. Step 5: Remediate the actual cause

Fixes may involve correcting a config mapping, updating verified trust, restoring network connectivity, or recovering the session store. Key/certificate replacements or rollbacks must follow trust and rotation plans so a revoked key is not restored.

Never disable signature, audience, issuer, or correlation checks to recover success rates. Never fail over to an arbitrary IdP just because its endpoint responds. Any fallback, if present, must belong to a governed access design.

### Step 6: Confirm recovery on both sides

Confirm legitimate transactions create sessions, invalid responses remain rejected, and no new correlation errors appear. Monitor across instances, connections, and long enough to observe cache/metadata effects. Verify expired transactions are not overlooked simply because the primary rate dropped.

Document root cause, impact window, corrected configuration, and recovery evidence. A falling error rate after a change is only supporting signal; pair it with tests and verification that trust protections remain active.

## 10. Illustrative scenario: errors after an audience change

An employee portal uses OIDC over the `corporate` connection. Before deployment, federation error rate stayed below internal baseline. After deployment, a 15-minute window shows 7,600 `success`, 200 `technical_error`, 1,800 `validation_rejected`, 300 `provider_denied`, and 100 `user_cancelled`.

Total classified outcomes equal 10,000; error rate is `(200 + 1,800) / 10,000 = 20%`. Inspecting outcome groups separately shows the problem is primarily responses rejected during validation, not dependency timeouts.

Representative events record `audience_mismatch`, concentrated on instances running the new app build. Users already completed authentication at the IdP, and other apps using the same IdP can still sign in. Checking configuration reveals the new build mistakenly used the test environment's audience.

Operations corrects the configuration to production trust and rolls it out under control. They then verify a valid identity creates a session, while a token issued for another app is still rejected. Errors returning to baseline paired with this evidence suffice to confirm remediation.

Simply disabling the audience check might also drop the chart, yet the application would accept assertions not meant for it. This is why federation error rate must always be read alongside the effectiveness of trust checks.

## 11. Synthetic checks and user experience

A synthetic check using a dedicated account can observe the full valid login flow, completion duration, and session establishment. Separate synthetic traffic from real users so test frequency does not distort overall user ratios.

Controlled negative tests can be added for wrong audience, expired responses, or uncorrelated transactions in appropriate environments. The expected result of negative tests is rejection; do not fold them into real-user baselines without distinguishing intent.

Synthetic accounts do not represent all users. They may not traverse the same MFA, consent, device, tenant, or browser conditions. Combine synthetic checks with live transaction ratios, user support reports, and per-connection data.

In the UI, provide safe messages and an internal reference code to support lookups. Do not display tokens, assertions, policy contents, or sensitive trust details. When restarting a failed or expired transaction, generate fresh context per supported flow rather than arbitrarily reusing old login material.

## 12. Common pitfalls when using the metric

- Counting every HTTP 4xx/5xx as a federation error, even when errors occur before or after the measurement boundary.
- Counting each retry or broker hop as a failed end-to-end transaction.
- Treating MFA success at the IdP as guaranteed completion of the application session.
- Mixing IdP policy denials, user cancellations, and technical errors without publishing definitions.
- Ignoring `expired`, leaving dashboards green while many users fail to complete their journey.
- Dividing terminal errors by started transactions in the same window without cohort alignment.
- Trusting error strings inside callbacks before verifying transaction context and response correlation.
- Calculating ratios from unsampled error logs divided by sampled success logs without adjustment.
- Placing raw tokens, assertions, or high-cardinality IDs in metrics/logs.
- Lowering the rate by relaxing trust checks or falling back to an unapproved connection.

Federation error rate is valuable when transaction boundaries, outcome groups, and denominators are clearly specified. Combining counts, error stages, expiration status, trust versions, and session-completion evidence enables operators to locate where federated login broke while keeping identity-protection checks intact.
