# Mapping findings to controls

## Learning objectives

After completing this lesson, you can:

- Explain the purpose of mapping security findings to security controls.
- Distinguish finding, root cause, control objective, control implementation, and effectiveness evidence.
- Identify appropriate controls by asset, entry point, data, identity, trust boundary, and attack path.
- Map one finding to multiple controls and multiple findings to a shared control.
- Distinguish preventive, detective, corrective, and compensating controls.
- Assess control coverage, design gaps, implementation gaps, operating effectiveness, and residual risk.
- Build a mapping matrix with owner, evidence, status, testing criteria, and remediation plan.
- Use mapping results to prioritize remediation and track attack surface reduction effectiveness.

## 1. Why map findings to controls?

A security finding describes a weakness, misconfiguration, missing control, or unsafe behavior discovered during a review, scan, audit, penetration test, or operations. Findings typically point to concrete symptoms: an API allows unauthorized object access, an administrative port is exposed publicly, secrets appear in a repository, logs fail to capture critical changes, or a subdomain still points to an uncontrolled resource.

A security control is an administrative, technical, or physical safeguard designed to prevent, detect, limit, or remediate risk. A control may be a policy, approval workflow, network segmentation, MFA, authorization check, secret management, logging, backup, or incident response procedure.

**Mapping findings to controls** is the process of linking each finding to control objectives and specific controls capable of addressing its root cause, exploitation conditions, or impact. Mapping helps:

- Turn technical findings into actionable tasks with owners and completion criteria.
- Determine whether existing controls are properly designed and implemented.
- Uncover gaps in architecture, configuration, processes, or operations.
- Avoid patching symptoms while overlooking root causes.
- Identify shared controls capable of mitigating multiple findings or attack paths.
- Measure control coverage and effectiveness with evidence.
- Tie remediation to internal requirements or appropriate frameworks.

Within the SECURITY_SECURITY_DESIGN_ATTACK_SURFACE module, mapping must rely on the asset inventory, entry points, data flows, trust boundaries, and attack paths. A finding is considered well addressed only when selected controls genuinely disrupt the identified exploitation path or consequence.

## 2. Distinguishing finding, weakness, control, and evidence

Related concepts that are not identical:

- **Finding:** observed outcome, e.g., endpoint returns another tenant's data.
- **Weakness/root cause:** underlying cause creating the finding, e.g., server fails to check object ownership.
- **Risk scenario:** potential event, e.g., authenticated user reads another customer's profile.
- **Control objective:** desired protective outcome, e.g., each request may access only objects the principal is authorized for.
- **Control:** concrete safeguard, e.g., authorization middleware verifying tenant and object ownership server-side.
- **Implementation:** how the control is configured or operated in the specific system.
- **Evidence:** data proving the control is designed, implemented, and operating.
- **Residual risk:** risk remaining after controls operate.

For example, the finding "database port reachable from user subnet" is an observation. Root causes may include an overly broad security group subnet, missing host firewall rules, or placing the database in the wrong network zone. The control objective is ensuring only authorized workloads connect to the database. Controls may include segmentation, security groups, host firewalls, workload identities, database authentication, and monitoring.

Do not map directly based merely on keywords in the finding title. Verify root cause and attack path to select effective controls.

## 3. Defining finding scope and context

Before mapping, normalize finding details:

| Field | Required content |
|---|---|
| Finding ID | Unique identifier and status. |
| Title/category | Brief description and weakness category. |
| Asset | Asset ID, host, application, API, cloud resource, or identity. |
| Environment | Production, staging, development, or other environment. |
| Entry point | Internet, partner, user zone, management, CI/CD, or internal workload. |
| Evidence | Request/response, config, log, scan result, or test record. |
| Preconditions | Privileges, state, version, and exploitation conditions. |
| Impact | Confidentiality, integrity, availability, and business impact. |
| Attack path | Steps and trust boundaries leading to target asset or data. |
| Owner | Technical owner, business owner, and risk owner. |
| Confidence | Confirmed, likely, potential, or unverified. |

A finding lacking an asset or evidence may lack sufficient basis for accurate mapping. Flag unknown parts and request info from the owner; never assume a control exists without verification.

## 4. Root cause analysis before selecting controls

A finding can stem from multiple layers of causes:

- **Design gap:** architecture or requirements omit a needed control.
- **Implementation gap:** control exists in design, but code or configuration implements it incorrectly.
- **Configuration drift:** runtime configuration diverges from baseline or IaC.
- **Operational gap:** process is not executed properly or lacks an owner.
- **Coverage gap:** control omits certain accounts, hosts, routes, tenants, or environments.
- **Monitoring gap:** control may block actions, yet telemetry cannot detect failures.
- **Lifecycle gap:** assets, permissions, certificates, DNS records, or exceptions are not revoked on time.
- **Dependency gap:** control protects one component but leaves paths through another service or vendor unprotected.

### Root cause analysis questions

1. What was observed and what evidence confirms it?
2. Which conditions allowed that behavior to occur?
3. Which component is responsible for checking or preventing the behavior?
4. Is the control missing from design, unimplemented, misconfigured, or not operating?
5. Does the control cover all assets, endpoints, identities, and environments?
6. Are there bypasses or alternative paths in the attack path?
7. If this finding is fixed, could the root cause recur elsewhere?

For instance, an API exhibiting BOLA is not merely "missing an ID check". Causes may include authorization enforced only on the frontend, the backend trusting client-sent tenant IDs, a service identity permitted to read all tenants, or test suites lacking negative authorization cases. Mapping must address these exact layers.

## 5. Control objectives and control types

### 5.1 Control objectives

Control objectives state desired outcomes independent of any specific product. Examples:

- Only authenticated and authorized principals access resources.
- Only required network sources and workloads connect to services.
- Secrets are stored, issued, used, rotated, and revoked securely.
- Changes to domains, DNS, and cloud exposure are approved, logged, and detected.
- New assets and endpoints are inventoried prior to or immediately upon exposure.
- Findings have assigned owners, are remediated by risk level, and are retested.

One objective can be supported by multiple controls across different layers. Multiple objectives can also be supported by a single foundational control.

### 5.2 Classification by function

| Type | Purpose | Example |
|---|---|---|
| Preventive | Stops risky behavior or conditions from occurring. | MFA, authorization checks, firewall deny rules, branch protection. |
| Detective | Identifies anomalous behavior or states. | Audit logs, alerts, drift detection, EDR. |
| Corrective | Restores safe state or remediates after occurrence. | Revoking tokens, rolling back DNS, patching, restoring backups. |
| Deterrent | Reduces likelihood or intent of violations. | Warning banners, policy enforcement, disciplinary processes. |
| Compensating | Reduces risk when primary controls cannot yet be deployed. | Temporary segmentation, WAF rules, time-bound allowlists. |
| Recovery | Restores services and data following incidents. | Backups, disaster recovery, failover, and restore exercises. |

A single control can serve multiple roles. For instance, a WAF may block some requests (preventive) and log anomalous requests (detective), yet it does not replace proper authorization inside the application.

### 5.3 Classification by management layer

- **Governance/administrative:** policies, standards, approvals, training, ownership, and reviews.
- **Technical:** IAM, networking, application code, encryption, endpoint protection, logging, and automation.
- **Physical:** access controls for server rooms, hardware, and storage media.

Mapping should examine all three layers where applicable. A technical control can fail if it lacks an owner, change workflow, or protected administrative privileges.

## 6. Selecting frameworks and control catalogs

Organizations may use internal control catalogs or reference frameworks such as NIST Cybersecurity Framework, NIST SP 800-53, ISO/IEC 27001 Annex A, CIS Controls, OWASP ASVS, or industry mandates. Frameworks differ in purpose, structure, and versions.

Mapping principles:

- Use the framework adopted by the organization as its baseline or reference source.
- Record version, control name, and applicability scope.
- Do not treat similar control names as proof that two controls are fully equivalent.
- Distinguish control requirements from actual implementations.
- Keep internal mappings stable to track changes across framework updates.
- If a finding matches no existing catalog control, record a gap or propose a new control.

Frameworks standardize terminology and scope; they do not by themselves prove controls are operating. A mapping row in a spreadsheet does not replace evidence or effectiveness testing.

## 7. Principles for mapping findings to controls

### 7.1 Many-to-many mapping

A single finding may require multiple controls to address different conditions. Conversely, a foundational control can mitigate multiple findings.

Examples:

- A BOLA finding may require object-level authorization, tenant isolation, negative tests, logging, and service identity review.
- An exposed admin port finding may require network segmentation, identity-aware access, MFA, host firewalls, and monitoring.
- An inventory/drift detection control can help spot new domains, new APIs, new listeners, and out-of-baseline cloud resources.

Do not force each finding onto exactly one control if risk stems from multiple causes or spans multiple defense layers.

### 7.2 Mapping by root cause and attack path

For each finding:

1. Identify entry points and exploitation conditions.
2. Identify assets, identities, data flows, and trust boundaries.
3. Identify controls needed to block each step or bound impact.
4. Identify detective controls for when preventive controls fail.
5. Identify corrective/recovery controls if an incident occurs.
6. Verify controls cover the entire path.

### 7.3 Prioritizing controls that address root causes

Prioritize fixing controls where the weakness originates. For example, authorization bugs should be fixed in server-side policies or the service layer. A WAF rule may serve as temporary mitigation, but does not fully resolve missing server permission checks.

### 7.4 Evaluating controls by evidence

Each mapped control must have:

- Control objective and concrete description.
- Owner and asset scope.
- Implementation approach and enforcement location.
- Configuration or process evidence.
- Verification methods for design and operating effectiveness.
- Results, test dates, and exceptions.

Do not mark a control "implemented" merely because a policy exists or a product was purchased. Evidence of configuration and actual behavior is required.

## 8. Mapping matrix and data structure

A mapping matrix may include these fields:

| Field | Meaning |
|---|---|
| Finding ID | Original finding identifier. |
| Root cause | Verified cause or hypothesis. |
| Asset/attack path | Asset, entry point, data flow, and trust boundary. |
| Risk scenario | Risk scenario if left unaddressed. |
| Control objective | Protective outcome to achieve. |
| Control ID/name | Identifier and name in the control catalog. |
| Control type | Preventive, detective, corrective, compensating, or recovery. |
| Control owner | Accountable person or team. |
| Implementation | How the control is deployed. |
| Coverage | Protected assets, environments, endpoints, identities, and dependencies. |
| Evidence | Configs, logs, tests, approvals, or documentation. |
| Effectiveness | Design adequacy and operating effectiveness. |
| Gap | Missing, flawed, partial coverage, or unverified. |
| Residual risk | Remaining risk after controls. |
| Action/owner/due date | Remediation action, owner, and deadline. |
| Retest criteria | Specific conditions to verify completion. |

### Mapping relationships

- **Direct:** control directly addresses root cause or exploitation condition.
- **Supporting:** control helps reduce likelihood, detect, or limit impact.
- **Compensating:** temporary control reducing risk until primary control can be deployed.
- **Not applicable:** control is irrelevant in the verified context; rationale required.
- **Candidate:** control appears suitable, pending owner confirmation or evidence.

These statuses separate controls that genuinely resolve a finding from generally related controls.

## 9. Evaluating design adequacy and operating effectiveness

Two questions must be answered separately:

- **Design adequacy:** if the control is implemented and operated properly, is it sufficient to address the risk scenario?
- **Operating effectiveness:** is the control actually implemented properly and working consistently across the scope needing protection?

For example, a policy stating only the API service identity may connect to the database may have sound design. However, if the security group still allows the entire subnet or shared credentials exist, operating effectiveness fails.

### Control statuses

| Status | Meaning |
|---|---|
| Designed | Approved control design or policy exists. |
| Implemented | Control is deployed within defined scope. |
| Operating | Evidence confirms the control operated during the review period. |
| Partially effective | Covers only a subset of assets, flows, or conditions. |
| Ineffective | Control fails objective or has verified bypasses. |
| Not tested | Insufficient evidence to draw a conclusion. |
| Exception | Approved exception with clear scope and expiry. |

Do not collapse "designed", "implemented", and "operating" into one generic status. A control may be well-designed yet undeployed, or deployed yet malfunctioning.

## 10. Mapping across common finding categories

| Finding | Control objective | Applicable controls | Evidence/validation |
|---|---|---|---|
| API BOLA/IDOR | Access only authorized objects. | Server-side object authorization, tenant isolation, negative tests. | Policy, code review, A/B tests on fixtures. |
| Public admin endpoint | Only authorized principals and network zones can access. | Private ingress, segmentation, MFA, identity-aware proxy. | Gateway/firewall config, tests from allowed/disallowed sources. |
| Secret in repository | Secrets remain undisclosed and revocable. | Secret manager, secret scanning, short-lived credentials, rotation. | Scan results, secret inventory, revoke/rotation evidence. |
| Weak TLS | Connections protect confidentiality and integrity. | TLS baseline, certificate lifecycle, secure cipher policy. | Config scans and handshake tests. |
| Missing audit logs | Critical actions are traceable. | Centralized logging, audit policy, alerts, and retention. | Log events, pipeline health, alert tests. |
| Dangling CNAME | Hostnames point only to controlled targets. | DNS lifecycle review, ownership validation, decommission checklist. | Zone snapshots, provider/account evidence, resolution retests. |
| Vulnerable dependency | Components are inventoried and updated. | Dependency scanning, SBOM, patch process, signed artifacts. | SBOM, scans, release records, and version verification. |
| Unintended public cloud storage | Only authorized principals access data. | Block public access, IAM policy, encryption, access logging. | Cloud config, policy evaluation, access tests. |
| Ownerless listener | Only needed services are exposed. | Asset/service inventory, host firewall, network policy, drift alerts. | Socket inventory, firewall configs, reachability tests. |
| Missing MFA on admin | High privileges are protected by strong auth. | Phishing-resistant MFA, conditional access, privileged access management. | IAM policies and sign-in tests. |

These controls are illustrative. Select final controls according to the specific system's architecture, policies, threat model, and evidence.

## 11. Case study: mapping an API authorization finding to controls

### 11.1 Context

An order management application exposes a public API. A staging pentest using two customer test accounts finds that user A can read user B's test order by changing the order ID. The finding is confirmed using synthetic data.

Initial details:

- Finding: API-SEC-014, object-level authorization missing.
- Asset: Order API, staging; production API shares the same code path.
- Entry point: Internet via API gateway.
- Identity: customer OAuth access token.
- Data: order details, shipping address, and payment status.
- Root cause: service validates token signature/validity but fails to verify order ownership server-side.
- Attack path: customer token → Order API → Order Service → Orders database.
- Impact: unauthorized order data access if similar conditions exist in production.

### 11.2 Defining the control objective

The control objective is: every request to read or modify an order must undergo permission checks based on principal, tenant, object ownership, and business state on the server. Clients must not determine tenant or owner merely by supplying an ID.

### 11.3 Control mapping

| Sample Control ID | Control | Role | Mapping | Required evidence |
|---|---|---|---|---|
| APP-AUTH-01 | Server-side object authorization | Preventive | Direct | Policies and A/B object access tests. |
| APP-TENANT-02 | Tenant context isolation | Preventive | Direct | Tenant context from authenticated identity; do not trust client-set headers. |
| SDLC-TEST-04 | Negative authorization test suite | Detective/Preventive | Direct | Automated tests for cross-tenant users and different roles. |
| IAM-SVC-03 | Least privilege for Order Service identity | Preventive | Supporting | Reviewed database roles and service permissions. |
| LOG-API-02 | Audit access to sensitive data | Detective | Supporting | Sanitized logs of principal, object reference, decision, and request ID. |
| IR-APP-01 | Unauthorized access investigation procedure | Corrective | Supporting | Playbook, owner, and traceability checks. |

### 11.4 Gap assessment

- APP-AUTH-01 is not implemented consistently across all routes.
- APP-TENANT-02 exists at the gateway, yet Order Service still reads some tenant context from requests.
- SDLC-TEST-04 lacks negative tests for other users' objects.
- IAM-SVC-03 holds read privileges on more tables than necessary; separate review needed to reduce blast radius.
- LOG-API-02 logs requests but fails to record authorization decisions traceably.

### 11.5 Remediation plan

1. Fix authorization in Order Service using authenticated principal/tenant context.
2. Add positive and negative tests for all order read/edit operations.
3. Audit other routes sharing the same repository or service methods.
4. Narrow the Order Service database role to functional requirements.
5. Add minimal audit events to investigate anomalous object access.
6. Retest in staging using two test accounts and synthetic resources.
7. Verify the production deployment version and monitor alerts post-release.

### 11.6 Finding closure criteria

- User A can read A's orders per policy.
- User A cannot read or modify B's orders.
- Modifying client-supplied tenant IDs or object IDs does not bypass permissions.
- Support roles access objects only per case assignment and policy.
- Negative tests run in the pipeline with saved results.
- Database roles no longer carry identified excess permissions.
- Logs capture sufficient investigative data without storing tokens or excess sensitive data.
- Owner and reviewer confirm retest evidence.

A WAF rule may be applied temporarily if suitable patterns exist, but does not replace server-side authorization. While remediation is pending, document compensating controls, scope, owner, expiry, and residual risk.

## 12. Case study: mapping an exposed management port finding

A host runs an administrative interface on a dedicated port. Review finds the port is reachable from user subnets beyond operational needs.

### Finding and root cause

- Asset: management service on a VM.
- Entry point: user network.
- Root cause: firewall rule permits an overly broad subnet; service binds on unneeded interfaces.
- Impact: increased discoverability and reachability of the administrative interface.

### Control mapping

| Control objective | Control | Evidence |
|---|---|---|
| Only management network connects | Network segmentation and firewall allowlist | Rules and reachability tests from both zones. |
| Admin requires strong identity | MFA and privileged access management | IAM policy and sign-in tests. |
| Reduce listener surface | Bind address and host firewall baseline | Socket inventory and host configs. |
| Detect changes | Firewall/DNS/configuration auditing | Audit events and alert tests. |
| Manage exceptions | Change approval and expiry | Tickets, approvers, and review dates. |

Post-remediation, verify legitimate admin paths still function via approved bastions or proxies while user subnets lack direct access. Record before/after evidence and update the inventory.

## 13. Compensating controls and residual risk

A compensating control is an alternative or supplemental measure used when the primary control cannot yet be fully deployed. It requires:

- Reason the primary control is not yet feasible.
- Risk scenario and scope needing compensation.
- Risk-reduction mechanism and limitations.
- Covered assets, endpoints, identities, or data.
- Owner, approver, and expiration date.
- Evidence of configuration and testing.
- Plan for deploying the primary control or re-evaluating.

For example, while awaiting authorization code fixes, API routes can be restricted via a gateway to narrow access. However, gateways do not always possess object ownership context, so BOLA cannot be declared fully eliminated without verification.

Residual risk is the risk remaining after controls operate. Explicitly document exploitability, impact, coverage gaps, dependencies, and evidence limitations. Risk acceptance requires authorized sign-off, scope, and expiry; mapping a control does not automatically mean risk is accepted.

## 14. Assessing coverage and control gaps

Common gap categories:

- **Missing control:** no control exists for a needed objective.
- **Design gap:** existing control is insufficient to address the risk scenario.
- **Implementation gap:** control is undeployed across a subset of assets.
- **Configuration gap:** misconfiguration or drift from baseline.
- **Operating gap:** control is not executed at required cadence or lacks evidence.
- **Monitoring gap:** control failures go undetected.
- **Ownership gap:** lacks an accountable party or escalation path.
- **Evidence gap:** insufficient evidence to conclude effectiveness.
- **Exception gap:** exception lacks expiry, approver, or review.

### Measuring coverage

Coverage requires an explicit denominator. Example:

~~~text
Control coverage =
Number of assets/operations protected and verified by control
------------------------------------------------------------- x 100%
Total in-scope assets/operations requiring protection
~~~

Suppose 80 API operations are in scope and 68 have verified authorization policies. Coverage by this criterion is 85%. The figure does not prove the policies are sound; verify design and operating effectiveness via test cases.

Measure separately:

- Asset coverage.
- Endpoint/operation coverage.
- Identity/role coverage.
- Environment coverage.
- Logging/alert coverage.
- Evidence freshness.

Do not combine disparate ratios into a single aggregate score without a clear weighting methodology.

## 15. Testing control effectiveness

Choose test methods matching the control:

| Control | Test method | Expected outcome |
|---|---|---|
| Authorization | Positive/negative tests using synthetic users and objects. | Only authorized objects can be acted upon. |
| Network segmentation | Tests from authorized and unauthorized source zones. | Needed flows work; others are blocked. |
| MFA | Policy review and sign-in tests by role. | High privileges require appropriate MFA. |
| Secret management | Review secret inventory, access policy, and rotation evidence. | Secrets are not hardcoded and can be revoked/rotated. |
| Logging | Trigger test events and trace end-to-end. | Events reach destination with actor/timestamp and trigger alerts as needed. |
| DNS lifecycle | Reconcile zones, target ownership, and test record decommissioning. | No dangling records remain in scope. |
| Patch management | Reconcile asset versions, deployments, and scan retests. | Patched versions deployed across the entire scope. |
| Backup/recovery | Scheduled restore exercises. | RTO/RPO targets met and restored data valid. |

Testing must be approved, use synthetic data where possible, and obey impact limits. A configuration screenshot does not replace behavioral testing; one passing test does not prove all assets are covered.

## 16. Prioritizing mapping and remediation

Prioritize based on:

- Finding severity and confidence.
- Exploitability, exposure, and evidence of active exploitation.
- Business criticality and data classification.
- Attack path, privilege level, and blast radius.
- Control gaps and coverage levels.
- Implementation feasibility, dependencies, and remediation time.
- Interim residual risk.

A shared control can mitigate multiple findings. For instance, service identity governance and least privilege reduce risks across APIs, databases, storage, and cloud control planes. However, verify each protected path and test separately rather than treating an IAM rollout as an automatic cure for all authorization bugs.

### Action plan

Each action should specify:

1. Related finding and control gap.
2. Root-cause remediation action.
3. Technical owner and approver as needed.
4. Covered assets/environments.
5. Deadline and milestones.
6. Dependencies or change windows.
7. Interim compensating controls.
8. Retest criteria and required evidence.

## 17. Managing mappings across the lifecycle

Mappings must be updated when context changes:

- Findings are confirmed, merged, reclassified, or closed.
- Assets, endpoints, domains, or cloud resources are added/removed.
- API authorization, IAM roles, network policies, or DNS targets change.
- Controls are replaced, upgraded, or transferred to new owners.
- Frameworks or control catalogs change versions.
- Exceptions expire or risk acceptances are reviewed.
- Retests show controls are no longer effective or have new bypasses.

Preserve mapping and evidence history. Do not overwrite past test results, as they demonstrate how control effectiveness changed over time.

### Tracking metrics

- Finding-to-control mapping coverage.
- Percentage of findings with verified root causes.
- Percentage of controls with current owners and evidence.
- Percentage of controls tested on schedule.
- Count of open design gaps and implementation gaps.
- Count of assets/endpoints lacking control coverage.
- Count of overdue compensating controls or exceptions.
- Remediation retest pass rate.
- Residual risk by business service and attack path.

Metrics require scope, denominator, timestamp, and calculation method. High mapping coverage does not mean low risk if mapped controls are not operating.

## 18. Common mistakes

| Mistake | Why it is dangerous | How to improve |
|---|---|---|
| Selecting controls by finding keywords | May fail to address root causes. | Analyze weakness, preconditions, and attack path first. |
| Mapping one finding to only one control | Misses preventive, detective, and corrective layers. | Use many-to-many mapping by objective. |
| Attaching framework IDs to claim compliance | Mapping proves neither deployment nor effectiveness. | Gather evidence and test operating effectiveness. |
| Treating a purchased product as an operating control | May be unconfigured or omit assets. | Verify deployment, scope, and runtime behavior. |
| Using compensating controls permanently | Temporary risks can be forgotten. | Assign owner, expiry, approver, and primary control plan. |
| Ignoring residual risk | Decision-makers remain unaware of remaining risk. | Document impact, likelihood, gaps, and evidence limits. |
| Reporting coverage without denominators | Percentages cannot be interpreted or compared. | Publish scope, population, and pass criteria. |
| Skipping retests after remediation | Controls may miss root causes or allow bypasses. | Retest positive/negative paths and update evidence. |
| Failing to update mappings when systems change | Mappings grow stale. | Synchronize with change, release, and asset lifecycles. |

## 19. Checklist for mapping findings to controls

- [ ] Findings have ID, asset, owner, evidence, impact, and confidence.
- [ ] Root cause, preconditions, and attack path are analyzed.
- [ ] Control objectives clearly state protective outcomes to achieve.
- [ ] Selected controls address root causes or bound impact with rationale.
- [ ] Preventive, detective, corrective, and recovery controls are considered.
- [ ] Many-to-many mapping is used when findings or controls span multiple layers.
- [ ] Control IDs, framework/version, and applicability scope are recorded.
- [ ] Owner, implementation, asset coverage, and evidence are defined.
- [ ] Design adequacy and operating effectiveness are evaluated separately.
- [ ] Missing/design/implementation/operating/monitoring/evidence gaps are classified.
- [ ] Compensating controls have scope, approver, expiry, and replacement plans.
- [ ] Residual risk is documented and accepted by proper authority.
- [ ] Remediation has owner, due date, dependencies, and retest criteria.
- [ ] Mappings are updated alongside releases, changes, and retests.

## 20. Self-check

**Scenario 1:** An API has a BOLA flaw. The team proposes adding a WAF rule and marking the finding covered by a control. Is this assessment sufficient?

**Suggested answer:** No. A WAF may reduce some requests but does not guarantee the server checks object ownership. Map direct controls as server-side authorization, tenant isolation, and negative tests; a WAF is only a compensating/supporting control if verified.

**Scenario 2:** The organization purchased a SIEM and has dashboards. Can the logging/monitoring control be marked operating?

**Suggested answer:** Not solely from purchasing a product or having dashboards. Verify log sources, coverage, actor/timestamp fields, pipeline health, retention, alert rules, and end-to-end event testing.

**Scenario 3:** A control is deployed on 90% of in-scope servers. Can you conclude control coverage is 90%?

**Suggested answer:** Only when the denominator is all servers needing protection and "deployed" criteria are verified. Break down coverage by asset, environment, and service; also verify whether the control operates effectively on that 90%.

**Applied exercise:** Pick three verified findings in an application or cloud environment: one authorization flaw, one exposure misconfiguration, and one logging gap. For each finding, record asset, root cause, entry point, attack path, impact, and evidence. Define the control objective; map at least one direct control, one supporting/detective control, and one corrective action. Build a mapping matrix with owner, coverage, evidence, design/operating status, gaps, residual risk, and retest criteria. Use test data and approved scope when verifying effectiveness.

## Conclusion

Mapping findings to controls transforms security discoveries into measurable control plans. Understand root causes and attack paths, define control objectives, select controls by role, specify owners and scope, and verify with evidence. Mappings can be many-to-many; declaring a control or attaching a framework ID to a finding does not prove risk has decreased. Design adequacy, implementation, operating effectiveness, control gaps, and residual risk must be evaluated separately and maintained across the asset lifecycle.
