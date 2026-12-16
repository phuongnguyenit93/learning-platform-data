# Tracking Unverified Integrations and Stale Evidence

A consumer/provider integration may appear to run fine yet still lack sufficient evidence for safe release. A consumer published a Pact that the provider has not yet verified; provider tests passed but results were never published to Pact Broker; or verification passed earlier, yet the consumer just updated its Pact or the provider produced a new build. "Seeing no errors" is not synonymous with "compatibility proven."

Operating contract testing requires tracking both **the existence of evidence** and **the relevance of that evidence to the versions considered for deployment**. Pact Broker stores Pacts, versions, branches, verification results, and deployment/release records to connect these facts. Teams must assign immutable identities to every build, select the right Pacts for verification, re-trigger provider verification on changes, and handle missing evidence per release policy.

This lesson belongs to the **Operations and Governance** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. The module practices automating contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract (SCC), from consumer interactions to provider verification and stub generation, while reinforcing data isolation, versioning, breaking-change detection, and CI/CD integration. The content focuses on monitoring unverified integrations, recognizing stale evidence, and establishing workflows to restore verifiable status.

**Objective:** classify evidence gaps; identify why a verification no longer applies to a candidate; manage version/branch/deployment metadata; automatically trigger provider verification; use Pact Broker and `can-i-deploy` as release gates; separately track SCC evidence; and build dashboards, alerts, and SLAs per integration.

## 1. Four Operational States to Distinguish

Do not label integrations merely as "verified" or "not verified." Classify them specifically:

| State | Meaning | Action |
|---|---|---|
| No contract yet | Broker lacks a Pact for the tracked consumer/provider pair | Check consumer tests, publication, and ownership |
| Pact present, unverified | Contract published, no matching provider result yet | Trigger provider verification |
| Verification FAIL | Provider verified and failed to satisfy Pact | Inspect mismatch, fix implementation, or coordinate contract change |
| PASS but stale/irrelevant | Result ties to different Pact content/provider version than current candidate | Re-verify candidate or prove artifact unchanged |
| Relevant PASS | Verification exists for Pact content and provider version tied to decision | Proceed with release evaluation per policy |

"No contract yet" differs from "contract present, unverified." The former may mean the consumer has not published, wrong provider name, or unregistered integration; the latter is a post-publication evidence gap.

**UNKNOWN is not PASS.** Missing results only mean no evidence is recorded for the current decision. It neither proves provider compatibility nor automatically proves incompatibility.

## 2. Evidence Must Bind to the Exact Target

A verification result is meaningful when it answers:

1. Which consumer created the Pact?
2. Which Pact content/version did the provider verify?
3. Which provider application version ran verification?
4. Does the result apply to the deployed version or candidate under evaluation?

A service name alone is insufficient. "`pricing-service` passed" lacks context. You must know pricing version P-204 verified the Pact of checkout version C-109, and which exact Pact content was tested.

```mermaid
flowchart LR
    C[Consumer version C-109] --> P[Pact content]
    P --> V[Provider verification]
    S[Provider version P-204] --> V
    V --> R[PASS or FAIL result]
    R --> B[(Pact Broker)]
    D[Deployment records] --> B
    B --> G[Release decision]
```

Verification is evidence of a check between specific Pact content and a specific provider implementation. It is not a permanent certification for the entire service.

## 3. When Does Evidence Become Stale or Irrelevant?

Evidence gaps can arise when:

- Consumer publishes new Pact content that the provider has not verified.
- Provider gets a new build while only an earlier build ran verification.
- Consumer changes branch/version while provider selectors still fetch an older Pact.
- Provider verification passes yet fails to publish results to the Broker.
- Builds reuse an old version string for different code, causing identity to misrepresent actual implementation.
- Deployment records point to a different provider version than the one verified.
- Pacts are verified from a different Broker, environment, or selection policy than the release pipeline.
- Verification suite gets skipped, loads zero interactions, or verifies an unintended subset.
- Wrong candidate version or Pact content is selected.

Distinguish "old in time" from "no longer relevant." A verification months old can still be valid if Pact content and provider version are unchanged, identities are immutable, and policy permits reuse. Conversely, yesterday's verification can be irrelevant if the consumer just published a new Pact or the provider built a new version.

## 4. Consumer/Provider Version Matrix

Pact Broker links Pact versions and verification results so teams can see which consumer/provider pairs are verified.

Illustrative example:

| Consumer version | Pact content | Provider version | Result | Interpretation |
|---|---|---|---|---|
| C-109 | Q-109 | P-204 | PASS | This pair is verified |
| C-110 | Q-110 | P-204 | Missing | New consumer, missing provider verification |
| C-109 | Q-109 | P-205 | FAIL | New provider candidate fails Pact |
| C-110 | Q-110 | P-206 | PASS | New candidate pair verified |

Codes Q-109/Q-110 are illustrative labels for Pact content, not mandatory Broker version fields.

Do not infer P-206 verified all checkout Pacts just because it passed C-110. Nor infer C-110 is compatible with P-204 because C-109/P-204 passed. Every decision must rely on the Pact content and provider version evaluated by the Broker.

## 5. Establishing Immutable Identity per Build

Pact Broker needs to know which version represents which application build. A Git commit SHA is a solid choice as an immutable source revision identifier. Unique build numbers also work if commit mappings are fully preserved.

Consumer pipeline:

```bash
export CHECKOUT_VERSION="$(git rev-parse HEAD)"
export CHECKOUT_BRANCH="$(git branch --show-current)"
export PACT_BROKER_URL="http://localhost:9292"
```

Provider pipeline:

```bash
export PRICING_VERSION="$(git rev-parse HEAD)"
export PRICING_BRANCH="$(git branch --show-current)"
```

Never use generic versions like `dev`, `latest`, `main`, or `local` across different builds. Branches are metadata describing development lines; they do not replace version identity.

If two distinct builds publish under the same version string, the Broker cannot distinguish verified code from deployed code. Immutable version rules must be enforced in pipelines.

### 5.1. Recording build-to-commit mappings

Beyond the version sent to the Broker, build metadata should store application name/version, Git commit SHA, branch, build URL/ID, Pact artifact identifier, provider verification report, tool versions, test suite revision, and deployment record if applicable. Such metadata helps investigate results months later.

## 6. Branch Metadata and Pact Selection

Branch metadata tells the Broker which branch published a Pact. It guides Pact selection along development lines and avoids verifying Pacts unrelated to a candidate.

Common workflow:

- Consumer pipeline publishes the Pact with consumer version and branch.
- Provider pipeline verifies Pacts from matching branches or policy-selected sets.
- Main branch is configured properly so the provider tracks primary active contracts.
- Release pipeline checks deployed/released versions in relevant environments.

Do not assume branch names share identical semantics across repositories. A consumer may use `main` while a provider uses `trunk`; each pacticipant needs its main branch configured appropriately. Missing or wrong branch metadata can cause selectors to skip new Pacts or pick out-of-scope Pacts.

When the Broker holds a new Pact yet provider verification fails to run, check whether the consumer version/branch published; which branch/tag/environment the provider selector targets; whether the Pact has the right provider name; whether consumer list/tag filters are outdated; and whether the pipeline uses the right Broker URL and credentials. Do not fix state handlers before the verifier even selects the interaction containing that state.

## 7. Triggering Verification on New Pacts

Consumer publication is a natural trigger to ask the provider to verify the newly arrived Pact. This can use Broker webhooks/events or pipeline orchestration.

```mermaid
flowchart TD
    A[Consumer test passes] --> B[Publish pact with version and branch]
    B --> C[Broker receives new pact]
    C --> D[Trigger provider verification]
    D --> E[Provider selects relevant pact]
    E --> F[Run state setup and HTTP verification]
    F --> G[Publish result with provider version]
    G --> H[Update compatibility evidence]
    H --> I{Evidence complete and PASS?}
    I -->|Yes| J[Continue release evaluation]
    I -->|No| K[Create evidence gap or failure alert]
```

Triggers can invoke the provider CI pipeline via webhooks, event listeners, or orchestration jobs. Do not mark verification complete just because a pipeline was triggered. Wait for the provider job to finish and confirm results published.

If multiple consumers publish continuously, triggers can coalesce over a short window or let the provider pipeline select all relevant Pacts. Record the selected commit/Pact version to prevent a job from accidentally verifying freshly overwritten content.

## 8. Triggering Verification on New Provider Builds

A new provider build can change behavior even when consumer Pacts stay unchanged. Provider pipelines therefore must verify relevant Pacts before release.

1. Build provider candidate with an immutable version.
2. Resolve the Pact set per branch/environment policy.
3. Run provider verification against the candidate.
4. Prepare independent, deterministic provider states.
5. Publish verification results tagged with the provider version.
6. Check the candidate against the Broker.
7. Advance the release only when evidence meets policy.

If a new provider build changes non-API code, decisions still follow policy. Verification may be reused when version/artifact identity is genuinely identical; never automatically mark a new build PASS merely because an older build passed.

## 9. Missing Verification Differs from Verification FAIL

| Situation | Meaning | Resolution |
|---|---|---|
| No result | No evidence yet | Trigger/retry verification or investigate publication |
| Result FAIL | Mismatch evidence exists | Analyze request/response/state and fix change |
| PASS for old Pact | Old content verified | Check whether new Pact needs verification |
| PASS for old provider | Old build satisfies Pact | Verify new provider candidate if version differs |
| No Pact | Unregistered contract or wrong selection | Check consumer publication and pacticipant names |
| Verification skipped | Suite provides incomplete evidence | Fix filters/selectors/test config and rerun |

Do not endlessly retry a FAIL caused by an actual mismatch. Retries help only for transient infrastructure failures such as Broker unavailability, unready test databases, or interrupted provider test environments.

## 10. Verifying Results Actually Published

Provider tests may pass locally while the Broker holds no result. The release pipeline still lacks evidence.

Verify the verifier ran expected Pact interactions; the publication flag is enabled; the provider version is passed into the test process; the Broker URL is correct; tokens carry publish permissions; test runners do not swallow publication errors; reports reflect verified interaction counts; and the Broker shows results tied to the expected provider version.

Pact JVM setups commonly pass system properties matching the pinned version:

```bash
mvn -pl pricing-service test \
  -Dpactbroker.url="$PACT_BROKER_URL" \
  -Dpact.provider.version="$PRICING_VERSION" \
  -Dpact.provider.branch="$PRICING_BRANCH" \
  -Dpact.verifier.publishResults=true
```

Exact property names and forwarding into forked test JVMs must match the project's Pact JVM version. When Surefire/Failsafe forks JVMs, ensure properties reach the test runtime.

Do not treat passing console output as proof the Broker stored the result. Check both the provider report and the Broker record.

## 11. Reading `can-i-deploy` as a Release Decision

`can-i-deploy` checks whether an application version can deploy to an environment given the Pacts/verifications and deployment records known to the Broker.

```bash
pact-broker can-i-deploy \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --to-environment test \
  --broker-base-url="$PACT_BROKER_URL"
```

Results are meaningful only when the Broker knows which versions are deployed in environments and relevant Pacts. If deployment records are unrecorded, the Broker cannot automatically know exact running consumer/provider versions.

Distinguish candidates passing policy-selected Pacts; failing consumer Pacts; missing results for relevant Pacts; and lacking required deployment context. Pipelines must retain command output, exit code, candidate version, target environment, and Broker URL used.

### 11.1. Recording deployments after successful deploy

```bash
pact-broker record-deployment \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --environment test \
  --broker-base-url="$PACT_BROKER_URL"
```

Record only after deployment finishes and the actual running version is confirmed. Never record pre-deploy or log a candidate version if deployment rolled back to an earlier version. On rollback, update deployment state to reflect the actual running version.

## 12. Evidence Freshness: Time Is Not the Only Criterion

Evaluate evidence relevance across three axes:

| Axis | Question |
|---|---|
| Contract content | Has Pact content changed since verification? |
| Provider implementation | Is the candidate provider version the exact version verified? |
| Deployment context | Do tested consumer/provider versions match the release target environment? |

Timestamps help detect stalled pipelines or anomalous results, yet never replace identity. A recent result might bind to the wrong provider version; an older result may remain valid if contracts and provider artifacts are unchanged.

Freshness policies may enforce a maximum age for systems needing periodic verification, but such thresholds are organizational governance rules, not technical defaults of Pact. Avoid forcing re-verification of every Pact solely because days passed if artifacts are unchanged and policy allows reuse; equally, never retain PASS indefinitely when code/versions change.

## 13. Detecting Stale Evidence After Consumer Pact Changes

Consumers may publish new Pacts when adding interactions; changing request method/path/header/body; altering matchers or required response fields; changing provider states/parameters; or deleting interactions the provider once verified.

When Pact content changes, prior verification results do not automatically prove new content compatibility. Confirm the Broker holds results for the exact Pact content chosen by candidate selection.

For example, C-109 expects `amount` in the response; C-110 adds `currency`. P-204 previously passed C-109. That does not automatically verify P-204 returns `currency` per Pact C-110.

Workflow: confirm Pact C-110 published; inspect new content/branch in Broker; trigger provider verification on relevant provider versions; check result publication; maintain an evidence-gap state until results arrive; and update release decisions per the new version/content pair.

## 14. Detecting Stale Evidence After Provider Build Changes

New provider versions can alter controller mappings/status codes, DTO/Jackson serialization, security filters, exception handlers, database migrations/queries, feature flags, or downstream integrations affecting responses.

If P-204 passed yet candidate P-205 differs in source/build identity, P-204's result is not verification for P-205. Run provider verification on P-205 for direct evidence.

If teams wish to skip re-verification for changes deemed non-contract-impacting, that decision must sit inside an auditable policy: code scope, dependency impact, risk classification, approver, and rationale. Never reuse version strings to trick the Broker into thinking P-205 is P-204.

## 15. Integrating Spring Cloud Contract Evidence into Governance

Spring Cloud Contract and Pact can jointly protect integrations, though evidence arises through different mechanisms:

- Pact consumer tests generate Pacts, publish to Pact Broker, and the provider verifier publishes verification results.
- SCC contracts usually live in producer sources/artifacts; plugins generate provider tests and stubs.
- SCC generated provider tests run inside provider builds; stub artifacts carry distinct versions for consumer integration tests.
- SCC results are typically stored via CI test reports/build artifacts and stub artifact repositories.

Do not assume Pact Broker automatically merges SCC generated test results into a single Pact matrix. If using both, create a shared evidence index in CI/release dashboards:

| Evidence | Source of truth | Metadata to retain |
|---|---|---|
| Pact content | Pact Broker | Consumer version, provider, branch, Pact content |
| Pact provider verification | Pact Broker | Provider version, Pact content, result |
| SCC generated provider tests | CI test report | Producer version, contract revision, suite result |
| SCC stub artifact | Maven/Gradle artifact repository | Group/artifact/version, checksum |
| Consumer test against SCC stub | CI test report | Consumer version, stub version/checksum |
| Deployment state | Pact Broker/environment platform | Application version, environment, deployment time |

Release gates can require both Pact and SCC evidence when architectures use both, without misattributing sources or meanings across results.

## 16. Integration Dashboards and Alerting

Dashboards should display one row per consumer/provider pair:

| Consumer | Provider | Consumer candidate | Provider candidate | Pact status | Verification | Deployment context |
|---|---|---|---|---|---|---|
| `checkout-service` | `pricing-service` | C-110 | P-205 | New Pact available | Missing | `test` runs P-204 |
| `order-service` | `inventory-service` | O-81 | I-34 | Pact present | FAIL | `staging` runs I-33 |
| `billing-service` | `account-service` | B-55 | A-92 | Pact present | PASS | Versions match candidates |
| `portal-service` | `profile-service` | W-19 | PR-21 | No Pact yet | UNKNOWN | Unidentified |

This is example dashboard design data, not actual Broker output.

Useful metrics include unverified new Pacts; provider candidates missing Pact-set verifications; open FAILs; UNKNOWN integrations before release; evidence age per Pact/provider version; failed publications; skipped verification pipelines; percentage of releases blocked by missing evidence; and time from Pact publication to provider verification.

Alerts should map to concrete actions: new Pact unverified past SLA; provider candidate FAILing deployed consumer's Pact; failed result publication; missing branch metadata; deployment records mismatching live versions; skipped verifications; evidence exceeding freshness policy; or unavailable Broker/database. Group alerts by integration, version, and root cause; auto-close once matching evidence publishes. Never close real mismatches merely via retries.

## 17. Workflow for Resolving an Evidence Gap

When the dashboard flags `checkout-service`/`pricing-service` as missing verification, proceed in order:

1. **Identify candidates:** record consumer version, provider version, and environment under review.
2. **Check Pact:** confirm Pact exists with the right branch/content.
3. **Check publication:** did the consumer publish succeed?
4. **Check provider selection:** does the provider pipeline select this Pact?
5. **Check test execution:** did provider verification actually execute interactions?
6. **Check state setup:** did state handlers and fixtures complete?
7. **Check HTTP results:** were there provider response mismatches?
8. **Check result publication:** did the Broker receive results for the right provider version?
9. **Evaluate deployment context:** does the Broker know which versions run in the environment?
10. **Update release decision:** relevant PASS, FAIL, or UNKNOWN per policy.

Each step must record evidence or conclusions. Never edit Pacts, alter versions, or bypass gates solely to turn a dashboard green.

## 18. Retries, Ownership, and SLAs

Retries are valid for transient infrastructure failures: Broker unavailability; PostgreSQL restart/timeout; interrupted CI workers; expired tokens; unready provider test environments; or network failures publishing results.

Distinguish test execution from result publication. If provider tests PASS yet publishing fails, retry publication via supported mechanisms or re-run verification to produce fresh evidence. Never manually fabricate PASS records without backing test reports. If results already published, check the Broker before retrying; keep logs, build IDs, Pact selections, and provider versions.

Every integration needs owners:

- Consumer owner: generate/publish Pacts with accurate versions.
- Provider owner: run verification and fix mismatches.
- Platform owner: Broker availability, credentials, and event delivery.
- Release owner: enforce gates and confirm deployment records.

SLAs can define maximum time from Pact publication to provider verification, FAIL resolution times, and Broker recovery times. Production may require pre-release verification; feature branches might allow brief pending periods. Numbers must be set by the organization per risk, not hardcoded as universal Pact rules.

## 19. Avoiding Practices That Produce Fake Evidence

Anti-patterns that undermine trust:

- Reusing fixed version strings across commits.
- Publishing new Pacts without running provider verification.
- Treating passing provider tests as sufficient when results never reach the Broker.
- Treating old results as evidence for new provider builds.
- Treating an old Pact's PASS as proof for new Pact content.
- Permitting releases on UNKNOWN without explicit policy/approval.
- Ignoring skipped interactions or failing provider state setups.
- Recording deployments before deploy succeeds.
- Planting fake deployment records in shared Brokers.
- Altering matchers to mask breaking changes.
- Renaming providers/consumers to dodge mismatches.
- Using mutable tags for tools/containers in critical pipelines.
- Treating Pact Broker as an autonomous test runner or automatic source of production state.
- Merging SCC generated test results into Pact matrices without genuine integration.

Governance processes must preserve links among source revisions, Pact content, provider builds, test results, and deployed versions.

## 20. Release Gate Example for `pricing-service`

A provider release pipeline might execute:

```bash
export PRICING_VERSION="$(git rev-parse HEAD)"
export PRICING_BRANCH="$(git branch --show-current)"

mvn -pl pricing-service test \
  -Dpactbroker.url="$PACT_BROKER_URL" \
  -Dpact.provider.version="$PRICING_VERSION" \
  -Dpact.provider.branch="$PRICING_BRANCH" \
  -Dpact.verifier.publishResults=true

pact-broker can-i-deploy \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --to-environment test \
  --broker-base-url="$PACT_BROKER_URL"
```

Actual pipelines must halt when provider verification fails, result publication fails, or `can-i-deploy` fails policy. Ensure Maven test failures are not ignored and properties reach forked test JVMs.

After successful deployment:

```bash
pact-broker record-deployment \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --environment test \
  --broker-base-url="$PACT_BROKER_URL"
```

Record deployments only after the deployment platform confirms the actual running version. If rollouts fail or roll back, records must reflect real state.

## 21. Exercise: Detecting Stale Verification

Suppose the Broker holds `checkout-service` C-109 having published Pact Q-109; `pricing-service` P-204 verified Q-109 with PASS; and the `test` environment runs checkout C-109 and pricing P-204.

Subsequently, two changes occur:

1. Checkout C-110 adds a requirement for response field `currency` and publishes Pact Q-110.
2. Pricing P-205 changes the serializer without running provider verification yet.

### 21.1. Tasks

1. Confirm Q-110 is published from C-110.
2. Check whether P-204 has a verification result for Q-110.
3. Label pair C-110/P-204 as missing evidence if no result exists.
4. Run provider verification on P-204 against Q-110 if policy requires.
5. Build provider candidate P-205 with a new version.
6. Run verification against the Pact set chosen by release policy.
7. Publish results under P-205.
8. Run `can-i-deploy` for P-205 into `test`.
9. Compare deployment records against actual running versions.
10. Document why the release is cleared or blocked.

### 21.2. Analytical questions

- Does C-109/P-204 PASS prove C-110/P-204 is compatible? Why?
- Can P-204's PASS be reused for P-205?
- If provider tests PASS yet the Broker lacks a result, how should the release gate react?
- If a new Pact is published yet selectors miss it, how can the dashboard detect this?
- If `test` actually runs P-204 while the deployment record says P-203, what must be verified before trusting `can-i-deploy`?
- If a verification result is old while both artifacts are unchanged, must freshness policies force a re-run?

Answers must rely on Pact content, provider version, selectors, and deployment evidence—not timestamps or green pipeline colors alone.

## 22. Integration Governance Checklist

- [ ] Every consumer/provider pair has an owner and release policy.
- [ ] Consumer Pacts publish with immutable versions and branch metadata.
- [ ] Provider builds carry immutable versions tied to commit SHAs.
- [ ] Dashboards distinguish missing Pact, unverified, FAIL, UNKNOWN, and relevant PASS.
- [ ] Verification results publish to the correct Pact Broker.
- [ ] Provider results bind to the relevant provider version and Pact content.
- [ ] New Pacts trigger verification or appropriate re-verification schedules.
- [ ] New provider builds run verification for policy-selected Pact sets.
- [ ] Selectors pick accurate branches, versions, and environments.
- [ ] Test counts/interaction counts are checked to detect skipped suites.
- [ ] Publication failures are tracked separately from test failures.
- [ ] Deployment records are written after successful deployments.
- [ ] Rollbacks update running version state.
- [ ] `can-i-deploy` runs pre-release and outputs are retained.
- [ ] UNKNOWN is never treated as PASS by default.
- [ ] Freshness policies evaluate Pact content, provider version, and deployment context.
- [ ] SCC generated tests/stubs maintain separate, traceable evidence.
- [ ] Broker/CLI/JVM dependencies have pinned versions.
- [ ] Retries apply only to transient errors, never masking mismatches.
- [ ] Alerts have clear owners, SLAs, and auto-close conditions.
- [ ] Version strings are never reused across different code.
- [ ] No fake verification/deployment records are created to turn gates green.
- [ ] Evidence artifacts have appropriate retention and access control.

**Conclusion:** Reliable integration tracking requires knowing which Pacts published, which provider versions verified them, whether results were saved, and which versions run in environments. Evidence is relevant only when matching Pact content, provider implementation, and deployment context evaluated by release decisions. Pact Broker provides the registry and compatibility evidence; pipelines and governance policies must trigger verifications, surface UNKNOWN/FAIL states, update deployment records, and resolve evidence gaps. With immutable identities, proper selectors, owner-backed dashboards, and release gates that never equate UNKNOWN with PASS, teams catch unverified or stale integrations early before deployment.
