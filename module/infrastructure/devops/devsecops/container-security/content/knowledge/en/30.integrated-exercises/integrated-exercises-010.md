# Completing the Security Dossier from Threat Model to Verifiable Evidence

A DevSecOps team may have a hardened Dockerfile, an image with an SBOM, a valid registry signature, and a Kubernetes Deployment with a strict Pod Security Context. However, when an auditor or Incident Commander asks **"Why is this workload allowed to run? Which risks were analyzed? What is the actual image digest? Which policy evaluated the request? Who approved the exception? Where are the runtime evidence and incident response procedures?"**, the answer cannot be a collection of disconnected screenshots.

The lesson **"Completing the Security Dossier from Threat Model to Verifiable Evidence"** is the integrated exercise of the **Integrated Exercises** chapter, under the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking across build, distribution, and workload execution: image design, vulnerability scanning, SBOM, registry protection, Linux privilege restrictions, secrets, Kubernetes policies, runtime monitoring, and incident response. This lesson brings those areas into a single capstone with inputs, decisions, outputs, and traceable evidence.

**Goal of the lesson:** produce an auditable security dossier linking **threat model → control requirements → image design/build → SBOM and scanning → signing/distribution → admission/runtime → monitoring/response → evidence and risk acceptance**. The dossier must state what was verified, by which source, at what time, on which image/workload/node, and which gaps remain UNKNOWN.

## 1. Capstone Context and Deliverables

### 1.1. Fictional Scenario

You are the DevSecOps team supporting the **Northstar Orders** service, an order-processing API running in Kubernetes. The service has a Linux workload named `orders-api`, built via CI, pushed to a private registry, and deployed into the `orders-prod` namespace. The application reads configuration details and a database credential provisioned by a secret manager; it receives requests from an API gateway and connects to an internal database. An on-call operations team, a platform team managing the cluster, a security team managing controls, and an application team owning the source code are involved.

For the release, the organization wants to demonstrate that:

- Source code and the build process are reviewed; no credentials are placed into images/layers.
- Images are pinned by immutable digest, with an SBOM, vulnerability assessment, and provenance.
- Only artifacts signed by a trusted identity are promoted/deployed.
- Containers run as non-root, non-privileged, drop unnecessary capabilities, have seccomp configured, and use a read-only root filesystem.
- Writable paths, secrets, workload identity, RBAC, and network access are scoped to least privilege.
- Admission decisions and runtime state can be reconciled with the approved release.
- Alerts have procedures for triage, evidence preservation, containment, recovery, and post-incident review.
- Reports clearly state PASS/FAIL/UNKNOWN, exceptions, owners, and deadlines.

This system and data are **fictional**. There are no real production credentials, real customers, real registries, or real clusters in this lesson. `.invalid` domain names, placeholder image digests, and fake audit IDs are used strictly for illustration.

### 1.2. Roles in the Exercise

| Role | Responsibilities |
| --- | --- |
| Product/application owner | Data processing purpose, business requirements, workload ownership |
| Developer/build owner | Source code, dependencies, Dockerfile, CI workflow, provenance |
| Platform/Kubernetes owner | Cluster, nodes, CRI, admission, RBAC, NetworkPolicy, runtime baseline |
| Security engineer | Threat model, control design, review findings, policy exceptions |
| Registry/supply-chain owner | Image digest, access, signing, retention, artifact verification |
| SRE/on-call | Availability, monitoring, alert routing, canary, and recovery |
| Incident Commander (IC) | Incident coordination, severity, containment and closure decisions |
| Evidence custodian/auditor | Collection, integrity checks, access control, and chain of custody |

In the lab, a single learner may play multiple roles, but must clearly record who proposes, who reviews, who approves, and who collects evidence. Never self-approve your own exception in situations requiring independent approval.

### 1.3. Final Deliverables

1. Threat model containing assets, trust boundaries, data flows, abuse cases, risk ranking, and assumptions.
2. Control traceability matrix: risk → control ID → implementation → test → evidence → owner.
3. Secure build specification and sample Dockerfile.
4. Image identity record: source commit, build run, base digest, final digest, provenance.
5. SBOM and vulnerability assessment with scanner/version/database timestamp.
6. Signature/attestation verification record and registry access policy.
7. Kubernetes workload manifest, RBAC/ServiceAccount, Secret handling, NetworkPolicy, and admission checks.
8. Runtime validation report with seccomp/capabilities/non-root/rootfs/mounts and health checks.
9. Monitoring/incident response plan along with a tabletop report.
10. Evidence manifest, final security dossier, exceptions/residual risks, and sign-off.

## 2. Scope, Assumptions, and Safety Rules

### 2.1. Technical Scope

| Component | Scope in Capstone |
| --- | --- |
| Source/build | One API service, lockfiles, multi-stage Dockerfile, CI identity |
| Artifact | One Linux container image, OCI digest, SBOM, scan report, signature |
| Registry | Fictional private registry, immutable digest, push/pull roles |
| Kubernetes | Namespace, Deployment, ServiceAccount, RBAC, Pod Security, NetworkPolicy, admission |
| Runtime | Linux kernel, container runtime, process identity, mounts, runtime telemetry |
| Data/secrets | Credential reference to secret manager; no real values stored |
| Governance | Policy version, approvals, exceptions, evidence retention |
| Incident | One integrated image/policy/runtime anomaly scenario |

### 2.2. Assumptions

- The target Kubernetes cluster supports the illustrated APIs/fields; the platform owner verifies the actual version.
- The workload is Linux; Windows containers require a separate policy branch.
- The cluster CNI supports enforcing NetworkPolicy; if not, network controls must be verified through another mechanism.
- The registry supports digest references and the corresponding signature/attestation mechanism.
- The build runner is isolated, has a dedicated identity, and does not have cluster-admin privileges.
- SBOM/scanner tools are version-pinned; the vulnerability DB timestamp is recorded.
- Audit/runtime collectors have limited read permissions and the evidence store is protected.

If an assumption does not hold in the learning environment, record `NOT AVAILABLE`/`UNKNOWN` and specify the owner who must confirm. Do not assume tools/features are enabled without verification.

### 2.3. Safety Boundaries

Only run commands that write changes inside the **authorized sandbox**. Do not run on production; do not use `--privileged`, `seccomp=unconfined`, `CAP_SYS_ADMIN`, host PID/network namespaces, sensitive `hostPath`, or mount the Docker socket. Do not read token/Secret payloads, do not pull or run untrusted images, do not exploit CVEs/container escapes, and do not generate egress to external destinations. Do not modify real audit retention, admission failure policy, registry permissions, or node settings without change approval.

All placeholders such as `<APPROVED_IMAGE_DIGEST>`, `<REGISTRY>`, and `<KMS_KEY_URI>` must be replaced with authorized sandbox values and verified before execution. Sample commands may need adjustment depending on tool versions; if prerequisites are not met, perform the static/offline portion and explicitly record that runtime tests were not executed.

## 3. End-to-End Flow and Trust Boundaries

~~~mermaid
flowchart LR
  DEV["Developer / source repository"] --> PR["Review + branch protection"]
  PR --> CI["Isolated CI builder"]
  CI --> IMG["OCI image + digest"]
  CI --> SBOM["SBOM + scan + provenance"]
  IMG --> SIGN["Sign / attest"]
  SBOM --> SIGN
  SIGN --> REG["Private registry"]
  REG --> ADM["Kubernetes admission"]
  POL["Policy bundle + trust roots"] --> ADM
  ADM --> POD["Pod / ServiceAccount / volumes"]
  POD --> RUN["Node kernel + CRI runtime"]
  RUN --> TEL["Runtime/network/audit telemetry"]
  ADM --> DEC["Admission decision logs"]
  TEL --> EV["Evidence collector + custody"]
  DEC --> EV
  CI --> EV
  REG --> EV
  EV --> DOS["Security dossier / audit / IR"]
~~~

Trust boundaries to mark in the threat model:

1. Developer workstation → source repository.
2. Source repository → CI runner/build environment.
3. CI builder → artifact/registry/signing identity.
4. Registry → cluster/node image pull.
5. Kubernetes API/admission → kubelet/CRI/runtime.
6. Container process → node kernel, volumes, secrets, network, and service identities.
7. Telemetry sources → evidence collector/SIEM.
8. Evidence store → auditor/incident responders.

Each boundary must specify authentication, authorization, integrity, confidentiality, logging, and owner. Do not treat the internal network as an already-safe trust boundary.

## 4. Building a Traceable Threat Model

### 4.1. Asset Identification

| Asset ID | Asset | Value/Risk | Owner |
| --- | --- | --- | --- |
| A-01 | Source code and build workflow | Application and artifact integrity | App/build owner |
| A-02 | CI identity and signing authority | Can produce/approve artifacts | Build/security owner |
| A-03 | Image/registry digest | Runtime code and supply-chain trust | Registry owner |
| A-04 | SBOM/scan/provenance | Component and origin evidence | Supply-chain owner |
| A-05 | Kubernetes API/cluster | Workload and policy control | Platform owner |
| A-06 | Database credential | Order data access privileges | Data/identity owner |
| A-07 | Pod/ServiceAccount identity | API/cloud workload permissions | Platform/app owner |
| A-08 | Order/customer data | Confidentiality, integrity, availability | Product/data owner |
| A-09 | Node kernel/CRI | Container and host isolation | Platform owner |
| A-10 | Audit/runtime evidence | Investigation and control proof | Security/evidence owner |

### 4.2. Actors and Threat Assumptions

- External attacker sending malicious input to the API.
- Attacker who compromised a dependency or source maintainer account.
- Attacker who obtained a CI token/registry credential.
- Insider with permissions to deploy or alter policy/namespace.
- Process inside the container is compromised and attempts privilege escalation.
- Compromised workload attempts to read secrets, call the Kubernetes API, or exfiltrate data.
- Attacker alters/deletes evidence to conceal activity.

Do not assume by default that the attacker already has kernel or cluster-admin privileges. Those scenarios are classified at separate impact levels and require host/control-plane response.

### 4.3. Data Flow and Sensitive Data

| Data flow | Data | Controls to evaluate |
| --- | --- | --- |
| Source → CI | Code, lockfiles, build args | Branch review, dependency pinning, runner isolation |
| CI → Registry | Image layers, labels, attestations | Least privilege push, signing identity, digest immutability |
| Registry → kubelet | Image bytes, pull identity | Trusted registry, digest pin, pull secret/identity scope |
| Pod → Secret manager | Identity token/request | Workload identity, audience/scope, no static token in image |
| Pod → Database | Application data/credential | Egress allowlist, TLS, DB least privilege, rotation |
| Pod → Kubernetes API | API calls | ServiceAccount, RBAC, token automount |
| Runtime → SIEM | Process/network/file/audit metadata | Coverage, integrity, retention, redaction |

### 4.4. Abuse Cases by STRIDE

| ID | Abuse case | STRIDE | Primary impact | Prevent/detect controls |
| --- | --- | --- | --- | --- |
| T-01 | Dependency/source modified outside review | Tampering | Malicious build artifact | Branch protection, lockfile, provenance |
| T-02 | CI secret exposed via ARG/layer/log | Information disclosure | Registry/cloud access | Secret mount, short-lived identity, log redaction |
| T-03 | Image tag pointed to a different digest | Tampering | Runtime code substitution | Digest pinning, immutable tags, signature verification |
| T-04 | Image contains an exploitable CVE | Elevation/availability | Code execution/service outage | SBOM, scan, exploitability/risk policy, rebuild |
| T-05 | Container runs as root/privileged/excess capabilities | Elevation of privilege | Container/host impact | Non-root, drop ALL, seccomp, admission |
| T-06 | Rootfs/volume writable outside design | Tampering/persistence | Modify binary/config/data | Read-only rootfs, mount allowlist, file integrity |
| T-07 | Workload reads Secret or calls API with excess privileges | Information disclosure/elevation | Database/cluster compromise | Workload identity, RBAC, Secret scope, audit |
| T-08 | Pod egresses to unapproved endpoint | Exfiltration/C2 | Data leakage | NetworkPolicy/CNI, egress telemetry |
| T-09 | Node/CRI compromised | Elevation/availability | Multiple workloads affected | Node hardening, patching, EDR, reimage plan |
| T-10 | Audit/evidence deleted or altered | Repudiation/tampering | Loss of investigation capability | Append-only storage, signed manifests, access audit |

### 4.5. Risk Register

Score likelihood and impact on an internal 1–5 scale; score = likelihood × impact is solely a relative prioritization and does not replace the organization's risk assessment.

| Risk ID | Threat | Likelihood | Impact | Score | Treatment/owner |
| --- | --- | ---: | ---: | ---: | --- |
| R-01 | CI credential compromise | 3 | 5 | 15 | Prevent + detect / build owner |
| R-02 | Untrusted image deployed | 3 | 5 | 15 | Signature/digest admission / registry owner |
| R-03 | Excessive Pod privilege | 3 | 5 | 15 | Restricted policy / platform owner |
| R-04 | Secret overexposure | 3 | 5 | 15 | Workload identity/RBAC / identity owner |
| R-05 | Uncontrolled egress | 3 | 4 | 12 | NetworkPolicy/CNI / network owner |
| R-06 | Evidence gaps/tampering | 2 | 4 | 8 | Integrity/retention / evidence owner |

### 4.6. Required Threat Modeling Outputs

Each threat must include asset, attacker capability, entry point, trust boundary, preconditions, impact, preventive control, detective control, evidence source, owner, and residual risk. If probability or impact level is unknown, record an assumption and require owner confirmation; do not fabricate risk scores just to make a dashboard look good.

## 5. Translating the Threat Model into a Control Traceability Matrix

### 5.1. Principles

Every risk must map to one or more controls with stable IDs. Each control must state the **required condition**, enforcement point, test, evidence source, owner, and PASS/FAIL/UNKNOWN criteria. Never leave a statement like "container must be secure" as a control because it cannot be verified.

### 5.2. Sample Matrix for Northstar Orders

| Risk | Control ID | Requirement | Enforcement point | Validation/evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| R-01 | SCM-001 | Protected branch, independent review, lockfiles | SCM/CI | PR approvals, commit, dependency lock | Build owner |
| R-01 | BUILD-002 | Isolated builder, secrets not in layers/logs | CI/BuildKit | Build run, secret mount config, image history review | Build owner |
| R-02 | IMG-001 | Minimal image, non-root user, immutable digest | Dockerfile/registry | Dockerfile review, image config/digest | App owner |
| R-02 | SBOM-001 | SBOM matches image digest/platform | CI | SBOM subject digest, tool/version/time | Supply-chain owner |
| R-02 | VULN-001 | Scan and risk threshold with exception handling | CI/promotion | Scanner report, DB time, ticket/waiver | Security owner |
| R-02 | SIGN-001 | Verify signature/provenance before deploy | Registry/admission | Signature verification decision | Registry/platform |
| R-03 | POD-001 | Non-root, no privileged, drop ALL | Admission/runtime | Pod spec, admission decision, process status | Platform owner |
| R-03 | POD-002 | RuntimeDefault seccomp, no escalation | Admission/runtime | Effective profile/status, NNP evidence | Platform owner |
| R-03 | FS-001 | Read-only rootfs, writable paths allowlist | Admission/runtime | Mountinfo + positive/negative write tests | App/platform |
| R-04 | ID-001 | ServiceAccount least privilege, token not auto-mounted unless needed | RBAC/admission | Role/RoleBinding review, API audit | Identity owner |
| R-04 | SEC-001 | Secret manager, rotation, no secret in image/Git | Secret manager/CI | Metadata/access logs/rotation record | Identity owner |
| R-05 | NET-001 | Ingress/egress allowlist, deny-by-default | CNI/gateway | NetworkPolicy, flow logs, connectivity tests | Network owner |
| R-06 | AUD-001 | Audit/decision/runtime logs retained and protected | API server/SIEM | Coverage report, integrity manifest | Evidence owner |
| R-06 | IR-001 | Incident roles, triage and recovery procedure | SOC/on-call | Tabletop report, incident record | Security/SRE |

### 5.3. Test Oracle

A test oracle must be written **before running**:

| Test | Expected positive | Expected negative | Evidence |
| --- | --- | --- | --- |
| Build | Build from approved commit succeeds | Build from unreviewed branch does not promote | CI run/approval |
| Image | Final image runs with non-root UID | Unsigned image rejected by admission | Image config/signature/decision |
| SBOM | SBOM attaches to correct digest | SBOM with mismatched subject digest rejected | SBOM metadata |
| Vulnerability | Findings below threshold/remediated | Finding exceeding threshold without waiver fails gate | Scanner report/DB time |
| Pod security | Hardened Pod admitted | Privileged/Unconfined Pod rejected | Admission request/decision |
| Filesystem | Writable temp volume works | Rootfs write outside allowlist denied | Mountinfo/errno |
| Network | API gateway/database paths permitted | Egress to unapproved destination denied | CNI/flow logs |
| Evidence | Manifest hash/signature verifies | Modifying bytes fails integrity check | Hash/verification output |

### 5.4. Result States

- **PASS:** test ran within the exact scope and actual result matches expected; evidence has source, timestamp, and identity.
- **FAIL:** mandatory control does not operate or artifact/resource violates policy.
- **UNKNOWN:** not run, insufficient permissions, unsupported platform, missing logs, invalid input, or root cause cannot be verified.
- **NOT APPLICABLE:** has an approved rationale for that scope; not used to hide coverage gaps.

Never fold UNKNOWN into PASS. A passing CI test does not replace runtime evidence; an admission deny does not prove the kernel enforced it; a scan does not prove the image is signed.

## 6. Designing a Secure Source and Build Pipeline

### 6.1. Source Governance

- Enable protected branches, required reviews, and CODEOWNERS for Dockerfile, workflows, policies, and dependency manifests.
- Lock dependencies using lockfiles/checksums; review update bots and package provenance.
- CI only builds merged/approved commits; do not let PRs from forks access signing credentials.
- Separate test, build, sign, and promote jobs; each job receives only required permissions.
- Use short-lived workload identity/OIDC if supported by the platform; avoid long-lived registry tokens in runners.
- Record commit SHA, CI run ID, builder identity, tool versions, and build parameters.
- Do not rely on a mutable branch/tag as the sole source of a release.

### 6.2. Build Context and `.dockerignore`

Example `.dockerignore` contents:

~~~text
.git
.github
.env
.env.*
*.pem
*.key
*.p12
*.pfx
id_rsa
id_ed25519
secrets/
credentials/
coverage/
tmp/
dist/
node_modules/
~~~

The list must be tailored to the project; avoid accidentally excluding lockfiles or build metadata. `.dockerignore` reduces the chance of sending sensitive files into the build context, but does not replace a secrets manager, secret scanning, or review. If a credential was committed, removing it from the context does not revoke the old credential; it must be revoked/rotated.

### 6.3. Illustrative Multi-Stage Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1.7
# Replace every digest placeholder with an approved immutable digest.
FROM --platform=$BUILDPLATFORM golang:1.23@sha256:<APPROVED_BUILDER_DIGEST> AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" \
    -o /out/orders-api ./cmd/orders-api

FROM gcr.io/distroless/static-debian12:nonroot@sha256:<APPROVED_RUNTIME_DIGEST>
COPY --from=build --chown=nonroot:nonroot /out/orders-api /orders-api
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/orders-api"]
~~~

This is a **template requiring adaptation**, not a runnable Dockerfile until digests are replaced and project/build targets are confirmed. If private dependencies require authentication, use a BuildKit secret mount in the build stage, for example `RUN --mount=type=secret,id=netrc,target=/root/.netrc,required=true go mod download`; secret mounts are not copied into the image. Do not use `ARG TOKEN`, `ENV PASSWORD=...`, or `COPY .netrc` to pass credentials. `COPY --from` only brings the required binary into the final stage; do not bring compilers, package managers, or build caches into the runtime image.

### 6.4. Dockerfile Review

- Base images are digest-pinned and pulled from trusted sources.
- Builder and runtime stages are separated; the final image contains only runtime dependencies.
- Process runs as non-root; filesystem permissions match UID/GID.
- No shells/packages/tools installed unless required at runtime.
- Contains no credentials, `.env`, SSH keys, kubeconfig, or build caches.
- Entrypoint uses exec form so the process receives signals properly.
- Uses an unprivileged port such as 8080 if allowed by the application.
- Does not declare broad writable volumes or host mounts.
- Build args do not contain secrets; build secrets exist only in authorized build steps.
- Build metadata/provenance links source commit, builder, dependencies, and image digest.

### 6.5. CI Pipeline Stages

~~~mermaid
flowchart TD
  A["PR + protected branch"] --> B["Lint / unit / dependency tests"]
  B --> C["Secret scan + SAST + dependency review"]
  C --> D["Build isolated multi-stage image"]
  D --> E["Generate SBOM + provenance"]
  E --> F["Vulnerability scan + policy gate"]
  F --> G["Sign immutable image digest + attest"]
  G --> H["Push/promote trusted registry"]
  H --> I["Admission and deployment verification"]
  I --> J["Runtime smoke tests + evidence package"]
~~~

### 6.6. CI Identity Separation

The build job may push images to a staging repository; the signer only signs the digest after gates PASS; the promotion identity only copies/promotes signed digests; the deploy identity only updates workloads. Never allow a single token to push, sign, delete, modify policy, and deploy across the entire cluster. Audit every identity/action and set expiry/rotation for remaining credentials.

## 7. SBOM, Vulnerability Assessment, and Risk Decisions

### 7.1. SBOM Is an Inventory, Not a Safety Verdict

An SBOM lists packages/components and relationships in a format such as SPDX or CycloneDX. The dossier must bind the SBOM to the **subject image digest**, generation timestamp, builder/tool/version, target OS/architecture, and output hash. An SBOM alone does not prove an image has no malware/CVEs, that the build is trustworthy, or that runtime is uncompromised.

### 7.2. Illustrative SBOM Generation Commands

Example with version-pinned Syft in CI:

~~~sh
syft registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST> \
  -o cyclonedx-json=sbom.cdx.json
sha256sum sbom.cdx.json
~~~

This is a sample command; replace the registry/digest with an approved sandbox artifact. Inspect SBOM metadata to confirm the subject matches the exact image digest and format version. If the tool only scans a local image ID, explicitly record the source identity; never assign an unverified registry digest.

### 7.3. Vulnerability Scan and Policy Gate

Example with Trivy:

~~~sh
trivy --version
trivy image --scanners vuln --severity HIGH,CRITICAL \
  --format json --output trivy-report.json \
  registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>
~~~

The gate can use `--exit-code 1` per a tested policy to fail when findings exist at the selected severities. Store Trivy version, DB update time, config, ignored findings/VEX, target digest, and report hash. Severity is not the only risk factor: exposure, reachable code, exploit availability, compensating controls, asset criticality, and fix availability all matter.

### 7.4. Vulnerability Decisions

| Situation | Recommended Decision | Required Evidence |
| --- | --- | --- |
| Critical, known exploited, reachable | Block release or emergency remediation | CVE/advisory, affected component, exploitability, owner |
| High, fixed version available | Upgrade/rebuild before promotion per SLA | Scanner report, dependency diff, retest |
| High but not affected per vendor advisory | Possible exception/VEX if proven | Vendor evidence, VEX, reviewer/expiry |
| No fix available | Time-bound risk acceptance and mitigation | Exposure analysis, compensating controls, approver |
| Scanner does not support OS/arch | UNKNOWN, not zero vulnerabilities | Coverage report, platform owner |
| Finding in base image | Update trusted base and rebuild | Base digest diff, new scan/SBOM |

Do not ignore findings by broadly suppressing by package name. Suppressions must specify CVE, component version, image digest, rationale, supporting source, approver, and expiry.

### 7.5. Regenerating Artifacts After Remediation

When changing dependencies/base images, produce a new image digest, new SBOM, new scan report, and new provenance. Never attach an old report to a new digest or reuse the signature of an old artifact. Tags may point to the new digest; evidence must record both old and new immutable digests.

### 7.6. SBOM and Evidence Mapping

~~~text
Image repository: registry.example.invalid/northstar/orders-api
Image index digest: sha256:<INDEX_DIGEST>
Selected platform: linux/amd64
Child image digest: sha256:<CHILD_DIGEST>
SBOM format/version: CycloneDX <VERSION>
SBOM subject: sha256:<CHILD_DIGEST>
SBOM tool: Syft <VERSION>
Scanner: Trivy <VERSION>
Vulnerability DB updated at UTC: <TIMESTAMP>
Policy release: vuln-policy-v3.1.0
Decision: PASS / FAIL / UNKNOWN / APPROVED_EXCEPTION
Evidence refs: <SBOM_ID>, <SCAN_ID>, <BUILD_ID>
~~~

## 8. Image Signing, Provenance, and Registry Protection

### 8.1. Artifact Trust Chain

1. CI creates an image from a reviewed source commit.
2. Builder generates provenance recording source, builder identity, dependencies, and build parameters.
3. SBOM/scan are bound to the exact image digest/platform.
4. Signer uses identity/KMS-backed key per trust policy to sign the digest.
5. Registry stores artifact/signature/attestation and audits push/pull/delete.
6. Admission verifies signature/provenance and policy claims before allowing.
7. Runtime evidence reconciles `imageID` with the approved digest.

### 8.2. Illustrative Cosign Commands

The examples below use only a sandbox registry/image. Syntax and attestation types must be verified against the organization's Cosign/Sigstore version:

~~~sh
# Sign the exact immutable digest; KMS URI is a reference, not key material.
cosign sign --key <KMS_KEY_URI> \
  registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>

# Verify signature with managed public key/trust configuration.
cosign verify --key cosign.pub \
  registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>

# Attest SBOM subject to the exact image digest.
cosign attest --key <KMS_KEY_URI> --type cyclonedx \
  --predicate sbom.cdx.json \
  registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>
~~~

Do not generate/place private keys inside repositories or images. `cosign.pub` is public verification material; in keyless signing, trust policy defines issuer/identity/fulcio/rekor claims per environment. `cosign verify` is meaningful only when trust root/identity constraints are checked and output binds to the exact subject digest.

### 8.3. Registry Policy

- Push only for required CI identities/release jobs; pull only for workload/node identities.
- Separate push, delete, retention administration, and signing permissions.
- Enable immutable tags if supported by the registry; deploy by digest even when tags are immutable.
- Audit push/pull/delete, auth failures, repository permission changes, and token usage.
- Disallow public anonymous pull for private images.
- Scan images by digest, check OS/arch children and base image updates.
- Protect signing keys/KMS policies, rotate per key lifecycle, and verify the verification path.
- Retention/garbage collection must not delete artifacts needed for investigation/legal hold.
- Quarantine/deny promotion when signature/provenance is invalid or scan coverage is UNKNOWN.

### 8.4. Image Identity: Tag, Index Digest, and Child Digest

A multi-platform image typically has an OCI index pointing to child manifests by OS/architecture. Deployment pinning of the index digest makes the reference immutable, but the runtime selects the child manifest matching the node. SBOM/scan/attestation must state exact subject/coverage; Pod `imageID` may show a runtime-specific digest. If `imageID` cannot be mapped to an approved child digest, record UNKNOWN and require registry/platform evidence.

### 8.5. Negative Tests

- Image digest without a valid signature → admission deny.
- Signature with signer identity outside allowlist → deny.
- Provenance subject digest does not match deployed digest → deny.
- SBOM/scan not bound to exact subject or platform unscanned → UNKNOWN/deny per release policy.
- Registry push from unauthorized identity → audit alert and review.
- Mutable tag swaps digest between approval and deployment → mismatch detected.

## 9. Kubernetes Workload: Identity, Privileges, and Filesystem

### 9.1. Pod Security Baseline

The manifest below is a **design template**. Replace image digest with an approved digest, and adjust app port, health endpoints, resource sizing, namespace labels, and volume permissions to match the cluster. Do not apply from this lesson to production.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-prod
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      os:
        name: linux
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        fsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
            sizeLimit: 32Mi
~~~

The template above does not automatically configure Secret manager integration, RBAC, NetworkPolicy, or admission. `runAsUser: 65532` must be compatible with the image's user/filesystem. `emptyDir` is an intentional writable mount; read-only rootfs does not make this volume read-only. Do not add capabilities without a documented requirement/owner.

### 9.2. Pod Security Standards and Custom Admission

A namespace can enforce PSS Restricted appropriate for the Kubernetes version, but upstream PSS does not enforce `readOnlyRootFilesystem: true` by default. If the organization requires RO rootfs, separate policy-as-code is needed. Check Pod-level seccomp inheritance and container-level overrides; policies must evaluate app/init/sidecar/ephemeral containers. Never conclude solely from the main container.

### 9.3. ServiceAccount and RBAC Least Privilege

If the workload does not need to call the Kubernetes API, `automountServiceAccountToken: false` reduces default mounted tokens. If API access is required, grant only actually needed verbs/resources/namespaces, and consider projected short-lived tokens with appropriate audiences. Never assign `cluster-admin` to work around permission errors. Review both RoleBinding/ClusterRoleBinding and CI/deployer identities.

### 9.4. Secret Management

- Do not place Secret values in Dockerfiles, `ARG`, `ENV`, source code, build logs, SBOMs, or evidence packages.
- Fetch credentials via secret manager/workload identity or a platform-approved mechanism.
- Scope secrets per workload/environment; rotate/revoke and audit access.
- Do not mount the entire secret store into every container; expose only needed keys/paths.
- If using Kubernetes Secrets, protect etcd encryption/RBAC/audit per platform policy; base64 is not encryption.
- Do not use real Secret values in labs; use placeholder metadata only.

### 9.5. NetworkPolicy

By default, allow only ingress from the gateway and egress to approved DNS/database. The example below is a **template requiring label/port/CNI adaptation**, and does not guarantee enforcement if the CNI does not support NetworkPolicy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-default-deny
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
    - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-required
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: api-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data-services
          podSelector:
            matchLabels:
              app.kubernetes.io/name: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

Kubernetes NetworkPolicy rules are additive across policies selecting the same Pod; check selectors, DNS topology, service routing, egress gateways, node-local services, and CNI. If the database runs outside the cluster, use an IPBlock/CIDR approved by the network owner or an egress gateway policy; do not guess CIDRs. Policies do not replace application-level TLS/authentication.

### 9.6. Admission Policy Checks

Admission must verify at minimum:

- Image reference pins digest; registry/namespace is allowed.
- Signature and provenance subject/trusted identity match the digest.
- SBOM/scan attestation exists and meets policy coverage/threshold.
- Linux Pod is non-privileged, non-root, seccomp is not Unconfined, drops ALL, no-new-privileges.
- Root filesystem RO per custom policy if required by the organization.
- ServiceAccount/automount/RBAC, host namespaces, hostPath, and volume mounts are valid.
- Exceptions have ID, scope, approver, and expiry.

PSS Restricted supports several Linux security controls but does not check all items above and does not enforce RO rootfs automatically. Admission deny/warn/audit must record decision ID, rule ID, engine revision, and reason; timeouts/fail-open must be distinguished from allow.

## 10. Post-Deploy End-to-End Verification

### 10.1. Three Layers of Evidence

1. **Declared:** manifest, image reference, policy labels, CI release record.
2. **Effective:** Pod UID/containerID/node/imageID, process UID, seccomp/capability state, mountinfo, NetworkPolicy/CNI, and admission engine revision.
3. **Behavioral:** app health, allowed gateway/database paths, denied unauthorized egress, denied rootfs writes, and approved writable temp path.

A valid YAML does not prove kernel enforcement; a `Seccomp: 2` does not prove a specific profile/rules; a write failure does not by itself prove RO rootfs without a same-UID/path positive control.

### 10.2. Read-Only Pod Observation Commands

~~~sh
kubectl config current-context
kubectl -n orders-prod get pods -o wide
kubectl -n orders-prod get pod <POD_NAME> -o jsonpath='{.metadata.uid}{"\n"}{.spec.serviceAccountName}{"\n"}{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\n"}{end}'
kubectl -n orders-prod describe pod <POD_NAME>
kubectl -n orders-prod logs <POD_NAME> --all-containers --since=15m
~~~

Run only in the assigned lab cluster. Do not read env values, Secret objects, service-account tokens, or unnecessary full annotations. Redact sensitive resource names/metadata before sharing evidence.

### 10.3. Runtime Status (Sandbox Only)

If the instructor provides a test image containing `sh`/`grep` and the lab Pod allows exec, read only non-sensitive process status fields:

~~~sh
kubectl -n container-security-lab exec <LAB_POD> -c probe -- \
  sh -c 'grep -E "^(Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

Never exec into production or Pods holding credentials. If a distroless image lacks a shell, use approved runtime telemetry/CRI evidence; never install debug tools into production images.

### 10.4. Filesystem Tests

In a disposable sandbox Pod, design:

- Same-UID positive control with RW rootfs: writing to an allowed path (e.g., `/tmp`) succeeds.
- RO rootfs with no mount at that path: same UID/image write fails with matching mount evidence.
- RO rootfs + approved emptyDir/tmpfs: writes succeed at `/work` or `/tmp` mount.
- Other paths outside allowlist are not writable; no hostPath used.

Distinguish `EROFS` from `EACCES`/`EPERM`; collect mountinfo and permissions. Do not treat `touch /etc/x` failing under non-root as proof of a read-only rootfs.

### 10.5. Network Tests

In a sandbox with instructor-provided test endpoints:

- Gateway → app port permitted.
- App → database endpoint/port permitted.
- App → a test endpoint outside the allowlist denied.
- DNS operates per cluster architecture.

Do not scan networks, do not test external addresses, and do not use production endpoints. If CNI does not enforce NetworkPolicy, record UNKNOWN and state the alternative network enforcement point.

## 11. Workload Identity, RBAC, and Secrets

### 11.1. Start from Real API Needs

If `orders-api` only accesses the database and secret manager, it may not need to call the Kubernetes API. In that case:

- Set `automountServiceAccountToken: false`.
- Do not create a Role/RoleBinding just to "fill out the dossier".
- Use a platform-provisioned workload identity with specific audience, subject, and namespace scope if the secret manager requires workload authentication.
- Do not share one identity across all namespaces/services.

If the application needs to read a ConfigMap via the Kubernetes API, grant `get` only for the exact resource/name if the authorization mechanism supports `resourceNames`; do not grant `list`/`watch` or Secret read permissions unless needed.

### 11.2. Narrow RBAC Example (Only When App Truly Needs ConfigMap API)

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders-prod
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-config-reader
  namespace: orders-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-config-reader
  namespace: orders-prod
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: orders-prod
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-api-config-reader
~~~

This is an example for an application needing API access, not a recommendation to enable token automount. If using a token, configure a projected short-lived token and specific mount/refresh mechanisms; the `automountServiceAccountToken: false` field does not automatically create a separate token for the application. Review authorization via policy and audit; do not include tokens in reports.

### 11.3. Secret Lifecycle

| Stage | Question | Evidence |
| --- | --- | --- |
| Provision | Who creates the credential, from which source of truth? | Secret manager metadata, owner |
| Access | Which workload identity can read it? | IAM binding/access event |
| Delivery | Where is the credential mounted/injected? | Pod/CSI config, mount metadata |
| Use | Which credentials does the app actually need? | App config inventory, DB audit metadata |
| Rotation | When is it rotated/revoked? | Rotation event, version ID, consumer rollout |
| Incident | When exposure is suspected, who revokes and checks downstream? | Incident timeline, revoke confirmation |
| Disposal | How are old credentials and evidence disposed of? | Retention/disposition record |

Do not record Secret payloads, tokens, or private keys in the dossier. Store reference/version ID, scope, owner, and access metadata. If a Secret appeared in Git/image/logs, treat it as exposed: revoke/rotate at the source of truth and check downstream use; deleting the commit/file does not revoke the credential.

### 11.4. Secret Volumes and Filesystem

If using a CSI Secret Store or projected volume, restrict which containers can mount it, which paths, read-only semantics, and file permissions. RO rootfs does not stop a process from reading mounted secrets if the UID has permission. Do not mount the entire secret store for sidecars that do not need it; do not share writable volumes with containers of different trust levels.

### 11.5. Minimum Evidence

Store workload identity subject/audience, IAM policy revision, Secret reference/version (no value), access event ID, timestamp, rotation record, and consumer scope. Reconcile against Pod UID/containerID and deployment revision. If access logs are missing, record UNKNOWN; never claim "nobody read it".

## 12. Runtime Monitoring and Incident Response

### 12.1. Signals to Monitor

| Layer | Signals | Correlation keys |
| --- | --- | --- |
| Process | Unusual shell/debug tools, child process outside baseline | Pod UID, containerID, parent PID, image digest |
| Filesystem | Writes to paths outside allowlist, new executables | Container ID, mount, file path/hash, UID |
| Network | DNS/egress to new destination, byte spike | Pod UID, node, destination, flow ID |
| Kubernetes API | ServiceAccount calling verbs/resources beyond need | Principal, auditID, namespace, response |
| Registry | Unusual push/delete/manifest change | Actor, repository, digest, timestamp |
| Node/runtime | Runtime daemon/config change, node agent offline | Node UID, kernel/CRI version, alert ID |
| Evidence pipeline | Collector gap, hash mismatch, retention change | Source, time window, package ID |

### 12.2. Baseline and Alert Quality

The baseline must come from approved releases and real workload behavior; do not simply allowlist every currently running process because it might already include malicious activity. Alerts should include rule ID, severity, source, timestamp, Pod UID/containerID, image digest, principal, evidence reference, and playbook. False-positive tuning must have an owner/change record; do not lower severity to hide telemetry gaps.

### 12.3. Classifying Findings and Incidents

- **Configuration finding:** missing/incorrect policy without evidence of exploitation; open remediation per SLA.
- **Suspicious activity:** unverified unusual behavior; triage, preserve logs, and expand review scope.
- **Suspected compromise:** combined evidence such as unauthorized process, successful API access, anomalous egress, or out-of-pipeline digest change; activate IR per threshold.
- **Confirmed incident:** evidence confirms unauthorized access/execution/data impact or persistence.

A single CVE, policy violation, or isolated alert does not prove compromise by itself. Conversely, do not wait for the entire attack chain to materialize before escalating if there is severe host/control-plane/data risk.

### 12.4. Response Procedure

1. **Detect/activate:** identify alert, scope, severity, IC, and response owners.
2. **Triage:** correlate Pod UID/containerID/node/image digest, ServiceAccount, registry/CI identity, audit, and flow logs.
3. **Preserve:** save logs/metadata/process/runtime evidence, source/time/hash/custody before deleting/restarting if safe.
4. **Contain:** restrict traffic/egress, pause promotion/rollout, isolate workload per runbook and availability trade-offs.
5. **Eradicate:** address image/source/CI credentials/RBAC/Secrets/node persistence; do not merely restart the Pod.
6. **Recover:** redeploy from clean approved digest, verify signature/provenance/SBOM, canary, and functional/security checks.
7. **Review:** root cause, blast radius, evidence gaps, owner/deadline, and detection improvements.

### 12.5. Containment Decisions

| Scenario | Actions to Consider | Risks to Balance |
| --- | --- | --- |
| Image digest mismatches release | Pause promotion/pull per registry plan, locate all consumers | Availability, image cache, and rollback targets |
| ServiceAccount abused | Restrict RBAC/identity, revoke tokens/credentials | App dependencies and token rotation |
| Suspicious egress | Isolate egress/namespace per CNI runbook | DNS/logging/IR access may be severed |
| Node compromise | Drain/replace/reimage per platform incident plan | Multiple workloads impacted, volatile evidence |
| Evidence collector gap | Preserve raw sources, restore collector, and document gap | Do not distort timeline, do not claim full coverage |

The actions above are decisions of the IC/platform owner in a real incident; labs perform tabletop or sandbox exercises only. Do not delete Pods/images/registry layers before preserving evidence and obtaining approval.

## 13. Policy Governance and Evidence Chain

### 13.1. Versioned Policies

Each control needs an ID, owner, scope, requirement, enforcement point, test oracle, policy source commit, release ID, bundle digest, approver, effective-from/effective-to, and rollback target. Distinguish:

- Git commit: source snapshot.
- Policy release/version: release label per organizational convention.
- Bundle digest: byte-content identifier.
- Engine revision: version actually loaded by admission/controller.
- Kubernetes `resourceVersion`: object concurrency token, not a policy release.
- Image digest: image/index/child identifier, not a policy version.

A merged PR does not prove the cluster applied the policy. Deployment/engine status and decision records for actual requests are required.

### 13.2. Admission Decisions and Kubernetes Audit

Kubernetes audit policy selects which API events/stages/levels are recorded; admission policy evaluates requests and allows/denies/warns. The two sources complement each other but are not interchangeable:

- Admission record: request/decision/rule/engine revision if provided by the engine.
- API audit event: principal, verb, resource, namespace, response status, and auditID per audit policy.
- Controller/deployment record: rolled-out policy bundle/engine version.
- Runtime telemetry: Pod UID/containerID/node/imageID, processes, mounts, and network.

Do not conclude a request was allowed by policy from HTTP 200 alone; admission may not have matched, the webhook may have timed out/failed-open, or a different engine version may have processed it.

### 13.3. Time-Bound Exceptions

Each exception requires an ID, control ID, exact workload/container/image digest scope, reason, risk owner, approver, compensating controls, approved-at, expiry, and review date. Expired exceptions must be excluded from matching or renewed through review; do not open broad namespace whitelists. Decision logs must record the exception ID when applied.

### 13.4. Evidence Package

An evidence package should include:

1. Control catalog and threat model revision.
2. PR/commit approvals, build provenance, and release manifest.
3. Image digest, SBOM, scanner report/DB timestamp, signature/attestation verification.
4. Registry access events and image promotion history.
5. Kubernetes manifests, namespace PSA labels/version, admission config/revision/decisions.
6. RBAC/ServiceAccount/Secret metadata/NetworkPolicy evidence (without secret values).
7. Pod UID/containerID/node/imageID, runtime status, mountinfo, and test results.
8. Runtime alerts, triage/incident record, containment/recovery validation.
9. Exception/risk acceptance records and residual risks.
10. Evidence manifest, hashes/signatures, collector identity, UTC timestamps, retention/access controls.

### 13.5. Integrity and Chain of Custody

Hashes verify that bytes have not changed since hashing; they do not prove the original source was authentic. Store the original, source query/method, collector identity, collection time, event time, SHA-256, storage reference, and access/transfer history. Redacted copies have separate evidence IDs/hashes and references to the original; never edit the original file to mask data.

### 13.6. Sample Evidence Manifest

~~~yaml
packageId: NORTHSTAR-SECURITY-DOSSIER-001
scope:
  service: orders-api
  environment: sandbox
  periodUtc: "2026-12-01T00:00:00Z/2026-12-02T00:00:00Z"
controls:
  - SCM-001
  - IMG-001
  - SBOM-001
  - SIGN-001
  - POD-001
  - FS-001
  - NET-001
  - AUD-001
artifacts:
  - evidenceId: EV-BUILD-001
    type: build-provenance
    source: ci-run
    sha256: "<FULL_SHA256>"
    collectedAtUtc: "<TIMESTAMP>"
  - evidenceId: EV-SBOM-001
    type: cyclonedx-sbom
    subjectDigest: "sha256:<IMAGE_DIGEST>"
    sha256: "<FULL_SHA256>"
    collectedAtUtc: "<TIMESTAMP>"
  - evidenceId: EV-ADMISSION-001
    type: admission-decision
    policyRelease: "<POLICY_RELEASE>"
    requestId: "<REQUEST_ID>"
    sha256: "<FULL_SHA256>"
    collectedAtUtc: "<TIMESTAMP>"
gaps:
  - source: runtime-arm64
    status: UNKNOWN
    owner: platform-security
    due: "<DATE>"
retention:
  class: approved-security-evidence
  storeRef: "<RESTRICTED_STORE_REFERENCE>"
  accessGroup: security-auditors
~~~

This is an educational schema, not a vendor-mandated format. Digest/timestamp/store placeholders are not real values. Real manifests must be validated, signed if required by policy, access-protected, and maintain references to raw sources.

### 13.7. Conclusion Rules

- **PASS:** mandatory test ran within scope, expected/actual match, evidence is trustworthy and intact.
- **FAIL:** mandatory control violated or artifact/resource fails policy.
- **UNKNOWN:** not run, unsupported platform, log gap, missing identity/digest, or decision cannot be verified.
- **NOT APPLICABLE:** has clear rationale/approval and scope; does not replace recording a coverage gap.

Never turn UNKNOWN into PASS. Do not write generic "compliant" if only one Pod/architecture was checked; you must state workload, image digest, cluster/node pool, time window, and uncovered portions.

## 14. Integrated Exercise Plan

The capstone is divided into sequential labs. Learners can use offline fixtures if a sandbox is unavailable; runtime labs run only in authorized environments.

| Lab | Topic | Inputs | Outputs/evidence |
| --- | --- | --- | --- |
| A | Threat model | Northstar Orders scenario | Asset map, trust boundaries, STRIDE, risk register |
| B | Control mapping | Risk register | Control traceability matrix, test oracle |
| C | Secure build | Source/lockfiles/Dockerfile | Build record, image digest, review checklist |
| D | SBOM/scan/sign | Approved image fixture | SBOM, scan report, signature/provenance verification |
| E | Kubernetes policy | Hardened Pod/Deployment | Manifest, RBAC, NetworkPolicy, admission results |
| F | Runtime validation | Disposable Pod | UID/caps/seccomp/mount/network/health evidence |
| G | Incident tabletop | Synthetic alert/audit data | Timeline, severity, containment, recovery decisions |
| H | Audit dossier | All evidence IDs | Evidence manifest, final report, sign-off/UNKNOWN gaps |

### 14.1. Suggested Duration

A team might spend 1–2 hours on threat model/control mapping, 2–3 hours on build and supply chain, 2 hours on Kubernetes/runtime, 1 hour on incident tabletop, and 1 hour on the evidence dossier. Duration depends on tooling and is not an SLA or production completion requirement.

### 14.2. Team Rules

Divide roles; each lab has an author, reviewer, and evidence owner. Record tool/version/context, avoiding shared admin accounts. Use test data only. When a lab is blocked by missing permissions/tools/features, document the reason and switch to the offline/static path; never escalate your own privileges.

## 15. Lab A — Threat Model for Northstar Orders

### 15.1. Tasks

In teams of 2–4, produce:

1. Asset inventory from at least A-01 to A-10, adding specific assets if applicable.
2. Trust boundaries / source-to-runtime data flow diagram.
3. At least eight abuse cases; each case includes threat actor, precondition, entry point, and impact.
4. Risk scores using the class likelihood/impact scale; explain assumptions.
5. Preventive/detective controls, evidence source, owner, and residual risk.
6. Three unknown questions requiring answers from product/platform/security owners before release.

### 15.2. Fictional Dataset

- CI workflow has staging image push rights; signing identity is separate.
- App only needs database and secret manager connections, not the Kubernetes API.
- Registry has immutable digests and audit logs, but child digest mapping has not been verified yet.
- Cluster runs Linux amd64; there is an arm64 node pool without runtime conformance evidence.
- Admission policy requires non-root/drop ALL/RuntimeDefault; the custom rootfs rule is currently in audit mode.
- NetworkPolicy CNI support was confirmed by the platform owner, but DNS labels need verification in the cluster.
- The audit collector had a 10-minute log gap last week.

### 15.3. Expected Result

The threat model must identify CI credentials, signing identity, registry digest, workload identity, Secrets, node kernel, and evidence store as assets/trust boundaries. The risk list must cover artifact substitution, excessive privilege, Secret overexposure, uncontrolled egress, and audit gaps. Do not mark the arm64 pool or 10-minute log window as PASS; record UNKNOWN with an owner.

### 15.4. Evidence

`EV-TM-001`: threat model revision, reviewer, assumptions, risk register, diagram source, and timestamp. If risk scores are used, store the internal rubric and rationale.

### 15.5. PASS Criteria

No critical asset lacks an owner; every threat has control/detection/evidence mapping; trust boundaries and UNKNOWN gaps are stated; assumptions are not used to hide missing data.

## 16. Lab B — Control Traceability and Test Oracle

### 16.1. Tasks

Select at least eight controls from the matrix in Section 5, map them to risk IDs, and write test cases before running them. Each case must include:

- Preconditions and scope.
- Input/resource identity.
- Expected allow/deny/result.
- Actual result field (left blank before execution).
- Evidence source/ID/collector/time.
- PASS/FAIL/UNKNOWN logic.
- Owner and remediation path.

### 16.2. Expected Result

An image signature test must verify both digest and signer identity; a Pod privilege test must check all containers/init/sidecar; filesystem tests must have a same-UID positive control; network tests must have allowed and denied paths; audit tests must verify completeness/time windows. Never use a scanner report as signature evidence or an admission record as kernel runtime proof.

### 16.3. Evidence

`EV-CTRL-001`: control matrix, test oracle, reviewer, and version. Each test has an ID linked to a control ID; do not put all results into a single "Security passed" cell.

### 16.4. PASS Criteria

An independent reviewer can read the test oracle and know in advance the expected result, scope, and what evidence suffices for a conclusion.

## 17. Lab C — Secure Build and Provenance

### 17.1. Objective

Create a sandbox image from reviewed source, verify build context/Dockerfile, and record provenance. The lab builds/pushes to a sandbox registry only if the instructor has granted access. Do not use production tokens, do not build untrusted source, and do not pass secrets in build args.

### 17.2. Tasks

1. Record source repository/ref/commit SHA, PR approval, and lockfile hashes.
2. Review `.dockerignore`, base image source/digest, build/runtime stages, and `USER`.
3. Confirm the build runner is ephemeral/isolated and its identity has only required permissions.
4. If private dependencies require authentication, use a BuildKit secret mount; check that build logs/layers contain no secret values.
5. Build multi-platform only for required architectures with compatible toolchains.
6. Record final image digest, build tool versions, build parameters, builder identity, and provenance reference.

### 17.3. Sample Commands

~~~sh
# Sandbox only; registry/namespace and builder provided by instructor.
docker buildx version
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=max \
  --sbom=true \
  --tag <SANDBOX_REGISTRY>/northstar/orders-api:<LAB_TAG> \
  --push .
~~~

Do not run if placeholders are unreplaced, context is wrong, or registry is unprovisioned. If retaining attestations in the registry is needed, verify Buildx/registry version behavior; do not assume every `--load` path retains attestations the same way `--push` does. After building, resolve the digest using approved registry tooling and save output/provenance. Do not use a mutable tag as the sole identity.

### 17.4. Inspecting Image Metadata

~~~sh
docker image inspect <APPROVED_LOCAL_IMAGE_ID> \
  --format '{{.Id}} {{.Os}} {{.Architecture}} {{json .Config.User}}'
~~~

Local `inspect` commands do not prove registry index/child digests or signatures. Compare the final image config user against the expected non-root user; if a distroless image lacks a shell, do not add a shell just for testing.

### 17.5. Expected Result

- Build originates from a reviewed commit and lockfiles.
- Final image is smaller than the builder stage, runtime user is non-root.
- No `.env`, tokens, private keys, or build credentials in image history/layers/logs.
- Provenance records source, builder, build parameters, and subject digest.
- Build fails if secret scan/policy gate fails.

### 17.6. Evidence

`EV-BUILD-001`: PR/commit approvals, CI run ID, runner identity, Dockerfile review, Buildx version, redacted build log, final digest, provenance reference/hash, and test status.

### 17.7. PASS Criteria

A reviewer can trace source commit → builder → final digest → provenance. If the registry digest or provenance has not been retrieved, artifact identity is UNKNOWN even if the build command exited 0.

## 18. Lab D — SBOM, Scan, Sign, and Registry Verification

### 18.1. Objective

Generate and verify inventory/vulnerability evidence on the **exact image digest** built in Lab C. Verify signatures/attestations and registry permissions with approved tools. If no sandbox registry or signing identity is available, use offline fixtures and record NOT EXECUTED for the registry portion.

### 18.2. Tasks

1. Generate a CycloneDX or SPDX SBOM.
2. Verify the SBOM subject is the final image digest/selected platform.
3. Run vulnerability scanning; save scanner version, database update time, config, and raw report.
4. Apply threshold/risk policy; every waiver includes CVE/component/digest/owner/expiry.
5. Sign the image digest using an approved signing identity/KMS or keyless trust identity.
6. Verify the signature against trusted issuer/subject/key; check attestation subject and predicate.
7. Record registry push/pull audit events, role separation, and immutable digest.

### 18.3. Sample Commands

~~~sh
syft <SANDBOX_REGISTRY>/northstar/orders-api@sha256:<IMAGE_DIGEST> \
  -o cyclonedx-json=sbom.cdx.json

trivy image --scanners vuln --severity HIGH,CRITICAL \
  --format json --output trivy-report.json \
  <SANDBOX_REGISTRY>/northstar/orders-api@sha256:<IMAGE_DIGEST>

cosign sign --key <KMS_KEY_URI> \
  <SANDBOX_REGISTRY>/northstar/orders-api@sha256:<IMAGE_DIGEST>

cosign verify --key cosign.pub \
  <SANDBOX_REGISTRY>/northstar/orders-api@sha256:<IMAGE_DIGEST>
~~~

The commands above are illustrative; replace placeholders and check tool versions, trust policy, and registry integration before running. Never export private keys. Store the scanner DB timestamp independently from the scan execution time. If the scanner does not support the selected architecture, the verdict is UNKNOWN rather than "zero CVEs".

### 18.4. Decision Exercise

Suppose the scanner report contains:

| Finding | Component | Severity | Fix | Evidence |
| --- | --- | --- | --- | --- |
| CVE-A | base-library 1.2 | Critical | 1.4 | Reachable in app path |
| CVE-B | test-tool 0.9 | High | 1.0 | Tool not in final image |
| CVE-C | runtime-lib 2.1 | High | None | Vendor advisory shows platform not affected |
| Coverage | arm64 child | UNKNOWN | N/A | Scanner not yet supported |

Expected decisions:

- CVE-A: block release/rebuild before promotion, barring emergency risk acceptance by separate authority.
- CVE-B: verify whether the package actually belongs to the final image; do not suppress if the SBOM shows a runtime package.
- CVE-C: exception/VEX only with vendor evidence, exact digest/platform scope, approver, and expiry.
- arm64: UNKNOWN, requires scanner/platform owner follow-up; do not fold into PASS.

### 18.5. Negative Verification Cases

- Change digest in verification command → signature/attestation must not match.
- Use public key/trust identity outside allowlist → verification fails.
- SBOM subject digest differs from image → dossier rejected.
- Image tag points to a different digest after approval → mismatch detected.
- Registry push/delete from unauthorized identity → audit alert/review.

### 18.6. Evidence

`EV-SUPPLY-001`: image index/child digest mapping, SBOM hash/subject, scan report + scanner/DB version, VEX/waivers, signature verify output, provenance/attestation, registry event IDs, and timestamps.

### 18.7. PASS Criteria

All results bind to an immutable digest and exact platform; signer identity is verified by trust policy; scanner coverage is clear; findings are validly remediated/waived; unsupported platforms are marked UNKNOWN.

## 19. Lab E — Kubernetes Policy and Admission Validation

### 19.1. Objective

Reconcile the workload manifest with the control matrix; verify security fields, ServiceAccount, RBAC, NetworkPolicy, and admission decisions in the sandbox. Do not deploy unsafe Pods. Use server-side dry-run or offline fixtures if no test cluster is available.

### 19.2. Tasks

1. Check Pod-level seccomp and any container-level overrides.
2. Check non-root, `privileged=false`, `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`.
3. Check `readOnlyRootFilesystem: true` per custom policy; list all writable volume mounts.
4. Check ServiceAccount token automount, Role/RoleBinding, and cluster-level permissions.
5. Check Secret references, secret-manager identity, and access scope; do not read values.
6. Check NetworkPolicy selectors, ingress/egress, DNS, and database dependencies.
7. Check image digest/signature/provenance admission rules.
8. Save PSA labels/version, admission engine revision, operation, request ID, and result.

### 19.3. Static Review

Create a table for each container:

| Container | UID/GID | Seccomp | Capabilities | NNP | Rootfs | Writable mounts |
| --- | --- | --- | --- | --- | --- | --- |
| app | 65532 | RuntimeDefault | drop ALL | false escalation | RO | `/tmp` tmpfs/emptyDir |
| init | 65532 (verify) | inherited/explicit | drop ALL | false escalation | RO | none unless justified |
| sidecar | owner-defined non-root | explicit/inherited | drop ALL | false escalation | RO | only approved socket/tmp |

Values in the table are targets; actual manifest/Pod data is required to fill in the observed state. If there is no init/sidecar, record NOT PRESENT.

### 19.4. Admission Dry-Run (Sandbox)

~~~sh
kubectl config current-context
kubectl apply --dry-run=server -f orders-api-hardened.yaml
kubectl apply --dry-run=server -f orders-api-negative-privileged.yaml
~~~

Use only the lab namespace and manifests containing no secrets. The negative fixture intentionally contains `privileged: true` or omits required capability drops to test policy; do not actually apply it. If the namespace is only in warn/audit mode, the request may be accepted with a warning. If a webhook does not support dry-run or times out, record NOT EXECUTED/UNKNOWN; do not infer that policy PASSED.

### 19.5. Expected Result

- Hardened fixture is accepted under enforcing policy.
- Privileged/missing-control fixture is denied by an identifiable rule, or explicitly noted if policy is warn/audit only.
- Without a custom rootfs rule, do not claim PSS Restricted checked RO rootfs.
- RBAC grants no excess permissions; if the workload does not need API access, token automount is off.
- Network allowlist has positive/negative paths and CNI enforcement evidence.

### 19.6. Evidence

`EV-K8S-001`: manifest hashes, namespace labels, Kubernetes version, admission request/response, auditID, engine/policy revision, RBAC/NetworkPolicy review, and known limitations.

### 19.7. PASS Criteria

Policy review covers all containers and exceptions; positive/negative decisions are stored with proper sources; admission evidence is never interpreted as runtime proof.

## 20. Lab F — Runtime Validation on a Disposable Pod

### 20.1. Objective

Verify process identity, seccomp/capability state, no-new-privileges, filesystem behavior, writable paths, and app health after the Pod has been admitted. Run only on a Linux sandbox with an approved test image. If node/runtime access is unavailable, use platform-provided telemetry and document scope.

### 20.2. Preconditions

- Sandbox namespace, kube context, and image digest are confirmed.
- Disposable Pod is provided by the platform/instructor; contains no Secret values or real data.
- Test image has required utilities; production distroless images are not altered to add a shell.
- Node OS/arch/kernel/CRI and policy revision are recorded.
- Cleanup is permitted and evidence is saved.

### 20.3. Runtime Checks

| Check | Expected | Evidence |
| --- | --- | --- |
| UID/GID | Non-zero UID, matches service identity | `/proc/self/status`, `id`, Pod spec |
| Seccomp | Filter mode per baseline | `Seccomp` field + runtime/profile identity |
| Capabilities | Drop ALL; masks match policy | CapInh/Prm/Eff/Bnd/Amb |
| No-new-privileges | `NoNewPrivs: 1` | Process status |
| Rootfs | Read-only mount | Mountinfo + same-UID write test |
| Writable temp | Approved tmpfs/emptyDir writable | Mountinfo, positive test |
| Network | Required paths allowed, unapproved paths denied | CNI/flow logs, sandbox connectivity |
| App | Readiness/liveness/functional smoke test | Pod status, app logs, SLO |

### 20.4. Filesystem Positive/Negative Controls

Design three tests with the same image/UID:

1. RW rootfs control: a path on the rootfs that is writable for the UID must succeed.
2. RO rootfs, no mount at that path: the same operation must be denied.
3. RO rootfs with a dedicated writable mount: the allowed path succeeds, while the rest of rootfs remains RO.

Distinguish `EROFS` from `EACCES`/`EPERM`. Do not choose `/etc` under non-root as a positive control because DAC may block it even when rootfs is RW. Do not mount host paths.

### 20.5. Seccomp/Capability Interpretation

`Seccomp: 2` indicates the process is in filter mode; it does not reveal the profile identity or every denied syscall. `CapEff` differs from `CapBnd`; non-root does not imply all capability sets are zero. Without an approved syscall-specific test, record seccomp rule-level assurance as UNKNOWN/PARTIAL per control criteria.

### 20.6. Expected Result

Pod runs under a non-root UID, no-new-privileges is enabled, capability sets do not exceed the allowlist, seccomp matches policy, rootfs writes are denied, and approved writable paths function. Application health remains stable after hardening. If the process crashes before probes run, runtime assertions were not executed; record UNKNOWN for those assertions.

### 20.7. Evidence

`EV-RUNTIME-001`: cluster/node/runtime metadata, Pod UID/containerID, imageID/digest mapping, process status (redacted), mountinfo, write tests, network flow IDs, app health, and test timestamp.

### 20.8. Cleanup

Delete only the exact lab Pod using the provided command after saving evidence. Do not use `kubectl delete --all`, do not prune the registry, do not restart production Pods, and do not delete resources that could be evidence in an incident.

## 21. Lab G — Incident Tabletop: Image Digest Change and Runtime Anomaly

### 21.1. Scenario

A synthetic alert is generated for Northstar Orders:

~~~text
10:00:00Z CI build release R-204, approved commit C-204
10:02:00Z Registry push actor ci-orders, image index digest sha256:INDEX-A
10:03:00Z Signature verification PASS for INDEX-A
10:04:00Z Admission policy release ctr-policy-v4.2.0 loaded on cluster A
10:10:00Z Deployment revision 204 requests image by digest INDEX-A
10:11:00Z Pod UID POD-204A starts on Linux amd64 node node-17
10:14:10Z Runtime alert: unexpected shell child process in container orders-api
10:14:12Z DNS query to telemetry.example.invalid
10:14:18Z Egress bytes rise above application baseline
10:15:02Z Kubernetes audit: orders-api ServiceAccount GET secrets response=403
10:17:00Z Registry audit: actor unknown-ci pushes tag release-204 to digest INDEX-B
10:18:00Z New Pod UID POD-204B references tag release-204
10:19:00Z Signature verification for INDEX-B: FAILED
10:20:00Z Evidence collector reports 6-minute ingestion delay
~~~

Domains/IPs/IDs are synthetic; `.invalid` is not a real IOC. The log describes suspicious indicators, but does not prove all events share the same actor. `GET secrets` with 403 indicates that specific request was denied per record; it does not prove a Secret was read.

### 21.2. Team Tasks

1. Classify as event/alert/finding/suspected incident/confirmed incident.
2. Select initial severity based on impact, privilege, image integrity, data sensitivity, and uncertainty.
3. Identify IC, IR lead, platform, app, registry, identity/data, and evidence owners.
4. Correlate Pod UID/containerID/node/image digest/Deployment revision/registry actor.
5. List evidence to preserve before any restart/delete/rollout.
6. Propose controlled containment, availability trade-offs, and approver.
7. Identify which credentials need rotation/revocation based on exposure evidence.
8. Verify scope across other clusters/nodes/workloads sharing the same image/builder/credentials.
9. Build a recovery plan from a clean immutable digest and retest controls.
10. Document evidence gaps from the collector delay and do not infer that missing logs mean no activity.

### 21.3. Analysis Guidance

The sequence of shell + DNS/egress anomaly combined with image/tag/digest mismatch and signature failure establishes grounds to trigger a **suspected supply-chain/runtime incident** per policy. There is not yet proof that data was exfiltrated or Secrets were successfully read. Audit 403 is not successful access. Verify whether `POD-204B` was actually created/admitted or only existed as a request/desired state; if the Pod ran, find its actual `imageID`/child digest.

### 21.4. Containment Decisions

- Pause promotion/deployment of unverified tags/digests; preserve registry manifest/audit/signature evidence.
- Locate all Pods/clusters using `INDEX-B` or related child digests.
- Evaluate isolating egress or removing the Pod from traffic via approved runbook, preserving DNS/logging/IR access if possible.
- Pause rollout to stop the controller from creating additional replicas from a mutable tag.
- If CI/registry/signing credentials are suspected compromised, revoke/rotate via owner; check downstream sessions and actor logs.
- Do not delete images/Pods/nodes before preserving evidence and obtaining IC/platform approval.

### 21.5. Recovery

1. Select approved digest `INDEX-A` only after verifying artifact/registry integrity.
2. If `INDEX-A` is also impacted, rebuild from trusted source/base/builder and sign a new digest.
3. Re-generate SBOM/scan/provenance for the exact child digest/OS/arch.
4. Verify signer identity, admission policy revision, and RBAC/Secret state.
5. Canary on the target node pool; check health/SLO, process/network/mount telemetry.
6. Monitor IOCs/alerts and credential usage during the observation window.
7. Close the incident after root cause, blast radius, persistence, evidence gaps, and residual risks are reviewed.

### 21.6. Rubric

| Criterion | Points |
| --- | ---: |
| Justified incident/severity classification | 2 |
| Correlation and evidence preservation | 2 |
| Containment with owner/availability trade-off | 2 |
| Supply-chain/credential scope and recovery | 2 |
| Evidence gaps/closure/post-incident actions | 2 |
| **Total** | **10** |

### 21.7. Evidence

`EV-IR-001`: synthetic timeline, severity rationale, role assignments, decision log, preservation list, containment/recovery plan, missing telemetry window, and tabletop reviewer.

## 22. Lab H — Completing the Security Dossier and Audit Walkthrough

### 22.1. Objective

Assemble evidence from Labs A–G into a single dossier capable of answering an auditor's or Incident Commander's questions without relying on the operator's memory.

### 22.2. Dossier Structure

~~~text
NORTHSTAR-ORDERS-SECURITY-DOSSIER/
  00-executive-summary.md
  01-scope-and-assumptions.md
  02-threat-model/
    assets-and-dataflows.md
    stride-risk-register.csv
  03-control-matrix/
    controls.csv
    test-oracles.md
  04-build-and-supply-chain/
    source-approval-reference.txt
    build-provenance.json
    image-digest-record.txt
    sbom.cdx.json
    vulnerability-report.json
    signature-verification.txt
  05-kubernetes-and-runtime/
    workload-manifest.yaml
    admission-decisions.jsonl
    network-policy-review.md
    runtime-validation.json
  06-monitoring-and-incident/
    alert-coverage.md
    tabletop-timeline.txt
    incident-decisions.md
  07-evidence/
    evidence-manifest.yaml
    checksums.txt
    custody-log.csv
  08-exceptions-and-signoff/
    exceptions.csv
    residual-risks.md
    approvals.md
~~~

This is an illustrative layout for an authorized sandbox/evidence store; do not create this directory inside the learning module repository. Do not commit raw Secrets, kubeconfig, tokens, customer payloads, or private keys. Production dossiers require dedicated access controls and retention.

### 22.3. Audit Walkthrough Questions

The auditor asks:

1. Which threat model identified risk R-02 (untrusted image)?
2. Where is control SIGN-001 enforced and under which policy version?
3. Which image digest was built, scanned, signed, and deployed?
4. Does the SBOM subject match the selected platform/child digest?
5. Who approved the vulnerability exception and when does it expire?
6. Which admission decision allowed the selected Pod UID?
7. How does runtime evidence prove UID/capabilities/seccomp/rootfs?
8. Which writable mounts are permitted and who owns them?
9. How are ServiceAccount/Secret/network accesses scoped to least privilege?
10. What gaps did the incident tabletop reveal and who is responsible for remediation?

Every answer must cite control ID, evidence ID, source, timestamp, scope, and limitation. If a source is missing, answer UNKNOWN and state a remediation plan; never fabricate post-hoc evidence and backdate it as having existed at the time.

### 22.4. Expected Result

An independent reviewer can trace from threat/risk to control, test, artifact/workload identity, evidence, and sign-off. Hashes verify, originals have source references, redacted copies are kept separate, exceptions have scope/expiry, and coverage gaps are disclosed.

### 22.5. PASS Criteria

The dossier can reconstruct the release and policy decisions within the time window; contains no secret payloads; does not conflate PASS/UNKNOWN; every evidence ID is unique with owner/source/time/hash and custody.

## 23. Integrated Release Gate: Making the Release Decision from the Dossier

### 23.1. Gate by Layer

| Gate | Minimum Condition | When Not Met |
| --- | --- | --- |
| Source/build | Approved commit, lockfiles, protected review, builder identity | Block build/promotion |
| Image | Minimal image, non-root, digest pinned, no embedded secret | Rebuild/remediate |
| SBOM/scan | SBOM subject matches digest, clear scan coverage, findings handled | Block or time-bound exception |
| Signature/provenance | Trusted signer, valid subject, provenance policy PASS | Deny promotion/deploy |
| Registry | Least-privilege roles, immutable digest, audit events | Restrict/rotate identity |
| Kubernetes | Admission/PSA/custom policy, RBAC, secrets, NetworkPolicy | Deny/correct manifest |
| Runtime | Effective identity/seccomp/caps/mounts and smoke tests | Hold canary/release |
| Monitoring/IR | Alert routes, logs, response owners, and playbook | Do not promote if critical coverage missing |
| Evidence | Manifest, hashes, custody, scope, approvals, UNKNOWN gaps | Do not sign off |

### 23.2. Go / No-Go Rules

**GO** only when mandatory controls PASS in scope, artifact digests are consistent, exceptions are valid, workload health is stable, and evidence is stored. **NO-GO** when signature/provenance is invalid, image identity mismatches, critical/high vulnerabilities exceed threshold without approved risk acceptance, workload privilege/identity/network controls are violated, runtime evidence shows compromise indicators, or evidence integrity fails.

**CONDITIONAL GO** is used only if allowed by organizational policy, approved by an authorized risk owner, deviation scope/time are bounded, compensating controls are verifiable, and expiry is clear. UNKNOWN on a critical control does not automatically become conditional GO; it requires an explicit, documented risk acceptance decision per governance.

### 23.3. Canary and Rollout

1. Promote the exact scanned/signed/attested digest; do not re-resolve a mutable tag at deploy time.
2. Deploy a canary to a node pool representing each OS/architecture in scope.
3. Verify admission decision, Pod UID, containerID, node, and `imageID`/digest.
4. Run health/functional tests and check process/mount/network telemetry.
5. Monitor error rate, latency, restarts, policy denials, and security alerts.
6. Expand rollout in batches; each batch retains release/decision evidence.
7. Roll back to an approved digest/policy release per runbook if thresholds are exceeded.

### 23.4. Rollback Plan

Rollback must specify image digest, policy release, database/schema compatibility, Secret/identity rotation implications, traffic routing, and approver. Never roll back to a mutable tag without an identified digest or a policy release with known vulnerabilities without risk acceptance. After rollback, re-run health/security validation and record evidence.

### 23.5. Release Decision Record

~~~text
RELEASE: Northstar Orders / R-204
SOURCE: commit <COMMIT_SHA>, PR <PR_ID>, approvals <APPROVAL_REFS>
BUILDER: <BUILDER_ID>, CI run <RUN_ID>
IMAGE: index sha256:<INDEX_DIGEST>
PLATFORM: linux/amd64 child sha256:<CHILD_DIGEST>
SBOM: <SBOM_ID>, subject digest verified
SCAN: <SCAN_ID>, scanner/version/DB time, findings decision
SIGNATURE/PROVENANCE: <VERIFY_ID>, trusted identity, PASS/FAIL
POLICY: <POLICY_RELEASE>, bundle sha256:<POLICY_DIGEST>
ADMISSION: <DECISION_ID>, Pod UID <POD_UID>, engine revision <REVISION>
RUNTIME: <RUNTIME_EVIDENCE_ID>, node/CRI, UID/caps/seccomp/mounts
NETWORK/IDENTITY: <EVIDENCE_IDS>
MONITORING/IR: <PLAYBOOK_ID>, alert routes, owner
EXCEPTIONS: <NONE or IDs/expiry>
EVIDENCE PACKAGE: <PACKAGE_ID>, manifest hash/signature
DECISION: GO / NO-GO / CONDITIONAL GO
RISK OWNER / APPROVER:
DECIDED AT UTC:
LIMITATIONS / UNKNOWN:
~~~

Do not fill placeholders with guesswork. A record is valid only when evidence IDs point to verifiable sources and the approver holds authority.

## 24. Capstone Assessment Rubric (100 Points)

| Category | Points | Full-Score Criteria |
| --- | ---: | --- |
| Threat model | 15 | Assets, actors, trust boundaries, data flows, STRIDE, risk ranking, assumptions, and owners |
| Control traceability | 10 | Risk-to-control IDs, enforcement points, positive/negative test oracle, PASS/FAIL/UNKNOWN |
| Secure build | 10 | Multi-stage, pinned base digest, non-root, secret-safe build, source/runner provenance |
| SBOM/vulnerability | 10 | SBOM subject digest, scanner/version/DB time, findings/waiver/risk rationale |
| Signature/registry | 10 | Immutable digest, trusted signer, provenance verification, least privilege/audit |
| Kubernetes identity/policy | 15 | Pod security, RBAC/ServiceAccount, Secret handling, NetworkPolicy, admission |
| Runtime validation | 10 | UID/caps/seccomp/rootfs/mount/network/health evidence with positive/negative controls |
| Incident response | 5 | Severity, roles, preserve, containment, recovery, post-incident |
| Evidence dossier | 10 | Manifest, hashes/custody, timestamps, sources, scope/gaps, approvals |
| Communication/sign-off | 5 | Clear report, residual risks, owners/deadlines, and GO/NO-GO rationale |
| **Total** | **100** | |

### 24.1. Passing Conditions

- 80/100 or above **and** zero fatal errors: Secret value in artifact/evidence, unverified image digest deployed, privileged workload outside exception, false PASS claim without evidence, or altered/unverifiable evidence source.
- 65–79: requires remediation and retest of unmet items.
- Below 65: redo the capstone after completing the threat/control/evidence chain.

Scores are an educational rubric and do not substitute for real organizational release authority or risk acceptance.

## 25. Templates for Completing the Dossier

### 25.1. Threat Record

~~~text
THREAT ID:
ASSET:
THREAT ACTOR / CAPABILITY:
ENTRY POINT / TRUST BOUNDARY:
PRECONDITIONS:
ABUSE CASE:
IMPACT (confidentiality / integrity / availability):
LIKELIHOOD / IMPACT RATIONALE:
PREVENTIVE CONTROLS:
DETECTIVE CONTROLS:
TEST / EXPECTED RESULT:
EVIDENCE SOURCES:
OWNER / REVIEWER:
RESIDUAL RISK / ACCEPTOR:
REVIEW TRIGGER:
~~~

### 25.2. Control Record

~~~yaml
controlId: POD-001
title: Harden Linux application container
owner: platform-security
scope:
  service: orders-api
  environment: production
  os: linux
requirement:
  nonRoot: true
  privileged: false
  allowPrivilegeEscalation: false
  capabilitiesDrop: [ALL]
  seccomp: RuntimeDefault
enforcement:
  admissionPolicy: "<POLICY_ID>"
  policyRelease: "<RELEASE>"
tests:
  positive: hardened-pod-allowed
  negative: privileged-pod-denied
evidence:
  - EV-K8S-001
  - EV-RUNTIME-001
status: PASS / FAIL / UNKNOWN
exceptions: []
~~~

### 25.3. Vulnerability Waiver

~~~text
WAIVER ID:
CVE / ADVISORY:
COMPONENT + VERSION:
IMAGE INDEX / CHILD DIGEST:
PLATFORM:
SCANNER / VERSION / DB TIME:
VENDOR/VEX EVIDENCE:
REACHABILITY / EXPOSURE ANALYSIS:
COMPENSATING CONTROLS:
RISK OWNER:
SECURITY APPROVER:
APPROVED AT UTC:
EXPIRES AT UTC:
RETEST / MIGRATION PLAN:
~~~

### 25.4. Runtime Test Record

~~~text
TEST ID:
CLUSTER / NAMESPACE / CONTEXT:
POD UID / CONTAINER ID / NODE:
IMAGE DIGEST / PLATFORM:
KERNEL / CRI / KUBERNETES VERSION:
DECLARED SECURITY CONTEXT:
OBSERVED UID/GID:
SECCOMP MODE / PROFILE EVIDENCE:
CAP INH/PRM/EFF/BND/AMB:
NO_NEW_PRIVS:
ROOTFS MOUNT:
WRITABLE MOUNTS:
POSITIVE CONTROL:
NEGATIVE CONTROL:
NETWORK TEST:
APPLICATION HEALTH:
EXPECTED / ACTUAL:
PASS / FAIL / UNKNOWN:
COLLECTOR / UTC / EVIDENCE ID:
~~~

### 25.5. Evidence Custody Entry

~~~text
EVIDENCE ID:
SOURCE SYSTEM / SOURCE EVENT ID:
COLLECTOR IDENTITY:
COLLECTED AT UTC:
EVENT TIME UTC / SOURCE OFFSET:
QUERY / METHOD / TOOL VERSION:
ORIGINAL FILENAME / FORMAT:
SHA-256:
STORE REFERENCE:
ACCESS / TRANSFER EVENTS:
REDACTED DERIVATIVE ID (if any):
RETENTION CLASS / LEGAL HOLD:
GAPS / LIMITATIONS:
~~~

The templates are educational content; real-world application requires schema validation, approval workflows, access controls, and appropriate retention. Never record actual Secret values, private keys, or tokens.

## 26. Common Mistakes When Completing the Dossier

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Only having a green dashboard screenshot | Cannot identify source, time, scope, or underlying decision | Save raw source reference, query, timestamp, collector, and hash |
| Threat model not linked to controls | Risks lack owners/verification | Risk → control ID → test → evidence → owner |
| Using mutable tag as image identity | Tag may point to a different digest | Pin digest, record index/child platform |
| SBOM not bound to subject digest | Could be an inventory of another image | Verify subject/platform and artifact hash |
| Scan report missing DB timestamp | Cannot reproduce vulnerability knowledge at scan time | Save scanner version/config/database time |
| Signature PASS without checking identity | Signature is not within trust policy | Verify signer/issuer/subject and digest |
| CI token has push/sign/deploy/admin permissions | One compromised credential has a huge blast radius | Separate identities/permissions and short-lived credentials |
| `runAsNonRoot` treated as sufficient | Capabilities/privileges/volume access may still be broad | Drop ALL, NNP, seccomp, RBAC, and mounts |
| PSS Restricted assumed to require RO rootfs | Upstream PSS does not enforce this field | Add custom policy if required |
| `Seccomp: 2` assumed to be a perfect profile | Only indicates filter mode | Check profile identity/rules and test per scope |
| RO rootfs assumed to make all volumes RO | PVC/emptyDir/tmpfs may still be RW | Mount allowlist and per-volume tests |
| EACCES mistaken for EROFS | DAC may block even when rootfs is RW | Same-UID positive/negative controls, mountinfo |
| One passing container treated as whole Pod PASS | Sidecars/init containers may have different policies | Validate all containers |
| Broad RBAC used to fix app errors | Expands API/cluster privileges | Specific permissions, narrow namespace/resource/verb |
| Base64 Secrets treated as encrypted | Base64 is only encoding | Secret manager, encryption at rest, RBAC, rotation |
| NetworkPolicy YAML assumed to enforce | CNI may not support it or selectors may be wrong | Verify CNI and flow behavior |
| Admission allow treated as runtime PASS | Request may not reach runtime or a different node | Runtime evidence and health tests |
| Missing audit logs treated as no events | Could be a collector/policy/retention gap | Record UNKNOWN and investigate independent sources |
| Hash treated as authenticity | Hash does not prove origin | Verify source identity, signature, custody |
| Exception without expiry | Deviation becomes a permanent bypass | Scope, approver, expiry, compensating control |
| Rolling back to mutable tag | Cannot reproduce the artifact | Roll back to immutable digest/release |
| Handling runtime anomaly by restarting | May lose volatile evidence and leave persistence behind | Preserve, scope, contain, eradicate, recover |
| Evidence containing tokens/Secrets | Audit dossier becomes a credential leak source | Redact derivatives, restrict originals, rotate if exposed |
| UNKNOWN folded into PASS | Creates false assurance | Owner, due date, and explicit residual risk |

## 27. Thirty Review Questions with Answers

**1. Where must an end-to-end security dossier begin?**  
With assets, business context, trust boundaries, attacker assumptions, and risks in the threat model.

**2. Why are control IDs necessary?**  
To link risks, policies, tests, evidence, owners, and remediation across multiple tools.

**3. Does a threat model replace a scanner?**  
No; a threat model identifies risks/controls, while a scanner provides one type of evidence regarding components/vulnerabilities.

**4. Does an SBOM prove an image is safe?**  
No; an SBOM is an inventory bound to a subject digest and still requires scanning, provenance, signature, and runtime controls.

**5. Why pin image digests?**  
To identify immutable artifact bytes, preventing tag changes between approval and deployment.

**6. How do an index digest and a child digest differ?**  
The index contains platform manifests; the runtime selects the child matching the OS/architecture.

**7. What metadata does a scan report need?**  
Image/child digest, scanner version, database timestamp, config, findings, and exceptions.

**8. What does an image signature prove?**  
That the artifact digest was signed by an identity/key verifiable under trust policy; it does not prove there are no CVEs.

**9. What question does provenance help answer?**  
From which source/builder/parameters and by which process an artifact was created.

**10. Why separate CI build/sign/promote/deploy identities?**  
To reduce the blast radius if one credential or job is compromised.

**11. Are `ARG`/`ENV` safe places to store build secrets?**  
No; secrets can leak through metadata/layers/logs. Use BuildKit secrets or workload identity.

**12. Does `runAsNonRoot` replace dropping capabilities?**  
No; UID and Linux capability sets are separate controls.

**13. What does `allowPrivilegeEscalation: false` do?**  
On Linux it typically enables no-new-privileges to restrict gaining privileges via exec; it does not drop existing capabilities.

**14. What does `Seccomp: 2` prove?**  
The process is in filter mode; it does not prove the profile identity or all syscall rules.

**15. Does read-only rootfs block RW PVCs?**  
Not by default; separate volume mounts require separate policies/permissions.

**16. Why is a positive control needed for filesystem tests?**  
To prove the same UID/path is normally writable when rootfs is RW; otherwise a negative test might merely reflect DAC.

**17. When should ServiceAccount token automount be disabled?**  
When the workload does not need a Kubernetes API token; if needed, use an identity/token with appropriate scope and audience.

**18. How is RBAC least privilege evaluated?**  
Identity, API verbs/resources/namespaces, RoleBindings, cluster bindings, and auditing of actual requests.

**19. Is a base64 Kubernetes Secret encrypted?**  
No; encryption at rest/secret manager, RBAC, and secure delivery are required.

**20. Is a NetworkPolicy effective when the CNI does not enforce it?**  
No; CNI implementation and actual behavior must be verified.

**21. Does PSS Restricted automatically enforce `readOnlyRootFilesystem`?**  
No; custom admission rules must be managed if required by the organization.

**22. What does an admission deny prove?**  
That a request was rejected by an engine/rule within that scope; it does not prove runtime state.

**23. Do Kubernetes audit logs replace runtime telemetry?**  
No; audit logs record API activity per policy, while runtime telemetry records process/filesystem/network/node behavior.

**24. Why is Pod UID more important than Pod name?**  
Names can be reused after recreation; UID uniquely identifies the instance.

**25. Does an evidence hash prove origin?**  
No; a hash only binds bytes after calculation, requiring source/collector authentication and custody.

**26. Which fields must an exception contain?**  
Control/scope/reason/owner/approver/compensating controls/expiry/review/evidence.

**27. How does UNKNOWN differ from FAIL?**  
FAIL has evidence of a violation; UNKNOWN lacks verification capability or was not executed. Neither is PASS.

**28. When a runtime anomaly appears, why not restart immediately?**  
Restarting may destroy evidence; triage/preservation and containment decisions under proper authority are needed first.

**29. When must a credential be rotated?**  
When the credential is exposed or there is reasonable evidence/risk of exposure; rotate at the source of truth and check downstream sessions.

**30. What can a good dossier prove?**  
Control/risk linkage, artifact identity, policy decisions, runtime scope, evidence source/time/integrity, exceptions, gaps, and sign-off at a specific point in time.

## 28. Production Checklist Before Sign-Off

### 28.1. Threat Model and Governance

- [ ] Business/data owners confirm data classes, trust boundaries, and dependencies.
- [ ] Assets, actors, abuse cases, likelihood/impact assumptions, and residual risks are recorded.
- [ ] Every risk has a control ID, owner, preventive/detective controls, and evidence source.
- [ ] Control requirements are distinguished from specific implementations and tool outputs.
- [ ] Policy releases, approvals, exception IDs, expiry, and rollback targets are managed.
- [ ] UNKNOWN/NOT APPLICABLE entries have rationale, owner, and deadline.

### 28.2. Source/Build/Image

- [ ] Protected branches, PR reviews, CODEOWNERS, and dependency lockfiles.
- [ ] Isolated CI runner, least-privilege identity, short-lived credentials.
- [ ] Multi-stage Dockerfile, approved base digest, non-root runtime user.
- [ ] `.dockerignore` excludes secret files/build noise; secret scanning and credential rotation when needed.
- [ ] Build secrets do not pass through ARG/ENV/layers/logs.
- [ ] Minimal final image, immutable digest, clear platform mapping.
- [ ] Build provenance binds source commit, builder identity, and final digest.
- [ ] Image history/layers contain no private keys, tokens, kubeconfig, or `.env`.

### 28.3. SBOM/Vulnerability/Signature/Registry

- [ ] SBOM format/version/tool/time and subject digest are verified.
- [ ] Scanner version/database timestamp/config/coverage/threshold are recorded.
- [ ] Findings are remediated or waived with scope/owner/expiry.
- [ ] Signature verified against trusted signer/issuer/subject and digest.
- [ ] Provenance/attestation verified and subject matches artifact.
- [ ] Registry push/pull/delete roles separated; access/changes audited.
- [ ] Promotion/deployment uses immutable digest, not just mutable tags.
- [ ] Multi-platform child digests and scanner coverage recorded.

### 28.4. Kubernetes/Runtime/Identity/Network

- [ ] PSA/admission policy version/mode and custom policy release recorded.
- [ ] Non-root, no privileged, drop ALL, no-new-privileges, seccomp verified.
- [ ] RO rootfs enforced via custom rule if mandatory; writable mount allowlist clear.
- [ ] All main/init/sidecar/ephemeral containers reviewed.
- [ ] ServiceAccount/RBAC/workload identity follow least privilege; token not auto-mounted when unnecessary.
- [ ] Secret delivery via secret manager/approved mechanism, no payloads stored in evidence.
- [ ] NetworkPolicy/CNI/gateway enforcement and required/denied paths tested.
- [ ] Pod UID/containerID/node/imageID/digest/runtime revision correlated.
- [ ] Runtime telemetry covers process/file/network/audit within scope.

### 28.5. Incident Response and Evidence

- [ ] Alert sources, severity criteria, on-call/IC/response roles, and playbooks.
- [ ] Preserve/contain/eradicate/recover/closure steps have owners and approval authority.
- [ ] Evidence manifest has source, collector, UTC time, hash, store reference, and custody.
- [ ] Raw originals protected; redacted copies have separate hashes/references.
- [ ] Audit/telemetry retention, access control, integrity monitoring, and legal hold.
- [ ] Collector health, queue lag, missing sources, and coverage denominator measured.
- [ ] Incident tabletop has decisions, gaps, owners, and remediation deadlines.

### 28.6. Release Decision

- [ ] GO/NO-GO/CONDITIONAL GO grounded in policy and risk authority.
- [ ] Canary/rollout plan and SLO/security thresholds.
- [ ] Rollback digest/policy release identified and verified.
- [ ] Exceptions/risk acceptances remain valid and accurately scoped.
- [ ] Security dossier checked by an independent reviewer.
- [ ] No secret payloads or credentials in the package.
- [ ] Limitations/UNKNOWN/residual risks explicitly signed off.

Do not release if signature/provenance is invalid, image identity mismatches, exposed credentials remain unrotated, privileged access violates policy, evidence integrity fails, or a critical control is UNKNOWN without a valid risk decision.

## 29. Official References

The sources below are starting points for verifying mechanisms and versions. When used in a production dossier, record the exact versions of Kubernetes, Docker/BuildKit, CRI, scanners, policy engines, and standards; never treat a generic URL as proof that a system has a feature enabled.

| Source | Content |
| --- | --- |
| [NIST SP 800-218 — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final) | Secure development practices, build/release integrity, and supply-chain controls |
| [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) | Control families for access control, configuration/change management, audit, and incident response |
| [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Incident response in cybersecurity risk management |
| [SLSA Specification](https://slsa.dev/spec/v1.1/) | Build provenance and software supply-chain assurance |
| [in-toto](https://in-toto.io/) | Attestations and software supply-chain integrity |
| [SPDX](https://spdx.dev/) | SBOM standard, formats, and tooling ecosystem |
| [CycloneDX](https://cyclonedx.org/specification/overview/) | SBOM/VEX formats and specification |
| [OCI Image Specification](https://github.com/opencontainers/image-spec) | Image manifest, index, config, digest, and platform metadata |
| [Docker Engine Security](https://docs.docker.com/engine/security/) | Docker daemon, namespaces, capabilities, and host trust boundaries |
| [Docker Build secrets](https://docs.docker.com/build/building/secrets/) | BuildKit secret mounts, passing secrets into builds without storing in images |
| [Docker Build attestations](https://docs.docker.com/build/metadata/attestations/) | SBOM/provenance attestations and build metadata |
| [Trivy Documentation](https://trivy.dev/latest/docs/) | Vulnerability scanning, configuration, and report output |
| [Anchore Syft](https://github.com/anchore/syft) | Generating SBOMs from images/filesystems |
| [Sigstore Cosign](https://docs.sigstore.dev/cosign/) | Signing and verifying container artifacts/attestations |
| [Kubernetes Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) | Non-root, seccomp, capabilities, privilege escalation, read-only rootfs |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted profiles and version/OS-specific requirements |
| [Kubernetes Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) | Enforce/warn/audit namespace labels and exemptions |
| [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) | Least privilege, privilege escalation, and workload permissions |
| [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) | Ingress/egress semantics and CNI enforcement |
| [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit event policy, stages, levels, and backends |
| [Kubernetes Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) | Secret encryption/access control and workload handling |
| [OPA Policy Language](https://www.openpolicyagent.org/docs/policy-language) | Policy-as-code, Rego, and unit tests |
| [CISA Secure by Design](https://www.cisa.gov/securebydesign) | Security ownership, defaults, and product risk reduction |

### 29.1. Limitations to Cross-Check

- Scanner output depends on tool version, vulnerability database, OS/architecture support, and configuration.
- Kubernetes fields/admission semantics depend on cluster version, API server, feature gates, managed provider, and CNI.
- Docker/CRI runtime defaults, seccomp profiles, and `imageID` representations can vary.
- SBOM format/specification version and scanner coverage must bind to the artifact subject.
- Sigstore trust roots, issuer/identity constraints, Rekor transparency, and key management depend on the signing mode.
- NIST/CISA documents guide governance; they do not automatically certify that a system is compliant.
- Retention/legal hold and notification obligations must be determined by legal/privacy owners per jurisdiction/contract.

## 30. Conclusion: One Single Dossier, Multiple Layers of Evidence

This capstone connects the entire container security lifecycle. The threat model identifies assets, actors, trust boundaries, and abuse cases. The control matrix turns risks into requirements with owners, enforcement points, test oracles, and evidence. Secure builds produce artifacts from reviewed sources; SBOMs and vulnerability assessments describe components/findings at a point in time; signatures/provenance help verify digests and origin; registry controls restrict who can push/pull/delete. Kubernetes admission, RBAC, workload identity, Secret management, and NetworkPolicy reduce workload privileges; seccomp, capabilities, non-root, and read-only rootfs shrink the runtime surface. Monitoring and incident response provide detection, investigation, containment, and recovery capabilities.

**Evidence must link the exact object and the exact point in time.** A source commit does not prove an artifact was deployed; an image tag does not replace an immutable digest; an SBOM does not replace a vulnerability assessment; a signature does not prove an image has no CVEs; an admission allow does not prove kernel/runtime state; `Seccomp: 2` does not prove every syscall is blocked; read-only rootfs does not automatically make PVCs/`emptyDir` read-only; a hash does not prove origin if the collector is unverified. Every claim must bind to a control ID, policy/release version, resource identity, source, timestamp, scope, hash, and limitation.

In practice, a dossier has value when an independent reviewer can reconstruct why a specific image digest was built, scanned, signed, promoted, and run; which Pod UID admission evaluated; which node/runtime executed it; how secrets/identities/network were scoped; which alerts were triaged; which exceptions remain valid; and which evidence is missing. When a source is missing, mark UNKNOWN and assign an owner/due date. Never use a green dashboard, a single screenshot, or a single YAML file to claim the whole system is secure.

The labs are designed to run on offline fixtures and authorized sandboxes. They test both positive and negative paths, separate static declarations from effective runtime behavior, protect secrets and evidence, and require controlled rollback/recovery. When a test cannot be executed, preserve the gap and state the reason; never widen privileges, disable policies, or alter expected results to force a PASS.

In **DEVSECOPS_CONTAINER_SECURITY**, the ultimate goal is **an auditable security dossier from threat model to verifiable evidence**, with clear accountability, immutable artifact identity, properly enforced controls, time-bound exceptions, evidence with integrity/custody, and signed-off residual risks. This is the foundation for safe releases, accountable audits, and actionable incident response based on trustworthy data.
