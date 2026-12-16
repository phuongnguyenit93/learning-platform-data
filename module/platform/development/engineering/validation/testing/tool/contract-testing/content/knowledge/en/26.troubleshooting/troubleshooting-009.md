# can-i-deploy Has No Result or Uses the Wrong Application Version

## 1. Recognizing the problem

In a Pact workflow, a consumer can generate a Pact file and publish it to Pact Broker, and a provider can run verification. Yet at the release gate step, the `can-i-deploy` command may report insufficient data, fail to find matching verification, or reject the candidate against versions running in the target environment. A harder-to-spot case occurs when the command returns green while the pipeline is checking the wrong version of the application.

For example, provider build `product-provider` version `p-8f31c2a` was verified, yet the pipeline prepares to deploy artifact `p-91a77d0`. If the pipeline passes the old version when querying the Broker, the green result proves only that the old artifact had compatibility evidence. The new artifact remains unverified.

Another scenario: the consumer publishes a Pact with its Git SHA as version, yet provider verification publishes under a Maven version or a different image tag. The Broker sees different versions and cannot correlate evidence the way the team expects.

**`can-i-deploy` is a decision based on Pacts, verification results, and deployment states recorded in the Broker. It neither infers which artifact the pipeline plans to release nor automatically knows which version is running if deployment metadata has not been updated.**

Within module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, this lesson helps diagnose release gate issues: missing Pacts/verifications, wrong participant, wrong version, wrong branch/environment, or deployment records out of sync with reality. The goal is tying deployment decisions to the exact application and exact artifact.

After this lesson, you will be able to:

1. Distinguish Pacticipant, application version, Pact content, and deployment record.
2. Identify why `can-i-deploy` returns Unknown or insufficient verification.
3. Locate errors when provider verification ran yet the Broker did not record it accurately.
4. Select the right version and target environment when querying the Broker.
5. Update deployment records at the right time.
6. Trace versions from commit and image/artifact through to Pact Broker.
7. Design CI/CD so pipelines never reuse old verified versions or mark deployments prematurely.

## 2. What does can-i-deploy actually check?

Pact Broker stores published Pacts, provider verification results, and version/branch/deployment metadata for participating applications. The `can-i-deploy` command asks whether a specific Pacticipant version can be deployed into an environment based on relevant interactions and verification evidence currently held by the Broker.

Example checking a provider candidate:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-91a77d0 \
  --to-environment production
```

The command asks: can version `p-91a77d0` of participant `product-provider` be deployed to environment `production` according to current Broker data?

The answer depends on:

- Consistent Pacticipant names used across Pact publishing, verification publishing, and deployment recording.
- Candidate version matching the exact version of the artifact about to be deployed.
- Which consumer/provider versions are recorded as currently deployed/released in that environment.
- Which Pacts link those versions.
- Whether provider verification exists for the exact Pact content and candidate provider version.
- Whether verification succeeded or failed.
- Which Pact versions selectors/policies pick.

`can-i-deploy` does not run tests directly, inspect running clusters to verify live images, or verify checksums of deployable files. It evaluates metadata and verification evidence stored inside the Broker.

### Distinguishing concepts

| Concept | Example | Role |
|---|---|---|
| Pacticipant | `product-provider` | Application/service name in the Broker |
| Pacticipant version | `p-91a77d0` | Identifier for a specific build/version |
| Pact content | Consumer/provider interactions in Pact file | Published request/response commitment |
| Verification result | Provider version verified a Pact | Evidence provider meets Pact content |
| Branch | `main`, `release/2.x` | Source code branch tied to version |
| Environment | `production`, `staging` | Where an application is recorded as deployed |
| Deployment record | `product-provider` version `p-91a77d0` in `production` | Actual version state recorded in Broker |

A branch is not a version. An environment is not a branch. A Pact file is not an application artifact. Mixing up these identifiers is a common cause of `can-i-deploy` querying the wrong data.

## 3. Version must identify the exact artifact about to deploy

This is the single most important rule:

**The version used when publishing verification and querying `can-i-deploy` must identify the exact build/artifact the pipeline is about to deploy.**

Example provider pipeline:

```text
Git commit:       91a77d0...
Application:      product-provider
Pacticipant ver:  p-91a77d0
Container image:  registry.example/product-provider:p-91a77d0
Artifact digest:  sha256:...
```

All steps must reference `p-91a77d0`:

1. Build the application from that commit.
2. Run provider verification against that exact build.
3. Publish verification results with provider version `p-91a77d0`.
4. Call `can-i-deploy` for participant `product-provider` and version `p-91a77d0`.
5. Deploy the exact image/artifact built from that commit.
6. After deployment succeeds, record version `p-91a77d0` in the environment.

If step 2 verifies `p-8f31c2a` yet step 4 asks for `p-91a77d0`, the Broker should not treat both versions as the same application build. Even if source code changed by one small commit, evidence does not automatically transfer across versions.

### Do not use versions whose contents can change

Avoid using non-immutable labels as unique versions:

- `latest`
- `dev`
- `snapshot` if artifacts are overwritten
- Branch names like `main` as application versions
- Container tags that can be re-pushed with a different digest

Branches/tags can be stored as metadata for selecting Pact versions, yet application versions need immutable build identifiers—such as commit SHAs, unique build numbers, or non-reused artifact versions.

### Git SHA vs. semantic version?

| Strategy | Advantage | Caveat |
|---|---|---|
| Full Git SHA | Links straight to source commit, low collision risk | Keep identical convention across all pipelines |
| Unique build ID | Easy to tie to CI runs and artifacts | Must trace back to commit |
| Immutable semantic version | Readable and release-friendly | Never reuse versions; build metadata must be clear |
| Image tag plus digest | Tied to container image | Tags can be mutable; digest identifies image contents |

You can use commit SHAs as Pacticipant versions and tag images with the same SHA. Also retain artifact digests to confirm pipelines deploy the exact bytes tested.

## 4. Why does the Broker lack a verification result?

A published Pact does not imply the provider verified it. A consumer pipeline may have generated and published the Pact cleanly while provider verification never ran or ran without publishing results.

Common causes:

1. Provider verification task was skipped in CI.
2. Tests ran locally without publishing verification results.
3. Provider tests failed before reaching the publish step.
4. Provider verification published to the wrong Pact Broker URL or with wrong credentials.
5. Verification was published under the wrong provider name.
6. Provider version in metadata differs from the version queried by `can-i-deploy`.
7. Consumer published a new Pact after the prior provider verification; Pact content changed so re-verification is required.
8. Pipeline verified a different branch/consumer version than the one selected for the target environment.
9. Pact was published yet provider selectors skipped that version.

### Step-by-step verification

**Step 1 — Confirm Pact was published.** Look up the consumer participant and consumer version; verify Pact Broker shows the expected Pact content/version.

**Step 2 — Confirm provider verification ran.** Inspect provider build test reports and result-publication logs. A green CI test that never sends results to the Broker creates no verification evidence there.

**Step 3 — Confirm verification targeted the right Pact.** Provider verification must fetch or receive the exact published Pact content. When the consumer publishes a new Pact, old verifications do not automatically cover new content.

**Step 4 — Confirm provider participant and version.** The provider name and version published with verification must match the application identity used by the pipeline in the release gate.

**Step 5 — Confirm target environment and consumer versions.** A Pact might already be verified for a new consumer version while the target environment still runs an older consumer version.

### Never confuse missing evidence with failed evidence

| Observed state | Meaning | How to handle |
|---|---|---|
| Verification does not exist | Broker lacks evidence for the Pact/provider pair | Run provider verification and publish |
| Verification pending/incomplete | Verification process has no final outcome yet | Inspect running pipeline/job and publish status |
| Verification succeeded | Provider version satisfies verified Pact content | Proceed to verify version/environment |
| Verification failed | Evidence shows provider fails Pact | Investigate mismatch, fix provider or negotiate contract |
| Verification exists under different version | Evidence belongs to another build | Verify the exact candidate version |
| Pact content changed | Prior result may not apply to new Pact | Re-verify new content |

When `can-i-deploy` cannot establish compatibility due to missing verification, never interpret that as "no breaking changes." It means insufficient evidence; the release gate should hold the candidate until results arrive.

## 5. Inconsistent Pacticipant names

Pact Broker identifies applications by participant name. If the consumer publishes a Pact under `checkout-service` while provider tests or pipelines use `checkout`, the Broker may treat them as two separate participants.

Common mismatches:

- `product-provider` vs. `productProvider`.
- `checkout-service` vs. `checkout_service`.
- Kubernetes service name differing from Pacticipant name.
- Gradle/Maven module name accidentally used as participant name.
- Provider verification declaring a different provider name than used in the Pact.

### Naming rules

Establish one stable naming convention per application and use it consistently across:

- Pact consumer/provider declarations.
- Pact publish configuration.
- Provider verification.
- `can-i-deploy`.
- `record-deployment`.
- Branch/version metadata and release reports.

Never derive participant names ad-hoc from artifact names inside individual pipelines. Store official names in project configuration or centrally managed pipeline variables.

Example:

```text
PACT_CONSUMER_NAME=checkout-service
PACT_PROVIDER_NAME=product-provider
PACT_PROVIDER_VERSION=91a77d0
PACT_ENVIRONMENT=production
```

Replace example values with your project's real identifiers. What matters is using identical values everywhere rather than rewriting names by varying conventions.

## 6. Checking wrong versions at each publish step

A Pact workflow has at least two version streams:

- Consumer publishes Pacts with the consumer application version.
- Provider verification publishes results with the provider application version.

Example:

| Component | Participant | Version |
|---|---|---|
| Consumer build | `checkout-service` | `c-2a6e190` |
| Provider build | `product-provider` | `p-91a77d0` |
| Pact content | `checkout-service` → `product-provider` | Attached to consumer version `c-2a6e190` |
| Verification | `product-provider` verifies that Pact | Attached to provider version `p-91a77d0` |

If provider tests run on image `p-91a77d0` yet publish verification under `p-8f31c2a`, the Broker stores evidence under the wrong version. `can-i-deploy` querying `p-91a77d0` will still report missing verification.

### Consumer version must also match

If the consumer pipeline builds version `c-2a6e190` yet publishes its Pact under `c-main`, the Broker may pick a different Pact version than the consumer artifact being deployed. When recording consumer deployment, record the exact version under which the Pact was published.

Never share a single `APP_VERSION` variable for both consumer and provider in a monorepo if the two applications build independently. Each Pacticipant needs its own version even when built from the same commit.

### Pact content changes while consumer version stays the same

A consumer version should represent one immutable build/Pact content. If a pipeline publishes a new Pact under a previously used version, tracing and verification selection become ambiguous or rejected by the Broker depending on policy. Always generate a new version when consumer build contents change, or ensure published versions are never reused.

## 7. Using can-i-deploy properly for the right environment

Example checking a provider candidate:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-91a77d0 \
  --to-environment production
```

Example checking a consumer candidate:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version c-2a6e190 \
  --to-environment production
```

These two commands query different participants. A provider candidate must be compatible with relevant consumer versions in the environment; a consumer candidate must be compatible with relevant provider versions in the environment.

### Environments must be configured and updated

The Broker needs to know which versions are deployed in an environment. If the team uses environment-aware deployment records:

```bash
pact-broker record-deployment \
  --pacticipant product-provider \
  --version p-8f31c2a \
  --environment production
```

This records the older provider version currently running in production. Record deployments only after deployment succeeds; never record a candidate before rollout completes.

If an environment has no deployment records or stale records, `can-i-deploy` can evaluate the wrong set of active consumer/provider versions. When that happens:

1. Verify the exact environment name.
2. Verify the participants and versions actually running right now.
3. Inspect deployment records in the Broker.
4. Correct metadata via record/undeploy procedures matching live state.
5. Re-run `can-i-deploy` for the exact candidate.

### Never confuse branch with environment

`main` is a branch; `production` is an environment. Branch selectors pick Pact versions by development branch. Environment records tell the Broker which apps run where. Passing a branch name as an environment or an environment name as a version causes selections that do not reflect real deployments.

## 8. Branch selectors and latest versions can select the wrong Pact

Pact Broker can use branch metadata and selectors to decide which Pact versions require verification. If branches are published inconsistently, the Broker may fail to select the consumer version the team thinks is being checked.

Example:

```text
checkout-service
  branch: main
  version: c-2a6e190

product-provider
  branch: main
  version: p-91a77d0
```

Items to verify:

- Does consumer Pact publishing include the right branch metadata?
- Does provider verification attach the corresponding provider version and branch?
- Do selectors pick latest from main, deployed/released versions, or all supported versions?
- Does the target environment have complete deployment records?
- Was a newer Pact published on another branch that remains unverified?

Never use `latest` as an application version. A selector like "latest from branch" is a rule for choosing Pact versions; it does not replace immutable build identifiers during deployment.

### Deployed/released selectors and environments

For release gates, the goal is normally checking the candidate against relevant deployed/released versions rather than only the latest Pact on one branch. Selector configuration depends on how the team manages branches, releases, and Broker versions. Document the policy explicitly and inspect the actual list of selected versions in command output.

If an older consumer still runs in production yet its deployment record was deleted or overwritten by mistake, a candidate provider might be checked against an incomplete Pact set. That is why deployment recording is critical operational data, not an optional post-deploy formality.

## 9. Diagnostic workflow when can-i-deploy returns Unknown or NO

Read the `can-i-deploy` output before rerunning the command. Distinguish:

- Missing Pact or participant not found.
- Missing provider verification for the required Pact.
- Verification pending.
- Verification failed.
- Candidate version differs from verified version.
- Consumer/provider deployment metadata does not reflect the environment.
- Selectors pick a different Pact version than expected.

A practical investigation sequence:

### Step 1 — Record the exact query

Collect:

- Queried participant.
- Candidate version.
- Target environment.
- Branch/tag metadata if any.
- Broker URL and query timestamp.
- Full `can-i-deploy` output.

Do not capture only the YES/NO line; the matrix explanation usually pinpoints which Pacticipant/version is missing or incompatible.

### Step 2 — Confirm the candidate artifact

Match the version in the command against:

- Build Git commit.
- Image tag and image digest.
- Maven/Gradle artifact version.
- Build ID and test report.

If they differ, halt the release and establish the right version first.

### Step 3 — Confirm Pact publication

Verify consumer participant/version and Pact content. If the consumer built a new version yet the Pact still carries an old version, the pipeline may be publishing the wrong variable.

### Step 4 — Confirm provider verification

Locate the provider verification result for the exact consumer Pact content and provider candidate version. Verify the provider build published results to the right Broker.

### Step 5 — Confirm the environment matrix

Inspect consumer/provider deployment records in the target environment. Cross-check against the real deployment platform, not just branch names.

### Step 6 — Re-run the release gate

Once data/verifications are corrected, invoke `can-i-deploy` again with the exact same candidate artifact version and environment. Never mint a fake version just to turn the command green.

## 10. Example bug: provider verifies one version, deploys another

Suppose CI defines variables:

```text
BUILD_COMMIT=91a77d0
TESTED_PROVIDER_VERSION=91a77d0
IMAGE_TAG=91a77d0
PACT_PROVIDER_VERSION=8f31c2a
```

Provider tests actually ran on commit `91a77d0` yet the publish verification step used `PACT_PROVIDER_VERSION=8f31c2a`. Later the release gate queries:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version 91a77d0 \
  --to-environment production
```

The Broker finds no verification for version `91a77d0` because results were attached to `8f31c2a`.

### How to fix

Use a single variable for the build's provider version:

```text
PACT_PROVIDER_VERSION=GIT_COMMIT_SHA
IMAGE_TAG=GIT_COMMIT_SHA
```

In a real pipeline, assign the explicitly resolved commit SHA value rather than placing a variable-name string inside another variable. Then:

1. Re-run provider verification against the artifact built from `91a77d0`.
2. Publish results with provider version `91a77d0`.
3. Confirm the Broker shows the new verification.
4. Run `can-i-deploy` with version `91a77d0`.
5. Deploy the matching image digest.
6. Record deployment after rollout succeeds.

Never edit metadata on old verification results to pretend they belong to a new build. Evidence must bind to the artifact that actually ran the tests.

## 11. Example bug: new consumer Pact yet old provider verification

Consumer version `c-204` publishes Pact `P1`. Provider version `p-100` verifies `P1` successfully. Later the consumer modifies an interaction and publishes Pact `P2` under version `c-219`. Provider verification of `P1` does not prove `P2` is compatible.

Matrix:

| Consumer Pact | Provider version | Verification |
|---|---|---|
| `c-204` / `P1` | `p-100` | PASS |
| `c-219` / `P2` | `p-100` | Missing |

If consumer candidate `c-219` needs to deploy, the Broker must hold evidence that the running provider version is compatible with `P2`. If a provider candidate needs to deploy, the provider candidate must verify Pacts of all relevant consumer versions.

### How to handle

1. Confirm the new Pact content `P2` was published under the right consumer version.
2. Run provider verification on the appropriate provider build against `P2`.
3. Publish results to the Broker under the actual provider version.
4. Confirm the matrix contains verification for `P2`.
5. Re-run `can-i-deploy` for the candidate and environment.

Do not rely on `P1` and `P2` differing by only one small field. Pact Broker evaluates evidence by Pact content/version; teams must verify the new content.

## 12. Deployment records: recording at the right moment

A release flow has three moments:

1. **Before deploy:** query `can-i-deploy` for the candidate version and environment.
2. **Deploy:** roll out the verified artifact.
3. **After deploy succeeds:** record the deployment in the Broker.

Example:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-91a77d0 \
  --to-environment production

# Deploy the exact artifact that was verified.

pact-broker record-deployment \
  --pacticipant product-provider \
  --version p-91a77d0 \
  --environment production
```

This illustrates the sequence; actual deploy commands depend on the platform. Run `record-deployment` only after rollout succeeds per organizational deployment definitions. If rollout fails or rolls back, deployment records must reflect the final live version.

### Why recording too early is dangerous

If you record a candidate before deploying, the Broker assumes the candidate is already running in that environment. Subsequent `can-i-deploy` checks may evaluate consumer/provider compatibility against a state that never happened, leading to bad decisions.

### Rollback

If deploying `p-91a77d0` fails and rolls back to `p-8f31c2a`, deployment metadata must reflect the version actually running. Never leave the candidate recorded merely because the pipeline passed `can-i-deploy`. Record rollback/undeployment per your Broker and platform workflow.

## 13. Checking Broker configuration and credential errors

Missing results are sometimes not version bugs at all:

- Pipeline points to a Broker URL for a different environment.
- Consumer publishes to staging Broker while provider verification publishes to production Broker.
- API token lacks permission to read Pacts or publish verifications.
- Network/auth failure causes result publishing to be skipped.
- Job uses expired credentials or a secret with wrong scope.

Check:

1. Broker URL is identical across Pact publishing, provider verification, and `can-i-deploy`.
2. Credentials hold matching permissions: publish Pact, publish verification, read matrix, and record deployment.
3. Logs expose no tokens/passwords.
4. Publish failures must fail pipelines; never swallow exceptions and proceed to `can-i-deploy` as if evidence existed.
5. Environment names are created/registered per the Broker's convention.

If `can-i-deploy` cannot reach the Broker, that is an access/infrastructure failure, not a compatibility verdict. Never interpret network failures as YES.

## 14. Designing unified version variables in CI/CD

A pipeline should compute one canonical version source per participant. Example GitHub Actions structure:

```yaml
env:
  PROVIDER_NAME: product-provider
  PROVIDER_VERSION: GIT_COMMIT_SHA
  TARGET_ENVIRONMENT: production
```

This is an illustrative layout; in actual workflows, `PROVIDER_VERSION` must receive the resolved commit SHA from the build job. Do not let separate jobs compute versions using different rules.

Rules:

- Compute version once from commit/build metadata.
- Pass that exact value to provider verification, `can-i-deploy`, image tags, and deployment records.
- Consumers have independent versions; never share the provider's version variable.
- Record image digests/artifact checksums to prove the exact artifact.
- Never reuse a published version for different contents.
- Attach branch metadata separately from application version.

### Version mapping table

| Pipeline field | Pact Broker field/usage | Example |
|---|---|---|
| `PROVIDER_NAME` | Pacticipant name | `product-provider` |
| `PROVIDER_VERSION` | Provider application version | `91a77d0` |
| `CONSUMER_NAME` | Consumer Pacticipant | `checkout-service` |
| `CONSUMER_VERSION` | Consumer application version | `c-2a6e190` |
| `GIT_BRANCH` | Branch metadata | `main` |
| `TARGET_ENVIRONMENT` | Deployment environment | `production` |
| `IMAGE_DIGEST` | Artifact identity outside Broker | `sha256:...` |

Broker versions do not replace artifact digests. The two complement each other: versions link Pacts/verifications/deployments, while digests identify image bytes.

## 15. Checklist before trusting a can-i-deploy result

Before releasing:

- [ ] Pacticipant names match across publish, verify, `can-i-deploy`, and deployment records.
- [ ] Consumer and provider have independent, immutable versions.
- [ ] Candidate version matches the artifact about to deploy.
- [ ] Pacts are published under the right consumer version.
- [ ] Provider verification runs against the candidate provider build.
- [ ] Verification publishes to the right Broker attached to the right provider version.
- [ ] Verified Pact content matches the selected Pact content.
- [ ] Branch metadata/selectors cover the Pact versions requiring support.
- [ ] Target environment exists and holds accurate deployment records.
- [ ] `can-i-deploy` is invoked for the exact participant, version, and environment.
- [ ] Unknown/missing results are never treated as PASS.
- [ ] The exact verified artifact/digest is what gets deployed.
- [ ] `record-deployment` runs only after rollout succeeds.
- [ ] Rollbacks update deployment state to the actual live version.

## 16. Diagnostic hands-on exercise

Simulate a pipeline with:

```text
Consumer: checkout-service
Consumer version: c-219
Provider: product-provider
Provider version: p-91a77d0
Target environment: production
```

Create these scenarios:

1. Consumer publishes Pact `P2` yet provider has verified only `P1`.
2. Provider verifies the right build yet publishes results under version `p-8f31c2a`.
3. `can-i-deploy` queries `p-91a77d0`.
4. Broker URL in provider verification differs from Broker URL in the release job.
5. Production deployment record still points to old provider version even after the new artifact rolled out.
6. Candidate uses a new image tag yet the underlying digest is an old image.
7. Selector picks Pacts only from `main` while production still runs a consumer release from `release/1.x`.
8. Pipeline records deployment before rollout completes and rollout fails.

For each scenario:

- Read output and identify which data is missing/wrong.
- Cross-check participant, Pact content, version, and environment.
- Identify which publish/verify/record step needs rerunning or fixing.
- Run `can-i-deploy` only after metadata reflects the exact candidate and target.
- Record version/digest evidence and verification outcomes.

### Exercise outcome matrix

| Scenario | Symptom | Remedy |
|---|---|---|
| `P2` unverified | Missing/unknown verification | Verify Pact `P2` and publish result |
| Wrong provider version | Verification sits on another version | Verify/publish under exact candidate version |
| Inconsistent Broker URL | Pact or result absent from same Broker | Fix endpoint/credentials configuration |
| Stale environment record | Matrix selects wrong deployed version | Sync record with actual live state |
| Image tag points to wrong digest | Broker version right yet artifact wrong | Halt deploy, verify digest and build |
| Selector drops old consumer | Matrix lacks deployed Pact | Fix branch/deployed selector policy |
| Recorded too early | Broker thinks candidate is deployed | Update deployment state after rollback/rollout |

## 17. Self-assessment

You have mastered this lesson when you can explain:

1. Which data `can-i-deploy` checks and what it does not check?
2. Why a verification PASS on an old provider version does not prove a new candidate version is safe?
3. Why new Pact content requires fresh verification?
4. What problems arise when participant names differ from artifact names?
5. How branch selectors differ from target environments?
6. When `record-deployment` should run?
7. Why recording a candidate before rollout can corrupt the matrix?
8. How to link Pacticipant versions to commits, image tags, and digests?
9. When the Broker lacks verification, why it cannot be treated as compatible?
10. How to ensure `can-i-deploy` evaluates consumer versions actually running in production?

**Core takeaway:** `can-i-deploy` is trustworthy only when Pacts, verifications, participant/versions, and deployment metadata all point to the exact application and exact build. When results are missing, trace Pact content → provider verification → version → environment record; when the wrong version is used, fix the identity source and re-run evidence on the candidate artifact. Deploy only verified artifacts, and record deployment only after rollout succeeds.
