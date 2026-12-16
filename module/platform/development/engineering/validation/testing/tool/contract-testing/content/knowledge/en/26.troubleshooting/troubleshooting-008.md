# Selector Picks the Wrong Branch or Misses Deployed Contracts

A contract testing pipeline can run green even without verifying all contracts currently protecting production. Often the cause lies not in matchers or provider code, but in the **selector**: the Pact Broker query configuration that pulls Pacts only from a single branch, tag, or subset of versions. If the selector omits a currently deployed consumer version, provider verification never executes that interaction; the green result proves only that the selected Pacts passed.

In Java/Spring, this easily happens when teams use Pact JVM for provider verification, Pact Broker to store Pacts and verification results, and develop across multiple branches (`main`, `feature/*`, `release/*`). A selector picking only the `main` branch can miss a consumer running in production from a release branch. Conversely, a selector pulling the latest Pact from every branch can drag in an un-deployed experimental contract and create noise in release builds.

This lesson belongs to the **Troubleshooting** chapter in the practical Java/Spring contract testing module using **Pact, Pact Broker, and Spring Cloud Contract**. It focuses on selecting the right consumer versions during provider verification, keeping branch/version/deployment metadata accurate, recognizing when selectors miss contracts, and distinguishing Pact selection from `can-i-deploy` decisions.

After this lesson, you will be able to:

- Identify which selectors determine the Pacts downloaded for provider verification.
- Distinguish `branch`, `mainBranch`, `matchingBranch`, `deployed`, `released`, `deployedOrReleased`, and `environment`.
- Explain why a branch selector can miss a currently deployed consumer version.
- Inspect branch/version/deployment records published to the Broker.
- Design combined selectors for pull requests, main branches, and release pipelines.
- Diagnose differences between "Pact not selected", "verification missing", and "`can-i-deploy` rejected".
- Distinguish Pact Broker selectors from how Spring Cloud Contract selects contract sources.

## 1. Selectors determine verification scope

Pact Broker stores Pacts by participant and version. A consumer can publish Pacts from multiple branches or releases; a provider can have multiple deployed versions. Provider verification needs to know **which Pacts must be replayed against the current provider build**.

~~~mermaid
flowchart TD
  C["Consumer test creates Pact"] --> P["Publish Pact + consumer version"]
  P --> B["Pact Broker"]
  D["Deployment/release event"] --> B
  V["Provider build + version/branch"] --> S["Consumer version selectors"]
  B --> S
  S --> L["Selected Pact list"]
  L --> R["Provider verification"]
  R --> Q["Publish verification result"]
  Q --> M["Compatibility matrix"]
  M --> G["can-i-deploy"]
~~~

Selectors directly control the list of Pacts fed into provider verification. They do not change Pact contents, fix provider implementations, or prove unselected Pacts are compatible.

For example, suppose provider verification selects only `mainBranch = true`. If `checkout-service` runs in production using a version published from branch `release/2.x`, the release branch's Pact may fall outside the verified set. Provider tests still pass green if the main branch's Pact passes.

**Key point:** "all downloaded Pacts passed" is not the same as "all currently deployed consumer versions have been verified."

## 2. Distinguishing four concepts: version, branch, environment, and selector

These values are frequently conflated:

| Concept | Example | Role |
|---|---|---|
| Participant | `checkout-service` | Consumer/provider name in the Broker |
| Participant version | Commit SHA `a84f...` | Immutable identifier for a build |
| Branch | `release/2.x` | Group of versions developed on the same branch |
| Environment | `production` | Place where a version is recorded as deployed |
| Selector | `deployedOrReleased`, `matchingBranch` | Rule for picking participant versions/Pacts |
| Verification result | Consumer version + provider version + pass/fail | Evidence for a version pair |

A commit SHA is not a branch. A branch is not an environment. `production` is not a tag substituting for a version. Selectors are rules querying that metadata.

### 2.1. Participant versions should be immutable

Each build should have a traceable version—usually the full commit SHA or a unique build identifier bound to the commit. Never publish different Pact contents under the same mutable version string.

If a consumer publishes Pacts under `checkout-1.8-SNAPSHOT` across multiple builds, the Broker struggles to distinguish which artifact is deployed. A selector may pick what the team thinks is the latest version whose contents were overwritten.

### 2.2. Branches must be published alongside versions

When publishing a Pact, the consumer should supply branch metadata matching the commit that produced the Pact. Provider verification also needs the provider version and provider branch so selectors like `matchingBranch` have context to match against.

If branch metadata is missing or wrong, branch-based selectors cannot infer the right branch merely from artifact names or a local Git checkout.

## 3. Common selectors in Pact Broker

Pact Broker supports several ways to select consumer versions. Exact property names and configuration syntax depend on the Pact Broker/Pact JVM version, yet common meanings are:

| Selector | Meaning | When to use |
|---|---|---|
| `branch` | Select versions from a specified branch | Verifying a specific release branch |
| `mainBranch` | Select versions from the participant's configured main branch | Protecting the primary development line |
| `matchingBranch` | Select consumer branch matching the provider branch | Testing parallel working branches |
| `deployed` | Select versions recorded as currently deployed | Protecting deployed consumer versions |
| `released` | Select versions recorded as released | Protecting versions released per workflow |
| `deployedOrReleased` | Select versions either deployed or released | Covering all versions put into use |
| `environment` | Select versions recorded as deployed in a specific environment | Checking consumers running in production/staging |
| `tag` | Select versions carrying a given tag | Compatibility with legacy tag workflows |

Do not pick a selector merely because its name sounds close to the desired environment. Ask the exact question:

- Want to verify Pacts from a feature branch under development? Pick branch/matching branch.
- Want to verify the main branch? Pick `mainBranch`.
- Want to protect consumers running in production? Pick the appropriate `environment` or `deployed` selector.
- Want to cover every deployed/released version? Pick `deployedOrReleased` per policy.

### 3.1. branch is a specific selection, not all branches

A selector `branch = "main"` targets only branch `main`. It does not automatically include `release/2.x`, `hotfix/2.4`, or another production branch.

Similarly, `branch = "release/2.x"` does not protect the main branch. If pipelines span multiple active lines, declare intentional selectors or use deployment-based selectors.

### 3.2. mainBranch relies on main branch metadata in the Broker

`mainBranch` refers to the main branch recognized by the Broker for that participant. Do not assume the Broker automatically knows which branch is main merely because Git has a `main` branch. Verify participant/main branch settings in the Broker and published branch metadata.

Repositories using `trunk`, `develop`, or `master` may have a main branch other than `main`. If the Broker misidentifies it, the selector can pick the wrong version or return nothing.

### 3.3. matchingBranch requires the provider branch

`matchingBranch` is useful when provider and consumer share corresponding branch names, such as provider branch `feature/order-v2` and consumer branch `feature/order-v2`.

For the selector to match, provider verification must supply the provider version's branch metadata. If provider branch is omitted or branch naming diverges across repositories, selection may be empty or unexpected.

Do not assume the provider branch is inferred from the consumer branch. Both participants maintain independent metadata.

### 3.4. deployedOrReleased does not automatically know what is running

This selector depends on deployment/release records stored in Pact Broker. If pipelines deploy without calling the Broker to record deployments, the Broker lacks the data needed to pick that version as deployed.

This is a common cause of "missed production Pact": the application is actually running yet the Broker never received a deployment record.

### 3.5. environment requires consistent environment names

An `environment` selector works only when deployments are recorded under the exact same environment name. `prod`, `production`, `prod-eu`, and `production-eu` can be distinct names in the Broker.

If deployment pipelines record `production-eu` while provider selectors query `production`, results will not necessarily include versions deployed to `production-eu`. Standardize environment names across all repositories and pipelines.

## 4. Multiple selectors normally form a union

When configuring multiple consumer version selectors, the goal is usually to pick Pacts matching **any** rule in the list. Example combination:

- Consumer main branch.
- Consumer branch matching provider branch.
- Consumer versions currently deployed or released.

~~~java
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true),
        @VersionSelector(matchingBranch = true),
        @VersionSelector(deployedOrReleased = true)
    }
)
~~~

This illustrates Pact JVM JUnit 5 annotations. Verify exact annotation/attribute names against the version pinned in your project.

The key mental model is the **union of selected sets**, not an intersection requiring a version to simultaneously sit on main branch, matching branch, and deployed. Still, check your Pact Broker/Pact JVM version and actual selected Pact list in logs; never guess semantics from compiled annotations alone.

### 4.1. Why union selectors help

Suppose the provider branch is `main`:

| Consumer version | Branch | Deployment | Main selector | Matching branch | Deployed/released |
|---|---|---|---:|---:|---:|
| `c101` | `main` | No | Yes | Yes | No |
| `c202` | `feature/new-tax` | No | No | No | No |
| `c303` | `release/2.x` | Production | No | No | Yes |
| `c404` | `hotfix/2.4` | Production | No | No | Yes |

If using only `mainBranch`, `c303` and `c404` are missed. Combining `deployedOrReleased` covers versions in use without manually listing every release branch.

### 4.2. Overly broad selectors add cost and noise

An overly broad `latest` or wildcard branch selector can pull Pacts from unrelated experimental branches into provider builds. That slows verification, creates failures irrelevant to the release, and obscures missing production Pacts.

The goal is not to select as many as possible; the goal is to select **the consumer versions relevant to the current decision**.

## 5. Typical scenario: production runs a release branch while provider verifies only main

Suppose:

- `checkout-service` version `c303` was built from `release/2.x`.
- `c303` is deployed in `production`.
- `order-service` prepares to release provider version `p510`.
- Provider verification uses only `@VersionSelector(mainBranch = true)`.

What can happen:

1. Broker returns Pacts from `checkout-service`'s main branch.
2. Provider verifier runs that Pact against `order-service` `p510`.
3. Verification passes.
4. Pipeline marks provider verification successful.
5. Release team assumes the provider was tested against production consumers.
6. Yet the Pact from checkout `c303` on the release branch was never selected.

If `release/2.x` relies on an older interaction dropped from `main`, provider `p510` can break the production consumer despite a green verification job.

**Remediation:** add appropriate `deployed`/`deployedOrReleased` or `environment` selectors; ensure deployment records for checkout `c303` are recorded; re-run provider verification and confirm the exact Pact versions in reports.

## 6. Reverse scenario: branch selector picks an un-deployed experimental Pact

Provider branch `feature/new-order` uses `matchingBranch = true`. The consumer also has branch `feature/new-order` and publishes an experimental Pact. That Pact is selected for provider verification.

This helps provide fast pull-request feedback, yet it does not mean that Pact is the contract running in production. If a release pipeline relies on `matchingBranch` as its sole selector, it can verify an experimental branch while missing consumer versions deployed from other release branches.

Separate goals by pipeline:

- **Pull request:** check Pacts from relevant branches for fast feedback.
- **Main build:** check main branch and deployed versions.
- **Release/deploy gate:** check consumer versions deployed in the target environment.

Do not force one selector profile across every pipeline merely for configuration reuse.

## 7. Publishing branch metadata properly

Pact Broker needs to know which branch produced a Pact version. When publishing a Pact, supply:

- Consumer participant name.
- Immutable consumer version, typically commit SHA.
- Consumer branch name.
- Pact content from that exact commit.

Provider verification needs to supply:

- Provider participant name.
- Immutable provider version.
- Provider branch name.
- Verification results attached to the provider version and verified Pact version.

Conceptual metadata example:

~~~text
consumer: checkout-service
consumerVersion: 4f12a9d...
consumerBranch: release/2.x

provider: order-service
providerVersion: 8b77c10...
providerBranch: main
~~~

Pact JVM provides properties/provider configurations for passing version and branch, such as `pact.provider.version` and `pact.provider.branch`; exact transmission via system properties, Gradle/Maven plugins, or CI environment depends on your integration. Inspect logs to confirm the values actually published.

### 7.1. Never use branch names as participant versions

If you use `main` as the version for every Pact on the main branch, multiple builds overwrite the same participant version. Version must identify the build; branch is grouping metadata.

Likewise, never use `production` as a version. `production` is an environment where a version is deployed, not build contents.

### 7.2. Branch renames require updating Broker and pipelines

If a repository renames `master` to `main`, or `release/2.x` to `release/3.x`, update:

- Pipeline Pact publish branch metadata.
- Provider verification branch metadata.
- Broker participant main branch setting if applicable.
- Hardcoded branch selectors.
- Deployment records/environment mappings.
- Rollback/undeploy procedures if older versions still run.

A branch rename does not automatically migrate old Broker metadata. Verify branch records before deleting old selectors.

## 8. Deployment records: prerequisite for selectors to see deployed contracts

Deployment-based selectors are only reliable if pipelines record the deployment lifecycle.

Common Broker operations:

| Event | Meaning |
|---|---|
| Record deployment | Record that a participant version was deployed to an environment |
| Record undeployment | Record that a version left an environment |
| Record release | Record that a version was released per release workflow |
| Query deployed versions | View versions currently recorded as running |
| Query environment | Inspect participants/versions recorded in an environment |

Illustrative deployment command:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version <consumer-commit-sha> \
  --environment production
~~~

When a version leaves an environment, pipelines should record undeployment using the syntax of your Broker CLI version. Recording deployments without undeployments leaves the Broker thinking old versions remain deployed, causing selectors to pick extra Pacts no longer representing live runtime.

### 8.1. Record at the right time

Record deployment after deployment genuinely succeeds, not at pipeline start. If recorded beforehand and deployment fails, the Broker believes the version is running when it never reached the environment.

For blue/green or canary rollouts:

- Record the exact versions actually serving traffic.
- If two versions serve traffic simultaneously, policy must represent both.
- Record undeployment of the old version only after traffic has left it.
- Never record a production deployment merely because an artifact was published.

### 8.2. Each participant needs its own record

A release might deploy `checkout-service` without yet deploying `order-service`. Recording deployment for one participant does not record others. Pipelines must emit deployment events for each exact participant/version.

## 9. How environment and deployedOrReleased selectors differ

| Question | `environment` | `deployedOrReleased` |
|---|---|---|
| Scope | Specified environment | Versions recorded as deployed or released per selector |
| Used for | Protecting a specific environment | Covering versions currently in use/released per policy |
| Requires deployment records | Yes | Requires matching deployment/release records |
| Easy to miss | Versions in other environments | Versions never recorded as deployed/released |
| Risk | Misspelled environment name | Stale release records or missing undeployments |

If the requirement is "a new provider build must stay compatible with all consumers running in production," an `environment: production` selector expresses that intent cleanly. If an organization needs coverage across multiple environments or released versions beyond active deployments, `deployedOrReleased` may fit better.

Do not assume an `environment` selector covers every version that ever ran there. Brokers normally reflect currently recorded deployment state, not infinite history. If historical support is required, query deployment history or apply a dedicated policy.

## 10. Legacy tags vs. branch selectors

Some older workflows use Pact tags such as `prod`, `test`, or `master`. Branch-aware workflows are usually clearer because branches represent development origins and tie verification to branches.

Tags can cause problems:

- A version may keep a tag that no longer reflects current state.
- Teams forget to remove stale tags.
- A `prod` tag gets used as an environment while deployment records go unrecorded.
- Multiple branches publish a shared tag, confusing selection.
- Branch renames are not clearly reflected through tags.

If a system still uses tags, document their meaning and owner. Never switch all selectors from tags to branches abruptly while the Broker still holds legacy metadata; execute a controlled migration, compare selected Pacts under both mechanisms, and then retire legacy selectors.

## 11. Fallback selectors do not replace deployment selectors

Some configurations support fallback branches/tags when a specific branch has no Pact yet. Fallbacks help a new branch inherit a baseline contract while the consumer has not yet published a Pact on that branch.

However:

- Fallbacks do not create deployment records.
- Fallback branches do not guarantee picking the release running in production.
- Fallback tags can point to old versions.
- If the requested branch has a Pact with stale contents, fallback does not fix stale metadata.
- Fallbacks can mask the fact that a consumer failed to publish a Pact from its new branch.

Clarify which scenario fallback addresses and document it in the pipeline. Never use fallback as a substitute for `deployedOrReleased` or `environment` selectors.

## 12. Selectors and can-i-deploy answer two different questions

This is a major source of confusion.

**Provider verification selectors** answer: "Which consumer Pacts will this provider build download and verify?"

**can-i-deploy** answers: "Is this participant version compatible with the participant versions relevant to the target deployment environment, based on Pacts and verification results in the Broker?"

~~~mermaid
flowchart TD
  A["Provider build"] --> B["Selectors pick Pacts"]
  B --> C["Run provider verification"]
  C --> D["Publish verification results"]
  D --> E["Pact Broker compatibility matrix"]
  F["Deployment records"] --> E
  E --> G["can-i-deploy"]
  G --> H["Allow / deny deployment"]
~~~

If provider verification selectors miss a production Pact, no new verification result exists for that provider/consumer version pair. `can-i-deploy` may reject or report missing evidence depending on matrix state/policy; it does not rerun provider tests by itself.

### 12.1. can-i-deploy example

Illustrative command:

~~~bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version <provider-commit-sha> \
  --to-environment production
~~~

This command requires the Broker to hold appropriate deployment records and verification results. If the production version of `checkout-service` was never recorded, the Broker cannot accurately evaluate runtime state merely from the environment name.

### 12.2. Do not substitute green build checks for can-i-deploy

Provider verification passing on selected Pacts is not enough to authorize deployment. Deployment gates must check compatibility against versions actually deployed in the target environment.

Conversely, `can-i-deploy` passing does not mean every feature branch was verified; it answers compatibility for the set of versions tied to the deployment target.

## 13. Configuring provider verification in Pact JVM

Illustrative annotation configuration:

~~~java
@Provider("order-service")
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true),
        @VersionSelector(matchingBranch = true),
        @VersionSelector(deployedOrReleased = true)
    }
)
@ExtendWith(PactVerificationInvocationContextProvider.class)
class OrderProviderPactTest {

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is a Pact JVM JUnit 5 skeleton. Verify imports, annotation members, and target configuration against your Pact JVM version. The selectors in this example aim to cover main-branch Pacts, consumer branches matching the provider branch, and deployed or released consumer versions.

### 13.1. Passing provider version and branch

Provider verification results must attach to the exact version/branch. In Pact JVM, configuration commonly uses properties like:

~~~text
pact.provider.version=<immutable-provider-commit>
pact.provider.branch=<provider-git-branch>
~~~

These can be passed via JVM system properties, build plugins, or CI environment per integration. Never leave default `local` or generic branch names in release pipelines when the Broker needs to distinguish provider builds.

If the provider branch is not published, `matchingBranch` cannot perform branch matching as expected.

### 13.2. Read selection logs, not just pass/fail summaries

Provider verification logs should answer:

- Which Broker URL and provider participant were used?
- Which consumer version selectors were configured?
- Which consumer Pacts were resolved?
- Which Pact versions and branches were selected?
- Which Pacts were pending or ignored per policy?
- Which provider version/branch attached to the verification result?
- Did verification result publication succeed?

If logs only say `BUILD SUCCESS`, enable detailed reporting/logging to see Pact selection. A job finding zero Pacts can pass simply because there were no tests to run.

## 14. Pending Pacts do not mean missed Pacts

Pact Broker/Pact JVM can support pending Pacts so a new or unverified Pact does not fail provider builds in the same way an established Pact does. This is a **verification-result handling policy**, different from a selector.

Distinguish:

- **Not selected:** the Pact was not returned by the Broker for the configured selectors.
- **Selected yet pending:** the Pact was downloaded yet handled under pending policy.
- **Selected and failed:** the provider failed the interaction.
- **Selected and passed:** provider verification succeeded.
- **Selected yet failed to verify/publish:** test execution or Broker publication error.

Pending does not replace deployment selectors. If a production Pact was never selected, toggling pending will not make it appear.

## 15. Common reasons selectors miss Pacts

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Production Pact absent | Only `mainBranch` selected | Compare deployed versions against selector config |
| `matchingBranch` returns empty | Missing provider branch metadata | Provider version/branch in verification logs |
| `mainBranch` picks wrong version | Wrong Broker main branch setting | Participant main branch configuration |
| `environment` selector misses version | Different environment spelling | Deployment record and environment spelling |
| `deployedOrReleased` yields no Pacts | Deploy/release never recorded | Broker deployment/release records |
| Release branch skipped | Only `main` branch selected | Add deployment-based or release-branch selector |
| Old Pact still selected | Undeployment never recorded | Deployment history and cleanup events |
| Feature-branch Pact appears in release job | Overly broad `matchingBranch`/`latest` vs. policy | Branch metadata and pipeline goal |
| Tagged Pact not selected | Branch selector ignores tags | Pact version metadata and selector type |
| Broker returns Pact yet tests do not run | Pending/ignore/verification config | Test invocation report |
| Tests run yet result absent from matrix | Result publish failed or wrong provider version | Broker publication logs |
| `can-i-deploy` reports missing verification | Pact unverified or version pair lacks result | Compatibility matrix |
| `can-i-deploy` uses old consumer | Stale deployment record | Record undeployment and new version deployment |
| One consumer missing from Broker query | Consumer name filter or restrictive selector | Consumer participant filter |

## 16. Diagnostic workflow when a production Pact is missed

Proceed in order so you do not adjust selectors by guesswork.

### Step 1: Identify the version actually running

Fetch the consumer's immutable version/commit from deployment manifests, image labels, or release records. Do not substitute branch names for versions.

### Step 2: Check deployment records in the Broker

Verify the exact participant, version, and environment. If the version is running yet missing from the Broker, fix pipeline deployment recording first.

### Step 3: Check Pact version metadata

Open the corresponding Pact/version and verify the branch was published accurately. Valid Pact content with wrong branch metadata can still be skipped by branch selectors.

### Step 4: Read provider selector configuration

List all selectors and identify which one is expected to pick that version. If only `mainBranch` is present, do not expect release branches to be covered.

### Step 5: Cross-check provider branch

If using `matchingBranch`, confirm the verified provider version has the right branch attached and names can match consumer branches.

### Step 6: Inspect the actual resolved Pact list

Check provider verification logs or Broker queries. Verify consumer name, consumer version, branch, and Pact content. Never infer selection solely from source configuration.

### Step 7: Re-run provider verification

After fixing metadata or selectors, run verification against the intended provider build/version and confirm the production Pact was replayed.

### Step 8: Confirm verification results published

A local pass is insufficient. The Broker needs results bound to the exact provider version and consumer Pact version.

### Step 9: Run can-i-deploy for the target environment

Use the actual target environment and the provider version about to deploy. If the gate still reports missing evidence, inspect the matrix and deployment records; never bypass gates just to turn pipelines green.

## 17. Selector profiles by pipeline type

A practical policy usually defines multiple profiles.

| Pipeline | Goal | Suggested selector profile |
|---|---|---|
| Consumer pull request | Feedback for consumer changes | Corresponding consumer branch and needed baselines |
| Provider pull request | Check provider branch under development | `mainBranch` + `matchingBranch`, per policy |
| Provider main build | Protect main and active consumers | `mainBranch` + `deployedOrReleased` |
| Release candidate | Protect consumers in target environment | `environment` selector + required versions |
| Production deployment gate | Check compatibility with live production versions | `can-i-deploy` to environment `production` |
| Hotfix branch | Protect deployed consumers and related release branch | `matchingBranch` + `deployed`/`environment` selectors |

These profiles are directional templates. An organization may add release-branch selectors, or split fast and thorough jobs. What matters is stating clearly which Pacts must be verified before each decision.

### 17.1. Avoid one configuration for every goal

Pull requests need rapid feedback, while release pipelines must protect live consumers. If release selectors are too narrow, production Pacts are missed. If pull request selectors are too wide, builds slow down and feedback becomes noisy.

You can run two jobs:

- **Fast verification:** main/matching branches.
- **Compatibility verification:** `deployed`/`released` or `environment` selectors.

Release gates pass only when the compatibility job supplies complete evidence.

## 18. Spring Cloud Contract has its own selection, not Pact Broker selectors

Because this module covers both Pact and Spring Cloud Contract, avoid mixing mechanisms.

**Pact Broker consumer version selectors** pick Pact versions using participant metadata like branch, deployment, and release records.

**Spring Cloud Contract** typically pulls contract sources from a directory, repository, or artifact configured on the plugin. Selecting source branches/revisions depends on how the project configures contract repositories and build plugins; it does not use Pact JVM `@VersionSelector`.

| Mechanism | What gets selected |
|---|---|
| Pact Broker `matchingBranch` | Consumer Pact versions whose branch matches provider branch |
| Pact Broker `deployedOrReleased` | Pact versions with deployment/release records |
| SCC `contractsDirectory` | Contract files in configured folder |
| SCC contract Git repository/branch config | Contract source revision/branch per SCC plugin config |
| Stub Runner Maven coordinates | Stubs artifact by group/artifact/version/classifier |

If a pipeline runs both SCC and Pact, log their selections separately. An SCC contract missing due to a wrong `contractsDirectory` is not fixed by adding a Pact Broker selector; conversely, a missed production Pact is not fixed by changing an SCC contract folder.

## 19. Avoid broad, uncontrolled selectors

Overly broad selectors can pull Pacts from abandoned branches, experiments, or obsolete versions into provider verification. A sound policy requires:

- Defining each participant's main branch.
- Using consistent branch metadata.
- Recording deployments/undeployments automatically.
- Selecting only consumer versions relevant to the pipeline's goal.
- Reporting the list of selected Pacts.
- Alerting when Pact count is zero unexpectedly.
- Alerting when a deployed consumer lacks Pact/version metadata.
- Never relying on mutable `latest` as sole release evidence.
- Tracking legacy tag-based selectors and retiring them deliberately.

### 19.1. Inspecting selected Pact counts

A pipeline can record:

~~~text
provider: order-service
providerVersion: 8b77c10...
providerBranch: main
selectionProfile: release-compatibility
selectedConsumers:
  - checkout-service
  - inventory-service
selectedPacts: 7
deployedConsumerVersions:
  - checkout-service / 4f12a9d... / production
  - inventory-service / 19ca2b1... / production
verifiedInteractions: 7
failedInteractions: 0
publishedResults: 7
~~~

Numbers are illustrative. CI should cross-check deployed consumer versions against resolved Pacts; if a deployed participant has no selected Pact, warn or fail per policy.

## 20. Rollbacks, canaries, and multiple coexisting versions

An environment can temporarily run multiple versions:

- Blue/green deployments shifting traffic.
- Canaries serving a fraction of traffic.
- Rollbacks keeping an earlier version active.
- Region A and Region B running different commits.
- Older consumer instances still active on some workers.

If the Broker records only the new version too early, selectors can miss the old version still receiving traffic. If undeployment is recorded prematurely, the Broker misjudges live state.

Policies must determine **which versions actively serve traffic** and record all relevant versions. With multiple regions, use region-specific environments or appropriate deployment conventions rather than collapsing everything into `production` when status needs to be distinguished.

### 20.1. Rollback is a new deployment event

When rolling back to an older version, record that version as deployed again per Broker workflow. Do not just tweak the new version's record and forget the rolled-back version. Provider verification must cover consumer Pacts of the version actually running after rollback.

## 21. End-to-end example: fixing a selector missing a release branch

Initial state:

~~~java
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true)
    }
)
~~~

Provider verification selects only the consumer main branch.

Deployment records:

~~~text
checkout-service:
  version: 4f12a9d
  branch: release/2.x
  environment: production

inventory-service:
  version: 19ca2b1
  branch: main
  environment: production
~~~

Provider `order-service` prepares a release from `main`. The Pact from checkout's release branch contains an older `/v1/orders/{id}` interaction; the main branch Pact moved to `/v2/orders/{id}`.

Broader goal-aligned configuration:

~~~java
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true),
        @VersionSelector(matchingBranch = true),
        @VersionSelector(deployedOrReleased = true)
    }
)
~~~

After the fix:

1. Confirm checkout `4f12a9d` is recorded deployed in `production`.
2. Confirm the Pact version carries branch `release/2.x`.
3. Run provider verification with accurate provider version and branch.
4. Confirm checkout's Pact appears in the resolved list.
5. If the provider dropped `/v1`, verification fails and exposes the breaking change.
6. If the provider supports both `/v1` and `/v2`, verification passes across all selected Pact versions.
7. Publish verification results to the Broker.
8. Run `can-i-deploy` to `production` before deploying.

The outcome is meaningful because the pipeline checked the actually deployed consumer, not solely the consumer's main branch.

## 22. Selector review checklist

### Metadata
- [ ] Consumer Pact version is an immutable build/commit identifier.
- [ ] Consumer branch metadata is published accurately.
- [ ] Provider version and provider branch are passed during verification.
- [ ] Broker participant main branch is configured properly.
- [ ] Deployment/release records reflect real state.
- [ ] Environment names are consistent across pipelines.

### Selectors
- [ ] Selectors match pipeline objectives.
- [ ] `mainBranch` is not confused with all release branches.
- [ ] `matchingBranch` receives provider branch metadata.
- [ ] `deployed`/`deployedOrReleased` is used when live consumers must be protected.
- [ ] `environment` selectors point to the right environment.
- [ ] Exact branch selectors do not omit relevant release/hotfix branches.
- [ ] Legacy tags have an explicit migration policy.
- [ ] Fallbacks do not hide missing Pacts or deployment records.
- [ ] Logs show the actual list of selected Pacts.

### Verification and deployment gate
- [ ] Selected Pact count is not unexpectedly zero.
- [ ] Deployed consumer versions are reconciled against selected Pact versions.
- [ ] Provider verification actually runs for selected Pacts.
- [ ] Verification results publish under the exact provider version.
- [ ] Pending Pact policy is not confused with selector coverage.
- [ ] `can-i-deploy` checks the exact target environment.
- [ ] Rollback/canary/multi-region records are handled.
- [ ] Pact Broker selectors and SCC contract source selection are configured separately.

## 23. Version-specific references

- [Pact Broker — Consumer version selectors](https://docs.pact.io/pact_broker/advanced_topics/consumer_version_selectors)
- [Pact Broker — Recording deployments](https://docs.pact.io/pact_broker/recording_deployments_and_releases)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Pact JVM — JUnit 5 provider verification](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact Broker — Branches](https://docs.pact.io/pact_broker/branches)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)

Pact Broker selector capabilities and Pact JVM annotation members can change across versions. When applying, consult docs for your exact Broker/JVM release, provider verification logs, and resolved Pact list. Never conclude selection is right merely because annotations compile or the build exits 0.

---

**Conclusion:** Selectors are only effective when version, branch, and deployment metadata are published accurately. `mainBranch` protects the main branch, `matchingBranch` supports corresponding branches, and `deployedOrReleased` or `environment` covers consumer versions already in use. Inspect the actual resolved Pact list, verify the provider, and publish results before using `can-i-deploy` as a deployment gate. Separating selector coverage, verification evidence, and deployment records helps Java/Spring teams avoid green provider builds that silently skip contracts of consumers running in production.
