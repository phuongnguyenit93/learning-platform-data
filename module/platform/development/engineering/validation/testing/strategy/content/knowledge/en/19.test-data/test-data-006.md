# Designing Creation, Reset, Cleanup, and Time-to-Live

Test data determines what state a test starts from, how repeatable it is, and whether the environment stays clean after execution. If data is created manually, depends on a prior run, or is shared across multiple tests, results quickly become flaky and hard to reproduce. If data is not cleaned up properly, queues may hold stale messages, caches may serve expired records, test accounts may accumulate, and subsequent runs may read the wrong state. Therefore, a data strategy must govern the entire lifecycle: creation, reset, cleanup, and time-to-live (TTL).

Within **VALIDATION_TESTING_STRATEGY**, test data lifecycle design must ensure data is fit for purpose, traceable, isolated, reproducible, and deleted or expired per policy. Every data category needs an owner, usage scope, creation method, reset method, cleanup method, and retention period. The design must support standalone runs, repeated runs, and parallel execution without affecting other users' or teams' data.

## 1. Defining the Test Data Lifecycle

### Four Activities to Design Together

The test data lifecycle typically consists of four linked activities:

1. **Create:** prepare initial data and state meeting scenario preconditions.
2. **Reset:** return data or the environment to a known state so tests can be re-run.
3. **Cleanup:** delete or revoke test-created resources after completion or failure.
4. **Expiration (TTL):** automatically stop retaining data after a defined period, even when cleanup fails to run.

Do not treat TTL as a full replacement for cleanup. Cleanup frees resources as soon as possible; TTL is the last line of defense ensuring data does not linger indefinitely when a process crashes or teardown fails.

### Classifying Data by Lifecycle

Before choosing techniques, identify which category the data belongs to:

| Data category | Example | Common management approach |
|---|---|---|
| Shared baseline data | Catalogs, reference configs, region codes | Versioned seeds, read-only during tests |
| Suite-level fixtures | Standard accounts, tenants, products | Created in suite setup, reset at suite boundaries |
| Per-test data | Orders, sessions, transactions, temporary records | Created per test, cleaned up by test ID |
| Per-run data | Namespaces, queues, buckets, or schemas | Created by run ID, deleted on run end or expiration |
| Asynchronous generated data | Messages, jobs, webhooks, outboxes | Track state, handle expiration, clean up per policy |
| Test artifacts | Uploaded files, reports, screenshots | Stored separately, restricted permissions and TTL |
| Data retained for investigation | Error snapshots, logs, traces, repro fixtures | Retained for incident window, then deleted under control |

Shared baseline data must remain immutable during execution. If one test can modify baseline data, other tests become order-dependent or suffer inconsistent results. When mutation is needed, create a dedicated copy for the test.

### Describing Before and After States

For each scenario, clearly define:

- State required before running.
- Newly created data and relationships.
- Fields or states that may be modified.
- Side effects generated in databases, caches, queues, and external services.
- Target state after the test finishes.
- Which resources must be retained for investigation and for how long.
- Which resources must be deleted or revoked.

For example, an order cancellation test must specify the order in a cancellable state, sandbox payment state, unpublished or published messages, inventory before and after the operation, which emails may be sent, and how the order is cleaned up afterward. Deleting only the order record may be insufficient if related messages or transactions remain.

## 2. Setting Requirements for Test Data

### Data Must Fit Purpose and Be Reproducible

A good dataset should:

- Represent the business conditions under test.
- Have deterministic values and relationships.
- Be reproducible with the same fixture version or seed.
- Not depend on leftover data from prior runs.
- Contain no unauthorized secrets or real personal data.
- Carry identifiers for traceability and cleanup.
- Have a clear retention period and owner.

Random data can be helpful for fuzzing or property-based testing, but seeds and failing inputs must be saved. When a bug is found, convert that data into a stable regression fixture.

### Distinguishing Fixtures, Factories, and Seeds

These concepts are commonly used as follows:

- **Fixture:** a standard state or dataset a test needs, potentially including accounts, permissions, records, and relationships.
- **Factory:** a parameterized mechanism to construct objects or data, often helping generate multiple valid variants.
- **Seed:** initial data loaded into an environment, usually versioned and reused across runs.
- **Snapshot:** a captured known state used for fast restoration in isolated environments.
- **Test data builder:** an API or helper constructing readable data structures tailored to a test objective.

Choose the approach matching the test level. Unit tests typically use builders or in-memory object fixtures; integration tests may use factories writing to a real database; E2E tests may call protected setup APIs or rely on environment seeds.

### Identifying Authoritative Data Sources

When the same information appears in a database, cache, search index, and queue, know which source is authoritative. For example, payment status may be confirmed from the authoritative transaction record; the cache is only a read replica.

Clearly define the verification oracle:

- Where is primary data read from?
- Which API or event confirms asynchronous state?
- What is the maximum convergence window for replicas?
- Which data is display-only and must not decide test outcomes?
- When data sources conflict, which team is responsible for verifying?

Do not conclude data was persisted correctly based solely on the UI if the UI can display stale cache data.

## 3. Controlled Data Creation

### Creating Data by Test Level

Each level has suitable preparation methods:

| Test level | Suitable data creation approach | Notes |
|---|---|---|
| Unit | Object builders, in-memory fixtures, fake clocks | No external infrastructure dependencies needed |
| Component | Factories and isolated database/schema | Verify real mappings and constraints |
| Integration | Setup APIs, versioned seeds, dedicated containers | Include relationships and dependency configs |
| System / E2E | Test accounts and tenants, protected admin APIs | Monitor cross-service side effects |
| Performance | Datasets with representative size and distribution | Document seeds, counts, and generation methods |
| Resilience / Recovery | Snapshots or data with verifiable invariants | Include recovery and reconciliation plans |

Do not use the exact same data creation method for all levels. For instance, inserting database records directly in E2E can bypass business rules that real users traverse. Conversely, creating all data through the UI can make the suite slow and brittle.

### Using Business-Meaningful Factories and Builders

Factories should provide valid defaults and allow overriding attributes relevant to the test objective. Function names should express business states—such as creating an active member, creating a pending order, or creating an expired invitation—rather than creating an object with cryptic parameter lists.

Illustrative example:

~~~typescript
const tenant = await testData.createTenant();
const member = await testData.createMember({
  tenantId: tenant.id,
  role: "EDITOR",
  status: "ACTIVE"
});

const invitation = await testData.createInvitation({
  tenantId: member.tenantId,
  email: uniqueTestEmail(),
  expiresAt: fixedClock.now().plus({ days: 2 })
});
~~~

This example illustrates expression style only. In real systems, factories must use supported APIs or mechanisms, check permissions, and record created resources for cleanup.

### Creating Data in Dependency Order

Some data requires parent-child relationships. Define creation order and cleanup order:

- Create tenant before members.
- Create customer before orders.
- Create order before related transactions.
- Create job before publishing events if required by contract.
- Create reference objects before dependent records.

When setup fails midway, know which resources were already created so partial state can be cleaned up. Setup should record IDs immediately after each successful operation rather than saving everything only at the end.

### Using Unique IDs and Namespaces

To avoid test collisions, generate identifiers from run ID and test ID. You can use:

- Prefixes for tenant, account, or resource names.
- UUIDs or uniquely generated IDs per test.
- Separate schemas or databases per worker.
- Cache key prefixes.
- Dedicated queues/topics or subscriptions when infrastructure permits.
- Separate directories or buckets for files.

Identifiers should be sufficiently unique without containing passwords, tokens, real emails, or sensitive data. Log IDs into reports so investigators can locate corresponding resources.

### Versioned Baseline Seeds

Shared seeds should be managed as versioned artifacts. When updating seeds:

- Record version or checksum.
- Define migrations or upgrade paths.
- Verify legacy data remains compatible.
- Allow tests read-only access unless mutation is required by the objective.
- Have a process to reset back to baseline seed.
- Do not allow multiple suites to mutate the same seed concurrently.

If baseline data is large, use snapshots built from validated seeds. Ensure snapshots contain no sensitive production data.

## 4. Designing Safe, Repeatable Resets

### Distinguishing Reset from Cleanup

Reset returns data or an environment to an initial state for re-execution. Cleanup deletes or revokes resources when they are no longer needed. Some reset methods preserve baseline data; others wipe the entire namespace and recreate it.

Examples:

- Resetting one test: delete the test's order and create a fresh one.
- Resetting a suite: roll back transactions or reload fixtures.
- Resetting a database: create a fresh schema from migrations and seeds.
- Resetting an E2E environment: delete the test tenant and related resources, then re-initialize.
- Resetting a worker: purge messages/jobs belonging to the run and confirm consumers no longer process old tasks.

Never reset a shared resource while another test is actively using it.

### Choosing the Right Reset Strategy

| Strategy | How it works | Advantages | Limitations |
|---|---|---|---|
| Transaction rollback | Execute test inside a transaction and roll back | Fast, leaves minimal data | Unsuitable for external side effects or multiple independent connections |
| Delete by namespace | Delete records carrying the run/test ID | Supports parallel runs with separate namespaces | Must track all relationships and non-database resources |
| Create fresh schema/database | Provision a dedicated data environment per run | Strong isolation, easy to drop completely | Time- and resource-consuming |
| Restore snapshot | Restore a baseline state snapshot | Fast for large datasets | Snapshot must match version and hold no sensitive data |
| Re-seed | Delete mutable data and reload seeds | Easy to understand, repeatable | Can be slow and requires dependency management |
| Protected reset API | Invoke admin reset functions in test environments | Preserves business rules and is easy to automate | Must restrict permissions and never expose deletion path to production |

Strategies can be combined. For example, use a dedicated database per worker, transaction rollback for component/integration tests, and run-ID cleanup for queues or files.

### Ensuring Idempotent Resets

An idempotent reset operation can run multiple times and still bring the system to the same target state. For example, deleting a resource that no longer exists should not cause cleanup to fail if the end state is already clean.

Verify that:

- First-time reset succeeds.
- Repeated reset still succeeds.
- Reset after partial setup still cleans up completely.
- Reset does not delete another run's resources.
- After reset, baseline data and invariants hold.
- Caches, queues, and search indexes are also handled per policy.

### Choosing Reset Timing

Resets can occur before each test, before each suite, between steps, or after execution. Define boundaries based on independence and cost:

- Tests needing dedicated state: reset or create fresh data before each test.
- Multiple tests reading baseline data only: share immutable fixtures.
- Multi-step journeys: maintain state within a clearly scoped single test.
- Load tests: reset between iterations to avoid skewing metrics.
- Recovery tests: intentionally retain state to verify post-failure outcomes.

Do not reset too early if investigation evidence must be kept, and do not keep data too long if resources can affect other tests.

## 5. Cleaning Up Data and Resources After Testing

### Building a Cleanup Resource Inventory

Cleanup is not limited to primary records. A journey can create:

- Accounts, tenants, sessions, and tokens.
- Business records and linked records.
- Uploaded files, reports, and object storage objects.
- Cache keys and search indexes.
- Queue messages, jobs, outboxes, and dead-letter records.
- Temporary webhook subscriptions or endpoints.
- Sandbox transactions, invoices, or provider tasks.
- Logs, traces, and artifacts retained under separate retention rules.

Every resource needs a clear lookup method, owner, deletion permissions, and retention condition.

### Cleanup by Dependency Graph

When resources have dependencies, deletion order is usually the reverse of creation order. For instance, delete related transactions and messages before deleting orders or tenants. However, some systems enforce mandatory audit or retention rules prohibiting standard record deletion.

Build a dependency graph and identify exceptions. Do not run broad cascading deletes without knowing the full scope of affected records.

~~~mermaid
flowchart TD
    A["Create test tenant"] --> B["Create member"]
    B --> C["Create order"]
    C --> D["Create sandbox transaction"]
    C --> E["Publish message"]
    E --> F["Create job / artifact"]
    F --> G["Verify results"]
    G --> H["Clean up resources by run ID"]
    H --> I["Verify no resources remain outside retention policy"]
~~~

This diagram shows a simple flow. Actual cleanup order must reflect each component's dependencies and retention policies.

### Safe Teardown Even When Tests Fail

Teardown should execute inside guaranteed blocks, post-test hooks, or independent cleanup processes. Design for scenarios such as:

- Setup fails partway after creating partial state.
- An assertion fails mid-journey.
- The runner is terminated abruptly.
- Network drops during cleanup.
- A resource was already deleted by another process.
- Cleanup of one resource type fails while other types still need handling.

Do not let cleanup failures mask primary test failures. Reports must record primary failures separately from cleanup errors, along with any remaining resources.

### Cleanup Must Have a Safe Scope

All deletions must be restricted by run ID, test ID, or designated namespace. Before deleting, verify ownership markers, environment, and resource state. Cleanup credentials should only be allowed to delete test resources within assigned scopes.

Never wipe an entire database, bucket, queue, or shared tenant to clean up one test. For irreversible or retention-bound data, use sandboxes or compensating workflows instead of trying to delete directly.

### Verifying Post-Cleanup State

Cleanup is complete when scoped resources are handled per policy, not merely when delete commands return success. Verify:

- No temporary records or resources remain outside the retained list.
- No leftover messages/jobs can impact subsequent tests.
- Caches and indexes retain no stale test-created data.
- Temporary tokens, sessions, or permissions have been revoked.
- Files and objects have been deleted or moved to appropriate storage tiers.
- Required audit records remain intact per policy.
- No resources from other runs were affected.

## 6. Designing Expiration and TTL

### What Is TTL and Where Does It Apply?

TTL (time to live) is the duration a piece of data or resource is permitted to exist before expiring or being deleted per policy. TTL can apply to:

- Temporary test accounts or tenants.
- Sessions, tokens, and invitations.
- Cache keys.
- Queue messages and jobs.
- Uploaded files and reports.
- Webhook endpoints or subscriptions.
- Snapshots, logs, and test artifacts.
- Per-run namespaces or databases.

TTL may mean business expiration or physical deletion. For example, an expired token may be rejected even while the record remains in storage; a file may be marked expired before a purge job removes it. Distinguish these two points in time.

### Setting TTL by Purpose and Risk

Do not apply one blanket TTL to every data type. Consider:

- Time required to execute tests and investigate failures.
- Asynchronous delays and retry windows.
- Need to retain artifacts for reproduction.
- Storage capacity and cost.
- Data sensitivity level.
- Audit or retention obligations.
- Likelihood of cleanup interruption.
- Impact if data expires too early or too late.

A TTL that is too short can delete fixtures before tests finish or erase investigation evidence. A TTL that is too long accumulates data, raises costs, and increases exposure risk.

### Distinguishing TTL from Retention

TTL usually describes the lifespan of a data item or resource. A retention policy governs how long data must or may be stored, factoring in legal, audit, investigation, and secure-deletion requirements.

Some test data may need to be kept longer than execution time for debugging, but never longer than organizational policy permits. If a retention policy requires keeping audit records, cleanup must not delete them merely because the test ended.

### When Does TTL Start Counting?

Define the starting anchor:

- From resource creation time.
- From last access time.
- From test completion time.
- From when a run is marked failed.
- From artifact generation time.
- From a business-defined timestamp milestone.

For per-run test data, TTL from creation time is usually easiest to manage and bounds resource lifespan even if the runner vanishes. If TTL is measured from last access, a buggy test could continuously extend the resource and let it live forever. Set a maximum age cap.

### Testing Expiration Behavior

For each data type with TTL, verify:

- Data remains valid before expiration.
- Data is rejected or marked expired at the exact threshold.
- Physical purge removes it within an acceptable lag window.
- TTL is preserved accurately across updates or copies.
- Clock skew does not expire data prematurely or late outside bounds.
- In-flight tasks have clear handling policies when resources expire.
- Records required for audit are not purged against policy.

Do not test TTL using long uncontrolled sleeps. Use mockable clocks for expiration logic when possible; for real purge jobs, verify schedule, lag, and post-job states.

## 7. Managing Asynchronous Data and Distributed Resources

### Tracking Messages, Jobs, and Outboxes

A test may finish before workers complete processing. If cleanup deletes input data while workers are still running, the system can encounter errors or unintended side effects.

Clarify:

- Does the test wait for jobs to reach terminal states before cleanup?
- Under what rules are messages acked, retried, or routed to DLQ?
- Can jobs be cancelled safely?
- Which event ID or run ID links messages to tests?
- Must outbox records be kept for reconciliation?
- Can workers continue running after the runner exits?

For tests verifying retries or recovery, do not purge messages before collecting evidence. Use dedicated namespaces or queues when appropriate.

### Handling Provider Side Effects

External services may retain state after tests end, such as sandbox transactions, webhook subscriptions, or email sinks. Ensure you:

- Use sandbox accounts and environments.
- Attach external reference IDs incorporating run/test IDs.
- Save statuses and reference IDs for reconciliation.
- Use provider cancel or delete APIs if available.
- Set TTL or retention per sandbox policy.
- Document non-deletable resources and provider auto-cleanup windows.

Never send real notifications or real transactions just to test cleanup. If a provider does not support deletion, bound data and lifetime right at creation time.

### Handling Caches and Search Indexes

Deleting a database record does not mean caches and search indexes are clean. Verify:

- Namespaced cache keys have been deleted or expired.
- Invalidation events have been processed.
- Search documents have been removed or updated.
- Replicas or read models have converged.
- No consumer recreates data from leftover messages.

With eventual consistency, cleanup must wait for convergence within a bounded timeout and verify after the window. Avoid fixed sleeps without state checks.

### Coordinating Cleanup Across Multiple Components

A per-run resource registry can track created resources and cleanup status. A registry helps an independent cleanup process find resources when a runner terminates unexpectedly.

Example structure:

~~~json
{
  "runId": "run-2026-11-16-a81f",
  "owner": "test-suite-orders",
  "environment": "integration",
  "createdAt": "2026-11-16T08:00:00Z",
  "expiresAt": "2026-11-16T10:00:00Z",
  "resources": [
    {"type": "tenant", "id": "tenant-test-a81f", "state": "created"},
    {"type": "order", "id": "order-test-a81f", "state": "created"},
    {"type": "queue-message", "id": "event-test-a81f", "state": "pending"}
  ]
}
~~~

This is an illustrative example. A registry must not store secrets or sensitive payloads; it requires access control, retention, and safe state updates.

## 8. Protecting Data and Environments During Create, Reset, and Cleanup

### Using Synthetic or De-identified Data

Test data should be synthetically generated or de-identified per policy. Avoid copying production data to test environments without justification and an approved process.

Verify:

- Names, emails, phone numbers, and addresses do not unintentionally belong to real individuals.
- Tokens, passwords, secrets, and keys are not stored in fixtures or logs.
- Payment data uses sandbox or provider-accepted test values.
- Artifacts and snapshots contain no sensitive data.
- Data is permissioned by tenant and role.
- Test backups have clear retention periods and access controls.

### Authorizing Data Operations

Separate create, read, reset, and delete permissions as needed. For instance, a test runner can create and delete resources in its own namespace, but must not delete shared tenants or read another tenant's data.

Broad reset operations require additional safeguards:

- Confirm target environment.
- Validate namespace or ownership marker.
- Restrict accounts and permissions.
- Audit the operation.
- Have a recovery plan if data is deleted accidentally.

### Avoiding Cleanup on Production

Cleanup and reset mechanisms must default to being restricted to test environments. If a tool can run across multiple environments, it must verify environment and permissions before execution. Do not rely on a single easily omitted environment variable to guard broad deletion actions.

In production, test data or synthetic monitoring must follow dedicated processes, use approved accounts and resources, limit side effects, and never run general-purpose cleanup.

## 9. Designing Operational Workflows for Data Lifecycle

### Setup, Test, Teardown Workflow

A standard workflow may include:

1. Generate run ID and namespace.
2. Check environment, permissions, and resource limits.
3. Prepare required baseline fixtures.
4. Create per-test data and record in the registry.
5. Verify state prior to execution.
6. Run tests and collect evidence.
7. Wait for or cancel asynchronous tasks per policy.
8. Clean up resources following the dependency graph.
9. Verify post-cleanup state.
10. Retain needed artifacts per retention policy.
11. Mark run complete and set TTL for remaining items.

If any step fails, record state and allow cleanup to continue or be safely re-run.

### Periodic Cleanup of Orphaned Resources

A janitor or sweeper process can find expired test resources and clean them up. It should:

- Process only namespaces with test markers and clear ownership.
- Check `expiresAt` or TTL.
- Skip resources actively used by valid running executions.
- Log/audit outcomes.
- Retry transient failures with bounds.
- Escalate undeletable resources to an investigation list.
- Emit metrics on expired resource counts and cleanup failures.

Janitors must never delete by loose name similarity or broad patterns without verifying ownership. A bad purge can cause out-of-scope data loss.

### Monitoring Data Health

Track:

- Active test resources by environment.
- Resources past TTL.
- Age of oldest test data.
- Cleanup success rate.
- Finished runs still holding resources.
- Size of fixtures, snapshots, and artifacts.
- Remaining test messages/jobs.
- Cleanup retries or manual interventions required.

These metrics catch data buildup before it slows environments down or causes collisions.

## 10. Example: Data Lifecycle for E2E Order Creation

Suppose an E2E test verifies a user creating an order, paying via sandbox, receiving events, and viewing order status. The journey uses tenant, member, product, order, transaction, queue message, and email sink.

### Creation

- Generate a run ID and dedicated tenant.
- Create a member with the role under test.
- Create a product and inventory with fixed values.
- Configure the payment sandbox with an external reference tied to the run ID.
- Create an email sink or test recipient address.
- Record all IDs in the registry.
- Verify initial state before starting the journey.

### Execution and Verification

- Submit the order creation request with an idempotency key.
- Wait for the order to reach its terminal state via the authoritative status API.
- Verify the sandbox transaction and event ID.
- Verify inventory, invoice, and audit events.
- Check that the email sink received the message for the right recipient the expected number of times.
- Save traces, logs, and IDs needed for investigation.

### Reset and Cleanup

If the test must re-run:

- Confirm workers finished or safely cancel jobs.
- Delete pending messages belonging to the run or reset the queue namespace.
- Cancel the sandbox transaction if supported by the provider.
- Delete email sink data via sandbox API.
- Delete the order and related records in dependency order.
- Delete cache keys and search documents.
- Revoke sessions and delete the test tenant.
- Verify no resources remain outside retained artifacts.

If the test fails mid-payment processing, do not immediately delete reconciliation data. Mark the run for investigation, retain required IDs and artifacts for the defined short window, and clean up once conclusions are reached.

### Sample TTL Policy

| Resource | Illustrative TTL | Reason |
|---|---|---|
| E2E tenant and data | 2 hours after run ends | Allows short investigation, then cleans up |
| Unprocessed test messages | Short queue retention and run status | Prevents old messages from affecting new runs |
| Test cache keys | Not exceeding test data TTL | Prevents stale data from being read back |
| Screenshots and traces on pass | Short duration per CI policy | Saves storage |
| Artifacts on failure | Longer but bounded duration | Supports investigation and reproduction |
| Mandatory audit records | Per audit policy | Test cleanup must not delete against regulations |

These durations are examples and must be replaced with actual policies for investigation, security, capacity, and retention.

## 11. Criteria for Selecting and Verifying Data Strategies

### Criteria for Reproducible Data

- Has a versioned generation source or seed.
- Has clear IDs and relationships.
- Can be built from scratch in a clean environment.
- State can be verified prior to testing.
- Does not depend on other tests' results.
- Random data saves seeds and inputs.

### Criteria for Reset and Cleanup

- Reset is repeatable and returns data to a deterministic state.
- Cleanup is scoped by ownership and namespace.
- Partial setup failures can still be cleaned up.
- Cleanup can be retried on transient failures.
- Asynchronous resources are handled first or under a dedicated policy.
- Data needed for audit or investigation is not deleted.
- Post-cleanup state is verified.

### Criteria for TTL

- Each resource type has a clear duration and start anchor.
- TTL fits execution, retry, and investigation times.
- Business expiration and physical deletion are distinguished.
- A process exists to handle expired data.
- A maximum age cap exists when TTL can be extended.
- Cleanup and TTL do not conflict with mandatory retention.
- Expired resources and failed purges are monitored.

### Testing the Data Management Mechanisms Themselves

Test fixture, reset, cleanup, and janitor tools:

- Does creating data twice generate unintended duplicates?
- Does reset return data to the exact baseline state?
- Does cleanup accidentally delete other resources?
- Does cleanup work after partial setup?
- Does TTL expire accurately and purge within bounds?
- Are actively used resources deleted prematurely?
- Does the janitor accurately identify test-owned resources?
- When cleanup fails, can it be retried and investigated?

Test data management tools are software too and require verification. A bug in a cleanup helper can impact multiple suites or delete unintended data.

## 12. Common Mistakes

- **Creating data without managing lifecycle:** data accumulates and corrupts future runs.
- **Using mutable shared data:** tests become order-dependent and unsafe in parallel.
- **Cleanup deleting only primary records:** misses caches, queues, files, or provider data.
- **Assuming teardown always runs:** runners can be killed or lose connectivity.
- **Using TTL instead of cleanup:** resources linger longer than needed and can cause side effects while waiting to expire.
- **Setting TTL too short:** data or artifacts vanish before tests or investigations finish.
- **Not recording resource IDs:** unable to find the right data to reset or clean up.
- **Deleting by broad patterns:** can impact other runs or teams' data.
- **Resetting shared databases:** breaks active tests or another team's environment.
- **Ignoring asynchronous tasks:** workers keep using already-deleted data.
- **Ignoring authoritative data sources:** stale caches or read models are mistaken for true state.
- **Retaining artifacts indefinitely:** increases costs and exposure risks.
- **Not testing the janitor:** automated sweepers may delete the wrong data or miss resources.
- **Using production data without controls:** creates privacy and security risks.

## 13. Deliverables Before Finalizing Lifecycle Design

A sufficient plan should include:

1. **Data catalog:** type, purpose, origin, owner, and sensitivity.
2. **Dependency model:** relationships across accounts, tenants, records, messages, files, and external services.
3. **Creation rules:** fixtures, factories, seeds, snapshots, IDs, and namespaces.
4. **Baseline states:** preconditions, final states, and authoritative data sources.
5. **Reset strategy:** scope, timing, execution method, and idempotency.
6. **Cleanup strategy:** dependency graph, permissions, error handling, and post-deletion checks.
7. **TTL / retention policy:** durations, start anchors, extensions, expiration, and physical deletion.
8. **Async management:** messages, jobs, webhooks, outboxes, and side effects to reconcile.
9. **Security controls:** synthetic data, access control, secrets, auditing, and environments.
10. **Monitoring:** expired resources, failed cleanups, storage size, and orphaned runs.
11. **Recovery workflow:** handling partial setups, killed runners, and incomplete cleanups.
12. **Examples and verification criteria:** representative scenarios proving the entire lifecycle works.

Before putting the strategy into use, review:

- Can every test create its required data from a clean state?
- Are fixtures and seeds versioned and reproducible?
- Do IDs and namespaces prevent collisions across runs?
- Is reset safe, idempotent, and harmless to shared resources?
- Does cleanup cover databases, caches, queues, files, and external services?
- Can partial setup or teardown failures recover cleanly?
- Is TTL long enough for execution and investigation while still capping data age?
- Are expiration and physical deletion tested separately?
- Are mandatory retention and audit records preserved?
- Are expired resources and cleanup failures monitored?
- Are sensitive data and deletion permissions controlled?

Designing creation, reset, cleanup, and TTL turns test data into a governed part of the validation strategy. When data is created purposefully, scoped for isolation, reset safely, and expired per policy, teams can run repeatedly and in parallel with trustworthy results. Revisit the data lifecycle whenever journeys, architecture, dependencies, or retention requirements change.
