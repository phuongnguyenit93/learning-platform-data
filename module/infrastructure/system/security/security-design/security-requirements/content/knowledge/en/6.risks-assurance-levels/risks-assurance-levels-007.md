# Low, Medium, and High Assurance

## 1. Assurance Is Substantiated Confidence

In security, **assurance** expresses the evidence-supported confidence that a system, component, or process meets stated security requirements within a defined scope and set of conditions.

A meaningful claim typically answers:

> What basis supports believing this requirement is met, on which version, in which environment, and under what limitations?

For example, "the service has authorization" is information about a mechanism. "In-scope data read paths have been verified across tenant, role, permission states, and error branches on the specified policy version" is part of an assurance argument.

**Low, medium, and high assurance** are three levels describing evidence needs and quality under a convention. Specific meanings must be defined before application. In this lesson, they are illustrative internal assurance profiles, not certification tiers or equivalents to an external standard.

This lesson focuses on how to:

- Distinguish assurance level from risk level and control strength.
- Define appropriate evidence for low, medium, and high assurance.
- Choose levels based on consequences, trust boundaries, and uncertainty.
- Specify verification requirements with scope, performers, and acceptance criteria.
- Maintain evidence relevance across the development lifecycle.

## 2. Distinguishing Assurance from Related Concepts

| Concept | Core Question | Example |
|---|---|---|
| Security objective | What needs protection? | Users of tenant A must not read tenant B's data |
| Security requirement | What behavior must the system exhibit? | Server verifies tenant and object permissions before returning data |
| Control | How is the requirement implemented? | Access policy and enforcement points at API, service, and data store |
| Risk | What could happen and with what consequences? | Bug in tenant check leads to cross-customer data disclosure |
| Assurance | Why believe the requirement is met? | Design, testing, configuration, and independent review support the conclusion |
| Risk assessment confidence | How certain are judgments of likelihood and impact? | Insufficient logs to evaluate real-world exploitation frequency |

A system with strong controls that remain unverified may still lack assurance. Conversely, crystal-clear evidence that a weak control works properly does not mean the security objective is met; examine whether the requirements and design actually address the threat.

### 2.1. High Risk Increases Evidence Needs

When a deviation could expose multi-customer data, alter admin privileges, or disrupt critical business functions, organizations typically need deeper evidence and higher review independence before making decisions.

However:

- High risk does not automatically prove a system achieved high assurance.
- Low risk does not permit dropping mandatory requirements or baseline controls.
- High assurance does not mean zero remaining risk.
- One assurance level does not automatically apply to all components and versions.

Separate the **target level** from the **proven level**. Picking high assurance in a plan only defines the work to do; concluding it was achieved must rest on real evidence.

### 2.2. System Assurance Is Not Just Authentication Strength

User authentication is one part of security. Assurance in this lesson also covers authorization, data, logging, configuration management, and recovery requirements.

A system requiring multi-factor authentication can still return the wrong tenant, log tokens, or restore revoked permissions. Do not substitute an authentication level for assurance evaluation across all these requirements.

## 3. Structure of an Assurance Argument

An assurance record should have four parts:

1. **Claim to prove:** the security requirement or property, with clear scope.
2. **Argument:** why the evidence sufficiently supports the claim.
3. **Evidence:** concrete outputs from design, configuration, testing, review, or operations.
4. **Assumptions and limits:** conditions under which the conclusion holds and what remains unproven.

Example:

| Part | Illustrative Content |
|---|---|
| Claim | Report download flow does not return another tenant's files to unauthorized users |
| Scope | Download API, file store, legacy download paths, and policies of the stated release |
| Argument | Identity and tenant come from trusted source; permissions checked on download; store blocks public downloads |
| Evidence | Design flow, store config, cross-tenant tests, post-revocation tests, and policy review |
| Assumptions | Identity service and tenant source operate per confirmed contract |
| Limitations | Excludes file copies recipients already downloaded and forwarded outside system scope |

Conceptual diagram:

```mermaid
flowchart TD
    C["Security claim within defined scope"] --> A["Argument on design and execution"]
    A --> D["Design evidence"]
    A --> T["Testing evidence"]
    A --> O["Configuration and operational evidence"]
    H["Assumptions, limits, and dependencies"] --> C
    V["Version and environment"] --> C
```

Having lots of evidence does not automatically form a good argument. Show which part of the claim each piece of evidence supports and what gaps remain.

### 3.1. Characteristics of Useful Evidence

Evidence should be evaluated on:

- **Relevance:** does it prove the exact requirement under review?
- **Coverage:** which paths, roles, states, and environments were checked?
- **Depth:** was only config inspected, or were behavior, error branches, and bypass attempts observed?
- **Reliability:** are the methodology, tools, and performers appropriate?
- **Independence:** who can uncover and challenge the implementer's assumptions?
- **Currency:** does the evidence still apply to the current version?
- **Traceability:** can requirements, results, discrepancies, and decisions be connected?

A screenshot of an encryption toggle does not prove proper authorization. A clean scan report does not prove absence of business-logic flaws. Stale test results must be re-evaluated if related design or configs changed.

## 4. Low, Medium, and High Assurance Profiles

The table below is an illustrative convention for planning. At every level, mandatory in-scope requirements must still be met; lower levels cannot be used to turn a failed requirement into a pass.

| Aspect | Low Assurance | Medium Assurance | High Assurance |
|---|---|---|---|
| Claim scope | Narrow, few boundaries and dependencies; limits stated explicitly | Covers business flow and related components | Covers boundaries, alternate paths, and critical claim dependencies |
| Requirements | Acceptance criteria and accountable owner exist | Traceability across requirements, risks, and enforcement points | Argument for requirement completeness against key threats |
| Design | Mechanism and key configs described | Reviews data flow, identity, permissions, and error handling | Deep review of trust boundaries, control composition, and bypass potential |
| Testing | Checks main behavior and relevant denials in narrow scope | Adds errors, state transitions, integration, and alternate paths | Adds threat-driven adversarial tests, concurrency, exploit chains, and recovery where relevant |
| Independence | Performer may belong to implementing team; someone remains accountable for accepting evidence | Reviewer differs from author on critical parts | Competent reviewer independent of creating the evaluated design, code, or config |
| Environment | Test environment and differences explicitly recorded | Reconciles configs affecting the requirement | Proves key security properties represent production and checks remaining differences |
| Evidence record | Results, version, scope, and limits | Traceability matrix plus discrepancies and handling decisions | Record of arguments, evidence, challenges, and authorized decisions |
| Maintenance | Re-run when related parts change | Integrates release checks and operational reviews | Change-impact analysis, invalidation criteria, and risk-based re-verification |

### 4.1. Low Assurance

Low assurance suits claims with limited consequences, clear scope, and few critical uncertainties. For instance, verifying read access for an approved public user guide may have a relatively narrow scope.

Still confirm the published version, edit permissions, and related admin paths. If a claim was tested on only one path, restrict conclusions to that path; do not generalize to "the whole system is secure."

### 4.2. Medium Assurance

Medium assurance suits cases requiring coordination across multiple roles, components, or business states. For instance, an internal feature modifying inventory status requires checking edit rights, state transition rules, errors, and change history.

Evidence must show integrated behavior rather than isolated component results. Reviewers must check assumptions across application, identity, and data teams.

### 4.3. High Assurance

High assurance suits claims where deviations carry major consequences or complex protection boundaries—for example, ensuring multi-tenant data is never misrouted in an asynchronous export flow.

Focus on scope completeness, argument quality, bypass vectors, dependency failures, and independent review. Depending on requirements, formal analysis or specialized techniques may apply to critical logic. Do not assume every high-assurance case mandates the exact same technique.

High assurance remains a conditional conclusion bounded by scope and evidence. It is not a guarantee that every conceivable state was tested or all future bugs eliminated.

## 5. Selecting Assurance Level by Risk and Decision Scope

### 5.1. Factors to Consider

| Factor | Decision Question |
|---|---|
| Impact | If the requirement is violated, are consequences severe, widespread, or hard to reverse? |
| Exploitability | Is there an easy access path, motivated actor, or already reproduced weakness? |
| Data and privileges | Are sensitive data, admin privileges, or bulk export capabilities involved? |
| Trust boundaries | Are multiple tenants, organizations, services, or vendors crossed? |
| Complexity | Are background jobs, caches, concurrency, multiple states, or multiple paths present? |
| Uncertainty | Are key assumptions untested or evidence no longer matching? |
| Applicable obligations | Do mandatory requirements, contracts, or policies set a minimum verification bar? |
| Dependencies | Does the conclusion rely on identities, configs, or controls of other components? |

Do not sum factors into a score without a defined rule. One massive consequence or critical boundary can suffice to raise evidence needs.

### 5.2. Selection Steps

1. Write the security claim and the decision to support, such as authorizing feature release.
2. Identify assets, data, users, environments, and in-scope paths.
3. Analyze threats, consequences, and assumptions.
4. Determine minimum evidence per policy and applicable obligations.
5. Select low, medium, or high profile, then tailor to the scenario.
6. Record methods, performers, reviewers, and acceptance criteria.
7. Have proper authority approve the plan and make the post-evidence decision.

If resources are insufficient for the required level, adjust scope, defer the decision, or process an exception under authority. Do not lower target labels just to match schedules.

### 5.3. Select per Function While Examining Shared Dependencies

One product might contain:

- Public documentation reading scope with narrow evidence needs.
- Internal business scope needing integration verification.
- Administrative or multi-tenant data scope needing deep evidence.

However, a shared identity service, permission policy engine, or config store can be a critical dependency of the high-assurance scope. They cannot be ignored just because the feature under review is called "report export."

Nor should system assurance be inferred by averaging component levels. Component interactions, interfaces, and assumptions require separate evidence.

### 5.4. Better Evidence Does Not Automatically Alter Protection Mechanisms

Increasing assurance can reduce uncertainty or uncover a flaw needing repair. Only when design, implementation, or operations are appropriately changed is there basis to say a risk path decreased.

A deep review might raise the risk rating by exposing previously unknown exploit paths. That is vital decision information, not proof that the assurance process failed.

## 6. Same Requirement, Different Evidence Needs

Consider an illustrative requirement:

> Within at most 5 minutes of the access management system receiving a valid revocation notice, corresponding data read rights must lose effect across in-scope paths, including existing sessions and tokens.

The requirement does not become optional under low assurance. What changes is that claim scope and how evidence is gathered and evaluated must scale proportionally with risk.

| Profile | Example Evidence Construction |
|---|---|
| Low | For a simple feature with one defined read path: check notice source, start timestamp, open session, post-revocation behavior, and TTL config. Conclusion applies strictly to that scope. |
| Medium | For a multi-component flow: add relevant roles, APIs, tokens, permission caches, notice failures, and end-to-end timing tests. Have someone else review results and limits. |
| High | For high-consequence data boundaries: inventory alternate paths, queued jobs, concurrency, disconnects, caching policies, and recovery; obtain independent review of completeness and timing measurements. |

If a low-profile scope actually has a second untested read path, update scope and evidence. Never use results from one path to claim the requirement holds across both.

Points to fix prior to verification:

- Measurement start is when the system receives the notice, not when the employee leaves—unless defined otherwise in the requirement.
- Measurement end is when permissions are genuinely unusable across relevant paths.
- Old sessions, tokens, and caches must be handled per requirement.
- Test environment, identities, data, and configs must be recorded.
- Discrepancies must be logged and assigned for handling.

Code coverage scores or test case counts can aid analysis. They do not themselves prove permission boundaries are thoroughly verified.

## 7. End-to-End Scenario: Multi-Tenant Report Export

### 7.1. Context and Target Level

A platform serves multiple enterprises. Each enterprise is a **tenant** with separate users and data. Staff can request customer reports; jobs process in the background and store files for later download.

Data in scope **EXPORT-007** includes contact details and transaction history approved for business export. The scenario is hypothetical; timelines in requirements illustrate specification style.

Main flow:

**User -> request API -> queue -> report worker -> file store -> download API.**

Key threats:

1. User alters tenant or filters to fetch another enterprise's data.
2. User loses permissions after creating a request yet the job still runs or file stays downloadable.
3. Worker uses broad service permissions to produce output exceeding requester rights.
4. Direct download path bypasses authorization API.
5. Logs, temp files, or restores create copies with improper permissions.

The data owner confirms purpose, field sets, and permitted recipients. Application, data, and platform teams implement within scope. A separate authority decides residual risk.

Due to multi-customer exposure impact and multi-boundary flow, the team selects **high assurance as the target for the tenant isolation and export permission claim**. This decision covers dependencies directly affecting the claim, not only the file-generating worker.

### 7.2. Security Behavior Requirements

| ID | Illustrative Requirement |
|---|---|
| SEC-ID-01 | Export requesters and export policy admins must use personal identities meeting MFA per scenario policy. Workers hold separate service identities and scopes without substituting for requester business rights. |
| SEC-TEN-01 | The system must check permissions at request creation, worker execution, and each file download. Permissions must bind to requester, tenant, object set, and approved fields; client-supplied claims cannot serve as sole basis. |
| SEC-REV-01 | Valid revocation decisions must remove corresponding rights within at most 5 minutes of the permission system receiving notice, including queued jobs, existing sessions, and tokens. |
| SEC-TIME-01 | Active export-store files may only be downloaded via authorized paths and must be deleted within at most 2 hours of completion, barring valid legal holds. Temp files and related copies must have registered scope and cleanup schedules. |
| SEC-LOG-01 | Request, approval (if any), creation, denial, and download events must record correlation ID, identity, tenant, timestamp, and outcome. Logs exclude tokens, full reports, or full contact values; log edit/delete rights are separated per assignment. |
| SEC-REC-01 | Before reopening the flow post-recovery, enforce current permission policies, revocations, and expirations; do not reactivate unauthorized jobs or files from older backup state. |

Files already downloaded cannot be recalled merely by deleting server files. Claim scope must note this limit; downstream sharing also needs decisions on recipients, purpose, and usage accountability.

### 7.3. Assurance Requirements

Security requirements describe needed behavior. Assurance requirements describe evidence needed to accept conclusions about that behavior.

| ID | Assurance Requirement | Acceptance Criteria |
|---|---|---|
| AS-SCOPE-01 | Prior to assessment, inventory creation, processing, storage, download, admin, and recovery paths under EXPORT-007, with dependencies and policy versions. | Confirmed by owner; all paths uncovered during review are brought into scope or have approved exclusion rationale. |
| AS-TRACE-01 | Each in-scope SEC requirement must link to threats, enforcement points, methods, and corresponding evidence. | No requirement lacks conclusion basis; evidence states release, config, environment, and limits. |
| AS-TEST-01 | Plan must test relevant roles, tenants, permission states, and error branches; mandatory cases include tenant swap, revocation while queued, download by others, direct download paths, and restoring old state. | Observed results meet requirements; discrepancies recorded and resolved before confirming related claim passes. |
| AS-IND-01 | A competent person independent of creating the evaluated design, code, or config must review arguments, scope, results, and key bypass vectors. | Includes identity, responsibility scope, critique comments, resolution, and conclusion; implementers do not self-approve independent conclusions for their own work. |
| AS-ENV-01 | Security-relevant characteristics of test environments must be reconciled against production: identity, permission policies, queues, storage permissions, TTLs, and network paths. | All differences evaluated; differences affecting conclusions have supplementary evidence before release decision. |
| AS-CHANGE-01 | Changes to authorization enforcement points, output schemas, worker permissions, storage configs, or recovery mechanisms must trigger evidence impact analysis. | Re-verification plan confirmed; stale evidence is not reused where relevance was lost. |

Independence does not necessarily require an external firm. Define competence, challenge authority, and real conflicts of interest. Another person's signature without substantive review does not meet the goal.

### 7.4. Planned Evidence Matrix

This table is an illustrative plan, not a report that tests have been run.

| Requirement | Verification Scenario | Expected Evidence |
|---|---|---|
| SEC-ID-01 | Session missing auth conditions; over-privileged service identity | Denial results, identity configs, and scrubbed logs |
| SEC-TEN-01 | Tenant A requests B's object; swaps filters or fields; uses another's file ID | Behavioral results at API, worker, store, and download API |
| SEC-REV-01 | Revoke while queued, running, and after file creation | Timestamps, job statuses, download attempts via old session |
| SEC-TIME-01 | Past expiration, old download links, direct store access | File status, store policies, and denial results |
| SEC-LOG-01 | Errors, denials, and successes with synthetic marker data | Event schemas, forbidden-value inspection results, log store permissions |
| SEC-REC-01 | Restore backup predating revocation or expiration | Recovery report, active policies, and permission test results |

Evidence must suffice for reviewers to understand how results were produced. Do not place live customer data or active secrets into reports just to prove the system protects them.

## 8. Executing Assessment and Making Decisions

### 8.1. Planning Before Implementation

The assurance plan should be created alongside requirements and design so the team knows what verifiability to build in. For instance, measuring 5-minute revocation requires timestamps, events, and observability across related paths.

Minimum plan contents:

- Claim and in-scope requirements.
- Target assurance level with selection rationale.
- Key threats and assumptions.
- Inventory of components, interfaces, and dependencies.
- Methods, environments, and test data.
- Performers, reviewers, and decision-makers.
- Pass criteria, discrepancy handling, and re-verification conditions.

An illustrative specification template:

```text
Claim:
    EXPORT-007 flow returns no data outside approved tenant and export rights.

Target level:
    High assurance per selected internal profile for this scope.

Requirements:
    SEC-ID-01, SEC-TEN-01, SEC-REV-01,
    SEC-TIME-01, SEC-LOG-01, SEC-REC-01.

Evidence:
    Threat model, flow design,
    configs and policies by version,
    test results, independent review,
    recovery verification results.

Limitations:
    Excludes recipients self-forwarding already downloaded copies
    outside organization-managed destinations.

Conclusion conditions:
    In-scope requirements have appropriate evidence;
    no unresolved discrepancies invalidate the claim;
    assumptions and limits approved by proper authority.
```

### 8.2. Collecting and Evaluating Evidence

The process should retain inputs, configs, expected outcomes, and actual outcomes. When discrepancies appear, distinguish:

- Unclear requirements or unaddressed threats.
- Design not meeting requirements.
- Code or config deviating from design.
- Insufficient verification method or mismatched environment.
- Dependencies failing assumptions.

Fixing one bug and rerunning one case may not suffice. Analyze impacted areas, including cases or arguments relying on the same mechanism. Reruns must be justified by the change and impact scope.

For high assurance, dedicate time to challenge: were any access paths missed, which states went unexamined, could results stem from overly simple test data, and does evidence genuinely reflect the accepted environment?

### 8.3. Handling Testing Limits

Standard testing observes only a finite set of inputs and states. To increase persuasiveness, select cases by threat model and state equivalence classes rather than merely adding similar tests.

For instance, for export permissions:

- Unprivileged, privileged, and freshly revoked roles.
- Same tenant, different tenant, and unverified tenant.
- Queued, running, file-created, and expired jobs.
- Valid policy, expired policy, and unavailable dependency.
- Single, repeated, and concurrent requests.

These classes support coverage arguments. They do not prove all combinations were tested; untested parts must be identified and evaluated.

### 8.4. Assessment Conclusions Must State Scope Explicitly

Distinguish outcomes:

| Outcome | Meaning |
|---|---|
| Substantiated within scope | Evidence meets target profile and related requirements, with stated assumptions and limits |
| Insufficient evidence | Cannot yet conclude, even if no violations were observed |
| Non-compliant | Evidence shows requirement or claim is violated |
| Needs reassessment | Previously valid evidence impacted by subsequent changes |

Do not turn "insufficient evidence" into "pass" just because time ran out. If narrowing conclusion scope, record and evaluate impact rather than silently dropping hard-to-verify parts.

### 8.5. Release Decisions and Risk Acceptance

Assurance conclusions and release decisions are related yet distinct. An authority may consider an exception under policy, yet that decision does not convert an unmet requirement into met.

For example, if a direct download path still permits cross-tenant downloads, the tenant isolation claim is unmet. Writing "risk accepted" is not enough to call that claim high assurance.

Decision records must retain:

- Substantiated met requirements.
- Failed or evidence-lacking requirements.
- Remaining risks and limits.
- Decision authority, conditions, and expiration.
- Work required before or after the decision per applicable rules.

Internal exceptions do not eliminate mandatory organizational obligations. Do not use assurance labels to mask a known gap.

## 9. Maintaining Assurance Across the Development Lifecycle

### 9.1. Evidence Ties to Version and Conditions

An evidence record should capture identifiers for:

| Component | Information to Store |
|---|---|
| Requirements | ID, text, and acceptance criteria version |
| Design | Evaluated data flows, boundaries, and assumptions |
| Implementation | Release version, components, and relevant configs |
| Policy | Roles, permissions, tenants, TTLs, and version |
| Environment | Dependencies, infra permissions, and approved differences |
| Verification | Performer, method, test data, timestamp, and results |
| Decision | Reviewer, approver, limits, and validity expiration |

Recency alone does not prove evidence remains valid. Yesterday's results can lose value if authorization code changed today. Conversely, an older design analysis may stay useful if assumptions, scope, and mechanisms stayed unchanged.

### 9.2. Events Triggering Re-Verification

For EXPORT-007, re-analyze when:

- Adding report creation, download, search, or sharing paths.
- Changing tenant model, roles, or revocation policies.
- Changing worker identity or permissions.
- Changing queuing, job retries, or concurrency handling.
- Changing file store, access rights, or download paths.
- Adding sensitive fields to outputs.
- Changing logs, monitoring tools, or recovery mechanisms.
- Discovering discrepancies, incidents, or false assumptions.

Impact analysis determines which evidence stays reusable and which must be redone. Do not repeat everything needlessly without basis, nor keep old conclusions for altered areas.

### 9.3. Operational Evidence

Pre-release verification must be supplemented by operational observation, such as:

- Config and permission drift from approved design.
- Actual revocation latency versus requirements.
- Jobs or files persisting past expiration.
- Unacknowledged alerts or missing events.
- Recovery outcomes and enforcement of current permissions.
- Expiring or overdue exceptions.

These metrics can alter conclusions. However, "no alerts" does not prove zero incidents if detection mechanisms remain unverified.

### 9.4. Dependencies and Vendors

When a vendor handles part of controls, determine:

1. Which properties the vendor is responsible for.
2. Which parts the organization must configure and verify itself.
3. Which services, versions, periods, and scopes vendor evidence covers.
4. Any assumptions or exceptions affecting the claim under review.
5. How interfaces between parties are verified.

A general vendor audit report does not prove the organization's file store has proper permissions. Inherited evidence must tie to actual configuration and usage.

## 10. Balancing Assurance Level with Resources

Assurance should be commensurate with the decision. Focus resources by:

- Setting requirements and criteria early to avoid aimless evidence gathering.
- Prioritizing high-consequence boundaries and unverified assumptions.
- Automating repeatable checks with clear inputs and outputs.
- Using independent review where design challenges and bypass paths matter.
- Reusing evidence once scope, version, and assumptions are confirmed unchanged.
- Explicitly stating unproven parts so decision-makers grasp limits.

Do not equate high assurance with manual testing hours or tool counts. Automation can yield strong evidence when checking the right properties; manual review may be needed for business logic flaws and hard-to-model assumptions.

Trackable metrics:

| Metric | Details to Record Alongside |
|---|---|
| % of requirements with suitable evidence | List of requirements in denominator and "suitable" criteria |
| Critical paths verified | Source of path inventory and unassessed areas |
| Unresolved discrepancies | Impact level on claim, owner, and deadline |
| Evidence impacted by changes | Version, change, and rework plan |
| Open independent review comments | Content, conclusion, and decision-maker |

Metrics aid work management. Do not convert a percentage into a high-assurance label if critical parts lack substantiation.

## 11. Common Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Low assurance means no testing needed | No basis for minimum requirements | Keep mandatory criteria and bound conclusion scope |
| High assurance means zero bugs remain | Sets expectations beyond evidence | State scope, assumptions, and residual risk |
| Adding controls auto-increases assurance | Unclear if mechanism works properly | Add suitable argument and evidence |
| Strong auth means whole system is secure | Misses authz, data, logs, and recovery | Assess per security claim |
| Many test cases mean high level | May repeat one path and miss key boundaries | Choose by threat, state, and scope |
| Clean scan equals pass | Tools may miss business logic flaws | Combine methods and record limits |
| Someone else signing equals independence | Lacks substantive challenge | Define competence, role, and comment resolution |
| Vendor report covers every config | Inherits assurance out of scope | Reconcile duties and verify actual usage |
| Recent evidence is always valid | Config changes can invalidate conclusions | Tie to version and run impact analysis |
| Accepting risk means requirement passed | Mixes governance decision with technical result | Record discrepancies, exceptions, and conclusions separately |
| Averaging component levels into system level | Misses weak interfaces and dependencies | Argue for end-to-end flow and boundaries |
| Testing only before release | Misses runtime drift or stale post-restore rights | Add operational monitoring and event-driven re-verification |

## 12. Practice Exercise

A product has three scopes:

1. Public user guide page.
2. Internal function adjusting inventory status.
3. Multi-tenant customer data export flow.

Tasks:

1. Write a security claim for each scope, stating data, actions, and limits.
2. Choose low, medium, or high assurance as target and explain via consequences, complexity, and uncertainty.
3. Record mandatory requirements and shared dependencies of each claim.
4. Plan evidence: design, config, testing, review, and operations.
5. For the export flow, provide at least one valid case, one cross-tenant case, one post-revocation case, and one dependency-failure case.
6. Assign performers, reviewers, and decision-makers.
7. Describe a change that invalidates evidence and how to re-verify.
8. Write hypothetical conclusions under two scenarios: sufficient evidence vs. one untested download path.

Self-check:

- Is any claim broader than its evidence scope?
- Is one tool or score substituting for an argument?
- Has someone competent challenged the most critical parts?
- Are target levels separated from proven levels?
- Are risk decisions and requirement compliance results recorded separately?

A useful assurance level helps decision-makers understand why requirements can be trusted, what has been proven, and what conditions could change the conclusion. Low, medium, and high only hold value when tied to specific scope, evidence, and accountability.
