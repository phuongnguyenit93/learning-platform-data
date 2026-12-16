# Model Versioning and Traceability of Generated Tests

In Model-Based Testing (MBT), test cases are created from models describing system behavior, such as state machines, business workflows, decision tables, or constrained parameter models. When requirements change, the model and generated test suite may also change. Without managing versions and the provenance of each test, teams struggle to answer: which model generated the test, which requirement version it was based on, which tool and configuration were used, which tests are impacted after a model change, and whether run results still represent the product build being evaluated.

Model versioning and traceability of generated tests are part of test design. The goal is to reproduce test generation, explain why a test exists, identify which requirement parts are tested, and assess the impact of changes.

In **VALIDATION_TESTING_TEST_DESIGN**, test cases need inputs, expected results, and clear links to requirements or business rules. With MBT, the traceability chain must go further: from requirements to model elements, from model elements to generated tests, and onward to test executions and detected defects.

## 1. Versions That Must Be Managed

An automatically generated test does not depend solely on the model file. Results can change when requirements, models, generation algorithms, coverage configurations, data, or system versions change.

| Component | Managed Content | Why Versioning Is Needed |
|---|---|---|
| Requirements and business rules | User stories, requirements, constraints, acceptance criteria | Establishes the requirement baseline reflected by the model |
| MBT model | States, events, transitions, guards, actions, decision rules, parameters, constraints | Identifies described behavior and edits across revisions |
| Model schema | File structure, modeling language, syntax version | Determines how to parse and interpret the model |
| Test generator tool | Generator version, libraries, plugins, runtime | Reproduces algorithms and output test format |
| Generation config | Coverage criteria, path bounds, seed, constraints, filters | Same model can produce different suites under different configs |
| Generated test suite | Test list, execution steps, data, expected results | Provides a concrete baseline for review and execution |
| Data / fixtures | Data schema version, fixtures, seed, data-generation rules | Reproduces test input conditions |
| Application under test (AUT) | Build, commit, package, or release | Ties results to the exact product build |
| Execution environment | Environment config, simulators, browsers, platforms | Explains differences across runs |

If you version only the model without versioning the generator and configuration, the same model can still yield different test suites. If you save only the test suite without requirement and product baselines, execution results lack context.

## 2. Versioning MBT Models

Models should be stored in version control alongside source code or controlled engineering documents. Every change needs an author, timestamp, rationale, requirement link, and expected impact description.

### 2.1. Stable Identifiers for Models and Model Elements

Assign a stable identifier to the model, e.g., `ORDER_LIFECYCLE`. Traceable elements also need distinct IDs:

- State: `ST_ORDER_PENDING_PAYMENT`.
- Event: `EV_PAYMENT_FAILED`.
- Transition: `TR_PENDING_TO_FAILED`.
- Guard condition: `GD_PAYMENT_CALLBACK_VALID`.
- Decision rule: `DR_REFUND_ELIGIBILITY`.
- Parameter or constraint: `PM_CUSTOMER_TIER`, `CN_EXPRESS_URBAN_ONLY`.

Stable IDs preserve links when display names or element positions change. Do not use line numbers, array indices, or file names as unique identifiers because they shift when a model is reorganized. If an element's meaning is replaced, create a new ID or explicitly record the replacement relationship; never reuse an old ID for a different behavior.

### 2.2. Versioning Conventions

Teams can use `MAJOR.MINOR.PATCH` versioning, provided the project defines each part clearly. A reference convention:

| Component | Type of Change | Example |
|---|---|---|
| MAJOR | Incompatible structural or semantic model changes; many old links or tests need re-evaluation | Changing payment state interpretation or changing model schema |
| MINOR | Adding new behaviors, states, transitions, or rules while remaining compatible per team rules | Adding a `PaymentReviewRequired` branch |
| PATCH | Fixing description or condition defects without intentionally expanding behavioral scope | Fixing a miswritten label or condition after confirmation |

This is a governance convention, not a guarantee that every PATCH change leaves tests unaffected. Editing a guard can alter paths and suites even when only PATCH increments. Therefore, compare the model and generator output after every change; version labels do not replace impact analysis.

### 2.3. Model Baselines and Releases

A baseline is a model version confirmed as a reference point for a goal, such as release regression testing or evaluating a requirement. A baseline should record:

- Model ID and version.
- Version or snapshot of modeled requirements.
- Reviewer and approval status.
- Effective date or target release.
- Commit or checksum of the model file.
- Behavioral scope and known limitations.

Do not edit a baseline already used for releases or reporting in place. When changes are needed, create a new version and preserve the old baseline so earlier results remain reconstructible. Old baselines can be marked superseded, but never delete history or break links to completed executions.

## 3. Managing Model Changes

Every model edit must be treated as a change to the source of test generation. A small change in a guard or constraint can add, remove, or alter many paths.

### 3.1. Recording Contextual Changes

A commit or change request for a model should specify:

1. IDs of added, modified, or deleted elements.
2. Underlying requirement or business rule.
3. Behavior before and after the change.
4. Rationale and confirmed assumptions.
5. States, transitions, decision branches, or constraints likely affected.
6. Expected generated tests to add, update, or remove.
7. Reviewer and review outcome.

For example, changing `GD_RETRY_ALLOWED` from `retryCount < 2` to `retryCount <= 2` is not merely editing an expression. It allows one additional retry at the limit, altering paths, possible payment requests, and loop-bound tests. The change record must link to the requirement confirming the maximum attempt count.

### 3.2. Model Diffing

Text diffs show which lines changed, yet may fail to convey behavioral meaning. Whenever possible, generate diffs by model element:

| Change Type | Example | Impact Questions |
|---|---|---|
| State added | Added `REFUND_PENDING` | Are new paths or states added that need coverage? |
| State removed | Removed `LEGACY_REVIEW` | Which tests still reference it? How is legacy data handled? |
| Transition added/removed | Added `FAILED → RETRY_PENDING` | Are transition, transition-pair, and invalid-transition tests needed? |
| Guard modified | Changed retry limit or permission rule | Do tests on both sides of the condition change? |
| Action / effect modified | Added audit logging or notification | Must side effects, emission counts, and ordering be checked? |
| Parameter constraint modified | Added currencies or delivery zones | How do positive/negative combinations and coverage denominators change? |
| Expected result modified | Changed error code or fee calculation | Which tests need oracle updates and who approves? |

Element-ID diffs pinpoint affected links regardless of file position. If tooling lacks semantic diff support, maintain a structured changelog listing modified element IDs.

### 3.3. Impact Analysis

Once changed elements are identified, follow the traceability graph to find:

- Related requirements and acceptance criteria.
- Directly or indirectly dependent model elements.
- Generated tests covering those elements.
- Manual or integration tests sharing the same rules.
- Affected data, fixtures, and environments.
- Whether prior execution results still apply to the new baseline.

Impact analysis does not mean rerunning only tests generated directly from the edited element. A state change can affect subsequent paths, other guards, or workflow-wide invariants. Inspect dependencies and regression risk as well.

## 4. Reproducing Test Generation

To reproduce a test suite, retain sufficient generator inputs and output identifiers. At minimum, know the exact model, generator, configuration, and reference data used.

### 4.1. Generation Run Metadata

| Metadata | Example | Purpose |
|---|---|---|
| `model_id` | `ORDER_LIFECYCLE` | Identifies the model |
| `model_version` | `2.4.1` | Version of model logic |
| `model_commit` / `model_hash` | Commit ID or SHA-256 | Pinpoints exact model content |
| `requirements_baseline` | `REQ-2026.04` | Version of modeled requirements |
| `model_schema_version` | `3` | How model structure is interpreted |
| `generator_name` | `mbt-generator` | Test generation tool |
| `generator_version` | `1.8.2` | Algorithm and output format version |
| `generation_config_hash` | SHA-256 of config | Identifies exact generation config |
| `coverage_criterion` | `transition-pair` | Coverage criterion |
| `seed` | `481516` | Reproduces choices when algorithm uses randomness |
| `test_data_version` | `fixtures-12` | Version of data/fixtures |
| `AUT_build` | Commit or build number | Targeted product build |
| `generated_at` | UTC timestamp | Generation time |
| `suite_id` / `suite_hash` | Suite ID and checksum | Immutable identification of output |

Not every generator uses seeds or randomness. When it does, store the seed alongside algorithm version and configuration. If a generator does not guarantee determinism, store the generated test suite itself as an immutable artifact; storing only the seed is insufficient for exact reproduction.

### 4.2. Manifest for a Generated Test Suite

Store a manifest alongside the test suite to capture provenance. Example:

```yaml
suite_id: ORDER_LIFECYCLE_TP_2026_04_15
model:
  id: ORDER_LIFECYCLE
  version: 2.4.1
  commit: 8c21a7d
  schema_version: 3
requirements_baseline: REQ-2026.04
generator:
  name: mbt-generator
  version: 1.8.2
generation:
  criterion: transition-pair
  max_path_length: 12
  seed: 481516
  config_hash: sha256:example-config-hash
aut:
  build: app-2026.04.15.3
test_data:
  version: fixtures-12
  hash: sha256:example-fixture-hash
artifact:
  format: junit-xml-plus-mbt-metadata
  suite_hash: sha256:example-suite-hash
```

Values in this manifest are illustrative. In real implementations, checksums must be computed from actual content; do not use placeholder strings or version labels instead of hashes. Manifests should be archived with test artifacts and run results.

### 4.3. Determinism and Differences Between Two Generations

If the same model, generator, config, seed, and data yield different output, investigate causes: environment dependencies, unstable traversal ordering, random-number libraries, embedded timestamps in tests, or changed input data. For stochastic generators, seeds reproduce runs when everything else matches; they do not guarantee identical results if algorithm versions or input data change.

When upgrading the generator, regenerate from the same model baseline and configuration to compare outputs. If tests change, determine whether the change stems from algorithms, bug fixes, sorting order, or model logic. Neither assume every difference is a bug, nor accept unexplained differences.

## 5. Tracing from Requirements to Generated Tests

Good traceability expresses many-to-many relationships. One requirement can be modeled by multiple transitions or guards; one test path can cover multiple requirements; one model element can be verified by multiple tests.

Basic traceability chain:

```mermaid
flowchart LR
    R[Requirement / Business Rule] --> M[Model Element]
    M --> G[Generated Test]
    G --> X[Test Execution]
    X --> D[Defect / Evidence]
    M --> C[Coverage Result]
    G --> P[Generation Manifest]
    X --> P
```

Each link should use stable IDs with corresponding versions or baselines. Recording only document names or descriptive titles is insufficient, because titles change and one document can hold many rules.

### 5.1. Linking Requirements to Model Elements

Each critical model element should reference one or more requirement IDs. Example:

| Requirement ID | Rule | Model Element |
|---|---|---|
| `REQ-PAY-014` | Only orders pending payment accept payment callbacks | `ST_PENDING_PAYMENT`, `TR_PAYMENT_RESULT` |
| `REQ-PAY-018` | Do not record the same successful transaction twice | `GD_EVENT_NOT_PROCESSED`, `TR_DUPLICATE_CALLBACK` |
| `REQ-PAY-021` | Allow up to two retries within 30 minutes | `GD_RETRY_ALLOWED`, `PM_RETRY_COUNT`, `TR_RETRY` |
| `REQ-ORD-033` | Paid orders cannot be cancelled directly | `ST_PAID`, `TR_CANCEL_PAID_REJECTED` |

If a rule is not yet modeled, log it explicitly as a gap instead of attaching an unrelated element temporarily. If a model element lacks a requirement or rationale, review whether it is a technical rule, assumption, or unapproved behavior.

### 5.2. Linking Model Elements to Generated Tests

Each test should record the elements it covers: visited states, executed transitions, verified guards, satisfied or violated constraints, and chosen path. One test can cover multiple elements; one critical transition may need multiple tests to verify both true and false guard branches.

| Test ID | Path / Primary Data | Covered Model Elements | Requirement |
|---|---|---|---|
| `MBT-PAY-001` | Pending → Paid with valid callback | `TR_PAYMENT_RESULT`, `GD_CALLBACK_VALID` | `REQ-PAY-014` |
| `MBT-PAY-002` | Pending → Failed with failure callback | `TR_PAYMENT_FAILED` | `REQ-PAY-014` |
| `MBT-PAY-003` | Failed → Retry when `retryCount = 1` | `TR_RETRY`, `GD_RETRY_ALLOWED` | `REQ-PAY-021` |
| `MBT-PAY-004` | Failed → reject Retry when `retryCount = 2` | `GD_RETRY_ALLOWED` false branch | `REQ-PAY-021` |
| `MBT-PAY-005` | Paid receives duplicate success callback | `TR_DUPLICATE_CALLBACK`, `GD_EVENT_NOT_PROCESSED` false branch | `REQ-PAY-018` |

These IDs are examples. What matters is storing links to specific elements and branches rather than merely recording `model = ORDER_LIFECYCLE`.

### 5.3. Linking Executions to Test Artifacts

Run results must reference test ID, suite ID, and artifact hash. Also record AUT build, environment, data, timestamp, pass/fail/blocked status, and evidence. If tests are regenerated and content changes, never overwrite historical results of the old suite.

A failure found in `MBT-PAY-004` must trace back to:

1. The run and AUT build tested.
2. The test suite and manifest that generated the test.
3. Test ID, inputs, path, and expected results.
4. Covered guards or transitions.
5. Requirement and baseline that produced the rule.

This chain separates product bugs, model bugs, generator bugs, bad test data, and environment errors.

## 6. Designing Identifiers for Generated Tests

Test IDs must be stable enough for traceability while reflecting substantial changes to test content.

### 6.1. Content- and Path-Stable IDs

IDs can be constructed from the model ID, primary element IDs, and a fingerprint of the path or data:

```text
MBT-<MODEL>-<PATH_OR_ELEMENT>-<CASE_HASH>
```

Example: `MBT-ORDER-TR_RETRY-7F3A21`. The hash differentiates tests sharing the same transition with distinct data or guard branches. Avoid using sequential numbers reassigned on every generation as unique identifiers, because inserting one test at the top of the list can shift every subsequent ID.

### 6.2. When to Keep an ID vs. Create a New ID

- Keep the ID when the test still verifies the same rule, same path semantics, and only non-behavioral descriptions change.
- Update content version or fingerprint when inputs, expected results, or paths change.
- Create a new ID when the test checks a fundamentally different rule or path.
- Mark old tests as superseded/retired without deleting execution history.

Do not force keeping an ID if the new test changed purpose. Conversely, do not change IDs merely because tests were reordered or emitted in a different sequence by the generator.

### 6.3. Separating Logical Tests from Executions

One logical test can run many times across many builds and environments. Separate:

- **Test identity:** test identifier and content version.
- **Suite identity:** test collection and its generation manifest.
- **Execution identity:** a specific run against an AUT build and environment.
- **Result identity:** verdict, logs, and evidence for that run.

Separating these layers prevents treating a test as a single run outcome. History can show the same test passing on an earlier build yet failing on a new build, or passing in one environment and failing in another.

## 7. Managing Tests When the Model Changes

After updating a model, do not simply rerun the generator and overwrite the entire suite. Compare versions and assess impacted tests.

| Diff Outcome | Meaning | Action |
|---|---|---|
| New test | Model added a covered path, branch, or rule | Review objective, expected result, and requirement link |
| Removed test | Path no longer exists or was replaced | Confirm requirement changed; mark old test retired |
| Modified test | Path, input, guard, or expected result changed | Diff content and re-evaluate oracle |
| Unchanged test | Logical content matches prior baseline | Reusable per policy, still check AUT and data |
| New coverage gap | A requirement or model element lacks tests | Add tests or record risk/exception |

### 7.1. Impact-Based Regression Test Selection

From changed elements, trace to direct and dependent tests. Then expand by risk:

- Tests covering edited elements.
- Tests covering transitions before and after those elements.
- Tests covering true/false guards and related boundary values.
- Tests covering longer paths affected by new transitions.
- Tests verifying related invariants and side effects.
- Integration tests with impacted external systems.

If changes involve authorization or sensitive data, expand checks to alternate entry paths and rejection cases. If changes involve timeouts or retries, verify duplicate events, late arrivals, and idempotency.

### 7.2. When to Regenerate the Entire Suite

Full suite regeneration fits when the model schema, generator algorithm, coverage config, or multiple foundational elements change. For localized edits, regenerating only the impacted scope works if tooling supports it and the team can prove no dependencies were missed. Either way, record generation scope, source versions, and diff results.

## 8. Managing Coverage Across Versions

Coverage is meaningful only relative to a clear model baseline and criterion. When the model changes, the denominator can grow, shrink, or shift meaning.

For instance, if the model previously had 12 transitions and the suite covered all 12, adding 2 transitions means keeping the old suite no longer equals 100% transition coverage. Recompute on the new version and publish percentages only after verifying the new transitions have tests.

Report separately:

- State coverage.
- Transition coverage.
- Transition-pair or bounded-path coverage.
- Guard / decision outcome coverage.
- Requirement coverage.
- Constraint or parameter-combination coverage if the model is parameterized.
- Uncovered elements and reasons.

Do not compare coverage percentages directly across two versions if element sets, criteria, or constraints differ without explanation. For example, 95% transition coverage on a 20-transition model is not automatically better than 90% on an 8-transition model if the missing slice belongs to a high-risk payment flow.

### 8.1. Requirement Coverage and Model Coverage

Two perspectives complement each other:

- **Model coverage:** how thoroughly states, transitions, guards, or paths in the model are tested?
- **Requirement coverage:** how thoroughly requirements and business rules are modeled and verified by tests?

A model can hit 100% transition coverage while still missing requirements never added to the model. Conversely, every requirement might link to a model element while the false guard branch lacks tests. Therefore, track both and surface requirements lacking model elements, model elements lacking rationale, and model elements lacking generated tests.

## 9. Lifecycle Management Process for Models and Generated Tests

1. **Lock requirement baseline:** identify approved requirement IDs, versions, and acceptance criteria.
2. **Update model:** edit elements with stable IDs, link requirements, and document rationale.
3. **Review model:** verify states, transitions, guards, actions, constraints, invariants, and error branches.
4. **Create new version and baseline:** record version, commit/hash, schema, and approval status.
5. **Generate tests with manifest:** pin generator, config, coverage criterion, seed, and data.
6. **Review generated tests:** verify paths, inputs, expected results, test IDs, and requirement/model element links.
7. **Compare suites:** identify new, modified, removed tests, and coverage gaps.
8. **Execute tests:** tie results to suite ID, AUT build, environment, and execution ID.
9. **Analyze failures:** trace back from failure to test, model element, requirement, and baseline; distinguish product, model, and generator defects.
10. **Archive artifacts:** retain model snapshot, manifest, suite, results, logs, and coverage reports per retention policy.

### 9.1. Checklist Before Releasing a Test Suite

- Does the model have a clear version, commit/hash, and requirement baseline?
- Do key elements have stable IDs and requirement links?
- Have model changes been reviewed and justified?
- Can the generator and generation config be identified precisely?
- Are seeds or output artifacts saved for reproducibility?
- Does each test carry test ID, path, inputs, expected results, and model element links?
- Have new, modified, and removed tests been reviewed?
- Is coverage computed against the right version and criteria?
- Are gaps, assumptions, and exceptions clearly documented?
- Do execution results tie to the exact suite hash, AUT build, and environment?

## 10. Running Example: Changing Payment Retry Rules

Suppose the initial baseline allows at most one payment retry within 15 minutes. Model `ORDER_LIFECYCLE` version `1.3.0` has guard:

```text
GD_RETRY_ALLOWED:
  retryCount < 1 AND currentTime <= lastFailureAt + 15m
```

A newly approved requirement `REQ-PAY-021` allows up to two retries within 30 minutes. The team updates the guard and links the new requirement:

```text
GD_RETRY_ALLOWED:
  retryCount < 2 AND currentTime <= lastFailureAt + 30m
```

This change must be handled as a new model version, e.g., `1.4.0`, per project conventions. Impacts to review:

| Item | Before | After | Action Required |
|---|---|---|---|
| Requirement | One retry in 15 minutes | Two retries in 30 minutes | Update baseline and requirement link |
| Guard | `retryCount < 1`, 15 min | `retryCount < 2`, 30 min | Review conditions and boundary timestamps |
| Test at `retryCount = 0` | Retry allowed | Retry allowed | Keep test, verify still passes |
| Test at `retryCount = 1` | Retry rejected | Retry allowed | Update expected result or create new test |
| Test at `retryCount = 2` | Unreachable under old limit | Retry rejected | Add new limit test |
| Timing tests | Before/at/after 15 min | Before/at/after 30 min | Regenerate and review time-boundary tests |
| Coverage | Guard true/false under old model | Guard true/false and new loop paths | Recompute coverage on new baseline |

Tests generated from the old baseline must still be preserved with their historical results. The new suite needs a manifest pointing to model `1.4.0`, the new requirement baseline, generator version, and configuration. If a bug appears in the `retryCount = 1` test, readers can trace directly to the guard, requirement, and change request that expanded the limit.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Versioning only the model file | Cannot reproduce suites when generator or config changes | Store a complete manifest for each generation run |
| Editing an old baseline in place | Loses ability to explain historical results | Create a new version and preserve old snapshots |
| Using names or line numbers as element IDs | Links break on renames or model reordering | Use stable IDs and record replacement links |
| Viewing only text diffs | Misses semantic changes to guards or paths | Review semantic diffs and impact analysis |
| Storing only the seed | Cannot reproduce if generator, config, or data changes | Store model hash, generator, config, data, and suite artifact |
| Overwriting old test IDs or results | Loses history and blurs suites | Separate test, suite, and execution identities |
| Keeping old coverage after model changes | Skewed percentages as denominator shifts | Recompute coverage per baseline |
| Tracing tests only to the model | Unclear which requirements a test verifies | Maintain requirement → model element → test links |
| Auto-accepting all generated tests | Risks keeping flawed oracles or nonsensical paths | Review tests and expected results before suite release |
| Deleting obsolete tests | Loses evidence of past runs | Mark retired/superseded and retain history |

## 12. Sample Traceability Metadata for a Generated Test

A test record can hold the following fields, depending on tool format:

```yaml
test_id: MBT-PAY-004
test_version: 2
suite_id: ORDER_LIFECYCLE_TP_2026_04_15
source:
  model_id: ORDER_LIFECYCLE
  model_version: 2.4.1
  model_hash: sha256:example-model-hash
  model_elements:
    - TR_RETRY
    - GD_RETRY_ALLOWED
requirements:
  - REQ-PAY-021
generation:
  generator: mbt-generator
  generator_version: 1.8.2
  criterion: transition-pair
  seed: 481516
scenario:
  initial_state: PAYMENT_FAILED
  history:
    retry_count: 2
  events:
    - RETRY_REQUESTED
expected:
  transition: REJECTED
  state_after: PAYMENT_FAILED
  retry_count_after: 2
  new_payment_request_count: 0
```

This illustrates a traceability structure. In real systems, fields can live in a test management tool, test files, generator reports, or separate metadata. Repeating the entire manifest inside every test is unnecessary if a stable link exists to the suite manifest; however, tests must be able to resolve that metadata.

## 13. Conclusion

Model versioning pinpoints exactly which behavior was described at a given point in time. Traceability of generated tests explains which requirements and model elements produced each test, which tool and configuration generated it, and which product build it ran against. Both practices must work together so MBT outcomes remain reproducible, reviewable, and maintainable across changes.

Use stable IDs, immutable baselines, complete generation manifests, and multi-directional links among requirements, model elements, generated tests, executions, and defects. When a model changes, diff elements and suites, run impact analysis, regenerate affected scopes, and recompute coverage against the new baseline. That way, the test suite is not just an auto-generated list of test cases, but well-sourced evidence of the rules verified.
