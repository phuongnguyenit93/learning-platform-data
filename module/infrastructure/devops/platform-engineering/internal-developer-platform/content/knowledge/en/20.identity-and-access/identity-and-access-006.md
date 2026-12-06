# Designing Delegation to Prevent the Platform from Using High Privileges for Unauthorized Users

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is an internal product helping developers self-create services, provision resources, and deploy via the service catalog, templates, self-service APIs, and paved roads. The platform routinely holds high technical privileges across cloud, Kubernetes, secret stores, and CI/CD; therefore, it must strictly constrain how those privileges are exercised on behalf of verified, authorized requests.

## 1. The problem: the platform holds high privileges while the requester lacks equivalent rights

A developer on the **billing** team opens the portal and requests a database for `invoice-api/staging`. The developer only has permission to request database capabilities within their service/team scope. They have no direct access to the cloud account, cannot create IAM roles, and cannot manage another team's databases.

To enable self-service, the platform backend runs workers with a cloud role capable of creating databases, configuring backups, networking, and encryption. The worker picks up the operation and calls provider APIs. This is normal design: users should not hold raw cloud credentials to accomplish routine infrastructure tasks.

Risk emerges if the platform checks only that the user is signed in and then uses its powerful cloud roles to obey any request. The platform becomes an **overprivileged deputy**; a low-privilege caller can trick it into performing actions that caller is forbidden from performing.

For example, an attacker sends:

~~~http
POST /v1/provision
Authorization: Bearer <valid-platform-api-token>

{
  "serviceRef": "service://billing/invoice-api",
  "targetAccount": "finance-production",
  "providerRole": "organization-admin",
  "action": "create-and-grant-owner",
  "owner": "attacker-controlled-workload"
}
~~~

If the backend trusts these client-supplied fields, it exercises platform privileges to cross boundaries the user could never cross directly.

**Safe delegation** must prove who authorized whom, for which action, on which resource, within what scope and duration, under which constraints, and exactly how far the platform may exercise its technical privileges.

### Learning objectives

After this lesson, learners will be able to:

1. Explain *confused deputy* and *ambient authority* vulnerabilities in self-service platforms.
2. Distinguish impersonation, delegation, service identity, and on-behalf-of access.
3. Design an authority chain linking requester, owner/approver, platform service, worker, and provider identity.
4. Construct delegation grants specifying subject, actor, action, resource, audience, purpose, constraints, TTL, and provenance.
5. Ensure delegated privileges never exceed what the grantor can delegate and policy permits.
6. Bound delegation chains and prevent replays, privilege amplification, and confused-deputy calls.
7. Apply OAuth token exchange and workload federation appropriately without forwarding wrong-audience tokens.
8. Manage revocation, rotation, auditing, and testing of paths that could cause platform overreach.

## 2. Confused deputy: the platform becomes a tool for privilege bypass

**Confused deputy** occurs when a legitimately privileged component is tricked by a lower-privileged caller into exercising its authority for an unauthorized purpose. The deputy may authenticate the caller properly, yet confuse **its own permissions** with **the permissions delegated on the caller's behalf**.

In an IDP:

- A developer is permitted to create services in the billing namespace.
- A platform worker holds cloud permissions to create resources across multiple accounts.
- The requester passes an out-of-scope target or alters metadata.
- The worker executes using the platform's cloud credentials.
- The provider sees the platform's role and accepts the call, even though the requester had no rights on that target.

The danger is that the cloud API is acting completely normally by accepting the worker's credential. The flaw lies in the **delegation decision before the credential was used**.

| Variant | Example | Consequence |
|---|---|---|
| **Target confusion** | User supplies arbitrary account/resource ID | Broadly privileged worker mutates another team's resource |
| **Identity confusion** | Body sets `requestedBy=admin` | Audits and policies attribute the wrong principal |
| **Scope confusion** | Staging permissions interpreted as production rights | Cross-environment escalation |
| **Purpose confusion** | Backup credentials used to delete resources | Misuse beyond granted purpose |
| **Tenant confusion** | Colliding group/owner names across tenants | Cross-tenant access |
| **Approval confusion** | Boolean `approved=true` treated as real approval | Bypasses reviewer authority |
| **Delegation confusion** | Worker receives delegation and widens its own scope | Privilege amplification |
| **Execution confusion** | Worker treats any queue message as a valid command | Queue injection/replay |

AuthN proves only who a principal is per a trust source. It never automatically grants access to the platform's cloud roles. A valid user can submit an out-of-scope request; a valid CI workflow can run from a branch barred from production deploys. **An authenticated caller can still request an unauthorized action.**

## 3. Ambient authority: standing environmental privileges invite misuse

**Ambient authority** is authority a component can exercise simply because it runs in a given environment or holds standing credentials, without requiring an explicit grant bound to the current request.

Examples:

- A worker pod carries a namespace-level cloud admin role.
- Every queued job executes under the same powerful service account.
- A Terraform runner can read every state file and assume every provider role.
- An internal API exposes `/execute-anything` because “only internal services can reach it.”
- A plugin/template can read the entire secret store even though it needs a single secret reference.

Ambient authority makes code convenient to write, yet makes it impossible to prove **why a specific operation was permitted**. If a bug passes the wrong target to a worker, standing broad privileges are ready to execute the side effect immediately.

### Reducing ambient authority

1. Never attach default global admin credentials to workers.
2. Workers claim only capabilities and tenants their identity is authorized to handle.
3. Every operation requires an explicit grant/decision naming target and actions.
4. Credential brokers issue short-lived credentials only once preconditions pass.
5. Never let workers accept provider accounts, roles, or resources from client input.
6. Separate state/secret read rights from apply/destroy rights wherever possible.
7. Partition accounts/projects/namespaces to cap blast radius.
8. Retain provider-side guardrails as defense in depth.

**A valid service identity is not a blank license to perform any operation.** It only proves which component the worker is; authorization must still evaluate the operation.

## 4. Subject modeling: subject, actor, grantor, and beneficiary

A delegated operation typically involves several principals. Storing only a single `actor` field prevents audits from explaining accountability accurately.

| Term | Meaning | IDP example |
|---|---|---|
| **Subject** | Identity on whose behalf access or action is evaluated | Developer An or CI workflow |
| **Actor** | Component performing the current request/hop | Platform API, worker, or broker |
| **Grantor** | Entity holding authority to issue delegation | Service owner, resource owner, or policy authority |
| **Beneficiary** | Service/workload or team receiving the change's benefit | `invoice-api` |
| **Requester** | Principal initiating the business request | `user-73` |
| **Approver** | Person/authority approving the operation if required by policy | Data owner |
| **Executor** | Worker actually executing the task | `db-provisioner` |
| **Provider principal** | Identity/role observed by the provider | Cloud STS role session |
| **Runtime principal** | Identity of the provisioned application | `invoice-api/prod` workload |

In a human request, the subject/requester may be `user-73`; the initial API actor may be the browser/BFF or CLI; the grantor may be the service owner or policy authority; the executor is the worker; the provider principal is the cloud role session; and the beneficiary/runtime principal is `invoice-api`.

In CI, the subject may be the pipeline's workload principal; the commit author and PR reviewer are related accountability metadata rather than automatic replacements for CI identity.

### Never collapse actor and subject

When a worker calls a cloud API, provider audit logs see the worker's role. Never log that `user-73` directly called the cloud if they never held that credential. Conversely, never drop `user-73` and log only the worker. **Record both actor and subject, along with the delegation/operation chain linking them.**

## 5. Delegation differs from impersonation and service identity

| Model | What happens | Risks / conditions |
|---|---|---|
| **Impersonation** | Component acts as if it were the user | Requires tightly restricted impersonate rights; audit must log true actor |
| **Delegation** | A principal permits an actor to perform bounded actions on its behalf or benefit | Scope, purpose, duration, and revocation must be explicit |
| **Service identity** | Component proves its own identity as a workload/service | Does not automatically carry user permissions |
| **On-behalf-of (OBO)** | Service exchanges/receives downstream tokens carrying user delegation semantics per supported protocol | Audience, scope, subject/actor chain, and consent must align |
| **Workload federation** | System exchanges a workload assertion for service/provider credentials | Proves the workload, not that a user authorized the operation |
| **Shared service account** | Multiple workloads share one principal/credential | Weak attribution, large blast radius, encourages ambient authority |

### Delegation is not “pretending to be the user”

Under delegation, a worker remains a worker. It never pretends to be the developer, uses no developer password, and does not write fake logs claiming `user-73 executed cloud delete`. It executes operations backed by evidence that requester, owner, and policy permitted them.

### When might impersonation appear?

Some admin tools or legacy systems provide impersonation for support troubleshooting. This is a special privilege, never a default way to provision infrastructure. Restrict who may be impersonated, scope, duration, notifications/audits, and prohibit self-escalation. Absent clear compatibility requirements, **prefer explicit delegation with a distinct actor**.

## 6. Authority chain: from request rights to technical execution rights

A solid authority chain answers:

1. Who is the requester, and which auth source proved the principal?
2. Is the requester permitted to propose this action on the service/resource?
3. Which owner or approver holds authority to grant/approve additional permissions?
4. Which policy confirms the action/capability is valid?
5. Which platform component is permitted to process the operation?
6. Which provider identity does the credential broker issue, and how is it constrained?
7. Which resource/workload receives permissions after provisioning?
8. Who verifies and persists the outcome?

~~~mermaid
flowchart TD
    U["Requester principal"] --> A["API: AuthN + resource AuthZ"]
    A --> O["Trusted operation intent"]
    O --> P["Policy: action, target, constraints"]
    P --> R["Owner / approver authority when required"]
    R --> G["Constrained delegation grant"]
    G --> W["Authorized worker service identity"]
    W --> B["Credential broker / STS"]
    B --> C["Scoped provider principal"]
    C --> I["Cloud / Kubernetes / managed API"]
    I --> V["Observed resource conditions"]
    V --> K["Catalog / runtime access binding"]
    A --> L["Audit chain"]
    R --> L
    W --> L
    B --> L
    V --> L
~~~

Some platforms combine policy and approval, or skip human approval for low-risk actions. Yet **never skip establishing authority** simply because backend services hold strong credentials.

### Two authorities to separate in the control plane

- **Requester authority:** permission to propose creating/modifying resources.
- **Platform actor authority:** permission to process a specific operation under the platform's assigned capabilities and tenants.

An internal right `worker.canProvisionDatabase` only states what job class a worker handles. It does not determine which requests are valid or which targets are permitted.

## 7. Delegation grants: contracts with explicit scope and constraints

Delegation should be represented as a verifiable grant or authorization record. There is no need to mint bearer tokens for every queued job; it is usually safer to persist grants in the operation store and pass only references.

### Essential fields

| Field | Meaning |
|---|---|
| `grantId` | Unique identifier preventing grant confusion |
| `grantorRef` | Who/which authority issued the grant |
| `subjectRef` | Requester/subject the operation rests on |
| `actorRef` | Authorized worker/service |
| `beneficiaryRef` | Service/workload receiving the change |
| `actionSet` | Specific permitted actions |
| `resourceScope` | Tenant, service, environment, resource |
| `audience` | Downstream API/provider/backend allowed to accept the grant |
| `purpose` | Business purpose of the delegation |
| `constraints` | Quota, data class, region, approval, plan digest |
| `notBefore` / `expiresAt` | Validity window |
| `maxUses` / `operationRef` | Replay/usage limits |
| `policyVersion` | Evaluated ruleset |
| `provenance` | Request, approval, identity evidence |
| `revocationRef` | Revocation source/status |

### Illustrative delegation grant example

~~~yaml
apiVersion: platform.example.org/v1
kind: DelegationGrant
metadata:
  grantId: grant://op-271/execution
spec:
  grantor:
    type: policy-authority
    ref: policy://platform/provisioning/v5
  subject:
    ref: user://org/u-73
  actor:
    ref: worker://platform/storage-provisioner
  beneficiary:
    ref: service://billing/invoice-api
  operationRef: operation://op-271
  audience:
    - credential-broker://cloud-staging
  actions:
    - storage.create
    - storage.configure-encryption
    - storage.block-public-access
  resourceScope:
    tenantRef: tenant://company
    environmentRef: environment://billing/invoice-api/staging
    capabilityRef: object-storage/private-standard
  constraints:
    planDigest: "sha256:illustrative-only"
    maxCost: "team-quota-policy"
    requirePrivateAccess: true
    allowPublicAccess: false
  purpose: provision-private-storage-for-invoice-api
  notBefore: "2026-12-01T08:10:00Z"
  expiresAt: "2026-12-01T08:25:00Z"
status:
  phase: Active
~~~

This is an **illustrative contract**, not a standard schema for any IAM provider. A grantor need not be a human user; authority may stem from a verified policy or owner authority. Quota/cost bounds must come from authoritative policy, never requester-supplied figures.

### Grants must never self-approve

An operation receives a worker grant once approvals finish. Never allow requesters to create grants with `phase: Active` or set `grantor` to security admin. States and evidence must come from trusted authorization/approval services.

## 8. The attenuation principle: delegated rights must narrow, never widen

**Attenuation** narrows authority at every delegation hop. If a service owner permits a worker to create a staging database for one service, the worker cannot turn around and delegate production database creation rights to another actor.

A safe delegation grant satisfies these invariants:

- Delegated actions are a subset of what the grantor may delegate.
- Resource scope never exceeds the grantor's authority.
- Audience includes only the downstream services/providers needed.
- TTL never exceeds policy or grantor limits.
- Purpose and constraints are never stripped when forwarded to another actor.
- Self-escalation via swapping roles or targets is prohibited.
- Delegation is non-transitive by default; further re-delegation must be explicitly allowed.
- Approvals and plan digests cannot be reused across operations.
- Revoked or expired grants yield zero new credentials.

### Example of narrowing authority

~~~text
Initial authority:
  organization policy:
    platform may provision approved storage capabilities
    in company-owned accounts, subject to service ownership.

  service owner:
    permits storage provisioning for invoice-api/staging.

  platform policy:
    permits private-standard storage, quota <= team allowance.

  operation plan:
    create one bucket, encryption enabled, public access blocked.

  worker grant:
    storage.create + storage.configure-encryption
    for this operation and target scope only.

  provider role:
    only the cloud APIs and account scope required
    to execute the approved plan.
~~~

If at any hop authority expands to `organization-admin` or arbitrary IAM edits, the chain is broken. **Workers must never grant themselves wider privileges** to force a request through.

### Technical permissions cannot always narrow down to individual objects

Some cloud providers enforce IAM only at account/project or resource-type granularity. In those cases, narrow blast radius through account/project separation, namespace isolation, dedicated roles, provider organization policies, operation-specific adapters, and control-plane target checks. Never claim object-level least privilege when the backend cannot enforce it.

## 9. Which rights may a grantor actually delegate?

Another pitfall is assuming a service owner can delegate any permission to anyone. **A grantor must hold authority to delegate that exact action and scope**, not merely permission to use the resource.

### Questions before issuing delegation

1. Does the grantor hold authority over this resource or capability?
2. Does policy permit the grantor to delegate this action?
3. Is separate consent from data, security, or platform owners required?
4. Is authority bounded by tenant, environment, data class, or region?
5. May the grantor delegate to this specific worker?
6. Is the worker permitted to receive this type of delegation?
7. Are non-transitivity, TTL, and revocation rules attached?
8. Is approval independent of the requester when required?

For example, team billing owns `invoice-api` and can request creating a bucket in its allocated account, yet cannot delegate rights to read org-wide secrets or modify global network policies. Resource owners and platform security keep distinct boundaries.

### Policy authority as grantor

For low-risk actions, organizations may define policies that automatically grant delegation when the requester holds the right role and guardrails pass—avoiding manual approval every time. Here the **policy engine serves as grantor**, while decisions still record provenance, version, scope, and audit logs.

### Never confuse approval rights with delegation rights

An approver confirms a specific plan, which does not give them authority to mint worker identities or alter cloud IAM. Grants issued post-approval derive from authorized policy and the credential broker.

## 10. Constrained delegation: what may an actor do on a subject's behalf?

Systems must avoid broad delegation such as `worker may act as any user`. Instead, enforce **constrained delegation** bound to:

- Subject/requester.
- Specific actor/worker or trusted workload class.
- Downstream audience.
- Action set.
- Target resource/tenant/environment.
- Purpose and operation ID.
- Plan digest or request revision.
- Time window and usage limits.
- Additional policy conditions.

| Actor | Subject | Permitted delegation | Forbidden |
|---|---|---|---|
| Storage provisioner | Billing requester | Create private bucket for `invoice-api/staging` | Create public bucket for another tenant |
| DB provisioner | Service owner | Create DB per approved capability and quota | Query DB data or delete another DB |
| GitOps controller | CI workload principal | Apply approved app revision to allowed namespace | Alter cluster IAM |
| Secret binding controller | Service workload | Create approved secret reference | Print secrets to logs or return to unauthorized users |
| Recovery worker | Incident operator | Recover state/resources within incident scope | Bypass retention or retain permanent global admin |

### Never use a bare boolean

A field like `isDelegated=true` reveals nothing about the subject, permitted actor, target, action, or expiration. Delegation must be a **verifiable authority relationship**, never a payload flag.

## 11. OAuth token exchange, OBO, and token forwarding

Some downstream systems need to know both **which user is the subject** and **which service is acting**. OAuth offers patterns for exchanging/passing authority, provided audiences and semantics are respected.

### Direct token forwarding: usually wrong

Suppose the browser holds an access token for the Platform API. Forwarding that exact token to a cloud provider or Secret API is invalid: audience, scope, and token purpose mismatch, and the token may leak into queues/logs or outlive intended sessions.

**Never forward tokens merely because you already have one.** Downstream APIs must receive tokens issued for their exact audience and scope.

### Token exchange

OAuth 2.0 Token Exchange (RFC 8693) defines a mechanism where a client sends a subject token—and optionally an actor token—to request a new token from the authorization server. Exact delegation semantics depend on policy, client registration, and resource servers; exchanging a token does not automatically prove a business request was approved.

- **Subject token:** token representing the subject per authorization server trust.
- **Actor token:** token identifying the actor performing the exchange.
- **Audience/resource:** where the new token will be used.
- **Scope:** permissions granted for the downstream resource.
- **Actor/subject claims:** claims telling the resource server who is represented and which service acts, per profile/implementation.

### OBO (On-Behalf-Of)

OBO is supported by some ecosystems for services calling downstream APIs under a user's delegated permissions. Not all IdPs/providers implement it identically, and not every provisioning workload should use OBO.

OBO fits when downstream systems truly enforce that user's data permissions—for example, reading a document the user is permitted to view. For asynchronous IaC provisioning, **dedicated worker service identities + operation delegation records** usually fit better because jobs run long, require approvals, require infrastructure IAM distinct from user rights, and need separate actor audits.

### Rules

1. Never forward ID tokens as API bearer tokens.
2. Never use access tokens with the wrong audience.
3. Never embed human refresh tokens inside jobs.
4. When using token exchange/OBO, constrain audience, scope, subject, actor, and TTL.
5. Resource servers must validate the new token and target authorization.
6. Never treat token exchange as approval or a substitute for action policy.
7. Audit both subject and actor; never pretend a service is the human user.

## 12. Workload identity federation and cloud role assumption

Workers must prove **their own identity** to the credential broker or STS. Workload federation exchanges assertions from trust domains like orchestrators/CI for provider credentials without baking long-lived keys into images.

~~~mermaid
sequenceDiagram
    participant W as Platform worker
    participant O as Operation store
    participant P as Authorization/policy
    participant B as Credential broker
    participant S as STS / identity provider
    participant C as Cloud API
    W->>O: Load and claim operation
    O-->>W: Trusted operation reference
    W->>P: Revalidate subject, actor, target, plan
    P-->>W: Delegation eligible
    W->>B: Request scoped execution grant
    B->>O: Verify operation, generation, approval
    B->>S: Exchange workload assertion / assume role
    S-->>B: Short-lived provider credential
    B-->>W: Credential or secure reference
    W->>C: Apply exact approved plan
    C-->>W: Result
    W->>O: Persist evidence and status
~~~

### Claims/attributes to leverage

- Issuer/audience of the workload assertion.
- Subject/workload identity, namespace, service account, runner pool.
- Repository/project/ref/environment for CI.
- Operation ID/generation and control-plane-verified capability.
- Broker-managed tenant/account/region mappings.
- Provider-supported TTL, allowed roles, and session attributes.

**A workload assertion proves which worker is calling**, not that a requester holds permissions. The broker must verify both workload trust and operation delegation.

### Limits of session tags/claims

Some providers support session tags or condition keys binding a role session to tenant/resource/action. Use only attributes the provider actually verifies and can enforce in policies. Do not assume every provider lets IAM enforce an operation ID condition natively; where unsupported, enforce at the broker/worker and bound blast radius via account/project isolation.

## 13. Credential broker design: never grant rights based solely on role names

The credential broker issues backend access. It must verify **which worker**, **which operation**, **which target**, **which grant**, and **which provider permissions are actually supported**.

### Responsibilities

1. Authenticate the worker's workload identity.
2. Confirm the operation is `Eligible` and validly claimed by that worker.
3. Load delegation grant and authorization evidence from trusted stores.
4. Verify target tenant, account, region, and environment.
5. Verify exact action set, plan digest, approval, and policy version.
6. Resolve the provider role by capability and environment from controlled server-side config.
7. Issue short-lived credentials or secure credential references.
8. Audit issuance, expiration, target, and executor.
9. Reject expired, revoked, replayed, wrong-audience, or wrong-worker grants.
10. Never let clients specify arbitrary role ARNs, accounts, or secrets.

### Pseudocode

~~~text
issueCredential(worker, operationId, expectedGeneration):
    verifyWorkerIdentity(worker)

    op = operationStore.load(operationId)
    require(op.phase == "Eligible" or op.phase == "Claimed")
    require(op.generation == expectedGeneration)
    require(worker.canExecute(op.capability, op.tenantRef))

    grant = delegationStore.load(op.delegationGrantRef)
    require(grant.activeAndNotExpired())
    require(grant.actorRef == worker.identity)
    require(grant.subjectRef == op.requesterRef)
    require(grant.operationRef == op.id)
    require(grant.targetScope.contains(op.targetRef))
    require(grant.actions.covers(op.plan.actions))
    require(grant.audience.contains("cloud-staging-api"))
    require(grant.planDigest == op.plan.digest)

    require(policy.revalidate(op))
    return sts.exchangeForConfiguredRole(
        worker, serverConfiguredRoleFor(op.capability, op.environment),
        boundedSessionPolicy(grant)
    )
~~~

Adapt pseudocode to your backend and provider. If the provider lacks session policies, the broker must pick matching role/account boundaries and maintain control-plane enforcement. **Never take roles or provider accounts from request bodies.**

### Verifiable least privilege

A role named `invoice-api-provisioner` can still be overly broad if it carries arbitrary `iam:PassRole` or `*:*` across the account. Audit **effective permissions**, trust policies, permission boundaries, session durations, and resource conditions—not role names.

## 14. Preventing delegation chains from expanding across multiple services

A request may traverse portal, API, orchestrator, worker, credential broker, and provider. No hop may automatically widen delegation.

### Chain principles

- Each actor authenticates independently from the previous hop.
- The chain preserves the subject/requester and operation reference.
- Each step only narrows actions, targets, audiences, lifetimes, and constraints.
- An actor may re-delegate only when policy explicitly allows it.
- Downstream services must never swap subject or grantor.
- Bound chain depth, actor types, and service-to-service trust.
- When a grant is revoked, handle child grants/credentials per defined semantics.
- Never treat an upstream hop's token as an unbounded pass for downstream hops.

~~~text
Initial authority:
  subject = user-73
  action  = resource.provision.request
  target  = invoice-api/staging

Policy grants:
  actor = platform-orchestrator
  action = operation.create-and-coordinate
  target = operation-271

Worker delegation:
  actor = storage-provisioner
  action = storage.create + configure-private
  target = invoice-api/staging/documents

Provider credential:
  role = configured-storage-staging-role
  scope = permitted account/actions for this capability
  ttl = short-lived
~~~

If a worker tries to delegate `iam.admin` onward to a plugin, that violates attenuation and must be blocked. **A longer chain never adds legitimacy**; every edge needs grantor authority, policy, and provenance.

## 15. Service ownership, resource ownership, and grant authority

A service owner may request changes to their service's own resources, yet does not automatically own every dependency their service consumes.

Example:

- Team billing owns `invoice-api`.
- Team `data-platform` owns a shared database.
- `invoice-api` has a read-only binding to that database.
- A billing developer wants to increase database capacity.

The request may be valid on the source service, yet the target database needs separate authority. The platform must never use its cloud rights to bypass the `data-platform` owner.

| Action | Required authority |
|---|---|
| Create service's own resource | Service owner/team entitlement + capability policy |
| Grant runtime access to shared DB | Source service permission + target data owner/policy |
| Delete data-bearing resource | Resource/data owner + retention + approval policy |
| Transfer service owner | Current owner authority + new owner acceptance |
| Modify shared network | Network/platform owner authority |
| Assign role to team | IAM/policy authority, not service owner alone |
| Mint provider credential | Credential broker policy, never requester |

### Never let catalog metadata self-grant authority

If a repo declares `owner: team-platform` and any developer can merge a PR changing it, that is a transfer proposal input—not live ownership authority. Owner transfers require verifying requester, source/target teams, acceptance, and audits.

### Resource-owner delegation

A data owner may delegate consumer read access on a specific schema to a workload for a bounded duration. That grant does not let developers read raw secrets or let workers delete the database. **Delegations must specify exact permission types and beneficiaries.**

## 16. Delegation for shared services, plugins, and templates

An IDP may extend through plugins, catalog processors, template engines, secret brokers, or provider adapters. A plugin granted read access across the entire catalog or secret store becomes a prime target for abuse.

| Component | Needed capability | Must not receive |
|---|---|---|
| Template renderer | Read published templates, create repos in allowed namespaces | Edit global role definitions |
| Catalog synchronizer | Write metadata belonging to its integration | Arbitrarily change owners or grant admin |
| Secret reference binder | Attach references per approved service bindings | Read all secret values |
| Network provisioner | Create rules matching approved capability/profile | Arbitrarily open public ingress |
| Database provisioner | Create DB/profile and backups within scope | Query application data |
| Notification worker | Send operation status to authorized recipients | Read raw plans/state/secrets |
| Cost estimator | Read necessary usage/pricing metadata | Alter budgets or apply resources |
| Policy reporter | Read scoped decision metadata | Override decisions or issue grants |

### Delegate by capability, never by a “trusted plugin” label

A signed, installed plugin does not earn blanket access to all data. The platform must declare its capabilities, target scopes, data access, network access, and grantors. Rights attach to tasks, never a `trustedPlugin=true` flag.

### Templates cannot self-grant rights

A template may request capability `managed-database/private-standard` or a workload access profile. It cannot mint admin rights for service owners, pick arbitrary cloud accounts, or grant access to shared resources without passing authorization and owner policies.

## 17. Acting on behalf of users against downstream data

Not all IDP tasks are cloud provisioning. The portal may call source control, artifact registries, docs, ticketing, or secret stores on a user's behalf.

### Distinguishing needs

- **User-context access:** downstream must enforce the user's own rights (e.g., portal reading a repo the user lacks access to).
- **Platform-service access:** downstream needs the platform to perform platform-owned tasks (e.g., catalog sync or notifications).
- **Delegated business operation:** user may ask the platform to act on platform-managed resources under explicit scope and policy.
- **Background execution:** jobs running independently of user sessions with persisted owner and authorization context.

User-context cases may use OAuth OBO/token exchange if downstream supports it and the user holds access. Background provisioning typically needs **operation grants + worker identities** rather than stuffing user refresh tokens into queues.

| Need | Suitable model | Key caution |
|---|---|---|
| View repo per personal rights | Supported delegated token/OBO | Correct token audience, scope, and consent |
| Create repo in team namespace | Platform service identity + request delegation | Verify team/namespace ownership |
| Sync catalog | Dedicated service identity | Scoped strictly to catalog integration reads/writes |
| Provision cloud resource | Worker identity + scoped provider grant | Exact operation, plan, target, TTL |
| Runtime app reading secret | Workload identity + secret access binding | Never pass raw secrets to portal |
| Send notification | Notification service identity | Pass only necessary notification metadata |

### Never default to using user refresh tokens as background credentials

Refresh tokens follow IdP lifetimes and semantics; persisting them in operation stores or queues increases exposure and ties operations to personal accounts. If background work truly requires user authority, use supported flows with explicit consent and revocation. If the task is platform-owned, use a dedicated, audited service principal.

## 18. Revoking delegation across every relevant layer

Revoking a grant in the authorization store does not automatically revoke already-issued credentials or undo side effects already performed.

### Events that may trigger revocation

- Requester deactivated or transferred teams.
- Service owner or resource owner changed.
- Approver lost rights or withdrew approval.
- Operation canceled or expired.
- Policy changed and no longer permits the action.
- Worker/service identity compromised.
- Provider credential or workload assertion leaked.
- Resource entered legal hold or higher data classification.

### Revocation propagation

1. Mark the delegation grant `Revoked` in the trusted store.
2. Stop issuing new credentials for the operation.
3. Block workers from claiming or continuing at the next checkpoint.
4. Revoke provider sessions/tokens where the provider supports it.
5. Where instant revocation is unsupported, rely on short TTLs and tight scopes.
6. Handle in-flight applies per recovery policy; never assume side effects can auto-rollback.
7. Revoke child grants where chains permit and dependencies exist.
8. Audit revocation timestamp, actor, reason, and affected operations.
9. Reconcile actual provider state to detect actions completed before revocation.

### Revoking does not mean deleting resources

When a user leaves a team, revoke their rights and review pending operations. Never automatically delete databases or services they previously created. Ownership transfers to the new team/owner via workflow.

### Decisions for in-flight operations

- **Unclaimed:** mark canceled/rejected; issue no credentials.
- **Claimed, no side effects yet:** stop at checkpoint and release lease.
- **Applying:** follow action/provider semantics; halt safely where possible and record partial state.
- **Applied, unverified:** observe/reconcile; do not blindly retry.
- **Completed:** keep audits; revoke future privileges without rewriting history.

## 19. Delegation TTL, replay, and idempotency

An unbounded grant can outlive the request, team, or resource context. A leaked bearer grant can be replayed against another audience if unbound.

### Time and usage constraints

- `notBefore` and `expiresAt`.
- Operation ID and generation.
- Specific downstream audience/backend.
- Exact target and action set.
- Plan digest or request revision.
- Worker identity/actor binding.
- Nonce or replay protection when required by tokens/protocols.
- `maxUses` / single-operation semantics where appropriate.
- Revocation state and credential TTL.
- Clock skew policy for token validation.

### Replays and duplicates

Queues typically deliver at-least-once. One operation may arrive multiple times. Workers need atomic claims/CAS, state transition guards, and idempotency. **An unexpired grant does not allow rerunning a completed job**; operation state and generation must still permit execution.

### Never reuse one grant across multiple resources

A grant to create a staging bucket cannot be reused to create additional buckets, switch accounts, or delete resources. To provision a batch of resources, pre-declare and approve the exact target set and actions with bounded counts and scopes.

## 20. Pre-apply check: is the grant still valid in the current context?

Before side effects, workers and brokers must recheck **delegation and underlying conditions**:

| Condition | Question |
|---|---|
| Subject | Is the requester or delegated principal still eligible under policy? |
| Grantor | Is the granting authority still valid and within scope? |
| Actor | Is the current worker the authorized actor for the grant? |
| Audience | Is the credential intended for the backend being called? |
| Action | Do actual API calls fit inside the allowed action set? |
| Target | Do `resourceRef`/tenant/environment still match the plan? |
| Purpose | Does the operation still serve the authorized purpose? |
| Approval | Does approval match the exact plan, approver, and validity? |
| Plan | Do digest, module/version, and state generation align? |
| Policy | Are hard guardrails and exceptions still valid? |
| Time | Are grant, lease, and provider credentials unexpired? |
| Concurrency | Are resource/state free of conflicting operations? |
| Revocation | Are grant, worker, and subject unrevoked? |

### TOCTOU

~~~text
10:00 Requester has permissions on invoice-api/staging.
10:02 Owner/policy issues delegation grant G1 for operation O1.
10:05 Service ownership transfers to another team.
10:08 Worker claims O1.
10:09 Pre-apply check detects ownership/version shift.
10:10 O1 is Reauthorized/Blocked/Transferred per policy.
~~~

**Never treat a grant issued at T0 as an unconditional pass at T1.** Low-risk actions may allow bounded validity windows; production deletion or IAM changes require stricter revalidation. Policy must state what carries over versus what needs re-approval.

## 21. Protecting delegation across queues and internal APIs

Queue messages are neither credentials nor authorization proof. They merely signal workers to inspect a persisted, protected operation.

### Minimal message

~~~json
{
  "eventType": "OperationEligible",
  "operationId": "op-271",
  "generation": 3
}
~~~

Workers must:

1. Authenticate the producer/queue service identity per the trust model.
2. Verify authority to claim the operation.
3. Load the trusted operation and delegation grant.
4. Check state/generation and grantor/subject/actor/audience/target.
5. Claim atomically so concurrent workers do not double-run.
6. Revalidate prior to apply.
7. Obtain credentials via the broker—never read roles from messages.
8. Record checkpoints, observed outcomes, and audits.

### Fields never to trust from queues without verification

- `requestedBy` or `approvedBy`.
- `providerRole`, `accountId`, `targetResourceId`.
- `planDigest`, `policyVersion`.
- `tenantId` or `ownerTeam`.
- `executeNow`, `skipApproval`, `forceDelete`.
- Credentials, tokens, passwords, or raw state.

Even if events carry hints, workers must verify them against trusted stores. Keeping queues down to minimal IDs and versions is safer.

## 22. Audit: proving on whose behalf the platform was delegated

Provider logs typically show a cloud role or worker principal. That alone never tells who initiated the operation or which authority allowed it. Audit chains must retain **both subject and actor** alongside grants and approvals.

~~~text
authnEventRef
  -> subject/requester principalRef
  -> requestId + source + target + action
  -> requester authorization decision + policy version
  -> grantor authority + delegationGrantId
  -> approvalRef + approver principalRef
  -> operationId + generation + planDigest
  -> worker actorRef + claim lease
  -> credential issuance/sessionRef + provider role
  -> provider operation/resource IDs
  -> observed conditions + catalog state
  -> revocation/recovery events if any
~~~

### Key fields

| Field | Meaning |
|---|---|
| `subjectRef` | On whose behalf are permissions evaluated? |
| `actorRef` | Which component executed this request/hop? |
| `grantorRef` | Which authority issued the delegation? |
| `beneficiaryRef` | Which service/workload receives the benefit? |
| `delegationGrantRef` | Which grant constrained the authority? |
| `operationRef` | Which job was processed? |
| `targetRef`/`actionSet` | Which resource and actions? |
| `approvalRef` | Who approved which plan? |
| `executorRef` | Which worker/provider identity executed? |
| `credentialSessionRef` | Which credential session was issued? |
| `observedOutcome` | What did the backend actually do? |
| `revocationRef` | When and why was the grant revoked? |

**Never record raw bearer tokens, refresh tokens, secrets, private keys, or Terraform state** in audits or queues. Use opaque references, correlation IDs, append-only/tamper-evident storage, and duty-scoped read access.

### Never attribute the wrong actor

Never log `user-73 deleted database` when a worker role actually called the provider. Record accurately: `user-73 requested deletion; data owner approved plan P1; worker db-provisioner executed operation O1 using provider role R1`. This preserves human accountability without concealing technical identities.

## 23. Threat model for delegation and platform high privileges

| Risk | Scenario | Mitigation |
|---|---|---|
| **Confused deputy** | Admin worker acts on target where requester lacks rights | Per-resource AuthZ, operation-bound delegation |
| **Ambient authority** | Pod holds global cloud role needing no specific grant | Remove standing privileges, brokered short-lived grants |
| **Grant forgery** | Client fabricates `grantor=admin` | Trusted grant service, signatures/store ACLs |
| **Privilege amplification** | Worker delegates wider scope than initial grant | Attenuation invariants, non-transitive defaults |
| **Audience confusion** | Platform API token accepted at cloud API | Audience-specific token exchange |
| **Subject/actor confusion** | Audit logs worker as human user | Separate subject/actor chain |
| **Owner spoofing** | Client edits owner field | Verified catalog ownership transfers |
| **Approval forgery** | `approved=true` in payload | Reviewer AuthN/AuthZ, plan-bound approvals |
| **Target substitution** | Staging grant applied to production | Immutable target/tenant/environment |
| **Grant replay** | Delegation reused for another operation | TTL, generation, audience, single-operation binding |
| **Cross-tenant delegation** | Tenant A grantor delegates for tenant B actor/target | Tenant-aware grant policies |
| **Credential theft** | Long-lived key in worker image | Federation, TTL, isolation, rotation |
| **Worker compromise** | Worker uses service identity to read all state | Capability-scoped roles, sandboxes, partitioning |
| **Revocation gap** | Grant revoked while cloud token remains valid | Short TTL, provider revocation, checkpoints |
| **CI trust confusion** | Untrusted fork/branch assumes deploy role | Verify CI issuer, subject, repo/ref/environment |
| **OBO misuse** | Forwarding human token to wrong resource | Audience-specific exchange, consent, actor chain |
| **State backend abuse** | Worker reads/writes another team's state | Workspace ACLs, backend role isolation |
| **Audit omission** | Provider event unlinked to requester | Correlation chains and provider reconciliation |
| **Compensation abuse** | Worker deletes live data to roll back | Separate destructive policies and approvals |

### Invariants to prove

- Provider credentials cannot be obtained unless the operation is `Eligible` and delegation is valid.
- Workers cannot widen actions, resources, audiences, or TTLs beyond the grant.
- Grants cannot swap targets post-approval.
- Users cannot pick arbitrary workers or provider roles.
- Revocation blocks new credential issuance and takes effect at checkpoints.
- Runtime workloads never inherit provisioning privileges.
- Cross-tenant requests are stopped at API, broker, and appropriate provider boundaries.

## 24. Testing: verifying subject, actor, grant, and side effects

Do not test only valid tokens. Prove **delegation relationships** hold and cannot be altered between stages.

### API/delegation matrix

| Case | Test | Outcome |
|---|---|---|
| D01 | Requester lacks service role | Denied; no grant created |
| D02 | Staging requester changes target to prod | Denied or requires matching policy/approval |
| D03 | Client sends `grantorRef=admin` | Ignored/rejected |
| D04 | Client sends `approved=true` | Creates no trusted approval |
| D05 | User swaps `providerRole` in payload | Broker uses server-side mapping only |
| D06 | Subject token wrong issuer/audience | Token validation rejects |
| D07 | Delegation audience API A used on API B | Resource server rejects |
| D08 | Grant actions exclude delete | Delete blocked |
| D09 | Staging-scoped grant, production target | Denied |
| D10 | Expired or revoked grant | Zero credentials issued |
| D11 | Grantor lacks delegation authority for action | No grant issued |
| D12 | Worker mismatches `actorRef` | Broker/operation store rejects |
| D13 | Worker requests wider actions than plan | Credential broker denies |
| D14 | Grant chain adds admin child grant | Blocked by attenuation/non-transitive rules |
| D15 | User picks another tenant/account | Cross-tenant denial |
| D16 | OBO token forwarded to wrong audience | Downstream denies |
| D17 | User transfers teams pre-apply | Reauthorized/transferred/blocked per policy |
| D18 | Shared DB consumer requests delete | Target owner policy denies |
| D19 | Resource under legal hold | Hard guardrail denies despite role |
| D20 | Runtime workload requests provisioning rights | Denied; runtime role lacks permission |

### Worker/broker matrix

| Case | Test | Outcome |
|---|---|---|
| W01 | Invalid worker identity | No claim, no credential |
| W02 | Worker wrong capability | Cannot claim operation |
| W03 | Queue message holds forged operation ID | Trusted operation not found |
| W04 | Queue replays old generation | Not executed |
| W05 | Operation `Cancelled`/`Rejected` | Never claimed or executed |
| W06 | Approval digest mismatches plan | Blocked / re-approval required |
| W07 | Target/tenant altered in message | Payload ignored, trusted store checked, mismatch detected |
| W08 | Grant revoked after claim | New credentials/pre-apply blocked |
| W09 | Provider credential TTL expires mid-apply | Partial state reconciled |
| W10 | Credential broker outage | No fallback to global admin keys |
| W11 | STS session wider than action set | Caught by policy/role config tests |
| W12 | Two workers claim same operation | Single atomic claim; idempotent handling |
| W13 | Worker crashes post-create | Observe/reconcile prior to retry |
| W14 | Runtime workload token calls provisioner | Audience/role denied |
| W15 | Worker reads another team's state | Backend ACL denies |
| W16 | Provider returns 202, conditions unmet | Not Ready before verify |
| W17 | Audit event missing subject or grant ref | Operation fails/quarantined per policy |
| W18 | Break-glass grant expires | Further issuance blocked; alerts/reviews triggered |

### Zero-side-effect tests

In a sandbox, instrument provider adapters and brokers to verify:

- Zero credentials issued when requester AuthZ fails.
- Zero credentials issued when grants/approvals mismatch targets or expire.
- Zero provider calls if the worker fails to claim the operation.
- Zero calls exceeding the action/resource set.
- Zero deletions when retention policy is unknown or denies.
- Duplicates/replays never create a second resource.
- Audits store full subject/actor/grant/operation context without raw secrets.

Asserting HTTP 403 alone is inadequate: if the API enqueued work before denying, or the worker called the provider before checking the grant, the system is still vulnerable.

## 25. Roadmap for rolling out delegation on an IDP

### Phase A — Inventory privileges and execution paths

- Enumerate human, CI, service, worker, and runtime principals.
- Inventory cloud roles, service accounts, Kubernetes RBAC, state backends, secrets, and provider integrations.
- Locate long-lived admin keys, shared service accounts, and arbitrary execution endpoints.
- Identify side-effecting operations and resource scopes.
- Map current authority chains, highlighting where subject/actor/grant provenance drops.

**Output:** Privilege inventory and confused-deputy threat model.

### Phase B — Define product permissions and delegation contract

- Separate request, approve, execute, and runtime permissions.
- Standardize subject, actor, grantor, beneficiary, and `resourceRef`.
- Define delegation grants: action, scope, audience, purpose, TTL, constraints, revocation.
- Set non-transitive defaults and attenuation rules.
- Build immutable operation records with plan-bound approvals.
- Protect trusted stores and audit provenance.

**Output:** Authorization contract and test fixtures.

### Phase C — Worker identities and credential broker

- Authenticate workers via workload identity/federation.
- Block forged/replayed queue messages and cross-tenant claims.
- Migrate cloud roles from long-lived/global to narrow capability roles where supported.
- Have the broker check operation/grant/policy prior to credential issuance.
- Enforce pre-apply revalidation and idempotent execution.
- Maintain provider-side guardrails and state backend ACLs.

**Output:** Workers execute only authorized, delegated operations.

### Phase D — Cutover and operations

- Test in sandboxes, comparing effective permissions against provider logs.
- Roll out by capability, tenant, and environment with monitoring.
- Revoke shared admin keys once replacement paths are verified.
- Rehearse rotations, worker compromise, IdP outages, and revocation gaps.
- Periodically audit delegation grants, service owners, and executor roles.
- Publish runbooks, SLOs, and developer access-request docs.

**Output:** Delegation operated and audited without relying on standing ambient admin rights.

### Preserving operability during cutover

Existing resources may require state reads or IAM updates absent from newly narrowed roles. Prior to revoking old roles, test plan/apply/read/modify/backup/restore in sandboxes, verifying state access and recovery procedures. Never revoke global roles blindly and strand infrastructure management, yet never preserve old privileges forever out of migration fear.

## 26. Developer experience: explaining who is doing what on whose behalf

Developers do not need to see raw cloud credentials or internal grants. They need to understand:

- Under which identity was the request submitted?
- Which service/team is the beneficiary/owner?
- Who needs to approve?
- What kind of action will the platform execute?
- Which resources are affected?
- When did the operation start and finish?
- Why was a request denied or why does it need additional authority?

### Example portal status

> **Provision private storage — invoice-api/staging**  
> Requested by: your organizational account.  
> Scope: private bucket for `invoice-api/staging`.  
> Executed by: platform storage provisioner.  
> Checks: team quota passed, encryption and public access guardrails verified.  
> Status: Provisioning.  
> Upon completion: `invoice-api` workload receives write access per approved access profile.

Never display raw provider role ARNs, tokens, secrets, other users' session claims, or cross-tenant details. At the same time, avoid vague phrasing that misleads users into thinking they directly hold cloud admin rights.

### Suggested status codes

| Code | Explanation for developers |
|---|---|
| `REQUESTER_NOT_AUTHORIZED` | You lack permission to request this action on this service/resource |
| `OWNER_APPROVAL_REQUIRED` | Requires approval from an authorized owner or reviewer |
| `DELEGATION_NOT_AVAILABLE` | Platform cannot currently grant execution authority for the requested scope |
| `WORKER_NOT_ELIGIBLE` | Operation is waiting for an eligible execution component |
| `CREDENTIAL_ISSUANCE_BLOCKED` | Could not safely issue credentials for this operation |
| `PLAN_OR_GRANT_STALE` | Plan or delegation grant requires re-evaluation |
| `POLICY_DENIED` | Change violates protective policy rules |
| `EXECUTION_UNKNOWN` | Backend outcome uncertain; reconciling state |
| `VERIFICATION_PENDING` | Provider accepted the action, but resource readiness conditions are not yet confirmed |

Never leak info about resources outside viewing rights; filter displayed reason codes by visibility.

## 27. Measuring delegation quality and blast radius

| Metric | Meaning | Action |
|---|---|---|
| **Delegation issuance success/deny** | Share of grants issued per policy | Distinguish misconfigurations from valid denials |
| **Grant scope width** | Number of actions/resources/accounts a grant can reach | Narrow overly broad grants |
| **Credential lifetime** | Duration provider credentials stay valid | Reduce exposure window on leaks |
| **Ambient privilege inventory** | Workers still holding standing/global privileges | Migrate to brokered grants |
| **Privilege amplification attempts** | Requests trying to widen scope/action/tenant | Strengthen detection and controls |
| **Cross-tenant delegation denied** | Wrong-tenant grants blocked | Verify tenant mappings |
| **Revocation propagation latency** | From revocation until broker/worker blocks | Improve checkpoints and TTLs |
| **Credential issuance latency p95** | Time for broker/STS to issue grants | Optimize federation without skipping policy |
| **Worker execution attribution** | Operations recording complete subject/actor/provider refs | Close audit gaps |
| **Unattributed provider actions** | Cloud events unlinked to operations | Investigate out-of-band access |
| **Failed/partial execution recovery time** | Time to reconcile after worker crashes | Improve checkpoints and idempotency |
| **Overprivileged role findings** | Effective provider permissions broader than capability | Redesign roles / isolate accounts |
| **Developer time to self-service** | From valid request until resource Ready | Reduce legitimate friction |
| **Access/approval support tickets** | Tickets due to delegation/approval/identity issues | Improve portal and policy docs |

### Never optimize issuance success at all costs

A broker denying a grant can be the right security outcome. The goal is not 100% grant issuance; the goal is **fast service for valid requests, zero side effects for unauthorized requests, and full justification/traceability for every technical privilege**.

Segment metrics by capability, tenant, environment, worker pool, provider, and risk tier. Never let an aggregate rate conceal production falling back to a shared admin role.

## 28. Practical scenario: the worker can create databases, yet who authorized it?

An IDP has:

- Developer Mai on team billing, holding `resource.provision.request` on `invoice-api/staging`.
- Service ownership confirming billing owns `invoice-api`.
- Team `data-platform` owning a shared database.
- Platform worker `db-provisioner` holding a cloud role capable of creating databases in an account.
- Credential broker issuing operation-bound provider sessions when eligible.
- Workload `invoice-api/staging` needing read/write access once created.

Mai submits a request for a new database. An API bug allows adding `targetAccount=finance-prod`. The worker still holds a valid service identity and powerful cloud credentials.

### Questions

1. What does Mai's AuthN prove, and what does it not prove?
2. Does `resource.provision.request` grant rights to create/delete databases in any account?
3. Can the service owner self-grant access to `data-platform`'s shared database?
4. Is a valid worker identity enough to claim any arbitrary operation?
5. Which attributes must the credential broker verify before issuing a role?
6. If the target account was altered post-approval, are the grant and plan still valid?
7. Why should Mai's token never sit inside the queue?
8. If OBO is needed toward a downstream document API, which audience/subject/actor rules must hold?
9. If Mai switches teams prior to apply, how should policy handle the operation?
10. May the runtime workload use `db-provisioner`'s cloud role?
11. Which principals and events must the audit record?
12. Design negative tests for account injection, grant replay, and cross-tenant workers.

### Analysis guide

**Mai:** SSO proves the caller's identity, while permissions restrict requests to her service/environment scope. Arbitrary account fields cannot widen scope.

**Service owner:** Can manage their service per policy, yet shared databases owned by `data-platform` require target-owner authorization/consent.

**Worker:** Workload authentication only proves the worker is `db-provisioner`. The operation store, grant, tenant, capability, plan, and state govern what it may do.

**Credential broker:** Uses server-side mapping from capability/environment to provider role, verifying grantor/subject/actor/audience/action/target/TTL/approval before issuing short-lived credentials where supported.

**Tokens:** Never place human tokens into queues; workers use service identities and operation delegations. If downstream needs user context, use supported token exchange/OBO with exact audience.

**Permission shifts:** Revalidate per policy prior to apply—cancel, transfer owner, or re-approve. Never honor stale decisions forever.

**Runtime:** `invoice-api` receives a read/write access binding scoped to that database/schema—never the provisioning role.

**Audit:** `requestedBy=Mai`; grantor=`service-owner` or policy authority; `approvedBy` if applicable; `executedBy=db-provisioner`; provider session; beneficiary `invoice-api`; observed resource/outcome.

## 29. Design exercise: fixing a pipeline using shared cloud admin

A legacy IDP was implemented as:

~~~text
POST /platform/create-resource
    user = decodeJwt(request.header.Authorization).email
    if user.endsWith("@company.example"):
        queue.send(request.body)

worker:
    job = queue.receive()
    cloudAdminKey = readGlobalSecret("prod-cloud-admin")
    cloud.createResource(job.accountId, job.resourceType, job.parameters)
~~~

### Tasks

1. Identify at least six missing security checks/trust boundaries: token validation, resource ownership, tenant/account selection, queue trust, admin credentials, policy, auditing, and planning.
2. Define `resource.provision.request` scoped by service/environment, separated from execution permissions.
3. Design an operation schema with immutable intent, plan digest, generation, approval refs, and observed state.
4. Convert queue messages into operation references; block users from publishing forged jobs.
5. Design worker authentication and atomic claims by tenant/capability.
6. Propose issuing short-lived provider identities by target/backend.
7. Where the provider lacks resource-level roles, how should accounts/projects or scopes be partitioned?
8. Design pre-apply checks when a requester's role has been revoked.
9. Explain how CI requesters differ from human requesters.
10. Design audit fields storing requester/approver/worker/cloud session without logging tokens.
11. Handle worker crashes after creation and duplicate queue messages without creating a second resource.
12. Write negative tests proving swapped `accountId`/target or `approved=true` creates zero side effects.

### Solution guide

**API:** use a vetted library verifying access tokens for issuer, audience, signature, and expiry; map stable principals; resolve service/environment/account from authoritative inventory; check roles and action policies; plan; persist trusted operations.

**Operations:** carry platform-chosen `targetRef` and implementation, never arbitrary client cloud accounts. Approvals are independent events bound to digest/target/expiry, never client booleans.

**Queue/worker:** transmit only operation ID/generation; workers receive service identities, load operations, claim atomically, run pre-apply revalidation, and obtain scoped credentials from the broker. Cloud rights never go directly to requesters.

**Post-apply:** observe provider state, update inventory/catalog and audits. If outcomes are unknown, mark `RecoveryRequired` and reconcile before retrying.

**Testing:** use fake providers or sandboxes, asserting invalid callers create zero eligible operations and providers receive zero commands. Specifically test tenant A users picking tenant B accounts/targets, replaying canceled events, and workers using expired or wrong-tenant identities.

## 30. Acceptance checklist for safe delegation design

- [ ] Subject/requester, actor, grantor, approver, executor, provider principal, and beneficiary are clearly separated.
- [ ] Caller authentication never automatically grants rights to use platform/cloud credentials.
- [ ] Delegation grants specify action set, target scope, audience, purpose, constraints, TTL, provenance, and revocation.
- [ ] Grantors hold authority to delegate that exact action/scope, not inferred from view rights or general service ownership.
- [ ] Delegated authority attenuates across hops—never widening actions, resources, audiences, or TTLs.
- [ ] Delegation is non-transitive by default; delegation chains enforce depth and actor-type controls.
- [ ] Operation IDs are references, never bearer capabilities.
- [ ] API verifies principal/resource/action/tenant/environment before creating operations.
- [ ] Workers hold distinct workload identities and claim entitlements by capability/tenant.
- [ ] Credential broker verifies operation/grant/plan/approval before issuing provider credentials.
- [ ] Global/shared admin keys and ambient authority are eliminated as defaults.
- [ ] Provider roles are reviewed for effective permissions, trust policies, session durations, and resource conditions.
- [ ] Providers lacking resource-level scoping are mitigated via account/project/namespace isolation.
- [ ] Human access tokens are never forwarded to wrong audiences or stored in queues/jobs.
- [ ] OBO/token exchange is used only when downstream requires user context with proper flows and consent.
- [ ] CI/GitOps workload identities are separate from human identities and verify issuer/repo/ref/environment.
- [ ] Runtime workload identities receive data access bindings only—never provisioning privileges.
- [ ] Shared resource owners and consumers are separated; target owner authority is enforced.
- [ ] Approvals bind exact plan digest/target/policy/approver, never client booleans.
- [ ] Pre-apply checks validate grant, actor, subject, target, policy, approval, state, and expiry.
- [ ] Revocation stops new credential issuance and handles already-issued credentials and in-flight jobs.
- [ ] Retries/replays/duplicates cannot reuse a grant for another operation or target.
- [ ] Audits link subject, actor, grantor, beneficiary, approver, worker, provider session, and observed outcomes.
- [ ] Logs/queues/audits contain no raw tokens, private keys, passwords, or full IaC state.
- [ ] Threat models address confused deputy, ambient authority, privilege amplification, and cross-tenant risks.
- [ ] Tests cover grant forgery, scope widening, audience confusion, queue injection, replay, and revocation.
- [ ] Tests assert zero provider side effects when delegation is invalid.
- [ ] Runbooks exist for worker compromise, credential rotation, revocation gaps, partial failures, and break-glass.
- [ ] Metrics track grant width, credential TTLs, overprivileged roles, attribution, and developer experience.

### Conclusion

**Designing delegation to prevent the platform from exercising high privileges for unauthorized users** is a problem of governing authority across multiple principals, not merely issuing a service token to a worker. Requesters do not automatically hold cloud rights; workers with strong credentials do not automatically hold request-approval rights; approvers do not hold execution rights; and provisioned workloads must not inherit provisioning privileges.

A secure IDP pairs **verifiable authority chains, bounded delegation grants (subject/actor/action/resource/audience/purpose/TTL), hop-by-hop attenuation, plan- and approval-bound operations, distinct worker identities, short-lived brokered credentials, pre-apply revalidation, revocation, and full subject-and-actor auditing**. With crisp boundaries, the platform delivers self-service on developers' behalf without ever becoming a confused deputy abusing infrastructure power.
