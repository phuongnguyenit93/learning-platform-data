# Assessing Risks of Ignored or In-Progress Contracts

In Spring Cloud Contract, an HTTP contract usually serves two purposes: generating verification tests for the provider implementation and generating stubs for consumer tests. When both flows are maintained properly, consumers can develop against agreed request/response examples while providers possess real evidence that Java/Spring endpoints satisfy the contract. However, not every contract is always in a state ready for verification.

Two important flags in Spring Cloud Contract DSL are **`ignored()`** and **`inProgress()`**. They help teams control contract processing, yet they can also create testing blind spots:

- An **ignored** contract does not contribute normal active provider verification evidence. Depending on plugin configuration and version, tests may be marked ignored/skipped. Whether the contract still generates or gets packaged into stubs must be checked against actual outputs and build policy, never guessed from the flag name.
- An **in-progress** contract allows generating stubs for consumers while **not generating the corresponding provider test**. Consumers can turn green against a stub for an unimplemented provider feature; that poses a risk of **false positives regarding integration readiness**, not proof of provider compatibility.
- An **active** contract, even when generated and verified successfully, must still be tied to the right build artifact/version and the right active contract set before serving as release evidence.

This lesson places `ignored` and `inProgress` in the context of the **HTTP Contract DSL** chapter: requests with method, URL, query, headers, body; responses with status, headers, body. We will assess technical and process risks, distinguish "consumer tested against stub" from "provider verified", and build guardrails for Maven/Gradle, Spring Boot, Stub Runner, Pact JVM/Pact Broker, and CI/CD.

> **Core takeaway:** A working stub does not mean an implemented endpoint; a green build does not mean every contract was verified.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the purpose of `ignored()` and `inProgress()` in Spring Cloud Contract.
2. Distinguish skipped tests, ungenerated tests, failing tests, and passing tests.
3. Identify false-positive risks when consumers use in-progress stubs.
4. Read the impact of these states on HTTP request/response contracts.
5. Use `failOnInProgress` as a build condition suited to development vs release stages.
6. Design policies with owner, rationale, expiration, and evidence for every exception.
7. Audit counts of eligible contracts, generated tests, skipped tests, and stubs.
8. Distinguish SCC ignored/in-progress states from Pact pending/WIP pacts.
9. Propose a graduation path moving contracts from draft to verified and released.
10. Resolve false-green CI situations without arbitrarily deleting or loosening contracts.

## 2. What Evidence Does a Normal Contract Produce?

Suppose `catalog-service` exposes:

```http
GET /api/products/KB-42
Accept: application/json
```

Expected response:

```json
{
  "id": "KB-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

A simplified Spring Cloud Contract Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Lookup an available product"

    request {
        method GET()
        url("/api/products/KB-42")
        headers {
            header("Accept", "application/json")
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "KB-42",
            name: "Mechanical Keyboard",
            available: true
        )
    }
}
```

With an appropriate pipeline, the plugin can generate **provider tests** sending requests to the real `catalog` application inside a Spring test context and matching responses. The plugin can also generate **stubs** so `order-service` can test its HTTP client without running real `catalog-service`.

Two distinct pieces of evidence:

| Evidence | What does it prove? | What does it NOT prove by itself? |
|---|---|---|
| Consumer test using stub | Consumer client builds stub-matching requests and handles sample response | Real provider has implemented the endpoint |
| Provider generated test PASSES | Provider implementation in test environment satisfies selected contracts | Every out-of-contract consumer is compatible; production is deployed |
| Stub artifact exists | Simulation can be downloaded/used | Provider has code; all generated tests ran |
| CI job exit code 0 | Configured active steps finished without error | Skipped/ungenerated steps were checked |
| Deployment/compatibility gate PASSES | Gate criteria met per that system's data and policy | Zero remaining business, operational, or security risks |

Risk arises when teams **equate one of the weaker forms of evidence with successful provider verification**.

## 3. Contract Lifecycle in Spring Cloud Contract

Contracts can be envisioned moving through business states:

```mermaid
flowchart TD
    D["Draft: content under agreement"]
    P["in-progress: stubs may be generated"]
    A["Active: generated provider tests"]
    V["Provider verification PASS"]
    R["Release artifact/stub per policy"]
    I["Ignored: temporarily unverified normally"]
    F["Mismatch / FAIL"]
    X["Retired: no longer supported"]

    D --> P
    D --> A
    P --> A
    A --> V
    A --> F
    V --> R
    A --> I
    I --> A
    R --> X
```

This is a **recommended governance model**, not a formal state machine automatically tracked or transitioned by the plugin. Spring Cloud Contract consumes DSL properties and build configuration; assigning owners, controlling releases, and removing exceptions are team responsibilities.

Distinguish **business reason** from **tooling behavior**:

- "Endpoint unfinished" is a business reason.
- `inProgress()` is a DSL expression controlling test/stub generation.
- `ignored()` is an expression marking a contract to skip per tooling mechanics.
- "Allow merging into feature branch yet block production deploy" is a team-defined policy.
- "Provider PASS evidence exists" is a result drawn from specific test reports/builds.

## 4. What Is an Ignored Contract?

In Spring Cloud Contract, a contract can be marked ignored directly at the top level of the DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Legacy endpoint not verified in this test setup"

    ignored()

    request {
        method GET()
        url("/legacy/products/KB-42")
    }

    response {
        status OK()
        body(id: "KB-42")
    }
}
```

In the corresponding YAML DSL, the top-level property is:

```yaml
description: Legacy endpoint not verified in this test setup
ignored: true

request:
  method: GET
  url: /legacy/products/KB-42

response:
  status: 200
  body:
    id: KB-42
```

`ignored()` signals that this contract **does not participate as a normally running provider verification**. Spring Cloud Contract documentation also describes configuring ignored files in the build plugin; some generation paths emit tests marked ignored/skipped. Do not equate "ignored" with "file deleted", "contract no longer exists", or "all related artifacts automatically omitted". Verify concrete outputs of your active plugin version, especially whether stubs are still generated/packaged.

### When Can `ignored` Be Useful?

A few **temporary** situations requiring managed exceptions:

- A legacy endpoint spec must be kept while test infrastructure is broken due to an out-of-scope dependency.
- A contract is retained for migration while the team fixes provider state setup.
- A contract is quarantined to investigate a flaky failure, yet cannot be deleted because consumers still use it.
- A temporary plugin/test adapter limitation needs a scheduled workaround.

However, because ignoring reduces coverage, it must never become a permanent way to "keep builds green".

### What Does `ignored` NOT Prove?

When a contract is ignored, never claim:

- The endpoint passed verifier checks.
- CI will definitely catch a breaking change on that endpoint.
- Consumers using that endpoint remain protected by this contract.
- Deleting or changing the endpoint is safe just because the pipeline is green.

If a provider test is skipped, reporting "0 failures" does not mean "1 verified PASS". **Skipped is not PASS.**

## 5. What Is an In-Progress Contract?

Spring Cloud Contract has a top-level flag:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "New reservation API still under implementation"

    inProgress()

    request {
        method POST()
        url("/api/reservations")
        headers {
            contentType(applicationJson())
        }
        body(
            productId: "KB-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "R-900",
            status: "RESERVED"
        )
    }
}
```

YAML DSL expresses this state with:

```yaml
description: New reservation API still under implementation
inProgress: true

request:
  method: POST
  url: /api/reservations
  headers:
    Content-Type: application/json
  body:
    productId: KB-42
    quantity: 2

response:
  status: 201
  headers:
    Content-Type: application/json
  body:
    reservationId: R-900
    status: RESERVED
```

**Core semantics confirmed by Spring Cloud Contract docs:** an in-progress contract **does not generate the corresponding provider-side test yet still allows stub generation**. This supports consumer development before the provider finishes implementation.

```mermaid
flowchart TD
    C["In-progress HTTP Contract"]
    S["Generated stub"]
    T["Generated provider test"]
    U["Consumer uses Stub Runner"]
    P["Provider implementation incomplete"]
    G["Consumer test PASSES"]
    Q["Provider verification has no evidence"]

    C --> S --> U --> G
    C -.->|"Not generated in this state"| T
    P --> Q
    G -.->|"Does not imply"| Q
```

This is an **intentional trade-off**, not a production-readiness guarantee. An in-progress contract can describe responses the real server cannot yet produce.

### Proper Benefits of `inProgress`

Consumers can:
- Design client requests early.
- Write deserialization logic and UI behavior.
- Run tests against repeatable stubs.
- Spot proposed format changes early.
- Collaborate with the provider around a concrete specification.

However, a green consumer test here proves the client works with **a stub of the future**, not that the current system works end-to-end.

## 6. Comparing `ignored` and `inProgress`

| Criterion | Normal Active | Ignored | In-progress |
|---|---|---|---|
| Purpose | Verify existing behavior | Exclude/temporarily skip verification per config | Let consumers develop ahead of implementation |
| Groovy DSL | No special flag | `ignored()` | `inProgress()` |
| YAML DSL | No flag set | `ignored: true` | `inProgress: true` |
| Provider verification | Generated test runs if build configured properly | Skipped/ignored or not executed as normal test | No provider test generated for this contract |
| Stub | Generated per build | **Must verify plugin/output behavior** | May be generated |
| Provider PASS evidence | Present if test ran and PASSED | None from skipped test | None from omitted generated test |
| Primary risk | Wrong fixture/generation/selection | Coverage masked; forgotten restoration | Consumer green against unimplemented behavior |
| Recommended guardrail | Test count and results | Exception governance + skipped audit | `failOnInProgress` in release gate |

In this table, "no provider verification PASS" refers specifically to **evidence for that individual contract from the current generation/execution mechanism**, not a claim that the provider is definitely broken. The provider might work properly yet remain unverified by that contract test.

### Why Not Conflate the Two Flags?

- `ignored` fits expressing temporarily skipping verification of a contract.
- `inProgress` fits expressing a new contract without implementation yet while consumers need stubs.

Using `ignored` for new features loses expected stub/feedback benefits or clouds release status. Using `inProgress` to hide a persistently failing provider test risks publishing stubs promising behavior that does not actually exist. Use each for its true meaning and record the reason.

## 7. Risk 1 — False Positives from In-Progress Stubs

Scenario:

1. `order-service` needs `POST /api/reservations`.
2. Catalog/inventory team writes an in-progress contract.
3. Plugin generates a stub returning `201 Created`.
4. `order-service` runs Stub Runner and tests PASS.
5. Provider has not implemented the endpoint or still returns `404`.
6. Team sees "consumer contract tests green" and approves integration release.

Consequence: once consumer deploys against the live provider, requests can fail immediately.

**This is the top risk of `inProgress`:** a stub simulates a promise, not confirmation the promise was fulfilled.

### What Evidence Is Still Missing?

At minimum:
- Provider implementation exists.
- Provider test generated after removing `inProgress()`.
- Test actually runs against the real endpoint/serializer/binding.
- Provider state/fixtures are accurate and independent.
- Generated test PASSES.
- Results tied to the exact provider build to deploy.
- Required supported consumer versions selected properly in release policy.

A stub artifact alone meets none of these conditions.

## 8. Risk 2 — `ignored` Masks Breaking Changes

Suppose a GET contract:

```http
GET /api/products/KB-42
```

Old response:

```json
{"id":"KB-42","available":true}
```

Provider changes `available` from JSON boolean to string:

```json
{"id":"KB-42","available":"true"}
```

If this contract is ignored, a generated test that should have caught the mismatch will not run. CI may remain green because other tests do not cover `available`.

Especially dangerous when Java consumers use a record:

```java
public record ProductResponse(
    String id,
    boolean available
) {}
```

Some serializers/deserializers coerce strings while other configurations reject them or alter semantics. Never rely on coercion as a compatibility guarantee. When the contract is active and checks wire types, the change is likely caught before deploy.

### Common Governance Failures

- Marking `ignored` to bypass a CI blocker without scheduling restoration.
- Reviewers checking only total passed test counts while ignoring skipped tests.
- Tests left ignored for months while production consumers still call the API.
- An ignored file holding critical security/tenant interactions.
- Stub artifacts from that contract remaining available under certain build setups, keeping consumer tests green while provider verification coverage vanishes.

Thus, **`ignored` must have an owner and expiration date**, never a "new normal".

## 9. Risk 3 — Coverage Denominator Hidden

A test report might read:

```text
HTTP contracts in repository:             12
Contracts ignored:                        3
Contracts in-progress:                    2
Eligible active contracts to verify:      7
Generated provider tests executed:        7
Passed:                                   7
Failed:                                   0
```

Looking at "7/7 passed" alone creates the illusion of 100% coverage. Yet only 7 of 12 contracts in the repository have current verification evidence.

Report both **numerator** and **denominator**:

```text
eligible = contracts expected to be verified at this stage
executed = corresponding provider tests that actually ran
passed = tests that actually PASSED
ignored = contracts/tests skipped
in_progress = contracts allowing stubs yet unverified
```

Useful metrics:
- `verifiedEligibleRate = passed / eligible`, meaningful only when `eligible > 0`.
- `unverifiedContractCount = ignored + in_progress + missingVerification` (deduplicated).
- `skippedTestCount` from JUnit/test reports.
- `stubOnlyContractCount`: contracts with stubs yet no executed provider test.
- `unverifiedAgeDays` and `overdueExceptionCount`.

This is a proposed measurement model, not a default metric set emitted automatically by Spring Cloud Contract. Counts of "discovered", "eligible", "generated", and "executed" contracts can differ; label metrics precisely.

### Do Not Compute Ratios When Denominator Is Zero

If all contracts are ignored/in-progress, `eligible = 0`. A dashboard displaying "100% pass" in this case is semantically wrong. Display "NO VERIFICATION EVIDENCE" or a blocking state per release policy.

## 10. Risk 4 — Green Build with Uncovered Scope

DSL flags are not the only way to create coverage gaps. Several build misconfigurations cause the same effect:

- Contracts path not scanned by the plugin.
- Files wrongly excluded/included.
- Test generation task did not run.
- Generated test sources not added to test source sets.
- JUnit engine did not discover tests.
- Gradle/Maven job enables test skipping.
- Build reports ignored or `continue-on-error` enabled.
- Contract test task missing from the release pipeline.
- Tests disabled via annotations or filters.
- Stale stub artifacts lingering from an earlier build.

**A green build cannot serve as evidence** without expected test counts and proof they executed.

Distinguish:
- `ignored()` inside contract sources.
- `ignoredFiles` or plugin patterns (build-dependent).
- `excludedFiles` skipping contract processing in a step.
- `@Disabled`/`@Ignore` on JUnit tests.
- Skipping test tasks via CI/build flags.
- Test filtering omitting interactions.
- `inProgress()` contracts generating no provider tests.

Every mechanism can reduce coverage, yet detection and mechanics differ. Never grep only for `ignored()` and claim zero contracts were skipped.

## 11. `failOnInProgress`: Blocking Drafts from Reaching Release

Spring Cloud Contract documentation defines plugin property **`failOnInProgress`**, defaulting to **`true`** in versions described by current docs. When enabled, the build fails if any in-progress contract lies within the processed scope.

During feature-branch development, teams may temporarily set it to `false` to emit stubs for consumers before the provider finishes implementation. For release/production pipelines, keep in-progress blocking enabled.

### Maven Plugin Illustration

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>YOUR_COMPATIBLE_SCC_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <failOnInProgress>true</failOnInProgress>
    </configuration>
</plugin>
```

This is an illustrative configuration fragment. A full Maven build requires versions and dependencies aligned to a compatible Spring Boot/Spring Cloud release train. Never use placeholders verbatim.

### Gradle Contract Extension Illustration

```groovy
contracts {
    // Used in release verification policy.
    failOnInProgress = true
}
```

Extension/property names and configuration types should be verified against your active Gradle plugin version. In Kotlin DSL builds, property access syntax may differ.

### Important Distinctions

`failOnInProgress=true` blocks **in-progress** risk. It **does not by itself guarantee**:
- Zero ignored contracts remain.
- Every provider test executed.
- Every production consumer version was verified.
- Stub artifacts are not leftover from earlier builds.
- Provider states do not mock the endpoint itself.
- Additional performance/security/idempotency tests ran.

It is therefore a necessary guardrail, not a sufficient condition for release.

## 12. Separating Development and Release Policies

A suggested policy:

| Context | In-progress | Ignored | Action |
|---|---|---|---|
| Local/feature branch | Allowed temporarily with deadline | Reviewed exceptions only | Generate stubs for consumers; mark unverified clearly |
| PR branch | Allowed if PR is draft and policy permits | Must have owner/ticket | Report stub-only and skipped test counts |
| Merge to main | Team-dependent; tightly restricted | No open-ended exceptions | Ensure exact unverified contracts are known |
| Release candidate | **Blocked** if in-progress is in release scope | **Blocked** if ignored affects supported contracts | Provider tests executed and PASSED |
| Production deployment | Never accept stub-only as evidence | Never count skipped as PASS | Verify deployed build/version and compatibility gate |
| Emergency hotfix | Approved risk-process exception only | Must record scope/removal plan | Plan test restoration; never hide metrics |

The table above is a **governance recommendation**, not an automatic plugin rule. Some teams allow in-progress contracts on main for fast feedback, yet release gates must clearly distinguish "unimplemented" from "verified".

### Policy Over Intuition

If a team permits `inProgress` in CI:
- Scope strictly to experimental branches or pre-release artifacts.
- Enforce time limits.
- Display clear warnings in test summaries.
- Never treat stub passes as provider readiness.
- Assign an owner responsible for promoting the contract to active.

## 13. What Can an In-Progress HTTP Contract Falsely "Promise"?

Not just a missing endpoint; even when an endpoint partially exists, a stub can return behavior the provider does not yet support.

Example contract:

```groovy
Contract.make {
    description "Create reservation with idempotency key"
    inProgress()

    request {
        method POST()
        url("/api/reservations")
        headers {
            contentType(applicationJson())
            header("Idempotency-Key", "order-201")
        }
        body(
            sku: "KB-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        body(
            reservationId: "R-900",
            status: "RESERVED"
        )
    }
}
```

The consumer can verify it:
- Sends `POST`.
- Uses the right path.
- Sends `Idempotency-Key`.
- Serializes `quantity` as a JSON number.
- Deserializes the 201 response.

Yet without provider tests there is still zero proof that:
- The Spring controller actually reads `Idempotency-Key`.
- The API supports this JSON body format.
- Field `sku` deserializes properly.
- The provider has stock and creates the reservation.
- Repeating the same idempotency key avoids duplicate reservations.
- Business error statuses 409/422 are accurate.

**Classify each claim.** Stubs test client contract syntax/behavior, without guaranteeing provider persistence, concurrency, authorization, or business side effects.

## 14. Case Study — A False-Green Release

Suppose the system consists of:

- `checkout-service`: HTTP consumer.
- `inventory-service`: provider.
- Spring Cloud Contract DSL: new contract for reservation creation.
- Stub Runner: serving consumer tests.
- CI: builds both services, lacking a release guard.

Timeline:

```text
T0: New contract authored and marked inProgress().
T1: Inventory build generates reservation stub and publishes to test repository.
T2: Checkout test calls stub, receives 201, and PASSES.
T3: Inventory code has not yet implemented POST /api/reservations.
T4: Release job checks only consumer tests PASS plus some unit tests.
T5: Checkout deploys, calls production inventory, gets 404/405.
```

### Root Cause

The release gate equated **contract exists + stub exists + consumer tests PASS** with **provider implementation verified**.

### Early Detection

A release report could surface:

```text
contract: create-reservation
status: IN_PROGRESS
stubGenerated: YES
providerTestGenerated: NO
providerVerification: NOT_AVAILABLE
consumerStubTest: PASS
releaseDecision: BLOCK
```

This is an illustrative pipeline-built report format; Spring Cloud Contract does not emit this exact JSON/text by default.

### Remediation

1. Block release while any in-progress contract remains in scope.
2. Implement the endpoint and provider state.
3. Remove `inProgress()`.
4. Generate and run provider verification.
5. If PASS, publish verified stub/artifact per policy.
6. Re-run consumer tests if the contract changed.
7. Tie evidence to the exact commit/artifact to deploy.

There is no need to delete the contract to fix the failure. The gap was **missing provider evidence**, not the contract's existence.

## 15. Assessing Risk by Impact, Likelihood, and Detectability

A simple scoring model can be used:

- **Severity (S)**: if the risk materializes, how severe is the impact?
- **Likelihood (L)**: how likely is it in the current workflow?
- **Detectability gap (D)**: how hard is it to catch before production?

Using a 1–5 scale, a reference risk score is `R = S × L × D`. This is an **internal prioritization aid**, not a built-in metric computed by Spring Cloud Contract or Pact.

| Contract | S | L | D | Score | Illustrative priority |
|---|---:|---:|---:|---:|---|
| GET catalog ignored, production consumer calls daily | 4 | 3 | 4 | 48 | High |
| POST payment in-progress, consumer deploying soon | 5 | 4 | 5 | 100 | Very high |
| GET demo-only in-progress on feature branch | 1 | 2 | 2 | 4 | Low |
| Auth header ignored on multi-tenant endpoint | 5 | 3 | 5 | 75 | Very high |
| In-progress stub with owner and blocking release gate | 3 | 2 | 1 | 6 | Lower |

Scores are **hypothetical numbers for illustration**, not an evaluation of a real project. Managers must define blocking thresholds and never substitute numeric scores for mandatory safety, security, or correctness rules.

### Factors That Increase Risk

- Deployed consumer versions use the interaction.
- Endpoint mutates data or handles payments rather than read-only queries.
- Contract involves authorization/tenant data.
- No substitute provider verification exists.
- Long duration of ignored/in-progress state.
- Unclear owner or missing deadline.
- Release pipeline ignores test counts.
- Stub artifact published as "verified".
- Deployed provider version mismatches contract/stub version.
- Multiple consumers cannot easily roll back simultaneously.

## 16. Temporary `ignored` Must Have Reason and Expiration

A sound exception record should capture:

| Governance field | Example |
|---|---|
| Contract identifier | `get-legacy-price` |
| State | Ignored |
| Reason | Provider state setup depends on DB schema currently migrating |
| Owner | Pricing team |
| Ticket | `CT-142` |
| Exception created date | PR creation date |
| Restoration deadline | Prior to release candidate |
| Affected consumers | Currently deployed `checkout-service` version |
| Compensating test | Specific integration test, if any |
| Release decision | Block unless restored or approved waiver exists |

This is **external governance metadata outside the DSL**, such as tickets, pull request checklists, or CI dashboards. Never invent a DSL field named `owner` expecting Spring Cloud Contract to recognize it as a valid test state.

### Never Set Deadlines Without Enforcement

A comment:

```groovy
// TODO: remove ignored next week
ignored()
```

is insufficient. No tool automatically blocks builds just because a comment is overdue. Put exception registries into reviews and CI release gates per organizational authority/process, or create mandatory owner-assigned tasks.

## 17. Reading Test Reports Properly: PASS, FAIL, SKIPPED, NOT GENERATED

Four distinct states:

1. **PASS**: test was genuinely selected, executed, and met assertions.
2. **FAIL**: test ran yet failed assertions, fixtures, context, or build.
3. **SKIPPED/IGNORED**: test was recognized yet not executed normally.
4. **NOT GENERATED**: no corresponding provider test exists for JUnit to discover.

Never relabel `NOT GENERATED` as `PASS`. With `inProgress`, omitting provider test generation is intended behavior; that is precisely why the contract lacks implementation evidence.

### Example Report

```text
Expected supported HTTP contracts: 10
Discovered contract definitions:   10
Marked ignored:                    1
Marked in-progress:                2
Provider tests executed:           7
Provider tests passed:             7
Provider tests failed:             0
Unverified contracts:              3
Release verdict:                   BLOCK
```

Quoting only "7 passed, 0 failed" distorts the picture.

### Be Careful with "Skipped Test Count"

Depending on plugin/version, `ignored` may appear as a generated test marked ignored, or be excluded from executed tests altogether. Thus **never rely solely on JUnit skipped counts to infer ignored contracts**. Cross-check contract sources/manifests, generation logs, and test reports.

### Auditing Inputs and Outputs

A safe audit trail includes:
- Counting discovered contract definitions.
- Identifying `ignored` and `inProgress` contracts.
- Counting expected active contracts.
- Confirming corresponding generated tests exist.
- Confirming the test engine executes the expected count.
- Linking each test result to its contract identifier.
- Verifying which build published the stub artifact.

## 18. Do Not Confuse with `excludedFiles` and `failOnNoContracts`

Other mechanisms can also exclude contracts from verification:

- `excludedFiles`: selects files skipped from processing per plugin configuration.
- `includedFiles`: restricts the set of contracts considered.
- `ignoredFiles`: selects files handled as ignored (details depend on plugin version).
- `failOnNoContracts`: controls behavior when zero contracts are found in some plugins/releases.
- `failOnInProgress`: controls behavior when in-progress contracts exist.

**These are not aliases for the same flag.** An excluded file may not appear in generated tests at all. An in-progress contract still allows stub generation without generating provider tests. An ignored contract must be checked for your exact plugin behavior.

Maven plugin documentation describes `ignoredFiles` generating tests marked ignored. Therefore, before claiming `ignored` "completely removes the contract from all outputs", check your project's actual plugin version, generation tasks, and stub artifacts.

### Do Not Turn `failOnNoContracts` into "Silence All Warnings"

If a module should have 20 contracts yet the plugin finds 0 due to a wrong path, letting the build pass does not mean 20 contracts were verified. Use minimum-count guardrails or an expected-contracts manifest to prevent "green due to zero tests".

## 19. Separating Stub Artifacts by Trust Level

A process improvement is classifying artifacts:

- **Provisional stubs**: simulate in-progress contracts for early consumer development.
- **Verified stubs**: stubs from contracts whose corresponding provider verification PASSED per policy.
- **Retired stubs**: used solely for regression/migration if needed; never advertised as current APIs.

These are recommended process labels, not three mandatory Spring Cloud Contract classifiers.

### Why Separate Them?

If a consumer depends on a "provisional" stub that teams mistake for verified, deployment can fail. Propagate confidence levels alongside version metadata and prevent release gates from treating provisional artifacts as provider readiness evidence.

Hypothetical artifact coordinates:

```text
com.example:inventory-service:2.4.0-dev:stubs
com.example:inventory-service:2.4.0:stubs
```

Version names are illustrative. Avoid mutating a single version coordinate from provisional to verified without changing version or provenance.

## 20. Consumer Stub Runner Test: Necessary Yet Insufficient

Consumer-side example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:2.4.0-dev:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientContractTest {

    @Test
    void orderClientCreatesReservation() {
        // Call real InventoryClient against stub server.
        // Verify method, URL, query, headers, JSON body.
        // Assert consumer handles 201 response.
    }
}
```

This is illustrative code; repository roots, stub ID syntax, resolver config, imports, and dynamic port wiring depend on your project's versions/architecture.

When a stub comes from an in-progress contract:
- Consumer tests can and should run to verify the client.
- Reports must explicitly state "provisional stub".
- A PASS outcome must never be labeled "provider verified".
- Before deploying the consumer relying on the new endpoint, real provider implementation and verification are required.

If the stub starts with the wrong request shape, the consumer may learn the wrong contract. Owners on both sides must agree on the contract before or during the in-progress stage.

## 21. When to Graduate In-Progress to Active?

A practical checklist:

- [ ] Method and path implemented by provider.
- [ ] Query/header/body binding matches the contract.
- [ ] Request validation has appropriate error behavior.
- [ ] Response status/content type/body are accurate.
- [ ] Provider state fixtures are sufficient and independent.
- [ ] No hardcoded fake controllers/stubs replacing provider implementation.
- [ ] `inProgress()` or `inProgress: true` removed.
- [ ] `failOnInProgress` finds no leftover drafts in release scope.
- [ ] Generated provider test created and executed.
- [ ] Test PASSES against real implementation.
- [ ] Stub artifact generated/published per policy after verification.
- [ ] Consumers re-verified if contract request/response changed.
- [ ] CI gate checks exact provider build and active consumer versions.

### Avoid the "Just Flip the Flag" Mistake

Removing `inProgress()` without setting up provider state can make generated tests fail with 404/500. That is a useful signal: the contract demands behavior the implementation does not yet satisfy. Never resolve it by flipping `inProgress` back on just to make builds green without tracking the issue.

Sometimes the contract itself needs updating because the initial spec was wrong. Then both sides must review and update consumer tests/stubs alongside provider behavior; never loosen matchers until any response PASSES.

## 22. When to Remove `ignored()`?

Before removing `ignored()`:
1. Confirm the contract still reflects a consumer needing support.
2. Fix the root cause that got it ignored.
3. Prepare independent provider state for the interaction.
4. Confirm base test class and HTTP adapter are right.
5. Run generated tests against the real controller/application.
6. On mismatch, fix implementation or review contract changes with consumers.
7. Confirm the contract is no longer in plugin `ignored` patterns.
8. Verify executed test count increased as expected.
9. Close the exception ticket and archive evidence.
10. Consider release only once all supported contracts have proper verification.

### If the Endpoint Was Actually Retired

Never keep `ignored` forever just because nobody dares touch it. Verify no supported consumer version still uses the endpoint. In environments with Pact Broker, deployed/released versions and `can-i-deploy` inform compatibility decisions; in SCC workflows, track stub/consumer versions and contract ownership.

A retired endpoint can be removed from contract sources per policy after consumer migration completes. Deleting a contract is never a fix for a failing provider test when consumers still rely on that behavior.

## 23. Dangerous HTTP Changes If Contracts Are Bypassed

| HTTP part | Provider change | What an ignored/in-progress contract may miss |
|---|---|---|
| Method | `GET` to `POST` | Old clients call wrong method, get 405 |
| URL | `/api/products/{id}` path changed | 404 or wrong route |
| Query | `page` changed from zero-based to one-based | Wrong page results |
| Header | Mandatory new `X-Tenant-Id` | Old clients get 4xx |
| Content-Type | JSON switched to vendor media type | 415 or deserialization failure |
| Body field | `sku` renamed to `productCode` | Provider fails to bind old requests |
| JSON type | `quantity: 2` to `"2"` | Different validation/coercion |
| Null semantics | Absent field and explicit null merged | PATCH updates wrongly |
| Response status | `201` to `200` | Client status branching breaks |
| Auth | Required scope/role changed | 401/403 in production |
| Idempotency | Duplicate key handling dropped | Duplicate reservations/payments |

These changes deserve detection via request/response contracts. Whenever a relevant contract is ignored or in-progress, the team must ask **what compensating evidence currently protects that behavior**.

## 24. Security Risks When Ignoring Authentication/Authorization Contracts

An HTTP contract may describe:
- Missing `Authorization` returns 401.
- Insufficient permissions return 403.
- Consumer sends appropriate tenant headers or token claims.
- Bodies do not leak sensitive fields.
- Request validation rejects out-of-policy fields.

If teams keep only happy-path interactions while ignoring negative security contracts:
- Consumers may handle 401/403 incorrectly.
- Providers may relax security filters unnoticed by the contract gate.
- Tenant isolation may fail while stubs keep returning 200.
- Developers may mistakenly believe "contract tests pass" covers security.

**Contract testing does not replace security testing.** Even with active contracts, request/response matchers do not prove token signatures, permission matrices, or cross-tenant isolation. However, `ignored`/`inProgress` strips away an extra layer protecting communication behavior. Therefore, contracts touching auth and sensitive data deserve high severity and strict exception approval.

## 25. Distinguishing from Pact Pending and WIP Pacts

In the Pact ecosystem, there are concepts of **pending pacts** and **work-in-progress (WIP) pacts** when selecting/verifying contracts from Pact Broker. They are **not equivalent** to Spring Cloud Contract's `inProgress()`.

| Concept | System | Core meaning |
|---|---|---|
| `ignored()` | Spring Cloud Contract DSL | Skips verification per SCC mechanics |
| `inProgress()` | Spring Cloud Contract DSL | Permits stubs yet omits corresponding provider test generation |
| `failOnInProgress` | SCC build plugin | Fails build when in-progress contracts exist |
| Pending pact | Pact Broker/provider verification | Handles new Pacts not yet supported by provider per pending policy; does not mean tests go unexecuted |
| WIP pact | Pact Broker selectors | Selects developing Pacts per Broker policy, not stub-only SCC contracts |
| `can-i-deploy` | Pact Broker CLI/workflow | Queries compatibility evidence for versions/environments; does not generate provider implementations |

In Pact provider verification with pending behavior, mismatches can still execute and be recorded; policy decides whether the build fails. "Pending" must never be interpreted as "passed" or "no verification needed".

In SCC in-progress, the generated provider test for that contract is not created at all, while stubs may exist. The two models create different evidence gaps and require different guardrails.

### Do Not Use Pact Broker to "Patch" SCC In-Progress

Pact Broker does not validate whether a Spring Cloud Contract in-progress stub has an implementation. If an organization uses both Pact and SCC, track evidence separately:
- Pact verification results per Pacticipant version.
- SCC generated provider tests and stub artifacts per build/version.
- In-progress/ignored status of SCC contracts.

Never turn Pact verification PASS counts into a claim that SCC contracts are all verified.

## 26. Designing a Multi-Layered Release Gate

A strong release gate should have multiple layers:

```mermaid
flowchart TD
    A["Release candidate"]
    B{"Any in-progress contracts?"}
    C{"Ignored affects supported contracts?"}
    D{"Generated provider tests complete and executed?"}
    E{"Tests PASS?"}
    F{"Consumer versions compatible?"}
    G["Permitted to deploy per policy"]
    X["BLOCK / handle exception"]

    A --> B
    B -->|"Yes"| X
    B -->|"No"| C
    C -->|"Yes"| X
    C -->|"No"| D
    D -->|"No"| X
    D -->|"Yes"| E
    E -->|"No"| X
    E -->|"Yes"| F
    F -->|"No"| X
    F -->|"Yes"| G
```

This is a **recommended policy**, not a single built-in plugin command.

### Layer 1 — Contract Inventory

Count all contracts owned and expected in the release. Check `ignored`/`inProgress` and excluded files.

### Layer 2 — Plugin Guard

Keep `failOnInProgress=true` for release scope. Never automatically override to `false` just because a build fails.

### Layer 3 — Test Execution Evidence

Confirm generated tests exist, are discovered by the test runner, executed, and PASSED. Retain test reports tied to build sources.

### Layer 4 — Artifact Provenance

Stub/test results must match the exact commit/version. Never pull old artifacts from local caches in place of fresh outputs unknowingly.

### Layer 5 — Consumer Compatibility

Cross-check contracts used by active consumer versions. If using Pact Broker, run `can-i-deploy` for the exact environment; if using SCC, run equivalent processes confirming stub versions and consumer compatibility.

### Layer 6 — Deployment Record

After deployment succeeds, update deployment metadata in your tracking system. A pre-deploy test PASS does not prove the new version is running in production.

## 27. Green Builds Without Evidence: Anti-Patterns

| Anti-pattern | Why dangerous | Remediation |
|---|---|---|
| Turning failing contracts into `ignored` | Hides implementation mismatch | Fix root cause; short-term exceptions need owners |
| Marking unfinished endpoints `inProgress` right before release | Consumers PASS against unverified stubs | Block release, finish provider implementation |
| Disabling `failOnInProgress` in release pipelines | Removes default guard | Separate development and release policies |
| Reading only passed test counts | Ignores skipped/not-generated | Cross-check contract inventory and test reports |
| Publishing provisional stubs under production versions | Consumers assume verified | Separate artifacts/versions/provenance |
| Using overly broad matchers | Tests fail to protect schemas/behavior | Choose matchers per real dependencies |
| Mocking the provider controller in test base | Tests verify fakes only | Exercise real application boundary |
| Excluding contracts by file pattern silently | Coverage disappears quietly | Monitor included/excluded inventories |
| No expiration on `ignored` | Long-term coverage blind spots | Tickets/owners/SLAs/exception gates |
| Reusing test counts from stale build caches | Evidence untied from current build | Verify provenance and task execution |
| Equating WIP Pact with SCC `inProgress` | Conflates two workflows | Distinguish Broker policies and SCC DSL |
| Deleting old contracts to pass gates | Breaks production consumers | Migrate consumer versions first |

## 28. Approval Checklist for Ignored Contracts

Before accepting `ignored()`:

- [ ] Concrete technical rationale exists, not just "red test".
- [ ] Owner and ticket assigned.
- [ ] Expiration date or removal condition defined.
- [ ] Affected consumer versions identified.
- [ ] Severity of omitted behavior assessed.
- [ ] Identified which tests become skipped or unexecuted.
- [ ] Checked actual stub/output behavior of the active plugin version.
- [ ] Skipped tests are never reported as PASS.
- [ ] Compensating tests exist if risk is high.
- [ ] Release gate is aware this contract is ignored.
- [ ] Release blocked if policy requires provider verification.
- [ ] Plan exists to restore or retire the contract.

## 29. Approval Checklist for In-Progress Contracts

Before accepting `inProgress()`:

- [ ] Feature is genuinely under development, not hiding failing tests.
- [ ] Consumer and provider agreed on request method/path/query/headers/body.
- [ ] Stub labeled provisional with clear version/provenance.
- [ ] Consumer tests allowed to run yet results never interpreted as provider PASS.
- [ ] Explicit awareness that the corresponding provider test does not exist yet.
- [ ] Implementation owner and deadline assigned.
- [ ] Plan exists for provider state/fixtures once flag is removed.
- [ ] Development CI surfaces in-progress status clearly.
- [ ] Release CI blocks in-progress per policy.
- [ ] Consumers depending on unverified behavior are not released.
- [ ] After implementation, flag will be removed, tests generated, and run to PASS.
- [ ] Compatibility evidence established for real consumer versions.

## 30. Practice Exercises and Scenarios

### Scenario A — In-Progress Returns 201 While Provider Returns 404

Consumer tests call the stub and PASS. Provider has not implemented the endpoint.

**Question:** Can we deploy the consumer?

**Analysis:** Do not rely on consumer tests PASSING. You need provider implementation, successfully executed generated provider tests for that interaction, and rollout/compatibility policy compliance.

### Scenario B — An Auth Contract Is Ignored

A GET customer-data contract includes a 403 case for wrong tenant. A developer marks it `ignored` to avoid CI failures.

**Analysis:** High risk because behavior involves access control and sensitive data. Investigate the real root cause, prioritize fixing implementation/test setup, and avoid long-term `ignored`. Security tests and formal approval are required if any exception is considered.

### Scenario C — Build Reports 0 Failed, 4 Skipped

Test report shows 4 skipped; all 4 come from ignored contracts.

**Analysis:** Never report "4 contracts passed". Reports must display skipped counts and identify which endpoints they belong to, which consumers use them, and whether release policy accepts them.

### Scenario D — Disabling `failOnInProgress` to Generate Stubs

The frontend team wants stubs immediately, so `failOnInProgress=false` is temporarily set on a feature branch.

**Analysis:** Acceptable if policy permits provisional stubs and CI/reports explicitly show missing provider verification. Never slip this configuration into release jobs. Assign clear responsibility for re-enabling the guard and removing `inProgress` after implementation.

### Scenario E — Removing `ignored` Reveals a Failing Test

After removing `ignored`, the provider test fails because the JSON response returns `quantity` as a string instead of a number.

**Analysis:** Proof that `ignored` masked a breaking mismatch. Do not re-add `ignored` to turn builds green; fix the wire format or review contract evolution with consumers.

### Scenario F — Stale Stub Artifact from Earlier Build

An earlier CI run generated stubs; later the contract changed yet the generation task didn't run. Consumers keep downloading the old stub.

**Analysis:** Check output provenance, task dependencies, and artifact versions. Never treat a stub file's existence as proof the current contract was processed.

### Scenario G — Confusing Pact Pending with SCC In-Progress

Someone claims "pending Pacts also skip provider tests, so it works identically to SCC in-progress".

**Analysis:** Incorrect. Pact pending behavior governs how verification outcomes are handled in builds, not skipping test execution. SCC `inProgress` omits generating the corresponding provider test while still allowing stub generation. Evaluate actual mechanics rather than similar-sounding names.

### Scenario H — All Contracts Ignored

A module has 20 contracts and all 20 are ignored. JUnit returns 0 failures and the build is green.

**Analysis:** Zero provider verification evidence exists for those contracts. Release gates should catch expected active test count == 0 and block per policy. Never compute 0/0 as 100% coverage.

### Scenario I — Contract Exception Expired

An in-progress contract has an owner and deadline that has passed; a new consumer release is imminent.

**Analysis:** Prioritize completing provider implementation, removing the flag, and verifying. If impossible, delay the consumer feature or guard it behind a feature flag. Never ship by deleting deadlines or obscuring report statuses.

### Scenario J — Provider Code Works Yet Test Setup Is Incomplete

The endpoint returns the right result when tested manually, yet generated tests fail because DB fixtures aren't ready. The team wants to mark the contract `ignored`.

**Analysis:** Manual testing is a signal, not a substitute for reproducible verification. Fix provider state, transaction commits, and fixture cleanup; use `ignored` only under managed exceptions, never treating it as PASS.

## 31. Short Pull Request Review Routine

For PRs adding/modifying contracts, reviewers should ask:

1. Is this an API consumers genuinely use or a proposal?
2. Are `ignored` or `inProgress` flags present? Why?
3. If in-progress, within what scope are stubs used and are they ever advertised as verified?
4. If ignored, which provider tests are lost and which consumers are affected?
5. Are owner, ticket, deadline, and release policy defined?
6. Are there any breaking changes in HTTP request/response?
7. Do generated tests run against the real provider?
8. Are provider states and fixtures isolated?
9. Do test reports break down executed/skipped/not-generated?
10. Does the verified contract set cover all supported consumer versions?
11. Are build results tied to the exact artifact to deploy?
12. Is there a mechanism to catch and block stale exceptions?

These questions belong in review templates or release checklists, not just in testers' memories.

## 32. References

Official sources to verify exact DSL and plugin releases:

- [Spring Cloud Contract — Common Top-Level Elements](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract/common-top-elements.html): `ignored()`, `inProgress()`, and YAML forms.
- [Spring Cloud Contract — How Can I Mark that a Contract Is in Progress](https://docs.spring.io/spring-cloud-contract/reference/howto/how-to-mark-contract-in-progress.html): omits provider tests, still generates stubs, `failOnInProgress`.
- [Spring Cloud Contract — Generating Stubs at Runtime](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner/stub-runner-generate-stubs-at-runtime.html): generating stubs for consumers ahead of provider completion.
- [Spring Cloud Contract Maven plugin — generateTests](https://docs.spring.io/spring-cloud-contract/docs/current/spring-cloud-contract-maven-plugin/generateTests-mojo.html): `failOnInProgress` and `ignoredFiles` settings.

DSL/build examples in this lesson are illustrative; before applying in practice, verify against your project's Spring Cloud Contract, Spring Boot, JDK, and Gradle or Maven versions. No build or academic Content QA was executed solely by authoring this lesson.

## Conclusion

**`ignored` and `in-progress` contracts are not inherently wrong, yet both alter the meaning of contract testing outcomes.** `ignored` reduces or eliminates verification execution for a contract, while `in-progress` lets consumers develop against stubs without generated provider tests. Therefore, a green build or usable stub must never be equated with proven provider compatibility.

To use these two mechanisms safely, clearly separate provisional stubs from verified evidence, measure full contract inventories alongside test execution, keep `failOnInProgress` in release policies, govern `ignored` with owners/deadlines, and always verify exact implementations, consumer versions, and artifact provenance before deploying. **Exceptions must have a reason and an end date; evidence exists only when tests actually execute against the release candidate version.**
