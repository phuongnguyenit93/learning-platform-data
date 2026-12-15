# Lateral movement: detecting lateral movement in PAM environments

## 1. Lesson objectives

Lateral movement is when an actor expands access from a controlled point to other systems, accounts, or trust domains. In privileged administration environments, the concern is not merely an unusual login: a legitimate identity, a credential obtained via the proper workflow, or an active administrative session can also become a link in an intrusion chain.

This lesson belongs to the Threat detection chapter of the Privileged Access Management (PAM) module. The focus is on detecting and investigating access movement across sensitive assets while combining privilege inventory, least privilege, JIT/JEA, vaulting, and session monitoring to shrink blast radius.

After this lesson, learners can:

- Distinguish lateral movement from privilege escalation, remote login, and legitimate multi-host administration.
- Model relationships among requester, execution account, access source, PAM session, and target asset.
- Build detection signals accounting for approvals, baseline behavior, and evidence quality.
- Establish investigation, isolation, and privilege-revocation sequences suited to each identity type.
- Design validation tests using synthetic data, including legitimate access and missing-log scenarios.

Examples below use synthetic asset names, identities, and data. Pseudocode describes defensive logic, not ready-to-run syntax for any specific SIEM or PAM product.

## 2. Understanding lateral movement accurately

### 2.1. Easily confused concepts

| Concept | Primary question | Example in an administrative environment |
|---|---|---|
| Initial access | How did the actor enter the environment? | An admin workstation is compromised |
| Privilege escalation | How did privileges increase within an existing scope? | A regular account gains administrative privileges on the same host |
| Lateral movement | Where did access spread? | From an admin workstation to an app server and then to a database server |
| Remote administration | What remote administrative activity occurred? | An engineer uses SSH to reach an authorized machine |
| Persistence | How is the ability to return maintained? | A new access method appears outside the approved lifecycle |

One action can belong to multiple categories. Using a stronger account on another target host both expands asset scope and changes privilege level. Conversely, a single successful SSH or RDP login is insufficient to conclude malicious lateral movement.

The distinction lies in context: whether the access source is appropriate, which person or workload actually initiated it, how far granted privileges reach, and whether the activity chain exceeds the approved purpose.

### 2.2. Privileges alter blast radius

An administrative credential reused across many hosts creates a dangerous dependency: a compromise at one end can open paths to many others. Similarly, a service account with permissions beyond application needs can become a bridge between functionally isolated zones.

However, do not merely count how many hosts an account accesses. A configuration management system may legitimately touch hundreds of machines; an account appearing on only two machines might cross from a test environment into critical production infrastructure.

Therefore, blast radius must evaluate simultaneously:

1. Number of reachable assets and business functions.
2. Privilege level on each asset.
3. Trust boundaries crossed.
4. Lifetime and reusability of the privilege or credential.
5. Ability to trace actions back to the accountable person or workload.

## 3. Modeling a lateral movement path

### 3.1. Separating requester from execution account

In PAM, the username logging into the admin portal often differs from the account appearing on the target OS:

```text
Requester:              user:linh.ops
Initiating device:      asset:admin-ws-07
Approved request:       grant:G-417
PAM session:            session:P-208
Execution account:      account:prod-admin-23
Approved target:        asset:app-prod-02
Approved action:        restart_application
Timeframe:              09:00–09:20 UTC
```

Grouping logs solely by `prod-admin-23` can merge two independent users into one chain. Grouping solely by `linh.ops` can miss execution steps performed under service accounts or delegated identities.

Investigation records should preserve both source identity and execution identity, along with the relationship type between them. This relationship may be brokered account use, vault secret checkout, delegation, or transitioning to a workload identity. Each type requires its own evidence; matching names or temporal proximity is not enough to prove linkage.

### 3.2. Graph model

An access event can be represented as an attributed edge:

```text
Source S
  --[identity P, protocol R, timestamp T,
     session X, grant G, outcome O, evidence E]-->
Target D
```

A sequence worth investigating:

```text
admin-ws-07
  └─[PAM P-208, approved]─> app-prod-02
                              └─[target-observed source]─> db-prod-01
                                                              └─> backup-core-01
```

A valid first edge does not automatically legitimize subsequent edges. Permission to `app-prod-02` does not mean using that machine itself as a source to reach `db-prod-01` is allowed.

However, a drawable graph is not necessarily a proven intrusion chain. Distinguish:

- **Potential access path:** inferred from permission configurations and connectivity.
- **Observed activity path:** logs show each edge occurred.
- **Firmly linked activity path:** beyond individual edges, evidence ties edges to the right session, process, or identity.

Gaps between these three levels must be stated in reports. Never turn a potential path from inventory data into a conclusion that actual access occurred.

### 3.3. Do not infer paths solely from IP addresses

PAM brokers, bastions, NAT, and proxies can make multiple users appear under the same IP. A legitimate brokered session can also make the IP seen at the target differ from the user's device IP.

Prefer stable asset and session identifiers, combining broker connection logs with target-side logs. When only IP is available, evaluate mapping timeframes, address-allocation sources, and confidence. Do not conclude every access through the same bastion belongs to the same person or that one IP always represents one fixed machine.

## 4. Activity patterns to monitor

| Activity pattern | Observable manifestations | Context to check |
|---|---|---|
| Inter-host admin access | SSH, RDP, or remote admin sessions to new targets | Do source device, target, and change window match? |
| Multi-asset credential use | One account appears on targets outside its usual set | Is the credential shared, extracted outside the broker, or part of centralized management? |
| Tier crossing | Source in app tier accesses identity management or backup systems | Does a policy permit that direction and function? |
| Interactive behavior on service account | Workload identity appears in human-style interactive sessions | Is there an approved maintenance mechanism and accountable owner? |
| Post-PAM-session activity | A previously administered host initiates new privileged connections | Did the old session close; which background tasks remain permitted? |
| Execution on target host | Post-authentication evidence of admin actions or related processes | Does it match purpose, privileges, and session? |
| Cross-environment chaining | Moving from internal workloads to control planes or another cloud account | How are delegation permissions and resource boundaries constrained? |

Administrative protocols or tools are not inherently malicious. The same channel can serve maintenance, automation, or intrusion. A signal is valuable when it explains which behavior stepped outside expected access relationships.

A failed authentication attempt only proves an authentication attempt occurred. A successful one typically proves one access step was reached, not by default that commands ran, data was read, or full host control was gained. Those conclusions require matching evidence.

## 5. Collecting sufficient data to stitch chains

### 5.1. Evidence layers

| Data source | Primary value | Limitations to remember |
|---|---|---|
| PAM requests and approvals | Who requested access, reason, target set, privileges, and timeframe | Approved privileges do not prove all subsequent actions are valid |
| PAM sessions and broker | Maps user, target account, session, and connection path | May miss direct access or activity inside encrypted channels |
| Vault audit | Who or which workload checked out a credential, version, and time | Secret retrieval does not prove on which host it was used |
| Target auth and identity provider | Identity, source, target, authentication outcome | A single event rarely describes full delegation chains or follow-on actions |
| Host or endpoint telemetry | Processes, logon sessions, connections, and admin tasks | Completeness depends on collection config and agent health |
| Network flows or firewalls | Source-target relationships, timestamps, and observed connection outcomes | Network connections alone do not identify humans or prove auth succeeded |
| Platform and control-plane audits | API actions, execution identity, resources, and outcomes | Needs correlation across delegation chains and workload identities |
| Asset and policy inventory | Host role, criticality, trust tier, allowed access paths | Stale data skews risk assessment |

For critical assets, aim for at least two independent perspectives on key steps—such as PAM logs and target-side logs. Two copies of the same event passing through two pipelines are not two independent pieces of evidence.

### 5.2. Normalized data contract

A normalized record should be able to answer "who, from where, to where, using what privilege, when, doing what, known from which source." Simulated example:

```json
{
  "event_id": "evt-006-02",
  "event_time": "2026-05-12T09:08:00Z",
  "ingest_time": "2026-05-12T09:08:06Z",
  "event_kind": "remote_authentication",
  "outcome": "success",
  "actor_id": null,
  "execution_principal_id": "account:prod-admin-23",
  "source_asset_id": "asset:app-prod-02",
  "target_asset_id": "asset:db-prod-01",
  "protocol": "ssh",
  "pam_session_id": null,
  "grant_id": null,
  "evidence_source": "target_auth_audit",
  "source_event_ref": "db-prod-01/auth/771",
  "attribution_confidence": "unresolved"
}
```

In this record, the initiator, PAM session, and grant are undetermined. A `null` value indicates missing mapping, not certainty that access was unauthorized. A correlation step can enrich links later with evidence and confidence, while retaining the original record.

Useful extended fields include tenant or realm ID, device ID, account type, auth method, target logon session, process reference, asset tier, action, and policy version.

Never store passwords, private keys, tokens, or secret contents in correlation events. When linking credential retrieval to usage, use the credential object ID or version from the management system without copying secret values.

### 5.3. Identity and time as baseline conditions

A name like `administrator` can exist independently across many hosts. Identifiers must carry account scope: which host's local account, which domain's account, or which tenant's workload. Display name changes must not break historical linkage.

Keep both occurrence time and ingestion time. Clock skew, late-arriving logs, and pipeline drops can create false orderings. Correlation rules need tolerance windows, late-event ingestion handling, and the ability to update conclusions.

If target logs take several minutes to arrive, an initial alert can carry a "needs verification" state. Never automatically raise certainty simply because a wait timer expired; a timeout is a data-processing condition, not new evidence.

## 6. Distinguishing approved privileges from legitimate activity

A grant should be evaluated against a specific set of conditions:

```text
A grant is valid for an event when:
  right granted principal or valid delegation chain
  AND right execution account or role
  AND right target asset
  AND right source or connection path if required by policy
  AND right action type
  AND within validity timeframe
  AND not revoked under applicable policy
```

This is a conceptual model. Different platforms enforce conditions at different points; detection data must know which conditions are actively enforced and which are checked only post-event.

Comparison should return at least three outcomes:

| Outcome | Meaning | Handling direction |
|---|---|---|
| `MATCH` | Available evidence matches approved scope | Continue evaluating behavior; do not auto-close all alerts |
| `MISMATCH` | Concrete facts contradict approved scope | Specify deviating conditions and evidence |
| `UNKNOWN` | Data insufficient to determine | Seek missing sources; do not convert to `MISMATCH` |

For example, a grant solely for `app-prod-02` for 20 minutes does not cover accessing `db-prod-01`, even with the same account and timeframe. Conversely, if the system has not yet received grant logs, there is insufficient basis to say "no approval exists."

JIT privilege TTL must also be understood precisely. Expiration of grant issuance may block new grants without necessarily tearing down open sessions, already-issued tokens, or started tasks. Understand the actual mechanism to evaluate post-expiration access and revoke the right objects.

A fully matching grant can still be used inside a hijacked session. Therefore, grant matching is one evidence layer; source device, action sequence, and target behavior must still be observed.

## 7. Key detection signals

### 7.1. One source accessing multiple new targets

Detecting a spike in administrative targets from one source or session can help spot scope expansion. Compare against the source's function: an individual admin workstation differs from a central deployment platform.

The unit of analysis should be identity-source-job-role, not identity alone. An account appearing on ten hosts through a known orchestrator means something different from appearing from an app server never meant to act as an admin source.

Alerts should retain the target list, newly seen targets, criticality, and boundaries crossed. An aggregate count alone is insufficient for investigation.

### 7.2. Chained access through an intermediary host

A chain A → B then B → C is notable if B is not authorized as an admin source or C falls outside grant scope. Temporal proximity is only an initial signal.

To raise confidence, look for linkage between the session on B and the connection from B to C—such as logon session IDs, process relationships, or broker evidence. Without linkage, report "two temporally close edges requiring verification" rather than asserting the user at A initiated edge B → C.

### 7.3. Crossing trust boundaries or administrative tiers

A pivot into identity systems, backups, infrastructure orchestration, or control planes may deserve higher priority than connections within the same app server group.

Boundaries are not only subnets. They can be production versus non-production, different tenants, different customer scopes, or assets owned by different admin groups. Policies and inventories must represent boundaries meaningful to the organization.

### 7.4. Service accounts used improperly

Service accounts typically have relatively well-defined sources, targets, and action types. Changes to watch include appearing from a new source, use in interactive sessions, or touching assets outside the workload's function.

Before concluding, check maintenance mechanisms, architectural changes, and valid delegation relationships. Exceptions must be scoped by source, target, action, and expiration; do not exempt all alerts merely because an account belongs to the "service account" group.

### 7.5. Privileged access unmappable to PAM

A successful authentication without a corresponding PAM session can indicate bypassing the broker, direct credential use, or incomplete PAM data linkage.

Alerts must distinguish "verified direct access path" from "mapping not found yet." Check emergency access paths, approved automation, and pipeline health before picking response actions.

### 7.6. Activity continuing after revocation

If an identity continues creating sessions or executing actions after privileges were revoked, pinpoint exactly which object remains valid: existing session, static credential, token, certificate, or target-side permission.

Changing a password does not guarantee closing all sessions and revoking all tokens. Post-revocation verification must observe real activity from appropriate sources rather than relying solely on a "success" response from a management API.

## 8. Building explainable correlation rules

### 8.1. Separating edge detection from chain stitching

An operationally convenient design has two layers:

1. **Access-event layer:** produces normalized records for each attempt, successful access, or administrative action.
2. **Correlation layer:** links records into evidence-backed chains, evaluates authorization scope, and creates investigation cases.

Layer separation avoids treating a network connection as a successful authenticated session. It also allows updating chains when late logs arrive while preserving original events.

The pseudocode below illustrates a rule for chained access:

```text
FOR each successful access event e2:
    validate schema, tenant scope, and asset identifiers
    deduplicate based on source and raw event identifier

    find events e1 such that:
        e1.target_asset_id = e2.source_asset_id
        timestamps fit correlation window and clock skew tolerance

    FOR each candidate pair (e1, e2):
        link = find_linking_evidence(e1, e2)
        authorization = evaluate_authorization_for(e2)
        boundary = evaluate_boundary(e2.source, e2.target)
        baseline = compare_against_verified_behavior()
        quality = assess_telemetry_completeness()

        IF only time proximity or shared account exists:
            record hypothesis, do not assert same actor

        IF investigative conditions are met:
            create or update case containing:
                events and raw references
                proven links
                hypothesized links
                authorization MATCH / MISMATCH / UNKNOWN
                boundaries, critical assets, and impact level
                confidence, missing data, and alert rationale
```

A 15-minute window can illustrate the concept in tests, but is not a universal default for every environment. Too short misses slow activity; too long increases coincidental links. Use multiple windows tailored to job types and update cases as new events arrive.

Never stitch chains across tenants, realms, or account scopes simply because name strings match. Cross-scope relationships require explicit mappings or delegation evidence.

### 8.2. Baselines must have provenance

Common behavior does not automatically mean valid behavior. If all historical access is treated as "normal," an ongoing intrusion could gradually become the baseline.

Build baselines from verified work with accountable owners and defined scopes:

- Source and target sets by admin role or workload.
- Protocols, actions, and privileges needed.
- Operating windows, job cycles, and expected change volume.
- Boundaries that always require extra approval.
- Review dates, data provenance, and exception expirations.

For new identities or assets, mark lack of history. Do not report "no anomaly" simply because there is not enough data to compare.

Verified valid changes should update the baseline rather than letting temporary exceptions silently become permanent access.

### 8.3. Separating impact from confidence

An alert on a critical system may carry high potential impact yet low confidence due to missing source logs. Conversely, a proven out-of-scope access to a test host may have high confidence yet lower impact.

Use two independent axes:

| Axis | Illustrative basis |
|---|---|
| Impact | Target criticality, privilege type, boundaries crossed, and number of systems involved |
| Confidence | Identifier quality, session-linking evidence, log completeness, and authorization check outcome |

Scores, if used, must be prioritization tools calibrated against real operational data. A high total score does not replace stating the specific behavior and evidence.

An organization may prioritize investigating a "high impact, low confidence" alert immediately to gather missing data. That does not mean there are grounds to trigger every automated containment action.

### 8.4. What should an alert record contain?

A useful alert lets the on-call analyst continue investigating without rebuilding full context:

```yaml
alert_type: suspected_lateral_movement
case_id: CASE-LM-006
first_observed_at: "2026-05-12T09:08:00Z"
last_observed_at: "2026-05-12T09:08:03Z"
observed_path:
  - "asset:admin-ws-07 -> asset:app-prod-02"
  - "asset:app-prod-02 -> asset:db-prod-01"
actor_attribution: linked_to_session_with_endpoint_evidence
pam_session_id: "session:P-208"
execution_principal_id: "account:prod-admin-23"
authorization: MISMATCH
mismatch_reason: target_not_in_grant
impact: high
confidence: high
evidence_refs:
  - "pam/session/P-208"
  - "app-prod-02/endpoint/552"
  - "db-prod-01/auth/771"
missing_evidence:
  - "complete command history on database host"
recommended_next_step: "Validate target activity and contain the linked access path"
```

This is an illustrative alert schema, not mandatory product configuration. Here, high confidence comes from the specific linking evidence cited; if only two disconnected authentication logs exist, lower the attribution level.

Preserve rule versions, policy versions, assumptions, and conclusion updates. When new data shifts an alert from `UNKNOWN` to `MATCH`, keep the initial history to explain operational decisions.

## 9. Investigation scenario across a PAM session

### 9.1. Context and initial data

Operations approved Linh to restart an application on `app-prod-02`. Account `prod-admin-23` is an inventoried centralized admin account; in this example, it is not two same-named local accounts on different machines.

Grant `G-417` permits only target `app-prod-02`, registered admin sources, and action `restart_application` from 09:00 to 09:20 UTC. `app-prod-02` is not permitted as an admin jump host to `db-prod-01`.

| Time UTC | Observation | Direct meaning |
|---|---|---|
| 09:01:00 | PAM creates session P-208 from `admin-ws-07` to `app-prod-02` | A session to the approved target exists |
| 09:04:00 | Telemetry logs application restart task | Action matches grant purpose |
| 09:08:00 | `db-prod-01` logs successful auth of `prod-admin-23` from `app-prod-02` | A new access edge exists outside the approved target |
| 09:08:02 | Telemetry on `app-prod-02` links outbound connection to the logon session mapped to P-208 | Raises confidence linking the new edge to the PAM session |
| 09:08:03 | Audit on `db-prod-01` logs subsequent admin activity | Evidence extends beyond authentication |
| 09:09:00 | Correlator emits alert | Verify actions and prevent further scope expansion |

### 9.2. Permitted conclusions

There is sufficient basis to state that administrative activity occurred from `app-prod-02` to `db-prod-01` outside grant `G-417`, and available evidence links this activity to session `P-208`.

There is insufficient basis to claim Linh intentionally acted maliciously. The user's session or device could be hijacked, an unrecorded change could exist, or another issue may need review. Identity linked to a session is an investigative lead, not proof of an individual's intent.

Nor can we yet conclude data was exfiltrated, all database privileges were compromised, or other assets were accessed. Each of those conclusions requires additional evidence sources.

### 9.3. Next verification steps

Investigators must verify the original approval and grant modification history, validate session mapping reliability on `app-prod-02`, pull database-side activity, and determine whether any sessions or credentials remain usable.

Simultaneously, check adjacent activity for the same account, source device, and intermediary asset. Expand scope based on new evidence rather than assuming every access by that account over several days belongs to the same incident.

If telemetry only shows A → B and B → C without session linkage, narrow the conclusion to "observed two edges consistent with a lateral movement hypothesis." Lacking linking evidence affects attribution confidence, but does not erase independently proven source-target policy violations.

## 10. Reducing false positives while preserving detection

### 10.1. Bulk administration and automated deployment

A deployment platform may touch many hosts in a short period. Verify workload identity, orchestrating source, target set, deployment schedule, and task type before treating high target counts as anomalous.

A proper exception might be "deployment workload X, from source Y, to host group Z, for action R, within window T." An exception saying "account X is always exempt" blinds detection if the same account is used from another source.

### 10.2. Maintenance through a shared bastion

Multiple admins may appear under the same bastion IP. Use broker mappings or bastion logon sessions to separate them. When that data is unavailable, keep attribution bounded in alerts; do not pick the first user seen in logs and blame all activity on them.

### 10.3. Emergency access

Break-glass workflows can produce non-standard paths. Still, require emergency mechanism IDs, activation events, accountable owners, scope, expiration, and post-use review.

A self-reported "emergency" label field from the caller is insufficient to validate an exception. Cross-check the authoritative source for emergency workflows.

### 10.4. Missing logs and address changes

Lost collectors, faulty asset mappings, or late logs can create "outside PAM" signals. Telemetry health status should be surfaced inside alerts as a data-quality component.

Do not disable all detection when one log source drops. Continue alerting on proven edges while clearly stating that privilege or identity verification is `UNKNOWN`.

## 11. How does PAM prevent and aid detection?

| Control | Effect on lateral movement | Limitations requiring extra design |
|---|---|---|
| Account inventory and ownership | Clarifies where an identity is permitted to operate | Stale inventory or unmanaged accounts create blind spots |
| Least privilege | Shrinks privileges and reachable asset sets | Small permissions combined across relationships can still open paths |
| Administrative tiering | Limits access paths between trust levels | Must enforce source, target, and actual identity |
| JIT | Reduces duration high privileges remain active | Must handle open sessions, tokens, and derived rights upon expiry |
| JEA | Restricts administrative actions to those needed | Action sets must be designed and validated against business needs |
| Vault and credential rotation | Governs secret issuance and shrinks reuse windows | Extracted secrets, open sessions, and alternate auth mechanisms still need attention |
| Broker and session recording | Provides control points and traceable evidence | Bypass paths, unobserved channels, and hijacked sessions can still occur |
| Segmentation and dedicated admin paths | Narrows connectivity from compromised assets | Allowed connections still need identity and action controls |

Good design lowers both likelihood and investigation cost. For instance, per-asset credentials and per-session grants narrow blast radius, while stable mappings between humans and execution accounts speed up tracing activity chains.

Never treat "PAM deployed" as proof every admin path traverses PAM. Verify whether direct paths, local accounts, automation, and emergency mechanisms are inside control scope.

## 12. Responding to suspected lateral movement

### 12.1. Prioritize stopping spread and preserving evidence

Actual order depends on urgency. If activity is actively hitting critical assets, isolation may have to execute immediately per approved playbook while collecting evidence as feasible.

Tasks to assign clearly:

1. Verify the alert, timestamps, assets, and proven links.
2. Preserve raw logs, grant audits, session mappings, and event references.
3. Block related access paths or sessions across the identified scope.
4. Revoke privileges and authentication material still capable of use.
5. Expand investigation to edges or identities with supporting evidence.
6. Verify response actions actually took effect.

Evidence records should include collection source, collecting person or system, timestamp, data timeframe, integrity checksums, and case access controls. Never put secrets into investigation tickets.

### 12.2. Selecting the right revocation targets

| Target | Questions to answer |
|---|---|
| PAM session | Were existing sessions terminated, or were only new sessions blocked? |
| User account | Is temporary suspension, reauthentication, or source-device remediation needed? |
| Static credentials | Which systems use them and in what safe sequence can they be updated? |
| Tokens or certificates | Is revocation supported or must expiration be waited out; which sessions remain live? |
| JIT privileges or temporary roles | Have target-system permissions actually been removed and verified? |
| Service accounts | Which workloads are impacted; is there a safe credential swap and recovery check? |
| Intermediary assets | Which admin paths, hosts, or segments must be isolated to block the next edge? |

Especially for service accounts, rotating credentials blindly without knowing dependencies can cause outages and obscure investigative trails. Revocation scope must rest on evidence and workload recovery plans; this does not preclude emergency action when playbooks demand stopping active harm.

### 12.3. Post-response verification

A "success" response from a management system only proves the control command was processed at some level. Also inspect session state, target-side privileges, and subsequent authentications or actions.

Verify legitimate service access post-change, monitor alternate paths, and document any remaining exposure windows. Never close an incident solely because a credential was rotated.

## 13. Practice exercise with synthetic data

This exercise requires only synthetic records in tables or an analytics sandbox. Do not perform lateral movement on live systems.

### 13.1. Preparing the model

Model four asset groups: admin workstations, application servers, database servers, and backup systems. Each asset has an identifier, trust tier, and owner. Each identity has an account type, valid sources, target set, and needed privileges.

Define access events with timestamp, source, target, execution account, outcome, session, and evidence reference. Keep approval data separate from activity data to test all three states: `MATCH`, `MISMATCH`, and `UNKNOWN`.

### 13.2. Minimum scenario set

| Scenario | Synthetic facts | Expected result |
|---|---|---|
| Legitimate admin | Source, target, account, action, and time all match grant | `MATCH`; do not label intrusion solely for using admin protocol |
| Exceeding approved target | Session to app server spawns new edge to database server outside grant | `MISMATCH` on new edge; attribution reflects linking evidence |
| Two sessions via same bastion | Two users share one broker IP but have separate sessions | Do not merge into one actor based on IP alone |
| Late approval log | Access succeeds; grant appears in pipeline later | Initially `UNKNOWN`, updates to `MATCH` when evidence arrives; retain history |
| Service account within role | Backup workload accesses multiple targets within approved scope | Do not treat fan-out alone as intrusion |
| Service account from wrong source | Same identity appears from user workstation outside allowed sources | Clearly flag source violation and check action evidence |
| Session matches grant but suspected hijacked | Valid grant, anomalous device signal or actions | Do not close alert simply because `MATCH` |
| Activity after revocation | Privilege removed yet existing session continues acting | Identify object still active and require post-revocation check |
| Out-of-order log ingestion | Event B → C arrives before A → B | Correlate by event time and update once data completes |
| Two local accounts with same name | Identical account names on two independent hosts | Never assume one shared credential or single identity |

### 13.3. Deliverables to complete

Build an alert record for each investigative scenario. The record must show which edges were observed, which links are proven, which privilege condition deviated, what information is missing, and the next verification step.

For legitimate cases, explain specifically why the data matches scope. For missing-log cases, keep `UNKNOWN` instead of inventing false certainty.

Finally, replay the same event multiple times and feed late logs. The desired outcome is a case updated with preserved history—not flooded duplicate incidents or arbitrary actor reassignments.

## 14. Evaluating detection effectiveness

Measure effectiveness by visibility and handling quality rather than alert counts alone:

- **Telemetry coverage:** percentage of in-scope assets or admin paths with required log sources; denominator must rest on a defined inventory.
- **Session attribution rate:** percentage of privileged access events linkable to the right human or workload with proper evidence.
- **Detection latency:** time from first observable qualifying event to alert; track log ingestion delay separately.
- **Triaged alert quality:** ratio of actionable alerts among investigated cases, plus common noise drivers.
- **Revocation effectiveness:** time from response decision to verified invalidation of related privileges, sessions, and credentials per response goals.
- **Case completeness:** percentage of cases with raw evidence, conclusion rationale, and status-change history.

Precision on triaged alerts does not tell you how much activity the system missed. To uncover blind spots, run approved test scenarios, replay labeled datasets, and audit paths lacking telemetry.

When actual compromise time is unknown, do not label the first log timestamp as incident start time. State clearly whether the metric measures "first observed" or "first sufficient detection evidence."

## 15. Self-check questions

1. Why is a single successful SSH login insufficient to prove malicious lateral movement?
2. Does a valid grant for an application server cover a follow-on access to a database server?
3. What extra evidence is needed before attributing two accesses through the same bastion IP to the same user?
4. What is the difference between `MISMATCH` and `UNKNOWN` during authorization checks?
5. Why does rotating credentials not guarantee all active sessions were revoked?
6. How do you prevent baselines from learning ongoing intrusion activity?
7. When can you state path A → B → C was observed versus having two unlinked edges?
8. Along which dimensions should exceptions for bulk-management workloads be constrained?

Points to cover in answers: authentication outcomes differ from intent and actions; privileges must match exact scope; IP is not identity; missing data is not proof of violation; sessions, tokens, and credentials have separate lifecycles; baselines need verified sources; chain attribution requires linking evidence; exceptions must constrain source, target, action, timeframe, and owner.

## 16. Takeaways for application

Detecting lateral movement in PAM starts with expected access relationships and observed activity edges. An alert's value lies in pinpointing scope deviations, attributing identities, and explaining evidence boundaries.

Strong inventory, least privilege, just-in-time grants, controlled admin paths, and credential lifecycle management shrink usable pathways. Telemetry with stable identifiers, three-state grant matching, and post-revocation verification enable operations teams to spot, investigate, and block paths that still emerge.
