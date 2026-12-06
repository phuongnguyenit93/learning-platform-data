# Handling Emergency Security Patch Releases When Normal Cycles Cannot Wait

> **Lesson Scope:** Security and Controls in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson guides teams on organizing an emergency release flow when a vulnerability is actively exploited, poses high impact, or requires patching ahead of normal release schedules. Emphasis is on risk triage, blast-radius scoping, shortening decision time, preserving essential security controls, choosing suitable rollout strategies, post-deploy verification, and safe recovery.

## 1. Why Do We Need an Emergency Patch Release Flow?

Standard release cycles usually follow fixed schedules: code freezes, full test suites, scheduled approvals, batched rollouts, and observation windows. This cadence suits routine product changes, yet can be too slow when:

- A vulnerability has a public exploit or is being actively exploited in the wild.
- A core library/runtime vulnerability impacts multiple services.
- Secrets, signing keys, or credentials are exposed and need immediate replacement.
- A public endpoint permits unauthorized access or code execution.
- A vendor releases a patch for a critical component requiring urgent rollout.
- A security advisory indicates current configurations no longer provide adequate mitigation.

In these scenarios, waiting for the next release train prolongs exposure. However, rushing out an unverified artifact can trigger new outages or open the door to supply-chain compromise.

An emergency patch flow cuts wait time by prioritizing work by risk, parallelizing independent steps, and using a risk-appropriate test scope. Gates proving the artifact is trustworthy, accurately targeted, and recoverable must still be preserved.

~~~text
Security advisory / exploit signal
              |
              v
      Triage severity + exposure
              |
        +-----+------+
        |            |
   Contain now    Patch required
        |            |
        +------v-----+
          Emergency change
                 |
          Identify affected assets
                 |
          Build trusted patch
                 |
       Minimum security/quality gates
                 |
       Approve scope + rollout plan
                 |
       Canary / rolling / blue-green
                 |
       Verify fixed version and health
                 |
       Close exposure / retain evidence
~~~

## 2. Distinguishing Emergency Patches, Expedited Releases, and Compensating Controls

Not every security patch requires the exact same workflow. Distinguish between:

| Type | When Used | Objective |
| --- | --- | --- |
| **Emergency patch** | Active exploitation or high immediate risk | Update artifacts/runtimes to eliminate the vulnerability rapidly |
| **Expedited security release** | Severe vulnerability without direct exploitation evidence yet | Move fixes through a streamlined, controlled flow |
| **Compensating control** | Cannot patch immediately or need preparation time | Reduce exposure via WAF, network policy, feature disablement, access revocation, or isolation |
| **Scheduled patch** | Risk is controlled and can wait for schedule | Deploy on the standard release cycle |

Compensating controls do not replace long-term patches when components remain exploitable. They are temporary measures carrying an owner, expiration, and removal conditions.

### 2.1. When Is Immediate Action Needed?

A vulnerability may warrant the emergency path when several factors converge:

- An active exploit or reliable exploitation guide exists.
- The vulnerable component is reachable from the Internet or untrusted networks.
- The vulnerable code path is enabled and reachable.
- The asset holds sensitive data or high privileges.
- Consequences include remote code execution, auth bypass, data exfiltration, or privilege escalation.
- No sufficiently strong compensating control exists.
- A vendor-verified patch or reliable fix is available.

CVSS is a helpful input, yet it does not determine urgency alone. Combine exploitability, exposure, asset criticality, business impact, and real-world mitigation options.

## 3. Prioritizing by Actual Risk

Triage must assess both vulnerability severity and whether your specific systems are affected.

| Factor | Question to Answer |
| --- | --- |
| Exploit status | Are there in-the-wild exploits, PoCs, or confirmed attack campaigns? |
| Exposure | Is the component public-facing or reachable from untrusted networks? |
| Reachability | Does the application actually invoke the vulnerable code path? |
| Asset criticality | Does the service handle payments, identity, secrets, or sensitive data? |
| Privilege | With what privileges does it run, and what systems could it affect? |
| Impact | Can attackers read/modify data, execute code, bypass auth, or disrupt service? |
| Patch confidence | Does the vendor patch have verified notes and reliable checksums/signatures? |
| Mitigation | Can the attack vector be blocked while preparing the patch? |
| Deployment risk | Does the patch alter critical ABIs, protocols, schemas, runtimes, or behavior? |

### 3.1. Triage Examples

| Scenario | Typical Response |
| --- | --- |
| RCE actively exploited on a public endpoint | Emergency containment and immediate controlled patch rollout |
| Critical flaw in a package not loaded in production | Verify reachability, exposure, and assets; set an expedited deadline |
| Vulnerability in a dev-only library absent from runtime artifacts | Document scope, update dependency, and verify build chain |
| Credentials leaked in a repository | Revoke/rotate credentials immediately; investigate accesses and publish updated config |
| Kernel/runtime vulnerability across a fleet | Apply mitigations, batch nodes/VMs, schedule restarts/reboots, and check live-patch support |
| No vendor patch available yet | Isolate/disable the vector, heighten monitoring, and track advisories until fixed |

Never conclude "unaffected" simply because a scanner did not list a package name. Inspect image layers, vendored dependencies, static binaries, runtime plugins, base images, and bundled package copies.

## 4. Identifying Affected Asset Scope

Before deploying, list every place the vulnerable component exists.

Inventory sources can include:

- Software Bill of Materials (SBOM) of running artifacts.
- Container registries and image digests.
- VM/server inventories and package manifests.
- Function/runtime versions and deployment packages.
- Kubernetes workloads, DaemonSets, node images, and sidecars.
- Dependency lockfiles and build provenance.
- Cloud services, managed runtimes, and provider advisories.
- CMDB/service catalogs and service owners.
- Regions/accounts/projects and staging/production environments.

### 4.1. Searching by Running Artifacts

Checking source repositories alone is insufficient. A service may be running an image built from an older commit or a base image containing the vulnerable package. Map end-to-end:

~~~text
Vulnerability / package version
              |
              v
       SBOM + image digest
              |
              v
    Running deployment inventory
              |
      +-------+--------+
      |       |        |
    K8s      VM     Serverless
   workload fleet   revision
      |       |        |
      +-------+--------+
              |
              v
      Owner + region + exposure
              |
              v
      Patch coverage / exception
~~~

### 4.2. Identifying Owners and Blast Radius

Each asset needs an owner, environment, exposure level, criticality, release channel, and patch status. If the vulnerable package sits in a base image shared across many services, prioritize updating the base image and list every downstream image needing a rebuild.

### 4.3. Checking Secondary Deployment Paths

Inspect workers, cron jobs, migration jobs, admin consoles, sidecars, build runners, bastions, image caches, and disaster-recovery regions. Patching an API while a worker still runs the vulnerable runtime leaves an exploitation path open.

## 5. Containment While Preparing the Patch

When immediate patching is impossible, reduce exposure first if it can be done safely.

Temporary measures:

- Block affected routes or endpoints at the WAF/API Gateway.
- Disable vulnerable features or protocols.
- Restrict ingress via firewalls/security groups/network policies.
- Reduce service account or workload identity privileges.
- Isolate workloads from unneeded data or network segments.
- Disable vulnerable plugins/modules.
- Block egress to unneeded destinations.
- Increase logging/detection for exploitation indicators.
- Revoke or rotate credentials if exposure is possible.

### 5.1. Evaluating Mitigation Impact

An overly broad WAF rule can block legitimate traffic. Network isolation can break health checks or dependencies. Disabling features can disrupt business operations. Every control needs an owner, scope, effective window, verification method, and rollback conditions.

### 5.2. Recording Expirations

Every compensating control must document:

- Incident/change ID.
- Vulnerability and protected assets.
- Accountable owner.
- Applied date/time.
- How effectiveness is verified.
- Expiry/review time.
- Removal criteria after patching completes.

Never leave temporary firewall rules, feature flags, or exceptions active indefinitely.

## 6. Emergency Changes: Decision Authority and Auditing

An emergency release needs a fast approval path, yet must still establish who is accountable for changing production.

Minimum details in an emergency change record:

- Security advisory/CVE or incident reference.
- Why it cannot wait for the regular release cycle.
- Affected services, assets, environments, and regions.
- Risk assessment and exploit/exposure evidence.
- Current artifact/version and target version.
- Test evidence and security scan results.
- Rollout strategy, batch sizes, and stop conditions.
- Rollback/roll-forward plan.
- Deployment owner, approver, and incident commander.
- Start time, deadline, and verification results.

### 6.1. Break-Glass Approval

Break-glass processes may be used when regular approvers are unavailable and delay creates severe risk. Require:

- Pre-authorized, role-restricted break-glass privileges.
- At least one independent accountable approver when circumstances permit.
- Recorded actor, justification, timestamp, and scope.
- Short-lived elevated credentials.
- Audit logs immutable to the executor.
- Post-incident review within a defined deadline.

Never use break-glass to skip artifact provenance checks or deploy an unverified binary. If a reduced test scope must be accepted, explicitly record what remains untested and add compensating monitoring.

### 6.2. Distinguishing Approval from Notification

Approval is an accountable, auditable decision. Notifying stakeholders does not replace approval. Emergency changes still require records so related teams know which release is running and who is coordinating it.

## 7. Minimum Quality Gates to Preserve

An emergency flow can cut wait times, trim test scopes based on risk, and parallelize independent steps. Do not skip these core controls:

| Gate | Minimum Evidence |
| --- | --- |
| Patch authenticity | Trusted vendor/repository source, checksums/signatures where available |
| Scope validation | Confirmation of exact affected packages/versions/assets |
| Code/build integrity | Built from controlled source/commit with clear artifact digest |
| Security scan | SCA/image scan and policy check on the new artifact |
| Targeted tests | Regression reproduction proving the flaw is fixed and related paths work |
| Compatibility | Runtime/config/schema/protocol compatibility |
| Deployment plan | Explicit targets, batches, health gates, and stop conditions |
| Rollback/forward plan | Safe version, recoverable data, and restorable config |
| Approval/audit | Owner, approver, or break-glass record |
| Post-deploy verification | Confirmed patched version and passing health/security signals |

### 7.1. Steps That Can Run in Parallel

- Inventorying assets and verifying the advisory.
- Preparing test environments and checking patch notes.
- Building the candidate and preparing rollout manifests.
- Checking quota/capacity and rollback-target readiness.
- Drafting mitigations and monitoring queries.
- Preparing change records and internal notifications.

Never execute two conflicting changes concurrently against the same production resource. Enforce concurrency locks on releases for the same service/environment.

### 7.2. Risk-Justified Reduced Test Scope

Prioritize tests along the affected code paths, protocols, runtimes, and business-critical flows. When full regression cannot run immediately, explicitly record what was skipped, assess impact, and tighten monitoring/rollout guards. Never report unexecuted tests as `PASS`.

## 8. Verifying Patches and the Software Supply Chain

Emergency patches often ship under high pressure, raising the risk of pulling wrong packages or tampered artifacts.

Verify:

- Advisories and release notes come from official vendors/maintainers.
- Package/version matches your ecosystem and runtime.
- Checksums or signatures validate against publisher keys.
- Dependency lockfiles are updated intentionally.
- Build runners and source repositories are protected.
- Artifacts carry immutable digests.
- SBOMs are generated or updated.
- Image/package scans pass defined policies.
- Signatures/provenance/attestations are stored where supported by the pipeline.
- Deployment references solely the tested artifact digest.

Example release manifest:

~~~yaml
release:
  service: checkout
  change_type: emergency-security-patch
  source_commit: "a1b2c3d4"
  artifact:
    image: registry.example.com/checkout
    digest: "sha256:REPLACE_WITH_VERIFIED_DIGEST"
  security:
    advisory: "CVE-YYYY-NNNN"
    fixed_component: "example-library"
    fixed_version: "4.8.2"
    sbom_reference: "artifact://security/checkout/sbom.json"
    signature_verified: true
  rollout:
    strategy: RollingUpdate
    initial_batch: 1
~~~

Values above are illustrative placeholders. Never use placeholder digests or fake CVEs in real change records. Release manifests must accurately bind the artifact, advisory, and environment.

### 8.1. Do Not Rely on Mutable Tags as Evidence

Tags like `latest`, `stable`, or `security-patch` can move. Record exact image digests or package checksums to prove which binary was deployed.

### 8.2. Rebuilding from Patched Base Images

If the vulnerability resides in the OS/base image, updating dependencies in the application repository alone may not fix it. Rebuild all downstream images from the patched base image, rescan, and verify running deployments have been replaced.

## 9. Risk-Based Patch Testing

A patch may close a vulnerability while altering behavior or introducing regressions. Select tests according to affected components.

| Test Type | Objective |
| --- | --- |
| Reproduction test | Prove the exploit condition no longer succeeds in a safe lab environment |
| Unit/regression | Verify the patched code paths |
| Dependency compatibility | Verify API/ABI/runtime versions |
| Integration | Database, queue, cache, identity, and network interactions |
| Authentication/authorization | Ensure no bypasses or excessive privileges were introduced |
| Performance | Latency, CPU, memory, and startup times |
| Startup/readiness | Process starts cleanly and passes readiness probes |
| Security scan | Artifact no longer carries policy-blocked components/versions |
| Smoke test | Critical business flows continue working |
| Rollback/forward rehearsal | Confirm recovery paths are viable |

### 9.1. Reproduction Tests Must Be Safe

Reproduce vulnerabilities only in isolated labs or controlled test harnesses. Never run exploits against production to "confirm" a patch. Use regression assertions or vendor-supplied tests to validate safe behavior.

### 9.2. Testing Config and Data Compatibility

Patches may alter config keys, TLS defaults, database drivers, or protocols. During multi-version rollouts, stable and patched versions may share state simultaneously. Inspect:

- Database schemas and migration order.
- Event/message schemas.
- Cache keys/serialization.
- Session/token formats.
- TLS/certificate trust.
- Secret rotation and permissions.
- API/ABI compatibility with dependent services.

### 9.3. Minimum Tests Before Production

At minimum, prove the candidate starts, configuration validates, critical regressions pass, the artifact comes from a trusted source, and stop/recovery mechanisms exist. During active severe exploitation, soak windows may be shortened after weighing risk, provided guardrails and heightened monitoring are enabled.

## 10. Selecting a Rollout Strategy for Emergency Patches

No single strategy suits every patch. Choose based on blast radius, exposure duration, recoverability, capacity, and scope of change.

| Strategy | Advantages | Risks/Costs | Best Suited When |
| --- | --- | --- | --- |
| Recreate | Simple, guarantees replacing all old processes/images | Downtime during stop/start; concentrated blast radius | Small services, tolerable downtime, or full runtime restarts needed |
| Rolling Update | Replaces in batches while preserving partial capacity | Mixed versions, requires compatibility and spare capacity | Multi-replica workloads, compatible patches, minimizing downtime |
| Blue-Green | Keeps old pool for rapid failback; candidate tested separately | Cost of running two pools; shared data must be compatible | Critical services needing rapid traffic cutover with spare capacity |
| Canary | Small initial blast radius; observed under live traffic | Longer rollout duration; demands strong metrics | Patches modifying behavior, dependencies, or runtimes needing observation |

### 10.1. When Exploitation Is Active

A 1% Canary lasting several hours leaves most traffic hitting the vulnerable version. In such cases, consider:

- Applying containment first to shrink exposure.
- Using larger batches once the candidate passes minimum gates.
- Deploying concurrently across zones/regions if capacity permits.
- Using a fast Rolling Update with `maxUnavailable` tuned to availability targets.
- Using Blue-Green for fast cutover once the candidate is verified.
- Keeping Canaries short with strict stop conditions and explicit deadlines.

Decisions must balance ongoing exposure risk against deployment risk. Never assume "Canary is always safest."

### 10.2. Priority Guidelines

- Low behavior-change, compatible patch: Rolling Update is often effective.
- Full runtime/kernel restart needed: batch nodes/VMs and verify capacity.
- High regression risk patch: Canary or Blue-Green.
- Old version unsafe to keep serving: fast cutover or containment rather than prolonged coexistence.
- No capacity for two pools: controlled Rolling Update or maintenance window.

## 11. Setting Rollout Gates and Stop Conditions

Before release, define conditions to proceed, pause, and roll back or roll forward.

| Signal | Example Gate | Action |
| --- | --- | --- |
| Patch coverage | Target batch runs exact fixed version/digest | Do not advance to next batch if version mismatches |
| Readiness/availability | Meets defined healthy threshold | Pause when Pods/instances fail Ready |
| Error rate | Within baseline + threshold | Halt ramp and investigate |
| Latency | No severe p95/p99 regression | Hold or route back |
| Authentication failures | No abnormal spikes | Inspect config/credentials |
| Security detections | Identified exploit signals cease | Escalate if exploitation persists |
| Resource saturation | CPU/memory/connections within bounds | Scale or reduce batch size |
| Business invariants | Zero duplicate/lost transactions | Stop immediately if violated |
| Version coverage | Zero remaining vulnerable assets in scope | Close incident only with verified evidence |

### 11.1. Set Deadlines for Each Batch

Emergency patches must shrink exposure quickly. Each batch requires a timeout and owner. If a batch fails to become healthy within its deadline, halt the rollout and triage; never leave pipelines hanging indefinitely.

### 11.2. Track Both Numerator and Denominator

A low error ratio across a handful of requests proves nothing. Record total requests, error counts, observation duration, and traffic mix. For security patches, also track version coverage and security signals—not just application SLIs.

### 11.3. Multi-Region Rollouts

Sequencing by region/cell limits blast radius, yet for globally exposed vulnerabilities, do not leave vulnerable regions waiting indefinitely without mitigations. Document rollout order and prioritization rationale.

## 12. Kubernetes Rolling Update Example

Suppose a Deployment runs four replicas. The patch is built into a new image digest and rolled out in batches:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
~~~

Before rollout:

- Confirm the image digest is scanned and signed/verified per policy.
- Verify config and secret references.
- Check `PodDisruptionBudget` and node capacity.
- Verify database/event compatibility with older Pods.
- Confirm the rollback target is a safe version.
- Define batches, deadlines, and coordinator.

Deploy via approved GitOps or release pipelines. The commands below illustrate observation only:

~~~bash
kubectl -n production rollout status deployment/checkout --timeout=120s
kubectl -n production get deployment checkout
kubectl -n production get pods -l app=checkout -o wide
kubectl -n production get replicasets -l app=checkout
kubectl -n production get events --sort-by=.lastTimestamp
~~~

If the rollout stalls, inspect Pod events, readiness probes, image pulls, configs, and dependencies. Never rely solely on command exit codes.

### 12.1. PDB and Rolling Update

`PodDisruptionBudget` protects against voluntary evictions via the Eviction API; it does not constrain the Deployment controller during a Rolling Update. `maxUnavailable` and `maxSurge` govern the rollout. Budget capacity separately for rollouts and node maintenance.

### 12.2. Never Roll Back Blindly to a Vulnerable Image

`rollout undo` reverts a Deployment to an earlier revision. Do this only if that older revision does not contain the vulnerability being patched or has strong approved mitigations. If the older revision remains vulnerable, prefer a forward fix or keep the workload isolated/mitigated until a safe build is ready.

In GitOps, update desired state in Git per workflow; imperative cluster changes may be overwritten by controller reconciliation.

## 13. Patching VMs, Servers, and Operating Systems

OS/kernel/runtime patches may require service restarts or machine reboots.

Workflow:

1. Identify running packages, kernels/runtimes, and machine images.
2. Build a new machine image or update packages from trusted repositories.
3. Test boot, agents, storage, networking, and application startup.
4. Drain one VM/node from the Load Balancer.
5. Update or replace VMs in batches.
6. Reboot if required by the patch.
7. Run preflight, readiness, and smoke checks.
8. Return the machine to the LB and observe.
9. Advance to the next batch once gates pass.
10. Verify the entire fleet runs the fixed package/kernel.

### 13.1. Live Patching

Some OS/kernels support live patching certain flaws without an immediate reboot. Verify:

- Whether the kernel/distro/version is supported.
- Whether the advisory falls within live-patch scope.
- Whether the patch is actually applied and active.
- Whether a reboot is still required for remaining components.
- Whether security scanners/inventories detect the patched state.

Installing a package on disk does not prove the running kernel is patched. When a reboot is required, track hosts still pending reboot alongside completion deadlines.

### 13.2. Fleet Coverage

Use inventory to verify every instance/host. Never close an incident merely because a new image was built; machines still running from older images remain vulnerable.

## 14. Serverless and Managed Runtimes

In serverless, patches may reside in function packages, container images, runtime versions, or provider-managed runtimes.

Clarify responsibilities:

- **Customer-managed dependencies:** rebuild packages/images and deploy a new version.
- **Custom container base images:** rebuild from the patched base image.
- **Managed runtimes:** check provider advisories, runtime deprecation policies, and migration deadlines.
- **Layers/extensions:** check layer versions and every function referencing them.
- **Edge/API gateways:** update policies/routing/configs if the vector sits at the edge.

Deploy a candidate revision/version, run smoke tests, shift traffic if supported by the provider, and verify the patched version handles live invocations. For managed runtimes, do not assume a provider update instantaneously replaces every execution environment; inspect provider notices, rollout semantics, and telemetry.

## 15. Compensating Controls and Feature Flags

When a patch cannot deploy immediately, reduce risk with temporary controls:

| Control | Use Case | What to Verify |
| --- | --- | --- |
| WAF/API rules | Block exploit request patterns or routes | False positives and rule coverage |
| Network isolation | Restrict access sources | Dependencies and health-check paths |
| Feature flag OFF | Disable vulnerable code paths | No alternate call paths remain |
| IAM/role reduction | Limit post-compromise blast radius | Minimum permissions still suffice for service |
| Disable plugin/module | Vulnerable optional component | No hidden dependencies |
| Secret rotation/revocation | Potentially exposed credentials | Consumers adopted new secrets |
| Egress restriction | Block outbound connections to unneeded destinations | Legitimate outbound traffic intact |

Feature flags reduce exposure only when every call path into the vulnerable code is gated. Flags do not replace patches if the vulnerable code remains reachable via other APIs, background jobs, or workers.

## 16. Rollback, Roll-Forward, and When Returning to Older Versions Is Unsafe

Emergency security releases carry a critical nuance: the previous version may be the exact vulnerable version. Consequently, a normal rollback can re-open the vulnerability.

| Scenario | Recommended Action |
| --- | --- |
| Patch causes regression; old version is unaffected by the flaw | Roll back to a verified safe revision |
| Patch causes regression; old version remains vulnerable | Forward fix, containment, or isolation; do not route back to vulnerable version without mitigation |
| Patch introduces bad config | Restore compatible config while retaining the fixed artifact if possible |
| Patch breaks schema | Forward migration/adapter; avoid destructive down migrations |
| Patch invalidates compromised old credentials | Keep new credentials and fix consumers; never restore revoked secrets |
| Runtime/kernel patch requires reboot | Complete batched reboots; never mark pending-reboot hosts as fixed |
| Candidate compromised or invalid signature | Halt release, revoke artifact, and investigate supply chain |

### 16.1. Rollback Targets Must Be Safe

Before an emergency release, explicitly record:

- Which artifact digest/version can serve as a fallback.
- Whether that version contains the vulnerability being patched.
- Which mitigations must remain active if falling back.
- Config/schema compatibility.
- Whether secrets/certificates remain valid.
- Recovery time and required capacity.

If no safe rollback target exists, the runbook must detail forward recovery and containment.

### 16.2. Roll-Forward May Be Safer

If the older version is vulnerable, recovery typically means shipping an updated patch, deploying the next fixed build, or disabling the affected feature. Keep security controls intact rather than routing traffic back to an exploitable binary for speed.

### 16.3. Data Compatibility

Never run destructive down migrations during an incident if they risk losing data or breaking compatibility with fixed builds. Use Expand–Migrate–Contract, preserve backward-compatible schemas, and separate artifact rollback from data rollback.

### 16.4. RTO and RPO in Emergency Patching

- **RTO:** set a maximum time to restore safe service if a patch causes regressions or rollout disruption. Measure from failure detection until traffic serves on a safe version, health gates pass, and in-flight operations are handled.
- **RPO:** define acceptable business data loss during failback/forward recovery. For committed orders, payments, and events, prefer audited reconciliation and compensation over blind deletion or replay.
- If the older version remains vulnerable, measure RTO against rehearsed forward-fix/containment plans rather than using revert-to-vulnerable timings as your target.
- Log detection, decision, scale/cutover, warm-up, verification, and reconciliation timings to compare against objectives.

## 17. Secret, Certificate, and Credential Rotation During Incidents

If a vulnerability enabled secret reading or credentials show signs of exposure, patching code alone is insufficient.

Workflow:

1. Identify potentially affected credentials, tokens, and certificates.
2. Inspect audit logs and access histories.
3. Generate new credentials or certificates.
4. Scope permissions to least privilege and distribute via secret manager.
5. Switch workloads to the new credentials.
6. Verify authentication and connections.
7. Revoke old credentials per incident policy.
8. Confirm zero consumers remain on old secrets.
9. Store secret version references, never secret values.

When credentials are confirmed compromised, never retain old credentials merely to support rollback. If a temporary compatibility bridge is unavoidable, base it on a formal risk assessment with a strict expiry.

## 18. Post-Deployment Verification

After rollout, prove two facts: the service is healthy and the vulnerability is eliminated across the entire scope.

### 18.1. Coverage Verification

- Every in-scope target runs the fixed package/version.
- No old Pods, VMs, or functions receive traffic or run background jobs.
- Base images and downstream images are rebuilt.
- Nodes/hosts rebooted where required by the patch.
- Managed runtimes reflect verified versions/policies.
- Image caches and autoscaling templates no longer spawn vulnerable instances.
- Disaster-recovery regions and standby environments are updated.

### 18.2. Security Verification

- Scanners detect the fixed version.
- SBOMs and artifact provenance are updated.
- Advisory/vulnerability statuses are reconciled.
- Exploit-related detection signals drop to expected levels.
- WAF/network mitigations stay active until full patch coverage is achieved.
- No signs of compromise requiring separate incident response are present.

### 18.3. Service Health Verification

- Availability/readiness.
- Error rates and latency.
- CPU/memory/disk/network utilization.
- Database connections/queries.
- Queue lag/retries/DLQ.
- Authentication/authorization failures.
- Business invariants and transaction integrity.

A deployment can succeed at the orchestrator level while vulnerable instances linger in the fleet. Never close an incident based solely on "rollout complete."

## 19. Tracking Patch Coverage and Deadlines

An emergency patch dashboard should surface:

| Field | Purpose |
| --- | --- |
| Advisory/CVE | Identify the vulnerability |
| Affected component | Package/runtime/base image |
| Fixed version | Target patched version |
| Asset count | Total assets in scope |
| Patched count | Assets verified fixed |
| Pending count | Unpatched assets |
| Exception count | Assets unable to patch yet and why |
| Mitigation status | Active temporary controls |
| Region/environment | Deployment scope |
| Last verified | Timestamp of latest verification |
| Owner/deadline | Accountability and target completion |

Suggested metrics:

- `security_patch_assets_total`
- `security_patch_assets_verified`
- `security_patch_assets_pending`
- `security_patch_rollout_failures_total`
- `security_patch_version_mismatch_total`
- `security_mitigation_active`
- `security_exception_age_seconds`
- `security_patch_time_to_verified_seconds`

Avoid using CVEs, host IDs, or secrets as high-cardinality metric labels unnecessarily. Asset-level detail belongs in inventories, tickets, and audit records.

## 20. Emergency Security Patch Runbook

### Phase A — Triage and Containment

1. Confirm the advisory, fixed version, and exploitation status.
2. Assess exposure, reachability, asset criticality, and blast radius.
3. Inventory affected artifacts, VMs, Pods, and functions.
4. Apply temporary mitigations if the patch is not yet ready.
5. Open an emergency change/incident record and assign an owner.

### Phase B — Build and Verify

1. Obtain the patch from a trusted source.
2. Verify signatures/checksums and release notes.
3. Update dependencies/base images.
4. Build an immutable artifact and generate an SBOM.
5. Scan the image/package and verify provenance.
6. Run reproduction/regression, integration, and critical smoke tests.
7. Confirm config/schema compatibility.
8. Record artifact digest, test evidence, and rollout plan.

### Phase C — Approve and Deploy

1. Confirm approver/break-glass authority.
2. Choose Recreate, Rolling, Blue-Green, or Canary.
3. Define batch sizes, deadlines, health gates, and stop conditions.
4. Check capacity, PDB/Deployment strategy, or VM fleet headroom.
5. Deploy candidate according to prioritized scope.
6. Monitor health, security signals, and patch coverage.
7. Halt batching if gates fail; never automatically roll back to a vulnerable version.

### Phase D — Verify and Close

1. Confirm fixed version/digest across all targets.
2. Confirm no workers, jobs, or regions still run the old version.
3. Inspect scanners, SBOMs, and security detections.
4. Verify business SLIs and data integrity.
5. Remove compensating controls only after coverage and owner approval are met.
6. Document exceptions, residual risks, and remaining deadlines.
7. Retain audit evidence and conduct the emergency-change post-use review.

## 21. Hands-On Exercise: Releasing a Patch for a Vulnerable Library

### Objectives

- Triage a simulated advisory.
- Locate artifacts and workloads carrying the vulnerable dependency.
- Apply a temporary mitigation.
- Build a patched artifact with digest/SBOM.
- Run minimum security/quality gates.
- Roll out via Rolling or Canary.
- Verify patch coverage and make rollback/forward decisions.

### Lab Prerequisites

- Test `checkout` repository.
- Sandbox container registry.
- Dedicated Kubernetes namespace or simulated VM fleet.
- SBOM and image/package scanners.
- Per-version metrics dashboard.
- Sandbox test database/queue.
- Simulated advisory specifying a clear fixed version.
- Never run exploits on production or use real secrets.

### Exercise A — Triage and Inventory

1. Receive a simulated advisory for a runtime library.
2. Identify the affected package/version and fixed version.
3. Locate the package in lockfiles and SBOMs.
4. Map running image digests to Deployments/VMs/functions.
5. Record exposure, owner, region, and criticality.
6. Classify as emergency or expedited release with rationale.

### Exercise B — Containment

1. Identify affected endpoints/code paths.
2. Create a WAF/network/feature flag mitigation in the lab.
3. Run smoke tests to check for false positives.
4. Record owner, timestamp, and mitigation expiry.
5. Confirm attack surface/traffic drops as expected.

### Exercise C — Build and Test Patch

1. Update the dependency to the fixed version.
2. Rebuild the image from a trusted base image.
3. Generate an SBOM and record the digest.
4. Verify signatures/provenance per lab capabilities.
5. Run scanners and targeted regression tests.
6. Run integration/smoke tests.
7. Save test reports and the release manifest.

### Exercise D — Rollout

1. Deploy the candidate without live traffic or in a small initial batch.
2. Verify readiness and fixed version.
3. Advance batches/traffic per gates.
4. Monitor errors, latency, restarts, resources, and security signals.
5. Simulate a regression to trigger stop conditions.
6. Because the old version remains vulnerable, practice a forward fix/containment instead of blind rollback.
7. Verify every target in scope.

### Exercise E — Close

1. Reconcile the initial inventory against the patched inventory.
2. Search for instances/images/functions still running the old version.
3. Verify workers, cron jobs, standby regions, and autoscaling templates are updated.
4. Remove mitigations per approval once coverage is sufficient.
5. Measure elapsed time from advisory to verified patch.
6. Preserve change records, evidence, and lessons learned.

### Lab Log

| Milestone | Evidence | Status | Decision |
| --- | --- | --- | --- |
| Triage | Advisory, exposure, affected assets | Scoped | Emergency/expedited |
| Containment | WAF/network/flag controls | Verified | Reduce exposure |
| Build | Commit, digest, SBOM, provenance | Verified | Candidate ready |
| Test | Regression, scan, compatibility | `PASS`/known gap | Approve or hold |
| Rollout | Batches, target version, health | Stable/failed | Continue/stop |
| Coverage | Patched/pending/exceptions | Measured | Close or continue |
| Mitigation | Owner, expiry, removal evidence | Active/removed | Review |
| Close | Audit, SLIs, security evidence | Complete | Post-use review |

Do not mark `PASS` without running the test. Record sample sizes, target counts, versions, digests, timestamps, and exceptions explicitly.

## 22. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Relying solely on CVSS | Misses real-world exposure and active exploits | Combine exploitability, reachability, and asset criticality |
| Patching only the source repository | Running images/runtimes still carry the old package | Inventory via SBOMs and artifact digests |
| Pulling patches from unverified sources | Supply-chain compromise | Verify vendor sources, checksums/signatures, and provenance |
| Skipping all tests due to urgency | Patch causes outage or fails to fix the flaw | Maintain minimum gates and targeted regressions |
| Slow Canary during active exploitation | Most of the fleet stays exposed | Containment plus risk-based batching and deadlines |
| Expanding batches too fast on risky patches | Large blast radius | Pick strategy by impact and recoverability |
| Rolling back to a vulnerable version | Re-introduces the vulnerability | Forward fix or mitigation/containment |
| Checking only Deployment rollout complete | Other workers/VMs/regions stay vulnerable | Inventory-wide patch coverage checks |
| Forgetting autoscaling templates/base images | New instances launch with the old version | Update images/templates and caches |
| Removing WAF rules too early | Exposure returns before full patch coverage | Remove only with verified coverage and approval |
| Incomplete reboots | Old kernel remains active | Track pending reboots and active kernels |
| Failing to rotate exposed credentials | Attackers retain access via old secrets | Revoke/rotate and verify consumers |
| Omitting audit records | Cannot prove who decided or which version ran | Maintain emergency change records and immutable evidence |
| Unexpiring exceptions | Temporary risk lingers indefinitely | Assign owner, deadline, and review |
| Closing incidents by deploy count | Unclear which assets are actually patched | Verify the fixed version on every target |

## 23. Knowledge Check

1. When is an emergency patch needed rather than waiting for the normal release cycle?
2. Why is CVSS alone insufficient to determine urgency?
3. What information is needed to determine blast radius?
4. What role do compensating controls play, and what exit conditions do they require?
5. Why do emergency changes still require approvals and audits?
6. Which quality gates should never be bypassed?
7. Why verify signatures, digests, and SBOMs of patch artifacts?
8. When is Rolling Update preferable to Canary?
9. Why can a small, slow Canary be unsuitable during active exploitation?
10. How do PDBs and Deployment `maxUnavailable` differ when patching on Kubernetes?
11. Why must you never blindly roll back to a vulnerable version?
12. When should you roll forward instead of rolling back?
13. Why does updating a package on disk not prove the running kernel is patched?
14. Which targets beyond primary API Pods/VMs must be checked?
15. When may temporary mitigations be removed and the emergency change closed?

**Reference Check Answers:** (1) High exploitability/exposure/impact where waiting increases risk; (2) CVSS ignores in-the-wild exploitation, reachability, and internal criticality; (3) SBOMs, digests, runtime inventory, regions, owners, workers, jobs, and standby pools; (4) reduce exposure while preparing patches, requiring owner/expiry/verification; (5) to establish accountability, scope, and auditable production decisions; (6) patch authenticity, artifact integrity, targeted tests, compatibility, rollout/rollback plans, and post-deploy verification; (7) ensures artifacts originate from trusted sources/builds and match tested binaries; (8) patches with low behavioral change across multi-replica workloads needing batched replacement; (9) keeps most of the fleet exposed to exploitation; (10) PDB guards against API evictions, whereas Deployment `maxUnavailable` governs rollout pace; (11) older versions can re-introduce the exact vulnerability; (12) when older versions are unsafe or data/config already moved forward; (13) kernels may require reboots or live-patch activation; (14) workers, cron jobs, sidecars, base images, autoscaling templates, and DR regions; (15) coverage verified, security signals clean, owner approves, and zero targets still need the control.

---

**Operational Principle:** emergency patching minimizes exposure duration through rapid triage, accurate inventory, trusted builds, and blast-radius-aware rollouts. Preserve gates proving artifacts and fixes are safe; set stop conditions and deadlines; verify the fixed version across the entire fleet. When the older version remains exploitable, recover via forward fixes or containment rather than returning the system to an unsafe state.
