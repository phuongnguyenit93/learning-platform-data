# Synchronizing Membership Changes and Revoking Access Upon Offboarding

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is an internal product helping developers create services, provision resources, and deploy via the service catalog, templates, self-service APIs, and paved roads. Because the IDP connects employee identities, teams, service ownership, workloads, cloud, and CI/CD, workforce changes must sync promptly so permissions never outlive need.

## 1. The problem: an employee has left the organization yet still holds platform access

An engineer on the billing team leaves the company. HR updates employment status, SSO disables the account, and corporate email can no longer sign in. Yet that person may still hold:

- Group memberships in Git hosting, Kubernetes, or cloud accounts.
- Maintainer roles in the service catalog and production deploy permissions.
- Unexpired personal access tokens, SSH keys, API keys, or active sessions.
- Pending approvals or already-enqueued operations in the IDP.
- Access to databases, secret stores, artifact registries, and dashboards.
- Ownership of services, repositories, alert routing, or shared resources.
- Admin rights over bots, automation identities, or personally created webhooks.
- Cached credentials on local machines, runners, or previously configured pipelines.

**Offboarding does not end with locking the SSO account.** Permissions have synced downstream across systems, tokens carry independent lifetimes, resources have owners, and asynchronous workflows can keep running after a user is disabled.

An IDP needs a membership lifecycle covering joiner, mover, and leaver events; explicit sources of truth; retryable membership sync; session and credential revocation; ownership transfers; handling of in-flight jobs; and audits proving each step completed.

### Learning objectives

After this lesson, learners will be able to:

1. Separate sources of truth for workforce status, login identity, team membership, and service ownership.
2. Design joiner/mover/leaver flows across HRIS, IdP, directory, IDP, and downstream systems.
3. Sync groups/roles via SCIM, webhooks, event buses, or reconciliation jobs.
4. Revoke access tokens, refresh tokens, sessions, SSH/PAT/API keys, and cloud sessions per each system's capabilities.
5. Handle lingering permissions in Git, Kubernetes, cloud, secrets, CI/CD, and the service catalog.
6. Transfer service/resource ownership before or during offboarding without deleting live resources unintentionally.
7. Handle in-flight operations, approvals, and worker jobs when a principal loses rights.
8. Design retries, idempotency, out-of-order event handling, and evidence-backed completion states.
9. Build tests and metrics for revocation speed, orphaned permissions, and developer experience.

## 2. Joiner, mover, leaver: three distinct change types to handle

Workforce lifecycles fall into three event categories:

| Type | Change | IDP objective |
|---|---|---|
| **Joiner** | Employee/contractor starts work | Create principal, assign team and role-appropriate baseline access |
| **Mover** | Changes team, title, project, region, or duty | Grant new permissions and revoke old ones in controlled order |
| **Leaver** | Leaves organization, contract ends, or terminated | Block login, revoke permissions, transfer ownership, close access paths |

### Joiner: grant permissions by role and job need

A new hire joining the platform team may need catalog read access, sandbox service creation, and internal docs. They should not automatically receive production deploy rights, cloud console admin, or secret read access merely by joining the platform team.

Joiner flows should verify active status, manager/team, employment type, start date, and onboarding prerequisites. Baseline access comes from a role/capability catalog carrying owners, review dates, and scopes.

### Mover: permission changes are an ordered transaction

An engineer moving from billing to analytics needs access to analytics services while losing maintainer rights on billing. Only adding the new group causes privilege accumulation. Revoking old rights too early can disrupt active handovers.

Mover flows must account for:
- New rights to grant and their effective time.
- Old rights to revoke and any temporary exceptions.
- Service ownership, approval authority, and on-call duties.
- Pending deployments, incidents, migrations, or resource lifecycle operations.
- Personal resources that must transfer to the team.

### Leaver: fast disable, controlled cleanup

When an employee leaves, logins and new action initiation must stop per policy at the effective timestamp. Then the system revokes downstream memberships, sessions, tokens, keys, grants, and transfers ownership. Cleanup steps may take time, yet must never allow a leaver to initiate new changes.

## 3. Sources of truth: HRIS, IdP, directory, and service catalog play different roles

Offboarding breaks easily when multiple systems independently assert “active,” “owner,” or “member.” Define the authority for each data domain.

| Source | Typical authoritative data | Must not infer |
|---|---|---|
| **HRIS/Workforce system** | Employment status, start/end dates, worker type, manager, org | Specific cloud resource access rights |
| **Identity Provider (IdP)** | Account state, auth methods, sessions, configured group claims | Service ownership unless synced |
| **Directory/team registry** | Membership, team hierarchy, role assignments | Contract status if HR is authoritative |
| **Service catalog** | Service owner, lifecycle owner, dependencies, on-call metadata | That person's employment status |
| **Authorization service** | Current permissions per action and resource | Raw HR events |
| **Downstream provider** | Effective role bindings, tokens/sessions, actual access | Team business intent |
| **IDP lifecycle orchestrator** | Workflow progress, retries, evidence, reconciliation | Original HR facts |

### One person can hold multiple relationship types

- The employee belongs to the billing team.
- They are a maintainer of `invoice-api`.
- They are an approver for production databases.
- They are primary on-call.
- They created a personal Git token.
- They own an automation or dashboard.

These relationships carry different lifecycles and authorities. When employment ends, personal access must be revoked; service ownership and on-call coverage transfer to other people/teams; production resources remain alive per their own lifecycle.

### Never use email as the sole identifier

Emails change, aliases get recycled, and accounts get renamed. Use a stable subject/principal ID bound to issuer/tenant as the linking key. When someone leaves, never transfer rights by reassigning their old email to a newcomer.

## 4. Membership and permission synchronization architecture

A common architecture:

~~~mermaid
flowchart TD
    HR["HRIS / Workforce system"] --> EVT["Lifecycle event / SCIM provisioning"]
    EVT --> ORCH["Identity lifecycle orchestrator"]
    ORCH --> DIR["Directory / Team registry"]
    ORCH --> IDP["Identity Provider"]
    ORCH --> AUTHZ["Authorization service"]
    ORCH --> CAT["Service catalog ownership"]
    ORCH --> GIT["Git / Source control"]
    ORCH --> K8S["Kubernetes / Cloud IAM"]
    ORCH --> SEC["Secret store / API credentials"]
    ORCH --> CI["CI/CD / Artifact registry"]
    ORCH --> AUDIT["Lifecycle audit + evidence"]
    GIT --> RECON["Reconciliation"]
    K8S --> RECON
    SEC --> RECON
    CI --> RECON
    RECON --> ORCH
~~~

This is a logical model; each box need not be a standalone microservice. Implementations may combine IdP lifecycle workflows, SCIM connectors, event buses, and scheduled reconcilers.

### Architectural principles

1. **One authority per data domain:** HRIS owns employment; directory owns memberships; catalog/ownership registry owns service owners.
2. **Events for speed, reconciliation for certainty:** webhooks/SCIM can arrive late or drop; periodic sync catches drift.
3. **Separate desired state from observed state:** the system tracks both what must be revoked and whether downstream actually revoked it.
4. **Idempotent operations:** processing the same event multiple times never corrupts state.
5. **Fail closed on new access:** when active principal or membership cannot be verified, grant no new high-risk rights.
6. **Per-target evidence:** a leaver workflow finishes only when all in-scope targets report matching status and evidence.

## 5. SCIM, event buses, and reconciliation: combining for reliable sync

SCIM (System for Cross-domain Identity Management) offers a standard protocol for managing users and groups across supported systems. In practice, not every provider supports all resources/operations or handles deactivation identically.

| Mechanism | Strengths | Limitations |
|---|---|---|
| **SCIM push** | IdP pushes create/update/deactivate/group changes to apps | Providers may omit attributes or vary in group semantics |
| **HRIS webhook/event** | Near real-time detection of workforce changes | Events may duplicate, arrive late, out of order, or drop |
| **Directory sync** | Centralized membership/group sync | Eventual consistency and incomplete mappings |
| **Scheduled reconciliation** | Catches drift and missed events | Not instantaneous; requires API quota management |
| **Manual break-glass** | Handles provider failures or emergencies | Easily misses audits if uncontrolled |

### Hybrid pattern

- HRIS emits lifecycle events.
- The orchestrator validates events, records a lifecycle case, and enqueues downstream tasks.
- IdP/SCIM updates accounts and groups.
- Connectors apply memberships to supported providers.
- Reconcilers periodically read actual state and compare against desired state.
- Any mismatch spawns a task/alert with an owner and SLA.

### SCIM deactivate and delete are not the same

Deprovisioning typically disables users or removes group memberships to block access, whereas hard-deleting a user object can break audit links, ownership history, or attribution. Understand each provider's semantics: deactivate, suspend, remove membership, hard delete, revoke sessions, and token revocation are distinct operations.

## 6. Lifecycle events: versioning, idempotency, and ordering

Events can arrive multiple times or out of order. For example, a “moved to analytics” event arrives after “terminated” due to queue lag. Applying events strictly by arrival time could re-enable a departed user's account.

### Illustrative event envelope

~~~json
{
  "eventId": "evt-2026-0091",
  "eventType": "WorkerEmploymentEnded",
  "subjectRef": "person://workforce/worker-73",
  "effectiveAt": "2026-12-01T17:00:00Z",
  "sourceRevision": 1842,
  "source": "workforce-system",
  "correlationId": "lifecycle-271"
}
~~~

This is illustrative data. Event consumers must verify issuer/signature or trusted channel, schema/version, tenant, and source authority. Never trust `subjectRef`, status, or groups from an unauthenticated public webhook.

### Idempotency

- Use event ID or source revision as the deduplication key.
- Record processed events and spawned tasks.
- Downstream operations carry their own idempotency keys.
- Repeated deactivation neither throws errors nor reactivates accounts.
- Retries never duplicate tickets, notifications, or ownership transfers.

### Out-of-order protection

Per subject, persist the latest `sourceRevision` or monotonic sequence if the source provides one. Reject applying an event carrying an older revision than already recorded. When no reliable sequence exists, query current state from the source of truth before running any action that could re-enable or restore privileges.

**Never rely solely on event receipt timestamps for ordering.** System clocks, retries, and queue delivery do not preserve business order.

## 7. Membership mapping: a group does not mean the same role everywhere

A group like `team-billing-developers` may map to several provider groups, yet those groups do not necessarily share identical semantics.

| Membership source | Downstream mapping | Permissions to verify |
|---|---|---|
| HRIS org/team | Directory team group | Membership active and worker active |
| Directory engineering group | Git org/team | Repo access and branch-protection roles |
| Service catalog ownership | IDP service maintainer | Action/resource scope on that service |
| Production approver group | Approval service role | Environment, risk tier, separation of duties |
| Cloud access group | Cloud IAM role binding | Account/project/resource conditions |
| Kubernetes team group | RBAC subject | Namespace, verbs, resource kinds |
| On-call rotation | Incident tooling | Schedule, escalation, incident roles |

### Avoiding uncontrolled group nesting

Nested groups make downstream memberships hard to predict. Someone removed from a direct team may still inherit roles from a parent group. Determine whether each provider expands nested groups, how effective membership is computed, and how inheritance paths are audited.

### Versioned role mappings

When updating a group-to-permission mapping, record version and owner. If a mapping changes, reconcilers must recompute desired access for all affected principals—not only newly added group members.

## 8. Joiner: least privilege that scales cleanly

A joiner workflow should not dump every team permission onto a new hire on day one. Start from a baseline and grant job-specific access.

### Joiner steps

1. Receive workforce event and verify worker is active.
2. Create/enable principal in IdP under a stable identifier.
3. Assign approved organization, team, and employment type.
4. Apply baseline access such as portal, docs, and catalog reads.
5. Resolve service/team duties and open specific access requests.
6. Grant roles per capability and environment—no blanket `developer-admin`.
7. Enforce MFA, device posture, and session policies per company standard.
8. Sync downstream groups and verify effective memberships.
9. Record evidence, owner, and completion timestamp.

### Access packages by job role

| Job role | Suitable baseline | Requires separate request/approval |
|---|---|---|
| Developer | Catalog read, sandbox create, source repo team | Production deploys, secret value reads |
| Service maintainer | Edit service metadata, staging operations | Production destructive actions |
| On-call engineer | Incident dashboards, scoped operational actions | Org IAM administration |
| Platform operator | Capability-scoped adapter operations | Global cloud admin / break-glass |
| Contractor | Project-specific repo/tool access, explicit expiry | Long-lived broad org memberships |

This table is illustrative and must match organizational policy and real data. Employment type may shape expiration and scope without determining every permission automatically.

## 9. Mover: ordered granting of new rights and revocation of old ones

Transfers are a leading source of **privilege accumulation**. An employee is added to a new team while old memberships linger, leaving them with access to prior services, repos, production approver groups, or cloud accounts without accountability.

### Mover workflow

1. Verify team/manager/role change and effective date.
2. Compute new desired access from policy.
3. Diff old rights to remove, new rights to add, and items needing review.
4. Identify service ownership, approval authority, on-call, and resource duties.
5. Transfer ownership and backup contacts before stripping needed maintenance access.
6. Grant new permissions under least privilege.
7. Revoke old permissions in the defined sequence.
8. Reconcile effective provider memberships and alert on failures.
9. Persist before/after snapshots and approvals for any exceptions.

### Bounded overlap windows

A brief overlap may be needed for handover, yet must have an owner, justification, scope, and expiration. Never leave old permissions active “for convenience.” For production privileges, require manager/service-owner approval and issue a time-bounded temporary grant.

### A mover is not always a leaver

When an active employee transfers teams, do not disable their entire principal. Swap only team memberships and associated rights; org-wide baseline rights can remain per policy. However, if the workforce source shows employment ended, stale mover events must never re-enable the account.

## 10. Leaver: offboarding sequence and priorities

Offboarding starts by **blocking new access creation**, then revoking existing paths and transferring responsibilities/assets. Exact ordering depends on risk and legal rules, yet must never let a principal keep acting during long cleanup or delete live resources before ownership transfers.

### Recommended sequence

1. Confirm lifecycle event, subject, effective time, and workforce authority.
2. Open a lifecycle case with correlation ID, scope, and SLA.
3. Disable/lock the IdP principal; block new logins and token issuance.
4. Revoke revocable sessions, refresh tokens, and authentication factors.
5. Halt new credential issuance; disable personal API tokens and personally controlled automations.
6. Revoke downstream groups/roles, access grants, and privileged memberships.
7. Disable/revoke SSH keys, PATs, webhooks, and app passwords per provider.
8. Revoke cloud, Kubernetes, and secret-store access and check effective permissions.
9. Transfer service ownership, approval duties, on-call shifts, and personal assets.
10. Disposition pending operations, approvals, and active worker leases per policy.
11. Reconcile downstream targets, collect evidence, and surface unresolved errors.
12. Close the lifecycle case once mandatory controls pass; record approved exceptions with owners and expirations.

### Fast disable, controlled cleanup

For high-risk leavers or immediate terminations, disabling the IdP account and revoking high privileges take top priority. Ownership transfers, retention, and resource cleanup must coordinate without delaying the disable. Where providers lack instant session revocation, document the residual access window and compensating controls.

### Never hard-delete identities too early

Hard-deleting a user object breaks audit links, issue attribution, history, and investigations. Prefer deactivating/disabling per system semantics, keeping immutable principal references and history per retention policy. Deleting personal data or accounts must follow retention and privacy regulations.

## 11. Layered revocation: disabling the account does not revoke every credential

Each access path has its own lifecycle. The orchestrator must know which steps the IdP performs, which require calling downstream providers, and which rely on natural expiration.

| Access path | Revocation action | Verification needed |
|---|---|---|
| IdP account | Disable/suspend | Cannot sign in or obtain new tokens |
| Browser/SSO session | Revoke sessions where supported | Active session invalidated per provider semantics |
| Refresh token | Revoke token/family/grant | Cannot exchange for new access tokens |
| Access token | Revocation/introspection/short TTL | Resource servers reject per supported mechanisms |
| PAT/API token | List, revoke, rotate, or disable | Personal and legacy tokens stop working |
| SSH key/certificate | Remove key, revoke certificate/CA mapping | Cannot authenticate with revoked key |
| Git deploy key/webhook | Rotate/revoke credentials, disable integration | Write and trigger access removed |
| Cloud IAM | Remove group/role bindings, revoke sessions if supported | Effective permissions and active sessions |
| Kubernetes | Remove RBAC bindings, revoke tokens/credentials | No remaining access via group, SA, or exec creds |
| Secret store | Revoke access, rotate exposed secrets | Valid workloads stay up; leaver blocked |
| Database | Drop human roles, rotate personal creds | No direct login or shared account access |
| CI/CD | Remove env approvals, runner access, PATs | New jobs cannot run under leaver identity |
| SaaS/third-party apps | SCIM deactivate / remove membership | App-specific sessions/tokens addressed |

### Limits of token revocation

An already-issued JWT access token can be validated offline by resource servers until expiry unless introspection, denylists, or revocation checks exist. Disabling the IdP account does not guarantee every live JWT stops working immediately.

Measures to consider:
- Short access token TTLs for privileged APIs.
- Introspection or revocation checks for sensitive resources.
- Denylists or session versions where resource servers support them.
- Rotating signing/credential material during incidents—avoid doing so for routine leavers if blast radius is excessive.
- Workers and brokers verify principal status when issuing grants/credentials.
- Track remaining expiry windows for non-revocable tokens.

**Never report “fully revoked” when only SSO was disabled.** Reports must distinguish revoked, disabled, expired, pending provider support, and residual access.

## 12. Sessions, refresh tokens, and personal credentials

### Session revocation

A user may be signed in across browsers, CLIs, mobile devices, IDEs, and desktops. IdPs vary in supporting global sign-out, session revocation, refresh token family revocation, or device session revocation.

Offboarding workflows should:
1. Disable the account prior to or alongside session revocation.
2. Revoke refresh token families and persistent grants.
3. Revoke device/remembered sessions where supported.
4. Check for standalone app sessions outliving SSO.
5. Require downstream resource servers to re-authenticate per policy.
6. Log request timestamps and actual IdP confirmation.

### Personal access tokens

PATs usually survive SSO logout. Git hosts, package registries, cloud CLIs, and SaaS tools manage PATs separately. Maintain an inventory or policy capping PAT lifetimes, requiring expirations, tracking owners, and offering revocation APIs.

If a provider cannot list tokens per principal, curb creation upfront: disallow long-lived PATs, prefer short-lived app installation/workload tokens, broker access, and run periodic audits.

### SSH keys and certificates

- Remove public keys from accounts and authorized key stores.
- Revoke SSH certificates/short-lived certs at the CA if used.
- Rotate shared host keys or deploy keys if secrets could have been shared.
- Audit `authorized_keys` inside repositories, runner images, bastions, or VM configs.
- Revoke personal keys without deleting system host/service keys owned elsewhere.

### Copied credentials

You cannot guarantee every copy on a personal laptop or log file disappeared. If the leaver had access to read secret values, assess which secrets they could access and rotate them by risk—never rely solely on deleting the identity. For shared credentials, coordinate overlap and consumer verification during rotation.

## 13. Downstream deprovisioning: Git, cloud, Kubernetes, secrets, and CI/CD

An IDP needs a connector inventory covering every system where it provisions access. Each connector needs a deprovisioning contract: resolve subject, list effective bindings, revoke exact grants, verify absence, and return structured outcomes.

### Git/source control

- Remove organization/team memberships and repo collaborators.
- Revoke PATs, OAuth app grants, SSH keys, and personal deploy credentials.
- Transfer ownership of repositories, packages, projects, webhooks, and environments.
- Remove production environment approver/deployer roles.
- Check nested teams, outside collaborators, and bot accounts.
- Preserve commit attribution and audit history—never rewrite Git history simply because an author departed.

### Cloud/IAM

- Remove group/role bindings and direct user grants.
- Revoke active sessions where supported.
- Remove personally owned access keys, certificates, CLI credentials, and federation grants.
- Inspect policy inheritance, resource-based policies, and cross-account trusts.
- Transfer billing alerts, support contacts, account owners, and automations.
- Verify effective access once propagation completes.

### Kubernetes

- Remove IdP group subjects from `RoleBinding`s and `ClusterRoleBinding`s.
- Revoke separately managed client certificates or user credentials.
- Address kubeconfigs, exec plugins, cached tokens, and cluster access proxies.
- Do not delete a workload's `ServiceAccount` merely because the leaver deployed it.
- Check `impersonate`, `bind`, `escalate`, and `cluster-admin` grants.

### Secrets, CI/CD, and registries

- Remove secret-store ACLs and personal credentials.
- Revoke deployment approvals, environment reviewers, and runner admin rights.
- Remove PATs/registry tokens and personal package publishing rights.
- Transfer ownership of pipelines, schedules, webhooks, artifacts, and release environments.
- Rotate secrets the leaver could have viewed or exported.
- Verify new jobs no longer run under personal identities.

### Provider connector contract

~~~text
deprovision(subjectRef, lifecycleCase):
    assert lifecycleCase.sourceAuthorityVerified
    bindings = inventory.listEffectiveBindings(subjectRef)

    for binding in bindings:
        result = provider.revokeExactBinding(binding)
        evidence = provider.verifyBindingAbsent(binding)
        record(binding, result, evidence)

    tokens = credentialInventory.listOwnedCredentials(subjectRef)
    for token in tokens:
        record(provider.revokeOrExpire(token))

    return summarizeByTarget()
~~~

This is pseudocode. A provider may not fully support `listEffectiveBindings`; when unsupported, maintain internal inventory plus supplemental reconciliation and disclose coverage limits rather than claiming every permission was discovered.

## 14. Cloud and Kubernetes: group removal, direct grants, and active sessions

An employee may receive access via groups, direct assignments, resource policies, or federation trusts. Removing group memberships alone leaves direct grants intact.

### Cloud effective access

Check at minimum:
- Group memberships and nested groups.
- Direct role assignments on subscriptions/projects/accounts.
- Resource-level policies and bucket/database ACLs.
- Cross-account assume-role trusts or workload impersonation.
- Access keys, certificates, and session credentials.
- Support/admin contacts, billing owners, and break-glass groups.
- Active sessions and provider propagation delays.

### Kubernetes effective access

Check:
- `RoleBinding` and `ClusterRoleBinding` subjects targeting the user or groups.
- IdP group claims and authenticator mappings.
- Client certificates, kubeconfigs, and exec plugin caches.
- Proxy/gateway role mappings and impersonation rights.
- Cloud IAM integrations granting cluster entry.
- Workload `ServiceAccount`s/tokens owned or administered by the leaver.

### Reconciling by effective permissions

Do not inspect only desired group membership. Query or evaluate actual policies to uncover direct grants, inherited roles, and resource policies. Where providers lack an effective-permission API, use policy analyzers/exports or continuously updated inventories while documenting coverage gaps.

## 15. Permissions inside the IDP: service catalog, approvals, and platform admin

Leavers may hold internal permissions absent from standard IdP groups:

- Service maintainer/owner.
- Template publisher or catalog processor admin.
- Production approver.
- Capability/policy editor.
- Adapter configuration owner.
- Credential broker administrator.
- Audit reader or incident responder.
- Organization/platform administrator.

The authorization service must re-evaluate memberships and role grants when a principal is disabled. Cached permissions or stale JWT claims must not permit starting new operations after the effective timestamp.

### Pending approvals

Approvals issued by a leaver prior to departure must follow policy:
- Completed, immutable approvals may remain as historical evidence.
- Incomplete approvals may expire or require another reviewer.
- If an approver is disabled before an operation applies, policy must determine whether the approval remains valid.
- Never delete old audit events; append revoke/supersede events when needed.

### Policy editors and admin roles

If the leaver was the sole policy or broker administrator, transfer ownership and maintain multiple controlled administrators. Never auto-grant global admin to a replacement; use privileged access workflows, dual control, and audited emergency access.

## 16. Service ownership and orphaned resources

Offboarding must not strip operational accountability from live services. Services keep running after a maintainer leaves; resource owners should be teams or accountable groups rather than a single personal email.

### Before revoking owner permissions

1. Inventory services, repos, packages, dashboards, alerts, and infrastructure owned by that person.
2. Identify primary/secondary owners and eligible receiving teams.
3. Transfer service catalog ownership via a verified workflow.
4. Transfer repo admins, `CODEOWNERS`/branch-protection owners, and release approvals.
5. Update on-call/escalation rotations, incident schedules, and notification targets.
6. Transfer billing/cost ownership, support contacts, and automations.
7. Verify the new owner received access and can fulfill duties.
8. Revoke the old personal permissions once ownership transfer succeeds.

### Orphaned resources do not mean resources to delete

If a service loses its maintainer, resources may still serve traffic or hold critical data. Reassign them to a team/platform lifecycle owner or enter a formal service retirement workflow. Never delete buckets or databases just because an owner account was disabled.

### Shared resources

Resources serve multiple consumers; a leaver may be just one consumer or maintainer. Identify resource owners, consumer lists, dependency graphs, and policies. Removing personal access must never disrupt other teams' workloads.

### Ownership transfer record

~~~yaml
apiVersion: platform.example.org/v1
kind: OwnershipTransfer
metadata:
  transferId: transfer://lifecycle-271/service-invoice
spec:
  previousOwner: user://org/u-73
  newOwner: team://billing-platform
  resourceRefs:
    - service://billing/invoice-api
    - repository://billing/invoice-api
  initiatedBy: lifecycle-orchestrator
  approvedBy: user://org/team-manager-9
  effectiveAt: "2026-12-01T17:00:00Z"
status:
  phase: Verified
~~~

This is an example contract. Both `previousOwner` and `newOwner` must resolve from authoritative registries. Never trust owner fields supplied unilaterally by the leaver or recipient; require acceptance, evidence, and audits.

## 17. Pending operations, worker jobs, and approvals when a principal departs

An operation created while a requester was active may execute after their effective offboarding time. No single default fits every operation; apply policy by risk and ownership.

| State | Handling approach |
|---|---|
| Draft/Preview, no side effects | Expire or require a new requester |
| Awaiting approval | Cancel or reassign to an eligible reviewer |
| Approved, unclaimed | Revalidate grant/owner/policy before execution |
| Claimed, pre-apply | Halt at checkpoint or transfer owner with audit |
| Applying | Stop safely if provider supports; record partial state |
| Provider accepted, unverified | Observe/reconcile; do not assume failure |
| Ready/completed | Preserve result and audit; operational ownership transfers to team |
| `RecoveryRequired` | Assign new recovery owner, keep evidence and dedicated grant |

### Requester departure does not auto-cancel all work

A deployment already approved by a release owner belongs to the team, not solely the initiating engineer. Conversely, unapproved deletions or production permission changes should typically cancel immediately. Encode rules in operation policy by action type rather than letting workers guess.

### Revalidating delegation

- Confirm whether the principal is still active.
- Check whether grantor/approver and ownership remain valid.
- Confirm whether a team owner assumed responsibility.
- Verify target/resource still belongs to the right service/tenant.
- Confirm plan digest, approval, and policy still match.
- Check whether credentials have been issued or must be revoked.
- Assess whether worker lease and provider state can proceed safely.

**Never reassign requester identity by overwriting `requestedBy`.** When a team takes over an operation, record a new transfer/assumption event with clear actor and authority while keeping the original requester in the audit trail.

## 18. Human identities vs. workload identities: revoke the right subject

A leaver is a human principal; live service workloads must not automatically shut down because their creator left the company. However, workload identities owned personally or holding overly broad trust policies need review.

| Identity | Example | Action when creator leaves |
|---|---|---|
| Human principal | SSO account `user-73` | Disable, revoke sessions/tokens |
| Personal credential | User's PAT/SSH/API key | Revoke/rotate |
| Workload identity | `invoice-api` runtime principal | Retain if service stays active and new owner accepts |
| CI automation principal | GitOps deployment identity | Transfer owner, review scope, rotate if needed |
| Bot/service account | Catalog sync bot | Audit team owner and credentials |
| Ephemeral runner identity | Job-specific federated identity | Expires on TTL, revoke active session if needed |
| Shared integration | Webhook/connector | Transfer owner and rotate secret if leaver knew it |

### Never use personal accounts for critical automation

If production deploys depend on one engineer's PAT, offboarding breaks pipelines or leaves ungoverned tokens behind. Migrate to workload federation, app installations, or team-owned service principals with independent lifecycles and audits.

### Workload owners are teams, not original creators

The catalog should record service owner/team, technical contacts, and operational owners. The original creator can remain as provenance, never permanent sole authority. When someone departs, the team keeps operating the service via governed workload identities.

## 19. Idempotency, retries, and partial failures during offboarding

Offboarding spans multiple providers and cannot be treated as an atomic transaction. The IdP may disable cleanly while the Git connector times out; cloud roles may disappear while Kubernetes group sync stays pending.

### Track per-target status

| Status | Meaning |
|---|---|
| `Pending` | Request not yet sent to provider |
| `Requested` | Provider accepted request |
| `Revoked` | Provider confirmed revocation |
| `VerifiedAbsent` | Observed that permissions are no longer active |
| `Expired` | Credential expired naturally, verified |
| `Unsupported` | Provider lacks support for that specific operation |
| `FailedRetryable` | Transient error, safe to retry |
| `FailedPermanent` | Requires human intervention or config fix |
| `ExceptionAccepted` | Approved exception with owner and expiration |

### Safe retries

- Assign each task an idempotency key bound to lifecycle case, subject, and target.
- Repeating membership removal must not break connectors.
- Before retrying, query provider state to check whether a prior call succeeded despite a lost response.
- Never create new accounts/sessions while processing duplicate events.
- Cap retries with exponential backoff and route failures to DLQ/quarantine.
- Log failure reason, provider request ID, attempt count, and next retry.
- Assign an owner and escalation deadline for permanent failures.

### Never equate “API returned 200” with “access is gone”

Providers may return accepted/queued while propagation lags. Connectors must poll or query effective bindings. Where no verification API exists, report `Requested` or `Unknown` rather than `VerifiedAbsent`.

## 20. Reconciliation: detecting orphaned permissions and drift periodically

Event-driven sync reacts quickly yet cannot guarantee consistency alone. Reconcilers must compare desired membership/access against observed provider state.

### Desired state

Derived from HRIS, directory, authorization registry, and lifecycle cases:
- Which principals are active?
- Which teams/groups do they belong to?
- Which roles remain permitted?
- Who holds ownership, approver, and on-call duties?
- Which credentials remain valid or must be revoked?
- Which approved exceptions have not expired?

### Observed state

Queried from provider APIs and inventories:
- Account active/disabled status.
- Effective group memberships.
- Direct role assignments.
- Active sessions/keys where exposed by providers.
- Service and repository ownership.
- Pending approvals and automation owners.
- Cloud/Kubernetes/secret access bindings.

### Drift classification

| Drift | Example | Remediation |
|---|---|---|
| Extra access | Leaver still in Git team | Revoke and verify |
| Missing access | Joiner missing baseline group | Reconcile after confirming active status |
| Stale ownership | Service still owned by leaver | Transfer owner |
| Unknown credential | PAT lacking owner metadata | Quarantine/rotate and investigate |
| Inherited membership | Parent group still grants role | Fix source group and reconcile |
| Unsupported revocation | Provider lacks session revoke API | Track TTL, tighten controls |
| Stale approval | Approver left organization | Re-evaluate pending operations |
| Orphan automation | Pipeline using personal PAT | Migrate to workload identity |

### Reconciliation must never blindly grant new permissions

If observed state lacks a permission, the reconciler may restore it only after confirming desired state and active principal status. On source conflicts or stale events, escalate for review. Specifically, never let an old mover event re-add groups after a newer leaver event has already been recorded.

## 21. Exceptions and temporary access after departure date

Occasionally a handover, investigation, or asset transfer requires temporary post-end-date access. This is a sensitive exception requiring dedicated authority.

### A controlled exception

- Business justification and ticket/incident reference.
- Authorized accessing principal and accountable sponsor.
- Exact resource, action, tenant/environment, and data scope.
- Explicit start/end times with no auto-renewal.
- Step-up authentication, monitored sessions, or supervised access if needed.
- Independent approval per risk tier.
- Full audit of every access and change.
- Automatic revocation and evidence upon expiration.

### Prefer transferring to the new owner

To retrieve code, runbooks, or operational context, access can normally transfer to the manager or team owner through standard workflows. Never leave a leaver's account active solely for handover. If forensic access to devices/accounts is needed, follow dedicated controlled investigation procedures.

### Never use exceptions to restore broad access

A temporary grant to read one repository must never turn into org-wide membership. Exceptions must attenuate rights, enforce tight scope and expiration, and prohibit re-delegation unless explicitly permitted.

## 22. Break-glass when the IdP or lifecycle connector fails

If the IdP is down or a revocation connector breaks, teams may need manual intervention to cut off access. Break-glass requires an independent path not wholly dependent on the failing system.

### Emergency disable procedure

1. Establish an active incident and the responder's authority.
2. Identify the principal via stable ID and trusted workforce source.
3. Use an emergency admin path protected by MFA/dual control per policy.
4. Disable the principal or strip critical roles at target providers.
5. Revoke sessions, tokens, and credentials supported by each provider.
6. Record evidence, operator, target, command/result, and timestamps.
7. Reconcile once systems recover.
8. Revoke emergency access and complete a post-incident review.

### Boundaries

Break-glass must never delete audits, transfer owners arbitrarily, or destroy a leaver's live resources. If source status cannot be verified, block new high-risk access and escalate rather than fabricating HR status.

### Manual changes must reconcile back into desired state

If an admin removes a role directly in the cloud console, the lifecycle orchestrator must record it and update evidence. Otherwise the next reconciliation pass might restore the role from stale desired state. Link every manual action to the lifecycle case/incident.

## 23. Audit trail and offboarding completion evidence

A lifecycle case must prove **who decided**, **which systems received commands**, and **that effective permissions actually disappeared**.

~~~text
workforceEventRef + sourceRevision
  -> subjectPrincipalRef + effectiveAt
  -> lifecycleCaseId + policyVersion
  -> IdP disable + session/token revocation evidence
  -> directory/group membership changes
  -> downstream provider target + revoke request IDs
  -> effective access verification result
  -> ownership transfer + acceptance evidence
  -> pending operation disposition
  -> exceptions + expiry + responsible owner
  -> final completion decision + residual access report
~~~

### Per-target evidence

| Field | Meaning |
|---|---|
| Subject principal | Whose permissions are being revoked |
| Source event/revision | Authoritative workforce event |
| Lifecycle case | End-to-end correlation ID |
| Target system | Git, cloud, Kubernetes, secrets, CI/CD |
| Binding/token reference | Specific permission or credential |
| Action/result | Disable, revoke, remove, expire, transfer |
| Verification | Observed absence of effective access |
| Residual risk | Unexpired token TTL, unsupported provider, pending propagation |
| Owner/exception | Who owns follow-up |
| Timestamp/provider request ID | Investigative evidence |

### Explicit completion statuses

- `COMPLETED`: all mandatory controls verified.
- `COMPLETED_WITH_EXCEPTIONS`: approved residual access remains, with owner and expiry.
- `PENDING`: provider propagation or retries still in progress.
- `BLOCKED`: missing source authority, owner acceptance, or approval.
- `FAILED`: permanent error requiring intervention.

Never hide unverified targets behind a single `offboarded=true` boolean.

### Protecting audits and privacy

Never log raw tokens, passwords, private keys, or secret values. Retain only minimal HR metadata needed for lifecycle and audits; restrict access to sensitive termination reasons or HR details. Follow retention and deletion policies per applicable law.

## 24. Threat model: lingering access paths after departure

| Risk | Scenario | Control |
|---|---|---|
| **SSO-only offboarding** | IdP disabled while PATs still work | Token inventory and provider revocation |
| **Stale groups** | SCIM update dropped | Periodic reconciliation |
| **Nested groups** | Direct membership removed while parent group retains role | Effective membership evaluation |
| **Direct grants** | Cloud role assigned outside groups | Direct assignment inventory |
| **JWT residual** | Offline token remains valid until expiry | Short TTL / introspection / revocation |
| **Active cloud sessions** | Role binding removed while session lives on | Provider session revoke / TTL tracking |
| **Personal automation** | CI runs on leaver's PAT | Workload identities and owner transfers |
| **Orphan ownership** | Service/repo has sole departed owner | Transfer / backup owners |
| **Stale approvals** | Leaver approved a pending apply | Revalidate approver and policy |
| **Queue replay** | Old mover event re-adds group after leaver | Source revisions / state machine |
| **Resource deletion** | Cleanup destroys service because owner disabled | Separate identity lifecycle from resource lifecycle |
| **Secret exposure** | Leaver could read shared secrets | Access logs / risk-based rotation |
| **Manual drift** | Admin revokes manually, reconciler re-adds | Sync manual actions into desired state |
| **Unsupported provider** | Provider lacks token/session revoke API | Exception, TTL, compensating controls |
| **Break-glass misuse** | Emergency admin grant never expires | TTL, dual control, audit, revocation |
| **Audit gap** | Unknown which connectors processed | Per-target evidence and completion gate |

### Invariants to prove

- Leavers cannot log in or initiate new access after effective disable per policy.
- Zero active group, direct, or resource grants remain outside approved exceptions.
- Non-revocable tokens/sessions carry tracked residual TTLs and owners.
- Services and workloads keep running under team ownership without human credentials.
- Pending operations have explicit dispositions and never bypass policy via stale requesters/approvals.
- Stale events cannot re-enable or restore memberships.
- Lifecycle cases close only once per-target evidence passes or exceptions are approved.

## 25. Testing: joiner, mover, and leaver

Tests must cover source events, mappings, downstream providers, and effective access. Use sandbox principals and fixtures—never test revocations against real production accounts.

### Lifecycle event matrix

| Case | Scenario | Expected outcome |
|---|---|---|
| L01 | Active joiner with valid team | Principal and baseline access created properly |
| L02 | Joiner before start date | Early access withheld per policy |
| L03 | Joiner event from wrong issuer | Rejected; nothing provisioned |
| L04 | Duplicate joiner event | Idempotent; no duplicate accounts/groups |
| L05 | Mover from team A to B | B added, A reviewed/removed per transfer policy |
| L06 | Mover with overlap grant | Grant carries owner and expiry |
| L07 | Late mover event with older revision | Does not overwrite newer state |
| L08 | Leaver event newer than mover | Disabled; old event never re-enables |
| L09 | Duplicate leaver event | No errors or repeated side effects |
| L10 | HRIS unavailable | Never guesses active; holds pending/blocked |
| L11 | Leaver missing email, has stable ID | Resolves exact principal |
| L12 | Email recycled to new hire | No accidental rights/audit transfer |

### Revocation and ownership matrix

| Case | Scenario | Expected outcome |
|---|---|---|
| R01 | IdP account disable succeeds | New logins blocked |
| R02 | Refresh token family revoked | No new access tokens issued |
| R03 | Active PAT found | Connector revokes or opens tracked exception |
| R04 | Git nested group retains membership | Effective access scan catches it |
| R05 | Direct cloud role grant | Removed and verified absent |
| R06 | Non-revocable active cloud session | Residual TTL/owner recorded |
| R07 | Direct Kubernetes `ClusterRoleBinding` | Subject removed and verified |
| R08 | Secret values previously readable by leaver | Risk-based rotation, not only ACL removal |
| R09 | Service with leaver as sole owner | Transferred to team/backup owner |
| R10 | Leaver owned bot/CI pipeline | Ownership and workload identity transferred |
| R11 | Pending production approval | Re-evaluated/reassigned per policy |
| R12 | Approved job not yet applied | Delegation and ownership revalidated |
| R13 | Job currently applying | Checkpoints / partial-state recovery |
| R14 | Multi-consumer shared resource | Resource preserved; other workloads unaffected |
| R15 | Provider revoke times out after succeeding | Queries state, retries idempotently |
| R16 | Provider lacks revoke API | Exception with owner, expiry, compensating controls |
| R17 | Manual console revocation | Reconciler does not re-add permissions |
| R18 | Exception expires | Automatically revoked and verified |
| R19 | Break-glass used | Audited, alerted, expired, post-reviewed |
| R20 | Closing lifecycle case with pending targets | Completion gate rejects |

### Zero unintended side-effect tests

- Leaver events never delete repositories, databases, or services.
- Mover events never restore access for an already-disabled leaver.
- Removing a user from a team never deletes workload `ServiceAccount`s.
- Retries never duplicate ownership transfers or flood notifications.
- Service ownership transfers only with valid new-owner acceptance.
- Zero tokens/secrets written to audits.
- Lifecycle cases never show `Completed` while mandatory targets remain unverified.

## 26. Rollout roadmap for membership synchronization

### Phase A — Inventory and ownership

- List HRIS/IdP/directory sources and downstream providers.
- Gather group mappings, direct grants, token types, and service ownership.
- Identify connector owners, API coverage, and revocation semantics.
- Standardize stable principal IDs and lifecycle event schemas.
- Classify targets by criticality and revocation SLA.

**Output:** Identity/access inventory and coverage matrix.

### Phase B — Lifecycle orchestration

- Build joiner/mover/leaver workflows and state machines.
- Validate event sources, revisions, effective dates, and deduplication.
- Persist lifecycle cases and per-target tasks.
- Integrate SCIM/webhooks for supported providers.
- Build retries, DLQs, alerts, and manual exception workflows.

**Output:** Auditable, retryable event processing.

### Phase C — Revocation, transfers, and verification

- Implement IdP disable and session revocation.
- Revoke downstream groups, direct grants, tokens, and credentials.
- Transfer service ownership, approvals, and on-call duties.
- Handle pending operations and workload identities.
- Reconcile effective access, evidence, and residual risk.

**Output:** Offboarding governed by per-target completion gates.

### Phase D — Operations and continuous improvement

- Rehearse emergency leavers and provider outages.
- Audit orphaned rights, long-lived PATs, shared admins, and personal automations.
- Measure revocation latency, stale access, and case completion.
- Periodically review exceptions and connector coverage.
- Update onboarding, mover, and offboarding guides for teams.

**Output:** Continuously governed access lifecycles instead of ad-hoc incident cleanup.

## 27. Developer experience: making granted and revoked access easy to understand

The IDP must not expose sensitive HR reasons to coworkers, yet must clearly communicate when permission changes impact active workflows.

### Helpful details for users and managers

- Current team memberships and access packages.
- Which permissions will change and when.
- Service/resource ownership needing transfer.
- Pending approvals/operations needing reassignment.
- Remaining access exceptions and expiration dates.
- Handover contacts and receiving owners.

### Suggested status codes

| Code | Meaning |
|---|---|
| `LIFECYCLE_EVENT_PENDING` | Verifying authoritative source event |
| `IDENTITY_DISABLED` | New logins blocked |
| `SESSION_REVOCATION_PENDING` | Revoking active sessions/tokens |
| `DOWNSTREAM_REVOKE_PENDING` | Some providers have not yet confirmed revocation |
| `OWNERSHIP_TRANSFER_REQUIRED` | Service/resource owner transfer needed |
| `OPERATION_REVIEW_REQUIRED` | Pending operation needs revalidation |
| `RESIDUAL_ACCESS_TRACKED` | Tracked TTL/exception access path remains |
| `COMPLETED_WITH_EXCEPTIONS` | Mandatory controls closed; owned/expiring exceptions remain |

### Avoid making permission loss feel arbitrary

When a mover switches teams, the portal can explain that an old role expired and offer an access-request link for the new service. For leavers, route HR-sensitive notifications strictly to authorized parties—never broadcast termination reasons or personal data on shared dashboards or public audits.

## 28. Measuring membership sync and offboarding quality

| Metric | Meaning | How to use |
|---|---|---|
| **Disable latency** | From effective time to IdP disable | Measure initial responsiveness |
| **Downstream revoke latency p95** | Until provider permissions verify absent | Spot slow connectors |
| **Residual token lifetime** | Remaining validity of live tokens/sessions | Shorten TTLs or add revocation |
| **Offboarding completion time** | Until lifecycle case reaches completion | Measure end-to-end execution |
| **Stale membership count** | Group memberships outside desired state | Prioritize remediation |
| **Direct grant coverage** | Share of providers inventorying direct assignments | Assess detection coverage |
| **Orphaned ownership count** | Services/repos/resources lacking active owners | Trigger ownership transfers |
| **Personal automation count** | Pipelines/bots relying on personal creds | Migrate to workload identities |
| **Event lag/out-of-order rate** | Delayed or out-of-order events | Harden sources and queues |
| **Reconciliation drift rate** | Divergence between desired and observed access | Catch connector/mapping bugs |
| **Exception age** | Age of active access exceptions | Revoke or re-approve |
| **False reactivation incidents** | Leavers re-enabled by stale events | Strengthen revision guards |
| **Pending operation disposition time** | Time to resolve leaver-initiated jobs | Prevent orphaned executions |
| **Connector verification coverage** | Share of targets with real absence evidence | Disclose residual risk |

Never inflate completion metrics by marking unverified targets as revoked. Distinguish disable speed, revocation requests, verified absence, and approved exceptions.

## 29. Practical scenario: engineer transfers teams and then departs

Engineer Lan starts on team billing as maintainer of `invoice-api`, approver for staging changes, and owner of a GitOps pipeline using her personal PAT. Lan transfers to analytics on day 1; three weeks later her contract ends. Meanwhile, a production deployment is `AwaitingApproval` and a database migration has been claimed by a worker.

### Conditions to handle

- HRIS emits a mover event followed by a leaver event.
- Directory added Lan to analytics, while Git team billing never removed her.
- Service catalog still lists Lan as owner of `invoice-api`.
- The GitOps pipeline uses Lan's PAT.
- Cloud IAM holds both direct and group role grants.
- Kubernetes has a `ClusterRoleBinding` targeting the billing group.
- Production approval is still pending.
- Migration worker claimed the operation, not yet applied.

### How to handle

1. Use `sourceRevision` to establish the leaver event is newer and block the old mover event from re-enabling the principal.
2. Disable the IdP account, revoke sessions/refresh tokens, and stop token issuance.
3. Remove group and direct grants across Git, cloud, and Kubernetes; query effective access after propagation.
4. Revoke the PAT and migrate the pipeline to a team-owned workload identity.
5. Transfer service ownership, repo admin, on-call shifts, and billing contacts to billing/platform owners.
6. Reassign the pending production approval to an active policy-valid reviewer; do not assume Lan approved it.
7. For the claimed migration pre-apply: revalidate requester, grant, and owner; team owner may assume responsibility via an audited transfer event if policy permits, otherwise cancel/replan.
8. Reconcile every target, track non-revocable tokens/sessions under owned expiring exceptions.
9. Close the lifecycle case only once mandatory controls verify complete.

### Expected outcome

Lan can no longer sign in or start new operations. `invoice-api` and the GitOps pipeline keep running under team/workload identities. The production deployment has a valid approver. The migration never proceeds on stale requester/grant credentials without revalidation. Audits preserve Lan's historical requests/approvals without misattributing actors or erasing records.

## 30. Acceptance checklist: synchronized memberships and revoked leaver access

- [ ] HRIS, IdP, directory, service catalog, and authorization service have explicit per-domain authority.
- [ ] Principals use stable IDs bound to issuer/tenant; email is never the sole key.
- [ ] Joiner, mover, and leaver have distinct workflows, effective times, and policies.
- [ ] Lifecycle events carry source authentication, schema/version, event ID, and revision/sequence.
- [ ] Duplicate and out-of-order events cannot re-enable a terminated principal.
- [ ] SCIM/provider semantics for deactivation, deletion, group removal, and token revocation are verified.
- [ ] Event-driven sync pairs with periodic reconciliation.
- [ ] Desired state and observed provider state are tracked separately.
- [ ] Leaver disable blocks logins and token issuance ahead of longer-running cleanup.
- [ ] Sessions, refresh tokens, PATs, SSH keys, API keys, and app grants have inventories, owners, and expirations.
- [ ] Non-revocable tokens carry residual TTLs, risk owners, and compensating controls.
- [ ] Direct grants, nested groups, resource policies, and active cloud sessions are inspected.
- [ ] Git, cloud, Kubernetes, secret stores, CI/CD, and SaaS connectors implement revoke/verify contracts.
- [ ] Service/repository/resource ownership transfers before stripping personal owner rights.
- [ ] Orphaned resources are never deleted solely because an owner account was disabled.
- [ ] Workload identities are separated from human identities and persist/transfer under team ownership.
- [ ] Personal automations/PATs are replaced with owned, lifecycle-managed workload identities.
- [ ] Pending approvals and operations are revalidated, canceled, or transferred per risk policy.
- [ ] Historical `requestedBy` and audit trails are never overwritten to swap original initiators.
- [ ] Revocations/retries are idempotent with backoff, DLQs, and provider verification.
- [ ] Manual break-glass changes sync back into lifecycle cases and desired state.
- [ ] Exceptions require justification, grantor, scope, owner, TTL, approval, and auto-revocation.
- [ ] Audits capture source event, subject, lifecycle case, targets, revoke results, verification, and residual risk.
- [ ] Zero raw tokens, passwords, private keys, or secrets appear in audits.
- [ ] Completion gates distinguish `Completed`, `CompletedWithExceptions`, `Pending`, `Blocked`, and `Failed`.
- [ ] Tests cover joiner/mover/leaver, duplicates/out-of-order, direct grants, token residuals, and ownership transfers.
- [ ] Tests verify live valid workloads/resources are not deleted and zero new access works post-disable.
- [ ] Metrics track disable/revoke latency, stale access, orphan ownership, exceptions, and connector coverage.
- [ ] Managers and service owners have clear handover and access-request procedures.

### Conclusion

**Synchronizing membership changes and revoking access upon offboarding** is an end-to-end lifecycle discipline spanning HRIS, IdP, directory, IDP, and downstream providers. Disabling SSO blocks only one entry point; access can linger in nested groups, direct grants, tokens, sessions, SSH keys, CI pipelines, and ownership metadata.

A trustworthy IDP requires **clear sources of truth, joiner/mover/leaver workflows, versioned events, idempotent SCIM/connectors, effective-access reconciliation, session/token revocation, ownership transfers, pending-operation review, expiring exceptions, and per-target audits**. With these controls, organizations revoke personal access on time, keep services and workloads running under accountable teams, and prove exactly what was revoked, what residual risk remains, and who owns it.
