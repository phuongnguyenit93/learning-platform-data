# Distinguishing Mutable Labels from Immutable Content Identities

When an artifact is pushed to a registry, development teams commonly attach a human-readable label such as **latest**, **1.4.0**, **stable**, or a build number. Labels make it convenient for humans to find and select versions, but in many registries, labels can be reassigned to point to different content. If deployment workflows only record the label, the same configuration may download different content at different times or across different environments.

To make deployments verifiable and rollbacks accurate, it is necessary to distinguish **mutable labels (tags)** from **immutable content identities (content digests)**. A tag is a reference name that can change according to registry policy. A digest is a hash computed from a manifest or image index, precisely identifying the artifact's content. Tags are useful for searching and version management; digests are suited for recording and deploying a specific artifact.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this distinction is the foundation for managing artifacts across CI/CD: build once, verify, move the exact same artifact through staging and production, verify what content is actually running, and revert to the exact approved version when needed.

## 1. Artifacts, Tags, and Digests

### What Is an Artifact?

A deployment artifact is an output produced by a build process and used to release software. Depending on technology, an artifact can be a container image, application package, library, binary, archive, or frontend bundle. Artifacts are typically stored in a dedicated store such as a container registry, package registry, or artifact repository.

For container images, an artifact typically includes:

- Filesystem layers containing libraries, runtimes, and application files.
- Image configuration such as default user, entrypoint, and command.
- A manifest describing the components making up the image.
- For multi-architecture images, an image index referencing separate manifests for each CPU platform and operating system.

Artifacts must be clearly identified so pipelines, operators, and deployment systems refer to the exact same content. Knowing only a project name or tag without knowing the actual content makes auditing and release reproducibility unreliable.

### A Tag Is a Reference Label

A tag is a readable name attached to a manifest or image index within a repository. Examples:

~~~text
registry.example.com/orders-api:1.4.0
registry.example.com/orders-api:stable
registry.example.com/orders-api:latest
registry.example.com/orders-api:build-20261202.15
~~~

Tags are commonly used to represent product versions, release channels, statuses, or build numbers. They help humans understand the artifact's intent without reading a long digest string.

In many registries, a tag is an updatable reference. When pushing a new image with the same tag name, the registry can move that tag to the new manifest. For example, **stable** today points to image A, but after the next release it may point to image B. Tag **1.4.0** can also be overwritten if the registry does not enforce overwrite-prevention policies.

Thus, a tag name resembling a version number does not automatically make it immutable. Immutability must be enforced by registry policy and release procedures, not inferred merely from naming conventions.

### A Digest Is a Content-Based Identity

A digest is a cryptographic hash computed from the identified content. For OCI-compliant container images, a digest typically looks like:

~~~text
sha256:4d3f...<hex-digest>
~~~

The full reference can be written as:

~~~text
registry.example.com/orders-api@sha256:4d3f...<hex-digest>
~~~

If the manifest or image index content changes, the corresponding digest changes as well. When a client requests an image by digest, the registry must serve content matching that digest; the client can verify integrity by recomputing the hash. A digest therefore identifies concrete content rather than a redirectable name.

In OCI images, the manifest describes the config and layers using each component's digest. An image index can describe a collection of manifests for multiple platforms. The index digest identifies the multi-architecture reference set; a platform manifest digest identifies the image for that specific platform.

A digest is not a signature, nor does it prove who created the artifact. It identifies content and verifies integrity. To verify origin or publisher, combine signatures, provenance, registry permissions, and verification policies.

## 2. Comparing Tags and Digests

| Criterion | Tag | Digest |
| --- | --- | --- |
| Representation | Readable names like 1.4.0, stable, latest | Hash string like sha256:... |
| Meaning | Reference label pointing to a manifest or image index | Identity derived from hashed content |
| Mutability | Can be moved to different content if registry permits | Any content change produces a different digest |
| Human readability | High | Lower |
| Use for reproducible deployment | Insufficient if tag can be moved | Suitable for pinning exact content |
| Use for release channels | Convenient, e.g., candidate, stable | Carries no business meaning |
| Content verification | Must resolve tag first, then check received digest | Content can be verified directly against the digest |
| Guarantee scope | Depends on registry tag-write policies and permissions | Guarantees content identity; does not prove origin or safety alone |

Tags can be used to look up artifacts, and digests to lock the chosen content. Both identifier types complement each other without replacing each other's roles.

## 3. Why Mutable Tags Create Deployment Risks

Suppose a pipeline deploys the configuration:

~~~yaml
image: registry.example.com/orders-api:stable
~~~

On the first deployment, **stable** points to digest A. A week later, the build team pushes a new image and the registry moves **stable** to digest B. When a new node is provisioned or another environment redeploys the manifest above, it may pull digest B. Two environments declaring the exact same **stable** tag are now running two different contents.

This causes several issues:

- **Non-reproducibility:** re-running the same pipeline or manifest does not guarantee receiving the same artifact as before.
- **Difficult incident investigation:** logs recording only **stable** do not reveal which exact binary or image ran at the time of failure.
- **Inaccurate rollback:** redeploying an old tag may pull new content if the tag was moved.
- **Environment divergence:** staging may test digest A while production receives digest B.
- **Caching confusion:** some nodes retain the old image depending on pull policies or cache, while others pull new content from the same tag.
- **Supply chain risk:** someone with tag-write access can swap content without changing the reference name in configuration.

Naming tags by semantic version or build date eases management, yet overwrite-prevention policies are still necessary to treat tags as immutable. For production environments, referencing by digest reduces uncertainty regarding deployed content.

## 4. Immutable Tags and Immutable Digests

Some registries support **immutable tags** policies. When enabled, a created tag can be blocked from being overwritten or moved to another manifest. This mechanism is useful for protecting release tags like **1.4.0** or **release-2026-12**.

However, immutable tags are a governance rule enforced at the registry. Clarify the following:

- Which repositories and tag patterns does the registry apply the policy to?
- Which users or pipelines have permission to write, delete, or modify tags?
- Are there exceptions for ephemeral tags such as **ci-latest** or **branch-main**?
- What is the behavior when attempting to overwrite an existing tag: reject, warn, or allow under special privileges?
- Is the policy applied consistently across primary registries and mirror registries?

While a digest possesses content-based identity by hash, that does not mean the artifact will persist in the registry forever. Administrators can still delete manifests or layers, registries can apply retention policies, or storage services can fail. Therefore, identity immutability must go hand-in-hand with artifact availability and retention.

A robust workflow typically combines:

1. Readable, consistently named tags.
2. Immutable tag policies for critical release labels.
3. Recording the digest immediately after a successful push.
4. Production configuration referencing the digest.
5. Restricted and audited registry write/delete permissions.
6. Retention policies ensuring artifacts remain available for rollback or auditing needs.

## 5. Build and Artifact Identification Workflow

A pipeline can create lookup tags, push the artifact to a registry, retrieve the digest confirmed by the registry, and store that digest in build metadata.

For example, an image is assigned both a version tag and a build tag:

~~~bash
docker build \
  -t registry.example.com/orders-api:1.4.0 \
  -t registry.example.com/orders-api:build-20261202.15 \
  .

docker push registry.example.com/orders-api:1.4.0
docker push registry.example.com/orders-api:build-20261202.15
~~~

After pushing, the pipeline must capture the digest from the push output or by querying the registry. The **docker buildx imagetools inspect** command can display manifest or image index information:

~~~bash
docker buildx imagetools inspect registry.example.com/orders-api:1.4.0
~~~

Suppose the registry returns the digest:

~~~text
sha256:4d3f...<hex-digest>
~~~

The pipeline records the reference:

~~~text
registry.example.com/orders-api@sha256:4d3f...<hex-digest>
~~~

This value should be stored in build metadata or the release record along with:

- Repository name and lookup tags.
- Digest of the manifest or image index.
- Source commit and pipeline run ID.
- Build tool versions, dependency info, and key build parameters.
- Test results, security scans, and SBOM if generated by the workflow.
- Signatures or provenance bound to the digest, if supported by the system.

Do not fabricate a digest by hashing an unrelated archive file and substituting it for the registry-published digest. Always use the exact manifest or image index digest distributed by the registry.

## 6. Deploying the Same Digest Across Multiple Environments

A helpful CI/CD principle is **build once, promote the same artifact**. The pipeline builds the image once, tests and scans it, and then moves the exact approved digest through staging and production. Environment configurations may differ, while the application artifact remains unchanged.

~~~mermaid
flowchart TD
    A["Source commit"] --> B["Build image"]
    B --> C["Push image and capture digest"]
    C --> D["Test and scan by digest"]
    D --> E{"Meets release criteria?"}
    E -- "No" --> F["Stop pipeline and remediate"]
    E -- "Yes" --> G["Promote digest to staging"]
    G --> H["Staging tests"]
    H --> I{"Approved?"}
    I -- "No" --> F
    I -- "Yes" --> J["Deploy same digest to production"]
    J --> K["Post-release verification"]
~~~

Example production deployment manifest directly referencing a digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...<hex-digest>
          ports:
            - containerPort: 3000
~~~

In practice, the digest string must be the full value returned by the registry; the abbreviated portion above is for illustration only. The pipeline should update the manifest or deployment parameters with the actual digest, then store the applied configuration.

When promoting from staging to production, the pipeline does not rebuild the image. It updates approval status or deployment configuration so the exact same digest is used in the target environment. This ensures staging results directly correlate with the content deployed to production.

## 7. Verifying the Actually Running Artifact

After deployment, verify the content loaded by the execution platform. Reading only the input manifest is insufficient because rollout might be incomplete, old pods might still be running, or a node might encounter an image pull error.

Verification steps typically include:

1. Check that the workload configuration references the expected digest.
2. Check that new replicas are ready and old replicas have been replaced.
3. Inspect the image status reported by the runtime for each container.
4. Verify logs, metrics, and business transactions after shifting traffic.
5. Record the digest, environment, deployment timestamp, and verification result in the release record.

In Kubernetes, inspect the declared image and pod status:

~~~bash
kubectl get deployment orders-api -o yaml
kubectl get pods -l app=orders-api
kubectl describe pod <pod-name>
~~~

The **Image** field reflects the declared reference, while **Image ID** in container details typically reveals the image identifier actually used by the runtime. How **Image ID** is formatted can vary by runtime and platform; compare against the expected digest rather than making blind string assumptions.

If a workload has multiple containers or architectures, verify the right container and platform. With a multi-architecture image index, the index digest stays identical while the runtime picks the sub-manifest matching the node architecture. This is expected behavior as long as the index digest is the approved artifact.

## 8. An Image Digest Does Not Represent the Entire Release

Pinning digests solves exact image identification, yet a release may involve multiple independently changing components:

- Container image or application package.
- Kubernetes manifests, Helm charts, or deployment configuration.
- ConfigMaps, secrets, and environment parameters.
- Database schemas and migrations.
- Feature flags, routing rules, or service mesh config.
- Dependent service versions and API contracts.

Hence, two environments sharing the same image digest can still behave differently if configurations, secrets, schemas, or dependent services differ. A release record should capture key components, such as:

| Component | Information to record |
| --- | --- |
| Image | Repository and full digest |
| Source code | Commit or source revision |
| Build | Pipeline run, builder, and key metadata |
| Deployment configuration | Manifest commit, chart version, or rendered config |
| Runtime configuration | Non-sensitive config version; do not store raw secret values |
| Data | Migration/schema version and migration status |
| Verification | Test results, scans, signatures/provenance, and post-release checks |

Never include raw secret values in release records. Record only secret identifiers or versions if supported by the secret management system and permitted by policy.

## 9. Digests, Signatures, and Provenance

A digest answers the question: **is this content the exact content identified by that hash?** It does not answer:

- Who built the image?
- Which commit was the image built from?
- Did the pipeline run on a trusted builder?
- Which tests or approval steps did the artifact pass?
- Was the image replaced by an unauthorized party before entering the registry?

To answer these questions, add software supply chain mechanisms:

- **Artifact signatures:** verify the artifact was signed by a trusted identity or key. Signatures must bind to the digest so they cannot be detached from the content.
- **Provenance:** describes source inputs, builder, workflow, and artifact creation details.
- **SBOM:** lists software components and dependencies inside the artifact to assist vulnerability assessment.
- **Policy enforcement:** permits deploying only artifacts meeting policy, e.g., signed digests, trusted build origins, and passing scans.
- **Access control and auditing:** restricts who can push, delete, or alter tags; preserves registry operation history.

Digests, signatures, and provenance address different questions and should be used together when high assurance is required.

## 10. Managing Tags and Digests in CI/CD Workflows

A clear tagging convention helps humans locate artifacts, while digests let pipelines lock content. These tag groups can be used:

| Tag type | Example | Purpose | Recommended policy |
| --- | --- | --- | --- |
| Release version | 1.4.0 | Easy-to-lookup product label | Prohibit overwriting after release |
| Build number | build-20261202.15 | Links to a single pipeline run | Unique per build |
| Commit | git-a1b2c3d | Traces back to source code | Never reuse for other content |
| Release channel | candidate, stable | Points to version currently chosen for a channel | Movable via approval workflow |
| Convenience label | latest | Quick pointer to the newest pushed image | Do not use as production identifier |

A practical workflow:

1. Pipeline checks out a specific commit and builds the image.
2. Pipeline generates unique tags per build or commit.
3. Pipeline pushes the image to the registry and captures the returned digest.
4. Tests, scans, and artifact signing execute against or bind to that digest.
5. Release record stores the digest alongside metadata and verification results.
6. Staging deploys by digest; once criteria pass, production uses that exact digest.
7. Channel tags like **stable** can be updated to aid lookup, while production manifests keep the approved digest.
8. Registry retains artifacts long enough for rollback, auditing, and incident investigation.

If the registry supports immutable tags, pipelines should fail explicitly when attempting to overwrite an existing release tag. Do not silently switch to another tag or ignore the error, as doing so corrupts the link between release records and artifacts.

## 11. Rollback and Incident Investigation

When a new version causes failures, digests identify the older artifact to restore. Instead of redeploying a tag that may have shifted, operations uses the digest saved in the earlier release record.

A basic rollback procedure:

1. Identify the failing release and the currently running digest.
2. Locate the most recent verified successful release record.
3. Verify the old digest still exists in the registry and is compatible with current configuration, schema, and dependent services.
4. Update workloads back to the old digest.
5. Monitor rollout, health checks, errors, latency, and business transactions.
6. Record the decision, before/after digests, and recovery outcome.

A digest reproduces the exact image, yet does not guarantee the whole system rolls back safely. If a database migration altered schemas incompatibly, or if secrets and configurations changed, a separate roll-forward or data recovery plan is needed. Thus, release records must link image digests with configuration versions and migrations.

During an incident investigation, you should be able to answer:

- Which digest did the affected environment run?
- Which commit and pipeline run built that digest?
- Which tags pointed to that digest at release time?
- Which tests, scans, signatures, and approvals were completed?
- Which versions of configuration and schema were active in that environment?
- When was the last tag change, and which identity performed it?

## 12. Common Pitfalls

**Assuming version tags are always immutable:** tag **1.4.0** can still be overwritten if the registry permits it. Enable immutability policies and pin digests when deploying.

**Using latest in production:** this tag is typically updated to the newest pushed image or by team convention. It indicates nothing about release approval and can leave nodes running different content.

**Rebuilding when promoting to production:** rebuilding from the same commit can still produce a different digest due to changing dependencies, build timestamps, base images, or builder environments. Promote the exact tested artifact.

**Assuming a digest proves an image is safe:** a digest only identifies content. Scans, signatures, provenance, policies, and access controls are needed to assess origin and risk.

**Storing digests only in pipeline logs:** logs can expire or be hard to query during recovery. Store digests in release metadata or release management systems with proper retention.

**Assuming pinning a digest guarantees the artifact stays downloadable:** digests do not stop registries from deleting content. Retention, backups, or artifact replication aligned with recovery needs are still necessary.

## 13. Checklist for Artifact Identity Management

- [ ] Every build has a clear identifier and lookup tag.
- [ ] Pipeline captures the full digest from the registry after pushing.
- [ ] Test, scan, and artifact signing steps reference the exact digest.
- [ ] Release tags are protected from overwriting per registry policy.
- [ ] Production manifests pin digests rather than relying solely on mutable tags.
- [ ] Staging and production use the exact same approved digest.
- [ ] Release records link digests to commits, pipelines, configurations, and migrations.
- [ ] Push, delete, and tag-change permissions are restricted and audited.
- [ ] Registry retains artifacts long enough for rollback and incident investigation.
- [ ] Post-deployment, actual workload digests are reconciled against expected digests.

## Conclusion

A tag is a human-readable label that registries can repoint to different content; a digest is a content-based identity that pinpoints an exact manifest or image index. Reliable deployment workflows use tags for lookup, digests for pinning artifacts, and signatures alongside provenance for verifying origins. When pipelines build once, record digests, verify, and promote the same artifact across environments, operations teams minimize drift, investigate incidents clearly, and restore the exact approved version.
