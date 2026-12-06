# Post-Apply Verification and Operational Handover

A successful IaC run only indicates that the tool executed the planned operations without reporting deployment-level errors. It does not prove the system is ready to serve users, network paths work properly, access is tightly scoped, or operations teams have enough information to take ownership.

After the apply step, the pipeline must verify results against live infrastructure, validate operational readiness conditions, and assemble a traceable handover package. This package tells operators which version was deployed, which resources changed, where services are accessed, how to check health, which alerts to monitor, and how to respond to incidents.

This article focuses on two interconnected tasks: **post-apply verification** and **operational handover** in Infrastructure as Code CI/CD workflows.

## 1. Why is post-apply verification necessary?

An apply can provision resources cleanly while leaving a broken or unready system. Examples:

- A virtual machine is `running`, yet the service inside has not started.
- A load balancer exists, yet has zero healthy targets.
- A DNS record exists, yet points to an old endpoint.
- The application can reach the API, yet cannot read secrets or connect to the database.
- A Pod is created, yet its readiness probe has not passed.
- A database is `available`, yet lacks backups or capacity alerts.
- Network rules allow required traffic, yet accidentally open access from untrusted sources.

Therefore, distinguish the following states:

| State | Meaning | Evidence |
|---|---|---|
| Apply succeeded | Tool finished execution steps in the run | Exit code, logs, and apply output |
| Resources provisioned | Platform reports resources created or updated | Resource status from cloud API |
| Connectivity working | Clients from valid sources reach endpoints | DNS, TCP, TLS, or HTTP tests |
| Service ready | Workloads can accept and process requests | Readiness, target health, smoke tests |
| Ready for operations | Owners have information, access, alerts, and runbooks | Accepted handover record |

A reliable CI/CD workflow validates these layers before marking a deployment complete or promoting to the next environment.

## 2. Defining acceptance criteria before deployment

Do not wait until after apply to figure out what to check. Acceptance criteria must be defined when designing the change or opening the pull request.

Each criterion should specify:

- Component or service to verify.
- Expected condition and pass threshold.
- Test execution vantage point: runner, subnet, cluster, or operations host.
- Identity used to execute the check.
- Wait window and timeout.
- Evidence source.
- Owner accountable if the test fails.

Examples:

| Component | Acceptance condition | Verification vantage point |
|---|---|---|
| Internal API | DNS resolves accurately, valid TLS, readiness returns HTTP 200 | Runner inside private network |
| Database | TLS connection and read-only query succeed | Test workload with runtime identity |
| IAM role | Can read assigned secrets and is denied out-of-scope secrets | Job assuming exact application role |
| Load balancer | Healthy targets present and listener on right port | Pipeline via cloud API and health endpoint |
| Backups | Backup policy enabled, initial backup completed | Backup API and monitoring system |
| Monitoring | Metrics and logs appear, alert rules loaded | Observability platform |

Criteria must test both positive and negative conditions. For example, an application must reach its own database and be denied access to another team's production database.

For high-risk changes, define stop conditions upfront. If security or data integrity checks fail, the pipeline must block promotion and escalate results to the accountable owner.

## 3. Binding verification results to the exact deployment

Post-apply evidence is only useful if tied to a specific deployment. Pipelines should record at minimum:

- Commit SHA or source version.
- Module versions and provider lock file.
- Environment, account/project, region.
- Root configuration, workspace, and backend/state key.
- Pipeline run ID and execution timestamp.
- Executing identity or role.
- Reviewed plan and corresponding apply run.
- Test suite and test runner version.
- Per-test outcomes and execution duration.

Never store just a single line saying "deployment successful." If an incident happens days later, operations teams need to know exactly which commit altered networking, IAM, databases, or services.

Artifacts such as plan files, state exports, and logs can hold sensitive details. When retaining them for audit, place them in access-controlled artifact stores with appropriate retention periods. Never post raw state or plans into public logs or unprotected tickets.

## 4. Checking target environment and identity before verification

A test can pass while running against the wrong account, subscription, project, or cluster. Therefore, verify deployment context before calling endpoints or testing permissions.

AWS example:

~~~bash
aws sts get-caller-identity
~~~

The pipeline can compare the returned account ID against the environment's declared value. For Kubernetes, verify context and namespace:

~~~bash
kubectl config current-context
kubectl get namespace application
~~~

Verify:

- Account or project ID.
- Region and provider alias.
- Role or workload identity.
- Backend and workspace.
- Namespace or cluster context.
- Commit and artifact version.
- Environment label.

If any key value mismatches, halt verification. Do not continue checking endpoints or running smoke tests under the wrong identity, as passing results create a false sense of security.

The identity used for verification should also follow least privilege. Health-check jobs usually need only status read access or endpoint invocation rights, not infrastructure admin permissions.

## 5. Reconciling apply results with resources and outputs

After apply, fetch needed outputs from the root configuration and reconcile them against platform resources.

Terraform example:

~~~bash
terraform output -raw service_endpoint
terraform state list
~~~

Retrieve only non-sensitive outputs needed for verification. `terraform output -json` can expose values of `sensitive` outputs in JSON data; never write full output into logs or unprotected artifacts.

For each critical resource, verify:

- Resource ID and identifier name are accurate.
- Account, region, project, or subscription is correct.
- Resource status is in the expected state.
- Critical attributes match the approved configuration.
- Dependency relationships are established, such as targets registered to a load balancer.
- Tags, owner, and environment metadata are applied properly.
- No out-of-scope resources were altered.

Do not treat Terraform outputs as sole proof. Outputs reflect state values, not whether the live service actually works. Combine them with platform APIs and checks from the workload's perspective.

## 6. Verifying networking and endpoints

Network checks must run from a vantage point representative of real clients. A runner outside a private network cannot prove workloads inside a private subnet can reach a database or internal API.

Checks may include:

1. DNS resolves to the expected endpoint.
2. Routes and firewalls allow the required path.
3. TCP handshake succeeds on the right port.
4. TLS certificate is valid and matches the hostname.
5. HTTP endpoint returns expected status and body.
6. Disallowed paths remain blocked.

HTTPS check example:

~~~bash
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  https://api.internal.example/readyz
~~~

If using an internal CA, the runner must trust the internal CA bundle. Never disable TLS verification just to turn a test green.

Test both positive and negative paths:

| Source | Destination | Expected result |
|---|---|---|
| App subnet | Internal API over HTTPS | Allow |
| App subnet | Database on assigned port | Allow |
| Untrusted Internet | Database private endpoint | Deny |
| Dev workload | Production database | Deny |
| Authorized ops runner | Metrics endpoint | Allow |
| Unrelated namespace | Internal admin endpoint | Deny |

If a test fails, log the exact hostname, port, source location, and failing step. "Network test failed" does not let operators distinguish DNS, routing, firewall, TLS, or listener issues.

## 7. Verifying access permissions and security

After apply, test actual permissions using the workload's identity or assigned principal rather than merely checking that a policy resource exists.

Permission tests should cover two groups:

**Permissions that must be granted:**

- Workload reads its own application config secrets.
- Application writes logs to the right stream.
- Service account reads objects in its assigned bucket.
- Operators read metrics and logs within their operational scope.

**Permissions that must be denied:**

- Workload reads another application's secrets.
- Runtime role modifies IAM policies.
- Development job modifies production resources.
- Service account deletes databases or alters network firewalls out of scope.

In Kubernetes, test specific actions:

~~~bash
kubectl auth can-i get deployments -n application
kubectl auth can-i delete secrets -n production
~~~

Interpret results in light of the active identity and context. With cloud IAM, combine policy simulators with safe live checks in test environments.

Never perform destructive operations on live resources to prove permissions are denied. Use safe read/check APIs, policy simulation, or test resources.

Secret access tests should emit only `PASS`/`FAIL`. Never print secret values, tokens, credentials, or responses holding sensitive data to logs.

## 8. Verifying service readiness and behavior

Resource status does not equal service readiness. A `running` VM may not have launched its app; an `available` database may not yet accept connections from runtime identities.

A readiness sequence can include:

- Bootstrap or cloud-init finished.
- Service process started.
- Application port listening.
- Essential dependencies reachable.
- Health endpoint returns expected status.
- Load balancer targets report `healthy`.
- Pods or tasks reach `Ready` condition.
- Application processes a safe test request.

With Kubernetes:

~~~bash
kubectl rollout status deployment/api \
  --namespace application \
  --timeout=120s

kubectl get pods -n application
kubectl get endpointslices -n application
~~~

Verify Ready replica counts, image digests, and backend endpoints. A Pod that is `Running` but not `Ready` must not receive traffic.

For databases, test DNS, TCP, TLS, authentication, and a read-only query. For queues, send a uniquely tagged test message, verify consumer processing, and clean up test data afterward.

Readiness endpoints should check dependencies essential for serving requests. Omit optional dependencies from readiness checks if their outage would mark the service unready while core functions still operate.

## 9. Verifying backups, monitoring, and operability

An infrastructure change can yield a running service that is not yet ready for operations. Before handover, verify protective and observability controls.

### Backups and recovery

- Backup policies are enabled for protected resources.
- Backup schedules and retention match the environment.
- Initial backup completed if acceptance requires an initial snapshot.
- Backup encryption and access controls are appropriate.
- Restore runbook and accountable owner exist.
- For critical changes, restore testing evidence exists per schedule or in an appropriate environment.

Merely seeing a backup policy exists does not prove recoverability. Job statuses and restore test results provide stronger evidence.

### Monitoring and alerting

- Required metrics are flowing.
- Logs land in the right workspace, stream, or tenant.
- Dashboards are accessible by operations teams.
- Alert rules are loaded and routed to the right on-call channel.
- Alerts are neither muted nor misconfigured with wrong thresholds.
- Guidance distinguishes informational notices from actionable alerts.

You may emit a tagged test event to validate alert routing, while avoiding false alarms that create noise for on-call engineers.

### Supportability

- Service owner is identified.
- Runbooks and architecture diagrams are updated.
- Operational access permissions are verified.
- Capacity, quotas, and service limits are documented.
- Dependencies and support escalation contacts are clearly listed.

## 10. Structuring post-apply verification in CI/CD

Pipelines should split verification into distinct gates with clear outcomes. Never bundle every check into one long script returning a single combined exit code.

~~~mermaid
flowchart TD
    PR["Pull request and review"] --> PLAN["Plan and policy checks"]
    PLAN --> APPROVE["Approve change"]
    APPROVE --> APPLY["Terraform apply"]
    APPLY --> ID["Verify account, role, and backend"]
    ID --> RESOURCE["Check resources and outputs"]
    RESOURCE --> NET["Network and endpoint tests"]
    RESOURCE --> PERM["Permission tests"]
    RESOURCE --> READY["Readiness and smoke tests"]
    NET --> OBS["Backups, monitoring, and evidence"]
    PERM --> OBS
    READY --> OBS
    OBS --> GATE{"Acceptance criteria met?"}
    GATE -- "No" --> HOLD["Hold deployment, notify owner"]
    GATE -- "Yes" --> HANDOVER["Generate handover package"]
    HANDOVER --> PROMOTE["Allow promotion or close deployment"]
~~~

Each gate should own clear responsibilities:

| Gate | Purpose | On failure |
|---|---|---|
| Identity/context | Confirm exact account, role, region, and workspace | Stop immediately; do not continue checks |
| Resource verification | Confirm IDs, states, and outputs | Capture resource details and route to owner |
| Network | Confirm DNS, routes, TCP, TLS, and allow/deny | Hold deployment; route to networking team |
| Permission | Confirm required grants and denied actions | Block promotion; route to IAM/security team |
| Readiness | Confirm services and dependencies operate | Wait within bounds, then investigate |
| Operational controls | Backups, monitoring, alerts, and runbooks | Block handover if mandatory items fail |
| Handover | Produce evidence and confirm operator acceptance | Hold in pending handover state |

Pipelines may share workflows across environments, provided backends, credentials, and endpoints are selected explicitly per environment. Production requires separate approvals and apply permissions.

## 11. Waiting for convergence with bounded timeouts

Some cloud changes take time to propagate. DNS, IAM policies, load balancer targets, and endpoints may not be ready immediately after apply.

Tests should incorporate:

- Maximum wait timeout per condition.
- Bounded retries for transient errors.
- Progressive wait intervals where appropriate.
- Distinction between timeout, authorization, DNS, and application health errors.
- Fail-fast behavior on clear configuration errors.
- Recording attempt counts and time to reach ready state.

Never retry indefinitely just to force a green pipeline. If a load balancer target remains unhealthy after timeout, report the endpoint, target, and health check failure reason so owners can investigate.

Permission denied usually points to incorrect policies or identities; repeated retries rarely help. DNS `NXDOMAIN` may indicate a wrong or missing record; classify it rather than generically reporting the service is not ready.

## 12. Handling verification failures

When post-apply tests fail, mark the deployment status clearly—for instance, `APPLY_SUCCEEDED_VERIFICATION_FAILED` or `HANDOVER_PENDING`. Never label a deployment complete solely because apply returned success.

Handling workflow:

1. Halt promotion to subsequent environments.
2. Preserve commit, pipeline run ID, plan/apply logs, and test outputs.
3. Identify the failing gate and blast radius.
4. Distinguish infrastructure, network, identity, application, or test runner errors.
5. Notify the right owner with reproducible evidence.
6. Decide whether to fix configuration, re-run tests, apply a forward fix, or roll back per runbook.
7. Re-run all affected checks after remediation.
8. Open the gate only once acceptance criteria pass or an approved exception is granted.

Do not automatically roll back every change when a health check fails. A rollback can cause data loss or break newly created dependencies. Distinguish issues fixable in place, issues needing application rollback, and issues requiring infrastructure recovery.

## 13. Planning rollback and recovery separately

Application rollback and infrastructure rollback are not the same.

**Application:** usually can revert to a previous artifact or image digest if compatible with current schemas and infrastructure.

**Infrastructure:** may require a new IaC change to restore prior configuration. Not every change reverses safely; deleting databases, rotating encryption keys, or altering schemas may not roll back cleanly.

Before deploying, identify:

- Which resources may be replaced or deleted.
- Which operations carry data-loss risk.
- Backups and restore points.
- Compatibility between app versions and schemas.
- Forward-fix options.
- Rollback trigger conditions.
- Who holds authority to decide and execute.

If `terraform apply` fails mid-run, some resources may exist and state may be partially updated. Never edit state manually or blindly re-run apply. Inspect state, generate a new plan, and review follow-up actions.

Rollbacks should follow a controlled process using reviewed code and plans. Avoid destroying an entire root module just to turn a pipeline green.

## 14. Operational handover package

A handover package gathers everything operations teams need to take over the system without reconstructing deployment history from scattered logs.

A handover package should include:

### Deployment info

- Service name and environment.
- Commit SHA or release version.
- Pipeline run ID and apply timestamp.
- Root configuration, module versions, and provider versions.
- Account/project, region, backend, and workspace.
- Person or role that executed the deployment.
- Summary of created, updated, or replaced resources.

### Usage info

- Endpoints, DNS names, and ports.
- Key resource IDs.
- External dependencies.
- Runtime identity and granted permissions.
- Links/instructions to access dashboards, logs, and metrics.
- Capacity, quota, and scaling limits.

Hand over only references or paths to the secret manager. Never write secret values, tokens, or private keys into handover documents.

### Operational info

- Health checks and smoke tests.
- Dashboards and alerts.
- Backup policies, retention, and restore procedures.
- Deployment, restart, scaling, and incident runbooks.
- Known issues and current limitations.
- Service owner, on-call team, and contact channels.
- Change request and approval processes.
- Rollback or recovery plan.

### Evidence

- Post-apply test results.
- Policy and permission test results.
- Resource verification.
- Backup and monitoring evidence.
- Links to pull request, plan review, and pipeline run.
- List of approved exceptions with expiration dates.

## 15. Handover record template

Use a consistent template in deployment artifacts or tickets:

~~~yaml
service: payments-api
environment: staging
release:
  commit: "<commit-sha>"
  pipeline_run: "<pipeline-run-id>"
  applied_at: "<timestamp>"
  module_version: "<module-version>"
target:
  account_or_project: "<target-id>"
  region: "<region>"
  workspace: "<workspace>"
  backend_reference: "<backend-reference>"
resources:
  - name: application-load-balancer
    id: "<resource-id>"
    status: verified
  - name: application-database
    id: "<resource-id>"
    status: available
verification:
  network: passed
  permissions: passed
  readiness: passed
  backup: passed
  monitoring: passed
handover:
  service_owner: "<team>"
  operations_owner: "<team>"
  runbook: "<internal-link>"
  dashboard: "<internal-link>"
  known_issues: []
  exceptions: []
  accepted_by: "<operator-or-team>"
  accepted_at: "<timestamp>"
~~~

This is a structural template; adapt it to your organization's ticketing or deployment tracking system. Never fill in fake values as though they were live results. Placeholders must be replaced with verifiable data by the pipeline or deployer.

Never store secret information in the record. Backend references, internal endpoints, and resource IDs must also adhere to organizational data classification policies.

## 16. Defining handover responsibilities

Handovers require someone producing evidence and someone accepting operational accountability.

| Role | Responsibility |
|---|---|
| IaC/Platform engineer | Code, plan, apply, resource verification, and infrastructure documentation |
| Application owner | Verify application functionality, dependencies, and readiness |
| Security/IAM owner | Confirm policies, permissions, and security exceptions |
| Operations/SRE | Dashboards, alerts, runbooks, backups, and operational acceptance |
| Release manager or approver | Confirm gates, approve promotion, and archive records |

One team may wear multiple hats, but responsibilities must be documented. If no operator or owner has accepted handover yet, keep status in `pending handover` with an assigned follow-up owner.

Handover is complete when recipients confirm they can locate documentation, access necessary tools, and know how to respond to alerts or incidents.

## 17. Post-handover monitoring

Some defects surface only once workloads carry real traffic. Therefore, include a post-deployment observation or soak period.

During this window:

- Monitor error rates, latency, and saturation.
- Check target health and request success rates.
- Watch error logs and new alerts.
- Confirm scheduled backup jobs run as planned.
- Monitor quotas, capacity, and anomalous cost spikes.
- Confirm on-call staff know how to respond to alerts.
- Log incidents and update runbooks.

Observation length depends on change type and service requirements. A minor tag update may not need a long soak period; networking, database, or load balancer changes require closer observation.

Never fully close a change record if mandatory post-check criteria remain unverified. Any exceptions require a recorded owner and review deadline.

## 18. Common mistakes in verification and handover

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating apply success as deployment complete | Services may not be ready | Add network, permission, and readiness gates |
| Testing the wrong account or workspace | Evidence does not match the deployed environment | Verify identity and backend before running tests |
| Checking only resource status | Misses connectivity or application errors | Test from the workload's perspective |
| Testing only allowed permissions | Misses overly broad permissions | Add negative permission tests |
| Running tests from unrepresentative network locations | Results diverge from real users or workloads | Run from runners inside the proper network boundary |
| Retrying infinitely | Masks errors and hangs pipelines | Use timeouts, bounded retries, and error classification |
| Logging sensitive outputs | Risks data leaks | Print only needed outputs and protect artifacts |
| Skipping backup and alert checks | Running system is unready for operations | Add operational readiness gates |
| Handover consists only of a pipeline link | Operators lack endpoints, runbooks, and owners | Use a standardized handover template |
| Failing to confirm acceptance | Unclear post-release accountability | Record operational owner and acceptance |
| Auto-rolling back on every test failure | Risks data loss or wider outages | Choose recovery per runbook and change type |
| Skipping post-handover observation | Load-triggered defects go unnoticed early | Enforce soak periods and post-release monitoring |

## Checklist before marking deployment complete

- [ ] Commit, pipeline run, environment, and module versions are recorded.
- [ ] Account/project, region, role, backend, and workspace have been verified.
- [ ] Resource IDs, outputs, and resource states match deployment scope.
- [ ] DNS, routes, TCP, TLS, and endpoints are tested from proper vantage points.
- [ ] Authorized connections succeed and out-of-scope connections are blocked.
- [ ] Workloads hold required permissions; out-of-scope sensitive permissions are denied.
- [ ] Readiness, target health, and smoke tests pass.
- [ ] Databases, queues, and critical dependencies are operational.
- [ ] Backups, encryption, monitoring, logging, and alerts have been verified.
- [ ] Tests enforce timeouts, bounded retries, and clear evidence.
- [ ] No secrets or sensitive state appear in logs or handover artifacts.
- [ ] Runbooks, dashboards, owners, and recovery plans are updated.
- [ ] Operations personnel have confirmed acceptance of ownership.
- [ ] Exceptions and known issues carry owners, scope, and expiration dates.
- [ ] Post-deployment observation window has an accountable owner.

Post-apply verification turns deployment output into operational evidence. When pipelines validate the right environment and verify resources, networking, permissions, readiness, and protective controls, deployment teams hand over an observable and supportable system. Complete handover connects code changes to post-release operational ownership, ensuring recipients know which version is running, what to monitor, and how to act when incidents arise.
