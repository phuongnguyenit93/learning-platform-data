# Assessing Residual Risk

In module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, this lesson belongs to the **Case Study Design** chapter. It guides how to assess remaining risk after security controls have been designed or deployed. Assessing residual risk determines whether the risk of an attack path lies within organization-permitted limits or requires additional controls, architectural changes, exposure reduction, or escalation to higher decision authority.

## 1. What Is Residual Risk?

**Residual risk** is the portion of risk that remains after accounting for controls that are actually in effect. Controls can reduce likelihood, lower impact, limit blast radius, or improve detection and recovery. However, controls rarely eliminate every precondition of a threat scenario completely.

Distinguish clearly:

- **Inherent risk:** risk before accounting for controls.
- **Control design:** how well a control's design addresses the threat scenario.
- **Control effectiveness:** how accurately the control is deployed, operated, and maintained as designed.
- **Residual risk:** remaining risk after evaluating the actual effectiveness of controls.
- **Target risk:** desired risk level after planned or in-flight actions.

A written policy document does not prove a control operates. A firewall rule may be well-designed yet unapplied to every instance; an alert may exist with no recipient; an MFA policy may exclude service accounts. Residual risk must rest on evidence of effective state and operational capability.

## 2. Why Assess Residual Risk?

After fixing a finding or deploying controls, a system may still retain alternative attack paths, other exploitation conditions, or greater-than-expected impact. Assessing residual risk helps:

- Measure how far controls reduced risk.
- Spot steps in an attack path that remain feasible.
- Decide whether additional remediation or containment is needed.
- Compare remaining risk against risk appetite and acceptance thresholds.
- Identify the authorized decision-maker and review deadline.
- Prioritize resources toward high-impact risks.

Never conclude "now secure" simply because the initial finding was closed. A vulnerability may be patched while exposed credentials still require rotation; an endpoint may be blocked at the gateway while the origin remains directly reachable; an IAM permission may be narrowed while old sessions remain valid.

## 3. Starting from Threat Scenarios and Assets

Residual risk must be evaluated per concrete scenario, not merely by control name. Clearly document:

1. Assets and owners: which services, APIs, data, identities, networks, or cloud resources are affected?
2. Threat actor: anonymous user, authenticated user, partner, insider, or compromised workload?
3. Entry point: where does the actor start and how can they reach it?
4. Attack path: what steps, permissions, and trust boundaries lead to the goal?
5. Impact: what are the confidentiality, integrity, availability, privilege, and blast radius impacts?
6. Existing controls: which controls are believed to reduce likelihood or impact?
7. Evidence: what data proves the path and controls are operating?

If scope differs across environments or tenants, assess each scope separately. Do not combine a public API with an internal API when authentication, data, and downstream permissions differ.

## 4. Assessing Inherent Risk

Inherent risk describes risk level before applying controls. It can be evaluated via likelihood and impact, provided practical conditions are explained.

**Likelihood** may consider:

- Entry point reachability and number of actors able to interact.
- Exploitation complexity and preconditions.
- Availability of exploits, threat intelligence, or active exploitation signals.
- Prevalence of weak configurations or affected dependencies.
- Likelihood the actor has required credentials, user interaction, or initial privileges.

**Impact** may consider:

- Data that can be read, modified, deleted, or exported.
- Elevated privileges achievable and actions executable.
- Affected services, tenants, regions, or business processes.
- Financial, legal, privacy, contractual, and reputational impacts.
- Potential to pivot into dependent systems or establish persistence.
- Time needed to detect, contain, and recover.

Do not treat a technical score as the sole conclusion. CVSS, EPSS, KEV, or threat intelligence can serve as inputs, yet must be placed in context of organizational assets, exposure, reachability, and controls.

## 5. Assessing Control Design and Effectiveness

For each control, assess at least three dimensions:

| Dimension | Question | Suggested Evidence |
|---|---|---|
| Design | Does the control prevent or reduce the specific threat scenario? | Architecture, policies, threat model, control specification |
| Deployment | Does the control cover the exact target assets, versions, and environments? | Runtime config, inventory, deployment records, policy evaluation |
| Operation | Does the control run continuously, with monitoring and an owner? | Test results, alerts, audit logs, maintenance records, incident drills |

A control can fail in multiple ways:

- **Coverage gap:** applied only to certain endpoints, regions, tenants, or instances.
- **Configuration drift:** runtime configuration diverges from baseline or IaC.
- **Bypass path:** origin, IPv6, proxy, old route, or alternate credential bypasses the control.
- **Detection gap:** events fail to generate alerts, alerts lack owners, or logs are dropped.
- **Operational failure:** expired certificates, stopped agents, unsynced policies, or unreviewed rules.
- **Dependency risk:** control relies on an identity provider, DNS, cloud service, or third party carrying its own risks.

Never award effectiveness credit to a control merely for existing. Without testing or runtime observation evidence, document the unverified status and retain uncertainty in the residual risk rating.

## 6. Examining the Impact of Each Control Type

Controls affect likelihood or impact differently:

- **Preventive:** authentication, authorization, network segmentation, input validation, and least privilege can block one or more steps along a path.
- **Detective:** audit logs, alerts, EDR, and anomaly detection enable early discovery without necessarily blocking the first step.
- **Containment:** workload isolation, disabling endpoints, credential revocation, or egress restrictions limit scope during an incident.
- **Recovery:** backups, restores, key rotation, and disaster recovery reduce post-incident duration or consequence.

A detective control must not be treated as a preventive control. For instance, an alert when a bucket becomes public can shorten exposure duration if responded to quickly, yet does not block anonymous access on its own. Similarly, backups restore data but do not un-expose leaked secrets.

## 7. Assessing Post-Control Likelihood and Impact

After inspecting controls, re-evaluate likelihood and impact against the same threat scenario. Specify which changes lowered probability and which lowered consequence.

Example qualitative rating table:

| Level | Likelihood | Impact |
|---|---|---|
| 1 — Very Low | Requires multiple rare conditions and multiple verified barriers | Minor impact, limited scope, easily recoverable |
| 2 — Low | Possible, but requires hard-to-obtain conditions or privileges | Limited impact to one function or small group |
| 3 — Medium | Realistic access path exists; some controls may be bypassed | Significant impact to a service or dataset |
| 4 — High | Accessible entry point or reliable exploit available | Major impact to critical data, privileges, or services |
| 5 — Very High | Actively exploited or direct, common exploitation conditions | May cause massive data loss, system takeover, or widespread outage |

This is an illustrative scale; organizations must define their own criteria and calculation methods. Do not mechanically multiply likelihood by impact if the scale lacks quantitative calibration. Record rating levels, rationale, evidence, and confidence.

## 8. Assessing Aggregate Risk and Dependencies

An asset's residual risk can arise from multiple attack paths. When assessing overall risk, examine:

- Do multiple paths lead to the same asset or dataset?
- Could a single shared control fail and open multiple paths simultaneously?
- Does a credential or identity provider create a concentrated point of privilege?
- Do shared services, DNS, CI/CD, or the cloud control plane carry a large blast radius?
- Can individual risks chain into a more severe sequence?
- Are step likelihoods interdependent in ways that skew simple score addition?

Do not mechanically add risk scores of individual findings to produce a total score. Identify composite scenarios, dependencies, and shared controls. If a control is a single point of failure, separately evaluate its likelihood of failing and multi-asset consequences.

## 9. Uncertainty, Assumptions, and Confidence

Residual risk assessments always face data limits. Document:

- **Evidence:** effective configs, logs, traces, test results, policies, and audit records.
- **Assumptions:** conditions assumed but unverified.
- **Unknowns:** areas lacking data or observability.
- **Confidence:** trust in the conclusion based on evidence quality, freshness, and scope.
- **Time boundary:** when evidence was collected and when re-review is due.

For instance, absent access logs do not prove zero access if the log pipeline broke. A passing scan does not prove all instances were scanned if the inventory is incomplete. A policy exported from the control plane may not reflect host or proxy rules.

When confidence is low, do not automatically lower residual risk. Gather more evidence, heighten monitoring, or apply precautionary measures until uncertainty is resolved.

## 10. Comparing Against Risk Appetite and Acceptance Thresholds

**Risk appetite** is the level and type of risk an organization is willing to pursue or retain to achieve objectives. **Risk tolerance** defines specific boundaries around that level for a given asset class, process, or timeframe.

To conclude residual risk, identify:

1. Applicable acceptance thresholds for the asset and data.
2. Current residual risk level and assessment confidence.
3. Legal, contractual, privacy, and mandatory policy obligations.
4. Existing exceptions or accumulated risks on the same asset.
5. Authorized decision-maker and review deadline.

A risk may sit below a technical threshold yet remain unacceptable if it violates legal or contractual obligations. Control proposers do not have authority to accept residual risk themselves; the decision belongs to the risk owner and approvers per the authority matrix.

## 11. Planning Residual Risk Treatment

If residual risk exceeds thresholds or confidence is insufficient, evaluate options:

- **Remediate:** fix code, upgrade dependencies, narrow permissions, or change configuration.
- **Mitigate:** add WAF, segmentation, rate limits, monitoring, or strengthened authentication.
- **Contain:** disable endpoints, isolate workloads, revoke credentials, or restrict egress.
- **Avoid:** retire functionality, remove the asset, or adopt a different design.
- **Accept:** time-bound acceptance by authorized approver, with rationale and compensating controls.

Every action needs an owner, priority, due date, completion criteria, and retest method. If acceptance is chosen, record residual risk, compensating controls, approver, expiration date, and review triggers. Never mark a finding as remediated merely because a plan exists or risk was accepted.

## 12. Case Study Example: Residual Risk of a Multi-Tenant API

A SaaS platform exposes a public API allowing users to read profiles. Review finds the service uses a shared multi-tenant database. The initial finding is the risk that a tenant A user could read tenant B profiles if object authorization is missing.

**Inherent risk:** public entry point, authenticated users can alter object IDs; if the service queries the database without tenant binding, other customers' data could be exposed. Impact is high due to sensitive data and multiple tenants sharing one database.

**Deployed controls:** service derives tenant context from verified principal; queries always bind tenant ID; authorization checks object ownership; response DTO strips internal fields; audit logs capture principal, object, and access decisions.

**Effectiveness assessment:** code review confirms query predicates; two-tenant test suite confirms user A cannot read tenant B objects; runtime logs show authorization denials recorded. However, an old export endpoint remains untested and a batch service shares the query layer.

**Residual risk:** the primary path is broken at object authorization, yet the export endpoint and batch service still carry verification gaps. Do not conclude risk is low across the entire platform. Add export testing, inspect the shared query layer, and check the batch service's principal. Meanwhile, restrict export permissions and heighten auditing on related endpoints.

Illustrative diagram:

```mermaid
flowchart TD
    U[User in tenant A] --> API[Public profile API]
    API --> AUTH[Verified principal and tenant context]
    AUTH --> OBJ[Object authorization]
    OBJ -->|Control enforced| DB[(Shared tenant database)]
    OBJ -. legacy export path not verified .-> EXP[Export endpoint]
    EXP --> DB
```

The diagram shows the verified control on the primary path and the gap on the export path. Conclusions must tie to API version, environment, and evidence at review time.

## 13. Residual Risk Assessment Record Template

An assessment record may include:

| Field | Content |
|---|---|
| Risk ID | Stable risk identifier |
| Asset / owner | Asset, environment, and accountable owner |
| Threat scenario | Actor, entry point, attack path, and objective |
| Inherent likelihood/impact | Pre-control assessment and rationale |
| Controls | Design, scope, and owner of each control |
| Control evidence | Effective config, tests, logs, and timestamps |
| Control effectiveness | Assessment of design, deployment, and operation |
| Residual likelihood/impact | Post-control levels and assessment basis |
| Confidence / uncertainty | Missing evidence, assumptions, and unknowns |
| Risk appetite comparison | Applicable threshold and conclusion |
| Decision | Remediate, mitigate, contain, avoid, or accept |
| Action owner / due date | Assignee and deadline |
| Approver / review date | Authorized approver and re-assessment date |

Example record:

```yaml
risk_id: RR-API-021
asset: multi-tenant-profile-api
scenario: cross-tenant-object-read
inherent_risk:
  likelihood: high
  impact: high
controls:
  - tenant-context-from-verified-principal
  - object-level-authorization
  - tenant-scoped-database-query
  - response-field-minimization
control_evidence:
  - code-review-PR-842
  - cross-tenant-test-report-119
  - authorization-audit-sample
residual_risk:
  likelihood: low-for-profile-read
  impact: high-if-bypass-occurs
  confidence: medium
unknowns:
  - legacy-export-endpoint-not-verified
decision: additional-verification-required
owner: profile-platform-team
review_trigger: export-test-and-query-layer-review
```

This is a structural example, not a conclusion for a real system. Clearly state scope, timestamp, and evidence; do not treat qualitative levels as precise math without calibrated methodology.

## 14. Tracking and Re-Assessing Residual Risk

Residual risk can shift when threats, assets, or control effectiveness change. Re-review when:

- New exploits, threat intelligence, or signs of active exploitation emerge.
- New endpoints open, new data is processed, or services move environments.
- Controls are disabled, drift, lose agents, or lose owners.
- IAM, network, DNS, API contracts, or dependencies change.
- Incidents, near misses, or failed retests occur.
- Exceptions expire, compensating controls fail, or risk appetite changes.
- New evidence alters confidence or likelihood/impact levels.

Schedule reviews by risk level and event triggers. A high residual risk requires more frequent review than a low risk with stable controls. Update the risk register, attack paths, control evidence, and decisions upon changes.

## 15. Testing Residual Risk Assessment Quality

Test the assessment process using scenarios:

1. Provide a control existing only in documentation without runtime evidence; reviewers must not mark it as confirmed effective.
2. Test only one endpoint when an API has multiple routes/versions; assessment must note the coverage gap.
3. Disable a log source or agent; confidence and residual risk must reflect the telemetry gap.
4. Provide a new exploit for the same threat scenario; reviewers must re-evaluate likelihood.
5. Change data classification or add tenants; reviewers must re-evaluate impact and blast radius.
6. Create one shared control covering multiple paths; assessment must examine failure modes and centralized dependencies.
7. Submit approval by an unauthorized risk owner; workflow must reject or escalate.
8. Reach an acceptance review date; record must be re-examined and status updated.
9. Retest discovers an alternative path still works; residual risk must be raised or finding reopened.
10. Check traceability from threat scenario to controls, evidence, decision, and action owner.

## 16. Residual Risk Assessment Checklist

- [ ] Threat scenario, asset, owner, entry point, and attack path are identified.
- [ ] Inherent risk is assessed before accounting for controls.
- [ ] Control design, deployment, and operating effectiveness are evaluated separately.
- [ ] Evidence reflects effective configuration and actual scope.
- [ ] Bypass paths, shared dependencies, and coverage gaps are evaluated.
- [ ] Residual likelihood and impact have rationale and confidence.
- [ ] Unknowns, assumptions, and evidence timestamps are clearly recorded.
- [ ] Risk appetite, tolerance, and mandatory obligations are compared.
- [ ] Decision and approval authority are identified.
- [ ] Remaining findings have action owners, priorities, due dates, and retests.
- [ ] Acceptances are time-bound with compensating controls and review triggers.
- [ ] Assessment is updated when threats, assets, or controls change.

## Conclusion

Residual risk assessment must begin from threat scenarios and assets, then verify the design, deployment, and operating effectiveness of each control. Remaining risk levels must reflect likelihood, impact, evidence, uncertainty, and alternative attack paths. Comparing against risk appetite determines whether to remediate, mitigate, contain, or grant time-bound acceptance; periodic and event-driven reviews keep decisions aligned as the system evolves.
