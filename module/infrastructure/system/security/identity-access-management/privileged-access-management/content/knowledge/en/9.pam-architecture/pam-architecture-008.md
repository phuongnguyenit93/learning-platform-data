# Directory integration in PAM architecture

## 1. What problem does directory integration solve?

**Directory integration** connects a Privileged Access Management (PAM) system with authoritative sources of identities, accounts, groups, and related attributes to support authentication, authorization evaluation, and access lifecycle management.

A directory typically tells you where an account exists, whom it belongs to, whether it remains active, and what group memberships it holds. PAM uses that data under policy to decide who can see a managed object, request credentials, open administrative sessions, or receive temporary privileges.

For example, an engineer transfers from database operations to a development team. The directory group change must drive corresponding PAM permission updates. If PAM keeps relying on stale data, the engineer may retain production access after the job need has ended.

Directory integration is more than configuring a successful connection. A complete design must clarify:

1. Which source is authoritative for each piece of data.
2. How objects are identified across renames and lifecycles.
3. How groups or attributes map to PAM permissions.
4. How changes are detected and propagated to enforcement points.
5. What happens when data is missing, delayed, or unreachable.
6. What evidence proves grants and revocations actually took effect.

Lesson scope includes administrative accounts, service accounts, and sensitive infrastructure access. The goal is supporting privilege inventory, least privilege, JIT/JEA, credential management, and session monitoring using identities with clear provenance.

## 2. Distinguishing functions often lumped together

| Function | Core question | Example outcome |
|---|---|---|
| Authentication | Who is the principal logging in? | An identity verified under a trust mechanism |
| Identity lookup | What attributes and status does the object have? | Owner, account status, source identifier |
| Group membership resolution | What membership links does the principal have? | Resolved direct or indirect memberships |
| Synchronization | Which data must be copied or updated? | User records, groups, status, and relationships |
| Provisioning | Which accounts or links must be created, modified, or disabled? | PAM account created or deactivated |
| Authorization | What may the principal do in a specific context? | Allowed to request a session with a role on a target |
| Enforcement | Which constraints apply at the target? | Assign temporary rights, open gateway, or deny connection |

Functions may be bundled in one product, yet they carry distinct mechanisms and evidence.

Someone logging in successfully is not necessarily allowed to open an admin session. An account synced into PAM is not necessarily authorized to read secrets. A group appearing in the directory is not automatically eligible to serve as a privilege-granting group.

Similarly, PAM disabling an internal account does not prove active admin sessions, issued credentials, or target-side privileges have been revoked.

## 3. Directory, identity provider, and protocols serve different roles

A directory manages identity objects and relationships. An identity provider supplies authentication mechanisms and identity proofs to applications under a trust model. Both roles may sit on one platform, yet should not be treated as a single function.

Common mechanism groups:

| Mechanism | Purpose it can serve | Limitations to clarify |
|---|---|---|
| LDAP and corresponding transport-security mechanisms | Look up objects, groups, or authenticate depending on deployment | Does not inherently carry approval semantics or PAM permissions |
| SAML or OpenID Connect via identity provider | Federated login and passing identity assertions | Group claims may be incomplete or lag behind real-time changes |
| SCIM or provisioning APIs | Manage account and attribute lifecycles | Not interactive per-session authentication proof |
| Dedicated sync APIs or connectors | Read status, relationships, and changes from sources | Depends on permission scope and semantics of each source |

You cannot substitute a protocol name for a function. For instance, having federated login does not mean an offboarding de-provisioning workflow exists.

Identify which mechanism handles authentication, which provides account status, which supplies group memberships, and which enforces changes in PAM.

## 4. Reference architecture

~~~mermaid
flowchart LR
    H["HR governance or service owner source"] -->|Lifecycle events| D["Directory"]
    D -->|Objects, groups, status| C["Connector or sync engine"]
    D -->|Identity data per architecture| I["Identity provider"]
    U["User or workload"] -->|Authenticate| I
    I -->|Identity proof| P["PAM: authentication and policy"]
    C -->|Data with provenance and freshness| P
    M["Role mapping and resource scope"] --> P
    P -->|Issue credential or temporary access| V["Vault, broker, or enforcement point"]
    P -->|Open or manage session| G["Administrative gateway"]
    G --> T["Target system"]
    V --> T
    C --> A["Audit and monitoring"]
    P --> A
    T --> A
~~~

This is a logical model. Not every deployment needs every component or identical data flow paths.

Trust boundaries to define:

- Which directory sources the connector trusts and which scope it may read.
- Which issuers PAM trusts when accepting identity proofs.
- How identifiers in proofs correlate to directory records.
- Which PAM policies turn group data into permissions.
- Which components manage credentials, grants, and sessions once allowed.
- Which components confirm outcomes at the target.

If the directory or a directory admin account is compromised, attackers can alter inputs to PAM decisions. Encrypted connections and read-only connectors do not eliminate risks from a tampered data source.

## 5. Establishing authoritative sources

### 5.1. Do not use one source for every kind of truth

A responsibility model might look like:

| Data | Authoritative source in hypothetical design |
|---|---|
| Personnel status | Governed HR workflow |
| Login account status | Directory or identity platform |
| Group memberships | Corresponding group management source |
| Service account owner and purpose | Service catalog or app governance workflow |
| PAM roles, scope, and conditions | Approved PAM policy |
| Effective permissions on resources | Target-side configuration and authorization mechanism |
| Active sessions | Authoritative gateway or target system |

This table is an example division of duties, not a mandatory rule for all organizations. What is essential is clear data ownership and conflict-resolution rules.

A department field can aid classification, yet should not suffice as proof to grant administrative access if anyone can edit that field.

### 5.2. Define conflict resolution rules

Suppose HR marks someone terminated while the directory account is not yet disabled. Designs must specify which process closes that gap and which signal can block access immediately.

Do not let individual connectors pick whichever data is most permissive to keep granting access. Privilege-affecting decisions must follow agreed rules.

### 5.3. Attributes must carry provenance and freshness

A value like `active=true` is insufficient without knowing:

- Which object and source it belongs to.
- When it was last verified.
- Which scope of the sync completed.
- Whether errors or limits made results incomplete.

A successful user sync does not prove groups and memberships updated cleanly as well.

## 6. Stable identifiers and account linking

### 6.1. Do not use display names as permission keys

Usernames, emails, object paths, and group names can change. Old names can also be reassigned to new objects.

Use a reference key combining the identity source with an appropriate source object ID:

~~~text
principal_key = directory_id + source_object_id
group_key     = directory_id + source_group_object_id
~~~

Identifier stability must be verified against directory type and real lifecycles. Do not assume every attribute named ID remains immutable across migrations or restorations.

### 6.2. Rename vs. delete-and-recreate

If a group is renamed while remaining the same source object, mappings keyed by stable ID can be preserved per policy.

If a group is deleted and a new group is created with the same name, that is a new object. Never automatically assign the old group's privileges to the new group merely because names match.

History should preserve:

~~~text
Old object
  → applied privilege mappings
  → deletion or deactivation timestamp
  → related revocations.

New object with same name
  → new source identifier
  → fresh evaluation and mapping per authority.
~~~

### 6.3. Linking users and administrative accounts

One person may have a standard work account, an administrative account, and a separate emergency admin account. Maintain controlled linkage between the accountable human and those accounts.

Never infer links solely by stripping a "-admin" suffix from names. Naming conventions can be wrong, collide, or change.

Service accounts should also not be treated like human accounts merely because an owner attribute names an individual. When an owner leaves, transfer accountability and review the service's privileges; do not automatically disable all services through the same offboarding flow.

### 6.4. Avoiding cross-source identity collisions

Two directories may share identical usernames. A new issuer might emit the same subject value as an old issuer.

Bind identifiers to source and trust scope. If linkage results are ambiguous, never pick the first match or fall back to the broadest-privilege account.

## 7. Designing group-to-PAM-permission mappings

### 7.1. Separate source groups from effective roles

A mapping should specify:

~~~text
Identified source group
  → PAM role
  → resource set
  → permitted actions
  → additional conditions
  → time or session bounds
  → version and approver.
~~~

For example, members of a database operations group may request a production diagnostic session. That does not necessarily allow reading admin passwords, editing vault configs, or granting access to others.

Permissions should separate by function: view metadata, request access, approve, read or use credentials, administer policies, and view session evidence.

### 7.2. Do not auto-sync every group into a role

If every visible group automatically creates PAM privileges, creating a directory group becomes an out-of-band path to privileged access.

Maintain a governed mapping list with authorized approvers. Groups capable of granting PAM administration rights require strict protection because they affect the control plane itself.

### 7.3. Authority to edit groups is indirect privilege-granting authority

If a group maps to a production role, anyone who can add members to that group influences production privileges.

Check:

- Who edits group membership.
- Who changes group owners or management rights.
- Whether self-service group join exists.
- Whether automation modifies groups from another source.
- Whether evidence and alerts cover sensitive changes.

Directory permissions and PAM policy-admin permissions must be evaluated together. Protecting only the PAM UI misses privilege escalation via source groups.

### 7.4. Resolve role conflicts with explicit rules

One user may belong to multiple groups. Organizations must define how privileges combine, prohibitions, separation of duties, and conflicts of interest.

Do not assume the union of all groups is always permitted. A disabled account must not keep receiving access merely because it remains inside an allow group.

## 8. Nested groups and membership completeness

### 8.1. Direct membership vs. indirect membership

Example:

~~~text
User An
  → Regional SRE group
  → Production Operations group
  → PAM role production-operator
~~~

If policy allows nested group expansion, An may be evaluated via that chain. If policy checks only direct membership, the outcome differs.

Document explicitly which relationship type is used. Never let poorly understood defaults govern privileged access scope.

### 8.2. Controlling relationship expansion

When resolving groups, specify:

- Which group types qualify for access decisions.
- Whether nested groups are evaluated.
- Directory or trust-domain scope limits.
- Cycle detection and processing depth/limits.
- Handling unreadable groups or truncated results.
- Whether cross-source memberships are permitted.

A query returning a partial list must never be treated as complete. Pagination failures or child-group resolution failures must downgrade data-quality status.

### 8.3. Group claims inside tokens are not always the whole truth

Group information inside login tokens can be a point-in-time snapshot from issuance. Depending on mechanism, the list may be truncated, replaced with references, or omit relationships PAM requires.

A valid signature proves data came from a trusted issuer under the verification setup; it does not prove the group list is complete or fresh at decision time.

Designs must specify when claims suffice, when extra lookups are needed, and what happens if mandatory conditions cannot be verified.

## 9. Protecting connections and connector accounts

### 9.1. Transport security and server verification

Directory connections must use security mechanisms suited to the protocol and deployment. Verify server identity, trust chains, and target hostnames per configuration.

If using a mechanism that upgrades a connection to secure transport, ensure security requirements are met before sending sensitive data. Never silently fall back to an unprotected channel if the upgrade fails.

Do not disable certificate checks merely as a quick fix for connection errors. Operational procedures must handle certificate lifecycles and trust configuration.

### 9.2. Connectors hold only needed permissions

A connector that only reads users and groups rarely needs full directory administration rights.

Separate identities used to:

- Read and sync identity data.
- Modify group memberships for JIT if applicable.
- Manage privileged credentials.
- Administer integration configuration.

Separation limits blast radius and distinguishes read actions from privilege-creating actions.

### 9.3. Connector credentials fall inside PAM scope too

If a connector uses a password or key, that credential needs an owner, scoped permissions, protected storage, rotation, and a recovery plan.

Avoid circular dependencies: a connector needs to log into the directory to fetch credentials, while PAM needs that very connector to authorize recovery operations. The architecture must have a governed recovery path for this scenario.

### 9.4. Query scoping and input protection

Lookup scopes must be explicitly configured. Never concatenate user-supplied data directly into query expressions without proper escaping/handling for the syntax in use.

Encoding rules for filter values and distinguished-path identifiers can differ. Use APIs or libraries that build safe parameterized queries rather than arbitrary string concatenation.

If a connector can follow referrals to other sources, know the trust boundaries and corresponding connection policies. A resolution result must not automatically expand network reach or trusted sources beyond approved scope.

## 10. Synchronization, events, and reconciliation

### 10.1. Ways to receive changes

| Approach | Strength | Design considerations |
|---|---|---|
| Full-scope sync | Reconciles current state | Load, runtime, unreadable objects |
| Delta/change sync | Reduces data volume | Resume markers, missed events, changes older than retention |
| Near-real-time events | Can lower detection lag | Duplicate delivery, late arrival, out-of-order, disconnects |
| Decision-time lookup | Checks conditions close to grant | Latency, availability, scope, source consistency |

No single mechanism eliminates the need for reconciliation. Events can drop; scans can fail mid-run; reads can hit stale replicas.

### 10.2. Sync status needs sufficient granularity

Distinguish:

~~~text
Run started
  ≠ query completed
  ≠ all pages read
  ≠ group relationships fully resolved
  ≠ changes applied into PAM
  ≠ target-side permissions updated.
~~~

Recording a global `last_sync_success` can mask errors in a sensitive group. Freshness must be evaluated per source, data type, and decision-relevant scope.

### 10.3. Do not interpret read errors as lifecycle actions

If an object cannot be read due to timeouts or changed connector rights, do not assume the object was deleted.

Similarly, never treat a group list truncated by errors as definitely complete. Keep an `unknown` or `incomplete` status for policy to handle.

Mechanisms confirming deletion, loss of management scope, or deactivation must fit the data source. Never use an unexplained empty query result to execute uncontrolled bulk changes.

### 10.4. Sync must handle repeated deliveries

An event may be delivered multiple times. Re-applying the same change must not create duplicate accounts, duplicate grants, or duplicate permission links.

Persist source identifiers, appropriate checkpoints, and error history to support controlled replay. If using versions or event sequences, understand their scope; never treat a per-server sequence number as global time across all directory servers.

## 11. Caching, replication, and revocation latency

### 11.1. A change may traverse multiple layers

~~~text
Lifecycle change
  → directory receives change
  → replica or connector source reflects change
  → PAM ingests and applies data
  → stale caches or login proofs cease to be used
  → broker/gateway stops new issuance
  → target-side grants, credentials, and sessions are handled.
~~~

The delay from a change until access is no longer usable can exceed the sync interval.

In a serial path, it can be estimated as the sum of detection, application, refresh, and enforcement intervals. In practice, parallel steps and multiple access paths exist, so measure the slowest path still permitting actions within the evaluated scope.

### 11.2. Reading back does not always guarantee seeing the newest state

Directories can have multiple replicas with replication lag. Checking another server may return different data during propagation windows.

Designs must understand read sources, failover behavior, and how sensitive changes are verified. Never label a result "latest" solely because a query just completed.

### 11.3. Cache limits by decision type

Different freshness requirements can apply to:

- Viewing low-sensitivity metadata.
- Requesting production credentials.
- Approving a privileged session.
- Modifying policies or granting PAM administration rights.

Cache bounds must be set by risk and operational need. No single TTL fits every action by default.

Last-known-good data may sustain operations within defined limits, yet must never become indefinite access when the source can no longer be verified.

## 12. Joiner, mover, and leaver lifecycles

### 12.1. Joiner: having an account does not mean having privileges

When someone joins, a PAM account or identity link may be created. Production privileges must depend on business need and approved mappings.

Never clone all permissions of a peer with the same job title merely to speed up onboarding. That peer's rights may include exceptions or obsolete permissions.

### 12.2. Mover: handle old permissions alongside new ones

When someone transfers teams, assess both newly granted permissions and permissions to remove.

Adding new groups while keeping old ones lets users accumulate privileges across role changes. Also review direct PAM grants, out-of-directory rights, and active exceptions.

### 12.3. Leaver: stopping new grants is not enough

When a user leaves or is suspended, workflows may need to:

1. Block new authentication or proofs at the appropriate source.
2. Block new requests and renewals in PAM.
3. Revoke roles or grants within managed scope.
4. Handle previously issued or exposed credentials.
5. Terminate related sessions per policy and enforcement capability.
6. Check direct permissions, secondary accounts, and access paths outside PAM.
7. Retain evidence of each step and any residual items.

If the user already knew a shared account's password, removing them from a group does not make them forget it. Handle the credential and corresponding usage paths.

### 12.4. Service accounts have their own lifecycle

Service accounts must link to a service, workload, owner, and consumers. An owner's departure signals responsibility transfer and review—not automatic proof that the service is no longer needed.

When a service is decommissioned, verify permissions, credentials, jobs, consumers, and related accounts are cleaned up. A status field in the directory alone does not prove infrastructure cleanup is complete.

## 13. How does directory integration support JIT and JEA?

### 13.1. Directory groups can serve as eligibility criteria

Membership in a group may qualify someone to request access, yet still require justification, approval, time bounds, and resource limits.

~~~text
Eligible group
  → specific work request
  → condition evaluation
  → approval if required
  → time-bound privilege or credential grant
  → monitoring and revocation.
~~~

This avoids turning group membership into standing administrative rights.

### 13.2. Temporary group addition does not automatically make all privileges temporary

A JIT model might add an account to a target group and remove it after expiry. However, existing login tokens, permission caches, or open sessions may continue reflecting prior rights.

Verify at the target:

- When group changes take effect in authorization decisions.
- Whether re-login or re-authentication is required.
- When removed from a group, whether active sessions are affected.
- Whether persistent rights or changes were created during the grant window.

A successful group-removal task proves group membership changed within observable scope; it does not prove all sessions lost privileges.

### 13.3. JEA requires capability limits at enforcement points

A group named "diagnostic-only" is insufficient if the target role still permits editing configs or creating new admins.

Task restrictions must be enforced by target roles, endpoints, gateways, or appropriate mechanisms. The directory supplies identity and relationship signals; actual privileges must be verified separately.

## 14. Logical configuration and access decision examples

The structures below are illustrative pseudocode, not syntax of a specific product. Identifiers and conditions are hypothetical data.

~~~yaml
directory_source:
  directory_id: corp-production
  identity_key: source-object-id
  read_scope: approved-operations-population
  membership_mode: explicitly-approved-nested-groups
  require_complete_membership_result: true

role_mapping:
  source_group:
    directory_id: corp-production
    object_id: group-db-operations-042
  pam_role: database-diagnostic-requester
  target_scope: production-database-approved-set
  allowed_action: request-diagnostic-session
  secret_export: false
  approval_required: true
  freshness_policy: production-privileged-access
~~~

`secret_export=false` expresses a policy requirement in this example; it takes effect only if the product and execution flow actually enforce that limit. Never infer existing product features from an illustrative config field.

A decision model:

~~~text
evaluate_access(authentication, requested_action, target):
    subject = verify_and_resolve_subject(authentication)
    if subject is unknown or ambiguous:
        return DENY

    identity_state = load_state_with_provenance(subject)
    if identity_state is disabled or deleted:
        return DENY

    if not freshness_policy_satisfied(identity_state, requested_action):
        return NOT_AUTHORIZED_WITH_CURRENT_EVIDENCE

    membership = resolve_membership_under_configured_scope(subject)
    if membership is incomplete or unverifiable:
        return NOT_AUTHORIZED_WITH_CURRENT_EVIDENCE

    role = resolve_approved_mapping(membership, requested_action, target)
    if role is absent:
        return DENY

    if not required_conditions_verified(subject, role, target):
        return DENY

    record_policy_version_and_evidence_references()
    return PERMIT_FOR_DEFINED_ACTION_AND_SCOPE
~~~

The pseudocode emphasizes data quality as a decision input. It does not replace full authentication, separation of duties, approvals, or target-side privilege limits.

Lower-sensitivity access may have different freshness policies. Exceptions must be stated explicitly rather than silently dropping conditions on system errors.

## 15. Multiple directories, domains, and environments

### 15.1. Trust relationships do not automatically grant PAM rights

Two domains may trust each other for authentication, yet PAM still needs policies governing allowed identity sources, groups, and resources.

Never merge all users across all sources into an undifferentiated namespace. Identities in a test environment should not elevate to production privileges merely via matching group names.

### 15.2. Normalization must preserve source semantics

Name comparison, case sensitivity, and attributes can depend on the source. Normalize under verified rules, retain source identifiers, and flag conflicts.

Do not use arbitrary string-manipulation rules as the sole basis for linking privileged identities.

### 15.3. Source migrations must preserve history and review rights

When migrating directories or switching issuers, the same person may receive a new source ID. Use an authoritative linking process, handle legacy rights, and preserve historical traceability.

Never inherit privileges automatically merely because emails match. Nor should you overwrite old history to make reports appear as one continuous object since inception.

## 16. Operating when the directory or connector fails

### 16.1. Distinguish source errors from privilege changes

Scenarios carry different meanings:

| Scenario | What can be concluded |
|---|---|
| Source confirms account disabled | Lifecycle change requiring enforcement |
| Cannot reach source | Current state unverifiable |
| Group query throttled/truncated | Relationship results may be incomplete |
| Connector credential expired | Integration error; does not prove all users lost access |
| Replica lagging | Change propagation delay may exist |
| Policy mapping validly deleted | Rights via that mapping must be handled within scope |

Never collapse all errors into "user does not exist," nor into "keep all privileges intact."

### 16.2. Specify behavior per action

For new production credential or privilege grants, unverifiable mandatory conditions should not be treated as met.

For active sessions, apply risk-based mechanisms: bound continuation, block new requests, require re-authentication where possible, or terminate sessions per procedure. Understand operational impact and enforcement capabilities.

Never create an automatic fallback making all users local administrators when the directory fails.

### 16.3. Emergency paths must avoid the same failure point

If a break-glass path relies on the failing directory for credentials or approvals, it may fail to support recovery.

Emergency designs need accountable owners, credential protection, trigger conditions, scope limits, evidence, and post-incident review. Independence from the directory does not mean dropping all safeguards. Manage lifecycles and test emergency usability per policy.

## 17. Audit and audit evidence

### 17.1. Event groups to correlate

~~~text
Directory change
  → connector receives or detects
  → PAM updates state
  → corresponding policy evaluated
  → privilege, credential, or session modified
  → enforcement point confirms outcome.
~~~

Each step needs a timestamp, actor or component, scope, and outcome. Distinguish occurrence, ingestion, and application timestamps where supported by the source.

An illustrative event:

~~~json
{
  "event_type": "pam_membership_change_applied",
  "directory_id": "corp-production",
  "subject_object_id": "user-017",
  "group_object_id": "group-db-operations-042",
  "change": "membership_removed",
  "mapping_version": "mapping-v12",
  "pam_effect": "new_diagnostic_session_requests_denied",
  "source_change_reference": "change-081",
  "processing_reference": "sync-204"
}
~~~

This event describes only PAM applying the change to new requests. It does not prove old sessions closed or secrets were rotated. Those outcomes require separate events and evidence.

### 17.2. Preserve history; do not back-derive from current state

Current group lists do not prove which groups a user belonged to when a session was granted yesterday.

Evidence must suffice to reconstruct or explain past decisions: source identity, mapping version, relationship resolution result, data freshness, and additional verified conditions.

If full source data cannot be stored due to data or privacy constraints, design references and evidence meeting audit requirements while documenting traceability limits.

### 17.3. Keep secrets out of integration evidence

Logs must not contain bind passwords, raw auth tokens, private keys, or PAM-managed credential values.

Group details and org structure can also be sensitive. Restrict viewers, editors, data exports, and retention periods per organizational requirements.

## 18. End-to-end scenario: engineer leaving the production team

### 18.1. Context

An belongs to the production database operations group and is allowed to request diagnostic sessions via PAM. Opening a session requires approval, and target actions are bounded by a diagnostic role.

An transfers to another team. Directory groups must be updated, and impact across all related access paths must be verified.

### 18.2. Illustrative timeline

Timestamps below illustrate tracking only, not universal SLA targets:

| Time | Event | What has been proven |
|---|---|---|
| 10:00 | Directory source confirms group membership removal | Source relationship changed within confirmed scope |
| 10:02 | Connector detects and completes related resolution | PAM holds fresh input data |
| 10:03 | PAM updates effective mapping | New session requests via that role are denied |
| 10:04 | Temporary target grant removed and read back | Specific grant has been handled |
| 10:06 | Gateway confirms related session terminated | Tracked session closed |
| Afterward | Review direct rights and exposed credentials | Identifies remaining access outside the group path |

Do not conclude all privileges are revoked solely from the 10:03 row. Outcomes must tie to what was actually checked.

### 18.3. Investigative questions

- Does An hold any direct roles in PAM?
- Is An's dedicated admin account accurately linked to their HR identity?
- Does An belong to another privilege-granting group via nested relationships?
- Did An read any credentials still usable outside the gateway?
- Do target sessions exist independently of the gateway?
- Are there local rights, keys, or grants outside the integration path?
- Which source and mapping version did the decision rely upon?

If another privilege path remains, remediate that path rather than altering reports to look only at the recently removed group.

## 19. Implementation testing and operational metrics

### 19.1. Scenarios to verify

| Scenario | Expected observation |
|---|---|
| Valid user with no mapping | Gains no PAM privileges merely from successful login |
| Disabled account still in group | Cannot keep receiving new grants via that group |
| Group renamed | ID-based mapping works per design |
| Group deleted and recreated with same name | Does not auto-inherit old privileges |
| Nested relation with cycle or incomplete read | Incomplete result not treated as full evidence |
| Temporary directory or connector outage | New grants and active sessions follow policy |
| Removing a member from a sensitive group | Measurable latency from source change to effect at each layer |
| Two sources share the same username | No mis-linked identities |
| Connector credential rotation | Connectivity recovers cleanly without expanding rights |
| Service account changes owner | Accountability transfers; rights reviewed per need |

These verifications evaluate implementation behavior. Seeing "success" in a connection configuration UI is only partial evidence.

### 19.2. Metrics to monitor

- Change detection and application lag per source and data type.
- Time from losing eligibility to blocking new requests.
- Time from revocation decision to effect on targets and sessions.
- Count of objects or relationships in `unknown`/`incomplete` states.
- Data age of groups used for sensitive privilege grants.
- Mappings pointing to deleted, out-of-scope, or ownerless groups.
- PAM accounts holding privileges without an identity source or valid basis.
- Membership changes in PAM-administration groups.
- Connector authentication errors and incomplete reconciliation runs.

Do not use synced user count as the sole metric. Syncing many objects does not prove privileges were narrowed or revoked on time.

## 20. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using email or group name as sole permission key | Renames or reassignments cause wrong links | Bind source and object IDs |
| Successful login equals admin access | Conflates authentication with authorization | Evaluate role, scope, and conditions separately |
| Every group auto-creates a PAM role | Group creation becomes privilege escalation | Governed mappings with approval and clear scope |
| Ignoring nested groups | Misses effective rights or over-grants | Define relationship resolution explicitly |
| Treating group claims as always complete and fresh | Uses incomplete or stale data | Verify semantics, freshness, and fallback lookups |
| Read-only connector using broad admin rights | Larger blast radius if compromised | Task-appropriate accounts and permissions |
| One sync success proves all data is fresh | Masks scope-specific errors | Track granular quality and freshness |
| Group removal assumed to close all sessions | Rights persist in tokens or connections | Manage grants, credentials, and sessions separately |
| Removing only group access, ignoring direct grants | User retains alternate access paths | Reconcile all authorization bases |
| Retaining privileges indefinitely on directory failure | Removes risk exposure bounds | Explicit freshness policies and error handling |
| Break-glass depending on the failing directory | Unusable for recovery when needed | Design and test independent emergency paths |
| Using current group lists to explain past access | Cannot reconstruct historical decisions | Retain historical snapshots and evidence versions |

## 21. Applied exercise

A PAM system allows members of group `Prod-Admins` to retrieve the password of a shared administrative account. PAM accounts are linked by email. Sync runs on schedule, yet the dashboard shows only the last run. When someone is removed from the group, PAM blocks new password requests; open SSH sessions are not tracked.

Analyze:

1. Why can linking by email introduce risk?
2. What must be known about permissions to edit `Prod-Admins`?
3. What does the current dashboard fail to prove?
4. Which layers were affected by group removal, and which were untouched?
5. If the user already knew the shared password, what additional measures are needed?
6. How can this move from standing broad rights to task-based access?

Analysis guidance:

- Clear source-bound identifiers and handling for edits, reassignments, or duplicate emails are needed.
- Whoever can modify the group influences rights to retrieve admin credentials.
- The latest run does not prove all pages, groups, and mappings updated.
- Blocking new password retrieval neither invalidates copied passwords nor closes sessions.
- Manage credentials, direct login paths, and related sessions per incident scope.
- Narrow target roles, separate request rights from secret export, add time bounds, approvals, and appropriate gateways. Every constraint needs an enforcing component and evidence.

## 22. Key points to remember

Directory integration brings identity and lifecycle data into PAM decisions. It creates control value only when identifiers, authoritative sources, mappings, freshness, and failure handling are clearly designed.

Group membership is one policy input. Effective privilege also depends on PAM roles, credentials, grants, target-side mechanisms, and session state.

To evaluate an integration flow, trace a change from source to blocking new requests, handling target-side rights, and final session state. Each step needs an accountable party, verification scope, and matching evidence.
