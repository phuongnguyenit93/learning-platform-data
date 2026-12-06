# Recording Build Provenance from Commit to Artifact or Image

This lesson belongs to the **Supply Chain Checks** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate secure software delivery workflows.

When a package or container image is released, operations teams need to answer: which repository and commit did the build come from, which pipeline and job produced it, which builder and dependencies were used, what checks passed, and is the deployed artifact or image truly the output of that build? This collection of facts is called **build provenance**.

Provenance connects the steps in the supply chain:

**Commit -> Pipeline -> Job/build environment -> Dependencies -> Artifact or image -> Registry -> Deployment.**

Recording only a branch or tag name makes it difficult to determine the exact contents built because branches and tags can move. Recording only a checksum lets teams detect tampering without knowing who created the file. A solid provenance record combines immutable source identifiers, execution metadata, output digests, and appropriate cryptographic verification.

After this lesson, you will be able to:

- Identify the facts that must be recorded from source commit to artifact or container image.
- Use GitLab predefined variables to link repositories, commits, pipelines, and jobs.
- Create provenance manifests and checksums for packages.
- Attach OCI labels to images and capture image digests after pushing.
- Distinguish tags, digests, checksums, metadata, and signed attestations.
- Connect provenance with SBOMs, build attestations, and pre-deploy verification workflows.
- Trace a running artifact back to the exact commit and build run that created it.

## 1. What Questions Does Build Provenance Answer?

An artifact filename typically shows only a name and version, such as `app-2.4.1.tar.gz`. This name is insufficient to identify the source or build run. Two pipelines can generate files with the same name but different contents; a tag can be moved; a package can be replaced after upload.

Provenance records facts that establish the origin and path of an output:

| Information Group | Fields to Record | Purpose |
|---|---|---|
| Source | Project URL/path, full commit SHA, ref, repository | Identifies the source code that was built. |
| Invocation | Pipeline ID/URL, job ID/URL, pipeline source, timestamp | Locates the exact run in GitLab. |
| Builder | Runner/executor, build image, toolchain and versions | Identifies the environment that produced the output. |
| Dependencies | Lockfiles, package versions, base image, dependency digests | Identifies input materials of the build. |
| Build process | Commands or build type, build parameters affecting output | Explains how the output was constructed. |
| Subject | Artifact/image name and SHA-256 or OCI digest | Binds the record to the exact generated contents. |
| Verification | Tests, scans, SBOMs, signatures, and policy results | Shows which checks were executed. |
| Publication | Registry/repository, package version, publication timestamp | Tracks the output after leaving the build job. |

Not every project needs to store every field. Choose sufficient data for traceability, reproducibility, or verification according to the product's risk level. Avoid placing passwords, access tokens, private keys, or secret values into provenance.

~~~mermaid
flowchart LR
    A[Repository and commit SHA] --> B[GitLab pipeline]
    B --> C[Build job and builder]
    C --> D[Dependencies and build parameters]
    C --> E[Artifact or container image]
    E --> F[SHA-256 or OCI digest]
    B --> G[Pipeline/job metadata]
    D --> H[Provenance manifest]
    F --> H
    G --> H
    H --> I[Attestation and signature]
    E --> J[Registry]
    I --> J
    J --> K[Verify before deploy]
    K --> L[Deployment by digest]
~~~

## 2. Using GitLab Predefined Variables to Identify Source and Build

GitLab provides predefined CI/CD variables for the project, commit, ref, pipeline, and job. Use them to construct manifests without guessing branch names or IDs from logs.

| Variable | Meaning |
|---|---|
| `CI_PROJECT_ID` | Numeric project ID. |
| `CI_PROJECT_PATH` | Namespace/project path. |
| `CI_PROJECT_URL` | Repository/project URL. |
| `CI_COMMIT_SHA` | Full commit SHA of the source run by the pipeline. |
| `CI_COMMIT_REF_NAME` | Branch or tag name. |
| `CI_COMMIT_REF_SLUG` | Normalized ref suitable for resource names or URLs. |
| `CI_COMMIT_TAG` | Tag name when running on a tag; empty otherwise. |
| `CI_PIPELINE_ID` | Pipeline ID. |
| `CI_PIPELINE_URL` | Pipeline URL in GitLab. |
| `CI_PIPELINE_SOURCE` | Pipeline trigger source, such as `push`, `merge_request_event`, `schedule`, or `trigger`. |
| `CI_JOB_ID` | Running job ID. |
| `CI_JOB_URL` | Job URL in GitLab. |
| `CI_COMMIT_TIMESTAMP` | Timestamp when the commit was created. |

`CI_COMMIT_REF_NAME` is useful for human readability, yet it is not an immutable source identifier. When tracing a build, always record the full `CI_COMMIT_SHA`. Refs can be force-pushed or tags can be moved; the SHA identifies the exact commit used by the pipeline.

Example inspecting metadata in a job:

~~~sh
printf 'Project: %s\n' "$CI_PROJECT_PATH"
printf 'Commit: %s\n' "$CI_COMMIT_SHA"
printf 'Ref: %s\n' "$CI_COMMIT_REF_NAME"
printf 'Pipeline: %s\n' "$CI_PIPELINE_URL"
printf 'Job: %s\n' "$CI_JOB_URL"
printf 'Source: %s\n' "$CI_PIPELINE_SOURCE"
~~~

Do not dump the entire environment (`env` or `printenv`) into manifests or logs. Select only the necessary predefined variables because the job environment may contain credentials and sensitive data.

## 3. Creating a Provenance Manifest for Packages

For file-based packages like `.tar.gz`, `.zip`, `.jar`, or binaries, a straightforward approach is to produce:

- The artifact.
- The SHA-256 checksum of the artifact.
- A provenance manifest recording source, pipeline/job, and digests.

The example below assumes a Node.js build job producing `dist/app.tar.gz` with a `package-lock.json`. The build image requires `jq`, `sha256sum`, and project build tools.

~~~yaml
stages:
  - build
  - verify
  - release

build_package:
  stage: build
  image: registry.example.com/ci/node-build-tools:4.2.1
  script:
    - npm ci
    - npm test
    - npm run build
    - mkdir -p dist
    - tar -czf dist/app.tar.gz build/
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
    - ARTIFACT_SHA256="$(sha256sum dist/app.tar.gz | awk '{print $1}')"
    - LOCKFILE_SHA256="$(sha256sum package-lock.json | awk '{print $1}')"
    - CREATED_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    - |
      jq -n \
        --arg project_url "$CI_PROJECT_URL" \
        --arg project_path "$CI_PROJECT_PATH" \
        --arg project_id "$CI_PROJECT_ID" \
        --arg commit_sha "$CI_COMMIT_SHA" \
        --arg ref "$CI_COMMIT_REF_NAME" \
        --arg pipeline_id "$CI_PIPELINE_ID" \
        --arg pipeline_url "$CI_PIPELINE_URL" \
        --arg pipeline_source "$CI_PIPELINE_SOURCE" \
        --arg job_id "$CI_JOB_ID" \
        --arg job_url "$CI_JOB_URL" \
        --arg created_at "$CREATED_AT" \
        --arg artifact_sha256 "$ARTIFACT_SHA256" \
        --arg lockfile_sha256 "$LOCKFILE_SHA256" \
        '{
          schema_version: 1,
          source: {
            project_url: $project_url,
            project_path: $project_path,
            project_id: $project_id,
            commit_sha: $commit_sha,
            ref: $ref
          },
          invocation: {
            pipeline_id: $pipeline_id,
            pipeline_url: $pipeline_url,
            pipeline_source: $pipeline_source,
            job_id: $job_id,
            job_url: $job_url
          },
          builder: {
            image: "registry.example.com/ci/node-build-tools:4.2.1",
            created_at: $created_at
          },
          materials: [
            {
              name: "package-lock.json",
              digest: {sha256: $lockfile_sha256}
            }
          ],
          subject: [
            {
              name: "dist/app.tar.gz",
              digest: {sha256: $artifact_sha256}
            }
          ]
        }' > provenance.json
  artifacts:
    name: "package-$CI_COMMIT_SHA"
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
      - provenance.json
    expire_in: 30 days
~~~

This manifest is a custom project-defined structured example; it does not automatically become SLSA provenance or an attestation signed by GitLab. It captures the fields needed for traceability and can serve as input to a subsequent standard attestation step.

In production systems, pin the builder image by digest rather than relying only on a version tag. If using an image tag as shown, ensure tags are managed immutably or record the actual digest of the executed image. You can extend `builder` with Node.js/npm versions, OS details, Runner version, and build commands.

### Verifying the Manifest and Checksum

A verify job can validate the artifact and manifest:

~~~yaml
verify_package:
  stage: verify
  image: registry.example.com/ci/verification-tools:2.1.0
  needs:
    - job: build_package
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - EXPECTED_SHA="$(jq -r '.subject[0].digest.sha256' provenance.json)"
    - ACTUAL_SHA="$(sha256sum dist/app.tar.gz | awk '{print $1}')"
    - test "$EXPECTED_SHA" = "$ACTUAL_SHA"
    - test "$(jq -r '.source.commit_sha' provenance.json)" = "$CI_COMMIT_SHA"
    - test "$(jq -r '.source.project_path' provenance.json)" = "$CI_PROJECT_PATH"
~~~

The checksum confirms the inspected file has the same contents as recorded. Comparing commit and project confirms the manifest references the current pipeline's source. If an attacker can alter both the artifact and manifest in the same untrusted flow, these comparisons do not prove trustworthy provenance; signatures or attestations verified against an independent trust policy are needed.

## 4. Distinguishing Filenames, Versions, Tags, and Digests

These values often appear together but serve different purposes:

| Identifier | Example | Identifies Immutable Content? |
|---|---|---|
| Filename | `app.tar.gz` | No. Different contents can share the same filename. |
| Version | `2.4.1` | Not necessarily. Version conventions do not prevent package replacement. |
| Branch | `main` | No. Branches can advance to new commits. |
| Git tag | `v2.4.1` | Can be moved if the repository allows tag updates. |
| Commit SHA | `a1b2...` | Identifies a specific commit in the Git object database. |
| File SHA-256 | `sha256:...` | Identifies file contents by digest. |
| OCI image digest | `registry.example.com/app@sha256:...` | Identifies the manifest/image content in the registry. |

For packages, store the SHA-256 checksum alongside the artifact. For container images, store an image reference in the form `repository@sha256:digest`. Keeping commit-SHA tags helps human searching, while deployments should use verified digests.

Checksums do not authenticate who created a file. If an attacker can replace both the package and its checksum file, the new checksum will still match. Digital signatures or attestations verified against a trusted public key/identity bind the digest to the publisher.

## 5. Recording Source Metadata in Container Images with OCI Labels

OCI image labels store metadata directly inside the image config. Common standard Open Containers Initiative labels:

- `org.opencontainers.image.source`: source repository URL.
- `org.opencontainers.image.revision`: commit revision that built the image.
- `org.opencontainers.image.version`: version or release.
- `org.opencontainers.image.created`: creation timestamp.
- `org.opencontainers.image.title`: image or application name.
- `org.opencontainers.image.description`: description.
- `org.opencontainers.image.licenses`: applicable license.

Example Dockerfile:

~~~dockerfile
FROM nginx:1.27-alpine

ARG VCS_URL
ARG VCS_REF
ARG BUILD_VERSION
ARG BUILD_DATE

LABEL org.opencontainers.image.source="$VCS_URL" \
      org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.version="$BUILD_VERSION" \
      org.opencontainers.image.created="$BUILD_DATE"

COPY dist/ /usr/share/nginx/html/
~~~

The example uses a tag for readability. For reproducible builds, pin the base image by digest, such as `nginx@sha256:<verified-digest>`, and record that digest in provenance materials.

The build job passes values from GitLab:

~~~sh
docker build \
  --build-arg VCS_URL="$CI_PROJECT_URL" \
  --build-arg VCS_REF="$CI_COMMIT_SHA" \
  --build-arg BUILD_VERSION="$CI_COMMIT_SHA" \
  --build-arg BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  .
~~~

Labels let operators look up source details from an image using container tools. They are self-reported metadata from the builder, not independent proof: anyone with build permissions can set an incorrect commit SHA. Verify image digests and attestations when origin trust is required.

## 6. Pushing Images and Recording Digests

After pushing, the registry returns the image manifest digest. Use this digest as the identifier for the released output.

Example with Docker Buildx:

~~~sh
echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" \
  --username "$CI_REGISTRY_USER" \
  --password-stdin

docker buildx build \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --label "org.opencontainers.image.source=$CI_PROJECT_URL" \
  --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" \
  --metadata-file image-metadata.json \
  .

IMAGE_DIGEST="$(jq -r '."containerimage.digest"' image-metadata.json)"
test -n "$IMAGE_DIGEST"
test "$IMAGE_DIGEST" != "null"
printf '%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" > image-reference.txt
~~~

The commands above assume the job has Docker Buildx, appropriate daemon/builder access, and GitLab registry variables provided. For untrusted jobs, do not use privileged Runners or the Docker socket just to run this example; choose less-privileged builders and isolated Runners.

Store `image-reference.txt`, `image-metadata.json`, and `provenance.json` as artifacts. The deploy step reads the digest-pinned image reference:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"
./ci/deploy-image.sh "$IMAGE_REF"
~~~

Do not deploy using `latest` or branch tags when you need to guarantee the exact tested contents. Tags can point to a different digest after subsequent pushes; digests preserve image content identity.

## 7. Creating Provenance for Container Images

An image manifest should record at least:

- Repository and full commit SHA.
- Pipeline/job that created the image.
- Builder image or builder identity.
- Dependencies and base image digest.
- Image repository and digest returned after pushing.
- Completed test, scan, and SBOM steps.
- Creation timestamp and release details.

Example `subject` section in a manifest:

~~~json
{
  "source": {
    "project_url": "https://gitlab.example.com/team/web",
    "commit_sha": "a1b2c3d4e5f6..."
  },
  "invocation": {
    "pipeline_url": "https://gitlab.example.com/team/web/-/pipelines/1234",
    "job_url": "https://gitlab.example.com/team/web/-/jobs/5678"
  },
  "subject": [
    {
      "name": "registry.example.com/team/web",
      "digest": {
        "sha256": "0123456789abcdef..."
      }
    }
  ]
}
~~~

This is an abbreviated example illustrating the source/invocation/subject relationship. Systems must follow the chosen provenance schema for other tools to parse and verify automatically. For OCI images, the subject digest must be the actual pushed image digest, not a tag or the digest of a metadata file.

## 8. Distinguishing Manifests, Checksums, SBOMs, and Attestations

These pieces of evidence complement one another:

| Component | What It Records | Question Answered |
|---|---|---|
| Build manifest | Source, pipeline/job, builder, parameters, and output | In what context was the build created? |
| Checksum | Digest of a file or image | Does current content match the recorded value? |
| SBOM | Components, libraries, and dependencies inside the product | What does the product contain? |
| Provenance attestation | Structured relationship between subject, build process, and materials | From which source and builder was this output created? |
| Digital signature | Signature bound to a digest or attestation | Was the evidence signed by a trusted identity/key? |

An SBOM does not replace provenance: it describes components, not necessarily proving which commit and workflow created the artifact. A checksum does not replace a signature: it detects content modification when reference values are protected, without authenticating the creator. A signature does not prove a build is secure on its own: identity, source, builder, and policy must be verified.

## 9. Using in-toto/SLSA Provenance Attestations

When a standard format verifiable by external systems is required, provenance can be expressed as an in-toto Statement with a SLSA provenance predicate. The attestation binds to the subject digest and contains the build definition, resolved dependencies, and builder/invocation details.

Abbreviated example structure:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/team/web",
      "digest": {
        "sha256": "0123456789abcdef..."
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/buildtypes/gitlab-ci/v1",
      "externalParameters": {
        "repository": "https://gitlab.example.com/team/web",
        "ref": "refs/tags/v2.4.1"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://gitlab.example.com/team/web",
          "digest": {
            "gitCommit": "a1b2c3d4e5f6..."
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://gitlab.example.com/team/web/-/pipelines/1234"
      },
      "metadata": {
        "invocationId": "https://gitlab.example.com/team/web/-/jobs/5678"
      }
    }
  }
}
~~~

This structure is illustrative and not a complete attestation satisfying every SLSA level. In real implementations, populate all mandatory fields per the chosen schema version and build type, recording exact subject digests, resolved dependencies, and builder identity.

### Signing Attestations

Sigstore Cosign can create signatures/attestations for images. General example:

~~~yaml
attest_image:
  stage: release
  needs:
    - job: build_container_image
      artifacts: true
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - cosign attest --yes
        --identity-token "$SIGSTORE_ID_TOKEN"
        --type slsaprovenance
        --predicate provenance.json
        "$IMAGE_REF"
~~~

This job must receive `IMAGE_REF` and `provenance.json` from the job that built the image. Configure Sigstore/Fulcio/Rekor or equivalent signing infrastructure, appropriate issuer/audience settings, and a clear identity policy. Keyless signing syntax and capabilities depend on the Cosign version and Sigstore setup in use; check tool documentation before applying.

Never place long-lived signing keys in a repository or image. If using managed keys, store them in a secret manager or KMS/HSM and restrict signing access to trusted jobs. If using OIDC keyless signing, verify issuer, subject/identity, and audience rather than trusting merely that a token was issued by GitLab.

## 10. Verifying Provenance Before Release or Deployment

Provenance is only useful when the consumer checks it. Before deploying a package or image, verify:

1. Subject digest in the manifest/attestation matches the digest of the received artifact/image.
2. Source repository matches an authorized project.
3. Commit SHA belongs to an approved ref/tag.
4. Pipeline/job was created in a trusted project and workflow.
5. Builder identity, image, and toolchain are on the allowed list.
6. Dependencies/base images come from verified sources and digests.
7. Required tests, scans, policies, and approvals succeeded.
8. Attestation signature is valid for a trusted issuer, certificate identity, or public key.
9. Artifact/image is fetched from an authorized registry or storage location, not a substitute source.

Example verifying an image attestation with Cosign:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "$EXPECTED_CERTIFICATE_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
~~~

After signature validation succeeds, the system must still parse the predicate and enforce policy: do the project path, commit, ref, builder, and subject digest match expectations? Checking only that a valid signature exists is insufficient if any arbitrary identity is allowed to sign.

For file-based packages, verify checksums and detached signatures:

~~~sh
sha256sum -c app.tar.gz.sha256
gpg --verify app.tar.gz.sig app.tar.gz
~~~

Signature verification commands require a public key or trust store distributed via a trusted channel. Never fetch a public key from the same untrusted location as the package and trust it automatically.

## 11. Build Once, Promote the Same Artifact

A core supply chain principle is **build once, release the same output**. Do not rebuild from source in dev, staging, and production environments if the goal is to prove the production artifact is the exact artifact that was tested.

Recommended flow:

1. Build from a deterministic commit SHA.
2. Produce the artifact/image and digest.
3. Generate provenance, SBOM, and attestations.
4. Test the artifact, run scans, and verify provenance.
5. Promote the exact same artifact/image through staging and production.
6. Record the deployment environment, pipeline, and deployed digest.

Example release job reusing the artifact from the build job:

~~~yaml
release_package:
  stage: release
  needs:
    - job: build_package
      artifacts: true
    - job: verify_package
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./ci/publish-package.sh dist/app.tar.gz "$CI_COMMIT_TAG"
~~~

The release job consumes the package from the build job within the same pipeline and runs only on protected tags. In real systems, the publish script should check provenance and registry permissions before uploading. If staging and production use images, deploy by verified `repository@sha256:digest` rather than rebuilding or using moving tags.

## 12. Linking Provenance with SBOMs and Check Results

Provenance tells how an artifact was created; an SBOM describes the dependencies inside the artifact. Both pieces of evidence should reference the same subject digest.

Example CycloneDX SBOM generation job:

~~~yaml
generate_sbom:
  stage: verify
  script:
    - ./ci/generate-sbom.sh --format cyclonedx --output gl-sbom.cdx.json
  artifacts:
    reports:
      cyclonedx: gl-sbom.cdx.json
    paths:
      - gl-sbom.cdx.json
~~~

Ensure the SBOM is generated from the exact released artifact/image, not merely from the source tree if the build fetches dependencies or generates runtime content. Record the subject digest in provenance and store links to the corresponding SBOM, scan reports, and test results.

If the artifact changes after the SBOM is generated, the old SBOM no longer accurately describes the new output. When rebuilding or updating dependencies, regenerate the SBOM and provenance for the new digest.

## 13. Risks and Limitations of Provenance

Provenance improves traceability, yet it does not make a build secure on its own.

| Risk | Why It Matters | Mitigation |
|---|---|---|
| Self-declared manifest inaccuracy | A job can record an incorrect commit or builder. | Generate from predefined variables, verify source, and sign with a trusted identity. |
| Compromised build job | An attacker can produce a malicious artifact with syntactically valid provenance. | Isolate Runners, protect source, and restrict job permissions. |
| Moved tags | The same tag can later point to different content. | Record commit SHA and digest; deploy by digest. |
| Replaced artifact | Files in storage/registry may differ from verified files. | Check digests at every consumer point and use controlled storage/registries. |
| Leaked signing key | An attacker can sign forged provenance. | Use KMS/HSM or keyless OIDC, restrict signing permissions, and rotate/revoke on incidents. |
| Untrusted builder | A modified builder can produce malicious output while logging valid metadata. | Use managed builders, pin images, record identities, and enforce policy. |
| Altered dependencies | Builds depend on unpinned packages or base images. | Lock dependencies, record digests/versions, and prefer verified sources. |
| Detached provenance | Valid attestation attached to a different image/package. | Enforce exact subject digest match against the deployed output. |

A self-generated manifest within the same job is a starting point for traceability. Higher assurance requires standardized attestations, verifiable signatures, trusted builders, and independent policies at publication and deployment.

## 14. Designing Provenance for GitLab CI/CD

When introducing provenance to a module or project:

1. **Choose the subject:** determine which artifact or image requires traceability.
2. **Record source:** store project URL/path, full commit SHA, and ref.
3. **Record invocation:** pipeline ID/URL, job ID/URL, pipeline source, and timestamp.
4. **Record builder:** builder image, Runner/executor, toolchain, and build type.
5. **Record materials:** lockfiles, dependency versions, base image, and digests.
6. **Produce output:** build the artifact/image once and compute its checksum or digest.
7. **Create manifest:** link source, invocation, builder, materials, and subject.
8. **Create SBOM/test evidence:** bind results to the exact subject digest.
9. **Sign attestation:** use a managed identity or key; keep keys out of repositories.
10. **Verify:** check signatures, source, builder, digest, and policy prior to publish/deploy.
11. **Promote:** reuse the same artifact/image digest across environments.
12. **Retain evidence:** keep provenance, SBOMs, signatures, and metadata per audit/traceability retention policies.

## 15. Self-Check

**Scenario 1:** Two pipelines run on the `main` branch at different times. Why is recording `CI_COMMIT_REF_NAME=main` insufficient for traceability?

Answer: the `main` branch can point to different commits after each push. You must record the full `CI_COMMIT_SHA` to identify the exact source built.

**Scenario 2:** A package has a matching SHA-256 checksum file. Can you conclude the package was produced by a trusted pipeline?

Answer: not yet. A checksum confirms contents match a reference value, but if both package and checksum were replaced together, they will still match. A signature or attestation from a trusted identity and a source-verification policy are required.

**Scenario 3:** Image `web:v2.4.1` was tested in staging. Why should production deploy by digest?

Answer: a tag can be updated to point to another image. A digest uniquely identifies specific image contents, ensuring production runs the exact tested output.

**Scenario 4:** An OCI label records `org.opencontainers.image.revision` with the right commit SHA. Does this prove the image was built from that commit?

Answer: no. Labels are builder-declared metadata and can be forged. Link the image digest to a signed provenance attestation and verify the builder/source identity.

**Scenario 5:** An SBOM was generated from the source tree, but the image build installs additional packages in the Dockerfile. Can that SBOM be considered a complete description of the image?

Answer: no. Generate or supplement the SBOM to reflect the actual components inside the final artifact/image and bind it to the subject digest.

**Scenario 6:** Both staging and production rebuild from the same Git tag. Why is this weaker than "build once, promote the same artifact"?

Answer: dependencies, base images, toolchains, or tags can change between two builds, producing different outputs. Building once, storing the digest, and promoting the same artifact helps prove production uses the exact tested contents.

Recording provenance turns an artifact or image into an output traceable back to its commit, pipeline, job, builder, and dependencies. Combined with immutable digests, SBOMs, signed attestations, and pre-deployment verification policies, teams can prove released products originate from the right trusted build.

## References

- [GitLab: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab: Container registry](https://docs.gitlab.com/user/packages/container_registry/)
- [Open Containers Initiative: Image specification](https://github.com/opencontainers/image-spec)
- [SLSA: Provenance](https://slsa.dev/spec/v1.1/provenance)
- [in-toto Attestation Framework](https://github.com/in-toto/attestation)
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/)
- [CycloneDX](https://cyclonedx.org/)
