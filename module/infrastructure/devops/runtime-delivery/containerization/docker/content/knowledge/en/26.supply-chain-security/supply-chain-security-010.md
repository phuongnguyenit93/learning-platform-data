# Admission Criteria for Images Entering Critical Environments

A team operating a Java application has built `registry.example.com/team/payment-api:2.7.0` and plans to deploy it straight to production because the build succeeded and it runs on a developer laptop. However, the repository uses mutable tags, CI did not record the source commit matching the digest, the latest vulnerability scan flagged a critical package advisory, and the Compose config grants Docker socket access for convenience. **Should this image be admitted into a critical transaction-processing environment?** Not merely because the build succeeded or the container runs: **clear admission criteria and concrete evidence** are required before opening the deployment gate.

An image admission policy answers four questions:

1. **Right source and right artifact?** Do registry/namespace, publisher, source commit, builder, signatures, provenance, and digest match trusted identities?
2. **Do artifact quality and risk meet thresholds?** SBOM, CVEs, malware/secret scanning, licenses, support windows, and multi-architecture coverage.
3. **Can it operate within security bounds and service requirements?** Non-root, least capabilities, secrets outside image, mounts/networks/ports, healthchecks, resource limits, logging, and rollback.
4. **Who decides, is evidence retained, and is it re-checked?** Accountable owners, mandatory rules, time-bound exceptions, audit trails, and revalidation when new CVEs or publisher compromises occur.

This lesson belongs to the **Supply Chain Security** chapter of the Docker module, connecting Docker Engine, images/layers, Dockerfiles, BuildKit, registries, Compose, resource limits, runtime security, and operations. The goal is establishing **criteria for admitting an image into critical environments** such as production, sensitive-data systems, payment services, or management infrastructure. This is an **adaptable practice framework tailored to organizational threat models and regulations**, not a universal certification across every industry.

> **Overarching principle:** An image is admitted for deployment **not because it has a high “security score”**, but because **every mandatory gate passed**, remaining risks were accepted by proper owners, and **the approved artifact is the exact digest that will run**.

## 1. Understanding “critical environment” and “admission” accurately

### 1.1. Classify by impact, not by environment name

Critical environments are where security failures or operational outages cause severe consequences, such as:

- Payment APIs or systems reading/storing sensitive customer data.
- Databases, brokers, and caches holding business data or durable state.
- CI/CD controllers, registries, secret managers, and Docker hosts running multiple workloads.
- Services with access to financial systems, identity providers, or encryption keys.
- Systems requiring strict uptime, auditing, residency, compliance, or change management.

An environment named `staging` can still be **highly critical** if it holds production data, production secrets, or network routes into sensitive infrastructure. Conversely, a low-data public app may have lighter requirements while still needing baseline criteria.

### 1.2. Distinguish image admission from deployment approval

**Image admission** evaluates the artifact entering the supply chain: origin, identity, integrity, components, patches, licenses, provenance. **Deployment approval** also inspects the runtime configuration for a specific environment:

| Subject | Check question | Example evidence |
|---|---|---|
| **Image artifact** | Right publisher, commit, digest, scanned packages? | Signed digest, provenance, SBOM, scan report |
| **Deployment config** | Runs with least privilege, right ports/mounts/secrets? | Compose model, IaC review, admission policy report |
| **Data** | Compatible migrations and volumes/databases, backups ready? | Migration plan, restore test |
| **Operations** | Health/readiness, rollback, logging, resource limits ready? | Test results, SLOs, rollout/runbook |
| **Governance** | Who approved and is evidence still valid? | Ticket/change record, owner, expiry |

An approved image **does not automatically make every deployment configuration safe**. Even a clean Java image introduces severe risk if run with `privileged: true`, `/var/run/docker.sock` mounted, or database admin passwords in unmanaged environment variables.

### 1.3. Decision states

- **APPROVED:** all mandatory gates passed, exact artifact/platform verified, remaining risks within policy thresholds.
- **HOLD:** missing evidence, incomplete scans, version awaiting verification, or awaiting risk decisions. **Do not deploy to the target environment** while pending.
- **REJECTED:** violates unacceptable criteria, e.g., forged publisher, digest mismatch, missing mandatory signature, or forbidden privileged runtime requests.
- **EXCEPTION-APPROVED:** a criterion is waived **through formal processes** with scope, expiration, owner, compensating controls, and remediation plan; does not waive other gates.

Never use “let it run temporarily and check later” instead of an evidence-based decision.

## 2. Model from image proposal to admitted state

~~~mermaid
flowchart TD
    REQ["Propose image for critical environment"] --> CONTEXT["Classify data, impact, and threat model"]
    CONTEXT --> ID{"Registry + publisher valid?"}
    ID -->|"No"| REJECT["REJECT / halt workflow"]
    ID -->|"Missing evidence"| HOLD["HOLD / request clarification"]
    ID -->|"Yes"| ART["Resolve digest and platform"]
    ART --> INTEGRITY{"Signature + provenance meet policy?"}
    INTEGRITY -->|"No"| REJECT
    INTEGRITY -->|"Not checked"| HOLD
    INTEGRITY -->|"Yes"| SCAN["SBOM, CVE, secret, license, EOL"]
    SCAN --> POLICY{"Thresholds and exceptions valid?"}
    POLICY -->|"No"| REJECT
    POLICY -->|"Missing"| HOLD
    POLICY -->|"Yes"| RUNTIME["Check Compose, privileges, mounts, secrets"]
    RUNTIME --> TEST["Test functionality, health, load, shutdown, rollback"]
    TEST --> APPROVAL{"Owner/risk approval + full evidence?"}
    APPROVAL -->|"Yes"| APPROVED["APPROVED for exact digest and environment"]
    APPROVAL -->|"No"| HOLD
    APPROVED --> DEPLOY["Controlled promotion / deploy"]
    DEPLOY --> MONITOR["Inventory + monitoring + revalidation"]
    MONITOR -->|"CVE / compromise / EOL"| CONTEXT
~~~

Gates are **not unconditionally interchangeable**: if identity is untrusted, a “clean” scan does not legitimize the image. If an image is signed from the right source yet violates runtime policy, it is still not admitted for deployment.

**Admission gates must actually block**, not merely emit warnings while pipelines continue running `docker compose up`. When mandatory evidence is absent, the safe default is **fail closed**: HOLD/REJECT depending on failure type, never “allow by default”.

## 3. Gate 0 — Define scope and strictness level

Before evaluating an image, know where it will run and what it will do.

### 3.1. Required details from the deployment request

| Property | Example to record | Why it shapes criteria |
|---|---|---|
| Service & business owner | `payment-api`, accountable team | Who confirms business need and owns risk? |
| Environment | Payment production | Selects policy strictness |
| Data | PII/transactions, production secrets | Determines leak impact |
| Network connectivity | Databases, gateways, outbound partners | Determines egress/inbound policy |
| Docker host/runtime | Linux Engine, Docker Desktop VM, execution platform | Checks architecture, kernel, and policy |
| Platform | `linux/amd64`, `linux/arm64` | Evaluates exact manifests/layers |
| Image candidate | Registry, namespace, repository, tag/digest | Identifies target artifact |
| Intended runtime privileges | UID, capabilities, devices, mounts | Assesses breakout risk beyond app scope |
| SLA/RTO/RPO | Availability and recovery targets | Dictates health, backup, rollback needs |
| Organizational rules | Licenses, retention, cryptographic policies | Adds corresponding mandatory gates |

**Never infer security requirements solely from an image's name.** Database, web, sidecar, build agent, and host-monitoring images may need different privileges or networks. Any elevated privilege request must still be justified—**never treated as automatic** merely because an image belongs to infrastructure.

### 3.2. Example policy profiles

An organization may define:

- **Baseline:** every image requires an approved registry/repository, explicit version/digest, minimum scans, and tests.
- **Production:** adds publisher verification, artifact provenance, CVE/EOL gates, runtime hardening, approver sign-off, and rollback readiness.
- **Critical/restricted:** adds strict signer allowlists, policy-compliant builder provenance, full SBOM coverage per requirements, mandatory attestations, deep security testing, change-management tracking, and continuous monitoring.

No universal checklist automatically qualifies an image for every workload. Anchor policies to **actual risk, organizational laws/policies, and verifiable controls**.

## 4. Gate 1 — Image source and publisher identity

### 4.1. Select the exact registry/namespace/repository

Full references typically look like:

~~~text
registry.example.com/team/payment-api:2.7.0
registry.example.com/team/payment-api@sha256:<real-64-hex-digest>
~~~

`<real-64-hex-digest>` is a **descriptive placeholder**; never use it literally to pull/deploy.

Verify:

1. **Registry hostname** is on the allowlist or holds an approved exception.
2. **Namespace/repository** is officially published by the vendor (cross-checking website/release docs and registry).
3. **Push permissions** belong to controlled organizations/pipelines, not unmanaged personal tokens.
4. **Image source** matches the requested software/team.
5. **Internal mirrors** retain origin metadata, digests, and vetted import workflows.

Never accept logos, pull counts, or `official` in repository names as sufficient proof.

### 4.2. Docker Official Images and Verified Publishers: signals, not guarantees

- **Docker Official Images** is a Docker Hub program managed under dedicated processes; some repositories live in namespace `library`. Inspect the **actual repository** and tag lifecycles.
- **Docker Verified Publisher** relates to organizational identity verification under Docker Hub's program; it does not mean every artifact was audited and is CVE-free.
- **Community images** are not inherently bad, yet they require ownership/build/maintenance evidence proportional to risk.
- Registries other than Docker Hub have different identity systems and do not automatically share badges or curation levels.

For critical environments, the requirement is **organizationally accepted publisher identity**, not “has a badge so skip all downstream gates”.

### 4.3. Red flags triggering HOLD or REJECT

| Indicator | Appropriate action |
|---|---|
| Lookalike official namespace, upstream links mismatch | REJECT/HOLD to check for typosquatting |
| Publisher lacks security contact/source/release info | HOLD or reject per policy |
| README suggests `--privileged`/Docker socket mount without reason | Assess critical risk; typically REJECT for normal APIs |
| Image runs startup script fetching code from unfamiliar URLs | HOLD, inspect source/behavior, consider internal rebuild |
| Proposed `latest` tag without digest | HOLD until artifact is pinned |
| Internal registry accepts pushes from uncontrolled accounts | HOLD; tighten IAM/promotion first |
| Release revoked by publisher or signing key compromised | REJECT/QUARANTINE related digests per incident policy |

Missing evidence does not prove malware, yet it remains **insufficient qualification for production**.

## 5. Gate 2 — Identifying the exact artifact by digest and platform

### 5.1. Tags and digests answer different questions

- **Tags** like `2.7.0` or `stable` are lookup names that can be updated if publisher/registry allows.
- **Digests** like `sha256:...` bind OCI manifest/index content.
- **Image ID** in `docker image inspect .Id` is usually the hash of the image config object, **not automatically equal** to the registry manifest/index digest.

One artifact can carry multiple tags. One tag can be repointed to a different digest. Production should record the **exact approved `registry/repository@digest`**.

### 5.2. Multi-architecture: which digest level?

~~~mermaid
flowchart TD
    TAG["Tag: team/payment-api:2.7.0"] --> IDX["OCI index / manifest list"]
    IDX --> AMD["linux/amd64 manifest"]
    IDX --> ARM["linux/arm64 manifest"]
    AMD --> L1["Config + layers amd64"]
    ARM --> L2["Config + layers arm64"]
    IDX -.-> EVIDENCE["Signature / provenance / SBOM<br/>must match exact subject per policy"]
~~~

If a release runs on both `amd64` and `arm64`:

- Identify the index digest and platform-specific manifests.
- Confirm the build/release pipeline covers **both platforms**, not just one.
- Scan corresponding packages/layers, as dependencies/binaries can differ.
- Verify signatures/attestations bind to the exact subject digest specified by policy.
- Record platform in deployment inventories for incident response.

Never treat scan results from `amd64` as complete evidence for `arm64`.

### 5.3. Never copy a digest from an untrusted source and declare safety

Digest pinning prevents tag drift **after** selecting the right artifact; it does not solve:

- Source/CI compromised before build time.
- Fake publisher supplying the digest of a malicious image.
- Operator copying a digest from a spoofed website.
- Image containing CVEs or malicious logic right at the pinned digest.

Hence, **digests are keys linking evidence and deployments**, not origin certificates.

### 5.4. Commands to read metadata without running the app

For an image with verified origin approved for **metadata inspection**:

~~~bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
~~~

`imagetools inspect` queries manifest/index info; it **does not execute the image's entrypoint**. It may require Buildx/plugins, network access, and registry credentials depending on environment.

Only when policy permits downloading the artifact to a lab machine:

~~~bash
docker pull docker.io/library/alpine:3.21
docker image inspect docker.io/library/alpine:3.21 \
  --format 'id={{.Id}} repoDigests={{json .RepoDigests}}'
~~~

**Never pull unapproved images onto critical hosts just to inspect them.** Pulling does not run the app, yet still uses client/network/disk and is not a “zero-risk” action.

## 6. Gate 3 — Digital signatures and pre-established trust anchors

### 6.1. What do signatures protect?

An image may carry signatures or attestations signed via tools such as Sigstore Cosign or Notation/Notary Project, depending on the system. Proper requirements must ensure:

1. Signature binds to the **exact subject digest** of the deployed artifact.
2. Signature verifies against a **pre-established policy-trusted public key or keyless identity**.
3. If keyless, check **certificate identity** and **OIDC issuer** matching the authorized pipeline/organization.
4. Where policy mandates, verify transparency logs/certificate validity and related checks per verifier version.
5. Signing key/identity is not revoked or subject to an unresolved compromise notice.
6. Verification **must fail closed** if signatures are missing, identities mismatch, or mandatory evidence cannot be retrieved.

Never accept arbitrary keys distributed alongside the same registry/untrusted README. If an attacker controls the image and the distribution point for “trusted public keys”, they can sign artifacts with their own key.

### 6.2. Public-key verification command template

~~~bash
# TEMPLATE — replace IMAGE_REF and key path with verified values.
IMAGE_REF='registry.example.com/team/payment-api@sha256:REPLACE_WITH_VALID_DIGEST'
cosign verify --key ./trusted-publisher.pub "$IMAGE_REF"
~~~

**Do not run verbatim.** Requires a real 64-hex-character digest, a public key managed/transmitted over an authenticated channel, and a policy-compatible Cosign tool. Verify exact syntax against your organizationally installed Cosign version.

### 6.3. Keyless identity template

~~~bash
# TEMPLATE — identity/issuer must match an allowlist fixed before release.
cosign verify \
  --certificate-identity "EXPECTED_CI_WORKFLOW_IDENTITY" \
  --certificate-oidc-issuer "EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
~~~

**Avoid overly broad wildcards** such as “any workflow in any organizational repo may sign production”. Policies should constrain source repo, workflow/path/ref, or actual certificate identity fields supported by the tool.

### 6.4. Wrong conclusions to avoid

| Result | What can be concluded | What cannot be concluded |
|---|---|---|
| Hash/digest matches | Manifest content is accurately identified | Right publisher or harmless code |
| Signature verified with approved key | Holder of matching key signed the subject | Source/CI were not compromised |
| Keyless identity matches policy | Identity from certificate/issuer passed check | CI job was not exploited |
| Signature present with unknown key | Some signing relationship exists | Artifact is organizationally trusted |
| Signature verification succeeded | Signature gate passed | CVE/secret/license/runtime gates also passed |

## 7. Gate 4 — Provenance and protecting the build process

### 7.1. Why does an image signed by a real publisher still need provenance?

A publisher can suffer compromised CI runners, deploy tokens, dependencies, or build scripts. A valid release signature **does not automatically prove the artifact-creation process was controlled**. Provenance should demonstrate:

- Source repository and commit match the approved release.
- Build definition/workflow is governed, not an arbitrary personal script.
- Builder identity is trusted per organizational policy.
- Build inputs and dependencies are traceable.
- Artifact subject **matches the digest** to be deployed.
- Attestation has an authenticated source and is verifiable.
- Changes requiring review cannot bypass CI/CD controls.

### 7.2. Roles of SLSA and BuildKit

**SLSA** is a framework for evaluating build-chain integrity and provenance assurance levels. **BuildKit/Buildx** supports modern builds and attestation/provenance features depending on builder configuration and capabilities. However:

- Using BuildKit **does not automatically prove** achieving a specific SLSA level.
- An image having a provenance JSON file **does not automatically prove** that data source is trustworthy.
- Provenance can be generated by another builder if pipelines fail to lock sources.
- Required evidence levels must be defined by the organization and enforced by verifiers.

### 7.3. Provenance cross-check table

| Evidence field | Must match | Risk if skipped |
|---|---|---|
| Source repository | Permitted repo | Built from an impersonating fork |
| Commit/ref | Reviewed release | Running code different from tested build |
| Builder ID | Permitted pipeline/builder | Artifact built on a personal laptop |
| Workflow definition | Job with approvals/secret controls | Altered workflow bypassing security gates |
| Build inputs | Base image/digest and dependency locks | Dependency drift |
| Subject digest | Actual manifest/index about to deploy | Attestation belongs to another image |
| Attestation signature | Authenticated trust anchor | Forged attestation |
| Timestamp/validity | Validity/incident policy | Accepting expired evidence |

For Java projects, link image provenance to the **application commit, dependency locks/verification, JDK/base image digest, and tested pipeline**, rather than merely noting “uses Java 21”.

### 7.4. Build secrets must not become layers

When a Dockerfile/build needs tokens to download dependencies, prefer BuildKit secret mounts over `ARG PASSWORD` or `ENV TOKEN`. Post-build, confirm no secrets entered:

- Final image layers/metadata/history.
- Build logs, test outputs, or unintended provenance/attestations.
- Source code or `COPY`ed files.
- Sample configurations and healthcheck outputs.

An image from the “right source” must still be **REJECTED** if it contains real private keys/passwords.

## 8. Gate 5 — SBOM, vulnerabilities, and support window

### 8.1. SBOM must show which components are being deployed

An **SBOM (Software Bill of Materials)** describes software components and their versions/origins; common formats include **SPDX** and **CycloneDX**. For Java images, pay attention to:

- Linux distro packages and system tools.
- JVM/JRE/JDK runtime and CA certificates.
- Maven/Gradle dependencies and transitive dependencies.
- Native binaries, crypto libraries, and shells/package managers if present.
- Base image, multi-stage outputs, and architecture variants.

**Admission condition:** an SBOM matching the **exact artifact/digest** with policy-compliant coverage, queryable when advisories emerge. For critical environments, require trusted SBOM origins/attestations and SBOM quality checks.

An SBOM is only an **inventory**; it does not prove all components were detected or are malware-free.

### 8.2. Vulnerability scanning must target the right subject and timing

Vulnerability scanners evaluate packages against advisory data. Verify:

1. **Scanned the exact digest and platform**, not a tag that moved to a different digest.
2. **Timestamp** of the scan and freshness of the CVE database.
3. **Vendor/OS advisory sources** and backported patches.
4. **Exploitability** in specific context: reachability, network exposure, user, runtime privileges.
5. **Fix availability** and remediation deadlines per severity.
6. **Vulnerability exceptions** with risk acceptance, owner, expiration, and compensating controls.
7. **EOL** of runtime/distro: lack of patches can be a major blocking reason.

### 8.3. Sample thresholds — illustrative, not industry-wide standards

| Gate | Example internal requirement for critical environments | Action on failure |
|---|---|---|
| Critical CVE with clear exploit path and fix | Unacceptable without exception approved at appropriate level | REJECT/HOLD |
| High CVE | Remediate per SLA and exposure analysis | HOLD or exception with deadline |
| Unsupported OS/JDK | Do not deploy EOL versions outside approved migration plan | REJECT/HOLD |
| Missing SBOM when mandated by policy | Must generate/reconcile SBOM with digest | HOLD |
| Scan older than internal freshness threshold | Re-scan at promotion time | HOLD |
| Scanner errored or failed to read manifest | Never treat as “0 CVEs” | HOLD |

**Policy examples must be approved by the organization itself**; never invent an SLA and present it as a legal mandate. One organization may strictly block certain risks while another allows controlled exceptions.

### 8.4. Do not equate severity with actual risk

- An uncalled vulnerable package still requires weighing future use and alternative exploit paths.
- A flaw without a CVE can still be a severe application logic bug.
- Distro vendors can **backport fixes**, making version strings non-intuitive.
- A “0 Critical” scan does not confirm zero vulnerabilities.
- Scanners cannot confirm absence of malware in all cases.

**Security reviews should rely on multiple sources and triage processes**, not dashboard CVE counts alone.

## 9. Gate 6 — Secrets, malware, licenses, and dangerous configurations in images

### 9.1. Secret scanning

Before admitting an image, assess the risk of the image containing:

- Private keys, certificate keys, or service-account credentials.
- `.env`/`application-prod.yml` containing passwords/tokens.
- SSH keys, cloud credentials, Docker registry tokens.
- Test artifacts or build caches holding secrets.
- Configs declaring sensitive endpoints with credentials.
- Logs/build outputs copied into the image.

Secret scanners have false positives and false negatives. Passing a scan **does not replace BuildKit secret mounts and runtime secrets**. If a real secret is found, **rotate/revoke** it rather than merely deleting a file and rebuilding; older images/registries/caches may still hold that data.

### 9.2. Malware scanning and suspicious behavior

Images from unfamiliar origins can hold malicious programs absent from CVE databases. Per policy:

- Inspect unusual binaries/scripts, startup downloads, and outbound destinations.
- Evaluate dependency origins, typosquatting, and integrity.
- Analyze images inside an **isolated** sandbox with approved tools if needed—**never run on critical hosts**.
- Question why an image asks for `--privileged`, host PID/network, or Docker socket mounts.
- Monitor discrepancies between documented behavior and observed behavior in test environments.

Never treat “scanned once with antivirus” as proof there is no backdoor.

### 9.3. Licenses and legal policies

An image may include packages/software under licenses incompatible with commercial distribution or organizational policy. Gates need:

- License/dependency inventories from the SBOM.
- Review of unknown licenses, usage restrictions, and notice/source obligations where applicable.
- Detection of license drift when updating images.
- Legal team involvement when complex terms arise.

Security approval and legal approval are **two distinct requirements**; a technically secure image may still be unapproved for use due to licensing.

### 9.4. Image metadata and startup scripts

Inspect:

~~~bash
# Only on images already authorized for download to inspection machines.
docker image inspect IMAGE_REF \
  --format 'user={{.Config.User}}'
docker image inspect IMAGE_REF \
  --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}}'
docker image inspect IMAGE_REF \
  --format 'labels={{json .Config.Labels}}'
~~~

These fields **are not cryptographic evidence**. Labels like `org.opencontainers.image.source` are self-declared by the builder; cross-check independent provenance and sources. An empty/root `USER` may call for hardening, yet the entire runtime image must be assessed.

## 10. Gate 7 — Checking runtime configuration granted to the image

An image is admitted to a critical environment only when **its execution plan** neither over-privileges nor corrupts data. Never review file layers while ignoring Compose.

### 10.1. Principle: never assume images get all privileges by default

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be approved}"
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=32m
    pids_limit: 128
    mem_limit: 512m
    stop_grace_period: 30s
~~~

This is a **hardening template**, not guaranteed runnable for every image. Verify the app runs under the chosen UID, needs no rootfs writes, uses proper temp dirs, and has enough CPU/RAM/PIDs. If the real app needs a capability, justify and grant the exact minimum rather than adding `ALL`.

### 10.2. Configurations requiring blocking or dedicated review

| Configuration | Risk | Typical sound policy |
|---|---|---|
| `privileged: true` | Expands devices/capabilities/security restrictions | Blocked by default on ordinary services |
| `cap_add: [ALL]` or `SYS_ADMIN` | Very broad kernel privileges | Block or require special exception |
| Mounting `/var/run/docker.sock` | Allows controlling the Docker daemon | Block for ordinary web/APIs |
| Writable host filesystem bind mounts | Can modify host data/configs | Allow minimal paths/permissions |
| `network_mode: host` | Reduces network namespace isolation | Only with technical justification and review |
| `pid: host`/`ipc: host` | Shares sensitive namespaces | Block per baseline; review exceptions |
| Root user, writable rootfs | Widens blast radius on app compromise | Require non-root/read-only where feasible |
| Host port open on `0.0.0.0` | Exposes service on all relevant IPv4 interfaces | Only after ingress/firewall evaluation |
| Missing resource limits | CPU/memory/PID exhaustion risk | Set limits matching workload |
| Secrets in `environment` | Can leak via inspect/logs | Use secret managers/appropriate files |
| Missing health/readiness | Unknown when app is ready | Design probes and rollout checks |

**Dropping Linux capabilities does not disable Docker socket access** if the socket remains mounted. Evaluate all Docker API, file, network, and secret privileges holistically.

### 10.3. Restricting networks and traffic

- Publish only necessary ports; separate inbound and outbound traffic.
- For proxies/ingress, use dedicated networks and matching policies.
- Block unnecessary access to metadata services, registry credentials, or internal control planes.
- If the app uses IPv4/IPv6, check both address families so no connection paths are overlooked.
- Enable TLS and authentication when talking to dependencies; never hardcode or disable certificate checks just to “make it work”.
- Flag images that download code from the Internet at startup; this creates dependency drift and egress risks.

### 10.4. Runtime security cannot fix all supply-chain flaws

An image carrying a backdoor can abuse the application's legitimate permissions to steal data/secrets. **Sandboxing limits blast radius yet never makes an illegitimate-origin image valid.** Conversely, a clean image running privileged still fails admission.

## 11. Gate 8 — Testing and operational readiness before promotion

### 11.1. Mandatory passage through controlled test environments

Before production accepts an image:

1. Unit/integration tests confirm core functionality.
2. Smoke tests on the **exact image/digest to deploy** under matching test configs.
3. Verify startup, liveness/readiness, and dependency connections.
4. Verify graceful shutdown: `SIGTERM`, stop timeouts, in-flight requests.
5. Load/performance tests for CPU/memory, including Java heap/native memory where applicable.
6. Verify stdout/stderr logging, redaction, metrics, and alerting.
7. Verify filesystem/volume permissions under non-root and read-only.
8. Evaluate database migrations and binary/schema rollback capability.
9. Verify network/TLS/configs and runtime-supplied secrets.
10. Record pass/fail and bind test runs to the exact artifact digest.

**If tests ran on image A yet production deploys image B**, even with identical tag names, evidence does not match. Maintain the link **test artifact digest → approved deployment digest**.

### 11.2. Healthchecks are not security gates

`HEALTHCHECK` returning healthy indicates the probe met its runtime condition; it **does not authenticate publisher, signature, provenance, SBOM, or license**. A malicious image can still return HTTP 200.

With plain Docker Engine/Compose, `docker compose up` **has no built-in comprehensive admission engine** automatically checking all this evidence. Gates must be **enforced by CI/CD, registry policies, platform admission controllers (where present), or policy-as-code tooling** before Compose spawns containers.

### 11.3. Never claim zero downtime lightly

For a single-replica Compose service, swapping images can stop/recreate the container and cause downtime. Critical environments need realistic rollout plans:

- Keep v1 running until v2 is ready if architecture supports it.
- Blue-green/rolling/canary behind a readiness-aware proxy/router.
- Proper connection draining and stop grace periods.
- Data backups, compatible migrations, and clear rollbacks.
- Enough capacity for two versions running simultaneously if avoiding interruption.

**Image approval** is not **rollout approval**; both must satisfy environment policies.

## 12. Gate 9 — Evidence, approval sign-off, and separation of duties

### 12.1. Create an auditable “admission record”

A production record should include at minimum:

~~~yaml
review_id: IMG-REVIEW-2026-EXAMPLE
service: payment-api
environment: production
risk_class: critical
owner_team: platform-payments
image:
  registry: registry.example.com
  repository: team/payment-api
  tag_for_humans: 2.7.0
  digest: sha256:REPLACE_WITH_ACTUAL_DIGEST
  platforms:
    - linux/amd64
source:
  repository: https://example.com/approved-source
  commit: REPLACE_WITH_REVIEWED_COMMIT
evidence:
  publisher_identity: VERIFIED_BY_POLICY
  signer_identity: VERIFIED_BY_POLICY
  provenance: VERIFIED_FOR_DIGEST
  sbom: AVAILABLE_FOR_DIGEST
  vulnerability_scan: PASS_WITH_RECORDED_DATE
  secret_scan: PASS
  license_review: PASS
  runtime_config_review: PASS
  tests: PASS_FOR_DIGEST
decision: HOLD
reviewed_by: SECURITY_AND_PLATFORM_REVIEWERS
reviewed_at: REPLACE_WITH_TIMESTAMP
expires_at: REPLACE_WITH_EXPIRY
~~~

**This is a template record, not real evidence.** Values like `VERIFIED_BY_POLICY`/`PASS` here only illustrate required fields; CI **must never trust a self-declared `PASS` YAML** without fetching authenticated reports/attestations. Keep `decision: HOLD` until all links and decisions are real.

### 12.2. Never place all permissions in one account

Risk escalates when a single account can:

- Edit source, bypass reviews, and modify build workflows.
- Push images to production registries.
- Create or rotate signing keys.
- Alter policies and self-mark gates as passing.
- Deploy without independent verification.
- Delete audit logs or revoke unfavorable artifacts.

For critical environments, apply **separation of duties** per organizational capacity: developers propose changes, CI builds with scoped privileges, security/platform policies are managed independently, release approvers sign off, and deployment identities only pull/deploy approved artifacts.

### 12.3. Audit trails must suffice to reconstruct decisions

An auditor months later must be able to answer:

- At deploy time, **which digest** was approved?
- Who approved it, under **which policy version**, and with what exceptions?
- Against which identity were signatures/provenance verified?
- Which platforms and timestamps did scans/SBOMs cover?
- Which tests ran on that exact artifact?
- Under which Compose/network/secret policy version did the workload run?
- Did any post-deploy CVEs/compromises invalidate the decision?
- If rolling back, is the **older release** still safe enough?

Logs and evidence should be protected from unauthorized edits/deletions per retention policies. **Never embed real credentials inside approval records.**

## 13. Policy-as-code: turning advice into real blocking conditions

### 13.1. Two-tier workflow

~~~mermaid
flowchart LR
    SOURCE["Commit / deploy request"] --> CI["CI: build + test + generate evidence"]
    CI --> VERIFY["Verify digest, signer, provenance"]
    VERIFY --> SCAN["SBOM / CVE / license / secrets"]
    SCAN --> POLICY["Policy engine: hard gates"]
    POLICY -->|"FAIL"| STOP["BLOCK/HOLD, no promotion"]
    POLICY -->|"PASS"| APPROVE["Approval record + signed release"]
    APPROVE --> PROMOTE["Promote exact same digest"]
    PROMOTE --> DEPLOY["CD: deploy by digest"]
    DEPLOY --> MONITOR["Runtime monitoring + revalidation"]
~~~

**Ordering matters:** merely running a scanner does not mean “security is enforced”. CI must **evaluate results and halt the pipeline** on failure, while verifying the authenticity of result sources. Deployment operators must not swap references/digests behind the scenes post-approval.

### 13.2. Example policy with mandatory conditions

~~~yaml
# *Illustrative* policy, not native Docker Compose schema
policy_name: critical-image-admission
version: "1.0"
allowed_registries:
  - registry.example.com
require:
  - exact_digest_sha256
  - approved_publisher
  - valid_signature_and_expected_signer
  - trusted_build_provenance_matching_subject
  - sbom_matching_subject_and_platform
  - fresh_vulnerability_scan
  - no_unapproved_blocking_findings
  - secret_scan_and_legal_review
  - runtime_hardening_review
  - test_evidence_for_exact_digest
  - release_approval_and_rollback_plan
on_missing_evidence: HOLD
on_forbidden_configuration: REJECT
~~~

**Warning:** this file is **policy pseudocode** for designing rules; Docker Compose does not understand `require: valid_signature_and_expected_signer`. To enforce it, translate rules into CI scripts/policy engines (e.g., OPA/Rego, Kyverno/Kubernetes, registry policies, and custom checks) fitting your actual stack.

### 13.3. A useful yet insufficient format check

In Bash with `APP_IMAGE` supplied by CI from a release record:

~~~bash
# Checks digest suffix syntax ONLY; DOES NOT verify the image is safe.
if ! printf '%s\n' "$APP_IMAGE" | \
  grep -Eq '@sha256:[0-9a-f]{64}$'; then
  printf '%s\n' "REJECT: image must be pinned by sha256 digest" >&2
  exit 1
fi
~~~

This snippet **does not verify registry allowlists, publisher, signatures, provenance, SBOM, or CVEs**. You must also prevent a structurally valid reference pointing to a non-allowlisted repository. Every check must tie into trusted evidence and pipeline exit codes; never append `|| true` after verifiers.

### 13.4. Gates must evaluate the exact digest **after all transformations**

If a pipeline rebuilds/rebases/mirrors an image, the digest may change or the target artifact may differ. In that case:

1. Verify input sources per policy.
2. Perform transformations inside a trusted pipeline.
3. Record the post-transformation digest/artifact.
4. Generate/verify appropriate SBOMs, scans, and provenance/signatures for the **final artifact**.
5. Approve the **final digest** to be deployed.

Never reuse a “PASS” from the original image for a layer-modified image and claim it is still the same artifact.

## 14. Promotion without rebuilding: keeping the exact tested artifact

### 14.1. Why not rebuild separately for production?

An anti-pattern:

~~~text
CI test: build image candidate:2.7.0
Staging: rebuild from release branch
Production: build again with ARG ENVIRONMENT=prod
~~~

Three builds can pull different base images/dependencies and yield **three different digests**. Even with an unchanged source commit, the tested artifact **is no longer guaranteed to be the production artifact**.

Better workflow:

~~~text
Fixed source commit
    → CI builds one controlled artifact
    → test/scan/verify exact digest
    → promote same digest (or re-verify target digest if mirrored)
    → deploy approved digest + separate runtime config
~~~

Never hardcode production passwords, production URLs, or production feature flags inside a Dockerfile just to differentiate environments. Runtime config belongs in Compose environment/configs/secrets with access controls.

### 14.2. Pinning the artifact in Compose

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Provide an approved image reference}"
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    stop_grace_period: 30s
~~~

The deploy environment supplies `APP_IMAGE` containing the approved **full `registry/repository@sha256:<real digest>`**. `:?` fails if missing/empty; it **does not verify signatures or approval**.

Validate configuration without spawning containers:

~~~bash
# In CI/CD with real APP_IMAGE from an approved source.
docker compose config --quiet
docker compose config --images
~~~

`config --images` only displays the resolved model; it does not guarantee the digest belongs to a trusted signer. If Compose uses additional files (`-f compose.prod.yaml`), env files, or profiles, **apply the exact full flag set during both validation and deployment**.

### 14.3. Container lifecycle is not image lifecycle

- `docker compose pull` downloads images yet **does not swap running containers**.
- `docker compose build` builds images yet **does not recreate containers**.
- `docker compose up` can recreate containers when image/config changes.
- `docker compose restart` does not apply new images or updated runtime environment values like a recreate does.

Therefore, the approval process must verify both the **new image** and that the **deployment actually runs the new digest**, via container/Compose metadata and post-rollout logs/metrics.

## 15. Lab A — Building admission records for two candidates (no pull/run)

**Goal:** make decisions using **evidence, not gut feel**. Do this lab on paper or in personal notes—no Internet image downloads required and **never create/edit module repository files**.

### 15.1. Hypothetical facts

Candidate A:

~~~yaml
id: candidate-A
registry: registry.example.com
publisher: approved-platform-team
source_commit: known-and-reviewed
digest: recorded-for-linux-amd64-and-arm64
signature: verified-with-preapproved-identity
provenance: matches-source-commit-and-builder
sbom: available-for-both-platforms
cve_scan: passing-policy-with-current-database
secret_scan: pass
runtime_privileges: nonroot-and-minimal
tests: passing-for-exact-digest
license: approved
rollback: documented
~~~

Candidate B:

~~~yaml
id: candidate-B
registry: unknown-registry.example.invalid
publisher: unverified-brand-like-name
source_commit: unknown
tag: latest
digest: not-recorded
signature: missing
provenance: unknown
sbom: missing
cve_scan: old-and-incomplete
runtime_privileges: privileged-and-docker-socket
tests: only-manual-startup
rollback: unknown
~~~

These are **simulated facts**, not verification results of any real artifact.

### 15.2. Decision table to complete

| Gate | A | B | Action on failure |
|---|---|---|---|
| Registry/publisher permitted | Passes per facts | Fails/missing | HOLD/REJECT |
| Digest and platform | Passes per facts | Fails | HOLD |
| Signature/provenance | Passes per facts | Missing | HOLD/REJECT per policy |
| SBOM/CVE/secret/license | Passes per facts | Missing/stale | HOLD |
| Runtime hardening | Passes per facts | Overly broad privileges | REJECT for ordinary APIs |
| Tests/rollback | Passes per facts | Missing | HOLD |

**Sample conclusion:** A **can be APPROVED** once all real evidence links are checked and unexpired; B **does not qualify** and must be HELD/REJECTED per gate. This simulated lab **does not approve** any real image.

### 15.3. Scenario question

Suppose A has complete evidence, yet the `linux/arm64` image just received a CVE not yet re-scanned. Can you run A in ARM production because x86 passed? **No**, if policy requires platform coverage; re-scan/review the exact platform or block deployment on the under-evidenced platform.

## 16. Lab B — Inspecting image references, indices, and config without execution

**Prerequisites:** Docker CLI and Docker Buildx/Compose plugins present, network/registry metadata access if needed. Use only repositories allowed by your learning environment; never run on production Docker hosts holding sensitive data.

### 16.1. Inspect metadata of a common public image

~~~bash
docker context show
docker buildx version
docker buildx imagetools inspect docker.io/library/alpine:3.21
~~~

Output typically includes manifest/index digests and platform lists if the registry is reachable. **Do not invent digests or treat tag `3.21` as a production recommendation**; the goal is learning to read metadata.

### 16.2. Cross-check source against publisher

Use official project websites/docs, registry pages, and Docker Official Images definitions to check:

- Are registry/namespace/repository exact?
- Is the tag still supported by the project at usage time?
- Do Official/Verified programs apply to the actual repository?
- Is the image multi-arch? Which digest belongs to each platform?
- Are there credible source/release links and update cadences?
- Is generation/verification of SBOM/signatures/attestations documented?

**You do not need to run a container to answer these origin questions.**

### 16.3. If pulling onto a lab machine is permitted

~~~bash
docker pull docker.io/library/alpine:3.21
docker image inspect docker.io/library/alpine:3.21 \
  --format 'id={{.Id}} user={{.Config.User}}'
docker image inspect docker.io/library/alpine:3.21 \
  --format 'repoDigests={{json .RepoDigests}}'
~~~

`docker pull` does not run `ENTRYPOINT`, yet still involves network/disk/client risk and possibly credentials. For images of unknown origin, apply the review process first; never use a production host as a sandbox.

### 16.4. Inspecting metadata does not replace signature verification

`imagetools inspect` outputs or image labels tell you what the artifact declares, **not that the publisher holds an approved identity**. Where policy requires signatures/provenance, verification must run against an independently established trust anchor.

## 17. Lab C — Rehearsing fail-closed logic before deployment

This lab uses a simulated record to test **decision logic** without creating containers.

### 17.1. Policy demo

~~~yaml
# PSEUDOCODE, not Compose syntax
critical_environment: true
must_have:
  - approved_registry_and_publisher
  - exact_digest_and_platform
  - signer_identity_verified
  - provenance_subject_matches_digest
  - sbom_and_current_cve_scan
  - no_unapproved_blocking_finding
  - no_embedded_secret
  - license_approved
  - runtime_hardening_passed
  - business_smoke_test_passed
  - authorized_release_approval
if_required_evidence_missing: HOLD
if_untrusted_signer_or_forbidden_privilege: REJECT
on_all_pass: APPROVED
~~~

### 17.2. Vary one piece of evidence at a time to see outcomes

| Trial | Change relative to Record A | Sound outcome |
|---|---|---|
| 1 | No changes, all real evidence passes | APPROVED |
| 2 | Signature still verifies yet from an unapproved key | REJECT/HOLD per identity hard gate |
| 3 | Scan says `PASS` yet on an old tag, not current digest | HOLD |
| 4 | New Critical CVE affects exact digest, untriaged | HOLD/REJECT per threshold |
| 5 | Non-root image yet Compose mounts Docker socket | REJECT per web workload baseline |
| 6 | Mandatory restore test results missing | HOLD |
| 7 | Repo changed ownership after approval | Revoke/pause approval to revalidate |
| 8 | Incident response revoked signer | Halt promotion, investigate scope |

If a mandatory gate has status **UNKNOWN**, **never convert it automatically to PASS**.

### 17.3. Turning the lab into real CI

Checks must return failing exit codes on failure, e.g.:

~~~text
stage 1: resolve full image reference and digest
stage 2: verify registry/publisher allowlist
stage 3: verify signature and signer identity
stage 4: verify provenance subject/source/builder
stage 5: inspect SBOM and vulnerabilities per platform
stage 6: scan secrets/licenses and evaluate EOL
stage 7: evaluate Compose runtime permissions and secrets
stage 8: test exact image digest in controlled environment
stage 9: record independent approval, then promote exact digest
stage 10: deploy and verify actual container image reference
~~~

This is a **pipeline checklist**, not a ready-to-run script you can copy verbatim. In real environments, choose a registry, scanner, verifier, policy engine, and attestation sources capable of enforcement.

## 18. Exceptions, emergency patches, and risk-acceptance rules

### 18.1. Not every vulnerability has an immediate patch

A new CVE may lack a fixed version, or a vendor image may update slower than incident response windows. Never bypass gates by:

- Editing scanner output to `PASS` in YAML.
- Disabling scan/verification jobs.
- Adding `continue-on-error` to all security checks.
- Renaming tags to evade rules.
- Using `latest` instead of digests to avoid leaving traces.
- Running `--privileged` because a workaround needs to edit a file.

### 18.2. Qualifying exception records

An exception should record:

| Property | Requirement |
|---|---|
| Which gate is waived | E.g., one specific CVE, not “all CVEs” |
| Digest/platform/service/env | Exact scope; never bleed into other releases |
| Risk level and rationale | Impact, exploitability, why no fix exists yet |
| Compensating controls | Network limits, disabled features, WAF/rate limits, no excess privileges |
| Approving owner | Person/group authorized under policy |
| Expiration date | Explicit, never “indefinitely temporary” |
| Remediation plan | Who, milestone, re-evaluation triggers |
| Monitoring | Alerts/logs/metrics and conditions revoking the exception |
| Non-waivable items | Absolute rules such as digest mismatches or untrusted publishers, if mandated by policy |

**Exceptions are valid only within the approved scope.** An exception for `payment-api` on `amd64` does not authorize another image or an `arm64` deployment.

### 18.3. Emergency hotfixes still require chain of custody

In emergencies, organizations may shorten manual approval steps yet **should never drop artifact identification, source/signer verification, secret protection, and audit trails**. You can:

- Use pre-designated emergency approvers.
- Automate checks to cut wait times.
- Still enforce absolute non-waivable gates.
- Record incident ID, rationale, and post-audit deadline.
- Weigh the risk of **not patching** against **deploying an under-evidenced artifact** per approval procedures.

Never alter policy mid-incident to stop blocking a digest and then forget to restore it.

## 19. Continuous post-audit: approvals are never permanent

### 19.1. What triggers re-evaluating an approval?

- A new CVE affects a package inside the image.
- OS/JRE/base image hits EOL or stops receiving security updates.
- Signing key/issuer/CI builder is compromised or revoked.
- Source repo changes hands, publisher suffers takeover, or abnormal tag drift occurs.
- Image is found holding credentials, malware, or violating behavioral contracts.
- Runtime/Compose config changes (adding `privileged`, host mounts, new egress).
- Deploying onto a platform not previously scanned/tested.
- Expiration of an exception, scan result, or approval record per policy.
- Operational/data-breach incident requiring investigation of running artifacts.

### 19.2. Digest-based inventory for rapid response

Store at minimum:

~~~text
service | environment | host/cluster | repository@digest
platform | source-commit | signer-identity | approved-at
scan-evidence | SBOM-reference | exception-id | owner
deployed-at | current-health | next-review
~~~

Inventories should answer “Which instances are running digest X?” without manually SSHing into every host. Use labels/registry records/CI/CD inventories or management tooling, never relying on mutable tags as the sole identifier.

### 19.3. Automating revalidation

A strong control system can periodically re-evaluate running digests upon:

- New vulnerability advisories.
- Distro/runtime patches.
- Signature/publisher trust updates.
- Suspicious monitoring alerts.
- Security policy or regulatory updates.

**Never automatically run an unapproved image just to “observe its behavior”** inside a critical environment. If sandbox analysis is required, use isolated infrastructure under strict policy.

## 20. Incident response and rollback when an image is blocked/revoked

### 20.1. When a post-deploy issue is discovered

1. Identify the exact **digest/platform** and affected services.
2. Halt new promotions/rollouts and check artifact quarantine policies.
3. Preserve evidence: logs, provenance, SBOMs, CI audits, registry events, approval history.
4. Assess tokens/secrets/volumes/networks accessible to the image; rotate credentials if exposure is possible.
5. Decide whether to isolate workloads, tighten egress, or drain traffic based on urgency.
6. Build or select a **gate-passed** artifact to patch/roll back.
7. Verify database schema/volume data compatibility with the rollback target.
8. Deploy under control, verifying actual image, health, error rates, and data.
9. Update banned-digest lists and root causes to block reuse.
10. Conduct postmortem and tune policies/pipelines.

### 20.2. Rollbacks are not exempt from review

A previously approved v1 digest may **no longer be safe** at rollback time due to new CVEs or revoked signing keys. Critical rollback processes should:

- Retain one or more artifacts under proper permissions/retention.
- Revalidate rollback candidates before restoring.
- Document configs, secrets, database compatibility, and network policies.
- Test recovery/restores against RTO/RPO.
- Have contingency plans if no version is simultaneously compatible and policy-passing.

Never pick `latest` or a random community image to swap in when a digest is blocked.

### 20.3. Why not wipe all images/volumes upon detecting an incident?

Unscoped system cleanup commands can destroy **user data, rollback artifacts, and forensic evidence**. Incident response must separate investigation/evidence preservation from cleanup performed only after approval.

## 21. Admission checklist for critical environments

### 21.1. Identity and artifact

- [ ] Approved registry/namespace/repository; owner/publisher verified from official sources.
- [ ] Source commit, release tag, and **exact digest** recorded.
- [ ] Index/manifest digest and target deployment platforms identified.
- [ ] Signer key/identity/issuer match policy; signature verifies exact subject.
- [ ] Provenance source/builder/workflow/subject pass gates; attestation origin authenticated.
- [ ] Did not use results from a different tag/platform to approve the current digest.

### 21.2. Security, lifecycle, and legal

- [ ] Valid SBOM matching policy scope, enabling dependency tracing.
- [ ] CVE scan matches exact digest/platform and is fresh; blocking findings resolved.
- [ ] OS/JDK/runtime still supported or covered by a valid exception.
- [ ] Zero real credentials in layers/build logs/metadata.
- [ ] Malware/behavioral review proportional to risk.
- [ ] License review and usage policies satisfied.

### 21.3. Deployment and operations

- [ ] Compose/runtime policy does not grant `privileged`, `SYS_ADMIN`, Docker socket, or unneeded host mounts.
- [ ] Non-root, minimal capabilities, no-new-privileges, read-only/mounts where appropriate.
- [ ] Secrets outside image; network ingress/egress and TLS controlled.
- [ ] CPU/memory/PIDs limits, logging, metrics, health/readiness, and graceful shutdown verified.
- [ ] Smoke/functional tests passed on exact digest; migrations/volume backups and rollback evaluated.
- [ ] Pipeline blocks deploy when evidence is missing or gates FAIL.

### 21.4. Decision and post-audit

- [ ] Owner, approver, policy version, evidence links, and timestamps recorded.
- [ ] Exceptions scoped, time-bound, and paired with compensating controls, never bypassing absolute hard gates.
- [ ] Exact approved digest deployed; containers verified post-rollout.
- [ ] Digest/platform/service inventory ready for incident response.
- [ ] Revalidation triggers defined for CVE, signer/publisher, or policy changes.

**Decision rule:** if any **mandatory** gate is unproven, status is **HOLD or REJECT** per policy; no aggregate score or “popular image” perception can substitute.

## 22. Comprehensive exercise and self-assessment

**Scenario:** A team operates a Spring Boot app on Docker Compose. Image v2 was built with BuildKit and passed smoke tests on a developer laptop. The publisher is an internal group, yet CI uses a personal token to push to the production registry. Compose references `team/api:latest`; the image has an SBOM only for `amd64`, while production includes `arm64`. Last week's CVE report still has an untriaged High finding. The signature was created by a new key not yet added to the organization's trust store. The Dockerfile contains no passwords, yet runtime config mounts the Docker socket to conveniently inspect container status. Release is due this week and the business owner asks: “Can we approve it right now?”

### 22.1. Gaps to recognize

| Indicator | Affected layer | Why it must be addressed |
|---|---|---|
| CI pushes using a personal token | Identity/IAM | Unclear publish rights, rotation, and auditing |
| Uses `latest` tag | Artifact identity | Release can drift |
| SBOM covers only `amd64` | Coverage | Insufficient evidence for ARM |
| Untriaged High CVE | Vulnerability policy | Cannot be treated as passing |
| Signing key absent from trust store | Signature gate | “Has signature” ≠ “trusted” |
| Docker socket mount | Runtime security | Allows controlling the daemon, exceeding normal API needs |
| Smoke test only on developer laptop | Test provenance | Unconfirmed against exact digest/environment config |
| Missing release approval record | Governance | Lacks audit/rollback traceability |

### 22.2. Practice tasks

| Step | Evidence to gather | Question |
|---|---|---|
| 1 | Classify data/service impact | Why is this a critical environment? |
| 2 | Verify publisher, repo, push IAM | Which control does a personal token violate? |
| 3 | Resolve digest/index/platform | Why are mutable tags insufficient? |
| 4 | Verify signature against trust anchor | Why isn't signing with an arbitrary key enough? |
| 5 | Check provenance commit/builder/workflow | What links source to the real image? |
| 6 | SBOM/scan for `amd64` and `arm64` | Why inspect each variant? |
| 7 | Triage High CVE and EOL | When to block vs. request an exception? |
| 8 | Review Compose mounts/capabilities | Why is mounting the Docker socket a red flag? |
| 9 | Test on the digest slated for deploy | Is developer smoke testing enough? |
| 10 | Record HOLD/REJECT/APPROVED with evidence | Who holds approval authority? |
| 11 | Design promotion without rebuilding | How to keep the exact tested artifact? |
| 12 | Plan rollback/revalidation | How does approval change when new CVEs arise? |

### 22.3. Quick check questions

- **Is an image working in development enough to enter production?** No; origin, integrity, security, deployment, and approval evidence are needed.
- **If an image has a digest, is the real publisher known?** Not yet; digests only identify content.
- **Does signing with any new key pass policy?** No; keys/identities must be pre-trusted through formal procedures.
- **Does having provenance JSON guarantee a trusted build?** No; verify signer, builder/source/workflow, and subject.
- **Does an SBOM covering `amd64` prove the `arm64` image is clean?** No; platforms can contain different components.
- **Does “0 Critical” mean no vulnerabilities remain?** No; timing, false negatives, and un-CVE'd risks remain.
- **Can a failed scanner tool count as PASS to avoid delaying a release?** No; missing evidence must HOLD if the gate is mandatory.
- **Are official/verified images exempt from CVE checks?** No; badges do not replace artifact controls.
- **Does an internal registry make every image automatically permitted?** No; trusted publishers and ingest pipelines are required.
- **Can `latest` remain after testing?** Avoid in critical environments; pin the exact approved digest.
- **Can a Compose config mounting the Docker socket be rejected even if the image is signed?** Yes; runtime policy is a separate gate.
- **Does `docker compose config` automatically verify signatures?** No; it only resolves the Compose model.
- **Will rebuilding an image in production from the same source guarantee the same digest as staging?** No; bases/dependencies/toolchains/metadata can differ.
- **Can a High CVE receive an indefinite exception?** No; require owner, expiration, remediation, and risk approval.
- **Do exceptions waive identity/digest mismatches too?** No; certain hard gates can be absolute per policy.
- **Is rolling back to an old image always safe?** No; older images may have new CVEs or schema incompatibilities.
- **Is an approval permanent?** No; it must be revalidated upon events and policy schedules.
- **Which outcome fits when SBOM is missing, signer unverified, or scans incomplete?** HOLD/REJECT per hard gates; never auto-APPROVE.
- **What is the ultimate goal of admission?** Ensure the **specific artifact**, verified and matching the **target environment's** risk profile, deploys only with evidence/approval and ongoing post-audit mechanisms.

**Conclusion:** **Admitting a Docker image into a critical environment is a risk-control decision grounded in multiple mandatory gates**, not the outcome of a single build command, publisher badge, or CVE scan. You must know who published it, which source and CI built it, which digest/platform was verified, whether signatures/provenance/SBOMs fit policy, whether security risks are handled, and whether runtime configs restrict privileges. After APPROVED, promote the exact artifact, retain evidence, verify containers run that digest, and **continuously re-evaluate** upon vulnerabilities, incidents, or trust-origin shifts.

## Official references and foundational standards

- [Docker Docs — Docker Scout](https://docs.docker.com/scout/): viewing SBOMs, CVEs, image security, and policies per tool capabilities.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM attestations via supporting BuildKit/Buildx builds.
- [Docker Docs — Build best practices](https://docs.docker.com/build/building/best-practices/): pinning base images, reproducible builds, and Dockerfile security.
- [Docker Docs — Docker Compose file services](https://docs.docker.com/reference/compose-file/services/): image references, privileges, mounts, security options.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): rendering final models and image references before deploy.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests/indices and digest-addressed objects.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): exchanging/identifying artifacts via registries.
- [Sigstore Cosign — Verify signatures](https://docs.sigstore.dev/cosign/verifying/verify/): verifying signatures with keys/certificate identities per policy.
- [Notary Project / Notation](https://notaryproject.dev/docs/): tooling options and trust models for OCI artifacts.
- [SLSA](https://slsa.dev/): framework for protecting build integrity and provenance.
- [SPDX](https://spdx.dev/) and [CycloneDX](https://cyclonedx.org/): SBOM standards.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): secure SDLC practices and protecting software components.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container threats and countermeasures.

A real-world policy must be calibrated to your Docker Engine/Compose/Buildx versions, registry, signing method, runtime, regulations, and organizational risk tolerance. CLI flag names, signature/attestation support, advisory data, and policy engine capabilities vary across versions. **Never use a sample YAML or self-declared `PASS` string as evidence**: render decisions only when verifiers and authorized reviewers have cross-checked the **exact digest, platform, publisher, builder, environment, and timestamp**.
