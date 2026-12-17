# Limitations of Signatures When an Image Has Dangerous Configuration or Content

## 1. A Signed Image Can Still Cause a Security Incident

A DevSecOps team prepares to release an image for a document-processing application. The CI pipeline builds the image, signs it with an approved key, and pushes it to a private registry. In Kubernetes, an admission policy checks that the signature is valid and permits deployment. Afterward, the team discovers:

- The image still runs its main process as `root`, while the workload was granted unnecessary Linux capabilities.
- The image contains a document-parsing library with a critical CVE and processes Internet-facing inputs.
- An older image layer holds a token that was deleted with `RUN rm` in a later layer.
- `ENTRYPOINT` invokes an unreviewed script that downloads code over the network at container startup.

**The signature can still be completely valid.** What it proves is that the referenced content/digest was signed by an identity or key matching the verification policy—**not** that the content is safe, the configuration is sound, or malware is absent.

This lesson belongs to the **Image Verification** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, along the path securing containers from build, distribution, SBOMs, and registries through Pod/Kubernetes policies and runtime monitoring. Its focus is defining the **boundaries of image signatures**, never treating `signature verified` as a shield replacing vulnerability scanning, secret scanning, image hardening, or workload policies.

> **Takeaway to remember:** "Image has a valid signature" is only one part of a trust decision. A properly signed artifact can still **be built by a compromised pipeline, contain vulnerabilities, hold secrets in layers, carry dangerous configurations, or be deployed with excessive privileges**.

### Learning Objectives

After studying this lesson, you will be able to:

1. Explain what an image digital signature proves, what it does not prove, and distinguish signatures from hashes/digests.
2. Identify **valid signature, unsafe image** scenarios covering OCI image config, Dockerfiles, dependencies, credentials, and malicious content.
3. Verify images by exact subject digest, publisher identity, signer key/certificate, and policy scope, including multi-platform builds.
4. Distinguish **signed image**, **signed SBOM**, **provenance attestation**, **VEX**, and **runtime admission**.
5. Safely inspect image metadata to spot `USER`, `ENV`, `ENTRYPOINT`, history/layers, and warning signals.
6. Design combined controls: verified signatures, SBOM/CVE/secret scanning, image configuration policies, registry TLS, Pod Security Admission, admission policies, and runtime monitoring.
7. Practice proving a data file can **be validly signed yet describe an unsafe configuration** without creating real credentials or publishing dangerous images.
8. Build triage and response workflows when a signed image is found untrustworthy.

## 2. Four Distinct Questions of a Secure Supply Chain

Any decision to promote an image to production must answer at least four independent questions:

| Question | Type of Evidence | What Cannot Yet Be Concluded |
|---|---|---|
| **Do bytes match the referenced object?** | OCI digest, content-addressed blobs | Who created the object or whether it is safe |
| **Who endorsed this object?** | Image signature, key/certificate identity | Whether the signer is trusted or reviewed the contents |
| **By which process was the object created?** | Provenance/build attestation, builder identity, source commit | That the build is guaranteed free of malware or misconfiguration |
| **Is the object fit to run in this environment?** | SBOM/CVE/secrets/config/policy/runtime evidence | Absence of all risks or zero-days |

A validly signed image partially answers the second question. It does not resolve the third or fourth.

### 2.1. Integrity Is Not Equivalent to Benignness

A configuration file containing `"runAsUser": 0` can still be signed; the signature only verifies **the file was not altered after signing** under that cryptographic model. Likewise, a malicious executable can still carry a valid SHA-256 checksum and a valid signature from an attacker or a compromised publisher.

### 2.2. Signatures Do Not Prevent Authorized Signers from Releasing Bad Builds

Even when the publisher is authorized, the following can still happen:

- Reviewers miss a dangerous change.
- A dependency is compromised prior to build time.
- A builder is compromised and injects altered code into outputs.
- Build scripts fetch unpinned artifacts outside controlled sources.
- A signing identity is stolen or over-privileged.
- Automated signing signs **every** image, including images that failed checks.

Therefore **signing policy** must bind to **release preconditions** and **trusted origin**, rather than simply running a sign command at the end of a pipeline.

## 3. At What Level Do OCI Image Signatures Operate?

### 3.1. OCI Image Structure

An OCI image can consist of:

~~~mermaid
flowchart TD
  TAG["registry.example.org/team/app:stable (mutable tag)"] --> IDX["OCI image index digest I"]
  IDX --> AMD["linux/amd64 manifest digest A"]
  IDX --> ARM["linux/arm64 manifest digest B"]
  AMD --> CFG1["config A + layer digests A"]
  ARM --> CFG2["config B + layer digests B"]
  IDX -.-> SIG["Signature / attestation referencing subject I"]
  AMD -.-> SA["Platform-specific evidence for A"]
  ARM -.-> SB["Platform-specific evidence for B"]
~~~

**Tags** are mutable references. **Digests** identify objects by exact bytes. The image index and individual platform manifests **have distinct digests**; config digest, manifest digest, compressed layer digest, and `rootfs.diff_ids` must also never be confused.

### 3.2. Which Digest Was Signed?

When tooling signs an OCI artifact, verify the **signed subject**:

- The **image index digest** for a multi-architecture release?
- A single **platform manifest digest**?
- Another OCI artifact/SBOM attestation?
- Or a non-image file/JSON **blob**?

Signatures may live in registries via tag conventions or OCI referrers/attachments depending on tooling and registry capabilities. Never assume "finding a signature object in the repository" proves the **deployed digest** was properly signed.

### 3.3. Signatures Bind Subjects; They Do Not Inventory Packages

A signature verified against an expected digest checks that the signer approved/signed that object per the active statement/protocol definition. It **does not inspect the image filesystem**, detect CVEs, or audit `ENTRYPOINT` or `USER`.

### 3.4. Mutable Tags Create Target-Confusion Risks

Example:

~~~text
09:00  CI builds image A → signs digest A → tags app:stable
09:05  Another pipeline updates app:stable → digest B
09:10  CD deploys app:stable → pulls B
~~~

A valid signature on A does not prove B was signed. Always **resolve tags to digests**, verify the exact digest, and deploy/promote by approved digest to close the TOCTOU (*time of check to time of use*) window.

## 4. Reading Signature Verification Results Correctly

### 4.1. A `verified` Result Depends on the Trust Policy

Conditions typically include:

1. Cryptographically valid signature over the content/subject.
2. Configured trusted public key/certificate chain.
3. Signer identity matching an authorized organization/workflow/publisher.
4. For keyless signing, matching expected OIDC issuer and certificate identity.
5. When required by policy, verified transparency log/bundle/timestamp evidence.
6. Exact subject digest, artifact type, and reference matching what is about to deploy.
7. Key/identity not revoked under current policy.

Never infer from exit code 0 on a lab verify command that **all release policy conditions** were met.

### 4.2. Key-Based vs. Keyless Signing

| Mechanism | Anchor | What Must Be Controlled? |
|---|---|---|
| **Key-based** | Organization-accepted public key verifying signatures | Private key protection, rotation, signer scope, revocation |
| **Keyless / identity-based** | Short-lived cert bound to OIDC/workload identity + trust system | Issuer, certificate identity, CI workflow context, log/bundle policy |
| **Registry identity only** | Push/pull authentication and registry RBAC | Never replaces artifact signing or publisher identity |
| **Digest pinning only** | Content identity by digest | Reveals neither **who** built/signed nor whether it is safe |

A specific public key can verify a technical signature, yet if that key belongs to an attacker, it **is not a trusted publisher**. Signing must pair with trust roots, identities, and authorization.

### 4.3. Never Verify With "Any Signature Accepted"

Flawed policy:

~~~text
if any_signature_verifies_with_any_provided_key:
    allow_deployment()
~~~

An attacker can self-sign their image and bundle their public key. Policy must match against an **independently approved list of trust anchors/identities**, never a key proposed by the artifact itself.

## 5. Dangerous OCI Image Configurations Despite Valid Signatures

An OCI image configuration carries fields such as `User`, `Env`, `Entrypoint`, `Cmd`, `WorkingDir`, `ExposedPorts`, `Volumes`, and labels. Signing an image digest protects integrity of the **signed** config bytes, without judging whether those values are safe.

### 5.1. `USER` Root or Unspecified

A Dockerfile may omit `USER`, causing container processes to default to UID 0 in many runtimes. A validly signed image running as root **fails** non-root baselines unless workloads enforce trusted overrides.

Beyond image config, Kubernetes `securityContext.runAsUser` can override the user. Therefore check:

- **Image default `User`**.
- **Effective Pod/container `securityContext`**.
- `runAsNonRoot`, namespaces/userns, Linux capabilities, and file permissions.
- Never trust a `secure=true` label as compliance proof.

Container root does not grant every host privilege, yet it increases blast radius in several configurations and is an unsuitable default for hardened workloads.

### 5.2. `ENV`/`ARG`/`LABEL` Containing Sensitive Data

A builder might pass tokens via `ENV API_TOKEN=...`, `LABEL`, or `ARG` consumed in `RUN`. Depending on usage, sensitive data can persist in image config/history/layers/provenance even if a secret file was deleted.

**Signatures authenticate image bytes**; they neither encrypt nor redact secrets. If an image embeds a secret, signing it simply authenticates **that exact secret-bearing artifact** without hiding the secret.

Never use real credentials in Dockerfiles. When build-time secrets are needed, use BuildKit secret mounts or approved mechanisms, and audit outputs/logs/caches.

### 5.3. Dangerous `ENTRYPOINT` and `CMD`

A validly signed entrypoint can still:

- Launch a shell script that fetches/executes remote code over the network.
- Run `curl | sh` without verifying source or digest.
- Invoke debug tools or set overly permissive modes.
- Start processes with flags disabling TLS verification.
- Expose unnecessary administrative endpoints.

**Image signatures do not analyze startup command semantics.** Mitigate via static checks, Dockerfile/script reviews, executable allowlists, sandbox testing, and egress controls.

### 5.4. `EXPOSE`, `VOLUME`, and Labels

`EXPOSE 22` or `EXPOSE 8080` in an image is metadata—it **does not publish ports onto the host**. Actual exposure depends on runtime Pod/service/network configuration. Similarly, `VOLUME` and labels affect runtime behavior without proving mounts are safe.

Avoid claiming `EXPOSE` alone exposes an app to the Internet. Check Docker run/Compose/Kubernetes Services/Ingress/NetworkPolicies and actually listening processes.

### 5.5. Healthchecks and Shells

Complex `HEALTHCHECK` commands can inadvertently invoke external tools or leak info in output, though runtime support varies. Kubernetes uses its own readiness/liveness/startup probes in PodSpec rather than honoring all Docker image metadata. Never assume a signed image ensures safe health checks in the target runtime.

## 6. Pod Runtime Risks Outside Image Signatures

### 6.1. PodSpec Is Decided at Deployment Time

Even a minimal, signed, scanned image can be deployed as:

~~~yaml
# ANTI-PATTERN for REVIEW; DO NOT apply to any cluster.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-deployment-example
  namespace: training
spec:
  containers:
    - name: app
      image: registry.example.org/team/app@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: true
        runAsUser: 0
        allowPrivilegeEscalation: true
      volumeMounts:
        - name: host-data
          mountPath: /host-data
  volumes:
    - name: host-data
      hostPath:
        path: /var/log
        type: Directory
~~~

This sample **illustrates dangerous config fields**; do not apply it with a bogus digest. Image signatures **do not constrain** `privileged`, `runAsUser`, `hostPath`, or NetworkPolicies in PodSpec unless separate deployment-configuration signing/verification exists.

### 6.2. Fields Requiring Independent Verification

| Origin | Example | Control |
|---|---|---|
| Container `securityContext` | `privileged`, `allowPrivilegeEscalation`, Linux capabilities | Pod Security Standards, admission policies |
| Pod/Container identity | `runAsUser`, `runAsNonRoot`, `fsGroup` | Runtime validation, image user/permissions |
| Host access | `hostPID`, `hostIPC`, `hostNetwork`, `hostPath` | Namespace admission/RBAC policies |
| Devices / syscalls | `/dev` mounts, seccomp, AppArmor/SELinux | LSMs, seccomp, node governance |
| Network | Services, Ingress, egress, DNS | NetworkPolicy/CNI, service auth, TLS |
| Secrets | env vars, volumes, CSI/external secrets | Short-lived identities, RBAC, encryption/rotation |
| Resource limits | CPU/memory/PIDs/ephemeral storage | Admission/resource policies, runtime monitoring |
| Supply chain | Image digest, signature, SBOM, vulnerabilities | Registry/admission verification, CI gates |

A signed image does not make deployment manifests immutable. Use GitOps/change reviews/policies to govern both images and PodSpecs.

### 6.3. Kubernetes Pod Security Admission

Pod Security Standards define levels such as **Privileged**, **Baseline**, and **Restricted**. Enforcing `Restricted` where appropriate blocks many dangerous Pod attributes, yet it neither scans package CVEs nor verifies publisher signatures. Likewise, a signature-verifying admission engine does not automatically enforce Pod Security Standards unless configured to enforce both.

Standard Pod Security Admission evaluates requests per Kubernetes admission semantics; **it does not automatically evict running Pods** when new CVEs appear or policies tighten.

## 7. Dangerous Image Contents Can Still Be Validly Signed

### 7.1. OS Packages and Unpatched Vulnerabilities

An image can use an outdated base image with `apk`/`dpkg`/`rpm`-managed packages. Signing the digest neither updates packages, backports fixes, nor alerts vulnerability scanners.

Triage requires:

1. Identifying distro/release, package name, and full version/revision.
2. Checking ecosystem-appropriate vendor advisories.
3. Determining available fixes and workload attack surface.
4. Updating base or packages; rebuilding into a **new digest**.
5. Re-scanning OS packages, application dependencies, and SBOMs.
6. Signing/approving the new image and confirming workloads run the patched digest.

### 7.2. Application Dependencies / Vendored Code

npm, Python, Maven, Go, Rust, or .NET libraries can remain vulnerable in signed images. With fat JARs, static binaries, shaded packages, or JavaScript bundles, scanners may lack metadata, causing **false negatives**.

Signature verification does not prove a complete SBOM. Maintain inventories, lockfiles/provenance, binary analysis, and documented coverage gaps.

### 7.3. Malware, Backdoors, and Dependency Confusion

Attackers can slip malicious packages in via typosquatting, dependency confusion, compromised upstream artifacts, or compromised builder environments. CI can validly sign a digest holding that code if pipelines fail to catch it.

Result: deployers see "signature valid" while workloads run malicious code. Signing verifies **approved release origin**, not behavioral safety of every byte.

### 7.4. Credentials in Historical Layers

Dockerfile:

~~~dockerfile
# LAB ONLY — completely synthetic marker, never use real credentials.
FROM alpine:3.22
RUN printf 'TRAINING_MARKER_NOT_A_SECRET\n' > /tmp/marker.txt
RUN rm /tmp/marker.txt
~~~

In the merged final filesystem, the file disappears, yet the earlier layer blob retains those bytes inside the image. A valid manifest signature does not encrypt layer blobs or prevent pulling them; it certifies the **exact digest of the artifact containing that blob**.

### 7.5. Dangerous Defaults / Intentionally Weak Services

A container may ship a web server with debug mode, test admin accounts, unauthenticated admin endpoints, or startup remote shell scripts. These require application security testing and runtime controls. Never skip default-config audits just because the enterprise signed the image.

## 8. Valid Signature by Whom? Trust Roots and Signing Permissions

### 8.1. "Valid Signature" Does Not Mean "Authorized Publisher"

Suppose public keys A and B both validly verify their respective signatures. If the enterprise permits only the Release team's workflow to sign production images, **an individual external signature** is insufficient.

Minimum checks:

- **Trust anchor:** key or root certificate provisioned via an independent system, not supplied by the image itself.
- **Signer identity:** expected user/workload/repository/branch/service account.
- **Issuer:** identity/certificate issuing authority in keyless signing.
- **Subject:** manifest or index digest being released.
- **Context:** CI environment, source repository, protected branch/tag, build provenance, and release approval if required by policy.
- **Validity/revocation:** lifetimes, log/timestamp policies, key compromises, or revoked signing rights.

### 8.2. Mistake of Trusting "Any Public Key Works"

An attacker can sign a malicious image with **their own key**. If a verifier accepts arbitrary user-supplied `--key` flags, signatures remain mathematically valid yet meaningless for **release authorization**.

Policy must enforce identity allowlists/trusted issuer registries bound to specific services/repos, stored outside the artifact and protected from unauthorized edits.

### 8.3. Key Compromise

If a signing private key leaks, attackers can forge signatures accepted by verifiers until policy revokes/drops trust in that key. When suspected:

1. Restrict release permissions and isolate affected CI/runners/signing services.
2. Revoke/rotate keys or identity credentials.
3. Audit signing logs, signed digests, registry tag mutations, and workflow logs.
4. Correlate source/build provenance and scan artifacts in the exposure window.
5. Reissue/attest trusted images via standard flows and audit runtime workloads.

**Never treat old signatures still verifying as proof a key was never leaked.**

### 8.4. CI Runners Holding Both Sign and Push Permissions

A pipeline holding build, push, and sign under one identity can be abused if jobs execute untrusted PRs or arbitrary scripts. Enforce:

- Protected branches/approval rules.
- Repository- and workflow-scoped identities.
- Minimal push/sign/promotion permissions.
- Separation of untrusted build environments from release signing authorities.
- Provenance from approved builders/workflows with verifiable logs/attestations.

If every build is signed automatically, **signatures cannot substitute for promotion policies**.

## 9. Signed SBOMs Can Still Miss Packages or Contain Errors

### 9.1. A Signed SBOM Represents Two Distinct Facts

- **SBOM:** package/component inventory within the generator's detection scope.
- **SBOM signature/attestation:** who produced/attested that inventory and for which subject.

A signed SBOM can still:

- Come from a **source lockfile** rather than the final runtime image.
- List only OS packages while omitting application libraries.
- Miss static binaries, vendored code, or nested JARs.
- Belong to `amd64` while applied to an `arm64` workload.
- Be produced by a misconfigured cataloger or compromised pipeline.
- Reference mutable tags lacking consistent subject digests.

**Signatures do not prove SBOM completeness.** Reconcile SBOMs against actual image contents and document coverage gaps.

### 9.2. Provenance Attestations Share Similar Limits

A provenance statement may list builder, source URI, commit, and build materials. However:

- Statements issued by untrusted principals carry no authority.
- Builders can be compromised or execute unsafe build scripts.
- Inputs may lack digest pins or include risky dependencies.
- A signed provenance statement can accurately reflect a process whose output still has CVEs.

Check **trust in builder/workflow**, exact subject digest, material completeness, and supplemental policies. Provenance assurance varies by system and standard.

### 9.3. VEX Does Not Make Vulnerabilities Disappear

A VEX statement may mark a product `not_affected` with technical rationale, or another status. Even if signed, a statement lacking credible justification, matching the wrong subject, or outdated after configuration changes must never suppress findings automatically.

Distinguish:

| Artifact | Assertion | Additional Checks Required |
|---|---|---|
| Image signature | Signer endorses digest/object | Publisher trust, scans, runtime policies |
| Signed SBOM | Signer endorses component list | Accuracy, completeness, matching platform |
| Signed provenance | Signer endorses build description | Builder trust, materials, reproducibility/risk |
| Signed VEX | Signer endorses exploitability status | Rationale, issuer, subject, config validity |
| Vulnerability scan report | Scanner matched packages vs. advisories | DB freshness, coverage, distro backports |

Never infer overall supply-chain safety from a valid signature on any single auxiliary artifact.

## 10. Multi-Platform, OCI Indexes, and Signature Scope Limits

### 10.1. One Release Can Contain Distinct Bytes per Platform

An OCI image index `sha256:I` may point to:

~~~text
index I (multi-platform release)
  ├── linux/amd64 manifest A → amd64 binary, base packages A
  └── linux/arm64 manifest B → arm64 binary, base packages B
~~~

Even from the same source commit, compiler outputs, native dependencies, distro revisions, or file permissions can differ.

### 10.2. Index Signatures vs. Manifest Signatures

If an organization signs index digests, verifiers must verify the **exact index** and know which child manifests it references. Signing covers the index subject, yet **never implies scanners analyzed every child manifest**. Scanning only manifest A never proves manifest B passes gates.

If an organization signs only individual platform manifests, never assume sibling manifests in the index are signed. Align signature policies and scan coverage with target objects.

### 10.3. Index-Bound Attestations Lacking Per-Platform Coverage

An SBOM attestation targeting an index while cataloging only one platform needs closer inspection. Good records capture:

~~~text
Repository:
Index digest (if any):
Child manifest digest:
OS / architecture / variant:
SBOM subject and generator/version:
OS package and application scan scope:
Signature/provenance identity:
Release decision:
~~~

Never populate real reports with fake digests; extract verified values from registries/builders.

### 10.4. Kubernetes `imageID`

Kubernetes PodSpecs can specify an image index digest while container runtime status reports `imageID` differently or shows the child manifest digest. Normalize **exact object types** and platforms before flagging drift. Two differing hashes do not always mean an unsigned image—you may simply be comparing an index against a child manifest.

## 11. Properly Signed Images Transiting Unsecured Registries

### 11.1. Registry TLS Protects a Different Layer

Signatures authenticate artifact digests under trust policies, yet **do not encrypt** manifests/layers and do not protect registry credentials over plain HTTP.

Pair with:

- HTTPS verifying certificate chains and SANs matching registry hostnames.
- Never enabling `insecure-registries` or `skip_verify` in production.
- Scoped registry `pull`/`push` tokens per principal/repository.
- Protection for bearer tokens, robot accounts, and client private keys.
- Controls over registry mirrors/redirects and separating mutable tags from digests.
- Registry auditing and artifact retention for investigations.

### 11.2. Tag Substitution Prior to Verification

If artifacts are selected by tag, a compromised registry account can repoint tags to swap images. Signature verification blocks images **lacking authorized signatures** under sound policy, yet cannot stop malicious images signed by an **authorized signer** inside a compromised pipeline.

Combine **digest pinning**, signer/source identity, and release approvals.

### 11.3. Signatures Do Not Replace Registry RBAC

Having a trusted publisher does not mean every user may pull/push every repository. Signature verification and authentication/authorization are separate layers; safeguard both credentials and artifacts.

## 12. Signature Outcomes and Trust Tiers

### 12.1. Never Collapse States Together

| State | What Can Be Concluded | What Cannot Be Concluded |
|---|---|---|
| `DIGEST_MATCH` | Object bytes match expected digest | That a publisher signed it |
| `SIGNATURE_CRYPTO_VALID` | Signature is mathematically valid for used key/cert | That key/cert is an authorized publisher |
| `SIGNER_AUTHORIZED` | Signer identity matches allowlist/policy | That image lacks CVEs/secrets |
| `PROVENANCE_ACCEPTED` | Build statement and builder identity pass policy | That output is guaranteed free of malicious code |
| `SCAN_POLICY_PASS` | Enabled checks meet thresholds at scan time | Absence of unknown vulnerabilities |
| `DEPLOYMENT_POLICY_PASS` | PodSpec/runtime controls satisfy rules | Zero runtime attacks possible |
| `RUNTIME_VERIFIED` | Workload runs approved digest, monitored per policy | Impossibility of future incidents |

These states are a **conceptual model**, not a single product's enum. Record evidence per layer rather than an unexplained boolean `trusted=true`.

### 12.2. Coverage Gaps Must Not Become PASS

For instance, a scanner misses a Go static binary or lacks a fresh vulnerability DB. `SIGNER_AUTHORIZED` may hold true while `SCAN_POLICY_PASS` becomes **`INSUFFICIENT_COVERAGE`**. Manage time-boxed risk exceptions rather than marking unknown areas `no vulnerabilities`.

### 12.3. Environment-Specific Policies

Staging, production, and development may enforce different thresholds. However, **production policies must bind to namespaces/clusters/workloads and image digests**, preventing re-signing the same image to bypass runtime configuration rules.

## 13. Controls That Must Pair with Signatures

| Risk | Image Signature | Complementary Layers Needed |
|---|---|---|
| Registry tag points to unintended image | Blocks if subject/publisher policy enforced | Digest pinning, registry RBAC, tag governance |
| Root process inside image | Does not check safety of `User` | Dockerfile/config checks, `runAsNonRoot` |
| Kubernetes `privileged: true` | Does not cover PodSpec | Pod Security Admission / OPA / Kyverno equivalents |
| CVEs in OS packages | Does not patch packages | OS scans, vendor advisories, rebuilds |
| CVEs in application dependencies | Does not patch libraries | App scans, SBOMs, lockfile updates |
| Secrets in layers | Does not encrypt/strip secrets | Secret scanning, BuildKit secret mounts, rotation |
| Startup code downloads | Does not assess runtime behavior | Entrypoint review, egress policies, runtime detections |
| Compromised builder | Can sign outputs from flawed builders | Build provenance trust, isolated/restricted CI |
| Compromised signing key | Does not self-detect | Identity governance, key rotation, audit/revocation |
| Registry HTTP/TLS bypass | Does not guard credentials in transit | TLS verified CA/SAN, scoped tokens |
| Container escape exploits | Does not block runtime exploits | Kernel patches, seccomp/LSM, capabilities, runtime monitoring |
| Artifact signed prior to new CVE | Signature remains valid | Re-scan stored SBOMs/fresh advisories, remediation SLAs |

**Defense in depth:** verifying **who published** and **whether it may run** are separate decisions. A passing signature is merely one input into release/admission gates.

## 14. Evaluating Dockerfiles: Signed-but-Unsafe Examples

### 14.1. Intentionally Insecure Sample Dockerfile

~~~dockerfile
# LAB ANTI-PATTERN: do not use in production.
FROM alpine:3.22
WORKDIR /app

# No USER declared -> many runtimes default to UID 0.
ENV TRAINING_MARKER="LAB_ONLY_NOT_A_SECRET"

# Script built from synthetic data; downloads NO external code.
RUN printf '#!/bin/sh\necho HELLO_SIGNED_BUT_UNSAFE_LAB\n' \
      > /app/entrypoint.sh \
 && chmod 755 /app/entrypoint.sh

# Base image in template lacks version/digest pinning.
ENTRYPOINT ["/app/entrypoint.sh"]
~~~

This image is not inherently malicious. Yet even if signed and `cosign verify` passes, that **changes nothing** about defaulting to UID 0 and relying on an unpinned base tag.

### 14.2. Never Inject Real CVEs or Real Secrets

Labs need only synthetic markers. Never downgrade to a package with known exploits to "prove signatures don't stop CVEs". Never bake real credentials into `ENV` or copy real private keys into layers.

### 14.3. What Improves an Image?

A better Dockerfile should:

- Pick base images from approved publishers, digest-pinned for build reproducibility.
- Minimize packages, apply security advisories, and omit unnecessary runtime tools.
- Use multi-stage builds to strip build tools from the final stage.
- Specify a non-root `USER` with strict file permissions.
- Keep secrets out of image configs/history/layers and build logs.
- Avoid runtime downloading/executing from unverified sources.
- Define auditable startup behavior and restrict egress.
- Run SBOM/CVE/secret/config scans **before signing/promoting**.

### 14.4. Improved Sample Dockerfile

~~~dockerfile
# LAB TEMPLATE, not a security patch for a specific CVE.
# Production: use an approved base pinned with @sha256:<VERIFIED_DIGEST>.
FROM alpine:3.22

WORKDIR /app
RUN addgroup -S appgrp \
 && adduser -S -D -H -G appgrp -u 10001 appuser \
 && printf '#!/bin/sh\necho NONROOT_TRAINING_LAB\n' \
      > /app/entrypoint.sh \
 && chmod 0555 /app/entrypoint.sh \
 && chown -R appuser:appgrp /app

USER 10001:10001
ENTRYPOINT ["/app/entrypoint.sh"]
~~~

This illustrates **runtime configuration improvements**, not that all base libraries/packages are vulnerability-free. Validate against real environments, build, test, and scan the resulting digest. Never paste a placeholder digest into `FROM` and run literally.

## 15. Inspecting Both Image Metadata and Filesystems

### 15.1. Checking a Dockerfile Alone Is Insufficient

Built images can diverge from repository Dockerfiles:

- Dockerfile built from a different commit.
- Base image tag shifted.
- Build args/context changed outputs.
- Build scripts fetched dependencies over the network.
- Caches/CI toolchains changed.
- Files `COPY`'d from other stages or external images.

Inspect final image configs and filesystems using exact digests. When valid provenance exists, correlate against approved source/commit/builder records.

### 15.2. Artifacts and Traces to Inspect

~~~text
Image config:
  User
  Env
  Entrypoint, Cmd
  WorkingDir
  Labels, ExposedPorts, Volumes

Image history:
  CreatedBy, EmptyLayer, build hints

Final merged filesystem:
  OS package database
  Installed application packages
  Executables, archives, credentials (never print secrets)

Historical OCI layers:
  Whiteout-deleted files, retained blobs

Registry/platform metadata:
  index digest, child manifests, signatures/attestations
~~~

Scanners can miss static/embedded binaries; record **unknown coverage** instead of assuming "no findings".

### 15.3. Limits of `docker image inspect`

`inspect` reads metadata/config without unpacking and auditing every layer blob. `docker image history --no-trunc` displays history commands, not a full file inventory. Secret checks require layer-aware scanning tools that redact secret values from logs.

## 16. How Provenance Answers Questions Signatures Cannot

### 16.1. Binding Scope

Build provenance attestations typically link:

~~~text
Source commit/repository
        + Build definition
        + Builder identity/environment
        + Materials/base image references
                ↓
            Output digest
~~~

Verifying provenance examines **how the artifact was created**. Still, provenance is an assertion emitted by a builder or service: trustworthy only once builder/issuer/subject and policy conditions verify.

### 16.2. Reproducible Builds

If identical source/materials/tools reproducibly yield identical outputs, independent verification raises confidence. Yet reproducible builds still cannot guarantee source code lacks malicious logic or CVEs.

### 16.3. Sign Only After Passing Quality Gates

A sound pipeline:

~~~mermaid
flowchart TD
  SRC["Reviewed source + locked dependencies"] --> BLD["Controlled build / provenance"]
  BLD --> D["Capture immutable image digest/platform"]
  D --> SB["Generate + reconcile SBOM"]
  D --> CV["OS/app CVE, secret, malware/config scans"]
  D --> TEST["Tests + review Dockerfile / startup"]
  SB --> G{"Quality & risk policy pass?"}
  CV --> G
  TEST --> G
  G -->|"No"| HOLD["Quarantine/fix/rebuild"]
  HOLD --> BLD
  G -->|"Yes"| SIGN["Authorized signing/attestation for exact digest"]
  SIGN --> PROM["Promote by digest + verify signature at deploy"]
  PROM --> K8S["Kubernetes runtime/admission policy"]
  K8S --> MON["Monitor running digests/new advisories"]
~~~

Some organizations sign **every build** to preserve provenance, then issue a separate **promotion attestation** confirming gates passed. That pattern works cleanly when admission policy distinguishes **build authenticity** from **release approval**. Never conflate "signed" with "approved for deploy".

## 17. Which Decisions Belong to CI, Registry, Admission, and Runtime?

| Stage | What Should Be Checked | What Should NOT Be Expected |
|---|---|---|
| Source review | Dependency constraints, Dockerfile, secrets-in-code, permissions | Certainty over final image bytes |
| Build | Builder trust, pinned base, reproducibility/provenance | Elimination of all runtime risks |
| Pre-promotion CI | SBOM, CVE, secret, malware/config checks; authorized signing | Validation of production PodSpecs |
| Registry | Digests, tags, provenance/signatures, RBAC, HTTPS | Runtime syscalls or network behavior |
| Admission | Signature identity, release attestation, PodSpec security controls | Automatic updates to existing Pods on policy shifts |
| Runtime | Actual `imageID`s, process/network/syscall telemetry, policy drift | Automatic patching of vulnerable images without workflows |
| Incident response | Quarantine, credential rotation, rebuild/verify, and rollout | Turning malicious artifacts benign by re-signing |

### 17.1. Avoid TOCTOU

If CI scans image A by tag, signs B, and deploys C because the tag moved, the pipeline holds "both scan and signature" for **different artifacts**. Every gate must reference **one exact digest**, and promotion must forward the approved output.

### 17.2. Boundaries of Responsibility

Security/SecOps provides verifiers/policies; Platform manages builders/registries; App teams own dependencies/entrypoints; Release/Ops verify deployments. Never let "it's signed" excuse missing remediation owners or indefinite vulnerability exceptions.

## 18. Practical Example: Inspecting the Exact Image Without Confusing Signatures

### 18.1. Identifying a Local Image

Example with a self-built lab image:

~~~bash
# IMAGE_REF is an authorized inspectable lab image, not a real production host.
docker image inspect IMAGE_REF \
  --format 'Local image ID={{.Id}} User={{json .Config.User}}'

docker image inspect IMAGE_REF \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

docker image inspect IMAGE_REF \
  --format 'Env={{json .Config.Env}}'

docker image history --no-trunc IMAGE_REF
~~~

**Caution:** `Config.Env` and history can contain secrets. In real environments run `Env=...`/`--no-trunc` only on controlled images and never dump raw output into CI logs, tickets, or chats. Use redacting parsers before outputting metadata.

### 18.2. Inspecting Is Not Verifying Signatures

`docker image inspect` returns image config and local image ID—it **never verifies OCI signatures**. Local config digests/image IDs do not always match registry manifest digests; never plug `.Id` into `registry@sha256:<manifest-digest>` without verifying mapping.

### 18.3. Questions for Any Signed Image

~~~text
Image signer identity / key: ?
Verified subject digest and platform: ?
Image config User: ?
Effective runtime User/securityContext: ?
Entrypoint/Cmd and scripts: ?
ENV/ARG/labels/history secret leakage: ?
OS/application packages and CVEs: ?
Unmanaged binaries / malware/secret findings: ?
Provenance and base digest: ?
Kubernetes workload imageID: ?
~~~

Answering only the first two lines **is never enough to conclude an image is safe to run**.

## 19. Cosign Verification Examples: Check Identity, Not Just Signature

### 19.1. Preparing a Known Image Digest

Real workflows obtain the digest from trusted builders/registries:

~~~text
registry.example.org/team/api@sha256:<VERIFIED_MANIFEST_OR_INDEX_DIGEST>
~~~

In real commands, substitute `<...>` with the verified digest format expected by the tool. Never use mutable tags in final verification steps.

### 19.2. Verifying with an Approved Key

With Cosign and an independently distributed organizational public key:

~~~bash
# SYNTAX TEMPLATE, do not run verbatim with placeholders.
cosign verify \
  --key /path/to/APPROVED_RELEASE_PUBLIC_KEY.pub \
  registry.example.org/team/api@sha256:VERIFIED_DIGEST
~~~

Success means Cosign validated signature/binding under active version options and mechanics. Inspect **output digest, certificate/identity if applicable, signature attachments, and trust policy**. This command does not scan CVEs, secrets, Dockerfile hardening, or runtime PodSpecs.

### 19.3. Identity-Based / Keyless Verification

With supporting Cosign versions, verification pins identity and OIDC issuer, e.g.:

~~~bash
# TEMPLATE: substitute approved repository/workflow identity details.
cosign verify \
  --certificate-identity "https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  registry.example.org/team/api@sha256:VERIFIED_DIGEST
~~~

**Never copy illustrative identities into production allowlists.** Certificate identity formats depend on workflow/CI/issuer and release policies; check real records and docs for your installed Cosign version. When registries/services use key-based signing, keyless flags do not apply.

### 19.4. Never Rely on Output Containing the Word `Verified`

Questions to answer after the command:

1. Which exact digest did the image reference resolve to?
2. Is it an index digest or child manifest digest?
3. Does the signature belong to that **exact** subject?
4. Is the public key or identity approved for this **service/environment**?
5. Are transparency log/bundle/issuance/time checks required and passing?
6. Did build provenance/release approval pass?
7. Which gates checked configuration, vulnerabilities, and secrets?

Never add `--insecure-ignore-tlog` or weakening options to clear errors without a formal review process.

### 19.5. Verify ≠ Sign

Only authorized release teams/workflows should hold signing authority. Keep private signing keys out of Docker images, PodSpecs, untrusted PRs, and public repos. For key-based signing, protect keys in KMS/HSM or proper secret managers with rotation and access audits.

## 20. Lab A — Proving "Validly Signed" Does Not Mean "Safe Configuration"

### 20.1. Objective

This lab signs a **synthetic JSON blob** to demonstrate cryptographic limits. It **does not sign an OCI image**; distinguish this clearly from Cosign OCI image signing on registry digests. No network, registry credentials, or exploit payloads are involved.

Prerequisites: authorized lab shell with Cosign installed; key generation/signing may prompt for a passphrase. If Cosign is unavailable, analyze the JSON and questions without fabricating verification outputs.

### 20.2. Synthetic Data Describing a Risky Image

~~~bash
umask 077
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"

cat > "$LAB_DIR/unsafe-image-report.json" <<'JSON'
{
  "lesson": "image-verification-010",
  "artifact_type": "SIMULATED_IMAGE_CONFIGURATION_NOT_OCI_IMAGE",
  "image_ref": "registry.example.invalid/team/demo:lab",
  "configuration": {
    "User": "0",
    "Entrypoint": ["/bin/sh", "-c", "echo LAB_ONLY"]
  },
  "observations": [
    "Default UID 0 requires runtime-policy review",
    "No real secret or dangerous payload is included"
  ]
}
JSON
~~~

This JSON carries risky `User=0` metadata while containing no malware or secrets.

### 20.3. Generate a Lab-Only Keypair

Inside the isolated temp directory:

~~~bash
(
  cd "$LAB_DIR" || exit 1
  cosign generate-key-pair
)
~~~

The tool may prompt for a passphrase and write `cosign.key`/`cosign.pub`. Never embed `COSIGN_PASSWORD` in shell history or public logs. **This is strictly a learner's lab key**, holding zero authority to publish enterprise images.

### 20.4. Sign Blob and Verify

~~~bash
cosign sign-blob \
  --key "$LAB_DIR/cosign.key" \
  --output-signature "$LAB_DIR/config.sig" \
  "$LAB_DIR/unsafe-image-report.json"

cosign verify-blob \
  --key "$LAB_DIR/cosign.pub" \
  --signature "$LAB_DIR/config.sig" \
  "$LAB_DIR/unsafe-image-report.json"
~~~

**Expected result:** Cosign versions supporting this syntax verify the unmodified blob against the matching public key. If your Cosign version uses bundles/different flags, check `cosign sign-blob --help`/`verify-blob --help`; never disable security checks in real systems just to run examples.

### 20.5. What This Lab Proves

- The JSON file can describe **configuration needing review**.
- The blob signature can pass verification with the learner's key.
- After signing, **JSON contents did not change**: `"User": "0"` remains.
- Signing **does not** decide whether `User=0` is permitted in production.
- This signature covers only the **blob**, never implying any real container image was signed.

### 20.6. Scope Distinction Exercise

In your report, write two sentences:

1. "`cosign verify-blob` checked the sample JSON file's signature against the chosen public key."
2. "This result does not verify an OCI manifest digest, an enterprise signer identity, CVE status, or Kubernetes `securityContext` of any production image."

Never write "image verified by Cosign" after only signing a blob.

## 21. Lab B — One Altered Character Breaks the Signature, Yet Risk Remains Unassessed

### 21.1. Objective

Observe the **integrity property** of signatures on the same synthetic file from Lab A. No registry images or system trust edits.

### 21.2. Copy and Edit the Demo File

~~~bash
cp -- "$LAB_DIR/unsafe-image-report.json" \
  "$LAB_DIR/changed-image-report.json"

# Replace one harmless marker string in the synthetic data.
sed -i 's/No real secret or dangerous payload is included/LAB_MARKER_CHANGED/' \
  "$LAB_DIR/changed-image-report.json"
~~~

If macOS/BSD `sed -i` syntax differs, create a new file with an editor; never overwrite the original signed file.

### 21.3. Verify Using the Old Signature

~~~bash
cosign verify-blob \
  --key "$LAB_DIR/cosign.pub" \
  --signature "$LAB_DIR/config.sig" \
  "$LAB_DIR/changed-image-report.json"
~~~

**Expected result:** verification **FAILS** because file bytes changed after signing. If it still passes, check whether the files actually differ, check public key, and check command flags—do not conclude signatures "don't work".

### 21.4. Accurate Interpretation

| Case | Cryptographic Signature | Policy Content |
|---|---|---|
| Original File A: `User=0`, signed by lab key | Can be valid | Needs review: root default |
| File B: edited one string, verified with A's signature | Must fail | Never assume safe; signature failed |
| File C: hypothetical non-root config, validly signed | Can be valid | Still requires CVE/secrets/runtime checks |
| File D: describes app with CVEs, validly signed | Can be valid | **Vulnerabilities still exist** |

Signatures protect **integrity of chosen content**, yet that content itself still requires security evaluation.

### 21.5. Self-Check

1. If an attacker holds an authorized signer's private key, can they sign a malicious image?
2. If a dangerous JSON is signed by a valid signer, can signature verify "reject it for being dangerous"?
3. If a good JSON is modified, will verification still allow it?
4. What policy is required to combine integrity with content inspection?

## 22. Lab C — Building a Root-Running Lab Image and Inspecting Metadata

### 22.1. Objective and Scope

Demonstrate that **image config exists independently of signatures** using a local Docker image, without signing or pushing OCI images. Use only safe markers; never run host-privileged containers, `--privileged`, or Docker socket mounts.

Prerequisites: authorized local Docker Engine/BuildKit; base image from an approved source. If Docker is unavailable, analyze Dockerfile/expected output without falsely claiming execution.

### 22.2. Lab Dockerfile

~~~bash
cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.22
WORKDIR /app
RUN printf '#!/bin/sh\necho SIGNATURE_CANNOT_FIX_ROOT_LAB\n' \
    > /app/start.sh && chmod 0555 /app/start.sh
# Deliberately omit USER to observe default root behavior.
ENTRYPOINT ["/app/start.sh"]
DOCKERFILE

cat > "$LAB_DIR/.dockerignore" <<'IGNORE'
*.key
*.pub
*.sig
*.json
*.pem
.git
.env
**/.env
IGNORE
~~~

### 22.3. Build Context

~~~bash
docker build \
  --progress=plain \
  -t local/image-verification-010:root-lab "$LAB_DIR"

docker image inspect local/image-verification-010:root-lab \
  --format 'ImageID={{.Id}} User={{json .Config.User}}'

docker image inspect local/image-verification-010:root-lab \
  --format 'Entrypoint={{json .Config.Entrypoint}}'
~~~

**Note:** `.Config.User` may be an empty string, indicating the Docker image defines no default user; with Alpine bases like this sample, processes typically start as UID 0. Never extrapolate solely from an empty string across all images/runtimes; inspect base configs and runtime `securityContext` in production.

### 22.4. Running Without Host Privileges

~~~bash
# Only your self-built lab image; network disabled, read-only,
# zero extra privileges or mounts.
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/image-verification-010:root-lab
~~~

This prints the marker. Running UID 0 inside the container does not grant host privileges here; `--cap-drop ALL` and `no-new-privileges` harden it further. The objective is observing the image's default user, never attempting container escapes.

### 22.5. Conclusion to Record

"The image configuration sets no non-root user. A valid signature (if later issued for that exact digest) **does not fix** the default user. Kubernetes admission should enforce non-root alongside other controls, and the app team must fix the Dockerfile and rebuild."

Never claim the lab image is signed when no signature exists.

## 23. Lab D — Blocking Unsafe Configurations with Independent Policy

### 23.1. Objective

Build a **simulation checker using Python's standard library**, running no system commands or registry calls. Inputs are synthetic JSON records describing verification status, image config, and Pod security settings. This demonstrates why `signature_ok=True` alone cannot permit deployment.

### 23.2. Synthetic Fixture

~~~python
# SIMULATION: booleans are synthetic inputs, not real
# signature/certificate verification outputs.
cases = [
    {
        "name": "signed-but-root",
        "signature_ok": True,
        "trusted_signer": True,
        "sbom_coverage_ok": True,
        "vuln_gate_ok": True,
        "secret_scan_ok": True,
        "image_user": "0",
        "pod_privileged": False,
        "pod_run_as_non_root": False,
    },
    {
        "name": "signed-but-cve",
        "signature_ok": True,
        "trusted_signer": True,
        "sbom_coverage_ok": True,
        "vuln_gate_ok": False,
        "secret_scan_ok": True,
        "image_user": "10001",
        "pod_privileged": False,
        "pod_run_as_non_root": True,
    },
    {
        "name": "signed-but-privileged-pod",
        "signature_ok": True,
        "trusted_signer": True,
        "sbom_coverage_ok": True,
        "vuln_gate_ok": True,
        "secret_scan_ok": True,
        "image_user": "10001",
        "pod_privileged": True,
        "pod_run_as_non_root": True,
    },
    {
        "name": "all-example-gates-pass",
        "signature_ok": True,
        "trusted_signer": True,
        "sbom_coverage_ok": True,
        "vuln_gate_ok": True,
        "secret_scan_ok": True,
        "image_user": "10001",
        "pod_privileged": False,
        "pod_run_as_non_root": True,
    },
]

def lab_policy_pass(record):
    required_evidence = (
        record["signature_ok"],
        record["trusted_signer"],
        record["sbom_coverage_ok"],
        record["vuln_gate_ok"],
        record["secret_scan_ok"],
    )
    if not all(required_evidence):
        return False
    if record["image_user"] in ("", "0", "root"):
        return False
    if record["pod_privileged"]:
        return False
    if not record["pod_run_as_non_root"]:
        return False
    return True

outcomes = {
    record["name"]: lab_policy_pass(record)
    for record in cases
}
print(outcomes)
assert outcomes == {
    "signed-but-root": False,
    "signed-but-cve": False,
    "signed-but-privileged-pod": False,
    "all-example-gates-pass": True,
}
~~~

### 23.3. Interpreting the Results

**All four records assume a valid signature.** The first three still fail due to root user, CVE gate, or privileged Pod. The last passes **only these simulated checks**, proving nothing about total safety.

### 23.4. Limitations That Must Be Disclosed

- `trusted_signer=True` verifies no real public key or certificate.
- `vuln_gate_ok=True` proves neither fresh DBs nor full package/platform scans.
- `secret_scan_ok=True` does not guarantee zero secrets across all historical layers.
- `image_user="10001"` does not automatically prove PodSpec/host userns or filesystem permissions are safe.
- Effective runtime `securityContext` involves more fields: seccomp/LSMs, capabilities, host networking, `hostPath`, and mount flags.
- Python demo is not OPA/Rego, Kyverno, or a Kubernetes admission controller.

**Never accept builder-supplied booleans as trusted security attestations.** Require security/platform-managed verifiers/admission engines with protected identities, subjects, and policies.

## 24. Lab E — Comparing a Signed-Image Pod with a Hardened Pod

### 24.1. Objective

Two Pods can run **the exact same signed image digest** with vastly different runtime protections. Read YAML and compare policies only; **never apply `privileged: true` Pods** to a cluster.

### 24.2. Pod A: Same Image, Dangerous Runtime Configuration

~~~yaml
# ANTI-PATTERN — read and review only, DO NOT deploy.
apiVersion: v1
kind: Pod
metadata:
  name: demo-unsafe
  namespace: training
spec:
  containers:
    - name: app
      image: registry.example.org/team/demo@sha256:VERIFIED_PLACEHOLDER
      securityContext:
        privileged: true
        runAsUser: 0
        allowPrivilegeEscalation: true
        capabilities:
          add: ["SYS_ADMIN"]
~~~

Do not deploy this pattern: `privileged` and extra capabilities widen attack surfaces; there is no need to run it to see those fields in PodSpec. The image ref uses an invalid placeholder digest.

### 24.3. Pod B: Tighter Runtime Baseline

~~~yaml
# TEMPLATE — substitute a real digest and test app compatibility.
apiVersion: v1
kind: Pod
metadata:
  name: demo-hardened
  namespace: training
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.org/team/demo@sha256:VERIFIED_PLACEHOLDER
      securityContext:
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 256Mi
~~~

This is a **partial template**: the app must support non-root/read-only rootfs; add ServiceAccount, seccomp/LSM, volume mounts for writable paths, network policies, and probes per workload. `runAsNonRoot` does not remove CVEs in app libraries.

### 24.4. Comparison Table

| Attribute | Pod A | Pod B | Does an Image Signature Detect It? |
|---|---|---|---|
| Image reference | Same placeholder digest | Same placeholder digest | Signatures cover **images**, not PodSpecs |
| `privileged` | true | unset | **No** |
| Process UID | 0 | 10001 | **No** when overridden by Pod |
| `allowPrivilegeEscalation` | true | false | **No** |
| Capabilities | add `SYS_ADMIN` | drop `ALL` | **No** |
| Root filesystem | writable default | read-only | **No** |
| CVEs inside image | Likely identical findings | Likely identical findings | **Does not evaluate CVEs** |
| Secret access | Per mounts/RBAC | Per mounts/RBAC | **Does not evaluate permissions** |

**Conclusion:** identical image digests and signatures can yield two completely different security postures. Admission policies must pair image verification with Pod security.

### 24.5. Dry-Run Testing in an Authorized Environment

In a lab cluster enforcing Pod Security Admission, platform owners can test **server-side dry-run** rather than actually creating Pods:

~~~bash
# PSEUDO-COMMAND: run only with complete YAML and proper lab permissions.
kubectl -n training apply --dry-run=server \
  -f reviewed-pod-template.yaml
~~~

Where `--dry-run=server` is supported, admission hooks can execute in dry-run mode; some admission webhooks with side effects or special configs disallow dry-run. **Never treat a successful dry-run as proof all runtime policies passed**; verify real policies and deployment outcomes in valid environments. Never feed Pod A as input if doing so violates lab safety rules.

## 25. Lab F — Multi-Platform and Subject Mismatches in a Signed Release

### 25.1. Objective

Solve a reconciliation-table exercise with synthetic data, requiring no real registry or signing keys.

### 25.2. Context

A release has image index I, child manifest A for `amd64`, and B for `arm64`:

~~~text
I = INDEX_DIGEST_PLACEHOLDER
A = AMD64_MANIFEST_PLACEHOLDER
B = ARM64_MANIFEST_PLACEHOLDER

Signature S1: subject I; signer=trusted-release-bot
SBOM A: subject A; OS+App coverage PASS
SBOM B: absent
Scanner A: PASSED release policy (at time X)
Scanner B: not run
Kubernetes nodes: amd64 + arm64
~~~

### 25.3. Questions

1. Given a valid signature on index I, can the entire release be accepted?
2. Why doesn't Scanner A adequately represent B?
3. If policy requires signatures on **each child manifest**, does index I's signature satisfy it?
4. If the cluster only has amd64 nodes today, can the index lacking arm64 SBOMs go to production without a risk decision?
5. When a scheduler places a Pod onto an arm64 node, what must be checked?

### 25.4. Reasoned Answers

1. **Not yet proven safe**: the signature authenticates index I under trust policy, yet B was neither inventoried nor scanned.
2. Architecture/native code/distro package differences can alter findings.
3. **No**, if rules require individual child manifest signatures; satisfy the exact subject policy.
4. Depends on release/platform policy; block B or block the entire index until coverage exists. Never mark `PASS_ALL_PLATFORMS`.
5. Verify B's subject/signature per policy, scan/SBOM for B, Pod security, and runtime `imageID`; never substitute A's results.

### 25.5. Extension Exercise

Suppose A's signature verifies against an unfamiliar signer outside the team's allowlist. Classify:

~~~text
Cryptographic signature: potentially valid
Authorized signer: FAIL
Image content scan: unknown
Deployment approval: BLOCK
~~~

This is a **trust authority** failure, distinct from signed-but-unsafe content; policy must control both.

## 26. Lab G — Incident Drill with a Signed Image Holding a Synthetic Secret

### 26.1. Objective

Practice response decisions when a scanner discovers a secret trace in a **historical OCI layer of a signed image**. Use strictly synthetic events and tokens; never attempt to revoke real credentials.

### 26.2. Synthetic Event Data

~~~text
LAB-INCIDENT-007
2027-04-05 09:00: CI builds digest A (amd64)
2027-04-05 09:05: Authorized release-bot signs digest A
2027-04-05 09:10: Registry accepts push and production deploys A
2027-04-05 10:30: Layer-aware scan reports LAB_ONLY_TOKEN marker
2027-04-05 10:35: Analyst confirms marker belongs to an older layer
2027-04-05 11:00: Team claims "signature valid, therefore image is safe"
~~~

The marker is a **non-credential string**. In real incidents, never paste credentials into tickets to prove they exist.

### 26.3. Expected Decisions

1. **Never use a passing signature to dismiss a secret finding.**
2. Verify exact image subject digest and layer blob; distinguish false positives from real secrets without exposing raw values.
3. If a real secret: revoke/rotate **immediately per risk**, since `RUN rm` never purges old blobs.
4. Block promotion/redeployment of image A per policy; trace registries/mirrors/nodes that pulled it.
5. Fix Dockerfile/CI secret handling; rebuild cleanly into digest B; run layer-aware secret scans covering historical layers.
6. Scan CVEs/configs and verify provenance/signatures for B; never merely "re-sign A".
7. Deploy B, check Pod `imageID`s, and handle artifact retention/caches per policy.
8. Audit registry access logs, unauthorized pulls/pushes, and potential exposure.

### 26.4. Role Assignment Table

| Role | Duties |
|---|---|
| App owner | Fix Dockerfile/code, verify secret usage and regression tests |
| Security/IR | Triage secret, access scope, incident severity, and evidence |
| PKI/signing owner | Verify signer identity; rotate signing keys only if signs of key compromise appear |
| Registry owner | Audit pulls/pushes/mirrors/retention, quarantine per policy |
| Platform/Kubernetes | Deploy new digest, verify `imageID`s/caches/workloads |
| Risk owner | Approve actions and time-boxed exceptions if required |

A's signature can **remain cryptographically valid** even after A is quarantined. "Dangerous artifact" and "invalid signature" are two separate facts.

### 26.5. Challenge Questions

- Should A's signature be deleted so scanners stop flagging it? **No**; preserve evidence per incident policy.
- Is running `docker rmi` on one node enough to conclude the secret is gone? **No**; account for registry blobs/mirrors/caches.
- Absent signs of signing key compromise, must signing keys rotate solely because an image held a secret? **Not automatically**; evaluate associated exposure separately.
- After rebuilding and validly signing B, what proves B is **actually safer**? **Scans/evidence/changes + runtime verification**, not the signature alone.

## 27. Policy as Code — Signature Verification Is Only One Condition

### 27.1. Multi-Layer Policy Model Example

~~~yaml
# PSEUDO-POLICY: academic model only, NOT a schema to apply
# to OPA/Gatekeeper/Kyverno/Sigstore policy-controller.
image_admission_policy:
  identity:
    require_immutable_digest: true
    trust_publisher_from_central_policy: true
    verify_signature_for_exact_subject: true
    require_expected_signer_identity: true
    verify_attestation_issuer_and_subject: true
  supply_chain:
    require_provenance: true
    require_approved_builder_and_source: true
    require_sbom_for_each_published_platform: true
    require_os_and_application_vulnerability_scan: true
    require_secret_scan_including_layer_history: true
    require_content_and_config_quality_gate: true
  image_config:
    require_nonroot_default_or_approved_runtime_override: true
    review_entrypoint_and_runtime_downloads: true
    reject_confirmed_secrets_in_config_and_layers: true
    review_unmanaged_executables: true
  workload:
    reject_privileged_containers: true
    require_no_privilege_escalation: true
    drop_unneeded_capabilities: true
    require_seccomp_profile: true
    disallow_unapproved_hostpath_and_host_network: true
    enforce_secret_rbac_and_network_policies: true
  lifecycle:
    promote_and_deploy_exact_approved_digest: true
    evaluate_all_container_and_init_images: true
    recheck_on_new_advisories_and_signing_key_revocation: true
    monitor_runtime_imageid_and_policy_drift: true
    exception_requires_owner_approval_and_expiry: true
~~~

These keys **do not exist natively** in Kubernetes. Organizations must implement them in real policy tools backed by evidence stores and tests confirming enforcement. Never paste these keys into a PodSpec assuming Kubernetes enforces them automatically.

### 27.2. Rule Separating Three Outcomes

~~~text
Signature verification: PASS / FAIL / UNKNOWN
Content/security gates: PASS / FAIL / INSUFFICIENT_COVERAGE
Workload admission: PASS / FAIL / NOT_EVALUATED
~~~

Allow promotion/deployment only when **all mandatory conditions pass** or a valid, time-boxed, scoped exception exists per policy. `UNKNOWN` must never flip to `PASS` because signature verification hit a network error.

### 27.3. Signing Builds vs. Approving Releases

An organization may sign every CI build artifact for traceability. If so, issue a separate release attestation proving that image digest passed:

- Per-platform SBOM coverage.
- OS/application vulnerability checks against current advisories.
- Secret scanning and Dockerfile/config audits.
- Publisher/build identity and provenance trust.
- Test results, change approvals, and deployment safeguards.

A *build candidate* signature never automatically becomes a *production release approval*.

### 27.4. Never Trust Evidence Self-Asserted by the Image

Labels like:

~~~dockerfile
LABEL security.scan="passed"
LABEL security.signed="true"
~~~

are arbitrary strings set by whoever built the image. They may get signed along with the image, yet **they never mean an independent scanner ran or policy approved it**. Require evidence from trusted verifiers/scanners/CI with verified identity, subject binding, and audits.

## 28. Verifying Signatures, Config, SBOM, and Runtime Against the Exact Same Digest

### 28.1. Step-by-Step Flow

~~~mermaid
flowchart TD
  R["Requested image reference"] --> D["Resolve approved immutable digest/platform"]
  D --> S{"Signature + signer identity + subject pass?"}
  S -->|"No/Unknown"| STOP["BLOCK + investigate trust/evidence"]
  S -->|"Yes"| P["Verify builder provenance & release approval"]
  P --> INV["Inspect image config, layers, SBOM and content"]
  INV --> V["Vulnerability, secret, malware/config policy"]
  V --> G{"Required gates pass?"}
  G -->|"No/Unknown"| HOLD["Quarantine, remediate or reviewed exception"]
  G -->|"Yes"| K["Validate Kubernetes Pod security + admission"]
  K --> RUN["Deploy verified digest and check Pod imageIDs"]
  RUN --> MON["Monitor new CVEs, drift, key revocation and incidents"]
~~~

### 28.2. Minimum Evidence Set

| Evidence | Required Contents | Why |
|---|---|---|
| Target reference | Registry repository, index/manifest digest, platform | Prevent verifying the wrong image |
| Signature verification | Key/identity/issuer, verify outcome, signature subject | Prove appropriate signer |
| Provenance | Source commit, builder/workflow identity, output digest | Assess build process trustworthiness |
| SBOM | SPDX/CycloneDX, packages, generator/version, subject | Dependency inventory |
| Vulnerability scan | OS/app packages, DB timestamp, fixed versions, triage | Address CVEs on the right artifact |
| Secret scan | Scope merged rootfs and historical layers if available | Prevent shipping credentials/tokens in images |
| Configuration scan | Image `User`/`Env`/`Entrypoint`/labels; Dockerfile policies | Detect unsafe defaults |
| PodSpec policy | Privileged/capabilities/seccomp/hostPath/network/ServiceAccount | Guard runtime privileges |
| Runtime proof | Cluster/namespace/container `imageID`s and rollout status | Confirm exact running digest |
| Incident/audit | Approvals, exceptions, revocations, timestamps | Trace decision history |

Never store raw secrets as evidence. When scanners report a secret, log detector type, path, layer/digest, redacted fingerprint, and ticket/secret owner—never copy raw tokens into reports.

### 28.3. Checking OCI Index/Platforms (Sample)

~~~bash
# Only against registries/images you have permission to access; replace IMAGE_REF.
docker buildx imagetools inspect IMAGE_REF
~~~

This inspects manifests/platforms—it **does not verify signatures** or scan CVEs. To scan child manifests, pass exact platform digests to supporting scanners.

### 28.4. Read-Only Kubernetes Runtime Correlation

~~~bash
# Only in namespaces/labels you are authorized to read.
kubectl -n training get pods -l app=demo -o wide

kubectl -n training get pods -l app=demo \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

kubectl -n training get pods -l app=demo \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.initContainerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
~~~

`imageID` can be a different digest type than the image index; resolve mappings rather than comparing strings mechanically. One verified app container never covers requirements for **sidecar/init containers** in the same Pod.

### 28.5. Verification Over Time

A signed image can remain validly signed for months while new CVEs surface or signing keys get revoked. Separate:

~~~text
Signature status at time T
Risk assessment at time T
Current policy/risk decision at time T+n
Runtime workload state at time T+n
~~~

**Yesterday's signature PASS is not an eternal security approval.**

## 29. Remediating Signed Images That Fail Security Gates

### 29.1. Never "Re-Sign It Clean"

If an image holds CVEs, secrets, or bad configurations, re-running `cosign sign` **fixes nothing**. Fix root causes:

1. Triage findings and confirm exact digest/platform.
2. Identify origin: Dockerfile, base image, dependency, build script, registry, or runtime PodSpec.
3. Fix at the right layer: package/base update, code change, secret removal, entrypoint review, Pod policy change.
4. For real secrets, revoke/rotate in secret managers; never rely on deleting files in merged rootfs.
5. Build a **new** image from trusted inputs, obtaining a fresh manifest/index digest.
6. Generate/reconcile SBOMs; scan OS/app CVEs, secrets, configs/layers; run regression tests.
7. Sign/attest the new digest via authorized release workflows.
8. Promote/deploy exact digest; check actual Pod `imageID`s.
9. Quarantine/retire/retain old artifacts per incident/evidence/rollback policies.

### 29.2. When Only the PodSpec Is Dangerous

If image contents meet baselines yet the Deployment sets `privileged: true` and mounts `hostPath` out of policy, update the **deployment configuration** without necessarily rebuilding the image. To close the finding:

- Reviewed GitOps/manifest change.
- Admission policy passes runtime `securityContext`/host privileges.
- New Pods run compliant config; old Pods replaced or handled per policy.
- No signs of bypassed privileges via admission exemptions.

The image signature stays unchanged because image bytes stay unchanged. That shows why an image scan/signature alone never proves a workload is safe.

### 29.3. When the Image Defaults to Root

Images with `User=""` or `User="0"` can be overridden to non-root at runtime if compatible; however, organizations often require fixing the **image default** so deployments missing `securityContext` remain safe. Have app teams update Dockerfiles and rebuild, backed by admission enforcement in production.

### 29.4. When Static Binaries Lack Complete SBOMs

Record `INSUFFICIENT_COVERAGE` and supplement with build materials, language module SBOMs, binary build info, or appropriate scanners. Never convert `signature valid` into `all dependencies scanned`.

## 30. Runbook When a Signing Identity or Release Workflow Is Compromised

### 30.1. Indicators

- New artifact signed by the right key yet source commit/workflow lies outside the release process.
- Registry tags updated outside approved release windows.
- KMS/signing service shows anomalous audit calls.
- Pipelines from untrusted pull requests received signing secrets, `id-token` rights, or production push rights.
- Signed image contains binaries absent from build inputs or signs of exfiltration.
- Transparency logs/attestations record out-of-allowlist identities/sources.

Never assume a key leaked solely from seeing a CVE; analyze origin evidence.

### 30.2. Action Sequence

| Step | Action | Evidence to Preserve |
|---|---|---|
| 1 | Identify affected digests, signer identities, timestamps, and workloads | Manifest/index digests, signature/attestation records |
| 2 | Temporarily halt promotions from suspect identities per approval | Policy changes, owners, impact |
| 3 | Preserve CI/registry/audit logs without exposing secrets | Tamper-evident timeline |
| 4 | Revoke/rotate keys or credentials where compromise is substantiated | KMS/identity audits, new trust policy |
| 5 | Inspect sources, builders, dependencies, and artifact contents | Provenance, SBOM, binary findings |
| 6 | Rebuild from clean trusted inputs, run full scans, sign with fresh/verified identity | New digest and release attestations |
| 7 | Redeploy workloads; verify `imageID`s/sidecars/init containers | Cluster inventory, rollout evidence |
| 8 | Audit registry mirrors/caches and retention of old digests | Cleanup/quarantine records |
| 9 | Review CI permissions/branch protections/signing policies | Preventive changes/tests |

**Old signatures still pass mathematical verification after a private key is stolen** if verifiers still trust that key. Response can therefore never stop at "re-verify with the same public key".

### 30.3. Handling Time-Boxed Exceptions

If a signed-but-vulnerable image must temporarily run pending a patch, document:

~~~text
finding and image digest/platform
source and affected package/config
runtime exposure and threat model
temporary compensating controls
owner + authorized risk approver
review date + hard expiry
remediation/migration plan
monitoring and re-evaluation triggers
~~~

This is **risk acceptance**, not confirmation of remediation. An exception for image A never transfers to image B or other platforms.

## 31. Misconceptions to Eliminate

| Misconception | Reality |
|---|---|
| "A valid signature means the image has no malware." | Malware can still be signed by a valid signer if builds/reviews are compromised. |
| "`cosign verify` passing means zero CVEs." | `cosign verify` never scans OS/app dependencies. |
| "Having a signature removes the need for non-root." | Image `User`/Pod runtime privileges are separate concerns. |
| "A privileged Pod is safe because the image is signed." | Image signatures do not constrain PodSpecs. |
| "A signed image cannot contain secrets." | Secrets can reside in `ENV`, history, layers, or files. |
| "Deleting a secret with `RUN rm` removes it from the image." | Earlier layer blobs retain the bytes. |
| "An index signature means arm64 was fully scanned." | Per-platform SBOM/CVE/config coverage must be verified. |
| "A signed `:stable` tag is always safe." | Tags are mutable; verify the exact running digest. |
| "Local image ID always equals registry manifest digest." | Config/image IDs and manifest/index digests can differ. |
| "Any verifying public key is acceptable." | Accept only independently approved trusted identities/keys. |
| "Keyless signing permits any OIDC identity." | Pin issuer, certificate identity, and workflow/repo scope. |
| "Signed provenance guarantees the builder wasn't compromised." | Builder trust and materials still need evaluation. |
| "A signed SBOM lists every library." | Generators have coverage gaps, especially static/bundled code. |
| "Signed VEX automatically closes CVEs." | Verify issuer, justification, subject, and review. |
| "Digest pinning replaces registry HTTPS." | Digests do not protect tokens/metadata on the wire. |
| "Registry TLS guarantees image publisher." | TLS server identity differs from signer/publisher identity. |
| "Label `security.passed=true` is trusted evidence." | Self-set builder metadata never replaces scanners/attestations. |
| "Merging a fix PR means all workloads are patched." | Build new digest, scan, deploy, and check `imageID`s. |
| "Admission verification manages existing Pods automatically." | Admission does not reconcile live workloads on CVE/key updates. |
| "Zero findings means total safety." | Unknown dependencies, coverage limits, and zero-days remain. |
| "Re-signing a vulnerable image is remediation." | Signing does not fix vulnerable bytes. |
| "If a CI pipeline can sign, every release is approved." | Signing authority and release promotion approval may require separation. |

## 32. Practical PASS / REVIEW / BLOCK Decision Scenarios

### Scenario 1 — Valid Signature yet Root User

`cosign verify` passes; Docker image config has `User=""` and the workload omits `runAsNonRoot`.

**Conclusion:** fails non-root policy; requires Dockerfile/Pod config review and tests. Do not jump to assuming the image holds malware.

### Scenario 2 — OS Package Has a Patched CVE Available

Image signed by the release bot contains a distro package with a vendor-published fixed version.

**Conclusion:** update base/package, rebuild, scan, and sign a **new digest**; never suppress solely because the signature matched.

### Scenario 3 — CI Signs Every Feature-Branch Build

An untrusted PR can trigger CI build/sign under the release account.

**Conclusion:** signing identity lacks proper release trust. Restrict `id-token`/push rights, enforce branch protection and approvals, and separate build signatures from production release attestations.

### Scenario 4 — Image Signature Key Not on Allowlist

Signature verifies against a key supplied by the image pusher, yet that key is unapproved.

**Conclusion:** cryptographically valid yet unauthorized signer → **BLOCK** per policy.

### Scenario 5 — OCI Index Signed, Only `amd64` Scanned

Multi-arch release ships `amd64`/`arm64`, with OS/app scans run only for `amd64`.

**Conclusion:** insufficient evidence to PASS all platforms; add `arm64` checks or restrict deployment scope explicitly.

### Scenario 6 — Signed SBOM Misses Static Go Binary Dependencies

SBOM lists a handful of OS packages while the `scratch` image holds a static Go executable.

**Conclusion:** coverage gap requiring binary/module build info/source SBOM/provenance; never treat "zero findings" as safe.

### Scenario 7 — Secret Found Inside Layer of a Signed Image

A real token was deleted in a newer layer, yet scanners detect it in an older blob.

**Conclusion:** revoke/rotate if exposed, rebuild cleanly, audit registries/mirrors/caches; signatures do not provide confidentiality.

### Scenario 8 — Privileged Pod Running the Same Signed Image

Identical digest/signature in staging and production; production sets `privileged: true`.

**Conclusion:** separate admission/PodSpec security review required. Image signatures do not validate `privileged` flags.

### Scenario 9 — Signed Image Downloads Code at Startup

`ENTRYPOINT` runs a script pulling unpinned code from the Internet.

**Conclusion:** runtime behavior is unbound by image bytes post-startup; eliminate runtime downloads or verify source/digest, restrict network egress, and monitor.

### Scenario 10 — Signer Identity Matches, Builder Compromised

CI signing workflow is legitimate, yet builder caches or dependency mirrors were compromised.

**Conclusion:** audit build provenance/materials, reconcile image contents, and rebuild from trusted inputs; signatures do not prove clean builds.

### Scenario 11 — Registry Tag Changed Post-Verification

CI verified signature for digest A; CD deployed a mutable tag now pointing to B.

**Conclusion:** TOCTOU; deploy/promote exact verified immutable digests.

### Scenario 12 — Same Signature, Scanner DB Detects New CVE

Image digest unchanged, signature still valid; updated scanner reports a High CVE.

**Conclusion:** vulnerability re-triage per threat model/SLA; patch/rebuild as needed. Signature validity and current risk status are orthogonal dimensions.

### Scenario 13 — VEX `not_affected` Targets Different Subject

Signed vendor VEX applies to another product/digest/configuration.

**Conclusion:** do not suppress; verify subject, justification, issuer, and applicability.

### Scenario 14 — Release Pipeline Checks Only One Container

App image validly signed, yet Pod carries out-of-policy init container and sidecar.

**Conclusion:** check all `imageID`s and signature/scan coverage across the entire workload per policy.

### Scenario 15 — Signed Image Carries `security.pass=true` Label

Builder added the label to the image itself.

**Conclusion:** labels are not independently verified security evidence; rely on independent controls bound to the exact subject.

### Scenario 16 — Scanner Outage Prevents Execution

Signature verification passes; vulnerability scanner/service fails to respond.

**Conclusion:** `SCAN_UNKNOWN`, never auto-`SCAN_PASS`. Enforce fail-safe release policy, retries, or authorized/audited emergency exceptions—never silently bypass.

### Review Questions

1. **Do signatures patch CVEs?** No.
2. **Do signatures hide secrets in layers?** No.
3. **Do image signatures verify `privileged` in PodSpecs?** No.
4. **Is any arbitrary public key a trust anchor?** No.
5. **Does signing an index prove scanners ran on every architecture?** No.
6. **Can a signed SBOM omit packages?** Yes.
7. **Can build provenance be inaccurate/incomplete even when signed?** Yes, if builder/issuer/scope are untrusted or incomplete.
8. **When a signed image contains a real secret, must the token rotate?** Yes, if exposure is possible, per runbook.
9. **After deploying by digest, are runtime checks still needed?** Yes.
10. **Do registry HTTPS and image signing replace each other?** No.
11. **Can a validly signed image be blocked by Pod Security Admission?** Yes.
12. **Is a blob signature automatically an OCI image signature?** No.

## 33. Practical Checklist Before Running Signed Images in Production

### A. Right Artifact and Right Trust Authority

- [ ] Registry/repository and image reference clearly defined.
- [ ] Image selected by **immutable manifest/index digest** at promotion/deployment.
- [ ] Index, child manifests, config ID, and layer digests distinguished.
- [ ] Signature verified against exact **subject digest** and artifact type.
- [ ] Public key/certificate/issuer not blindly fetched from an image-proposed source.
- [ ] Signer identity belongs to an allowlist scoped to service/repository/workflow/environment.
- [ ] For keyless signing, both issuer and certificate identity verified, not merely "verified".
- [ ] Procedures ready for key revocation, identity compromise, and trust-root rotation.
- [ ] Candidate build signatures separated from production release approvals per policy.
- [ ] Registry HTTPS verifies CA/SAN and auth tokens are least-privilege.

### B. Image Configuration

- [ ] Reviewed `Config.User`; non-root default or valid runtime override enforced.
- [ ] Reviewed `Entrypoint`/`Cmd` and startup download/exec scripts.
- [ ] Audited `Config.Env`/labels/history for secrets or weak settings **without leaking sensitive values**.
- [ ] Reviewed image history and layer-aware secret findings where required by policy.
- [ ] Audited executables/binaries unmanaged by package managers.
- [ ] Avoided EOL base images or uncontrolled mutable tags without review.
- [ ] Image metadata never mistaken for independent approval evidence.
- [ ] Tested application compatibility with non-root and read-only rootfs.

### C. Components and Vulnerabilities

- [ ] SBOM generated from exact final image digest/platform, not solely source repo.
- [ ] SBOM reconciled against package DBs and installed language dependencies where possible.
- [ ] OS package scans use distro/vendor advisories and full versions/revisions.
- [ ] App dependency scans cover direct/transitive/bundled code where feasible.
- [ ] File/binary/secret scans document explicit coverage.
- [ ] Scanner versions, vulnerability DB timestamps, and warnings/cataloger exclusions saved.
- [ ] Never equate "zero findings" or "unknown coverage" with "safe".
- [ ] Process exists to re-evaluate running digests whenever new CVEs publish.
- [ ] Owners/SLAs and time-boxed exceptions maintained for unpatched risks.

### D. Multi-Platform and Attached Artifacts

- [ ] OCI index and child manifests enumerated.
- [ ] Every published platform has matching SBOM/scan/config evidence.
- [ ] Index signatures distinguished from per-child manifest signature rules.
- [ ] Signed SBOM/provenance/VEX verified for issuer, subject, and completeness/applicability.
- [ ] CI build/test/scan/sign/promote target **the exact same digest** or verified mappings.
- [ ] Never declare `arm64` compliant from `amd64` scan results.
- [ ] Never trust self-declared `pass=true` attestations from unapproved sources.

### E. Kubernetes / Runtime

- [ ] Pods omit `privileged: true` unless explicitly policy-approved.
- [ ] `allowPrivilegeEscalation: false` and unneeded capabilities dropped per workload.
- [ ] Non-root UID/GID, filesystem permissions, and seccomp/LSM applied appropriately.
- [ ] `hostPath`/`hostPID`/`hostNetwork` and device mounts controlled.
- [ ] `ServiceAccount`/RBAC, secrets, and network egress follow least privilege.
- [ ] Resource limits/probes, node security, and runtime monitoring evaluated.
- [ ] Admission enforces **both signature/artifact policies and PodSpec security policies**.
- [ ] All application, init, and sidecar images tracked in inventory.
- [ ] Actual Pod `imageID`s correlated against verified digests post-rollout.
- [ ] Existing running workloads monitored when policies/CVEs/key statuses change.

### F. Auditing and Incident Response

- [ ] Recorded signer identity, subject digest, provenance, scan/approval/exception references.
- [ ] Protected registry push/pull audits and signing service logs.
- [ ] Runbooks exist for secret exposure in OCI layers and credential rotation.
- [ ] Runbooks exist for signing-key compromise and artifact quarantine.
- [ ] Zero raw tokens, private keys, or secret values in reports/CI logs.
- [ ] Rollback plans avoid blindly reverting to old vulnerable digests.
- [ ] Registry caches/mirrors/old image retention managed per incident policy.
- [ ] Evidence suffices to confirm remediation scope, not merely valid signatures.

## 34. Practical Evaluation Rubric

| Criterion | Meets Expectations | Needs Improvement |
|---|---|---|
| Separating signatures from content | Accurately contrasts integrity/identity vs. safety | Claims "validly signed means zero CVEs" |
| Image digests | Distinguishes tags, index/manifest/config digests | Uses local image ID as registry digest baselessly |
| Trust model | Specifies trusted signer, issuer/identity, and subject | Accepts arbitrary public keys from images |
| Metadata review | Inspects `User`, `Env`, startup behavior | Looks solely at signing results |
| Secret risk | Addresses historical layers and rotation on real leaks | Claims `RUN rm` purges old blobs |
| Vulnerability management | Uses SBOMs, OS/app scans, vendor advisories, DB freshness | Re-signs to "patch CVEs" |
| Multi-platform | Audits child manifests/scans | Substitutes amd64 scans for arm64 |
| Runtime security | Evaluates PodSpec/capabilities/privileged/seccomp | Assumes image signatures govern PodSpecs |
| Labs A/B | Distinguishes JSON blob signing from OCI image signing | Claims an image is signed after signing only a blob |
| Labs C/D/E | Demonstrates signed-but-unsafe with safe simulated data | Deploys real privileged Pods to test |
| Incident response | Covers triage/quarantine/rebuild/rotate/verify `imageID`s | Merely deletes signatures or tags |
| Evidence | Separates PASS/FAIL/UNKNOWN alongside coverage limits | Treats developer-supplied booleans as trusted proof |

### 34.1. Sample Deliverable Structure

A solid report covers:

1. **Part A — Artifact identity:** source commit, image reference, digest type, platform, and signer trust.
2. **Part B — Signatures:** verify outputs or exact simulation notes, highlighting authenticity boundaries.
3. **Part C — Contents:** image config review, SBOM/CVE/secret/config coverage, and findings.
4. **Part D — Deployment:** Pod runtime controls, `imageID`s, and init/sidecars.
5. **Part E — Decision:** allow/block/review with technical rationale, owner, deadline, and remediation plan.
6. **Part F — Evidence hygiene:** synthetic markers only; zero real private keys or tokens.

Neither a production registry nor a live Kubernetes cluster is mandatory to pass. For simulated labs, explicitly note **not verified in production**; never mark `PASS` for unaccessed/untested systems.

### 34.2. Cleaning Up Lab Data and Images

~~~bash
# Delete ONLY the lab image you built.
docker image rm local/image-verification-010:root-lab

# Inspect the directory before deleting. Never run if LAB_DIR is empty/wrong
# or holds non-lab data.
printf 'LAB_DIR=%s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
~~~

If and **only if** you confirmed `LAB_DIR` is the dedicated temp directory created by `mktemp`, remove only this lesson's files:

~~~bash
rm -f -- "$LAB_DIR/Dockerfile" "$LAB_DIR/.dockerignore"
rm -f -- "$LAB_DIR/unsafe-image-report.json"
rm -f -- "$LAB_DIR/changed-image-report.json"
rm -f -- "$LAB_DIR/cosign.key" "$LAB_DIR/cosign.pub" "$LAB_DIR/config.sig"
rmdir -- "$LAB_DIR"
~~~

Never run `rm -rf "$LAB_DIR"` on unchecked variables, and never run `docker system prune` on shared machines. Standard file deletion does not guarantee cryptographic erasure on SSDs/snapshots; **lab keys must never serve as real signing keys or sit in shared backups/syncs**.

## 35. References

CLI tools and syntax evolve across versions. Before deploying in CI/production, consult official documentation matching your **deployed versions**, identity trust model, and internal policies:

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, layer digests, and whiteouts.
2. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — how registries distribute artifacts and APIs.
3. [OCI Reference Types / Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — image index structure for multi-platform images.
4. [Sigstore — Cosign documentation](https://docs.sigstore.dev/cosign/) — image signing, verification, identity, and bundle/trust config.
5. [Sigstore — Overview](https://docs.sigstore.dev/) — keyless certificates and transparency logs in the trust ecosystem.
6. [Sigstore policy-controller](https://github.com/sigstore/policy-controller) — one approach to enforcing signature/attestation policies; check capabilities/versions.
7. [SLSA Specification](https://slsa.dev/spec/) — build provenance and build-process trustworthiness.
8. [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — reading image configs.
9. [Docker — Image history](https://docs.docker.com/reference/cli/docker/image/history/) — build history (does not replace file inventories).
10. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — separating builders and runtime.
11. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts instead of baking secrets into images.
12. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — SBOM/provenance attached to build outputs.
13. [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/) — base hygiene, caching, and security tradeoffs.
14. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tags/digests, image pulls, and deployment behavior.
15. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged, Baseline, and Restricted.
16. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforcing Pod Security levels per namespace.
17. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `runAsNonRoot`, capabilities, seccomp, and privilege escalation.
18. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — API request evaluation mechanics and admission limits.
19. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — complementary network isolation.
20. [SPDX Specifications](https://spdx.dev/specifications/) — SBOM package identifiers and relationships.
21. [CycloneDX Specification](https://cyclonedx.org/specification/) — BOM components, dependencies, and vulnerability-related metadata.
22. [Anchore Syft](https://github.com/anchore/syft) — generating SBOMs for OCI images and software packages.
23. [Anchore Grype](https://github.com/anchore/grype) — matching OS/app components against vulnerability intelligence.
24. [Trivy documentation](https://trivy.dev/latest/docs/) — image vulnerability, secret, and misconfiguration scanning; verify per-scanner capabilities.
25. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — Docker hardening and runtime risks.
26. [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Kubernetes workload controls.
27. [NIST NVD](https://nvd.nist.gov/) — CVE/advisory metadata (does not replace vendor/distro security trackers).
28. [CISA — SBOM resources](https://www.cisa.gov/sbom) — inventory and software supply-chain transparency.

## 36. Summary: Signatures Verify Origin and Bytes, Not Safety Certificates

A valid image signature is an **important control** for catching artifacts with mismatched subjects or untrusted publishers. Yet whether signed with Cosign, keyless identities, or another system, signatures **do not alter image contents** and **do not govern runtime privileges granted to containers**.

Core risks that can persist inside a validly signed image:

- **Unsafe image configs:** root default, secrets in `ENV`/history, startup scripts downloading code, or weak trust flags.
- **Dangerous contents:** OS/app CVEs, uninventoried vendored/static binaries, supply-chain malware, secrets in historical layers.
- **Weak build pipelines:** compromised builders, leaked keys/identities, auto-signing outputs that bypassed security gates.
- **Wrong subjects:** checking tags instead of digests, signing indexes without scanning each platform, signed SBOMs or VEX for a different running image.
- **Over-privileged runtimes:** `privileged` Pods, `hostPath`, excessive capabilities, broad ServiceAccount/RBAC, or missing network policies—all possible without changing the image signature.

Trustworthy releases require **an evidence chain bound to the exact same digest**: trusted signer identity → provenance from approved builders → SBOMs and OS/app/secret/config scans → Pod/Kubernetes policies → digest-pinned deployment → `imageID` verification and continuous monitoring. When any gate fails, **fix the root cause**, rebuild/scan/sign a new digest, or obtain a properly authorized, time-boxed risk acceptance.

In **DEVSECOPS_CONTAINER_SECURITY**, the essential question is not merely **"Does this image have a valid signature?"**, but **"Who signed which exact artifact, are its contents and configuration dangerous, what did the pipeline verify, and under what privileges is Kubernetes running it right now?"**
