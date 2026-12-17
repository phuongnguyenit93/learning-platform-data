# Binding an SBOM to the Exact Image Digest and Architecture

> **Chapter:** Component Inventory  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security spans build, distribution, and runtime: images are designed securely, scanned for vulnerabilities, inventoried with SBOMs, protected in registries, restricted by privileges, configured with secrets management, governed by Pod/Kubernetes policies, and monitored for incidents. An SBOM is only useful when a reviewer can prove it describes **the exact released image and the exact runtime architecture**.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **tag**, **image index/manifest list digest**, **per-platform manifest digest**, **image config digest**, and **SBOM file hash**; explain why these digests are not interchangeable.
2. Inspect an OCI image index to identify manifests corresponding to `linux/amd64`, `linux/arm64`, and variants such as `linux/arm/v7`; exclude `unknown/unknown` attestation descriptors from the list of runnable images.
3. Generate SPDX/CycloneDX SBOMs using Syft from **digest-pinned image references**, record the platform, tool, and scan timestamp, and verify the SBOM ↔ platform manifest ↔ image index mapping.
4. Design how to attach and verify an SBOM with its subject using OCI artifacts/referrers or signed attestations, avoiding confusing self-asserted metadata with cryptographic evidence.
5. Verify images by digest in a registry, correlate with Kubernetes/runtime, and build a CI/CD gate that rejects missing SBOMs, mismatched digests, wrong platforms, or unverified SBOM sources.

**Scope:** This lesson focuses on *identifying and binding* the component inventory. An SBOM by itself does not prove an image is secure, does not scan every vulnerability automatically, and does not replace provenance checks, signatures, policies, or secrets protection.

## 1. The Problem: "Having an SBOM" Does Not Answer Which Image It Belongs To

A build pipeline pushes `registry.example.invalid/team/api:2.4.0`. The security team receives `api-sbom.json` and runs a CVE matching tool. However, critical questions remain unanswered:

- Was the SBOM generated from source code before the build, from an image in the local daemon, or from an image **pushed to the registry**?
- Does this file describe `linux/amd64` or `linux/arm64`? Can one be reused when the two images install different packages?
- Does the `:2.4.0` tag still point to the same image as when the scan ran?
- Is the digest in the report the digest of the **multi-architecture index**, a single architecture manifest, the config JSON, or the SBOM file itself?
- When Kubernetes runs on ARM64 nodes, what evidence proves the scanner inspected the ARM64 components?

**Principle:** Identify the *scanned subject* accurately first, then bind the SBOM result to that subject. For multi-architecture images, both the **root index** and **per-platform manifests** must be understood.

## 2. The OCI Image Model: Tag, Index, Manifest, Config, and SBOM

A multi-architecture image is typically pushed under the same tag. The registry stores an **index** (Docker calls this a *manifest list* in the corresponding format). The index contains descriptors pointing to each platform's manifest; each manifest points to an image config and layers.

~~~mermaid
flowchart TB
    TAG["team/api:2.4.0<br/>mutable tag target"] --> IDX["Image index<br/>sha256:INDEX"]
    IDX -->|"linux/amd64"| A["Manifest amd64<br/>sha256:AMD"]
    IDX -->|"linux/arm64"| B["Manifest arm64<br/>sha256:ARM"]
    IDX -.->|"attestation descriptor"| X["Data manifest<br/>unknown/unknown"]
    A --> AC["Config amd64<br/>sha256:CONFIG_A"]
    A --> AL["Layers amd64"]
    B --> BC["Config arm64<br/>sha256:CONFIG_B"]
    B --> BL["Layers arm64"]
    SA["SBOM amd64"] -. "subject = sha256:AMD" .-> A
    SB["SBOM arm64"] -. "subject = sha256:ARM" .-> B
~~~

In the diagram, `sha256:INDEX`, `sha256:AMD`, and `sha256:ARM` are **illustrative placeholders**, not usable digests. In the lab, Docker commands will retrieve actual digests of a public image.

| Identifier | Object Hashed/Identified | Proper Use | Common Mistake |
| --- | --- | --- | --- |
| **Tag** such as `team/api:2.4.0` | Reference name pointing to a manifest or index at query time | Human-friendly release lookup; lock tags via policy if needed | Treating tags as immutable, scanning in the morning and deploying in the afternoon without checking digests |
| **Index digest** `sha256:INDEX` | Content of the image index/manifest list JSON | Pin the set of manifests distributed by the registry per platform; valid subject for an aggregate SBOM with defined coverage | Using the index digest as sole proof that all architectures were scanned |
| **Platform manifest digest** `sha256:AMD` | Manifest JSON containing config/layer descriptors for a specific platform | Bind the root filesystem/package SBOM per architecture | Using an amd64 SBOM for arm64 or mistaking an `unknown/unknown` manifest |
| **Config digest / image ID** | Image configuration JSON: OS/arch, Env, Cmd, rootfs diffIDs… | Configuration analysis, image history; auxiliary correlation | Binding an SBOM to `docker image inspect .Id` and calling it a registry manifest digest |
| **SBOM file hash** | Bytes of an SPDX/CycloneDX file | Check whether the SBOM file was modified after creation | Treating the file hash as automatic proof that the SBOM belongs to the image digest written inside it |
| **Artifact/attestation digest** | The signature or attestation artifact itself stored in the registry | Verify integrity and SBOM producer identity, signed subject | Confusing the SBOM artifact digest with the digest of the image the SBOM describes |

### Different Digests Because of Different Objects

Suppose an index has digest `I` and contains two manifests `M_amd64` and `M_arm64`. At runtime, an AMD64 node selects the matching manifest, while an ARM64 node selects the other. Typically:

~~~text
registry.example.invalid/team/api:2.4.0
  -> sha256:<INDEX_DIGEST>             # root reference
      -> linux/amd64 sha256:<AMD64_MANIFEST_DIGEST>
      -> linux/arm64 sha256:<ARM64_MANIFEST_DIGEST>
~~~

All three values **have their roles**, but they are not equal. A single-architecture image may have a tag pointing directly to a manifest without an intermediate index. Check the media type before assuming `.manifests[]` is always present.

### Differences Between `linux/arm` and `linux/arm64`

A platform is commonly represented as `os/architecture[/variant]`. For example:

- `linux/amd64`: x86-64.
- `linux/arm64` or `linux/arm64/v8`: 64-bit ARM; whether the descriptor records a variant depends on the image source.
- `linux/arm/v7`: 32-bit ARM, **different** from ARM64.
- `windows/amd64`: same CPU architecture as Linux AMD64 but a different operating system; an SBOM cannot be reused based solely on `architecture`.

For Windows images, OS version and platform attributes can matter; for ARM, the variant also matters. When an index contains multiple descriptors loosely matching one architecture, policy should require specifying full `os/arch/variant` and fail if selection is not unique.

## 3. SBOMs Must Be Bound to a Verifiable *Subject*

An SBOM is a list of software components, versions, package URLs (purl), licenses, and dependency relationships to the extent collected by the tooling. Two common formats are:

- **SPDX**: a document and relationship model across packages/files/dependencies; exported as JSON or other representations.
- **CycloneDX**: a list of components and dependencies, metadata, generating tools, and extension fields depending on the format version.

Both are useful for inventory, CVE scanning, license governance, and incident investigation. However, **a schema-valid JSON file does not by itself prove it was generated from the deployed image**.

Recommended *subject contract* to store alongside an SBOM:

| Field to Store | Example / Meaning |
| --- | --- |
| Repository | `registry.example.invalid/team/api`; do not store only a tag |
| Root index ref | `repository@sha256:INDEX`, if the image has an index |
| Subject manifest ref | `repository@sha256:AMD64_MANIFEST` for the AMD64 SBOM |
| Platform | `os=linux, architecture=amd64, variant=(empty)` |
| SBOM format | `SPDX-2.3 JSON` or a specific CycloneDX version |
| SBOM document | Storage location, SHA-256 of the file itself, scanning tool/version/config |
| Build identity | Commit, pipeline/job ID, builder, timestamp, policy |
| Attestation/signature | Signed subject digest, producer identity, verification method |

**At a minimum:** From a running image digest and platform, the organization must be able to locate the exact SBOM; conversely, from an SBOM, it must be possible to trace back to the image digest, platform, and evidence that the publisher controlled its generation.

### Declarative Binding vs. Attested Binding

There are three distinct levels of evidence:

1. **Filename containing the digest**, e.g. `api-amd64-sha256-abc.spdx.json`: easy to categorize, but can be misnamed or replaced.
2. **An SBOM ↔ digest/platform mapping file** stored alongside hashes: allows checking consistency across fields, but anyone with write access to the file can alter both the mapping and the SBOM simultaneously.
3. **A signed OCI artifact/referrer or in-toto attestation** binding a *subject* equal to the image/manifest digest: enables verifying the statement and signer identity against policy; this is the stronger supply-chain choice.

Do not equate step 2 with step 3. A signature **does not** assert that the package list is complete or that the image has no CVEs; it verifies *who stated what about which artifact*, provided the trust chain and verification policy are sound.

## 4. Common Ways an SBOM Is "Misbound"

| Scenario | What Goes Wrong | How to Detect/Fix |
| --- | --- | --- |
| Generate SBOM from `:latest`, deploy the tag hours later | The tag already points to a different digest | Pin the digest immediately after build/push; generate and deploy from the exact approved digest |
| Run `syft repo:tag` by default on an AMD64 machine | The tool may pick the AMD64 image while workloads run on ARM64 | Select the per-platform manifest digest or set the platform explicitly; inspect the index |
| Use hash from `docker image inspect .Id` to compare with OCI manifest digest | Config digest is mistaken for manifest digest | Retrieve digest from registry/index via `imagetools inspect`; compare matching object types |
| Scan only one platform and attach the SBOM to the root index claiming "fully scanned" | Missing packages/versions specific to other platforms | Attach per-platform SBOMs or an aggregate SBOM proving coverage of all leaf manifests |
| Count index entries by counting all `.manifests[]` | `unknown/unknown` attestation descriptors get counted as runnable platforms | Filter `platform.os/architecture` and check the `vnd.docker.reference.type` annotation |
| Two ARM manifests share an arch but differ in variant | Script picks the first result depending on ordering | Match on `os/arch/variant` and fail if not unique |
| SBOM taken from source tree instead of the final image | OS packages and base image dependencies are missing; builder could alter the artifact | Generate SBOM from the released image; source SBOM is supplementary only |
| Image rebuilt with the same commit/tag | Dockerfile, base image, timestamps, or dependencies change the digest | Every new digest is a new artifact; regenerate/reverify SBOM for that exact artifact |
| Registry drops artifact attestations or garbage-collects them | SBOM link is lost even though the image remains | Check referrers support, retention, read permissions, and post-release monitoring |
| Compare only package counts between two SBOMs | Two platforms have the same count but different contents | Compare package/version/purl and subject digest; do not use count as identity proof |

## 5. Standard Workflow for Publishing Multi-Architecture Image SBOMs

~~~mermaid
flowchart LR
  SRC["Reviewed commit"] --> BUILD["Buildx build & push<br/>linux/amd64, linux/arm64"]
  BUILD --> IDX["Pin index digest<br/>I"]
  IDX --> M1["Resolve manifest<br/>M_amd64"]
  IDX --> M2["Resolve manifest<br/>M_arm64"]
  M1 --> S1["Scan exact M_amd64<br/>SBOM-A"]
  M2 --> S2["Scan exact M_arm64<br/>SBOM-B"]
  S1 --> A1["Attach/attest<br/>subject=M_amd64"]
  S2 --> A2["Attach/attest<br/>subject=M_arm64"]
  A1 --> GATE["Verify subject, signer,<br/>platform, coverage"]
  A2 --> GATE
  IDX --> GATE
  GATE --> DEPLOY["Deploy by I<br/>and check runtime platform"]
~~~

### Five Operational Constraints

1. **Pin the root early:** After a successful push, capture the **actual digest from the registry** and store repository + digest; all downstream steps reference `repo@sha256:...`. Tags are only for finding releases.
2. **Walk the index:** Read runnable descriptors by `os/arch/variant`; each platform must resolve to **a single unambiguous manifest digest**. Attestation descriptors must not be treated as runtime images.
3. **Scan per manifest:** Generate SBOMs from the registry image referencing the exact leaf manifest digest, without relying on the scanner host's default platform.
4. **Bind subject and verify:** The SBOM document and attestation must point to the corresponding manifest digest. If a root-level SBOM is used, policy must specify which manifests it aggregates, data sources, and how completeness is verified.
5. **Correlate with runtime:** Track the platforms actually deployed, reconcile the approved index digest and corresponding manifests, and reapply checks whenever a rollout changes the image, architecture, or registry.

## 6. Lab A — Retrieving the Exact Image Digest and Two Platform Manifests

**Objective:** From a multi-architecture image tag in a registry, pin the root index digest, extract the exact `linux/amd64` and `linux/arm64` manifests, and ignore attestation descriptors. This lab **does not write** to any registry and does not require building an image.

**Requirements:** Bash (Linux/macOS/WSL/Git Bash), Docker CLI with Buildx, access to a public registry, and `jq`. The example uses `docker.io/library/alpine:3.21`; the tag may change over time, but **pinning the digest at the start of the lab** keeps the target constant across subsequent steps. Run commands in a **dedicated practice directory**, never inside a repository containing secrets.

### Step 1. Record the Index Digest of the Exact Tag at Lab Time

~~~bash
set -euo pipefail
mkdir -p sbom-platform-lab
cd sbom-platform-lab

REPO="docker.io/library/alpine"
TAG="$REPO:3.21"

# Docker returns the Digest of the root object currently pointed to by the tag.
docker buildx imagetools inspect "$TAG"
INDEX_DIGEST="$(
  docker buildx imagetools inspect "$TAG" |
  awk '$1 == "Digest:" {print $2; exit}'
)"

[[ "$INDEX_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] ||
  { echo "Khong doc duoc index digest hop le" >&2; exit 1; }

INDEX_REF="$REPO@$INDEX_DIGEST"
printf 'ROOT_INDEX_REF=%s\n' "$INDEX_REF"

# Subsequent steps query only by digest; tag changes will have no effect.
docker buildx imagetools inspect --raw "$INDEX_REF" > index.json
jq -e '(.manifests | type) == "array"' index.json >/dev/null
~~~

**Expected:** `INDEX_REF` has the form `docker.io/library/alpine@sha256:<64hex>` and `index.json` contains `manifests[]`. If a single manifest without `.manifests[]` is returned, the check fails: that signals switching to the single-architecture image flow rather than assuming an index.

### Step 2. Inspect Platforms and Auxiliary Descriptors

~~~bash
jq -r '
  .manifests[] |
  [
    (.platform.os // "unknown"),
    (.platform.architecture // "unknown"),
    (.platform.variant // "-"),
    .digest,
    (.annotations["vnd.docker.reference.type"] // "-")
  ] | @tsv
' index.json
~~~

**Expected:** At least `linux amd64` and `linux arm64` appear. If an `unknown unknown` row with the `attestation-manifest` annotation appears, it is build metadata rather than a runnable OS/architecture manifest. Do not add it to the denominator of "total platforms scanned".

### Step 3. Select Exact Manifests and Reject Ambiguous Results

~~~bash
pick_manifest() {
  local arch="$1"
  jq -er --arg arch "$arch" '
    [
      .manifests[]
      | select(
          (.platform.os // "") == "linux"
          and (.platform.architecture // "") == $arch
          and (.annotations["vnd.docker.reference.type"] // "") != "attestation-manifest"
        )
      | .digest
    ]
    | if length == 1 then .[0]
      else error("Platform khong ton tai hoac co nhieu manifest phu hop")
      end
  ' index.json
}

AMD64_DIGEST="$(pick_manifest amd64)"
ARM64_DIGEST="$(pick_manifest arm64)"
AMD64_REF="$REPO@$AMD64_DIGEST"
ARM64_REF="$REPO@$ARM64_DIGEST"

printf 'INDEX   %s\nAMD64   %s\nARM64   %s\n' \
  "$INDEX_DIGEST" "$AMD64_DIGEST" "$ARM64_DIGEST"

# Verify each digest points to a manifest containing layers/config.
docker buildx imagetools inspect --raw "$AMD64_REF" |
  jq -e '(.schemaVersion == 2) and ((.layers | type) == "array")' >/dev/null
docker buildx imagetools inspect --raw "$ARM64_REF" |
  jq -e '(.schemaVersion == 2) and ((.layers | type) == "array")' >/dev/null
~~~

**Expected:** Both `AMD64_DIGEST` and `ARM64_DIGEST` are valid and **distinct** for Alpine's per-platform manifests. Checking `.layers` confirms the reference points to an image manifest rather than a root index; looking at a SHA-256 string alone does not reveal what object it points to.

**Example limitation:** The function above picks one manifest per `arch` within `linux`. If an organization has multiple variants for the same arch, add variant matching and a strict uniqueness policy; do not change the function to `head -1` just to make a job PASS.

## 7. Lab B — Generating Separate SPDX SBOMs for AMD64 and ARM64

**Objective:** On a single learner workstation, scan two different artifacts independent of the workstation's CPU architecture. **Syft** must be installed per official instructions with registry access. `--from registry` forces the tool to pull from the registry instead of silently using a same-named image in the local Docker daemon.

~~~bash
# Continue in the same Bash session from Lab A:
syft version

syft --from registry "$AMD64_REF" \
  -o "spdx-json@2.3=sbom-linux-amd64.spdx.json"

syft --from registry "$ARM64_REF" \
  -o "spdx-json@2.3=sbom-linux-arm64.spdx.json"

# Verify both SBOMs are SPDX 2.3 and contain a packages array.
jq -e '
  .spdxVersion == "SPDX-2.3"
  and (.packages | type) == "array"
' sbom-linux-amd64.spdx.json >/dev/null

jq -e '
  .spdxVersion == "SPDX-2.3"
  and (.packages | type) == "array"
' sbom-linux-arm64.spdx.json >/dev/null

printf 'amd64 package count: '
jq '.packages | length' sbom-linux-amd64.spdx.json
printf 'arm64 package count: '
jq '.packages | length' sbom-linux-arm64.spdx.json
~~~

**Expected result:** Two structurally valid SPDX JSON files generated directly from **two manifest digests**. Package counts may match or differ; **do not** use count differences to prove platform identity. The relationship between `AMD64_REF`, `ARM64_REF`, and the files must be preserved in provenance/mapping with a verification policy.

**CycloneDX option:** To generate CycloneDX instead of SPDX, use `-o "cyclonedx-json=sbom-linux-amd64.cdx.json"`. Replace the structural check with `jq -e '.bomFormat == "CycloneDX" and (.components | type) == "array"' ...`. A different filename or format **does not** change the subject-pinning principle.

### Step 2. Create a Mapping Record with Each SBOM's Hash

In the lab, a manifest can be saved alongside a JSON mapping file:

~~~bash
AMD64_SBOM_SHA="$(sha256sum sbom-linux-amd64.spdx.json | awk '{print $1}')"
ARM64_SBOM_SHA="$(sha256sum sbom-linux-arm64.spdx.json | awk '{print $1}')"

jq -n \
  --arg repository "$REPO" \
  --arg index "$INDEX_DIGEST" \
  --arg amd64 "$AMD64_DIGEST" \
  --arg arm64 "$ARM64_DIGEST" \
  --arg amd64sbom "$AMD64_SBOM_SHA" \
  --arg arm64sbom "$ARM64_SBOM_SHA" \
  '{
    repository: $repository,
    indexDigest: $index,
    platforms: {
      "linux/amd64": {
        manifestDigest: $amd64,
        sbomFile: "sbom-linux-amd64.spdx.json",
        sbomSha256: $amd64sbom,
        format: "SPDX-2.3"
      },
      "linux/arm64": {
        manifestDigest: $arm64,
        sbomFile: "sbom-linux-arm64.spdx.json",
        sbomSha256: $arm64sbom,
        format: "SPDX-2.3"
      }
    }
  }' > sbom-map.json

jq . sbom-map.json
~~~

**Explanation:** `sbom-map.json` is for lab auditing: it records root index identity, leaf digests, and file hashes. However, anyone who can edit `sbom-map.json` can write false claims. In a release pipeline, store mappings under access control and/or attach **signed attestations** to the image digest; do not treat a mapping file alone as cryptographic proof.

### Step 3. Verify the Mapping Against the Index

~~~bash
test "$(jq -r '.indexDigest' sbom-map.json)" = "$INDEX_DIGEST"
test "$(jq -r '.platforms["linux/amd64"].manifestDigest' sbom-map.json)" \
  = "$AMD64_DIGEST"
test "$(jq -r '.platforms["linux/arm64"].manifestDigest' sbom-map.json)" \
  = "$ARM64_DIGEST"

test "$(jq -r '.platforms["linux/amd64"].sbomSha256' sbom-map.json)" \
  = "$(sha256sum sbom-linux-amd64.spdx.json | awk '{print $1}')"
test "$(jq -r '.platforms["linux/arm64"].sbomSha256' sbom-map.json)" \
  = "$(sha256sum sbom-linux-arm64.spdx.json | awk '{print $1}')"

echo "PASS: index, manifest mapping va SBOM file hashes khop"
~~~

**Expected:** Prints `PASS`. This is a **consistency check of the lab record**: `pick_manifest` read the index from the root digest and the SBOMs were generated from the corresponding leaf references. Proving the true origin of an SBOM requires the attestation/signature mechanisms covered next.

## 8. Lab C — Deliberately Misbinding AMD64 to ARM64 and Observing CI Rejection

To demonstrate that the verification gate works, create an *intentionally invalid* mapping from lab data only (without modifying images or uploading):

~~~bash
jq --arg bad "$AMD64_DIGEST" \
  '.platforms["linux/arm64"].manifestDigest = $bad' \
  sbom-map.json > sbom-map-invalid.json

if test "$(jq -r '.platforms["linux/arm64"].manifestDigest' \
    sbom-map-invalid.json)" = "$ARM64_DIGEST"; then
  echo "UNEXPECTED_PASS" >&2
  exit 1
else
  echo "REJECTED_AS_EXPECTED: ARM64 bi gan digest AMD64"
fi
~~~

**Expected:** `REJECTED_AS_EXPECTED`; the subject value in the ARM64 mapping does not match the descriptor verified in the index. This is an easy bug to hit if a build script reuses a `DIGEST` variable or copies the wrong SBOM across parallel jobs.

A production validator should compare **the re-fetched index content by root digest** directly against each subject signed inside the attestation, rather than only comparing against shell variables or a mapping file that could be altered together.

## 9. Attaching SBOMs in a Registry: Subject, Referrers, and Attestation

So third parties can locate an SBOM after an image is pushed, the SBOM can be stored as an **OCI artifact** linked to the image via *subject*, queried via **OCI referrers**, or created as an **in-toto/Sigstore attestation** carrying a signed subject digest. Exact usage depends on tool and registry versions.

### 9.1. A Conceptual Attestation Statement

*Illustrative* structure of an in-toto Statement, **not** a file to pass directly to every CLI command:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/api",
      "digest": {
        "sha256": "<64-HEX-CHARACTERS-OF-AMD64-MANIFEST>"
      }
    }
  ],
  "predicateType": "https://spdx.dev/Document",
  "predicate": {
    "note": "Illustrative placeholder for a validated SPDX document"
  }
}
~~~

In real systems, `subject.digest.sha256` must be the **64 hex characters of the leaf manifest digest**, without the `sha256:` prefix inside the hash value. `predicate` must carry an SBOM document matching the chosen schema; the block above is intentionally abbreviated and **does not** substitute for SPDX data.

The governance workflow is typically:

1. Obtain `repo@sha256:LEAF` from the pinned index.
2. Scan that exact leaf using a tool with recorded version/config; produce SPDX/CycloneDX.
3. Create an artifact or attestation with **subject=LEAF** and the platform from the original descriptor. Sign with an approved CI identity, e.g., Sigstore/cosign per organizational policy.
4. Store the artifact/attestation alongside the image via OCI referrers or an equivalent backend. Ensure the registry supports querying/retaining artifacts and enforce read/retention permissions.
5. During verification, extract the subject from the verified attestation, verify signature, certificate/issuer, and identity per policy; match the subject against the leaf digest in the index, validate SBOM content, and check coverage policy.

**Distinction to remember:** Attaching an SBOM to the **index digest** may mean "a multi-platform aggregate"; attaching to a **leaf manifest** means "an inventory of one specific platform image". If an index-level SBOM is accepted, it must clearly list covered leaf platforms and digests, with evidence that every runnable leaf was processed.

### 9.2. What Is an `unknown/unknown` Descriptor Usually?

BuildKit can store attestations as additional manifest descriptors in the root index, setting platform `unknown/unknown` and annotations such as:

~~~json
{
  "platform": {"os": "unknown", "architecture": "unknown"},
  "annotations": {
    "vnd.docker.reference.type": "attestation-manifest",
    "vnd.docker.reference.digest": "sha256:<LEAF-MANIFEST-DIGEST>"
  }
}
~~~

The `vnd.docker.reference.digest` annotation links the attestation to the referenced leaf manifest. This is the storage structure of a particular BuildKit exporter, not a rule that **every** artifact carries the same annotation. Therefore, you need both a parser tailored to the artifact type in use and a rule that never treats `unknown/unknown` as a "runnable architecture".

### 9.3. How Does Signature Verification Fit In?

If using cosign/OCI referrers, verification must at minimum answer:

- Is the signature or attestation intact, with a certificate or key matching an **authorized CI identity**?
- Is the image subject digest inside the signed portion a **leaf digest** or an index digest? Does that match per-platform policy?
- Are the predicate type, SBOM schema, and generator on the allowlist?
- Are there attestations for **all** runnable manifests in the pinned index?
- When the registry moves a tag, can the system still retrieve and verify by the old digest?

Do not build a verification gate solely on `cosign verify-attestation --type ...` checking only exit code without verifying **signer identity and subject**; output/flag semantics can vary by cosign version. Enforcing both conditions is the policy's responsibility.

## 10. Correlating SBOMs with Kubernetes Workloads

When deploying a root index digest, the runtime selects a manifest based on the node's OS and architecture. If an image runs across two different architectures, teams need to retrieve the SBOM matching **the architecture actually selected**.

### Inspecting Deployment Requirements and Node Architectures

~~~bash
# Observe node architectures; requires appropriate cluster read permissions.
kubectl get nodes -L kubernetes.io/arch

# Observe pod/node/image/imageID in the inspected namespace.
kubectl get pods -n production -o json |
  jq -r '
    .items[] as $pod
    | ($pod.status.containerStatuses // [])[]
    | [
        $pod.metadata.name,
        ($pod.spec.nodeName // "-"),
        .name,
        .image,
        (.imageID // "-")
      ] | @tsv
  '
~~~

**How to read:** `.image` typically reflects the workload's image reference; `.imageID` reflects the identifier reported by the runtime. The format and whether the runtime reports the **index digest or leaf manifest digest** can differ across container runtimes/versions. **Do not** blindly slice `imageID` and assume it is always the leaf manifest. Reconcile against the registry index, node platform, and supported runtime evidence.

To prevent tag mutation during deployment, use an approved digest reference:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          # Structural example; replace with actual root index digest.
          image: registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
~~~

Kubernetes does not interpret `<INDEX_DIGEST>` placeholders; production manifests must use a valid 64-hex digest. Pinning the index lets ARM64 and AMD64 nodes pull their matching leaf from the same release. Admission policies can require image digests, valid attestations, and SBOM coverage for allowed platforms, but query mechanisms must fit the actual registry and runtime.

### Audit Correlation Matrix

| Evidence Source | What to Collect | PASS Condition |
| --- | --- | --- |
| Deployment/Pod spec | Repository + pinned root digest | Root digest belongs to an approved release |
| Registry | Index JSON queried by root digest | Valid descriptor exists for the running OS/arch/variant |
| Node/runtime | Node architecture, imageID, and runtime metadata if available | Leaf manifest used by the node is identified or verified |
| SBOM store/referrer | SBOM and attestation matching the leaf digest | Subject/format/signer valid; hash and package list readable |
| Policy/CVE scan | Scan results from the SBOM or image of that exact leaf | Results from another platform are never used to claim coverage |

## 11. Integrating into CI/CD: A Complete Verification Gate

A multi-architecture release pipeline can be structured as follows:

~~~mermaid
flowchart TD
    R["Reviewed commit & Dockerfile"] --> B["Buildx --platform<br/>--push"]
    B --> L["Resolve root index digest"]
    L --> P["List runnable manifests<br/>exclude attestation descriptors"]
    P --> W["Generate SBOM per leaf digest"]
    W --> A["Attach/sign leaf subject<br/>or index coverage policy"]
    A --> V{"Verify: digest, platform,<br/>schema, signer, coverage?"}
    V -->|FAIL| STOP["Block promotion/deploy"]
    V -->|PASS| PROMOTE["Promote same digest<br/>do not rebuild by tag"]
    PROMOTE --> K["Kubernetes policy & runtime check"]
~~~

### Fail-Closed Conditions

| Condition | Decision |
| --- | --- |
| Unable to read index/manifest by digest, registry timeout | **FAIL**; never treat missing data as "no vulnerabilities" |
| Index contains a required platform without an SBOM for that leaf | **FAIL** |
| AMD64 SBOM used for ARM64 | **FAIL** even if package counts match |
| Digest in signed subject differs from manifest digest in index | **FAIL** |
| Corrupted SBOM JSON, invalid schema, missing required component info per policy | **FAIL** or require expert review |
| Attestation signer not in trust policy, invalid/expired signature verification | **FAIL** |
| `unknown/unknown` attestation descriptor present | Do not require a separate runtime-image SBOM for it; classify and verify attestation data per policy |
| Tag moved but pinned root digest remains retrievable | Continue evaluating **by pinned digest**; do not switch subject automatically |
| SBOM matches digest but lacks packages due to scanner limits | Add quality rules and verification tools; matching digest **alone** is not enough for coverage |

### Example Index Validation Script (Logic Skeleton)

Suppose the pipeline has produced `index.json` and `sbom-map.json` as in the lab; the first gate verifies every required platform has a mapping matching its descriptor:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Run in the lab directory after Lab A/B; root and registry variables
# must come from pinned build results in release CI.
for arch in amd64 arm64; do
  leaf="$(jq -er --arg arch "$arch" '
    [
      .manifests[]
      | select(
          (.platform.os // "") == "linux"
          and (.platform.architecture // "") == $arch
          and (.annotations["vnd.docker.reference.type"] // "") != "attestation-manifest"
        )
      | .digest
    ]
    | if length == 1 then .[0]
      else error("missing/ambiguous platform")
      end
  ' index.json)"
  mapped="$(jq -er --arg key "linux/$arch" \
    '.platforms[$key].manifestDigest' sbom-map.json)"

  test "$mapped" = "$leaf" || {
    echo "FAIL: mismatched $arch manifest digest" >&2
    exit 1
  }
done
echo "PASS: leaf digest maps to required platforms"
~~~

**Script limitations:** It compares the mapping against the index at runtime; it does not yet verify attestation signatures/subjects, does not prove the actual SPDX report was scanned from the corresponding digest, does not check platforms beyond `amd64 arm64`, and does not validate Kubernetes runtime state. A production pipeline must add those gates. If policy requires "every runnable platform", iterate over **the set of runnable descriptors in the index** instead of hardcoding two architectures.

### Assets and Data to Retain for Traceability

Keep a machine-readable record containing repository, root digest, list of leaf digests + `os/arch/variant`, SBOM URI/hash/schema, scanner tool/version/config, build source, attestation identity/verification result, timestamp, policy decision, and the deployed digest itself. These fields must come from controlled, tamper-resistant sources; never embed registry credentials or build secrets in SBOMs or logs.

## 12. Operations: When an SBOM Is Missing or Digests Diverge

**Scenario 1 — SBOM generated by scan is not found in the registry.** Check whether the artifact was published, whether the registry supports the OCI referrers/attestation layout in use, whether the query tool targets the right repository and subject digest, and check read permissions/retention/GC. Never attach an old SBOM file to a new digest to "fill the gap".

**Scenario 2 — CI has an AMD64 SBOM, while an ARM64 node is running.** Look up the deployed root index, select the ARM64 leaf, rescan that exact leaf or locate its attestation; if missing, block promotion per policy. Do not use AMD64 package data to resolve ARM64 CVEs.

**Scenario 3 — A tag was overwritten.** Compare scan timestamps with the tag→digest mapping in the registry and check which root the rollout uses. If a new digest appeared, require new SBOMs/attestations and re-evaluate all required platforms. The old SBOM still belongs to the **old digest** and does not shift with the tag.

**Scenario 4 — Index has 4 descriptors but only 2 are runnable.** Inspect `platform`, media type, and annotations. If the other 2 descriptors are `unknown/unknown` attestations, runtime coverage may be 2/2 runnable manifests; still verify the attestations as security data rather than ignoring them completely.

**Scenario 5 — Scan succeeds, but the SBOM contains zero packages.** A minimal/distroless rootfs may have very few or no packages recognized by the tool; or the scanner may have failed, excluded paths, lacked permissions, or hit an unsupported format. Inspect logs and config, compare OS/language sources and organizational coverage criteria; never treat an empty array as proof of zero components.

### Release Checklist

| Item | PASS When |
| --- | --- |
| Root identity | `repository@sha256:INDEX` or exact single manifest pinned from registry |
| Runnable manifests | Every allowed OS/arch/variant has a concrete, unambiguous descriptor |
| Attestation descriptors | Properly distinguished from runtime platforms |
| SBOM generation | Every required leaf scanned by digest; tool, version, and config recorded |
| Format/schema | Valid SPDX/CycloneDX with all policy-required fields |
| Subject | Digest recorded/signed in evidence matches the scanned leaf digest |
| Trust | Producer signature/identity, registry, and artifact storage pass policy |
| Completeness | 100% of runnable leaves in release scope have valid SBOMs |
| CVE/license | Check results apply to the matching leaf's SBOM |
| Deployment | Workload root digest matches approved digest; node platforms verified |
| Rebuild/retag | Digest changed → re-issue/re-verify SBOM; never reuse SBOM by tag name |

## 13. Case Studies and Self-Assessment

**Question 1.** A Docker image index has `linux/amd64` = `sha256:A`, `linux/arm64` = `sha256:B`, and an `unknown/unknown` attestation. The team has one SPDX SBOM scanned from `sha256:A` and attaches it to the index. Is multi-architecture coverage satisfied?

**Question 2.** A build pipeline runs `docker buildx build --platform linux/amd64,linux/arm64 --push -t repo/app:1.0 .`. A security engineer runs `docker image inspect repo/app:1.0 --format '{{.Id}}'` and binds the SBOM to the returned hash. Is this guaranteed to be the index or manifest digest in the registry?

**Question 3.** Two platforms have the same package count and similar-looking versions. Can we keep only one SBOM?

**Question 4.** Why is an SBOM whose `name` field is `repo/app:1.0` insufficient for a third party to trust that it belongs to the running image?

**Question 5.** A Kubernetes Pod on a `linux/arm64` node reports an `imageID` different from the root index digest. Is this definitely a security failure?

**Question 6.** A signed attestation has a subject digest matching the leaf manifest and a valid signature. Does that prove the SBOM lists every binary/package in the image?

### Suggested Answers

1. **No.** The SBOM describes only AMD64, leaving ARM64 without evidence; the `unknown/unknown` attestation is not a runtime platform.
2. **No.** `.Id` is typically the local image config digest and cannot be assumed to equal the registry index or leaf manifest digest.
3. **Cannot be concluded.** Matching counts do not prove identical files/packages; both manifests must be verified, or an aggregate SBOM must explicitly prove coverage.
4. Tags are mutable and self-reported filenames/fields can be spoofed; an immutable subject digest and verified integrity/authenticity mechanisms are required.
5. **Not necessarily.** The runtime may report a leaf digest or config ID in its own format; reconcile against the actual registry index, platform, and runtime.
6. **No.** A signature guarantees the statement comes from a verified source, whereas completeness depends on scan methodology, data sources, and tool quality.

## 14. References

- [OCI Image Specification — Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): descriptors, manifest list, platform properties.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): distributing and querying images/artifacts by digest.
- [OCI Image Specification — Image Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md): config and layers in a leaf manifest.
- [Docker Docs — buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): `--raw`, inspecting index/manifest and per-platform descriptors.
- [Docker Docs — Image attestation storage](https://docs.docker.com/build/metadata/attestations/attestation-storage/): how BuildKit stores attestations in the index, `unknown/unknown` descriptors, and reference annotations.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations and storage on push.
- [Anchore Syft — Supported Scan Targets](https://oss.anchore.com/docs/guides/sbom/scan-targets/): `--from registry`, selecting image sources and platforms.
- [Anchore Syft — Output Formats](https://oss.anchore.com/docs/guides/sbom/formats/): SPDX JSON, CycloneDX JSON, format versions.
- [Sigstore cosign](https://docs.sigstore.dev/cosign/): signing, attestations, and verifying publisher identity.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, image digests, and pull behavior.

**Key Takeaway:** A well-formatted SBOM only becomes usable evidence when it can accurately answer **"Which repo, which root index, which leaf manifest digest, which platform, who generated it, and how is it verified?"**. For multi-architecture images, pin the root digest, enumerate runnable leaf manifests, generate or collect SBOMs per platform, attach verifiable subjects/attestations, and reconcile against the artifacts actually deployed in Kubernetes.
