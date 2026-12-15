# User and asset correlation

## 1. From a command to the actor and affected asset

In Command analytics of a Privileged Access Management (PAM) system, a command carries investigative meaning only when placed in the right context: who initiated the action, which privileged identity was used, which session it traversed, and which asset it affected at that moment.

Suppose the target host log records:

```text
2026-04-18T02:15:30Z  user=root  host=db-primary  action=service-restart
```

This record describes an activity under the `root` account, yet is insufficient to conclude a specific individual performed it. `root` may have been used by an administrator via PAM, an automated task, or a non-PAM access session. The name `db-primary` might also have been reused after an older host was replaced.

**User correlation** links identities and sessions to determine the subject behind the activity. **Asset correlation** links identifiers and asset context to determine the object actually affected. Both processes require the same timeline and the same organizational scope.

The desired outcome is not merely "this command was run by root on db-primary," but takes the form:

> Activity belongs to PAM session `PS-481`, initiated by identity `U-142` after authentication, using target account `TA-009` on asset `A-702`. The user–session and session–asset links are confirmed by session and connection identifiers; execution records on the target host support reconciliation. Access privileges were active during the corresponding interval.

In cases lacking evidence, the right conclusion can be:

> Two sessions match this record. There is insufficient data to attribute the activity to a single individual.

Preserving grounded ambiguity is better than producing a confident-looking conclusion that cannot be verified.

## 2. Distinguishing identity roles

A privileged access chain typically involves multiple identities. Do not collapse them into a single `username` field.

| Component | Meaning | Example |
| --- | --- | --- |
| Initiating person or subject | Subject starting the request or session | Employee with `user_id=U-142` |
| Authenticated identity | Account verified by the identity provider | `issuer=corp-idp`, `subject=S-882` |
| PAM account | Identity at the access-brokering platform | `pam_user_id=PU-204` |
| Target account | Account used to log into the asset | `root`, `administrator`, `db_ops` |
| Execution identity | Actual identity at the point the action occurs | `root` after elevating from `ops` |
| Automated subject | Workload or task triggering the action | Pipeline `deploy-prod`, run `RUN-82` |
| Business owner | Person or team accountable for management | Database Platform team |

The owner of a service account is not automatically the actor behind every activity of that account. Likewise, the person approving a request is not the person operating inside the session.

In a Linux session, a user may log in as `ops` and then elevate to execute as `root`. Correlation must preserve both the login account and execution account, while preserving linkage back to the original identity if evidence exists. Storing only `effective_user=root` discards most accountability.

For automation, express a separate chain:

```text
triggering person or schedule
  → specific pipeline/job and run
  → workload identity
  → privileged account
  → target asset
  → activity
```

If a task runs on a schedule with no direct human trigger, record that explicitly. Do not replace an automated subject with a repository owner's name merely to fill a field.

## 3. An asset is more than a hostname or IP address

An asset must be identified within its proper identifier namespace and lifecycle. Human-readable names like `db-primary` are helpful for display, yet usually fail as join keys.

Common changes include:

- An IP is reassigned to another host.
- A virtual machine is destroyed and recreated with the same hostname.
- The same host name exists in both production and staging.
- A database is accessed via a logical endpoint while backing nodes change.
- A container or pod is replaced while the service name stays constant.
- A cluster, namespace, and local account share identical names across environments.

Separate at least three concepts:

| Concept | Example | Role |
| --- | --- | --- |
| Asset identifier | `asset_id=A-702`, with source scope | Stable linkage within management systems |
| Lifecycle incarnation identifier | `asset_incarnation=I-03` | Distinguishes recreations of an asset |
| Point-in-time aliases | IP, hostname, DNS, endpoint | Lookup and display at event time |

An identifier issued by a provider or management system also needs scope. For example, a cloud asset key may need to include account or subscription, resource type, and resource ID. Never assume all IDs from all sources are globally unique.

For logical endpoints, store two target levels:

```text
logical_target = database-service/orders-prod
observed_target = database-node/A-702/I-03
```

If only the service endpoint is observed without evidence of the backing node, keep `observed_target` unresolved. Do not pick whichever node is active at investigation time and assign it to a past activity.

## 4. Link model: edges with evidence and validity bounds

Correlation can be pictured as a graph. Each edge must specify source, validity interval, and confirmation level.

```mermaid
flowchart LR
    U[Initiating identity] -->|authenticates| AU[Authentication event]
    AU -->|opens session| PS[PAM session]
    R[Request and approval] -->|grants privilege within validity| PS
    PS -->|uses account| TA[Target account]
    PS -->|connects to| A[Asset and lifecycle]
    PS -->|correlates activity| E[Execution event]
    E -->|observed on| A
    W[Workload or job run] -->|initiates if automation| PS
```

This graph is a data model, not an assertion that every source supplies all edges completely.

For example, a session-open record may confirm `U-142 → PS-481`; a proxy record confirms `PS-481 → A-702`; target-host auditing confirms an execution event belongs to the corresponding connection. Each edge carries different certainty.

A link based on a propagated session number may be stronger than one based solely on IP and temporal proximity. Even so, session numbers still require checking scope, reusability, and issuing source. Matching ID strings from two independent systems do not automatically form a relationship.

A minimal relationship record may include:

```yaml
relation_type: pam_session_to_target
left_id: pam-prod/PS-481
right_id: inventory-prod/A-702/I-03
valid_from: "2026-04-18T02:10:00Z"
valid_to: "2026-04-18T02:25:00Z"
source: pam-proxy-prod
evidence_event_ids:
  - PROXY-E-301
decision: confirmed
reason: connection_id_and_target_binding
```

All IDs and data in this lesson are synthetic. Do not place credentials, access tokens, or secret contents into relationship models.

## 5. Data sources and what each actually proves

Commonly reconciled sources include identity providers, PAM, vaults, execution points, inventory, and access request systems. Each source answers part of the question.

| Source | Can help confirm | Does not self-prove |
| --- | --- | --- |
| Authentication logs | An identity completed an authentication step per recorded mechanism | That identity executed every subsequent command |
| PAM session or proxy | Who opened the session, connection path, recorded account and target | That all child processes were fully observed |
| Vault or credential issuer | Subject received or was authorized to use a credential | Subject definitely used that credential to run a specific command |
| Target host or service audit | Activity observed at execution point | Real person if only a shared account exists |
| Inventory or CMDB | Managed asset relationships, aliases, and owners | Accurate history if only latest state is stored |
| Ticket, JIT/JEA, approvals | Approved privilege scope and duration | Actual activity stayed within permitted scope |

A secret checkout event is evidence of secret issuance or receipt, not direct evidence of execution. An approved session also does not make every action inside that session legitimate.

Separate three analytical questions:

1. **Attribution:** Which subject can the action be linked to?
2. **Authorization context:** At that time, what privileges were active and for what purpose?
3. **Behavior assessment:** Does the activity align with privileges, purpose, and behavioral norms?

Merging all three can cause the system to overlook anomalous actions simply because a valid ticket was found.

## 6. Normalizing events before joining data

Before correlation, standardize field representations while preserving raw data per retention policy.

An illustrative structure:

```yaml
event_id: TARGET-E-908
event_type: privileged_operation
source: target-audit-prod
source_event_id: AUD-33081

event_time: "2026-04-18T02:15:30Z"
ingest_time: "2026-04-18T02:15:36Z"
clock_quality: synchronized

tenant_id: org-lab
environment: production
actor_subject_id: null
pam_session_id: PS-481
connection_id: CONN-221
target_account_id: TA-009
effective_account: root

asset_id: A-702
asset_incarnation: I-03
observed_hostname: db-primary
observed_address: 192.0.2.20

operation_category: service_restart
operation_result: success
raw_evidence_ref: evidence/TARGET-E-908
```

Important normalization principles:

- Keep `event_time` and `ingest_time` separate. Log receipt time does not replace action time.
- Record timezones or normalize to UTC; retain precision and clock-quality metadata if available.
- Distinguish source-observed fields from inferred fields. For example, `observed_hostname` must not be overwritten by the current hostname in CMDB.
- Do not mechanically lowercase all usernames. Case-sensitivity rules depend on identity and target systems.
- Do not join by display name when verified immutable identifiers exist.
- Namespace IDs by organization and source system to prevent collisions.
- Distinguish missing data, not applicable, and conflicting data; do not collapse everything into one hard-to-interpret `unknown` value.

Illustrative fields are not mandatory across all PAM products. Absence of `pam_session_id` on a target host is a situation to handle via supplemental relationships, not a reason to fill in the nearest ID.

## 7. Building user links over time

### 7.1. Use scoped keys

An identity key may be an `issuer + subject` pair from an authentication system or an HR ID managed under an explicit contract. Emails and usernames should still be stored as aliases, yet never assumed to be permanent identities.

Example:

```text
corp-idp / S-882
  → identity-registry / U-142
  → pam-prod / PU-204
```

Every relationship must come from an authoritative source or verified evidence. Never link two accounts simply because they share the prefix before `@`.

### 7.2. Store alias history and state

Suppose an employee changes username from `an.ops` to `an.platform`. Older events must still resolve via the alias active at that time. If `an.ops` is reassigned to someone else, using current directory state to join old logs can misattribute accountability.

A relationship table might contain:

```text
identity_id | alias_namespace | alias_value | valid_from | valid_to
U-142       | corp-login      | an.ops      | T1         | T2
U-142       | corp-login      | an.platform | T2         | open-ended
U-391       | corp-login      | an.ops      | T3         | open-ended
```

Validity intervals should use an explicit convention, such as `[valid_from, valid_to)`: inclusive of start time, exclusive of end time. This convention prevents two relationships from claiming the same event right at a handover boundary.

### 7.3. Do not infer human actors from shared accounts

If two people can use `root`, the `root` field does not distinguish them. Additional evidence is needed, such as PAM sessions, connections, privilege elevation mechanisms, or target-system audits.

When credentials are checked out for use outside a proxy, observability can decrease. The system must express this limitation in attribution results. One person receiving a secret earlier does not rule out another person holding a copy or a workload having usage rights.

### 7.4. Preserve delegation chains

The person initiating a job may not directly execute the target operation. Keep `initiated_by`, `executed_by`, `approved_by`, and `owned_by` relationships separate. This aids investigation and prevents attributing automated activity as manual operation.

## 8. Building asset links over time

Asset correlation typically starts from one of these keys: PAM target ID, platform resource ID, agent ID, network address, or hostname.

A sound workflow includes:

1. Determine the event's source scope and environment.
2. Prefer verified asset IDs or target mappings.
3. Look up asset lifecycle active at `event_time`.
4. If only aliases exist, look up alias history within the exact scope.
5. Retain all candidates when multiple valid matches exist.
6. Record the method and evidence used for resolution.

Example of IP reassignment:

| Time interval | IP | Asset |
| --- | --- | --- |
| 01:00–02:00 | `192.0.2.20` | `A-701/I-01` |
| 02:05–03:00 | `192.0.2.20` | `A-702/I-03` |

An event at 01:40 does not belong to `A-702` merely because current inventory shows the IP attached to that asset. An event at 02:03 falls in a gap with no confirmed mapping; the system should return unresolved.

Do not bridge two validity intervals to fill gaps. Gaps may reflect update lag, unmanaged assets, or periods when no entity actually held the IP.

With NAT or bastions, the source address seen by a target host may be the intermediary's address. Preserve connection chains or corresponding mapping logs. Multiple users passing through the same bastion do not become the same subject.

## 9. Session-based correlation and execution events

A correlation pipeline should move from concrete evidence to weaker relationships, rather than starting with broad time-based joins.

### 9.1. Illustrative processing order

```text
receive event
  → normalize and validate scope
  → deduplicate by appropriate source key
  → find direct link via session/connection ID
  → verify account, asset, lifecycle, and time
  → if missing: build candidate set using supplemental attributes
  → evaluate conflicts and completeness
  → output results with evidence
```

A direct link also needs sanity checking. For example, matching `session_id` with a different tenant or timestamps outside session lifetime indicates a conflict that must not be ignored due to matching IDs.

### 9.2. Time windows are not sole proof

Time windows bound candidates when logs have clock skew or latency. They do not by themselves confirm a relationship.

If sessions A and B both use `root` on one host and both are open at 02:15, joining on `host + account + time` yields two candidates. Picking the session with the closest start time is a heuristic guess, not definitive evidence.

Configure tolerances based on source characteristics, observed clock quality, and event types. Do not apply one large universal window across all systems and treat everything inside as accurate.

### 9.3. Session closure and background tasks

The session-open interval is useful for bounding interactive activity, yet does not cover every task spawned from a session. A process or job may continue after the user exits.

To link post-session activity back to the original session, an appropriate evidence chain over processes, jobs, or transactions is required. Never extend sessions indefinitely, nor attribute all subsequent activity on that account to the recently closed session.

### 9.4. Prevent joins from artificially inflating activity counts

One event joined with two aliases and three session records can yield six rows after a join. That does not mean six actions occurred.

Results should preserve unique `event_id`s and a separate candidate set. Behavioral metrics must count source events or contract-normalized events, never raw intermediate rows from joins.

## 10. Three-source investigation example

Consider the synthetic dataset:

```text
IdP:
AUTH-17 | 02:09:50 | issuer=corp-idp | subject=S-882 | success

PAM:
OPEN-41 | 02:10:00 | user=U-142 | auth=AUTH-17 | session=PS-481
BIND-42 | 02:10:01 | session=PS-481 | connection=CONN-221
        | account=TA-009 | asset=A-702 | incarnation=I-03

Target audit:
EXEC-91 | 02:15:30 | connection=CONN-221 | effective_user=root
        | operation=service_restart | result=success
```

Once sources and ID scopes are verified, the link chain is:

```text
S-882 → U-142 → PS-481 → CONN-221 → EXEC-91
                         └────────→ A-702 / I-03
```

Grounded conclusions:

- `EXEC-91` was observed in the connection bound to `PS-481`.
- The session was opened by `U-142` based on authentication event `AUTH-17`.
- The connection is bound to account `TA-009` and asset `A-702/I-03`.
- The execution account observed by the target was `root`.

This conclusion does not yet answer whether the restart matched approved purpose. Evaluating that requires separately cross-checking the request, JIT/JEA scope, and work conditions.

Now remove the `connection` field from the audit, and add a concurrent session `PS-482` using the same `root` on the same host during that window. Then:

```yaml
event_id: EXEC-91
attribution_state: ambiguous
candidate_sessions:
  - PS-481
  - PS-482
reason: overlapping_sessions_without_execution_binding
```

Do not retain the conclusion "U-142 performed it" simply because that person's session appeared earlier in the data.

## 11. Illustrative algorithm: prioritize evidence, preserve conflicts

The pseudocode below describes decision logic, not configuration for a specific product.

```text
function correlate(event):
    if invalid_scope_or_timestamp(event):
        return unresolved("invalid_or_incomplete_context")

    direct_links = find_verified_execution_bindings(event)

    if has_conflicting_direct_links(direct_links):
        return conflicted(direct_links, "inconsistent_execution_binding")

    if direct_links has one compatible result:
        return confirmed(
            result=direct_links[0],
            evidence=direct_links[0].evidence,
            method="verified_execution_binding"
        )

    candidates = find_candidates(
        tenant=event.tenant,
        environment=event.environment,
        account=event.target_account,
        asset_at_event_time=resolve_asset(event),
        time_constraints=source_specific_time_constraints(event)
    )

    candidates = retain_compatible_candidates_and_reasons(candidates)

    if candidates is empty:
        return unresolved("no_supported_candidate")

    if candidates has more than one result:
        return ambiguous(candidates, "multiple_supported_candidates")

    return inferred(
        result=candidates[0],
        evidence=candidates[0].evidence,
        method="contextual_match",
        limitations="no_direct_execution_binding"
    )
```

A single candidate is not necessarily a confirmed relationship. Data for other candidates may be missing. Thus, the algorithm distinguishes `confirmed` from `inferred`.

Nor should a conflicting direct link be silently dropped to fall back to a weaker inference method and report success. Conflicts are information needing investigation.

## 12. Representing results for investigator verification

A good correlation output preserves the path from conclusion back to sources.

```yaml
event_id: EXEC-91
correlation_state: confirmed
actor:
  identity_id: U-142
  authentication_event_id: AUTH-17
execution:
  pam_session_id: PS-481
  connection_id: CONN-221
  target_account_id: TA-009
  effective_account: root
target:
  asset_id: A-702
  asset_incarnation: I-03
method: verified_execution_binding
evidence_event_ids:
  - AUTH-17
  - OPEN-41
  - BIND-42
  - EXEC-91
limitations:
  - Authorization and business purpose require separate evaluation.
correlation_rule_version: lab-rule-3
evaluated_at: "2026-04-18T02:16:00Z"
```

States such as the following can be used:

| State | Meaning |
| --- | --- |
| `confirmed` | A link chain exists meeting disclosed confirmation criteria |
| `inferred` | A matching candidate exists yet lacks definitive binding evidence |
| `ambiguous` | Multiple candidates remain valid |
| `unresolved` | Insufficient data to form a grounded link |
| `conflicted` | Sources or identifiers yield contradictory conclusions |

These states are an illustrative design and need clear definitions on implementation. There is no universal confidence score scale valid for every system.

If internal scores are used, disclose features, calibrate against verified scenarios, and preserve blocking conditions such as wrong tenant or wrong lifecycle. Do not let additive points from weak signals mask a strong contradiction.

Results must also reflect confirmation level per edge. An asset may be firmly determined while the actor remains ambiguous; a single overall label easily hides that difference.

## 13. From correlation to risk detection in PAM

Correlation turns scattered alerts into an investigable story. Valuable questions include:

- Who performed privileged operations outside granted JIT intervals?
- Is one subject concurrently accessing sensitive assets beyond work scope?
- Is a service account acting interactively when design allows only automation?
- Does an event on a sensitive asset have execution evidence yet lack linkage to a PAM session?
- Does a session granted limited privileges exhibit activity under a stronger execution identity than permitted?
- Is there ongoing activity post-revocation needing tracing via jobs or processes?

Interpret "no PAM session found" carefully. It may indicate uncontrolled access, yet may also result from missing log sources, dropped events, or time skew. Correlation must surface data-quality information inside alerts.

Example:

```text
Detection:
Privileged activity on A-702 could not be linked to a PAM session.

Context:
Target audit is healthy.
PAM source is lagging 18 minutes per pipeline telemetry.

Status:
Awaiting PAM source reconciliation; access bypass not yet concluded.
```

For automated responses such as terminating sessions or revoking privileges, separate policies are required governing confidence, blast radius, and exception handling. A link based solely on a shared IP is insufficient grounds to attribute accountability to a person with certainty.

## 14. Late events, inventory corrections, and reproducibility

Correlation does not finish the moment the first log arrives. Authentication logs, proxies, inventory, and target audits may arrive at different times.

Distinguish between:

- **Valid time:** when the relationship was true in the operational world.
- **Transaction/record time:** when the analysis system learned of that relationship.

For example, the next day inventory confirms the IP moved from `A-701` to `A-702` at 02:05. Initial results can be reconciled, yet a trail must remain showing the conclusion changed due to new evidence.

An updated record should allow answering:

```text
Old result: unresolved
New result: inferred → A-702/I-03
Reason: supplemented IP history from inventory source
New evidence: INV-221
Rule version: lab-rule-3
Re-evaluation timestamp: 2026-04-19T01:00:00Z
```

Do not silently edit conclusions already used in investigations. Retain versions or change history appropriate to the storage mechanism so results can be reproduced as of reporting time.

Late-event handling needs clear bounds and accountability. When data exceeds normal reconciliation windows, route to an investigative queue or controlled historical reconciliation rather than endlessly mutating all old alerts.

## 15. Data quality and privacy

### 15.1. Measure resolution capability, not only alert counts

Useful metrics include share of events with resolved assets, share with resolved actors, ambiguous case count, conflict rate, and arrival latency per source.

Denominators must be explicit. For example:

```text
Confirmed actor rate =
  in-scope events with confirmed actor
  / total in-scope privileged events eligible for evaluation
```

Report separately the number of events dropped due to missing data. Measuring only over successfully resolved sets yields high rates that mask unprocessed logs.

Track by asset, environment, and source. A good aggregate rate hides the fact that a critical database group completely lacks session bindings.

### 15.2. Do not collect secrets to enrich correlation

Needed fields are typically IDs, timestamps, session relationships, accounts, and assets. There is no need to place passwords, tokens, private keys, or full command outputs into relationship tables.

If command contents may contain secrets or personal data, apply redaction policies and access restrictions at the source or before ingestion into analysis systems. Keep references to controlled evidence rather than replicating sensitive data across multiple indices.

Redaction must be recorded so investigators understand limits. Never call a transformed copy intact evidence without describing the transformation.

### 15.3. Protect correlation data itself

The user–account–asset graph can reveal privilege structures and administrative habits. Restrict access on a need-to-know basis, audit lookups, protect integrity, and enforce appropriate retention periods.

Protecting logs and mapping history is part of PAM: if an attacker can alter identity or asset relationships, they can falsify conclusions even while command logs remain intact.

## 16. Practice with synthetic data

You do not need to run privileged commands on live systems to practice this lesson. Build tables or pseudocode with synthetic records.

### 16.1. Input dataset

Create the following logical sets in the lab:

```text
identity_alias:
  U-142 ↔ corp-idp/S-882
  U-391 ↔ corp-idp/S-990

pam_sessions:
  PS-481 | U-142 | TA-009 | A-702/I-03 | 02:10–02:25 | CONN-221
  PS-482 | U-391 | TA-009 | A-702/I-03 | 02:12–02:22 | CONN-222

asset_alias:
  org-lab/prod/192.0.2.20 → A-701/I-01 | 01:00–02:00
  org-lab/prod/192.0.2.20 → A-702/I-03 | 02:05–03:00

target_events:
  E1 | 02:15 | CONN-221 | TA-009 | A-702/I-03
  E2 | 02:16 | none     | TA-009 | 192.0.2.20
  E3 | 01:40 | none     | TA-009 | 192.0.2.20
  E4 | 02:03 | none     | TA-009 | 192.0.2.20
```

Intervals belong to the same day and UTC timezone; apply the half-open interval convention stated earlier.

### 16.2. Expected results

| Event | Asset outcome | Subject outcome | Explanation |
| --- | --- | --- | --- |
| E1 | `A-702/I-03` | `U-142`, confirmed if binding verified | Specific connection links back to session |
| E2 | `A-702/I-03` | `ambiguous` between two sessions | Same account, same target, overlapping session times |
| E3 | `A-701/I-01` | `unresolved` | Historical IP identifies asset, no actor evidence yet |
| E4 | `unresolved` | `unresolved` | Falls within gap in IP history |

Do not assign `E3` to the current asset, and do not assign `E2` to whichever person opened a session most recently.

### 16.3. Test edge cases

Sequentially add these variants:

1. Two tenants share `PS-481`: must separate scopes, never join across tenants.
2. One late-arriving event: use occurrence time to look up aliases, keep receive time separate.
3. Hostname reused: must distinguish asset lifecycles.
4. User changes alias: old logs still resolve to the right historical identity.
5. One event resent: do not count as new activity.
6. Matching session ID yet conflicting asset: mark `conflicted` or source error per contract.
7. Job continues after session closes: link back to session only if a job/process evidence chain exists.
8. PAM source temporarily lost: report missing data, do not assume bypass.

Outputs for each variant must contain candidate set, selection or rejection rationale, evidence references, and conclusion limits. A single `confidence=high` column is insufficient to inspect how the system made decisions.

## 17. Design mistakes to avoid

| Mistake | Consequence | Handling approach |
| --- | --- | --- |
| Using current email or hostname to resolve past logs | Misattributes person or asset | Use scoped identifiers and alias history |
| Equating `root` with the session opener | Loses elevation chains and shared-account tracking | Separate actor, target account, and execution identity |
| Treating secret checkout as execution proof | Attributes beyond evidence | Keep checkout as an authorization or secret-issuance relation |
| Joining by IP and time then picking first result | Produces wrong attribution on overlapping sessions | Retain candidate sets and require supplemental evidence |
| Joining late-arriving logs by ingest time | Links wrong sessions and aliases | Use event time with clock metadata |
| Counting rows after joins | Inflates operation counts | Count event IDs under deduplication rules |
| Retaining only final conclusions | Cannot reproduce investigations | Store method, source, version, and change history |
| Putting raw secret-bearing commands into all tables | Expands data exposure surface | Minimize data and protect evidence |

A useful correlation system is not one that always finds a single person. It is one that distinguishes what is proven, what is inferred, and what needs additional evidence.

## 18. Self-check understanding

After this lesson, explain these points in your own words with examples:

- Why does a command running under `root` not identify the actor?
- When must an asset ID be accompanied by scope and lifecycle version?
- Why does JIT approval not prove a specific operation was performed within intended purpose?
- Why can a single candidate still be only `inferred`?
- When an IP is reassigned, which timestamp must be used to query history?
- How must two overlapping sessions on the same account be represented if execution binding is missing?
- What information must be kept to explain a conclusion that changed after late logs arrived?

In PAM, user and asset correlation connects privileged actions to the identity, session, account, and asset chains active at occurrence time. Its value lies in delivering conclusions with verifiable provenance and explicit limits, aiding behavioral investigation, least-privilege evaluation, JIT/JEA reconciliation, and auditable evidence retention.
