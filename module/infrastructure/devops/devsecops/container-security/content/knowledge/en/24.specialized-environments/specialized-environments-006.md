# Air-Gapped Environments and Transferring Images with Verifiable Evidence

## 1. Opening Scenario: The Image Reached the Isolated Zone, But Is It Trustworthy?

An organization deploys an application to a Kubernetes cluster inside an internal network with no direct Internet path. The dev team builds the image in a connected CI zone, produces `service.tar`, and transfers it across authorized removable media. The ops team runs `docker load`, retags it, and pushes it to the internal registry. The Pod starts cleanly, yet the auditors ask:

1. Do the received file's bytes **match the exact bytes** approved upstream?
2. Does the imported image still retain the **exact OCI manifest digest**, platforms, and layers, or was it converted/recompressed?
3. Who built the image, from which commit, under which policy and identity?
4. Are the SBOM, CVE report, signatures, provenance, and check results **bound to the exact digest** running?
5. Where does the signature verifier inside the isolated zone obtain **trust roots**, certificates, transparency log data, and trusted time?
6. If a flawed image or compromised signing key is discovered, can you revoke, quarantine, roll back, and produce forensic evidence?

If you only check that the tar file shares the same SHA-256 as when exported, you merely know **integrity in transit** relative to an already-trusted checksum; you have not proved an authorized party built the image, vulnerabilities were addressed, or the image digest in the target registry stayed unchanged. That is the essence of **air-gapped artifact transfer** security.

This lesson belongs to the **Specialized Environments** chapter of module **DEVSECOPS_CONTAINER_SECURITY**: building end-to-end container security across build, distribution, and workload runtime — spanning image design, CVE scanning, SBOMs, registries, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson's sole focus is **transporting container images across an air-gap boundary together with offline-verifiable evidence**.

> **Practical Principle:** "Offline" describes network connectivity state; "verified" is a conclusion derived from checked policies and evidence. A system without Internet can still import malicious images, misconfigured registries, fake SBOMs, or valid signatures created by the wrong signer.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Distinguish true air-gapped networks, unidirectional exchange channels, and egress-restricted networks; identify each model's trust boundaries.
2. Describe the image flow from build/scan/sign through export, sealing, transfer, quarantine, verification, import, deployment, and auditing.
3. Distinguish the SHA-256 of a **transfer file**, **OCI manifest** digest, **OCI index/manifest list** digest, layer/config digests, and mutable tags.
4. Recognize Docker archives, OCI archives/layouts, registry mirrors, and multi-architecture transfer limitations.
5. Build a transfer manifest listing artifacts, digests/sizes, platforms, subject links, producer, policy version, and custody records.
6. Distinguish SPDX/CycloneDX SBOMs, vulnerability findings, VEX, SLSA/in-toto provenance, signatures, Sigstore bundles, and trust roots.
7. Understand offline verification with pre-distributed public keys; recognize the challenges of keyless OIDC/Fulcio/Rekor, log proofs, and time.
8. Design an isolated intake process checking evidence before import/promotion, internal registry management, Kubernetes pulls, and admission.
9. Plan updates for trust roots, CVE databases, base images, and tools over controlled channels without breaching the air-gap boundary.
10. Execute safe labs using the Python standard library and synthetic data; classify PASS/FAIL/NOT_EXECUTED, handle incidents, and execute rollbacks.

## 2. What Is an Air Gap, and What Is Not?

### 2.1. Three Models Frequently Conflated

| Model | Characteristics | What must be explicitly documented |
|---|---|---|
| **Physical / strict air gap** | No direct network link between isolated and external zones; data moves via governed channels | Media custody, single entry point, personnel controls, physical security |
| **Unidirectional exchange / data diode** | Channel engineered to transmit in one direction only | Verify real capabilities, out-of-band metadata/ACKs, protocol design; never equate diode = safe data |
| **Disconnected / restricted egress** | No regular Internet or connects only via proxy/allowlist | Firewalls, DNS/proxies, exceptions, and monitoring; never call it an absolute air gap |

Many projects use "air-gapped" for a cluster lacking Internet yet still wired to corporate networks, bastions, USB update stations, or mirror services. **Accurately document every data path that exists**, including support/backup/time/PKI channels.

### 2.2. Four Responsibility Zones

~~~mermaid
flowchart LR
  DEV["Connected dev/CI zone"] --> GATE["Export gate: build/scan/sign + approval"]
  GATE --> MEDIA["Controlled transfer channel: media/diode"]
  MEDIA --> QUAR["Quarantine intake & offline verification zone"]
  QUAR --> REG["Internal registry: promote immutable digest"]
  REG --> K8S["Air-gapped Kubernetes nodes / admission"]
  EVID["Evidence + trust roots + approved policy"] --> QUAR
  AUDIT["Chain-of-custody / security audit"] --> GATE
  AUDIT --> QUAR
~~~

The diagram depicts logical flow; it does not imply every zone automatically has complete firewalls, malware scanning, or policy enforcement. Each boundary crossing is a **trust boundary** requiring an owner and checks.

### 2.3. Assets to Protect

- Trustworthiness of OCI image bytes, indexes, configs, layers, and referenced artifacts.
- Signing keys, certificates, trust roots, verification policies, and builder identities.
- Internal registries, registry credentials, push/promote/pull permissions, and TLS.
- SBOMs, provenance, vulnerability database snapshots, and scan results.
- Transfer media, intake queues, and staging/verification station filesystems.
- Kubernetes workload identities, admission policies, node caches, and runtime state.
- Audit/chain-of-custody evidence, rollback history, and revocation notices.

### 2.4. Adversaries and Operational Errors

| Attack path / error | Consequence | Related controls |
|---|---|---|
| Compromised CI/builder | Malicious image built/signed by compromised pipeline | Provenance, builder isolation, review, trust revocation |
| File altered in transit | Wrong payload/checksum/report | Signed manifests, trusted digests, custody |
| Infected entry point | Isolated zone infected via media/tools | Quarantine, media scanning, immutable evidence |
| Target registry tag mutated | Workloads run unapproved bytes | Pin digests, registry authorization, admission |
| Scan uses stale DB | Misses newly disclosed CVEs | DB age/SLA/limits, signed refreshes |
| SBOM from wrong image | Bad decisions about dependencies | Bind SBOM subject digest and verify provenance |
| Online-only keyless verification | Fails to verify inside isolated zone | Bundles, roots/identity policies, offline tests |
| Multiarch drops a platform | ARM/AMD pods fail to pull/run | Index + per-platform manifests, `--all` where applicable |
| Copy conversion alters digest | Signature/provenance subject mismatches | Pre/post import digest mapping, re-evaluation |
| Overly broad operator push rights | Unapproved images get promoted | Registry RBAC, two-person approval |

## 3. Trust Model: Copies, Authors, and Deployment Authorization

### 3.1. Three Distinct Claims

1. **Integrity:** current bytes match a specified digest/reference; SHA-256 is meaningful only when the **expected hash** comes from a trusted source.
2. **Authenticity/provenance:** the artifact or statements were signed by a policy-trusted principal/builder with evidence binding to the required source and workflow.
3. **Authorization/compliance:** the organization **permits** deploying this artifact in this namespace/environment based on digest, signer/identity, SBOM/CVE/VEX, expiration, policies, and approvals.

A **mathematically valid** signature under an arbitrary public key does not prove that key is authorized to sign production images. An artifact having an SBOM does not prove every dependency is safe. A checksum pasted beside a tampered file creates zero trustworthiness.

### 3.2. Recommended Chain of Trust

~~~text
Approved source commit / protected build workflow
   -> reproducible or controlled build, immutable image reference
   -> signed provenance + SBOM + scan/VEX evidence
   -> trusted subject digest and release policy decision
   -> signed transfer inventory + artifact checksums
   -> controlled physical/logical custody and quarantine
   -> offline verification with pre-distributed trust roots
   -> internal registry digest and cross-reference to source digest
   -> Kubernetes admission and runtime verification
~~~

Each boundary should yield an **auditable decision record**, not merely a self-written `PASS.txt` file.

### 3.3. Never Carry Private Signing Keys Across the Air Gap Routinely

If only verification is needed, the target zone normally uses **public trust material**; private signing keys remain in HSM/KMS/CI signing services governed per the threat model. If the isolated zone must sign internal releases itself, use a **dedicated key and separate authority** for promotion decisions rather than casually reusing external builder keys.

## 4. An OCI Image Is Not a Single Tar File

### 4.1. Components

An OCI image is typically identified by:

- **OCI image manifest**: references config blob and layer blobs, plus digest/size/media type.
- **OCI image config**: entrypoint, environment, history, rootfs diffIDs, and metadata.
- **Layer blobs**: compressed or media-type-formatted filesystem contents.
- **OCI image index**: list of manifests (commonly used for multiple architectures/platforms).
- **OCI artifacts/referrers**: SBOMs, signatures, attestations, or artifact manifests depending on registry/tool support.

An image tagged `service:v2` may point to an **index** (amd64+arm64) rather than a single manifest. Tags can move; content digests are computed over exact descriptor bytes, not tag names.

### 4.2. Four Common Hash Types

| Value | Hash of what? | Used to verify what? |
|---|---|---|
| `SHA256(bundle.tar)` | Entire transfer file including tar headers, file ordering, metadata, blobs | Integrity of **the exact file** during handover |
| `sha256:<manifest-digest>` | Raw manifest JSON bytes served by registry/OCI | Exact referenced manifest bytes |
| `sha256:<index-digest>` | OCI index/manifest list bytes | Exact set of manifests/platform descriptors |
| `sha256:<config/layer-digest>` | Config/layer blob bytes | Integrity of specific blobs |

**Never substitute a tar hash for an OCI digest.** Merely changing tar file ordering or metadata alters the tar hash while the OCI graph stays intact. Conversely, converting blob media types or recompressing can alter the OCI digest even if the application filesystem is equivalent.

### 4.3. Tags Are Convenience Labels, Not Immutable Subjects

~~~text
registry.source.example/team/api:2.4.1
registry.source.example/team/api@sha256:<INDEX_DIGEST>
registry.internal.example/team/api@sha256:<DESTINATION_DIGEST>
~~~

All three lines are **illustrative placeholders**, not deployable image references. Source and destination digests **must be measured and compared after import**, never assumed equal. Identical tag `2.4.1` across two registries does not prove identical images.

### 4.4. Multi-Platform Artifacts Must Travel Together

If a source tag points to an OCI index, transfer **both the index and matching manifests/layers** for your node pools (e.g., `linux/amd64` and `linux/arm64`). A copy tool defaulting to the export machine's platform can drop the other platforms. Confirm `--all` or equivalent mode **per tool version**, then verify digests/platform descriptors in the destination OCI index.

## 5. Transfer Formats: Docker Archive, OCI Layout, and Registry Mirror

| Format / transfer path | Advantages | Critical limitations |
|---|---|---|
| `docker save`/`docker load` archive | Familiar when using Docker daemon | Multi-platform semantics, digests, OCI referrers, and metadata vary by tool/version |
| Directory OCI layout | Follows OCI Image Layout (`oci-layout`, `index.json`, `blobs/`) | Must package and verify descriptors/refs cleanly; tar metadata differs from digest |
| `oci-archive` transport | Wraps OCI layout in a tar for media transport | Tool/version support required; never assume all signature artifacts tag along |
| Registry-to-registry mirroring | Suitable when authorized internal link exists | Inapplicable to pure physical air gap without approved channel; auth/TLS |
| Artifact repository/bundle + evidence | Supports image + SBOM/signatures/provenance/policy snapshot | Requires explicit subject binding, transfer manifests, trust, and import rules |

### 5.1. Common Tools

- `skopeo`: copies/inspects images across transports/registries, with multi-platform options.
- `oras`: manages OCI artifacts, referrers, and artifact manifests depending on version.
- `crane`: manipulates registry/image manifests in the go-containerregistry ecosystem.
- `docker`/`podman`: save/load, tag/push depending on runtime/format.
- `cosign`: signs/verifies images, blobs, and attestations per Sigstore formats/versions.
- `syft`: generates SBOMs; `grype` or other scanners: check CVEs against DB snapshots.

**Never assume** all tools share identical support for referrers, keyless bundles, archive formats, or digest preservation. Pin versions, document flags, and run transfer rehearsals against your exact registry and node platforms.

### 5.2. Copying a Container Image Does Not Include Evidence

`docker save` or `skopeo copy` on an image reference may omit signatures, SBOMs, provenance, vulnerability reports, transparency-log bundles, approvals, and independent OCI referrers. **Inventory and package those evidence items as distinct artifacts**; thoroughly test referrer discovery/copy behavior on both source and destination registries.

### 5.3. OCI 1.1 Referrers and Registry Support

The OCI Distribution Spec supports discovery/referrers in compliant versions. Some signing tools/registries still use **legacy tag conventions** or custom fallbacks. Therefore, never assume "copying the image brings OCI signatures automatically"; verify the list of signatures/attestations before and after using the same approved tooling/format.

## 6. Architecture for Verifiable Batch Transfer

### 6.1. Stages

~~~mermaid
flowchart TD
  SRC["Source/build area"] --> PIN["Resolve immutable OCI subject digests"]
  PIN --> GEN["Generate SBOM, provenance, scans, approvals"]
  GEN --> SIGN["Sign image/evidence and produce verification bundles"]
  SIGN --> PACK["Export OCI image graph + separate evidence"]
  PACK --> MAN["Create/sign transfer inventory, hashes and custody form"]
  MAN --> TRANS["Controlled transport / handover"]
  TRANS --> QUAR["Quarantine: anti-malware and size/format checks"]
  QUAR --> HASH["Compare tar hashes and file inventory"]
  HASH --> TRUST["Offline crypto/trust/policy verification"]
  TRUST --> IMP["Import to staging internal registry"]
  IMP --> RECHECK["Reinspect destination digests/platforms/referrers"]
  RECHECK --> PROM["Approved immutable promotion"]
  PROM --> ADM["Kubernetes admission + runtime evidence"]
  QUAR -->|"Mismatch"| REJECT["Reject, quarantine, preserve evidence"]
  HASH -->|"Mismatch"| REJECT
  TRUST -->|"Fail"| REJECT
  RECHECK -->|"Unexpected drift"| REJECT
~~~

### 6.2. The Journey Cannot Skip the "Destination"

Source export PASSING does not prove the destination internal registry preserves the exact index/artifact graph after import. Verify the real **destination reference**, any digest mapping (if converted), policy decisions, and the final image reference used in Kubernetes.

### 6.3. Two Distinct Approvals

1. **Source release approval:** artifact originated from an approved pipeline/builder and source code.
2. **Import/promotion approval:** the air-gapped zone verified the handover items, trust policy, freshness, compatibility, and target environment risk.

If a new internal registry signature is used to "prove" the original image is trusted while discarding source/import decision evidence, the chain of trust breaks.

## 7. Scoping and Packaging the "Transfer Kit"

### 7.1. What Should a Transfer Kit Contain?

| Group | Files / objects | Why needed |
|---|---|---|
| Container image | OCI image archive/layout + all required blobs/platforms | Workload can run |
| OCI references | Manifest/index descriptors, digests, and platform list | Verify exact image contents |
| SBOM | SPDX JSON/CycloneDX JSON and subject relation | Dependency inventory |
| Provenance | in-toto/SLSA statement or equivalent | Builder, source, workflow, materials |
| Signatures | Image/attestation/transfer inventory signatures and certs/bundles if applicable | Authenticate source and check integrity |
| Vulnerability | Scan report, scanner version, DB snapshot ID/age, exceptions/VEX | Point-in-time policy evaluation |
| Trust/policy | Offline-verifier public keys/cert chains, policy version, trusted issuers/identities | Verify without Internet dependency |
| Import instructions | Tool versions, transports, registry mapping, referrer handling, node platforms | Repeatable import |
| Custody | Media ID, seal, sender/receiver, timestamps, hashes, incident evidence | Per-hop accountability |
| Approval | Release/change IDs, approver, expiry, namespace/environment allowlist | Authorized deployment decision |

### 7.2. Never Include Private Secrets in the Kit

Never bundle registry credentials, KMS private keys, token-bearing kubeconfigs, production API tokens, SSH keys, or Kubernetes Secret contents in the kit. If key material is needed for offline verification, transfer **only public keys/trust anchors** via controlled channels. Deployment secrets should be provisioned at the destination through mechanisms matching its trust domain.

### 7.3. Inventory Integrity and Signatures

The inventory should be signed by a pre-trusted principal. Hashing a file list stored **on the same media** provides no authenticity if an attacker can modify both the files and the list. Before accepting an inventory, the intake station must verify the **signature and authority** of the signer per policy.

## 8. Transfer Manifest: Binding Names, Bytes, and Signed Subjects

### 8.1. Minimum Data Contract

A **transfer manifest** must carry the batch transfer ID, file list, sizes, SHA-256 hashes, artifact types, source image reference, OCI subject digest, platform list, trust policy version, approved destination, and accountable owners. This is metadata **external** to the OCI image graph for governing physical transfer batches. It does not replace the image manifest or SBOM.

JSON example (**fixture only**; digests are illustrative strings and **not real hash values**):

~~~json
{
  "schema": "example.airgap-transfer/v1",
  "transferId": "TR-TRAINING-0007",
  "approvedEnvironment": "restricted-k8s-lab",
  "producer": "protected-ci-pipeline",
  "sourceImage": "registry.source.example/team/reader:2.4.1",
  "sourceSubject": {
    "mediaType": "application/vnd.oci.image.index.v1+json",
    "digest": "sha256:PLACEHOLDER_SOURCE_INDEX_DIGEST",
    "platforms": ["linux/amd64", "linux/arm64"]
  },
  "files": [
    {
      "name": "reader.oci.tar",
      "type": "oci-image-archive",
      "sizeBytes": 12345,
      "sha256": "PLACEHOLDER_ARCHIVE_SHA256"
    },
    {
      "name": "reader.spdx.json",
      "type": "spdx-sbom",
      "sizeBytes": 6789,
      "sha256": "PLACEHOLDER_SBOM_SHA256"
    },
    {
      "name": "reader.provenance.json",
      "type": "provenance-statement",
      "sizeBytes": 3456,
      "sha256": "PLACEHOLDER_PROVENANCE_SHA256"
    }
  ],
  "policyVersion": "airgap-import-policy-3",
  "scannerDbSnapshot": "cve-db-training-snapshot",
  "approvalTicket": "CHANGE-TRAINING-1234"
}
~~~

**Do not use this JSON for import:** sizes/hashes are synthetic, and signatures, bundles, VEX/scans, and full file inventories are omitted. Real systems require standardized canonicalization/byte-exact signing; sign the raw bytes of the manifest file using a policy-approved tool/algorithm, and never re-serialize JSON assuming the signature remains valid.

### 8.2. Artifact/Subject Binding

SBOMs, provenance, and signatures normally include fields or envelopes binding to a **subject digest**. Evidence for `sha256:A` is not automatically valid for image `sha256:B`, even when tag/source repository match. Intake must verify simultaneously:

1. Hash of each transferred file.
2. Signature and signer authority on the inventory.
3. Declared subject digest inside each evidence statement.
4. OCI source/index/platform image digests read back from the archive.
5. Actual image digest in the target registry and any post-conversion mapping.

### 8.3. Do Not Confuse Manifest IDs with Filenames

`reader.oci.tar` can be overwritten or renamed. Use `transferId` and **content digests** as identifiers, paired with protected storage, immutable audit IDs, and policy decisions. Avoid naming a file `approved.tar` and treating the word "approved" as a trust signal.

### 8.4. Missing Valid Signature → Stop

If the manifest or evidence lacks a valid signature or an allowed trust root, the outcome is `UNVERIFIED`/`REJECT` — **never** assign `PASS` merely because file hashes and signer names match. In strict air-gapped environments, exceptions must be explicit per policy and normally bar unverified artifacts from production.

## 9. At the Build Zone: Lock the Source Digest Before Exporting

### 9.1. Upstream Release Sequence

1. Identify source commit/tag, repo, builder identity, and protected workflow.
2. Build the image in a controlled pipeline; record builder/tool versions and input materials.
3. Resolve the tag to an **immutable OCI index/manifest digest**; never trust a tag alone.
4. Verify built platforms match target node architectures.
5. Scan the image and base layers per policy; generate SBOM, provenance, and statements with the exact subject digest.
6. Sign image/evidence via a trusted signing workflow and produce offline verification material when needed.
7. Approve release via Security/release owner; never equate a CI signature with final approval.
8. Export image graph + signatures/referrers + metadata into a transfer kit.
9. Hash/seal the inventory and prepare an independent transfer channel.

### 9.2. Reference Command to Inspect Image Before Export — Do Not Execute in Lesson

~~~bash
# REFERENCE COMMANDS ONLY. Requires authorized source access.
# Replace placeholders and pin the actual tool versions.
skopeo --version
skopeo inspect --raw docker://registry.source.example/team/reader:2.4.1 > source-manifest.json
sha256sum source-manifest.json

# Do not assume a SHA over a reserialized JSON matches registry descriptor.
# Compare the raw digest/manifest/index reference accepted by the registry/tool.
~~~

**Note:** raw manifest bytes from the registry are what get hashed for digest verification; if a tool reformats JSON, the digest changes. What matters is the **digest resolved by the registry/OCI descriptor** and platform manifest digests, not confidence in the filename `source-manifest.json`.

### 9.3. When Building Multi-Architecture

Check the index for exact platform tuples (`os`, `architecture`, `variant` where applicable). Additional descriptors like attestations or platform-specific metadata may exist. Before export, record the exact index digest, child digests, layer blob counts/sizes, and runtime compatibility. Never test only whether the binary runs on the export laptop.

### 9.4. Avoid "Rebuilding Inside the Air Gap" When the Task Is Artifact Transfer

Rebuilding from source at the destination may fit a different supply-chain model, yet it **creates a new artifact** whose digest can change due to timestamps, builders, base images, or dependencies. If you choose to rebuild, apply destination provenance/trust policies; never call a new digest "unchanged" without byte-level reproducibility controls.

## 10. Exporting OCI Images with Correct Platforms and Metadata

### 10.1. Reference `skopeo` Command

~~~bash
# PSEUDO-WORKFLOW for authorized export environment.
# Check the exact skopeo version, oci-archive transport and manifest preservation
# before using. SOURCE_DIGEST must be a REAL digest from a trusted resolution.
skopeo copy --all \
  docker://registry.source.example/team/reader@sha256:SOURCE_DIGEST \
  oci-archive:reader.oci.tar:reader-export

# Local transfer file integrity after export:
sha256sum reader.oci.tar
~~~

This is **reference syntax**; `SOURCE_DIGEST` is an invalid placeholder. Check actual tool behavior: multi-manifest support, media type preservation, reference naming, and whether conversion/recompression occurs. `--all` copies multi-arch when supported by the tool, **without guaranteeing** signatures/SBOMs/referrers come along.

### 10.2. A Docker Archive Is Not Automatically an OCI Archive

~~~bash
# Docker-native workflow for a DOCKER archive, not an OCI layout archive:
docker save -o reader-docker.tar registry.source.example/team/reader:2.4.1

# In a separate approved environment with Docker:
docker load -i reader-docker.tar
~~~

These commands only illustrate format differences and require a real image source. `docker load` is not a universal importer for every `oci-archive`. After `docker load`, re-inspect the image/config/platform/digest at the destination registry; never use a Docker image ID as a substitute for the OCI manifest/index digest.

### 10.3. Never Use Uncontrolled `tar xf`

Never extract an untrusted archive onto sensitive filesystems. Tar files can contain relative paths, `../` traversals, symlinks/hardlinks, or undesirable file modes. If offline inspection is needed, use an isolated staging directory and a **validator bounding file counts, sizes, and path types** before extraction, or use approved OCI-aware tooling.

### 10.4. Reject Unknown Media Types

A file ending in `.tar` proves neither that it is a Docker archive nor an OCI archive. Intake must inspect formats with a governed parser, verify media types and the OCI descriptor graph, and never run shell scripts/READMEs from the media or trust file extensions.

## 11. SBOM: Inventory for the Exact Subject at the Exact Time

### 11.1. What Is an SBOM?

A **Software Bill of Materials** describes software components observed/declared in an artifact. Common formats are **SPDX** and **CycloneDX**. Depending on scanner/format, SBOMs may include packages, versions, paths, licenses, hashes, relationships, and document metadata.

An SBOM helps scope blast radius when new CVEs emerge, yet it does **not** guarantee an image is malware-free, lacks hidden dependencies, or has zero vulnerabilities. Coverage depends on the scanner, artifact type, container layers, build pipeline, and scan timing.

### 11.2. Binding SBOMs to OCI Digests

An SBOM JSON file has its own file hash, yet trusting that it describes a specific image requires a signed **subject-binding statement** or attestation/metadata. If the image manifest digest changes after import, verify whether the SBOM still accurately describes the contents/bytes and whether policy allows mapping; never attach an SBOM via an unchecked tag.

### 11.3. SBOM Evidence to Record

~~~text
SBOM file digest + format/version:
Subject OCI index or per-platform image digest:
Generator name/version/configuration:
Generation time and scanning mode:
Component coverage and known blind spots:
Signature/attestation identity and verification result:
Relationship to build provenance and source commit:
Approval policy/checkpoint:
~~~

### 11.4. When Import Alters the Image Digest

If contents, MIME types, or recompression change, the OCI manifest digest can differ. Never edit `subject.digest` inside an already-signed SBOM/attestation: doing so breaks the signature or fabricates an ungrounded claim. Instead:

1. Preserve the exact OCI graph whenever process permits.
2. Document the source→destination digest mapping and why it changed.
3. Re-inspect image contents and accept strictly per **explicit policy**.
4. Where needed, issue a **new destination organization attestation/promotion statement** referencing the new subject digest, linking original evidence, signer, and authority.

### 11.5. Never Confuse VEX with "Zero CVEs"

**Vulnerability Exploitability eXchange (VEX)** can explain why a CVE on an identified component does not affect a specific artifact under stated conditions. Such statements require trusted producers, policies, and justifications; never blindly accept every `not_affected` VEX claim or skip scanning because VEX exists.

## 12. Vulnerability Scanning in an Air Gap: The DB Is Point-in-Time Evidence

### 12.1. The Offline Challenge

An offline scanner cannot automatically refresh advisory/CVE databases. A PASS scan holds only within the **exact database snapshot, scanner version, policy, and timestamp** used. Stale DB snapshots can miss CVEs published since the last update.

### 12.2. Two Complementary Scanning Strategies

| Zone | Focus | Limitations |
|---|---|---|
| **Connected source** | Scan release artifact with fresh DB and attestation at export | Does not cover CVEs disclosed after export date |
| **Air-gapped destination** | Re-scan using controlled-channel DB snapshot, verifying exact digest and policy | Freshness bounded by DB import cadence |

Good practice maintains both when risk/requirements permit. **Never** treat source scan results as an indefinite security pass.

### 12.3. Managing DB Snapshots

Record `dbProvider`, `dbVersion`/snapshot ID, creation time, receipt time, package digest/signature, scanner version, policy ID, and **maximum acceptable age** per risk tier. Never rely on a bare filename like `latest-db.zip`.

### 12.4. New Critical CVE Disclosed in Transit

When a critical CVE emerges between release signing and destination intake, old scan evidence remains historically valid yet **insufficient for current deployment decisions**. Intake needs freshness/hold/re-scan policies, exploitability review, and authority to reject expired DB snapshots.

### 12.5. "No Findings" Does Not Mean "No Risk"

Scanners can miss custom-compiled binaries, source-built packages, dynamic dependencies, or unrecognized components. Pair scanner coverage with SBOM context, hardening, provenance, review, and runtime monitoring.

## 13. Provenance and SLSA/in-toto: Builder Origins

### 13.1. What Does Provenance Answer?

Build provenance can record **subject digest, builder identity, source repository/commit, workflow/run ID, build parameters, materials, and build environment context** per specification. SLSA/in-toto ecosystems express statements with **subject** and **predicate**, typically wrapped in signed envelopes/attestations.

Provenance does not make a build safe on its own: a compromised pipeline can emit statements signed with authorized credentials. Trust requires **builder isolation, identity, workflow permissions, protected branches/tags, and release approvals**.

### 13.2. What Verification Must Cross-Check

| Field / concept | Question |
|---|---|
| `subject.digest` | Matches the approved OCI image digest? |
| Builder identity | On the allowed builders list? |
| Source repo/commit | Reviewed repo and commit/tag? |
| Workflow/run | Protected build workflow, build ID/trace, and trusted inputs? |
| Materials | Base images/dependencies pinned and from approved sources? |
| Timestamp/evidence | Within release/change window and verified per trust model? |
| Signer/attestation | Signature verified offline against valid chain/identity and policy? |

### 13.3. Post-Check When Switching Registries

The source provenance `subject.digest` remains a historical claim. If the destination digest differs, never alter pre-signed provenance; keep the original provenance and issue a separate **import/promotion attestation** recording the mapping, import tool/config/version, approver, and verification results.

## 14. Image Signatures: Checking Cryptography Alone Is Not Enough

### 14.1. Signatures Serve Three Functions

- Verify bytes/descriptors/statements were not altered after signing.
- Prove the signer had authority over the private key/identity **at that time and context** per trust policy.
- Enable CI/intake/admission to allow/deny based on identity, repository, builder, and provenance.

**They do not guarantee** the image lacks malicious logic or that the signer was uncompromised.

### 14.2. Trusted Public Key vs. Keyless

**Key-pair signing:** the destination already holds an approved/fingerprint-pinned public key and a policy defining which artifacts that key may sign. This is usually easier **to operate offline**, though revocation/rotation/timestamping still need management.

**Keyless Sigstore:** normally uses short-lived certificates issued via OIDC identity (Fulcio) and transparency logs (Rekor) or equivalent per version/solution. Offline verification needs a **bundle containing required proofs** and pre-distributed **trusted roots/certificates/log keys/identity policies**. Never assume `cosign verify` makes zero Internet calls across every version.

### 14.3. Never Copy the Private Key onto the USB Alongside the Image

If the image + signature + private signing key sit on the same media, anyone compromising the media can re-sign a substituted artifact. Signing keys must remain independently protected, and the receiver must trust only pre-governed **public trust roots**.

### 14.4. Authorizing the Signer

A cryptographically valid signature from a signer outside the production allowlist must be rejected. Policy must bind **repo/workflow/issuer/subject or public-key identity** to the tenant/environment. Signatures created by test keys must never be accepted just because `VALID_SIGNATURE=true`.

## 15. Sigstore/Cosign Verification Without Internet

### 15.1. Prerequisites

A **truly offline** verifier must never silently call Fulcio/Rekor/CT logs, public registries, OIDC, metadata endpoints, or Internet NTP while making trust decisions. Before transfer day, prepare:

- Exact version of `cosign`/verifier, `oras`, or tooling used.
- Public keys/root certificates/issuer policies and trusted identity constraints imported via an independent process.
- Signature payloads/envelopes, certificate chains, and **bundles** holding necessary proofs for keyless workflows.
- Possibly transparency log signed entries/inclusion proofs and integrated timestamps, or RFC 3161 trusted timestamps per policy.
- Subject OCI digest and registry/repository policy.
- Policy defining when log proofs are required vs. when key-pair signing without transparency evidence is permitted.
- Clock/timestamp validation strategy and certificate validity/revocation policy.

**Do not assume** every bundle format in every `cosign` version suffices for completely offline verification. Rehearse against your exact verifier release and organizational trust standard.

### 15.2. Verification Order

~~~text
File integrity (bundle + signature + statement hash)
  -> Parse signed envelope / detached signature
  -> Cryptographic signature verified
  -> Trusted public key or issuer root verified
  -> Identity: expected repo/workflow/subject/issuer
  -> Timestamp/cert validity/transparency evidence (if required)
  -> OCI image digest/attestation subject matches exact artifact
  -> Policy: acceptable builder/source/commit/approval/expiry
  -> Record decision, verifier version, trust-root version
~~~

Passing cryptography does not mean passing authorization. If source identity drifts or the subject mismatches, **FAIL CLOSED**.

### 15.3. Version-Dependent Command Example

~~~bash
# REFERENCE ONLY: signing tool flags/bundle formats differ across cosign releases.
# Check the exact cosign release's documentation before running.
cosign version

# For a locally stored BLOB + its offline verification bundle, one workflow
# may use 'verify-blob' with a pre-approved public key:
cosign verify-blob \
  --key /trusted/keys/release.pub \
  --bundle /quarantine/evidence/transfer-bundle.json \
  /quarantine/transfer-manifest.json
~~~

This example is **not a ready-to-run command**: paths are illustrative, no signed bundle exists here, and bundle/`--offline`/keyless identity/issuer flags vary across `cosign` versions. Test that execution **generates zero network requests** and outputs exact signer, subject, and policy/trust checks before deploying to air-gapped environments.

### 15.4. Image Signatures Differ from Blob Signatures

`cosign verify-blob` on a transfer manifest is **not** OCI image signature verification. Image signatures may be distributed as OCI artifacts/referrers or another layout; the verifier must understand the **subject OCI digest** and where to retrieve signatures/attestations from mirrors/local evidence. If an artifact is re-tagged/copied/converted, bind the exact destination image digest or maintain a signed source-to-destination mapping.

### 15.5. Policy Forbids Online Fallback

An offline verifier failing due to missing roots/bundles must **never** be "fixed" by temporarily enabling Internet or setting `insecure-skip-verify`. Hold the artifact in quarantine, supply trust evidence through an approved channel, or reject the import.

## 16. Transparency Logs, Timestamps, and Trust Freshness

### 16.1. Why Is Keyless Harder Offline?

A keyless signature may rely on:

- Authenticated OIDC identity and issuer.
- Short-lived certificate issued by a trusted CA.
- Timestamp/log evidence proving signing occurred during the validity window.
- Trust roots/log public keys and identity verification policies.

The air-gapped zone cannot assume direct queries to Rekor/Fulcio. **Bundles** can supply required proofs, yet exact requirements vary by format/tool/policy. Never accept `certificate expired now` or `certificate valid at signing time` by guesswork; check signed timestamps/integrated time and matching policy.

### 16.2. Inclusion Proofs Are Not Everything

A log entry with a signed entry timestamp and proof confirms logging facts, yet log inclusion does not guarantee the builder was trustworthy or the source commit was reviewed. Combine issuer identity, certificate chain, subject digest, provenance, and business policy.

### 16.3. Air-Gap Clocks

Clock drift affects certificate validity, timestamps, scanner DB age, approval expiry, and audit event correlation. Never trust file `mtime` on a USB drive as trusted time. Design a managed internal time source, trust update channel, and timestamp evidence policy; document skew/uncertainty where applicable.

### 16.4. Key Rotation/Revocation

If a signing key is compromised, artifacts signed by it may require:

1. Determining the compromise window/impact scope.
2. Updating signed trust policies/denylists from an independent source.
3. Revoking signing authority and monitoring artifact ingress.
4. Re-auditing promoted/running images, not only blocking new batches.
5. Transferring new public trust material across the air gap with chain-of-custody.
6. Recording whether historical signatures remain trusted per incident policy and trusted timestamps.

In offline environments, revocation does not propagate instantaneously: establish **scheduled trusted update channels and emergency mechanisms**.

## 17. Registry Signatures, OCI Referrers, and Accompanying Evidence

### 17.1. Why Copying the Image Once Is Not Enough

An image manifest has digest `sha256:A`; an SBOM signature or provenance can be a **separate** artifact referencing `A` via a subject descriptor. An image copy command may copy **only the image graph**, omitting referrers. In some workflows, Cosign legacy signatures use digest-derived tags rather than OCI referrers. Inventory all evidence and verify what the destination registry supports.

### 17.2. Evidence Discovery Matrix

| Evidence | Where might it live? | What must be verified? |
|---|---|---|
| OCI image signature | Registry referrer/legacy signature tag or bundle | Signature subject, signer, trust policy |
| SBOM | OCI artifact/referrer or standalone JSON file | SBOM digest + signed subject binding |
| SLSA provenance | In-toto statement/attestation artifact | Builder/source/commit/subject |
| Vulnerability scan | CI report/OCI attestation | Scanner/DB snapshot/age, exact digest |
| Release approval | Signed transfer decision/attestation | Approver scope/time/policy |
| Import decision | Internal attestation/audit ledger | Destination digest, verifier findings, and owner |

Do not rely on a single discovery endpoint when source and destination do not support the same spec. Record tool versions and registry implementations in the transfer plan.

### 17.3. Meaning of "Copy All"

`skopeo copy --all` relates to **multi-image/multi-architecture manifests** in image copy workflows. It **must not be interpreted** as "every registry signature/SBOM/provenance comes along." Handle OCI artifacts explicitly via their proper transports.

### 17.4. Repository Names and Permissions

If signatures live in a registry repository tied to the source name, renaming the repository during import can break legacy tag discovery. Decide import layouts, referrer support, and verification semantics **before** moving media. Tools allowed to read/write the target registry must use dedicated RBAC and credentials.

### 17.5. Re-Discover After Import

At the destination, re-enumerate artifact signatures/attestations for the **actual digest**, verify each signature/subject, and compare expected counts/types. A missing SBOM or missing platform image must trigger an alert or blocker per policy, never silent deployment.

## 18. Chain of Custody When Transferring via Media or Unidirectional Channels

### 18.1. Media Workflow

1. Export package onto a designated, controlled device/station.
2. Hash and sign the transfer inventory; lock artifact set/set read-only if supported by media technology.
3. Assign transfer ID, media serial, version, sender, timestamp, and seal ID.
4. Record authorized couriers and approved transit routes.
5. Upon receipt, inspect seal/media ID, reconcile inventory, and perform security intake.
6. **Quarantine** first; never plug transfer media directly into production Kubernetes nodes.
7. Verify hashes and signatures, subject/OCI graph, and run malware scans where tooling/policy permits.
8. Save evidence and accept/reject decision; import to staging only after PASS.

### 18.2. Two-Person Review

In sensitive environments, two-person control reduces the risk of one person exporting, carrying, approving, and promoting an image alone. It does not replace cryptographic verification; approvals must have auditable principals, timestamps, and scopes.

### 18.3. Never Execute Code from Media

Never auto-run `install.sh`, autorun scripts, or binaries sitting on a USB drive just because they came in the transfer kit. Verification tools at intake must be installed via the **destination zone's** trusted supply chain; never run a new executable from the unapproved media itself to "inspect the media."

### 18.4. Data Diodes Do Not Validate Data

A unidirectional channel limits interactive networking yet can still transmit **malicious payloads** if the producer is compromised. Enforce serialization validation, content trust, format checks, signed inventories, and auditing just like media transfers.

### 18.5. Recording Errors

If a seal is broken, media ID mismatches, files are missing, or checksums fail, keep in quarantine, file an incident, and request a fresh batch. Never edit `manifest.json` to match files and re-sign with a destination key without approved provenance/mapping.

## 19. Quarantine: Parser, Archive, and Filesystem Safety

### 19.1. Never Import Directly to Production Registry

Quarantine is a least-privilege zone holding no production credentials and giving untrusted files no access to runtime sockets. Check for archive bombs, file counts, sizes, and filenames before parsing/extracting. Bound scanner CPU/memory/time via sandbox policies to prevent DoS.

### 19.2. Archive Traversal Risks

An untrusted tar may contain `../outside`, absolute paths, symlinks, hardlinks, special files, or excessive file counts. Faulty parsers/extractors can write outside the quarantine directory. Use vetted tools and **never extract media into `/` or `/var/lib/containerd`**.

### 19.3. Integrity vs. Malware Scanning

Checksum PASS shows bytes match a trusted expected hash; malware scanning is an additional check bounded by signature/heuristic DB age. Malware scanners may miss filesystem layers, encrypted payloads, or malicious logic inside validly signed images. Run both per threat model without confusing their roles.

### 19.4. Failed Artifact Evidence

Preserve immutable digests, transfer IDs, rejection reasons, timestamps, scanner/verifier versions, and custody records; keep unapproved payloads out of workload registries. Retain failed media per legal and incident response policies.

## 20. Offline Intake: Clear PASS/FAIL Rules

### 20.1. Decision Gates

| Gate | PASS when | FAIL/HOLD when |
|---|---|---|
| Media identity | Serial/seal/transfer ID reconciled | Broken seal or unexplained custody gap |
| Archive integrity | File bytes/sizes match **signed manifest** | Hash/size mismatch |
| Signature trust | Signature and identity/issuer/root match policy | Invalid signature or unauthorized signer |
| OCI graph | Descriptors/blobs/platforms complete and digests valid | Missing layers, wrong platforms, unexpected media types |
| SBOM | Valid format, bound signed subject, coverage meets policy | SBOM for wrong digest or missing if mandatory |
| Provenance | Subject, builder, commit, workflow authorized | Unapproved builder or unbound digest |
| CVE/freshness | Report and DB snapshot within SLA, valid exceptions | Unaddressed critical findings, stale DB |
| Release approval | Valid ticket, signer, scope, expiry | Unapproved or wrong environment |
| Destination import | Digest/platforms/referrers verified, mapping clear | Silent conversion or missing evidence |
| Promotion | Policy decision recorded in audit and registry controls | Any mandatory gate failed |

### 20.2. Never "Partially Pass" by Intuition

If a mandatory SBOM is missing, trust roots are unavailable, or the CVE DB is expired, conclude `HOLD` or `REJECT` per policy. An operator must not edit `policy.json` to bypass a gate for a deadline; apply exceptions strictly through governance and normally never override mandatory signature trust.

### 20.3. Save Re-Auditable Decisions

~~~text
Transfer ID and received media:
Verifier name/version and offline mode:
Trust root fingerprint/policy version:
Signing identity/issuer and result:
Source OCI index/manifest and platform digests:
File inventory checksum results:
SBOM + provenance + scan/VEX subject digests:
Vulnerability DB snapshot ID and age:
Destination index/manifest digest after import:
Promotion approval, time, operator:
Exception IDs / expiry:
Overall PASS / HOLD / REJECT:
~~~

## 21. Importing Images into the Internal Registry

### 21.1. Separate Staging and Production

Establish an **intake staging registry/repository** where only authorized pipelines may push/import. Production registries/repositories accept promotions only after passing verification gates and approvals. Never grant Kubernetes nodes push permissions to production repositories.

### 21.2. Reference Command for OCI Archives

~~~bash
# REFERENCE ONLY, for an approved staging host with skopeo and registry creds.
# Archive has already passed quarantine verification.
# Check tool version/transport/supported manifest conversions first.
skopeo copy --all \
  oci-archive:/quarantine/reader.oci.tar:reader-export \
  docker://registry.internal.example/staging/reader:intake-TR-0007

# Re-inspect destination manifests/index and platform list, then compare
# with the transfer manifest and signed subject before any promotion.
skopeo inspect --raw docker://registry.internal.example/staging/reader:intake-TR-0007
~~~

This example uses placeholders; do not run verbatim. Configure **secure TLS trust and credentials**; avoid `--tls-verify=false` and never expose passwords in commands/history. Importing can alter bytes/OCI digests if tooling performs format conversion/recompression; inspect exact **source and destination** values.

### 21.3. Digest Preservation and Mapping

Even if source OCI digest equals destination digest, verify the image artifact graph, signatures/subjects, and policies. If the digest differs:

- HOLD because signed evidence may bind to the source subject.
- Analyze why: media type, compression, manifest serialization, tool/registry compatibility.
- Never edit pre-signed signature/SBOM/provenance files.
- Create mapping with **semantic equivalence evidence only when policy and engineering allow**; preserving exact bytes is preferable whenever feasible.
- If needed, re-scan/re-verify the destination artifact and issue a new signed promotion attestation for the destination digest.

### 21.4. Never Use a Tag to Claim "Same Digest" Verbally

`docker tag reader:2.4.1 registry.internal.example/reader:approved` only changes names/references in the local daemon. Tag `approved` remains mutable unless registry policy locks it; Kubernetes manifests should use **internal repository@sha256:verified_digest** and release lockfiles.

### 21.5. Private Registry Credentials

Only the importer pipeline can push to staging. Promoters can promote upon approval; application nodes/ServiceAccounts pull only what is needed. Use internal TLS with a clear CA/certificate lifecycle, Kubernetes `imagePullSecrets`, or appropriate node credential providers; never embed private registry passwords in images or transfer media.

## 22. Kubernetes in the Isolated Zone: From Registry to Pod

### 22.1. PodSpec Using Internal Digest

~~~yaml
# TEMPLATE ONLY. Replace digest with a real 64-hex SHA-256 and verify Runtime.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-reader
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: secure-reader
  template:
    metadata:
      labels:
        app: secure-reader
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.internal.example/approved/reader@sha256:VERIFIED_DESTINATION_DIGEST
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
~~~

`imagePullPolicy: IfNotPresent` is a **conditional operational choice**, not a blanket air-gap requirement. It may use existing node caches; if policy requires always verifying/pulling from the internal registry, use `Always` per registry connectivity and admission support. **Digest pinning and verified registries** remain foundational; never confuse caching with content trust. Never rely on `latest` tag defaults.

### 22.2. Dependencies Outside the App Image

Even once the app image sits in the internal registry, workloads may still depend on:

- `ImagePullSecrets` or node credential providers and internal trust CAs.
- In-cluster DNS/Kubernetes API, CRI/containerd/CRI-O registry configs.
- CNI, CSI, container runtime images, and `pause` sandbox images at internal paths.
- Base/sidecar/init images, admission webhook images, Helm/Kustomize chart dependencies.
- ServiceAccount tokens, certificates, internal KMS/secret providers.
- Internal metrics/logging/security scanners and vulnerability DB snapshots.

A Pod with a mirrored app image whose init/sidecar/CSI image still points to a public registry will fail in an egress-free environment.

### 22.3. Do Not Confuse Digest Pinning with Network Isolation

A Pod pinning an internal digest can still suffer SSRF, credential theft, or unauthorized endpoint access without CNI NetworkPolicies and app authorization. Blocking outbound Internet is a network boundary feature; it does not block lateral movement inside the cluster.

## 23. Admission and Deployment-Time Verification

### 23.1. Do Not Verify Only at Copy Time

An artifact can pass verification at intake yet have its tag/repository/permissions altered afterward. At deployment, admission should check the **internal image digest** alongside policy approvals, trusted signers/attestation subjects, or signed promotion decisions stored/queried inside the air gap.

### 23.2. Policy Layers

| Layer | Suggested rules | Owner |
|---|---|---|
| Source CI | Build from protected workflow, scan/SBOM/provenance, and sign | DevSecOps release |
| Transfer | Signed inventory, hashes, custody, and malware quarantine | Transfer/intake team |
| Import gate | Offline verification, freshness, and digest mapping | Security + Registry |
| Registry | Immutable digest promotion, push/pull RBAC, TLS | Platform |
| Kubernetes admission | Allow only approved `repo@digest` and verified promotion records | Cluster security |
| Runtime | Non-root, PSA, seccomp/LSM, NetworkPolicy, no `hostPath` | Application/SRE |

### 23.3. Kyverno/OPA/Gatekeeper/ValidatingAdmissionPolicy

These technologies can enforce Pod image references, allowlists, policy decisions, and related rules. **Never claim** all of them support offline keyless cosign out of the box: versions, plugins/webhooks, registry credentials, trust roots, caching, and referrer backends all matter.

Conceptual **rule sketch**, not valid Kubernetes API YAML:

~~~yaml
# POLICY DESIGN SKETCH, NOT A Kubernetes AdmissionPolicy resource.
airgap_deployment_policy:
  only_registry_hosts:
    - registry.internal.example
  require_immutable_digest: true
  require_verified_transfer_decision: true
  require_allowed_builder_and_signer: true
  require_fresh_scan_at_import: true
  require_destination_digest_subject_binding: true
  default_on_missing_evidence: DENY
  reject_untrusted_signature_roots: true
  reject_external_runtime_fetches: true
~~~

In real implementations, translate into matching schemas and policy engines, testing workload mutations, init/ephemeral containers, admission timeouts, and exception governance. **Never** use client-supplied labels like `verified=true` as cryptographic proof.

### 23.4. Admission Must Not Call the Internet

If a verification webhook must query Rekor/Fulcio/public endpoints on every Pod creation, it will fail or time out in an air gap. Design offline verifiers, synchronize approved trust/cert/bundle/promotion data, or use a trusted internal cache. Test in an **egress-denied environment** while observing network attempts rather than only testing on a connected laptop.

### 23.5. Fail-Open vs. Fail-Closed

An admission failure when the offline verifier is unavailable could fall open if the webhook uses `failurePolicy: Ignore` or equivalent logic, weakening protection. Sensitive namespaces usually require **fail-closed**, paired with HA, readiness, timeouts, emergency approvals, and SLOs to avoid accidental wide outages.

### 23.6. Secondary Images

Inspect all image references: app, init/sidecar, ephemeral containers, Jobs/CronJobs, system agents, admission controllers, and CSI/CNI. Checking only the Deployment's main app image lets an init container pull an unverified artifact elsewhere.

## 24. Designing Internal Registries and Mirrors

### 24.1. Never Assume One Registry Repository Suffices

Air-gapped clusters typically need repositories for:

- Application images across staging/approved tiers.
- Runtime/sandbox/`pause` images.
- CNI/CSI/Ingress/service mesh/monitoring images.
- Helm charts/OCI artifacts if the registry serves as a chart store.
- Admission/webhook/scanner images and virus/CVE DB artifacts.
- Approved base images for internal builders (if building offline).
- Signed attestations/SBOM/referrer manifests and related records.

### 24.2. Permission Architecture

~~~text
offline-importer: push to staging repository, cannot self-promote to production
security-verifier: read staging and evidence, write signed decision records
release-promoter: promote exact approved digests per change approval
k8s-node-pull: pull approved repositories/digests only
app-pod: no registry admin/push credentials
auditor: read-only access to immutable evidence and approval history
~~~

Never put registry admin passwords in app namespaces, ConfigMaps, or container ENV. Use separate least-privilege identities, token TTL/rotation, and internal registry TLS trust.

### 24.3. Content-Addressability and Tag Immutability

When a registry stores manifests by digest, clients can reference immutable digests. Tags are mutable labels unless the registry enforces tag immutability policies. Even with tag immutability enabled, Pods should pin verified digests and admission should check approved subjects when required.

### 24.4. Registry Mirroring Is Not Backup

Mirrors can replicate blobs/manifests yet miss referrers, scan reports, trust metadata, or custody ledgers. Backups must cover **registry databases, blob storage, retention/garbage collection, access controls, and cryptographic evidence records**; test restores and re-verification inside the isolated zone.

### 24.5. Never Use `insecure registry` to Fix TLS

If Kubernetes nodes fail to pull images due to x509 errors, fix the CA/certificate SANs, private registry trust, and credential providers; never enable insecure HTTP or disable TLS verification node-wide. Inside an air gap, MITM/lateral risks inside the internal network still exist.

## 25. Dependency Closure: The App Image Is Not the Whole Release

### 25.1. Why Can a Pod Fail Even After the App Image Is Imported?

Examples:

- `initContainers` pull an image from Docker Hub.
- CSI node plugin pulls a sidecar image from a public registry.
- Admission webhook Deployment exists without its image mirrored.
- Kubelet needs a sandbox/`pause` image absent from the mirror.
- Helm charts/CRDs carry remote dependencies.
- App runtime downloads model weights, plugins, JavaScript/CDN assets, geo-IP DBs, or CA updates straight from the Internet.
- Healthcheck/telemetry SDKs depend on unreachable public APIs.

Air gaps require **closing the entire dependency graph**, not just the primary container's image repository.

### 25.2. Extended Release Inventory

~~~text
Application manifest images (app/init/sidecar/ephemeral):
System images (CNI/CSI/ingress/admission/monitoring):
Sandbox/pause images and CRI images:
Helm charts / OCI artifacts / CRDs:
Application startup network destinations:
Runtime-loaded models/plugins/assets:
Certificate/CA/secret dependencies:
DNS/NTP/PKI/KMS/internal service dependencies:
Guest kernel/rootfs/VMM artifacts if Kata is used:
DB schema migrations / Kubernetes policies:
~~~

### 25.3. Build Reproducibility in the Source Zone

Ideally, pin base images and build dependencies so source builds remain deterministic. If CI uses `FROM ubuntu:latest`, floating npm/pip packages, or fetches scripts from mutable URLs, SBOM/provenance and binary outputs can change even when the source commit is unchanged. That is a supply-chain flaw before air-gap transport even begins.

### 25.4. When the Air-Gap Zone Also Builds Images Internally

If an offline builder exists, mirror **base images, package repositories, toolchains, compiler dependencies, SBOM/scanner DBs**, and trust roots. Freezing package metadata does not mean security patches apply themselves; establish a lifecycle plan.

## 26. Periodic Re-Verification When Disconnected

### 26.1. Trust Material Is Also Updated

Public signing keys/root certs can expire, lose authority, or be revoked; Sigstore trust roots can update per release/policy; scanner DBs usually update faster than guest/tool binaries. Design **separate update streams**, each signed and routed through custody/quarantine.

### 26.2. Cadence by Risk Appetite

| Update type | Why needed | What to record |
|---|---|---|
| CVE/advisory DB | Detect newly disclosed vulnerabilities | Snapshot ID, age, provider, digest/signature |
| Public trust roots/denylists | Detect revoked signers or policy changes | Fingerprint, approval, effective date |
| Scanner/verifier binaries | Fix parsing/security/verification bugs | Tool provenance, version, release security |
| OCI runtime/K8s platform images | CVE/config fixes | Digest, node/Pod rollout |
| Application images | Patches/hotfixes/features | Subject digest, SBOM/provenance/approval |
| Internal CA/TLS certs | Registry, service, workload identity connections | Expiry, rotation, chain/test evidence |
| Admission policies | Enforce signer/repo/TTL/version constraints | Signed policy config and test records |

No universal cadence fits all organizations; pick thresholds matching your threat model, criticality, regulatory standards, and real transit times.

### 26.3. When CVE Notifications Cannot Enter the Air Gap

Transmit a **signed vulnerability bulletin/data feed** over an authorized channel to warn of urgent risks independently of full DB updates. If the DB has not caught up yet, operators must record hold/defer/compensating-control decisions; never backdate/alter snapshot timestamps to look fresh.

### 26.4. Approval Expiration

A release that passed import last month may no longer be authorized to deploy after its signer is revoked, a new critical CVE hits, or its change ticket expires. Promotion/admission needs **time-bound validity** and policy updates; in disconnected systems, establish reliable distribution for revocation notices.

## 27. Immutable Promotion and Safe Rollback

### 27.1. Promotion Record

~~~text
Source transfer ID:
Verified source OCI digest:
Destination registry and OCI digest:
All required platforms/referrers present:
SBOM/provenance/scan subject checks:
Signature and trust-root verification result:
Scanner DB age and risk exceptions:
Approved deployment namespace/environment:
Promoter identity/approval:
Time, expiry, rollback image digest:
Decision record signature/hash:
~~~

### 27.2. Rollback Images Must Still Be Verified

If a new deployment fails, never blindly revert to an unverified `reader:previous` tag. Maintain **known-good digests** alongside evidence and policy status; verify the rollback artifact has not been revoked or hit by critical policy-blocking CVEs before shifting traffic.

### 27.3. Do Not Let Garbage Collection Break Rollback

Registry garbage collection/retention can purge blobs, signatures/referrers, or indirectly referenced artifacts. Configure retention for approved production and rollback digests, evidence records, and multi-platform manifests; regularly rehearse restores from offline backups.

### 27.4. Rollbacks Must Update Audits

Record who ordered it, why, old/new subject digests, approvals, and verification context. A rollback is not automatically a "safe" event if the older image has since acquired known CVEs or its signing key was revoked.

## 28. Response Plan When Transfer Tampering Is Detected

### 28.1. Incident Example

~~~text
Transfer TR-TRAINING-0007
Archive size matches inventory
Archive SHA256 differs from signed transfer manifest
Custody log shows one undocumented handover
Importer asked to "fix manifest hash" to proceed
~~~

**Right action:** halt import, quarantine media, preserve logs/serials/seals/digests, investigate the change, and request a new batch if policy requires. Never update the manifest hash or swap trust roots to force a PASS. A tar file matching expected byte size can still have altered bytes.

### 28.2. When OCI Digest Differs After Import

This is not necessarily malicious tampering — tool/registry manifest conversion can cause it — yet **it must never be ignored**. Pause promotion, pinpoint the exact change, verify contents and subject mappings; never reuse an old signature on the new digest as though it directly certified the new bytes.

### 28.3. When a Signer Is Suspected Compromised

Freeze incoming batches, update trust/denylists via governance, inventory all promoted and running images signed by the affected identity/key, rotate secrets, and inspect source build logs. Air gaps do not distribute revocations automatically — an emergency approved channel may be necessary.

### 28.4. When the CVE DB Is Expired

Never treat "0 critical" from a stale DB as complete evidence. Mark `HOLD` and prioritize importing a signed DB update; apply a time-bound exception only if permitted by policy and approved by Security. Document unknown risks explicitly.

## 29. Triage by Symptom: Do Not Blame Every Error on the Air Gap

| Symptom | Possible cause | Evidence to inspect |
|---|---|---|
| Archive SHA mismatch | Media altered, wrong manifest hash, reordered files | Trusted signed inventory, actual bytes, custody |
| OCI digest mismatch | Conversion/recompression, wrong source, tampering | Raw manifests/index/transport versions |
| Multiarch pull failure | Only amd64 transferred or index missing child manifest | Platform descriptors, node architecture |
| Signature verify failure | Wrong key, subject mismatch, missing bundle, cert time | Trust roots/identity/log proof/time |
| Keyless verify calls Internet | Tool not in offline mode, missing bundle/roots | Process egress/logs/tool version |
| SBOM rejected | Wrong subject digest, missing format/coverage | SBOM attestation subject, image digest |
| Scan PASS yet new critical CVE | Old DB snapshot, missing coverage | DB ID/age, advisory release time |
| Registry 401/403 | Credentials/RBAC/token scope | Internal registry audit, pull identity |
| Registry x509 error | Internal CA/SAN/expiry | TLS chain and trust config |
| `ImagePullBackOff` | Registry DNS/TLS/auth/tag/digest/architecture | Pod events, node runtime status |
| App starts yet CDN times out | External startup dependency | Egress dependency inventory |
| Admission timeout | Offline verifier/network fallback/HA failure | Admission webhook logs and egress |
| Image manifest found, no signature | Referrers untransferred, legacy tags lost | Before/after referrer inventory |
| Registry mirror size excessive | Multiarch/layers/referrers/cache retention | OCI graph and storage capacity |
| Import succeeds yet Pod not Ready | App config, volumes, runtime, probes, policy | Pod conditions, logs, CSI/CNI |
| Rollback fails | Digest/attestation deleted, key revoked | Registry retention, approval, and trust |

### 29.1. `ImagePullBackOff` Does Not Automatically Mean "No Internet"

In an isolated zone with an internal registry, check the exact image reference, internal DNS, TLS, credentials, repository permissions, digest existence, and platform. Opening outbound Internet so Pods pull from public registries breaks the security architecture and rarely fixes the root cause.

### 29.2. Never Run a Debugger from Unapproved Media

If an import file fails parsing, use only approved tools native to the destination zone; a `verify-helper.exe` sitting next to an artifact is not automatically trustworthy software. Restrict parser privileges, resources, and egress to defend against archive bombs and malware.

## 30. Safety Rules and Scoring for the Labs

Labs A–J use the **Python standard library and synthetic data** or tabletop exercises; they create no real registry/Kubernetes resources, make no Internet connections, pull no images, and require no signing keys. Lab K is an **optional** read-only Kubernetes check in an authorized namespace; Lab L is a transfer/incident tabletop.

**Do not do in labs:**

- Plug unknown media into real hosts/clusters.
- Run `docker load`, `skopeo copy`, or import fixtures into production registries.
- Run binaries/scripts from unverified packages.
- Enable `--tls-verify=false`, `insecure-skip-verify`, or create `imagePullSecret` from real credentials.
- Disable admission, re-sign with real private production keys, or request `cluster-admin`.
- Execute malware, exploits, VM escapes, or test data diodes/physical security outside authorized scope.
- Modify namespace policies, delete deployments/registries, or exceed target permissions.

For each exercise, record `PASS`, `FAIL`, or `NOT_EXECUTED`, verified evidence/conditions, and **mock limitations**. A passing Python assertion does not mean a real Sigstore signature or production registry was verified.

## 31. Lab A — Hash Integrity of a Synthetic File Before and After Transfer

### 31.1. Objective

See how SHA-256 compares **bytes**, and observe that even a tiny change is caught if the expected digest is already trusted. The lab uses in-memory byte strings — **no file downloads, no image builds, no real media**.

### 31.2. Python Fixture

~~~python
from hashlib import sha256

source = b"airgap-training-archive-v1-not-a-real-image"
expected = sha256(source).hexdigest()

def integrity_result(expected_hash, received_bytes):
    received_hash = sha256(received_bytes).hexdigest()
    return {
        "expected": expected_hash,
        "observed": received_hash,
        "same_bytes": expected_hash == received_hash,
    }

received_unchanged = bytes(source)
received_tampered = source + b"!"

good = integrity_result(expected, received_unchanged)
bad = integrity_result(expected, received_tampered)

assert good["same_bytes"] is True
assert bad["same_bytes"] is False
assert good["observed"] != bad["observed"]
print("LAB_A_PASS_SHA256_COMPARISON")
~~~

### 31.3. Interpretation

This is an **integrity check**, verifying neither signatures nor identity. The expected hash was computed in the same Python process purely for illustration. In reality, an attacker can alter both the file **and** the checksum file if both sit on media lacking an independent signature/trust root.

### 31.4. Exercise

Why can the same OCI image packed into a tar with different timestamps or file ordering produce a different tar hash? Why does that not prove the OCI manifest digest changed? Clearly state the boundary between transfer-file hashes and the OCI content-addressed graph.

## 32. Lab B — Checking File Inventory and Detecting Missing/Extra Artifacts

### 32.1. Objective

Simulate a manifest **pre-authenticated over an independent channel** and compare filenames, byte sizes, and hashes against a transfer kit. Opens no real filesystem paths and executes no contents.

### 32.2. Python Fixture

~~~python
import hashlib

# Synthetic artifacts, not a container image or real SBOM.
artifacts = {
    "app.oci.tar": b"fake-image-archive",
    "sbom.json": b'{"format":"training-only"}',
    "provenance.json": b'{"builder":"training"}',
}

inventory = {
    name: {
        "size": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
    for name, payload in artifacts.items()
}

def check_inventory(trusted_manifest, incoming):
    errors = []
    missing = sorted(set(trusted_manifest) - set(incoming))
    extra = sorted(set(incoming) - set(trusted_manifest))
    errors += ["MISSING:" + name for name in missing]
    errors += ["UNEXPECTED:" + name for name in extra]
    for name in sorted(set(trusted_manifest) & set(incoming)):
        data = incoming[name]
        expected = trusted_manifest[name]
        if len(data) != expected["size"]:
            errors.append("SIZE:" + name)
        if hashlib.sha256(data).hexdigest() != expected["sha256"]:
            errors.append("HASH:" + name)
    return errors

assert check_inventory(inventory, artifacts) == []

changed = dict(artifacts)
changed["sbom.json"] += b"!"
assert "HASH:sbom.json" in check_inventory(inventory, changed)

incomplete = {"app.oci.tar": artifacts["app.oci.tar"]}
assert "MISSING:sbom.json" in check_inventory(inventory, incomplete)
assert "MISSING:provenance.json" in check_inventory(inventory, incomplete)
print("LAB_B_PASS_INVENTORY_FIXTURE")
~~~

### 32.3. Limitations to Document

The script does not verify any signature on `inventory`; trust in the manifest is **assumed** for this exercise. Nor does it extract tars, inspect OCI descriptors, or verify semantic integrity of the SBOM/provenance.

### 32.4. Question

If `provenance.json` keeps the same size and name yet has a different hash, should it be accepted because the SBOM and image archive match? **No** if policy requires provenance. Examine why each evidence mismatch must be treated as an independent failure.

## 33. Lab C — Simulating an OCI Graph and Digest Closure

### 33.1. Objective

Visualize how OCI descriptors carry digests/sizes linking blobs and an index to per-platform manifests. The lab uses **synthetic JSON/bytes in RAM**, creating no real OCI archive or registry.

### 33.2. Python Standard-Library Fixture

~~~python
import hashlib
import json

blobs = {}

def put_blob(raw, media_type):
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    blobs[digest] = raw
    return {
        "mediaType": media_type,
        "digest": digest,
        "size": len(raw),
    }

def as_json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()

config_type = "application/vnd.oci.image.config.v1+json"
layer_type = "application/vnd.oci.image.layer.v1.tar"
manifest_type = "application/vnd.oci.image.manifest.v1+json"
index_type = "application/vnd.oci.image.index.v1+json"

platform_descriptors = []
for arch in ("amd64", "arm64"):
    config = put_blob(as_json_bytes({"architecture": arch, "os": "linux"}),
                      config_type)
    layer = put_blob(("dummy-layer-for-" + arch).encode(), layer_type)
    manifest = {
        "schemaVersion": 2,
        "mediaType": manifest_type,
        "config": config,
        "layers": [layer],
    }
    manifest_desc = put_blob(as_json_bytes(manifest), manifest_type)
    manifest_desc["platform"] = {"os": "linux", "architecture": arch}
    platform_descriptors.append(manifest_desc)

index = {"schemaVersion": 2, "mediaType": index_type,
         "manifests": platform_descriptors}
index_desc = put_blob(as_json_bytes(index), index_type)

def verify_descriptor(descriptor):
    raw = blobs.get(descriptor["digest"])
    return (raw is not None
            and len(raw) == descriptor["size"]
            and "sha256:" + hashlib.sha256(raw).hexdigest()
                == descriptor["digest"])

assert verify_descriptor(index_desc)
assert all(verify_descriptor(d) for d in platform_descriptors)

for desc in platform_descriptors:
    manifest_obj = json.loads(blobs[desc["digest"]])
    assert verify_descriptor(manifest_obj["config"])
    assert all(verify_descriptor(layer) for layer in manifest_obj["layers"])

assert {d["platform"]["architecture"] for d in platform_descriptors} == {
    "amd64", "arm64"
}

# Simulate one missing blob: expected OCI descriptor cannot be resolved.
missing_digest = platform_descriptors[0]["digest"]
saved = blobs.pop(missing_digest)
assert not verify_descriptor(platform_descriptors[0])
blobs[missing_digest] = saved
print("LAB_C_PASS_SYNTHETIC_OCI_GRAPH", index_desc["digest"])
~~~

### 33.3. Limitations

This is not a real image (layers are not valid tars), nor a full OCI validator: it omits media type rules, platform variants, canonical manifest normalization, registry behavior, and signature/referrer relationships. The lab only illustrates **descriptor closure**: an index can have a valid digest while a referenced child blob is missing, rendering the graph unusable.

### 33.4. Extended Exercise

Change `amd64` to `arm64` in the index JSON while keeping the old index descriptor digest: byte checks must catch the mismatch when recomputing the descriptor. If you compute a new hash without re-signing the approval subject, matching the new hash still does **not** authorize deployment.

## 34. Lab D — Policy Decision After Obtaining a Signature Verdict from a Trusted Verifier

### 34.1. Objective

Separate **crypto verification** from **authorization policy**. The script accepts only a **mock verdict from a trusted verifier**, computes no signatures, and must never read self-asserted fields supplied by the kit sender.

### 34.2. Fixture

~~~python
# MOCK: 'verification' must originate from a trusted verifier,
# not from a JSON value inside untrusted transfer media.
release_policy = {
    "allowedSignerFingerprints": {"FINGERPRINT-APPROVED-TRAINING"},
    "allowedBuilder": "protected-ci-builder",
    "allowedRepository": "team/reader",
    "subjectDigest": "sha256:SOURCE_INDEX_DIGEST_FIXTURE",
    "expectedEnvironment": "restricted-k8s-lab",
}

trusted_verifier_result = {
    "cryptographicSignatureValid": True,  # MOCK, not computed here
    "signerFingerprint": "FINGERPRINT-APPROVED-TRAINING",
    "builder": "protected-ci-builder",
    "repository": "team/reader",
    "subjectDigest": "sha256:SOURCE_INDEX_DIGEST_FIXTURE",
    "environment": "restricted-k8s-lab",
}

def policy_gate(p, result):
    reasons = []
    if result["cryptographicSignatureValid"] is not True:
        reasons.append("CRYPTO_NOT_VERIFIED")
    if result["signerFingerprint"] not in p["allowedSignerFingerprints"]:
        reasons.append("UNAUTHORIZED_SIGNER")
    if result["builder"] != p["allowedBuilder"]:
        reasons.append("UNAUTHORIZED_BUILDER")
    if result["repository"] != p["allowedRepository"]:
        reasons.append("WRONG_REPOSITORY")
    if result["subjectDigest"] != p["subjectDigest"]:
        reasons.append("SUBJECT_MISMATCH")
    if result["environment"] != p["expectedEnvironment"]:
        reasons.append("WRONG_ENVIRONMENT")
    return reasons

assert policy_gate(release_policy, trusted_verifier_result) == []
wrong_signer = dict(trusted_verifier_result, signerFingerprint="UNKNOWN")
assert "UNAUTHORIZED_SIGNER" in policy_gate(release_policy, wrong_signer)
wrong_subject = dict(trusted_verifier_result, subjectDigest="sha256:OTHER")
assert "SUBJECT_MISMATCH" in policy_gate(release_policy, wrong_subject)
unsigned = dict(trusted_verifier_result, cryptographicSignatureValid=False)
assert "CRYPTO_NOT_VERIFIED" in policy_gate(release_policy, unsigned)
print("LAB_D_PASS_POLICY_LOGIC_NOT_CRYPTO")
~~~

### 34.3. Critical Risk

If an attacker can submit JSON containing `cryptographicSignatureValid: true` and the policy engine trusts that field, every signature check is bypassed. In real systems, apps consume verdicts only from a **trusted verifier process** over an authenticated API/channel, or perform verification directly via an approved library. `FINGERPRINT-APPROVED-TRAINING` is a dummy string, not a real public key fingerprint.

### 34.4. Questions

1. Is a valid RSA/ECDSA signature under an arbitrary key sufficient to deploy to production?
2. Is a signer authorized to sign `team/api` automatically authorized to sign `team/billing`?
3. If a key is revoked after signing, what must timestamps and incident policy decide?
4. Why does offline verification require pre-distributed trust roots rather than reading and trusting a public key from the media?

## 35. Lab E — Binding SBOM and Provenance to the OCI Subject

### 35.1. Objective

See why SBOM/provenance must bind to the exact digest rather than merely sharing a tag. The lab generates no real SPDX/SBOM and verifies no signatures; it checks mock parsed metadata only.

### 35.2. Python Fixture

~~~python
source_subject = "sha256:SOURCE_INDEX_FIXTURE"
destination_subject = "sha256:DESTINATION_INDEX_FIXTURE"

sbom = {
    "format": "SPDX",
    "subjectDigest": source_subject,
    "components": [{"name": "training-lib", "version": "1.0"}],
}
provenance = {
    "predicateType": "https://slsa.dev/provenance/v1",
    "subjectDigest": source_subject,
    "builderId": "approved-ci-builder",
    "sourceCommit": "TRAINING-COMMIT",
}
approved_builder = "approved-ci-builder"

def validate_subject_evidence(image_digest, sbom_doc, provenance_doc):
    failures = []
    if sbom_doc["subjectDigest"] != image_digest:
        failures.append("SBOM_WRONG_SUBJECT")
    if provenance_doc["subjectDigest"] != image_digest:
        failures.append("PROVENANCE_WRONG_SUBJECT")
    if provenance_doc["builderId"] != approved_builder:
        failures.append("BUILDER_NOT_ALLOWED")
    return failures

assert validate_subject_evidence(source_subject, sbom, provenance) == []
assert "SBOM_WRONG_SUBJECT" in validate_subject_evidence(
    destination_subject, sbom, provenance)
assert "PROVENANCE_WRONG_SUBJECT" in validate_subject_evidence(
    destination_subject, sbom, provenance)

promotion = {
    "sourceDigest": source_subject,
    "destinationDigest": destination_subject,
    "decision": "HOLD_PENDING_VERIFIED_MAPPING",
}
assert promotion["sourceDigest"] != promotion["destinationDigest"]
print("LAB_E_PASS_SUBJECT_CHECK", promotion["decision"])
~~~

### 35.3. Limitations

This checks **subject metadata consistency** only. Real SPDX/CycloneDX/SLSA have distinct schemas/envelopes; never assume a top-level `subjectDigest` field always exists. Production needs format-compliant parsers, signed envelope/attestation verification, and OCI graph checks. Digest changes during import never justify modifying a signed attestation and calling it the original evidence.

### 35.4. Question

If the destination manifest digest differs from the source, why must we HOLD or generate a new promotion attestation? Does a signed SBOM bound to the source digest automatically prove equivalent destination bytes? Only with policy-approved mapping and validation, never by re-tagging.

## 36. Lab F — CVE DB Snapshot Freshness and HOLD Decisions

### 36.1. Objective

Evaluate DB age against a fixed synthetic timestamp and detect stale image scan evidence. Code has **no Internet access**, calling no vulnerability APIs or CVE scanners.

### 36.2. Python Fixture

~~~python
from datetime import datetime, timedelta, timezone

now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
max_db_age = timedelta(days=7)  # policy training example

db_recent = {
    "id": "db-snapshot-recent",
    "createdAt": now - timedelta(days=2),
    "signatureVerified": True,  # MOCK external verifier verdict
}
db_stale = {
    "id": "db-snapshot-stale",
    "createdAt": now - timedelta(days=30),
    "signatureVerified": True,
}

def freshness_decision(db):
    if db["signatureVerified"] is not True:
        return "HOLD_UNTRUSTED_DATABASE"
    age = now - db["createdAt"]
    if age < timedelta(0):
        return "HOLD_FUTURE_TIMESTAMP_REVIEW"
    if age > max_db_age:
        return "HOLD_DATABASE_TOO_OLD"
    return "PASS_SNAPSHOT_AGE_ONLY"

assert freshness_decision(db_recent) == "PASS_SNAPSHOT_AGE_ONLY"
assert freshness_decision(db_stale) == "HOLD_DATABASE_TOO_OLD"
assert freshness_decision(dict(db_recent, signatureVerified=False)) == (
    "HOLD_UNTRUSTED_DATABASE"
)
assert freshness_decision(dict(db_recent, createdAt=now + timedelta(days=1))) == (
    "HOLD_FUTURE_TIMESTAMP_REVIEW"
)
print("LAB_F_PASS_FRESHNESS_POLICY")
~~~

### 36.3. Limitations

`max_db_age=7 days` is an **example policy**, not a universal standard or scanner default. `signatureVerified` is a **mock** verdict and must never be trusted if read from the media itself. A fresh DB still has coverage gaps; reporting 0 CVEs does not mean zero vulnerabilities. Production must log scanner version, DB ID, actual signed snapshot, findings, and VEX/exception handling.

### 36.4. When Destination Time Is Untrusted

If the air-gap clock is wrong, DB age will be miscalculated. Learners should specify a trusted time source and policies when clock skew exceeds thresholds; never "reset the date" to force a PASS.

## 37. Lab G — Detecting Missing Platforms and Incomplete Image Indexes

### 37.1. Objective

Understand that transfer kits must cover target node architectures; an image running on `amd64` does not guarantee it runs on `arm64`. The lab uses only a synthetic descriptor list.

### 37.2. Python Fixture

~~~python
expected_platforms = {"linux/amd64", "linux/arm64"}
source_index = [
    {"os": "linux", "architecture": "amd64",
     "digest": "sha256:AMD64_SOURCE_FIXTURE"},
    {"os": "linux", "architecture": "arm64",
     "digest": "sha256:ARM64_SOURCE_FIXTURE"},
]
received_index = [
    {"os": "linux", "architecture": "amd64",
     "digest": "sha256:AMD64_SOURCE_FIXTURE"},
]

def platform_set(descriptors):
    return {d["os"] + "/" + d["architecture"] for d in descriptors}

def compare_platforms(expected, descriptors):
    observed = platform_set(descriptors)
    return {
        "missing": sorted(expected - observed),
        "unexpected": sorted(observed - expected),
        "complete": observed == expected,
    }

assert compare_platforms(expected_platforms, source_index)["complete"]
result = compare_platforms(expected_platforms, received_index)
assert result["complete"] is False
assert result["missing"] == ["linux/arm64"]
print("LAB_G_PASS_PLATFORM_MISSING_DETECTED", result)
~~~

### 37.3. Limitations

Platforms can include `variant`, `os.version`, ABI, and other descriptors; this simplified code checks only `os/architecture`. Checking the list without checking **actual blob digest/size/closure** is insufficient, so combine with Lab C. An `amd64` manifest with the right label pointing to wrong bytes is still a failure.

### 37.4. Question

If the source image is an index yet `skopeo copy` fetched only the export laptop's platform, how do you catch it? Compare the source index against destination index/per-platform manifest digests, rather than testing a Pod only on a node matching the laptop's architecture.

## 38. Lab H — Simulating Multi-Hop Chain-of-Custody

### 38.1. Objective

Detect a discontinuous handover or altered seal ID. The lab generates **no** digital signatures; this is purely a consistency check over synthetic events.

### 38.2. Python Fixture

~~~python
events = [
    {"from": "CI_EXPORT", "to": "SECURITY_GATE",
     "seal": "SEAL-77", "inventoryHash": "HASH-77", "minute": 10},
    {"from": "SECURITY_GATE", "to": "AUTHORIZED_COURIER",
     "seal": "SEAL-77", "inventoryHash": "HASH-77", "minute": 20},
    {"from": "AUTHORIZED_COURIER", "to": "AIRGAP_INTAKE",
     "seal": "SEAL-77", "inventoryHash": "HASH-77", "minute": 40},
]

def custody_consistency(items, initial_holder="CI_EXPORT"):
    failures = []
    holder = initial_holder
    first_seal = items[0]["seal"] if items else None
    first_hash = items[0]["inventoryHash"] if items else None
    last_minute = -1
    for index, event in enumerate(items):
        if event["from"] != holder:
            failures.append("BROKEN_HANDOVER:" + str(index))
        if event["minute"] < last_minute:
            failures.append("TIME_ORDER:" + str(index))
        if event["seal"] != first_seal:
            failures.append("SEAL_CHANGED:" + str(index))
        if event["inventoryHash"] != first_hash:
            failures.append("INVENTORY_HASH_CHANGED:" + str(index))
        holder = event["to"]
        last_minute = event["minute"]
    if holder != "AIRGAP_INTAKE":
        failures.append("WRONG_FINAL_DESTINATION")
    return failures

assert custody_consistency(events) == []
unknown_handover = [dict(event) for event in events]
unknown_handover[1]["from"] = "UNKNOWN_PERSON"
assert "BROKEN_HANDOVER:1" in custody_consistency(unknown_handover)
broken_seal = [dict(event) for event in events]
broken_seal[2]["seal"] = "SEAL-NEW"
assert "SEAL_CHANGED:2" in custody_consistency(broken_seal)
print("LAB_H_PASS_CUSTODY_CONSISTENCY_ONLY")
~~~

### 38.3. Limitations

A self-reported event chain can be forged entirely. Real workflows require signing/approval identities, media serials, two-person review, physical seal inspection, trusted time, and immutable audit trails. `HASH-77` is a placeholder string, not a SHA-256 hash.

### 38.4. Exercise

Insert an event routing through an unauthorized party while keeping `from/to` contiguous. The current lab lacks policy authorization checks; real workflows need an **allowlist of authorized media custodians** and cryptographic proof of signers. That is the difference between sequence consistency and chain-of-custody trust.

## 39. Lab I — Inspecting Filenames and Entry Types Inside Untrusted Tar Without Extraction

### 39.1. Objective

Learn to detect path traversal risks or non-regular-file entries **without extracting**. The lab builds a **synthetic tar in RAM**, writes nothing to disk, and touches nothing on the host filesystem.

### 39.2. Python Fixture

~~~python
import io
import tarfile
from pathlib import PurePosixPath

safe_name = "blobs/sha256/abcdef"
unsafe_names = [
    "../outside",
    "/absolute/path",
    "blobs/../../escape",
    "C:\\windows\\system32",
]

def safe_relative_path(name):
    parts = PurePosixPath(name).parts
    return (
        bool(name)
        and not name.startswith("/")
        and "\\" not in name
        and ":" not in name
        and ".." not in parts
        and "." not in parts
        and "//" not in name
    )

assert safe_relative_path(safe_name)
assert all(not safe_relative_path(name) for name in unsafe_names)

payload = b"not-an-oci-blob"
buffer = io.BytesIO()
with tarfile.open(fileobj=buffer, mode="w") as archive:
    good = tarfile.TarInfo(name=safe_name)
    good.size = len(payload)
    archive.addfile(good, io.BytesIO(payload))

    bad = tarfile.TarInfo(name="../outside")
    bad.size = len(payload)
    archive.addfile(bad, io.BytesIO(payload))

buffer.seek(0)
with tarfile.open(fileobj=buffer, mode="r:") as archive:
    members = archive.getmembers()
    rejected = [m.name for m in members
                if not m.isfile() or not safe_relative_path(m.name)]

assert rejected == ["../outside"]
print("LAB_I_PASS_NO_EXTRACTION", rejected)
~~~

### 39.3. Limitations and Warnings

This is not a complete tar/OCI archive security validator. It ignores file counts, decompression bombs, PAX headers, link targets, duplicate paths, Unicode normalization, and resource limits. Production parsers require complete policies and sandboxing. **Never run `tarfile.extractall` on untrusted archives** merely because the snippet above checks a few filenames.

### 39.4. Question

Is a tar entry containing symlink `blobs/x → /etc` safe to extract just because `blobs/x` is a relative name? **No.** File type and link targets must also be inspected. Furthermore, a tar hash matching a signed manifest does not guarantee the archive parser itself has no vulnerabilities.

## 40. Lab J — Promotion Decision When Source and Destination OCI Digests Differ

### 40.1. Objective

Refuse to accept an image by tag when importing altered the manifest digest. The fixture tests decision logic using **mock verifier verdicts from a trusted source**; no real registry is needed.

### 40.2. Python Fixture

~~~python
# Mock values: not real sha256 digests and not an actual registry query.
intake = {
    "sourceDigest": "sha256:SOURCE_FIXTURE",
    "destinationDigest": "sha256:DESTINATION_FIXTURE",
    "sourceSignatureVerified": True,  # from an assumed trusted verifier
    "fileInventoryVerified": True,
    "platformsComplete": True,
    "destinationContentVerified": False,
    "newSignedPromotionMappingVerified": False,
}

def promotion_gate(item):
    if item["sourceSignatureVerified"] is not True:
        return "REJECT_SOURCE_SIGNATURE"
    if item["fileInventoryVerified"] is not True:
        return "REJECT_TRANSFER_INTEGRITY"
    if item["platformsComplete"] is not True:
        return "HOLD_MISSING_PLATFORM"
    if item["sourceDigest"] != item["destinationDigest"]:
        if item["destinationContentVerified"] is not True:
            return "HOLD_REVERIFY_DESTINATION_BYTES"
        if item["newSignedPromotionMappingVerified"] is not True:
            return "HOLD_SIGNED_MAPPING_REQUIRED"
    return "PASS_DIGEST_MAPPING_GATE_ONLY"

assert promotion_gate(intake) == "HOLD_REVERIFY_DESTINATION_BYTES"
content_checked = dict(intake, destinationContentVerified=True)
assert promotion_gate(content_checked) == "HOLD_SIGNED_MAPPING_REQUIRED"
mapping_checked = dict(content_checked, newSignedPromotionMappingVerified=True)
assert promotion_gate(mapping_checked) == "PASS_DIGEST_MAPPING_GATE_ONLY"
bad_source = dict(intake, sourceSignatureVerified=False)
assert promotion_gate(bad_source) == "REJECT_SOURCE_SIGNATURE"
print("LAB_J_PASS_MAPPING_POLICY_LOGIC")
~~~

### 40.3. Limitations

`PASS_DIGEST_MAPPING_GATE_ONLY` does **not** mean ready to deploy: destination SBOM/provenance validation, CVE DB freshness, approval expiry, registry TLS/RBAC, admission, and environment policies still apply. The Booleans in this fixture are not cryptographic proofs; production must obtain those values from a **verified, authenticated evidence pipeline**.

### 40.4. When Source and Destination Digests Match

Matching OCI digests are strong evidence of identical manifest bytes (under a sound hash algorithm), yet you must still check blob presence/closure, platforms, and associated evidence. Never equate "digest match" with valid signature or deployment authorization.

## 41. Lab K — Read-Only Kubernetes/Registry Metadata in an Authorized Zone

### 41.1. Prerequisites

**Optional** lab. Run only when the organization provides an assigned test cluster/namespace and matching `get/list` rights; **requires no Internet connectivity, imports no images, creates no new Pods**. If no lab environment exists, record `NOT_EXECUTED`.

### 41.2. Verify Context First

~~~bash
# Read-only commands; use a designated test namespace only.
kubectl config current-context
kubectl version --client
kubectl -n training get deployments
kubectl -n training get pods -o wide
~~~

Never copy kubeconfigs or raw registry credentials into reports. If the context is wrong, stop.

### 41.3. Inspect References Declared in Deployment

~~~bash
# Replace DEPLOYMENT_NAME with an owned test workload.
# Display container image references only; does not read Secrets.
kubectl -n training get deployment DEPLOYMENT_NAME \
  -o jsonpath='{range .spec.template.spec.initContainers[*]}{"init\t"}{.name}{"\t"}{.image}{"\n"}{end}{range .spec.template.spec.containers[*]}{"app\t"}{.name}{"\t"}{.image}{"\n"}{end}'

kubectl -n training get deployment DEPLOYMENT_NAME \
  -o jsonpath='{.spec.template.spec.imagePullSecrets}{"\n"}'
~~~

Output shows **requested** images and `imagePullSecrets` names without printing secret data. Do not run `kubectl get secret -o yaml` or print credential contents.

### 41.4. Check Runtime Digest If a Pod Is Running

~~~bash
# Read-only; output imageID may include runtime-specific reference formats.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" image="}{.image}{" imageID="}{.imageID}{"\n"}{end}'

kubectl -n training get events --sort-by=.lastTimestamp
~~~

`status.containerStatuses[*].imageID` is a signal, yet its format depends on the CRI/runtime. Never automatically equate `imageID` with the signed OCI index digest; inspect the registry descriptor graph and Platform decision records. Events can hold internal metadata, so redact before sharing.

### 41.5. No Default "Signature Verified" Command

`kubectl get pod` or `kubectl describe` does not verify image signatures, SBOMs, or CVE status. Depending on solution, evidence comes from the admission verifier, internal registry, and audit records. Record only observed references and **explicitly note what remains unverified**.

### 41.6. Results Table

| Check | Evidence available | Not yet proven |
|---|---|---|
| Image uses internal registry hostname | PodSpec/Deployment | Valid signature and authorized producer |
| Image reference includes `@sha256:...` | PodSpec | Digest actually exists/approved |
| `containerStatuses.imageID` | Runtime reports used image | OCI index signature, SBOM subject, and policy |
| Pod Ready | App passed readiness per design | No CVEs or supply-chain risk remain |
| No unexpected external images in template | Manifest inventory | Runtime-downloaded models/CDNs/dependencies |

## 42. Lab L — Tabletop: Receiving Media with Valid Hash Yet Wrong Signer

### 42.1. Scenario

~~~text
TRANSFER-CASE-TRAINING-042
09:00 CI exported image + SBOM + provenance.
09:15 SHA-256 of reader.oci.tar recorded in inventory.
09:20 Inventory signed with a test key not on the production allowlist.
10:30 Media arrives at air-gapped intake; seal and serial match.
10:40 File hashes match inventory.
10:45 Offline verifier confirms signature is mathematically valid.
10:46 Policy engine reports signer is NOT approved for production.
11:00 Release manager requests an override to push the image to target registry.
~~~

This is **synthetic** data; execute no real transfer/registry operations.

### 42.2. Group Questions

1. What has been verified: file integrity, cryptographic signature, or signer authorization?
2. Why must a signer outside the allowlist be rejected despite a mathematically valid signature?
3. May the new public key taken from the media itself be added to the trust store immediately?
4. If an emergency exception exists, who can approve it, and what scope/evidence are required?
5. What happens if the image was already imported into staging yet not promoted?
6. If a new critical CVE is disclosed during transit, what additional gate is needed before promotion?
7. How do you ensure SBOM/provenance bind to the exact OCI source/destination digest?
8. If source and destination digests differ, what additional evidence is required?

### 42.3. Correct Conclusion

File hash PASS and cryptographic signature PASS **do not** override `UNAUTHORIZED_SIGNER`. The action is **HOLD/REJECT** per policy, keep media in quarantine, seek trust/approval proof from an independent channel, and log the decision. Never "fix" it by altering the policy allowlist or re-signing with an internal key to erase the trace.

### 42.4. Submission Output

~~~text
Decision: HOLD / REJECT
Transfer ID, seal, media owner:
File inventory hash: PASS (synthetic evidence)
Cryptographic signature verification: PASS (synthetic evidence)
Signer identity authorization: FAIL
Missing independent trust source:
SBOM/provenance/CVE freshness:
Destination import state: NOT_PROMOTED
Incident/change owner:
Re-attempt criteria and next action:
~~~

## 43. End-to-End Air-Gapped Image Transfer Operations Checklist

### A. Defining Network Model and Trust Boundaries

- [ ] Target zone classified: physical air gap, diode, or restricted egress; never use vague labels while omitting real channels.
- [ ] Diagram covers approved ingress/egress, update paths, DNS/NTP/PKI, and per-zone owners.
- [ ] Owners assigned for source release, media custody, intake quarantine, registry, and admission.
- [ ] Authorized apps/hosts for media and import approvers clearly identified.
- [ ] No uncontrolled bypasses like personal USBs, mobile hotspots, temporary proxies, or public registry pulls.
- [ ] Trust roots and verification policies imported from independent sources with approved fingerprints/versions.
- [ ] Verifier/parser/antivirus tools at intake supplied from the destination zone's trusted channel.
- [ ] Procedures exist for key revocation, CVE alerts, and emergency trust updates across the air gap.

### B. Source Build and Release

- [ ] Commit/repository/branch/tag protected and reviewer verified.
- [ ] Build pipeline/builder identity authorized per policy, never an uncontrolled personal workstation.
- [ ] Base images/build dependencies pinned; no `latest`/unapproved remote scripts.
- [ ] Image index/manifest digest resolved from registry; never store only tags.
- [ ] All target node platforms/architectures identified with complete OCI graph.
- [ ] SPDX/CycloneDX SBOM generated, coverage assessed, and bound to exact subject digest.
- [ ] Vulnerability scan includes scanner version, DB snapshot ID/age, and explicit policy/exceptions.
- [ ] Provenance records builder/source/commit/workflow/materials and subject digest.
- [ ] Image/attestation signatures created by approved authority.
- [ ] Keyless workflows include offline verification bundle/trust evidence compatible with target verifier.
- [ ] Release approval/ticket/environment scope/expiry signed/saved.

### C. Export and Packaging

- [ ] Docker archive/OCI layout/OCI archive/registry transport chosen per support matrix.
- [ ] Export tool/version/arguments recorded; digest preservation never assumed.
- [ ] Multi-platform index/child manifests transferred completely, using appropriate flags when needed.
- [ ] Signatures/SBOM/provenance/VEX/referrers inventoried and packaged separately if omitted by image copy.
- [ ] Transfer manifest lists artifact names/types/sizes/SHA-256, subject digests, platform list, and policy version.
- [ ] Transfer manifest **signed and authority-verified**, never trusting co-located hashes alone.
- [ ] Private keys/registry passwords/cloud tokens/production kubeconfigs excluded from kit.
- [ ] Kit contains no unneeded installers/scripts or auto-executing binaries.
- [ ] Archive metadata checked: paths, sizes, types, link targets, and resource limits.
- [ ] Export/import rehearsed using exact tool versions and supported registry.

### D. Handover, Quarantine, Integrity

- [ ] Media serial, seal, transfer ID, sender/receiver, timestamps, and custody route match policy.
- [ ] If data diode, evidence proves one-way channel and intake validation, not topology alone.
- [ ] Media connects only to intake station, never directly to production nodes/registries.
- [ ] Quarantine holds no production credentials or access to runtime sockets.
- [ ] Parsers and malware scanners resource-bounded, least-privilege, and never auto-executing archive contents.
- [ ] Hashes and sizes of **every file** match **signed inventory** prior to import.
- [ ] No unlisted files; no archive traversal/dangerous symlinks.
- [ ] Every mismatch produces a REJECT/HOLD record and Security notification.
- [ ] Evidence/logs contain no raw secrets and are retained immutably per retention policy.

### E. Offline Signature/Trust Verification

- [ ] Offline verifier version/format tested in an egress-free environment.
- [ ] Public keys/CAs/cert chains/log keys/identity policies managed independently of media.
- [ ] Cryptographic signature valid and signer **authorized** for the repository/environment.
- [ ] If keyless: certificates, issuers, identities, timestamps/log evidence verified per policy.
- [ ] Zero network fallback to public Fulcio/Rekor/OIDC/registries.
- [ ] Never skip cert expiry/time-skew/log proof checks by assumption.
- [ ] Key rotation/revocation status and trust policy version documented.
- [ ] Subject digests of image signatures/SBOM/provenance match the approved image.
- [ ] Approvals/tickets and policy freshness verified separately.
- [ ] Any missing mandatory evidence → HOLD/REJECT, never enabling `skipVerify`.

### F. SBOM, Provenance, and CVEs

- [ ] SBOM format/schema/parsing suitable; coverage report/known blind spots documented.
- [ ] Builder/source/commit/workflow/materials in provenance matched against allowlist.
- [ ] Never trust an unsigned JSON string claiming `builder=trusted`.
- [ ] Scanner DB snapshot signed/verified and DB age within SLA.
- [ ] Critical/high CVEs handled per risk policy; VEX assertions carry trust and justification.
- [ ] DB refreshes/tampering/rollbacks audited.
- [ ] Mechanism exists to receive urgent CVE/key-compromise notices via authorized channel.
- [ ] Evidence never arbitrarily rebound when destination digest changes.

### G. Import and Registry

- [ ] Imported to staging; **never** promote unverified media straight to production.
- [ ] Internal registry TLS CA/SANs and credentials configured properly; never reflexively enable `insecure-registries`.
- [ ] Push/pull/promote roles separated; nodes/apps lack push/admin rights.
- [ ] Re-inspect destination OCI index/manifest/platform digests after import.
- [ ] Referrer/signature/SBOM/provenance discovery complete at destination.
- [ ] If source/dest digests differ: investigated and backed by signed mapping/promotion attestation if policy permits.
- [ ] Approved image references are internal `repo@sha256:digest`, independent of mutable tags.
- [ ] Registry retention/GC/backups preserve all blobs, referrers, rollback digests, and audits.
- [ ] Promotion decision specifies identity, timestamp, policy version, and expiry.
- [ ] Offline registry/backup restore and rollback rehearsed.

### H. Kubernetes, Runtime, and Applications

- [ ] Pod images (app/init/sidecar/ephemeral) reference internal registry per policy.
- [ ] System images (CNI/CSI/ingress/admission/monitoring/pause/CRI and operators) mirrored.
- [ ] Admission blocks unapproved image hosts, mutable refs, and unverified digests per governance.
- [ ] Admission verifier operates offline, HA, and fail-closed per risk tolerance.
- [ ] Kubernetes ServiceAccounts/`imagePullSecrets`/node credentials carry least privilege.
- [ ] Pod Security Admission Baseline/Restricted, non-root, seccomp, capabilities, and read-only mounts applied.
- [ ] NetworkPolicy/DNS/egress, mTLS, app authorization, and secrets rotation remain active.
- [ ] External runtime dependencies (plugins/CDNs/models/DBs) inventoried/mirrored or replaced.
- [ ] Pod Pull/Ready/health, node platforms, and CSI/network integrations have integration evidence.
- [ ] Runtime `imageID`/resolved digests correlated with decision records per CRI semantics.
- [ ] Never report "production verified" from `kubectl get pods` alone.

### I. Operations and Investigation

- [ ] Dashboards track scanner DB age, approval/trust-root expiry, and signature verification failures.
- [ ] Alerts exist for missing referrers/OCI platform drift/destination digest mismatches.
- [ ] Ability to trace deployed releases back to transfer IDs and source+destination digests.
- [ ] Rollback images remain allowed under current policy, not merely present in registry.
- [ ] Incident runbooks exist for media tampering, key compromise, new CVEs, and registry outages.
- [ ] Two-person review/approval signatures enforced where sensitivity demands.
- [ ] Drills cover restores, node replacement, offline registry pulls, and full deployment from transfer kits.
- [ ] Every exception has an owner, scope, approval, expiry, and compensating controls.
- [ ] Never cut signature or vulnerability checks under release pressure.

## 44. Thirty Analysis Scenarios and Handling Guidance

### Scenario 1 — Same Filename, Different Bytes

`reader.oci.tar` at intake has a SHA-256 differing from the signed inventory. **Action:** HOLD/REJECT, quarantine, and investigate custody. Never update the expected hash to "match" received bytes.

### Scenario 2 — Valid File SHA-256 Yet Unsigned Inventory

Hashes match a list stored on the same USB drive. **Action:** provides integrity only against an unauthenticated list; lacks authenticity/authorization. Require a signed manifest and trusted root via an independent channel.

### Scenario 3 — Valid Signature, Test Signer

Cosign/crypto checks PASS using a key outside the production allowlist. **Action:** REJECT per signer policy. A valid signature does not grant release authority.

### Scenario 4 — Keyless Bundle Missing Certificate or Log Proof

Offline verifier cannot check required claims. **Action:** HOLD, obtain properly provenanced evidence through an authorized channel; never enable Internet or waive transparency policy.

### Scenario 5 — Offline Verifier Attempts Network Call to Rekor

In an egress-denied test, the tool stalls waiting to time out. **Action:** check version/flags/bundle/trust-root support; fix design to be genuinely offline and rehearse. Never open a temporary proxy into the isolated zone.

### Scenario 6 — Certificate Is Now Expired

A short-lived signing cert was valid at signing time yet expired by import time. **Action:** apply signing-time verification policy using trusted timestamp/log evidence and chains; never guess from system clock or disable cert-validity checks.

### Scenario 7 — Isolated Zone Clock Set to Wrong Date

Scanner DB appears "fresh" by file `mtime`, yet actual creation timestamp is stale. **Action:** verify trusted time/config, signed DB creation evidence, and clock skew; never manually change system dates to PASS.

### Scenario 8 — Docker Archive Opened by Incompatible OCI Tool

`docker load` succeeds yet referrer tools cannot find the SBOM. **Action:** identify exact transport, image graph vs. evidence artifacts; import and verify signatures/SBOMs separately.

### Scenario 9 — Tag `:stable` Moved

At export, `stable` pointed to digest A; at import, upstream `stable` moved to B. **Action:** pin A from the release decision; never dynamically re-resolve tags when verifying an older batch.

### Scenario 10 — OCI Index Retains Only amd64

Destination runs arm64 nodes, yet transfer tool grabbed only the local platform. **Action:** export/copy all required platforms, compare OCI descriptors, and test image pulls on matching staging node pools.

### Scenario 11 — Child Manifests Present, Layer Blob Missing

Index digest matches, yet a referenced blob is absent from the archive. **Action:** reject incomplete graph, re-export, and check descriptor closure; never edit size/digest to force acceptance.

### Scenario 12 — Import Alters Manifest Media Type and Digest

Destination image runs, yet OCI digest differs from source. **Action:** HOLD, inspect conversion/recompression, never transfer old signatures onto the new digest; sign a new promotion attestation after policy validation.

### Scenario 13 — Signature Artifact Missing at Destination

Image copied with `skopeo copy --all`, yet registry referrers are missing. **Action:** remember `--all` handles multiarch, not automatically all OCI referrers; inventory and copy signatures/attestations per format/registry support.

### Scenario 14 — SBOM Bound to Digest A, Production Runs B

SBOM describes source image A; destination mapping is unverified. **Action:** do not treat the SBOM as covering B; generate verified mapping/re-scan or preserve exact OCI bytes to keep digests identical.

### Scenario 15 — "SBOM Exists" Yet Is Arbitrary JSON

`sbom.json` does not follow SPDX/CycloneDX schema and lacks subject binding. **Action:** reject mandatory gate, require standard scanner/evidence and signature binding.

### Scenario 16 — Scan Reports 0 Critical, DB 90 Days Old

**Action:** check freshness SLA and fresh CVE feeds; normally HOLD/RE-SCAN. Never declare an image "CVE-free" from outdated results.

### Scenario 17 — VEX `not_affected` Signed by Unauthorized Party

**Action:** reject exception. VEX requires a trusted producer, affected component/product identifier, justification, and policy reconciliation against SBOM/scan.

### Scenario 18 — Valid Provenance Signer, Unapproved Builder

Statement shows the build came from an outside workflow rather than the protected workflow. **Action:** reject per builder/source policy; never check signature alone.

### Scenario 19 — Source Commit Mismatches Change Ticket

Image signature is valid, yet provenance cites a different commit from the reviewed release. **Action:** HOLD, inspect CI provenance and approvals; never retroactively edit the ticket to match without change review.

### Scenario 20 — USB Contains `verify-helper.exe`

Sender suggests running the helper straight on the intake host to check the kit. **Action:** never execute untrusted tools; use verified destination-managed tooling.

### Scenario 21 — Archive Contains `../secrets`

Tar parser spots a path traversal entry. **Action:** quarantine/reject, never extract onto host, audit parser/sandbox; a valid archive hash does not make the entry safe.

### Scenario 22 — Media Seal Altered Yet Hashes Match

**Action:** custody policy may mandate HOLD even when bytes match, due to signs of unauthorized access or process deviation. Integrity and physical accountability are separate gates.

### Scenario 23 — Image Registry x509 Fails

Operator suggests `--tls-verify=false`. **Action:** fix CA/cert SANs/clock/internal DNS and trust chains; never break TLS across all image pulls.

### Scenario 24 — Registry 403 on Pull Permission

App Pod cannot pull approved image. **Action:** check Kubernetes `imagePullSecret` or node credential provider scope and repository RBAC; never grant registry admin.

### Scenario 25 — Deployment App Image Internal, Init Image External

Pod hits `ImagePullBackOff` when init container runs. **Action:** inventory/mirror all init, sidecar, admission/system images, and external runtime dependencies, not just the app image.

### Scenario 26 — Admission Webhook Checks Keyless Online per Pod Create

Webhook times out in the isolated zone, halting releases. **Action:** deploy an offline verifier/trust bundle/HA internal decision store; never switch to `failurePolicy=Ignore` without risk approval.

### Scenario 27 — Internal Registry Uses Mutable `approved` Tag

Someone with push rights overwrote the tag; Pods did not pin digests. **Action:** separate push/promote roles, audit, enable tag immutability, use `@sha256` images, and enforce approved-digest admission.

### Scenario 28 — Signing Key Compromised in CI Zone

Images have sat in the air gap for months. **Action:** transmit revocation/denylist updates over an authorized channel, audit promoted/running images and timestamp policies; do not merely block new batches.

### Scenario 29 — Rollback Tag Missing Blobs

Registry GC purged layers/attestations of the known-good release. **Action:** retain/back up complete OCI graphs + evidence and rehearse restores; never pull old builds from the Internet.

### Scenario 30 — Pod Ready Yet Security Impact Unresolved

Image imported and Pod running; backend allows reading other tenants' data. **Action:** air-gap supply-chain controls do not replace application authorization, RBAC, secrets, network segmentation, runtime hardening, and incident response.

### Quick Knowledge Quiz

1. Does a tar's SHA-256 prove a trustworthy builder? **No.**
2. Is an OCI index digest identical to a Docker tar digest? **Not necessarily; they hash different bytes.**
3. Are tags immutable by default? **No.**
4. Does `skopeo copy --all` automatically carry all signatures/SBOMs? **Never assume so.**
5. Must per-platform manifests/layers be kept when exporting multiarch? **Yes.**
6. Is a file named `sbom.json` sufficient as an SBOM? **No.**
7. Does provenance bind the subject digest? **Must verify per format.**
8. Can an offline verifier use keyless without bundles/trust roots? **Never assume so.**
9. Can an artifact with a valid signature under an unfamiliar key be deployed? **No, per signer allowlist.**
10. Does an inaccurate clock affect certificates/DB age? **Yes.**
11. Can an old CVE DB make a "no findings" scan misleading? **Yes.**
12. Can VEX from an untrusted party override CVEs? **No.**
13. Does signed source digest A directly verify destination digest B? **No.**
14. Does a matching tar hash make an archive extractor bug-free? **No.**
15. Does a data diode scan for malware automatically? **No.**
16. Can you run a helper from an unapproved USB to verify that USB? **No.**
17. Does an internal registry need TLS? **Yes, per threat model/policy.**
18. Does `imagePullPolicy: IfNotPresent` mean the image is signed? **No.**
19. Does Pod Ready prove the SBOM matches the digest? **No.**
20. Do revocations propagate across an air gap instantaneously? **No, an update channel is required.**

## 45. Learning Rubric and Evidence Report Template

### 45.1. Assessment Rubric

| Criterion | Meets expectations when | Fails when |
|---|---|---|
| Air-gap model | Accurately classifies physical/diode/restricted egress and documents data channels | Calls an Internet-less network invulnerable |
| Threat model | Identifies attackers, malicious media, CI compromise, registry drift | States only "Internet is blocked" |
| Hash integrity | Distinguishes file hashes from OCI manifest/index/layer digests | Treats tar checksum as image signature |
| Tag vs. digest | Resolves/pins immutable digests, distinguishes mutable tags | Assumes `:approved` always means identical bytes |
| Multiarch | Checks OCI index and per-platform manifests/layers | Exports only local amd64 and declares image complete |
| Transfer format | Distinguishes Docker archive, OCI layout, `oci-archive`, registry referrers | Assumes `docker load` handles every archive type |
| Signed manifest | File inventory has hashes/sizes and signed authority | Trusts plaintext checksum file on the same USB |
| Signer authorization | Verifies key/issuer/identity per policy | Trusts any public key provided by the media |
| Offline keyless | Understands bundles, Fulcio/Rekor trust/log proofs/timestamps per version | Enables online checks or skips verification |
| SBOM | SPDX/CycloneDX, coverage, and signed subject binding | Accepts `sbom.json` on filename alone |
| Provenance | Builder/source/commit/workflow/materials and subject identity | Trusts unsigned JSON string `builder=trusted` |
| Vulnerability freshness | DB snapshot/age/scanner version/VEX/exception policy | Reports "0 CVEs" from a stale DB |
| Chain of custody | Media serial/seal/authorized parties/time and immutable logs | Compares file sizes only |
| Quarantine | Parser limits, malware checks, no auto-exec, no traversal | Extracts tar directly onto host filesystem |
| Registry import | Staging, digest remapping, TLS/RBAC, referrer verification | Pushes straight to production using tags |
| Kubernetes | Internal digest refs for app/init/system, admission, and runtime evidence | Mirrors only app image and declares full air gap |
| Offline admission | Egress-free verifier, fail-closed per policy, and HA | Sets `Ignore` on all verification errors |
| Revocation | Update channel for trust/policy/CVEs and running-image audits | Assumes approvals/signers never change |
| Rollback | Stores digests/evidence, checks current trust/DB | Rolls back blindly to mutable `:previous` |
| Lab A/B | Models hash and inventory integrity properly | Claims digital signature verified from Python SHA-256 |
| Lab C/G | OCI graph closure and platform coverage | Drops per-platform layers/descriptors |
| Lab D/E | Signer policy and evidence subject consistency | Treats mock Boolean as valid signature |
| Lab F | Scan DB freshness logic and clock limits | Treats sample DB age as default policy |
| Lab H/I | Custody continuity and tar path risks, no extraction | Extracts untrusted payloads for a "quick look" |
| Lab J | HOLD on destination digest mismatch | Edits signed provenance |
| Lab K | Reads metadata in authorized namespace, leaks no Secrets | Requests `cluster-admin`, prints kubeconfigs/passwords |
| Lab L | Concludes REJECT when signer unauthorized | Overrides allowlist to pass gate |
| Report quality | Documents PASS/FAIL/NOT_EXECUTED, verified evidence, unknowns/owners | Fabricates production signature verification |

### 45.2. Learner Report Template

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Lesson: specialized-environments-006
Topic: Air-Gapped Environments and Transferring Images with Verifiable Evidence
Mode: synthetic fixtures / authorized disconnected training environment
No production media, registry or Kubernetes modifications: YES / NO

Air-gap topology:
  isolation model (physical/diode/restricted egress):
  approved ingress/egress and trust boundaries:
  transfer ID and intended environment:
  trusted time and offline update channel:

Source release:
  source repository + commit:
  protected builder identity and workflow:
  image source OCI index/manifest digest:
  required platforms and child manifests:
  approved release ticket and signer:
  image/scan/SBOM/provenance artifact versions:

Transfer kit:
  archive format and export tool/version:
  signed inventory and verified signer:
  artifact names/count/size/SHA-256:
  SBOM/provenance/scan/VEX file digests:
  keyless bundle/cert/log evidence if applicable:
  transfer media serial/seal/custody:

Offline intake:
  quarantine, scanner/parser versions:
  trust root fingerprint/policy version:
  crypto signature verification result:
  signer identity authorization result:
  OCI blob/manifest/index verification:
  SBOM/provenance subject match:
  CVE DB provider/snapshot age and risk findings:
  approvals and expiry:

Destination:
  internal registry URL/repository (no credentials):
  verified OCI destination digest:
  source-destination mapping attestation:
  required platforms/referrers present:
  image pull/admission/integration outcomes:
  approved rollback digest and retention:

Lab results:
  A file SHA-256: PASS / FAIL / NOT_EXECUTED
  B file-inventory hash matching fixture: PASS / FAIL / NOT_EXECUTED
  C synthetic OCI graph: PASS / FAIL / NOT_EXECUTED
  D authorized-signer policy fixture: PASS / FAIL / NOT_EXECUTED
  E SBOM/provenance subject fixture: PASS / FAIL / NOT_EXECUTED
  F vulnerability DB freshness: PASS / FAIL / NOT_EXECUTED
  G multiarch platform completeness: PASS / FAIL / NOT_EXECUTED
  H custody ledger consistency: PASS / FAIL / NOT_EXECUTED
  I tar path and entry checks: PASS / FAIL / NOT_EXECUTED
  J source/destination digest mapping: PASS / FAIL / NOT_EXECUTED
  K Kubernetes read-only inspection: PASS / FAIL / NOT_EXECUTED
  L signer-authorization tabletop: PASS / FAIL / NOT_EXECUTED

Decision and handoff:
  overall PASS / HOLD / REJECT / NOT_VERIFIED:
  reasons and residual risks:
  owner/reviewer/approver:
  exceptions with expiry:
  evidence retention location (access-controlled):
  next required action:
  what was NOT tested:
~~~

### 45.3. Confidential Data Excluded from Submissions

Never attach container registry passwords, token-bearing kubeconfigs, private signing keys, raw production Secrets, customer records, SSH keys, or media holding real data. Hashes, image references, builder identities, and logs may still be sensitive internal data; redact per organizational policy.

### 45.4. Lab Results Do Not Replace Content QA

A passing lab fixture proves only the illustrative code logic on synthetic data. **Subject-matter content QA, real signature verification, and production readiness are separate activities.** Never put `PRODUCTION_VERIFIED` into a report without evidence from authorized systems and approved toolchains.

### 45.5. Environment Cleanup

Labs A–J use in-memory Python data only. Lab K reads Kubernetes metadata only; Lab L is a tabletop exercise. Never delete registry repositories or cluster resources for cleanup. If your organization adds real labs in a separate sandbox, delete only owned/approved resources and retain audit evidence per policy.

## 46. References and Standards to Verify

OCI/Sigstore/Kubernetes tooling evolves across versions. Before deploying to production, check the **release documentation for the exact tool version**, container runtime/registry implementation, and organizational offline verification rules; general docs do not prove a feature is supported in your environment.

### 46.1. OCI Image/Distribution

1. [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec) — OCI image manifests, indexes, configs, layers, and OCI image layouts.
2. [OCI Image Layout Specification](https://github.com/opencontainers/image-spec/blob/main/image-layout.md) — `oci-layout`, `index.json`, `blobs/` directory structure.
3. [OCI Image Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — descriptors, config, and layers.
4. [OCI Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — multi-platform manifest/index descriptors.
5. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry API, manifest retrieval, and referrers compatibility by version.
6. [OCI Artifacts Guidance](https://github.com/opencontainers/image-spec/blob/main/artifacts-guidance.md) — artifacts and subject/referrers in the OCI ecosystem.
7. [Skopeo](https://github.com/containers/skopeo) — image copy/inspect, transports, and `--all`.
8. [containers/image transports](https://github.com/containers/image/blob/main/docs/containers-transports.5.md) — `docker://`, `docker-archive:`, `oci:`, `oci-archive:`.
9. [ORAS](https://oras.land/) — manipulating OCI artifacts and registry referrers per tooling/release.
10. [go-containerregistry / crane](https://github.com/google/go-containerregistry) — inspect/copy/registry operations.
11. [Docker image save](https://docs.docker.com/reference/cli/docker/image/save/) and [Docker image load](https://docs.docker.com/reference/cli/docker/image/load/) — Docker archive semantics.

### 46.2. Signatures, Trust, and Provenance

12. [Sigstore Documentation](https://docs.sigstore.dev/) — signing/verification models, keyless identities, and transparency.
13. [Cosign](https://github.com/sigstore/cosign) — image/blob signing, verification CLI, bundles, and version-specific flags.
14. [Sigstore protobuf specifications](https://github.com/sigstore/protobuf-specs) — bundle/signature material structures, version-dependent.
15. [Fulcio](https://github.com/sigstore/fulcio) — CA for short-lived code-signing certificates.
16. [Rekor](https://github.com/sigstore/rekor) — transparency log and log inclusion proofs.
17. [The Update Framework (TUF)](https://theupdateframework.io/) — trust metadata distribution and key rotation principles, applicable to threat-modeling updates.
18. [SLSA Supply Chain Security Framework](https://slsa.dev/) — build integrity levels/requirements.
19. [SLSA Provenance v1](https://slsa.dev/spec/v1.0/provenance) — builder/source/materials/subject attestation fields.
20. [in-toto](https://in-toto.io/) — software supply-chain attestations and provenance models.
21. [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final) — governing release artifacts, provenance, and software supply chains.

### 46.3. SBOM, Vulnerability, VEX

22. [SPDX](https://spdx.dev/) — software SBOM/metadata standard.
23. [CycloneDX](https://cyclonedx.org/) — SBOM format, dependencies, and security evidence.
24. [Syft](https://github.com/anchore/syft) — generating SBOMs from images/filesystems.
25. [Grype](https://github.com/anchore/grype) — vulnerability scanning and version-specific database management.
26. [Trivy](https://github.com/aquasecurity/trivy) — image scanning, SBOMs, and DB update workflows.
27. [CISA SBOM Resources](https://www.cisa.gov/sbom) — SBOM/VEX ecosystem guidance and vulnerability tracking lifecycle.

### 46.4. Kubernetes and Disconnected Environments

28. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image names, tags, digests, and image pull behavior.
29. [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — `imagePullSecrets`/credential handling.
30. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — validating Pod configs at admission.
31. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted.
32. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhooks, validation, failure policies, and side effects.
33. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — policy-as-code without requiring a custom webhook in certain use cases.
34. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identities and projected credentials.
35. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — network segmentation not provided automatically by an air gap.
36. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit policies/backends and evidence retention.
37. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — additional security controls.

### 46.5. How to Look Up Correctly Instead of Copying Commands Blindly

For a production transfer, explicitly document:

~~~text
OCI image/index spec and registry distribution features:
Source/export/import tool name + exact version:
Archive transport syntax verified in rehearsal:
OCI referrer/signature storage mode:
Cosign verifier release and offline bundle format:
Trust roots/fingerprints/issuer/identity policy:
SBOM and provenance schema versions:
Scanner DB format/version/freshness policy:
Kubernetes/CRI/internal registry versions:
Platform list and destination digest mapping:
Security approval, rollback, incident response and owners:
~~~

When official guide links change or an option disappears, **never** patch production scripts from memory; verify against source/release docs for the approved version and rehearse in staging first.

## 47. Summary: Moving the Image Is Not Yet Moving Trust

An air-gapped environment reduces network communication paths, yet does **not** automatically verify the bytes, identity, or policy compliance of received artifacts. To bring container images safely into an isolated zone, you must govern **both OCI contents and signed evidence plus the chain of custody across zones**.

Ten essential points:

1. **Draw the exact air-gap boundary:** physical isolation, data diodes, and restricted egress carry different intake paths and risks. Document all update and trust channels.
2. **Distinguish digests:** tar file hashes, OCI manifest/index digests, and blob hashes are separate objects; tags do not replace content identity.
3. **Transfer the complete OCI graph:** multiarch indexes, per-platform manifests, and blobs must be complete; signatures/SBOMs/provenance/referrers may require separate packaging/import.
4. **Create an authenticated inventory:** filenames/sizes/hashes protect integrity only when the manifest is signed by an authorized source and trust roots were distributed independently.
5. **Verify signatures and authorization offline:** public keys/cert chains/issuers/identities/timestamps/transparency evidence must satisfy policy; never use online fallbacks or trust media-supplied Booleans like `signatureValid`.
6. **Bind evidence to subjects:** SBOMs, SLSA/in-toto provenance, scans/VEX, and approvals must point to the exact OCI digest. When import alters digests, review and create signed promotion mappings/new attestations per policy.
7. **Maintain freshness and revocation:** CVE DBs, trust roots, signing keys, and approvals age and expire; lacking Internet does not make new risks disappear.
8. **Enforce quarantine and custody:** media/diode transfers require serial/seal checks, independent hashes, anti-malware/format validation, and bounded parsers; never run untrusted tools from media.
9. **Deploy via internal digests:** registry TLS/RBAC, staging→promotion, offline admission, node pulls, and mirroring all runtime/system dependencies; Pod Ready does not prove supply-chain verification PASSED.
10. **Close decisions with evidence:** export/import logs, OCI graph checks, crypto/identity/policy results, custody ledgers, scanner DB age, promotion/rollback records, and PASS/HOLD/REJECT reports matching verified boundaries.

In **DEVSECOPS_CONTAINER_SECURITY**, the final question is not **"Did the image file get into Kubernetes?"** but **"Were the exact OCI subject and all platforms transferred, who had authority to sign and approve, which SBOM/provenance/scans verified what and when, did the destination preserve or alter the digest, and do we hold sufficient offline evidence to block, revoke, audit, or roll back safely?"**
