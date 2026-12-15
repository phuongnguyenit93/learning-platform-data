# System Scope

In the **Inventory and ownership** chapter, system scope is the system boundary defined to organize privileged access inventory and governance. This scope clarifies which resources, identities, credentials, and administrative paths relate to a system, along with accountability boundaries with other systems.

For Privileged Access Management (PAM), a list of servers is not enough to describe a system scope. Administrative access can come from identity groups, deployment platforms, service accounts, credential vaults, backup systems, or third-party support channels. If those relationships are omitted, the inventory may look complete while still missing high-impact access paths.

This lesson aims to build a scope clear enough to inventory privileges, establish ownership, apply least privilege, JIT/JEA, vaults, credential rotation, and retain evidence for audits or incident response. The data models in this lesson are illustrative, not schemas of any specific product.

## 1. Learning Outcomes

After this lesson, learners can:

- Describe system scope using purpose, boundaries, and a set of clearly identified objects.
- Distinguish PAM governance scope from an asset catalog, discovery scope, and grant scope.
- Record direct resources, shared dependencies, justified exclusions, and unverified items.
- Link systems to identities, credentials, privileges, and accountable parties.
- Manage scope changes when infrastructure, ownership, or access paths change.
- Measure coverage without omitting failing resources, stale data, or unowned dependencies.

## 2. What Questions Does System Scope Answer?

A useful scope must answer:

1. What purpose does the system serve, and what management identifier does it have?
2. Which resources are included in direct governance scope?
3. Which identities and privilege paths can impact them?
4. Where are credentials issued or stored, and who manages them?
5. Which platforms or vendors does the system depend on?
6. Who is accountable for each related decision and change?
7. Which parts are verified, legitimately excluded, or still unknown?

A scope can be introduced with an opening statement:

> Scope `sys-orders-prod` includes the resources operating Acme's production order-processing service, administrative and service identities holding privileges on those resources, and relationships to relevant identity, vault, deployment, and backup platforms. Shared platform components are linked to the accountable team's scope rather than implicitly transferring all platform governance accountability to the orders team.

This statement must be backed by cross-checkable data. Phrases like "related machines" or "everything belonging to the orders team" are not enough to decide whether a specific object is in scope.

### 2.1. Distinguishing Scope Types

| Concept | Purpose | What Does It Not Automatically Create? |
|---|---|---|
| Organization-wide asset catalog | Know which assets the organization possesses | Detailed PAM accountability and relationships for each system |
| System scope in PAM inventory | Define objects and relationships requiring governance for a system | Direct access rights for every member of the system |
| Authorized discovery scope | Define where and what data collectors may gather | Permission to scan or read every dependency mentioned in diagrams |
| JIT/JEA grant scope | Constrain a principal's privileges within a single task | Privileges across the entire system scope |
| Assessment or audit scope | Define objects and criteria under inspection | Proof that everything outside the scope is secure |

A resource belonging to the orders scope does not mean every orders engineer may administer that resource. A vault recorded as a dependency likewise does not permit collectors to read secrets inside it. Execution privileges must still be granted through separate mechanisms.

### 2.2. Network Boundaries Are Only Part of the Data

A single subnet can host multiple systems. A single system can span multiple networks, deployment zones, or external services. IP addresses, hostnames, and display paths can change or be reused.

Therefore, do not rely solely on IP ranges or directory names to define a system. Combine asset identifiers, management domains, business purpose, environment, deployment relationships, and authoritative inventory sources.

## 3. Layers to Consider in PAM Scope

| Layer | Examples | Scope Question |
|---|---|---|
| Business resources | Applications, databases, order-processing workloads | Which objects directly deliver the system's functionality? |
| Hosting or runtime infrastructure | Servers, workload clusters, network devices | Which scopes can parent-layer privileges affect? |
| Identities | Administrators, groups, service accounts, workload identities | Who receives privileges directly or through group membership? |
| Credentials | Passwords, API keys, keys, and vault references | Which identities do credentials authenticate, and on which targets? |
| Administrative channels | Brokers, admin portals, control APIs, support channels | Are there paths bypassing expected PAM mechanisms? |
| Provisioning and deployment | Pipelines, runners, configuration tools | Who can replace workloads or inject privileged configurations? |
| Backup and recovery | Backup accounts, copy repositories, restore flows | Who can read data or restore the system in ways bypassing routine controls? |
| Controls and evidence | Identity platforms, audit logs, session monitoring | Who manages the controls, and does the system rely on them to operate safely? |

Every object does not have to be directly administered by one team. What matters is knowing the relationships, impact levels, and accountability contacts. If scope only includes the application runtime while omitting a pipeline capable of deploying code to production, the inventory does not fully reflect administrative paths.

## 4. Classifying Relationships to the System

Separate **relationship to scope** from **PAM management status** and **data collection status**. These three questions are distinct:

- Is the object related to or inside this scope?
- Is the object already managed per PAM requirements?
- Is fresh and complete data available for the object?

A machine can certainly belong in scope while not yet onboarded to PAM and currently unreachable for queries. Do not switch it to out-of-scope just to make compliance metrics look higher.

### 4.1. Categories to Represent Clearly

| Relationship Category | Inventory Handling |
|---|---|
| Direct governance-scope resources | List identifiers, ownership, management state, and current evidence |
| Shared dependencies | Link to the accountable object or scope; record impact path and shared responsibilities between parties |
| Justified out-of-scope objects | Record rationale, decision-maker, timestamp, and conditions requiring review |
| Suspected in-scope but unverified objects | Maintain pending-verification state, assignee, and resolution deadline per policy |

Classifying something as a shared dependency does not mean excluding risk from evaluation. For example, an identity platform managed by another team can still grant administrative privileges into the orders system.

A system external to the organization may only be observable via integration interfaces and responsibility commitments. Scope should describe what can be governed and what evidence can be received, rather than treating the vendor's entire infrastructure as scannable assets.

### 4.2. Justification for Exclusion vs. Exceptions

A development machine can sit outside production scope if boundaries are clearly verified. A production machine that does not yet meet PAM requirements still belongs in scope; that case requires remediation or a time-bound exception, not removal from scope.

Similarly, failing to query a machine is an observation gap. Lacking an owner is an ownership gap. Neither proves by itself that the object is out of scope.

Exceptions must record the object, unmet requirement, risk, accountable person, compensating controls, and review milestone. An exception label does not make broad privileges or unmanaged credentials less impactful.

## 5. Establishing Membership with Reliable Identifiers

### 5.1. System and Resource Identifiers

A stable `system_id` and a scope version should exist. Resources are identified using identifiers from the appropriate authoritative source, paired with management domain or tenant to avoid collisions.

Example:

```text
system_id: sys-orders-prod
scope_version: 4
resource_authority: compute-acme
resource_id: vm-04c2
```

Display name `orders-prod-02` helps human readers identify the object, but is not unique proof. If a machine is deleted and recreated, determine whether it is a new asset lifecycle or the same modified object. Do not automatically carry over privilege relationships and ownership merely because the name matches.

### 5.2. Tags and Selectors

Tags like `service=orders` or `environment=production` help find candidates. However, tags can be wrong, stale, or altered by anyone with deployment permissions.

Two common ways to manage membership must be distinguished:

| Approach | Strength | What Needs Control |
|---|---|---|
| Fixed resource list | Easy to determine the exact object set for a scope version | Processes for adding/removing as infrastructure changes |
| Dynamic selection rules | Fits frequently created and destroyed infrastructure | Attribute sources, tag modification permissions, domain boundaries, and reconciliation |

For dynamic scopes, store the rules and resolved outputs at points in time needing inspection. Do not merely save a selector and lose the ability to answer "which resources were in scope at the time of an incident?"

A new resource matching a selector may enter the inventory pipeline per defined policy, though that does not automatically issue administrative grants or authorize collectors to exceed assigned collection boundaries. If attributes conflict, keep an unverified state and investigate sources rather than picking the most convenient value.

### 5.3. Parent–Child Relationships

An orders database may reside on a shared database server. Application scope should specify the child object and link to the parent object. Administrative privileges on the parent server can affect multiple databases; privileges on one database do not necessarily allow administering the entire server.

When aggregating counts, do not sum servers, databases, and workloads together without stating units. One parent asset and two child objects may be three inventory records, not three independent physical servers.

## 6. Assigning Ownership by Responsibility Type

The word "owner" can mask multiple distinct responsibilities. Clarify who decides need, who operates, and who manages credentials.

| Role | Responsibilities That May Be Assigned |
|---|---|
| System owner | Confirms business purpose, business scope, and related access needs |
| Technical owner | Maintains architecture, resources, dependencies, and change impact |
| Identity / service account owner | Confirms purpose, lifecycle, and consumers of the identity |
| Credential custodian | Protects, issues, rotates, and handles credential incidents per authority |
| Shared platform owner | Governs infrastructure or service layers impacting multiple systems |
| PAM administration unit | Operates control mechanisms, reconciliation, and evidence within assigned scope |

Organizations may combine or separate roles, but each decision must have a clear accountable contact. In the illustrative model, each scope has one primary accountable contact, and technical roles are linked by function.

A team listed on a scope does not automatically gain read access to all secrets of the system. Nor is the account creator or last record editor implicitly a valid owner.

If the owner is a group, maintain the group identifier, active contact, and shift/transfer assignment rules. If an owner leaves the organization, relationships must be reviewed and handed over; do not merely overwrite a name string in inventory while ignoring remaining access and credential responsibilities.

### Shared Dependencies Require Two-Sided Accountability

For example, the platform team manages the vault, while the orders team manages the service identity and consumer list. Before rotation, know who updates the secret, who updates consumers, who verifies results, and who handles errors.

Simply recording "vault belongs to platform team" leaves the orders team's operational dependencies unresolved. Conversely, dumping all vault accountability onto orders just because they use one secret misrepresents boundaries.

## 7. Reference Inventory Model

The record below is **illustrative YAML**, not a configuration for executing access or discovery:

```yaml
system_id: sys-orders-prod
scope_version: 4
scope_state: active
purpose: Operating the production order-processing service
management_domain: acme
environment: production
accountability:
  system_owner_ref: team-orders-service
  technical_owner_ref: team-orders-operations
  ownership_confirmation_ref: OWN-204
membership:
  mode: fixed_set
  direct_resources:
    - authority: compute-acme
      resource_id: vm-04c2
      resource_type: virtual_machine
    - authority: compute-acme
      resource_id: vm-77b1
      resource_type: virtual_machine
    - authority: database-acme
      resource_id: db-orders
      resource_type: database
    - authority: jobs-acme
      resource_id: job-orders-backup
      resource_type: backup_job
shared_dependencies:
  - dependency_ref: identity-platform-acme
    responsible_scope_ref: sys-identity-platform
    relationship: can_issue_privileged_identity
  - dependency_ref: vault-prod-acme
    responsible_scope_ref: sys-credential-platform
    relationship: supplies_service_credentials
  - dependency_ref: runner-shared-acme
    responsible_scope_ref: sys-delivery-platform
    relationship: can_deploy_to_system
identity_inventory_ref: inventory-identities-orders-prod
credential_metadata_ref: inventory-credential-refs-orders-prod
scope_decision_ref: SCOPE-118
review_due_at: '2026-12-10T17:00:00+07:00'
```

`scope_state: active` only indicates that this scope version is currently in use within this model. It does not prove every resource is onboarded, every owner remains valid, or every credential has been rotated.

Inventory reference fields must point to controlled data with provenance. The record contains no passwords, tokens, or private keys. Each resource must maintain its own management and observation state rather than inferring it from the overall scope status.

### Identity and Privilege Relationships

Do not simply append a list of usernames to a scope. A privilege record should link:

```text
Identity + source of authority
    → role/group/delegation
    → action set
    → target resource
    → observation time and evidence
```

One identity may hold privileges across multiple scopes. Retain the same root identifier and links to each scope rather than creating separate pseudo-accounts in the inventory. When privileges of a shared group change, evaluate every affected scope.

### Credential Relationships

Credentials must link to identities, authenticated resources, consumers, and managing units. A credential in a shared vault may serve one or multiple systems. Where a secret is stored does not by itself determine which system is accountable for usage needs and rotation dependencies.

## 8. Process for Building System Scope

### Step 1: Describe Initial Purpose and Boundaries

Record the business function, environment, management domain, and accountable contacts. State expected resource types and administrative paths, along with assumptions requiring verification.

Do not begin by concluding the existing list is complete. It is only a candidate set for reconciliation.

### Step 2: Reconcile Asset Sources and Observation State

Compare managed catalogs against deployment data and authorized discovery results. Separate verified resources, unclear candidates, and resources lacking fresh data.

If two sources conflict, preserve the source, timestamp, and rationale for the chosen conclusion. Do not default to the newest update as truth if that source lacks authority over the field in question.

### Step 3: Expand to Administrative Paths and Dependencies

Identify permission-granting groups, service accounts, credentials, pipelines, backups, and support channels capable of affecting the system. For shared dependencies, link to the corresponding accountable scope or unit.

Expanding the relationship map does not mean unilaterally expanding scanning privileges. If data is missing outside collector boundaries, file a verification request with the authorized unit.

### Step 4: Confirm Ownership and Exclusions

Request accountable contacts to confirm relevant parts. Record unaccepted items, cross-team conflicts, and justification for exclusions. Do not turn a non-empty owner cell into proof that a handover occurred.

### Step 5: Finalize Version and Publish in Governance Workflows

Save the scope decision, version, effective timestamp, and known gaps. If policy allows using a scope while minor gaps remain, maintain explicit exceptions and remediation accountability. Do not mark complete simply because a version was approved.

Onboarding, access review, and audit flows must use the exact version or specify the resolution timestamp for dynamic scopes. If a JIT task only needs one resource, the grant must still be narrowed specifically to that request.

### Step 6: Maintain via Events and Reconciliation

Update upon deployment changes, ownership transfers, added privileges, credential updates, resource creation/destruction, and newly discovered access paths. Combine with periodic reconciliation to catch missed events.

When retiring a system, inspect service identities, credentials, remote access, pipelines, and related jobs. Removing an asset from a catalog does not prove its privilege paths have been revoked.

## 9. Scenario: Production Scope and Shared Runner

The orders team has two application servers, one database, and one backup job in direct scope as modeled above. A runner operated by the platform team can deploy to orders production and another system.

### Decisions to Record

| Object | How to Record in Orders Scope | Governance Meaning |
|---|---|---|
| Two app servers | Direct resources with separate identifiers | Inventory privileges and access paths on each server |
| Orders database | Direct resource at the database level | Do not implicitly grant or assume accountability for the entire shared database server |
| Orders backup job | Direct resource, linked to executing identity and backup target | Do not overlook data read rights and restore capabilities |
| Shared runner | Dependency with deployment rights, linked to platform scope | Evaluate privileged path from runner to production and two-sided accountability |
| Vault and identity platform | Dependencies with separate identifiers and owners | Identify who issues credentials or privileges into the system |
| Dev machines with same service name | Out of production scope once boundaries are verified | Still inspect cross-environment credential or privilege relationships if any |

Suppose discovery finds a new server tagged `service=orders`, `environment=production`, yet the deployment catalog does not record it. This resource requires a pending-verification status; it must neither be automatically ignored nor automatically granted all system administrative privileges.

Verify the resource creation source, identifier, owner, deployment relationships, and access paths. If it genuinely serves production, update the scope per procedure. If the tag is wrong, store the rationale for correcting the conclusion. If undetermined, keep the gap and assignee.

### When the Runner Is Suspected of Compromise

Using scope relationships, the response team must identify systems the runner can impact, identities and credentials the runner is authorized to use, and related deployment activities. Do not limit investigation to the owner tag of the runner machine.

Conversely, a "can deploy" relationship does not prove the orders system was modified. Cross-check logs, deployed versions, effective privileges, and timestamps. System scope helps identify where to look; incident conclusions still require activity evidence.

## 10. Managing Scope Changes and Avoiding Blind Spots

| Change | Items to Update or Verify |
|---|---|
| Adding resources | Membership, owner, identity source, privileges, credentials, and coverage |
| Changing operations team | Accountability confirmation, approval groups, service identities, and rotation duties |
| Recreating machine under old name | Asset lifecycle, new identifier, and privileges still tied to the old machine |
| Service migrating to shared platform | Parent–child relationships, platform accountability, and new privileged paths |
| Admin group added to a resource | Affected scopes, group members, and grant purpose |
| Credential starts serving more consumers | Cross-scope relationships, owner, and rotation dependencies |
| Retiring service | Leftover resources, privileges, accounts, secrets, pipelines, and jobs |
| Data source failure | Observation state and reliability; do not shrink scope unilaterally |

Common mistakes include relying solely on a CMDB without reconciliation, treating every resource in the same subnet as one system, or omitting dependencies managed by other teams. Another error is copying a staging scope to production and only renaming it, leaving cross-environment identities or credentials unchecked.

Modifying scope must also be controlled. If someone who can edit membership uses that action to pull resources into automated provisioning flows, inventory changes can carry security impact. Therefore, systems using scope as policy input must validate sources, versions, and appropriate edit permissions.

## 11. Measuring Coverage and Retaining Evidence

### 11.1. Separating Metrics by Question

```text
Resource observation coverage =
    direct resources with sufficiently fresh data per defined criteria
    / total direct resources in scope version

Resource ownership confirmation =
    direct resources with valid, confirmed ownership
    / total direct resources in scope version

Dependency accountability clarity =
    dependencies with verified accountable unit and boundaries
    / total dependencies requiring verification
```

For example, if a scope has four direct resources and one fails collection, observation coverage is `3/4`, provided the remaining three meet freshness criteria. Do not drop the failing resource from the denominator.

If there are three dependencies, two with clear accountability and one under dispute between teams, dependency accountability clarity is `2/3`. Do not add the three dependencies into the direct resource denominator to present an ambiguous combined ratio.

The count of resources in scope is not the count of resources fully managed by PAM. Additional metrics may be needed for onboarding, credential management, privilege reviews, revocation effectiveness, and activity evidence. Each metric must have a clear definition and counting unit.

For dynamic scopes, retain the member set and timestamp used to calculate metrics. When the denominator changes, percentages can shift without actual control improvements; explain trends using counts and change types.

### 11.2. Evidence to Retain

| Evidence Category | Content |
|---|---|
| Scope definition | System ID, purpose, environment, version, and effective timestamp |
| Membership | List or selection rules, attribute sources, and necessary result snapshots |
| Ownership | Roles, person/team identifiers, confirmations, and review deadlines |
| Privilege relationships | Identities, groups/roles, actions, targets, and observation timestamps |
| Dependencies | Identifiers, accountable scope, impact path, and each party's share of responsibility |
| Decisions | Inclusion/exclusion rationale, changes, exceptions, and authorized decision-makers |
| Data quality | Sources, freshness, errors, conflicts, and remediation work items |

Inventory of privileges and dependencies can expose sensitive administrative paths. Control read/write permissions and retention periods, and never store passwords, tokens, or private keys in scope descriptions.

A polished architecture diagram is not enough to substitute for evidence: it must be possible to trace which specific resource belonged to which version and why it was classified that way.

## 12. Design Exercise and Acceptance Testing

### Practice Scenario

A production system has two application servers, a database on a shared platform, a backup job, and a pipeline operated by another team. A domain administrative group is granted privileges on both this system and another system. An old server is unresponsive, yet lacks evidence of decommissioning.

### Requirements

1. Write the purpose, boundaries, and scope identifier.
2. Select the direct resource level, link parent objects, and map shared dependencies.
3. Describe the administrative group using the same root identifier along with its links to each system.
4. Assign accountability for the system, service identities, credentials, and platforms.
5. Classify the unresponsive server, specifying additional data needed for lifecycle decisions.
6. Design updates for adding a new server and when an owner transfers teams.
7. Define coverage metrics that keep failing parts in the denominator.

### Reference Approach

Keep the lifecycle-unverified server within scope needing action, tagged as stale data or observation failure. Describe the database at the system's object level and link to the hosting platform; retain the pipeline and shared admin group as relationships able to impact multiple scopes. Confirm ownership by responsibility type, not inferred from resource creators.

Any change affecting membership or accountability needs history and rationale. A JIT grant for a specific task must still select specific actions, resources, and duration, even when all objects are already in the inventory.

### Acceptance Matrix Using Practice Data

| Test Case | Expected Outcome |
|---|---|
| Two resources with same name in two environments | Not merged erroneously; clear identifiers and management domains |
| New server with matching tags but unclear source | Rule places into inventory or pending verification; no automatic privilege grant |
| In-scope resource not yet onboarded to PAM | Maintain membership and management state separately |
| Collector cannot query a resource | Report gap; do not exclude resource from denominator |
| One group grants access to multiple systems | Retain shared identity and cross-scope relationships for impact analysis |
| Database on shared infrastructure | Distinguish child object, parent layer, and two-sided accountability |
| Owner leaves or transfers teams | Detect relationships needing handover, retain history, and require new confirmation |
| Credential has consumers in another scope | Represent shared relationship and rotation accountability |
| A resource is excluded | Has rationale, decision, timestamp, and review conditions |
| System decommissioned | Reconcile remaining privileges, identities, credentials, and jobs |
| Using scope to issue a grant for a task | Privileges still narrowed to approved resources, actions, and duration |
| Recalculating metrics for a past timestamp | Can identify the corresponding scope version or member set |

System scope provides value when it establishes auditable boundaries: knowing what needs governance, what depends on other parties, who is accountable, and what data is missing. Those boundaries must be maintained alongside asset and privilege lifecycles so downstream PAM steps operate on accurate objects and reliable evidence.
