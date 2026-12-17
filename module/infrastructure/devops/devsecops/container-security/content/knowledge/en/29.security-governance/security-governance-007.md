# Evaluating Container Image, Runtime, and Container Service Suppliers

> **Context:** This Knowledge lesson belongs to the **Security Governance** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking across build, distribution, and workload execution: image design, vulnerability scanning, SBOM, registry protection, Linux privileges, secrets, Pod/Kubernetes policy, runtime monitoring, and incident response. This lesson answers the question: **how do you evaluate an image, runtime, or container service supplier based on risk, evidence, and operational capability, rather than relying only on brand reputation or a single certificate?**

**Core principle:** A supplier trust decision cannot be reduced to “reputable registry,” “image with few CVEs,” “widely used runtime,” or “certified cloud provider.” You must verify the **exact artifact/digest, supply path, trust boundary, operational responsibilities, refreshable evidence, incident response clauses, and exit strategy from lock-in**. Distinguish between **a supplier advertising a control** and **the customer having configured and verified that the control is effective**.

> **Safe practice rules:** Names such as `registry.example.invalid`, `supplier-a`, digests `sha256:REPLACE_WITH_...`, domains, costs, SLAs, scores, and evidence IDs in this lesson are **synthetic data for learning**, not evaluations of real suppliers. Only test against authorized sandbox images/registries/clusters; never send secrets or customer data to public scanning services; never install or swap runtimes, controllers, CNIs, admission components, or modify production Kubernetes clusters. All `kubectl`/`docker`/`cosign`/`syft`/`grype` commands are examples for hands-on practice against approved artifacts and must not be interpreted as having been executed or verified in this text.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish supplier categories: **publisher/base image**, builder/CI/registry/scanner, **container runtime/sandbox runtime**, managed Kubernetes services, CaaS/PaaS platforms, and supporting infrastructure providers.
2. Draw trust boundaries from source code and dependencies to OCI artifacts, registries, node runtimes, Kubernetes API, and cloud services.
3. Classify criticality by code trust level, runtime privileges, data sensitivity, multi-tenancy, network exposure, and RTO/RPO objectives.
4. Define **exclusion conditions (hard gates)** before using scores to compare suppliers.
5. Collect and evaluate evidence for provenance, SBOMs, image signatures, reproducibility/attestations, security advisories, patch cadence, EOL, licensing, and support.
6. Inspect runtime characteristics: OCI/CRI support, kernel/VM separation, sandbox isolation, host hardening, privileged control-plane access, compatibility, auditing, and update procedures.
7. Evaluate registry, build, scanning, and managed Kubernetes services across IAM, encryption/KMS, network isolation, auditing, patch responsibility, incident notification, DR, and backup.
8. Distinguish contractual/certification commitments from control scope and evidence inside the organization’s own environment.
9. Design an **RFI/RFP question bank**, evidence register, responsibility matrix, and weighted scoring model with exceptions and approval authority.
10. Perform **read-only and safe** verifications on image digests, metadata, attestations, node runtime inventory, Pod images, and registry access.
11. Plan post-procurement supplier risk controls: reassessment, CVE disclosure, SLA/SLO tracking, incident drills, migration/exit, and lock-in mitigation.
12. Complete sandbox labs, sample evaluation tables, acceptance checklists, and conditional recommendation reports.

## 2. Opening Scenario: Three Promises and One Common Risk

An enterprise is preparing to deploy a transaction-processing API. The architecture team proposes three options:

- **Option A:** Use a base image from a familiar publisher, build the application in internal CI, push to a private registry, and run on self-managed Kubernetes.
- **Option B:** Use a managed container/Kubernetes service whose provider promises “secure and self-patched infrastructure.”
- **Option C:** Use an image/runtime/registry bundle from a third-party vendor with an integrated vulnerability scanning dashboard.

Sales materials for all three claim “enterprise-grade security.” However:

- In A, the enterprise bears greater responsibility for node OS, CRI, CNI, and cluster upgrades, while retaining high control over the build and digest pipeline.
- In B, the provider may manage the control plane and some node components, yet applications, RBAC, workload IAM, network policies, and secrets may still belong to the enterprise.
- In C, the scanning tool may produce polished reports while the vendor does not guarantee source provenance, complete SBOMs, CVE patching timelines, or data export paths for leaving the service.

**The right decision** is not defaulting to A, B, or C. You need to build a responsibility matrix, collect **evidence for the specific version and service actually proposed**, identify hard gates, examine trade-offs, and apply scoring only after minimum thresholds are met.

### 2.1. Questions That Can Change the Outcome

| Question | Why it matters |
|---|---|
| Who controls the base image and signs release digests? | Verifies artifact origin and protection against supply-chain tampering |
| Who patches the kernel/runtime/CNI, and how quickly? | Escape/isolation risk depends on the node stack, not just the image |
| Where do registry/CI secrets live, and who can push/deploy? | Ability to push malicious images can defeat runtime protection layers |
| Do data/logs/backups cross other tenants/regions/vendors? | Privacy, residency, retention, subpoena/access policy |
| Can images, manifests, keys/identities, events, and backups be exported from the vendor? | Prevents lock-in or inability to recover during outage/exit |
| When the vendor is compromised, how do notification and containment work? | MTTD/MTTR, evidence chain, authority to freeze deployments and rotate |

## 3. Supplier Classification: Do Not Lump Everything into One “Container Platform” Box

| Supplier type | Product / touchpoint | Prominent risks | Examples of needed evidence |
|---|---|---|---|
| **Image publisher** | OCI base/application images | Unclear provenance, vulnerable dependencies, mutable tags, EOL | Publisher identity, digest, SBOM, signature, advisory/patch history |
| **Image builder/CI** | Build runners, toolchains, workflows, provenance | Credential exfiltration, poisoned builds, artifact substitution | Build identity, isolation, attestation, runner patching, retention |
| **Container registry** | Push/pull, auth, storage, replication | Registry account takeover, tag overwrite, public exposure | IAM, immutable tags, audit, encryption, availability/restore |
| **Scanner/SBOM service** | Dependency inventory, CVE reports | False negatives, stale feeds, source/data leakage | Coverage, database freshness, data handling, re-scan process |
| **OCI runtime/CRI distribution** | containerd, CRI-O, runtime shims/runc | Kernel boundary, runtime CVEs, host privileges, compatibility | Supported versions, advisories, default isolation, patch/test cadence |
| **Sandbox/runtime-isolation provider** | gVisor, Kata Containers, VM-based isolation | Compatibility trade-offs, VM/kernel/hypervisor boundary, escape risk | Architecture, supported syscalls/OS, limitations, performance tests |
| **Managed Kubernetes/CaaS** | API/control plane, nodes, networking, upgrades | Shared responsibility ambiguity, cluster admin, region/tenant boundaries | SLA, patch ownership, IAM/network/audit/DR, isolation architecture |
| **Secrets/KMS/observability add-on** | Keys, tokens, logs, policies, agents | Data access, privilege escalation, opaque trust and retention | Cryptographic controls, permissions, data residency, event integrity |

Open-source tools do not necessarily have a single “vendor.” Distinguish among the **upstream project**, **downstream distributor**, **commercial support provider**, **hosting operator**, and **deploying organization**; each has different permissions and SLAs.

### 3.1. One Service Can Play Multiple Roles

A cloud provider may sell registries, managed Kubernetes, CI, image scanning, key management, and logging. Do not automatically assume “approved supplier X” means every **service X** is approved at the same risk level. Each service, region, tenancy mode, support tier, and feature configuration is a separate assessment object.

### 3.2. The Assessment Target Must Be Uniquely Identifiable

~~~yaml
assessment_id: SUP-CONTAINER-2026-EXAMPLE
supplier_legal_entity: "Example Supplier Ltd (illustrative)"
service: "Managed Kubernetes + Registry"
regions: ["lab-region"]
tenant_model: "shared-control-plane / dedicated-nodepool (to verify)"
contract_and_sla_version: "draft-x"
product_version: "specific runtime/platform release to verify"
customer_workload: "internal-api; synthetic test data"
evidence_as_of: "YYYY-MM-DD"
security_owner: "platform-security"
procurement_owner: "vendor-management"
status: "PENDING_EVIDENCE"
~~~

**Do not** merely record “using cloud A” or “using Python image” and assign security scores; you must know the repository, tag/digest, publisher, product edition, feature set, and evaluation date.

## 4. Trust Boundaries in the Container Supply Chain

~~~text
         Source repository + dependencies
                     |
                     v
     CI builder / runners / secret issuance
                     |
                     v
  OCI image + SBOM + provenance + signatures
                     |
                     v
   Registry: IAM, immutability, retention, audit
                     |
                     v
  Kubernetes admission / deployment controllers
                     |
                     v
  Node kernel / containerd-CRI-O / OCI runtime
                     |
                     v
    Pod: identity, filesystem, mounts, network
                     |
                     v
     Data, keys, cloud APIs, downstream users
                     |
                     v
       Logs, detection, IR, backup, recovery
~~~

A **trust boundary** exists wherever artifacts, identities, or administrative privileges are handed off:

1. **Source → Builder:** Can the vendor read source code or CI secrets? Are builds isolated from other customers’ workloads?
2. **Builder → Artifact:** Is there proof that the artifact digest originated from the expected workflow/commit and was not altered after build?
3. **Artifact → Registry:** Who holds rights to push, overwrite tags, delete, replicate, and modify access policies?
4. **Registry → Cluster:** Does admission verify digest/signature/trust identity, or does it simply pull images by tag?
5. **Cluster → Node/runtime:** Who patches kernel/shim/CNI; can a Pod request privileged/hostPath/runtime socket access?
6. **Runtime → Cloud/data:** How are workload identity, metadata service, egress, secrets, and shared volumes constrained?
7. **Telemetry → SIEM/IR:** Do logs contain secrets/PII, who can delete them, and can the vendor block forensic evidence export?

### 4.1. Risk Does Not Combine Linearly

A vendor with a very strong runtime sandbox that still lets users pull unsigned images, mount the Docker socket, and run with default cluster-admin still carries a large blast radius. Conversely, a well-signed image running on an unpatched host kernel with permissive admission remains risky. Evaluate the **composed system**, not isolated components alone.

## 5. Supplier Lifecycle Governance Process

~~~mermaid
flowchart LR
    A["Need / scope"] --> B["Asset & risk tier"]
    B --> C["Hard gates"]
    C --> D{"Sufficient evidence?"}
    D -- "No" --> E["HOLD / request documentation"]
    D -- "Yes" --> F["Technical & contract review"]
    F --> G["PoC sandbox + safe checks"]
    G --> H["Score + residual risk"]
    H --> I{"Authorized approval?"}
    I -- "No" --> E
    I -- "Yes" --> J["Onboard + continuous monitoring"]
    J --> K["Reassess / renew / exit"]
~~~

### 5.1. Decision States

| State | Meaning |
|---|---|
| **NOT_EVALUATED** | Scope/evidence not yet gathered; cannot self-conclude “safe” |
| **PENDING_EVIDENCE** | Supplier needs to provide documentation, artifact samples, or questionnaire responses |
| **FAIL_HARD_GATE** | A mandatory condition failed; do not deploy into the corresponding production scope |
| **CONDITIONAL_APPROVAL** | Permitted only within a specific scope/risk tier, with compensating controls and remediation deadlines |
| **APPROVED** | Passed mandatory gates and received risk-appropriate authorization |
| **SUSPENDED/QUARANTINED** | An incident or new evidence requires halting continued use |
| **RETIRED/EXITED** | Data/workloads/keys migrated; permissions and contract terminated |

Do not equate “completed questionnaire” with **APPROVED**: unverified responses, EOL artifacts, or missing patching processes must be logged as unaddressed risks.

### 5.2. Risk-Based Assessment Tiers

- **Tier 1 — Critical:** Runtimes with node/cluster privileges, shared multi-tenant control planes, images serving sensitive Internet-facing applications, KMS/registries deploying to production. Requires deep evidence, contractual SLAs, PoC, and exit testing.
- **Tier 2 — High:** CI/build services, scanners with read access to private source code, registries for important internal applications, vendor policy controllers. Requires technical reviews + limited PoC + periodic reassessment.
- **Tier 3 — Moderate:** Images handling only non-sensitive synthetic/batch workloads, low-privilege sandbox utilities. Still requires provenance, digest pinning, license/patch basics, and time-bound approval.

Tiers serve as a **reference framework**, not a legal classification. Internal policies, regulated-industry data, jurisdiction, and incident impact can elevate a tier.

## 6. Systematic Risk Assessment Before Scoring

### 6.1. Input Variables

| Factor | Low | Medium | High |
|---|---|---|---|
| Workload type | Synthetic CI test | Internal service | Production internet-facing, multi-tenant |
| Vendor/agent privileges | Read-only metadata | Read registry/workload | Push/deploy, cluster-admin, access to keys |
| Data | No real data | Internal data | PII, financial data, secret keys, regulated data |
| Blast radius | Single sandbox namespace | Single cluster/region | Multiple regions, node/runtime/control plane |
| Exit capability | OCI standard + export ready | Partially dependent on proprietary APIs | Artifacts/data/keys trapped inside vendor |
| Recoverability | Tested RTO/RPO and backups | Runbook exists but untested | Prolonged vendor outage with no fallback plan |
| Transparency | Clear source/provenance/advisories | Provided only under NDA | Cannot inspect config, patching, or incidents |

### 6.2. A Risk Statement Must Contain All Three Elements

> **If** a vendor build runner is compromised and holds rights to sign/push production images, **then** an attacker could publish an untrusted digest that passes admission, **leading to** compromise of multiple Pods; risk is reduced through signer identity verification, separation of duties, immutable image references, restricted push scope, and runtime admission.

Pattern: **cause/event** → **attack path/impact** → **controls + evidence** → **residual risk + owner**. Avoid vague notes such as “supply chain risk: medium” without describing the path and assumptions.

### 6.3. Distinguish Vulnerability Count from Exposure

CVE counts for one image are insufficient to compare two publishers because tools, OS distros, feed freshness, image size, and package inventories differ. Examine:

- Vulnerability applicability, severity, exploitability, internet exposure, known exploited status (if any), and affected workloads.
- Patch availability, fix latency, and service-level commitments.
- Quality of VEX/false-positive triage and access to advisories.
- How old artifacts are retained in the registry and policies blocking redeployment.

An image reporting “0 critical CVEs” from a scanner with stale feeds may be riskier than an image with a transparent issue tracker and rapid fixes. Do not use scan counts as the sole metric.

## 7. Hard Gates: Conditions That Cannot Be “Compensated” by Score

A procurement process easily fails when strong scores on price and features offset missing artifact controls or unacceptable data risks. Therefore **hard gates** must be separated from weighted scoring.

### 7.1. Hard Gates Table by Service Type

| Mandatory gate | Applies to | Expected evidence | When not met |
|---|---|---|---|
| Verify publisher/organization and image distribution path | Image/registry | Official domain/repo, maintainer identity, release/digest provenance | HOLD/REJECT artifacts without a trusted entity |
| Ensure artifact immutability / digest identification | Image/build/registry | Digest/OCI manifest; policy preventing tag substitution | Do not deploy to production using ambiguous tags |
| Separate push/sign/deploy controls by role | CI/registry/platform | IAM matrix, signer controls, audit logs | Do not use for critical releases |
| Active security advisory process and patch support | Image/runtime/node | EOL policy, supported releases, CVE disclosure, patch path | Exclude EOL without approved containment |
| Least-privilege and auditing for administrative rights | Runtime/managed service | RBAC/IAM, access logs, break-glass controls | Do not grant production admin access |
| Valid usage scope for data, secrets, and backups | Hosted services | DPA/contract, subprocessors, region, retention/deletion, encryption access | HOLD if policy/legal requirements are violated |
| Clear shared responsibility and IR notification terms | Managed services | RACI, support matrix, incident contact, notification terms | Do not onboard sensitive data |
| Viable recovery/export plan or exit path | Critical platforms | Restore evidence, export interfaces, exit test | Do not rely solely on a vendor if recovery is impossible |

**Note:** Every upstream open-source image does not necessarily need the exact same signing mechanism as a commercial supplier. If an ecosystem lacks publisher signatures, the organization can build a **vendor-neutral verified mirror/rebuild + private signing + admission + risk acceptance** pipeline. The true gate is **having an artifact origin verification chain suited to the tier and the ability to block untrusted artifacts**, rather than forcing one specific tool on all vendors.

### 7.2. Distinguish FAIL from PENDING

- **FAIL:** The vendor confirms audit logs are unsupported even though production requires auditing; data processing violates policy; the release is EOL without an approved mitigation.
- **PENDING:** The vendor has not yet sent penetration test reports or only has an older SOC report; follow-up is needed—neither score “0” as a confirmed FAIL nor “5” as passed.
- **CONDITIONAL:** A feature is missing, yet the organization controls the risk via private network isolation/extra monitoring with a named owner, scope, expiry, and plan; a risk approver must sign off.

### 7.3. Hard Gates Must Also Be Measurable

Do not write gates such as “vendor is secure” or “compliant” because they lack verification criteria. Instead, write for example:

> “Every production image is deployed by immutable digest and has its signer/workflow identity verified by policy as appropriate; if no publisher signature exists, a signed trusted internal rebuild/mirror must be used, with an approved time-bound exception.”

**Passing evidence:** policy definition + denied sample in sandbox + release digest + audit record, not merely a feature-description PDF.

## 8. Assessing Transparency and Evidence Reliability

### 8.1. Evidence Ladder

| Level | Evidence type | Further work needed |
|---|---|---|
| E0 — Marketing | Slides, “secure by design” website, certification logos | Use only to initiate questions |
| E1 — Self-attested | Signed questionnaire, security whitepaper | Check consistency and validity period |
| E2 — Independent documentation | SOC report, audit certificate/scope, pen-test summary | Read scope/exceptions; do not extrapolate |
| E3 — Real artifacts | SBOM, signed digest, provenance, release notes, CVE history | Verify cryptographically and technically |
| E4 — Sandbox testing | Admission deny, image verification, access audit, restore/exit PoC | Record commands, versions, outputs, negative controls |
| E5 — Operational over time | Patch history, incident SLOs, follow-up findings, recurring monitoring | Reassess periodically and after incidents |

Do not mark “has SOC 2” as sufficient if the report scope excludes the purchased service/region, the audit period is stale, or qualifications affect critical controls. **Certificates are inputs**, not replacements for technical verification.

### 8.2. Standard Evidence Register

~~~yaml
assessment_id: SUP-CONTAINER-2026-EXAMPLE
evidence_id: EVID-IMAGE-004
control: "artifact-identity-and-provenance"
supplier_service: "registry + image build (sandbox scope)"
claim: "release images have trusted provenance"
source: "signed OCI digest + attestation, supplier-provided"
verification:
  method: "verify trusted identity and digest binding"
  tool_version: "record exact version"
  observed: "PASS | FAIL | INCONCLUSIVE"
scope:
  artifact_digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  environment: "sandbox"
evidence_timestamp: "YYYY-MM-DDTHH:MM:SSZ"
redacted_archive_ref: "controlled-audit-storage-reference"
reviewer: "platform-security"
expiry_or_recheck: "YYYY-MM-DD"
exceptions: []
~~~

### 8.3. Evidence Must Be Current for the Exact Scope

Ask: “Does this evidence apply to **this release**, **this platform edition**, **this region**, and **this managed node mode**, or is it only a generic document?” An audit from 12 months ago does not prove the current pipeline has not changed; a signed digest does not prove the signing key remains trustworthy if a key compromise occurred.

### 8.4. Checking Independence

When a supplier builds, signs, self-scans, and marks itself “pass,” check whether an independent reviewer or customer-controlled admission/verification exists. Controls may be offered by the vendor, yet **approve/sign/deploy authority and verification keys** should not depend on a single user/identity for critical releases.

## 9. Evaluating Image Suppliers: Origin and Update Path

### 9.1. “Who Published This?” Has Multiple Layers

An OCI image can carry:

- Repository namespace and registry hostname.
- Publisher/organization identity and support documentation.
- Source repository, Git tag/commit, release workflow.
- Base image and transitive dependencies.
- Image manifest/index digest, signatures, attestations, SBOM.
- License, support/EOL policy, and vulnerability advisories.

**You cannot assert publisher identity just because an image carries a `maintainer` label or an organization name resembling the vendor.** Labels are metadata controlled by the image author; they must link to a distribution channel and verified signatures/attestations.

### 9.2. Common Sources and Different Verification Questions

| Source | Points to verify |
|---|---|
| Official upstream/vendor repository | Is the repo truly managed by the publisher? Patch/EOL policy? Artifact provenance? |
| Community-maintained image | Who can merge/push, bus factor, vulnerability response, release reproducibility? |
| Internal golden base image | Who rebuilds from upstream, checks dependencies/licenses, signs digests, rotates keys? |
| Cloud marketplace image/catalog | Which exact artifact is this, who is the real publisher, who handles support and patches? |
| Artifact copied/mirrored from vendor | Was the digest preserved, verified before mirroring, and does the new registry name break the trust chain? |
| Image built in third-party CI | Runner isolation, source checkout integrity, cache poisoning, credential policy? |

### 9.3. When Is “Official” Not Enough?

An image may reside in an official-looking repository yet still:

- Be EOL.
- No longer receive patches for a required package.
- Have its tag mutated over time.
- Be a multi-arch image with differing manifests across architectures.
- Include a plugin/extension not controlled by the original publisher.
- Use default entrypoint/privileges unsuitable for production.

Assessment evaluates the exact **image digest + base components + release support**, not just the logo.

### 9.4. Use Digest Instead of Tag as the Approval Unit

~~~text
registry.example.invalid/vendor/service:2026.12
        ^ may be a mutable tag; does not prove contents

registry.example.invalid/vendor/service@sha256:<immutable-digest>
        ^ identifies OCI manifest/index bytes; origin still must be verified
~~~

A digest solves **which content** is deployed, but does not answer **who created it, what was checked, and whether it remains safe**. You still need provenance + signature/attestation + scan/patch policy.

### 9.5. Multi-Architecture and Runtime Mapping

An OCI image index contains manifests per `os/architecture` (for example Linux amd64, arm64). An organization may approve the index digest while the runtime on each node runs a different platform-specific manifest. Map image index → platform manifest digest → observed Pod `imageID`; avoid falsely concluding drift by comparing an index digest and a manifest digest as if they were the same object.

## 10. Technical Evidence for Images, SBOMs, and Signatures

### 10.1. Registry Manifests and Metadata

The commands below are **read-only** examples for public images or authorized registry accounts. Replace `APPROVED_IMAGE_REFERENCE` with a real reference; verify tool availability and syntax for your version.

~~~bash
# With Docker CLI + buildx, query manifest metadata from the registry.
docker buildx imagetools inspect APPROVED_IMAGE_REFERENCE

# With skopeo; reads the registry manifest without pulling/running the image on the host.
skopeo inspect --raw docker://APPROVED_IMAGE_REFERENCE

# If the image has already been pulled on the lab Docker host:
docker image inspect APPROVED_IMAGE_REFERENCE \
  --format '{{.Id}} {{json .RepoDigests}} {{.Os}}/{{.Architecture}}'
~~~

An empty `RepoDigests` field on a local image or inability to reach a registry does not by itself prove a bad publisher; it is an **evidence gap**, requiring another approved verification source. Never pull untrusted images onto a production host just to “inspect them.”

### 10.2. Verifying Signatures with the Right Trust Root

Example key-based verification when the organization **has already verified the fingerprint/public key via an independent channel**:

~~~bash
# Only in a test environment with cosign and an approved public key.
cosign verify --key /path/to/approved-publisher.pub \
  registry.example.invalid/vendor/image@sha256:REPLACE_WITH_REAL_DIGEST
~~~

**Important:** “verify succeeded” using a public key downloaded from the same untrusted location as the image does not solve trust bootstrapping. In a keyless flow, verify the certificate identity (issuer/subject), transparency log/bundle policy, and workflow identity according to your Cosign/Sigstore version. A signature proves the signer signed the digest; **it does not prove the image is CVE-free or that the vendor cannot be compromised**.

### 10.3. What Is an SBOM Actually?

An SBOM (such as SPDX/CycloneDX) is an inventory of components/dependencies. Suppliers should provide:

- An SBOM bound to the exact image digest and platform.
- Package names/versions, ecosystems, identifiers/licensing, and dependency relationships.
- Timestamps/build context and update mechanisms when bases/dependencies change.
- Documented limitations: static linking, vendored code, native binaries, OS packages.
- Ability to re-query the SBOM when new CVEs emerge, rather than only scanning at build time.

### 10.4. Sandbox Example of Generating an SBOM / Running a Scan

~~~bash
# Sandbox only: use an approved image to which you have authorized access.
syft APPROVED_IMAGE_REFERENCE -o spdx-json
grype APPROVED_IMAGE_REFERENCE
~~~

JSON output can expose internal package names/source paths; never upload to public SaaS scanners if NDA/Data policies forbid it. Scanners must have updated vulnerability DBs suited to the OS/package ecosystem; a “0 vulnerabilities” result needs tool version, feed timestamp, exclusions, and SBOM coverage recorded alongside it.

### 10.5. Provenance and SLSA

Build provenance should answer:

1. Which artifact digest was built?
2. What is the source revision/repository?
3. Who/what entity triggered or approved the build?
4. What are the builder/workflow identity and dependencies?
5. Which identity signed the attestation, and where is the verification policy?
6. Are there reproducibility/isolated runners and protection for secrets/caches?

SLSA provides a framework to strengthen supply-chain integrity; **do not assign “SLSA level X” without checking the specification version and all requirements of that level/track**. A self-asserted provenance document without signature verification carries limited value.

### 10.6. VEX, Advisories, and “Not Affected” Claims

A vendor may provide VEX or triage explaining that a package exists yet the CVE is not exploitable in a specific configuration. Verify:

- Affected product/version/digest scope.
- Rationale and supporting evidence; do runtime assumptions actually hold?
- Whether status updates when new threat intelligence appears.
- Whether temporary mitigations and a fix SLA exist.

Do not dismiss a CVE as a “false positive” solely because of an unsubstantiated vendor statement.

## 11. Patching Capability, Support Schedules, and Image Lifecycle

### 11.1. Three Timelines That Must Be Separated

| Milestone | Meaning |
|---|---|
| Discovery / public advisory | CVE is published or the supplier becomes aware of the issue |
| Fix/build available | Publisher releases a replacement image/patch |
| Customer deploy complete | Real workloads run the new artifact; the old digest is no longer serving |

The vendor controls only part of this chain. A report stating “patch issued in 48 hours” does not mean the customer patched its fleet in 48 hours.

### 11.2. Sample Security Response Requirements

~~~text
P0 known exploitation:
  supplier notification / mitigations: contractual targets
  fixed artifacts availability: documented target and exceptions
  customer rollout: customer-owned incident plan

P1 exploitable critical:
  advisory and patch channel with supported versions
  agreed restoration / remediation SLO

P2 medium/low:
  regular maintenance cadence + re-scan and backlog
~~~

Do not assume these timelines are default SLAs for every vendor; record the **contractually agreed** values, starting point, covered services, exclusions, and remedies upon breach.

### 11.3. Questions Regarding EOL and LTS

- What is the image version support policy: release cadence, EOL date, and extended support?
- Which host compatibility requirements constrain runtime/base OS versions?
- If an upstream dependency goes EOL, how does the vendor fork/maintain it?
- Do patches maintain backward-compatible APIs/configs?
- Are signed advisories, CVE IDs, VEX, release notes, and regression guides provided?
- When a version is revoked, how are users notified and prevented from deploying it?

### 11.4. Measure Patching Effectiveness via History

Select several recent advisories within the **product scope**, and measure how long it took the publisher to release fixes, release note clarity, test matrices, and support responsiveness. Avoid cherry-picking favorable cases or comparing CVEs of different severity without normalization.

### 11.5. Risk of Retaining Old Images

A private registry may retain vulnerable digests for deployment rollbacks, offline nodes, or retention policies. Implement **deny-deploy/quarantine** under image trust policy, track affected workloads, and enforce removal deadlines; do not immediately delete artifacts needed for forensics or legitimate rollbacks.

## 12. Licensing, IP, Open-Source Governance, and Reproducibility

### 12.1. Licensing Does Not Equal Security

SBOM/license scanning identifies obligations, yet a “permissive” license does not prove source code is secure; likewise, a “copyleft” license does not prove a vendor has poor security. Organizations must conduct separate legal/compliance reviews while maintaining technical security gates.

### 12.2. Legal / Technical Questions

- Licenses for base images, bundled packages, commercial extensions, runtime drivers, and third-party scanners?
- Rights to mirror/cache/rebuild internally, republish artifacts, and maintain offline backups?
- Any export restrictions/jurisdictions or entitlement renewals that could halt running workloads?
- Who has rights to use uploaded data for model training/improvement or analytics?
- Is the vendor obligated to notify about OSS CVEs / IP infringements and provide security fixes?
- Are audit rights or necessary access granted during incident response?

### 12.3. Bus Factor and OSS Project Health

If an upstream project has few maintainers, a large issue backlog, or irregular releases, a commercial distributor may offer patch support; require proof of fork management, CVE processes, security policies, and changelogs. GitHub stars/downloads do not replace these questions.

### 12.4. Reproducible Builds and Independent Verification

The ability to rebuild an image from published source and compare digests (when deterministic builds are designed) or compare build provenance/functional behavior is an advantage. However, not every build is byte-for-byte reproducible (timestamps, toolchains, remote dependencies); suppliers must document constraints, pinned dependencies, and alternative evidence.

## 13. Evaluating Container Runtimes: OCI, CRI Standards, and Privilege Boundaries

### 13.1. Separate API Layers from Implementations

| Layer | Role | Examples, not a security ranking |
|---|---|---|
| OCI image spec | Format of image layers/manifests | OCI-compliant registries and image tooling |
| OCI runtime spec | Defines container execution | `runc` and compliant implementations |
| CRI | Kubernetes API to container runtime | containerd CRI, CRI-O |
| Runtime daemon/shim | Manages lifecycle, images, namespaces, cgroups | containerd, CRI-O, runtime shims |
| Low-level container runtime | Creates/runs processes and OS isolation | runc, crun, and runtime implementations |
| Sandbox isolation layer | Adds kernel/VM boundary depending on implementation | gVisor, Kata Containers, and similar models |
| Orchestrator | Scheduling, rollouts, policy, and control plane | Kubernetes distributions / managed services |

**Avoid two misconceptions:** (1) “CRI-compliant” does not prove a runtime has strong isolation or is patched; (2) Docker Engine may use containerd/runc underneath, yet the Docker API/daemon is not the **default CRI interface** kubelet expects. Container runtimes must be evaluated by **version, build/distribution, and configuration**.

### 13.2. Defining Technical Boundaries

Standard Linux containers use namespaces, cgroups, and capabilities yet **share the host kernel**. Container sandboxes like gVisor use different kernel syscall interception/sandboxing mechanisms; Kata Containers uses lightweight VMs/hypervisors depending on configuration. Do not collapse options into a score of “isolation = 5” without checking:

- Host/guest kernel boundary and hypervisor/virtualization prerequisites.
- Syscall/API compatibility, device/GPU, filesystem, network, and storage performance.
- How the sandbox deploys on Kubernetes (RuntimeClass handler / runtime configuration).
- Host integration channels and permissions to access files/network/metadata.
- Vendor patch cadence for kernels, hypervisors, runtime shims, and agents.
- Security advisory standards, regression testing, and fuzzing.

**Never claim** a sandbox prevents all forms of container escape; specify the threat model, supported versions, and evidence.

### 13.3. Runtime Assessment Questions

1. Which product lines and versions are officially supported on the specific Linux distribution/kernel/CRI?
2. Does the runtime rely on a privileged daemon/socket, hostPID, host filesystem, or a node-wide agent?
3. What are default permissions when creating Pods/containers? Are dropped capabilities, seccomp, LSM, non-root, and read-only mounts enforced?
4. Are there mechanisms to restrict or block workloads from calling the runtime API or mounting `/var/run`/`/run/containerd`?
5. Are rootless/user namespaces or VM isolation supported appropriately for the environment?
6. Do runtime logs/audit events for create/start/exec/stop contain sufficient correlation identifiers?
7. Under what SLA does the vendor release security patches for runtime, shims, and host integrations?
8. Can you roll back/upgrade/downgrade without breaking Kubernetes workloads or persistent storage?
9. What is the support policy for multi-architecture, cgroups v2, SELinux/AppArmor, GPUs, and Windows nodes?
10. If the runtime service fails or is compromised, what containment and recovery mechanisms exist?

### 13.4. Do Not Rely Solely on Namespaces/Cgroups

A runtime sharing the host kernel may suffice for workloads of matching trust levels on hardened dedicated nodes, yet it does not automatically create a VM-equivalent security boundary for arbitrary hostile code. Evaluate capabilities/privileged/hostPath/network/identity, node segregation, and sandbox choice according to sensitivity. For hostile multi-tenancy workloads, consider stronger kernel boundaries or dedicated nodes/VMs/clusters.

### 13.5. RuntimeClass Is a Routing Indicator, Not a Certification

A Kubernetes RuntimeClass points to a handler supported by the CRI/runtime on nodes. Having a `RuntimeClass` object does not mean every node has the handler, uses an appropriate sandbox, or runs the workload in the intended mode. Test using **Pod runtimeClassName, node placement, runtime logs, and observed isolation**. Never run kernel escapes to “prove” boundaries.

## 14. Verifying Runtime and Node Inventory with Kubernetes (Read-Only)

### 14.1. Prerequisites

Lab cluster with permission to `get/list` nodes, RuntimeClasses, and Pods. Cluster-admin is unnecessary; create a dedicated read-only role if required by organizational policy. These commands do not mutate resources yet can reveal host information; do not publish output externally.

~~~bash
# Check context before collecting evidence.
kubectl config current-context
kubectl auth can-i list nodes
kubectl auth can-i list runtimeclasses.node.k8s.io

# Summary of runtime and node OS/kernel from the API.
kubectl get nodes -o custom-columns='NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,KUBELET:.status.nodeInfo.kubeletVersion,KERNEL:.status.nodeInfo.kernelVersion,OS:.status.nodeInfo.osImage'

# RuntimeClass objects (if permitted and defined in the cluster).
kubectl get runtimeclass -o wide

# Single test Pod: runtimeClassName, image ref, and actual node.
kubectl -n supplier-eval-lab get pod rv-supplier \
  -o jsonpath='{.spec.runtimeClassName}{" / "}{.spec.nodeName}{" / "}{.spec.containers[0].image}{"\n"}'
~~~

**Evidence limitations:** `containerRuntimeVersion` reported by kubelet in Node status does not prove all low-level shims/plugins are patched or properly isolated. A RuntimeClass handler may not exist on all nodes; a Pod scheduled onto the wrong node may fail even though the object exists. Node OS/kernel inventory is **sensitive data**—never use it to fingerprint unauthorized clusters.

### 14.2. Checking Pods Using `runtimeClassName`

~~~bash
# READ-ONLY: list Pods and RuntimeClass selector.
kubectl -n supplier-eval-lab get pods \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,RUNTIMECLASS:.spec.runtimeClassName,PHASE:.status.phase'
~~~

An empty field may mean the default runtime handler is used. Do not assume “empty = runc” unless the distribution documents its default. Obtain runtime config/version from the platform owner and verify against vendor documentation.

### 14.3. Checking Security Baseline

~~~bash
# READ-ONLY: policy review on an authorized lab Pod.
kubectl -n supplier-eval-lab get pod rv-supplier -o yaml
kubectl -n supplier-eval-lab get networkpolicy
kubectl -n supplier-eval-lab get serviceaccount
~~~

Inspect `securityContext`, volumes, `hostNetwork`, `automountServiceAccountToken`, AppArmor/seccomp settings, image references, and KSA. **Do not create privileged Pods to test the runtime in this exercise.** If details are hidden from the API, supplement with vendor/runtime attestations or authorized sandbox host evidence; never modify node filesystems directly.

### 14.4. Evaluation Rules

| Question | PASS when |
|---|---|
| Runtime version identified? | Node runtime/CRI version and release origin are documented |
| Version within support window? | Vendor/upstream policy, EOL date, and evidence exist |
| Node isolation appropriate? | Threat model, RuntimeClass/host config, and policy are verified |
| Security controls effective? | Pod/admission/identity/network controls verified in the lab |
| Runtime patches managed? | Owner/SLA, canary node plan, and rollback path exist |
| Telemetry/IR adequate? | Logs/events/node monitoring, security alerts, and forensic export exist |

## 15. Evaluating Sandbox Runtimes: Do Not Assume Stronger Is Always Better

### 15.1. Options Have Different Trade-Offs

| Option | Goal | Trade-offs to verify |
|---|---|---|
| Standard Linux process isolation | High performance/compatibility for container workloads | Shared host kernel; requires hardening and workload trust |
| User-space kernel/sandbox (e.g., gVisor) | Reduces direct contact between container syscalls and host kernel | Syscall/device/network compatibility, overhead, observability |
| MicroVM/VM-based sandbox (e.g., Kata Containers) | Separate kernel/VM boundary per container/workload depending on setup | Virtualization, startup/memory overhead, storage/network/GPU support |
| Dedicated VM/node/cluster | Separates failure/trust domains via compute boundary | Cost, orchestration/maintenance, and policy complexity |

Do not use this table to rank one product as always “most secure”; a security boundary is a property of **architecture + version + config + threat model**.

### 15.2. Sandbox Compatibility Test Suite

- Container startup time, memory/CPU overhead, and sandbox quotas.
- Read/write volumes, filesystem ACLs/modes, ephemeral/CSI storage.
- DNS, service discovery, CNI/NetworkPolicy, and sidecar integration.
- Container process signals, probes, graceful shutdown.
- Proper enforcement of seccomp/LSM/user namespaces and identity semantics.
- Whether telemetry (Falco/Tetragon/eBPF) is supported and retains workload visibility.
- Crashes, node drains, runtime upgrades, rollbacks, and incident evidence paths.

Every test needs **expected result + negative control + environment/version**. Do not run exploits to compare protection levels; rely on policy/capability review and vendor-supported conformance/security regression tests.

### 15.3. Multi-Tenancy Questions

If a vendor advertises “secure multi-tenancy,” clarify:

1. Do Tenant A and Tenant B share the host kernel, network, storage, control plane, or key store?
2. Which isolation boundaries are enforced by the hypervisor/kernel/virtualization layer?
3. Are metadata services and cloud credential flows tenant-isolated?
4. Can runtime image/plugin updates impact multiple tenants simultaneously?
5. Can incident response isolate a tenant/node pool without losing another tenant’s data?

Do not treat “namespace isolation” as a substitute for a VM boundary when running untrusted tenant code on the same kernel.

## 16. Evaluating Managed Kubernetes and CaaS

### 16.1. Shared Responsibility Must Be Written Per Feature

| Layer | Provider may manage | Customer typically must manage/verify |
|---|---|---|
| Control plane | API server/etcd/control plane availability and patches, depending on offering | Kubernetes RBAC, API exposure, admission, audit config/options |
| Worker nodes | Managed node OS/CRI/CNI/upgrades depending on mode | Node pools, placement, rollout safety, host access, upgrades when self-managed |
| Workloads | Scheduler/runtime orchestration service | Application images, Pod security, KSA, probes, resource limits |
| Networking | Underlay/VPC/CNI components depending on product | NetworkPolicy/ingress/egress, TLS, service mesh/WAF configuration |
| Identities | Cloud IAM/KMS primitives | Least privilege roles, OIDC trust, serviceaccount mapping, secret rotation |
| Secrets/data | Provider-managed storage/encryption services per contract | Secret lifecycle, app-level encryption, database security, retention |
| Monitoring | Managed logs/metrics options | Enabling audit, retention selection, alerts, incident owner, and redaction |
| Backup/DR | Managed snapshots/restore tooling depending on service tier | RPO/RTO policies, data backups, test restores, runbooks |

The word “may” in this table is **intentional**: specifics vary across managed/autopilot/self-managed node modes, clouds/providers, support tiers, and regions. Always read the shared-responsibility statement for the **exact product and version**.

### 16.2. Security Architecture Questions

- Does the API server expose a public endpoint? Are private connectivity, IP restrictions, and MFA/break-glass controls supported?
- etcd/secrets encryption at rest: provider-managed or customer-managed keys, and who can decrypt/rotate?
- Control plane logs/audit: can they be enabled, and how are stages/retention/threat detection configured?
- What are the node OS/CRI patch schedule, emergency CVE response, and node pool release channels?
- Multi-tenancy: control plane, host nodes, storage, network, and cluster admin boundaries?
- Are admission and Pod Security Standards / ValidatingAdmissionPolicy supported in this version/mode?
- How do KSA → cloud IAM workload identity, token projection/OIDC audience, and credential isolation work?
- How do NetworkPolicy enforcement engine, egress visibility, and cluster-local service restrictions behave?
- Is there visibility into node runtime versions, event logs, and forensic evidence export during incidents?
- What exclusions apply to the SLA; do single region/zone/node pool failures affect it?

### 16.3. Do Not Infer Security SLAs from Availability SLAs

“99.95% control-plane availability” (illustrative number) says nothing about CVE patching time, compromise notification, incident response, API log retention, or backup restore RTO. Demand **separate clauses** and verify each obligation with real evidence.

### 16.4. Managed ≠ Automatically Hardened

A provider may run a secure control plane while customers still:

- Let every Pod use the `default` ServiceAccount with an overly permissive token.
- Open `0.0.0.0/0` ingress/egress.
- Deploy mutable tags or unsigned images.
- Enable privileged/hostPath/runtime sockets for an application.
- Leave audit logging disabled or alert routing unconfigured.
- Store plaintext secrets in ConfigMaps or logs.

Therefore a PoC must include the **customer’s actual configuration**, not only vendor questionnaire answers.

## 17. Evaluating Registry, CI/Build, and Scanning Services

### 17.1. Registry Security

| Control | Assessment question | Evidence |
|---|---|---|
| Identity/authorization | Are push/pull/admin separated down to repository/tag/digest? | Role matrix, sandbox deny test |
| Image immutability | Are tag overwrites blocked or audited? Digest retention? | Policy/config + boundary test |
| Signature/attestation | OCI referrers/artifact support; signer identity verified? | Verified digest + metadata |
| Network | Private endpoints, allowlists, TLS/mTLS, egress restrictions? | Architecture, endpoint policy |
| Encryption/KMS | Storage encrypted and keys/customer controls? | Contract/config, key lifecycle |
| Audit | Who pushed/deleted/retagged/pulled, timestamps, and source identity? | Redacted audit log in lab |
| Resilience | Multi-region replication, outage handling, backup restore? | Runbook, tested recovery evidence |
| Lifecycle | Retention, soft delete, legal hold, quarantine/deny-deploy? | Policy, deletion/rollback semantics |

**Warning:** Image deletion or tag immutability does not automatically prevent deployment of an image already cached on nodes or referenced directly by OCI digest. Admission and registry policies must be checked along the real deployment/runtime path.

### 17.2. CI/Build Service Isolation

- Are runners hosted-shared or dedicated? What is the isolation across filesystem, kernel, caches, logs, and network between builds?
- Are workflows protected by code owners and signed commits/branch protections when needed?
- Are secrets issued as short-lived tokens, OIDC workload identities, or static tokens? Are permission scopes restricted?
- Who approves production signing/deployment? Is there separation of duties?
- Are dependencies and remote build actions pinned by digest/commit, and how are they verified?
- Do artifacts/provenance bind digest, builder identity, source revisions, and policies?
- Can build logs leak tokens, internal source, or registry credentials?
- How does the vendor handle runner compromise and invalidated build attestations?

### 17.3. Scanner/SBOM as a Service

Check which ecosystems the scanner supports (Linux distros, Windows packages, JVM, Python, Go, native binaries, container OS), vulnerability feed freshness, report formats, VEX support, triage workflow, and re-scan cadence. A CVE report showing only counts without package/version/fix evidence is insufficient to close remediation.

### 17.4. Data Boundaries of Scanning Services

If uploading private images/SBOMs/source to an external scanner:

- Is uploading that data authorized? Do image layers contain sensitive files?
- How long does the provider retain source/layers/SBOMs, train AI on them, or share with subprocessors?
- Is an on-prem / air-gapped / ephemeral-agent scan option available?
- Are encryption, customer-managed keys, access auditing, and verified data deletion supported?

For sensitive data, prefer **sandbox verification or an approved local/on-prem scanner**. Never use a personal SaaS account to upload private images for a lab.

### 17.5. Avoiding Vendor-Created Blind Spots

If one vendor provides registry, scanner, admission, and alerting together, a single vendor bug or compromised admin role can disable multiple layers. Separate **control-plane identities**, retain independent audit logs, keep trusted artifact manifests outside the service, and maintain external alerting/recovery channels commensurate with criticality.

## 18. Identity, Secrets, Network, Logs, and Privacy Under Shared Responsibility

### 18.1. Machine Identities Matter More Than Dashboard Accounts

An attacker compromising a CI token with `push` rights, a Kubernetes controller identity able to `update deployments`, or a cloud role able to `decrypt` can bypass controls even when every human enables MFA. Evaluate:

- Human accounts: SSO/MFA, session lifetimes, JIT admin, break-glass approvals.
- Machine identities: OIDC federation, short-lived credentials, audience, issuer, repository/workflow binding.
- Registry push vs. pull, repository-scoped roles, signing key access.
- Kubernetes RBAC and cloud IAM permissions, namespace/resource scoping.
- Vendor support remote access, impersonation, emergency access logs.
- Offboarding: revoking identities/keys/token trust relationships when switching vendors.

### 18.2. Example Least-Privilege Model

~~~text
Release CI identity:
  allow: push approved repository after review
  allow: sign exact built artifact digest
  deny: read production secrets/customer data
  deny: cluster-admin and cloud account admin

Production workload identity:
  allow: pull approved image digest
  allow: narrowly scoped data API if needed
  deny: push/delete registry artifacts
  deny: update Deployment, mutate KMS keys

Vendor support identity:
  allow: read sanitized diagnostic evidence by approval
  deny: standing production shell, unlimited database access
~~~

Do not treat this as an executable IAM policy template; each cloud/registry defines its own resource actions. Critical workloads also require protecting supply-chain trust roots and emergency token rotation.

### 18.3. Network Boundaries and Remote Support

- Does the registry use a private endpoint or public TLS? Is there an egress proxy/allowlist?
- Can hosted builders reach private source, VPCs, package repos, container networks, or metadata APIs?
- Does managed Kubernetes support a private control-plane API and audit all privileged access?
- Is NetworkPolicy enforced by an actual CNI rather than merely existing as YAML objects?
- Does vendor remote support open an inbound tunnel or use an agent with persistent outbound connectivity? Who monitors and revokes it?
- Do logs/telemetry expose tokens, image labels, sensitive command lines, or PII?

### 18.4. Data Classification with Suppliers

| Data type | Examples | Precaution level |
|---|---|---|
| Public artifacts | Public open-source images | Check IP/license/provenance |
| Internal metadata | Image names, SBOMs, CVE reports | Can disclose tech stack / vulnerability footprint |
| Confidential source | Private repositories/code, build logs | Requires DPA/access/encryption/retention |
| Highly sensitive | KMS keys, private certificates, production secrets, customer PII | Do not upload to external services by default without explicit approval |
| Security evidence | Incident logs, suspicious binaries, node kernel versions | Access restrictions, secure forensic storage, and chain of custody |

Do not treat an SBOM as “just a package list” safe to send to any vendor: it can reveal components, versions, and system attack surface.

### 18.5. Cross-Border Data and Subprocessors

Document service regions, where backups/logs/support access reside, subprocessors, replication locations, legal transfer mechanisms, and post-contract deletion. Avoid blanket legal statements across jurisdictions; require legal/privacy review based on real jurisdiction and data classification.

## 19. Operational Assurances, SLA/SLO, and Incident Response

### 19.1. Items to Contractually Define and Measure

| Category | Key questions |
|---|---|
| Availability | Does the SLA cover API, registry pulls, cluster control plane, or entire workloads? Exclusions? |
| Security patches | Critical CVE notification and fixed-release timelines by risk level? |
| Incident notice | Within what deadline, via which channel, and starting from when (“awareness of incident”) must the vendor notify? |
| Incident cooperation | Logs, timeline, evidence, contacts, forensics, breach scope, and legal hold? |
| Recovery | Backup schedule, restore tests, multi-zone/region RTO/RPO? |
| Service changes | API/runtime versions, deprecated features, breaking changes, notice period? |
| Data rights | Data export, copying, auditing, deletion/retention, and deletion attestation? |
| Security controls | Access logs, MFA, IAM federation, encryption/keys, pen-test reports, DPA? |
| Liability/support | Escalation tiers, remedies/credits, exclusions, and audit rights by tier? |

**Availability SLAs differ from security response SLAs.** Never use “good uptime” as proof that a vendor handles CVEs or breaches rapidly.

### 19.2. Incident Response Responsibility Matrix

| Activity | Supplier | Customer | Must agree on |
|---|---|---|---|
| Detect CI/vendor account compromise | Monitor and report vendor-side incidents | Monitor release/pull/cluster behavior | Alert sharing, notification timing |
| Revoke keys/signing identities | Vendor signs on its side | Customer blocks corresponding trust/admission | Key revocation, digest quarantine |
| Patch container runtime | Vendor/distribution supplies patch | Customer rolls out nodes if self-managed | Version, patch SLA, canary path |
| Recover registry/cluster | Vendor restores service per contract | Customer restores deploy manifests/data | RPO/RTO, offsite backups, testing |
| Data investigation | Vendor supplies logs/scope under its custody | Customer protects user/tenant data | Chain of custody, redaction |
| Vulnerability disclosure | Supplier/advisory program | Customer incident/compliance process | Embargo, disclosure contacts |

### 19.3. RTO/RPO Targets Must Be Tested

During a registry outage, registry replication may protect image availability yet still fail full application recovery if nodes cannot pull images. During a managed cluster outage, the data plane may keep running while the API is unavailable, or vice versa. Drill specific scenarios:

1. Is there a trusted image artifact mirror in another region/registry?
2. Are manifests/GitOps secrets/cluster bootstraps reproducible?
3. Are sufficient IAM/KMS keys and recovery permissions available?
4. Have database/PVC backups been restore-tested?
5. Can DNS/traffic be switched without exposing public APIs?
6. During a vendor outage, do security monitoring and incident contacts still function?

### 19.4. Non-Destructive Security Incident Drill

Tabletop with the scenario **“registry signer key compromised”**:

~~~text
T0: Supplier alerts possible signer compromise.
T1: Freeze new releases from affected signing identity.
T2: Identify all admitted artifacts signed by affected key.
T3: Verify independent provenance, quarantine suspicious digests.
T4: Rotate trust roots/credentials via controlled process.
T5: Rebuild/re-sign/redeploy trusted artifacts where needed.
T6: Compare observed Pod digest inventory and analyze exposure.
T7: Retain evidence, communicate incident scope and close risk.
~~~

Do not revoke trust keys in production as a lab exercise; use mock records and approval gates. Vendor contracts should specify key-compromise notifications and support for artifact inventory/forensics.

## 20. RACI Responsibilities: Who Must Verify What?

### 20.1. Illustrative Matrix

| Control | Supplier | Security | Platform/SRE | Procurement/Legal | App owner |
|---|---|---|---|---|---|
| Publisher provenance and signed releases | Provides | **A/R** verify policy | C supports tooling | I | C |
| CVE advisory, patch availability | **R** | **A** triage | R node/runtime rollout | I | R app rebuild |
| Managed control plane hardening | **R/A** per contract | C | C verify | I | I |
| Customer Pod/NetworkPolicy/IAM | C primitives | **A** baseline | **R** enforcement | I | R application config |
| Contract/DPA/SLA | Provides terms | C | C | **A/R** | I |
| Vendor IR communication | **R** supplier-side | **A** incident policy | R containment/forensics | C legal notices | R app impact |
| DR export/exit test | C interfaces | C | **R** technical test | **A** commercial exit terms | C |

**Legend:** R = Responsible, A = Accountable, C = Consulted, I = Informed. This table is illustrative; each objective should have **one clearly accountable party** internally, while vendor-owned controls have a supplier-side owner per contract. Do not copy this RACI in place of actual agreements.

### 20.2. “Supplier Responsible” Clauses Do Not Solve Everything

If a contract states the vendor patches the control plane yet the customer keeps an EOL self-managed node pool, all risk cannot be shifted onto the vendor. Under shared responsibility, evidence must combine **supported topology + per-layer responsibility + observed configuration + owner**.

### 20.3. Separate Buying, Approval, and Operations Authority

Procurement should not unilaterally approve a binary with root/cluster-admin privileges merely because commercial terms are favorable. Conversely, engineering should not accept a service handling PII outside legal boundaries merely because runtime features are strong. Governance involves at least Technical Security, Platform, Procurement/Legal/Data Owner, and Business Risk Owner depending on tier.

## 21. Weighted Scoring Model — With Hard Gates Still Coming First

### 21.1. Sample Weights for a High-Risk Container Service

| Criterion | Weight (%) | Focus question |
|---|---:|---|
| Artifact origin / supply chain | 20 | Signer trust, SBOM, reproducibility, admission |
| CVE/patch/support lifecycle | 20 | SLA, EOL, CVE triage, and re-scanning |
| Runtime isolation/hardening | 15 | Kernel boundary, defaults, privileged exposure |
| Identity, secrets, privacy, and data controls | 15 | IAM/KMS, residency, leakage, audit access |
| Observability, IR, and operational security | 10 | Logs/telemetry, alerts, incident response |
| Compliance, independent assurance | 5 | Matching scope, audit reports, legal controls |
| Availability, backup, DR | 10 | RTO/RPO, restore, platform outages |
| Portability and exit readiness | 5 | Artifact/data/config export, keys, and lock-in |
| **Total** | **100** | |

Score each criterion from **1 (poor/missing control)** to **5 (well verified)**, remembering **PENDING_EVIDENCE ≠ 1**: put on HOLD or record evidence uncertainty rather than assigning fake scores to pass. Total score on a 100-point scale:

\[
\text{Weighted score} = \frac{\sum_i \left(w_i \times s_i\right)}{5}
\]

Where `w_i` is percentage weight and `s_i` is an evidence-backed score from 1–5. If any **FAIL_HARD_GATE** exists, the overall decision remains REJECT/HOLD regardless of a high score.

### 21.2. Example with Three Synthetic Vendors

| Criterion (weight) | Vendor A | Vendor B | Vendor C |
|---|---:|---:|---:|
| Provenance (20) | 5 | 3 | 4 |
| CVE/patch (20) | 4 | 5 | 3 |
| Runtime (15) | 4 | 5 | 3 |
| IAM/privacy (15) | 4 | 5 | 4 |
| Operations/IR (10) | 4 | 4 | 3 |
| Compliance (5) | 3 | 5 | 3 |
| DR (10) | 4 | 4 | 3 |
| Exit (5) | 4 | 4 | 2 |
| **Total** | **83/100** | **87/100** | **66/100** |

Vendor B calculation: `(20×3 + 20×5 + 15×5 + 15×5 + 10×4 + 5×5 + 10×4 + 5×4) / 5 = 87`.

**Important:** In this example, Vendor B scores **87**, yet suppose signer trust cannot be verified and no approved internal-signing alternative exists for critical production. Then **FAIL_HARD_GATE → DO NOT APPROVE**. A scores 83 and passes gates so evaluation may proceed, yet this synthetic table is **not a recommendation to select any real vendor**.

### 21.3. Every Score Cell Must Reference Evidence

Never assign a 5 simply because a “feature exists.” For example, scoring 5 on auditability requires evidence that:

- Relevant administrative actions emit log events.
- Audit export works and retention meets policy duration.
- A synthetic test event was queried in the sandbox.
- IAM blocks unauthorized principals from reading/deleting logs.
- Recovery/investigation has been tested when the vendor control plane is unavailable.

### 21.4. Sensitivity Analysis

If an application handles PII, raise privacy/IAM weights; if latency-critical, examine runtime overhead/DR; if offline operation is needed, raise portability/licensing/offline availability. Version the rubric, record who approved weight changes, and test sensitivity; never adjust weights after seeing your preferred vendor in order to justify the outcome.

### 21.5. Residual Risk After Approval

~~~text
RISK-EXAMPLE-07
Supplier: Vendor A
Control gap: registry audit export delayed by 24 hours
Severity: HIGH (illustrative)
Scope: one non-production environment only
Compensating control: separate delivery logs + deny production integration
Risk owner: Platform Security
Exception valid until: YYYY-MM-DD
Reassessment trigger: production onboarding or vendor feature change
Approval: named authorized owner (not the vendor sales team)
~~~

Do not mark a gap “remediated” merely because risk was accepted. Exceptions need an owner, scope, expiry, and guardrails preventing scope expansion after expiration.

## 22. RFI/RFP Question Bank by Supplier Category

Each question below should use four columns: **Answer / Evidence reference / Verification method / Gap owner**. Do not ask vendors for secrets or private keys to prove security; sensitive documents can be inspected in a controlled NDA data room.

### 22.1. Image Publisher

1. **Publisher identity:** Which repository/organization owns releases? Are signed release notes and support contacts available?
2. **Source mapping:** Can a source revision/build workflow be traced from an image digest?
3. **Base lineage:** Is an SBOM covering base image, OS packages, and transitive dependencies provided?
4. **Signatures:** Which key/keyless signer signs digests? What are the trust root, rotation, revocation, and signer compromise processes?
5. **Support:** Release/EOL dates, LTS, security advisories, emergency patch SLA?
6. **VEX:** What evidence supports claiming a finding does not apply?
7. **Licensing:** Are rights granted to mirror, rebuild, air-gap, pin/downgrade, and commercially redistribute if needed?
8. **Incidents:** If a released image is compromised, does the vendor revoke/quarantine and notify all consumers?

### 22.2. Runtime / Distributor

1. What are the upstream project/version/patch deltas? Are SBOM/provenance available for runtime binaries?
2. Which Linux kernels/distributions, cgroups v2, SELinux/AppArmor, seccomp, and user namespaces versions are supported?
3. Are there evidence/test matrices for CRI integration, OCI conformance, and RuntimeClass features?
4. Which components have host root/privileged/socket access, and what are their logging/auditing and hardening controls?
5. Is sandbox/VM isolation supported? What are the real boundaries and limitations?
6. How is CVE response handled across low-level runtime, shims, plugins, and dependencies?
7. Are performance/capacity benchmarks relevant to real workloads available?
8. To what extent are logs/metrics/forensics, rollbacks, root-cause analysis, and incident patch coordination supported?

### 22.3. Managed Kubernetes / CaaS

1. What are control plane/node/CRI/CNI patch responsibilities in each node mode?
2. What are API/control-plane SLAs separately from data plane/registry SLAs? What exclusions apply?
3. Supported cluster versions, deprecation notices, emergency upgrades, and rollbacks?
4. Private endpoints, customer IAM/OIDC, RBAC, secret encryption/KMS/key control?
5. Pod security/admission, NetworkPolicy/CNI enforcement, and audit export?
6. Tenant isolation boundaries: shared control plane, nodes, storage, network, virtualization?
7. Dedicated node pools, GPU/Windows nodes, runtime sandbox support, and conformance?
8. Incident notification, log access, support remote-access auditing, and forensic cooperation?
9. Backup/restore, cluster recreation, multi-region/zone RTO/RPO, and exit/export APIs?
10. Data residency/subprocessors, log retention, backup storage regions, and deletion verification?

### 22.4. CI / Registry / Scanner / Add-Ons

1. How do hosted build runners handle isolation/cache scoping, network egress, and secret hygiene?
2. Registry push/delete/tag overwrite controls and log retention?
3. OCI digest, multi-arch manifests, and referrers/signatures/SBOM support?
4. Scanner coverage across OS/runtime languages, vulnerability DB freshness, VEX/false-positive triage?
5. Are on-prem/local/offline scans and data-upload restrictions available?
6. Signer identities, signing key access, attestation transparency, and admission integration?
7. Exporting logs/SBOMs/results to an independent store and disaster recovery procedures?
8. SSO/MFA/RBAC for admins, service identities with short-lived credentials, and offboarding?

### 22.5. How to Probe Vague Answers

| What the vendor says | Follow-up verification question |
|---|---|
| “Fully secure platform” | Under which threat model? What remains customer responsibility? Are limitations published? |
| “Automatically patched” | Patched what (control plane, nodes, images, CVEs)? SLA measured from when? |
| “SOC 2 compliant” | Does the report cover the purchased product/region/service? Which exceptions exist? |
| “All images signed” | Who signs, with which identity, and where are key revocation and signature verification? |
| “Zero trust access” | Where are human/machine identities, service token audiences, and IAM deny tests? |
| “Encrypted at rest” | Who owns the keys, who can decrypt, and how are rotation and auditing handled? |
| “Multi-region backup” | Has restore been tested? Observed RTO/RPO? Any failure modes? |
| “Open standards / no lock-in” | Can artifacts/data/configs/logs be exported and run on another platform? |
| “Real-time vulnerability detection” | How fresh is the database, what triggers scans, false negatives, and time-to-fix? |

## 23. Verifying “Advertised Feature” vs. “Effective Control”

### 23.1. Three Verification Layers

~~~text
Supplier claim
    |
    v
Feature configuration evidence
    |
    v
Safe negative/positive test in customer sandbox
    |
    v
Observed control + audit + owner
~~~

**Example — registry immutable tags:** A vendor offers a toggle for tag immutability. Recording PASS in a customer environment requires checking that the policy is enabled on the target repository, that an authorized principal cannot overwrite a release tag or that the attempt is audited, and that no admin bypass exists outside approved break-glass. Never attempt to overwrite production tags.

### 23.2. Sample Acceptance Test Matrix

| Control | Positive test | Negative test | Expected outcome |
|---|---|---|---|
| Repository pull RBAC | Test identity with read access pulls lab image | Non-repository test identity cannot pull | ALLOW / DENY with audit |
| Image signature admission | Signed approved digest admitted in sandbox | Unsigned/wrong-signer test digest rejected | ALLOW / DENY; policy enforcement |
| Non-root Pod baseline | Compliant Pod passes `dry-run=server` | Pod with `privileged: true` rejected | Admission PASS (dangerous Pod not run) |
| Network egress | Synthetic app reaches internal sink | Traffic to disallowed test sink blocked | CNI enforces; flow logs if supported |
| IAM permissions | KSA reads only synthetic object | KSA cannot push registry or read other secrets | ALLOW / DENY |
| Audit log export | Synthetic admin test action appears | Unprivileged identity cannot delete logs | Event present + deny proof |
| Backup recovery | Restore into test namespace/cluster | Unapproved principal blocked from restoring | Recovery + RBAC proof |

If a test cannot run due to missing permissions or an unsupported vendor feature, record **INCONCLUSIVE/PENDING_EVIDENCE** or FAIL per control requirement—never record PASS from marketing claims.

### 23.3. Read-Only Script to Inspect Pod Image References

On a lab cluster with `kubectl` and `jq`:

~~~bash
# Warning: output can disclose workload names and private registries.
# READ-ONLY: traverses all Pod containers plus init and ephemeral containers.
kubectl get pods -A -o json |
  jq -r '.items[] | . as $pod |
    ((.spec.initContainers // []) +
     (.spec.containers // []) +
     (.spec.ephemeralContainers // []))[] |
    [$pod.metadata.namespace, $pod.metadata.name, .name, .image] | @tsv'
~~~

Output shows only **declared image references**, not whether containers actually ran the right bytes if tags are mutable. Acceptance requires querying `status.containerStatuses[]`/`initContainerStatuses[]` and mapping `imageID` against release digests and node platforms. For Jobs/CronJobs/Deployments without active Pods, inspect Pod templates too; this output does not cover them.

### 23.4. Command to Inspect Observed Pod Image IDs in a Narrow Scope

~~~bash
# READ-ONLY; do not run broadly on prod without approval.
kubectl -n supplier-eval-lab get pods \
  -o custom-columns='POD:.metadata.name,NODE:.spec.nodeName,IMAGE:.spec.containers[0].image,IMAGEID:.status.containerStatuses[0].imageID'
~~~

If a Pod has multiple containers/init/ephemeral containers, the first column alone is insufficient. If a Pod in Pending/CrashLoopBackOff lacks an `imageID`, do not assume it ran an approved digest; record actual status and cause.

### 23.5. Do Not “Self-Verify” Signatures with Keys from the Same Untrusted Source

If a compromised registry can serve both a malicious image and the attacker’s public key, downloading the key from that registry and running `cosign verify --key` will report “valid” against the **wrong trust root**. Public keys/fingerprints/issuer-workflow identities must be established through an approved independent channel, with rotation/revocation governance.

## 24. Post-Onboarding Vendor Risk Monitoring

### 24.1. Event-Driven Reassessment, Not Only Annual

Triggers include:

- Vendor breach, signing key compromise, registry account takeover, false attestation.
- Critical CVE in base image, runtime, kernel, CI runner, or container registry.
- Product EOL/deprecation or end of support for a platform version.
- Changes in control plane/region/subprocessors/data retention or pricing affecting exit.
- API changes, runtimeClass/CNI changes, KMS ownership, or IAM identity changes.
- Security audit report showing new exceptions or sustained SLA breaches.
- Expanded privileged permissions, vendor support access, or production data scope.

### 24.2. Selected Monitoring Metrics

| KPI/KRI | Meaning and source |
|---|---|
| % production images on trusted digests | Registry/cluster inventory |
| % artifacts with verified SBOM/provenance | Release pipeline/admission |
| % workloads on supported image/runtime | Node/workload versions, EOL database |
| Time to vendor advisory/fix | CVE/advisory logs and release history |
| Time to customer rollout complete | Fleet observed imageIDs, change records |
| Violations of image policy | Admission logs, release gates |
| Node runtime patch drift | kubelet/runtime inventory and node baselines |
| % critical vendors with tested DR/exit | Recovery evidence/scorecard |
| Incident notification timeliness | Vendor support timestamps, contract |
| Expired exceptions and unresolved high risks | GRC register/tickets |

Do not set a “100%” target if inventory lacks coverage, image build IDs conflict, or offline workloads outside clusters remain unaccounted for.

### 24.3. Upstream Incidents Can Cascade to Downstream Vendors

One base-image CVE can propagate into many application images. When an upstream issue occurs:

1. Use SBOM/dependency graphs to list impacted digests and services.
2. Evaluate exploitability and host/platform exposure.
3. Check vendor advisories/fixes/VEX and support status.
4. Rebuild/scan/verify images + admission; roll out via canary/rolling updates as needed.
5. Verify runtime observed imageIDs and retire affected digests.
6. Update vendor risk scores/exceptions and the incident timeline.

### 24.4. Automation Does Not Replace Owners

Scanners and registry dashboards send alerts, yet a named owner must handle triage, release remediation, evidence retention, and vendor escalation. A “No issues” scanner summary cannot replace threat modeling and reviewing vendor control-plane privileges.

## 25. Vendor Exit Strategy, Disaster Recovery, and Lock-In

### 25.1. Portability Spans Multiple Layers

| Layer | Exit path to prove |
|---|---|
| Images | OCI artifacts, digests, registry mirrors, and signature/provenance references |
| Workloads | Kubernetes manifests/Helm/Kustomize/GitOps; RuntimeClass/ingress dependencies |
| Runtime | OCI/CRI compatibility, kernel/CNI/CSI differences, sandbox support |
| Identity/keys | IAM federation rebinding, secret re-issuance, KMS key migration/rotation |
| Data | Database/PVC/object storage export, encryption, and integrity validation |
| Logs/evidence | Export to SIEM/security audit, vulnerability reports, incident archives |
| Operations | Runbooks, support contacts, alert routing, DR/restore tests |
| Contract | Exit window, data deletion proof, rights to retain/mirror artifacts |

### 25.2. Exit Is Not Just “kubectl apply”

Even standard-looking workload manifests can depend on:

- Vendor CNI-specific NetworkPolicy/GlobalNetworkPolicy custom resources.
- Proprietary CSI drivers/storage classes/PV snapshots and encryption keys.
- Gateway API / ingress-controller-specific annotations or service meshes.
- Managed IAM/KSA mappings and instance metadata APIs.
- Proprietary secret stores, feature flags, or database connection semantics.
- Image registry permissions and retention tied to billing/licensing.

Build a **dependency map** and test migration on synthetic workloads rather than merely comparing YAML.

### 25.3. Three Scenarios to Drill

1. **Registry unavailable:** Running Pods may continue, yet scaling/recreation needs pulls; verify mirrors, trusted digests, signing/attestation.
2. **Managed Kubernetes control plane outage:** Assess data-plane service continuity, scheduling/change limits, API recovery, and customer incident visibility.
3. **Vendor contract termination:** Export data, revoke vendor access, migrate keys/identities, verify data/backup deletion per contract terms, and retain legally required audit evidence.

### 25.4. Exit Test Evidence

~~~text
exit_test_id: EXIT-CONTAINER-EXAMPLE-01
scope: "one sandbox app + synthetic data"
source_platform: "supplier service A (example)"
target_platform: "independent sandbox service B"
image_digest_verified: YES | NO
secrets_reissued: YES | NO
data_export_import_checksums: PASS | FAIL
network_security_policy_restored: PASS | FAIL
runtime_isolation_equivalent: YES | NO | EXCEPTION
logs_and_audit_exported: YES | NO
observed_rto_rpo: "record actual values"
vendor_access_revoked: YES | NO
remaining_lock_in: "owner + mitigation"
conclusion: PASS | FAIL | INCONCLUSIVE
~~~

Never use production data in migration labs or export real keys just to “test lock-in.” The goal is proving **feasibility in sandbox** and identifying production steps requiring future approvals.

## 26. Safe Hands-On Exercises: Labs A–O

> **General rules:** Labs use **synthetic supplier and artifact names**, least-privilege accounts, synthetic data, and **authorized sandbox** clusters/registries. Never grant cluster-admin, create real privileged/hostPath Pods, install/upgrade CRI, mount runtime sockets, upload/scan private images on personal SaaS tools, or delete real OCI images/keys. Commands using `kubectl`/`docker`/`skopeo`/`cosign`/`syft`/`grype` require matching tools/versions and permissions; if prerequisites are absent, record **NOT TESTED/INCONCLUSIVE** and never treat simulation as an executed test.

### Lab A — Identify the Suppliers You Actually Need to Evaluate

**Context:** A service uses:

~~~text
Source:       private Git service
CI:           hosted build SaaS
Base image:   community-maintained language runtime
App image:    internal registry with signed digest
Cluster:      managed Kubernetes control plane
Nodes:        self-managed worker pool
Runtime:      containerd distribution provided by node image
Telemetry:    third-party security agent
Data:         managed database + customer PII
~~~

**Tasks:**

1. List at least 8 supplier/product touchpoints, including upstream OSS.
2. Identify supplier/operator/customer owners for each layer.
3. Identify where vendors can access source, tokens, keys, images, or PII.
4. Separate managed services from self-managed node responsibilities.
5. Propose assessment tiers for CI, registry, runtime/nodes, and managed control plane.

**Guidance answer:** This is not a single “cloud vendor.” Hosted CI reads source and holds build tokens; the community image requires provenance/EOL review; the managed control plane does not automatically patch self-managed nodes; a host-privileged security agent requires Tier 1/2 review matching its privileges. **PASS:** Scope + RACI + data/privilege flows included, without omitting upstream dependencies.

### Lab B — Hard Gates Before Scoring

**Context:** Three synthetic candidates:

| Criterion | Supplier A | Supplier B | Supplier C |
|---|---|---|---|
| Trusted image provenance | Verified evidence | Signer unverifiable | Verified internal rebuild |
| CVE advisory and support | Yes | Yes | 90-day support only (synthetic) |
| Production IAM audit | Yes | Yes | No log export |
| Policy-compliant data residency | Meets | Meets | Missing documentation |
| Exit/migration path | Sandbox test passed | Untested | Test failed |

**Tasks:**

1. Mark PASS/FAIL/PENDING individually for each gate.
2. Which supplier cannot enter critical production before supplying more evidence?
3. Can strong marketing scores override signer/audit gates?
4. If a vendor lacks publisher signatures while the customer performs trusted rebuilds, what conditions are required for approval?
5. Write an exception with owner, scope, and expiry for a non-hard-gate gap.

**Answer:** B lacking signer trust on a critical path is HOLD/FAIL per policy; C lacking audit export for required monitoring is FAIL, and missing data residency evidence is PENDING; A still needs all remaining gates checked. Trusted internal rebuilds must verify upstream inputs, sign internal digests, enforce admission, and have an owner. **PASS:** Decisions do not conflate PENDING and FAIL.

### Lab C — Inspecting Publisher, Image Digest, and OCI Metadata

**Prerequisites:** An instructor-approved public image or private image in the lab registry; never run untrusted images.

~~~bash
# READ-ONLY to registry; replace reference with an approved real digest.
docker buildx imagetools inspect APPROVED_IMAGE_REFERENCE
skopeo inspect --raw docker://APPROVED_IMAGE_REFERENCE
~~~

**Tasks:**

1. Record repository/registry hostname and the source used to verify the publisher.
2. Record image index/manifest digest, mediaType, OS/architecture.
3. Cross-check release notes and support policy for the exact tag/release.
4. Determine whether “having a digest” proves signer identity.
5. Store redacted screenshot/report, tool version, and check timestamp.

**Answer:** A digest binds bytes, not default publisher trust. Metadata labels can be altered by whoever builds the image; verification requires trusted distribution/signatures/provenance. **PASS:** Artifact identity + origin verification recorded without confusing tags and digests.

### Lab D — Multi-Arch Images and a False Drift Conclusion

**Scenario:** OCI index digest `sha256:INDEX-EXAMPLE` contains:

~~~text
linux/amd64 -> sha256:AMD64-MANIFEST-EXAMPLE
linux/arm64 -> sha256:ARM64-MANIFEST-EXAMPLE
~~~

Two Pods use the same index image reference yet show different `imageID` values.

**Tasks:**

1. Explain why differing `imageID`s do not automatically indicate supply-chain drift.
2. Record node OS/architecture and manifest mappings.
3. Check whether each platform image has scoped SBOMs/scans.
4. Check whether signer policy applies to the OCI index or individual manifests.
5. Design a query/inventory for per-node image IDs.

**Answer:** OCI indices and platform manifests have different digests; map by architecture rather than direct string comparison. **PASS:** Consistent mapping and per-platform evidence established without baseless compromise labels.

### Lab E — SBOM, CVE Coverage, and Vendor Claims

**Synthetic context:** Vendor X states “0 critical CVEs,” yet:

~~~text
Scanner coverage: Linux package manager only
Image: includes a statically linked application binary
SBOM: missing native shared libraries
Vulnerability DB refresh: unknown
Vendor advisory channel: not documented
~~~

**Tasks:**

1. Write at least 4 follow-up questions on scanner coverage, DB age, native dependencies, and EOL.
2. Can full marks be given for vulnerability management?
3. If an approved sandbox image is available, run:

~~~bash
# READ-ONLY on approved image; scanner may require DB download.
syft APPROVED_IMAGE_REFERENCE -o spdx-json
grype APPROVED_IMAGE_REFERENCE
~~~

4. Compare component inventory against the vendor’s SBOM and note discrepancies.
5. Classify false negatives/unknowns without running real exploits to “prove” them.

**Answer:** “0 critical” is valid only per tool/scope/timestamp; native binaries and stale feeds create blind spots. **PASS:** Coverage statement and evidence gaps documented rather than marking supplier SAFE.

### Lab F — Signature Verification and Signer Compromise Tabletop

**Prerequisites:** Approved public key obtained via an **independent trusted channel**, lab image digest.

~~~bash
# VERIFY ONLY; no need to run the container.
cosign verify --key /path/to/approved-publisher.pub \
  registry.example.invalid/team/image@sha256:REPLACE_WITH_REAL_DIGEST
~~~

**Tasks:**

1. Explain where the trust root/fingerprint came from and how it is stored.
2. Record signed digest, signer identity, verification outcome, and policy scope.
3. If the signature is valid while a CVE remains unpatched, may it be released?
4. Tabletop: the vendor reports private signing key compromise—which trust must be halted and which artifacts inventoried?
5. Design trust-root rotation without opening arbitrary image pulls.

**Answer:** A signature does not prove absence of vulnerabilities; signer compromise requires trust-policy review/revocation. **PASS:** Verification evidence and digest/identity-scoped incident response without touching production keys.

### Lab G — Registry RBAC, Immutable Tags, and Auditing by Design

**Context:** Private lab registry roles:

~~~text
ci-build:       push to lab/app (no delete)
cluster-pull:   pull from lab/app (no push/delete)
registry-admin: manage policies with approval
anonymous:      no access to private lab/app
~~~

**Tasks:**

1. Draw a role/action matrix for push, pull, delete, retag, and change policy.
2. Identify the risk if `cluster-pull` also holds push/delete rights.
3. Specify required evidence for immutable tag/digest policy, deletion retention, and auditing.
4. Describe a negative test on a **test repository** with an authorized test principal; never test deleting/retagging production.
5. Specify how to quarantine an affected digest while preserving forensic evidence.

**Answer:** Separation of duties, auditing, and verified runtime admission prevent supply-chain substitution; registry immutability does not replace deploy-time policy. **PASS:** Least privilege, deny cases, and a no-production-mutation plan.

### Lab H — Read-Only Kubernetes Runtime Inventory by Node

**Goal:** Gather runtime version evidence and recognize Node API limits.

~~~bash
kubectl config current-context
kubectl auth can-i list nodes
kubectl get nodes -o custom-columns='NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.osImage,KERNEL:.status.nodeInfo.kernelVersion'
kubectl get runtimeclass
~~~

**Tasks:**

1. Record each node’s version/runtime and group by node pool.
2. Match runtime versions against vendor/distro support/EOL policies.
3. Does `Running/Ready` prove a node’s kernel/runtime is patched for a specific CVE?
4. Does an existing RuntimeClass mean the handler runs on every node?
5. List remaining evidence needed from the platform owner regarding shims/sandboxes/runtime config.

**Answer:** NodeInfo is an inventory, insufficient as CVE attestation; a RuntimeClass name does not prove the runtime handler exists on every node. **PASS:** Clear inventory plus unknowns, without running runtime exploits or accessing host paths.

### Lab I — Comparing Process Isolation Runtime and VM Sandbox

**Context:** Two runtime candidates for a plugin-processing workload:

| Attribute | Runtime P | Runtime V |
|---|---|---|
| Kernel boundary | Shared host kernel | Separate lightweight VM (synthetic) |
| Image compatibility | Broad | Some syscall/GPU limitations |
| Runtime telemetry | Per-node agent available | Lacks some syscall visibility |
| Startup/memory overhead | Lower | Higher in sample test |
| Support/EOL | Clear | Pending vendor confirmation |

**Tasks:**

1. What boundary does an untrusted-plugin threat model need?
2. Does Runtime V win automatically because it uses VMs?
3. Design 5 compatibility tests without exploiting container escapes.
4. Identify telemetry/incident blind spots when moving to a VM sandbox.
5. Define deployment blocks while vendor support remains unconfirmed.

**Answer:** A VM boundary may suit hostile workloads better, yet support, telemetry, performance, host integration, and compliance must still be evaluated. Runtime P may suffice for trusted workloads; choose by tier. **PASS:** Decision driven by threat model + evidence, not product labels.

### Lab J — Reviewing RuntimeClass, Pod Security, and Networking in Sandbox

**Goal:** Do not assume RuntimeClass automatically gives strong Pod isolation.

~~~bash
# READ-ONLY: only against existing sandbox resources.
kubectl -n supplier-eval-lab get pods \
  -o custom-columns='POD:.metadata.name,RUNTIMECLASS:.spec.runtimeClassName,NODE:.spec.nodeName,PHASE:.status.phase'
kubectl -n supplier-eval-lab get pod rv-supplier -o yaml
kubectl -n supplier-eval-lab get networkpolicy
kubectl -n supplier-eval-lab get serviceaccount
~~~

**Tasks:**

1. Distinguish missing `runtimeClassName` from an explicit sandbox handler.
2. Flag privileged/hostPath/hostNetwork/automount tokens in the spec if present.
3. Trace node pool and vendor runtime mapping.
4. Assess least-privilege/secret/egress policies and audit log evidence.
5. If permissions are missing or the Pod does not exist, report NOT TESTED rather than creating a privileged Pod.

**PASS:** Table comparing runtime selection vs. actual node/config, security-context review, and gap owners.

### Lab K — Managed Kubernetes Shared Responsibility and Auditing

**Context:** Vendor provides “fully managed Kubernetes,” while nodes are **customer-managed**, and registry/KMS are operated by another team.

**Tasks:**

1. Write a RACI for control plane, node OS/CRI, CNI, Pod admission, IAM/KMS, and backups.
2. Who is responsible for patching kernel CVEs on self-managed nodes?
3. Does a provider API availability SLA automatically guarantee log retention?
4. Use read-only API calls to inspect Node OS/CRI versions and KSA/NetworkPolicy in the lab namespace.
5. Draft three questions on support remote access, data export, and incident notification.

**Answer:** A managed control plane does not mean the vendor manages all nodes/workloads. Contract + observed configuration decide. **PASS:** Zero unassigned responsibilities, with customer owners for each customer control.

### Lab L — Testing Admission Policy Denial of Dangerous Pods via Dry-Run

**Goal:** Verify shared responsibility at the admission layer without actually creating a dangerous workload.

In a lab namespace configured with Pod Security Admission `enforce=restricted` (preconfigured by admin), test using **server-side dry-run only**:

~~~yaml
# supplier-rejected-pod.yaml: DO NOT apply for real.
apiVersion: v1
kind: Pod
metadata:
  name: supplier-privileged-rejection-test
  namespace: supplier-eval-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/lab/test@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: true
~~~

~~~bash
# Mutating API intent but DRY-RUN: does not persist the Pod.
kubectl -n supplier-eval-lab apply \
  --dry-run=server -f supplier-rejected-pod.yaml
~~~

**Tasks:**

1. Record the expected PSA/admission rejection without needing the Pod to actually run.
2. If RBAC rejects before PSA, which gate was tested?
3. If dry-run succeeds, what should be inspected regarding PSA namespace labels and policy features?
4. Document evidence including server response, namespace/test ID, timestamp, and reviewer.
5. Explain why an advertised “Pod Security” feature is insufficient if the customer never enables policies.

**Answer:** Rejected by PSA enforce = PASS on prevention for this case; an RBAC denial does not verify PSA; admission allowing what must be rejected = FAIL requiring investigation—never apply a real privileged Pod. **PASS:** Correct layering without relaxing baselines to test.

### Lab M — Scoring Vendors A/B/C with Separate Hard Gates

**Goal:** Perform transparent scoring following Section 21.

**Tasks:**

1. Verify weights sum 20+20+15+15+10+5+10+5 = 100.
2. Compute the three weighted totals from the 1–5 matrix.
3. Which vendor has the highest total score?
4. Suppose Vendor B fails the signer hard gate; can B be selected?
5. Create a risk register entry for Vendor A: one exception with owner/expiry/scope.
6. Propose weight adjustments if the service processes PII and explain why weights must not be altered arbitrarily after seeing results.

**Answer:** A = 83, B = 87, C = 66. B scores highest yet **fails a hard gate**, so it cannot be approved for critical releases. Data is synthetic and does not reflect real vendors. **PASS:** Formula correct, gate-first, and risk acceptance clearly separated.

### Lab N — Tabletop: Vendor Signer Key Compromise or Registry Outage

**Scenario:**

~~~text
09:00 Supplier alerts possible signing key compromise.
09:08 Registry B experiences an outage in the primary region.
09:15 CI wants to bypass signature verification to push a hotfix in time.
09:30 SRE needs to scale workloads while nodes lack cached images.
10:00 Security requests a forensic image digest inventory.
~~~

**Tasks:**

1. Identify who is authorized to freeze releases/pulls/approvals and notify stakeholders.
2. Why does disabling signature verification to “fix an outage” increase risk?
3. List evidence needed to trace impacted signer keys and digests.
4. Design a mirror/restore path using verified artifacts and trusted keys.
5. Specify RTO/RPO and items to measure across registry/cluster without confusing SLAs.
6. Build a vendor notification timeline and owner assignments.

**Answer:** Prioritize containment, a verified alternate registry/mirror, trust-root rotation, alerting/admission policies, and approved safe artifacts. Never use an outage as an excuse to trust arbitrary signatures. **PASS:** Incident decision tree, restoration and audit plan, without altering production keys/policies in the lab.

### Lab O — Capstone: Selecting an Image/Runtime/Container Service Supplier

**Context:** An enterprise is deploying a multi-region service processing customer data. The candidate architecture combines a community base image, a vendor runtime sandbox, and managed Kubernetes/registry. Traffic is international, part of the data is regulated, HPA/rolling updates apply, and recovery targets are defined.

**Mandatory tasks:**

1. Define legal entity + product edition + service/region + versions/digests + tier.
2. Draw trust boundaries: image → CI → registry → admission → runtime → data/secrets.
3. Build an inventory of suppliers/upstream/downstream and admin/source/key permissions.
4. Lock in hard gates for provenance, patch support, IAM/audit, privacy, and exit.
5. Collect an evidence register with source, owner, timestamp, scope, and verification outcome.
6. Use sandbox-only read-only commands to inspect image manifests/digests/node runtimes.
7. Build RFI/RFP questions for image, CRI/runtime, registry, and managed Kubernetes.
8. Score the weighted matrix with at least three synthetic candidates, scoring only cells with evidence.
9. Record residual risks/exception owners/expiries and approval authority.
10. Design a PoC: signed image admission, non-privileged Pod, network egress, auditing.
11. Build a shared-responsibility table for control plane, nodes, keys, Pod policies, and IR.
12. Design a patch/advisory/SBOM re-scan pipeline.
13. Write a contract checklist covering breach notice, DR/restore, data deletion, and right-to-export.
14. Specify an exit test using synthetic data and OCI artifact/key/manifest export.
15. Define renewal/reassessment triggers and a KPI dashboard.
16. Submit the final decision: **APPROVED / CONDITIONAL / HOLD / REJECT**, with gates/evidence/risk owner.

**Deliverables:** Threat model document, vendor evidence register, scoring worksheet, hard-gate matrix, RACI, sandbox technical checks, contract/exit review, and final decision record. **Unsatisfactory** if relying solely on logos/certifications, feature advantages, or price without artifact verification and shared responsibility.

## 27. Common Misconceptions in Supplier Evaluation

| Misconception | Correct understanding |
|---|---|
| “A well-known vendor is surely secure.” | Brand does not replace artifact identity, security controls, or specific evidence. |
| “Being certified means every service/region is safe.” | Check scope, period, exclusions, and evidence for the exact product/version. |
| “Managed Kubernetes means the cloud handles all workload security.” | Shared responsibility depends on control plane, node mode, IAM, KSA, Pod policy, network, and data. |
| “A 99.9% SLA guarantees CVEs are patched within hours.” | Uptime SLAs differ from patch/incident/security response SLAs. |
| “A high total score can make up for missing signatures/trust roots.” | Hard gates must pass before scoring; a high score never overrides a fatal risk. |
| “No evidence yet so just score 5 and wait for the vendor later.” | Use PENDING_EVIDENCE/HOLD; never invent evidence or mark PASS prematurely. |
| “One good product means all products from that vendor are good.” | Evaluate each service, edition, region, tenancy, and lifecycle separately. |
| “An OCI image digest alone proves the vendor released the image.” | A digest identifies bytes, not signer/source trust. |
| “Image labels/maintainer are unfalsifiable proof of identity.” | Image metadata is controlled by whoever built it; verify via independent channels. |
| “Private registries always have better provenance than public registries.” | Registry access restrictions do not guarantee build provenance or signatures. |
| “A signature means the image has no CVEs.” | A signature proves the signer signed the digest; run separate scanning/triage and policy checks. |
| “A public key downloaded from the same compromised source is trustworthy enough.” | Trust roots must be established out-of-band, with rotation/revocation. |
| “Cosign verify PASS means the signer stays trusted forever.” | Keys/identities can be compromised or revoked; check scope/time/policy. |
| “Tags using fixed versions are immutable.” | Unless the registry enforces immutability, tags can still change. |
| “OCI index digest and Pod imageID must match identically.” | Multi-arch indices and platform manifests carry different digests. |
| “An SBOM always lists 100% of dependencies.” | Static linking, vendoring, native components, and scanner gaps can omit items. |
| “Scanner showing 0 critical CVEs means no vulnerabilities.” | Coverage, DB freshness, environment, exploitability, and false negatives all matter. |
| “Vendor having VEX means all CVEs have zero impact.” | VEX must match the exact artifact/version/config with supporting evidence. |
| “Publisher released a patch means the application is patched.” | You must rebuild/redeploy and verify workload observed imageIDs. |
| “An EOL base image stays safe if it currently has no findings.” | Lack of future support/patches is a risk requiring management. |
| “containerd and CRI-O are identical to runc and Docker daemon.” | CRI, runtime shim, and low-level OCI layers have distinct roles and support matrices. |
| “CRI compliant is a security certification.” | CRI is an integration interface; it proves neither least privilege nor kernel boundaries. |
| “Having a RuntimeClass means every node can run the sandbox runtime.” | Runtime handler/node configuration must support it; test real placement/telemetry. |
| “Containers with namespaces/cgroups have VM-like kernel boundaries.” | Standard Linux process isolation shares the host kernel. |
| “VM-based sandboxes eliminate every escape risk.” | Hypervisors, integrations, configuration, and vendor patches remain attack surfaces. |
| “The strongest sandbox always gives the best latency.” | Compatibility, startup, memory, GPU, and telemetry trade-offs need benchmarking. |
| “Rootless app means the host runtime has no elevated privilege.” | Application user and daemon/runtime privileges are two separate axes. |
| “Vendor offering read-only logs already meets forensic requirements.” | Integrity, retention, timestamps, export, access controls, and incident access are required. |
| “Enabling logs in the console guarantees the SOC receives alerts.” | Verify ingestion, rules, notifications, ownership, and evidence retention. |
| “Having a NetworkPolicy object means all traffic is properly blocked.” | CNI policy enforcement and safe positive/negative tests are needed. |
| “Registry tag immutability suffices against image substitution.” | Restrict push/sign/deploy, audit, enforce admission, and verify digests. |
| “Registry scan service automatically detects every package.” | Scanners have ecosystem, OS, and platform coverage limits. |
| “SBOMs can be sent to any SaaS because they hold no sensitive data.” | SBOMs can disclose tech stack/versions and exposure; check privacy/NDAs. |
| “Vendor encrypts at rest so no one at the vendor can decrypt.” | Key ownership, admin access, and decryption paths must be verified. |
| “Admin console MFA protects all CI machine tokens.” | Service identities/OIDC/short-lived credentials need their own policies. |
| “Vendor being SOC 2 certified proves compliance with all laws.” | Audit reports have boundaries; conduct separate legal/privacy reviews per jurisdiction/contract. |
| “Open source needs no due diligence.” | Evaluate maintainer health, advisory processes, licensing, and build/distribution. |
| “GitHub stars prove a project is secure.” | Popularity does not replace CVE response, support, or provenance. |
| “A runtime image with no public CVEs needs no updates.” | Zero reported CVEs does not prove zero unknown flaws or absence of EOL risk. |
| “Multi-region service guarantees successful recovery.” | Backup/restore, IAM/KMS, image mirrors, and DR drills prove RTO/RPO. |
| “Exit strategy only needs exporting Kubernetes YAML.” | Data, keys, identities, CNI/CSI extensions, logs, and contracts must migrate too. |
| “Vendor self-signing images gives sufficient independence.” | Trust roots and release approvals need checks to prevent single-principal compromise. |
| “You only need to evaluate when signing the contract.” | CVEs, EOL, breaches, feature changes, and support incidents require reassessment. |
| “Just score 1 for anything lacking evidence.” | UNKNOWN may warrant HOLD; never mix evidence gaps with confirmed control FAILs. |
| “Vendor B scored 87/100 so select it despite missing a hard gate.” | Hard gates precede score: 87 does not legitimize a signer trust failure. |
| “Managed services always have access to customer data.” | Access paths depend on architecture/config/contract; verify in practice. |
| “Running one inspect command verifies the whole supply chain.” | Inspect is one step; signatures/provenance, support, patching, and deployment need separate evidence. |
| “In a sandbox you can delete registry images or swap node runtimes at will.” | Operate strictly within authorized scope; prefer read-only/dry-run in labs. |

## 28. Acceptance Checklist and Governance Records

### 28.1. Scope, Owners, and Risk Classification

- [ ] Identify legal entity, upstream OSS, downstream distributor, and service operator.
- [ ] Scope the exact product, edition, version, region, support tier, and tenancy model.
- [ ] Record business purpose, data classification, trust tier, and impact/RTO/RPO.
- [ ] Draw source → build → registry → admission → runtime → data trust boundaries.
- [ ] List vendor permissions over code, images, keys, IAM, clusters, and logs.
- [ ] Record business owner, platform owner, security reviewer, and procurement/legal owner.
- [ ] Write a risk statement: cause → impact path → controls → residual risk.
- [ ] Do not automatically expand scope to new services just because another service from the same vendor was approved.

### 28.2. Exclusion Criteria / Hard Gates

- [ ] Publisher/source distribution identity verified through a trusted channel.
- [ ] Digest-based artifact identity and verification/admission path matching the tier.
- [ ] Signing/attestation process, trusted rebuild/mirror, or approved alternative in place.
- [ ] No EOL/unsupported images accepted into critical production without valid mitigations.
- [ ] Supported patch/SLA/advisory/incident response processes covering relevant layers.
- [ ] Least-privilege and auditing across CI, registry, KMS, and cluster/runtime admin.
- [ ] Data, storage locations, subprocessors, and retention/deletion comply with policy/contract.
- [ ] Shared responsibility contractually defined or clearly owned, with no orphaned controls.
- [ ] Restore/export/exit plan established for critical services.
- [ ] FAIL/PENDING evidence items recorded separately from weighted scores.

### 28.3. Image / Supply-Chain Evidence Quality

- [ ] Record publisher identity, official repository, and release channel.
- [ ] Record OCI image index/manifest digest, platforms, and labels as metadata.
- [ ] Verify signature/attestation using an approved trust root/issuer.
- [ ] Provenance links source commit, builder/workflow identity, and artifact digest.
- [ ] SBOM matches ecosystems and OS/platform; coverage gaps are documented.
- [ ] Scan/VEX/advisories record tool/DB/feed timestamps.
- [ ] Base image dependency chain and support/EOL dates checked.
- [ ] Vendor-published fix distinguished from customer-deployed fix.
- [ ] Policy blocks redeployment of affected/compromised digests.
- [ ] Reports/attestations stored in an independent audit store with restricted access.

### 28.4. Runtime and Kubernetes Technical Assessment

- [ ] Runtime implementation/distributor, CRI/OCI versions, and support matrix clear.
- [ ] Inventory of node OS/kernel/CRI and applicable CVEs maintained.
- [ ] Namespaces/cgroups/capabilities/seccomp/LSM/non-root settings reviewed.
- [ ] Runtime sockets/hostPath/privileged withheld from app Pods that do not need them.
- [ ] RuntimeClass/sandbox handler executes on the proper node class and is tested.
- [ ] Shared-kernel vs. VM/user-space boundary evaluated against the threat model.
- [ ] Compatibility tests cover storage/network/GPU/identity/telemetry.
- [ ] Admission, NetworkPolicy, and image verification demonstrated in sandbox.
- [ ] Runtime/host/CNI patching and node drain/canary rollback plans exist.
- [ ] Managed control plane is never claimed to replace app security context responsibility.

### 28.5. Registry / CI / Scanner and IAM

- [ ] Push/pull/delete/retag and signer permissions separated under least privilege.
- [ ] Machine credentials scoped, expiring/rotating, and never embedded in images.
- [ ] Registry immutability/retention/quarantine configured and audited.
- [ ] Hosted CI runner isolation, caching, dependency pins, and build secrets evaluated.
- [ ] Build attestations independently verified where critical releases require them.
- [ ] Scanner covers OS, package ecosystems, and native/static binaries.
- [ ] Uploading private images/source/SBOMs to external scanners complies with DPA/privacy.
- [ ] Private network connectivity/egress restrictions applied to necessary services.
- [ ] Key ownership, KMS rotation/backup, and vendor support access verified.
- [ ] Event logs support export/retention and tamper/deletion protection.

### 28.6. Managed Services, Privacy, and Contracts

- [ ] Shared-responsibility RACI covers control plane, node OS/CRI, CNI, workloads, IAM, secrets, and DR.
- [ ] Service availability SLAs separated from security patch / incident response SLAs.
- [ ] Independent audits/certifications matched to exact product/region/period.
- [ ] Data processing purpose, residency, backups, and subprocessors documented.
- [ ] Breach notice, cooperation, logs/forensic access, and key compromise processes established.
- [ ] API/runtime feature support changes and deprecation notices covered.
- [ ] Emergency CVE patching support and exception handling defined.
- [ ] Rights to export logs, artifacts, SBOMs, keys/data included under suitable contract terms.
- [ ] Licensing/IP, rights to mirror/rebuild, data deletion, and exit clauses reviewed.
- [ ] Independent legal/privacy review conducted when processing regulated data.

### 28.7. PoC and Verification Evidence

- [ ] PoC executed strictly in an authorized sandbox with synthetic data.
- [ ] Tests record tool versions, input digests, expected and observed outcomes.
- [ ] Read-only inspection only for node runtime inventory and Pod image references/imageIDs.
- [ ] Image origin and signatures/provenance verified against a trusted identity.
- [ ] Admission dry-run rejects privileged Pods in restricted namespaces where policy requires.
- [ ] Negative tests for registry RBAC, IAM, and NetworkPolicy use safe scopes.
- [ ] No container escapes, CVE exploits, host socket mounts, or production node upgrades attempted.
- [ ] PASS, FAIL, PENDING, and INCONCLUSIVE clearly distinguished.
- [ ] Evidence register includes timestamp, reviewer, environment, and recheck date.
- [ ] Never mark PASS based solely on vendor claims or “supported” yet unconfigured cluster features.

### 28.8. Scoring, Approval, and Exceptions

- [ ] Hard gates evaluated **before** scoring.
- [ ] Weights totaling 100%, rubric version, and approver recorded.
- [ ] Every score carries an evidence ID and reviewer.
- [ ] High scores never mask a hard-gate FAIL.
- [ ] No synthetic scores assigned for missing evidence.
- [ ] Sensitivity analysis conducted for changes in data/trust tier.
- [ ] Residual risks include owner, scope, expiry, and compensating controls.
- [ ] Approval authority rests with appropriate business/security/legal/platform owners.
- [ ] Decision record states APPROVED/CONDITIONAL/HOLD/REJECT and rationale.
- [ ] Approval applies strictly to the evaluated scope/region/product/version.

### 28.9. Monitoring, DR, and Exit

- [ ] Process exists to intake vendor advisories and re-scan old images upon new CVEs.
- [ ] EOL/support lifecycles tracked for images/runtimes/managed services.
- [ ] Reassessment triggers defined for breaches, signer compromise, SLA violations, or feature changes.
- [ ] Node/image digest inventory reconciles actual patching timelines.
- [ ] Backup/restore tested and aligned with RTO/RPO targets.
- [ ] Alternate trusted image registry/mirror or continuity plan ready for critical services.
- [ ] OCI artifacts, configs, SBOMs, logs, and synthetic data exportable to an independent environment.
- [ ] Plans prepared to rotate/reissue KMS keys, tokens, KSA IAM, and vendor support accounts upon exit.
- [ ] Data deletion/retention/backup teardown verified per contract.
- [ ] Periodic review covers exceptions, cost/lock-in, and security outcomes.

## 29. Summary and Decision Framework

Evaluating container suppliers is an exercise in **supply-chain and operational risk governance**, not a contest to pick the product with the most features or fewest CVEs. The three supplier groups carry distinct responsibilities:

1. **Image publisher/build/registry:** Who produces artifacts, which signers are trusted, which digests deploy, whether SBOMs and CVE histories are transparent, and what licensing/EOL applies?
2. **Container runtime/sandbox:** What kernel boundary truly exists, what runtime privileges apply, whether CRI/OCI/host versions are supported, and how patching/telemetry/rollbacks work?
3. **Managed Kubernetes and container services:** Which parts of control plane/nodes/network/IAM/data belong to the supplier vs. the customer, and are logs/IR/DR/exit executable in practice?

**Six-step decision flow:**

~~~text
1. Scope
   -> legal entity, product/version/region, use case, data, privileges

2. Threat model
   -> identity, supply chain, runtime, multi-tenant and outage boundaries

3. Hard gates
   -> publisher trust, artifact control, patch support, IAM, privacy, IR, exit
   -> FAIL => do not approve production scope

4. Evidence
   -> signatures/SBOM/provenance, docs/audits, sandbox tests, timelines
   -> UNKNOWN => request evidence/HOLD

5. Compare
   -> weighted score, operational fit, lifecycle, cost, residual risk
   -> conditional acceptance requires named owner/expiry

6. Operate
   -> admission + observed image/runtime checks
   -> recurring advisories, CVE remediation, DR/exit drills, vendor re-review
~~~

### 29.1. A Better Question Than “Which Supplier Is Best?”

> “**Which supplier meets the hard gates for this workload/data/tier, provides independent evidence of artifact and runtime boundaries, lets the organization retain operational security control, and can respond, recover, or be exited cleanly during an incident?**”

No responsible answer can be given without specifics on product edition, version, region, contract, identities, and threat model. **APPROVED** is always scoped—never a permanent blanket seal across an entire vendor.

### 29.2. Sample Final Decision Record

~~~yaml
decision_id: VENDOR-CONTAINER-EXAMPLE-007
assessment_as_of: "YYYY-MM-DD"
supplier_product_scope: "Supplier A / service X / region Y / release Z"
workload_risk_tier: "TIER_1_CRITICAL"
data_classification: "synthetic lab -> production review required"
hard_gates:
  publisher_trust: PASS
  vulnerability_patch_support: PASS
  identity_and_audit: PASS
  data_privacy: PASS
  disaster_recovery_exit: PENDING_EVIDENCE
weighted_score: 83
score_scale: 100
decision: HOLD
reason: "Critical DR/exit gate not yet verified"
required_actions:
  - "Run synthetic restore and exit PoC"
  - "Obtain contract RTO/RPO and ownership matrix"
evidence_register: "controlled-reference"
approver: "authorized risk owner"
exception_expiry: null
next_review_date: "YYYY-MM-DD"
~~~

This is illustrative: despite solid scores elsewhere and a total of 83, the **critical DR/exit hard gate remains PENDING, so the decision is HOLD**, not APPROVED.

**Takeaway for DEVSECOPS_CONTAINER_SECURITY learners:** Choosing container images, runtimes, and services is a decision to grant trust across **source, builders, registries, kernel boundaries, IAM, data, and incident operations**. Demand evidence for the exact artifact and environment, use safe tests to confirm controls are effective, manage residual risk, and prepare your **vendor exit strategy** from the very start of the contract.

## Official References and Recommended Further Reading

1. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): threats across container images, registries, orchestrators, hosts, and runtimes.
2. [NIST SP 800-218 — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final): secure software development practices and supply-chain risk requirements.
3. [NIST SP 800-161 Rev.1 — Cybersecurity Supply Chain Risk Management Practices](https://csrc.nist.gov/pubs/sp/800/161/r1/final): supplier and supply-chain risk evaluation.
4. [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): governance, supply chain risk, identify/protect/detect/respond/recover.
5. [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): OCI manifests, indices, layers, and image digests.
6. [Open Container Initiative — Runtime Specification](https://github.com/opencontainers/runtime-spec): OCI runtime contracts and process/container configuration.
7. [Open Container Initiative — Distribution Specification](https://github.com/opencontainers/distribution-spec): registry/distribution APIs and artifact identity.
8. [Kubernetes — Container Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digests, pull behavior, and caching.
9. [Kubernetes — Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/): CRI integration and runtime configuration.
10. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime handlers and scheduling.
11. [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): Node status and runtime/kubelet information.
12. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): workload hardening controls and admission baselines.
13. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn modes and versioning.
14. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI-dependent network isolation.
15. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, privileges, seccomp, and capabilities.
16. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit policies/backends and evidence retention.
17. [Kubernetes — Kubernetes Security Overview](https://kubernetes.io/docs/concepts/security/overview/): cluster security, authentication, and controls.
18. [Sigstore Documentation](https://docs.sigstore.dev/): Cosign image signature/attestation verification and trust identities.
19. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): build provenance/integrity requirements.
20. [in-toto Attestation Framework](https://in-toto.io/): signed supply-chain statements and provenance.
21. [SPDX — Software Bill of Materials](https://spdx.dev/): SBOM format and inventory exchange.
22. [CycloneDX — Bill of Materials Standard](https://cyclonedx.org/): SBOM and dependency inventory.
23. [CISA — Software Bill of Materials](https://www.cisa.gov/sbom): SBOM guidance and supply-chain transparency.
24. [OpenSSF Scorecard](https://securityscorecards.dev/): upstream OSS project security signals; an input only, not a certification.
25. [OpenSSF Best Practices Badge](https://www.bestpractices.dev/): project development practices and security process signals.
26. [OCI Artifacts and Referrers](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): artifact relationships such as signatures/SBOMs and registry capabilities.
27. [containerd Documentation](https://containerd.io/docs/): CRI/runtime architecture and operational guidance.
28. [CRI-O Project](https://cri-o.io/): Kubernetes CRI implementation and project lifecycle.
29. [gVisor Documentation](https://gvisor.dev/docs/): user-space kernel sandbox model and compatibility.
30. [Kata Containers Documentation](https://katacontainers.io/): VM-based container isolation and integration model.

> **Version, legal, and source limitations:** This is training material, not a real-world evaluation of any vendor, compliance certification, legal advice, or guarantee of zero CVEs. SLSA/Sigstore/OCI/Kubernetes/CRI/RuntimeClass, cloud managed services, registry/image tooling, and data residency regulations vary by version, product edition, region, point in time, and contract. All vendor, SLA, score, scope, image digest, identity, and CLI command examples are illustrative; only perform checks in authorized sandboxes with current tools and evidence. **Never choose a supplier based solely on brand or score, never bypass a hard gate, and never test exploits/escapes or modify production runtimes/clusters to “verify” a supplier.**
