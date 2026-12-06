# Recording Design Rationale and Long-Term Decisions

Infrastructure as Code (IaC) shows how infrastructure is described and managed, yet often fails to fully explain **why** the team chose that design. Splitting a module by environment, separating a state by ownership boundaries, retaining a resource during replacement, or enforcing a policy requiring production approvals can all stem from critical trade-offs. If the rationale goes unrecorded, future maintainers may misunderstand the intent, reverse decisions, or repeat debates.

In the **DEVOPS_IAC_FUNDAMENTALS** module, IaC aims to describe desired infrastructure state, manage dependencies, state, and configuration drift to reproduce environments consistently. Recording design decisions preserves that consistency across multiple changes, contributors, and even team handoffs.

## Why Record Design Rationale?

A snippet of code can show that a VPC uses a specific CIDR, without explaining why that address range was picked. A configuration can isolate production into its own state, without indicating whether it was driven by access permissions, blast-radius limits, or independent release workflows. A pipeline can require approval before apply, without showing which audit requirement drove that choice.

Recording design rationale helps:

- **Preserve context:** readers understand the problem, constraints, and goals at the time of decision.
- **Reduce repeated decisions:** teams do not have to re-investigate evaluated options and reasons for rejection.
- **Aid maintenance:** when changes are requested, maintainers know which assumptions to verify before editing code.
- **Improve reviews:** reviewers can assess whether a change breaks agreed decisions or constraints.
- **Support audits and handoffs:** organizations retain evidence of decision-makers, timing, scope, and projected consequences.
- **Lower operational risk:** decisions regarding state, backups, permissions, data, and recovery do not stay hidden in one individual's memory.

Decision documentation does not replace active configuration code, tests, or enforced policies. It adds context so humans understand and maintain those artifacts.

## Which Decisions Should Be Recorded?

There is no need to write a lengthy record for every minor choice. Record decisions having one or more of the following traits:

- Hard to reverse or costly to change later.
- Significantly impacts architecture, security, data, availability, or cost.
- Affects multiple teams, multiple environments, or multiple repositories.
- Shapes how code, modules, state, backends, or deployment workflows are organized.
- Creates constraints or assumptions that subsequent changes must honor.
- Has multiple reasonable alternatives where the team needs to document why one was chosen.
- Represents an exception to organizational standards or governance requirements.

Examples of decisions worth recording in an IaC project:

| Topic | Example Decision | Why Record It |
| --- | --- | --- |
| State splitting | Separate network state from application state | Affects access permissions, locking, dependencies, and deployment workflows |
| Repository structure | Use shared modules and per-environment config directories | Affects reuse patterns and change management |
| Tool selection | Choose Terraform or a cloud-native tool | Affects language, providers, state, and team skills |
| Secrets management | Fetch secrets from secret manager via workload identity | Affects security, permissions, and credential rotation |
| Approvals | Require plan review for production | Affects change controls and audit evidence |
| Data | Enforce specific encryption, backup, and retention policies | Affects recovery, cost, and storage obligations |
| Resilience | Select standby region and RTO/RPO targets | Affects architecture, cost, and incident playbooks |

Very local, easily reversible decisions with no significant consequences may only need code comments or documentation close to the code. Prioritize recording decisions valuable to future engineers who must understand or modify the system.

## ADR: Architecture Decision Record

An **Architecture Decision Record (ADR)** is a brief record describing an architectural decision along with its context and consequences. ADRs are commonly stored as Markdown inside the repository so they are version-controlled and reviewed like source code.

A good ADR typically answers these questions:

1. What problem or context requires a decision?
2. Which constraints and requirements must be met?
3. What main alternatives were considered?
4. Which alternative was chosen and why?
5. What are the positive consequences, trade-offs, and risks of the choice?
6. When does the decision take effect, who is accountable, and what is its current status?

An ADR does not need to describe every implementation step. It focuses on the rationale and impact of the decision. Detailed operational steps can live in READMEs, runbooks, or related operational docs.

## Structure of a Practical ADR

A simple template can look like this:

```markdown
# ADR-0007: Separate Network and Application State

- Status: Accepted
- Date: 2026-12-02
- Decision owners: Platform Engineering
- Scope: Production infrastructure

## Context
Network and application have different owning teams, access permissions, and change schedules.

## Decision
Manage network and application using two separate Terraform states.

## Options considered
- One state for the entire environment.
- Split state by ownership boundaries.
- Split state per individual application.

## Rationale
Splitting state by ownership boundaries limits write permissions and blast radius.

## Consequences
- Requires pipelines to coordinate deployment order and share outputs.
- Requires managing backends, locking, and access permissions for each state.
- Some cross-layer changes require coordination between teams.

## Follow-up
- Configure least-privilege output read permissions.
- Add dependency checks before applying application changes.
```

This is an illustrative example of content and format. Dates, owners, scope, and status must reflect real organizational decisions. Do not copy a template with placeholder details into a production repository as though it were an approved decision.

### Meaning of Each Section

| Section | Content to Record | Helpful Writing Style |
| --- | --- | --- |
| ID and title | Unique identifier and decision topic | Short, specific, searchable |
| Status | Proposed, Accepted, Rejected, Superseded, or equivalent internal status | Clearly state whether the decision is in effect |
| Date and owner | Timestamp and responsible person/team | Use clear dates, team names, or roles |
| Context | Problem, current architecture, and relevant conditions | Focus on information needed to understand the decision |
| Decision | The adopted choice | Write as a verifiable statement |
| Options | Considered alternatives | List only options genuinely evaluated |
| Rationale | Reason for picking the option | Tie to concrete requirements and constraints |
| Consequences | Benefits, trade-offs, risks, and resulting work | Include downsides and operational costs |
| Follow-up | Tasks to complete after the decision | Assign owners or issues if applicable |
| References | Related issues, pull requests, policies, or docs | Use stable links within organizational systems |

## Recording Alternatives and Trade-offs

A useful ADR needs to show which options the team weighed. Simply writing "chose option A because it is better" does not help readers re-evaluate when context changes.

For example, when deciding how to split Terraform state, you might weigh:

| Option | Advantages | Trade-offs |
| --- | --- | --- |
| One large state for all infrastructure | Easy to reference resources in the same graph; fewer pipelines | Large blast radius, state can bloat, write permissions hard to separate |
| Split by ownership boundaries | Clearer permissions and accountability; limits change scope | Requires output sharing and ordering coordination between states |
| Split state per application | Each application can release independently | May duplicate baseline configs and increase backend count to operate |

The ADR needs to state why the chosen option fits real requirements, such as the network team holding separate management permissions and production needing reduced impact per apply. Simultaneously, it must record consequences such as needing pipelines to check outputs before deploying applications.

Do not turn an ADR into a long research paper. Record enough information for readers to understand why an option was chosen, which options were rejected, and what conditions might warrant revisiting the decision.

## Storing Decisions Close to Source Code

ADRs are commonly placed inside the repository alongside IaC code, for example:

```text
infrastructure/
├── environments/
│   ├── development/
│   ├── staging/
│   └── production/
├── modules/
│   ├── network/
│   └── application/
├── docs/
│   ├── decisions/
│   │   ├── 0001-state-backend.md
│   │   ├── 0002-environment-layout.md
│   │   └── 0007-state-boundaries.md
│   └── runbooks/
└── README.md
```

Storing them in the same repository brings several benefits:

- Decision history is version-controlled alongside code and viewable via Git blame or commit history.
- Pull requests can update code and ADRs in the same change.
- Reviewers can verify whether implementation aligns with the decision.
- New team members can find documentation right where configurations live.

For decisions spanning multiple repositories, organizations may maintain a dedicated architecture repository or shared decision catalog. In that case, IaC code should link to the canonical record rather than copying content that causes copies to quickly diverge.

## Linking Decisions to IaC Code and Change Workflows

ADRs should have two-way links with execution artifacts when doing so aids traceability:

- Inside the ADR, link to modules, policies, pipelines, pull requests, or issues implementing the decision.
- Inside module READMEs or design docs, link to ADRs explaining key constraints.
- Inside pull requests, cite new ADRs or ADRs impacted by architectural changes.
- Inside change tickets, link related decisions so approvers understand the context.

For instance, if an ADR mandates production use remote state with locking and encryption, modules or pipelines may hold the corresponding backend configuration; pull requests changing the backend must clarify whether they still comply with that decision or propose superseding the ADR.

Code comments should explain what cannot be inferred directly from code. There is no need to repeat every configuration line in an ADR. If the rationale is already recorded in an ADR, a short comment can point to the decision ID:

```hcl
# ADR-0007: network state is owned by Platform Engineering.
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}
```

This example only illustrates how to reference an ADR. Backends, buckets, keys, and access permissions in real projects must follow approved configurations and should not copy illustrative values verbatim.

## Decision Lifecycle and Status

Architectural decisions are not always permanent. Context, platforms, regulations, or team capabilities can change. Rather than silently editing past history, record statuses and relationships between decisions.

A common lifecycle:

1. **Proposed:** proposal under discussion, not yet an adopted standard.
2. **Accepted:** decision approved and active under the stated scope.
3. **Rejected:** proposal reviewed but not chosen; retained for rationale.
4. **Superseded:** old decision replaced by a newer ADR.
5. **Deprecated or Retired:** decision no longer recommended or no longer in effect; use only if internal conventions distinguish these statuses.

When a decision is replaced, create a new ADR explaining the new context and choice, then update the old ADR's status and link to its replacement. This preserves history to understand why the system evolved through different stages.

Do not rewrite an Accepted ADR just to make history look as though the team always held the same choice. Fixing typos or adding non-meaning-altering references is fine, while changing decision substance should be represented as a new decision or a versioned update per organizational convention.

## Distinguishing ADR, README, Comments, and Runbooks

Documentation types serve different purposes and should complement one another:

| Artifact | Answers Question | Example Content |
| --- | --- | --- |
| ADR | Why was this design chosen? | Rationale for splitting state, choosing backends, restricting permissions |
| README | What is this component and how is it used? | How to call modules, inputs, outputs, how to run checks |
| Code comment | What special meaning does this line or block have? | Explaining non-obvious constraints, referencing ADRs |
| Runbook | When operating or handling an incident, what do I do? | State recovery, handling drift, rollback, and escalation |
| Policy | What is permitted or mandatory? | Encryption rules, deployment regions, access permissions |
| Changelog | What changed in a version? | Modules or interfaces altered across releases |

Do not use ADRs as step-by-step operational guides. Do not use READMEs to store a long un-statused decision log. Do not let a single inline comment serve as the sole record of rationale for a choice affecting multiple teams.

## What Should Not Be Put into an ADR

ADRs are typically stored in Git and readable by many people. Therefore:

- Do not record passwords, tokens, private keys, connection strings containing secrets, or sensitive data.
- Do not paste state or plan contents that may contain secret values.
- Do not include personal information or restricted incident details unless necessary.
- Do not state speculation as confirmed fact; distinguish assumptions, evidence, and decisions.
- Do not include continuously changing implementation details better suited for READMEs or runbooks.

If a decision involves sensitive data, describe the data class, protection requirements, and chosen mechanism at an appropriate level; store sensitive operational details in a separately access-controlled system.

## Workflow for Creating and Maintaining ADRs

A lightweight workflow can be integrated into pull requests:

1. **Identify decision:** determine whether a change has long-term impact, affects multiple teams, or carries significant risk.
2. **Gather context:** record problem, requirements, constraints, and relevant evidence.
3. **Compare alternatives:** document genuinely viable options with pros and cons.
4. **Propose decision:** state chosen option, rationale, and projected consequences.
5. **Review and approve:** invite appropriate architecture, security, operations, or impacted team owners.
6. **Store with change:** merge the ADR alongside or prior to implementation per organizational workflow.
7. **Link and track:** update related READMEs, issues, or runbooks; track follow-up tasks.
8. **Revisit when context shifts:** create a superseding ADR when key assumptions or requirements no longer hold.

```mermaid
flowchart TD
    A[Spot decision with long-term impact] --> B[Record context and constraints]
    B --> C[Compare options]
    C --> D[Propose ADR]
    D --> E[Review and approve]
    E --> F{Approved?}
    F -- Not yet --> G[Revise proposal or mark Rejected]
    G --> C
    F -- Yes --> H[Merge ADR and implement]
    H --> I[Link code, pipelines, and runbooks]
    I --> J{Context changed?}
    J -- Yes --> K[Create superseding ADR]
    K --> H
    J -- No --> I
```

Not every change needs an approval committee. Review scope should match the decision's impact. A minor module change may only need the module owner as reviewer; decisions affecting production data, administrative privileges, or shared architecture require the appropriate accountable parties.

## Example: State Backend Decision

Suppose a team is using local state on an engineer's machine. When multiple people and pipelines need to co-manage production, the team weighs:

- Continuing local state and designating one person to run apply.
- Moving to a remote backend with encryption, access control, and locking.
- Using a centralized execution service managing state and apply permissions.

The ADR needs to record collaboration context, risk of state overwrites, audit requirements, recovery capability, and permission models. Choosing a remote backend carries consequences such as storage cost, identity setup, locking, backups, and recovery procedures. Choosing a centralized execution platform requires evaluating state storage location, platform admin permissions, and exporting audit evidence.

After the decision, implementation must reflect the choice: backends are configured, access permissions granted, pipelines use appropriate identities, and runbooks describe lock handling or recovery. The ADR records rationale and consequences; operational artifacts record execution steps.

## Common Mistakes

- **Recording only the choice without rationale.** Readers do not know which requirements drove the design and struggle to evaluate when context changes.
- **Turning every minor detail into an ADR.** Too many records dilute findability of key decisions; use comments or READMEs for local choices.
- **Omitting trade-offs.** Every decision has consequences; listing only pros creates misleading expectations.
- **Failing to update old decision statuses.** Readers may continue following guidance already superseded.
- **Storing ADRs outside the change flow.** Docs easily drift out of sync with code if not reviewed alongside implementation.
- **Confusing ADRs with enforced policies.** ADRs explain decisions; policies and pipelines actually check or enforce rules.
- **Putting secrets in decision docs.** Markdown in Git can be cloned and retained in history long-term; keep credentials out of ADRs.
- **Omitting scope and owners.** Readers cannot tell which environments, teams, or resources a decision applies to.
- **Editing history without leaving a trail.** When decisions change, create a superseding record and preserve links to the prior decision.

## Self-Check Exercise

A team wants to change its IaC repository structure: moving from one directory for all environments to shared modules and separate directories for development, staging, and production. This decision impacts state splitting, access permissions, and pipelines.

Draft an ADR outline addressing these questions:

1. What is wrong with the current structure? What evidence exists of duplication, drift, or permission risks?
2. Which options were weighed: keeping as-is, splitting directories per environment, splitting repositories, or combining with shared modules?
3. What are the selection criteria: reuse, blast radius, permissions, release speed, reviewability, or maintenance cost?
4. What consequences does the chosen option have for remote state, dependencies, pipelines, and migrating existing resources?
5. Who needs to review and approve? When does the decision take effect?
6. When should the decision be revisited, such as when team count or platforms grow?

A complete ADR needs to state both benefits and trade-offs, while linking to the implementation pull request. Once the new structure is adopted, READMEs can guide how to add environments; runbooks describe state move steps; policies check mandatory requirements. Documents hold distinct roles while reflecting one agreed decision.

When an IaC change has long-term impact, record **context, options, rationale, and consequences** alongside source code history. A short, clear, well-maintained ADR helps others understand design intent, review changes with evidence, and keep operating infrastructure without relying on the original creator's memory.
