# Scanning Dependencies or Images and Storing Verification Evidence

## Learning Objectives

After this lesson, you will be able to:

- Design a dependency and container image scanning pipeline for services in Backstage.
- Distinguish SBOMs, vulnerability reports, scan results, and build provenance.
- Scan source trees or lockfiles before building, then scan images by digest.
- Export JSON reports and CycloneDX or SPDX SBOMs.
- Establish policy gates by severity with time-bound exceptions.
- Store evidence in an artifact store or OCI registry with appropriate retention.
- Sign attestations to bind verification results to image digests.
- Publish metadata and evidence links through the Software Catalog.
- Surface scan statuses inside Backstage via plugins or dashboards.
- Protect webhooks, credentials, and verification data in CI/CD.

## 1. Why Scan and Store Evidence?

Backstage provides the Software Catalog to manage Components, APIs, Resources, and relationships between them. CI/CD is responsible for building, testing, scanning, and releasing artifacts. Combining these two parts lets developers see which image their service is running, the latest security check results, and where verification evidence is stored.

In **DEVOPS_BACKSTAGE**, a service like `orders-api` can be built into a container image, deployed through a pipeline, and displayed in the Catalog. Each build must generate traceable evidence answering:

- Which source commit was scanned?
- Which packages constitute direct and transitive dependencies?
- Which image digest was verified?
- Which tool and vulnerability database versions were used?
- How many vulnerabilities exist per severity level?
- Did the policy gate PASS or FAIL?
- Were any exceptions approved, by whom, and when do they expire?
- Where are the SBOM, scan report, and build provenance stored?
- Can the evidence be verified as belonging to the exact deployed image?

If only a line saying "scan passed" is stored in pipeline logs, organizations struggle to audit results after logs expire or images are re-tagged. Evidence should be bound to commits and immutable image digests, complete with checksums, timestamps, tool versions, and execution origins.

## 2. Distinguishing Types of Evidence

Do not treat SBOMs, vulnerability reports, and attestations as the same document type.

| Evidence | Contents | Question Answered |
| --- | --- | --- |
| SBOM | List of components, packages, versions, and dependency relationships | What components make up the software? |
| Vulnerability report | CVEs, severities, fix status, and affected packages | What security risks exist in the components at scan time? |
| License report | Dependency licenses and related policies | Do any components violate licensing policies? |
| Build provenance | Source, workflow, builder, and artifact creation details | Where and through what process was the artifact built? |
| Scan attestation | Signed scan outcome bound to a subject digest | Who or which workflow attests the artifact was checked? |
| Exception record | Risk acceptance rationale, approver, and expiration | Why is an unresolved finding permitted to release? |

An SBOM describes components; it does not prove software is vulnerability-free. A vulnerability report describes results of a point-in-time scan against a database and policy; it does not guarantee new vulnerabilities will not emerge later. Attestations verify the origin and integrity of claims, yet a signature cannot make scan results accurate if the scanner or workflow was misconfigured.

## 3. Pipeline Architecture and Evidence Storage

Reference verification flow:

~~~mermaid
flowchart TD
    COMMIT[Source commit]
    DEP[Dependency and source scan]
    SBOM1[Source SBOM]
    BUILD[Build container image]
    PUSH[Push image to registry]
    DIGEST[Resolve immutable image digest]
    IMG[Image vulnerability scan]
    SBOM2[Image SBOM]
    GATE[Policy gate]
    STORE[Evidence store]
    SIGN[Signed scan attestation]
    CATALOG[Backstage Catalog metadata]
    UI[Security status plugin]
    DEPLOY[Deploy exact image digest]
    COMMIT --> DEP
    DEP --> SBOM1
    DEP --> BUILD
    BUILD --> PUSH
    PUSH --> DIGEST
    DIGEST --> IMG
    DIGEST --> SBOM2
    IMG --> GATE
    SBOM1 --> STORE
    IMG --> STORE
    SBOM2 --> STORE
    GATE --> STORE
    GATE --> SIGN
    STORE --> CATALOG
    SIGN --> CATALOG
    CATALOG --> UI
    GATE -->|PASS| DEPLOY
    GATE -->|FAIL| STOP[Stop release and retain evidence]
~~~

Steps should remain clearly separated:

1. Scan source and dependencies before building.
2. Generate an SBOM of the source or dependency graph.
3. Build the image and push it to the registry.
4. Retrieve the actual digest from the registry.
5. Scan the image by digest, never solely by an overwritable tag.
6. Generate an SBOM of the image.
7. Evaluate policies and exceptions.
8. Store all reports regardless of whether the policy PASSes or FAILs.
9. Sign an attestation linking report checksums to the image digest.
10. Update the evidence index so Backstage displays status.
11. Deploy only the exact digest that passed the policy gate.

Do not let a failing scan halt the pipeline before saving reports. Separate evidence collection from the release decision step; use the CI provider's `always`, `finally`, or cleanup stage mechanisms to upload reports even when the scanner exits non-zero.

## 4. Choosing a Scanning Tool

Backstage does not mandate a specific scanner. Organizations can use Trivy, Grype, OSV-Scanner, Dependency-Track, or registry/cloud platform scanners. What matters is that the pipeline outputs formats that can be stored and linked to artifacts.

Examples in this lesson use Trivy:

| Scope | Command | Purpose |
| --- | --- | --- |
| Source/dependency | `trivy fs` | Scans packages, secrets, misconfigurations, and licenses per config |
| Container image | `trivy image` | Scans OS packages and libraries inside the image |
| Source SBOM | `trivy fs --format cyclonedx` | Generates dependency list from source tree |
| Image SBOM | `trivy image --format cyclonedx` | Generates package list inside image |
| Scan from SBOM | `trivy sbom` | Re-scans a previously stored SBOM |

Trivy supports CycloneDX and SPDX SBOMs. With `--format cyclonedx`, Trivy generates an SBOM; this mode does not automatically include vulnerability scanning. If a CycloneDX Bill of Vulnerabilities is desired, enable the corresponding scanners. Therefore, simple and auditable workflows typically store the SBOM and vulnerability report as two separate artifacts. [Trivy SBOM](https://trivy.dev/docs/latest/supply-chain/sbom/)

### 4.1. Scanning Dependencies from the Source Tree

Run the scanner in the repository directory containing the lockfile:

~~~bash
mkdir -p evidence

trivy fs \
  --scanners vuln,misconfig,secret,license \
  --format json \
  --output evidence/dependency-scan.json \
  .
~~~

Generate the SBOM separately:

~~~bash
trivy fs \
  --format cyclonedx \
  --output evidence/dependencies.cdx.json \
  .
~~~

If SPDX JSON is needed:

~~~bash
trivy fs \
  --format spdx-json \
  --output evidence/dependencies.spdx.json \
  .
~~~

Place scans on a source checkout with a committed lockfile so dependency results are reproducible. For JavaScript, account for Yarn/npm/pnpm lockfiles and whether installing dependencies alters the package tree. Do not scan a build directory stripped of manifests and lockfiles and conclude dependency scanning is complete.

### 4.2. Scanning Container Images

After building and pushing the image, extract the digest from the registry:

~~~bash
IMAGE=registry.example.internal/platform/orders-api
IMAGE_DIGEST=registry.example.internal/platform/orders-api@sha256:<image-digest>
~~~

Scan vulnerabilities by digest:

~~~bash
trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --format json \
  --output evidence/image-scan.json \
  "$IMAGE_DIGEST"
~~~

Generate the image SBOM:

~~~bash
trivy image \
  --format cyclonedx \
  --output evidence/image-sbom.cdx.json \
  "$IMAGE_DIGEST"
~~~

SPDX JSON can be generated instead of CycloneDX:

~~~bash
trivy image \
  --format spdx-json \
  --output evidence/image-sbom.spdx.json \
  "$IMAGE_DIGEST"
~~~

Always store `IMAGE_DIGEST` in evidence. Tags like `latest`, `main`, or `release` can point to different images after later builds; the digest identifies the exact manifest scanned.

### 4.3. Using Severity to Create a Policy Gate

Scanners may exit cleanly technically even when vulnerabilities are found. Pipelines need a dedicated policy gate:

~~~bash
trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  "$IMAGE_DIGEST"
~~~

This example returns exit code 1 when findings matching the selected severities are detected. Save the JSON report beforehand or in an independent step so the pipeline still preserves evidence when the gate fails.

Do not arbitrarily pass `--ignore-unfixed` just to make results look clean. If policy does not block unpatched vulnerabilities, still record those findings and manage risk via exceptions with an owner, ticket, and expiration date.

## 5. Designing the Policy Gate

A policy gate should express clear release criteria. Example:

| Finding | Reference Decision |
| --- | --- |
| Critical with fix available | Block release |
| High with fix available | Block or require security approval per risk tier |
| High without fix available | Create time-bound exception, mitigation, and owner |
| Medium/Low | Record and track remediation SLA |
| Potentially active secret | Block release and remediate secret exposure |
| Prohibited license | Block release per license policy |
| Incomplete scan | Never treat as PASS; halt release or require break-glass procedure |

Thresholds in this table are organizational policy examples, not defaults of Trivy or Backstage. Security teams should define severity, exploitability, reachability, deployment environments, and SLAs appropriately.

### 5.1. Exceptions Must Be Time-Bound

A valid exception should record:

- Finding ID or CVE.
- Affected package, version, and image digest.
- Rationale for accepting the risk.
- Mitigation or remediation plan.
- Responsible owner and approver.
- Reference ticket.
- Approval date and expiration date.
- Applicable environment scope.

Do not use an ignore file lacking owners or expiration dates as a permanent exemption mechanism. Pipelines must check expired exceptions and automatically return those findings to blocking status.

### 5.2. Failed Scans Differ from Clean Scans

Distinguish outcomes:

| Outcome | Interpretation |
| --- | --- |
| PASS | Scanner completed and policy found no blocking findings |
| FAIL | Scanner completed and found findings violating policy |
| ERROR | Scanner did not complete, lacked database, or hit a technical error |
| EXEMPTED | Specific finding is covered by a valid exception |
| STALE | Evidence is too old relative to policy or the currently deployed image |

Never turn `ERROR` into `PASS`. When a scanner fails to download the vulnerability database or read the image, there is no basis to conclude the artifact is safe.

## 6. Storing Evidence After Each Scan

Each scan run should create a uniquely identified evidence directory:

~~~text
evidence/
├── dependency-scan.json
├── dependencies.cdx.json
├── image-scan.json
├── image-sbom.cdx.json
├── scan-summary.json
├── checksums.txt
└── scan-predicate.json
~~~

Never overwrite reports from prior runs. Structure paths by repository, commit SHA, workflow run ID, and image digest. Example:

~~~text
security-evidence/
└── platform/
    └── orders-api/
        └── sha256-<commit-sha>/
            └── run-<workflow-run-id>/
                ├── dependency-scan.json
                ├── dependencies.cdx.json
                ├── image-scan.json
                ├── image-sbom.cdx.json
                └── scan-summary.json
~~~

After generating reports and SBOMs, compute checksums to store alongside evidence:

~~~bash
sha256sum evidence/*.json > evidence/checksums.txt
~~~

### 6.1. CI Artifacts Are Useful for Debugging

GitHub Actions can upload reports as workflow artifacts:

~~~yaml
- name: Upload scan evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: security-evidence
    path: evidence/
    if-no-files-found: warn
    retention-days: 30
~~~

CI artifacts are convenient for developers downloading reports from a run. However, retention can expire; when a workflow run is deleted, associated artifacts are also deleted. Therefore, workflow artifacts should not be treated as the sole long-term compliance store. [GitHub Actions — Removing workflow artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts)

### 6.2. Using Object Storage or an OCI Registry for Long-Term Evidence

For evidence requiring retrieval months or years later, use organization-managed storage:

- Object storage with versioning, retention policies, and object lock if needed.
- OCI registries storing images and image-attached attestations.
- An evidence service/database indexing metadata, checksums, and URIs.
- Backup and replication aligned with organizational recovery requirements.

Apply controls:

1. Enable encryption at rest and TLS in transit.
2. Restrict write, read, and delete permissions by role.
3. Enable immutable retention or object lock for evidence that must be preserved.
4. Record audit logs for uploads, downloads, deletions, and policy overrides.
5. Prevent regular pipelines from deleting evidence created by other pipelines.
6. Generate checksums to detect content tampering.
7. Define retention periods according to security and compliance regulations.

Never store tokens, passwords, private keys, or secret contents inside scan reports. If a scanner accidentally detects a secret, restrict access to the report and handle the exposed secret as a security incident.

## 7. Attaching Attestations to Image Digests

After scanning, the pipeline can generate a predicate describing results and use Sigstore Cosign to sign an attestation for the image.

Example predicate:

~~~json
{
  "scanner": "trivy",
  "scannerVersion": "0.x",
  "scanStartedAt": "2026-11-30T10:00:00Z",
  "scanFinishedAt": "2026-11-30T10:02:00Z",
  "sourceCommit": "<git-commit-sha>",
  "image": "registry.example.internal/platform/orders-api@sha256:<digest>",
  "result": "PASS",
  "policy": "container-security-v3",
  "report": {
    "uri": "https://evidence.example.internal/platform/orders-api/run-123/image-scan.json",
    "sha256": "<report-sha256>"
  },
  "sbom": {
    "uri": "https://evidence.example.internal/platform/orders-api/run-123/image-sbom.cdx.json",
    "sha256": "<sbom-sha256>",
    "format": "CycloneDX"
  }
}
~~~

Compute report and SBOM checksums:

~~~bash
sha256sum evidence/image-scan.json
sha256sum evidence/image-sbom.cdx.json
~~~

Sign the attestation using a KMS-managed key or CI signing identity:

~~~bash
cosign attest \
  --key awskms://<kms-key-reference> \
  --type custom \
  --predicate evidence/scan-predicate.json \
  "$IMAGE_DIGEST"
~~~

Verify the attestation:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type custom \
  "$IMAGE_DIGEST"
~~~

The example illustrates using a KMS key. In practice, choose keyless signing/OIDC or KMS based on your CI platform and key management practices. Verification must validate the exact image digest, signer identity, trusted issuer or public key, and predicate type.

An attestation only proves the statement was signed by the corresponding identity and bound to the subject. Consumers must still inspect the policy, scan timestamp, scanner version, report checksums, and exception status. [Cosign attest](https://github.com/sigstore/cosign/blob/main/doc/cosign_attest.md) · [Cosign verify-attestation](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify-attestation.md)

### 7.1. Distinguishing Provenance and Scan Attestations

- Build provenance describes the source and process that produced an artifact.
- A scan attestation describes the outcome of a verification step run against an artifact.
- An SBOM is the component inventory of a subject.

An image with valid build provenance can still contain vulnerabilities. A PASS scan attestation likewise does not prove an image was built from trusted source if provenance is unverified.

If using GitHub Actions, artifact attestations can generate build provenance for binaries or container images. When verifying images, use digest-based references and confirm the matching repository/identity. [GitHub Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)

## 8. Linking Evidence to the Software Catalog

Catalog entities are where developers look up services and owners. `metadata.annotations` is suited for storing references to external systems such as scan dashboards or evidence endpoints.

Example `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Orders service
  annotations:
    github.com/project-slug: platform/orders-api
    security.example.com/evidence-url: https://security.example.internal/components/orders-api
    security.example.com/sbom-format: cyclonedx
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

Annotations are string metadata usable for referencing external systems. The `backstage.io/` prefix is reserved for Backstage core; use an organization-owned domain namespace for custom annotations. [Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)

### 8.1. Do Not Store Full Reports in Annotations

Do not embed large JSON vulnerability reports or SBOMs inside `catalog-info.yaml`. Doing so makes descriptors hard to review, creates constant churn, and turns Catalog metadata into an evidence store.

Store only stable links or necessary identifiers:

- URL of the security dashboard for the Component.
- Evidence API or evidence service reference.
- Default SBOM format.
- Optional policy profile if the organization wants it displayed.

Full reports, checksums, attestations, and scan histories belong in the evidence store. Backstage reads aggregated data from an evidence service or backend plugin.

### 8.2. Do Not Automatically Modify catalog-info.yaml on Every Scan

If CI commits updates to `catalog-info.yaml` after every scan, the repository receives frequent metadata commits unrelated to source changes. This can trigger CI loops, cause conflicts with developer changes, and clutter Git history.

Prefer:

1. Keep stable reference annotations in source control.
2. Submit scan results to an evidence service via an authenticated API.
3. Store scan history in the evidence store.
4. Have the frontend plugin query evidence by entity reference or image digest.
5. Update Catalog metadata only when inventory or ownership genuinely changes.

If an organization uses an Entity Provider to synchronize metadata automatically, the provider must authenticate data sources, restrict updatable fields, and never overwrite owner-managed metadata.

## 9. Displaying Scan Status in Backstage

Backstage can integrate via a dashboard or dedicated plugin:

~~~mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant ES as Evidence Service
    participant REG as OCI Registry
    participant CAT as Software Catalog
    participant UI as Security Plugin
    CI->>CI: Scan source and image
    CI->>ES: Upload reports, SBOM and summary
    CI->>REG: Attach signed attestation to image digest
    CI->>ES: Publish entityRef, commit and image digest
    UI->>CAT: Resolve Component metadata
    UI->>ES: Fetch latest evidence for entityRef
    ES-->>UI: Status, counts, report links and timestamps
    UI-->>CAT: Render scan status on entity page
~~~

The plugin can display:

| Field | Meaning |
| --- | --- |
| Last scan | Completion timestamp of the latest scan |
| Source commit | Commit that was verified |
| Image digest | Exact image that was verified |
| Scanner | Scanner name and version |
| Vulnerabilities | Counts of Critical, High, Medium, Low |
| Policy result | PASS, FAIL, ERROR, or STALE |
| SBOM | Link to the SBOM |
| Report | Link to the vulnerability report |
| Attestation | Verification link or status |
| Exception | Ticket, owner, and expiration date if present |

Never show `PASS` if data is stale or the deployed image digest does not match the digest in the evidence. The UI should distinguish:

- `PASS`: evidence is valid and policy passed.
- `FAIL`: policy detected blocking findings.
- `ERROR`: scan or evidence upload did not complete.
- `STALE`: evidence no longer matches the current artifact or policy.
- `UNKNOWN`: no evidence available yet.

## 10. Receiving CI/CD Results Securely

If pipelines send webhooks to Backstage or an evidence service, endpoints must verify callers and payloads.

### 10.1. Authenticating Webhooks

- Prefer OIDC workload identity or webhook signatures backed by managed secrets.
- Validate issuer, audience, repository, workflow identity, and environment.
- Never trust `status`, `imageDigest`, or `reportUrl` fields merely because they arrive in a JSON body.
- Verify the repository and entity reference exist in registered mappings.
- Use request IDs or workflow run IDs to handle idempotency.
- Prevent replay using timestamps, nonces, or run attempts.
- Bound payload size and processing timeouts.

Never expose a public endpoint allowing arbitrary callers to post `PASS` status to update the Catalog. Results must be verified via CI identity and reconciled against actual artifacts.

### 10.2. Validating Subjects and Digests

When receiving results:

1. Verify the image repository belongs to an allowed namespace.
2. Verify the digest is well-formed and exists in the registry.
3. Cross-check the source commit against the workflow run.
4. Verify checksums of reports and SBOMs.
5. Verify the attestation signer and subject digest.
6. Verify policy version and scan timestamp.
7. Save the evidence record under a unique identifier.

If a report URI points to a caller-controlled host, the backend should not automatically fetch that URL. Use server-managed object keys or storage references to prevent SSRF.

## 11. Evidence Record Model

An evidence service can store normalized records such as:

~~~json
{
  "entityRef": "component:default/orders-api",
  "repository": "platform/orders-api",
  "commitSha": "<git-commit-sha>",
  "workflow": {
    "provider": "github-actions",
    "runId": "123456",
    "runAttempt": 1,
    "url": "https://github.com/platform/orders-api/actions/runs/123456"
  },
  "image": {
    "reference": "registry.example.internal/platform/orders-api",
    "digest": "sha256:<image-digest>"
  },
  "scan": {
    "tool": "trivy",
    "toolVersion": "0.x",
    "databaseUpdatedAt": "2026-11-30T09:00:00Z",
    "startedAt": "2026-11-30T10:00:00Z",
    "finishedAt": "2026-11-30T10:02:00Z",
    "policy": "container-security-v3",
    "result": "PASS",
    "counts": {
      "critical": 0,
      "high": 0,
      "medium": 3,
      "low": 5
    }
  },
  "artifacts": {
    "reportUri": "https://evidence.example.internal/orders-api/run-123/image-scan.json",
    "reportSha256": "<report-sha256>",
    "sbomUri": "https://evidence.example.internal/orders-api/run-123/image-sbom.cdx.json",
    "sbomSha256": "<sbom-sha256>",
    "attestationUri": "oci://registry.example.internal/platform/orders-api@sha256:<image-digest>"
  }
}
~~~

This is an illustrative schema, not a built-in Backstage API contract. Organizations should version schemas, define required fields, and establish migration rules. Never include secrets or raw credentials in records.

## 12. Integrating with Software Templates

Software Templates help scaffold new Components with consistent CI/CD setups. Templates can generate:

- `catalog-info.yaml` with owner and evidence dashboard annotations.
- CI workflows containing dependency scanning and image scanning.
- SBOM generation and evidence upload.
- Policy gates matching the organization's security profile.
- TechDocs explaining vulnerability and exception handling.

Example catalog descriptor section generated in a skeleton:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: example-service
  annotations:
    security.example.com/evidence-url: https://security.example.internal/components/example-service
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/payments-platform
~~~

Templates should accept owner, repository, and security profile from validated inputs. Never allow users to pass arbitrary shell commands, secret values, or unapproved target registries.

If a custom Scaffolder action is needed to register Components in the evidence service, build an action with an input schema, clear outputs, and least-privilege permissions. Backstage recommends camelCase action IDs and optional organization namespacing. [Software Templates](https://backstage.io/docs/features/software-templates/) · [Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)

## 13. Combining TechDocs to Store Remediation Procedures

TechDocs is suited for storing team-owned documentation:

- Security scanning policies.
- Guides for reading SBOMs.
- CVE remediation workflows.
- Exception and approval rules.
- Instructions for verifying image signatures and attestations.
- SLAs for resolving Critical/High vulnerabilities.

Example `catalog-info.yaml` with a TechDocs annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

CI can build and publish TechDocs to cloud storage. With the external builder model, Backstage reads documentation already generated and published by CI; this decouples docs building from runtime requests. [TechDocs CI/CD](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)

TechDocs stores processes and guidance. It does not replace the evidence store holding reports and attestations for individual scan runs.

## 14. GitHub Actions Pipeline Example

The example below illustrates source scanning, SBOM generation, and artifact upload. In production, add steps to push the image, resolve the digest, sign attestations, and upload to a long-term evidence store.

~~~yaml
name: security-scan

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install Trivy
        uses: aquasecurity/setup-trivy@e07451d2e059ed86c2870430ea286b3a9e0bf241
        with:
          version: v0.68.2

      - name: Prepare evidence directory
        run: mkdir -p evidence

      - name: Scan dependencies and source
        shell: bash
        run: |
          set +e
          trivy fs \
            --scanners vuln,misconfig,secret,license \
            --severity HIGH,CRITICAL \
            --exit-code 1 \
            --format json \
            --output evidence/dependency-scan.json \
            .
          scan_status=$?
          printf '%s\n' "$scan_status" > evidence/dependency-scan.exit
          exit 0

      - name: Generate dependency SBOM
        if: always()
        run: |
          trivy fs \
            --format cyclonedx \
            --output evidence/dependencies.cdx.json \
            .

      - name: Generate evidence checksums
        if: always()
        shell: bash
        run: |
          if compgen -G 'evidence/*.json' > /dev/null; then
            sha256sum evidence/*.json > evidence/checksums.txt
          fi

      - name: Upload scan evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: security-evidence
          path: evidence/
          if-no-files-found: warn
          retention-days: 30

      - name: Enforce dependency policy
        if: always()
        run: |
          test -s evidence/dependency-scan.json
          test -s evidence/dependencies.cdx.json
          test -s evidence/checksums.txt
          test "$(cat evidence/dependency-scan.exit)" = "0"
~~~

Notes:

- `set +e` allows the scan step to write its report and emit its exit code so subsequent evidence steps still execute.
- The workflow writes the exit code to an evidence file before exiting the scan step; the gate reads that file after upload.
- Artifact upload uses `if: always()` to preserve reports even when the scan gate fails.
- The example workflow only illustrates source/dependency scanning; image scanning must run after build and push.
- In production, upload evidence to object storage/an OCI registry with appropriate retention rather than relying solely on workflow artifacts.
- The example pins `setup-trivy` by commit SHA and specifies a Trivy version. Review and pin remaining actions by commit SHA in environments requiring strict supply-chain hardening.

Trivy supports `--format json`, `--format cyclonedx`, `--format spdx`, and `--exit-code` for policy gate integration. [Trivy filesystem CLI](https://trivy.dev/docs/latest/guide/references/configuration/cli/trivy_filesystem/) · [Trivy reporting](https://trivy.dev/docs/latest/guide/configuration/reporting/)

## 15. Common Errors and Remediation

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Scan finds no dependencies | Missing lockfile or run in wrong directory | Verify source checkout and package manifests |
| Image scan targets wrong tag | Tag overwritten after build | Resolve digest from registry and scan digest |
| No SBOM after scan | Ran only vulnerability scan without SBOM command | Generate SBOM separately via --format cyclonedx or spdx-json |
| CycloneDX lacks vulnerability findings | Using default SBOM mode | Store vulnerability report separately or enable corresponding scanners |
| Pipeline fails and loses reports | Upload artifact skipped after failing scan step | Use if: always()/finally and place gate at the end |
| Reports overwritten | Same object key or filename reused across runs | Partition by commit, run ID, and digest |
| Evidence mismatches deployed image | Stored tag instead of digest | Cross-check digest in deployment manifest against evidence |
| Catalog always shows stale results | Only static annotations stored or pipeline fails to update evidence index | Use evidence service/plugin and mark stale |
| Pipeline posts fake PASS status | Unauthenticated webhook or missing signer check | Verify OIDC/signatures, repository, workflow, and digest |
| Evidence store accidentally deleted | Missing retention lock or overly broad delete permissions | Enable versioning/object lock and separate delete rights |
| Attestation verification fails | Subject digest, signer identity, or key mismatch | Verify image digest, issuer, certificate, and predicate type |
| Scan ERROR treated as PASS | Pipeline fails to distinguish scanner failure from zero findings | Track ERROR state and fail closed per release policy |
| Exceptions persist indefinitely | Missing expiry or owner | Require ticket, approver, owner, and expiration date |

## 16. Pre-Release Evidence Checklist

Before deploying an image, confirm:

- [ ] Dependency scan ran on the exact source commit.
- [ ] Image scan ran on the immutable image digest.
- [ ] SBOM was generated in the agreed format.
- [ ] Vulnerability report is stored separately from the SBOM.
- [ ] Scanner version and vulnerability database timestamp are recorded.
- [ ] Policy gate distinguishes PASS, FAIL, and ERROR.
- [ ] Exceptions have an owner, ticket, and expiration.
- [ ] Reports and SBOMs have checksums.
- [ ] Evidence is uploaded even when the scan fails.
- [ ] Evidence store enforces retention, encryption, and access controls.
- [ ] Attestation binds the exact image digest and signer identity is verified.
- [ ] Backstage Catalog links to the evidence dashboard.
- [ ] Security plugin displays the exact image digest being deployed.
- [ ] Pipeline only deploys digests that passed the policy gate.

## 17. Reference Implementation Workflow

1. **Standardize Components:** define entity references, owners, repositories, and evidence URL annotations.
2. **Standardize scanners:** select Trivy or another scanner, unify output formats, and define policy profiles.
3. **Scan source:** scan lockfiles/source trees and generate dependency SBOMs.
4. **Build image:** build the image from verified commits and push to the registry.
5. **Resolve digest:** capture the actual image digest after push.
6. **Scan image:** generate the vulnerability report and image SBOM by digest.
7. **Evaluate policy:** classify PASS, FAIL, ERROR, or EXEMPTED.
8. **Store evidence:** upload reports, SBOMs, summaries, and checksums to retention-enabled storage.
9. **Sign attestation:** bind scan outcomes to the image digest and signer identity.
10. **Update Backstage:** send verified metadata to the evidence service for Catalog UI queries.
11. **Deploy:** deploy only policy-approved digests with verified attestations.
12. **Monitor:** run periodic rescans when vulnerability databases update and mark outdated evidence as STALE.

## 18. Hands-On Exercises

### Exercise A — Scanning Dependencies and Generating an SBOM

A Node.js repository has a committed lockfile.

Requirements:

1. Run `trivy fs` to produce a JSON dependency vulnerability report.
2. Generate a CycloneDX SBOM.
3. Record the commit SHA, scanner version, and scan timestamp.
4. Explain why an SBOM does not replace a vulnerability report.

### Exercise B — Scanning Images by Digest

A pipeline builds the `orders-api` image and pushes it to a registry.

Requirements:

1. Retrieve the digest from the registry after pushing.
2. Scan the image by digest.
3. Generate an image SBOM.
4. Configure a policy gate for Critical and High findings.
5. Explain why the `latest` tag is insufficient to identify an artifact.

### Exercise C — Saving Evidence Even When Policy Fails

The scanner finds a Critical vulnerability and exits non-zero.

Requirements:

1. Separate the scan step from the policy gate.
2. Ensure report upload runs via `always()` or `finally`.
3. Save the SBOM, report, checksums, and summary.
4. Fail the release only after evidence has been persisted.

### Exercise D — Signing and Verifying Scan Attestations

The image has been scanned and evidence uploaded.

Requirements:

1. Create a predicate containing scanner, result, report URI, and checksums.
2. Sign an attestation for the image digest.
3. Verify the attestation using a trusted key or identity.
4. Explain the difference between a scan attestation and build provenance.

### Exercise E — Surfacing Evidence in Backstage

The Software Catalog contains the `component:default/orders-api` entity.

Requirements:

1. Add an annotation pointing to the security dashboard.
2. Design an evidence record with commit SHA, image digest, and report URI.
3. Describe how CI authenticates when submitting results to the evidence service.
4. Design a UI displaying PASS, FAIL, ERROR, and STALE.
5. Explain why full reports are not stored in `catalog-info.yaml`.

## 19. Key Takeaways

Dependency and image scanning must run against exact source commits and image digests. SBOMs, vulnerability reports, build provenance, and scan attestations serve distinct purposes; store them separately with checksums and metadata sufficient for traceability.

CI/CD is responsible for running scans, enforcing policy gates, and persisting evidence even when a release is blocked. Evidence stores require retention, encryption, access control, and audit logging. Backstage Catalog holds reference metadata; plugins or dashboards query results from the evidence service for developers. Only deploy image digests that have passed policy gates and carry verifiable evidence.

## Official References

- [Backstage Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage Software Catalog — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage TechDocs CI/CD](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Trivy SBOM](https://trivy.dev/docs/latest/supply-chain/sbom/)
- [Trivy Filesystem CLI](https://trivy.dev/docs/latest/guide/references/configuration/cli/trivy_filesystem/)
- [Trivy Reporting](https://trivy.dev/docs/latest/guide/configuration/reporting/)
- [Aqua Security setup-trivy](https://github.com/aquasecurity/setup-trivy)
- [Sigstore Cosign attest](https://github.com/sigstore/cosign/blob/main/doc/cosign_attest.md)
- [Sigstore Cosign verify-attestation](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify-attestation.md)
- [GitHub Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
- [GitHub Actions workflow artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts)
