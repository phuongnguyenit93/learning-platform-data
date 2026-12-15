# Identify Affected Resources

## 1. Objective of Scoping in a PAM Incident

When a privileged account, vault credential, or administrative session is suspected of abuse, the question "which resources were affected?" cannot be answered solely from the list of hosts that account can log into. Access rights describe what could be done; incident evidence describes what was actually observed. These two scopes are related but not identical.

For example, an operations account has administrative access to 80 servers. Available logs show the account opened sessions on two servers and modified configurations on one of them. An accurate conclusion is: one server has a confirmed change, one server had an access session requiring action assessment, and the remaining servers fall into the scope requiring exposure checks. There is no basis to call all 80 servers compromised; nor is there sufficient basis to declare the other 78 servers safe.

The goal of this lesson is building a workflow enabling the response team to:

- Identify resources directly and indirectly linked to privileged access.
- Connect evidence from identities, credentials, sessions, and actions to exact resources.
- Distinguish confirmed impact, reachability, and undetermined portions.
- Scope by time, effective privileges, and dependencies.
- Update scope under control to support isolation, recovery, and audit evidence retention.

In this lesson, **impact** may mean reading or exposing data, altering configuration, changing privileges, executing commands, creating persistence mechanisms, or disrupting services. A successful login session is evidence of access; by itself it does not prove all of those impact types.

## 2. "Resources" Encompass More Than One Server

PAM manages paths of privileged access to sensitive systems. Therefore, objects to inspect include not only final login targets, but also components able to grant privileges, relay access, or propagate changes.

| Resource Category | Examples | Impacts to Consider |
|---|---|---|
| Compute and application platforms | Servers, VMs, nodes, workloads, network devices | Executed commands, processes, configs, services, and new connections |
| Data and storage | Databases, buckets, file shares, backups | Reads, data exports, modifications, deletions, or access permission changes |
| Identities and authorization systems | Accounts, groups, roles, policies, trust relationships | Extra grants, added members, created credentials, or changing who can obtain rights |
| PAM components | Vault, brokers, gateways, connectors, session recording stores | Secret retrieval, policy changes, access route changes, monitoring tampering |
| Automation tooling | Runners, pipelines, code repos, artifact registries, task schedulers | Injected changes deployable across many targets |
| Supporting infrastructure | DNS, certificates, network configs, logging systems | Traffic redirection, spoofed endpoints, lost visibility, or outages |

Identities and credentials are often managed as separate entities in investigative records. Still, systems storing them and authorization configurations are also resources that can be impacted. If an actor created an extra credential for a service account, locking the initial session does not prove the access path was eliminated.

A single physical resource also has multiple impact layers. On the same database server, OS login may be confirmed while data access remains unconfirmed. Reports must keep those two findings separate.

## 3. Separate Three Questions Before Concluding

### 3.1. Which Privileges Existed at Event Time?

Determine effective privileges at the time under investigation, not merely currently displayed privileges. Factors to cross-check include:

- Group memberships, roles, and policies applied at that moment.
- Resource scope permitted by those rights: one host, one namespace, one project, or an entire environment.
- Accompanying conditions: JIT lifetimes, approvals, connection sources, devices, or gateway routing.
- Transitive privileges: assumed roles, service accounts, vault-issued credentials, or other trust links.
- Operational limits in JEA models: which command sets, parameters, and contexts were allowed.

JIT can shorten privilege duration; JEA can narrow allowed operations. During investigation, verify whether they actually applied to the access path under examination. A direct path outside a broker may not face the same conditions as a PAM-proxied session.

### 3.2. Which Activities Were Actually Observed?

Search for events tied to specific resources: access requests, secret issuance, session creation, target authentication, API calls, command execution, data queries, or config changes. For each event, determine whether the action succeeded, was denied, failed, or had an unknown result.

A "session open requested" event does not mean a session connected. A "credential returned" event does not mean the credential was used. An "API success" event must also be interpreted per API semantics: accepting an asynchronous task does not mean the task finished.

### 3.3. Was That Activity Related to the Incident?

Not every action by a suspect account was performed by the same actor or belongs to the incident. A shared account may have multiple legitimate sessions running concurrently. A runner may automatically trigger actions after an operator's legitimate step.

Cross-check requesters, sessions, connection sources, devices, access reasons, approvals, and chronological order. Where traces are missing, phrase it as "observed under identity X, human operator unattributed" rather than asserting an individual's identity.

## 4. Scope Record Model

A list containing only resource names and an "affected" label easily misleads. Records should separate at least four dimensions: evidence, action, incident relation, and data coverage.

### 4.1. Activity Evidence Levels

| Level | Meaning | Example Wording |
|---|---|---|
| Confirmed | Reliable evidence exists of a specific action on the resource | "Confirmed role change at 09:16 from session S-41" |
| Indicative, needs verification | Related indicators exist but lack a link or outcome | "Connection seen from in-scope host; target auth not yet reconciled" |
| Reachable via privilege or credential | Valid privilege path existed at the time, no target activity seen yet | "Issued credential usable on cluster B; no usage evidence yet" |
| Undetermined | Insufficient data to evaluate privilege path or activity | "Audit logs missing during investigation window" |

These levels are investigative record conventions in this lesson, not a standard scoring scale of any PAM product. Response teams may use different labels provided meanings remain consistent.

Never merge "undetermined" into "unaffected." Nor merge "reachable" into "confirmed." One resource can hold multiple findings: confirmed login, suspected data read, and undetermined configuration changes.

### 4.2. Incident Relation Levels

This dimension differs from event certainty:

- **Incident-linked:** sufficient evidence chain links the activity to the incident under handling.
- **Under evaluation:** event exists, not yet determined whether legitimate activity or incident-related.
- **Explained by legitimate activity:** reconciled with evidence of authorized work.

For example, audit logs may confirm a data read, while whether an incident actor or legitimate job ran it remains under evaluation. Preserve this distinction when aggregating counts.

### 4.3. Recommended Fields in the Scope Register

| Field | Content to Store |
|---|---|
| `resource_key` | Stable identifier including environment and management scope |
| `resource_type`, `owner` | Resource type, technical or business owner |
| `identity_key`, `session_id` | Related identity and session if identified |
| `action`, `result` | Specific action and outcome; use "unknown" when data is missing |
| `event_time`, `time_basis` | Event time, timezone, known skew or uncertainty |
| `evidence_level` | Confirmed, indicative, reachable, or undetermined |
| `incident_relation` | Incident-linked, under evaluation, or legitimately explained |
| `evidence_refs` | References to preserved sources and evidence copies |
| `visibility_gap` | Missing log sources, missing time ranges, or filter limitations |
| `decision`, `next_check` | Current decision and next verification step |

Never place passwords, private keys, or real tokens into this record. Use credential or session reference IDs; sensitive evidence repositories require separate access controls. Session recording contents may also contain sensitive data, so avoid copying them broadly into incident tickets.

## 5. Constructing the Investigation Time Window

Alert time is not necessarily when impact began. An actor may have obtained credentials earlier; a credential or session created during a privileged window may stay valid after that window closes.

### 5.1. Milestones to Collect

1. Earliest potentially related indicator: anomalous authentication, privilege grant, secret issuance, or policy change.
2. When related sessions and credentials began being used.
3. Detection time and start of access-restriction measures.
4. When each measure applied and was verified at enforcement systems.
5. Continued activity post-restriction: old sessions, issued tokens, background tasks, or newly created credentials.

JIT expiration, password rotation time, and token revocation time are distinct events. A rotated password does not prove all open sessions ended. Check actual mechanisms of each system and target evidence.

### 5.2. Normalize Time While Keeping Originals

Retain raw timestamps, timezones, ingest timestamps, and normalized analysis timestamps. If two systems have clock skew, document estimated offset and how it was determined. Never order an event sequence to millisecond precision when data is only reliable to the minute.

For instance, gateway logs show 09:12:20 and target logs show 09:10:55. If the target clock runs ~90 seconds slow, both events may belong to the same session. Yet that is only correlation potential; session IDs, identities, endpoints, and auth traces are still needed to connect them.

An investigation window may expand when earlier traces emerge. Each expansion requires updating queries, data sources, and resources assessed under the old window; otherwise, executive summaries and details risk citing two mismatched scopes.

## 6. Collecting Evidence Along the Privilege Path

Start from an alerted session, credential, or resource and trace both directions. Tracing backward finds the privilege source; tracing forward finds targets and resulting changes.

```mermaid
flowchart LR
    A[Requesting user or workload] --> B[Approval and effective privileges]
    B --> C[Issued credential or session]
    C --> D[Gateway or direct route]
    D --> E[Target resource]
    E --> F[Data, privileges, or config manipulated]
    F --> G[Dependent resources or next targets]
```

This diagram is an analytical framework; not every system traverses every step. Some workloads call APIs directly; some PAM platforms broker sessions without exposing credentials to users.

### 6.1. From PAM and Identity Systems

Cross-check access requests, approvals, granted resources, credential references, session IDs, grant times, and end times. Check modifications to groups, roles, policies, and lists of eligible approvers or recipients.

For shared accounts, the target account name alone cannot attribute actions to an individual. Link that account to the session requester, device, gateway, and time. When two sessions overlap in time, keep session IDs separate rather than merging by username.

### 6.2. From Target Systems

Locate authentication and action traces directly where privileges executed: OS, database, container platform, network gear, storage services, or management APIs. PAM logs and target logs complement each other without fully replacing each other.

Screen recordings may show an operator entering a command, yet actual outcomes still require cross-checking target states or audits where possible. Conversely, target activity absent from PAM recordings may have used another path or background job—insufficient by itself to conclude recordings were tampered with.

### 6.3. From Endpoints, Networks, and Automation

Process and network telemetry help identify which host and process initiated operations. Pipeline and artifact registry data show whether changes propagated via automation.

IP addresses are supporting attributes, not durable resource identifiers. NAT, proxies, gateways, DHCP, and address reuse can cause multiple entities to share one IP or one entity to hold many IPs. Reconcile time-bound mappings against platform host, workload, or resource IDs.

### 6.4. Check Source Quality and Limitations

For each source, record:

- Was logging enabled for the investigated action type at that time?
- Do logs cover retention needs without gaps?
- Did queries paginate completely across all shards, regions, and management scopes?
- Do filters exclude service account or successful actions?
- Does the investigator hold read rights across the full source or only a subset?
- Are direct non-PAM access paths monitored comparably?

A query returning zero rows could mean no activity, missing logs, wrong IDs, or insufficient read rights. Results must be interpreted alongside source quality.

## 7. Identifying Resources and Building Correlation Chains

### 7.1. Use Sufficiently Distinguishing Keys

Names like `db-prod`, `admin`, or `runner-01` can collide across environments. Resource keys should pair stable platform IDs with tenant/account/project, region, or cluster as needed.

Example internal keys used in this lesson:

```text
prod / project-payments / vm / vm-0482
prod / project-payments / database / db-019
prod / cluster-core / namespace-payments / workload / api-payment
prod / project-platform / runner / runner-07
```

This is an illustrative notation, not a mandatory ID format. Preserve raw IDs for re-querying. For resources deleted and recreated under the same name, never treat two instances as one resource if IDs or lifecycles differ.

### 7.2. Link Events Using Multiple Attributes

Prefer system-generated, verifiable keys such as session IDs, request IDs, or issued credential IDs. When common keys are absent, correlate across an attribute set:

- Executing identity and originating identity if available.
- Timestamps with known uncertainty margins.
- Gateway, source host, device, and target endpoints.
- Authentication type, action type, and requested resource.
- Related job ID, pipeline run, or change record.

Document why a link is accepted. "Same username within five minutes" is usually only a lead needing verification, especially for frequently running automation accounts.

### 7.3. Keep Causality Separate from Temporal Proximity

Two events happening close in time do not prove the first caused the second. For instance, a deployment follows an admin session. Tying the deployment to the session requires pipeline changes, trigger actions, revisions, run IDs, or other evidence connecting the steps.

Records can explicitly distinguish three edge types:

| Relationship | Meaning |
|---|---|
| Effective privilege | Identity could operate on the resource during a verified window |
| Observed activity | Event exists showing access or action with specific outcome |
| Dependency or propagation | A change could travel or did travel through an intermediary to other resources |

Never convert a "had privilege" edge into an "accessed" edge merely to make a graph look complete.

## 8. Direct and Indirect Scope Expansion

### 8.1. Direct Scope

These are resources appearing directly in relevant activity: session targets, API objects, queried databases, modified files, or altered policies. For each resource, describe the exact action and outcome.

For example, an account successfully calls an API to list buckets. Confirmed impact is listing activity within that API scope. One cannot infer all objects were downloaded. Confirming read or exfiltrated data requires data-operation, query, or other relevant evidence.

### 8.2. Scope by Privileges and Credentials

When a credential is confirmed exposed or issued in a suspicious context, determine where that credential works, its validity period, and practical limits.

Consider shared credentials, inherited rights, service accounts with multiple consumers, and role assumption paths. Never guess secret values to compare across systems. Use inventory, vault mappings, issuance metadata, and authorized readable configs.

This scope guides inspection and access restriction, yet must stay labeled as reachable scope unless activity evidence emerges.

### 8.3. Scope Through Control Systems

One operation on a control component can impact multiple targets without logging into each target. Examples include policy edits, creating deployments, modifying pipelines, swapping artifacts, altering network configs, or changing task schedules.

For each change, track:

1. Where the change was stored.
2. When the change took effect.
3. List of targets that actually received the change.
4. Rollout or execution state on each target.
5. Potential unsynchronized targets or pending jobs.

Publishing a suspicious artifact does not mean every environment already runs it. Conversely, rolling back central config may not restore all targets if some failed to sync updates.

### 8.4. Scope Through Data and Replication

If data changed, check destinations that could receive those changes: replicas, caches, analytics systems, exports, and periodic backups. Each has distinct sync intervals and recovery mechanisms.

If only data reads are indicated, do not assume replicas were modified. If source data changed and changes replicated, record evidence per verified target or target group separately.

### 8.5. Scope Through Newly Created Privileges

Check whether the incident created new accounts, credentials, delegations, sessions, or trust relationships. Those entities may continue operating after the initial access path is blocked.

Expansion must follow meaningful relationships and timestamps. Avoid endlessly scanning the entire infrastructure just because resources share a network. For critical branches lacking data, log a verification task with an owner and priority.

## 9. Repeatable Scoping Workflow

### Step 1 — Lock Initial Hypothesis and Starting Objects

Record incident ID, indicators, starting account or session ID, initial time window, and currently known facts. Separate facts from hypotheses from the outset.

Example: "Session S-41 opened from a source mismatched with registered devices; operator unconfirmed. Investigate S-41 activities and credentials issued under the same request."

### Step 2 — Preserve Necessary Data

Collect volatile sources first, log collection times and methods, and save originals alongside integrity verification references. Prioritize ephemeral data like session state, address mappings, and credential issuance history.

If risk is ongoing, the response team may need to restrict access in parallel with collection. Document response actions and timestamps so investigator traces are not confused with incident activity. This lesson focuses on scoping and does not require delaying isolation just to finish records.

### Step 3 — Build the Direct Resource Set

Read events by session, identity, request ID, and credential reference. Normalize targets into resource keys. Retain denied or failed events as indicators of intent and attempted paths, without logging them as successful actions.

### Step 4 — Verify Target Actions and Outcomes

Cross-check target logs, change history, and relevant states. Separate "accessed," "read," "modified," and "disrupted." When outcomes are unobserved, keep an unknown label rather than filling in guesses.

### Step 5 — Expand by Privileges and Dependencies

Verify privileges at event time, shared credentials, further elevation steps, and control systems capable of propagating changes. Each new branch needs an expansion rationale and target evidence type.

### Step 6 — Prioritize Next Checks

Prioritize resources with high potential impact, broad privileges, still-valid credentials, sensitive data, persistence indicators, or major visibility gaps. Resource criticality orders the workload; it does not increase evidence certainty.

### Step 7 — Reconcile with Owners

Owners can explain maintenance schedules, legitimate pipelines, and dependencies unreflected in inventory. Record reconciliation evidence. A casual "probably ops team job" is insufficient to exclude a resource from scope.

### Step 8 — Publish Scope Versions

Each version must state data cutoff time, checked sources, resources by evidence level, remaining gaps, and open tasks. Preserve assessment change history so others understand why a resource was added, escalated, or removed from scope.

## 10. Example: Deployment Credential Suspected of Abuse

### 10.1. Context

An organization uses PAM for deployment account `svc-release`. The account has privileges to configure a runner and trigger the payment app deployment pipeline. During a JIT window, session S-41 appears from an unusual connection source.

Initial records log the following events. Times are normalized to one timezone; data is synthetic.

| Time | Event | Immediate Conclusion |
|---|---|---|
| 09:10 | PAM grants session S-41 for `svc-release` to runner-07 | Session granted; check target connection |
| 09:12 | Runner logs successful auth, reconciled to S-41 | Confirmed access to runner-07 |
| 09:16 | Runner audit logs pipeline config variable change from session process | Confirmed config change; contents and incident link under evaluation |
| 09:18 | Pipeline run R-88 starts with newly modified revision | Evidence links change to specific run |
| 09:20 | R-88 requests database credential and vault returns success | Confirmed credential issuance; database usage unconfirmed |
| 09:22 | Three workloads report receiving new revision, one workload rollout fails | Three targets confirmed receiving revision; failed target needs separate state check |
| 09:23 | Storage API logs a denied read request | Read attempt observed; no evidence of successful read from this event |
| 09:25 | Response team restricts initial access path | Measure applied; verify effectiveness and other access paths |

### 10.2. Initial Scope Register

| Resource | Current Finding | What Cannot Be Concluded | Next Check |
|---|---|---|---|
| runner-07 | Confirmed access and config modification | Full set of changes or spawned processes undetermined | Reconcile changes, processes, connections, and background tasks |
| Pipeline definition | Confirmed change used by R-88 | Whether other runs used the same change | Check revision history and all runs in window |
| Three workloads receiving revision | Confirmed receiving revision from R-88 | Business impact or internal data access undetermined | Verify running revision, app logs, and config state |
| Failed rollout workload | Related to deployment, actual state needs verification | Cannot assume completely unchanged from failure label alone | Check each updated component and running state |
| Database db-019 | Usable credential issued to R-88 | Login, queries, or data export unconfirmed | Reconcile connection audits, data activity, and credential mapping |
| Storage repository | Denied read request observed | Whether other paths or successful reads occurred | Inspect all related events and permissions |

In this example, do not report "the database was stolen" simply because the vault returned a credential. Nor exclude the database from scope merely because the initial query found no login event.

### 10.3. When New Evidence Arrives

Suppose database audits later confirm the credential was used at 09:21 to read a configuration table. The team updates db-019's finding to "confirmed connection and read of config table," attaching corresponding query IDs or evidence references.

This finding does not automatically expand to "read all tables." If audits do not log reads on certain schemas, record that as a visibility gap. If new credentials created during the session are found, add those credentials and their reachable resources to the next investigation track.

Before narrowing scope post-containment, check open sessions, credential lifetimes and revocation mechanisms, pending pipelines, and target states that received changes. JIT window closure does not replace these checks.

## 11. Illustrative Queries and Data Handling

### 11.1. Query Events by Verified Session

The SQL example below assumes investigators hold an authorized log copy in an investigation store. Table and column names are illustrative; map to actual schemas. The query is read-only and makes no changes to operational systems.

```sql
SELECT
    event_id,
    event_time_utc,
    source_system,
    identity_key,
    session_id,
    resource_key,
    action,
    action_result,
    request_id
FROM investigation_events
WHERE incident_id = :incident_id
  AND event_time_utc >= :window_start_utc
  AND event_time_utc < :window_end_utc
  AND session_id = :verified_session_id
ORDER BY event_time_utc, event_id;
```

Parameters pass via bind mechanisms of the query tool, never string concatenation from input data. Windows use closed-start, open-end bounds so contiguous intervals join without double-counting boundary events.

This query returns only events carrying the matching session ID. It does not prove activities lacking session IDs or using direct paths are covered. Supplemental queries by credential reference, identity, request ID, and resource are needed once correlation methods are verified.

### 11.2. Find Identities with Equivalent Reachability

Sometimes the goal is determining privilege scope at event time. Effective privilege data must be built from suitable sources accounting for conditions, limits, and change history; do not treat a simple role-assignment table as full actual privileges.

```sql
SELECT
    resource_key,
    permitted_action,
    valid_from_utc,
    valid_to_utc,
    evidence_ref
FROM verified_effective_access
WHERE identity_key = :identity_key
  AND valid_from_utc <= :event_time_utc
  AND (
      valid_to_utc IS NULL
      OR :event_time_utc < valid_to_utc
  );
```

Results belong to "reachable under verified privileges." Move to an activity finding only with separate evidence. If privileges changed during the investigation window, evaluate across validity intervals rather than applying one point-in-time snapshot to the entire window.

### 11.3. Pseudocode for Scope Expansion

```text
queue = starting entities with evidence references
visited = empty set

while queue is not empty:
    pop entity and time interval to examine
    if entity-interval pair already examined:
        continue

    mark examined
    retrieve relationships with matching provenance and effective time

    for each relationship:
        if activity:
            store action, outcome, source, and link confidence
        if privilege:
            store reachability, do not infer activity
        if dependency:
            create check for propagation or execution state

        if further investigation needed and relevant data exists:
            enqueue target entity with related time interval
        if data missing:
            record gap, owner, and verification task
```

This pseudocode describes investigative reasoning, not an automated compromise-scoring algorithm. Do not skip a branch simply because the same resource name was seen earlier: timeframes, resource versions, and relationships may differ. If bounding processing volume, record unexamined branches explicitly; never turn unprocessed items into clean resources.

## 12. Prioritizing Work and Handing Off Scope

### 12.1. Priority Does Not Equal Probability

A system with scant evidence that holds environment-wide credential-issuance rights may require inspection before a test host with confirmed access. This is prioritization by consequence and blast radius, not concluding the first system is more certainly compromised.

Useful factors for ordering work include sensitive data, privilege level, ability to control other targets, business dependency, ongoing activity, and evidence volatility. Avoid summing arbitrary numbers into a "compromise certainty" score without a grounded methodology.

### 12.2. Handoff to Containment and Recovery Teams

Handoff information must help recipients apply exact controls to exact objects:

- Resource identifiers and owners.
- Confirmed actions, evidence, and timestamps.
- Related credentials, sessions, privileges, or trust relationships.
- Dependent targets potentially disrupted when restricting access.
- Missing visibility states and post-change verification checks.

For instance, when a service credential is shared by many consumers, identify consumers before rotating or revoking per response plan. Yet the consumer list informs operational impact calculation; it is not evidence that every consumer was abused.

After each measure, verify at enforcement points: did sessions end, are old credentials unusable per system mechanism, were newly created privileges handled, and were changes removed and cleanly redeployed? Save these checks as response effectiveness evidence.

### 12.3. Handoff for Management Reporting

A clear summary can state:

> As of data cutoff, confirmed the admin session accessed one runner and modified pipeline config; three workloads received the related revision. A database credential was issued, with usage currently under reconciliation. One audit branch lacks data in the investigation window. The team is checking still-valid sessions and unverified deployment targets.

This summary conveys certainty levels, missing items, and next steps. Avoid absolute statements like "only three systems were affected" while unexamined paths or gaps remain.

## 13. When Can a Scope Version Be Locked?

Locking a scope version does not claim everything is known. It means records are clear enough for point-in-time decisions and have a workflow to reopen when new evidence arrives.

A version is acceptable when:

1. Starting entities and critical privilege branches have been assessed or have clear tracking tasks.
2. Findings for each impact type have corresponding sources, outcomes, and timestamps.
3. Essential logs have been checked for scope, timeframe, and gaps.
4. Undetermined resources are kept separate with owners and risk-handling decisions.
5. Legitimate activities excluded from scope have corroborating evidence, not guesses.
6. Ongoing access paths and dependent targets are included in containment or recovery plans.

If reporting a coverage percentage, state the denominator. "90% checked" may mean 90% of inventoried resources, not 90% of all existing resources. Likewise, "no activity seen in collected logs" is conditional on the data, not proof of zero impact.

Useful coordination metrics include unique resources verified per action type, unassessed privilege branches, missing log intervals, and tasks awaiting owners. Keep unique resource counts separate from finding counts or event counts so one resource is not counted multiple times as multiple targets.

## 14. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Counting every resource an account can access as impacted | Inflates conclusions, causes ungrounded isolation decisions | Separate reachability from observed activity |
| Checking only PAM session targets | Misses direct routes, relayed credentials, and automation | Trace privilege sources, execution targets, and propagation links |
| Using current privileges instead of event-time privileges | Misses privileges added and later removed | Reconstruct privilege history by time intervals |
| Treating missing logs as zero activity | Falsely narrows scope | Check sources, read rights, retention, and gaps |
| Treating denied requests as successful reads | Misreports impact type | Keep outcome per action and seek supplemental events |
| Linking events solely by IP or username | Falsely merges users, hosts, or sessions | Use stable keys, timestamps, and multiple attributes |
| Treating failed rollout as zero change | Misses partial update states | Inspect actual state on each target |
| Locking account and stopping investigation | Misses old sessions, tokens, new credentials, and background tasks | Verify control effectiveness and spawned access paths |
| Putting secrets into incident tickets | Creates extra credential exposure points | Store references only and protect evidence stores |
| Removing resources from scope without rationale | Loses explainability and auditability | Keep finding history with evidence and confirmer |

## 15. Practice Exercises

### Scenario 1 — Account with Access Across Many Hosts

Account A held admin access to 40 hosts at event time. Login evidence exists for two hosts, and one host logged a configuration change. Four inventoried hosts lack logs during the investigation window.

**Prompt:** Classify the findings and determine next steps.

**Answer hint:** Record the two hosts with confirmed access and the host with config changes separately; they may overlap, so do not mechanically sum host counts. Remaining targets fall into privilege scope needing reconciliation. The four hosts missing logs must record visibility gaps and seek alternate sources, never marked safe. Linking actions to the incident still requires reconciling sessions and legitimate activity.

### Scenario 2 — Secret Issued Without Database Logs

Vault logged issuing a credential to a suspicious session. Database audit queries return zero rows.

**Prompt:** Can the database be excluded from scope?

**Answer hint:** Not yet. First verify credential mapping, time window, enabled audit types, complete log ingestion, and investigator read permissions. If evidence remains absent, maintain the finding that the credential could reach the database and describe the undetermined portion. There is no basis yet to assert data was read or exported.

### Scenario 3 — JIT Privilege Expired

JIT access ended at 10:00. A token was issued at 09:58 and a deployment job started at 09:59.

**Prompt:** Did the impact window definitely end at 10:00?

**Answer hint:** No. Verify token lifetime and revocation mechanisms, session state, job state, and propagated changes. Expiring privilege-grant rights does not prove previously issued objects or running actions stopped.

### Scenario 4 — Denied Storage Read

An object read request was denied. The same identity had successful listing activity, while full data on other read requests is not yet available.

**Prompt:** What should be reported?

**Answer hint:** Confirmed listing and one denied read attempt; object content reads remain unconfirmed from those events. Keep tasks to collect or reconcile missing requests. Never use one denial to conclude all reads failed.

## 16. Key Takeaways

PAM incident scoping means building an evidenced chain from identities and privileged rights to actions, resources, and dependent targets. Privilege lists show where to look; target logs and states show what happened.

A credible record states which actions are confirmed, what remains merely reachable, where data is missing, and why activity ties to the incident. Retaining timestamps, sources, outcomes, and finding history enables containment, credential rotation, recovery, and audit teams to operate on one verifiable scope.
