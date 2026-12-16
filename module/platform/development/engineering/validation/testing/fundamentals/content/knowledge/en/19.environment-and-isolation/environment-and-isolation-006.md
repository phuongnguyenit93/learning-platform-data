# Isolating Test Files, Data, Network Ports, and Accounts

> **Chapter:** Environment and Isolation  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing fundamentals from distinguishing error, defect, and failure to verification, validation, test levels, and test types; test case design, data and environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage assessment.

## 1. Why Does a Test Environment Need Isolation?

A QA team runs two booking test suites in parallel. Both share the same customer account, seat A12, file upload directory, and fixed service port. The first test holds the seat; the second test starts right after and receives a message that the seat is already held. Another test overwrites the first test's result file. When a service starts, it grabs the port already used by the other test's service. Finally, a tester logs in with a shared admin account and alters data the other tests rely on.

The team sees flaky failures, unable to tell whether bugs come from the product or from tests interfering with one another.

**Test environment isolation** is the practice of organizing resources, data, identities, and dependencies so a test or group of tests can run within a defined boundary without accidentally altering conditions for other tests or out-of-scope systems. Isolation controls blast radius, makes results trustworthy, and aids failure reproduction.

This lesson focuses on four areas that frequently cause conflicts:
- **Files and directories:** temp files, uploads/downloads, logs, artifacts, filenames, and access permissions.
- **Data:** databases, records, tenants, caches, queues, object storage, and fixtures.
- **Network ports and services:** ports, processes, endpoints, network namespaces, and dependencies.
- **Accounts and identities:** users, roles, sessions, tokens, tenants, and data ownership.

Isolation does not necessarily mean every test needs a dedicated server. You can isolate using namespaces, fixtures, transactions, containers, dedicated accounts, dynamic ports, or controlled resets. The isolation level should align with risk, parallelism, and operational cost.

### Learning Objectives

After this lesson, learners can:
- Explain why insufficient isolation distorts test results.
- Design dedicated storage areas for files, logs, and artifacts.
- Isolate data using fixtures, namespaces, tenants, transactions, and cleanup.
- Manage network ports, processes, and dependencies to avoid conflicts.
- Prepare dedicated accounts, roles, sessions, and tokens per testing objective.
- Organize parallel test runs without resource contention.
- Distinguish product failures from environment or test-interference failures.
- Design setup, teardown, reset, and evidence so tests remain repeatable.

## 2. Core Principles of Isolation

Good isolation design starts by identifying which resources are shared, which must be private, and who is responsible for creating and cleaning them up.

### 2.1. The Principles

1. **Clear ownership:** every resource has an owning execution or owner; it is clear who creates it, uses it, and cleans it up.
2. **Dedicated namespaces:** filenames, records, queues, buckets, accounts, or port mappings do not collide across tests.
3. **Least privilege:** accounts and processes hold only permissions needed for the test.
4. **Deterministic setup:** initial state is created repeatably and verified.
5. **Safe cleanup:** remove only resources owned by the current execution; never delete other tests' data by mistake.
6. **Controlled dependencies:** external services are replaced with mocks/sandboxes where suitable; when testing real integration, document endpoints and versions explicitly.
7. **Complete evidence:** preserve execution ID, build, environment, allocated resources, and outcomes.
8. **Failure containment:** if one test fails or is canceled, its impact does not spill into other tests.

### 2.2. Distinguishing Isolation from Spinning Up More Environments

Creating multiple environments does not automatically create isolation. Two containers can still share a database schema, host directory, account, or queue. Conversely, one shared environment can still run many tests safely if each execution has its own namespace, data, accounts, and resource boundaries.

Think of isolation in terms of resources and ownership, not merely environment names like dev, QA, staging, or UAT.

## 3. Defining Isolation Scope Before Running Tests

Before preparing the environment, list every resource the test will read, write, hold, or call.

| Resource | Questions to Answer | Example |
|---|---|---|
| File system | Where does the test write files? Can names collide? | Dedicated artifact folder per execution. |
| Database | Which records/tenant/schema are used? | Data namespace for RUN-042. |
| Cache | Can keys be overwritten by another test? | Dedicated prefix per run. |
| Queue/event | Which messages belong to the test? | Dedicated topic or correlation ID. |
| Network port | Which service listens on which port? | Dynamic port allocated at startup. |
| Process/container | Who starts and stops the process? | Container label tagged with execution ID. |
| Account/session | Which identity is used for the test? | User H1 reserved for the run. |
| External service | Is the endpoint sandbox or production? | Payment sandbox with test reference. |
| Secret/token | Who may read it and for how long? | Short-lived, minimal-scope token. |

### 3.1. Ownership Map

An ownership table can record:

| Resource | Owner | Namespace/Key | Lifecycle | Cleanup |
|---|---|---|---|---|
| File artifact | RUN-042 | run-042/ | Created at run | Delete or retain per policy |
| Booking data | RUN-042 | tenant-test-042 | Setup to teardown | Reset namespace |
| API process | RUN-042 | process/container label | During test | Stop exact process |
| Port mapping | RUN-042 | dynamically assigned port | While process runs | Release on stop |
| Test account | Booking suite | dedicated user alias | Per suite schedule | Reset state/disable |
| Payment sandbox ref | RUN-042 | PAY-TEST-042 | Per test | Reconcile/void per sandbox process |

Ownership must remain clear even on test timeouts, process crashes, or pipeline cancellations. Cleanup cannot run solely along the success path.

## 4. Isolating Files and Directories

Files are among the resources most prone to accidental sharing. Tests may write to the same filename, share a temp folder, or read leftover artifacts from a prior run.

### 4.1. Common Failures

- Test A writes `report.csv` while Test B writes to the exact same path.
- Test B reads an old uploaded file because setup failed to clear prior data.
- Two tests both save images named `screenshot.png` and overwrite each other.
- One test's cleanup deletes an entire shared folder.
- A test depends on an absolute path existing only on the author's machine.
- Temp files are left behind, misleading a subsequent test about state.
- A file is created without flushing/closing before another test reads it.
- A test reads stale artifacts from a previous build or execution.

### 4.2. Creating a Dedicated Directory per Execution

Each execution should have its own root directory, for example:

~~~text
test-artifacts/
  run-042/
    input/
    output/
    downloads/
    screenshots/
    logs/
    reports/
  run-043/
    input/
    output/
    downloads/
    screenshots/
    logs/
    reports/
~~~

This structure ensures:
- Tests know the exact region allowed for writes.
- Multiple runs do not share filenames.
- Artifacts trace back to an execution.
- Cleanup stays bounded within the run's root directory.

Framework-created temporary folders also work, provided the path is passed into the test with a clear lifecycle.

### 4.3. Naming Files with a Namespace

Instead of generic names like `result.json`, use:
- `run-042-booking-response.json`
- `run-042-seat-a12-screenshot.png`
- `run-042-payment-callback.log`

Keep sensitive information out of filenames. Namespacing should rely on execution IDs or synthetic data, never real emails, phone numbers, or tokens.

### 4.4. Checking Permissions and Paths

- Tests write only inside the allocated directory.
- Do not overwrite source files or another execution's artifacts.
- Never use production or personal directories as temporary test storage.
- Verify the file actually exists and has content before reading.
- Handle filenames with accents, spaces, or OS-specific special characters.
- Do not trust paths supplied by untrusted inputs; guard against path traversal and enforce root bounds.
- Run processes with least-privilege read/write permissions.

When testing uploads, verify valid files, invalid formats, and oversized files within an isolated test region. Do not let test files become publicly served or accessible to out-of-scope users.

### 4.5. Safe File Cleanup

Cleanup should:
1. Resolve the execution root from provisioned metadata.
2. Verify the path lies inside an allowed root.
3. Delete only resources created by the execution.
4. Record cleanup success/failure.
5. Maintain a retention policy for logs and artifacts needed for investigation.

Never use broad wildcards or guessed paths to delete files. If a test aborts mid-way, a cleanup job must rely on ownership labels and expiration times to reclaim the right resources.

## 5. Isolating Data in Databases

The database is often the biggest point of conflict because many tests read and write business state there simultaneously.

### 5.1. How Tests Can Interfere with One Another

- Test A creates customer H1; Test B updates H1's email or role.
- Test A holds seat A12; Test B expects the seat to be AVAILABLE.
- Test A deletes an order Test B is using.
- A rerun hits a unique constraint because old data remains.
- Parallel tests update the same record concurrently.
- One test cleans up shared data right after another test created it.
- A test reads an out-of-sync replica and concludes data is missing.

### 5.2. Isolation Strategies

| Strategy | How It Works | Suitable When |
|---|---|---|
| Dedicated database/schema | Each worker or execution owns a separate database/schema. | Strong isolation needed and fast provisioning is available. |
| Dedicated tenant/namespace | Data is tagged with a separate tenant or namespace. | Product supports multi-tenancy or partition logic. |
| ID namespacing | Each run generates unique IDs and queries only run-owned data. | Sharing a database while avoiding record collisions. |
| Transaction rollback | Changes stay inside a transaction rolled back post-test. | Tests align with transaction boundaries and have no external side effects. |
| Fixture/reset | Sets initial state and resets per script. | Suites with standard datasets and reliable reset flows. |
| Snapshot/clone | Clones representative data per execution. | Migration tests or complex data needing consistent state. |

No single strategy suits all test types. Transaction rollback cannot undo sent emails, published messages, or external provider calls. Dedicated tenants are also insufficient if caches or queues lack tenant separation.

### 5.3. Namespacing Data

Use the execution ID as a prefix or ownership field:

- customer: `H1-RUN042`
- order: `O-RUN042-001`
- payment reference: `P-RUN042-001`
- hold: `HOLD-RUN042-A12`

These are illustrative examples. Use IDs valid under the actual schema and avoid embedding sensitive data.

When querying or cleaning up, always scope by namespace/owner. Never run broad deletes across shared tables.

### 5.4. Setup, Reset, and Teardown

A data lifecycle should include:
1. **Allocate:** assign a namespace or database/schema to the run.
2. **Setup:** create fixtures and initial state.
3. **Verify setup:** query or call APIs to confirm fixtures match expectations.
4. **Execute:** run the tests.
5. **Capture evidence:** save request IDs, state, and results.
6. **Teardown:** clean up data owned by the run.
7. **Verify cleanup:** confirm resources are reclaimed or record why any were retained.

If data must be kept after a failure for investigation, mark retention and owner; never leave orphaned data indefinitely without an accountable owner.

## 6. Transaction Rollback Is Not a Cure-All for Every Side Effect

Rollback is helpful but limited.

Suppose a test:
- Creates an order inside a transaction.
- Calls a payment provider sandbox.
- Publishes a message to a queue.
- Sends a confirmation email.
- Then rolls back the database transaction.

The database may revert, yet the payment provider, queue, and email do not automatically revert. The system is now inconsistent.

### 6.1. Handling Side Effects

- Use sandboxes or mocks for external dependencies when real checks are out of scope.
- Use outboxes/test transports where messages can be inspected and cleaned up.
- Use an internal email sink instead of emailing real recipients.
- Use payment test references and sandbox void/refund workflows.
- Attach correlation IDs to trace exact side effects.
- Design explicit cleanup or compensating actions.
- Separate pure transaction tests from end-to-end integration tests.

Never assume a database rollback resets the entire system.

## 7. Isolating Data Across Caches, Queues, and Object Storage

Data does not reside solely in databases.

### 7.1. Cache

Risks:
- Fixed keys overwritten by other tests.
- Stale cache causing tests to read pre-setup state.
- Cleanup flushing shared caches.
- TTLs causing time-dependent flaky failures.

Mitigations:
- Use key prefixes/namespaces per run or tenant.
- Document TTLs and invalidation mechanisms.
- Delete only keys belonging to the run.
- When testing cache behavior, verify cache state explicitly rather than accidentally bypassing it.
- Never flush a shared cache in a multi-user environment.

### 7.2. Queues and Events

Risks:
- Another test's consumer picks up the message.
- Old messages remain in the queue.
- Retries produce duplicates.
- Tests misread events from a prior run.
- Consumers process asynchronously after test cleanup ran.

Mitigations:
- Use dedicated queues/topics or routing keys when possible.
- Attach correlation IDs, event IDs, and execution IDs.
- Poll for observable processing conditions instead of arbitrary sleeps.
- Clarify consumer group and subscription ownership.
- Provide a way to drain/clean up run-owned messages.
- Test idempotency and duplicate delivery per objective.

### 7.3. Object Storage

- Dedicated buckets/containers or prefixes per execution.
- Access policies scoped strictly to the needed run.
- Never write files into production buckets.
- Use unique object keys and owner metadata.
- Perform bounded prefix-based cleanup.
- Retain artifacts needed for investigation under a retention policy.

## 8. Isolating Network Ports and Processes

Test services often listen on network ports. If multiple tests bind to the same fixed port, they can contend or route requests to the wrong process.

### 8.1. Common Failures

- Service A occupies port 8080; service B fails to start.
- Test B sends requests to service A left running from an earlier run.
- An old process was never stopped, causing new tests to hit the wrong version.
- Two containers publish the same host port.
- A freed port gets grabbed by another process before the test binds to it.
- Health checks pass against the wrong process or an unready service.
- Tests call an unintended real endpoint due to a misconfigured base URL.

### 8.2. Prefer Dynamic or Assigned Ports

If the framework/OS supports it, request an available port when the service starts and read back the bound port from the service handle. Avoid probing for a free port first and binding later, because a race exists between those two steps.

In container environments, services can listen on a stable internal port while publishing a dynamic host port. Tests must read the assigned endpoint rather than hard-coding host ports.

### 8.3. Managing Process Ownership

Each test run should track:
- Which processes/containers it started.
- PID/container IDs or labels.
- Port mappings.
- Logs and health endpoints.
- How to stop the process.
- Startup timeouts and readiness conditions.

Never terminate a process solely because it holds an expected port; verify it belongs to the current execution. Never kill shared processes or someone else's services.

### 8.4. Readiness Differs from an Open Port

An open listening port does not prove a service is ready. Readiness may require:
- Reachable dependencies.
- Completed migrations.
- Initialized caches/fixtures.
- Subscribed consumers.
- Health state transitioning to READY.

Tests should await health/readiness with a timeout and log diagnostics if timed out.

## 9. Isolating Networks and External Endpoints

A test can accidentally call production or an endpoint shared with other tests.

### 9.1. Distinguishing Endpoint Environments

- **Local:** service running on the test host or local container.
- **Test/staging:** shared environment approved for testing.
- **Sandbox:** vendor-provided test environment.
- **Mock/stub:** contract-based simulated dependency.
- **Production:** live system; never use for arbitrary testing.

Every endpoint must be explicitly configured and visible in execution metadata.

### 9.2. Guardrails Against Calling Production by Mistake

- Maintain per-environment endpoint allowlists.
- Never set production URLs as defaults in test configs.
- Separate sandbox and production secrets.
- Block outbound traffic to unapproved hosts in CI where feasible.
- Validate the base URL before running tests with side effects.
- Use unmistakably test-labeled data.
- Require explicit approval for any production testing per organizational policy.

Never rely solely on an environment variable name. Verify the actual URL, credential scope, and network boundary.

### 9.3. Mock or Real Integration?

| Option | Advantages | Limitations |
|---|---|---|
| Mock/stub | Fast, stable, controllable responses. | Does not prove real integration works. |
| Provider sandbox | Verifies contracts/integration in a test environment. | Not completely identical to production. |
| Real dependency in test env | Evidence closer to reality. | Resource intensive, variable, requires data controls. |

Choose by objective. Unit/component tests rarely need real payment providers; integration/acceptance tests may need sandboxes to verify contracts and callbacks.

## 10. Isolating Accounts, Roles, and Sessions

Shared accounts are a top cause of unstable tests and state leakage.

### 10.1. Problems with Shared Accounts

- One test changes the password or account status, breaking login for other tests.
- One test elevates the role to ADMIN, causing another test to run over-privileged.
- Shared sessions/cookies cause identity mix-ups.
- MFA or rate limits trigger from simultaneous logins.
- One test switches the active tenant/organization.
- Tokens get revoked or expire mid-run.
- Audit logs cannot distinguish which test performed an action.

### 10.2. Creating Identities by Role and Execution

You can prepare:
- `CUSTOMER-RUN042`: customer for the test run.
- `BOXOFFICE-RUN042`: box-office staff.
- `SUPPORT-RUN042`: support staff.
- `FINANCE-RUN042`: finance user.
- `ADMIN-SETUP`: controlled setup account, not used for regular permission tests.

Creating a new account per test is unnecessary if the system has a safe account pool and reset mechanism. However, parallel tests need independent identities or sessions whenever state can change.

### 10.3. Separating Test Roles from Setup Permissions

A high-privilege setup account can create fixtures, yet a test verifying CUSTOMER permissions must execute as a CUSTOMER account. Running as ADMIN lets authorization tests falsely pass due to excessive privileges.

Principles:
- Setup accounts are used solely to provision fixtures with the minimum permissions required.
- Test actors use the actual role of the scenario.
- Never reuse tokens across roles.
- Verify permissions before testing.
- Log user/role/tenant aliases in execution metadata, never credentials.

### 10.4. Sessions, Cookies, and Tokens

- Create separate sessions per browser context or execution.
- Never share cookie jars across tests.
- Scope tokens minimally with appropriate lifetimes.
- Never log tokens or secrets.
- Revoke or expire tokens after tests per policy.
- Test logout/session invalidation if in the test basis.
- Handle MFA/test identities via approved mechanisms without bypassing real security controls.

## 11. Isolating Tenants and Data Ownership

In multi-tenant applications, separate accounts alone are insufficient if multiple accounts access the same tenant or data is partitioned by organization.

### 11.1. Boundaries to Verify

- Tenant/organization.
- Project/workspace.
- Owner of orders/files/resources.
- Roles and permissions.
- Explicitly granted shared resources.
- Global data or shared catalogs.

For example, H1 belongs to tenant T1 and H2 belongs to tenant T2. Tests must verify H2 cannot view H1's orders even when knowing the order ID. Setup must create data in both tenants and keep permissions separate.

### 11.2. Do Not Let Tenant Setup Skew Results

If a setup account can access every tenant, using it to check tenant isolation is invalid. Use an actor belonging to the target tenant and verify data through a separate administrative channel with proper read access.

## 12. Isolation in Parallel Testing

Parallel execution accelerates feedback yet raises resource contention risks.

### 12.1. Elements That Must Be Separate

- File/artifact root.
- Database namespace or ID prefix.
- Test accounts/sessions.
- Queues/correlation IDs.
- Ports/processes/containers.
- External references and fixtures.
- Log/output destinations.

### 12.2. Resources That Can Be Shared

Shareable when explicitly designed:
- Immutable base images/containers.
- Read-only catalogs or seeds.
- Stateless mock servers.
- Versioned schema/contract artifacts.
- Dependency sandboxes with adequate quotas and isolation.

Shared resources need concurrency, rate-limit, and cleanup policies; never assume read-only without checking for hidden caches, counters, or audit side effects.

### 12.3. Recognizing Test Interference

Signs:
- Tests pass standalone but fail in the suite.
- Outcomes depend on execution order.
- Failures appear only when running in parallel.
- Logs contain IDs from other executions.
- Records or files are modified by an actor outside the run.
- Ports/processes are unexpectedly reused.

When encountered, rerun under controlled conditions:
1. Record execution ID, timestamp, and order.
2. Compare data/namespaces.
3. Check ownership of files, ports, processes, accounts, and queues.
4. Run standalone for comparison.
5. If failures occur only in parallel, check for races and shared resources.
6. Classify as product defect, test defect, or environment interference based on evidence.

Do not automatically mark flaky and ignore. A concurrency failure may be a real product defect.

## 13. Repeatable Setup and Teardown

A test environment should be modeled as a lifecycle, not an unmemorable manual checklist.

~~~mermaid
flowchart TD
    A["Allocate execution ID"] --> B["Create isolated namespace"]
    B --> C["Prepare files, data, accounts, ports"]
    C --> D["Verify setup and readiness"]
    D --> E["Execute tests and capture evidence"]
    E --> F{"Keep evidence/resource?"}
    F -->|No| G["Cleanup owned resources"]
    F -->|Yes| H["Mark retention owner and expiry"]
    G --> I["Verify cleanup"]
    H --> I
    I --> J["Close execution"]
~~~

### 13.1. Setup Needs Confirmed Outcomes

Do not simply invoke a setup script and assume success. Verify:
- All fixtures were created.
- Relationships and states are accurate.
- Accounts hold expected roles/tenants.
- File root is readable/writable.
- Ports/services point to the right endpoints.
- Dependencies are ready.
- No duplicate resources remain from prior runs.

### 13.2. Teardown Must Run Even on Failure

Teardown must handle:
- Test pass.
- Test fail.
- Test timeout.
- Process crash.
- Canceled pipeline.
- User-aborted run.

Use finally/cleanup hooks or an independent reaper job. If cleanup fails, log a warning and leave owner/TTL metadata for handling; never wipe broadly just to “clean everything.”

### 13.3. TTL and Garbage Collection

For run-created resources, attach:
- owner/execution ID.
- createdAt.
- expiresAt/TTL.
- resource type.
- retention policy.
- cleanup status.

A garbage collector reclaims only expired resources inside managed namespaces; enforce allowlists and logging. Never delete based solely on similar names.

## 14. Comprehensive Example: Isolating a Booking Test

### 14.1. Objective

Verify two independent executions can run the seat-hold flow without contending for files, data, ports, or accounts.

### 14.2. Resources Allocated per Execution

| Resource | RUN-042 | RUN-043 |
|---|---|---|
| File root | artifacts/run-042 | artifacts/run-043 |
| Tenant | tenant-test-042 | tenant-test-043 |
| Customer | H1-042 | H1-043 |
| Show/seat | S-042/A12 | S-043/A12 |
| Order namespace | O-042-* | O-043-* |
| API host port | Dynamically allocated | Dynamically allocated |
| Browser session | Context-042 | Context-043 |
| Payment reference | PAY-042-001 | PAY-043-001 |
| Correlation ID | corr-042 | corr-043 |

Both runs may share one application image or a read-only dependency, while stateful resources must be separated.

### 14.3. Sequence

1. Allocate execution ID and namespace.
2. Create dedicated file root.
3. Create tenant, account, show, seat, and fixtures.
4. Start service with dedicated port mapping.
5. Verify health/readiness and endpoint.
6. Open dedicated browser context and log in with the run's account.
7. Execute seat hold and log request/correlation IDs.
8. Verify orders/holds stay strictly inside the run's namespace.
9. Collect logs, screenshots, and reports into the dedicated file root.
10. Clean up run-owned resources and verify no temporary holds/orders remain.

### 14.4. Results to Observe

- RUN-042 does not read/write RUN-043's data.
- Files from the two runs never overwrite each other.
- Requests reach the right service/port.
- Sessions do not share cookies or tokens.
- One run's cleanup never affects the other run.
- If one run fails, the other can still complete.

If both runs target the exact same global seat in the same show, tenant namespacing alone may fail because inventory is shared. Design distinct test data or intentionally test contention via a dedicated concurrency scenario.

## 15. Isolation Must Not Undermine Integration Testing Objectives

A common mistake is mocking every dependency just to keep tests stable. That can stop tests from verifying real interactions.

Distinguish:
- **Isolation boundary:** resources fenced off to stop unintended interference.
- **Integration boundary:** boundaries that must be exercised to prove two components cooperate properly.

Examples:
- Unit tests for booking policy can mock database and payment.
- Integration tests for booking repository need a real test database or equivalent engine.
- Contract tests for payment callbacks must verify schema/semantics.
- End-to-end tests need a payment sandbox or suitably representative dependencies.

Isolation means controlling conditions and ownership, not severing all dependencies.

### 15.1. Selecting Isolation Depth by Test Type

| Test Type | Typically Suitable Isolation |
|---|---|
| Unit | Mock/stub dependencies; no real files/network unless required by objective. |
| Component | Dedicated test database/queue or isolated fixtures. |
| Integration | Real dependencies in a dedicated test environment; namespaced data/ports/accounts. |
| System | Representative integrated environment; controlled endpoints and data. |
| Acceptance/UAT | Accounts and data per role, tenant, and workflow; no real data outside policy. |
| Performance | Controlled dataset, load generator, endpoints, and quotas; avoid contention with other tests. |

## 16. Safety in Environment Isolation

Test environments can still contain sensitive data, secrets, and connections to live systems. Build safety boundaries into the design from the start.

### 16.1. Secrets and Credentials

- Retrieve secrets from a secret manager or approved mechanism.
- Never commit secrets to repositories or fixtures.
- Never print tokens/passwords to logs.
- Use per-environment credentials with least privilege.
- Revoke credentials once no longer needed.
- Never share production credentials with tests.

### 16.2. Network Boundaries

- Allow only necessary endpoints.
- Restrict outbound traffic where appropriate.
- Never send real emails/SMS from default tests.
- Use controlled test sinks/mocks or test recipients.
- Verify endpoints and credentials before side-effecting operations.
- Monitor sandbox quotas and rate limits.

### 16.3. Data and Artifacts

- Never include real personal data in artifacts unless authorized.
- Mask tokens, emails, phone numbers, and payment details.
- Restrict read access to logs/screenshots.
- Apply retention and secure deletion per policy.
- Retain investigative evidence with clear owner and expiry.

Isolation is not a substitute for security or privacy policies. It is a technical control layer enforcing those policies.

## 17. Diagnosing Environment Errors and Test Interference

When a test fails, determine whether the failure belongs to the product, test, or environment.

| Symptom | Possibilities to Investigate | Evidence |
|---|---|---|
| Address/port already in use | Another process holds the port | Port mapping, PID/container owner |
| File not found | Setup failed to create file or wrong path | Execution root, setup logs, file manifest |
| Unexpected record exists | Stale data or written by another run | Namespace, createdAt, owner/run ID |
| Login state changed | Shared account/session | User ID, role, session ID, audit logs |
| Test fails only in parallel | Shared resource / race condition | Execution timeline, correlation ID, resource map |
| Service health timeout | Dependency or readiness unmet | Health logs, dependency status, startup output |
| Results differ between environments | Mismatched config/data/version | Build, config, feature flags, environment metadata |

### 17.1. Triage Process

1. Preserve execution metadata and evidence.
2. Check build, config, endpoints, and dependencies.
3. Verify ownership of files, data, processes, ports, and accounts.
4. Compare standalone runs vs. parallel runs.
5. Inspect setup/cleanup and leftover resources.
6. Reproduce in a fresh namespace if possible.
7. Draw a clear conclusion: product defect, test defect, environment issue, or insufficient evidence.

Never change multiple factors at once while reproducing, as it obscures the root cause.

## 18. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Sharing one artifact folder | Files overwritten or misread. | Dedicated root per execution. |
| Sharing stateful data records | Tests interfere with each other. | Dedicated namespaces/fixtures/tenants. |
| Broad data deletion for cleanup | Can wipe another run's data. | Clean up by ownership and allowlist. |
| Using one fixed port for all runs | Collisions or requests hitting the wrong service. | Dynamic ports and process ownership. |
| Checking port availability then binding later | Race between check and bind. | Let the OS/framework assign the port at bind time. |
| Sharing an admin account | Permission tests falsely pass; confusing audits. | Role-specific test actors; separate setup account. |
| Sharing cookies/tokens | Mixed sessions and identities. | Dedicated browser contexts and tokens. |
| Assuming DB rollback undoes everything | Emails/messages/payments still exist. | Sandboxes/mocks, compensation, and evidence. |
| Mocking every dependency | Misses integration defects. | Choose boundaries by test objective. |
| Cleanup running only on pass | Orphaned resources after failures/timeouts. | Teardown on all exit paths plus TTL. |
| Checking only environment name | Risk of calling production endpoints accidentally. | Verify URLs, credentials, and network policies. |
| Dismissing parallel failures as flaky | Misses real races/defects. | Investigate resource ownership and concurrency. |

## 19. Practice Exercise

### Scenario

A pipeline runs 20 booking tests in parallel. Observed failures include:
- Several tests report seats already held even though fixtures specify AVAILABLE.
- Screenshots from one test appear inside another test's report.
- A service occasionally fails to boot due to port already in use.
- A test verifying a customer lacks permission to view orders passes incorrectly when run with a shared admin account.
- After pipeline cancellation, numerous holds and temp files remain.

**Requirements:**
1. Classify each failure by the conflicted resource.
2. Propose namespaces/ownership for files, data, ports, and accounts.
3. Design setup/verify/teardown for an execution.
4. Select appropriate isolation for the database and payment dependency.
5. List evidence to distinguish product defects from environment interference.
6. Propose how to reclaim resources when a pipeline is canceled.

### Suggested Solution

| Failure | Resource / Issue | Mitigation |
|---|---|---|
| Seats already held | Shared seat state/data or unreset fixtures | Data namespace or dedicated seats; verify state pre-test; separate contention test. |
| Mixed-up screenshots | Shared file root/name | Dedicated folder per execution and filenames containing run ID. |
| Port already in use | Fixed port / lingering process | Dynamically assigned ports, process/container labels, and readiness checks. |
| False pass on permissions | Shared account/role | Dedicated CUSTOMER account; separate setup admin from test actor; separate sessions. |
| Leftover holds/files | Teardown skipped on cancel | Cleanup hooks, TTL, owner metadata, and bounded garbage collector. |

An execution should receive a unique ID, provision resources, verify setup, run tests, collect evidence, clean up, and verify cleanup. The payment sandbox should use unique references; mock only when real integration verification is outside the test objective.

To distinguish defects, rerun in a fresh fixture/namespace, verify build and endpoints, compare standalone vs. parallel executions, and inspect logs carrying correlation IDs. If failures occur solely from two tests colliding on the same shared resource, it is an isolation/test-setup issue; if two independent requests still violate product invariants, it may be a concurrency defect to log.

## 20. Sample Isolation Record and Checklist

### 20.1. Sample Record

~~~yaml
executionId: RUN-042
environment: booking-test
owner: pipeline-booking
resources:
  fileRoot: artifacts/run-042
  dataNamespace: tenant-test-042
  accountAliases:
    - CUSTOMER-RUN042
    - SUPPORT-RUN042
  service:
    containerLabel: run-042-booking
    hostPort: dynamic
    endpointSource: allocated-service-url
  dependencies:
    payment: sandbox
    email: test-sink
lifecycle:
  setupVerified: true
  cleanupPolicy: owned-resources-only
  retentionUntil: configured-policy
evidence:
  logRoot: artifacts/run-042/logs
  correlationPrefix: corr-042
~~~

This is an illustrative example, not a mandatory schema. Never store passwords, tokens, or secrets directly inside the record.

### 20.2. Checklist

**Ownership and Namespace**
- [ ] Every execution has an ID and owner?
- [ ] Files, data, caches, queues, and artifacts have proper namespaces?
- [ ] Accounts, sessions, and tokens are separated by role/purpose?
- [ ] Processes/containers and port mappings have identifiable owners?

**Setup and Execution**
- [ ] Fixtures created and verified before running?
- [ ] Endpoints, build, config, and dependencies recorded?
- [ ] Readiness verified instead of merely checking open ports?
- [ ] Parallel tests share no unintended stateful resources?
- [ ] External side effects use suitable sandboxes/mocks/sinks?

**Cleanup and Safety**
- [ ] Teardown runs on failure, timeout, and cancellation?
- [ ] Cleanup touches only run-owned resources?
- [ ] TTL/retention and owners set for any remaining resources?
- [ ] Secrets and sensitive data absent from logs/artifacts?
- [ ] Evidence verifies cleanup completed?

**Reproducibility and Conclusions**
- [ ] Execution metadata and correlation IDs saved?
- [ ] Can run standalone for comparison?
- [ ] Product/test/environment failures classified from evidence?
- [ ] Isolation depth preserves required integration boundaries?

## 21. Key Takeaways

Isolation lets tests verify the product under controlled conditions without cross-interference. Define ownership and namespaces for **files, data, ports/processes, accounts/sessions, and dependencies**. Setup must establish the right state; tests must verify that state; teardown must reclaim only execution-owned resources and still run on failure or pipeline cancellation.

Isolation does not mean mocking everything or dedicating a server per test. Choose boundaries per objective: mocks for out-of-scope dependencies, sandboxes for external integration, dedicated databases/tenants/fixtures for stateful data, dynamic ports for parallel services, and role-matched actors for permission checks. Keep builds, configs, execution IDs, correlation IDs, and evidence to explain outcomes.

Before running a suite, ask: **“Which resources does this test own, which are shared, what prevents it from affecting other runs or production, and who reclaims everything if the test ends abnormally?”**
