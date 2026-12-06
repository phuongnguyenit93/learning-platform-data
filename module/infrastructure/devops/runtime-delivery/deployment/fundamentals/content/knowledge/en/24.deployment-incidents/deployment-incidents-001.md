# Classifying Package, Configuration, Dependency, Infrastructure, and Routing Failures

A deployment can fail across multiple layers. An artifact may be invalid or fail to launch; configuration may be missing or point to the wrong environment; a database or dependent service may be unavailable; a node may lack resources; or an ingress, load balancer, or DNS record may route requests to the wrong destination. Initial symptoms often look similar: the application is unreachable, readiness fails, requests time out, or the error rate rises.

To respond quickly and avoid fixing the wrong layer, operations teams must classify incidents based on evidence. The first step is to determine **what changed**, **which scope is affected**, **which layer the request or workload stops at**, and **the actual state of the target system**. Only then should you choose an action such as fixing configuration, replacing the artifact, restoring a dependency, adjusting capacity, fixing routing, or triggering recovery.

## 1. Viewing deployment as a stack of layers

An application typically passes through multiple layers from packaging to delivering a response to the user:

1. **Artifact/package:** the image, binary, package, chart, or bundle built and distributed.
2. **Configuration/secrets:** environment variables, config files, secret references, feature flags, and manifests.
3. **Runtime:** processes, containers, entrypoints, permissions, filesystems, and runtime libraries.
4. **Dependencies:** databases, caches, queues, identity providers, partner APIs, and storage.
5. **Infrastructure/platform:** nodes, clusters, CPU, memory, disk, network, scheduler, and control plane.
6. **Routing/traffic:** DNS, ingress, service discovery, load balancers, gateways, firewalls, and routing policies.
7. **Application behavior:** readiness, request handling, background jobs, and business outcomes.

Layers have dependency relationships. For example, a Pod in `Pending` state typically requires checking the scheduler, capacity, quotas, or volumes; a running container failing readiness may involve configuration, dependencies, or application errors. A DNS failure can prevent connecting to a dependency even when the database itself is healthy. Classifying by where the symptom appears narrows the scope, though the root cause may reside in an earlier layer.

## 2. Distinguishing symptoms, immediate causes, and root causes

Do not treat the first error message as the final cause.

- **Symptom:** what is observed, such as HTTP 503, Pod restarts, readiness failure, or rollout timeout.
- **Immediate cause:** the closest component producing the symptom, such as an ingress having no healthy backend.
- **Root cause:** the change or condition causing that component to behave incorrectly, such as a new image not listening on the expected port, causing the readiness probe to fail.

For example: users receive 502; the ingress reports upstream connection refused; the Pod has an IP, but the process is not listening on the declared port; container logs show the application reads `PORT=8081` while the manifest/probe configures `8080`. Changing the ingress may mask the symptom in some cases, but the cause lies in the configuration contract between the application and the workload.

In the incident record, record symptoms, evidence, hypotheses, and confirmed causes separately. Do not turn the first hypothesis into a conclusion just because it fits a single log line.

## 3. Starting with blast radius and change timeline

Before diving into logs, determine how broadly the incident affects the system:

- The entire service or only one endpoint, job, or transaction type?
- All regions/clusters or only a single target?
- All versions or only the new artifact?
- All users or a single tenant/cohort/canary group?
- Only new requests or also background workers, queues, and batch jobs?
- Did it start before or after the deploy, config update, migration, or traffic switch?

Correlate the error onset time with deployment markers and change records. Gather `release_id`, `deployment_id`, `execution_id`, artifact digest, source revision, config revision, and rollout phase. If the incident started before the deployment or appears simultaneously in both old and new versions, expand the investigation to shared dependencies or infrastructure.

Do not conclude "caused by the new release" simply because errors occurred after the release. Temporal correlation helps prioritize hypotheses; logs, traces, per-version metrics, and actual target state inspection confirm them.

## 4. Classifying failures by layer

The table below serves as a starting point to guide investigation:

| Layer | Common symptoms | Evidence to collect | Initial handling direction |
|---|---|---|---|
| Artifact/package | Pull failure, digest mismatch, immediate process crash on start, missing files/libraries | Image digest, signature, provenance, build log, entrypoint, and container logs | Verify package source, use a tested artifact, or rebuild from a trusted source |
| Configuration/secrets | Missing variables, wrong endpoint/port, config parse error, authentication failure | Config revision, schema validation, secret reference/version, startup logs | Restore a valid config, fix mapping or secret reference within authorized permissions |
| Dependency | Connection refused/timeout, TLS/auth error, pool exhaustion, queue lag | Dependency health, traces, connection metrics, error codes, and network path | Identify which dependency is failing, check compatibility and recovery capability |
| Infrastructure/platform | Pod Pending, OOMKilled, disk pressure, node NotReady, quota or volume error | Scheduler events, node conditions, resource metrics, quotas, and storage events | Restore capacity/platform or adjust resources based on evidence |
| Routing/traffic | 404/502/503, wrong DNS, unhealthy target, traffic going to old version/wrong region | DNS answers, route/config revision, target health, ingress/gateway logs | Check hostname, port, selector, target group, policy, and propagation |
| Application/data | Requests succeed but produce wrong results, migration mismatch, duplicate or missing data | Business metrics, audit records, DB state, messages, and invariants | Stop harmful impact, isolate data, and choose rollback, roll-forward, or compensation |

An incident can span multiple layers. For example, an expired secret prevents the application from connecting to the database; dependency health from the application's perspective fails, but the root cause is configuration/credentials. Record the symptom layer and root-cause layer separately when they differ.

## 5. Artifact and package failures

Faulty artifacts typically manifest right at the pull, unpack, load, or process startup stage.

### Symptoms

- Image cannot be pulled or registry returns `manifest unknown`, `unauthorized`, or rate limit errors.
- Actual digest differs from the approved digest.
- Container exits immediately after startup (`CrashLoopBackOff` may be an observed state in Kubernetes, not the root cause).
- Binary reports wrong CPU architecture, missing shared library, or executable not found.
- Wrong entrypoint/CMD, file lacks execute permission, or incorrect working directory.
- Artifact runs locally but fails in the target runtime due to differing base image, ABI, or dependencies.

### Checks

1. Compare the actual image/package digest against the release manifest.
2. Verify signature, signer, and provenance if required by the pipeline.
3. Check the registry, repository, tag/digest, and pull permissions of the workload identity.
4. Read startup logs, exit code, termination signal, and runtime events.
5. Check image architecture, entrypoint, user, file permissions, and runtime libraries.
6. Compare the running artifact against the artifact tested on staging.

If the digest mismatches or the package source cannot be verified, do not continue deploying that package. You can revert to a verified digest or rebuild from an approved source revision, then re-run required gates. Do not fix by repointing a tag to content of unknown origin.

## 6. Configuration and secret failures

Configuration is part of the deployment state. The same artifact can work in staging yet fail in production due to differing endpoints, ports, feature flags, resource settings, or secret references.

### Symptoms

- Process reports missing environment variables or fails to parse the configuration file.
- Application connects to the wrong database, region, bucket, or API endpoint.
- `401`/`403` due to wrong credentials, audience, scope, or role.
- TLS handshake fails due to mismatched certificate, CA bundle, or hostname.
- Probe checks a different port/path than what the application actually opens.
- Feature flag enabled for an unintended group or config propagation incomplete.

### Checks

- Identify the config revision and secret reference/version applied to each target.
- Check schema, data types, required fields, and default values.
- Compare differences across environments using a diff with secret values redacted.
- Verify the service account/role has permission to read the secret reference.
- Check certificate/token expiration and audience/issuer if using identity tokens.
- Cross-check application port, container port, service port, and probe port.

Do not print secret values into logs for diagnosis. If secret exposure is suspected, follow the credential incident process: restrict access, assess scope, rotate/revoke, and update references. When restoring configuration, use a verified revision and record the change; avoid direct edits without audit trails.

## 7. Dependency and integration failures

An application may start normally yet fail to serve requests because a dependency is unavailable or the communication contract changed.

Common dependencies:

- Database: connectivity, authentication, schema, connection pool, locks, or replication lag.
- Cache: timeouts, memory pressure, eviction, incompatible serialization, or cluster unavailability.
- Message broker: authentication, missing topic/queue, consumer lag, partitions, or ACK failures.
- Identity provider: token endpoint, JWKS, issuer, audience, scope, or certificates.
- Partner APIs: rate limits, timeouts, payload/schema changes, or regional failures.
- Object storage/search: permissions, bucket/index, endpoints, consistency, and quotas.

### Isolation method

1. Use traces to pinpoint which dependency span causes latency or errors.
2. Check logs and metrics of both the caller and the dependency if accessible.
3. Verify DNS, routing, TLS, and identity before concluding a dependency is down.
4. Compare dependency version and contract against the application version.
5. Check connection pools, retries, circuit breakers, and timeouts.
6. Determine whether the error affects the old/control version or only the new version.

If a shared dependency is failing, rolling back the application may not resolve the issue. Pause the rollout, protect remaining capacity, and coordinate with the dependency owner. If the new contract is incompatible, choose an adapter, roll-forward, or revert producer/consumer in a safe order.

## 8. Infrastructure and execution platform failures

Infrastructure failures typically surface at the scheduler, node, storage, quota, or control plane layer. The application may be completely sound yet lack the conditions required to run.

| Symptom | Where to check | Example cause |
|---|---|---|
| Workload `Pending` | Scheduler events, node allocatable, taints, affinity, quotas | Insufficient CPU/memory, node selector mismatch |
| `OOMKilled` | Memory limits, working set, restart history | Limit too low or memory leak |
| `DiskPressure`/ephemeral storage failure | Node disk, image cache, logs, and ephemeral requests | Node out of space or workload writing too much |
| Volume attach/mount fail | PVC/PV events, storage class, topology, CSI driver | Zone mismatch, volume attached elsewhere, permission or driver error |
| Node `NotReady` | Kubelet, runtime, network plugin, node conditions | Node disconnected, runtime or CNI failure |
| Control plane/API unavailable | API server, controllers, admission, quota service | Management platform unable to process requests |
| Autoscaler not scaling out | Pending reason, cloud quota, node group limits | Quota exhausted or unsuitable pool configuration |

Diagnosis must distinguish scheduling failures from failures after the container has started. In Kubernetes, `kubectl describe pod` and Events usually provide Pending reasons; `kubectl logs` and `kubectl logs --previous` help inspect whether the process ran or the previous container crashed. Use the correct namespace, context, and access permissions.

Do not increase CPU/memory or replicas arbitrarily. Check node capacity, quotas, limit ranges, requests/limits, autoscaler, and impact on other workloads before adjusting.

## 9. Routing and traffic distribution failures

Routing is the layer that delivers requests from clients to workloads. The application and Pods may be healthy, yet users remain unable to reach the service if DNS, ingress, gateway, or load balancer is misconfigured.

Common issues:

- DNS record points to the wrong IP/endpoint or resolvers still cache stale values.
- Hostname/path/method does not match the route.
- Ingress/Gateway points to the wrong service, port, or namespace.
- Service selector matches no Pods or matches old-version Pods by mistake.
- Target group/load balancer marks backends unhealthy.
- Firewall, security group, network policy, or service mesh blocks traffic.
- TLS certificate does not match hostname or the chain is untrusted.
- Weighted routing/traffic split has not propagated evenly.
- Sticky sessions, connection draining, or DNS TTL keep clients hitting old targets.

### Inspection sequence

1. Verify what address the hostname resolves to from the client perspective and inside the cluster.
2. Check TLS/SNI, certificates, and HTTP responses.
3. Check route matches, gateway/ingress config revisions, and backend services.
4. Check selectors/endpoints/target health and port mappings.
5. Attempt direct access to the service or Pod from an authorized network path to isolate routing.
6. Check network policies, firewalls, mesh sidecars, and propagation/caching.
7. Cross-check actual traffic weights against deployment markers.

Do not fix 502 errors by increasing timeouts before confirming whether the upstream accepts connections. Longer timeouts can increase hanging requests and system load when backends are unhealthy.

## 10. Application and data failures after workload readiness

Passing readiness only proves that the probe met its configured conditions. It does not guarantee every business flow is working properly.

Signs to check:

- Requests return 2xx but write incorrect or incomplete data.
- A specific endpoint or tenant fails while overall metrics look normal.
- Messages are duplicated, dropped, or dead-letter counts rise.
- Background jobs run concurrently across both old and new versions.
- Migration completes, but old code cannot read new data.
- Payment/order success rate drops even though service availability remains stable.

When data errors occur, stop or throttle the offending writer, preserve audits/logs, and assess scope before running reverse migrations or restores. Distinguish code rollback, roll-forward, and compensation. Do not rely on image rollback as the sole way to restore already-modified data.

## 11. Initial triage workflow

Triage is the process of gathering enough information to determine severity, scope, and priority remediation direction. A practical sequence:

1. **Confirm the incident:** symptoms, start time, affected users/flows, and severity level.
2. **Protect the system:** halt traffic increases or rollouts if needed; avoid making additional changes that obscure investigation.
3. **Record release context:** deployment ID, artifact digest, config revision, target, and phase.
4. **Classify layer:** package, config, dependency, infrastructure, routing, or application/data.
5. **Check scope:** by version, region, endpoint, tenant, and control group.
6. **Collect evidence:** Events, logs, metrics, traces, deployment markers, and target system state.
7. **Form testable hypotheses:** state supporting evidence and data needed to refute them.
8. **Choose containment:** pause, reduce traffic, disable feature flags, isolate targets, or stop writers as planned.
9. **Choose remediation/recovery:** fix the right layer, rollback, roll-forward, or recover data.
10. **Verify and document:** verify runtime, business behavior, data, and final state.

If there is risk of data loss, unauthorized access, or widespread impact, prioritize containment and page the incident owner/on-call per organizational process. Do not wait to finish detailed classification before taking pre-approved protective actions.

## 12. Collecting evidence without mutating state

Early on, prioritize read-only operations to determine current state. Mutating commands or actions can erase causal traces or introduce new failures.

Kubernetes examples (adjust namespace/context per approved environment):

```bash
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl logs <pod-name> -n production --all-containers=true --tail=200
kubectl logs <pod-name> -n production --previous --tail=200
kubectl get deploy,rs,svc,endpoints -n production
```

These commands are read-only examples; actual permissions and resources may vary. Avoid pasting output containing secrets or personal data into public tickets/chats. Record timestamps, context, namespace, and exact commands used so evidence can be interpreted accurately.

For non-Kubernetes environments, gather equivalent state from the orchestrator, service manager, load balancer, registry, cloud control plane, or operational monitoring system.

## 13. Determining severity and response priority

Severity should reflect real impact, not just the technical error category.

| Severity | Illustrative impact | Response |
|---|---|---|
| Critical | Data loss, widespread transaction corruption, privilege leak, entire critical service down | Activate incident process, immediate containment, coordinate owners, continuous updates |
| High | Critical region/flow unavailable, fast SLO burn, rollout causing significant impact | Pause rollout, high-priority investigation, prepare recovery |
| Medium | Subset of features/tenants affected, workaround exists and blast radius is limited | Hold rollout, isolate, controlled fix |
| Low | Errors with no user impact or only in non-production environments | Record, handle per standard process, block promotion if required gates fail |

Classification can change as new evidence emerges. A package error in staging may be low severity; the same error in production becomes high if it brings down the entire service. Security or data integrity incidents require dedicated criteria even when the failing request count is small.

## 14. Choosing containment before fixing the cause

Containment limits impact while the team investigates. The appropriate action depends on the failure layer:

- Suspected artifact: stop promoting/deploying that digest, preserve evidence, and verify package source.
- Bad config: pause rollout or restore a verified config revision.
- Failing dependency: shed load, circuit-break, or pause consumers per runbook.
- Insufficient infrastructure capacity: hold rollout, protect critical workloads, and adjust capacity per policy.
- Broken routing: isolate faulty routes/targets or restore the prior routing revision.
- Data corruption: stop the offending writer or job, preserve audits and affected data.

Containment must also be recorded as a change event. If pausing or shifting traffic introduces a new change, log the actor, timestamp, target, before/after states, and reason. Avoid making multiple concurrent changes that make it hard to tell which action improved or worsened the situation.

## 15. Choosing remediation, rollback, or roll-forward

Once the cause is identified, select an action based on compatibility and blast radius:

| Confirmed cause | Potentially appropriate remediation | What must be verified |
|---|---|---|
| Wrong or corrupted artifact | Revert to verified digest or rebuild from trusted source | Signature/provenance, test evidence, and actual digest |
| Wrong config/secret reference | Restore config revision or update to correct reference | No secret exposure, permissions, and propagation |
| Dependency unavailable | Restore dependency or reduce caller load | Shared impact, retry storm, backlog, and data consistency |
| Insufficient capacity/quota | Adjust requests/limits, node pool, or quota per plan | Headroom, cost, quotas, and impact on other workloads |
| Wrong routing | Fix route/selector/target or restore prior revision | DNS/cache propagation, connection draining, and traffic split |
| Buggy new code but compatible data | Rollback code/traffic | Schema, writers, queues, and side effects |
| New data incompatible with old code | Roll-forward or corrective migration | Backups, reconciliation, compatibility, and approval |

Do not choose rollback merely because it is familiar. If a shared dependency is down, rollback may have no effect. If a schema change broke compatibility, rolling back code may prevent the app from starting. If an artifact's provenance cannot be verified, block release and preserve evidence rather than simply swapping tags.

## 16. Verifying after remediation

An incident can only be considered recovered once system state and user outcomes are verified. A remediation command succeeding or Pods transitioning to `Running` is not enough.

Post-remediation checks:

- Workloads run the expected artifact digest and config revision.
- Replicas/targets pass readiness and do not restart abnormally.
- DNS, routing, TLS, and backend targets work properly.
- Dependencies are reachable; pools, queue lag, and retries return to acceptable thresholds.
- Error rate, latency, throughput, and saturation stay stable over an observation window.
- Smoke tests and critical business flows pass.
- Data invariants, duplicate/missing records, and message backlogs are reconciled.
- No stray old writers, jobs, or routes are producing unintended side effects.
- Alerts have resolved or returned to normal monitoring state.

Record the recovery timestamp, release/deployment ID, actions taken, evidence, and open follow-ups. If recovery is only partial, represent the partial state explicitly and keep owners assigned for unresolved items.

## 17. Recording the incident timeline and change evidence

A timeline reconstructs events chronologically and links decisions to actual state.

An incident record should include:

- Detection time, estimated impact start time, and recovery time.
- Affected service, environment, region, tenant/cohort, and business flows.
- Release ID, deployment ID, artifact digest, source revision, and config revision.
- Markers for deploys, config changes, migrations, traffic switches, pauses, and rollbacks.
- Symptoms, severity, and affected metrics/SLOs.
- Hypotheses, confirming/refuting evidence, and confirmed root cause if identified.
- Containment/remediation actions, actors, and before/after states.
- Approval decisions or exceptions applied.
- Verification results and follow-up tasks.

Keep relevant logs/traces indexed by time and correlation ID. Do not edit or delete original markers to make the timeline look cleaner; if inaccurate data is discovered, add a correction event referencing the original event.

## 18. Example: rollout fails due to port configuration mismatch

Suppose `catalog-api` deploys successfully from an orchestration standpoint, yet readiness probes repeatedly fail and the ingress returns 503.

Triage process:

1. Markers show a new artifact digest was applied at 10:05 UTC.
2. Pods are `Running` with `Ready=0`; Events show the probe cannot connect to port `8080`.
3. Container logs show the app is listening on port `8081` because the new config revision sets `APP_PORT=8081`.
4. Service targets/probes still use port `8080`; ingress has no ready backends.
5. The team confirms this is a port/config contract mismatch between app and manifest, not a database or node capacity issue.
6. Pause rollout, restore a compatible config revision, or update service/probe per approved design.
7. Verify readiness, ingress access, error rate, and smoke tests.
8. Record the config change marker, deployment result, and confirmed cause.

This example shows `Pod Running` does not prove service readiness. You must trace from process through service routing and the user access path.

## 19. Example: routing failure while application and dependencies remain healthy

Suppose after a deploy, one region returns 502 while Pods are all ready and the database operates normally.

The team checks:

1. Metrics show errors are isolated to region `ap-southeast-1`.
2. Traces show requests never reach the application span.
3. Ingress logs record that the upstream endpoint no longer exists.
4. The Service selector was updated to match a new Deployment label, but Pod labels did not match.
5. Other regions still use the old selector and are unaffected.
6. The team restores the verified selector/route revision and inspects endpoint lists and target health.
7. Verify requests through the gateway, TLS, error rate, and proper traffic distribution.

In this situation, a full artifact rollback may be unnecessary if the code and dependencies are sound. Remediation should focus on route/selector while keeping the verified artifact.

## 20. Common mistakes

- **Fixing the first layer that alerts:** ingress logs may report upstream errors when the cause lies in Pods, config, or dependencies.
- **Treating Running as healthy:** readiness, routing, and business logic may still be broken.
- **Blaming the release solely because errors appeared after deploy:** shared dependencies or infrastructure may have changed.
- **Looking only at aggregate metrics:** failures in a specific region, version, endpoint, or tenant get masked.
- **Swapping tags to grab another artifact without verifying digest:** risks deploying content of unknown origin.
- **Printing secrets to debug configuration:** creates a secondary credential exposure incident.
- **Increasing timeouts to mask upstream failures:** causes requests to hang longer and increases load.
- **Scaling replicas before checking quotas/capacity:** creates more Pending Pods or impacts other workloads.
- **Rolling back code while ignoring migrations/messages:** old code may not understand current data.
- **Making multiple changes at once:** loses the ability to tell which action resolved the cause.
- **Not recording partial state:** misses updated targets or side effects that already occurred.
- **Closing an incident as soon as probes turn green:** skips smoke tests, business outcomes, and data reconciliation.

## 21. Deployment incident triage and handling checklist

**Determine scope**

- [ ] Recorded timestamp, symptoms, severity, and affected user flows.
- [ ] Identified involved service, version, region, cluster, endpoint, and cohort.
- [ ] Retrieved release/deployment/execution ID, artifact digest, and config revision.
- [ ] Cross-checked against deployment markers and concurrent changes.

**Classify by layer**

- [ ] Artifact/package verified for digest, signature, source, and entrypoint.
- [ ] Config/secrets have correct revision, schema, endpoint, port, and permissions.
- [ ] Dependencies checked for health, contract, network, TLS, and authentication.
- [ ] Infrastructure checked for scheduling, capacity, quotas, nodes, and storage.
- [ ] Routing checked from DNS through gateway, service, endpoints, and target health.
- [ ] Application/data checked via logs, traces, business metrics, and invariants.

**Containment and recovery**

- [ ] Rollout paused or traffic limited while error scope remains unclear.
- [ ] Read-only evidence collected prior to corrective changes when feasible.
- [ ] Remediation/rollback/roll-forward action matches the confirmed cause.
- [ ] Data compatibility, side effects, queues, and background jobs evaluated.
- [ ] Changes include actor, approval, timestamp, and before/after state.

**Verification and incident closure**

- [ ] Workloads, routing, and dependencies reached desired state.
- [ ] Metrics/SLOs remained stable across an appropriate observation window.
- [ ] Smoke tests and business verification passed.
- [ ] Data, messages, and side effects reconciled.
- [ ] Incident timeline, root cause/evidence, and follow-up owners recorded.

Effective deployment incident triage begins with blast radius and actual state, then traces across artifact, configuration, dependency, infrastructure, routing, and application/data layers. Use evidence to separate symptoms from causes, containment to limit impact, and verification to confirm recovery. When every change is linked to an artifact digest, config revision, and incident timeline, teams can fix the right layer, reduce trial-and-error, and improve the reliability of future releases.
