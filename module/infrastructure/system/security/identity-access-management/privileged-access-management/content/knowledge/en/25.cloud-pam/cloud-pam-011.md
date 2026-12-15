# Multi-account privilege

## Lesson Objectives

In the Cloud PAM chapter of the Privileged Access Management (PAM) module, **multi-account privilege** addresses governing elevated access when an organization operates multiple cloud boundaries and allows certain identities, services, or management systems to reach across those boundaries.

An organization may separate production, testing, shared services, and auditing into distinct accounts. Separating accounts establishes administrative boundaries, yet does not guarantee security isolation on its own. An overly trusted role, a deployment system holding access across every account, or a shared credential can bridge all those boundaries back together.

This lesson uses "cloud account" as an access-organization concept. Depending on the platform, boundaries may be accounts, subscriptions, projects, or other constructs. They are not strictly equivalent in IAM, inheritance, and governance. Diagrams, policies, and pseudocode below illustrate provider-neutral designs, not configurations dropped straight into a cloud.

After this lesson, you can:

- Map privileged access paths across accounts.
- Distinguish source-account permissions, trust relationships, and target-account permissions.
- Design centralized PAM while keeping permissions scoped per account and task.
- Apply least privilege, JIT/JEA, separation of duties, and workload identity controls.
- Manage account lifecycles, trust changes, and cross-account permission revocation.
- Reconcile evidence and handle incidents spanning multiple accounts.

## 1. What Does Separating Accounts Solve?

A simple model might include:

| Illustrative Boundary | Purpose |
|---|---|
| Organization administration | Manage account structure and certain global policies |
| Identity and PAM | Federate identities, orchestrate requests, and provision access |
| Production per business domain | Isolate workloads and operational access |
| Testing | Development, testing, and practice with appropriate data |
| Shared services | Provide components consumed by multiple systems |
| Security evidence | Collect and protect logs for investigations |

The intended benefit is shrinking the blast radius of an error or compromised account. If a test workload is compromised, it should not automatically become an admin path into production.

However, many bridges exist beyond "signing into another account":

- Roles can be assumed from another account.
- Resource policies can allow external principals access.
- Workloads can read secrets belonging to a stronger identity.
- Pipelines can deploy code into multiple accounts.
- Organization-level admin rights can affect downstream policies or governance structure, depending on platform.
- Data, keys, backups, and artifact stores can be shared.
- One account can hold delegated service-administration rights across other accounts.

Hence, an account list is only a starting point. Understanding privilege requires mapping every path allowing a subject to affect resources in another boundary.

### Network Connectivity Is Not IAM Authorization

Two accounts having network connectivity does not mean principals in one can call every API in the other. Conversely, a cloud API can be reached along an authorized path without private networking between two workloads.

Designs must verify both reachability to the target and acceptance by the target. Checking only one misses access paths or misjudges isolation.

## 2. Three Permission Layers in a Cross-Account Access Path

Consider an operations engineer needing to act on a service in a production account. The system may use a PAM broker to help create a session under a role in the target account.

Three layers must be separated:

1. **Source-side permissions or conditions:** who may request or initiate the access path.
2. **Trust relationship at the target boundary:** which principals, sessions, or delegation mechanisms the target accepts.
3. **Target-side action permissions:** once accepted, what the session may do on which resources.

Depending on platform and access type, policies combine differently. Never treat this diagram as one universal authorization evaluation formula across all clouds; map it to real mechanics.

```text
Authenticated engineer
    |
    | allowed to request task within eligibility scope
    v
PAM broker
    |
    | target trusts the right identity and allowed conditions
    v
Operational role in production account
    |
    | narrow permission set for the task
    v
Exact approved production resource
```

A trust letting the broker create sessions does not mean every role should trust the broker. A target role with broad rights is also not narrow merely because the PAM UI labels the request "view status."

### Example of Two Distinct Errors

**Trust error:** the production operational role accepts too many principals from the management account. An unrelated workload can traverse that path.

**Permission error:** trust accepts only the right broker, yet the target role holds IAM admin rights and reads all secrets. A tiny operational request still receives an oversized scope.

Fix the right layer. Narrowing trust does not narrow a legitimate session's permissions. Narrowing permissions does not stop unintended principals from creating sessions if trust stays open.

## 3. Modeling Access as a Graph

In multi-account environments, a "which user has which role" table rarely suffices. Inspect edges linking principals, roles, workloads, and resources.

A conceptual graph might look like:

```text
Engineer identity
    --> eligibility in PAM
    --> approved plan
    --> broker
    --> task-scoped role in account-P
    --> production service

Pipeline
    --> deployment role in account-P
    --> replace workload image
    --> workload identity
    --> read business data

External principal
    --> resource policy in account-D
    --> read a shared object set
```

The second path shows how image-replacement rights can have impact equivalent to using the workload's permissions. If a pipeline can replace code of a service permitted to read sensitive data, you cannot classify the pipeline solely as "deployment access."

The third path shows not all cross-account access passes through an intermediate role. A resource policy can create its own path depending on service and platform.

### Edges to Inventory

| Permission Edge | Question to Answer |
|---|---|
| Principal to role | Who may start a session, under what conditions? |
| Role to another role | Can access be chained or escalated? |
| Principal to resource policy | Does the resource accept external principals? |
| Principal to secret | Which identity or system does the secret unlock? |
| Principal to workload | Can code, parameters, or execution identity be altered? |
| Principal to policy or trust | Can it edit grant paths itself? |
| Account to shared admin service | Are there cross-account delegated admin rights? |
| Principal to logs and evidence | Can it delete or disrupt audit trails? |
| Principal to backups or keys | Can it reach data copies or alter recovery capability? |

The map must show effective permissions and capabilities to re-grant permissions. A principal lacking data-read rights that can edit policies to grant them remains a privileged subject requiring control.

## 4. Account Inventory and Stable Identifiers

An account catalog should hold at least:

- Platform-stable identifier.
- Display name and environment.
- Business owner and technical owner.
- Position in the management hierarchy.
- Sensitivity tier and critical workloads.
- Permitted identity paths.
- Supported PAM roles or permission packages.
- Key trusts, resource policies, and cross-account delegations.
- Lifecycle state and evidence-collection capability.

Never determine environment solely from the substring `"prod"` in an account name. Display names can change, collide, or be misapplied. Attributes used in access decisions must come from trusted sources with controlled edit rights.

An orchestration target key might look like:

```text
target = (
  provider,
  organization_or_tenant_id,
  account_boundary_id,
  role_or_permission_package_id,
  resource_scope,
  configuration_revision
)
```

Never use a lone role name as a sufficient target. `"Operator"` in a test account and `"Operator"` in production are two different targets.

### Organization-Admin Accounts Must Be Assessed Separately

Accounts or principals administering organization hierarchy should not be treated like ordinary workload accounts. Their impact can lie in altering global policies, registering accounts, or delegating service administration.

Exact capabilities depend on the platform. Do not assume org-admin rights automatically read all data, yet never ignore the paths those rights can open.

Separately evaluate hierarchy-edit rights, guardrail deployment rights, delegated-admin rights, and data access rights.

## 5. Centralized PAM Architecture, Per-Account Execution Scope

A manageable model centralizes identity and request workflows while keeping execution roles scoped per account and task.

```text
                       Identity source
                             |
                             v
                   PAM: request and approval
                             |
                   Broker within permitted scope
                     /               \
                    v                 v
             Role in account-A   Role in account-B
             Task A              Task B
                    |                 |
                    v                 v
             Resource A          Resource B

          Evidence from branches --> evidence protection zone
```

Centralization must not mean handing out one shared admin credential to everyone. The broker must target exact destinations, enforce request permissions, and preserve accountability.

### Separating Roles of Shared Components

| Component | Primary Responsibility | Permissions That Must Not Come by Default |
|---|---|---|
| Identity source | Authenticate and supply trusted attributes | Edit all workload policies |
| PAM | Manage eligibility, approvals, durations | Arbitrarily execute all cloud APIs |
| Broker | Open execution paths per plan | Pick arbitrary accounts or roles outside catalog |
| Platform pipeline | Deploy baselines and approved roles | Routinely use operators' business permissions |
| Audit team | Read and reconcile evidence | Modify rights or delete audited trails |
| Emergency mechanism | Recover essential control capabilities | Become unreviewed standing admin path |

Both brokers and role-deployment pipelines are privileged components. If one principal can edit trusts, edit permissions, self-approve, and execute, splitting screens creates zero separation of duties.

### Bounding the Hub's Blast Radius

A single broker can become a risk concentration point. Depending on requirements, split brokers by environment, business domain, or sensitivity tier.

Check what accounts a component can reach and what it can do inside each if compromised. Good design provides concrete answers rather than "everything goes through PAM."

Never wire every new account into a hub admin role automatically just because they share an organization. Organization membership is an administrative attribute; it does not replace purposeful access grants.

## 6. Designing Task-Based Roles and Trusts

A permission package should be described by actual capabilities, such as:

```text
Permission package: payment-service-restart
Target: account-P / payment-service
Permits: actions genuinely needed to restart the service
Excludes: edit IAM, read secrets, change image, change workload identity
Duration: per approved JIT request
Eligible requesters: defined operations group
```

If the platform offers no narrow restart permission, a broker or runbook may be needed to execute required actions. Protect the runbook, parameters, and execution identity. Never treat a UI button labeled Restart as proof actions are bounded.

### Trusts Must Define Subjects and Conditions

A conceptual trust must clarify:

- Exact source principal.
- Accepted session types or identity-federation mechanisms.
- Intended audience or token purpose if applicable.
- Attributes and conditions actually verified by the trusted side.
- Source and environment bounds where supported.
- Who can edit the trust.
- What happens when source principal or source account changes state.

Never trust a claim solely because its name looks familiar. Client-submitted claims do not equal attributes verified by a trusted identity source.

### Effective Permissions Do Not Live Only in Target Roles

Sessions can also be affected by resource policies, org constraints, session bounds, and other platform layers. Those layers have distinct combination rules.

Verify effective access with appropriate mechanisms rather than copying one "union all permissions" or "intersect all policies" formula across all situations.

For shared resources, evaluate both permissions granted to the principal and how the resource accepts external callers. A narrow role in `account-A` does not mean resources in `account-B` block other paths.

## 7. Human Identities and Accountability

If multiple engineers appear in cloud logs under one shared broker name without reverse correlation, investigating who did what becomes difficult.

The evidence chain must link:

```text
Human identity
    --> PAM request
    --> approved plan
    --> session or action executed by broker
    --> principal and events in target account
```

Mechanisms can vary: session metadata, correlation IDs, request identifiers, or broker logs. Not every platform propagates end-user identity to every service. Know what the cloud supplies and what must be joined from other systems.

Human-readable session names are not identity proof if callers can pick them freely. Bind metadata to verified attributes and protect edit rights.

### Avoid Shared Admin Accounts

Shared accounts impede individual revocation and accountability. If a technical identity is needed for a broker, users should not receive that identity's credentials directly.

Where long-lived credentials exist for a special integration, manage them as privileged secrets: owner, storage, retrieval rights, rotation, and leak response. Multi-account credentials carry a bigger blast radius than single-task single-target credentials.

### Personnel Changes and Eligibility

When someone changes teams or leaves, block new request paths and handle active sessions or grants. Removing someone from a source-directory group does not prove all cloud sessions ended instantaneously.

Reviews must also account for multiple identities, nested groups, and direct out-of-PAM grants.

## 8. Cross-Account Workloads and Pipelines

A workload in one account may legitimately need resources in another account. Design must separate workload identities from human identities and scope by function.

For example, a processing job may read a set of objects in a data account. It does not thereby need role management, full secret access, or datastore permission edits.

### Pay Special Attention to Deployment Rights

A pipeline permitted to swap workload code can reach data the workload is allowed to read. Evaluate:

- Who edits pipeline code and configs.
- Who approves deployed artifacts.
- Which accounts, roles, and resources the pipeline can select.
- Whether execution identities can be swapped or deployment credentials read.
- Whether unintended branches, jobs, or repositories can obtain access.
- Whether workload tokens are accepted by the wrong audience or environment.

Never put one org-wide deployment secret across every repository. When suitable workload identity mechanisms exist, restrict trust to verified execution sources and needed scopes.

### Shared Services Are Not Inherently Low Risk

Artifact stores, backup systems, vaults, key services, and observability platforms can span many accounts.

A modified artifact can enter multiple workloads. Backup rights can reach data copies. Secret-read access in a shared service can unlock identities in other accounts.

Include these services in the privilege graph and design permissions per concrete consumer, not just a "shared services" label.

## 9. JIT for One or Multiple Accounts

A JIT request must enumerate exact targets. Never approve "production ops access" and let the user pick additional accounts afterward.

A plan might look like:

```yaml
# Teaching model, not a deployable cloud policy.
requestId: change-581
revision: 2
requester: engineer-18
purpose: restart-approved-services
targets:
  - accountId: account-P1
    permissionPackage: service-restart
    resourceId: payment-service
  - accountId: account-P2
    permissionPackage: service-restart
    resourceId: reconciliation-service
time:
  start: approved-start
  deadline: approved-deadline
constraints:
  allowAdditionalTargets: false
  allowIamChanges: false
  allowDelegation: false
approval:
  bindToExactPlanRevision: true
```

Constraints in the model only hold when mapped to real enforcement across PAM, brokers, and the cloud. A field `allowDelegation=false` stops no privilege forwarding if the actual role still permits it.

### Approval Scoped to Responsibility

The owner of `account-P1` is not automatically authorized to approve `account-P2`. Multi-target requests may need distinct approvals per scope.

Never stretch an approval beyond what the approver saw. Modifying account lists, roles, resources, or durations requires a new plan revision and reapplying approval rules.

### Do Not Assume Cross-Account Atomic Transactions

Provisioning in `account-P1` can succeed while `account-P2` fails. The orchestrator must track per-target status.

Depending on business requirements, choose one of:

- Allow the user to start only when all required targets are ready.
- Allow partial execution if the plan permits.
- Revoke created grants when a mandatory target fails.

Compensating revocation cleans up granted access only. It does not undo business actions already executed.

Even before the UI shows `ACTIVE`, a newly created binding can have impact. Shrink partial-provisioning windows, track ownership, and reconcile after failures. Never describe a cross-account API sequence as all-or-nothing if real mechanics offer no such guarantee.

### Manage Grants by Target and Revision

```text
managed_grant = (
  request_id,
  request_revision,
  target_account_id,
  target_role_or_binding_id,
  principal_id,
  owner_controller,
  deadline
)
```

Retries must reconcile the exact grant. Cleanup jobs from older revisions must never remove access belonging to newer requests or shared grants they do not own.

If multiple requests share one binding, use reference tracking and matching revocation logic. Never delete a binding simply because one of several requests expired.

### Permission Duration and Session Duration

Sessions created near the deadline must not automatically gain a full new duration exceeding approved windows. Design must limit session creation and session lifetimes per platform semantics.

When revoking a cross-account path, inspect all of:

- Ability to create new sessions at the target.
- Existing bindings or grants.
- Issued session credentials.
- Other sessions or identities spawned via delegation.
- Persistent changes made during the access window.

Deleting a trust may block a new session path, yet must not be assumed to kill every existing credential. Verify per cloud mechanism in use.

## 10. Account Lifecycle Is Trust-Relationship Lifecycle

### 10.1. Onboarding

A new account should not automatically inherit all trusts and admin rights of active accounts.

A sequence might be:

1. Register identifier and owner.
2. Define environment, sensitivity, and hierarchy placement.
3. Deploy identity and evidence-collection baselines.
4. Create task roles and approved trusts.
5. Verify allow and deny paths.
6. Register the account in the PAM catalog.
7. Enable access activation within ready scopes.

Use an intermediate state so accounts lacking completed baselines cannot become normal JIT targets.

Onboarding pipelines are privileged components. Restrict who edits templates, who approves, and which trusted principals can be selected. One template bug can propagate bad trusts across many accounts.

### 10.2. Changing Hierarchy Placement or Owner

When an account switches business domain, environment, or management placement, inherited policies and approval authority can change.

Review:

- Whether roles and eligibility remain valid.
- Whether old trusts remain permitted.
- Whether old groups still hold direct access.
- Whether old shared resources and pipelines remain needed.
- Whether historical evidence retains event-time owner info.

Never just flip an environment label and leave all administrative paths untouched.

### 10.3. Suspension or Isolation

When isolating an account for an incident, removing it from the PAM catalog blocks only one request path. Existing trusts, resource policies, credentials, and sessions can still operate.

Isolation plans must follow the real permission graph while preserving recovery and evidence-collection paths. Never cut all responder access before ensuring a designed control mechanism remains.

### 10.4. Decommissioning

Before closing or retiring an account, handle both inbound and outbound relationships:

- Trusts and grants for external principals.
- Permissions held by internal principals in other accounts.
- Credentials and secrets issued to integrations.
- Pipelines, schedules, and jobs still referencing the account.
- Resource policies in other accounts trusting old principals.
- Data, keys, backups, and evidence retention duties.
- Whether shared resources have a new owner.

Never assume deleting a role or closing an account automatically cleans up references elsewhere. Handle per platform capability and reconcile.

## 11. Guardrails, Standardization, and Drift Detection

Guardrails are global constraints curbing unintended grants or usage. Depending on platform, they can live at multiple layers.

Example control goals:

- Prevent test workloads from receiving production admin rights.
- Prevent routine ops roles from editing IAM or disrupting evidence.
- Allow trusts only from registered principals.
- Prevent brokers from granting permission packages outside approved catalogs.
- Restrict paths creating long-lived credentials in operational sessions.

Never assume org-level guardrails cover every principal type, resource, or special privilege. Verify applicability scope and exceptions of concrete mechanisms.

### Templates Are Baselines, Not Effective Permissions

Two accounts deployed from the same template can diverge over months via manual edits, old versions, or new resources.

Compare observed state against approved baselines:

| Drift Type | Example |
|---|---|
| Broader trust | Uncataloged principal appears |
| Broader permissions | Restart role gained IAM edit rights |
| Wrong scope | Binding at account level instead of one resource |
| Lost time bound | Temporary grant lost condition or cleanup schedule |
| Out-of-PAM path | Unrecorded direct permissions for users |
| Degraded evidence | Account stopped sending full events |
| Unclear ownership | Grant exists without matching request |

### Remediate Drift by Ownership

Do not blindly delete every role or binding differing from templates without identifying provenance. A permission may belong to another legitimate system, an approved exception, or active incident response.

For controller-managed objects, use identifiers, revisions, and conditional updates if supported. Read back and reconcile after actions.

A local database revision check does not stop a slow in-flight cloud API call. Account for concurrency, serialization, and post-change verification.

## 12. Cross-Account Evidence

One access event can emit records across the identity source, PAM, broker, source account, and target account. Not all events share the same identifier fields or arrival timestamps.

Reconciliation chains should connect:

```text
request_id + revision
    --> human or workload identity
    --> approval and scope
    --> source principal
    --> target role or principal
    --> actual session or execution
    --> resource actions
    --> access closure and verification
```

### Data to Retain

| Group | Needed Data |
|---|---|
| Boundaries | Provider, organization ID, and source/target accounts |
| Subjects | Original identity, source principal, target principal |
| Authority | Request ID, revision, approval reference, permission package |
| Session | Session reference, creation timestamp, and relevant bounds |
| Activity | Action, resource ID, outcome |
| Configuration | Trust, role, or policy revisions needed for investigation |
| Revocation | Revoked objects, timestamps, observations, and unverified portions |

Never log credentials, tokens, private keys, or secrets merely to link events easily. Correlation IDs must be references, never values permitting session reuse.

### Protect Evidence from Monitored Principals

Workload account operators should not automatically hold permissions to alter or delete independent investigative log copies.

However, shipping logs to another account alone is insufficient. Control delivery paths, config-edit permissions, delete permissions, retention, and collection-outage detection.

A log gap does not prove no activity occurred. Separate zero events, delayed events, and disrupted collection paths.

### Retain Event-Time Context

Accounts can be renamed, moved across management groups, or change owners. Evidence interpreted solely against today's catalog can misread historical events.

Retain historical info or configuration version references answering what roles, trusts, and scopes meant at that moment.

## 13. Incident Response for Cross-Account Privileges

### Compromised Workload Account

Do not check permissions solely inside that account. Trace outbound paths:

- Which principals can assume roles in other accounts.
- Which resource policies accept the affected principal.
- Which secrets or credentials may have been read.
- Which pipelines or workloads elsewhere can be modified.
- Which sessions were created before detection.
- Which objects were created to persist access.

Revoking source rights must accompany handling linked paths and sessions per platform mechanics. One API denied from the source does not prove a principal that already pivoted to another identity is blocked.

### Compromised Broker or Shared Identity Source

Impact can span more than one account. Prioritize mapping which targets trust that component and which permission packages it can obtain.

A response plan needs:

1. Mechanisms blocking new grants or sessions from the affected path.
2. List of trusts, grants, and sessions requiring action at each target.
3. Independent emergency paths to avoid locking out recovery.
4. Evidence preservation prior to altering sensitive configs where feasible.
5. Audits of IAM, credential, pipeline, and logging edits during the incident window.
6. Per-account verification documenting unverified portions.
7. Trust restoration scoped per verified unit.

Do not rush to re-enable all trusts simply because the broker restarted. Remediate related identities, credentials, and trust configs too.

### Do Not Equate Revocation with Removing Persistence

Revoking a grant closes one access path. It does not erase newly minted credentials, altered artifacts, copied data, or newly created roles.

Investigate persistent modifications and remediate each category. Blanket credential rotation does not revert IAM edits or restore workload integrity.

## 14. Illustrative Scenario

### Context

An organization operates five accounts:

```text
account-I: identity and PAM orchestration
account-P: production payment service
account-O: production order service
account-B: pipelines and artifacts
account-L: security evidence
```

Engineer Lan needs to restart `payment-service` in `account-P`. A pipeline in `account-B` deploys software to `account-P` and `account-O`.

### Designing the Operational Path

Lan is eligible only for the `payment-service-restart` package in `account-P`. The approved plan binds to the service ID and deadline.

The broker in `account-I` opens only the matching role. That role cannot edit IAM, read secrets, or swap images. If a runbook is required to preserve bounds, Lan can pick only approved inputs.

Activity correlates back to Lan's request while evidence ships to `account-L` along protected collection paths.

### Why Must `account-B` Still Be Evaluated?

If Lan can also edit pipelines or artifacts without independent controls, she can affect code running under production workload identities. That path can unlock broader privileges than the restart package.

Hence, the permission matrix must include:

- PAM usage rights.
- Pipeline edit rights.
- Artifact publishing rights.
- Workload identity modification rights.
- Access to secrets used for deployment.

You cannot conclude Lan holds only restart access by inspecting a single role in `account-P`.

### When `account-P` Must Be Isolated

The organization blocks new activations, handles relevant grants and sessions, checks pipeline paths, reviews resource policies, and preserves response access.

Do not wipe all permissions of `account-L` or sever evidence flows merely because they connect to `account-P`. Handle each path by its purpose and actual permissions.

## 15. Practice Exercise: Mapping and Verifying Permissions

Use a test environment with dummy data, or model on paper if a suitable cloud is unavailable. Never open broad production access for the exercise.

### Step 1: Catalog Three Boundaries

Pick three dummy accounts:

```text
account-C: orchestration
account-T: test workloads
account-E: evidence
```

Identify owners, principals, roles, resources, and shared paths. Specify exact target IDs instead of display names alone.

### Step 2: Draw the Permission Graph

Add edges:

- Human to eligibility.
- Broker to role in `account-T`.
- Role to a test resource.
- Pipeline to workload-modification rights.
- Workload account to evidence-shipping path.
- Any secret-read or identity-switching paths if present.

Mark which edges are standing rights, which are eligibility to request, and which are policy-editing capabilities.

### Step 3: Define One Task

Choose one narrow, safe operation. Specify role, actions, resources, duration, and approver.

Hunt for indirect escalation paths: editing trusts, swapping images, attaching stronger identities, reading credentials, and altering logs. Exclude anything unnecessary for the task from the permission package.

### Step 4: Verify Allow and Deny Paths

| Scenario | Expected Result |
|---|---|
| Right human, right plan, right target account | Allowed for exact task |
| Same role name in unapproved account | Denied |
| Requester edits target post-approval | Old approval no longer valid |
| Unrelated workload in source account calls target | Blocked by trust or matching control |
| Valid principal invokes action outside task package | Denied |
| Operator edits trust to self-expand access | Blocked by permission separation |
| Test session tries reaching production | No permitted path outside plan |
| Resource policy opens access outside PAM | Detected in permission map |
| Pipeline can alter high-privilege workload | Flagged as privileged path needing control |
| One target succeeds provisioning, another fails | Per-target status clear and compensated per plan |
| Provisioning retry after timeout | Produces no uncontrolled extra grants |
| Stale revocation job runs after newer request | Does not delete newer grant |
| Removing trust while issued sessions exist | Handles or tracks sessions per verified semantics |
| Adding new account to organization | Does not auto-receive admin trusts outside design |
| Changing owner or hierarchy placement | Inherited rights and authority reviewed |
| Account decommissioning | Inbound, outbound, and references reconciled |
| Locating a target-account event | Correlates back to subject and request, zero leaked credentials |

If a probe proves only one path blocked, note that limit. Never infer the entire graph is secure from a single failing API call.

### Step 5: Finalize Evidence

Deliverables should include:

- Account and owner catalog.
- Direct and indirect permission graph.
- Matrix of roles, trusts, actions, and resources.
- One JIT plan with immutable targets.
- Provisioning, usage, and closure evidence.
- List of unverified platform limitations.
- Response procedures if a source account or broker is compromised.

## 16. Common Mistakes

**Assuming all accounts in one organization should trust each other.** Organization membership does not replace business purpose. Trusts must follow specific subjects, tasks, and controlled scopes.

**Using one shared admin role across every account.** A source-side mistake can spill across many targets. Separate permissions by task, environment, and business domain when limiting blast radius.

**Inventorying only roles while ignoring resource policies, secrets, and pipelines.** Those paths can grant access without passing through PAM-displayed roles.

**Trusting caller-sent session names or user fields.** Correlate using verified data rather than treating readable strings as trustworthy identity.

**Revoking at the source and concluding all targets are safe.** Handle grants, sessions, delegation, and persistent changes across affected targets.

**Deploying identical templates then skipping reconciliation.** Real state drifts over time. Observe existing permissions and trusts.

**Concentrating approval, provisioning, and log deletion in one principal.** That creates a single path to break every control. Separate duties and protect evidence at suitable boundaries.

**Deleting permissions or accounts before mapping dependencies.** Can break recovery paths, disrupt services, or strand archived data access. Lifecycles must account for rights and data in other accounts.

## 17. Questions Before Opening Cross-Account Access

A design must answer:

1. Which subject needs to cross from which boundary to which boundary, and for what task?
2. Which exact principals and conditions does the target trust?
3. Once past the trust, which actions can the session execute on which resources?
4. Who can modify trusts, permissions, pipelines, or workload identities?
5. Are there resource policies, secrets, or shared paths bypassing PAM?
6. Are grants provisioned and closed per target, revision, and ownership?
7. How long do already-issued sessions survive after blocking new session issuance?
8. If the hub is compromised, what is the maximum blast radius in accounts and actions?
9. Does target-side evidence trace back to original identity and request?
10. When an account changes owner, is isolated, or decommissions, who cleans up inbound and outbound relationships?

Multi-account privilege must be managed as a network of authorization relationships. PAM delivers control when every path has a clear purpose, scope, owner, appropriate duration, and reconcilable evidence. Account count only describes how infrastructure is partitioned; trust relationships and re-granting capabilities reveal real isolation.
