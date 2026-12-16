# Selecting deployed or released versions

In a multi-service system, the critical question when running **Pact provider verification** is not just *“Which Pact files are available on the Broker?”* but **“Which consumer versions are actually using the provider, or have been released and still require support?”** A provider can pass the latest contract on the `main` branch yet still break an older consumer running in production or a released mobile app that users have not updated yet.

**Selecting deployed or released versions** is the strategy where the Pact Broker supplies Pacts associated with **consumer application versions present in real environments or still under support**, rather than only a single latest version by branch or tag. The goal is to protect existing users when changing the provider and enable CI/CD to evaluate compatibility using real evidence.

This lesson belongs to the **Contract Selection** chapter of the Java/Spring contract testing practice module using Pact, Pact Broker, and Spring Cloud Contract. We will distinguish `deployed` from `released`, explain how the Broker records versions, construct consumer version selectors, configure provider verification in Spring Boot, handle pending/WIP Pacts, and connect contract selection to the deployment gate.

## 1. Why is selecting the “latest build” insufficient?

Suppose `order-service` provides the `GET /orders/{id}` API to three consumers:

- `checkout-web` is running version `C24` in `production`.
- `checkout-mobile` has released versions `M14` and `M15`; both still have users and remain supported.
- `admin-console` is developing `A8` on the `main` branch, yet the version running in production is still `A7`.

A provider change that drops the `orderId` field might not affect `admin-console A8` if the new client only needs `id`, yet it breaks `checkout-web C24` and `checkout-mobile M14`. If provider CI verifies only **each consumer's latest Pact on `main`**, this change can slip through.

```mermaid
flowchart LR
    P[order-service version P52]
    C[checkout-web C24 deployed]
    M1[checkout-mobile M14 released]
    M2[checkout-mobile M15 released]
    A[admin-console A7 deployed]
    N[admin-console A8 on main]
    P -->|Must protect| C
    P -->|Must protect| M1
    P -->|Must protect| M2
    P -->|Must protect| A
    P -. Also check upcoming changes .-> N
```

**Contract selection is the problem of choosing currently effective requirements.** The latest build in Git, the most recently published Pact, and consumer versions still in use are three sets that do not necessarily overlap.

## 2. Deployed and released have different meanings

The Pact Broker supports **deployment** and **release** models to track how an application version is being used.

| Term | Operational meaning | Example | When does this status end? |
|---|---|---|---|
| **Deployed version** | Application version currently running in a recorded environment | `checkout-web C24` running in `production` | When replaced/removed from the environment per corresponding deployment record |
| **Released version** | Version distributed to users/customers and still considered supported | `checkout-mobile M14` remains in the supported application version set | When a support-ended record is recorded per release tracking process |
| **Latest on main** | Latest version published from the main development branch | `checkout-mobile M16` just merged | Does not prove it has been deployed or released |
| **Feature/PR version** | Experimental version from a branch or pull request | `checkout-web C25-pr` | May never actually be used |

### When to use deployment tracking?

Usually suited for **centrally deployed services**: web applications, backend services, APIs, or apps with a deploy pipeline to `test`, `staging`, `production`. Upon successfully deploying a new version, the pipeline records the deployment event so the Broker maintains a picture of running versions.

### When to use release tracking?

Usually suited for **externally distributed applications or libraries**, such as mobile apps, desktop clients, or SDKs where many users may keep older versions. Releasing M15 does not erase M14 from users' devices; hence M14's Pacts may still need provider protection until the support policy expires.

**Do not equate “released” with “built artifact.”** A build appearing in CI or a repository that has not been distributed to users does not automatically become a released consumer version. Nor should all historical releases be kept forever once older versions are out of support and the Broker is properly updated.

## 3. How does the Broker know which versions are deployed/released?

The Pact Broker **does not inspect Kubernetes, the App Store, or your servers on its own to infer running versions**. Deployment/release systems must **record events** via the Pact Broker CLI or API supported by your Broker version.

Conceptual examples with common CLI commands:

```bash
# After checkout-web C24 successfully deploys to production:
pact-broker record-deployment \
  --pacticipant checkout-web \
  --version C24 \
  --environment production

# When checkout-mobile M14 is released and still needs support:
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production

# When M14 officially reaches end of support:
pact-broker record-support-ended \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production
```

The commands above are **illustrative patterns only**, not executed in this lesson. When applying them, configure the Broker URL, token/credentials, and verify option names for your pinned **Pact Broker CLI version**. `C24` and `M14` must be **actual application versions** that have published Pacts; `production` must be an environment declared and managed properly in the Broker.

Conditions to safeguard:

1. **Record deployment after deployment succeeds**, not beforehand when the pipeline only intends to deploy.
2. **Record release when actually released**, not for every commit or PR snapshot.
3. **Record support ended** when a released version is no longer supported; do not record early while user devices still require compatibility.
4. Use the **exact same pacticipant name and version identifier** across Pact publishing, deployment/release recording, verification results, and the deployment gate.
5. For multi-instance, blue/green, or rolling deployments, the tracking model must reflect **all versions that may actually be serving traffic**. Do not let a new record overwrite an older version still running during rollout.

If CI forgets to record deployment/release, the Broker may **omit a Pact that needs protection**, even when that consumer is actively running.

## 4. Consumer version selectors: the input filter for provider verification

When provider `order-service` runs verification, it must fetch the right Pacts from the Broker. A **consumer version selector** expresses the desired consumer version set. A useful option is:

```json
{
  "consumerVersionSelectors": [
    { "deployedOrReleased": true }
  ]
}
```

This is a **semantic-level Pact Broker selector example**, not a full payload for every API/version. `deployedOrReleased` selects consumer versions recorded by the Broker as **currently deployed or actively supported releases**, rather than defaulting to the latest Pact.

In a pre-deployment testing strategy, it can be combined with the main-branch selector:

```json
{
  "consumerVersionSelectors": [
    { "deployedOrReleased": true },
    { "mainBranch": true }
  ]
}
```

Purpose of both selectors:

- `deployedOrReleased` **protects consumers actively in use**.
- `mainBranch` **checks upcoming requirements on the main branch**, helping catch incompatibilities before consumers are deployed/released.

Both selectors form the **union of Pacts matching the conditions** per the Broker's selection/deduplication rules, **not the intersection of the two sets**. A deployed consumer version that is not the latest on main must still be retrieved.

**Note:** Exact selector syntax, environment filters, combining conditions, and `mainBranch` support depend on the Pact Broker, Pact JVM, and CLI versions. In production code, check the documentation of your **pinned version** and inspect the actual Pact list returned.

## 5. Selecting by environment: all or production only?

Provider verification should not always select only versions in production.

| Testing objective | Semantic selector | Benefit | Limitation |
|---|---|---|---|
| Protect all consumers in use across all recorded environments | `deployedOrReleased` without environment restriction | Covers both staging and production, convenient for provider CI | May include more Pacts; ephemeral environments can inflate counts |
| Check production environment specifically | `deployedOrReleased` filtered by `environment=production` (if supported) | Focuses on consumers needing protection when releasing to production | Does not catch some staging changes early |
| Check consumers running in staging | `deployed` for `staging` | Evaluates compatibility with the test environment | Does not replace checking production consumers |
| Protect released mobile/SDK builds | Appropriate `released` or `deployedOrReleased` | Retains expectations of multiple supported client versions | Requires accurate end-of-support recording |
| Check upcoming changes | `mainBranch` or branch selectors | Detects new contracts before release | Does not replace deployed/released |

Example selector structure with an environment filter when **supported by the Broker/JVM version**:

```json
{
  "consumerVersionSelectors": [
    {
      "deployedOrReleased": true,
      "environment": "production"
    }
  ]
}
```

Do not assume `production` is a **tag** attached to a version: **environments in deployment/release tracking** have different semantics from a self-managed `prod` tag. If a project still uses legacy tags, plan the data and selector migration carefully; avoid mixing tags and deployment records without knowing which version set is selected.

### When to select “all environments”?

In provider main-branch CI, a common strategy is verifying deployed/released consumer versions **across all relevant environments**, combined with main-branch Pacts to catch new needs early. Before deploying to production, `can-i-deploy` evaluates the provider candidate against the **target production environment** using real deployment data. These two questions are distinct and should not substitute for one another.

## 6. Example: a consumer with multiple active versions

Suppose the Broker holds these illustrative records:

| Consumer | Application version | Broker status | Should `deployedOrReleased` select it? |
|---|---|---|---|
| `checkout-web` | `C24` | Deployed in production | Yes |
| `checkout-web` | `C25` | Deployed in staging | Yes when environment is unrestricted |
| `checkout-web` | `C26` | Newly published from main branch, undeployed | Not by main alone; selectable via separate main selector |
| `checkout-mobile` | `M14` | Released, still supported | Yes |
| `checkout-mobile` | `M15` | Released, still supported | Yes |
| `checkout-mobile` | `M13` | Support ended | No, if release tracking is properly updated |
| `admin-console` | `A7` | Deployed in production | Yes |
| `admin-console` | `A8` | PR only, not deployed/released | Not by PR alone |

From the table above, if the selector is `deployedOrReleased` **without environment filtering**, the candidate set includes `C24`, `C25`, `M14`, `M15`, and `A7`. If `mainBranch` is added, `C26` and corresponding main versions of other consumers can also be included.

Key point: `M14` and `M15` may require **two different Pact contents**. The provider must support both while they remain supported. If two application versions happen to generate the **same Pact content**, the Broker may represent/deduplicate the contract by content; do not assume “only one consumer version was selected.”

**Do not measure coverage solely by the number of Pact files downloaded.** Understand which consumer versions and interactions they represent. One Pact content can correspond to multiple app versions; conversely, one app version can have Pacts with multiple providers.

## 7. Java/Spring: configuring Pact JUnit 5 to fetch deployed/released versions

With Pact JVM provider JUnit 5, an illustrative configuration can place consumer version selectors inside `@PactBroker`:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import au.com.dius.pact.provider.junitsupport.loader.VersionSelector;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker(
    url = "https://broker.example.invalid",
    consumerVersionSelectors = {
        @VersionSelector(deployedOrReleased = "true"),
        @VersionSelector(mainBranch = "true")
    },
    enablePendingPacts = "true"
)
class OrderProviderContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setup(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        // Call Spring fixture bean to create order O-700 in test DB.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**This is an illustrative skeleton using the syntax of Pact JVM versions that support the corresponding selectors; it is not guaranteed to compile verbatim across all versions.** Pin compatible Pact JVM/JDK/JUnit/Spring versions, confirm imports and `VersionSelector` annotation attribute types in the active version, add Spring fixtures and Broker authentication, and adjust the URL. `example.invalid` is an unreachable example domain. If an older toolchain does not support `deployedOrReleased` or `mainBranch`, do not fake it with a “latest tag” and treat it as equivalent; upgrade to a suitable version or use a selection mechanism supported by your Broker/Verifier.

### Meaning of each part

- `@Provider("order-service")`: provider name in the Pact, **not the provider version**.
- `@PactBroker(...)`: loads Pacts from the Broker, applying selectors against the Pacts known to the Broker.
- `@VersionSelector(deployedOrReleased = "true")`: requests Pacts for deployed/released consumer versions per Broker-supported semantics.
- `@VersionSelector(mainBranch = "true")`: adds main-branch Pacts to catch upcoming changes early.
- `enablePendingPacts`: pending handling mechanism per configuration/version; **never turns a FAIL result into PASS**.
- `@State`: prepares data for the interaction on the real provider.
- `HttpTestTarget`: sends requests to the started Spring application, not the consumer's Pact mock server.

**The Pact selector chooses contracts; `@State` prepares data; `verifyInteraction()` verifies HTTP.** All three tasks are required and do not replace one another.

### Do not embed credentials in example annotations

In CI, use a secret manager/environment variables and authentication mechanisms supported by the project's Pact JVM version. Tokens should have permission to read Pacts and publish verification results if the job publishes. Never commit real usernames/tokens or print full tokens in logs; never access a production Pact Broker with uncontrolled personal accounts.

## 8. Consumer CI must publish Pacts under the right application version

Provider selectors are only meaningful when consumer CI has produced a **Pact genuinely tied to the consumer version**. A sound workflow:

```text
checkout-web CI:
  checkout commit C24
  -> run consumer Pact tests using real HTTP client
  -> generate Pact matching the order-service API used by C24
  -> publish Pact with consumer application version C24
  -> when C24 deploys successfully to production:
       record-deployment(checkout-web, C24, production)

checkout-mobile CI:
  build version M15
  -> run consumer Pact tests
  -> publish Pact with application version M15
  -> when M15 is released to users:
       record-release(checkout-mobile, M15, production)
  -> when M14 reaches end of support:
       record-support-ended(checkout-mobile, M14, production)
```

This is a **workflow model**, not commands that have been executed. If a mobile app is distributed across internal and public channels or has multiple release environments/programs, explicitly model where versions are in use per organizational policy.

**A dangerous bug:** consumer build C24 generates a Pact yet publishes it under version C25 because the script dynamically reads HEAD from `origin/main`. Later, recording deployment of C24 will fail to select the Pact with the right version relationship, even though C24 is actually running. Pin the version to the commit/artifact executing the tests and carry that exact value across Pact publishing, deployment, and deployment/release records.

## 9. Provider CI must verify the exact provider version and publish results

Provider `order-service` needs to fetch active Pacts, start the real provider, and verify interactions. When using Pact Broker and a supporting Pact JVM version, common system properties are:

```text
pact.verifier.publishResults = true
pact.provider.version        = <IMMUTABLE_PROVIDER_VERSION>
pact.provider.branch         = <CHECKED_OUT_PROVIDER_BRANCH>
```

**Configuration example only**, not executed commands. The `pact.provider.version` value must be the **tested `order-service` build/commit**, not a consumer version, the main branch name, or the Pact Specification version.

An illustrative CI sequence:

```text
Provider CI:
  1. Check out exact commit P52 / build artifact P52.
  2. Set PROVIDER_VERSION=P52 from pinned artifact/checkout.
  3. Fetch Pacts using deployedOrReleased (+ mainBranch if needed).
  4. Verify expected Pacts/interactions are present.
  5. Start Spring order-service P52 + test DB/stubs.
  6. For each interaction: run provider state -> HTTP -> verify.
  7. Publish PASS/FAIL results with provider version P52.
  8. On release, deploy that exact P52 artifact and record deployment.
```

Merely verifying an old local Pact says nothing about the consumer versions the Broker records as deployed/released. **Selecting Pacts and attaching the exact provider version are two independent, mandatory tasks** for evaluating compatibility.

## 10. “Deployed/released” does not mean “permitted to deploy provider”

Distinguish two questions:

1. **Provider verification:** *“Does this provider version satisfy the Pacts belonging to deployed/released or upcoming consumer versions?”*
2. **Can-I-Deploy:** *“Is the provider version intended for environment X compatible with counterpart versions present in X according to Broker data?”*

Example:

```text
Provider P52 prepares to deploy to production.

Provider CI:
  deployedOrReleased unrestricted by environment
  -> verifies Pacts C24 (production), C25 (staging),
     M14/M15 (released), A7 (production)
  -> publishes results under P52

Deployment gate:
  can-i-deploy(order-service, P52, production)
  -> uses status of consumer versions in production
     and relevant verification evidence
  -> if missing evidence/incompatible: do not deploy
```

A provider pipeline may **check more broadly** than the production consumer set to catch issues early for staging/main, while the deployment gate evaluates the **exact target environment**. Depending on tooling and pending policy, a CI build may remain green even when a pending Pact verification FAILS. Therefore, deployment decisions must never rely solely on a job's green status.

Beyond Pact, the deployment gate still requires integration/security tests, migrations, feature flags, and operational checks. `can-i-deploy` evaluates contract compatibility from Broker data; it does not validate every aspect of software quality.

## 11. Pending and WIP Pacts when selecting multiple versions

When a provider verifies Pacts from active consumer versions alongside a new Pact on the main branch, it may encounter a contract **not yet supported by the provider**.

Example:

```text
checkout-web C24 (production):
  GET /orders/{id} -> needs orderId, status

checkout-web C26 (main, undeployed):
  GET /orders/{id} -> additionally needs deliveryWindow

order-service P52:
  returns orderId, status; lacks deliveryWindow yet
```

Actual outcomes:

- **C24**'s Pact can PASS: the running consumer remains safe.
- **C26**'s Pact can FAIL: the new requirement is not yet supported.
- If C26 is managed as a pending Pact per appropriate configuration, this failure may **not immediately block the provider build**, yet **it remains a FAIL result** for compatibility.
- If consumer C26 is about to deploy, fix the provider and publish a PASS before relying on the result to permit release.

**WIP Pact** is a mechanism that adds certain Pacts under development not normally chosen by selectors, depending on Broker/Verifier configuration and version. It serves early change detection, **does not replace deployed/released**, and does not mean incompatible contracts are supported.

Pending/WIP modes can vary between Pact JVM and Broker. When designing CI, separate **test execution result**, **build exit status**, and **deployment decision**.

## 12. Real verification check: which Pacts did the Broker select?

Putting `deployedOrReleased` in an annotation is not enough. The outcome still depends on Broker data and CI configuration. You must inspect **the exact Pacts actually loaded**.

Observation checklist per provider verification run:

1. Provider name used to look up Pacts is accurately `order-service`.
2. Broker URL points to the intended instance; credentials can read data.
3. Selector uses the exact `deployedOrReleased` mechanism supported by the toolchain.
4. Consumer version list includes expected **running/supported** versions.
5. Are new Pacts on main/PR added **per policy**?
6. Are the counts of Pacts and **actually executed** interactions reasonable?
7. Do provider states and HTTP target cause interactions to verify against the real provider?
8. Are results published back to the same Broker with the right provider version and branch?

**Observe that Pact count can be smaller than consumer version count** when multiple versions share identical contract content. Thus, counting JSON files alone cannot replace reconciling relationships with deployed/released versions. If the selected result is unexpectedly empty, treat it as **missing evidence** rather than declaring “the provider is compatible with all consumers.”

## 13. Data discrepancies that cause selectors to miss consumers

| Symptom | Possible cause | Remediation |
|---|---|---|
| Consumer is in production yet not selected | Missing deployment record or different version/name used | Reconcile actually running version, Broker records, and Pact-published version |
| Mobile M14 still in use yet Pact disappears from selection | support-ended recorded too early or release never recorded | Check support policy and release history |
| Staging-only consumer version Pact fails provider CI | Selector does not filter environment or includes mainBranch/WIP | Review coverage policy and pending behavior |
| Only latest Pact selected, old production build missing | Used latest tag/main branch instead of deployedOrReleased | Switch selector to match purpose and verify Pact count |
| Broker returns 0 Pacts | Wrong provider name, URL, auth, selectors, or consumer hasn't published | Check Pact source and deployment/release metadata |
| Provider test PASSES yet can-i-deploy reports missing evidence | Result not published, wrong provider version, or missing relevant Pact | Check result by version and target environment |
| Web consumer updated yet Broker keeps old version | Deploy job forgot to record new deployment | Record after successful deploy, investigate ongoing rollout |
| Old version lost during blue/green rollout | Tracking does not represent multiple active instances/versions | Design recording per Broker capability and deployment topology |
| Pending Pact FAILS yet job stays green | Pending mechanism permits pipeline not to fail in certain cases | Inspect actual verification results and deployment gate |
| Changing `prod` tag does not affect deployed selector | Tag is not a deployment/release record | Use standard record-deployment/record-release mechanisms |

Clearly classify **Pact selection errors**, **verification execution errors**, and **result publication errors**. Tweaking matching rules or changing the API will not fix an active consumer missing from the selected set.

## 14. Case study: phased rollout and supporting multiple mobile app generations

Suppose the system has these milestones:

```text
Day 1:
  checkout-mobile M14 released to users.
  order-service P50 satisfies M14's Pact.

Day 10:
  checkout-mobile M15 released.
  M14 remains supported.
  order-service P51 verified against Pacts of M14 and M15.

Day 20:
  order-service P52 renames field orderId -> id.
  Pact M15 switched to id; Pact M14 still uses orderId.

Day 30:
  M14 confirmed end of support per product policy.
  Release tracking updated with support-ended.
```

**On Day 20**, even though M15 is newer, M14 cannot be ignored: the `deployedOrReleased` selector must still pick up M14 if the Broker records that release as still supported. If provider P52 omits `orderId` required by M14, verification of M14's Pact will FAIL and provide evidence preventing an integration-breaking change.

**After Day 30**, once M14 is genuinely out of support and the Broker has a support-ended record, the selector can stop picking Pacts tied solely to M14. However, if another consumer or another deployed version still uses the same Pact content, that contract may still require verification. **Never manually delete Pacts** just to “make the pipeline green”; instead, manage application version lifecycles properly.

### Rolling deployment case

During a rolling deployment of `checkout-web`, some instances may still run C24 while others already run C25. The provider must remain compatible with **all versions actually receiving traffic**. If tracking merely updates “C25 deployed” without representing that C24 is still running, a provider change could break C24 instances.

Operations teams must design instance-aware tracking or conditional rollout workflows aligned with Broker and environment capabilities; never infer rollout completion simply because a pipeline began deploying.

## 15. Pact selection strategy for sustainable CI/CD

A layered approach by purpose:

| Pipeline type | Pact set to evaluate | Question being answered |
|---|---|---|
| **Consumer PR** | Consumer's changed Pact on PR branch | What does the new client require from the provider? |
| **Consumer main CI** | Consumer's new Pact on main | Has the intended release contract been published? |
| **Provider PR CI** | Deployed/released versions plus main/WIP per policy | Does the provider change break active consumers or upcoming needs? |
| **Provider main CI** | Updated deployed/released set covering relevant consumers | Does the current provider still satisfy effective contracts? |
| **Deployment gate** | Counterpart versions of the **target environment** per Broker data | Does the candidate version have compatibility evidence to deploy? |
| **Release/support lifecycle** | Record deployment/release/support-ended | Does the Broker accurately reflect running/supported versions? |

There is no single “correct” selector for every scenario. Choose based on the **protection goal**: catching breaking changes against existing consumers, pre-verifying new expectations, or promoting a provider to a specific environment.

What must remain constant is **clarity and observability**: every pipeline must state which rules selected its Pacts, which interactions executed, which provider version owns the results, and where that evidence is consumed.

## 16. Relationship to Spring Cloud Contract

In **Pact**, consumer tests generate Pacts and the Pact Broker manages links between **consumer application version, Pact content, provider verification result, and provider application version**. The `deployedOrReleased` selector works thanks to deployment/release tracking in the Broker.

**Spring Cloud Contract** typically manages contract DSLs, generates provider tests, and versions stub artifacts in build/repository systems. Consumers can choose stubs by artifact version or an organization-specific release strategy. **It does not natively use Pact Broker consumer version selectors**; setting a `deployedOrReleased` property in Spring Cloud Contract will not make the tool automatically know which consumers are deployed.

What both approaches share is never grabbing one latest stub/contract and assuming all older applications remain compatible. With Pact, deployed/released selection and compatibility are directly supported by Broker data; with other systems, equivalent metadata/version policies must be designed when needed.

## 17. Practical checklist before confirming contract selection is right

- [ ] Identify **which consumers use the provider**, including web, services, mobile apps, or SDKs.
- [ ] Distinguish **deployed** (running in an environment) from **released** (distributed and still supported).
- [ ] Consumer Pacts are published with the **exact consumer application version that was tested**.
- [ ] Deployment pipeline runs `record-deployment` **after successful deployment**.
- [ ] Release pipeline runs `record-release` when actually released, and ends support for old versions on time.
- [ ] Broker holds accurate environment records, without conflating environments with a `prod` tag.
- [ ] Provider CI selects Pacts of deployed/released consumers, not just `latest main`.
- [ ] If adding mainBranch/WIP, clearly understand this as **supplemental Pacts** for early feedback.
- [ ] Filter by environment only when the CI objective genuinely requires it; understand unrestricted selection spans multiple environments.
- [ ] Selection output shows expected consumer versions/contents and executed interaction counts.
- [ ] Provider verification runs against the real Spring provider with isolated provider-state data.
- [ ] PASS/FAIL results are published to the **right Broker**, tied to an immutable provider version.
- [ ] Pending failures are never interpreted as PASS or deployment evidence.
- [ ] `can-i-deploy` checks the **exact candidate provider version and target environment**.
- [ ] Multi-instance rollouts and still-supported mobile versions have been accounted for.
- [ ] `0 Pact / 0 interaction` results are never used as evidence of provider compatibility.
- [ ] Contracts/consumer versions are never altered or removed just to silence errors without a valid support decision.

**Conclusion:** Selecting **deployed or released** versions ensures Pact provider verification protects the consumers that actually depend on the provider, rather than a contextless “latest” contract. For this strategy to be trustworthy, teams must **publish Pacts with the exact consumer version**, **accurately record deployments/releases and end-of-support**, **use appropriate selectors**, **verify against the real provider**, and **publish results tied to the exact provider version**. When lifecycle data and compatibility evidence are kept consistent, the Pact Broker enables earlier breaking-change detection and safer CI/CD decisions for Java/Spring systems.
