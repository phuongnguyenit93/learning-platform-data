# Trust Level Shifts When Transferring Artifacts or Information Between Jobs

In a CI/CD pipeline, jobs frequently exchange data to coordinate testing, building, packaging, and deployment. This data can be artifact files, scan reports, output values, manifests, images, caches, or commit metadata. The fact that one job produced data does not mean the next job can trust it unconditionally. Whenever data crosses the boundary between two jobs, its trust level must be re-evaluated based on its origin, the producing job's permissions, how it was stored and transferred, and how the receiving job intends to use it.

What must be protected is the relationship between data and execution privilege. A pull request check job may run code controlled by an external contributor. If a release job fetches an artifact, cache, or output produced by that job and uses it in a context holding secrets or production write permissions, untrusted data has crossed a trust boundary and can steer a privileged operation. Pipelines must therefore verify data at every handoff, constrain how the receiving job uses it, and preserve evidence for traceability.

## 1. Cross-Job Data Transfer Is a Trust Boundary Crossing

Jobs within the same workflow must not be treated as a single uniform trust domain. Each job may run on a different runner with different identities, permissions, secrets, networks, and inputs. A job reading public code carries a different risk profile from a job signing artifacts or deploying to production. A trust boundary arises whenever a downstream job consumes data from an upstream job, particularly when the consumer holds higher privileges.

For example, Job A runs tests on a pull request from a fork. It can read contributor-controlled contents and generate reports and build files. Job B runs after code is merged and holds registry write permissions. If B downloads files from A based solely on an artifact name or a run ID supplied by input data, B could receive data from an untrusted run. If B executes scripts, plugins, or binaries inside those files, risk escalates further because data has become executable code in a high-privilege job.

A handoff must be evaluated across at least six properties:

| Property | Question to answer |
|---|---|
| Provenance | Which job, workflow, repository, commit, and event produced the data? |
| Integrity | Was the data altered, overwritten, or swapped in transit or storage? |
| Authenticity | Is there trustworthy evidence that the expected producer created this data? |
| Scope and privilege | To what extent is the receiving job allowed to read, parse, execute, or deploy the data? |
| Freshness | Does the data belong to the current run or could stale data be replayed? |
| Structure and semantics | Does the data match the format, schema, and meaning expected by the receiving job? |

A matching digest only verifies integrity. It does not prove who created the data or that the data is safe. Similarly, a valid signature is only meaningful if the signing identity and signing authorization conditions are trusted. These properties must be assessed together.

## 2. Identifying Data Types Crossing Job Boundaries

Data transfer mechanisms have distinct security characteristics. Distinguishing them helps select appropriate controls.

| Data type | Common purpose | Risks when transferring between jobs |
|---|---|---|
| File artifacts | Binaries, packages, reports, bundles, or config files | Files swapped, overwritten, maliciously crafted, or originating from another run |
| Job outputs | Status, versions, paths, digests, image names, or control values | Values controlled by untrusted input can cause injection or alter deploy flow |
| Caches | Downloaded dependencies, build results, intermediate directories | Cache poisoning, restoring stale files, or sharing data across trust domains |
| Shared workspaces or volumes | Direct file sharing between steps/jobs | Subsequent jobs read leftover data, files get replaced, or access permissions are too broad |
| Check reports | SAST, SCA, test, container scan, or policy results | Fabricated, missing, stale, or unbound to the artifact actually being released |
| Manifests and metadata | File lists, versions, commits, digests, dependencies | Forged metadata or mismatch with actual contents |
| Container images | Runtime environments or packaged artifacts | Mutable image tags changed, images from untrusted registries, or unverified code inside |

Artifacts are typically stored and downloaded as a unit. Job outputs are typically small values used for coordination. Caches are optimized for performance and may be reused across multiple runs. Never use caches as an authoritative artifact delivery channel; likewise, never treat job outputs as proof of provenance merely because the CI platform forwards those values automatically.

## 3. Classifying Producer and Consumer Trust Levels

Before designing data transfer mechanisms, identify who controls producer inputs and consumer privileges. A reference classification can be organized as follows:

| Producer group | Characteristics | Trust level to apply to outputs |
|---|---|---|
| Job from external pull request or fork | Code, tests, scripts, and part of config may be externally controlled | Untrusted; use only for analysis or testing in isolated environments |
| Job from unprotected internal branch | Anyone with branch write access can modify inputs or workflows | Conditionally trusted based on membership permissions, reviews, and branch policies |
| Job from protected branch | Commits and workflows passed defined review conditions | Higher trust if exact commit, workflow, and execution identity are verified |
| Release job with controlled signing or publish identity | Authorized to emit attestations or write registries per policy | Trusted only within verified privilege scope and conditions |

Data trustworthiness does not increase simply because it passed through an internal artifact store. Storage may protect data from accidental alteration, but it does not turn data generated by an untrusted producer into trusted data. The consumer must know the true origin of the data, not just the download location.

A practical rule is never to let a higher-privilege job execute content produced by a lower-trust job. If results from an untrusted job must be used, the consumer should treat them strictly as passive data: parse with a safe parser, bound size and format, run no bundled scripts, load no plugins from files, and never use those contents to decide secret access or deployment rights.

## 4. Secure Handoff Flow

The transfer workflow must verify producer identity, bind data to a specific run, inspect contents, and constrain consumer operations. The diagram below depicts a general flow:

```mermaid
flowchart TD
    A[Producer job] --> B[Create artifact and metadata]
    B --> C[Store immutable artifact]
    C --> D[Consumer identifies exact run and producer]
    D --> E{Origin and permissions valid?}
    E -- No --> X[Reject and log]
    E -- Yes --> F[Verify digest, signature, and provenance]
    F --> G{Contents match schema and policy?}
    G -- No --> X
    G -- Yes --> H[Consumer uses data within permitted scope]
    H --> I[Record acceptance and processing evidence]
```

Specific sequencing may vary by platform, but preserve these principles:

1. The producer creates data from verified inputs and records origin metadata.
2. Storage assigns an artifact identifier, limits write permissions, and prevents overwrites.
3. The consumer selects the exact run, repository, workflow, and producer per defined policy.
4. The consumer verifies integrity, signatures, or provenance where required by risk level.
5. The consumer validates structure, size, file types, and data fields prior to use.
6. The consumer performs only authorized operations; all sensitive decisions are independently verified.
7. Verification outcomes and accept/reject decisions are written to audit logs.

If a verification step yields no result, its status must be treated as unknown. Never default an unknown status to success just to keep the pipeline moving.

## 5. Binding Artifacts to the Exact Run and Origin

Artifact names are often workflow-defined and reused across runs. A name like `release-package` is insufficient to identify which artifact is being downloaded. The consumer must bind downloads to the verified run identifier, repository, workflow, producer job, and source commit. Account for reruns as well, since the same run can have multiple attempts or produce data at different timestamps.

Minimum metadata should include:

- Repository or project identifying the producer.
- Commit SHA and source ref; for pull requests, record both the source ref and tested commit.
- Trigger event type, such as pull request, push on a protected branch, or release tag.
- Workflow ID or revision, producer job, run ID, and run attempt.
- Artifact name, content type, size, and file digest.
- Creation timestamp, build tool versions, and builder info where available.
- Identity or attestation confirming origin per system policy.

The consumer must obtain attributes used for privilege decisions from verifiable sources, such as CI-platform-provided metadata or verified attestations. Never extract commit, run ID, or workflow name from a JSON file supplied inside an untrusted artifact and use them as authentication evidence. In-artifact metadata is useful for description, but must be reconciled with an independent source.

If the platform permits downloading artifacts by run ID, bind the run ID to accepted events, repositories, and workflows. Never download the "latest artifact" from a general branch when the release pipeline requires an artifact tied to a specific commit. Never let pull request inputs arbitrarily select which run or artifact a high-privilege job consumes.

## 6. Verifying Integrity, Signatures, and Provenance

Cryptographic digests detect content modification. The producer or storage system can record the digest, while the consumer recomputes the digest from the downloaded file and compares. The digest must be bound to the exact artifact identifier; if both digest and file come from an untrusted source, an attacker can replace both. Therefore, for artifacts eligible for release, obtain the digest from metadata or attestations authenticated over a trusted channel.

Signatures confirm that an identity signed the data or digest. The consumer must verify the trust chain, signing identity, privilege scope, and key issuance conditions. Do not merely check that "the signature is valid"; verify whether the signer is an authorized workflow or builder for that artifact type. If signing keys are shared too broadly or runners can request arbitrary signing, a valid signature can still mask an untrusted origin.

Provenance describes how the artifact was created, including source, builder, process, and key parameters. Attestations can bundle provenance with a signature for consumer verification. Policy can require that the artifact was built from a merged commit, an approved workflow revision, a managed builder, and dependencies from verified origins. Checked attributes must match the risk level; a provenance field that is present but unverified is not evidence.

A sound verification sequence is:

1. Verify the identity of the attestation or signature issuer.
2. Check that the subject digest in the attestation matches the received artifact.
3. Verify that repository, commit, workflow, and builder belong to the allowlist.
4. Check release conditions, such as a protected branch or verified tag.
5. Check required dependency, SBOM, or test policies.
6. Record the verification outcome alongside the artifact digest and consumer decision.

## 7. Treating Job Outputs and Metadata as Untrusted Data

Job outputs often drive downstream steps: selecting build matrices, naming files, deciding whether a deploy job runs, determining image tags, or passing paths. If an output is derived from pull request contents, branch names, commit messages, manifest files, or tool output over external data, that value may contain special characters or payloads designed to alter shell, workflow expression, or parser behavior.

Never concatenate outputs directly into shell commands or executed code. For example, the following practice is dangerous if `PACKAGE_NAME` can be controlled by untrusted input:

```sh
# Unsafe: data interpolated into shell code
eval "deploy-tool --package $PACKAGE_NAME"
```

Pass values as data parameters and validate type and format before use. For package names, restrict to an allowed character set and check membership in a configured allowlist. For paths, normalize the path, reject absolute paths or `..` segments when unnecessary, and verify the resolved path remains inside the expected directory. For URLs, allow only policy-approved schemes and hosts.

Prefer structured data formats such as JSON with strict schemas over command strings or arbitrary delimited text. Parsers must bound size, element count, nesting depth, and data types; reject missing required fields or unexpected types. Never use `eval`, `source`, shell expansion, or template expressions to turn metadata into code. When displaying values in logs, apply context-appropriate encoding so control characters cannot forge log lines or hide information.

An output like `deploy=true` must also never by itself grant deployment rights. Deployment decisions must be computed from commit trust status, security gates, environment approvals, and system policies. Producer outputs can serve only as input signals to that decision.

## 8. Controlling Caches and Reused Data

Caches are not release artifact stores. Caches may be reused across runs to speed up dependency downloads or compilation, meaning malicious content written into a cache can affect subsequent jobs. Risk grows when cache keys are overly broad or when jobs from untrusted branches can write caches restored by trusted release jobs.

Key measures include:

- Partition caches by repository, OS, toolchain, lockfile, and trust domain; never share writable caches between external pull requests and release jobs.
- Never allow untrusted jobs to write caches that higher-privilege jobs restore.
- Never store secrets, tokens, sensitive configs, or credentials inside caches.
- Use caches strictly for reproducible data; verify dependencies and artifacts after restoration.
- Clear or invalidate caches upon suspected poisoning, toolchain changes, or security incidents.
- Log cache keys and origin when caches influence build outcomes.

A cache miss typically only slows down a build; a cache hit from a different trust domain can corrupt or compromise the build. If a cache cannot be proven to belong to the same trust domain and match current inputs, discard the cache and regenerate data from verified sources.

## 9. Separating Producer and Consumer Permissions

Job permissions must match the operations the job performs. A producer creating artifacts does not necessarily need deploy rights. A consumer checking artifacts does not necessarily need registry write rights. A deploy job only needs read access to the right artifact and deployment permissions scoped to an approved environment.

A reference permission model:

| Job | Permissions to grant | Permissions to avoid |
|---|---|---|
| Pull request check | Read code, run tests, generate reports in staging area | Release secrets, production registry writes, deployment |
| Protected branch build | Read reviewed commit, fetch dependencies, produce artifacts and metadata | Repo admin rights or production deploy rights if unneeded |
| Verification and release | Read artifacts, verify evidence, write release registry per policy | Arbitrary execution of scripts taken from untrusted artifacts |
| Deployment | Read approved digest, acquire short-lived identity, deploy to permitted environment | Overwriting artifacts, altering policies, or accessing unrelated environments |

Where supported by OIDC or workload identity, issue short-lived credentials bound to job identity and repository, workflow, ref, or environment conditions. Never pass tokens from producer to consumer through artifacts or job outputs. Consumers should obtain their own identities from the authorization provider. This enables per-job revocation and keeps credentials out of intermediate data.

## 10. Illustrative Example: Build Once, Verify Before Deploying

The example below is platform-agnostic pseudocode. Key names and steps are not configuration syntax for a specific vendor; the purpose is to illustrate boundaries and control conditions.

```yaml
jobs:
  pull_request_checks:
    trust: untrusted_input
    permissions:
      source: read
    secrets: none
    steps:
      - run_tests_in_isolated_runner
      - create_test_report
      - publish_report_for_review_only

  protected_build:
    trust: protected_source
    permissions:
      source: read
      artifact_store: write_scoped
    conditions:
      - event_is_approved_push
      - ref_is_protected
    steps:
      - checkout_verified_commit
      - resolve_locked_dependencies
      - build_artifact_once
      - calculate_artifact_digest
      - generate_sbom_and_provenance
      - publish_immutable_artifact

  release_verification:
    trust: controlled_release
    permissions:
      artifact_store: read_scoped
    steps:
      - select_artifact_from_expected_run
      - verify_producer_identity_and_run
      - verify_digest_signature_and_provenance
      - validate_manifest_schema
      - evaluate_security_gate_results

  production_deploy:
    trust: privileged_environment
    permissions:
      artifact_store: read_scoped
      production_deploy: environment_scoped
    approval: required
    steps:
      - obtain_short_lived_deploy_identity
      - fetch_verified_digest
      - verify_digest_again_before_deploy
      - deploy_exact_approved_artifact
      - record_deployment_evidence
```

In this model, pull request reports serve reviews and are never fed straight into release jobs. Release artifacts are built from commits meeting protection criteria. The verification job selects the artifact from an identified run and verifies producer identity, digest, signature, provenance, and schema. The deploy job acquires a dedicated identity, requires approval, and deploys the exact verified digest. Re-verifying the digest before deployment detects tampering occurring after checks.

If the process needs to consume test results from a pull request, ingest the report strictly as passive data. Validate format, bound size, and execute no embedded contents. When the release build re-runs tests from the merged commit, test results used for the release gate must bind to that exact commit and release artifact.

## 11. Common Failure Scenarios and Remediation

### Downloading Artifacts by Generic Name

A workflow downloads an artifact with a fixed name from the most recent run. A run on an unprotected branch produced an artifact with the same name ahead of the release run. The consumer receives the wrong artifact even though the name matches.

**Remediation:** bind artifacts to the authorized run ID, repository, workflow, producer, and commit; verify digest and provenance. Never select artifacts solely by name or recency.

### Pull Request Cache Restored by Release Job

A pull request job writes content into a shared cache key. The release job restores the cache and unwittingly uses modified files during the build.

**Remediation:** partition caches by trust domain, prevent untrusted jobs from writing release-used caches, and verify dependencies or build inputs after restoration. If cache integrity cannot be proven, rebuild data.

### Output Containing Shell Control Characters

A package name or path is extracted from a commit message or manifest and concatenated into a shell command. Special characters alter the executed command.

**Remediation:** pass data parameters, validate types and allowlists, and avoid `eval` or direct code interpolation. For structured data, parse against a schema and reject invalid inputs.

### Scan Report Unbound to Deployed Artifact

A scan job reports success for one file, while the deploy job downloads a different artifact with the same name or one rebuilt later.

**Remediation:** bind scan reports to artifact digest, commit, and run; gates accept only results matching the digest to be deployed. Whenever the artifact changes, re-scan and re-verify.

### Consumer Trusting Self-Asserted Producer Metadata

An artifact contains a manifest file stating `trusted=true`, workflow name, or commit SHA. The consumer relies on those fields to grant permissions.

**Remediation:** treat in-artifact metadata strictly as descriptive data. Obtain identity, event, and commit from verifiable sources; cross-check the manifest against provenance and actual content. Never allow self-asserted data to elevate trust.

## 12. Responding When Verification Fails

When a digest mismatches, a signature is invalid, provenance fails to match, a schema errors, or a producer origin is unauthorized, the consumer must stop at that boundary. Do not advance the artifact to the release registry or deployment environment. Record run, producer, artifact ID, expected and actual digests, failed verification step, and applied policy.

Depending on the incident, the operations team may:

- Quarantine the artifact and prevent other jobs from consuming it.
- Invalidate related caches or intermediate data.
- Revoke credentials if the producer job is suspected of having accessed secrets.
- Inspect runner logs, workflow history, permissions, and sibling artifacts from the same origin.
- Identify which releases or environments already consumed related data.
- Rebuild the artifact from a verified commit and builder after addressing the root cause.

Do not simply rerun the consumer job without investigating the producer if the fault may lie in the data origin. Rerunning with the same untrusted input can reproduce the failure or continue using poisoned data. Any emergency bypass required to proceed must have an authorized owner, justification, scope, compensating controls, and retained evidence.

## 13. Audit Evidence for Every Transfer

To investigate incidents and prove controls are operating, retain the link between producer, data, and consumer. An intake record may include:

| Information group | Fields to record |
|---|---|
| Producer | Repository, workflow revision, job, run ID, attempt, event, and commit |
| Data | Artifact ID, name, type, size, digest, and creation timestamp |
| Evidence | Signer, attestation/provenance, verification result, and policy version |
| Consumer | Repository, workflow, job, run ID, and execution identity |
| Decision | Accept/reject, reason, applied gates, and exceptions if any |
| Subsequent action | Artifact digest used, target registry or environment, deployment outcome |

Logs should not contain secrets or unnecessary personal data. Protect logs from alteration by producer and consumer identities; restrict read access on a need-to-know basis and retain per policy. As an artifact traverses multiple jobs, every intake step should leave a trace so the full transfer chain from source to release can be reconstructed.

## 14. Review Checklist When Designing Job Boundaries

Before allowing a consumer to use data from a producer, verify:

- [ ] Is the producer's trust level classified by event, code source, and control permissions?
- [ ] Does the consumer verify the exact repository, workflow, job, run ID, attempt, and commit?
- [ ] Are artifacts stored with stable identifiers, restricted write permissions, and overwrite protections?
- [ ] Are digests recomputed and compared against verifiable metadata or evidence?
- [ ] Are signatures and provenance verified against authorized identities and policies?
- [ ] Are manifests, reports, and job outputs validated for schema, type, size, and values?
- [ ] Is untrusted data prevented from being executed or used to grant privileges or select target environments?
- [ ] Are caches partitioned by trust domain so untrusted jobs cannot poison release jobs?
- [ ] Are secrets and credentials excluded from artifacts, caches, and outputs?
- [ ] Does the consumer hold only required permissions and record intake decisions?
- [ ] When verification fails or returns no result, does the pipeline halt per policy and retain evidence?

## 15. Application Principles

Every transfer of artifacts or information between jobs is a re-evaluation of the trust boundary. Verify the exact producer origin and run, check integrity alongside provenance evidence, validate data structure, and constrain how the consumer uses the input. Above all, never allow data from a job handling untrusted inputs to drive shells, grant secrets, choose release artifacts, or trigger privileged deployments.

A secure pipeline maintains an unbroken chain of evidence from commit to artifact and from artifact to target environment. Whenever a consumer holds higher privileges than the producer's trust level, verification and usage constraints must occur before the consumer performs any privileged operation.
