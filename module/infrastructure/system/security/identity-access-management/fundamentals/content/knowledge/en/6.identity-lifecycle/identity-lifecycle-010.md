# Identity merge: merging identities in the IAM lifecycle

## 1. What is identity merge?

**Identity merge** is the process of consolidating identity profiles determined to represent the same subject, according to an approved policy and transition plan. The result typically establishes a canonical profile for ongoing management, along with controlled links to legacy profiles and related history.

For example, an employee previously held a contractor profile and was later provisioned with an employee profile. Both profiles may point to the same person yet carry different work relationships, accounts, and permissions. The system must determine whether to actually merge the profiles or merely link them under a shared subject.

Common causes of duplicate profiles include:

- Importing data from multiple sources without unified linking rules.
- Users self-registering before receiving an official invitation.
- Recreating profiles after email changes, HR source changes, or returning to the organization.
- Migrating IdPs or integrating additional identity federation sources.
- Retrying provisioning without proper idempotent handling.

Merging is not merely cleaning up duplicate data. In IAM, altering relationships between identities and accounts can change who receives permissions, who can recover an account, and how tokens are interpreted. Therefore, it is a sensitive administrative operation requiring evidence, privilege boundaries, and traceability.

## 2. Distinguish profile merging, account linking, and data migration

Before acting, clarify which object is being merged. A decision at the profile layer does not automatically entail decisions at all other layers.

| Operation | Purpose | What does not automatically follow |
|---|---|---|
| Identity resolution | Determine which records may or actually represent the same subject | Does not alter accounts, permissions, or credentials |
| Identity linking | Record relationship between profiles or external identities | Does not necessarily eliminate independent profiles |
| Identity merge | Select canonical profile model and consolidate within approved scope | Does not automatically union all permissions and authentication factors |
| Account linking | Allow an internal account to link to another identity or login method | Does not prove all real-world attributes of both profiles match |
| Account consolidation | Consolidate specific accounts per plan | Does not necessarily merge all work relationships |
| Data migration | Move data or ownership in business applications | Does not prove the data recipient is permitted to view all legacy data |
| Duplicate suppression | Flag or hide duplicate records from a UI screen | Does not handle still-existing login paths, tokens, and permissions |

One person may legitimately need multiple accounts: a regular work account, an admin account, and an account belonging to another organizational relationship. They do not become erroneous duplicates simply because they belong to the same person.

Similarly, the same person participating in two tenants does not mean data or permissions may be combined across tenants. Organizational scope, management boundaries, and usage purpose must remain distinct.

## 3. Why is wrongful merging a security incident?

If two different people are merged, consequences go far beyond displaying the wrong name:

- Person A can receive permission to view Person B's data.
- A weaker authentication factor or recovery channel from one account can become an entry path into a sensitive account.
- Suspension orders, termination conditions, or organizational restrictions can be bypassed.
- Logs can be misattributed to the wrong actor.
- Business applications can misroute data or approval responsibilities.

Some impacts cannot be reversed merely by splitting the profiles back apart. If data was disclosed or a transaction executed, fixing the identity link does not undo those actions.

Conversely, leaving duplicate profiles unhandled also creates risk: permissions lingering across multiple accounts, incomplete revocations, or mistakenly restoring an old account. The goal is controlled consolidation with clear enough scope to never trade security for a tidier-looking database.

## 4. Prerequisites before proposing a merge

A merge request must answer the following questions:

1. Do the two profiles genuinely represent the same subject, or do they merely share some attributes?
2. Which authoritative source confirms this, and is the evidence still valid at decision time?
3. Is merging permitted within the same organizational scope, purpose, and data policy?
4. Is there a reason to keep separate accounts or relationships?
5. Who may propose, who may view evidence, and who holds approval authority?
6. Which permissions, sessions, authentication factors, external links, and applications will be affected?
7. Is there a plan for handling a failed step or discovering a wrongful merge?

A user proving control of both accounts can be an important condition in certain self-service flows. However, that alone does not prove every legal identity or HR relationship in both accounts belongs to the same person. An account may also be compromised or recovered via a weak flow.

For organizationally managed profiles, combine evidence from authoritative sources with appropriate checks. For lower-assurance cases, policy may accept a narrower linking scope, but must never represent the outcome as a higher-confidence merge than actually verified.

When evidence is insufficient, keep profiles separate and route for review. Pressure to clean up data does not turn uncertain information into verified proof.

## 5. Finding candidates and confirming the same subject

### 5.1. Search signals are not conclusions

Attributes such as name, email, phone number, or date of birth help find candidates. They must be interpreted in context:

| Signal | What it can assist with | Limitations |
|---|---|---|
| Similar full names | Finding profiles needing review | Multiple people share names; spelling and transliteration can differ |
| Matching email | Finding connections across registrations | Emails can be reassigned, shared, or verified by different sources |
| Matching phone number | Detecting possible shared contact channel | Numbers can change owners or be shared by multiple people |
| An internal ID confirmed by an authoritative source | Supporting linking within that exact source's scope | ID must verify source, scope, and reuse rules |
| Previous proofing results | Providing evidence about a verified identity | Must verify right subject, method, timestamp, and result scope |
| User controls both accounts | Supporting confirmation of intent and control | Does not prove real-world profiles were properly bound initially |

Normalizing names or emails to find candidates must preserve original values and applied rules. Fuzzy matching should never directly alter permissions.

### 5.2. Consider source independence

Two systems may have copied data from a single upstream source. Both returning the same name and date of birth does not constitute two independent confirmations.

Record the provenance of each attribute and what that source is allowed to assert. An HR record trusted for work relationships does not automatically substitute for all identity proofing checks outside that source's scope.

### 5.3. Resolution outcomes should be explicit

Distinguish outcomes:

- **Same subject confirmed per policy:** sufficient basis to plan a merge within permitted scope.
- **Candidate only:** needs supplementation or review before deciding.
- **Different subjects:** do not merge; fix attribute errors if any via a separate workflow.
- **Inconclusive:** keep separate; never turn missing data into a merge decision.

If using match scores, understand calibration and false-positive modes. A high score never replaces mandatory checks, is not automatically a probability of being the same person, and does not erase tenant boundaries.

## 6. Selecting the canonical profile and preserving provenance

The retained profile is often called the canonical record or survivor. Selection must follow policy, such as primary managing source, stable identifier, and integration capability. Never default to picking the newest profile, the profile with the most permissions, or the one with the most convenient email.

A data model may retain:

| Component | Purpose |
|---|---|
| Canonical profile | Identity management anchor post-merge within defined scope |
| Transitioned source profile | Retain reference, provenance, and prevent uncontrolled reuse |
| Alias or mapping record | Enable lookup of connections to legacy identifiers for permitted purposes |
| Merge case | Store basis, plan, approvals, versions, and results |
| Separate org relationships | Preserve duration, state, and permissions per relationship |
| Change history | Support explanation, reconciliation, and handling wrongful merges |

An alias used for historical lookup must never become a permission-granting path. If the system simply rewrites every old identifier to the canonical identifier during authorization, an old token from a restricted account could accidentally inherit the canonical profile's permissions.

Thus, distinguish two operations:

```text
Historical connection lookup:
  old identifier → canonical profile, with provenance and scope

Admitting an access request:
  valid token/session → accepted subject and account
  → current state, permissions, scope, and conditions
```

The second operation requires full access checks, not merely an alias translation. Old identifiers must also never be reassigned to another person while continuing to carry the prior person's historical links.

## 7. Build a reviewable merge plan before execution

Before modifying state, build a plan showing the concrete expected outcome. Approvers need to see impact, not just two names and a confirm button.

The plan should include:

- Source profile, canonical profile, tenant, and affected relationships.
- Basis confirming same subject, source, and timestamp.
- Which attributes are kept, changed, or flagged for review.
- Which accounts and external links are kept, migrated, or disabled.
- Which permissions remain valid, which must be removed, and which need new approval.
- Which suspension holds or restrictions continue applying per scope.
- How sessions, tokens, authentication factors, and recovery channels are handled.
- Which applications require migration, who is accountable, and completion criteria.
- Reversibility, limits of unmerging, and when to halt.

Minimal illustrative plan structure using dummy references:

```json
{
  "merge_case_ref": "merge-example-010",
  "tenant_ref": "tenant-example-A",
  "source_identity_ref": "identity-example-old",
  "canonical_identity_ref": "identity-example-main",
  "policy_version": "merge-policy-example-v1",
  "source_revision": 8,
  "canonical_revision": 15,
  "actions": {
    "permissions": "RECALCULATE_FROM_CURRENT_AUTHORITY",
    "suspension_holds": "PRESERVE_APPLICABLE_HOLDS",
    "sessions": "REVOKE_AFFECTED_SESSIONS",
    "authenticators": "REVIEW_AND_REBIND_IF_APPROVED",
    "application_data": "REQUIRES_OWNER_APPROVAL"
  },
  "state": "AWAITING_APPROVAL"
}
```

This is an illustrative example, not a default action set for all cases. Implementations must provide enough detail to show exactly which objects and behaviors are approved.

Plans must bind to data versions. If administrative rights, suspension holds, or new login bindings are added while awaiting approval, the old plan may no longer be valid. Materially impactful changes must be re-evaluated and re-approved per policy.

## 8. Handling conflicts: never blindly union everything

### 8.1. Profile attributes

Each attribute needs source precedence and explicit rules. Display name may be user-chosen, while employment status must come from the authorized source. "Keep the most recently updated value" does not fit every field.

If two authoritative sources return conflicting data, check scope, freshness, and root cause. Never silently overwrite just to clear profile warnings. Selected values must preserve provenance and basis.

### 8.2. Work relationships and permissions

Do not default to taking the union of all permissions from both profiles. Nor blindly take the intersection of all permissions, which can drop valid permissions without cause. Recompute from current relationships, approvals, and RBAC/ABAC policies.

For instance, expired contractor permissions must not continue simply because the contractor profile merged into an employee profile. Privileged access must maintain approvals, durations, and separation of duties.

An application may require keeping an admin account separate from a regular account even when both belong to one person. Merging identity profiles must never let the regular account inherit the admin account's privileges.

### 8.3. Suspensions and restrictions

Suspension holds, termination conditions, and security restrictions must be evaluated by scope. Never choose `ACTIVE` merely because one of the two profiles is active.

If the source profile carries a security hold applying to all subject access in the management domain, migrating to the canonical profile must preserve that hold. If a restriction applied only to an ended relationship, handle it per exact scope rather than arbitrarily blocking or opening all relationships.

### 8.4. Assurance levels and proofing results

Proofing results must preserve subject, source, method, timestamp, and applicability conditions. Never pick the highest assurance label of the two profiles and apply it to every account, session, and relationship.

A strong authentication on account A does not become proof that account B's current session recently authenticated strongly. When a merge alters access paths, re-authentication or additional verification may be needed per policy.

### 8.5. Authentication factors and recovery channels

Do not copy passwords, keys, or recovery codes across profiles like ordinary data. Each method must be evaluated for registration source, control, scope, and policy compliance.

Old emails or phone numbers do not automatically become recovery channels on the canonical profile. Suspicious, revoked, or weakly registered factors must not revive after a merge.

When re-registration is needed, use a protected binding flow. Staff must never ask users to send passwords, OTPs, or recovery codes to assist migration.

### 8.6. Existing sessions and tokens

Identify which sessions lose validity due to identity, permission, or link changes. Revoking sessions of both the source profile and affected target accounts, then requiring fresh login per plan, may be necessary.

Tokens carrying the old identifier must never automatically convert into a higher-privileged identity simply because an alias exists. The system must maintain revocation enforcement or appropriate access-generation boundaries. New tokens are issued only after current authentication, account, and permission conditions pass.

## 9. External identity links and tenant boundaries

In OIDC, verified issuer and subject carry meaning within the integration scope. Subjects may be issued differently across clients or client groups; two different subject strings do not prove two different people, and identical emails do not prove the same person.

Migrating bindings must rely on trusted configuration and approved evidence. Never alter issuer or subject inside a signed token to make it look like the canonical profile's token. Protocol responses must be verified intact; internal mapping is a separate controlled step.

Uniqueness constraints on bindings must be defined within the right namespace, tenant, and provider relationship. Never let the same external identity be improperly attached to competing accounts, or pulled across tenants merely because login configurations share similar names.

An `email_verified` claim speaks to the email attribute under the source's semantics. It is not an instruction to merge every account sharing that email, does not replace same-subject proofing, and does not allow moving data across organizations.

When migrating IdPs, the plan must specify how to confirm correspondence between old and new identifiers. Do not infer that relationship from display names or let first login arbitrarily decide who owns a legacy profile.

## 10. Execution workflow and partial success state

An execution flow can be split into the following phases:

```mermaid
flowchart TD
    A[Detect duplicate candidates] --> B[Confirm same subject and scope]
    B --> C{Sufficient evidence?}
    C -- No --> D[Keep separate and route for review]
    C -- Yes --> E[Build impact plan]
    E --> F[Approve under authority]
    F --> G[Re-check versions and conditions]
    G --> H[Apply transition controls and handle old access]
    H --> I[Update local profile, links, and events]
    I --> J[Migrate at target systems]
    J --> K{Mandatory conditions reconciled?}
    K -- No --> L[Handle errors or halt per plan]
    L --> J
    K -- Yes --> M[Complete and monitor post-merge]
```

### Prepare and constrain concurrent changes

Identify which changes are paused during transition, such as adding authentication factors, IdP links, or granting privileges on affected accounts. Restriction scope and duration must be clear; never lock the entire system just because one profile is merging.

Before applying, re-check revisions, account state, suspension holds, and approvals. If the plan diverged from current data, route back to the appropriate step instead of proceeding on an old snapshot.

### Local transactions and distributed transition

Updating the canonical profile, source links, and event logs can execute inside one local transaction. Updates in remote applications still require dispatch, idempotent handling, confirmation, and reconciliation.

Successfully emitting an event does not prove an application migrated data properly. Nor can all systems be assumed to switch states atomically.

### Status must reflect reality

Statuses such as proposed, awaiting review, approved, applying, reconciling, completed, or error-handling required can be used. Names are illustrative; what matters is separating completed parts from inconclusive parts.

If protective controls at a mandatory system remain incomplete, do not open new access paths just to report merge success. For optional integrations, policy may allow completing other scopes while recording limits and pending state explicitly.

## 11. Pseudocode for applying a merge plan

The pseudocode below illustrates core guard conditions only, not a complete implementation:

```text
apply_merge(case_ref):
    plan = load_current_approved_plan(case_ref)
    require actor_is_authorized_for(plan.scope)
    require plan.has_required_approvals
    require plan.same_subject_evidence_is_acceptable
    require plan.tenant_and_relationship_rules_satisfied

    prepare_transition_controls(plan)
    require required_transition_controls_confirmed(plan)

    atomically:
        source, target = load_both_identities_for_update(plan)
        require source.revision == plan.source_revision
        require target.revision == plan.canonical_revision
        require current_holds_and_relationships_match_approved_plan(plan)
        require no_conflicting_merge_is_in_progress(source, target)

        apply_approved_attribute_decisions(plan)
        preserve_applicable_restrictions_and_provenance(plan)
        apply_approved_identity_links(plan)
        mark_source_as_merged_with_controlled_reference(plan)
        record_merge_history_and_pending_target_tasks(plan)
        mark_case_reconciling(plan)

    reconcile_required_targets(plan)
    complete_only_when_required_conditions_confirmed(plan)
```

Locking or version checks must be designed consistently so two merge requests cannot simultaneously use one profile in conflicting directions. Retries due to lost responses must recognize completed work; never create another alias chain or repeat permission shifts.

`prepare_transition_controls` may involve operations in external systems. If the local update subsequently fails, do not auto-restore revoked sessions or factors just to roll back. Maintain a safe state, record what was done, and route appropriately.

Similarly, after local commit, target-system workers must read current state and revision. Stale tasks must not overwrite suspension holds or new permission changes arising during reconciliation.

## 12. End-to-end example: contractor profile and employee profile

Mai previously held a contractor profile at a company. After converting to employee, a new workflow created a second profile. The company wants a unified identity management anchor while keeping history and separating work relationships.

### Step 1: Identify the exact subject

The system detects matching name and one matching contact channel. These signals only generate candidates. The responsible party reconciles organizational sources and necessary evidence to confirm both profiles belong to Mai within permitted scope.

If sources are insufficiently clear, both profiles stay separate. Never merge simply because Mai can currently log into one account and remembers the other account's name.

### Step 2: Build the plan

The employee profile is selected as canonical per management policy. The contractor relationship remains in history as ended; it is not converted into an active relationship.

Expired contractor project permissions are marked do-not-regrant. An admin account, if justified separately, continues being managed independently rather than turning into a login method for the regular account.

### Step 3: Handle assurance and access

The plan evaluates authentication factors, recovery channels, and sessions of affected accounts. Old recovery emails are not automatically added to the canonical profile. Sessions or tokens needing revocation are handled before opening new access paths per plan.

If the contractor profile carried a domain-wide security suspension hold for the subject, that hold must be preserved and evaluated per scope. The employee profile being active does not erase that hold.

### Step 4: Application migration

The project management application retains work history with original authorship while allowing authorized viewers to look up the link to the canonical profile. Never rewrite all historical events to the new identifier and lose source attribution.

Transferring contractor data view permissions to the employee account is reviewed separately by the application owner. Being the same person does not mean all data from the old relationship must automatically appear in the new relationship.

### Step 5: Complete and verify

Once mandatory target systems reconcile, Mai logs in fresh via an accepted flow. Permissions compute from the current employee relationship; expired permissions do not return.

Old tokens carrying the contractor identifier must not automatically gain employee permissions via the alias. The source profile is retained per data and history policy while ceasing to act as an independent registration or recovery path outside the plan.

## 13. Wrongful merges, rollbacks, and unmerging

Re-splitting capability must be considered before merging, not when an incident occurs. Know which changes are reversible from saved data and which impacts cannot be automatically undone.

Supporting data includes:

- Pre-change profiles and revisions within permitted storage scope.
- Provenance of migrated attributes, permissions, links, and relationships.
- List of target system actions alongside confirmation outcomes.
- Post-merge changes, to avoid overwriting valid new data.
- Requester, approvers, and basis of the initial decision.

If a wrongful merge is suspected, restrict affected access paths and evaluate the scope of exposed data or actions taken. Do not wait until full analysis finishes before reviewing access controls that might be wrong.

Unmerging should not merely restore an old database snapshot. Since the merge, new data, permission changes, or credential revocations may have occurred. Splitting requires a plan defining which data belongs to which subject, which permissions are allowed, and which items need re-registration.

Never restore revoked passwords, keys, or sessions just because they appeared in a pre-merge snapshot. Handle them per current security state.

If data disclosure or wrongful transactions occurred, treat it as an incident with real-world impact. Unmerging fixes link structures; it does not erase that data was viewed or actions were executed.

## 14. Logging, privacy, and operations

### Keep history tied to the true actor

Historical logs should preserve the acting identifier and original context. Metadata noting "which canonical profile this identifier now links to" can be added for authorized lookup, without rewriting history as though all past actions used the canonical account.

A merge record should answer: who requested, who approved, which basis was used, which data changed, which target systems confirmed, and how access changed.

Records must be protected against unauthorized edits or deletion. When validly correcting a mistake, keep a trail of the prior decision and correction basis rather than pretending the wrongful merge never occurred.

### Minimize data and review scope

Merge cases may contain identifying data, work relationships, and sensitive investigative details. Approvers should view only what is needed for their task; never assume every admin needs all evidence.

Never write passwords, OTPs, recovery codes, API keys, or tokens into plans or logs. Never replicate ID photos across all applications merely because identities were consolidated.

Retention policies must cover the canonical profile, source profile, aliases, evidence, and target copies. Never use merging as a way to bypass protection or data disposal rules of individual organizational scopes.

### Measure effectiveness and detect anomalies

Useful metrics include candidates awaiting review, merge rejection rate, plan re-approval frequency, confirmed wrongful merges, and target systems still unreconciled.

Monitor post-merge anomalies such as unapproved privilege increases, unplanned new recovery channels, or access from transitioned source identifiers. Investigate these signals in context rather than automatically concluding user fraud.

Never measure success solely by record count reduction. A workflow merging fewer profiles while maintaining accurate identity boundaries can be safer than blindly auto-merging many profiles without basis.

## 15. Common mistakes and self-check

| Design mistake | Consequence | Mitigation |
|---|---|---|
| Merging on matching email or name | Merging wrong people or organizations | Separate candidate finding from same-subject confirmation |
| Merging all accounts of one person | Loss of separation between regular, privileged, or relationship accounts | Clarify exact data layers and scope to consolidate |
| Unioning all permissions | Self-escalation or retaining expired permissions | Recompute from current sources, relationships, and approvals |
| Picking the highest assurance label | Attributing evidence beyond actual scope | Preserve source, timestamp, method, and result binding |
| Migrating all factors and recovery channels | Creating a weaker path into sensitive accounts | Evaluate and re-bind per approved plan |
| Old aliases inherit canonical profile rights | Old tokens receive broader rights | Separate historical lookup from access decisions |
| Dropping holds when choosing active profile | Bypassing security or lifecycle controls | Preserve applicable restrictions in exact scope |
| Rewriting all historical authorship | Loss of audit evidence | Keep original identifier and context, add controlled links |
| Reporting complete while target apps error | Inconsistent distributed state | Track jobs, handle retries, and reconcile |
| Unmerging by restoring all old data | Overwriting new changes or reviving revoked secrets | Build split plan based on provenance and current state |

**Scenario 1: Two accounts share the same verified email. Is that enough to merge?**

Inconclusive. Know which source verified the email, whether it can be reassigned, which scopes the profiles belong to, and what policy requires. Email verification does not by itself fully prove the same subject.

**Scenario 2: One profile holds admin permissions while the other has a more convenient login method. Can permissions and methods be merged?**

Not automatically. That alters the access path to privileges. Evaluate account separation, assurance levels, factor registration sources, and permission approvals; keeping the admin account separate may be required.

**Scenario 3: The source profile is suspended while the canonical profile is active. Can the source status be ignored?**

Not solely from status labels. Evaluate the hold's basis and scope. Restrictions still applying to the subject or relevant relationship must remain effective.

**Scenario 4: The system created an alias, so can a token carrying the old subject use new permissions?**

Do not infer that. Tokens and sessions must be evaluated under transition, revocation, and current permission policies. Aliases serve data correlation, not permission approval.

**Scenario 5: A merge mis-transferred data and was later unmerged. Can the incident be considered completely erased?**

No. Assess what data was viewed, what actions occurred, and which systems retain bad copies or links. Splitting is part of remediation, not a reversal of every realized impact.

A complete identity merge design must prove why profiles represent the same subject, which scope is consolidated, and how each access path is handled. Canonical profiles, permissions, authentication methods, restrictions, and history must each be governed on their own basis so deduplication never erodes IAM protective boundaries.
