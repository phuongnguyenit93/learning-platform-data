# Placing `can-i-deploy` Before the Actual Deployment Step

## 1. Why is a compatibility gate needed right before deployment?

In a Java/Spring system with multiple independently released services, a build can pass unit tests, integration tests, and contract tests and still be unsafe for production. The reason is that those tests typically run against a set of versions arranged for testing; production may be running different consumer/provider versions.

Pact and the Pact Broker provide a way to ask this question before deploying: **is the specific application version about to be released compatible with the relevant versions currently recorded in the target environment?** The command-line tool performing this query is `can-i-deploy`.

`can-i-deploy` is a **contract-testing-evidence-based release gate**. It queries Pact Broker data regarding:

- Which consumer/provider participants are currently deployed or released in the target environment.
- Which application version is being prepared for deployment.
- Which Pact contents are linked to the relevant consumer versions.
- Which provider verification results have been published for the version/contract pairs under consideration.

It does not run unit tests, start the provider, deploy the application, or automatically record deployments. The pipeline must properly sequence Pact publication, provider verification, compatibility checking, artifact deployment, and deployment recording.

In this lesson under the **CI/CD** chapter, we use:

- `checkout-consumer`: a Spring Boot application calling the product API.
- `product-provider`: a Spring Boot application serving the product API.
- Pact to generate and verify interactions.
- Pact Broker to store versions, contracts, verifications, and environment states.
- CI/CD to place `can-i-deploy` right before the actual deployment operation.

After this lesson, you will be able to design release gates for both consumers and providers, choose exact application versions/environments, handle compatible or missing-evidence states, prevent pipelines from deploying artifacts different from what was verified, and update Broker state after deployments/rollbacks.

## 2. Distinguishing steps in the release lifecycle

A contract testing workflow contains distinct actions:

| Step | Who performs it? | Output |
|---|---|---|
| Consumer Pact test | Consumer pipeline | Pact file describing interactions the consumer needs |
| Publish Pact | Consumer pipeline | Broker knows which Pact content a consumer version uses |
| Provider verification | Provider pipeline | Evidence that a provider version satisfies selected Pacts |
| Publish verification result | Provider pipeline/Pact JVM | Broker stores PASS/FAIL attached to provider version and Pact |
| `can-i-deploy` | Release pipeline | Decision based on relevant versions and verifications in the environment |
| Deploy | Deployment system | Artifact is rolled out to the environment |
| Record deployment | Release/deployment pipeline | Broker is updated with the version actually running |

Key points to remember: **publishing a Pact is not publishing verification; verification PASS is not deployment; `can-i-deploy` PASS does not deploy automatically; a successful deploy does not update the Broker unless the pipeline calls record deployment.**

```mermaid
flowchart TD
    A[Consumer build] --> B[Consumer Pact tests]
    B --> C[Publish Pact + consumer version]
    C --> D[Pact Broker]
    E[Provider build] --> F[Provider verification]
    D --> F
    F --> G[Publish verification + provider version]
    G --> D
    D --> H[can-i-deploy for exact version and environment]
    H --> I{Compatible evidence?}
    I -->|Yes| J[Deploy exact tested artifact]
    I -->|No / Unknown| K[Stop release and investigate]
    J --> L[Record deployment in Broker]
    L --> D
```

## 3. Data required before calling `can-i-deploy`

### 3.1. Application version must be immutable

Every build needs a unique identifier, such as a Git commit SHA, build ID, or version bound to an artifact digest. Never use branch names like `main` or mutable labels like `latest` as the application version.

Example:

| Participant | Illustrative version | Meaning |
|---|---|---|
| `checkout-consumer` | `c-7f21a9` | Consumer build created from a specific commit |
| `product-provider` | `p-4b10d2` | Tested provider build |

If the same version is reused for two different artifacts, the Broker and operators cannot tell which build the evidence refers to. A version must map stably to the artifact about to be deployed.

### 3.2. Consumer must publish its Pact

The consumer pipeline runs Pact tests and publishes the generated files alongside version/branch. Illustrative command using the Pact Broker CLI in a POSIX shell:

```bash
pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_COMMIT_SHA" \
  --branch "$GIT_BRANCH"
```

The `./target/pacts` path depends on Maven/Gradle configuration; Gradle projects may use a different output directory. Version/branch variables must derive from the commit/build producing the artifact. Credentials and Broker URL are configured via secrets/environment as supported by the CLI, never hardcoded in commands or committed to Git.

A successful publish allows the Broker to link the consumer version with Pact content. If the Pact is not published or participant/version names disagree with provider verification, the release gate may lack data.

### 3.3. Provider must verify and publish results

The provider pipeline must fetch the right Pacts per consumer version selectors, run verification against the provider implementation being built, and publish results with the exact provider version.

Conceptual configuration example:

```text
Provider participant: product-provider
Provider version: p-4b10d2
Branch: main
Pacts selected:
  - Pacts of currently deployed/released consumer versions
  - Latest Pact on main per policy
Verification:
  - product-provider@p-4b10d2 verifies selected Pact content
Publish:
  - Results attached to provider version p-4b10d2
```

If tests pass in the terminal yet fail to publish verification results to the Broker, `can-i-deploy` cannot rely on unsaved results. Inspect provider verification logs and confirm the exact version was published.

### 3.4. Environment must be recorded

The Broker needs to know which consumer/provider versions are currently deployed or released in the target environment. For example, `production` may currently run:

| Participant | Recorded version |
|---|---|
| `checkout-consumer` | `c-55a012` |
| `product-provider` | `p-912d44` |

After a successful deployment, the pipeline must record the new version. Otherwise, the next check may evaluate against stale versions or missing information.

Environment names must stay consistent across pipelines—for instance, `production` must not be called `prod` in the consumer pipeline and `live` in the provider pipeline. Mismatched names can prevent the Broker from matching the right version sets.

## 4. `can-i-deploy` asks different questions for consumer vs provider deployments

### 4.1. Before deploying a consumer

When preparing to deploy `checkout-consumer@c-7f21a9` to production, the question is:

**Is this consumer version compatible with the provider versions currently recorded in production?**

The Pact Broker needs `c-7f21a9`'s Pact, the provider versions deployed in production, and the corresponding verification evidence.

Illustrative command:

```bash
pact-broker can-i-deploy \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --to-environment "production"
```

If production currently holds `product-provider@p-912d44`, the Broker needs evidence that this provider version satisfies the Pact content requested by the new consumer version.

### 4.2. Before deploying a provider

When preparing to deploy `product-provider@p-4b10d2` to production, the question is:

**Is the new provider version compatible with the consumer versions currently recorded in production?**

Illustrative command:

```bash
pact-broker can-i-deploy \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --to-environment "production"
```

The Broker needs evidence that the new provider version satisfies the Pacts of consumer versions still active in production. If only the latest Pact on `main` is verified while a released mobile version is omitted, the provider could pass tests yet break older clients.

### 4.3. Same command, different participant

| Deployment being prepared | `--pacticipant` | `--version` | Version set checked against |
|---|---|---|---|
| Deploy checkout consumer | `checkout-consumer` | Consumer build about to deploy | Provider versions in the environment |
| Deploy product provider | `product-provider` | Provider build about to deploy | Consumer versions in the environment |

Never run the gate for a branch or version different from the artifact about to deploy. Never check the consumer while deploying the provider—or vice versa—and treat the result as shared proof for the release.

## 5. Placing the gate at the right position in the pipeline

`can-i-deploy` must run **after required versioned Pact/verification evidence exists and immediately before the deploy operation**. Calling it too early means verification jobs may not have published results yet. Calling it before the final build artifact is determined risks checking one version and deploying another.

A reference consumer pipeline:

```text
1. Checkout commit
2. Build checkout-consumer
3. Unit / integration tests
4. Consumer Pact tests
5. Publish Pact with consumer version
6. Build/publish immutable artifact
7. can-i-deploy checkout-consumer@version -> production
8. If gate allows: deploy exact artifact from step 6
9. If deploy succeeds: record-deployment
10. Smoke tests and monitoring
```

The provider pipeline is similar, with provider verification included:

```text
1. Checkout commit
2. Build product-provider
3. Unit / integration tests
4. Fetch/select consumer Pacts from Broker
5. Provider verification against Spring app being built
6. Publish verification result with provider version
7. Build/publish immutable artifact
8. can-i-deploy product-provider@version -> production
9. If gate allows: deploy exact artifact
10. If deploy succeeds: record-deployment
11. Smoke tests and monitoring
```

If artifact building and verification run in parallel, ensure both use the exact same commit and configuration. A safe pattern is minting one immutable version from the commit, building the artifact once, running tests against that artifact (or the exact same source/build identity), and deploying the exact checked artifact digest.

## 6. Example release gate in CI shell

The example below illustrates the logic inside a consumer CI job. This is a reference snippet, not an executed command:

```bash
set -euo pipefail

: "${CONSUMER_VERSION:?CONSUMER_VERSION is required}"
: "${DEPLOY_ENVIRONMENT:?DEPLOY_ENVIRONMENT is required}"

echo "Checking compatibility for checkout-consumer ${CONSUMER_VERSION}"

pact-broker can-i-deploy \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --to-environment "$DEPLOY_ENVIRONMENT"

echo "Compatibility gate passed; deploying the previously built artifact"
./deploy-consumer.sh "$CONSUMER_VERSION"

pact-broker record-deployment \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --environment "$DEPLOY_ENVIRONMENT"
```

`set -e` stops the shell if the gate command fails; therefore deployment does not proceed if the Broker returns an unacceptable outcome or the query errors. In a real pipeline, the deployment action may use an image digest rather than only a version string; preserve the mapping between the version checked by the Broker and the deployed artifact.

The deploy command in the example is just a placeholder for your team's deployment system. Never place Broker secrets inside committed scripts; use CI secret stores/credential bindings. If the pipeline uses PowerShell, variable syntax, error checking, and job termination must follow PowerShell conventions rather than copying POSIX shell verbatim.

### Splitting gate and deployment into separate jobs

In multi-job pipelines, pass version/artifact identity between jobs. The gate job must check the exact version the deploy job receives. The deploy job runs only if the gate succeeded and must never recompute another version from the latest branch state.

| Job | Input | Output | Run condition |
|---|---|---|---|
| Build | Commit SHA | Artifact + digest + application version | Commit selected |
| Consumer/Provider tests | Same version | Test results, Pact/verification | Build complete |
| Publish evidence | Same version | Broker records | Relevant tests PASS |
| Compatibility gate | Participant, version, environment | Gate result | Evidence published |
| Deploy | Same artifact digest | Deployment result | Gate passed |
| Record deployment | Participant, version, environment | Broker deployment record | Deploy succeeded |

## 7. Understanding PASS, FAIL, and missing evidence

Gate results can be interpreted across three operational states:

| State | Meaning | Action |
|---|---|---|
| **Compatible / PASS** | Broker holds sufficient compatibility evidence for the queried versions | May proceed to remaining release gates |
| **Incompatible / FAIL** | A verification result shows a contract relationship is incompatible | Block deploy, investigate changes, coordinate consumer/provider |
| **Unknown / insufficient evidence** | Broker lacks enough Pact, verification, or deployment metadata to conclude | Block or wait for missing evidence; never treat as PASS |

Exact display text and exit codes depend on the Pact Broker CLI/Broker version, yet the pipeline rule should be **fail closed**: proceed only when the command returns a policy-accepted outcome; connection errors, missing credentials, missing versions, or missing evidence must never be interpreted as success.

### Example: provider verification not published yet

Provider `p-4b10d2` runs tests locally and passes Contract A. However, the result publication job fails due to authentication. When the consumer pipeline calls `can-i-deploy`, the Broker still does not know `p-4b10d2` verified A. The gate may report insufficient evidence.

Resolution:

1. Check verification publish logs, Broker URL, and credentials.
2. Confirm provider participant/version matches the queried version.
3. Publish actual verification results of build `p-4b10d2`.
4. Re-run the gate for the exact participant/version/environment.

Never manipulate Broker data by faking a PASS or bypassing the gate.

### Example: new Pact not yet verified by provider

Consumer `c-7f21a9` adds field `unitPrice` to Contract B. Production provider `p-912d44` only holds a verification PASS for Contract A. Having `p-912d44` pass A does not prove it satisfies B. Without verification of B, the gate may return insufficient evidence; the provider team must verify B and publish results before the consumer deploys.

## 8. Record deployment: updating the Broker after real deployment

`can-i-deploy` is a pre-deploy query. After the deployment system succeeds, the pipeline must record the newly deployed version in the environment:

```bash
pact-broker record-deployment \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --environment "production"
```

The provider likewise records its own participant deployment after succeeding. The environment name must match the name used in the gate.

**Record only after deployment genuinely succeeds per system criteria.** Recording beforehand when deployment subsequently fails causes the Broker to reflect inaccurate production state. Succeeding in deployment while forgetting to record causes the next gate to evaluate against an outdated version.

### `record-deployment` vs `record-release`

In the Pact Broker, deployment and release are two metadata concepts serving different purposes. Deployment typically records a version deployed into an environment; release can record a version released under a product lifecycle, such as a mobile application released to users. Use the command/metadata matching how your organization manages consumer versions.

For mobile apps, there is no single server deployment per version. Teams may need to record releases so the Broker knows which versions were published and still require support. Never mark a mobile version as gone merely because the backend deployed.

## 9. Rolling deployments, canaries, and release ordering

An environment can temporarily hold multiple versions concurrently. For example, during a provider rollout:

```text
Production before rollout:
  product-provider@p-100

During rolling deployment:
  product-provider@p-100  (some instances)
  product-provider@p-200  (new instances)

After rollout:
  product-provider@p-200
```

During the rolling phase, consumers may route requests to both old and new versions. The new provider must remain compatible with active consumer versions; meanwhile, current consumers may still send traffic to old provider instances. With canaries, a new version receives a slice of traffic yet is actively serving users.

### Expand–migrate–contract

When making potentially breaking contract changes:

1. Expand the provider to support both old and new behaviors simultaneously.
2. Run provider verification against both old and new consumer Pacts.
3. Run `can-i-deploy` before deploying the expanded provider.
4. Deploy the provider and record the actual version.
5. Migrate consumers incrementally, each version with its own Pact and gate.
6. Contract/remove the old API only when no deployed/released consumers still depend on it.

Gates verify compatibility from Broker data, yet do not orchestrate the entire rollout. Pipelines still need traffic strategies, health checks, rollbacks, and timely deployment record updates.

## 10. Avoiding race conditions between gate and deploy

A PASS gate reflects Broker state at query time. If another pipeline alters the running version in production immediately afterward, the actual active version set may differ when deployment starts.

Example:

1. Pipeline A checks consumer `c-200` against provider `p-100` and receives PASS.
2. Pipeline B deploys provider `p-200`, then records production.
3. Pipeline A proceeds to deploy `c-200` even though `p-200` has not been verified against `c-200`'s Pact.

Pipeline A's gate ran before environment state changed. To reduce risk:

- Run the gate close to deployment time, after required verifications are published.
- Serialize deployments affecting the same provider/consumer environment or use locking/release coordination.
- Re-check the gate if relevant versions change between gate and deploy.
- Record deployments promptly once rollouts complete per real state.
- In rolling/canary flows, update state per phase if release processes need multi-version tracking.

Never treat an old PASS as an indefinite license. The more independent pipelines deploy into the same environment, the more critical coordinating gates and deployment state becomes.

## 11. Rollbacks must also update deployment metadata

Suppose consumer `c-200` was deployed, runtime errors appeared, and the team rolled back to `c-100`. When rollback succeeds:

1. Confirm traffic actually returned to `c-100`.
2. Update the Broker to reflect the deployed version after rollback per your team's deployment recording process.
3. Run the gate for the next deployment based on the new actual state.
4. Preserve version/verification history to trace why rollback happened.

Never leave the Broker listing `c-200` as the running version once production has reverted to `c-100`. Stale data makes subsequent `can-i-deploy` decisions unreliable.

## 12. Common mistakes when placing `can-i-deploy`

| Symptom | Common cause | Resolution |
|---|---|---|
| Gate PASS yet deployed app uses a different build | Version not bound to artifact digest; deploy job rebuilds from branch | Deploy exact tested artifact, pass digest/version across jobs |
| Gate reports missing evidence | Pact unpublished, provider result unpublished, or version mismatch | Check consumer/provider versions and publish records |
| Gate checks wrong consumer set | Provider selectors fetch only latest main, omitting deployed/released consumers | Add selectors and update release/deployment metadata |
| Consumer pipeline uses wrong environment | Environment names differ across jobs | Standardize environment names and inspect configs |
| Gate fails because Broker unreachable | URL, credentials, network, or TLS | Handle connection errors; do not bypass gate |
| Gate green yet new provider breaks old consumer | Verification skipped old consumer Pacts or deployment records wrong | Verify all still-supported consumer versions |
| Next gate checks against old version | Deployment succeeded yet wasn't recorded | Record exact version/environment post-deploy |
| Rollback finished yet Broker shows new version | Deployment metadata not updated | Record actual version after rollback |
| Two pipelines deploy concurrently | Race condition between gate and environment change | Serialize/lock or re-run gate when state changes |
| Old mobile app missed | Recorded only server deployments, omitted mobile releases | Manage released versions and support windows |

When a gate fails, distinguish **incompatible** from **unreachable/insufficient data**. A verification FAIL is proof of a mismatch; a Broker timeout is inconclusive. Both can block deployment, yet require different remediation.

## 13. Security and trustworthiness of release gates

The Pact Broker is critical input for release decisions. Pipelines should:

- Use dedicated CI credentials with only necessary publish/read scopes.
- Never write Broker usernames/passwords/tokens to logs.
- Use TLS and stable Broker URLs per environment.
- Protect branches/release pipelines so unauthorized users cannot spoof versions or deployment records.
- Bind versions to immutable commits/artifacts and retain artifact digests.
- Keep an audit trail of publications, verifications, deployments, and rollbacks.
- Never allow jobs to ignore gate errors by forcing exit code success.

A release gate is only as trustworthy as its source data. If any pipeline can record a fake provider version or inaccurate deployment record, Broker results lose value.

## 14. Hands-on exercise: placing gates for consumer and provider

Suppose the Broker holds:

| Participant | Version | Production status |
|---|---|---|
| `checkout-consumer` | `c-100` | Deployed |
| `product-provider` | `p-100` | Deployed |

New consumer build `c-200` publishes Pact B. Provider build `p-200` verifies Pacts A and B. Perform in a test environment:

1. Run consumer Pact tests and publish Pact B with immutable consumer version `c-200`.
2. Run provider verification for `p-200` against relevant consumer versions' Pacts; publish results with provider version.
3. Run `can-i-deploy` for `product-provider@p-200` to the test environment. Check compatibility with consumer versions currently there.
4. If the gate passes, deploy exact artifact `p-200` and record deployment.
5. Run `can-i-deploy` for `checkout-consumer@c-200` to the same environment. Confirm the Broker knows provider `p-200` is deployed and has matching verification for Pact B.
6. If the gate passes, deploy exact artifact `c-200` and record deployment.
7. Try skipping the publish verification step in an experimental branch to observe missing-evidence status; do not force PASS.
8. Simulate rolling back to the previous version and update deployment records to reflect actual state.

### Result tracking table

| Candidate | Gate target | Expected result | Actual result |
|---|---|---|---|
| `product-provider@p-200` | Test environment | Sufficient verification for relevant consumer versions | Record PASS/FAIL/UNKNOWN |
| `checkout-consumer@c-200` | Test environment | Sufficient verification against relevant provider versions | Record PASS/FAIL/UNKNOWN |
| `product-provider@p-200` | Production | Passes only if compatible with deployed/released consumers | Record PASS/FAIL/UNKNOWN |
| `checkout-consumer@c-200` | Production | Passes only if compatible with deployed provider | Record PASS/FAIL/UNKNOWN |

Never record PASS simply because publish or deploy commands returned success. Gate result, deployment result, and `record-deployment` are three distinct events.

## 15. Checklist before the actual deployment step

- [ ] Consumer Pact has been published with an immutable version.
- [ ] Provider verification ran against the exact Pacts and provider build.
- [ ] Verification result has been published to the Broker.
- [ ] Participant names are consistent across consumer, provider, and CLI.
- [ ] Application version in the gate matches the exact artifact about to deploy.
- [ ] Environment name matches recorded deployment/release data.
- [ ] Gate runs close to deployment time, after evidence-publishing jobs.
- [ ] Pipeline halts on incompatible, unknown, timeout, or Broker auth errors.
- [ ] Deployment uses the exact verified artifact digest.
- [ ] Deployment is recorded only after deployment succeeds.
- [ ] Rollbacks update Broker state to reflect the real running version.
- [ ] Race conditions are handled when multiple pipelines deploy to the same environment.

## 16. Self-assessment

You have mastered this topic when you can explain:

1. Why must `can-i-deploy` run after Pacts and provider verification have been published?
2. When deploying a consumer, which provider versions must the Broker check against?
3. When deploying a provider, which consumer versions must the Broker protect?
4. Why must application versions be immutable and tied to the deployed artifact?
5. Why does a PASS gate not deploy the application automatically, and why must deployment be recorded afterward?
6. How should pipelines respond when the Broker returns insufficient evidence or is unreachable?
7. Why should gates run close to deployment and potentially re-run when the environment changes?

**Core takeaway:** `can-i-deploy` asks a version- and environment-aware compatibility question right before deployment. For its answer to be trustworthy, consumers must publish Pacts, providers must publish verifications, the Broker must know which versions are deployed/released, and pipelines must deploy the exact tested artifact and record actual state afterward. When these steps are tightly connected, CI/CD blocks integration-breaking changes before they reach user-facing environments.
