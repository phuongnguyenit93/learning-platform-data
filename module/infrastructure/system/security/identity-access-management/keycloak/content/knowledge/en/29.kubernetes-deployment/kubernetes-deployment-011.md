# Observing Rollouts and Recovering from Failed Deployments

A Keycloak rollout succeeds only when new pods are not just Kubernetes-ready, but also execute identity flows accurately. An accessible admin page or a Deployment reporting desired replicas does not prove issuer, MFA, federation, tokens, and refresh work as before.

When a rollout fails, determine whether changes touched only the workload or also affected schemas, data, secrets, or trust relationships. Reverting to an old image may suit some cases, yet never automatically undoes those deeper layers.

This lesson in the **Kubernetes Deployment** chapter focuses on observing Keycloak rollouts, stop criteria, and recovery choices. Content applies to general OIDC/SAML identity systems, independent of application language or framework.

## 1. Identify Who Owns the Workload

Before acting, determine what manages the deployment:

| Mechanism | Source of Intent to Inspect | Recovery Considerations |
|---|---|---|
| Direct Deployment | Manifest / Pod template revisions | Has rollout history, but excludes external state outside template |
| StatefulSet | Manifest, revisions, and corresponding update strategy | Do not mechanically apply all Deployment operations |
| Operator | Custom resource and controller semantics | Editing child workloads may be overwritten by reconciliation |
| Helm/GitOps | Release/chart and reconciled config sources | Manual edits may be automatically reverted to source state |

Do not assume Keycloak always runs under one controller type. Inspect `ownerReferences`, target resources, and the actual governing source.

To halt an ongoing change, use the mechanism matching the controller/tool. Never mass-stop or edit out-of-scope controllers just to keep one pod around for diagnostics.

## 2. Record the Release Contract

A release record should capture:

- Image digest and Keycloak version.
- Changed providers/themes and build-time options.
- Non-secret runtime configuration plus matching secret version references.
- Realm/client/flow changes if any.
- Whether schema/data migrations occur and the supported upgrade path.
- Cluster/cache requirements and mixed old/new version compatibility.
- Chosen success criteria, stop triggers, and recovery plan.

Never store passwords, private keys, or tokens in this record. Reviewers need to know what changed and its impact, not credential values.

### Do Not Treat the Same Tag as the Same Artifact

If tags can be overwritten, recording only a tag name fails to identify pod contents. Correlate via digest/image ID and pipeline evidence.

Likewise, an unchanged image can still receive a new Secret, ConfigMap, or realm configuration. Rollout observation must cover every layer changed in the release.

## 3. Pre-Rollout Preparation

Key prerequisites:

1. Upgrade path and compatibility confirmed for the exact version.
2. Optimized image and providers tested in a representative environment.
3. Database backup and restore readiness verified proportional to change risk.
4. Capacity accounted for temporary surge nodes and potential node loss.
5. Appropriate probes, draining, and termination budgets.
6. Scoped test accounts and clients ready to exercise critical flows.
7. Needed dashboards, logs, and audit trails available prior to change.

Do not assume a standard Kubernetes rollout suits every Keycloak upgrade. If versions or schemas prohibit mixing old and new nodes, use the supported upgrade workflow rather than forcing a rolling update.

## 4. Observe Rollouts Across Multiple Layers

```mermaid
flowchart LR
    IMAGE[Artifact and config] --> POD[Pods created and running]
    POD --> READY[Probes and endpoints ready]
    READY --> CLUSTER[Cluster and database healthy]
    CLUSTER --> FLOW[Identity flows working]
    FLOW --> CLIENT[Apps/APIs receive expected results]
```

Layers do not fully imply one another:

- A `Running` Pod may not be ready.
- Readiness may not prove a custom provider works accurately.
- A succeeding token endpoint does not prove audience/roles are right.
- APIs accepting cached tokens do not prove new pods can issue tokens.
- An accessible Admin Console does not prove LDAP or SAML works.

Gather evidence at each layer rather than waiting on a single Kubernetes condition.

## 5. Inspect Controller Rollout Conditions

For self-managed Deployments, inspect status and wait on rollout, for example:

```bash
kubectl get deployment <deployment-name> -n <namespace>

kubectl rollout status deployment/<deployment-name> \
  -n <namespace> --timeout=120s

kubectl rollout history deployment/<deployment-name> \
  -n <namespace>
```

Commands are illustrative; substitute exact resource and namespace names. StatefulSets or the Operator require inspecting their respective statuses and mechanisms.

### Understand Timeouts and Deadlines Accurately

`kubectl rollout status` timing out does not automatically roll back the workload. The controller may keep progressing after the CLI exits.

A Deployment condition like `ProgressDeadlineExceeded` also does not mean Kubernetes restored the prior version. Runbooks must decide next steps per design.

Cross-check generation/revision and updated/ready/available replica counts to avoid reading stale status. If the controller has not yet observed the new intent, older healthy conditions cannot sign off on the release.

## 6. What Pods, Events, and Logs Explain

Inspect pods and events within authorized scope:

```bash
kubectl get pods -n <namespace> -l app=keycloak -o wide

kubectl describe pod <pod-name> -n <namespace>

kubectl logs <pod-name> -n <namespace> \
  -c keycloak --tail=100

kubectl logs <pod-name> -n <namespace> \
  -c keycloak --previous --tail=100
```

`--previous` helps when the prior container exited; current logs may omit why the previous restart happened.

Distinguish states clearly:

| Status / Signal | Investigation Direction |
|---|---|
| Pending | Scheduling, resources, volumes, policies, and image pull prerequisites |
| ImagePullBackOff | Reference/digest, registry, pull credentials, and network |
| CrashLoopBackOff | Process exiting/restarting; find root exit cause rather than treating backoff as root error |
| OOMKilled | Memory, limits, load profile, and runtime/provider changes |
| Running but not ready | Probes, startup, database, cluster, or management endpoints |
| Ready then repeated restarts | Liveness, shared dependencies, or unstable resources |

Logs can contain sensitive data. Bound time windows and output, and sanitize before pasting into tickets; never print entire environments or config files to hunt down one specific error.

## 7. Probes and Stabilization Windows

Startup, readiness, and liveness serve distinct objectives:

- Startup lets the server finish initialization within an appropriate limit.
- Readiness governs whether a pod should receive traffic.
- Liveness decides when a process must restart per design.

Liveness coupled too tightly to the database can trigger mass restarts when the database slows. An overly short startup probe can prevent new nodes from finishing valid initialization.

If using a readiness stabilization window (`minReadySeconds`) before marking replicas available, base it on evidence. That window dampens transient healthy flaps, yet still does not replace functional flow tests.

Do not extend all timeouts blindly just to push a rollout through; pinpoint which stage is slow and why.

## 8. Update Strategy and Capacity Budgets

For Deployments, `maxSurge` and `maxUnavailable` control temporary extra pods and permissible unavailable pods. They must align with the chosen Keycloak upgrade path.

Account for:

- Total connection pools while old and new nodes overlap.
- Remaining capacity while one node drains.
- Resources to schedule new nodes.
- Cold cache and cluster join load.
- External LDAP/IdP and keystore quotas.

Even a rollout that keeps all desired replicas available can overload the database due to temporary connection spikes.

### PodDisruptionBudget Does Not Replace Rollout Strategy

PDBs primarily constrain disruptions routed through voluntary eviction APIs. Do not treat them as an automatic block against Deployment controller pod deletions during rolling updates.

Configure controller update strategies and placement appropriately while understanding which disruptions PDBs do not block.

## 9. Cluster and Database During Rollouts

Each new node must join the right cluster and use matching data. Observe:

- Whether membership has the right count and environment.
- Whether join/leave converges within expected bounds.
- Whether nodes repeatedly get suspected of losing contact.
- Whether transport, credentials, and certificates are compatible.
- Whether database pools, locks, and migrations look healthy.
- Whether new objects post-migration have proper privileges.

Do not assume a ready node has no cache/state issues. Exercise requests across different nodes across representative scopes and flows.

### Migrations Are the Recovery Decision Point

If new-version startup already updated the schema, know whether the prior version is permitted to use that schema. Never re-run an old image solely because it worked before the rollout.

When a migration is waiting or failed, identify the active process and database state. Never manually alter schemas or clear locks to force a rollout forward.

## 10. Testing Identity Flows During Rollout

A representative test suite can cover:

| Flow | Required Evidence |
|---|---|
| New OIDC login | Accurate redirects, state/nonce/PKCE per flow, and proper session creation |
| New token request | Valid signature, issuer, audience, and permissions |
| Refresh | Works per policy, including across node switches |
| Client credentials | Automation/services obtain new tokens cleanly |
| MFA / required actions | Steps continue working with new providers/themes |
| LDAP / IdP | No mapping errors, timeouts, or identity linking failures |
| SAML | Matching bindings, signatures, recipients, and callbacks |
| Logout / account | Required session termination and self-service flows |
| Admin / automation | Authorized operations succeed via protected paths |

Do not run every test using super-admin credentials. Never record tokens, codes, or cookies in reports as proof of success.

### Test Old Tokens and New Tokens Separately

Old tokens may remain valid at APIs while the new Keycloak fails to issue tokens. New tokens may also issue yet carry wrong claims due to mapper/configuration changes.

For recently revoked permissions, distinguish normal propagation latency on already-issued tokens from a regression in new config. Evaluate against actual policy rather than checking a single cached token claim.

## 11. Comparing Against Baseline

Before rollout, record a baseline representing matching load and flows. During rollout, track:

- Login/token error rates segmented by appropriate client/realm groups.
- p95/p99 and latency distributions, not just averages.
- Timeouts and errors at the edge or dependencies.
- CPU, memory, restarts, queues, and pools.
- LDAP/IdP quotas and response times.
- Theme, CSP, redirect loop, or issuer mismatch errors at browsers/clients.

Where safe to segment, compare old vs. new nodes/images. Never use usernames or tokens as metric labels; choose bounded-cardinality dimensions.

Do not treat "no alerts fired" as sufficient proof if alerts do not cover the flows just changed.

## 12. Stop Criteria Must Be Defined Upfront

Signals that may require halting further rollout:

- Login/token error rates exceed chosen thresholds.
- Wrong issuer, signature, audience, or permissions.
- Ambiguous migration/schema state.
- Cluster membership fails to converge or unexpected members appear.
- Database/pool capacity or compute resources cross safe bounds.
- Credential or data leaks in logs or responses.
- Critical MFA, federation, or callback flows broken.

Thresholds must fit the system rather than applying one generic percentage across all risk levels. An unauthorized privilege grant can warrant immediate halt even when affecting very few requests.

When halting, preserve needed evidence and verify whether the controller continues applying changes. Never simply close a terminal running `rollout status` and assume deployment stopped.

## 13. Selecting Recovery by Changed Layer

| Scenario | Remediation Path to Evaluate |
|---|---|
| Wrong runtime config, no incompatible data impact | Fix config and perform a controlled re-rollout |
| Faulty image/provider, schema still backward-compatible | Revert to verified artifact via the proper managed source |
| Migration altered schema without downgrade support | Apply supported hotfix upgrade or supported recovery procedure |
| Secret rotated or revoked | Keep safe credentials, fix workload; never restore exposed secrets |
| Realm/client misconfigured | Fix exact resources if feasible; assess already-issued tokens/sessions |
| Database/data requires restore | Execute backup/restore plan with RPO/RTO and security re-verification |
| Routing/TLS error | Fix exact edge/DNS/certificate layer; keep issuer and validation intact |

No single rollback button reverses every row above.

### When Workload Rollback Is Appropriate

For directly managed Deployments, revision history can help revert the Pod template to a prior revision. Before using it, confirm that revision holds the intended artifact and matches current data compatibility.

With Operator/Helm/GitOps, update the source of intent through supported mechanisms. Direct edits on child resources may be overwritten immediately by reconciliation.

## 14. Limits of Kubernetes Rollback

Pod template revisions do not capture full state for:

- Databases and schemas.
- Realm/client configurations.
- Same-named Secrets/ConfigMaps whose contents changed.
- External endpoints, certificates, DNS, and proxy policies.
- Revoked keys or credentials.

Hence reverting to an older revision may still mount new Secrets. That may be intentional and required, or incompatible with the older app release; verify it explicitly.

Never pair an image rollback by blindly restoring all old secrets. If a secret was exposed, restoring it reopens the attack path. Reconcile the artifact/configuration combination so safe credentials remain active.

An old image tag also does not guarantee the old image if tags mutate. This is why digests and release records are essential.

## 15. When Database Restore Is Required

Restoring is a major data operation. Pick the restore point, assess data loss, and ensure no other writer continues mutating data outside the plan.

Before reopening service:

1. Pair the database with compatible image, providers, and configuration.
2. Verify hostname/issuer, keys, and external secrets.
3. Reapply mandatory credential/permission revocations newer than the backup point.
4. Check accounts, clients, roles, and representative flows.
5. Confirm a single authoritative data source and routing path per topology.
6. Monitor new connections, pools, and cluster health.

Never use a realm export as a full database backup when recovery requires state outside export scope. Never restore an old database under a live cluster without full process coordination.

## 16. Post-Recovery Stability Verification

Errors may drop right after action while queues, stale connections, or client retries linger. Continue observing until:

- Pod counts and digests match the source of intent.
- No stale or temporary nodes continue serving traffic unexpectedly.
- Membership, pools, and dependencies stabilize.
- New logins/tokens and previously broken flows succeed.
- Latency and error rates return within acceptable bounds.
- Temporary routes, privileges, and emergency credentials are cleaned up.

Document which changes remained, which were reverted, and any remaining constraints. Never record merely "rollback succeeded" from a CLI exit code.

## 17. Failed Rollout Example in the Learning Platform

A platform updates an image with a new theme and provider. Kubernetes creates pods and readiness passes, yet users logging in via a partner IdP fail after callback.

Flow tests catch errors on new nodes; machine-to-machine tokens keep working, so high-level dashboards look mostly normal at first. The team halts further rollout via the workload's management mechanism, captures targeted logs, and confirms no incompatible schema changes occurred.

They revert to the prior artifact through the managed deployment source while keeping current safe runtime secrets active. They then re-test IdP callbacks, MFA, new tokens, and stability across replicas.

In a separate upgrade, startup had already executed a schema migration. The team does not reuse the prior image-rollback playbook. Instead, they execute the prepared forward-fix/recovery procedure for that release alongside data checks and security revocations.

Both incidents share the symptom "failed rollout," yet demand distinct recovery decisions because different state layers changed.

## 18. Completion Criteria

A rollout or recovery concludes with sufficient operational basis when:

- The controller/source of truth and actual revision are confirmed.
- Pods, readiness, cluster, and database all have matching healthy evidence.
- New identity flows succeed, not just requests using cached tokens.
- Error rates and latencies meet targets over an adequate observation window.
- Rollback decisions accounted for schema, data, secrets, and issuers.
- No controller continues re-applying unintended broken state.
- Temporary resources, privileges, and routes are closed out and audited.
- Release records reflect the true final state.

Effective rollout observation distinguishes a running pod from an accurate identity service. Effective recovery starts by identifying which layers changed, then bringing the entire system back to a verifiable combination of artifact, data, and trust.