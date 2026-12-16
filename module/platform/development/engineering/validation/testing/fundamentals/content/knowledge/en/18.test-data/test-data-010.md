# Saving Seeds or Failing Inputs for Replay

## Learning Objectives

A defect found during testing can be investigated effectively only when the team can reproduce the conditions that caused it to surface. If the failing run relied on random data, unrecorded database state, or an environment that later changed, someone else may re-run the same test and see no failure. The team then wastes time guessing data, debating root causes, and risks closing a real bug without sufficient evidence.

Saving seeds or failing inputs preserves the exact information needed to recreate a run. This encompasses initial data, inputs, relevant states, configurations, versions, randomness sources, and necessary events within the proper scope. The goal is enabling another person to recreate the same conditions, observe the failure again, verify the fix, and promote the case into the regression suite.

After this lesson, learners can:

- Distinguish data seeds, fixtures, snapshots, failing inputs, and random seeds.
- Identify the information needed to reproduce a failure.
- Choose suitable ways to store initial data: scripts, fixtures, snapshots, or reference datasets.
- Record inputs, states, versions, environments, and randomness sources.
- Reproduce bugs under a controlled workflow and minimize inputs to find minimal conditions.
- Ensure replays are deterministic without implicit dependence on order or shared data.
- Protect sensitive data, manage seed lifecycles, and integrate replays into regression testing.

## 1. Why Save Seeds or Failing Inputs?

Imagine a randomized test builds a cart with multiple items, applies a discount code, changes the address, and submits payment. The test fails with an incorrect final total. If the log records only "expected 450,000, actual 480,000," the team still does not know:

- Which items were in the cart and what their prices were at run time?
- Was the discount code valid and within usage limits?
- Which shipping zone did the address belong to?
- What was the order state before the request arrived?
- Was the request sent once or multiple times?
- Which build, config, and data did the test run against?
- Which random values produced that exact scenario?

Without saving these details, re-running may generate a different cart, state, or execution path. The original failure can vanish while the underlying defect remains.

Saving seeds and inputs enables:

- **Reproduction:** recreating the same data and conditions needed.
- **Investigation:** pinpointing which factor led to the failure.
- **Fix verification:** re-running the exact case that uncovered the defect.
- **Regression:** turning the case into a durable test to catch regressions.
- **Sharing:** enabling teammates to test without guessing inputs.
- **Auditing:** knowing which run, build, and data source produced the evidence.

A replay does not always need byte-for-byte identical logs or execution timings. What matters is recreating defect-relevant conditions so the behavior under test can be observed again.

## 2. Distinguishing Key Concepts

The word "seed" is used in multiple senses in testing. Always specify which type of seed you mean so teammates know what to restore.

| Concept | Meaning | Example |
| --- | --- | --- |
| Data seed | Initial data bringing the system into the target state | Accounts, products, orders, inventory |
| Fixture | Reusable dataset and setup steps for tests | Creating customer, cart, and discount code |
| Failing input | Specific data or request that caused a test to fail | JSON request with quantity 0 |
| Random seed | Initializer for a pseudo-random generator to reproduce choice sequences | Seed `481516` generates the same input sequence in the same generator/version |
| Snapshot | Point-in-time capture of data or environment state | Filtered test database dump |
| Test artifact | File or evidence produced by a run | Logs, traces, requests, responses, reports |
| Replay manifest | Description of all components needed to re-run | Build, environment, seed ID, input file, and random seed |

Concepts can be combined. A replay may use a data seed to build state, a failing input to trigger the bug, and a random seed to reproduce generated data order.

### 2.1. Data Seeds and Random Seeds Are Not the Same

A **data seed** establishes initial business state, such as an account with a 1,000,000 VND balance. A **random seed** initializes a pseudo-random generator so random values or selections can repeat.

One test may need both:

- Data seed creates two accounts and one pending transaction.
- Random seed reproduces the sequence of request IDs or action ordering.
- Failing input is the specific transfer request exposing the defect.

Saving only the random seed is insufficient if base data changed. Saving only the database seed is insufficient if the test also uses random generators to pick timing, values, or execution order.

### 2.2. Saving Inputs Does Not Mean Saving the Whole Environment

A failing request might reproduce in a unit test yet fail to reproduce in an integrated system because dependency states, service versions, feature flags, or clocks differ. Identify the level of reproduction required: function, service, API, system flow, or cross-service interaction.

Full-system snapshots are not always necessary. Saving only the relevant conditions is usually easier to maintain and safer. However, if a failure relies on complex state, controlled snapshots may be necessary.

## 3. Determining What Needs to Be Saved

No single checklist fits every bug. Save enough information to answer: "What does someone else need to recreate the failing conditions and know they are running the exact same case?"

### 3.1. Identifying the Run

Each run should have a unique identifier:

- Execution ID or run ID.
- Test ID and defect ID if already logged.
- Start and end timestamps.
- Executing person, worker, or pipeline.
- Status: `PASS`, `FAIL`, `BLOCKED`, or `NOT RUN`.
- Links to logs, traces, reports, and artifacts.

Identifiers connect inputs to evidence. Avoid generic filenames like `latest.json` if multiple runs can overwrite one another.

### 3.2. Versions and Environment

Record:

- Application commit, build, or image digest.
- Database schema and migration versions.
- Versions of test code, frameworks, and key dependencies.
- Environment, endpoints, and relevant configs.
- Feature flags, locale, timezone, and measurement units.
- Dependent service versions if they affect results.
- Device type, browser, or runtime where needed.

A branch name or generic label like `staging` alone may be insufficient. Where possible, record immutable commits or digests to identify the exact artifact run.

### 3.3. Initial Data and State

Save or describe:

- Required records and their relationships.
- Account, product, order, or transaction IDs.
- State prior to the operation.
- Raw input values and post-normalization values.
- Dependent quantities like quotas, balances, stock, or attempt counts.
- Required data omitted from artifacts due to sensitivity—save safe references or creation instructions instead.

For time-sensitive data, record both the value and reference timestamp. A discount code valid when the test ran may already be expired when replayed days later.

### 3.4. Inputs and Event Sequences

For APIs or messages, save:

- Method, route, or message name.
- Needed headers with secrets stripped.
- Original payload or a sanitized copy preserving the fault-triggering structure.
- Query parameters.
- Request ID, correlation ID, and mock idempotency key.
- Request ordering, retries, and inter-event timing if relevant.

For UIs, save actions, entered data, screen states, and steps leading up to the failure. Screenshots supplement evidence yet rarely replace structured inputs and system state.

### 3.5. Randomness, Time, and Concurrency

If tests involve non-determinism, record:

- Random seed and algorithm/generator version.
- Simulated clock or timestamp.
- Timezone.
- Event ordering.
- Parallel worker or thread count.
- Critical synchronization points or wait intervals.
- Retry or timeout history.

A random seed can reproduce the exact number sequence within the same generator and version, yet does not guarantee identical outputs if algorithms, call orders, or libraries change. Therefore, save generator/version and—best of all—save the actual generated failing input.

## 4. Choosing How to Store Seeds

Several ways exist to save initial data. Choose by size, stability, coupling, and security needs.

| Storage Approach | Suitable When | Watchouts |
| --- | --- | --- |
| Data generation scripts | Structured data rebuildable from scratch | Scripts must be idempotent or have clear resets |
| JSON/YAML/CSV fixtures | Small, reviewable, reusable data | Never store secrets or real personal data |
| SQL seeds | Need relations or states in a test DB | Coupled to schema, insert order, and migrations |
| Database snapshots | Complex states hard to rebuild by script | Size, versioning, consistency, and security |
| API setup sequences | Need data created via public service contracts | Request ordering, permissions, and side effects |
| Event/message fixtures | Failure depends on events or message queues | Preserve schema version, partition key, and ordering |
| Random seed + failing input | Failure surfaced from randomly generated data | Keep generator/version and concrete input |

### 4.1. Data Generation Scripts

Seed scripts can create accounts, products, and orders in a defined state. Benefits include reviewability, editability, and portability across test environments.

Scripts should:

- Declare created data explicitly.
- Use stable identifiers or per-run namespaces.
- Check preconditions before creating.
- Handle re-runs without creating unwanted duplicate records.
- Log created record IDs.
- Provide matching cleanup or reset steps.

### 4.2. Static Fixtures

Static fixtures suit requests, payloads, small configs, or simple record sets. For example, a JSON file holding a payload that breaks a parser. Fixture names should reflect intent and link to the test/defect, e.g., `failing-input-null-date.json`.

Keep real environment data out of fixtures. Use synthetic IDs and sanitized values.

### 4.3. Snapshots

Snapshots capture state at a broader scope. They help when failures depend on intricate data relations or states difficult to script.

Before adopting snapshots, determine:

- Which schema version produced the snapshot.
- Whether it is consistent across tables or services.
- Whether it contains personal data, secrets, or tokens.
- Whether it can restore into an isolated environment.
- Storage size and retention period.
- How it gets updated when schemas or apps evolve.

Never use raw production snapshots as test data. If production-like structure is required, create a sanitized copy approved per policy.

## 5. Saving Failing Inputs

A failing input is the concrete data that, combined with relevant conditions, triggered a failure. The goal is preserving enough input to reproduce—not necessarily hoarding unrelated data.

### 5.1. Saving Raw Payloads

For API failures, preserve:

- Failing payload.
- Needed headers with tokens and cookies removed.
- Query parameters.
- Method and endpoint.
- Actual response.
- Expected result per contract.
- Build and timestamp.

If the payload contains sensitive data, build a sanitized copy preserving fault-triggering traits such as length, type, relationships, or character patterns. Label clearly whether the saved copy is raw or sanitized to avoid confusion.

### 5.2. Preserving Context Around Inputs

A payload may fail only when initial state meets certain conditions. For example, quantity 1 is valid when stock is 1, yet triggers a race condition when two requests both read stock 1. Thus, save:

- Pre-request inventory state.
- Concurrent request count.
- Ordering or synchronization points.
- Outcome of each request.
- Post-completion inventory state.

Saving a single request body alone will not reproduce a race condition.

### 5.3. Saving Post-Normalization Data When Needed

Some bugs emerge only after parsers or validators transform data. Saving the raw payload reproduces at the input boundary; saving post-parse/post-normalize values helps isolate which layer caused the defect.

For example, the date string `"2026-02-30"` might be silently rolled over by a parser into a different date instead of being rejected. Preserve both the raw string and the parsed value when observable.

## 6. Saving Random Seeds and Reproducing Random Data

Property-based testing, fuzzing, and generators produce abundant data. When a case fails, random seeds help replay the choice sequence.

### 6.1. What to Record Besides the Random Seed

Save:

- Random seed value.
- Generator name and version.
- Property-based/fuzzing library version.
- Iteration limit configuration.
- Data size or depth bounds.
- Generation filters or constraints.
- The final input that caused the failure.

The final input is crucial because changing generator call counts or test ordering shifts random sequences.

### 6.2. Seeded Generation Example

~~~python
import random

seed_value = 481516
random.seed(seed_value)

amounts = [random.randint(0, 1_000_000) for _ in range(5)]
print(amounts)
~~~

Under the same environment and call pattern, the seed reproduces the sequence. If the test is later modified to draw one extra random value earlier, subsequent outputs shift. Once a specific value triggers a bug, save that exact failing input so it can run independently.

### 6.3. Shrinking and Input Minimization

A property-based framework can automatically shrink a failing input into a simpler case—for example, reducing a 200-item list down to 3 items. This process is called shrinking.

If the framework lacks shrinking, minimize manually:

1. Remove unnecessary elements or fields.
2. Shrink counts, lengths, or nesting depth.
3. Replace complex values with simpler ones.
4. Keep the failure condition intact.
5. Re-run after every edit.

The desired outcome is a **minimal failing input**: smaller and clearer while still reproducing the defect. Not every defect has a single unique minimal input.

### 6.4. Never Save Only the Seed and Discard the Input

A random seed may stop reproducing if generators change or tests rely on external state. Save both the seed and the concrete failing input. The seed replays generation; the input replays the exact failing case directly.

## 7. Workflow for Reproducing a Failure

An explicit replay workflow narrows discrepancies between finder and investigator.

### Step 1: Confirm Artifacts

Check build, commit, test code, and schema. To reproduce the original defect, run on the version cited in the report. To verify a fix, run on the new build and log results separately.

### Step 2: Prepare an Isolated Environment

Use the appropriate test environment, endpoints, and recorded configuration. Verify dependent services and permissions. Never replay side-effect-producing seeds against production.

### Step 3: Restore Initial Data

Run seed scripts, load fixtures, or restore snapshots. Verify state before sending the failing input. Record IDs of actual created records.

### Step 4: Restore Time and Randomness Factors

Set simulated clocks if time-dependent; configure random seeds and generator versions if needed. For concurrency defects, configure worker count, ordering, and barriers.

### Step 5: Execute the Exact Input

Send requests or perform actions in exact order. Do not swap in "close enough" data without assessing impact. If adjustments are necessary, document every difference.

### Step 6: Observe and Compare

Compare actual results against expected results. Inspect post-action data states, logs, traces, and required side effects.

### Step 7: Save Replay Results

Record replay run ID, build, environment, seed, fixture version, input hash or artifact reference, and conclusion. If unable to reproduce, document environmental or state differences rather than deleting original evidence.

~~~mermaid
flowchart TD
    F[Failure detected] --> C[Collect input, seed, and context]
    C --> M[Create replay manifest]
    M --> E[Restore build, environment, and data]
    E --> V{Preconditions right?}
    V -->|No| R[Adjust setup and note discrepancies]
    R --> E
    V -->|Yes| X[Re-run failing input]
    X --> O[Compare results and state]
    O --> P{Failure reproduced?}
    P -->|Yes| S[Save evidence and minimize input]
    P -->|No| I[Investigate environment or state differences]
    S --> T[Promote stable case to regression]
    I --> M
~~~

## 8. End-to-End Example: Duplicate Transaction Bug on Retry

Suppose a money-transfer API receives a request carrying an idempotency key. When the client sends the request, the server debits the source account, yet the response times out. The client resends the same request. A defect causes the system to debit a second time.

### 8.1. Initial Failure

Conditions:

- Source account balance is 2,000,000 VND.
- Destination account balance is 500,000 VND.
- Transfer amount is 300,000 VND.
- Request ID is `REQ-TRF-481`.
- First request's response is delayed or lost after the transaction is committed.
- Client resends request with the same idempotency key.

Observed result:

- Source account debited 600,000 VND instead of 300,000 VND.
- Two logical transactions recorded for one request.

### 8.2. Data Seed

The seed must create:

| Record | Initial State |
| --- | --- |
| `ACC-SRC-01` | Balance 2,000,000 VND, active |
| `ACC-DST-02` | Balance 500,000 VND, active |
| Request registry | Does not yet contain `REQ-TRF-481` |
| Ledger | No transaction yet for this request |

### 8.3. Failing Input and Events

~~~json
{
  "requestId": "REQ-TRF-481",
  "sourceAccount": "ACC-SRC-01",
  "destinationAccount": "ACC-DST-02",
  "amount": 300000,
  "currency": "VND"
}
~~~

Event sequence to recreate:

1. Send request the first time.
2. Allow server to process and commit transaction.
3. Force response timeout before client receives it.
4. Resend identical payload with the same idempotency key.
5. Read ledger and balances of both accounts.

### 8.4. Expected Result

- Only one logical transaction exists for that request ID.
- Source account ends at 1,700,000 VND.
- Destination account ends at 800,000 VND.
- Retry request returns the existing transaction result or equivalent response per contract.

### 8.5. Replay Manifest

~~~yaml
replayId: REPLAY-TRF-481
defectId: DEF-TRF-092
testId: TC-TRANSFER-IDEMPOTENCY-04
applicationBuild: 4.8.2
databaseSchema: 2026.11.3
environment: isolated-staging
fixture: transfer-retry-seed-v2
input: transfer-retry-481.json
clock: fixed-test-clock-2026-11-22T10:00:00Z
randomSeed: 481516
execution:
  workers: 1
  sequence:
    - submit-request
    - commit-transaction
    - delay-response
    - retry-same-request
expected:
  ledgerEntries: 1
  sourceBalance: 1700000
  destinationBalance: 800000
~~~

This manifest is illustrative. In real systems, never store secrets, tokens, or real account data inside manifest files. IDs must point to safe fixtures in the test environment.

### 8.6. After the Fix

Re-run the exact same seed and event sequence against the patched build. If only one transaction remains and balances match, fix verification passes. Then add the retry case to the regression suite and also test:

- Same request ID with a different payload must be handled per contract, usually rejecting conflict.
- New request ID creates a new transaction when valid.
- Retry after a received response creates no duplicate transaction.
- Timeouts before and after commit points are handled properly.
- Two concurrent requests with the same key do not create two transactions.

## 9. Minimizing Failing Inputs

A complex failing input may include many irrelevant fields. Minimization finds the smallest conditions required for the failure to occur.

### 9.1. Why Minimize?

- Easier to understand root cause.
- Easier to review and hand off.
- Shorter replay execution time.
- Less reliance on large or rare data.
- Produces clean, stable regression tests.

### 9.2. Minimization Workflow

1. Save the original before editing.
2. Define the failure condition that must keep occurring.
3. Remove fields or elements group by group.
4. Re-run after each change.
5. If the failure disappears, restore the removed piece.
6. Continue reducing values, structures, and event sequences.
7. Save the minimized version linked back to the original.

### 9.3. Preserving the Failure Trigger

Never reduce data in ways that accidentally remove the triggering factor. For a race condition, dropping requests from 2 to 1 makes the bug vanish. For a pagination bug, removing a record at a boundary shifts ordering. For a Unicode bug, swapping multi-code-point strings with ASCII removes the cause.

A smaller input is not automatically better if it stops reproducing the failure. Mark an input minimized only when re-running still produces the same failure or underlying error condition under investigation.

### 9.4. Keep Both Original and Minimized Inputs

Retain:

- Original failing input.
- Minimized failing input.
- Minimization steps or tools used.
- Execution results of each version if needed.
- Build and environment.

Never overwrite the original. The original is historical evidence; the minimized version is an investigation and regression asset.

## 10. Making Replays Deterministic

A good replay should yield predictable outcomes under unchanged conditions. Yet some systems contain non-deterministic factors like time, concurrency, message ordering, or external dependencies.

### 10.1. Fixing the Clock

If a bug depends on deadlines, expiration dates, or quota windows, use a fake clock or controlled test time. Record:

- Absolute timestamp and timezone.
- Timestamp units.
- Clock source and override mechanism.
- Timestamps before/after events.

Avoid unrecorded real-time wall clocks when tests inspect precise boundary points.

### 10.2. Controlling Randomness

Record random seeds, generator versions, and final inputs. If tests use multiple generators, save each generator's seed or state separately. Never assume one global seed controls every library or service.

### 10.3. Controlling Concurrency

For concurrency defects:

- Record worker and request counts.
- Define synchronization points or barriers.
- Save observed event ordering.
- Record timeouts, retries, and delays.
- Use repeatable simulation tools where appropriate.

Fixed sleep durations do not guarantee identical ordering across machines. Where possible, use barriers or test hooks to coordinate timing rather than relying on scheduler luck.

### 10.4. Controlling External Dependencies

Tests may call email, payment, map, or partner services. During replay, use sandboxes or contract-aligned stubs if verifying internal logic. If verifying real integration, record sandbox version, configuration, sample responses, and service limits.

Never treat random external responses as an oracle without saving source and timestamp. Consider recording sanitized responses for replay inside the test environment.

### 10.5. Ordering and Shared State

A test can pass alone yet fail after another test due to shared data. Determine:

- Does the test depend on execution order?
- Is data reset between runs?
- Are unique IDs or keys reused?
- Does an earlier test leave state for a later one?
- Do parallel runs collide?

If a test requires a special state, its seed must establish that state explicitly instead of relying on an earlier test.

## 11. Versioning and Lifecycle Management of Seeds

Seeds and failing inputs are test artifacts and must be managed like source code or test documentation.

### 11.1. Identification and Versioning

Every seed should specify:

- Stable Seed ID.
- Version or revision.
- Objective and linked defect/test.
- Compatible schema or application version.
- Owner or responsible team.
- Creation date and review date.
- Creation, execution, and cleanup instructions.

When schemas change, legacy seeds may become invalid. Never silently edit a seed referenced in historical reports; create a new revision and document the superseding link.

### 11.2. Idempotency of Seed Scripts

Seed scripts may run multiple times in pipelines. Clearly define behavior:

- Create fresh records with unique IDs each run.
- Upsert/reset fixed-ID records to baseline state.
- Wipe and rebuild inside an isolated namespace.
- Abort execution if current state is unsafe.

Never let scripts accidentally duplicate records unless generating duplicates is the test objective. Use transactions or dedicated namespaces where appropriate.

### 11.3. Cleanup

After replay:

- Delete test data by namespace.
- Revoke temporary tokens or credentials.
- Purge test queues/messages if permitted.
- Restore configurations and feature flags.
- Retain required artifacts per retention policy.

Never delete data before capturing investigation evidence. For severe failures, retaining sanitized snapshots or fixtures for a fixed window may be warranted.

### 11.4. Maintaining Compatibility

Document which schema and build versions each seed supports. If migrating a seed, keep the original and save migration scripts. Post-migration, validate fixtures to ensure business states remain valid.

## 12. Protecting Data When Saving Inputs and Snapshots

Failing data may contain personal info, auth secrets, financial records, or user content. Saving for reproduction does not authorize storing raw data anywhere.

### 12.1. Sanitizing Sensitive Data

Before saving or sharing:

- Replace real names, emails, phones, and identifiers with synthetic values.
- Strip passwords, API keys, access tokens, refresh tokens, cookies, and secrets.
- Never retain full card numbers or payment details.
- Mask data in logs, screenshots, and traces.
- Preserve structure, length, or relations required for the bug to keep reproducing.

If a defect depends on the exact sensitive value, construct a synthetic value sharing the technical trait or use an access-controlled, time-bounded vault. Never commit secrets into repositories or public tickets.

### 12.2. Access Permissions and Retention

Grant seed or snapshot access only to needed personnel. Record retention limits, purpose, and accountable owner. Purge data once no longer needed per organizational policy.

### 12.3. Verifying Sanitized Copies

After sanitization, re-run the fixture to verify:

- Structure remains valid.
- Critical relationships and states stay intact.
- Failure-triggering properties remain preserved.
- No unintended secrets or personal data remain.

A sanitized copy may stop reproducing the bug if the wrong trigger attribute was altered. Adjust synthetic generation accordingly rather than placing real data into an uncontrolled repository.

## 13. Integrating Replays into Automated Testing

Once a failure is verified with stable data, consider promoting it into a regression test.

### 13.1. From Defect to Regression

1. Retain the original failing input and seed.
2. Author a test case with a clear objective and independent expected result.
3. Place fixtures or setup scripts in a managed test repository.
4. Run against the patched build.
5. Confirm the test passes under reproduction conditions.
6. Identify relevant regression scope.
7. Add the case to the right suite tagged with the defect ID.

Not every failing input belongs in automation. Some bugs depend on external services, special environments, or manual exploration. Keeping a replay manifest and manual steps is reasonable when automation would be brittle or too costly.

### 13.2. Choosing the Test Layer

| Layer | When Appropriate | Seed or Input |
| --- | --- | --- |
| Unit | Defect lies in a function or algorithm | Small input, mocked state |
| Component/service | Defect depends on module config or data | Service fixtures and mocked dependencies |
| API | Defect depends on payload, auth, or contract | Requests, safe headers, and data state |
| Integration | Defect spans multiple components | Cross-component seeds and event sequences |
| System/end-to-end | Defect surfaces only in user journeys | Accounts, data, environment, and UI steps |

Pick the lowest layer capable of reliable reproduction while keeping integration tests where failures depend on component interactions.

### 13.3. Replaying in CI

Pipelines can:

- Load versioned fixtures.
- Spin up isolated environments or namespaces.
- Run tests with failing inputs.
- Collect logs, traces, and states.
- Record outcomes under execution IDs.
- Clean up data after archiving artifacts.

Never let pipelines share one mutable dataset if they can collide. Allocate namespaces per job or run ID.

## 14. When Replays Fail to Reproduce

Failing to reproduce does not mean the original failure was unreal. Investigate the differences.

### 14.1. Comparing Manifests

Compare:

- Build and commit.
- Schema and migrations.
- Seed revision.
- Input hash and payload.
- Configurations and feature flags.
- Timezone, clock, and locale.
- Dependencies and external responses.
- Event ordering, concurrency, and retries.

### 14.2. Checking Mutated Data

A seed may stop establishing the same state because:

- Reference data was deleted.
- Promo codes or accounts expired.
- Migrations altered defaults or constraints.
- Seed scripts failed to reset state cleanly.
- Another test altered shared data.

Verify post-setup state before sending the failing input. Never rely solely on a zero exit code from the seed script.

### 14.3. Checking Non-Deterministic Factors

If a bug appears intermittently, check race conditions, timeouts, message ordering, system timing, and load. Capture traces or add ordering hooks where needed. Log reproduction rate and attempt counts.

### 14.4. Honest Outcome Reporting

If a replay sees no failure:

- Report "not reproduced across N runs on build X."
- Note any environmental or state discrepancies.
- Keep links to the original failure.
- Do not mark the defect fixed without separate supporting evidence.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Saving only error messages | Missing input and state that caused the bug | Save inputs, seeds, environments, and execution IDs |
| Saving only random seeds | Cannot recreate if generator or call order changes | Save generator/version and concrete failing input |
| Saving inputs without state | Payload replays under different conditions | Save fixtures, initial states, and relations |
| Using raw production snapshots | Risks exposing data and secrets | Sanitize, restrict access, use isolated environments |
| Overwriting original failing input | Loses historical evidence | Keep original; store minimized copy separately |
| Non-idempotent seed scripts | Duplicate records after each run | Use explicit IDs, resets, or namespaces |
| Test order dependence | Passes alone yet fails in suite | Seed state explicitly and isolate fixtures |
| Omitting build/schema versions | Unclear whether replay uses matching version | Save commit, build, and schema version |
| Retrying until passing | Masks flaky behavior | Log every run and investigate root cause |
| Not verifying post-setup data | Seed exits cleanly yet state is wrong | Verify preconditions before replaying |
| Saving only screenshots | Lacks inspectable payloads and state | Save logs, inputs, IDs, and structured data |
| Purging fixtures right after execution | Loses ability to investigate | Archive needed artifacts prior to cleanup |

## 16. Replay Manifest Template

The template below serves as a reference frame. Include only fields relevant to the test type; never store secrets or real personal info.

~~~yaml
replayId: REPLAY-<unique-id>
defectId: DEF-<id>
testId: TC-<id>
createdAt: <timestamp-with-timezone>
application:
  build: <build-or-commit>
  schemaVersion: <schema-version>
environment:
  name: <isolated-test-environment>
  locale: <locale>
  timezone: <timezone>
  featureFlags:
    <flag-name>: <value>
seed:
  id: <seed-id>
  version: <seed-version>
  method: script | fixture | snapshot | api-setup
  reference: <safe-artifact-reference>
input:
  format: json | csv | message | ui-sequence
  reference: <safe-artifact-reference>
  sha256: <content-hash>
randomness:
  generator: <generator-name-and-version>
  seed: <random-seed-if-used>
execution:
  order: <ordered-steps>
  concurrency: <worker-count-and-synchronization>
  clock: <fixed-time-or-clock-mode>
expected:
  observableBehavior: <expected-result>
  stateAfterRun: <expected-state>
evidence:
  logs: <artifact-reference>
  traces: <artifact-reference>
  actualResult: <observed-result>
  status: PASS | FAIL | BLOCKED | NOT_RUN
cleanup:
  method: <cleanup-method>
  required: true
~~~

Hashes verify whether artifacts were altered; they do not replace input contents or artifact access permissions. If inputs are encrypted or stored in separate vaults, manifests should contain only safe references and required metadata.

## 17. Checklist Before Concluding a Replay

1. **Objective:** Do you know the exact failure or defect to reproduce?
2. **Input:** Have you saved the failing payload or data?
3. **Seed:** Have you saved the script, fixture, snapshot, or state-creation steps?
4. **Randomness:** Are random seed, generator, and final input saved if needed?
5. **Versions:** Are build, commit, schema, and dependencies recorded?
6. **Environment:** Are locale, timezone, feature flags, and configs clear?
7. **State:** Are preconditions verified after seeding?
8. **Ordering:** Are events, retries, and concurrency recreated where needed?
9. **Oracle:** Is the expected result independent and confirmed?
10. **Evidence:** Are logs, traces, responses, and post-run states linked to run ID?
11. **Security:** Are secrets and personal data removed or protected?
12. **Lifecycle:** Are reset, cleanup, and versioning established?
13. **Outcome:** Is reproduction vs. non-reproduction and its limits documented?
14. **Regression:** Are stable cases promoted into the right suite?

## 18. Self-Check Exercise

A test generates random data for an account registration API. The test fails when the username contains combining Unicode characters, the email includes a plus sign, and the creation timestamp sits right near UTC midnight. Logs record only that the API returned HTTP 500.

Identify what needs to be saved for someone else to reproduce the bug and propose how to minimize the input.

<details>
<summary>Suggested Answer</summary>

- Save the original request payload, including username, email, and timestamp; if personal info is present, substitute synthetic data preserving the combining Unicode trait, plus sign, and timestamp placement.
- Save response, request ID, logs/traces, and test steps that created the data.
- Save random seed, generator/version, and the final concrete input that failed.
- Save build, schema, locale, timezone, clock source, and parser/validator configs.
- Save initial state if the API depends on existing accounts or records.
- Reproduce in an isolated environment using a fixed clock and identical input.
- Minimize field by field: first drop unrelated properties, then shorten the username while retaining combining characters, shorten the email while retaining the plus sign, and vary the timestamp while keeping it near midnight. Re-run after every step to verify the failure persists.
- Keep both original and minimized inputs. Once fixed, convert the stable case into a regression test.

</details>

## Key Takeaways

To replay a failure, preserve far more than an error message. Save failing inputs, seed data or fixtures, initial states, versions, environments, and non-deterministic factors such as random seeds, clocks, event ordering, or concurrency. Verify post-setup state before replaying, preserve originals when minimizing inputs, protect sensitive data, and version seeds. A replay has value when someone else can recreate the conditions, observe the failure again or verify a fix, and promote the stable case into the regression suite with traceable evidence.
