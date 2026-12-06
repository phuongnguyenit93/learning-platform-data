# Distinguishing Authentication, Authorization, and Action Policy Checks

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is an internal product helping developers discover services in the service catalog, create services from templates, provision resources, and deploy via self-service APIs/paved roads. The system must be convenient for developers while protecting the organization when a request leads to real changes on the cloud, Kubernetes, or data services.

## 1. The problem: already logged in, yet still not allowed to perform the action

Suppose developer **Lan** is signed in to the developer portal via corporate SSO. Lan belongs to the **billing** team, can view the `invoice-api` service, and wants to do three things:

1. View staging environment details and create a preview scaling compute up.
2. Create a database in production for a service she owns.
3. Delete an object storage bucket holding financial data to reclaim an old environment.

All three requests come from the same authenticated user, yet they cannot be governed by the same `if user.loggedIn then allow` check. For the first action, Lan may be permitted if she holds the right role. For the second, Lan may hold permission to **request** it, yet still require approval, quota, and network/data policies. For the third, even though Lan is the service owner, retention or a legal hold may block deletion.

Three separate questions must be answered:

- **Authentication (AuthN):** Who is making the request, and is the identity proof trustworthy in this context?
- **Authorization (AuthZ):** Which actions is that principal allowed to perform on which resources and scopes?
- **Action policy checks:** Does the specific action satisfy mandatory conditions on risk, data, environment, budget, infrastructure changes, approval, and current system state at execution time?

**Action policy is often part of the broader authorization process**, not necessarily a separate microservice. Separating these three questions in design ensures no single “login success” or broad role can bypass resource guardrails.

### Learning objectives

After this lesson, learners will be able to:

1. Specify the inputs, evidence, and outputs of AuthN, AuthZ, and action policy evaluation.
2. Distinguish human identity, workload identity, request permissions, and backend execution permissions.
3. Design a portal/CLI/API → policy → plan → approval → apply → verify flow with condition revalidation.
4. Model principal, action, resource, environment, and context into auditable decisions.
5. Classify 401/403 errors, policy denials, approval required, and backend statuses without conflating them.
6. Handle stale source data checks, ownership changes, stale plans, and race conditions.
7. Build test matrices, runbooks, and metrics evaluating both security and developer experience.

## 2. Comparison table of the three control layers

| Aspect | Authentication (AuthN) | Authorization (AuthZ) | Action policy checks |
|---|---|---|---|
| Question | “Who is calling?” | “What may this person/automation do on this target?” | “Is the proposed operation valid and safe under current policy?” |
| Inputs | Token, session, issuer, credential, workload assertion | Principal, role/binding, group, ownership, action, scope | Desired change, plan, cost, quota, data class, environment, actual state, approval |
| Evidence | Token/session verification result, identity source | Binding/membership, policy version, resource ownership | Policy decision, diff, required controls, observed resource, approval artifact |
| Result | Authenticated / unauthenticated | Allow / deny; may allow requesting while requiring approval | Allow / deny / approval required / needs verification per contract |
| Denial example | Token with wrong issuer or expired | User in team A modifies team B's resource | Creating a public bucket against baseline; deleting data under retention |
| Timing | On access/API call, on session create/refresh | Every sensitive action and when target/context changes | Preview, pre-apply, and reconcile/verify |
| Operators | Identity/security + platform | Platform security, team owners, authorization service | Platform capability owners, security, data/compliance, finance |
| Cannot replace | Roles and policies | Token signatures and retention policies | Subject authentication, target-level authorization |

Example output:

~~~text
AUTHN: PASS
  principalRef = user://org/u-73
  issuer       = organization-idp
  session      = active

AUTHZ: ALLOW_REQUEST
  action       = resource.provision.request
  resource     = service://billing/invoice-api
  environment  = production
  binding      = service-resource-requester

ACTION_POLICY: APPROVAL_REQUIRED
  reason       = PROD_DATABASE_REVIEW
  conditions   = quota check + private network + backup policy
  next         = create plan and request independent approval
~~~

This is a logical illustration, **not a log containing real tokens or user data**.

### An easy-to-remember analogy

- **AuthN:** Is the badge holder accurately identified as an employee?
- **AuthZ:** Do the badge and role permit entering that specific server room?
- **Action policy:** Even for someone allowed in the room, may they shut down the system during business hours, without a plan, while data is backing up, or without approval?

The analogy clarifies the layers, though it does not replace explicit API and resource-level checks.

## 3. Where does identity sit and what types of principals exist?

The word “user” can refer to a person, a CI job, an agent, or a service. An IDP must classify **principals** because they carry different trust sources and permissions.

| Principal | Example | Typical verification method | Appropriate permissions |
|---|---|---|---|
| **Human interactive** | Developer in portal | Enterprise SSO via OIDC/SAML, app session | Self-service permissions scoped to team/resource |
| **Human CLI** | Developer running commands | OIDC authorization code/PKCE or device flow | Resource-scoped API permissions, no cloud passwords |
| **CI/GitOps workload** | Pipeline from approved repository | Workload identity federation or verified assertion | Submit desired revisions/deploy requests for repo/ref |
| **Platform controller** | Template engine, catalog syncer | Platform-managed service identity | Functional actions within restricted namespaces |
| **IaC execution runner** | Provisioner executing plans | Short-lived scoped provider identity/credential | Execute only already-authorized operations |
| **Application workload** | Running `invoice-api` | Runtime workload identity | Read/write bound resources; no arbitrary provisioning |
| **Emergency operator** | Operator handling an incident | Controlled auth/step-up and JIT grant | Privileged access bounded in scope and TTL |

**A `ServiceRef` in the catalog is not authentication proof.** A client sending `serviceRef: service://billing/invoice-api` does not thereby become that service's workload. The authenticated principal must be checked against actual permissions and resources.

### Stable identity should not rely on email

For OIDC, `issuer + subject` is usually the basis for mapping an external user to an internal principal ID; the tenant/issuer must be verified. Email and display name are mutable or reusable attributes. For SAML, define a durable NameID or identifier per the federation contract.

Migrating from one organizational IdP to another can change external subjects. Account linking must follow a verified, audited workflow—never merge two accounts solely because their emails match.

### Validity lifetimes span multiple layers

A human may still hold a portal session, an access token may have expired, a role binding may have been revoked, and directory membership may just have changed. **Valid AuthN initially does not guarantee AuthZ remains valid later.** Action policy can also change due to updated resource state, quotas, or new legal holds.

## 4. Trust boundaries from the portal to cloud backends

Several vulnerabilities arise from treating all internal network requests as trusted or assuming reverse-proxy authentication suffices.

~~~mermaid
flowchart TD
    DEV["Developer browser / CLI"] --> ENTRY["Portal BFF / API gateway"]
    ENTRY --> AUTHN["Verify session/token + principal"]
    AUTHN --> AUTHZ["Resolve target + evaluate roles/ownership"]
    AUTHZ --> POLICY["Action policy, quota, data, risk"]
    POLICY --> PLAN["Trusted plan + digest"]
    PLAN --> APPROVE["Approval when required"]
    APPROVE --> ORCH["Operation orchestrator"]
    ORCH --> RECHECK["Revalidate AuthZ, policy, plan/state"]
    RECHECK --> RUNNER["Scoped IaC / API / K8s runner"]
    RUNNER --> PROVIDER["Cloud / cluster / managed service"]
    PROVIDER --> OBS["Observe actual state + conditions"]
    OBS --> INV["Resource inventory + service catalog"]
    ORCH --> AUDIT["Operation + decisions + audit"]
~~~

This diagram illustrates **logical responsibilities**, not a requirement that every step be a separate microservice.

### Four places to enforce decisions

1. **Browser/CLI:** suggests available actions, assists with access requests, and displays errors. Never the final gate.
2. **Platform API / gateway:** authenticates principals, resolves targets, evaluates entitlements, and rejects invalid requests.
3. **Orchestrator/runner:** accepts only signed/bound authorized operations; rechecks revisions, policies, and rights before executing.
4. **Cloud/Kubernetes backend:** enforces least-privilege credentials and network controls to limit blast radius if upper layers fail.

A platform may separate PDP and PEP: the **PDP** evaluates policies, while the **PEP** enforces decisions. **PIPs** supply trusted attributes like directory and inventory; the **PAP** manages policies. Yet if a runner has a side channel accepting raw cloud commands bypassing the PEP, API denials become purely cosmetic.

### Never trust arbitrary identity headers

A request sending `X-User: admin@company.example` from an untrusted client has zero authentication value. If a gateway forwards identity headers to a backend, trust boundaries must guarantee only the gateway can set/modify those headers, the backend cannot be called directly bypassing the gateway, and the values are verified.

## 5. Authentication: identity proof must be checked for its exact purpose

For modern portals, organizations typically use OIDC; older applications may use SAML. In both cases, the IDP acts as **Relying Party/Service Provider** and never trusts a user field sent by the browser.

### OIDC, OAuth 2.0, and token purpose

- **OIDC ID token:** supplies login authentication details to the intended client; must not be used by default to call all resource APIs.
- **OAuth access token:** serves access to an API/resource server with appropriate audience and granted scopes.
- **Refresh token:** credential for obtaining new tokens per client/IdP conditions; requires dedicated protection and rotation/revocation.
- **Session cookie:** may maintain the portal session; cookies require their own protections.

**Having a JWT does not automatically establish trust.** APIs must verify signature, accepted algorithms, issuer, audience, expiration, and token-type conditions—avoid decoding payloads and trusting a `role` field. Access token scopes may permit calling an endpoint category while still requiring per-resource authorization.

### Conceptual portal login flow

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant P as Portal/BFF
    participant ID as Organization IdP
    participant A as Platform API
    U->>P: Open page requiring authentication
    P->>P: Generate state/nonce/PKCE context
    P-->>U: Redirect to IdP
    U->>ID: Sign in, MFA per policy
    ID-->>U: Authorization code + state
    U->>P: Callback
    P->>P: Validate state and callback
    P->>ID: Exchange code + PKCE verifier
    ID-->>P: Token response
    P->>P: Validate ID token and create portal session
    U->>P: Request resource creation
    P->>A: Call API using valid token/delegation mechanism
    A->>A: Validate AuthN then AuthZ/policy on target
    A-->>P: Decision/operation
    P-->>U: Display result
~~~

**PKCE, state, and nonce serve distinct purposes**: protecting code exchange, tying requests to callbacks, and binding ID tokens to login sessions in OIDC flows. Use vetted libraries/connectors—never hand-roll auth protocols with string manipulation.

### SAML carries its own evidence

The SP must validate response/assertion signatures against trust configuration, issuer, audience, recipient/ACS, time conditions, request correlation where applicable, and replay protection. A SAML assertion with a valid-looking email is insufficient without verifying the full trust chain. XML signature wrapping and metadata/certificate rotation must be handled by vetted libraries.

## 6. Authentication for CLI and automation should not mimic browsers

Developer CLIs and CI runners operate in different contexts.

### Interactive CLI

A CLI can use authorization code + PKCE via browser or OAuth device authorization when callbacks are inconvenient. Never prompt employees for their IdP password inside the CLI, and never issue an unbounded, all-powerful personal access token “for simplicity.”

The CLI should store tokens in appropriate credential storage and avoid printing them to terminal output, shell history, or logs. Provide a `whoami` command displaying the principal, organization, and redacted token/permission summary so developers know which identity is active.

### Automation

CI/GitOps should use workload federation, verified repository/ref/environment identities, or scoped, lifecycle-managed credentials when federation is not yet supported.

| Task | Identity | Do not confuse with |
|---|---|---|
| Developer browsing portal | Human principal | SSO session does not grant cloud admin |
| CI submitting deployment request | CI workload principal | Repo owner is not automatically approval authority |
| IaC runner provisioning bucket | Scoped executor identity | Runner credentials are not developer permissions |
| Application reading bucket | Workload runtime principal | `ServiceRef` is not an access token |
| Security reviewing audit | Auditor principal | Audit read rights do not permit apply |

A CI job holding a valid token from a branch disallowed from production deploys can result in **AuthN PASS, AuthZ DENY** or a release policy rejection. Exact categorization depends on how the platform defines permissions vs. policies; what matters is never equating a valid token with a valid deployment.

## 7. Authorization: principal–action–resource–context

A standard authorization query should be represented as a structured tuple:

~~~text
subject  = user://org/u-73
action   = resource.provision.request
resource = environment://billing/invoice-api/production
context  = {
    capability: "managed-database",
    requestedProfile: "production-standard",
    requestedAt: "...",
    source: "developer-portal"
}
decision = evaluate(subject, action, resource, context)
~~~

**Principal** is proven by AuthN. **Action** should be a meaningful product permission, not just HTTP `POST`. **Resource** must be resolved via stable IDs and authoritative sources—never trust arbitrary client-supplied paths/IDs. **Context** requires trustworthy attributes for policy evaluation.

### RBAC, ABAC, and ownership relationships

- **RBAC:** users holding `environment-maintainer` may preview/update certain actions.
- **ABAC:** environment, data classification, quota, step-up freshness, and time windows are evaluated as conditions.
- **ReBAC/ownership:** user belongs to the team owning the service; resources carry verified owner/consumer links and scopes.

Decisions typically combine all three. Avoid creating thousands of roles like `billing-prod-db-operator-2026` when generic roles, properly scoped bindings, and environment/data guardrails suffice.

### Examples of non-inherited permissions

| Role/relationship | Permitted | Must not infer |
|---|---|---|
| Developer on billing team | View permitted service details | Delete any billing resource |
| Maintainer of `invoice-api/staging` | Update staging compute within contract | Administer production |
| Team owning service using shared DB | Request access binding | Delete data team's shared DB |
| IaC operator | Troubleshoot runners within scope | View all customer data |
| Security auditor | View scoped evidence | Directly edit IAM policies |
| Resource requester | Submit database creation request | Self-approve and execute outside policy |

**Control-plane permissions** must not automatically translate into **broad IAM rights on cloud backends**. Runners execute controlled operations using separate automation identities.

## 8. Action policy checks: which requests pass basic permissions?

Basic authorization may allow a developer to request object storage. Yet **action policy** decides whether creating that specific storage bucket may proceed.

For example, the platform enforces rules such as:

- Production storage holding sensitive data must be encrypted and private-only.
- Resources must reside in permitted regions under data residency rules.
- Team quota must suffice; cost previews must not hide major line items.
- Production databases require suitable backup/restore profiles and approval if required by risk tier.
- Resources cannot be deleted while retention or legal holds prohibit it.
- Changes risking replacement require a concrete plan and policy recheck.
- Public network exposure requires security review or is barred by data class.
- Conflicting operations on the same resource must wait for locks/queues and re-evaluate.

These checks **do not merely inspect a user's role**; they validate the **operation together with current system state**.

### Distinguishing mandatory policies, approvable conditions, and technical constraints

| Type | Example | Appropriate outcome |
|---|---|---|
| **Hard guardrail** | Financial resource cannot be public | Deny; cannot be approved via self-declared request |
| **Approval gate** | Deleting production resource eligible by retention | `ApprovalRequired` before apply |
| **Quota/capacity** | Request exceeds allocated quota | `Reject`/`RequestQuotaIncrease` per workflow |
| **Data lifecycle** | Retention or legal hold active | `Deny`/`DeferredDeletion`, record reason |
| **Implementation constraint** | Region/profile lacks required feature | `CapabilityNotSatisfied` |
| **State/concurrency** | Plan built on stale state or resource locked | `StalePlan`/`WaitingForLock`/replan |
| **Security verification** | Cannot confirm private access took effect | `NeedsVerification`; do not mark Ready |

**Approval is not a mechanism to erase every hard guardrail.** If policy forbids moving data out of region, an ordinary approver cannot “approve an exception” with one click unless an authorized, compliant policy-exception workflow exists.

## 9. Multi-state decisions and enforcement points

Not every policy evaluation yields a binary allow/deny. For asynchronous workflows, record a clear set of **semantically distinct outcomes**.

| Logical outcome | Meaning | Next step |
|---|---|---|
| `UNAUTHENTICATED` | Principal not proven | Login/refresh per protocol |
| `AUTHZ_DENIED` | Principal lacks permission on target/action | Create no side-effecting operation |
| `POLICY_DENIED` | Action violates a mandatory guardrail | Explain condition; do not apply |
| `APPROVAL_REQUIRED` | Permitted to request; lacks approval | Generate preview and start approval workflow |
| `NEEDS_VERIFICATION` | Attributes/observed state insufficiently reliable | Reconcile or review; do not fail-open |
| `WAITING_FOR_LOCK` | Valid operation waiting on contention | Queue per scope; replan when turn arrives |
| `ALLOW_TO_PLAN` | Permitted to generate preview; not yet apply | Run safe plan |
| `ALLOW_TO_APPLY` | Permissions, policy, approval, plan still valid | Hand off to runner to execute |
| `EXECUTION_FAILED` | Backend failed to achieve result | Controlled recovery/retry |
| `VERIFIED_READY` | Actual conditions confirmed | Publish resource as usable |

These outcomes are a **suggested internal state model**, not mandatory enums from OAuth/OIDC. Critically, never use a single `authorized: true` field to stand in for approval, quota, plan validity, and provider readiness.

### Decisions must be enforced

The PDP can return `DENY`, yet if PEPs do not enforce it across the API and runner, the decision is meaningless. All write paths—portal, CLI, GitOps, webhooks, and operator recovery—need matching trust boundaries. Runner privileges must never bypass control-plane decisions.

## 10. Full diagram: production database creation request

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant API as Platform API/PEP
    participant DIR as Identity/Group Authority
    participant CAT as Catalog/Inventory
    participant PDP as AuthZ/Policy PDP
    participant PLAN as IaC Planner
    participant APP as Approval Service
    participant RUN as Scoped Runner
    participant CL as Cloud Provider
    U->>API: Create database(prod, serviceRef)
    API->>API: AuthN token/session validation
    API->>DIR: Principal active? teams/roles?
    DIR-->>API: Verified attributes + version
    API->>CAT: Resolve service owner/environment
    CAT-->>API: Target details + resource version
    API->>PDP: Action=resource.request, principal, target
    PDP-->>API: Allow to plan + requirements
    API->>PLAN: Validate capability, quota, preview
    PLAN-->>API: Plan digest + cost/risk + state context
    API->>PDP: Evaluate action policy on exact plan
    PDP-->>API: ApprovalRequired
    API->>APP: Create approval bound to plan digest
    APP-->>API: Approved by authorized reviewer
    API->>API: Revalidate requester, target, policy, plan
    API->>RUN: Execute scoped approved operation
    RUN->>CL: Apply with limited backend identity
    CL-->>RUN: Provider result
    RUN-->>API: Observed state + resource references
    API-->>U: Operation status + verified conditions
~~~

Planning and approval steps can have their own stateful operations. **It is not required to hold an IaC state lock throughout the entire approval wait.** When ready to apply, revalidate the plan/state and permissions. If a backend lacks detailed planning, disclose that limitation and route to an appropriate review process.

### Three distinct results within a single request

1. **AuthN PASS:** the user is authenticated as who they claim to be.
2. **AuthZ ALLOW_TO_REQUEST:** the user has permission to request databases on their team's service.
3. **Action policy APPROVAL_REQUIRED:** production databases carry approval and backup conditions.

Once a reviewer approves that exact plan, the system may transition to `ALLOW_TO_APPLY`, yet it is **still not `Ready`**. The resource must be created and verified against policy and connectivity conditions.

## 11. Trusted attribute sources: never accept unverified policy inputs from clients

An authorization engine must know where every attribute comes from, who may modify it, and whether it is fresh enough.

| Attribute | Authoritative source | Never trust directly |
|---|---|---|
| Human principal | Verified IdP/session/token and internal principal mapping | `userId` in JSON request |
| Group membership | Directory/SCIM/IdP with issuer, group ID, and freshness | `groups=["platform-admin"]` sent by client |
| Service owner | Ownership registry/catalog with transfer workflow | Unreviewed `ownerTeam` edited in repo |
| Environment | Platform-resolved inventory/`resourceRef` | Namespace string in URL to infer prod/dev |
| Data classification | Verified metadata/data governance | Requester downgrading restricted to public |
| Quota | Platform quota/tenant allocator | Quota figures displayed by frontend |
| Resource actual state | Provider/controller observation with timestamp | Self-reported status from client |
| Plan impacts | Trusted IaC/adapter planner and signed artifact reference | Client-submitted diff text |
| Approval | Workflow verifying approver, policy, and plan digest | Arbitrary `approvedBy` field |
| Policy version | Version/digest managed by PAP | `policyVersion: old` to evade new rules |
| Runner execution identity | Broker/infra trust and operation authorization | Cloud credentials embedded in user request |

If source data is missing or stale, treat it as a **controlled condition**, not an excuse to assume requests are valid. For sensitive actions, fail safe or enter `NeedsVerification` while awaiting sync.

### Example: changing owner via pull request

A developer changes `owner: team-platform` in a repository. The service catalog may accept the PR as a **proposed change**, yet the authorization engine must not grant `team-platform` ownership immediately. Verify requester permissions, current owner, new owner acceptance, and audit before updating the active owner relationship.

## 12. Plans and approvals do not replace authorization

A plan describes the technical changes that will happen. An approval is an authorized reviewer's decision on **one specific plan**. Both may be valid, yet requester rights or resource state may have shifted before backend execution.

### Details that must be bound together

~~~yaml
# Illustrative operation contract, not a standard Terraform schema
apiVersion: platform.example.org/v1
kind: InfrastructureOperation
metadata:
  operationId: op-invoice-db-184
spec:
  requestedBy: user://org/u-73
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/production
  action: resource.provision
  requestedCapability: managed-database/production-standard
  desiredRevision: "git:beef123"
status:
  phase: AwaitingApproval
  authorization:
    principalVerified: true
    decisionRef: authz://decision-184
    policyVersion: "v5"
  plan:
    planRef: plan://restricted/plan-184
    digest: "sha256:illustrative-not-real"
    stateVersion: "version-37"
    expiresAt: "2026-12-01T10:30:00Z"
  approval:
    phase: Pending
    requiredRole: production-data-approver
~~~

A plan can expire due to changes in desired revision, Terraform state, quota, owner, policy, or data class. Approving an old plan **does not carry over to a new plan with a different diff**.

### Pre-apply checks

- Requester and approver principals remain valid under policy.
- Approval matches the exact digest, target, and risk tier.
- No out-of-band role escalation or service ownership transfer occurred.
- State/desired revision remains compatible; planner/adapter detects stale plans.
- Quota/region/data residency and hard guardrails remain satisfied.
- No conflicting operations exist on the resource or shared dependencies.
- The runner can execute with its properly scoped identity without needing extra privileges outside the plan.

**Never accept `approved: true` from a client or an unbound approval record** as sufficient authority for destructive actions.

## 13. Preflight, apply, and verify: checking policy at multiple points

Policy does not run only when a user clicks Submit. Conditions shift while requests wait on approval, locks, or provisioning.

| Stage | Checks | Evidence |
|---|---|---|
| **Admission** | AuthN, request-scope permissions, schema, preliminary quota | Principal + decision code |
| **Planning** | Implementation support? Update/replace/delete diff? Data, cost, region? | Plan/ref + risk classification |
| **Approval** | Who may approve; independent of requester? | Digest-bound approval event |
| **Pre-apply** | Fresh AuthZ, plan revision, policy, and state context | Short-lived authorization grant |
| **Execution** | Runner identity, provider permissions, locks, step integrity | Operation checkpoint, provider IDs |
| **Verification** | Encryption, private access, workload binding, backup/readiness | Observed conditions + timestamp |
| **Drift/lifecycle** | Does the resource still satisfy its contract post-provisioning? | Reconciliation findings, remediation |

### Example: policy changes during approval wait

On day one, staging permits compute profile X. While the request waits, security raises the baseline requiring a newer runtime patch level, or team quota drops due to a capacity incident. If the PDP simply caches the initial decision and applies the old plan as-is, the IDP can violate current policy.

**Revalidation is not unconditional replanning.** It checks which conditions changed and whether the plan remains valid. If the diff diverges from what was approved, re-preview and re-approve per the contract.

### Never equate “apply exit 0” with “policy verified”

A Terraform apply can exit cleanly while an IAM binding has not propagated or DNS has not resolved. The Kubernetes API can accept a manifest while the workload is not Ready. A managed API can return HTTP 202 Accepted. **Verification** must rely on observed committed conditions—never mark a resource Ready before critical conditions hold.

## 14. Real policy examples by environment and operation type

Permission to “request resources” must be evaluated by **subject, data classification, impact, and environment**. A broad rule like `developer can manage infrastructure` says nothing about what happens in production.

| Action | AuthN | Basic AuthZ | Action policy / guardrail |
|---|---|---|---|
| View permitted service catalog | Valid principal | Scoped `catalog.read` | Visibility and information classification |
| Create service from approved template | Valid human/CI identity | Permitted to create service for team/namespace | Template maturity, quota, naming, repo ownership |
| Scale compute in dev | Yes | Environment maintainer | Capacity, quota, limits, and health/rollout |
| Deploy staging | Yes | Deploy role + repo/env binding | Branch/ref policy, artifact provenance, admission |
| Create production DB | Yes | `resource.requester` on service | Private access, backup, quota, region, cost, approval |
| Open public network ingress | Yes | Scoped network change requester | Security policy; may deny or require review |
| Read secret value | Yes | Dedicated entitlement on secret/scope | Session freshness, audit, access boundaries |
| Delete production database | Yes | Permitted to submit deletion request | Backup/restore, retention, owner consent, approved plan |
| Force-unlock IaC state | Valid operator identity | Emergency operation scope | Incident, lock owner evidence, no active writer |
| Edit platform roles/policies | Valid admin user | PAP administrator scope | Independent review, versioning, tests, rollout control |

**Passing basic AuthZ can still yield `PolicyDenied`.** Someone permitted to delete their team's resources cannot delete an object under legal hold. Someone holding `network-operator` cannot open public ingress in violation of baseline rules.

### Comparison case: two environments of the same service

A billing developer holds `environment-maintainer` on staging. They send two identical compute-profile requests differing only in `environmentRef`. Staging auto-allows within quota; production may return `ROLE_OR_SCOPE_MISSING` because the binding does not cover production, or `APPROVAL_REQUIRED` if their role permits requesting while policy requires review. That distinction must be explained consistently rather than showing a generic “403” for everything.

## 15. Policy-as-code and policy governance rights

As capabilities and teams scale, authorization and policy logic scattered across controllers, portal code, and templates becomes impossible to audit consistently. Manage policies with versioning, reviews, and tests—whether via a dedicated policy engine or control-plane code.

### Multi-layered policies

- **Global security baseline:** encryption, auditing, tenant isolation, prohibiting unauthorized public data exposure.
- **Capability policy:** storage retention, database backups, network connection profiles, compute quotas.
- **Environment policy:** production protections, release windows, approval/step-up rules.
- **Team entitlement:** role bindings and quotas for teams/services.
- **Resource-specific policy:** data owner, legal hold, access bindings, sensitive flags.
- **Temporary exception:** scoped, approved, time-bounded exceptions with justification and post-review.

Define explicitly how **layers combine**, especially when a role permits an action that a data-security hard guardrail forbids.

### Conceptual policy example

~~~yaml
# Illustrative policy contract, not syntax for any specific current engine
apiVersion: platform.example.org/v1
kind: ActionPolicy
metadata:
  name: production-database-provision
  version: "v5"
spec:
  appliesWhen:
    action: resource.provision
    capability: managed-database
    environment: production
  required:
    - requester-has-service-request-role
    - resource-owner-verified
    - private-network-profile
    - approved-data-residency
    - backup-and-restore-profile
    - valid-cost-and-quota
  approvals:
    - service-owner-or-designated-delegate
    - independent-data-approver-when-sensitive
  safeguards:
    disallowSelfApproval: true
    revalidateBeforeApply: true
    bindApprovalToPlanDigest: true
~~~

Storing YAML alone does not execute policy; an engine must evaluate its semantics, bindings, evidence, and deny/approval results.

### Policy change process

1. Modify rules in an authorized managed source, documenting permission and capability impacts.
2. Review by relevant security/platform/domain owners.
3. Run unit and negative regression tests across sample principal–action–resource tuples.
4. Optionally run shadow evaluation comparing the new version with the old one, **never enforcing shadow results to grant permissions**.
5. Publish policy version/digest and roll out via canary or controlled deployment.
6. Monitor denial rates, effective permissions, blocked operations, and risk.
7. Maintain a rollback plan; note that rolling back a policy does not automatically revoke resources created while a faulty rule was active.
8. Audit pending role grants, exceptions, and approvals after changes.

**Never let clients pick an older `policyVersion` to bypass new rules.** The control plane determines the effective policy while logging its version so decisions remain explainable.

## 16. Approval and separation of duties are not an arbitrary checkbox

A request may pass AuthN and baseline permissions yet require approval from an authorized reviewer. Approvals must be authenticated events bound to a **specific change object**.

### Who approves?

Examples:

- **Service owner:** confirms the change fits service needs.
- **Data owner:** accountable for deletion, recovery, retention, and data usage.
- **Security/network reviewer:** evaluates exposure, IAM privileges, and network boundaries.
- **Finance/quota owner:** evaluates quota increases or costs above thresholds.
- **Incident authority:** authorizes time-bound emergency actions.

One person may wear multiple hats, yet **separation of duties** may forbid the requester from approving sensitive destructive actions. Policy must define when independence is needed rather than forcing two-person approval on harmless low-risk actions unnecessarily.

### Documenting via approval events

~~~yaml
# Example audit record generated by a trusted workflow
approvalId: approval-8291
operationRef: operation://invoice-db-184
planDigest: "sha256:illustrative-not-real"
targetRef: environment://billing/invoice-api/production
action: resource.provision
requestedBy: user://org/u-73
approvedBy: user://org/u-41
approverRole: production-data-approver
decision: approved
decisionAt: "2026-12-01T10:10:00Z"
validUntil: "2026-12-01T10:40:00Z"
policyVersion: "v5"
~~~

**Never trust `approvedBy` or `decision: approved` in a requester-submitted payload.** These values must come from a workflow verifying the approver, rights, plan digest, and expiration.

### When an approver switches teams or leaves

Whether an already-issued approval remains valid depends on policy: some organizations honor completed decisions if valid when granted, while others require re-approval if the approver is deactivated prior to execution. Systems need **explicit rules and audits**, rather than blindly treating all approvals as immutable or immediately invalid.

## 17. Separating request permissions, execution permissions, and resource usage permissions

An IDP routinely executes privileged actions on developers' behalf to simplify workflows. This is fertile ground for **confused deputy** bugs.

### Three permission layers

| Layer | Principal | Meaningful permission | Must not infer |
|---|---|---|---|
| **Product request** | Human/CI principal | Permitted to request a capability for a service/environment | Cloud admin rights |
| **Execution** | IaC/cloud runner | Permitted to apply an approved plan within backend scope | Rights to access application data |
| **Runtime usage** | Workload principal | Permitted to read/write resources per binding | Rights to create/delete resources or alter policies |

For example, a developer is allowed to request private object storage. The runner uses cloud credentials to create the bucket and policy; then the identity controller grants `invoice-api` write access by `resourceRef`. The developer **does not thereby gain rights to download all bucket data**, and the workload **cannot make the bucket public**.

### Trust flow to the runner

~~~mermaid
flowchart LR
    HUMAN["Human principal + request"] --> GATE["Platform API AuthN/AuthZ"]
    GATE --> P["Action policy + plan approval"]
    P --> O["Approved operation record"]
    O --> BROKER["Scoped execution credential broker"]
    BROKER --> R["Provisioner runner"]
    R --> C["Cloud resource"]
    APP["Application workload identity"] --> B["Access binding policy"]
    B --> C
    R --> AUDIT["Execution audit"]
    GATE --> AUDIT
~~~

Runners should retrieve **operation details from trusted control-plane sources**, never accepting an arbitrary client blob to invoke powerful IAM credentials. Scope credentials by cloud account/project, region, resource namespace, action, and TTL as supported by the backend.

### Runners are not a shortcut around authorization

If an internal API allows any signed-in user to send `terraform apply -var=account=prod` directly to a runner, strong portal authorization cannot stop the bypass. Protect the execution endpoint, bind the operation ID and plan digest, verify the issuer of service-to-service calls, and check policies before issuing credentials.

## 18. Revalidating permissions in asynchronous workflows

A self-service API may return HTTP 202 Accepted and create an operation running for minutes or hours. During that time:

- The user may switch teams or be disabled.
- The service may change owners.
- The database may receive a legal hold.
- Quotas or policies may change.
- The plan may become stale because another operation updated state.
- The approver may lose entitlements.
- The backend may run low on capacity.

### Operation state model

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Authenticating
    Authenticating --> Unauthenticated: Invalid session/token
    Authenticating --> Authorizing
    Authorizing --> Denied: Role/scope missing
    Authorizing --> Planning
    Planning --> PolicyBlocked: Hard guardrail
    Planning --> AwaitingApproval: Approval gate
    Planning --> Eligible: Auto-allow
    AwaitingApproval --> Eligible: Approval bound to plan
    AwaitingApproval --> Rejected: Reviewer declines
    Eligible --> PreApplyCheck
    PreApplyCheck --> Planning: State/plan stale
    PreApplyCheck --> Denied: AuthZ or policy changed
    PreApplyCheck --> Applying: Conditions valid
    Applying --> Verifying
    Applying --> RecoveryRequired: Partial/unknown result
    Verifying --> Ready: Conditions verified
    Verifying --> Degraded: Conditions not met
    Ready --> [*]
    Denied --> [*]
    Unauthenticated --> [*]
    PolicyBlocked --> [*]
    Rejected --> [*]
~~~

Different products may implement different state machines, yet **every state must have clear semantics, an owner, and a next step**. Never automatically re-run a stale approved plan if the diff changed, and never create duplicate resources when retrying after timeouts.

### Keep or cancel an operation when the requester loses rights?

This is a policy decision:

- Some unexecuted requests must be canceled when the requester loses permissions.
- Some provisioning operations already accepted by a valid owner may **transfer accountability to a new owner** or continue along the approved workflow.
- For dangerous deletions or migrations, require explicit reauthorization.

The key point is **never letting old decisions remain valid indefinitely**, and never destroying resources to “cancel an operation” after partial execution.

## 19. Data permissions, shared resources, and ownership

A service may consume a shared database owned by a platform team. Permission to use data is not permission to govern the database's lifecycle.

Example:

- Team billing owns `invoice-api`.
- Team `data-platform` owns `customer-db`.
- `invoice-api` has a read-only access binding approved by `data-platform`.
- A billing developer holds the maintainer role for `invoice-api/staging`.

When the developer wants to increase the shared DB's quota, AuthN still passes; AuthZ must check **resource owner and action target**. If the developer only holds permissions on the source service, they can **request a change** yet cannot apply directly on the target database.

### Checking source and target

| Action | Source service permission | Target resource permission |
|---|---|---|
| Request read-only connection | Permitted to request dependency | Data-owner policy approves permission profile |
| View connection reference | Permitted to view metadata/binding | Never leak raw secrets outside rights |
| Revoke own workload binding | Permitted to request removal | Ensure other consumers are unaffected |
| Increase shared database size | Permitted to submit proposal | Shared resource owner/operation policy |
| Delete shared database | Never inferred from consumer rights | Owner, data retention, approvals, dependency graph |
| Transfer DB ownership | Transfer permission per workflow | Source/new owner acceptance, audit |

The **service catalog relationship graph** supplies owners and consumers yet needs verification: a client-editable owner field is insufficient as an authorization source. Role assignments must bind to **stable resource identities**, avoiding string matching on names.

## 20. Data protection: hard guardrails cannot be bypassed by high roles

Some conditions apply independently of the requester's role:

- **Data residency:** is data permitted to reside in that geographic region?
- **Retention/legal hold:** may it be deleted or modified right now?
- **Data classification:** viewing/moving rules differ across public, internal, and restricted data.
- **Encryption/key policy:** data must be encrypted with compliant key governance.
- **Backup/recovery:** before destruction, are backups available and restore-tested where policy requires?
- **Consumer dependencies:** are other workloads still using the resource?
- **Production change risk:** does the operation cause unexpected downtime, replacement, or network exposure?

### Storage deletion: logical illustration

~~~text
request = delete(storage://billing/invoice-api/prod/invoices)

AUTHN:
  token valid, principal user://org/u-73             -> PASS

AUTHZ:
  role resource-owner on target scope               -> ALLOW_REQUEST

ACTION POLICY:
  production data classification = financial        -> TRUE
  minimum retention reached                         -> FALSE
  legal hold resolved                               -> UNKNOWN
  independent data owner approval                   -> PENDING
  backend delete plan reviewed                      -> FALSE

FINAL DECISION:
  DENY/DEFER deletion until required conditions hold
  explanation = DATA_RETENTION_NOT_SATISFIED
~~~

An approver cannot turn an unexpired retention condition into “satisfied” by clicking approve, unless the organization has a lawful, clearly governed exception mechanism. **Deleting a resource and deleting a catalog record are two different actions**; hiding a resource from the UI does not safely remove data.

### Handling unknown state

If provider status cannot be read due to missing permissions, never conclude that a legal hold “does not exist.” For data deletion, **Unknown must lead to rechecking or blocking the action**, never flipping to False and deleting.

## 21. Classifying errors to avoid confusing security with infrastructure

A platform API should return sufficiently stable error codes so the portal and CLI display the right remediation path.

| Error | Cause | Suggested response |
|---|---|---|
| `UNAUTHENTICATED` | Missing, expired, or invalid token/session | HTTP 401, safe login/refresh |
| `TOKEN_WRONG_AUDIENCE` | Token intended for another API | HTTP 401 per security contract |
| `ROLE_OR_SCOPE_MISSING` | User lacks permission on target | HTTP 403, offer access request |
| `RESOURCE_NOT_ACCESSIBLE` | Target out of scope or non-disclosable | HTTP 403/404 per disclosure policy |
| `APPROVAL_REQUIRED` | Permitted to request, not yet approved | Open approval workflow, retain operation status |
| `POLICY_GUARDRAIL_DENIED` | Violates data/region/exposure policy | State safe conditions; do not apply |
| `IDENTITY_ATTRIBUTES_STALE` | Membership/owner insufficiently fresh | Hold sensitive action, sync/retry |
| `PLAN_STALE` | Desired or state version changed | Replan and request re-approval if changed |
| `LOCK_CONTENTION` | Another writer holds resource/state lock | Queue/wait; do not disable locks |
| `QUOTA_EXCEEDED` | Request exceeds quota | Quota-increase workflow or choose another profile |
| `PROVIDER_UNAVAILABLE` | Backend unavailable | Controlled retry preserving idempotency |
| `VERIFY_FAILED` | Apply finished, conditions unmet | `Degraded`/`RecoveryRequired`, not Ready |

HTTP status codes depend on the API contract; **not every approval wait, quota limit, or stale plan is an AuthN/AuthZ error**. Model them as accurate workflow states.

### Limiting information disclosure

An API must not tell a user “Team secret database exists, but you lack admin role” if they are not even permitted to know that resource exists. For out-of-tenant targets, return minimal non-disclosing messages per disclosure policy. For resources the requester is allowed to see, specify the required role/scope, policy preconditions, and remediation path.

## 22. Fail-open, fail-closed, and policy engine availability

When the directory or Policy Decision Point (PDP) fails, a fallback of **“if we can't verify, Allow”** turns a network outage into an opportunity to delete databases or grant cloud privileges.

| Scenario | Behavior to consider | Reason |
|---|---|---|
| Unverified user login | Reject authentication | No trustworthy principal |
| User deletes data while directory times out | Fail-safe / `NeedsVerification` | Never guess permissions |
| Public ingress requested while policy engine errors | Do not apply | Cannot verify hard guardrails |
| Reading non-sensitive docs | May use policy-approved cache | Reduce disruption without escalating rights |
| Accepted job hits provider timeout | Retain operation, reconcile | Do not blindly repeat create/delete |
| Incident requires emergency access | Time-bounded, audited break-glass | Never edit rules to global allow |

No single fallback suits all actions: public metadata may use policy-governed caching; privileged operations **must never fail-open by default**.

### Resilience measures

- Caches with TTL, source version, and invalidation.
- High availability for the PDP and backing stores, with latency/availability dashboards.
- Prioritize deprovisioning events for sensitive permissions.
- Runbooks for IdP, SCIM, ownership registry, and policy engine outages.
- Scoped, approved, time-bounded, monitored, post-reviewed emergency access.
- Never disable token signature or MFA checks to work around a temporary outage.

**Stale tokens/roles must never be honored indefinitely when the directory disconnects.**

## 23. TOCTOU: permitted at preview, invalid at apply

**Time-of-check/time-of-use** occurs when conditions are checked at time A yet executed at time B after conditions changed:

~~~text
10:00  User in billing creates production database preview.
10:02  Plan P1 is sent for approval.
10:05  Service owner transfers to team payments.
10:07  Reviewer approves on an unrefreshed page.
10:10  IaC runner prepares to execute P1.
~~~

If the runner relies solely on the old decision, it can execute in violation of the new ownership and permissions.

### Prevention mechanisms

1. Operations carry `principalRef`, action, stable `resourceRef`, and tenant/environment.
2. Retain request revision, policy version, plan digest, and approval evidence.
3. Decisions expire or require revalidation rather than granting permanent rights.
4. Prior to apply, re-read owner/membership data fresh enough for the risk tier.
5. Verify state/plan context and absence of conflicting operations; lock at the proper scope.
6. If conditions shifted, transition to `Replan`/`NeedsReauthorization`/`Denied`.
7. Audit which condition became invalid.

Do not hold backend state locks for hours waiting on human approvals. Operation queues govern ordering, while state locks apply when the backend actually operates. A request timeout also **does not prove the backend never received it**; retry via `operationId`/`idempotencyKey` rather than duplicating creates/deletes.

## 24. Audit: three distinct questions and one evidence chain

Audits must separate **who was authenticated**, **why permissions/policies allowed it**, and **whether the backend executed correctly**.

~~~text
authnEventId / sessionRef
  -> internalPrincipalRef
  -> requestId + action + resourceRef + environmentRef
  -> authorizationDecisionId + bindingRefs + membershipVersion
  -> actionPolicyDecisionId + policyVersion + reasonCode
  -> planDigest + approvalRef + approverPrincipalRef
  -> operationId + executionIdentityRef
  -> providerAction + observedConditions
  -> inventoryCatalogUpdate
~~~

Use opaque references and sanitized data—**never store raw access/refresh tokens, cookies, credentials, or Terraform state**. Restrict audit read access according to investigative responsibility.

If policy returned Allow yet the provider returned a quota error, that is an **execution failure**, not an AuthN failure. If the resource was created yet IAM bindings did not take effect, that is a **verification failure**. Accurate classification routes incidents to the right team and keeps SLOs honest.

## 25. Threat model across AuthN–AuthZ–policy–execution

| Threat | Scenario | Mitigation |
|---|---|---|
| Forged identity | Client sends `X-User: admin` | Verify tokens/sessions at boundary |
| Token substitution | ID token used as API bearer | Validate token purpose/audience/issuer |
| Cross-tenant collision | Colliding email/group names across two tenants | Stable issuer+subject/group ID |
| IDOR/BOLA | User swaps resource ID in URL | Per-resource authorization |
| Owner spoofing | User edits owner in template | Verified owner transfer |
| Group spoofing | Client sends `groups=["admins"]` | Fetch memberships from directory |
| Role inheritance bug | Team role accidentally allows prod delete | Explicit scope rules + negative tests |
| Self-approval | Requester sets `approvedBy` themselves | Trusted approval workflow and SoD |
| Plan substitution | Approve P1, apply P2 | Plan digest/approval binding |
| Stale privilege | User switches teams, token keeps old rights | Membership freshness + revalidation |
| Confused deputy | Admin runner accepts raw user target | Scoped approved operations |
| Policy bypass | CLI/GitOps calls runner directly | PEP on every write path |
| Fail-open | PDP timeout treated as Allow | Fail-safe for privileged actions |
| Retention bypass | Deleting data still under legal hold | Hard guardrails and provider verification |
| Approval replay | Reusing approval on another target/plan | Operation/ref/digest/TTL binding |
| Secret disclosure | Raw plan/state exposed in catalog | Separate permissions for sensitive artifacts |
| Break-glass misuse | Emergency grant without expiration | TTL, incident binding, and audit |

**Never infer end-to-end security from a single layer**: a validly signed token does not prove authorization; the right role does not prove a plan preserves data; an approved plan does not prove resource state stayed unchanged; an apply exit code 0 does not prove policies took effect.

## 26. Testing all three layers and the end-to-end workflow

The test matrix must cover both permitted and blocked paths:

| Scenario | AuthN | AuthZ | Policy | Outcome |
|---|---|---|---|---|
| Valid token, viewing own service | Pass | Allow | Allow | Returns only permitted metadata |
| Expired token, wrong issuer/audience | Fail | Not run | Not run | 401/reauth |
| Team A developer edits team B resource | Pass | Deny | Not applied | 403 or hidden target |
| Staging maintainer scales compute in quota | Pass | Allow | Allow | Plan/apply/verify |
| Staging user requests prod deployment | Pass | Deny/request-only | Reviewed per policy | Cannot self-deploy |
| Prod owner requests new DB | Pass | Allow request | `ApprovalRequired` | Awaits approval on exact plan |
| Reviewer lacks role on target | Pass | Deny approval | Forged signatures rejected | Blocked |
| Requester self-approves delete | Pass | Permitted to request | SoD deny | Not destroyed |
| Owner deletes data under retention | Pass | Allow request | Hard deny | Not destroyed |
| User requests public storage against baseline | Pass | Allow request | Hard deny | Not applied |
| Directory membership stale | Pass | Unverified | `NeedsVerification` | Fail-safe |
| User switches teams post-plan | Pass | Recheck | Recheck approval | Old rights not applied |
| Plan digest changes post-approval | Pass | May allow | `StalePlan` | Replan/re-approve |
| Provider returns 202 Accepted | Pass | Allow | Allow | Not Ready until verified |
| Partial create then timeout | Pass | Allow | Allow | `RecoveryRequired`, idempotent retry |
| Other tenant has identically named group | Pass other issuer | Deny | Not run | No cross-tenant access |
| Disabled principal with live session | Session may exist | Inactive deny | Not run | Privileged action blocked |
| Catalog viewer requests raw state | Pass | Deny | No secret leaked | 403 |
| PDP outage during production delete | Pass | Unverified | Fail-safe | Blocked |
| Emergency grant with valid scope/TTL | Pass/step-up | Scoped allow | Incident checks | Only approved actions |
| Expired grant | Pass | Deny | Not run | No bypass |

### Test layering

1. **AuthN contract:** issuer, audience, signature, session, token type, callback/nonce, SAML signatures.
2. **AuthZ unit:** principal/role/scope, owner/consumer, tenant isolation, inheritance.
3. **Action policy:** data class, retention, quota, region, network, approvals, fail-safe behavior.
4. **Approval integrity:** digest, approver role, self-approval, expiry, context shifts.
5. **End-to-end:** portal/CLI/CI → API → PDP/PEP → runner → provider → observations.
6. **Negative security:** spoofed claims, IDOR, direct runner calls, secret leakage.
7. **Failure-injection:** directory outage, stale caches, provider timeouts, duplicate events, state locks.
8. **Regression:** policy version updates, IdP migrations, new capabilities and environments.

Never run destructive tests against production just to check whether blocks work. Use sandboxes and test principals/resources, asserting that the real backend never receives unauthorized privileged calls.

## 27. Developer experience: clearly state what is blocking the request

Developers do not need to memorize full IAM diagrams, yet they must know whether they are **unauthenticated, unauthorized, or violating an action policy**. A single “Forbidden” message leaves users guessing whether to log in again, request access, fix parameters, or wait for approval.

### Three sample messages

**Case A — Authentication failure**

> Your enterprise login session has expired or the token is invalid. Sign in again before accessing the developer platform.

**Case B — Authorization denied**

> You are signed in, but do not yet have permission to update the production environment of `invoice-api`. View the required role or submit a scoped access request to the owner.

**Case C — Policy action blocked**

> You have permission to request storage retirement, but this resource is still within its data retention window. No resources were deleted. Review the retention terms and next eligible date.

Explanations must **not disclose the existence or attributes of resources the requester is not permitted to view**.

### Illustrative API response

~~~http
POST /v1/services/invoice-api/environments/production/databases
Authorization: Bearer <access-token-for-platform-api>
Content-Type: application/json

{
  "profile": "production-standard"
}
~~~

~~~json
{
  "requestId": "req-db-184",
  "decision": "APPROVAL_REQUIRED",
  "reasonCode": "PRODUCTION_DATABASE_REVIEW",
  "resourceRef": "service://billing/invoice-api",
  "nextAction": "request-approval",
  "planRef": "plan://restricted/plan-184",
  "policyVersion": "v5"
}
~~~

This is a **hypothetical endpoint and response**, not a live API. HTTP statuses and async flows must be defined consistently. Never allow clients to turn `APPROVAL_REQUIRED` into `ALLOW` by modifying the response or resubmitting a field.

### What to surface in the portal and CLI

| Status | Helpful details | Next action |
|---|---|---|
| AuthN failed | Sanitized token/session error category | Re-login or address IdP |
| AuthZ denied | Action, scope, required role if permitted to show | Request access or verify team/owner |
| Policy denied | Guardrail and unmet conditions | Adjust request per contract or stop |
| Approval pending | Plan/diff, approver role, current status | Request review and track progress |
| `WaitingForLock` | Operation queued within scope | Wait/check progress; do not force-unlock |
| Verification failed | Unmet backend conditions, support owner | Reconcile or escalate |
| Ready | `ResourceRef`, output references, and verified conditions | Use capability per docs |

`Ready` status must never be displayed solely from an AuthZ `Allow` decision; it is the result of backend verification.

## 28. Observability: measure authentication, authorization, and action policy separately

If a dashboard tracks only a single “request denied” metric, it becomes impossible to tell apart SSO bugs, permission mapping issues, and security guardrails.

| Metric | Suggested definition | Decision it supports |
|---|---|---|
| **Authentication success rate** | Share of requests with valid identity after validation | IdP/session/token integration |
| **AuthN latency p50/p95** | Time spent verifying tokens/sessions | Session store and IdP dependencies |
| **AuthZ decision latency** | Time from principal/action/resource to decision | PDP, role resolver, inventory, directory |
| **AuthZ denial by reason** | Missing role/scope, tenant mismatch, inactive principal | Permissions and access-request UX |
| **Policy denial by guardrail** | Region, data class, quota, retention, network, backup | Capability guidance and policy tuning |
| **Approval cycle time** | From valid plan to authorized decision | Reviewer workflow and risk tiers |
| **Revalidation/stale plan rate** | Share of operations rechecked due to context shifts | Plan/approval lifecycle |
| **Blocked unauthorized execution** | Runner/API blocking commands outside approved operations | Confused deputy controls |
| **Identity freshness** | Propagation lag for membership/owner updates | SCIM, caching, revocation |
| **Deprovisioning latency** | From principal disable until PEP blocks actions | Leaver risk control |
| **Policy engine error/unknown rate** | Timeouts, missing attributes, conflicts | Policy reliability |
| **Break-glass incidents** | Count, causes, scope, duration | Gaps in paved roads or wrong permissions |
| **Time to authorized action** | Time for valid users to request and receive rights | Role/approval DX |
| **Developer satisfaction** | Clarity of reasons, access paths, completed workflows | Internal product improvements |

**A high Deny rate does not automatically indicate a failing system**: guardrails may be stopping dangerous requests. Conversely, a 100% Allow rate may indicate overly broad roles or missing policies. Evaluate **security outcomes, legitimate self-service completions, and developer experience** together.

A target like “95% of within-quota staging compute changes complete policy/permission evaluation below the platform's published threshold” is merely an **illustrative SLO pattern**. Real thresholds must be calibrated by backend, tenant, request type, and risk tier.

## 29. Practical exercise: one developer, four requests

A hypothetical IDP has:

- User `u-73` authenticated via valid SSO, belonging to team billing.
- `u-73` holds `service-maintainer` only on `invoice-api/staging`.
- Team billing owns `invoice-api`; `data-platform` owns shared database `customer-db`.
- Storage `invoice-records/prod` is within minimum retention and an active legal hold has not been cleared.
- Network policy requires private access for all internal data resources.
- The IaC runner holds backend rights usable only through approved operations.

Four requests arrive in one session:

**A.** Scale staging compute from small to medium within quota.

**B.** Create a production database with backup/private access and a cost preview.

**C.** Delete `invoice-records/prod` to cut costs.

**D.** Grant read-only access for `invoice-api` runtime to the shared `customer-db`.

### Questions

1. For A–D, what must AuthN verify, and can it yield the same result for all four?
2. Which resource/scope must AuthZ resolve for each request?
3. Which scenario can `ALLOW_TO_PLAN` immediately, and which lacks entitlements?
4. In B, when is the outcome `AUTHZ_DENIED` versus `APPROVAL_REQUIRED`?
5. In C, even with a production owner role granted, what outcome does data retention produce?
6. For D, why are permissions on `invoice-api` insufficient to modify the shared database?
7. If the client sends `ownerTeam: data-platform` or `approvedBy: admin`, can those be trusted?
8. If A is waiting on a lock and the user transfers to another team, what must be revalidated?
9. The backend returns HTTP 202 after request B. Is the resource Ready yet?
10. Propose negative tests for wrong audience, cross-tenant scope, stale privilege, and retention denial.
11. Which messages should the portal display for AuthN, AuthZ, and `PolicyDenied`?
12. Which audit references must be recorded without storing secrets?

### Solution guide

**AuthN:** All four may originate from the same signed-in principal, yet identity proof does not authorize actions. Tokens/sessions must match issuer/audience and validity, never reading team info solely from client payloads.

**A:** If the staging role includes compute updates, AuthZ allows it. Action policy checks quota, rollout, concurrent operations, plan, and health conditions; Ready only after verification.

**B:** Under the stated assumptions, the user lacks production entitlements, so AuthZ denies. If the organization defines a role allowing **requesting** prod resources, AuthZ may AllowRequest, while action policy requires preview, backup, region, network, quota, and independent approval. The exact outcome depends on the permission contract—never assume staging maintainer suffices for prod.

**C:** The resource has an active retention/legal hold, so hard guardrails block or require verification even if the requester holds production roles. Never delete live data simply to tidy up the catalog.

**D:** The source service may submit a dependency request, while shared `customer-db` is owned by `data-platform`; target authorization/consent, runtime identity binding, and effective permission verification are required.

**Context shift:** If the user switches teams while waiting, the operation must recheck request rights, plan state, and approvals per policy. Never treat an old decision as an unbounded pass.

**Provider 202:** Only acknowledges acceptance. The resource must satisfy backup, private connectivity, access bindings, and published conditions.

**Audit:** `principalRef` → request/action/`resourceRef` → AuthZ/policy decision → plan/approval → operation/executor → observed result/catalog. Never log raw tokens or credentials.

## 30. Acceptance checklist for the AuthN–AuthZ–policy chain

- [ ] Portal, CLI, and API clearly separate authentication, authorization, and action policy checks.
- [ ] Token/session validation checks issuer, client/audience, signature, lifetime, and purpose.
- [ ] APIs do not default to using ID tokens as access tokens or trusting unverified JWT payloads.
- [ ] Internal `principalRef` is durable; email/display name is never the sole authority key.
- [ ] Human principals, CI identities, IaC runners, and runtime workloads have separate trust boundaries.
- [ ] Every action has a clear product permission name and scope.
- [ ] `ResourceRef`/tenant/environment are resolved from a verified inventory/registry.
- [ ] Role bindings, memberships, and owners carry risk-appropriate provenance, versioning, and freshness.
- [ ] RBAC/ABAC/ownership combine consistently, defaulting to deny when entitlements are missing.
- [ ] Permissions are never granted solely from client-editable owner/team/role labels.
- [ ] Product requester roles do not automatically mint cloud admin credentials.
- [ ] IaC runners process only approved operations with scoped, short-lived execution identities.
- [ ] Action policies enforce security, data class, residency, quota, cost, backup, retention, and shared dependencies.
- [ ] Hard guardrails cannot be overridden by arbitrary approvals.
- [ ] Approvals bind target, plan digest, policy, approver, expiry, and separation of duties when needed.
- [ ] Plans carry state/revision context and are revalidated prior to apply.
- [ ] Asynchronous operations handle status, idempotency, locking, and partial failures.
- [ ] API/runner PEPs cover portal, CLI, GitOps, and internal endpoints.
- [ ] Directory or PDP failures never cause privileged actions to fail-open by default.
- [ ] Role/policy definitions are versioned, reviewed, and regression-tested.
- [ ] Owner transfers, SCIM deactivations, role revocations, and token expirations affect effective rights.
- [ ] Consumers of shared resources do not automatically gain owner permissions.
- [ ] Backend 202 or apply success never marks a resource Ready before verification.
- [ ] APIs return consistent reason codes while limiting disclosure for out-of-scope resources.
- [ ] Audits connect AuthN, AuthZ, policy, plan, approval, execution, and observed outcomes.
- [ ] Logs and catalogs contain no raw tokens, cookies, IaC state, credentials, or secrets.
- [ ] Tests cover token substitution, IDOR, tenant isolation, stale privileges, SoD, and retention denials.
- [ ] Dashboards separate login, authorization, action policy, approval, execution, and verification failures.
- [ ] Developers have clear access/approval request paths rather than bypassing via the cloud console.
- [ ] Platform, security, and domain owners maintain runbooks and periodic policy review schedules.

### Conclusion

**Authentication, authorization, and action policy checks** are three interconnected questions that never substitute for one another in an Internal Developer Platform. Authentication answers **who is calling**; authorization determines **what that principal may do on which resource**; and action policy checks evaluate **whether the specific operation can be performed safely and compliantly under current state**.

An IDP operated as an internal product must maintain an unbroken chain of evidence from SSO/session through roles/ownership, capabilities/plans, approvals, executors, and backend results. With clear trust boundaries, guardrails, pre-apply revalidation, audits, and clear statuses at every step, developers can create services, request resources, and deploy along paved roads without receiving excessive cloud permissions or accidentally bypassing data and operational safeguards.
