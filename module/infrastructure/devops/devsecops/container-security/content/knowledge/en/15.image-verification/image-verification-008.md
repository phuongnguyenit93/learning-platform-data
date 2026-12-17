# Binding SBOMs and Scan Results to Signed Images

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security end-to-end across build, distribution, and workload execution: image design, vulnerability scanning, SBOMs, registries, Linux privilege limits, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Image Verification.  
> **Focus:** Binding **SBOMs**, **scan results**, **attestations**, and **image signatures** to the **exact same immutable artifact**, verifying evidence producer identity, applicability scope, validity window, and actual deployed state.  
> **Practice note:** `example.invalid` domains, `<...>` digests, and accounts in examples are placeholders only. Simulated policy configs must be translated into real system rules and tested prior to production rollout.

## 1. Story: A Signed Image Whose SBOM Belongs to the Previous Build

An API running on Kubernetes uses `registry.example.invalid/payments/api:stable`. The release pipeline runs three jobs:

1. Job A builds the image and tags it `stable`.
2. Job B generates an SBOM, scans for CVEs, and uploads reports.
3. Job C signs the image and deploys.

All jobs report `SUCCESS`. After a retry, the `stable` tag was updated from digest **D1** to **D2** between Jobs B and C. Consequently:

- The SBOM and scan report describe **D1**.
- The signature authenticates **D2**.
- Kubernetes pulls **D2**.
- The dashboard still joins all three by **tag `stable`** and concludes "image scanned and signed".

That is an **evidence binding** design flaw. There need not be any bug in the signing algorithm or scanner; the pipeline joined evidence **for different objects**.

An even riskier case: the SBOM describes D2 accurately, yet an untrusted PR job self-reported "0 CVEs" and signed with a key accepted by an overly broad policy. There the bytes match the right digest, yet **the issuer of the conclusion is untrusted**.

**Opening message:** A signed image, an existing SBOM, and a passing scan **are not enough**. Systems must verify **the same image digest, exact platform, exact evidence type, trusted person/tool issuer, exact timestamp, and exact policy**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish image signatures, SBOM documents, scan results, attestations, provenance, and VEX.
2. Explain why mutable tags cannot serve as evidence-joining keys; use OCI manifest/index digests.
3. Model an evidence graph from source/build → image digest → SBOM/scan → signatures/attestations → release → runtime.
4. Distinguish **signing an image** from **signing an assertion about an image**, and verify issuer/signer independently for each piece of evidence.
5. Understand in-toto Statements, predicates, and DSSE envelopes conceptually alongside OCI referrers/attachments.
6. Select verification checks for subject/digest, trust root, signer identity, predicate type, schema, freshness, and policy.
7. Handle multi-platform images with OCI indexes and child manifests.
8. Separate scan results at scan time from current runtime risk when CVE databases update.
9. Design release gates, admission policies, and runtime reconciliation handling missing/stale/untrusted evidence.
10. Practice simulated labs identifying scenarios where signatures pass yet evidence is wrong or missing.

## 2. From "Attached Files" to an "Auditable Chain of Evidence"

In naive pipelines, SBOMs and scan reports sit as JSON or CSV files in CI. Relying solely on filenames, tags, or build numbers allows evidence to be misbound to another artifact.

Example:

```text
Image tag: payments-api:stable
SBOM filename: sbom-stable.json
Scan report: scan-stable.json
Signature: image-signature
```

Names never reveal whether these files describe the **exact same image**.

A stronger model:

```text
Source commit S
   |
   +--> Trusted build run R
             |
             +--> Image digest D (OCI manifest/index)
                       |
                       +--> SBOM document: subject = D
                       |
                       +--> Vulnerability report: subject = D
                       |
                       +--> Image signature: signed subject = D
                       |
                       +--> Build provenance: subject = D
                       |
                       +--> Release approval: digest = D
                       |
                       +--> Pod/CRI actual image = D or approved child
```

An **evidence graph** has artifacts and records as nodes, and edges representing claims like "document X describes digest D" or "identity I signed claim T". Every edge must be verifiable, rather than trusting path names or tags.

### 2.1. Three Independent Verification Layers

| Layer | Question | Example Failure |
|---|---|---|
| **Identity / integrity** | Were the exact bytes of the subject signed/hashed? | Scan D1, deploy D2 |
| **Authenticity / trust** | Was the person/tool signing the evidence authorized to make that claim? | Untrusted PR self-signs a "pass" result |
| **Semantic / policy** | Does the evidence assert what we need to know, and is it still valid? | SBOM covers OS packages only, missing embedded JARs |

Signing JSON only guarantees **the JSON was not altered after signing** assuming keys and algorithms remain trusted; it does not guarantee the statements inside JSON are true.

## 3. Terminology That Must Be Kept Separate

| Concept | Meaning | Does Not Automatically Prove |
|---|---|---|
| **OCI image** | Content comprising manifest/index, config, and layers | Absence of malware |
| **Image digest** | Hash identifying bytes of manifest/index/blob | Who built it or whether release is permitted |
| **Tag** | Reference pointing to an image manifest/index | Immutability over time |
| **Image signature** | Signature authenticating an image subject under a scheme | That the image is free of CVEs |
| **SBOM** | Inventory of software components and relationships | That scanners checked all CVEs |
| **Scan result** | Findings per tool, ruleset, database, and timestamp | Absence of unknown vulnerabilities |
| **Attestation** | Structured statement about a subject, signed under a trusted mechanism | That all internal predicates are accurate |
| **Provenance** | Evidence of source, builder, workflow/materials | That runtime configuration is safe |
| **VEX** | Assertion of vulnerability exploitability status for a product | Authority to accept business risk |
| **Trust policy** | Rules accepting signers, subjects, predicates, and conditions | Active enforcement unless actually wired up |
| **Evidence freshness** | Evidence remains valid under current policy and threat data | That CVEs have never appeared |

### 3.1. Do Image Signatures and Attestations Serve the Same Purpose?

No.

- **Image signature:** an identity signs to confirm the artifact with digest D under signing policy.
- **SBOM attestation:** an identity/tool asserts "SBOM S describes image D" via a subject-bound statement.
- **Scan attestation:** an identity/tool asserts "image D was scanned with tool/database/policy X at time T with result Y".
- **Build provenance attestation:** a workflow/builder asserts "D was built from source/materials/config in run R".

They may share cryptographic infrastructure, yet **trust and roles** differ. A release signer does not necessarily hold authority to emit CVE findings or VEX `not_affected` claims.

### 3.2. "Signed" Does Not Mean "Approved"

If policy accepts any developer key, an attacker compromising a dev key can sign a malicious image and pass the gate. Always verify **allowed identity**, source/workflow, and repository/environment scope—not just `signature_valid: true`.

## 4. OCI Manifest, Image Index, Digest: Locking Subject Identity

A single-platform OCI image typically consists of a JSON manifest pointing to config and layers via descriptors and digests. For multi-platform builds, an OCI image index points to per-platform manifests.

```text
registry.example.invalid/team/api:release
                |
                v
         index@sha256:<INDEX>
             /            \
   amd64 manifest       arm64 manifest
   sha256:<AMD64>        sha256:<ARM64>
        |                     |
   config + layers      config + layers
```

### 4.1. Why Are Digests Better Than Tags?

Tag `release` can change whenever the registry permits. Digests address bytes via content addressing; if manifest/index bytes change, that object's digest must change per the hash function.

However:

- Digests **do not authenticate the publisher**. A malicious image also has a valid digest.
- The **index** digest and **child manifest** digests are not equal.
- When mirrors/imports/repacks transform manifests, digests can change; re-verify the new subject.
- Layer blob digests do not replace image manifest/index digests.
- Local OCI image IDs/config digests and remote manifest digests are distinct identifiers.

### 4.2. Example: A Tag Is a Name, Not a Stable Subject

```text
T1: api:stable → sha256:<D1>
T2: api:stable → sha256:<D2>

scan report tagged "stable" at T1
signature for "stable" resolved at T2
```

Valid conclusion requires:

```text
scan.subject == signature.subject == deployed.expectedDigest
```

For multi-arch images, adjust the rule to accept the index digest and child manifests belonging to **the same verified index**.

### 4.3. Does Digest Pinning Replace Vulnerability Remediation?

No. Pinning a digest prevents tag drift, yet an old digest still retains vulnerable code if present. When a CVE is fixed, the pipeline must build a new artifact, scan/sign the new digest, and roll out.

## 5. Multi-Architecture-Specific Issues

Suppose a release contains:

```text
Index I:
  linux/amd64 -> manifest A -> package libsample 1.4
  linux/arm64 -> manifest B -> package libsample 1.3
```

Scanning only `A` and signing `I` cannot prove `B` is vulnerability-free. A valid signature on index I proves the subject was signed, yet **provides no SBOM/scan coverage for all children** without explicit evidence.

### 5.1. Two Evidence Coverage Models

| Model | Usage | What Must Be Verified |
|---|---|---|
| Per-child SBOM/scan | A and B carry separate reports | Children A/B belong to signed index I; all required platforms covered |
| Aggregate SBOM/scan for index | One statement describes multiple platforms | Clear schema listing per-platform components, coverage, and I→A/B mapping |

Never assume `syft`, `grype`, or `trivy` automatically scans all platforms simply because a multi-arch tag was passed. Check flags/platforms, tool version, and output evidence.

### 5.2. What Should Admission Check?

Policy can require index I to be signed and all children across permitted platforms to carry valid SBOMs/scans; when a node pulls B, ensure B was checked. Implementations vary across registry/admission tools; avoid policies like "any SBOM exists on the index" when all-platform coverage is needed.

### 5.3. Runtime `imageID`

Kubernetes container status `imageID` may report a runtime-specific representation or the selected child digest. When reconciling, understand the difference between index digest, child manifest digest, and config digest; do not report drift solely because two strings differ.

## 6. What Does an SBOM Describe, and Where Are Its Limits?

A **Software Bill of Materials (SBOM)** is a structured inventory of components, versions, identifiers, dependencies, licenses, and relationships within the producer's detection capability.

Common formats:

- **SPDX:** ecosystem standard for specifying and exchanging software/component metadata.
- **CycloneDX:** BOM-oriented format supporting software components and rich metadata.
- **Syft JSON** or tool-native representations: convenient internally, often needing conversion to standard interchange formats per policy.

### 6.1. Minimum Traceability Fields in an SBOM

| Field | Why It Matters |
|---|---|
| Subject digest/platform | Proves which image the SBOM describes |
| Tool/version/producer | Identifies who generated the inventory and how |
| Creation timestamp | Correlates with build/scan/release |
| Package name/ecosystem | Avoids confusing OS packages with language packages |
| Full version/release | Matches vendor advisories and distro backports |
| purl/CPE where appropriate | Standardizes package identifiers |
| Package relationships | Distinguishes direct/transitive/static imports |
| File hashes/locations (if any) | Improves traceability of binaries and embedded deps |
| Coverage notes | Reveals components the tool could not observe |

### 6.2. Not Every SBOM Is "Complete"

A generator may:

- Detect `dpkg`/`rpm`/`apk` yet miss manually copied binaries.
- Read `package-lock.json` even when the runtime image omits a listed package.
- Fail to recognize statically linked libraries in Go/Rust/native binaries.
- Miss custom JARs, shaded dependencies, or runtime plugins.
- Skip builder stages or multi-platform children.
- Emit `purl`s lacking qualifiers needed to match distro/arch accurately.

**A signed SBOM does not prove a complete inventory.** Signatures protect identity and integrity of the statement; completeness requires coverage assessment and producer trust.

### 6.3. What Should the SBOM Describe?

For runtime release gates, prioritize generating SBOMs from the **final image digest intended for deployment**. Source SBOMs, build-stage SBOMs, or host/runtime SBOMs can supplement, provided each document clearly identifies its distinct subject.

## 7. What Are Scan Results, and Where Do Confusions Happen?

"Checks" span multiple categories:

- Vulnerability scanning (OS packages, language dependencies, binaries).
- Malware/signature/secret scanning across image layers.
- License/compliance checks.
- Misconfiguration checks on image config/Dockerfile.
- Security tests or policy evaluations.
- Provenance/build integrity checks.
- Runtime posture/admission checks (cannot be conflated automatically with image scans).

### 7.1. What a Trustworthy Scan Report Should Include

```text
scan.subjectDigest = D
scan.subjectPlatform = P (if needed)
scan.tool = name + version + config
scan.database = source + revision/timestamp
scan.startedAt / finishedAt
scan.findings = IDs + package evidence + affected/fixed status
scan.policy = rule set/version (if reporting pass/fail)
scan.producerIdentity = trusted scanner workflow
scan.resultStatus = success / partial / failed / unknown
```

This is a **suggested metadata model**, not a universal standard schema across all scanners.

### 7.2. Vulnerability Scans Are Not Equivalent to "SBOM + CVEs"

An SBOM lists packages; a scanner matches inventories and other signals against advisory databases. A package appearing in an SBOM is not automatically vulnerable; a package missed by an SBOM does not mean zero CVEs.

### 7.3. Scan `success` Differs from Scan `pass`

- **Execution success:** scanner ran cleanly, produced a report, and returned results.
- **Security policy pass:** report satisfies release thresholds.
- **No findings:** scanner detected zero findings within current scope/DB.

These three states can diverge. Exit code 0 merely from running cleanly does not imply vulnerability policy pass. A report that failed to download its database must never be interpreted as "zero vulnerabilities".

### 7.4. Never Reuse Old-Tag Scan Results to Validate a New Tag Target

If scanning targeted `repo:latest`, record the resolved digest at scan time and compare it against the signed digest. Storing only `scan-latest.json` is insufficient.

## 8. Image Signatures: Cryptographic Checks vs. Policy Checks

### 8.1. What Does a Signature Verify?

Under a compatible scheme, a signature proves the signer possessed/received a key/identity that signed a message bound to an image digest or statement. The verifier checks cryptographic signature and trust root/certificate/key.

Yet `signature cryptographically valid` alone does not answer:

- Is this signer **authorized to sign production releases**?
- Does the signature belong to the deployed image digest or another image?
- Do certificate/OIDC subjects match the right repo/branch/workflow?
- Was the signature created after key/identity compromise?
- Is the signature accepted under validity/revocation policies?
- Were SBOM/scans generated by distinct identities with appropriate authority?

### 8.2. Key-Based vs. Keyless

**Key-based signing:** uses protected private keys and distributes trusted public keys/certificates. Requires custody, rotation, separation of duties, and key-compromise response.

**Keyless/OIDC-based signing:** uses short-lived certificates bound to OIDC identities, trust roots, and transparency evidence per scheme. Policy must lock down issuer/subject/workflow/branch rather than trusting every identity from the same OIDC provider.

### 8.3. Signing the Image Does Not Replace Signing SBOMs/Scans

If an image digest is signed by the release signer while its SBOM report sits in an unprotected file lacking integrity/authenticity, an attacker can swap the file prior to the policy gate. Protect SBOMs/scans via signed attestations, ACL-protected immutable storage, scanner provenance, and subject verification; signed attestations are usually the cleanest cross-system interchange format.

## 9. Attestations: Subject-Bound Assertions with Evidence

An attestation is a verifiable statement about a subject: "image D was built by workflow X", "SBOM S applies to D", "scanned with tool Y on D at time T". In in-toto/Sigstore, a **Statement** packs `subject`, `predicateType`, and `predicate`, signed via DSSE or an equivalent mechanism.

```mermaid
flowchart LR
    IMG["OCI image digest D"]
    SBOM["SBOM predicate"]
    SCAN["Scan predicate"]
    PROV["Provenance predicate"]
    SBOMATT["Signed SBOM attestation"]
    SCANATT["Signed scan attestation"]
    PROVATT["Signed build attestation"]
    IMG -. "subject" .-> SBOMATT
    IMG -. "subject" .-> SCANATT
    IMG -. "subject" .-> PROVATT
    SBOM --> SBOMATT
    SCAN --> SCANATT
    PROV --> PROVATT
    RELEASE["Release/admission policy"] --> SBOMATT
    RELEASE --> SCANATT
    RELEASE --> PROVATT
```

### 9.1. What Is a "Statement Subject"?

In the in-toto Statement model, `subject` holds identifiers and digests of the attested artifacts. A statement can reference multiple subjects; policy must verify the **required subject matches the exact digest and scope**. Artifact names are informative, yet digests are the integrity keys to verify.

### 9.2. What Is a "Predicate"?

`predicate` holds the assertion body, while `predicateType` specifies schema/semantics. An SBOM predicate does not automatically function as a vulnerability scan result; each type needs its own parser/validator and policy.

### 9.3. What Is an "Envelope"?

DSSE (Dead Simple Signing Envelope) wraps payload and signatures in a format preventing payload-type confusion during verification. It does not mean consumers can skip schema, identity, and subject validation.

### 9.4. Must the Raw SBOM File Also Be Signed?

Systems can sign standalone SBOM documents, issue signed attestations embedding the SBOM, or issue attestations referencing an external SBOM's content hash/URI. What matters is an **unbroken hash/subject and authorization chain**:

- If the attestation embeds the SBOM, verify the signature on the statement and subject.
- If referencing an external SBOM, verify the downloaded SBOM's content digest.
- If attached in an OCI registry, verify subject digest and issuer identity.
- When converting formats, file hashes change; enforce transformation provenance and exact subjects.

## 10. Minimal in-toto Statement Example for Reading (Not a Standard Release Record)

The example below simulates a Statement structure to illustrate image binding. **It is not a release-ready attestation**, lacking a full SPDX SBOM or DSSE signature:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/api",
      "digest": {
        "sha256": "<64-hex-image-manifest-digest>"
      }
    }
  ],
  "predicateType": "https://spdx.dev/Document",
  "predicate": {
    "note": "LAB_PLACEHOLDER_NOT_AN_SPDX_DOCUMENT"
  }
}
```

### 10.1. Three Mandatory Checks

1. `subject.digest.sha256` equals the image manifest/index digest approved by release/policy.
2. `predicateType` is a type the verifier understands—never accept arbitrary predicates as valid SBOMs.
3. `predicate` satisfies the declared schema; the `note` placeholder above **is not a valid SPDX document**.

### 10.2. Why Is the Example Intentionally Incomplete?

For teaching, syntactically valid JSON does not equal a valid attestation. Real systems require trusted producers, valid schemas, signature envelopes, identity policies, subject binding, and timestamps/freshness.

### 10.3. Subject Digest vs. Document Digest

Never confuse the hash of the **image** with the hash of the **SBOM JSON**. Two objects have distinct bytes and hashes. To verify an SBOM downloaded from external storage, verify the file's own hash and its signed link to the image subject.

## 11. OCI Referrers: Attaching Evidence to Images in Registries

An OCI registry can store auxiliary artifacts referencing an image digest via **subject/referrers**. Artifacts like signatures, SBOMs, and attestations can be stored as OCI manifests whose `subject` points to the image, or via compatible fallback models.

```mermaid
flowchart TB
    Image["Image D (OCI manifest/index)"]
    Sig["Signature artifact"]
    Sbom["SBOM attestation artifact"]
    Vex["VEX artifact"]
    Scan["Scan result attestation artifact"]
    Image --> Sig
    Image --> Sbom
    Image --> Vex
    Image --> Scan
    Note["Referrer discovery must verify identity + subject + policy"]
    Sig --> Note
    Sbom --> Note
    Vex --> Note
    Scan --> Note
```

### 11.1. Referrer Exists ≠ Referrer Trusted

Any actor permitted to upload artifacts can push an attestation claiming "scan pass" without a trusted issuer's signature. Registries only aid **discovery** of subject-linked items; admission/release gates must verify identity, signature, type, and contents.

### 11.2. Do Not Trust Attestation Tag Names

Some tools fall back to tag-naming conventions when registries lack full referrers APIs. Those tags carry their own retention/mutability behaviors. Never discover by tag and trust raw bytes blindly; always verify exact subject/signature.

### 11.3. Artifacts Lost to Replication or GC

A registry may replicate image bytes while omitting referrers/signatures/SBOMs, or GC/retention may purge attestations under separate rules. Post-replication/promotion, verify **evidence remains discoverable and valid in the destination registry**, not solely that the image pulls.

### 11.4. Do Not Assume Every Registry Supports the Same API

OCI Distribution/Referrers APIs, media types, artifact manifests, indexes, and fallbacks vary by tool/vendor/version. Run compatibility tests against target registries before designing policies, and record subject identities and verification results rather than assuming one attach command works everywhere.

## 12. Signing SBOMs vs. Signing Scan Results: Two Different Assertions

| Object | Producer Assertion | Who Should Hold Issuance Rights? |
|---|---|---|
| Image signature | Image digest belongs to signed release | Protected release signer |
| SBOM attestation | Document inventories components of digest D | Trusted SBOM generator/CI job |
| Vulnerability scan attestation | D scanned per rules/DB/tool; findings and status | Trusted scanner job/service |
| Provenance | D built by declared workflow/source/materials | Trusted build system |
| VEX | Product D status is affected/not_affected/fixed with rationale | Vendor/product security authority |
| Approval record | D is permitted in environment E under policy P | Release approver/policy engine |

### 12.1. Separation of Duties

Never grant one unrestricted identity permission to build unreviewed source, sign scan passes, issue VEX `not_affected`, and approve production simultaneously. Even within one pipeline, enforce **distinct job identities, permissions, branch protections, and approval authorities**.

### 12.2. Signed False Statements

An attacker with signing rights can sign a forged scan report; signature verification passes, yet policy must still reject signers outside the scanner allowlist or reports missing required fields.

### 12.3. SBOMs Can Be Produced at Multiple Stages

- Source SBOM generated pre-build.
- Build SBOM listing materials/build dependencies.
- Runtime/final-image SBOM describing the released artifact.
- Post-deployment inventory observing actual digests and runtime packages where feasible.

If policy requires a final-image SBOM, a source-only SBOM is not equivalent. Preserve exact subjects and provenance for each.

## 13. Trust Roots, Identities, and Verification Separation

A model may look like:

```text
Protected builder identity  ---> signed provenance
SBOM job identity           ---> signed SBOM attestation
Scanner identity            ---> signed scan attestation
Release signer identity     ---> image signature
Security approver           ---> time-bound exception
Admission verifier          ---> evaluates all against image D
```

### 13.1. When Is a Signature Accepted?

Example conditions:

- Signature cryptographically valid against trusted key/certificate chain.
- Exact subject digest matches.
- Exact certificate/OIDC issuer matches.
- Signer identity matches repo, workflow, branch/tag, and environment.
- Timestamp/transparency evidence meets signing scheme and policy.
- Key is not revoked/compromised per policy at evaluation time.
- No non-allowlisted algorithms/media types used.

### 13.2. When Is a Scan Attestation Accepted?

In addition to verifying the signature:

- Producer is an approved scanner service, not an arbitrary developer.
- Scan report subject matches exact D/platform.
- Tool version/config and database freshness satisfy policy.
- No partial scan errors or unapproved ecosystem skips.
- Result schema valid and severity/CVE sources present.
- Ruleset/version approved for target environment.
- Exceptions, if present, are valid in scope, approver, and expiry.

### 13.3. Truth Cannot Be Decided by One Bit

A single `is_signed=true` boolean is insufficient. Replace it with an audited **policy decision**: signer identity, signature reference, subject digest, predicate verification, source timestamps, policy version, and rationale.

## 14. Evidence Graph and Digest-Based Release Systems

```mermaid
flowchart LR
    SRC["Source S"]
    CI["Protected build R"]
    D["Image digest D"]
    B["SBOM subject=D"]
    V["Scan subject=D"]
    P["Provenance subject=D"]
    S["Signature subject=D"]
    G["Policy gate"]
    REL["Release D"]
    RUN["Runtime D / child manifest"]
    SRC --> CI --> D
    D --> B --> G
    D --> V --> G
    CI --> P --> G
    D --> S --> G
    G -->|"PASS"| REL --> RUN
    G -->|"FAIL"| REJECT["Reject / investigate"]
```

### 14.1. Invariants to Enforce

- Registry image subject **equals** image signature subject.
- SBOM, scan, and provenance subjects point to **the same D** or transparently verified index/children coverage.
- Signatures/attestations were produced by **identities matching their respective roles**.
- Scan reports are not older than policy limits.
- D was checked and approved prior to release.
- Kubernetes deploys the exact release digest, not just a tag.
- Nodes run child manifests belonging to the evaluated index.
- On missing/invalid evidence, fail mode is explicit and audited.

### 14.2. Cross-Document Consistency Matters More Than Storage Location

SBOMs can live in registries, transparency logs, CI artifact stores, or external evidence repositories. What matters is being **retrievable, authenticatable, and bound via hash/signature/subject** during evaluation.

### 14.3. Versioning Documents and Policies Simultaneously

An SBOM created at T1, scan at T2, approval at T3. If the ruleset changes at T4, T3's decision does not stay valid forever. Release gates must track policy snapshots and re-evaluate when CVEs or registry trust shift.

## 15. Standard Pipeline: Build → Digest → SBOM → Scan → Attest → Sign → Promote

Recommended workflow:

1. **Select trusted source:** protected commit/tag, review status, builder identity, and materials.
2. **Build candidate:** embed no secrets; pin dependencies/base images per policy.
3. **Capture image digest D:** use immutable registry references; record index/child identities.
4. **Generate SBOM from D:** inventory OS/app packages, platform, producer, coverage.
5. **Scan D or D's SBOM:** check scanner database freshness, CVE sources, report schema.
6. **Evaluate findings:** CVSS/EPSS/KEV/context, VEX, and scoped/expiring exceptions.
7. **Issue attestations:** trusted jobs sign statements bound to exact D.
8. **Sign image:** protected signer signs exact D once release conditions pass.
9. **Promote:** transfer approved artifact/evidence to release registry; verify target digest.
10. **Admission/deploy:** verify signer, subject, SBOM/scan/policy, and Pod configuration.
11. **Runtime verification:** confirm nodes actually run D or approved children; continuous reassessment.

### 15.1. Order Is Not an Absolute Cryptographic Rule

A system may sign an image before scanning and sign an approval afterward. The invariant is **never releasing when evidence is missing** and binding all statements to the same subject. Never rely solely on "the sign job runs last" without a gate actually enforcing preconditions.

### 15.2. Never Reuse Scans When Rebuilds Change Bytes

Even if Dockerfile/repo revision stay identical, if base tag `latest` moved, a rebuild can produce D2. D1's scan **does not** apply to D2 even with identical source code. Result reuse is allowed only under proven equivalent-subject/coverage rules.

### 15.3. Missing Evidence Must Be a Distinct Status

Outcomes should distinguish:

- `PASS`: sufficient trusted evidence satisfies policy.
- `FAIL`: valid evidence violates policy.
- `UNKNOWN/MISSING`: absent or unverifiable.
- `STALE`: evidence exists yet expired or database misses freshness SLA.
- `ERROR`: verifier/tool/network failed to evaluate.

Never collapse `UNKNOWN` into "0 findings" or `PASS`.

## 16. Reference Tool Usage Examples

Commands illustrate interactions with **organization-approved registries and tools**; syntax varies by version. `example.invalid` references and digest placeholders cannot be run literally.

### 16.1. Inspecting Digest Information

```bash
docker buildx imagetools inspect \
  registry.example.invalid/team/api:release
```

Inspect manifest/index, platforms, and resolved digest. Other OCI tools like ORAS/Skopeo may be used per environment.

### 16.2. Generating an SBOM from a Digest

```bash
syft registry.example.invalid/team/api@sha256:<verified-digest> \
  -o spdx-json
```

Outputs must be protected and tagged with producer/subject metadata. Do not assume this command produces a **signed attestation** or complete inventory if tooling misses static binaries/platforms.

### 16.3. Vulnerability Scanning on the Same Digest

```bash
grype registry.example.invalid/team/api@sha256:<verified-digest>
# Or per approved tooling:
trivy image --scanners vuln \
  registry.example.invalid/team/api@sha256:<verified-digest>
```

Scanners differ in databases/configs; record tool version, DB revision, and full results. A `zero critical` report proves neither overall safety nor pass if policy checks other CVEs/KEV/coverage.

### 16.4. Verifying the Image Signature

```bash
# Key-based verification example; public.pem is a public key
# obtained via governed trust policy, never downloaded from the artifact.
cosign verify --key ./public.pem \
  registry.example.invalid/team/api@sha256:<verified-digest>
```

This illustrates one key-based verification path. In production, enforce policy for **trusted public keys/signer identities**, certificates/OIDC issuers, digests, and evidence. Keyless flows use different flags and must check identity; never pass `--insecure-ignore-tlog` or skip identity checks just to clear errors.

### 16.5. Verifying Attestations

Tools like Cosign offer `verify-attestation`, though flags for type, identity, trust material, and policy vary across versions/schemes. Therefore this lesson expresses a stable **verification contract** rather than pretending one CLI command stays valid forever:

```text
verify_attestation(
  subject_digest = D,
  predicate_type = expected_type,
  trusted_signer = "approved-sbom-producer",
  expected_platforms = [...],
  schema_valid = true,
  freshness_policy = approved_policy
)
```

This is conceptual pseudocode, **not** an executable command. When implementing, follow docs for your pinned tool version and write negative tests (wrong digest, wrong issuer, stale DB, missing predicate).

## 17. Tradeoffs: Generating SBOMs in the Builder vs. Scanning Final Images

Some build systems emit SBOMs during the build; other tools scan the final image filesystem post-build. Both help, with differing scopes.

| Stage | Strengths | Risks if Misused |
|---|---|---|
| Source dependency analysis | Sees manifests/lockfiles, transitive deps | Unclear which packages enter the runtime artifact |
| Build-time SBOM | Knows materials/toolchains and provenance | May include builder-only packages |
| Final image SBOM | Closest to actual deployed runtime bytes | May miss statically linked binaries when scanner lacks coverage |
| Runtime package inspection | Correlates actual components with image | May fail on distroless/read-only rootfs; runtime drift |

### 17.1. When Are Multiple SBOMs Needed?

- Multi-stage Dockerfiles: builder dependencies carry build-time risks distinct from runtime dependencies.
- Multi-platform releases: each child may carry different package versions.
- Statically linked binaries: need source/build provenance or binary analysis to uncover embedded libs.
- Plugin systems: dynamic dependencies loaded post-startup require separate inventory/supply-chain controls.

### 17.2. Minimum Conditions to Trust an SBOM Producer

The producer has verified source identity, tool version, config, trust boundaries, and inputs. Simply uploading syntactically valid SPDX does not make an arbitrary user a trusted SBOM issuer.

## 18. Scan Results in the Context of CVE, CVSS, EPSS, and KEV

A scan attestation records findings at time T, yet does not replace operational prioritization decisions.

### 18.1. Data Points to Distinguish

- **CVE ID:** vulnerability identifier.
- **CVSS score/vector:** technical severity/exploitability traits per framework version.
- **EPSS:** probability model forecasting exploitation likelihood over a window, updated daily.
- **KEV status:** catalog evidence of known active exploitation where recorded, not exhaustive of all exploits.
- **Fixed package status:** per vendor/advisory/distro backports.
- **Reachability/exposure:** is there an attack path to the vulnerable component in deployment?
- **Risk acceptance:** organizational decision with owner, scope, and expiration.

### 18.2. A "Passing" Scan Can Become Stale

On day T1 the scanner sees no CVE X; on day T2 a vendor publishes CVE X affecting a package inside D. D retains the same digest and signature, yet the **security assessment must be updated**.

### 18.3. Never Sign a "Permanently Safe" Conclusion

A signed scan report certifies a finding snapshot under point-in-time data/criteria; vulnerability knowledge is not immutable alongside the digest. Enforce freshness, monitor new CVEs, and rescan per policy.

## 19. VEX and Backported Patches: Scoping Down to Individual Images

VEX (Vulnerability Exploitability eXchange) states `affected`/`not_affected`/`fixed`/`under_investigation` status under supported models.

### 19.1. Why Is VEX Needed?

Image D contains a library flagged by a scanner for a CVE; the vendor confirms a backported patch or that the vulnerable function is absent from the binary with sufficient evidence. A `not_affected` or `fixed` statement explains the finding, **but must match the exact CVE, artifact D, package, and platform**.

### 19.2. VEX Does Not Replace Risk Acceptance

| Status | Meaning |
|---|---|
| `not_affected` | Artifact proven unaffected under stated conditions |
| `fixed` | Artifact contains verified remediation |
| `affected` | Vulnerability affects artifact |
| `under_investigation` | Insufficient evidence yet |
| **Mitigated** | Attack path/risk reduced, code may remain vulnerable |
| **Risk accepted** | Owner approves residual risk for a bounded term; code remains vulnerable |

A signed VEX `not_affected` from an untrusted developer is insufficient to bypass policy; require proper **authority and justification**, potentially with independent review.

### 19.3. Never Create Wildcard Exceptions

An exception for CVE X on `D/amd64` because an upstream fix breaks compatibility **does not** automatically apply to `D/arm64` or D2. Bind exceptions by subject, environment, owner, expiration, and mitigation constraints.

## 20. Must Scan Evidence Be Re-Signed When Databases Update?

You do not necessarily re-sign **the exact old report**; what is needed is a **fresh evaluation** against updated data and signing a new assertion for D if required by policy.

### 20.1. Three Lifetimes

1. **Artifact validity:** D's bytes do not change.
2. **Signature validity/trust:** signatures/keys/identities remain policy-compliant.
3. **Evidence freshness:** SBOM/scan/KEV/VEX remain valid for the current point in time.

A signed image can still be blocked when scans go stale, signers are revoked, or new CVEs emerge.

### 20.2. Example Timeline

```text
T0: build D + sign image
T1: create SBOM for D; vulnerability scan S1 for D
T2: release D with verified S1
T3: new advisory added to vulnerability database
T4: rescan D -> S2; S2 reports new Critical affected CVE
T5: policy re-evaluates D; create fix/mitigation plan
```

Here D's signature remains cryptographically valid while D no longer meets vulnerability policy. That is no contradiction; two pieces of evidence answer different questions.

### 20.3. Exception Expiry

An `approved` exception is valid only within its time window and subject/workload scope. Upon expiry, new releases are blocked and running workloads require runtime reconciliation; admission does not auto-delete running Pods on evidence changes.

## 21. Evidence Provenance: Did the Right Tool Generate the Scan?

Fraudulent scenario: an attacker controls a regular CI job and uploads `scan.json` containing:

```json
{
  "imageDigest": "sha256:<D>",
  "scanner": "trusted-scanner",
  "result": "PASS",
  "criticalFindings": 0
}
```

If policy reads JSON solely by filename, the attacker never needs to compromise the real scanner. Bind **scan outcomes to the scanner producer's identity** and verify how that job obtained D.

### 21.1. Trusted Scanner Service

- Job/workflow executes solely within an approved trust boundary.
- Reads digest D directly from registry/approved content store; never trusts mutable tag aliases.
- Scanner tool/container image itself is pinned and has provenance.
- Vulnerability database updates and integrity are protected.
- Untrusted PRs cannot alter config to ignore CVEs or narrow ecosystem coverage.
- Attestations signed by a dedicated scanner identity; protected jobs do not share developer keys.
- Log scan provenance, tool/DB revisions, errors, and completeness.

### 21.2. Guarding Against "Scanner Succeeded with Missing Data"

A scanner may lose connectivity, fail to fetch its vulnerability database, or skip a platform yet still exit cleanly with output. Gates must check scan completeness and execution status, not only `criticalCount=0`.

### 21.3. Reviewing Evidence Against Policy Version

Policies should log ruleset version, severity thresholds, exception details, and execution context. The same scan report may `PASS` in dev yet `FAIL` in prod; approvals bind to environment and policy, never a global label.

## 22. Release Policy: Turning Evidence into a Conditional Decision

A release gate does not merely ask "does an SBOM file exist?" or "is the image signed?" It enforces binding and policy constraints on image D.

### 22.1. Sample Production Requirements

| Control | PASS Condition | FAIL Example |
|---|---|---|
| Image subject | Digest D exists in approved repo | Mutable tag only |
| Signature | Valid signature on D, signer matches protected release identity | Valid signature from a PR key |
| Provenance | Subject D, permitted builder/source/branch | Build from fork/unprotected branch |
| SBOM | Valid signed attestation, subject D, right platform/coverage | SBOM for digest C |
| Vulnerability scan | Trusted scanner identity, compliant tool/DB/config | 90-day-old scan or missing DB |
| Risk evaluation | Findings meet policy or valid exception | Affected KEV left unresolved |
| VEX | Statement matches product/CVE/subject, authorized issuer | VEX lacking justification |
| Release approval | Independent, time-boxed authorization per environment | Developer self-approving every build |
| Deployment | Pod references D/approved child, approved registry | Pod uses `:latest` after tag shifted |
| Audit | Records subject, signers, policy version, decision/reason | Recording only boolean "pass" |

### 22.2. Explicit Conditional Policy Pseudocode

```yaml
# CONCEPTUAL MODEL, NOT EXECUTABLE OPA/KYVERNO YAML.
trusted_image_evidence_policy:
  environment: production
  image:
    require_registry_allowlist: true
    require_immutable_digest: true
    verify_index_and_required_platforms: true
  signatures:
    require_image_signature: true
    require_allowed_release_signer: true
    check_trust_root_and_identity: true
  provenance:
    require_protected_source_and_builder: true
    subject_must_match_image_digest: true
  sbom:
    required: true
    subject_must_match_image_digest: true
    require_trusted_producer: true
    require_schema_validation: true
    require_os_and_application_coverage: true
    require_platform_coverage: true
  scanning:
    required: true
    subject_must_match_image_digest: true
    require_trusted_scanner: true
    require_database_freshness: true
    require_completed_scan: true
    policy_ruleset: prod-vuln-policy
  exception:
    independent_approval: true
    exact_subject_environment_scope: true
    reject_expired_or_revoked: true
  release:
    deny_on_missing_or_unverifiable_evidence: true
    record_policy_version_and_decision: true
  runtime:
    check_actual_image_ids: true
    reassess_when_new_vulnerabilities_or_trust_events: true
```

Implement this policy using schemas/rules actually supported by your tooling, backed by unit tests and protected policy-engine identity. Illustrative YAML files **do not** enforce anything by themselves.

### 22.3. Do Not Concentrate All Authority on One Key

If a developer can modify SBOMs, attestations, approval files, and trust policies alike, compromising one developer account lets an attacker ship a malicious artifact and self-certify "PASS". Enforce separation of duties across protected workflows, approvers, and trust roots.

## 23. Decision Flow: Verifying Signatures, Evidence, and Policy in Order

```mermaid
flowchart TD
    D["Requested image digest D"]
    REG{"Registry/repo approved?"}
    SIG{"Image signature valid AND allowed signer?"}
    PROV{"Trusted provenance subject D?"}
    SBOM{"Signed SBOM subject/coverage OK?"}
    SCAN{"Trusted scan subject D and fresh?"}
    RISK{"Policy findings/exception valid?"}
    DEP{"Deployment/runtime identity matches D or child?"}
    OK["ALLOW / record decision"]
    NO["DENY / investigate"]
    D --> REG
    REG -->|"No"| NO
    REG -->|"Yes"| SIG
    SIG -->|"No / missing"| NO
    SIG -->|"Yes"| PROV
    PROV -->|"No / missing"| NO
    PROV -->|"Yes"| SBOM
    SBOM -->|"No / incomplete"| NO
    SBOM -->|"Yes"| SCAN
    SCAN -->|"No / stale / failed"| NO
    SCAN -->|"Yes"| RISK
    RISK -->|"No"| NO
    RISK -->|"Yes"| DEP
    DEP -->|"No / unknown"| NO
    DEP -->|"Yes"| OK
```

**Note:** Diagram steps are logical checks, not necessarily separate sequential API calls. Multiple pieces of evidence may be evaluated in parallel before deciding; what matters is never skipping a gate simply because an earlier check PASSED.

### 23.1. Classifying Failures for Proper Response

- **Cryptographic verification fail:** invalid signature, wrong trust root, non-allowlisted identity.
- **Subject mismatch:** valid evidence belonging to another digest.
- **Schema/predicate invalid:** readable JSON failing the declared type's schema.
- **Insufficient coverage:** scan missed required platform or package ecosystem.
- **Stale/expired:** outdated report, expired exception, or revoked trust.
- **Infrastructure unavailable:** registry/referrers, signer verification service, or evidence store unreachable.

Never map a network `ERROR` to `PASS` or `FAIL vulnerability`. Audits must preserve the exact failure category.

## 24. Kubernetes Admission and What Remains Unsolved

Kubernetes admission can enforce policies when creating/updating resources. However:

- Core Kubernetes **does not verify** OCI signatures, SBOM attestations, or scan reports by default.
- A validating/mutating webhook or policy engine must be configured with proper permissions/trust sources.
- Admission evaluates image references at **request time**, while kubelet pulls images later.
- Existing Pods are not automatically re-evaluated merely because a new scan report appeared in the registry.
- Workloads arrive through multiple resource controllers; ensure enforcement covers Pod templates, `initContainers`, sidecars, and ephemeral containers.
- Nodes pull index/child images and use local caches; track actual runtime image identities.

### 24.1. Policies at Pod Creation Time

Effective checks:

1. Allow only allowlisted registries/repositories.
2. Resolve/pin image digests or require PodSpecs to use protected digests already.
3. Verify release signer and subject D.
4. Verify protected builder/source provenance.
5. Verify signed SBOM/scan subject, freshness, and D/platform coverage.
6. Verify exceptions are unexpired and scoped to the workload/environment.
7. Log decision, policy version, and digest to audit.
8. Enforce Pod Security controls and least privilege independently of image trust.

### 24.2. Admission Is a Decision Point, Not a Scanner

When evidence is missing at admission, webhooks must never grab an arbitrary SBOM file from a Git repo and treat it as trusted. Enforce the same trust channels, signature/hash verification, and subject binding as in the release gate.

### 24.3. Runtime Reconciliation

A monitoring job/controller should compare **running Pod `imageID`s** against approved digests, scanner freshness, and trust events:

- Are any Pods running an old revoked digest?
- Did a new affected CVE appear post-release?
- Was a signing identity compromised, requiring review of all signed artifacts?
- Did an exception expire or a VEX justification become invalid?
- Did registry replication drop attestation references?
- Which nodes/regions have not yet rolled out a patched digest?

Admission never auto-terminates running Pods when CVE feeds change. Decisions to patch/restart/isolate require playbooks and accountable owners—never wipe out all production Pods on a transient DB glitch.

## 25. TOCTOU: Scanning One Digest, Signing or Pulling Another

```mermaid
sequenceDiagram
    participant CI as CI
    participant Reg as Registry
    participant Scan as Scanner
    participant Sign as Signer
    participant K8s as Kubernetes
    CI->>Reg: Push tag candidate => D1
    Scan->>Reg: Resolve candidate => D1
    Scan-->>CI: Report subject D1
    CI->>Reg: Push tag candidate => D2
    Sign->>Reg: Resolve candidate => D2
    Sign-->>CI: Signature subject D2
    K8s->>Reg: Pull candidate => D2
    Note over CI,K8s: Scan D1 != Sign D2; tag-only pipeline has trust binding flaw
```

### 25.1. Mitigating TOCTOU

- Build/push returns or resolves the digest and **freezes** it.
- Every downstream job takes immutable D as input; never re-resolve tags to pick subjects.
- On rebuild, produce a new D and re-run required checks.
- Attest/sign exact D without assuming "the tag probably didn't move".
- Promotion accepts only D with complete evidence; publishers cannot swap subjects.
- Deploy by D and verify runtime `imageID`/platform.
- Enable protected tags/immutable release repositories where supported, though **digest binding remains the foundational layer**.

### 25.2. One Source Commit Can Produce Multiple Digests

Builds without pinned base/dependencies, timestamps, compiler flags, or platforms can yield different digests from the same commit. Never use a Git SHA alone as an evidence key in place of an image digest. Provenance explains **how D was created**.

## 26. Mirrors, Copies, and OCI Referrers: Keeping Links Intact Across Distribution

Images and evidence may traverse multiple registries or regions:

```text
build registry -> staging registry -> production registry -> DR mirror
      D_build         D_stage            D_prod            D_dr
```

### 26.1. When Digests Stay Unchanged

If OCI manifest/index bytes copy verbatim, the digest stays identical. Still check:

- Were referrers/signature/attestation artifacts copied?
- Can the destination discover them by subject?
- Do AuthZ/trust policies permit reading that evidence?
- Do scanner freshness and signer identity still satisfy policy?
- Did storage/GC purge evidence artifacts?

### 26.2. When Digests Change

A copy tool may alter media types, manifest serialization, or convert formats. Then the digest changes, so evidence for source subject D **does not automatically apply to destination D**. Verify source↔destination mappings, re-attest/re-sign where required, and keep transformation provenance.

### 26.3. Referrer Loss

When the production registry lacks SBOM attestations yet the image pulls fine, policy must flag `MISSING_EVIDENCE` rather than assuming the SBOM was "intentionally removed and unnecessary". Investigate replication/referrer support, fallback tags, and retention lifecycles.

### 26.4. Never Forge Signature Copies

Re-signing destination D with a broad-permission job without verifying content/source is a governance failure. When re-signing, the job must verify source and destination Ds, provenance, and fresh approvals per policy.

## 27. Freshness, Validity Windows, and Shifting Vulnerability Data

### 27.1. Three Distinct Clocks

| Clock | When Does It Change? | Risk If Ignored |
|---|---|---|
| Image digest | Only when manifest/index bytes change | Joining wrong artifacts |
| Signature/trust state | On signing, key rotation/revocation, policy edits | Trusting a compromised signer |
| Scanner/advisory DB | Daily or per vendor feed/version | Missing new CVEs even when image hasn't changed |
| Exception expiry | On review/renewal/revocation | Indefinite policy bypass |
| Deployment state | On rollout/rollback/scale/new nodes | Old image keeps running post-patch |

### 27.2. Freshness Policy

Policies can mandate reports generated within a risk-tier-defined window from an advisory DB meeting SLA and free of execution failures. No single day count fits all environments; base thresholds on risk, regulation, threat/KEV activity, and scanning capacity.

### 27.3. Rescanning D Does Not Always Require Rebuilding D

When new advisories drop, image D can be rescanned to emit a new signed scan attestation S2 for D and re-evaluated. If affected findings require patching, build D2 and generate SBOM/scan/signature/provenance for D2. Never fabricate "fresh scans" by altering S1's timestamp.

### 27.4. Multiple Attestations for the Same Subject

D may hold multiple scan reports from T1, T2, or different scanners. Policy must pick authoritative reports by producer, type, timestamp, and ruleset. Never pick whichever report has the fewest findings just to pass; never trust a newer report from an untrusted issuer.

## 28. Fail-Closed, Fail-Open, and Resilience

A production gate should normally **never** default to `ALLOW` when signatures/SBOMs/scans are missing or verification errors occur. However, availability engineering must prevent cascading outages.

### 28.1. Handling Modes

- **Block new releases:** when evidence is invalid, missing, or expired.
- **Quarantine pending review:** when issuer/tool/database status is unclear.
- **Controlled emergency override:** independent approval, exact digest/workload scope, time-boxed, audited, and monitored.
- **Existing workload response:** risk-based reconciliation; never wipe out all running Pods on an evidence store outage.
- **Cache verified decisions:** only with strict TTLs, subject/policy versioning, and invalidation rules.

### 28.2. Avoid "File Exists Equals Bypass"

```text
BAD:
if exists("sbom.json") and exists("scan.json"):
    allow_release()

BETTER (conceptual):
if verify_subject(D)
   and verify_trusted_image_signature(D)
   and verify_trusted_sbom_attestation(D)
   and verify_trusted_scan_attestation(D)
   and evaluate_current_risk_policy(D)
   and verify_approvals(D):
    allow_release()
```

This is conceptual pseudocode, not runnable directly. Handle timeouts/errors/missing/partial cases deliberately.

### 28.3. Resilience of the Evidence System

- Multi-AZ/multi-replica deployments per policy.
- Signed cached attestations, subject digests, and verified decisions with TTLs.
- Tested DR registry release paths.
- Chaos/failure testing for token services, OCI referrers, and evidence stores.
- Retained known-good release digests and rollback plans.
- Preserved audit logs and least-privilege read permissions.

## 29. Combining Least Privilege, Secret Hygiene, and Scanner/Signer Protection

Attestation security is inseparable from CI/CD security.

### 29.1. Signer Keys

For key-based signing, private keys must not reside in Dockerfiles, Git, shared runner disks, or CI logs. Use KMS/HSM or secret managers/credential services suited to your architecture, with scoped key usage, protected workflows, and rotation.

### 29.2. Scanners Hold Read Access, Not Publisher Rights

Scanners need pull access to artifacts and permission to upload **scan attestations**, yet should lack push rights to production images/tags unless architecturally required and controlled. If a scanner account is compromised, attackers might forge false attestations; identity scoping and independent approvals contain blast radius.

### 29.3. Untrusted Pull Requests

Never grant release signing credentials, production registry push, or attestation publisher identities to fork/untrusted PRs. Build scripts can run commands from untrusted dependencies, leaking CI secrets if secrets are exposed before trust boundaries are enforced.

### 29.4. Registry ACLs and Referrer Rights

Permission to push referrer artifacts can differ from tag/repo push rights depending on registry implementation. Verify whether an actor with a pull-only token can **publish attestations where policy reads them**; if so, rely strictly on signature/issuer policies rather than storage location trust.

### 29.5. Never Log Unnecessary Sensitive Payloads

SBOMs can reveal internal package names; scan reports can reveal paths and CVE inventories; OIDC tokens, signing material, and presigned URLs are secrets. Audits should store hashes/IDs without printing tokens/private keys.

## 30. Signer Revocation, Trust Root Changes, and Signed Evidence Handling

A valid digest signature loses trust if the signer/key is compromised.

### 30.1. Questions When a Signer Is Exposed

- Which keys/identities are affected?
- Which image digests were signed by that identity?
- Did signed SBOM/scan/provenance attestations share the same key?
- Could the attacker push artifacts/tags or edit trust policies?
- Is there transparency log/audit evidence predating compromise?
- Where are affected workloads currently running?

### 30.2. Planned Key Rotation

Execute smooth trust transitions: add new trust root/key to verifiers, switch signer, validate verification, then retire old keys by deadline. **Never allow old keys to stay valid forever**, and never assume signatures created beforehand are malicious without evidence; apply time-scoped trust policies.

### 30.3. Compromise Incidents

If a private signer key leaks, stop trusting attestations signed by that key even if cryptographic math still passes. Conduct threat analysis, revoke/disable the key, update verifier trust, quarantine artifacts, and re-attest/re-sign via trusted processes where appropriate.

### 30.4. Attestation Producer Distinct from Image Signer

If a scanner identity is compromised while the release signer remains clean, you may only need to **rescan and re-sign scan assertions** without rebuilding every image. If the image publisher was compromised or bytes are untrusted, rebuild and rotate keys. Never apply one blanket response to every incident type.

## 31. Audit Evidence: What to Retain to Prove the Chain of Trust

| Record | Critical Fields | Never Store |
|---|---|---|
| Build | Source commit, workflow, builder identity, run ID | Raw CI secrets |
| Image | Repo, index/child digest, media type, platform | Passwords baked in layers |
| SBOM | Subject digest, format/tool/version, hash, signer, creation time | Private registry tokens |
| Scan | Subject, scanner identity, DB revision/time, findings, ruleset, status | Unredacted credentials |
| Provenance | Builder/source/materials, subject, issuer, signature | Sensitive env dumps |
| Image signature | Subject, signer identity, certificate/key refs, verification outcome | Private signing key |
| Approval | Approver, policy version, conditions, time, expiry | Unnecessary PII/secrets |
| Release | Old/new digests, destination registry, promotion mapping | Storage presigned URLs |
| Deployment | Namespace, workload, Pod UID, runtime `imageID`, platform | Mounted secret values |
| Incident | Timeline, affected digests/keys, revocation and containment | Unrestricted forensic raw data |

### 31.1. Auditable Chain to Correlate

```text
Commit S
  -> trusted build R
  -> image D
  -> SBOM hash B / attestation issuer I_sbom
  -> scan result V / issuer I_scan / database T
  -> image signature issuer I_release
  -> promotion P / target digest D_target
  -> Pod U / imageID D_runtime
```

If `D_target` differs from D due to manifest conversion, require an authorized transformation link. If Pod runtime `imageID` reports only a config hash, use registry/CRI metadata to map accurately rather than baseless string matching.

### 31.2. Prevent Silent Tampering of Audit Records

Publishers must never be able to quietly alter scan results/approvals or erase history. Design immutable/append-only logs, strict ACLs, retention rules, and independent audit reviews as required.

## 32. Troubleshooting: Why Does a Validly Signed Image Still Get Blocked?

| Symptom | Hypothesis | Checks |
|---|---|---|
| Image signature valid, SBOM missing | Referrer unpublished / dropped during replication | Registry referrer discovery, subject, artifact presence |
| SBOM signed yet subject mismatch | Scanned tag differed from release digest | Compare immutable digests in statements |
| SBOM present yet parse fails | Wrong `predicateType`/schema, placeholder payload | Validate schema/format/version |
| Scan shows "0 CVEs" yet gate fails | Stale DB, partial scan, missing coverage | Tool/DB status and policy thresholds |
| Keyless cert valid yet signer disallowed | Wrong OIDC issuer/subject/branch | Identity allowlist/workflow policy |
| Index signed, ARM64 fails | Missing SBOM/scan for ARM64 child | Index→child mapping, platform coverage |
| Manifest digest changed during mirror | Media-type/serialization conversion | Verify source/target digests, re-attest |
| Referrer artifacts disappeared | Registry unsupported or purged by GC/retention | Compatibility/fallback tags and retention |
| New scan report exists yet policy picks old one | Wrong evidence selection precedence | Producer/version/freshness ordering |
| VEX `not_affected` rejected | Mismatched issuer/justification/subject | VEX trust + applicability |
| Exception expired | Gate disallows expired bypass | Owner, expiry, fresh approval or fix |
| Signature verify fails after key rotation | Trust root not yet rolled out | Key set/cert trust and timestamps |
| Kubelet pulls D yet `imageID` looks different | Index/child/config digest distinction | Normalize platform/runtime identity |
| Build succeeded yet admission fails | Protected signer hasn't attested/approved yet | Workflow completion, referrers, ruleset |
| Registry 5xx fetching attestation | Storage/auth/network outage | Evidence store health; no blanket bypass |
| Running Pods still use vulnerable D | Gate only evaluates new workloads | Runtime reconciliation and rollout |

### 32.1. Classifying Failures by Layer

1. **Reference:** are registry/repo/tag/digest accurate?
2. **Distribution:** are manifests/referrers/blobs discoverable/fetchable with proper ACLs?
3. **Cryptography:** are signatures/envelopes/trust roots valid?
4. **Identity:** are signers/producers authorized under policy?
5. **Subject:** do SBOM/scan/provenance all refer to D?
6. **Semantics:** are predicate schemas, completeness, rulesets, and DB freshness valid?
7. **Deployment:** are Pods/nodes running D/approved children?
8. **Lifecycle:** did key trust, exceptions, or new CVE DBs change the decision?

Never "resolve" errors by disabling all verification or swapping read-only tokens for registry admin credentials.

## 33. Case Study 1 — SBOM Belongs to D1 While Signed Image Is D2

**Context:** Scan job reads `api:stable` at T1 and generates SBOM+report for D1. Signing job runs after the tag moved to D2.

### Analysis

- The SBOM producer can be completely trustworthy.
- The scan report can be completely accurate for D1.
- D2's image signature can be valid.
- Joining all three by tag breaks **subject equality**.

### Actions

1. Record exact digests D1/D2 at every phase.
2. Block promotion of D2 while signed SBOM/scan for D2 are absent.
3. Generate fresh evidence for D2, or revert release to D1 under proper policy.
4. Switch pipeline inputs to immutable digests and lock/manifest metadata.
5. Verify Kubernetes runtime digests post-rollout.

**Takeaway:** Valid individual component proofs do not guarantee valid **binding across proofs**.

## 34. Case Study 2 — Attestation Signed by an Untrusted Job

**Context:** An untrusted PR holds permission to upload a signed attestation self-declaring `scan=PASS` without permission to invoke the protected scanner.

### Analysis

The attestation signature passes against the PR signer's public key, yet policy grants that issuer zero authority to issue production security assessments.

### Remediation

- Separate scanner attestation producers from protected signing roles.
- Check OIDC subject/branch/workflow/issuer.
- Pull target images directly by exact registry digest in the scanner rather than trusting PR-generated files.
- Validate schemas/coverage/database freshness.
- Require **approved scanner identities** and independent release approvals in policy.

**Takeaway:** Cryptographic validity is not organizational authority.

## 35. Case Study 3 — Image Index Validly Signed, ARM64 Unscanned

**Context:** Multi-platform image has index I, child A (`amd64`), and child B (`arm64`). Pipeline scans only A and attaches one SBOM to I.

### Assessment

- Signing I can be completely valid.
- An SBOM exists for A.
- You cannot infer B shares the same dependencies/CVE status.
- Pods on arm64 nodes pull B, potentially carrying vulnerable packages.

### Remediation

1. Enumerate index children and platforms.
2. Generate inventory/scans for B, or an aggregate report proving B coverage.
3. Bind per-platform evidence subjects with verified links to I.
4. Update policy to require all supported platforms.
5. Check real `imageID`s across multi-arch clusters.

## 36. Case Study 4 — Passing Scan Becomes Stale Due to New Advisory

**Context:** D and its image signature stay unchanged. A new CVE is disclosed post-scan affecting a library inside D.

### Response

- Re-run the scanner or re-evaluate D's SBOM against the new database per policy.
- Record new scan S2 with exact subject D, scanner identity, and timestamp.
- If affected and high priority, apply mitigation/patch and build D2.
- Never merely update S1's timestamp.
- Runtime reconciliation identifies Pods still running D.
- D's signature may stay cryptographically valid while release policy decides D can no longer continue running.

## 37. Case Study 5 — Mirror Has the Image Yet Lost Referrers

**Context:** Production mirror registry holds manifest D yet failed to replicate SBOM/scan attestations or referrer discovery required by tooling.

### Symptom

Nodes pull the image cleanly; admission checking SBOMs on the destination registry fails with `MISSING_EVIDENCE`.

### Actions

- Check registry version/referrers API and fallback tag compatibility.
- Verify replication policies include OCI artifacts/evidence.
- Verify identity and subject on copied attestations—never trust them merely for sitting in the target registry.
- If manifests transformed and digests changed, perform provenance/re-attestation for destination subjects.
- Run negative tests: copied images missing referrers must fail the gate per policy.
- Never enable permanent bypasses to hide replication gaps.

## 38. Case Study 6 — Signing Identity Compromised While Scan Producer Remains Trusted

**Context:** Release signing key is suspected compromised, while independent scanner keys/workflows remain clean; multiple production images carry the old key's signature.

### Separating Decisions

- Block/trace any unauthorized release-image signings.
- Audit all digests signed by the affected signer.
- Check provenance and source, cross-referencing independent scan/SBOM issuers.
- Re-sign verified artifacts with a new identity **only if bytes are proven trustworthy**.
- Rebuild artifacts suspected of source/builder compromise.
- Roll out verifier trust updates, runtime inventory checks, and audits.
- Never assume "since SBOM passed, we can ignore signer compromise".

### Case Summary

An incident can compromise **one branch of the evidence graph** without automatically invalidating every other branch. Incident response must distinguish evidence types and compromised key/identity scope.

## 39. Lab A — Correlating SBOM, Scan, and Signature by Digest

> **Lab type:** Offline analysis using synthetic data; requires no registry or real signing keys.

### 39.1. Given Data

```text
Repository: registry.example.invalid/team/orders

09:00 tag release-candidate -> index D1
09:03 SBOM generated: subject D1, producer trusted-sbom-v2
09:04 Scanner report: subject D1, producer trusted-scanner-v4
09:06 tag release-candidate -> index D2
09:07 Image signature: subject D2, signer protected-release
09:08 Deployment: orders@sha256:<D2>
```

### 39.2. Tasks

1. Identify which artifact is signed and running.
2. List evidence that actually describes D2.
3. Choose `PASS`, `FAIL`, or `MISSING/UNKNOWN` under a policy requiring signed SBOM + signed scan for D2.
4. Pinpoint the TOCTOU flaw.
5. Fix the pipeline sequence and identify the correlation key.
6. If D1 and D2 were built from the exact same commit, may D1's SBOM/scan be reused?
7. Explain how to audit D1/D2 to trace why the tag changed.

### 39.3. Answers

- D2 was signed and deployed; SBOM/scan describe only D1.
- D2 cannot PASS; evidence for D2 is **missing or mismatched**, requiring regeneration/verification.
- TOCTOU occurred when resolving `release-candidate` between scanning and signing.
- Pass D from build output as an immutable input; use tags only for display.
- Identical commits do not guarantee identical manifest bytes/dependencies.
- Log tag-update actor, old/new digests, CI run IDs, and approvals.

**Passing criterion:** learners never use "all jobs succeeded" as sufficient grounds for acceptance.

## 40. Lab B — Reading an in-toto Statement and Determining Valid Evidence

### 40.1. Scenario

A JSON file arrives at the release gate:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/orders",
      "digest": {"sha256": "<D1>"}
    }
  ],
  "predicateType": "https://spdx.dev/Document",
  "predicate": {
    "note": "THIS_IS_NOT_A_VALID_SPDX_DOCUMENT"
  }
}
```

This is demo data unsuitable for production.

### 40.2. Tasks

- Explain `_type`, `subject`, `predicateType`, and `predicate`.
- Identify which image digest is referenced.
- If deployment runs D2, what is the status?
- Does valid JSON syntax mean valid SPDX schema?
- Can a Statement without a DSSE signature count as a signed attestation?
- If signed by an untrusted PR, does it PASS?
- If referencing an external SBOM URL, how must file integrity be checked?

### 40.3. Answers

- Subject D1 differs from D2 → mismatch.
- Predicate containing only `note` is not a valid SPDX document → schema fail.
- A bare Statement proves no authenticity.
- A valid signature from an unauthorized issuer remains insufficient.
- External references require verified content hashes/links to D and producer trust.
- Never overwrite subject D1 with D2 to "fix" an attestation; generate real evidence from artifact D2.

## 41. Lab C — Valid Signature Yet Unauthorized Identity

**Simulated trust policy model:**

```text
Expected image signer:
  issuer: trusted-ci-oidc
  subject: release-workflow/team-orders/main
Expected SBOM producer:
  subject: sbom-workflow/team-orders
Expected scanner producer:
  subject: secscan-service/prod
Expected build provenance:
  source repo: approved/orders
  protected branch: main
```

### 41.1. Test Cases

| Case | Image Signature | SBOM Producer | Scan Producer | Expected |
|---|---|---|---|---|
| A | Right signer | Right | Right | Proceed to evaluate subject/policy |
| B | Valid signature from dev-fork | Right | Right | Deny signer |
| C | Right signer | Developer self-declared SBOM | Right | Deny SBOM producer |
| D | Right signer | Right | Untrusted PR scanner | Deny scan producer |
| E | Right signer | Right | Right yet subject `D_old` | Deny subject mismatch |
| F | Right signer | Right | Right yet stale database | Deny/hold per policy |
| G | Right signer | Right | Right yet missing arm64 | Deny/hold multi-arch coverage |

### 41.2. Questions

- Why can't policy be replaced by `signature_valid=true`?
- Which trust roots must be protected?
- How does signing key rotation affect verification conditions?
- Should scanners be allowed to sign release images?
- Should release signers self-issue VEX `not_affected` claims?

### 41.3. Answers

Cryptographic validity confirms only that a signature matches an identity/key, without granting authority. Key/cert trust roots, OIDC issuers/subjects, workflows, and policy stores require protection. Separate roles and verify source, schema, subject, and timing metadata.

## 42. Lab D — Checking Multi-Platform Coverage

### 42.1. Dataset

```text
OCI index: I
  linux/amd64: child A
  linux/arm64: child B
  linux/ppc64le: child C

Image signature: subject I, approved signer
SBOM #1: subject A, OS+application packages
Scan #1: subject A, DB fresh
SBOM #2: subject B, OS packages only
Scan #2: subject B, DB fresh
No SBOM/scan for C
Deployment: linux/amd64 and linux/arm64 nodes
Release policy: all supported platforms must have complete coverage
```

### 42.2. Tasks

1. Identify coverage gaps in B and C.
2. Assess whether A passed scan/platform checks.
3. If C is not deployed yet remains inside index I, must it be evaluated?
4. Can signing index I substitute for all SBOMs?
5. How do you verify child B belongs to I?
6. If runtime `imageID` reports B, how should mapping be normalized?

### 42.3. Answers

- A has evidence within the prompt's scope, yet still requires complete signer/schema/policy checks.
- B lacks app-package coverage.
- C lacks both; if policy requires **all supported platforms in the release**, evaluate C or remove it from the release index / document explicit coverage policy.
- Index I's signature does not replace per-child coverage.
- Inspect OCI index descriptors to link I→B and match digests.
- Runtime tools may report child manifest/config digests; use verified mapping rather than naive text comparisons.

## 43. Lab E — Evaluating Scan Freshness and CVE Database Updates

### 43.1. Synthetic Data

```text
Image D built at T0, image signed at T1.
SBOM D generated at T1.
Scan S1 D:
  scanner: trusted-scanner
  database_version: db-001
  time: T1
  result: PASS

At T2 = T1 + 21 days:
  advisory database db-002 announces CVE-X
  CVE-X affects library in SBOM D.
Production policy:
  scan freshness <= 7 days
```

### 43.2. Questions

- Does the new CVE database alter image D's signature?
- Does S1 still satisfy policy at T2?
- Must D be rebuilt immediately to get scan report S2, or can D be rescanned?
- If S2 detects an affected CVE that cannot be patched immediately, what is needed?
- If VEX claims `not_affected` without a trusted issuer, can it bypass the gate?
- Should S1 be deleted from audit history?

### 43.3. Answers

Image bytes/digest and signature do not change automatically. S1 is stale under policy. You can **rescan D** against the new database and produce a signed scan attestation S2; if affected findings require remediation/mitigation/exceptions per policy, build D2 when patched. VEX requires subject/issuer/justification. Retain both S1 and S2 to document continuous re-evaluation.

## 44. Lab F — Building a Policy Test Matrix for a Release Gate

### 44.1. Simulated Policy Conditions

- Image digest D is approved.
- Signer `release-workflow` must be valid.
- SBOM signed by `sbom-workflow`, schema valid.
- Scan signed by `security-scanner`, complete and fresh.
- All required platforms covered.
- Vulnerability policy not violated; exceptions independently approved, scoped, and unexpired.
- Provenance ties to protected source branch.
- Subjects across all evidence match D or a transparent child mapping.

### 44.2. Ten Test Cases

| Case | Failure Condition | Expected Policy Action |
|---|---|---|
| 1 | All checks valid | ALLOW |
| 2 | Signature wrong identity | DENY |
| 3 | SBOM subject `D_old` | DENY |
| 4 | SBOM schema invalid | DENY |
| 5 | Scan DB stale | DENY/HOLD |
| 6 | Scanner execution failed, no findings returned | DENY/HOLD |
| 7 | Scan clean yet exploit intel changes policy | Re-evaluate/deny per current state |
| 8 | VEX from untrusted issuer | Reject VEX; treat finding unresolved |
| 9 | Exception approved yet expired | DENY |
| 10 | Registry referrers API outage | ERROR/HOLD, no blanket allow |

### 44.3. Answers

A thorough test suite also checks:

- Right D yet an unscanned platform.
- Tag changing mid-verification.
- A newer report from an untrusted producer shadowing an older report.
- Revoked trust-root key.
- Attestation missing `predicateType`.
- Role unable to push production yet able to upload referrers.
- Runtime running an old digest after policy updates.

Log `policy_version`, `subject_digest`, and `decision_reason` rather than merely `approved=true`.

## 45. Lab G — Inspecting Kubernetes Workloads and Image Identity (Read-Only)

> **Prerequisite:** Run only in namespaces/clusters you have read permission for. Never display Kubernetes secrets, OIDC tokens, or registry passwords.

### 45.1. Inspecting PodSpecs

```bash
kubectl -n training get deployments -o wide

kubectl -n training get pods -l app=orders -o wide

kubectl -n training get pods -l app=orders \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Commands assume a prepared cluster and labels; never run verbatim in production without permission. Never expose secret values.

### 45.2. Tasks

1. List image references in PodSpecs.
2. Distinguish tags from digest pinning.
3. Record actual `imageID`s, nodes/architectures.
4. List `initContainers`, sidecars, and ephemeral containers if present; the commands above **do not** cover all of them yet.
5. Compare against approved release digest/index child mappings.
6. Identify evidence/attestations for each relevant image.
7. Check whether policy/admission logs record exact subjects and signers.
8. If `imageID` differs from the top-level index digest, explain how to reconcile them.

### 45.3. Answers

A PodSpec using `repo@sha256:<I>` and runtime `imageID` showing child B is not necessarily drift, because I can be an index pointing to B. Verify index descriptors, platforms, and CRI representation before concluding. Never treat `kubectl get pods` as proof of scan/signature without policy verification logs.

## 46. Lab H — Mirror/Replication Dropping Attestations

**Simulated context:** Registry A holds image digest D, signed SBOM/scan, and signature. Registry B mirrors image D without replicating verification artifacts. Kubernetes production pulls exclusively from Registry B.

### 46.1. Tasks

- Verify whether image D pulls from B.
- Check whether Registry B discovers SBOM/scan referrers for D.
- Verify subjects/signatures/producers of copied artifacts.
- Assess any fallback tags used by signature tooling.
- If the digest changed, map source D → target D2 and require fresh bindings.
- Write a remediation plan without disabling verification long-term.
- Record negative test: missing attestation causes admission denial.

### 46.2. Answers

Image pull success is insufficient. Replicate evidence, verify OCI referrers or approved fallback compatibility, and verify at **the registry admission actually reads**. If D2 differs from D, policy must not automatically reuse D's proofs without a trusted transformation record.

## 47. Lab I — Tabletop: Signer Compromised Mid-Release

### 47.1. Scenario

The release signer private key is suspected leaked from a protected CI runner. The scanner job holds an independent identity, the SBOM issuer is independent, and many production images carry signatures from the old key.

### 47.2. Group Discussion Steps

1. Halt release signing with the suspected compromised key.
2. Inventory all digests carrying signatures from that signer.
3. Audit tag/repo mutations, provenance, and CI run logs.
4. Identify digests running across namespaces/clusters.
5. Quarantine artifacts of unclear origin; never re-release solely because "scan passed".
6. Re-evaluate trust roots and roll out updated verifier policy.
7. Where artifact bytes are independently verified trustworthy, re-sign under the new protected workflow.
8. Where source/builder compromise is suspected, rebuild fresh digests, rescan/SBOM, and attest.
9. Perform secret rotation, forensic preservation, notifications, and postmortem.
10. Verify audit evidence was not tampered with by anyone holding the old signing rights.

### 47.3. Answers

Not every image requires mechanical rebuilding; decisions depend on **compromise scope and independent evidence**. However, never treat an old signature from a compromised key as sufficient for continued releases once policy drops trust in that key.

## 48. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "If the image is signed, SBOM/scan definitely describe the same image." | Digest or platform can differ. |
| "Tag `stable` is a reliable key." | Tags are mutable; pin digests. |
| "A signed SBOM means zero CVEs." | SBOM lists components; scans query DBs for findings. |
| "Scan 0 Critical means the image is safe." | Coverage, DB, execution status, reachability, and policy all matter. |
| "Valid signature equals release approved." | Allowed signer identity, source, workflow, and policy still apply. |
| "Attestation in OCI registry means accurate." | Referrer presence proves neither right issuer nor valid schema. |
| "Valid JSON means valid SPDX SBOM." | Must validate exact format/schema. |
| "JSON saying producer=`trusted-scanner` means trustworthy." | Must verify cryptographic identity and authorization. |
| "Same Git commit means same digest." | Base/toolchain/deps/platform can alter bytes. |
| "Signed index I means all children were scanned." | Need per-platform evidence or explicit aggregate coverage. |
| "Deleting a tag makes old scan reports irrelevant." | Digests and audits may still persist. |
| "VEX `not_affected` from anyone suffices." | Requires issuer authority, justification, and exact subject. |
| "D approved yesterday means always valid today." | CVE DBs, KEV, expirations, and signer trust change. |
| "Mirroring the image keeps all signatures." | Referrers/fallback tags can be dropped. |
| "Re-signing D2 with a trusted key resolves a D1 SBOM." | No; evidence must match subject D2. |
| "Admission checks all signatures by default." | Must integrate a policy engine and trust sources. |
| "Admission pass means all old Pods are safe." | Existing Pods need runtime reconciliation. |
| "`imageID` differing from index digest means swapped image." | May be child manifest/config hash; requires mapping. |
| "Scanner key can share the production release key for convenience." | Weakens separation of duties and blast-radius control. |
| "A DB download failure equals scan PASS." | Must distinguish error/partial/unknown. |
| "Signing a scan report guarantees the report is true." | Confirms only the signer; still need producer/process trust. |
| "Disable verification during registry referrers outages." | Requires fail policy and DR, not blanket bypasses. |
| "`risk accepted` and `not affected` are identical." | One is risk acceptance; the other is a technical finding status. |

## 49. Image–SBOM–Scan–Signature Binding Acceptance Checklist

### Build and Artifact Identification

- [ ] Built from protected source, reviewed, and by a trusted builder identity.
- [ ] Source commit/CI run/materials bound in build provenance.
- [ ] Final image digest recorded immediately on push, not just tag.
- [ ] OCI index and child manifests inventoried across all platforms.
- [ ] Caches and base dependencies separately checked for trust.
- [ ] Zero secrets embedded in layers/config.

### SBOM and Scanning

- [ ] SBOM describes the **final image digest**, recording producer, format, and timestamp.
- [ ] Package inventory covers OS/app/native/static per policy with documented coverage gaps.
- [ ] Each required platform has a matching SBOM.
- [ ] Scan report records subject D/platform, scanner identity, tool version, and DB timestamp.
- [ ] Scanner execution completed cleanly; errors/unknowns never treated as zero findings.
- [ ] Findings assessed against vendor advisories, CVSS/EPSS/KEV, and workload exposure.
- [ ] VEX/exceptions carry authority, scope, justification, and expiration where applied.
- [ ] Scan freshness enforced per risk tier.

### Signing and Attestation

- [ ] Image signature binds exact digest D, with signer identity matching release policy.
- [ ] Signed SBOM statement subject equals D, predicate schema valid.
- [ ] Signed scan statement subject equals D, authorized producer.
- [ ] Signed provenance subject D, protected build workflow/source.
- [ ] Trust keys/certs/OIDC issuers managed independently of builders.
- [ ] Negative tests exist: wrong digest, wrong signer, missing signature, stale DB.
- [ ] Attestations protected at rest in registry/external evidence store.
- [ ] OCI referrers/attachments checked across copy/replication/GC.

### Release and Runtime

- [ ] Promotion advances only digest D passing policy into release channels.
- [ ] Registry/repository, signer, source, and platforms match allowlists.
- [ ] Kubernetes deploys approved immutable digests.
- [ ] Admission enforces trust policies, not merely file existence or tags.
- [ ] Actual Pod/CRI `imageID` mapped accurately to index/child manifests.
- [ ] Sidecars/init/ephemeral images included under policy.
- [ ] New CVEs, exception expirations, and signer revocations trigger re-evaluation.
- [ ] Audits/tickets have owners and never log secret values.

## 50. Verification Form for Release Reviews

```text
RELEASE-DECISION-ID:
Service / environment / owner:
Source repository / commit:
Builder identity / workflow / run:
Image registry / repository:
Image index-or-manifest digest D:
Child manifests and platforms:
SBOM reference + document hash:
SBOM producer identity + format/schema:
SBOM attestation subject:
SBOM validation / coverage:
Scan report reference + digest:
Scanner identity / tool / DB revision + time:
Scan attestation subject + verification result:
Policy/ruleset version:
Vulnerability status / VEX / exceptions:
Image signature identity + trusted key/certificate:
Provenance subject + builder/source check:
OCI referrer discovery status:
Promotion source->target digest mapping:
Admission decision / timestamp:
Deployment namespace/workload:
Runtime imageIDs / node platforms:
Freshness/revocation recheck schedule:
Risk approval / exception expiry:
Decision: ALLOW / DENY / HOLD / INVESTIGATE
Decision reason / evidence owner:
```

Never paste private keys, raw registry tokens, CI credentials, or sensitive environment variables into this form. If a critical field is `unknown`, never auto-fill `PASS`.

## 51. Self-Assessment Questions with Answers

**Q1.** You have an image signature for digest D2 and an SBOM for digest D1. May D2 run?  
**Answer:** Insufficient evidence; require a trusted SBOM/scan covering D2 or proven mapping/coverage.

**Q2.** Does a valid signature from a dev key equal release approval?  
**Answer:** No; policy must check approved signer/identity/source/workflow.

**Q3.** Do SBOMs and scans answer the same question?  
**Answer:** No; SBOMs inventory components while scans evaluate against advisories/DBs/rulesets at a point in time.

**Q4.** Can tag `stable` serve as subject when artifact bytes change?  
**Answer:** No; use immutable manifest/index digests and compare exact subjects.

**Q5.** What is an attestation?  
**Answer:** A structured subject-bound predicate statement paired with appropriate signing/trust evidence; can carry SBOMs, scans, or provenance.

**Q6.** Why must `predicateType` and schema be checked?  
**Answer:** To know what kind of claim the statement makes and reject arbitrary JSON posing as valid SPDX or scan reports.

**Q7.** Is an existing OCI referrer enough to trust the evidence?  
**Answer:** No; verify signature/identity, subject, schema, timestamps, and policy.

**Q8.** Index I is signed yet only child A was scanned. Does the release have complete coverage?  
**Answer:** No, if B/C are required platforms lacking scans or proven aggregate coverage.

**Q9.** Does a newly disclosed CVE change image D's digest?  
**Answer:** No; re-evaluate/rescan D or patch to build D2.

**Q10.** Can a scanner report of zero findings be accepted when database download failed?  
**Answer:** No; classify as scan error/partial/unknown per policy.

**Q11.** Can a signed VEX `not_affected` from an untrusted actor bypass a gate?  
**Answer:** No; require proper issuer authority, justification, and subject.

**Q12.** Can a registry mirror lose attestations?  
**Answer:** Yes, depending on replication/referrer support; test post-promotion.

**Q13.** Can an image signature remain valid while policy blocks the image?  
**Answer:** Yes; new CVEs, stale scans, trust/root/exception changes, or runtime rules can block it.

**Q14.** Why shouldn't untrusted builders and production signers share the same identity?  
**Answer:** To limit blast radius on source/CI compromise and separate artifact creation from release approval.

**Q15.** Does one-time admission guarantee running Pods stay compliant against new CVEs/policies?  
**Answer:** No; runtime reconciliation, rescanning, and periodic review are required.

**Q16.** What constitutes the strongest complete proof for a production release?  
**Answer:** Verified chain tying subject D, signatures/attestations, current policy PASS, and actual runtime image identity on the target workload/platform.

## 52. Key Terms

- **SBOM:** Software Bill of Materials, an inventory of software components.
- **OCI:** Open Container Initiative, suite of container image/distribution/runtime specs.
- **Image manifest:** Document listing config/layer descriptors for an image.
- **Image index:** List of manifests across platforms/variants.
- **Digest:** Content hash identifying a blob/manifest/index.
- **Tag:** Mutable named reference.
- **Subject:** Artifact described by a statement/attestation.
- **Predicate:** Assertion body conforming to a defined schema.
- **Predicate type:** URI/identifier specifying the assertion type.
- **in-toto Statement:** Specification structure linking subject and predicate.
- **DSSE:** Dead Simple Signing Envelope for typed payloads and signatures.
- **Attestation:** Structured evidence binding claims to subject and producer.
- **Image signature:** Cryptographic signature bound to an artifact digest.
- **Signer identity:** Principal/key/issuer used to sign.
- **Trust root:** Foundational keys/certificates/issuers anchoring verification policy.
- **Keyless signing:** Signing with short-lived identities/certificates under an appropriate trust model.
- **Provenance:** Metadata describing build process, source, builder, and materials.
- **OCI referrers:** Mechanism to discover artifacts referencing a subject digest.
- **VEX:** Vulnerability Exploitability eXchange status declaration for a product.
- **CVE/CVSS/EPSS/KEV:** Vulnerability identifier, technical severity score, exploitation probability model, and known exploited catalog respectively.
- **Evidence binding:** Verifiable linkage between an artifact digest and its reports/signatures.
- **Evidence graph:** Network of artifact nodes and claim edges.
- **TOCTOU:** Time of Check to Time of Use; reference shifts between check and use.
- **Producer:** Tool/job/authority issuing SBOMs/scans/provenance.
- **Coverage:** Scope of components/platforms/paths inspected.
- **Freshness:** Currency of evidence relative to policies and threat data.
- **Release gate:** Decision checkpoint admitting artifacts based on evidence.
- **Admission:** Control evaluating Kubernetes resources at creation/modification time.
- **Runtime reconciliation:** Comparing live runtime state against current release/policy/evidence.
- **Risk exception:** Bounded temporary risk acceptance with scope, owner, and expiry.

## 53. Official Technical References

These links provide specifications and implementation guidance; verify exact versions **matching your deployed tools and registries**:

- **OCI Image Specification:** https://github.com/opencontainers/image-spec
- **OCI Distribution Specification:** https://github.com/opencontainers/distribution-spec
- **in-toto Attestation Specification:** https://github.com/in-toto/attestation
- **DSSE Specification:** https://github.com/secure-systems-lab/dsse
- **Sigstore Documentation:** https://docs.sigstore.dev/
- **Cosign documentation and CLI:** https://docs.sigstore.dev/cosign/
- **SPDX Project:** https://spdx.dev/
- **CycloneDX Specification:** https://cyclonedx.org/
- **SLSA provenance framework:** https://slsa.dev/
- **Syft (SBOM generator):** https://github.com/anchore/syft
- **Grype (vulnerability scanner):** https://github.com/anchore/grype
- **Trivy documentation:** https://trivy.dev/
- **OpenVEX:** https://openvex.dev/
- **Kubernetes Images:** https://kubernetes.io/docs/concepts/containers/images/
- **Kubernetes Admission Controllers:** https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- **Kubernetes Secrets:** https://kubernetes.io/docs/concepts/configuration/secret/
- **FIRST CVSS:** https://www.first.org/cvss/
- **FIRST EPSS:** https://www.first.org/epss/
- **CISA KEV:** https://www.cisa.gov/known-exploited-vulnerabilities-catalog

Because CLI/registry versions change how attestations are attached and verified, **never copy illustrative commands/policies into production without verifying versions, trust roots, scopes, negative tests, and error semantics**.

## 54. Summary: Sign the Right Image, Prove the Right Checks

A mature DevSecOps system never treats **image signature**, **SBOM file**, and **scan report** as three disconnected checkboxes. Together they must form **a verifiable chain of evidence**.

Eight key principles:

1. **Digest is the binding key:** SBOM, scan, provenance, signature, release, and runtime must converge on the same artifact D or an explicit index/children mapping.
2. **Tags are not immutable identities:** prevent TOCTOU via digest pinning and locking the subject before collecting evidence.
3. **Signatures and assertions differ:** the image signer authenticates the artifact; SBOM/scan producers assert separate results within their granted roles.
4. **Verify identity and schema:** valid signatures are insufficient; enforce allowed signers, issuers, predicate types, integrity, and semantic validation.
5. **Verify coverage:** final runtime images, OS/app/native dependencies, required platforms, and scanner/SBOM blind spots must be explicitly documented.
6. **Verify freshness and lifecycle:** CVEs/KEVs, signer trust, vulnerability policies, and exception expiries change even when D does not.
7. **Preserve evidence through distribution:** OCI referrers, mirrors, registries, replication, and GC must never sever subject bindings.
8. **Verify down to runtime:** Kubernetes admission is only one gate; reconcile Pod/CRI `imageID`s against release digests and continuously re-evaluate as risk shifts.

**Core message:** To trust a container image, ask not only **"Is this image signed?"**, but **"Which SBOM and scan results belong to this exact digest, who generated and signed them, do they have sufficient scope and current validity, and is that exact artifact running right now?"**
