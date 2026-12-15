# Architecture decision record

## 1. Lesson objectives and scope

An **Architecture decision record (ADR)** is a record of a significant architectural decision together with its context, considered options, rationale for selection, and consequences.

For security, ADRs help answer:

- Why place permission checks in this component?
- Why choose this identity source or secret management approach?
- Which options were rejected and due to which constraints?
- Which risks does the decision reduce, and which new dependencies does it create?
- Based on which requirements and evidence is implementation verified as suitable?
- When conditions change, where must the decision be revisited?

In the **Security architecture** chapter of the security requirements module, ADRs bridge information security objectives, threat models, measurable requirements, and system organization.

After this lesson, you can write a self-contained ADR, compare options with substantiation, manage decision status, and link decisions to authentication, authorization, data, logging, and recovery.

The IDs, roles, dates, and thresholds in examples are **illustrative data**, not real system decisions or test results.

## 2. What does an ADR record?

### 2.1. Decision and rationale, not just a solution name

A sentence such as:

> Use a centralized authorization service.

is insufficient as a useful ADR. Readers also need to know:

- Which functions and data are being protected.
- Permission rules and permission-change conditions.
- Why current mechanisms fall short.
- Alternative ways to meet the objective.
- Latency, availability, and operational constraints.
- What happens when the authorization service fails.
- Which parts require verification and monitoring.

An ADR need not contain every system detail, yet needs enough context for someone absent from the discussion to understand the choice.

### 2.2. Distinguishing from other documents

| Document | Primary question | Relationship to ADR |
|---|---|---|
| Security requirements | What must the system guarantee, under what conditions? | Basis and conditions the decision must satisfy |
| Threat model | What can cause harm, via which paths, with what consequences? | Explains risks and treatment goals |
| Architecture diagram | How are components and relationships organized? | Illustrates results or scope of the decision |
| Interface specification | How are data, actions, and errors exchanged? | Implements relevant contracts |
| Runbook | What do operators do when situations occur? | Realizes operational consequences |
| Test report | What was tested and what were the outcomes? | Provides evidence, not selection rationale |
| Risk acceptance or exception record | Who permits proceeding with untreated parts, under what conditions? | Links to decision limits when needed |

An ADR does not by itself alter a requirement or grant waivers. If an option requires deviation, record it clearly and link to proper-authority decisions per project governance.

### 2.3. An accepted decision differs from verified implementation

States may look like:

- Decision: accepted.
- Implementation: incomplete.
- Verification: no evidence yet.
- Current risk: not yet reduced by parts still in planning.

Never use an ADR's "Accepted" status as proof a mechanism is deployed or requirements are met.

Similarly, a running configuration does not prove it meets the decision's exact goal. Link design, implementation, and verification statuses together.

## 3. When should an ADR be created?

### 3.1. Decisions worth recording

A decision usually warrants an ADR when it:

- Creates or alters trust boundaries.
- Defines identity, permission, or secret sources.
- Has multiple options with differing consequences.
- Is hard to change or affects many components.
- Significantly affects confidentiality, integrity, or availability.
- Creates new dependencies for detection, response, or recovery.
- Needs rationale preserved to avoid repeating debates or accidentally reversing choices.

For example:

- Whether resource permissions are checked at the gateway or business service.
- How background jobs retain initiator context.
- Which store holds keys and who may use or export them.
- Which audit data is logged, through which flow, and how it is protected.
- How strictly backups are separated from routine operational permissions.
- Which mechanism ensures approval decisions bind to the exact version.

### 3.2. Do not turn every change into an architectural decision

Renaming variables or applying already-specified configs may not need separate ADRs. If an action changes assumptions, permissions, or scope, re-evaluate.

ADR length should match complexity. A small decision can be brief, yet must not omit rationale or consequences merely to fit one page.

One ADR should focus on one cohesive decision. Mixing identity, logging, backups, and UI into unrelated choices warrants splitting or cross-linking records.

## 4. Sections of a useful ADR

| Section | Required content | Check question |
|---|---|---|
| ID and title | Stable ID, name stating the decision | Is it clear what is being decided? |
| Status and version | Proposed, accepted, superseded, or team-defined status | Can decision status be confused with deployment status? |
| Scope | Functions, data, environments, and exclusions | Where does the conclusion apply? |
| Context | Problem, current state, actors, constraints, and changes | Why decide now? |
| Drivers and requirements | Objectives, risks, mandatory criteria | What must the choice guarantee? |
| Options | Feasible choices and their conditions | Are comparisons fair under identical assumptions? |
| Decision | Specific choice, scope, and conditions | Do implementers know what to build? |
| Rationale | Why this option fits better in this context | Is it backed by verifiable evidence or reasoning? |
| Consequences | Benefits, ops costs, dependencies, and new risks | What becomes harder or requires extra work? |
| Verification | Requirements, tests, evidence, and accountable owners | How will implementation pass? |
| Residual risk | Unhandled parts, unknowns, and decision authority | Are limits hidden? |
| Review triggers | Changes or thresholds invalidating the decision | When must it be re-evaluated? |
| Links | Threat models, requirements, related records, evidence | Is bidirectional tracing possible? |

Record proposers, participating roles, and decision-makers per project governance. Do not assume one individual holds authority for all business consequences.

### 4.1. Minimal Markdown template

The template below is illustrative lesson content:

```markdown
# ADR-XXX: Concrete decision

- Date and version:
- Decision status:
- Scope:
- Decision-maker or role:

## Context
Problem, assets, risks, assumptions, and constraints.

## Requirements and criteria
Requirement IDs, mandatory conditions, verifiable targets.

## Options
Choices, advantages, limits, and conditions.

## Decision and rationale
What is chosen, where applied, why suitable.

## Consequences
Extra work, dependencies, risks, and operational impacts.

## Verification
Enforcement points, tests, evidence, and responsibilities.

## Review triggers
Changes or signals requiring review.

## Links
Threat model, requirements, evidence, and related decisions.
```

Implementation and verification sections can be added, yet kept separate from the decision's status.

### 4.2. Recording unknowns explicitly

If load has not been measured or recovery not drilled, record that as work needing verification. Do not turn "expected to meet" into "met".

An assumption should have provenance, impact level, and owner. For example:

> Assumes the permission service can supply state fresh enough to meet revocation bounds. End-to-end chain verification is needed before marking the requirement met.

## 5. From risks and requirements to options

### 5.1. Start with the problem, not the product

A useful context statement:

> Users can lose permissions while export jobs are queued or running. Checking only at job creation does not guarantee recipients still hold permissions when downloading files.

This context leads to requirements and options. Saying "need to use a new technology" does not explain the protection goal.

### 5.2. Distinguishing mandatory constraints from selection criteria

**Mandatory constraints** are conditions options must meet within decision scope, such as:

- Never serve data outside assigned scope.
- Revocation takes effect across all result-delivery paths within confirmed limits.
- Never log tokens or full personal data.
- Never restore revoked permissions.

**Selection criteria** compare options meeting mandatory constraints: complexity, performance, observability, recoverability, operations, and changeability.

Never let convenience or low cost let an option violating mandatory constraints pass. Changing a constraint is a separate decision under proper authority, not a weighted-score trade-off.

### 5.3. Comparing under identical assumptions

Use the same data scope, load, timeframes, permission sources, and failure conditions when comparing.

Do not describe the preferred option in an idealized state while framing alternatives in an unnecessarily weak config. If an option works only with an added revocation mechanism, include that mechanism and its consequences.

If scoring tables are used, explain criteria and meaning. Ordinal scores are not exact probabilities or risk-reduction percentages.

## 6. Managing status and decision history

### 6.1. Illustrative lifecycle

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted: Selected per project authority
    Proposed --> Rejected: Proposed option not selected
    Accepted --> Superseded: Linked superseding decision exists
    Accepted --> Deprecated: No longer recommended for new adoption
```

Status names may differ across teams. Explain conventions, especially differences among:

- **Proposed:** under review.
- **Accepted:** decision chosen for scope.
- **Rejected:** proposal not chosen.
- **Superseded:** another decision replaces it.
- **Deprecated:** no longer recommended for new use under stated conditions, though existing deployments may still need handling.

Implementation and verification lifecycles must be tracked separately. An Accepted ADR may still have unfinished work.

### 6.2. Preserving historical rationale when decisions change

Never rewrite old decisions' rationale as if the team always chose the new option. For significant changes, create a superseding decision with bidirectional links:

- Which decision the new one supersedes.
- Why conditions changed or old assumptions failed.
- Migration scope.
- Status of deployments still using the old option.
- Exit conditions and evidence for completing migration.

Typos, added links, or new evidence can follow team version control. Not every edit needs a new ADR, yet historical honesty must remain intact.

### 6.3. ADRs written after decisions occurred

Sometimes an undocumented past decision needs recording. In that case, state it is a retrospective record, list available basis, and note unknowns.

Never invent fake approval dates or decision-makers to make records look complete. If authority or rationale is unclear, record questions needing verification.

## 7. Example: permissions for report export jobs

### 7.1. Context

A learning platform exports reports containing learner results and identifiers. Previously the API built reports synchronously. The new design uses queues and workers for long-running jobs.

Users may export only data within their assignments. Permissions can change while:

- The job is queued.
- The worker is reading data.
- The file is created yet undownloaded.
- The user still holds an old session or download reference.

A single check at job creation does not establish permissions at those later moments.

### 7.2. Assets and threat paths

| ID | Scenario | Consequence |
|---|---|---|
| R-ADR-01 | Job initiator or scope trusted from self-asserted data | Worker reads data beyond requester's rights |
| R-ADR-02 | Revoked user still downloads previously generated results | Data exposure post-revocation |
| R-ADR-03 | Tokens or report contents copied into queues, logs, or error tools unnecessarily | Opens additional leak paths |
| R-ADR-04 | Permission source unavailable yet system allows pass-through | Dependency failure turns into access right |
| R-ADR-05 | Restoring old backup revives sessions or permissions | Reopens closed access |

These are example scenarios, not confirmed findings in a real system.

### 7.3. Decision scope

The decision must explain:

> How are initiator context and permissions maintained and checked across the API, queue, worker, and download API?

It does not select every login protocol, encryption algorithm, or retention policy. Those may be foundational requirements or related decisions.

However, the ADR must state critical dependencies. Do not omit permission sources, caches, or download paths if they determine revocation-target compliance.

## 8. Requirements and criteria for the example

Requirements carry IDs for linking; this is illustrative scope, not a complete spec for all functions.

| ID | Critical requirement | Verification criteria |
|---|---|---|
| REQ-ADR-01 | Job subject must come from verified identity; do not trust self-asserted user IDs | Modifying initiator field cannot create jobs under another identity |
| REQ-ADR-02 | Report data and fields must match current permissions of initiator and recipient | Out-of-assignment or post-revocation requests deliver no out-of-scope data |
| REQ-ADR-03 | After revocation at authoritative source, all result-delivery points enforce within at most 5 minutes | Measure across sessions, download refs, and caches at job stages |
| REQ-ADR-04 | Exports must be protected at rest, in transit, and on access per policy; never public | Inspect storage locations, download paths, and direct unauthorized access |
| REQ-ADR-05 | Audits for creation, processing, download, and revocation include subject, resource, time, and outcome; omit secrets or full reports | Inspect fields, error paths, and event-delivery latency within 5 minutes |
| REQ-ADR-06 | Recovery does not reactivate unverified rights or sessions | Drills with post-backup changes; test old paths |

Permission sources and revocation timestamps must be defined. The 5-minute bound excludes time before an account compromise is detected unless a separate requirement covers that.

Business data recovery targets in the example are RPO at most 15 minutes and RTO at most 60 minutes for the agreed primary-store loss scenario.

- **RPO:** target acceptable data-loss window prior to the incident.
- **RTO:** target recovery duration; measured here from incident declaration until valid flows operate with verified data and permissions.

Requirements are conditions needing verification. Picking an architecture capable of complying is not yet evidence of compliance.

## 9. Comparing options

### 9.1. PA-1 — Check only at job creation

API checks permissions and writes scope into the job. Worker processes using that info; download path uses a 30-minute reference without re-checking rights.

Advantages in the hypothetical design:

- Simpler flow.
- Fewer permission queries later.
- Jobs depend less on permission source at runtime.

Limits:

- Permissions can change after job creation.
- Valid references do not reflect current rights.
- This configuration lacks mechanisms guaranteeing 5-minute revocation.
- Stale data inside jobs can be mistaken for current authority.

In this configuration, the option fails REQ-ADR-03 and must not be chosen merely for implementation convenience.

If different revocation and re-check mechanisms are added, that becomes a modified option needing fresh description rather than keeping old conclusions.

### 9.2. PA-2 — Keep authoritative context and re-check

API extracts subject from authn, creating scoped jobs. Worker reconciles permissions against authoritative source before needed operations. Download API checks recipient and permissions on results before delivery.

When mandatory conditions cannot be verified, hold or deny per policy without auto-allowing. Caches and sync delays, if any, must stay within end-to-end revocation bounds.

Advantages:

- Permissions at time of use are explicitly established.
- Download path has a revocation enforcement point.
- Avoids pushing full user tokens into queues by default.
- Decisions trace clearly by job and permission source.

Consequences:

- Increases dependency on the permission source.
- Needs specs for failure handling, retries, caching, and consistency.
- Needs query-load measurement and operational capacity checks.
- Needs multi-stage testing rather than checking only at creation.

Compliance capability is a design argument, still requiring evidence.

### 9.3. PA-3 — Scoped, time-bounded delegated permissions

Jobs carry a delegated permission mechanism bounded by action, resource, and audience, with expiration and suitable revocation handling. Result delivery must still satisfy recipient permissions and end-to-end goals.

Potential advantages:

- Scope is explicitly represented in delegation material.
- Some processing points can verify per chosen mechanism.
- Can limit blast radius if designed properly.

Consequences to resolve:

- Managing issuance, keys, or verification sources.
- Exact purpose and audience binding.
- Preventing reuse or privilege expansion beyond design.
- Expiration, revocation, latency, and job lifecycle.
- Protecting material if delegation tokens are usable secrets.

Signed material does not automatically guarantee revocation or payload confidentiality. This option can work, yet requires additional dedicated design and evidence.

### 9.4. Qualitative decision matrix

| Criterion | PA-1 as described | PA-2 | PA-3 |
|---|---|---|---|
| Permission changes while queued | Not handled completely | Has re-check points | Depends on delegation and revocation mechanisms |
| Revocation max 5 minutes | No compliant mechanism | Can meet if whole chain is designed and tested to pass | Can meet if lifecycle and revocation are designed and tested to pass |
| Runtime dependencies | Fewer on permission source | Permission source and cache rules | Issuer, verification, and related state |
| New operational work | Less initially yet leaves gaps | Monitoring permission source, latency, and failures | Managing delegated rights and verification components |
| Selection basis in example | Rejected for failing constraints | Selected to fit permission mechanism assumed already in system | Not selected; needs extra design if context demands |

The table contains no real performance measurements or costs. Never present qualitative reasoning as a completed benchmark.

## 10. Complete illustrative ADR

The section below is a hypothetical record illustrating structure and reasoning. It makes no decision for any real system.

### 10.1. Identification and status

**ADR-014: Time-of-use permission checks for asynchronous export jobs**

- Date: 2026-01-15, illustrative date.
- Decision status: **Accepted**, assumed chosen per scenario governance.
- Scope: job creation, worker, export store, and all report-delivery paths of the examined feature.
- Decision roles: architecture team and data owner in the hypothetical project, within defined authority.
- Implementation status: unconfirmed in illustrative record.
- Verification status: requires evidence per requirement before concluding met.

Accepting an architectural choice does not replace release decisions or requirement verification.

### 10.2. Context

Reports are generated via queues to support long-running jobs. Users may lose permissions after creating requests. Workers hold a technical identity serving multiple scopes, while report data contains learner identifiers.

Primary harm paths are:

- Jobs carrying unauthorized subjects or scopes.
- Stale rights inside jobs treated as current rights.
- Download paths or caches continuing to serve data post-revocation.
- Authn and report data copied unnecessarily into observability systems.
- Restoring old backups reopens permissions.

An entitlement management source is assumed available as a usable component in design. Its load capacity, freshness, and recovery still need verification.

### 10.3. Governing requirements

REQ-ADR-01 through REQ-ADR-06 are the basis. Especially critical conditions:

- Subjects come from authn mechanisms, not self-asserted fields.
- Initiators and recipients access only permitted scopes.
- Revocation enforces across all result-delivery paths within at most 5 minutes.
- Never make exports public or copy secrets into audits.
- Never use recovery to reactivate unverified permissions.

Never use implementation convenience to drop any of these conditions.

### 10.4. Decision

Select PA-2 with the following terms:

1. **API creates authoritative context.** Subject derives from authn results. Action and scope are checked before creating the job.
2. **Jobs retain needed references and data.** Queues accept only from allowed identities. Workers check contract and job provenance; never treat self-asserted fields as permission proof.
3. **Worker checks scope at time of use.** Worker technical permissions do not expand requester permissions. Data queries follow validly determined scope.
4. **Download API checks recipient permissions.** Having a file or knowing a reference does not mean download permission. Legacy, new, and cached paths must all meet revocation goals.
5. **Permission-source failures create no new permissions.** Jobs may wait, retry under control, or be denied per concrete policy; never deliver data when mandatory conditions are unverified.
6. **Protect copies and evidence.** Files, temp data, events, and references have matching lifecycles, access rights, and protection policies.
7. **Recovery must apply current state.** Never automatically use old permissions or sessions merely because they appear in backups.
8. **Time bounds must be verified end-to-end.** If caching or sync exists, latency budgets and evidence must prove the 5-minute bound holds.

The ADR selects strategy and responsibility boundaries. Job contracts, permission interfaces, error handling, and specific configs are detailed in linked versioned docs.

### 10.5. Rationale

PA-1 as described lacks mechanisms meeting 5-minute revocation. PA-3 could comply yet needs extra design for delegated rights, verification sources, and lifecycles.

PA-2 fits the scenario's assumption of an existing shared entitlement source that business points can call or check against. It clarifies permissions at processing and delivery time while reducing the need to distribute user tokens into queues.

This choice does not rest on claims of measured superior performance. Load, latency, and failure behavior are verification work.

### 10.6. Positive consequences

- Clear permission enforcement points across stages.
- Revocation testable across the entire chain.
- Easy correlation among subjects, scopes, and outcomes in audits.
- Service permissions clearly separated from business permissions.
- Legacy data paths must be inventoried explicitly instead of lingering outside the model.

### 10.7. Consequences and follow-on work

- Increases dependency on permission-source correctness and availability.
- Requires handling failures, timeouts, retries, and queued job states.
- Requires measuring query load and latency under approved usage levels.
- Requires configuring caches and sync delays within end-to-end budgets.
- Requires controlling recipients and export file lifecycles.
- Requires current-state sources or re-confirmation plans post-recovery.
- Requires verifying job sources so workers do not trust unauthorized data.

If the permission source is down, some protected operations may pause. This is an availability consequence for business and ops to review, never hidden behind an allow-access branch.

### 10.8. Transition and rollback

Plans must cover:

1. Define subject, scope, and state contracts.
2. Implement checks at API, worker, and download points.
3. Inventory legacy download paths, links, and caches using old mechanisms.
4. Verify revocation across all paths before concluding scope met.
5. Migrate with managed scope and monitor conditions.
6. Retire legacy paths when unneeded, retaining evidence and data per policy.

Rolling back to a path failing revocation limits is not automatically valid. Rollback plans must keep security constraints, such as holding jobs or pausing unverified deliveries per confirmed plan.

Never merely write "rollback to previous version" while ignoring that the prior version had an unchecked 30-minute download path.

### 10.9. Verification and monitoring

Required evidence:

- Testing subjects cannot be spoofed inside jobs.
- Role-based scope and data-field matrices.
- Revocation while queued, running, and post-file creation.
- Testing legacy download paths, references, and caches.
- Losing permission source and observing hold, deny, or retry behavior.
- Verifying exports are non-public and data protected per policy.
- Checking audits for complete fields, latency, and absence of secrets.
- Recovery drills with permissions changed after backup points.

Operational indicators must tie to conditions: permission-source errors, revocation enforcement latency, job backlogs, scope errors, audit-forwarding errors, and config drift. Each actionable indicator needs a measurement source, recipient, and handling path.

### 10.10. Residual risks and review triggers

Residual risks include:

- Sessions used before revocation events are recorded.
- Legitimately downloaded data shared outside the system.
- Compromised permission sources or service identities.
- Edge cases absent from tests.
- Shared dependencies affecting applications and recovery simultaneously.

Revisit the decision when:

- The 5-minute limit cannot be proven under real load or architecture.
- The permission source fails confirmed availability needs.
- Adding new download paths, caches, or providers.
- Expanding data, user groups, or organizational scope.
- Jobs must process while unable to reach the permission source.
- Incidents or evidence invalidate critical assumptions.

Reviewing may lead to implementation adjustments under the same decision or a superseding ADR, depending on change scale.

## 11. Tracing decisions to evidence

### 11.1. Link chain

```mermaid
flowchart LR
    R["Risks and objectives"] --> Q["Security requirements"]
    Q --> A["ADR and chosen option"]
    A --> C["Components and configs"]
    C --> T["Verification tests"]
    T --> E["Evidence and limits"]
    E --> V["Residual risks and review triggers"]
    V --> A
```

The chain helps find rationale and status. A downstream artifact does not automatically prove upstream artifacts are complete.

### 11.2. Illustrative link table

| Risk | Requirements | Decision content | Required evidence |
|---|---|---|---|
| R-ADR-01 | REQ-ADR-01, REQ-ADR-02 | API sets subject; worker checks provenance and scope | Test spoofing subjects, scopes, and service rights |
| R-ADR-02 | REQ-ADR-03, REQ-ADR-04 | Check recipient and permissions at result delivery | Measure revocation across all download paths, links, caches |
| R-ADR-03 | REQ-ADR-04, REQ-ADR-05 | Limit data in jobs, files, and audits | Inspect storage, event fields, and failure paths |
| R-ADR-04 | REQ-ADR-02, REQ-ADR-03 | Failures do not auto-allow; controlled retries | Test permission-source loss and job states |
| R-ADR-05 | REQ-ADR-06 | Verify current permissions post-recovery | Drills from old backups testing revoked rights |

Requirement IDs and evidence must bind to exact versions. Never use a generic link like "security tested" in place of scope-specific results.

## 12. Reading implementation and verification status

### 12.1. A hypothetical set of results

Results below only teach how to interpret:

| ID | Hypothetical observation | Properly scoped conclusion |
|---|---|---|
| E-ADR-01 | Editing initiator field does not change subject; out-of-scope access denied in tested cases | Partially supports REQ-ADR-01 and REQ-ADR-02 |
| E-ADR-02 | New download API enforces revocation in 3 minutes | New path meets bound under test conditions |
| E-ADR-03 | One legacy download path still serves at minute 8 | REQ-ADR-03 not yet met across full scope |
| E-ADR-04 | Audits reach central store in 3 minutes without test secret strings | Supports tested part of REQ-ADR-05 |
| E-ADR-05 | No permission-recovery drill yet | Insufficient evidence for REQ-ADR-06 |

The ADR can remain Accepted because the strategy is not replaced. Yet implementation is non-compliant overall and all requirements cannot be declared met.

### 12.2. Do not use document labels to close gaps

Appropriate conclusion:

> The decision to check permissions at time of use remains in effect. However, a legacy download path fails revocation and permission recovery is unverified. Resolve those items before concluding deployment scope satisfies relevant conditions.

Insufficient conclusion:

> ADR is Accepted so security design is complete and ready to release.

If new findings show the strategy itself cannot meet requirements in real context, revisit the ADR rather than patching minor issues endlessly.

### 12.3. Credibility and limits

Evidence must state:

- Version and environment.
- Tested paths, data, and permission groups.
- Load, timing, and dependencies.
- Untested or unobserved areas.
- How results relate to requirements.

One pass does not prove all conditions pass. One failure also needs root-cause analysis: incomplete implementation, misconfiguration, false assumption, or unsuitable strategy.

## 13. Maintaining ADRs as systems change

### 13.1. Identifying the type of change

| Situation | Appropriate handling |
|---|---|
| Wording edits without changing decision | Update with history per team convention |
| Adding verification results | Link evidence and status, preserving scope |
| Implementation diverges unintentionally | Log deviation, assess risk, and remediate |
| A key assumption no longer holds | Re-examine choice and conditions |
| Choosing a different strategy | Create superseding ADR and link old decision |
| Old option remains in some environments | Track migration by scope; do not treat all as changed |
| Related function or asset retired | Record closure and handle remaining items |

An unaccepted superseding proposal does not make an active decision Superseded.

Once a new decision is accepted, documentary supersession still needs an execution plan. ADR status does not automatically migrate data, change permissions, or remove legacy paths.

### 13.2. Linking to code and config changes

A change should point readers to:

- Which ADR explains the choice.
- Which requirements must be preserved.
- Which flows and components are impacted.
- Which evidence needs updating.
- Which risks or assumptions need review.

No need to copy entire ADRs into every change. Nor rewrite ADRs for minor edits when decisions, scopes, and assumptions stay intact.

If changing a cache parameter strips revocation bounds of basis, it is no longer a harmless detail. Evaluate it against the decision's requirements and rationale.

### 13.3. Maintaining review triggers

Review triggers should be specific enough to recognize:

- Data or user scope exceeds assumptions.
- New data-delivery paths added.
- Dependency latency or failures exceed confirmed bounds.
- Drill outcomes fail targets.
- New evidence shows controls do not work as expected.
- Providers or governance models change.

Triggers need owners. An item saying "review as needed" tells neither who nor what initiates work.

## 14. Protecting and assessing record quality

### 14.1. ADRs can contain sensitive information

Details like permission boundaries, recovery paths, control limits, and unverified assumptions carry value for unauthorized parties.

Define:

- Who can read, edit, and decide.
- How history is preserved and out-of-process edits detected.
- What information is shared externally.
- How redacted copies are produced if publication is needed.
- Lifecycle of records and related evidence.

Never put passwords, tokens, private keys, or unnecessary real personal data into ADRs. References to managed sources usually fit better than secret values.

If someone modifying security controls can also alter decision history and evidence tracelessly, accountability weakens. Manage permissions and history matching impact.

### 14.2. Quality assessment questions

- Does the title clearly state the decision instead of just naming a technology?
- Can readers understand why a decision was needed?
- Are scope and uncovered areas clear?
- Do mandatory requirements have IDs or content clear enough to verify?
- Are options compared under identical conditions?
- Does rationale separate measurements, assumptions, and opinions?
- Do consequences include failures, operations, recovery, and new risks?
- Are verification paths and accountable owners stated?
- Are review triggers recognizable?
- Is decision status separated from implementation and testing?

Quality does not lie in length or option count. A short, well-substantiated record helps more than a long one failing to explain the choice.

## 15. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| ADR states only a solution name | Unclear why chosen or when to change | Record problem, requirements, choice, and consequences |
| Missing scope | Decision applied beyond basis | State functions, data, environments |
| Chosen option always described ideally | Unfair comparison | Use identical assumptions and conditions |
| Convenience outweighs security constraints | Non-compliant option treated as passing | Check mandatory conditions before comparing |
| Using planned work as evidence | Downplays risk before implementation or testing | Separate plans, execution, and verification |
| Accepted means all requirements met | Masks technical gaps | Track separate statuses and link outcomes |
| Listing only benefits | Operators miss new dependencies or failures | Record consequences, failure behavior, and recovery |
| Omitting rollback description | Reverting to old path loses protection | Keep security constraints in transition plans |
| Rewriting old rationale into new choice | Loses history and rationale for remaining deployments | Create linked superseding decisions |
| Every tiny tweak spawns a new ADR | Noise obscures major decisions | Separate implementation details from strategy shifts |
| Nobody monitors assumptions | Decisions rest on invalidated facts | Assign ownership and review signals |
| Putting secrets into records | Creates new leak vectors | Use synthetic data and references |

## 16. Practice exercise

A document portal has a gateway and a business API. The gateway knows identity and general roles. The API knows which group each document belongs to. Users can switch groups, and permissions must revoke within at most 5 minutes.

The team is considering:

- Checking roles only at the gateway.
- Checking identity at entry and document permissions at the API.
- Issuing scoped access grants for document-serving points to verify.

Tasks:

1. Write the problem statement and decision scope.
2. State assets, rules, and two threat scenarios.
3. Separate mandatory constraints from comparison criteria.
4. Describe all three options under identical assumptions.
5. Select one option and explain with verifiable rationale.
6. Record at least one availability consequence and one operational consequence.
7. Write requirements for permission source, output data, and audits.
8. Define revocation tests across caches or download paths.
9. Set review triggers and owners.
10. Describe how to supersede the ADR if the option fails real load targets.

Then, suppose results show:

- Primary API enforces revocation in 3 minutes.
- A secondary download path still accepts after 12 minutes.
- No permission-recovery result exists yet.

Record decision status, implementation status, and verification conclusion separately. Explain why Accepted status cannot dismiss failing results.

A suitable context paragraph might read:

> General roles at the gateway lack full document–group relationships. The system must decide where resource permissions are checked, how permission freshness is kept, and behavior when the permission source fails. All options must meet revocation goals across every data-delivery path.

Self-check:

- Can someone else understand the choice without hearing the meeting?
- Was any option rejected via a weak config without fair evaluation?
- Are any stated numbers actually just assumptions?
- Do rollback plans preserve security requirements?
- Does evidence match exact versions and access paths?
- Do residual risks have assigned monitoring responsibility?
- Do new decisions preserve history and migration scope?

## 17. Key takeaways

ADRs capture architectural decisions alongside context, options, rationale, and consequences. In security design, they must connect to assets, threats, measurable requirements, and suitable evidence.

Decision status does not substitute for implementation or verification status. A useful ADR keeps limits, dependencies, residual risks, and review triggers clear while preserving historical rationale as systems evolve.
