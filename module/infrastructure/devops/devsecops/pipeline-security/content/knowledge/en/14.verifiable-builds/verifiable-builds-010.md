# Recording Input Sources and Build System Identity

In module **DEVSECOPS_PIPELINE_SECURITY**, an artifact is only verifiable when the organization knows which inputs produced it and which system executed the build process. A single commit SHA does not describe the entire build: dependencies, submodules, base images, compilers, plugins, workflows, data-fetching scripts, and build parameters can all affect the outcome. Similarly, the name of the person who clicked the pipeline run button does not fully identify the execution system, used permissions, or the actual builder that created the artifact.

Provenance evidence must link the artifact with **actually resolved input sources** and a **verified builder identity**. This information helps investigate when a malicious dependency is discovered, identify artifacts affected by a compromised runner or toolchain, verify policies prior to publish/deploy, and support build reproduction. Data must be collected from the execution system and authoritative sources; a metadata file self-reported by the build code itself is insufficient to prove origin.

## Learning Objectives

After this lesson, learners can:

- Enumerate input categories affecting artifacts and distinguish declared inputs from actually resolved inputs.
- Record source repository, revision, dependencies, toolchain, build definition, images, and external data.
- Separately identify builder identity, workload identity, runner, and workflow context.
- Design provenance bound to artifact digests with verifiable signatures/issuing identities.
- Avoid recording secrets or sensitive data in provenance, logs, and build manifests.
- Integrate collection of materials and builder identity into pipelines, then enforce policies rejecting missing or mismatched evidence.
- Store evidence that can be queried, audited, and linked to publish/deploy events.

## 1. Why Must Input Sources and Builder Identity Be Recorded?

During an incident, the first question is usually which artifacts are affected. Answering requires knowing from which source, which dependencies, which toolchain, which workflow, and which builder an artifact was created. If only release names or version numbers are stored, the organization may be unable to distinguish two identically named artifacts built from different inputs.

Recording input sources and builder identity serves these goals:

- **Traceability:** linking artifact digests to specific repositories, commits, dependencies, and runs.
- **Impact assessment:** finding all artifacts using a package, base image, compiler, or action discovered to have issues.
- **Source verification:** checking that artifacts were built from approved repositories and workflows.
- **Access control:** identifying which workload received credentials or executed builds, publishes, signing, and deployments.
- **Investigation:** distinguishing incidents in source, dependencies, runners, toolchains, or control planes.
- **Reproduction:** providing input manifests and environment details to re-run the build.
- **Auditing:** proving which builder and policies a specific artifact passed through prior to release.

Provenance does not replace code review, vulnerability scanning, or dependency signature verification. It supplies evidence of the relationship among inputs, builders, and outputs so other controls have more trustworthy data.

## 2. Distinguishing Related Concepts

Data fields are often lumped together despite having different purposes:

| Concept | Contents | Examples |
|---|---|---|
| Source identity | Source code and revision identifiers | Repository ID, commit SHA, tag, submodule commit. |
| Materials / resolved dependencies | Inputs used or resolved during the build | Packages and digests, base image digest, compiler image, action commit. |
| Build definition | Rules describing how to build the artifact | Workflow file, reusable workflow, build script, build type, and parameters. |
| Builder identity | Identity of the system responsible for executing the build | CI service or builder workload trusted by the organization. |
| Runner identity | Identity of the environment/worker executing a job | VM ID, runner ID, Kubernetes pod/service account, or image digest. |
| Workflow actor | Person or application triggering the event | Account opening a pull request or person clicking release. |
| Invocation identity | Identifier of a specific run | Workflow run ID, job ID, or invocation URI. |
| Artifact identity | Identifier of output content | Artifact name alongside SHA-256 digest or OCI digest. |

Builder identity is not synonymous with actor. A user may initiate a workflow, yet the builder service is the system executing the build. Runner is also not necessarily the builder identity: the runner is the execution environment; builder identity describes the trusted system/process responsible for issuing evidence. Record these identifiers separately to avoid false inferences about origin.

## 3. Comprehensive Inventory of Input Categories

A build typically consumes many inputs beyond the primary source. The inventory must include every component capable of affecting the artifact or build decisions.

| Input Category | Examples to Record | Appropriate Collection Source |
|---|---|---|
| Primary source | Repository, commit SHA, ref, tag, source archive digest | SCM API, checkout metadata, and build service. |
| Submodules and secondary sources | Submodule commits, Git LFS objects, generated source, vendored code | Git metadata, lockfiles, and checkout tools. |
| Dependencies | Package name, ecosystem, version, registry, digest | Package manager, lockfiles, proxies/mirrors, and dependency scanners. |
| Toolchain | Compiler, linker, SDK, runtime, package manager, build plugins | Build image manifest, version queries, and image digest. |
| Base images | OS image, container base, builder image | OCI manifest, registry metadata, and digest. |
| Build definition | Workflows, reusable workflows, actions, scripts, templates, and parameters | SCM revision, CI control plane, and workflow execution records. |
| External data | Schemas, API response snapshots, codegen inputs, fixtures, and downloaded files | Fetch logs, URI, version, digest, and upstream source. |
| Cache | Cache key, creator source, restored materials | Cache service metadata and job/run identity. |
| Environment configuration | OS, architecture, locale, timezone, build-affecting variables | Runner image, job configuration, and build environment records. |
| Security tooling | Scanners, signers, attestation generators, and policy bundles | Tool image/version, policy repository, and service identity. |

Not every field needs to be included in a provenance record at the same level of detail. Prioritize inputs that genuinely affect the artifact, while storing more detailed manifests in the build system for querying when needed. If an input cannot be determined, mark it as unknown or incomplete; do not assume it has no impact.

## 4. Distinguishing Declared Inputs from Actual Inputs

Manifests or workflows describe what the pipeline intends to use. However, the execution environment may resolve a different version, download extra binaries, follow redirects to another host, or retrieve data from undeclared caches. Therefore, distinguish three layers:

- **Declared inputs:** what source, lockfiles, workflows, or configurations request.
- **Observed inputs:** what package managers, runners, builders, and networking actually downloaded or used.
- **Verified inputs:** inputs matched against accepted sources, digests, signatures, or policies.

For example, a lockfile declares package `library-x` at version `2.4.1`. The actual build might download the package from an internal registry mirror; provenance needs to record the actual version and digest while storing the mirror's upstream/reference if available. If a script additionally downloads `compiler-helper` from a direct URL, that input must also be recorded instead of listing only lockfile dependencies.

### How to Reconcile

1. Collect manifests and lockfiles from the exact commit.
2. Collect resolution logs or metadata from package managers/proxies.
3. Compare requested versions and digests against actual bytes used.
4. Record redirects, mirrors, cache hits/misses, and download sources if they affect origin.
5. Collect actual image digests and versions of toolchains.
6. Record files/data generated or additionally downloaded during the build.
7. Classify discrepancies and reject promotion if critical inputs are unexplained.

Do not generate provenance solely from YAML contents supplied by the repository. Actual data must come from the CI control plane, builder, package manager, registry, image runtime, or authoritative monitoring systems.

## 5. Recording Source Repository and Revision

Source identity must be accurate enough to identify the built content. Branch names or tags are not immutable identifiers because they can be moved or updated.

Fields to record:

- Canonical repository URL and stable repository ID if provided by the platform.
- Organization/namespace owning the repository.
- Full commit SHA checked out.
- Ref or tag that triggered the workflow.
- Base/head commits if building from a pull request.
- Submodule commits and Git LFS objects used.
- Source archive digest if building from an archive instead of a Git checkout.
- Relevant review/branch protection status or release reference.

For pull requests, record both the tested revision and its relationship to the base branch. Do not record only a pull request title or PR number. For release builds, record the actual packaged commit SHA and the tag/release reference linked to that commit.

### Do Not Use Mutable Refs as Sole Source Identity

Values like `main`, `release`, `latest`, or tags can move. They are useful for describing context but insufficient for identifying content. Store the commit SHA or source archive digest and use it in verification policies.

If a tag is signed, store signer verification results and the target commit. A tag signature does not replace recording the commit SHA; you need to know exactly which content the tag pointed to at build time.

## 6. Recording Dependencies and Materials

Materials are inputs involved in creating the artifact. For dependencies, do not record only name and version; record source and digest so actual content can be distinguished.

For each critical package or module, store:

- Package URL or canonical ecosystem identifier where available.
- Resolved version.
- Registry/proxy/mirror and known upstream.
- Digest/checksum of package bytes.
- Signature/provenance reference and verification result if available.
- Direct or transitive relationship.
- Lockfile or dependency graph that produced the resolution.
- Policy status, advisories, and exceptions if applicable.

For base images or toolchain images, record OCI digest, registry, repository, platform/architecture, and signatures/provenance per policy. For actions/plugins, record repository, commit SHA or package digest, version, and permissions used.

### Transitive Dependencies and Dynamically Downloaded Packages

Transitive dependencies often do not appear directly in primary configuration files. Use the package manager to capture the resolved dependency graph, then link each node to its version/digest. If a package has install scripts that download additional binaries, those binaries are also materials to record.

For data fetched dynamically from APIs or URLs, store the non-secret source URI, timestamp, version/snapshot, and content digest. Never record credentials or query strings containing tokens. If data changes over time and cannot be snapshotted, mark the build as having dynamic inputs and clearly state reproduction limitations.

## 7. Recording Build Definition and Execution Process

The build definition describes how inputs are transformed into the artifact. If workflows or scripts change, the same source commit can yield different outputs.

Information to record:

- Path to workflow/pipeline file and the commit containing it.
- Referenced reusable workflows or templates, with immutable commits/digests.
- Actions/plugins and actual versions.
- Build scripts, Makefiles, Dockerfiles, build configurations, and digests if packaged separately.
- Build type or process type (e.g., compile, package, container image build).
- External parameters affecting the outcome, excluding secret values.
- Internal parameters applied by the builder/control plane where capturable.
- Trigger type, ref, environment, and approval context.

Workflow files may reference actions by mutable tags or fetch scripts from URLs. In that case, saving only the workflow commit is insufficient; record revisions/digests of the actions, scripts, and templates actually resolved.

### Workflow Identity and Builder Identity

Workflow identity describes the process executed; builder identity describes the trusted system executing the build. One workflow can run on multiple different runners or invoke a remote build service. Store both workflow reference and builder identity so consumers know which process requested the build and which system produced the artifact.

Never allow pull-request code to self-assign `builder.id` or workflow identity via environment variables and treat that as evidence. Those values must be generated or verified by the trusted control plane/builder.

## 8. Identifying Builder Identity

Builder identity is the identifier of the system or workload responsible for executing the build and generating provenance. It can be a managed CI service, a dedicated build service, or a builder workload whose identity is bound to the platform.

A trustworthy builder identity should have:

- A stable and verifiable identifier.
- An accountable operational owner.
- An explicit identity source and issuer.
- Constraints on which repositories, workflows, projects, or organizations may use it.
- Least-privilege permissions to read materials and write artifacts/provenance.
- Credential lifecycle and revocation mechanisms.
- Audit logs for invocations, used permissions, and outcomes.
- Processes protecting images, control plane, runners, and build definitions.

Do not use an arbitrary string such as `trusted-builder` as an identity without a mechanism to verify it. Consumers need to know which issuer provided that identity, how signatures are verified, and which policy authorizes it to produce artifacts.

## 9. Distinguishing Builder, Runner, Actor, and Signer

A single build can involve multiple identities:

| Identity | Role | Examples |
|---|---|---|
| Actor/initiator | Initiates the event or workflow request | PR author, dependency-update bot, or user clicking release. |
| Workflow identity | Triggered CI process | Verified repository + workflow file + ref. |
| Builder identity | System responsible for executing build process and generating provenance | Managed CI builder or build service identity. |
| Runner identity | Specific machine/VM/pod running the job | Ephemeral VM ID, runner group, and image digest. |
| Source identity | Checked-out source code | Repository ID and commit SHA. |
| Signer identity | Identity signing artifacts or attestations | KMS/HSM key identity or keyless certificate identity. |
| Publisher identity | Workload pushing artifacts to registry/release store | Package publisher role or registry service account. |

These identities may overlap technically on some platforms, yet must not be conflated conceptually. For example, the build initiator is not necessarily the artifact signer; a runner VM is not necessarily the builder authority; the signer may be a separate service signing digests only after policy passes.

### Do Not Confuse the Workflow Runner/Actor with the Artifact Owner

If someone clicks the release button, that does not prove that person directly built the artifact. The artifact was produced by the builder identity with specific source/materials and invocation. Audits must retain both actor and builder to trace both the request and execution.

## 10. Verifying Builder Identity via Workload Identity

Workload identity/OIDC can supply short-lived credentials for builders to prove identity to provenance services, registries, or clouds. Trust policies should restrict issuer, audience, subject, repository, workflow, and environment as required.

Checks:

- Issuer must be a trusted identity provider.
- Audience must target the token-receiving service.
- Subject or claims must identify the exact repository/workflow/ref/environment.
- Token must be unexpired and signature verified against issuer metadata.
- Assumed role grants only permissions needed for building or generating provenance.
- Tokens must not be passed to untrusted PR/fork jobs if the role holds sensitive permissions.
- Builders must not share roles with production runtimes or deployments without explicit justification.

A valid OIDC token only proves the workload met the issuer's identity conditions. The target service must still map it to a least-privilege role. Never accept self-constructed script claims or environment variables unverified by the platform.

### Binding Builder Identity by Repository and Workflow

Do not check only the organization owning the repository. An organization may contain experimental repositories, forks, untrusted archival code, and production release workflows. The role generating release provenance must bind specific repositories and workflows, protected refs, and approved builder services.

When using reusable workflows, record both caller workflow and reusable workflow revisions. Pin reusable workflows by commit SHA or equivalent immutable mechanism so upstream changes cannot silently alter a trusted process.

## 11. Example Provenance Binding Artifact with Materials and Builder

The JSON snippet below illustrates a structure following in-toto Statement and SLSA Provenance v1. This is a simplified example explaining key fields; actual schemas must comply with the standard version and attestation tools used by your organization.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "service-api.tar.gz",
      "digest": {
        "sha256": "<ARTIFACT_SHA256>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.internal/build-types/containerized-release/v1",
      "externalParameters": {
        "repository": "https://example.internal/org/service-api",
        "commit": "<FULL_COMMIT_SHA>",
        "workflow": ".github/workflows/release.yml"
      },
      "resolvedDependencies": [
        {
          "uri": "pkg:npm/example-library@4.2.1",
          "digest": {
            "sha256": "<DEPENDENCY_SHA256>"
          }
        },
        {
          "uri": "oci://registry.example.internal/build/toolchain",
          "digest": {
            "sha256": "<TOOLCHAIN_DIGEST>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.internal/builders/release-v3"
      },
      "metadata": {
        "invocationId": "https://ci.example.internal/runs/<RUN_ID>"
      }
    }
  }
}
```

Placeholder values must be replaced with actual identifiers and digests. `builder.id` must point to a builder identity trusted by consumers per policy, not a self-declared script label. `subject.digest` must match the exact published/deployed artifact. `resolvedDependencies` must reflect actually resolved materials rather than only intended dependencies in manifests.

Full provenance under the chosen schema may include additional invocation metadata, start/finish timestamps, byproducts, and other details. Do not invent arbitrary fields and assume verifiers will understand them; use supported libraries and schema versions.

## 12. Collecting Materials from the Execution System

For provenance to reflect reality, data must be collected where dependencies are resolved and toolchains are invoked.

Useful data sources:

- SCM checkout metadata: repository, commit SHA, ref, submodules, and LFS.
- Package manager resolution: packages/versions, lockfiles, registries, integrity/digests, and dependency trees.
- Proxy/mirror logs: upstreams, cache hits/misses, endpoints, and digests if available.
- Container runtime: image names, digests, platforms, and image configurations.
- Build system: compilers, linkers, SDKs, plugins, commands, and build parameters.
- CI control plane: workflow files, action/reusable workflow revisions, run ID, job ID, and trigger.
- Runner agent: runner identity, image version, architecture, and lifecycle.
- Network monitor: domains/endpoints contacted during the build, if required by policy and observable by the system.
- Artifact store: output name, digest, media type, package version, and upload identity.

Not all sources share equal trustworthiness. Prioritize data generated by the control plane or managed services; use runner logs as supplementary evidence. If repository scripts can edit manifest files post-build, protect or verify those manifests against independent data.

### Collecting Transitive Dependencies

The dependency graph must be resolved within the exact workspace and lockfile of the built commit. A package listing command run on a developer's laptop or another build does not prove the pipeline used the exact same dependencies.

Example collection commands by ecosystem:

```bash
npm ls --all --json > dependency-tree.json
go list -m -json all > go-modules.json
mvn dependency:tree -DoutputFile=dependency-tree.txt
```

These commands are examples only. They must run inside a clean build environment with a pinned package manager version. Outputs may contain internal URLs or sensitive details; filter credentials before saving and bind files to run ID and commit SHA.

## 13. Recording Network-Fetched Inputs and Dynamic Data

Some inputs do not appear in lockfiles: schemas fetched from APIs, binaries downloaded in scripts, service-generated files, models, fonts, fixtures, or configuration data. If they affect the artifact, they must be recorded.

For each external input:

- Non-secret source URI or identifier.
- Provider/upstream and actual endpoint after redirects.
- Version, snapshot, release ID, or retrieval timestamp.
- Digest of downloaded content.
- Signature/provenance if supplied by the source.
- Identity of the workload performing the fetch.
- Verification policy and result.
- Artifact or build step consuming that input.

Do not record tokens in URLs, query strings, headers, or logs. If an endpoint contains sensitive query parameters, store the URI with secrets stripped and record a safe reference to the connection configuration.

### Time-Varying Data

If a build queries an API returning time-varying data, store a controlled snapshot or clearly document it as a dynamic input. If data cannot be recreated, provenance must reflect that limitation. Do not record a generic URL and claim it suffices to reproduce the build.

## 14. Recording Cache and Environment State

Caches can alter the actual content used. Provenance must record cache keys and creation sources when caching influences inputs or substitutes for fresh downloads.

Details to record:

- Cache service/namespace and cache key.
- Digest of lockfile or manifest forming the basis of the cache key.
- Run ID/identity that created the cache if available.
- Packages or files restored from cache and verified digests.
- Cache hit/miss, creation time, and trust tier policy.
- Runner image digest, OS, architecture, and toolchain versions.
- Build-affecting environment variables, excluding secret values.

Do not treat caches as independent origins. If cache creator identity is unknown or contents are unverified, do not use it for release builds. Caches from PR jobs must not be consumed by signing/publish/deploy jobs.

## 15. Preventing Secrets from Leaking into Provenance

Provenance must contain enough detail for traceability without becoming a credential store. Values such as tokens, passwords, private keys, credentialed signed URLs, secret environment variables, or sensitive configuration contents must never be written into attestations.

Instead of storing secret values:

- Record the secret name/reference or credential type if needed for audit.
- Record assumed roles/scopes, not access tokens.
- Record required verified issuer, audience, and subject claims while stripping unnecessary sensitive claims.
- Record certificate/key IDs or KMS key references, not private keys.
- Record endpoints with secret query parameters removed.
- Record configuration hashes/references if policy allows and weak secrets cannot be reversed from the hash.

Before storing provenance, inspect external parameters, invocation, and environment fields to ensure scripts did not inject secrets. Log masking does not substitute for filtering data before generating attestations.

## 16. Signing and Verifying Provenance

Provenance must be protected so consumers know who created it and that data has not been altered. You can use managed KMS/HSM key signing or keyless mechanisms based on workload identity/ephemeral certificates.

The verification process should check:

1. Envelope/statement matches a supported schema and version.
2. Signature is valid and trust anchor/issuer is accepted.
3. Signer identity matches an approved builder service or attestation service.
4. Subject digest matches the artifact under evaluation.
5. Source repository and commit lie within permitted scope.
6. Workflow/build type conforms to policy; not an untrusted PR/fork workflow.
7. Critical materials have valid digests and origins.
8. Invocation/run ID and timestamps are reasonable and consistent with CI audit logs.
9. No required fields are missing or declared by untrusted sources.

A valid signature does not prove the builder was uncompromised. Protect builder images, control planes, identity federation, policies, and signing permissions. If a signer can sign any artifact without checking source/workflow, provenance may be cryptographically valid yet fail trust policy.

## 17. Designing Policy for Builder Identity

Policies should prescribe which builders may generate provenance for which artifact types. Avoid one generic identity authorized to generate attestations for every repository and every environment.

Example matrix:

| Builder Identity | Permitted Source/Workflow | Permitted Artifacts | Prohibited |
|---|---|---|---|
| `builder-pr-validation` | Validation workflows in designated repositories | Test reports and temporary artifacts | Release provenance, package publishing, or production deployment. |
| `builder-release-service-api` | Protected release workflows of `service-api` | Release artifacts for that service | Building source from forks or other repositories. |
| `builder-container-release` | Approved image build workflows | OCI images and image provenance | Writing packages to out-of-scope namespaces. |
| `builder-repro-check` | Independent rebuild process, read-only materials | Comparison/rebuild evidence | Modifying reference artifacts or self-approving releases. |

Policies should bind issuer, audience, repository ID, workflow path/revision, ref, environment, and builder service. If one condition uses a wildcard, remaining conditions must be sufficiently tight with approved justification.

### Separating Builder and Publisher Authority

Builders create artifacts and provenance; publishers push artifacts into registries or release stores. Both functions may be performed by the same service, yet require logical permission separation and auditing. Build jobs should not hold permissions to overwrite released packages when they only need to create temporary artifacts. Publisher jobs should only publish verified digests without re-running build scripts.

## 18. Checking Provenance Completeness and Consistency

An attestation can be validly signed yet still lack materials or contain conflicting data. Policies must check completeness, not merely file existence.

Checks:

- Subject digest matches the exact artifact.
- Commit in provenance matches the checked-out revision and source policy.
- Workflow identity matches the reviewed/pinned workflow.
- Builder identity matches allowlist and runner/build service records.
- Dependency manifest matches actually resolved materials.
- Toolchain/base image digests match runner/build image records.
- Invocation ID exists in the CI control plane without anomalous duplication.
- Build timestamps align with logs and certificate validity.
- Critical inputs do not carry unknown status beyond policy thresholds.
- No secret values or sensitive data appear in the statement.

If provenance lacks an optional field, execution may continue per policy. If source commit, builder identity, or subject digest is missing for a release artifact, promotion must typically halt because the relationship among inputs, builder, and output cannot be verified.

### Fail Closed for Mandatory Evidence

If the verifier cannot reach the trust service, transparency log, or required identity source, do not interpret that error as success. Mark status as unverifiable, retry per policy, or halt release. Every exception needs an owner, justification, expiration, and compensating controls.

## 19. Integrating into CI/CD Pipelines

Provenance collection must occur throughout the pipeline, rather than appending a JSON file after the build completes with no connection to actual data.

A reference flow:

1. **Source checkout:** control plane records repository ID, commit SHA, ref, event, and workflow identity.
2. **Dependency resolution:** package manager/proxy records package, version, digest, upstream, and lockfile.
3. **Toolchain setup:** runner records image digest, OS, architecture, compiler, SDK, and plugins.
4. **Build invocation:** builder records build type, non-sensitive parameters, invocation ID, and timestamps.
5. **Artifact output:** artifact store computes digest and returns an immutable reference.
6. **Provenance generation:** builder binds subject digest to source, materials, workflow, and builder identity.
7. **Attestation signing:** protected signer signs the statement; raw keys never reside on runners.
8. **Policy verification:** verifier inspects signer, subject, source, builder, materials, and completeness.
9. **Publish/promotion:** publisher accepts only policy-passed artifact digests; audit records package/version and identity.
10. **Deployment:** deployment records reference the same digest, environment, approver, and outcome.

### Do Not Generate Provenance by Trusting Self-Reported Job Output

A script in the repository can write a `provenance.json` file with any builder ID or commit. If the attestation service simply signs that file without obtaining data from the control plane/builder, an attacker can forge fake evidence.

Have the builder service or attestation service obtain invocation and identity details from authoritative sources. If the pipeline passes parameters, the verifier must cross-check them against independent claims and logs. Never allow PR/fork jobs to use the release builder's signer identity.

## 20. Example CI Configuration for Recording Sources and Identity

The GitHub Actions example below illustrates recording non-sensitive metadata inside a job. This is supporting data; trustworthy provenance still must be generated and signed by an approved attestation service/action, obtaining identity from the platform and binding to the actual artifact digest.

```yaml
permissions: {}

jobs:
  build_release:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Checkout exact revision
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Record non-secret build context
        env:
          SOURCE_COMMIT: ${{ github.sha }}
          SOURCE_REPOSITORY: ${{ github.repository }}
          WORKFLOW_REF: ${{ github.workflow_ref }}
          RUN_ID: ${{ github.run_id }}
        run: |
          mkdir -p build-metadata
          printf 'commit=%s\n' "$SOURCE_COMMIT" > build-metadata/context.txt
          printf 'repository=%s\n' "$SOURCE_REPOSITORY" >> build-metadata/context.txt
          printf 'workflow_ref=%s\n' "$WORKFLOW_REF" >> build-metadata/context.txt
          printf 'run_id=%s\n' "$RUN_ID" >> build-metadata/context.txt
          ./trusted-tools/record-observed-materials --output build-metadata/materials.json

      - name: Build artifact
        run: ./trusted-tools/build-release --output dist/

      - name: Generate and verify provenance
        run: ./trusted-tools/attest-release \
          --artifact dist/service-api.tar.gz \
          --metadata build-metadata/context.txt \
          --materials build-metadata/materials.json
```

Actions/tools in the example are placeholders and must be pinned to full commit SHAs. `id-token: write` only permits the job to request an OIDC token; the target service's trust policy must verify issuer, audience, repository, workflow, and ref. The `context.txt` file generated by the job is not independent identity evidence. The attestation tool must reconcile metadata against the control plane, compute the artifact digest, and sign the statement using a managed identity. Never put secrets into metadata files or outputs.

In real systems, prefer actions or build services that produce provenance conforming to organization-supported standards. If building custom tooling, validate schemas, signatures, builder identity, and material sources using an independent verifier prior to publishing.

## 21. Storing, Querying, and Linking Evidence

Provenance must be stored where it can be queried by artifact digest, source commit, builder identity, and invocation ID. If stored only in a runner workspace that is subsequently destroyed, evidence can be lost or tampered with before retention.

The storage system should:

- Protect attestation integrity and signatures.
- Restrict write/delete permissions; builders may only write evidence for in-scope invocations.
- Support querying by subject digest, repository, commit, builder, and timestamp.
- Link provenance with SBOMs, vulnerability scans, signatures, release records, and deployment records.
- Store policy versions and verification outcomes.
- Maintain retention aligned with artifact lifecycles and investigation/compliance requirements.
- Stream audit logs to systems independent of runners and registries where appropriate.
- Contain no secrets or unnecessary personal data.

When artifacts are copied or promoted across multiple registries, retain original digests and provenance. If a transformation alters bytes, compute a new digest and generate evidence linking transformation inputs/outputs; never reuse old artifact provenance for new content.

## 22. Using Provenance for Incident Investigation

When a dependency, toolchain, or builder is found compromised, provenance enables determining blast radius by materials and builder identity.

Investigation procedure:

1. Identify the affected package/toolchain/runner or builder identity and the risk window.
2. Query provenance by material digest, builder ID, source commit, and invocation time.
3. List artifact subject digests produced within scope.
4. Correlate artifacts with package versions, releases, and deployment records.
5. Inspect signers, policy decisions, and builder permission logs.
6. Quarantine undeployed artifacts; assess deployed artifacts under incident procedures.
7. Revoke credentials and update trust policies or builder images as needed.
8. Rebuild from verified source/materials and generate new provenance.
9. Record investigation results and link old/new artifacts to support auditing.

If provenance lacks materials or builder identity, document the gap and consult registry logs, package proxies, CI control planes, and network telemetry to supplement. Never infer that an unrecorded input was "not used."

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Recording only commit SHA | Unknown actual dependencies, toolchains, or workflows | Record materials, build definition, and builder identity. |
| Recording only the person who clicked run | Confuses actor with build execution system | Record actor, workflow, builder, runner, and signer separately. |
| Using branch names as source identity | Branches can change after the build | Record commit SHA and source digest. |
| Listing only manifest dependencies | Omits transitive dependencies and dynamically fetched binaries | Collect resolved materials from package managers/proxies/build runtimes. |
| Trusting metadata written by build scripts | Untrusted code can spoof builder/source | Obtain identity and invocation from trusted control plane/builder. |
| Omitting artifact digest | Provenance is unbound to specific bytes | Compute subject digest and re-verify before publish/deploy. |
| Conflating runner identity with builder identity | Cannot determine actual permissions and accountability | Record runner, builder service, and workflow context separately. |
| Writing raw tokens into provenance | Evidence becomes a secret leak | Store only role/scope/reference and filtered required claims. |
| Checking signatures only | May accept unauthorized signers or bad materials | Verify identity, subject, source, builder, materials, and policy. |
| Storing provenance in workspace | Can be lost or altered alongside runner | Store in an independent, controlled, auditable store. |

## 24. Checklist for Recording Input Sources and Builder Identity

- [ ] Artifact has a name and immutable digest; subject digest is bound to provenance.
- [ ] Source repository, repository ID, commit SHA, ref/tag, and submodule revisions are recorded.
- [ ] Workflows/build definitions, reusable workflows, actions/plugins, and their commits/digests are recorded.
- [ ] Direct/transitive dependencies include package identity, version, registry/upstream, and digest.
- [ ] Base images, toolchains, compilers, SDKs, and build plugins have actual versions/digests.
- [ ] Network-fetched data, schemas, generated inputs, and external binaries record source URI, digest, and timestamp.
- [ ] Declared inputs are reconciled against observed inputs; discrepancies are explained or rejected.
- [ ] Builder identity has an issuer, owner, scope, and verification mechanism; not a self-declared label.
- [ ] Runner identity, workflow identity, actor, signer, and publisher are distinguished.
- [ ] OIDC/federation trust policies bind required issuer, audience, repository, workflow, ref, and environment.
- [ ] Provenance is generated from a trusted control plane/builder, signed or protected, and verified against a supported schema.
- [ ] Materials reflect actual inputs, including transitive dependencies, toolchains, and significant caches.
- [ ] No secret values, raw tokens, private keys, or credentialed URLs appear in metadata.
- [ ] Subject digest, source, builder, materials, and invocation are checked consistently before publish/deploy.
- [ ] Provenance and audits are stored in an independent store, queryable by digest, commit, builder, and run ID.
- [ ] Procedures exist to query provenance to identify affected artifacts when dependencies or builders experience incidents.

If an item fails, document the unverified artifact, source, material, or builder, missing data sources, owner, and conditions to fulfill before promotion. Prioritize production release artifacts and builders authorized to issue evidence or access sensitive credentials.

## Conclusion

Recording input sources and build system identity is the foundation for tracing artifacts and assessing build trustworthiness. Provenance must link the subject digest with source revision, resolved dependencies/materials, build definition, invocation, and verified builder identity. Collect data from control planes, package managers, registries, runners, and builders; reconcile declared inputs against observed inputs; distinguish builders from actors, runners, and signers; and protect signatures while excluding secrets from evidence. When complete provenance is stored independently and verified prior to publish/deploy, organizations can determine where an artifact came from, which system built it, and how it is impacted when a component in the build chain experiences an incident.
