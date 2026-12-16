# Misreading Pending and WIP Statuses

## Lesson objectives

In Pact Broker, **Pending Pacts** and **WIP Pacts** frequently appear together in the provider verification workflow. These two concepts are related yet do not mean the same thing. Confusing them can cause teams to think verification passed when an interaction actually failed, or miss new contracts assuming the Broker automatically picks every unverified Pact.

- **Pending** describes how a Pact is classified relative to a provider branch and how a failed verification result is handled when determining build status.
- **WIP (Work In Progress)** describes a selection rule that pulls newly developing Pacts for early provider verification attempts, even before they belong to the normal selected consumer version set.

A concise way to remember: **WIP answers "which Pacts should we try verifying?"; Pending answers "if this Pact has never passed verification on this provider branch, should a failure block the build?"** These are two orthogonal axes and are often configured together.

This lesson belongs to the **Troubleshooting** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**: practicing contract testing automation in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, versioning, and CI/CD.

After this lesson, you will be able to:

- Explain Pending Pacts and WIP Pacts accurately in Pact Broker.
- Distinguish actual verification status from whether the build fails.
- Understand why pending status is evaluated per provider branch.
- Understand how the WIP date filter and consumer version selectors shape the verified Pact set.
- Diagnose cases where new Pacts are unselected, old Pacts stay pending, or verification fails yet builds stay green.
- Configure provider branch, consumer branch, pending, and WIP intentionally.
- Read logs, the Broker UI, and verification results without false inferences.
- Design CI/CD to receive early feedback from WIP Pacts while protecting deployed consumer versions.
- Distinguish pending/WIP from `can-i-deploy` and deployment records.

## 1. Context: Pact Broker selects Pacts for provider verification

Suppose there are two applications:

- **Checkout** is the consumer, calling **Pricing**'s API.
- **Pricing** is the provider, implementing the API Checkout uses.

Checkout creates a Pact describing required interactions and publishes it to Pact Broker. Pricing runs provider verification to replay those interactions against its current implementation. Verification results are published back to the Broker attached to the provider version and provider branch.

A provider build does not necessarily verify every Pact ever published. It typically chooses a subset of consumer versions via selectors, such as:

- Consumer versions currently deployed or released.
- Latest consumer version on a branch of interest.
- Explicitly specified branches/versions.
- Newly developing Pacts requiring early provider checks.

Pending and WIP manage two different problems during selection and evaluation of that Pact set.

~~~mermaid
flowchart TD
  A["Consumer publishes Pact"] --> B["Pact Broker stores pact + version + branch"]
  B --> C["Provider verifier selects Pacts"]
  C --> D["Consumer version selectors"]
  C --> E["WIP selection by timestamp"]
  D --> F["Pact set to verify"]
  E --> F
  F --> G["Replay interactions on provider"]
  G --> H["Verification outcome"]
  H --> I{"Is Pact pending on provider branch?"}
  I -- "Yes" --> J["Record pending result; failure may not block build"]
  I -- "No" --> K["Failure may fail the provider build"]
  J --> L["Publish verification result"]
  K --> L
~~~

The diagram shows the general concept. How features are enabled, option names, and exact outcomes depend on your Pact Broker and provider verifier versions.

## 2. What are Pending Pacts?

A Pact is considered **pending for a provider branch** when that Pact has not yet had a successful provider verification meeting the Broker's criteria for that branch.

Pending is a relative state, not a permanent label stuck on a Pact file. The same Pact may already have passed verification on the provider's main branch while remaining pending on another provider branch that has never verified it successfully.

Example:

- Pricing branch `main` has verified Checkout version `2.8.0`'s Pact successfully.
- Pricing branch `feature/new-tax` has never verified that Pact successfully.
- On `main`, the Pact has passing evidence.
- On `feature/new-tax`, the Pact may still be pending.

The pending feature lets provider teams adopt new contracts without immediately breaking every build simply because the implementation has not yet caught up with a newly published contract. The provider still runs verification and the Broker still records the outcome; the pending mechanism adjusts the failure's impact on the build gate per configuration.

### 2.1. Pending does not mean verification passed

This is the most serious misconception.

Suppose Pact verification runs and an interaction fails:

- The actual verification result is **failed**.
- If the Pact is classified pending and the pending feature is enabled properly, the failure can be recorded as a pending failure.
- The provider build may continue instead of failing because of that new Pact.
- The team still must inspect the failure, find the cause, and address it.

Never interpret "pending failure did not block the build" as "the contract is compatible." Pending does not turn a wrong response into a right response, does not edit the Pact, and does not replace provider verification.

### 2.2. When does a Pact stop being pending?

Normally, a Pact stops being pending for a provider branch once that provider branch records a successful verification for the corresponding Pact/version per Broker rules.

Once passing evidence exists:

- The Pact is considered verified by that provider branch.
- A subsequent failed verification can become a build-blocking failure.
- Other branches of the same provider may still retain their own pending state.

The key is that status is evaluated in the relationship between consumer Pact/version and provider branch—never read a single global label and apply it across all branches.

### 2.3. Pending depends on provider branch

Provider branch must be passed accurately when running verification. If the provider build omits branch metadata or passes the wrong branch name, the Broker may compute pending status against a different branch than the team expects.

Example:

| Provider branch | Has successful verification? | Pending for this branch? |
| --- | --- | --- |
| `main` | Yes | No |
| `release/2.x` | Yes | No |
| `feature/new-tax` | Not yet | Possibly yes |
| `feature/new-tax` | Yes after fix | No longer pending per new evidence |

A passing result on `main` does not prove a feature branch is compatible. Conversely, a feature branch pass does not substitute for evidence needed on a release branch.

## 3. What are WIP Pacts?

**WIP Pacts** is a mechanism allowing the provider verifier to automatically include newly developing Pacts—typically filtered by a configured date threshold—in addition to Pacts picked by normal consumer version selectors.

The goal is helping providers detect new consumer-branch contracts early. If selectors pick only deployed/released consumer versions, a new Pact from a Checkout pull request would not be in the selected set yet. WIP selection lets the provider try verifying that Pact before the consumer releases.

Example:

- Checkout creates branch `feature/new-checkout-flow`.
- Consumer tests publish a new Pact to the Broker.
- That Checkout version is not yet deployed or released.
- Provider selectors pick only deployed consumer versions.
- If WIP selection is enabled with an appropriate date threshold, provider verification can pull this new Pact for early checks.

WIP is a **Pact selection** rule, not a verdict that the Pact is compatible or deployed.

### 3.1. What does the WIP date mean?

A WIP configuration typically takes a date cutoff, e.g.:

~~~text
includeWipPactsSince = 2026-12-01
~~~

General meaning: allow the provider verifier to include Pacts meeting WIP criteria determined by the Broker since that date.

This cutoff:

- Is a time filter for WIP selection.
- Is not a Pact expiration date.
- Is not a branch merge date.
- Does not prove the consumer released or deployed.
- Does not guarantee older Pacts were all verified.
- Must be understood according to the Broker's publication timestamp metadata, not guessed from commit timestamps.

Exact option names and date formats differ across verifier integrations. Always consult the documentation for your actual Pact Broker and provider verifier versions.

### 3.2. WIP does not mean the Git branch is marked WIP

A Pact can be selected as WIP even if the team never puts `WIP` labels in Git, Jira, or pull requests.

WIP in Pact Broker is the name of the Pact-selection feature. It does not read task status, detect draft pull requests, or mean code is uncommitted.

Likewise, a Pact from a branch named `feature/...` is not automatically selected merely because the branch name contains `feature`. Selection depends on Broker metadata, selectors, WIP policy, and publication timing.

## 4. Distinguishing the two axes: Pending and WIP

| Question | Pending Pacts | WIP Pacts |
| --- | --- | --- |
| Primary purpose | Controls how failures impact the provider build | Adds newly developing Pacts to verification scope |
| Question answered | Has this Pact passed verification on this provider branch yet? | Which new Pacts should be tried early? |
| Branch dependency | Yes, evaluated per provider branch | Typically involves consumer branch/version metadata and provider context |
| Time factor | Not primarily a time filter | Uses a WIP date cutoff |
| Direct effect | Can keep pending failures from failing the build | Causes new Pacts to be selected and run |
| Proves compatibility? | No | No |
| Replaces consumer selectors? | No | No; supplements the selected set |
| Replaces `can-i-deploy`? | No | No |

An accurate mental flow:

1. Consumer selectors pick the consumer versions the provider must protect.
2. WIP selection optionally adds newly developing Pacts.
3. The provider verifier executes all selected interactions.
4. Pending logic determines which failures belong to Pacts not yet successfully verified on the provider branch and handles them under pending policy.
5. Results are still recorded for team visibility and tracking.

### 4.1. WIP and Pending can apply at the same time

A Pact pulled into verification by WIP selection can simultaneously be pending on the provider branch if that branch lacks prior passing verification.

The two concepts are not mutually exclusive:

- WIP explains why the Pact was included in the run.
- Pending explains why a failure of that Pact can be treated differently from a failure of a previously verified Pact.

Do not label a Pact WIP and assume it is always exempt from failing builds. Nor should you see pending status and assume the Pact came from WIP; it may come from ordinary consumer version selectors.

## 5. Timeline example

Suppose Pricing provider branch `main` verifies Checkout's Pacts.

| Time | Event | Meaning |
| --- | --- | --- |
| Day 1 | Checkout version `2.7.0` publishes Pact | New Pact appears on Broker |
| Day 2 | Pricing `main` verifies Pact and PASSES | Passing verification exists on `main` |
| Day 5 | Checkout version `2.8.0` publishes Pact with new interaction | New Pact may be pending on `main` |
| Day 5 | Pricing `main` runs WIP selection | New Pact may be selected early |
| Day 5 | Verification of new Pact FAILS | Outcome is failure; if marked pending, may not block build |
| Day 7 | Pricing adds implementation and verification PASSES | Pact verified successfully on `main` |
| Day 10 | Pricing accidentally breaks the new interaction | Failure after passing verification can block the build |

This timeline shows pending is not a mechanism to ignore tests forever. It creates a buffer when new contracts appear so providers can adopt changes without breaking every provider build immediately.

### 5.1. Example with multiple provider branches

| Consumer Pact | Provider `main` | Provider `feature/pricing-v2` |
| --- | --- | --- |
| Checkout `2.7.0` | Verified PASS | Unverified, may be pending |
| Checkout `2.8.0` | Pending failure | Pending failure |
| Checkout `2.8.0` after provider fix | PASS | Not re-run yet |
| Checkout `2.8.0` after feature branch fix | PASS on `main` | PASS on `feature/pricing-v2` |

Never copy `main`'s verification state onto a feature branch. Publish results for the exact provider version and branch that ran the tests.

## 6. Consumer version selectors remain the foundation

WIP does not replace selecting consumer versions actually using the provider.

A provider must verify consumer versions relevant to deployment environments, such as:

- Versions deployed in production.
- Versions released and still supported.
- Latest versions on key consumer branches.
- Explicit versions selected by release policy.

WIP selection supplements with new Pacts for early feedback. If a team relies solely on WIP without selecting deployed/released consumers, the provider can miss contracts of applications currently running in production.

### 6.1. Distinguishing selectors from WIP date

| Configuration | Role |
| --- | --- |
| Consumer version selectors | Select consumer versions to protect by status/branch/version |
| WIP date | Supplement with new Pacts per WIP policy |
| Provider branch | Identify which provider branch is under verification |
| Pending enabled | Enable pending-failure handling per feature and verifier |
| Provider version | Attach verification results to the exact provider build tested |

If a deployed consumer version has a Pact older than the WIP date, selectors still pick it. The WIP date must never act as the sole filter for all provider verification.

### 6.2. Example selected Pact set

Suppose Checkout has versions:

- `2.6.0` deployed in production.
- `2.7.0` released to staging.
- `2.8.0` developing on a feature branch.
- `2.9.0` a Pact just published from another experiment.

Provider policy may:

1. Select `2.6.0` because it is deployed.
2. Select `2.7.0` because it is released and relevant.
3. Add `2.8.0` via WIP if within the time window and matching rules.
4. Optionally skip `2.9.0` if outside selectors and WIP policy.

Exact policy depends on branch, version metadata, selectors, and Broker. Do not conclude a Pact was ignored merely because it is undeployed; inspect actual selectors and WIP selection.

## 7. Configuring provider branch, pending, and WIP

Provider verification needs complete metadata so the Broker computes state accurately:

- Provider name.
- Immutable provider version, usually tied to commit/build.
- Provider branch.
- Consumer version selectors.
- Pending feature flag if supported by verifier/Broker.
- WIP date if early inclusion of new Pacts is desired.
- Broker URL and credentials.
- Verification results published back to the Broker.

### 7.1. Conceptual configuration example

An illustrative configuration—not a copy-paste config file for every verifier:

~~~yaml
providerVerification:
  providerName: pricing-service
  providerVersion: BUILD_COMMIT_SHA
  providerBranch: main
  enablePendingPacts: true
  includeWipPactsSince: "2026-12-01"
  consumerVersionSelectors:
    - deployedOrReleased: true
~~~

These property names explain intent. Real option names vary across Pact JVM, Ruby verifier, CLI, Maven/Gradle plugins, and integration versions.

Never invent a YAML key assuming the verifier understands it. Map each intent to the exact option supported by your version's docs.

### 7.2. Provider branch must be the branch being built

Suppose the provider pipeline runs branch:

~~~text
feature/pricing-rounding
~~~

yet the verifier publishes metadata:

~~~text
providerBranch = main
~~~

The Broker attributes results to the wrong branch context. That skews pending status calculations and causes confusion in the Broker UI.

Pull the branch name from the exact job's CI environment. Never hardcode `main` across all builds if pipelines run feature or release branches.

### 7.3. Provider version must be immutable

Provider version should be a commit SHA or a build identifier never reused for different source code. If multiple commits share one version, verification results lose traceability or overwrite details teams need to distinguish.

Attach results to:

- Provider version.
- Provider branch.
- Commit SHA.
- Build URL or CI run ID.
- Verifier/tool version.
- Verified consumer Pact set.

## 8. Why do pending failures not block the build?

Pending Pacts exist so providers can receive new Pacts without turning every developing consumer change into an immediate provider build breakage.

For instance, Checkout adds an interaction for applying discount coupons. Pricing has not yet implemented the new endpoint or response field. Provider verification failing is useful feedback: it reveals the new contract is not yet fulfilled.

If that Pact is pending and the provider verifier is configured properly, the pipeline can:

- Record the interaction failure.
- Mark the result as a pending failure.
- Allow the provider build to proceed per pending policy.
- Keep the failure visible so the provider team knows to support the consumer.

This supports parallel development. Checkout can author contracts ahead of time while Pricing schedules implementation, with failures remaining visible in the Broker.

### 8.1. Pending failures must not become "false green"

A dashboard or log may show the provider build PASSED because no non-pending failure blocked the build. Yet verification details still contain pending failures.

Teams must distinguish:

| Displayed outcome | How to interpret |
| --- | --- |
| Verification PASS | Provider satisfies all verified interactions |
| Verification FAIL, Pact pending | Interaction failed yet pending policy may avoid blocking build |
| Provider build PASS with pending failures | Build allowed to proceed; unfulfilled contract still exists |
| Provider build FAIL with non-pending failure | A previously verified or non-pending Pact failed |
| No Pacts to verify | No Pacts selected; does not mean provider is compatible with all consumers |

Looking solely at the CI exit code without reading reports hides failing new contracts.

### 8.2. Pending is not a mechanism to skip assertions

The verifier still runs interactions. Pending does not mean:

- Skipping test bodies.
- Skipping provider states.
- Skipping saving results.
- Automatically marking PASS.
- Deleting Pacts from the Broker.
- Disabling compatibility checks.

It alters how certain failures affect the build gate, not consumer expectations.

## 9. Why does a WIP Pact fail to appear?

A new Pact can go unselected for several reasons:

1. Pact has not been published to the Broker.
2. Consumer version metadata lacks expected branch or timestamp.
3. Pact falls outside the WIP date window.
4. WIP option was not passed to the verifier.
5. Provider verifier version does not support the option used.
6. Consumer selectors and WIP policy are misconfigured.
7. Broker lacks permission to access the Pact/consumer version.
8. Pact already passed verification or no longer meets WIP criteria under policy.
9. Wrong provider name or pacticipant identity.
10. Pipeline points to a different Broker URL/environment than where the consumer published.

Do not react by pushing the WIP date way back immediately. First confirm the Pact exists and inspect its published metadata.

### 9.1. Ordered check

| Step | Question | Evidence |
| --- | --- | --- |
| 1 | Does the Pact exist in the Broker? | Pacticipant/version and Pact details |
| 2 | Is the consumer branch right? | Branch metadata on the version |
| 3 | When was the Pact published? | Publication timestamp |
| 4 | Does the WIP date cover the Pact? | Compare timestamp against configured cutoff |
| 5 | Did the verifier receive the WIP option? | Effective configuration/command log |
| 6 | Is the provider branch right? | CI branch metadata and Broker verification |
| 7 | Did the Broker return the Pact for this run? | Verifier selection log or request diagnostics |
| 8 | Did the test actually run? | Verification report and interaction count |

## 10. Why does a Pact remain pending after the provider fixed it?

Possible causes:

- Passing verification ran locally yet never published results to the Broker.
- Results published under a different provider version.
- Provider branch was omitted or sent wrongly.
- Provider verification ran against a different Broker.
- A newer Pact has different content/version than the one that passed.
- Verification result attached to the wrong consumer version.
- Result publication job failed or was skipped.
- Team is viewing the wrong branch or pacticipant.

### 10.1. Check the exact version/branch chain

Reconcile the full tuple:

~~~text
Consumer: checkout
Consumer version: 2.8.0
Consumer branch: feature/new-checkout-flow
Pact published: timestamp + revision
Provider: pricing-service
Provider version: commit SHA of verification job
Provider branch: main
Verification result: success/failure + timestamp
~~~

Do not check only the Pact filename or provider name. A passing verification for consumer `2.7.0` does not clear pending status for Pact `2.8.0` when Pact content/identity differs.

### 10.2. Confirm the result was published

The provider verifier passing locally is not enough for the Broker to update state. Confirm the publish step:

- Valid Broker credentials with required permissions.
- Verification result publishing enabled.
- Provider version and branch metadata accurate.
- Request hit the right Broker.
- Broker response confirmed recording the result.
- Broker UI/API displays the matching verification result.

If the publish step fails, never mark a Pact verified based solely on local test reports.

## 11. Why does a build still fail even when a Pact is pending?

Pending is not a guarantee every Pact-related error is ignored. Check:

- Is the pending feature enabled in the verifier?
- Is the provider branch being passed?
- Does the Broker actually classify that Pact as pending for that branch?
- Did the failure come from a different Pact?
- Are generated tests, unit tests, or non-Pact integration tests failing?
- Are there multiple verifier jobs where one lacks pending configuration?
- Does the plugin/verifier version support the pending feature?
- Does CI enforce a separate exit code or quality gate outside the verifier?

A build can contain a pending failure yet still fail due to another non-pending Pact or a unit test. Read every failure in logs instead of guessing from a summary line.

### 11.1. Pending can differ across provider branches

A Pact being pending on a feature branch does not mean it is pending on `main`. If provider `main` previously verified it successfully, a subsequent failure can block `main` even while a feature branch is still adopting the Pact.

Therefore, inspect provider branch inside each verification result rather than checking a generic pending label on an overview screen.

## 12. WIP date too broad or too narrow

The WIP date is a selection policy. Picking it poorly either makes provider verification miss feedback or drags down builds.

### 12.1. Cutoff too close to the present

If the window covers only the last few hours:

- Consumer branches publishing Pacts yesterday may go unselected.
- New Pacts from active development branches may be missed.
- Provider sees only Pacts picked by normal selectors.

### 12.2. Cutoff too far in the past

If the window spans too far back:

- Many old experimental Pacts get pulled in.
- Provider builds take much longer.
- Teams receive irrelevant pending failures.
- It becomes hard to separate new contracts needing coordination from abandoned Pacts.

### 12.3. Match policy to team cadence

Examples:

- Teams deploying multiple times daily may pick a short WIP window covering typical pull-request lifetimes.
- Teams releasing weekly may need a wider window.
- Branches lasting months need explicit consumer selectors or cleanup policies; do not expect WIP dates to solve everything.

Review the cutoff periodically alongside Pact publication frequency and feature-branch longevity.

## 13. Pending debt: new Pacts failing for too long

Pending helps providers adopt new contracts, yet lingering pending failures signal incomplete cross-team coordination.

A growing pending backlog can indicate:

- Consumers publishing contracts far before providers are ready.
- Providers ignoring WIP failures.
- Consumer branches living too long.
- Provider selectors missing key consumer versions.
- Experimental contracts created without cleanup.
- Provider branches publishing wrong metadata so status never clears.
- Teams misreading green builds as passing contracts.

### 13.1. Workflow to resolve a pending Pact

1. Identify consumer, version, branch, and failing interaction.
2. See whether WIP or a selector pulled the Pact into verification.
3. Identify the run's provider branch and provider version.
4. Classify the failure: provider unimplemented, wrong contract, wrong fixture/state, or verifier configuration.
5. Assign an owner and target resolution time.
6. Update provider implementation or coordinate contract adjustments.
7. Re-run provider verification.
8. Confirm the passing result was published.
9. Verify the Pact is no longer pending on protected provider branches.
10. If a Pact is obsolete, retire the branch/version per lifecycle policy; never delete evidence just to turn dashboards green.

### 13.2. Do not let pending become a dumping ground for failures

Pending failures should be treated as active work items. If all new Pacts stay pending indefinitely, provider teams lose early warnings about consumer changes and release risk.

Assign ownership between consumer/provider teams and track pending failures by age, branch, and impact.

## 14. Distinguishing pending/WIP from can-i-deploy

Pending/WIP are features governing provider verification and Pact selection. **`can-i-deploy`** is a compatibility decision for deploying a consumer/provider version into an environment based on Broker evidence and deployment state.

They answer different questions:

| Tool/concept | Question |
| --- | --- |
| Consumer version selectors | Which consumer versions must the provider verify? |
| WIP Pacts | Which newly developing Pacts should be pulled in early? |
| Pending Pacts | How should failures of Pacts not yet verified on this provider branch be handled? |
| Verification result | Does a provider version satisfy a specific Pact? |
| `can-i-deploy` | Is the candidate version compatible with relevant versions in the target environment? |
| `record-deployment` | Which version was actually deployed into the environment? |

A pending failure is not permission to deploy. A selected WIP Pact does not mean the consumer version was released. Before deploying, still run environment-targeted compatibility checks and record deployment after rollout succeeds.

### 14.1. Never drop deployed consumers from selectors to reduce failures

If a provider build fails because of a deployed consumer version, the fix is not dropping that version from selectors to turn CI green. Fix the contract incompatibility or plan a compatible rollout.

Pending/WIP support parallel development, yet must never hide risk against live versions.

## 15. Procedure for reading Broker UI and verification logs

When a status looks off, inspect details in consistent order.

### 15.1. In Pact Broker

Check:

- Consumer pacticipant name.
- Consumer version and branch.
- Pact publication timestamp.
- Provider pacticipant name.
- Provider version and branch.
- Verification status/result and timestamp.
- Pact content/revision being viewed.
- Consumer versions/branches selected by provider selectors.
- Pending indicators if displayed by your Broker UI/version.

Do not rely solely on colors or a single summary badge. Open interaction failure details and verify exact consumer/provider versions.

### 15.2. In provider verifier logs

Look for:

- Broker URL/environment.
- Provider name/version/branch.
- Passed consumer version selectors.
- Whether the WIP date option was recognized.
- Whether the pending option was enabled.
- Count of Pacts loaded/selected.
- Corresponding consumer versions/branches.
- Which interactions passed/failed.
- Which Pacts were treated as pending.
- Whether verification results were published.

If logs omit Pact selection details, enable appropriate diagnostic logging for your verifier version. Never deduce verified Pact counts from files in a local folder.

### 15.3. In CI jobs

Cross-check:

- CI branch name against sent provider branch.
- Commit SHA against provider version.
- Job executing the right profile/command.
- Secrets and Broker URL.
- Test report and exit code.
- Verification publish step.
- `can-i-deploy` step if the pipeline enforces a release gate.

A provider build may run several jobs: unit tests, provider verification, result publication, and deployment checks. Identify which job produced the status you are inspecting.

## 16. Common scenario walkthroughs

### Scenario A: WIP Pact fails yet provider build still PASSES

**Symptom:** Checkout just published a Pact for a new feature. Pricing's build pulls it via WIP and the interaction fails. Provider CI stays green.

**Accurate interpretation:** The Pact ran and failed; if pending and pending mode is enabled, the failure may not block the build. The provider team still must inspect the pending failure.

**How to handle:** Open verification details, identify the failing interaction, assign an owner, and re-run once the provider supports the contract.

### Scenario B: WIP Pact fails to appear in provider verification

**Symptom:** Consumer publishes a new Pact yet provider job runs only deployed consumer versions.

**Possible causes:** WIP option not passed, date window too narrow, missing consumer branch metadata, or verifier version lacks support for the configuration used.

**How to handle:** Verify Pact on Broker, publication timestamp, branch metadata, and effective verifier options; then re-run with appropriate WIP policy.

### Scenario C: Pact pending on feature branch yet not pending on main

**Symptom:** The same consumer Pact shows different status when Pricing runs on two branches.

**Accurate interpretation:** Pending is computed in the context of the provider branch. `main` may already have passed verification while the feature branch lacks that evidence.

**How to handle:** Inspect provider branch inside each verification result and ensure pipelines pass accurate branches.

### Scenario D: Pact PASSED locally yet Broker still shows pending

**Symptom:** Developer runs tests and passes, yet Broker status does not change.

**Possible causes:** Results not published, wrong Broker URL, missing provider branch/version, or published against a different Pact version.

**How to handle:** Inspect publish step and confirm the Broker stored verification results for the exact consumer Pact, provider version, and branch.

### Scenario E: Provider build fails even though Pact is thought to be pending

**Symptom:** Team expects a new Pact to be pending so the build should stay green, yet CI turns red.

**Possible causes:** Pending feature disabled, wrong provider branch, Pact not pending per Broker, a different non-pending Pact failed, or another test suite failed.

**How to handle:** Analyze every failure in logs; never disable provider verification entirely to work around one status.

### Scenario F: Provider build green yet can-i-deploy fails

**Symptom:** Provider verification did not block the build due to pending failures, yet release compatibility check fails.

**Accurate interpretation:** Both steps guard different goals. Provider builds can continue for developing new contracts; `can-i-deploy` must still protect versions tied to the environment.

**How to handle:** Identify deployed/released consumer/provider versions and resolve incompatibilities before rollout.

## 17. Safe configuration checklist

### Broker and identity

- [ ] Provider name matches the registered pacticipant.
- [ ] Provider version is an immutable build/commit identity.
- [ ] Provider branch reflects the actual branch being built.
- [ ] Consumer branch/version metadata is published completely.
- [ ] Provider verifier uses the right Broker URL and credentials.

### Selection

- [ ] Consumer selectors cover deployed/released versions requiring protection.
- [ ] WIP selection is enabled if early verification of new Pacts is desired.
- [ ] WIP date aligns with team development cadence.
- [ ] Confirmed verifier version supports the WIP option.
- [ ] Logs show which Pacts were selected and why.
- [ ] WIP is not replacing selectors for production consumers.

### Pending behavior

- [ ] Pending feature is enabled intentionally.
- [ ] Provider branch is passed so the Broker computes state properly.
- [ ] Team understands a pending failure is still a verification failure.
- [ ] Pending failures are tracked with clear owners.
- [ ] Passing verifications are published to the Broker.
- [ ] Other branches are never assumed verified merely because `main` PASSED.

### Release safety

- [ ] Provider verification runs against the real implementation.
- [ ] Deployed consumer versions are never excluded from compatibility policy.
- [ ] `can-i-deploy` runs for the target environment.
- [ ] Deployment records are written only after deployment succeeds.
- [ ] CI logs retain provider version, branch, and verification details.

## 18. Hands-on exercise

You have consumer Checkout and provider Pricing. Pact Broker stores Checkout versions across `main` and feature branches.

### Part A — Understanding states

1. Publish a new Pact from a Checkout feature branch.
2. Confirm the Pact appears in the Broker with exact consumer version and branch.
3. Run provider verification on Pricing `main`.
4. Intentionally cause one interaction to fail.
5. Observe pending behavior and distinguish verification failure from build result.
6. Fix the provider so the interaction PASSES and publish the verification result.
7. Run the same Pact on a Pricing feature branch that has never verified it successfully.
8. Compare pending states across the two provider branches.

### Part B — WIP selection

9. Configure the WIP date in your provider verifier version.
10. Run verification with consumer selectors picking only deployed/released versions.
11. Confirm the new feature-branch Pact is added if meeting WIP conditions.
12. Narrow the date window and observe which Pacts drop out of selection.
13. Widen the date window and observe effects on Pact count and verification time.
14. Confirm whether the verifier recognized the WIP option in logs.

### Part C — Release gate

15. Publish provider verification results with accurate provider version and branch.
16. Confirm the pending Pact ceases to be pending after passing verification per Broker behavior.
17. Intentionally break a previously verified interaction and observe whether failure blocks the build.
18. Run `can-i-deploy` for consumer/provider versions targeting staging.
19. Compare a pending failure against a `can-i-deploy` failure.
20. Record deployment only after rollout succeeds.

**Passing criteria:** accurately explain WIP as selection and pending as provider-branch failure policy/status; read real results in the Broker; never treat pending failure as pass; never omit deployed consumer versions; and keep `can-i-deploy` as the release gate.

## 19. Quick troubleshooting

| Symptom | Common misconception | Right check |
| --- | --- | --- |
| Build green yet pending failures exist | Thinking the Pact passed | Read verification details; pending failure is still failure |
| New Pact not verified | Thinking all new Pacts are automatically WIP | Check WIP option, date, and metadata |
| Pact is WIP so surely won't fail build | Equating WIP with pending | Verify pending classification and verifier policy |
| Pending identical on main and feature | Thinking pending is a global state | Compare provider branch |
| Local PASS yet Broker still pending | Thinking local test updates Broker automatically | Confirm verification result publication |
| Old Pact stays pending | Thinking fixing provider code alone suffices | Confirm passing result for exact Pact/version/branch |
| Provider build fails despite pending | Thinking pending exempts all failures | Check which Pact failed and whether pending is enabled |
| `can-i-deploy` fails after provider build PASS | Thinking the two results contradict | Distinguish provider build policy from environment compatibility |
| WIP selects too many Pacts | Thinking wider is always safer | Tune date window and selectors to cadence |
| WIP misses new branch Pact | Thinking branch name alone suffices | Check branch metadata and publication timestamp |
| Pact selected yet no interaction results | Thinking selection means verification finished | Inspect verifier logs, test reports, and timeouts |
| Verification result on wrong branch | Thinking Broker guesses the branch | Pass exact provider branch from CI |

## Summary

**Pending and WIP solve two distinct problems in Pact Broker.** WIP Pacts supplement provider verification with newly developing Pacts so providers detect consumer-branch changes earlier. Pending Pacts classify Pacts lacking a passing verification on the provider branch and can allow pending failures not to block provider builds when configured properly. A pending failure is still a failure; a selected WIP Pact does not automatically prove compatibility. Keep consumer selectors covering deployed/released versions, pass accurate provider branch/version, read verifier logs, and publish results to the Broker. Finally, use `can-i-deploy` for environment deployment decisions; never substitute pending or WIP status for release gates.
