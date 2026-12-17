# Verifying Post-Deployment State and Preserving Action Audit Trails

Deploying a privileged change does not end when an API returns success or a pipeline turns green. The target system might not yet have converged to the desired state, workloads might run with broader privileges than expected, a controller might override configurations, or a post-deployment step might perform additional out-of-scope actions. For changes holding access to nodes, clusters, cloud accounts, secrets, registries, or production environments, actual post-deployment state must be verified and a complete trail of actions preserved.

In `DEVSECOPS_PIPELINE_SECURITY`, every privileged deployment must connect four pieces: **who or which workload requested the action**, **which action was approved**, **which artifact/configuration was applied**, and **the actual state after the system processed the change**. Trails must come from both the pipeline and the control plane/runtime, correlated via a shared deployment ID or correlation ID. Pipeline logs alone do not prove target resources reached a secure configuration.

## 1. Why Post-Deployment Verification Is Required

Privileged deployments commonly alter components with wide impact: IAM permissions, RBAC, service accounts, admission policies, runner permissions, network routes, firewalls, secret access, node configurations, or privileged workloads. A misconfigured change can create persistent access or open lateral movement paths.

Scenarios that must be detected post-deploy:

- API accepts the request yet the controller fails to converge, rollout stalls, or some replicas remain un-updated.
- Manifest specifies an image by digest yet the running workload uses a different image or a swapped tag.
- Pod deploys yet admission mutation or defaulting alters its security context.
- A new RoleBinding inadvertently grants broad privileges, or an old service account retains unnecessary rights.
- A deployment job creates extra credentials, runners, users, roles, or tokens without revoking them upon completion.
- Cloud resources are created accurately yet effective network/storage/IAM policies diverge from the reviewed configuration.
- Post-deployment steps execute commands outside the change scope or use an identity different from the approved one.
- Audit logs are missing, delayed, record the wrong actor, or cannot be linked to the pipeline run.

Post-deployment verification catches gaps between desired state and running state while providing forensic evidence for incident investigations.

## 2. Distinguishing Desired State, Accepted State, and Observed State

These three states must be tracked separately:

- **Desired state:** the configuration or artifact the change request and pipeline intended to apply.
- **Accepted state:** the change accepted or recorded by the API/control plane.
- **Observed state:** the actual resources and workloads after controllers, schedulers, runtimes, and dependent systems finish processing.

For instance, the Kubernetes API accepting a Deployment manifest does not mean all new Pods are ready. A cloud API returning `200` does not mean IAM propagation finished across every service. A `systemctl restart` returning exit code `0` does not prove the new process runs the right binary under the right privileges.

Mark a deployment complete only when observed state satisfies the change's conditions. When systems converge asynchronously, wait within a bounded timeout, check explicit conditions, and log timeouts/partial states. Never equate "request accepted" with "deployment verified."

| Layer | Evidence | Question to answer |
|---|---|---|
| Pipeline | Run ID, job, actor, command, exit code | Which steps did the workflow execute? |
| Control plane | API audit event, resource version, operation ID | Which changes did the target system receive and record? |
| Desired configuration | Commit, manifest/plan digest, approved diff | Which content was approved? |
| Runtime | Pod/process/image digest, identity, and security context | What is actually running? |
| Security policy | Admission/authorization result, policy version | Which rules permitted the action? |
| Operational health | Readiness, health checks, service behavior | Does the change work properly after deployment? |

## 3. Pre-Defining Post-Verification Criteria

Never wait until after deployment to decide what constitutes success. Every change must pre-define verifiable conditions and corresponding evidence.

A post-verification plan should specify:

- Resources/clusters/accounts/environments in scope.
- Artifact digest, image index, or package version to deploy.
- Expected post-change security configuration.
- Privileged permissions granted, their scope, and lifetime.
- Required rollout/health conditions.
- Temporary privileges or credentials that must be revoked.
- Expected audit sources and mandatory data fields.
- Timeouts, retry limits, and alert recipients.
- Rollback conditions or remediation actions.

For example, a deployment upgrade change might require: all new replicas Ready; image digest matches release record; containers run under non-privileged UIDs; no new `privileged` flags or `hostPath` mounts; service account retains exact RBAC; rollout creates no Pods outside the target namespace; audit events match the exact deployment identity and change ID.

Criteria must fit the resource type. Never use an HTTP health check to conclude an IAM policy is safe, nor a static policy scan to prove the workload is running the exact image.

## 4. Linking Actions to a Unique Change/Deployment Identity

Every deployment should carry a unique identifier generated by the pipeline or deployment controller. This identifier links runs, approvals, artifacts, API events, runtime logs, and post-verification.

Common fields:

- `change_id`: ticket/change request or incident reference.
- `deployment_id`: identifier for this specific deployment attempt.
- `pipeline_run_id` and `job_id`: run/job initiating the request.
- `correlation_id` or `trace_id`: value propagated across involved systems.
- `artifact_digest`: digest of the actual deployed artifact.
- `source_revision`: commit or revision producing the artifact.
- `target`: account/project, cluster, namespace, host group, or environment.
- `policy_revision`: policy version used for authorization and verification.

Never reuse one `deployment_id` across retries if each retry can cause distinct effects. Use a shared parent `change_id` and a distinct attempt/`deployment_id` per execution. Across retries, preserve links between attempts so audits can reconstruct sequence.

## 5. Verifying Actor and Workload Execution Identities

Pipeline logs may show the human who clicked run, whereas control planes typically record the principal or service account calling the API. Both identities must be connected.

Minimum fields to record:

- Initiator or deployment requester.
- Change/environment approver if applicable.
- Workload identity, service account, or role used by the pipeline.
- Issuer/audience/subject or principal ID per platform.
- Session ID, token issuance context, or credential reference containing no secrets.
- Runner/agent identity and executing pool/host.
- Assumed roles and effective permission scope at deploy time.

Never log access tokens, private keys, passwords, or session cookies. Store credential/session IDs or non-sensitive claims sufficient for audit lookups. If a human triggers a run and the pipeline uses a workload identity to invoke APIs, records must explicitly capture both and their delegation relationship.

## 6. Checking Actual Scope of Privileged Actions

Compare what was requested against what changed. Scope can be bounded by resource IDs, namespaces, cloud accounts, roles, repositories, environments, node groups, or host lists.

Post-verification should detect:

- Resources created/modified/deleted outside the approved list.
- New roles or bindings carrying broader principals/resources than the change request.
- Unexpected `*` permissions, administrative rights, or impersonation privileges.
- Secrets read or modified by identities outside the allowlist.
- Deployments touching other clusters/accounts/environments.
- New runners or agents registered without owner/expiry.
- Network rules opening extra sources/ports or egress paths absent from the diff.

If the system automatically creates child resources, define those resources and how to recognize them beforehand. A Deployment legitimately creates ReplicaSets/Pods by design; those are not always unauthorized drift. The key is distinguishing expected child resources from out-of-scope mutations.

## 7. Verifying the Actual Artifact Post-Deployment

Pre-deploy release gates may verify signatures, provenance, and digests. Post-deploy checks must confirm the runtime executes the exact approved artifact.

For containers:

- Read the workload's image reference after admission mutation.
- Determine the digest pulled/run by the runtime, including image index and platform manifest where needed.
- Compare against the digest in release/deployment records.
- Confirm verified signatures/provenance bind to that exact digest.
- Confirm images were not swapped via mutable tags or unexpected init/sidecar containers.

For packages/binaries on VMs or hosts:

- Verify installed file digests or package versions/build IDs via trusted mechanisms.
- Cross-check paths, owners, modes, and package repository sources.
- Confirm running processes execute the new binary at the exact path rather than lingering old processes.
- Record service versions and restart/activation outcomes.

Never inspect only manifests or tags. Query actual runtime state exposed by the platform, and document limitations if the runtime does not expose exact digests.

## 8. Verifying Workload Security Context and Privileges

A privileged deployment can alter how workloads access hosts, kernels, metadata services, secrets, or control planes. Post-verification must read effective configurations after admission/defaulting and controller reconciliation.

For containers/Kubernetes, check appropriate attributes:

- `privileged` and `allowPrivilegeEscalation`.
- `runAsUser`, `runAsGroup`, `runAsNonRoot`.
- Added/dropped Linux capabilities.
- Seccomp profiles and AppArmor/SELinux profiles where supported.
- Host PID/network/IPC namespaces.
- `hostPath`, device mounts, runtime sockets, and sensitive volumes.
- Writable vs. read-only root filesystems.
- Service account token auto-mounting and workload identities.
- Resource limits, process limits, and runtime classes.

Example Deployment/Pod state queries:

```sh
kubectl rollout status deployment/service-api \
  --namespace production --timeout=5m

kubectl get pods --namespace production \
  --selector app=service-api -o wide

kubectl get deployment service-api --namespace production \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
```

These commands inspect rollout status and image references, yet do not prove complete runtime security posture. Query effective Pod specs, admission outcomes, and container statuses; `kubectl` output is only one evidence source. API read access must be scoped, and command outputs must exclude sensitive data.

## 9. Verifying RBAC After Changes

Syntactically valid Role/RoleBinding manifests can still grant broader permissions than intended. Post-deploy, read RBAC state persisted in the cluster and compare against policy.

Check:

- New or modified Roles/ClusterRoles and rules.
- RoleBindings/ClusterRoleBindings and effective subjects.
- `verbs`, `resources`, `apiGroups`, `resourceNames`, and namespace scope.
- `get/list/watch secrets`, Pod creation, `exec`/`attach`, and `port-forward` rights.
- Rights to modify RoleBindings/ClusterRoleBindings, `impersonate`, `bind`, or `escalate`.
- Service accounts bound to workloads and whether tokens are mounted.
- Old privileges slated for revocation that still persist.

`kubectl auth can-i` can test specific permissions for principals if the runner holds required impersonation rights. Interpret results within the exact cluster and namespace context. Never grant broad impersonation rights merely to run post-checks; prefer a tightly controlled audit identity.

## 10. Verifying Cloud/IAM Permissions and Temporary Credentials

Cloud deployments can create or modify IAM roles, trust policies, workload identity mappings, instance profiles, KMS permissions, or secret accesses. Post-verification must compare effective policies, principals, and resource scopes.

Specifically verify:

- Role trust permits only intended workloads/repositories/refs/environments.
- No wildcard principals or overly permissive assume-role conditions.
- Temporary administrative permissions expired or were revoked.
- Session/token lifetimes and audiences are appropriate.
- KMS decrypt/encrypt permissions are granted only to required services.
- Secret manager access is restricted to specific secrets/resources.
- Deployment jobs left behind no long-lived access keys or credentials in user data.
- Registry write, artifact signing, and deployment privileges were not inadvertently merged.

Do not inspect only policy documents stored in Git. Read active policies/roles enforced by the control plane and inspect audit events for assume-role, attach-policy, create-access-key, or grant-permission operations.

## 11. Verifying Network Changes and Environment Boundaries

A deployment can open management ports, alter ingress, add egress, or bridge two previously segmented networks. Post-verification should compare effective firewalls/security groups/NetworkPolicies/routes against approved diffs.

Verify:

- Ingress/egress sources and destinations.
- Ports/protocols and CIDRs or identity selectors.
- Public IP/load balancer exposure.
- Routes, peering, transit gateways, and subnet associations.
- Egress toward metadata endpoints, control planes, and sensitive services.
- NetworkPolicies genuinely enforced by the CNI.
- Post-change TLS/listeners and backend targets.
- Absence of cross-environment connectivity outside change scope.

When active probes are needed, use approved, rate-limited connectivity tests targeting strictly in-scope endpoints. Never run wide network scans or exploitation tests during deployment post-checks without separate authorization.

## 12. Verifying Secrets and Credentials Post-Deployment

Deployments can create new secret versions, mount credentials, swap workload identities, or accidentally leave temporary credentials behind. Post-verification should inspect metadata and permissions without reading/writing secret values to logs.

Check:

- Whether secret references/versions used by workloads match the change.
- Which identity created new secrets and which principals received access.
- No secrets written into image layers, manifests, annotations, command lines, or logs.
- Deploy job temporary credentials expired/were revoked.
- Old secrets rotated/revoked if required by the change.
- Audit events record access metadata and actors without secret values.
- Workloads mount only required secrets without sharing unrelated credentials.

When verifying secrets updated, rely on version IDs, securely designed checksums, or non-disclosing functional health checks. Never print plaintext secrets for comparison.

## 13. Verifying Health and Rollout Convergence

A deployment can match configuration yet fail operationally; or an app can return HTTP 200 while running the wrong image/privileges. Health verification must combine operational status with security posture.

Common checks:

- Rollout/controller conditions satisfied within timeout.
- Expected number of new replicas are Ready.
- No crash loops, image pull errors, or abnormal restarts.
- Readiness/liveness/startup probes reflect true service state.
- Service endpoints/load balancers point to the right backends.
- Synthetic checks perform only safe operations without writing real data.
- Metrics/error rates/latency stay within thresholds post-deploy.
- Workloads run the expected digest and security context.

Never treat a passing probe as sole proof. An application can appear healthy while running as admin; a Ready Pod can still run the wrong image. Post-verification requires independent assertions for health, identity, artifact, and privilege.

## 14. Recording Before and After State Snapshots

To prove what changed, capture selective snapshots or diffs before deployment and after system convergence. Snapshots must suffice to reconstruct configurations without containing secret values.

Example before/after data:

| Attribute | Before | After | Result |
|---|---|---|---|
| Image digest | `sha256:old...` | `sha256:new...` | Matches release digest |
| Container UID | `10001` | `10001` | No privilege escalation |
| Privileged | `false` | `false` | Unchanged |
| Service account | `service-api` | `service-api` | Exact identity |
| RBAC role | `read-config` | `read-config` | No out-of-scope rights added |
| Secret version | `v12` | `v13` | Matches rotation request |
| Deployment replicas | `3/3` | `3/3` | Converged |

This is illustrative data. In practice, retain resource UIDs/versions, digests, and required fields rather than just text tables. For sensitive resources, encrypt snapshots and restrict readers.

## 15. Preserving Command and API Action Trails

A record stating merely "deployment succeeded" is insufficient for auditing privileged actions. You must know which specific actions occurred and which source confirmed them.

Depending on platform, collect:

- Pipeline run/job, workflow revision, and step name.
- Initiating actor, approver, and workload principal.
- Command/operation or API method, resource type/ID, and scope.
- Request/operation ID from the control plane.
- Exit codes, response statuses, and error codes.
- Start/end timestamps and attempt number.
- Change ID, deployment ID, and correlation ID.
- Artifact digest, config revision, and policy version.
- Post-verification outcomes and links to reports.

Never rely solely on shell history. History can be disabled, altered, left unflushed if processes are killed, or miss SDK/API calls. Combine CI step logs with control-plane and OS audit logs. For privileged operations, platform-native audit logs are often the primary evidence proving which principal actually invoked APIs.

## 16. Combining Pipeline Logs with Control-Plane Audits

Pipeline logs show what the workflow intended to do; control-plane audits show what actions the platform recorded. Both sources complement each other.

Example:

- CI logs show `kubectl apply` exited successfully.
- Kubernetes audit logs record principal, verb, resource, namespace, request URI, and response code.
- Deployment controller logs record rollout revision and replica states.
- Runtime inventory records image digest and container security context.

If CI logs claim a Role was updated yet audit logs contain no matching event, investigate identity, endpoint, log pipeline, or out-of-band channels. If audit logs show a different principal, inspect credential delegation and session mapping.

Never assume all control planes log full request bodies. Some systems redact sensitive fields or log only metadata. Understand your platform's audit granularity and supplement with deployment controller evidence when needed.

## 17. Designing Structured Audit Events

Structured events enable more accurate querying and correlation than free-text logs. An internal schema could look like:

```json
{
  "event_type": "privileged_deployment.postcheck",
  "event_time": "2026-12-14T12:30:00Z",
  "change_id": "CHG-20481",
  "deployment_id": "dep-7f3a9c",
  "correlation_id": "corr-91d02a",
  "actor": {
    "initiator": "user:release-operator",
    "approver": "user:change-approver",
    "workload_identity": "ci://release/production"
  },
  "target": {
    "environment": "production",
    "cluster": "prod-cluster-a",
    "namespace": "payments"
  },
  "artifact": {
    "reference": "registry.example.internal/payments/api",
    "digest": "sha256:<full-digest>"
  },
  "policy": {
    "revision": "prod-deploy-policy-12",
    "decision": "ALLOW"
  },
  "verification": {
    "rollout": "COMPLETED",
    "artifact_digest_match": true,
    "privilege_posture": "PASS",
    "audit_events_correlated": true
  },
  "result": "VERIFIED"
}
```

This is an illustrative schema, not a universal standard. Never include tokens, private keys, secret values, or unnecessary personal data in events. Actor fields must use stable, resolvable IDs; display names can change over time.

## 18. Logging Denied Actions and Partial Actions

Audits must not log only successful actions. Denied actions can show policies working or reveal privilege escalation attempts. Partial actions can leave dangerous states if pipelines halt mid-way.

Record:

- Authorization denials and associated policies/rules.
- Failed, timed-out, or conflicted API calls.
- Resources created before a subsequent step failed.
- Credentials issued yet unrevoked.
- Rollbacks or compensating actions.
- Manual interventions and break-glass actions.
- Post-verification steps that failed to run or remained unverifiable.

If a deployment fails after creating a privileged role, never merely mark the pipeline failed and exit. Determine whether the role exists, whether any principal used it, and whether it must be revoked. Final status must reflect both succeeded mutations and incomplete portions.

## 19. Protecting Audit Trail Integrity

Deployment executors must not hold permissions to delete or alter trails generated by their own actions. Logs should ship to a centralized audit system with segregated write permissions and appropriate retention.

Measures:

- Ship logs to a separate account/project or dedicated logging service.
- Use logging writer identities with append/create permissions only—no delete/alter permissions where supported.
- Enable immutable retention/WORM or equivalent tamper-resistance for critical log classes.
- Control permissions to modify audit configurations and log sinks.
- Alert when audit sources stop sending, drop events, or show unusual gaps.
- Synchronize clocks across runners, control planes, hosts, and log collectors.
- Protect checksums/signatures of evidence bundles when moving across systems.
- Record metadata on source, ingest timestamp, and parser status.

Hash chains or signatures help detect tampering yet do not prove original events were accurate or complete. Protect event origins, audit configurations, and transport paths. Never call logs "immutable" if operational accounts still hold unguarded edit/delete rights.

## 20. Time Synchronization and Event Ordering

To reconstruct action sequences, timestamps require explicit timezones and synchronized system clocks. Runners, API servers, cloud audit services, nodes, and log collectors can record times from distinct clocks.

Practices:

- Store UTC timestamps in standardized formats, alongside source timestamps when available.
- Use managed NTP/time synchronization.
- Retain event IDs, request IDs, and resource sequences/versions where available.
- Distinguish event time from ingest time.
- Handle delayed or out-of-order events using correlation IDs and resource versions.
- Alert when clock skew breaches operational thresholds.

Never infer absolute ordering purely from timestamps if clocks can skew. Combine operation IDs, resource versions, event sequences, and before/after states to establish causality.

## 21. Minimizing Sensitive Data in Logs

Audits need detail yet must not become secret repositories. Request bodies, command lines, or environments can hold tokens, connection strings, secret paths, or customer data.

Before writing:

- Redact tokens, passwords, private keys, session cookies, and secret values.
- Never log full runner environment dumps.
- Never log secret file contents or sensitive Terraform states.
- Use resource IDs, secret versions, or references instead of values.
- Limit request body logging by API type and policy.
- Protect logs containing topology, account, network, and identity details.
- Restrict audit access by role and log audit accesses.

Redaction must be tested; generic regexes can miss tokens or strip vital operational context. Prefer keeping secrets out of commands/logs from the start. If a secret is found in logs, treat it as a credential exposure incident: revoke/rotate, restrict log access, and preserve forensic evidence.

## 22. Storing an Evidence Bundle per Deployment

An evidence bundle enables auditors or responders to reconstruct a deployment without manually stitching across multiple systems.

Contents may include:

- Change request and approval references.
- Pipeline run/job metadata and workflow revision.
- Scrubbed actor/workload identities and credential/session references.
- Artifact digest, signature/provenance references, and SBOM/scan reports.
- Policy revision and decision records.
- Desired configuration digest and approved diff.
- Control-plane audit event IDs.
- Before/after snapshots or normalized diffs.
- Runtime verification reports and health statuses.
- Credential/privilege cleanup outcomes.
- Rollback/compensating actions if any.

Bundles should carry a manifest listing filename, type, digest, and origin for each file. If signed, signatures must authenticate both the manifest and its components per defined rules. Evidence bundles must contain no secret values; sensitive references require access controls.

## 23. Verifying Temporary Credentials and Post-Deployment Cleanup

Privileged deployments should prefer just-in-time privileges and short-lived credentials. After completion, pipelines must verify temporary privileges expired or were revoked.

Items to inspect:

- OIDC tokens or cloud sessions issued to the job.
- Temporary roles/sessions and trust relationships.
- Runner registration tokens, deploy keys, or bootstrap credentials.
- Kubernetes service account tokens or impersonation grants.
- Temporary firewall rules, maintenance accounts, or elevated group memberships.
- Secret versions/leases created specifically for the deployment.

Short-lived tokens expire on their own, yet still verify TTLs and confirm no replacement long-lived credentials were created. For API-provisioned temporary privileges, log both creation and revocation/expiration requests. If cleanup fails, open an owned incident/finding and hold deployment status as `VERIFIED_WITH_REMEDIATION_REQUIRED` or equivalent.

## 24. Checking Privileged Changes on Linux/VMs

On Linux hosts, post-verification can inspect users/groups, `sudoers`, file capabilities, `systemd` units, and process states. Execute only authorized read commands and avoid printing secret contents.

Example `systemd` service checks:

```sh
systemctl show service-api \
  -p User -p Group -p NoNewPrivileges \
  -p CapabilityBoundingSet -p AmbientCapabilities

systemctl is-active service-api
systemctl show service-api -p MainPID -p ExecMainStartTimestamp
```

These commands show partial unit/process state. Cross-check effective unit files, drop-ins, process UIDs/GIDs, capabilities, and package/binary digests with appropriate tools. Never inspect only repository config files because hosts can hold runtime overrides.

For `sudoers` or group privileges:

- Check managed files and file permissions/ownership.
- Validate syntax with appropriate tools before applying.
- Cross-check effective privileges of involved accounts.
- Inspect audit events for group/sudo rule modifications.
- Confirm temporary privileges were revoked.

Never dump `/etc/shadow`, private keys, or secret stores into evidence. Record only required metadata and policy outcomes.

## 25. Checking Kubernetes State After Privileged Deployments

Kubernetes spans multiple layers: manifests, admission mutations, controllers, Pod specs, and runtime. Post-verification must pull actual state from APIs and runtime inventories.

Checkpoints:

- Deployment/DaemonSet/StatefulSet revisions and rollout conditions.
- Pod UIDs, nodes, owner references, and image digests.
- `SecurityContext` on Pods and every container/init container/ephemeral container.
- `ServiceAccount`, token automounting, and RBAC bindings.
- Host namespaces, `hostPath`, device mounts, and runtime socket mounts.
- Admission policy decisions and audit annotations if present.
- `NetworkPolicy`, Services/Ingress, and external exposures.
- Secret references/versions, never secret values.
- Container restarts, readiness, and abnormal events.

Read-only query examples:

```sh
kubectl get deployment service-api -n production -o yaml
kubectl get pods -n production -l app=service-api -o json
kubectl get rolebinding,clusterrolebinding -A -o wide
kubectl get networkpolicy -n production
```

These commands can return large or sensitive configurations; scope outputs, namespaces, and read permissions. Never store raw outputs in public locations. Compare relevant fields against approved diffs and preserve resource versions/UIDs to prove snapshots match the post-verification moment.

## 26. Checking Cloud Resources Post-Deployment

Cloud control planes typically offer audit APIs and resource configuration APIs. Post-verification must inspect both operation events and final resource states.

Examples:

- Applied IAM role/policy attachments and trust relationships.
- Security group/firewall rules matching source, port, and target.
- Buckets/databases/volumes enforcing policy-compliant access control, encryption, and logging.
- Load balancers/listeners/backends and public endpoints matching the change.
- KMS key policies and usage permissions staying within requested scope.
- Audit logs/flow logs/monitoring remaining enabled after changes.
- Resource tags/owners/environments enabling change traceability.

Cloud audit events prove an API operation was recorded; resource describe/config APIs report current state. Use both because a succeeded operation can be altered subsequently by another controller or user. Under eventual consistency, wait within a bounded propagation timeout and record state if convergence fails.

## 27. Checking Drift After Deployment Completes

Drift can emerge immediately post-deploy via controllers, other automations, console edits, or unauthorized actors. Immediate post-verification confirms point-in-time state; periodic drift checks catch subsequent mutations.

Drift detection design:

- Compare effective state against approved desired state.
- Distinguish legitimate controller-generated updates from out-of-band modifications.
- Prioritize by risk: IAM, public exposure, privileged runtimes, secret access, and audit configs.
- Generate findings carrying resource ID, observed value, expected value, and first-seen timestamp.
- Link drift to audit events/actors where available.
- Never auto-revert changes that might be emergency hotfixes before assessing impact.
- Require owners to remediate, record time-bounded exceptions if temporarily accepted, and bring edits back into the source of truth.

For controller-managed resources, compare at the right layer. For example, do not compare Pod specs against pre-admission templates if policy permits sidecar injection; define allowed mutated fields and verify the remainder.

## 28. Handling Failed Post-Deployment Verification

When a post-verification condition fails, pipelines must classify severity and choose next steps. Not every health error mandates immediate rollback; however, wrong digests, out-of-scope privileges, or missing audit trails are control failures requiring explicit handling.

| Finding | Priority action |
|---|---|
| Artifact digest mismatch | Block traffic/activation per procedure, preserve evidence, and investigate artifact source |
| Workload running privileged without approval | Isolate or roll back configuration per runbook; assess potential host access |
| IAM/RBAC broader than change scope | Safely revoke excess permissions, identify principals that used them, and log audits |
| Temporary credentials unrevoked | Revoke/disable per procedure, inspect access events, and rotate if needed |
| Rollout failed to converge | Keep deployment pending/failed, inspect controllers and replicas |
| Health check fails yet posture passes | Evaluate rollback against SLO and blast radius |
| Missing audit events or actor mismatch | Hold status as unverified; investigate logging/identity chain |
| Out-of-scope drift detected | Open security finding, identify actor, and apply appropriate containment |

Failed post-verifications must never be overwritten by a later passing retry without preserving prior attempt records. Keep history to determine whether the system ever entered an unsafe state and for how long.

## 29. Rollbacks and Compensating Actions

Rollbacks can restore prior configurations, yet do not always erase effects already incurred. If a role was granted and its credentials used, rolling back the role does not prove no data was accessed.

Distinguish:

- **Rollback:** revert resources/configurations to a prior revision.
- **Compensating action:** revoke credentials, invalidate tokens, strip temporary rights, rotate secrets, or close network paths.
- **Incident response:** inspect access logs, identify affected data/systems, and execute containment.

Before rolling back, assess dependencies and disruption risks. For overly broad privileges, immediate revocation may be required, yet preserve snapshots and audit evidence before altering state if doing so adds no risk. Record actor, reason, timestamp, and outcome of every corrective action.

## 30. Protecting Runners and Deployment Agents

Runners executing deployments typically hold higher privileges than build/test jobs. Consequently, runners and agents are also part of the evidence and trust boundary.

Verify:

- Runner pool/host is approved and has an owner.
- Runner image/version and agent binary match baselines.
- Runners are isolated by trust domain/environment.
- Privileged jobs do not share runners with untrusted workloads.
- Credentials issue only to needing jobs with bounded TTLs.
- Workspaces/caches are never reused between untrusted and privileged jobs.
- Ephemeral runners are destroyed or reset post-job per design.
- Runner/agent audit logs ship to centralized systems.
- No privileged processes or services persist post-job outside allowlists.

Long-lived self-hosted runners require inventory, patching, hardening, and drift checks. Ephemeral runners still require retaining metadata on image, host/pool, and lifecycle for investigations.

## 31. Evidence Retention and Access Control

Privileged deployment evidence can expose sensitive topology, roles, resources, images, and administrative actions. Retain it long enough to support investigations and audits while restricting readers.

Retention policies should define:

- Retention periods for pipeline logs, control-plane audits, runtime snapshots, and evidence bundles.
- Which source is authoritative and how copies are handled.
- Read, export, delete, and retention-admin permissions.
- Encryption at rest/in transit and storage locations per organizational requirements.
- How legal holds or incident holds pause deletions.
- Integrity checks and evidence recovery procedures.
- Expiration deletion workflows that never purge records held for active investigations.

Do not retain all raw outputs indefinitely. Scrub secrets and personal data, keep metadata/digests/references where appropriate, and keep raw evidence under tight control when investigations require it.

## 32. Metrics for Monitoring Post-Verification and Audit Quality

Measurement reveals skipped post-verifications or degraded audit sources:

- Percentage of privileged deployments completing post-deployment verification.
- Percentage of deployments whose runtime digest matches the release record.
- Percentage of workloads meeting privilege baselines post-deploy.
- Count of temporary privileges still unrevoked past TTL.
- Percentage of changes carrying correlation IDs linking pipelines to control-plane audits.
- Latency from action execution to audit event ingestion.
- Count of events missing actor/resource/change ID or failing parsing.
- Percentage of deployments retaining before/after snapshots and evidence bundles.
- Count of critical drift events and resolution times.
- Rate of `fail`/`partial`/`unknown` post-checks and resolution times.

Do not optimize by suppressing findings or closing post-checks early. Tracking coverage, freshness, audit ingestion lag, and missing-evidence rates reflects true control quality.

## 33. Controlled Post-Verification Workflow Example

The pseudocode below illustrates a flow after the deployment controller accepts a request:

```text
deployment = load_deployment_record(deployment_id)
assert deployment.approval_status == APPROVED

events = collect_control_plane_events(
    correlation_id=deployment.correlation_id,
    target_scope=deployment.approved_scope
)
verify_actor_and_workload_identity(events, deployment.approved_identity)
verify_operations_within_scope(events, deployment.approved_diff)

observed = read_runtime_and_resource_state(deployment.target)
assert observed.artifact_digest == deployment.approved_artifact_digest
assert observed.privilege_posture satisfies deployment.security_baseline
assert observed.permissions_within(deployment.approved_permissions)
assert observed.rollout_complete

cleanup = verify_temporary_credentials_and_privileges_revoked(deployment)
audit = verify_required_audit_events_ingested(events, deployment)

if all_checks_pass(observed, cleanup, audit):
    record_result("VERIFIED", deployment, observed, events)
else:
    record_result("NOT_VERIFIED", deployment, observed, events)
    trigger_remediation_or_rollback_policy(deployment)
```

This is pseudocode, not a product API. Assertions must map to real control-plane/runtime data. `all_checks_pass` must return `unknown` if a mandatory source is unreachable; never default missing data to `pass`.

## 34. Checklist Before Closing a Privileged Deployment

Before closing a change or marking a deployment verified, confirm:

- [ ] Unique `change_id`, `deployment_id`, and `correlation_id` exist.
- [ ] Initiator, approver, workload identity, runner, and session context are recorded.
- [ ] Artifact digest/source revision matches both release record and runtime.
- [ ] Control-plane audit events match approved principal, operation, resources, and scope.
- [ ] Desired state, accepted state, and observed state are distinguished.
- [ ] Rollout/controller converged within timeout and health checks pass.
- [ ] Security context, capabilities, mounts, service account, and RBAC satisfy baselines.
- [ ] IAM, network, storage, and secret access do not exceed change scope.
- [ ] Temporary credentials, roles, tokens, or privileges expired/were revoked.
- [ ] No unexplained out-of-scope resources or actions exist.
- [ ] Before/after snapshots or diffs are stored and protected.
- [ ] Audit events are queryable by correlation ID with no unresolved gaps.
- [ ] Logs exclude secrets and unnecessary sensitive data.
- [ ] Evidence bundle has manifest/digest/references and compliant retention.
- [ ] Post-deployment drift is checked or scheduled for ongoing checks.
- [ ] If post-verification failed, remediation/rollback/incident records have explicit owners and statuses.

## 35. Operational Principles

Mark privileged deployments complete only after observed state satisfies approved conditions. Reconcile desired state against control-plane and runtime states; verify artifact digest, privilege posture, RBAC/IAM, networking, secret access, health, and revocation of temporary credentials. Bind every action to `change_id`, `deployment_id`, and `correlation_id` to connect pipeline logs, control-plane audits, runtime evidence, and approvals.

Retain trails for successes, failures, denials, retries, and partial actions. Protect audit trails from modification/deletion, synchronize clocks, minimize sensitive data, and retain evidence per policy. If audits are missing, scopes diverge, artifacts mismatch, or post-verification is incomplete, status must remain unverified with appropriate remediation triggered. This enables organizations to prove not only that the pipeline submitted a deployment request, but that the exact permitted action occurred and the real system stayed within defined security boundaries.
