# Reconciling Published Packages Against Actually Deployed Packages

In the **DEVSECOPS_PIPELINE_SECURITY** module, successfully publishing a package or container image does not prove production is running the exact published content. A tag can be moved, a registry mirror can return different content, a deployment manifest can reference the wrong version, an admission controller can mutate a workload, and a runtime can resolve a different image digest than the one verified by the pipeline.

To protect the release chain, you must connect three states: **the built and published artifact**, **the artifact requested for deployment**, and **the artifact actually installed or running**. Reconciliation must rely on immutable content identifiers—typically digests—alongside signature evidence, provenance, release records, and deployment/runtime records. Package names, versions, or tags help locate artifacts; they cannot prove the exact bytes running.

The goal of this lesson is to build end-to-end verification from registry to runtime, detect discrepancies before and after deployment, and retain evidence for investigation and auditing.

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish among published packages, requested deployment packages, and actually installed/running packages.
- Link release records, digests, signatures, provenance, and deployment records.
- Verify artifacts after downloading from registries, mirrors, or caches.
- Reconcile image digests in manifests against images resolved and executed by the runtime.
- Handle differences between OCI index digests and platform-specific manifest digests.
- Detect drift caused by mutable tags, manifest mutations, sidecar injection, stale rollouts, or out-of-band changes.
- Design admission policies, runtime inventories, reconciliation, and auditing.
- Respond when deployed artifacts mismatch published or approved artifacts.

## 1. The Three States to Reconcile

A deployment chain comprises at least three distinct states. Checking only one state leaves organizations blind to artifacts replaced between steps.

| State | Meaning | Typical Evidence |
|---|---|---|
| Published artifact | Content built, signed, verified, and placed in a registry/release store | Package/version, registry, digest, signatures, provenance, SBOM, scan results, and approval records. |
| Deployment intent | Content requested by the pipeline or operators for deployment to the target environment | Deployment manifests, Helm releases, GitOps commits, release requests, image references, and expected digests. |
| Deployed artifact | Content actually pulled, installed, and executed by nodes/runtimes | Runtime image IDs/digests, package inventories, file hashes, pod/container identities, deployment revisions, and observation timestamps. |

These states must link together cleanly. For instance, the release record approves image digest A; deployment intent requests digest A; runtime evidence confirms workloads run the digest corresponding to A. If any step records only the `stable` tag, you cannot conclude contents match without resolving and verifying digests at each point.

### Why Are Names and Versions Insufficient?

A name like `service-api:3.1.0` can exist across multiple registries, namespaces, or environments. Tags can move; package versions can be overwritten if registries allow it; URLs can serve different bytes over time. Two artifacts sharing a name/version but differing in digest are distinct content.

Therefore, every approval and deployment decision must reference a specific artifact digest. Names and versions remain stored for readability, while digests serve as the content reconciliation key.

## 2. Establishing a Source of Truth for Releases

Before reconciling runtime state, you need a trustworthy release record. This record is created after build and verification, stored in a system with controlled write access, and bound to the artifact digest.

A release record should contain:

- Artifact name, package type, version, and registry/repository.
- Digest of the published artifact; for OCI images, explicitly record the image index and/or platform manifest digests.
- Source repository, commit SHA, and release/tag reference.
- Builder identity, workflow/run ID, and build timestamp.
- Provenance/attestations and signer verification outcomes.
- SBOM, vulnerability/license scans, and policy version.
- Approval identity, timestamp, and permitted environments.
- Artifact status: approved, deprecated, quarantined, revoked, or blocked.
- Deployment constraints such as platform, architecture, or compatible configuration.

Never use a release table that can be arbitrarily edited without auditing. Whenever a digest, approval status, or release metadata changes, record actor, timestamp, old/new values, and reason. Release records must be protected independently from build runners.

### Binding Artifacts to Evidence

Signatures, provenance, SBOMs, and scan results must reference the exact subject digest. A scan report naming only a package or tag does not prove it applies to current bytes. If an artifact is transformed post-scan, compute the new digest and run appropriate checks on the destination content.

## 3. Reconciling Immediately After Publish

Publishing can suffer partial uploads, registry proxy issues, replication delays, or wrong target repositories. After uploading, the pipeline should read the artifact back from the target registry and verify the digest rather than trusting only the push command's exit code.

Procedure:

1. Compute the digest of the local artifact that passed security gates.
2. Publish the artifact to the staging/release repository using scoped credentials.
3. Resolve the reference at the target registry and retrieve the returned digest.
4. Download or read back content from the registry by digest.
5. Compare source and target digests when the operation does not alter bytes.
6. Verify signatures, provenance, SBOM, and approval references remain accessible.
7. Write a publish record with registry, digest, identity, and run ID.
8. Mark publishing complete only when both digest and evidence satisfy policy.

If the registry performs manifest/media-type conversion or repackaging, digests may differ. Never dismiss this as a harmless mismatch or skip it automatically; explicitly document the transformation, source/target digests, executing tool, and fresh evidence for the stored content. Security gates must apply to the exact digest consumers will pull.

### Checking Package File Digests

For archives or binaries, compute hashes before and after fetching from the registry:

```bash
sha256sum dist/service-api.tar.gz
sha256sum downloaded/service-api.tar.gz
```

Both values must match if the registry stores raw bytes. If they differ, halt promotion and investigate. Never update the reference digest to match the downloaded file simply to let the pipeline continue.

## 4. Deploying with Approved Digests

Deployment manifests should use immutable digests rather than tags alone. This pins the exact content schedulers or runtimes must pull.

OCI image example:

```text
registry.example.internal/team/service-api:3.1.0
registry.example.internal/team/service-api@sha256:<APPROVED_DIGEST>
```

Tags may remain in release metadata, while workloads reference digests. If a deployment tool accepts tags only, the pipeline must resolve the tag to a digest beforehand, record the digest in the deployment record, and re-verify once the environment receives the configuration.

### GitOps and Manifest Generation

In GitOps, the commit in the configuration repository represents deployment intent. Record the configuration commit SHA, declared image digests, and controller/renderer versions. When Helm, Kustomize, or templating tools generate final manifests, store or query rendered outputs to identify actual image references.

Do not review only input values files or templates. A chart can render multiple workloads, init containers, or sidecars; environment overlays can swap images; mutating admission webhooks can add or modify containers. Reconciliation must inspect the final configuration accepted by the API server and runtime state.

## 5. Verifying Artifacts at Admission and Before Execution

Admission control provides a policy enforcement point immediately before a workload is admitted. This layer is critical because not all deployments necessarily flow through the same CI/CD pipeline.

Policies may require:

- Images originate from allowed registries/repositories.
- Image references use digests or are resolved and pinned to digests.
- Signatures are valid and signer identities are on the allowlist.
- Provenance subjects match the digest; source repository, commit, and builder comply with policy.
- Artifacts hold valid approvals for the target service/environment.
- SBOM/scan evidence binds to the same digest and meets security thresholds.
- Artifacts are not revoked, quarantined, or blocked.
- Init containers, sidecars, ephemeral containers, and newly added containers all obey the same policy.
- If the verifier or policy service is unavailable, apply fail-closed handling for sensitive workloads.

Admission policies must be protected independently. Only authorized personnel may alter policies or disable webhooks; all allow/deny decisions and exceptions must be audited. A policy inspecting only main images while ignoring init containers or sidecars leaves a path to inject unverified code into pods.

### Admission Does Not Prove Runtime Remains Unchanged

Admission checks configuration when a workload is admitted. Afterward, nodes may pull images, restart containers, controllers may create new revisions, or administrative actions may alter workloads. Therefore, add continuous runtime verification and reconciliation.

## 6. Reconciling Actual Images in Kubernetes

In Kubernetes, `spec.containers[].image` expresses the image reference in the PodSpec. The runtime-reported `status.containerStatuses[].imageID` can provide the resolved image identifier. Use runtime and registry data for accurate verification; `imageID` representation can vary by container runtime and platform version.

Fields to collect:

- Namespace, workload, Pod UID, and node.
- Container name, container type (regular/init/ephemeral), and image reference in spec.
- Runtime-reported image ID/digest.
- Container ID, restart count, and start timestamp.
- ReplicaSet/StatefulSet/DaemonSet revision or owner reference.
- Node OS, architecture, and runtime version.
- Corresponding deployment manifest/config commit and release record.

Example viewing image references and image IDs:

```bash
kubectl get pods -n production \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .spec.containers[*]}{"  spec: "}{.name}{"="}{.image}{"\n"}{end}{range .status.containerStatuses[*]}{"  runtime: "}{.name}{"="}{.imageID}{"\n"}{end}{end}'
```

This is an initial observation command. Extend inspection to cover `initContainers`, `ephemeralContainers`, unready pod states, and their corresponding container statuses. Not every runtime formats `imageID` identically to registry references; verify semantics for your runtime and reconcile against registry manifests/digests.

### Reading Structured Pod Data

```bash
kubectl get pod <POD_NAME> -n production -o json
```

In the output, compare `spec.containers[].image` with `status.containerStatuses[].imageID`. Also inspect `spec.initContainers`, `status.initContainerStatuses`, and containers added operationally. Record Pod UID and observation timestamp to avoid mistaking an old replaced pod for a current one.

Do not inspect only a single representative pod. A Deployment may span multiple replicas across nodes or be mid-rollout; reconcile every pod belonging to revisions serving traffic.

## 7. OCI Indexes and Architecture-Specific Digests

A multi-architecture image can use an OCI index/manifest list containing multiple child manifests, such as `linux/amd64` and `linux/arm64`. Deployment references may point to the index digest, while the runtime on each node selects the manifest matching its architecture.

During reconciliation, record:

- Index digest approved by the release record.
- Node platform/architecture.
- Platform-matching manifest digest.
- Digest/layers actually consumed by the runtime per platform mechanics.
- Whether signatures, provenance, SBOM, and scan evidence apply to the index or child manifests.

If policy verifies only the index digest, ensure the index and child manifests are linked and protected via your registry/signature mechanics. If policy verifies individual manifests, verify the manifest matching the node. Never compare a platform-specific digest against an index digest and conclude replacement solely because the two values differ; they are distinct OCI identifier layers.

## 8. Reconciling Packages Installed on Virtual Machines or Servers

Not all artifacts run in containers. On VMs or servers, package managers may install packages by name/version, or deployment agents may drop binaries onto the filesystem. Collect evidence from target hosts to determine actual contents.

For OS packages, record:

- Package name, version, architecture, and repository source.
- Package manager transaction ID and installation timestamp.
- Checksums/signatures or package digests if available.
- Post-install package state and upgrade/downgrade history.
- Host identity, OS image/version, and deployment run ID.

For directly deployed binaries or archives, record:

- Installation path and file identity.
- SHA-256 digest of the actual file on the host.
- Corresponding release digest and signatures/provenance.
- Owner, permissions, file modification time, and needed package/build metadata.
- Which process/service is running which file, executable path, and process start time.

Linux example:

```bash
sha256sum /opt/service/bin/service-api
stat /opt/service/bin/service-api
```

File hashes establish bytes at inspection time; `stat` provides file metadata. Collect these via trusted agents or management mechanisms and ship results to an independent audit system. Never let the application process self-report its own digest as sole proof.

When using package managers, verify configured repositories and signature policies; a version string alone does not prove package bytes match an approved release.

## 9. Reconciling Packages Across Other Platforms

Digest and runtime evidence principles apply across diverse workload types:

| Deployment Type | Actual Evidence to Collect | Key Considerations |
|---|---|---|
| OCI/Kubernetes | Pod spec, runtime image ID, node platform, container ID | Check all containers, revisions, and runtime resolution. |
| VM/server packages | Package inventory, repository, version, package signature/digest | Reconcile installation transactions and package bytes. |
| Binary/file releases | On-host file hashes, executable paths, process metadata | Files can be altered post-deploy; inspect periodically. |
| Helm releases | Chart version/digest, rendered manifests, release revisions | Charts can render different images based on values or templates. |
| Serverless/functions | Function package/version, deployed code digest or revision ID | Aliases can shift versions; inspect resolved versions receiving traffic. |
| Mobile/desktop distribution | Package hash, signing identity, store release/build ID | Store processing or platform packaging may create new artifacts; specify which digest layer is reconciled. |
| Static sites/CDNs | Release manifest, file digests, object versions, CDN cache identities | Caches or edge nodes may serve stale or altered copies. |

For serverless services, an alias like `prod` can point to a different function version; record resolved versions and traffic routing. For static sites, check manifest/file digests at origins and required edge/cache locations. For mobile apps, distinguish pipeline-signed packages from store-distributed packages if stores re-process them.

## 10. Reconciling Deployment Configuration Separately from Artifacts

Artifact bytes and runtime configuration are distinct entities. The exact same image digest behaves differently depending on environment variables, secret references, mounted configs, feature flags, commands/args, resource limits, or network policies.

Deployment records should separately capture:

- Artifact digest and release record.
- Deployment manifest/config commit.
- Rendered Helm values or Kustomize overlays.
- Non-sensitive environment variables and secret references/versions, without logging secret values.
- Commands, args, volumes, mounts, service accounts, and security contexts.
- Feature flag/config versions and external configuration references.
- Relevant admission mutations or policy decisions.
- Environment, namespace, cluster/account, and target identity.

Never conflate configuration checks with proving the package itself was verified. If the artifact digest is right while production configuration was altered without authorization, that is configuration drift requiring separate detection. Conversely, valid configuration cannot compensate for a wrong image/package digest.

## 11. Sidecars, Init Containers, and Platform Mutations

A workload can run multiple components beyond the main container. Init containers can fetch data or modify volumes; sidecars can proxy traffic or collect logs; mutating webhooks can inject agents, volumes, or alter image references.

Reconciliation must include:

- All regular containers in PodSpec.
- Init containers and their image digests.
- Ephemeral containers added for debugging.
- Sidecars injected automatically by service meshes or security agents.
- Images added by operators/controllers.
- Volume init/download jobs or init scripts placing binaries into shared volumes.
- Admission mutations and policy outcomes.

Every component needs an owner, purpose, origin, digest, signature/provenance, and appropriate approval. Never allow an automatically injected sidecar to bypass policy merely because it was absent from the initial source manifest.

When comparing desired state against actual state, know which fields may be altered by admission or controllers. Maintain a versioned, audited mutation allowlist; out-of-policy mutations must alert or be rejected.

## 12. What Should a Deployment Record Link?

A well-designed deployment record ties the release artifact to the actual target. Records can be created by deployment controllers or CD systems and enriched with runtime observations.

Recommended fields:

- Deployment ID, run ID, request ID, and start/end timestamps.
- Artifact name/version, registry, and requested digest.
- Post-pull/runtime-resolved digest, platform, and architecture.
- Release record, approval, signature, and provenance references.
- Source commit, builder identity, and workflow run.
- Deployment manifest/config commit and rendered configuration digest.
- Environment, cluster/account, namespace, service, workload revision, and target identity.
- Actor/initiator, approver, and deployment identity.
- Admission decision, policy version, and mutation records.
- Pod/VM/function instance IDs, node/host identities, and runtime states.
- Rollout outcomes, health checks, traffic shifts, and rollbacks if any.
- Post-deploy reconciliation results and any mismatches.

Never store raw secrets or tokens in deployment records. For credentials, store required roles/references/versions. Data must be protected against alteration or deletion by deployed workloads and shipped to an independent audit store.

## 13. End-to-End Reconciliation Flow from Publish to Runtime

A standard workflow can be structured into sequential verification gates:

1. **Build:** create artifact, compute digest, generate SBOM/provenance and signatures.
2. **Publish:** upload to registry; read back destination digest and verify evidence.
3. **Approve:** record decision bound to digest, policy version, and environment.
4. **Promote:** advance the same artifact; verify digest at destination repository.
5. **Deploy intent:** render manifests and verify image/package references match approved digests.
6. **Admission:** verify registry, digest, signature, provenance, approval, and revocation status.
7. **Runtime pull:** collect the actual digest resolved by nodes/runtimes.
8. **Post-deploy verify:** compare runtime evidence against release/deployment records across all replicas.
9. **Reconcile:** periodically detect new pods/hosts/functions, out-of-band changes, and drift.
10. **Audit:** retain end-to-end evidence keyed by digest, deployment ID, and target.

If any mandatory step cannot be verified, mark status as `unverifiable` and halt promotion/deployment per policy. Never treat registry or verifier connectivity errors as a PASS.

## 14. Example Kubernetes Digest-Based Deployment Flow

The example below illustrates a manifest declaring an approved digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-api
  template:
    metadata:
      labels:
        app: service-api
    spec:
      containers:
        - name: service-api
          image: registry.example.internal/team/service-api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
```

`<APPROVED_DIGEST>` is a placeholder that must be replaced with the digest from the verified release record. The pipeline should inspect rendered manifests to ensure no overlay alters the image. Admission policy further verifies signatures/provenance and approvals. After rollout, the system collects PodSpecs and runtime image IDs from all replicas for reconciliation.

### Reading Rollout Status

```bash
kubectl rollout status deployment/service-api -n production
kubectl get rs -n production -l app=service-api -o wide
kubectl get pods -n production -l app=service-api -o wide
```

These commands inspect rollout progress and workload pods. They do not prove the runtime digest is correct; collect PodSpecs, `imageID`, node platforms, and reconcile against release records. Ensure selectors match only the intended workload and cover all traffic-serving replicas.

## 15. Verifying Actual Packages After Deployment

After rollout, do not stop at "Deployment available" status. Inspect actual deployed content.

### For Containers

- Collect image references in PodSpecs.
- Collect image IDs/runtime digests from each container status.
- Identify node architectures and corresponding platform-specific digests.
- Reconcile against approved index/manifest digests.
- Inspect init containers, sidecars, and ephemeral containers.
- Confirm pods belong to the intended workload revision and are serving traffic.

### For VMs/Servers

- Collect package inventories or file hashes from hosts.
- Reconcile versions/digests against downloaded packages and release records.
- Check which executable paths running processes use.
- Check whether files were altered post-installation.
- Record host identities and deployment transactions.

### For Serverless/Functions

- Retrieve the exact version/revision resolved by aliases or traffic routing.
- Reconcile package digests or code hashes against release records.
- Inspect traffic split ratios across versions during canary/blue-green rollouts.
- Record runtime configurations and deployment identities.

### For Static Content

- Reconcile release manifests and file digests at origins.
- Check object versions and cache invalidations.
- Sample from regional CDN edges as needed to detect stale or altered content.
- Record cache keys, deployment revisions, and verification timestamps.

## 16. Detecting Post-Deployment Drift

A deployment can be valid at rollout time yet diverge later. Drift is any difference between approved state and actual live state.

Forms of drift:

- Tags move and controllers spin up new pods from a different digest.
- Operators edit image references directly inside clusters.
- New replicas spin up from stale templates or different image caches.
- Unapproved sidecars/init containers are added.
- Binaries on VMs are altered post-installation.
- Serverless aliases shift to different revisions.
- Static files in object storage or CDNs are modified.
- Admission webhooks or operators alter workloads outside policy.
- Deployment configs/secret references/feature flags change, altering runtime behavior relative to approved releases.

### Continuous Reconciliation

Periodically compare:

1. Approved release records.
2. Desired state in GitOps/deployment systems.
3. State accepted by the API server or control plane.
4. Actual runtime inventory.

Classify every discrepancy: approved authorized change, policy-allowed mutation, transient rollout state, or unauthorized drift. Never ignore discrepancies simply because the service reports healthy.

For sensitive workloads, re-verify digests on container restarts, node replacements, or new replica creation—not solely at initial deployment. For VMs/servers, run inventory agents or file integrity monitoring on appropriate schedules.

## 17. TOCTOU and Race Conditions During Deployment

TOCTOU occurs when the pipeline verifies one digest while the deployment controller later resolves a different tag or alias. Race conditions can also arise if tags are updated while concurrent promotion/deploy jobs execute.

Countermeasures:

- Resolve tags to digests once at intake.
- Pass immutable digests through scanning, approval, promotion, and deployment.
- Feed release records directly as inputs to deployment controllers.
- Verify destination digests after replication and after pulling.
- Never let deployment jobs resolve `latest`, `stable`, or mutable version tags.
- Use locks/concurrency controls when promoting the same release if required by the platform.
- Invalidate approvals if digests, signers, provenance, or policy-relevant metadata change.
- Check revocation status immediately prior to deployment and at admission where possible.

Never use release names alone as synchronization locks. Two jobs can process the same version while referencing different digests; lock or compare on digests and release IDs.

## 18. Controlling Rollouts, Canaries, and Rollbacks

Canary and blue/green deployments can run multiple versions simultaneously. When doing so, know which digests serve what share of traffic and whether each is approved for that rollout phase.

Deployment records should capture:

- Old and new digests.
- Corresponding revisions/replica sets/function versions.
- Traffic percentages per digest/version.
- Traffic-shift timestamps and health check results.
- Approvals for canary start, rollout expansion, and release completion.
- Digests used during rollbacks.

Rollbacks must use previously verified, still-authorized artifacts. Never pull an old tag if that tag may have moved. If an old artifact was revoked due to compromise or critical vulnerabilities, never roll back blindly; pick another safe version and execute an approved incident/release decision.

## 19. Responding When Deployed Packages Mismatch Published Packages

If an actual digest differs from the approved digest, treat it as an integrity incident until explained. Never merely edit manifests to hide mismatches.

1. **Prevent rollout expansion:** halt rollouts, promotions, or new replica creation from suspect references.
2. **Capture discrepancies:** record published digest, approved digest, deployment intent digest, and runtime digest.
3. **Preserve evidence:** retain release records, rendered manifests/outputs, admission logs, registry audits, runtime statuses, and deployment IDs.
4. **Quarantine:** block further pulls of suspect artifacts; quarantine tags/packages if needed while preserving digests and investigative evidence.
5. **Assess scope:** locate all workloads, hosts, regions, replicas, and releases using that digest.
6. **Inspect origin:** verify registries, mirrors, caches, signers, provenance, and publisher permissions.
7. **Evaluate impact:** determine whether the artifact contains unapproved code, exposed secrets, or altered configurations.
8. **Revoke access:** rotate/revoke tokens or identities that may have been abused.
9. **Recover:** deploy verified digests via a new release or roll back to a tested safe digest.
10. **Remediate root cause:** fix registry ACLs, admission policies, pipeline references, runtime reconciliation, or audit gaps.

If a mismatch stems solely from how the runtime represents index versus platform-specific digests, prove the relationship between both digests via OCI metadata and platform details. Never use this explanation to wave away a digest that cannot be traced to an approved artifact.

## 20. Testing End-to-End Reconciliation

Tests should use test artifacts and registries—never intentionally replace production releases.

| Scenario | Expected Outcome |
|---|---|
| Tag changes digest after scan | Deploy still uses locked digest or rejects when reference mismatches. |
| Registry returns different bytes after publish | Digest mismatch fails publish/promotion. |
| Mirror returns different image from upstream | Verification fails; artifact quarantined. |
| Deployment manifest uses mutable tag | Policy rejects or pipeline resolves and locks digest prior to deploy. |
| Runtime image ID differs from release digest | Reconciliation alerts/blocks rollout; analyzes index/child manifests before concluding. |
| Unapproved sidecar injected | Admission rejects or requires audited policy exception. |
| Old replicas remain running mid-rollout | Accurately reports digests/revisions and traffic; does not mark complete prematurely. |
| VM binary altered post-installation | File integrity check detects hash mismatch against release record. |
| Serverless alias points to unapproved version | Deployment policy detects mismatched actual revision. |
| Artifact revoked post-deployment | Blocks new deployments, alerts on running workloads, and triggers evaluation workflow. |
| Admission service unavailable | Applies fail-closed policy; does not silently skip mandatory checks. |
| Rollback references a moved old tag | Process mandates verified rollback digest. |

Tests should verify both allow/deny decisions and audit events. For every mismatch, log expected digest, observed digest, timestamp, data source, and corrective action.

## 21. Reconciliation Metrics and Reporting

These metrics evaluate control coverage from registry to runtime:

- Percentage of deployments using immutable digests rather than mutable tags.
- Percentage of artifacts with verified release records, signatures, and provenance.
- Percentage of publishes performing read-back digest checks from destination registries.
- Percentage of workloads with collected runtime image/package digests.
- Count of mismatches across published digest, deployment intent, and runtime digest.
- Count of workloads running unapproved container/sidecar/init images.
- Time from drift detection to quarantine/remediation.
- Count of deployments missing complete deployment records or approvers.
- Count of registry overwrites, retags, deletes, or replication mismatches.
- Percentage of rollouts/rollbacks with recorded digests and revisions.

Never treat a zero-mismatch rate as the sole goal if runtime evidence collection is incomplete. A report lacking data does not prove zero drift. Track coverage, freshness, and provenance of observational data.

## 22. Release and Runtime Reconciliation Record Template

```markdown
## Artifact deployment reconciliation

- Service / environment:
- Release ID:
- Artifact name / version:
- Registry / repository:
- Published digest:
- Approval reference / policy version:
- Signature / provenance verification:
- Source commit / builder identity:
- Deployment ID / config commit:
- Desired artifact digest:
- Admission decision / mutation record:
- Runtime target IDs (pods, hosts, functions):
- Observed runtime digest or package hash:
- Platform / architecture:
- Replica and traffic coverage:
- Match status: match / mismatch / unverifiable
- Evidence references and observation time:
- Exceptions / owner / expiry:
- Remediation or rollback decision:
```

Never place secret values or tokens into this record. If runtime digests have not been collected, mark status `unverifiable` and specify which data sources are missing; never record `match` based on version labels.

## 23. Reconciling Published vs. Actually Deployed Packages Checklist

- [ ] Release records establish artifact name/version, registry, and immutable digest.
- [ ] Signatures, provenance, SBOMs, and scan results reference the exact subject digest.
- [ ] After publishing, pipelines read back artifacts from destination registries and verify digests.
- [ ] Promotions pass approved digests; post-replication/copy checks verify digests and evidence at destinations.
- [ ] Deployment intent uses digests rather than mutable tags or aliases alone.
- [ ] Rendered manifests/configs are inspected; image references are not unintentionally altered by overlays or templates.
- [ ] Admission policies verify registry, digest, signer, provenance, approval, and revocation status.
- [ ] Policies cover regular, init, sidecar, and ephemeral containers as well as injected artifacts.
- [ ] Runtime evidence is collected from every relevant replica/node/host/function.
- [ ] OCI index digests are properly reconciled against platform-specific manifest/runtime digests.
- [ ] Packages on VMs/servers are verified by version, origin, package signature, or file hash.
- [ ] Deployment records link release, digest, config commit, approver, target, and runtime identity.
- [ ] Periodic reconciliation detects tag movement, image drift, file modification, and alias changes.
- [ ] Rollouts/canaries/rollbacks log digests, revisions, and traffic distributions.
- [ ] Mismatches or `unverifiable` states halt promotion/deployment per policy.
- [ ] Independent audits store publish, approval, promotion, admission, pull, runtime observation, and remediation records.
- [ ] Tests cover tag replacement, registry mismatches, runtime drift, unauthorized sidecars, and revoked artifacts.

If an item is unmet, document the service/environment, artifact digest, target, missing or mismatched evidence source, owner, and remediation deadline. Prioritize mismatches in production, high-privilege artifacts, and deployment paths capable of bypassing admission or release approvals.

## Conclusion

Reconciling published packages against actually deployed packages requires connecting release records, deployment intent, and runtime evidence via immutable digests. Verify artifacts after publishing and promotion, use digests in manifests, enforce admission policies, collect image/package identities from runtimes, and run periodic reconciliation to catch drift. For multi-architecture OCI images, distinguish index digests from platform manifest digests; for VMs, serverless, or static content, collect corresponding actual package hashes/revisions. Whenever mismatches or missing evidence occur, halt promotion/deployment per policy, preserve audit trails, and investigate before restoring. This discipline proves environments execute the exact content tested and approved throughout the CI/CD pipeline.
