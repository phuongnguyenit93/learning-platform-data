# Separation of duties

## 1. Lesson objectives and scope

**Separation of duties (SoD)** is the principle of dividing conflicting responsibilities or permissions so that a single subject cannot independently complete an entire chain of high-consequence actions requiring control.

For example, a person preparing a results sheet may edit the draft, but must not self-approve that same sheet for publication. A publishing service may act only on a version that has passed a valid decision.

In the **Security architecture** chapter of the security requirements module, SoD must move beyond the slogan "have someone cross-check" into:

- Conflicting tasks and permission combinations.
- Scopes of resources, transactions, and time.
- Rules for identity and independence.
- Enforcement mechanisms at permission-granting and action-execution points.
- Auditing, exception handling, recovery, and testing evidence.

After this lesson, you can choose appropriate separations, describe approval flows, write measurable requirements, and identify paths that can bypass the mechanism.

The roles, timeframes, and counts in examples are **illustrative conventions** that must be validated against business consequences and threat models.

## 2. What problem does SoD solve?

### 2.1. Preventing one permission from becoming the entire decision chain

A high-consequence action typically involves multiple tasks:

1. Create or edit content.
2. Propose execution.
3. Review and decide.
4. Execute.
5. Record and inspect post-execution.

If the same subject can create content, self-approve, execute, and delete audit trails, a single mistake or identity compromise can traverse the entire chain without an independent boundary.

SoD can reduce:

- Abuse of permissions by legitimate users.
- Undetected erroneous operations before consequences occur.
- The blast radius of a compromised identity.
- Self-granting permissions followed by self-execution.
- Tampering with both data and investigative evidence.

SoD does not guarantee approvers always catch errors and does not eliminate collusion. Those limits must be evaluated separately.

### 2.2. Distinguishing from related principles

| Concept | Focus | Relationship to SoD |
|---|---|---|
| Least privilege | A subject has only the permissions needed for its task | May still give one person the entire chain if tasks are bundled too broadly |
| Role-based access control | Grant permissions via responsibility groups | Needs additional rules preventing one person from holding or using conflicting roles |
| Maker–checker | One party prepares, another inspects and decides | One way of applying SoD |
| Dual control | An action requires independent participation per defined rules | Must specify how many subjects are needed and what they do |
| Split knowledge | Dividing knowledge or secret components | Does not by itself replace separating permissions in business workflows |
| MFA | Verifying identity with multiple factors | One person using multiple factors is still one person |

Two login steps, two passwords, or two button clicks do not automatically create two independent parties.

Also distinguish "one maker and one approver" from "one maker and two independent approvers". These two policies require different total numbers of subjects; requirements must specify whether the maker counts toward that number.

## 3. Static separation and dynamic separation

### 3.1. Static separation by granted permissions

**Static separation** prevents a subject from simultaneously holding conflicting roles or permissions within a defined scope.

For example:

> A permission policy administrator must not simultaneously hold the results approver role in the same production environment.

Enforcement may sit in the entitlement system, group management, or role-approval workflow.

Its advantage is preventing conflicting combinations early. Its limitation is potentially reducing flexibility if conflict scopes are defined too broadly.

Do not check only directly assigned role names. Effective permissions can come from nested groups, inheritance, delegation, secondary accounts, or integrated systems.

### 3.2. Dynamic separation by actual actions

**Dynamic separation** controls the use of conflicting duties by context, such as session or transaction. In this lesson's example, the focus is on transactions and content versions.

For example:

> A person may hold both editor and approver permissions, but must not approve a result batch that they themselves created or edited.

That person can approve another batch if permissions and conditions are met. The mechanism must track who actually participated in each task, not just the currently selected UI role.

Switching sessions, switching active roles, or using a second account must not break the link to the same human when policy requires human independence.

### 3.3. Combining both approaches

| Constraint | Illustrative application |
|---|---|
| No simultaneous policy admin and business approval | Checked at permission grant and effective-permission review |
| No self-approval of a batch one edited | Checked against transaction participant history |
| Only the publishing service writes to the released area | Restrict execution identity |
| Application operators cannot delete collected audit logs | Separate permission domains and test actual operations |

How they are combined depends on risk, headcount, scale, and operational capability. Do not assume every task must be separated to a distinct person.

## 4. Defining conflicts precisely enough

### 4.1. Conflicts must have scope

The phrase "the creator cannot approve" needs clarification:

- Creator of which object?
- Does it include someone who edited the content?
- Evaluated per account or per human individual?
- Applied per class, organization, environment, or entire system?
- Applied across the whole lifecycle or only one transaction?
- When a new version is created, how is participant history preserved?
- Does delegation change conflict status?
- Does changing content after approval invalidate the old decision?

Vague rules can lead to two implementations both claiming compliance while producing different consequences.

### 4.2. Combinations to consider

| Task chain | Potentially conflicting combination | Consequences of concern |
|---|---|---|
| Publishing results | Editing content and approving the same batch | Self-approving unauthorized changes |
| Granting permissions | Requesting and self-approving one's own permissions | Self-expanding access capabilities |
| Deployment | Modifying artifacts and self-authorizing critical releases | Introducing unreviewed changes into an environment |
| Auditing | Modifying data and editing or deleting related evidence | Concealing actions |
| Recovery | Performing recovery and self-confirming all permission states | Reopening stale permissions without proper checks |
| Keys and data | One subject controls both key policy and all related data | Increases blast radius if that identity is compromised |

These are analysis points, not a blanket prohibition list across all systems. Separation levels need business and technical rationale.

### 4.3. Independence based on real identity

If policy requires two people, there must be a way to link accounts to corresponding individuals from an authoritative source. Two accounts belonging to one person must not count as two people.

For:

- **Service accounts:** must know which application controls them and which permissions are used.
- **Delegation:** must record delegate, delegator, scope, and expiration.
- **Emergency accounts:** must know who used them during which time window.
- **Permission groups:** must account for inherited and effective permissions.

Do not trust client-sent approver IDs or roles to determine independence.

An execution service is not automatically a "second approver". If policy requires human review, calling an additional service does not satisfy that policy.

## 5. Example: publishing a batch of learning results

### 5.1. Business objective

A platform allows preparing and publishing result batches for an assessment period. Published results affect learners, so the hypothetical organization requires:

- Someone prepares the content.
- Another authorized person reviews and approves.
- The service publishes only the approved version.
- All changes and decisions are traceable.
- Recovery does not revive invalid old decisions.

In this example, anyone who created or edited the batch's content is considered a preparer. They must not approve the same batch. Editing content after submission creates a new version and invalidates the decision made for the old content.

### 5.2. Illustrative roles

| Role | Allowed | Main restriction |
|---|---|---|
| EDITOR | Create, edit, and submit batches within assigned scope | Cannot approve batches they helped prepare |
| APPROVER | View and decide within authorized scope | Cannot self-approve, cannot edit content as part of a decision |
| PUBLISHER_SERVICE | Publish eligible versions | Cannot create approvals or alter content |
| POLICY_ADMIN | Propose and administer policies via separate process | Cannot simultaneously be APPROVER in the example's production scope |
| PLATFORM_OPERATOR | Operate, remediate, and recover per permissions | Does not inherently hold business approval authority |
| AUDITOR | Read evidence within granted scope | Cannot alter business data or delete evidence beyond permissions |

EDITOR and APPROVER can both be assigned to one person in this example, but dynamic constraints prohibit self-approving the same batch. Static constraints between POLICY_ADMIN and APPROVER apply separately.

The role table is not the entire policy. Class scope, assessment period, state, identity, and execution paths must also be added.

## 6. Designing flows and version bindings

### 6.1. Illustrative state diagram

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Submit version for approval
    Submitted --> Approved: Independent authorized person approves
    Submitted --> Rejected: Reject
    Rejected --> Draft: Edit into new version
    Submitted --> Draft: Change content or withdraw request
    Approved --> Draft: Content changes
    Approved --> Published: Service re-checks and publishes exact version
```

The diagram shows desired business conditions. Every state transition must have server-side checks, not rely solely on which buttons are displayed.

In the example:

- A version awaiting approval must not have its content silently altered.
- A decision applies only to the reviewed version and scope.
- A preparer cannot become independent by creating the next version of the same batch.
- If someone holding both EDITOR and APPROVER edits content via EDITOR rights, they are recorded as a preparer and cannot approve the same batch.
- Changing published content must go through a defined correction workflow, not direct draft-style edits.

Preserving participant history across versions is a choice of this scenario. An organization using a different rule must document its conditions and risks clearly.

### 6.2. Decisions must bind to reviewed content

If only "this batch is approved" is stored, an editor could alter content afterward and reuse the old decision.

The decision record must identify at least:

- Batch ID and business scope.
- Content version.
- Acting identity and corresponding person.
- Decision, timestamp, and permission conditions.
- Relevant policy version.
- Content reference or method to verify content was not altered.

Illustrative data example, containing no credentials:

```json
{
  "decisionId": "DEC-DEMO-017",
  "batchId": "RESULT-BATCH-042",
  "contentVersion": 7,
  "contentDigest": "DIGEST_OF_REVIEWED_CONTENT",
  "approverPersonId": "PERSON-B",
  "scope": "COURSE-A-ASSESSMENT-2",
  "policyVersion": "SOD-POLICY-3",
  "decision": "APPROVE"
}
```

A digest value helps detect content tampering when used properly, but does not by itself prove who approved or that the decision record was not modified. Integrity, write permissions, and the record's identity source must be protected.

If learner names, assessment periods, or record sets are part of the business decision, they must be inside the bound scope, rather than binding only a list of scores detached from context.

### 6.3. Re-checking before execution

In this scenario, the publishing service must verify:

1. The batch is in an eligible state.
2. Content and version match the decision.
3. The approver is not among the preparers per policy.
4. The approver holds corresponding authority at the publication check point per the designated permission source.
5. The decision has not been withdrawn or invalidated.
6. No policy change renders conditions invalid.
7. The job has not already executed in a way that causes duplicate consequences.

If permissions are revoked before publication, the system must act according to defined validity rules instead of looking only at the APPROVED status.

Allowing post-publication corrections does not mean deleting decision history. Evidence of conditions at execution time must be kept and a correction workflow used if issues are found.

### 6.4. Consistency under concurrent operations

Two simultaneous requests can turn a rule that is correct per step into an end-to-end failure:

- Approver reviews version 7.
- Someone else creates version 8.
- The system uses the decision for version 7 but publishes the current data, version 8.

The design must bind verification to the state transition and actual data written. Transactions, version checks, or architecturally equivalent mechanisms can be used.

Checking first and writing later without detecting changed data is insufficient to guarantee this condition.

Similarly, two duplicate publishing jobs must not create two unintended consequences. Idempotency and action-identification rules are required.

## 7. Threat paths to consider

| ID | Scenario | Weakness or condition to verify | Consequence |
|---|---|---|---|
| T-SOD-01 | One person uses two accounts to prepare and approve | Comparing account names without resolving to individuals | Self-approval under two technical identities |
| T-SOD-02 | Content is edited after approval | Decision does not bind version or scope | Publishing unreviewed data |
| T-SOD-03 | Calling API, file import, or worker to bypass approval | Control exists only in UI or one processing path | Completing chain outside workflow |
| T-SOD-04 | Using inherited groups or delegation to gain conflicting rights | Ignoring effective permissions and actual actors | Bypassing role or transaction constraints |
| T-SOD-05 | Self-modifying policy, self-granting, then approving | Policy administration and business decisions not appropriately separated | Creating conditions for one's own action |
| T-SOD-06 | Changing content or permissions during publication | Checks and execution not bound consistently | Old decision applied to new state |
| T-SOD-07 | Tampering with audit logs after change | Subject altering data can also edit or delete evidence | Concealing actions and hindering proper recovery |
| T-SOD-08 | Restoring old APPROVED state | Restoring data without reconciling permissions, policies, and decisions | Reactivating invalid publications |

These are scenarios to analyze, not conclusions that a specific system already has vulnerabilities.

### 7.1. Administrative paths can overpower business paths

A strict approval workflow can still be bypassed if a routine account can:

- Write directly to the published results area.
- Edit preparer or approver identities in the database.
- Alter executable code without proper change controls.
- Disable permission policies and edit audit logs.
- Restore an old backup and self-reopen the service.

Examine administrative, deployment, and recovery planes as well—not just role separation in business screens.

If one identity has authority to control all enforcement mechanisms and evidence, do not claim technical SoD prevents all actions by that identity. Limit routine permissions, control emergency permissions, establish independent checks, and document residual risk.

### 7.2. Delegation must not erase source history

When one person acts on behalf of another, records must preserve both the actual actor and the delegation relationship. Policy must define how conflicts are evaluated for both.

Do not allow delegation to make the proposer vanish from history or turn a self-approval into an independent decision.

## 8. Placing controls at the right architectural points

### 8.1. Required enforcement points

| Point | Responsibility |
|---|---|
| Identity management | Link accounts to humans or workloads from authoritative sources |
| Entitlement granting | Check static combinations, scope, expiration, and effective permissions |
| Business API | Check role, scope, state, and past participants |
| Version and decision store | Protect content and approval bindings |
| Publishing worker | Execute only eligible actions and versions |
| Published store | Block writes outside allowed identities, interfaces, and scopes |
| Policy changes | Prevent one person from proposing and self-approving changes that open their own path |
| Audit | Collect sufficient evidence, separate edit/delete rights |
| Recovery | Do not restore old permissions and decisions as-is as though still valid |

The mechanism may be a monolith or multiple services. Splitting into microservices does not create SoD if all services share one all-powerful identity.

### 8.2. Constraints must not live only in the UI

APIs, file imports, admin tools, scheduled jobs, and queue messages need the same rule semantics. Shared policies or equivalent enforcement can be used, but each path must be verified.

An "approved" message sent by a client or unauthorized job must not be treated as a decision. The worker must verify authoritative sources and decision records.

Service identities must suffice to execute tasks, but must not write an approval record to validate their own work.

### 8.3. When permission or policy sources are unavailable

For high-consequence result publication, the illustrative scenario keeps requests in an unpublished state when mandatory conditions cannot be verified.

Specify further:

- Which error types trigger a waiting state.
- Retry conditions and ways to prevent infinite loops.
- Who receives alerts.
- How content and audit logs are preserved.
- Operational plans for prolonged outages.
- Whether emergency exceptions are permitted.

Do not let technical failures automatically become an "approval bypass" branch.

## 9. Specifying verifiable security requirements

### 9.1. Requirement template

Write as:

> For [scope], [subject or component] must [behavior or limit] when [condition], achieving [result]. Verify by [method] and retain [evidence].

Each requirement should have an ID, related risk, enforcement point, and verifier. Do not simply state "needs a different approver" while omitting how to verify distinct human, distinct scope, and exact version.

### 9.2. SEC-SOD-01 — Identity and independence

Preparation, approval, permission-granting, and emergency-privilege operations must record a verified identity. For policies requiring two people, the system must resolve human identifiers from an authoritative source, not just compare account names.

Interactive access for approval or administration must satisfy authentication conditions approved for the role. Service identities must be distinguished from humans and must not count as an independent approver in the example's policy.

- Related: T-SOD-01, T-SOD-04.
- Verification: one person with two accounts, switching sessions, switching roles, and sending forged approver IDs.
- Pass outcome: no self-approval decision is created; actual subject and delegation relationships are logged accurately.
- Evidence: identity-linking source, policy, and test results.

MFA increases authentication confidence but does not turn two accounts of the same person into two independent parties.

### 9.3. SEC-SOD-02 — Preventing static conflicting permission combinations

In the example's production scope, permission grants or changes must not give one person both POLICY_ADMIN and APPROVER permissions simultaneously.

Checks must evaluate direct permissions, nested groups, inheritance, and delegation per policy. Changing group memberships must also be treated as a change capable of introducing conflicts.

- Related: T-SOD-04, T-SOD-05.
- Enforcement points: entitlement granting, group management, and effective-permission reconciliation.
- Verification: direct assignment, adding via groups, changing parent groups, and delegation creating the same combination.
- Pass outcome: conflicting changes do not take effect.
- Evidence: conflict configuration, before–after effective permissions, and denial events.

Conflicts already existing during policy transitions need a separate remediation plan. Do not delete permissions arbitrarily without operational assessment, nor omit them from reports.

### 9.4. SEC-SOD-03 — No per-transaction self-approval

For a result batch, an authorized approver must not belong to the set of people who created or edited content of that same batch according to authoritative history.

History must be recorded and protected by the system, not taken from a client-sent preparer list. Switching accounts, roles, or creating a new version of the same batch must not erase the conflict.

- Related: T-SOD-01, T-SOD-03, T-SOD-04.
- Enforcement points: approval API and any equivalent decision-creation paths.
- Verification: preparer self-approving, using a second account, using delegated rights, and altering the participant list.
- Pass outcome: no valid decision is created by a conflicting subject.
- Evidence: participant history, identity source, and results.

The independent person must still hold permissions for the right class and assessment period. "Different from preparer" is a necessary condition, not the full authorization condition.

### 9.5. SEC-SOD-04 — Binding decisions to content and state

Decisions must bind to batch ID, content version, scope, and relevant policy. Editing approved content must render the old decision ineligible for the new version.

Permission, conflict, version, and state-transition checks must use a consistent mechanism so stale data is not used for a new operation.

- Related: T-SOD-02, T-SOD-06.
- Verification: editing content after approval; changing scope; sending two concurrent requests; sending decision for an old version; replaying jobs.
- Pass outcome: only the exact eligible version is published; no unapproved changes or unintended duplicate consequences occur.
- Evidence: decisions, versions, states, and concurrency test results.

Approving "whatever current content the batch has" does not satisfy this constraint.

### 9.6. SEC-SOD-05 — Execution through restricted identities and interfaces

Only PUBLISHER_SERVICE may write to the published results area through designed interfaces. The service must verify decision eligibility and hold no permission to create approvals for its own work.

Editorial, approval, and routine operational accounts must not write directly to bypass workflow. File imports, admin tools, and background jobs must enforce the same rules.

- Related: T-SOD-03, T-SOD-05.
- Verification: calling unauthorized internal APIs, writing via storage interfaces, using import tools, and injecting fake approved messages.
- Pass outcome: no unauthorized write paths exist; valid flows publish exact content.
- Evidence: identity–permission matrix, storage policies, and test results.

Special privileges capable of bypassing some boundaries must be identified, governed separately, and included in risk assessments. Do not hide them with a diagram showing only business paths.

### 9.7. SEC-SOD-06 — Auditing and separating evidence permissions

Permission grants, policy changes, batch creations/edits, approvals, rejections, publications, emergency privilege usage, and recoveries must log subject, corresponding person or delegation, resource, version, action, timestamp, and outcome.

In the example, events must reach the central audit store within at most 5 minutes. Routine application operators must not edit or delete collected events. Do not log tokens, passwords, or full learner data beyond investigative needs.

- Related: T-SOD-05, T-SOD-07.
- Verification: valid and denied operations, attempting to edit or delete audit logs, checking log contents, and measuring latency.
- Pass outcome: events link accurately to version and subject; out-of-scope operations are denied.
- Evidence: event contracts, audit-store policies, and results.

Alerts for stream loss or failed event delivery must be specified if those are conditions of the safety argument. Auditing does not replace preventing self-approval.

### 9.8. SEC-SOD-07 — Recovery without reactivating old decisions

After recovery, a batch marked APPROVED in a backup must not auto-publish without verifying content, permissions, independence, and decision validity against current sources.

In the agreed illustrative scenario, targets are RPO at most 15 minutes and RTO at most 60 minutes. RPO is the acceptable data loss window before the incident; RTO is measured from incident declaration until valid flows operate with verified data and permissions.

- Related: T-SOD-08.
- Verification: create backup, revoke permissions or decisions, change policy, then restore the old copy.
- Pass outcome: invalid decisions are not used; unverified permissions are not auto-activated; targets are met in the scenario.
- Evidence: state sources, logs, timestamps, and batch-check results.

If necessary history cannot be verified, keep high-consequence actions unauthorized and follow a defined re-confirmation plan. Do not trade away SoD conditions to hit recovery times.

## 10. Expressing invariants to maintain

Conditions can be stated concisely for shared understanding:

```text
The approver does not belong to the preparer set of the same batch.
The decision references the exact batch ID, version, and scope being published.
The approver meets authority at the point required by policy.
The decision has not been invalidated.
The publishing identity does not create its own approval decision.
State transitions do not use a modified version.
Emergency privileges and recovery do not silently bypass these conditions.
```

These are design invariants, not runnable code. Implementation requires accurate identity sources, protected historical data, and suitable consistency mechanisms.

Comparing two user-ID fields is insufficient if both are client-controlled. Similarly, an APPROVED flag is insufficient if an editor can alter the flag or the content afterward.

## 11. Tracing requirements to risks and evidence

| Threat path | Requirement | Architecture points | Acceptance evidence |
|---|---|---|---|
| Self-approval via multiple accounts or delegation | SEC-SOD-01, SEC-SOD-03 | Identity source, approval API, history | Testing same person under multiple accounts and roles |
| Granting conflicting permission combinations | SEC-SOD-02 | Entitlement granting and group management | Effective permissions produce no conflicts |
| Using approval for different content | SEC-SOD-04 | Version store, decisions, state transitions | Testing content changes, scope changes, and concurrency |
| Bypassing workflow via other paths | SEC-SOD-05 | API, worker, data import, published store | Testing all write paths and unauthorized identities |
| Concealing audit trails | SEC-SOD-06 | Audit source and store | Testing edit, delete, latency, and content |
| Restoring invalidated decisions | SEC-SOD-07 | Backups, permission source, and recovery | Drills with changes after backup point |

The table is a verification plan, not a report that tests have been executed.

## 12. Designing meaningful tests

### 12.1. Minimum matrix

| Scenario | Expected outcome |
|---|---|
| Authorized person not involved in preparation approves exact version | Allowed per policy |
| Creator or editor self-approves | Denied |
| Two accounts of the same person prepare and approve | Denied |
| Different person but outside class or assessment period scope | Denied |
| Editor changes content and reuses old decision | New version is not published |
| Conflicting rights arise via nested groups | Change prevented from taking effect |
| Concurrent content-edit and publish requests | Unapproved content is not published |
| Worker receives self-asserted approved message | Does not execute without authoritative record |
| Routine operational identity writes directly to published area | Denied |
| Restoring a batch whose approval was withdrawn | Does not auto-publish |
| Publishing service replays the same job | Does not produce unintended duplicate consequences |
| Application account attempts to delete audit logs | Denied |

Tests must cover UI, APIs, file imports, and background jobs if they exist. Do not only check that the approve button is hidden.

### 12.2. Behavioral specification examples

```gherkin
Given a test batch created and edited by person A
And person A has two accounts both linked to the same human identity
And the second account holds the APPROVER role in scope
When person A uses the second account to approve the batch
Then the system refuses to create a valid decision
And the batch's state and content are not altered outside policy
And audit records the subject and outcome without containing secrets
```

For version binding:

```gherkin
Given version 7 was approved by an independent authorized person
When content is edited into version 8
And an old job requests publication using version 7's decision
Then version 8 is not published using that decision
And the system preserves historical references and the denial outcome
```

Use synthetic data and check post-operation state as well. An error response is insufficient if data was already published before returning the error.

### 12.3. Scope and limits of results

Passing on one path does not prove another path uses the same controls. Record version, environment, identity source, and test conditions.

Checking two different people does not prove they are not colluding. SoD makes some actions harder to execute alone, but coordinated behavior or multi-identity compromise must be assessed separately.

## 13. Operating SoD without turning it into a formality

### 13.1. Approvers need information to decide

Identity independence is insufficient if approvers do not know what they are approving.

Interfaces and workflows should provide exact version, scope, significant changes, warnings, and necessary basis. Displayed results must match the content that will be published.

The system can prove who created a decision for which version. It does not prove that person understood fully or judged correctly. Business review quality requires proper process, competence, and assessment.

Do not use a "screen opened" checkbox as sole evidence of review quality.

### 13.2. When approvers are unavailable

Plans must exist for:

- Assigning authorized, non-conflicting substitutes.
- Scoped, time-bound, audited delegation.
- Prioritizing backlogged requests.
- Notifying owners when business deadlines cannot be met.
- Using emergency paths only when governance mechanisms allow.

Do not automatically fall back to self-approval when queues wait too long. If independence cannot be ensured, change scope or decide by proper authority instead of having the system silently drop conditions.

For small teams, reviewers from another team may be needed, or fewer actions routed through the workflow based on impact. This is an architectural and operational choice requiring confirmation, not a reason to drop SoD by default.

### 13.3. Emergency privileges and exceptions

An emergency path must specify:

- Event types permitted for use.
- Who is authorized to activate and who is accountable.
- Actions, data, environments, and duration.
- Authentication, logging, and notification conditions.
- Revocation timing and post-use inspection.
- How remaining risks and unmet requirement states are handled.

If an exception permits a deviation from routine rules, records must reflect the deviation accurately. Do not mark the routine independence rule as passed merely because an exception exists.

Emergency privileges must not become permanent default permissions. Post-use review does not replace prior authority or a defined emergency mechanism.

### 13.4. Limits to retain in risk assessments

SoD can still be weakened by:

- Two people colluding.
- One actor compromising multiple independent identities.
- Inaccurate account–person linking sources.
- Approvers rubber-stamping confirmations.
- Administrative permissions bypassing all enforcement points.
- Unauthorized code or policy changes.
- Audit and data sources controlled by the same subject.
- Recovery dependencies not working as assumed.

Residual risk must be described by harm paths and consequences, not merely written as "SoD exists so low".

## 14. Maintaining across the development lifecycle

### 14.1. During design

Identify high-consequence actions, tasks needing separation, and conflict scopes before selecting roles.

Decide early what is a static constraint, what is a dynamic constraint, and what data is needed to enforce them. Check routine permissions as well as administration, deployment, and recovery.

### 14.2. During build and deployment

Bind requirements to APIs, background jobs, and data stores. Protect participant, decision, version, and state fields.

If multiple service replicas or entitlement systems exist, define consistency and effective timing. Controls on only one replica or UI can leave bypass paths.

Changes to SoD controls are also security-impacting changes and must go through the defined change-management flow.

### 14.3. During operations

Review when:

- Adding roles, groups, inheritance, or delegation mechanisms.
- Changing identity sources and person–account links.
- Expanding class, organization, or environment scope.
- Adding file imports, APIs, admin tools, or workers.
- Changing approval policies and content versioning.
- Changing emergency or recovery procedures.
- Incidents or tests reveal an undocumented bypass path.

Useful indicators include conflicting permission combinations, denied self-approvals, overdue temporary permissions, policy changes, and publications missing complete decision links.

A single denial does not prove malicious intent. Indicators should lead to contextual verification, avoiding conclusions beyond evidence.

### 14.4. When decommissioning

Revoke permissions, delegations, service identities, and pending jobs. Retain decision history per document policy while ensuring stored data has no out-of-process publication paths.

Do not close out scope just because the old UI was removed if APIs, workers, or write permissions still remain.

## 15. Common mistakes

| Mistake | Issue | Improvement |
|---|---|---|
| Two accounts treated as two people | One person still completes the entire chain | Resolve human identifiers from authoritative sources |
| Having two roles equals having SoD | Same person can use both on the same batch | Add grant-time or transaction-time constraints |
| Only hiding the self-approve button | APIs and other jobs can bypass | Enforce server-side across all paths |
| Approval without version binding | Subsequent content can differ from reviewed content | Bind decisions to content and scope |
| Creating a new version to clear preparer history | Circumvents dynamic constraints | Preserve history across the same batch per rules |
| Using publishing service as second approver | Automation mistaken for independent review | Separate decision-maker from execution identity |
| Ignoring inherited groups and delegation | Effective permissions exceed role table | Check actual combinations and delegation sources |
| Unbound check-then-write | State can change between the two steps | Use appropriate consistency mechanisms and test concurrency |
| Routine admins can edit all data and audit logs | Business boundaries can be bypassed | Limit rights, separate domains, and govern special privileges |
| Emergency means bypassing controls indefinitely | Creates a long-lived bypass path | Define authority, scope, expiration, and review |
| Restoring APPROVED state as-is | Old decisions used after becoming invalid | Re-verify permissions, versions, and policies |
| Assuming two people cannot collude | Conclusion exceeds control capabilities | Document limits and appropriate detection measures |

## 16. Self-practice exercise

A document management portal has authoring, approval, and release flows. One person may have multiple accounts; permissions come from nested groups. The release service reads an APPROVED flag from the database and can replay jobs on error.

Tasks:

1. Select assets and consequences to protect.
2. Identify which tasks require independence and their scope of application.
3. Propose one static constraint and one dynamic constraint.
4. Explain how to handle two accounts belonging to the same person.
5. Design data binding decisions to document versions.
6. Describe editing content after approval.
7. Write a requirement preventing the service from creating its own decisions.
8. Design tests for inherited groups, concurrent operations, and replay.
9. Write an audit requirement containing no secrets.
10. Describe recovery when a decision or permission was revoked after the backup point.

Self-check:

- Has policy clarified independence among accounts, people, or organizations?
- Are content editors within the conflict scope?
- Do new versions erase history that must be kept?
- Who can edit policies, identities, and evidence?
- Do import, API, and worker paths share the same rules?
- Do approvers have sufficient information and authority?
- How does the system behave if conditions cannot be verified?
- Are exceptions accurately logged as bounded deviations?
- Does test evidence check post-operation data state as well?

## 17. Key takeaways

Separation of duties divides conflicting tasks or permissions so one subject cannot independently complete a controlled action chain. Constraints can be applied at grant time, dynamically per transaction, or a combination of both.

Designs must bind independence to trusted identities, specific content, and versions, while enforcing across all business, administrative, and recovery paths. Testing evidence must cover effective permissions, self-approval, concurrent modifications, and bypass paths; limits such as collusion or full administrative rights must still be recorded under residual risk.
