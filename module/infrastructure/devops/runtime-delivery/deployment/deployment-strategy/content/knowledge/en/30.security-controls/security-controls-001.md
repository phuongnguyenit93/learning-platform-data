# Least Privilege for Deployment, Traffic Shifting, and Feature Flag Operations

> **Chapter: Security and Controls.** In the DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resource usage, and risk levels; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud platforms. This lesson designs least-privilege permissions for three groups of operations that directly impact production: modifying workloads, adjusting traffic, and toggling feature flags.

## 1. Why Must Deployment Permissions Be Restricted?

A pipeline may deploy valid code yet still cause an incident if its identity holds overly broad permissions. For example, a deploy token with cluster administrator privileges could accidentally delete a namespace, read Secrets belonging to another service, modify RBAC, or route traffic to an untested backend.

Three groups of operations require separate controls:

- **Deploy workload:** changing the image, Pod template, replicas, config references, or rollout strategy.
- **Traffic routing:** switching between stable/candidate backends, changing Canary weights, or modifying routes or load balancer targets.
- **Feature flag:** enabling/disabling features, changing cohorts, percentage rollouts, or policies by tenant/region.

These operations may belong to the same release, yet they do not necessarily require the same permissions. A person or automation may be allowed to deploy an approved image without being permitted to raise Canary traffic to 100%; may shift traffic between two allowlisted backends without being permitted to edit hostnames or create new routes; or may read flag states without being permitted to enable a payment flag in production.

**Least privilege** means each identity receives only the exact actions, resources, environments, and duration needed to complete its task. Permissions must be scoped to a specific objective, re-checked at execution time, and audited.

## 2. Threat Model and Trust Boundaries

Before granting permissions, identify what can be abused:

| Risk Source | Example | Consequence |
| --- | --- | --- |
| Untrusted pull request | Workflow from a fork running arbitrary scripts | Exposure of deploy credentials or gaining production access |
| Compromised build runner | Malicious dependency/build script | Artifact tampering or token theft |
| Overly broad deploy token | Holds cluster-admin or permission to read all Secrets | Privilege escalation and out-of-scope data access |
| Unrestricted route mutation | Can modify any hostname/backend | Routing traffic to the wrong or unsafe backend |
| Overly broad flag admin | Can toggle any flag in any environment | Activating unready features or altering business logic |
| Unbound approval | Approving digest A while deploying digest B | Deploying unreviewed content |
| Non-independent audit | Runner has permission to delete logs | Inability to trace incidents |

Boundaries that should be separated:

1. **Source/build trust:** source code, dependencies, build runners, and artifact registry.
2. **Release approval:** reviewers and release approvers.
3. **Deployment control plane:** controllers authorized to modify workloads.
4. **Traffic control plane:** dedicated controllers or APIs that modify routes/weights.
5. **Feature flag control plane:** service managing flags and policies.
6. **Runtime identity:** the application reading config/secrets and calling dependencies at runtime.

Do not share a single credential across all of these boundaries. If a runner is compromised, the blast radius must be confined to that runner's exact responsibilities.

## 3. Distinguishing Users, Pipelines, and Runtime Identities

Each identity serves a different purpose:

| Identity | Responsibility | Recommended Permissions |
| --- | --- | --- |
| Developer | Author source/manifest changes | Push branches, open pull requests |
| Reviewer | Evaluate code and configuration | Review/approve according to policy |
| Release approver | Authorize a release to a specific environment | Approve release manifests with a digest |
| Build runner | Build, test, scan, and publish artifacts | Read source, write to the designated registry/project |
| Release orchestrator | Verify approvals and coordinate release steps | Read metadata, invoke allowlisted actions |
| Deploy controller | Update managed workloads | Patch only designated workloads in the granted namespace |
| Traffic controller | Apply approved route/weight changes | Modify only designated routes or managed custom resources |
| Flag administrator | Modify flags/policies within scope | Write only to the designated project, environment, and flags |
| Runtime service account | Run the application and call dependencies | Read only required secrets/configs and call required APIs |
| Auditor | Inspect change history | Read-only audit access, no modification rights |

A build runner does not need production deploy permissions. A runtime service account does not need permission to patch Deployments. A traffic controller does not need permission to read database passwords. The Flag SDK inside an application typically only needs to read flag evaluation results; it does not need flag administration rights.

### 3.1. Separating Change Authors and Approvers

For production, apply separation of duties according to risk level:

- Pull request authors do not perform final self-approval when policy requires an independent reviewer.
- People who modify RBAC do not self-grant and self-approve the permissions they just created.
- Approvers confirm the exact release ID, artifact digest, environment, and traffic scope.
- Automation executes only while the approval remains valid and inputs have not changed.

Approval is a condition of the release gate; it does not grant API permissions by itself. An action is executed only when both a valid approval exists and the executing identity holds the corresponding authorization.

## 4. Permission Model by Action, Resource, Environment, and Time

A permission should be described across multiple dimensions rather than merely saying "allowed to deploy":

| Dimension | Question to Constrain | Example |
| --- | --- | --- |
| Action | What can be done? | Deploy digest, pause rollout, set traffic weight, update flag |
| Resource | Which object can be modified? | Deployment orders-api, HTTPRoute orders-api, flag checkout-v2 |
| Environment | Where? | Development, staging, production |
| Target | Where can traffic be routed? | Allowlisted stable/candidate backends |
| Range | Within what limits can it change? | Canary max 25%, replicas 3–12 |
| Condition | When is it permitted? | Valid approval, scan passed, health gate passed |
| Time | How long does the permission last? | Token valid only for the duration of the job |
| Identity | Who is executing? | OIDC subject of a protected production workflow |

Example of a sufficiently specific permission:

> The release orchestrator is permitted to request deployment of an approved image digest for Deployment `orders-api` in the `production` namespace; the traffic controller is permitted to increment the `orders-api` route through 5%, 10%, and 25% when release gates pass; the flag administrator is permitted to enable `checkout-v2` for an approved cohort in production. Permissions expire with the release and do not include reading Secrets or modifying RBAC.

## 5. Workload Deployment Permissions

Modifying a Pod template can alter far more than just the image:

- Container image, command, and arguments.
- Environment variables, ConfigMap/Secret references.
- ServiceAccount and runtime permissions.
- Security context, capabilities, and volume mounts.
- Network behavior, ports, and probes.
- Replica count, resources, and scheduling constraints.

Therefore, permission to patch a Deployment is powerful. Without additional policies, an actor could patch the Pod template to attach a privileged ServiceAccount or mount data it is not authorized to read.

### 5.1. Splitting Deploy Permissions

A safer model:

1. CI builds and publishes an immutable artifact.
2. The release orchestrator verifies the digest, provenance, scan results, and approval.
3. The orchestrator sends a well-structured deploy request with a clear schema to the deployment controller.
4. The controller validates the release manifest, target, and policies.
5. The controller modifies only the managed workload.
6. Health gates and business gates verify the outcome.

The CI runner does not receive `cluster-admin`. It does not send arbitrary shell commands or arbitrary manifests to production.

### 5.2. Kubernetes RBAC: Restricting by Namespace and Resource Name

Example Role for a controller dedicated to deploying `orders-api`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-deployment-controller
  namespace: production
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["events"]
    verbs: ["get", "list", "watch"]
~~~

RoleBinding binds the permissions to a dedicated service account:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-deployment-controller
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-deployment-controller
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-deployment-controller
~~~

This example restricts the API resources and namespace. `resourceNames` helps restrict supported operations to a specifically named object; verbs such as `list`/`watch` follow field-selector filtering rules, and not all requests are constrained in the same way. Verify actual behavior using the cluster's authorization test.

**Important limitation:** Kubernetes RBAC does not restrict at the field level. Permission to patch Deployment `orders-api` still allows modifying other fields in that object, including the Pod template. RBAC also does not independently verify that an image digest is approved or prohibit changing `serviceAccountName`.

Therefore, the Role above should belong to a trusted controller rather than being granted directly to every CI job. Combine it with admission policies or controller validation to constrain:

- Allowed image registries and digests.
- Allowed runtime ServiceAccounts.
- Security context and volume mounts.
- Config/Secret references on the allowlist.
- Min/max replicas and resource requests/limits.
- Release ID/approval metadata.

### 5.3. Dedicated ServiceAccounts and Short-Lived Tokens

Create a dedicated service account for each controller. Do not use the `default` service account for pipelines.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-deployment-controller
  namespace: production
automountServiceAccountToken: false
~~~

If a controller needs to call the Kubernetes API, issue tokens using the platform-supported workload identity/token projection mechanism and mount them only into that controller. Do not automatically mount tokens into every Pod simply because a service account exists in the namespace.

Do not embed long-lived tokens in CI secrets. For cloud IAM, prefer OIDC federation or workload identity with short lifetimes and strict trust conditions.

## 6. Controlling Traffic-Shifting Permissions

Shifting traffic can affect all users even when code does not change. Overly broad "edit Ingress" or "patch HTTPRoute" permissions can allow someone to:

- Change the hostname or path.
- Route a backend to an unapproved service.
- Remove TLS or change the parent Gateway.
- Send traffic to another namespace.
- Raise Canary traffic from 5% to 100%.
- Delete routes or create unintended access paths.

Separate traffic permissions from deploy permissions. The deployment controller can deploy the candidate; only the traffic controller is allowed to shift routes after gates pass.

### 6.1. Defining Explicit Routing Actions

Instead of granting generic route-editing permissions, expose constrained actions:

| Action | Allowed Inputs | Constraints |
| --- | --- | --- |
| Preview candidate | Release ID and candidate backend | Internal only, do not open a public route |
| Set Canary weight | 5, 10, or 25 | Must not exceed approved maximum weight |
| Promote stable | Candidate that passed gates | Only the designated service and route |
| Pause rollout | Release ID | Keep the current route unchanged |
| Route back | Verified stable backend | Only when compatibility gates allow |
| End rollback window | Release ID and approval | Do not delete old pool before cleanup conditions are met |

The controller must validate the backend name, namespace, port, hostname, weight range, and approval scope before modifying a route.

### 6.2. Example Role Scoped to an HTTPRoute

The following example allows the traffic controller only to read and patch a single HTTPRoute:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-traffic-controller
  namespace: production
rules:
  - apiGroups: ["gateway.networking.k8s.io"]
    resources: ["httproutes"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch", "update"]
~~~

The RoleBinding must bind to the traffic controller's dedicated service account. Do not grant permissions to modify `Gateway`, `GatewayClass`, `ReferenceGrant`, or all `HTTPRoute` objects if the workflow only needs to adjust weights on the `orders-api` route.

Even so, patching an HTTPRoute can still change many route fields. An admission policy or dedicated controller is needed to enforce:

- Hostnames and `parentRefs` do not change outside the allowlist.
- Backends are strictly registered stable/candidate Services.
- Ports and namespaces are correct.
- Total weights are valid.
- Maximum candidate weight does not exceed the release approval.
- No arbitrary backends or external redirects are added.

### 6.3. Controlling Canary Percentages

Suppose a release is approved with a maximum weight of 25%. The traffic controller must not be permitted to raise it to 50% merely because an operator sends an API-valid request.

Policy must verify:

1. Release ID matches the route.
2. Candidate artifact digest matches the release manifest.
3. Approval has not expired.
4. Weight is within the approved list.
5. Technical/business gates from the previous step have passed.
6. Stable backend remains healthy.
7. No hard guardrail violation or active incident is open.

If metrics are missing or stale, pause promotion. Do not interpret "no alerts" as "gates passed."

## 7. Controlling Feature Flag Modification Permissions

A feature flag is a control plane capable of changing application behavior without deploying code. Therefore, write access to flags can be equivalent to permission to change production logic.

For example, a flag can:

- Enable checkout v2.
- Switch the payment provider.
- Enable dual-read/dual-write migration.
- Allow a group of tenants to use a new API.
- Disable a dependency kill switch.
- Alter business limits or policies.

An authorization flaw could enable an unready feature for all users or open an unplanned payment/transaction path.

### 7.1. Separating Read and Write Permissions

| Actor | Appropriate Permissions |
| --- | --- |
| Runtime SDK | Read/evaluate flags by environment and context |
| Developer | Propose flag changes via pull request or change request |
| Flag operator | Modify specific flags in granted environments |
| Release approver | Approve flags, cohorts, percentages, and durations |
| Auditor | View history, targeting, and change authors |

Do not embed a flag service's admin API key into the application. Runtime SDKs typically only need a client key or read-only credential per the provider's mechanism. Admin permissions belong strictly in the control plane.

### 7.2. Scoping Flag Permissions

Restrict permissions by:

- Project or workspace.
- Environment (development, staging, production).
- Specific flag key.
- Action (read, update value, change targeting, archive).
- Cohort/tenant/region allowlist.
- Maximum rollout percentage.
- Approval and change window.

An operator may be allowed to toggle the `checkout-v2` flag in staging while lacking permission to change `payment-live-mode` in production.

### 7.3. Do Not Treat Feature Flags as Authorization

Feature flags control feature visibility or behavior; they do not replace access control checks. APIs must still enforce server-side authorization on every request. Never use a flag to grant admin privileges or bypass tenant isolation.

### 7.4. Flags Can Cause Non-Rollbackable Side Effects

Turning off a flag does not delete written data, reverse payments, recall sent emails, or restore schemas. Before enabling a flag:

- Identify the behavior and side effects.
- Determine whether the data remains compatible with old code.
- Establish a kill switch and owner.
- Set cohort/percentage/expiry.
- Verify metrics and auditing.
- Prepare data repair or roll-forward procedures if the flag creates new state.

## 8. OIDC and Short-Lived Credentials for CI/CD

CI runners can use OIDC federation to obtain temporary credentials from cloud IAM instead of storing long-lived access keys in repository secrets.

General flow:

1. A trusted workflow requests an OIDC token.
2. IAM validates the issuer, audience, subject, and claims.
3. The trust policy permits only the designated repository, protected branch, workflow, and environment.
4. IAM issues short-lived credentials bound to a narrow role.
5. The job executes the approved action.
6. The credentials expire after a short period.

Claims to restrict:

- Specific repository/project.
- Protected branch or protected environment.
- Specific workflow/job if supported by the platform.
- Audience matching the cloud provider.
- Target cloud account/project and environment.

Do not grant production roles to all branches or pull requests from forks. Untrusted workflows must never be allowed to exchange tokens for deploy credentials.

### 8.1. Separating Roles by Function

Separate roles can be created for:

- Artifact publisher: write only to the designated repository in the registry.
- Deployment role: request deployments for a specific service/namespace.
- Traffic role: adjust weights for a designated route.
- Flag role: modify a group of flags in a single environment.
- Audit role: read release/audit records.

Do not create a single `release-admin` role with all of the above permissions simply to reduce configuration effort. If an orchestrator needs to invoke multiple controllers, use an intermediary API and authorize each action individually.

## 9. Secrets and Runtime Permissions Do Not Belong to Deploy Permissions

Deployment permissions should not automatically include permission to read secret values. Deployers usually only need to know a Secret reference or secret version metadata.

Separate:

- CI/deploy identity: updates workload templates with approved references.
- Runtime identity: reads credentials needed by the application.
- Secret manager admin: creates, rotates, revokes, and grants permissions on secrets.

Do not grant permission to read all Kubernetes Secrets to the deployer. Avoid placing passwords/tokens in manifests, annotations, release records, or logs. If a deploy controller needs to verify a secret reference, provide only status/version metadata via a secure API.

Similarly, a traffic controller does not need permission to read database passwords; a feature flag controller does not need permission to patch Deployments. Permissions should follow duties, not convenience.

## 10. Admission Policies and Policy-as-Code

RBAC determines which API actions an identity may call on a resource. It does not always control the field-level contents of an object. Admission policies or controller validation can inspect contents before accepting a change.

### Deployment Policy

- Only images from allowlisted registries, pinned by digest.
- Only approved runtime service accounts.
- Prohibit privileged containers and `hostPath` outside policy.
- Bound replicas/resources.
- Allow only allowlisted ConfigMap/Secret references.
- Require release ID, config revision, and artifact metadata.

### Traffic Policy

- Only modify routes with a valid owner and release ID.
- Only select registered stable/candidate backends.
- Disallow unauthorized hostname, TLS, or parent Gateway changes.
- Candidate weight must not exceed the approved level.
- Disallow routing to namespaces or services outside the allowlist.

### Feature Flag Policy

- Sensitive flags require independent approval.
- Production percentages have upper bounds.
- Cohorts/tenants must be on the allowlist.
- Flags have an owner and an expiry/cleanup date.
- Flag changes are audited.
- Disallow flags that bypass authorization or security controls.

Policy-as-code must be enforced at the control plane. A YAML file describing a policy without an admission controller or validator enforcing it does not establish a protective boundary.

## 11. Approval Scope Must Match the Action

An approval should not simply state "release approved." It must specify:

- Release ID and artifact digest.
- Service, environment, cluster, and namespace.
- Config revision/secret reference metadata.
- Traffic route and maximum weight.
- Feature flag key, cohort, and percentage.
- Validity window.
- Required health/business gates.
- Rollback target and data compatibility.

If an approver approves 10% Canary while the controller is permitted to raise it to 100%, the approval scope and execution permissions do not match. Constrain both sides: approvals must not grant beyond permissions, and controllers must not execute beyond the approval scope.

### 11.1. Preventing Post-Approval Changes

Before executing:

1. Read the immutable release manifest.
2. Verify the artifact digest and config revision.
3. Verify the approval has not expired.
4. Verify the target environment and resource scope.
5. Check the current policy version and guardrails.
6. Execute only the exact approved action.
7. Record the actual state and outcome.

If the digest, target, route, flag percentage, or policy changes, require revalidation or a new approval according to policy.

## 12. Break-Glass and Emergency Permissions

Break-glass is intended for incidents when normal processes cannot meet response time requirements. Do not use it as a permanent backup admin account.

A break-glass process requires:

- Traceable individual identity.
- MFA/strong authentication.
- Incident ID and justification.
- Specific scope/resource/action.
- Short lifetime with automatic expiration.
- Audit logs stored outside the operator's control.
- Notification to the incident commander/security owner.
- Independent post-incident review.
- Immediate revocation of credentials/permissions after the incident.

For example, an operator may need to route traffic back to stable during an incident. Grant route-back permission to a known backend rather than permission to edit all routes, IAM, or organization-wide feature flags.

## 13. Audit Trails and Permission Observability

Every critical action must record:

- Actor (user or workload identity).
- Action and resource.
- Environment, cluster, namespace/project.
- Release ID and artifact digest.
- Config revision, route weight, or flag revision.
- Approval ID, approver, and expiry.
- Policy version and authorization decision.
- Timestamp, request ID, and execution result.
- Reason for pause, abort, override, or break-glass.

Do not log secret values, tokens, or sensitive payloads. Audit logs should be append-only or stored in a system where the deploy identity cannot modify or delete them.

### 13.1. Alerts for Anomalous Permissions

Configure alerts for:

- New or modified Role/RoleBinding/ClusterRoleBinding objects.
- Service accounts granted unusually broad permissions.
- Deployments changing `serviceAccountName` or security context.
- Images from outside the allowlisted registry.
- HTTPRoute changing hostname/backend/parentRef unexpectedly.
- Canary weight exceeding the maximum.
- Sensitive production flags enabled outside change windows.
- OIDC tokens from untrusted branches/workflows.
- Break-glass actions or interrupted audit logging.

## 14. Pre- and Post-Deployment Permission Verification

### 14.1. Kubernetes Authorization Tests

You can use `kubectl auth can-i` to verify whether an identity is permitted to perform an action:

~~~bash
kubectl auth can-i patch deployments/orders-api \
  --namespace production \
  --as system:serviceaccount:production:orders-deployment-controller

kubectl auth can-i get secrets \
  --namespace production \
  --as system:serviceaccount:production:orders-deployment-controller

kubectl auth can-i patch httproutes.gateway.networking.k8s.io/orders-api \
  --namespace production \
  --as system:serviceaccount:production:orders-traffic-controller
~~~

Expected results by design:

- The deployment controller can patch only its assigned Deployment.
- The deployment controller cannot read Secrets if it has no need to.
- The traffic controller can patch only its assigned HTTPRoute.
- Neither identity has cluster-admin permissions or permission to modify RBAC.

Note: `can-i` checks authorization at the RBAC/authorizer layer; it does not prove an admission policy will accept the object, does not check field-level business rules, and does not validate release approvals. Both positive and negative paths must be tested in staging.

### 14.2. Key Negative Tests

- Attempt to patch another service's Deployment.
- Attempt to change the image to a registry outside the allowlist.
- Attempt to attach a high-privilege ServiceAccount.
- Attempt to read a Secret not belonging to the service.
- Attempt to change the hostname/parent Gateway of an HTTPRoute.
- Attempt to increase Canary weight beyond the maximum.
- Attempt to enable a sensitive flag without approval.
- Attempt to use an expired token or one from a forked workflow.
- Attempt to execute after an approval has expired.

A sound policy must explicitly reject out-of-scope operations while recording the reason for rejection.

## 15. Applying Least Privilege by Deployment Strategy

| Strategy | Deploy Permissions | Traffic Permissions | Feature Flag Permissions | Required Gates |
| --- | --- | --- | --- | --- |
| Recreate | Replace workload for the designated service; scoped stop/start permissions | May need endpoint drain/enable | Only flags in the release plan | Maintenance window, readiness, and recovery |
| Rolling Update | Patch designated Deployment and monitor rollout | Keep route stable; only controller updates endpoints if needed | Keep flags compatible across old/new Pods | maxSurge/maxUnavailable, health, and compatibility |
| Blue-Green | Create/update allowlisted candidate pool | Internal preview, then cut over stable route | Can scope flags to Green/candidate cohort | Candidate health, data compatibility, cutover approval |
| Canary | Deploy candidate and scale within range | Increase weight according to approved steps | Enable flags for approved cohorts/percentages | Min sample, observation window, and hard guardrails |

### 15.1. Recreate

Stopping and starting workloads can cause downtime. Restrict actions by service and maintenance window. Do not allow pipelines to modify network policies or run out-of-scope database migrations.

### 15.2. Rolling Update

The controller can patch the Pod template and observe the rollout. Constrain `maxSurge`/`maxUnavailable` via policy or controller validation; prevent a single job from scaling multiple workloads simultaneously outside the plan.

### 15.3. Blue-Green

The deploy controller manages the candidate pool; the traffic controller may only preview and cut over between two registered backends. Do not grant permission to delete Blue immediately after cutover while the rollback window is still open.

### 15.4. Canary

Separate permissions for deploying the candidate, setting route weights, and toggling feature flags. A release may be authorized to deploy a candidate while permitted to route at most 10%; increasing further requires the corresponding gate/approval. Do not use flags to expand data access or bypass server-side authorization.

## 16. Hands-On Exercise: Designing Permissions for a Canary Release

### Scenario

The team is releasing `orders-api` v3.2.0 to production:

- The candidate is deployed in the `production` namespace.
- Canary starts at 5%, capped at 25%.
- The release includes the `checkout-v2` flag, enabled only for an approved test cohort.
- CI from forks is allowed to run unit tests.
- A GitOps controller synchronizes desired state.
- A traffic controller manages the `orders-api` HTTPRoute.

### Tasks

1. Choose identities for build, deploy, traffic, and flags.
2. Specify what permissions each identity needs and does not need.
3. Design the approval scope for image digest, route weight, and flag cohort.
4. Define policies blocking routes to unapproved backends.
5. Explain why CI from forks must not receive production credentials.
6. Write negative tests for Secret read access and raising weight above 25%.

### Suggested Solution

The build runner only reads source, runs tests, and publishes artifacts to an authorized repository. The release orchestrator verifies the digest and approval. The deployment controller patches only Deployment `orders-api` and does not read Secrets. The traffic controller patches only HTTPRoute `orders-api`, selects only allowlisted stable/candidate Services, and cannot exceed a weight of 25%. The flag administrator can modify only `checkout-v2` in production for the approved cohort; the runtime SDK only reads/evaluates flags.

Approval is bound to the release ID, digest, namespace, route, 25% maximum weight, flag key, cohort, and expiration. Admission/controller validation rejects unallowlisted backends, 50% weight, new hostnames, or sensitive flags lacking approval. Workflows from forks fail OIDC trust conditions and therefore do not receive production roles. Negative tests verify the deployer cannot read Secrets and the traffic controller cannot exceed the maximum weight.

## 17. Least-Privilege Release Checklist

### Identity and Approval

- [ ] Build, deploy, traffic, flag, and runtime identities are separated.
- [ ] Authors, reviewers, and approvers have clear responsibilities.
- [ ] Approval is bound to release ID, digest, environment, and action scope.
- [ ] Approval has an expiry and is invalidated if the target/digest changes.
- [ ] Workflows from untrusted forks/branches do not receive production credentials.

### Workload Deployment

- [ ] The deployer operates only within the designated namespace and resources.
- [ ] `cluster-admin` or wildcard permissions are not granted.
- [ ] Image registries/digests and runtime ServiceAccounts are allowlisted.
- [ ] Admission/controller validation constrains sensitive fields.
- [ ] The deployer does not read Secrets when only references are needed.
- [ ] Tokens/credentials are short-lived and audited.

### Traffic Routing

- [ ] The traffic controller is separated from the deploy controller.
- [ ] Only managed routes can be modified.
- [ ] Backends, hostnames, ports, and namespaces are allowlisted.
- [ ] Maximum Canary weight is enforced.
- [ ] Pause/abort/route-back have conditions and audit logging.
- [ ] The stable pool is not deleted before the rollback window ends.

### Feature Flags

- [ ] The runtime SDK has read/evaluate permissions only.
- [ ] Admin writes are scoped by project/environment/flag.
- [ ] Sensitive flags require independent approval.
- [ ] Cohort/percentage/expiry are defined.
- [ ] Flags do not replace authorization.
- [ ] Ownership, audit, and a flag cleanup plan exist.

### Testing and Auditing

- [ ] Positive and negative authorization tests exist.
- [ ] RBAC, admission policies, and controller validation are tested.
- [ ] Audit logs are outside the deploy identity's modify/delete permissions.
- [ ] Alerts exist for anomalous permissions and break-glass usage.
- [ ] Permission denied, approval expiry, and route-back scenarios have been rehearsed.

## Key Takeaways

Deploying workloads, shifting traffic, and toggling feature flags are three independent permissions. Separate identities for build, deploy, traffic, flags, and runtime; restrict them by action, resource, environment, target, range, approval, and lifetime. A CI runner does not need `cluster-admin`, a deployer does not need to read every Secret, a traffic controller does not need to modify RBAC, and a runtime SDK does not need flag write access.

Kubernetes RBAC restricts API resources and namespaces but does not natively enforce field-level constraints; combine it with admission policies or controller validation to block unallowlisted images, ServiceAccounts, backends, hostnames, and traffic weights. Feature flag admins must be scoped by project/environment/key/cohort; flags never replace authorization. Use OIDC/short-lived credentials, approvals bound to release digests, negative tests, and independent audits. Allow automation to execute only approved actions and halt whenever policy or health gates fail.
