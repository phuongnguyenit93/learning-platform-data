# Coordinating Manual Approvals with Scoped Automated Actions

> **Chapter: CI/CD and GitOps.** In the module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; they practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud. This lesson explains how to combine human approval decisions with pipelines and GitOps controllers while strictly scoping which actions automation is permitted to execute.

## 1. Why Are Both Manual Approvals and Automation Needed?

CI/CD helps build, test, package, release, and observe software in repeatable workflows. GitOps lets you declare desired state in Git and have controllers synchronize that state into environments. However, automating every single decision can create risk if a system deploys high-impact changes without an accountable person reviewing them.

Conversely, if every operation requires a human to log in, run commands, and edit resources directly, workflows become slow, inconsistent, and hard to audit.

An effective model combines both parts:

- **Humans approve meaningful decisions:** confirming the right artifact, environment, scope, test evidence, and recovery plan.
- **Machines execute tightly scoped actions:** deploying the exact approved artifact, to the right namespace/cluster, with the right strategy, traffic percentage, and time-bounded permissions.

Approval should not be a blanket "approve everything" button. It must bind to a specific release and a specific set of actions. Once approved, the pipeline is permitted to do only what was predefined.

## 2. Distinguishing Review, Approval, Execution, and Verification

These activities have distinct goals and permissions:

| Activity | Question | Executing Person/Machine | Evidence |
| --- | --- | --- | --- |
| Review | Is this change correct, safe, and appropriate? | Reviewer, owner, security/release approver | Pull request, policy results, test reports |
| Approval | Is this specific release permitted to proceed to the next step? | Authorized approver per environment/scope | Approval record, actor, timestamp, release digest |
| Execution | Carry out the permitted deploy/traffic change/rollback | CI/CD runner or GitOps controller | Deployment event, controller reconciliation, command/action logs |
| Verification | Do post-action results satisfy requirements? | Automated checks and operators when needed | Health, SLIs, business metrics, data checks |

A person may review changes without necessarily having permission to deploy to production. An approver should not have permission to alter the artifact after approval. A runner may have permission to update one specific workload without having permission to grant itself additional permissions.

Separating these roles reduces the risk that a single credential or account can author a change, self-approve, escalate its own privileges, and erase traces.

## 3. Approvals Must Bind to an Immutable Release

An approval is meaningful only if the approved object cannot change afterward. If an approver signs off on an image tag `latest`, and the tag is pushed to a different image before deployment, the pipeline may deploy an unreviewed artifact.

A release must be identified by a manifest or release record containing at least:

- Source commit and repository.
- Immutable artifact/image digest.
- Build ID and test results.
- SBOM/attestation or signature if required by process.
- Config revision and secret references (without secret values).
- Database/schema compatibility.
- Target environment and deployment scope.
- Rollout strategy, traffic weights/waves.
- Health gates, business gates, and rollback target.

Example release record:

~~~yaml
release:
  id: orders-api-2026-11-30.42
  service: orders-api
  source:
    commit: "7f3a91c"
    repository: platform/orders-api
  artifact:
    image: registry.example.com/team/orders-api
    digest: "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  configuration:
    revision: orders-prod-config-44
  target:
    environment: production
    cluster: prod-ap-southeast
    namespace: orders
  rollout:
    strategy: canary
    initialWeight: 5
    maximumWeight: 25
  evidence:
    tests: passed
    securityScan: passed
    compatibility: passed
~~~

This is an example of metadata, not a standard schema for any CI/CD vendor. Do not put passwords, tokens, private keys, or secret values into the release record.

Approval must reference the exact release ID and digest. If the artifact, config revision, target environment, or rollout plan changes after approval, the prior approval must expire or require re-evaluation per policy.

## 4. Separation of Duties and Approval Authority

Separation of duties (SoD) is the principle of dividing responsibilities so no single individual or credential can execute an entire high-risk change chain alone.

Example roles:

| Role | Responsibility | Appropriate Permissions |
| --- | --- | --- |
| Developer | Author code and propose changes | Push branches, open pull requests |
| Reviewer | Inspect code, tests, compatibility | Review/approve code per policy |
| Release approver | Authorize release to managed environments | Approve specific release manifests |
| Security approver | Review sensitive changes, permissions, and supply chain | Approve security gates or exceptions |
| CI runner | Build/test/push artifacts to registry | Build and publish artifacts within scope |
| Deploy controller | Synchronize approved workloads | Limited deploy rights by cluster/namespace/resource |
| Operator/on-call | Handle incidents and recovery | Audited operational permissions, possibly separated break-glass |

Not every release requires multiple approvers. Approval rigor should be proportional to risk:

- Development: usually automatic after tests pass.
- Staging: may require owners or test gates depending on data.
- Standard production: approval by release owner or on-call team per policy.
- Production changing permissions, networking, destructive schemas, or payments: may require additional independent reviewers/approvers.

### 4.1. Do Not Use Approval to Replace Review

Approval is the decision to authorize release; review is evaluating the content of the change. Clicking Approve without diffs, test reports, artifact digests, risk summaries, and a rollback plan means the approval lacks sufficient context.

### 4.2. Do Not Self-Approve Your Own Changes

For production environments with SoD, policies may require:

- Pull request authors cannot be the final approver.
- Anyone modifying policies/permissions cannot approve the permissions they just granted.
- Releasers cannot edit the audit record of that release.
- Emergency changes must still be recorded and reviewed post-incident.

A system may permit break-glass exceptions during incidents, but exceptions must have a reason, expiration, scope, and post-incident review.

## 5. Scoping Automated Permissions via Least Privilege

Pipeline runners and GitOps controllers are workload identities with execution authority. They need enough permission to complete a specific task, not administrative rights over the whole cloud/cluster.

Dimensions to restrict:

- **Resource scope:** cluster, namespace, repository, environment, service, or a specific group of resources.
- **Verb/action:** get/list/watch/apply/patch/scale/rollback; grant only truly needed operations.
- **Target:** workload labels, resource names, image repositories, or deployment environments.
- **Time:** short-lived credentials, permissions valid only for the job/deployment window.
- **Identity:** dedicated service accounts/workload identities per pipeline or controller.
- **Approval state:** allowed to execute only when the release record carries a valid approval.
- **Input:** accept only validated digests/configs/targets, never arbitrary shell commands from PRs.

For example, a deployer only needs to update the Deployment and ConfigMap of a service in the `orders` namespace. It should not be able to create `ClusterRoleBinding`s, read every Secret in the cluster, or edit its own policies.

## 6. Separating Build Permissions from Deploy Permissions

Build pipelines and deploy pipelines can use two distinct identities:

| Identity | Task | Recommended Permissions |
| --- | --- | --- |
| Build runner | Checkout source, build, test, scan, and publish artifacts | Read source, write to project artifact registry |
| Attestation signer | Sign provenance or issue attestations | Sign specific statement types per policy |
| Release orchestrator | Create release records, check approvals and gates | Read artifact metadata, approvals, policies |
| Deploy controller | Apply desired state to workloads | Minimal permissions on target resources |
| Runtime service account | Allow application to access dependencies | Read only needed secrets and call required APIs |

Build runners executing from untrusted branches must never hold production deploy credentials. If a pull request runs arbitrary scripts, those scripts could read environment variables or steal tokens granted to the job.

### 6.1. Do Not Forward Production Credentials Through Artifacts

Do not embed deploy tokens into images, build outputs, caches, logs, or artifacts. Artifacts contain only the application and non-sensitive metadata. Deploy identities obtain short-lived credentials from workload identity/OIDC or secret managers at the time needed.

### 6.2. Verify Artifacts Before Deploying

Before exercising deploy permissions, check:

- Digest matches the approved release record.
- Artifact comes from a trusted repository/branch/workflow.
- Build provenance and test/scan results meet policy.
- Signatures/attestations are valid if required.
- Artifact was not replaced after approval.
- Image registry and source repository are on the allowlist.

Do not check only tags or filenames.

## 7. Approval Gates in CI/CD

A pipeline can be divided into stages:

~~~text
Commit / Pull Request
        |
        v
Build + Unit/Integration Tests
        |
        v
Security / Policy / Artifact Attestation
        |
        v
Deploy to Development / Staging
        |
        v
Smoke + Contract + Business Checks
        |
        v
Create immutable Release Record
        |
        v
Manual Production Approval
        |
        v
Scoped Deploy Job / GitOps Promotion
        |
        v
Automated Health + Business Gates
        |
        +---- pass ----> Next wave / Complete
        |
        +---- pause ---> Hold for investigation
        |
        +---- abort ---> Stop promotion / approved recovery action
~~~

Manual approval sits between collected evidence and production actions. The pipeline must display the information needed to decide:

A release gate is the set of mandatory conditions before moving to the next step; human approval is one condition within that gate, not a replacement for automated checks on artifacts, security, compatibility, health, and business outcomes.

- Release/version/digest.
- Diff between current and proposed state.
- Test, scan, policy, and compatibility results.
- Environment, region, namespace, and resource scope.
- Rollout strategy, traffic weights, and capacity.
- Business impact and known risks.
- Rollback target and data compatibility.
- Approval expiry and who approved.

### 7.1. Time-Bounded Approvals

Approvals should expire after a defined period. If waiting too long:

- The artifact may have been revoked or changed security status.
- Config/secret references may have rotated.
- Schemas or production state may have changed.
- Capacity and incident context may differ from when approval was given.

When an approval expires, the pipeline must re-evaluate gates and request fresh approval when needed. Never reuse old approvals indefinitely.

### 7.2. Approve Once, Execute Within One Scope

Approving a 5% Canary in region A does not automatically authorize:

- Increasing to 100%.
- Opening region B.
- Running destructive migrations.
- Modifying IAM/RBAC.
- Deploying a different service.
- Running arbitrary shell commands.

Promoting to the next wave requires the corresponding gate and permissions. A multi-wave plan can be pre-approved, yet each wave must still pass automated gates and remain within approved bounds.

## 8. GitOps: Humans Approve Desired State, Controllers Execute

In GitOps, Git stores desired state; the controller watches the repository and reconciles the cluster to the declared state.

A workflow:

1. CI builds the artifact and publishes the digest.
2. The pipeline creates a pull request updating manifests/Helm values/Kustomize image digest.
3. Reviewers inspect the diff and evidence.
4. Release approvers approve the pull request or promotion request per policy.
5. Merge into the protected branch.
6. The GitOps controller detects the new revision and reconciles.
7. Health/business gates evaluate results.
8. If it fails, the pipeline opens a revert proposal or the controller holds paused state per design.

Key point: merging into Git is a change that can trigger deployment. Protected branch merge rights must therefore be governed equivalently to release permissions.

### 8.1. Do Not Let Controllers Grant Themselves Additional Permissions

GitOps controllers typically need repository read access and cluster resource write access. They should not have permission to edit `ClusterRole`/RBAC to expand their own scope unless explicitly designed by platform governance with approval policies.

Separate repositories or folders by trust boundary:

- Application workload manifests.
- Platform/cluster administration.
- Security policies/RBAC.
- Secret references/ExternalSecret definitions.

Do not allow an ordinary application pull request to alter cluster-wide permissions.

### 8.2. Reconciliation and Manual Approvals

Manual approval can take place before merging production desired state. After merging, the controller automatically reconciles to the approved state. If a pause is needed before the controller applies, use environment gates, promotion branches, or approval mechanisms inside the deployment controller.

Avoid editing the cluster directly to "bypass" GitOps. Drift from manual edits may be overwritten by the controller, and actual state will no longer match approval history.

## 9. Scoped Automated Permissions in Kubernetes

Example Role restricting a deployer to a single namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-deployer
  namespace: orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch"]
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "patch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

RoleBinding binding the Role to a service account:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-deployer-binding
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: orders-deployer
    namespace: orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-deployer
~~~

This is a minimal example. Real controllers may need to read ReplicaSets, Events, Services, or patch other resources; grant exact required permissions after observing the workflow. Never grant `*` wildcards just to make a pipeline work. If a pipeline needs to scale, `rollout undo`, or edit Ingress/HTTPRoute, grant specific permissions for those exact resources and namespaces.

### 9.1. Do Not Grant Read Access to All Secrets

A deployer usually only needs to reference Secret names in the Pod template; it does not need to read secret values. Avoid granting `get/list/watch` on `secrets` to pipelines unless required. Workload runtime service accounts are the identities that read needed credentials from the secret manager.

### 9.2. RBAC Does Not Replace Admission Policies

RBAC controls who can invoke API verbs on resources. Admission policies can inspect resource contents:

- Images must use digests or allowlisted registries.
- Privileged containers outside policy are forbidden.
- Arbitrary `hostPath`/`hostNetwork` is forbidden.
- Workloads cannot bind themselves to high-privilege service accounts.
- Namespace/cluster scopes cannot be modified beyond authority.
- Labels/annotations must include release identity.

Combining RBAC, admission policies, and supply-chain verification creates layered controls.

## 10. Using OIDC and Short-Lived Credentials

CI runners can use OIDC federation to exchange a short-lived identity token for cloud credentials instead of storing long-lived access keys in repository secrets.

General flow:

1. The runner receives an OIDC token from the CI platform.
2. Cloud IAM validates issuer, audience, subject, and claims.
3. Policy trusts only permitted workflows/repositories/branches/environments.
4. IAM issues temporary credentials with a scoped role.
5. The job uses credentials for the needed duration.
6. Credentials expire; the job does not retain indefinite access.

Claims must be tightly scoped:

- Specific repository/project.
- Protected branch or protected environment.
- Specific workflow/job if supported by the platform.
- Exact audience matching the cloud provider.
- Specific environment/tenant/account.

Do not trust an entire repository if any branch and pull request can receive the same production role. Workflows from forks or untrusted branches must never exchange tokens for production credentials.

### 10.1. Separating Runner Identity from Application Identity

Runners need deploy permissions during job execution; applications need runtime permissions to access databases/brokers/storage. These two identities should never be shared.

If an application Pod has cluster-deploy permissions, a runtime vulnerability could escalate to cluster control. If a CI runner uses the application's database credentials, runner compromise could lead to unnecessary data access.

## 11. Constraining Automated Actions with Allowlists

Instead of letting a pipeline run arbitrary shell commands, define allowed actions:

| Action | Allowed Inputs | Constraints |
| --- | --- | --- |
| Deploy image | Signed/approved digest | Only specific service and namespace |
| Change config | Validated config revision | No secret values from PRs |
| Set Canary weight | Value within approved range | Must not exceed maximum weight |
| Promote wave | Target region/ring in release plan | Prior gates must pass |
| Pause rollout | Specific release ID | Cannot pause other services |
| Route back | Verified stable target | Check data/schema compatibility |
| Rollback artifact | Target digest in release record | Do not alter secret lifecycles |
| Scale workload | Min/max replicas in policy | Must not exceed capacity/quotas |

Inputs must be validated for schema, type, enum, and range. Do not interpolate user input into shell commands or unescaped templates. A release approver approves specific actions; never issue a token able to execute arbitrary cluster commands.

### 11.1. Example Policy Scoping a Canary

~~~yaml
automationPolicy:
  service: orders-api
  namespace: orders
  allowedActions:
    - deploy_digest
    - set_canary_weight
    - pause_release
    - route_to_stable
  canary:
    allowedWeights: [5, 10, 25]
    maximumWeight: 25
  replicas:
    minimum: 3
    maximum: 12
  targets:
    - prod-ap-southeast
  requires:
    approvalForProduction: true
    artifactDigestVerified: true
    compatibilityGatePassed: true
    businessGatePassedBeforePromotion: true
~~~

This is an illustrative policy. Real systems must enforce it in controllers/admission/pipelines, not merely store YAML without enforcement. To increase Canary to 50% or add another region, the policy must be updated through a separate approval process.

## 12. Manual Approval for Each Deployment Strategy

### 12.1. Recreate

Approval must display:

- Expected downtime and maintenance window.
- Replica counts and spare capacity.
- Startup/health gates.
- Database/schema compatibility.
- Recovery plan if the new version fails to become Ready.

After approval, automation stops and starts only the approved workload. Do not automatically run destructive migrations if those migrations are not in the release plan and lack corresponding permissions/approvals.

### 12.2. Rolling Update

Approval binds to:

- Image digest and config revision.
- `maxSurge`/`maxUnavailable`.
- Replica counts and capacity.
- Readiness/startup probes.
- PodDisruptionBudget and cluster limits.
- Rollback target and mixed-version compatibility.

The controller can replace Pods incrementally and halt automatically if the rollout fails to progress. Permission to patch a Deployment must not mean permission to edit every resource in the namespace.

### 12.3. Blue-Green

Approval must specify:

- Blue/Green targets and image digest.
- Green test/synthetic results.
- Traffic switch scope.
- State/database compatibility.
- Duration to retain Blue.
- Route-back conditions.

Automation is permitted to shift traffic along the defined route. It should not automatically delete Blue right after cutover before the rollback window closes or data compatibility is verified.

### 12.4. Canary

Approval must specify:

- Cohort/region/user segment.
- Initial and maximum traffic weights.
- Observation window and minimum samples.
- Business/technical guardrails.
- Pause/abort behavior.
- Promotion steps and authority to increase traffic.

Automation may increase weight through approved levels as gates pass. If metrics are missing or anomalous, pause; if hard guardrails fail, abort per policy. Do not automatically jump to 100% just because a short window had no alerts.

## 13. Binding Approvals to Conditions and Time

Approvals should not exist indefinitely. They can be bound to:

- Release digest.
- Config revision.
- Secret reference generation (not secret values).
- Environment/cluster/region.
- Rollout strategy and maximum exposure.
- Database schema compatibility.
- Expiration timestamp.
- Approver and reason.

If any condition changes, the pipeline must require re-evaluation. For instance, if an approver signed off on digest A while the runner prepares to deploy digest B, the approval for A must not be used for B.

### 13.1. Preventing Time-of-Check to Time-of-Use (TOCTOU)

TOCTOU occurs when the checked object differs from the object actually used. To reduce risk:

1. Create an immutable release manifest.
2. Verify digest and policies.
3. Store approval bound to the manifest digest.
4. Immediately before execution, re-verify digest, target, and approval expiry.
5. Deploy the exact approved digest without re-resolving mutable tags.
6. Record actual results and controller revision.

If the target cluster or config changed since approval, revalidate before executing.

## 14. Break-Glass: Controlled Emergency Handling

Break-glass is an emergency access mechanism when normal workflows cannot meet incident response times. It is not an everyday shortcut.

A break-glass mechanism should have:

- Incident reason and ticket/incident ID.
- Identifiable individual or group identity.
- MFA/strong authentication.
- Minimal permissions and narrow scope.
- Short duration with automatic expiration.
- Logging of all actions with audit trails stored outside the affected system.
- Notification to incident commander/security owner.
- Independent post-incident review after resolution.
- Immediate revocation of permissions and credentials once the incident closes.

Do not use a shared admin password stored in a CI variable as break-glass. Do not allow break-glass to disable auditing, delete logs, or edit policies to hide actions.

### 14.1. Emergency Changes Do Not Skip Evidence

During severe incidents, approval paths may be shortened per emergency policy, yet you still must:

- Record requester and authorizer.
- Identify the specific action and target.
- Store artifact/config revisions.
- Record why normal workflow waiting was infeasible.
- Monitor outcomes and perform post-incident review.

## 15. Audit Trail and Traceability

Each approval/execution should record:

- Release ID, source commit, and artifact digest.
- Config revision and secret reference/version metadata.
- Environment, cluster, namespace, and resource.
- Creator, reviewer, approver, and executing workload identity.
- Request, approval, start, and completion timestamps.
- Diff content and policy version.
- Automated test/scan/health/business gate results.
- Actions executed and outcomes.
- Pause/abort/rollback reasons.
- Links to incidents, change requests, or pull requests.

Audit logs should be append-only or protected from the deploying identity. Runners must not have permission to delete their own logs. Do not log secret values, tokens, raw credentials, or unnecessary user data.

## 16. Controlling Drift Between Git and Cluster

In GitOps, desired state in Git and actual state in the cluster can diverge:

- Operators edit Deployments directly.
- Controllers are disabled or lose permissions.
- Resources are deleted out-of-band.
- Emergency changes have not yet been committed back to Git.
- Another pipeline deploys the same workload.

Policies should specify:

- Are manual mutations permitted?
- When may the controller reconcile back?
- By when must emergency changes be committed back to Git?
- Who is authorized to approve drift changes?
- How are unowned resources or resources lacking a release ID detected?

Do not let two controllers manage the same resource without clear ownership. When drift occurs, verify the source of change before automatically overwriting, especially for stateful or security-sensitive resources.

## 17. Hands-On Exercise: Approving Canary While Granting Scoped Deploy Permissions

### Context

The team is releasing `orders-api v3.2.0` to production:

- Artifact has been built and scanned; digest is fixed.
- GitOps pull request updates image digest and config revision.
- Canary starts at 5%, maximum 25%.
- Release approver must verify business/technical gates.
- Deploy controller is permitted to act only inside the `orders` namespace.
- A PR workflow from a fork can run unit tests, yet cannot read production secrets or deploy.

### Tasks

1. Identify who reviews code, who approves the release, and which identity deploys.
2. Specify what information the approver must see before signing off.
3. Design conditions so approval expires if the digest changes.
4. Constrain deploy controller actions and maximum Canary weight.
5. Explain why runners from forks cannot receive production credentials.
6. Define behavior when business metrics lack data or hard guardrails fail.
7. Construct an audit record for a promotion.

### Suggested Solution

Developers open pull requests; independent reviewers evaluate code and tests; the release approver confirms the production release manifest; the GitOps controller executes after the manifest merges into the protected branch. Build runners from forks only have permissions to read source and run tests, with no OIDC trust condition for production roles.

Approval binds to release ID, image digest, config revision, namespace, strategy, and maximum weight 25%. Before deploying, the controller verifies digest and approval validity. The controller only patches allowlisted workloads/routes in the `orders` namespace; it has no permissions to read all Secrets or modify ClusterRoles. If business metrics lack data, freeze promotion; if data integrity hard guardrails fail, abort and run tested recovery actions. All actions log actor, identity, digest, target, gate results, and timestamp.

## 18. Checklist for Coordinating Approvals and Automation

### Approvals

- [ ] Approvals bind to immutable release manifests/digests.
- [ ] Reviewers, approvers, and executors have distinct responsibilities.
- [ ] Protected branches/environments and SoD are configured.
- [ ] Approvers see diffs, tests, scans, compatibility, impact, and rollback plans.
- [ ] Approvals have scopes, expiries, and invalidation conditions.
- [ ] Significant digest/target/config changes require revalidation.

### Automation Permissions

- [ ] Build runners are separated from deploy identities.
- [ ] CI uses OIDC/workload identities and short-lived credentials where supported.
- [ ] Permissions are scoped by resource, action, target, time, and environment.
- [ ] Wildcard/admin permissions are not granted just for pipeline convenience.
- [ ] Deployers do not read Secret values when references suffice.
- [ ] Actions/inputs have schemas, allowlists, and ranges.
- [ ] Automation cannot grant itself additional permissions.

### GitOps and Rollouts

- [ ] Git is a protected desired-state source.
- [ ] Controllers have clear ownership and minimal permissions.
- [ ] Drift and emergency mutations have reconciliation workflows.
- [ ] Recreate/Rolling/Blue-Green/Canary have appropriate approval scopes.
- [ ] Canary maximum weights and promotion gates are enforced.
- [ ] Rollback targets are compatible with current schemas/state.

### Auditing and Recovery

- [ ] Record release ID, digest, config/secret references, and actors.
- [ ] Audit logs are protected from deploy identities.
- [ ] Pauses/aborts/rollbacks have reasons and evidence.
- [ ] Break-glass uses MFA, expiry, scope, and post-incident review.
- [ ] Secret values do not appear in logs/release records.
- [ ] Expired approvals, digest mismatches, permission denials, and rollbacks have been rehearsed.

## Key Takeaways

Manual approval authorizes a specific release decision; automation executes the exact actions within the approved scope. Approvals must bind to artifact digests, config revisions, environments, rollout strategies, and expirations. Build, review, approval, deployment, and verification should have separate responsibilities and identities.

GitOps controllers and CI runners require least-privilege permissions scoped by resource, action, target, and duration. Use immutable artifacts, workload identities/short-lived credentials, policy-as-code, and allowlists; never grant `cluster-admin` or arbitrary shells merely to reduce clicks. When changes exceed approval scope, data is missing, or conditions no longer hold, pause and re-evaluate. Break-glass is strictly for incidents, with auditing and post-incident review. The goal is for humans to control risky decisions while machines execute repeatable steps in a bounded, traceable manner.
