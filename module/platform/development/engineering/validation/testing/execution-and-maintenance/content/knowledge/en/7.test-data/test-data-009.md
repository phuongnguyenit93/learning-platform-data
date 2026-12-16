# Tracing Failing Data for Independent Reproduction

When a test fails, teams usually need more than the test name and assertion message. To reproduce a failure independently, engineers need to know exactly which data flowed through the test, where that data came from, how it was transformed, which records it linked to, and what its state was at the time of failure. A fixture with the same name or a seed identical to the previous run may not recreate the exact same state.

**Tracing failing data** is the process of recording the provenance, identifiers, versions, transformations, relationships, and states of data involved in an execution. The goal is to capture enough evidence for someone else to restore or recreate data conditions, re-run the scenario, and verify outcomes without relying on the bug reporter's memory.

In test operations, this capability helps separate product defects from invalid data, locate the step that distorted data, narrow reproduction scope, shorten triage time, and turn discovered bugs into maintainable regression tests.

## 1. What Is Data Lineage?

Data lineage describes the path data takes from its original source to where it is consumed or produced in the system. Within a test run, that path may include:

1. Reference data loaded from a catalog or database.
2. Fixtures selected by version.
3. Factories creating additional records and links.
4. Test normalization or input conversion.
5. Requests dispatched to services.
6. Services reading, writing, or emitting data.
7. Asynchronous workers updating state.
8. Tests reading results and evaluating assertions.

Each step can alter values, formats, states, or relationships. Storing only the final payload tells the team what the system received, not why the payload held those values. Storing only a seed tells the team where the generator started, not the generator version, reference data, or operation ordering.

A useful trace answers:

- Which data directly relates to the failure?
- Did the data come from a fixture, reference catalog, factory, simulated user, or the system?
- Which version or revision was used?
- Through which steps was the data transformed?
- Which records reference or depend on which other records?
- What values were observed at test boundaries and at failure time?
- How can the data be recreated inside an isolated environment?
- What evidence proves replayed data is equivalent to original data?

### 1.1. Distinguishing Data Lineage from Logs

Logs record runtime events or messages. Data lineage links those events to data identifiers and relationships.

For example, a log may say "order created," whereas lineage reveals which input fixture, customer ID, catalog revision, transformation, and namespace produced that order. Both forms of evidence complement each other:

| Evidence type | Answers the question |
|---|---|
| Log | What happened and when? |
| Trace | Which services did a request or job traverse? |
| Data lineage | Where did data originate, how was it transformed, and what does it link to? |
| Snapshot | What was the concrete data state at a point in time? |
| Test report | What did the test verify and was the result Pass/Fail? |

Do not treat a massive raw log as a substitute for structured lineage. Stable IDs and metadata are needed to connect evidence across sources.

### 1.2. Scope of Tracing

Not every test needs a full database dump. Scope tracing to data capable of influencing outcomes:

- Direct test inputs.
- Reference data referenced by inputs.
- Records created by factories or setup.
- Pre- and post-operation states.
- System-generated outputs.
- Asynchronous or dependent data read during processing.
- Shared data prone to contention during parallel execution.

Start from the failed assertion and trace backward through values participating in that calculation or decision. Expand scope when evidence shows another dependency affected the outcome.

## 2. Assigning Identifiers for Tests and Data

Tracing is trustworthy only when records are unambiguously distinguishable. Never rely on display names or timestamps alone, as they can collide or change.

### 2.1. Linking Run, Attempt, and Test Case

A common identifier model:

| Identifier | Purpose | Example |
|---|---|---|
| Campaign ID | Groups verification runs sharing a goal. | release-2026.12 |
| Pipeline run ID | Single pipeline trigger. | ci-8421 |
| Test run ID | Set of tests executed together. | test-run-8421-checkout |
| Attempt ID | Specific execution attempt, including retries. | attempt-02 |
| Test case ID | Stable test identifier. | checkout-create-014 |
| Data record ID | Business or fixture record. | customer-qa-8421-14 |
| Dataset ID/revision | Dataset and version. | checkout-fixture-v4 |
| Namespace ID | Isolated data scope. | qa-8421-attempt-02 |

One test run can have multiple attempts; an attempt runs multiple tests; a test creates multiple records. Persist these relationships explicitly rather than inferring them from artifact filenames.

### 2.2. Using Stable IDs and Per-Run IDs

Stable IDs identify fixture templates or test cases across runs. Per-run IDs identify specific record instances created within an attempt.

Example:

- **fixture_id=valid-checkout-order** describes the data template.
- **fixture_revision=3** identifies the template version.
- **run_id=ci-8421** identifies the run.
- **record_id=order-qa-8421-0007** identifies the record created in that run.

Never substitute a fixture ID for a record ID. One fixture can instantiate many records, and a record instance may mutate after test execution.

### 2.3. Correlation IDs and Trace IDs

In multi-service architectures, attach a correlation ID or trace ID to requests and related events. These IDs bridge test reports, API gateways, service logs, queue messages, and worker logs.

If each service mints its own trace ID, store parent/child relationships or trace context for backward lookup. Never assume all logs share one request ID. For asynchronous processing, capture message ID, correlation ID, and originating job ID.

## 3. Recording Data Provenance

Provenance reveals where data came from and which component prepared it. Capture both the logical source and concrete revision.

### 3.1. Common Sources

| Source | Information to record |
|---|---|
| Fixture in repository | Fixture ID, revision/commit, file or artifact reference. |
| Reference catalog | Dataset ID, catalog revision, environment, sync timestamp. |
| Seed script | Script revision, parameters, seed ID, verification outcome. |
| Factory/builder | Factory name, version, input parameters, random seed. |
| Generator | Algorithm, library/runtime version, seed, and generator config. |
| API or external service | Endpoint identity, request correlation ID, response metadata, timestamp. |
| Snapshot/database | Snapshot ID, schema revision, creation timestamp, source, and scope. |
| System-generated data | Service/version, creating operation, record ID, and timestamp. |

Record sources in ways that remain retrievable. A filename like `users.json` is insufficient if the file can change; add commit SHA or checksum. Likewise, "staging catalog" is insufficient if staging catalogs change within the same day.

### 3.2. Recording Versions and Fingerprints

For immutable artifacts, store revisions or checksums to pinpoint exact contents. Hashes verify integrity and detect content drift, yet never replace the data itself or access to it.

For sensitive data, do not rely on raw hashes of low-cardinality values as pseudo-anonymization. Hashing emails or phone numbers is trivial to reverse against candidate lists. Prefer synthetic values, protected references, or policy-compliant controlled fingerprints.

### 3.3. Recording State at Time of Use

Reference data may be updated after a test runs. Store the revision or snapshot active when the test read the data, not merely today's latest revision.

For mutable data, record read/update timestamps and record versions where systems expose optimistic locking versions, event sequences, or audit revisions. This distinguishes "current value" from "value the test actually read."

## 4. Tracing Data Transformation Steps

Initial provenance is only the starting point. Many bugs originate during normalization, mapping, calculation, or persistence.

### 4.1. Describing Transformations

Each major transformation step should capture:

- Transformation ID or step name.
- Logic version or code revision.
- Input record IDs or artifact references.
- Output record IDs or artifact references.
- Modified fields and change types.
- Execution timestamp and responsible component.
- Success/failure outcome.
- Correlation ID or trace reference.

For example, a request might normalize `"  vnd "` into currency code `"VND"` and then map it to a currency record ID. If a pricing assertion fails, lineage clarifies whether the defect occurred before or after normalization.

### 4.2. Not Every Byte Needs Logging at Every Step

Capturing everything bloats artifacts, hurts readability, and increases leak risk. Choose diagnostically valuable capture points:

- Before the test sends input.
- After key normalization or validation steps.
- At API call or event publication boundaries.
- After the system creates or updates records.
- Right before a failing assertion.
- After cleanup if cleanup state impacts replay.

For simple, deterministic transformations, store code revision plus input/output fingerprints. For critical or error-prone transformations, store sanitized data or fields required for reconstruction.

### 4.3. Tracking Data Across Multiple Services

In distributed systems, data may be replicated or transformed across multiple shapes:

~~~text
Test fixture
    |
    v
API request
    |
    v
Order service
    |--------------------|
    v                    v
Order record          Payment event
    |                    |
    v                    v
Order database       Queue / worker
                         |
                         v
                    Payment record
                         |
                         v
                    Test assertion
~~~

This diagram shows one scenario spawning multiple records and events. Persist links among them so a faulty payment record traces back to its order and original input.

### 4.4. Recording Order and Timing

In asynchronous flows, timestamps alone cannot guarantee ordering because machine clocks drift. Record event sequences, offsets, message IDs, versions, or logical ordering tokens whenever available.

Store timestamps with timezone or in UTC. For durations within a single process, record monotonic clock intervals. Never infer strict cross-service ordering purely from timestamps without knowing clock skew.

## 5. Recording Relationships Between Records

Bugs frequently reside not in a single field, but in relationships among records—an order pointing to the wrong customer, a payment tied to an old order, or a fixture referencing the wrong catalog entry.

### 5.1. Relationship Model

For every record under investigation, capture key links:

- Parent/child.
- Foreign key or business key.
- Reference ID.
- Event/message ID.
- Which record generated which record.
- Which records read or updated it.
- Version or supersedes/retry-of links.

Example:

~~~yaml
records:
  - record_id: "customer-qa-8421-14"
    type: "customer"
    source_fixture: "customer-valid-v3"

  - record_id: "order-qa-8421-007"
    type: "order"
    created_from_test: "checkout-create-014"
    relations:
      customer_id: "customer-qa-8421-14"
      product_id: "product-reference-P100"
      payment_event_id: "evt-qa-8421-991"
~~~

This structure is illustrative. Use reference IDs rather than duplicating entire records across artifacts.

### 5.2. Distinguishing Business Keys from Technical IDs

Business keys carry domain meaning, such as an SKU or display order code. Technical IDs are internal system-assigned identifiers like UUIDs or database surrogate keys.

A business key may be reused within scope or follow changing rules. Technical IDs often differ in replay environments. When reproducing, save both when meaningful, yet never hardcode an original environment's technical ID as a strict assertion if the replay environment mints fresh IDs.

### 5.3. Recording Relationships at Creation Time

Do not wait until a test fails to query all relationships. Records may already be cleaned up, mutated, or expired from logs. When factories or setup create records, immediately write record IDs and relationships into the run manifest or lineage store.

## 6. Capturing Data State at Failure Time

A failed test can leave data in a state different from initial setup. Saving only pre-run fixtures hides what the system actually altered.

### 6.1. Before/After Snapshots

For risky operations or critical assertions, capture needed pre- and post-state:

| Moment | Content to save |
|---|---|
| Before | Normalized input, related record states, reference revision. |
| Request boundary | Outgoing payload, safe headers, correlation ID. |
| After response | Status, sanitized response body, generated IDs. |
| After persistence | Business fields under verification, version/updated_at. |
| At failure | Actual value, expected value, record versions, and trace. |
| After cleanup | Cleanup outcome, whether records/namespaces still exist. |

Not every test needs a database snapshot. Capture fields and records tied to assertions, especially for write/update tests or asynchronous flows.

### 6.2. Logical Snapshots vs. Physical Snapshots

- **Logical snapshot:** structured export of needed records and relationships, easily sanitized or transformed.
- **Physical snapshot:** point-in-time image of a database, volume, or storage tier.

Logical snapshots are compact, inspectable, and portable across environments. Physical snapshots capture complex states yet are large, sensitive, and engine/version-bound. Choose the form matching replay needs and security policy.

### 6.3. Preserving Original Evidence

After a failure, never edit original artifacts in place to "clean" or patch data. Create a separate replay or redacted copy linked to the original. Record who or what process generated the transformed copy, when, and why.

This preserves chain of custody and lets reviewers distinguish original evidence from re-staged data.

## 7. Building a Minimal Package for Independent Reproduction

Failures reproduce faster when the data package contains strictly what is necessary while retaining relationships and conditions that trigger the bug.

### 7.1. Why Minimize?

Large snapshots carry thousands of irrelevant rows. They slow down replay, increase leak exposure, and obscure root causes for investigators.

Minimization delivers:

- Faster restoration.
- Lower dependency on the original environment.
- Safer sharing across authorized team members.
- Less sensitive data exposure.
- Compact, maintainable regression tests.

### 7.2. Preserving Referential Integrity

Never drop a record simply because it does not appear directly in an assertion. An order may require a customer, product, tax rule, currency, or catalog state to be validly created. When minimizing, keep relational dependencies and reference values influencing logic.

Reduction workflow:

1. Start from the test ID, failed assertion, and affected record.
2. Trace backward through input records and read reference data.
3. Trace forward through created or updated records/events.
4. Retain dependencies needed to reconstruct that path.
5. Prune unrelated records while re-checking foreign keys and business rules.
6. Validate the minimal data package prior to replay.

### 7.3. Shrinking Failure Cases

With large payloads or property-based tests, reduce inputs step-by-step to find the smallest case that still triggers the failure. This process is often called shrinking or delta debugging.

For example, a 50-item payload fails a test. Drop half the items, re-run, and continue narrowing until finding a minimal combination still reproducing the bug.

During shrinking, preserve the seed, generator version, constraint rules, and reduction history. Do not keep only the final input; history explains why the minimal input still represents the original failure.

### 7.4. Confirming the Minimal Package Still Reproduces the Failure

A smaller data package has value only if it still produces the same failure signature or contract violation. After minimizing:

- Re-run multiple times if the failure is intermittent.
- Compare assertions, exceptions, or erroneous outputs.
- Check whether removed dependencies influenced behavior.
- Document differences from the original snapshot.
- Keep a link back to the original artifact.

If the failure vanishes, the package was over-pruned or an unidentified dependency was missed.

## 8. Independent Replay Process

Replay means re-executing a scenario inside a controlled environment using reproducible data and configurations. The goal is confirming the failure occurs independently of the reporter's workstation or personal state.

### 8.1. Components to Restore

A replay package typically requires:

- Test case ID and test code revision.
- Dataset/fixture ID and revision.
- Normalized input or input regeneration steps.
- Reference data revision.
- Data lineage and record relationships.
- Snapshots or seed/setup procedures.
- Config snapshots and relevant feature flags.
- Runtime, dependency, and schema revisions.
- Random seeds and generator versions if applicable.
- External dependency behavior or sanitized recorded responses.
- Execution command, test filter, and artifact references.

Not every replay must restore an entire environment. However, any unrestored differences must be documented explicitly so readers can judge replay fidelity.

### 8.2. Execution Steps

1. **Select failure:** identify run ID, attempt ID, test ID, and failing assertion.
2. **Verify package:** confirm artifacts are readable and revisions/checksums match.
3. **Prepare isolated environment:** provision dedicated schema, namespace, or database.
4. **Restore data:** load reference data, fixtures, and snapshots in dependency order.
5. **Pre-run checks:** verify record counts, relationships, versions, and states.
6. **Restore configuration:** apply effective config, seeds, timeouts, and concurrency settings.
7. **Run test:** apply exact filters and assign a new replay run/attempt ID.
8. **Compare outcomes:** match failure signatures, actual values, and traces.
9. **Record replay outcome:** log PASS/FAIL, differences, and reproduction limitations.

### 8.3. Isolated Replay vs. Original-Condition Replay

Two replay modes may be needed:

- **Isolated replay:** run a single test with private data and one worker to verify logic or input bugs.
- **Original-condition replay:** restore worker counts, shards, ordering, concurrency, and shared data to investigate race conditions or data contamination.

If a bug appears only under parallel execution, isolated replay passing does not prove the bug is gone. If the bug reproduces singly, focus on data, logic, and environment state before chasing race conditions.

### 8.4. Distinguishing Exact Replay from Equivalent Replay

Exact replay restores identical relevant versions, data, configs, and ordering. Equivalent replay uses synthetic data or a different environment while preserving required business conditions.

State clearly which replay level was achieved. Never label an attempt an exact reproduction if external endpoints, reference data, or runtimes changed.

## 9. Handling External Dependencies and Asynchronous Data

Common causes of replay failure involve data from external services or events processed after a test finishes.

### 9.1. External Dependencies

For partner APIs, sandboxes, or shared services, capture:

- Endpoint identity and API version.
- Sanitized request metadata.
- Response status and needed payload portions.
- Call timestamp and correlation ID.
- Rate limit or retry-after headers if present.
- Known service health at execution time.

If an external dependency is unstable or unreachable during replay, use stubs, mocks, or record/replay fixtures. Explicitly label which parts used recorded responses versus live services.

Never swap a live response for a mock silently without noting it in the report. A stubbed replay verifies internal logic, not live integration health.

### 9.2. Queues and Events

For asynchronous flows, record message ID, correlation ID, event type, schema version, sequence/offset, and processing status. If retries or dead-letter queues occurred, record attempt counts and per-attempt outcomes.

A test can publish an event successfully while a downstream worker fails later. Saving only the producer's HTTP response will not reproduce consumer-side failures.

### 9.3. Clocks and Time

For time-dependent logic, capture timezone, effective test timestamp, and clock/mock-clock configuration. For example, coupon expiration tests need the exact evaluation timestamp and timezone.

Inject clocks or pin time in tests whenever feasible. Avoid tests relying on live wall-clock time or running uncontrolled near day/month boundaries.

## 10. Security When Storing and Sharing Failing Data

Replay packages can contain sensitive data, tokens, account details, business payloads, or internal state. Reproducibility never justifies storing unredacted sensitive data.

### 10.1. Minimal Collection and Redaction

Prefer synthetic or sanitized data. Strip or replace:

- Passwords, API keys, tokens, cookies, and session secrets.
- Payment details or credentials.
- Real emails, phone numbers, addresses, and personal identifiers.
- Headers or payloads carrying secrets.
- Fields unrelated to the failure signature.

When cross-record links must hold, use stable package-scoped surrogate tokens so an anonymized customer ID still links to its corresponding order. Never include public mapping tables capable of reversing back to real data.

### 10.2. Preserving Utility After Redaction

Over-redaction can erase the bug itself. Replacing every email with one constant string triggers uniqueness collisions; zeroing all monetary amounts alters business branches.

When sanitizing data:

- Preserve meaningful data types, formats, and lengths.
- Preserve required relationships and uniqueness.
- Preserve boundary values or failure-triggering traits.
- Replace secrets with structurally valid synthetic values.
- Verify the sanitized package still reproduces the failure signature.

Record the redaction workflow version and which fields were transformed.

### 10.3. Access Control and Retention

Replay packages require an owner, justification, access scope, and retention window. Artifacts tied to severe defects or long-lived regressions may be held longer while remaining compliant with data policy.

Never send failing data across unauthorized channels. Store replay packages in access-controlled artifact repositories and link to them rather than pasting sensitive payloads into tickets or public logs.

### 10.4. Evidence Integrity

Record checksum, size, content type, creation timestamp, and source for each artifact. When transferring packages into replay environments, re-verify checksums to confirm files were not altered unexpectedly.

If a package must be adjusted, create a new revision while keeping the original and documenting changes. Never overwrite original data once cited as defect evidence.

## 11. Linking Data Lineage to Defects and Test Reports

Long-lived defects pass through multiple handoffs. Structured data links prevent engineers from rebuilding context from scratch.

### 11.1. Recommended Defect Contents

A data-related defect should capture:

- Description of incorrect behavior and violated criterion.
- Test case ID, run ID, and attempt ID.
- Dataset/fixture ID and revision.
- Reference revision.
- Input or replay package reference.
- Key record IDs and relationships.
- Relevant transformations.
- Sanitized expected and actual values.
- Environment/config/runtime revisions.
- Logs, traces, snapshots, and checksums.
- Replay steps and outcomes per attempt.

If tests did not run because data preflight failed, state that status explicitly. Never open a product defect claiming a test case failed if input data never passed preparation checks.

### 11.2. Links from Test Reports

Test reports should surface accessible links to:

- Data manifest.
- Fixture or seed artifacts.
- Sanitized input snapshot.
- Lineage record.
- Logs/traces.
- Defect ID.
- Replay result.

Links should remain stable across the retention period. If signed URLs expire, reports should still retain artifact IDs or lookup paths.

### 11.3. Using Failure Signatures

Failure signatures compare original failures with replays. A signature can combine test ID, assertion ID, exception type, error code, mismatched actual field, and relevant component.

Avoid hashing entire raw logs because timestamps and request IDs vary across runs. Build signatures from stable attributes while keeping full logs for deep investigation.

## 12. Data Lineage Manifest for a Run

A manifest aggregates identifiers, sources, relationships, and required artifacts. Example:

~~~yaml
schema_version: "1.0"

run:
  run_id: "ci-8421"
  attempt_id: "attempt-02"
  test_case_id: "checkout-create-014"
  commit: "<commit-sha>"
  environment: "staging"
  started_at: "2026-12-11T03:20:00Z"

data_sources:
  - source_id: "checkout-fixture"
    type: "fixture"
    revision: "v4"
    content_sha256: "<fixture-sha256>"

  - source_id: "commerce-catalog"
    type: "reference-data"
    revision: "2026.12.2"
    schema_revision: "catalog-v8"

generators:
  - generator_id: "customer-factory"
    version: "v5"
    random_seed: 481516
    algorithm: "PCG64"

records:
  - record_id: "customer-qa-8421-14"
    type: "customer"
    source_id: "customer-factory"
    namespace: "qa-8421-attempt-02"

  - record_id: "order-qa-8421-007"
    type: "order"
    source_id: "checkout-create-014"
    relations:
      customer_id: "customer-qa-8421-14"
      product_id: "product-reference-P100"

transformations:
  - transformation_id: "normalize-checkout-request"
    revision: "<code-revision>"
    input_ref: "<input-artifact-id>"
    output_ref: "<normalized-input-artifact-id>"

failure:
  status: "failed"
  assertion_id: "checkout-total-equals-expected"
  expected: "<redacted-expected>"
  actual: "<redacted-actual>"
  failure_signature: "<stable-signature>"

artifacts:
  data_manifest_uri: "<manifest-uri>"
  input_snapshot_uri: "<input-uri>"
  lineage_uri: "<lineage-uri>"
  logs_uri: "<logs-uri>"
  trace_uri: "<trace-uri>"
  replay_package_uri: "<replay-package-uri>"
~~~

This is an illustrative example, not a mandatory schema. Adapt field names and structure to your test management system. Manifests must never hold secrets or real personal data.

### 12.1. Validating the Manifest Before Publishing

Before marking a package ready for replay, verify:

- Run, attempt, and test IDs are valid.
- Sources include revisions or checksums.
- Record IDs have no collisions within required uniqueness scopes.
- Relational references point to existing records.
- Transformations cite input/output references.
- Artifacts are readable and checksums match.
- Secrets have been removed or replaced.
- Replay command and target environment are documented.

## 13. Practical Example: Tracing an Order Total Calculation Failure

Suppose an order creation test fails because the actual total is 10,000 VND lower than expected.

**Initial data:** the test uses fixture `checkout-valid-order-v3`, a factory-created customer, product P-100 from catalog revision `2026.12.2`, currency VND, and discount code `SAVE10`.

**Input:** the manifest records a normalized payload containing product ID, quantity, promotion code, and customer ID. The request carries a correlation ID linked to the test case and attempt.

**Transformations:** the order service reads product price and tax category from the reference catalog, applies discount rules, and persists the order. Traces reveal the promotion service returned a different discount than expected.

**Generated data:** the system generates an order ID and payment intent ID. Lineage links them to input, customer, product reference, and promotion evaluation.

**Analysis:** the team discovers the fixture referenced a promotion code whose discount amount was updated in staging while the test oracle still assumed the old discount. This is a mismatch between reference data and expected rules—insufficient basis to claim a product calculation defect.

**Independent reproduction:** the team builds a replay package containing fixture revision, catalog/promotion revision, input, record relationships, and configs. In an isolated environment, they load the old revision to reproduce the original run, then re-run with the new revision to verify expected values under current policy.

**Resolution:** if the test intends to verify the old discount, pin a dedicated versioned catalog fixture. If the test intends to verify current policy, update expected values per reviewed specification and add an appropriate regression case.

This example shows why storing only the request payload is inadequate. The failure depended on reference data read by a downstream service, and only lineage exposed that link.

## 14. Common Limitations of Independent Reproduction

Not every failure can be reproduced identically. Document limitations rather than claiming an exact replay when original conditions no longer hold.

### 14.1. Dependent Data Has Changed

Catalogs, exchange rates, account states, third-party data, or feature flags may have shifted. Without snapshots or pinned revisions, only equivalent replay is possible.

### 14.2. Data Was Already Cleaned Up

Namespaces or records may have been deleted before evidence collection completed. Failure capture must therefore execute before cleanup, or failed-run retention must preserve data under controlled expiry.

### 14.3. Non-Deterministic Behavior

Race conditions, event ordering, clock drift, or scheduler timing can prevent failures from occurring on every run. Recording worker assignments, event sequences, concurrency levels, and timestamps helps reproduce trigger probabilities or conditions without guaranteeing every replay fails.

### 14.4. External Dependencies Unavailable

Sandboxes may expire, partner APIs may change, or responses may not have been captured. Recorded responses or stubs can test internal logic, provided integration limits are noted clearly.

### 14.5. Runtime or Schema Changed

Differing framework versions, database engines, serializers, or schemas can alter replay behavior. Record versions and use matching environments where possible; otherwise log differences and classify the replay as an equivalent check.

## 15. Operational Workflow and Role Responsibilities

Data tracing should be built into test frameworks and pipelines rather than relying on manual post-failure recovery.

### 15.1. Before Execution

- Assign run ID, attempt ID, test ID, and namespace.
- Identify fixture, reference revision, and generator versions.
- Capture config snapshots and runtime versions.
- Validate input data and relationships.
- Confirm artifact destinations and permissions are ready.

### 15.2. During Execution

- Record created record IDs during setup/factory execution.
- Record reference IDs and revisions when read.
- Attach correlation IDs to requests/events.
- Capture transformation metadata at key boundaries.
- Record sanitized actual/expected values on assertion failures.
- Preserve results separately for each attempt and retry.

### 15.3. After Execution

- Generate lineage manifests and validate relationships.
- Package minimal data when a failure requires replay.
- Verify artifacts, checksums, and access permissions.
- Clean up by namespace and retention policy.
- Link packages to defects and test reports.
- Update regression tests or fixture revisions once bugs are resolved.

### 15.4. Role Allocation

| Role | Responsibility |
|---|---|
| Test author | Defines inputs, expected results, test ID, and data requiring tracing. |
| Test data owner | Maintains fixtures, reference revisions, generators, and data contracts. |
| Developer/service owner | Explains transformations, record relationships, and service-generated outputs. |
| QA/test operations | Ensures lineage, replay packages, reporting, and triage workflows. |
| Platform/CI owner | Maintains artifact storage, run IDs, permissions, and retention. |
| Defect owner | Confirms failure signatures, reproduces failures, and logs verification outcomes. |

A team may combine multiple roles, yet clear ownership is essential so packages are not neglected after test failures.

## 16. Tracing and Replay Checklist

### When Designing Tests

- [ ] Tests have stable IDs and clear objectives/assertions.
- [ ] Data sources and reference/input/generated roles are identified.
- [ ] Fixtures, catalogs, and generators carry revisions.
- [ ] Key inter-record relationships are documented.
- [ ] Sensitive data and retention rules are addressed.

### During Execution

- [ ] Run ID, attempt ID, test ID, and namespace are recorded.
- [ ] Normalized actual inputs are stored or referenced.
- [ ] Reference revisions and generator metadata are captured.
- [ ] Record IDs and transformation links are collected.
- [ ] Correlation IDs, traces, and event sequences are linked.
- [ ] Assertion expected/actual values are safely stored.

### Upon Failure

- [ ] Failure signature and involved records are identified.
- [ ] Needed before/after state is captured prior to cleanup.
- [ ] Minimal data package preserves referential integrity.
- [ ] Original artifacts remain preserved intact.
- [ ] Redaction does not alter failure-triggering conditions.
- [ ] Replay package includes execution commands and required revisions.

### During Replay and Defect Closure

- [ ] Replay environment is isolated.
- [ ] Data package, checksums, and relationships are verified.
- [ ] Replay mode is explicitly recorded: exact or equivalent.
- [ ] Outcomes are compared via failure signatures.
- [ ] Unrecoverable limitations or differences are documented.
- [ ] Defects and regression tests link to the appropriate package.
- [ ] Data and artifacts are cleaned up per retention policy.

## Conclusion

Tracing failing data requires recording provenance, revisions, identifiers, transformations, relationships, and data states at meaningful points during a test run. When data is linked to run IDs, attempt IDs, test cases, logs, and traces, teams can trace backward from a failing assertion to the exact inputs and dependencies behind it.

A solid replay package contains minimal data while preserving referential integrity, versions, and reproduction conditions. Packages must be access-protected, checksum-verified, labeled by replay fidelity, and governed by retention rules. Automating this workflow in test frameworks and CI/CD removes dependence on whoever ran the original test—any engineer can restore context, test hypotheses, and convert discovered bugs into maintainable regression tests.
