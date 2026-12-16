# Compiling a Contract Dossier of Contracts, Versions, Verification Results, and Compatibility Matrices

## 1. Objectives and Context

A passing contract test provides only part of the evidence. When deciding whether a service version can be deployed, the team also needs to know:

- Which contracts were generated and are currently in force;
- Which consumer and provider each contract belongs to;
- Which commit and branch produced the contract;
- Which provider version verified the contract;
- Whether verification results belong to the exact build about to be deployed;
- Which consumer/provider versions are currently deployed or still supported;
- Which version pairs are compatible, unverified, or verified as failing.

This collection of information and artifacts forms a **contract dossier**. A dossier lets reviewers, release managers, and pipelines trace compatibility decisions instead of trusting a bare "tests passed" checkmark.

This lesson belongs to the **Hands-on Project** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module practices contract testing automation in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract—from writing consumer interactions to provider verification and stub generation. Learners also practice data isolation, contract version management, detecting integration-breaking changes, and wiring tests into CI/CD.

In this lesson, we compile a dossier for a system where `catalog-service` provides product information to consumers such as `order-service`, `checkout-service`, and `reporting-service`. We use Pact Broker to manage Pact versions, provider verification results, and deployment records, while retaining Spring Cloud Contract (SCC) evidence when the project uses provider-owned contract workflows.

After this lesson, you will be able to:

1. Design a traceable contract dossier structure;
2. Distinguish application versions, contract content, Pact versions, provider verification, and deployment records;
3. Generate compatibility matrices from Pact Broker data;
4. Analyze compatible, failed, unknown, and stale states;
5. Use `can-i-deploy` before release and deployment;
6. Retain SCC evidence without conflating it with Pact Broker verification;
7. Structure CI to publish the right artifacts, versions, and branches;
8. Author a release dossier complete enough to audit a deployment decision.

## 2. Why Maintain a Dossier Instead of Storing Only Contract Files?

A Pact file describes interactions between a consumer and a provider. Yet that file alone does not prove the running provider build satisfies those interactions. Provider verification results provide the proof for a concrete version pair.

Example:

~~~text
order-service version 8f31a2c
       |
       | pact: GET /api/products/SKU-123
       v
catalog-service version 91bc7e0
       |
       | provider verification: PASS
       v
Pact Broker
       |
       v
Compatibility decision
~~~

If you retain only Pact JSON, reviewers cannot tell:

- Which `order-service` commit created the Pact;
- Which `catalog-service` version verified it;
- Which application build the verification ran against;
- Whether that consumer version is deployed or merely an experimental branch;
- Whether the `catalog-service` version about to be deployed is the exact verified build.

A dossier connects artifacts and lifecycle events into an evidence chain. It answers: "Who requested what behavior, which build satisfied it, which versions are running, and what data supported the deployment decision?"

## 3. Example Architecture and Dossier Scope

Suppose there is one provider and three consumers:

| Participant | Role | Typical interaction |
| --- | --- | --- |
| `catalog-service` | Provider | Look up products by SKU |
| `order-service` | Consumer | Read product name, price, currency, and status |
| `checkout-service` | Consumer | Check whether a product is payable |
| `reporting-service` | Consumer | Read product listings for reporting |

Each consumer may depend on a different subset of fields and behaviors. `order-service` may require price and `active`; `reporting-service` may need only SKU and name; `checkout-service` may also need `currency`. Do not merge those distinct needs into a single generic "consumer version."

The dossier for `catalog-service` must link:

- Pacts published by each consumer;
- Consumer versions and branches;
- Provider versions and branches;
- Provider verification results;
- Consumer/provider deployment records;
- Compatibility matrix;
- `can-i-deploy` decisions;
- SCC contract/stub artifacts if the provider uses SCC;
- Build, commit, and CI source details.

## 4. Types of Versions That Must Be Distinguished

A common governance mistake is overloading the word "version" for multiple distinct concepts.

| Version type | Example | What does it identify? |
| --- | --- | --- |
| Application version | `catalog-service 5.8.0` | Application build/release |
| Source revision | `Git SHA 91bc7e0` | Exact source code state |
| Pacticipant version | `catalog-service / 91bc7e0` | Participant version recorded in the Broker |
| Pact content/version | Pact between `order-service` and `catalog-service` | Contract content generated by a consumer version |
| Provider verification version | `catalog-service / 91bc7e0` | Provider build that executed verification |
| SCC artifact version | `com.acme:catalog-service:5.8.0:stubs` | Published contract/stub artifact |
| Schema version | `Avro subject version 4` | Schema version under a subject |
| Deployment record | `91bc7e0 deployed to production` | Event marking a participant version deployed |

These versions relate to one another yet are not automatically identical. Application release `5.8.0` may be built from Git SHA `91bc7e0`; Pact Broker often uses the SHA as the participant version for exact traceability. An SCC stub artifact may use version `5.8.0` while carrying metadata linking it to the same source revision.

Never use the `latest` tag as the sole identifier for evidence. Tags move; immutable versions keep decisions reproducible.

## 5. What Does a Contract Dossier Contain?

A complete dossier typically comprises six groups:

1. **Contract artifacts:** Pact files, SCC contract sources, OpenAPI/schemas when in scope;
2. **Provenance:** participant, version, commit, branch, build URL, and creation timestamp;
3. **Verification evidence:** provider verification results, test reports, verifier version, and logs scrubbed of sensitive data;
4. **Compatibility matrix:** consumer/provider version pairs and the status of each pair;
5. **Deployment state:** versions currently deployed/released in each environment;
6. **Decision record:** `can-i-deploy` outcomes, applied policy, deciding person/pipeline, and approved exceptions.

Example internal dossier layout:

~~~text
contract-dossier/
  participants/
    catalog-service/
      versions/
        91bc7e0/
          build-metadata.json
          provider-verification-summary.json
          scc-stub-coordinate.txt
  contracts/
    order-service/
      8f31a2c/
        pact-reference.json
    checkout-service/
      1a7d92b/
        pact-reference.json
  decisions/
    production/
      catalog-service-91bc7e0.json
  reports/
    compatibility-matrix.csv
~~~

This illustrates how dossiers/reports can be organized. Pact Broker remains the dedicated system of record for Pact versions, verification results, branches, and deployments when using a Broker; do not build a second registry and let the two become competing sources of truth.

## 6. Pacticipants, Pacts, and Provider Verification

In Pact Broker:

- **Pacticipant** is an application participating in a contract relationship, e.g., `order-service` or `catalog-service`.
- **Pact** is the contract between consumer and provider.
- **Consumer version** identifies the build that created/published the Pact.
- **Provider version** identifies the build that executed provider verification.
- **Verification result** records whether a provider version passed or failed a specific Pact version.

A Pact can be published by many consumer versions; its contents may remain identical or evolve. The Broker tracks these versions and their relationships to select contracts for verification and compute compatibility.

Provider verification must run against the real provider application of the build under evaluation. A test running solely against a mock provider never proves the provider implementation satisfies the Pact.

## 7. Creating Stable Participant Version Identifiers

A version identifier should be:

- Immutable;
- Traceable to a source revision;
- Used consistently across Pact publishing, provider verification, and deployment records;
- Independent of developer workstation names;
- Never reused across two builds with different source code.

Git commit SHAs usually fit well:

~~~text
PACT_CONSUMER_VERSION=8f31a2c
PACT_PROVIDER_VERSION=91bc7e0
GIT_BRANCH=main
~~~

If an organization uses application versions like `5.8.0`, ensure each version represents a single immutable artifact. Never rebuild the same version with different code after publishing verification.

Store alongside it:

~~~json
{
  "application": "catalog-service",
  "applicationVersion": "5.8.0",
  "sourceRevision": "91bc7e0",
  "branch": "main",
  "buildNumber": "1842",
  "artifactDigest": "sha256:example-digest",
  "builtAt": "2026-12-12T09:00:00Z"
}
~~~

The digest here exemplifies provenance metadata. Never include tokens, passwords, or secrets in dossiers.

## 8. How Branches, Tags, Releases, and Deployments Differ

A branch indicates a line of development; a tag usually marks a source/release milestone; a deployment record indicates a version deployed to an environment. None of these can substitute for the others.

| Concept | Example | Question |
| --- | --- | --- |
| Branch | `main`, `release/5.x` | Which line of development does this version belong to? |
| Tag | `v5.8.0` | Which source/release milestone was marked? |
| Pacticipant version | `91bc7e0` | Which concrete build was tested? |
| Release record | `catalog 5.8.0 released` | Which version was released? |
| Deployment record | `catalog 91bc7e0 deployed to production` | Which version is running in the environment? |

A commit on `main` is not necessarily deployed. A version deployed to staging is not necessarily released to production. Broker selectors and deployment records must mirror actual state for the compatibility matrix to remain meaningful.

## 9. Publishing Pacts with Version and Branch

The consumer pipeline runs Pact tests and publishes artifacts with version and branch metadata. Illustrative Pact Broker CLI command:

~~~bash
pact-broker publish ./target/pacts \
  --consumer-app-version=8f31a2c \
  --branch=main \
  --broker-base-url=https://pact-broker.example.internal \
  --broker-token="$PACT_BROKER_TOKEN"
~~~

Check exact option names and authentication mechanisms against your pinned Pact Broker CLI version. Objectives of this step:

- Publish Pacts generated from the exact build;
- Attach an immutable consumer version;
- Attach the corresponding branch;
- Target the Broker for the right environment;
- Avoid printing tokens into command history or public logs.

Never publish stale Pacts left over in the build directory. Consumer pipelines must ensure artifacts come from the current source revision.

## 10. Publishing Verification Results from the Provider

Provider CI must:

1. Select Pact versions to verify;
2. Start the provider application from the exact build;
3. Prepare provider states;
4. Execute the verifier;
5. Publish verification results with the matching provider version and branch.

Illustrative Pact JVM provider verification setup:

~~~java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Provider version, branch, Broker URL, token, selectors, and result publishing options must be configured per your project's Pact JVM version. Never publish test results under a version different from the artifact about to be deployed.

## 11. Provider States and Reproducible Evidence

Provider state describes data preconditions required before verifying an interaction. Example:

~~~text
Given: SKU-123 exists and is active
When: GET /api/products/SKU-123
Then: 200 with product response
~~~

Verification records in the dossier should capture:

- State name;
- Fixture dataset/version;
- Setup/cleanup approach;
- Database/container profile;
- Provider build version;
- Test execution ID;
- Interaction outcome.

Do not store real production data in the dossier. Recording fixture identifiers or seed versions suffices for reproducibility without exposing sensitive data.

If a provider state relies on an earlier interaction, results become order-dependent. Each state should prepare its required data independently and run standalone.

## 12. Verification Results Go Beyond PASS/FAIL

A verification outcome must be understood across at least these states:

| Status | Meaning |
| --- | --- |
| Verified success | Provider version verified the Pact version and passed |
| Verified failure | Provider version ran verification and an interaction failed |
| Not verified / unknown | No verification evidence exists for the version pair |
| Pending | Verification is in progress or not yet published |
| Stale evidence | Result exists yet belongs to an older provider/consumer version, not the current build |

Exact displayed status labels depend on Broker/API/CLI versions. For release decisions, **unknown does not mean pass**. A version pair lacking verification results cannot be treated as proven compatible.

Verification results bind to a specific consumer Pact version and provider version pair. If provider code changes after verification, old results do not automatically certify the new build.

## 13. Structure of a Verification Record in the Dossier

Example internal summary:

~~~json
{
  "provider": "catalog-service",
  "providerVersion": "91bc7e0",
  "providerBranch": "main",
  "consumer": "order-service",
  "consumerVersion": "8f31a2c",
  "consumerBranch": "main",
  "pactPublishedAt": "2026-12-12T08:10:00Z",
  "verifiedAt": "2026-12-12T09:12:00Z",
  "result": "success",
  "interactionCount": 2,
  "buildUrl": "https://ci.example.internal/build/1842",
  "sourceRevision": "91bc7e0"
}
~~~

This is an audit summary, not a canonical Pact Broker schema. Never alter Broker data directly to fabricate such records; fetch data from the Broker API/reports and store references or exports per policy.

## 14. What Is a Compatibility Matrix?

A compatibility matrix expresses relationships between consumer versions and provider versions. Each cell answers: has this provider version been verified against the Pact produced by that consumer version, and what was the outcome?

Example:

| Consumer version | `catalog 5.7.0` | `catalog 5.8.0` | `catalog 5.9.0-rc1` |
| --- | --- | --- | --- |
| `order 8f31a2c` | PASS | PASS | UNKNOWN |
| `checkout 1a7d92b` | PASS | FAIL | UNKNOWN |
| `reporting 2bc88f1` | PASS | PASS | PASS |

Interpretation:

- `order 8f31a2c` passed with `catalog 5.7.0` and `5.8.0`; no evidence yet for `5.9.0-rc1`.
- `checkout 1a7d92b` passed with `5.7.0` yet failed with `5.8.0`; a provider change may break an interaction checkout requires.
- `reporting 2bc88f1` passed with all three provider versions.

A matrix is not a spreadsheet filled in manually by developers. With Pact, Pact Broker holds Pact, verification, and deployment data to query relevant version pairs. Internal reports may display matrices, sourced directly from the Broker to avoid divergence.

## 15. PASS, FAIL, and UNKNOWN in the Matrix

| Status | Evidence | Deployment implication |
| --- | --- | --- |
| `PASS` | Successful provider verification exists for the version pair | Compatibility proven for tested Pacts |
| `FAIL` | Failed provider verification exists | Incompatible per tested interactions |
| `UNKNOWN` | No valid result exists | Compatibility not yet proven |

An `UNKNOWN` cell can happen because:

- Consumer has not published its Pact;
- Provider has not run verification;
- Provider version has not been published;
- Pact selectors missed the consumer version;
- Verification result was published under the wrong provider version;
- Broker lacks required deployment/release metadata;
- Pipeline is still running or publish failed.

Never convert `UNKNOWN` to `PASS` by editing reports manually. Supply missing evidence or resolve through release policy.

## 16. Which Consumer Versions Does the Matrix Depend On?

A provider generally does not need compatibility with every historical consumer version ever built. It needs compatibility with versions currently deployed or covered by organizational support commitments.

Example:

~~~text
Consumer order-service:
  8f31a2c -> deployed production
  7c9d112 -> deployed staging
  4ab00d1 -> retired

Consumer checkout-service:
  1a7d92b -> deployed production
  0d9c111 -> retired
~~~

If the provider is about to deploy to production, selectors/policies must cover `order 8f31a2c` and `checkout 1a7d92b`. `order 7c9d112` may also be needed if the same provider version must stay staging-compatible. Retired versions can drop out of deployment gates once their support windows close.

Excluding a version from selectors is a support-lifecycle decision, never a trick to make builds pass. It must be backed by deployment/retirement evidence.

## 17. Consumer Version Selectors

Pact Broker supports selecting Pact versions by branch, deployed/released status, and other version-dependent rules. The goal is picking the exact set of consumer versions the provider must verify.

Conceptual policy example:

~~~text
For catalog-service verification:
  include consumer versions currently deployed
  include consumer main branch version
  include supported release branches
  exclude retired versions after support window
~~~

Never assume the "latest Pact" is the only Pact worth verifying. Production consumers may run older versions than `main`. If the provider verifies only `main`, deployments can break live production consumers.

Selectors must be reviewed alongside release policy: document which branches are release branches, who marks versions deployed/released, and when versions retire.

## 18. can-i-deploy Is a Decision Based on Broker Data

`can-i-deploy` asks Pact Broker whether a participant version may be deployed to an environment based on relevant Pact versions, verification results, and deployment records.

Example:

~~~bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version 91bc7e0 \
  --to-environment production \
  --broker-base-url=https://pact-broker.example.internal \
  --broker-token="$PACT_BROKER_TOKEN"
~~~

Adapt exact flags to your pinned Pact Broker CLI version. Meaning:

- Participant is `catalog-service`;
- Version is the concrete build about to be deployed;
- Environment is `production`;
- Broker evaluates consumer versions recorded as deployed/released along with matching verification evidence.

When deploying a consumer, participant/version are `order-service` and its consumer version. Never substitute the `latest` tag for a version.

## 19. can-i-deploy Does Not Automatically Know Real Deployments

The Broker can decide accurately only if pipelines update deployment records faithfully. After deployment succeeds, record the version and environment.

Example:

~~~bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version 91bc7e0 \
  --environment production \
  --broker-base-url=https://pact-broker.example.internal \
  --broker-token="$PACT_BROKER_TOKEN"
~~~

If deployment succeeds without recording, the Broker may keep assuming the old version is deployed. If recorded prior to actual deployment and deployment fails, the Broker may mistakenly believe the new version is live.

The safe order is usually:

1. Run `can-i-deploy` first;
2. Deploy the exact versioned artifact;
3. Confirm deployment succeeded;
4. Record deployment for the environment;
5. Monitor health and roll back if needed.

If a deployment rolls back, update deployment records using your Broker/version mechanism so state reflects the version actually running.

## 20. Release Records vs. Deployment Records

A deployment record states which version is running in an environment. A release record can indicate a version released through an organizational release process even when deployment topologies differ.

Do not conflate the two events:

- A released artifact is not necessarily running in production;
- A version deployed to staging is not necessarily released;
- Rollbacks must update deployed state;
- Retired versions must not keep getting selected as active consumers.

Conventions for recording deployments and releases must be consistent across pipelines. If the team skips one record type, document that policy and avoid assuming the Broker holds that data.

## 21. Dossier for a Provider Release

Example release dossier for `catalog-service 5.8.0`:

~~~text
Participant: catalog-service
Application version: 5.8.0
Source revision: 91bc7e0
Branch: main
Artifact digest: sha256:...
Target environment: production

Consumer versions selected:
  order-service: 8f31a2c
  checkout-service: 1a7d92b
  reporting-service: 2bc88f1

Verification:
  order-service: PASS
  checkout-service: PASS
  reporting-service: PASS

can-i-deploy:
  result: allowed
  checked-at: build-generated

Deployment:
  result: pending
~~~

After deployment succeeds, the dossier updates with the deployment result and record reference. Never pre-fill production deployed status prior to rollout.

## 22. Dossier for a Consumer Release

Consumer release dossier for `order-service`:

~~~text
Participant: order-service
Version: 8f31a2c
Branch: main
Provider dependency:
  catalog-service
Pact:
  published: yes
  pact version: broker reference
Provider verification:
  catalog-service 5.8.0: PASS
can-i-deploy:
  target: production
  result: allowed
Deployment:
  not yet recorded
~~~

Consumers require evidence of compatible provider versions before deployment when policy mandates it. After deployment, the pipeline records the `order-service` version in `production` so future provider releases know which consumer version is running.

## 23. Distinguishing the Pact Matrix from the SCC Matrix

Pact Broker models participant versions, Pact versions, provider verification results, and deployment records to generate a compatibility matrix.

Spring Cloud Contract follows a different workflow:

- Provider owns contract files;
- Maven/Gradle plugin generates provider tests;
- Build may publish a stub artifact;
- Consumers use Stub Runner to fetch stubs by coordinates/version;
- CI archives test reports and artifact metadata.

An SCC stub artifact does not automatically become a Pact Broker Pact or verification result. You cannot take a Maven coordinate and assume the Broker will add a `PASS` cell to the Pact matrix.

If a project uses both:

| Evidence | Primary system of record |
| --- | --- |
| Pact consumer Pact | Pact Broker |
| Pact provider verification | Pact Broker |
| Pact deployment records | Pact Broker |
| SCC contract source | Provider repository |
| SCC generated test report | CI artifacts/reports |
| SCC stub JAR | Maven/Artifact repository |
| SCC compatibility summary | CI/release dossier aggregated by pipeline |

The dossier can link these sources via application version, Git SHA, build URL, and artifact digest. Do not pretend they share one protocol or compatibility engine.

## 24. Managing SCC Stub Artifact Versions

Example stub artifact coordinates:

~~~text
com.acme:catalog-service:5.8.0:stubs
~~~

Where:

- `groupId` identifies organization/module;
- `artifactId` identifies provider artifact;
- `version` ties to contract release/build;
- classifier `stubs` identifies stub contents.

The dossier should link the stub artifact to:

- Git SHA of `catalog-service`;
- SCC contract source revision;
- Generated provider test result;
- Maven repository location;
- Build ID;
- Publication timestamp.

Consumer tests should pin explicit versions. Using dynamic versions or `latest` can cause the same consumer commit to run against different stubs across two builds.

## 25. A Dossier Aggregates Multiple Sources Without Becoming a Second Source of Truth

A release dossier can store links/references to:

- Pact Broker Pact page;
- Provider verification result;
- Pacticipant version;
- Deployment record;
- SCC build report;
- Stub artifact coordinates;
- Git commit;
- CI run;
- Artifact digest.

Do not duplicate every Pact JSON file, log, and schema into a single spreadsheet when the Broker and artifact repository already store them. Store durable references and snapshot details needed for auditing.

When exporting a matrix for reporting, record:

- Snapshot timestamp;
- Source Broker/environment;
- Selected consumer versions;
- Evaluated provider version;
- Selector policy;
- `unknown`/`fail`/`pass` statuses;
- Links to source evidence.

A matrix is a point-in-time snapshot. Whenever new Pacts publish or deployment records change, re-query the matrix.

## 26. CI Pipeline: Consumer Publish

Consumer pipeline:

~~~text
Checkout order-service commit
        |
        v
Build + unit tests
        |
        v
Run Pact consumer tests
        |
        v
Generate pact files
        |
        v
Publish pact with version + branch
        |
        v
Store build metadata + artifact reference
        |
        v
Query can-i-deploy before consumer deployment
~~~

Key conditions:

- Pact files are generated from tests of the current commit;
- Consumer version is immutable;
- Branch metadata is accurate;
- Broker endpoint matches the target environment;
- Tokens come from a secret store;
- Build reports retain publish results/references;
- Never publish Pacts from stale directories.

## 27. CI Pipeline: Provider Verify

Provider pipeline:

~~~text
Checkout catalog-service commit
        |
        v
Build application + test fixture
        |
        v
Resolve selected consumer pacts
        |
        v
Start provider application
        |
        v
Prepare provider states
        |
        v
Run provider verification
        |
        v
Publish result with provider version + branch
        |
        v
Run can-i-deploy for target environment
        |
        v
Deploy exact verified artifact
~~~

The published provider version must match the deployed artifact digest/version. If rebuilt after verification, treat it as a new build and produce fresh evidence unless the process guarantees artifact immutability and deploys the exact verified artifact.

## 28. Avoiding Race Conditions Between Publish, Verify, and Deploy

Multiple pipelines may run concurrently:

- `order-service` publishes a new Pact;
- `catalog-service` verifies Pacts;
- `checkout-service` deploys;
- `catalog-service` releases.

If the provider queries the Broker before the consumer finishes publishing a Pact, the verification run can miss the newly created contract. If the deployment decision runs before verification results publish, the outcome can be `unknown`.

Solutions:

1. Publish Pacts before triggering provider verification, or set up re-triggers when new Pacts arrive;
2. Wait for the verification job to finish and confirm results published;
3. Run `can-i-deploy` only once Broker data is complete;
4. Deploy the exact tested artifact version;
5. Record deployment after rollout succeeds.

Never use fixed sleeps for synchronization. Use pipeline dependencies, job statuses, or Broker queries with bounded timeouts and retries.

## 29. Matrix with Multiple Consumers and One Provider

Example `catalog-service 5.8.0`:

| Consumer | Version | Pact verification | Deployed? | Must support? |
| --- | --- | --- | --- | --- |
| `order-service` | `8f31a2c` | PASS | Yes | Yes |
| `checkout-service` | `1a7d92b` | PASS | Yes | Yes |
| `reporting-service` | `2bc88f1` | FAIL | No | Yes, `main` branch |
| `legacy-batch` | `4d0c9a0` | UNKNOWN | No | No, retired |

Interpretation:

- `order` and `checkout` are in production, both passing;
- `reporting` `main` branch fails—even though undeployed, it can block the gate if policy requires the provider to keep `main`-branch consumers green;
- `legacy-batch` is retired and excluded from selectors once its support window closed.

Do not declare `catalog 5.8.0` compatible merely because two deployed consumers pass if release policy still requires `reporting`'s `main` branch.

## 30. Matrix with Multiple Provider Versions and Rollout

A consumer may need comparison against different provider versions across environments:

| Consumer version | Catalog staging | Catalog production | Catalog candidate |
| --- | --- | --- | --- |
| `order 8f31a2c` | PASS | PASS | PASS |
| `checkout 1a7d92b` | PASS | PASS | FAIL |

The provider candidate fails `checkout`. Even though the candidate passes `order`, it is ineligible for deployment while `checkout` remains deployed in production and supported.

Matrices help uncover:

- Provider changes breaking a consumer;
- Candidates lacking verification;
- New consumer versions passing while old production consumers fail;
- Staging running a different version from production;
- Rollback targets no longer compatible with new consumers.

On rollback, also evaluate compatibility against the version that will run afterward; never assume old versions are automatically safe for new consumers.

## 31. Stale Verification and Artifact Mismatch

A provider verification result may pass yet fail to represent the artifact about to deploy:

~~~text
Verification:
  provider version = 91bc7e0
  artifact digest = sha256:AAA

Deployment candidate:
  provider version = 91bc7e0
  artifact digest = sha256:BBB
~~~

Same version string yet different digests is a red flag: the same version may have been rebuilt from altered sources or dependencies. The dossier should bind versions to artifact digests and CI runs.

Principles:

- Never reuse participant versions across different code;
- Never publish verification from one build and deploy an unverified rebuild;
- Pin dependencies and build environments;
- Keep artifacts immutable;
- On any rebuild, issue a new version/build identity and re-verify.

## 32. Managing Unknown and Pending

`Unknown` commonly appears when first onboarding consumers/providers, standing up a new Broker, or before pipelines publish complete metadata.

Do not:

- Treat `unknown` as `pass`;
- Drop selectors to dodge contract failures;
- Publish fake verification results;
- Use placeholder versions;
- Record deployments before deploying.

Do:

1. Identify why evidence is missing;
2. Run consumer tests and publish Pacts;
3. Run provider verification;
4. Verify version/branch/participant names;
5. Re-run `can-i-deploy`;
6. If an emergency exception is required, use a formal approval workflow with owner, rationale, and expiration.

Exceptions do not alter the technical fact that compatibility was not proven.

## 33. Retaining Evidence and Audit Trails

A useful dossier answers:

- Who / which CI job created the contract?
- Which commit does the contract belong to?
- Which provider build ran verification?
- How many interactions were verified?
- Were any interactions skipped or pending?
- Under which policy did selectors choose consumer versions?
- Who / which CI job made the `can-i-deploy` decision?
- Which artifact digest was deployed?
- When was the deployment record created?
- Were there any rollbacks or overrides?

Retain metadata and links without storing secrets or sensitive payloads. When preserving test logs, mask `Authorization`, cookies, PII, payment information, and confidential data.

## 34. Release Dossier Template

Template suitable for pull requests or release tickets:

~~~markdown
# Contract release dossier

## Candidate
- Participant: catalog-service
- Application version: 5.8.0
- Source revision: 91bc7e0
- Branch: main
- Artifact digest: sha256:...
- Target environment: production

## Consumer versions in scope
- order-service: 8f31a2c (deployed)
- checkout-service: 1a7d92b (deployed)
- reporting-service: 2bc88f1 (supported main)

## Pact verification
| Consumer | Version | Result | Evidence |
| --- | --- | --- | --- |
| order-service | 8f31a2c | PASS | Broker link |
| checkout-service | 1a7d92b | PASS | Broker link |
| reporting-service | 2bc88f1 | PASS | Broker link |

## SCC evidence
- Contract source revision: 91bc7e0
- Generated test result: PASS
- Stub coordinate: com.acme:catalog-service:5.8.0:stubs

## Deployment decision
- can-i-deploy: allowed
- Broker snapshot time: build-generated
- Decision job: CI run 1842
- Deployment record: pending
~~~

After deployment:

- Record the deployment record reference;
- Record the actual artifact digest;
- Record the environment;
- Record the rollout completion timestamp;
- On rollback, record the new version becoming active.

## 35. Dossier Review Checklist

- [ ] Participant names are consistent across code, Broker, and pipelines.
- [ ] Consumer versions are immutable and trace back to commits.
- [ ] Provider versions are immutable and trace back to commits.
- [ ] Branch metadata is accurate.
- [ ] Pact artifacts come from the current build.
- [ ] Pacts are published to the Broker for the right environment.
- [ ] Provider verification runs against the real application.
- [ ] Provider states are independent and reproducible.
- [ ] Verification results publish under the exact provider version.
- [ ] Verification reports specify per-interaction pass/fail.
- [ ] Consumer selectors cover deployed/supported versions.
- [ ] Matrix distinguishes `PASS`, `FAIL`, and `UNKNOWN`.
- [ ] `Unknown` is never treated as `pass`.
- [ ] Deployment records reflect actual environment state.
- [ ] `can-i-deploy` runs before deployment.
- [ ] Deployed artifact matches the verified artifact.
- [ ] Artifact digests/build metadata are preserved.
- [ ] SCC contract sources and stub artifacts carry clear independent versions.
- [ ] SCC evidence is never confused with Pact Broker verification.
- [ ] Secrets and sensitive data do not appear in the dossier.
- [ ] Exceptions carry an owner, rationale, and expiration.
- [ ] Matrix snapshots include timestamps and selector policies.
- [ ] Rollback targets are also evaluated for compatibility.

## 36. Exercise: Reading a Matrix Before Deployment

Provider `catalog-service` candidate `6.0.0` has these results:

| Consumer | Version | Result | Deployment |
| --- | --- | --- | --- |
| `order-service` | `a11b220` | PASS | `production` |
| `checkout-service` | `b32c110` | UNKNOWN | `production` |
| `reporting-service` | `c88d020` | PASS | `main` branch |
| `legacy-import` | `d00aa91` | FAIL | `retired` |

### Task A — Can It Deploy to Production?

**Guiding answer:** Cannot conclude allowed yet. `checkout-service` is deployed in production yet `UNKNOWN`, meaning missing evidence. `legacy-import` `FAIL` is retired and may fall outside selectors if retirement is recorded and its support window ended. Check whether policy requires `reporting`'s `main` branch; `reporting` currently `PASSES`.

### Task B — Resolving checkout UNKNOWN

Check:

1. Did `checkout` version `b32c110` publish its Pact?
2. Did provider selectors include that Pact?
3. Did `catalog 6.0.0` execute verification?
4. Did results publish under the exact provider version?
5. Does the Broker hold accurate deployment records for production `checkout`?

After identifying the cause, supply verification evidence and re-run `can-i-deploy`.

### Task C — Handling legacy FAIL

Never delete the `FAIL` result. Confirm `legacy-import` is genuinely retired, with no remaining deployments or support obligations. If a scheduled batch job still runs, it cannot be excluded from compatibility scope merely because its name contains `legacy`.

### Task D — Recording the Decision

The release dossier must record:

- Consumer versions in scope;
- Result for each pair;
- Selector policy;
- Rationale for excluding `legacy-import` if permitted;
- `can-i-deploy` result;
- Provider artifact digest;
- Deployment record after rollout.

## 37. Exercise: Detecting Provenance Mismatches

CI records:

~~~text
Pact provider verification:
  provider version = 91bc7e0
  build = 1842
  artifact digest = sha256:AAA

Deployment:
  provider version = 91bc7e0
  build = 1847
  artifact digest = sha256:BBB
~~~

**Issue:** Same participant version yet different builds and digests. You cannot rely on verification from build `1842` to claim build `1847`'s artifact was verified.

**Fix:** Use immutable version identities per build/artifact, or ensure deployment fetches the exact artifact digest from build `1842`. If build `1847` is a new artifact, run provider verification and `can-i-deploy` with a new version.

## 38. Exercise: Distinguishing Pact and SCC Evidence

A release dossier contains:

~~~text
Pact:
  order-service pact published
  catalog-service verification PASS

SCC:
  generated provider tests PASS
  stub artifact com.acme:catalog-service:5.8.0:stubs published
~~~

What do these results prove?

- Pact `PASS` proves the provider version satisfied the verified Pact version.
- SCC generated tests `PASS` proves the provider build satisfied the executed SCC contracts.
- The stub artifact provides consumers a test response defined in the SCC contract.
- Publishing the stub artifact does not by itself prove consumer Pact compatibility.
- Passing SCC tests does not automatically produce a Pact Broker verification result.

The dossier can combine both while keeping their sources and meanings distinct.

## 39. Summary

**A safe deployment decision connects contracts, participant versions, verification results, deployment state, and the compatibility matrix.** Pact Broker provides central data for Pact versions, provider verifications, and deployment records; `can-i-deploy` evaluates candidate versions against relevant consumer versions. Spring Cloud Contract adds provider-owned contracts, generated tests, and stub artifacts with their own lifecycle.

~~~mermaid
flowchart TD
    A["Consumer build + Pact tests"] --> B["Publish pact with version/branch"]
    B --> C["Pact Broker"]
    D["Provider build"] --> E["Verify selected pacts"]
    E --> F["Publish verification result"]
    F --> C
    G["Deployment records"] --> C
    C --> H["Compatibility matrix"]
    H --> I["can-i-deploy"]
    I --> J{"Allowed?"}
    J -->|Yes| K["Deploy exact verified artifact"]
    K --> L["Record deployment"]
    L --> C
    J -->|No or unknown| M["Investigate / verify / migrate"]
~~~

Three principles to remember:

1. **Versions must be traceable.** Use immutable identities and link them to source revisions, builds, and artifact digests.
2. **Verifications must bind to exact version pairs.** A `PASS` on an older provider build never certifies a new build; `UNKNOWN` is not `PASS`.
3. **The matrix must reflect actual deployments.** Consumer selectors and deployment records must be accurate so `can-i-deploy` evaluates the true set of supported consumers.

When dossiers contain clear provenance, contract artifacts, verification evidence, and deployment state, Java/Spring teams can review releases on solid evidence, diagnose mismatches quickly, and maintain compatibility decision histories across CI/CD.
