# Hands-on Project: Building an Evidence-Backed Incident Runbook for Security Assurance

## 1. Prompt and Required Deliverables

In system operations, a security alert is useful only when the responsible team knows **when to trigger a response, who makes decisions, what to inspect, which actions are permitted, and what evidence confirms the system has returned to an acceptable state**. An incident runbook translates those requirements into an executable, verifiable, and improvable sequence of actions.

This project belongs to the `SECURITY_SECURITY_ASSURANCE` module: learning how to prove a system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation. Consequently, the runbook built here must serve **both incident response and assurance**: preserving evidence provenance, linking decisions to risks/controls, tracking remediations, and verifying effectiveness post-recovery.

**Assignment:** design, rehearse, and evaluate a runbook for a scenario involving **a suspected API authorization flaw allowing users to read order data belonging to another tenant**. The exercise uses a simulated system, accounts, and fictional data. Do not test against production services or read real customer data.

Deliverables:

1. A versioned **incident runbook** with owner, triggers, applicability conditions, and decision steps.
2. A role/authority and communications matrix covering both confirmed and uncertain incidents.
3. A list of data sources and an **evidence package** capable of reconstructing events.
4. An impact classification table, containment/recovery options, and verification criteria.
5. An illustrative **decision log** linked to changes/releases, findings, and risks/controls.
6. A **tabletop exercise** scenario with pass/fail outcomes, discovered gaps, and improvement proposals.

Upon completion, learners must be able to answer: "Given an authorization-flaw signal, how do we prove we investigated properly, bounded the risk, recovered with verification, and retained audit-ready records?"

### Learning Criteria

- Write procedures with explicit inputs, responsibilities, execution steps, decisions, and outputs.
- Distinguish **signal**, **security finding**, **incident**, and **risk**; never treat every alert as a confirmed incident.
- Include escalation mechanisms based on impact and confidence, including loss of monitoring telemetry.
- Never instruct responders to perform dangerous or unauthorized actions unilaterally.
- Design evidence with timestamps, sources, assets/versions, access controls, and decision history.
- Verify each condition separately: blocking unauthorized access, preserving legitimate access, and restoring monitoring.
- Rehearse the runbook, uncover at least one gap, and update it to a new version.

## 2. How Does an Incident Runbook Differ from Plans, Playbooks, and SOPs?

An **Incident response plan** sets the organizational program: goals, principles, command structure, communication channels, authority, legal coordination, and cross-team interfaces. An **Incident runbook** operationalizes a specific scenario or group of scenarios into conditional steps, evidence, roles, and stop criteria. A **Playbook** usually covers an attack category and may encompass one or more runbooks. An **SOP** details how to execute a standard technical task. Naming varies across organizations; clarity of content and scope is what matters.

| Document | Question answered | Example in this exercise |
| --- | --- | --- |
| Incident response plan | Who can declare an incident? When to escalate and communicate? | Organizational procedure for potential data exposure |
| Playbook | For suspected unauthorized access, which response branches apply? | Unauthorized data access playbook |
| **Incident runbook** | Which step-by-step actions verify, isolate, recover, and close the loop? | `IR-RB-AUTHZ-001` for cross-tenant API access |
| Technical SOP | How to pull logs, read gateway config, or run safe checks? | SOP for read-only inspection of routes/policies |
| Evidence template | What must be saved so others can reconstruct conclusions? | Event IDs, test IDs, decision IDs, artifact digests |

A good runbook is an **actionable document**, not a glossary lesson. Each step should state: *trigger condition → actor → permitted action → data to record → transition criteria*.

## 3. Simulated System Context and Assumptions

Use a fictional product named `orders-demo` with the following architecture:

```mermaid
flowchart LR
    A["Tenant A users"] --> G["API Gateway"]
    B["Tenant B users"] --> G
    G --> O["orders-api"]
    O --> I["Identity / authorization service"]
    O --> D[("Orders database - synthetic")]
    O --> L["Audit event producer"]
    G --> L
    L --> S["Log pipeline / SIEM demo"]
    C["CI/CD demo"] --> O
    C --> G
```

- **Environment:** `lab-staging`; entirely fictional data.
- **Key assets:** `asset-orders-api`, `asset-api-gateway`, `asset-orders-db`, `asset-identity-service`, `asset-audit-log`.
- **Data:** `ord-A001` owned by Tenant A and `ord-B002` owned by Tenant B.
- **Requirement:** a Tenant A principal must not read Tenant B's order contents; the system may return `403 Forbidden` or `404 Not Found` per API contract.
- **Trigger signal:** a negative authorization test reports a request from A to `ord-B002` returning `200 OK` with synthetic data.
- **Related event:** a new API/gateway release was recently deployed; not yet confirmed as the root cause.
- **Recovery process:** a previously verified stable group exists, configs are versioned, and lab rollback/forward-fix options are prepared.

### Links to Risks and Controls

| Illustrative ID | Objective/scenario | Expected assurance evidence |
| --- | --- | --- |
| `OBJ-CONF-01` | Protect order data confidentiality across tenants | Access control tests, authz design, and audits |
| `RISK-AUTHZ-01` | Broken authorization can expose another tenant's data | Scope, exploitability, blast radius, and exposure assessment |
| `CTRL-AUTHZ-02` | Enforce server-side object/tenant authorization | Negative tests, policy readbacks, runtime verification |
| `CTRL-LOG-03` | Critical data access requires an audit trail | Event IDs, ingestion verification, policy-based retention |
| `CTRL-REL-05` | Only verified versions may be promoted | Build/release IDs, artifact digests, change approvals, and deployment verification |

All IDs and architectures here are examples. Real environments require cross-checking organizational asset inventories, data classifications, control frameworks, existing runbooks, and authority matrices.

## 4. Preparing for the Project

### 4.1. Tools and Information Sources

This exercise can run on paper/tabletop or against a prebuilt mock API. Minimum tools needed:

- Markdown editor for the runbook and forms.
- A tracker for incident cases, decision records, and remediation tasks (can be simulated in tables).
- A set of **synthetic logs** containing the events illustrated below.
- Asset/dependency diagrams, control mappings, and pass/fail criteria.
- A simulated evidence store with permissions, versioning, and IDs.
- If a lab API is available, `curl` or equivalent hitting **authorized test endpoints only**.

No connections to customer environments, real tokens, disabling WAFs, or production IAM changes are needed to finish the exercise.

### 4.2. Participant Roles

At minimum assign **incident commander**, **service investigator**, **platform operator**, **security assurance reviewer**, and **scribe/evidence custodian**. One person may wear multiple hats in the exercise, yet evaluations must distinguish who holds **approval authority** from who **executes**.

Assign a **facilitator** to inject twists during the tabletop and note ambiguous steps. Where an organization has legal, privacy, or communications workflows, the runbook must name escalation points without inventing legal notification duties absent from context.

### 4.3. Prerequisites to Verify

Before rehearsing, confirm service owner lists, latest release versions, safe log-reading methods, authorized contact channels, deployment permission matrices, and verifiable recovery options. If a prerequisite does not exist, record it as a **prerequisite gap** and update the runbook; never write steps assuming everyone holds admin rights.

## 5. Designing Trigger and Triage Criteria

The runbook starts from a **signal**, yet analysis must confirm whether an authorization flaw actually exists.

| Input type | Example | First action |
| --- | --- | --- |
| Failed negative authorization test | A reads B's order in a synthetic test | Inspect principal, endpoint, cache, response, and revision |
| SIEM detects abnormal requests | Spike in requests to cross-tenant object IDs | Validate event, analyze identity and scope |
| User/partner report | User sees data not belonging to them | Protect report details, route to safe verification and impact assessment |
| Code/release diff alters authz | New route drops tenant check | Reconcile runtime, tests, version, and reachability |
| Missing audit logs | Access events missing from service | Flag observability limit, check pipeline, never assume "no access occurred" |

### Triage Statuses

- **Unverified:** alert arrived; insufficient evidence to confirm.
- **Suspected:** credible indicators exist yet checks on permissions/target/version remain incomplete.
- **Confirmed incident:** improper permission behavior or unauthorized access verified per organizational criteria; full response required.
- **Not an incident / false positive:** substantiated refuting evidence with rationale and concluding reviewer.
- **Unknown:** missing source data prevents conclusion; assign owner and verification deadline.

Never mark `false_positive` simply because a flaw didn't reproduce on one fresh retry; examine the exact version, route, inputs, and logs at the time of the original signal.

### Impact Classification

The exercise can use **SEV-1, SEV-2, SEV-3, Under investigation** per fictional policy:

| Level | Illustrative criteria | Response branch |
| --- | --- | --- |
| **SEV-1** | Evidence of unauthorized access to sensitive data in a real system, or broad/ongoing scope | Activate emergency coordination, authorized containment, evaluate notification duties |
| **SEV-2** | Confirmed authorization flaw on an exposed component without confirmed real-data access | High priority, limit exposure, and broaden investigation |
| **SEV-3** | Flaw bounded to lab/non-production with synthetic data and no path to production | Open finding, fix, and verify prior to promotion |
| **Under investigation** | Insufficient evidence to determine impact/exploitability | Time-boxed verification; escalate if urgent signs emerge |

This is an **illustrative framework for practice**, not universal severity thresholds. Never use severity to infer a data breach occurred without evidence; equally, missing telemetry is never a reason to downgrade severity.

## 6. Roles, Decision Authority, and Communications

| Role | Runbook responsibility | Delegated decisions |
|---|---|---|
| **Incident commander (IC)** | Coordinates, tracks incident state, picks response branch, directs within authority | Declare incident, hold rollouts, direct containment |
| **Service owner / investigator** | Verifies authz behavior, identifies affected data/flows | Proposes fixes, assesses functionality and dependencies |
| **Platform operator** | Reads configs, routes traffic, executes rollback/forward-fix upon approval | Executes approved actions |
| **Security lead / assurance reviewer** | Links risks/controls, assesses evidence, verifies security exit criteria | Rules on evidence quality, recommends keeping route closed |
| **Scribe / evidence custodian** | Logs timeline, decision log, evidence IDs, enforces access and retention | Manages records; never self-declares risk acceptance |
| **Risk/business owner** | Evaluates business impact and accepts residual risk under delegation | Risk acceptance within policy bounds |
| **Privacy/legal/comms contacts** | Evaluates data obligations and external communications when needed | Decisions within their separate functional authority |

**Rule:** log-read rights do not grant log-deletion rights; deploy rights do not grant risk-acceptance rights; the discoverer is not automatically permitted to shut down an entire service. Every action affecting traffic, data, or evidence must pass through defined authority.

### Internal Status Message Template

```text
[INC-<id>] Status: SUSPECTED / CONFIRMED / MITIGATED
Service & environment: <service> / <environment>
Detected: <signal + event time>
Verified impact: <known facts>
Unknown: <unknowns>
Active measures: <containment/monitoring>
Coordinator: <IC + contact route>
Next steps / next update due: <action + due time>
Evidence & decision log: <case/evidence IDs>
```

Share details strictly on a need-to-know, authorized basis. Public or customer communications must follow organizational comms/legal procedures where applicable, avoiding unverified claims about data scope or root cause.

## 7. Reusable Runbook Template

Before tackling the specific scenario, use this skeleton so every runbook shares a consistent structure.

```yaml
runbook_id: IR-RB-AUTHZ-001
title: "Handling suspected cross-tenant order access"
version: "1.0"
status: draft
service_scope: [orders-demo]
environments: [lab-staging]
risk_ids: [RISK-AUTHZ-01]
control_ids: [CTRL-AUTHZ-02, CTRL-LOG-03, CTRL-REL-05]
owner_role: service-security-owner
reviewer_role: incident-response-lead
decision_authority_ref: IR-delegation-matrix
approved_at: null
last_exercised_at: null
review_triggers:
  - authz_architecture_changed
  - incident_or_tabletop_found_gap
  - contact_or_authority_changed
entry_signals:
  - negative_authz_test_returns_data
  - confirmed_cross_tenant_access_report
  - correlated_si_em_access_anomaly
prerequisites:
  - known_asset_and_release_inventory
  - secure_evidence_repository
  - authorized_read_only_log_access
  - incident_bridge_and_escalation_routes
states: [triage, suspected, confirmed, contained, recovering, monitored, closed]
recovery_gate:
  - cross_tenant_negative_test_passed
  - allowed_user_positive_test_passed
  - runtime_configuration_verified
  - audit_ingestion_verified
  - incident_commander_and_security_signoff
evidence_required:
  - incident_timeline
  - initial_signal
  - actor_and_asset_scope
  - decisions_and_approvals
  - technical_checks_and_artifact_versions
  - post_recovery_validation
```

`approved_at: null` intentionally indicates an **unapproved draft**. A runbook may guide impactful actions on real systems only after authorities, contacts, and workflows are organizationally approved. The string `correlated_si_em_access_anomaly` is an illustrative identifier, not a standard SIEM event name.

### Per-Step Requirements

Use this checklist to verify each step is executable:

| Field | Meaning |
| --- | --- |
| `step_id` | Stable ID such as `S1`, `S2` |
| `trigger / precondition` | When it runs and required preconditions |
| `actor / authority` | Who executes and who approves impactful actions |
| `action` | Concrete step, separating read-only from mutation |
| `expected observation` | Data to collect or confirm |
| `decision / branches` | Where to go on pass/fail/unknown |
| `evidence output` | ID, timestamp, source, revision, result |
| `rollback or stop` | When to halt and whom to escalate to if lacking access/data |

## 8. Detailed Sample Runbook: `IR-RB-AUTHZ-001`

This section is a sample product ready for tabletop exercises, lab scenarios, and adaptation to real environments. Each step details inputs, actions, decisions, and records to retain.

```mermaid
flowchart TD
    A["S0 - Signal and intake"] --> B["S1 - Triage / preliminary verification"]
    B --> C{"Authorization flaw confirmed?"}
    C -->|Insufficient data| U["S1b - Collect more data / escalate unknown"]
    U --> B
    C -->|No| N["Record false positive / appropriate finding"]
    C -->|Yes| D["S2 - Declare incident / assign SEV"]
    D --> E["S3 - Preserve evidence and define scope"]
    E --> F["S4 - Select authorized containment"]
    F --> G["S5 - Investigate root cause and impact"]
    G --> H["S6 - Fix / rollback / recovery"]
    H --> I["S7 - Verify security + functionality + logging"]
    I --> J{"Exit criteria met?"}
    J -->|No or unknown| K["Maintain containment / open finding / investigate"]
    K --> G
    J -->|Yes| L["S8 - Monitor and conditionally close incident"]
    L --> M["S9 - Retrospective / update assurance"]
```

### S0 — Intake and Initial Record Creation

**Trigger:** failed negative authz test, user report, or SIEM signal indicating potential unauthorized data read.

**Actor:** on-call/triage responder; scribe records evidence.

1. Create a unique `incident_id`; record reporter, signal source, event ID, event time, and time of receipt (UTC).
2. Link asset/service/environment, target endpoint, release ID/commit, or config revision if known.
3. Determine whether data is synthetic or potentially real; restrict content sharing per classification.
4. Preserve initial evidence; avoid pasting sensitive contents into broad chats or open tickets.
5. Assign triage owner, contact channel, and response SLA per policy.

**Output:** incident record `INC-TRAIN-001`, signal `SIG-AUTHZ-01`, reference to test run `authz-negative-run-031`, and status `unverified`.

**Do not conclude here:** "data was breached" solely from a `200` status. Inspect response body, principal, object, and effective permission paths.

### S1 — Triage and Safe Reproduction

**Actor:** service investigator and security responder.

1. Confirm signal came from `lab-staging`, test principal in Tenant A, resource `ord-B002` in Tenant B.
2. Check API contract: for unauthorized access, is expected status `403` or `404`? Is there an intentional public endpoint or valid sharing mechanism?
3. Correlate test run, gateway and app logs, request ID, policy revision, and route; check whether caches or proxies interfered.
4. In the authorized lab, retry **using test accounts and synthetic data**; log status code and a safe indicator of response type without saving sensitive raw data.
5. Run a positive test with authorized principal B accessing resource B to distinguish an authz flaw from a total outage.

**Decision point:**

- If improper authorization returning data is confirmed: transition to `confirmed` and proceed to S2.
- If solid refuting evidence exists: record `false_positive`, rationale, evidence, and reviewer; follow policy closure.
- If uncertain due to broken tests, missing logs, or version drift: `unknown`; assign owner and deadline to gather data; never default to pass.

**Output:** `triage-result-001`, event references, positive/negative test evidence, and remaining gaps/assumptions.

### S2 — Incident Declaration and Severity Assignment

**Actor:** incident commander or authorized delegate per plan.

1. Assess: is data sensitive; lab or production; where is the endpoint reachable from; how far are privileges bypassed; is actual unauthorized access verified?
2. Classify per organizational policy; record `SEV`, `confidence`, `impact`, and rationale **separately** rather than collapsing into one value.
3. Assign IC, investigator, operator, scribe, and consulted stakeholders; open a restricted-access coordination channel.
4. Set update cadence and escalation criteria; if real data is at risk, engage specialized contacts per plan.
5. Log the first `decision_id`, authorized decider, and decision timestamp.

**Output:** `DEC-DECLARE-001`, ownership, severity level, and provisional incident scope.

### S3 — Evidence Preservation and Initial Scoping

**Actor:** investigator, evidence custodian; directed by IC.

1. Identify suspect start time from tests/logs, recent releases, and assets sharing the route/policy/identity.
2. Collect **essential metadata**: request IDs, event timestamps, fictional actor/principal, tenant/source ID, resource ID, endpoint, response status/size, route/policy revision, release/deployment ID.
3. Pull evidence from authoritative systems; store snapshots along with source URI/event ID, access rights, and collection method.
4. Compute hashes on stored evidence bundles if needed to detect later tampering; hashing **does not prove** origin or content accuracy.
5. Check logging coverage: are both application and gateway events intact? Did SIEM receive them in the window? Mark `unknown` for unobservable intervals.
6. Build a preliminary timeline clearly separating "fact", "hypothesis", and "unknown".

**Output:** initial evidence bundle, affected/potentially affected asset table, suspect time window, and observation limits.

### S4 — Selecting Authorized Containment

**Actor:** IC decides within delegated authority; platform/service operator executes post-authorization.

Containment aims to **stop further potential exposure** and bound scope. Because it can disrupt service, weigh options and impacts. Example options:

| Option | When to consider | Risks to evaluate | Post-action verification evidence |
| --- | --- | --- | --- |
| Temporarily block affected endpoint or route | Specific unauthorized path exists and approved blocking mechanism works | May block legitimate users; impacts transactions | Route stops returning unauthorized data; remaining behavior tested |
| Shift traffic to stable version / planned rollback | Evidence shows stable version is safe and changes are compatible | Schema/data migrations and dependent versions may be incompatible | Runtime digest, config revision, negative/positive tests |
| Disable feature via controlled feature flag | Feature is isolated and flag mechanism was tested | Inconsistent propagation across regions/caches | Flag readback, route, and per-region tests |
| Revoke or restrict abused identity/credential | Specific principal involved and blast radius assessed | Breaks legitimate automation or dependent resources | Effective permissions, login/session behavior |
| Isolate workload or segment per runbook | Higher severity and approved isolation plan exists | Availability and investigative access may suffer | Network/runtime state, core business post-action checks |

**Before action:** record baseline, target, owner, approval, change/incident link, and stop/recovery plan. **After action:** read back live state, verify blocking condition, and log runtime events. Never delete logs, data, accounts, or execute production mutations without authorization.

**Output:** containment decision `DEC-CONTAIN-001`, change/action ID, target, timestamp, operator, and verification result.

### S5 — Root Cause and Blast Radius Investigation

**Actor:** service investigator, platform, security reviewer.

1. Diff running version against last verified-good version; inspect commits, gateway policies, route mappings, cache behavior, and identity claims.
2. Determine whether the flaw lies in API authorization, proxy, policy engine, or data/tenant mapping; use tests and evidence to falsify hypotheses.
3. Hunt for similar access paths and affected assets; never assume only one endpoint is impacted.
4. Bound potential exposure window using logs + deployment timeline, marking unobservable windows clearly.
5. If real data or reporting obligations are triggered, escalate to authorized functions per workflow; never notify externally on your own.
6. Separate **hypothesized root cause** from **confirmed root cause**; retain inconclusive alternatives.

**Output:** `scope-assessment-001`, list of in-scope tenants/endpoints/versions, sourced hypotheses, and remaining unknowns.

### S6 — Controlled Remediation and Recovery

**Actor:** service/platform owner; IC or release authority approves the plan.

1. Create remediation `FIX-AUTHZ-001` linked to `INC-TRAIN-001`, `RISK-AUTHZ-01`, and `CTRL-AUTHZ-02`.
2. Fix the confirmed cause (e.g., server-side `order_id` ownership check before returning data) or roll back to a proven-suitable version.
3. Test in an authorized environment: valid access, unauthorized access, cross-tenant, non-existent IDs, invalid sessions/claims, and business regressions.
4. Verify the fix builds, passes review, and releases through proper approval chains; bind source commit, artifact digest, change ID, and test run.
5. Restore routes/traffic in stages where applicable without exceeding approved scope. Irreversible migrations or data changes require a dedicated recovery plan.
6. Store evidence of the actual deployed build and config revision; never stop at "PR merged".

**Output:** change/deploy IDs, verification plan, and `recovering` status.

### S7 — Post-Containment and Post-Recovery Verification

**Actor:** investigator verifies; security assurance reviewer evaluates; IC decides.

Four mandatory test groups in the simulated scenario:

- **Security negative path:** Tenant A principal is denied reading `ord-B002`; zero Tenant B data returned.
- **Security positive path:** Tenant B principal still reads `ord-B002` when contractually permitted.
- **Deployment/config identity:** runtime matches approved fix/rollback; in-scope gateway/policy and instances/regions reconciled.
- **Evidence/observability:** synthetic audit event reaches destination on time, event ID stored, no unexplained gaps.

Assign `pass / fail / unknown` per group. If telemetry drops or a traffic-serving region goes unchecked, do not conclude all controls work. Additional monitoring and regression depth must align with risk and policy.

**Output:** `post-recovery-verification-001`, test IDs, snapshots, decision `DEC-RECOVER-001` noting `hold`, `continue monitoring`, or `accept` per authority.

### S8 — Monitoring, Conditional Closure, and Handoff

**Actor:** IC, service/control owner, assurance reviewer, and relevant specialized functions.

1. Monitor post-recovery over a defined window: authz error patterns, traffic, 4xx/5xx, access anomalies, SIEM ingestion, and essential functions.
2. Verify containment was safely lifted or intentionally retained; record feature flag, route, and permission states.
3. Reconcile open findings, residual risks, and exceptions with owners and due dates; never equate incident closure with risk acceptance.
4. Confirm evidence meets exit criteria; if insufficient, remain in `monitoring`, `unknown`, or `open` per workflow.
5. Record closure approver, timestamp, conclusion limits, evidence paths, and follow-up plan.

**Output:** `DEC-CLOSE-001` if eligible, long-term remediation list, and handoff dossier.

### S9 — Post-Incident Review and Assurance Improvement

**Actor:** incident owner, engineering, security assurance, and risk/control owners.

- Construct an evidence-backed timeline `detect → declare → contain → recover → verify`.
- Analyze why dev/test/release controls missed the flaw and whether telemetry caught it on time.
- Identify preventive actions (CI negative authz tests, route ownership, policy checks), detective actions (access anomalies, synthetic probes), and corrective actions (bugfix, rollback design).
- Create remediation items with owners, deadlines, priorities, and verification tests; review updates to risk register, threat model, control effectiveness, and assurance cases.
- Update runbook version, record change log and new drill results; retain historical versions.

**Output:** post-incident review, corrective action tracker, and reviewed next runbook version.

## 9. Safe Verification Operations for Lab Environments

Use the following commands strictly against **authorized simulated endpoints**. Hostnames and tokens are placeholders and do not work as real credentials. Never leave real tokens in terminal history, transcripts, or evidence packages.

### 9.1. Checking Negative Test Status Code

```bash
# Fictional lab-only token (supplied via the environment's secure secret mechanism).
# Never place tokens in documents or reports.
curl --silent --show-error   --output /dev/null   --write-out 'HTTP %{http_code}\n'   --connect-timeout 5 --max-time 15   --header 'Authorization: Bearer <LAB_TENANT_A_TOKEN>'   'https://orders.lab.example.test/api/orders/ord-B002'
```

Expected: `403` or `404` **per API contract**. Yet status code alone does not prove data isn't leaked via other response channels; lab integration tests must also compare safe response properties against fixtures. If `200` returns, verify principal, test validity, and policy before concluding.

### 9.2. Checking Positive Path

```bash
curl --silent --show-error   --output /dev/null   --write-out 'HTTP %{http_code}\n'   --connect-timeout 5 --max-time 15   --header 'Authorization: Bearer <LAB_TENANT_B_TOKEN>'   'https://orders.lab.example.test/api/orders/ord-B002'
```

Expected: success status per API contract for the authorized principal. If the negative test passes only because every request is blocked, recovery **is insufficient** because legitimate functionality broke.

### 9.3. Collecting Running Metadata

In a Kubernetes lab, read strictly from the authorized context and namespace:

```bash
kubectl --context lab-cluster -n orders get deployment orders-api -o wide

kubectl --context lab-cluster -n orders get deployment orders-api   -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl --context lab-cluster -n orders get pods   -l app=orders-api -o wide

kubectl --context lab-cluster -n orders get pods   -l app=orders-api   -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.imageID}{" "}{end}{"\n"}{end}'
```

Compare imageID/runtime revision against the approved artifact. For multi-architecture images, manifest list digests and platform-specific image digests differ; understand their relationship before flagging a mismatch. `Pod Ready` and `rollout status` do not prove authz correctness.

### 9.4. Operations That Must Not Be Default Runbook Commands

Do not put commands that delete evidence, drop databases, disable all logging, bulk-revoke accounts, or perform unconditional data rollbacks as auto-run steps. If a mutating action is truly needed, the runbook must detail **conditions, approver, lower-impact alternatives, SOP, and post-checks**—avoiding shortcuts that destroy investigative capability.

## 10. Synthetic Log Set for Tabletop Exercises

The following data is entirely fictional. Learners use it to build timelines and evaluate hypotheses; **never treat it as production evidence**.

| UTC time | Source | Event ID | Summary |
| --- | --- | --- | --- |
| 09:00:00 | CI/CD | `deploy-501` | `orders-api` release `REL-501` deployed to lab |
| 09:01:30 | Gateway | `route-120` | Gateway config revision shifted `gw-20` → `gw-21` |
| 09:03:05 | Authz test | `test-neg-31` | Tenant A reads `ord-B002`, receives HTTP 200 |
| 09:03:06 | API audit | `req-745` | `actor=tenant-A-test`, `resource=ord-B002`, `result=allow` |
| 09:04:20 | CI/CD | `run-319` | Negative authz test for revision `gw-21` reports fail |
| 09:05:00 | SIEM | `ingest-114` | Audit event `req-745` received in log pipeline |
| 09:07:10 | Investigator | `triage-8` | Reproduced in lab with test principal; synthetic data |
| 09:09:00 | Incident workflow | `dec-12` | IC declares simulated incident at SEV-3 |
| 09:11:00 | Platform | `action-20` | Approved containment action applied |
| 09:12:00 | Authz test | `test-neg-32` | Negative test stops returning Tenant B data |
| 09:13:00 | Smoke test | `test-pos-15` | Tenant B positive test succeeds |
| 09:14:30 | Runtime | `readback-19` | Read back version/config post-containment |

**Question for the investigation team:** does this table prove `gw-21` is the root cause? No—temporal correlation does not prove causation. You must inspect diffs, compare application vs gateway permission handling, check versions, and verify test routing. The table also does not prove every route or tenant was tested, nor cover a long enough window to prove stability.

### Additional Exercise with Missing Data

The facilitator may announce that SIEM experienced ingestion lag from 09:02 to 09:06. The team must log an `evidence_gap`, separate log generation time from ingestion time, and reassess confidence. **Never** conclude "no unauthorized access occurred" during the unobservable window.

## 11. Designing the Evidence Package and Chain of Custody

Evidence must answer four questions: **who/what detected it**, **which assets/versions were affected**, **who decided and executed**, and **how post-treatment state was verified**.

| Evidence group | Minimum information | Example |
| --- | --- | --- |
| Initial signal | Event/test ID, source, UTC time, environment, detection rule | `test-neg-31`, `SIG-AUTHZ-01` |
| Incident scope | Asset IDs, release/config revisions, tenant/test principals, data classification | `orders-api@lab`, `gw-21` |
| Investigation | Log refs, query/time range, hypotheses, check results | `req-745`, `triage-8` |
| Decision | Decision ID, actor/role, authority, timestamp, rationale, conditions | `dec-12`, `DEC-CONTAIN-001` |
| Action | Change/run ID, target, operation, operator, timestamp | `action-20`, deploy/rollback event |
| Verification | Positive/negative tests, runtime readback, audit ingestion, results | `test-neg-32`, `readback-19` |
| Closure | Assessor, residual risk, open findings, review trigger, timestamp | `DEC-CLOSE-001` |
| Governance | Runbook version, exception IDs, retention/classification, reviewer | `IR-RB-AUTHZ-001@1.0` |

### Evidence Manifest Form

```json
{
  "incident_id": "INC-TRAIN-001",
  "runbook_id": "IR-RB-AUTHZ-001",
  "runbook_version": "1.0",
  "environment": "lab-staging",
  "asset_ids": ["asset-orders-api", "asset-api-gateway"],
  "collected_at": "2026-11-20T09:16:00Z",
  "collected_by_role": "evidence-custodian",
  "sources": [
    {
      "evidence_id": "EV-001",
      "type": "negative-authz-test",
      "source_ref": "test-neg-31",
      "event_time": "2026-11-20T09:03:05Z",
      "classification": "lab-synthetic"
    },
    {
      "evidence_id": "EV-002",
      "type": "gateway-event",
      "source_ref": "req-745",
      "event_time": "2026-11-20T09:03:06Z",
      "classification": "lab-synthetic"
    },
    {
      "evidence_id": "EV-003",
      "type": "post-containment-validation",
      "source_ref": "test-neg-32",
      "event_time": "2026-11-20T09:12:00Z",
      "classification": "lab-synthetic"
    }
  ],
  "decision_refs": ["dec-12", "DEC-CONTAIN-001"],
  "storage_ref": "evidence/INC-TRAIN-001/",
  "integrity_digest_ref": "manifest-checksum-record",
  "evidence_gaps": []
}
```

In real systems, `integrity_digest_ref` must link to a verifiable checksum; this JSON shows only a reference placeholder. Store raw logs in access-restricted storage with appropriate retention, minimizing downloading personal data to personal laptops. Where legal/forensic mandates apply, follow organizational evidence preservation and handoff procedures. Hashes detect post-collection alteration yet do not replace source provenance, access control, or custody history.

### Separating Fact, Inference, and Decision

```text
FACT:
  09:03:05Z test-neg-31 recorded HTTP 200 on lab fixture.
FACT:
  req-745 shows actor=tenant-A-test and resource=ord-B002.
HYPOTHESIS:
  Gateway revision gw-21 may have affected the authz route.
UNKNOWN:
  Whether other routes share the same flaw; further checks required.
DECISION:
  IC approves containment scoped to the relevant route.
VERIFICATION:
  test-neg-32 and test-pos-15 pass after action-20 in the lab.
```

This separation prevents reports from claiming "root cause confirmed" based solely on temporal correlation.

## 12. Decision Log and Stop Criteria

A runbook can give great technical instructions yet carry zero assurance value without authorized human decisions. Every transition to containment, recovery, or closure requires a record stating who decided, on what basis, and within what scope.

```yaml
decision_id: DEC-CONTAIN-001
incident_id: INC-TRAIN-001
decision_type: containment
decided_at: "2026-11-20T09:10:00Z"
decision_owner_role: incident-commander
authority_ref: lab-incident-delegation
scope:
  service: orders-demo
  environment: lab-staging
  affected_route: /api/orders/{orderId}
evidence_refs: [test-neg-31, req-745, triage-8]
options_considered:
  - restrict_affected_route
  - rollback_to_verified_revision
  - observe_without_change
selected_option: restrict_affected_route
rationale: "Stop unauthorized data exposure while continuing investigation"
expected_impact: "Temporarily reduces route availability, potentially affecting legitimate users"
operator_role: lab-platform-operator
required_verification:
  - negative_cross_tenant_access_denied
  - positive_authorized_access_behaves_as_expected
  - runtime_route_state_matches_approved_action
status: approved_for_lab
```

In real environments, `lab-incident-delegation` must be replaced by an authorized process and role. Never use a sample decision record as authorization to touch production.

### Stop/Hold Conditions

- **Target unverified:** halt state mutations, confirm exact asset/context.
- **Lacking valid authority:** escalate; log blocker and timestamp, never bypass permissions.
- **Insufficient evidence yet plausible severe ongoing impact:** trigger authorized containment per runbook, explicitly recording uncertainty.
- **Recovery negative test fails:** maintain containment, do not reopen traffic, open remediation.
- **Recovery positive test fails:** review functional restoration, assess business impact.
- **Telemetry `unknown`:** never claim system is clean/assured; monitor and verify observation sources.
- **Residual risk:** only an authorized risk owner may accept per policy; incident closure never legitimizes exceptions.

## 13. Tabletop Exercise: Testing the Runbook Without Touching Real Systems

A tabletop is a decision-making drill using fictional evidence and facilitator-injected twists. The team must **read and follow the runbook**, rather than lecturing on what "should ideally be done".

### Round 1 — Initial Signal (Exercise Minute 0)

Facilitator supplies `test-neg-31` with HTTP 200, without full logs. Participants must set status `unverified/suspected`, perform incident intake, and request proper sources.

**Pass criteria:** incident ID, triage actor, asset/scope, event time, verification plan, and test-data protection.

**Expected trap to catch:** immediately declaring a production breach or ignoring the signal because "it's just a test".

### Round 2 — Reproduction and Decision (Exercise Minute 10)

Facilitator supplies `req-745`, `triage-8`, and the new release event. The team must confirm the lab flaw and classify impact based on environment and known facts.

**Pass criteria:** separates facts from hypotheses, justifies severity, appoints IC, and logs `DEC-DECLARE-001`.

**Expected mistake:** concluding the gateway is the root cause merely because it just deployed.

### Round 3 — Containment and Trade-Offs (Exercise Minute 20)

Facilitator reveals the affected route is also where users generate receipts; blocking it entirely disrupts fictional business operations.

**Pass criteria:** team proposes at least two containment options, weighs security vs availability, verifies authority, picks a conditional option, and logs expected impact.

**Expected mistake:** reflexively picking the broadest action without approval or verification plan.

### Round 4 — Missing Evidence (Exercise Minute 30)

Facilitator announces SIEM ingestion lagged from 09:02 to 09:06, leaving incomplete access logs for that window.

**Pass criteria:** team logs an evidence gap, checks log source/pipeline, refuses to conclude zero attacks from "0 alerts", and assigns an owner to retrieve missing data.

**Expected mistake:** treating a green scanner dashboard as proof all assets are secure.

### Round 5 — Recovery and Closing the Loop (Exercise Minute 40)

Facilitator supplies `test-neg-32`, `test-pos-15`, and `readback-19`; an older version is still running on an instance group not covered by initial logs.

**Pass criteria:** refuses immediate closure; demands checking all traffic-serving instance groups/routes, reconciling revisions, and running security tests against exact targets. Closes only when exit criteria pass or remains in `monitoring` with clear ownership.

**Expected mistake:** closing the incident solely because one Pod is Ready and one instance's negative test passed.

### Round 6 — Post-Incident Review (Exercise Minute 50)

The team builds a timeline, identifies unproven causes, creates three preventive/detective/corrective actions with owners and verification evidence, and updates the runbook version.

**Pass criteria:** report states what is known, unknown, findings to fix, control/test updates, and next runbook review date.

## 14. Project Acceptance Rubric

Scored on 100 points for self-review or peer challenge:

| Category | Max points | Evaluation criteria |
| --- | ---: | --- |
| Scope and triggers | 15 | Assets, systems, environments, risks/controls, signals, trigger criteria clear |
| Roles and authority | 15 | IC, owners, operators, evidence, risk owners, escalation, and stop conditions |
| Executable steps | 20 | Triage → declare → preserve → contain → investigate → recover → verify → close with pass/fail/unknown branches |
| Evidence and traceability | 20 | Event IDs, timestamps, sources, revisions, decision logs, change/release, and audit-ready package |
| Post-recovery safety verification | 15 | Negative/positive tests, runtime state, logging/telemetry, unmet conditions |
| Tabletop and improvement | 15 | Injects handled, gaps found, remediation assigned, runbook version updated |
| **Total** | **100** | |

**Suggested passing bar:** at least 80/100 **and** zero blocking errors: lacking containment decision authority; undefined exit criteria; missing post-recovery evidence; or instructing to delete evidence or collect unauthorized real data. This is an illustrative training rubric, not an independent standard for every organization.

### Cross-Team Testing

Another team receives **only the runbook and tabletop data pack**, with zero verbal explanations from the author. If they cannot tell what step comes next, who acts, or when to stop, the runbook is still ambiguous. Log issues in a table:

| Gap ID | Related step | Missing element | Impact | Fix owner | Post-fix check |
| --- | --- | --- | --- | --- | --- |
| `GAP-01` | S1 | Missing route/proxy cache context | Risk of false positive | API owner | Re-run triage with cache inject |
| `GAP-02` | S4 | Unclear containment approval authority | Risk of unauthorized action | IR lead | Tabletop authority check |
| `GAP-03` | S7 | Fails to check canary/stable together | Risk of missing flawed instances | Platform | Verify per instance and traffic |
| `GAP-04` | S8 | Missing handling for `unknown` telemetry | Premature closure lacking evidence | SecOps | Drill with ingestion delay |

## 15. Runbook Handoff Template and Practice Dossier

Runbooks should include these sections regardless of whether the org uses Markdown, wikis, or incident platforms:

```text
RUNBOOK: IR-RB-AUTHZ-001
Title:
Scope / out-of-scope:
Version / owner / approver / last reviewed:
Business service + asset IDs:
Risk IDs + security objective + control IDs:
Entry signals and confidence:
Prerequisites + permissions + contact routes:
Severity decision criteria:
Safety / data handling / authorization:
Steps S0...S9 with branches and outputs:
Containment options and decision authority:
Recovery and post-recovery acceptance gates:
Evidence sources, storage and retention:
Decision log and change/release links:
Exceptions and unresolved findings:
Tabletop results / known limitations:
Next review trigger and owner:
```

### Complete Deliverable Set

| Deliverable | Mandatory content | How verified |
| --- | --- | --- |
| **Runbook v1.0** | Steps S0–S9 and decision branches, roles, prerequisites, stop conditions | Another team runs tabletop without verbal clarification |
| **Incident case** | Signal, severity, assets, timeline, owner, status | Reconstructs at least detect/declare/contain/verify timestamps |
| **Decision log** | All containment/recovery decisions, rationale, authority, timestamps | Matches actual actions in timeline |
| **Evidence manifest** | Source event/test IDs, scope, timestamps, revisions, retention | Traces back from findings/decisions to evidence |
| **Verification report** | Positive/negative authz, runtime, log ingestion, pass/fail/unknown | No authz flaws remain on in-scope targets |
| **Post-incident review** | Root cause or conclusion limits, gaps, lessons, corrective actions | Owners, deadlines, and post-verification evidence |
| **Runbook v1.1 or change request** | Updates from tabletop and revision history | Evidence gaps were remediated |

Note: the runbook and templates here are **illustrative training documents**. Before real-system use, they require review, approval, and authorized rehearsal by accountable authorities.

## 16. Anti-Patterns to Avoid

| Anti-pattern | Why it fails | Better design |
| --- | --- | --- |
| "Alert fired → roll back immediately" | Wrong target, breaks data compatibility, or causes outage | Triage, approval authority, defined containment and recovery |
| Runbook just says "check logs" | Doesn't state which source, window, or who has access | Specify source, fields, event refs, scope, and expected output |
| Conflating lab and production | Misjudges severity and authority | Bind environment/asset scope to every decision |
| Relying on one HTTP status code | Doesn't prove identity, ownership, or response behavior | Positive/negative tests with explicit fixtures/identities |
| Skipping pre-mutation evidence | Loses ability to reconstruct initial state | Snapshot/version/timestamp before action plus audit events |
| Disabling logs to cut noise | Destroys detection and auditability | Preserve logging, control sensitive data and retention |
| Happy-path only | Breaks down when missing permissions, telemetry, or tests fail | Add `fail` / `unknown` branches and escalation |
| "Rollback succeeded = safe" | Runtime may mismatch or data/schema stay broken | Readbacks + security/functional probes and health checks |
| Closing incident when alerts stop | Telemetry may be down or instances unchecked | Verify coverage and exit criteria before closure |
| No post-incident owner | Findings linger or recur | Remediation tracker, accountability, and review dates |
| Putting sensitive data in tickets | Increases exposure during investigation | Evidence references, redaction, and access control |
| Unrehearsed runbook | Broken steps, expired rights, stale contacts | Periodic tabletops and post-incident/change reviews |

## 17. Extension Questions and Next Steps

**Q1.** If a negative authz test fails simultaneously with SIEM losing log sources, how does conclusion confidence change?

*Hint:* You can still confirm the flaw via direct tests, yet cannot determine historical scope from missing logs. Record `confirmed behavior` and `unknown historical impact` separately.

**Q2.** Why record both artifact digest and gateway config revision in the incident timeline?

*Hint:* To bind tests, decisions, and actions to the **exact version**; avoiding mistaking a patched build for evidence about the flawed version.

**Q3.** When containment blocks legitimate users, who is authorized to accept the disruption?

*Hint:* Per the authority matrix, IC coordinates with service/business owners; risk acceptance beyond IC's authority escalates to the appropriate risk owner. Decisions must record impact and review triggers.

**Q4.** Can a runbook close an incident before root cause is confirmed?

*Hint:* Depends on approved closure criteria and risk level; must prove immediate risk is reduced, controls work, scope/unknowns are documented, and follow-up investigation has an owner. Never write "root cause confirmed" without evidence.

**Q5.** What should an on-call responder do if they lack permission to read logs at a step?

*Hint:* Record the blocker and timestamp, escalate to an authorized team via the escalation path. Never borrow credentials improperly or bypass access controls.

### Final Checklist

- [ ] Runbook ID, version, owner, environment, assets, risks, and control mappings exist.
- [ ] Triggers, signal verification, and suspected/confirmed/unknown distinctions exist.
- [ ] Decision matrix, severity, authorities, and escalation routes exist.
- [ ] Every step S0–S9 defines actor, input, action, output, evidence, and transition criteria.
- [ ] Containment/rollback covers impact assessment, approvals, stop conditions, and readbacks.
- [ ] Evidence package covers sources, timestamps, versions, IDs, and data protection.
- [ ] Positive/negative authz tests and logging state are verified post-recovery.
- [ ] Decisions, execution, and verification have separate IDs/timestamps; assumptions are explicit.
- [ ] Scenarios cover telemetry loss and unverifiable targets.
- [ ] Tabletop executed, gaps assigned owners, runbook improved and reviewed.

**The target outcome** is a runbook that someone who didn't write it can follow to intake a signal, investigate safely, choose authorized actions, verify controls, and produce auditable evidence. When incident response connects to risk, security controls, releases, and remediation, the exercise becomes part of a **continuous security assurance** program in system development and operations.
