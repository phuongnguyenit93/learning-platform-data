# Testing the Full Journey from Request to Ready Resource

## Learning Objectives

After this lesson, you can:

1. Describe an **end-to-end (E2E) provisioning journey** in an Internal Developer Platform (IDP), from when a developer submits a self-service request until the resource is truly ready and usable by a workload.
2. Distinguish E2E testing from unit, component, contract, integration, and synthetic monitoring; define the boundaries and required evidence at each layer.
3. Model workflows with state machines, operation IDs, correlation IDs, dependency graphs, timeouts, idempotency, and compensation.
4. Design test scenarios for happy paths, validation failures, policy denials, approvals, quotas/capacity, provider outages, partial provisioning, retries, cancellations, and cleanup.
5. Verify multi-layer readiness: control plane, resource state, networking, identity, data plane, application binding, and ability to execute real operations.
6. Test security and isolation across the journey, including identity propagation, authorization, tenant boundaries, secret delivery, auditing, and least privilege.
7. Build a test harness that creates isolated data and resources, tracks asynchronous operations, collects evidence, and cleans up resources even when runners are interrupted.
8. Integrate E2E tests into CI/CD, preview environments, scheduled verification, and release gates while controlling execution time, quotas, and costs.
9. Diagnose failures using operation traces, state transitions, provider requests, resource inventories, and event timelines.
10. Measure golden path quality via journey success rate, time-to-ready, readiness correctness, recovery, cleanup, and developer task completion.

## 1. Context: The Request Succeeds, Yet the Developer Still Cannot Use the Resource

A developer opens the IDP portal, chooses a backend service template, and requests a workspace with PostgreSQL, object storage, and a secret binding. The portal returns "Request accepted." Minutes later, the database appears in the cloud console, but the application cannot connect. Object storage was created without a policy; the secret was stored, yet the workload identity cannot read it; the catalog displays the service as `READY` even though deployment is still waiting on a network rule.

Other scenarios:
- The API accepts the request and returns HTTP `202`, yet no worker processes the operation because an event was lost.
- Policy validation passes in the portal, but the self-service API does not re-check it, resulting in a resource created outside allowed regions.
- Quota is checked before provisioning, yet concurrent requests consume the last remaining quota simultaneously.
- The database is created, network binding fails, and a retry creates a second database.
- The provider reports the operation complete, yet DNS or TLS is not ready.
- The resource is `READY`, yet the secret binding has not been synced to the workload.
- The workload uses another tenant's credentials due to a mis-scoped binding.
- Approval is granted, yet the request is modified afterward; the platform provisions the new payload anyway.
- A resource exceeds its TTL, yet the controller fails to reclaim it; charges continue accruing.
- A developer cancels a request while the cloud provider is creating a resource; the resource finishes provisioning with no tracked owner.
- The portal displays only "Provisioning failed" with no operation ID, failed step, or remediation steps.
- E2E tests pass only because they assert a `202` response and a database record, without verifying the app can connect to the resource.

These failures occur across **the full journey and coordination between multiple components**. An API may satisfy its contract, an adapter may pass integration tests, and a provider may create resources successfully, yet the journey still fails if state, identity, networking, bindings, or cleanup are out of sync.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is built as an internal product helping developers self-create services, provision resources, and deploy via standardized paths. The service catalog, templates, self-service APIs, policy engine, workflow orchestrator, provider adapters, and runtime platform must coordinate to bring a request to a usable state. E2E testing verifies that the golden path genuinely delivers on its promise.

> **Principle:** "Resource created" is a technical milestone. "Developer can use the resource safely" is the outcome of the journey.

## 2. Where Does E2E Testing Fit in a Testing Strategy?

E2E testing verifies a workflow crossing key system boundaries with data, identities, and dependencies realistic enough to prove the desired outcome.

| Test Layer | Scope | Primary Evidence |
|---|---|---|
| Unit | Small functions/domain logic | Inputs/outputs and invariants |
| Component | One service or module | Component behavior with isolated dependencies |
| Contract | Consumer/provider boundary | Promised requests, responses, schemas, and behaviors |
| Integration | Two or more components | Real connectivity and interactions |
| **End-to-end** | Full journey from actor to outcome | Developer achieves outcome via real workflow |
| Synthetic monitoring | Periodic journeys against live environments | Ongoing usability over time |

### 2.1. E2E Does Not Replace Lower-Layer Tests

An E2E failure can originate in the portal, API, queue, policy, provider, DNS, secret broker, or test harness. With E2E alone, root causes are hard to isolate. Unit/contract/integration tests localize issues quickly; E2E proves the layers coordinate properly.

### 2.2. Not Every Step Requires Production Dependencies

E2E tests can run in sandbox/preview environments with real providers at critical boundaries while stubbing auxiliary systems that are not under test. Be explicit about:
- Which components are real?
- Which components are simulated?
- Which behaviors are verified?
- Which behaviors remain unverified?
- Is the test evidence sufficient to declare the journey passing?

For example, if the goal is verifying database provisioning and connectivity, do not mock the database provider. However, notification emails can route to a test sink rather than a real email delivery system.

### 2.3. Choose E2E Test Counts Deliberately

E2E tests tend to be slow, environment-sensitive, and quota-intensive. Focus on critical golden paths, authorization boundaries, resource lifecycles, and high-consequence failure modes. Test detailed input variations at unit/contract layers; do not replicate thousands of E2E cases for every field.

## 3. Define Journeys and Outcomes Before Writing Tests

### 3.1. Write Outcomes from the Developer's Perspective

Example outcome:

"A developer on the Commerce team creates a workspace from the service catalog, selects the `node-medium` profile and a PostgreSQL database, receives properly scoped endpoint/secret bindings, runs a health check and a successful database query, sees service/resource ownership in the catalog, and can subsequently reclaim the workspace and resources upon TTL expiration."

A concrete outcome establishes the start point, end point, and success evidence.

### 3.2. Journey Map

| Stage | Actor/System | Action | Evidence |
|---|---|---|---|
| Discover | Developer/Portal | Select component/template/profile | Metadata and options display accurately |
| Request | Developer/Portal | Submit self-service request | Request accepted, operation ID |
| Validate | API/Policy | Check schema, identity, owner, region, quota | Decision and violations |
| Approve | Approval workflow | Request approval if required by policy | Approval tied to request revision |
| Orchestrate | Workflow engine | Build dependency graph and execute steps | Operation state/event timeline |
| Provision | Provider adapters | Create compute, DB, storage, networking | Provider resource IDs |
| Configure | Platform controllers | Set up identity, policies, secret bindings | Binding references and permissions |
| Verify | Readiness checks | Check control/data planes | Readiness evidence |
| Register | Catalog | Update component/resource metadata | Owner, links, lifecycle |
| Consume | Workload/Developer | Connect and use resource | Smoke operation succeeds |
| Teardown | Developer/TTL controller | Reclaim resources and bindings | Cleanup/reconciliation evidence |

### 3.3. Define Journey Boundaries

You do not need to include every system from the start. Pick a valuable journey and its relevant boundaries. If the journey includes a deployment pipeline, put deployment in scope; if it only provisions a workspace and database, leave out production releases.

Explicitly specify:
- Actor and principal.
- Request entry point.
- Required inputs.
- Expected state transitions.
- External dependencies.
- Approval conditions.
- Resource dependencies.
- Readiness criteria.
- Terminal outcomes.
- Teardown expectations.
- Timeouts/SLOs.
- Data classification and security boundaries.

## 4. Modeling Workflows with State Machines

An asynchronous journey needs a clear state model. With only a `success` boolean, the platform cannot distinguish pending, partially failed, or ready states.

### 4.1. Suggested Operation States

| State | Meaning | Terminal? |
|---|---|---|
| `REQUESTED` | Request recorded | No |
| `VALIDATING` | Checking inputs, identity, and policy | No |
| `AWAITING_APPROVAL` | Waiting on approver | No |
| `REJECTED` | Rejected by policy/approver | Yes |
| `QUEUED` | Queued for execution | No |
| `PROVISIONING` | Creating resources | No |
| `CONFIGURING` | Attaching network, identity, secrets, policies | No |
| `VERIFYING` | Verifying readiness | No |
| `READY` | Outcome meets usability criteria | Yes for operation |
| `FAILED` | Journey failed | Yes, may require cleanup |
| `CANCELLING` | Cancelling and reclaiming created parts | No |
| `CANCELLED` | Cancellation completed per contract | Yes |
| `EXPIRED` | Lease/TTL ended | Yes |
| `CLEANUP_REQUIRED` | Journey ended with remaining resources needing attention | No/operational |
| `CLEANED` | Journey resources verified reclaimed | Yes |

Organizations may pick different names, but must separate operation state from individual resource states. An operation being `READY` does not mean every resource shares an identical provider state; it means all outcome conditions are met.

### 4.2. State Transitions Must Be Tested

Examples:
- `REQUESTED` → `VALIDATING` → `QUEUED`.
- `VALIDATING` → `REJECTED` on policy denial.
- `VALIDATING` → `AWAITING_APPROVAL` → `QUEUED`.
- `PROVISIONING` → `CONFIGURING` → `VERIFYING` → `READY`.
- `PROVISIONING`/`CONFIGURING` → `FAILED` → `CLEANUP_REQUIRED` → `CLEANED`.
- `READY` → `CANCELLING` → `CANCELLED`/`CLEANED`.
- `READY` → `EXPIRED` → `CLEANUP_REQUIRED` → `CLEANED`.

Disallow arbitrary backward transitions such as `READY` → `PROVISIONING` without a new update/resize operation. Update operations should have their own ID and lifecycle.

### 4.3. State Machine Tests

Test every valid and invalid transition; duplicate events; out-of-order events; process restarts; timeouts; retries; cancellation races; terminal states; state persistence; and concurrent updates. When receiving repeated events, the state machine must be idempotent.

### 4.4. Operation State vs. Resource State

A journey may provision three resources:
- Workspace compute: `READY`.
- Database: `READY`.
- Secret binding: `FAILED`.

The operation must be `FAILED` or `DEGRADED`/`CLEANUP_REQUIRED` per contract, never `READY`. Display resource-level statuses so developers know which step failed to complete.

## 5. Orchestration Architecture and Dependency Graphs

### 5.1. A Journey Usually Has Multiple Steps

Example workspace + database:
1. Validate request.
2. Reserve quota.
3. Create network namespace/subnet.
4. Create database.
5. Create workspace compute.
6. Configure identity binding.
7. Create secret reference.
8. Attach network policy.
9. Run readiness checks.
10. Register resource/component in catalog.
11. Mark operation `READY`.

Some steps can run in parallel. Dependent steps must wait for predecessors.

### 5.2. Dependency Graph

~~~mermaid
flowchart TD
    Request["Self-service request"] --> Validate["Validate identity / policy / quota"]
    Validate --> Reserve["Reserve quota"]
    Reserve --> Network["Create network access"]
    Reserve --> DB["Provision database"]
    Reserve --> Compute["Provision workspace"]
    Network --> Bind["Configure workload identity and secret binding"]
    DB --> Bind
    Compute --> Bind
    Bind --> Verify["Verify DNS / TLS / auth / data plane"]
    Verify --> Catalog["Register catalog state"]
    Catalog --> Ready["Mark operation READY"]
~~~

This diagram is an example graph; actual ordering must reflect provider and platform dependencies. Never mark `READY` before critical predecessors finish.

### 5.3. Orchestrators and Sagas

Long-running workflows can use a durable orchestrator or saga:
- Persist intent and operation state.
- Call idempotent steps.
- Record results/resource IDs.
- Retry transient failures.
- Execute compensating actions if the workflow cannot proceed.
- Emit state transition events.
- Resume after restarts.

Compensation is not always a clean rollback. If a database already holds data or a resource has retention policies, retaining the resource and handing off to an operator may be safer than blind deletion.

### 5.4. Testing Dependency Order

Verify that:
- Validation completes before side effects.
- Approval completes before resource provisioning when required.
- Network/identity dependencies exist prior to workload binding.
- Secrets are created/authorized before workloads read them.
- Readiness checks run only once resources have endpoints.
- The catalog displays `READY` only after verification.
- Cleanup deletes in proper dependency order.

## 6. Designing an E2E Test Harness

### 6.1. The Harness Must Create an Independent Journey

Each run needs:
- A unique `journeyRunId`.
- Synthetic test actor/principal and team.
- Project/component fixture.
- Request payload and request hash.
- Template/profile version.
- Provider account/region.
- Resource ownership tags.
- Operation ID and correlation ID.
- Time budget/deadline.
- TTL and cleanup policy.
- Evidence/report destination.

Never use fixed IDs or shared mutable fixtures that cause parallel tests to collide.

### 6.2. Harness Flow

~~~mermaid
flowchart TD
    Setup["Create isolated test actor and fixture"] --> Request["Submit request through Portal/API"]
    Request --> Trace["Capture operation and correlation IDs"]
    Trace --> Poll["Poll operation state / consume events"]
    Poll --> Inspect["Inspect resource inventory and policy"]
    Inspect --> Ready["Verify control plane and data plane"]
    Ready --> Use["Execute real developer task"]
    Use --> Teardown["Delete binding and resources"]
    Teardown --> Reconcile["Verify cleanup and TTL"]
    Reconcile --> Report["Publish evidence and release test lease"]
~~~

### 6.3. Test Actors and Data

Use synthetic principals scoped to the scenario. Test data should include:
- A dedicated test team/project.
- Component catalog fixtures.
- Repository fixtures if needed.
- Deterministic seeded inputs.
- Non-sensitive data classification.
- Short-lived test credentials.
- Owner tags for cleanup.

Never use personal developer accounts or production data. Test principals must be provisioned and revoked automatically.

### 6.4. Invoke Real Entry Points

If the journey tests the portal, start through the UI/API workflow developers actually use. If the UI is purely presentation and the API is the primary contract, API-level E2E tests offer better stability; however, maintain a set of browser journeys covering UI, sessions, form validation, and status presentation.

Never call a provider adapter directly and claim you tested the self-service journey; doing so skips the API, policy, orchestration, and portal.

## 7. Submitting Requests and Validating Policies

### 7.1. Request Contract

A request should include:
- Component/service reference.
- Template/profile version.
- Owner/team context.
- Repository/ref if needed.
- Resource options.
- Region/environment.
- Data classification.
- TTL/expiry.
- Idempotency key.
- Correlation/request ID.

The server must determine the principal from the identity provider, check permissions, and resolve ownership from the catalog. Never trust client-supplied `owner`/team or classification unless authorized.

### 7.2. Positive Tests

- Developer is authorized to create resources in the team.
- Template/profile is active.
- Region is permitted.
- Quota is available.
- Required approvals exist or are unnecessary.
- New idempotency key is valid.
- Request is accepted and returns an operation ID.

### 7.3. Negative Tests

- Unauthenticated/expired identity.
- Developer belongs to a different team.
- Component does not exist or is private.
- Template/profile is deprecated.
- Region is forbidden.
- Data classification is incompatible.
- Insufficient quota.
- Missing/invalid fields.
- Duplicate idempotency key with a different payload.
- Caller attempts to specify an unauthorized owner/role.

Assert the request is rejected before any side effects occur. Do not check only HTTP `403`/`400`; inspect provider inventory for zero new resources and verify audit records reflect the decision.

### 7.4. Approval Flows

If a request requires approval:
- Operation enters `AWAITING_APPROVAL`.
- Approver must have the right role/scope.
- Approval binds to request revision/hash.
- Expired or revoked approvals must not proceed.
- Payload changes after approval invalidate the approval and require re-review.
- Rejections include reason codes.
- Duplicate approvals do not run provisioning twice.
- Audit logs record actor, approver, timestamp, and decision.

## 8. Quota Reservation and Concurrency

Quota can change between validation and provisioning. A read-only "quota sufficient" check does not prevent races.

### 8.1. Reservation Flow

1. Validate the request and estimated resource cost.
2. Atomically reserve quota/budget.
3. Attach the reservation ID to the operation.
4. Provision resources.
5. Commit the reservation upon reaching the policy-defined state.
6. Release the reservation if the request is rejected, cancelled, or fails.
7. Reconcile the reservation if a worker crashes.

### 8.2. Concurrency Tests

- Two requests competing for the last quota unit.
- Retrying with the same idempotency key.
- Two requests with different keys but identical resource names.
- Request cancelled right as the reservation commits.
- Provisioning fails after creating a subset of resources.
- Reservation TTL expires when a worker dies.

Only one request may claim quota when capacity is insufficient. Never oversubscribe due to races. Tests must verify reservations do not leak.

### 8.3. Quota vs. Capacity

Quota is the right to consume; capacity is physical availability at the provider/region. A request with quota when a region lacks capacity may be queued or fail per contract. The portal should surface distinct causes so developers can choose an appropriate profile or region.

## 9. Multi-Resource Provisioning and Partial Failures

### 9.1. Resource Graph

A workflow can create compute, databases, storage, networking, DNS, identities, and secret bindings. Each resource has a provider ID, state, owner, dependencies, and cleanup behavior.

Tests must verify:
- Resource IDs are persisted after each step.
- Tags/labels include `journeyRunId` and component owner.
- Dependency graph ordering is preserved.
- Step retries do not create duplicates.
- Failed steps include error categories and provider request IDs.
- Compensation affects only resources belonging to the operation.
- Retained resources retain cleanup obligations and owners.

### 9.2. Partial Failure Scenarios

| Failure Point | Possible Outcome | What to Test |
|---|---|---|
| Network create fails | No dependencies created yet | Do not create compute/database if unable to proceed |
| DB create fails | Network already created | Clean up network or retain per policy |
| Compute create fails | DB already created | Compensation or resource handoff |
| Identity binding fails | Resource exists but unusable | Do not mark `READY`; retry/cleanup |
| Secret delivery fails | Workload lacks credentials | Do not log secrets; keep `FAILED`/`DEGRADED` |
| Readiness fails | Provider resource exists but unusable | Bounded poll/retry; remediation |
| Catalog update fails | Resource usable but catalog stale | Reconcile catalog; do not re-provision |
| Cleanup fails | Resource still exists | `CLEANUP_REQUIRED` and alert |

### 9.3. Compensation and Data Retention

You should not always delete resources when a step fails:
- Databases may hold data worth preserving.
- Snapshots/backups carry retention policies.
- Provider deletes may be asynchronous.
- Another operation may reference the resource.
- Policy may require manual approval to delete.

E2E tests must verify the exact compensation contract, including when to retain resources, who owns them, and how cleanup resumes.

## 10. Testing Asynchronous Operations and Event Delivery

### 10.1. Polling and Event Notifications

Operations may be tracked via polling APIs, event streams, webhooks, or push notifications. Tests should verify:
- Operation IDs are stable.
- State transitions persist.
- Events carry sequences/versions or timestamps sufficient for ordering.
- Duplicate/out-of-order events do not corrupt state.
- Polling APIs and event streams do not contradict each other.
- Retries/backoffs stay within deadlines.
- Clients can resume after reloads/session restarts.

### 10.2. Event Delivery Tests

- `READY` event arrives before `PROVISIONING` due to delivery reordering.
- Duplicate events.
- Delayed events.
- Consumer restarts.
- New event schema versions.
- Events missing correlation IDs.
- Events for already-cancelled operations.
- Events arriving after TTL cleanup begins.

State machines must ignore or reconcile stale events using operation/resource revisions. Never let a late `READY` event resurrect a cancelled resource.

### 10.3. Timeout Semantics

Separate:
- Request acceptance timeout.
- Approval timeout.
- Queue wait timeout.
- Provider create timeout.
- Readiness timeout.
- Overall journey deadline.
- Cleanup timeout.

A timeout does not automatically mean provider side effects failed to happen. After a timeout, reconcile operation/resource state before retrying or compensating.

## 11. Readiness: From Control Plane to Data Plane

### 11.1. Multi-Layer Readiness

| Layer | Check | Evidence |
|---|---|---|
| Control plane | Operation/resource state | API/provider describe |
| Configuration | Profile, labels, policy, schema | Config inspection |
| Network | DNS, routes, ports, security policies | Connection test |
| TLS | Certificate chain and hostname | TLS handshake |
| Identity | Workload principal and token | Authenticated identity |
| Authorization | Principal holds needed permissions | Allowed/denied operation |
| Secret binding | Secret reference mounted/fetched in right scope | Binding status, secret metadata |
| Data plane | Can query/read/write per permissions | Smoke operation |
| Application | Workload runs with new bindings | Health/readiness + app task |
| Catalog | Owner, links, lifecycle accurately reflected | Catalog readback |

### 11.2. READY Is a Predicate, Not Merely a Provider State

A resource is considered usable when:
- Provider state reaches target.
- Configuration and policies are right.
- Endpoints are reachable from the proper network.
- Identity authenticates.
- Authorization suffices for the workload.
- Secret bindings are ready.
- Smoke operations succeed.
- Ownership/catalog metadata is updated if part of journey criteria.

Not every resource requires every check. Define predicates per resource profile and outcome.

### 11.3. Readiness Checks Must Be Bounded

Use polling with deadlines, backoff, and jitter. Avoid long fixed sleeps that slow tests and mask real latency. Log check attempts, latencies, failure categories, and redacted endpoint references.

### 11.4. Do Not Substitute Liveness for Readiness

Liveness shows a process is alive; readiness shows it can serve traffic or perform work. A service returning `200` on health while its database binding fails should not be marked journey `READY`.

## 12. Verifying Workloads Actually Use the Resources

An E2E journey needs an action representative of developer intent:
- Workspace runs a build command.
- Service queries the database.
- Workload writes/reads a test object in a bucket.
- Service resolves DNS and calls a dependency over a private network.
- Workload fetches a secret using its assigned identity.
- CI job pulls an artifact or creates a preview deployment.
- Application publishes a message and a consumer processes it.

### 12.1. Meaningful Smoke Tests

Smoke tests should:
- Create synthetic data tagged with a unique run ID.
- Perform a small read/write operation.
- Verify results and authorization.
- Clean up the data.
- Avoid heavy workloads.
- Never touch production data.

Example database smoke test:
1. Connect using workload identity/credential binding.
2. Verify correct database/schema.
3. Insert a test record.
4. Read the record back.
5. Delete the record.
6. Close the connection.

Checking only that a TCP port is open does not prove the app can use the database.

### 12.2. Verify Isolation

Test that principal A cannot read/write tenant B's resources. Secret bindings appear only inside authorized workspaces. Object storage prefixes/buckets do not leak cross-tenant. Network policies block out-of-scope access paths.

### 12.3. Prevent Smoke Tests from Leaving Hard-to-Clean Side Effects

Every piece of test data needs markers, TTLs, or exact IDs. Use transaction rollbacks where suitable; otherwise clean up by resource identity. Avoid tests sending real emails, generating billing events, or triggering production webhooks.

## 13. Security and Trust Boundaries Across the Journey

Security is not a scan tacked on at the end. It must be verified at every boundary.

### 13.1. Identity Propagation

Trace:
- Developer identity at the portal.
- Principal/claims at the self-service API.
- Orchestrator service identity.
- Provider workload identity.
- In-workspace workload identity.
- Approval identity.
- Cleanup identity.

Do not forward raw developer bearer tokens directly to providers unless explicitly architected to do so. Use workload identities and scoped delegated authorization.

### 13.2. Authorization Matrix

| Actor | Action | Expected Outcome |
|---|---|---|
| Team developer | Create resource for allowed component | Allow |
| Other-team developer | Create resource in private project | Deny |
| Scoped approver | Approve request | Allow + audit |
| Unrelated approver | Approve request | Deny |
| Orchestrator identity | Provision within sandbox scope | Allow |
| Orchestrator identity | Create out-of-scope production resource | Deny |
| Workspace workload | Read bound secret | Allow |
| Workspace workload | Read another tenant's secret | Deny |
| Cleanup identity | Delete journey's own resource | Allow |
| Cleanup identity | Delete another resource | Deny |

### 13.3. Secret Lifecycle

Verify:
- Secrets are created through a secret manager/broker.
- Secret values never appear in API responses, logs, traces, or artifacts.
- Bindings point to the right workload identity and resource.
- Rotations update bindings per policy.
- Revocations invalidate old credentials.
- Cleanup revokes bindings and credentials.
- Restarted workloads still receive valid credentials if required by contract.

You can check secret metadata/version/lease without reading or printing raw values.

### 13.4. Audit Trail

Audit events need actor, action, target, decision, timestamp, request/operation ID, and policy reference. Negative tests must verify denials are audited; approvals and cleanup require audit trails as well.

## 14. Catalog, Ownership, and Developer Feedback

### 14.1. Catalog Reflects Only Verified State

Catalog entries should:
- Point to the right component/repository.
- Have an authorized owner.
- Contain accurate resource references.
- Display appropriate lifecycle/health states.
- Link to operation status and runbooks.
- Contain no secrets or internal credentials.
- Never show `READY` before the readiness predicate passes.

### 14.2. Portal Feedback

While a journey runs, developers need:
- Request/operation ID.
- Current step/state.
- Elapsed wait time or grounded phase estimate.
- Required approvals/owners.
- Created vs. pending resources.
- Failure category and failed step.
- Remediation or support routes.
- Safe retry/cancel actions.

Avoid showing "99% complete" without measurable progress. Accurate states beat fabricated percentages.

### 14.3. Testing UX Along Failure Paths

E2E browser/API tests should verify:
- Form validation identifies specific fields.
- Policy denials give clear reasons.
- Approval requests reach the right approvers.
- Operation pages update states.
- Reloading does not lose the operation.
- Cancelling triggers no new side effects.
- Failures display correlation IDs and next steps.
- `READY` appears only after readiness checks pass.
- Cleanup status is clearly visible.

## 15. Test Scenarios for the Full Journey

An E2E suite should organize scenarios by outcome and risk.

| Scenario | Behavior | Assertion |
|---|---|---|
| Happy path | Request, provision, bind, verify, consume | `READY` and task succeeds |
| Policy denied | Request outside region/scope | Rejected before side effects |
| Approval required | Request needing sign-off | Waits for right approver then proceeds |
| Approval rejected | Approver declines | Zero provisioning |
| Quota exceeded | Insufficient capacity/quota | Right error/queue, no reservation leak |
| Provider throttled | Provider returns `429` | Bounded retry, no duplicates |
| Provider timeout | Timeout after create | Reconcile before retrying |
| Partial failure | One resource step fails | Proper compensation/cleanup |
| Identity failure | Binding/auth denied | Not `READY`, no leaked secrets |
| DNS/network failure | Data plane unreachable | Readiness stays pending/fails properly |
| Duplicate events | Event delivered multiple times | State/side effects idempotent |
| Out-of-order events | Old event arrives late | Does not resurrect/regress state |
| Cancel during provision | Developer cancels | Halts/compensates resources |
| TTL expiry | Lease expires | Cleanup and catalog update |
| Catalog failure | Catalog update errors | Reconciles, does not re-provision |
| Cleanup failure | Provider delete fails | `CLEANUP_REQUIRED` and alert |
| Tenant isolation | Another principal accesses | Denied |
| Recovery | Worker restarts | Resumes operation without duplicates |

### 15.1. Happy Path Testing Is Not Enough

The happy path proves the baseline flow. Because provisioning platforms carry side effects and dependencies, failure-path tests are vital. Prioritize bugs that cause:
- Cross-tenant resource/secret leaks.
- Costs from orphaned resources.
- Duplicate provisioning.
- False `READY` states.
- Data loss from flawed compensation.
- Privilege escalation.
- Operations stuck indefinitely.

### 15.2. Testing by Criticality

A service template does not need E2E tests across every resource combination on every commit. However, creating a workspace + identity + secret + database is a critical journey worth running frequently in a sandbox; other region/provider combinations can run nightly or on release candidates.

## 16. Cancellation, Updates, Expiry, and Teardown

### 16.1. Cancellation Is a Workflow

Cancellations can occur before provisioning, mid-provisioning, during verification, or after `READY`. Test:
- Idempotent cancel requests.
- No new side effects accepted past the cancellation boundary.
- In-flight provider operations remain tracked.
- Already-created resources are cleaned up per policy.
- Approvals/reservations are released.
- Operations finish in `CANCELLED` or `CLEANUP_REQUIRED`.
- Late `READY` events do not reverse cancellation.

### 16.2. Update/Resize

Updates should be distinct operations with revisions and states. Test:
- Valid patches.
- Immutable fields remain unchanged.
- Quota deltas are reserved.
- Concurrent update conflicts.
- Partial provider updates.
- Readiness re-checks.
- Rollback/compensation per capability.
- Catalog/resource metadata updates.

### 16.3. TTL Expiry

When a workspace expires:
1. Mark `EXPIRING`/`EXPIRED` per policy.
2. Notify owner if needed.
3. Stop issuing new access.
4. Revoke bindings/credentials.
5. Clean up resources in dependency order.
6. Verify provider inventory.
7. Update the catalog.
8. Record audit and cost results.

Test clocks/TTLs via time abstraction or short sandbox leases. Do not wait days to test expiration.

### 16.4. Teardown Does Not Mean Deleting Everything

Data retention, backups, audit records, and legal holds may outlive runtime resources. Contracts must distinguish live resources, credentials, snapshots/backups, and retained records. Tests verify retention policies rather than deleting everything for convenience.

## 17. Testing Resilience and Recovery

### 17.1. Boundary Fault Injection

You can simulate:
- Queue unavailability.
- Worker restarts.
- Provider API `429`/`5xx`.
- Network partitions.
- Credential expirations.
- Secret broker timeouts.
- DNS propagation delays.
- Database connection refusals.
- Catalog API unavailability.
- Approval service timeouts.
- Duplicate/delayed events.
- Cleanup provider failures.

Run these in a sandbox with scope and TTLs. Never inject faults into production or shared critical dependencies just for E2E testing.

### 17.2. Recovery Assertions

- Operations can resume after restarts.
- Durable state preserves completed steps.
- Retries do not duplicate side effects.
- Failed dependencies are classified.
- Compensation executes per policy.
- Cleanup obligations are preserved.
- The portal displays accurate state.
- Audit and correlation chains remain intact.

### 17.3. Circuit Breakers and Backpressure

Test prolonged provider outages:
- Circuit opens past threshold.
- New requests are queued/rejected with clear messages.
- No retry storms occur.
- Half-open probes are bounded.
- Circuit closes upon recovery.
- In-flight operations continue or fail per deadline.

## 18. E2E Test Data, Environments, and Isolation

### 18.1. Environment Contract

Every E2E environment must specify:
- Provider/account/region.
- Catalog fixture/version.
- Template/profile versions.
- Identity issuer and test principals.
- Network paths and egress.
- Quota/concurrency limits.
- Secret broker.
- Queue/event transport.
- TTL/budget.
- Supported scenarios.
- Cleanup owner/runbook.

Do not call an environment "staging-like" without documenting which capabilities differ from production.

### 18.2. Per-Run Isolation

Use:
- Unique `journeyRunId`.
- Dedicated namespaces/tenants/projects where possible.
- Resource tags/labels.
- Unique database/schema/queue names.
- Short-lived credentials.
- Segregated test data.
- Lease/concurrency controllers.
- TTL janitors.

Avoid shared databases or fixed bucket prefixes. Parallel runs must never read or delete each other's data.

### 18.3. Cleanup Layers

1. Teardown in the test harness.
2. CI post-job cleanup.
3. TTL/lease expiry.
4. Scheduled janitor.
5. Reconciliation reports.
6. Manual runbook for non-auto-deletable resources.

Cleanup must verify exact resource ID, owner, and run ID. Never delete by ambiguous prefixes.

## 19. CI/CD and E2E Scheduling

### 19.1. Provisioning Journey Test Pyramid

| Suite | Frequency | Scope |
|---|---|---|
| Unit/domain/state machine | Every commit | Broad, fast |
| Contract/adapter | Every PR | Boundary semantics |
| Component/integration | Every PR | Orchestrator, queue, policy |
| E2E fast sandbox | Critical PRs or bounded pre-merge | One small golden path |
| E2E full journey | Nightly | Positive/negative/resource lifecycle |
| Multi-provider/region | Scheduled/release candidate | Capability matrix |
| Resilience/chaos | Controlled schedule | Restarts, outages, partial failures |
| Synthetic production-safe | Periodic | Health of selected journeys without heavy resources |

### 19.2. Reference CI Pipeline

~~~mermaid
flowchart TD
    PR["Platform change"] --> Unit["Unit / state machine tests"]
    Unit --> Contract["API / provider contract tests"]
    Contract --> Component["Orchestrator and policy integration"]
    Component --> Lease["Acquire isolated E2E environment"]
    Lease --> Journey["Run critical provisioning journey"]
    Journey --> Ready["Verify data-plane task"]
    Ready --> Cleanup["Teardown and reconcile"]
    Cleanup --> Evidence["Publish traces, reports and cost"]
    Evidence --> Gate["Evaluate release criteria"]
~~~

### 19.3. Do Not Run Full E2E on Every Commit Unnecessarily

Run fast tests frequently, critical-path E2E when changes touch workflows, and full matrices on schedules and release candidates. However, if a change affects authorization, secret bindings, or resource deletion, promote E2E security/lifecycle checks into an appropriate gate.

### 19.4. Impact-Based Test Selection

Map code ownership/dependency graphs:
- Portal form change → browser journeys, API validation.
- Policy engine change → allow/deny journeys.
- Orchestrator change → state/retry/compensation.
- Provider adapter change → provider lifecycle and readiness.
- Secret broker change → identity/binding/security journeys.
- Catalog integration change → metadata and state readback.
- TTL controller change → expiry/cleanup journeys.

If impact is uncertain, run a broader suite or enforce recent scheduled evidence in the release gate.

## 20. Observability and Evidence of an E2E Run

### 20.1. Correlation Chain

Each journey should link:
- `journeyRunId`.
- User/test principal ID.
- Request ID and payload hash.
- Operation ID.
- Approval ID.
- Workflow execution ID.
- Step ID.
- Provider request/operation IDs.
- Resource IDs.
- Event IDs.
- Trace IDs.
- Cleanup run ID.

Never store raw secrets or sensitive payloads. Use references and sanitized metadata.

### 20.2. Timeline

A useful report shows:
- Request accepted at.
- Validation completed at.
- Approval granted at.
- Queue started at.
- Resource create started/completed.
- Binding completed.
- Readiness checks passed.
- First developer task succeeded.
- Teardown started/completed.
- Orphan reconciliation completed.

From the timeline, compute queue time, provisioning duration, readiness latency, and cleanup latency.

### 20.3. Distributed Tracing

Propagate trace context across API, queue, orchestrator, adapters, and readiness checks. For async events, carry trace/correlation context in message metadata. You do not need a single trace spanning hours; link traces/spans per operation using the operation ID.

### 20.4. E2E Evidence Package

Each run should contain:
- Scenario/fixture version.
- Environment profile revision.
- Test actor/role alias.
- Request/operation IDs.
- State transition timeline.
- Provider resource inventory snapshot.
- Readiness check results.
- Smoke task result.
- Security/policy decisions.
- Log/trace/report links.
- Cleanup/reconciliation result.
- Duration/cost.
- Overall pass/fail and failure category.

## 21. Failure Taxonomy and Troubleshooting

| Failure Category | Symptoms | Investigation Path |
|---|---|---|
| Request/validation | `400`/`422`, missing field | Schema, parameters, client |
| Authorization/policy | `401`/`403`, policy deny | Principal, owner, claims, policy revision |
| Approval | Long wait/rejected | Approver, revision/hash, timeout |
| Queue/orchestration | Operation stuck `QUEUED` | Queue lag, workers, durable state |
| Quota/capacity | Denied/queued | Reservations, region, provider capacity |
| Provider | `429`/`5xx`/timeout | Provider request ID, SDK, retries |
| Partial provisioning | Some resources exist | Step graph, compensation, inventory |
| Network/readiness | DNS/TLS/connection fail | Routes, endpoints, security groups |
| Identity/secret | Token/binding denied | Workload identity, audience, scope, rotation |
| Catalog | Wrong state/owner | Catalog sync/reconciliation |
| Event/state | Duplicate/out-of-order | Event ID, sequence, state revision |
| Cleanup | Resources left post-teardown | Exact IDs, TTL, delete operations, janitor |
| Test harness | Fixture/runner failure | Lease, test data, environment contract |

### 21.1. Reproducing Failures by Operation

1. Retrieve `journeyRunId` and operation ID.
2. Pull timeline/state transitions.
3. Identify the last completed step.
4. Inspect the failed step, normalized error, and provider request ID.
5. Cross-check resource inventory.
6. Inspect identity/policy revisions.
7. Reproduce in an environment with the matching profile.
8. Execute recovery/cleanup per runbook.

Never blindly retry the entire journey without knowing prior side effects. Reconcile resource and operation state first.

### 21.2. Distinguishing Product Bugs from Environment Failures

Track separately:
- Product/adapter defects.
- Provider outages.
- Sandbox quota/capacity limits.
- Test identity/policy misconfigurations.
- Test harness/runner issues.
- External dependency latency.
- Flaky assertions.

If a sandbox outage blocks E2E tests, the report must record evidence and timestamps; never mark it passing or wrongly blame code.

## 22. End-to-End Journey SLOs and KPIs

| KPI | Suggested Definition | Meaning |
|---|---|---|
| **Journey success rate** | Journeys reaching outcome / valid started journeys | Golden path reliability |
| **Time to ready P50/P95** | Request accepted to readiness predicate pass | Developer wait time |
| **Time to first usable task** | Request to successful developer task | True outcome |
| **False-ready rate** | Journeys marked `READY` where task/readiness fails / `READY` journeys | State correctness |
| **Approval latency** | Request wait time for approval | Governance friction |
| **Provisioning failure rate** | Failed provisioning workflows / executed workflows | Provider/orchestrator reliability |
| **Partial failure rate** | Journeys needing compensation/reconciliation / provisioning attempts | Workflow resilience |
| **Recovery success rate** | Failed operations recovered per policy / eligible operations | Resilience |
| **Cleanup success rate** | Verified reclaimed resources / resources needing cleanup | Cost/security hygiene |
| **Orphaned resource age** | Time resources exist outside valid owner/lease | Risk/cost |
| **E2E test flakiness** | Unstable scenario runs under identical conditions / executions | Test reliability |
| **Developer task completion** | Completed developer tasks / attempted tasks | DX |
| **Policy rejection precision** | Correct policy rejections / total reviewed rejections | Policy usability |
| **Cost per successful journey** | Sandbox/provider cost / successful journeys | Efficiency |

### 22.1. Example Journey Success Rate

In one week:
- 200 valid journeys start.
- 184 pass the readiness predicate and complete the first usable task.
- 10 are properly rejected by policy before provisioning.
- 6 fail during provisioning.

If the metric measures journeys eligible for provisioning, the denominator excludes valid policy denials per its published definition. In this example:
- Eligible journeys = 190.
- Successful journeys = 184.

~~~text
Journey success rate = 184 / 190 × 100% = 96.8%
Provisioning failure rate = 6 / 190 × 100% = 3.2%
~~~

These are hypothetical figures. Never mix valid policy rejections with provisioning failures. Report policy rejection rates separately to track usability and governance.

### 22.2. Track False-Ready Rate Separately

If the portal reports `READY` yet the smoke task fails, that is a severe state/readiness bug. Measure false-ready rates by resource profile, provider, and readiness check. Do not count a dependency outage occurring hours later as false-ready at provisioning time if the resource was genuinely usable initially; define a clear observation window.

### 22.3. P95 Matters More Than Averages Alone

Certain regions or providers may keep most journeys fast while one cohort of developers waits much longer. Inspect P50/P95 across templates, resource profiles, regions, providers, approval paths, and team cohorts.

## 23. E2E Testing Implementation Roadmap for IDPs

1. **Choose a critical journey:** e.g., creating a workspace + database + secret binding.
2. **Write outcomes/SLOs:** define `READY` and the first usable task.
3. **Inventory dependencies:** portal, API, policy, approval, queue, orchestrator, provider, identity, secrets, networking, catalog.
4. **Model the state machine:** operation/resource states, terminal conditions, and timeouts.
5. **Define the test environment:** sandbox, identity, quota, region, TTL, cost, and supported capabilities.
6. **Build the harness:** test actors, run IDs, requests, polling/event tracking, resource inventory.
7. **Happy path:** request → provision → readiness → consume → cleanup.
8. **Negative/security paths:** denies, approvals, tenant isolation, secret access.
9. **Failure/recovery:** timeouts, duplicates, partial failures, restarts, cancellations.
10. **CI strategy:** fast PR, bounded E2E, nightly matrix, release candidates.
11. **Observability:** correlation, traces, timelines, reports, cleanup, and cost.
12. **Measure/improve:** journey success, time-to-ready, false-ready, recovery, and task completion.

### 23.1. A Useful MVP

An MVP can include:
- One high-value developer journey.
- One sandbox test actor/team.
- One fixed template/profile.
- One resource provider or one database + workspace.
- Operation ID and correlation chain.
- Operation state polling.
- Control-plane and data-plane readiness checks.
- One first usable task.
- Teardown + reconciliation.
- E2E report with timeline, resource IDs, and cleanup result.
- Dashboard tracking journey success and time-to-ready.

Once the MVP stabilizes, expand to approvals, quota concurrency, multi-provider, event replay, cancellations, and scheduled synthetic checks.

## 24. Case Study: Testing the Workspace Creation Journey for Commerce

**Context:** The Developer Portal offers a golden path for creating Node.js workspaces for the Commerce team. Developers select component `checkout-api`, profile `node-medium`, a PostgreSQL sandbox, and a secret binding. The Orchestrator calls the Compute Adapter, Database Adapter, Network Controller, Secret Broker, and Catalog API. Providers process creates asynchronously. The sandbox has a small quota and a 60-minute TTL.

Current state:
- The Portal returns `202` immediately upon receiving a request.
- Operations occasionally stall in `PROVISIONING`.
- Compute and database can be created in parallel.
- Network binding runs after both resources exist.
- The Secret Broker occasionally times out.
- The Portal sometimes reports `READY` before DNS works.
- Retrying create after timeouts occasionally produces duplicate databases.
- Cancelling mid-provisioning fails to clean up all compute resources.
- The Catalog updates ownership after resources are already `READY`.
- Current E2E tests assert only HTTP `202` and an operation record.
- CI runs multiple concurrent journeys against one small sandbox quota.

### Practical Requirements

1. **Journey outcome:** define criteria proving developers can use the workspace and query the database.
2. **State model:** define operation/resource states, transitions, and terminal conditions.
3. **Dependency graph:** map compute, database, network, identity, secret, readiness, and catalog dependencies.
4. **Test harness:** design `testRunId`, principal, fixtures, leases, TTL, and cleanup manifests.
5. **Happy path:** submit request, poll operation, verify resource IDs, connect to database, run task.
6. **Policy/approval:** test valid-team users, other-team users, forbidden regions, and required approvals.
7. **Quota:** test two requests competing for the last quota unit and reservation release.
8. **Async/idempotency:** simulate timeout after create and retry with the same key.
9. **Readiness:** verify provider state, DNS, TLS, workload identity, secret binding, and smoke query.
10. **Partial failure:** Secret Broker times out after compute/database creation; design retry/compensation.
11. **Cancel:** cancel while compute is provisioning and a late `READY` event arrives.
12. **Catalog:** show `READY` only after readiness; verify accurate owner and resource links.
13. **Cleanup:** verify compute/database/network/bindings are reclaimed; TTL janitor handles runner crashes.
14. **CI:** choose fast PR path, nightly matrix, and release candidate gates.
15. **Metrics:** define journey success, time-to-ready, false-ready, cleanup success, and cost per journey.

### Solution Guidance

Start with the outcome: the workspace is `READY` only when compute runs, the database accepts connections via the workspace identity, the secret binding is valid, and a smoke query succeeds. HTTP `202` confirms only request acceptance. The state machine needs `VALIDATING`, `QUEUED`, `PROVISIONING`, `CONFIGURING`, `VERIFYING`, `READY`, `FAILED`, `CANCELLING`, and `CLEANUP_REQUIRED`.

Compute and database can provision in parallel after quota reservation. Network/identity/secret bindings must finish before the data-plane smoke test. When the Secret Broker times out, perform bounded retries if idempotent; if unrecoverable, the operation cannot be `READY`, and the orchestrator must clean up or retain resources with an owner and cleanup obligation. Timeouts after create must reconcile by idempotency key/resource metadata before retrying.

CI needs leases to cap concurrency within quota. E2E reports must capture operation/resource/provider IDs, state timelines, readiness evidence, first-task results, and cleanup status. The Portal shows `READY` only when the predicate passes, alongside links to failed steps and remediation.

### Evaluation Criteria

| Criterion | Passing Standard |
|---|---|
| **Outcome** | Defines "usable" rather than stopping at HTTP `202` |
| **State machine** | Transitions, terminal states, and retries are clear |
| **Orchestration** | Dependency graph and compensation make sense |
| **Readiness** | Control plane, network, identity, data plane are verified |
| **Security** | Tenant isolation, approvals, and secret scopes are enforced |
| **Idempotency** | Timeouts/retries do not produce duplicates |
| **Recovery** | Restarts/cancellations/partial failures preserve cleanup obligations |
| **Catalog/Portal** | States, owners, and remediation are accurate |
| **CI/Environment** | Leases, TTL, budgets, and isolation are controlled |
| **Evidence/KPIs** | Traceable reports and metrics with clear denominators |

## 25. Self-Check Questions

1. How does E2E testing differ from integration testing?
2. Why does HTTP `202` not prove provisioning completed?
3. From whose perspective should a journey outcome be written?
4. When should you test via the portal UI vs. API-level E2E?
5. How does operation state differ from resource state?
6. Why must `READY` be a multi-condition predicate?
7. What does a dependency graph help verify?
8. How does saga compensation differ from a database rollback?
9. How do you ensure an approval binds to the exact request revision?
10. Why does quota require reservation rather than just a read-only check?
11. When provider creation times out, how do you prevent duplicates?
12. How can duplicate or out-of-order events corrupt state?
13. How does control-plane readiness differ from data-plane readiness?
14. Why is an open TCP port insufficient to prove a workload can use a database?
15. How do you test secret bindings without printing secret values?
16. When one resource in a journey fails, when should you clean up vs. retain?
17. How should mid-provisioning cancellations handle late-arriving events?
18. In what order should TTL expiration revoke identities, bindings, and resources?
19. Why do E2E tests need `testRunId` and resource ownership tags?
20. Is cleanup in `finally` sufficient if a CI runner is killed?
21. Which steps should run on every PR vs. nightly?
22. Which IDs are needed in a correlation chain?
23. How do you distinguish a provider outage from an adapter defect?
24. What denominator should journey success rate use to avoid mixing policy denials?
25. What issue does false-ready rate expose that success rate might miss?

## Reference Glossary

| Term | Meaning |
|---|---|
| **End-to-end testing** | Testing a journey from entry point to usable outcome |
| **Journey** | Sequence of steps and decisions forming the developer experience |
| **Golden path** | Standardized workflow supported by the IDP |
| **Operation ID** | Identifier for an asynchronous workflow |
| **Correlation ID** | Identifier linking logs, events, and steps of a request |
| **State machine** | Model of valid states and transitions |
| **Orchestrator** | Component coordinating multi-step workflows |
| **Saga** | Pattern coordinating long transactions via steps and compensating actions |
| **Compensation** | Offsetting action executed when a workflow partially fails |
| **Readiness predicate** | Set of conditions determining whether a resource is usable |
| **Control plane** | Layer managing, configuring, and coordinating resources |
| **Data plane** | Layer carrying actual connectivity and workload traffic |
| **Test harness** | Tooling to create, execute, observe, and clean up test journeys |
| **Test lease** | Time-bounded permission to use a test environment/resource |
| **Idempotency** | Retrying the same logical operation creates no duplicate side effects |
| **Reconciliation** | Aligning desired state against actual resource state |
| **False-ready rate** | Percentage of journeys reporting `READY` whose outcomes are unusable |
| **Time-to-ready** | Time from request until the readiness predicate passes |
| **Orphaned resource** | Resource remaining alive without a valid owner/lease |
| **Synthetic monitoring** | Periodically executing representative journeys to monitor usability |

## Conclusion

**Testing the full journey from request to ready resource** verifies that the IDP fulfills its self-service promise: developers submit requests, the platform checks policies/quotas, coordinates provisioning, configures identity/networking/secrets, verifies readiness, and delivers usable resources. A journey succeeds only when the real outcome is achieved; a `202` response, provider resource state, or standalone health endpoint is not enough.

E2E testing requires state machines, dependency graphs, idempotency, bounded retries, compensation, readiness predicates, tenant isolation, correlation chains, and cleanup/reconciliation. Combining unit/contract/integration tests with critical sandbox journeys, nightly matrices, and release gates controls costs while catching coordination bugs. In an **Internal Developer Platform**, measuring **journey success rate, time-to-ready, first usable task, false-ready rate, recovery, and cleanup success** reveals whether golden paths truly enable safe, consistent, and predictable developer self-service.
