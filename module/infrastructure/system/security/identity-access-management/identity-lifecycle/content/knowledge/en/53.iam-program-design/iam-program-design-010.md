# Documenting Decisions in IAM Program Design

An **Identity and Access Management (IAM)** program must always make choices with long-term consequences: which system is the authoritative identity source; which accounts are governed; how roles and policies are defined; which rights are auto-granted; who approves; when reviews occur; and what evidence suffices to declare a Leaver's access revoked. If those decisions exist only in meetings, chat messages, or one engineer's memory, the organization will struggle to explain why systems behave as they do and even more to change them safely.

**Documenting decisions** means creating a structured record with sufficient context and accountability so others know: **what was decided, why, on what basis, who held authority, which alternatives were rejected, what the impacts and risks are, when it applies, what must be verified, and what conditions require revisiting it**.

For example, a company designates **HRIS as the authoritative source for employee status** and **VMS for contractor end dates**. A year later, a new HRIS feature starts tracking contractors. Without the historical decision record, the integration team might apply a "last write wins" rule, allowing an invalid HRIS event to automatically extend a contractor's access that had already expired in VMS.

This lesson belongs to the **IAM Program Design** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. Content applies across the **Joiner–Mover–Leaver (JML)** lifecycle from identity verification, account creation, and provisioning to reviews, revocation, and auditing; connecting IdP, SSO, SCIM, RBAC/ABAC, privileged access, and service accounts. The focus here is **decision records and decision governance**, not merely logging system operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **decision record**, **decision log/register**, **Architecture Decision Record (ADR)**, policy, approval, audit trail, and meeting minutes.
2. Identify IAM decisions that **must be documented** because they affect identity sources, scope, roles, policies, lifecycle events, approvals, reviews, auditing, metrics, and operations.
3. Write decision records containing **problem, context, assumptions, alternatives, criteria, chosen option, consequences, owners, evidence, and review triggers**.
4. Design **statuses, IDs, versions, effective windows, expirations, supersession, and decision edits** without losing history.
5. Connect design records to actual permissions: source events → policy/approval → IdP/SCIM/PAM provisioning → target readback → reconciliation.
6. Document exceptions, unresolved issues, and accepted risks **with accountable owners, compensating controls, and expirations**.
7. Verify decision-record quality and build a decision register for handoff, deployment, auditing, and continuous improvement.

## 2. Why Do IAM Decisions Need Durable Records?

Unlike a UI tweak, an IAM decision can grant or strip permissions across thousands of identities at once. A seemingly small change—such as editing the mapping `FINANCE_ANALYST → report:export`—can allow every holder of that role to export sensitive data.

Clearly documented decisions solve five problems:

| Problem | Without Documentation | With Decision Records |
|---|---|---|
| **Loss of context** | Nobody knows why HRIS took precedence over directory for an attribute. | Rationale, scope, authority source, and change conditions are recorded. |
| **Policy conflicts** | Teams interpret Leaver lock timing differently. | One approved decision, clear milestones, and verification duties exist. |
| **Hidden risks** | An option was chosen simply for easy connector setup without checking lingering local accounts. | Documents alternatives, unresolved risks, and compensating plans. |
| **Uncontrolled changes** | New staff edit configs unaware of downstream dependencies. | Provides impact map, owner, version, rollback, and review triggers. |
| **Insufficient audit basis** | Logs show only who edited a file, not why it was permitted. | Preserves rationale, authorized approval, and links to execution evidence. |

**The goal is not increasing paperwork.** The goal is eliminating invisible decisions—especially those affecting *least privilege*, *Separation of Duties (SoD)*, effective timing, availability, and residual access.

## 3. Distinguishing Decision Records from Similar Documents

| Artifact | Core Content | Example | Limitation |
|---|---|---|---|
| **Decision record / ADR** | Choice and rationale, alternatives, risks, consequences, owner, status | Selecting authoritative source for `employmentStatus` | Does not enforce policies by itself. |
| **Decision register** | Linked catalog of records, statuses, owners, and dependencies | List IAM-DEC-001...010 | A single summary row cannot replace detailed content. |
| **Policy catalog** | Active rules, Permit/Deny conditions, assignments, expirations | Leaver must revoke production roles | States *what to do*; does not necessarily capture *why chosen*. |
| **Approval record** | Who with authority approved a specific request | Data owner approves 7-day report export | Not every individual approval is an architectural ADR. |
| **Access review record** | Owner certifies or revokes existing access | Revoke old role post-Mover | Does not independently document overall governance rationale. |
| **Audit event** | An event/activity that occurred: actor, target, outcome, timestamp | `ACCOUNT_DISABLE_REQUESTED` | Technical logs alone cannot explain design choices. |
| **Runbook** | Step-by-step operating or incident recovery instructions | Handling SCIM connector errors | Must adhere to approved policies; never invents new access rules. |
| **Meeting minutes** | Attendees, opinions, and meeting conclusions | Discussion on choosing an IdP | May contain unfinalized opinions; effective decisions need formal records. |
| **Risk / exception register** | Conditionally accepted risks or drift | Temporarily retain legacy local account for 30 days | Must link to primary decisions while having its own lifecycle. |

**Note:** the term **ADR** typically refers to architecture decisions, yet the ADR format also works well for IAM governance design choices. You do not need an ADR every time an employee submits an access request; those belong in the **approval/audit system**. ADRs fit choices that are systemic or precedent-setting.

## 4. Which Decisions Must Be Documented?

A practical approach splits decisions into three tiers:

1. **Program / architecture decisions:** alter how the organization runs IAM. Require full decision records.
2. **Policy / control decisions:** define control conditions applying across many subjects. Require owner, version, rationale, and formal approval.
3. **Individual transaction decisions:** approving/revoking access for a specific person or service. Require audited transaction records linked to policies/ADRs, without needing separate ADRs.

### Decision Catalog Across Program Components

| Design Domain | Examples of Decisions to Record | What Happens if Omitted |
|---|---|---|
| **Identity sources** | Which attributes come from HRIS, VMS, service catalog, SOC; conflict rules | Secondary sources overwrite authoritative state. |
| **Account scope** | Which SaaS, cloud, local ERP, shared/service accounts fall in scope and rollout phases | Claiming Leaver complete while missing entire systems. |
| **Identity correlation** | Stable source keys, duplicate handling, rehires, and multiple relationships | Mis-linked accounts; granting/revoking access on wrong people. |
| **Role model** | Business/technical roles, birthright, role ownership, handling role explosion | Unexplainable or unreviewable permissions. |
| **Policy model** | RBAC/ABAC, default deny, SoD, missing attributes, rule precedence | One system permits while another denies the exact same scenario. |
| **Lifecycle events** | Joiner/Mover/Leaver semantics, `effectiveAt`, ordering, replay, retries | Early grants, late revocations, or out-of-order application. |
| **Approvals** | Which rights auto-grant, who holds authority, when independent approval applies | Self-approval or unauthorized sensitive grants. |
| **Reviews** | Risk-based cadences, reviewers, evidence, and remediation | Rubber-stamp reviews failing to clean up residual access. |
| **Auditing** | Mandatory events, correlation, retention, target evidence, log access control | Inability to reconstruct decisions or missing proof. |
| **Metrics** | Units, denominators, KPIs/SLOs, time milestones, account scope versions | Pretty dashboards failing to reflect actual permissions. |
| **Privileged access** | JIT/PAM, break-glass, MFA rules, session expiry | Standing privileges or uncontrolled emergency channels. |
| **Non-human identities** | Workload owners, credential rotation, service account lifecycles | Unowned service accounts. |
| **Resilience** | Fail-closed vs. degraded modes when HRIS/IdP/connectors fail | Unverified grants or unnecessary system outages. |

A decision large enough for its own record typically meets **one or more** criteria: multi-system impact, sensitive permissions, reliance on mutable assumptions, hard to reverse, creates long-term exceptions, or likely to be questioned in audits or incidents.

### Unsettled Decisions Must Also Be Managed

If you do not yet know whether a legacy ERP supports entitlement readback, never write "decided to verify via readback." Create a `PROPOSED` or `OPEN_ISSUE` record stating the **pending verification assumption**, accountable owner, decision deadline, and scope impact. Never turn assumptions into fake facts just to finish a template.

## 5. Structure of a Good Decision Record

A record should contain these sections:

| Section | Required Content | Verification Question |
|---|---|---|
| **Decision ID** | Stable code, never reused | Is it traceable across policies/configs/tickets? |
| **Title** | Short name stating the choice | Does it accurately capture what was finalized? |
| **Status** | Proposed, Accepted, Rejected, Superseded, etc. | Is this a proposal or an active rule? |
| **Context / problem** | Problem, environment, business requirements | Why must this decision be made now? |
| **Scope** | Identity types, systems, tenants, environments, actions | Where does the decision apply and where does it not? |
| **Constraints** | Security, availability, technical, obligations, budget | What must not be violated? |
| **Options** | Viable implementation alternatives | Were realistic alternatives evaluated? |
| **Decision criteria** | Priority criteria, risk tier, data | Why select this option? |
| **Chosen decision** | Specific, unambiguous principles/rules | Does engineering know what to build? |
| **Rationale** | Justification and trade-offs | If conditions change, can it be reconsidered? |
| **Consequences** | Positive/negative impacts, dependencies | Are difficulties and costs stated honestly? |
| **Risk / mitigations** | Residual risks, owners, compensating controls | Who owns unresolved exposure? |
| **Authority** | Author, accountable owner, approver(s), and SoD | Who holds authority to approve? |
| **Effective window** | `AcceptedAt`, `effectiveFrom`, `reviewAt`, expiry if needed | When does it take effect and when must it be reviewed? |
| **Implementation map** | Policies, connectors, IdP/SCIM, workflows, tickets | Where did the decision turn into actual changes? |
| **Validation / evidence** | Tests, target readback, metrics, audit references | How do we verify proper implementation? |
| **Supersedes / dependsOn** | Replaced records and dependencies | Is history continuous and conflict-free? |
| **Revision history** | Who edited, what changed, and why | Can the decision's evolution be reconstructed? |

**Not every field must be long.** A small decision may take a few paragraphs; an organization-wide identity source decision may require multiple tables, data models, and tests. What they share is clear answers to critical questions.

## 6. ADR Template for IAM Design

The template below uses Markdown so design teams and Security can inspect it before approval. This is a **self-contained template**, independent of specific ticketing or architecture tools.

~~~markdown
# IAM-DEC-014: Selecting the Authoritative Source for contractorEndAt

Status: PROPOSED
Decision owner: Identity Governance Lead
Approvers: Contract Process Owner, Security Owner
Scope: Contractor identities; accounts within IAM account scope v3
Proposed at: 2026-11-20
Effective from: Only after APPROVED and sufficient controls deployed
Review trigger: VMS replaced or authoritative source changes

## Context
Both HRIS and VMS have an "end date" field; the two values may diverge.
Contractor access must terminate per the active contractual relationship.

## Objectives and Constraints
- Never auto-extend access based on unauthoritative data.
- Support early termination or extension events with source versions.
- Alert if sources are unavailable or missing data.

## Options
A. Prioritize VMS for contractorEndAt.
B. Prioritize HRIS.
C. Last write wins.

## Proposal
Select A; HRIS supplies only HR-scoped attributes.
If VMS cannot verify, block new grants beyond the last confirmed deadline;
route extension requests to an authorized verification workflow.

## Rationale
VMS is the system authorized by contract owners to manage end dates.
Last-write-wins cannot distinguish invalid data from newer valid data.

## Risks and Mitigations
VMS connection loss: manage freshness, alerts, retries, and uncertainty
handling policy scaled to action risk tier.

## Implementation and Verification
- Contract end / extension events carry sourceVersion and effectiveAt.
- Test late, duplicate, extension, and early termination events.
- Readback confirms revocation across SaaS apps and local accounts.

## Dependencies
Account scope v3; contractor lifecycle policy; event contract.

## Signatures and Approval Date
Not yet approved.
~~~

The template explicitly marks a **proposal**, not an active configuration. Saving a `PROPOSED` file must never be treated as an approved decision.

## 7. From Discussion to an Active Decision

A basic workflow:

~~~mermaid
flowchart TD
    A["Issue / change identified"] --> B["Create PROPOSED record<br/>context and owner"]
    B --> C["Evaluate options<br/>impact, risk, constraints"]
    C --> D["Security / Business / Architecture review"]
    D --> E{"Decision gate"}
    E -- "Needs info" --> B
    E -- "Not accepted" --> F["REJECTED<br/>preserve reason"]
    E -- "Approved" --> G["ACCEPTED<br/>decision ID + approval"]
    G --> H["Implementation plan<br/>mapping + rollout + rollback"]
    H --> I["Implement policy / workflow / connector"]
    I --> J["Validation<br/>tests + readback + metrics"]
    J --> K{"Meets criteria?"}
    K -- "No" --> L["Remediation / rollback / reopen"]
    L --> H
    K -- "Yes" --> M["IMPLEMENTED / VERIFIED<br/>attach evidence"]
    M --> N["Periodic / event-triggered review"]
    N --> O{"Change needed?"}
    O -- "Yes" --> P["New decision supersedes old"]
    O -- "No" --> N
~~~

### Separating Decision Status from Implementation Status

A decision can be **approved yet unimplemented**. Conversely, a live configuration might be running without organizational approval, requiring handling as an exception or drift.

| Decision Status | Implementation Status | Interpretation |
|---|---|---|
| `PROPOSED` | `NOT_STARTED` | Under analysis; unauthorized to deploy sensitive changes. |
| `ACCEPTED` | `PLANNED` | Approved, yet changes not yet built. |
| `ACCEPTED` | `IN_PROGRESS` | Rolling out; control partial blast radius. |
| `ACCEPTED` | `VERIFIED` | Evidence confirms acceptance criteria met across scope. |
| `ACCEPTED` | `FAILED` | Approved, yet tests or readback failed; must remediate. |
| `SUPERSEDED` | `MIGRATING` | Replaced by new decision; targets still on old version tracked. |
| `REJECTED` | `NOT_STARTED` | Must never serve as basis to grant permissions. |
| `RETIRED` | `RETIRED` | Rule no longer applies and dependencies verified removed. |

Status names are suggestions, yet **semantics must stay exact and consistent**. Never use one `done=true` flag for both "agreed" and "verified deployed."

## 8. Who Must Participate and Hold Final Sign-Off?

IAM spans many accountability domains. Never let connector implementers unilaterally decide which data is trusted or which data permissions auto-grant.

| Decision Type | Content Owner | Parties to Consult / Approve by Risk |
|---|---|---|
| `employmentStatus` source | HR data owner / IAM governance | HR operations, security, architecture. |
| `contractEndAt` source | Contract / VMS owner | Sponsor, IAM governance, security. |
| Roles and birthright | Business process owner | Application owner, security, IAM. |
| RBAC/ABAC and SoD | Security policy owner | Data owner, business owner, architecture. |
| Sensitive data export access | Data owner | Privacy/security and application owner. |
| JML event effective timing | HR/VMS owner and IAM lifecycle owner | Platform, app owners, risk. |
| IdP/SSO/SCIM integration | Identity platform owner | Application owner, security, operations. |
| PAM/JIT/break-glass | Privileged access / security owner | Infrastructure owner, incident response. |
| Workload identities | Service owner | Resource owner, platform security. |
| Audit evidence / retention | IAM audit owner | Security, privacy, compliance per actual obligations. |
| KPIs / SLOs | Program owner | IAM operations, security/risk, and target owners. |

### RACI and Decision-Authority Limits

RACI clarifies who is **Responsible** (drafting/implementing), **Accountable** (owning final conclusion), **Consulted**, and **Informed**. Yet RACI does not substitute for actual authorization: data owners must have authority over the exact data, reviewers cannot self-certify their own privileges, and exception approvers must hold risk-acceptance accountability.

**If an approver lacks authority or has a conflict of interest, do not transition a proposal to `ACCEPTED`.** Escalate or route to an authorized party per approved procedures.

### Recording Dissent Rather Than Deleting It

When Security recommends `default deny` yet a legacy application requires a degraded mode, the record should capture:

- viewpoints and evidence from all sides;
- blast radius and unmet conditions;
- compensating controls, expiry, risk-accepting owner, and remediation deadline;
- final approval outcome and its boundaries.

Never turn unresolved disagreement into fake "consensus" by erasing dissenting arguments.

## 9. Analyzing and Comparing Alternatives

Writing "selected Option A for simplicity" is insufficient if it introduces residual access paths. Compare options using **pre-agreed criteria**.

For example, the organization must decide how to provision a SaaS application:

| Criterion | Automated SCIM + Readback | Custom API + Readback | Manual Tickets |
|---|---|---|---|
| JML turnaround speed | Fast once integration is stable | Depends on API and custom logic | Depends on human operators. |
| Target verification capability | Check how far SCIM read/search goes | Designable depending on API | Requires action evidence/reconciliation. |
| Retry / idempotency handling | Still must be explicitly designed | Requires greater custom control | Must guard against duplicate edits and human error. |
| Upfront cost | Standard integration if app supports well | Higher for bespoke behavior | Low at small scale; high long-term ops cost. |
| Out-of-band grant/revoke risk | Still exists if app allows direct grants | Depends on discovery and governance scope | Potentially large without reconciliation. |
| Auditing | Links event–action–readback | Fully designable | Relies on manual evidence and owners. |
| Scalability | Depends on connector/vendor limits | Depends on implementation quality | Generally hard as volume grows. |

Final decisions must reflect **actual target capabilities**. "Supports SCIM" does not automatically mean endpoints exist to read back all entitlements or terminate sessions/tokens. Assumptions must be verified via integration design and testing.

### Trade-Offs Must Use Verifiable Language

For instance: "Select SCIM to reduce revocation lag compared to manual tickets; the app lacks active-session revocation, so appropriate token/session TTLs or supplementary controls are required, with an owner and remediation plan." This decision has **explicit boundaries**, rather than overclaiming "SCIM completely solves Leaver."

## 10. Documenting Identity Source and Scope Decisions

### 10.1. Attribute-Level Authority Decisions

Avoid writing generically "HRIS is the single source of truth for IAM" when contractors, service accounts, security holds, and resource classifications arrive from other sources.

| Attribute | Proposed Source | What to Record in Decision Record |
|---|---|---|
| `employmentStatus` | HRIS | Employee scope, status codes, effective milestones, update cadence. |
| `contractEndAt` | VMS | End-time definition, contract ID, extensions, missing-data handling. |
| `securityHold` | Authorized SOC/IdP process | Who sets/clears it; precedence over routine access policies. |
| `departmentId` | HRIS | Handling future-dated transfers or late edits. |
| `serviceOwnerId` | Service catalog | Valid active owner; transfer when employee leaves. |
| `resourceClassification` | Data / resource owner | ABAC boundaries; updates when sensitivity shifts. |

Records must describe **authority conflicts**, freshness, missing fields, multi-relationship identities, and version usage. Never apply "last write wins" arbitrarily when different sources govern distinct semantics.

### 10.2. Account Scope and Legacy Exception Decisions

Suppose an ERP application has local accounts without SCIM support. The decision record must state:

1. Is the application inside IAM scope? If so, since when?
2. How are discovery, native account ID correlation, login blocking, and direct entitlement revocation performed?
3. What evidence suffices at the target without a read API?
4. Who handles manual tickets, with what SLA and escalation?
5. Is this the target end-state or a temporary exception? When must it be replaced?
6. Do KPI reports include ERP and flag unverified operations?

Never inflate Leaver completion rates by quietly dropping hard-to-integrate apps from the denominator without an **owned scope decision and transition schedule**.

## 11. Documenting Role, Policy, Approval, and Review Decisions

### Role Model

Role decisions must document which business roles represent job functions, which technical entitlements map to them, tenant/resource scopes, and rules when multiple roles grant the same permission. If `FINANCE_ANALYST` gains `report:export`, the change record must note that **existing holders are also affected**, not just future requests.

### Policy Model

Specify:

- where default deny applies and how missing attributes are handled;
- how Permit/Deny, SoD, and security holds combine;
- separation between provisioning policy and API runtime authorization;
- provenance, freshness, and trust of ABAC attributes;
- time-bound policy versioning and rollback procedures.

For example, the decision "Financial APIs always check current tenant from trusted sources, never solely from client-sent claims" must link to policies, PEPs, cross-tenant negative tests, and denied-access logs.

### Approvals and Access Reviews

Approval decisions must specify which rights auto-grant under birthright policy, which require manager/data owner/privileged owner approval, and anti-self-approval rules. Review decisions must document scope, risk-based frequencies, reviewer authority, direct grants, and remediation tracking post-Revoke.

**Mandatory Leaver revocation policies must never depend on optional reviews/approvals.** Design records must clearly separate actions IAM must enforce because a relationship expired from decisions granting new sensitive access.

## 12. Documenting Lifecycle Events and Effective Timing

JML events are error-prone because emission time differs from effective time. Decision records must capture:

| Aspect | Question to Finalize |
|---|---|
| **Event taxonomy** | Are Joiner/Mover/Leaver business events or attribute-change events? |
| **Authority** | Which events may HRIS, VMS, or service catalog emit? |
| **Identity correlation** | Which relationship/identity does the event bind to via stable source keys? |
| **Timing** | How do `occurredAt`, `publishedAt`, `receivedAt`, and `effectiveAt` differ? |
| **Future events** | If start/transfer/termination dates change, how are old plans cancelled? |
| **Ordering** | Which source version/sequence prevents out-of-order application? |
| **Replay / idempotency** | Can duplicate events and command retries cause unintended side effects? |
| **State transitions** | How are business state, account state, and fulfillment state separated? |
| **Verification** | What evidence confirms target permissions changed? |
| **Failure modes** | If a connector fails, who gets alerted and what isolation measures exist? |

### Future-Dated Mover Scenario

On 01/06 HRIS confirms an employee moves Finance → Engineering on 15/06. On 10/06, HRIS postpones it to 01/07.

A good decision specifies:

1. **Versioned source events**, e.g., `18` and `19`, tied to the same relationship.
2. Scheduled grant/revoke commands bound to the **specific version**.
3. When version `19` arrives, schedule `18` is invalidated.
4. On 15/06, the scheduler must not execute the obsolete plan.
5. On 01/07, the system re-verifies conditions and executes in SoD-safe order.
6. Test evidence for rescheduling and late events is attached to the decision record.

Without clear future-effective decisions, teams interpret dates differently, causing premature grants or lingering old privileges.

### Multi-Target Leaver Scenario

A "Leaver complete" decision must define the **verified unit**: IdP account only, all accounts in scope, or all verifiable entitlements/credentials. This definition anchors operations, auditing, and metrics. You cannot declare Leaver complete solely because `DisableAccount` was sent and the connector returned ACK.

## 13. Documenting Non-Human Identity Decisions

Service accounts and workload identities do not share employee lifecycles, so design decisions must avoid the naive rule "creator leaves ⇒ delete robot."

A workload decision record must specify:

- Source of `serviceId`/`workloadId`, deployment/environment, and authorized owner;
- events for creation, scope change, owner change, retirement, or credential exposure;
- preferred authentication mechanism (e.g., workload federation where supported) and rationale if long-lived credentials are needed;
- least-privilege access per service/resource, approval, and review workflows;
- rotation, credential revocation, and target confirmation criteria;
- handling responsibilities when an owner leaves or a service retires.

### Example Decision Trade-Off for a CI/CD Bot

| Option | Benefit | Risks / Required Work |
|---|---|---|
| Static key stored in pipeline | Easy integration with legacy systems | Exposure risk; hard to govern rotation, owner, and expiry. |
| Workload federation / short-lived tokens | Reduces static secrets; easier to bind scope/audience | Depends on IdP/cloud features, trust setup, and ops. |
| Engineer's personal account | Potentially fast initially | Bound to employee lifecycle, weak separation of duties and traceability; generally inappropriate. |

Final choices must match actual capabilities and threat models; never assume all platforms support identical tech. If long-lived keys are used temporarily, the record must name an owner, expiry/replacement milestone, compensating controls, and review trail.

## 14. Recording Exceptions and Accepted Risks

Many IAM programs must accommodate legacy apps or a break-glass path outside the primary IdP. Do not mask those limitations as "compliant." Use **exception records linked to decisions**, with explicit lifecycles:

| Field | Meaning |
|---|---|
| `exceptionId`, `parentDecisionId` | Links the exception to the baseline policy/decision. |
| `riskStatement` | What bad event could happen, affecting whom? |
| `scope` | Which accounts, targets, tenants, actions, and environments receive the exception? |
| `reason` | Why is standard compliance not yet achievable? |
| `riskOwner` | Who holds authority to accept residual risk? |
| `compensatingControls` | Mitigations: monitoring, network limits, manual readback, PAM, etc. |
| `effectiveFrom`, `expiresAt` | Exception is valid only within the approved window. |
| `reviewAt` | Date when remediation progress must be re-evaluated. |
| `remediationPlan` | Who will eliminate the exception and closing criteria. |
| `evidence` | Evidence that controls operate and remediation succeeded. |

**Exceptions do not automatically permit every out-of-policy action.** Certain requirements are mandatory controls that no individual can arbitrarily waive. When authority or compensating controls are lacking, reject or escalate per procedure.

### Example: Leaver on Legacy ERP

Suppose ERP does not yet support API disablement. The IAM team selects manual tickets during transition. The record must show this is temporary, who receives tickets, Leaver priority, action verification rules, reconciliation cadence, emergency channel, and mandatory review date. If ERP cannot verify actual permissions, KPIs and audits must disclose **evidence limitations** rather than arbitrarily marking `VERIFIED`.

## 15. Versioned, Time-Bound, and Supersedable Decisions

Never delete an old decision just because a better option arrived. An old record is **evidence explaining why systems operated that way historically**.

### Decision Record Lifecycle Model

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> ACCEPTED: Approved
    PROPOSED --> REJECTED: Not accepted
    PROPOSED --> WITHDRAWN: Cancel proposal
    ACCEPTED --> SUPERSEDED: New decision accepted
    ACCEPTED --> RETIRED: Scope no longer applies
    REJECTED --> [*]
    WITHDRAWN --> [*]
    SUPERSEDED --> [*]
    RETIRED --> [*]
~~~

The diagram covers the **decision** lifecycle, excluding technical rollout. For typo fixes, the organization may keep the same ID and increment revision; if **choice semantics** change, create a newly approved decision/revision under published conventions.

### Governance Rules When Changing Decisions

1. Old decision IDs must never be reused for different choices.
2. New decisions record `supersedes` or link to the prior record.
3. Explicitly specify `effectiveFrom` of the new decision and transition window.
4. Inventory affected policies, role mappings, connectors, runbooks, tests, dashboards, and accounts.
5. Maintain rollout/rollback, readback, and partial-migration handling plans.
6. Never rewrite audit/approval history to pretend the new decision was always active.

For example, switching `contractEndAt` source from VMS to a new contract system. During transition, sources may diverge. The decision must state the **authority handoff time**, drift checks, late-event routing, and how to prove zero residual contractor access arises.

## 16. A Machine- and Human-Readable Structured Decision Template

~~~yaml
# Illustrative structure for a decision register; not a specific tool's schema.
decision:
  id: IAM-DEC-021
  revision: 2
  title: Verify Leaver access revocation via target readback
  category: LIFECYCLE_CONTROL
  status: ACCEPTED
  ownerTeam: IdentityGovernance
  approvedBy:
    - role: IAM_PROGRAM_OWNER
      decisionRef: approval-7101
    - role: SECURITY_OWNER
      decisionRef: approval-7102
  acceptedAt: "2026-11-20T09:30:00+07:00"
  effectiveFrom: "2026-12-01T00:00:00+07:00"
  scope:
    relationshipTypes: [EMPLOYEE, CONTRACTOR]
    accountScopeVersion: 3
    targets:
      - idp-corp
      - finance-saas
      - cloud-prod
  problem: Cannot prove Leaver completion solely via connector ACK
  options:
    - id: ACK_ONLY
      disposition: REJECTED
      reason: Does not prove actual permissions
    - id: TARGET_READBACK
      disposition: SELECTED
      reason: Provides target permission reconciliation evidence
    - id: MANUAL_ALL_TARGETS
      disposition: REJECTED
      reason: Hard to scale and increases latency on API-capable targets
  rules:
    desiredState: NO_ACTIVE_REQUIRED_ACCESS
    completionCondition: ALL_REQUIRED_REVOCATIONS_VERIFIED
    missingEvidence: INCOMPLETE_AND_ESCALATE
  dependencies:
    - account-scope-v3
    - leaver-policy-v8
    - target-reconciliation-contract-v2
  implementation:
    status: IN_PROGRESS
    rolloutRef: change-155
    rollbackRef: rollback-155
  validation:
    requiredTests:
      - scim-ack-but-target-still-active
      - target-readback-unavailable
      - multiple-accounts-per-identity
      - local-account-drift
    evidenceRefs: []
  review:
    trigger:
      - ACCOUNT_SCOPE_CHANGED
      - TARGET_API_BEHAVIOR_CHANGED
      - CONTROL_FAILURE_FOUND
    owner: IdentityGovernance
~~~

**Note:** `status: ACCEPTED` means **the decision is approved**, while `implementation.status: IN_PROGRESS` means **deployment is not yet finished**. `validation.evidenceRefs: []` must not be interpreted as sufficient evidence simply because the decision was approved.

### Data Rules for Decision Records

- `id` is stable; `revision` increments on content changes with history.
- `title`, `scope`, `status`, `ownerTeam`, `rationale`, and `approvedBy` require clear semantics.
- External IDs such as tickets, policies, or evidence must point to exact objects—never vague links to system homepages.
- `effectiveFrom` differs from `acceptedAt`: approved today, yet potentially taking effect only post-rollout.
- Binding records to **account scope and policy versions** clarifies which subjects count toward conclusions.
- Never place credentials, passwords, bearer tokens, or unnecessary sensitive HR data into records.

## 17. Decision Register and Dependency Graph

A decision register is not just an `id – title – status` spreadsheet; it must reveal **which decisions depend on which** and what changes require re-evaluation.

| ID | Decision | Status | Owner | Dependencies | Technical Output |
|---|---|---|---|---|---|
| `IAM-DEC-001` | HRIS is source for employee `employmentStatus` | ACCEPTED | HR Data Owner | None | Identity attribute mapping. |
| `IAM-DEC-002` | VMS is source for contractor `contractEndAt` | ACCEPTED | Contract Owner | Identity correlation | Contractor lifecycle ingestion. |
| `IAM-DEC-003` | Account scope covers IdP, SaaS, local ERP, production cloud | ACCEPTED | IAM Program Owner | Inventory | Connector/discovery plan. |
| `IAM-DEC-004` | Baseline roles by department and relationship status | ACCEPTED | Business Role Owner | 001, 003 | Role catalog/policies. |
| `IAM-DEC-005` | Runtime API verifies tenant via ABAC | ACCEPTED | Security/Data Owner | 004 | PDP/PEP policies. |
| `IAM-DEC-006` | Leaver complete after readback on all mandatory targets | ACCEPTED | IAM/Security | 001, 002, 003 | Reconciliation control. |
| `IAM-DEC-007` | Privileged roles elevate temporarily only via PAM/JIT | PROPOSED | Security | 003, 005 | PAM policy and workflow. |
| `IAM-DEC-008` | Leaver metrics per identity, not merely per action | ACCEPTED | Program Owner | 003, 006 | KPI definition v1. |

~~~mermaid
flowchart LR
    SRC["Identity source decisions"] --> JML["Lifecycle event decisions"]
    SCOPE["Account scope decisions"] --> JML
    SRC --> ROLE["Role / Policy decisions"]
    SCOPE --> ROLE
    ROLE --> AP["Approval / Review decisions"]
    JML --> PROV["Provisioning / Verification decisions"]
    AP --> PROV
    PROV --> AUDIT["Audit / Evidence decisions"]
    AUDIT --> METRIC["Metric / SLO decisions"]
    SCOPE --> METRIC
~~~

If account scope expands by adding a cloud project, you must re-evaluate at least **readback/Leaver completion**, audit coverage, and KPI denominators. Editing inventory without reviewing dependencies leaves old decisions invalid on the expanded scope.

### Tracking Open Decisions

The register should include `nextAction`, `dueAt`, `blocker`, and `owner` for `PROPOSED` or `IN_REVIEW` items. Unresolved decisions blocking a critical control must be treated as **deployment risks**; never assume approval just because a meeting ended.

## 18. Linking Decisions to Implementation and JML Evidence

A useful decision record must support **bidirectional traceability**:

1. **From decision to system:** record → policy/version → configuration/connector → tests → rollout → audit/evidence.
2. **From a specific permission back to decision:** account/entitlement → source event/approval → policy/role → decision ID → rationale/owner.

~~~mermaid
flowchart TD
    DEC["Decision record<br/>IAM-DEC-021"] --> POL["Policy version<br/>leaver-policy-v8"]
    DEC --> SCOPE["Account scope v3"]
    DEC --> TEST["Test cases / rollout"]
    EV["HRIS/VMS event<br/>sourceEventId + effectiveAt"] --> PDP["IAM evaluates desired state"]
    POL --> PDP
    SCOPE --> PDP
    PDP --> CMD["Provisioning actions<br/>actionId"]
    CMD --> IDP["IdP / SCIM / PAM / legacy"]
    IDP --> OBS["Target readback<br/>evidenceId"]
    OBS --> AUDIT["Audit trail / reconciliation"]
    AUDIT --> MET["Verified completion metric"]
    DEC --> MET
~~~

### Detailed Example: Leaver Completion Decision

**Decision:** Declare Leaver complete only when all mandatory accounts/entitlements in scope are verified revoked; if a target cannot be read, keep `INCOMPLETE` and escalate.

**Links that must exist:**

- HRIS/VMS event carrying `sourceEventId`, source version, and `effectiveAt`;
- identity correlation to `identityId`, source relationship, and account inventory;
- `policyId` / `policyVersion` active at processing time;
- distinct `actionId`s for IdP, SaaS, local accounts, cloud roles, and in-scope credentials;
- per-attempt results and `targetEvidenceId` for readback state;
- drift/tickets and owners if permissions persist;
- metrics using exact identity-level completion and latency definitions.

**Interpretation:** A Leaver with three verified targets and one still active **is not `COMPLETED`**. Action-level completion may look high, yet the decision record defined "identity-level completion."

### Decision Records Are Not Per-Event Logs

Do not dump millions of SCIM events into an ADR file. Decisions record **rules and rationale**; the audit pipeline records **what actually happened**; the evidence store holds **verified states**. Components link via IDs, versions, and proper access controls. This keeps design documentation stable while preserving full operational traceability.

## 19. Decisions on Fail-Open, Fail-Closed, and Degraded Operation

Several IAM choices demand weighing risk against availability, especially when HRIS, IdP, PDP, PIP, or connectors go down.

| Scenario | Choice to Document | Risk Without a Decision |
|---|---|---|
| Cannot retrieve contract status | Block new grants; use last trusted data within approved limits; escalate | Auto-extending expired contractor access. |
| IdP unavailable | Restrict normal logins; separate controlled recovery/break-glass path | Inability to recover production or opening permanent bypasses. |
| PIP lacks sensitive ABAC attribute | Default deny / hold for verification per resource type and risk tier | Allowing cross-tenant access due to unknown tenant. |
| SCIM connector times out | Idempotent retry + readback; keep unconfirmed status | Reporting Leaver complete while SaaS stays active. |
| Audit collector fails | Durable queue, alerts, restrict privileged ops per policy | Critical privilege edits lacking evidence. |
| Service catalog lacks owner | Block new grants; open ownership-transfer case by risk | Service accounts gaining unowned permissions. |

No single fail-open/fail-closed rule fits an entire organization. Decisions must reflect **operation type, sensitivity, data trust window, operational dependencies, and recovery measures**, approved by authorized parties.

### Recording Assumptions and Review Triggers

For example: "IdP tokens live at most 15 minutes, so revoked access expires via this token path within that window." That assumption holds only if **no standalone tokens, local logins, refresh sessions, or unmanaged app caches exist**. If a new path is discovered, the decision must be revisited—never continue claiming completeness based on an invalidated assumption.

## 20. Checking Decision Quality Before Approval

A record should not pass approval merely because every form field is filled. Check whether its content leads to correct, verifiable actions.

### Review Checklist

1. **Is the problem real and scope clear?** Lists affected identity types, targets, tenants, environments, and actions.
2. **Are sources of truth defined?** Do attribute and decision owners hold proper authority?
3. **Are options fair?** Lists viable alternatives and rejection reasons without strawman options?
4. **Are decision criteria consistent?** Risk, least privilege, operations, availability, cost, and evidence.
5. **Are exceptions addressed?** Missing data, integration failures, local rights, and break-glass handled.
6. **Are SoD and approvals appropriate?** Prevents beneficiaries from expanding their own privileges unchecked.
7. **Are effective milestones and rollback defined?** Clear when changes take impact and who can halt rollout.
8. **Is it measurable and verifiable?** Negative tests, readback, and audit evidence tied to goals.
9. **Are owners and review triggers present?** Who acts if assumptions fail, platforms change, or new risks emerge?
10. **No contradiction with active decisions?** If conflicting, specifies which records are superseded.

### Decision Readiness Gates

| Gate | Conditions to Meet | If Missing |
|---|---|---|
| **Review-ready** | Has context, scope, options, criteria, and owner | Request completion. |
| **Approval-ready** | Has risk assessment, authority, SoD, and verification plan | Do not approve yet. |
| **Implementation-ready** | Has policy/config mapping, target scope, tests, and rollback | Do not roll out sensitive changes. |
| **Verification-ready** | Has readback data sources, auditing, and pass/fail criteria | Do not declare rollout complete. |
| **Retirement-ready** | Dependencies migrated, exceptions closed, targets confirmed | Do not delete old records or drop controls early. |

**STEP 4 here is authoring learning materials**, not running live system gates or Content QA. These gates represent a governance model applied when deploying an IAM program.

## 21. Documenting Decisions During Disagreements or Incidents

### Scenario A — Mover and SoD Conflict

An employee shifts from expense approver to payment executor. The business team wants new access immediately to avoid work disruption; Security requires avoiding holding conflicting rights simultaneously.

**What the decision record must show:** mandatory SoD rule; plan to revoke approval rights first then grant payment rights, or an equivalent atomic isolation mechanism; acceptable disruption tolerance; readback expectations; and fallback if targets do not respond. Saying only "grant after manager approves" fails to resolve the conflict.

### Scenario B — Leaver via IdP with Remaining Local Account

A local ERP app lacks APIs. The deployment team proposes counting IdP disablement as Leaver complete to improve metrics.

**What the decision record must show:** local accounts are in scope; manual action evidence and reconciliation; owner accountability; integration roadmap; `INCOMPLETE` status while ERP remains unconfirmed; and metrics reported accurately by scope. Never redefine "complete" merely to hit KPIs.

### Scenario C — Service Owner Terminates

The engineer managing a CI/CD robot resigns, yet the workload runs production pipelines.

**What the decision record must show:** HRIS Leaver triggers personal access revocation and workload privilege/credential review; service catalog confirms whether the workload stays active; new authorized owner; rotation criteria and deadline. Never assume the robot must be deleted or run indefinitely.

### Scenario D — Break-Glass Path

Operations wants an admin account usable when the IdP fails. Security fears it becomes an unmonitored standing privilege.

**What the decision record must show:** rationale for IdP independence, credential protection, authorized custodians, emergency invocation conditions, privilege limits, offline/post-incident log sync, and drills. Requires a residual-risk acceptor and post-incident review rules.

### Scenario E — Changing Periodic Review Strategy

The organization wants to replace quarterly all-access reviews with **risk-based and event-driven reviews**.

**What the decision record must show:** which privileges retain periodic reviews, Mover/Leaver/owner-change triggers, owners per tier, how special rights are proven reviewed, gaps lacking data, and effectiveness measurement plans. Never write "automated review" if reality merely sends emails without executing remediation.

## 22. Protecting Decision Records and Sensitive Data

Decision records may reveal system architecture, permission structures, connector weaknesses, or accepted risks. They require matching **retention, access control, and integrity protections**:

- **Version control:** preserve history, editor, timestamp, and diffs; approved content cannot silently mutate into new meaning.
- **Approval integrity:** approvals bind to exact content/versions; never apply old sign-offs to altered versions.
- **Least privilege:** drafters/commenters cannot implicitly approve decisions or alter production policies.
- **Auditing the decision register itself:** who viewed, edited, published, superseded, or deleted sensitive records.
- **Data minimization:** store reference IDs rather than passwords, tokens, secrets, personal HR files, or unnecessary investigation details.
- **Backup and recovery:** historical decisions remain retrievable if primary storage fails.
- **Retention:** retention periods based on business, audit, contractual, and legal obligations; do not pick one arbitrary universal duration.
- **Authorized links:** evidence links must not expose cross-system data to unauthorized viewers.

If using a Markdown repository, enforce code review/branch protection and publish permissions. If using GRC or ticketing tools, enforce equivalent controls: approval authority, versioned content, statuses, and history exports. Controls matter more than tools.

## 23. Metrics for Evaluating Decision-Recording Quality

Do not optimize for writing huge numbers of ADRs; evaluate whether **critical decisions have solid records linked to real controls**.

| Metric | Interpretation | Notes |
|---|---|---|
| **Decision coverage** | Mandatory-category IAM decisions with valid records / total inventoried mandatory decisions | Needs a canonical scope list, not ad-hoc counts. |
| **Owner / authority coverage** | Active records with valid accountable owner and approvals / total active records | Prevent self-approval and Leaver owners. |
| **Implementation traceability** | Accepted records linked to matching policies/configs/tests/rollouts | Links alone do not imply verification. |
| **Verified implementation rate** | Deployable decisions with scope-passing evidence / decisions past deployment due date | Separate accepted from verified. |
| **Open decision aging** | Duration proposals or blockers remain undecided | Prioritize decisions impacting Leaver/privileged access. |
| **Superseded dependency drift** | Policies/connectors still relying on replaced records | Catch incomplete migrations. |
| **Decision review timeliness** | Records revisited on due date or policy-defined triggers | Weigh risk; do not wait for schedules on critical incidents. |
| **Exception expiry compliance** | Expired exceptions revoked/closed with evidence / total exceptions due | Never auto-renew to improve metrics. |
| **Decision-to-audit traceability** | Critical flows traceable to decision/policy IDs and evidence / flows in audit scope | Disclose systems lacking sources. |
| **Policy contradiction findings** | Active rules contradicting active decisions | Measures change-control discipline. |

The metric catalog should define owners, denominators, data sources, calculation timing, units, risk tiers, and missing-data handling. For example, **90% of records approved** can hide an unimplemented critical Leaver record; drill down and prioritize by risk rather than relying solely on aggregate ratios.

## 24. Practical Process for Building an IAM Decision Log

An IAM design project can follow this sequence:

1. **List decision domains:** identity source, account scope, correlation, role, policy, event, approval, review, audit, metric, privileged access, and workloads.
2. **Identify owners:** assign final-decision owners, consulted parties, and appropriate approvers per domain.
3. **Standardize record template:** ID, status, scope, problem, options, rationale, risk, `effectiveFrom`, review triggers, evidence, and links.
4. **Establish the decision register:** stable numbering, current statuses, dependencies, and pending proposals.
5. **Prioritize high-risk decisions:** Leaver completion, privileged access, source authority, SoD, and break-glass.
6. **Draft and challenge:** present realistic options, record rationale and unresolved dissent; enforce reviewer independence where needed.
7. **Finalize and hand off for implementation:** sign off decision/version, map to policies/connectors, assign rollout and rollback plans.
8. **Reconcile evidence:** run relevant tests, read target states, record unverified items.
9. **Track exceptions:** owners, expirations, mitigations, alerts, and closing conditions.
10. **Revisit when context shifts:** adding SaaS, changing HRIS, changing data owners, new SoD rules, connector failures, or metrics showing residual access.

### Deliverables to Hand Off

| Artifact | Purpose |
|---|---|
| **Decision register** | List of decisions with statuses, owners, and dependencies. |
| **ADR / decision records** | Context, options, choices, risks, rationale, and authority. |
| **Policy / role mappings** | Rules concretizing decisions; running versions. |
| **Implementation plan** | Responsible teams/targets, rollout, rollback, effective times. |
| **Validation matrix** | Positive/negative tests, readback, and proof scope. |
| **Exception / risk register** | Unresolved risks, owners, mitigations, expirations. |
| **Audit / evidence links** | Event chains and operational outcomes traceable back to decisions. |
| **Review trigger list** | Conditions requiring a decision to be revisited, superseded, or retired. |

## 25. Common Mistakes When Documenting Decisions

1. **Writing only conclusions:** "Use SCIM" with zero rationale, scope, limitations, or connector-failure fallback.
2. **Confusing proposals with decisions:** `PROPOSED` documents treated by implementers as approved policies.
3. **Confusing approved decisions with completed deployments:** `status=done` without tests or target readback.
4. **Omitting rejected alternatives:** newcomers do not know why tickets, custom APIs, or group sync were previously rejected.
5. **Missing owners/authority:** nobody accountable when assumptions break or decisions become stale.
6. **Hiding negative consequences:** masking Leaver latency, stale session/token risks, or local-account challenges.
7. **Vague scope:** claiming "all accounts" while only the IdP and two SaaS apps are actually integrated.
8. **No links to role/policy versions:** hard to trace which decision governed a historical permission grant.
9. **Not managing supersession:** new decisions appear yet teams keep following outdated files.
10. **Choosing purely for implementation ease:** skipping SoD, sensitive data, or break-glass without risk evaluation.
11. **Omitting attribute sources and freshness:** ABAC may rely on expired tenant or contract data.
12. **Using individual approvals instead of systemic decisions:** special access bulk-granted via ad-hoc requests with no shared governance rule.
13. **Putting secrets into decision records:** tokens, passwords, or sensitive HR info leaking alongside documents.
14. **Lacking review triggers:** ADRs live forever despite changes in systems, owners, and security requirements.
15. **Ignoring audit/metric coverage:** a "Leaver verified" decision that excludes legacy targets entirely.

## 26. Practical Exercise: Creating an IAM Decision Register

An enterprise has HRIS, VMS, an SSO-enabled IdP, two SCIM-enabled SaaS apps, a local ERP, production cloud, PAM, and a CI/CD robot. It is standardizing Joiner–Mover–Leaver. Scenarios arise:

1. Both HRIS and VMS store contractor end dates, yet values disagree.
2. SaaS supports SCIM to disable accounts yet cannot read back all entitlements; ERP has local accounts only.
3. Finance requests `EXPENSE_APPROVER` and `PAYMENT_EXECUTOR` coexist to avoid work disruption; Security objects citing SoD.
4. Admins need short-term production cloud privileges; PAM/JIT can integrate, yet some legacy accounts have direct grants.
5. The CI/CD robot's owner resigns; the workload stays running; a static credential has not been rotated.
6. Leadership wants a KPI reporting "Leaver complete in 5 minutes," yet the dashboard currently counts only dispatched commands.

**Requirements:**

1. Build a decision register with at least **six records**, recording ID, title, status, owner, approver, dependencies, review date, and execution plan.
2. Write **one full ADR** for `contractEndAt` source: compare HRIS, VMS, and last-write-wins; define handling when the source is unavailable.
3. Write an ADR for **Leaver completion**: distinguish ACK from target readback; define what must report `INCOMPLETE`.
4. Build a risk/mitigation matrix for the API-less local ERP, with owner, deadline, evidence, and metric coverage.
5. State Finance's SoD decision and Mover handling so zero window holds two conflicting privileges contrary to policy.
6. Propose a PAM/JIT policy and decision record for cloud privileges, including validity, expiry, break-glass, and post-review rules.
7. For the CI/CD robot, decide owner transfer, credential rotation, and service-retirement conditions; explain why personal Leaver does not equal retired workload.
8. Draw a dependency graph across identity sources, account scope, JML policies, audit evidence, and completion KPIs.
9. Define **five negative tests**, covering late events, directly assigned roles, wrong tenant, missing target readback, and security holds.
10. Describe the **supersession** workflow when ERP later adds APIs and a new contract system replaces VMS.

### Acceptance Criteria

A sufficient decision documentation package must prove:

- **Decision IDs, statuses, scopes, owners, authority, `effectiveFrom`, and review triggers** are present.
- Each choice states context, at least one alternative, rationale, and consequences—never bare conclusions.
- Residual risks carry owners, compensating controls, deadlines, and closure criteria—never hidden under `ACCEPTED`.
- Record **approvals** bind to exact content/versions and authorized signers.
- **Implementation** is tracked separately; `VERIFIED` relies on appropriate tests and evidence, not command dispatch.
- JML decisions reflect **authoritative sources, effective timing, IdP/SCIM/PAM, and local accounts**.
- RBAC/ABAC, SoD, approvals, reviews, and non-human identities maintain consistent logic with other decisions.
- Every decision traces to policies/configs/runbooks/metrics/audits without placing secrets into documents.
- When systems/sources/roles/scopes change, old records are **superseded** traceably with transition plans.

**Documenting decisions preserves institutional memory and accountability for the IAM program.** Good records state not only "what was picked," but help operators understand why the choice still holds, which risks must be watched, what must be built, and what evidence confirms access was properly governed throughout Joiner–Mover–Leaver.
