# Designing Version Tags and Identifying Risks of Using `latest`

## 1. Purpose and Scope

A tag is a human-readable label attached to an image in a registry. Tags help humans select versions, locate artifacts, and organize build, testing, and release workflows. However, tags can usually be updated to point to different images. Therefore, looking solely at a tag name does not prove two environments are running the same content.

A sound image distribution workflow meets two needs: understandable version names for release lifecycle management, and immutable identifiers for accurate deployment, auditing, reproduction, and rollback. Tags serve identification and navigation; digests identify image content by data.

This lesson belongs to the **Controlled Image Registries and Distribution** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Tag design is part of artifact control in the container supply chain.

After this lesson, learners can:

- Distinguish tags, manifests, and digests.
- Design tag conventions for release versions, CI builds, and development branches.
- Explain why `latest` does not equal the newest tested version.
- Recognize the risks when tags change while deployment environments are not updated consistently.
- Use digests to deploy the same artifact across environments.
- Build traceable release, promotion, and rollback workflows.

## 2. Tags, Manifests, and Digests

### 2.1. A Tag Is a Human-Readable Label

An image reference typically has the form:

~~~text
registry.example.com/team/orders-api:1.4.2
~~~

Where:

- `registry.example.com` is the registry.
- `team/orders-api` is the repository and image name.
- `1.4.2` is the tag.

Tags help operators recognize the version or purpose of an image. A repository can hold multiple tags at once, such as `1.4.2`, `1.4`, `1`, `latest`, or a tag linked to a CI commit.

A tag is a mutable reference name. If the registry permits overwriting tags, a publisher can push a new manifest under the same tag. Thus, `orders-api:1.4.2` is only effectively immutable when the release workflow and registry policy ensure that tag never changes after release.

### 2.2. Manifests Describe Images

An image manifest references the image config and layer blobs. For multi-platform images, an image index (manifest list) can reference multiple manifests, such as one manifest for Linux AMD64 and one manifest for Linux ARM64.

When a client pulls by tag, the registry resolves the tag to the manifest or image index currently referenced by that tag. From the manifest, the client locates the required blobs and downloads any content not already in the local store.

~~~mermaid
flowchart TD
    T["Tag: orders-api:1.4.2"] --> R["Registry resolves tag"]
    R --> I["Manifest or image index"]
    I --> M1["Manifest linux/amd64"]
    I --> M2["Manifest linux/arm64"]
    M1 --> C1["Config + layer descriptors"]
    M2 --> C2["Config + layer descriptors"]
    C1 --> D["Blobs identified by digest"]
    C2 --> D
~~~

The tag is a human-readable naming layer. The manifest describes the image structure and required content. A digest is the content identifier for a manifest, index, config, or blob depending on which object is hashed.

### 2.3. Digests Identify Content

A digest is typically represented as an algorithm and hash value, for example:

~~~text
sha256:9f4c... (illustrative value, not usable for pulling)
~~~

A digest-based image reference takes the form:

~~~text
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

A manifest digest is calculated from the manifest content. If the manifest content changes, the digest changes too. This enables referencing the exact artifact that was tested and approved.

For multi-platform images, a digest can identify the image index. The runtime selects the matching child manifest for the target platform. If referencing the digest of a specific platform manifest, the artifact is constrained to that manifest. When deploying across multiple architectures, understand whether the digest points to the index or a platform manifest.

## 3. Why Are Tag Conventions Needed?

If every team names tags ad hoc, repositories become hard to search and it becomes unclear which image is deployable. Tag conventions answer key questions:

- Which release is this?
- Which commit built this image?
- Is this an experimental build, release candidate, or production build?
- Is this tag allowed to move to a new manifest?
- Which environment tested and approved this image?
- Can we trace back the deployed artifact and roll back?

A good convention should be consistent, automatable, readable, and avoid attaching ambiguous meanings to a tag. Document clearly which tags are immutable by policy and which are aliases that may be updated.

## 4. Designing Tags Around Application Versions

### 4.1. Using Structured Versioning

For software released under Semantic Versioning, tags can follow:

~~~text
orders-api:1.4.2
orders-api:1.5.0
orders-api:2.0.0
~~~

SemVer uses `MAJOR.MINOR.PATCH`:

- **MAJOR:** backward-incompatible changes per the project's API contract.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes.

For instance, `1.4.2` identifies a concrete release. This tag should be kept immutable after release so operators can trace back to the exact image.

Not every project follows SemVer. If a project uses CalVer or another convention, document how tags are read and how versions increment. What matters is that a version maps to a specific artifact with a clear release history.

### 4.2. Major and Minor Alias Tags

Some teams maintain extra aliases to pick up updates within a version line:

~~~text
orders-api:1.4.2
orders-api:1.4
orders-api:1
~~~

You can adopt conventions such as:

- `1.4.2` points to the exact patch release.
- `1.4` updates when a new release in the `1.4` line ships.
- `1` updates when a new release in major version `1` ships.

These aliases are convenient in auto-updating environments, but they move over time. When workloads require exact reproducibility, deploy using a policy-locked full tag or a digest.

### 4.3. Pre-Release and Release Candidates

Pre-release suffixes distinguish builds not yet officially released:

~~~text
orders-api:1.5.0-alpha.1
orders-api:1.5.0-beta.2
orders-api:1.5.0-rc.1
orders-api:1.5.0
~~~

`alpha`, `beta`, and `rc` tags help pipelines differentiate readiness stages. Promote to the release tag only after completing testing and workflow approvals. Avoid reusing the same `rc` tag across multiple candidates when strict traceability is needed; include a sequence number or commit/build identifier.

## 5. Tags for CI and Development Branches

### 5.1. Commit or Build Tags

CI can generate a unique tag for every build:

~~~text
orders-api:sha-a1b2c3d
orders-api:build-20261201-1842
orders-api:1.4.2-a1b2c3d
~~~

Commit tags trace images back to source revisions. Build number tags identify specific pipeline executions. You can combine application version with a short commit hash so tags stay readable while distinguishing builds.

Avoid relying solely on a generic tag like `ci`, `test`, or `build` if it is continually overwritten and history is needed. If using a moving tag for testing environments, define it clearly as a temporary alias rather than a release identifier.

### 5.2. Branch Tags

Examples:

~~~text
orders-api:main
orders-api:develop
orders-api:feature-payment
~~~

Branch tags usually move with every new commit on that branch. They fit continuous integration testing or updating development environments, but are unsuitable as immutable identifiers for production.

Branch names may contain characters invalid for tag rules or hard to read. Pipelines should normalize branch names, cap lengths, and avoid collisions where two different branch names normalize to the same tag.

### 5.3. Avoid Overloading One Tag with Multiple Meanings

Avoid vague conventions like `stable`, `prod`, or `release` without formal definitions:

- `prod` could mean currently running in production, approved for production, or the latest build intended for release.
- `stable` does not state which version it is or what criteria define stability.
- `release` does not identify which release it refers to.

If aliases like `stable` or `production` are used, specify who may update them, when updates occur, how they are audited, and how to revert to previous content. Environment tags must not replace version and digest records in deployment logs.

## 6. What `latest` Is and Is Not

### 6.1. `latest` Is Just a Normal Tag

`latest` is a tag name with special CLI conventions in certain commands and tools, yet on a registry it remains an ordinary tag referencing a manifest or image index. Registries do not treat `latest` as the highest SemVer version, nor do they automatically update it when a new release is pushed.

Example:

~~~bash
docker pull registry.example.com/team/orders-api
~~~

When neither tag nor digest is given, Docker defaults to `latest`. This only means the client requests the `:latest` reference; it does not prove the referenced content is the newest tested build or the active production version.

Publishers must actively assign or update the `latest` tag in pipelines if they wish to maintain that alias.

### 6.2. `latest` Can Point to Different Content at Two Points in Time

Suppose the registry currently has:

~~~text
orders-api:latest -> manifest A
~~~

After a release, the publisher updates:

~~~text
orders-api:latest -> manifest B
~~~

A node that pulled earlier may still hold manifest A and its layers; a new node pulling after the tag moved receives manifest B. Two nodes declaring `orders-api:latest` can run completely different content depending on pull timing and caching policy.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant R as Registry
    participant A as Node A
    participant B as Node B
    P->>R: latest points to manifest A
    A->>R: Pull latest
    R-->>A: Manifest A
    P->>R: Update latest to manifest B
    B->>R: Pull latest
    R-->>B: Manifest B
    Note over A,B: Same tag but different digests
~~~

This degrades reproducibility and makes comparing failures across nodes difficult.

### 6.3. Risks of Using `latest` in Production

| Risk | Consequence |
|---|---|
| Tag moves without manifest tracking | Cannot verify with certainty which content a node is running |
| Nodes pull at different times | Replicas may run different versions |
| Rolling back by tag | `latest` may already point to the new build, preventing rollback to the old artifact |
| Divergent local caches | Nodes can hold different content when not pulled simultaneously |
| Inaccurate auditing | Records only say `latest`, failing to identify the deployed manifest/digest |
| Unintended releases | Any pipeline or user with push access could move the tag without approval |
| Hard to reproduce incidents | Subsequent builds or test runs may pull different content than before |

`latest` can be handy for demos, quick experiments, or development environments tolerant of change. For production, record the approved digest and deploy that exact digest.

## 7. Immutable Tags vs. Mutable Tags

### 7.1. Categorizing Tags by Policy

A clear convention divides tags into two categories:

| Category | Examples | Policy |
|---|---|---|
| Immutable release tags | `1.4.2`, `1.4.2-a1b2c3d` | Never overwrite after push; create a new tag for every new artifact |
| Mutable alias tags | `1.4`, `1`, `stable`, `latest`, `main` | Updatable only through approved workflows |

A tag name does not enforce immutability on its own. A registry may allow overwriting `1.4.2` unless protection policies are enabled. Therefore, combine naming conventions with write permissions, immutable tag policies, or CI controls.

### 7.2. Enforcing Immutability

A workflow can enforce:

- CI may only create new release tags and must not overwrite existing ones.
- Regular user accounts lack push rights to release repositories.
- The registry enables immutable tags or tag retention policies if supported.
- Every alias update is logged and linked to an approved pipeline/run.
- Released artifacts are referenced by digest in deployment records.
- Retention policies preserve manifests and blobs required for rollback.

If a registry lacks native immutable tag enforcement, CI can check whether a tag exists before pushing and reject overwrites. However, pipeline-side checks are weaker than registry-side enforcement when multiple publishers run concurrently.

## 8. Using Tags and Digests in Release Workflows

A release pipeline can follow these steps:

~~~mermaid
flowchart TD
    A["Commit source"] --> B["CI builds image"]
    B --> C["Push unique commit/build tag"]
    C --> D["Capture digest from registry"]
    D --> E["Scan, test, and sign artifact"]
    E --> F{"Approved?"}
    F -->|No| G["Retain artifact for investigation or discard per policy"]
    F -->|Yes| H["Attach immutable release tag"]
    H --> I["Promote same digest across environments"]
    I --> J["Record deployed digest"]
~~~

### 8.1. Building and Pushing a Unique Tag

Example:

~~~bash
docker build -t registry.example.com/team/orders-api:1.4.2-a1b2c3d .
docker push registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

Combining version and commit identifies the build. Pipelines must ensure the commit identifier matches the actual source revision inside the build context. If the source tree has uncommitted edits, using only a commit SHA can mislead; inspect working tree cleanliness or record corresponding provenance.

### 8.2. Capturing the Digest After Pushing

Inspect the digest recorded by Docker:

~~~bash
docker image inspect --format '{{json .RepoDigests}}' registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

Or use Buildx to inspect the image on the registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

For multi-platform images, record the digest of the index or manifest matching deployment targets. Do not take a digest from one architecture and assume it represents all architectures if that digest actually points only to a single platform manifest.

### 8.3. Deploying by Digest

Instead of declaring:

~~~yaml
image: registry.example.com/team/orders-api:latest
~~~

Declare:

~~~yaml
image: registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

The digest in this example is a placeholder; during deployment, replace it with the real digest from the registry. This reference ensures clients request the exact identified content even if an alias tag moves later.

You can store both the human-readable tag and digest in release metadata or deployment records for easy lookup by operators. In deployment configurations, the digest is the reliable identifier for the approved artifact.

## 9. Promotion Across Development, Staging, and Production

A core principle is **build once, test, and promote the same artifact**. Rebuilding separately per environment—even from the same source revision—can yield different outputs due to base images, dependencies, build arguments, package download timing, or builder environments.

Suggested flow:

1. CI builds the image from a single commit and pushes a unique tag.
2. The pipeline captures the artifact's digest.
3. Run tests, security scans, and provenance checks against that digest.
4. Deploy that exact digest to development or integration environments.
5. After approval, promote the exact same digest to staging and production.
6. Attach aliases such as `stable` or `latest` if workflows need them, without relying on aliases as sole proof of deployed artifacts.
7. Record digest, source commit, build run, test results, and approver in the deployment record.

~~~mermaid
flowchart LR
    A["Build once"] --> B["Digest D"]
    B --> C["Development"]
    C --> D["Staging"]
    D --> E["Production"]
    B --> F["Deployment record"]
    F --> G["Source commit + scan + approval"]
~~~

Promotion does not require re-downloading and rebuilding the image. You can update alias tags in the registry to point to the same manifest or deploy the tested digest directly. If copying images across registries, verify that digest and manifest contents are preserved.

## 10. Cache Risks and Pull Policies

### 10.1. Tags Can Change While Nodes Keep Old Images

A runtime may already hold an image locally. If the pull policy does not require checking the registry on each launch, a node may keep using cached content even after the registry tag moves. This causes identical tag declarations to yield different results across new and old nodes.

Conversely, an always-pull policy causes nodes to resolve tags to the new manifest on container creation. That does not make tags immutable; it only shifts when clients query the registry.

### 10.2. Kubernetes `imagePullPolicy`

Common Kubernetes values:

- **Always:** kubelet instructs the runtime to resolve the image reference via the registry at container start; existing layers can still be reused by digest.
- **IfNotPresent:** uses an image already on the node if suitable; pulls only when absent.
- **Never:** never pulls; the image must already exist on the node.

If `imagePullPolicy` is omitted, Kubernetes applies a default derived from the image reference at object creation time. A `latest` tag or omitted tag usually defaults to `Always`; an explicit tag usually defaults to `IfNotPresent`. This default is locked in upon object creation and does not automatically update just because the spec's tag is later edited.

With moving tags, `IfNotPresent` can cause nodes to run differing cached content. `Always` forces resolution at startup, yet if the tag changed, nodes can still receive new content. With digests, content is unambiguously identified; `IfNotPresent` safely reuses cache for that exact digest, while `Always` verifies the reference per runtime/registry policy.

### 10.3. Caching Does Not Replace Versioning

Caching optimizes download time and storage. It is not a version management mechanism. To know which artifact a container is running, inspect its image ID/digest and deployment record rather than relying solely on the tag in configuration files.

## 11. Rollback and Artifact Retention

Reliable rollback requires knowing the previous version's digest and ensuring the registry still retains the manifest and required blobs.

Example deployment log:

| Deployment | Human-readable tag | Digest | Source commit | Status |
|---|---|---|---|---|
| Release A | `1.4.1` | `sha256:aaa...` | `a1b2c3d` | Previously running |
| Release B | `1.4.2` | `sha256:bbb...` | `d4e5f6a` | Current |

Digests in the table are illustrative only. When rolling back, redeploy Release A's digest rather than assuming `latest` or `stable` still points to the old image.

Design retention policies so running images and rollback artifacts are not deleted. Deleting a tag does not necessarily free blobs right away if another manifest references them; conversely, registry garbage collection can reclaim content no longer retained by tags or policies. Confirm the exact retention and garbage collection behavior of your registry.

## 12. Security and Controlling Tag Update Permissions

Mutable tags form part of the supply chain risk surface. If an inappropriate account or pipeline has permission to overwrite release tags, an unapproved image could be distributed under a familiar name.

Controls to consider:

- Use dedicated CI accounts with least-privilege push access to required repositories.
- Restrict write access to release tags; separate release authority from experimental build permissions.
- Enable immutable tags or release-overwrite protection if supported by the registry.
- Protect branches and approval gates governing alias tag updates.
- Scan images, store SBOMs, and verify provenance prior to promotion.
- Sign images or enforce signature verification per organizational policy.
- Deploy by digest and maintain deployment records.
- Monitor audit logs for push, delete, and tag change operations.
- Set adequate retention windows to preserve artifacts needed for investigation and rollback.

Digests identify content, yet do not prove provenance or safety. Confirming who built an image, from what source, and through which pipeline requires provenance, signatures, SBOMs, and release governance controls.

## 13. Example Tagging Convention for a Development Team

A team might publish a convention like this:

| Tag pattern | Example | Purpose | Can it move? |
|---|---|---|---|
| `MAJOR.MINOR.PATCH` | `2.3.1` | Specific release | No |
| `MAJOR.MINOR` | `2.3` | Minor stream alias | Yes |
| `MAJOR` | `2` | Major stream alias | Yes |
| `version-commit` | `2.3.1-d4e5f6a` | Artifact tied to source revision | No |
| `branch-commit` | `main-d4e5f6a` | Branch build | Newly created per commit |
| `rc-N` | `2.4.0-rc.2` | Release candidate | No |
| `latest` | `latest` | Convenience alias per policy | Yes |

Accompanying rules:

- Specific release tags must never be overwritten.
- Branch or alias tags may update, but must not be used directly in production.
- CI records the digest after pushing.
- Staging and production use the exact same tested digest.
- Every rollback uses the previous release's digest.
- Only the release pipeline is authorized to update `stable` or `latest` aliases.

This convention is only an example. Teams must align on version increments, hotfixes, pre-releases, retention, and update permissions based on real workflows.

## 14. Hands-On with the Docker CLI

### Step 1: Build a Versioned Tag

~~~bash
docker build -t registry.example.com/team/orders-api:1.4.2 .
~~~

### Step 2: Add a Build or Alias Tag

~~~bash
docker tag registry.example.com/team/orders-api:1.4.2 registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

The `tag` command creates another reference pointing to the same local image at that moment. It does not rebuild the image.

### Step 3: Push the Tags

~~~bash
docker push registry.example.com/team/orders-api:1.4.2
docker push registry.example.com/team/orders-api:1.4.2-a1b2c3d
~~~

If the registry enforces immutable policies and the tag already exists, overwriting can be rejected. This is the desired behavior for published release tags.

### Step 4: Check the Digest

~~~bash
docker image inspect --format '{{json .RepoDigests}}' registry.example.com/team/orders-api:1.4.2
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
~~~

Record the actual digest in build and release records.

### Step 5: Pull and Run by Digest

~~~bash
docker pull registry.example.com/team/orders-api@sha256:0123456789abcdef...
docker run -d --name orders-api registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Replace the illustrative digest with the real digest. When running by digest, the client requests the exact content even if an alias tag changed.

## 15. Pre-Release and Pre-Deployment Checklist

- Tag convention is published and applied consistently in CI/CD.
- Release tags specify concrete versions traceable to source commits.
- Alias tags like `1`, `stable`, or `latest` have clearly defined purposes and owners.
- Immutable release tags are enforced via registry policy or equivalent controls.
- Pipelines never overwrite existing release tags.
- Digests are captured after pushing and stored in build records.
- Testing, scanning, and approvals tie to the exact digest.
- Development, staging, and production promote the same artifact.
- Deployment records log the actual digest running.
- Rollbacks reference old digests preserved by retention.
- Platform pull policies align with the tag and digest strategy.
- Push, delete, and alias-update permissions are restricted and audited.
- Registry retention and garbage collection do not prematurely purge needed artifacts.

## 16. Conclusion

Tags help humans recognize versions and organize releases, yet tags can be updated to point to different manifests. Explicit SemVer tags like `1.4.2` suit release identification; commit/build tags aid CI traceability; aliases like `1.4`, `1`, `stable`, or `latest` may move per policy. Tag names do not guarantee immutability by themselves, so enforce it through permissions and registry policies.

`latest` is merely a tag, not a promise that the referenced image is the newest tested build or approved for production. When a tag changes, nodes pulling at different times can receive different digests; caches and pull policies make behavior across nodes even less predictable when relying solely on moving tags.

For reproducible deployments, build once, capture the digest, test, and promote that exact digest across environments. Record digests in deployment logs, keep artifacts via retention policies, and roll back using known digests. Combining clear tag conventions, immutable digests, least-privilege push permissions, signatures/provenance, and audit logs keeps image distribution traceable and controlled.
