# Image registry

An image registry is a service that stores, manages, and distributes container images for build, testing, deployment, and operations workflows. A registry typically stores OCI images or Docker-compatible images by repository, tag, and digest; it can also manage access permissions, metadata, signatures, provenance, SBOMs, vulnerability scans, and retention policies.

In the container and Kubernetes attack surface, the registry is a trust boundary between source code, build systems, artifacts, and runtime environments. If an attacker can push a malicious image, overwrite a deployed tag, read private images, or steal pull/push credentials, they can impact workloads across multiple environments. An image built from trusted source can still be replaced during publishing, mirroring, promotion, or pulling if the supply chain is not protected end-to-end.

Secure registry management requires defining who has publish and pull permissions, which pipeline images come from, how contents are identified, how origin and vulnerabilities are verified, how deployments pin by digest, and how images are revoked when compromise is detected. The registry must be treated as a critical production component with an owner, configuration baseline, audit logs, and a recovery plan.

## 1. Role of the image registry in the container lifecycle

A typical container flow consists of these steps:

1. Developers modify source code and dependencies.
2. The CI pipeline checks source, runs tests, and builds the image.
3. The build system attaches metadata, tags, and digests to the image.
4. The image is pushed to the registry.
5. The registry stores the image manifest, config, and layers.
6. Scanners, signers, or provenance systems evaluate the artifact.
7. A promotion workflow advances approved images to the next environment.
8. Kubernetes or the runtime pulls the image according to the declared reference.
9. Workloads run the image and are monitored at runtime.

Each step creates a trust boundary. Push permission to a production repository can allow changing the code that runs in a cluster. Pull permission can expose source code, internal packages, or information accidentally embedded in layers. Registry admin permissions can affect multiple repositories and environments.

A registry is not merely file storage. It participates in software origin control, artifact integrity, deployment authorization, and incident response capability.

## 2. Core components and terminology

| Component | Meaning | Protection points |
|---|---|---|
| Registry | Service managing and distributing images | Endpoints, identities, configuration, and audit |
| Project/namespace | Scope organizing repositories | Access control and environment boundaries |
| Repository | Group of images by application or component | Owner, policies, and push/pull permissions |
| Tag | Human-readable reference name such as `v1.4.2` or `stable` | Can be moved if not locked |
| Digest | Hash-based content identifier, typically `sha256` format | Used to pin the exact artifact |
| Manifest | Describes image config, layers, and platform | Integrity and relationships among components |
| Layer | Filesystem layers making up the image | Secrets, packages, and leftover data in layers |
| Image index | References multiple images by CPU architecture or platform | Ensures all platform variants are checked |
| Robot/service account | Automated identity for pipelines or workloads | Scope, lifetime, and credential rotation |
| Signature | Cryptographic proof of who or which system signed an artifact | Trust roots, keys, and verification policies |
| Attestation/SBOM | Metadata on build or software components | Origin, binding, and verifiability |

Tags are useful for humans but are not immutable identifiers. A digest is bound to specific content; when the content changes, the digest changes as well. For production deployments, digest-based image references prevent cases where a tag is updated after review.

## 3. Threat model and trust boundaries

Before designing permissions and policies, identify the relevant actors and attack paths:

- Developers with permission to modify source or Dockerfiles.
- CI runners with permission to read source, fetch dependencies, and push images.
- Registry administrators with repository or configuration management privileges.
- Scanners and signers that can read images, generate reports, or sign artifacts.
- Deployment controllers with permission to select images for workloads.
- Kubernetes nodes or runtimes holding image pull credentials.
- External users or partners able to access public repositories.
- Mirroring or replication systems transferring images between registries.

Scenarios to consider:

- Push credentials are stolen and used to publish malicious images.
- A production tag is overwritten after the image was approved.
- A CI runner is compromised and produces an artifact not matching source.
- A public image spoofs a name or tag closely resembling an official image.
- The registry is configured with unintended anonymous pull or push.
- An image contains secrets in an old layer even though the file was deleted in a later layer.
- A mirror or cache distributes an image that is no longer trusted.
- Nodes use overly broad credentials to pull images from unnecessary repositories.
- Scanners miss a platform variant or new image.
- A revoked image continues running in a cluster or remains cached on nodes.

The threat model must connect assets, actors, trust boundaries, credentials, actions, and impact. For each repository, it is necessary to know which images are allowed to run in which environments and who is responsible for approvals.

## 4. Repository classification and public access

Not all images have the same access requirements. Repositories can be classified as:

- **Public image:** actively published for the community or external users.
- **Internal base image:** foundational image maintained by the organization and used across multiple projects.
- **Application image:** artifact of a specific service or product.
- **Build/test image:** tools and images used in CI.
- **Release image:** tested artifact permitted for deployment.
- **Restricted image:** contains components or code under restricted access scope.

For each repository, record the owner, purpose, data classification, target environments, authorized users, and public/private policy. Do not use a single shared repository with broad permissions for development, staging, and production if permissions and promotion flows can be separated.

Public pull may be valid for open-source images or publicly released images. Public push must be tightly controlled and should only exist with an explicit public publishing design. Do not leave anonymous access enabled by default configuration or testing.

Review both permissions inherited from projects/organizations and repository-specific permissions. A private repository might still be shared with external accounts or groups via another policy.

## 5. Authentication and registry authorization

The registry must authenticate identities for administrative actions, push, pull, delete, repository creation, and policy changes. Authorization should follow least privilege and separation of duties.

Principles:

- Developers do not by default have push permissions to release or production repositories.
- CI jobs may push only to required repositories and namespaces.
- Deployment systems only need to pull approved images.
- Scanners only need to read images and write scan results to permitted locations.
- Signers may sign only artifacts meeting pipeline conditions.
- Registry administrators are managed via dedicated groups, MFA, and auditing.
- Separate permissions for deleting images, changing policies, managing users, and managing signing keys.
- Review cross-project, cross-account, and external collaborator permissions.

Prefer workload identity or short-lived credential mechanisms over static passwords. If robot accounts or service accounts must be used, create separate identities per pipeline, environment, or function; set minimal scope; store secrets in a secret manager; limit lifetimes; and rotate when owners or systems change.

Do not share a single push account across multiple developers or pipelines. When a credential is leaked, distinct identities help pinpoint the source and revoke the exact scope.

## 6. Protecting registry credentials and endpoints

Registry credentials can appear in CI variables, runner environments, Docker configs, Kubernetes Secrets, developer workstations, or logs. All places where credentials are stored and used must be controlled.

Measures:

- Do not hardcode tokens or passwords in Dockerfiles, source code, or scripts.
- Do not pass secrets via build arguments if the value may be saved in image metadata or build history.
- Use a secret manager or dedicated build secret mounts.
- Mask secrets in CI logs and restrict log read permissions.
- Do not store credentials in unnecessary artifacts or caches.
- Use separate credentials for pull and push.
- Restrict node or workload permissions to required repositories.
- Revoke credentials when a runner, node, or account is compromised.
- Check developer workstations and automation configs during incidents.

Clients may store login credentials in config files or credential helpers. Understand how tools encrypt, store, or invoke credential stores on each platform. Do not treat the config file residing in a home directory as sufficiently secure.

Clients, CI runners, nodes, and registries exchange manifests, layers, and credentials over the network. Use HTTPS/TLS, verify certificate chains and hostnames, manage certificate renewal/revocation, restrict administrative endpoints, and do not disable certificate verification to work around temporary errors in production. Internal registries still require TLS because traffic may traverse nodes, overlay networks, VPNs, or proxies.

## 7. Tag immutability and digest-based deployment

Tags like `latest`, `stable`, or `v1.2.3` are reference names. Depending on the registry and policy, tags can be moved to point to a different manifest. This can cause the same manifest deployed today and tomorrow to run different content.

Measures:

- Enable immutable tags for release repositories if supported by the platform.
- Use version or release ID tags for traceability.
- Pin production images by digest.
- Record the digest in deployment manifests, release records, and provenance.
- Do not use floating tags like `latest` for production workloads.
- When promoting an image, keep the exact same digest instead of rebuilding the same source in each environment.
- If a rebuild is necessary, treat it as a new artifact and re-run verification, signing, and approval workflows.
- Check for duplicate tags, moved tags, and untagged manifests.

Example of a digest-based image reference:

~~~yaml
spec:
  containers:
    - name: api
      image: registry.example.test/platform/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The digest in this example is an illustrative value. In actual deployments, obtain the digest confirmed by the registry and pipeline. A digest fixes the content but does not by itself prove the image is secure or from a trusted source; signatures, provenance, and policies must also be combined.

## 8. Image signing and signature verification

Image signing provides evidence that an artifact was signed by a trusted identity or key and that its contents have not changed since signing. Deployment systems can verify signatures before allowing images to run.

The design must define:

- Who or which pipelines are allowed to sign.
- Whether keys are managed via KMS, HSM, keyless identity, or another appropriate mechanism.
- Which trust roots and identities are accepted.
- Which digest the signature is bound to.
- How certificates, issuers, subjects, and signing timestamps are verified.
- Signing key rotation and revocation procedures.
- How missing, invalid, or expired signatures are handled.
- Where signatures are stored and how they are mirrored/replicated alongside images.

Tools such as Sigstore Cosign can support signing and verifying OCI artifacts. Regardless of tool, policies must verify the exact digest and authorized identity. Checking only that "a signature exists" is insufficient if an attacker can also sign using an untrusted identity.

Signing does not guarantee source code is free of vulnerabilities. It provides evidence of origin and integrity under a trust policy; scanners, reviews, and build provenance remain necessary.

## 9. Provenance, attestation, and SBOM

Provenance describes where an artifact was created and through what process. Attestations can contain information about the source repository, commit, builder identity, build workflow, build parameters, and dependencies.

Useful provenance should answer:

- Which source repository and commit produced the image?
- Which builder or CI workflow performed the build?
- Did the build run in a controlled environment?
- Which dependencies and base images were used?
- Which artifact digest corresponds to the build?
- Were required reviews and approvals present?
- Is the build reproducible or verifiable?

Generate provenance in a trusted pipeline, sign or protect the attestation, and link it to the image digest. Admission policies can require provenance to satisfy conditions before workloads are created.

A Software Bill of Materials (SBOM) lists software components in an image, such as OS packages, libraries, runtimes, and application dependencies. An SBOM helps identify which images are affected when a library receives a CVE or when license policies change.

Verify the issuer, signature, subject digest, and policy of provenance/SBOMs. Do not trust metadata simply because it sits alongside the image in the registry. If an attacker controls the builder or signing identity, metadata could describe a malicious build while remaining cryptographically valid.

## 10. Vulnerability scanning and base image hygiene

Image scanning typically inspects:

- OS packages and versions.
- Application dependencies.
- Known vulnerabilities and severity levels.
- Embedded secrets or credentials.
- Malware or anomalous contents per scanner capability.
- Misconfigurations in image metadata or Dockerfiles if supported by the tool.
- End-of-support or unmaintained base images.

Scanning has limits: it may miss package data, fail to detect logic flaws, fail to assess runtime behavior, and produce false positives. Consider exploitability, exposure, workload privileges, available patches, and application criticality.

Generate the SBOM at build time, bind it to the digest, and store results for later queries. Re-scan images periodically because vulnerability databases change even when the image does not. When a new CVE is discovered, identify every workload running an affected digest.

Base images directly affect every derived image. Prefer official or organization-approved base images, select supported versions, pin by digest where appropriate, update packages, use multi-stage builds, and remove unnecessary tools from runtime images. Do not merely update a tag and assume the artifact is patched; rebuild, re-scan, re-sign, and promote the new image.

## 11. Secrets and sensitive data in image layers

Deleting a secret file in a later layer does not remove its contents from earlier layers. Because an image consists of multiple layers, credentials can still be recovered from layer history or manifests even if the final filesystem does not show the file.

Common leak sources:

- Copying `.env` files, credentials, or private keys into the build context.
- Putting tokens in Dockerfiles or build arguments.
- Recording secrets in build command history.
- Copying unnecessary source, test fixtures, or backups into the runtime image.
- Leaving secrets in caches or intermediate layers.
- Writing credentials into build logs or package configs.
- Packaging production configuration files into the image.

Measures:

- Use `.dockerignore` or an equivalent build context mechanism.
- Use BuildKit secret mounts or the builder's secret mechanism.
- Do not place secrets in layers, default environment variables, or image labels.
- Use a runtime secret manager or Kubernetes Secrets with appropriate protections.
- Scan images and build contexts before publishing.
- If a secret was ever placed in an image, treat it as exposed: revoke and rotate it, then build a clean image.
- Use multi-stage builds and copy only needed runtime artifacts.

Do not rely on removing the secret from the Dockerfile or building a new image to conclude the old credential is safe. If the old layer was ever pushed, it may still exist in registries, mirrors, caches, or other copies.

## 12. CI/CD and image publishing permissions

The CI pipeline is one of the highest-privilege points in the container supply chain. Runners can read source, fetch dependencies, access secrets, push images, and sometimes update deployments.

Protections needed:

- Runners use managed and updated images/toolchains.
- Jobs run with least privilege per repository and branch.
- Pull requests from forks or untrusted sources cannot access publishing secrets.
- Separate build/test from release/publish where needed.
- Protected branches, required reviews, and approvals for release workflows.
- Pin critical actions/plugins/dependencies by version or digest where appropriate.
- Restrict runner network egress.
- Protect caches and artifacts between projects.
- Prevent untrusted jobs from writing to release repositories.
- Audit pushes, tags, signing, and promotions.

Push credentials should be issued right before the publish step and revoked or expired once the job completes. Avoid storing long-lived tokens on shared runners or allowing all pipelines to share a single identity with write access across the entire registry.

## 13. Promotion across environments

Promotion is the process of moving the same artifact across environments with progressively stricter controls. The secure approach is typically to build once, verify, and promote the same digest rather than rebuilding independently for each environment.

A reference flow:

1. Build the image from a specified commit.
2. Generate digest, SBOM, and provenance.
3. Scan the image and evaluate policies.
4. Sign the digest with an approved release identity.
5. Deploy to staging by digest.
6. Run integration, security, and acceptance tests.
7. Record approval and promote that exact digest.
8. Production admission verifies signature, provenance, and policy.
9. Monitor runtime and link workloads to digests.

If the registry uses multiple repositories or mirrors, ensure the digest remains unchanged and signatures/attestations are forwarded, or re-verified under the corresponding mechanism. Do not copy an image, modify its contents, and still treat it as the same release.

## 14. Kubernetes image pulls and imagePullSecrets

Kubernetes nodes must fetch images from the registry before starting containers, unless the image is already present and policy allows using cache. Pull credentials can be configured via `imagePullSecrets`, service accounts, or node credential provider mechanisms depending on the platform.

Points to review:

- Namespaces and workloads reference only permitted registries/repositories.
- `imagePullSecrets` reside in the correct namespace and are used only by required workloads.
- Service accounts do not have broader Secret read permissions than needed.
- Kubernetes Secrets are encrypted at rest per cluster configuration and restricted via RBAC.
- Pull credentials are scoped to read-only access for required repositories.
- Node roles or managed identities do not have permission to pull the entire registry unless needed.
- Registry passwords are not embedded in manifests, public Helm values, or Git.
- Production image references use digests.
- Admission policies check registry allowlist, signatures, and provenance.

Example declaring an image by digest with a pull secret:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      imagePullSecrets:
        - name: registry-readonly
      containers:
        - name: orders-api
          image: registry.example.test/platform/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          imagePullPolicy: IfNotPresent
~~~

This example only illustrates structure; digest and secret names must come from the actual system. `IfNotPresent` may use cached images already on the node; the digest still pins the intended content. Pull policies must consider how images are updated and requirements for re-verifying artifact origin.

## 15. Admission control and runtime policy

Admission control can prevent workloads from using non-compliant images before objects are persisted or run. This is a critical layer for enforcing registry rules consistently across the cluster.

Policies can require:

- Use only registries or repositories on an allowlist.
- No floating tags like `latest` for production workloads.
- Images must be pinned by digest.
- Images must have valid signatures from trusted identities.
- Provenance must come from an approved builder/workflow.
- SBOMs and scan results must meet policy thresholds.
- Images have no CVEs exceeding thresholds or have an approved exception.
- Workloads cannot use images from unlisted public repositories.
- Used images must have an owner and release record.

This can be implemented via admission controllers, policy engines, or equivalent platform features. Test in audit mode before enforcing to understand impact on existing workloads. Exceptions must have an owner, justification, expiration, and compensating controls.

Admission control does not replace runtime security. A valid image can still be exploited via container configuration, Linux privileges, secrets, network policy, or application bugs. Image trust must be combined with runtime hardening.

## 16. Replication, mirrors, caching, and retention

Organizations may use registry mirrors or caches to reduce latency, support restricted network zones, or maintain availability when the primary registry is unavailable. These components introduce additional trust boundaries.

Determine:

- Which registries the mirror pulls from and under what policy.
- Whether digests and signatures are verified after replication.
- Whether caches retain revoked images or old tags.
- Whether replication transfers SBOMs, signatures, and attestations.
- Who has permission to change upstream, mirror rules, and cache policies.
- Whether pulls, pushes, replication, and deletions are audited.
- Whether the registry has backup, restore, and disaster recovery.
- Whether retention keeps artifacts needed for rollback and investigation.

Mirrors should not automatically trust all upstream repositories. Use an upstream allowlist, verify digests and provenance, and record image origin. If upstream is compromised, identify which mirrors received affected artifacts.

The registry needs a lifecycle policy to manage capacity, but deleting the wrong artifact can break rollback, investigation, or recovery. Define which repositories need long retention, which tags/digests are protected, who can delete, how garbage collection handles manifests/layers, and retention periods for signatures, SBOMs, provenance, and scan reports.

Do not delete an image suspected of compromise before preserving needed evidence. Quarantine or block pulls first, save the digest, manifest, signature, scan report, and audit events, then clean up per the incident process.

## 17. Handling compromised images or registries

When a malicious image, exposed credential, or unauthorized registry access is detected, address both artifacts and running workloads.

Reference procedure:

1. Identify the registry, repository, digest, tag, timestamp, and involved identity.
2. Preserve manifests, layer metadata, signatures, provenance, SBOMs, scan reports, and audit logs.
3. Pause pushes or pulls within the needed scope; quarantine suspected artifacts.
4. Revoke potentially exposed credentials, tokens, robot accounts, or signing keys.
5. Identify the pipeline, runner, source commit, and upstream dependencies that produced the artifact.
6. Locate related digests across deployments, pods, node caches, and registry mirrors.
7. Block new rollouts and replace workloads with verified images.
8. Assess runtime behavior and data that may have been accessed.
9. Rebuild from trusted source and builder, scan, sign, and re-promote.
10. Review permissions, policies, runners, and trust roots to prevent recurrence.

Deleting a tag is insufficient to revoke an image if workloads have already pulled it or the digest still exists. Coordinate registry policy, admission control, deployment updates, and runtime response. If a signing key is exposed, identify the scope of affected signatures and update the trust policy before accepting new artifacts.

## 18. Logging, metrics, and checklist

Audit logs must record operations impacting image integrity and accessibility:

- Logins, token issuance, and authentication failures.
- Push, pull, tag, retag, delete, and manifest updates.
- Repository creation or deletion.
- Permission, public access, and retention changes.
- Robot account or service credential changes.
- Image signing, signature verification, and attestation creation.
- Scan results and policy decisions.
- Replication, mirror, and cache activity.
- Registry configuration or signing trust root changes.

Signals requiring alerts:

- Push to a release repository from an unusual identity or pipeline.
- Production tag moved or image digest changed outside a release.
- Anonymous pull or public access unexpectedly enabled.
- Repeated authentication failures or pulls from unfamiliar sources.
- Image without provenance or with a rejected signature still gets deployed.
- Critical CVE appears in a running image.
- Registry admin changes policies, retention, or signing configuration.
- Pull volume spikes or images are downloaded from unapproved repositories.
- Push credentials used outside pipeline execution windows.
- Mirror receives a mismatched digest or upstream source changes.

Logs should not contain tokens, passwords, private keys, or full signed URLs. Use principal ID, repository, digest, action, source, timestamp, and request ID for investigation.

Metrics to track:

- Percentage of repositories with clear owners and purposes.
- Percentage of production images pinned by digest with immutable release tags.
- Percentage of images with valid signatures, provenance, and SBOMs.
- Percentage of scanned images and count of running images with CVEs above threshold.
- Count of expired or shared registry credentials.
- Percentage of publish pipelines using short-lived identities.
- Count of public repositories or repositories with broad write permissions.
- Time to revoke compromised images/credentials.
- Percentage of workloads meeting admission policy.
- Percentage of mirrors and replications verifying integrity.

When designing or reviewing an image registry, check:

- [ ] Does every registry and repository have an owner, purpose, environment, and classification?
- [ ] Is public/private access explicitly configured with no unintended anonymous push?
- [ ] Are admin, push, pull, delete, scan, and sign permissions separated by least privilege?
- [ ] Do CI, developers, scanners, signers, and runtime use separate identities?
- [ ] Do credentials have appropriate lifetimes, secret manager storage, and rotation?
- [ ] Do registry endpoints use TLS and do clients verify certificates?
- [ ] Do release tags have immutable policies and are production images pinned by digest?
- [ ] Are images signed by trusted identities and verified before deployment?
- [ ] Are provenance and SBOM bound to the right digest and verifiable?
- [ ] Does vulnerability scanning run at build time and periodically after publishing?
- [ ] Do base images and dependencies have owners, version policies, and update schedules?
- [ ] Are build contexts, Dockerfiles, and image layers checked for secrets?
- [ ] Do CI runners, caches, and publish workflows have least privilege and protections?
- [ ] Does promotion keep the same digest across staging and production?
- [ ] Do Kubernetes pull secrets, service accounts, and node identities have only necessary pull permissions?
- [ ] Do admission policies verify registry, digest, signature, and provenance?
- [ ] Do mirrors, replication, caches, and retention verify integrity and lifecycle?
- [ ] Do audit logs record push, pull, tag, delete, permission, and policy changes?
- [ ] Are quarantine, revoke, rebuild, and workload replacement processes in place for compromised images?
- [ ] Does inventory link digests to source commits, pipelines, releases, and running workloads?

The image registry is a high-leverage link in the container supply chain because it determines which artifacts are stored, distributed, and delivered to runtime. When registry permissions are cleanly separated, credentials are protected, images are identified by digest, origin and signatures are verified, vulnerabilities are continuously tracked, and admission policies gate deployments, organizations can reduce the risk of images being substituted, released from the wrong source, or kept in use after revocation.
