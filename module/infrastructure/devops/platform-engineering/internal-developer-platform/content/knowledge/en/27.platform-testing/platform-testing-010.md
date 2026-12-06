# Building Test Data and Safe Resource Cleanup Steps

An Internal Developer Platform (IDP) provides templates, self-service APIs, and workflows so developers can create services, provision resources, and deploy applications. These workflows must be tested with data and resources representing real scenarios: repositories, databases, queues, buckets, namespaces, secret references, identities, policies, and runtime configurations. If test data is not isolated or resources are not cleaned up properly, tests can leak data, disrupt shared environments, incur unnecessary costs, and leave orphaned resources behind.

Test design should treat data and resources as lifecycle-managed objects. Each test run must define what data is created, who owns it, where resources are allowed to exist, how long they may live, and what conditions permit deletion. Cleanup steps must be safe to run repeatedly, resilient to partial failures, and capable of resuming after pipeline cancellations or runner disconnects.

## 1. Distinguishing Test Data from Test Resources

Test data is the content tests use to verify behavior—such as synthetic user records, orders, service configs, or events. Test resources are the infrastructure and services required to execute tests—such as databases, namespaces, buckets, queues, VMs, repositories, and temporary credentials.

The two groups are related yet cleaned up differently. Deleting rows in a database does not release the database itself; deleting a Kubernetes namespace does not guarantee persistent volumes or external cloud resources are removed. Conversely, deleting a database while tests still need to inspect data compromises test reliability.

| Object | Example | Lifecycle to Manage |
|---|---|---|
| Test data | Synthetic users, orders, workflow states | Create fixtures, use, verify, delete or reset |
| Test infrastructure | Databases, queues, buckets, namespaces, VMs | Provision, verify readiness, use, tear down |
| Identities/credentials | Test users, service accounts, tokens, certificates | Grant least privilege, limit TTL, revoke |
| Temporary artifacts | Images, packages, log bundles, snapshots | Tag with run ID, set retention, delete per policy |
| External side effects | Webhooks, email sandboxes, tickets, DNS records | Use sandboxes or stubs, record and clean up via target APIs |

A complete test plan manages both data and resources, including objects created indirectly by providers or controllers.

## 2. Choosing a Test Data Strategy

Not every test needs production-like data. Choose a strategy based on test goals, data sensitivity, stability, and data generation cost.

| Strategy | Description | Best Suited For | Risks to Control |
|---|---|---|---|
| Synthetic data | Newly generated data representing no real individuals | Unit, integration, workflow, and load tests | Must be diverse enough with valid relationships |
| Fixtures | Small predefined datasets for specific scenarios | Regression and stable business logic tests | Shared fixtures may be mutated by other tests |
| Factory-generated data | Data generated from schemas and parameters | Tests needing many variants or linked records | Requires seeds and rules for reproducibility |
| Masked/anonymized data | Real data transformed to reduce identifiability | Compatibility or performance tests needing realistic distributions | Weak transformations may risk re-identification |
| Production snapshots | Controlled copies of production data | Exceptional cases with explicit approval | Very high privacy, security, retention, and access risks |

Prefer synthetic data and fixtures. Use data derived from production only with clear justification, approval, and proper transformation, validation, authorization, and deletion workflows. Never copy a production database into dev/test environments merely for convenience.

## 3. Defining Data Requirements by Test Type

Different test types demand data with different properties:

- **Unit tests:** small, fast to construct, typically using in-process mocks or fixtures.
- **Integration tests:** valid against schemas and behaviors of dependent databases, queues, identities, or APIs.
- **End-to-end tests:** traverses full journeys such as a developer creating a service or deploying an app.
- **Performance/load tests:** realistic scale and distributions, avoiding tiny samples that skew measurements.
- **Security tests:** models permissions, tenants, secrets, and unauthorized access scenarios without real secrets.
- **Disaster recovery tests:** requires snapshots and recoverable consistent states, executed strictly in controlled environments.

A dataset suitable for unit tests is far too small for performance benchmarking. A large load-test dataset is ill-suited for frequent PR pipelines. Match data types, purposes, sizes, and retention policies to each suite.

## 4. Designing Realistic Synthetic Data

Synthetic data must honor business rules and object relationships. Randomly generating invalid records causes tests to fail due to bad data rather than real defects.

A high-quality dataset should:

- Conform to schemas, constraints, and business rules.
- Maintain consistent parent/child, owner/resource, and foreign-key relationships.
- Cover normal, boundary, empty, duplicate, and intentionally invalid cases.
- Reflect realistic distributions of size, state, and frequency.
- Contain no real emails, tokens, phone numbers, or data mistakable for active live records.
- Be reproducible from factories and known seeds.

For example, testing a service-creation workflow requires a valid project, an authorized owner, an active template, an unused service name, and available quota. If any precondition is invalid, the test no longer verifies successful creation.

## 5. Using Reproducible Fixtures and Data Factories

Fixtures are pre-built data; factories generate data dynamically from parameters. Factories excel when tests need varied inputs while preserving valid structures.

Pseudocode example:

```python
def make_service(seed, owner="team-commerce", environment="test"):
    rng = Random(seed)
    suffix = rng.randint(1000, 9999)
    return {
        "service_id": f"svc-test-{suffix}",
        "name": f"orders-test-{suffix}",
        "owner": owner,
        "environment": environment,
        "lifecycle": "active",
    }
```

This illustrates seed usage; real implementations must guarantee ID uniqueness within test scope and conform to system schemas. Fixed seeds aid failure reproduction, yet parallel runs need distinct namespaces to avoid ID collisions. Avoid unrecorded timestamps or unseeded randomness when exact test reproduction is required.

Treat shared fixtures as immutable. If a test must mutate data, create a run-scoped copy or wrap it in a transaction. Never let tests depend on execution order or leftover state from prior runs.

## 6. Managing Sensitive Data and Privacy

Test data can inadvertently contain personal data, customer records, secrets, or operational data. Classify data before introducing it into test environments.

Principles:

- Use synthetic data whenever possible.
- Never place real passwords, access tokens, private keys, cookies, or API keys in fixtures.
- When sourcing from real data, apply masking/tokenization before data leaves approved zones.
- Preserve referential key consistency post-masking so joins and relationships remain meaningful.
- Strip or generalize free-text fields that could carry sensitive details.
- Restrict dataset and log access by environment, team, and purpose.
- Enforce retention and deletion policies on copies, snapshots, and exports.
- Audit transformed datasets to catch remaining identifiable information.

Masking does not automatically equal anonymization. If records can still be re-linked to individuals via keys or rare attributes, treat them as sensitive data. Never publish masked datasets publicly simply because filenames omit personal identifiers.

## 7. Creating Tenant-Scoped Data and Testing Isolation

IDPs commonly serve multiple teams, projects, or tenants. Tests must prove one tenant's data cannot be read or modified by another.

An isolation suite should include:

- Creating two independent tenants with distinct users, services, and resources.
- Verifying Tenant A sees only catalog entries and resources within Scope A.
- Attempting to access Tenant B's resource IDs using Tenant A's identity and asserting denial.
- Verifying list/search APIs never return cross-tenant data.
- Verifying logs, events, artifacts, and caches are not shared across scopes.
- Confirming Tenant A's cleanup never deletes Tenant B's resources.

Do not check only whether the UI hides data. Authorization must hold in the backend across all APIs. Unpredictable IDs never substitute for per-request permission checks.

## 8. Isolating Environments and Namespaces per Run

Each test run should get its own scope to prevent data contention and accidental cleanup collisions. Isolate via namespaces, projects, database schemas, bucket prefixes, queue names, or sandbox accounts.

A test run identifier can derive from pipeline run ID and attempt ID:

```text
testRunId = ci-8421-attempt-2
namespace = test-ci-8421-attempt-2
database = idp_test_ci_8421_attempt_2
bucketPrefix = test/ci-8421-attempt-2/
```

Normalize names to provider constraints and exclude sensitive details. Dedicated namespaces help scope cleanup, though cleanup must still verify owner tags and accounts/projects before deleting.

When tests must share a dependency, use a dedicated managed shared service. In that case, isolate tests via separate tenants/schemas, transactional isolation, or safe fixture resets—never wipe the entire shared database after each test.

## 9. Attaching Ownership Metadata and TTLs to Every Resource

Every test-created resource needs metadata identifying who created it, which run owns it, and when to clean it up. Example:

```yaml
metadata:
  managedBy: idp-test-runner
  purpose: integration-test
  testRunId: ci-8421-attempt-2
  ownerTeam: team-commerce
  createdBy: workload-ci-orders-api
  environment: sandbox
  expiresAt: "2026-12-01T13:00:00Z"
  cleanupPolicy: delete-after-run
```

Commonly required fields:

- `managedBy`: controller or system managing the resource.
- `testRunId`: run identifier that provisioned the resource.
- `ownerTeam` or `serviceId`: business owner.
- `environment`/`project`: deployment scope.
- `createdAt` and `expiresAt`: creation and expiration timestamps.
- `cleanupPolicy`: post-test disposal policy.
- `dataClassification`: sensitivity tier if applicable.

Metadata helps locate orphaned resources yet is not sole authorization to delete. Cleanup must still check resource ID, account, owner, and policy to avoid deleting resources outside the test run.

## 10. Designing TTLs and Automatic Expiration

TTLs (Time To Live) cap how long test resources may persist, curbing costs and limiting test data exposure.

Match TTLs to test types:

- Unit/integration resources may live only for the job duration.
- Ephemeral environments may live for a few hours so developers can inspect results.
- Performance environments may need longer windows, with explicit owners and end schedules.
- Recovery-drill snapshots may follow drill schedules and data retention policies.

Avoid a single one-size-fits-all TTL across all resource types. Too-short TTLs risk deleting resources mid-test; too-long TTLs leave forgotten resources accruing charges. Extensions should require an owner, justification, and hard maximum.

TTL controllers should operate in UTC, tolerate reasonable clock skew, and allow grace periods for active workflows. Grace periods must never become infinite extensions; when state cannot be determined, flag for investigation and alert.

## 11. Designing the Arrange–Act–Assert–Teardown Lifecycle

Tests can follow four phases:

1. **Arrange:** create fixtures, identities, and prerequisite resources; record resource IDs.
2. **Act:** execute the operation under test such as service creation, database provisioning, or deployment.
3. **Assert:** verify outcomes, states, and security invariants.
4. **Teardown:** delete test-owned data and resources, revoke credentials, and verify cleanup.

Register resources for teardown immediately upon creation—do not wait until test end to track what needs removal. If provisioning creates a database and the test crashes before logging the ID, cleanup may lose track of it. A resource registry or workflow-applied tags enable reliable tracking.

Pseudocode example:

```python
created = ResourceRegistry(test_run_id)
try:
    database = provision_test_database(test_run_id)
    created.register(database.id, database.type)

    service = create_test_service(database.endpoint)
    created.register(service.id, service.type)

    assert service.status == "ready"
finally:
    cleanup_by_registry(created)
```

`finally` blocks help, yet are insufficient if processes are killed, runners crash, or pipelines are force-cancelled. Add an independent cleanup controller and TTL sweeper to reclaim leftovers.

## 12. Cleaning Up Resources by Dependency Graph

Resources often depend on one another. For instance, workloads consume secrets, databases, and networks; databases sit in subnets; buckets are referenced by workflows. Deleting in the wrong order causes cleanup failures or lingering resources.

A general rule is tearing down in reverse creation order:

```mermaid
flowchart TD
    A[Environment / Network] --> B[Database / Queue / Bucket]
    B --> C[Secret reference / Config]
    C --> D[Workload / Service]
    D --> E[Test execution]
    E -. cleanup reverse .-> F[Stop test and workload]
    F --> G[Remove dependent config and credentials]
    G --> H[Delete database, queue and bucket]
    H --> I[Delete network and environment]
```

This diagram illustrates one order. In practice, follow provider/controller dependencies. For example, stop workloads before deleting databases; detach volumes before deleting them; delete DNS records after endpoints stop serving.

The cleanup engine should construct a dependency graph or process resources in a defined order. If one step fails, record its state and continue cleaning unrelated independent resources safely rather than halting silently without reporting.

## 13. Designing Idempotent, Retryable Cleanup

Cleanup may execute repeatedly via retries, pipeline reruns, or sweepers rediscovering resources. Sound cleanup is idempotent: if a resource is already deleted, subsequent runs still finish safely.

Principles:

- Identify resources by exact ID, never loose names.
- Verify resource owner, `testRunId`, account/project, and `managedBy` before deleting.
- Treat "already deleted" or "non-existent" within the target scope as success.
- Track cleanup states such as `pending`, `deleting`, `deleted`, `failed`.
- Record provider operation IDs to resume asynchronous deletions.
- Retry transient failures with exponential backoff and jitter.
- Cap retries and route persistent failures to an investigation queue.
- Never repeat non-idempotent side effects like sending real emails or filing new tickets.

Do not blindly treat every HTTP `404` as success. Verify the target provider, account, and resource ID; a `404` caused by targeting the wrong project is a bug to investigate, not successful cleanup.

## 14. Placing Guardrails Before Deletion

Cleanup can destroy data and infrastructure. Therefore, deletion requires guardrails independent of the test code that created the resources.

Before deleting, verify:

- Target account/subscription/project is an approved sandbox or test environment.
- Resource ID exists in the test run registry or bears valid ownership tags.
- `testRunId`, `ownerTeam`, `managedBy`, and `environment` match.
- Resource is not flagged `protected`/`retain` or linked to production.
- No other owners or active consumers remain.
- Resource is not a shared dependency used by concurrent tests.
- Policy allows the deletion type and blast radius.

For large-scale deletions, preview the resource list and object counts beforehand. Require approvals or independent confirmation if cleanup touches long-lived data, shared environments, or high-cost infrastructure.

Never run wildcard account/project deletions solely based on a `test-` name prefix. Prefixes can collide with real resources or be spoofed. Require verified resource IDs and metadata backed by account allowlists and protected-environment denylists.

## 15. Protecting Production and Shared Resources

Test automation must lack production deletion permissions by default. The safest control is withholding production credentials from test cleanup altogether. If a test requires read-only production verification, grant a separate read-only identity.

Safeguards:

- Separate cloud accounts/projects for testing vs. production.
- Scope workload identities strictly to test namespaces/projects.
- Block production account IDs in test runner cleanup policies.
- Enforce cloud/provider deny policies blocking deletion of protected resources.
- Tag critical resources with `protected=true` or lifecycle locks.
- Prohibit cleanup jobs from accepting arbitrary resource IDs from untrusted inputs.
- Enforce server-side policy checks immediately before deletion.

Even a test running inside a test namespace can wipe shared resources if its service account holds cluster-wide permissions. Restrict RBAC and cloud IAM scopes tightly to the test run.

## 16. Cleaning Up Database and Object Storage Data

Cleaning test data requires understanding system relationships and retention. For databases, transaction rollbacks suit tests isolated within one transaction; for multi-side-effect E2E tests, delete by `testRunId` or tenant namespace.

Options:

- **Transaction rollback:** fits when everything runs inside one database transaction with no external side effects.
- **Truncate/reset schema:** suits databases dedicated to one test suite; never use on shared databases.
- **Delete by ownership key:** delete rows matching a specific `testRunId` or tenant ID in foreign-key order.
- **Ephemeral database:** provision a job-specific database and drop the entire instance afterward.
- **Object prefix cleanup:** delete objects under a run-assigned prefix after verifying bucket and owner.

With object versioning, deleting an object may only write a delete marker while retaining older versions. Account for retention, lifecycle rules, and object locks before declaring cleanup complete. Similarly, deleting rows from a primary database with replicas or backups does not erase historical copies immediately.

## 17. Revoking Test Identities, Secrets, and Certificates

Test credentials can grant permissions outliving the test itself. Cleanup must revoke or expire all test-created identities and credentials.

Checklist:

- Delete test users or disable accounts per policy.
- Revoke service accounts/tokens and workload identity bindings.
- Revoke dynamic credential leases.
- Delete secret references and secret versions if permitted by policy.
- Revoke test certificates or let short-lived certificates expire per process.
- Delete temporary SSH keys, PATs, or API keys.
- Confirm credentials are no longer referenced by any workload or pipeline.

Never log raw secret values in cleanup logs. Log only reference IDs, versions, lease IDs, and revocation results. If the credential system is unreachable, mark cleanup pending, alert the owner, and keep retrying—never report complete just because the test process exited.

## 18. Handling Resource Finalizers and Asynchronous Deletion

Some resources do not vanish immediately upon delete calls. Kubernetes finalizers, cloud delete operations, database snapshots, or load balancers may take time to release dependencies.

Cleanup workflows should:

1. Send the delete request with a verified resource ID.
2. Save the operation ID or provider status returned.
3. Poll/watch status with timeouts and backoff.
4. Verify actual completion criteria, not just the HTTP response.
5. If a finalizer stalls, diagnose the blocking controller or dependency before intervening.
6. Never strip finalizers or force-delete without evaluating consequences.
7. Record remaining resources and route to retry/quarantine if deadlines expire.

Force deletions can orphan volumes, IPs, DNS records, or external cloud resources. When unavoidable, require a dedicated runbook, elevated privileges, and follow-up orphan checks.

## 19. Cleanup on Test Failure, Timeout, or Cancellation

Do not clean up only after passing tests. Pipelines can fail anywhere: provisioning creates a database yet bucket creation fails; tests time out while workloads run; runners are killed mid-deletion.

Designs require:

- Updating the resource registry immediately after every successful creation.
- Cleanup hooks for success, failure, timeout, and cancellation if supported by the CI provider.
- An independent cleanup controller operating even when runners die.
- TTLs to reclaim abandoned resources.
- Partial-cleanup status reporting listing remaining resources.
- Bounded retries plus DLQ/quarantine for unrecoverable failures.
- Alerts when resources outlive TTLs or cleanup stalls.

Never place all cleanup responsibility in one trailing pipeline command. Processes can be killed abruptly and skip `finally`. Registries and independent sweepers recover from those failures.

## 20. Detecting and Handling Orphaned Resources

An orphaned resource is one no longer managed by a valid workflow, service, or owner. Orphans arise from failed cleanups, dropped webhooks, deleted owners, or out-of-band creation.

A periodic sweeper can:

- List resources tagged `managedBy=idp-test-runner`.
- Check whether `testRunId` still exists and whether the test run ended.
- Compare `expiresAt` against current time.
- Verify owner, account/project, and protected flags.
- Check whether another consumer is actively using the resource.
- Flag candidates for cleanup, or quarantine if metadata is missing/conflicting.
- Delete per policy and record audits.

Sweepers should support dry-run modes reporting counts and deletion reasons before enabling auto-deletion. For resources missing owners or metadata, prioritize quarantining/alerting and requiring verification rather than deleting solely by age.

## 21. Managing Resources Retained for Debugging

Developers occasionally need to keep a failed test environment alive for investigation. This is valid yet needs bounded retention governance.

Retention requests should include:

- Requester and owner team.
- Justification and linked incident/test run.
- Specific list of retained resources—never hold an entire account/project.
- New expiration deadline and automatic expiry timestamp.
- Permitted data classification and authorized viewers.
- Renewal rules and maximum extension count.

Never disable cleanup across an entire pipeline just to inspect one failure. Snapshot or preserve only the needed database/namespace while cleaning up everything else. Sensitive data remains protected throughout the retention window.

## 22. Using Snapshots and Clones to Speed Up Testing

For tests requiring large datasets or complex states, snapshots cut setup time. However, snapshots carry data and configuration from creation time.

Before cloning a snapshot:

- Verify source provenance and data classification.
- Mask/tokenize sensitive data if derived from real systems.
- Strip credentials, sessions, webhook secrets, and production endpoints.
- Replace identities, hostnames, network routes, and callbacks with sandbox values.
- Ensure the snapshot holds no data prohibited by retention policies.
- Attach owner, `testRunId`, and TTL to clones.
- Clean up clones and temporary snapshots per lifecycle.

Never boot a production clone with live credentials or production network reachability intact. Database snapshots can contain active user sessions or unexpired tokens; invalidate them before opening test environments.

## 23. Controlling External Side Effects

Tests may trigger webhooks, send emails, file tickets, emit messages, call payment gateways, or register DNS records. Some side effects cannot be cleanly undone.

Safeguards:

- Point to sandbox endpoints or mock providers.
- Use email sink addresses and synthetic phone numbers.
- Use payment test modes, never live merchant accounts.
- Pass `testRunId`-scoped idempotency keys on creation APIs.
- Record external resource IDs so items can be cancelled or tagged as test artifacts.
- Never send real notifications to customers or production channels.
- If a provider lacks delete APIs, tag test records and enforce separate retention/cleanup.

Tests must verify side effects were dispatched accurately without executing against production targets. Contract tests or sandboxes yield safer, more repeatable results.

## 24. Avoiding Collisions in Parallel Test Runs

Parallel tests can overwrite shared fixtures, delete each other's data, or exhaust quotas when provisioning simultaneously.

To prevent collisions:

- Provision separate namespaces per test run, worker, or test case.
- Use unique keys incorporating `testRunId`.
- Avoid shared mutable fixtures across parallel tests.
- Use locks only when tests genuinely share non-duplicable resources.
- Set per-project and per-resource-type quota/concurrency caps.
- Clean up only resources owned by the current run.
- Check whether other tests still rely on a shared dependency before deleting it.

Use locks sparingly and with TTLs to avoid deadlocks if runners die. For most integration tests, run-isolated resources are simpler and safer than synchronizing shared access.

## 25. Designing Stateful, Auditable Cleanup Workflows

Cleanup should be an observable workflow, not an opaque end-of-job script.

Reference state flow:

```text
Registered -> CleanupPending -> Deleting -> Verifying -> Deleted
                                   |             |
                                   +-> Retrying  +-> Quarantined
```

Workflows should log:

- Test run ID, resource ID/type, and owner.
- Creation, expiration, and cleanup start/end timestamps.
- Principal executing cleanup.
- Verified guardrails and policy version.
- Provider operation IDs and per-step statuses.
- Errors, retry counts, and quarantine reasons.
- Verification that the resource is gone or validly retained.

Never write secrets or personal data into audit logs. Cleanup actions need correlation IDs linking pipelines, registries, provider operations, and sweepers.

## 26. Measuring Data Management and Cleanup Effectiveness

Useful metrics:

| Category | Metrics | Meaning |
|---|---|---|
| Test data | Setup duration, valid fixture rate, tests using real data | Data preparation quality and cost |
| Isolation | Cross-tenant accesses, test collisions, shared fixture mutations | Isolation effectiveness |
| Cleanup | Cleanup success rate, cleanup duration, retry counts | Resource reclamation capability |
| Orphans | Resources past TTL, orphan age, residual spend | Resource leakage |
| Security | Unrevoked post-test credentials, sensitive data found in artifacts/logs | Safety posture |
| Reliability | Partial cleanup rate, DLQ/quarantine counts, sweeper recovery | Cleanup resilience |
| Developer experience | Environment wait time, manual cleanup interventions | Impact on developer workflow |

Do not count only deleted resource totals. A cleanup job may report success while leaving volumes, snapshots, credentials, or external resources behind. Track orphan discovery, post-delete verification, and spend on resources living past TTL.

## 27. Example: Testing a Template-Based Service Creation Workflow

An integration test exercises creating `orders-api` from a standard template inside a sandbox project.

1. Test runner creates a unique `testRunId` and registers a cleanup plan.
2. Factory creates a test user, project, and namespaced service name.
3. IDP verifies permissions, renders the template, creates a repository, registers the catalog entry, and provisions a sandbox database.
4. Each resource is registered immediately upon creation with owner, environment, `testRunId`, and expiry.
5. Test verifies the repository exists, catalog metadata is accurate, database is ready, and pipeline runs.
6. Test writes a synthetic row to the database and verifies the API reads it back.
7. Teardown stops the workload, revokes test identities/credentials, and deletes the database and repository in dependency order.
8. Cleanup verifier confirms inventory retains zero resources for the test run, excluding validly retained items.

If database creation succeeded while the repository provider timed out, cleanup still locates the database via the registry and deletes it. If the runner is killed, the TTL sweeper catches expired resources, checks ownership, and enqueues cleanup. If database deletion fails due to transient provider errors, the workflow retries and alerts if retry budgets exhaust.

A test counts as fully passing only when both functional assertions and cleanup criteria succeed. If assertions pass while cleanup fails, report the test passing with cleanup degraded/failed so lingering resources are never hidden.

## 28. Pre-Pipeline Review Checklist

| Area | Questions to Verify |
|---|---|
| Purpose | Which behavior and outcome does this test verify? |
| Data strategy | Synthetic, fixture, factory, masked, or snapshot? |
| Data privacy | Are personal data, secrets, or sensitive payloads absent? |
| Determinism | Are seeds, IDs, and initial states reproducible? |
| Isolation | Are runs, tenants, schemas, namespaces, and caches isolated? |
| Ownership | Do all resources carry owner, `testRunId`, `managedBy`, and expiry? |
| TTL | Do expirations fit the test with clear grace periods? |
| Permissions | Does the runner hold least privilege and zero production delete rights? |
| Dependencies | Is resource creation/deletion order documented? |
| Teardown | How does cleanup run on success, failure, timeout, and cancellation? |
| Idempotency | Are cleanup retries safe and resumable? |
| Guardrails | How are accounts, resource IDs, ownership, and protected flags checked? |
| External effects | Are emails, webhooks, tickets, and payments sandboxed? |
| Orphan handling | How are sweepers, quarantine, and dry-runs designed? |
| Audits | Can you trace who created, who deleted, and outcomes? |
| Verification | Are resources, credentials, and data verified cleaned? |
| Metrics | How are setup time, cleanup success, orphan age, and cost measured? |

Building safe test data and resource cleanup lets an IDP test self-service journeys without disrupting other tenants or environments. When data has clear provenance and lifecycles, resources carry owners and TTLs, and cleanup is guarded by policy, idempotency, and independent sweepers, tests can run repeatedly and concurrently while controlling costs, access, and environment integrity.
