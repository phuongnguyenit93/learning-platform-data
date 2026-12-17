# Classifying Risk to Apply Requirements by Trust Tier

> **Chapter:** Security Governance  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Context:** Container security must span from source code, images, SBOMs, vulnerability scanning, registries, identity issuance, and secrets through Linux limits, Kubernetes policies, runtime monitoring, and incident response. Not all workloads share the same exposure, data, privileges, or potential for harm; likewise, not every image or node reporting "clean" carries **sufficiently trustworthy evidence**. Sound governance means explainable risk classification, checking the quality of trust-tier evidence, enforcing proportional requirements, and recording explicit decisions when prerequisites are unmet.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **inherent risk**, **residual risk**, **impact**, **likelihood**, **exposure**, **trust tier**, **data sensitivity**, and **evidence certainty**.
2. Build a transparent risk classification model with assumptions, inputs, an impact × likelihood matrix, quantitative limits, and override mechanisms for high-impact events.
3. Evaluate trust levels **by entity and evidence**: Git/CI source, image digest/signature/provenance, SBOM, registry, workload identity, Pod config, node/RuntimeClass, data flows, and runtime telemetry.
4. Map classifications into minimum policies and enhanced requirements across CI/CD, admission, Linux `securityContext`, RBAC, Secrets, networking, storage, tenant isolation, monitoring, and recovery.
5. Understand **Pod Security Standards (PSS)**, **Pod Security Admission (PSA)**, policy-as-code, narrow exception issuance, quarantine zones, and fail-closed behavior when critical information is absent.
6. Practice classifying workloads from synthetic data, write positive/negative tests for decision gates, and test PSA on a `kind` sandbox without creating privileged containers.
7. Design approval records, risk owners, separation of duties, exception expirations, acceptance evidence, and re-evaluation triggers on change.
8. Build review checklists for workloads/namespaces/node pools by trust tier, document visibility gaps, and respond when assurance sources degrade.

**Scope and constraints:** classification tier examples in this lesson are a **training model**, not a legal standard or default scoring rubric for every enterprise. Organizations must adapt them to their industry, data, contracts, specific cloud/Kubernetes versions, and real threat model. Offline labs touch no infrastructure; Docker/`kind` labs are strictly for isolated learner-owned environments; read-only exercises require authorized permissions. Never read Secret values, run real `privileged`/`hostPath`, grant `cluster-admin`, relax production security policies, or treat synthetic evidence as live verification results.

## 1. Why Classify Without "Scoring Away Security"?

A web API holding personal data, a CI runner executing unreviewed pull requests, a public image-processing job, and a CNI node agent with host privileges are all "container workloads," yet their risks differ:

- The web API can impact **data confidentiality** and customers if Secrets/DB credentials leak.
- The CI runner executing external code carries **low-trust code provenance** and container-escape/lateral-movement risk, even if it holds no sensitive data itself.
- A batch job processing public data may have low **business impact**, yet still requires a baseline; it must never enable `privileged` simply because it is "low risk."
- CNI/CSI/observability agents sometimes require controlled host access, yet if compromised can impact multiple tenants/Nodes; they need **higher assurance**, never auto-classified safe merely as "system components."

Classification exists to **prioritize controls, set trust boundaries, allocate resources, and guide response**, not to issue permits skipping all hard gates. Minimum baseline principles apply broadly (least privilege, patching, clear image provenance, secrets hygiene, monitoring, incident response) even when a workload is rated low risk.

### 1.1. Key Questions

1. **What are we protecting?** Data, system integrity, critical services, cloud/cluster permissions, tenants, and the supply chain.
2. **Who can affect it?** External users, untrusted PR code, other tenants, insiders, compromised CI/registry accounts, attackers on the Node.
3. **What behaviors can occur?** RCE, token theft, image tampering, privilege escalation, egress/exfiltration, data destruction, DoS, supply-chain compromise.
4. **What evidence is trustworthy?** Git approvals, image digests/signatures with signer identity, provenance, node images/attestation, API audits, runtime sensor health.
5. **Which controls block or reduce impact?** Admission, RBAC/IAM, Linux isolation, sandboxes/Node pools, network/storage controls, detection, and response.
6. **How much residual risk remains and who accepts it?** Decision owner, assumptions, evidence, re-check conditions, and expiration.

### 1.2. Example of a Flawed Decision

A team labels a job executing code from the Internet as "Low Risk" because it reads only public data, then lets it mount `/var/run/docker.sock` on a shared worker. That is an error: **low-sensitivity data** does not make **untrusted executable code** safe. A host runtime socket can grant control over the entire Node and co-located workloads. You must evaluate host-boundary escape potential and blast radius, not data classification alone.

## 2. Seven Concepts That Must Be Distinguished

| Concept | Question | Example |
| --- | --- | --- |
| **Asset criticality** | What loss occurs if the asset is lost? | Payment API tied to revenue transactions |
| **Data classification** | What confidentiality/privacy requirements apply to data? | Public, internal, confidential, restricted |
| **Exposure** | What attacker reachability paths exist? | Public ingress, untrusted payloads, Internet egress |
| **Threat likelihood** | How plausible is the attack scenario? | Known exploited RCE, leaked credentials, tenant code |
| **Impact** | What are the consequences if it occurs? | Data theft, cluster outage, business integrity loss |
| **Trust/assurance** | What evidence exists regarding origin and boundaries? | Signed digest from right signer; verified node image |
| **Residual risk** | After controls, what remains unmitigated? | Zero-days or cloud/registry account compromise |

**Trust is not "absolute safety."** A signed image can still carry CVEs; a Secure Boot node can still run with overly broad IAM; a CI pipeline with provenance whose signing identity was stolen is no longer the same assurance source. Evidence must be judged against the threat model and **the risk of the evidence source itself being compromised**.

### 2.1. Inherent vs. Residual Risk

**Inherent risk:** the risk of a scenario before accounting for deployed mitigating controls.  
**Residual risk:** the risk remaining after verifying the effectiveness of those controls, including **blind spots**, misconfigurations, third-party dependencies, and control-bypass potential.

For example, a CI runner executing untrusted code has high inherent risk; after moving to an ephemeral sandbox on an isolated Node pool with no cluster/cloud credentials and strict egress, risk may decrease. Never award risk-reduction credit merely because a policy **was written** without verifying CNI/`RuntimeClass`/identity/sandbox enforcement.

### 2.2. Evidence Trustworthiness Differs from Evidence Completeness

- **Right source, incomplete scope:** Cosign verifies the image signer, yet does not tell whether zero-day risk exists or verify the Node or ServiceAccount.
- **Multiple sources sharing a compromised root:** Git, CI status, and signature coming from the same compromised account do not form three independent pieces of evidence.
- **Recent timestamp without verification:** Node `Ready` and Pod `Running` do not prove the node/image is clean.
- **No alerts seen:** could be caused by a missing log agent/audit backend or a disabled detection rule.

Every "trusted/verified" verdict must specify **subject, specific claim, evidence, verifier, timestamp, and trust root**; never stamp a blanket "trusted" label across an entire cluster.

## 3. Data Classification and Business Impact

### 3.1. Four Training Data Tiers

| Tier | Description | Example | Principle |
| --- | --- | --- | --- |
| D0 — Public | Intentionally public | Published images/metadata | Does not permit arbitrary code execution |
| D1 — Internal | Internal use only | Sanitized operational logs | Requires access controls and retention |
| D2 — Confidential | Business secrets or protected personal data | Customer records, billing metadata | Encryption/least privilege, limited sharing |
| D3 — Restricted | Highly sensitive data or extreme-impact privileges | Signing keys, KMS admin, regulated critical data | Strong segregation, approvals, elevated monitoring/response |

These are **lesson labels**, not any organization's official classification standard. GDPR, HIPAA, PCI DSS, local laws, or contracts may add obligations and scope; never infer compliance merely from assigning D2/D3. Secrets such as tokens/private keys normally follow dedicated policies and must stay out of logs/manifests.

### 3.2. Impact Must Consider CIA and Blast Radius

**Confidentiality:** exposure of credentials, PII, tenant/customer data.  
**Integrity:** tampering with images/DBs/transactions, modifying policies, forging artifact signatures.  
**Availability:** loss of compute, storage, cluster control plane, or entire services.  
**Blast radius:** single Pod, namespace, tenant, Node pool, cluster, cloud account, or downstream supply chain.  
**Obligations:** contracts/SLOs, regulations, incident reporting duties, and recovery costs.

A D0 workload carrying a `RoleBinding` allowed to edit `clusterrolebindings` has **very high impact** due to its privileges—never rated low merely because its input data is public.

### 3.3. Defaults Do Not Erase Verification Duties

Newly created objects lacking an owner or data classification must never default to D0 or "low risk." Record **`UNKNOWN`** and block sensitive deployment paths until ownership, classification, and permissions are verified. For rapid development, use an isolated sandbox namespace, zero-privilege ServiceAccount, synthetic data, and minimal networking.

## 4. Trust Tier Classification by Evidence

A trust tier reflects **verified assurance at a trust boundary**, not praise for a vendor or engineering team.

### 4.1. Reference T0–T3 Model

| Tier | Conditional Definition | Example Evidence | Default Decision |
| --- | --- | --- | --- |
| **T0 — Unknown/Unverified** | Source, signer, or runtime boundary unidentified, or source shows signs of compromise | `latest` image from arbitrary registry, node of unknown image/identity | Blocked from sensitive production; evaluate only in quarantine/sandbox |
| **T1 — Identified** | Has owner, source, and version; checked minimum baseline yet lacks full assurance | Image from approved registry with immutable digest; CI/source identified without full attestation | Suitable only for low-blast-radius workloads with strict privilege separation |
| **T2 — Verified** | Complete policy-compliant chain of evidence across source/build/digest/signature, security config/node identity, and runtime/monitoring checks | CI provenance, allowed signer, SBOM/scan gate, restricted Pod, managed node pool | Eligible for workloads requiring enhanced controls once risk gates PASS |
| **T3 — High assurance** | Meets T2 plus specialized isolation/identity/integrity/monitoring per asset requirements | Independent trust roots, dedicated hardened pool, strong IAM/data controls, attestation where platform supports | Reserved for critical assets; still requires threat monitoring and response |

**Attestation technology is not mandatory for every T3** if the platform does not support it; when policy requires attestation and none exists, record a control gap and **`NO-GO`/authorized exception** rather than calling the Node T3. Any attestation used must also verify verifier/measurements/nonce/trust roots rather than trusting a boolean label.

### 4.2. Trust Tiers Are Not Permanently Attached to Images or Pods

An image digest verified as T2 at release time can change status:

- Signing key/CI builder compromised → **downgrade assurance** of related releases and investigate scope.
- Actively exploited CVE disclosed → **risk rises** even though digest and signature are unchanged.
- Pod receives a new Secret/`cluster-admin` → image provenance trust is unchanged, yet **exposure and residual risk** increase.
- Node pool loses runtime sensor/attestation or is suspected compromised → **runtime boundary** assurance drops, even if the container image remains signed.

Therefore systems need separate dimensions (artifact, deployment config, workload identity, node/runtime, data controls, telemetry) and enforce **minimum required assurance** and hard gates per use case. Never average scores to hide a missing critical component.

### 4.3. Example Assurance Vector Instead of a Single "Trust Score"

~~~yaml
workload: billing-api
environment: training
assurance:
  source_build: T2
  image_signature: T2
  pod_policy: T2
  node_runtime: T1
  workload_identity: T2
  data_protection: T3
  monitoring: T2
decision:
  required_minimum: T2
  outcome: NO_GO
  reason: node_runtime_below_required_assurance
~~~

This is a **lesson record template**, not a built-in CRD or `AdmissionPolicy`. Core point: five components at T2/T3 **cannot compensate** for a Node runtime at T1 when the use case mandates minimum T2.

## 5. Concrete Risk Classification Model and Its Limits

### 5.1. 4×4 Impact × Likelihood Matrix

The experimental model uses two axes from 1 to 4:

**Impact:** 1 = local/minimal disruption; 2 = small service/team; 3 = sensitive data/system or multiple tenants; 4 = critical asset, cluster/cloud/supply chain, or severe consequences.  
**Likelihood:** 1 = difficult given verified controls; 2 = plausible; 3 = straightforward given exposure/weak controls; 4 = present or readily exploitable per evidence. This is a triage ordering, **not statistical probability**.

| Likelihood ↓ / Impact → | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| 4 — Very High | 4 (R2) | 8 (R3) | 12 (R4) | 16 (R4) |
| 3 — High | 3 (R1) | 6 (R2) | 9 (R3) | 12 (R4) |
| 2 — Medium | 2 (R1) | 4 (R2) | 6 (R2) | 8 (R3) |
| 1 — Low | 1 (R1) | 2 (R1) | 3 (R1) | 4 (R2) |

Demo convention for `score = impact × likelihood`: R1 = 1–3; R2 = 4–6; R3 = 7–9; R4 = 10–16. **Never copy these thresholds directly into an enterprise.** Impact/likelihood are often non-linear, and rare high-consequence events must never be minimized; hard overrides are mandatory.

### 5.2. Hard Overrides Must Beat the Score Table

Never let a low score bypass these conditions:

- Workload or Node shows evidence of **ongoing compromise**.
- Artifact has unverified source/signer or CI/key suspected compromised.
- Requests `privileged`/`hostPath`/runtime socket outside approved platform exceptions.
- Identity granted cloud admin, Kubernetes `cluster-admin`, or bulk Secret read access.
- Unreviewed tenant code co-located inside boundaries holding sensitive data/credentials.
- Logs/audits/control plane losing critical data where detection is required.
- Safety/legal/contractual obligations demanding stricter controls.

These are **fail-closed policies or escalations**, not adding points and averaging. When evidence is insufficient, record `UNKNOWN`—never fake `likelihood=1` to get R1.

### 5.3. Risk by Scenario, Not Just Workload Name

A single workload can encompass multiple scenarios:

| Scenario | Impact | Likelihood | Illustrative Rating |
| --- | --- | --- | --- |
| Public image-conversion job stopped for 5 minutes | 1 | 2 | R1 |
| Public web service hits RCE via dependency with public PoC | 3 | 3 | R3 |
| External PR CI runner mounts runtime socket on shared Node | 4 | 4 | R4 + hard override |
| ServiceAccount with broad namespace Secret access leaks token | 4 | 3 | R4 |
| Internal exporter with read-only metrics and zero secrets | 2 | 2 | R2 |

Use the **highest relevant risk scenario** to drive hard controls; aggregate views can still summarize impact and business portfolio, provided averaging never hides an R4 scenario.

## 6. Mapping Classifications into Enforceable Security Profiles

### 6.1. From Two Dimensions to a Decision

Decision workflow:

1. **Confirm environment and owner:** production, staging, sandbox, real vs. fake data; identify the accountable team.
2. **Enumerate risk scenarios:** assets, data D0–D3, external exposure, untrusted code, privileges, multi-tenancy, likelihood, and impact.
3. **Assign R1–R4:** by scenarios and overrides; never omit unknowns.
4. **Assess T0–T3 assurance per trust boundary:** source/build, image, Pod policy, identity, Node/runtime, data, and monitoring.
5. **Apply matching profile/hard gates:** if minimums are missing, `NO-GO`, or evaluate inside an isolated sandbox; never "raise trust scores" by assertion.
6. **Evaluate residual risk:** credit risk reduction only for tested, active controls; risk owner approves.
7. **Monitor and re-evaluate:** on changes, new CVEs, token exposure, Node image drift, data classification shifts, or exception expiry.

### 6.2. Four Illustrative Profiles

| Profile | Example Scope | Typical Requirements | Key Rule |
| --- | --- | --- | --- |
| **G0 — Quarantine/Experiment** | Unverified T0 code/artifacts, untrusted CI jobs | Synthetic data, empty/minimal credentials, isolated ephemeral runners/Node pools, no routes to production | Never "relax" Node security just to let an unfamiliar job run |
| **G1 — Baseline controlled** | R1–R2 production workloads with owner and policy-minimum evidence | Reviewed source, immutable image, restricted Pod controls, least privilege, logs, admission | Never allow T0 sources into production |
| **G2 — Enhanced** | R3, D2, public ingress, significant multi-tenant exposure | Verified digest/signature/provenance, strict identity/egress, dedicated security monitoring, strong policies/reviews | Requires evidence across every critical trust boundary |
| **G3 — High assurance/critical** | R4, D3, supply-chain signing, high-impact operators, or untrusted code with host blast radius | Strong separation/sandbox or dedicated hardened pool, high-assurance identity/keys, strict approval, independent monitoring, fail-closed gates | Without required assurance, grant no production access |

**G0 is not "low risk."** It is a **quarantine profile for insufficiently trusted sources**. An untrusted job may be R4 yet mandate G0 isolated execution until deployment paths are verified or blast radius is bounded. A platform agent with host capabilities may require G3 even if running a single container.

### 6.3. Illustrative R–T–G Crosswalk Table

| Use Case | Risk | Available Evidence | Recommended Action |
| --- | --- | --- | --- |
| Public image processing, reviewed source, Pod has no secrets | R1–R2 | T2 source/image/policy, T2 node | G1, routine monitoring and patching |
| Production API with PII, external ingress | R3 | T2 artifact, T2 policy/IAM, T1 node | **`NO-GO`** for prod until Node meets controls; do not average |
| Public PR CI runner executing untrusted code | R4 | T0 code, T3 verified sandbox/Node | G0 strong isolation; code is still untrusted |
| Registry signing/CI release controller | R4 | T3 signing/CI, T2 host, logging gap | **`NO-GO`/critical gap**; remediate host/audit assurance per policy |
| Internal metrics exporter with accidental admin rights | R4 via privilege override | T2 image, over-privileged IAM config | Revoke excess privileges; do not treat as G1 just because internal |

**There is no universal standard saying R3 always requires T2 or R4 always T3.** This table is a practice decision policy; organizations define mandatory controls based on law/criticality, assurance gaps, and technical feasibility. When requirements cannot be met, require a risk-owner decision and tested alternatives rather than redefining tiers.

## 7. Baselines Are Not Waived by Low Risk

A minimum profile for containerized application workloads (barring reviewed platform exceptions) typically includes:

- **Build:** protected source/branches, appropriate dependency pinning, CI identities without long-lived credentials, reproducible/verifiable provenance when required by policy.
- **Image:** minimal base selection, no embedded Secrets, CVE scans and SBOMs, explicit versions/digests, registry ACLs; never use `latest` as evidence.
- **Registry:** least-privilege push/pull, separation of publishers and consumers, push/tag/delete logging, key/signing compromise handling.
- **Pod:** non-root where supported, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` unless extra privileges are required, seccomp `RuntimeDefault`, avoid `privileged`/host namespaces/`hostPath`.
- **Identity:** dedicated ServiceAccount, scoped RBAC, `automountServiceAccountToken: false` when API tokens are unneeded, scoped cloud IAM/federation.
- **Network/data:** only necessary traffic/data scopes; Secret manager, encryption, storage ACLs, and retention.
- **Platform:** run on managed, patched, hardened nodes/kernels/runtimes; never use unmonitored Nodes.
- **Observability:** Pod/CRI/host logs, API audit, and alert coverage with retention/PII redaction and incident owners.
- **Recovery:** trusted image/config replacement sources, rollback tests avoiding vulnerable releases, credential handling on exposure.

If a product technically cannot meet this baseline, require a **scoped exception and compensating controls**—never quietly label it R1 to evade policies.

### 7.1. Mandatory Conditions vs. Profile-Based Enhancements

| Control | Baseline | Enhanced in G2/G3 |
| --- | --- | --- |
| Image identity | Owner, digest, or immutable release reference per policy | Verified signature/attestation and issuer identity, protected registry |
| Dependency hygiene | SBOM/scan, critical findings tracked with SLA | Provenance checks, tight policy exceptions, independent promotion gates |
| Pod permissions | No `privileged`/`hostPath` by default; least privilege | PSA Restricted, fine-grained policy fields, sandbox/attested pool where needed |
| Identity | Scoped SA/IAM, rotated secrets, no raw token logs | Per-workload federation, short-lived credentials, approvals for sensitive access |
| Network | Least-needed ingress/egress & segmentation per CNI capability | Default-deny + explicit peer/DNS/egress gateway, stronger mTLS/isolation |
| Storage | Owner-bound PVC/CSI access, encrypted when required | Key separation, immutable backups, restore drills, multi-writer fencing |
| Monitoring | Logs/events/audit source health and owner | Runtime process/FIM alerts, independent telemetry, faster response |
| Change control | Reviewed releases, audit trails | Separation of duties, two-person approval for high-impact controls |
| Recovery | Tested rollout/rollback | Node/identity/cluster trust re-establishment, forensic chain of custody |

Some enhanced controls may still be **mandatory at G1** due to law/contracts/threat models. This table shows layering, not an upper cap on protections.

## 8. Supply-Chain Trust Matched to Risk Level

### 8.1. Evidence from Source to Image

~~~mermaid
flowchart LR
  S["Reviewed source / commit"] --> C["Trusted CI builder"]
  C --> B["SBOM + vulnerability scan"]
  C --> P["Build provenance / attestation"]
  B --> I["OCI immutable digest"]
  P --> I
  I --> R["Protected registry"]
  R --> V["Signature + identity verification"]
  V --> A["Admission / promotion gate"]
  A --> W["Kubernetes workload"]
~~~

Each step must establish its trust source:

1. **Source Git:** who can merge, branch protection, whether signed commits are required, submodules/dependencies, and runner trust.
2. **Builder:** build workflow/runner identity, artifact identity, inputs/materials, provenance format, and tamper protection.
3. **SBOM/vulnerabilities:** components and CVE policy at evaluation time; verify exemptions have owners/TTLs rather than just a "PASS" badge.
4. **Digest:** OCI image index/manifest, platform architecture; mutable tags do not substitute for digests.
5. **Signature:** verify signer identity/issuer, trust roots, key rotation/revocation, and verification behavior—not merely "signature present."
6. **Registry:** authorized publishers, tag immutability if used, retention, and push/delete/replication audit logs.
7. **Deployment/admission:** mapping from approved artifacts to workloads, protected CI promotion, immutable references.
8. **Runtime:** which `imageID` the live Node runs, whether processes/volumes/identities maintain policy post-deploy.

### 8.2. A Signature Does Not Eliminate Application Risk

An image with a valid digest and Cosign signature from the right signer can still:

- Be exploited via a CVE that gained a PoC post-release;
- Contain malicious logic merged by an attacker using valid source permissions;
- Receive overly broad cloud IAM or run with host mounts/`privileged`;
- Be deployed onto a compromised Node/kernel/CRI;
- Connect to unauthorized data backends.

Signatures verify **provenance/integrity claims under a trust policy**, not "absolute safety." Re-evaluate periodically on new CVEs/advisories, signing-key incidents, or changed trust requirements.

### 8.3. Policy Descriptor Example for a Release

~~~yaml
release_id: billing-api-2026-training
source_commit: reviewed-commit-123
artifact:
  image: registry.example.invalid/billing/api
  digest: sha256:<APPROVED_REAL_DIGEST>
  platform: linux/amd64
  signature:
    required: true
    issuer: approved-ci-oidc-issuer
    identity: approved-release-workflow
  provenance:
    required: true
    builder: approved-builder
  sbom:
    required: true
  vulnerability_policy: versioned-policy-id
target:
  cluster: training-cluster
  risk: R3
  profile: G2
  required_assurance: T2
  approval_ticket: SEC-TRAINING-123
~~~

This is an **illustrative policy document**, not a ready-to-run config for Cosign/Kyverno/Flux or a Kubernetes CRD. Placeholder strings cannot verify. In real systems, verifiers must check signatures/attestations against proper trust roots and return auditable evidence—never trust a user-typed YAML claiming `required: true` as verification proof.

## 9. Identity Risk, Secrets, and Blast Radius

### 9.1. Permissions Often Dictate Impact More Than Workload Names

A ServiceAccount permitted `get pods` in a namespace is not equivalent to one with `list secrets`, `create pods/exec`, or permission to patch `ClusterRoleBinding`s. A cloud role with `s3:*`, KMS decrypt/sign, or node-group modification creates blast radius beyond the cluster. Classification must ask:

- Which Kubernetes verbs/resources/subresources are granted? Namespace-scoped or cluster-scoped?
- Are `impersonate`, rolebinding grants, CSRs, admission webhooks, debug/exec, or Secret edits allowed?
- What are the cloud IAM grants, STS/federation, KMS keys, metadata endpoints, and workload identity bindings?
- Are Secrets mounted namespace-wide or strictly the exact needed Secret/key?
- What are token TTL/audience, issuer, auto-mount, rotation, and revocation capabilities on exposure?
- Which other tenants/Nodes/registries/CIs could a compromised container reach?

### 9.2. Access Decisions Depend on Both Principal and Target

| Scenario | Primary Risk | Practical Policy |
| --- | --- | --- |
| App serving only D0 images, no Kubernetes API needed | Unnecessary token exposed for no reason | `automountServiceAccountToken: false` |
| D2 API reading one specific Secret | Leaked token exposes many Secrets if RBAC is wide | Dedicated SA, `resourceNames` where appropriate, scoped RBAC and auditing |
| CI job running untrusted code | Attacker reads injected credentials | Zero secrets in PR jobs, ephemeral isolated workers |
| Release controller signing images | Signing key carries supply-chain impact | Isolated signing service, short-lived OIDC, separation of duties |
| Node agent with host access | Broad runtime/Node/cloud privileges | High-assurance image/provenance, dedicated identity, exception reviews |

**Kubernetes RBAC note:** `resourceNames` constrains certain actions on named resources, yet does not apply identically across all `list`/`watch` patterns; check API/RBAC semantics. Never assume a Role with `resourceNames` suffices for every request or replaces admission.

### 9.3. Secrets Carry Lifecycle Protection Obligations

Never record tokens/private keys in image layers, Git, publicly shared `docker inspect` outputs, log bodies, incident tickets, or SBOMs. Use a Secret manager/KMS, short-lived identities, and redaction; restrict who can `get pods/log` since apps can accidentally log Secrets. If a token leaks, **rotate/revoke at the issuer and downstream systems** rather than merely deleting the Pod; credentials/STS sessions may stay valid.

## 10. Isolation Levels: Namespace, Node, RuntimeClass, and Data

### 10.1. A Namespace Is Not a Hypervisor Boundary

Kubernetes namespaces isolate API/resource ownership, RBAC quotas, and policy matching; they **do not** inherently isolate processes sharing the same kernel. Pods on the same Node share the kernel and multiple platform agents. For untrusted tenants/code:

- Use dedicated Node pools or sandbox runtimes providing extra isolation when the threat model demands it.
- Block `privileged`/`hostPath`/`hostPID`/`hostNetwork`, over-privileged ServiceAccounts, and runtime sockets.
- Restrict network ingress/egress, metadata services, cross-namespace discovery, and storage access.
- Separate CI/release signers and workload secrets from untrusted compute.
- Verify the real `RuntimeClass` handler is installed and enforced, not just a string in PodSpec.

Dedicated Node pools shrink blast radius yet do not replace hardening the cloud account, cluster control plane, CNI/CSI, IAM, or firmware/kernel. Sandbox runtimes also carry compatibility/version/guest-visibility limits requiring testing.

### 10.2. Isolating R4 Workloads with T0 Code

CI runners handling untrusted PRs:

1. Never mount Docker/containerd sockets or `hostPath`, and never use `privileged` for app code.
2. Never co-locate on nodes running restricted-data workloads unless boundaries are specifically engineered/evaluated.
3. Never pass publish/sign/registry credentials to unreviewed PRs; supply secrets strictly in protected workflows.
4. Use ephemeral runners, sandbox runtimes/VM isolation, or dedicated pools per threat model.
5. Restrict outbound networking and time/resources; monitor processes/networks/audits rather than relying on one scanner.
6. Terminate/replace runners post-job per policy and ensure no shared state persists.

**Never promote untrusted code into G1 simply because its image was built by a signed CI pipeline.** Pipeline signatures do not turn unreviewed PR code into security-reviewed code.

## 11. Kubernetes Pod Security Standards and Namespace Profiles

### 11.1. PSS Differs from the R–T–G Matrix

Kubernetes **Pod Security Standards (PSS)** define three levels: `Privileged`, `Baseline`, and `Restricted`. These constrain **Pod security fields**—they are not this lesson's R1–R4 risk or T0–T3 assurance taxonomy:

| PSS Level | Meaning | Must Not Be Misread As |
| --- | --- | --- |
| `Privileged` | Applies no PSS restrictions under that profile | "Verified safe"; this level offers the least protection |
| `Baseline` | Prevents common privilege-escalation/host-access patterns with broad compatibility | Trust tier equal to R2 or image signature policy |
| `Restricted` | Stricter rules on UID, privileges, seccomp, capabilities, volumes/host access | Proof that the entire Pod/Node/identity/network/data is safe |

**Pod Security Admission (PSA)** uses namespace labels to configure `enforce`, `warn`, `audit` and can pin versions via `pod-security.kubernetes.io/enforce-version`. No single built-in PSA label equals `G3` or `R4`; combine with admission policies, RBAC/IAM, `NetworkPolicy`, node placement, and runtime controls.

### 11.2. Sample Namespace for G2/G3 Applications

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-restricted
  labels:
    owner: payments-security-team
    security.example.invalid/risk-profile: G2
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

**Warning:** custom labels like `security.example.invalid/risk-profile` **have no built-in enforcement**; if anyone authorized to edit the Namespace can alter them, they cannot serve as trust grounds. For effective profile governance, admission/IaC/RBAC must protect those labels and verify matching. PSA `audit` does not enable the Kubernetes API audit sink; do not equate the two mechanisms.

### 11.3. Why Separate Namespaces per Policy Profile?

PSA `enforce` applies at the **namespace level**, not selectively per Pod/Deployment based on a risk-tier annotation. When workloads have differing needs, separate namespaces or policy layers by ownership and risk. For platform agents needing host access, use a **platform-controlled namespace** with a narrow exception at the proper policy layer rather than disabling Restricted across an app namespace.

**Never** place a genuinely host-privileged agent inside a tenant namespace and flip the entire namespace to `privileged` just to let it run. Doing so opens the door for every other Pod in that namespace.

### 11.4. PSA Alone Cannot Guarantee G3

Restricted does not verify:

- Whether an OCI image is **signed**, signer identity, or builder provenance;
- Whether a Kubernetes ServiceAccount can read multiple Secrets;
- Node golden builds, kubelet/kernel/CRI integrity, or attestation;
- Internet egress, cloud IAM metadata endpoints, DNS, or TLS/mTLS;
- Whether PVC/Secret/CSI volume data is properly classified, encrypted, and backed up;
- Anomalous runtime processes or application logic bugs.

Cover these via **supplementary policies with suitable tooling** rather than writing "PSA Restricted = high assurance" on a risk sheet.

### 11.5. ValidatingAdmissionPolicy, Policy Engines, and Boundaries

Kubernetes `ValidatingAdmissionPolicy` uses CEL to evaluate object/request fields and supported API inputs; it works well for rules like registry allowlists or PodSpec subsets. Checking signatures/provenance/attestations over the network typically demands a **dedicated verifier/admission architecture** (such as a policy engine paired with an image verifier)—never assume a CEL expression can directly query registries or verify signatures.

When using Kyverno, Gatekeeper, OPA, custom webhooks, or image admission controllers, examine **versions, permissions, fail-open/fail-closed behavior, exclusions, timeouts, availability**, and upgrade paths. Exception governance must inspect policy-engine configuration too, not only Pod manifests.

## 12. Risk-Based Network, Data, Resource, and Availability Controls

### 12.1. Network Isolation

Standard Kubernetes `NetworkPolicy` describes ingress/egress by Pod/namespace selectors, `IPBlock`, and ports where a **CNI supports enforcement**. Having a `NetworkPolicy` object does not prove the CNI enforces it. Standard `NetworkPolicy` lacks FQDN-aware rules; DNS-aware egress requires appropriate extensions/proxies/firewalls.

| Profile | Network Control Direction | Verification |
| --- | --- | --- |
| G0 | Block internal/metadata/production-secret access; near-zero egress outside approved dependencies | Sandbox flow/egress tests, Node isolation |
| G1 | Only exposed ports and required dependencies; service-to-service auth | CNI coverage, ingress/egress inventory |
| G2 | Scoped default-deny, explicit egress/DNS, mTLS where needed | Positive/negative connectivity tests, flow logs |
| G3 | Dedicated segmentation, controlled egress gateway, or account/VPC separation per threat model | Independent network/cloud evidence, incident drills |

DNS, metrics, health probes, CNI/CSI control traffic, and registry pulls may need explicit allowances; specify exact source/destination/ports rather than disabling `NetworkPolicy` to get Pods `Ready`. Misconfigured default-deny can cause outages; roll out in phases with canary tests and rollback.

### 12.2. Storage and Data Controls

Requirements by data sensitivity/trust tier:

- PVC/CSI volumes have owners, namespace/tenant bindings, proper access modes, and explicit mounts;
- Encryption at rest/in transit per policy, KMS key separation, and tight IAM;
- Pod/volume/filesystem `readOnly` where business logic permits; never use writable `hostPath` as a shortcut;
- Backup/restore drills, retention, object versioning, and data integrity checks;
- For DBs/writers, storage fencing/quorum and split-brain prevention across node replacements;
- Account for shared storage persisting across Pod/image replacements; never assume a new Pod means "clean data state."

**RWO ≠ single Pod:** `ReadWriteOnce` binds per node, allowing multiple Pods on the same node to share one volume; `ReadWriteOncePod` carries distinct CSI-dependent semantics. Access modes do not replace application-level fencing.

### 12.3. Resource Availability and DoS

A workload running lower-trust code without limits/quotas can exhaust CPU, memory, or ephemeral storage on a Node/cluster. Governance profiles need:

- Workload-appropriate requests/limits, tenant quotas/`LimitRange`s, capacity isolation;
- `PodDisruptionBudget`/replicas for critical services; understand PDBs do not cover sudden node failures;
- Autoscaling/SLOs/backpressure, timeouts/rate limiting, storage quotas;
- Scheduler placement and dedicated pools for high-impact services;
- Noisy-neighbor and volumetric DoS assessment.

Do not treat CPU/memory limits as protection against container escapes; they mitigate **availability risk**, not confidentiality/integrity.

### 12.4. Public Exposure Does Not Mean High Trust

A public web application can run a T2 signed image yet process attacker inputs every second. Risk profiles must consider WAF/rate limiting, authenticated endpoints, SSRF/egress controls, CVE patch SLAs, logs/anomaly alerts, and accessed data. Artifact assurance and attacker exposure frequency are **two separate axes**.

## 13. Governing Node/Runtime Profiles and Placement

### 13.1. The Node Image Is Part of the Trust Decision

A signed Pod image running on a suspected compromised Node/kernel/CRI is not safe. For G2/G3:

| Item | Example Required Evidence |
| --- | --- |
| Base OS/golden image | Approved image ID/checksum/provenance, OS patch level |
| Kernel/kubelet/CRI/OCI runtime | Inventory and supported versions, vulnerability policy |
| Launch template/cloud identity | Reviewed IaC, instance role, metadata exposure, bootstrap chain |
| Node agent policy | Healthy CNI/CSI/logging/security agents, required LSM/seccomp |
| `RuntimeClass`/sandbox | Handler available, configured, live Pods using intended isolation |
| Attestation when used | Trusted verifier, measurements, nonce/policy, trust roots |
| Scheduling controls | Node labels/taints/tolerations managed from trusted sources |
| Incident recovery | Ability to cordon/quarantine/fence/rebuild Nodes from verified images |

Node `Ready` reports kubelet health—it is **not** a certificate that firmware, signing keys, or host processes are uncompromised.

### 13.2. Placing Workloads on Trusted Pools

For sensitive workloads, `nodeSelector`/`nodeAffinity` and taints/tolerations help schedule Pods onto appropriate Node pools. However:

- Pod creators may set tolerations, `nodeName`, or selectors unless restricted by admission.
- Node labels are untrustworthy if kubelets/tenants can edit them; enforce protection schemes such as `NodeRestriction`/prefixes and platform-controlled labeling.
- `spec.nodeName` can bypass normal scheduler selection; policies must cover this path.
- A `RuntimeClass` name does not prove the sandbox actually operates; verify Node/runtime handler evidence and negative tests.

**Placement claims cannot be proven by one-sided labels.** Protect label sources, API permissions, and admission, and independently verify cluster/cloud inventories where assurance requires it.

### 13.3. Reference Constrained PodSpec

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: classified-api
  namespace: payments-restricted
spec:
  serviceAccountName: payments-api
  automountServiceAccountToken: false
  nodeSelector:
    security.example.invalid/trust-pool: verified-nodes
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/payments/api@sha256:<APPROVED_REAL_DIGEST>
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

**This is an illustrative structure; do not apply literally:** the placeholder image digest does not exist, and namespace/SA/Node labels/registry credentials are uncreated. Readiness probes, `NetworkPolicy`, and TLS/data policies are omitted. Self-set node selector keys **are not protected labels** without platform enforcement; verify validation/ownership, and note that G3 requirements like sandboxes, dedicated nodes/identities/attestation cannot be inferred from this manifest alone.

### 13.4. Platform Components Are Not "Automatic Exceptions"

A CNI/CSI plugin or host-security DaemonSet may need host mounts/capabilities, yet requires:

1. Inventory owner, node/tenant scope, and exact privileges/capabilities/paths;
2. Signed/pinned image, source provenance, and CVE patch/upgrade plan;
3. Dedicated ServiceAccount with minimal RBAC/IAM and versioned policy exceptions;
4. Platform-protected Node pool/namespace, egress restrictions, and logging;
5. Independent approval, expiry/review cadence, and incident procedures.

Never let app teams self-declare `platform-agent: true` to bypass policies. If agents live in a privileged namespace, separate deploy/permission paths so tenants cannot create arbitrary Pods there.

## 14. Workload Registration and Approval Workflow by Risk Tier

### 14.1. Mandatory Workload Record

~~~yaml
schema_version: training-v1
workload_id: billing-api
owner_team: payments
environment: production
data_classification: D2
business_criticality: high
external_exposure: public-ingress
code_source: reviewed-company-repo
untrusted_code_execution: false
privileges:
  host_access: false
  cluster_admin: false
  cloud_admin: false
  secret_scope: billing-api-only
risk_scenarios:
  - scenario: exposed-api-rce
    impact: 3
    likelihood: 3
    preliminary_risk: R3
assurance:
  artifact: T2
  workload_policy: T2
  node_runtime: T2
  workload_identity: T2
  telemetry: T2
required_profile: G2
decision:
  status: PENDING_APPROVAL
  change_ticket: TRAINING-GOV-003
  security_reviewer: pending
  owner_acceptance: pending
  reevaluate_on:
    - source_or_image_change
    - privilege_or_data_change
    - new_exploited_vulnerability
    - assurance_evidence_expiry
~~~

This is a **governance record template**, not a Kubernetes policy resource. Self-declared values must be **reconciled** against Git/registry/CI/admission/cloud IAM and reviews; if a developer can edit both `impact`/`likelihood` and `status=APPROVED`, the governance model itself is bypassed.

### 14.2. Four Decision States

| Status | Meaning | Action |
| --- | --- | --- |
| `APPROVED` | Sufficient evidence and mandatory gates pass | Deploy/continue within approved scope and monitoring |
| `CONDITIONALLY_APPROVED` | Time-bound approved residual gap with compensating controls | Operate strictly within scope/timebox, monitor, and remediate per plan |
| `NO_GO` | Violates a hard gate or misses mandatory prerequisites | Block promotion/deploy; pursue alternatives |
| `UNKNOWN/REVIEW` | Missing owner, evidence, classification, or telemetry source | Never assume `APPROVED`; investigate/sandbox |

**A mandatory security hard gate cannot be overridden by the proposer's own signature.** Organizations must define who may accept residual risk and which conditions **are non-waivable** (e.g., illegal acts, unprotected credentials, or ongoing node compromise).

### 14.3. Separation of Responsibilities

| Role | Responsibility | Must Not Self-Approve |
| --- | --- | --- |
| Workload owner | Data/impact/exposure, architecture, business recovery SLO | Own security exceptions without review |
| Platform/SRE | Namespaces, Node/`RuntimeClass`, network/CSI, rollouts, observability | Self-waive shared-host risks without Security |
| AppSec/DevSecOps | Threat models, image/CI/signatures, detections/controls, policy review | Business risk acceptance on behalf of asset owner |
| IAM/Data owner | RBAC/cloud IAM, secrets, and data classification | Privilege grants for oneself without independent check |
| Risk/compliance officer | Risk appetite, contracts, exception governance, evidence retention | Technical "control PASS" assertions without verification |
| Incident commander/Security IR | Compromise scope, containment, emergency access | Signing off clean bills of health without evidence |

### 14.4. Reclassification Is a Continuous Process

Re-evaluation triggers go beyond quarterly reviews:

- Deployment moves from internal to public ingress or begins serving D2/D3 data;
- Image/CI signing issuer, registry, Node pool, or `RuntimeClass` changes;
- Container gains Linux capabilities, `hostPath`, or ServiceAccount/cloud permissions;
- Multi-tenant workload begins running user code or external plugins;
- Actively exploited critical CVE, token leak, compromised signer/Node, or detection gap;
- App adds PVC, KMS, external API dependencies, or moves data to another region;
- Exception expires, or real SLO/impact exceeds initial assessment.

Even a **technically approved change** may require raising the risk tier. Never keep an old rating merely because a workload passed a security gate six months ago.

## 15. Exceptions, Compensating Controls, and Expiration

### 15.1. An Exception Is Not a New Trust Tier

If an app cannot run under Restricted because it needs a specific Linux capability, do not relabel it T3 or R1 to make dashboards pretty. Keep its **real risk level** and record an exception for one **exact** condition approved by risk/security owners. Example:

~~~yaml
exception_id: SEC-EXC-TRAINING-003
owner: platform-network-team
asset: node-agent
namespace: platform-agents
service_account: node-agent
policy_id: disallow-host-access
requested_deviation:
  type: hostPath_mount
  allowed_path: /var/log/containers
  access: readOnly
justification: approved-node-log-collector
compensating_controls:
  - pinned-signed-image
  - restricted-service-account
  - no-unrelated-host-mounts
  - platform-owned-namespace
  - runtime-audit-and-agent-health
ticket: SEC-CHANGE-123
approval:
  security_reviewer: approved-reviewer
  risk_owner: approved-owner
expires_at: "2027-01-15T00:00:00Z"
review_on:
  - image-change
  - mount-path-change
  - service-account-change
  - trust-boundary-change
~~~

This is a **record data example**, not an active admission exception resource. `readOnly` prevents one class of tampering yet **does not** eliminate the risk of reading host logs/credentials; viable only when host path, scope, and data retention are approved. Platform system agents may need exceptions, yet must use a **separate deployment path** governed by RBAC/CI.

### 15.2. Requirements for an Acceptable Exception

| Condition | Requirement |
| --- | --- |
| Scope | Exact cluster/namespace/workload/SA/UID or owner, action/field/path, release |
| Reason | Business/technical necessity, why safer alternatives are unviable |
| Owner | Risk owner and independent security approver |
| Expiry | Explicit deadline, automated expiration where supported; avoid permanent exceptions |
| Compensating controls | Operational evidence of alternative network/isolation/monitoring/IAM |
| Evidence | Ticket, tests, audit logs, exception hit count, and impacted assets |
| Re-evaluation triggers | Code/node/policy changes, incidents, data shifts, new CVEs |
| Exit plan | Removal plan, resourcing, rollback testing, and deadline |

Never use wildcards like `namespace=*`, `serviceAccount=*`, or `all-registry-images` just to unblock a tricky Pod. If illegal risk or a "no-exception" mandatory control is hit, return **`NO-GO`**.

### 15.3. Maintenance Windows and Break-Glass

Emergency maintenance may require temporary policy changes; break-glass demands:

1. Authorized approver and on-call responder, short-lived identity;
2. Minimal resource/field scope, complete API/cloud audit logging;
3. Self-expiring TTL, alerts to on-call/Security;
4. Never disable all auditing/monitoring; reduce alert noise if necessary while preserving evidence;
5. Post-change review proving baseline/controls are restored.

A break-glass account **must never** bypass routine code reviews or build provenance-less images.

## 16. Measuring Governance Effectiveness, Not Just Counting Labels

### 16.1. Meaningful Metrics

| Metric | Meaning | Interpretation Trap |
| --- | --- | --- |
| Workloads classified (%) | Coverage of owner/data/risk inventory | 100% labeled ≠ 100% accurately labeled |
| Assurance evidence completeness | Share of build/image/node/IAM sources with evidence | Self-declared claims are not verification |
| Hard-gate failure rate | Submissions blocked | Dropping to 0 may mean policies were disabled |
| Exception count/age/expiry | Do residual gaps have owners/TTLs? | Many exceptions may reflect active remediation discovery |
| Critical privilege exposure | Workloads with `hostPath`/`privileged`/cloud admin | Distinguish approved platform exceptions and node blast radius |
| Mean time to patch critical CVEs | Speed of patching per risk | CVE severity ≠ exploitability/risk context |
| Workloads outside verified pool | Placement/trust-tier drift | Node labels can be self-set; verify independently |
| Telemetry coverage/lag | Are monitoring sources sufficient to detect? | Zero alerts never guarantees zero threats |
| Incident impact/time-to-contain | Do controls limit real damage? | RTO/MTTR do not substitute for security recovery |
| Risk classification churn | How many workloads change tier on changes | Zero churn may mean reviews aren't happening |

Measuring detector precision/false negatives requires ground truth and incident reviews; never rely on raw alert counts as a governance yardstick. Where G2/G3 workloads lack audit data, prioritize fixing coverage instead of logging "no violations detected."

### 16.2. Dashboards Are Not Verification Sources

Dashboards can query cached labels, stale admission reports, or a SIEM experiencing source outages. Claiming "profile PASS" requires a **decision record** citing artifact release digest, policy version, Node/identity evidence, and check timestamp; when evidence expires or sources change, automatically transition to **`REVIEW`/`UNKNOWN`** per policy.

### 16.3. Evidence Sampling and Independent Verification

For critical assets, sample continuously or on changes:

- Pick a live Pod UID and reconcile `imageID` against the approved digest/platform index;
- Check ServiceAccount RBAC/cloud IAM and presence of mounted Secrets;
- Check the Pod's Node pool/image/`RuntimeClass` against cloud/platform inventory;
- Verify negative admission tests still deny privileged Pods;
- Verify pipelines aren't bypassed via manual rollouts, mutable tags, or missing signatures;
- Check log sources, timestamps, and retention for API audits/runtime sensors.

Collect evidence **within proper permissions**—never read Secret contents or run privileged forensic Pods just to populate a dashboard.

## 17. Integrating Decision Gates into the Product Lifecycle

### 17.1. Pre-Build

The source owner provides business impact, data classification, untrusted code exposure, threat scenarios, dependency requirements, and initial risk profile. Security/AppSec reviews architecture if high risk. Missing owner, source trust, or permissions → **`REVIEW`/`UNKNOWN`**, never "auto-R1."

### 17.2. In CI/CD

Run static checks for container builds:

- No credentials embedded in Dockerfile/`ARG`/`ENV` or artifact layers;
- Base images/dependencies from approved sources, SBOMs, and vulnerability policies;
- Build provenance from verified CI runners; registry push/signing identities separated from PR jobs;
- Manifest policies for `securityContext`, SA/RBAC, Node placement, volumes, and image digests;
- Positive and negative tests per hard gate, never testing only pass conditions.

Even low-risk workloads require the CI baseline. High-risk workloads may require independent approvals and manual promotion tied to release digests/tickets.

### 17.3. Admission and Deploy

Admission should verify:

1. Container registry/digest allowlist or signed artifacts via verifier tooling;
2. Namespace/SA/Pod policy, seccomp, capabilities, `privileged`/`hostPath`/host namespaces;
3. Node pool/`RuntimeClass`/taints and anti-self-placement restrictions;
4. Object ownership, resource quotas, and `NetworkPolicy` baseline;
5. Exceptions with scope/TTL, recorded reason, and owner.

**Never let admission trust a self-declared app annotation** without source verification, such as `trusted=true`. Metadata aids visibility yet must reconcile against trusted decision stores/CI/registry/cloud sources.

### 17.4. Runtime and Incident Response

Once Pods are running:

- Runtime sensors/FIM, policy drift detection, API audit/cloud IAM/registry events, and data access logs;
- Heartbeats/ingestion lag to expose blind spots;
- Attach risk tier/asset owner to alert routing, reducing both false positives and missed high-impact events;
- On suspected compromise, contain by trust boundary, revoke secrets/IAM, and replace images/nodes from verified sources;
- Post-incident, update threat models, assurance requirements, and regression tests rather than dismissing as "false positive."

### 17.5. Decommissioning Workloads

Governance does not stop when a Deployment is deleted. Audit PVCs/object storage, cloud roles, tokens, registry credentials, DNS/ingress, secrets, backups/retention, and audit evidence. An orphaned `RoleBinding`/Secret/KMS grant preserves blast radius long after the Pod vanishes.

## 18. Boundary Between Risk Acceptance and Security Verification

A risk owner can accept **bounded residual risk** per policy, yet no signature can alter the facts that:

- Audit data is missing because the logging backend is dropping logs;
- Image signers or Node images remain unverified;
- A Pod mounts `hostPath`/runtime sockets outside permitted controls;
- A leaked token remains unrotated;
- A `NetworkPolicy` object exists while the CNI fails to enforce it.

**Decisions should represent two separate sections:**

~~~yaml
technical_evidence:
  image_signature_verified: true
  pod_pss_restricted: true
  node_provenance_verified: false
  logging_health: UNKNOWN
risk_decision:
  status: NO_GO
  reason:
    - node_provenance_missing
    - monitoring_source_unknown
  approving_authority: not_applicable_until_gates_pass
~~~

This is a **synthetic record**, and its booleans are not automated verification. Where organizational policy permits compensating controls for specific gaps, status may be `CONDITIONALLY_APPROVED` with explicit reason, scope, TTL, mitigations, and approver. Never flip `node_provenance_verified: false` to `true` just to make reports look clean.

### 18.1. Preventing Conflicts of Interest

Never allow the same individual to:

- Self-assign D0 data and R1 risk;
- Self-declare artifact/node T3;
- Self-approve exceptions bypassing image/Pod security;
- Self-certify controls passing and close incidents.

Design ownership-aligned approvals: app owners confirm business impact, Security checks threats/hard gates, Platform verifies Nodes/network/isolation, IAM/Data verifies permissions/data, and risk owners accept residual exposure. Automation enforces reviewed policies without replacing human accountability.

## 19. Lab A — R–T–G Classification in JSON and Offline GO/NO-GO Checks

**Objective:** use entirely synthetic data to classify risk R1–R4, suggest profiles G0–G3, and enforce hard-gate decisions based on **T0–T3 assurance evidence**. Tests must prove: untrusted sources stay in isolated sandboxes, production Pods on low-assurance Nodes cannot promote, and missing data never turns into `APPROVED`.

**Prerequisites:** Bash on Linux/WSL, `jq` 1.6+, and permission to create a scratch directory in `/tmp`. No Docker, Kubernetes, cloud accounts, or secrets required. **All IDs, scores, and evidence here are synthetic**; never feed these files into production admission systems.

### Step 1. Create an Isolated Lab Directory

~~~bash
set -euo pipefail
command -v jq
LAB_DIR="$(mktemp -d /tmp/governance-risk-lab.XXXXXX)"
cd "$LAB_DIR"
printf 'Training scratch: %s\n' "$LAB_DIR"
~~~

### Step 2. Create Six Scenarios Testing Rule Fairness

~~~bash
cat > cases.json <<'JSON'
[
  {
    "id": "static-public",
    "environment": "production",
    "data": "D0",
    "impact": 1,
    "likelihood": 2,
    "untrusted_code": false,
    "host_access": false,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "node": "T2", "identity": "T2", "monitoring": "T2"}
  },
  {
    "id": "billing-node-gap",
    "environment": "production",
    "data": "D2",
    "impact": 3,
    "likelihood": 3,
    "untrusted_code": false,
    "host_access": false,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "node": "T1", "identity": "T2", "monitoring": "T2"}
  },
  {
    "id": "untrusted-pr-sandbox",
    "environment": "sandbox",
    "data": "D0",
    "impact": 4,
    "likelihood": 4,
    "untrusted_code": true,
    "host_access": false,
    "cluster_admin": false,
    "sandbox_isolated": true,
    "has_secrets": false,
    "network_egress": false,
    "assurance": {"artifact": "T0", "node": "T2", "identity": "T0", "monitoring": "T2"}
  },
  {
    "id": "privileged-proxy",
    "environment": "production",
    "data": "D0",
    "impact": 4,
    "likelihood": 4,
    "untrusted_code": false,
    "host_access": true,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "node": "T3", "identity": "T2", "monitoring": "T2"}
  },
  {
    "id": "metrics-exporter",
    "environment": "production",
    "data": "D1",
    "impact": 2,
    "likelihood": 2,
    "untrusted_code": false,
    "host_access": false,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "node": "T2", "identity": "T2", "monitoring": "T2"}
  },
  {
    "id": "unknown-node",
    "environment": "production",
    "data": "D2",
    "impact": 3,
    "likelihood": 2,
    "untrusted_code": false,
    "host_access": false,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "identity": "T2", "monitoring": "T2"}
  }
]
JSON

jq -e '(type == "array") and (length == 6)' cases.json >/dev/null
echo "PASS: six synthetic scenarios parsed"
~~~

**Note:** `assurance` and `sandbox_isolated` fields here are lesson-fabricated, **not real cryptographic/runtime confirmations**. Production must derive trust evidence from CI/registry/admission/cloud/telemetry and separate approver owners.

### Step 3. Create Illustrative Policy Decision Logic

~~~bash
cat > classify.jq <<'JQ'
def risk($w):
  if (($w.impact | type) != "number")
     or (($w.likelihood | type) != "number")
     or ($w.impact < 1) or ($w.impact > 4)
     or ($w.likelihood < 1) or ($w.likelihood > 4)
  then "UNKNOWN"
  else
    ($w.impact * $w.likelihood) as $s
    | if $s <= 3 then "R1"
      elif $s <= 6 then "R2"
      elif $s <= 9 then "R3"
      else "R4" end
  end;

def missing_assurance($w):
  ($w.assurance | type) != "object"
  or ([ $w.assurance.artifact,
        $w.assurance.node,
        $w.assurance.identity,
        $w.assurance.monitoring ] | any(. == null));

def verified_for_production($w):
  ($w.assurance | type) == "object"
  and ([ $w.assurance.artifact,
         $w.assurance.node,
         $w.assurance.identity,
         $w.assurance.monitoring ]
       | all(. == "T2" or . == "T3"));

.[] as $w
| (risk($w)) as $risk
| (if $w.untrusted_code == true then "G0"
   elif $risk == "R4" then "G3"
   elif $risk == "R3" then "G2"
   else "G1" end) as $profile
| (if $risk == "UNKNOWN" then "REVIEW"
   elif $w.host_access == true or $w.cluster_admin == true then "NO_GO"
   elif $w.untrusted_code == true then
     if $w.environment == "sandbox"
        and $w.sandbox_isolated == true
        and $w.has_secrets == false
        and $w.network_egress == false
        and ($w.assurance.node == "T2" or $w.assurance.node == "T3")
     then "SANDBOX_ONLY"
     else "NO_GO" end
   elif $w.environment == "production" and missing_assurance($w) then "REVIEW"
   elif $w.environment == "production"
        and (verified_for_production($w) | not) then "NO_GO"
   else "APPROVED" end) as $decision
| {
    id: $w.id,
    data: $w.data,
    risk: $risk,
    profile: $profile,
    decision: $decision,
    source: "synthetic-training-only"
  }
JQ

jq -c -f classify.jq cases.json > decisions.jsonl
jq . decisions.jsonl
~~~

**Policy note:** this logic is intentionally simplified to illustrate a **decision gate**, not a production risk engine. It does not check business criticality, complex IAM, signer identity, active compromise, real SLOs, evidence expiry, or custom exceptions. `APPROVED` means only that **synthetic lab checks** matched; never use it as deployment authorization.

### Step 4. Positive and Negative Assertions

~~~bash
jq -e -s '
  (length == 6)
  and (map(select(.id == "static-public") | .decision) == ["APPROVED"])
  and (map(select(.id == "billing-node-gap") | .decision) == ["NO_GO"])
  and (map(select(.id == "untrusted-pr-sandbox") | .decision) == ["SANDBOX_ONLY"])
  and (map(select(.id == "privileged-proxy") | .decision) == ["NO_GO"])
  and (map(select(.id == "metrics-exporter") | .decision) == ["APPROVED"])
  and (map(select(.id == "unknown-node") | .decision) == ["REVIEW"])
' decisions.jsonl >/dev/null

echo "PASS: approved, denied, sandbox-only and missing-evidence tests"
~~~

**Expected:**

| Case | Risk | Profile | Decision |
| --- | --- | --- | --- |
| `static-public` | R1 | G1 | APPROVED (simulation only) |
| `billing-node-gap` | R3 | G2 | `NO_GO` |
| `untrusted-pr-sandbox` | R4 | G0 | `SANDBOX_ONLY` |
| `privileged-proxy` | R4 | G3 | `NO_GO` |
| `metrics-exporter` | R2 | G1 | APPROVED (simulation only) |
| `unknown-node` | R2 | G1 | `REVIEW` |

If parsing or assertions fail, **never** report "policy detected risk PASS" merely because `jq` returned non-zero; inspect exact cases/exit codes and fix data/logic bugs.

### Step 5. Explaining Why Two Conditions Cannot "Average Out"

In `billing-node-gap`, three components hit T2 while Node is T1. The decision stays **`NO_GO`** because a critical trust boundary lacks assurance. In `privileged-proxy`, even with Node T3, unexcepted host access triggers a **hard override**. For `untrusted-pr-sandbox`, R4 never becomes a G3 trusted workload: code stays T0 and may only **execute inside a verified isolated zone** with zero secrets/egress.

**Stretch practice:** temporarily change `sandbox_isolated` from `true` to `false` and re-run. `SANDBOX_ONLY` should turn into `NO_GO`. Change `unknown-node` from missing evidence to `T2` in the **simulated** input to see `REVIEW` flip to `APPROVED`; in real life never self-declare T2 without evidence.

### Step 6. Cleanup

~~~bash
printf 'Lab scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/cases.json" "$LAB_DIR/classify.jq" \
  "$LAB_DIR/decisions.jsonl"
cd /tmp
rmdir "$LAB_DIR"
~~~

**Lab A PASS:** positive and negative cases match the table; D0 data does not lower risk when host access exists; T0 untrusted code stays sandboxed; missing evidence returns `REVIEW`; learner articulates score limits and self-declared data risks.

## 20. Lab B — Conftest/Rego v1 Policy-as-Code for Hard Gates

**Objective:** write a **static** policy checking Pod manifest privilege fields pre-deployment. Compare a baseline-compliant Pod against one violating `privileged`/`hostPath`/no-new-privileges; verify Conftest exits non-zero **for the exact expected rules**. This illustrates a subset of hard gates; do not pretend this Rego verifies signatures, Node attestation, or cluster RBAC.

**Prerequisites:** Bash/Linux/WSL, `conftest` supporting Rego v1 (OPA `import rego.v1`), and a local scratch directory. No Kubernetes cluster required; checks only synthetic YAML files. If Conftest is unavailable, perform visual policy review and record `NOT_EXECUTED` instead of claiming PASS.

### Step 1. Create an Isolated Policy Directory

~~~bash
set -euo pipefail
command -v conftest
conftest --version
LAB_DIR="$(mktemp -d /tmp/governance-policy-lab.XXXXXX)"
cd "$LAB_DIR"
mkdir -p policy
~~~

### Step 2. Write Rego v1

~~~bash
cat > policy/hardening.rego <<'REGO'
package main

import rego.v1

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  object.get(sc, "privileged", false) == true
  msg := sprintf("privileged must be false: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some v in object.get(input.spec, "volumes", [])
  object.get(v, "hostPath", null) != null
  msg := sprintf("hostPath is disallowed: %s", [v.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  object.get(sc, "allowPrivilegeEscalation", null) != false
  msg := sprintf("allowPrivilegeEscalation must explicitly be false: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  podsc := object.get(input.spec, "securityContext", {})
  seccomp := object.get(podsc, "seccompProfile", {})
  object.get(seccomp, "type", null) != "RuntimeDefault"
  msg := "this training policy requires pod-level seccomp RuntimeDefault"
}
REGO
~~~

This is an **intentionally strict training policy**, not full Kubernetes Pod Security Standards. PSS defines distinct semantics for container-level seccomp, `initContainers`, ephemeral containers, permitted volume types, and versions; these rules intentionally inspect `input.spec.containers` and pod-level seccomp for clarity. Production requires policy engines evaluating all container types and exception stores; never use this file as your sole policy.

### Step 3. Create a Compliant Pod

~~~bash
cat > good.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: baseline-good
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

conftest test --policy policy good.yaml
echo "PASS: good manifest satisfies the training hardening rules"
~~~

`good` means only that the YAML **passes four local policy checks**. The image tag remains a lab mutable tag with unverified signatures; there is no Node/cluster/`NetworkPolicy`/secrets/data proof.

### Step 4. Negative Test: Dangerous Pod as Data File Only

~~~bash
cat > bad.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: denied-privileged
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
  volumes:
    - name: hostlogs
      hostPath:
        path: /var/log
        type: Directory
YAML

if conftest test --policy policy bad.yaml > bad-result.txt 2>&1; then
  echo "FAIL: dangerous Pod unexpectedly satisfied policy" >&2
  exit 1
else
  cat bad-result.txt
  grep -Fq 'privileged must be false' bad-result.txt
  grep -Fq 'hostPath is disallowed' bad-result.txt
  grep -Fq 'allowPrivilegeEscalation must explicitly be false' bad-result.txt
  grep -Fq 'pod-level seccomp RuntimeDefault' bad-result.txt
  echo "PASS: all four intended policy denials were reported"
fi
~~~

**Never run** `kubectl apply -f bad.yaml` or `docker run --privileged`. This lab only tests YAML via Conftest. If Conftest errors on parsing/imports, the test **must not** auto-pass; `grep` must match the exact reasons in output—fix tool/policy versions and re-run.

### Step 5. Add a Missing-Field Negative Check

If a developer omits `allowPrivilegeEscalation`, the policy should not guess `false`. The rule uses `object.get(..., null) != false` to **require explicit declaration**; missing fields deny. Depending on real cluster setup, admission/defaulting may populate values or container-level overrides; align strictly with API semantics rather than applying one heuristic across all clusters.

Exception note: platform host agents sometimes need distinct privileges. Grant exceptions via audited, owner/TTL-tracked channels rather than adding untrusted `if input.metadata.name == "..." then allow` lines.

### Step 6. Cleanup

~~~bash
rm -f "$LAB_DIR/good.yaml" "$LAB_DIR/bad.yaml" \
  "$LAB_DIR/bad-result.txt" "$LAB_DIR/policy/hardening.rego"
rmdir "$LAB_DIR/policy"
cd /tmp
rmdir "$LAB_DIR"
~~~

**Lab B PASS:** good manifest passes; bad manifest fails with four exact reasons; learner clearly notes this Rego covers a subset and does not certify G2/G3 profiles or signer/Node/identity.

## 21. Lab C — `kind`: PSA Baseline and Restricted by Profile

**Objective:** on an isolated `kind` cluster, see which PodSpecs two namespaces with different PSA levels accept or reject. Test an under-hardened Pod via **server-side dry-run** without creating an unprotected Pod; verify a `privileged` Pod is blocked in both namespaces; create **one safe Pod** in Restricted and observe status. This lab clarifies that `G1`/`G2` are governance labels, whereas PSA enforces `baseline`/`restricted`.

**Prerequisites:** local Docker/container runtime supporting `kind`, `kind`, `kubectl`, Bash/WSL, and sufficient RAM/CPU for a test cluster. Never use production Kubernetes contexts, alter real namespace policies, or enable host networking/privileged mode. `busybox:1.36` is lab-only without verified signers.

### Step 1. Create the Named Cluster and Check Context

~~~bash
set -euo pipefail
LAB_CLUSTER="governance-tier-lab"
CTX="kind-$LAB_CLUSTER"
LAB_DIR="$(mktemp -d /tmp/governance-kind-lab.XXXXXX)"
cd "$LAB_DIR"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: kind cluster with this name already exists" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

**Warning:** `kind create cluster` may switch your active kubeconfig context. **All subsequent Kubernetes commands in this lab use `--context "$CTX"`**. If a cluster with that name already exists or Nodes stay NotReady, stop and investigate—never switch contexts just to finish.

### Step 2. Create Two Namespaces with Different Enforcement

~~~bash
cat > namespaces.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: gov-baseline
  labels:
    owner: governance-training
    security.example.invalid/profile: G1
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/warn: baseline
    pod-security.kubernetes.io/audit: baseline
---
apiVersion: v1
kind: Namespace
metadata:
  name: gov-restricted
  labels:
    owner: governance-training
    security.example.invalid/profile: G2
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespaces.yaml
kubectl --context "$CTX" get ns gov-baseline gov-restricted --show-labels
~~~

**Limitation:** `security.example.invalid/profile` is **lab-invented metadata**; Kubernetes does not enforce G1/G2 risk profiles from it. Only `pod-security.kubernetes.io/*` drives configured PSA. Real G2 enforcement still requires CI/signatures/IAM/network/Node controls outside this lab.

### Step 3. Manifest Lacking Controls: Dry-Run Only

~~~bash
cat > partial.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: incomplete-hardening
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
YAML

# Baseline normally does not require runAsNonRoot/drop ALL/RuntimeDefault.
kubectl --context "$CTX" -n gov-baseline \
  create --dry-run=server -f partial.yaml

# Restricted must reject missing security requirements.
if output="$(kubectl --context "$CTX" -n gov-restricted \
  create --dry-run=server -f partial.yaml 2>&1)"; then
  echo "FAIL: Restricted unexpectedly accepted incomplete PodSpec" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Fq 'PodSecurity' &&
     printf '%s\n' "$output" | grep -Fq 'restricted'; then
    echo "PASS: Restricted rejected Pod missing required hardening"
  else
    echo "FAIL: error was not the expected PSA denial" >&2
    exit 1
  fi
fi
~~~

**Takeaway:** a Pod can pass **PSS Baseline** while failing **PSS Restricted**. This does **not** mean G1 workloads should skip controls; an organization may mandate Restricted across all application namespaces. This lab merely distinguishes PSA mechanics under the `kind` cluster's active policy version.

### Step 4. `privileged` Pod Must Be Blocked in Both Namespaces

~~~bash
cat > privileged.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
YAML

for NS in gov-baseline gov-restricted; do
  if output="$(kubectl --context "$CTX" -n "$NS" \
    create --dry-run=server -f privileged.yaml 2>&1)"; then
    echo "FAIL: privileged Pod was accepted in $NS" >&2
    exit 1
  else
    printf '%s\n' "$output"
    if printf '%s\n' "$output" | grep -Fq 'PodSecurity' &&
       printf '%s\n' "$output" | grep -Fq 'privileged'; then
      echo "PASS: $NS denied privileged Pod for intended reason"
    else
      echo "FAIL: unexpected API/RBAC/network error in $NS" >&2
      exit 1
    fi
  fi
done
~~~

**Never actually apply/create** `partial.yaml` or `privileged.yaml`. Server-side dry-run traverses validation/admission without creating a live Pod; RBAC errors, wrong contexts, or connection-refused **must not count as a policy test PASS**.

### Step 5. Test a Truly Restricted-Compliant Pod

~~~bash
cat > safe.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: safe-governance
  namespace: gov-restricted
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          echo '{"event":"training-ready","secret":"none"}'
          exec sleep 3600
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 128Mi
YAML

kubectl --context "$CTX" apply --dry-run=server -f safe.yaml
kubectl --context "$CTX" apply -f safe.yaml
kubectl --context "$CTX" -n gov-restricted wait \
  --for=condition=Ready pod/safe-governance --timeout=180s
kubectl --context "$CTX" -n gov-restricted logs \
  safe-governance -c app --tail=20
kubectl --context "$CTX" -n gov-restricted get pod safe-governance -o wide
~~~

**Expected:** Pod reaches `Ready` and logs `training-ready` if image pull/Node runtime succeed. On `ImagePullBackOff` or Node NotReady, never blame PSA—inspect Events/Pod conditions. `secret: none` is a synthetic log string, not a Kubernetes Secret.

### Step 6. Separating Evidence from Coverage Gaps

~~~bash
kubectl --context "$CTX" -n gov-restricted get events \
  --sort-by=.lastTimestamp

kubectl --context "$CTX" -n gov-restricted get pod safe-governance \
  -o jsonpath='{.metadata.uid}{" imageID="}{.status.containerStatuses[0].imageID}{"\n"}'
~~~

| Evidence | Valid Conclusion | Not Yet Proven |
| --- | --- | --- |
| Partial Pod Baseline dry-run PASS | Baseline does not enforce those Restricted fields | App with missing controls is safe to promote |
| Partial Pod Restricted deny | PSA Restricted enforced constraints on the request | CI/registry signers are verified |
| Privileged Pod denied in both | Admission blocks new privileged Pods | Existing Pods are clean |
| Safe Pod Ready | Pod runs and passes lab readiness | Node image/firmware or data are verified |
| Populated `imageID` | Runtime reports active image content | Digest belongs to an approved signed release |
| Namespace `audit` label | PSA audit mode per namespace | API audit backend/SIEM ingested the request |

**PSA is one governance layer, not an automatic G2/T2 badge.** Network checks require a CNI that genuinely enforces `NetworkPolicy` plus connectivity tests; default `kind` must never be assumed to enforce network restrictions merely because objects exist.

### Step 7. Clean Up Strictly the Cluster and Scratch Created

~~~bash
kind delete cluster --name governance-tier-lab

printf 'Scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/namespaces.yaml" "$LAB_DIR/partial.yaml" \
  "$LAB_DIR/privileged.yaml" "$LAB_DIR/safe.yaml"
cd /tmp
rmdir "$LAB_DIR"
~~~

Never run `kubectl delete pods --all -A`, `kubectl drain --all`, `docker system prune`, or delete other clusters. **Lab C PASS:** Baseline/Restricted dry-runs distinguish controls, both block `privileged`, valid Pod runs in Restricted, and learner recognizes PSA limits relative to full risk/trust profiles.

## 22. Lab D — Docker Sandbox: Proving Privilege Limits Without "Elevating Trust"

**Objective:** create a non-root training container with a read-only root filesystem, no networking, zero Linux capabilities, `no-new-privileges`, and resource limits. Inspect runtime configuration via `docker inspect`; explain why these controls reduce certain risks yet **do not turn an unverified image into a T2 trusted artifact**.

**Prerequisites:** Linux-container Docker Engine on an isolated lab host, Docker CLI, Bash/WSL, and `jq`. Never use a production or remote/shared Docker daemon; **run `docker context show` before every operation**. The lab may pull `busybox:1.36`, which is not a pinned signed release.

### Step 1. Preflight

~~~bash
set -euo pipefail
docker context show
docker version
command -v jq

# Proceed only when the daemon belongs to a sandbox you are authorized to manage.
docker pull busybox:1.36
LAB_CONTAINER="governance-sandbox-$(date +%s)-$$"
~~~

Create no host volumes, mount no `docker.sock`, change no daemon security settings, and never use `--privileged`. On Windows containers, Linux flags differ; switch to an authorized Linux lab rather than dropping controls.

### Step 2. Run a Harmless Process Under Tight Limits

~~~bash
docker create \
  --name "$LAB_CONTAINER" \
  --label security.training.example.invalid/profile=G0 \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=8m,mode=1777 \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --pids-limit 64 \
  --memory 64m \
  --cpus 0.5 \
  busybox:1.36 sh -ec '
    echo "{\"event\":\"sandbox-started\",\"credential\":\"none\"}"
    printf "training-only\n" > /tmp/check.txt
    test -r /tmp/check.txt
    echo "PASS: local writable tmpfs is available"
  '

docker start -a "$LAB_CONTAINER"
test "$(docker inspect "$LAB_CONTAINER" --format '{{.State.ExitCode}}')" = "0"
~~~

**Expected:** the app writes a synthetic JSON log and uses the `/tmp` tmpfs without needing a writable root filesystem or networking. `noexec` restricts executing files **from the tmpfs mount** per kernel semantics, yet does not stop in-memory payloads or image executables. Label `G0` is **user-applied** and not enforced by Docker.

### Step 3. Inspect Actual Controls Reported by Docker

~~~bash
docker inspect "$LAB_CONTAINER" | jq -e '
  (length == 1)
  and (.[0].HostConfig.ReadonlyRootfs == true)
  and (.[0].HostConfig.NetworkMode == "none")
  and (.[0].Config.User == "10001:10001")
  and ((.[0].HostConfig.CapDrop // []) | index("ALL") != null)
  and ((.[0].HostConfig.SecurityOpt // [])
       | any(test("no-new-privileges")))
  and (.[0].HostConfig.PidsLimit == 64)
' >/dev/null

docker logs "$LAB_CONTAINER"
docker diff "$LAB_CONTAINER"
echo "PASS: configured runtime restrictions match the training policy"
~~~

**Critical limitation:** `docker inspect` shows what the Docker daemon reports as configured; it does not prove the kernel/daemon is uncompromised, the container image is signed, SBOM/CVE checks pass, or the Node host has an independent trust root. `docker diff` does not track files inside tmpfs; never read an empty diff as zero state changes.

### Step 4. Relating Back to R–T–G and Residual Risk

| Question | What the Lab Proved | Still `UNKNOWN` |
| --- | --- | --- |
| Does the process avoid low privileged UIDs? | Config `User` is `10001:10001` and container exited 0 | Host/kernel user-namespace internals if present |
| Does the container lack networking? | `NetworkMode` is configured `none` | Docker daemon/host integrity |
| Is rootfs read-only? | `ReadonlyRootfs=true` | Volume/tmpfs and external data mutations |
| Are capabilities dropped? | `CapDrop: ALL` in configuration | Kernel exploits or platform agent privileges |
| Are resources bounded? | PID/memory/CPU flags configured | Comprehensive Node/daemon-level DoS |
| Is the artifact T2 verified? | **No.** Image uses a public tag | Signer, provenance, release source, SBOM |
| Can it self-label G3? | **No.** Labels are just metadata | Independent Node/CI/IAM/data assurance |

### Step 5. Clean Up Strictly the Created Container

~~~bash
docker rm "$LAB_CONTAINER"
~~~

Never run `docker system prune`, `docker rm $(docker ps -aq)`, or delete images/containers outside the lab.

**Lab D PASS:** container runs under verified restrictions without network/host mounts/`privileged`; learner distinguishes **control configuration evidence** from **artifact/node/source trust evidence**, never self-claiming T3.

## 23. Lab E — Read-Only Audit: Evidence Sources by Profile

**Objective:** map the gap between "Pod labeled/Ready" and "workload meets risk/trust profile" using **read-only** Kubernetes info you are authorized to inspect. Never read Secrets, open exec sessions, edit policies/namespaces/Nodes, or claim Node/CI verification from one API object.

**Prerequisites:** Kubernetes context/namespace and Pod approved by the platform owner, `kubectl`, and `jq`. Users may hold only namespace-level rights; if cluster-scope access is absent, record `NOT_VERIFIED`. **Never** use `-A` to scan cluster-wide outside permissions.

### Step 1. Verify Context and Read Permissions

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"

kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list deployments -n "$NS"
kubectl auth can-i list networkpolicies -n "$NS"
kubectl auth can-i list rolebindings -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i create pods/exec -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i get nodes
~~~

`no` for `get secrets` or `pods/exec` can reflect **proper least privilege**. Execute only read-only steps permitted by RBAC; never edit roles or borrow another's service-account token to elevate access. An RBAC `yes` means permitted, **not** mandatory to run.

### Step 2. Extract Filtered Pod Metadata

~~~bash
kubectl get pod "$POD" -n "$NS" -o json |
  jq '{
    namespace: .metadata.namespace,
    name: .metadata.name,
    podUID: .metadata.uid,
    node: .spec.nodeName,
    serviceAccount: .spec.serviceAccountName,
    tokenAutoMount: .spec.automountServiceAccountToken,
    podSecurityContext: .spec.securityContext,
    containers: [
      .spec.containers[] |
      {
        name,
        image,
        securityContext,
        volumes: .volumeMounts
      }
    ],
    runtimeImages: [
      .status.containerStatuses[]? |
      {name, image, imageID, ready, restartCount}
    ]
  }'
~~~

Filter outputs to omit `env`, `envFrom`, Secret contents, container logs, or tokens. Even so, image paths/SA/Node/mount metadata can be sensitive; store in authorized evidence channels. If the Pod is recreated mid-read, Pod UID and `imageID` may change; record timestamps.

### Step 3. If Permitted, Inspect Namespace/PSS and Policies

~~~bash
kubectl get namespace "$NS" --show-labels
kubectl get networkpolicies -n "$NS"
kubectl get rolebindings -n "$NS"
~~~

If unauthorized to get namespaces or list `NetworkPolicy`/`RoleBinding`, **skip those commands** and record missing evidence. Present `NetworkPolicy` objects do not prove CNI enforcement; `security.example.invalid/profile: G2` on a namespace does not prove an approved risk record. `RoleBinding` names also omit full effective permissions; review `Role`/`ClusterRole` and cloud IAM with the right owners.

### Step 4. Only When Granted Node-Scope Permissions

~~~bash
NODE="APPROVED_NODE_NAME"

kubectl get node "$NODE" -o json |
  jq '{
    name: .metadata.name,
    providerID: .spec.providerID,
    unschedulable: (.spec.unschedulable // false),
    osImage: .status.nodeInfo.osImage,
    kernelVersion: .status.nodeInfo.kernelVersion,
    kubeletVersion: .status.nodeInfo.kubeletVersion,
    runtimeVersion: .status.nodeInfo.containerRuntimeVersion,
    conditions: [
      .status.conditions[]? |
      {type, status, reason}
    ]
  }'
~~~

**Limitation:** Node object/status comes from the Node's kubelet; it is not an independent proof of golden images, measured boot, or cloud IAM provenance—especially if host compromise is suspected. Platform/Cloud owners must supply image catalogs/launch templates/boot identity evidence and attestation where required by policy.

### Step 5. Compile Results per Trust Boundary

| Boundary | Evidence to Request/Verify | Permitted Conclusion |
| --- | --- | --- |
| Business/data | Owner, D0–D3 data, impact/likelihood scenarios | R1–R4 if substantiated; `UNKNOWN` if missing |
| Source/CI | Protected commits, signed releases, builder provenance | T0–T3 with verifier report; otherwise `UNKNOWN` |
| OCI image | Actual `imageID` + registry signature/digest/platform | Content identity; signature verified separately |
| Pod/admission | Effective `securityContext`, PSS, policies, and dry-run tests | Subset of controls, not total trust |
| SA/RBAC/cloud IAM | Bound roles, tokens/audience/cloud grants | Least-privilege review with owner |
| Network | `NetworkPolicy` + CNI/flow tests | True policy vs. mere object presence |
| Data/storage | PVC/CSI, encryption/retention/backup owner | Proven data risk controls |
| Node/runtime | Cloud image/Node identity, kernel/CRI, sandbox | Node docs + independent trusted source |
| Monitoring | API audit/host sensors, ingestion coverage, incident owner | Observed coverage or `GAP`/`UNKNOWN` |
| Exceptions | Scope, owner, TTL, approval, hit count | Valid or expired/unproven |

**Lab E PASS:** operates strictly within granted permissions; tabulates evidence/unknowns; never promotes tiers based on Pod Ready, Node Ready, or self-declared labels; leaves the cluster untouched.

## 24. Governance Runbook: From Workload Request to GO/NO-GO Decision

### 24.1. When to Trigger?

- New workload targeting production or staging with real data;
- Adding public ingress/egress, external code execution, plugins, or new tenants;
- Changing OCI registry/signer/build runner, Node pool/`RuntimeClass`, KSA/cloud IAM;
- Increasing data sensitivity, editing PVC/CSI, KMS, Secret access, or backup retention;
- An exception/hardening policy approaching expiry or violated;
- Actively exploited CVE, incident, or loss of logs/assurance sources;
- Operators requesting `privileged`, `hostPath`, runtime sockets, or `cluster-admin`.

### 24.2. Intake Template for Change Tickets

~~~text
WORKLOAD_RISK_REVIEW_ID:
Workload / namespace / environment / service owner:
Business owner and data owner:
Data classification D0–D3 and regulatory/contractual obligations:
Customer-facing? public ingress? outbound dependencies?
Untrusted input, code execution, plugins, tenant model:
Cluster/Node IAM, Kubernetes RBAC, ServiceAccount, secrets:
Host privileges, capabilities, mounts, runtime socket:
PVC/CSI/DB and cross-tenant/data-sharing risks:
Asset criticality: confidentiality / integrity / availability:
Threat scenarios and evidence for likelihood/impact:
Inherent risk R1–R4 with hard overrides:
Approved source commit / CI builder / image digest:
Signature/provenance/SBOM/vulnerability decision:
Admission, Pod policy, Node image/RuntimeClass/placement:
Telemetry/audit coverage and incident response owner:
Assurance vector T0–T3 with verifier/source/date:
Required profile G0/G1/G2/G3:
Residual risks, exceptions, compensating controls, expiry:
Approval from App, Platform, Security, IAM/Data and risk owner:
Decision: APPROVED / CONDITIONALLY_APPROVED / NO_GO / REVIEW
Re-evaluation triggers and evidence links:
~~~

Never put tokens, private keys, full customer data, kubeconfigs, raw Secret values, or unredacted logs into this ticket. Evidence links should require viewer authorization.

### 24.3. Decision Steps

1. **Check completeness:** are workload owner, data/asset scope, scenarios, and environment clear? If missing → `REVIEW`.
2. **Threat model:** what attack paths arise from user inputs/PR code/registry/tenants/network/Nodes? Score likelihood/impact per approved method; document assumptions and uncertainty.
3. **Classify:** assign D0–D3 and R1–R4; apply hard overrides for extreme privileges or compromise.
4. **Verify evidence:** check image digest/signer/provenance, Git/CI source, Pod policy, SA/IAM, Node/runtime, storage, network, and telemetry; rate T0–T3 **separately per boundary**.
5. **Select profile:** G0/G1/G2/G3, mandatory hard gates, and compensating controls; if T0, restrict to sandbox/quarantine rather than production promotion.
6. **Evaluate gates:** which controls have real evidence? Which rely on self-declared annotations/labels? Which are `UNKNOWN` or unhealthy sources?
7. **Exception review:** is an exception truly needed? Are scope, TTL, risk owner, and exit plan clear? Non-waivable hard gates return `NO-GO`.
8. **Approval:** App/Platform/Security/IAM/Data sign off their domains; risk owner records residual risk without substituting for technical verification.
9. **Deployment:** promote solely via approved CI/registry/admission/GitOps, monitoring source health and release/Node placement.
10. **Reassess:** on expiration, change triggers, critical CVEs, privilege/Node/source updates, and incident postmortems.

### 24.4. Stop Conditions

**`NO-GO` or quarantine-only** whenever any of the following holds:

- Source/OCI image signer/CI/registry is suspected compromised with no new trust root established;
- Untrusted tenant code has host access, runtime sockets, or production credentials;
- An application Pod outside exceptions requires `privileged`/`hostPath` to run;
- Production R3/R4 demands isolation/Node assurance the backend does not provide;
- RBAC/cloud IAM permits unreviewed broad escalation;
- D3 data appears in unapproved logging/registry/test environments;
- Critical security policies or SIEM/audits/agents are disabled without approved measures;
- Data/storage split-brain or tenant separation lacks sufficient evidence;
- Owner/incident response plan is missing, or technical evidence is self-declared rather than verified.

Certain situations permit **degraded/limited business operation** approved by the risk owner, yet never turn unmet technical states into PASS. During active intrusion, the incident commander may order immediate containment before completing full paperwork.

### 24.5. Review Completion Criteria

**Decision records** must include: risk scenarios, impact/likelihood evidence, trust-boundary vector, hard-gate test outcomes, exceptions/expiry, approved scope, sign-offs, timestamps, and review triggers. Records must link to rollouts/releases rather than sitting in disconnected spreadsheets with no Pod/Node artifact ties.

## 25. Runbook When Runtime Trust Degrades

Trust tiers can lose validity **after** deployment. Example:

~~~text
00:00  CI signed image digest accepted in production
02:00  CI signing identity reported compromised
02:05  New high-risk clusterrolebinding observed outside change window
02:07  Node runtime sensor heartbeat missing on a sensitive node pool
02:10  Dashboard still says "R2/G2 APPROVED"
~~~

At that point, the old approval record **no longer has valid evidence**. Separate directly observed facts from speculation.

### 25.1. What Can Change Without Modifying Pod YAML

- Signing key or builder source compromised → artifact assurance suspect.
- Node image/CRI/kubelet/LSM policy drift → runtime boundary assurance drops.
- IAM/`RoleBinding`/Secret access modified → blast radius expands.
- Registry tag/image index repointed or release signers changed → artifact identity/path altered.
- Cloud KMS grants, PVC/CSI permissions, or network policy/CNI enforcement changed → higher data or egress risk.
- Agent logs/API audits lost → **monitoring assurance `UNKNOWN`**, never proving absence of activity.

### 25.2. Operational Workflow on Severe Evidence

1. **Open incident/triage:** separate trustworthy evidence, timeline, impacted assets/Nodes/workloads, and unknowns—never just edit dashboard risk labels.
2. **Preserve:** retain API/registry/cloud audits, CI/attestation evidence, Pod UID/`imageID`/Node inventory, and runtime logs under proper permissions and chain of custody.
3. **Contain:** restrict traffic/egress, revoke credentials, or quarantine Nodes per incident commander. Cordon alone is not network isolation; never carelessly force-delete stateful Pods before fencing.
4. **Reclassify:** assess new risk and downgrade assurance on suspect components; mandate re-evaluation of co-located workloads or those sharing the signer/registry.
5. **Restore trust:** secure Git/CI/signing sources, rebuild images from verified sources, replace workloads/nodes as needed, rotate IAM/Secrets, and audit RBAC/policies.
6. **Validate:** independent image signatures/provenance, live Pod security, Node identity, egress/data/CI restoration, monitor/audit health, and functional SLOs.
7. **Close:** risk/security owners sign the new decision and record residual gaps; never close merely because Pods are Ready or alerts hit zero.

### 25.3. Example Evidence Ownership Split

| Investigation | Typically Suitable Owner | Evidence Source |
| --- | --- | --- |
| Signer/builder compromise | Supply-chain Security/CI team | Trusted CI audit, issuer, key revocation, rebuilds |
| API privilege change | IAM/Kubernetes Security | API audit, `RoleBinding` diffs, token identities |
| Node integrity loss | Cloud/Platform/IR | Golden image/instance audits, host sensors, bootstrap |
| Potential data exposure | Data owner/DB/Security | IAM/KMS, DB audits, object access, privacy team |
| Outage and recovery | App/SRE | Deployments, health probes, SLOs, synthetic tests |
| Missing monitoring | Logging/Security operations | Collector heartbeats, audit sinks, ingest-loss metrics |

**Never use a suspected compromised source as independent evidence**: a leaked signing key cannot re-certify artifacts by re-signing with the same key; root-compromised Node hosts can tamper with local logs.

## 26. Four Risk Review Scenarios with Sample Solutions

### 26.1. Case A — CI Runner Handling Internet Pull Requests

**Scenario:** A dev team wants to run code from public PRs. Code passes CI so the built Docker image has a digest; the runner downloads dependencies, runs container CLI commands, and produces artifacts.

**Synthetic input:**

~~~yaml
case: ci-untrusted-pull-request
data: D0
code_trust: T0
exposure: arbitrary-external-code
requested_controls:
  docker_runtime_socket: true
  cloud_role: artifact-publisher
  runner_pool: shared-with-production
  egress: unrestricted
claimed_risk: R1
~~~

**Assessment:** D0 data does not erase risks of container escape, credential theft, supply-chain poisoning, or impact on shared production workers. Hard overrides for runtime socket, cloud publisher role, and shared production pool must trigger **`NO-GO`** despite the self-claimed `"R1"`. Recommend **G0 quarantine** using ephemeral runners/VMs or strong sandboxes, zero secrets/production roles, tight egress, and blocking PR builds from signing/publishing releases. A signed image produced during build reflects artifact origin only—**not** trustworthy PR code.

**Expected outcome:** `NO_GO` for the initial design. PR testing can run in G0 once sandbox/identity/egress/Node boundaries are verified; this never elevates T0 code to T3.

### 26.2. Case B — D2 Customer API with Insufficient Node Assurance

**Scenario:** An API has public ingress and reads a database containing customer information. CI builds, image signatures, SBOM scans, and PSA Restricted all pass. However, the Node pool was provisioned by an old script lacking an approved golden image/launch template inventory, and kubelet/CRI version drift is unchecked. SRE proposes placing the Pod and "watching what happens."

**Synthetic input:**

~~~yaml
case: external-billing-api
risk: R3
profile: G2
assurance:
  artifact: T2
  pod_policy: T2
  identity: T2
  node_runtime: T1
  logging: T2
request: deploy_to_unverified_node_pool
~~~

**Assessment:** never average `(T2+T2+T2+T1+T2)/5` and call it T2. When G2 policy requires Node T2, the outcome for this target is **`NO_GO`**. Remediation: deploy to a Node pool built from reviewed trusted images/launch templates, verify IAM/bootstrap, node-agent health, and actual placement. If compensating controls genuinely mitigate boundary risk, risk owner/Security must decide under exception policy rather than relabeling Node T1 as T2.

**Expected outcome:** promote only once **critical boundaries** carry matching approved evidence, or under reduced scope with valid risk acceptance.

### 26.3. Case C — Platform Log Agent Needing Host Log Mounts

**Scenario:** A DaemonSet collecting container logs from host Nodes needs read-only host mounts for specific paths; PSA Restricted denies it. Someone suggests setting `enforce=privileged` on the namespace that also hosts applications.

**Assessment:**

1. Never turn off Restricted across the entire tenant app namespace.
2. Move the agent to a platform-owned namespace with governed RBAC/CI and policy exceptions.
3. Scope exact paths/mount permissions, signer/provenance, node pools, SA/cloud IAM, network egress to log backends, and retention.
4. Restrict host-access scope and ability to create other Pods; review log PII/credential exposure.
5. Maintain tickets, owners, TTL/periodic reviews, and agent health checks; alert on image/mount-path drift.

**Expected outcome:** **`CONDITIONALLY_APPROVED`** if host access is genuinely needed and risk/owner/security controls plus policy allow it; **`NO-GO`** if merely slapping `platform-agent=true` to bypass all gates.

### 26.4. Case D — Compromised Signer While Dashboard Remains "Approved"

**Scenario:** An image is signed, has an SBOM, and runs on a G3 Node pool. Security discovers the CI signing identity was used outside approved workflows; some Pods stay Ready, and runtime alerts show zero findings.

**Assessment:** artifact provenance evidence is suspected compromised. "Valid key signature" fails when the signer itself is untrusted; Pod Ready does not validate signers. Freeze promotions, scope affected digests/releases and signing roots, revoke/rotate keys/permissions per incident plan, rebuild on trusted builders, and re-verify the chain. Audit Cloud/API logs, data, credentials, and telemetry coverage. Never close the risk case by re-applying a `T3` annotation.

**Expected outcome:** `REVIEW`/`NO_GO` for affected releases per impact, escalate to incident triage on misuse indicators, and allow zero new production rollouts from the suspect source.

### 26.5. Case E — CNI Fails to Enforce `NetworkPolicy` Despite Existing Objects

**Scenario:** A namespace has a default-deny `NetworkPolicy` and the dashboard states "Network compliant," yet a platform migration swapped the CNI without running negative connectivity tests.

**Assessment:** `NetworkPolicy` **object existence** does not prove traffic is blocked. Check CNI capabilities, rollout/migration versions, allow/deny tests from authorized test Pods, cloud security groups/egress proxies, and telemetry. Where G2/G3 relies on isolation, mark `NETWORK_ASSURANCE=UNKNOWN` until proven.

**Expected outcome:** block sensitive promotions or route via verified paths; never downgrade the profile to G1 simply to skip CNI verification.

## 27. Governance Pitfalls Leading to Systemic Risk

### 27.1. Letting a Single Number Decide Everything

Risk is a property of **scenarios**. Two assets scoring 8 demand different actions if one protects a sensitive signing key while the other is a minor outage. Use hard overrides and asset/likelihood evidence rather than score thresholds alone.

### 27.2. Confusing Data Tiers with Trust Tiers

D0 public data can coexist with T0 untrusted code or massive host privileges; D3 data may be processed in a T2-provenance image requiring G3 isolation. Never alter data labels to relax policies.

### 27.3. Claiming "Kubernetes Namespace = Complete Tenant Isolation"

Namespaces partition API ownership, not host-kernel boundaries; co-located Pods share runtimes/kernels/cloud context. Select sandboxes/dedicated Node pools per threat model and verify network/CSI/host controls.

### 27.4. Treating Signed Images as Vulnerability-Free Guarantees

Signatures/provenance do not replace scanning, threat reviews, runtime detections, or incident response. A signed vulnerable release still needs remediation per exploitability/impact and patch sources.

### 27.5. Using Self-Declared Workload Labels as Evidence

`security.example.invalid/profile=G3` or `verified=true` can be written by Pod creators. Without protected admission/decision stores, labels are **metadata**, not verification.

### 27.6. Checking Only PSA While Ignoring RBAC and Cloud IAM

A Restricted Pod can still call the Kubernetes API with Secret/exec tokens or broad cloud roles if identity is misconfigured. Enforce separate IAM/SA guardrails and audit external sessions.

### 27.7. Applying One Namespace Policy to Every Workload Type

Apps needing no host access differ from node security agents. Putting both in a `privileged` namespace widens app permissions; split ownership and approval paths and use controlled narrow exceptions.

### 27.8. Letting Averages Hide Critical Gaps

T3 artifact + T3 IAM + T3 data + T0 Node does not equal T2; averages do not secure boundaries. Enforce minimum requirements and hard gates.

### 27.9. Treating Stale Evidence as Indefinitely Valid

Key rotations, newly exploited CVEs, release/Node edits, or log losses shift assurance. Enforce expirations/review triggers rather than trusting an old scan PASS.

### 27.10. Broad, Non-Expiring Exceptions

Wildcard waivers for `namespace=*`, global privileged PSA, or `imageVerify=disabled` often pose more danger than one broken workload. Exceptions must stay narrow, owned, timeboxed, and monitored for hit counts.

### 27.11. Assuming Existing `NetworkPolicy` Means CNI Enforcement

If the CNI lacks `NetworkPolicy` support or selectors/ports/DNS rules are wrong, objects exist while traffic flows freely. Run positive/negative connectivity tests.

### 27.12. Equating Zero Alerts with Zero Risk

Collectors/audits/runtime sensors can drop data, agent DaemonSets can miss new nodes, or log backends can lack permissions. Alert on coverage gaps and mark `UNKNOWN` instead of raising assurance.

### 27.13. Automatically Downgrading Tiers to Pass Policy

If a G2 check fails, fix the control or obtain an approved decision record—never alter `impact`, data class, trust labels, or namespace levels to manufacture a fake PASS.

### 27.14. Replacing Pods While Ignoring Compromised Identity/Data

New Pods may reuse leaked tokens/DB credentials or persistent PVCs. Governance recovery must audit IAM/key sessions, data integrity, and Node trust—not merely Deployment Ready.

### 27.15. No Owner for Residual Risk Acceptance

App developers know business impact, platform knows Node capabilities, Security knows controls, and Data owners know classification. Without a designated final risk acceptor and review deadline, exceptions linger unresolved.

## 28. Governance Acceptance Checklist by Risk Tier and Trust Tier

| Group | Verification Question | Evidence to Retain |
| --- | --- | --- |
| Asset owner | Are accountable team/business owner and on-call assigned? | Ownership registry, change tickets |
| Data class | Is D0–D3 confirmed by the Data owner? | Classification/retention policy |
| Impact | Are Confidentiality/Integrity/Availability and blast radius assessed? | Threat scenarios and business impact |
| Likelihood | Are exposure, exploitability, and existing controls substantiated? | Threat model, CVE/incident data |
| Risk tier | R1–R4 per scenario, including hard overrides? | Review record, rationale, dates |
| Unknowns | Are owner/data/exposure/trust gaps identified? | Gap list and remediation owners |
| Profile decision | Are G0/G1/G2/G3 and mandatory gates explicit? | Decision record, reviewer |
| Source | Are Git/commits/PRs protected and reviewed? | Protected branches, approved commits |
| CI builder | Do runner/workflow/trust identities fit? | Build provenance, workflow evidence |
| Artifact | Does the image use immutable digests; platform/index clear? | OCI manifest digest + release catalog |
| Signature | Do signer/issuer/trust root match policy? | Cryptographic verifier results |
| SBOM | Are components, coverage, and format valid? | SBOM artifact + version |
| Vulnerabilities | Are CVEs and exploitability handled per SLA/tier? | Scan results, patch plans, exceptions |
| Registry | Are push/pull/tag/delete permissions scoped and audited? | Registry IAM/audit |
| Pod privileges | No `privileged`/`hostPath`/host namespaces outside exceptions? | PodSpec, negative admission tests |
| Linux controls | UID/non-root, no-new-privs, seccomp, caps, rootfs? | PSS/policy validation, runtime observations |
| Namespace/PSS | PSA Restricted/Baseline matching profile/role? | Namespace labels/admission tests |
| Policy engines | Are VAP/webhooks/OPA/Kyverno/Gatekeeper healthy? | Policy versions, `failurePolicy`, exclusions review |
| Policy exceptions | Scope/owner/TTL/compensating controls? | Exception register and approvals |
| ServiceAccount | Dedicated SA with proper RBAC scope? | Authorization tests and `RoleBinding` reviews |
| Cloud IAM | Least-privilege workload identity/federation/STS? | IAM policies, cloud audits, trust bindings |
| Secrets | No secrets in images/logs/CI PRs; rotation design? | Secret manager audits/redaction tests |
| Node image | Approved golden image, kernel/kubelet/CRI/OS versions? | Cloud image catalog, node inventory |
| Node trust | `RuntimeClass`/Node labels/scheduling protected? | Trusted pool review, admission/placement tests |
| Tenant isolation | Untrusted code/data separated from sensitive boundaries? | Architecture/security isolation review |
| Network | CNI `NetworkPolicy` truly enforcing and egress scoped? | Positive/negative flow tests |
| Data storage | PVC/CSI/DB ownership, encryption/retention/backups? | Data owner/storage audits |
| Resource safety | Adequate requests/limits/quotas/DoS isolation? | Metrics, quotas, load tests |
| Logging | App/CRI/runtime/host/API audits collected in scope? | Source health, backend retention |
| Runtime detection | FIM/process/egress signals and blind spots understood? | Detection tests, rule versions |
| Privacy | Alerts/logs free of unneeded tokens/PII? | Redaction/unit tests, SIEM ACLs |
| Incident response | Containment/credential/data recovery runbooks ready? | IR drills and owners |
| Trusted rollback | Rollbacks avoid vulnerable/compromised artifacts? | Signed catalog/release verification |
| Automation | Manual bypasses/disabled rules detected? | GitOps drift and API audits |
| Evidence expiry | Review cadence for tiers/keys/nodes/CVE evidence? | Expiration/trigger schedulers |
| Final approval | Proper roles signed without total self-approval? | App/Platform/Security/Risk sign-offs |
| Residual risk | Gaps and limits transparent with owners? | Risk acceptance/`NO_GO` records |

**GO criteria:** **mandatory profile controls have proven evidence**, zero unhandled hard overrides exist, data/identity/node boundaries stay within scope, and owners sign off. A checklist marked `PASS` by self-assertion proves no live enforcement.

### 28.1. Matrix of Labs and Evidence

| Lab | Positive Test | Negative Test | Not Yet Proven |
| --- | --- | --- | --- |
| **A — JSON risk gate** | R1/R2 with T2 evidence → **simulated** `APPROVED` | R3 Node T1, host privileges → `NO_GO`; missing Node → `REVIEW` | Cryptographic/cloud verification of trust claims |
| **B — Rego hard gates** | Non-root/no-new-privs Pod passes local policy | `privileged`/`hostPath`/APE/missing seccomp denied | Full PSS, K8s admission, image signer/Node trust |
| **C — `kind` PSA** | Safe Pod accepted in Restricted | Incomplete Pod denied by Restricted; `privileged` denied in both | Full G2/T2 assurance or production SIEM auditing |
| **D — Docker sandbox** | Non-root, `network none`, `cap-drop ALL`, RO rootfs | Never infer signed image/trusted Node from config alone | Supply-chain assurance, microVM/cross-tenant isolation |
| **E — Read-only inventory** | Pod/Node/RBAC scope recorded with sources | Missing evidence marked `UNKNOWN`, never elevated | Independent cloud/CI/signer/attestation truth |

### 28.2. Situational Mandatory Verification Gates

| If Workload… | What Extra Checks Are Needed? |
| --- | --- |
| Executes external PR code | T0 code quarantine, zero prod creds, strong ephemeral isolation, restricted egress |
| Holds D3 data or KMS signing | Strong identity/key separation, higher-assurance Node/source, data access audits |
| Exposes public ingress | SSRF/RCE/DoS threat model, egress, patch SLAs, WAF/rate limits where appropriate |
| Holds host privileges for platform duties | Dedicated platform namespace/pool, scoped exception, signed image, audits, and TTL |
| Runs multi-tenant | Namespace/RBAC insufficient; verify host/kernel/network/storage boundaries and isolation |
| Uses PVCs/shared DBs | Ownership, encryption, snapshots, integrity, multi-writer/fencing |
| Was compromised or signer suspected leaked | Freeze/preserve/revoke/rebuild trust chain; never promote on stale labels |
| Lacks API audit/agent coverage | Mark `UNKNOWN`, restore telemetry, or apply controlled compensating paths |

### 28.3. Lesson Completion Reporting Rules

Learners must be able to **present evidence**, not merely report successful commands:

1. Why was risk classified at that tier, and which assumptions remain uncertain?
2. Why does the profile require those exact controls?
3. Which sources supplied artifact/Pod/Node/identity/telemetry evidence?
4. Which negative test proves each hard gate is enforcing?
5. If exceptions/gaps remain, who approved them, until when, and how will they be retired?
6. During an incident, who holds containment authority and where are clean recovery sources?

## 29. Self-Assessment Questions and Suggested Answers

### 29.1. Questions

**Q1.** What is the difference between inherent risk and residual risk?

**Q2.** Why can't "low risk" be assigned solely because data is D0 public?

**Q3.** Which four properties do D0–D3, R1–R4, T0–T3, and G0–G3 represent?

**Q4.** Under the training table, an asset with impact 3 and likelihood 3 receives which R tier? Is that always true for every organization?

**Q5.** If a critical signing service has low compromise probability yet extreme impact, why not rely on a small score?

**Q6.** When a workload lacks owner/data classification or Node evidence, what status should be assigned?

**Q7.** Can an image signed by the right signer be declared completely safe?

**Q8.** Distinguish image digest, tag, signature, build provenance, and SBOM.

**Q9.** If a signer/CI builder is compromised, does a previously signed image automatically remain T2?

**Q10.** Why can't a Pod with T2 verified image, T2 policy, yet T1 Node "average out" to T2?

**Q11.** Why can unreviewed PR code carry R4 risk yet run under the G0 quarantine profile?

**Q12.** Should an untrusted CI job be allowed to mount the Docker socket because "there are no secrets in the job"?

**Q13.** What levels does PSS have, and do they correspond directly to R1/R2/R3/G1/G2/G3?

**Q14.** Does PSA `enforce` apply per Pod or per namespace? What happens if a namespace label is changed to `privileged`?

**Q15.** Does `pod-security.kubernetes.io/audit=restricted` automatically enable an API audit backend/SIEM?

**Q16.** Why doesn't PSA Restricted verify image signers, Nodes, or image provenance?

**Q17.** Is calling a registry from a CEL `ValidatingAdmissionPolicy` to verify Cosign signatures a built-in default capability?

**Q18.** Are separate namespaces enough to guarantee two different tenants' Pods do not share a kernel?

**Q19.** Why is `security.example.invalid/trust-pool=verified` insufficient to prove a Node is trusted?

**Q20.** What does `Node Ready=true` tell us, and what does it leave unproven?

**Q21.** Does the presence of a `NetworkPolicy` object prove CNI is blocking traffic accurately?

**Q22.** Does standard Kubernetes `NetworkPolicy` natively define egress to FQDNs like `api.example.invalid`?

**Q23.** Why should ServiceAccounts not needing the Kubernetes API generally set `automountServiceAccountToken: false`?

**Q24.** Why can `get pods/log` still leak Secrets despite lacking `get secrets`?

**Q25.** Can granting `cluster-admin` to a T3-signed app change its risk tier?

**Q26.** Why can a Restricted Pod still create data risk via PVCs or cloud IAM?

**Q27.** What details must a `hostPath` exception for a platform log agent include?

**Q28.** Why are wildcard exceptions (`namespace=*`) or non-expiring exceptions dangerous?

**Q29.** Can a business-owner-signed exception replace technical evidence for a `FAIL` gate?

**Q30.** If a build-time scan PASSED yet an actively exploited CVE emerges tomorrow, what must change?

**Q31.** If zero alerts appear after upgrading a logging agent, can monitoring assurance be raised?

**Q32.** In Lab A, why must `billing-node-gap` be `NO_GO` while `unknown-node` is `REVIEW`?

**Q33.** In Lab A, does `SANDBOX_ONLY` mean it can be deployed to production?

**Q34.** In Lab B, does a Rego good-Pod PASS prove Kubernetes PSA and image signatures PASS?

**Q35.** In Lab C, why can a partial Pod pass Baseline dry-run yet fail Restricted?

**Q36.** In Lab C, does a rejected privileged dry-run prove production SIEM fired an alert?

**Q37.** In Lab D, do `network none`/cap drop/RO rootfs verify code/CI/node trust?

**Q38.** In Lab E, if the learner lacks permission to read Nodes/`RoleBinding`s, should they mark `PASS` or `NOT_VERIFIED`?

**Q39.** When a signing identity or Node is suspected compromised at runtime, how must R/T/G records be updated?

**Q40.** Beyond the Deployment, what resources and permissions must be revoked when deleting a workload?

### 29.2. Suggested Answers

1. **Inherent risk** is scenario risk before accounting for control effectiveness; **residual risk** remains after controls are proven active, not merely written on paper.
2. D0 covers only public data; untrusted code, host sockets, Kubernetes/cloud IAM, or service outages can still cause severe impact.
3. D = data sensitivity; R = threat-scenario risk; T = boundary evidence assurance; G = control/deployment profile.
4. `3 × 3 = 9` → R3 in the illustrative table. Thresholds are not universal; laws, impact, and overrides vary.
5. Extreme-impact scenarios trigger hard gates/obligations rather than being softened by averages or unverified low likelihood.
6. `UNKNOWN`/`REVIEW`, or `NO-GO` when mandatory gates are missing. Use an isolated sandbox only if policy permits and an owner exists.
7. **No.** Signatures check integrity/identity claims against a trust root; they do not prove zero CVEs, an uncompromised signer, or clean runtime/Nodes.
8. Tag is a mutable name; digest identifies OCI content; signature verifies origin claims via key/identity; provenance describes source/builder/materials; SBOM lists components with finite coverage.
9. Not automatically. Investigate compromise scope, revoke signers/keys/issuers, secure release pipelines, and re-verify from independent sources.
10. Nodes are a boundary controlling Pods/volumes/credentials; T1 at a critical boundary must be fixed or follow an approved compensating path, never averaged away.
11. R4 reflects damage potential if untrusted code escapes; G0 is an **isolated execution path**, not a certificate promoting T0 code to trusted.
12. **Not by default.** Runtime sockets can spawn or manage containers/hosts and affect co-tenants; no secrets in the job does not guarantee the Node/daemon lacks privileges.
13. `Privileged`, `Baseline`, `Restricted`. They are Pod security standards, **not** the R/T/G framework.
14. PSA mode is namespace-scoped; downgrading to `Privileged` permits dangerous Pods outside exceptions, exposing all tenant workloads in that namespace.
15. **No.** PSA audit mode and the Kubernetes API audit sink/policy are separate mechanisms; verify the actual backend/ingestion.
16. Restricted validates a subset of Pod security fields; signers/registries/CI, IAM, Nodes, networking, data, and runtime need separate controls.
17. No. CEL admission expressions do not natively perform network verification against registries/Cosign; integrate a dedicated verifier/admission architecture.
18. **No.** Pods in different namespaces can still share Nodes/kernels/runtimes; evaluate isolation, networking, storage, and cloud IAM.
19. Labels can be edited by actors or kubelets unless policy-protected; require protected labeling, Node/`RuntimeClass`/IaC verification, and placement tests.
20. Node Ready indicates kubelet health status; it does not prove golden image/firmware/kernel integrity, cloud IAM, or absence of host compromise.
21. **No.** Requires CNI support, accurate selectors/ports, and positive/negative connectivity tests.
22. Standard native `NetworkPolicy` lacks FQDN egress policies; use platform-managed CNI extensions/proxies/egress gateways if needed.
23. Reduces API token exposure surface and blast radius. If the app needs the API, grant scoped audience/TTL/RBAC rather than baking static tokens into images.
24. Apps may accidentally log JWTs/Secrets; readers of `pods/log` can view that output even without `get secrets` API access.
25. **Yes.** Image trust does not offset cloud/Kubernetes privilege escalation; admin privileges trigger a high-impact override.
26. PSS does not check DB permissions, PVC data integrity, cloud IAM, token leaks, or cross-tenant egress.
27. Namespace/SA/image/path/read-only/owner/ticket, justification, compensating controls, independent approval, TTL, hit count, and exit plan.
28. Wildcards widen scope to unrelated assets and survive changes/incidents; missing expiry causes permanent security downgrades.
29. **No.** Risk acceptance only accepts residual risk per policy; it never turns `unverified` into `verified` or overrides non-waivable gates.
30. Re-evaluate exploitability/impact, raise risk/priority as needed, inspect runtime exposure, patch/rebuild from verified sources, evaluate compensating controls, and handle incidents.
31. **No.** Zero alerts may indicate collection gaps; inspect heartbeats/drops/ingest lag/rules and keep `UNKNOWN` if missing.
32. Billing Node T1 is **known non-compliant** with required assurance → `NO-GO`; `unknown-node` **lacks data** → `REVIEW`. Neither may promote.
33. No. It authorizes **isolated sandbox test execution** when conditions PASS, never production approval for T0 code.
34. **No.** Conftest runs static checks under demo policy and verifies neither Kubernetes API server admission, signers, CI, nor Node/cloud evidence.
35. Baseline omits Restricted requirements like `runAsNonRoot`/explicit APE `false`/drop `ALL`/`RuntimeDefault`; Restricted checks more fields.
36. No. Dry-run proves admission decisions on `kind`, not whether production API audit backends/SIEMs are enabled or capturing records.
37. **No.** Docker flags constrain runtime; artifact digest/signature/provenance and Node trust require separate verification.
38. `NOT_VERIFIED`/`UNKNOWN`—never self-escalate or infer from Pod Ready; contact an authorized owner to gather proper evidence.
39. Downgrade/re-assess assurance at affected boundaries, reclassify exposure/risk, freeze/preserve/contain, revoke credentials, and rebuild/verify the trust chain rather than keeping old `Approved` labels.
40. Audit ServiceAccounts/RBAC, cloud IAM/STS, Secrets, PVCs/object storage/backups, ingress/DNS, registry credentials, CI grants, encryption/KMS, audits/retention, and orphaned resources.

### 29.3. Evidence-Graded Capstone Exercise

A team submits a "G3/T3" dossier for a system processing restricted documents:

~~~text
Data: D3 — regulated customer documents
Public exposure: upload API to external clients
CI: image digest pinned, a signature exists
Signer: identity not validated by independent verifier
Pod: PSA Restricted, non-root, drop ALL capabilities
KSA: one RoleBinding grants list secrets in namespace
Node: Ready, no approved image/boot attestation evidence
NetworkPolicy: default-deny object exists, CNI enforce untested
SIEM: 0 alerts in 7 days, collector heartbeats absent for 2 nodes
Backup: last restore drill UNKNOWN
Approval: application team self-signed the entire profile
Requested decision: APPROVED for production
~~~

**Learner tasks:**

1. Identify at least eight points of **insufficient evidence** or excessive privilege across trust boundaries.
2. Distinguish directly observed facts (PodSpec, Node Ready, policy object) from unverified assertions (trusted signer, CNI enforcement, T3).
3. Determine required data/risk/profile without **guessing `likelihood=1`** before a threat review.
4. Recommend **`NO-GO`/`REVIEW`** with concrete prerequisites to reach `APPROVED`, plus owners per action.
5. Propose one positive/negative admission test and one network connectivity test in an appropriate sandbox without touching production.
6. Explain how to grant narrower permissions than `list secrets` without reading Secret values during review.
7. Outline options if the risk owner demands urgent deployment while non-waivable hard gates remain unmet.

**Grading guide:** signature presence is insufficient without issuer/identity checks; Restricted Pod does not secure IAM/Node/network/storage; Node Ready does not prove golden images; `NetworkPolicy` presence does not prove CNI enforcement; "0 alerts" with missing agent heartbeats is a **coverage gap**; `list secrets` and self-approval must be fixed; `UNKNOWN` restore drills impair recovery readiness. Learners must produce a decision record listing technical gaps, owners, remediation, re-tests, and expiry—never using a G3 label to claim safety.

## 30. References and Follow-Up Practice

### 30.1. Risk Management and Container Governance

- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): methods for identifying threats, likelihood, impact, and uncertainty; does not prescribe this training R/T/G table verbatim.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): Govern, Identify, Protect, Detect, Respond, Recover, and risk-based governance principles.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): layering image/registry/orchestrator/container/host risks and controls.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): governance of secure development, build/release practices, and artifact integrity.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): response, recovery, and process improvement by risk/impact.
- [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): verifiable Kubernetes hardening controls.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lifecycle, rotation/revocation, and credential protection.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security logging, privacy, redaction, and evidence protection.

### 30.2. Kubernetes Admission, Policy, Nodes, and Identity

- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, Restricted levels and versioned security controls.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit labels, namespace policies, and version pinning.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission stages in the API request lifecycle.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): bounded CEL validation and policy bindings.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, seccomp, rootfs, and privilege escalation.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole/Binding, verbs/resources, and `resourceNames`.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identities, token projection, and Kubernetes API authorization.
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): scoping access, rotation, and preventing Secret leaks.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress/API semantics and CNI supportability.
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): Node objects, conditions, and kubelet.
- [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): kubelet permissions and `NodeRestriction`.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): sandbox handlers and scheduling requirements.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): bounding resource consumption across namespaces/tenants.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): authenticated API actor/action evidence per audit policy/backend.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): container/CRI/node logs and collection.

### 30.3. Supply Chain, Policy-as-Code, and Runtime

- [OCI — Image Specification](https://github.com/opencontainers/image-spec): image manifests, platform indexes, and content-addressed digests.
- [Sigstore — Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/): verifying signatures, identity/issuer/trust policies for OCI artifacts.
- [SLSA — Supply-chain Security Framework](https://slsa.dev/spec/): build provenance, trustworthy builders, and attack scenarios.
- [Open Policy Agent — Rego](https://www.openpolicyagent.org/docs/policy-language): policy language for data-driven decisions with explicit rules.
- [Conftest — Documentation](https://www.conftest.dev/): testing YAML/JSON/Terraform/Kubernetes manifests with OPA/Rego in CI.
- [OpenGitOps — Principles](https://opengitops.dev/): versioned desired state and continuous reconciliation.
- [Falco — Runtime Security](https://falco.org/docs/): behavioral process/file/network detection and source limitations.
- [Docker — Resource Constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory constraints and Docker container limits.
- [Docker — Container Run CLI](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, `--cap-drop`, `--network`, `--user`, `--tmpfs`.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): creating sandbox Kubernetes clusters and targeted cleanup.
- [jq — Manual](https://jqlang.org/manual/): processing JSON/JSONL and unit checks in classification labs.

### 30.4. From Documentation to Organizational Policy

Steps to turn the lesson model into real workflows:

1. **Adopt an official risk framework:** risk appetite, impact categories, likelihood criteria, required evidence, legal obligations, and designated authorities. R1–R4/D0–D3/T0–T3/G0–G3 are a starting point, not a ready-made enterprise standard.
2. **Build an owned inventory:** workloads, data, tenants, image/Node pools, namespaces, Secret/IAM/CSI/network dependencies, and incident contacts.
3. **Enforce hard gates:** CI/source, signed/approved artifacts, admission, RBAC/IAM, Node/security baselines; each control paired with positive/negative tests.
4. **Protect decision inputs:** never trust tenant self-declared app labels; verification reports and approvals require proper write/read controls and auditing.
5. **Track residual risk:** exceptions with TTLs/owners, posture drift, CVE/signing incidents, telemetry loss, Node/IAM changes; trigger automatic re-reviews.
6. **Practice response/recovery:** rebuild images/Nodes from verified sources, rotate credentials, verify data integrity, and prevent regressing into faulty states.

**Scope limitation:** examples and thresholds in this lesson do not replace legal texts, compliance audits, or security architecture reviews. Before production rollout, check exact Kubernetes/OPA/Conftest/Docker/CSI/CNI/cloud versions, authorization capabilities, managed control-plane features, and internal security policies. Never treat unexecuted lab commands as verification of a production cluster.

---

**Core takeaway:** **Risk classification, data sensitivity, assurance level, and control profile are distinct axes.** A workload does not become safe simply by being labeled R1 or T3, carrying an image signature, or having a `Ready` Pod. DevSecOps decisions must rest on **threat scenarios and impact**, verify evidence at every trust boundary (**source/build → image/registry → Pod/identity → Node/network/storage → runtime/monitoring**), enforce **hard gates and separation of duties**, and explicitly track exceptions/expiry and residual risk. **`UNKNOWN` is not `PASS`; never average strong evidence across one failing critical boundary.** When evidence degrades, re-evaluate and restore from trusted sources before resuming sensitive access or traffic.
