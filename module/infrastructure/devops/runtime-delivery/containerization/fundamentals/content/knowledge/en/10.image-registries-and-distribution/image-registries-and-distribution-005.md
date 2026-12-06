# Tagging Additional References and Pushing Images to Authorized Repositories

In the **Controlled Image Registries and Distribution** chapter, this lesson covers adding reference names to an existing local image, authenticating with a container registry, and pushing images to a repository where the account has write permissions. This workflow is typically performed after building and testing an image, before deploying it to servers or other container platforms.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. A registry is the distribution point for artifacts across environments; tagging the right repository, authenticating with the proper identity, and checking the digest after pushing help control published images.

## 1. Distinguishing Local Image, Tag, and Repository

After building, Docker saves the image in the local image store. Example:

```bash
docker build -t sample-api:1.0 .
```

This command creates a local image named `sample-api` with tag `1.0`. The image is not automatically sent to a registry. To distribute it, attach a tag containing the target repository name, log in to the registry, and push that tag.

An image name usually has the structure:

```text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG]
```

Example:

```text
registry.example.com/platform/sample-api:1.0
```

| Component | Meaning in example |
|---|---|
| `registry.example.com` | Registry host |
| `platform` | Namespace or project group on the registry |
| `sample-api` | Repository name containing the image |
| `1.0` | Tag describing the version or release channel |

If no registry host is specified, Docker defaults to Docker Hub. If no tag is specified, Docker uses `latest`. In organizational environments, explicitly write the full registry host, namespace, repository, and tag to avoid pushing to an unintended registry or namespace.

A tag is a mutable reference name. Many registries allow a tag to be updated to point to new content; some repositories enforce immutable tag policies to prevent overwrites. A digest is a content-based identifier and is better suited when an artifact must be pinned accurately.

## 2. Adding Tags with `docker image tag`

The `docker image tag` command creates a new reference pointing to an image already in the image store:

```bash
docker image tag SOURCE_IMAGE[:TAG] TARGET_IMAGE[:TAG]
```

For example, tagging the local image `sample-api:1.0` for a private repository:

```bash
docker image tag sample-api:1.0 \
  registry.example.com/platform/sample-api:1.0
```

This command does not rebuild the application, alter the image filesystem, or upload the image to the registry. It creates the reference name `registry.example.com/platform/sample-api:1.0` pointing to the existing local image. Docker can then use this reference name as input to a push command.

You can attach multiple tags to the same image:

```bash
docker image tag sample-api:1.0 \
  registry.example.com/platform/sample-api:1.0

docker image tag sample-api:1.0 \
  registry.example.com/platform/sample-api:stable
```

Both tags point to the local image at the time of tagging. If one tag is later updated to point to another image, the other tag does not automatically change.

### 2.1. Checking Tags Before Pushing

List local tags:

```bash
docker image ls sample-api
docker image ls registry.example.com/platform/sample-api
```

Inspect the ID and repository digests known to Docker:

```bash
docker image inspect registry.example.com/platform/sample-api:1.0 \
  --format 'ID={{.Id}} RepoTags={{json .RepoTags}} RepoDigests={{json .RepoDigests}}'
```

`RepoTags` lists local reference names. `Id` is the image ID, usually corresponding to the config JSON digest. `RepoDigests` may be empty if the image has not yet been pulled or pushed under that repository. Adding a local tag does not automatically generate a new manifest digest on the registry.

## 3. Selecting the Right Repository and Write Permissions

Before pushing, verify the exact target repository and authorized identity. A registry can hold multiple namespaces or projects; login access to the registry does not imply permission to write to every repository.

Information to verify:

- Registry host and port if the registry does not use the default port.
- Namespace, organization, or project containing the repository.
- Repository name and the team's tag naming convention.
- Account, access token, or credentials granted for pushing.
- Required permissions: at minimum write/push access to the target repository.
- Tag policy: whether tags may be overwritten or the repository enforces immutable tags.

Illustrative target name:

```text
registry.example.com/team-a/orders-api:2026.12.01
```

`team-a` must be a namespace the current account has write access to. If the repository does not yet exist, some registries auto-create repositories on first push when permissions and policies allow; others require creating the repository beforehand. Follow the workflow of the registry in use.

## 4. Authenticating with the Registry

### 4.1. Logging In

Log in to the registry host:

```bash
docker login registry.example.com
```

The Docker CLI prompts for credentials according to the authentication method supported by the registry. For organizational registries, credentials may be a username combined with an access token, robot account, service account, or integrated SSO mechanism.

Avoid using personal account passwords if the organization provides scoped, time-bound tokens. Tokens used for CI/CD should have least-privilege permissions, appropriate expirations, and be stored in the pipeline's secret store.

### 4.2. Passing Tokens via Stdin

In automated environments, pass tokens via stdin to avoid placing tokens directly in command-line arguments:

```bash
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

`REGISTRY_TOKEN` and `REGISTRY_USER` must come from a secret store or protected environment. Never record actual token values in Dockerfiles, committed `.env` files, public scripts, or pipeline logs.

### 4.3. Credential Store

Docker can store credentials via a credential helper or configured storage mechanism on the host. Without an appropriate credential store, credentials may be saved in Docker's config file using Base64 encoding, which is not secure encryption. On workstations and CI machines, use a platform-supported credential helper or secret management mechanism.

A successful login only confirms Docker holds valid credentials for the registry. Push permissions are still evaluated at the registry/repository level when the write operation executes.

## 5. Pushing Images with `docker push`

After tagging the repository reference and authenticating, push the release tag:

```bash
docker push registry.example.com/platform/sample-api:1.0
```

Docker checks the corresponding local image, then uploads the necessary blobs and manifest to the registry. Layers already present in the registry can be reused; thus, not every push transfers all layer data again.

Push output typically shows the status of each layer and the digest of the published manifest. Save this digest to uniquely identify the pushed artifact.

Push the second tag:

```bash
docker push registry.example.com/platform/sample-api:stable
```

If both tags point to the same image, the registry can reuse the layer blobs. However, each tag is a separate reference, and repository policies may handle tag overwrites differently.

### 5.1. Push Failures Due to Permissions

Common messages:

- `unauthorized`: not logged in, invalid token, or credentials rejected.
- `denied`: identity was authenticated but lacks permission for the operation, or policy rejected it.
- `name unknown` / repository not found: wrong repository name, wrong namespace, or repository has not been created as required by the registry.
- `manifest invalid` or similar errors: manifest or image format is rejected by the registry.

Do not work around permission errors by switching to an arbitrary account or pushing images into a personal namespace and treating it as a release repository. Verify the registry host, namespace, repository, token scope, and granted write permissions.

## 6. Complete Example: Build, Tag, Login, and Push

Suppose a team has an API application and a private registry at `registry.example.com`, repository `platform/orders-api`.

### Step 1: Build the Image

```bash
docker build -t orders-api:1.4.2 .
```

The image is created in the local image store with tag `orders-api:1.4.2`.

### Step 2: Add the Repository Tag

```bash
docker image tag orders-api:1.4.2 \
  registry.example.com/platform/orders-api:1.4.2
```

The new tag includes the full registry host, namespace, repository, and version.

### Step 3: Log In

```bash
docker login registry.example.com
```

Use an account or token granted push access to `platform/orders-api`.

### Step 4: Push the Image

```bash
docker push registry.example.com/platform/orders-api:1.4.2
```

Read the output to confirm layers processed successfully and record the manifest digest returned by the registry.

### Step 5: Verify the Image from the Registry

You can inspect the manifest and digest with Buildx:

```bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:1.4.2
```

If the registry supports it, you can pull the image back by the recorded digest:

```bash
docker pull registry.example.com/platform/orders-api@sha256:<digest>
```

Replace the placeholder with the actual digest. This confirms the registry serves the exact content identified by the digest.

## 7. Applying Multiple Tags by Release Convention

One image may need multiple tags for different purposes:

| Tag type | Example | Purpose |
|---|---|---|
| Specific version | `1.4.2` | Clearly identify the release |
| Commit | `git-a1b2c3d` | Trace image back to source revision |
| Release channel | `stable` | Point to the build the team considers stable |
| Environment | `staging` | Reference the image currently used by an environment |
| Build number | `build-1842` | Link to a specific pipeline run |

Example tagging the same image twice:

```bash
docker image tag orders-api:1.4.2 \
  registry.example.com/platform/orders-api:1.4.2

docker image tag orders-api:1.4.2 \
  registry.example.com/platform/orders-api:git-a1b2c3d

docker push registry.example.com/platform/orders-api:1.4.2
docker push registry.example.com/platform/orders-api:git-a1b2c3d
```

Version tags and commit tags make lookup convenient. Channel tags like `stable` or `latest` change when new releases ship, so never rely solely on mutable tags as proof that two environments are running the same artifact.

### 7.1. Tagging Rules

A good tagging convention should:

- Avoid reusing the same tag for two different builds when repositories require reproducibility.
- Attach a commit or build identifier to trace source and pipeline runs.
- Use explicit versions for releases that may require rollback.
- Update channel tags only through a controlled release workflow.
- Respect immutable tag policies if enabled on the registry.
- Never include secrets or sensitive info in tag names or labels.

## 8. Distinguishing Tag, Image ID, and Digest After Pushing

After pushing, several identifiers may appear:

| Value | What it identifies | Significance in distribution |
|---|---|---|
| Tag | Reference name in the repository | Human-readable, but mutable |
| Image ID | Image config JSON in the image store | Identifies local image configuration |
| Manifest digest | Manifest content stored by the registry | Immutable reference to a manifest |
| Index digest | Image index/manifest list content | References a multi-platform manifest set |
| Layer digest | Layer data blob | Allows the registry to locate and reuse layers |

Image ID does not necessarily match manifest digest. When pushing a single-platform image, output usually returns the published manifest digest. For multi-platform images, the registry may store an index pointing to manifests for multiple architectures; use inspect tools to distinguish index digests from per-platform digests.

To deploy an artifact precisely, record a reference like:

```text
registry.example.com/platform/orders-api@sha256:<manifest-or-index-digest>
```

A digest ensures referencing specific content. It does not on its own prove an image is secure or produced by the right publishing team; combine it with source verification, signatures, provenance, SBOMs, and registry policies.

## 9. Pushing Multi-Platform Images

If an image must run on multiple CPU architectures, such as `linux/amd64` and `linux/arm64`, publish a manifest list or OCI image index containing the appropriate manifest for each platform.

With Buildx, you can build and push multiple platforms in one command:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --push \
  .
```

The builder must support the target platforms. Depending on the builder and hardware, builds may use native nodes, emulation, or cross-compilation. After pushing, inspect the index:

```bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:1.4.2
```

`docker image tag` only tags an image already in the local image store; it does not combine multiple local images into a multi-platform index. For multi-platform images, use Buildx or an appropriate manifest workflow to create and push an index referencing child manifests.

## 10. Access Permissions and Credential Protection

Pushing images writes artifacts into a repository. Restrict permissions to the necessary level:

- Use dedicated accounts or robot/service accounts for CI/CD.
- Grant push permissions only to the namespaces or repositories requiring publishing.
- Prefer access tokens with minimal scopes and suitable expirations.
- Store credentials in a CI/CD secret manager or Docker credential helper.
- Never place tokens in Dockerfiles, build arguments, source code, shell history, or pipeline logs.
- Revoke tokens when no longer needed or when exposure is suspected.
- Enable scanning, signature, or source control policies if supported by the registry.

Do not confuse `docker login` with registry-wide admin rights. A registry may authenticate an identity successfully yet deny a push due to missing repository permissions. When encountering `denied`, check policies and granted permissions on the target namespace/repository.

## 11. Common Scenarios and Resolutions

| Symptom | Possible cause | Resolution |
|---|---|---|
| `docker push` reports repository does not exist | Wrong registry host, wrong namespace, or repository not yet created | Check full name and registry repository creation rules |
| `unauthorized` | Not logged in, expired token, or wrong registry host | Log in to the right host with authorized credentials |
| `denied` | Account lacks push rights or token lacks scope | Request write access on target repository; check token scopes |
| Pushed to wrong namespace | Target tag missing or has wrong registry/namespace | Check `docker image ls` and `docker image inspect` before pushing |
| Pushed wrong version | Local tag points to the wrong image | Verify source tag, image ID, and release metadata before tagging |
| Tag cannot be overwritten | Repository has immutable tags enabled | Use a new version/build tag per policy |
| Slow push | Large layers, slow network, or distant registry | Optimize layers, build cache, and connectivity; existing layers can be reused |
| Pulling by tag gets unexpected image | Tag was updated after the previous push | Use the recorded digest to pin the artifact |
| ARM64 image missing on AMD64 host | Only one platform published or index missing manifest | Build/push all platforms and verify with `imagetools inspect` |
| Docker CLI fails reading push or auth state | Credential helper or Docker client config issue | Check Docker config and helper securely; do not print secrets to logs |

## 12. Reference Release Workflow in CI/CD

An image release pipeline can be structured in sequence:

1. Check out a specific source revision.
2. Run tests, quality checks, and build artifacts.
3. Build the image tagged with version or commit SHA.
4. Scan the image and generate SBOM/provenance per policy.
5. Authenticate with the registry using a service account or token from a secret store.
6. Attach the full repository tag and push the image.
7. Record the registry-returned digest alongside build metadata.
8. Verify the published manifest/index and platforms.
9. Deploy using the approved digest rather than relying on mutable tags.

Abbreviated pipeline command example:

```bash
IMAGE=registry.example.com/platform/orders-api
VERSION=1.4.2

docker build -t orders-api:${VERSION} .
docker image tag orders-api:${VERSION} ${IMAGE}:${VERSION}
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
docker push ${IMAGE}:${VERSION}
```

In real pipelines, `REGISTRY_TOKEN` and `REGISTRY_USER` must be injected from a secret store. Enable fail-fast error handling (`set -e` in an appropriate shell or runner fail-fast behavior), extract the digest from output reliably, and persist the digest as pipeline artifact/metadata. The example above only illustrates operation ordering and does not replace verification, scanning, signing, and release checks.

## 13. Conclusion

Adding an extra tag creates a repository-qualified reference for an image already in the local image store. `docker login` authenticates identity with the registry; push permissions still depend on repository scopes and policies. `docker push` transfers required layer blobs and manifests to the registry, returning a digest that identifies the published artifact.

A reliable distribution workflow verifies the right registry, namespace, repository, and tag; protects credentials; verifies the digest after pushing; and uses digests whenever deploying the exact same artifact matters. For multi-platform images, build and push the appropriate index/manifests with Buildx or equivalent tools. These steps keep image distribution controlled across developer machines, CI/CD, and container runtime environments.
