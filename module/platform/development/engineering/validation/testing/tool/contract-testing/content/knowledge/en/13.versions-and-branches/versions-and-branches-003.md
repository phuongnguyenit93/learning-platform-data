# Attaching Branch Names When Publishing Pacts and Verification Results

## 1. Why does Pact Broker need to know the branch name?

In a microservices architecture, `order-service` (consumer) and `inventory-service` (provider) have separate repositories, pull requests, and release schedules. A change on the consumer's `feature/reservation` branch might not be deployed yet; a change on the provider's `feature/inventory-v2` branch cannot yet replace what is running in production. If publications only carry a generic name like `latest`, it becomes very hard to answer: **which branch did this contract come from, and which version did the provider verify?**

Pact Broker organizes data around a *pacticipant* (service name), **immutable versions**, and other relationships such as **branch**, verification results, and deployments. When branch information is attached properly, teams can:

- Distinguish pacts created on `main` from pacts on pull requests or feature branches.
- Select relevant contracts for provider verification instead of accidentally missing active development branches.
- Associate provider verification results with the **exact provider version and branch** tested.
- Track compatibility when two services work on the same branch, or when the consumer is already deployed while the provider is changing.
- Use `can-i-deploy` to evaluate deployability based on versions, environments, and available verification evidence.

In module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, this content connects writing Pact JVM consumer tests, verifying Spring providers, and publishing results to Pact Broker with CI/CD. This is the **Versions and Branches** chapter, focusing on one specific skill: **attaching the right branch name to the right side, right version, and right time when publishing pacts and verification results**.

**Key takeaway:** a branch name is **metadata for selecting and tracking versions**; it must never replace a build's version ID.

## 2. Understanding three easily conflated identifiers

| Attribute | Question it answers | Example | Thing to watch out for |
|---|---|---|---|
| **Pacticipant** | Which application is this? | `order-service` | Name must be consistent across consumer tests, provider tests, and Broker |
| **Version** | Which exact build is this? | `c0ffee1234abcd` | Should be a full commit SHA or immutable build ID, never `latest` |
| **Branch** | Which development line was this version built from? | `main`, `feature/reservation` | May contain `/`, can be renamed/deleted, and holds many versions |
| **Environment/deployment** | Which version is actually running where? | `production` has provider P12 | Do not infer from the branch name `main` |

### Version is not branch

Example of two commits on `main`:

~~~text
order-service:
  version C1 = 27a2b6e..., branch main
  version C2 = 9f3420a..., branch main
~~~

Two **different** versions still belong to the same branch. If you publish both with `--consumer-app-version main`, you destroy the ability to distinguish different builds. The right way is to set **version = commit SHA**, and **branch = main** using the dedicated metadata field.

### Branch is not environment

~~~text
inventory-service:
  version P17, branch main, currently deployed to production
  version P18, branch main, freshly built, not deployed yet
~~~

You cannot conclude production is running P18 just because P18 carries branch `main`. `record-deployment` (or the equivalent environment-recording workflow per your Broker/CLI version) must reflect the **actual rollout**. Branches help select pacts to verify; environments drive deploy decisions based on versions actually present at the target.

### Versions belong to a pacticipant, not to a single Pact file

One consumer version can have multiple pacts with multiple providers. The same commit `C2` of `order-service` can publish:

~~~text
order-service C2, branch feature/reservation
  ├── pact with inventory-service
  └── pact with pricing-service
~~~

Branches attach to a **pacticipant's version** in the Broker model; do not treat each consumer/provider pair as an independent Git branch needing different names when built from the same commit.

## 3. How does data flow through Pact Broker?

A consumer-driven Pact workflow in Java/Spring:

~~~mermaid
flowchart TD
    A["Consumer Git commit + branch"] --> B["JUnit Pact consumer test"]
    B --> C["Generate pact JSON"]
    C --> D["Publish pact with consumer version + branch"]
    D --> E["Pact Broker"]
    E --> F["Provider selects pacts via branch/version selectors"]
    G["Provider Git commit + branch"] --> H["Spring Boot provider verification"]
    F --> H
    H --> I["Publish verification with provider version + branch"]
    I --> E
    E --> J["Compatibility matrix and can-i-deploy"]
    J --> K["Release gate; record deployment after successful deploy"]
~~~

Distinguish two metadata write paths:

1. **Consumer CI → Broker:** publishes the pact with **consumer version** and **consumer branch**.
2. **Provider CI → Broker:** publishes the **verification result** with **provider version** and **provider branch**.

The consumer's branch **must never be mechanically copied** into the provider's branch field. Two repositories may use different branch names, build at different times, or have completely different Git branching strategies.

## 4. Step 1 — generate the Pact from the exact consumer version

For example, `order-service` uses Spring `RestClient` to call `GET /v1/inventory/SKU-42`. In Pact JVM, the interaction might look like:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact inventoryAvailable(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("a request for SKU-42 inventory")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

This is illustrative Pact DSL; a real project needs version-appropriate dependencies/imports, the Pact JUnit extension, and a test calling a **real HTTP client** against the Pact Mock Server and asserting on the parsed data. Without running consumer tests and generating pact artifacts, `publish` cannot fabricate a valid contract from a branch name alone.

**When capturing version/branch**, it must come from the exact code running the tests:

~~~text
Commit checked out/built:       c0ffee1234abcd
Branch of commit/build:         feature/reservation
Pact file generated from it:    order-service--inventory-service.json
~~~

If the pipeline checks out commit C1 while environment variable `GIT_SHA` points to C2, the published result will carry the wrong version. Before publishing, verify that runner metadata matches the built code accurately.

## 5. Step 2 — publish the pact and declare the consumer branch

With a compatible Pact Broker CLI, publishing typically uses:

~~~bash
# Bash shell example in CI, not an executed command.
# GIT_SHA/CI_BRANCH/Pact Broker URL variables must be set accurately by the pipeline.
pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_SHA" \
  --branch "$CI_BRANCH" \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Components:

- `./target/pacts`: directory of pact artifacts **generated by consumer tests**; actual path depends on Maven/Gradle and project config.
- `--consumer-app-version`: immutable consumer version, such as commit SHA.
- `--branch`: branch name of the **consumer version** being published.
- `--broker-base-url`: Broker URL or compatible platform endpoint configured in CI.

The CLI can accept an authentication token via an appropriate environment variable/option; never hard-code tokens in committed YAML, shell scripts, or pact files. Exact options must match the **Pact Broker CLI version** in use, especially in pipelines still using older tagging approaches.

### Example of accurate data after publishing

~~~text
Pacticipant: order-service
Version:     c0ffee1234abcd
Branch:      feature/reservation
Provider:    inventory-service
Pact:        GET /v1/inventory/SKU-42
~~~

Another publication from `main`:

~~~text
Pacticipant: order-service
Version:     d00df00d2345
Branch:      main
Provider:    inventory-service
Pact:        GET /v1/inventory/SKU-42
~~~

They may share the exact same interaction yet remain **two distinct consumer versions**. The Broker can deduplicate storage of identical pact content; duplicate content is never a reason to collapse versions into a single shared ID.

### What happens without `--branch`?

When branch metadata is omitted, the Broker can store the pact/version but lacks enough information to treat that version as belonging to a specific branch in branch-aware workflows. Consequently, selectors like `matchingBranch` or `mainBranch` may not select what you expect.

Do not try to guess the branch from a version string suffix or pact filename. **Publish the branch explicitly**, consistent with the Git checkout on the runner.

## 6. Extracting the branch from CI without mistakes

With Git, different triggers behave differently:

| Scenario | Branch to record for pact/version | Risk |
|---|---|---|
| Push on `main` | `main` | CI uses environment name instead of branch |
| Push on `feature/reservation` | `feature/reservation` | Runner is in detached HEAD and branch lookup returns `HEAD` |
| Pull request from feature into `main` | **Source/head branch** if building feature source code | Using target/base branch `main` and mispublishing |
| Building temporary PR merge commit | Branch must reflect team policy for the **commit actually tested** | Attaching source branch when version is a merge commit not on source branch |
| Release tag | Originating branch per an authoritative source convention; tag stays tag/release | Treating tag name as branch |
| Scheduled job on a fixed commit | Branch metadata must be grounded in checkout/event | Using empty string or `detached` as a real branch |

### The detached HEAD problem

Many CI systems check out a commit SHA rather than a symbolic branch:

~~~bash
git rev-parse --abbrev-ref HEAD
~~~

This command can return `HEAD`. Therefore, **do not** blindly assume that value is the true branch. The pipeline must pull the source branch from reliable CI system variables and know precisely which commit is being built. Environment variable names differ across GitHub Actions, GitLab CI, Jenkins, and other platforms.

### GitHub Actions example across two contexts

GitHub Actions can provide:

~~~text
Push:
  GITHUB_REF_NAME = feature/reservation
  GITHUB_HEAD_REF = (empty)

Pull request:
  GITHUB_HEAD_REF = feature/reservation
  GITHUB_BASE_REF = main
~~~

This illustrates event variable semantics, not values from a live runner. On PRs, `GITHUB_REF_NAME` may represent the PR ref rather than the source branch. Thus, a reference snippet in Bash:

~~~bash
CI_BRANCH="$GITHUB_HEAD_REF"
if [ -z "$CI_BRANCH" ]; then
  CI_BRANCH="$GITHUB_REF_NAME"
fi
~~~

**Important:** GitHub Actions may check out a PR's merge ref by default. If `GIT_SHA` is the temporary merge commit while `CI_BRANCH` is the head branch, those two pieces of metadata might not represent the same commit on the source branch. Establish a clear policy:

1. Check out the **source commit** and publish the pact with source version + source branch; or
2. Build the merge commit for integration checks, but **do not silently** publish it as a source branch version unless organizational rules explicitly define it; or
3. Apply a dedicated version/ref workflow for PR merge builds agreed upon by the team.

Never replace the branch name with `main` just to avoid handling PRs; that makes unmerged pacts appear as the main consumer version.

## 7. Branch names with slashes, special characters, and naming rules

Git branch names often contain `/`:

~~~text
main
develop
feature/reservation
bugfix/inventory-quantity
release/2026-12
~~~

There is no need to rewrite `feature/reservation` into `feature-reservation` if your Broker/CLI and pipeline support the original name. In shell scripts, **quote** the variable:

~~~bash
--branch "$CI_BRANCH"
~~~

Avoid concatenating branch names directly into URLs or filenames without proper encoding/escaping; slashes carry path semantics and special characters can alter parsing.

Teams should agree on:

- Consistent casing: `Main` and `main` are not necessarily treated identically.
- Do not prepend `refs/heads/` to metadata if branch conventions use just `main`.
- Do not use environment names (`production`, `staging`) as branches unless they are real Git branch names.
- Never silently pass `unknown`, `HEAD`, or an empty string when CI cannot determine the branch.
- Document rules for forks/PRs or repos using trunk-based development.

## 8. Step 3 — which pacts does the provider select to verify?

Provider `inventory-service` may receive pacts from many consumer branches. Before running tests, the verifier needs to **select the right set of interactions**.

Common selector concepts in Pact Broker:

| Selector | Conceptual meaning | When useful |
|---|---|---|
| **Main branch** | Selects pacts from the main branch of each relevant consumer | Protecting the stable development line |
| **Matching branch** | Selects pacts from a consumer branch matching the provider branch under verification, if present | Coordinating changes on same-named branches across two repos |
| **Deployed or released** | Selects consumer versions currently deployed or released per Broker data | Protecting consumers actually in use |
| **Explicit branch** | Selects a specific branch per policy | Pilots or teams with custom branching rules |

In Pact Broker versions supporting *consumer version selectors*, a conceptual configuration might contain keys like:

~~~json
[
  { "mainBranch": true },
  { "matchingBranch": true },
  { "deployedOrReleased": true }
]
~~~

This is an **illustrative JSON sketch of selection intent**, not a requirement to copy this exact array into every Pact JVM config file. Declarations via annotations, JVM system properties, Maven/Gradle plugins, or APIs vary by version; `matchingBranch` also requires knowing the current provider branch.

### Why is the provider branch name also important for selection?

Suppose:

~~~text
Consumer order-service:
  C10 on feature/reservation

Provider inventory-service:
  P20 on feature/reservation
~~~

When provider verification uses `matchingBranch`, knowing the current provider branch lets the selector find the consumer contract on the same branch. If provider CI fails to supply the branch, the workflow may only select `main` or miss the feature pact needing verification.

However, **identical branch names do not create compatibility**. They only help **select candidates** to test. You must still run verification and publish results for P20 against C10 to know whether they are compatible.

### When two repositories do not use the same branch name

For example, the consumer uses `feature/cart-reservation` while the provider uses `feat/stock-api`. `matchingBranch` will not automatically infer they are related. The team needs:

- A shared coordinated branching convention when needed; or
- Selecting an explicit consumer branch in an experimental pipeline; or
- Keeping main/deployed consumer fallbacks and running required integration tests on the two specific versions.

Do not fake branch names in Pact Broker just to make a selector appear to work. Record accurate branches and adjust the **selection policy**.

## 9. Step 4 — run provider verification against the right provider code

In Spring Boot + Pact JVM/JUnit 5, a provider test skeleton:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.replaceSku("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an **illustrative code skeleton**: you must add imports, dependencies, Broker URL/auth config, consumer selectors, and the project's `InventoryFixture` class. Use the exact Pact selection mechanism supported by your current Pact JVM version.

Actual workflow:

1. Check out **provider commit P20** from the identified branch.
2. Boot the Spring provider test on a random port; prepare the test database.
3. The Pact verifier selects relevant pacts via selectors.
4. `@State` creates the data required by each interaction.
5. `verifyInteraction()` sends requests to the real provider and compares status/headers/body.
6. The test fails on mismatches that need reporting; never swallow exceptions.
7. If the workflow uses a Broker, publish verification with **P20**'s provider version and provider branch.

**Do not treat Pact Broker as the Mock Server for provider verification:** the Broker stores contracts and results. Verification must send real requests to the `inventory-service` under test.

## 10. Step 5 — attach the provider branch when publishing verification results

At this step, the branch name must be the **provider's branch**, not the consumer's.

In Pact JVM versions supporting the corresponding system properties, common properties for publishing verification results are:

~~~text
pact.provider.version        = commit SHA/build version of provider
pact.provider.branch         = branch of provider version
pact.verifier.publishResults = true
~~~

Illustrative example passing them to JVM tests via Maven (verify against your Surefire/Failsafe and Pact JVM versions):

~~~bash
# Bash/CI example: variables supplied from provider checkout.
PROVIDER_VERSION="b4c20de5678"
PROVIDER_BRANCH="feature/reservation"

mvn test \
  -Dtest=InventoryProviderPactTest \
  -Dpact.provider.version="$PROVIDER_VERSION" \
  -Dpact.provider.branch="$PROVIDER_BRANCH" \
  -Dpact.verifier.publishResults=true
~~~

Key clarifications:

- `pact.provider.version` identifies the **verified provider build**.
- `pact.provider.branch` attaches the branch to the **provider version**, without substituting the consumer branch name.
- `pact.verifier.publishResults=true` requests publishing verification results via Broker integration, if configuration and permissions allow.
- Broker URL, authentication, and selectors must be configured in tests/CI; examples omit credentials.

**Syntax is version-dependent:** property names/branch-publishing support can differ across Pact JVM modules and older versions; the sample command illustrates the flow, not a compatibility guarantee across every build. With Gradle, properties must be forwarded to the **JVM executing the test task**, rather than assuming every `-D` flag on the Gradle CLI reaches the test worker automatically. Check your build configuration.

### What happens if you do not publish verification?

JUnit may report PASS locally or in CI, but the Broker **does not know** P20 verified pact C10. Never interpret a local test PASS as a PASS cell in the compatibility matrix if the versioned result has not been published.

### What happens if you forget the provider branch?

The Broker may accept the result with the provider version, but branch-aware workflows or `matchingBranch` will lack provider branch info (or rely on metadata recorded elsewhere). This differs from an HTTP Pact verification failure; it is a **metadata error that makes selection/compatibility unreliable**.

### Do not create a new provider version for every rerun of the same artifact

If P20's build is rerun without changing code/artifacts, using an immutable version representing P20 helps bind results to the exact build. Conversely, if dependencies or packaging config alter the artifact independently of commit SHA, version policy must identify the exact tested artifact (e.g., build ID/digest). Do not pick a version just because a string looks like a SHA; it must correspond to the actual build under test.

## 11. Illustrating both branches in the same CI pass

A data diagram:

~~~text
Consumer repository: order-service
  Git branch: feature/reservation
  Commit:     C10
  Published:
    consumer=order-service
    version=C10
    branch=feature/reservation
    pact=order-service--inventory-service

Provider repository: inventory-service
  Git branch: feature/reservation
  Commit:     P20
  Selected:   consumer Pact C10
  Verified:   PASS
  Published:
    provider=inventory-service
    version=P20
    branch=feature/reservation
    result(C10,P20)=PASS
~~~

Remember: **C10 and P20 are two independent version IDs**. Matching branch names only express a development relationship; they do not merge two commits into "one shared version."

If tomorrow the provider builds P21 on the same branch, a fresh verification is needed for P21 and its relevant pacts. P20's PASS result **does not automatically** transfer to P21 without an appropriate verification/compatibility-determination process.

## 12. An example matrix with multiple branches

Suppose:

- Consumer C1 on `main` needs `sku` and `quantity`.
- Consumer C2 on `feature/reservation` also needs `available`.
- Provider P1 on `main` only returns `sku` and `quantity`.
- Provider P2 on `feature/reservation` adds `available`.

Illustrative outcomes:

| Consumer | Provider P1 (main) | Provider P2 (feature/reservation) |
|---|---|---|
| C1 (main) | PASS | PASS |
| C2 (feature/reservation) | FAIL | PASS |

These cells represent **hypothetical outcomes** after running provider verification on the required pairs, not something the Broker deduces from branches alone. Meaning:

1. C2 should not deploy into an environment still using P1 if the real consumer depends on `available`.
2. P2 can satisfy C2, though other compatibility conditions are needed before rollout.
3. When P2 is set to replace P1 in production, the provider must check **deployed** consumers, not only C2 from the new feature.
4. Once C2 merges into `main`, the new consumer version on `main` must be published with its actual branch; do not rewrite C2's history as "originated from main" without a corresponding build.

### A mismatch is evidence, not a branch bug

For example, provider P1 returns `404` when C2 expects `200`. Branch metadata only tells you **C2 comes from a feature branch** and P1 is the current version. The HTTP mismatch still needs to be resolved by updating the provider, adjusting valid consumer expectations, or planning a coordinated rollout.

## 13. Consumer version selectors: select enough without selecting blindly

Pact selection determines the **scope of evidence**. Common strategies:

| Provider CI running | Selections to consider | Risk if missing |
|---|---|---|
| Build on `main` | Consumer main branches and relevant deployed/released consumers | Breaks production consumers while tests stay green |
| Build on feature branch | Matching branch if present + main/deployed fallback | Only verifies feature pact, forgetting existing consumers |
| Release candidate | Deployed and soon-to-be-deployed consumer versions per policy | Verifies an old pact and deploys with false confidence |
| Provider hotfix | Production consumers currently in use + related contracts | Hotfix breaks active branch |
| New provider with no consumers yet | Explicitly note no pacts exist; never treat "0 tests" as complete PASS | False green build with zero interactions |

### `mainBranch` does not mean hard-coded `main` for every repo

A consumer might use `master`, `trunk`, or another main branch. The `mainBranch` selector relies on how the Broker knows each pacticipant's main branch via its configured metadata. **Never assume** every service names its branch exactly `main`.

### `matchingBranch` requires accurate provider branch metadata

If the provider builds on `feature/reservation` but publishes/verifies with `pact.provider.branch=main`, the selector may pick the wrong consumer pact. That is a metadata error, not necessarily a Spring controller bug.

### Deployed/released is a critical complement

A deployed consumer might be C1 on an older `main` commit while the branch has moved to C2. Selecting only "latest on main" may fail to protect C1 still running. The Broker needs reliable deployment/release records and proper selectors to test the consumer versions actually affecting the provider.

## 14. Pending and WIP pacts do not replace branch metadata

Some Pact Broker workflows support **pending** and **work-in-progress (WIP) pacts** to coordinate changes across teams.

Conceptually:

- **Pending pact:** a status allowing a newly introduced contract not yet supported by the provider to be handled per workflow without immediately blocking unrelated consumer integrations; tests can still record a **mismatch**.
- **WIP pacts:** a mechanism letting the provider automatically include newly relevant pacts per policy rather than explicitly naming every branch.

Crucially:

1. **A mismatch does not become compatible just because it is pending.** Pending affects how build status is reported/returned per policy; it does not turn FAIL into provider compatibility evidence.
2. **WIP cannot fix wrong versions/branches.** It relies on accurate metadata and pact selection rules.
3. **`can-i-deploy` requires reliable compatibility results.** Never infer a deployment is safe just because a job stayed green due to pending.
4. Pending/WIP settings, branch-level behavior, and build status handling vary by Pact Broker/JVM version; do not apply examples blindly to an unverified pipeline.

Use them as change-coordination tools, **not** as a way to ignore verification failures or ship an unsupported pact.

## 15. Branch, tag, and deployment: three distinct metadata types

The Pact Broker ecosystem previously used **tags** for many workflows; modern practices offer explicit branch metadata and environment/deployment records.

| Metadata | Core question | Example |
|---|---|---|
| Branch | On which branch was the version developed? | `feature/reservation` |
| Tag | Convention-based label attached to a version, possibly historical | `release-candidate` |
| Deployment record | Which version was deployed to which environment? | C10 deployed to staging |
| Release record | Which version was released per the release model? | `mobile-api` v2 released |

Do not tag a version `prod` and assume it represents accurate deployment data if your workflow uses environment records. When calling `can-i-deploy --to-environment production`, environment records play a dedicated role. Depending on CLI/Broker version, tags and branches interact differently; avoid copying old tutorials' `--tag` flags instead of `--branch` without understanding the consequences.

### Renamed branches

When a team renames `master` to `main`, older versions were still published from `master`. Verify main branch metadata/config, selectors, and new pipelines. Never manually rewrite version history to erase all traces of the old branch if doing so breaks auditability, reproducibility, or pact selection.

### Deleted branches after merge

Deleting a Git branch does not mean corresponding pacts or verification records should be deleted immediately. Already-published versions may still be needed for audit or compatibility with a released build. Cleanup/retention policies must consider version lifecycles, not merely whether a branch name still exists in Git.

## 16. Recording deployments at the right time

Branch metadata identifies a version's origin, whereas **deployment** is a separate event:

~~~text
Consumer C10
  branch feature/reservation
  pact published: YES
  deployed production: NO

Consumer C11
  branch main
  pact published: YES
  deployed production: YES
~~~

If provider P20 targets production deployment, consumer C11 running there must be considered. Verifying only C10 via matching branch would miss risks to C11.

Reference CLI flow:

~~~bash
# Check BEFORE deployment, using the exact version to be deployed.
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"

# Only AFTER rollout actually succeeds:
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Commands only illustrate Pact Broker CLI workflow structure; they are unexecuted and require real versions/credentials. Never call `record-deployment` before rollout; never automatically treat every version on `main` as deployed. With canary/blue-green or coexisting versions, deployment records must reflect the actual topology.

## 17. Example consumer pipeline in proper order

Suppose consumer CI uses Java 21 and Maven with Pact JVM consumer tests. Logical steps:

~~~text
1. Check out exact commit C10 and identify source branch Bc.
2. Run consumer Pact tests against the Mock Server.
3. Confirm tests actually ran and pact artifacts were generated.
4. Obtain immutable version C10 from checkout/build.
5. Publish pact: consumer version C10 + branch Bc.
6. Record/log non-sensitive metadata: consumer, C10, Bc, Broker URL.
7. Once sufficient verification results exist for relevant counterparts,
   release CI runs can-i-deploy before deployment.
~~~

An illustrative Bash example:

~~~bash
set -eu

# CI_BRANCH and GIT_SHA come from the exact event/checkout,
# never guessed from HEAD when the runner is in detached mode.
: "$CI_BRANCH"
: "$GIT_SHA"
: "$PACT_BROKER_BASE_URL"

mvn test

pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_SHA" \
  --branch "$CI_BRANCH" \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

This is **not an executed shell script** and does not guarantee exact pact paths for every project. Ensure the test run actually executes consumer Pact tests, not just other unit tests. The variables above are placeholders; `: "$VAR"` only checks that a variable is set under Bash `set -u`, without validating that the branch value is non-empty or not `HEAD`. In a real pipeline, add explicit validation before publishing.

### Avoid publishing when tests fail

When consumer tests fail to match requests or client deserialization fails, artifacts may be incomplete or fail to represent current code. Publishing a pact from an earlier run simply because JSON remains in the directory creates false evidence. Ensure **this build's tests passed and the artifacts belong to this build**.

## 18. Example provider pipeline in proper order

~~~text
1. Check out exact provider commit P20 and identify provider branch Bp.
2. Start test dependencies, real Spring provider, and isolated fixtures.
3. Select relevant pacts via main/matching/deployed selectors.
4. Verify interactions exist to test; never treat "0 interactions" as sufficient.
5. Run JUnit 5 @TestTemplate + verifyInteraction().
6. Publish verification result with provider version P20 + branch Bp.
7. Inspect mismatches per interaction.
8. Before deploy, run can-i-deploy against target environment.
9. After successful rollout, record-deployment.
~~~

In Java/Spring, there are two metadata layers:

- Pact provider tests use `@Provider("inventory-service")` to identify the pacticipant and `@PactBroker`/selector configs to fetch contracts.
- CI/JVM properties provide **provider version** and **provider branch** to publish evidence under the exact version.

Never encode branches by changing `@Provider("inventory-service")` to `@Provider("inventory-service-feature")`. Doing so creates a **different pacticipant**, not a branch of the same service. Provider names must remain stable across branches.

### Do not publish locally using CI metadata by mistake

If a developer reruns Pact verification locally, decide whether to publish or run local-only. Publishing a result carrying CI's `PROVIDER_VERSION` while actually running against a dirty working tree attaches evidence to an untested build. For local development, disable result publishing; CI should only publish after checking out/building a well-defined version.

## 19. Common branch-tagging pitfalls

| Symptom | Common cause | Remediation |
|---|---|---|
| Consumer Pact published but matching branch cannot find it | Missing or wrong consumer branch | Verify `--branch` and actual source Git branch |
| Provider misses feature Pact | Missing provider branch or mismatched branch names | Check selector/pacticipant/provider branch; consider explicit selector |
| Broker shows repeated `main` versions | Branch name used instead of version ID | Use immutable commit SHA/build ID |
| PR Pact appears on `main` before merge | `GITHUB_BASE_REF` used as source branch | Distinguish source/head vs target/base |
| Branch displays as `HEAD` | CI in detached HEAD state | Use CI event metadata, verify commit checkout |
| Provider verification PASSES but Broker lacks result | Publishing disabled or missing auth/version | Check `pact.verifier.publishResults`, provider version, Broker access |
| Result mistakenly tagged under `main` | Consumer branch or hardcoded `main` used in provider CI | Derive branch from the **provider repository** |
| `can-i-deploy` lacks data | Missing version/deployment metadata; selected pact unverified | Inspect matrix, publish step, and `record-deployment` |
| Provider build green while an interaction fails | Pending may affect build status | Inspect verification outcome and policy; do not assume green means compatible |
| Only latest pact on `main` checked | Misses consumers running older versions | Add deployed/released selectors appropriately |
| `master` → `main` rename skews selection | Main branch metadata and CI out of sync | Update branch policy and selectors |
| Same version published from different code | Non-immutable version or altered build artifact | Fix identity policy before trusting matrix |
| Version has branch but no verification result | Provider did not run or failed to publish | Never treat missing evidence as PASS |

## 20. A critical mistake: attaching the consumer branch to provider verification

Suppose:

~~~text
order-service:
  consumer branch = feature/cart-ui
  consumer version = C30

inventory-service:
  provider branch = bugfix/stock-check
  provider version = P40
~~~

Provider CI fetches pact C30 for coordinated work. If it publishes verification with:

~~~text
pact.provider.branch = feature/cart-ui
~~~

then the Broker associates **provider version P40** with a branch that **does not exist or is wrong** in the provider repository. When subsequent verifications rely on matching branch, the system may pick the wrong pact.

Correct value:

~~~text
pact.provider.branch = bugfix/stock-check
~~~

**Never confuse "the branch of the pact I am verifying" with "the branch of the provider code producing the verification result."** One provider verification can verify pacts from multiple consumer branches while still having **one provider version and branch** matching the running code.

## 21. On merge and release: do not arbitrarily rewrite historical metadata

Workflow example:

~~~text
Consumer:
  C10, branch feature/reservation -> New pact requiring available
  C11, branch main, post-merge     -> Pact rebuilt from main

Provider:
  P20, branch feature/reservation -> PASS with C10
  P21, branch main, post-merge     -> needs corresponding compatibility evidence
~~~

Do NOT:

- Change C10's branch to `main` after merge just to "clean up history."
- Assume PASS(C10,P20) implies PASS(C11,P21) because both branches moved to `main`.
- Publish C11 and P21 under a single shared version string `release-1` when they are **two pacticipants** with separate lifecycles.
- Record P21 as deployed to production immediately upon PR merge.

DO:

1. Build and publish new versions directly from the post-merge branch/commit.
2. Run provider verification under the new selection policy and record results.
3. Query `can-i-deploy` for the relevant versions and environments.
4. Record deployment after rollout genuinely finishes.

This creates an auditable history: which change came from which branch, which provider version verified it, and where it was actually deployed.

## 22. Connection to PactFlow and Spring Cloud Contract

**PactFlow:** a commercial platform with Pact-ecosystem-compatible workflows and extensions like bi-directional contract testing depending on product/tier. In consumer-driven Pact, **consumer/provider versions, branch metadata, verification results, and deploy decisions** remain essential. Do not assume a managed platform magically knows every build's Git branch unless the pipeline supplies accurate info.

**Spring Cloud Contract:** has its own way of defining/generating provider tests and consumer stubs; an SCC build result does not automatically become a Pact Broker verification result just because both tools are called contract testing. If an organization combines SCC with Pact Broker/PactFlow under a supported workflow, clarify:

- Which contract artifact is being published?
- Which service owns the version and branch?
- Which provider test evidence is published in a platform-supported format?
- Where does the release gate obtain version/branch/deployment metadata?

Do not reuse the same branch name as a substitute for linking two artifact types without a formal linking mechanism in the workflow.

## 23. Exercise: determine the right branch for each result

Suppose an organization has:

~~~text
order-service repository
  branch feature/cart-reservation
  commit C100
  pact: GET /v1/inventory/{sku}

inventory-service repository
  branch feature/stock-availability
  commit P200
  provider test: Pact JVM JUnit 5

production:
  order-service C090 (deployed)
  inventory-service P190 (deployed)
~~~

Tasks:

1. Determine `consumer-app-version` and `--branch` when publishing C100's Pact.
2. Determine `pact.provider.version` and `pact.provider.branch` when publishing P200's verification.
3. Explain why `matchingBranch` will **not automatically select** C100 from P200 when the two branch names differ.
4. Propose a way to intentionally select contract C100 for the pilot **without faking branch metadata**.
5. Identify additional pacts needing protection before P200 replaces P190 in production.
6. Explain when to run `can-i-deploy` and when to call `record-deployment`.
7. Suppose Pact C100 has a type matcher for `quantity` with example 5; provider returns integer 4. Distinguish a contract mismatch from a consumer assertion or business invariant.
8. Describe a bug caused by PR CI running in detached HEAD and how the pipeline must handle it.
9. Suppose a developer verifies uncommitted local code but publishes under P200; explain why that result is untrustworthy.
10. Explain why P200 PASS against C100 does not prove P200 is compatible with deployed C090.

### Answer hints for questions 1 and 2

~~~text
Consumer publish:
  pacticipant = order-service
  version     = C100
  branch      = feature/cart-reservation

Provider verification publish:
  pacticipant = inventory-service
  version     = P200
  branch      = feature/stock-availability
~~~

**Two branches do not need identical names to publish valid results.** Pact selection and compatibility rules must match reality; metadata should never be bent to fit a single selector.

## 24. Checklist before bringing branch-aware contract testing to CI

- [ ] Consumer tests genuinely run and pact artifacts are generated from the exact commit.
- [ ] Consumer publishes using an **immutable consumer version** and **accurate consumer branch**.
- [ ] `consumer`/`provider` names in Pact DSL stay stable across branches.
- [ ] PR pipelines distinguish source branch vs target branch; know whether a merge commit is checked out.
- [ ] Never silently publish `HEAD`, `unknown`, or empty values as a branch.
- [ ] Never use branch name `main` instead of a version ID.
- [ ] Provider tests run against the exact Spring Boot artifact and an isolated test database.
- [ ] Provider selects pacts via selectors covering main/matching/deployed/released consumers.
- [ ] Provider publication attaches the **provider version** and **provider branch** from the provider repository.
- [ ] `verifyInteraction()` actually executes against selected interactions; never treat 0 tests as sufficient.
- [ ] Provider verification results publish successfully before trusting the compatibility matrix.
- [ ] Pending/WIP are properly understood; never treat a mismatch as compatible just because the CI job stayed green.
- [ ] Never assume a version on `main` is deployed to production.
- [ ] Release pipeline queries `can-i-deploy` for the exact target environment and version.
- [ ] Only call `record-deployment` after a successful rollout, handling rollbacks when needed.
- [ ] Never expose real Broker tokens in pact files or unredacted logs.
- [ ] When renaming branches or changing CI tools, update metadata mapping rules and selectors.

## 25. Summary

**Attaching branch names when publishing pacts and verification results** is crucial for Pact Broker to understand **version origins**, support branch-based contract selection, and place verification evidence accurately into the compatibility matrix.

On the **consumer** side, publish pacts with `--consumer-app-version` set to an immutable version and `--branch` set to the branch of the consumer commit that produced the pact. On the **provider** side, run `verifyInteraction()` against the real Spring application and publish results with `pact.provider.version` and `pact.provider.branch` belonging to the exact provider build under test. **Never mix branches across repositories and never substitute branch for version.**

Branch metadata selects the right targets to verify, but does not itself make responses compatible; verification produces the evidence, and deployment records reflect what is actually running. Combining all three—**immutable versions, accurate branches, and reliable deployment state**—enables Pact Broker/PactFlow to help CI/CD catch integration-breaking changes early between independently released consumers and providers.
