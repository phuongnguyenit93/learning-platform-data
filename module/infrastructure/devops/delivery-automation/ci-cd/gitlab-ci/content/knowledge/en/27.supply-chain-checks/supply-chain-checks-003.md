# Generating SBOMs for Published Artifacts

## Objectives

After this lesson, you will be able to generate a Software Bill of Materials (SBOM) for the exact artifact being released, validate its format, and store the SBOM alongside the artifact or container image. You will learn how to define the scope of components to inventory, generate CycloneDX from a Java package or image, link the SBOM to commits and digests, integrate SBOM generation into a GitLab pipeline, and maintain it when the product changes.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml` from jobs, stages, and runners through to building, testing, packaging, and deploying. When publishing software, users and operations teams need to know which libraries, packages, and components a product contains. An SBOM provides a structured inventory to support vulnerability management, licensing, traceability, and incident response when a dependency is affected.

## What Is an SBOM?

An SBOM is a structured list describing the components that make up a software product. Depending on scope and tooling, it may contain:

- Names, versions, and suppliers of packages or components.
- Package identifiers such as Package URL (PURL), CPE, or ecosystem-specific identifiers.
- Hashes of components or files when collected by the tool.
- License information and dependency download sources.
- Dependency relationships between components.
- Metadata about the product, SBOM generation tool, creation timestamp, and format version.

SBOMs can be exchanged using formats such as CycloneDX or SPDX. CycloneDX is commonly used in security and dependency inventory workflows; SPDX is also widely used in license management and supply chain tracking. Choose the format required by consuming systems, customers, or organizational regulations. Avoid generating multiple formats unless specifically required, as their scopes and data fields may differ.

An SBOM is neither a vulnerability scan, a digital signature, nor build proof. It describes what the tool detected within the scan scope. To evaluate vulnerabilities, components and versions must be matched against advisory sources. To prove an SBOM belongs to a specific artifact, it must be bound to a verifiable digest or attestation.

## Choosing the Right Product Scope

An SBOM is only useful when readers understand which product it describes and what lies outside its scope. For a Java application, multiple dependency layers may exist:

| Scope | Examples | How to Include in SBOM |
| --- | --- | --- |
| Runtime dependencies | Libraries packaged inside an executable JAR or `lib/` directory. | Scan the final distribution bundle and/or resolved dependency graph. |
| Container OS packages | Alpine/Debian packages inside the runtime image. | Scan the container image by digest. |
| Build/test dependencies | Maven plugins, compilers, test frameworks, and build tools. | Generate a separate SBOM for the build environment if managing build risks. |
| External services | Databases, SaaS APIs, or services operated by other systems. | Document separately in architecture docs or service inventories; they are not necessarily packages inside the artifact. |

Do not mix runtime and build-time components without stating the purpose clearly. For instance, JUnit may only be used during tests and not packaged into the running application. If the SBOM is intended for customers or production, decide whether build dependencies are included.

Scanning the source tree, lockfile, and final artifact can yield different results. Source manifests indicate declared or resolved dependencies; scanning the artifact reveals components the tool finds in the actual package. For released products, generate the SBOM from the exact package or image being published, and supplement with the dependency graph if packaging hides certain dependencies from observation.

### Note on Thin JARs vs. Fat JARs

An executable/fat JAR may bundle dependencies internally, such as libraries packaged inside `BOOT-INF/lib`. A thin JAR may contain only the application code and expect libraries to reside in another directory or be supplied by the runtime.

Scanning only a thin JAR may miss external libraries. In that case, scan the entire distribution directory containing both the JAR and `lib/` folder, or generate the SBOM from the resolved Maven dependency graph. Document the scope clearly in release metadata so consumers do not mistake the list as exhaustive.

## Choosing Formats and Tools

Examples in this lesson use CycloneDX JSON. It is a machine-readable format that can be stored with packages and consumed by supply chain management tools.

Syft is a tool capable of cataloging packages from directories, archives, filesystems, or container images. For Java projects, Syft can scan the JAR/distribution after building. For containers, scan the pushed image by digest so the SBOM reflects the exact released image.

Tools must be pinned to tested versions. In real pipelines, use an internally managed tool image or pin images by digest; `anchore/syft:v1.20.0` below illustrates a fixed version, not a recommendation to use the latest release.

## Generating an SBOM from a Java Artifact in GitLab CI

The example workflow consists of three jobs:

1. `build_package` compiles, tests, and produces the JAR.
2. `generate_sbom` downloads that exact JAR and generates a CycloneDX SBOM and checksums.
3. `publish_package` uploads the JAR, SBOM, and checksums under the same package version.

```mermaid
flowchart LR
    A[Commit / protected tag] --> B[Build + tests]
    B --> C[orders-api.jar]
    C --> D[Syft catalog]
    D --> E[CycloneDX SBOM]
    C --> F[Package Registry]
    E --> F
    F --> G[Consumers / scanners]
```

Example `.gitlab-ci.yml`:

```yaml
workflow:
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

stages:
  - build
  - sbom
  - publish

build_package:
  stage: build
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode clean verify
    - test -s target/orders-api.jar
  artifacts:
    paths:
      - target/orders-api.jar
    expire_in: 7 days

generate_sbom:
  stage: sbom
  image: anchore/syft:v1.20.0
  needs:
    - job: build_package
      artifacts: true
  script:
    - syft file:target/orders-api.jar -o cyclonedx-json=target/orders-api.cdx.json
    - test -s target/orders-api.cdx.json
    - sha256sum target/orders-api.jar > target/orders-api.jar.sha256
    - sha256sum target/orders-api.cdx.json > target/orders-api.cdx.json.sha256
    - jq -e '.bomFormat == "CycloneDX" and (.specVersion | type == "string") and (.components | type == "array")' target/orders-api.cdx.json > /dev/null
  artifacts:
    reports:
      cyclonedx:
        - target/orders-api.cdx.json
    paths:
      - target/orders-api.jar
      - target/orders-api.cdx.json
      - target/orders-api.jar.sha256
      - target/orders-api.cdx.json.sha256
    expire_in: 90 days

publish_package:
  stage: publish
  image: alpine:3.21
  needs:
    - job: generate_sbom
      artifacts: true
  script:
    - apk add --no-cache curl
    - |
      set -eu
      PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}"
      for FILE in orders-api.jar orders-api.cdx.json orders-api.jar.sha256 orders-api.cdx.json.sha256; do
        curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
          --upload-file "target/${FILE}" "${PACKAGE_URL}/${FILE}"
      done
```

Explanation:

- The sample pipeline runs only on protected tags. Create tags via a reviewed process and protect tags in GitLab.
- `build_package` runs tests and builds the JAR once. If building or testing fails, no artifact passes to the SBOM step.
- `generate_sbom` receives the exact JAR via `needs:artifacts`, then Syft generates the CycloneDX JSON file.
- `artifacts:reports:cyclonedx` lets GitLab ingest the SBOM as a report if the GitLab version in use supports this report type. `artifacts:paths` also retains the files for downstream jobs and user downloads.
- The two checksums help detect whether the JAR or SBOM was modified after creation.
- `jq` only performs basic structural checks; it does not replace full validation against the CycloneDX JSON schema.
- `publish_package` uploads the JAR, SBOM, and checksums under the same package version based on commit SHA.

This example assumes Maven is configured to output `target/orders-api.jar`. If the filename or path differs, adjust `test`, the Syft command, and `artifacts:paths`. `CI_JOB_TOKEN` needs permission to upload to the project's Generic Package Registry; verify package registry settings and token permissions on your GitLab instance.

The Syft image in the example should be verified and pinned by digest in real release environments. An internal image containing Syft and validation tools can be used to avoid installing tools dynamically inside jobs.

## Generating an SBOM via Maven Dependency Graph

Scanning the final JAR is one way to inventory packaged contents. For Maven projects, the CycloneDX Maven plugin can generate an SBOM from the dependency graph resolved by Maven, including transitive dependencies per plugin configuration.

This approach is useful when:

- The artifact is a thin JAR and dependencies reside outside the archive.
- You want to capture dependencies by Maven scope such as `compile`, `runtime`, or `test`.
- A multi-module project needs an aggregated SBOM.
- You want to compare the declared dependency graph against actual packaged libraries.

The plugin must be pinned to an organization-approved version and configured clearly with module scope, dependency scope, output format, and schema version. For multi-module builds, choose the aggregate BOM goal if a single unified product inventory is desired; if modules are released independently, generate separate SBOMs per product.

Do not treat a dependency-graph SBOM as proof that every dependency is present in the binary. Optional dependencies may not be packaged, libraries may be shaded/relocated, or components may be copied manually. Conversely, an archive may contain files undeclared in the dependency graph. Comparing the dependency-graph SBOM against an artifact-scan SBOM helps uncover gaps.

## Generating an SBOM for Container Images

If a product is released as a container, the SBOM should describe the image actually pushed to the registry. A container SBOM can include:

- OS packages from the base image.
- Runtime and framework packages.
- Application dependencies packaged in the image filesystem.
- Image metadata and components detected by catalogers.

Workflow:

1. Build the container image from the tested artifact.
2. Push the image to the Container Registry.
3. Retrieve the digest of the pushed image.
4. Scan the image by digest using Syft.
5. Store the SBOM with release metadata and the image digest.
6. Deploy the same verified digest.

Example scan command:

```sh
syft registry.example.com/team/orders-api@sha256:<image-digest> \
  -o cyclonedx-json=orders-api-image.cdx.json
```

`<image-digest>` is a placeholder to be replaced with the actual digest returned by the registry. Never scan mutable tags like `latest` and assume the SBOM will always match the image later. If an image is re-pushed under the same tag, the digest can change; generate a new SBOM for the new digest.

The scan job needs read access to the image from the registry. Grant job-scoped pull-only credentials and avoid writing credentials into SBOMs, artifacts, or logs. If the scan job runs in another project, verify registry permissions and the job token allowlist.

## Verifying the SBOM Before Publishing

An SBOM should be validated before publication. Checks can be layered as follows:

1. **Format:** file is valid JSON and `bomFormat` is `CycloneDX` when CycloneDX is chosen.
2. **Schema:** document conforms to the schema version declared in the SBOM.
3. **Scope:** SBOM describes the exact JAR, distribution, or image being released.
4. **Components:** expected runtime packages are present; it does not accidentally contain only build/test dependencies.
5. **Identifiers:** components have names, versions, and PURLs where identifiable.
6. **Relationships:** dependency relationships are populated when supported by the tool and data source.
7. **Metadata:** records tool, tool version, creation time, and root product.
8. **Consistency:** checksums of both artifact and SBOM are stored under the same package version.

The `jq` command in the pipeline is a smoke check. For release pipelines, use the CycloneDX CLI or a pinned schema-compatible validator to validate the entire document. If the validator cannot run or the schema is invalid, halt publishing and investigate; do not bypass errors to release an empty or malformed SBOM.

### Checking Content Scope

An empty SBOM or one with very few components is not necessarily a formatting error. The tool might not recognize the ecosystem, the archive may contain no dependencies, or the input file may not be the right product. Compare component counts against the dependency graph and spot-check key libraries by name, version, and PURL.

Do not manually inject components just to make the list look complete. If supplemental data is needed, use verifiable sources and document how it was collected. Avoid placing secrets, sensitive internal URLs, or personal data into metadata.

## Binding the SBOM to the Exact Artifact

Placing the JAR and SBOM under the same package version is helpful, yet matching filenames alone do not prove they belong to the same product. Bind them with identifiers and hashes:

| Data | Example Identifier | Role |
| --- | --- | --- |
| Source | Full commit SHA | Identifies the revision that produced the artifact. |
| Package | `orders-api/<commit-sha>` | Immutable package address per revision in the workflow. |
| Artifact | SHA-256 of the JAR or image digest | Identifies the product contents. |
| SBOM | SHA-256 of the CycloneDX file | Identifies the exact published SBOM document. |
| Pipeline | Pipeline ID and job ID | Traces where the artifact and SBOM were created. |

Checksums detect unintended changes but do not independently prove origin: someone with permission to replace the artifact could replace the checksum too. For high-assurance workflows, sign the SBOM or create an attestation using standards like in-toto/SLSA, where the subject is the artifact digest and the predicate contains the SBOM/provenance. Consumers must verify the signature and subject digest before trusting the document.

SBOMs and provenance answer two different questions: an SBOM describes the components; provenance describes how, where, and from what source the product was built. Both can be published alongside the artifact so recipients can inventory dependencies and trace the build.

## An SBOM Does Not Replace Vulnerability Scanning

An SBOM is an inventory; a vulnerability scanner matches components and versions against an advisory database to find known vulnerabilities. A component listed in an SBOM is not necessarily vulnerable, and an SBOM contains no conclusion that a product is secure.

In a pipeline, you can:

- Pass CycloneDX reports to GitLab if the instance supports `artifacts:reports:cyclonedx`.
- Run dependency scanning or container scanning using tools appropriate to the language and image.
- Track results by component, version, and PURL, and update when new advisories emerge.
- Establish policies for handling severities, exceptions, remediation timelines, and owners.
- Regenerate the SBOM when dependencies, base images, or product contents change.

Scan results can change over time as advisory databases update even when the artifact and SBOM remain unchanged. Store timestamps and scanner data versions to distinguish product changes from vulnerability intelligence updates.

## Updating the SBOM When the Product Changes

An SBOM is tied to a specific product, not a static document shared across all releases. Generate a new SBOM whenever:

- Runtime dependencies are added, removed, or upgraded.
- The base image or OS packages in a container change.
- Build configurations alter packaged contents.
- A library is shaded, relocated, or replaced with another implementation.
- A release is rebuilt with different contents, even if the display version stays the same.

If only documentation or metadata outside the product changes, a new SBOM for that binary may not be necessary; rely on the product digest rather than looking only at commits. If the artifact digest changes, determine whether the existing SBOM still accurately describes the new artifact.

Retain old SBOMs alongside old releases per retention policy. When a new vulnerability is disclosed, the organization can query the inventory of released versions using the affected component instead of guessing from the current source branch.

## Sharing SBOMs with Consumers

SBOMs can be distributed via:

- Generic Package Registry alongside the JAR, checksums, and manifests.
- Container Registry or OCI artifacts/referrers if supported by the registry and tools.
- GitLab CycloneDX reports for project viewing and integration into security workflows.
- Release records linking to the SBOM of the exact package version.
- Internal repositories dedicated to customers or operations teams.

Determine appropriate access scope. SBOMs typically do not contain secrets, yet they can reveal internal package names, component versions, product architecture, or undisclosed dependencies. Do not assume every SBOM should be public; apply your organization's information classification policy.

## Common Troubleshooting

| Symptom | Possible Cause | Inspection and Fix |
| --- | --- | --- |
| SBOM missing expected Java dependencies | Scanned a thin JAR or an archive lacking libraries. | Scan the full distribution or generate the SBOM from the Maven dependency graph; document scope clearly. |
| SBOM contains only OS packages | Scanned container base layers, but app dependencies were not recognized. | Verify the image contains the app, check archive paths, and ensure cataloger support. |
| GitLab does not display CycloneDX report | GitLab version/config does not support the report, path is wrong, or file is invalid. | Check `artifacts:reports:cyclonedx` support, artifact path, and JSON/schema validity. |
| SBOM created, but publish job cannot find it | Missing `needs:artifacts` or `artifacts:paths` omits the SBOM. | Check job dependencies and output paths. |
| Checksum mismatch | Artifact and SBOM came from different builds, or a file was replaced. | Halt publishing, compare commit/pipeline IDs, and regenerate from the same artifact. |
| Package upload rejected | `CI_JOB_TOKEN` lacks package write permission or registry is disabled. | Check project settings and job token permissions; avoid widening token scopes unnecessarily. |
| SBOM missing licenses or PURLs | Metadata absent from source or tool cannot identify package. | Check cataloger, dependency metadata, and supplement from verifiable sources. |
| Scanner flags component not found in current source | SBOM belongs to an older artifact/release or dependency lives in the base image. | Compare package version, image digest, and released commit. |
| SBOMs differ across two releases | Dependencies, build, base image, or cataloger tool changed. | Diff component lists, source digests, and tool versions; confirm changes were intentional. |

When investigating, compare commit SHA, pipeline ID, artifact digest, SBOM checksum, tool version, and package version. These identifiers clarify whether a discrepancy stems from the product, scanning method, or advisory data.

## Hands-On Exercise

1. Create a Maven application producing `target/orders-api.jar` and run `mvn clean verify`.
2. Add an SBOM job using a pinned Syft version to scan the JAR or distribution directory.
3. Export CycloneDX JSON, verify the file is non-empty, and confirm `bomFormat`, `specVersion`, and `components`.
4. Run a CycloneDX-compatible validator to verify the full schema.
5. Generate SHA-256 checksums for the JAR and SBOM; store them together as artifacts.
6. Declare `artifacts:reports:cyclonedx` if supported by your GitLab instance and keep the SBOM in `artifacts:paths`.
7. Upload the JAR, SBOM, and checksums to the Generic Package Registry under the commit SHA.
8. Download the package in a consumer job and verify checksums before use.
9. Change a dependency or base image and rebuild; compare the old and new SBOMs.
10. If releasing a container image, scan by pushed digest and associate the SBOM with that exact digest.

Upon completion, you can publish artifacts together with verifiable, traceable SBOMs. Creating inventories from the exact artifact or image, binding them to commits and digests, validating prior to upload, and updating them whenever product contents change ensures SBOMs remain valuable to users, operations, and vulnerability management workflows.
