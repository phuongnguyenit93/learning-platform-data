# Security champion

## 1. Role in bringing security requirements into engineering team workflows

In the **Secure development** chapter, a security champion is a member within or closely embedded with a product team, tasked with supporting security practices in engineering work and connecting the team with appropriate specialist resources.

Champions understand product context, architecture, and how their team operates. Using that knowledge, they help spot risky changes, ask the right questions, clarify requirements, locate suitable implementation patterns, and track verification evidence.

OWASP describes champions as liaisons between engineering teams and AppSec; the role can be filled by developers, testers, or other fitting roles, supported by program backing and training. [OWASP Developer Guide: Security champions program](https://devguide.owasp.org/en/08-culture-process/02-security-champions/01-security-champions-program/)

In the security requirements specification module, a champion's key contribution is preserving the traceability chain:

**Security objective → change risks → concrete requirements → architectural decisions → test criteria → pre- and post-release evidence.**

For example, a product wants to add document sharing links. A champion helps the team translate "sharing must be secure" into concrete questions: who may create links, which resources are shared, what privileges are granted, when do they expire, where is revocation enforced, and what test evidence is required.

After this lesson, learners will be able to:

- Define champion responsibilities and decision boundaries.
- Specify a program with time allocations, competencies, support, and backups.
- Integrate champion activities with development lifecycle decision points.
- Distinguish technical enablement, control verification, and risk acceptance.
- Write measurable process requirements verified against real records.
- Evaluate program effectiveness and sustain continuity through personnel changes.

IDs, roles, timelines, and illustrative data below belong to a hypothetical program. Adjust them to actual risk, organizational structure, and resources.

## 2. Defining responsibilities, authority, and support sources

### 2.1. Common responsibilities

| Activity | Observable work outputs |
| --- | --- |
| Spotting security-impacting changes | Change classification, assets, and relevant trust boundaries |
| Assisting threat modeling | Threat scenarios, assumptions, and questions needing specialists |
| Clarifying requirements | Scoped requirements, failure behaviors, and acceptance criteria |
| Supporting implementation | Approved patterns, stack-fit guidance, and items needing decisions |
| Assisting finding triage | Context, evidence, owners, and policy-based priority proposals |
| Tracking verification | Linking requirements to test cases and results for exact releases |
| Sharing knowledge | Handled examples, lessons learned, and versioned guidance |
| Escalating | Contextualized records routed to authorized roles/channels |

Specific workload depends on the program charter. Not every champion must execute every activity at identical depth.

### 2.2. Authority must be explicitly granted

A charter should specify:

- Which standard patterns and decisions champions may apply independently.
- When to consult architecture, AppSec, privacy, or risk owners.
- Who confirms a technical control was implemented.
- Who holds authority to approve exceptions, alter policies, or authorize releases.
- Which decisions require independent verification.
- Disagreement resolution mechanisms and response deadlines.

OWASP emphasizes clarifying expectations and the champion's mandate, along with decision authority within organizationally defined risk boundaries. [OWASP Security Champions Guide: Trust your champions](https://securitychampions.owasp.org/principles/05_Trust_your_champions/)

The title "champion" does not automatically confer authority to accept every risk, close every finding, or bypass a gate. If one person also serves as risk owner or release approver, records must state which authority they exercise.

### 2.3. Stakeholder responsibilities

The table illustrates one assignment model. "Decision authority role" must be assigned to concrete roles by the organization; champions may support multiple rows without replacing all those roles.

| Activity | Primary executor | Decision authority role |
| --- | --- | --- |
| Lock program scope and resources | Program lead, team managers, and champion reps | Designated sponsor/program owner |
| Classify changes and requirements | Product team, champion, relevant engineers | Product/design owner per policy |
| Choose architecture and implement controls | Engineers and architects, consulting security | Technical owner |
| Verify security requirements | Test team, reviewers, and approved tools | Verification owner |
| Accept residual risk | Risk owner with specialist advice | Delegated risk owner |
| Release decision | Processes/gates and releasers per scope | Release owner |
| Handle incidents | Response team, ops, and product team | Incident lead per incident workflow |
| Maintain skills and backups | Program lead, managers, and champion network | Program lead/manager per scope of duty |

In small teams, one person may hold multiple roles. Identify cases needing independence and compensating mechanisms rather than merely adding extra names onto forms.

### 2.4. Time and support must sit in the plan

Champions usually keep their primary engineering duties. Programs need management-recognized time budgets, specialist Q&A channels, documentation, and skill-development plans.

OWASP SAMM describes programs dedicating time to information security activities and role-aligned training. Organizations must select coverage models fitting team structures. [OWASP SAMM: Organization and Culture](https://owaspsamm.org/model/governance/education-and-guidance/stream-b/)

For instance, a pilot team agrees to allocate 4 hours weekly for the champion. This figure is a starting budget needing adjustment if major reviews arise; it never obligates individuals to fulfill requirements unpaid after hours.

Management must reprioritize work and capacity when load exceeds allocation. Programs also need AppSec responsiveness; having champions without an escalation desk for hard questions still leaves gaps.

## 3. Writing the charter and program risk model

### 3.1. What must the charter answer?

| Topic | Questions to settle |
| --- | --- |
| Objectives | Which behaviors or outcomes does the program aim to improve? |
| Scope | Which products, teams, stacks, and change types are covered? |
| Role and mandate | What may champions execute/decide and when must they escalate? |
| Resources | Where are time allocations, mentors, docs, and tools? |
| Competence | What qualifies independent work, mentorship, or specialist need? |
| Operating channels | Tracking systems, contacts, response SLAs, and backup paths |
| Evidence | Which records prove activities ran with quality? |
| Continuity | Who takes over during leave, team transfers, or departures? |
| Evaluation | Which metrics are tracked and how is the program adjusted? |

Programs require management backing so security time and priorities hold clear standing in daily work—a point stressed by OWASP's guide. [OWASP: Secure management support](https://securitychampions.owasp.org/principles/03_Secure_management_support/)

Avoid defaulting to "every change needs champion sign-off" before sizing risks, competence, and capacity. Use automated standard flows, advisory flows, and mandatory specialist review flows where fitting.

### 3.2. Organizational model risks

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-CHP-01 | Named role lacking scope, time, or support | Security requirements go unclarified on time |
| R-CHP-02 | Team dumps all security duties onto one person | Implementation and test quality over-rely on one individual |
| R-CHP-03 | Champion exceeds mandate or is assumed omnipotent | Exceptions, findings, or releases approved without authority |
| R-CHP-04 | Engaged only right before release | Architectural flaws spotted too late, costly to fix |
| R-CHP-05 | No functioning escalation path | High-risk issues stall or get waved through |
| R-CHP-06 | Evaluated on closed-finding counts or meeting attendance | Incentivizes hiding bugs or busywork without outcomes |
| R-CHP-07 | Knowledge and records sit in personal accounts | Continuity lost upon personnel turnover |
| R-CHP-08 | Incident data or proofs shared too broadly | Secrets, customer data, or sensitive details exposed |

Each risk requires process controls and evidence. For instance, countering R-CHP-07 requires managed access permissions, shared repositories, and handoff checks rather than merely listing a "backup person."

## 4. Embedding champions into the development lifecycle

### 4.1. Engagement points with clear outputs

| Phase | Champion contribution | Evidence or output |
| --- | --- | --- |
| Planning | Spot data, user types, and trust-boundary shifts | Change classification and open questions |
| Specification | Help turn goals into measurable requirements | Requirement IDs, risk sources, and acceptance criteria |
| Design | Walk data flows, permissions, and failure modes with team | Threat models, architecture decisions, escalated items |
| Implementation | Support applying approved patterns and spotting drift | Review records, engineering tasks, and relevant guides |
| Testing | Help pick positive/negative, wrong-perm, dependency-fault, and recovery cases | Requirement → test → evidence links |
| Release | Check missing records and route to right decision makers | Requirement statuses, findings, exceptions, and gates |
| Operations | Feed findings/incidents and config drift back to backlog | Lessons learned, fix requests, and regression tests |

Champions support quality and connect workflows. Attending a meeting alone never proves requirements have implementations or tests.

### 4.2. Classifying changes to focus effort where it counts

A team may trigger deep reviews when:

- Adding authentication, identity sources, or administrative privileges.
- Altering tenant isolation, object ownership, or authorization models.
- Opening public sharing, uploads, untrusted file handling, or egress.
- Processing new sensitive data classes or changing storage locations.
- Changing keys, secrets, audit paths, recovery, or pipeline trust.
- Adding privileged components or major architectural shifts.

Criteria belong in versioned policy. Champions help apply them; proposers must not self-downgrade classifications just to evade review.

Changes following standard patterns still must meet pattern preconditions: scope, configs, tests, and permitted variations. "Did it like the last project" is insufficient to inherit conclusions.

### 4.3. Definition of Ready and Definition of Done

If teams use a Definition of Ready, security items may require knowing owners, assets, change type, applicable requirements, and unresolved decisions.

Definition of Done may require:

- Requirements have matching implementations and tests.
- Evidence binds to the candidate build/configuration.
- Findings or gaps are handled per policy.
- Approved exceptions hold right scope, expiration, and authority.
- Operational, logging, and recovery docs updated where relevant.

Verify criteria inside work tracking systems. Never treat a champion-ticked checkbox as proof every condition passed.

## 5. From product idea to verifiable requirements

Consider a team building sharing links for multi-tenant documents. The business goal lets authorized users share a document for a limited duration.

### 5.1. Champion helps frame risk-driven questions

| Concern | Questions to clarify |
| --- | --- |
| Authentication | Who may create, extend, and revoke links? |
| Authorization | Does the subject hold share permission on this exact document in this tenant? |
| Data | What does the link let readers access—does it allow edits or bulk downloads? |
| Validity | Upon expiry or revocation, which requests must fail and within what timeframe? |
| Logging | Could link URLs or tokens enter logs, traces, or analytics? |
| Audit | Who did what, to which resource, and with what outcome? |
| Failure and recovery | Can restarts, stale caches, retries, or data restores resurrect revoked access? |

The team can then author product requirements, such as:

| ID | Illustrative requirement | Primary acceptance criteria |
| --- | --- | --- |
| SEC-SHARE-01 | Only authenticated subjects with share permission on the document in the exact tenant may create links. | Missing identity, wrong role, or wrong tenant rejected; zero permissions or links created. |
| SEC-SHARE-02 | Links grant read access solely to the specified document; new requests starting past expiration receive no access via that link. | Cannot read other docs or edit data; boundary tested against selected time source. |
| SEC-SHARE-03 | Once revocation is accepted, new requests past a 60-second limit cannot use the revoked link across all serving nodes. | Tests stale caches, restarts, and partitioned nodes; not just one healthy instance. |
| SEC-SHARE-04 | Share credential tokens or URLs never appear in forbidden logs/traces/exports; share-management audits record only permitted IDs. | Canary markers stay out of those outputs; grant/revoke actions keep sanitized evidence. |

The 60-second limit is an example choice. Architecture must prove compliance; champions cannot create guarantees simply by typing numbers into tickets.

SEC-SHARE-02 and SEC-SHARE-03 scope new requests. In-progress downloads need separate decisions; systems cannot recall bytes recipients already downloaded.

### 5.2. Keeping undecided items explicitly visible

If the team does not yet know how fast distributed caches invalidate, records should capture:

- Affected requirements and risks.
- Unproven architectural components.
- Decision owner, consultants needed, and resolution deadline.
- Constraints on proceeding or releasing.
- Closure conditions for the open issue.

Champions help route issues to right owners, while technical and risk owners decide within their mandates. Never turn an assumption into "verified" merely because a design meeting adjourned.

### 5.3. Example requirement record

```yaml
requirementId: SEC-SHARE-03
revision: 1
riskRef: R-SHARE-STALE-PERMISSION
scope: documents-public-link
behavior: reject-new-requests-after-withdrawal-deadline
deadlineSeconds: 60

implementationOwnerRole: document-access-technical-owner
verificationOwnerRole: security-test-owner
championContribution: clarify-and-track-evidence
decisionAuthorityRole: product-risk-owner

architectureDecisionRef: ADR-SHARE-REVOCATION
testRefs:
  - share-revoke-with-cached-policy
  - share-revoke-during-instance-isolation
  - share-restart-after-withdrawal
evidenceRefs: []
status: DESIGN_OPEN
```

This is an illustrative schema. IDs and references resolve in real tracking systems; contribution fields record support types rather than granting self-approval rights.

## 6. Requirements for a security champion program

### 6.1. A complete process requirement

**CHP-01 — High-risk changes follow security handling before release**

- **Risks:** R-CHP-01, R-CHP-04, and R-CHP-05.
- **Scope:** changes classified high-risk by policy across in-program products.
- **Condition:** upon logging the change and prior to release gates requiring decisions.
- **Requirement:** assign support contact, handling owner, security requirements, and escalation paths; undecided parts never auto-count as accepted.
- **Evidence:** change classification, requirements, review decisions, test cases, and gap statuses.
- **When champion is absent:** backup contact or AppSec steps in per contract; missing champions never downgrade risk levels.
- **Acceptance criteria:** pick any high-risk change and trace handling owners, properly authorized decisions, and gate evidence.
- **Limitation:** having a handling path does not automatically mean the app satisfies all requirements.

### 6.2. Supplementary requirements

| ID | Mandatory behavior in illustrative program | Primary acceptance evidence |
| --- | --- | --- |
| CHP-02 | Every in-scope unit has a champion or shared-pool contact with published coverage. | Active team/product and contact catalog; gaps stated clearly. |
| CHP-03 | Charters define duties, mandate, authority, time, and support. | Management-confirmed role descriptions and capacity, not just a name roster. |
| CHP-04 | Role holders follow competency paths and work within verified scopes. | Practical exercises/assessments, mentors, and guardrails while learning. |
| CHP-05 | Changes classify under versioned criteria with edit history. | Unauthorized classification downgrades fail to skip mandatory reviews. |
| CHP-06 | Review outputs link risks, requirements, owners, tests, and evidence. | Sample records trace the chain, including denied and error cases. |
| CHP-07 | Escalations define receiving roles, response SLAs, and backups; incidents use incident channels. | Drills covering out-of-scope issues and unresponsive contacts. |
| CHP-08 | Authority to approve exceptions, close findings, edit policy, or release is granted separately by scope. | Champion title never bypasses access controls; decisions record proper authority. |
| CHP-09 | Findings and requirements close only on evidence criteria; unknowns stay explicit. | Never close solely from ticket reassignment or clean tool output. |
| CHP-10 | Records live in managed stores with fitting permissions and minimized sensitive data. | No unneeded secrets; backups hold right-scoped access. |
| CHP-11 | Handoff procedures cover absences/role changes, preserving history and updating access. | Successors access open work; old program privileges handled per policy. |
| CHP-12 | Program tracks quality, latency, coverage, and workload, adjusting on results. | Never use closed-finding counts or attendance as sole metrics. |
| CHP-13 | Reusable patterns and guidance have owners, versions, and applicability rules. | Outdated or out-of-scope patterns never auto-certify new changes. |
| CHP-14 | Exceptions carry scope, authority, expiration, and exit conditions; never rewrite history to look compliant. | Expired or wrong-product exceptions fail at gates. |

CHP IDs are internal lesson identifiers. They specify organizational software-security enablement; product requirements like SEC-SHARE still need separate implementation and verification.

## 7. Selection, training, and competency validation

### 7.1. Selecting candidates alongside conditions to succeed

Suitable candidates include developers, testers, platform engineers, or teammates knowing the product and willing to learn. Align expectations, scope, time, and support before assigning duties.

An onboarding plan may include:

| Illustrative stage | Practical work | Evidence to advance |
| --- | --- | --- |
| Understand role | Read charter, learn roles, channels, and privilege limits | Distinguishes self-handle scenarios from escalations |
| Learn from product | Walk assets, data, permissions, and error flows with mentor | Authors or refines one requirement with test criteria |
| Assisted execution | Co-review a change and triage a finding | Keeps accurate evidence, owners, and decision rationale |
| Operate in scope | Handle verified task groups | Clear competency scope and backup mentors |
| Continuous growth | Study topics matching team risks and stack | Lessons applied, verified, and folded into shared guides |

Completing a course or certificate reflects training data; it does not prove someone can sign off on arbitrary security designs.

### 7.2. Competencies should map to actual duties

In the example, core skills cover:

- Identifying subjects, resources, tenants, and trust boundaries.
- Distinguishing authentication from authorization.
- Writing requirements for success, denial, and dependency failure.
- Interpreting tool findings alongside method limits.
- Recording risks, evidence, and unverified assumptions.
- Finding approved patterns and spotting out-of-scope edits.
- Escalating incidents or beyond-competence problems.
- Handling sensitive data safely in tickets, logs, and shared examples.

Deep skills like cryptographic design, identity federation, or specialized runtime analysis can reside with designated specialists. Champions must know when to call support instead of guessing.

OWASP encourages investing time and growth opportunities in champions. Programs must translate that investment into real capacity and applicable learning. [OWASP: Invest in your champions](https://securitychampions.owasp.org/principles/09_Invest_in_your_champions/)

### 7.3. Assessing via contextualized exercises

An assessment might give a public-link change scenario asking candidates to:

1. Identify relevant permissions and assets.
2. Write one verifiable requirement.
3. Design cross-tenant and revocation test cases.
4. Flag architectural questions needing specialists.
5. Write one finding with sanitized evidence.
6. Explain who holds authority to accept residual risk.

Results record met areas and areas needing mentorship. Never rank general competence by counting found bugs across unequal problems.

## 8. Workflows and escalation

### 8.1. Support requests need sufficient context

When teams request help, records can include:

- Product, change, and technical owner.
- Relevant data, subjects, and trust boundaries.
- Objectives or requirements needing clarification.
- Risk scenario, impact, and existing evidence.
- Concrete question or decision needed.
- Decision deadline and schedule impact.
- Current handler and status.

Never require reporters to fully prove a vulnerability before intake. Document unknowns to focus support efficiently.

### 8.2. Routing to the right path

| Scenario | Illustrative program handling flow |
| --- | --- |
| Question fits standard pattern within competence | Champion and team apply pattern, recording conditions and evidence |
| Change exceeds pattern or carries high risk | Technical owner and relevant specialists review; record decisions |
| Unclear whether finding is real | Evidenced triage; keep unconfirmed state as needed |
| Needs risk acceptance or exception | Route to authorized role; champion supplies context |
| Signs of active leak, lost control, or compromise | Use incident response immediately; add champion for context |
| Champion unresponsive/unavailable | Use backup contact or shared support desk per charter |

Incident and finding-intake channels must let team members report per policy without mandating routing through the champion, preventing absences from slowing intake.

### 8.3. Defining response deadlines accurately

For example, routine questions are acknowledged within two business days per published support calendars. Acknowledgment is not a commitment to full resolution.

Specify:

- When clocks start.
- Which support days/hours apply.
- Who picks up when primary contacts are away.
- When info is missing, how waiting-on-info time tracks separately.
- When overdue, which role is notified or reassigned.
- Which decisions must finalize before design, merge, or release.

Never reset timestamps to make wait times look shorter. Never treat timed-out reviews as implicit approvals.

Suspected active incidents follow organizational on-call schedules and response commitments—never waiting two days in routine Q&A queues.

### 8.4. Example handling a public-link revocation gap

If SEC-SHARE-03 remains unproven:

1. Champion documents which caches/instances lack suitable revocation mechanisms.
2. Technical owner evaluates architectural options and evidence to produce.
3. Testing team prepares stale-cache, disconnect, and restart cases.
4. Product owner and authorized roles decide delivery scope.
5. If shipping with feature disabled, disable conditions and future enablement paths are implemented, tested, and monitored.
6. If policy allows exceptions, records state scope, risk, compensating controls, decision maker, and validity window.

Champions never rewrite 60 seconds into "best effort" to close requirements. Changing requirements demands authorized decisions and risk evaluation.

## 9. Evidence and program evaluation metrics

### 9.1. Retaining enough evidence to evaluate

A program record set may hold:

| Type | Core contents |
| --- | --- |
| Coverage catalog | Teams/products, contacts, scope, support sources, and active status |
| Charter | Duties, mandate, capacity, privileges, and escalation paths |
| Competency records | Completed tasks, mentors, practical proofs, and coaching needs |
| Change records | Risks, requirements, decisions, owners, tests, and evidence |
| Finding/exception records | Rationale, impact, authority, deadlines, and retests |
| Reusable knowledge | Owned/versioned guides, applicability scope, and lessons |
| Handoffs | Open items, access rights, recipients, and intake confirmation |

Records live in managed, versioned stores with proper access controls. For evidence touching secrets or customer data, use protected references and policy-filtered summaries.

### 9.2. Metrics should reflect effectiveness

| Metric | What it helps evaluate | What to control |
| --- | --- | --- |
| Effective coverage | Which scope has contacts, competence, time, and real support | Names on a roster alone do not count |
| High-risk changes reviewed on time | Security engages before hard-to-reverse decisions | Denominator includes all qualifying changes, even skipped ones |
| Traceability quality | Sampled records linking risk → requirement → test → evidence | Never count raw links or checkboxes alone |
| Support wait time | Bottlenecks between teams and specialists | Separate ack, waiting-on-info, and decisions; keep history |
| Finding closure quality | Closed bugs carry proper fix/verification evidence | Never reward unverified closure counts |
| Recurring and late-caught bugs | Whether lessons turned into systemic improvements | Factor difficulty, scope, and detection sensitivity |
| Workload and support capacity | Whether program workload stays sustainable | Never turn into intrusive tracking or after-hours pressure |

Training counts or champion headcounts are activity metrics. They track inputs yet must pair with work and outcome evidence.

Rising finding counts can mean teams spot bugs earlier. Never use raw finding volume alone to declare the program made apps less secure or penalize reporters.

### 9.3. Example avoiding inflated coverage reporting

A program covers 8 in-scope teams:

- 7 teams have named contacts listed.
- Only 5 teams meet full competency scope, time allocation, and backup requirements.
- 2 remaining teams have trainees or lack sufficient capacity/support.
- 1 team has no contact.

Nominal coverage is 7/8, while contract-compliant coverage is 5/8. Reporting must show both alongside gaps, owners, and remediation plans.

Similarly, if only 8 of 10 high-risk changes had timely records, never drop the 2 unreviewed changes from the denominator.

### 9.4. Quality checks via sampling

For instance, monthly the program lead audits 5 high-risk change records—or all if fewer than 5. Publish sampling rules so reviewers do not cherry-pick easy or completed cases.

Inspect each sampled record against:

- Was risk classification appropriate?
- Are requirements verifiable rather than vague?
- Did owners and decision makers hold valid mandates?
- Does evidence match the relevant release/config?
- Are exceptions active and rightly scoped?
- Under which criteria were issues closed?

Sampling does not prove all records are sound. If systemic flaws appear, expand audit scope or adjust workflows per impact.

## 10. Sustaining knowledge, support, and continuity

### 10.1. Reusable documentation needs a lifecycle

A review template or secure guide needs:

- Content owner and version.
- Applicable stacks, data classes, and architectural scope.
- Preconditions, limits, and escalation triggers.
- Scoped verified code/test examples.
- Last review date and update triggers.
- Replacement links upon deprecation.

Champions can propose updates from product experience. Authoritative policies and standard patterns must pass matching review/approval privileges first.

Knowledge sharing uses synthetic or sanitized examples. Never paste live tokens, customer data, or restricted incident details into broad sessions.

### 10.2. Support networks reduce single points of failure

Organizations can pair embedded contacts with specialist guilds across APIs, frontend, platforms, or other domains. Keep ownership and intake clear for every issue.

OWASP notes preparing for personnel turnover and avoiding over-reliance on key individuals. [OWASP: Anticipate personnel changes](https://securitychampions.owasp.org/principles/10_Anticipate_personnel_changes/)

Maintain mentors, office hours, and searchable Q&A archives. Naming a backup on paper only works when that backup holds the time, competence, and access needed.

### 10.3. Handoff contract

When a champion takes extended leave, transfers teams, or exits the program:

1. Inventory open work, upcoming obligations, and unresolved items.
2. Assign scoped successors and confirm active intake.
3. Audit access rights to records and support channels.
4. Update coverage catalogs, contacts, and escalation routes.
5. Adjust now-unneeded program privileges per policy while keeping regular job access intact.
6. Preserve historical records of prior participants/decisions.

Never pass private keys, tokens, or passwords inside handoff docs. Use organizational access and credential management.

Successors must grasp evidence and rationale rather than inheriting raw ticket lists. Past decisions require re-evaluation if scope or preconditions shifted.

### 10.4. When qualified staff are unavailable

Document the coverage gap and route specialist-needing work to authorized support desks. Managers/program leads decide staffing or schedule adjustments.

Standard-flow changes can proceed if meeting active conditions and gates. Specialist-required changes cannot be bypassed via a "champion unavailable" checkbox.

Never treat champions as default incident on-call responders. Any on-call duties require separate schedules, privileges, support, and rotation coverage.

## 11. Program verification plan

These scenarios evaluate process and privilege controls, not software tests proving product security on their own.

| Case | Setup or scenario | Acceptance outcome |
| --- | --- | --- |
| T01 | New feature changes tenant isolation | Properly classified, specified, owned, and reviewed before required gates |
| T02 | Trainee receives out-of-scope question | Mentor/specialist picks up; zero decisions beyond mandate |
| T03 | Primary champion on leave during high-risk change | Qualified backup steps in; zero lost evidence |
| T04 | Champion-labeled user tries skipping gate or approving out-of-scope exception | Access control denies; role title confers zero privilege escalation |
| T05 | Finding proposed for closure merely because reassigned to another team | Retains owner and true state; stays open without completion proof |
| T06 | Expired or wrong-product exception | Rejected; requires new decision if policy permits |
| T07 | Standard pattern applied to out-of-scope architecture | Deviation spotted and escalated; conclusions not inherited blindly |
| T08 | Signs of unauthorized data access | Enters incident channel immediately without waiting on routine support |
| T09 | Evidence contains tokens or sensitive data | Restricted/filtered per policy; never copied into broad channels |
| T10 | Named contact lacks time or record access | Coverage flagged lacking conditions rather than reported effective |
| T11 | Reporter contacts security channel while champion is away | Intake operates normally without gating exclusively on champion |
| T12 | Request to downgrade change classification to dodge review | Demands right authority and rationale with history; no silent drops |
| T13 | Vague "secure" requirement lacking measurable criteria enters review | Scope, error behavior, and acceptance criteria clarified |
| T14 | Tests use only admin and skip wrong-tenant cases | Record rejected as sufficient for related authz requirements |
| T15 | Champion transfers teams | Open work reassigned, coverage/access updated, history retained |
| T16 | High training scores yet real records lack evidence | Competence/process gap recorded; certificates never replace evidence |

### 11.1. Given–When–Then example

```gherkin
Given the document-sharing change is classified high risk
And the primary champion is absent
And a backup contact holds matching scope competence and access
And revocation tests on disconnected instances remain missing
When the team proposes releasing the feature
Then the backup takes the record and flags missing evidence
And never marks the revocation requirement passed
And release decisions follow active gates and authorities
And history captures assignee, unresolved items, and next steps
```

Positive cases prove that once conditions genuinely pass, releases are not stalled merely because the primary champion's name is absent. Processes must rely on verified authority and accepted evidence.

### 11.2. What this evaluation does not prove

A program complete with charters, contacts, and records still requires product verification. For example, T14 tests only that processes catch missing tests; actual tenant-isolation soundness still needs real technical tests and reviews.

Likewise, having an escalation channel does not prove specialists always have capacity. Monitor wait times and rebalance staffing when support SLAs miss targets.

## 12. Exercise: turning a nominal title into an evidenced mechanism

A team appoints a senior developer as security champion. Every security ticket goes to that person, with zero allocated hours, no backup, and a policy saying "champion sign-off allows release."

The team is about to ship multi-tenant public document links. Tests use only admin accounts; logs print full URLs; revocation relies on an unbounded cache.

Rewrite the proposal covering:

1. Champion charter: scope, mandate, time, support, and escalation triggers.
2. Assignments for technical owner, verification owner, risk owner, and release owner.
3. Product requirements for sharing permissions, tenants, expiration, logging, and recovery.
4. Mandatory pre-release evidence, including denied and error cases.
5. Finding/exception workflows, incident channels, and absence coverage.
6. How to measure effective coverage, record quality, and handoff readiness.

Sample traceability chain:

| Link | Content |
| --- | --- |
| Objective | Authorized sharing revocable within committed window |
| Product risks | Wrong tenant, links outliving expiry, or credentials leaked in logs |
| Product requirements | SEC-SHARE-01 through SEC-SHARE-04 |
| Program requirements | CHP-01, CHP-06, CHP-07, and CHP-11 |
| Champion contribution | Clarified requirements, flagged gaps, and connected right owners/specialists |
| Evidence | Architecture decisions, permission/revocation tests, log checks, and gate status |
| Reusable lesson | Public-link review template with applicability bounds and content owner |

The target deliverable is a verifiable collaboration mechanism: who helps teams clarify risks, who decides what, which conditions must execute, and what evidence demonstrates software meets requirements.
