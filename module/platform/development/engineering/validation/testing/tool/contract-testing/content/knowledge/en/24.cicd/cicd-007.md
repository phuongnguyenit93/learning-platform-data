# Attaching Source Commits and Build URLs to Verification Evidence

A Pact provider verification result is only useful when the team knows **which source code was tested, which artifact was built from that source code, and which build published the result**. A "verification passed" log line cannot answer those questions if it is disconnected from the commit, provider version, specific Pact, and artifact about to be deployed.

In CI/CD, contract testing evidence must form a clear traceability chain:

**source commit → build run → immutable artifact → provider verification → verification result on Pact Broker → deployment decision.**

If this chain breaks, teams might test one commit yet deploy a different artifact, treat an old PASS result as proof for a new build, or lose the trail when investigating production incidents.

This lesson belongs to the **CI/CD** chapter in the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. It focuses on attaching source revisions and build URLs to verification evidence, managing provider/consumer versions, identifying artifacts by digest, storing provenance, and using that metadata during reviews, rollbacks, and deployment gates.

## 1. What must verification evidence answer?

Suppose provider `inventory-service` just successfully verified consumer `order-service`'s Pact. A reviewer needs to answer:

- Which provider source code produced the tested implementation?
- Which repository and branch does that commit belong to?
- Which build run compiled and packaged the source code?
- Which output artifact (JAR or container image) was produced?
- Which digest/checksum uniquely identifies the exact artifact content?
- Which Pact, consumer version, and interactions were verified?
- Under which provider version was the verification result published to the Broker?
- Does the build URL open the exact run that produced the artifact and reports?
- Is the artifact being prepared for deployment the exact artifact that was verified?

A strong evidence record is more than a single URL. It must connect **source identity**, **build identity**, **artifact identity**, and **verification identity**.

| Component | Example | Role |
|---|---|---|
| Source repository | `https://git.example.com/platform/inventory-service` | Identifies the repository |
| Source commit | `8f3a1c...` | Identifies the source code snapshot |
| Source branch | `main` or `feature/stock-v2` | Indicates the development line |
| Build run | Specific pipeline/job URL | Traces compiler, dependencies, and logs |
| Artifact coordinate | `registry.example.com/inventory-service:build-842` | Locates the built artifact |
| Artifact digest | `sha256:4c91...` | Immutable content identifier |
| Pact provider version | `8f3a1c...` or conventional version | Links verification to provider code |
| Verification result | PASS/FAIL for Pact and provider version | Contract evidence |
| Deployment record | Deployed environment and version | Links evidence to environments |

Branch names or tags help readers orient themselves, yet **never replace a commit SHA**. `main` constantly moves; tags can be moved if a repository permits rewriting tags. Commit SHAs and artifact digests are far better suited to identifying content.

## 2. Distinguishing source commit, build run, and artifact version

Three concepts are frequently conflated:

**Source commit** is a repository snapshot at a revision. It tells you which source code and version-control configuration were checked out.

**Build run** is a single CI execution. Two build runs can use the exact same commit yet differ in runner, environment, dependency cache, build parameters, or retry attempt.

**Artifact** is the concrete output of a build: a JAR, WAR, container image, library, or package. Artifacts can be stored in registries/repositories with distinct coordinates and digests.

Example:

| Attribute | Build A | Build B |
|---|---|---|
| Commit | `8f3a1c` | `8f3a1c` |
| Build run | `run-842` | `run-857` |
| Build attempt | `1` | `2` |
| JAR URL | `.../inventory-842.jar` | `.../inventory-857.jar` |
| SHA-256 | `4c91...` | `a71e...` |
| Verification result | PASS | Not yet run |

The same commit does not guarantee two artifacts are byte-for-byte identical. Unlocked dependencies, generated timestamps, build parameters, or differing toolchains can alter output. When artifacts have different digests, Build A's verification result must not be treated automatically as evidence for Build B.

### Naming conventions must be consistent

- Use the full commit SHA or a unique provider version containing the SHA.
- Store the build run ID and attempt to trace the execution.
- Store the artifact URI and digest.
- Use the exact same provider version across provider verification and `can-i-deploy`.
- If an artifact is rebuilt with different contents, assign a new build/artifact identity and re-verify per policy.

An example convention:

```text
provider participant : inventory-service
provider version     : 8f3a1c9d4b...
source commit        : 8f3a1c9d4b...
build run            : run-842 / attempt-1
artifact             : registry.example.com/inventory-service:run-842
artifact digest      : sha256:4c91...
target environment   : staging
```

If your organization includes both commit and build number in the provider version, ensure that string is stable, unique, and used consistently everywhere.

## 3. Why avoid standalone `latest`, branch names, or build numbers?

Certain identifiers are convenient for humans yet inadequate as evidence:

| Identifier | Problem |
|---|---|
| `latest` | Points to different artifacts over time |
| `main` | Branch name moves on every commit |
| `release` | May be an updated tag or channel |
| `build-842` | Does not identify the source commit without metadata |
| `1.4.0-SNAPSHOT` | Can be overwritten by multiple builds |
| Local output directory path | Unusable once the runner terminates |
| Generic JAR name `app.jar` | Cannot tell which build produced the file |
| Mutable container tag | Tag can point to a different digest after the next push |

For example, a deployment pipeline uses image `inventory-service:latest`. Provider verification passed for image digest A, yet the `latest` tag has since been updated to digest B. Deploying by tag leaves the team unable to prove the deployed artifact is the verified one.

Deploy by digest or an immutable registry-protected tag, for example:

```text
registry.example.com/inventory-service@sha256:4c91...
```

Tags can improve readability, while digests uniquely identify image contents.

## 4. Traceability chain from commit to deployment

A CI/CD flow can be organized as follows:

```mermaid
flowchart TD
    A[Git commit] --> B[CI checkout exact revision]
    B --> C[Build and package]
    C --> D[Publish immutable artifact]
    D --> E[Record artifact digest and build URL]
    E --> F[Run Pact provider verification]
    F --> G[Publish verification result]
    G --> H[Pact Broker compatibility evidence]
    H --> I[can-i-deploy]
    I --> J[Deploy same artifact digest]
    J --> K[Record deployment]
```

Each arrow needs a verifiable link or metadata:

1. CI records the exact commit SHA checked out.
2. The build run stores its URL, job ID, attempt, and toolchain.
3. The artifact is published to a registry/repository with an immutable coordinate.
4. The digest is computed or retrieved from the registry after publishing.
5. Provider verification runs on the exact identified artifact/build.
6. The verification result is attached to the corresponding provider version and Pact.
7. The Pact Broker retains evidence for the Matrix and `can-i-deploy`.
8. Deployment pulls the exact verified digest.
9. After successful deployment, the Broker records the participant version in that environment.

If provider verification runs purely against compiled classpath outputs from a build directory while deployment pulls a container image packaged by a separate pipeline, extra proof is required that the image was built from the identical source/build inputs. A stronger approach is verifying the published artifact itself, or building once and reusing that artifact across verification and deployment.

## 5. Linking source commits to provider versions in Pact

The Pact Broker stores participant versions and verification results. The provider version is the primary key identifying which provider implementation was verified.

In Java/Spring using Pact JVM, provider verification typically requires configuring:

- Provider name matching the published participant.
- Immutable provider version.
- Branch metadata if Broker branch-aware workflows are desired.
- Broker URL and credentials.
- Enabling verification result publication when the pipeline is permitted to record results.

Example system configuration in CI:

```properties
pact.verifier.publishResults=true
pact.provider.version=8f3a1c9d4b2e7a6f...
pact.provider.branch=main
```

Specific properties and how they pass into Gradle/Maven depend on the Pact JVM version. The provider version in this example is an illustrative commit SHA; never hardcode a static value in the repository across builds.

A JUnit 5 example:

```java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

The test class declares the provider participant and HTTP target. Source commit/provider version must enter the test process from CI environment variables or system properties; never hardcode a commit in annotations.

### What should the provider version represent?

In straightforward workflows, the commit SHA is the provider version. This fits when one commit represents a clear source state and build artifacts trace cleanly back to it.

If the same commit can yield multiple distinct artifacts due to non-reproducible builds, use a separate version/build ID convention or prevent reusing the same provider version for artifacts with different digests. Either way, never let one provider version represent two non-equivalent implementations.

## 6. Attaching branch metadata without confusing branch with source

Branch metadata helps the Pact Broker and selectors understand which development stream a version belongs to. Example:

```text
participant       = inventory-service
provider version  = 8f3a1c9d4b...
provider branch   = feature/stock-v2
source commit     = 8f3a1c9d4b...
```

Branches can guide Pact selection via `matchingBranch` or `main`. Yet if a branch is renamed, deleted, or advances to new commits, older versions must retain their links to their original source commits.

Therefore:

- Pass branch names from CI checkout metadata, never inferring them by defaulting to a fixed branch.
- Tie versions to actual commits, not merely branches.
- Never attach an old provider version to the current branch if built from another commit.
- For pull requests, record the source branch and built commit clearly; some CI systems build a synthetic merge ref instead of the head commit, so store both when they differ.
- For monorepos, store the repository commit alongside the component path to show which source subtree produced the artifact.

One monorepo commit can modify multiple services. Each participant's provider version still needs its own identification per organizational policy, while provenance tracks both the shared commit and component path.

## 7. Where should the build URL point?

A build URL can point to several kinds of addresses. Distinguish them:

| Link | Content | Sufficient as evidence? |
|---|---|---|
| Repository commit URL | Diff or source tree at commit | Not yet; lacks build logs and artifacts |
| CI workflow run URL | Overall pipeline outcome | Good for tracing the build |
| CI job URL | Logs of the specific build/verify job | Good for investigating individual steps |
| Artifact URL | Download JAR/package/container metadata | Needs digest and access permissions |
| Test report URL | Test/interaction mismatch details | Test outcome evidence |
| Pact Broker verification URL | Verification result and linked Pact | Contract evidence |
| Local path on runner | Temporary file on build machine | Ephemeral once the runner finishes |

A build URL should link to a specific run, not a generic pipeline overview page or a branch page that always shows the latest build.

If CI provides separate URLs for the workflow run and individual job, save both: the workflow run URL to view the full chain, and the job URL to jump straight to build or provider verification logs.

### Requirements for URLs

- Tied to a specific run ID and attempt.
- Does not shift to another run when the branch moves forward.
- Accessible to authorized reviewers.
- Retained in line with artifact/verification retention policies.
- Contains no tokens or secrets in query strings.
- Points to reports or artifacts for the exact provider version.

Even if CI requires login, the URL retains traceability value; pipelines should ensure reviewers and operations teams have appropriate access when needed.

## 8. Linking build URLs to verification results on the Pact Broker

The Pact Broker can display metadata associated with provider versions and verification results. Some clients/CLIs let you attach a build URL when publishing verification results; exact support and configuration depend on tool versions.

With Pact JVM, teams usually configure result publishing and provider version in the verifier. If your integration version does not expose a build URL field as needed, you can use the Pact Broker CLI's verification result publishing command or store a provenance manifest linking directly to the verification record.

Principles:

1. The build URL must point to the build that produced the provider artifact under verification.
2. Verification results must be published under the exact provider version.
3. The build URL must target the exact run/attempt, not the branch's most recent run.
4. If verification runs in a separate job, record both the verification job URL and the source artifact build URL.
5. Never construct URLs manually by concatenating branch names when CI provides official run IDs.

Illustrative metadata example:

```json
{
  "provider": "inventory-service",
  "providerVersion": "8f3a1c9d4b2e7a6f",
  "providerBranch": "main",
  "source": {
    "repository": "https://git.example.com/platform/inventory-service",
    "commit": "8f3a1c9d4b2e7a6f"
  },
  "build": {
    "runId": "run-842",
    "attempt": 1,
    "url": "https://ci.example.com/runs/842"
  },
  "artifact": {
    "uri": "registry.example.com/inventory-service:run-842",
    "digest": "sha256:4c91..."
  }
}
```

This is an illustrative provenance record structured by the pipeline; it is not a default Pact Broker JSON schema. Only fields supported by the Broker/client are published into verification metadata. Remaining fields can live in an artifact manifest or dedicated provenance store.

## 9. Embedding build metadata inside Java/Spring artifacts

A Spring Boot application can package build info so running instances reveal their source revision and build time. Spring Boot Maven/Gradle plugins support generating build information; Git properties plugins can embed commit metadata as resources.

Illustrative build metadata content:

```properties
build.artifact=inventory-service
build.name=inventory-service
build.version=2.8.0
build.time=2026-12-12T10:00:00Z
git.commit.id=8f3a1c9d4b2e7a6f...
git.branch=main
ci.run.id=run-842
```

In Spring Boot, build info can be exposed via the Actuator `info` endpoint if configured with appropriate access controls. Never expose internal information or sensitive paths on unprotected internet endpoints.

### Where is embedded metadata helpful?

- Investigating a live running instance.
- Confirming which commit built a running container.
- Cross-referencing an artifact with its CI run.
- Identifying an older build after a rollback.
- Comparing instances across staging and production.

However, embedded metadata **does not prove the artifact was not modified after build**. Combine it with artifact/image digests and registry immutability.

## 10. Storing a provenance manifest alongside artifacts

A manifest can be stored next to a JAR or image to tie identifiers together:

```json
{
  "schemaVersion": 1,
  "service": "inventory-service",
  "source": {
    "repository": "https://git.example.com/platform/inventory-service",
    "commit": "8f3a1c9d4b2e7a6f",
    "branch": "main",
    "dirty": false
  },
  "build": {
    "id": "run-842",
    "attempt": 1,
    "url": "https://ci.example.com/runs/842",
    "startedAt": "2026-12-12T09:50:00Z",
    "completedAt": "2026-12-12T10:02:00Z"
  },
  "artifact": {
    "name": "inventory-service.jar",
    "uri": "https://packages.example.com/inventory-service/2.8.0/inventory-service.jar",
    "sha256": "4c91..."
  },
  "verification": {
    "providerVersion": "8f3a1c9d4b2e7a6f",
    "reportUrl": "https://ci.example.com/jobs/provider-verification/842"
  }
}
```

The manifest must be generated from real CI data, not written manually from branch names. Before publishing, the pipeline can assert:

- Commit in manifest matches the checked-out commit.
- Build run ID matches the CI context.
- Artifact URI points to the just-published file.
- SHA-256 is computed over the actual artifact.
- Provider version in manifest matches the version published by the verifier.
- Report URL points to the job that actually executed.

When using JSON manifests, version the schema so downstream tools read reliably. Never place secrets, tokens, private keys, or sensitive environment variables inside manifests.

## 11. Digests and checksums: why are they needed beyond artifact URLs?

An artifact URL specifies where to download a file, yet contents at that URL can be replaced if the repository allows overwrites. A digest identifies the exact content.

For a JAR:

```bash
sha256sum inventory-service.jar
```

For container images, retrieve the digest from the registry after pushing, for example:

```text
registry.example.com/inventory-service@sha256:4c91...
```

Do not merely hash a tag name. Retrieve the manifest/image digest stored in the registry. For multi-architecture images, distinguish the index digest from platform-specific manifest digests per your deployment runtime.

### Comparison rules before deployment

- The digest of the artifact used by provider verification must match the digest of the artifact about to be deployed.
- If verification ran against a JAR while the image was packaged from another JAR, prove the image contains the exact verified JAR.
- If an image is rebuilt after verification, check digests and re-verify if runtime contents differ.
- If the artifact registry returns a digest differing from the local manifest, halt the pipeline and investigate.

Digests do not replace signatures or provenance attestations. They detect content changes; trust mechanisms are still needed to prove who built and published the artifact.

## 12. Verifying the exact artifact instead of only the source checkout

There are two ways to organize this:

### Approach A — Test source/build output before packaging

Provider verification runs inside the same build job on the compiled classpath from the current commit. Afterward, the build packages the artifact.

This is fast and often sufficient for internal CI, yet still requires guaranteeing the deployed artifact comes from the exact tested output without rebuilding under different settings.

### Approach B — Build once, publish artifact, then verify that artifact

1. Build the JAR/container.
2. Publish the artifact with an immutable coordinate/digest.
3. Boot the provider from the published artifact.
4. Run Pact provider verification.
5. Publish verification results.
6. Deploy that exact artifact/digest.

This establishes a clearer evidence chain because testing and deployment use the identical binary. With containers, you can boot the image by digest inside the test environment.

### When should Approach B be chosen?

- Release workflows promote artifacts across environments.
- Builds involve multi-step packaging or image layering.
- There is risk of artifacts being rebuilt with different contents.
- Auditing the exact verified binary is required.
- The identical artifact is promoted across staging and production.

If running verification directly on the final artifact is infeasible, explicitly record the relationship between verified source/build output and packaged artifact, and verify matching digests or contents.

## 13. CI pipeline example: building, verifying, and linking evidence

An illustrative pipeline expressed generally:

```yaml
jobs:
  build:
    steps:
      - checkout:
          revision: exact-commit
      - build:
          command: ./gradlew clean bootJar
      - publish_artifact:
          artifact: build/libs/inventory-service.jar
          immutable: true
      - record_provenance:
          fields:
            - repository
            - commit_sha
            - branch
            - build_run_url
            - artifact_uri
            - artifact_sha256

  provider_verification:
    needs: [build]
    steps:
      - download_exact_artifact:
          from: build.artifact_uri
      - start_provider_from_artifact: true
      - run_pact_provider_verification:
          provider_version: build.commit_sha
          publish_results: true
      - record_verification_report_url: true

  deploy_staging:
    needs: [provider_verification]
    steps:
      - can_i_deploy:
          provider_version: build.commit_sha
          environment: staging
      - deploy:
          artifact_digest: build.artifact_sha256
      - record_deployment:
          environment: staging
```

This is pseudocode illustrating dependencies, not runnable YAML for a specific CI vendor. Every platform has its own syntax, context variables, and artifact APIs.

Invariants to preserve:

- Provider verification depends on the published build artifact.
- Never fetch artifacts again using mutable tags.
- Build URL, artifact URI, and digest flow forward via outputs/manifests.
- Provider version derives from the checked-out source revision.
- Deploy jobs consume the digest that was built and verified.
- If any step lacks identifying outputs, the pipeline fails before deployment.

## 14. Attaching commits and build URLs to consumer Pacts

Consumer source commits must also be preserved. A Pact is generated by specific consumer code; when a mismatch occurs, the provider team needs to know which consumer build produced the expectation.

Consumer CI should:

1. Check out a specific commit.
2. Run consumer contract tests.
3. Generate the Pact.
4. Publish the Pact with an immutable consumer version.
5. Attach branch metadata.
6. Save repository URL, commit SHA, and consumer build URL.
7. Preserve the Pact URL/identity in test reports.

Example:

```text
consumer            = order-service
consumer version    = c71d2e...
consumer branch     = feature/stock-v2
consumer commit     = c71d2e...
consumer build URL  = https://ci.example.com/runs/901
pact content        = pact identity for order-service and inventory-service
```

When the consumer version is a commit SHA, teams investigating a provider verification failure can open the exact consumer commit that produced the expectation—no guessing from the current branch, which may already have newer commits.

### Do not confuse consumer build URLs with provider verification URLs

- Consumer build URL: run that generated the Pact.
- Provider build URL: run that built the provider artifact.
- Provider verification URL: run that compared the Pact against the provider.
- Pact Broker URL: place storing Pacts and verification results.

One workflow may perform multiple roles, yet when jobs are split, record the exact link for each job.

## 15. Creating an evidence summary page for a verification run

A consolidated report can present:

```text
Contract verification evidence
--------------------------------
Provider:             inventory-service
Provider version:     8f3a1c9d4b2e7a6f
Provider branch:      main
Source repository:    git.example.com/platform/inventory-service
Source commit:        8f3a1c9d4b2e7a6f
Provider build:       CI run 842
Provider build URL:   https://ci.example.com/runs/842
Artifact:             inventory-service:run-842
Artifact digest:      sha256:4c91...
Verification job:     CI job 842-provider-pact
Verification report:  https://ci.example.com/jobs/842-provider-pact
Pact Broker:          https://broker.example.com
Consumer:             order-service
Consumer version:     c71d2e...
Result:               PASS
Target environment:   staging
--------------------------------
```

This report can be generated as a CI summary, artifact manifest, or release evidence page. Avoid manual copy-pasting because values easily drift between commits, artifacts, and verification records.

A helpful report lets reviewers click from verification to provider build, from provider build to source commit and artifact, and from Pact to consumer build. If a link does not exist, record "not available" rather than fabricating a guessed URL.

## 16. Keeping build URLs alive after the pipeline finishes

CI logs and artifacts typically have retention policies. A valid URL today may expire in a few weeks if runs or artifacts are purged.

Align retention periods for:

- CI run logs and test reports.
- JAR/container artifacts.
- Provenance manifests.
- Pact Broker versions and verification results.
- Release/deployment records.
- Attestations or signatures.

For production artifacts, registries should generally retain packages longer than short-lived run logs. A build URL might survive while the artifact is purged, or an artifact might remain while run logs expire.

### When artifacts must be retained long-term

- Pin artifacts in the registry per release policy.
- Store digests and provenance manifests durably.
- Archive report URLs or exported reports per retention policy.
- Never overwrite the same artifact coordinate.
- Maintain an archival process for deployed releases.

Never embed tokens or credentials inside URLs to prevent unintended sharing. If URLs require login, grant reviewer access through existing IAM systems.

## 17. Handling pull requests and merge commits

A pull request pipeline may build:

- The feature branch's head commit.
- A synthetic merge commit combining the feature branch with the base branch.
- A CI-generated synthetic merge ref.

These three options are not identical. If CI tests a synthetic merge commit while provider version records only the head SHA, metadata becomes misleading.

Store separately:

```text
source_head_sha       = commit of the proposed branch
base_sha              = commit of the target branch
tested_revision_sha   = revision CI actually checked out/built
merge_ref             = synthetic ref if applicable
provider_version      = version used to publish verification
```

If an artifact is built from a merge commit, provenance must record that merge commit. You can also include head/base SHAs so reviewers know which pull request changes were included.

Upon merging to `main`, CI should produce a fresh build/version for the actual `main` revision. Do not reuse a synthetic merge artifact's verification result as automatic proof for a post-merge release artifact unless the workflow guarantees the exact same binary is promoted.

## 18. Monorepos: shared commit, separate components

In a monorepo, a single commit can touch `inventory-service`, `order-service`, and a shared library. While all provider participants can share the same commit SHA and preserve traceability, record the component path and artifact identity to avoid confusion.

Provenance example:

```json
{
  "repository": "https://git.example.com/platform/services",
  "commit": "8f3a1c9d4b2e7a6f",
  "component": "services/inventory-service",
  "participant": "inventory-service",
  "buildRun": "run-842",
  "artifactDigest": "sha256:4c91..."
}
```

If building a component only when paths change, CI should record why a component was built or skipped. Shared library edits can impact a provider even when service files didn't change; the dependency graph must govern build scope.

Never use just a directory name as the provider version. Component path is a provenance attribute, whereas commit/version and artifact digest identify content.

## 19. Generating build metadata in Gradle or Maven

With Spring Boot, build information can be generated inside the artifact.

### Gradle

A Spring Boot Gradle plugin configuration can enable build info:

```kotlin
springBoot {
    buildInfo()
}
```

If commit SHA is needed, pipelines can pass a property to the build or use a plugin generating Git properties. Avoid reading the current branch via arbitrary Git commands after checking out a synthetic ref without confirming the actual revision.

### Maven

The Spring Boot Maven plugin supports the `build-info` goal:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <executions>
        <execution>
            <goals>
                <goal>build-info</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Default build info typically includes version and build timestamp; commit SHA/branch/run ID must be added via appropriate configuration or resource generation.

These examples are illustrative configuration snippets; match your project's plugin versions and DSL. Never place secrets or sensitive internal URLs into packaged resources.

## 20. Metadata sources must be authoritative

CI platforms expose environment variables for repository, commit, branch, run ID, run attempt, and build URL. Know which values are authoritative.

A pragmatic precedence order:

1. **Actual checked-out revision:** determined from the checkout step or verified CI context.
2. **Repository identity:** canonical repository URL, never a local folder name.
3. **Branch/ref:** taken from event/checkout context, keeping both source branch and tested ref if different.
4. **Run ID and attempt:** supplied by CI.
5. **Run URL/job URL:** supplied by CI or returned by official API.
6. **Artifact digest:** computed from the real file or fetched from the registry post-publish.
7. **Provider/consumer version:** derived per agreed versioning convention.

Never take a commit SHA from a manually edited file or a build URL from an arbitrary variable without confirming it belongs to the current run.

### Pre-publish sanity checks

A job can fail fast if:

- Commit SHA is empty.
- Repository URL does not match an allowed repository.
- Build run ID is missing.
- Artifact is not published yet.
- Digest cannot be computed.
- Provider version differs from the version passed to the verifier.
- Build URL points to another run.
- Downloaded artifact does not match the digest in the manifest.

These checks prevent a verification result that is valid by matchers yet broken in provenance.

## 21. Signatures and supply-chain attestations

A digest proves an artifact has specific contents, yet does not by itself prove who created the artifact or which source the build used. For higher assurance, generate provenance attestations following standards such as in-toto/SLSA or CI/registry attestation mechanisms.

An attestation can bind:

- Source repository and commit.
- Build workflow identity.
- Builder/runner identity.
- Build parameters and dependencies.
- Artifact digest.
- Build timestamp.
- Signature or verifying identity.

At deployment time, systems can verify signatures/attestations before accepting an image. Contract verification evidence then links the provider version to that attested digest.

Do not stuff entire attestations into Pact files. Pacts describe consumer-provider interactions; provenance describes artifact origin. Both kinds of evidence complement one another.

## 22. When provider verification passes yet the artifact mismatches

This scenario must be blocked:

- Pact verification passes for provider version `8f3a1c`.
- The verification report states build `run-842`.
- The deployment manifest points to image digest `sha256:a71e...`.
- The image's build provenance reveals a different commit or build `run-857`.

That PASS result does not prove the new image is compatible. Take these steps:

1. Keep deployment blocked.
2. Identify which artifact was actually verified.
3. Compare source commits, build runs, and digests of both artifacts.
4. If the deployed artifact differs, re-run provider verification against that artifact or prove binary identity via digest.
5. Publish the result with the exact provider version.
6. Re-run `can-i-deploy` for the target provider version and environment.
7. Deploy the exact digest just verified.

Never edit a manifest to force digests to match. Manifests must reflect real artifacts; mismatches indicate a provenance bug requiring investigation.

## 23. Using `can-i-deploy` with traceable provider versions

Once verification results are published, the Pact Broker evaluates compatibility by participant versions and environment.

Example:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version 8f3a1c9d4b2e7a6f \
  --to-environment staging
```

This command asks the Broker whether that specific provider version can deploy to `staging` given relevant verification/deployment records. It does not directly verify artifact digests unless the system adds a policy/provenance layer; pipelines must therefore ensure that version maps to the recorded artifact digest.

After a successful deployment:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version 8f3a1c9d4b2e7a6f \
  --environment staging
```

`record-deployment` records the version in the Broker; it does not deploy artifacts. Record the exact provider version matching the running artifact and only after deployment genuinely succeeds.

### Why are both source commit and digest needed?

- Commit SHA links verification to source code.
- Artifact digest links deployment to a concrete binary.
- Build URL links reviewers to how the binary was built.
- Pact Broker result links the provider version to consumer contracts.
- Environment record links the version to deployment state.

No single field replaces the entire chain.

## 24. Investigating production regressions with source and build URLs

When a deployment causes errors, teams must trace backward from instance to artifact to commit.

Example:

1. Instance reports build version `8f3a1c9d`.
2. Registry gives image digest `sha256:4c91...`.
3. Provenance manifest points to CI run `842`.
4. CI run shows source commit, dependency lock, and build parameters.
5. Run 842's provider verification job shows which Pacts passed/failed.
6. Pact Broker shows relevant consumer versions and verification results.
7. Team opens the commit/diff to locate the API change.
8. If rolling back, select a previously verified artifact digest and retain its provenance.

Without a build URL, investigators have to hunt runs by filtering commits and timestamps. Without a digest, it is uncertain whether the current image matches the old artifact. Without a provider version, Broker results cannot reliably join to the instance.

### What should runtime logs display?

You can expose or log non-sensitive fields:

```text
service=inventory-service
buildVersion=8f3a1c9d4b2e7a6f
buildRun=run-842
artifactDigest=sha256:4c91...
```

There is no need to log full CI URLs on every request; logging a run ID to look up in a provenance store suffices. Avoid leaking internal paths or details that could help attackers map infrastructure.

## 25. Protecting sensitive information in evidence

Build logs, environments, and manifests can inadvertently contain:

- Access tokens.
- Registry passwords.
- Private repository credentials.
- Database URLs containing passwords.
- Signing keys.
- Internal endpoints or account identifiers.

A build URL may be shared more widely than full logs. Therefore:

- Never embed tokens inside URLs.
- Never publish secrets inside Pact metadata or provider state descriptions.
- Never dump all environment variables into manifests.
- Mask credentials in CI logs.
- Restrict access to artifacts/reports from unauthorized users.
- Sign attestations with managed identities/secrets; never commit private keys to repositories.
- Scan for sensitive data before exporting evidence for audits.

Provenance needs enough detail for traceability without exposing secret operational configurations.

## 26. Common errors when attaching source and build metadata to verification

| Symptom | Cause | Fix |
|---|---|---|
| Broker shows PASS yet commit cannot be found | Provider version is `latest` or a build number | Use immutable versions and record source SHA |
| Build URL opens the latest run instead of the artifact run | URL points to a generic branch/pipeline page | Use specific run ID/job ID |
| Artifacts with the same name differ in content | Registry allows overwriting tags/coordinates | Use immutable tags and digests |
| Verification ran on JAR, deployed a different image | Rebuilt or repackaged after tests | Verify final artifact or prove binary identity |
| Consumer Pact cannot trace back to source | Consumer version lacks commit mapping | Publish version and build provenance from consumer CI |
| PR result attached to wrong branch | CI built a merge ref while metadata recorded only head branch | Store head, base, and tested revision separately |
| Monorepo struggles to identify service | Only shared commit stored | Add component path and participant identity |
| Build info in JAR mismatches CI | Resources generated from stale variables | Generate metadata from current run's CI context |
| Pact Broker result lacks build link | Verifier integration didn't publish build URL | Use compatible CLI/API or provenance manifest |
| Build URL expired | Retention shorter than audit window | Archive reports and manifests |
| Digest in manifest differs from registry | Hashed wrong file or published wrong artifact | Halt pipeline, reconcile against actual artifact |
| Same provider version has multiple artifacts | Version insufficiently unique or non-reproducible build | Redefine version policy and re-verify |

## 27. Checklist before publishing verification results

| Question | Acceptance condition |
|---|---|
| Is repository identity clear? | Canonical repository URL present |
| Is source commit the checked-out revision? | SHA confirmed from CI checkout |
| Is branch/ref accurate? | Source branch and tested revision recorded if different |
| Is build run identified? | Specific run ID and attempt |
| Does build URL point to the right run? | Opens the pipeline/job that created the artifact |
| Is artifact URI durable? | Registry/repository retains artifact per policy |
| Was digest computed from the real artifact? | SHA-256/image digest matches registry |
| Is provider version consistent? | Identical version in verifier, Broker, and deployment gate |
| Are Pacts/consumer versions recorded? | Identifies which contracts were verified |
| Does verification report have a URL? | Links to the actual job/report |
| Is build metadata free of secrets? | Contains no tokens or credentials |
| Is the deployed artifact the verified artifact? | Digests match |
| Does `can-i-deploy` query the right environment? | Accurate participant/version/environment |
| Is deployment recorded at the right time? | Only after deployment succeeds |

## 28. Takeaways

Contract testing evidence must tie **source, build, and artifact** to the **provider verification result**. Commit SHA identifies source revision; build URL identifies the execution that produced the artifact; digest identifies artifact contents; provider version links results in the Pact Broker; deployment records indicate which version runs in an environment.

In Java/Spring using Pact, pass provider version and branch metadata from CI context, publish verification results under that version, store build/report URLs where tools support them, and maintain provenance manifests when extra fields are needed. Finally, deploy the exact verified artifact digest and run `can-i-deploy` for the exact provider version/environment.

If a PASS verification cannot be traced back to a specific commit and artifact, the team lacks sufficient proof that the binary about to be released is the binary that was tested.
