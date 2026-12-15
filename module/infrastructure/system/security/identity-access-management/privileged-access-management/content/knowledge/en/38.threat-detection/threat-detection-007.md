# Abuse of service account — Detecting service account abuse in PAM

## 1. Lesson objectives

Service accounts are created so applications, automated jobs, or workloads can access resources without human login on every execution. When such an account holds administrative privileges, keeps long-lived credentials, or is shared across multiple systems, abuse can simultaneously impact data, infrastructure, and recoverability.

In the Threat detection chapter of Privileged Access Management (PAM), this lesson aims to help learners:

- Distinguish legitimate service activity from misuse, credential exposure, or out-of-scope privilege usage.
- Build detection context grounded in owner, workload, access path, session, and resource.
- Correlate signals from PAM, authentication systems, hosts, applications, and data platforms.
- Design conditional detection rules, exception handling, and data-quality checks.
- Investigate, contain, and restore access while accounting for operational service dependencies.

PAM supports privilege inventory, vaulting, credential rotation, JIT/JEA, and evidence logging. However, checking vault logs or login counts alone is insufficient to conclude a service account is being abused.

## 2. Understanding the monitored subject

### 2.1. What is a service account?

In this lesson, "service account" refers to an identity assigned to software, background tasks, or automation pipelines. Depending on the environment, this may be an OS account, database account, application identity, workload identity, or API-calling principal.

Not every service account holds special privileges. PAM scope prioritizes accounts that can administer resources, read sensitive data, grant further permissions, retrieve secrets, or control critical components. Lower-privilege accounts still merit monitoring when they can serve as the starting point of an access chain.

Examples:

| Identity | Approved duty | Risks to watch |
|---|---|---|
| `svc-billing-export` | Read aggregated data and export scheduled reports | Reading detailed tables out of scope, exporting data to unfamiliar targets |
| `svc-deploy-prod` | Deploy releases from managed runners | Running from personal workstations, unscheduled permission or secret edits |
| `svc-backup-db` | Back up databases to designated storage | Using backup rights to extract non-task data or alter retention policies |
| `workload-reconcile` | Call internal APIs via workload identity | Token used from another workload or accessing management APIs |

A `svc-` prefix is merely a naming convention. Do not rely on naming as the sole basis for classifying identities. Maintain an inventory with owners and telemetry cross-checks showing where accounts are actually used.

### 2.2. Distinguishing identity, credential, session, and execution place

These four concepts prevent misinterpretation:

- **Identity:** the entity granted permissions and recorded as performing actions.
- **Credential:** the proof of identity, such as a password, key, certificate, or token.
- **Session:** an established access context; session lifetime may differ from credential lifetime.
- **Execution place:** the host, container, runner, or workload actually exercising the privilege.

A credential can be checked out from a vault properly and then used outside the approved execution place. Conversely, a workload using federated identity or short-lived credentials may not produce a checkout event in a traditional vault.

Therefore, no vault event does not automatically mean unauthorized access. Nor does a vault event prove every subsequent action is legitimate.

### 2.3. Common abuse patterns

Abuse covers both external credential theft and authorized insiders using accounts improperly:

1. Humans using a service account for interactive logins to obscure individual accountability.
2. Credentials used from an unauthorized host or workload.
3. A compromised application abusing its own valid identity to reach other resources.
4. A modified pipeline executing administrative actions beyond deployment objectives.
5. Shared accounts leveraged to bypass approval, JIT, or JEA controls.
6. Credentials of a decommissioned service continuing to see use.
7. A valid account creating additional permissions, credentials, or access paths without approved changes.

What needs detection is deviation from defined purpose—not just login failures.

## 3. Building an authorized behavioral profile

### 3.1. Every account needs a usage contract

Before setting alert thresholds, answer: who or what uses this account, from where, for what purpose, on which resources, and under what conditions?

A minimal profile can cover:

| Information group | Details to manage | Value for detection |
|---|---|---|
| Accountability | Application owner, operations team, delegate | Provides a contact to confirm intended usage |
| Stable identity | Principal ID, domain or tenant, display name | Prevents merging distinct accounts sharing a name |
| Allowed sources | Workload ID, runner group, hosts, networks, and zones | Detects usage from unfamiliar sources |
| Access path | PAM broker, vault, workload identity, approved connections | Identifies bypassed control paths |
| Privileges | Roles, groups, resources, and granted actions | Compares effective privileges against actual need |
| Operating rhythm | Run schedule, time zone, retries, permitted manual runs | Reduces false alarms from operational schedules |
| Dependencies | Applications, connection pools, jobs, secrets, and consumers | Assesses impact when isolating or rotating |
| Lifecycle | Provisioning date, review date, active or retired status | Spots orphaned or retired accounts still active |
| Exceptions | Scope, approver, reason, expiration | Prevents temporary exceptions from becoming permanent blind spots |

The "allowed" catalog must be change-managed. Learning baselines purely from all previously observed behavior risks treating pre-existing bad behavior as normal.

### 3.2. Condensed profile example

This is an illustrative configuration, not a mandatory schema for any product:

```yaml
principal_id: principal-billing-export-01
display_name: svc-billing-export
identity_type: service_account
owner_team: billing-platform
purpose: export_daily_aggregated_report
allowed_workloads:
  - billing-report-job
allowed_source_assets:
  - runner-report-01
allowed_targets:
  - billing-reporting-db
allowed_actions:
  - read_approved_reporting_views
  - write_approved_report_bucket
interactive_login_allowed: false
credential_path: managed_vault_injection
timezone: Asia/Ho_Chi_Minh
schedule:
  start: "01:00"
  end: "02:00"
exceptions_require_expiry: true
```

This profile does not mean every run outside 01:00–02:00 is an attack. A catch-up run may be valid, provided it ties to a change request, approver, and specific scope.

Where infrastructure autoscales, static host lists go stale quickly. Combine workload IDs, deployment attributes, and reliable inventory sources. Source IP is only one context piece since many machines share NAT, proxies, or brokers.

## 4. Collecting and linking evidence

### 4.1. Complementary log sources

| Source | Useful data | Limitations to understand |
|---|---|---|
| PAM and vault | Which human or workload requested secrets, approvals, broker sessions, rotations | Not every credential model uses checkouts |
| Authentication system | Principal, auth result, source, logon type or token | Successful auth does not reveal business actions |
| Hosts and workloads | Processes, process trees, host/container, interactive sessions | Requires proper collection config; full commands not always present |
| Applications and databases | APIs, queries, data objects, actions, and results | Shared app accounts can obscure the initiator |
| Control plane | Role assignments, policy edits, credential creation, config changes | Must distinguish requester from executing principal |
| Pipelines and schedulers | Run ID, commit or release, runner, triggerer | A successful run does not prove every step inside was safe |
| Inventory and changes | Owner, environment, resources, maintenance, exceptions | Stale data produces false positives or misses |

An investigation chain can follow this flow:

```text
Change request or job schedule
            ↓
Authorized run / workload
            ↓
Credential retrieval or identity acquisition
            ↓
Authentication and session establishment
            ↓
Resource actions
            ↓
Outcome, affected data, and evidence
```

This flow helps ask targeted questions at each link. Not every environment emits enough events to stitch the full chain; when links are missing, explicitly document what went unobserved.

### 4.2. Normalizing required fields

A record intended for correlation should capture, within source capabilities:

- `event_time` and `ingest_time` to distinguish occurrence time from log reception time.
- `principal_id`, `principal_name`, `principal_type`, and identifier scope like tenant or domain.
- `source_asset_id`, source address, workload ID, and runner ID if present.
- `target_resource_id`, environment, sensitivity, and resource type.
- `action`, `outcome`, logon type, auth mechanism, and privileges used.
- `session_id`, `request_id`, `run_id`, or trace ID to link events.
- PAM session reference, credential issuance event, change request, and owner.
- Data-quality state, such as missing account mapping or silent log sources.

Never place passwords, private keys, raw tokens, or secret contents in logs and alerts. When correlating credentials, use issuing-system IDs or versions rather than logging secrets expecting to mask them downstream.

### 4.3. Linking execution identity to human initiator

A job running under a service account may be triggered by a human. Keeping only the execution account hides who requested the action.

Preserve the linkage chain:

```text
human_initiator → approved_request → pipeline_run
                → workload_identity → target_action
```

Do not infer the initiator solely from who checked out a secret most recently. Credentials may be cached, shared outside design, or used across sessions. Without a trustworthy linking key, document the connection as an unverified hypothesis.

## 5. Detection signal categories

### 5.1. Interactive login contradicting account purpose

An account meant strictly for background jobs appearing in a terminal, desktop, or interactive shell session warrants investigation.

Context strengthening the signal:

- Source is a personal workstation or unmanaged device.
- No valid support request, PAM approval, or active exception exists.
- The session modifies permissions, accesses secrets, or controls services.
- The account has never been permitted interactive use.

A process name containing "shell" does not prove a human logged in. Many legitimate jobs run scripts via shells. Combine logon type, process tree, session characteristics, source, and job schedule.

### 5.2. Unauthorized execution source or access path

Example: `svc-deploy-prod` is restricted to managed runners yet accesses systems from a server outside the deployment pool.

Check simultaneously:

- Do asset ID and workload ID match inventory?
- Is the observed IP an execution host, proxy, or PAM broker?
- Was there an approved region shift, scale-out, or runner replacement?
- Does the authentication mechanism match the account's profile?
- Is there evidence of bypassing a mandatory broker?

A new connection from the same NAT IP may come from a different device. A new IP may simply reflect a network routing change. Rules should prioritize asset and workload identifiers, using network details as supporting context.

### 5.3. Actions exceeding assigned duty

A report-reading account assigning roles, editing authentication configs, or creating new credentials deviates functionally—even if the system technically permits the action.

Key questions:

1. Does the service function actually require this permission?
2. Does the action appear in the job definition and approved changes?
3. Which person or workload requested the operation?
4. Are affected resources within permitted scope?
5. Does the action expand access or degrade visibility?

Behavioral detection and least privilege reinforce each other: excess permissions create abuse potential; action logs tell whether that potential was exercised.

### 5.4. Resource, data, and volume anomalies

Indicators can include first-time resource access, reading broader data scopes than normal, or writing to an unapproved destination.

Distinguish:

- Did volume rise due to business workload growth or abnormal access?
- Did row or byte counts rise from data shifts, backfills, or query edits?
- Does a new data destination belong to a valid project?
- Are there concurrent secret retrievals, new sessions, or permission changes?

"First time observed" is only meaningful within retention limits. If logs go back only seven days, never phrase it as "never happened before."

### 5.5. Retired, orphaned, or long-dormant accounts reactivating

An account confirmed decommissioned that successfully authenticates warrants priority handling.

Before concluding, verify:

- Was retired status formally finalized or just an unapproved note?
- Does a recovery task, periodic check, or DR drill use the account?
- Is the event new activity or a late-arriving log?
- Was the name reused for a different principal?

Principal IDs and lifecycle milestones prevent conflating two identities with the same name. An account merely "having no logs" is not automatically retired; collection might simply be incomplete.

### 5.6. Anomalous activity around credential changes

Notable examples:

- Creating extra credentials out-of-band.
- Issuing secrets to a workload absent from the consumer list.
- Repeated post-rotation auth errors from an uninventoried host.
- Sensitive actions inside sessions established before credential revocation.

Never assume rotating a password kills all sessions or invalidates all tokens. Revocation behavior depends on authentication mechanisms and target systems. Post-rotation errors may also point to valid consumers not yet updated.

### 5.7. Signal chains matter more than single events

Example priority sequence:

```text
Unauthorized source
    → service account authenticates successfully
    → accesses admin resources outside duty
    → creates additional privileges or credentials
```

This chain is far more suspicious than an off-hours login alone. Still, "high suspicion" justifies investigation and runbook action—not treating it as sole proof of the actor's identity.

## 6. Designing operational detection rules

### 6.1. Separating policy violations from statistical anomalies

These two detection types require different interpretations:

| Type | Example | Interpretation |
|---|---|---|
| Violation of approved conditions | Non-interactive account shows confirmed interactive session | Grounded against current policy |
| Deviation from observations | Accessed resources exceed recent history | Needs baseline and business-change verification |
| Multi-signal combination | Unfamiliar source, admin operations, no valid change | Prioritize investigation due to corroborating evidence |

Without an approved usage profile, an anomaly model cannot decide on its own what constitutes authorized behavior.

### 6.2. Pseudocode for unauthorized interactive login

The snippet expresses logic, not a direct SIEM query:

```text
FOR EACH successful_authentication_event:
    identity = lookup_identity_by_stable_id(event.principal_id)

    IF identity.type != "service_account":
        CONTINUE

    IF identity.policy.interactive_login_allowed != false:
        CONTINUE

    IF event.interaction_classification != "confirmed_interactive":
        CONTINUE

    exception = lookup_scoped_exception(
        principal_id = event.principal_id,
        source_asset_id = event.source_asset_id,
        target_resource_id = event.target_resource_id,
        event_time = event.event_time
    )

    IF exception.is_valid_and_covers_this_action:
        record_observation("approved_exception")
    ELSE:
        create_alert(
            rule = "SERVICE_ACCOUNT_UNAPPROVED_INTERACTIVE_USE",
            evidence = event,
            policy_version = identity.policy.version,
            missing_context = list_missing_fields(event)
        )
```

Missing owners or missing mappings are no reason to silently drop events. Emit an inventory-quality alert or lower conclusion certainty while preserving evidence for enrichment.

Exceptions must match account, source, target, action, and timeframe. A valid deployment ticket does not automatically legitimize creating new credentials.

### 6.3. Pseudocode for unfamiliar source plus sensitive action chain

```text
A = successful_authentication_events
    WHERE principal_type == "service_account"
    AND source_is_outside_approved_workload_scope

B = successful_target_actions
    WHERE action_category IN (
        "privilege_change",
        "credential_creation",
        "sensitive_configuration_change"
    )

CANDIDATES = correlate(
    A, B,
    strongest_available_keys = (
        principal_id,
        session_id,
        request_id,
        workload_id,
        target_resource_id
    ),
    event_time_window = locally_validated_window
)

FOR EACH candidate:
    evaluate_approved_change_scope(candidate)
    attach_identity_owner_and_dependencies(candidate)
    attach_original_event_references(candidate)
    state_correlation_confidence(candidate)
    create_or_update_case(candidate)
```

Having only `principal_id` and a timeframe risks merging two parallel jobs under the same account. Alerts must state linkage confidence. Never force two nearby events into one single session.

### 6.4. Time windows, thresholds, and deduplication

No single threshold fits every service. A daily reporting job differs completely from a continuous processing API.

When picking thresholds, consider:

- Job cadence, peak hours, and backfill schedules.
- Log latency and clock skew.
- Session or token lifetimes.
- Resource sensitivity.
- Operational alert-handling capacity and data completeness.

A 15-minute window may illustrate an exercise, but validate against real data before production use. That window is not a mandatory standard.

Deduplication should group events sharing principal, source, session, and compatible action categories while preserving counts and all references. Never aggregate so aggressively that lateral spread to new targets is hidden.

## 7. Prioritizing alerts by impact and confidence

Separate two questions: "If true, how bad is the impact?" and "How strong is the current evidence?"

| Scenario | Expected impact | Initial assessment |
|---|---|---|
| Catch-up job off-schedule, valid source and action scope | Low or medium depending on data | Verify schedule and approval |
| Interactive session from unmanaged host on non-interactive account | High if account holds special privileges | Prioritize verification and session containment per runbook |
| Report-reading account assigns admin roles | High | Clear purpose deviation; check role-change logs and request source |
| Retired account authenticates successfully to sensitive system | High | Verify lifecycle, source, and active sessions |
| Vault logs absent while model uses workload identity | Undetermined | Verify actual authentication path before concluding |
| Target system stops shipping logs | Loss of visibility | Handle telemetry issue; never treat as proof of service safety |

This table offers guidance, not an SLA. Final priority depends on effective privileges, environment, affected data, and organizational response workflows.

A useful alert should clearly state:

- Which account, principal ID, and owner.
- Which behavior deviated from approved conditions.
- Which sensitive resources and privileges are involved.
- Raw events supporting the assessment.
- Which exceptions or changes were checked.
- Which context pieces remain missing.
- Next verification step and accountable team.

## 8. Investigating suspected abuse

### 8.1. Illustrative scenario

`svc-billing-export` is permitted only to read aggregated views on the reporting database from `runner-report-01`. Interactive login is prohibited.

In simulated telemetry, the system detects:

| Time | Event | Meaning to verify |
|---|---|---|
| 10:14 | Successful authentication from `host-admin-23` | Source falls outside approved profile |
| 10:15 | Session classified as interactive by log source | Possible usage-condition violation |
| 10:17 | Permission-modification action on database | Exceeds report-export duty |
| 10:19 | Access to dataset outside approved views | Must scope read data |

The sequence creates strong suspicion, yet does not reveal how the credential was obtained or who actually controlled the session.

### 8.2. Verifying identity and timing

First verify principal ID, domain, or tenant to avoid confusing same-named accounts. Normalize time zones, keep original timestamps, and inspect ingestion latency.

Next determine whether events share the same session or merely the same account name. Without a common session ID, combine source, target, request ID, and processes; state linkage limits explicitly.

### 8.3. Checking approved activity

Look up changes, incident support tickets, and exceptions in that exact timeframe. Ask the owner about action purpose, run ID, and execution source.

An owner saying "that's my team's job" is insufficient if it fails to explain using an out-of-scope host and altering permissions. Conversely, a valid support runbook might explain an interactive login without covering extra data access.

### 8.4. Scoping impact

Investigate using concrete questions:

1. Which sessions are currently active under this principal?
2. Which credentials or tokens were likely used, and when were they issued?
3. Which resources outside the profile did the account access?
4. Were new privileges, credentials, policies, or configurations created?
5. Which systems share credentials or depend on this account?
6. Is there similar activity from that source with other principals?
7. Are logs sufficient to determine what data was read, modified, or exported?

Do not infer "no queries in logs" means "no data access" when query auditing is disabled or missing.

### 8.5. Preserving evidence

Preserve raw event references, session IDs, change records, before/after permission states, profile version used, and handling decisions. If PAM session recordings exist, link them to the case under retention policy.

Evidence requires timestamps, source, collector identity, access controls, and integrity checks per internal procedures. Avoid copying secrets or unnecessary customer data into tickets.

Investigators must use traceable individual identities with appropriate privileges. Never use the suspected service account itself to investigate, as that pollutes the timeline.

## 9. Containment and recovery considering dependencies

### 9.1. Choosing actions by urgency

Disabling a privileged account stops malicious activity but can disrupt many services. Operational dependencies should be known ahead of time in inventory rather than discovered mid-incident.

Actions to consider per runbook and authority:

- Terminate suspicious sessions if supported.
- Block unauthorized execution sources or isolate affected workloads.
- Temporarily restrict privileges and reachable resources.
- Revoke related credentials or tokens using system-supported mechanisms.
- Disable the account when risk continues and response procedures call for it.
- Switch to a prepared replacement identity with narrow privileges and clear expiration.

Sequence need not be rigid. When active destruction or ongoing exfiltration occurs, emergency containment may need to execute before finishing every evidence-collection step.

### 9.2. Rotation as part of recovery

If credentials risk exposure, rotation plans must identify all consumers, distribution points, and caching mechanisms.

A controlled recovery sequence may include:

1. Restrict suspicious sources or workloads so new credentials are not re-captured.
2. Identify related sessions, tokens, and credentials.
3. Issue replacement credentials and update the right consumers.
4. Revoke old credentials, tokens, or sessions per actual platform capability.
5. Check business jobs, authentication failures, and remaining privileges.
6. Monitor post-change behavior and reconcile final state against the approved profile.

Issuance and revocation order must follow system mechanics and urgency. Never keep a suspected exposed credential live solely for operational convenience when emergency containment is warranted.

A "success" rotation status in the vault does not prove every consumer updated. Verify new connections and old sessions, including connection pools or previously issued tokens.

### 9.3. Eliminating root cause

If an application is compromised, rotating secrets alone will not stop the application from continuing to misuse its valid privileges.

Remediation may include patching workloads, stripping excess privileges, splitting shared identities, restricting sources, tightening issuance controls, and improving logging. Restore full privileges only when recovery criteria are proven met and approved by authorized personnel.

## 10. Role of PAM and preventive controls

### 10.1. Vaulting and secret distribution

Vaults govern secret-read permissions, checkout history, and credential lifecycles. Restrict secret reads by workload and purpose; never grant a broad group access simply because apps share a platform.

Monitor both secret-read events and actions on target systems. A vault cannot prevent an authorized consumer from using a retrieved secret outside its intended purpose.

### 10.2. Least privilege and identity separation

Separating accounts by application, environment, and function helps:

- Shrink blast radius.
- Define owners and baselines more cleanly.
- Isolate one service with minimal impact on others.
- Reconcile granted permissions against needed actions.

If one account simultaneously deploys, backs up, and exports reports, building a tight detection policy is very difficult.

### 10.3. JIT and JEA

JIT reduces privileged exposure duration when workflows support on-demand or time-bounded grants. JEA restricts permitted operations or capabilities in supported models.

For continuously running workloads, do not force manual approval on every request. Design automated grants with constraints, lifetimes, and traceability suited to the system.

Even when privileges exist briefly, actions inside that window must still be monitored.

### 10.4. Workload identities and short-lived credentials

Reducing static secrets lowers risks of long-term credential storage and reuse. However, a compromised workload can still exercise its valid identity.

Therefore, inspect identity-issuance conditions, execution sources, token scopes, and target actions. "Passwordless" is not sufficient grounds to skip abuse monitoring.

### 10.5. Emergency privileges

When services need urgent recovery, break-glass mechanisms require accountable owners, time limits, evidence logging, and post-use review.

Never use a service account as an untraceable shared emergency account. When exceptions are unavoidable, identify the initiator and enforce specific bounds rather than disabling all alerts.

## 11. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Searching only for failed logins | Misses abuse using valid credentials | Monitor post-authentication actions |
| Identifying accounts solely by `svc-` name | Misses workload identities or conflates accounts | Use principal IDs and inventory |
| Treating every shell as interactive login | Noise from scripted jobs | Correlate session type, source, and process tree |
| Whitelisting entire accounts after one ticket | Blinds monitoring outside the exception | Scope and expire exceptions |
| Looking only at IP | Skewed by NAT, proxies, and shared runners | Combine assets, workloads, and sessions |
| Treating vault checkout as approval for all actions | Misses behavior after retrieving secret | Check policies and target-side logs |
| Rotating and closing the incident | Old sessions or tokens may still work | Verify revocation and remaining activity |
| Auto-disabling every alerted account | Can trigger cascading outages | Apply runbooks based on impact and confidence |
| Using history as an absolute allowlist | Learns pre-existing bad behavior | Combine approved profiles with owner reviews |
| Treating absent logs as safe | Hides visibility gaps | Monitor telemetry completeness and latency |

## 12. Practice exercise with synthetic data

### 12.1. Prompt

Use the profile for `svc-billing-export` from earlier and the hypothetical event table below. No real credentials or production systems are needed.

| Code | Event | Accompanying context |
|---|---|---|
| A | Job runs at 01:20 from right runner, reads only allowed views | Run ID and schedule exist |
| B | Catch-up job runs at 09:00 from right runner | Active ticket covers only rerunning report |
| C | Account logs in interactively from personal workstation | No exception |
| D | Extra credential created from right runner at 01:30 | Outside duty and uncovered by changes |
| E | Bytes read triples while still on allowed views | Input data grew; needs verification |
| F | No target logs for two hours | Collector failing; auth logs still arriving |
| G | New authentication for confirmed-retired account | Principal ID matches retired identity |
| H | Repeated post-rotation auth failures from uninventoried host | Unclear whether valid consumer or other source |

Tasks:

1. Identify policy-condition violations, anomalies needing verification, and visibility-loss cases.
2. Select follow-up evidence needed for each case.
3. Determine higher-priority cases based on privileges and resources.
4. Describe applicable containment actions and business impacts to weigh.
5. Write a detection rule with scoped, time-bound exceptions.

### 12.2. Reasoning hints

- **A:** fits the profile within available data; retain audit trail without alerting solely for service-account use.
- **B:** run time differs from schedule but may be covered by an exception. Verify the ticket matches exact principal, source, action, and timeframe.
- **C:** indicates violation of the no-interactive-login rule; verify session classification and prioritize by actual privileges.
- **D:** right source and time do not legitimize creating credentials. Inspect change logs, initiator, and new privileges.
- **E:** volume deviation exists; insufficient to conclude exfiltration. Cross-check data volumes, query scope, and destinations.
- **F:** a telemetry problem; do not use a log gap to conclude no target actions occurred.
- **G:** high priority as it violates confirmed lifecycle; check raw timestamps, source, and active sessions.
- **H:** investigate both old-credential reuse and missing consumer updates. Post-rotation errors alone cannot distinguish the two.

A strong practical response separates what is proven, what is merely suspected, and what data is missing.

## 13. Checking detection quality and case-closure conditions

### 13.1. Testing rules with controlled scenarios

Before using a rule for automated containment, test it on synthetic data or an authorized environment:

- Does legitimate scheduled activity trigger false alerts?
- Are properly scoped exceptions recognized?
- Are expired or wrong-target exceptions ignored rather than suppressing alerts?
- Do out-of-policy interactive sessions raise alerts?
- Are two jobs under the same principal mistakenly stitched into one session?
- Are late logs or missing fields surfaced clearly?
- Do alerts preserve raw event references and owner info?
- When a principal is renamed, does the rule keep tracking via ID?

This validates detection mechanics within lesson scope. The goal is understanding what a rule sees and where its limits lie—not sending attack traffic against live systems.

### 13.2. Useful metrics

Track percentage of privileged accounts with owners, percentage with usage profiles, percentage of logs linkable to workloads, detection latency, actionable alert rate, and credential recovery time.

Always state denominators and measurement scope. For example, "90% of accounts have logs" is incomplete without stating whether the denominator is inventoried accounts or all real identities.

Fewer alerts do not automatically prove a better system. Verify whether noise dropped while keeping key scenarios detectable, or whether visibility simply shrank.

### 13.3. Incident closure conditions

A suspected service-account abuse case should close only once conclusions and grounds align with procedure:

- Usage purpose verified or unauthorized behavior clearly established.
- Scope of privileges, sessions, credentials, and related resources assessed.
- Necessary containment, revocation, or remediation executed and verified.
- Legitimate consumers operate post-recovery; spawned privileges or credentials addressed.
- Remaining data gaps logged and assigned for follow-up.
- Usage profiles, dependencies, and detection rules updated under change control.
- Evidence and decisions retained per traceability requirements.

Effective service-account abuse detection rests on linking identity, workload, privilege, and action. When PAM supplies credential lifecycles and session evidence, targets supply actual actions, and owners confirm intent, operations teams have the basis to respond proportionately.
