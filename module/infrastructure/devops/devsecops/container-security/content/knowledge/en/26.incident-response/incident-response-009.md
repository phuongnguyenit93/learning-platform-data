# Replacing Workloads or Nodes from a Verified Source

> **Chapter:** Incident Response  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** A container image that has been vulnerability-scanned, issued an SBOM, signed, and pushed to a registry can still be exploited at runtime. When signs of compromise are detected on a Pod, container runtime, or node, the critical question is not just **“how do we get the service running again?”** but also **“can we trust the recovery source, identities, and newly replaced infrastructure?”**. This lesson walks through designing a workload or node replacement workflow based on verified sources, with evidence preservation, credential revocation, data safety checks, and post-recovery validation.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **containment**, eradication, recovery, revalidation, and post-incident review; understand why `kubectl delete pod` or restarting a container does not automatically remove the root cause of compromise.
2. Choose the replacement boundary: process/container, Pod, Deployment/Job, node pool, cluster, or cloud account based on **threat model and evidence**.
3. Define a **known-good workload source** using Git release/commit, build provenance, OCI image digest, signatures/attestations, SBOM, vulnerability policy, and approved deployment configuration.
4. Explain how to validate node sources: base image/AMI/golden image, image builder and build attestations, kernel/CRI/kubelet/CNI/CSI, cloud launch template, node identity, and bootstrap chain.
5. Perform workload replacement in Kubernetes through controllers/GitOps with canary/rolling rollout, admission, readiness, and rollback **without reverting to a version identified as compromised**.
6. Plan safe node cordon/drain, quarantine, and destroy/reprovision, especially with PodDisruptionBudget, DaemonSet, local volumes, PVC/CSI, IAM, kubelet certificates, and split-brain risks.
7. Protect evidence and data, handle Secrets/tokens/KMS/service identities that may have been exposed; avoid placing new workloads back into the same compromised trust boundary.
8. Practice offline labs and `kind` sandbox labs to test manifest/digest integrity, rollout/recovery, node drain/scheduling, and a node rebuild decision table.
9. Build a runbook with owners, go/no-go criteria, positive/negative testing, completion evidence, post-incident monitoring, and a production checklist.

**Scope and safety:** Learners must not run destructive commands on production. All `kubectl apply`, `cordon`, `drain`, or `kind delete cluster` examples apply only to a **new, dedicated `kind` cluster created by the learner** after verifying its name/context. Suspected compromised nodes in production are handled via **runbooks approved and overseen by SRE/Security/Cloud**, not ad-hoc practice commands. Do not read ServiceAccount JWT/Secret values, do not mount runtime sockets/hostPath, do not use privileged Pods, and do not run container escape exploit code.

## 1. Service Recovery Is Not Trust Recovery

An incident can start from a dependency RCE, a swapped image, an exposed Kubernetes ServiceAccount token, a privileged Pod configuration, or a node OS/runtime compromise. Kubernetes can automatically create a new Pod when the old Pod dies; **self-healing** helps availability, but **does not** restore security trust if the new Pod still uses a flawed image, old config, or compromised credentials.

Three examples:

- **Image modified in the registry under a mutable tag:** `kubectl delete pod` creates a new Pod and may pull the exact swapped image. Digest, signer/provenance, and registry policy must be checked before replacement.
- **Copied ServiceAccount token:** A clean new Pod may still use the same identity/permissions; an exposed token/session may remain valid. Proper revocation/rotation and usage audit investigation are required.
- **Suspected root/kernel compromise on a node:** Replacing a Pod on the **same node** does not guarantee safety; the host can manipulate the runtime, volumes, logs, and new containers. The node must be quarantined/reprovisioned from a trusted source and broader scope assessed.

### 1.1. Response Phases

| Phase | Purpose | Example in Container Environments |
| --- | --- | --- |
| **Detect & triage** | Assess signals, impact, scope, and confidence | Unusual API audit, host LSM alert, image digest drift |
| **Containment** | Prevent continued harm while considering evidence | Block egress, revoke IAM, isolate node per incident plan |
| **Preservation** | Retain logs/evidence with provenance | Kubernetes audit, Pod spec/digest, host/CRI logs, cloud events |
| **Eradication** | Remove root cause and persistence | Remove suspicious artifacts/images from release path, patch CI/registry |
| **Recovery** | Rebuild workloads/nodes from sufficiently trusted sources | Pull exact signed digest, provision node from golden image |
| **Validation** | Prove controls and functionality are restored | Sig verification, PSA, readiness, egress, storage, SLO |
| **Lessons learned** | Prevent recurrence, reduce detection time | Add admission tests, IAM guardrails, rebuild drills |

Not every step is strictly linear: emergency containment may precede full collection because harm is ongoing. However, you must **record the rationale and forensic impact** when deciding to delete/drain immediately.

### 1.2. Trust Spectrum of Recovery Sources

A source is called **known-good** only with respect to **what has been verified**:

1. **Has identity**: artifacts/commits/images/node images are identified by immutable hash/digest, not just a tag or release name.
2. **Has provenance**: signer, builder identity, Git/release approval, attestation, and trust roots are verified from an independent source.
3. **Has permitted content**: SBOM, vulnerability/malware/config policies, dependencies, and release decisions fall within the approved window.
4. **Has a trusted environment**: registry, CI runners, signing keys, GitOps controller, and kubelet/CRI/node bootstrap do not belong to the same zone suspected of compromise.
5. **Has post-creation checks**: running the right image digest, Pod security, IAM, runtime handler, Node Ready/attestation if applicable, application behavior, and metrics meet requirements.

**A correct digest with a compromised builder is insufficient; a valid signature with a leaked signer is also insufficient.** Trustworthiness is a conclusion based on threat model, evidence, and compromise scope.

### 1.3. Source and Boundary Diagram

~~~mermaid
flowchart TB
  G["Source Git + reviewed commit"] --> B["Trusted build / SBOM / provenance"]
  B --> I["OCI image digest + signature"]
  I --> R["Registry / digest resolution"]
  R --> A["Admission + GitOps release policy"]
  A --> P["New Pod / workload identity"]
  N["Verified node image + bootstrap identity"] --> K["Kubelet / CRI / CNI / CSI"]
  K --> P
  S["Approved Secret / IAM / data access"] --> P
  P --> V["Health + security validation + audit"]
  V --> C{"Go / No-Go"}
~~~

Verifying only the image branch while ignoring the node/identity/storage branches can place a clean workload back into an untrusted environment. Conversely, a node rebuilt from the right source while the Pod pulls a mutable image tag still lacks **end-to-end recovery assurance**.

## 2. Choosing Replacement Scope Based on Suspicion Level

### 2.1. Initial Decision Matrix

| Scenario | Typical Evidence | What Usually Needs Replacement? | Additional Checks Needed |
| --- | --- | --- | --- |
| App logic bug after release | App traces, release diff, Pod Ready, no security IOC | Revert/fix **workload release** via pipeline | Image/config, DB migrations, SLO |
| Built image/dependency found to contain malware | Artifact scan, anomalous signed provenance, runtime behavior | Image/workloads using that digest; check registry/build | Signing key, CI runner, all nodes/tenants that ran it |
| Container RCE with no evidence of host escape | App exploit indicators, process/network evidence | Contain affected workload, deploy patched **known-good** release | Secrets, SA tokens, lateral movement, node trust |
| ServiceAccount/cloud credential exposed | API audit, external token use, log leakage | Revoke/rotate identity/session **and** workload if needed | RBAC/IAM, token TTL, consumers, stored copies |
| Container has hostPath/runtime socket and attacker used it | Host/runtime alerts, suspicious PodSpec, API audit | Workload, **suspected affected node**, credential scope | Host compromise, co-located Pods, data |
| Credible kubelet/CRI/kernel compromise | Host forensics, suspicious runtime behavior, node attestation failure | Quarantine, **reprovision node/pool** from trusted source | Node credentials, guest/host/kernel, control plane |
| Signing/CI/registry compromised | Compromised builder/key, forged signature, registry changes | Quarantine release pipeline; **do not use old source** | Root of trust, signer revocation, independent rebuild |
| Control plane / cluster-admin compromise | API audit, etcd/cluster credentials, admission bypass | May require **cluster/control-plane recovery** rather than just nodes | IAM, admission, etcd backups, multi-cluster scope |
| Cloud management account compromised | Cloud audit, IAM policy drift, unauthorized instances | Re-establish trust at **cloud account/project/org** | KMS/STS, image store, node provisioning, logs |

These are classification guidelines and **do not replace the incident commander**. Restoring from a version that “previously ran fine” is insufficient if that version contains an exploitable vulnerability or the signing/build source was compromised.

### 2.2. When Restarting a Pod Is Not Enough

Do not treat `kubectl rollout restart deployment` or `kubectl delete pod` as sufficient if:

- The image points to a mutable tag without a verified digest and provenance.
- A stateful volume contains modified data or malware persistence.
- IAM/ServiceAccount tokens, registry credentials, or DB credentials may have been exposed.
- Node kernel/CRI, kubelet, or host paths are suspected of compromise.
- Admission/GitOps controller mechanisms were altered, causing new Pods to no longer match policy.
- There is no evidence at an independent trust source distinguishing a “good” image from a “compromised” image.

### 2.3. Escalation by Trust Boundary

If only the application process was compromised, you may replace the Pod/Deployment and credentials on a verified node. If host root was compromised, you must treat **all workloads on the same node** and node IAM as affected. If an attacker gained cluster-admin or permission to modify admission/GitOps, **commands and status reported by that cluster API must also be verified from an external source**. If the cloud control plane was compromised, node images in the same account are not necessarily a trusted root.

## 3. Preserving Evidence Before Disturbing the Scene

### 3.1. Evidence Sources to Capture

| Source | Investigative Value | Limitations / Permissions |
| --- | --- | --- |
| Kubernetes API audit | Principal/verb/objectRef/status for Pod creation, RBAC, Secrets, exec | Available only when policy/backend is enabled; not a shell transcript |
| Pod spec/status | Pod UID, imageID/digest, SA, volumes, securityContext, Node, restarts | Live object may be deleted after Pod deletion |
| Controller/GitOps | Desired template, commit/release, diff, and actor | Repo/CI may be compromised; source must be verified |
| Registry/build | Image digest, manifests, signatures/attestations, SBOM, scan reports | A signature does not guarantee absence of malware |
| Kubelet/CRI/runtime | Pull, sandbox creation, shim, runtime process logs | Node compromise can make local logs untrustworthy |
| Host/kernel/LSM | OOM, file/process/device, seccomp/SELinux/AppArmor, auditd | Sensor coverage/guest/VM scope varies |
| Network/cloud flow | Egress, DNS, metadata access, cloud API events | NAT/time skew/collector loss |
| Storage/CSI | PVC/PV snapshots, mount info, access policy, DB/WAL logs | Snapshots may contain sensitive data and persistence |
| Node/cloud control | Instance launch, image ID, attestation, IAM, termination, SG changes | Provider/management-plane trust determines confidence |

### 3.2. Protecting Sensitive Metadata

An investigation **does not need to print Secret values** to prove that a Pod can reference a Secret; the PodSpec already describes volume/env refs. Do not `cat /var/run/secrets/kubernetes.io/serviceaccount/token`, do not export `kubectl config view --raw`, do not take env dumps containing credentials, and do not upload unredacted diagnostic bundles to public tickets.

An evidence record should include:

~~~text
Case ID: IR-TRAINING-009
Collection time UTC: ...
Source event-time range UTC: ...
Collector identity / approvals: ...
Cluster ID / namespace / Pod UID / Node / container ID: ...
Artifact: OCI digest / Git commit / node image ID / release manifest hash
Source system: Kubernetes audit / runtime / cloud / registry / CI
Collection query and filter (without raw credential): ...
Hash and storage location of evidence (per IR policy): ...
Known gaps: rotation, clock skew, missing audit, node integrity uncertainty
Chain of custody / retention / access owner: ...
~~~

**Live response vs. forensic snapshot:** Draining/deleting a Pod can destroy volatile memory, temporary files, the process tree, and some logs. If risk is ongoing, contain immediately; if possible, coordinate with the forensic owner to capture needed data **via trusted tools/channels** before destruction. Do not run ad-hoc privileged host-reading forensic commands in production just to practice labs.

### 3.3. Initial Read-Only Inventory Template

~~~bash
# Only use an authorized context/namespace; do not use real data in this lesson.
kubectl config current-context
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD"

kubectl get pod -n "$NS" "$POD" -o wide
kubectl get pod -n "$NS" "$POD" \
  -o jsonpath='{.metadata.uid}{" node="}{.spec.nodeName}{" imageID="}{.status.containerStatuses[*].imageID}{"\n"}'
kubectl describe pod -n "$NS" "$POD"
kubectl get events -n "$NS" --sort-by=.lastTimestamp
~~~

`imageID` is runtime-reported evidence for the actual container image, though its display format depends on CRI/provider; it must be cross-checked against registry digests/manifests and attestations per policy. Do not treat values reported by kubelet on a **node suspected of compromise** as a fully independent source.

## 4. Known-Good Workloads: Do Not Use Tags as a Safety Certificate

### 4.1. Why Tags Are Not Enough

An image `registry.example.invalid/team/api:stable` is a **movable name**; the `stable` tag can be repointed to another image, and `imagePullPolicy: Always` only controls resolution/pulling per policy without making the tag immutable. A rollback using an old tag does not guarantee restoring the exact bytes of the pre-incident image.

An OCI image reference using a digest:

~~~text
registry.example.invalid/team/api@sha256:<64_HEX_CHARS_OF_APPROVED_DIGEST>
~~~

That is a **placeholder pattern**, not a pullable digest. A digest identifies artifact content at the referenced location per OCI/registry mechanics; for multi-platform images, distinguish between the **image index digest** and the **platform-specific manifest digest**. Both are meaningful, and the workflow must know which digest type is signed/verified/deployed. A digest **does not** by itself prove who built the image or that it is malware-free.

### 4.2. Evidence Matrix for a Release

| Evidence | Question Answered | Does Not Guarantee |
| --- | --- | --- |
| Reviewed Git commit/PR | Which source/config was approved? | That the builder actually used that source if CI is compromised |
| CI build provenance/attestation | Which builder identity, source ref, and workflow/materials? | That the builder/key was not compromised |
| OCI digest | Is the deployed artifact specifically pinned? | That the content itself is safe |
| Signature verification | Who signed the artifact and are trust root/identity valid? | That the image has no CVEs or that the signer wasn't stolen |
| SBOM | Is there an inventory of dependencies/components? | That the SBOM is 100% complete/accurate or malware-free |
| Vulnerability scan | Do known CVEs satisfy policy at scan time? | That there are no zero-days or runtime exploits |
| Registry permissions/immutability | Who can push/delete/retag? | That the artifact wasn't altered at runtime via another path |
| Admission policy | Does the Pod use an approved digest/security context/runtime? | That node/cluster/cloud IAM is sufficiently trusted |
| Runtime observation | What are the live Pod's imageID/digest and state? | That status reported from a compromised node is absolutely trustworthy |

### 4.3. Rules for Verifying Signatures and Provenance

Structural example for a system using keyless Cosign with an organization-approved OIDC identity:

~~~bash
# ILLUSTRATIVE ONLY; do not run with placeholders.
IMAGE='registry.example.invalid/team/api@sha256:<APPROVED_DIGEST>'
CERT_IDENTITY='https://github.com/example-org/example-repo/.github/workflows/release.yml@refs/heads/main'
CERT_ISSUER='https://token.actions.githubusercontent.com'

cosign verify \
  --certificate-identity="$CERT_IDENTITY" \
  --certificate-oidc-issuer="$CERT_ISSUER" \
  "$IMAGE"
~~~

This is **not** complete production verification: you need the appropriate Cosign version, trust roots/certificates/transparency-log policy, certificate identity/issuer matching the **real release workflow**, signer/key lifecycle, offline/air-gapped policy, registry support, and provenance attestation/SBOM verification per policy. Never simply check the exit code of a loosely constrained identity verification command and declare the artifact safe.

### 4.4. If the Release Source Is Suspected of Compromise

When a CI runner, Git repository, container registry, or signing key is suspected of compromise:

1. **Stop** all pipelines reusing the suspected compromised source/credential; freeze releases per the incident commander.
2. Record current image digests, signatures, and provenance as evidence; do not trust a recently retagged tag.
3. Verify trust roots and signers from an **independent** channel; rotate/revoke at-risk keys/tokens.
4. Identify which commits/build runners/artifacts were trustworthy before the compromise time, or rebuild from reviewed source on a clean builder.
5. Re-scan and verify signatures/attestations and pinned digests using verified pipelines/nodes.
6. Introduce new artifacts into the protected registry/release path only after the threat boundary has been restored.

**Do not reuse the same compromised signing key to re-sign an image and consider the trust loop closed.**

## 5. Known-Good Also Includes Deployment Spec and Policy

### 5.1. A Clean Image with a Misconfigured Pod Can Still Be Compromised

A verified image remains dangerous if the PodSpec enables `privileged: true`, mounts `hostPath`/container runtime sockets, runs with an over-privileged ServiceAccount, allows egress everywhere, or mounts unnecessary Secrets. Therefore, release recovery must cover:

- **Image:** Approved digest, verified signature/attestation, vulnerability/malware policy, and build source.
- **Pod template:** SecurityContext, seccomp/LSM, non-root, `allowPrivilegeEscalation: false`, dropped Linux capabilities, rootfs/volumes, `automountServiceAccountToken`.
- **Kubernetes identity:** ServiceAccount, RBAC, imagePullSecrets, cloud workload federation, and authorization boundaries.
- **Scheduling:** Node pool/RuntimeClass, Node labels/taints/tolerations, and host/device constraints.
- **Network:** NetworkPolicy/egress, ingress/mTLS, DNS, and cloud firewall.
- **Storage:** PVC/CSI/Secrets/ConfigMaps, data ownership, access modes, snapshots.
- **Supply chain:** GitOps desired state, protected branches, approvals, CI runners, signing authority, protected registry.
- **Admission:** PSA Restricted and supplemental allowlists for images/runtimes/volumes/identities, if the cluster provides them.

Do not consider restoring a Pod onto a node that can run containers sufficient if **admission security controls were disabled** during the incident.

### 5.2. Hardened Deployment Template as a Starting Point

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: approved-api
  namespace: app-secure
  annotations:
    security.example.invalid/release-ticket: "REL-APPROVED-001"
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: approved-api
  template:
    metadata:
      labels:
        app: approved-api
      annotations:
        security.example.invalid/image-provenance: "verified-by-release-gate"
    spec:
      serviceAccountName: approved-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/team/approved-api@sha256:<APPROVED_64_HEX_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            initialDelaySeconds: 2
            periodSeconds: 5
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
~~~

This is a **reference configuration blueprint**, **not runnable as-is**: placeholder image digest, namespace/ServiceAccount, app/port/ready endpoint, image pull credentials, and runtime/NetworkPolicy are not provisioned. `security.example.invalid/image-provenance` is a self-asserted annotation and **not signature proof**. Admission and CI must verify digests/provenance from trusted sources.

Do not blindly enforce `automountServiceAccountToken: false` for an app that genuinely needs the Kubernetes API without designing a projected token with appropriate audience/TTL/RBAC. The goal is to **grant only necessary identity**, not quietly widen permissions just to make a deployment run.

### 5.3. “Known-Good” Must Have a Point-in-Time Baseline

During an incident, do not use “the release that ran last month” as sole proof:

1. Is that version still vulnerable to the active exploit?
2. Is its signed digest on the list of leaked/compromised artifacts?
3. Are its source commit, dependency lockfiles, build runner, and signing identity trustworthy?
4. Is schema/database/API backward compatible with the current state?
5. Are migrations reversible; would rolling back the app corrupt data?
6. When deploying onto a new Node, did IAM/Secret/NetworkPolicy change across versions?

**Application rollback** is an engineering choice; **rolling back to a compromised version** is a security risk. Both **safety** and **service compatibility** must be checked.

## 6. Credentials, Identities, and Data That May Have Crossed the Boundary

### 6.1. Why Deleting a Pod Does Not Revoke Tokens

Kubernetes ServiceAccount projected tokens have expiration/audience/binding depending on version and configuration; cloud workload federation/STS credentials or long-lived Secret tokens have different lifecycles. If an attacker copied a JWT/key, deleting the old Pod **does not guarantee** that all credentials/sessions are immediately revoked across all relying parties.

When the response plan indicates potential exposure:

- Inventory **credential type**, issuer, audience, TTL, RBAC/IAM scope, storage locations, and consumers.
- Check API/cloud audit logs for usage outside the normal profile within granted permissions.
- Revoke/rotate where possible, tighten IAM/ServiceAccount permissions, and revoke sessions or trust bindings per cloud/platform mechanics.
- Replace secrets through an **approved secret manager/KMS** rather than pasting new tokens into YAML/Git/logs.
- Ensure the new workload uses new least-privilege identities/credentials and no longer mounts unnecessary legacy data.

Do not run a sweeping “`kubectl delete secret --all`” command, as it can take down multiple systems without invalidating external sessions.

### 6.2. Credential Sources Requiring Review

| Source | Risk When Workload/Node Is Compromised | Recovery Controls |
| --- | --- | --- |
| KSA projected token | Calling Kubernetes API or exchanging tokens via federation | RBAC, bound token lifecycle, issuer/audience, and audit |
| Long-lived KSA Secret token (if still used) | Overly long token lifetime, easy to copy | Reduce/eliminate, revoke, and migrate to bound tokens |
| Cloud workload identity/STS | Reading object storage/KMS, calling cloud APIs per role | Revoke sessions if supported, review IAM/trust policy and STS logs |
| Node instance role/credentials | Cloud permissions of kubelet/node/CSI/CNI may be broad | Replace node role/credentials or revoke per incident plan |
| kubelet client/server certificates | Node identity communicating with API server | Check CA, certificate rotation, CSR approvals/revocation mechanics |
| Registry credentials | Pulling/pushing images or modifying tags | Rotate/revoke push/pull credentials, restrict push |
| Signing keys / CI OIDC trusts | Signing forged artifacts or issuing build credentials | Revoke signer, lock workflows, independent rebuild |
| Application Secret/DB/API keys | Data/transactions outside the cluster | Rotate at backend and inspect downstream sessions |
| KMS grants/HSM access | Decryption or signing outside intended scope | KMS audit, restrict grants, procedural break-glass |

### 6.3. Maintaining Business Operations Without Expanding Permissions

During an incident, responders may be tempted to grant `cluster-admin`, remove NetworkPolicy, or run apps with the node instance role to “recover first.” This is a **security downgrade** that can spread the incident. The alternative is to use **pre-defined break-glass**, with TTL and approvals, or temporarily pause sensitive functions until a safe boundary exists.

## 7. Safe Workload Replacement in Kubernetes

### 7.1. Controller-Driven Standard Workflow, Not Manual Process Edits

~~~mermaid
flowchart TB
  E["Triage + preserve evidence"] --> G{"Known-good release exists?"}
  G -->|No| F["Freeze deployment / isolate workload / rebuild trusted artifact"]
  G -->|Yes| C["Contain compromised workload and credentials"]
  C --> V["Verify digest, signature, provenance, policy, secrets"]
  V --> D["Commit approved GitOps manifest / deploy via controlled pipeline"]
  D --> P["Scheduler -> verified node pool -> new Pods"]
  P --> T["Readiness + security + data + SLO tests"]
  T --> R{"All hard gates pass?"}
  R -->|Yes| S["Route traffic, monitor and close recovery phase"]
  R -->|No| H["Stop/rollback to verified safe state; do not lower security"]
  F --> V
~~~

**Never deploy a new image directly from a developer laptop** while the CI/signing flow is under investigation, unless an approved break-glass design signed off by Security/incident commander is used. Audit/golden evidence should link to the release ticket/commit/digest.

### 7.2. Preflight Checklist for a Release

~~~text
Release ticket + incident approval: ...
Git commit/repo + reviewed manifest: ...
Builder and signer identity / trust roots: ...
OCI digest / platform manifest: ...
Signature and provenance verification result: ...
SBOM and vulnerability policy at recovery time: ...
Kubernetes namespace / ServiceAccount / RBAC: ...
NetworkPolicy / Secret access / admission policy: ...
Node pool / runtimeClass + node image provenance: ...
Storage/DB compatibility + backup/restore plan: ...
Rolling/canary strategy, readiness gates, PDB/capacity: ...
Owner / observers / rollback target that remains trusted: ...
Expected tests + artifact link for post-incident evidence: ...
~~~

### 7.3. Why Rolling Updates Have Limitations

For a Deployment, `RollingUpdate` with `maxUnavailable: 0` can reduce disruption when spare capacity exists; it does not guarantee zero failed requests. During a security incident:

- Old running Pods may **continue receiving traffic** until removed from Service/endpoints and connections close.
- `kubectl rollout status` checks Deployment progress; it **does not** prove the app isn't leaking data or that the image signature was verified.
- Readiness probes do not replace authorization/supply-chain checks.
- If the discovered IOC is an active exploit, consider traffic containment **before** a normal rollout; the downtime vs. ongoing compromise trade-off is decided by the incident commander.
- For StatefulSet/Job/CronJob/DaemonSet, how controllers replace Pods and the downtime cost **differ from Deployment**; separate playbooks are needed.

### 7.4. Prohibit Silent Fallbacks

If the registry, verification, admission, or sandbox handler is down, sensitive workloads should **fail closed** per policy. Do not silently switch an image from a pinned digest to a `latest` tag, disable signature verification, switch the ServiceAccount to admin, drop `runtimeClassName`, or deploy onto unverified nodes just to make a Pod show `Running`.

## 8. Validating the New Workload After Deployment

### 8.1. Three Mandatory Types of Acceptance Tests

**Security tests:**

- Controller/live PodSpec matches the approved image digest and SecurityContext; no privileged/hostPath/container runtime sockets.
- New KSA/cloud IAM has narrow permissions; suspected exposed credentials have been handled.
- Admission policy, image verifier, and Node policy remain active; positive cases pass, negative cases reject for the right reason.
- Network egress/Secret/PVC access matches the allowlist, with no open path to metadata endpoints/management APIs.

**Functional tests:**

- Readiness actually measures functionality and dependencies; health endpoints do not return Ready when the app cannot process workloads.
- Smoke tests for routes/queues, DB migration compatibility, idempotency, and external APIs.
- Stateful data integrity, recoverability, and no dual writers introduced.

**Operational tests:**

- `kubectl rollout status`, replica availability, restart/error rate, latency p95/p99, resource pressure.
- New Pod UIDs/containerIDs, scheduling onto nodes in the right trust tier.
- Log shipping, runtime detections, Kubernetes API audit/cloud logs, and incident monitoring are operating.
- SLOs and rollback plan have active owners; do not open traffic without critical evidence.

### 8.2. Never Prove Safety with a Single Flag

| Check | What It Can Prove | What Cannot Be Concluded |
| --- | --- | --- |
| `rollout status` succeeds | Deployment progressed per Kubernetes criteria | That the image is properly signed or the app has no RCE |
| `Pod Ready` | Current readiness condition is satisfied | No data exfil, no hidden persistence |
| Pod `imageID` matches digest | Runtime reports the actual image running | CI/signing root is clean, node is uncompromised |
| `cosign verify` PASS | Cryptographic signature identity/trust policy per command | Vulnerability-free, fits threat model |
| SBOM scan PASS | No findings exceeding policy on current dataset | No zero-days or SBOM omissions |
| Node Ready | Kubelet communicates and satisfies health controller | Node/kernel/firmware is clean |
| NetworkPolicy present | Policy object exists | CNI actually enforces egress/ingress in tests |
| API audit present | Records exist for audited requests | Absence of all activity outside the API server |

A “recovery complete” decision should have an **evidence bundle** suited to the incident, owner, and confirmation timestamp, not rest on one command exit code.

## 9. Known-Good Nodes: Replacement Is More Than Creating a New VM

### 9.1. A Node Contains Many Trusted Components

A Kubernetes node typically comprises:

- VM/bare-metal firmware, bootloader, and Secure Boot/measured boot if platform-supported;
- Base OS/golden image, kernel, kernel modules, and patches;
- Container runtime (containerd/CRI-O), OCI runtime, and sandbox RuntimeClass handler/VMM if present;
- kubelet, bootstrap kubeconfig, client/server certificates, node authorization;
- CNI/CSI drivers, node agents, logging/monitoring, seccomp/LSM policies;
- Cloud instance role/metadata endpoint, cloud-init/startup scripts, user data, and launch template;
- Persistent/local disks, CSI attachments, snapshots, encryption/KMS/IAM;
- Node labels/taints, admission/scheduling rules, kube-proxy/eBPF/iptables/network configs.

Merely reinstalling containerd on a node suspected of root compromise **does not** prove other components are clean. If the same compromised cloud image builder still provisions nodes, “reprovisioning” only clones an untrusted source.

### 9.2. Trust Chain for Node Creation

~~~text
Approved OS/node-image recipe + dependencies
                 |
                 v
      Trusted image build / CI
                 |
                 v
     Image digest/ID + provenance
                 |
                 v
 Protected image registry / cloud image catalog
                 |
                 v
 Approved infrastructure-as-code / launch template version
                 |
                 v
    Clean cloud instance or bare-metal provisioning
                 |
                 v
 Bootstrapped kubelet + CRI + CNI/CSI + node IAM
                 |
                 v
 Node inventory + patch + integrity/attestation checks
                 |
                 v
        Eligible node pool / scheduling
~~~

**When the platform provides attestation:** Secure Boot/measured boot, TPM attestations, cloud instance attestation, or confidential computing can strengthen evidence that a node booted from a defined configuration. However, **not** every managed Kubernetes/node pool supports these signals; attestation also requires trust roots, policy measurements, anti-replay nonces, and failure-handling mechanisms. Never call an image ID “attested” just by looking up metadata.

### 9.3. Approved Node Image Catalog Template

| Field | Meaning |
| --- | --- |
| Image ID + digest/checksum if supported | Distinguishes image version/binary, verified from a trusted control plane |
| Image builder/recipe commit | Golden image creation source, dependencies, and build provenance |
| OS/kernel versions | Patch level and support window |
| kubelet/CRI/OCI/runtime versions | Compatibility with cluster and policy |
| CNI/CSI/guest kernel/VMM (if used) | Network/storage/sandbox baseline |
| Launch template version | Machine family, boot user data, volumes, metadata controls |
| Instance role/profile | Cloud IAM least privilege |
| Bootstrap credentials/node authorization | Fresh identity issuance and node trust |
| Security agent/logging baseline | Active collectors, runtime sensors, audit pipeline |
| Protected node labels/taints | Correct pool so scheduler won't place sensitive workloads on wrong nodes |
| Image owner/approval/expiry | Who reviewed it, when rebuild/patch is due |
| Attestation result (if available) | Measurement, verifier, policy version, timestamp |

### 9.4. Do Not Prolong the Life of a Suspected Compromised Node

A node with credible evidence of host-level compromise should generally go through **quarantine → preserve evidence → replace**, rather than just `apt upgrade`, `systemctl restart containerd`, or `kubectl delete pod`. Rebuilding should draw from clean cloud image/launch template sources and issue fresh identities procedurally, avoiding importing infected host disks/init scripts.

When there is only an ambiguous IOC, the incident commander may require analysis before destruction. However, if host integrity cannot be proven, **do not** schedule new sensitive Pods onto that node simply because “the alerts stopped.”

## 10. Kubelet, Node Identity, and Cluster Trust During Node Replacement

### 10.1. Node Credentials Are Not Pod Credentials

Kubelet holds a client identity to talk to the API server under Node authorization. The node cloud instance profile may call other APIs, CNI/CSI node agents may hold tokens/keys, and Pod workloads have their own ServiceAccounts. When a node is compromised:

- Assess **Node kubelet certificates/credentials**, Node object, CSR/bootstrap approvals, and CA policy.
- Revoke/rotate cloud instance role/STS/metadata/sessions according to provider capabilities.
- Assess ServiceAccount/Secret/PVC tokens of **all Pods that ran** on the node and mounted external credentials.
- Check permissions of privileged DaemonSets, node agents, and registry credentials.
- Reprovision the instance with a **new node identity** and check node certificates/approvals, never reusing a copy of an old kubeconfig.

**Technical warning:** Deleting a Node object via `kubectl delete node` **does not necessarily immediately revoke** kubelet client certificates or all cloud credentials. CA/CSR/authorization/trust policies and cloud IAM must be handled per the incident plan; in some setups there is no single instant revoke operation for an issued x509 cert, so compensating measures must be applied at the trust boundary.

### 10.2. Node Ready and Protected Labels

Node `Ready` means kubelet reports health per Kubernetes criteria; it does not prove Secure Boot, image provenance, or a malware-free host. If node labels are used to place sensitive workloads, you need:

1. Label assignment controlled by platform authority, not self-selected by tenants.
2. Node authorizer/NodeRestriction and a protected labeling scheme where appropriate.
3. Node pool images/handlers verified **before** labels allow scheduling.
4. Admission blocking sensitive workloads from using arbitrary `spec.nodeName` to bypass placement.
5. Auditing when Node objects, labels/taints, RuntimeClass, or pool templates are modified.

### 10.3. Are Node Images from a Compromised Account Still Trusted?

If an attacker gained permissions to modify launch templates, AMIs/shared images, bootstrap scripts, cloud IAM, or signing policies, a new VM can still boot from a tampered source. When management plane compromise is a supported hypothesis, an **independent trust root** (e.g., separate account/build/signing context, trusted backups, and cloud/security teams) is needed before recreating Nodes. **Rebooting or scaling up in the same pool does not fix trust issues.**

## 11. Differences Between Cordon, Drain, Quarantine, and Fencing

### 11.1. What Does Each Operation Actually Do?

| Operation | Normal Effect | What It Cannot Do |
| --- | --- | --- |
| `kubectl cordon NODE` | Marks Node `unschedulable` for most new scheduler-placed Pods | Does not cut network, kill processes, or stop existing Pods on the Node |
| `kubectl drain NODE` | Cordons and evicts/deletes Pods per API conditions/flags; aids maintenance | Does not guarantee host processes stopped if Node is disconnected/compromised |
| Cloud/network quarantine | Restricts instance communication/harm paths per runbook | Does not automatically preserve enough evidence or revoke all credentials |
| Fence/terminate instance | Ends old node's ability to process once provider action is confirmed | Does not automatically erase copied credentials or exfiltrated data |
| Delete Node API object | Removes Node metadata from the cluster | Does not ensure the VM/host stopped or revoke all x509 certs |
| Rebuild new node | Provisions host from new image/bootstrapping | Does not prove the source image/management plane is clean |

**Cordon is not security isolation.** An attacker still controls processes/egress on a cordoned node if the host is not isolated. For suspicious nodes, network quarantine/IAM revocation may be needed before drain; the order depends on ongoing harm and preservation strategy.

### 11.2. Eviction, PodDisruptionBudget, and Workload Availability

`kubectl drain` attempts to evict workload Pods and generally respects PodDisruptionBudgets (PDB) via the Eviction API. PDB does not govern every node failure scenario or direct deletion; if replicas are insufficient, PDB can **block drain**. For Pods on a node:

- Wait for new replicas to become Ready before trimming if SLO requires it;
- Ensure sufficient capacity on verified nodes; avoid Pending Pods due to NodeSelector/taints;
- Separate DaemonSet Pods from app workloads; drain handles DaemonSets specifically;
- Check local data/`emptyDir`/hostPath/mounts: some data will be lost when Pods are deleted;
- Do not add `--force`, `--delete-emptydir-data`, `--disable-eviction`, or lower PDB just to “finish draining” without impact review.

In a security incident with ongoing compromise, containment may take priority over PDB, accepting a controlled outage; this decision requires the **incident commander/SRE** and documented evidence.

### 11.3. Why Force Delete Can Be Dangerous

When a node loses contact, the API server cannot be sure old processes have stopped. Force-deleting a Pod from the control plane can cause the controller to create a replacement **while the old Pod is still running** on a partially network-isolated node. For workloads writing to shared storage, **two writers** can appear, causing split-brain or corruption.

Especially for StatefulSets/databases:

1. **Fencing:** Verify the old node can no longer write to storage/backend or serve traffic, per cloud/storage/system runbook.
2. **Storage attachment:** CSI detach/attach, PV reclaim, access modes, and cloud EBS/NFS semantics must be confirmed.
3. **Application quorums/leader election:** Ensure there are never two simultaneous leaders/writers.
4. **Recovery:** Check WAL/transaction logs/snapshots, unauthorized writes, and consistent backups.
5. **Rejoin:** Allow the new node to join only when identity/image/security checks PASS and the data plane is consistent.

Kubernetes `ReadWriteOnce` typically allows read-write volume mounting by one node, **not necessarily only one Pod on that node**; `ReadWriteOncePod` has different semantics and requires CSI support. Do not rely on access modes alone as a fencing mechanism in an incident.

### 11.4. In Production, Use Node Pool Mechanisms

In managed Kubernetes, Node replacement should use provider mechanisms such as node groups/managed node pool replacement and governed golden images/launch templates. Bare-metal requires dedicated boot/firmware/attestation sources. **Do not SSH in and run a “host cleanup” script** and then treat a Ready node as trusted.

## 12. Data, Volumes, Backups, and Ransomware/Persistence

### 12.1. Replacing Images/Nodes Does Not Fix Modified Data

If an attacker altered data on a PVC/object storage/DB or injected payloads into a queue/cache, a new workload may process malicious data immediately upon startup. Verify data integrity and permissions independently of the container image:

- PersistentVolume/PersistentVolumeClaim/CSI backend, StorageClass, reclaim policy, and volume snapshots.
- DB WAL/binlogs, transaction integrity, restore points, and offline/immutable backups if available.
- Object storage versioning, KMS keys, IAM, bucket policy, and audit of object writes/deletes.
- Shared caches/artifact repositories/message queues that could hold modified executables/dependencies.
- Mounted Secrets/ConfigMaps from backends that may have been altered post-build.

**Example:** If a web container RCE modified product records in the database, redeploying a signed image does not restore the tampered rows. Data integrity investigation, approved restore/repair, and business record reconciliation are required.

### 12.2. Snapshots Are Not Automatically “Clean”

A snapshot taken **after compromise** may preserve persistence/malicious data. A snapshot taken **before** compromise may omit legitimate transactions that must be kept. Select the recovery point based on timeline, consistency, and audit:

~~~text
T_compromise_estimated
        |
        v
Snapshot A --------- malicious changes? -------- Snapshot B
        |                                          |
  Older data, verify                         May retain persistence
        |
Restore candidate -> integrity checks -> legitimate transaction replay
                   -> business reconciliation -> production cutover
~~~

Do not automatically restore directly onto a production database without evaluating RPO/RTO, recovery point, approval, and data consistency. Snapshots containing sensitive data must reside in stores with dedicated encryption, IAM, retention, and forensic access.

### 12.3. Stateless Is Easier to Replace but Still Has External State

A stateless Pod can still use cloud tokens, external APIs, session caches, distributed locks, feature flags, or DNS. Replacing the Pod does not prove old requests finished, sessions were revoked, rate limits/queues were handled, or downstream systems are clean.

## 13. Operational Gates Before New Nodes/Workloads Serve Traffic

### 13.1. GO/NO-GO Matrix

| Gate | Minimum Evidence | If FAIL |
| --- | --- | --- |
| Scope/root cause | Incident commander records scope, hypotheses, missing data | Open limited functionality only, continue triage |
| Independent source | Git/build/registry/signing/node image trust roots are sufficiently independent | Freeze deployment, rebuild source/trust chain |
| Image integrity | Approved OCI digest, signature/attestation, source/SBOM/scan policy | Do not deploy image |
| Pod policy | PSA/admission, SA/IAM, no privileged/hostPath, egress/data controls | Do not route sensitive traffic |
| Node provenance | Verified image/launch template, kernel/CRI/kubelet versions, bootstrap identity | Do not place node in sensitive pool |
| Credential handling | Revoke/rotate at-risk tokens/sessions/roles | Continue isolation |
| Old node fencing | Old writers/egress/host access disabled per plan | Do not activate writer replacement |
| Data integrity | PVC/DB/CSI checks, snapshot/restore validation | Do not allow workload writes |
| Scheduling/capacity | Node pool has sufficient resources, PDB/CSI/taints & RuntimeClass | Do not force Pods onto unapproved nodes |
| App correctness | Readiness + smoke tests + transaction/data checks | Do not open traffic |
| Observability | App/CRI/host/audit logs and alerts functioning, with owner | Keep canary/limited exposure |
| Rollback/contingency | Verified safe target or fail-closed plan | Do not roll out broadly |

### 13.2. Who Approves Which Gate?

| Role | Primary Scope |
| --- | --- |
| Incident commander / Security | Scope, containment, trust decisions, credential response |
| Application owner | Image/config release, app smoke tests, SLO, and data semantics |
| Platform/SRE | Kubernetes controllers, Node pools, PDB/CSI, scheduling, rollout/drain |
| Cloud/IAM | Golden images, launch templates, instance identity, network quarantine |
| Supply chain / DevSecOps | Builder/signing roots, OCI signatures, provenance, SBOM/vuln policy |
| Data/DB owner | Snapshots, fencing, WAL/consistency, restore, and reconciliation |
| Monitoring/IR | Audit/host/container evidence, incident timeline, detection coverage |

Cluster-admin privileges do not automatically grant authority to approve **every** recovery step. Apply appropriate separation of duties and break-glass auditing.


## 14. Lab A — Checking Offline Manifest Integrity

**Objective:** Distinguish **checksum-matching content** from a **trusted release source**. Create a simulated manifest in scratch, compute SHA-256, edit one field, and prove it no longer matches the original checksum. No cluster, registry, credentials, or real images are needed.

**Prerequisites:** Bash, `mktemp`, `sha256sum`, `sed` on Linux/WSL. Only create/delete files in local scratch; never use production data.

### Step 1. Create a Simulated Release Record

~~~bash
set -euo pipefail
LAB_DIR="$(mktemp -d /tmp/ir-source-training.XXXXXX)"
cd "$LAB_DIR"

cat > release.yaml <<'YAML'
apiVersion: v1
kind: ConfigMap
metadata:
  name: synthetic-release
  namespace: training
  labels:
    security.training.example.invalid/release: known-good-v1
data:
  source: "training-reviewed-source"
  builder: "training-approved-builder"
  image: "registry.example.invalid/team/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  ticket: "TRAINING-REL-001"
YAML

sha256sum release.yaml > release.yaml.sha256
sha256sum -c release.yaml.sha256
~~~

**Expected:** `release.yaml: OK`. The repeated `a` image digest is **syntax-only**, not an existing/signed artifact; the checksum file just created holds no authority outside the lab machine.

### Step 2. Test the Tampered Negative Case

~~~bash
sed 's/known-good-v1/unreviewed-v2/' release.yaml > tampered.yaml
sed 's/  release.yaml$/  tampered.yaml/' \
  release.yaml.sha256 > tampered.sha256

if output="$(sha256sum -c tampered.sha256 2>&1)"; then
  echo "FAIL: modified file unexpectedly matches original checksum" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Fq 'tampered.yaml: FAILED'; then
    echo "PASS: original checksum rejects the modified manifest"
  else
    echo "FAIL: checksum command failed for an unrelated reason" >&2
    exit 1
  fi
fi
~~~

If the command reports file not found or a parse error, that does **not** count as PASS for tamper detection. You must demonstrate that the original checksum matches the initial file but mismatches the modified file.

### Step 3. Re-check Source and Explain Trust

~~~bash
sha256sum -c release.yaml.sha256
sha256sum release.yaml tampered.yaml
~~~

**Question:** If an attacker can modify **both** `release.yaml` and `release.yaml.sha256`, can they generate a new checksum matching the swapped file? **Yes.** A hash only proves content matches a **reference value**; the reference source must be fetched from a trusted independent channel or authenticated by signatures/attestations and trust roots.

In production, you must verify signer identity/build provenance/trust roots, real approved image digests, and release policies. This offline hash test **does not** prove Cosign verification, artifact safety, Secure Boot, or signed node images.

### Step 4. Clean Up Only the Lab Directory

~~~bash
printf 'Lab scratch directory: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/release.yaml" "$LAB_DIR/release.yaml.sha256" \
      "$LAB_DIR/tampered.yaml" "$LAB_DIR/tampered.sha256"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS Lab A:** Original manifest verifies OK, modified version reports `FAILED` **due to checksum mismatch**, and the learner articulates the limits of checking only a local hash. Do not create/write files outside the designated lab scratch directory.

## 15. Lab B — kind: Replacing a Deployment and Observing Pod UIDs

**Objective:** Create a local `kind` cluster with two worker nodes, run two non-root Pods in a PSA Restricted namespace, change the Pod template so the controller creates new Pods; verify the release annotation and Pod UIDs change. This lab tests **the workload replacement mechanism**, without pretending a public image tag carries a trusted signature.

**Prerequisites:** `kind`, a Docker/container engine supporting kind, `kubectl`, `jq`, Bash/WSL, and sufficient resources for one control-plane and two worker nodes. The exercise uses `busybox:1.36` for practice; **production must use an approved OCI digest** instead of a tag.

### Step 1. Preflight and Create a Dedicated Cluster

~~~bash
set -euo pipefail
LAB_CLUSTER="ir-verified-recovery"
CTX="kind-$LAB_CLUSTER"
LAB_DIR="$(mktemp -d /tmp/ir-kind-lab.XXXXXX)"
cd "$LAB_DIR"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: cluster already exists, do not overwrite" >&2
  exit 1
fi

cat > kind-config.yaml <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
YAML

kind create cluster --name "$LAB_CLUSTER" --config kind-config.yaml
kubectl --context "$CTX" get nodes -o wide
~~~

**Mandatory:** Check the name/context before proceeding. `kind create cluster` may switch kubeconfig current-context; **every subsequent Kubernetes command includes `--context "$CTX"`**. If a Node is NotReady or the API disconnects, stop the exercise instead of using a different context.

### Step 2. Create a PSA Restricted Namespace

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: ir-recovery-lab
  labels:
    owner: ir-verified-recovery
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace ir-recovery-lab --show-labels
~~~

This policy applies **only inside your dedicated kind cluster**. In production, applying/modifying PSA labels requires an authorized role and change approval; do not apply cluster-wide just to run an exercise.

### Step 3. Create a Two-Replica Deployment and PodDisruptionBudget

~~~bash
cat > workload.yaml <<'YAML'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: verified-demo
  namespace: ir-recovery-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: verified-demo
  template:
    metadata:
      labels:
        app: verified-demo
      annotations:
        security.training.example.invalid/release: "v1-synthetic"
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: busybox:1.36
          command: ["sh", "-ec"]
          args:
            - |
              echo '{"release":"v1-synthetic","event":"started"}'
              exec sleep 3600
          readinessProbe:
            exec:
              command: ["sh", "-c", "test -r /proc/1/status"]
            initialDelaySeconds: 1
            periodSeconds: 5
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: verified-demo-pdb
  namespace: ir-recovery-lab
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: verified-demo
YAML

kubectl --context "$CTX" apply --dry-run=server -f workload.yaml
kubectl --context "$CTX" apply -f workload.yaml
kubectl --context "$CTX" -n ir-recovery-lab rollout status \
  deployment/verified-demo --timeout=180s
kubectl --context "$CTX" -n ir-recovery-lab get pods -o wide
kubectl --context "$CTX" -n ir-recovery-lab get pdb
~~~

**Expected:** Two Pods Ready, PDB keeping at least one Pod available, Deployment rollout succeeds if image pull/resources/PSA are healthy. The probe here only checks that procfs is readable, **not** business health; replace it with a functional readiness check in production. Both the release annotation and image tag are **self-asserted lab data**, not proof of artifact signatures.

### Step 4. Capture Old Pod UIDs and Apply a Template Change

~~~bash
kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o json |
  jq -r '.items[].metadata.uid' | sort > old-pod-uids.txt

test "$(wc -l < old-pod-uids.txt | tr -d ' ')" -eq 2

# Modify spec.template, not outer Deployment metadata.
kubectl --context "$CTX" -n ir-recovery-lab patch \
  deployment verified-demo --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"security.training.example.invalid/release":"v2-synthetic"}}}}}'

kubectl --context "$CTX" -n ir-recovery-lab rollout status \
  deployment/verified-demo --timeout=180s
kubectl --context "$CTX" -n ir-recovery-lab rollout history \
  deployment/verified-demo
~~~

**Explanation:** Changing `spec.template.metadata.annotations` creates a new revision/ReplicaSet and new Pods. Editing Deployment annotations outside `spec.template` will not trigger a rollout. The image **does not change** in this lab so we only test the Pod replacement mechanism; when responding to a real CVE/malware incident, a **verified known-good digest** must be used.

### Step 5. Positive/Negative Verification After Rollout

~~~bash
kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o json |
  jq -r '.items[].metadata.uid' | sort > new-pod-uids.txt

test "$(wc -l < new-pod-uids.txt | tr -d ' ')" -eq 2

if grep -Fxf old-pod-uids.txt new-pod-uids.txt; then
  echo "FAIL: old Pod UID remains after rollout" >&2
  exit 1
else
  echo "PASS: both Pod instances were replaced by the controller"
fi

kubectl --context "$CTX" -n ir-recovery-lab get deployment verified-demo \
  -o jsonpath='{.spec.template.metadata.annotations.security\.training\.example\.invalid/release}{"\n"}'

kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o json |
  jq '[.items[] | {
    uid: .metadata.uid,
    node: .spec.nodeName,
    image: .spec.containers[0].image,
    privileged: (.spec.containers[0].securityContext.privileged // false),
    rootfs_ro: .spec.containers[0].securityContext.readOnlyRootFilesystem,
    allow_privilege_escalation: .spec.containers[0].securityContext.allowPrivilegeEscalation,
    automount_token: .spec.automountServiceAccountToken
  }]'
~~~

**Expected:** Annotation `v2-synthetic`, new UIDs, no privileged, rootfs RO, no automatic SA token. If an old Pod UID remains, do not run `kubectl delete pods --all`: inspect Deployment conditions, `kubectl describe`, Events, image pull/readiness, and Node capacity to diagnose the failure.

### Step 6. Interpreting Results

| Result | Allowed Conclusion | Disallowed Conclusion |
| --- | --- | --- |
| Release annotation changed v1→v2 | Template revision was updated | Image/commit is cryptographically trusted |
| Both Pod UIDs changed | Controller replaced container instances | Node kernel is uncompromised |
| Rollout status PASS | Deployment progressed per controller | App has no remaining vulnerabilities or data persistence |
| PSA Restricted accepted Pods | PodSpec satisfies enforced PSS for Pods | PVC/Secret/cloud IAM were checked per owner |
| Readiness PASS | Lab process/probe criteria met | Business SLO/DB consistency is valid |
| Runtime reports imageID | Node reports actual digest used | Signing/provenance/CI trust was verified |

**Do not clean up the cluster yet** if doing Lab C. If only doing Lab B, use the cleanup step at the end of Lab C to delete only the `kind` cluster created by this exercise, never deleting Nodes/Pods in another cluster.

## 16. Lab C — kind: Cordon/Drain Worker Is Not a Node Rebuild

**Objective:** On the **same kind cluster from Lab B**, pick a worker actually hosting a lab Pod, cordon/drain via the Kubernetes Eviction API, observe the controller rescheduling the Pod onto the other worker, and check PDB. Distinguish scheduling/maintenance operations from **quarantine, fencing, and reprovisioning from a golden image**.

**Warning:** Run only if you created cluster `ir-verified-recovery` in Lab B and verified the context. **Never apply drain commands to production nodes**. Even though kind is a local cluster, draining stops/restarts Pods on the target Node and can lose local data.

### Step 1. Verify Cluster, Namespace, and Replicas

~~~bash
set -euo pipefail
LAB_CLUSTER="ir-verified-recovery"
CTX="kind-$LAB_CLUSTER"

kind get clusters | grep -Fx "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" -n ir-recovery-lab get deployment verified-demo
kubectl --context "$CTX" -n ir-recovery-lab get pdb verified-demo-pdb
kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o wide
~~~

**Stop** if you do not see the exact lab-created cluster, if the Deployment does not have two Ready Pods, or if the PDB does not allow voluntary disruption. Do not delete the PDB to force completion.

### Step 2. Select an Active Worker Hosting a Pod

~~~bash
TARGET_NODE="$(
  kubectl --context "$CTX" -n ir-recovery-lab get pods \
    -l app=verified-demo \
    -o jsonpath='{.items[0].spec.nodeName}'
)"

case "$TARGET_NODE" in
  "ir-verified-recovery-worker"|"ir-verified-recovery-worker2")
    echo "Selected worker in own kind cluster: $TARGET_NODE"
    ;;
  *)
    echo "STOP: target is not one of the two expected kind workers" >&2
    exit 1
    ;;
esac

kubectl --context "$CTX" get node "$TARGET_NODE" -o wide
kubectl --context "$CTX" -n ir-recovery-lab get pods \
  --field-selector "spec.nodeName=$TARGET_NODE" -o wide
~~~

If no Pod belonging to the Deployment is on the selected Node due to a race/scheduling change, stop and re-check. **Never** infer a Node name from current-context or select a similarly named production Node.

### Step 3. Cordon and Drain via the Eviction API

~~~bash
kubectl --context "$CTX" cordon "$TARGET_NODE"
kubectl --context "$CTX" drain "$TARGET_NODE" \
  --ignore-daemonsets \
  --timeout=240s
~~~

**Explanation:** Drain typically uses the Eviction API under applicable conditions; PDB `minAvailable: 1` may slow or block it if no other Pod is Ready. This exercise **does not** use `--force`, `--disable-eviction`, or `--delete-emptydir-data`; the lab workload has no `emptyDir`. DaemonSet Pods on the worker may remain due to `--ignore-daemonsets`.

If drain fails, **do not force-delete Pods**: inspect messages, PDB, Node/Pod status, capacity/taints, and readiness. A blocked voluntary eviction is also a learning outcome, not a reason to drop safeguards.

### Step 4. Verify Pods Rescheduled Elsewhere

~~~bash
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" -n ir-recovery-lab rollout status \
  deployment/verified-demo --timeout=240s

kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o wide

kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o json |
  jq -e --arg node "$TARGET_NODE" '
    (.items | length == 2)
    and (.items | all(.spec.nodeName != $node))
    and (.items | all(.status.phase == "Running"))
  '
~~~

**Expected:** The target Node shows scheduling disabled, and both Deployment Pods run on the other Node. `Running` does not equal Ready; check Deployment `availableReplicas` and readiness. If the other Node lacks capacity, the rollout may lack Ready Pods; **do not mark recovery PASS**.

### Step 5. Distinguish What Was Tested from What Was Not

| Lab Action | Allowed Conclusion | Disallowed Conclusion |
| --- | --- | --- |
| Cordon | Scheduler avoids placing most new Pods on Node | Node is network-isolated or attacker stopped |
| Drain/PDB | Eviction operates under constraints | No old processes remain outside API view |
| Pods moved Nodes | Controller scheduling works | New worker was built from signed golden image |
| Rollout status | Controller restored availability | Data integrity or app business correctness |
| `get node Ready` | Kubelet reports health status | Host/kernel/firmware is uncompromised |

**Lab C does not rebuild a Node from a new image.** It only practices the **workload migration phase**. In a real host-compromise incident, quarantine/fencing + evidence + rebuild are required, and **never uncordon the old node** without Security approval.

### Step 6. Cleanup Only on the kind Sandbox

If this is a clean lab Node, you may uncordon it to observe scheduling state:

~~~bash
kubectl --context "$CTX" uncordon "$TARGET_NODE"
kubectl --context "$CTX" get nodes
~~~

**Never uncordon a suspected compromised production node.** After finishing Labs B/C:

~~~bash
kind delete cluster --name ir-verified-recovery
~~~

Delete only the scratch files created in Lab B after confirming `LAB_DIR` is a `mktemp`-issued path:

~~~bash
printf 'Scratch directory: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/kind-config.yaml" "$LAB_DIR/namespace.yaml" \
      "$LAB_DIR/workload.yaml" "$LAB_DIR/old-pod-uids.txt" \
      "$LAB_DIR/new-pod-uids.txt"
cd /tmp
rmdir "$LAB_DIR"
~~~

Do not run `kubectl delete nodes --all`, `kubectl delete pods --all -A`, or `docker system prune`. Delete only the kind cluster and lab files you created.

**PASS Lab C:** Selected an active worker hosting a Pod, PDB/eviction was respected, Deployment has 2 Ready Pods on the other Node, and the learner explains why **cordon/drain ≠ quarantine/fencing/node rebuild**.

## 17. Lab D — Offline: Verified-Source Node Decision Gate

**Objective:** Practice a **go/no-go gate** before admitting a new Node. Compare candidate metadata against a **simulated** “approved golden node catalog” and require old node fencing, fresh identity, and logging/attestation. No cloud account, cluster permissions, or VM deletion/termination commands are required.

**Prerequisites:** Bash, `jq`, `mktemp` in a local sandbox. All IDs and verification outcomes are **simulated** and do not replace real signature/attestation verification from a trusted external service.

### Step 1. Create an Approved Policy Record

~~~bash
set -euo pipefail
LAB_DIR="$(mktemp -d /tmp/ir-node-gate.XXXXXX)"
cd "$LAB_DIR"

cat > approved-node.json <<'JSON'
{
  "node_image_id": "golden-node-training-v7",
  "launch_template_version": "training-lt-v5",
  "recipe_commit": "synthetic-reviewed-recipe-77",
  "builder_identity": "approved-node-builder-training",
  "kubelet_baseline": "training-kubelet-baseline",
  "cri_baseline": "training-cri-baseline",
  "trust_tier": "sensitive-worker"
}
JSON
~~~

**Do not** treat a self-created `approved-node.json` file as a trusted catalog. In production, the catalog lives under release/Cloud/Infra change control with signatures/provenance/attestation and independent audit; this lab only practices decision logic over fields.

### Step 2. Create Two Candidate Records

~~~bash
cat > candidate-good.json <<'JSON'
{
  "node_image_id": "golden-node-training-v7",
  "launch_template_version": "training-lt-v5",
  "recipe_commit": "synthetic-reviewed-recipe-77",
  "builder_identity": "approved-node-builder-training",
  "kubelet_baseline": "training-kubelet-baseline",
  "cri_baseline": "training-cri-baseline",
  "trust_tier": "sensitive-worker",
  "bootstrap_identity": "new-unique",
  "old_node_fenced": true,
  "old_storage_writer_disabled": true,
  "attestation_checked": true,
  "logging_healthy": true,
  "admission_healthy": true
}
JSON

cat > candidate-unsafe.json <<'JSON'
{
  "node_image_id": "unreviewed-node-training-v8",
  "launch_template_version": "training-lt-v5",
  "recipe_commit": "synthetic-reviewed-recipe-77",
  "builder_identity": "approved-node-builder-training",
  "kubelet_baseline": "training-kubelet-baseline",
  "cri_baseline": "training-cri-baseline",
  "trust_tier": "sensitive-worker",
  "bootstrap_identity": "reused-old",
  "old_node_fenced": false,
  "old_storage_writer_disabled": false,
  "attestation_checked": false,
  "logging_healthy": true,
  "admission_healthy": true
}
JSON

jq -e . approved-node.json candidate-good.json candidate-unsafe.json \
  >/dev/null
echo "PASS: synthetic candidate records parse"
~~~

### Step 3. Write Policy Test and Verify Both Allow and Deny Cases

~~~bash
NODE_POLICY='
  .node_image_id == $approved[0].node_image_id
  and .launch_template_version == $approved[0].launch_template_version
  and .recipe_commit == $approved[0].recipe_commit
  and .builder_identity == $approved[0].builder_identity
  and .kubelet_baseline == $approved[0].kubelet_baseline
  and .cri_baseline == $approved[0].cri_baseline
  and .trust_tier == $approved[0].trust_tier
  and .bootstrap_identity == "new-unique"
  and .old_node_fenced == true
  and .old_storage_writer_disabled == true
  and .attestation_checked == true
  and .logging_healthy == true
  and .admission_healthy == true
'

jq -e --slurpfile approved approved-node.json \
  "$NODE_POLICY" candidate-good.json >/dev/null
echo "PASS: candidate-good matches every training gate"

if jq -e --slurpfile approved approved-node.json \
  "$NODE_POLICY" candidate-unsafe.json >/dev/null; then
  echo "FAIL: candidate-unsafe was incorrectly approved" >&2
  exit 1
else
  echo "PASS: unsafe candidate rejected; inspect its failed conditions"
fi
~~~

**Evidence:** `candidate-good` PASSes on the simulated dataset; `candidate-unsafe` FAILs due to unapproved image, reused identity, unfenced old node, and un-disabled storage writer. A rule checking only Node `Ready=true` would **miss** all of those issues.

### Step 4. Distinguish Unit Test from Real Verification

**This is only a logic check.** Booleans like `attestation_checked: true` or `logging_healthy: true` in JSON **are not real evidence**: an attacker could edit the file. In production, those values must come from verified sources:

- Cloud image metadata/image copy + trust root from a sufficiently trusted cloud control plane;
- Node image build attestation/digest/signature verified independently;
- Cloud launch template/IaC approval at a specific version;
- Newly issued instance identity/CSR/kubelet and IAM credentials;
- Fencing confirmation from the cloud/storage provider, not just Kubernetes Pod status;
- Node readiness, security agent heartbeat, guest/VMM/kernel inventory, and cloud audit;
- Admission/SIEM checks proving security policies remain enforced.

If a required gate lacks evidence, record **UNKNOWN/NO-GO**; never set a field to `true` just to make a condition pass.

### Step 5. Cleanup

~~~bash
printf 'Node gate scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/approved-node.json" \
      "$LAB_DIR/candidate-good.json" \
      "$LAB_DIR/candidate-unsafe.json"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS Lab D:** Positive/negative policy tests succeed, NO-GO conditions are clearly identified, and the learner explains which data sources require **real** cryptographic/security verification. No nodes/VMs are created or deleted in this lab.

## 18. Lab E — Pre-Recovery Read-Only Inventory on an Authorized Cluster

**Objective:** Produce an evidence table of **workload/container image/Node** state that the investigator **actually observes** in an authorized namespace/cluster. Do not replace resources, fetch tokens or node forensic bundles, or read registry/cloud credentials.

**Prerequisites:** `kubectl`, `jq`, and a Kubernetes context and RBAC granted by the platform owner. If cluster-scoped permissions are missing, report the scope limitation; do not request `cluster-admin` to finish the lab.

### Step 1. Verify Context and Permissions

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"

kubectl auth can-i get deployments -n "$NS"
kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list pods -n "$NS"
kubectl auth can-i get nodes
kubectl auth can-i list events -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
~~~

**If `no` is returned:** Record the permission boundary; **do not** switch clusters or impersonate an account to bypass policy. Fetching Pod logs can expose credentials if an app logs improperly; maintain scope and redaction.

### Step 2. Compare Source Image in Deployment vs. imageID in Pod Status

~~~bash
NS="APPROVED_NAMESPACE"
DEPLOY="APPROVED_DEPLOYMENT"
POD="APPROVED_POD"

kubectl get deployment -n "$NS" "$DEPLOY" -o json |
  jq '{
    deployment: .metadata.name,
    replicas: .spec.replicas,
    desiredImages: [.spec.template.spec.containers[] |
      {name, image, imagePullPolicy}],
    templateSecurity: .spec.template.spec.securityContext,
    serviceAccount: .spec.template.spec.serviceAccountName
  }'

kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    podUID: .metadata.uid,
    namespace: .metadata.namespace,
    name: .metadata.name,
    node: .spec.nodeName,
    phase: .status.phase,
    containers: [.status.containerStatuses[]? |
      {name, image, imageID, restartCount, ready}]
  }'
~~~

**Observation:** The desired image reference lives in the controller template, while `imageID` is reported by the runtime in Pod status. Both must be checked against **trusted registry/release evidence**. If the image tag is mutable and lacks a pinned digest, the question “which exact bytes ran?” remains open. If the Node is suspected of compromise, status from that node itself may not be independently trustworthy.

### Step 3. Node Inventory If Authorized

~~~bash
NODE="APPROVED_NODE"

kubectl get node "$NODE" -o json |
  jq '{
    node: .metadata.name,
    providerID: .spec.providerID,
    unschedulable: (.spec.unschedulable // false),
    nodeInfo: {
      osImage: .status.nodeInfo.osImage,
      kernelVersion: .status.nodeInfo.kernelVersion,
      kubeletVersion: .status.nodeInfo.kubeletVersion,
      containerRuntimeVersion: .status.nodeInfo.containerRuntimeVersion,
      architecture: .status.nodeInfo.architecture
    },
    conditions: [.status.conditions[]? |
      {type, status, reason}]
  }'
~~~

**Limitation:** This is the **Node object/status seen by Kubernetes**, not verification of cloud instance image ID/launch template/kubelet cert provenance. Cloud/IAM/SRE owners must cross-check provider instance inventory, image catalog/build records, IAM, boot attestations, and cloud audit from a sufficiently trusted management plane.

### Step 4. Inspect Events Within Permitted Scope

~~~bash
kubectl get events -n "$NS" --sort-by=.lastTimestamp
kubectl describe pod -n "$NS" "$POD"
~~~

If the Event log is empty, it may be due to TTL/permissions/aggregation, not proof that the Deployment never changed. When you need to know **who created/modified the workload**, use Kubernetes API audit (when enabled and authorized), GitOps history, and cloud log sinks; never treat Events as a substitute for audit logs.

### Step 5. Evidence-Based Trust Assessment Table Without Guessing

| Question | Evidence Source | Recorded Result |
| --- | --- | --- |
| Which image does the live Pod reference? | PodSpec, status imageID | VERIFIED / NOT VERIFIED / UNKNOWN |
| Is the digest signed by the right signer/identity? | Registry signature + trusted release policy | VERIFIED / NOT VERIFIED / UNKNOWN |
| Is source/build provenance valid? | CI attestations, Git approval, independent verifier | VERIFIED / NOT VERIFIED / UNKNOWN |
| Which OS/kernel/CRI is the Node running? | Node status, provider host/instance inventory | VERIFIED / NOT VERIFIED / UNKNOWN |
| Do Node image + launch template belong to approved catalog? | Trusted cloud management + image records | VERIFIED / NOT VERIFIED / UNKNOWN |
| Were kubelet/node IAM newly issued? | CSR/cloud IAM logs, bootstrap records | VERIFIED / NOT VERIFIED / UNKNOWN |
| Is old node fenced/unable to write? | Infrastructure/storage fencing confirmation | VERIFIED / NOT VERIFIED / UNKNOWN |
| Do PVC/DB data have sufficient integrity? | Data owner, CSI/storage/DB audit | VERIFIED / NOT VERIFIED / UNKNOWN |
| Is the audit/runtime alert pipeline functioning? | Control plane, SIEM/collector health | VERIFIED / NOT VERIFIED / UNKNOWN |

**PASS Lab E:** Learner explicitly documents coverage and permissions; distinguishes Kubernetes state from cloud/CI/registry sources; never treats `Node Ready` or `Pod Ready` as complete trust proof; creates/edits/deletes no cluster resources.

## 19. Common Recovery Mistakes and How to Avoid Them

### 19.1. “Rollout Restart” Instead of Changing the Source

Running `kubectl rollout restart` while the image tag still points to the same compromised artifact recreates the same risk. **Countermeasure:** Specify an immutable approved digest; verify signer/provenance; verify release config/SA/Secrets and the deployed image.

### 19.2. “Has a Signature Means Definitely Clean”

A stolen signing key can sign a malicious image; a trusted builder can be attacked; a signed artifact can still carry CVEs or logic bugs. **Countermeasure:** Trust identities/roots, release approvals, provenance, SBOM/CVEs, threat modeling, scans, incident key revocation, and independent rebuilds.

### 19.3. Moving a Clean Workload onto a Compromised Node

Responders may scale up a Deployment only for the scheduler to place new Pods onto a node still controlled by the attacker. **Countermeasure:** Quarantine/fence suspicious nodes, protect scheduling labels, use verified node pools, and check placement after rollout.

### 19.4. Recreating a VM from a Tampered Launch Template

A new VM spun up from an attacker-modified launch template/user data/machine image still carries persistence. **Countermeasure:** Compare cloud image ID/launch template version against an approved external catalog, source recipe/signing, bootstrap identity, and cloud IAM. If cloud management trust is compromised, escalate recovery to that layer.

### 19.5. Force-Deleting a StatefulSet Pod Before Fencing the Old Node

When a node is unreachable, the old process may keep writing to storage even after the API object disappears. **Countermeasure:** Fencing/CSI detach, application quorum, DB recovery, and data integrity checks before allowing a new writer. Do not treat PDB as fencing.

### 19.6. Only Deleting the Secret in Kubernetes

An exposed credential may still hold active sessions in cloud, DB, KMS, or external SaaS. **Countermeasure:** Determine credential lifecycle, revoke/rotate at issuer/downstream, reduce RBAC/IAM, audit, and replace workload identity when needed.

### 19.7. “No Alerts” = “Recovery Complete”

Collectors/host sensors/API audit may not yet be active on new nodes or may be dropping data. **Countermeasure:** Check heartbeats, dropped logs, audit policy/backends, detector health, and run non-secret canary tests. Never open sensitive traffic when critical evidence is missing.

### 19.8. “Roll Back to an Old Image” Without Checking Data

An older app may not support migrated DB schemas, or data may have been tampered with. **Countermeasure:** Canary/compatibility tests, DB backup/restore plans, business reconciliation, and roll back only to a **verified safe state**.

### 19.9. Deleting Evidence to Quiet Alerts

Deleting Pods/Nodes immediately can destroy forensic signals; turning off alerts or audit because of noise eliminates coverage. **Countermeasure:** Triage urgency, preserve evidence per IR plan, rate-limit notifications while keeping evidence/retention, and record change tickets and owners.

### 19.10. Ignoring Co-Located Pods and Shared Platform Components

If a Node has a root compromise, co-resident Pods may be affected via host kernel, runtime, CSI, kubelet, and Node IAM. **Countermeasure:** Inventory co-located Pods/volumes/identities/cloud sessions, migrate to a safe pool, and check cluster-wide patterns before concluding scope was a single Pod.

## 20. Sample Response Runbook: Replacing a Workload from a Verified Artifact

The runbook below outlines **action sequence and verification criteria**. Do not execute as a production script; every containment/destroy/credential rotation decision requires authority and approval per incident policy.

### 20.1. When to Activate

- App suffers RCE or malware is detected running inside a Pod.
- Image digest/release fails to match the catalog or no longer meets vulnerability policy.
- Workload API/cloud credentials may have been exposed.
- Anomalous runtime behavior/egress indicates process/container persistence.
- Security owner decides all old Pod instances must be eliminated.

### 20.2. Roles and Input Data

~~~text
Incident ID / commander:
Service + namespace + owner:
Time window UTC + suspected compromise start:
Affected workload controller(s) + Pod UIDs + imageIDs:
Node(s) + node pool + trust tier:
Source commit / CI run / builder ID / OCI digest / signatures:
SA + Kubernetes RBAC + cloud workload identity:
Secret/PVC/CSI/IAM / data sensitivity:
Evidence owner / storage / allowed forensic scope:
Approved candidate release digest:
Storage migrations / cleanup + recovery point:
SLO, traffic routing and max allowed outage:
Approval for containment/deploy/rollback:
~~~

### 20.3. Execution Procedure

1. **Triage and scope:** Use app/runtime/host logs, API/cloud audit, and image provenance to determine affected Pods/Nodes/identities. Do not assume root cause merely because a deployment happened around the same time.
2. **Preserve evidence:** Collect Pod UID/PodSpec/imageID, audit records, Node/CRI signals, network/registry events, and workload traces within authorized boundaries. Record chain of custody, clock skew, and missing gaps.
3. **Containment:** Based on the threat model, restrict egress/ingress and credentials, pull traffic away from suspected Pods, or isolate the Node. Evaluate whether a running Pod needs to be kept for forensics or stopped immediately.
4. **Assess source:** Halt use of compromised tags/builds/releases. Verify candidate digest, signer identity, build provenance, source approval, SBOM/vulnerability policy, and registry trust.
5. **Check node:** Is there evidence of host compromise? If yes, **run the node runbook** before placing new workloads. If no, evaluate the node pool, Node IAM, monitoring health, and placement.
6. **Identity/data:** Rotate/revoke suspect credentials, inspect Secret mounts, cloud STS, DB/API roles, PVC integrity, and data changes; avoid reusing compromised identities.
7. **Prepare deployment:** Render manifests/canary and run admission/static policy tests; verify SecurityContext/RuntimeClass/NetworkPolicy/StorageClass and DB migration/backup plans.
8. **Deploy from approved source:** Audited CI/GitOps or break-glass workflow using an immutable image digest and protected release commit; never deploy manually from a laptop or unverified registry path.
9. **Validation:** Check new Pod UID/imageID, placement in a verified node pool, readiness, errors/latency, data consistency, identity/egress, logs/alerts, API audit, and negative policy tests.
10. **Cutover/closure:** Open traffic only when hard gates PASS; maintain monitoring for the defined window, keep a rollback target that is **also verified safe**, and record evidence results and action items.

### 20.4. Assigned Verification Sources

| Check | Owner | Acceptable Evidence |
| --- | --- | --- |
| Image/commit signed provenance | Supply chain/DevSecOps | Verification report with trust roots/identity/digest |
| PodSpec/admission | Platform/Security | Rendered config, denied unsafe manifest test, live spec |
| Cloud/SA identity | IAM/Security | RBAC/STS/Secret rotation audit, least-privilege test |
| Node runtime | Platform/Cloud | Node image catalog, bootstrap, host/guest kernel/CRI, provider metadata |
| Storage/backend | DB/data owner | Snapshot consistency, writer fencing, integrity tests |
| Availability | App/SRE | Readiness, functional smoke, SLO metrics |
| Detection coverage | Security monitoring | Collector health, audit records, runtime alerts |

**Runbook complete** means owners have supplied sufficiently trustworthy evidence, not merely “Pod Running” or “incident ticket Closed.”

## 21. Sample Response Runbook: Suspected Compromised Node

**Replacing a node from a verified source** can affect many Pods, StatefulSets, and cloud infrastructure. No single generic shell command sequence is safe across every provider, CSI version, or managed Kubernetes architecture; use an approved cloud/platform-specific procedure.

### 21.1. Phase 1 — Determine Scope and Trust Level

1. Inspect host security alerts/evidence from the Node, CI/node image provenance, kubelet/CRI logs, cloud API audit, image digests, and Node object audit logs.
2. List potentially affected co-located Pods/ServiceAccounts/Secrets/volumes/credentials and other node pools/clusters using the same image/template.
3. Determine which forensic sources remain trustworthy if the host was compromised; avoid relying solely on `kubectl describe node` or local logs an attacker could tamper with.
4. Lock in approved containment levels: network/IAM isolation, stopping workloads, cordon/drain, shutdown/fencing, and emergency availability trade-offs.

### 21.2. Phase 2 — Containment and Evidence Preservation

1. Assess **cloud/registry/network egress paths** and vulnerable data/tenant zones; apply cloud/network quarantine from a sufficiently trusted control plane when needed.
2. Set the node unschedulable to prevent additional workloads, but **do not call this isolation**; existing processes can still operate.
3. Preserve forensic materials via platform tools/procedures, recording acquisition provenance, hashes/access/retention; minimize token-bearing data.
4. If the data plane has writers, coordinate with the DB/storage owner to **fence the old node** before allowing a replacement writer.
5. Investigate node IAM, kubelet certificates, bootstrap tokens, CNI/CSI credentials, and mounted workload tokens; execute revocation/rotation via respective issuers.

### 21.3. Phase 3 — Remove Untrusted Nodes

Once approved:

- Use managed node pool/ASG/infra orchestration to drain/terminate/quarantine per provider mechanics; avoid root “cleanup” operations on the host.
- When a Node is unreachable, **do not force-delete StatefulSet/DB Pods** before having evidence the node is fenced.
- Revoke cloud instance permissions, restrict Node API identity per policy, and inspect CSR/certificate trust.
- Never reuse the root disk, bootstrap user data, mutated CNI config, or credential cache from a suspected compromised Node as a source for a new Node.
- Retain exceptions/Security evidence per retention policy; never delete logs/audits to make dashboards look “clean.”

### 21.4. Phase 4 — Provision a New Node from a Sufficiently Independent Trust Root

1. Security/Cloud verifies the approved golden image/AMI/OS build recipe, signatures/attestations where supported, kernel/kubelet/CRI/CNI/CSI, and security sensors.
2. Verify launch template/node pool version, cloud IAM, instance metadata settings, KMS, and boot user data against reviewed IaC/Git.
3. Create a **new Node with fresh identity/bootstrap credentials**, never cloning a suspected compromised node's kubeconfig.
4. Read health/runtime details from trusted providers/agents and cross-check against the Node object; if attestation is available, validate measurements against policy.
5. Assign protected node labels/taints and enable scheduling only after required controls PASS.

### 21.5. Phase 5 — Reintroduce Workloads and Prove Safety

- Reschedule/redeploy **from signed/pinned known-good images** and approved GitOps manifests.
- Verify Node and workload identities, Secret mounts, PSS/PSA, runtime handlers, and egress/storage.
- For persistent volumes: verify old writer fenced, CSI attach/detach, DB leader/quorum, and integrity/backups.
- Check app readiness, customer transaction consistency, latency/throughput, Node capacity, and log/security sensor health.
- Monitor the new Node and other Nodes in the same pool to catch root causes residing in shared images/CI.
- Document the incident record: Node instance/image IDs, launch template, rotated identities, recovered workloads, remaining risks, and gaps.

### 21.6. Stop Conditions for Node Replacement

**Do not proceed with cutover** if:

- The approved node image catalog/CI signer/launch template remains under attacker control;
- You cannot prove the old node has stopped being able to write data where split-brain risk exists;
- The new node reuses old credentials or has unverified IAM;
- Missing admission/security agents/logging constitutes a critical coverage gap;
- Stateful data has unknown integrity while the workload expects to perform new writes;
- The node lacks capacity or required RuntimeClass/CSI/NetworkPolicy are not functioning.

Keep the service in a **controlled degraded/fail-closed state** if necessary; never force Pods onto an unverified node just to make availability charts look good.

## 22. Recovery Metrics and Evidence Must Be Distinct

### 22.1. Operational Metrics

| Metric | Meaning | Interpretation Caveat |
| --- | --- | --- |
| MTTD | Mean time to detect an incident | Depends on when compromise start time is established |
| MTTC/containment duration | Time from detection to impact limitation | Simple cordon does not equal containment |
| MTR/MTTR | Time to restore service | Service Ready does not equal trust restored |
| Time-to-trusted-artifact | Time to verify/rebuild a sufficiently trusted image | Do not shorten by skipping signature/provenance |
| Time-to-trusted-node | Time to verify/provision a compliant baseline node | Requires image/identity/attestation evidence |
| Credentials revoked | How many issuers/roles/sessions were handled | Counting “deleted Secrets” is insufficient |
| Workloads moved to safe pool | Count of replaced and verified Pods/Nodes/tenants | Do not count Pods running on a compromised Node |
| Data restore integrity | Checksum/DB consistency/reconciliation results | Snapshots may harbor persistence |
| Security alert coverage | Audit/runtime/cloud logs adequately covering post-rebuild | No alerts does not prove healthy |
| Repeat compromise rate | Reappearance of IOCs after recovery | Root cause may lie in build/CI/control plane |

### 22.2. Comparing Three Milestones to Record

~~~text
T0: First suspected compromise time (range / uncertainty)
T1: Harm contained / credentials and network exposure limited
T2: Verified artifact + node/identity/data trust gates passed
T3: Customer service fully restored and monitored

T1 may precede T2, and T3 does not automatically imply T2.
If T3 precedes T2, explicitly record the duration the service operated
in degraded/exception mode and who accepted the risk.
~~~

Separating **restoring availability** from **restoring trust** prevents operations teams from closing incidents just because dashboards turned green again.

### 22.3. Post-Incident Regression Tests

- A modified mutable image tag must fail policy or be caught before release.
- A signature with a signer identity outside the allowlist must be rejected.
- A quarantined vulnerable digest must not be reintroduced by GitOps/rollback.
- PSA Restricted must deny privileged/hostPath Pods in canary tests.
- Sensitive workloads must not schedule onto Nodes lacking protected trust labels/handlers.
- Nodes lacking CNI/CSI/security agents or attestation must fail closed when policy requires.
- Untrusted old node credentials/SA/cloud sessions no longer retain expected permissions.
- Stateful recovery must pass data consistency/fencing tests and create no dual writers.
- Audit/collector outages must trigger coverage alerts rather than silently dropping detections.

**Do not attempt real container escapes or read real Secrets** to “verify” recovery. Use negative authorization/admission tests, dummy credentials, and synthetic audit events as appropriate, combined with owner-supplied control/forensic evidence.

## 23. Acceptance Checklist Before Closing the Recovery Phase

| Category | PASS Criterion | Evidence to Record |
| --- | --- | --- |
| Incident ownership | Commander, Severity, timeline, scope, and owners assigned | Case ID, decisions/approvals |
| Evidence preservation | Pod UID/imageID, runtime/host/API/cloud logs collected within authority | Chain of custody, queries, hashes |
| Attack hypothesis | Clear root cause or explicitly open hypotheses/risks | Incident summary and unknowns |
| Containment | Harm pathways restricted across appropriate trust boundaries | Network/cloud/IAM/admission audit |
| Release source | Git branch/commit/review verified trustworthy | Signed approval/PR/commit evidence |
| Build provenance | Builder/workflow/materials have appropriate attestations | CI/release verifier report |
| OCI identity | Immutable digest used, not just `:stable` or `:latest` | Approved digest + platform manifest |
| Signature | Signer identity/trust roots/issuer verified | Verify result, trust policy version |
| SBOM and CVE | Components/vulnerability policy satisfied, exceptions reviewed | SBOM+scan decision at recovery time |
| Registry integrity | Push/pull/retag rights and artifact source protected | Registry audit, immutable policy |
| Signing compromise | Key/CI builder/registry credentials investigated and addressed | Revoke/reissue attestations and ticket |
| Deployment config | Controller template/rendered manifests approved | GitOps commit + manifest hash |
| Pod security | Non-root, dropped caps, no privileged/hostPath/socket | PSA/CI/admission negative tests |
| Workload identity | New SA/RBAC/cloud IAM or least privilege verified | Token/IAM/STS audit, permission tests |
| Secrets | Potentially exposed credentials rotated/revoked at exact issuer | Secret manager/KMS/DB confirmations |
| Network controls | Egress/ingress/mTLS/metadata access appropriate | NetworkPolicy/CNI/cloud flow tests |
| Storage and data | PVC/CSI/DB/backups free of persistence/corruption | Data owner integrity/recovery report |
| Quarantine Node | Suspected compromised node receives no workloads/traffic | Cloud/network controls; not merely cordon |
| Old writer fencing | Old Node/Pod cannot write data prior to cutover | Provider/CSI/DB fencing evidence |
| Golden image | Image ID/recipe/version from approved builder, patched | Cloud/node image catalog provenance |
| Launch template | Node pool/IaC/user data untampered | Template version + independent approval |
| Node bootstrap | Kubelet/node identity/CSR/IAM do not reuse compromised keys | Auth/cloud evidence |
| Node software | Kernel/CRI/kubelet/CNI/CSI/LSM/monitoring match baseline | Inventory + security health |
| Node trust label | Placement labels/taints from trusted source | Node policy/NodeRestriction review |
| Capacity/PDB | Nodes/resources sufficient for safe rollout/drain | Replica availability, PDB/eviction check |
| Stateful compatibility | Quorum/leader/DB schemas and PV modes correct | Restore drill, WAL consistency |
| Readiness | Smoke tests + business transactions pass | Application test reports |
| Runtime observation | New Pods match expected Node, imageID, Pod UIDs, and security controls | Pod status, registry/admission correlation |
| Observability | App/CRI/host/cloud/API audit actively collecting right data | Collector health, source coverage tests |
| Incident detection | IOC/rule/tamper/compromised digest detected/blocked | Regression results |
| Rollback target | Verified safe rollback or fail-closed path available | Release catalog and runbook |
| Post-cutover monitoring | Canary/SLO/error budget and monitoring window active | Dashboards/owner acknowledgements |
| Exceptions | Approval, scope, expiry, and compensating controls recorded | Risk acceptance ticket |
| Final sign-off | Security/SRE/App/Data owners confirm all hard gates met | Signed incident recovery record |

**If a critical hard security gate is UNKNOWN, never fill in PASS.** Recovery may proceed in **degraded/conditionally accepted** mode, provided the residual risk and approver are explicitly documented. Never treat the checklist table as evidence if underlying data sources have not been collected.

### 23.1. Distinguishing Outcomes Across the Labs

| Lab | Positive Evidence | Negative Evidence | What It Does Not Prove |
| --- | --- | --- | --- |
| A — local hash | Original file matches checksum | Modified manifest mismatches | Signer/CI/OCI artifact is trusted |
| B — `kind` rollout | Deployment has two Ready Pods, new UIDs | No old UID remains after template update | Sandbox image tag carries a signature |
| C — `kind` drain | Pods rescheduled off worker, PDB respected | No app Pods left on drained worker | Node was rebuilt or quarantined |
| D — offline node gate | Good candidate PASSes synthetic policy | Unsafe candidate FAILs on source/identity/fencing | Real cloud attestation/fencing |
| E — read-only inventory | Captures desired image vs. imageID, Node info/limits | Does not equate Node Ready with signed golden image | Security/control-plane is completely clean |

## 24. Self-Assessment Questions and Interview Scenarios

### 24.1. Questions

**Q1.** Why is `kubectl delete pod` insufficient to remove malware when an image tag has been swapped?

**Q2.** What does an OCI digest guarantee, and what does it **not** guarantee?

**Q3.** Does signature verification PASS mean the image has no vulnerabilities/zero-days?

**Q4.** What factors besides a signature must be checked before treating an image as known-good?

**Q5.** Why is a user-provided release annotation like `verified-by-release-gate` not provenance evidence?

**Q6.** A CI signing key is suspected compromised. Can you re-sign the image with the old key to restore trust?

**Q7.** Distinguish `cordon`, `drain`, cloud/network quarantine, and instance fencing.

**Q8.** Why doesn't cordoning stop an attacker from using egress/credentials on a compromised Node?

**Q9.** When a Node loses connectivity, why can force-deleting a StatefulSet Pod cause split-brain?

**Q10.** Does Kubernetes `ReadWriteOnce` guarantee that only one single Pod can write to a PVC?

**Q11.** A new node has `Ready=true`. Why does that still fail to prove the node comes from a trusted source?

**Q12.** Why can spinning up a VM from an attacker-modified launch template lead to reinfection?

**Q13.** Does `kubectl delete node` automatically revoke all kubelet certificates, cloud roles, and tokens?

**Q14.** Why doesn't a copied ServiceAccount JWT automatically become invalid across all systems when the Pod is deleted?

**Q15.** What sources help determine which image a new Pod is actually running?

**Q16.** When a Kubernetes Deployment rollout succeeds, can you skip smoke/security/data validation?

**Q17.** If a new app runs on an old node suspected of root compromise, what remains at risk?

**Q18.** Can an image with an SBOM and a PASS scan skip signature/provenance checks?

**Q19.** Why might a backup snapshot taken after the compromise time not be a clean recovery point?

**Q20.** Why can rolling back to an older app version cause database errors even if that version is signed?

**Q21.** In Lab A, if an attacker can modify both the release manifest and the checksum file, does hash verification still prove source authenticity?

**Q22.** In Lab B, does the Pod UID changing after a rollout prove the image was patched/CVEs fixed?

**Q23.** In Lab C, does Pods running on the remaining worker prove the old node is fenced?

**Q24.** In Lab D, is `attestation_checked: true` the output of a trusted verifier or a string entered by the lab user?

**Q25.** A Node source is properly signed, but the cloud account managing launch templates was compromised. How should scope be handled?

**Q26.** When should a team accept degraded/fail-closed recovery rather than immediately restoring 100% traffic?

**Q27.** Why must the CI/GitOps controller and admission policy be checked during recovery?

**Q28.** Is “no more security alerts after rebuild” enough to close an incident?

**Q29.** Distinguish `availability restored` from `trust restored`.

**Q30.** With a node root compromise, what resources besides Pods on that node must be assessed for impact?

### 24.2. Suggested Answers

1. The controller may create a new Pod from the same swapped tag or the same vulnerable digest; a trusted artifact and updated manifest/policy are required.
2. A digest identifies OCI artifact content when properly resolved; it does not prove signer, builder, vulnerability-free status, or node trust.
3. **No.** A signature proves cryptographic identity/claims checked by the verifier, not all security properties of the code.
4. Git approval, builder/provenance, trust roots, digest, SBOM/CVE/malware policy, registry/access, Kubernetes manifest/IAM, and Node trust.
5. Annotations can be arbitrarily set by the deployer; they are metadata, not cryptographic verification from an independent source.
6. **No.** The signer must be revoked/rotated and a trusted builder/release chain re-established.
7. Cordon blocks scheduling most new Pods; drain evicts Pods; quarantine restricts network/IAM; fencing ensures the old host/writer can no longer operate/write data per provider mechanics.
8. Cordon does not stop running processes, block network/host APIs, or strip the cloud instance role.
9. The API may lose visibility into an old process still running and writing storage, then start a new writer elsewhere; fencing/quorum/CSI/storage checks are required.
10. **No.** RWO is a node-oriented access mode; multiple Pods on the same node can use it. RWOP has different semantics and requires CSI support.
11. Node Ready is a kubelet health signal; it has not verified image catalog, launch template, firmware/kernel/CRI, credentials, or boot attestation.
12. The new node replicates the same bootstrap/malicious image/user data; a trusted external image recipe/catalog/IaC/approval is needed.
13. **Not necessarily.** Deleting a Kubernetes object does not automatically invalidate all x509 certs/STS/sessions/issuers; separate credential/CA/IAM procedures are required.
14. Tokens/sessions may have been copied and remain valid per issuer/audience/TTL/authorization or external federation; scoped revocation/rotation and audit are required.
15. Desired Deployment/Pod spec, live Pod `status.containerStatuses[].imageID`, registry digest/manifest, signed release records, and node/CRI provenance from sufficiently trusted sources.
16. **No.** Rollout only confirms controller availability per criteria; it has not proved image security, IAM/data integrity, or business behavior.
17. The host can read/manipulate runtime, credentials, network/volumes, and new processes; a trusted node pool or rebuild is required.
18. **No.** SBOM/scans and cryptographic identity complement each other; build/release sources still require verification.
19. The snapshot may retain malware/persistence or tampered data; timeline/integrity checks and legitimate transaction replay are needed.
20. Migrated DB schemas/data may not be backward compatible; migrations, backups/restore, functional correctness, and reconciliation must be checked.
21. **No.** An attacker can recompute the checksum of a modified manifest; trusted external digests/signatures/provenance are required.
22. **No.** In Lab B the image did not change; new Pod UIDs only prove the controller created new instances.
23. **No.** Drain/scheduling does not shut down the host/network or prove the old writer is gone.
24. It is a simulated value in the lab JSON; real attestation requires a trusted verifier, measurement/policy/nonce, and appropriate trust root.
25. Escalate scope to management/cloud account trust rather than simply scaling node pools; inspect IAM, IaC, image catalogs, and independent sources.
26. Whenever artifact signer/build, Node source, credential revocation, old writer fencing, or data integrity fails a hard gate; explicit risk approval is required.
27. They may have been altered by an actor to recreate untrusted Pods or bypass image/security policies, causing recovery to repeat the compromise.
28. **No.** Sensors/API audit may be losing data or the attacker paused activity; verify telemetry health and run post-recovery security tests.
29. Availability restored means customers can use the service per SLO again; trust restored means code/node/identity/data/policy sources have been verified within incident scope.
30. Co-located Pods, ServiceAccounts/Secrets, node/kubelet/cloud credentials, CSI/PVC/data, CNI/runtime, registry, IAM, and cluster/control plane depending on evidence.

### 24.3. Scenario Exercise: Recovery in a Multi-Tenant Cluster

**Simulated scenario, no real systems:** Cluster `training-shared` has a node pool running CI jobs triggered by external pull requests. One node is running a CI job, a customer-data-processing Pod, and a log agent DaemonSet. The team detects:

~~~text
09:00:05  Runtime sensor: unexpected process from untrusted CI job
09:00:08  Host logging: attempt to interact with container runtime socket
09:00:14  Cloud audit: node instance role invoked from unusual network path
09:01:00  Kubernetes Event: CI Pod enters CrashLoopBackOff
09:02:15  API audit: ServiceAccount token used for list Pods in same namespace
09:03:00  SRE: kubectl get node shows Ready=true
09:04:30  GitOps: current app still references registry/team/app:stable
09:05:00  Registry audit: tag stable moved to a new OCI digest
09:06:00  Storage: shared PVC currently attached to suspected node
09:07:00  Security: no independent evidence that CI signer was compromised
~~~

**Learner tasks:**

1. Distinguish **observed**, **inferred**, and **unknown**. Which evidence suffices to suspect Node risk without yet proving the host kernel is compromised?
2. Given Node Ready=true, can a new sensitive data-processing Pod be placed on it?
3. Does cordon stop the Node role from calling cloud APIs or socket processes from running? What additional containment is needed within authority?
4. If a shared PVC is currently attached to the Node, what must be verified **before** using a new writer?
5. To redeploy `app:stable`, what additional artifact evidence is needed to know the digest/signer/build are approved?
6. Since there is no evidence of CI signer compromise yet, can trust roots and attestation checks be skipped?
7. Which identities must be reviewed/rotated if potentially exposed?
8. If the cloud image/launch template resides in an account whose write permissions haven't been audited, should you scale up a new node in the old pool and consider it a safe rebuild?
9. How do you use API audit/runtime/cloud logs to assess co-located Pods on the same Node and activities within the incident window?
10. Propose **GO/NO-GO** criteria for traffic cutover, SLO recovery, and security trust restored.

**Guiding answers:** Runtime socket/host alerts and unusual cloud instance role usage raise severe Node suspicion, though forensics/metadata trust are needed to confirm host compromise scope; Node Ready does not prove safety. Do not schedule sensitive Pods onto the suspected node; isolate network/credentials and preserve evidence. Verify fencing/CSI detach/DB quorum before starting a new writer; do not casually force-delete. The moved `stable` tag must be resolved to a digest and verified against release signer/provenance and build source. Absence of evidence of signer compromise does not mean the signer is guaranteed safe; policy verification is still mandatory. Review Node IAM, kubelet, workload tokens, CSI/registry, signing/CI, and downstream sessions per exposure. If management plane trust remains unknown, a new node pool is insufficient for GO. Cutover proceeds only after source, identity, node placement, data integrity, readiness, audit/monitoring, and rollback gates are confirmed by their owners.

### 24.4. Sample Incident Shift Handover Form

~~~text
INCIDENT: IR-TRAINING-NODE-009
STATUS: CONTAINED / RECOVERING / TRUSTED_RECOVERY / UNKNOWN
First evidence time UTC:
Incident commander / Security / SRE / Cloud / DB owner:
Affected tenants, workloads, Pods, Nodes and data:
Trust boundaries suspected affected:
Source artifacts and signer / image digests:
Old node quarantine and storage fencing evidence:
New node image / launch template / kubelet identity:
Credential/session revocation results:
Known-good workload image + GitOps deployment:
Smoke/SLO/data integrity and admission test results:
Forensic evidence location and access controls:
Open unknowns and residual risk:
Next update/owner and change approvals:
Decision: GO / NO-GO / CONDITIONAL WITH RISK ACCEPTANCE
~~~

The handing-over responder must record **evidence and source** for every field; “SRE says the new node is clean” is insufficient without image/launch-template/identity provenance. Never include JWTs, private keys, or raw customer data in the form.

## 25. References

### Kubernetes: Workloads, Nodes, Security, and Storage

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate, revisions, `rollout status`, and controller replacement.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): Pod identity, storage, and lifecycle ordering for stateful workloads.
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions, Eviction API, and PDB.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): preflight/cordon/drain and important limitations.
- [kubectl drain — Command reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/): `--ignore-daemonsets`, timeout, eviction, and local storage flags.
- [kubectl rollout — Command reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/): tracking history/status/undo on controllers.
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): Node objects, kubelet, Ready, and Node conditions.
- [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): kubelet identity, Node authorizer, and NodeRestriction.
- [Kubernetes — TLS Certificate Rotation](https://kubernetes.io/docs/tasks/tls/certificate-rotation/): kubelet certificates and lifecycle.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image names/tags/digests, pulling, and imagePullPolicy.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace enforce/warn/audit.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): baseline/restricted SecurityContext and host boundaries.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity and TokenRequest/bound token concepts.
- [Kubernetes — Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): reducing exposure, RBAC, and Secrets lifecycle.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): access modes, RWOP/RWO, PVC/PV lifecycle.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): CSI snapshot mechanics and limits.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): identifying API actor/verb/objectRef/result when audit is enabled.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): app, node/CRI, log collection/rotation.

### Trusted Artifacts, Node Images, and Incident Response

- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): image manifests, multi-platform image index, and digest structures.
- [Sigstore — Cosign verification](https://docs.sigstore.dev/cosign/verifying/verify/): signing/verifying OCI artifacts and identity/trust conditions.
- [SLSA — Software Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/): build provenance, trusted builders, and supply-chain tampering threats.
- [OpenGitOps — Principles](https://opengitops.dev/): declarative, versioned, immutable desired state, and continuous reconciliation.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): securing images, registries, orchestrators, runtimes, and hosts.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): organizing response, preparation, recovery, and improvement.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): creating and cleaning up Kubernetes sandbox clusters.

**Practical application:** Cloud providers differ in AMI/golden-image/signing mechanisms, managed node groups, instance isolation, volume attachment/fencing, TPM/attestation, and identity rotation. Before production operations, read the **official documentation for your provider, CSI driver, runtime, Kubernetes version, and your organization's incident runbooks**. Never assume a `kind` example can replace forensic/managed-node replacement workflows on real infrastructure.

---

**Key takeaway:** **Replacing a workload or node** during an incident is not just getting a Pod/Node back to `Running`/`Ready`. A trustworthy workflow must verify **image/commit/build/signing source**, **deployment policy**, **node image/bootstrapping**, **IAM/Secret lifecycle**, **network and storage fencing**, **data integrity**, and **security/functional/operational validation**. When host or release pipeline boundaries are suspected of compromise, **isolate and rebuild from a verified independent trust root**, rather than merely restarting/patching in place or falling back to weaker configurations. **GO only when hard gates have evidence; UNKNOWN never automatically becomes PASS**.
