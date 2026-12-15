# Privileged Account Discovery

## 1. Discovery Determines Which Privileges Actually Exist

In Privileged Access Management (PAM), **discovery** is the process of finding, normalizing, and verifying accounts and privilege-granting paths that can impact sensitive resources. Results need to show which account has what capabilities, on which resources, through which mechanisms, who is accountable, and whether the evidence is still sufficiently fresh.

A list of users with "admin" in their names is not a reliable discovery result. A normal-looking account may be a member of nested groups and thereby inherit administrative privileges. A service account may modify a deployment pipeline, thereby impacting a more powerful deployment identity. Conversely, an account named `admin-report` may only have permission to view reports.

Discovery supports practical PAM decisions:

- Inventorying privileged access of humans, service accounts, and workloads.
- Identifying standing privileges to narrow under least privilege or transition to JIT/JEA.
- Identifying credentials and dependencies that require vaulting, rotation, or ephemeral credential mechanisms.
- Identifying sessions and operations that require monitoring.
- Providing evidence for audits and scoping during incident response.

Discovery is the step that builds visibility and evidence. It does not by itself mean privileges have been revoked, credentials have been vaulted, or session monitoring has been enabled. Those actions must be implemented and verified separately on the relevant systems.

## 2. Distinguishing Identity, Account, Credential, and Privilege

If a data model collapses these concepts into a single "user" column, discovery will easily suffer from duplicates or blind spots.

| Concept | Meaning | Example |
|---|---|---|
| Subject identity | Human or workload that the organization needs to identify | Employee Lan; data backup workload |
| Account or principal | Technical representation used by a system for authentication or authorization | Local account; directory account; service principal |
| Credential | Means of proving or using an identity | Password, key, certificate, token |
| Group or role | Structure aggregating subjects or defining a set of permissions | Operations group; database admin role |
| Role assignment / permission grant | Granting relationship within a specific scope and set of conditions | Account assigned a role on a project |
| Effective privilege | Capability permitted by the system after evaluating relevant rules | Allowed to modify authentication settings on target host |
| Accountable owner | Individual or group accountable for justifying and deciding lifecycle usage | Platform team owning the deployment account |

One person can own multiple accounts. One shared account can be used by multiple people. One service account can have multiple credentials. Therefore, counts of people, accounts, and credentials cannot be used interchangeably in reports.

Groups and roles must be inventoried to explain privilege paths, but should not automatically be counted as interactive login accounts. A role can be assumed temporarily; a session originating from a role should be linked back to the original subject rather than treated as an entirely new person.

A credential is an object that needs governance, not always an independent identity. For example, multiple keys belonging to the same account should not cause that account to be counted as multiple distinct privileged accounts.

## 3. Defining "Privileged" Before Searching

A privileged account is an account capable of performing actions with an impact level requiring special control within the scope under consideration. Not only permissions named "administrator" fall within PAM scope.

Key capability groups to consider include:

| Capability group | Examples of impact |
|---|---|
| System administration | Changing OS configuration, managing services, installing software |
| Identity administration | Creating accounts, resetting credentials, adding members to admin groups |
| Access / privilege administration | Assigning roles, modifying access policies, changing grant conditions |
| Secret control | Reading, issuing, modifying, or using sensitive credentials |
| Sensitive data control | Broad reads, data export, modifying or deleting critical data |
| Security control administration | Disabling logs, altering monitoring configuration, modifying security policies |
| Infrastructure and deployment control | Modifying pipelines, controlling agents, deploying code into critical environments |
| Impersonation or role assumption | Executing under another identity or assuming a stronger role |

Each capability must be tied to a resource and scope. Administrative privilege in a test environment does not automatically become administrative privilege in production. Read access to a public table is also different from exporting an entire customer dataset.

### 3.1. Direct and Indirect Privileges

**Direct privileges** are assigned straight to an account, such as an administrative role on a server.

**Indirect privileges** arise through groups, inherited roles, role-assumption relationships, or the ability to control a component running with stronger privileges.

~~~text
Account Lan
  -> member of Operations group
  -> Operations group belongs to Server-Admins group
  -> Server-Admins group administers host S1
~~~

Listing only direct members of the Server-Admins group would miss Lan. Discovery needs to collect enough relationship edges to explain this path.

Another path is conditional:

~~~text
Account build-bot
  -> can modify pipeline definition
  -> pipeline can run using deployment identity
  -> deployment identity has privileges in production environment
~~~

This second path requires further verification: are changes required to be approved, can the editor trigger execution, are credentials provided to that branch, and does the target environment enforce separate restrictions? Seeing only the two endpoints of a path is not enough to assert that the account can execute every action at the end of the path.

### 3.2. Candidates vs. Verified Privileges

A clear conclusion model can include:

- **Candidate:** indicators suggest privilege relevance, but data is insufficient.
- **Verified from evidence:** relevant data and rules are sufficient to conclude a specific capability within the evaluated scope.
- **Undetermined:** missing policies, conditions, or data needed to reach a conclusion.
- **Outside the applied privilege definition:** evaluated and does not meet the criteria within the recorded scope and point in time.

Do not use a single "non-privileged" status to hold both evaluated results and cases where data could not be read. These two cases carry different risk meanings.

## 4. Defining Scope and Data Sources

Discovery should begin with an authorized list of sources to inspect: environments, tenants, directories, projects, clusters, servers, databases, or devices. For each source, record the scope, accountable owner, connection method, and collection limits.

An existing asset inventory helps establish the initial scope but may miss systems. Therefore, cross-reference against multiple available authoritative sources such as asset catalogs, provisioning platforms, connection configurations, and input from operations teams. Do not interpret the absence of an asset in a catalog as proof that the asset does not exist.

Common source categories to review include:

| Source | Objects to discover | Key relationships or metadata |
|---|---|---|
| Directory or identity provider | User accounts, groups, application identities | Group membership, nested groups, roles, account status |
| Operating systems and hosts | Local accounts, admin groups, service execution accounts | Local admin rights, privilege elevation mechanisms, service execution principals |
| Cloud platforms | Principals, roles, workload identities | Role assignments, resource scopes, conditions, and role assumption relationships |
| Databases | Accounts, roles, and access groups | Administrative rights, role inheritance, data scope |
| Container or orchestration platforms | Service accounts, subjects granted permissions | Role bindings, cluster or namespace scope, workload control capabilities |
| CI/CD and automation | Bot accounts, agents, deployment identities | Who can edit pipelines, who can trigger runs, execution identities |
| Network and infrastructure management devices | Device admin accounts, centralized auth sources | Privilege levels, access methods, emergency accounts |
| Existing vaults and PAM systems | Managed accounts or credentials | Owners, linked resources, management and rotation status |

An account already in a vault is not necessarily the only privileged account on a resource. Conversely, a discovered privileged account not yet in a vault is not automatically a violation; the system might use ephemeral credentials or another management mechanism. Cross-check against the policy applicable to that account type.

Sign-in records and usage logs help show whether an account has been active recently. They do not replace permission configuration data: the absence of usage logs does not prove a privilege does not exist.

## 5. Designing a Verifiable Discovery Flow

~~~mermaid
flowchart TD
    A[Define scope and privilege criteria] --> B[Collect from authorized sources]
    B --> C[Normalize accounts and relationships]
    C --> D[Evaluate privileges and conditions]
    D --> E[Link owners and context]
    E --> F[Reconcile results and gaps]
    F --> G[Prioritize remediation and track changes]
    G --> B
~~~

### 5.1. Collecting with an Appropriate Identity

Use a collection identity with the necessary read permissions within the exact scope. Some systems require higher read permissions for security data than ordinary reads; document and restrict those permissions rather than granting full administrative rights to the collector by default.

The collector should be managed as a high-sensitivity service identity:

- Has an accountable person or group.
- Restricted in sources, resources, and operations.
- Credentials protected with an appropriate lifecycle.
- Activity logged to distinguish it from human administrative access.
- Has no configuration modification permissions just because its current job is reading configuration.

Do not verify a privilege path by arbitrarily logging in via impersonation, creating new accounts, or executing changes on the target system. Evaluating configuration and evidence is the first step; active testing is only performed within authorized scope with a separate operational plan.

### 5.2. Collecting the Status of the Collection Run

Beyond accounts and relationships, you need to know how completely the collection succeeded:

~~~text
source_id
scope_requested
scope_observed
collection_started_at
collection_finished_at
collection_result: complete | partial | failed
unreadable_objects
pagination_complete
collector_identity_reference
error_reference
~~~

This is an illustrative field model. A `complete` status must have a defined meaning—for example, all pages of data for that scope were read within the capabilities of the API and the collector's permissions. It does not prove that no other assets exist outside the scope.

If an API returns only the first page or skips objects lacking read permission, the result should not be published as a complete inventory. "No records exist" and "records could not be read" must be represented differently.

### 5.3. Normalizing Before Concluding

Data from different sources must be mapped to a common model while preserving source provenance. Do not drop grant conditions, domain names, or resource scopes just to make a table shorter.

For example, the following two records should not be merged by name:

~~~text
source = host-A, account_id = local-1001, account_name = operator
source = host-B, account_id = local-1001, account_name = operator
~~~

Both the name and local ID can be identical on two different hosts while still being two separate accounts. Identification keys must include the source scope and appropriate object type.

## 6. Modeling a Discovery Finding

A useful record must preserve the evidence supporting the conclusion. The YAML below illustrates the data model, not configuration for a specific product:

~~~yaml
finding:
  finding_id: finding-042
  account:
    source_scope: directory-lab
    source_object_id: principal-218
    display_name: ops-lan
    type: human_admin
    enabled: true
  responsibility:
    owner_reference: team-platform
    owner_status: confirmed
  target:
    source_scope: host-lab
    resource_id: server-01
    environment: production
  privilege:
    capability: administer_operating_system
    assignment_kind: indirect_group_membership
    path:
      - principal-218
      - group-ops
      - group-server-admins
      - server-01
    assessment: verified_from_configuration
    conditions_reference: policy-evaluation-042
  evidence:
    source_references:
      - directory-observation-012
      - host-observation-031
    observed_at: '2026-11-26T03:00:00Z'
    collection_run: run-007
    collection_result: complete
  lifecycle:
    review_state: awaiting_owner_review
    management_state: not_yet_assessed
~~~

The value `verified_from_configuration` states only the evidence type; it does not pretend a successful login was performed. If authorized verification was conducted at the target, record that additional evidence type separately.

Data groups typically required:

| Group | Question the data must answer |
|---|---|
| Stable identifier | Which object is this at which source? |
| Resource and scope | Where does the privilege apply, and in which environment? |
| Capability and grant path | What can it do, directly or through which relationships? |
| Conditions and limits | Are there time windows, approvals, contextual conditions, or other limits? |
| Accountability | Who is accountable, and is it confirmed or inferred? |
| Evidence and freshness | Based on which sources, observed when, and was the source read completely? |
| Remediation state | Has it been reviewed, managed, or granted an approved exception? |

Do not store password values, private keys, or tokens in discovery records. When linking to a vault or credential issuance system, use reference IDs and authorized metadata.

## 7. Deduplication and Identity Linking

### 7.1. Technical Keys vs. Display Names

Account names can change; email addresses can change or be reused; a deleted account can be recreated with the old name. Prefer stable object IDs provided by the source and keep them paired with the source scope.

Example logical key:

~~~text
account_key = (source_scope, object_type, source_object_id)
~~~

Even with stable IDs, you must understand source lifecycle rules. If a system allows ID reuse after deletion, add creation evidence or version metadata so histories are not mistakenly linked.

### 7.2. One Person with Multiple Accounts

Lan may have a standard work account, a directory admin account, and an assigned emergency local account. Linking them to Lan helps assess overall privileges, but the accounts still need independent lifecycles and evidence.

Do not collapse everything into a single row, which loses track of which account is locked, which is active, and which still has unmanaged credentials.

### 7.3. Service Accounts and Shared Accounts

The name `svc-backup` is an indicator, not complete proof of account type. Cross-check against the consuming service, deployment configuration, and owning team. A service account can still be used by humans for interactive login if the system does not restrict it.

For shared accounts, distinguish:

- The accountable owner of the account.
- Those authorized to use it.
- Who actually used it in a specific session.

Do not take the most recent signer-in as the default owner. Misassigning ownership can reduce access reviews to a rubber-stamp exercise.

## 8. Evaluating Effective Privileges and Privilege Paths

A simple union of all roles does not necessarily reflect effective privileges. Many systems also evaluate conditions, scope limits, activation state, deny rules, or custom authorization mechanisms.

A structured evaluation approach:

1. Start from the account or principal under evaluation.
2. Expand group memberships and inheritance within the authorized scope.
3. Identify roles, role-assumption capabilities, and related permission grants.
4. Bind each permission to its resource and applicable conditions.
5. Evaluate according to target system semantics, including relevant restriction mechanisms.
6. Record the grant path, conclusion, and missing data.

Pseudocode to find candidate paths:

~~~text
for principal in discovered_principals:
    relationships = traverse_authorized_relationships(
        principal,
        stop_on_cycle = true,
        stay_inside_allowed_scope = true
    )

    for candidate_path in relationships:
        if candidate_path.is_incomplete:
            record_unknown(candidate_path, missing_evidence)
            continue

        evaluation = evaluate_target_authorization_semantics(
            candidate_path,
            observed_policies,
            applicable_conditions
        )

        record_assessment(candidate_path, evaluation, evidence_references)
~~~

This is an algorithmic illustration, not a universal authorization evaluator for all platforms. Group cycles, pagination, and depth limits must be handled. If traversal stops due to a technical limit, record the path as insufficiently explored; do not conclude that no further indirect privileges exist.

### 8.1. Eligible Privileges Differ from Active Privileges

A person may be eligible for a JIT role without having activated it yet. Discovery should store both states:

- Capability to request or activate the privilege under policy.
- Currently active privilege, with expiration time if applicable.

Both matter, but eligible privileges should not all be reported as active standing administrative privileges. At the same time, the ability to self-activate a powerful role still requires evaluation of conditions, controls, and evidence.

### 8.2. Indirect Control Paths Must Describe Conditions

An account that can edit a pipeline cannot necessarily edit a pipeline running in production. Someone administering a code repository cannot necessarily read deployment credentials. Document the conditions connecting the path instead of turning a candidate graph into a guaranteed conclusion.

If branch protection rules, approval rules, or secret issuance scopes could not be read, keep the path in an undetermined state and request verification. Exploitation is not required to describe missing conditions.

## 9. Finding Owners and Prioritizing Remediation

Discovery results need recipients to act on them. A privilege finding without an owner tends to sit indefinitely in reports without remediation.

Ownership correlation sources can include application catalogs, account provisioning records, deployment configurations, operations groups, and resource manager confirmation. Record the confirmation level: confirmed, inferred from which source, or undetermined.

**Owner undetermined** is a state requiring investigation, not an automatic account deletion order. That account might be serving backups, recovery, integrations, or critical scheduled jobs.

Prioritization should consider multiple dimensions:

| Factor | Examples to watch for |
|---|---|
| Impact level | Can change permissions, read secrets, disable monitoring, or affect many resources |
| Resource scope | Production infrastructure, central identity systems, sensitive data |
| Accessibility | Direct login paths, administrative paths spanning multiple systems |
| Persistence | Standing privileges, long-lived credentials, shared accounts |
| Lifecycle governance | No owner, owner has left the organization, missing business purpose |
| Usage signals | Anomalous activity or mismatch with declared function |
| Evidence quality | Insufficient or stale sources leaving exposure undetermined |

Lack of recent usage signals does not mean an account is unneeded. Emergency accounts may rarely be used yet still require tight governance. Conversely, frequent activity does not prove broad privileges are justified.

Post-confirmation remediation options can include: keeping privileges with a narrower scope, moving to JIT/JEA, managing credentials in a vault, using appropriate workload identities, monitoring sessions, or removing unnecessary privileges. For service accounts, dependencies and recovery plans must be identified before changing credentials or revoking permissions.

## 10. Continuous Discovery and Change Reconciliation

One-time discovery describes only the observed sources at that point in time. New accounts, new roles, temporary permissions, and group changes can appear immediately after collection.

Combine the following approaches:

- **Event-driven collection:** ingest changes from supporting sources to reduce detection latency.
- **Periodic reconciliation:** re-read state within scope to catch missed events and correct drift.
- **On-demand inspection:** refresh relevant sources during major changes or incidents.

Events can arrive late, duplicated, or out of order. Every update should preserve timestamps, object IDs, and idempotent event identification. An older event should not overwrite newer state without reconciliation rules.

### 10.1. Not Seeing an Account Again Does Not Mean It Was Deleted

Suppose `svc-backup` appeared in the previous run and is missing in the next. Possibilities include:

- The account was deleted.
- The account moved to another scope.
- The collector lost read permission.
- The API errored or returned incomplete pages.
- Filters or collection configuration changed.

Only conclude deletion or loss of privilege when appropriate evidence exists: a reliable deletion event, confirmation response from the source, or a complete reconciliation run whose source semantics support that conclusion. While unclear, retain historical records and flag for verification.

### 10.2. Short-Lived Privileges and Ephemeral Identities

A JIT role lasting a few minutes may not show up in a daily scan. In such cases, ingest grant or activation events alongside state snapshots.

Do not count each temporary session as a long-term admin account. Link the session to the original identity, grant instance, duration, and resource. On the other hand, do not overlook privileged sessions merely because the original principal appears to hold no standing privileges.

## 11. Coverage and Result Quality

"Found 200 accounts" is an observation count; it does not tell you how much of the environment was explored.

A coverage report needs to distinguish:

| Metric | Interpretation |
|---|---|
| Resources in known scope | Denominator based on the managed source list |
| Resources with complete collection | Sufficient data read per defined criteria |
| Resources with partial collection | Data obtained, but missing objects, read permissions, or relationships |
| Resources with failed collection | No valid collection for the observation period |
| Findings with undetermined owner | Found, but no confirmed accountability attached |
| Findings with incomplete privilege evaluation | Candidate path exists, but conditions or evidence are missing |
| Stale records | Evidence older than the threshold appropriate for the source's risk |

For example, suppose there are 12 servers in known scope: 9 completely collected, 2 partially, and 1 failed. The completeness rate for that scope is 9 / 12 = 75%. Do not add the 2 partial servers and claim over 90% completeness.

Nor does 75% describe servers not yet in the scope list. Reports should state the basis for the denominator and when the asset list was updated.

Across the 9 completely collected servers, if 8 accounts have direct privileges and 4 additional accounts have only indirect privileges, you can report 12 distinct privileged accounts in the observed set. If an account appears in both groups, deduplicate by identifier before totaling.

Do not use a single confidence score to mask critical gaps. A record with confirmed ownership but missing target permission data is still insufficient to verify effective privileges.

## 12. Safe Collection and Protecting Discovery Data

Discovery data is a map of the system's points of power. If exposed, it can reveal which accounts hold administrative capabilities, which resources are critical, and which privilege paths stand out.

Operational principles:

1. **Scope restriction:** connect only to authorized sources; do not automatically expand into other networks, tenants, or environments upon seeing references.
2. **Read-first querying:** use appropriate APIs and management channels to read configuration. Never modify membership, reset passwords, or test credentials in normal discovery flows.
3. **Avoid unnecessary secret collection:** collect metadata and references. Avoid pulling entire config files or environment variables when only principal names and permission relationships are needed.
4. **Load control:** limit concurrency, paginate properly, and use bounded retries so directories, devices, or management services are not overloaded.
5. **Respect authentication errors:** do not infinitely retry a failing credential; uncontrolled retries can lock out accounts or generate alert noise.
6. **Protect outputs:** restrict viewer access, protect transit and storage, log access, and set appropriate retention periods.
7. **Maintain change traceability:** every post-discovery decision should link back to the finding, evidence, and reviewer.

If you must read a configuration that may contain secrets, extract only needed fields or scrub sensitive data before saving to results and logs. Never include credentials in reports to "prove access."

## 13. Example: Handling a Discovery Campaign

A platform team wants to inventory privileges across application servers, databases, and deployment systems. The goal is to find standing privileges, unowned service accounts, and access paths outside existing PAM controls.

### 13.1. Initial Findings

| Finding | Available evidence | Initial conclusion |
|---|---|---|
| `ops-lan` administers application servers | Nested group path and host permission grant | Indirect privilege verified from configuration |
| `svc-backup` has database admin rights | Direct role assignment; no confirmed owner | Verified privilege, unclear accountability |
| `build-bot` can edit deployment pipeline | Pipeline edit permission; production run conditions not fully read | Candidate privilege path, needs more evidence |
| `admin-report` only views status | Full policy read for status-view scope | Not classified as administrative based on name alone |
| `break-glass-01` rarely used | Declared emergency account; target permissions verified | Still a privileged account requiring management |

### 13.2. Verification and Transition to Remediation

For `ops-lan`, the team must confirm business purpose and permission scope. If the task only requires restarting one service, JEA can be proposed instead of full-host admin and JIT instead of standing membership.

For `svc-backup`, do not rush to lock or rotate the password. The team identifies the application, schedule, credential usage locations, and accountable owner. Only then should they plan role reduction or credential management with recovery verification.

For `build-bot`, collect remaining pipeline conditions within authorized scope. If read permissions are missing, the finding stays undetermined; do not promote it to "production-controlled" or close it as "safe."

For `break-glass-01`, the goal is to confirm emergency access controls, accountable owner, usage monitoring, and post-use credential handling. Absence of recent logins is not sufficient reason to exclude it from inventory.

### 13.3. Tracking Changes After Remediation

After applying changes, re-read the target source to confirm privileges were reduced, JIT/JEA works properly, or credentials are managed as designed. A closed ticket alone is not enough to prove target permission state changed.

Discovery continues observing to catch re-added memberships, new service accounts, or alternative access paths replacing the removed one.

## 14. Practice Exercise with Synthetic Data

This exercise can be done with tables and diagrams without network scanning or real credentials.

### 14.1. Input Data

There are three resources: host `S1`, database `D1`, and pipeline `P1`. All identifiers below are synthetic.

| Subject | Observed relationships | Additional information |
|---|---|---|
| `ops-lan` | Member of `G-ops`; `G-ops` belongs to `G-admin`; `G-admin` administers `S1` | All relevant relationships completely read |
| `svc-backup` | Assigned admin role on `D1` | Owner not yet confirmed |
| `build-bot` | Can edit `P1`; `P1` can run using deployment identity | Approval rules and credential grant conditions not collected |
| `admin-report` | Read-only status on `S1` | Privileges sufficiently evaluated within exercise scope |
| `orphan-ops` | Assigned direct admin rights on `S1` | Custodian record no longer valid |
| `break-glass-01` | Has direct admin rights on `S1` | Declared emergency use, rarely active |

### 14.2. Tasks

1. Create a separate record for each account, keeping source IDs and related resources.
2. Draw the indirect privilege path of `ops-lan` and state the evidence required at each edge.
3. Classify privilege conclusions; do not use account names as decision criteria.
4. Separate privilege evaluation status from owner confirmation status.
5. Propose additional data needed for `build-bot`.
6. Choose the next verification order and explain using impact level, evidence clarity, and ownership accountability.

Expected outcome: four accounts are verified to have administrative privileges from the exercise data: `ops-lan`, `svc-backup`, `orphan-ops`, and `break-glass-01`. `build-bot` is a candidate path lacking sufficient conditions to conclude. `admin-report` is not labeled administrative merely because it contains "admin".

### 14.3. Reconciliation Scenario

In the next collection run, the collector fails to read the account list of `D1`, and `svc-backup` does not appear in the new results.

The appropriate conclusion is that the new state of accounts at `D1` is undetermined because collection failed. Retain previous evidence, flag freshness, and resolve the source error. Do not record the account as deleted, de-privileged, or remediated simply because it is absent in the new results.

Later, suppose a complete read confirms that `svc-backup`'s admin role was replaced with a narrower role. The new record should preserve the change with timestamps and evidence; previous history remains useful for audits and investigations.

## 15. Mistakes That Devalue Discovery

| Mistake | Consequence | Improvement |
|---|---|---|
| Searching primarily by names like `admin`, `root`, `svc` | Misses ordinary-named accounts and misreports suggestive names | Base on capabilities, assignments, and relationship paths |
| Reading only human accounts | Misses bots, services, deployment identities, and workloads | Inventory non-human identities too |
| Reading only direct groups | Misses privileges via nested groups or inherited roles | Collect and evaluate full grant paths |
| Merging by username | Confuses accounts across hosts, tenants, or recreations | Use source-scoped identifiers and preserve lifecycle history |
| Treating every listed role as effective privilege | Fails to reflect conditions, state, and limits | Evaluate per target semantics; record unknowns |
| Treating read errors as no privilege | Produces false negatives | Clearly report `partial`, `failed`, and missing data |
| Reporting only the count of accounts found | Cannot evaluate coverage | Report scope, collection quality, and freshness |
| Rotating credentials immediately upon discovery | Can break services and background jobs | Identify dependencies, owners, and change plans first |
| Claiming "managed" because it was discovered | Confuses inventory with enforced controls | Track discovery state and PAM management state separately |

A usable discovery output must connect an account to specific capabilities, resources, grant paths, accountability, and evidence. When data is missing, pinpointing the exact gaps helps operations teams make more reliable decisions than a long list of accounts that cannot explain where privileges come from.
