# RACI for PAM

In Privileged Access Management (PAM), an operational incident can start from an accountability gap: the PAM team assumes the application owner validates permissions, the application owner thinks security already checked them, and an administrative account persists with nobody deciding whether it should stay.

**RACI** clarifies who executes, who holds ultimate accountability, who must be consulted, and who must be informed for each activity. For PAM, this matrix must connect account inventory, ownership confirmation, least privilege grants, JIT/JEA, vault management, credential rotation, session monitoring, auditing, and incident response.

This lesson belongs to the **Governance** chapter and focuses on administrative accounts, service accounts, and sensitive infrastructure. The roles and matrices below are design templates to adapt per organization, not a mandatory accountability structure or configuration of any PAM product.

## 1. Learning outcomes

After this lesson, you can:

- Interpret the four components R, A, C, and I accurately and distinguish accountability from technical access rights.
- Break a PAM process into activities with outputs clear enough to assign.
- Build a matrix with exactly one A per activity and no missing performers.
- Handle one person holding multiple roles, absent approvers, or invalid owners.
- Link RACI to workflows, evidence, and escalation paths in live operations.

## 2. Understanding R, A, C, and I properly

| Letter | Meaning | Question to answer |
| --- | --- | --- |
| R — Responsible | Person or team directly executing the work | Who produces the output or performs the action? |
| A — Accountable | Single point ultimately accountable for the activity outcome | Who must ensure completion and handle shortfalls? |
| C — Consulted | Party consulted before or during decision-making | Whose input is needed to get it right and understand impact? |
| I — Informed | Party notified of decisions or outcomes | Who needs to know to coordinate or monitor? |

In this lesson’s model, **each activity has exactly one A and at least one R**. Multiple Rs may exist when work spans teams, provided scopes and handoffs are stated. One role may be both A and R if doing so does not violate separation-of-duties requirements.

C involves two-way communication to gather required input. I is primarily notification; being on a notification list confers no veto power or approval authority.

### 2.1. A does not mean holding all technical rights

A resource owner may be accountable for deciding access scope without needing to know administrative passwords. An account owner may be accountable for account existence need without being allowed to self-approve their own privileged requests.

RACI describes organizational accountability. Rights to call APIs, read secrets, edit policies, or open sessions must be governed separately via authorization, authentication, and approval controls.

```text
RACI: who is accountable for the activity?
Authorization: who may execute operations on the system?
Workflow: which decisions and steps does a request traverse?
Evidence: what proves decisions and actions occurred?
```

All four layers must align. Editing a cell in a matrix does not alter permission configurations on target systems.

### 2.2. One A does not override other authorities

If a request spans deciding account need, deciding resource access scope, and accepting a risk exception, those are distinct activities. Each activity needs its own A with matching authority.

Do not collapse an entire process into one row and assign multiple As to show multi-team involvement. That blurs decision boundaries. Split the activities and specify conditions before the next step may start.

## 3. Selecting the right roles before building a matrix

The codes below are used consistently throughout this lesson. When applying them, map them to actual organizational units and authorized individuals.

| Code | Role | Primary scope |
| --- | --- | --- |
| GOV | PAM program/policy owner | Program scope, accountability rules, and coordinating gaps |
| AO | Account owner | Purpose, existence need, and account lifecycle |
| RO | Resource owner | Conditions and scope of impact on target resources |
| TECH | Technical owner/service operations team | Application dependencies, technical correctness, and service recovery |
| OPS | IAM/PAM operations team | Operating assigned account, vault, session, and provisioning/revocation mechanisms |
| SEC | Security/monitoring team | Risk analysis, monitoring, and supporting anomaly response |
| REQ | Requester or requesting subject | Providing business need and performing work within granted scope |
| APP | Delegated approver | Deciding access within authority delegated by RO or corresponding policy |
| IC | Designated incident coordinator | Coordinating incident decisions and response actions per process |
| RISK | Risk acceptance authority | Deciding exceptions within organizationally delegated scope |
| REV | Independent reviewer/assessor | Evaluating evidence and reaching conclusions with appropriate independence |

Do not assume OPS is the business owner of every account in the vault. Do not assume SEC holds authority to accept every risk simply because they understand security. Decision authority must derive from organizational delegation.

One person may be both AO and TECH for a service. One team may handle both OPS and SEC in a small organization. Such overlaps must be governed at the identity and action level, not merely by differing role names in a table.

## 4. Splitting activities by verifiable outcomes

A row like “manage privileged accounts” is too broad because it bundles many decisions and actions. Split it into clear outputs:

```text
Confirm existence need
  -> output: purpose and owner confirmed

Approve privilege scope
  -> output: capabilities, resources, and conditions approved

Implement approved privileges
  -> output: actual configuration matches approval record

Revoke at expiration
  -> output: privileges inactive across target scope, or unverified status recorded

Independent review
  -> output: conclusions, findings, and required remediation
```

For each activity, add input conditions, profile-based deadlines, evidence sources, and escalation paths. RACI does not replace runbooks, yet must clarify who owns outcomes when a runbook fails.

### When multiple Rs exist

For example, TECH and OPS collaborate on credential rotation:

- TECH identifies consumers, update methods, impact, and service verification.
- OPS executes assigned credential/vault tasks and logs results.
- The activity’s A ensures coordination, error handling, and prevents closing while consumers remain unknown.

“Multiple Rs” must never mean each party waits for the other to start. Designate a coordinator or intake point in the workflow.

## 5. Matrix for account inventory and lifecycle

In these tables, column A contains only one role. A role appearing in both A and R is both ultimately accountable and executing its corresponding part. C/I lists can be tailored to avoid noisy alerts or sensitive data exposure.

| ID | Activity and output | A | R | C | I |
| --- | --- | --- | --- | --- | --- |
| L1 | Maintain PAM program scope and accountability rules | GOV | GOV, SEC | OPS, AO, RO, TECH | Applicable units |
| L2 | Discover, identify, and record in-scope accounts | GOV | OPS | TECH, RO, SEC | AO if identified |
| L3 | Confirm existence need and accept account ownership | AO | AO, TECH | RO, SEC | OPS, GOV |
| L4 | Confirm required privilege scope on resources | RO | TECH, AO | OPS, SEC | GOV |
| L5 | Provision accounts/privileges matching approved profile | OPS | OPS | TECH, RO | AO, SEC |
| L6 | Confirm end of account usage need | AO | AO, TECH | RO, SEC | OPS |
| L7 | Execute revocation per valid decision and record outcome | OPS | OPS, TECH | RO, SEC | AO |
| L8 | Coordinate handling of accounts lacking valid owner | GOV | OPS, TECH | RO, SEC | Related service owners |

### Explaining critical boundaries

**L2 and L3:** discovering an ownerless account still requires a coordinated owner. Do not block L2 on a non-existent AO. Once a candidate owner is found, verify authority and acceptance before marking L3 complete.

**L4 and L5:** RO is accountable for approved privilege scope on resources. OPS is accountable for implementing that exact decision. OPS must not expand rights “to make it work” and treat that as routine implementation.

**L6 and L7:** AO confirms need has ended; OPS/TECH execute revocation and verify. An email saying “no longer used” does not prove target principals, credentials, and sessions lost validity.

**L8:** GOV owns resolving coordination gaps rather than becoming permanent business owner. If interim responsibility is assigned, record scope, duration, and proper approval.

Mandatory actions from HR events or incident response must follow respective policies. Do not let searching for an AO indefinitely delay an authorized revocation decision.

## 6. Matrix for privilege usage and PAM operations

| ID | Activity and output | A | R | C | I |
| --- | --- | --- | --- | --- | --- |
| O1 | Submit access request with valid purpose, target, and timeframe | REQ | REQ | TECH | AO, RO |
| O2 | Decide access within delegated authority | RO | APP | TECH, SEC when required by conditions | REQ, OPS |
| O3 | Activate JIT privileges/sessions per valid decision | OPS | OPS | TECH | REQ, APP |
| O4 | Rotate credentials assessing dependencies and service outcomes | TECH | TECH, OPS | AO, RO | SEC |
| O5 | Collect, protect, and forward evidence to managed store | OPS | OPS | SEC, TECH | GOV |
| O6 | Monitor, triage, and handle anomalous access signals | SEC | SEC | OPS, TECH | AO, RO per scope |
| O7 | Revoke privileges/sessions at expiration and verify outcomes | OPS | OPS, TECH | SEC | REQ, AO, RO |
| O8 | Periodically review remaining needed privileges on resources | RO | AO, TECH | OPS, SEC | GOV |

### O2: delegated approval still has boundaries

APP executes decisions within authority delegated by RO or equivalent policy; RO holds ultimate accountability for this activity in the sample matrix.

That does not mean every request requires two separate clicks from RO and APP. Workflows must specify who decides each case. When multi-level approval is required, state separate conditions and duties rather than inferring them from headcount in RACI.

If RO decides directly, the person holding RO also performs O2’s R. Either way, verify the approver is not the requester when independence is required, and that the decision stays within authorized resources, capabilities, and time limits.

### O3: OPS enforces decisions, not replaces them

OPS may operate automated activation mechanisms. RACI must still identify who is accountable when that mechanism grants excessive rights or skips checks.

If a request fails technically, OPS must not switch to a full-admin account outside the approved record. Scope changes must return to proper authority or a defined emergency path.

### O4: rotation does not end at the vault

TECH is accountable for coordinating consumer checks, app updates, caches, long-lived connections, and service checks. OPS executes assigned secret/vault steps and supplies evidence.

Specify who confirms old credentials lose validity, who confirms workloads run properly, and who decides rollback on failure. A vault success event alone cannot close all of O4.

### O5 and O6: having logs differs from handling them

OPS owns operating the assigned collection pipeline and protecting evidence. SEC owns analyzing and handling signals per procedure. If a logging pipeline breaks, do not shift full blame onto analysts; if logs exist yet alerts go unhandled, inspect activity O6.

Retention limits, evidence viewing rights, and secret filtering must appear in relevant policies. Being I does not grant access to read every session recording or sensitive record.

### O7: revocation requires a trustworthy outcome

Distinguish requested expiration, dispatched revocation action, and actual loss of effective privilege. When unconfirmed, OPS retains unverified status, coordinates with TECH/SEC, and escalates per profile—never closing solely because a timeout elapsed.

Routine technical checks by OPS do not replace independent review. Activities requiring separation between implementer and verifier must reflect that in workflows and detailed matrices.

## 7. Matrix for exceptions, incidents, and independent review

| ID | Activity and output | A | R | C | I |
| --- | --- | --- | --- | --- | --- |
| G1 | Decide risk exception with scope and expiration | RISK | AO, TECH prepare record | RO, SEC, OPS | GOV and relevant implementers |
| G2 | Coordinate containment and privileged incident response | IC | SEC, OPS, TECH | AO, RO | GOV, RISK by severity |
| G3 | Coordinate break-glass usage per emergency policy | IC | OPS, TECH | RO, SEC if reachable | AO, GOV |
| G4 | Independently review evidence and reach assessment conclusion | REV | REV | AO, RO, TECH, OPS, SEC | GOV, RISK per scope |

### Exceptions are more than technical approval

In G1, AO/TECH document need, constraints, impact, compensating controls, and remediation plan. SEC advises on risk; RISK decides within delegated authority.

Risk acceptance does not automatically grant permissions across resources. If an exception entails access scope changes, RO decisions and corresponding enforcement still apply. Because these are separate activities, do not add multiple As to one row.

### Emergency authority must be pre-defined

G2 and G3 apply only where the organization designates ICs and corresponding delegation. A RACI table does not empower anyone to declare themselves coordinator and bypass controls.

If response procedures require emergency decisions when a C party is unreachable, define criteria, scope, and evidence for that case. Never turn an unreachable person into an absolute blocker without designing a fallback.

Break-glass must preserve actual user identity, rationale, timeframe, scope, and post-use review. Post-event review does not replace authorization required at usage time unless emergency policy explicitly defines that mechanism.

### Independence must be evaluated at human level

G4 uses REV to separate assessment conclusions from those implementing controls. If the same person both implements and acts as REV, different column names create no independence.

In small organizations, reviewers from another team, supervisory checks, or approved compensating controls may be needed. Document limits and rationale rather than claiming formalistic independence.

## 8. Mapping RACI to real people and workflows

### 8.1. Roles must resolve by scope

`RO` is not one person organization-wide. Role holders depend on resource, environment, business unit, and time. `AO` must likewise link to exact principals and account lifecycles.

A mapping record should contain:

```text
Organizational role
Resource/account scope
Designated person or group
Current reachable accountable person
Authority source and acceptance evidence
Validity period
Backup delegate and delegation limits
Escalation path
```

A group mailbox is merely a contact channel without work assignment and accountability tracking. A multi-member group still needs clarity on who picks up work and who holds decision authority for specific tasks.

### 8.2. Resolving from authoritative sources

Workflows must fetch approvers and authority scope from managed sources. Never trust `approver_id`, `owner_id`, or environment labels submitted by the requester without verification.

The pseudocode below illustrates the concept only, not production code:

```text
subject = authenticated_subject()
request = validate_request_schema(input)
targets = resolve_verified_targets(request.target_ids)

role_mapping = load_authorized_role_mapping(targets, current_time)
approver = select_valid_delegate(role_mapping, request)

require(approver.authority_covers(request.action, targets, request.time_window))
require_separation_of_duties(subject, approver, applicable_policy)

record_request_and_routing(subject, request, role_mapping.version)
route_to_approval(approver, request)
```

If request scope spans multiple ROs, split into per-resource decisions or use an approved cross-scope delegation mechanism. Never pick one RO arbitrarily and assume authority over all targets.

### 8.3. Workflows must preserve per-role trails

Each execution should link:

- RACI activity ID and applicable matrix version.
- Identities of requester, decision-maker, and actual performer.
- Account, capability, resource, and timeframe involved.
- Delegation source, decision, configuration change, and target outcome.
- Unverified items, escalations, and next recipient.

Do not copy the entire matrix into every event. Reference the version and store sufficient context to explain who held which role at action time.

### 8.4. Absent owners and responsibility handovers

Backups act only within valid delegated scope. Do not randomly pick whoever is online or approved a prior request.

When AO/RO transfers roles, update mappings and execute handover with acceptance. If the former holder is no longer valid and no replacement exists, surface the gap and escalate rather than keeping them listed as A to make the table look complete.

RACI must show intake points for gaps. For ownerless accounts, activity L8 ensures coordination accountability without pretending a business owner exists.

## 9. Example: JIT request on a production database

An on-call engineer needs to perform a defined maintenance task on a production database for 20 minutes. This number illustrates the scenario only, not a universal duration across environments.

### Normal flow

1. **O1:** REQ specifies task, target, duration, and rationale. TECH is consulted if technical impact needs clarification.
2. **O2:** APP resolves from RO’s authority source, checking scope and conflicts with REQ. RO remains ultimately accountable for the decision mechanism within their scope.
3. **O3:** OPS or OPS-run automation activates capabilities only on approved targets for the granted window.
4. **O5/O6:** evidence is collected; SEC monitors signals under monitoring workflows.
5. **O7:** at expiration, OPS/TECH verify termination, including relevant tokens or sessions per platform capability. Unverified parts remain open tasks.

### When the on-call engineer is also a PAM admin

That person may act as REQ while belonging to OPS. This does not permit them to edit workflows to become APP or alter request targets.

Control permissions to edit policies, approver mappings, and enforcement configurations. Where policy requires independence, another authorized person must decide access. Logs must record the real individual identity rather than merely “PAM team.”

### When revocation is unconfirmed

PAM reports activation ended, yet a database connection can still execute tasks. OPS must not close O7 solely on PAM’s notice. TECH determines session/token behavior, SEC supports risk evaluation, and the item escalates per profile.

If elevated to an incident, IC assumes G2 coordination accountability. That does not erase O7 history or turn an unverified result into revoked; workflows must link operational tasks and incident records.
