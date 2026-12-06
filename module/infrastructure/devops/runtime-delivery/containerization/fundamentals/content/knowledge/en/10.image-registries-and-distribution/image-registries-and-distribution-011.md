# Inspecting Manifests or Image Indexes Before Multi-Platform Distribution

An image released for multiple CPU architectures must provide the right variant for each target platform. Linux AMD64 machines require a manifest containing binaries and libraries built for AMD64; Linux ARM64 machines require an ARM64 manifest. If a registry holds only a single manifest, or an image index points to the wrong variant, containers may fail to start even though build and push commands succeeded.

Before distributing a multi-platform image, inspect the manifest structure in the registry, verify platform descriptors, compare each child manifest's digest, and test pulling the right variants. In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, this bridges image concepts, OCI, runtimes, and CPU architectures with a release workflow capable of running images consistently across heterogeneous hosts.

## 1. Manifests and Image Indexes Solve Two Different Problems

An image manifest describes the contents of a single concrete image. It references a config blob and a list of layers. An image index (also called a manifest list in Docker terminology) describes a set of child manifests, each typically built for one platform such as Linux AMD64 or Linux ARM64.

| Component | Function | Scope |
|---|---|---|
| Image manifest | Describes the config and layers forming an image | One concrete image variant |
| Image index | Lists child manifests and their platform metadata | Multiple variants under one reference |
| Config blob | Holds image settings like OS, architecture, entrypoint, environment, and history | One image manifest |
| Layer blob | Holds layered filesystem data | Referenced by a manifest |

For example, tag `payments-api:2.4.0` can point to an image index containing two manifests:

~~~mermaid
flowchart TD
    T[payments-api:2.4.0] --> I[OCI image index]
    I --> A[Manifest linux/amd64]
    I --> B[Manifest linux/arm64]
    A --> AC[Config amd64]
    A --> AL[Layers amd64]
    B --> BC[Config arm64]
    B --> BL[Layers arm64]
~~~

When a client pulls that tag, the registry returns the index. Docker Engine selects the child manifest matching the host's OS and architecture, then downloads the config and layers referenced by that child manifest. Users can reference the same image name across multiple architectures without manually picking separate tags per CPU.

If a tag points only to a single image manifest rather than an index of variants, clients on other platforms may report architecture mismatches or fail to execute binaries inside the image.

## 2. Common Manifest Formats

Two format families appear widely in container image distribution:

| Format | Media type | Meaning |
|---|---|---|
| OCI image manifest | `application/vnd.oci.image.manifest.v1+json` | Describes config and layers of one image per OCI spec |
| OCI image index | `application/vnd.oci.image.index.v1+json` | Set of descriptors referencing manifests or nested indexes |
| Docker image manifest schema 2 | `application/vnd.docker.distribution.manifest.v2+json` | Image manifest in Docker schema 2 format |
| Docker manifest list schema 2 | `application/vnd.docker.distribution.manifest.list.v2+json` | List of child manifests in Docker format |

OCI and Docker schema 2 play parallel structural roles while differing in media types and format details. Registries, proxies, and distribution tools can vary in format support. Check the actual media type returned by your target registry.

An image index or manifest list typically carries `schemaVersion: 2` and a `manifests` array. Each array entry is a descriptor containing fields such as:

- `mediaType`: content type referenced by the descriptor.
- `digest`: digest of the child manifest or referenced object.
- `size`: content size in bytes.
- `platform.os`: operating system, e.g., `linux`.
- `platform.architecture`: architecture, e.g., `amd64`, `arm64`, `arm`.
- `platform.variant`: architecture variant when needed, e.g., `v7` or `v8`.
- Additional platform fields such as `os.version` or `os.features` in specific cases.

Platform descriptors serve as metadata for client variant selection. They must match the actual contents of the underlying manifest and config; labeling a descriptor `linux/arm64` cannot turn an AMD64 binary into an ARM64 binary.

## 3. When Is an Image Index Needed?

An image index is useful when the same application version must run across multiple platforms:

- Linux servers running AMD64.
- ARM64 servers or ARM workstations.
- ARM devices requiring specific CPU variants such as ARMv7.
- Scenarios distributing Windows images matching distinct host OS versions.

Example shared tag:

~~~text
registry.example.com/team/payments-api:2.4.0
~~~

The tag can point to an index containing:

| OS | Architecture | Variant | Example environment |
|---|---|---|---|
| `linux` | `amd64` | — | x86-64 servers |
| `linux` | `arm64` | `v8` or omitted depending on descriptor | 64-bit ARM servers |
| `linux` | `arm` | `v7` | Compatible 32-bit ARM devices |

Not every project needs to publish all architectures. Include only platforms truly supported by the application, runtime, native dependencies, and test suite. A published platform list is a distribution commitment; an untested variant can break user pulls or executions.

## 4. Identify Target Platforms Before Building

Before building, list the platforms requiring support using deployment infrastructure, target devices, CI runners, and product requirements.

Example list:

~~~text
linux/amd64
linux/arm64
~~~

Inspect the current builder:

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

`inspect` reveals the driver and the platforms the builder advertises. A builder may rely on native hosts, QEMU emulation, or multiple build nodes. Listing a platform on a builder does not automatically guarantee the application artifact works; resulting images must still be tested.

For native binaries, confirm compiler target architectures and linked libraries. For Java or Node.js applications, the runtime may be multi-architecture while native extensions still require building per platform. For Go, Rust, or C/C++, check target triples, cgo, libc, and shared libraries.

## 5. Building and Pushing Multi-Platform Images

Buildx can build multiple platforms and push the result to a registry:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 --tag registry.example.com/team/payments-api:2.4.0 --push .
~~~

With BuildKit, this builds all requested variants and publishes them to the registry. After pushing, the registry tag should point to an image index or Docker manifest list containing the corresponding child manifests.

You can capture build metadata to record the digest:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 --tag registry.example.com/team/payments-api:2.4.0 --push --metadata-file build-metadata.json .
~~~

Metadata files help pipelines record the output digest, yet a successful build does not replace checking what the registry actually stored. Inspect the tag after pushing because registries or intermediate tooling can affect the distributed format or content.

If building per architecture on separate native runners, push each image to a temporary tag first and then assemble a combined index. Ensure child manifests are referenced cleanly and the final release tag points to the intended index. Never overwrite a release tag with a single manifest after assembling an index.

## 6. Inspecting an Index from the Registry with Buildx

The recommended command to inspect image metadata on a registry is:

~~~bash
docker buildx imagetools inspect registry.example.com/team/payments-api:2.4.0
~~~

Output typically shows:

- Image reference name.
- Root object media type.
- Index or manifest digest.
- List of child manifests.
- Digest, media type, and platform for each manifest.

Abbreviated example:

~~~text
Name:      registry.example.com/team/payments-api:2.4.0
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:INDEX_DIGEST

Manifests:
  Name: ...@sha256:AMD64_DIGEST
  Platform: linux/amd64

  Name: ...@sha256:ARM64_DIGEST
  Platform: linux/arm64
~~~

Exact field labels and formatting can vary by Buildx version. Confirm media type, digests, and platforms rather than merely checking whether the tag exists in the registry.

If output lists only a single platform, check whether the tag points to a single manifest instead of an index. A tag existing and pulling successfully on the build host does not prove multi-architecture support.

### 6.1. Reading Raw Index JSON

To inspect the raw structure, add `--raw`:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0
~~~

If the object is an OCI index or Docker manifest list, the JSON contains a `manifests` field. Pipe the output to `jq` to inspect platform descriptors:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0 | jq '{mediaType, schemaVersion, manifests: [.manifests[] | {mediaType, digest, size, platform}]}'
~~~

If the registry returns a single manifest, the structure has `config` and `layers` instead of a platform list. That signals a need to recheck the tag or publishing workflow.

### 6.2. Tabulating Platforms and Digests

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0 | jq -r '.manifests[] | [(.platform.os // "-"), (.platform.architecture // "-"), (.platform.variant // "-"), .digest, .mediaType] | @tsv'
~~~

This table helps spot:

- Missing `linux/arm64` or other target platforms.
- Incorrect architecture declarations.
- Missing or incompatible variants for target devices.
- Unexpected duplicate descriptors for the same platform.
- Media types incompatible with the target registry or runtime.

Some indexes include descriptors for attestations—such as BuildKit provenance or SBOMs—showing `unknown/unknown` as the platform. These are not runnable image variants. Inspect descriptor annotations and media types before concluding an index holds stray or broken platforms. Do not strip attestations merely because they are not runtime platforms.

## 7. Verifying That Platform Descriptors Are Complete

Match each platform against your target list. For example, verify the index contains exactly one `linux/amd64` descriptor:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0 | jq -e '[.manifests[] | select(.platform.os == "linux" and .platform.architecture == "amd64")] | length == 1'
~~~

Check `linux/arm64`:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0 | jq -e '[.manifests[] | select(.platform.os == "linux" and .platform.architecture == "arm64")] | length == 1'
~~~

Returning `true` only proves exactly one descriptor matches that condition. It does not prove the child manifest downloads or runs cleanly. If the command outputs `false` or a non-zero exit code, examine the raw output and descriptors.

For 32-bit ARM, checking `architecture == "arm"` alone is insufficient; verify `variant` (such as `v7`) against the device's CPU/ABI requirements. For Windows containers, inspect `os.version` and host kernel compatibility.

## 8. Inspecting Each Child Manifest

After extracting digests from the index, inspect each child manifest directly:

~~~bash
docker buildx imagetools inspect registry.example.com/team/payments-api@sha256:AMD64_DIGEST
docker buildx imagetools inspect registry.example.com/team/payments-api@sha256:ARM64_DIGEST
~~~

Replace illustrative digests with real values from the index. Verify each child manifest contains:

- An appropriate media type, such as OCI image manifest or Docker schema 2 image manifest.
- A config descriptor with valid digest and size.
- A list of layers with digests and sizes.
- All layers served intact by the registry.

To read raw JSON for a child manifest:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api@sha256:AMD64_DIGEST
~~~

A single manifest normally contains `config` and `layers`. The config descriptor points to the config blob holding the image's OS and architecture. Confirm the platform inside the config matches the platform declared in the outer index descriptor.

A manifest is only metadata pointing to blobs. Inspecting JSON does not prove all blobs are downloadable or that the application starts. Pulling and running smoke tests on every platform remains essential.

## 9. Cross-Checking Index Platform Against Image Config

The index specifies platform on an outer descriptor; the child manifest's config blob also stores OS and architecture. Both sources must agree.

For an image pulled for a specific platform:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/payments-api:2.4.0
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' registry.example.com/team/payments-api:2.4.0
~~~

Test the ARM64 variant:

~~~bash
docker pull --platform linux/arm64 registry.example.com/team/payments-api:2.4.0
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' registry.example.com/team/payments-api:2.4.0
~~~

Two consecutive pulls on the same host may overwrite which local image is associated with that tag. If recording comparisons, save digest, image ID, and platform after each pull before running the next. A cleaner approach is running checks on separate runners/hosts per architecture.

When pulling a multi-platform index, Docker picks the manifest matching `--platform`. If the variant is missing, pulling fails with a no-matching-manifest error. If the descriptor mislabels the platform, clients may pull a variant that fails to run.

## 10. Verifying Media Types and Registry Compatibility

After pushing, check the media type the registry actually returns. Confirm:

- The release tag points to an OCI image index or Docker manifest list when multi-platform support is expected.
- Descriptors inside the index point to valid image manifests.
- The registry preserves child digests and referenced blobs.
- Proxies, mirrors, or promotion tools do not flatten an index into a single manifest.
- Pull tooling in target environments supports the published media types.

Some legacy systems or proxies support only specific media types. If a registry converts between Docker schema 2 and OCI, object digests can change because digests are computed over exact bytes and media types. Always capture the digest after publishing to the target registry rather than assuming a build-environment digest always remains unchanged.

When copying images between registries, use image copy tools that preserve multi-platform manifests/indexes, such as Skopeo or an equivalent copy workflow. Afterward, re-inspect the target registry and compare index and child manifest digests. Do not merely check that the tag appeared.

## 11. Testing Pulls on Every Target Platform

Once the index structure is sound, test real distribution. On an AMD64 runner or host:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/payments-api:2.4.0
docker run --rm --platform linux/amd64 registry.example.com/team/payments-api:2.4.0 --version
~~~

On an ARM64 runner or host:

~~~bash
docker pull --platform linux/arm64 registry.example.com/team/payments-api:2.4.0
docker run --rm --platform linux/arm64 registry.example.com/team/payments-api:2.4.0 --version
~~~

Replace `--version` with the application's actual verification command. If none exists, use a health endpoint, smoke test, or test startup command.

QEMU allows running foreign-architecture binaries on some builders/hosts, yet it cannot completely substitute for real hardware testing. Differences in instruction sets, performance, native libraries, or kernels may surface only on target hardware.

Every platform should at minimum pass:

1. Pulling the right tag or digest.
2. Confirming selected OS/architecture/variant.
3. Creating a container and executing the entrypoint.
4. Verifying native dependencies load cleanly.
5. Running smoke tests and health checks.
6. Stopping the container and checking exit status/logs.

## 12. Inspecting the Index Before Promotion or Release

Never promote a production tag merely because a build job reported success. Insert a registry verification step between push and promotion.

Suggested workflow:

1. Build target platforms and push to a temporary or commit-based tag.
2. Capture the index digest from the registry.
3. Inspect media type and descriptor list.
4. Confirm every target platform has a matching child manifest.
5. Inspect digest, config platform, and layer descriptors of every child manifest.
6. Pull and run smoke tests on runners matching each platform.
7. Verify provenance/SBOM/signatures per release policy if produced by the pipeline.
8. Promote the release tag to point to the verified digest.
9. Record index digest, child manifest digests, platforms, and test results in the release record.

Digests provide immutable content identification, yet do not prove a trusted origin on their own. When supply-chain security is required, verify signatures and attestations using appropriate tools and policies. Manifest/index inspection is one step in a trust workflow, not a substitute for provenance verification.

## 13. Common Errors When Inspecting Manifests or Image Indexes

| Symptom | Possible cause | Resolution |
|---|---|---|
| `no matching manifest for linux/arm64` | Index lacks an ARM64 descriptor | Build and publish the ARM64 variant, then re-inspect |
| Tag shows only one platform | Tag points to a single manifest or index lacks variants | Check media type and `manifests` array with `--raw` |
| Descriptor claims ARM64 yet container reports wrong architecture | Platform metadata disagrees with actual binary/config | Pull child manifest, inspect config and binary |
| Pull reports `manifest unknown` | Digest/tag missing or registry lacks referenced object | Verify digest, permissions, and target registry |
| Registry accepts tag yet older runtime fails to pull | Media type or schema unsupported by client | Check Engine version and media type served by registry |
| AMD64 image runs while ARM64 fails on native library | Dependency or binary compiled only for AMD64 | Build native dependencies per target and test on ARM64 |
| `unknown/unknown` descriptor appears | Likely an attestation/provenance descriptor | Read annotations and media type; distinguish from runtime images |
| Digest after registry copy differs from source digest | Registry/tool converted manifest or index contents | Re-inspect index and child manifests at target registry |
| ARMv7 pulls the wrong variant | Missing or incorrect platform `variant` | Inspect `architecture` and `variant` in descriptor |

Never hand-edit descriptors to make a platform look valid. Rebuild the artifact for the right target or fix the publishing step so the index references accurate child manifests.

## 14. Example Command Checklist

Suppose the image was just pushed:

~~~bash
IMAGE=registry.example.com/team/payments-api:2.4.0
~~~

View overview:

~~~bash
docker buildx imagetools inspect "$IMAGE"
~~~

Inspect root media type and manifest count:

~~~bash
docker buildx imagetools inspect --raw "$IMAGE" | jq '{mediaType, schemaVersion, manifestCount: (.manifests | length)}'
~~~

List platform descriptors:

~~~bash
docker buildx imagetools inspect --raw "$IMAGE" | jq -r '.manifests[] | [(.platform.os // "-"), (.platform.architecture // "-"), (.platform.variant // "-"), .digest] | @tsv'
~~~

Verify both AMD64 and ARM64 are present:

~~~bash
docker buildx imagetools inspect --raw "$IMAGE" | jq -e '[.manifests[] | select(.platform.os == "linux" and .platform.architecture == "amd64")] | length >= 1'
docker buildx imagetools inspect --raw "$IMAGE" | jq -e '[.manifests[] | select(.platform.os == "linux" and .platform.architecture == "arm64")] | length >= 1'
~~~

Test pulling each platform:

~~~bash
docker pull --platform linux/amd64 "$IMAGE"
docker pull --platform linux/arm64 "$IMAGE"
~~~

Afterward, run smoke tests on matching hosts or runners. Inspecting descriptors does not replace running the application.

## 15. Recording Release Details for Traceability

Release records for multi-platform images should capture:

- Release repository and tag.
- Index digest or manifest-list digest.
- Index media type.
- List of OS/architecture/variant entries.
- Digest and media type of each child manifest.
- Image config digest and platform fields inside the config.
- Build source revision and builder details.
- Pull and smoke-test results per platform.
- Provenance, SBOM, and signatures if present.

These details clarify which child manifest a given host selected, aid debugging when only one architecture fails, and support accurate digest-based promotion and rollback.

## 16. Key Takeaways

- An image manifest describes config and layers of one variant; an image index or Docker manifest list aggregates child manifests across platforms.
- Multi-platform tags should point to an index/list containing descriptors for every supported OS, architecture, and variant.
- Use `docker buildx imagetools inspect` to inspect registries and `--raw` to read raw JSON.
- Verify media types, digests, sizes, platform descriptors, configs, and layer descriptors.
- Cross-check declared index platforms against OS/architecture inside config blobs and real binaries.
- Distinguish runtime manifests from attestation descriptors such as `unknown/unknown`.
- Re-inspect after copying or promotion because registries/proxies can rewrite manifests.
- Pull and smoke-test each platform on matching runners/hosts; QEMU does not fully replace real hardware.
- Save both the index digest and child manifest digests for exact traceability of deployed variants.

Inspecting manifests or image indexes before releasing confirms the registry genuinely provides the right variants for every platform, reduces architecture errors, and creates clear evidence for controlled multi-platform image distribution.
