# Content-Based Artifact Identification Instead of Filename or Tag Only

Filenames, package versions, or container tags help humans locate artifacts, but they do not guarantee that two downloads under the same name receive the exact same content. A `latest`, `stable`, or `v2.1.0` tag can be updated; a file can be replaced in storage; a registry can return different content if publish permissions are abused. In a CI/CD pipeline, verification, approval, release, and deployment decisions must bind to the exact verified bytes.

In the **Artifacts and Registries** section of the `DEVSECOPS_PIPELINE_SECURITY` module, this lesson focuses on **identifying artifacts by content rather than filename or tag alone**. The principle is to compute a cryptographic digest over the artifact content, store the digest alongside metadata and provenance, re-verify it at each handoff boundary, and use the digest as the identifier during promotion or deployment. Names and tags remain useful for lookup, but the digest determines the exact accepted content.

## 1. How Do Artifact Names and Content Identifiers Differ?

An artifact typically carries multiple attributes:

- **Display name:** for example, `service.tar.gz`, `backend`, `release-2.1.0`.
- **Version:** product version managed by the release team, for example `2.1.0`.
- **Tag:** a registry label pointing to a manifest or content, for example `stable` or `2.1.0`.
- **Digest:** a hash value computed from specific content, for example `sha256:...`.
- **Provenance/attestation:** evidence describing which source, workflow, and builder produced the artifact.
- **Signature:** cryptographic evidence binding the content or digest to a trusted signing identity.

Names, versions, and tags are metadata that can change or be reused depending on registry policy. A digest is a content-based identifier. If even a single byte changes, the digest of the entire file changes, with negligible collision probability when using a secure hash algorithm such as SHA-256.

| Attribute | Question Answered | Can It Change Without Changing Content? |
|---|---|---|
| Filename | What do users call the artifact? | Yes |
| Package version | Which version did the release team assign? | Can be republished if the registry allows it |
| Container tag | Which name points to the image? | Yes |
| Digest | What is the exact content? | No, unless the content is identical or a hash collision occurs |
| Signature | Who signed or attested the content? | Signature may differ; signer must be verified |
| Provenance | How and from where was the content produced? | Separate evidence; must be verified |

A release can keep the same name and version while its content has been replaced. Conversely, the same digest can be referenced by multiple names or versions. Therefore, use names/versions for display and digests for verification, promotion, and deployment.

## 2. How Does a Cryptographic Digest Work?

A digest is the output of a cryptographic hash function applied to the bytes of an object. With SHA-256, the output is 256 bits long, typically represented as 64 hexadecimal characters. OCI registries typically represent digests in the form `sha256:<hex>`.

Example for a file:

```bash
sha256sum dist/service.tar.gz
```

Example output format:

```text
<64_HEX_CHARACTERS>  dist/service.tar.gz
```

The actual value must be computed from the file in the pipeline. Do not copy placeholder examples into release manifests.

Key properties:

- The same byte sequence produces the same digest under the same algorithm.
- Changing any byte, embedded metadata, or byte order changes the digest.
- The digest is independent of the filename; renaming the file does not change the digest.
- The digest can be recomputed at the receiving end to detect modifications during storage or transit.
- A digest alone does not indicate who built the artifact, whether it is safe, or whether the source was reviewed.

For directory artifacts, you must define a deterministic packaging method or an ordered manifest format. Hashing a directory has no standard definition without specifying file order, paths, permissions, symlinks, and metadata. In practice, digests are typically computed over a deterministically built archive or over individual blobs plus an aggregate manifest.

## 3. Using Digests for Files, Packages, and Container Images

### Files and Archives

For tarballs, zips, or binaries, compute the digest on the exact file that will be released. If a file is recompressed, given new timestamps, or has entry order changed, the archive bytes may differ even though the extracted contents are equivalent. When reproducible builds are needed, normalize timestamps, file ordering, owner/mode, and archive metadata before computing the digest.

During upload and download, verify the exact same digest:

```bash
set -euo pipefail

sha256sum dist/service.tar.gz > dist/SHA256SUMS
sha256sum --check dist/SHA256SUMS
```

This command illustrates how to generate and verify a checksum. If both the checksum file and the artifact are produced by an untrusted job, an attacker can replace both. To prove origin, the checksum must be tied to provenance or a signature verified against an independent trust root.

### Package Registries

Package registries typically identify packages by a combination of namespace, name, and version. Some registries support immutable versions, checksums, or content digests. Verify what the registry actually guarantees:

- Are version overwrites blocked after publishing?
- Which digests/checksums does the registry provide, and over which files are they computed?
- Can the exact package version/digest be downloaded via API?
- Are there audit logs for publish, delete, unpublish, or metadata changes?
- Are signatures, provenance, or trusted publishing supported?

Store the package coordinates alongside the digest—for example, `group:name:version` plus the SHA-256 of the downloaded file. Do not treat the version as proof of content if the registry permits overwriting or republishing.

### OCI Container Images

In an OCI/Docker registry, an image tag is a mutable reference name. A digest identifies the content of a manifest or image index. For example:

```text
registry.example.com/team/service@sha256:<64_HEX_DIGEST>
```

For multi-architecture images, a single digest can point to a manifest index containing platform-specific manifests. The client selects the matching manifest for its architecture on pull. Understand whether the stored digest is the index digest or a specific platform manifest digest, and record the platform when reproducibility is required. Never replace a digest with a tag after verification.

OCI digests are typically computed over the manifest or index bytes per registry specification, rather than simply hashing the entire extracted filesystem. Individual layers have their own digests and are referenced from the manifest. When inspecting an image, verify the digest of the pulled object and the signature/provenance bound to that digest.

## 4. Why Are Tags Insufficient to Identify an Artifact?

A tag is a convenient pointer. Anyone with registry write access can update a tag to point to a different digest. For example, `service:stable` may point to digest A today and digest B tomorrow.

Common scenarios:

- A test job pulls `service:2.1.0` initially, but the deploy job pulls the same tag later after the tag was overwritten.
- Someone publishes a new image under the `latest` tag without a corresponding pull request or approval.
- A registry mirror synchronizes tags on a schedule, creating a window where the mirror and upstream registry resolve the same tag to different digests.
- A workflow writes a release tag without recording the actual pushed digest.
- A deployment system configures images by tag, so a subsequent restart or scale-out can pull new content.

Controls:

- Enforce immutable tag policies if supported by the registry, especially for release versions.
- Disallow arbitrary overwriting/deleting of release tags; audit all changes.
- Record the digest in release metadata immediately after build/publish.
- Reference digests during promotion and deployment rather than re-resolving tags.
- If human-friendly tags are needed, attach the tag to the verified digest while retaining the digest as the authoritative identifier.
- Query the digest from the registry after pushing and compare it against the candidate digest.

Tags can be useful in UIs or documentation, but release policies should make decisions based on digests.

## 5. A Digest Guarantees Integrity, Not Authenticity

This is the most common point of confusion:

- **Integrity:** Does the received content match the content that was hashed or approved?
- **Authenticity:** Did the content or digest actually originate from a trusted builder/publisher?
- **Provenance:** From which source, workflow, builder, and inputs was the artifact produced?
- **Security:** Does the artifact meet security requirements, contain no malicious functionality or blocking vulnerabilities, and pass all gates?

If an attacker replaces both the artifact and an unprotected checksum file, the checksum comparison will still succeed. If an attacker has permission to publish an artifact and sign it with an unprotected key, a signature alone is insufficient. You must verify the signer identity, trust policy, builder, and provenance.

A trustworthy workflow must combine:

1. Computing the digest over the final artifact.
2. Generating provenance linking the digest to the repository, commit, workflow, and builder.
3. Signing the attestation/provenance using a managed builder identity.
4. Verifying the signature and claims under a policy independent of the build job.
5. Enforcing security gates against that exact digest.
6. Storing the digest and evidence where build jobs cannot arbitrarily overwrite them.

An SBOM adds an inventory of dependencies inside the artifact. The SBOM should be bound to the digest of the artifact it describes; if the artifact changes, regenerate or re-verify the corresponding SBOM.

## 6. Creating a Release Manifest Bound to a Digest

A manifest links the product name, version, source, and artifact digest. A manifest may include:

| Field | Purpose |
|---|---|
| `artifact_name` | Human-readable name of the artifact |
| `version` | Product version |
| `repository` | Verified source repository |
| `source_commit` | Checked-out commit SHA |
| `workflow_run` | Workflow path/revision and run ID |
| `builder` | Runner/builder identity |
| `artifact_digest` | Digest of the file or OCI object |
| `media_type` | Content type, e.g., tar.gz or OCI image |
| `platform` | OS/architecture if the artifact is platform-dependent |
| `sbom_digest` | Digest of the SBOM bound to the artifact |
| `provenance_ref` | Location or identifier of the attestation |
| `signature_ref` | Signature/attestation and signer identity |

Illustrative manifest example:

```json
{
  "artifact_name": "service",
  "version": "2.1.0",
  "repository": "https://github.com/ORG/REPO",
  "source_commit": "<FULL_COMMIT_SHA>",
  "workflow_run": "build-release/12345",
  "builder": "trusted-ci-builder",
  "artifact_digest": "sha256:<64_HEX_DIGEST>",
  "media_type": "application/gzip",
  "sbom_digest": "sha256:<SBOM_DIGEST>",
  "provenance_ref": "attestation://release/12345"
}
```

Values in this example are placeholders, not real evidence. The manifest must be signed or embedded in a verifiable attestation. Do not trust a manifest simply because it sits next to the artifact in the same directory or was downloaded from the same untrusted source.

If a release contains multiple files, the manifest should list each file with its digest and role. For multi-architecture OCI images, record the index digest and platform manifests according to policy so consumers know exactly which object was verified.

## 7. Verifying the Digest at Every Handoff Boundary

Digests must be verified wherever an artifact is created, stored, downloaded, and deployed. Hashing once in the build job does not guarantee the file remains intact in later steps.

Reference workflow:

1. **After build:** Compute the digest of the complete artifact; record the source SHA, workflow run, and builder identity.
2. **On upload:** Store the artifact in a controlled store and persist the digest/metadata alongside the run ID.
3. **On verify:** Download the artifact, recompute the digest, and compare it against the digest verified via provenance/attestation.
4. **On publish:** Re-verify the digest immediately before pushing; record the digest returned by the registry.
5. **On promote:** Use the exact same digest for staging and production; do not rebuild or re-resolve tags.
6. **On deploy:** Configure workloads by digest and verify that the runtime actually runs the approved image digest.
7. **On audit:** Link the digest to approvals, package versions, registry records, and deployment IDs.

If any step yields a different digest, halt the pipeline. Do not automatically accept the new value simply because the filename or version remains the same. Rebuild the candidate or investigate the cause of the change.

## 8. Example: Computing and Verifying an Artifact Digest

The workflow example below builds a package tarball, computes its SHA-256 digest, and uploads the candidate. Actions are pinned using reviewed full SHA placeholders.

```yaml
name: artifact-build

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - name: Build package
        run: |
          npm ci
          npm test
          npm pack --ignore-scripts --pack-destination dist

      - name: Calculate content digest
        shell: bash
        run: |
          set -euo pipefail
          test -n "$(find dist -maxdepth 1 -type f -name '*.tgz' -print -quit)"
          sha256sum dist/*.tgz > dist/SHA256SUMS
          sha256sum --check dist/SHA256SUMS

      - name: Upload candidate
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: service-candidate
          path: dist/
          if-no-files-found: error
          retention-days: 7
```

When a verify or publish job downloads the artifact, it must recompute the SHA-256 of the tarball and compare it against the digest provided via verified provenance/attestation. A `SHA256SUMS` file bundled inside the same artifact only helps detect transit errors or accidental modifications; if the build job is compromised, an attacker can alter both the tarball and the checksum.

Verification example at the receiving end:

```bash
set -euo pipefail

sha256sum --check dist/SHA256SUMS
ACTUAL="$(sha256sum dist/service-2.1.0.tgz | cut -d ' ' -f 1)"
test "$ACTUAL" = "$EXPECTED_SHA256"
```

`EXPECTED_SHA256` must come from verified metadata/provenance or a trusted promotion system. Do not read the expected digest from a file supplied by the same untrusted source and treat the comparison as source authentication.

## 9. Promotion and Deployment by Digest

Once an artifact has been verified, all environments should use the exact same digest. For example:

```text
staging:    registry.example.com/team/service@sha256:<APPROVED_DIGEST>
production: registry.example.com/team/service@sha256:<APPROVED_DIGEST>
```

Promotion from staging to production is a change in approval state or access permissions for the same artifact—not rebuilding another package with the same version. If a rebuild is needed, it becomes a new artifact with a new digest and must pass all gates again.

In Kubernetes, configure the image in workload manifests by digest. After deployment, inspect the image ID/digest reported by the runtime; a tag shown in the manifest is not sufficient proof that the node ran the exact content. With registry proxies or mirrors, verify the digest on the mirror and ensure the content was replicated intact.

Do not create a `stable` alias and have production reference only that alias when the goal is to prove exact content. If the organization must use tags for a legacy system, store the tag-to-digest mapping at promotion time and verify the mapping before deployment.

## 10. Registry Policy and Immutable Storage

Because registries store and distribute artifacts, registry configuration directly impacts trust.

Controls to consider:

- **Immutable versions/tags:** Prevent overwriting release versions or tags; restrict delete permissions.
- **Namespace isolation:** Separate internal packages, teams, and environments; prevent public packages with matching names from causing dependency confusion.
- **Least privilege:** Tokens should only push/pull to the exact repository or package; separate publish permissions from registry administration.
- **Retention:** Retain artifacts and provenance long enough for audits, investigations, and rollbacks; do not let lifecycle policies purge required evidence.
- **Replication:** Verify digests after replicating across regions/registries; do not rely solely on tag names.
- **Audit log:** Record actor, token identity, package/version, digest, push/delete/retag actions, and timestamps.
- **Quarantine/scanning:** Scan artifacts before allowing consumers to download or deploy; bind policy status to the digest.
- **Access control:** Restrict who can modify retention, immutability, trust roots, and signing policies.

Do not use a single registry administrator credential across all jobs. Build jobs typically only need to pull dependencies; publish jobs only need to push a specific package; consumer/deploy jobs only need to pull authorized artifacts. Registry admin credentials should belong to a dedicated administrative workflow and be strictly audited.

## 11. Handling Digest Mismatches or Replaced Artifacts

A digest mismatch may result from download corruption, the wrong file, non-deterministic compression, registry tampering, or a security incident. Regardless of cause, never proceed with promotion until the reason is determined.

Response procedure:

1. Halt publishing/deployment and mark the candidate as invalid.
2. Record the expected digest, actual digest, artifact ID, registry, run ID, and timestamp.
3. Inspect provenance/signatures, upload origin, actor, and registry audit logs.
4. Determine whether the artifact changed during build, upload, replication, download, or post-publish.
5. If credential compromise is suspected, revoke/rotate tokens and inspect other packages published by the same identity.
6. Quarantine or revoke the affected version/digest according to registry capabilities.
7. Rebuild from verified source and inputs in a clean builder; generate a new digest and provenance.
8. Re-promote only after new security gates and approvals succeed.

Never overwrite an old digest in records to "fix" a mismatch. Preserve the original evidence to support investigation and identify which consumers downloaded the artifact.

## 12. Content-Based Artifact Identification Checklist

- **Files/packages:** Is the digest computed on the exact bytes to be released?
- **Algorithm:** Is an organization-approved hash algorithm used with an explicit digest format?
- **Containers:** Are images referenced by OCI digest, distinguishing index from platform manifests?
- **Tags/versions:** Does the registry enforce immutable version/tag policies? Are tags used only as metadata rather than proof of content?
- **Manifest:** Does it link name, version, source commit, workflow run, builder, digest, and media type?
- **Authenticity:** Are signatures/provenance verified against signer/builder identity and trust policy?
- **SBOM:** Is the SBOM bound to the digest of the artifact it describes?
- **Transfer:** Is the digest recomputed after download, replication, and prior to publish/deploy?
- **Promotion:** Do staging and production use the exact same approved digest?
- **Registry:** Are least privilege, audit logs, retention, and overwrite/delete restrictions enforced?
- **Runtime:** Can the deployment platform confirm the exact digest actually running?
- **Incidents:** Is there a procedure to halt promotion, quarantine, revoke credentials, and preserve evidence on digest mismatch?

Security gates should reject an artifact if the digest mismatches, signature/provenance is invalid, source/builder is unauthorized, the manifest lacks required fields, or the registry permits uncontrolled modification of released content. Exceptions require an owner, justification, scope, and expiration.

## Conclusion

Content-based identification enables pipelines to accurately distinguish a verified artifact from another file or image sharing the same name. Compute digests over complete artifacts, bind digests to source and builder via provenance, verify signatures, re-check at every handoff boundary, and promote/deploy using immutable digests. Filenames, versions, and tags continue to help humans manage releases; digests coupled with origin evidence form the authoritative basis for deciding which artifacts are published and run in production.
