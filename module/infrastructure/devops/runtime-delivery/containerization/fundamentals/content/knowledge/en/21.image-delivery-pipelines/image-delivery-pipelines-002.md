# Using the Same Image Artifact Across Test and Deployment Environments

In the **Integrating Images into Continuous Integration and Delivery** chapter, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. A reliable image delivery process must ensure that the artifact tested in an earlier environment is the exact same artifact promoted to subsequent environments.

The core principle is **build once, verify once by artifact identity, and promote the exact same artifact across environments**. Development, test, staging, and production may use different configurations, secrets, endpoints, data, and resource limits, but the image digest for a given release should remain unchanged. If rebuilt separately for each environment, even from the same source commit, the output can differ due to changes in the base image, package repositories, dependencies, build tools, or build timing.

This lesson explains how to identify artifacts by digest, publish to a registry, record test evidence, promote across stages, manage configuration differences, control release permissions, and handle rollbacks.

## 1. Why Use the Same Artifact?

A container image is the output of a build process. It can contain application binaries, runtimes, libraries, OS packages, scripts, and metadata. Once built, the image is stored in a registry and can be deployed across multiple environments.

If each environment builds its own image, subtle differences can alter its contents:

- The base image tag now points to a new digest.
- The package repository has updated packages.
- Dependencies do not have pinned versions.
- Build tools or compilers differ in version.
- Build arguments or environment variables alter the output.
- Files fetched from URLs change over time.
- The build context contains different files.
- Builds occur on different platforms or toolchains.

As a result, the image that passed integration tests may not match the image running in production. When an incident occurs, operations teams struggle to prove which artifact was actually tested.

Building once and promoting the same digest establishes a clearer chain of evidence:

1. The source revision is fixed.
2. The pipeline builds the image and captures its digest.
3. The image is scanned and verified for signatures, SBOM, and policy compliance.
4. The image digest is deployed to the test environment.
5. Test evidence is bound to that digest.
6. The exact same digest is promoted to staging and production.
7. Deployment records log the digest, configuration, and outcomes.

~~~mermaid
flowchart LR
    S[Source commit] --> B[Build image once]
    B --> R[Push to registry]
    R --> D[Lock image digest]
    D --> V[Scan and verify]
    V --> T[Deploy test]
    T --> I[Integration / acceptance tests]
    I --> G{Gates pass?}
    G -->|No| X[Block release]
    G -->|Yes| P[Promote same digest]
    P --> ST[Staging]
    ST --> A[Approval]
    A --> PR[Production]
~~~

## 2. Distinguishing Source Revision, Tag, and Digest

Three identifiers frequently appear in pipelines with distinct meanings:

| Identifier | Example | Meaning |
| --- | --- | --- |
| Source revision | Git commit SHA | Identifies the source code state used for the build |
| Image tag | `orders-api:2.4.0` | Human-readable name that can be updated to point to another artifact |
| Image digest | `orders-api@sha256:...` | Content identifier of a manifest or image index via hash |

Tags are useful for operators and release communication, but they are not immutable identifiers. If a registry permits tag overwrites, the same tag can point to different images at two different points in time.

A digest identifies the contents of a manifest or index. When a digest is used in a deployment manifest, the runtime pulls the exact referenced artifact, provided the registry still retains it and the digest is verified.

Examples:

~~~text
registry.example.com/team/orders-api:2.4.0
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Store both the tag and the digest in release metadata. The tag helps lookup; the digest is the key proving which image was tested and deployed.

### Capturing the Digest After Pushing

With Docker Buildx, the pipeline can export build metadata:

~~~bash
docker buildx build \
  --tag registry.example.com/team/orders-api:2.4.0 \
  --push \
  --metadata-file build-metadata.json \
  .
~~~

Then read the digest from the metadata according to your Buildx version's schema, or fetch the digest from the registry. Never derive a digest from a tag or assume a tag has not been updated.

You can inspect the image in the registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:2.4.0
~~~

Record the returned digest along with the source commit and build run ID. Even if the tag is re-pushed later, the older release record retains the original digest.

## 3. Building Once and Publishing to the Registry

A pipeline should build the image from an identified source revision and publish it to a registry with access controls.

Example build pipeline:

~~~bash
set -euo pipefail

IMAGE_REPO=registry.example.com/team/orders-api
IMAGE_TAG=2.4.0

docker buildx build \
  --tag "$IMAGE_REPO:$IMAGE_TAG" \
  --push \
  --provenance=true \
  --sbom=true \
  .
~~~

This is an illustrative skeleton. A real pipeline needs to derive the tag from a release version or commit, authenticate with the registry, pin the builder version, and capture the digest from the output. Do not use mutable tags such as `latest` as the sole key for a release.

The registry needs the following controls:

- Authentication for CI and deployment agents.
- Authorization separating push, pull, delete, and administrative permissions.
- TLS for data in transit.
- Audit logging for push/delete/tag operations.
- Retention policies that do not delete images currently deployed or needed for rollback.
- Replication/caching if multiple environments or geographic regions require access.
- Immutable tag policies if supported by the registry.
- Protection for attestations, signatures, and SBOMs accompanying the artifact.

Separate build/push permissions from deploy permissions. The build pipeline may be allowed to push images to a release repository; the deployment identity only needs to pull approved artifacts. This reduces the risk of a compromised runtime workload overwriting released images.

## 4. Verifying the Artifact Before Entering the Test Environment

Do not deploy an image merely because the build command exited successfully. Before testing, verify the artifact:

| Check | Evidence |
| --- | --- |
| Identity | Repository, tag, manifest/index digest |
| Platform | Published OS, architecture, and variant |
| Source | Commit/revision and build context |
| Provenance | Builder, workflow, source, and build parameters |
| SBOM | Component list bound to the exact digest |
| Vulnerability | Scanner results and policy decision |
| Signature | Trusted signer identity or key |
| Image configuration | Entrypoint, user, exposed ports, and metadata |
| Build result | Build ID, timestamp, and logs |

If the pipeline signs images, verify the signature against configured policy. Example with Cosign and a public key:

~~~bash
cosign verify \
  --key cosign.pub \
  registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

When using keyless signing, the verifier must check the allowed certificate identity, issuer, and workflow identity. Do not accept a signature just because a signature exists; determine who is authorized to release the artifact.

Provenance indicates which source and process created the artifact. The SBOM describes the detected components. Vulnerability scanning matches that inventory against vulnerability data. These pieces of evidence complement one another and must all point to the exact same digest.

## 5. Testing the Image by Digest

The test environment should deploy the image using the verified digest. Example:

~~~bash
docker pull registry.example.com/team/orders-api@sha256:IMAGE_DIGEST

docker run -d \
  --name orders-api-test \
  --env-file ./environments/test.env \
  --publish 127.0.0.1:18080:8080 \
  registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

`IMAGE_DIGEST` is a placeholder and must be replaced by the pipeline with the actual digest. Never let release scripts run with a literal placeholder string.

Tests should include layers appropriate to the application:

- Smoke tests verifying the process starts and basic endpoints respond.
- Integration tests verifying connections to databases, queues, caches, or dependent services.
- Contract tests verifying API compatibility with related clients/services.
- Functional tests checking core business workflows.
- Security tests verifying configuration, permissions, and attack surface.
- Performance/load tests checking latency, throughput, and resource behavior.
- Migration tests checking schema upgrades and backward compatibility.
- Restart/recovery tests checking processes and data after container recreation.

Test results must record the image digest. If a test report only records a tag, it is impossible to be certain later which content was tested if the tag changes.

### Binding Test Evidence to the Digest

A minimal test record might contain:

~~~yaml
test_run:
  application: orders-api
  environment: test
  image:
    repository: registry.example.com/team/orders-api
    digest: sha256:IMAGE_DIGEST
    platform: linux/amd64
  source_revision: abc123def456
  config_revision: test-config-42
  pipeline_run: ci-1842
  suites:
    smoke: passed
    integration: passed
    contract: passed
    security: passed
  completed_at: "2026-12-01T08:30:00Z"
~~~

Values are illustrative. The test system must generate the record automatically from the actual artifact and run results, never filled in manually from memory.

## 6. Promoting the Same Digest Across Environments

Promotion is changing the approval status or deployment scope of an existing artifact. Promotion does not require rebuilding the image.

Example of a release progressing through three environments:

| Stage | Image digest | Environment configuration | Gate |
| --- | --- | --- | --- |
| Test | Digest A | Test database, mock endpoints, verbose logging | Smoke and integration |
| Staging | Digest A | Anonymized data, production-like endpoints | Acceptance, load, and security |
| Production | Digest A | Production secrets, production resource limits and policies | Approval and production checks |

The digest stays identical; configuration is selected per environment. If staging needs a different image to fix a bug, that is a new artifact and must pass through the corresponding gates again.

Promotion workflow:

1. Select a release record that passed prior gates.
2. Confirm the digest in the record exists in the registry.
3. Verify signatures, provenance, and SBOM.
4. Confirm test evidence references the exact digest.
5. Render configuration for the target environment.
6. Check secret references, volumes, networks, and resource settings.
7. Require approval if mandated by policy.
8. Deploy the approved digest.
9. Run smoke/health checks.
10. Record the deployment record and outcomes.

### Do Not Rebuild at Later Stages

If a pipeline runs a separate build when moving from staging to production, even from the same source commit, the artifact may differ. Doing so breaks the link between test evidence and the production artifact.

Instead, carry the same digest across stages. If a rebuild is strictly necessary, create a new release candidate, capture the new digest, and re-run required verification/testing steps.

## 7. Environment Differences Live in Configuration

Using the same image does not mean every environment must be identical. Each environment may require different endpoints, secrets, log levels, resources, domains, or policies.

Configurations that typically differ:

- Database, queue, cache, and dependent service URLs.
- Secret references/versions.
- Feature flags and business configuration.
- Log levels and telemetry endpoints.
- CPU/memory limits and replica counts.
- Public ports, ingress/routes, and network policies.
- Volume/storage classes and backup policies.
- Autoscaling and rollout parameters.
- Rate limits, timeouts, and retry policies.

These values must be managed as versioned configuration. Never bake production endpoints or credentials into the image. If configuration changes, record the config revision or checksum alongside the deployment record.

~~~mermaid
flowchart TD
    I[Verified Image Digest A] --> T[Test deployment]
    I --> S[Staging deployment]
    I --> P[Production deployment]
    T --> TC[Test config + test secrets]
    S --> SC[Staging config + staging secrets]
    P --> PC[Production config + production secrets]
~~~

## 8. Managing Environment Variables and Secrets

Not all configuration data carries the same sensitivity:

- Non-sensitive values like log levels or feature flags can reside in config files.
- Internal endpoints may require restricted read access without necessarily being secrets.
- Passwords, API tokens, private keys, and certificate private keys require a secret manager or secret mount mechanism.
- Release records should only store secret references/versions, never secret values.

In Docker Compose, separate environment files can be used per environment:

~~~bash
docker compose --env-file environments/test.env \
  -f compose.yaml \
  up -d
~~~

The `test.env` file must be managed under appropriate policies; never commit real credentials. Note that the file used for Compose interpolation and variables passed into the container are two potentially distinct concepts; declare service environments explicitly.

For secrets, use Compose secrets or secret manager integration depending on the environment. Example of a secret mounted as a file:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
    environment:
      APP_ENV: staging
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/staging-db-password.txt
~~~

This example assumes the application supports the `DB_PASSWORD_FILE` variable. In production, provide secrets from a secret manager or platform secret management system; source files must not be committed to the repository.

Secret rotation can occur without rebuilding the image. Record the secret version/reference used, verify the application reads the new secret, and revoke the old version after rollout completes.

## 9. Rendering and Validating Configuration Before Deployment

Deployment configuration should be rendered from versioned sources. Before applying, check:

- The image reference is an approved digest.
- The platform matches the node/daemon.
- Required variables are supplied.
- Secret references exist and the workload identity has read permissions.
- Volumes and mount sources are valid.
- Ports do not conflict.
- CPU/memory/PID limits are reasonable.
- Healthchecks and dependency conditions are accurate.
- Security options and user settings are appropriate.
- No secret values appear in outputs or logs.

With Compose:

~~~bash
docker compose --env-file environments/staging.env \
  -f compose.yaml \
  config --quiet
~~~

You can list image references:

~~~bash
docker compose --env-file environments/staging.env \
  -f compose.yaml \
  config --images
~~~

If you need to view the interpolated configuration, handle the output in a secure environment. Never print full configuration to CI logs if it could contain secrets.

With Kubernetes, validate manifests against cluster schemas/tooling and policies before applying. Check the image digest, namespace, service account, secret references, volume claims, and resource requests/limits.

## 10. Example Pipeline Promoting an Image Through Test, Staging, and Production

An overview of a pipeline:

~~~text
BUILD
  - checkout source commit
  - resolve locked dependencies
  - build image
  - push image
  - capture immutable digest

VERIFY
  - inspect image manifest and platforms
  - generate SBOM
  - scan vulnerabilities and licenses
  - verify/sign image and attestations
  - store build metadata

TEST
  - deploy digest to test environment
  - run smoke and integration tests
  - attach test evidence to digest
  - block on failed policy or tests

STAGING
  - promote the same digest
  - apply staging configuration and secrets
  - run acceptance, load and security checks
  - collect release approval

PRODUCTION
  - promote the same digest
  - apply production configuration and secrets
  - perform controlled rollout
  - verify health and business smoke tests
  - store deployment record
~~~

The pipeline must pass the digest across stages using artifact metadata or a release manifest. Never look up the image by tag again at each stage because tags can change.

A release manifest might contain:

~~~yaml
release:
  name: orders-api
  version: "2.4.0"
  source_revision: abc123def456
  image:
    repository: registry.example.com/team/orders-api
    tag: "2.4.0"
    digest: sha256:IMAGE_DIGEST
    platforms:
      - linux/amd64
      - linux/arm64
  evidence:
    sbom: orders-api.sbom.cdx.json
    signature: verified
    provenance: verified
    vulnerability_policy: passed
  tests:
    test_run: ci-1842
    staging_run: deploy-581
    result: passed
~~~

This manifest is release metadata, not a configuration file containing secrets. The pipeline must generate its contents from actual results and preserve history for each release.

## 11. Multi-Platform Images and Digest Promotion

A multi-platform image can be published as an OCI image index containing child manifests for `linux/amd64`, `linux/arm64`, or other platforms.

When promoting, understand what the digest references:

- **Index digest:** content of the index listing multiple child manifests.
- **Platform manifest digest:** content of the image for one specific platform.

If the same index digest is deployed on `amd64` and `arm64` nodes, the runtime can select the corresponding child manifest. However, test evidence must prove that critical platforms were tested. Testing only `amd64` is insufficient to conclude that `arm64` binaries work.

Inspect the image:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:2.4.0
~~~

Store both the index digest and the platform manifest digests in release metadata when traceability is needed. Do not replace the digest with a tag when transitioning between stages.

For workloads with specific platform requirements, configure the platform in the deployment and verify node architecture. If an image only has a single platform, the pipeline must block promotion to environments with incompatible nodes.

## 12. Access Control in the Delivery Process

A secure workflow should separate roles:

| Identity | Required Permissions |
| --- | --- |
| Build runner | Read source/dependencies, build, and push to designated repository |
| Scanner/verifier | Pull image, read SBOM/attestation, and submit results |
| Release approver | Approve promotion according to policy |
| Deployment runner | Pull approved artifact and update workload |
| Runtime workload | Receive access only to required dependencies and secrets |
| Registry administrator | Manage retention, repositories, and access policies |

Do not use a single registry administrator credential for all pipelines. Build credentials should not have permission to delete production images; runtime workloads should not have permission to push images; deployment runners do not need permission to modify repositories.

Use short-lived credentials or workload identities if supported by the platform. Audit logs must show which identity pushed an artifact, signed an image, approved a release, and deployed which digest.

## 13. Retention and Retrievability of Older Artifacts

Promoting the same digest only works if the registry still stores the corresponding image and metadata. Retention policies need to balance storage capacity with rollback and investigation needs.

Retain:

- Image digests currently running in production.
- Images from previous releases within the rollback window.
- Associated SBOMs and provenance/attestations.
- Signatures and certificate/identity metadata needed for verification.
- Build logs and test evidence according to policy.
- Release manifests and deployment records.
- Images required for incident investigation or audit compliance.

Do not delete an image just because its tag was removed. A digest may still be referenced by a deployment. Before garbage collection, check deployment inventory, release retention, and any legal/security holds.

## 14. Rolling Back to a Previously Tested Artifact

Rollbacks should select a previously verified release record, then redeploy that exact digest alongside compatible configuration.

Workflow:

1. Identify the current release and the failure requiring rollback.
2. Look up the previous release record.
3. Verify the old image digest still exists in the registry.
4. Verify signature/provenance against current policy.
5. Restore the corresponding deployment configuration revision.
6. Verify secret references remain valid.
7. Check database schema/migration compatibility with the older application version.
8. Deploy the old digest.
9. Wait for health/readiness and run smoke tests.
10. Record the rollback event and outcome.

Rolling back an image does not automatically restore databases, volumes, or secrets. If a migration is not backward-compatible, a separate plan is needed to handle schema/data. Do not automatically restore snapshots without evaluating data written after the snapshot timestamp.

~~~mermaid
flowchart TD
    A[New release fails] --> B[Read deployment/release record]
    B --> C[Select previously tested digest]
    C --> D[Check registry and signature]
    D --> E[Restore config revision]
    E --> F[Check secret and schema compatibility]
    F --> G[Deploy old digest]
    G --> H[Health + smoke test]
    H --> I[Record rollback outcome]
~~~

## 15. Situations That Break Cross-Environment Consistency

| Symptom | Cause | Prevention |
| --- | --- | --- |
| Tests pass but production fails due to different binary | Rebuilt image in production | Promote the same digest |
| Same tag but different digest | Mutable tag or re-pushed tag | Store and deploy digests |
| Staging uses newer base image than test | Separate stage builds or unpinned dependencies | Build once, pin inputs |
| Production missing package/manifest | Published single platform only | Build and verify multi-platform index |
| Staging config accidentally used in production | Unclear overrides or bad merge | Separate config by environment, validate |
| Secret missing in target environment | Secret/reference not provisioned | Gate checking secrets pre-deploy |
| Cannot roll back to older image | Registry retention deleted artifact | Retain digests per release/rollback policy |
| Test report cannot trace back to image | Report only recorded tag | Bind test evidence to digest |
| Production drift compared to Git | Direct runtime modification | Desired-state source and drift detection |
| Signature verification fails at later stage | Different trust policies/keys/certificates | Standardize verifier policy and identity |
| Incomplete multi-arch testing | Tested single platform only | Test natively on each critical platform |

## 16. Pre-Promotion Checklist

| Item | Question |
| --- | --- |
| Source | Has the source revision been recorded? |
| Build | Are build inputs and builder version controlled? |
| Artifact | Was the digest captured from output/registry and stored? |
| Registry | Are the artifact and attestations still accessible? |
| Platform | Do all target platforms have manifests and test evidence? |
| Signature | Have signer identity and signature been verified? |
| Provenance | Does build provenance meet policy? |
| SBOM | Is the SBOM bound to the exact digest? |
| Security | Has vulnerability/license policy passed or received valid exception? |
| Tests | Do smoke, integration, contract, and acceptance tests reference the digest? |
| Config | Has the config revision been reviewed and validated? |
| Secrets | Are secret references/versions available and readable by workload identity? |
| Storage | Are volumes, backups, and migration plans ready? |
| Runtime | Are user, capabilities, limits, healthcheck, and network policies correct? |
| Approval | Does the release have required approvals? |
| Rollback | Are the digest, config revision, and data needed for rollback available? |
| Record | Have release/deployment records been completely saved? |

## Common Misconceptions

**"Same source commit means same image."** Build inputs, base images, dependency repositories, platforms, and builders can differ. Only the digest identifies artifact content.

**"Version tags are immutable."** Tags can be updated according to registry permissions. Use digests in deployments.

**"Each environment needs a separate image build to change configuration."** Environment configuration should be injected at deploy time. Do not bake environment endpoints or secrets into the image.

**"Promoting means copying source to the next stage."** Promoting means moving the exact verified artifact to a new deployment scope, accompanied by evidence and approvals.

**"Tests passing on amd64 prove arm64 works too."** Native binaries and dependencies can differ. Test on actual target platforms.

**"Having a signature means the image is secure."** A signature verifies origin and integrity under a trust policy; SBOMs, vulnerability scans, tests, and secure runtime configurations are still required.

**"Rolling back the old digest is enough."** Compatible configuration must also be restored, alongside evaluating secrets, schemas, and volumes/data.

**"Having the old tag in the registry is enough for rollback."** Tags can be overwritten or deleted. Preserve digests, release records, and retention policies.

## Conclusion

Using the same image artifact across environments ensures that the tested image is the exact image released. The pipeline must build from a controlled source revision, push to the registry, capture the digest, verify signatures/provenance/SBOMs, and bind all test evidence to that digest. When promoting, keep the digest constant and change only configuration, secret references, endpoints, resources, and policies per environment.

To make the process repeatable, version deployment configurations, separate build and deploy permissions, verify platforms, retain artifacts per retention policies, and store release records. Before every promotion, verify the artifact, test evidence, config, secrets, volumes, and rollback path. When issues occur, restore the stored digest alongside compatible configuration while evaluating schemas and persistent data. This practice establishes a chain of evidence from source to runtime and reduces the risk of test and production environments running two different images.
