# Image Signing and Verifying Publishing Origin Before Execution

In the **Image Security and Software Supply Chain Fundamentals** chapter, a container image is an artifact created, stored, transferred, and executed across multiple systems. Having a valid image name and tag is not enough to prove the contents inside are trustworthy. Tags can be moved to a different digest, registries can hold images pushed by many publishers, and an image can be swapped after a testing pipeline finishes. Digital signatures combined with provenance verify that the artifact in use matches what the publisher signed and originated from an approved release pipeline.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on image signatures, digests, publisher identities, attestations, and pre-execution origin verification workflows.

After this lesson, learners can:

- Distinguish between image tags, image digests, signatures, and provenance.
- Explain what digital signatures prove and what they do not prove.
- Sign images using keys or keyless mechanisms.
- Verify signatures bound to the exact digest before running.
- Check signer identity and OIDC issuer in keyless workflows.
- Read and verify attestations such as SLSA provenance or SBOMs.
- Establish policy gates to reject non-compliant images.
- Store verification evidence and handle invalid, missing, or untrusted signatures.

## 1. Why Verify an Image Before Running It?

A container runtime typically fetches an image from a local image store or registry and creates a container. Checking only the image name leaves operators unaware of the exact content about to run.

For example, a manifest can be referenced as:

~~~text
registry.example.com/team/api:1.4.2
~~~

Tag `1.4.2` is a human-readable label, yet a registry can allow tags to be overwritten. After a new push, the same tag can point to a different digest. Thus, two machines deploying at different times can download different content despite using the same tag.

An image digest identifies manifest content via a cryptographic hash. Example:

~~~text
registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

A digest pinpoints a specific artifact. However, a digest reveals only the referenced content; it does not prove who built the image, which source code was used, or whether the build pipeline was trustworthy.

Signatures and attestations add evidence:

- **Digest:** specifies the exact image content.
- **Signature:** proves an identity or key holder signed that digest.
- **Certificate/identity:** provides details to verify the signer and certificate issuer.
- **Provenance:** describes the source, builder, process, and parameters that produced the artifact.
- **SBOM attestation:** describes the software components inside the artifact.
- **Policy:** determines which evidence qualifies an image for deployment.

## 2. Pre-Execution Verification Chain

An image verification workflow can be structured as follows:

~~~mermaid
flowchart TD
    REF["Image reference from release manifest"] --> DIGEST["Resolve and lock digest"]
    DIGEST --> SIG["Verify signature"]
    SIG --> ID{"Does signer match an allowed identity?"}
    ID -->|No| DENY["Reject deployment"]
    ID -->|Yes| ATT["Verify provenance / attestation"]
    ATT --> SOURCE{"Do source, builder, and workflow meet policy?"}
    SOURCE -->|No| DENY
    SOURCE -->|Yes| POLICY{"Does policy gate allow?"}
    POLICY -->|No| DENY
    POLICY -->|Yes| RUN["Allow pulling and running image by digest"]
~~~

Order matters:

1. Identify the digest of the artifact to be deployed.
2. Verify the signature bound to that exact digest.
3. Verify the signer is a publisher or workload identity trusted by the organization.
4. Inspect provenance, source repository, commit, builder, and workflow.
5. Inspect additional attestations such as SBOMs or test results.
6. Evaluate all evidence against policy.
7. Run only images matching the verified digest.

Never infer from verifying a tag once that every digest that tag ever points to is trustworthy.

## 3. How Do Digests, Tags, and Signatures Differ?

| Component | Example | Role |
|---|---|---|
| Repository | `registry.example.com/team/api` | Storage location for the artifact |
| Tag | `1.4.2` | Mutable label for user reference |
| Digest | `sha256:...` | Content identifier of the manifest |
| Signature | Signature over the digest | Evidence the signer endorsed the artifact |
| Certificate | Certificate bound to an identity | Basis for validating key and signer identity |
| Attestation | Provenance or SBOM | Structured statement about the artifact |

One image can have multiple tags pointing to the same digest. Conversely, one tag can move to new digests over time. Signatures must be verified against the exact digest that will run.

### Using Digests at Release Time

After building and pushing an image, retrieve the registry-returned digest or inspect the manifest:

~~~bash
docker build -t registry.example.com/team/api:1.4.2 ./api
docker push registry.example.com/team/api:1.4.2
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Record the exact digest in release metadata. At deployment time, reference by digest:

~~~bash
docker pull registry.example.com/team/api@sha256:<DIGEST>
docker run --rm registry.example.com/team/api@sha256:<DIGEST>
~~~

Replace `<DIGEST>` with the full digest supplied by the registry. Never invent or truncate digests in release manifests.

## 4. What Does a Digital Signature Prove?

A digital signature is created with a private key and verified with a corresponding public key or certificate. In image signing workflows, the signer typically signs a payload linked to the image's digest.

If the signature is valid:

- The signed content has not been altered relative to the payload covered by the signature.
- The signature was produced by the entity holding the corresponding private key or the identity attested by the certificate.
- The artifact can be verified as approved by a specific signer, provided the trust policy recognizes that signer as trusted.

A valid signature does not automatically prove:

- The source code has no vulnerabilities.
- The builder was not compromised.
- All dependencies are safe.
- The image was adequately tested.
- The signer is authorized to publish to that repository unless policy binds that authorization.
- The image suits the target deployment environment.

Therefore, signatures are one piece of the trust chain. Combine identity verification, provenance, scanning, SBOMs, and policy.

## 5. Signing Images with Keys Using Cosign

Cosign belongs to the Sigstore ecosystem and supports signing and verifying container images and related artifacts. It supports either private keys or keyless signing.

Example generating a key pair:

~~~bash
cosign generate-key-pair
~~~

This generates a private key and public key per Cosign's mechanism. Private keys must be protected in a secret manager or key management system; never commit private keys to source repositories.

### Signing an Image by Digest

First determine the digest of the pushed image:

~~~bash
docker build -t registry.example.com/team/api:1.4.2 ./api
docker push registry.example.com/team/api:1.4.2
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Then sign the digest reference:

~~~bash
cosign sign --key cosign.key registry.example.com/team/api@sha256:<DIGEST>
~~~

Signing may require a registry that supports storing signatures/associated artifacts along with appropriate registry authentication.

### Verifying a Signature

~~~bash
cosign verify \
  --key cosign.pub \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Success indicates the signature matches the image reference under the supplied public key. If verification fails, do not proceed with running the image until the cause is understood.

### Key Management

Private keys must be:

- Stored in a secret manager, HSM, or organization-approved KMS.
- Scoped with least-privilege access to release workflows.
- Excluded from images, build contexts, and logs.
- Rotated per procedure if compromise is suspected.
- Revoked or removed from trust policies when no longer authorized to sign.

Public keys may be distributed to verification systems, yet deployers must have a trusted channel confirming they belong to the official publisher.

## 6. Keyless Signing and Publisher Identity

Keyless signing lets workflows leverage OIDC-authenticated workload identities instead of managing long-lived private keys per pipeline. In the Sigstore model, the signer obtains a short-lived certificate bound to an identity verified by an OIDC provider.

A typical keyless flow:

1. The CI workflow receives an OIDC identity.
2. Cosign requests a short-lived certificate from Fulcio.
3. The artifact is signed with the corresponding ephemeral key.
4. The signature and certificate are stored alongside the artifact.
5. A transparency log such as Rekor records the signing event per ecosystem configuration.
6. Deployers verify the signature, certificate identity, issuer, and corresponding transparency evidence.

Benefits:

- Reduces the need to store long-lived private keys in CI.
- Binds signers strictly to a repository, workflow, or service identity.
- Short-lived certificates limit the window of utility if an ephemeral credential leaks.
- Identity origin can be verified by OIDC issuer.

Keyless does not mean zero trust policy. Verifiers must still validate exact identities and permitted issuers.

## 7. Verifying Keyless Signatures by Certificate Identity

Example verifying an image signed by a specific GitHub Actions workflow:

~~~bash
cosign verify \
  --certificate-identity "https://github.com/example-org/catalog/.github/workflows/release.yml@refs/tags/v1.4.2" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Example values must be replaced with your organization's real identities and issuers. Do not use an overly permissive identity pattern when policy demands a specific repository or workflow.

Verify:

- Does the certificate identity match the right organization/repository?
- Is the workflow path an approved release workflow?
- Does the ref/branch/tag fall within valid release scope?
- Does the OIDC issuer match the trusted CI provider?
- Does the signed digest match the digest about to run?

If an identity proves only a workflow inside a repository, also check workflow modification permissions and branch/tag protection rules. An unauthorized edit to a workflow can become an untrusted release vector.

## 8. Transparency Logs and Auditability

Transparency logs record signing events so others can publicly audit entries and spot anomalous signings. In Sigstore, Rekor is the transparency log commonly paired with keyless signing.

Transparency logs support:

- Confirming signatures/certificates were publicly logged.
- Increasing detection of unauthorized artifact signings.
- Retaining auditable evidence for later reference.
- Supporting investigations when multiple signers or same-named artifacts exist.

A transparency log does not decide whether an image is safe. A signature can be publicly logged yet originate from an identity your organization does not permit.

In private or offline environments, select evidence storage and verification approaches aligned with organizational policy; never assume every environment can reach public transparency log services.

## 9. Verifying Provenance Before Execution

Provenance is an attestation describing how an artifact was created. A provenance statement can record:

- Source repository.
- Commit or revision.
- Builder identity.
- Build workflow.
- Input parameters and dependencies.
- Build timestamp.
- Output artifact subject digest.

Provenance helps answer: which source built this image, by which builder, through which workflow, and with which output digest?

A cryptographically valid provenance still requires content inspection. For instance, provenance could be signed by a valid builder while referencing an unapproved source repository or workflow.

### Verifying SLSA Provenance with Cosign

If an image carries a compatible SLSA provenance attestation, verify it with:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type slsaprovenance \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

With keyless signing, pass the expected certificate identity and OIDC issuer:

~~~bash
cosign verify-attestation \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  --type slsaprovenance \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Predicate type names and verification flags must match your Cosign version and published attestation format. Inspect the statement contents after verifying the signature; cryptographic checks do not replace evaluating provenance fields.

## 10. SBOMs and Other Attestations

An SBOM (Software Bill of Materials) inventories software components inside an image, such as OS packages, application libraries, and dependency versions.

SBOMs help:

- Query whether an image contains packages affected by a CVE.
- Compare components across releases.
- Support license audits.
- Track direct and transitive dependencies.
- Speed up response when new vulnerabilities are disclosed.

SBOMs can be attached to images as attestations. Verify the attestation signature and check the subject digest to confirm the SBOM describes the exact image being run.

Example verifying an SBOM attestation with its published predicate type:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type spdxjson \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

The exact predicate type depends on the format published by the pipeline. Systems may use SPDX, CycloneDX, or custom predicates.

Beyond SBOMs and provenance, organizations can publish attestations for:

- Vulnerability scan results.
- Test outcomes.
- License compliance.
- Build policies.
- Image configuration checks.

Never accept an attestation solely because its type name looks right. Verify signer, subject digest, predicate type, contents, and timestamps.

## 11. Checking Subject Digest Inside Attestations

An attestation must describe the exact subject artifact under policy evaluation. If an image has digest A while the attestation references digest B, that attestation cannot vouch for image A.

When reading a statement, check:

- Subject name and digest.
- Predicate type.
- Builder identity.
- Source repository and revision.
- Build invocation or workflow.
- Timestamps and policy-relevant parameters.

Never substitute provenance from another image sharing the same tag or repository. The digest is the essential link tying signatures, attestations, and artifacts together.

## 12. What Is a Trusted Publishing Origin?

A publishing origin (publisher/source) is the identity or process authorized to produce and sign artifacts. Organizations must explicitly define which origins are allowed to publish each image.

Policy examples may require:

- Repository belongs to an approved organization.
- Workflow lives at a controlled release workflow path.
- Source revision is a reviewed commit.
- Builder identity belongs to managed CI runners.
- Release stems from a signed tag or protected branch.
- Image is signed by a trusted key or workload identity.
- Provenance subject digest matches the deployed image.
- SBOM and scan results satisfy organizational risk thresholds.

Repository names or registry namespaces alone do not prove the publisher. Anyone granted push rights by registry ACLs can push into a namespace; signatures and identity policies distinguish legitimate publishers.

## 13. Creating Release Manifests Locking Images by Digest

A release manifest can record verified images and digests:

~~~yaml
release:
  version: "1.4.2"
  services:
    api:
      image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
      source_commit: "abcdef1234567890"
      signer_identity: "release-workflow"
~~~

The manifest above is an illustrative example. In real workflows, digests must come from verified push/build outputs; never hand-enter dummy digests.

When updating a release:

1. Build the image from an approved source revision.
2. Push the image to the registry.
3. Capture the digest from the registry.
4. Sign the digest.
5. Publish provenance and SBOM attestations.
6. Verify the signature and attestations.
7. Write the digest into the release manifest.
8. Deploy by digest rather than by mutable tag.

If a tag moves after the manifest is created, digest-based deployment stays locked onto the selected artifact.

## 14. Enforcing Pre-Run Policies on Images

Manual signature checks are useful for learning or investigations. In multi-service environments, automate checks into policy gates inside pipelines or admission controllers.

Policies may mandate:

| Condition | Outcome on Failure |
|---|---|
| Image reference must include a digest | Reject unpinned tags |
| Valid signature | Reject unsigned or tampered images |
| Signer identity on allowlist | Reject unapproved signers |
| Exact OIDC issuer | Reject certificates from untrusted issuers |
| Provenance subject matches digest | Reject attestations not describing the image |
| Valid source repository/workflow | Reject artifacts from unauthorized pipelines |
| SBOM or scan meets criteria | Reject artifacts violating policy thresholds |

Implementation patterns:

- CI pipelines running `cosign verify` before promoting a release.
- Admission controllers verifying images before workloads spawn in Kubernetes.
- Policy engines such as Kyverno or Gatekeeper enforcing registry, digest, and attestation rules.
- Runtime/deployment platforms integrating verifiers to block non-compliant images.

Docker Engine does not automatically enforce every signature and provenance policy simply because an image was signed. An active verification step or admission/policy component must actually execute before creating containers.

## 15. Pre-Run Verification with the Docker CLI

A manual verification workflow can look like:

### Step 1: Select the Digest

~~~bash
IMAGE=registry.example.com/team/api@sha256:<DIGEST>
~~~

In pipelines, retrieve this value from validated release metadata. Never read it from a tag that could change between verification and execution.

### Step 2: Verify the Signature

With a public key:

~~~bash
cosign verify --key cosign.pub "$IMAGE"
~~~

With keyless signing:

~~~bash
cosign verify \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  "$IMAGE"
~~~

### Step 3: Verify Provenance

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type slsaprovenance \
  "$IMAGE"
~~~

Then inspect statement contents against policy: source repository, revision, builder, and subject digest.

### Step 4: Pull by Digest and Inspect

~~~bash
docker pull "$IMAGE"
docker image inspect "$IMAGE"
~~~

### Step 5: Run the Verified Reference

~~~bash
docker run --rm "$IMAGE"
~~~

Never swap the `IMAGE` variable for another tag between verification and running. If deployment uses manifests or Compose configs, ensure the service image reference matches the verified digest.

## 16. Combining Verification with Docker Compose

Compose supports declaring images by digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    restart: unless-stopped
~~~

Compose uses the exact digest when pulling or creating containers. However, this configuration by itself does not prove the signature is valid.

Add verification steps prior to deployment commands:

~~~bash
IMAGE=registry.example.com/team/api@sha256:<DIGEST>

cosign verify \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  "$IMAGE"

cosign verify-attestation \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  --type slsaprovenance \
  "$IMAGE"

docker compose pull
docker compose up -d
~~~

In real pipelines, guarantee that the Compose file uses the exact verified `IMAGE` reference. Generate a Compose override or release file from the verified manifest. Never verify the `IMAGE` variable while running a different tag inside the Compose file.

## 17. Distinguishing Image Signing from Image Scanning

Signatures and vulnerability scans answer different questions:

| Mechanism | Question |
|---|---|
| Digest | What exact content is this artifact? |
| Signature | Who signed this artifact and is the signature valid? |
| Provenance | Which source and process built this artifact? |
| SBOM | Which components does this artifact contain? |
| Vulnerability scan | Which known vulnerabilities affect those components? |
| Policy | Does this artifact qualify for deployment? |

An image with a valid signature can still contain packages with critical CVEs. An image scanning clean at build time can later be affected by newly disclosed CVEs. Policies must combine origin evidence with up-to-date security risk assessments.

## 18. Handling Verification Failures

Never run an image if signatures or attestations fail policy. Investigate by cause category:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Signature not found | Publisher did not sign, registry dropped artifacts, or wrong reference | Check digest, registry, and signing step |
| Invalid signature | Content, payload, or signature mismatch | Re-fetch artifact and inspect release chain |
| Public key mismatch | Wrong key used or key rotated | Fetch key from official trust channel and check rotation |
| Identity mismatch | Workflow/repository/ref violates policy | Check certificate identity and release workflow |
| OIDC issuer mismatch | Certificate issued by a different issuer | Verify approved issuer |
| Missing attestation | Pipeline did not publish required predicate | Add attestation generation step |
| Subject digest mismatch | Attestation describes a different image | Reject and regenerate evidence for the exact digest |
| Provenance shows wrong source | Built from unauthorized repository or commit | Check source revision and builder workflow |
| Registry does not return artifact | Registry or client lacks storage support for used format | Check compatibility, referrers support, and tool versions |

Never relax policy to wave through a verification failure without formal approval. If a legitimate publisher rotated keys or updated workflows, update the trust policy through governance.

## 19. Key Rotation and Trust Revocation

Signatures are effective only when trust anchors are properly managed. When a private key leaks or a signer loses publishing authorization:

1. Stop using the affected credential.
2. Determine the timeframe and artifacts signed with that key/identity.
3. Revoke or remove the key/identity from trust policies.
4. Generate a new key or update the workload identity.
5. Re-sign artifacts approved for continued distribution per workflow.
6. Audit release manifests and running workloads.
7. Retain investigation evidence and policy change records.

With keyless signing, govern trust policies covering OIDC issuer, repository, workflow, and ref. If a workflow identity is compromised, short-lived certificates do not stop unauthorized releases during the window the credential is controlled.

## 20. Legacy Signing and Docker Content Trust

Some older systems use Docker Content Trust/Notary v1 to sign and verify tags. When maintaining legacy setups, understand trust metadata, key management, and how clients verify tags before pull/run.

For new systems, choose signing and verification mechanisms actively supported by your registry, CI, and runtime, such as Sigstore Cosign paired with OCI artifacts/attestations. Do not mix legacy tag-signing concepts with modern digest-signing workflows without clearly defining the trust model.

During migration:

- Inventory currently trusted publishers, keys, and repositories.
- Identify which artifacts carry legacy signature metadata.
- Select the new signature/attestation format and registry storage model.
- Transition signing and verification pipelines in stages.
- Run parallel verification during the transition if needed.
- Deprecate the legacy mechanism only after consumers adopt the new trust policy.

## 21. End-to-End Lab: Signing and Verifying an Image

Suppose a development team publishes an API image to a registry. The goal is to deploy only images with a locked digest, a signature from an approved release workflow, and provenance pointing to the right source repository.

### Step 1: Build and Push

~~~bash
docker build -t registry.example.com/team/api:1.4.2 ./api
docker push registry.example.com/team/api:1.4.2
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Record the full digest returned by the registry.

### Step 2: Sign the Image

With a key pair:

~~~bash
cosign sign --key cosign.key registry.example.com/team/api@sha256:<DIGEST>
~~~

Or keyless inside CI with an approved OIDC identity:

~~~bash
cosign sign registry.example.com/team/api@sha256:<DIGEST>
~~~

### Step 3: Publish Provenance and SBOM

The build pipeline generates provenance and SBOMs for the exact digest. Attestations must be signed by an identity trusted under policy.

### Step 4: Verify the Signature

~~~bash
cosign verify \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

### Step 5: Verify Provenance

~~~bash
cosign verify-attestation \
  --certificate-identity "<EXPECTED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<EXPECTED_OIDC_ISSUER>" \
  --type slsaprovenance \
  registry.example.com/team/api@sha256:<DIGEST>
~~~

Inspect subject digest, source repository, commit, and builder identity inside the statement.

### Step 6: Put the Digest in Deployment Configuration

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<DIGEST>
~~~

The release pipeline generates the configuration file from the verified digest. Deployment must run that exact reference.

### Step 7: Test the Policy Gate

Test these cases:

- Valid signature from the authorized release workflow: allow.
- Valid signature yet identity from a fork or unapproved workflow: reject.
- Missing signature: reject.
- Provenance with a different image subject digest: reject.
- Provenance pointing to an unapproved source commit: reject.
- Validly signed image whose scan exceeds policy thresholds: reject or require exception approval.

Log digest, signer identity, verification results, and policy decisions in release logs for future auditing.

## 22. Check Your Understanding

Explain or perform the following scenarios:

1. Why can deploying by tag result in running a different image than the one tested?
2. What does a digest prove and what does it not prove?
3. Is a valid signature sufficient to conclude an image has no vulnerabilities?
4. Why must signer identity and OIDC issuer be verified rather than just checking certificate validity?
5. How does keyless signing reduce long-term private key management overhead?
6. How does provenance help verify the source repository, commit, and builder?
7. Why must an attestation with a valid signature but wrong subject digest still be rejected?
8. Distinguish between an SBOM and a vulnerability scan.
9. Why does Docker not automatically enforce all signature policies simply because an image was signed?
10. When a registry fails to store or return signatures, which system components should you inspect?
11. How do you ensure Compose runs the exact digest verified in the prior step?
12. When a private key leaks or a workflow identity is compromised, how must trust policies be updated?

## 23. Key Takeaways

- Tags are mutable labels; digests specify exact image content.
- Signatures bind a signer to a digest, yet do not prove source safety or zero vulnerabilities.
- Signature verification must validate the exact digest and an organization-trusted identity/key.
- Keyless signing leverages workload identities and short-lived certificates; trust policies must still constrain OIDC issuer, repository, and workflow.
- Provenance describes source, builder, and artifact creation; subject digests must match the deployed image.
- SBOMs inventory software components; vulnerability scans assess known vulnerabilities.
- Default Docker runtimes do not enforce full signature/provenance policies; policy gates or admission verifiers are required.
- Deploy by verified digest to prevent tags from changing between verification and execution.
- Manage private keys, certificate identities, transparency logs, and trust rotation workflows.
- Reject images failing signature, identity, provenance, or policy checks; never bypass verification failures to proceed with release.
