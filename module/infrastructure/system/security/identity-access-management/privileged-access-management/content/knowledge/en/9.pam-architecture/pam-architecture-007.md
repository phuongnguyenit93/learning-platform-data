# Discovery connector

## Lesson objectives

In the **PAM Architecture** chapter, a discovery connector is the component that connects to a source or target system to discover resources, accounts, privilege relationships, and indicators related to privileged access. It feeds data into **Privileged Access Management (PAM)** inventory and management-scope assessment.

Within the module controlling privileged access for administrative accounts, service accounts, and sensitive infrastructure, discovery helps answer: **what privileged access paths exist, where are they, who owns them, and to what extent are they controlled?** This data supports least privilege, selecting JIT/JEA mechanisms, vault onboarding, credential rotation, and retaining evidence for audit and incident response.

After this lesson, you can:

- Explain the position and responsibilities of a discovery connector in PAM architecture.
- Identify data sources, access permissions, network scopes, and trust boundaries.
- Distinguish object discovery from effective-privilege conclusions and PAM-managed status.
- Design collection, normalization, identification, reconciliation, and handling of missing data.
- Handle pagination, changes over time, partial failures, and ephemeral resources.
- Turn findings into tasks with accountable owners and evidence rather than auto-modifying accounts.

## 1. What problem does a discovery connector solve?

An organization may span many identity sources and target systems:

- Local accounts on servers.
- Groups and accounts in directory services.
- Database administrative accounts.
- Cloud platform roles, principals, and trust relationships.
- Service accounts, pipelines, and workload identities.
- Accounts on network appliances or specialized operational platforms.

The list inside the vault reflects only accounts already recorded there. It does not prove all privileged accounts across the infrastructure are managed.

A discovery connector bridges this gap by collecting data from authorized sources, identifying objects needing review, and tracking changes.

For example, a connector detects a database account with administrative privileges that has no link to a PAM record. An appropriate conclusion is:

> There is a privileged account candidate requiring management-status reconciliation.

You cannot immediately conclude the account is compromised, ownerless, or must be disabled. Those decisions require additional context and evidence.

## 2. Scope of responsibilities and boundaries to separate

Discovery typically performs:

1. Identify resources within scope.
2. Enumerate accounts, roles, groups, and relevant relationships.
3. Collect permitted attributes, such as account status or declared owner.
4. Record observation source, timestamp, and completeness.
5. Forward data to normalization and reconciliation.
6. Report changes or items requiring handling.

Other functions may share the same platform yet must be kept distinct:

| Function | Core question |
| --- | --- |
| Discovery | Which objects and relationships exist within observable scope? |
| Privilege analysis | What capabilities do those relationships create on target systems? |
| PAM reconciliation | Which objects already have corresponding PAM records and management controls? |
| Onboarding | How is an account brought into an approved PAM workflow? |
| Rotation | How are credentials changed and verified on targets? |
| Session orchestration | How is a single use of an account controlled? |
| Revocation | How is actual access capability terminated? |

**Discovering does not mean permission to modify.** Metadata collection rights should not by default include changing passwords, adding roles, enabling accounts, or opening administrative sessions.

A single product may integrate multiple functions. When designing, still control actions, executing identities, and evidence for each function separately.

## 3. Position in PAM architecture

~~~mermaid
flowchart LR
    Scope[Approved scope] --> Scheduler[Scheduler and orchestrator]
    Scheduler --> Connector[Discovery connector]
    Source[Source or target system] --> Connector
    Identity[Scoped collection identity] --> Connector
    Connector --> Intake[Data ingestion point]
    Intake --> Normalize[Normalization and validation]
    Normalize --> Inventory[Inventory and relationships]
    Inventory --> Reconcile[Reconcile against PAM scope]
    Reconcile --> Review[Review and owner confirmation]
    Review --> Workflow[Onboarding or remediation flow]
    Connector --> Evidence[Evidence and collection status]
    Reconcile --> Evidence
~~~

The diagram shows logical responsibilities. Depending on the solution, some blocks may run within the same service.

### 3.1. Orchestrator

The orchestrator decides which sources are collected, run schedules, resource scope, connector versions, and load limits. It also tracks hung, canceled, or partially completed runs.

### 3.2. Connector

The connector understands the source's protocol and data model. It calls APIs, executes queries, or reads permitted management interfaces, then transforms results into the ingestion format.

A connector must not expand its own scope merely because a source returns addresses or links pointing to another system.

### 3.3. Normalization and inventory store

This layer validates data, maps identifiers, and stores relationships. It must preserve provenance rather than turning every input field into an absolute certainty.

### 3.4. Reconciliation and workflow

Reconciliation links discovered objects with existing PAM records. Workflows route new, conflicting, or unowned items to responsible parties.

The vault can serve as a reference source or supply credentials for connectors per policy. Discovery does not need read access to every secret in the vault for every collection run.

## 4. Selecting data sources and collection models

### 4.1. Data sources have different limitations

| Source | Data it can provide | Limitations to check |
| --- | --- | --- |
| Asset catalog | Expected in-scope resources, declared owners | May lag behind or miss out-of-process resources |
| Directory service | Identities, groups, memberships | May not reflect all local accounts or target-side rights |
| Platform management APIs | Roles, bindings, principals, resource configs | Depends on scope, read permissions, and pagination behavior |
| OS management interfaces | Local accounts, admin groups, services | Visibility varies by OS and connection mechanism |
| Database metadata | Accounts, roles, in-database permissions | Does not cover host or external platform privileges |
| App config metadata | Credential references, account names, declared dependencies | Does not prove all runtime dependencies were found |
| Events and audits | Object creation, edits, or usage within collected logs | Lack of events does not prove non-existence |

Never treat a single source as complete for all account and privilege types.

For instance, seeing a server in an asset catalog does not mean its local accounts were read. Conversely, not seeing an account in the directory does not mean no local account exists.

### 4.2. Active polling vs. consuming available feeds

**Active collection** queries the source directly. It can provide current state, though it generates load, connections, and authentication events.

**Passive/feed consumption** uses events, exports, or data supplied by other systems. It reduces direct connection needs in some cases, yet depends on lag, completeness, and quality of the intermediary source.

Both approaches complement each other. Events surface changes quickly, while periodic full reconciliation catches gaps from missed events.

### 4.3. Agent-based vs. agentless

| Model | Aspects to evaluate |
| --- | --- |
| Agentless at target | Remote access permissions, network reachability, load on management interfaces |
| Agent-based | Agent privileges, update mechanism, process protection, trustworthiness of reported data |
| Via intermediate manager | Scope visible to intermediate manager, lag, and aggregated privileges |

Neither model inherently guarantees lower privilege across all environments. Evaluate actual permissions, ability to alter configurations, and impact if a component is compromised.

## 5. Defining a scope contract before running

A discovery run needs scope explicit enough to explain results.

Minimum details include:

- Permitted sources, tenants, platform accounts, or management domains.
- Resource set or resource-selection criteria.
- Object types and relationships to collect.
- Permitted actions and out-of-scope actions.
- Executing identity, required permissions, and credential issuance method.
- Network zones traversed, target endpoints, and server authentication method.
- Run schedule, concurrency limits, timeouts, and retries.
- Owner, result destination, and handling when collection is incomplete.

A connector authorized to read accounts of database A does not gain permission to scan other databases mentioned in A's configuration.

### Distinguishing intended scope from actually observed scope

~~~text
Assigned scope
      |
      v
Reachable resources
      |
      v
Successfully read object types
      |
      v
Relationships with sufficient data for analysis
~~~

Each step can narrow observable scope. Reports must reflect that narrowing rather than simply stating "discovery completed."

## 6. Connector identity and least privilege

Connectors require an identifiable, lifecycle-managed identity. Avoid using personal administrator accounts to run scheduled collection services.

### 6.1. Permissions aligned with data needs

Start from required operations:

- List resources within scope.
- Read account attributes.
- Read required roles, bindings, and group memberships.
- Read permitted service metadata or references.
- Deliver results to the right ingestion point.

Then determine the minimum permissions supported by the system for those operations.

If a source demands broader privileges to read a metadata type, explicitly assess the risk and alternatives. Do not grant full system-wide administration by default just to eliminate permission errors.

### 6.2. Bootstrap credentials

Connectors also need to authenticate. Where supported, use workload identities, certificates, or suitable auth mechanisms to reduce reliance on manually copied long-lived secrets.

If static passwords or tokens must be used:

- Store and distribute via controlled mechanisms.
- Restrict scope and permitted callers.
- Assign an owner, lifecycle, and revocation method.
- Assess rotation impact on scheduled runs.
- Never write credentials to public configs or logs.

Do not grant read access to all vault records merely so a connector can fetch credentials for one source.

### 6.3. Reading metadata still carries impact

A connector that modifies no accounts can still cause load, generate numerous auth events, or leak inventory topology if compromised.

Repeated failed authentications can also trigger account lockout mechanisms on target systems. Bound retries, monitor errors, and halt when intervention is needed.

## 7. Data to collect and data to avoid

### 7.1. Data for analysis

A useful observation typically includes:

| Group | Content |
| --- | --- |
| Source identification | System, tenant, management domain, scope |
| Object identification | Native ID, object kind, display name |
| Status | Active, disabled, or source-provided status |
| Relationships | Group memberships, role assignments, inheritance, trust links |
| Permission scope | Applicable resources and conditions when supplied by source |
| Owner | Declared person or team reference, source of that info |
| Dependencies | Observed references from services or workloads |
| Evidence | Timestamp, run ID, collection method, completeness |

Last-used date is meaningful only within the data scope measured by the source. Never treat it as complete usage history or the sole basis for revoking access.

### 7.2. You do not need secret values to know an account exists

Routine account discovery does not need to read passwords, tokens, private keys, or password hashes.

If the goal is finding credential references in configs, collect identifiers and needed relationships rather than copying secret values. Scanning content for leaked secrets is a separate scope requiring dedicated permissions and data handling.

If responses unexpectedly contain secrets, prevent them from propagating into logs, inventory stores, or routine alerts, and handle per appropriate procedure.

## 8. Identification and normalization: avoiding mis-merges or double counts

Display names are insufficient as unique keys.

Two servers can both have an account named "admin," yet those are two distinct local principals. A directory account may also appear on multiple target systems under different names or aliases.

A conceptual identifier key can rely on:

~~~text
Source domain + management scope + object kind + native ID
~~~

If a source provides only names, explicitly document identification limits. If IDs can be reused after deletion, add lifecycle metadata or instance distinction as supported by the source.

### 8.1. Preserve raw values alongside normalized forms

Retain:

- Source ID and name.
- Internal correlation ID.
- Mapping rules and rule version.
- Source, timestamp, and linkage rationale.

Do not merge two objects merely because names match. Nor should you create two separate accounts when verified proof shows they are two aliases of the same principal.

### 8.2. Identifying relationships

Relationships need sufficient context, such as:

~~~text
Principal X
    -- assigned role R -->
Resource A
    under condition C
    as observed by source S
~~~

Dropping scope or conditions can turn a bounded privilege into global privilege in reports. Dropping relationship types can blur "group member," "eligible for role," and "actively holding role."

## 9. From discovered data to privilege conclusions

A connector may see an account inside an administrative group. That is evidence of a relationship; concluding actual capabilities depends on platform rules.

Consider:

- Direct rights and group-inherited rights.
- Nested groups and scoped inheritance.
- Eligible roles not currently activated.
- Resource policies and access conditions.
- Restriction or explicit-deny mechanisms.
- Ability to change credentials, edit workloads, or alter other principals' policies.

Do not compute effective privilege by mechanically unioning every role across all systems.

### Three result layers to distinguish

| Layer | Example | Level of assertion |
| --- | --- | --- |
| Observation | Source returned relationship X is member of group Y | Fact of read data |
| Analysis | Under platform rules, this relationship can yield admin rights on A | Conditional, scoped conclusion |
| Confirmation | Owner and technical evidence confirm a privilege path needing action | Basis for operational decisions |

If nested-group data or policy conditions are missing, flag the analysis limitation. Never convert "no privilege path seen" into "no privileges exist."

JIT must also enter the model: having no active role at collection time does not mean lacking eligibility to activate a privileged role.

## 10. Fault-tolerant collection cycle

A conceptual cycle may consist of:

1. Read approved scope and identify the run.
2. Authenticate connector and target system.
3. Verify read capability for each required data type.
4. Collect via pagination or bounded chunks.
5. Validate and submit results with source metadata.
6. Record completion status per scope slice.
7. Reconcile according to proven completeness.
8. Emit alerts or tasks on errors, changes, or gaps.

### 10.1. Pagination

Successfully reading the first page does not prove the full list was read. Follow next-page links or cursors per source rules, handle mid-run errors, and record which portions remain incomplete.

Data may shift while reading multiple pages. If the source offers no consistent snapshot, record the collection time window and result limitations.

### 10.2. Rate limits and retries

Connectors must respect source rate limits, reduce concurrency when needed, and apply bounded retries for appropriate errors.

Distinguish transient errors from:

- Insufficient permissions.
- Invalidated credentials.
- Misconfigured scope or settings.
- Incompatible data formats.
- Responses failing authentication or validation checks.

Unlimited retries do not turn a permission error into a complete collection.

### 10.3. Checkpoints and duplicate handling

Checkpoints let runs resume from processed portions if supported by the source. Persist progress only after data is durably ingested per design, avoiding skipped records from premature checkpointing.

Results may be resent. Ingestion must deduplicate by object ID, run, version, or equivalent mechanism rather than creating new records on every delivery.

Cursors may expire. When they do, use an appropriate full-reconciliation fallback without assuming changes during the missed window were covered.

### 10.4. Partial failures

A run might read accounts yet fail to read roles. Status must be "partial collection" for privilege-analysis goals, rather than reporting overall success.

Track completeness per source, resource, and required data type. A single global success flag rarely captures result quality.

## 11. State reconciliation and handling disappeared objects

Reconciliation compares observations against prior inventory and PAM records. Statuses may include:

| Status | Meaning |
| --- | --- |
| Newly discovered | No matching prior observation |
| Linked to PAM | Verified mapping to a managed record |
| Unresolved management status | No sufficiently reliable mapping found |
| Attribute or privilege changed | Difference requiring evaluation |
| No longer observed | Missing in one or more collection runs |
| Stale data | Last observation no longer meets freshness requirements |
| Source conflict | Sources provide inconsistent information |

### No longer seen does not mean deleted

An account disappearing from results may stem from:

- Actual account deletion.
- Connector losing read permission.
- Scope configuration change.
- Pagination or network failure.
- Resource temporarily stopped.
- API representation change.
- Filter or normalization bug.

Reconcile absence only when collection completeness is known for that exact scope slice. Additional evidence, waiting periods, or owner confirmation may be required depending on the system.

In particular, never automatically delete vault records or disable accounts merely because one discovery run omitted an object.

### Do not equate "has a record" with "fully controlled"

An account may already sit in the vault while:

- The credential no longer matches the target.
- Rotation is not yet operational.
- Ownership remains unconfirmed.
- Users still hold direct access paths outside PAM.
- Old sessions or credentials remain unhandled.

Reconciliation should describe the exact level of proven management rather than using a single "managed" label to mask gaps.

## 12. Ephemeral resources and out-of-order events

Workloads, jobs, or temporary accounts may live shorter than a collection interval. Consequently, periodic scans can miss them.

A design can combine:

- Creation, modification, and deletion events.
- Current-state queries.
- Periodic reconciliation to catch missed items.
- Linking workloads to configurations, pipelines, or parent identities where evidence exists.

Events also have limits: late arrival, duplication, or out-of-order delivery. If a stale event arrives after a newer state, do not overwrite current state automatically.

Retain observation time, ingestion time, and source version or sequence if available. When true ordering cannot be determined reliably, flag a conflict or require verification rather than guessing.

Required freshness depends on resource type. No single scan interval fits every environment.

## 13. Turning findings into PAM workflows

Discovery results must produce concrete tasks.

### 13.1. Confirm objects and owners

First verify identifier mapping, environment, and accountable owner. Do not infer owners solely from account names without evidence.

### 13.2. Assess need and risk

Key questions include:

- For which tasks is the account still needed?
- Do permissions exceed need?
- Are there long-lived or shared credentials?
- Can it manage IAM, secrets, audits, or sensitive resources?
- Can usage transition to JIT/JEA or dedicated identities?
- Are there indicators requiring incident response?

### 13.3. Select remediation path

| Path | Conditions to clarify |
| --- | --- |
| Vault onboarding | Management permissions, current credentials, dependencies, verification method |
| Privilege reduction | Business need, effective permissions, tasks to retain |
| Migrate to JIT/JEA | Provisioning mechanism, limit enforcement, target revocation |
| Split accounts | Sharing users, workloads, and distinct tasks |
| Revoke or delete | Lack of ongoing need, dependencies, active sessions |
| Time-bound exception | Justification, owner, compensating controls, next review date |

Discovery provides inputs for decisions. It does not replace verifying operational impact, especially for service accounts and multi-system credentials.

If active abuse is suspected, escalate to incident response rather than waiting for a routine inventory cycle.

## 14. End-to-end example: production databases

An organization tasks a connector with inventorying accounts and roles across 12 registered in-scope databases.

Results of one run:

- 10 databases completed all required data types.
- 1 database read accounts yet failed to read roles.
- 1 database was unreachable.

Within collected data, findings appear:

| Observation | Appropriate interpretation | Next action |
| --- | --- | --- |
| Account A holds admin role, no PAM mapping | Privileged candidate with unresolved management status | Reconcile, confirm owner and need |
| Account B shares name with a server account | Insufficient evidence to merge two objects | Use source identifiers and verified relationships |
| Account C already has a vault record | Inventory link exists | Verify management controls if required by target goal |
| Account D absent on unreachable source | No fresh observation | Retain prior info marked stale, fix connectivity error |
| An app references account A | Dependency indicator | Confirm with owner before rotation or revocation |

### 14.1. Observation record profile

This is an **illustrative data description, not runnable configuration for a product**. The profile contains no credentials.

~~~yaml
observation:
  run_reference: discovery-run-example
  source:
    system: database-management
    scope: production-group-a
  object:
    native_id: principal-example-42
    kind: database-account
    display_name: application-a-maintenance
    target_reference: database-a

observed_relations:
  - relation: assigned-role
    role_reference: maintenance-role
    resource_scope: database-a

collection:
  accounts: complete
  role_assignments: complete
  nested_relations: not-collected
  evidence_reference: protected-evidence-example

assessment:
  pam_mapping: unresolved
  privilege_analysis: requires-context
  owner_confirmation: pending
  permitted_next_step: review
~~~

The "complete" field refers only to defined data types and scope. It does not assert that all privileged paths across every infrastructure layer were discovered.

### 14.2. Subsequent decisions

The owner confirms account A serves a rare maintenance task, yet is shared with a scheduled job. Remediation may split identities, narrow permissions, and bring each usage path into appropriate controls.

Before rotating passwords, confirm how the job fetches credentials, whether caching exists, and run schedules. Discovery surfaced the relationship to ask the right questions; it did not yet prove all dependencies.

For the two incompletely collected sources, restore visibility and re-run affected portions. Do not report a complete inventory of all 12 databases.

## 15. Protecting the connector and ingested data

Because connectors see infrastructure topology and hold read access across many systems, protect them as sensitive services.

### 15.1. Restrict network paths and connection targets

Define which sources the connector may contact, how target host identities are verified, and where results are sent.

Never use addresses from arbitrary input data as subsequent query targets. Source metadata must be treated as untrusted data requiring validation, not instructions telling the connector to expand scope.

### 15.2. Validate untrusted data

Account names, labels, and descriptions may contain malformed or misleading content. Ingestion must validate types, sizes, structures, and safe rendering.

Never execute name or description strings as code. Never treat a target-side "approved" label as proof of authorized PAM approval.

### 15.3. Protect deployment and updates

Control who can modify connector code, configuration, identity, and endpoints. Someone able to alter the connector can falsify reported data or abuse the collection identity's permissions.

Record connector version and schema with each run to explain result shifts after updates.

### 15.4. Protect the inventory store

Even without passwords, the inventory maps where powerful accounts and access paths reside. Restrict viewers, data exporters, and record editors.

Raw evidence or evidence references must be protected so conclusions can be re-verified when needed.

## 16. Quality tracking and evidence

### 16.1. Metrics need clear denominators

In the 12-database example:

- Completion rate for required data types in the assigned list is **10/12**.
- One partially collected source and one unobserved source must be reported separately.
- Overall infrastructure coverage cannot be inferred without a reliable scope catalog.

Also distinguish discovered accounts, confirmed privileged accounts, and accounts controlled by PAM under concrete criteria. These are distinct sets.

### 16.2. Useful metrics

| Metric | Meaning |
| --- | --- |
| Scope completion rate | Degree to which defined visibility goals are met |
| Observation age | Data freshness by source and object |
| Permission or auth errors | Gaps caused by connector identity |
| Pagination or data errors | Risk of incomplete lists |
| Objects missing owners | Tasks requiring accountability confirmation |
| Uncertain mappings | Risk of false merges or misses during reconciliation |
| Pending findings | Gap between discovery and control changes |
| Unreviewed privilege changes | Items requiring event-driven review |

Do not optimize merely by inflating record counts. Duplicate or stale data makes reports larger yet less trustworthy.

### 16.3. Evidence of a run

Correlate:

1. Approved scope and configuration.
2. Connector identity, version, and execution time.
3. Queried sources and completed data slices.
4. Errors, gaps, and visibility limits.
5. Normalization results, mappings, and analysis rules.
6. Generated findings and follow-up decisions.

Logs must suffice to explain results without containing credentials, access tokens, or unnecessary sensitive content.

## 17. Common design mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Granting global admin for easy discovery | Expanded blast radius if connector is compromised | Design permissions per operation and source |
| Merging accounts by name | Misattributed principals and privileges | Use source IDs, scope, and evidence |
| Reading only the first page | Missing objects while reporting success | Track pagination and completeness |
| Treating permission errors as empty lists | Falsely concluding no accounts exist | Distinguish errors, unobservable scope, and valid empty results |
| Auto-deleting records when objects vanish | Lost management info or service disruption | Reconcile absence against completed scope |
| Treating every role as active privilege | Misjudges conditions or JIT state | Preserve relationship types and platform rules |
| Collecting secret values too | Creates new credential exposure points | Fetch only needed metadata |
| Auto-rotating immediately upon discovery | Can break unknown dependencies | Route to confirmed workflow |
| Measuring only found account counts | Cannot assess coverage or freshness | Define scope, quality, and denominators |
| Not storing conclusion provenance | Hard to audit or investigate discrepancies | Link observations, rules, and decisions |

## 18. Self-assessment exercise

A connector returns fewer accounts on every run. The operations team plans to automatically delete records no longer seen from the vault. Meanwhile, the connector identity's permissions were recently changed; one API returns only the first page; and some workloads are short-lived.

Determine:

1. Why does a drop in account count not prove privileges decreased?
2. What evidence is needed before concluding an account was deleted?
3. Which parts must be marked as incomplete observation?
4. How can detection of short-lived workloads be improved?
5. Why should vault records not be auto-deleted based on these results?

### Analysis hints

**Counts:** counts can drop due to missing permissions, pagination bugs, or missed ephemeral objects. That reflects reduced visibility, not necessarily real target changes.

**Deletion evidence:** requires a complete collection across the right scope plus appropriate confirmation, such as source events or authorized state checks.

**Completeness:** must be reported per source and data type. Never let a global success status mask failed slices.

**Ephemeral workloads:** combine events, orchestration data, and periodic reconciliation, while handling lag, duplicates, and ordering.

**Vault records:** deleting from the vault does not revoke the target account, risks losing needed management references, and hinders incident response. Decisions belong in lifecycle workflows.

## 19. Key takeaways

- A discovery connector provides visibility into resources, identities, and privilege relationships within a defined scope.
- Separate discovery, privilege analysis, PAM reconciliation, and account-modifying actions.
- Least privilege applies to the connector itself, its identity, and its vault, network, and data paths.
- Source identifiers and relationship context matter more than matching account names.
- Errors, pagination, stale data, and partial observations must appear in results.
- An object no longer appearing does not prove deletion; having a PAM record does not prove all controls are active.
- Useful findings must lead to owned tasks, dependency verification, and traceable evidence.
