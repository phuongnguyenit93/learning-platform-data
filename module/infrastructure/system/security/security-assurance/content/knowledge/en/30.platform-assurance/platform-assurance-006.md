# Image Security in Platform Assurance: Securing Images from Build to Runtime

## 1. What Is Image Security?

In **Platform Assurance**, an *image* primarily refers to an **artifact used to instantiate or run a compute environment**: an OCI container image, a virtual machine (VM) image, a host golden image, or a node/workload image. It is not a graphical picture. An image typically bundles an operating system or runtime components, libraries, dependencies, and the application; all of these become part of the attack surface once deployed.

**Image Security** is the set of controls ensuring we know **where an image was built, what it contains, who created/approved it, whether it has vulnerabilities or embedded secrets, whether it was tampered with in transit, what privileges it is configured to run with, and whether the running image matches the inspected version**.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal goes beyond running a single vulnerability scan. The program must provide **traceable evidence** that security objectives and controls have been evaluated, tied to risk analysis, requirements, testing, auditing, finding remediation, and re-verification across development and operations.

An image scanning “zero Criticals” can still be insecure if:

- It is pulled from an untrusted registry, its signature goes unverified, or its digest was altered.
- It contains tokens, private keys, or sensitive config files inside an earlier layer.
- It uses a malicious dependency or a compromised build process with no CVE known to scanners.
- It runs with root and overly broad host privileges, or launches with an insecure runtime configuration.
- The actual image running on the cluster has a different digest than the scanned/approved one.
- It goes unpatched when new vulnerabilities are disclosed after the build date.

**Learning outcomes:** learners can design baselines, inspect image provenance and contents, triage vulnerabilities in context, establish registry/admission policies, collect build and runtime evidence, manage exceptions, and plan image fixes or replacements.

## 2. Types of Images to Bring into Scope

| Artifact Type | Main Components | Typical Risk Surface | Verification Approach |
|---|---|---|---|
| **OCI/container image** | Filesystem layers, manifest, config, entrypoint | Base image, packages, secrets in layers, privileges, registry origin | Image scan, SBOM, digest, signature, provenance, workload/runtime check |
| **Golden VM image** | OS, packages, agents, base config, sometimes apps | Default accounts, SSH keys, extra services, kernel, hardening, patches | Image build logs, OS inventory, CIS-like baseline, VM boot test |
| **Node image** for clusters | OS, container runtime, agents, node bootstrap | Host config, runtime version, node permissions, credential provisioning | Inspect build pipeline and running nodes, rollout/replacement |
| **Machine snapshot/template** | Disk state from an existing system | Residual credentials, sensitive data, drift from standard image | Scan artifact and inspect snapshot contents/metadata |
| **Image for serverless or jobs** | Container or service-specific runtime package | Dependencies, execution permissions, registry/artifact origin | Verify image, service identity, runtime policy |

Responsibility boundaries also shift: a cloud provider may manage the underlying host of a serverless platform, yet **users still control source/dependencies, app permissions, images, and configs within their deployment scope**. For provider-managed node images, evidence may consist of version/patch policies and node state rather than modifying image internals directly.

### Image, Registry, and Workload Are Not the Same Object

- **Image** is the artifact's contents and metadata.
- **Registry/repository** is the system storing, distributing, enforcing push/pull permissions, and optionally managing retention policies.
- **Workload** is where the image runs with actual identity, privileges, filesystem, networking, secrets, and resources.

Thus, image assurance is only **one part of platform security**. Artifact checks must combine with deployment and runtime policies. A cleanly built image can still yield a dangerous workload if the container is granted host filesystem access or an overly powerful service account.

## 3. Threat Model and Trust Boundaries

A software supply chain can be attacked before an application ever executes. Images traverse multiple systems, each introducing a **trust boundary**.

```mermaid
flowchart LR
    A["Source + dependencies + base image"] --> B["Build runner / image builder"]
    B --> C["Image digest + SBOM + provenance"]
    C --> D["Registry"]
    D --> E["Deploy policy / admission"]
    E --> F["Cluster, VM, or workload runtime"]
    G["Sign/attest identity and key policy"] --> C
    H["Vulnerability + secret + config scanning"] --> C
    I["Inventory / drift / runtime telemetry"] --> F
    C --> J["Evidence / assurance decision"]
    E --> J
    F --> J
```

| Risk | Potential Failure Point | What Must Be Proven |
|---|---|---|
| **Untrusted image** | Registry or base image swapped | Approved source, valid digest and signature/provenance per policy |
| **Exploitable dependency** | OS packages, frameworks, app libraries | Scan/SBOM, version, impact-based triage, and remediation plan |
| **Embedded secrets** | Dockerfile, build args, layers, files deleted in later layers | Proper build secrets; image contains no secrets/credentials |
| **Compromised build pipeline** | CI tokens, runners, unisolated jobs | Build identity, permissions, immutable artifacts, and trusted-origin provenance |
| **Artifact swapped in transit** | Mutable tags, registry misconfiguration | Deploy by approved digest; verify before execution |
| **Over-privileged runtime** | Root/privileged container, capabilities, host mounts | Policy, deployment spec, and actual Pod/VM state |
| **Stale post-scan state** | New CVEs, old base images, unrolled workloads | Re-evaluation, rebuild schedule, inventory of running digests |
| **Lost/deleted evidence** | Registry GC, unretained logs, untraceable builds | Retained metadata, digests, artifacts, retention and access controls |

Before authoring rules, identify assets, attacker capabilities, entry points, impact, and control owners. For instance, a build-tool image might temporarily access dependency-download credentials, whereas an API runtime image must be proven free of those credentials and build tools.

## 4. Security Baseline for Images

A baseline is a testable set of criteria tailored to **image type + risk tier + environment**. The control IDs below are illustrative for study.

| Control ID | Requirement | Minimum Evidence |
|---|---|---|
| `IMG-SRC-01` | Base images and source registries are approved | Registry/repository, digest, allowlist decision, change history |
| `IMG-BUILD-02` | Built via controlled workflow without embedded credentials | Source commit, build identity, Dockerfile/recipe, logs, secret scan |
| `IMG-INVENTORY-03` | Accurate SBOM or package inventory tied to exact image | SBOM + digest, tool version, timestamp, coverage/limitations |
| `IMG-VULN-04` | Vulnerabilities triaged and treated per policy | Digest-bound scan report, finding status, owner, SLA/exception |
| `IMG-INTEGRITY-05` | Image immutably identified and provenance verified | Manifest digest, signature/attestation, and policy verification |
| `IMG-RUNTIME-06` | Workload runs with least privilege | Deployment spec, admission result, running state, runtime policy |
| `IMG-REGISTRY-07` | Push/pull/delete permissions and retention governed | Registry IAM, audit events, policies, and inventory |
| `IMG-LIFECYCLE-08` | Running images updated when new risks emerge | Rebuild/retest, digest rollout, runtime inventory, and aging reports |

To avoid “passing on paper,” express each control as **applicability + observation + decision**. For instance, `IMG-INTEGRITY-05` can require: “All production images in the orders namespace must use a digest and pass signature verification issued by the approved CI identity for the matching repository.” An image signed by just anyone fails this requirement.

### Baselines Are Not One-Size-Fits-All Across Workloads

Development images may include debuggers and compilers; production images generally should exclude unneeded tools. Requirements for containers handling sensitive data differ from isolated demo images. Still, dev environments must never embed real secrets or create cross-contamination paths into production via shared registries/pipelines.

## 5. Base Image Provenance and Management

A **base image** brings OS packages, runtimes, CA trust stores, timezones, shells, and utilities. Base selection affects attack surface and patchability.

Selection criteria:

1. **Source:** publisher, repository, registry, or distribution approved by the organization, with clear patch channels and support lifecycles.
2. **Minimality:** includes only needed runtime components without breaking mandatory patching or observability.
3. **Patchability:** clear version, rebuild date, and patch delivery; avoid end-of-support base images.
4. **Architecture:** `amd64`, `arm64`, or required deployment variants; inspect the exact manifest for the target execution architecture.
5. **Artifact identity:** record digest and source details rather than only a reassignable tag.
6. **Licensing and compliance:** inventory licenses/dependencies if policy requires.

**Tag vs. digest:**

```text
registry.example.test/team/order-api:1.8.0
registry.example.test/team/order-api@sha256:<sha256-digest>
```

Tags like `:1.8.0` are human-friendly but commonly **mutable**. A digest identifies a specific manifest or index and is the proper identifier for immutable verification. For multi-architecture images, a digest may point to an **OCI image index**; the runtime selects a platform-specific manifest. Record which architectures were scanned and which digest is running.

**A digest does not prove an image is secure.** It only identifies contents and prevents silent swaps relative to the chosen digest. Trusting the publisher requires verifying signatures/provenance, build policies, and approval workflows.

### Rules to Avoid Relying on “latest”

In production, avoid `latest` as the sole release identifier. A sound workflow:

- Resolve the base image to an approved digest at build time.
- Scan both base and output images; retain SBOMs and source revisions.
- Rebuild periodically when patches release (even if application code has not changed).
- Update to new digests after testing and review; deploy by digest.

Do not pin a digest and ignore it for months: **pinning increases determinism**, not a replacement for an update strategy.

## 6. Secure Dockerfiles: Multi-Stage Java Example

The example below builds a Java application into a JAR with Maven and packages it in a separate runtime image. It illustrates key practices rather than a copy-paste Dockerfile for every project.

```dockerfile
# Learning example; in production replace bases with approved digests.
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml ./
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app

# Do not run the application as root unless genuinely necessary.
RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --home-dir /app appuser

COPY --from=build --chown=appuser:appgroup \
    /src/target/app.jar /app/app.jar

USER appuser
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Assumptions to know:** this example assumes `mvn package` outputs `target/app.jar` and the runtime base includes `groupadd`/`useradd`. JAR names, packaging plugins, user creation commands, and filesystems vary across projects and base images. `-DskipTests` is used here strictly in the **illustrative packaging step**; in real pipelines tests must execute in a mandatory separate job with evidence, never skipped via this flag. Do not treat `EXPOSE 8080` as a firewall restriction.

### Why Do Multi-Stage Builds Help Security?

- The build image holds compilers, Maven, and caches; the runtime image leaves those build tools behind.
- Smaller runtime images typically reduce packages requiring patches and scanner noise, though **smaller does not automatically mean more secure**.
- Running non-root inside the container reduces some compromise impact, yet does not address service account permissions, Linux capabilities, privileged mode, or kernel/runtime flaws.
- Build artifacts are copied from an earlier stage; ensure the build stage cannot be poisoned and dependencies are governed.

### Dockerfile Practice Checklist

| Practice | Why | What Must Be Verified |
|---|---|---|
| Use approved base, pin digest | Reduces uncontrolled base image changes | Manifest digest, source, approval policy |
| Multi-stage, minimal tools | Shrinks runtime attack surface | Runtime filesystem free of build tools/credentials |
| Run non-root | Limits process privileges | Image `USER` and actual runtime UID/GID |
| Never store secrets in `ARG`/`ENV` or `COPY` | Secrets linger in layers/history/metadata | Secret scan across **entire image and build outputs** |
| Restrict build context files | Avoid copying `.git`, keys, local configs | `.dockerignore`, source tree, and image layer inspection |
| Check dependencies and OS packages | Reduce vulnerable components | SBOM, scanner, triage, rebuild |
| Omit unneeded packages | Reduce attack surface and maintenance load | Package inventory and update workflow |
| Set appropriate file permissions | Prevent unauthorized edits and runtime errors | Actual permissions, `readOnlyRootFilesystem` if applicable |

An appropriate `.dockerignore` depends on project layout:

```gitignore
.git
.idea
.vscode
.env
*.pem
*.key
target/
node_modules/
secrets/
```

`.dockerignore` reduces data entering the build context; it does **not** replace secret scanning and build-credential governance. Never store secrets in repository files assuming Docker build exclusions keep them safe.

### Proper Build Secrets

When a builder needs a token to fetch private dependencies, prefer **controlled, short-lived secret mounts/credential injection** supported by the build system; never pass passwords in Dockerfile `ENV` or `ARG`, and never `COPY` credentials and delete them in a later layer. Data written to earlier layers or build logs can still be recovered even if absent from the final filesystem.

For VM/golden images, the same principle applies: never bake SSH private keys, API tokens, user passwords, or reusable machine identities into templates. Bootstrapping should provision identities/secrets at deployment time per policy, and images must be scrubbed of sensitive traces before publishing.

## 7. Software Bill of Materials (SBOM) and Component Inventory

An **SBOM** is a structured inventory of an artifact's software components: OS packages, application libraries, dependencies, versions, relationships, and metadata. Common formats include SPDX and CycloneDX; choose formats matching tooling, exchange needs, and required verification detail.

SBOMs help answer:

- Which Java, OpenSSL, glibc, or application library versions are inside this image?
- Are any packages EOL or dependent on components with disclosed CVEs?
- When a new dependency flaw emerges, which image digests are affected?
- After a rebuild, was the vulnerable component actually replaced in the **output image**?

**An SBOM is not a certificate of “zero vulnerabilities.”** Inventories may miss runtime-downloaded dependencies, statically linked code, unrecognized binaries, or components outside the image. Record tool/version, analysis strategy, scope, and unidentified components.

### 7.1. Generating an SBOM on the Final Artifact

Example command in an authorized environment assuming tooling and image read access:

```bash
# Replace placeholder <digest> with the actual manifest/image digest.
syft registry.example.test/team/order-api@sha256:<digest> \
  -o spdx-json=sbom.spdx.json
```

This is a **directional syntax example**, not a literal command to run with `<digest>`. Check tool syntax against the deployed version. In PowerShell, escaping and redirection may differ. Generate/verify SBOMs against the **built and pushed image**, not solely the source repository, as runtime images may differ from source dependencies.

An evidence record might store:

```yaml
sbom:
  artifact_digest: "sha256:<actual-manifest-digest>"
  format: SPDX-JSON
  generated_by: "syft/<recorded-version>"
  generated_at: "<timestamp-in-UTC>"
  file: sbom.spdx.json
  inventory_limitations:
    - "Runtime-downloaded plugins not included"
```

Values above are placeholders. If an application downloads plugins or models dynamically at runtime, track them as separate inventory components; a build-time image SBOM does not capture post-deployment additions.

### 7.2. Binding SBOMs to Digests

An SBOM generated yesterday for tag `order-api:1.8.0` may no longer match today if the tag was repointed. Record the **subject digest**, image architecture, build ID, and SBOM provenance; attach or sign attestations per supply-chain workflow. Never treat an SBOM for one digest as evidence for another digest sharing the same tag.

## 8. Vulnerability Scanning and Contextual Finding Triage

A **vulnerability scanner** compares packages/versions, metadata, and vulnerability feeds to flag potentially affected components. Scanners may also check configs or secrets depending on the tool. Treat results as **signals requiring verification**, never as standalone proof of exploitability.

### 8.1. Scan the Right Artifact at the Right Time

| Timing | Question | Reason |
|---|---|---|
| Base image selection | Does the base carry critical issues or EOL status? | Avoid inheriting risk upfront |
| During PR/build | Do code/dependency changes introduce new issues? | Fast developer feedback |
| After final build/push | What does the actual artifact contain? | Do not rely solely on source or intermediate stages |
| Pre-deployment | Does the target digest satisfy current policy? | Tags or images may change post-scan |
| Scheduled post-deploy | Do new CVEs or threat intel affect running digests? | Risk state changes over time |
| Post-rebuild/retest | Has the new image removed the flaw and actually deployed? | “Fixed in source” does not prove runtime updated |

Example command scanning a registry artifact:

```bash
grype registry.example.test/team/order-api@sha256:<digest> \
  -o json > vulnerabilities.json
```

This illustrative command depends on tooling and registry permissions. **Any evidence report must record the vulnerability database update timestamp**: scan outputs change as CVE feeds and package-impact advisories update.

### 8.2. Severity, Reachability, and Exploitability

A vulnerability record may list CVE, package, installed version, fixed version, advisory source, and severity. Feed severity differs from **workload remediation priority**.

During triage, evaluate:

1. **Right component?** Did the scanner accurately recognize version, distro, packaging, architecture, and backported patches?
2. **Present in the running image?** Sometimes findings exist only in build stages, caches, or artifacts excluded from runtime.
3. **Is vulnerable code invoked?** Reachability evidence aids prioritization, though lacking proof of reachability does not mean zero risk.
4. **Exploitation preconditions?** Does it require network access, authentication, interactive rights, vulnerable configuration, or untrusted data?
5. **Exposure surface?** Internet-facing, internal, isolated worker, and under what runtime privileges?
6. **Is a fix/update path available?** Package update, base image update, runtime update, dropping dependency, or temporary mitigation.
7. **Active exploitation signals?** If the organization has credible threat intel, record source and timestamp to aid prioritization.

**Do not dismiss a finding solely because no public exploit exists or the image runs non-root.** Conversely, you need not block every high-scoring CVE without evaluating applicability and approved risk-exception processes.

### 8.3. Distinguishing TP, FP, Inconclusive, and Accepted Risk

| Status | Meaning | Action |
|---|---|---|
| **True positive** | Affected package/binary is actually present in the inspected artifact | Assess risk, fix/rebuild, or apply compensating controls |
| **False positive** | Specific evidence proves scanner misidentified version/impact per advisory | Link proof, rule/source, reviewer |
| **Inconclusive** | Insufficient data to confirm package/version or image path | Gather SBOM, metadata, image layers, or advisory details |
| **Not applicable** | Control does not apply to the defined artifact/asset type | Record rationale per baseline |
| **Accepted risk** | Risk persists yet is conditionally accepted by authorized approver | Owner, compensating controls, expiry, and review trigger |
| **Verified fixed** | Rebuilt and scanned new image; defect absent and rollout verified | Retain old/new digests and runtime evidence |

**False positive does not mean “no fix exists.”** An image still containing a vulnerable library with no available patch must follow risk treatment/acceptance, never be relabeled FP.

### 8.4. Do Not Overlook Secrets, Malware, and Licensing

CVE-based vulnerability scanners typically **miss** credentials copied into layers, custom malware, or licensing issues. Run separate checks such as secret scanning across source/build/images, dependency-source policies, anomalous-package checks, and license checks when required. Scans failing due to missing permissions or unsupported formats must never be logged as “pass.”

## 9. Image Signing, Provenance, and Attestation

An **image signature** proves a signing principal endorsed or attested a **digest** under a specific cryptographic scheme. **Provenance/attestation** records statements about the build process: source revision, builder identity, materials, parameters, timestamps, and output artifacts. Standards/ecosystems such as OCI, in-toto, and SLSA provide related concepts or formats, yet proper use depends on organization-specific verification policies.

### 9.1. Signatures Do Not Automatically Prove “Secure”

Suppose a malicious library is injected before build, and a valid pipeline subsequently signs the digest. The signature verifies **who signed which artifact**, not that the library is safe. Similarly, trustworthy provenance proves declared steps and builder identity up to the system's assurance level, not that code is bug-free.

A policy typically verifies multiple factors together:

- **Artifact identity:** digest matches the exact item being deployed.
- **Signer/builder identity:** belongs to the organization or approved source.
- **Repository/source:** matches approved repo, branch/ref, and commit per deployment policy.
- **Build workflow:** originated from an accepted builder/method, not an arbitrary runner.
- **Attestation claims:** subject digest, materials, and required verification steps if present.
- **Verification material:** certificates/keys/trust anchors plus expiration, revocation, and audit events per mechanism.

### 9.2. Signature Verification Example with Key-Based Policy

In an environment configured with `cosign` and **trusted public keys distributed via controlled channels**:

```bash
cosign verify \
  --key trusted-image-signing.pub \
  registry.example.test/team/order-api@sha256:<digest>
```

Illustrative command only: replace `<digest>` with an actual digest and verify CLI usage for the deployed version. Use only public keys fetched from **authenticated sources**; if an attacker can swap both the image and the verification public key, signature checks establish no trust root. For keyless signing, policy must also verify allowed identity/issuer and transparency/certificate records per deployment mechanism.

### 9.3. Provenance and SBOM Attestation

A pipeline can bind multiple evidence artifacts to a single digest:

```text
registry.example.test/team/order-api@sha256:<digest>
  ├─ vulnerability-scan.json    (scanner/database/time)
  ├─ sbom.spdx.json             (package inventory)
  ├─ provenance.attestation     (source commit + builder + materials)
  └─ image signature            (approved signer / certificate identity)
```

Files or attestations must bind to the **exact subject digest**. Know **who** signed the artifact, whether an approved builder produced it, and whether it changed after passing policy. If someone can push a tag without permission to sign with the approved identity, admission policy can block the non-compliant artifact.

## 10. Registry Security and Image Distribution

A registry is not merely file storage. It is an **intermediary trust point** between build and runtime with privileges to upload, pull, retag, delete, and manage metadata/attestations.

### 10.1. Controls to Assess

| Control | Question | Evidence |
|---|---|---|
| **Repository allowlist** | Which registries/namespaces are permitted sources? | Admission policy, build config, repo list |
| **Authentication/authorization** | Who can pull/push/delete/retag? | IAM, service identities, registry RBAC |
| **Credential lifecycle** | Do CI and clusters use short-lived credentials or secure auth? | Auth method, scope, rotation/revocation policy |
| **Transport security** | Is the registry accessed over TLS with managed trust stores? | Endpoint config, client settings |
| **Tag immutability** | Can release tags be overwritten? | Registry policy and audit events |
| **Image retention** | Are digests/attestations needed for rollback, audits, or incidents still retrievable? | Retention rules, artifact inventory |
| **Auditing** | Are pushes/deletes/policy changes and principals logged? | Registry events, log destination, retention |
| **Replication/mirrors** | Do mirrors preserve exact digests and verifiable metadata? | Digest comparison, sync workflow, signature checks |

Registries vary in built-in protections. If a tag is overwritten, logging only “deployed version 1.8” cannot reconstruct the exact artifact; **digests in deployment records** link to the scanned build.

### 10.2. Preventing Pull/Push Credential Exposure

Never embed registry passwords in Dockerfiles, image configs, logged environment variables, or public manifests. Prefer narrow-scoped workload identities or CI identities. Cluster pull credentials should not hold push rights; image deletion rights should be separated from read rights. In multi-tenant registries, inspect isolation across team repositories.

### 10.3. Image Retention and Investigation

Garbage collection may prune older images after a tag moves, while incident response or rollbacks still need that digest. Balance retention costs against audit, recovery, and legal requirements. If old images cannot be kept, at minimum retain manifests/metadata, SBOMs, provenance, and properly sourced scan reports—recognizing **metadata cannot fully replace original artifacts** for reconstruction or forensics.

## 11. Secure Deployment: Policy, Admission, and Runtime

Even an image with valid provenance can be misused. Before a workload runs, the platform must check **artifact identity and deployment security posture**.

### 11.1. Admission-Time Checks

For Kubernetes, admission controllers or policy engines can validate requests before workloads are created/updated:

1. Image originates from an allowed registry/repository.
2. Image is referenced by **digest**, not merely a mutable tag.
3. Signature or attestation is valid and bound to that exact digest.
4. Source/builder/signer identity matches rules, not just “any signature present.”
5. Scan/risk decisions remain valid under policy, including approved exceptions.
6. Pod/Deployment does not request banned settings like `privileged: true` or dangerous `hostPath` mounts.

**Note the check-time boundary:** admission evaluates requests sent to the API server against policy state at that moment. It does not ensure images were rescanned after new CVEs, detect all runtime behavior, or automatically remove images already running before policy activation. Reassessment and inventory of existing workloads are still needed.

### 11.2. Example Least-Privilege Deployment

The partial config below is illustrative. Replace `<verified-64-hex-digest>` with a real digest before use; adapt Kubernetes settings, filesystems, and registry auth to the application and cluster:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      securityContext:
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.test/team/order-api@sha256:<verified-64-hex-digest>
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          ports:
            - containerPort: 8080
          volumeMounts:
            - name: temporary
              mountPath: /tmp
      volumes:
        - name: temporary
          emptyDir: {}
```

**This is not a complete production configuration.** Test application compatibility with a read-only root filesystem and `/tmp`, add explicit `runAsUser`/`runAsGroup` if needed, resource requests/limits, probes, NetworkPolicies, and a least-privilege `serviceAccountName`. `emptyDir` is writable and Pod-scoped; persistent storage needs tailored volumes and permissions. Image admission rules and runtime rules complement rather than replace one another.

### 11.3. Distinguishing Declared Image from Running Image

In Kubernetes, compare:

- **Desired image:** what repository/tag/digest does the Deployment/Pod template specify?
- **Resolved/running image:** what `imageID` and digest does the container runtime report post-pull?
- **Policy evaluation:** is that digest backed by scan/signature/approval evidence?
- **Runtime settings:** do effective UID, capabilities, mounts, seccomp, service account, and network permissions meet baseline?

Example observation commands in an authorized namespace:

```bash
kubectl -n orders get deploy order-api -o yaml
kubectl -n orders get pods -l app=order-api -o json
```

Pod JSON typically includes `spec.containers[].image` and `status.containerStatuses[].imageID`. `imageID` formatting depends on the container runtime; do not assume it always identically matches the source OCI index digest. For multi-architecture images, registry index digests and per-platform manifest digests differ; correlate their exact relationship.

**Key takeaway:** running `kubectl get deploy` shows rollout intent, not that all Pods have switched to the new image. Inspect rollout status, actual Pods, old ReplicaSets, and other in-scope workloads/Jobs.

## 12. VMs and Golden Images: What Container Scans Miss

For VMs/golden images, an image can include **the entire OS filesystem, packages, systemd services, network config, local accounts, and agents**. Controls must therefore extend beyond CVEs.

### 12.1. Golden Image Creation Workflow

1. Select a **trusted base OS image**, recording publisher, version, image ID, and timestamp.
2. Apply the hardening baseline matching the OS and machine purpose.
3. Install only required agents/workloads; strip unused services/packages.
4. Apply security updates and inspect SSH/RDP, host firewall, auditing, and logging configs.
5. Scrub credentials, machine identities, and build artifacts disallowed in templates.
6. Scan for vulnerabilities/secrets/configs; record evidence and exceptions.
7. **Boot a test VM from the image** to verify bootstrapping, permissions, agents, and connectivity.
8. Publish an immutable image version/ID via the service mechanism; deploy by approved version.
9. Track running instances to confirm they use the right image, replacing/patching as needed.

An image clean at build time can experience **runtime drift** on VMs launched months ago: individual package upgrades, altered credentials, or inactive agents. Golden image verification must link to **fleet patch/compliance monitoring**.

### 12.2. Hardening Is Not CVE Scanning

| Area | Practical Questions |
|---|---|
| Accounts / authentication | Are default users, shared passwords, or leftover SSH keys present? |
| OS services | Are unneeded services enabled/listening? |
| Access control | Are SSH/RDP, sudo, local policies, and host firewalls appropriate? |
| Logging / audit | Are admin, auth, and config-change events recorded? |
| Updates | Are kernels/agents/runtimes patched, with needed reboot or restart plans? |
| Image cleanliness | Are user data, secrets, token caches, or dump files left behind? |
| Boot/restore | Do new instances boot cleanly from the image and enroll in configuration management? |

If the cloud provider manages node images, verify **release/version, update schedules, and node pool state**, rather than assuming users can directly edit provider-maintained images.

## 13. Illustrating Assurance Workflow for a Java API Image

### 13.1. Scenario

A development team builds `order-api` from hypothetical commit `abc123`. The image uses an approved JRE base, builds in CI, pushes to an internal registry, and deploys to namespace `orders`. Security requirement:

> **`IMG-PROD-01`:** Production workloads may run only images identified by digest in an approved repository, built and signed by a trusted CI workflow, and scanned and triaged per current policy.

Second requirement:

> **`IMG-RUNTIME-02`:** API workloads run non-root, non-privileged, without host filesystem mounts outside approved exceptions, and using a least-privilege service identity.

These two requirements draw from **different evidence sources**: the first needs supply-chain evidence; the second needs configuration and runtime-state verification.

### 13.2. Cross-Checked Verification Steps

| Step | Expected | Evidence |
|---|---|---|
| Build | From approved source commit and base | Commit ID, runner/builder identity, build log |
| Package/SBOM | Inventory for final image matching digest | SBOM, package inventory, and tool version |
| Scan | No unaddressed findings above threshold | Scan report, policy, decision/exception |
| Sign/attest | Exact subject digest and authorized CI identity | Signature verification and provenance |
| Push | Valid registry/repository, digest unaltered | Registry event, manifest digest |
| Deploy | Deployment references approved digest | Manifest/PR/deploy event |
| Admission | Policy denies non-compliant images | Admission result, policy revision |
| Runtime | Running image ID maps to verified artifact cleanly | Pod status, rollout, runtime security settings |
| Recheck | Running digests re-evaluated when new CVE info arrives | Scheduled scans, inventory, triage |

Never test admission by pushing untrusted images to production. Use an **authorized test namespace or cluster** with a harmless, improperly signed artifact, verify the policy blocks it, and inspect the event without disrupting live workloads.

### 13.3. Failure Case: Valid Signature Yet Wrong Build

Suppose the registry holds two manifests:

```text
order-api:1.8.0 → sha256:AAAA...   (tested build)
order-api:1.8.0 → sha256:BBBB...   (repointed tag later)
```

`AAAA...`/`BBBB...` simply denote two distinct digests, not real SHA-256 values. If Deployment keeps `:1.8.0`, the team risks rolling out image B while filing build A's scan/signature reports as evidence. Checks must verify the actual digest against policy; **A**'s valid signature does not certify **B**.

**Similarly:** a trusted signer might sign image B as well. If policy requires B to come from an approved commit/branch/workflow and provenance does not match, the image must still be blocked or held for review. Hence **verifying signer + provenance + digest + policy** beats “signature exists = pass.”

### 13.4. Post-Finding Remediation

Suppose B contains a policy-critical dependency flaw. The team must:

1. Confirm the finding's exact package/version, digest, and available fix data.
2. Check whether image B actually runs in any workload; determine timing and scope.
3. Update the dependency or base and rebuild; never manually patch a running container's filesystem and call the image fixed.
4. Rescan new image `sha256:CCCC...`, generating a new SBOM and provenance evidence.
5. Sign/attest the new digest via the authorized pipeline, roll out, and verify Pods switched to the new digest.
6. Retain tickets, commits, run IDs, before/after scan evidence, and retest criteria.

If no patch exists, apply an authorized risk decision: reduce privileges, segment the network, disable vulnerable functionality, or limit exposure contextually; set a review date. Never relabel a finding FP solely because no fix exists.

## 14. Evidence Package: Proving the Chain from Image to Runtime

Good evidence is not a scanner dashboard screenshot. It is a **record with defined provenance, targets, and checks**, allowing a reviewer to trace code through artifact to runtime.

### 14.1. Recommended Components

| Component | Key Fields | Role |
|---|---|---|
| **Image identity** | Registry, repository, digest, architecture, build-time tag | Identifies the evaluated artifact |
| **Build metadata** | Commit, CI job, builder identity, base digest, tool versions, timestamp | Traces origin and build conditions |
| **SBOM** | Subject digest, format, generator, output | Shows package inventory and limits |
| **Scan report** | Subject digest, scanner/DB timestamp, findings, verdict | Assesses component risk |
| **Signature/provenance** | Subject digest, signer/builder identity, verification outcome | Verifies origin per trust policy |
| **Registry metadata** | Push event, permissions, retention, revision | Proves distribution and artifact control |
| **Deployment evidence** | GitOps/manifest, desired digest, approval, policy revision | Proves deployment decision |
| **Runtime evidence** | Pod/VM ID, resolved image identity, security context, timestamp | Proves what is actually executing |
| **Triage/remediation** | Finding ID, owner, classification, exception, fix, retest | Closes the control and decision loop |
| **Coverage** | Unscanned clusters, namespaces, architectures, environments | Bounds the conclusion |

### 14.2. Example Manifest

```yaml
evidence_id: IMG-EV-DEMO-006
service: SECURITY_SECURITY_ASSURANCE
control_ids:
  - IMG-PROD-01
  - IMG-RUNTIME-02
collected_at: "2026-11-28T04:30:00Z"
artifact:
  repository: registry.example.test/team/order-api
  digest: "sha256:<actual-sha256-digest>"
  architecture: linux/amd64
  source_commit: example-commit-abc123
build:
  workflow: approved-image-build
  run_id: CI-EXAMPLE-204
  builder_identity: approved-builder-identity
  base_digest: "sha256:<approved-base-digest>"
checks:
  sbom: artifacts/sbom.spdx.json
  vulnerability_scan: artifacts/vulnerability-scan.json
  secret_scan: artifacts/secret-scan.json
  signature_verification: artifacts/verify-signature.json
  provenance_verification: artifacts/verify-provenance.json
deployment:
  environment: staging
  namespace: orders
  workload: order-api
  desired_digest: "sha256:<actual-sha256-digest>"
  observed_image_ref: artifacts/pod-images-redacted.json
  admission_result: approved-by-policy
  admission_policy_revision: policy-example-r6
assessment:
  classification: passed_for_tested_scope
  reviewer: security-assurance-reviewer
limits:
  - "Only selected staging namespace and linux/amd64 checked"
```

This template is **illustrative, not real evidence**. Statuses like `approved-by-policy` and `passed_for_tested_scope` may be used only when actual checks support them. All digest placeholders, timestamps, and identities must be replaced with collected data; never sign a manifest with dummy values as evidence.

### 14.3. Suggested Storage Structure

```text
image-assurance/
  run-manifest.yml
  image-identity.json
  build-provenance.json
  sbom.spdx.json
  vulnerability-scan.json
  secret-scan.json
  signature-verification.json
  admission-policy-result.json
  deployed-workloads-redacted.json
  findings-and-decisions.md
  retest-summary.md
  checksums.sha256
```

When computing checksums, record **which files were hashed and which were redacted**. A hash proves file consistency against a reference, not that the creator or all internal data is valid. The evidence store requires proper access controls, auditing, and retention; avoid exposing registry credentials, CI tokens, private signing keys, sensitive internal details, or secret-bearing logs.

## 15. CI/CD Quality Gates and Policy Management

A sound pipeline blocks pushing or deploying images lacking sufficient evidence **without masking failed check states**.

### 15.1. Reference Flow

```text
1. Check out selected commit; verify repo and build identity.
2. Check source, dependencies, and Dockerfile/VM recipe configuration.
3. Build artifact in a controlled environment without embedding secrets.
4. Determine final image digest; record base and architecture.
5. Generate SBOM, secret scan, vulnerability scan, and evaluate policy.
6. Triage new findings; remediate or record valid exception decision.
7. Generate provenance/attestation and sign digest with approved identity.
8. Publish to registry; verify signature and subject digest post-push.
9. Deploy by digest, enforcing admission and runtime policies.
10. Reconcile running images, coverage, rollout, and runtime settings.
11. Archive evidence package, schedule rescans, and track image aging.
```

### 15.2. Quality Gate Statuses

| Status | Meaning | Handling |
|---|---|---|
| **PASS** | Mandatory controls hold valid evidence within scope | Can proceed per change policy |
| **FAIL** | Confirmed, untreated policy violation | Block or escalate per rules |
| **PENDING_REVIEW** | Findings untriaged or awaiting approval | Never auto-convert to PASS |
| **INCOMPLETE** | Scanner, registry, attestation, or runtime check failed to run | Report execution error; fix missing evidence |
| **EXCEPTION_APPROVED** | Real violation conditionally accepted and currently valid | Track scope, owner, expiry, and review triggers |

**Do not equate a failed scanner with “0 vulnerabilities.”** For instance, if a job loses registry pull rights or fails to fetch the vulnerability database, that is **INCOMPLETE**, not a clean image.

### 15.3. Policy Revision and Assessment Validity

Every report must log the **policy version** and decision timestamp. An image that once passed a gate can fail later when vulnerability feeds, signer rules, or security baselines update. That does not mean the artifact mutated; **the evaluation context changed**. Maintain a risk-based re-evaluation schedule and mechanisms to revoke deployment eligibility when needed.

## 16. Image Lifecycle: Patching, Exceptions, Rebuilds, and Rollbacks

Images do not exist independently of runtime: when an OS package or framework develops a new flaw, older images still carry risk even if source code never changed. Therefore **continuous image assurance** is required.

### 16.1. Rebuilding vs. In-Container Updates

- **Rebuild image:** pull updated base/dependencies, build a new artifact, scan, sign, and release a new digest.
- **Rollout:** transition workloads to the new digest, verifying behavior and runtime policies.
- **Patching directly inside a running container:** diverges runtime state from signed artifacts, resists reproducibility, and disappears on container recreation. Never use it as a standard fix workflow for immutable containers.
- **Rollback:** reverting to a previously tested digest during an operational issue must weigh the older image's CVEs/risk; rolling back to an exploitable image may require a temporary risk decision.

For VMs, in-place patching may be a valid operational strategy depending on the organization; however, base templates and fleet instances must both be checked so templates are not patched while live machines remain unpatched.

### 16.2. Example Response to a New CVE

Suppose a trusted feed issues an advisory affecting a package in the base image. Workflow:

1. Locate **every digest** containing that package/version via SBOM/inventory, not just the latest image.
2. Map affected digests to namespaces/clusters, VMs/nodes, or environments in use.
3. Verify advisory applicability, exploitation preconditions, and exposure scope.
4. Identify the fix/new base, rebuild, and re-run tests/scans.
5. Verify signer/provenance and deploy the fix by digest.
6. Verify rollout so no target workloads remain on the risky digest, or document why any remain.
7. Store before/after evidence and review schedules for instances that cannot be fixed immediately.

This is why **SBOMs must link to runtime inventory**. “Fixed CVE in repo” does not prove every Pod and VM in the system updated.

### 16.3. Accountable Exceptions

A finding that cannot be fixed immediately may require **risk acceptance** or compensating measures. The exception record should state:

```yaml
exception_id: IMG-EXAMPLE-EX-042
finding_id: IMG-EXAMPLE-VULN-017
affected_image_digest: "sha256:<actual-digest>"
scope:
  environment: staging
  workload: order-api
reason: "No compatible patched dependency available"
risk_owner: example-risk-owner
approved_by: authorized-security-approver
compensating_controls:
  - "Restricted ingress and service identity"
  - "Additional runtime monitoring"
expires_at: "2026-12-15T00:00:00Z"
review_triggers:
  - "Patched dependency released"
  - "Exposure or privilege changes"
  - "Evidence of exploitation becomes available"
```

All values are synthetic. Bind exceptions to specific **digests, findings, environments, and workloads** rather than disabling a rule across an entire registry forever. A new image version or changed access path may trigger re-review even before expiration.

## 17. Roles, KPIs, and Detecting Assurance Gaps

Image assurance requires multiple teams working together:

| Role | Core Responsibility |
|---|---|
| **Developer / application owner** | App dependencies, Dockerfiles, tests, runtime needs, and fixing issues |
| **Platform team** | Base image catalog, VM golden images, registries, admission policies, runtime baselines |
| **DevSecOps / CI owner** | Build runners, secret handling, signing/provenance, scanning, artifact governance, and quality gates |
| **Security Assurance / AppSec** | Security controls, critical triage, evidence completeness, policy and exception checks |
| **Risk owner** | Residual risk acceptance within authority, compensating controls, review deadlines |
| **Operations / SRE** | Runtime inventory, rollouts, incident response, patching, and verifying running digests |
| **Audit / compliance** | Inspecting traceability and scope of evidence/decisions |

### 17.1. Metrics to Track

| KPI | Calculation / Reading | Pitfall to Avoid |
|---|---|---|
| **Image inventory coverage** | Share of running digests/images identified in inventory | Confusing tag count with actual unique images |
| **Attestation verification coverage** | Share of in-scope artifacts passing signer/provenance policy | “Signed” does not mean authorized identity |
| **Scan freshness** | Age of latest scan vs. required cadence | Fresh scan with stale vulnerability DB still misses flaws |
| **Critical finding backlog** | Confirmed unaddressed findings by risk threshold | Counting duplicates across images as independent bugs |
| **Time to remediate** | From confirmation until the fixed image runs and passes retest | Measuring only PR merge time |
| **Outdated running images** | Workloads running superseded or EOL digests | Old digests may have valid exceptions; track owners |
| **Policy exceptions overdue** | Expired or due-for-review exceptions | Equating accepted risk with false positives |
| **Running digest mismatch** | Workloads running unapproved digests | Inspecting only desired deployment specs |
| **Evidence completeness** | Runs/findings with source, digest, scan, signer, deploy, owner, and retest | Populated fields with inaccurate data still fail |

### 17.2. Coverage Calculation Example

Suppose inventory records **120 running containers** across managed namespaces. 105 containers have resolved digests and valid image-assurance evidence under current policy; 10 containers lack digest visibility due to telemetry permissions; 5 containers have digests yet lack evaluation.

\[
\text{Instance coverage}=\frac{105}{120}\times100\%=87.5\%
\]

Report: **105/120 running containers hold valid evidence, 10 lack data, and 5 remain unassessed**. Never call 87.5% “cluster security level”; it is **evidence coverage** over the defined set. If measuring by **unique digests**, track a separate denominator because multiple Pods can share one image.

### 17.3. Commonly Missed Coverage Gaps

- Containers running digests pulled before admission policies took effect.
- Short-lived Jobs, CronJobs, init containers, sidecars, and ephemeral workloads omitted from steady-state inventory.
- Node pools with different CPU architectures pulling different manifests for multi-arch images.
- VM/golden images outside container registries skipped by OCI scanners.
- Clusters, namespaces, regions, or registry mirrors not yet onboarded.
- Tools losing manifest/SBOM read permissions or signature checks failing to run.
- Workloads pulling runtime artifacts not covered by the image SBOM.

For each gap, record **owner, impact, coverage-expansion plan, and assessment status**. Never count unassessed items as PASS.

## 18. Hands-On Exercise: Building Image Assurance Evidence for a Java API

**Context:** the team is given a test Java app repository, Dockerfile, CI test pipeline, staging registry, and observable staging Kubernetes namespace. Goal: prepare the image for deployment per `IMG-PROD-01` and `IMG-RUNTIME-02`. Never use real credentials or touch production.

### 18.1. Tasks

1. **Build threat model:** identify trust boundaries from source, builder, and registry to runtime, plus the top three risks.
2. **Identify base:** record registry, publisher, version, digest, support lifecycle, and CPU architecture assumptions.
3. **Review Dockerfile:** identify extra tools, execution user, layers that could retain secrets, build context, and attack-surface reductions.
4. **Build safely:** use an approved base, run app tests in the proper pipeline job; record commit, CI run, and final artifact digest.
5. **Generate SBOM:** link package inventory to digest; record tool and detection limits.
6. **Scan vulnerabilities and secrets:** classify one finding as `TP/FP/inconclusive`, describing impact and action.
7. **Verify provenance:** generate or verify signature/attestation via authorized mechanism; state allowed signers and checked claims.
8. **Deploy by digest:** use staging admission policy; never bypass rules if a test is denied.
9. **Inspect workload:** compare desired image, running image identity, UID, capabilities, filesystem, and service identity.
10. **Run a safe denial test:** in a test cluster, submit a Deployment with an under-evidenced image and verify policy rejects it; never send risky images to production.
11. **Simulate a new flaw:** flag a package requiring an upgrade; walk through rebuild–rescan–sign–rollout–retest.
12. **Archive evidence package:** manifest, scans, SBOM, signature/provenance verification, admission result, Pod state, ticket, and limits.

### 18.2. Worksheet

```markdown
# Image Assurance Worksheet

Service / owner / environment:
Source repository / commit:
Approved builder identity / CI run:
Base image source / digest / architecture:
Final image repository / tag / digest:

Control IDs / policy revision:
SBOM format / tool version / subject digest:
Vulnerability findings / scan database timestamp:
Secret scanning result and limitations:
Signature / provenance policy:
Verification results and signer identity:
Registry permissions and retention:

Desired deployment image:
Observed running image identity:
Workload security context / service identity:
Admission result / policy revision:
Test cases and negative controls:

Assessment (PASS / FAIL / INCOMPLETE / exception):
Finding / risk assumptions:
Remediation and rebuild digest:
Retest and rollout evidence:
Coverage gaps / exceptions:
Reviewer and approval:
```

**Passing criteria:** evidence must bind to the **exact digest** across build, SBOM, scan, verification, deployment, and runtime; distinguish approved source from secure contents; store no secrets; include authorized negative controls; classify incomplete data honestly; and demonstrate the remediation–retest loop.

### 18.3. Self-Check Scenarios

| Observation | Correct Conclusion or Action |
|---|---|
| SBOM exists for tag, yet running image has a different digest | No SBOM evidence for the running artifact; re-resolve |
| Signature valid, yet signer is not accepted by policy | Fails provenance/identity requirement; does not auto-pass |
| Scan shows zero Criticals, yet secret scanning job did not run | Quality gate lacks evidence; cannot declare full checks passed |
| Base digest pinned last year and never rebuilt | Likely stale; rescan/rebuild per risk |
| Deployment specifies `:1.8.0`, yet tag was repointed | Confirm actual digest and enforce immutable deployments |
| Workload runs right digest, yet `privileged: true` | Image integrity does not replace runtime hardening |
| CVE sits in a build-stage tool absent from runtime image | Assess build-chain vs. runtime risk separately; do not treat identically |
| Artifact signed by trusted builder, yet commit mismatches release | Provenance violates policy; verify build source and approvals |
| VM built from new golden image, yet old instances unreplaced | Image template updated, fleet not yet proven safe |

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Tracking only tags, not digests | Cannot prove which artifact was inspected | Bind all evidence to manifest digests |
| Treating digest = source authentication | Contents are immutable yet could be malicious | Verify signer, provenance, and trust policy |
| Signature present = image clean | Vulnerable artifacts can still be signed | Combine scanning, reviews, build controls, and policies |
| Scanning source without scanning final image | Misses actual runtime packages | Scan post-build/push, logging digest and architecture |
| Skipping SBOM or reusing old tag's SBOM | Unknown running components | Generate SBOM for exact subject digest and disclose limits |
| Measuring only CVE counts by severity | Lacks exploitability, reachability, and exposure context | Triage by asset, privilege, context, and risk owner |
| Using `latest` as release identity | Moving tags cause mismatch with evidence | Pin/verify digests and govern rollouts |
| Copying secrets then deleting in next layer | Secrets persist in layer history | Build secret injection, secret scanning, credential rotation |
| Running non-root and ignoring runtime policy | Broad host or service-account rights may remain | Separate admission and runtime controls |
| Merging dependency fixes without rolling out | Workloads still run vulnerable images | Rebuild, sign new digest, verify actual runtime image |
| Enabling new policy and assuming whole cluster complies | Old workloads or other clusters remain unassessed | Continuous inventory and re-verification |
| Accepting risk by marking a finding FP | Corrupts records and hides residual risk | Separate technical triage from risk approval |
| Pruning old images and evidence too early | Loses investigation, rollback, and audit capability | Retention aligned with requirements and artifact policies |
| Scan error logged as “0 findings” | Produces false assurance conclusion | Manage `INCOMPLETE` status and coverage gaps |

## 20. Summary

**Image Security** in **Platform Assurance** provides justified confidence that **images originate from approved sources, contain compliant contents and configs, remain unaltered during distribution, and run as the exact evaluated artifact**. This requires coordinating Dockerfile/VM recipes, base images, dependencies and SBOMs, vulnerability/secret scanning, signing and provenance, registry permissions, admission, runtime hardening, and continuous patch governance.

The most valuable outcome for **SECURITY_SECURITY_ASSURANCE** is the traceability chain **risk → security control → source/build → image digest → SBOM/scan → signature/provenance → registry → deployment/runtime → decision → remediation → retest**. Every conclusion must specify digest, architecture, build, environment, policy revision, timestamp, and verified scope. Anything unobserved or untested must be reported as an evidence gap rather than assumed safe.
