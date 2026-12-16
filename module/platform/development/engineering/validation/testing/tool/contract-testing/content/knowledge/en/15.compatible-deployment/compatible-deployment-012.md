# Limitations of `can-i-deploy` When Broker Deployment Data Is Incomplete

**Pact Broker `can-i-deploy`** helps answer a very specific question: *does this application version have sufficient compatibility evidence with relevant application versions running in the target environment?* The tool computes its answer from **Pact artifacts, provider verification results, and deployment/release records published to the Broker**.

Consequently, `can-i-deploy` results are only trustworthy when Broker data reflects reality. If CI forgets to record a deployed consumer, attaches a wrong provider version, fails to update a rollback, or skips publishing verification results, the Broker misses an essential piece of the picture. In that state, the outcome is insufficient to conclude deployment safety—even if the command exits cleanly or displays no explicit mismatch.

In **Java/Spring** systems using Pact JVM, Pact Broker, and Spring Cloud Contract, view `can-i-deploy` as an **evidence-based decision gate**, not an automated production state scanner. This lesson covers how the Broker builds the compatibility matrix, what missing deployment data hides, how to record deployments and rollbacks, how to classify insufficient-evidence results, and how to structure CI/CD to prevent false greens.

## 1. What Does `can-i-deploy` Check?

Pact Broker stores contracts between consumers and providers alongside provider verification results for version pairs. When querying `can-i-deploy`, you supply **participant**, **application version**, and **target environment**. The Broker uses the data it knows to identify relevant application versions in that environment and verify whether corresponding contracts passed verification.

System example:

- `checkout-service` is a consumer calling `order-service`'s API.
- `order-service` is a provider returning order data.
- `notification-service` is also a consumer receiving data from `order-service` over another integration.
- Target environment is `production`.

When preparing to deploy a new provider version of `order-service`, the question is: is this version compatible with **consumers recorded as running in production**? When preparing to deploy a new consumer version of `checkout-service`, the question is: is that consumer version compatible with **providers recorded in production**?

~~~mermaid
flowchart TD
  C["Consumer version<br/>checkout-service C42"] --> P["Pact artifact<br/>C42 → order-service"]
  P --> V["Provider verification<br/>order-service P18"]
  V --> R["Verification result<br/>PASS / FAIL"]
  D1["Deployment record<br/>checkout-service C42<br/>production"] --> M["Pact Broker Matrix"]
  D2["Deployment record<br/>order-service P18<br/>production"] --> M
  P --> M
  R --> M
  M --> Q["can-i-deploy<br/>version + environment"]
  Q --> O["Deployable / Not deployable /<br/>Unknown or insufficient evidence"]
~~~

**The Broker does not query Kubernetes, ECS, VMs, or service registries to ask which versions are running.** CI/CD or deployment platforms must report deployment/release events via appropriate commands/APIs. The Broker constructs its matrix from the data it receives.

## 2. Why Are Deployment Records a Mandatory Part of the Picture?

Pact verification answers: *does provider version P satisfy consumer version C's pact?* Yet `can-i-deploy` needs extra context: *which consumer/provider versions pertain to the environment we are about to modify?*

A deployment record tells the Broker which environment a participant version was deployed into. When a provider is about to deploy, the Broker needs to know which consumer versions are running to select contracts needing protection. When a consumer is about to deploy, the Broker needs to know which provider versions serve the target environment to verify compatibility against them.

| Data in Broker | Question answered | If missing |
|---|---|---|
| Consumer Pact and consumer version | Which APIs/messages does this consumer version require? | No contract expectations available to check |
| Provider verification result | Which pacts did this provider version satisfy? | No provider compatibility evidence |
| Consumer deployment record | Which consumer versions run in the environment? | Provider may remain unaware a production consumer needs protection |
| Provider deployment record | Which provider versions serve the environment? | Consumer may not know which real provider it must match |
| Exact participant names | Which contract pair do both sides belong to? | Data fails to link into matching consumer/provider pairs |
| Immutable application version | Which exact build was published/verified/deployed? | Results may attach to different code |
| Accurate environment | Does deployment belong to staging or production? | Broker may evaluate the wrong version set |
| Branch metadata (when using selectors/pending) | Which development line does the version belong to? | Pact selection or pending calculation may err, though it does not replace deployment records |

**Having Pacts and green verifications is not enough for `can-i-deploy` to understand environments.** If deployment events go unrecorded, the Broker may not know who to compare against.

## 3. The Compatibility Matrix Joins Multiple Evidence Types

Minimal data falls into three groups:

1. **Pact:** which interactions consumer version C described for provider P.
2. **Verification:** whether provider version P ran against consumer version C's pact and what resulted.
3. **Deployment:** which environment recorded version C or P.

Simplified matrix example:

| Consumer | Consumer version | Provider | Provider version | Verification | Deployment context |
|---|---|---|---|---|---|
| checkout-service | C42 | order-service | P18 | PASS | C42 and P18 recorded in production |
| notification-service | N11 | order-service | P18 | PASS | N11 and P18 recorded in production |
| checkout-service | C43 | order-service | P18 | FAIL | C43 undeployed; new pact under test |
| checkout-service | C42 | order-service | P19 | PASS | P19 undeployed; evaluating provider deployability |

The table illustrates relationships only, not internal Broker database structure. The Broker stores multiple pact revisions, verification results, and deployment histories; `can-i-deploy` uses them to construct the relevant relationship set for the queried environment and version.

### 3.1. Deploying a Consumer and Deploying a Provider Query Opposite Directions

| Version about to deploy | Deployed versions to examine | Required evidence |
|---|---|---|
| Consumer `checkout-service C43` | Relevant provider versions recorded in target environment | C43's pact verified PASS by those provider versions |
| Provider `order-service P19` | Relevant consumer versions recorded in target environment | Provider P19 verified PASS against those consumer versions' pacts |

Thus, missing consumer deployment records can cause provider deployment checks to overlook an active consumer. Missing provider deployment records can leave consumer deployment checks unaware of which provider version truly requires support.

## 4. Incomplete Data Scenarios That Skew Results

### 4.1. Production Consumer Unrecorded

Scenario:

- `checkout-service C42` runs in production.
- C42 has a pact requiring `status` and `currency` in responses.
- Consumer CI forgot to invoke `record-deployment` post-deploy.
- `order-service P19` removes field `currency`.
- Provider verification has no passing result for pact C42.

If the Broker does not know C42 is deployed in production, querying P19 deployability may **omit compatibility obligations toward C42**. This is a serious risk: the provider gets evaluated on an incomplete consumer set.

### 4.2. Production Provider Unrecorded

Scenario:

- `order-service P18` runs in production.
- `checkout-service C43` is about to deploy.
- P18 has no passing verification against pact C43.
- P18's deployment record is missing or logged in a different environment.

The Broker lacks complete data to determine the actual provider version C43 will call. Depending on the query and remaining data, the matrix may omit rows, report insufficient evidence, or give an outcome not reflecting production. **Never treat seeing no mismatch as proof of compatibility.**

### 4.3. Verification Result Unpublished

Provider tests ran locally or in CI and passed, yet the pipeline had verification publishing disabled, an expired token, or skipped the publish step.

Consequently, the Broker holds no evidence for that provider version. `can-i-deploy` cannot infer tests passed from Jenkins/GitHub Actions logs it never received.

### 4.4. Published Under Wrong Application Version

Provider verification ran image build P19, yet published results attached to version P18. The Broker may show P18 verified even though artifact P18 differs from P19.

This is a **provenance** error. Versions must identify the exact application build tested; branch names, `latest`, or reused strings cannot guarantee that.

### 4.5. Rollback Unrecorded

Production rolled back from P19 to P18, yet the Broker still lists P19 as the current deployment. When a new consumer prepares to deploy, the Broker may evaluate against the wrong running provider version. Conversely, if CI records P18 before rollback genuinely completes, data is wrong too.

### 4.6. Inconsistent Participant Names or Environments

Examples that easily sever links:

- Pact specifies provider `order-service`, yet deployment pipeline records `orders-api`.
- Staging deployments recorded under `production`.
- One job uses `prod` while another uses `production`, treated by the Broker as two separate environments.
- Consumer pact published under an old app name after renaming participants.
- A microservice in a monorepo uses the repository orchestration version instead of the service's own version.

Every identifier must be governed as a standardized identity, never chosen ad hoc per pipeline.

## 5. “No Data” Does Not Equal “Compatible”

When data is incomplete, actual outcomes vary by query, Pact Broker version, participant selection, and record states. You might encounter:

- An explicit verification failure.
- No verification result yet for the relevant version pair.
- No matching pact or participant version found.
- Missing deployment records to identify running version sets.
- Matrix lacking enough data to conclude.

Therefore, distinguish three operational meanings:

| Operational outcome | Meaning | How to handle |
|---|---|---|
| **Compatible / success** | Required relationships have passing verification evidence per Broker data | May pass contract gate if other gates pass |
| **Not compatible / failure** | Mismatch or verification failure exists within evaluated versions | Stop deploy, analyze, and fix contract/provider/consumer |
| **Unknown / insufficient evidence** | Missing required pacts, verifications, deployments, or metadata | Supply missing evidence; never interpret as success |

Depending on CLI/Broker version and query shape, missing-data cases appear with varying messages or statuses. Never rely solely on UI green/red indicators or short log snippets; inspect **matrix results, reasons, and the versions included in evaluation**.

A safe CI policy is **fail-closed on unknown states** at critical deployment gates: if running participants and their contract relationships cannot be proven, never auto-deploy as though passing evidence existed. If the organization permits exceptions, exceptions must be logged and approved via a separate release workflow.

## 6. `record-deployment` Must Execute After Deployment Truly Succeeds

Pact Broker does not directly observe infrastructure. CI/CD must publish deployment events once it knows **which artifact actually entered the environment**.

Illustrative Pact Broker CLI command:

~~~bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
~~~

Variables must be supplied via pipeline/secret stores. Never hard-code tokens in repositories or print them in logs.

Correct sequence:

1. Select an immutable application version.
2. Build artifact and record digest/checksum.
3. Run unit, integration, and provider contract verification on that exact artifact/build.
4. Run remaining release gates.
5. Deploy artifact into environment.
6. Confirm deployment success per platform criteria.
7. **Record deployment** with exact participant, version, and environment.

Never call `record-deployment` at the start of a pipeline or as soon as build starts. If deploy fails yet the Broker already recorded the new version, environment data runs ahead of reality.

### 6.1. Consumers Need Deployment Records Too

Example consumer pipeline after successful rollout:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
~~~

Recording only provider deployments while forgetting consumer deployments leaves the Broker blind to running consumers needing provider protection on future releases.

**Both sides must record deployments** when genuinely deployed and when the organization relies on environment-aware deployment records for `can-i-deploy`.

## 7. Rollbacks, Canaries, and Multiple Serving Versions

### 7.1. Rollback Must Update Actual State

Suppose production:

~~~text
Initially:
  order-service P18 running

Deploy:
  P19 enters production successfully
  Broker records P19

Rollback:
  P19 suffers operational errors
  traffic returns to P18
~~~

Once rollback genuinely finishes, the deployment system must record **the version currently deployed** per your Broker workflow and capabilities. Recording P19 without updating when reverting to P18 causes `can-i-deploy` to evaluate stale data.

Do not wipe deployment history merely to simplify the matrix. History aids traceability; what must stay accurate is current deployment status and release/deployment events recorded per Broker semantics.

### 7.2. Canary or Blue/Green

During rollouts, multiple provider versions may coexist:

~~~text
production:
  order-service P18 -> 90% traffic
  order-service P19 -> 10% traffic
~~~

As long as P18 still takes requests from consumers, P19 passing contracts is insufficient to declare all of production compatible. Ensure deployment record models and queries reflect **all still-serving versions**, per Broker environment capabilities and organizational rollout conventions.

Never record P19 as if P18 vanished while P18 still serves traffic. Once rollout completes, update deployment records to reflect post-rollout state.

### 7.3. Retried Deployment Jobs

If the same version redeploys due to job retries, pipelines must avoid creating conflicting states or tying a different artifact to the same version. If the artifact changed, assign a fresh version/build identifier. Deployment task idempotency and event recording rules must be designed together.

## 8. Verification Results Must Belong to the Exact Version Tested

A provider verification result is evidence for **one provider version** against a specific **pact content**. Example:

~~~text
Provider participant: order-service
Provider version: P19
Provider branch: main

Consumer pact:
  checkout-service C42
  pact content: H42

Provider verification:
  H42 vs P19 -> PASS
~~~

If tests ran container digest D19 yet published version P18, results do not prove P18 behaves identically. If tests ran source P19 yet published under branch `main`, data can get conflated or misread.

Rules to uphold:

- Application version is a full commit SHA or immutable build ID.
- Branch is published in dedicated branch metadata if workflows use branch selectors/pending.
- Provider verification publishes results for the exact version tested.
- Pacts are fetched from the right participant/version/selectors.
- CI stores links between application versions and artifact digests.
- Never reuse a version across two behaviorally different artifacts.

### 8.1. Publishing Results Does Not Create a Deployment Record

These are two distinct events:

| Event | What it proves | When recorded? |
|---|---|---|
| Publish provider verification | Provider version was tested against pact with an outcome | After verification runs |
| Record deployment | Application version entered an environment | After deployment genuinely succeeds |
| Record release (if used) | Version was distributed per workflow release semantics | Once actual release is confirmed |

Provider verification passing **does not mean the provider deployed**. A deployment record **does not mean the provider verified**. `can-i-deploy` requires both distinct evidence types to answer properly.

## 9. Branch, Tag, and Environment Do Not Replace Deployment Records

Metadata frequently confused:

| Metadata | Used for | Does not prove |
|---|---|---|
| Git branch `main` | Development line | Which version runs in production |
| Git tag `v2.3.0` | Source/release label | Which environment deployed successfully |
| Application version `P19` | Build identity | That the build deployed |
| Pact verification result | Compatibility with verified pact | Provider is serving traffic |
| Environment `production` | Managed deployment set | System actually runs the right version without recording |
| Container tag `latest` | Mutable image reference | Which immutable artifact digest runs |

Branches and tags help the Broker select pacts or track releases per workflow, yet **`can-i-deploy` targeting an environment requires corresponding deployment records**. Never substitute `record-release` for `record-deployment` when the question is “which version is currently deployed in production?”. Release and deployment have distinct semantics; match events to the managed workflow.

## 10. End-to-End Example for Java/Spring

Suppose:

- Consumer `checkout-service` runs Spring WebClient with Pact JVM consumer tests.
- Provider `order-service` runs Spring Boot.
- Pact Broker stores pacts and verification results.
- GitHub Actions or Jenkins runs CI/CD.
- Docker images are identified by digest.

### 10.1. Consumer Pipeline

~~~text
Checkout source commit C43
  -> Build/test checkout-service
  -> Consumer Pact test calls real WebClient against Pact mock server
  -> Publish pact:
       participant = checkout-service
       version = C43 (immutable)
       branch = main
  -> Deploy image digest D43 to production
  -> Wait for deployment success
  -> record-deployment(checkout-service, C43, production)
~~~

If Pact publishing passes yet deployment fails, **do not record C43 deployment** as a running version. The pact can remain in the Broker and the provider can verify it; that still does not make it a production consumer.

### 10.2. Provider Pipeline

~~~text
Order source build P19
  -> Build artifact/image digest DP19
  -> Provider verification downloads pacts from Broker
  -> Checks relevant deployed consumer versions
  -> Verifies responses on provider P19
  -> Publishes verification result for P19
  -> can-i-deploy(order-service, P19, production)
  -> If sufficient evidence and other gates pass:
       deploy exact digest DP19
       confirm rollout
       record-deployment(order-service, P19, production)
~~~

When checking provider deployment, consumer deployment records are especially critical: if checkout C43 is running yet unrecorded, the provider pipeline might skip a compatibility obligation.

### 10.3. JUnit 5 Configuration Does Not Replace CI Metadata

A provider verification class may look like:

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

This is an illustrative structure; dependencies, imports, selectors, and Broker authentication must match the project's Pact JVM version. **Test classes do not know which version deploys to production.** CI must supply immutable provider versions and enable result publishing. Another job or deployment step records the environment.

## 11. Limits `can-i-deploy` Cannot Solve by Itself

Even when the Broker holds complete pacts, verifications, and deployment records, `can-i-deploy` only evaluates **compatibility under contracts and versions known to the Broker**. It does not verify all release conditions.

| Risk | Does `can-i-deploy` auto-detect it? | Additional control |
|---|---|---|
| API response violates verified pact | Detectable via published verification failures | Accurate provider verification |
| Production consumer missing deployment record | Cannot detect missing records vs real production | Reconcile infrastructure with Broker |
| Deployment record points to wrong version | Cannot verify actual running artifact | Image digest/runtime inventory |
| Incompatible DB schema migration | No, unless affecting a tested contract | Migration compatibility tests |
| Feature flag disables consumer-needed field | Cannot know runtime config without matching interaction | Config/feature flag validation |
| Auth/authz beyond tested interactions | Incomplete | Security tests |
| Performance, latency, throughput | No | Load/performance tests |
| Kafka topics, retries, ordering, delivery | No if pact only verifies payload | Broker integration/E2E tests |
| DNS, gateways, network policies, prod TLS | No | Deployment smoke/E2E |
| Consumer never published pact or selector missed it | Cannot verify unprovided expectations | Governance and selector reviews |
| Provider deployed wrong artifact post-verify | Cannot compare digest against runtime | Artifact promotion/provenance |

A `can-i-deploy` result **never replaces** readiness probes, smoke tests, security scans, migration checks, rollout health, or production monitoring.

## 12. Specific Scenarios: Which Decisions Can Missing Data Cause?

| Scenario | Impact on matrix | Action before deploy |
|---|---|---|
| Unrecorded production consumer C42 | Provider check may skip pact C42 | Record exact C42 after reconciliation; run provider verification |
| Unrecorded production provider P18 | Consumer check misses current provider | Record P18 in exact environment; verify consumer pact |
| Unpublished verification of P19 | Broker lacks evidence for P19 | Publish result from provider CI with exact version |
| Published P19 result while tests ran P20 | Evidence attached to wrong build | Fix pipeline version provenance and re-verify |
| Rolled back P19 to P18 yet record stays P19 | Broker reflects false current state | Update deployment after successful rollback |
| Staging recorded as production | Environment matrices mixed | Standardize environment names and fix recording workflow |
| Production consumer never published a pact | Broker unaware of its contract needs | Add consumer Pact and publish exact version |
| Old consumer version stopped running yet record remains | May retain an obsolete obligation | Update deployment/release state per workflow; keep history |
| Canary runs P18 and P19 yet records only P19 | Misses one serving version | Record completely per supported deployment model |
| Participant renamed without mapping | Pacts and deployments fail to link | Plan participant rename/migration deliberately |

**Never alter Broker data just to make commands go green** without confirming reality. Deleting consumer C42's record merely so provider P20 passes `can-i-deploy` hides compatibility obligations rather than solving bugs.

## 13. Recording Deployments and Releases: Use the Right Semantics

Pact Broker provides operations to record release/deployment events. In environment-aware workflows, illustrative command:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
~~~

Providers record similarly with their own participant/version after successful deployment.

**`record-release`** is used when organizations need to record versions distributed per Broker-supported release semantics; it should not substitute for deployment events if `can-i-deploy` checks versions genuinely deployed in an environment. How release and deployment combine depends on app type and release workflow; standardize policy so the Broker understands which versions are deployed/released.

### 13.1. When Not Yet Using Environment-Aware Workflows

Some older Brokers/CLIs or legacy projects use **tags** to represent environments and releases. That pattern may persist in legacy systems, yet tags and environments should not be mixed haphazardly.

If a project uses `--to production` instead of `--to-environment production`, verify exact semantics of your operating CLI/Broker version. When migrating to environments, plan data and pipeline normalization carefully; never assume legacy tag records automatically convert into new deployment records.

## 14. Designing Fail-Closed CI When the Broker Lacks Data

A safe pipeline must distinguish:

- **Verification failure:** verified mismatch exists.
- **Unknown/insufficient data:** insufficient pacts, deployments, or verifications to conclude.
- **Broker/CI error:** Broker unreachable, bad token, CLI error.
- **Success:** required relationships were evaluated with passing verifications.

Never lump the first three into “pass with warnings”.

A reference policy:

~~~text
can-i-deploy result:
  success:
    Permit passing contract gate; other gates still apply.

  failure / not deployable:
    Stop deployment.
    Inspect pact, consumer/provider versions, and mismatch.

  unknown / insufficient evidence:
    Stop or require audited exception decision.
    Inspect deployment records and verification results.

  Broker/CLI/network error:
    Stop contract gate or apply bounded retries.
    Never treat lost connectivity as compatibility success.
~~~

If an environment permits manual overrides, record:

- Approver and timestamp.
- Consumer/provider versions.
- Environment and artifact digest.
- Reason for missing data or exception justification.
- Expiration and remediation actions.
- Results of supplementary tests executed.

Overrides must never silently replace verification results or fabricate deployment records.

## 15. Diagnosing Confusing `can-i-deploy` Results

| Signal | Possible cause | Investigation path |
|---|---|---|
| Command reports deployable despite new prod consumer | Missing consumer deployment record or wrong participant/environment | Reconcile running service list with Broker |
| Command lacks data despite passing provider tests | Verification unpublished or version mismatch | Check provider version and publish results |
| Consumer check cannot find provider | Missing provider deployment record or wrong environment | Verify real deployment and record |
| Provider check misses consumer | Missing consumer records, un-selected/unpublished pact | Check consumer deployment and pact publication |
| Post-rollback yet matrix still checks new version | Deployment event not updated | Record actual version post-rollback |
| Only staging passes, production unknown | Each environment maintains its own deployment set | Record production and verify target environment |
| Main branch has new pact unseen by deploy check | Branch selectors do not replace deployment records | Check pact publication, branch metadata, and deployments |
| CLI exits with unexpected code | CLI/Broker version or unknown/failure distinctions | Read full output and version docs |
| Broker unavailable yet pipeline green | Wrapper script ignores errors or sets `continue-on-error` | Fix fail-closed policy and logging |
| P19 verified yet P20 deployed | Build/deploy provenance drifted | Promote identical immutable artifacts and digests |

### Traceability Checklist

When in doubt, check in order:

1. Is the queried participant a consumer or provider?
2. Is the application version immutable and tied to the exact build?
3. Is the target environment named accurately and managed consistently?
4. Have all relevant participants running in the environment been recorded?
5. Has the consumer published the pact needing protection?
6. Does provider verification hold results for that exact pact content and provider version?
7. Were those results published to the right Broker?
8. Are rollbacks, canaries, and actively serving versions reflected?
9. Does `can-i-deploy` target the right environment/selectors, and is the output genuine success?

Never check only the final line “deployable: yes”. Confirm **which exact version set produced the conclusion**.

## 16. Relation to Spring Cloud Contract

**Spring Cloud Contract (SCC)** has its own workflow: contract DSLs are versioned, generated provider tests verify implementations, and stub artifacts are published for consumer tests. It does not use Pact Broker Matrix or `can-i-deploy` by default.

Even so, SCC shares the same provenance problem:

- Which stub version is the consumer using?
- Which provider build ran the generated contract tests?
- Which stub artifact was released?
- Which provider build is deployed in each environment?
- Which consumer versions currently depend on the provider?

If an organization uses both Pact and SCC, standardize a reliable deployment inventory or release metadata system, yet never assume an SCC verification result appears inside Pact Broker automatically. **Each contract source needs its own evidence and tooling.** Deployment recording can be unified at the CI/CD layer, while contract verification semantics remain distinct.

## 17. Analysis Exercise: Provider Wants to Deploy P21

Production currently has:

~~~text
checkout-service C42
notification-service N11
order-service P18
~~~

Broker records:

| Contract pair | Verification on provider P18 | Deployment records |
|---|---|---|
| C42 → P18 | PASS | C42 and P18 recorded in production |
| N11 → P18 | PASS | N11 and P18 recorded in production |

New provider P21 ran tests:

| Contract pair | Verification on P21 |
|---|---|
| C42 → P21 | PASS |
| N11 → P21 | PASS |

However, the pipeline **has not published** P21's verification results yet. When running `can-i-deploy` P21 to production, the Broker lacks sufficient fresh evidence for P21. You cannot infer P21 is compatible merely because local test reports show PASS.

Once exact verification results publish, P21 can be evaluated per Broker data. If `can-i-deploy` succeeds and other gates pass, the pipeline deploys exact artifact P21. Only after rollout succeeds is P21 recorded in production.

### Variant A: Missing C42 Deployment

If C42 still runs in production yet its deployment record is missing, the matrix might include only N11. P21 passing against N11 **does not prove P21 is compatible with C42**. Reconcile deployment inventory and restore accurate records before deciding.

### Variant B: Rollback

P21 deployed yet had to roll back to P18. If the Broker still records P21 as current, a new consumer's `can-i-deploy` may check against the wrong provider. Update deployment records after rollback succeeds so Broker state matches production.

### Variant C: Provider P21 Passes Yet Wrong Image Deploys

CI verified P21 on digest DP21, yet rollout used mutable tag `latest` which shifted to digest DP22. Verification results do not prove DP22. Use immutable digests and promote the exact tested artifact.

## 18. Checklist for Operating `can-i-deploy`

- [ ] Consumer and provider participant names stay consistent across Pact, CI, and deployment records.
- [ ] Application versions are immutable commit/build IDs mappable to artifact digests.
- [ ] Consumers publish Pacts under exact consumer versions; provider verifications publish results under exact provider versions.
- [ ] Result publishing is enabled and publish errors are never ignored.
- [ ] Every successful deployment records the exact participant, version, and environment.
- [ ] Both consumers and providers are recorded; never record providers alone.
- [ ] Deployment recording happens after rollout genuinely succeeds.
- [ ] Rollbacks update the serving version after rollback completes.
- [ ] Canaries/blue-green setups reflect all versions still receiving traffic.
- [ ] Environment names stay consistent; legacy tags are never mixed with environment-aware workflows.
- [ ] Branches/tags are never substituted for deployment records.
- [ ] Inspect the Pact contents, verification results, and deployment set actually evaluated by `can-i-deploy`.
- [ ] Unknown/insufficient-data states are never automatically interpreted as success.
- [ ] Broker/CLI/network failures are never converted by wrapper scripts into green exit codes.
- [ ] An audited manual override workflow exists if the organization truly requires one.
- [ ] Periodic reconciliation checks runtime inventory/orchestrator against Broker deployment records.
- [ ] Non-contract limits like security, DB migrations, feature flags, transport, and performance have separate gates.
- [ ] When renaming participants, environments, or versioning schemes, update CI/CD via a planned migration.

## 19. Official Documentation for Reference

The pages below describe Broker semantics, deployment records, environments, and `can-i-deploy`. Specific CLI syntax and features vary with the Pact Broker/CLI version operated by your project:

- [Pact documentation — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Pact documentation — Environments](https://docs.pact.io/pact_broker/advanced_topics/environments)
- [Pact documentation — Recording deployments](https://docs.pact.io/pact_broker/recording_deployments_and_releases)
- [Pact documentation — Provider verification results](https://docs.pact.io/pact_broker/advanced_topics/provider_verification_results)
- [Pact documentation — Pact Broker CLI](https://docs.pact.io/pact_broker/client_cli)

**Conclusion:** `can-i-deploy` can only make reliable decisions when the Broker knows **which Pacts were created, which provider versions verified them, which consumer/provider versions are deployed, and which environments they belong to**. A missing deployment record can drop a compatibility obligation; a missing verification result removes evidence; recording wrong versions or omitting rollbacks decouples the matrix from reality. In Java/Spring and CI/CD, publish immutable versions, publish verification results, record deployments after successful rollouts, and reconcile periodically against runtime inventory. **Missing data does not mean safe**: insufficient-evidence states must be addressed explicitly before permitting deployment.
