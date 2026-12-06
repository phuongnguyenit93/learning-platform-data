# Pinning Digests While Maintaining a Patch Update Plan

## Context and Objectives

Container images are commonly referenced by repository name and tag, such as `nginx:1.27` or `alpine:3.21`. Tags are readable and convenient for version selection, yet a registry can allow a tag to point to different content over time. If a pipeline pulls an image by tag at two different points in time, two deployments may receive two different images even though the configuration file did not change.

Digests solve content identification. A digest such as `sha256:...` is a cryptographic hash of the manifest or image index in the registry. When referencing an image by digest, the system requests the exact content matching that hash. This is how you pin an image so deployments are traceable and repeatable.

However, pinning a digest does not mean the image automatically receives new patches. A digest is an immutable identifier of content; when upstream releases a patched image, the new digest will differ from the old digest. If a configuration keeps the old digest pinned, the workload continues running the old image until an operator updates the reference.

Therefore, a secure workflow must balance two goals:

- **Pin digests during build and deploy** to specify the exact image that has been tested and approved.
- **Monitor releases and vulnerabilities** to proactively update to a new digest after evaluation, testing, and rollout.

This lesson belongs to the **Image Security and Software Supply Chain Fundamentals** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners can:

- Distinguish between tags, manifest digests, image index digests, platform manifest digests, and local image IDs.
- Explain why tags can change while digests identify specific content.
- Pin digests for base images, intermediate images, and deployment images.
- Understand the impact of digests when an image supports multiple CPU architectures.
- Track patches and manage controlled digest updates.
- Use scanners, SBOMs, signatures, and provenance to evaluate a new image.
- Automatically detect new upstream images while retaining a review gate.
- Test and roll out a new image digest in stages.
- Retain previous digests for evidence-based rollbacks.
- Design update policies to avoid both non-deterministic deployments and pinned outdated images.

## How Do Tags and Digests Differ?

### Tags Are Mutable Reference Labels

An image reference typically looks like:

    registry.example.com/team/api:2.4.1

Where:

- `registry.example.com` is the registry.
- `team/api` is the repository.
- `2.4.1` is the tag.

A tag is a name managed by the registry. A registry can allow updating a tag to point to a different manifest. For example, the `stable` tag may point to digest A today and be moved to digest B tomorrow after the publisher updates the image.

Tags make it easy for humans to pick versions, but a tag alone does not guarantee the same content is pulled at all times. Even seemingly fixed tags like `2.4.1` depend on the registry's and publisher's tag immutability policies. Not every registry locks tags by default.

The `latest` tag is also just an ordinary tag, not an OCI standard mechanism for automatically picking the newest version, and it guarantees neither safety nor stability.

### Digests Identify Content

An image reference can be pinned by digest:

    registry.example.com/team/api@sha256:0123456789abcdef...

A digest is the cryptographic hash of the manifest or index content. If any byte within the hashed content changes, the digest changes as well.

A reference containing both a tag and a digest:

    registry.example.com/team/api:2.4.1@sha256:0123456789abcdef...

In this form, the digest determines the content retrieved. The tag remains to help humans read the intended version, but it does not cause the digest to auto-update if the tag moves to new content.

A digest does not prove an image is secure, created by the right publisher, or free of vulnerabilities. It only identifies the exact content. Verifying origin and trust requires signatures, provenance, registry policies, and scan results.

### Comparing Tags and Digests

| Criterion | Tag | Digest |
|---|---|---|
| Readability | Usually readable, e.g., `2.4.1` | Long hash string |
| Referenced content can change | Yes, depending on registry and policy | No, as long as the digest stays the same |
| Exact content identification | Not guaranteed if using tag alone | Yes, by hashed content |
| Best suited for | Tracking versions and selecting releases | Pinning tested/approved content |
| Automatically receives new patches | Possible if tag moves and client re-pulls | No |
| Requires an update process | Yes, to evaluate new tags | Yes, to update to new digests |

A common operating model uses tags to track releases and digests to deploy approved content.

## Manifest Digests, Index Digests, and Image IDs

Not every SHA-256 value shown by tooling represents the same type of digest.

### OCI Image Manifest

A manifest describes an image's structure for a specific platform. It references the image config and layer blobs. The manifest digest uniquely identifies that manifest's content.

Conceptual example:

    Image manifest
       |
       +-- config descriptor (digest)
       |
       +-- layer descriptor 1 (digest)
       |
       +-- layer descriptor 2 (digest)

When pulling by manifest digest, the client retrieves the exact manifest and the blobs it references.

### OCI Image Index and Multi-Platform Images

An image can support multiple architectures such as `linux/amd64` and `linux/arm64`. A registry can store an image index (previously often called a manifest list) containing descriptors pointing to each platform's manifest.

    Image index digest
       |
       +-- linux/amd64 manifest digest
       |
       +-- linux/arm64 manifest digest
       |
       +-- linux/arm/v7 manifest digest

Pinning the index digest preserves the set of platform manifests published at that index. When running across different architectures, the runtime picks the matching manifest from the index. The actual content downloaded on each host may vary by platform while still belonging to the same pinned index.

If you pin a single platform manifest digest, that reference only matches that specific platform. Deploying the same configuration onto a node with another architecture may fail.

Therefore, before pinning a digest, clarify whether you intend to pin:

- An index digest to retain the release's platform set.
- A platform manifest digest to fix content for one specific architecture.

### Local Image ID Differs from Registry Digest

A Docker image ID is typically the digest of the image configuration object in the local image store. It does not necessarily equal the registry manifest digest or image index digest.

Common values encountered:

- `RepoDigests`: repository references paired with pulled manifest digests.
- `Id`: image ID of the config in the local engine.
- Manifest digest: digest of the manifest/index in the registry.
- Layer digest: digest of a layer blob.

Do not compare two hash strings simply because both start with `sha256:`. Know whether the hashed object is a config, manifest, index, or layer.

### Inspecting Image Digests

You can inspect registry information with:

    docker buildx imagetools inspect nginx:1.27

This command displays the manifest/index and published platforms. For an already-pulled image, inspect local metadata:

    docker image inspect nginx:1.27

Or filter `RepoDigests`:

    docker image inspect \
      --format '{{json .RepoDigests}}' \
      nginx:1.27

Output depends on the image, registry, and how the engine stores metadata. If you need to know the exact digest to be deployed, record the full resolved reference and use the digest reference in configurations.

## Pinning Digests in a Dockerfile

### Pinning the Base Image

A Dockerfile might use a tag:

    FROM alpine:3.21

To fix the base image content, pin the digest:

    FROM alpine:3.21@sha256:<approved-index-or-manifest-digest>

If a multi-stage build has multiple `FROM` instructions, pin each base image:

    FROM golang:1.24@sha256:<go-base-digest> AS build

    FROM alpine:3.21@sha256:<runtime-base-digest>
    COPY --from=build /app /app
    ENTRYPOINT ["/app"]

Do not pin only the final stage while neglecting the build stage. The build stage can contain compilers, package managers, and vulnerable tools; its contents still affect the final artifact.

### Digests Do Not Auto-Refresh Base Images

Suppose a Dockerfile uses:

    FROM alpine:3.21@sha256:<digest-A>

The publisher releases a new image with updated security packages, and tag `3.21` moves to digest B. The Dockerfile still points to digest A, so subsequent builds still use content A.

This is intentional behavior: builds do not silently swap base images just because an upstream tag moved. To adopt patches, update the digest in the Dockerfile:

    FROM alpine:3.21@sha256:<digest-B>

Then rebuild the application image, scan, test, and release a new artifact.

### Combining Tag and Digest

Keeping both tag and digest lets reviewers see the intended version:

    FROM alpine:3.21@sha256:<approved-digest>

The tag provides release context; the digest serves as the content identifier. When applying patches, replace the digest with the new manifest's digest and update the tag if the release label also changed.

Do not copy digests from a tutorial or another environment. Digests must be fetched from a trusted registry and verified against the exact repository, tag, platform, and organizational policy.

## Pinning Digests When Running Containers

### Docker Run

Instead of:

    docker run -d --name api registry.example.com/team/api:2.4.1

Use:

    docker run -d \
      --name api \
      registry.example.com/team/api:2.4.1@sha256:<approved-digest>

The runtime pulls content by digest. Even if the registry moves tag `2.4.1` to another digest, the pinned reference still points to the declared digest.

### Docker Compose

In Compose:

    services:
      api:
        image: registry.example.com/team/api:2.4.1@sha256:<approved-digest>

This configuration makes the deployment explicitly reference the approved image. When patching, update the digest in a pull request instead of just changing a tag and hoping the runtime pulls new content.

You can validate the resolved configuration:

    docker compose config

Then pull and deploy following the workflow:

    docker compose pull api
    docker compose up -d api

Verify the actual image/container after rollout:

    docker compose ps
    docker inspect <container-id>

Record the deployed digest in the release record or deployment metadata.

### Kubernetes

In a Pod or Deployment manifest:

    spec:
      containers:
        - name: api
          image: registry.example.com/team/api:2.4.1@sha256:<approved-digest>
          imagePullPolicy: IfNotPresent

Kubernetes supports image references by digest. When an image is pinned by digest, the specified content is immutable. `imagePullPolicy` still controls when kubelet requests an image pull; it does not alter the declared digest.

If an image uses only a tag and the tag is `latest`, the default pull policy is typically `Always`. With other tags or digest-only images, the default is typically `IfNotPresent` unless specified otherwise. Set the policy according to operational goals and understand that pull policy does not replace digest pinning.

You can check the declared image:

    kubectl get deployment api -o jsonpath='{.spec.template.spec.containers[*].image}'

Check the `imageID` of running containers:

    kubectl get pod <pod-name> -o jsonpath='{.status.containerStatuses[*].imageID}'

The `imageID` format depends on the container runtime and may include the manifest digest or an identifier reported by the runtime. Cross-check against the digest in the release record rather than assuming all runtimes display the exact same format.

## Why Does Digest Pinning Still Need an Update Plan?

Digest pinning solves content determinism, not whether content remains secure.

An accurately pinned image can still contain:

- Newly disclosed CVEs after the build date.
- Outdated operating system packages.
- Vulnerable runtimes or application libraries.
- Expired certificates or CA bundles.
- Unsupported build toolchains.
- Default configurations no longer aligned with security policy.

If you pin digests without monitoring upstream, systems can run stale images for extended periods. Thus, a time-bound update lifecycle with clear ownership is required.

### Two Parallel Workflows

**Deployment workflow:**

1. Select a reviewed digest.
2. Build the artifact from controlled sources and dependencies.
3. Scan, test, and approve.
4. Sign the image and store provenance/SBOM per policy.
5. Deploy the exact digest.
6. Record the actual digest and rollout outcome.

**Update workflow:**

1. Monitor upstream releases/tags and security advisories.
2. Detect new digests or CVEs affecting the image in use.
3. Create a controlled digest change.
4. Rebuild, rescan, and retest.
5. Approve and deploy the new digest.
6. Confirm the rollout and retain the previous digest for rollback.

The update workflow does not modify running deployments in place. It produces a new candidate to pass through the same evaluation and release gates.

## Tracking Patches and Detecting New Digests

### Monitoring Upstream Tags

A release tag can point to a new digest after the publisher rebuilds an image to update packages. A tracking system can periodically resolve tags to digests and compare them against pinned digests.

Tools that can help:

- Renovate or Dependabot configured for Docker image digests.
- Registry webhooks or APIs for push notifications.
- Scheduled CI jobs running `docker buildx imagetools inspect`.
- Image inventory tools and scanners tracking CVEs.
- Internal policies tracking release dates and base image expiration dates.

Not all dependency update tools automatically understand digest policies across all registries. Verify configuration, file scope, and how the bot opens pull requests.

### Monitoring CVEs

Tracking new digests is not enough. A CVE may be disclosed after an image is released. Scanners must match packages inside the image against an updated vulnerability database.

Data sources can include:

- Trivy, Grype, or equivalent scanners.
- Registry scanning and artifact security platforms.
- Base image publisher security advisories.
- SBOMs to determine package/version inventory in the artifact.
- VEX or data determining whether a vulnerability truly affects how the package is used.

Scan results depend on vulnerability database freshness, distro package mapping, and package detection capabilities. A zero-CVE report does not prove an image is completely safe.

### Setting Update Deadlines

Organizations should set risk-based policies, for example:

| Severity | Recommended Action |
|---|---|
| Critical CVE actively exploited | Evaluate immediately, issue emergency patch, and shorten rollout window |
| Critical/High CVE with direct impact | Prioritize remediation per security SLA |
| Medium/Low CVE | Place in periodic update cycle and track exceptions |
| Base image end-of-life | Plan migration to a supported release |
| Digest missing from registry | Restore from mirror/retention or rebuild/re-release from trusted source |

Specific timelines should be defined by organizational policy based on severity, exploitability, and workload role. Do not apply a single rigid SLA to every image.

## Controlled Digest Update Workflow

### Step 1: Record the Currently Deployed Digest

Store the following information:

- Referenced repository and tag.
- Pinned digest.
- Platform or index digest.
- Image source and registry.
- Build/pull/deploy timestamps.
- Associated SBOM, scan results, signatures, and provenance.
- Workloads using the image.

Example release record:

    service: api
    image: registry.example.com/team/api:2.4.1
    digest: sha256:<approved-digest-A>
    platform: linux/amd64
    deployedAt: 2026-12-01T10:00:00Z

Do not use this placeholder example as real deployment data. Record the actual digest returned by the registry.

### Step 2: Detect a New Release or Patch

Resolve the upstream tag:

    docker buildx imagetools inspect alpine:3.21

Compare the digest and platform descriptors against the release record. If the tag did not change yet the digest changed, investigate why the publisher rebuilt or moved the tag.

If a scanner detects a CVE on the active digest, identify the affected package, patched version, and the base image release containing the fix.

### Step 3: Verify the New Image

Fetch the new digest from a trusted registry. Check:

- Does the repository match the expected publisher/namespace?
- Is the tag within an approved release channel?
- Is the digest an index or platform manifest?
- Do target deployment platforms have matching descriptors?
- Are signatures and provenance valid per trust policy?
- Do the SBOM and scan results reflect the exact new digest?

A digest only guarantees content identity; it does not replace publisher or signature verification.

### Step 4: Update the Dockerfile or Deployment Manifest

For example, replace:

    FROM alpine:3.21@sha256:<digest-A>

with:

    FROM alpine:3.21@sha256:<digest-B>

If the image is deployed directly:

    image: registry.example.com/team/api:2.4.2@sha256:<digest-B>

Every change should go through a pull request stating old/new digests, release tag, reason for the update, related CVEs, and check results.

### Step 5: Rebuild the Application Image

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --tag registry.example.com/team/api:2.4.2 \
      --push .

The build must use the Dockerfile with the updated digest. If build caching skips steps, inspect cache keys and dependency inputs. Changing the digest in `FROM` normally invalidates stage inputs, but package repositories or remote dependencies still need separate locking and management.

Do not confuse `--no-cache` with updating the base image. `--no-cache` forces steps to rebuild, but if `FROM` still pins the old digest, the base image remains the old content.

### Step 6: Scan, Test, and Generate Metadata

Before approval:

- Scan the new image and compare CVEs against the previous version.
- Check the SBOM for expected packages/versions.
- Run unit, integration, and smoke tests.
- Check ABI, configuration, and application behavior compatibility.
- Generate build provenance if supported by the pipeline.
- Sign the artifact and verify the signature per policy.
- Store results bound to the new digest.

Do not scan only by tag since tags can change. Verification results must be tied to the exact tested digest.

### Step 7: Staged Rollout

Deploy in order:

1. Development or test environment.
2. Staging with production-like data and traffic.
3. Canary or a subset of production replicas.
4. Progressive expansion while monitoring metrics and error rates.
5. Complete the rollout and record the new digest.

Monitor startup failures, readiness/liveness, latency, error rates, restart counts, resource usage, and application logs.

### Step 8: Verify the Running Image

After deployment, verify the manifest declares the new digest and the runtime is executing the right artifact. In Kubernetes, cross-check the Pod template image and the container status `imageID`. In Docker, inspect the container's image reference and the local image's `RepoDigests`.

Record the rollout timestamp and actual digest. Never rely solely on tags displayed in a dashboard.

## Rollback and Managing Old Digests

### Retaining Previously Approved Versions

Rollback is fastest when release records preserve the previous digest and the registry retains the artifact. Example:

    current: registry.example.com/team/api@sha256:<digest-B>
    previous: registry.example.com/team/api@sha256:<digest-A>

If digest B causes a regression, the deployment can be reverted to digest A after risk evaluation. Rolling back an image does not automatically revert database schemas or modified data, so check migration compatibility.

### Registry Retention and Mirrors

A digest can only be pulled if the registry still stores the manifest and associated blobs. Garbage collection policies, tag deletions, or retention rules may make older artifacts unavailable depending on the registry.

Recommendations:

- Retain images for releases still within the rollback window.
- Apply environment-appropriate registry retention policies.
- Mirror critical artifacts to a backup registry when needed.
- Store SBOMs, signatures, and provenance alongside release records.
- Periodically verify the ability to re-pull previous digests.

Do not delete old tags or run immediate cleanup right after rollout if the organization requires rollback capability.

### When Not to Roll Back

If the old digest contains an actively exploited CVE or leaked credentials, rolling back could reintroduce a known risk. In that case, prioritize a hotfix or another patched digest rather than reverting to a known vulnerable image.

Rollback is a service recovery mechanism, but the decision must factor in both security posture and data compatibility.

## Multi-Platform Images and Digest Pinning

For multi-platform images, a tag can point to an index containing multiple manifests. When pinning an index digest, runtimes on `amd64` and `arm64` select different platform manifests while still being governed by the same index.

Inspect:

    docker buildx imagetools inspect registry.example.com/team/api:2.4.2

The output may list:

    linux/amd64    sha256:<amd64-manifest>
    linux/arm64    sha256:<arm64-manifest>

Specify clearly whether you are pinning the index digest or a platform manifest digest. If a cluster has mixed-architecture nodes, pinning the index is typically convenient so one deployment reference works across published platforms.

If pinning a single platform manifest, configure appropriate node selectors or platform constraints. Otherwise, the runtime may fail to find a manifest for the node's architecture.

When applying patches, verify that all supported platforms have updated manifests. Never allow `amd64` to update while `arm64` unintentionally remains on an older build.

## Additional Supply Chain Controls

Digest pinning is one component of the software supply chain.

### SBOM

A Software Bill of Materials lists packages and components in an image. Digest-bound SBOMs pinpoint which artifacts contain a package with a CVE.

When a digest changes, generate or update the SBOM for the new artifact. Never use an old digest's SBOM to draw conclusions about a new image.

### Image Signatures

Signatures verify that an artifact was signed by a trusted identity under policy. Tools like Cosign can sign an image by digest:

    cosign sign registry.example.com/team/api@sha256:<digest>

During verification, use the same digest and the organization's trusted identity. A valid digest does not imply a valid signature; a valid signature also requires checking the proper issuer, subject, and policy.

### Provenance and Build Attestations

Provenance describes the source code, build process, builder, and inputs. Attestations must be bound to the artifact digest so consumers can verify the origin of the exact image being deployed.

When updating a base digest, new provenance must reflect the new base image input. Do not reuse provenance from an old release for a new artifact.

### Admission Policies

In Kubernetes, admission policies can require images to be referenced by digest, carry valid signatures, or meet provenance criteria. Policies need clear exception mechanisms for legacy workloads and emergency update paths to avoid unexpectedly blocking critical patches.

## Automating Updates While Keeping Control

You can automatically detect new digests and open pull requests without necessarily auto-deploying every new digest immediately.

An update pipeline can:

1. Read the list of pinned base and runtime images.
2. Resolve upstream tags to their current digests.
3. Compare against the digests in source control.
4. Check release notes and security advisories.
5. Open a pull request updating the digest.
6. Run build, scan, tests, and policy checks.
7. Require reviewer approval.
8. Merge and deploy through the standard pipeline.

Dependency update tools can open scheduled pull requests. For image security, configure bots so they cannot unilaterally switch registries, repositories, or platforms outside an allowlist.

### Scheduled vs. Emergency Updates

Scheduled updates batch package changes and reduce rollout churn. Emergency updates need a dedicated fast-track path for critical CVEs, active exploits, or vendor advisories.

A practical policy may include:

- Scanning deployed images daily or at an appropriate cadence.
- Checking base image releases on a schedule.
- Creating automated PRs when digests change.
- Defining risk-based SLAs.
- Allowing hotfixes with expedited review while still retaining evidence.
- Tracking EOL images and exception expiration dates.

Cadence and SLAs must match the organization's workloads, operational capacity, and security policy.

## Lab: Updating a Base Image Digest

The objective is to observe a tag's digest, pin it in a Dockerfile, and then update to a new digest after a patched release arrives.

### Step 1: Inspect the Tag's Manifest

Run:

    docker buildx imagetools inspect alpine:3.21

Record the index digest and platform manifests. Never use illustrative documentation strings as real digests.

### Step 2: Pin the Current Digest

In the Dockerfile:

    FROM alpine:3.21@sha256:<digest-A>
    RUN apk add --no-cache ca-certificates
    CMD ["sh"]

Replace the placeholder with the approved digest fetched from the registry.

### Step 3: Build a Test Image

    docker build -t local/alpine-lab:1 .

Inspect the base image and artifact per lab procedures. If the build needs the newest packages, remember that package repositories can still change independently of the base image digest.

### Step 4: Simulate an Upstream Update

When the publisher releases a new digest, run again:

    docker buildx imagetools inspect alpine:3.21

Compare the current digest with the recorded digest A. In a lab, you do not have to wait for an actual tag change; you can use two verified release digests from the registry.

### Step 5: Update the Dockerfile

Replace digest A with digest B:

    FROM alpine:3.21@sha256:<digest-B>

Create a pull request clearly stating the reason, tag, old/new digests, and relevant advisories if any.

### Step 6: Rebuild, Scan, and Retest

    docker build -t local/alpine-lab:2 .

Run a scanner on the new image, check packages, and run application tests. Store the scan results bound to the digest of the newly built artifact.

### Step 7: Record and Deploy

Once approved, update the application image digest in the Compose or Kubernetes manifest. Roll out in stages and record the actual digest.

### Step 8: Preserve the Rollback Path

Retain the digest A artifact in the registry under the retention policy until the rollback window closes and release B is confirmed stable. Do not delete the old artifact simply because the tag moved to the new release.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Pinning a digest means the image is always secure | Digests only identify content; images can still contain CVEs |
| Pinning a digest automatically pulls new patches | Old digests stay frozen; you must update to a new digest |
| Version tags like `2.4.1` are always immutable | Registries or publishers may allow moving tags |
| `latest` is always the newest and stable version | `latest` is just an ordinary tag, not an update policy |
| Image ID equals manifest digest | Image ID usually identifies the config; manifest/index digests are different objects |
| All `sha256` digests are the same | A digest can belong to an index, manifest, config, or layer |
| Pinning an index digest and platform digest are identical | An index holds platform manifests; a platform digest represents one manifest |
| `--no-cache` refreshes a pinned base image | Rebuilding does not change the digest in `FROM` |
| Pulling a new tag swaps running container images | Existing containers do not change content; you must recreate and roll out |
| Having a digest verifies the publisher | Signatures, provenance, and separate trust policies are required |
| A passing scan means zero vulnerabilities | Scanners depend on databases, detection capability, and scan timing |
| Old digests can be deleted right after deploy | Retention is needed for rollbacks and investigations |

## Key Takeaways

Tags make release selection readable but can be moved by registries. Digests identify specific manifest or index content, so pinning digests makes builds and deployments repeatable using the exact tested artifact. Distinguish between index digests, platform manifest digests, image config IDs, and layer digests; for multi-platform images, define the platform scope clearly before pinning.

Digest pinning does not auto-apply patches. When upstream releases a new image or a scanner discovers a CVE, resolve the new digest, verify the source, update Dockerfiles/Compose/Kubernetes manifests via a reviewed change, rebuild, scan, test, sign, and deploy in stages. Bind SBOMs, provenance, and verification results to specific digests.

Record digests before and after rollout, retain old artifacts per retention policy, and test rollback readiness. If an old digest has a critical vulnerability, consider a hotfix instead of reverting to known risky content. The goal is to deploy exact approved content per release while maintaining a proactive update schedule so images do not grow stale.
