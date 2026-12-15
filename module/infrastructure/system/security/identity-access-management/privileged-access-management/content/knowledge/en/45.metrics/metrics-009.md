# Time to revoke in privileged access management

## 1. Meaning of the metric

In Privileged Access Management (PAM), granting privileges to the right person at the right time solves only half the problem. Administrative privileges must also lose effectiveness on time: when staff leave the organization, vendors finish their support window, JIT grants expire, or incident responders require locking down access capability.

**Time to revoke (TTR)** is the elapsed time from a clearly defined revocation trigger timestamp to the timestamp confirming that access capability within the requested scope has lost effectiveness. This metric measures the access control outcome, not merely how fast status updates on the PAM UI.

For example, after an account is disabled:

- An already-open SSH session may remain active.
- A checked-out password may still be accepted by the host.
- An already-issued access token may remain valid.
- A direct access path may bypass the PAM proxy.
- Residual entitlements may allow requesting privileges again.

Therefore, the event "revocation command sent" does not by itself prove the revocation obligation is complete.

This lesson helps learners define measurement timestamps, establish completion criteria, compute metrics per request and per group, handle incomplete cases, and pinpoint causes of delay. The schemas and time targets below are illustrative design examples, not requirements of a specific product or universal compliance thresholds.

## 2. Defining scope before measuring

### 2.1. One revocation request is one business unit

Each request requires a stable identifier, such as `revocation_request_id`, linking the trigger event, execution attempts, verification outcomes, and evidence.

Do not create a new business request on every retry. If a request must call a connector five times, it remains a single revocation obligation with the same starting timestamp.

Scope must answer the following questions:

| Component | Question | Example in PAM |
|---|---|---|
| Principal | Which human or workload loses privilege? | On-call engineer, vendor, pipeline identity |
| Privilege | Which capability must be eliminated? | Server admin, privileged command execution, secret reading |
| Resource | Where are privileges revoked? | Production server cluster, databases, infrastructure APIs |
| Access paths | What ways exist to use the privilege? | Proxy, direct access, SSH keys, API tokens |
| Live artifacts | What sessions or materials were already issued? | SSH/RDP sessions, password checkouts, tokens |
| Reason | Why is revocation required? | JIT expiry, shift end, offboarding, incident response |
| Re-issuance ability | Can the principal still request new privileges? | Grant expiry may allow re-request; offboarding must block eligibility too |

Ending a JIT grant and revoking all privileges of a departing employee have different scopes. Do not apply the same completion criteria to both.

### 2.2. Separating privilege layers requiring action

A request may involve five layers:

1. **Eligibility:** identity, groups, roles, policies, or ability to request privileges.
2. **Current grants:** JIT grants, temporary memberships, or specific entitlements.
3. **New access creation:** logins, secret retrieval, token exchange, session opening.
4. **Active access:** privileged sessions, database connections, privileged processes.
5. **Issued materials:** passwords, SSH keys, certificates, access tokens, or refresh tokens.

Not every request covers all five layers. However, every layer inside scope must have its own completion criteria and evidence. Do not arbitrarily exclude a layer from scope merely because a connector does not yet support handling it.

Revoking privileges also does not erase data already copied and does not automatically undo prior administrative actions. Those belong to subsequent response and recovery steps.

## 3. Choosing start and end timestamps

### 3.1. Timeline milestones

Record the following sequence of timestamps:

~~~text
t_trigger -> t_received -> t_started -> t_last_action -> t_confirmed
   |              |             |              |               |
Obligation     Event        Execution       Final         Sufficient
takes effect  received       started        action       completion evidence
~~~

Where:

- **t_trigger:** timestamp when the revocation obligation takes effect per policy.
- **t_received:** timestamp when the orchestrator receives the event.
- **t_started:** timestamp when the first execution action begins.
- **t_last_action:** timestamp when the final in-scope revocation action reports success.
- **t_confirmed:** timestamp when sufficient evidence confirming completion criteria is collected.

A conservative, traceable measurement:

~~~text
TTR_confirmed = t_confirmed - t_trigger
~~~

If the system has trustworthy evidence of when privilege actually lost effectiveness, also record `t_effective`:

~~~text
TTR_effective = t_effective - t_trigger
Verification_delay = t_confirmed - t_effective
~~~

Do not set `t_effective` to command-dispatch time just to get faster numbers. A successful HTTP response may indicate only that the request was accepted or configuration updated in one place.

If checking only periodically, the loss-of-effectiveness time is typically known only to lie after the last successful check and no later than the failed/denied verification check. In that case, publish the observation interval or use the verification timestamp as a conservative upper bound.

### 3.2. Starting timestamp by trigger reason

| Scenario | Appropriate starting timestamp | Common distortion |
|---|---|---|
| Offboarding | Timestamp when privilege termination takes effect per approved process | Taking when the PAM team reads the ticket |
| Support window end | Timestamp when the access window ends | Taking when a batch job runs the next day |
| JIT grant expiry | Timestamp when the grant is supposed to expire | Taking when a cleanup job discovers the grant |
| Early revocation | Timestamp when the valid request takes effect | Taking when the connector becomes available |
| Incident response | Timestamp when revocation command or policy is triggered | Replacing with detection time without renaming the metric |

In incident response, distinguish these timestamps:

~~~text
A = detection time
B = revocation decision effective time
C = full revocation confirmation time

Detection-to-decision             = B - A
Time to revoke                    = C - B
Detection-to-confirmed-revocation = C - A
~~~

All three measurements are useful, but answer different questions. Do not mix requests using different starting timestamps into one percentile and compare them as if equivalent.

### 3.3. Event transmission delay still belongs in the end-to-end metric

Suppose an obligation takes effect at 08:15, the orchestrator receives it at 08:18, and verification finishes at 08:27:

~~~text
End-to-end TTR = 08:27 - 08:15 = 12 minutes
Receipt-to-confirmation = 08:27 - 08:18 = 9 minutes
Ingestion delay = 08:18 - 08:15 = 3 minutes
~~~

The 9-minute metric helps evaluate the orchestrator after receiving the event. It does not replace the 12-minute end-to-end metric because the principal could continue using privileges while the event had not yet reached PAM.

## 4. "Revocation complete" criteria in PAM

### 4.1. Verifying the right object type

| Object | Common action | Condition to verify |
|---|---|---|
| Admin role or group | Remove membership, disable grant | Privilege source updated and enforcement points no longer permit actions under old rights |
| Secret retrieval privilege | Block checkout or vault read permissions | Principal cannot fetch or re-issue secrets across in-scope paths |
| Checked-out password | Rotate password on target system | Old password is no longer accepted |
| SSH public key | Remove or disable key at authentication points | Required nodes no longer accept old key |
| Certificate | Apply supported revocation mechanism or await expiry if policy permits | Enforcement points actually enforce that mechanism or lifetime expired |
| Token | Block new issuance, handle access/refresh tokens per actual mechanics | Old tokens no longer grant in-scope access |
| Privileged session | Terminate session or isolate activity capability per playbook | Session can no longer perform revoked actions |
| Service identity | Revoke grants, switch credentials, or stop workload per plan | Old credential invalid, valid workload switched or cleanly stopped |

Deleting a secret in the vault does not automatically invalidate a previously retrieved copy at the target system. Conversely, changing a password at the target system does not necessarily terminate an already-authenticated connection.

For tokens, do not assume every format supports instant revocation. An access token verified independently by a service may continue to be accepted until expiry if the enforcement point lacks a suitable blocking mechanism. Revoking refresh tokens addresses only part of the scope in that scenario.

### 4.2. The slowest path determines completion time

Let `P` be the set of access paths required to be revoked. If every path has valid verification:

~~~text
t_confirmed(request) = max(t_confirmed(p)), for all p in P
TTR(request) = t_confirmed(request) - t_trigger
~~~

An unverified path must not enter `max` with value 0 and must not be silently dropped from the set.

If new logins are blocked after two minutes but a direct session remains usable after ten minutes, TTR for the full request is not two minutes.

Saying "3/4 paths done" is progress information. It does not mean the request is 75% done in terms of risk: the remaining path may be the most dangerous one.

### 4.3. Emergency containment vs. durable revocation

During an incident, operations may isolate a workload or block network paths before finishing entitlement revocation at the source.

Distinguish between:

- **Containment confirmed:** in-scope actions are blocked by a verified isolation measure.
- **Durable revocation confirmed:** source entitlements, credentials, and re-issuance paths are remediated to meet long-term requirements.

If policy accepts containment as the endpoint for an emergency metric, give it a distinct name and definition. Removing isolation while source privileges remain intact can cause access capability to reappear.

Do not assume revocation completes only when every system is healthy. An alternative blocking control can be valid if it covers the right scope and is policy-accepted; yet evidence and durable cleanup obligations must still be recorded explicitly.

## 5. Data and evidence for measurement

### 5.1. Illustrative event

~~~json
{
  "revocation_request_id": "rvk-example-027",
  "event_id": "evt-example-071",
  "event_type": "PATH_REVOCATION_CONFIRMED",
  "subject_id": "vendor-example-17",
  "subject_type": "HUMAN",
  "reason": "CONTRACT_END",
  "scope_version": 1,
  "target_id": "production-admin-zone",
  "path_id": "direct-ssh",
  "trigger_at": "2026-11-27T08:15:00+07:00",
  "occurred_at": "2026-11-27T08:27:00+07:00",
  "observed_at": "2026-11-27T08:27:03+07:00",
  "outcome": "CONFIRMED",
  "verification_method": "CONTROL_STATE_AND_AUTHORIZATION_CHECK",
  "evidence_ref": "evidence-example-027",
  "policy_version": "revocation-example-v3"
}
~~~

This is a learning schema. A production system may name fields differently while keeping their meanings clear:

- `occurred_at`: timestamp the source confirms the event occurred.
- `observed_at`: timestamp the collector observed the event.
- `scope_version`: version of the resource and path set used for conclusions.
- `evidence_ref`: reference to access-controlled evidence.
- `policy_version`: timing rules, completion criteria, and targets active at that time.

Do not log passwords, private keys, or tokens as evidence. Use reference identifiers and protected evidence stores.

### 5.2. Summary record for one request

~~~text
request_id
trigger_at
received_at
started_at
scope_version
required_path_count
confirmed_path_count
status
confirmed_at
objective_seconds
reason
risk_tier
subject_type
verification_state
last_error_category
~~~

Aggregate statuses may include:

| Status | Meaning |
|---|---|
| `PENDING` | Not yet started or no results yet |
| `IN_PROGRESS` | Processing access paths |
| `PARTIAL` | Partially verified, mandatory conditions still unmet |
| `CONFIRMED` | Sufficient evidence for all mandatory conditions |
| `FAILED` | Action failed, requiring follow-up |
| `UNKNOWN` | Insufficient data or unable to conclude |
| `CANCELLED` | Request validly canceled with justification and audit trail |

`FAILED` and `UNKNOWN` do not make the revocation obligation vanish. If privileges still must be revoked, obligation age keeps climbing until an outcome or valid handling decision occurs.

`CANCELLED` is not a successful revocation outcome. Report cancellation counts and reasons separately to avoid using this status to remove slow cases from statistics.

### 5.3. Time data quality

Synchronize clocks and use timestamps with time zones or unified UTC. If `confirmed_at` is earlier than `trigger_at`, flag a data error; do not take absolute values and do not clamp to 0.

Handle these cases:

- Duplicate events: deduplicate by `event_id` or equivalent key.
- Retries: each try gets an `attempt_id` while retaining the same `request_id` and `trigger_at`.
- Late-arriving events: retain both occurrence and receipt timestamps, revising reports per published policy.
- Out-of-order events: aggregate by content and valid milestones, not merely arrival order.
- Scope changes: record version and reason; discovering extra mandatory paths must trigger re-evaluation of conclusions.
- Lost data: represent as missing evidence, never treat gaps as success.

Monotonic clocks help measure local durations inside one process. Cross-system measurement still requires sourced timestamps with controlled synchronization quality.

## 6. Computing at request level and group level

### 6.1. Decomposition to diagnose delays

Time segments supporting diagnosis:

~~~text
Ingestion_delay   = received_at - trigger_at
Queue_delay       = started_at - received_at
Execution_span    = last_action_at - started_at
Verification_span = confirmed_at - last_action_at
~~~

If execution and verification overlap or run in parallel, this only splits by chosen milestones. To locate bottlenecks, inspect per-branch timelines. Do not sum durations of parallel branches into end-to-end duration.

For example, two connectors running concurrently for four minutes do not yield an eight-minute TTR. Completion time depends on the slowest finishing branch and subsequent verification time.

### 6.2. Mean, median, and percentiles

For verified-complete cases, examine together:

- Median: typical duration.
- p95 or p99: tail of the distribution.
- Maximum: slowest completed case.
- Case count: statistical representativeness.

Suppose 20 cases completed: 18 took two minutes, one took 20 minutes, and one took 40 minutes.

~~~text
Mean   = (18 × 2 + 20 + 40) / 20 = 4.8 minutes
Median = 2 minutes
p95    = 20 minutes, using nearest-rank
Max    = 40 minutes
~~~

Using nearest-rank, the p95 position in ascending order is `ceil(0.95 × 20) = 19`. Different tools may use different interpolation methods; standardize the method before comparing dashboards.

The 4.8-minute mean conceals the two slow cases. Even p95 fails to reflect incomplete cases if the dataset includes only closed requests.

Do not average per-group p95s to create a system-wide p95. Aggregate underlying observations appropriately or merge histograms using a consistent method.

### 6.3. Incomplete cases have no completed TTR

Suppose besides those 20 cases, one request remains unverified after 90 minutes.

Do not record this request's TTR as 0. Also do not conclude "all requests are revoked in at most 40 minutes," since 40 minutes is only the maximum of completed cases.

At reporting time:

~~~text
open_age      = report_time - trigger_at = 90 minutes
Completed TTR = undetermined
~~~

`open_age` measures how long the obligation has remained unconfirmed. It does not prove privilege stayed active throughout that entire span: enforcement points may have blocked access while telemetry broke. Both unrevoked privileges and unverified status require resolution, with distinct root causes.

In time-to-event analysis, this is a right-censored observation. For basic operational dashboards, explicitly label "percentiles over completed cases," accompanied by open case count, max open age, and evidence completeness. Do not assign fabricated completion durations to unknown data.

### 6.4. Target attainment rate requires a clear denominator

Suppose each request has target `S` seconds. At reporting timestamp `R`:

~~~text
Eligible = requests in cohort with trigger_at + S <= R

On_time  = requests in Eligible with valid verification
           and confirmed_at <= trigger_at + S

On_time_rate = count(On_time) / count(Eligible)
~~~

Open, failed, or evidence-missing cases past deadline stay in the denominator unless covered by a published, valid exclusion rule reported separately.

Requests not yet past deadline are marked "within target window"; do not treat them as succeeded or late. If `Eligible` is empty, display `N/A` instead of 100%.

Example with 100 requests past deadline:

| Outcome | Cases | Counted on time? |
|---|---:|---|
| Verified before or at deadline | 92 | Yes |
| Completed after deadline | 4 | No |
| Still open past deadline | 3 | No |
| Undetermined outcome due to missing telemetry | 1 | No |

The on-time rate is `92/100 = 92%`. You may publish percentiles on the 96 closed cases, but do not use that subset to drop the four inconclusive/open cases from the on-time rate.

### 6.5. Choosing the right cohort

Two views serve different purposes:

- **By obligation origination time:** which requests began in a window, and how were they handled by cutoff.
- **By completion time:** which requests closed in a window, and how long processing took.

Completion-time reporting shows throughput but can miss backlogs. Origination-time reporting surfaces pending obligations, provided cutoff time and handling of requests not yet due are noted.

Slice by risk tier, human/workload, incident/routine, and resource type. A high-volume group of simple actions can mask a small group containing highly sensitive administrative rights.

## 7. End-to-end example: revoking vendor access

A vendor finishes a production support window at 08:15. Scope covers PAM grants, new session creation, existing SSH sessions, and direct-access SSH keys on relevant servers.

| Time | Event | What can be concluded |
|---|---|---|
| 08:15 | Support window ends | Revocation obligation begins |
| 08:16 | Orchestrator receives event | Event delivery took one minute |
| 08:17 | Grant disabled; verified new proxy sessions fail | New proxy session path blocked |
| 08:20 | Active SSH proxy session closed, confirmed | Proxy session layer complete |
| 08:25 | Old key removed from in-scope hosts | Configuration changes finished |
| 08:27 | Enforcement point state and old-key rejection verified | All mandatory paths verified |

Results:

~~~text
TTR_confirmed = 08:27 - 08:15 = 12 minutes
Ingestion delay = 1 minute
New proxy session blocked = 2 minutes from trigger
Handling from receipt to full verification = 11 minutes
~~~

If using only the "grant revoked" event at 08:17, the dashboard would report two minutes and miss the direct SSH path.

Suppose the illustrative target is 10 minutes; the request missed target by two minutes. Examine key-removal and verification speed rather than shifting the start timestamp to 08:17 to make the result pass.

### 7.1. When one host cannot be verified

If one server loses connectivity, the request lacks sufficient full-scope completion evidence. A timeout from a check command does not prove the old key is rejected.

If a verified isolation measure covers that server, record containment per policy. The obligation to remove the key and verify before returning the machine to service must still remain.

### 7.2. When an uninventoried resource is discovered

If after closing a request another server is found still accepting the old key:

1. Add the resource and evidence into scope per procedure.
2. Re-evaluate completion conclusions, reopening or creating a linked obligation per policy.
3. Revise reports and retain history of prior conclusions.
4. Remediate the root cause of missing inventory.

Do not erase old audit trails and do not keep a "full scope satisfied" conclusion once contrary evidence exists.

## 8. Setting targets by risk and execution capability

No single TTR number fits all identities and resources.

When choosing targets, consider privilege level, sensitivity, revocation reason, principal type, open sessions, issued credentials, enforcement-point capabilities, and verification time.

An illustrative target table:

| Group | Outcome to track | Example target |
|---|---|---|
| Incident on critical system | Block in-scope actions via verified emergency measures | Containment within 5 minutes |
| Scheduled admin offboarding | Revoke all entitlements, sessions, and issued materials | Verified revocation within 15 minutes |
| Routine JIT expiration | Grant expires and sessions handled per policy | Within published allowed lag |
| Workload credential rollover | Old credential invalid, workload switched or cleanly stopped | Separate target per cutover workflow |

These numbers are not compliance standards. Pilot measurements are needed to understand actual capability, gaps, and improvement costs.

### 8.1. Pre-staging for known deadlines

For scheduled offboarding, teams can inventory privileges, list sessions, check connectors, and prepare plans prior to effective time. Actual privilege removal still occurs on the approved schedule.

TTR is measured from when the obligation takes effect. Preparation activities are tracked separately; do not shift the starting timestamp earlier or later to hit a desired number.

### 8.2. Technical limits must appear in reports

If access tokens live up to 60 minutes and enforcement points lack a suitable revocation check, a five-minute target for full access removal has a design gap.

Improvement paths may include shortening token lifetimes, adding enforcement-supported state checks, or applying playbook isolation controls. Assess operational impact and test chosen mechanisms.

Blocking new token issuance after one minute does not prove old tokens lost access capability. Do not relabel one action's metric as the result of the entire request.

### 8.3. Exceptions must leave an audit trail

An operational exception requires scope, justification, authorized approver, expiration, and compensating controls. Report excepted cases and their target impact separately.

Do not silently narrow the denominator or raise targets retroactively after a request runs late.

## 9. Improving by root cause of delay

### 9.1. Slow event delivery

Symptom: `received_at` lags far behind `trigger_at` while subsequent steps run fast.

Improvements:

- Integrate HR systems, vendor schedules, and JIT management with the orchestrator.
- Monitor dropped events, dead-letter queues, and late messages.
- Run periodic reconciliation to catch obligations missing from queues.
- Pre-stage for known deadlines.

Do not omit time prior to PAM receiving the event from end-to-end metrics merely because the source belongs to another team.

### 9.2. Delays in queues and decisions

Symptom: event received but actions have not started.

Separate actions auto-authorized by policy from those requiring human approval. Emergency workflows may use predefined, audited fast-track decision routes.

Monitor queue capacity, priority, and accountable owners. A critical administrative revocation must not get stuck behind routine tasks merely due to strict FIFO ordering.

### 9.3. Slow execution

Symptom: frequent retries, batch-only resource updates, unclosed sessions, or workloads not switching credentials.

Improvements:

- Design idempotent actions for safe retries.
- Execute independent branches in parallel where mechanisms allow.
- Set timeouts, error classification, backoff, and human escalation when needed.
- Inventory direct paths, local admins, and out-of-vault credentials.
- Use JIT/JEA to shrink persistent privileges and revocation blast radius.
- For workloads, prepare credential rollover capability and watch for old-material usage.

JIT expiration does not by itself prove every session lost effectiveness. JEA restricts allowable actions, but does not replace grant and revocation lifecycles.

For service credentials, separate two outcomes: eliminating use of old credentials and keeping valid workloads running with new credentials. If processes permit a credential overlap window, the time old credentials remain accepted must be reflected appropriately in metrics.

### 9.4. Slow verification

Symptom: actions report success early, yet gathering sufficient evidence takes a long time.

Improvements:

- Specify required evidence per access-path type.
- Collect enforcement-point state and session state.
- Tune check frequency to risk and load limits.
- Maintain independent verification options when primary telemetry fails.
- Protect accounts, channels, and data used for verification.

An API call failing due to network issues does not prove privileges were revoked. A probe using a sample account also does not prove the real identity's privileges ended without evidence of equivalent configuration and scope.

Do not arbitrarily replay real credentials against production systems. Choose defined verification methods using the least sensitive data sufficient to conclude.

## 10. Illustrative state aggregation logic

The algorithm below describes evidence aggregation, not a product API:

~~~text
on_event(event):
    validate_schema_and_time(event)

    if event was already processed:
        return

    request = find_request(event.revocation_request_id)
    append_event_and_evidence(request, event)

    if required scope changes:
        record_new_scope_version(request)
        re_evaluate_previous_completion(request)

    for each required path in current scope:
        derive_verified_state(path)

        if evidence is missing or contradictory:
            mark_path_as_unconfirmed(path)

    if every required condition is verified:
        request.status = CONFIRMED
        request.confirmed_at = latest_required_confirmation_time()
        request.ttr = request.confirmed_at - request.trigger_at
    else:
        preserve_any_previous_completion_in_history()
        request.confirmed_at = absent
        request.ttr = absent
        request.open_age = report_time - request.trigger_at
        request.status = derive_incomplete_status()

    publish_aggregate_without_secrets(request)
~~~

A real system must retain history, handle late-arriving events, and issue revisions for published reports. Do not silently erase prior conclusions when a request reopens.

Completion criteria should not simply be "connectors returning success equals connectors called." That misses uncalled connectors, paths missing from inventory, and the gap between config updates and runtime enforcement.

## 11. Dashboards and alerting

Dashboards must answer three questions: how fast, which obligations remain incomplete, and whether sufficient evidence exists to trust results.

| Group | Suggested metrics | Purpose |
|---|---|---|
| Completed cases | Median, p95, max, case count | View time distribution |
| Target attainment | On-time rate over cohort past deadline | Keep open and failed cases in view |
| Backlog | Open cases, overdue cases, max open age | Spot obligations needing action |
| Verification quality | Cases lacking evidence, unknown paths | Assess reliability |
| Bottlenecks | Ingestion, queue, connector, session, token, verification | Select improvement actions |
| Segmentation | Risk tier, human/workload, routine/incident | Prevent masking high-risk cohorts |

An alert might contain:

~~~text
Request: rvk-example-027
Group: production administration
Trigger time: 08:15
Deadline: 08:25
Status: PARTIAL
Verified: 3/4 mandatory paths
Missing: direct-ssh at one enforcement point
Latest error: missing target state confirmation
Assignee: resource operations team
Evidence ref: evidence-example-027
~~~

Include an accountable owner, escalation path, and next action. A "p95 increased" alert does not replace alerting on an overdue critical administrative revocation.

Do not put high-cardinality request IDs, session IDs, or individual identities into every metric label. Use necessary aggregate dimensions for metrics; keep detailed lookup records in an access-controlled event store.

## 12. Common measurement errors

| Error | Why wrong | Remediation |
|---|---|---|
| Stopping at API acceptance timestamp | Does not prove runtime effect | Separate command accepted and revocation confirmed |
| Checking only new logins | Old sessions may keep running | Cover sessions within scope |
| Blocking only the vault | Checked-out credentials may remain usable | Check at target systems |
| Resetting start timestamp on retry | Masks total open duration | Retain original request, track attempts separately |
| Dropping open and failed cases | Biases toward successful cases | Report backlog and full denominator |
| Treating timeout as access denied | Confuses connectivity error with lost privilege | Verify actual cause |
| Shrinking scope on hard-to-reach machines | Original obligation remains unmet | Version scope and report exceptions |
| Averaging per-group p95s | Does not yield overall p95 | Pool observations or merge histograms properly |
| Treating low TTR as complete PAM health | Does not prove complete inventory or detection | Read alongside coverage, least privilege, and detection quality |

TTR must be read alongside inventory completeness. Very fast revocation over a subset covering only partial resources does not prove all access paths are safe.

## 13. Practice exercises

### Exercise 1: Computing from the slowest path

A request takes effect at 14:00 and is received at 14:01. PAM grant disablement is verified at 14:02, database session termination at 14:04, and old credential rejection at 14:09.

**Question:** What are the end-to-end TTR and time from receipt?

**Solution hint:** End-to-end TTR is nine minutes; from receipt to full verification is eight minutes. Do not use grant disablement timestamp to close the whole request because two other conditions were incomplete.

### Exercise 2: Missing one server

There are 10 servers in scope. Nine verified the old key is rejected. The tenth server lost connectivity and the admin check timed out.

**Question:** Can this be marked `CONFIRMED`?

**Solution hint:** Insufficient evidence. A timeout does not prove the key is rejected. Keep status incomplete, identify the path lacking evidence, and apply valid verification or isolation measures. Do not shrink scope to nine machines just to close the request.

### Exercise 3: Denominator of on-time rate

50 requests have passed deadline: 43 on time, four completed late, two open, and one missing telemetry.

**Question:** What is the on-time rate?

**Solution hint:** `43/50 = 86%`. The two open cases and one missing-telemetry case remain in the denominator. Percentiles across the 47 closed cases are a separate report and must be labeled clearly.

### Exercise 4: Still-valid tokens

Access tokens have 30 minutes remaining; the enforcement point lacks a mechanism to block that token. PAM blocks new token issuance after one minute. The target for full access removal is five minutes.

**Question:** Can a one-minute TTR be reported?

**Solution hint:** No. Only preventing new issuance succeeded. Address old-token usability via enforcement controls or accepted containment, and verify remaining paths. If unmet, report the gap against the target.

### Exercise 5: Reading a report with a pretty percentile

A dashboard reports p95 of two minutes across 200 completed requests. In the same cohort, 12 requests are overdue and unverified, including two on critical systems.

**Question:** Can we conclude the process performs well solely from p95?

**Solution hint:** Not yet. Inspect the denominator, ages of open cases, risk tiers, and evidence quality. The p95 of completed cases does not represent pending obligations.

## 14. Operational principles to preserve

A Time to revoke figure is trustworthy only when answering four things: where it starts, which access capabilities it covers, what evidence closes it, and where incomplete cases appear in the report.

In PAM, revoking entitlements, blocking new issuance, terminating sessions, and invalidating credentials are related yet do not substitute for one another. Measure each stage to locate delays; use full-scope completion criteria to confirm the obligation is satisfied.

Combining TTR with entitlement inventories, least privilege, JIT/JEA, vaulting, credential rotation, and session monitoring helps organizations reduce how long special privileges persist beyond need while supplying evidence for audits and incident response.
