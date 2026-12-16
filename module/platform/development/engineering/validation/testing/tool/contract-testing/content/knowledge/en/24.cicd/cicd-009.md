# Recording Deployments or Releases After Deployment Verification

In contract testing, succeeding at provider verification and putting an application version into an environment are two separate events. Provider verification tells whether a provider version satisfies the checked Pacts. Deployment verification confirms the artifact has been deployed and passed operational checks in the environment. Only after **deployment genuinely completes** should the pipeline record the deployment in the Pact Broker. For user-distributed applications like mobile apps or SDKs, the pipeline records a **release** after the release is actually published according to product procedures.

These records let the Pact Broker know which versions are currently running or have been released, enabling it to select the right consumer versions for provider verification and evaluate compatibility for future deployments. Recording too early, too late, or with the wrong application version causes Broker data to diverge from reality and can lead to wrong `can-i-deploy` decisions.

This lesson belongs to the **CI/CD** chapter of the module on practicing contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract. It focuses on pre-deployment verification order, recording deployments/releases after real events succeed, handling rollbacks and multi-version rollouts, and keeping identifiers consistent across builds, verification results, artifacts, and lifecycle records.

## 1. Distinguishing verification, deployment, and release

These three concepts answer three different questions:

| Event | Question | Example |
|---|---|---|
| **Provider verification** | Does this provider version satisfy selected Pacts? | `order-service` P52 verifies `checkout-web`'s Pact |
| **Deployment** | Which artifact version was deployed into which environment? | `order-service` P52 is running in production |
| **Release** | Which application version was released to users/customers? | `checkout-mobile` M15 was released to users |

Provider verification can run before an artifact is deployed. A green build does not automatically mean it has been deployed. Likewise, producing an APK file or uploading an artifact to a repository is not necessarily a release to end users.

In the Pact Broker:

- **`record-deployment`** records that an application version has been deployed into an environment.
- **`record-release`** records that an application version has been released per the application's release workflow.
- **`record-support-ended`** records that a released version's support period has ended, when support policy genuinely terminates.
- **`record-undeployment`** can record that a version was removed from an environment, depending on workflow and Broker CLI version in use.

These commands **update lifecycle metadata**. They do not deploy applications, run health checks, or verify contracts in place of the provider verifier.

## 2. CI/CD flow in the right order

For a backend service such as `order-service`, the pipeline can follow this sequence:

```mermaid
flowchart TD
    A[Build artifact with immutable version]
    B[Publish Pact and provider verification evidence]
    C[can-i-deploy to target environment]
    D{Compatibility gate PASS?}
    E[Deploy exact tested artifact]
    F[Smoke tests and health verification]
    G{Deployment succeeded?}
    H[record-deployment]
    I[Do not record successful deployment]
    J[Monitor and release]
    A --> B --> C --> D
    D -->|No| I
    D -->|Yes| E --> F --> G
    G -->|Yes| H --> J
    G -->|No| I
```

Points to keep:

1. **Build once, release the same artifact:** never rebuild a different binary after testing.
2. **Verify contracts before deploying:** run provider verification and publish results under the exact provider version.
3. **Evaluate the target environment:** call `can-i-deploy` with the exact application version and intended environment.
4. **Deploy and verify operations:** deploy the artifact, wait for rollout, verify readiness/health and smoke tests per policy.
5. **Record after success:** call `record-deployment` only once deployment actually satisfies success criteria.

`can-i-deploy` is the pre-deployment gate; `record-deployment` is the post-deployment event log. Never invert these two steps and never use recording as a promise that deployment is about to happen.

## 3. Input prerequisites for accurate recording

Before calling the Broker, the pipeline must know:

- **Pacticipant name:** consumer/provider name matching the name in Pacts, e.g., `order-service`.
- **Application version:** immutable identifier of the built artifact, e.g., commit SHA or build version `P52`.
- **Environment:** environment name configured in the Broker, e.g., `production`, `staging`.
- **Broker URL:** the exact instance where consumers publish Pacts and providers publish verification results.
- **Credentials:** token with permission to record deployment/release records, supplied by the secret manager.
- **Deployment outcome:** deployment state and smoke/health checks passed success criteria.

Participant name, version, and environment are the data-linking keys. If a consumer published a Pact with version `C24`, while the deployment pipeline recorded `C-24` or an unrelated build number, the Broker may fail to join the evidence.

### Using immutable versions

Use one consistent value for the same artifact:

```text
GIT_COMMIT            = 8f4a...c91d
ARTIFACT_VERSION      = 8f4a...c91d
IMAGE_DIGEST          = sha256:...
PACT_PROVIDER_VERSION = 8f4a...c91d
DEPLOY_VERSION        = 8f4a...c91d
```

Semantic versions work if the workflow ensures the version uniquely identifies one artifact. Avoid `latest`, branch names, or time-varying strings as candidate versions. Branch is useful metadata, yet never replaces an immutable application version.

## 4. Recording deployment after a successful deploy

The Pact Broker CLI provides `record-deployment`. Example:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --environment production
```

Where:

- **`--pacticipant`:** application name declared in the Pact Broker.
- **`--version`:** exact version of the artifact just deployed.
- **`--environment`:** environment into which the artifact was actually deployed.

This is a CLI example; use your organization's Pact Broker CLI version, URL, and authentication. Never place real tokens in YAML files, committed scripts, or output logs.

### Where should this sit in the pipeline?

The command must come after the deploy step and deployment verification step:

```text
deploy artifact P52 to production
wait for rollout to finish
check deployment status
run readiness / smoke checks
if all required checks pass:
    record-deployment(order-service, P52, production)
else:
    stop pipeline and investigate
```

If the deploy command exits 0 yet the workload is not ready, do not record success solely on that exit code. Success criteria must reflect reality: rollout finished, exact image/version running, health checks passing, and mandatory smoke tests passed.

### Never record beforehand to prepare `can-i-deploy`

A serious mistake is calling `record-deployment` before `can-i-deploy` so the Broker "knows" the candidate is about to run. Doing so makes the Broker believe a version is present in the environment before it has even deployed. `can-i-deploy` evaluates the candidate against existing state; only after deployment succeeds is the new state recorded.

## 5. Recording releases for user-distributed applications

Not every application deploys like a backend service into Kubernetes. For mobile apps, desktop clients, SDKs, or channel-distributed apps, versions are **released** and remain on user devices for extended periods.

Example:

```bash
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version "$MOBILE_VERSION" \
  --environment production
```

This illustrative command records that `checkout-mobile` version has been released per the organization's environment/conventions. Check exact syntax and environment usage against your deployed Broker CLI version.

### When is a version considered released?

Depending on distribution model:

- Mobile: release published to the distribution channel/users per product criteria.
- Desktop: installer/update channel released to customers.
- SDK/library: package published to repositories users may consume, per the organization's release definition.
- Internal client: version published and placed into official active use.

A build sitting only in CI artifact storage or a beta not yet delivered to target consumers is not necessarily a production release. Define the release event and environment your organization wants to track clearly.

### A new release does not automatically end support for old releases

When `checkout-mobile` M15 ships, users may continue using M14. If M14 remains under support policy, the provider may still need compatibility with M14's Pact. Record end-of-support only when the organization genuinely stops supporting that version:

```bash
pact-broker record-support-ended \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production
```

This is a Pact Broker CLI example; check options/version before applying. Never use `record-support-ended` to hide a failing Pact merely to turn the pipeline green.

## 6. Comparing `record-deployment` and `record-release`

| Criterion | `record-deployment` | `record-release` |
|---|---|---|
| Description | Version deployed into an environment | Version released to users/customers |
| Typical use | Backends, web apps, services, centrally deployed workloads | Mobile, desktop, SDKs, or release-distributed clients |
| Timing | After deployment succeeds and is verified | After the release event actually completes |
| What Broker learns | Version currently present in the environment | Version released and potentially still in use |
| End of lifecycle | Undeploy/record replacement version per workflow | Record support ended when support terminates |
| Error if recorded early | Broker mistakenly believes version is running | Broker mistakenly believes version is shipped |

An application can have both deployments and releases depending on its model. What matters is not using the two concepts interchangeably at random. A backend can deploy to production behind feature flags; a mobile app can release to a store while user adoption lags. Recording must match the compatibility question the team needs the Broker to answer.

## 7. Combining with `can-i-deploy`

A provider pipeline typically runs `can-i-deploy` before deploying:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --to-environment production
```

The command evaluates the candidate `order-service` version against relevant consumer versions in `production` based on published Pacts and verification results. If the compatibility gate fails or lacks evidence per policy, the pipeline must not proceed to deploy.

After deployment and operational checks pass:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --environment production
```

The two commands address two moments in time:

- **Before:** Can this candidate be deployed into the environment?
- **After:** Which version was actually deployed into the environment?

Recording deployment after success keeps the next compatibility check informed with up-to-date state. Omitting this step leaves the Broker thinking the old version is still current.

## 8. Backend pipeline example with explicit gates

A general pipeline:

```text
APP_VERSION = immutable commit/build identity

1. Build order-service artifact(APP_VERSION)
2. Run unit/integration tests
3. Run Pact provider verification
4. Publish verification results for APP_VERSION
5. can-i-deploy(order-service, APP_VERSION, production)
6. Deploy the exact artifact(APP_VERSION)
7. Wait for rollout completion
8. Verify running image/version
9. Run smoke tests and required health checks
10. If successful:
       record-deployment(order-service, APP_VERSION, production)
    Else:
       stop; do not record APP_VERSION as successfully deployed
```

If deployment requires manual approval, approval occurs prior to or inside the deployment workflow per policy. Recording in the Broker still follows the completed deployment event. Never treat approval as proof that the version is already running.

### Shell example in CI

```bash
set -euo pipefail

APP_VERSION="$GIT_COMMIT_SHA"

pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --to-environment production

deploy-order-service --version "$APP_VERSION"
wait-for-order-service --version "$APP_VERSION"
run-order-service-smoke-tests

pact-broker record-deployment \
  --pacticipant order-service \
  --version "$APP_VERSION" \
  --environment production
```

This is illustrative shell pseudocode; `deploy-order-service`, `wait-for-order-service`, and `run-order-service-smoke-tests` represent internal pipeline tooling. `set -euo pipefail` halts the shell on command failure in matching Bash configurations. Windows/PowerShell runners require their own syntax and exit code checks. Regardless of CI platform, recording runs only after deployment gates pass.

## 9. Mobile app release pipeline example

Mobile releases differ from backend deployments in that distribution is gradual and multiple versions stay active:

```text
1. Build checkout-mobile M15
2. Run consumer Pact tests
3. Publish Pact as checkout-mobile M15
4. Verify relevant provider contracts / compatibility
5. Upload and submit M15 to distribution channel
6. Wait until release is actually available to intended users
7. Confirm release policy says M15 is released
8. record-release(checkout-mobile, M15, production)
9. Continue supporting M14 while policy/user population requires it
10. record-support-ended(M14) only when support truly ends
```

With phased rollouts, define whether the release event means starting rollout, reaching a user percentage, or completing rollout. The Pact Broker does not automatically know device update adoption; pipeline/release management decides when recording matches compatibility policy.

If M15 is shipped only to a separate beta group, do not record it as a production release if the team wants the Broker protecting only production users. Use environment/release semantics consistent with how consumer versions are selected in provider verification.

## 10. Deployment verification must verify the exact artifact

A common risk is checking candidate `P52` yet having the deployment system roll out image tag `latest`, then recording `P52`. The Broker then records a version that disagrees with the real binary.

Pipelines must preserve the chain:

```text
Source commit -> Build ID -> Artifact digest
             -> Provider verification version
             -> can-i-deploy candidate version
             -> Deployment image/version
             -> record-deployment version
```

Verify the running version from deployment metadata, image digest, or version info endpoints. When platforms roll out multiple replicas, confirm all required replicas reached the target version before marking deployment complete.

### What roles do smoke tests and health checks play?

- **Readiness:** instance is ready to serve traffic.
- **Liveness:** process is alive and not wedged.
- **Smoke tests:** minimal API flows work post-deploy.
- **Version check:** confirms the running artifact is the tested candidate.
- **Operational checks:** other mandatory conditions such as migrations, config, and dependency health.

A health endpoint returning `200` does not prove contract compatibility; it is only one piece of deployment verification. Contract gates and operational gates complement each other.

## 11. Handling failed deployments and rollbacks

If deploying `P52` fails before serving traffic, do not record `P52` as a successful deployment. If `P52` was recorded after a successful rollout and later rolled back to `P51` due to an error, deployment records must be updated to reflect the actual version per your Broker CLI/API workflow.

A rollback procedure may look like:

1. Halt `P52` rollout and shift traffic back to `P51`.
2. Verify serving instances are running `P51`.
3. Record current deployment state per supported Broker workflow—for example, re-recording `P51` or recording undeployment of `P52` where appropriate.
4. Investigate and retain `P52`'s verification evidence for root-cause analysis; never delete history just because a rollout failed.
5. Re-attempt deployment only after re-evaluating compatibility and operational checks.

Do not assume every Pact Broker version handles rollback/undeployment identically. Verify specific CLI/API behavior and inspect Broker state after recording. The goal is for the Broker to reflect the **version actually in use**, not to erase audit trails of past events.

## 12. Rolling deployments and coexisting versions

During rolling or blue/green deployments, old and new versions can serve traffic concurrently for a period. Example:

```text
10:00  8 replicas running P51
10:02  3 replicas on P52, 5 replicas still on P51
10:05  8 replicas running P52, smoke tests not finished yet
10:07  smoke tests PASS, rollout marked complete
10:08  record-deployment(P52, production)
```

Do not record `P52` the instant the first replica boots if the record represents a completed rollout. During coexistence, ensure `P52` is compatible with active consumer versions and both `P51`/`P52` can handle incoming requests. If your topology needs simultaneous tracking of multiple live versions, design deployment tracking and rollout gates matching Broker and platform capabilities.

Similarly, if a rollback occurs mid-rollout, never leave the final record describing an unstable intermediate state. Define clearly when a rollout counts as successful under operational policy.

## 13. Recording deployments for both consumers and providers

Deployment/release records apply to **every Pacticipant whose lifecycle needs tracking**, not only providers. Example:

- `checkout-web` deployed to production: record deployment for consumer.
- `order-service` deployed to production: record deployment for provider.
- `checkout-mobile` released to users: record release for consumer.

When provider verification runs with the `deployedOrReleased` selector, consumer records allow the Broker to pick Pacts representing consumer versions actually in use. When a consumer deploys/releases, updating consumer records is just as critical as updating provider records.

Do not record consumer deployment when only the provider finished deploying. Each pipeline owns lifecycle events for its respective participant and must use the exact version that published its Pact.

## 14. Relationship with provider verification selectors

Provider verification can select Pacts matching consumer versions marked deployed or released in the Broker, depending on supported selectors and tool versions:

```json
{
  "consumerVersionSelectors": [
    { "deployedOrReleased": true }
  ]
}
```

This expresses selector intent conceptually. When consumer CI records releases/deployments accurately, provider CI fetches Pacts for active consumer versions. If records are missing, provider verification risks missing consumers actually running.

You can add a selector for `mainBranch` to test upcoming demands, yet `mainBranch` does not replace `deployedOrReleased` data. The two serve distinct goals:

- Deployed/released: protects versions actively in use/supported.
- Main branch: catches new contracts early on the main development line.

After a provider deploys successfully and records deployment, subsequent provider verifications and compatibility checks use the updated environment state.

## 15. Common errors when recording lifecycles

| Symptom | Possible cause | Resolution |
|---|---|---|
| Broker keeps picking an old consumer version | Consumer deployed new version without recording deployment | Record after successful deploy and verify participant/version |
| Provider verification misses old mobile version | Release not recorded or support ended too early | Review release lifecycle and support policy |
| `can-i-deploy` reports missing evidence | Provider result unpublished or version mismatch | Check provider version and Broker verification results |
| Broker shows new version yet app still runs old version | Record ran before deploy/health check or unfinished rollout | Move record after deployment verification |
| Recorded right name yet Pact not found | Pacticipant/version differs between publish and deploy | Use identical application version identifier end-to-end |
| CI green yet record failed | Token lacks permission, wrong Broker URL, or CLI error | Treat record failures as mandatory errors to retry/investigate |
| Release M15 makes M14 disappear from selection | Recorded `support-ended` for M14 too early | End support only when policy genuinely ends |
| Rolled back yet Broker still shows P52 | Lifecycle not updated after rollback | Record actual version state per Broker workflow |
| Staging release treated as production | Wrong environment passed | Standardize environment names and pipeline params |
| Same version recorded for different binaries | Reused version/tag or rebuilt | Use immutable versions/artifact digests |

## 16. Security and trustworthiness of the recording step

Deployment/release records form part of compatibility evidence. If pipelines can record wrong versions or anyone can overwrite metadata, `can-i-deploy` loses reliability.

Recommended practices:

- Use dedicated CI service accounts/tokens with least-privilege permissions.
- Store secrets in CI secret stores; never print tokens in logs.
- Allow only trusted deployment workflows to record production deployments.
- Allow only authorized release workflows to record releases and `support-ended`.
- Log participant, version, environment, and build URL for traceability, never credentials.
- When recording fails after a successful deploy, alert and retry in a controlled manner; never ignore silently.
- Make recording steps safely retryable with the same participant/version/environment per CLI/API semantics, verifying idempotency behavior of your Broker version.

If deployment succeeds while Broker recording fails, runtime state and metadata have diverged. Mark the status "deployed, record pending/failed," alert operations, and complete recording through a controlled process. Never re-run deployment solely to fix metadata if the artifact already rolled out cleanly.

## 17. Spring Cloud Contract in the deployment workflow

Spring Cloud Contract typically generates provider tests and stub artifacts from contract DSLs, after which the build pipeline runs generated tests and publishes artifacts. It does not mandate Pact Broker lifecycle commands as part of SCC itself.

If an organization uses SCC, apply the same operational principles:

1. Generate and run generated provider tests.
2. Publish stub artifacts with immutable versions.
3. Verify consumer compatibility per artifact/version workflow or internal gate.
4. Deploy the exact tested provider artifact.
5. After deployment verification succeeds, update deployment inventory or corresponding metadata.

If the system uses the Pact Broker for certain services, `record-deployment`/`record-release` are the Broker lifecycle mechanisms for those Pacticipants. Never publish an SCC stub JAR as if it were a Pact and never assume SCC automatically creates deployment records in the Pact Broker.

## 18. Checklist before finishing the pipeline

- [ ] Pacticipant name matches the name that published the Pact.
- [ ] Application version uniquely identifies the built artifact.
- [ ] Provider verification result was published under the exact provider version.
- [ ] `can-i-deploy` ran prior to deploy with the exact candidate version and target environment.
- [ ] Deployment uses the exact artifact/version that passed gates.
- [ ] Rollout completed per operational criteria.
- [ ] Mandatory health/readiness and smoke tests passed.
- [ ] Running version was verified from deployment metadata/image digest.
- [ ] `record-deployment` runs only after deployment verification succeeds.
- [ ] `record-release` runs only after the release event genuinely completed per policy.
- [ ] Both consumers and providers are recorded by the pipelines owning their lifecycles.
- [ ] Older supported mobile/desktop/SDK versions are not marked support-ended prematurely.
- [ ] Rollbacks/undeployments have workflows to update Broker records.
- [ ] Tokens are managed via secret stores and never appear in logs.
- [ ] Recording failures trigger alerts and remediation, never silent ignores.
- [ ] Traceability exists from participant/version/environment back to build and deployment.

**Remember:** `can-i-deploy` evaluates compatibility **before** deployment; `record-deployment` records the deployed version **after** rollout and deployment verification succeed; `record-release` records versions genuinely shipped to users. Maintaining this sequence and a single immutable application version across Pacts, verification results, artifacts, and lifecycle records keeps the Pact Broker accurate to the running system, supporting future provider verifications and CI/CD decisions.
