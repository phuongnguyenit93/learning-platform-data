# Alerting on Brute Force, IdP Failures, and Refresh Token Error Spikes

## Objectives and Scope

Many failed logins could mean user typos, a misconfigured client, an external IdP outage, or a credential-guessing campaign. Likewise, rejected refresh tokens could be expected expiration behavior, client token-management bugs, or signs of replay. Collapsing all of them into a single “Keycloak error” alert makes it hard for on-call responders to choose the right action.

A useful alert must state **what was observed, blast radius, hypothesis confidence, and next verification steps**. It must separate security signals from availability failures while avoiding reactions that cut off legitimate user access.

After this lesson, you can:

- Build signal sources for three alert categories.
- Distinguish audit event types from user-event metric labels.
- Recognize brute-force, password-spraying, and anomalous lockout patterns.
- Analyze IdP errors step by step across the broker flow.
- Evaluate refresh errors across timeouts, client bugs, rotation, and potential replay.
- Write conditions with windows, minimum load floors, sustained duration, and runbooks.

This content belongs to the **Observability and Events** chapter, applying to Keycloak as a centralized identity platform with OIDC/SAML, MFA, federation, session management, and multiple tenants. Examples are independent of application languages/frameworks. Stated thresholds illustrate methodology only and must be tuned using organizational baselines and operational requirements.

## 1. Designing Alerts from Real Data

### 1.1. Three Signal Tiers

| Tier | Source | Role |
|---|---|---|
| Aggregated | User-event metrics, HTTP metrics, dependency metrics | Detect rate/ratio shifts and broad scope |
| Detailed events | User events, admin events, protected logs | Group by target, client, processing step, and config changes |
| Verification | Valid synthetic flows, dependency probes, selective traces/logs | Confirm impact and narrow root cause |

Metrics suit alerting on rising login errors per realm. Knowing how many accounts were targeted or from how many sources one account was attacked requires an appropriate detailed source. No PromQL query can recover user/IP dimensions if the metric does not carry them.

### 1.2. Audit Events and Event Metrics Use Different Names

The `keycloak_user_events_total` metric uses `event` and `error` labels; official examples use `event="login"`, empty error for success, and an error code for failure. See [Self-provided metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-keycloak).

Mappings to verify against your release/flow:

| Audit event | Corresponding metric pattern to verify |
|---|---|
| `LOGIN`, `LOGIN_ERROR` | `event="login"`, distinguished by `error` |
| `REFRESH_TOKEN`, `REFRESH_TOKEN_ERROR` | `event="refresh_token"`, distinguished by `error` |
| `IDENTITY_PROVIDER_LOGIN`, matching error types | `event="identity_provider_login"`, distinguished by `error` |

Do not put `event="REFRESH_TOKEN_ERROR"` into a rule simply because you saw that name in logs. Nor should every token endpoint error be treated as a refresh error: the endpoint also serves other grant types.

### 1.3. Collection Prerequisites Before Trusting Rules

User-event metrics must be enabled, and may restrict event sets and realm/client/IdP dimensions. They are per-instance counters that reset on restart; scrape every instance and aggregate properly. See [Monitoring user activities with event metrics](https://www.keycloak.org/observability/event-metrics).

Before deploying alerts, verify:

- Does the measured event set include login, refresh, and needed IdP steps?
- Are user events stored or forwarded sufficiently for investigation?
- Are client/IdP labels actually enabled, and is cardinality cost acceptable?
- Do collectors scrape all nodes and attach environment/cluster labels accurately?
- Are timestamps, ingest lag, deduplication, and retention well understood?
- When data is missing, is there a separate signal rather than showing everything normal?

Enabling Save events in a realm does not guarantee user-event metrics and SIEM paths are properly configured.

## 2. Structure of an Actionable Alert

### 2.1. Conditions, Context, and Response

Every alert should specify:

```text
Name describing what was observed
Environment/cluster/realm and client/IdP if applicable
Evaluation window and calibrated threshold
Minimum load floor or data-presence condition
Sustained duration before firing
Severity and receiving team
Evidence/dashboards with appropriate access controls
Verification runbook and response bounds
Closure or escalation criteria
```

Naming an alert “rising login failures” is more accurate than “brute force underway” when you only have aggregated error counters. Naming it “high refresh failure ratio” is more accurate than “tokens stolen” before replay evidence exists.

### 2.2. Combining Ratio and Volume

One failure in one request is a 100% ratio, yet its impact differs from 10,000 failures in 10,000 requests. At high traffic, even a small ratio can impact many users.

Designs can use two branches: a high-ratio branch when traffic exceeds a floor, and a high-absolute-error-volume branch. Add time-of-day/day-of-week baselines or client tiers when needed, keeping conditions clear enough for on-call engineers to explain.

### 2.3. Evaluation Window Differs from `for` Duration

A `5m` window computes conditions over the past five minutes; `for: 3m` requires the condition to remain true across evaluations for three minutes before firing. It does not mean computing over only three minutes of data. See [Prometheus Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

Windows and hold times that are too long delay detection; too short creates noise. Choose based on detection goals and traffic traits rather than copying one value across every rule.

## 3. Brute-Force Alerts: From Aggregated Errors to Behavioral Patterns

### 3.1. Distinct Patterns to Observe

| Pattern | Signals to investigate | Detailed data needed |
|---|---|---|
| Repeated attempts against one account | Concentrated failures, possibly from many sources | Realm, account reference, source, and timestamps |
| One source trying many accounts | Rising count of targeted accounts | Reliably identified source and targets |
| Password spraying | Few attempts per account, spread widely and possibly slow | Long enough window, target count, dispersion pattern |
| Credential stuffing | Many credential pairs tried, possibly mixed with successes | Failure/success, sources, targets, and risk context |
| Mass lockouts | Rising locked accounts, impacting legitimate users | Lockout events/states, policy, and change history |

Passwords are neither needed nor permitted to be collected to detect these patterns. Caller-claimed usernames are also not necessarily verified identities; distinguish identified accounts from request-claimed principals.

### 3.2. Detectors in a SIEM or Event Analytics System

Illustrative logic, not tool syntax or built-in Keycloak algorithms:

```text
Within each environment + cluster + realm:
  Group by account/principal reference:
    count login failures, distinct sources, lockouts, and related successes
  Group by normalized source:
    count failures, distinct targets, and touched clients
  Inspect realm-wide across short and long windows:
    compare baselines, dispersion, and failure/success ratios
  Correlate with config changes, proxy/WAF, and dependency state
```

Never put user IDs, emails, or IPs into Prometheus labels just to build this detector there. Use an event source with proper access controls, retention, and data governance.

If events are missing or ingest lags, distinct target/source counts may undercount reality. Outputs must carry known data limitations.

### 3.3. Brute-Force Protection and Alerting Are Different Mechanisms

Keycloak provides temporary/permanent lockout modes per brute-force settings. Documentation also warns attackers may deliberately lock known accounts to cause denial of service. See [Server Administration Guide: Brute force attacks](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

Alerts do not prove protection policies are configured right. Lockout policies also do not substitute for observing password spraying or distributed activity below lockout thresholds.

When lockouts rise, distinguish protections blocking bad behavior from legitimate users suffering disruption. A critical admin or service account getting locked may require different priority than test accounts.

### 3.4. Runbook When Login Failures Spike

1. Verify data integrity and realm/client/time scope.
2. Separate credential error codes from dependency or configuration errors.
3. Check concentration by target and source, plus unusual successes after failures.
4. Check lockouts, policy changes, deployments, and LDAP/IdP status.
5. If attack evidence is solid, apply designed controls such as rate limiting or scoped compromised-account handling.
6. Measure impact on legitimate users and verify after actions.

Do not block entire IPs on a single login failure. An IP may be a shared corporate NAT/proxy; source reliability also depends on trusted proxy configuration. Do not clear all failures/lockouts just to make graphs drop before addressing the cause.

## 4. IdP Error Alerts: Separating Each Broker Step

### 4.1. “IdP Error” Spans Multiple Layers

A broker flow may involve redirecting to the IdP, user authentication there, callback, response/code processing, token/profile retrieval, and local account linking. Keycloak may observe only part of that path.

| Cause category | Additional clues |
|---|---|
| DNS/network/TLS | Connect/handshake errors, endpoint latency, cert or egress changes |
| Registration/config | Client secret, redirect, issuer, metadata, or mappings changed recently |
| IdP policy | User declined, account blocked, upstream MFA/consent failure |
| Protocol/response | Invalid callback or response content |
| Local linking | First login, mapper, or account linking failed to complete |
| Broad outage | Multiple clients/tenants affected; shared IdP or network issue |

A broker error does not prove the IdP is completely down. Conversely, a metadata endpoint responding does not prove the entire login flow works.

### 4.2. Measure in Consistent Units

If using event metrics, select individual steps such as `identity_provider_login`, `identity_provider_response`, or `identity_provider_retrieve_token` verified as emitted in that flow/release.

Do not sum events across multiple steps and call it total logins. One login can emit several events, and an early failure never reaches later steps.

Example error rate by step and IdP, assuming required labels are enabled:

```promql
sum by (environment, cluster, realm, idp, event, error) (
  rate(keycloak_user_events_total{
    job="keycloak",
    event=~"identity_provider_login|identity_provider_response|identity_provider_retrieve_token",
    error!=""
  }[5m])
)
```

`environment`, `cluster`, and `job` are assumed collection labels. Without an `idp` label or if events are not collected, the query cannot isolate by IdP; fix the source or use another detailed source.

### 4.3. Combine Ratios, Latency, and Probes

Place per-step errors alongside corresponding attempt counts, dependency response times, and valid synthetic broker flows. For a rarely used IdP, an appropriate probe can detect breakage faster than waiting for event volume.

Probes must be rate-limited, use managed test identities, and never disable MFA/policies for test convenience. A connectivity-only probe has narrower scope than a full login probe; name it accurately.

Watch for disappearing traffic too: if users fail to return to the callback due to IdP or network faults, completion events may drop without Keycloak errors spiking as rules expect.

### 4.4. IdP Error Runbook

1. Identify the IdP, step, realm/client, and tenant scope.
2. Cross-check detailed events with redacted connection/protocol logs.
3. Check recent deployments, secret rotations, redirects, issuer/trust, and mappings.
4. Check upstream service status, DNS/TLS/egress, and probes from the right network zone.
5. Remediate at the root-cause owner; coordinate with IdP/client owners when needed.
6. Verify valid logins, account linking, and cases that must be rejected.

Do not disable issuer, signature, or TLS checks to silence alerts. Fallback login paths may only be used if designed and verified against corresponding identity/authorization requirements.

## 5. Alerting on Refresh Token Error Spikes

### 5.1. Refresh Errors Do Not Equal Server Unavailable

Refresh tokens can expire, be revoked, mismatch clients, or violate policy. OAuth's `invalid_grant` covers many causes, not only expiration. See [RFC 6749: Error Response](https://datatracker.ietf.org/doc/html/rfc6749#section-5.2).

Keycloak event error labels and OAuth errors returned to clients are two representations to reconcile. Do not assume a one-to-one mapping or parse free-form descriptions as a stable contract across releases.

Cause categories to examine:

| Category | Examples to check |
|---|---|
| Legitimate lifecycle | Session idle/max expiration, logout, grant/session revoked per policy |
| Client authentication | Client secret or auth method no longer valid |
| Client token management | Failing to persist new token, wrong realm/client, stale storage reads |
| Concurrency/rotation | Concurrent competing refreshes, retrying old token after a successful rotation |
| Infrastructure/state | Database, cluster, clock, or network per concrete evidence |
| Security | Compromised refresh token or suspected replay behavior |

Do not conclude tokens were stolen solely from one `invalid_grant` spike. Equally, do not ignore security possibilities merely because client bugs are common.

### 5.2. Set Refresh Attempts as the Denominator

The primary condition can be based on:

```text
Refresh failure ratio
= Refresh events with error in window
  / Total refresh events in same window and scope
```

Place it beside absolute error counts, total attempts, client, and realm. HTTP token endpoint RPS is a different denominator because it includes other grant types.

For low-volume clients, use separate thresholds or an affected-user detector from events. Do not lower global thresholds just to catch one rare client if it makes every large client noisy.

### 5.3. Rotation Requires Proper Client Handling

When Keycloak policy enforces rotation, clients must use the newly issued refresh token per that mechanism's contract. Configuration and exceptions must be verified per release/client policy; see [Server Administration Guide: Refresh token grant](https://www.keycloak.org/docs/latest/server_admin/index.html#_refresh_token_grant).

Check on the client side:

- Does it store/exchange the latest token consistently?
- Are multiple tabs, workers, or requests refreshing the same state simultaneously?
- On timeout, does the client know whether the prior request succeeded server-side?
- Does it infinitely retry an already-rejected token?
- Does it distinguish transient transport errors from auth/grant errors that must end the flow?

Never log real tokens to compare them. Use securely designed references/correlations and keep only needed data within authorized scope.

### 5.4. Replay Must Be Investigated Under Actual Policy

RFC 9700 describes refresh token protection, including rotation or sender-constraining to detect/prevent replay where applicable. Detection mechanisms cannot by themselves determine which of two presenters is legitimate; see [RFC 9700: Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700#section-4.14).

In Keycloak, read reuse/rotation settings and release-specific behavior before interpreting an error sequence. Cross-check client versions, timestamps, reliably identified locations/connections, and grant/session changes.

If compromise evidence is strong, handle associated grants/sessions/credentials per the incident response runbook. Do not turn off rotation or stretch timeouts realm-wide just to hide errors and lower the ratio.

## 6. Example Prometheus Rules for Refresh Failures

### 6.1. Mandatory Assumptions of the Example

- Metric and `event`/`error` labels were verified from a live endpoint.
- `client_id` label is enabled; `environment`/`cluster` labels are applied consistently by collectors.
- All instances are scraped and duplicates across collectors are handled properly.
- `refresh_token` events are within the measured set.
- Separate collection health checks exist; missing metrics are not treated as zero errors.

The thresholds 20%, 20 failures, 100 attempts, and three minutes below are illustrative data only, not universal production config.

```yaml
groups:
  - name: keycloak-refresh-example
    rules:
      - record: kc:refresh_attempts:increase5m
        expr: |
          sum by (environment, cluster, realm, client_id) (
            increase(keycloak_user_events_total{
              job="keycloak", event="refresh_token"
            }[5m])
          )

      - record: kc:refresh_failures:increase5m
        expr: |
          sum by (environment, cluster, realm, client_id) (
            increase(keycloak_user_events_total{
              job="keycloak", event="refresh_token", error!=""
            }[5m])
          )

      - alert: KeycloakRefreshFailuresHigh
        expr: |
          (
            kc:refresh_failures:increase5m
            / kc:refresh_attempts:increase5m > 0.20
          )
          and on (environment, cluster, realm, client_id)
            (kc:refresh_failures:increase5m >= 20)
          and on (environment, cluster, realm, client_id)
            (kc:refresh_attempts:increase5m >= 100)
        for: 3m
        labels:
          severity: warning
          team: identity
        annotations:
          summary: "High refresh failures in a client/realm"
          description: >-
            Inspect error breakdown, session policy, client deploy,
            rotation/concurrency, and dependency health before reacting.
```

The rule uses per-counter increases before summing by scope, avoiding summing raw counters and handling resets as a single series. `increase()` estimates counts over samples in the window, not an exact per-request audit tally.

### 6.2. Limitations to Keep in Rule Documentation

If no failure series exists because no errors have occurred, the condition may not fire. Yet if series are missing due to pipeline or config faults, the rule can stay silent too; maintain independent data-quality alerts.

Dropping the client label leaves only realm scope and can hide a small client failing completely. Merging clusters/environments due to missing labels likewise breaks thresholds and routing.

The rule does not cover every scenario: a low-volume client failing 100% of attempts may stay below the floor. A very brief error burst may not persist for the `for` duration. These limitations must be deliberate choices.

## 7. Complementary Detectors Across the Three Groups

### 7.1. Do Not Force Every Problem into One Rule

| Detector | Combinable conditions | Investigation path |
|---|---|---|
| Rising login failures | Volume/ratio by realm/client and baseline | Events by target/source, lockouts, dependencies |
| Brute-force/spraying patterns | Target/source counts, velocity, short/long windows | SIEM, proxy/WAF, credential/account risk |
| Anomalous lockouts | Count/type of locked accounts and policy | Protection status, impact on legitimate users |
| IdP errors | Errors by step/IdP and attempts at same step | Broker events, connectivity, config/trust |
| Incomplete IdP flows | Probe/completion traffic drop with healthy collection | Browser/network/IdP callbacks |
| Refresh failures | Ratio/volume by realm/client/error | Sessions/grants, client storage/concurrency, replay |
| Broken collection | Missing targets, ingest lag, parser errors | Collectors, labels, allowlists, retention |

An aggregated detector does not replace detailed detectors. Choose a set matching system scope, then test scenarios each detector is tasked to catch.

### 7.2. Link Dependency Alerts and Security Alerts

If a broad IdP outage drives up login failures, grouping helps responders see one incident with related symptoms. Never automatically close all security alerts simply because an availability incident overlaps in time.

If brute force slows the system down, availability errors must also not be dismissed as “just security.” Evaluate service impact and attack behavior in parallel.

## 8. Routing, Sensitive Data, and Alert Governance

### 8.1. Send Sufficient Context

Notifications should contain permitted realm/client/IdP scope, timestamps, threshold values, traffic scope, and links to authorized dashboards/runbooks.

Do not put usernames, emails, full IPs, tokens, or sensitive representations into broad notification channels. Detailed data belongs in access-controlled investigative sources, referenced so authorized staff can look it up.

Do not make user/session alert labels in Prometheus just to get per-user alerts. That causes high cardinality and leaks personal data into the alerting system.

### 8.2. Grouping and Deduplication

Set grouping keys by incident type and appropriate environment/cluster/realm/client/IdP. One shared broken IdP should not spawn thousands of unlinked pages; one failing client should not hide inside an overly broad group.

With multi-node/multi-collector pipelines, verify deduplication. Two identical notifications may come from duplicate scraping, not two independent incidents.

### 8.3. Scoped and Time-Bounded Silences

During maintenance or drills, silence only affected targets for an appropriate window. Keep records of reason/owner and avoid dropping underlying data.

If a rule is noisy due to missing baselines, fix the logic or data source. Never leave a platform-wide identity alert silence active indefinitely.

## 9. General Runbook When an Alert Fires

```mermaid
flowchart TD
    A[Alert firing] --> B[Verify data and scope]
    B --> C[Classify login, IdP, or refresh]
    C --> D[Cross-check events, config, and dependencies]
    D --> E[Assess impact and security evidence]
    E --> F[Choose properly scoped action]
    F --> G[Verify valid flows and access controls]
    G --> H[Monitor recovery and update detectors]
```

### 9.1. Check Order

1. Verify collector, timestamps, labels, and event sets.
2. Determine impact by realm/client/tenant; avoid treating everything as platform-wide failure.
3. Read error breakdowns and cross-check recent changes via admin events/deployment revisions.
4. Check dependencies and representative valid operations.
5. Classify confidence of security hypotheses; preserve needed evidence.
6. Choose runbook measures with explicit scope and duration.
7. Re-verify both successes and requests that must be rejected.

### 9.2. Closure Conditions

Do not merely wait for alerts to stop firing. Confirm data sources remain active, representative traffic recovered, retry storms stopped, and no protections or permissions were left loosened unintentionally.

For suspected replay or account compromise, falling error counts do not prove malicious access was eliminated. Complete response steps and verify at every place that actually accepts tokens/permissions.

## 10. Three Analysis Scenarios

### 10.1. Failures Rising from a Corporate IP

The SIEM shows rising login failures from one IP touching multiple accounts. You cannot yet conclude it is an attacker machine: the IP may be corporate NAT, a misconfigured application, or a bad automated source.

Check IP trustworthiness, client/target distribution, error codes, and lockouts. Apply scoped controls once evidence holds, while watching legitimate users. Do not block the entire corporate egress just because an aggregate counter crossed a threshold.

### 10.2. IdP Failing After Secret Rotation

Errors appear at an IdP's token retrieval step right after secret rotation; network and TLS remain healthy. This is a strong configuration hypothesis, yet still cross-check current registration and redacted response logs.

Fix the proper value/reference at the authoritative owner, then verify broker flows and affected clients. Do not restore a revoked secret just because it remains in backups.

### 10.3. Refresh Errors Rising After Frontend Deploy

Only one client sees rising errors, concentrated right after deploy; fresh logins still succeed. Check whether the client persists new tokens, runs concurrent refresh loops, or reads stale storage.

If concurrency bugs are confirmed, fix refresh coordination and result handling per policy, testing both timeouts and multi-tab behavior. If evidence contradicts client bugs or indicates replay, open a security investigation instead of disabling rotation to let jobs keep running.

## 11. Practice Lab and Detector Verification

Execute in a test environment with prepared test identities, clients, and test IdP. Do not run mass password guessing or send traffic that locks real accounts.

| Controlled scenario | What to confirm |
|---|---|
| A few normal login failures | Does not trigger excessive alerting |
| Failure burst against a test account | Detector triggers in right scope with evidence |
| Pattern spread across multiple test accounts | Distributed detector has visibility |
| Test IdP connection or config error | Identifies step/IdP without misclassifying as brute force |
| Expired/invalid test refresh token | Categorizes legitimate lifecycle errors properly |
| Test client refreshing concurrently under rotation policy | Data supports investigation and proper response |
| Restarting one node | Counter reset creates no false error spikes |
| Disabling test collection path | Missing-data signal triggers; incident is not closed falsely |
| Restoring normal conditions | Alerts, routing, and runbooks confirm proper recovery |

Record detection time, firing time, notification count, supporting data, and missed cases. Calibrate thresholds from results rather than running a single threshold-crossing case and declaring every detector sound.

Deliverables should include alert conditions, data sources, detection bounds, and runbooks per category. When evidence and actions are clearly connected, alerts help protect the identity platform while preserving the distinction between operational errors, rightful rejections, and security incidents requiring response.