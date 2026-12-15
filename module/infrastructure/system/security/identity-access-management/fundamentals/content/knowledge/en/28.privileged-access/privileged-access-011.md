# Privilege Review

## 1. What Is Privilege Review?

**Privilege review** is the process of re-evaluating permissions with major impact potential to determine whether they remain necessary, assigned to the right principals, properly scoped, and compliant with control conditions. The outcome is not merely a confirmation checkmark: excess permissions must be adjusted or revoked, and changes must be verified at the enforcing system.

For example, an engineer was once granted production database administrative permissions to assist a system migration. After the work ended, that permission persisted through a nested group. A manager might not see the permission in direct assignment lists, yet the engineer still retains the ability to affect live data.

Reviews help uncover such accumulated permissions, permissions on ownerless accounts, self-elevation capabilities, and exceptions whose justification has expired. The goal is returning effective permissions to current needs under the principle of least privilege.

In this lesson, "privilege" does not mean only roles named `Administrator`. It includes permissions to manage identities, issue credentials, modify policies, control workloads, or affect critical resources in ways that can lead to severe consequences.

## 2. Distinguishing Privilege Review from Related Activities

| Activity | Primary question | Typical outcome |
|---|---|---|
| Grant approval | Should permissions be granted for the proposed need? | Allow or deny the initial request |
| Privilege review | Do existing permissions still fit current needs and risk? | Retain, reduce, revoke, or time-bound conditional exception |
| Access monitoring | Is anomalous behavior currently occurring? | Alerts and event investigation |
| Audit | Is there sufficient evidence of control design and operation? | Findings, conclusions, and remediation demands |
| Incident response | How to stop impact of suspected compromised access? | Isolation, emergency revocation, and investigation |

A previously approved permission does not stay valid forever by default. Job duties, systems, owners, or resource sensitivity may have changed.

Similarly, logs showing no anomalies do not prove permissions are needed. An account can hold unused privileges for months and still create risk if compromised. If compromise is suspected, use incident response workflows rather than waiting for the next periodic review cycle.

## 3. Defining the Scope of Privileges to Review

### 3.1. Human Identities and Machine Identities

Scope typically needs to cover personal admin accounts, remaining shared accounts, service accounts, pipeline identities, vendor accounts, and emergency accounts. Each type requires different evidence regarding purpose and management accountability.

| Principal type | Questions to answer |
|---|---|
| Employee with admin account | Does this person still perform duties needing permissions? Is the account tied to an identified individual? |
| Contractor or support party | Are the contract and support need still valid? Are scope and duration right? |
| Service account | Who is the owner, which workload uses it, and do permissions exceed function? |
| Deployment identity | Who can trigger pipelines or alter code running under that identity? |
| Emergency account | Is it managed, monitored, and usability-tested for emergency purposes? |

Do not exempt machine accounts from review merely because they do not belong to an employee. They still require owners, purpose, credential retrieval conditions, and target resource permissions.

### 3.2. Direct, Inherited, and Eligible Permissions

Permissions can arrive via many paths: direct assignments, nested groups, roles inherited from parent scopes, resource policies, or permissions to assume another identity. Some systems also have **eligible** permissions: the principal qualifies to activate permissions when specific conditions are met.

Unactivated eligible permissions differ from standing active permissions, yet remain an access capability requiring review. Check whether the principal still needs activation rights, under what conditions they can activate, and who approves.

```mermaid
flowchart LR
    U[User An] --> G[Old project group]
    G --> N[Nested admin group]
    N --> R[Production admin role]
    R --> D[Payment database]
    U --> E[Eligible maintenance permission]
    E --> A[Conditional activation]
    A --> D
```

In the example, removing a direct role assignment does not eliminate the group access path. Revoking the group path does not prove An can no longer activate maintenance permissions. Reviews must understand each grant path and the combined result at the resource.

### 3.3. Permission-Management Rights and Escalation Capabilities

A principal may lack a data administration role yet hold permission to edit policies, create keys for a stronger service account, or deploy code under a privileged identity. These capabilities can create indirect privilege.

Therefore, search also for capabilities like managing memberships, assigning roles, impersonation, changing federation settings, managing credentials, and editing components executed in privileged contexts. Narrow-sounding role names are insufficient to conclude low impact.

## 4. Building Reliable Inventories and Evidence

A review cycle needs explicit scope: which systems, resources, principal types, and privilege types are included. If a system does not yet provide sufficient data, record that gap rather than interpreting missing data as zero permissions.

For each permission or access path, collect relevant information:

| Evidence group | Useful information |
|---|---|
| Identity | Stable ID, principal type, status, and owner |
| Permissions | Role, actions, resource scope, conditions, and expiration |
| Grant source | Direct assignment, group, inheritance, resource policy, eligible, or impersonation |
| Justification | Job function, workload, or task currently needing permission |
| History | Initial grant request, approvers, changes, and related exceptions |
| Usage | Recent usage, operation types, log coverage, and data reliability |
| Controls | MFA or workload mechanism, JIT, action limits, credential management, and monitoring |
| Remediation | Assignee, planned change, outcome, and verification evidence |

Use stable IDs to avoid confusing two accounts sharing display names. Data pulled from disparate sources must also record snapshot timestamps and coverage scope, because memberships or policies may change mid-review.

Do not place passwords, private keys, or raw access tokens into review records. Know which credentials exist, who can create or use them, lifetimes, and management status; you do not need secret values to verify permissions.

### Do Not Use "Last Used" as the Sole Criterion

Absent usage logs may reflect unneeded permissions, yet may also reflect disabled logging, incomplete collection scope, or rare emergency operations. Conversely, a frequently used permission can still be overly broad for the task.

For example, a job needing only report generation uses an administrative role daily. High usage frequency proves the account is active, not that the administrative role is least privilege.

Usage signals help prioritize inspection and cross-check needs; final conclusions must rest on function, scope, and actual risk.

## 5. Assigning Reviewers and Responsibilities

Reviewers need to understand the need and have enough context to decide. Sending only a list of role names to a manager and asking them to click "keep all" invites rubber-stamp certification.

One assignment of responsibilities:

| Role | Responsibility |
|---|---|
| Manager or business owner | Confirms principal still performs duties requiring permissions |
| Resource owner | Assesses appropriate scope and permission level on the system |
| IAM or security team | Provides grant paths, checks policies and conflicts |
| Change-execution team | Applies decided adjustments |
| Verifier | Inspects effective permissions post-change and stores evidence |

A small organization may have people wearing multiple hats, yet conflicts of interest still must be recognized. Principals should not self-approve keeping their own privileges if separation-of-duties rules require an independent reviewer.

HR managers can confirm an engineer changed teams, yet the resource owner understands which role suffices for remaining work. For service accounts, the application owner confirms workload function, while the resource owner verifies target permissions.

If no owner or authorized reviewer can be identified, establish an open handling state and clear escalation mechanism. Never default to keeping permissions indefinitely or marking completed merely because nobody responded.

## 6. Making Decisions Based on Need and Impact

For each access path, reviewers should answer:

1. Does the principal still validly exist with an accountable owner?
2. Which current task requires this permission, and on which resources?
3. Can the current permission be replaced with a narrower set of actions or scope?
4. Does the permission need to be standing or only activated for a limited window?
5. Are there inherited permissions, overlapping permissions, or other self-elevation capabilities?
6. Are there separation-of-duties conflicts or unmet control conditions?
7. If changed, what operational dependencies need handling to avoid unintended outages?

Common decisions include:

| Decision | Meaning | Required evidence |
|---|---|---|
| Retain | Permission remains needed and properly scoped | Current need, owner, and justification |
| Reduce | Function still needed, yet permissions too broad | Replacement permission set or scope |
| Revoke | No longer needed or wrongly granted | Grant paths to remove and assignee |
| Move to JIT or controlled eligible | Infrequent need | Activation conditions, duration, and verification method |
| Time-bound exception | Cannot fully satisfy policy for specific reason | Risk owner, end date, mitigations, and remediation plan |
| Insufficient evidence | Cannot make a reliable decision yet | Missing data, owner to supply, and handling deadline |

"Insufficient evidence" is an open state, not a certification of permission. Permissions may need interim measures commensurate with organizational risk and policy while awaiting clarification.

When examining separation of duties, evaluate combined permissions. For instance, permission to edit policies and permission to self-approve activation can let one person bypass controls in ways neither role shows alone.

## 7. End-to-End Review Workflow

```text
Define scope and owners
    → Snapshot permission inventory and grant paths
    → Collect evidence of need, usage, and controls
    → Authorized parties evaluate
    → Make justified decisions
    → Apply changes or manage exceptions
    → Verify effective permissions and remaining access
    → Close completed items, track open items
```

### 7.1. Prepare Scope and Criteria

Select resources and permission groups by impact level. Permissions managing IAM, controlling production environments, or reading sensitive data require explicit coverage. Define data snapshot time, responsible parties, response deadlines, and closure criteria.

Frequency should match risk and organizational requirements. A quarterly cadence may exemplify one permission tier, not a universal standard for every system. Team transfers, contract terminations, application retirements, or major permission changes can trigger immediate reviews without waiting for scheduled cycles.

### 7.2. Collect and Reconcile

Reconcile permission inventories against HR status, application inventories, resource owners, and activity data. Retain grant sources and access paths so reviewers know where a change will take effect.

If a shared group grants permissions across multiple systems, removing a member from the group can affect multiple resources. Identify the right change target and which permissions remain needed via another path, rather than acting solely on role names in a spreadsheet.

### 7.3. Decide and Execute

Each decision requires a reason, decision maker, and sufficiently specific change scope. Reduction or revocation requests convert into tasks with owners, deadlines, and execution status.

Do not treat clicking "revoke" in a review tool as proof the permission was removed at the resource. Integrated systems may fail, lag, or miss another grant path. Execution results must be tracked.

### 7.4. Verify and Close

Re-read memberships, bindings, or policies at the enforcement source and evaluate effective permissions per platform capabilities. Permission analyzers, policy simulators, or authorized safe access checks can be used; destructive actions are unnecessary to prove permissions are gone.

If permissions were removed yet previously issued sessions or tokens remain usable, record that behavior and handle per the system's revocation requirements. Close an item only when verification criteria are satisfied or an authorized exception documents remaining bounds.

## 8. Example: Engineer Transferred Teams Still Holds Production Rights

An previously supported a payment system migration. An has now transferred to an internal development team yet remains in an old project group. That group is nested inside a production admin group. An also holds an eligible database maintenance permission, activatable under configured conditions.

The review record must capture separate items:

| Item | Evidence | Illustrative decision |
|---|---|---|
| Admin rights via old project group | Migration ended; An has no operational duties | Remove unneeded grant path |
| Eligible maintenance permission | Owner confirms no remaining maintenance duty | Revoke activation eligibility |
| Technical documentation read permission | Still needed for new role and brings no production rights | Retain within appropriate scope |

Do not simply delete the entire project group because other members or resources may still rely on it. Pick changes matching An's permissions and current authorization design. If group structures mix multiple purposes, a separate restructuring task with impact assessment may be needed.

Post-execution, verifiers check:

- An no longer receives production permissions via direct or other nested groups.
- Eligible permissions were revoked and cannot be reactivated via that path.
- Related sessions, tokens, or credentials are handled per platform capability and policy.
- Permissions needed for new duties still work within approved scope.

The final state is not merely "owner agreed." It requires evidence excess permissions were adjusted and impacts verified.

## 9. Reviewing Service Accounts and Deployment Identities

For machine identities, examine both sides simultaneously: who can use the identity, and what the identity can do.

For example, `svc:prod:release` is permitted to deploy an application. A narrow deployment role still poses risk if any code branch or runner can obtain its credentials. Conversely, tight token-acquisition conditions do not compensate for an organization-wide admin role exceeding deployment needs.

Specific questions include:

- Which workload uses the account, and can an owner confirm it?
- Who can edit code, configurations, or pipelines running under this identity?
- Who can create keys, obtain tokens, impersonate, or modify federation configurations?
- Are permissions scoped by environment and resource?
- Where do long-lived credentials still exist, are they needed, and are they managed?
- When a workload retires, have rights to obtain new credentials and target resource permissions been terminated?

Recent token usage only proves activity bearing that identity occurred. Correlate workload, token issuer, and target actions to confirm activity matches expectations.

Do not hastily revoke a machine account solely because no owner replied without checking dependencies and organizational policy. However, missing ownership must be treated as an open issue with an assignee and risk-based measures; it must never become an excuse to keep privileges indefinitely.

## 10. Exceptions and Emergency Permissions

A legacy system may lack narrow roles or time-limited permission mechanisms. If broad permissions must remain to sustain operations, exceptions must clearly describe technical limits, need, and impact level.

Exceptions should have a risk owner, expiration date, compensating controls, remediation plan, and re-evaluation conditions. Reasons like "granted long ago" or "might be needed" do not justify long-lived privilege.

Break-glass accounts serving rare incidents may not appear in routine usage logs. Do not automatically delete them solely due to lack of recent use. Assess necessity, credential protection, usability when primary systems fail, usage monitoring, and post-use reviews.

Keeping emergency permissions does not mean letting everyone use them as daily admin paths. Know who can access credentials or activate accounts and how to trace back to the user.

## 11. Completion Evidence and Useful Metrics

A completion record must connect these events:

```text
Observed permissions
    → Grant sources and need evaluated
    → Authorized decision made
    → Change applied
    → Effective permissions verified
```

Retained items also need justification and confirming actors. Items unexecuted, failing verification, or lacking data must continue to be tracked; never roll them into completion totals merely because an answer arrived.

| Metric | Meaning and limits |
|---|---|
| Percentage of items evaluated | Shows decision progress, does not prove changes completed |
| Percentage of revoke/reduce decisions verified | Reflects actual remediation completion |
| Count of ownerless or overdue items | Reveals accountability and execution gaps |
| Time from decision to verification | Helps spot excess permissions lingering post-approval |
| Count of expired unhandled exceptions | Shows risk of exceptions becoming standing |
| System scope covered | Prevents organization-wide claims from partial system data |

Do not set a target requiring a fixed revocation percentage to prove reviews are effective. That can incentivize removing needed permissions or producing rubber-stamp decisions. Quality lies in evidence, scope, and properly executing decisions.

Review logs and records can hold sensitive info about permission structures. Control read permissions, protect against unauthorized edits, and apply retention aligned with organizational requirements.

## 12. Common Mistakes

| Mistake | Consequence | Improvement approach |
|---|---|---|
| Checking only directly assigned roles | Misses nested groups, inheritance, and impersonation | Collect paths producing effective permissions |
| Users self-certify their own permissions | Weak control over conflicts of interest | Assign reviewers with appropriate authority and independence |
| Retaining because previously approved | Fails to reflect changed needs | Require evidence of current duties |
| Revoking based solely on absent logs | Can disrupt emergency rights or poorly logged systems | Assess log coverage and actual needs |
| Ignoring service accounts | Software privileges lack clear owners | Review both identity usage rights and target permissions |
| Closing right after decision | Permissions may persist due to provisioning errors | Verify at enforcement source |
| Neglecting issued sessions or tokens | Nominal revocation fails to block access as intended | Check session, token, and revocation requirements |
| Timeless exceptions | Broad permissions persist indefinitely | Owner, deadline, mitigations, and remediation plan |

## 13. Applied Exercise

An organization reviews production permissions and finds four cases: an engineer who transferred teams still holding access via a nested group; an ownerless service account still calling APIs; an eligible permission unactivated for months; an emergency account with no usage logs in the period.

For each case:

1. Identify missing evidence before deciding.
2. Point out the appropriate reviewer person or group.
3. List grant paths requiring inspection.
4. Propose retain, reduce, revoke, exception, or needs-clarification with justification.
5. Describe changes to apply and safe verification methods.
6. Explain conditions permitting closure of the review item.

A sound approach does not handle all four with one rule of "unused equals delete." It distinguishes job needs, owner state, activation capability, emergency purpose, and evidence completeness. Every change decision must be followed through to effective results.

## 14. Key Takeaways

Privilege review is re-evaluating the necessity and fitness of privileges in the present. Scope must include effective permissions, eligible permissions, identity-assumption capabilities, and non-human principals.

A meaningful review requires authorized reviewers, sufficiently clear evidence, justified decisions, and post-execution verification. Approving retention, deciding revocation, and permissions actually changing are distinct states; only by distinguishing them can an organization control privileges across the full IAM lifecycle.
