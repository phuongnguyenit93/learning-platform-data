# Signing Artifacts and Verifying Before Deployment When Required

This lesson belongs to the **Supply Chain Checks** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module provides hands-on guidance for designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate secure software delivery workflows.

A successfully built package or container image is not enough to prove it originated from a trusted pipeline. Checksums help detect altered data, yet recipients still need to know who created the artifact and whether they were authorized to release it. Digital signatures bind an artifact to the signer's identity; attestations add structured claims such as source code, builder, build process, dependencies, and SBOMs.

At deployment time, the pipeline must verify signatures and check policies before promoting the artifact to an environment. This lesson covers signing binaries and container images, using GitLab OIDC ID tokens for keyless signing with Sigstore/Cosign, verifying signer identities and issuers, inspecting provenance/SBOMs, and building a deploy gate that accepts only verified artifacts.

## 1. Why Sign Release Artifacts?

In CI/CD, an artifact passes through multiple systems: source repository, runner, artifact storage, package registry, container registry, staging, and production environments. At each boundary, teams need to answer:

- Is the artifact the exact file/image that was built and tested?
- Which project, pipeline, and commit created the artifact?
- Who or what system signed the artifact?
- Did the signing certificate come from a trusted issuer?
- Does the artifact match the version and digest approved by the release process?
- Are provenance, an SBOM, and the attributes needed for risk evaluation present?

Digital signatures let recipients verify integrity and origin against signer identity. Attestations describe properties of the artifact or the process that created it. Both mechanisms complement each other: signatures confirm who signed the data; policies determine which claims are acceptable.

```mermaid
flowchart TD
    A[Source commit] --> B[Build on trusted runner]
    B --> C[Artifact or image]
    C --> D[Tests and quality checks]
    D --> E[Generate SBOM and provenance]
    E --> F[Sign artifact and attestation]
    F --> G[Package registry or Container Registry]
    G --> H[Verify signature and signer identity]
    H --> I[Check provenance and policy]
    I --> J{Meets policy?}
    J -- No --> K[Block deployment]
    J -- Yes --> L[Deploy]
```

The workflow should sign the exact artifact that was tested. Rebuilding during a publish or deploy job can produce a binary different from the tested artifact even from the same source commit. Build once, pass the artifact across jobs, sign that artifact, and re-verify before deployment.

## 2. Distinguishing Checksums, Signatures, and Attestations

| Mechanism | What Does It Prove? | What Does It Not Prove on Its Own? |
| --- | --- | --- |
| Checksum (SHA-256) | The received file matches the contents used to generate the checksum | Who created the file or checksum; an attacker can replace both |
| Digital signature | Data was signed by the corresponding private key; verification checks the signature and certificate | That the product is secure, vulnerability-free, or built properly |
| Certificate/identity | Binds a public key to an identity verified by an issuer | Whether that identity is trusted by organizational policy |
| Attestation | A subject makes a structured statement about an artifact, build, or dependencies | That claims are true if the builder is untrusted or policy ignores contents |
| SBOM | List of components/dependencies detected by a tool | Does not prove components lack vulnerabilities or omissions |
| Provenance | Information about build source, builder, parameters, and input materials | Does not guarantee the builder or build workflow was secure |

### Checksums Do Not Replace Signatures

Example:

```bash
sha256sum app.tar.gz > app.tar.gz.sha256
sha256sum -c app.tar.gz.sha256
```

This command checks whether the file matches the saved checksum. If an attacker can replace both `app.tar.gz` and `app.tar.gz.sha256`, the check will still pass. Checksums are useful for catching transfer errors or corruption; proving origin requires a signature created by a trusted signer and verified against a trust policy.

### Signatures Also Need Policies

A valid signature only indicates that data was signed with the corresponding private key. The deployment system must still specify which signers are allowed to sign releases, which issuers are accepted, which refs are authorized for release, and whether the artifact matches the expected commit and version. Never accept arbitrary signatures just because a verify command returns success.

## 3. Choosing a Signing Key Management Model

There are two common ways to sign artifacts:

| Model | How It Works | Management Requirements |
| --- | --- | --- |
| Long-lived key signing | Private key is managed in a secret store/HSM or CI secret; signer uses that key | Key protection, access control, backup, rotation, revocation, and auditing |
| Keyless signing | Job receives an OIDC ID token; Sigstore Fulcio issues a short-lived certificate for the workload identity; signature and transparency evidence are stored with the artifact | Trusting the OIDC issuer, claims/identity, audience, verification policy, and transparency log |

Keyless signing reduces the need to store long-lived private keys in CI. However, it does not eliminate the need to protect pipelines: if an untrusted job can obtain an ID token with an authorized signing identity, it can sign malicious artifacts under a valid identity.

In GitLab CI, OIDC ID tokens can be issued via `id_tokens` in a job. Cosign uses this token to request a short-lived certificate from Sigstore. Pin the Cosign version and tool image, and explicitly define which OIDC issuer and identities are accepted during verification.

## 4. Keyless Signing with GitLab OIDC and Cosign

Example job signing a built and tested binary file:

```yaml
sign-release-artifact:
  stage: sign
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  needs:
    - job: build-release
      artifacts: true
    - job: test-release-artifact
      artifacts: false
  script:
    - test -f dist/app.tar.gz
    - cosign sign-blob --yes --identity-token "$SIGSTORE_ID_TOKEN" --bundle dist/app.tar.gz.sigstore.json dist/app.tar.gz
  artifacts:
    paths:
      - dist/app.tar.gz.sigstore.json
    expire_in: 30 days
```

Key points:

- `id_tokens` requests GitLab to issue an OIDC token with audience `sigstore`.
- `SIGSTORE_ID_TOKEN` is a short-lived token used to authenticate the workload to the keyless signing system.
- `cosign sign-blob` signs the contents of `dist/app.tar.gz`.
- `--bundle` writes the signature and related verification data into a bundle file to ship alongside the artifact.
- The job runs only on protected stable tags in this example, reducing the chance of untrusted pipelines receiving signing privileges.
- `needs` fetches the exact artifact from the build job and waits for the test job to finish successfully.

`registry.example.invalid/ci/cosign:PINNED_VERSION` is an illustrative image. Replace it with a managed image containing a pinned Cosign version. Do not use the `latest` tag for signing tools in release pipelines where repeatability is required.

### OIDC Issuer and Audience

`aud: sigstore` requests a token with the audience accepted by Sigstore Fulcio per configuration. The OIDC issuer is GitLab.com or the self-managed GitLab instance issuer. Actual issuer configuration depends on the instance and trust setup; do not guess the issuer from the project name.

Never place ID tokens in artifacts, logs, or caches. Tokens should exist only inside the signing job, remain short-lived, and be granted solely to jobs that need them. Do not issue signing tokens to lint/test jobs running code from forks or untrusted branches.

### Signing with a Private Key Without Keyless

Some offline environments or organizational policies require separately managed signing keys. In that case, the private key should reside in an HSM/KMS or secret store, with CI granted signing access per policy. If CI variables must be used, prefer file variables and protected variables, restrict who can edit pipelines, never print key material, and maintain rotation/revocation procedures.

Never commit private keys to a repository or embed them in Docker images, artifacts, or caches. Masking a variable alone does not protect a secret if a malicious script can read and exfiltrate its value.

## 5. Verifying Binary Signatures Before Deployment

For files signed with `cosign sign-blob`, verification must check both the signature and certificate identity:

```bash
cosign verify-blob \
  --bundle dist/app.tar.gz.sigstore.json \
  --certificate-identity "$EXPECTED_SIGNER_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" \
  dist/app.tar.gz
```

`EXPECTED_SIGNER_IDENTITY` and `EXPECTED_OIDC_ISSUER` must come from a trusted project or organizational policy, not from arbitrary pipeline variables controlled by a merge request author. The identity must match the exact project, workload, and ref permitted to sign releases; the issuer must match the OIDC provider trusted by the organization.

Never use overly broad identity regexes like `.*` or check only the issuer while ignoring signer identity. If multiple projects can obtain tokens from the same issuer, checking the issuer alone cannot distinguish which project is authorized to sign this product.

### Identity Must Match the Release Pipeline

The certificate identity depends on the OIDC claims GitLab issues and how Sigstore formats identities. Inspect the certificate identity of an actual release signature, then define an exact policy for the intended project, ref/tag, and workload. For self-managed GitLab, the issuer URL must match the configured and trusted issuer in the verification system.

If using `--certificate-identity-regexp`, anchor the regex at both start and end and allow only approved projects/refs. If using `--certificate-identity`, match the verified identity exactly. Do not copy an example identity from another project and assume it is correct.

### Bundles Must Be Stored with the Artifact

The `app.tar.gz.sigstore.json` bundle is required evidence for verifying blob signatures in keyless workflows. When moving packages to a registry or release store, store the bundle alongside the binary and ensure they share the same version/digest. Do not store the bundle where it can be replaced independently without verification.

## 6. Signing and Verifying Container Images

For container images, Cosign signs by image digest. Tags like `v2.4.1` can be updated; digests identify specific manifests, making them better suited for verification and immutable deployment.

Example after an image has been pushed:

```yaml
sign-container-image:
  stage: sign
  image: registry.example.invalid/ci/cosign-crane:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  script:
    - IMAGE_TAG="$CI_REGISTRY_IMAGE:${CI_COMMIT_TAG#v}"
    - IMAGE_DIGEST="$(crane digest "$IMAGE_TAG")"
    - IMAGE_REF="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
    - cosign sign --yes --identity-token "$SIGSTORE_ID_TOKEN" "$IMAGE_REF"
    - printf 'IMAGE_REF=%s\n' "$IMAGE_REF" > image.env
  artifacts:
    reports:
      dotenv: image.env
```

The job uses `crane digest` to retrieve the digest of the pushed image tag, then signs the image by digest. The `cosign-crane` image should contain pinned tool versions. In real pipelines, ensure the image is built and tested before signing and that the tag cannot be overwritten between fetching the digest and signing.

Verifying the image:

```bash
cosign verify \
  --certificate-identity "$EXPECTED_SIGNER_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
```

`IMAGE_REF` should have the form `registry.example.com/group/project@sha256:...`. Once verification succeeds, the pipeline has verified the image digest's signature against the required identity and issuer. Subsequent deployment should use that exact digest rather than re-resolving a mutable tag.

## 7. Attestations, Provenance, and SBOMs

Artifact signatures confirm that a signer signed a binary or image. Attestations add structured metadata about the artifact, such as:

- **Provenance:** source repository, commit, builder identity, build type, parameters, and input materials/dependencies.
- **SBOM:** list of libraries, packages, modules, or components identified inside the product.
- **Vulnerability scan results:** scan results at a specific timestamp under a given database and policy.
- **Test attestations:** test or quality gate results bound to the artifact digest.

Attestations are typically wrapped in in-toto/DSSE format and signed. Consumers must verify the signer first, then evaluate the predicate contents against policy. Never accept an attestation merely because a JSON file exists next to the package.

### Generating an SBOM

Example using Syft to generate an SPDX JSON SBOM:

```bash
syft dir:dist -o spdx-json=dist/sbom.spdx.json
```

In CI, pin the Syft version and record the scan source. For container images, generate the SBOM from the built image digest. The SBOM must bind to the exact artifact; do not generate it from a different source tree or a mutable image tag.

### Signing an SBOM Attestation

For a pushed image, attach the SBOM as an attestation:

```bash
cosign attest \
  --yes \
  --identity-token "$SIGSTORE_ID_TOKEN" \
  --type spdxjson \
  --predicate dist/sbom.spdx.json \
  "$IMAGE_REF"
```

The attestation attaches to the image reference/digest. Verify the attestation signer and confirm the SBOM describes the exact image being deployed. An incomplete SBOM or one generated by an untrusted tool does not become accurate simply because it was signed.

### Provenance

Provenance should describe at least the source commit, repository, builder identity, build type, and key materials. Conceptual content example:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "app.tar.gz",
      "digest": {"sha256": "<artifact-sha256>"}
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.invalid/build-types/gitlab-ci/v1",
      "externalParameters": {
        "repository": "group/project",
        "ref": "refs/tags/v2.4.1"
      },
      "resolvedDependencies": [
        {"uri": "git+https://example.invalid/group/project", "digest": {"gitCommit": "<commit-sha>"}}
      ]
    },
    "runDetails": {
      "builder": {"id": "https://gitlab.example.invalid/group/project"}
    }
  }
}
```

This structure illustrates provenance fields; it is not a complete attestation guaranteed compliant with every builder. In real deployments, use a SLSA/in-toto-compatible generator and maintain the exact schema and version required by policy. Never populate provenance manually and treat it as independent evidence if values do not originate from a trusted build system.

### Signing Provenance and Verifying Attestations

Use Cosign to sign a predicate:

```bash
cosign attest \
  --yes \
  --identity-token "$SIGSTORE_ID_TOKEN" \
  --type slsaprovenance \
  --predicate dist/provenance.json \
  "$IMAGE_REF"
```

And verify the attestation:

```bash
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "$EXPECTED_SIGNER_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
```

The verify command checks the attestation signature against signer/issuer. Next, run policy checks on the predicate: subject digest must match the deployed image; repository and commit must match the release; builder must be authorized; materials/build parameters must satisfy requirements. Verifying the signature without inspecting the predicate is insufficient to confirm provenance policy compliance.

## 8. Building a Pre-Deploy Verification Policy

A deploy gate should verify at least four layers:

1. **Exact artifact:** file or image digest/checksum matches the artifact intended for deployment.
2. **Valid signature:** cryptographic verification succeeds.
3. **Authorized signer:** certificate identity and OIDC issuer are in the allowlist.
4. **Valid origin:** provenance/attestation matches the repository, commit, builder, version, and environment policy.

Depending on requirements, policy may also enforce:

- SBOM exists in an accepted format.
- No vulnerabilities exceed severity or exploitability thresholds.
- Dependency licenses comply with policy.
- Build originated from a protected tag/branch.
- Pipeline executed mandatory tests and scans.
- Image is deployed by digest without re-resolving mutable tags.
- Attestation is not stale and was signed by a still-trusted identity.

### Trust Policy Must Come from a Trusted Source

`EXPECTED_SIGNER_IDENTITY`, `EXPECTED_OIDC_ISSUER`, allowed repository lists, and vulnerability thresholds represent organizational policy. Never accept them from variables supplied by merge requests or untrusted triggers. Store them in protected variables, protected policy repositories, or reviewed deployment configs.

If an attacker can modify policy alongside an artifact in a merge request, they can relax verification checks to admit unwanted artifacts. Protecting policy configs, CODEOWNERS, and permissions to edit CI/deploy scripts is an integral part of supply chain security.

## 9. Sample Pipeline: Build, Test, Sign, Verify, and Deploy Binary

The following example illustrates a release workflow for an archive file. Tool images and scripts are placeholders to be replaced with organization-managed components.

```yaml
stages:
  - build
  - test
  - sign
  - verify
  - deploy

build-release:
  stage: build
  image: registry.example.invalid/ci/build-tools:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/build-release.sh
    - mkdir -p dist
    - tar -czf dist/app.tar.gz build/
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
    - printf 'commit=%s\ntag=%s\npipeline=%s\n' "$CI_COMMIT_SHA" "$CI_COMMIT_TAG" "$CI_PIPELINE_ID" > dist/build-info.txt
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
      - dist/build-info.txt
    expire_in: 30 days

test-release-artifact:
  stage: test
  image: registry.example.invalid/ci/test-tools:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: build-release
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./scripts/test-release.sh dist/app.tar.gz

sign-release-artifact:
  stage: sign
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  needs:
    - job: build-release
      artifacts: true
    - job: test-release-artifact
      artifacts: false
  script:
    - cosign sign-blob --yes --identity-token "$SIGSTORE_ID_TOKEN" --bundle dist/app.tar.gz.sigstore.json dist/app.tar.gz
  artifacts:
    paths:
      - dist/app.tar.gz.sigstore.json
    expire_in: 30 days

verify-release-signature:
  stage: verify
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: build-release
      artifacts: true
    - job: sign-release-artifact
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - cosign verify-blob --bundle dist/app.tar.gz.sigstore.json --certificate-identity "$EXPECTED_SIGNER_IDENTITY" --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" dist/app.tar.gz
    - ./scripts/check-release-metadata.sh dist/build-info.txt "$CI_COMMIT_SHA" "$CI_COMMIT_TAG"

deploy-production:
  stage: deploy
  image: registry.example.invalid/ci/cosign-deploy:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  needs:
    - job: build-release
      artifacts: true
    - job: sign-release-artifact
      artifacts: true
    - job: verify-release-signature
      artifacts: false
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - cosign verify-blob --bundle dist/app.tar.gz.sigstore.json --certificate-identity "$EXPECTED_SIGNER_IDENTITY" --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" dist/app.tar.gz
    - ./scripts/deploy-archive.sh dist/app.tar.gz "$CI_COMMIT_TAG"
```

In this example:

- Build creates the archive, checksum, and metadata from the commit pointed to by the tag.
- Test verifies the checksum and runs smoke/integration tests on the exact archive.
- The sign job runs only on protected stable tags and receives an OIDC ID token.
- The verify job checks the checksum, signature, signer identity/issuer, and source metadata.
- The deploy job depends on the verify gate, downloads the exact artifacts from build/sign jobs, and re-verifies immediately before deployment.
- Production deployment is manual, bound to its own environment and resource group.

`EXPECTED_SIGNER_IDENTITY` and `EXPECTED_OIDC_ISSUER` must be populated from a trusted policy. `check-release-metadata.sh` is a project script checking build metadata against commit/tag; it does not replace verifying a signed SLSA provenance attestation. In real deployments, configure protected environments and deploy permissions in project settings.

## 10. Sample Pipeline for Container Images

For images, pipelines typically build and push the image first, capture its digest, sign the digest, and then verify before deploying:

```yaml
stages:
  - build
  - test
  - sign
  - verify
  - deploy

build-image:
  stage: build
  image: registry.example.invalid/ci/image-builder:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/build-and-push-image.sh "$CI_REGISTRY_IMAGE:${CI_COMMIT_TAG#v}"
    - IMAGE_DIGEST="$(crane digest "$CI_REGISTRY_IMAGE:${CI_COMMIT_TAG#v}")"
    - printf 'IMAGE_REF=%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" > image.env
  artifacts:
    reports:
      dotenv: image.env

test-image:
  stage: test
  image: registry.example.invalid/ci/image-test-tools:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: build-image
      artifacts: true
  script:
    - ./scripts/test-image-by-digest.sh "$IMAGE_REF"

sign-image:
  stage: sign
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  needs:
    - job: build-image
      artifacts: true
    - job: test-image
      artifacts: false
  script:
    - cosign sign --yes --identity-token "$SIGSTORE_ID_TOKEN" "$IMAGE_REF"

verify-image:
  stage: verify
  image: registry.example.invalid/ci/cosign:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: build-image
      artifacts: true
    - job: sign-image
      artifacts: false
  script:
    - cosign verify --certificate-identity "$EXPECTED_SIGNER_IDENTITY" --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" "$IMAGE_REF"
    - ./scripts/check-image-attestations.sh "$IMAGE_REF"

deploy-image:
  stage: deploy
  image: registry.example.invalid/ci/cosign-deploy:PINNED_VERSION
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  needs:
    - job: build-image
      artifacts: true
    - job: verify-image
      artifacts: false
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  resource_group: production
  script:
    - cosign verify --certificate-identity "$EXPECTED_SIGNER_IDENTITY" --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" "$IMAGE_REF"
    - ./scripts/deploy-image-by-digest.sh "$IMAGE_REF"
```

This example assumes `build-and-push-image.sh` pushes the image successfully and `crane digest` returns the digest. `image.env` passes the immutable image reference to downstream jobs via a dotenv report. `check-image-attestations.sh` must verify and validate provenance/SBOMs per project policy.

Do not deploy by mutable tag if the goal is to run the exact signed image. Use `IMAGE_REF` with its digest and verify the signature against that exact digest immediately before deployment.

## 11. Storing Signatures and Evidence Alongside Artifacts

Signatures and bundles need a lifecycle matching the package or image:

| Artifact | Evidence to Retain | Appropriate Storage |
| --- | --- | --- |
| Binary/archive | Binary, checksum, Cosign bundle, build metadata | Package registry or release storage with appropriate retention |
| Container image | Image digest, signature, SBOM/provenance attestations | Container Registry and Sigstore-compatible registry/referrers per configuration |
| Release notes | Tag, commit, package link, digest, and release info | GitLab Release or release management system |
| Policy results | Verification results, signer identity, issuer, policy version | Controlled job logs/artifacts or audit system |

Job artifacts are suited for passing files between jobs within the same pipeline. If re-verification is needed days or months later, do not rely solely on short-lived artifacts. Publish binaries and bundles to a package registry/release store, or retain evidence in storage with appropriate retention and access controls.

For container images, signatures and attestations can be stored as OCI artifacts/referrers or via the registry mechanism used by Cosign. Check registry settings, cleanup policies, and whether signatures are preserved when images are mirrored/copied across registries.

## 12. Verifying Provenance and Policy Before Deployment

A valid signature does not automatically prove an artifact was built from the expected source commit. Policy checkers must inspect attestations and validate critical fields:

| Attribute | What to Check |
| --- | --- |
| Subject digest | Digest in the attestation matches the artifact being deployed |
| Source repository | Matches authorized project/repository |
| Source ref/tag | Matches approved protected tag or ref |
| Commit SHA | Matches the exact commit intended for the release pipeline |
| Builder identity | Matches trusted GitLab project/workload and runner/builder |
| Build type | Uses an organization-approved build process |
| Materials | Dependencies, base image, and source inputs recorded as required |
| Test/scan results | Mandatory quality gates passed on the same artifact/digest |
| SBOM | Meets policy requirements for format, content, and completeness |

### Policy Logic Example

```text
ALLOW deploy IF
  signature_valid == true
  AND signer_identity IN approved_signers
  AND oidc_issuer IN trusted_issuers
  AND subject_digest == deployment_digest
  AND source_repository == expected_repository
  AND source_commit == approved_commit
  AND source_ref IS protected_release_tag
  AND builder_identity IN approved_builders
  AND required_tests == passed
  AND required_attestations == present_and_valid
```

This describes policy logic rather than the syntax of a specific tool. It can be implemented via scripts, policy engines, or admission controllers depending on architecture. Crucially, conditions must be evaluated against verified data without pulling expected values from the same untrusted source being checked.

### Fail Closed on Verification Failure

If a signature is invalid, a bundle is missing, an issuer is untrusted, an identity mismatches, a digest mismatches, or an attestation fails policy, the deploy job must fail. Never use `allow_failure: true` on mandatory verification gates and never fall back to deploying unsigned artifacts on verification errors.

If policy does not require signing for a specific environment type, state that scope explicitly: for instance, review environments might use internal packages while staging/production require signatures. Exceptions should be governed as reviewed policy, not handled by jobs deciding to skip verification on error.

## 13. Protecting Signing and Verification Jobs

Signing jobs hold the authority to create evidence that consumers trust. If a signing job executes on untrusted code, an attacker can use the valid identity to sign a malicious artifact. Therefore:

- Issue OIDC ID tokens only to signing jobs that require them.
- Restrict signing jobs to protected tags/branches and authorized pipeline sources.
- Protect `.gitlab-ci.yml`, includes, and build/sign scripts with code review/approval.
- Use dedicated Runners or Runners with appropriate trust levels for signing/releases.
- Pin Cosign, Syft, builder images, and tool dependencies.
- Never consume caches or artifacts from untrusted pipelines as trusted inputs to signing jobs.
- Do not allow pipeline variables to override signer identities, issuers, or policies.
- Separate package publishing permissions from policy editing and production deploy permissions where possible.
- Maintain audit logs for signing jobs, tag creators, and deployments.

Verification jobs must also be protected. If an attacker can alter verification scripts to skip signatures or replace `EXPECTED_SIGNER_IDENTITY` with a wildcard, the deploy gate loses its value. Policy checkers and expected identities must reside in protected refs/repositories or controlled independent policy sources.

## 14. Diagnosing Signing or Verification Failures

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot obtain keyless certificate | Missing ID token, wrong audience, or issuer untrusted by Fulcio | Check `id_tokens`, `aud`, issuer, and Sigstore configuration |
| Cosign reports missing identity token | Token variable not passed or wrong flag/env | Check job token binding and Cosign version |
| Verify reports certificate identity mismatch | Expected identity does not match certificate subject | Inspect actual identity and narrow policy to the exact project/ref |
| Verify reports issuer mismatch | Wrong expected OIDC issuer or different GitLab instance | Check issuer URL and trust roots |
| Signature mismatch | File/image modified after signing or bundle belongs to a different artifact | Compare digests, pipeline IDs, and artifact producer |
| Bundle does not exist | Sign job failed to upload artifact or verify job pulled wrong dependency | Check `artifacts:paths`, `needs`, and retention |
| Image tag matches, but verification fails | Tag was updated to point to a different digest | Fetch and verify the digest; deploy by digest |
| Attestation is signed, but policy fails | Subject, commit, repository, or builder mismatch | Inspect predicate and policy checker |
| SBOM missing packages | Scan tool failed to detect layers/manifests or scanned wrong target | Verify scan source, image digest, and tool version |
| Deploy runs despite verify failure | `needs` lacks verify dependency, gate allows failure, or deploy has another path | Enforce verify dependency and remove bypasses |

Investigation workflow:

1. Confirm which artifact/image the build job produced and record its digest.
2. Verify the sign job ran on a protected ref and the exact commit.
3. Confirm the OIDC token had the right audience/issuer without printing tokens to logs.
4. Inspect the signature's signer certificate identity and issuer.
5. Match the bundle/signature against the exact binary or image digest.
6. Verify the attestation and inspect subject/source/builder/materials.
7. Confirm the deploy job has a mandatory dependency on the verification gate.
8. Record the policy version and rejection reason for controlled remediation.

## 15. Artifact Signing and Verification Checklist

- Identify the artifact types requiring signatures: binaries, archives, packages, or container images.
- Build once and test the exact artifact/digest to be released.
- Distinguish checksums from signatures; never use checksums alone as proof of origin.
- Choose keyless OIDC or managed keys in an HSM/KMS/secret store.
- Issue ID tokens only to signing jobs, with explicitly configured audience and issuer.
- Restrict signing jobs to protected refs/tags and authorized pipeline sources.
- Pin Cosign, builder images, and SBOM/provenance generation tools.
- Store signature bundles/attestations alongside packages or images with appropriate retention.
- Verify signatures, certificate identities, and OIDC issuers with narrow policies.
- Cross-check subject digest, source repository, commit, ref, and builder identity.
- Verify SBOM/provenance and validate predicate contents against requirements.
- Deploy the exact verified binary/image, preferring immutable image digests.
- Treat verification as a mandatory gate; verification failures must block deployment.
- Protect policies, CI configs, expected identities, and secrets from untrusted pipelines.
- Log verification results, package digests, pipeline IDs, and deployers.

Signing artifacts creates cryptographic proof of origin and integrity; pre-deployment verification turns that proof into an enforceable condition. When signer identities, issuers, digests, and provenance are checked against a trust policy, pipelines deploy only artifacts built, tested, and released through authorized workflows.
