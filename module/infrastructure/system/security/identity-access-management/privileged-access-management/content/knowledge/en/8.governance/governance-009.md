# Separation of duties

## 1. What problem does separation of duties solve in PAM?

**Separation of duties (SoD)** is the principle of dividing conflicting tasks so that no single subject can control an entire chain of sensitive actions without independent verification according to policy.

In Privileged Access Management (PAM), such a chain may include:

~~~text
Create request
  -> approve
  -> grant privilege
  -> use privilege
  -> log activity
  -> review outcome
~~~

If the same person can self-request, self-approve, grant administrative rights, and then alter or delete evidence, splitting the flow across multiple screens does not create real separation.

SoD reduces the risk of misuse, undetected errors, and self-attestation of one’s own activities. This principle applies to administrators, approvers, service accounts, workloads, and anyone capable of controlling those identities.

SoD does not mean every task must be performed by a different person. Organizations must define **which task pairs conflict, within what scope, and at what point in time**. Overly broad rules hinder operations; overly narrow rules leave paths to self-control the entire process.

## 2. Distinguishing roles, tasks, and technical permissions

A job title or role name alone is insufficient to evaluate SoD.

| Concept | Meaning | Example in PAM |
| --- | --- | --- |
| Business or admin task | Outcome a subject can produce | Approving a production access session |
| Accountability role | Unit or individual assigned to perform a task | Service approval owner |
| Technical role | System-defined permission set | Vault policy admin role |
| Effective permissions | Actual capability after assignments, inheritance, and conditions | Ability to edit approval routing on one’s own submitted request |
| Acting subject | Person or workload executing the operation | Admin Lan or provisioning bot |
| Controlling subject | Person or identity able to control the acting subject | Someone able to edit the pipeline executed by the bot |

Someone without a role named “approver” can still create a conflict if they can modify policy to make themselves the approver. Someone with log read access differs from someone able to alter retention or delete logs.

Responsibility charts clarify who does what, yet do not prove the system prevents conflicting permission combinations. Tasks must be mapped to technical permissions and actual control paths.

For example, two differently named groups can contain the same person. Two distinct login accounts can belong to the same individual. A group with independent membership lists can still be controlled by someone authorized to edit membership of both groups.

## 3. Three ways to apply SoD

### 3.1. Static SoD

Static separation forbids a subject from simultaneously holding permission or role combinations defined as conflicting within the same scope.

Hypothetical example: policy prohibits the same person from both administering access policies on the production vault and holding permission to destroy audit evidence for that same vault.

Assessment must consider direct assignments, group-inherited permissions, and role-assumption paths deemed relevant by policy—not merely role names on an admin page.

The advantage is preventing conflicts at design or assignment time. The limitation is rigidity for small operations teams or tasks that conflict only within a single transaction.

### 3.2. Dynamic SoD

Dynamic separation allows holding certain roles while restricting how they may be activated or used together based on context.

For instance, someone may be eligible to participate in operations and approve others’ requests, yet be barred from simultaneously exercising conflicting roles within a policy-defined session or scenario.

Distinguish **eligible-to-activate** privileges from **currently active** privileges. A rule inspecting active rights does not automatically mean the same as a rule banning holding all eligible rights.

Blocking two concurrent sessions alone may be insufficient: a user can close a request-creation session and open an approval session to self-approve. Many workflows therefore require object-level transaction rules as well.

### 3.3. Transaction- or task-based separation

This binds conflicts to a specific request, change, or work object.

For example:

- The beneficiary of privilege must not approve that same privilege grant request.
- Someone editing material request content must not serve as independent checker for that version.
- The implementer of a change must not be the sole independent verifier that the change is correct.

The rule holds even when actions occur hours apart or across different accounts.

| Application type | Primary check point | Question |
| --- | --- | --- |
| Static | At permission assignment or reconciliation | Does a forbidden permission combination exist? |
| Dynamic | At role activation or use | Does the current context permit this combination? |
| Transaction-based | At request or change state transitions | Has this person performed a conflicting step on the same object? |

These approaches can be combined. No single check should be assumed to cover every conflict pattern.

## 4. Task pairs to examine in PAM

The table below provides policy-design examples, not a mandatory prohibition list for every organization:

| First task | Potentially conflicting task | Risk to assess |
| --- | --- | --- |
| Request or benefit from special privilege | Approve that same request | Self-authorizing one’s own access need |
| Modify authorization policy | Self-approve policy changes one authored | Expanding authority without independent check |
| Administer privileges on target system | Administer deletion or editing of activity evidence | Executing actions and concealing traces |
| Retrieve privileged credential | Alter control conditions for retrieving that credential | Weakening controls prior to use |
| Deploy production change | Serve as sole independent reviewer of that change | Errors or misuse lacking real verification |
| Manage approver group membership | Add oneself to routing for a pending request | Bypassing checks tied only to current membership |
| Edit admin pipeline or bot | Control acceptance criteria for that bot’s results | Creating an automated yet non-independent chain |
| Execute emergency access | Self-record that independent review occurred | Records failing to reflect who actually reviewed |

Resource scope must be defined. Access in a test environment does not inherently conflict with rights on an unrelated production resource. Conversely, permissions on a shared control plane may impact many resources even if the role name mentions only one service.

For audit data, distinguish viewing, exporting, retention management, and destruction rights. Barring all operators from reading logs can hinder troubleshooting without addressing evidence-tampering risk.

## 5. Evaluating by real subject, not username alone

### 5.1. One person with multiple accounts

Lan has a regular work account and an administrative account. If Lan submits a request with the first account and approves with the second, that remains the same person under self-approval prohibitions.

Accounts must link to trustworthy human identities with appropriate authoritative sources and history—not merely matching username strings or display names.

Do not merge two accounts solely on matching names. Local accounts sharing a name across two hosts may belong to different subjects. Incorrect identity correlation causes SoD rules to falsely reject or falsely allow.

### 5.2. Requests submitted on behalf of others

Suppose a support staff member submits a request on Lan’s behalf. The technical submitter is support staff, yet the beneficiary remains Lan.

If policy bars only the submitter from clicking approve, Lan could self-approve privileges she will use. Therefore, track all relevant roles:

~~~text
Request initiator
Privilege beneficiary
Material content editor
Approver
Implementer
Independent reviewer
~~~

Policy must define which pairs conflict. Do not assume all roles must be distinct people in every scenario.

### 5.3. Shared accounts

Two people using one account makes proving who performed each step difficult. Without a mechanism binding sessions to real humans, the system must not claim independence solely from account names.

Individual identities prior to entering PAM, per-session grants, credential retrieval evidence, and matching monitoring may be required. Having an account owner accountable for lifecycle does not substitute for identifying each session’s actual user.

## 6. Indirect permissions and non-human identities

### 6.1. Nested groups and privilege modification paths

Checks looking only at direct roles easily miss:

~~~text
User
  -> member of group A
  -> group A belongs to group B
  -> group B holds approval rights
~~~

Also check whether the person can edit groups, alter approval routing, or assume a stronger role. These are control paths to evaluate, though not always identical to holding effective permissions at the end of the path.

If conditions or policies on any layer are missing, record insufficient evidence. Do not turn a graph of candidate paths into a certainty about conflict or independence.

### 6.2. Workloads and bots

A provisioning bot may execute valid automated decisions. Yet having a separate bot account does not make a decision independent of the requester.

Ask:

- Who can edit the code or configuration the bot runs?
- Who can edit the conditions permitting privilege grants?
- Who can change the identity or credentials the bot uses?
- Is there an independent verification step the requester cannot self-modify?
- Can decisions be linked to the executed policy version?

For example, someone able to edit both a deployment pipeline and its auto-approval criteria controls both steps, even though a bot executes the latter.

Conversely, an independently governed automated mechanism whose execution rules cannot be altered by requesters can provide policy-compliant control. Do not assume all machine-executed decisions lack independence.

### 6.3. Control-plane platform administration

Administrators of the OS, database, or state store hosting PAM may act outside normal APIs. Consider platform admin paths when assessing control-bypass possibilities.

A disabled UI approve button is insufficient if the same person can directly edit grant state or destroy logs without additional controls.

## 7. Modeling an SoD rule

A rule needs enough information to explain both allow and deny outcomes:

- Risk objective.
- Resource scope and task type.
- Subjects and identity relationships to examine.
- Conflicting actions or permissions.
- Timeframe or work-object binding for the conflict.
- Handling of missing data.
- Exceptions and acceptance authority.
- Evidence to retain.

The following YAML is an illustrative model, not directly runnable product config:

~~~yaml
sod_policy:
  policy_id: production-privileged-access
  version: 5
  scope:
    environment: production
    resource_set_reference: protected-production-services
  rules:
    - rule_id: independent-access-approval
      type: task_based
      work_object: access_request_version
      required_decision: one_authorized_independent_approver
      approver_must_differ_from:
        - beneficiary_person
        - request_initiator_person
        - material_request_editor_person
      resolve_account_aliases: true
      preserve_decision_history: true
    - rule_id: protect-vault-audit-boundary
      type: static
      conflict_scope: same_vault_audit_boundary
      forbidden_capability_combination:
        - administer_vault_access_policy
        - destroy_vault_audit_evidence
      include_indirect_assignments: true
  uncertainty:
    mandatory_independence_check_unresolved: do_not_advance_protected_step
    record_missing_evidence: true
  exceptions:
    require_explicit_authority: true
    require_scope_and_expiry: true
    require_compensating_controls: true
  evidence:
    preserve_actor_identity_basis: true
    preserve_policy_version: true
    preserve_conflict_evaluation: true
~~~

Do not copy these rules blindly across organizations. For example, a policy might allow a non-beneficiary support initiator to avoid conflict while still barring the beneficiary from self-approving. What matters is explaining choices and enforcing them consistently.

The `include_indirect_assignments` field states an evaluation requirement; it does not prove a product resolves every inheritance path or condition.

## 8. Enforcing checks at the right points

### 8.1. Multi-layer checks

A complete design can check:

| Point | Content |
| --- | --- |
| Role and group design | Which capability combinations create conflicts? |
| Permission assignment or change | Does the new assignment create a forbidden combination? |
| Request creation and editing | Who benefits, who edited content, and what is the scope? |
| Approval decision | Does the approver have authority and independence? |
| Activation or grant issuance | Is the decision still valid and has context changed? |
| Usage or step transitions | Do dynamic or transaction rules require re-evaluation? |
| Periodic reconciliation | Have unexamined privileges or admin paths emerged? |

Do not check only in the UI. APIs, background jobs, and related admin tools must also pass through appropriate controls.

### 8.2. Binding by version

If a user changes resources, permission sets, or beneficiaries after approval, the prior decision may no longer fit. Bind SoD evaluation to the exact request version and policy used.

When material content changes, re-evaluate related steps under policy. Do not use an independent decision for an old request to legitimize a new request.

### 8.3. Preventing gaps from concurrent updates

Two separate role assignments may each observe a “no conflict” state and complete together into a forbidden combination. Similarly, a request may be edited while a decision is being recorded.

Use appropriate consistency mechanisms, such as transactional check-and-commit, version comparison, or a centralized coordinating decision point. When versions no longer match, re-evaluate instead of proceeding with stale results.

Pseudocode:

~~~text
snapshot = load_authoritative_work_object_and_versions()

actors = resolve_relevant_people_workloads_and_control_relationships(
    snapshot,
    required_identity_evidence
)

evaluation = evaluate_sod(
    policy_version,
    snapshot,
    actors,
    effective_permissions,
    prior_task_history
)

if evaluation.mandatory_checks_are_unresolved:
    record_unresolved(evaluation)
    do_not_advance_protected_step()
elif evaluation.has_unaccepted_conflict:
    record_denial(evaluation)
else:
    commit_transition_if_versions_unchanged(
        expected_versions = snapshot.versions,
        decision = evaluation
    )
~~~

This is a logical description. Actual mechanisms depend on system architecture, especially when permissions and state span multiple sources.

## 9. Combining SoD with least privilege, JIT/JEA, and vault

### 9.1. Least privilege

SoD divides tasks; least privilege shrinks each task’s capability. The two principles complement each other.

Splitting work between two people where each can still rewrite the entire workflow and evidence yields weak control. Restrict permissions of requesters, approvers, grant issuers, and log managers to their duties.

### 9.2. JIT and JEA

JIT — Just-in-Time — limits privilege duration; JEA — Just-Enough Access — limits actions and resources.

Short TTLs do not eliminate task conflicts. One person can self-approve and cause damage within minutes. Conversely, ending one role and activating another does not erase that the same person performed a conflicting step on the same request.

Retain task history beyond session lifetimes when policy requires. Do not compare only active role lists at a single point in time.

### 9.3. Vault and credential rotation

Vault policy management, credential authorization, credential use, and activity review can be separated. Direct secret access outside that path must still be examined.

If an unapproved user can retrieve a credential via another administrative path, approval controls do not cover full access capability.

Credential rotation requires considering service dependencies. Separating plan approval from execution can help by risk tier, yet does not replace verifying applications updated and old credentials were handled at the target.

### 9.4. Session monitoring and evidence

Operators may need to read logs during incident response. What matters is whether they can alter, destroy, or disable evidence of their own activities.

Use log sinks managed by another unit, restrict storage configuration changes, and reconcile multiple sources. Do not declare logs immutable merely because they reside on another server.

## 10. Preventive, detective, and compensating controls

| Control group | Example | Limitation |
| --- | --- | --- |
| Preventive | Block self-approval, ban role pairs, restrict routing edits | Effective only within controlled access paths |
| Detective | Conflict alerts, history reconciliation, session reviews | Actions may occur before detection |
| Compensating | Heightened monitoring, short-lived grants, independent post-use checks | Not inherently equivalent to preventing the conflict |

When small teams cannot separate every role, determine which conflicts are genuinely unavoidable, who accepts the risk, scope, and exception expiration.

A useful exception requires:

- Rule being waived or adjusted.
- Covered resources, subjects, and task types.
- Reason normal separation cannot apply.
- Authorized risk acceptor, independent as required.
- Compensating measures and verification method.
- Expiration date or review trigger.
- Owner accountable for remediation or redesign.

Do not use “small team” as an ownerless, permanent exception.

For emergency access, policy may permit a special path with separate accountability and review. Record accurately if pre-action independent checks were absent; do not claim SoD rules were met when an exception was actually used.

## 11. End-to-end example: production access change

Lan needs privilege to perform an operational task on `service-a`. Policy requires an approver independent of the beneficiary and any material content editor. Provisioning is handled by an automated service under a separately governed policy.

### 11.1. Compliant flow

~~~mermaid
flowchart LR
    A[Lan requests privilege for specific task] --> B[Minh reviews and approves within authority]
    B --> C[Provisioning service verifies version and SoD]
    C --> D[Issues grant with JEA and hard deadline]
    D --> E[Lan executes through monitored path]
    E --> F[System terminates privilege]
    F --> G[Reviewer reconciles evidence]
~~~

Independence must be verified at each step. If Lan can edit the policy the provisioning service uses to auto-accept requests, evaluate that control path.

### 11.2. Non-compliant patterns

| Situation | Why non-compliant? |
| --- | --- |
| Lan uses another admin account to approve | Same beneficiary person |
| Support staff submits for Lan, then Lan approves | Changing initiator does not change beneficiary |
| Lan changes beneficiary to an account she controls | Must assess identity links and control rights, not just names |
| Minh approves, then Lan expands request scope | Prior decision does not cover the new version |
| Lan adds herself to the approver group | Creates a bypass around authority assignment |
| Two steps require two people, yet Minh executes both | Two decisions do not make two independent people |
| Lan closes request session before opening approval session | Task history on the request still conflicts |

### 11.3. Post-completion check

Link request version, beneficiary identity, approver, authority basis, SoD check outcome, grant, session, and termination status.

If actual privileges exceed approved content or persist past the deadline, that is an enforcement deviation requiring handling even when approval was independent.

If links between admin accounts and human identities cannot be read, the proper outcome is insufficient evidence of independence. Do not mark compliant merely because two accounts look distinct.

## 12. Evidence, reconciliation, and metrics

### 12.1. Evidence for an SoD decision

A record should show:

~~~text
evaluation_id
policy_id_and_version
work_object_id_and_version
resource_scope
relevant_actor_references
identity_resolution_basis
effective_permission_evidence
prior_task_history_reference
applicable_conflict_rules
result: allow | deny | unresolved | allowed_exception
exception_reference_if_any
evaluated_at
enforcement_result_reference
~~~

Do not log credentials or unnecessary sensitive details. Protect these records because they describe critical power paths and identity relationships.

Preserve the basis at decision time. Current group memberships cannot explain past decisions if memberships or policies later changed.

### 12.2. Periodic reconciliation

Look for:

- Conflicting permission combinations emerging after group or role edits.
- Direct admin paths bypassing verification mechanisms.
- Requests with enough decision counts yet lacking true independence.
- Expired exceptions or exceptions lacking working compensating measures.
- Workload privileges and who can control them.
- Evaluation records missing enforcement outcomes or identity sources.
- Ability for one subject to edit both policy and related evidence.

Collection failures are not proof of zero conflicts. Maintain an insufficiently assessed state for sources lacking data.

### 12.3. Useful metrics

- Percentage of scope with verified SoD rules and enforcement mechanisms.
- Open conflicts by impact tier.
- Blocked self-approvals or prohibited permission combinations.
- Evaluations lacking sufficient identity or permission evidence.
- Exceptions, their age, and compensating measure status.
- Requests lacking complete task history linkage.
- Conflicts recurring after remediation.

For example, out of 50 in-scope requests: 42 had sufficient data to assess, 38 met rules, 4 violated rules, and 8 lacked sufficient data. Report 38 / 42 compliant among adequately assessed requests while separately reporting 8 unresolved cases. Do not count those 8 as compliant.

Low block counts do not prove strong controls. Rules may be too narrow, omit APIs, or fail to correlate multiple accounts per person.

## 13. Deploying SoD while supporting operations

A practical roadmap:

1. Select high-impact activity chains.
2. Identify tasks and technical capabilities at each step.
3. Gather identities, direct rights, indirect rights, and admin paths.
4. Write rules with clear scope, timing, and evidence.
5. Observe conflicts on test data or authorized scope.
6. Verify false positives and data gaps.
7. Apply appropriate preventive controls with handling paths when evaluation fails.
8. Monitor exceptions, operations, and organizational changes.

Do not merely rename roles. Privilege reduction, splitting admin planes, changing credential issuance, or moving logs to another administrative boundary may be required.

For existing privileges, fixing conflicts can impact services. Determine dependencies, change authority, and rollback options. Specifically, avoid mass credential changes or role deletions based on unverified conflict reports.

Events like role transfers, group purpose changes, team ownership shifts, pipeline edits, or policy updates should trigger re-evaluation. SoD results are not static properties of an account.

## 14. Practice exercise with simulated scenarios

Assume the exercise policy states:

- Beneficiaries must not approve their own requests.
- High-impact requests require two distinct human approvers.
- Someone able to edit vault authorization policies must not simultaneously hold permission to destroy audit evidence within that same boundary.
- Any conclusion of independence requires complete identity data.

### 14.1. Scenario classification

| Scenario | Expected conclusion |
| --- | --- |
| An submits a request for himself and approves using another account | Transaction conflict if both accounts belong to An |
| Support submits for Binh; Binh is the beneficiary and self-approves | Conflict, even though initiator differs from approver |
| Chi and Dũng are valid approvers, neither benefits, and full data shows no conflict | Can satisfy two-person rule within assessed scope |
| One person belongs to two approver groups and casts both decisions | Does not satisfy two distinct people requirement |
| Production vault policy admin holds read-only log access | Does not violate above ban on read alone; review full capabilities |
| User holds evidence-destruction rights via nested group while managing same vault policy | Static conflict under exercise rule |
| Auto-approval bot where requester can edit bot’s acceptance criteria | Control path needing assessment; do not assume bot is independent |
| Two differently named accounts with unreadable identity mapping | Insufficient evidence; do not conclude independence |

### 14.2. Tasks

For each scenario:

1. Identify the applicable SoD type.
2. Name the relevant subjects, resources, and work objects.
3. Note direct evidence, missing evidence, and control paths to verify.
4. Propose preventive controls or remediation steps.
5. State sufficient conditions to confirm remediation.

Do not exploit or grant access on live systems. Use relationship tables and simulated event histories.

### 14.3. Checking a remediation

Suppose a directly conflicting role is removed, yet the user still receives the same capability via a nested group. The conflict remains unresolved.

Suppose two people are assigned, yet one uses a shared credential to execute both decisions with no real-person evidence. Updating an assignment list does not prove process independence.

Completion requires actual privilege states and execution behavior matching rules, backed by scoped evidence—not merely closed tickets or renamed roles.

## 15. Common pitfalls

| Pitfall | Consequence | Improvement |
| --- | --- | --- |
| Comparing usernames only | Same person self-approves via second account | Correlate identities with evidence |
| Checking submitter only | Misses beneficiary in on-behalf-of requests | Model all roles on work objects |
| Counting decision clicks only | One person fakes multiple steps | Verify independent subjects per policy |
| Checking direct roles only | Misses inheritance, role assumption, and control rights | Evaluate effective permissions and relevant candidate paths |
| Clearing conflict history at session end | Allows switching roles to self-complete chains | Retain history per request or transaction |
| Treating distinct bot accounts as independent | Requester may control both steps | Inspect who/what controls the bot |
| Disabling UI buttons only | APIs or other admin paths bypass controls | Enforce at services and related boundaries |
| Defaulting missing data to pass | Independence unproven | Record unresolved and enforce mandatory checks |
| Ownerless, timeless exceptions | Conflicts become permanent states | Assign authority, deadlines, and compensating measures |
| Splitting roles while same user can edit logs | Activity can be concealed | Protect evidence across appropriate management boundaries |

Separation of duties has value when actual permissions, real identities, and task history all follow defined rules. In PAM, it prevents authorization decisions, credential use, session monitoring, and outcome reviews from falling under one subject’s complete control outside explicitly accepted exceptions.
