# Identifying Application Versions Using Immutable Commits or Builds

In a microservices system, the question **"Is `checkout-service` compatible with `order-service`?"** is not precise enough to make a deployment decision. You must ask: **which specific version of `checkout-service`** generated the Pact contract, **which specific version of `order-service`** was verified against that contract, and **which version is currently running in the target environment**?

If a pipeline always publishes contracts using the version `main`, `latest`, or `dev`, those labels point to different code over time. A Pact generated yesterday can be recorded under the same "version" as a Pact generated today; a provider verification result from an old build risks being interpreted as evidence for a new build. This is a version identity management error, not a matcher error.

In Pact Broker, an **application version** (*participant version*) is the key identifying a specific application code build used when generating or verifying a pact. This lesson focuses on creating **immutable** identifiers from a Git commit or a unique release build ID, linking them to artifacts, distinguishing **branch** from **version**, and maintaining traceability in Java/Spring CI/CD.

The learning scope covers **Pact JVM, Pact Broker, and Spring Cloud Contract**: consumer code generates contracts, the provider verifies and publishes results, development branches are selected appropriately, and the pipeline decides deployability. The goal is not to invent pretty release names, but to preserve an accurate chain of evidence from **source → build → contract → verification → deployment**.

## 1. What does "application version" mean in Pact Broker?

A consumer–provider pair typically involves these objects:

| Object | Example | Meaning |
|---|---|---|
| Consumer participant | `checkout-service` | The application consuming the API |
| Consumer application version | `git-7d21f0...<full-sha>` | The consumer build that generated the Pact |
| Provider participant | `order-service` | The application providing the API |
| Provider application version | `build-1842-git-93a4...` | The provider build being verified |
| Branch | `main`, `release/2.3` | The source branch from which the version originated |
| Pact artifact | Pact JSON for `checkout-service → order-service` | Consumer expectations at a given version |
| Verification result | Pass/fail with a specific provider version | Evidence that a provider satisfies a specific pact |
| Environment | `staging`, `production` | Where a version has been deployed or released |
| Artifact identity | Image digest or JAR checksum | Traceable bytes of the deployed build |

**An application version is not a branch name, not the Pact Specification version, and not the Pact JVM library version.** An application `checkout-service` at commit A may use Pact JVM version X and generate a pact following Pact Specification V3; those three values have completely different meanings.

Pact Broker's primary purpose is to store contracts and verification results by **participant/version**. From there, tools like `can-i-deploy` can evaluate compatibility evidence for versions and related deployment/release states once the data has been fully published.

## 2. Why are branch names and "latest" not immutable versions?

### 2.1. A branch is a mutable pointer

For example, the Git branch `main` moves over time:

~~~text
Monday:
  main -> commit A
  checkout-service at commit A
  Pact: GET /v1/orders/{id}, response 200

Tuesday:
  main -> commit B
  checkout-service at commit B
  Pact: GET /v2/orders/{id}, response 200

Wednesday:
  main -> commit C
  checkout-service at commit C
  Pact: adds requirement for field "currency"
~~~

If all three publications declare `consumer-app-version=main`, an observer cannot clearly tell **which consumer build** produced which content. Tools may have their own revision handling mechanisms, but **you should not rely on a reusable version name to replace build identity**.

More accurately:

~~~text
Branch: main
  ├─ Version A: <commit-A> → Pact A
  ├─ Version B: <commit-B> → Pact B
  └─ Version C: <commit-C> → Pact C
~~~

**A branch describes a line of development; a version describes a specific build on that line.** Branches help select relevant pacts; versions preserve the relationship with code, artifacts, and verification.

### 2.2. Misleading labels

| Label used as version | Why it is unsuitable | Replacement |
|---|---|---|
| `main`, `develop` | Ref changes after every commit | Full commit SHA or unique build ID; store branch separately |
| `latest` | Tag/container ref can always point to a new artifact | Image digest or specific version |
| Generic `SNAPSHOT` | Multiple builds can share the same name | Build version with run ID and provenance |
| `local`, `dev` | Multiple developers and CI jobs collide on the same name | ID dedicated to each individual build |
| `2026-12-12` | One day can have multiple builds | Add pipeline ID or commit |
| Reused `v2.3.0` | A tag can be moved or the artifact rebuilt | Protect tags and bind commit + artifact digest |
| Overly short truncated SHA | Can cause ambiguity in large repositories | Use full SHA or a governed length |

A release name like `2.3.0` **can be used as a version** if the process guarantees it points to **a single immutable code/artifact**. The issue is not syntax, but whether policy allows overwriting or moving it.

## 3. Strategy A — using the Git commit SHA

A Git commit is identified by an object ID; for example, a 40-character hex string for repositories using SHA-1:

~~~text
checkout-service
branch = main
commit = 7d21f0c6a1b24d849e7f731bfa62c4e0d9815a32
version = 7d21f0c6a1b24d849e7f731bfa62c4e0d9815a32
~~~

In a CI pipeline that checks out the exact commit and performs a clean build, the **full Git SHA** is a common choice that is easy to trace in history and lets you reproduce a version's source. A pipeline typically obtains the Git SHA from CI metadata or the command:

~~~bash
git rev-parse HEAD
~~~

This command is illustrative for learners; it does not need to be executed during the lesson. When using a CI provider (GitHub Actions, GitLab CI, Jenkins, etc.), prefer the **exact commit identifier variable provided for the job**. Do not fetch the SHA from the branch state after the job has started, because the branch may have already moved.

### 3.1. What a commit SHA actually guarantees

A commit SHA identifies a Git snapshot: the code and the portion of configuration stored in Git. It **does not by itself prove that the built JAR/container always has identical bytes**. Two builds from the same commit can differ because:

- Unpinned dependencies or a dependency repository changed contents.
- A base image tag such as `eclipse-temurin:21` was updated.
- The build embeds timestamps, random UUIDs, or environment details.
- Generated code/configuration from external sources changed.
- A different build profile produces a different artifact despite identical source.
- CI builds with different environment variables or feature flags.

Therefore, to achieve the goal that **the application version being tested equals the exact one being deployed**, the commit SHA must be linked to an **artifact identity** such as a JAR checksum or image digest, or use a reproducible build process that strictly controls inputs.

### 3.2. Conditions for using a SHA as a Pact application version

Use a commit SHA if:

1. Both the consumer Pact tests and the consumer artifact are built from the **same commit checkout**.
2. Provider verification runs against the provider binary of the **exact declared commit**.
3. Each commit is not casually used to label multiple builds with **different contract behavior**.
4. The pipeline records the image digest/JAR checksum to know exactly which artifact is deployed.
5. Publish commands use the SHA of the **corresponding service's code**, not an arbitrary SHA from a separate orchestration repository.

If a monorepo contains multiple services, the repository-wide commit SHA can be used for services sharing the same source snapshot. However, each service remains a **separate participant** in Pact Broker. If only one module changes, multiple services may share the same commit SHA in their version string, which does not mean they are the same application or the same artifact.

### 3.3. Commit SHA in pull requests

Some CI systems create a **temporary merge commit** to test a PR on the hypothetical merged result. That SHA differs from the HEAD SHA on the feature branch. This is not necessarily an error, but you must choose the right thing to prove:

- If testing the **merge result**, the version should identify that exact merge result source tree/build.
- If publishing the contract of the **feature branch HEAD**, the version and branch should reflect the exact HEAD being built.
- Never publish the Pact of a merge result under the feature HEAD's SHA and treat the two codebases as identical.

A safe rule: **derive the version from the source that is actually built and tested**, and preserve the provenance of the base commit, merge commit, and PR separately if the pipeline requires it.

## 4. Strategy B — using an immutable build identifier

Not every system wants the application version to be a commit SHA. Another option is to use a **unique build ID**, for example:

~~~text
participant = order-service
branch = release/2.3
gitCommit = 93a4...<full SHA>

CI run = 1842
CI attempt = 2
applicationVersion = order-service-1842-2
artifactDigest = sha256:...<digest of actual image>
~~~

The build ID must be **unique within the organization and release tooling**. If two different pipelines both start counting from 1, using a standalone number `1842` can collide. You can include the participant, pipeline identifier, run number, and attempt, or a centrally issued artifact/release identifier.

### 4.1. Distinguishing between build runs and retries

Two retries of a job may use the same code but produce different outputs or run in different environments. If CI reuses the same **run ID** across retries, verify whether that sufficiently guarantees immutability. A suggested formula:

~~~text
<service>-<pipeline-id>-<run-id>-<attempt>
~~~

Not every system is required to use this formula. What is mandatory is that **no two different artifacts may be claimed as the same version** if they could lead to different contract outcomes.

If CI provides a unique **immutable build number** for each build, the build number alone may suffice. More important than the naming format is a verifiable chain of links:

~~~text
Application version
  ↕
Git commit
  ↕
Build run / configuration
  ↕
Image digest or JAR checksum
  ↕
Pact artifact / verification result
  ↕
Deployment record
~~~

### 4.2. When to prefer a build ID over a SHA

Using a build ID is advantageous if:

- The same commit can produce multiple builds with different configurations or dependencies.
- You need to distinguish rebuilds/retries that produce different artifacts.
- CI uses a pipeline version with clear operational meaning.
- An existing artifact repository guarantees builds cannot be overwritten.
- A release is built from multiple Git/submodule sources or generated inputs.

The drawback is that looking at a build ID does not immediately reveal which commit it came from; therefore, you must store the SHA and artifact source metadata. Conversely, using a SHA enables fast code lookup but requires strict management of build consistency.

## 5. Crucial rule: one version must map stably to one application build

Immutability is not just "an unchanging version string." Semantic immutability means:

> For a given participant and application version, we always know **which code and artifact** generated the pact or underwent provider verification, and they cannot be silently replaced by another build.

Example of a violation:

~~~text
Monday:
  checkout-service version = 2.3.0-SNAPSHOT
  Artifact A
  Pact A

Tuesday:
  checkout-service version = 2.3.0-SNAPSHOT
  Artifact B (different API)
  Pact B

Wednesday:
  order-service verification is tagged with provider version B
  but the test actually runs container tag latest pointing to provider C
~~~

A single wrong step makes the evidence chain untrustworthy. If a consumer version is reused when the Pact changes, the history of consumer expectations becomes hard to interpret accurately. If the provider version does not match the artifact under test, the verification result may be misused during release evaluation.

**Operational rule:** a **tested build** should **promote the exact same artifact** across environments, rather than rebuilding from the same commit name and hoping the bytes remain identical.

## 6. Distinguishing version, branch, tag, and environment in Pact Broker

There are four independent questions:

| Question | Answered by | Example |
|---|---|---|
| Which code/build are we talking about? | **Application version** | Full commit SHA or immutable build ID |
| Which development line did it come from? | **Branch** | `main`, `release/2.3`, `feature/checkout-v2` |
| Under what name was it released? | **Git/release tag** | Protected `v2.3.0` |
| Where is it currently running? | **Environment/deployment record** | `production`, `staging` |

These attributes should not be crammed into a single field. A version may contain branch info for readability, but **the branch should still be published as separate metadata** when tooling supports it.

A feature branch has many commits; a commit can be built and deployed to multiple environments; a release tag points to one commit; an environment changes which build is deployed over time.

~~~mermaid
flowchart TD
  B["Branch: main<br/>moving pointer"] --> C1["Commit A"]
  B --> C2["Commit B"]
  C2 --> R["Build run #1842"]
  R --> I["Fixed image digest"]
  R --> V["Pact application version"]
  V --> PB["Pact Broker<br/>pact/verification"]
  I --> S["Staging"]
  I --> P["Production"]
  S --> D["Deployment record"]
  P --> D
  D --> PB
~~~

Do not interpret the existence of a `production` branch as meaning that the application version is running in production. Deployment status must be recorded separately using the appropriate Pact Broker/CI mechanism.

## 7. Java/Spring Pact consumer example: generating the version properly

Suppose **checkout-service** has Pact consumer tests in JUnit 5, writing interactions with Pact JVM and generating JSON artifacts. The pipeline needs to obtain the version from the `checkout-service` source/build itself, without using the branch name as the version.

Example metadata variables:

~~~text
PACT_CONSUMER_NAME = checkout-service
GIT_COMMIT         = 7d21f0c6a1b24d849e7f731bfa62c4e0d9815a32
GIT_BRANCH         = feature/payment-status
BUILD_ID           = 2451
APPLICATION_VERSION= 7d21f0c6a1b24d849e7f731bfa62c4e0d9815a32
PACT_BROKER_BASE_URL = <Pact Broker URL>
PACT_BROKER_TOKEN    = <secret provided by CI>
~~~

The values above are examples, not a live environment. `APPLICATION_VERSION` is computed **once** at the start of the job and reused across build, consumer test, and publish. If another step checks out source midway, verify that the version still identifies the exact source of the Pact.

### 7.1. Concept of publishing a Pact to the Broker

After Pact JVM generates JSON files into the build directory (e.g., **build/pacts**, depending on tooling), the Pact Broker CLI can publish them with the consumer version and branch.

Illustrative command example—verify syntax and the Pact Broker CLI version pinned in your project:

~~~bash
pact-broker publish ./build/pacts   --consumer-app-version "$APPLICATION_VERSION"   --branch "$GIT_BRANCH"   --broker-base-url "$PACT_BROKER_BASE_URL"   --broker-token "$PACT_BROKER_TOKEN"
~~~

With other tools, publishing can be configured via a Gradle/Maven plugin or CI task, but the **semantics** remain unchanged:

- The participant is the consumer that ran the tests.
- The version is the immutable commit/build.
- The branch is separate branch metadata.
- The Pact files genuinely come from the consumer tests of that version.
- The Broker token comes from CI secrets, not hard-coded in the repository.

**Never use `--consumer-app-version main`** just because CI checked out the `main` branch. Also, never publish a Pact taken from a previous version's cache under a new version without a source verification mechanism.

### 7.2. Build metadata sources in GitHub Actions / GitLab / Jenkins

Each platform has its own variables:

| Platform | Values to look for | Precautions |
|---|---|---|
| GitHub Actions | Checked-out commit, run ID, run attempt, ref/branch | PR merge SHA may differ from PR HEAD |
| GitLab CI | Commit SHA, pipeline ID/job ID, branch | Pipelines running on tags or merge requests have different ref semantics |
| Jenkins | Commit SHA from SCM checkout, build number, job identifier | Build numbers can collide across different jobs |
| Self-hosted CI | Checked-out revision/commit, build record ID | Do not infer version from branch instead of the built source |

In projects using build caches, ensure Pact artifacts are generated for the current revision. A leftover build directory can cause the pipeline to publish Pacts for deleted interactions. The publish process must only pick up files from the executed consumer test task and manage output lifecycle properly.

## 8. Provider verification: the version must belong to the running build

Pact provider verification in Java/Spring can be written with JUnit 5, fetching pacts from Pact Broker and verifying against a real Spring Boot server via an HTTP target. A structural example:

~~~java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void beforeEach(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void orderIsPaid() {
        // Prepare provider fixture data.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

The annotations and classes here illustrate the **verification path**; a project needs dependencies/imports and pact source configuration matching its Pact JVM version. What directly relates to this lesson is that **the version attached to the verification result must match the exact provider version running in the test**.

Some Pact JVM integrations use configuration such as `pact.provider.version` and `pact.verifier.publishResults` to publish the version/results; configuring them via system properties, Gradle, Maven, or environment variables depends on the setup and version. Consult the documentation of the toolkit you use before applying it.

### 8.1. Mapping example in CI

~~~text
order-service source checkout:
  commit: 93a4... (full SHA)

Build:
  build-id: 1842
  artifact: registry.example/order-service@sha256:<digest>

Verification:
  provider-name: order-service
  provider-version: order-service-1842-1
  test-target: exact Spring Boot instance from build artifact 1842
  selected pact: from consumer versions that need to be supported

Publish result:
  provider-version: order-service-1842-1
  result: pass/fail per pact
~~~

Do not do this:

~~~text
Provider verification runs artifact build #1842
But the provider version reported to Broker is "main"
Or reported as build #1843
~~~

In that case, an **untested** version could be mistaken for verified. Store version metadata in one place in the pipeline and pass it consistently to the verifier, result publication, and deployment.

### 8.2. When tests run against source different from the deployed artifact

If provider verification runs a Spring Boot instance from source checkout A, but the release pipeline later rebuilds a container from source A with new dependencies and deploys B, Pact Broker only has evidence for the tested build, not implicitly for B.

A stronger approach is:

1. Build **one immutable artifact**.
2. Run verification on that exact build/artifact or an equivalent output class guaranteed by policy.
3. Record the SHA/digest and build metadata.
4. Promote **that exact artifact** to staging/production.
5. Record the deployment under the proper application version.

This is the difference between **source identification** and **release provenance**.

## 9. Using branches to select Pacts without breaking versioning

Pact Broker provides mechanisms to select relevant consumer versions when the provider verifies, based on branch/tag/deployment selectors depending on the Broker and Pact JVM version. Common policies:

- Verify pacts of consumers currently **deployed or released** in the environments that need support.
- Verify the latest pact of the consumer's main branch.
- Optionally verify feature branch/PR pacts for early feedback.
- Use pending/WIP mechanisms when appropriate to transition gradually without letting new changes disrupt all provider builds; you must understand the meaning of pass/fail under the policy.

Crucially: **a branch is a filter for selecting application versions**, not an application version. For example:

~~~text
checkout-service
  Branch main:
    Version C100 → Pact P100
    Version C101 → Pact P101

  Branch feature/new-currency:
    Version F200 → Pact PF200

  Production:
    Deployed version C100
~~~

A new provider build may need to verify **P100** (to protect the consumer running in production) and **P101/PF200** (to prepare for upcoming integration), depending on policy. Checking only the latest Pact on `main` will not necessarily protect previously deployed consumers if they still depend on old behavior.

Similarly, a PR verification failure against an undeployed pact should be interpreted according to release policy: it shows the provider does not yet satisfy the new expectation, though it may not be a breaking change for currently running consumers. Do not alter the application version to a feature branch name to distinguish these two states.

## 10. Can-I-Deploy needs accurate versions and environment data

For example, before deploying `checkout-service` version **C101** to production, you need to know whether the running provider version has been verified against **C101**'s Pact.

A conceptual lookup:

~~~text
Can checkout-service version C101 deploy to production?

Broker knows:
  checkout-service C101 -> Pact P101
  order-service P45 -> verification P101: PASS
  order-service P45 -> currently deployed in production

Conclusion: compatible contract evidence exists
            (still subject to rules and managed environment data)
~~~

If the verification belongs to **order-service P44** while production is already on untested **P45**, you should not substitute P44's result for P45. If `checkout-service` is deployed with an artifact different from version C101 that published the Pact, you also cannot rely fully on C101's result.

Illustrative CLI syntax for a pre-deployment decision—use the appropriate CLI version and authentication method:

~~~bash
pact-broker can-i-deploy   --pacticipant checkout-service   --version "$APPLICATION_VERSION"   --to-environment production   --broker-base-url "$PACT_BROKER_BASE_URL"   --broker-token "$PACT_BROKER_TOKEN"
~~~

This command is only reliable when the required verification results, application versions, and deployment/release records have been recorded in the Broker. **Can-I-Deploy does not run provider tests itself** and does not replace security, performance, or smoke tests.

### 10.1. Recording deployment after actual deployment

When deployment succeeds, the pipeline can publish the deployed version using the appropriate Broker CLI or API tool. Illustrative example:

~~~bash
pact-broker record-deployment   --pacticipant checkout-service   --version "$APPLICATION_VERSION"   --environment production   --broker-base-url "$PACT_BROKER_BASE_URL"   --broker-token "$PACT_BROKER_TOKEN"
~~~

You must record this **after that version has actually been deployed successfully**, according to the system's release policy. Do not record deployment merely because the CI build passed when it has not yet deployed. On rollback, you must also reflect the running build via the appropriate environment management mechanism.

A `main` branch label cannot substitute for a deployment record. You should not say "production is on main" when the accurate statement is "production is running application version C100, image digest D100."

## 11. Comparison table: commit SHA, build ID, SemVer, and image digest

| Identifier | Immutable with proper process? | Strengths | Limitations to manage |
|---|---|---|---|
| **Full Git commit SHA** | Yes for the referenced Git contents | Easy source lookup; available in every Git CI | One commit can produce multiple different artifacts |
| **Unique build ID** | Yes when not reused or overwritten | Distinguishes rebuilds, runs, and attempts | Must trace back to source SHA, config, and artifact |
| **SemVer release tag** | Yes if tag/artifact are protected and immutable | Easy communication with release teams | Easily reused if no policy prevents it |
| **Docker image tag** | Not by default | Convenient for deployment | Mutable tag, e.g., `latest` or moving release targets |
| **Image digest** | Yes for specific image contents | Pinpoints exact image bytes | Does not itself express branch and source version |
| **Branch name** | No | Selects line of development | Can always move |
| **Timestamp** | Uniqueness not guaranteed | Easy chronological reading | Collides in parallel builds; timezone/clock skew |

A good design is to **use an application version as a SHA or build ID** in Pact Broker while storing the **artifact digest** in build/deploy provenance. You do not necessarily need to put the entire digest into the version string, as long as the version→artifact mapping is stable and traceable.

For Java/Spring applications, a Maven artifact `groupId:artifactId:version` or Gradle project version is a useful release label, but if the version has a `SNAPSHOT` suffix or the artifact repository permits overwriting, it does not satisfy immutability. You can add build metadata or use a full build number so every binary has a distinct identity.

## 12. Pitfalls with multi-module apps and parallel branches

### 12.1. Monorepo with multiple services

Suppose a Git repository contains:

~~~text
services/
  checkout-service/
  order-service/
  notification-service/
~~~

Commit R might modify only `checkout-service`. All three services may use R as a Git revision reference, which does not automatically mean all three were **built and tested** from R.

You must separate them:

~~~text
checkout-service:
  pactVersion = R
  artifactDigest = D-checkout-R
  consumer Pact tests executed

order-service:
  providerVersion = B-order-847
  artifactDigest = D-order-847
  provider verification executed
~~~

Do not publish a verification result for `order-service` version R if that job did not actually build and verify `order-service` from revision R. The participant + version identity must correspond to the work actually performed.

### 12.2. Rebased feature branch

Rebasing rewrites commit SHA history. Old commits may no longer be HEAD after a rebase, yet a Pact already published under the old version still reflects a build that occurred.

Do not manually "patch" the old application version to the new SHA. Generate and publish the Pact from the new commit under the new version, and select the branch's latest pact via the Broker mechanism if appropriate. Old history does not necessarily have to be deleted; cleanup/retention policies belong to Broker operations.

### 12.3. Moving build tags or overwritten container tags

If `registry.example/checkout:latest` shifts from image D1 to D2, a deployment declaring `latest` does not prove which artifact it runs. The pipeline must resolve the digest or an immutable release. The same applies to Git tags: protect tags and preserve the tag→commit mapping so a single release version never has multiple meanings.

### 12.4. Pact publication from a "wrong SHA" build

For example, a job checks out commit A, but a script reads `origin/main` after the branch has moved to B and uses SHA B as the version. Consequently, A's Pact is labeled as B. This is a **provenance** bug that is hard to detect because the publish command still succeeds.

Prevention: obtain the version from the job's checked-out commit at test time, without querying an external mutable ref. Carry that metadata along with the build artifact so downstream jobs do not have to re-derive it.

## 13. Illustrative scenario: breaking change caught at the right version

Suppose `checkout-service` is running in production at version C100 and calls:

~~~http
GET /v1/orders/ORD-42
Accept: application/json
~~~

It expects a response containing:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

A new version of `order-service`, P501, wants to remove the `currency` field.

| Step | Artifact/version | Evidence |
|---|---|---|
| Consumer C100 | Pact requiring `currency` | Published under C100 |
| Provider P500 | Returns `currency` | Verification passes against C100 pact |
| Provider P501 | Removes `currency` | Verification fails against C100 pact |
| Pre-deploy P501 | C100 is still running in production | P501 cannot be considered compatible with C100 |
| Resolution | Restore `currency`, or coordinate consumer upgrade | Release in an evidenced sequence |

If instead of C100 and P501 both sides used a shared `main` version, an observer might be unable to distinguish **which contract is used in production** and **which provider is deployed**. Immutable version identification makes the breaking change specifically traceable.

Another counterexample: `checkout-service` C101 no longer needs the `currency` field. Having only pact C101 pass against P501 **is not enough** to deploy P501 if C100 is still running in production and has not been migrated. You must check environment data and the actual consumer versions involved.

## 14. Connection to Spring Cloud Contract

In the Java/Spring ecosystem, **Spring Cloud Contract (SCC)** can use a Groovy/YAML DSL to generate provider tests and stub artifacts. Here, the contract is not necessarily generated from Pact consumer tests or stored on Pact Broker, yet the version identification problem remains identical.

Example of a stub artifact:

~~~text
com.example.contracts:order-service-stubs:2.3.0
~~~

If version `2.3.0` is re-uploaded multiple times with different contents, consumer tests yesterday and today could run two different stub builds despite identical dependency configurations. You must use immutable release versions, artifact repository policies, and checksums or versions with build metadata if artifacts are snapshot-like.

An SCC flow might look like:

~~~text
Contract DSL versioned in Git
  -> generated provider tests on build P
  -> build provider verified
  -> publish stubs with immutable artifact identity
  -> consumer test pins exact stub version
~~~

Pact and SCC differ in how contracts are exchanged, but share the requirement that **mutable labels must not be used to prove the compatibility of a specific binary**.

If an organization uses both Pact Broker and an SCC stub repository, it needs independent yet consistent conventions for commits, build IDs, and artifact digests. Do not assume `pacticipant version` and `Maven artifact version` are automatically identical; they can be linked via build metadata.

## 15. Recommended CI/CD workflow to protect immutability

A reference flow for each microservice:

~~~mermaid
flowchart TD
  S["Checkout source at commit C"] --> A["Select immutable application version V"]
  A --> B["Build artifact + record digest"]
  B --> T["Run unit/integration/contract tests"]
  T --> P["Publish Pact or verification result under V"]
  P --> G{"can-i-deploy<br/>to target environment?"}
  G -->|"Sufficient evidence"| D["Promote exact tested artifact"]
  G -->|"No/insufficient"| X["Stop deploy, inspect incompatibility"]
  D --> E["Record deployment of V"]
~~~

Rules to apply:

1. **Choose a version once** at the start of the build. Do not recompute it in individual jobs when branches might move.
2. **Attach the version to all related outputs:** JAR/container, test reports, pact publish, provider verification, release metadata.
3. **Never overwrite the artifact** of an already-released version; if a rebuild differs, issue a new version or use a verified equivalence process.
4. **Run tests on the actual build** to be promoted, avoiding verifying code A and then deploying code B.
5. **Publish Pacts from the exact test run** of the consumer version.
6. **Publish provider verification for the exact provider version** that ran.
7. **Update branch metadata** so the Broker can find relevant versions, without using branch instead of version.
8. **Check `can-i-deploy`** by version and target environment when sufficient records exist.
9. **Record deployment** only after actual deployment succeeds; update state accurately on rollback.
10. **Keep an audit trail** including commit, build ID, artifact digest, timestamp, and releasing user/pipeline.

Note: the flow above is a reference architecture; not every job must execute every step. A system may run tests before packaging an image or have its own provenance mechanism, as long as verification evidence remains tied to **the exact deployed code/artifact**.

## 16. Troubleshooting version issues in Pact Broker

| Symptom | Common cause | How to check |
|---|---|---|
| New Pact "overwrites" old expectations under same version | Reusing `main`/`SNAPSHOT` | Check application version at publish and actual commit |
| Provider verification passes but deployment remains uncertain | Result attached to a different provider build | Cross-check provider version, artifact digest, and deployment |
| Can-I-Deploy lacks evidence | Missing verification/deployment record or wrong selector | Check participant/version and target environment |
| New branch does not show pact | Publish missing branch metadata or selector mismatch | Check published branch and consumer version |
| PR tests Pact but release source differs | Merge commit SHA mistakenly tagged with feature SHA | Confirm Git checkout commit and CI metadata |
| Deploy image tag `latest` while Broker stores version V | Mutable tag points to another image | Resolve image digest and cross-check build provenance |
| Rebuild of same commit behaves differently | Unpinned dependencies/base image/config | Record a new build ID or ensure reproducible inputs |
| Stale Pact files from cache | Pact build directory retains old artifacts | Manage test outputs and only publish artifacts from the current run |
| Same build ID across two pipelines | ID is only locally unique | Add pipeline/repository identifier to the scheme |
| Provider test green on undeployed pact, deployed pact not selected | Selector does not cover active consumers | Add selection based on deployment/release records |

### Quick investigation checklist

When a compatibility gate yields confusing results, trace the chain:

~~~text
Consumer participant?
  -> Specific consumer version?
  -> Which commit/build generated the pact?
  -> Which Pact artifact contents?
  -> Which provider version verified that pact?
  -> Which provider artifact/digest ran the test?
  -> Verification result and timestamp?
  -> Which version is in the target environment?
  -> Is Can-I-Deploy evaluating those exact versions?
~~~

Do not manually edit version names to "match up" a pair of results. If metadata is wrong, fix the pipeline and generate proper verification evidence instead of reinterpreting old versions without proof.

## 17. Scenario exercise: choose identifiers and explain your choices

A team has three applications:

- `web-checkout`: uses GitHub Actions, built once per commit.
- `order-service`: uses Jenkins, where a commit can be rebuilt with an updated base image.
- `billing-service`: has SemVer release `2.4.0`, protected tags, and an artifact repository that forbids overwriting.

Proposal:

| Application | Recommended application version | Additional metadata |
|---|---|---|
| `web-checkout` | Full Git commit SHA | Run ID, branch, image digest |
| `order-service` | Unique build ID per pipeline/attempt | Full commit SHA, base image digest, artifact digest |
| `billing-service` | `2.4.0` if immutability is guaranteed; or immutable build ID | Git tag/commit, JAR/image checksum |

Explanations:

**Scenario 1:** `web-checkout` at commit C1 generates a Pact, but CI publishes with version `main`. After C2 is merged, why is the previous verification no longer clear enough to decide on releasing C2? Because the name `main` does not identify a single code build.

**Scenario 2:** `order-service` builds P100 and P101 from the same commit but with different dependencies. Should the same SHA be used as provider version for both? If behavior can differ, they should not be merged into the same application version without a reproducibility guarantee; choose independent build IDs or prove artifact equivalence.

**Scenario 3:** `billing-service` at tag `2.4.0` with JAR checksum X was verified. Can JAR checksum Y be deployed under the same tag `2.4.0`? If Y differs without being verified as equivalent by process, that violates the version→artifact guarantee.

**Scenario 4:** Checkout C100 is running in production; checkout C101 on `main` has a new Pact. Provider P200 only verified Pact C101. Is there sufficient basis to deploy P200? Not yet, because you must also evaluate the Pact of the **running consumer version** and any other versions that genuinely need support.

**Scenario 5:** A rollout fails and production rolls back from C101 to C100. What would Broker evidence mean if the deployment record is not updated? Subsequent decisions might rely on a version that is no longer running; environment state must reflect the actual rollback.

## 18. Checklist for applying in a Java/Spring project

- [ ] Each consumer/provider has a consistent participant name; branch names are not used instead of application names.
- [ ] Application version is a **Git commit SHA or immutable build ID**, not `latest`, `main`, or a reusable `SNAPSHOT`.
- [ ] Version is determined from the **source/build actually running tests**, not by reading a ref that has moved.
- [ ] If using a Git SHA, other build inputs are pinned or the artifact digest is recorded for traceability.
- [ ] If using a build ID, the ID is sufficiently unique across pipelines, runs, and retries.
- [ ] Version does not change when promoting the **same artifact** through staging and production.
- [ ] Pact publish passes version and branch in **two separate fields** per CLI/plugin capabilities.
- [ ] Provider verification is tagged with the exact version of the running binary/provider.
- [ ] CI does not publish stale Pacts from cache under a new version.
- [ ] Selectors consider the Pacts of consumer versions that must be supported, including currently deployed ones if policy requires.
- [ ] Can-I-Deploy is invoked with the exact version and target environment with complete Broker evidence.
- [ ] Deployment records reflect only successful deployments, including rollouts and rollbacks.
- [ ] Broker tokens are never printed to logs; credentials come from a secrets manager.
- [ ] Release tags, Maven artifacts, and container tags have corresponding overwrite-protection policies.
- [ ] Distinguish **application version**, **Pact Specification version**, **Pact JVM library version**, and **Spring Cloud Contract/stub version**.
- [ ] When tests fail or compatibility data is ambiguous, you can trace back the commit, build, artifact, pact, and verification result.

**Conclusion:** In Pact Broker, a version is only valuable when it identifies **a specific, non-reused application build**. A Git commit SHA traces the code; an immutable build ID distinguishes build executions; an artifact digest adds proof of the exact released bytes. Branch and environment are separate dimensions, not versions. When Pacts, provider verifications, and deployments are published along the same verifiable identity chain, Java/Spring systems detect and handle integration-breaking changes more accurately while avoiding using one build's test results to validate another build's deployment.
