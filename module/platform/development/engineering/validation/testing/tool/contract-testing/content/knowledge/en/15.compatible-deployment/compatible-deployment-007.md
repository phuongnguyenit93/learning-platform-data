# Distinguishing Deployment and Release with Multiple Supported Versions

## 1. Objectives and Problem Statement

In Java/Spring systems with many microservices, a single service may run multiple versions simultaneously. During rolling or canary deployments, old and new instances receive traffic concurrently for a period. With mobile apps, desktop agents, or external partners, a released consumer version may continue being used for months even after the backend deploys newer versions. Therefore, the question **“has the new version been deployed?”** is insufficient to determine **“which versions still need to be supported?”**.

In contract testing management, we must distinguish:

- **Deployment:** an application version put into execution in a specific environment, e.g., checkout-service 4.8.1 running in production.
- **Release:** a version distributed or made available for use per product workflow, e.g., mobile app 4.9.0 released to users, even without a corresponding backend deployment.
- **Supported version:** a version for which the organization still commits compatibility or must keep functioning under product/operational policy.

These three concepts are related yet not synonymous. A version may be released without every user having updated; a deployed version may be in canary; an old version may remain supported because customers have not upgraded. **Pact Broker must be kept updated with accurate deployment/release data so `can-i-deploy` and consumer version selectors evaluate real compatibility scope.**

This lesson belongs to the **Compatible Deployment** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module practices Java/Spring contract testing using Pact, Pact Broker, and Spring Cloud Contract, covering consumer interactions, provider verification, version management, data isolation, breaking change detection, and CI/CD. This lesson focuses on **distinguishing deployment and release when multiple versions remain supported**, then translating that distinction into compatibility policy.

After this lesson, you will be able to:

1. Distinguish application version, deployment, release, and supported version.
2. Explain why multiple consumer versions can operate simultaneously or remain supported.
3. Record deployments/releases at the proper time in Pact Broker.
4. Use Pact verification and `can-i-deploy` to protect relevant versions before deploying a provider.
5. Design rollouts, rollbacks, and deprecation when a provider needs to change a contract.
6. Identify faulty lifecycle data causing false-green CI or unnecessary deploy blocks.
7. Build CI/CD workflows with clear versions and environments for Java/Spring services.

## 2. Four Concepts That Must Not Be Used Interchangeably

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Application version** | Which build/commit/release of the application is this? | checkout-service 4.8.1 or commit a13f... |
| **Deployment** | Which version was put into execution in which environment? | inventory-service 7.2.0 deployed to production. |
| **Release** | Which version was distributed/made available for use? | Android app 4.9.0 released to users. |
| **Supported version** | Which versions still fall within the compatibility scope the team commits to? | Mobile 4.6, 4.7, 4.8 remain supported by backend. |

**Deployment is an environment-bound event.** A version can be deployed to staging, then production; or rolled out via canary before fully replacing old instances.

**Release is a distribution state in the product lifecycle.** In many systems, releasing does not equal deploying a service to a cluster. A mobile app released through an app store continues running on user devices while the backend deploys independently many times. An SDK or desktop client distributed to customers likewise has its own release lifecycle.

**Supported version is an organizational policy.** Pact Broker can store deployment/release records and select versions based on them, yet does not inherently know whether the company's support commitment is N-1, N-2, or 18 months. Teams must define that policy and update lifecycle data accordingly.

## 3. Example: New Backend Yet Old Consumers Still Active

Suppose checkout-service has multiple versions:

| Consumer version | Status | Usage |
| --- | --- | --- |
| 4.6.0 | Released, some devices/customers still using it | Still calls GET stock v1. |
| 4.7.2 | Deployed in production | Calls GET stock and parses error responses with old schema. |
| 4.8.0 | Released, rolling out to groups | Adds POST reservation. |
| 4.9.0 | Main branch, unreleased | Developing new reservation flow. |

Inventory-service plans to release provider version 7.2.0 and drop the `legacyStockLabel` field. Even though checkout 4.9.0 on main does not use this field, checkout 4.6.0 or 4.7.2 may still need it.

If provider CI verifies only checkout's latest pact, it might report PASS and deploy 7.2.0. Old running consumers will fail after deployment.

**Root cause is improperly narrowed compatibility scope.** A consumer version no longer on the main branch can still be deployed, released, or within its support window.

### State Map

~~~text
checkout 4.6.0  -- released, still has users
checkout 4.7.2  -- deployed production
checkout 4.8.0  -- released, gradual rollout
checkout 4.9.0  -- main branch, unreleased

                 |
                 v
          inventory-service 7.2.0
          must preserve contracts of
          relevant consumer versions
~~~

## 4. One Version Can Have Multiple States Over Time

Never model an application's lifecycle as a single label such as `latest`, `production`, or `released`. A version can pass through multiple events:

~~~text
Build
  |
  v
Publish pact (if consumer)
  |
  v
Verify compatibility
  |
  v
Deploy staging
  |
  v
Release to users / rollout
  |
  v
Deploy production
  |
  v
Replace old version
  |
  v
End of support / retire
~~~

The exact path depends on the product. For backend services, release and deployment may happen nearly simultaneously. For mobile apps, releasing to stores comes first while users upgrade over weeks; backend deployments cannot assume all clients switched versions. For SDKs, versions are published for other teams, while consuming apps deploy later.

**Pact Broker does not infer this entire chain from Git tags.** CI/CD or release automation must record the lifecycle events teams use as the basis for compatibility.

## 5. Deployment in Pact Broker

A deployment record states that **a pacticipant version was deployed into an environment**. Example:

~~~bash
# Record after checkout-service 4.7.2 succeeds deploying to production.
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version 4.7.2 \
  --environment production
~~~

Meaning:

- **pacticipant:** application name published to the Broker.
- **version:** deployed version; must match the version used when publishing the pact.
- **environment:** target environment managed by the Broker, e.g., production or staging.

**Record only after deployment genuinely succeeds.** If recorded before rollout finishes, the Broker may treat the version as deployed before the app actually serves traffic. If deployment fails yet gets recorded anyway, lifecycle data becomes wrong.

### Deployment Does Not Necessarily Replace All Old Versions Immediately

During rolling deployments, a period may exist with:

~~~text
production:
  checkout 4.7.2 -> subset of instances
  checkout 4.8.0 -> subset of instances
~~~

Or in canary:

~~~text
production:
  95% traffic -> checkout 4.7.2
   5% traffic -> checkout 4.8.0
~~~

If both versions serve traffic, both may need consideration under compatibility policy. How the Broker stores/displays deployment records depends on workflow and how the organization updates environments. Do not assume recording a new version automatically ends support for old versions if rollout still sends traffic to old instances.

## 6. Release in Pact Broker

A release record shows that a version was **distributed/made available** under a lifecycle chosen by the organization. It is useful when release state cannot be fully represented by a deployment record.

Example for a mobile app:

~~~bash
# Record mobile client 4.9.0 has been released.
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version 4.9.0 \
  --environment production
~~~

The illustrative command above must match your Pact Broker CLI version and project environment conventions. The important meaning is that **a release record does not assert every device installed that version**. It states that the version was distributed into the recorded environment/lifecycle scope.

### When Does Release Differ from Deployment?

| Situation | Release | Deployment |
| --- | --- | --- |
| Mobile app published on store | Can record release when app version ships | No corresponding backend deployment per device. |
| SDK published to artifact repository | Version released for other teams to consume | Apps using the SDK deploy independently. |
| Backend service deployed directly | Organization may treat release and deployment as simultaneous | Version placed into cluster/environment. |
| Feature flag enabled for user cohort | May be treated as capability release per policy | Backend may have been deployed earlier. |

Not every workflow needs both records. If release and deployment are always the same event in a product, teams can choose a consistent recording approach. If release has distinct meaning, record both clearly so the Broker reflects the real lifecycle.

## 7. Supported Version Is Policy, Not an Auto-Inferred State

A team might define:

- Backend supports the **last two major API versions**.
- Mobile app supports versions released within the **last 12 months**.
- SDK supports the last two minor versions.
- Partner integrations must be supported through contract expiration.
- Old consumers are excluded from scope only after notice and migration confirmation.

This is **support policy**. The Broker supplies deployment/release data and pact verifications to enforce policy, yet does not inherently know these business durations or commitments.

### Three Questions to Determine Whether a Version Remains Supported

1. **Is it currently running/in use?** Do deployment or release records reflect that?
2. **Is it still within its support window?** Does product/support policy specify an end date?
3. **Must the provider preserve compatibility?** Are any consumer pacts or integration obligations still active?

A version not deployed for a long time yet still used by customers may still require support. Conversely, a previously released version past end-of-support with no users remaining can leave policy scope after an explicit retirement workflow.

## 8. Selecting Consumer Versions by Deployed or Released

When provider verification uses a consumer version selector like `deployedOrReleased`, Pact Broker can select consumer versions recorded as deployed/released per the lifecycle data it holds. This keeps the provider from checking only the main branch and preserves compatibility with consumer versions already put into service.

Example:

~~~text
checkout-mobile:
  4.6.0 -> released production
  4.7.0 -> released production
  4.8.0 -> main branch, unreleased

inventory-service provider CI:
  mainBranch
  deployedOrReleased
~~~

The selected set can include:

- Consumer version 4.8.0 from the main branch.
- Consumer versions 4.6.0 and 4.7.0 recorded as released.

This protects both **new development direction** and **distributed versions**.

**Caution:** `deployedOrReleased` is a selector based on Broker deployment/release data; do not assume it means “only versions running in production” without explicit environment/policy bounds. If you need a decision for production, combine an appropriate selector policy with environment data and `can-i-deploy` targeting production.

## 9. Why Must Multiple Consumer Versions Be Verified?

One provider API may be used by multiple consumers simultaneously:

~~~text
inventory-service
  ^          ^             ^
  |          |             |
checkout   mobile       warehouse-ui
4.7.2      4.6.0         2.3.1
4.8.0      4.7.0         2.4.0
~~~

Consumer versions can depend on different contracts:

| Consumer version | Dependency |
| --- | --- |
| checkout 4.7.2 | Response includes `legacyStockLabel`. |
| checkout 4.8.0 | No longer uses `legacyStockLabel`, calls POST reservation. |
| mobile 4.6.0 | Uses status 200 and integer `available` field. |
| mobile 4.7.0 | Adds 409 handling and `backorder` field. |
| warehouse-ui 2.3.1 | Uses `warehouseName` in response. |

A new provider is compatible only if it satisfies **the set of consumer versions the organization still commits to supporting**. Checkout's main branch dropping an old field does not mean mobile or warehouse-ui dropped it too.

### You Do Not Always Need to Support Every Historical Version

Supporting everything indefinitely hinders provider evolution. Teams need a **support window** and deprecation process:

1. Identify deployed/released versions.
2. Identify versions still inside the support window.
3. Notify consumers and set an end-of-support deadline.
4. Track migrations and deployment records.
5. Remove old contracts from policy only once support obligations end.

Selectors do not replace this product decision; they translate the decision into a verifiable pact set.

## 10. How Does `can-i-deploy` View Deployments and Releases?

`can-i-deploy` answers whether a version planned for deployment has compatibility evidence with relevant versions in an environment, based on pacts and verification results stored on the Broker.

Example:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version 7.2.0 \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

This command illustrates the gate before deploying inventory-service 7.2.0 to production. The Broker needs to know relevant consumer/provider versions deployed/released in that environment and have matching verification results.

**`can-i-deploy` does not run provider tests itself.** It queries published data. If provider verification has not run, compatibility results may be missing. If deployment records are wrong, the answer may also fail to reflect reality.

### Distinguishing Three Actions

| Action | Effect |
| --- | --- |
| `pact-broker publish` | Publishes pacts generated by a consumer version. |
| Provider verification + publish result | Records whether a provider version satisfied a pact. |
| `pact-broker can-i-deploy` | Evaluates deployability of a version into an environment based on Broker data. |

You cannot replace publishing verification with `record-deployment`. Recording deployment only notes that a version was placed into an environment; it does not prove compatibility.

## 11. Rollout Example with Multiple Consumer Versions

Suppose checkout-mobile 4.6 and 4.7 both remain supported:

~~~text
checkout-mobile 4.6  ---\
                        +--> inventory-service
checkout-mobile 4.7  ---/
~~~

Inventory 7.2 wants to change to:

~~~json
{
  "sku": "SKU-123",
  "available": "7"
}
~~~

In the old contract, `available` is an integer. Even though 7.2 still returns status 200 and valid JSON, it changed the type from number to string.

A safe deployment process:

1. Consumer versions 4.6/4.7 published pacts under their separate versions.
2. Provider CI selects pacts of deployed/released versions and main branch.
3. Inventory 7.2 runs provider verification.
4. The integer matcher in 4.6/4.7 pacts catches the mismatch.
5. Provider fixes serialization or coordinates consumer migration before deploying.
6. Only after sufficient provider verification and `can-i-deploy` for production PASSes does the pipeline deploy.
7. Once rollout succeeds, record deployment inventory 7.2.

If 4.6 is past end-of-support, no longer deployed/released per policy, and free of integration obligations, the team can retire that version. **Never delete pacts/records just to make a build green**; evidence must show the version exited support scope.

## 12. Blue-Green, Canary, and Rolling Deployments

Multiple versions can coexist even when a team ships a single release:

### Rolling Deployment

Instances are replaced gradually:

~~~text
T0: provider P1 = 100%
T1: provider P1 = 60%, P2 = 40%
T2: provider P2 = 100%
~~~

At T1, both P1 and P2 serve traffic. P2 must be compatible with contracts active consumers use; requests can hit either version.

### Canary Deployment

~~~text
P1 receives 95% traffic
P2 receives  5% traffic
~~~

Canary tests a new version on a slice of traffic, yet does not make old consumers disappear. If P2 deletes a field consumer C1 needs, the 5% of requests routed to P2 can fail immediately.

### Blue-Green Deployment

Blue and green can run simultaneously; traffic switches from one color to the other. On rollback, the previous version can become active again. Compatibility policy must account for the rollback path too.

**Pact Broker records lifecycle at the pacticipant version and environment level**; it does not measure 95/5 traffic ratios or individual pod states. The deployment system must decide when to record the new version and how to represent still-active old versions during rollout.

## 13. Releases of Mobile Apps and SDKs

This is where release differs most clearly from deployment.

### Mobile App

A mobile app can be released via App Store/Google Play. Users update at their own pace; the backend cannot force all devices to upgrade simultaneously. Version 4.6 can keep calling the API while 4.9 is already out.

### SDK or Library

SDK 3.1.0 can be published to an artifact repository. Various apps integrate that SDK and deploy on their own schedules. Releasing the SDK does not mean every consumer app has deployed the new version.

### Partner Integration

A partner may receive client build 2.8.0 yet deploy it into their system weeks later. During that time, the provider must still adhere to the contract the partner currently uses.

In these cases, **release records can be critical even without a corresponding backend environment deployment record**. Teams must define environments/lifecycles so the Broker accurately reflects the user footprint of distributed versions.

## 14. Provider API Evolution While Multiple Versions Are Supported

Suppose the current API is:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "legacyStockLabel": "In stock"
}
~~~

The new consumer no longer uses `legacyStockLabel`, yet old consumers still need it. An **expand-contract** strategy:

1. **Expand:** provider keeps the old field and adds new fields if needed.
2. **Migrate:** new consumer switches to the new field; publishes new pact version.
3. **Observe:** monitor deployed/released consumer versions and verification results.
4. **Deprecate:** announce upcoming removal of the old field with a deadline.
5. **Contract:** remove the field only once consumers needing it have upgraded/ended support and policy allows.

Never delete a field as soon as one consumer's main branch stops using it. Main branch represents development direction only, not all released clients.

### A Field May Need to Be Kept for Rollback

Even if production currently runs only consumer 4.8, the team might still need to roll back to 4.7 for a window. If the provider already deleted a field 4.7 requires, a consumer rollback could break. Support policy should state the **rollback window** and retain corresponding pact versions in selection policy.

## 15. Recording Lifecycle Events at the Right Time

~~~mermaid
flowchart TD
    A["Build version"] --> B["Publish pact if consumer"]
    B --> C["Provider verification"]
    C --> D["can-i-deploy"]
    D --> E{"Allowed to deploy?"}
    E -->|No| F["Stop rollout"]
    E -->|Yes| G["Deploy to environment"]
    G --> H{"Deployment succeeded?"}
    H -->|No| I["Handle/rollback, do not record new version as success"]
    H -->|Yes| J["record-deployment"]
    J --> K{"Separate release event?"}
    K -->|Yes| L["record-release per policy"]
    K -->|No| M["Track version and support"]
    L --> M
~~~

### Record Deployment After Successful Rollout

~~~bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$INVENTORY_VERSION" \
  --environment production
~~~

### Record Release When Version Is Distributed

~~~bash
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version "$MOBILE_VERSION" \
  --environment production
~~~

Both commands are CI/CD CLI examples; verify syntax and environment conventions against your Pact Broker CLI. Never run `record-deployment` or `record-release` before the actual event occurs.

### What Happens When Deployment Fails?

If `can-i-deploy` PASSes yet rollout fails, never record the version as if deployment succeeded. For partial rollouts, define how your team represents that state; do not assume one record command reflects traffic splits. On rollback, update deployment state using lifecycle operations supported by your Broker/CLI version so data reflects the version actually serving.

## 16. Managing Old Versions: Deprecate, Retire, and End of Support

A version does not automatically drop out of compatibility scope just because a newer one exists. A process is needed:

1. **Announce deprecation:** give notice of fields/APIs/versions nearing end of support.
2. **Set deadline:** end of the support window.
3. **Identify consumers:** find consumer versions with pacts still depending on the old contract.
4. **Track migration:** follow release/deployment records and verifications of newer versions.
5. **Confirm retirement:** verify the old consumer stopped being used or exited support obligations.
6. **Update lifecycle data:** update release/deployment status per Broker mechanisms and organizational process.
7. **Remove old behavior:** only once policy permits.

Never delete deployment/release records arbitrarily just so `deployedOrReleased` stops selecting an old version. Lifecycle data must mirror reality. If a version is still in use, dropping it from selection hides risk instead of solving it.

### Supported Versions Need Not Include All History

An example policy:

~~~text
Mobile:
  support the 3 most recent major versions
  and security fixes for 12 months

Backend:
  support all deployed consumer versions
  and releases still within the support window

Partner:
  support through the integration contract expiration
~~~

This is an internal policy example; Pact Broker does not dictate this rule. Translate it into explicit selectors, environments, release records, and retirement procedures.

## 17. How Do Consumer Version Selectors Relate?

In provider verification, selectors decide which consumer version pacts are downloaded. A policy often combines:

- **mainBranch:** verify consumer versions on the main branch.
- **deployedOrReleased:** verify versions recorded by the Broker as deployed or released.
- **matchingBranch:** verify corresponding consumer branches alongside provider branches in coordinated workflows.
- **Specific branch/tag:** when protecting a release train or particular version line.

Multiple selectors generally form a **union of selected version sets**, not an AND condition forcing every version to be on main, deployed, and on a feature branch simultaneously.

Example:

~~~text
Consumer checkout:
  C1 -> released production
  C2 -> deployed production
  C3 -> main
  C4 -> matching feature branch

Provider CI:
  mainBranch
  deployedOrReleased
  matchingBranch
~~~

The pact set can include C1, C2, C3, and C4 if metadata/versions match and the Broker supports those selectors. This protects multiple lifecycle states, yet **selectors cannot know which versions are business-supported** if teams fail to record accurate data.

## 18. Provider Versions Can Also Coexist

Not only consumers—providers can also have multiple versions running concurrently during deployment:

~~~text
inventory-service:
  7.1.0 -> 40% instances
  7.2.0 -> 60% instances
~~~

During rollout, both provider versions serve requests. A consumer version may send requests to P1 or P2 depending on the load balancer. P2 must be compatible with contracts active consumers use; P1 must maintain behavior while traffic remains.

**Provider version on Pact Broker** should identify the tested code build/commit. It is not a single label for an entire cluster. Deployment records tell which versions entered an environment via recording workflow; a cluster running multiple versions must be reflected by the pipeline/orchestrator and matching lifecycle policy.

### Do Not Merge Two Provider Builds into One Version

If P1 and P2 have different code yet CI publishes verifications under the same provider version string, the Broker cannot distinguish which evidence belongs to which code. Use an immutable commit SHA/build ID for each build tested.

## 19. Blue-Green and Rollback: Compatibility Goes Both Ways

Example:

~~~text
Blue: inventory 7.1.0 serving
Green: inventory 7.2.0 deployed and verified
Switch traffic -> Green
Rollback on incident -> Blue
~~~

If 7.2.0 removed a response field consumer 4.7 needs, green may fail immediately upon traffic switch. If the team rolls consumer back to 4.7 while the provider only supports the new contract, the system breaks in reverse.

A good rollout plan checks:

- Consumer versions serving traffic.
- Consumer versions that could be rolled back to.
- Whether the new provider version is compatible with both.
- Whether old behavior is retained during the rollback window.
- Whether deployment records after switch/rollback reflect the exact environment.

`can-i-deploy` is a gate driven by Broker data; it does not automatically understand rollback strategies if rollback-target versions are omitted from lifecycle/selector policy.

## 20. CI/CD Pipeline Example with Separate Deployment and Release

Suppose mobile consumer build 4.9.0 and backend provider inventory 7.2.0.

### Consumer Pipeline

~~~text
1. Run Pact consumer tests
2. Publish pact with checkout-mobile version 4.9.0 and branch
3. can-i-deploy checkout-mobile 4.9.0 to production
4. Release mobile app to store
5. After release is confirmed, record-release checkout-mobile 4.9.0
~~~

### Provider Pipeline

~~~text
1. Build inventory-service 7.2.0
2. Fetch pacts from Broker using required consumer selectors
3. Run provider verification
4. Publish verification results with provider version 7.2.0
5. can-i-deploy inventory-service 7.2.0 to production
6. Deploy provider
7. After deployment succeeds, record-deployment inventory-service 7.2.0
~~~

Here, **releasing the mobile app** and **deploying the inventory backend** are two distinct events. Users may still run mobile 4.8.0 while the backend reaches 7.2.0; the provider must retain contracts for supported mobile versions.

## 21. Common Errors in Lifecycle Data

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Provider CI verifies only new main pact | Deployed/released versions not selected | Add selectors and update lifecycle records. |
| Active mobile version omitted from selection | Only backend deployments recorded, mobile releases skipped | Record releases for mobile per policy. |
| `can-i-deploy` PASSes yet old users fail | Consumer version unrecorded or out of scope | Check release records, support policy, and pacts. |
| `can-i-deploy` blocks new version despite compatibility | Broker holds stale records or pact unpublished/unverified | Reconcile versions, environments, and results. |
| Deployment recorded before rollout finishes | Pipeline updates lifecycle too early | Move recording after successful deploy step. |
| After rollback Broker still reports new version deployed | Lifecycle not updated post-rollback | Use supported deployment management operations to reflect real state. |
| Using `latest` for every build | Different provider code shares one identifier | Use immutable commit/build ID. |
| Released version lacks a pact | Consumer build skipped test/publish | Ensure release pipeline requires appropriate pact artifacts. |
| Dropping old field right after main consumer changes | Forgot older supported versions | Maintain expand-contract and check the full version set. |
| Selecting all historical versions indefinitely | No retire/deprecation policy | Define support window and end-of-support workflow. |

### Debug in Order

1. Identify consumer versions actually deployed/released.
2. Check whether the Broker recorded the right version/environment.
3. Confirm selectors/provider verifier selected the matching pacts.
4. Check which provider version holds the provider verification results.
5. Verify `can-i-deploy` targets the right version and environment.
6. If rollback/partial rollout occurred, confirm lifecycle data reflects actual state.
7. Conclude a version is end-of-support only with policy and retirement evidence.

## 22. Scenario Exercise

A system has these versions:

| Application | Version | Status |
| --- | --- | --- |
| checkout-mobile | 4.6.0 | Released, still has users. |
| checkout-mobile | 4.7.0 | Recently released, rolling out gradually. |
| checkout-mobile | 4.8.0 | Main branch, unreleased. |
| inventory-service | 7.1.0 | Deployed production. |
| inventory-service | 7.2.0 | New build, preparing to deploy. |

Inventory 7.2 wants to drop field `legacyStockLabel`. Consumer 4.8 does not use it, yet 4.6 still does.

### Task A: Distinguish States

- 4.6 and 4.7 are **released**; that does not prove all devices upgraded.
- 4.8 is **main branch**, unreleased; it represents new development direction.
- 7.1 is **deployed** in production.
- 7.2 is merely a build preparing to deploy, not yet recorded as deployed.

### Task B: Select Contracts

Design a provider verification policy to check main branch and released consumer versions. Since 4.6 still has users, its pact must be selected if within support policy. Selecting only 4.8 could let the provider report green while breaking 4.6.

### Task C: Deployment Gate

Before deploying 7.2:

1. Fetch pacts of 4.6, 4.7, and 4.8 per selectors/policy.
2. Verify provider version 7.2 against selected pacts.
3. If pact 4.6 fails, keep the field or execute migration/deprecation first.
4. Run `can-i-deploy` 7.2 to production.
5. Only after deployment succeeds, `record-deployment` 7.2.

### Task D: Ending Support for 4.6

Once 4.6's user base drops below the permitted threshold, the team announces deprecation, tracks migration, confirms end-of-support, and updates lifecycle records. Only then remove pact 4.6 from the policy-protected version set.

### Self-Check Questions

1. Does releasing mobile 4.7 mean every device deployed 4.7?
2. Does a new backend deployment automatically make older consumer releases unsupported?
3. Does `record-deployment` replace provider verification?
4. Is provider CI PASSing against the main consumer enough to prove all production consumers are compatible?
5. Can the same provider version string safely represent two commits with different code?

**Answers:** (1) No. Release does not mean every device updated. (2) No. Support policy decides. (3) No; it only records deployment. (4) No if other active consumer versions were not selected/verified. (5) No; versions must trace to actual builds.

## 23. Checklist for Operating Multiple Supported Versions

- [ ] Clear definitions exist for application version, deployment, release, and supported version.
- [ ] Every pacticipant version has a traceable build/commit identifier.
- [ ] Consumer pacts are published before release/deployment per workflow.
- [ ] Deployments are recorded after rollout succeeds.
- [ ] Releases are recorded when versions are genuinely distributed per policy.
- [ ] Mobile/SDK/partner releases are not omitted simply for lacking a backend deployment.
- [ ] Running or still-supported consumer versions are included in selection policy.
- [ ] Provider verification selects main-branch pacts and deployed/released versions as required.
- [ ] Matching branch is used when coordinating feature rollouts.
- [ ] `can-i-deploy` targets the exact candidate version and target environment.
- [ ] Verification results are published under the exact provider version.
- [ ] `latest` or reused version strings across distinct code builds are never used.
- [ ] Rolling/canary/blue-green strategies include policy preserving compatibility for coexisting versions.
- [ ] Rollback target versions are included in support windows where needed.
- [ ] Explicit deprecation, end-of-support, and retirement processes exist.
- [ ] Lifecycle records update after rollbacks/rollout changes.
- [ ] Records are never deleted just to make builds green while versions remain in use.
- [ ] Provider APIs use expand-contract when migrating across multiple consumer versions.
- [ ] CI checks the actual count of pacts/interactions loaded and verified.
- [ ] Supported consumer versions have matching verification evidence.

## 24. Summary

**Deployment** records that a version was put into execution in an environment; **release** records that a version was distributed/made available; **supported version** is a policy decision specifying which versions the organization still commits to keeping compatible. A released version may not yet be updated on all user devices, and multiple versions can coexist during rollouts or support windows.

Compatibility lifecycle with Pact Broker:

~~~text
Build consumer version
    -> publish pact
    -> release/deploy consumer as appropriate
    -> record-release / record-deployment
    -> provider selects pacts of versions needing support
    -> provider verification per provider version
    -> publish verification result
    -> can-i-deploy to target environment
    -> deploy provider
    -> record-deployment after success
    -> deprecate/retire old versions per policy
~~~

Three key principles:

1. **Never treat “latest main” as “the only active consumer”.** Protect released/deployed and still-supported consumer versions.
2. **Never record lifecycle events prematurely or inaccurately.** The Broker yields trustworthy evaluations only when deployment/release records reflect reality.
3. **Never drop old contracts before support obligations end.** Use Pact verification, expand-contract, `can-i-deploy`, and support windows for controlled transitions.

By managing deployments, releases, and supported versions clearly, Java/Spring teams can deploy new providers while maintaining compatibility for older consumers—even when rolling deployments, canaries, mobile releases, or rollbacks cause multiple versions to coexist.
