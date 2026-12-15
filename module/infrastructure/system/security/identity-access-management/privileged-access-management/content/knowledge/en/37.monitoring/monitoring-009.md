# PAM service health

## 1. What is PAM service health?

PAM service health is the ability of a privileged access management system to perform its committed functions accurately under specific load and failure conditions. A healthy PAM service must help legitimate users receive privileges per policy, use privileges within allowed scope, lose privileges on time, and leave the required evidence.

This concept is broader than processes still running or a login page returning HTTP 200. The UI may work while the vault cannot issue credentials; a broker may open sessions while the recorder cannot save recordings; the system may return credentials quickly yet fail to enforce privilege revocation after JIT expiration. Those cases all impact PAM health.

In the module controlling admin accounts, service accounts, and sensitive infrastructure, tracking PAM service health simultaneously protects three goals:

- **Availability:** legitimate users and workloads reach resources per approved needs.
- **Control correctness:** policies, privilege durations, identities, and protective mechanisms work properly.
- **Provability:** audit events, session recordings, and operation outcomes are stored, retrievable, and sufficiently linked for investigation.

PAM cannot be considered healthy merely because one of the three goals meets requirements. On the other hand, losing an auxiliary function does not necessarily mean terminating every running session. Impact must be determined by capability, resource, and policy.

### Learning objectives

After this lesson, learners can:

1. Distinguish process health, dependency health, and end-to-end service health.
2. Build a health matrix for vaults, brokers, connectors, recorders, and related components.
3. Choose appropriate SLIs, SLOs, health probes, and synthetic transactions.
4. Classify degraded states and design actionable alerts.
5. Investigate a PAM health incident while preserving access controls and evidence.

## 2. Assessing health by business flow

A privileged access request may traverse the following chain:

~~~text
User or workload
        |
        v
Identity auth -> policy/approval check
        |
        v
JIT privilege grant or vault credential issuance
        |
        v
Broker/connector -> target resource
        |
        +-> record and store evidence
        |
        v
Session end -> revoke privileges/credentials per policy
~~~

This is a conceptual model. A deployment might not use a broker, might issue application credentials via API, or might use short-lived certificates instead of passwords. Map it against the real architecture before designing monitoring.

For example, a server admin flow through a broker requires checking session establishment and recording. An app secret-issuance flow requires checking workload auth, read policies, API latency, and secret usability. A green check on the first flow does not prove the second flow is healthy.

### Four complementary inspection layers

| Inspection layer | Question answered | Examples | What it does not prove |
|---|---|---|---|
| Process | Can the component still execute? | Process running, event loop responding | Whether users can access resources |
| Dependency | Can the component connect to and use backing services? | DB query, reading encryption keys, test object write | Whether the full grant flow follows policy |
| Functional | Can one PAM capability execute? | Policy check, issuing a test certificate | Whether other capabilities work |
| End-to-end | Does a representative flow complete and leave evidence? | Controlled test session, termination, audit verification | Whether every resource type and edge case is healthy |

No single check replaces all four layers. Combining internal component checks with consumer-side checks catches both local bugs and failures along the service path.

## 3. Cataloging components and dependencies

Every component needs an operational owner, serving scope, monitoring signals, impact severity, and failure handling direction. This catalog must reflect both the privilege-granting path and the privilege-revocation path.

| Component or dependency | Signals to monitor | Typical impact on failure |
|---|---|---|
| PAM API/UI gateway | Error rate, latency, TLS, connection count | New requests fail or slow down |
| IdP, MFA, and identity linkage | Auth errors, timeouts, expired metadata/certs | New users cannot authenticate |
| Policy engine and approvals | Decision latency, policy version, approval queues | Granting blocked or skewed decisions |
| Vault and key services | Decryption capability, seal status if any, key access rights | Cannot fetch or update credentials |
| Database/metadata store | Latency, replication lag, capacity, write capability | Request or session state out of sync |
| Session broker/proxy | New sessions, active sessions, disconnects, resource limits | Cannot open sessions or sessions drop |
| Target connectors | Network reachability, auth, version compatibility, timeouts | Failures concentrated on a resource group |
| Rotation engine | Delayed jobs, failures, out-of-sync accounts | Old credentials persist or apps lose access |
| Recorder and recording storage | Successful writes, backlog, capacity, read-back capability | Evidence insufficient or unretrievable |
| Audit pipeline/SIEM | Events sent/received, queues, oldest event age | Detection and investigation delayed |
| JIT revocation scheduler | Overdue privileges, delayed jobs, revocation confirmations | Elevated privileges persist past allowed time |
| DNS, network, time, and PKI | Resolution, packet loss, clock offset, cert expiration | Cross-component failures or auth errors |
| Backup/restore services | Age of last good backup, restore drill outcomes | Recovery capability fails requirements |

CPU, RAM, and disk capacity are cause or risk signals. They are necessary yet do not directly replace successful grant rates, session-open latency, or overdue privilege counts.

### Watch the blast radius

The exact same connector failure can have very different outcomes:

- One redundant connector fails while remaining connectors handle capacity: reduced fault tolerance.
- The sole connector for a region fails: that region loses the ability to open new sessions.
- A connector serving infrastructure recovery accounts fails: especially severe impact despite low session count.

Therefore, tie every signal to a capability and serving region. A system-wide aggregate success rate can hide a small yet critical resource group.

## 4. Health state model

The following states can communicate operational status:

| State | Meaning | Interpretation |
|---|---|---|
| Healthy | Capabilities in scope meet defined criteria | Continue serving and monitoring |
| Degraded | Still serving yet lost partial capability, performance, or redundancy | Clearly display degraded capability and scope |
| Unavailable | Cannot perform required capability | Block or route requests per policy |
| Unknown | Insufficiently fresh data or unreliable measurements | Investigate loss of observability |
| Maintenance | Planned maintenance with confirmed scope | Assess actual impact inside maintenance window |

Maintenance is operational context, not proof of a healthy service. Inside a maintenance window, interrupted capabilities and unexpected deviations must still remain visible.

### Do not average states

Suppose nine connectors are healthy and one fails. Displaying "90% healthy" does not tell administrators whether the resource they need is reachable. Similarly, a healthy vault does not compensate for a recorder unable to save mandatory evidence.

Aggregate by dependency rules instead:

~~~text
Capability to open a recorded session
    requires: auth + policy + appropriate vault + broker
              + target connector + policy-compliant recording path
~~~

If one mandatory condition is missing, that capability fails requirements even if other components stay green. Overview dashboards should allow drilling from capability status down to the impacting component.

### Stale data must transition to Unknown

An exporter reporting healthy at 10:00 then going silent cannot continue showing green at 10:30. Every result needs an observation timestamp and freshness limit. Monitoring must separately detect missed scrapes, missed heartbeats, and unexecuted synthetic checks.

## 5. SLIs and SLOs for PAM service health

An **SLI** is a measurement expressing service quality. An **SLO** is a quality target placed on an SLI over a timeframe. Targets must align with business needs, security policies, and operational capacity.

Numerical values in this lesson are examples for design practice, not universal standards for every PAM system.

### 5.1. Valid request completion rate

A credential-issuance SLI can be defined as:

~~~text
Success rate =
  Valid requests processed accurately and completed within time threshold
  ----------------------------------------------------------------------
  Total valid requests within measured scope
~~~

Define "valid" and "processed accurately" before counting:

- Malformed requests or requests properly denied by policy should not automatically count as availability incidents.
- IdP or policy-service timeouts blocking legitimate users must be reflected per the agreed SLO scope.
- A returned credential unusable due to out-of-sync rotation state is not an end-to-end success.
- Request exclusions need transparent rules; never exclude errors merely to improve numbers.

Separately track policy denial rates, auth errors, infrastructure errors, and target errors. A sudden spike in denials can also indicate misconfiguration or anomalous behavior, even outside the availability SLI denominator.

### 5.2. Stage-by-stage latency

End-to-end latency describes user experience; per-hop latency pinpoints root cause:

~~~text
Request completion time =
  authentication + approval wait + policy decision
  + privilege/credential issuance + target connection
~~~

Human approval wait times usually have different characteristics from machine processing latency. Separate them into distinct metrics while keeping an end-to-end view. Never report a fast API while ignoring requests stuck in approval queues.

Use percentiles such as p95 or p99 when appropriate alongside sample counts. Low averages can hide a slow subset of requests. Percentiles from very low traffic can also be unstable; synthetic checks and error counts supplement context.

### 5.3. Control and evidence health

A balanced SLI suite might include:

| Capability | Illustrative SLI | Notes |
|---|---|---|
| Session open | Rate of test sessions opening within threshold | Split by protocol and region |
| Credential issuance | Rate of valid requests completing | Never write secret values to telemetry |
| JIT revocation | Rate of privileges confirmed revoked on time | Confirm at target when architecture permits |
| Rotation | Rate of due jobs completing and verified | Also track age of overdue jobs |
| Recording | Rate of mandatory-recording sessions with usable recordings | "Upload succeeded" is insufficient to prove readable playback |
| Audit | Rate of events reaching target within threshold | Check both event loss and latency |
| Redundancy | Count of serving domains meeting eligibility | Current success does not prove failover capability |
| Observability | Rate of scheduled checks completing on time | Distinguish service failure from checker failure |

For security constraints like mis-granted privileges, availability error budgets must never be treated as permission to violate controls. Such violations require separate control criteria and handling.

### 5.4. Example target setting

A team might set an experimental target: over 30 days, 99.9% of valid credential-issuance requests in the production region complete within two seconds. With a request-based SLO, the error budget is 0.1% of measured requests; do not arbitrarily convert it into a fixed number of downtime minutes.

The team can also set a separate target: every expired JIT privilege must be detected if revocation confirmation is absent after the allowed lag. This is a control-state target and should not be lumped into API latency SLOs.

## 6. Designing health endpoints and probes

Three common probe types serve different purposes.

| Probe | Purpose | Should check | Avoid including |
|---|---|---|---|
| Liveness | Detect processes unable to self-recover | Internal responsiveness, deadlocks, or equivalent state | Any external network dependencies |
| Readiness | Determine whether an instance can accept new request types | Mandatory conditions to serve that capability cleanly | Heavy checks or business-state-mutating checks |
| Startup | Allow startup within reasonable time | Finished loading config, initialization, and initial checks | Mechanisms masking startup failures indefinitely |

Exact names and behaviors depend on deployment platforms. Do not assume every PAM product provides all three endpoints identically out of the box.

### 6.1. Why should liveness not depend on all infrastructure?

If the IdP suffers an outage and every PAM instance fails liveness and restarts, the IdP outage cascades into broker drops, lost caches, and login storms. Restarting also cannot fix the IdP.

Let dependency alerts surface the IdP failure. Readiness evaluates whether an instance can safely serve relevant request flows. Liveness triggers restarts only when evidence shows the process is broken in a way restarting can resolve.

### 6.2. Readiness must distinguish request types

An instance might stop accepting new sessions while still serving existing ones. Removing an instance from new-request pools does not require killing active connections.

If infrastructure supports only one global readiness probe, understand its consequences for every port, traffic type, and long-lived connection. Draining mechanisms need time caps, tracking of remaining sessions, and procedures for sessions that do not end.

### 6.3. Illustrative health response

~~~json
{
  "status": "degraded",
  "observedAt": "2026-01-15T03:20:00Z",
  "capabilities": {
    "credentialIssue": "healthy",
    "newRecordedSession": "unavailable",
    "existingSessionForwarding": "healthy"
  },
  "checks": [
    {
      "name": "recording-storage",
      "status": "unavailable",
      "reasonCode": "WRITE_TIMEOUT"
    }
  ]
}
~~~

This is an illustrative schema, not a specific product API. Public endpoints or those called by load balancers should return minimal info. Component details, topology, key errors, or account IDs belong only on protected operational channels.

Health checks must never return credentials, tokens, connection strings with passwords, or session contents. Furthermore, a liveness endpoint cannot require traversing the very IdP it helps serve, as that creates circular dependencies.

## 7. End-to-end synthetic transactions

A synthetic transaction is a proactive, controlled test flow representing real usage. It catches cases where every component reports healthy yet the actual workflow fails to complete.

### 7.1. A clearly scoped test flow

Example testing a trial admin session:

1. Use a dedicated, managed, privilege-limited test identity.
2. Request access to one specific canary resource.
3. Pass through policies and approval mechanisms designed for the canary flow.
4. Open a session through the exact service path under test.
5. Perform a non-destructive action, such as reading time or a harmless marker.
6. End the session.
7. Verify audit events, policy-compliant recording, and session-close confirmation exist.
8. Verify temporary privileges were revoked if the test granted JIT access.

Automated test flows do not implicitly prove interactive MFA or human approval workflows are healthy. If the canary uses a different policy or auth method, clearly document what is covered and what remains untested.

### 7.2. Requirements for canary resources

Canary resources should sit on representative service paths while keeping blast radius low. Test accounts must never hold domain-wide admin rights for convenience. Test account credentials remain subject to proper protections and must not appear in checker logs.

Test design requires:

- Overall and per-hop timeouts.
- Correlation IDs linking request, session, audit, and recording.
- Rate limits to avoid exhausting session slots or triggering lockouts.
- Idempotent cleanup and detection of leftover resources/privileges.
- A channel monitoring the checker itself.
- Separating test traffic from real traffic in analytics, without using the synthetic label as an excuse to ignore adverse outcomes.

Never test rotation arbitrarily on production service accounts. If end-to-end rotation testing is needed, use dedicated canary accounts and specially designed pre/post checks.

### 7.3. Avoid one canary creating an illusion of total coverage

A canary in the same subnet as the broker misses errors from remote offices. A Linux canary does not prove database connectors work.

Select a test suite covering key service paths: network zones, protocols, broker pools, resource types, and auth methods. No need to multiply every combination indefinitely; prioritize differences creating real failure domains.

## 8. Metrics, logs, and traces

Three telemetry types support each other:

- **Metrics:** detect trends and threshold breaches with low query cost.
- **Logs:** describe specific events and root causes.
- **Traces or correlation IDs:** link hops of one request across services.

Every health record needs timestamps, component, outcome, structured error code, and appropriate correlation IDs. Time synchronization is essential because clock skew distorts event age, privilege expiration, and investigative order.

### 8.1. Controlling cardinality and sensitive data

Never use credential values, tokens, full commands, or session IDs as metric labels. Do not attach every account name, hostname, and request ID to time series, as this both explodes series cardinality and leaks information.

Useful dimensions usually have bounded value sets: region, component, capability, protocol, and error category. Per-account or per-session details belong in an appropriately authorized event system with clear retention policies.

### 8.2. Example metrics and queries

Metric names below are purely illustrative. Map them to actual exporters and semantics before applying:

~~~text
pam_requests_total{capability, result, region}
pam_request_duration_seconds_bucket{capability, region, le}
pam_rotation_overdue_accounts{region}
pam_jit_overdue_grants{region}
pam_audit_oldest_pending_age_seconds{region}
pam_recording_storage_free_bytes{region}
pam_synthetic_last_success_timestamp_seconds{check, region}
~~~

Assuming request counters cover only SLI requests and `result` is `success` or `error`, error rate can be expressed as:

~~~promql
sum by (region) (
  rate(pam_requests_total{
    capability="credential_issue",
    result="error"
  }[5m])
)
/
sum by (region) (
  rate(pam_requests_total{
    capability="credential_issue"
  }[5m])
)
~~~

Zero requests does not equal zero error rate. When the denominator is zero or series disappear, queries may not yield useful outputs. Check minimum traffic, active exporter scraping, and synthetic results separately; never convert missing data into healthy status.

Example detecting a canary that has gone too long without succeeding:

~~~promql
time() - pam_synthetic_last_success_timestamp_seconds > 300
~~~

This query works only while the series exists and timestamps have accurate semantics. Add separate alerts for disappearing metrics, stopped checkers, or unscraped exporters. The 300-second threshold is illustrative only.

When using histograms to compute p95, retain required bucket labels and aggregate only compatible distributions. Never average per-instance p95s and call the result service-wide p95.

## 9. Actionable alerts

A good alert answers: which capability is affected, where the scope is, what the evidence is, who handles it, and what the first step is.

### 9.1. Tiering by impact

| Situation tier | Examples | Appropriate action |
|---|---|---|
| Loss of critical capability | All session-open requests in a critical region fail | Page operations on-call, open incident |
| Redundancy degradation | One broker fails yet capacity remains sufficient | Handle per risk level and fault-tolerance window |
| Accumulating hazard | Recording storage usage climbs toward capacity | Act before running out of space |
| Control violation | Overdue JIT privileges remain unrevoked | Route to right security/operations owner |
| Loss of observability | Both canaries and exporters lack fresh data | Investigate monitoring path; do not conclude PAM is healthy |

Severity depends on resources and policy. A single overdue elevated privilege may demand urgent action even if affecting only one account.

### 9.2. Separate symptoms from causes

Symptom alerts describe what users or controls are experiencing: unable to open sessions, missing evidence, delayed revocation. Cause alerts suggest root causes: rising DB latency, DNS failures, slow storage.

Use grouping and inhibition appropriately to avoid hundreds of alerts when a shared dependency fails. However, preserve distinct-nature signals—such as loss of availability vs. unrevoked privileges. Never suppress child alerts if doing so masks control risk.

### 9.3. Avoid flapping thresholds

You can require consecutive errors or sustained duration before alerting, paired with stable recovery conditions. For severe flaws like mis-granted privileges, avoid long wait periods just to reduce noise.

For error budgets, multi-window burn-rate alerts catch both rapid outages and prolonged degradation. Derive windows and thresholds from specific SLOs rather than copying a generic formula ignoring traffic and consequences.

### 9.4. Illustrative alert contents

~~~yaml
alert: PAMRecordedSessionUnavailable
scope:
  region: dc-a
  capability: new_recorded_session
evidence:
  synthetic_failures: 3
  failure_stage: recording_finalize
impact: "Unable to confirm completion of recorded sessions in dc-a"
owner: pam-oncall
first_action: "Inspect recorder, queues, and recording storage per runbook"
~~~

This describes alert contents, not direct configuration for a specific monitoring tool. Never embed secrets or admin URLs containing tokens inside notifications.

## 10. HA, capacity, and degraded states

High availability matters only when the system continues serving accurately after failure. Two running instances sharing one single-point-of-failure dependency do not provide full-flow fault tolerance.

### 10.1. Monitoring actual redundancy

Know which instances are eligible for traffic, which are draining, and what capacity remains after losing one fault domain. Also monitor:

- Existing sessions and new-session growth rate.
- Connection limits, queues, and thread/worker pools.
- Capacity, latency, and write throughput of session recordings.
- Replication lag and freshness of policy/credential states.
- Reachability of key services and storage from each domain.
- Quorum status or election mechanisms if used by the product.
- Headroom to handle load when losing a node or region.

Quorum, failover, and serving conditions are product-specific. Never apply a blanket rule like "always need only two nodes" across all architectures.

### 10.2. Do not automate failover blindly

During network partitions, two sites accepting writes simultaneously can cause conflicting credential or privilege states. Failover needs mechanisms determining serving authority, writer control, and fencing per supported architecture.

Monitoring must display role, traffic eligibility, and required consistency. Seeing a node alive is insufficient to conclude that node is permitted to serve.

### 10.3. When the system is degraded

For each scenario, define in advance which capabilities continue, which block, and recovery criteria. For example:

| Incident | Behavior to define in advance |
|---|---|
| IdP unreachable | Behavior for new logins, existing sessions, and approved recovery mechanisms |
| Recording storage failure | Rules for mandatory-recording sessions; local buffering capability and buffer limits |
| Rotation failure | Isolate accounts, identify currently active credentials, protect applications |
| Audit sink failure | Buffer policy, backlog age alerts, conditions to restrict new requests |
| Policy failed to load | Whether verified unexpired cached policies may apply; handling when expired |

Never turn a PAM outage into an excuse to disable MFA, extend JIT privileges indefinitely, or hand out shared admin passwords. Break-glass, if needed, must follow an approved mechanism with separate authentication, scope, and evidence.

## 11. Health incident investigation runbook

An effective runbook is concise enough to use under pressure yet specific enough to prevent guesswork.

### Step 1: Confirm impact and data freshness

Check time of first error, affected flows, resource regions, and impacted users/workloads. Confirm exporters and canaries are still running. Never conclude the service recovered merely because graphs stopped receiving data.

### Step 2: Isolate failure by hop

Use correlation IDs or event patterns to determine whether failure sits in auth, policy, credential issuance, broker, connector, target resource, or evidence. Distinguish global failures from failures on a single target type.

Never ask users to send passwords or tokens to reproduce errors. Collect error codes, timestamps, request IDs, and sanitized details.

### Step 3: Check recent changes around incident time

Cross-check new deployments, certificate swaps, firewall/DNS edits, policy updates, dependent account rotations, and storage changes. Time correlation is an investigative lead, not proof of root cause.

### Step 4: Contain and reduce impact

Follow the runbook: drain broken instances, shift traffic to healthy domains, pause a failing job type, or throttle new requests if policy requires. Every action needs an accountable owner and execution trail.

Never wipe audit/recording queues to turn dashboards green. Never trigger mass rotations before determining credential state in the vault and on target resources.

### Step 5: Confirm end-to-end recovery

After fixing the root cause, run representative synthetic transactions. Check both session open and close, evidence storage, backlog draining, and privilege revocation. An endpoint returning HTTP 200 proves only part of recovery.

### Step 6: Track residual consequences

The system may resume serving while audit backlogs remain elevated or some accounts have out-of-sync credentials. Monitor until those consequences are resolved or handed off with clear owners, deadlines, and risk levels.

## 12. Practice scenario: green dashboard yet no usable recordings

An organization has two brokers and one recorder sharing object storage. After a storage access-policy change, users can still open sessions yet recordings fail to finalize.

Initial observations:

~~~text
API success rate:                 99.98%
Broker process liveness:          PASS
New session establishment:        PASS
Recording finalize errors:        increasing
Oldest pending recording age:     rose from 20 seconds to 8 minutes
Synthetic recorded session:       FAIL at recording verification step
~~~

### 12.1. Why was the initial green status wrong?

The dashboard relied only on session-open capability and broker process checks. It had not modeled the capability "session with usable evidence". The recorder could write temporary chunks yet lacked permission to finalize objects; opening sessions successfully missed this failure.

### 12.2. How to investigate

1. Confirm synthetic checks remain active and errors concentrate in recording.
2. Inspect sanitized storage errors around the policy-change timestamp.
3. Determine where recordings reside, remaining buffer capacity, and risk of data loss.
4. Apply new-session acceptance rules per each resource group's recording requirements.
5. Restore scoped storage permissions rather than granting full repository access.
6. Verify a canary session has a playable recording, reasonable duration, and complete linked events.
7. Monitor backlog, inspect affected sessions, and retain remediation evidence.

If storage recovers yet some recordings were lost, current serving status may look healthy while the incident still carries consequences. Document the evidence gap and escalate per corresponding processes.

### 12.3. Improving monitoring design

Add capability-based health, synthetic checks verifying recording playback, backlog-age alerts, and buffer-capacity tracking. Dashboards must clearly show the scope of mandatory-recording sessions and impact severity when the recorder degrades.

## 13. Periodic health checks beyond continuous monitoring

Not every capability suits per-minute polling. A PAM health program should layer cadences:

| Check cadence | Representative content | Results to retain |
|---|---|---|
| Continuous | Requests, errors, resources, heartbeats, backlogs | Time series and alerts |
| Short schedule | Granting, session-open, and revocation canaries | Per-hop results and coverage |
| Post-change | Policies, connectors, TLS, storage, deployments | Test evidence across change scope |
| Periodic recovery | Controlled failovers and restores | Recovery time, recovered data, and discrepancies |
| Operational review | SLOs, noisy alerts, blind spots, capacity | Improvement actions with owners |

A backup job reporting success does not prove the vault and metadata can restore. Restore drills must verify data, key usability, dependencies, and system operability per approved plans.

Failover tests need clear scope and stop criteria. Never run disruptive tests on production systems merely because a monitoring checklist says "verify HA".

## 14. Minimal operations dashboard

A useful dashboard should answer these questions without manually stitching multiple screens:

1. Which capabilities are Healthy, Degraded, Unavailable, or Unknown?
2. Which regions' users and workloads are affected?
3. Are session opening, credential issuance, rotation, and JIT revocation meeting targets?
4. Are audits and recordings complete, fresh enough, and retrievable?
5. How much redundancy and capacity remain?
6. Which dependencies are failing and which changes relate?
7. When was the displayed data observed?

Avoid a single global green/red indicator. Organize screens by capability, then region and component. On the same screen, show update timestamp, measurement window, sample count, and runbook links.

PAM operations dashboards can expose sensitive infrastructure details. View permissions and data masking must accompany telemetry design; never expose topology or privileged account lists on public displays.

## 15. Common design mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Monitoring CPU/RAM only | Misses policy and business-flow bugs | Add capability SLIs and canaries |
| HTTP 200 as sole health condition | Login page green yet PAM unusable | Verify functions and end-to-end outcomes |
| Liveness calls all dependencies | Cascading restarts on dependency failure | Separate liveness, readiness, and dependency checks |
| Converting lost data to zero | Loss of visibility mistaken for zero errors | Display Unknown and alert on missing data |
| Averaging all regions into one ratio | Hides small yet critical failing domains | Segment by serving domain |
| Overly privileged canaries | Turns monitor into dangerous privileged account | Use least privilege and dedicated test resources |
| Confirming only audit send | Misses data loss downstream of sending | Track receipt, lag, and proper reconciliation |
| Ignoring JIT revocation | Privileges persist past expiration despite fast issuance | Measure and confirm privilege lifecycle |
| Alerts lacking owners | Detected yet nobody handles them | Attach owner, impact severity, and runbook |
| Manually bypassing controls on PAM failure | Creates uncontrolled access paths | Use approved recovery mechanisms |

An important distinction is separating "detecting anomalous user activity" from "detecting PAM failing to enforce controls". Both monitoring types may share data, yet goals and responses differ.

## 16. Self-check exercises

### Exercise 1: Build a health matrix

A system uses an external IdP, a vault, two brokers, three connectors, and a recording store. Create a matrix for three capabilities: issuing credentials via API, opening recorded sessions, and JIT revocation.

For each capability, list:

- Mandatory dependencies.
- Internal check signals.
- End-to-end checks.
- Stale-data threshold to transition to Unknown.
- Behavior when dependencies fail.
- Accountable owner.

A sound answer must distinguish the credential-issuance flow from the broker flow and include signals confirming the end of the privilege lifecycle. Do not assume all capabilities share the exact same dependency set.

### Exercise 2: Evaluate missing-data alerts

A canary sends no results for ten minutes. The dashboard still displays the last successful run in green. Describe the flaw and propose a fix.

Direction: separate latest check outcome from outcome age, add Unknown status when overdue, monitor run schedules, and monitor telemetry delivery paths. Increasing PAM timeouts alone cannot fix this bug.

### Exercise 3: Choose handling when vault is healthy yet JIT revocation fails

The entitlement API meets its SLO, yet five expired privileges lack revocation confirmation. Should the service report completely healthy?

No. Issuance capability may be healthy while revocation control is degraded. Identify which privileges remain active on targets, their sensitivity, and approved handling mechanisms. Never extend privileges by default just to make overdue metrics disappear.

### Exercise 4: Design recovery criteria

After fixing storage, the recorder endpoint reports healthy. List the evidence needed before closing the recording incident.

A complete plan includes representative write and read-back checks, retrievable canary recordings, accurate audit links, controlled backlogs, identified missing-recording scope, and no un-assigned residual impacts.

## 17. Takeaways

PAM health must be measured by the ability to execute the full privileged access lifecycle: authentication, policy decision, privilege issuance, usage, evidence storage, and revocation. Running processes are only a baseline signal.

Combine lightweight health probes, capability-based telemetry, bounded synthetic transactions, and periodic recovery drills. Always show blast radius and data freshness. When PAM degrades, operational actions must preserve controls and evidence per defined policy.
