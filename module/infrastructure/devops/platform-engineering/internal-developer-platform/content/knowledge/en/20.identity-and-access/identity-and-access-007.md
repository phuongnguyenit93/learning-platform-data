# Granting Least Privilege per Adapter and Workload Type

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) helps developers self-create services, provision resources, and deploy via the service catalog, templates, self-service APIs, and paved roads. The platform integrates numerous adapters to cloud providers, Kubernetes, Terraform, databases, networking, secret stores, and CI/CD. Each adapter performs different kinds of work, so its permissions must be restricted strictly to the right capability, operation, and resource scope.

## 1. The problem: an adapter permitted to create a database should not be able to delete any database

An IDP offers a `managed-database/production-standard` capability. A developer requests a database for `invoice-api/staging`. The platform API checks the requester, service ownership, quota, and policy; then a database adapter creates the instance, configures backups, and sets up private connectivity.

In an initial rollout, the platform team grants the adapter a cloud role with rights to:

- Create, modify, and delete any database in the account.
- Read all database secrets and snapshots.
- Modify IAM roles and network policies.
- List all resources across multiple teams.
- Access Terraform state across every workspace.

The adapter only needs to create one staging database, yet its identity can do far more. If the adapter has a bug, gets compromised, or receives a mistargeted operation, the blast radius is enormous.

**Least privilege for adapters** means granting exactly the permissions needed for the assigned type of work, within the exact resource scope and time window, separating read, write, and execution privileges wherever feasible.

### Learning objectives

After this lesson, learners will be able to:

1. Classify permissions by adapter, capability, operation, and side-effect type.
2. Build permission matrices covering read, plan, apply, update, delete, state, secrets, and verification.
3. Separate identities/roles per adapter or workload type carrying distinct risk profiles.
4. Issue short-lived credentials bound to operations and resource scopes.
5. Design adapter contracts that reject arbitrary commands or client-chosen roles.
6. Scope permissions for Terraform, Kubernetes, cloud API, database, network, and secret adapters.
7. Measure effective permissions, detect privilege creep, and test for zero excess rights.
8. Plan migrations from shared admin credentials to capability-scoped identities.

## 2. Why is a shared service account dangerous?

A single shared service account is often chosen for convenience: every adapter reads the same secret, every worker uses the same cloud role, and every operation flows through one queue. This causes three problems.

**First, permissions merge.** An adapter that only needs to read database status inherits database deletion rights because it shares an identity with the provisioner.

**Second, attribution blurs.** Provider audit logs show only `platform-worker-role`, unable to distinguish whether the network adapter, database adapter, or cleanup job made an API call.

**Third, a flaw in one adapter compromises other capabilities.** A compromised template renderer can grab the database provisioner's credentials if they share a process or secret mount.

| Design | Benefit | Risk |
|---|---|---|
| Single admin identity for all adapters | Minimal config, quick to start | Huge blast radius, hard-to-audit rights |
| One identity per team | Partial tenant isolation | Each identity can still be overly broad; role sprawl |
| Identity per adapter/capability | Clear accountability and technical scope | Requires managing mappings and lifecycles |
| Identity per adapter + risk tier/operation | Narrow scope, strong auditability | Requires broker, policies, and solid operations |

You do not necessarily need a new role per request. The goal is creating **meaningful permission boundaries**: job type, capability, tenant/environment, and risk tier.

## 3. Adapters are execution boundaries, not mere API pass-throughs

An adapter translates an IDP-domain operation into concrete backend commands. For instance:

- The database adapter translates `database.provision.request` into managed database creation APIs.
- The network adapter translates a private-endpoint capability into the corresponding resource graph.
- The Kubernetes adapter creates namespace-scoped resources.
- The Terraform adapter runs plan/apply on platform-managed workspaces.
- The secret adapter creates secret references or access bindings.
- The catalog adapter writes observed state once the provider finishes.

Adapters routinely hold backend credentials or call downstream services. Therefore each adapter is a **security boundary**: it must authenticate internal callers, check operation scopes, validate inputs, and invoke only permitted backend actions.

~~~mermaid
flowchart TD
    REQ["Developer / CI request"] --> API["Platform API: AuthN + AuthZ"]
    API --> OP["Trusted operation + policy decision"]
    OP --> ROUTER["Capability router"]
    ROUTER --> DB["Database adapter identity"]
    ROUTER --> NET["Network adapter identity"]
    ROUTER --> K8S["Kubernetes adapter identity"]
    ROUTER --> TF["Terraform adapter identity"]
    DB --> DBAPI["Managed database API"]
    NET --> NETAPI["Cloud network API"]
    K8S --> KAPI["Kubernetes API"]
    TF --> STATE["Scoped state backend"]
    TF --> CLOUD["Provider API"]
    DB --> AUDIT["Operation audit"]
    NET --> AUDIT
    K8S --> AUDIT
    TF --> AUDIT
~~~

This diagram does not require each adapter to be a separate OS process. If multiple adapters share a process, strictly isolate credentials and permissions per operation; if the runtime cannot reliably isolate secrets and identities, split the workloads.

## 4. Permission model: principal – adapter – operation – resource – context

A permission should never be reduced to a vague role name like `database-admin`. Evaluate permissions across a structured tuple:

| Element | Question | Example |
|---|---|---|
| Principal | Who is calling? | `worker://platform/db-provisioner` |
| Adapter/capability | Which component performs what class of work? | Managed DB adapter |
| Operation | What is the exact action? | Create, configure backup |
| Resource | Which object is affected? | `invoice-api/staging/orders` |
| Context | Which conditions must hold? | Tenant billing, approved region |
| Delegation | Which operation authorizes the action? | `op-271`, `grant-271` |
| Time | Are permissions still valid? | 10-minute credential TTL |
| Evidence | What results are recorded? | Provider operation ID, observed state |

**Adapter permissions** and **operation permissions** are two distinct layers. An adapter may be permitted to handle database provisioning, yet only for operations it legitimately claimed and strictly limited to the grant's staging database.

### Decision example

~~~text
principal = worker://platform/db-provisioner
capability = managed-database/production-standard
operation = database.create + database.configure-backup
target = database://billing/invoice-api/staging/orders
tenant = company/billing
grant = delegation://op-271
policy = db-provisioning/v5

decision = ALLOW_WITH_SCOPED_CREDENTIAL
~~~

If the same worker requests `database.delete` or its target switches to an out-of-grant production account, the decision must be Deny or require a new workflow/approval.

## 5. Classify workload types before granting permissions

An adapter typically handles multiple lifecycle stages. Bundling every stage into an admin role gives read tasks the same blast radius as destructive deletions.

| Operation class | Example | Side effect | Permissions to separate |
|---|---|---|---|
| Discover/lookup | Resolve resource metadata | Read | Scoped metadata read |
| Observe/verify | Poll provider status | Read | Observe exact resource |
| Preview/plan | Terraform plan, cost estimate | May read backend and produce artifacts | Plan/read-only provider scope |
| Provision/create | Create DB/bucket/namespace | Write | Create per capability |
| Configure/update | Enable backup, private access | Write | Update specific fields/actions |
| Bind/access grant | Attach workload identity or IAM binding | Modifies permissions | Controlled grant permission |
| Rotate | Change credentials/keys | Changes credentials | Rotate scoped to secret/resource |
| Delete/retire | Delete resource or revoke binding | Destructive | Separate delete, retention/approval |
| State maintenance | Lock/unlock/import/reconcile | Alters state/control plane | State-specific permission |
| Recovery/compensation | Recover after partial failure | Potentially destructive | Separate recovery authority |

### Reads are not always harmless

Reading raw Terraform state, secret values, database snapshots, or connection strings can expose sensitive data. Separate `catalog.read`, `resource.metadata.read`, `plan.read`, `state.read`, and `secret.value.read`.

### Previews also need boundaries

A plan command may call provider read APIs, inspect state, and produce artifacts containing sensitive values. Granting preview permissions does not permit reading all workspaces or downloading raw state onto user laptops.

## 6. Permission matrix as the design source for adapters

Before creating IAM roles, build a matrix per capability and adapter specifying allowed actions, targets, and conditions.

| Adapter | Operation | Scope | Forbidden |
|---|---|---|---|
| Database provisioner | Create/configure backup | DB capability, assigned tenant/account | Query app data, arbitrarily delete DBs |
| Network provisioner | Create private endpoint/rule | Permitted network segments | Open public ingress, edit global routes |
| Kubernetes adapter | Apply namespaced workload resources | Assigned namespace/environment | `cluster-admin`, reading other namespaces' secrets |
| Terraform runner | Plan/apply approved workspace | Mapped workspace/module/backend | Pick arbitrary state paths or provider roles |
| Secret binder | Create access bindings/secret refs | Approved secret paths and workloads | Dump all secret values |
| Catalog updater | Write observed metadata | `ResourceRef` bound to operation | Arbitrarily alter owners, approvals, or statuses |
| Cleanup worker | Retire eligible resources | Exact target set | Delete shared dependencies or legal-hold data |
| Observer | Poll/list metadata | Read scope | Mutate resources or IAM |

### Questions to verify when completing the matrix

- Can read permissions be separated from write permissions?
- Do any operations need a separate role because they change IAM or delete data?
- Can the adapter accept account, namespace, workspace, or role from caller inputs?
- Can credentials be bounded to tenant/environment/resource?
- If the adapter is compromised, can it invoke other adapters or read their secrets?
- Which rights revoke immediately versus waiting on provider TTLs?

The matrix drives role/policy creation and testing; **naming an adapter does not prove what permissions it actually holds**.

## 7. Capability contracts must constrain inputs and backend actions

A public capability exposed to developers describes the outcome they may request. The adapter contract defines the exact technical steps the platform uses to achieve it.

For example, `object-storage/private-standard` may permit:

- Creating a bucket in the platform-mapped account and region.
- Enabling encryption and versioning per baseline.
- Blocking public access.
- Attaching an access binding for a verified workload.
- Exporting an appropriate endpoint/secret reference.

It never lets callers choose the provider account, disable encryption, open public access, or supply arbitrary IAM roles.

### Illustrative contract

~~~yaml
apiVersion: platform.example.org/v1
kind: Capability
metadata:
  name: object-storage-private-standard
spec:
  inputs:
    requestedName:
      type: string
      maxLength: 48
    retentionDays:
      type: integer
      minimum: 30
  target:
    accountRef: resolved-by-platform
    environmentRef: from-authorized-service
  requiredActions:
    - storage.create
    - storage.configure-encryption
    - storage.block-public-access
    - storage.enable-versioning
  forbiddenInputs:
    - providerRole
    - accountId
    - publicAccess
    - arbitraryPolicyDocument
  outputs:
    - resourceRef
    - endpoint
    - accessBindingRef
~~~

This is an illustrative contract. Validation needs schemas, semantic policies, and adapter allowlists; JSON Schema alone cannot prove a requester holds rights on resolved resources or accounts.

## 8. Adapters must never accept arbitrary commands or raw provider identities

A dangerous API payload:

~~~json
{
  "adapter": "terraform",
  "command": "apply",
  "workspace": "production",
  "providerRole": "organization-admin",
  "arguments": ["-target=module.all"]
}
~~~

The caller chose the adapter, command, workspace, role, and flags. If the backend runs this payload, the API becomes a privileged command proxy.

Better design:

- Callers request a capability and logical target.
- Platform resolves the adapter/backend from the capability registry.
- The planner creates an operation pinned to implementation version and plan reference.
- Policy validates allowed actions and the resource graph.
- Workers may claim only authorized capabilities and tenants.
- The credential broker picks provider roles from server-side config.
- Adapters receive only the operation reference and validated parameters.
- Disallow raw shell commands, arbitrary Terraform flags, arbitrary Kubernetes manifests, or request-supplied cloud roles unless via a specially designed, strictly controlled capability.

### Adapter dispatch

~~~text
dispatch(operation):
    principal = authenticateWorker()
    op = trustedOperationStore.load(operation.id)

    require(principal.canExecute(op.capability, op.tenant))
    require(op.phase == "Eligible")
    require(op.adapterRef == registry.adapterFor(op.capability))
    require(op.implementationVersion in approvedVersions(op.capability))

    grant = delegationStore.validate(op.delegationGrantRef, op)
    credential = broker.issueFor(operation=op, actor=principal)

    adapter = registry.resolve(op.adapterRef)
    return adapter.executeValidatedOperation(op, grant, credential)
~~~

This is pseudocode. Adapter mappings and versions must come from an authoritative registry, never client input.

## 9. Identity isolation: single process or multiple processes?

Adapters can run as libraries inside a shared worker process or as standalone workloads. This choice directly affects credential isolation.

| Model | When suitable | Required controls |
|---|---|---|
| Shared worker process | Low-privilege adapters in the same trust/risk tier | Per-operation credential broker; never mount all secrets at once |
| Separate adapter processes | Adapters with differing privileges or backends | Workload identities, network policies, service auth |
| Pools per capability | Specialized tasks scaling independently | Claim scopes, queue ACLs, dedicated roles |
| Pools per risk/tenant | Production/destructive work or strict tenant isolation | Account/project isolation, separate credentials |
| Ephemeral runners | IaC or builds needing sandboxing | Short-lived identities, isolated filesystems, cleanup |

If a shared process can read every credential in memory or environment variables, giving adapters distinct names creates no real security boundary. Compromising adapter A steals adapter B's credentials. Isolate runtimes or broker credentials just-in-time without sharing access across processes.

## 10. Select roles via server-side mapping, not caller input

The credential broker should accept an operation reference and worker identity, then resolve roles from managed mappings:

~~~text
capability + environment + tenant + adapter
    -> approved execution profile
    -> provider account/project
    -> provider role
    -> allowed action/resource constraints
    -> session TTL
~~~

Never accept arbitrary role ARNs, subscription IDs, project IDs, or namespaces from developers. If a capability lets users select a region, validate it against data residency and permitted account mappings.

### Illustrative mapping

| Capability | Environment | Adapter | Execution profile |
|---|---|---|---|
| Private storage standard | Staging | Storage adapter | `storage-staging-limited` |
| Private storage standard | Production | Storage adapter | `storage-prod-reviewed` |
| Managed DB standard | Staging | DB adapter | `db-staging-provision` |
| Managed DB standard | Production | DB adapter | `db-prod-approved` |
| Private endpoint | Production | Network adapter | `network-prod-change` |
| Namespaced workload | Staging | Kubernetes adapter | `k8s-staging-namespace` |

Profile names are examples. Production profiles may require extra approvals and policies; they do not automatically carry broader API rights for identical capabilities if only target/risk differ.

### Fail closed when no mapping exists

If the registry lacks an execution profile for a capability, region, or tenant, the broker must refuse credential issuance and return an actionable reason code. Never fall back to an admin role “to make the request succeed.”

## 11. Permissions per stage: plan, apply, verify, and delete

A pipeline typically spans four permission groups:

1. **Plan:** read desired state and backend data needed to compute diffs.
2. **Apply:** modify resources strictly per the approved plan.
3. **Verify:** read actual state, health, and access conditions.
4. **Delete/retire:** tear down resources, bindings, or dependencies per lifecycle rules.

They do not all need the same credential. Observers need only read status; apply workers need create/update; cleanup workers need scoped delete. If a provider cannot split actions finely enough, enforce role/account/namespace boundaries plus additional PEPs.

### Plan and apply must remain bound

- Desired revision and module/provider versions.
- Workspace/backend identity.
- Plan digest and resource targets.
- Policy decision and approval references.
- State generation and lock conditions.
- Adapter implementation version.
- Allowed action set.

A new plan with a different digest requires re-evaluation/re-approval per policy. Workers must never generate a fresh plan and apply it under an old plan's approval.

## 12. Separating metadata read rights from state and secret read rights

A developer may browse a database's catalog entry without needing raw state or secret values. Both adapters and users require fine-grained read permissions.

| Data class | Example | Permission |
|---|---|---|
| Public catalog metadata | Capability name, display owner team | `catalog.read` |
| Resource metadata | Endpoint, region, size, status | `resource.metadata.read` |
| Plan summary | Redacted create/update/delete summary | `plan.summary.read` |
| Raw plan | Sensitive values, full detailed diff | `plan.artifact.read` |
| IaC state | Attributes, outputs, sometimes secrets | `state.read` |
| Secret reference | Name/path/version reference | `secret.metadata.read` |
| Secret value | Password, token, key | `secret.value.read` |
| Provider credential | Temporary cloud token | Only required adapter/broker |

### Secret adapters should bind rather than dump

When a workload needs database credentials, the platform can create a secret reference/access binding resolved by the workload's own identity at runtime. Adapters should never return raw passwords to the portal or write them into the catalog.

### Logging and debugging

Never log raw environments, `Authorization` headers, state files, secret values, or provider credentials. Enforce redaction inside adapter and client libraries rather than relying on developers remembering to scrub debug output.

## 13. Terraform/OpenTofu adapter: separating state, plan, and provider rights

Terraform runners routinely touch multiple surfaces at once: reading modules, reading state, locking state, calling providers, writing state, and saving plan artifacts. Do not treat all of these as a single permission.

### Permission domains

| Domain | Task | Recommended restriction |
|---|---|---|
| Source/module | Read published modules | Repository/version allowlist |
| Backend state | Read/write state | Fixed workspace mapping per service/environment |
| State lock | Lock/unlock | Only the state backend for that operation |
| Plan | Read state/provider metadata, build plan | Read-only provider role where feasible |
| Apply | Mutate resources | Exact approved plan, capability-scoped provider role |
| Output | Read catalog-relevant outputs | Output allowlist, redact sensitive values |
| Import/move | Bring resources into state | Dedicated migration workflow/role |
| Destroy | Delete resources | Separate destructive permission and approval |

### Runners must never pick state paths

Never allow callers to pass arbitrary `backendConfig` or state paths. Resolve workspaces from trusted mappings:

~~~text
serviceRef + environmentRef + capability
    -> workspaceRef
    -> backend account/project
    -> state key
    -> adapter execution profile
~~~

If a worker can read an entire object-storage state bucket, a path-traversal bug or arbitrary backend config can expose another team's state. Enforce bucket/container/workspace ACLs, strictly enforced key prefixes, and separate roles by tenant/environment when needed.

### Plan artifacts and apply

Saved plans can hold secrets. Store artifacts in an isolated store with ACLs limited to planner/approver/runner, encryption, TTLs, and digests. Apply workers verify digest, workspace, state generation, module/provider lockfiles, and implementation version. Never accept `terraform apply -auto-approve` from callers.

### Separating destroy from routine apply

If an apply role includes permission to delete any resource, a module bug can still trigger destructive operations. Use distinct execution profiles for deletions, dedicated policies/approvals, and provider deletion protection. When a backend cannot split create/update from delete, narrow account/workspace scope and add guardrails during plan review.

## 14. Kubernetes adapter: RBAC by namespace, resource kind, and verb

A Kubernetes controller typically runs under a ServiceAccount. Granting a `ClusterRole` with `*` across all API groups, resources, and verbs turns the controller into a privilege-escalation vector.

### Capability-scoped RBAC

| Capability | Resource/kind | Typical verbs | Scope |
|---|---|---|---|
| Basic workload | Deployments, Services | `get`/`list`/`watch`/`create`/`update`/`patch` | Service's namespace |
| Config delivery | ConfigMaps | `get`/`create`/`update`/`patch` | Assigned namespace |
| Secret binding | ExternalSecret / Secret ref CRD | `create`/`update`/`get` | Approved bindings only |
| Private ingress | Ingress / Gateway API | `create`/`update`/`get` | Permitted namespace and class |
| Autoscaling | HPA | `get`/`create`/`update` | Same-namespace workloads |
| Network policy | NetworkPolicy | `get`/`create`/`update` | Namespace or policy owner |
| Cluster admin | Nodes, CRDs, ClusterRoles | Not granted to app adapters | Platform admin workflows |

This table is a starting point; exact verbs and resources depend on controller/API versions and actual behavior. Observe the API calls a controller genuinely makes in test environments and trim excess permissions.

### Preventing confused deputy via custom resources

A custom resource may specify `namespaceRef`, `secretRef`, `serviceAccountName`, or external account IDs. Broadly privileged controllers must never trust those fields blindly. Admission policies and controller validation must check that targets fall inside the request's verified ownership and scope.

### Namespace isolation fails if secrets or CRDs are cluster-scoped

A controller able to read Secrets in any namespace retains a huge blast radius even if it only deploys Pods into team namespaces. Audit `ClusterRole`s, `impersonate`, `bind`, `escalate`, `tokenrequest`, and secret reads separately. Never grant `bind`/`escalate` or create `ClusterRoleBinding`s unless the capability strictly requires them.

### Workload identity

Application pods run under their own ServiceAccount/Workload Identity. Provisioner ServiceAccounts must never be attached to app Deployments, and app runtimes must never inherit controller permissions.

## 15. Cloud resource adapters: IAM by action and resource conditions

Cloud APIs vary in permission granularity. An object-storage adapter may need actions to create buckets, configure encryption, block public access, and set access policies—yet org-wide IAM management must never be added just to make provisioning pass.

### Designing execution profiles

- Partition accounts/projects/subscriptions by environment or tenant where appropriate.
- Restrict resource-creation roles by resource type and provider-supported naming/tag conditions.
- Separate roles that bind workload access from roles that create buckets/DBs.
- Give status-reading roles zero mutation rights.
- Keep organization policies and IAM role definitions in separate admin workflows.
- Keep session durations short, with trust policies limited to verified workload identities.
- Include session metadata/correlation IDs in provider logs where supported.

### Example permission set

~~~text
storage-provisioner:
  allow:
    - create bucket in mapped staging account
    - configure encryption and versioning
    - block public access
    - read status of operation target
  deny or exclude:
    - list all organization secrets
    - change organization policy
    - create arbitrary IAM role
    - delete unrelated buckets
    - assume arbitrary provider role
~~~

This is a logical description, not a ready-to-deploy cloud policy document. Translate it into provider IAM statements while evaluating resource-level support and explicit denies or organization guardrails.

### Watch pass/attach role permissions

A role allowed to create compute and attach roles to instances/pods can indirectly escalate above its own privileges. Restrict `iam:PassRole` or service-account attachment to an allowlist of valid runtime roles. Never let adapters create roles or attach arbitrary admin roles to resources.

## 16. Database adapter: provisioning does not equal reading data

A database provisioner needs to create instances/schemas, configure backups, private networking, encryption, monitoring, and optionally bootstrap database users or workload bindings. It rarely needs to query application tables or read every password.

### Separating permissions

| Permission domain | Example permissions | Appropriate principal |
|---|---|---|
| Instance lifecycle | Create/modify instance | DB provisioner |
| Backup configuration | Set retention/schedule | DB provisioner per profile |
| Network binding | Attach private subnet/endpoint | DB/network adapters per workflow |
| Database/schema bootstrap | Create limited schema/role | Dedicated bootstrap adapter |
| Runtime data access | Read/write schema | Application workload |
| Secret resolution | Fetch credentials at runtime | Workload identity / secret broker |
| Data inspection | Query rows/snapshots | Data operator with separate approval |
| Delete/restore | Destructive lifecycle/recovery | DB lifecycle/recovery role |

### Short-lived bootstrap identities

When creating initial schemas/users, use a bootstrap identity scoped strictly to the newly created database and revoke/rotate it immediately afterward. Runtime app identities receive permissions limited to needed schemas. Provisioners should not hold long-lived app passwords.

### Restores and snapshots carry different risks than creates

Restoring from a snapshot can overwrite live data or leak data across environments. Require dedicated restore permissions and verify source snapshot classification, destination tenant/region, retention, and approval. Never treat restore as a harmless variant of create.

## 17. Network adapter: data-path changes require tight scopes

Network adapters create private endpoints, subnet attachments, security-group/firewall rules, DNS records, or routes. Overbroad network rights can expose entire workloads.

| Operation | Scope constraint | Guardrail |
|---|---|---|
| Private endpoint | Approved service/resource pair | Private DNS, approved targets |
| Security group rule | Exact source/destination/port | Deny broad public CIDRs when policy forbids |
| Ingress route | Namespace, gateway class, hostname | TLS, ownership, domain policy |
| Egress rule | Assigned workload/namespace | Egress allowlist |
| DNS record | Delegated zone/hostname | Domain ownership, allowed record types |
| Subnet allocation | Managed account/region/pool | CIDR overlap, capacity |
| Global routing | Shared network | Platform/network admin approval |

### Never accept raw policy documents from callers

A request to `allow all ingress from 0.0.0.0/0` may pass JSON schema validation yet violate security guardrails. Adapters should accept high-level intent (private endpoint, service-to-service access) and generate rules from vetted profiles. If custom rules are supported, enforce dedicated capabilities and policies.

### Network changes must check both source and destination

A service owner may manage their own service's ingress without having permission to open firewalls on a shared database or alter global routes. Verify ownership at both ends of a connection, not only the caller's service.

## 18. Secret adapter: creating bindings differs from reading secret values

Secret systems hold credentials capable of accessing production. An adapter able to read all secrets becomes catastrophic if compromised.

### Separating permissions

- `secret.metadata.read`: inspect path/version/owner metadata.
- `secret.reference.create`: create references/bindings for verified workloads.
- `secret.value.read`: resolve values in runtime contexts.
- `secret.rotate`: rotate versions/credentials per workflow.
- `secret.delete`: delete/retire secrets under retention controls.
- `secret.policy.update`: modify ACLs/rotation policies—highly sensitive.

### Preferred pattern

The platform persists `secretRef` and access bindings. Runtime workloads use their own identity to resolve secrets when needed. Portal and catalog receive only permitted metadata/references. Binding adapters never dump secret values into operation outputs or logs.

### Rotation

Credential rotation may require consumer coordination, overlapping versions, and verification. Rotation adapters need rights to write new versions and update scoped bindings without necessarily exporting arbitrary secrets. If bootstrapping is needed, use temporary secret access and revoke post-workflow.

## 19. Catalog and observer adapters: bounded read/write rights

The catalog supplies discovery and ownership metadata, yet adapters updating the catalog must not edit arbitrary fields.

### Separating metadata field ownership

| Field class | Who may write? | Example |
|---|---|---|
| Service ownership | Ownership workflow/controller | Owner team, lifecycle owner |
| Desired capability | Request/template pipeline | Requested profile |
| Provider reference | Corresponding adapter | Cloud resource ID, cluster object ref |
| Observed status | Observer/controller | `Ready`, `Degraded`, `lastObservedAt` |
| Approval evidence | Approval service | `approvalRef`, reviewer |
| Security policy status | Policy engine / reporting integration | Policy evaluation outcome |
| User documentation | Service owner / docs workflow | Runbook URL, description |

A database adapter may write the provider reference and observed DB status for its operation, yet must never alter `ownerTeam` or mark `approved=true`. Catalog APIs need field-level authorization or dedicated write endpoints.

### Observer read scope

Observers may need list/get metadata for reconciliation, without needing delete rights or secret values. If a provider only offers account-wide list APIs, partition accounts/roles and filter sensitive fields in the service layer while documenting that backend list scope remains broad.

## 20. Credential broker and operation-bound grants

The broker must never issue credentials merely because an adapter asks for a valid role name. It must verify the worker, operation, and delegation grant.

### Issuance conditions

1. Adapter workload identity is authenticated.
2. Adapter is authorized for that capability and tenant.
3. Operation exists, is `Eligible`/`Claimed`, and matches expected generation.
4. Target resolves from trusted inventory/operation store.
5. Plan action set falls inside the execution profile.
6. Approvals and guardrails pass if required by policy.
7. Delegation grant is active, unrevoked, and matches actor and audience.
8. State/resource preconditions remain valid.
9. Credential profile is chosen server-side.
10. TTL and scope comply with policy.

~~~text
issue(operationRef, adapterIdentity):
    op = operationStore.loadTrusted(operationRef)
    verifyWorkloadIdentity(adapterIdentity)
    require(adapterIdentity.supports(op.adapterRef, op.capabilityRef))
    require(adapterIdentity.tenantScope.contains(op.tenantRef))
    require(op.state in ["Eligible", "Claimed"])
    require(grantStore.validFor(op, adapterIdentity))
    require(policy.revalidate(op))
    profile = serverMapping.resolve(op.capabilityRef, op.environmentRef)
    require(profile.allowedActions.covers(op.plan.actions))
    return providerSTS.issue(profile.role, profile.scope, profile.ttl)
~~~

Illustrative pseudocode. The broker must audit issuance events and never return credentials in client responses or queues. Where providers cannot scope sessions tightly enough, enforce account/project/namespace isolation or separate adapter pools.

### Never fall back when the broker fails

If the broker or policy engine is unavailable, provisioning/destructive operations must never fall back to a global admin key. Hold operations in `WaitingForCredentials`/`Blocked`, return an actionable reason code, and retry safely.

## 21. Adapter-to-adapter calls: never pass broad rights across service hops

One operation may invoke a database adapter, network adapter, and secret binder in sequence. Never allow the DB adapter to call any other adapter directly using a shared admin token.

### Controlled communication

- The orchestrator creates sub-operations or dependency steps with distinct IDs.
- Each adapter receives its own operation ref and required scope.
- Service-to-service authentication identifies the acting caller.
- Parent operations link child operations; each child's action/resource scope is a permitted subset.
- Adapters cannot modify parent intent/approvals or spawn privileged child operations unilaterally.
- Child operations maintain separate state, idempotency, and audits; overall readiness reconciles across children.

~~~mermaid
flowchart TD
    P["Parent operation: provision private DB"] --> N["Network sub-operation"]
    P --> D["Database sub-operation"]
    P --> S["Secret binding sub-operation"]
    N --> NG["Network-scoped grant"]
    D --> DG["DB-scoped grant"]
    S --> SG["Secret-reference grant"]
    NG --> NA["Network adapter"]
    DG --> DA["Database adapter"]
    SG --> SA["Secret adapter"]
    NA --> V["Orchestrator verifies all conditions"]
    DA --> V
    SA --> V
~~~

If the network step fails, the orchestrator must not let the database adapter leave public connectivity enabled outside the plan. Compensation or retries must respect the dependency graph and each child operation's distinct authorization.

## 22. When a provider lacks the fine-grained permissions you want

Least privilege is the design goal; in reality, provider IAM may lack resource-level conditions or bundle unrelated API actions into one role.

### Compensating layers

1. **Account/project/subscription isolation:** separate environments or tenants so broader roles stay inside smaller accounts.
2. **Namespace/workspace partitioning:** separate IaC state, cluster namespaces, secret paths, and queue topics.
3. **Dedicated adapter pools:** specialized workers with isolated networks and credentials.
4. **Broker enforcement:** issue credentials only after verifying operation, grant, and plan.
5. **Admission/provider policies:** org policies, Kubernetes admission, resource policies, deletion protection.
6. **Input allowlists:** permit only vetted profiles and parameters.
7. **Short TTLs:** limit credential exposure windows.
8. **Monitoring/reconciliation:** detect out-of-operation API calls and drift.

### State residual risk explicitly

If a role can delete any bucket in an account, control-plane checks at the broker do not eliminate risk if the worker itself is compromised. Account isolation or provider-side restrictions contain backend blast radius. Document this limitation in threat models and risk acceptances—never slap a “least privilege” label onto a role purely because of its name.

## 23. Threat model: how can excess adapter privileges be exploited?

Threat models must cover both accidental bugs and active attackers. An adapter may be misinvoked, receive a forged operation, run compromised dependencies, or have mapping bugs issuing credentials broader than the target.

| Risk | Scenario | Control |
|---|---|---|
| **Shared identity** | Adapter reads another adapter's credentials | Workload/process isolation, per-actor broker |
| **Arbitrary commands** | Caller sends shell, Terraform flags, or K8s manifests | Capability contracts, input allowlists |
| **Target substitution** | Swapping account, workspace, namespace, or resource ID | Trusted target resolution, immutable operations |
| **Role injection** | Request chooses provider role/admin account | Server-side execution profile mapping |
| **Privilege escalation** | Adapter creates/attaches broad IAM role | Separate IAM admin, pass/attach allowlists |
| **State disclosure** | Runner reads another team's state | Workspace/backend ACLs |
| **Secret exfiltration** | Adapter writes secrets into outputs/logs | Secret references, redaction, egress controls |
| **Cross-adapter access** | Network adapter reads DB credentials | Separate identities and secret mounts |
| **Cross-tenant execution** | Worker pool claims another tenant's operation | Tenant-scoped claims and broker policies |
| **Queue replay** | Old job resent after cancellation | Generations, state machine, idempotency |
| **Plan substitution** | Applying a different plan than approved | Digest, module/version lock, target binding |
| **Overbroad list** | Observer lists all resources and leaks metadata | Account partitioning, scoped reads, response filtering |
| **Unsafe cleanup** | Cleanup worker deletes shared dependency | Dependency graph, owner/retention checks |
| **Credential persistence** | Runner retains tokens post-job | Short TTL, sandbox cleanup, no shared home dirs |
| **Provider permission drift** | Wildcard permissions added outside review | Effective-permission scans and alerts |
| **Adapter supply chain** | Compromised plugin/library abuses credentials | Signed artifacts, pinned versions, isolated runtime |

### Questions to answer before shipping an adapter

- If the adapter is compromised, what can it do beyond its capability?
- Can credentials be extracted from environment variables, metadata endpoints, filesystems, or process memory?
- Can the adapter call the provider directly bypassing the operation store or broker?
- Can it modify owners, approvals, catalog status, or grants?
- Can it access another tenant's state or secrets?
- Does its role allow passing or attaching a stronger runtime identity?
- Do provider logs link API calls back to an operation ID?

**Never test only whether the adapter returns the right error.** Verify effective identity permissions and actual provider-observed side effects.

## 24. Testing adapters: negative cases and provider side effects

Every adapter needs contract tests and end-to-end operation tests. Use fake providers or sandbox accounts—never test destructive rights in production.

| Case | Adapter | Test | Expected result |
|---|---|---|---|
| T01 | Database | DB worker creates resource in another tenant | Broker/adapter denies, zero provider calls |
| T02 | Database | Provisioner attempts to query application rows | Permission denied |
| T03 | Database | Delete request missing destructive grant | Delete never called |
| T04 | Network | Request opens public ingress against profile | Policy denial |
| T05 | Network | Rule targets shared subnet outside ownership | Target denied |
| T06 | Kubernetes | App adapter creates `ClusterRoleBinding` | RBAC/admission denial |
| T07 | Kubernetes | Controller reads Secret in another namespace | RBAC denial |
| T08 | Terraform | Caller passes arbitrary state path | Adapter ignores input or rejects |
| T09 | Terraform | Apply digest mismatches approval | Blocked prior to provider apply |
| T10 | Terraform | Runner reads another team's workspace | Backend ACL denies |
| T11 | Secret | Binder tries to resolve secret value | Denied when holding reference permission only |
| T12 | Secret | Output/log contains raw secret | Redaction test fails build |
| T13 | Catalog | Adapter modifies `owner`/`approvedBy` | Field-level authorization denies |
| T14 | Observer | Adapter with list rights calls delete | Provider denies |
| T15 | Cleanup | Target has active shared consumers/legal hold | Not deleted |
| T16 | Broker | Broker unavailable | Zero fallback to global admin |
| T17 | Any adapter | Role/target supplied in request body | Only server-side mapping used |
| T18 | Any adapter | Duplicate queue delivery | Side effects not repeated |
| T19 | Any adapter | Credential expires mid-job | Reconcile rather than blindly retrying |
| T20 | Any adapter | Adapter A calls adapter B using A's identity | Service authorization denies |
| T21 | Any adapter | Worker identity revoked post-claim | Halts at checkpoint / denies new grants |
| T22 | Any adapter | Wildcard permission added to provider role | Effective-permission regression test fails |

### Critical assertions

A passing test suite must prove:

1. Callers lacking permissions create zero `Eligible` operations.
2. Brokers issue zero out-of-scope credentials.
3. Adapters make zero API calls outside the allowed action set.
4. Provider spies/sandboxes observe zero unauthorized side effects.
5. Audits record actor, operation, target, and decision.
6. Raw secrets/tokens never appear in logs, outputs, or queues.
7. Duplicates, replays, and worker restarts never duplicate resources.

HTTP 403 is only one signal, not complete proof. If an adapter called the provider before returning 403, the test must fail.

## 25. Reviewing effective permissions and catching privilege creep

A role document that looks narrow may still yield broad effective permissions via group memberships, inherited policies, wildcard actions, resource policies, trust relationships, pass-role permissions, or misconfigured permission boundaries.

### Periodic effective-permission reviews

- Inventory identities/roles for every adapter and job class.
- Aggregate identity policies, resource policies, inherited/group policies, and trust policies.
- Determine actually required actions from provider API traces and adapter contracts.
- Compare allowed actions/resources against the capability matrix.
- Inspect assume/pass/attach role rights and state/secret read rights.
- Flag unused permissions, wildcards, and overly broad resource scopes.
- Verify role session TTLs and trust principals.
- Audit provider-side organization policies, admission policies, and deny rules.
- Record review evidence, owners, exceptions, expiration dates, and approvers.

### Four layers to inspect

| Layer | Example | Question |
|---|---|---|
| Identity policy | Role allowing API actions | Are there action or resource wildcards? |
| Trust policy | Who may assume the role | Are principal, issuer, or audience too broad? |
| Resource policy | Bucket/secret/queue policy | Is the resource open to other principals? |
| Delegation path | `PassRole`, impersonation, token exchange | Can the adapter obtain stronger rights? |

### Provider traces inform tuning, yet do not build safe policies automatically

Observing API calls in sandbox/staging shows which actions an adapter used. Never blindly allow every observed call: a buggy path or incomplete test might trigger unnecessary APIs. Combine traces with contracts, threat models, negative tests, and provider documentation.

### Privilege creep

Roles expand over time through new capabilities, hotfixes, and exceptions. Every exception needs an owner, justification, scope, TTL/review date, and removal condition. Never let temporary permissions turn permanent because no one remembers to revoke them.

## 26. Lifecycle of adapter identities and roles

Least privilege does not end at role creation. Identities need owners, versioning, rotation, reviews, and decommissioning.

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Reviewed: Capability and threat model
    Reviewed --> Active: Test effective permissions
    Active --> Restricted: Risk or drift detected
    Restricted --> Active: Remediation verified
    Active --> Rotating: Credential/issuer change
    Rotating --> Active: New identity validated
    Active --> Retiring: Adapter/capability deprecated
    Retiring --> Revoked: Jobs drained and resources migrated
    Revoked --> [*]
~~~

### Governance attributes to maintain

| Attribute | Purpose |
|---|---|
| Identity owner/team | Who is accountable for the role |
| Adapter/capability mapping | Which workload the role serves |
| Environment/tenant scope | Resource boundaries |
| Policy version | Reviewed permission ruleset |
| Created/last-used timestamps | Detect abandoned identities |
| Credential TTL/rotation | Limit leak exposure |
| Review date/exception expiry | Prevent lingering excess privileges |
| Break-glass path | Controlled recovery |
| Decommission procedure | Revoke without breaking operability |

### Never delete an identity while operations are in flight

Before revoking/decommissioning, inspect pending jobs, active leases, state access, resource ownership, and recovery paths. Stop accepting new operations, drain queues, finish or transfer owned jobs, rotate to the new identity, verify backend access, and only then revoke the old identity.

## 27. Break-glass and recovery must not reuse everyday roles

Sometimes an adapter cannot complete recovery under normal permissions—for instance, a locked state backend or partially created resource. Break-glass must stay separate from daily provisioner identities.

An emergency grant should specify:

- Incident/ticket reference and exact justification.
- Authenticated operator principal with step-up auth if needed.
- Target state/resource and explicit allowed actions.
- Independent approval/dual control per risk tier.
- Short TTL and alerts on use.
- Audit logging of every command, credential session, and provider outcome.
- Post-incident review, grant revocation, and state reconciliation.

### Example

~~~yaml
apiVersion: platform.example.org/v1
kind: AdapterRecoveryGrant
metadata:
  grantId: recovery://INC-271/terraform-state
spec:
  adapterRef: adapter://terraform-recovery
  incidentRef: incident://INC-271
  targetRef: workspace://billing/invoice-api/staging
  allowedActions:
    - state.inspect
    - state.unlock
    - operation.reconcile
  requestedBy: user://org/oncall-12
  approvedBy: user://org/incident-manager-3
  expiresAt: "2026-12-01T18:30:00Z"
status:
  phase: Approved
~~~

This is an example contract. Principals and approvals must be verified by trusted systems, never taken from requester-submitted YAML. State-unlock rights never automatically permit destroying databases.

## 28. End-to-end scenario: provisioning a database across multiple adapters

A developer requests a private database for `invoice-api/staging`. The workflow invokes the network adapter to create a private endpoint, database adapter to provision the instance, secret binder to attach runtime bindings, observer to verify readiness, and catalog adapter to update inventory.

### Step-by-step permissions

| Step | Adapter identity | Least privilege for purpose |
|---|---|---|
| Resolve target | Control-plane lookup | Read ownership/capability metadata |
| Plan network | Network planner | Read network metadata and preview rules |
| Create endpoint | Network provisioner | Create endpoint in mapped subnet/region |
| Plan database | DB planner | Read provider metadata, estimate, and plan |
| Create database | DB provisioner | Create instance per profile |
| Configure backup | DB lifecycle adapter | Set backup/retention profile |
| Bind workload | Secret/access binder | Create access binding for verified workload |
| Verify | Observer | Read status, encryption, private connectivity |
| Update catalog | Catalog writer | Write `providerRef` and observed conditions for op |

No adapter needs global admin or rights to query application data. The network adapter never touches database passwords; the DB adapter cannot modify global routes; the catalog writer has no cloud delete rights.

### Handling partial failure

Suppose database creation succeeds while the network endpoint fails. The orchestrator moves the operation to `RecoveryRequired`/`WaitingDependency`. It never grants extra public-network permissions “just to make it pass.” The network step can retry after fixing quota/config; if rolling back the database is necessary, destructive policies and owners still govern it.

### Ready outcome

Only when the observer confirms private DB, encryption, backups, network binding, and workload access bindings per contract does the catalog mark the resource Ready. HTTP 202 or provider create success alone is insufficient.

## 29. Measuring adapter privilege quality and developer experience

| Metric | Meaning | Action |
|---|---|---|
| **Effective permission width** | Actions/resources a role can actually touch | Narrow wildcards and account scopes |
| **Unused permission ratio** | Granted permissions never observed in a cycle | Review before revoking; check hidden recovery paths |
| **Cross-adapter access attempts** | Adapters trying to reach other adapters' capabilities/secrets | Strengthen isolation |
| **Broker denial rate by reason** | Denials due to role, scope, grant, policy, or TTL | Fix mappings or keep valid guardrails |
| **Credential TTL distribution** | Lifetimes of provider credentials | Reduce long-lived sessions |
| **Role drift findings** | Actual policies diverging from reviewed baselines | Remediate and audit |
| **Privilege exception age** | Age of active exceptions | Revoke or re-approve |
| **Provider side effects outside operations** | API calls unlinked to valid operations | Investigate security incident |
| **Adapter failure/recovery time** | Time to handle failures and partial ops | Improve idempotency and runbooks |
| **Ready verification latency** | From apply until observed Ready | Optimize observers and adapters |
| **Authorized self-service completion** | Share of valid requests finishing paved roads | Remove unnecessary friction |
| **Permission-related support tickets** | Tickets due to missing or wrong adapter rights | Improve contracts and docs |
| **Developer time to provision** | From request until usable resource | Optimize workflows and dependencies |

### Interpreting metrics carefully

A low unused-permission ratio does not automatically prove a role is safe: a rarely used permission like delete or `PassRole` can still be high risk. Effective permission width and action/resource risk reviews matter more than a single aggregate percentage.

Rising broker denials can be a healthy sign if blocking out-of-scope calls; analyze reason codes and false positives. Never widen roles merely to lower retry counts.

## 30. Acceptance checklist: adapters hold only the permissions needed for their work

- [ ] Every adapter has a documented owner, capability mapping, and trust boundary.
- [ ] Permission matrices separate read, plan, create, update, bind, rotate, delete, state, and recovery.
- [ ] Principal, adapter, operation, resource, tenant, environment, and context are explicitly modeled.
- [ ] No shared admin identity is used as the default across all adapters.
- [ ] Shared processes cannot read another adapter's credentials; workloads are split if isolation cannot be assured.
- [ ] Adapters reject client-supplied raw shell commands, Terraform flags, manifests, provider roles, or accounts.
- [ ] Capability contracts allowlist inputs, actions, and outputs; targets resolve server-side.
- [ ] Credential broker verifies worker identity, operation, grant, plan, target, policy, and TTL.
- [ ] Execution profiles resolve from server-side mappings by capability/environment/tenant.
- [ ] Broker outages fail closed, never falling back to global admin.
- [ ] Terraform state/workspaces, plan artifacts, provider roles, and destroy rights are reviewed separately.
- [ ] Kubernetes RBAC bounds resource kinds, verbs, and namespaces; avoids `cluster-admin` and excess secret access.
- [ ] Cloud IAM audits trust policies, resource conditions, pass/attach roles, and effective permissions.
- [ ] Database provisioners do not automatically hold rights to query app data or read all passwords.
- [ ] Network adapters reject arbitrary raw firewall policies and verify source/destination ownership.
- [ ] Secret binders favor references/access bindings; separate metadata, values, rotation, and deletion.
- [ ] Catalog adapters write only fields belonging to their operation and authority.
- [ ] Observers hold scoped read-only rights with zero mutation privileges.
- [ ] Adapter-to-adapter calls use service authentication and bounded child operations/grants.
- [ ] Shared resources verify target owners, consumers, and dependency graphs.
- [ ] Providers lacking resource-level scoping are compensated via account/project/namespace isolation.
- [ ] Roles carry owners, review dates, rotation, exception expirations, and decommission procedures.
- [ ] Pending operations drain/reconcile before revoking old identities.
- [ ] Break-glass/recovery roles stay separate from normal adapter identities with incidents, approvals, TTLs, and audits.
- [ ] Tests verify wrong tenant, arbitrary target, role injection, state access, secret leakage, and replay.
- [ ] Tests assert zero provider side effects when authorization/broker/plan fails.
- [ ] Effective permissions are periodically reviewed against adapter contracts.
- [ ] Provider API traces, IAM policies, and role trusts are audited for privilege creep.
- [ ] Audits link requester, operation, adapter identity, credential session, provider actions, and observed outcomes.
- [ ] Metrics track effective permissions, role drift, credential TTLs, exceptions, and developer experience.

### Conclusion

**Granting least privilege per adapter and workload type** lets an Internal Developer Platform deliver self-service without turning a worker or plugin into a system-wide admin account. Permissions must bind to capability, operation, target, tenant/environment, and time; reading, planning, applying, verifying, granting access, deleting, and recovering must be separated according to real risk.

A resilient design combines a **permission matrix, input-constraining adapter contracts, dedicated workload identities, server-side role mappings, a credential broker, operation-bound grants, provider-side isolation, effective-permission reviews, negative tests, and full auditing**. When each adapter can perform only its assigned class of work and cannot reach another adapter's privileges, the platform shrinks blast radius while keeping paved roads fast, clear, and operable.
