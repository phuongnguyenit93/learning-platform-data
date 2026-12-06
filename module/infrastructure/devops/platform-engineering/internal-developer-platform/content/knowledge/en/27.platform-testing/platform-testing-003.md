# Testing Adapter Integration with Constrained Provider Environments

## Learning Objectives

After this lesson, you can:

1. Explain the role of a **provider adapter** in an Internal Developer Platform and identify the testing boundary between domain logic and provider APIs.
2. Distinguish unit tests, fakes, mocks, emulators, contract tests, and integration tests running against sandboxes/real providers; choose the right testing level based on risk.
3. Design a **provider capability matrix** describing constraints across APIs, regions, quotas, IAM, networking, eventual consistency, rate limits, and resource lifecycles.
4. Build integration tests for adapters managing compute, storage, databases, identity, Kubernetes, networking, or messaging services.
5. Test authentication, authorization, pagination, retries, idempotency, timeouts, asynchronous operations, and error mapping under constrained provider conditions.
6. Isolate test data and resources using test-run IDs, namespaces, tenants, leases, TTLs, and cleanup; prevent interference with other teams' resources.
7. Use fault injection, throttling, quota exhaustion, and partial failures to test resilience without generating uncontrolled load or cost.
8. Integrate provider tests into CI/CD across fast, sandbox integration, and scheduled verification tiers; manage credentials, budgets, evidence, and flakiness.
9. Measure adapter reliability via contract pass rate, operation success, cleanup success, retry amplification, latency, and developer task completion.

## 1. Context: The Adapter Passes Unit Tests but Fails Against the Real Provider

An IDP has an adapter that creates sandbox databases. Unit tests mock the SDK and confirm the create function is called with the expected parameters. However, when running against a provider environment, the adapter fails:

- The CI role has permission to create a database but lacks permission to attach a network policy.
- The selected region does not support the database engine version required by the profile.
- The API returns HTTP `202`, yet the adapter treats it as `READY` instead of an operation in progress.
- The provider enforces rate limits per account/region; synchronized retries worsen the situation.
- The list-resources API is paginated; the adapter reads only the first page and misses resources needing cleanup.
- The provider exhibits eventual consistency; a newly created resource does not appear immediately in list or describe APIs.
- The sandbox has a small quota; a parallel test suite creates too many VMs and causes other tests to fail.
- Credentials expire mid-provisioning; creation succeeds, but polling status or cleanup fails.
- A resource is partially created: the database exists, yet network binding failed.
- The provider returns different error codes for the same situation across regions or API versions.
- The SDK times out before receiving a response, yet the provider already executed the action; retrying creates a second resource.
- The delete API returns accepted, but the resource persists and continues incurring charges.
- CI runs on a shared account, and test cleanup accidentally deletes another team's resource.
- Tests pass on an emulator, yet the real provider behaves differently regarding IAM, TLS, encryption, or consistency.

This is the gap between **adapter logic tested with test doubles** and **real provider behavior**. The adapter translates domain intent into API/provider-specific operations. It must handle the actual semantics, permissions, constraints, and failure modes of external systems.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP provides self-service APIs, templates, a service catalog, resource provisioning, and golden paths. Adapters may connect to Kubernetes, cloud compute, managed databases, object storage, DNS, secrets, identity, or observability. If an adapter misunderstands provider behavior, developers face provisioning errors, unavailable workspaces, orphaned resources, or unexplained wait times.

> **Principle:** test doubles prove the adapter's logic matches written assumptions; integration tests against a provider sandbox verify those assumptions in a real, constrained environment.

## 2. Where Does the Provider Adapter Fit in IDP Architecture?

The adapter sits at the boundary between the platform's domain model and the provider's specific protocol/API.

~~~mermaid
flowchart LR
    Portal["Developer Portal / CLI"] --> API["Self-service API"]
    API --> Domain["Platform domain service"]
    Domain --> Port["Provider port / interface"]
    Port --> Adapter["Provider adapter"]
    Adapter --> SDK["Provider SDK / HTTP API"]
    SDK --> Provider["Cloud / Kubernetes / SaaS provider"]
    Adapter --> Translate["Normalize result and errors"]
    Translate --> Domain
    Domain --> State["Operation state / resource inventory"]
    Provider --> Events["Provider events / callbacks"]
    Events --> Adapter
~~~

### 2.1. Example Domain Intent and Provider Operations

Domain intent: "Provision a sandbox database for component `checkout-api` in an approved region with an 8-hour TTL, accessible only by the workspace's workload identity."

The adapter translates this intent into concrete steps:
- Check provider capabilities and region.
- Select engine/version/instance class.
- Create the database instance or schema.
- Configure subnet/security group/private endpoint.
- Create credentials or workload identity binding.
- Record the resource ID and provider operation ID.
- Poll until the endpoint is ready.
- Update platform resource state.
- Reclaim the resource upon TTL expiration.

The domain should not depend directly on a specific cloud provider's error codes, request objects, or SDK classes. The adapter isolates those differences.

### 2.2. Adapter Contract

An adapter interface might expose:
- `create(resourceSpec, idempotencyKey)`
- `get(operationOrResourceId)`
- `list(selector, pageToken)`
- `update(resourceId, patch)`
- `delete(resourceId, idempotencyKey)`
- `capabilities(region, resourceType)`
- `health/checkConnectivity()`

The contract must describe behavior and semantics, not just function signatures:
- Does `create` return an operation ID or a resource ID?
- When is a resource considered `READY`?
- How does delete accepted differ from delete completed?
- What consistency/pagination guarantees does `list` provide?
- Are retries safe?
- Which APIs can return partial success?
- Are resource IDs globally unique per account or scoped to a region?
- Can the adapter recover state after a process restart?

### 2.3. Anti-Corruption Layer

Provider-specific concepts should translate into domain types:
- Provider-specific state → platform lifecycle state.
- Provider error → normalized error category.
- Provider resource ID → resource reference including provider, account, and region.
- Provider quota → capacity/limit model.
- Provider timestamp → UTC timestamp with source.
- Provider pagination token → opaque cursor within the adapter.

Do not force the domain into an overly generic abstraction that loses necessary capabilities. When a provider has a feature that cannot be expressed in the common interface, model explicit capabilities/extensions rather than silently dropping it.

## 3. Choosing Test Levels: Fake, Emulator, or Real Provider?

Not every test needs to call provider APIs. Cost, time, credentials, and quotas require layering integration tests.

| Level | Environment | Verifies Well | Does Not Prove |
|---|---|---|---|
| **Unit test** | In-memory/mock | Mapping, branching, retry policy logic | SDK/network/provider semantics |
| **Fake adapter** | Simplified test implementation | Domain behavior, state transitions | Provider API compatibility |
| **SDK stub/mock server** | HTTP fixtures | Serialization, headers, status/error mapping | Real provider behavior |
| **Emulator/local stack** | Local simulated service | Certain API/lifecycle flows | Real IAM, quota, region, consistency |
| **Provider sandbox** | Real test account/project | API semantics, permissions, quotas, lifecycle | Full production scale/limits |
| **Production canary** | Controlled production scope | Behavior in production configuration | Suitable as a routine test suite |

### 3.1. Use Unit/Fake Tests for Fast Logic

Examples:
- Domain spec translates into provider request.
- Error code maps to normalized error.
- Retries apply only to transient errors.
- State machine never jumps from `FAILED` to `READY`.
- TTL policy computes expiry accurately.
- Idempotency key is preserved across retries.

These tests run on every commit and consume zero provider quota.

### 3.2. Use Emulators Selectively

Emulators are helpful for:
- API request/response shapes.
- Basic resource lifecycles.
- Local development.
- Fast-running test harnesses.
- Fault scenarios hard to reproduce on real providers.

However, emulators often fail to reflect:
- IAM evaluation.
- Account/organization policies.
- Region availability.
- Quota enforcement.
- Provider-specific eventual consistency.
- Billing/minimum charges.
- Network paths and private endpoints.
- SDK behavior during token refreshes or endpoint redirects.

Explicitly document emulator coverage and unverified provider-specific behaviors.

### 3.3. Use Provider Sandboxes to Verify Risky Assumptions

Run real tests for:
- Credential scope and token refresh.
- API version/SDK compatibility.
- Resource create/get/list/delete.
- IAM and network permissions.
- Quota/rate-limit behavior at safe levels.
- Eventual consistency and polling.
- Encryption/TLS/secret binding.
- Cleanup and verification that resources were reclaimed.
- Provider operation timeouts/partial failures.
- Capability differences across regions or account classes.

You do not need to run the full matrix against real providers on every pull request. Pick critical scenarios for PRs, and run broader matrices on schedules and release candidates.

## 4. Provider Capability Matrix and Environment Contracts

Sandbox environments typically enforce different limits than production. Before writing tests, know exactly which limits apply and which must not be tested via load generation.

### 4.1. Capability Matrix

| Dimension | Question to Answer | Test Evidence |
|---|---|---|
| Account/project | Which account/project do tests use? | Account ID alias and owner |
| Region/zone | Where is the resource class supported? | Capability query |
| API version | Which provider SDK/API version is used? | Version pin and smoke test |
| IAM | What is the role allowed to create/list/delete? | Positive/negative permission tests |
| Quota | What are compute/storage/DB limits? | Quota snapshot or approved test budget |
| Rate limit | How are request rates/bursts capped? | Throttling responses and `Retry-After` |
| Network | Public/private endpoints, DNS, egress? | Connectivity/TLS checks |
| Consistency | Do create/list/delete have eventual consistency? | Polling observations |
| Resource TTL | Does the sandbox auto-expire resources? | Lease/TTL evidence |
| Billing | Which resources incur charges and minimum durations? | Cost tags/budget |
| Availability | Maintenance windows and service health? | Provider status |
| Cleanup | Which APIs delete resources and dependents? | Inventory reconciliation |
| Data policy | In which regions is test data permitted? | Classification and policy checks |

### 4.2. Describing the Environment as a Contract

Illustrative hypothetical manifest:

~~~yaml
apiVersion: platform.example/v1
kind: ProviderTestEnvironment
metadata:
  name: cloud-sandbox-dev
spec:
  provider: example-cloud
  accountRef: secret://test-accounts/idp-sandbox
  regions:
    - dev-region-a
  allowedResourceTypes:
    - small-vm
    - sandbox-database
    - private-bucket
  limits:
    maxConcurrentRuns: 3
    maxVmPerRun: 1
    maxDatabasePerRun: 1
    maxLifetimeMinutes: 90
  network:
    publicIngress: false
    privateEgressProfile: integration-test
  cleanup:
    ttlMinutes: 90
    requireOwnerTag: true
    verifyDelete: true
  cost:
    budgetRef: idp-provider-test-monthly
    alertAtPercent: 70
~~~

This is an organization-designed illustrative schema. Account references must resolve through a secret broker/identity system; never embed raw credentials. Limits must reflect actual quotas and be approved by the sandbox owner.

### 4.3. Distinguishing Quota, Capacity, and Test Budget

- **Quota:** allocated limit an account/project is permitted to use.
- **Capacity:** whether the provider still has physical resources available in a region/zone.
- **Rate limit:** API request velocity.
- **Test budget:** allowable spend for the test suite.
- **Concurrency limit:** number of test runs permitted simultaneously.

A request may still have quota while a region is out of capacity; or have capacity while hitting a rate limit. Error mapping must distinguish these situations.

## 5. Designing a Test Harness for Provider Sandboxes

### 5.1. Dedicated Identity per Test Run

Every run needs:
- A unique `testRunId`.
- Owner/team and CI workflow identity.
- Provider account/project scope.
- Region.
- Template/adapter build revision.
- Standardized resource tags/labels.
- TTL/lease expiration.
- Cost center/budget tag.
- Correlation ID.
- Cleanup manifest.

Never rely on a simple tag like `test=true` as the sole deletion condition. Each test run requires a sufficiently unique namespace or owner marker to delete only its own resources.

### 5.2. Harness Lifecycle

~~~mermaid
flowchart TD
    Start["Start test run"] --> Check["Validate sandbox, budget, quota and identity"]
    Check --> Lease["Acquire test lease / concurrency slot"]
    Lease --> Create["Create tagged resources"]
    Create --> Wait["Poll provider operation to ready"]
    Wait --> Verify["Run integration assertions"]
    Verify --> Fault["Run approved failure scenarios"]
    Fault --> Delete["Delete owned resources"]
    Delete --> Reconcile["List and verify cleanup"]
    Reconcile --> Report["Publish evidence and release lease"]
    Report --> End["End"]
~~~

If a test process is killed or a runner disconnects, a TTL janitor must still locate and reclaim expired resources. Teardown in `finally` blocks is necessary but insufficient; an independent reconciliation mechanism is required.

### 5.3. Test Leases

Leases protect the sandbox from suites fighting over quota:
1. Request a lease with `testRunId` and resource profile.
2. The sandbox controller checks concurrency, quota, and budget.
3. Issue a lease with an expiration.
4. Tests create resources within the lease scope.
5. Renew the lease if the test remains active and policy permits.
6. Release the lease once cleanup finishes.
7. A janitor revokes expired leases and alerts if resources remain.

Leases must have an owner and a time bound. Never allow tests to hold quota indefinitely when a runner hangs.

### 5.4. Idempotent Test Setup and Teardown

Re-running setup must not create duplicate resources if a prior attempt partially succeeded. Re-running teardown must be safe: already-deleted resources count as complete per contract; resources not owned by the run are rejected; and resources with dependents follow the dependency graph.

## 6. Credentials, Authentication, and Authorization

### 6.1. Avoid Long-Lived Admin Keys

Provider integration tests should use:
- Workload identity/OIDC federation where supported.
- Short-lived role/session credentials.
- Scope restricted to the sandbox project/account.
- Least-privilege permissions for the tested resource types.
- Tested credential rotation/refresh.
- A secret broker rather than secret files in repos.
- Audit trails tied to CI identity and `testRunId`.

Never output access tokens, private keys, or connection strings in test reports, environment dumps, or command logs.

### 6.2. Authentication Tests

Verify:
- Valid credentials are accepted.
- Expired credentials refresh or return clear errors.
- Credentials with invalid signatures/audiences are rejected.
- Clock skew is handled per policy.
- Token refresh does not lose request context.
- Retries after auth refresh do not create duplicate operations.

### 6.3. Authorization Tests

| Principal | Action | Result |
|---|---|---|
| Test role | Create permitted resource in sandbox | Allow |
| Test role | Create production resource | Deny |
| Test role | List resources outside account scope | Deny |
| Cleanup identity | Delete resource tagged/owned by run | Allow |
| Cleanup identity | Delete resource from another run | Deny |
| Read-only identity | Describe resource | Allow |
| Read-only identity | Modify/delete resource | Deny |
| Expired identity | Create new resource | Deny |

### 6.4. Verify Least Privilege with Negative Tests

Testing only permitted operations is not enough. Verify the adapter does not require broader privileges:
- Does not require account administrator rights to create sandbox resources.
- Cannot delete resources outside the test run.
- Cannot read out-of-scope secrets.
- Cannot open public ingress when disallowed by policy.
- Cannot alter organization-level policies.

Negative authorization tests should target controlled test resources without causing side effects outside the sandbox.

## 7. Network, Region, and Endpoint Constraints

Provider sandboxes may live inside VPCs/VNets or private cluster networks. Adapters must handle:
- DNS resolution and private endpoints.
- TLS certificate chains and hostname verification.
- Proxies/egress gateways.
- IPv4/IPv6 where supported by the provider.
- Region/zone restrictions.
- Service endpoint variations.
- Network policies and security groups.
- Different timeouts between control plane and data plane.

### 7.1. Distinguishing Control Plane and Data Plane

The control plane API may report "database `READY`," yet clients still cannot reach the data endpoint because DNS, routing, security groups, or credential bindings have not finished propagating.

Tests should run distinct steps:
1. Provider operation completes.
2. Resource describe shows the expected state.
3. Endpoint/hostname is returned.
4. DNS/TLS connectivity succeeds from the target network.
5. Authentication to the resource succeeds.
6. A permitted smoke query/action executes.

Do not mark the adapter successful merely because the create API returned `2xx`.

### 7.2. Region Capabilities

Do not hardcode region lists in multiple places. The adapter should load capabilities from versioned config/policy or a provider discovery API and validate requests. The test matrix should cover:
- Supported region.
- Region not supporting the resource type.
- Region forbidden by data policy.
- Region out of capacity.
- Region-specific endpoints/credentials.

If the sandbox spans only one region, explicitly document that other regions' behaviors remain unverified.

## 8. Quotas, Rate Limits, and Concurrency

### 8.1. Quota-Aware Tests

Quota tests should not consume the entire real sandbox quota. You can:
- Use a quota simulator/fake for boundary logic.
- Use a dedicated small sandbox quota.
- Submit requests just below the limit.
- Verify requests exceeding the limit are rejected.
- Verify quota reservations are released when provisioning fails.
- Reconcile quota usage after cleanup.

Never intentionally exhaust shared account-wide or production quotas.

### 8.2. Rate Limiting

Adapters should handle:
- HTTP `429` or provider-specific throttling codes.
- `Retry-After` headers or retry hints.
- Exponential backoff with jitter.
- Maximum attempts and total deadlines.
- Concurrency caps.
- Retry budgets to prevent load amplification.
- Circuit breakers when providers fail continuously.

Tests can use a mock server to generate sequences of `429`/`503` responses and reserve the real sandbox for an approved throttling smoke test.

### 8.3. Retry Amplification

If every request retries 5 times and multiple workers retry together, the provider receives multiplied traffic. Measure:
- API calls per logical operation.
- Retry counts and delays.
- Success rate after retries.
- Duplicate operation count.
- Time spent throttled.
- Provider quota/rate-limit signals.

Retry only transient errors and idempotent operations (or those carrying an idempotency key). Never retry validation errors, permission denials, or unsupported regions.

### 8.4. Concurrent Operations

Verify:
- Multiple creates under the concurrency cap.
- Requests exceeding the concurrency cap are queued or receive `429` per contract.
- Two requests with the same idempotency key.
- Concurrent create and delete.
- Quota reservation races.
- One test run cannot clean up another run's resources.

## 9. Asynchronous Operations and Eventual Consistency

Many provider APIs process creates and deletes asynchronously.

### 9.1. State Mapping

Providers may return states such as:
- `ACCEPTED` / `PENDING`
- `CREATING` / `PROVISIONING`
- `ACTIVE` / `AVAILABLE`
- `UPDATING`
- `DELETING`
- `FAILED`
- `UNKNOWN`

The adapter maps these to platform states such as `REQUESTED`, `PROVISIONING`, `READY`, `DELETING`, `FAILED`, `UNKNOWN`. The mapping must define a policy for unknown new states; never default `UNKNOWN` to `READY`.

### 9.2. Polling Contract

Test polling for:
- Initial interval and backoff.
- Overall deadline.
- Retrying transient describe errors.
- Terminal state detection.
- Operation ID persistence.
- Resuming polling after an adapter restart.
- Cancellation semantics.
- Correlation IDs in logs.
- Timeout mapping if the provider fails to complete.

### 9.3. Eventual Consistency

After creation, a resource may not appear immediately in list APIs. After deletion, it may still show up for several minutes. Tests should:
- Use bounded polling instead of long fixed sleeps.
- Identify consistency deadlines from provider documentation/contracts.
- Distinguish temporary `NOT_FOUND` from permanent absence.
- Never create a second resource simply because `list` does not yet show the first.
- Reconcile by operation/resource ID rather than relying solely on `list`.

### 9.4. Unknown States

If a provider introduces a new state:
- The adapter logs and records a metric for the unknown state.
- Avoids dangerous side effects.
- Keeps the operation in a non-terminal/`UNKNOWN` state per policy.
- Triggers alerts/diagnostics.
- Adds a contract test fixture for the unknown value.
- Updates the adapter after verifying semantics.

## 10. Error Mapping and Partial Failures

### 10.1. Standardizing Error Categories

| Provider Failure | Domain Category | Adapter Behavior |
|---|---|---|
| Invalid parameter | Validation | Do not retry; pinpoint field/rule |
| Permission denied | Authorization | Do not retry; report scope/owner |
| Quota exceeded | Quota | Do not retry immediately; release/reschedule |
| Rate limited | Throttled | Backoff/jitter within deadline |
| Capacity unavailable | Capacity | Queue or suggest permitted options |
| Resource not found | NotFound | Account for consistency and lifecycle |
| Conflict/already exists | Conflict | Get/reconcile or handle idempotently |
| Timeout/network reset | Transient | Retry conditionally preserving idempotency |
| Provider unavailable | DependencyUnavailable | Circuit breaker/backoff |
| Unsupported region/feature | Capability | Do not retry; suggest valid options |
| Partial operation | PartialFailure | Reconcile and execute compensating action |

Do not turn every provider error into HTTP `500`. Domain error categories let the portal/CLI display remediation and let platform metrics classify root causes.

### 10.2. Partial Success

A workflow might create a database successfully yet fail network binding. The adapter/orchestrator must:
- Record created resource IDs.
- Distinguish completed vs. failed steps.
- Retry idempotent steps where possible.
- Execute compensation when required by policy.
- Retain resources if deletion would cause data loss.
- Record operation state and cleanup obligations.
- Never report `READY` while dependencies remain incomplete.

### 10.3. Mapping Provider Errors Without Losing Diagnostic Context

Preserve the provider request ID, error category, sanitized provider code, region, operation ID, and correlation ID. Never store raw credentials, sensitive request bodies, or stack traces containing secrets.

## 11. Testing Adapters Across the Resource Lifecycle

Each resource type has its own lifecycle and dependencies. Tests must cover the full lifecycle, not just creation.

| Operation | Key Assertions |
|---|---|
| Discover capabilities | Regions/types/versions reported accurately |
| Create | Resource/operation ID, tags, policy, and state |
| Describe/Get | Field mapping, unknown states, permissions |
| List | Pagination, filters, ordering semantics |
| Update/Resize | Allowed transitions, idempotency, drift |
| Suspend/Resume | State, endpoint availability, data retention |
| Delete | Accepted/completed, dependency order, cleanup |
| Reconcile | Provider inventory vs. platform inventory |
| Expire/TTL | Lease expiration and cleanup |
| Recover | Adapter restart and operation resumption |

### 11.1. Tags/Labels Are the Basis of Ownership

Every test-created resource should carry:
- `platform-test-run-id`
- `platform-owner`
- `platform-component`
- `platform-resource-id`
- `created-at`
- `expires-at`
- `cost-center` or test-budget tag if supported by the provider.

Tags must obey provider naming and length constraints. If a provider does not support tags for a given resource type, store the mapping in an inventory with equivalent durability.

### 11.2. Pagination Tests

List APIs may use `nextToken`, continuation tokens, or page numbers. Test:
- Multiple pages.
- Empty intermediate pages if permitted by the provider.
- Expired tokens.
- Malformed tokens.
- Resources changing during pagination.
- Filter/region/account scopes.
- Duplicate items across pages.

Cleanup must traverse all pages or rely on stored direct resource IDs. Never fetch only the first page and assume everything is deleted.

### 11.3. Delete Verification

Delete accepted does not mean cleanup complete. Tests must verify:
- The resource is no longer active.
- Dependent resources are handled.
- Credentials/access paths are revoked when needed.
- Platform inventory is updated.
- Billing/resource usage stops per provider semantics.
- Eventual consistency deadlines are respected.

If the provider retains snapshots/backups per retention policy, distinguish retained data from live resources; do not delete legitimate retention artifacts just to pass a test.

## 12. Provider SDK/API Compatibility

An SDK is a versioned dependency whose serialization, retries, default timeouts, or error classes can change.

Verify:
- SDK version pinning.
- API version invoked.
- TLS/HTTP transport configuration.
- Retry middleware and default attempts.
- Timeout, connect timeout, and read timeout.
- Pagination helpers.
- Credential provider chain.
- Region/endpoint resolution.
- Serialization/deserialization.
- Breaking changes during SDK upgrades.

Do not let hidden SDK retries stack silently with the adapter's retry loop without accounting for total attempts. If an SDK offers auto-pagination, verify its behavior and page-count limits. For SDK upgrades, run provider sandbox smoke tests before promoting the adapter version.

## 13. Fault Injection Within Safe Limits

Fault injection tests resilience, but provider sandboxes carry real quotas and costs. Prefer simulating faults at the adapter boundary and run real failure scenarios only with approval, scope, and cleanup.

### 13.1. Fault Scenarios

- DNS lookup failure.
- TCP connect timeout.
- TLS handshake/certificate failure.
- HTTP `429` throttling.
- HTTP `500`/`502`/`503`.
- Malformed response body.
- Connection reset after the provider received the request.
- Credential expiration.
- Permission denied.
- Resource not found within consistency window.
- Provider operation stuck/pending.
- Partial delete failure.
- Invalid pagination token.
- Duplicate/out-of-order events.

### 13.2. Fault Injection Layers

| Layer | Tools/Methods | Risk |
|---|---|---|
| Unit | Stub/exception injection | Low |
| HTTP client | Mock server/proxy fault rules | Low-medium |
| Emulator | Delay/failure controls | Low-medium |
| Sandbox provider | Approved quota/rate/permission scenarios | Incurs cost and side effects |
| Production | Controlled canary/chaos experiments | High risk, separate approval |

### 13.3. Retry and Timeout Budgets

A logical operation should have a total deadline. For example:
- Connect timeout: short.
- Request timeout: suited to the API.
- Backoff: exponential + jitter.
- Max attempts: bounded.
- Poll deadline: based on operation SLO.
- Cleanup deadline: separate, with escalation.

Never multiply nested timeouts and retries without bounds. Total duration must fit within the platform's request/job deadline.

## 14. Test Isolation, Resource Ownership, and Cleanup

### 14.1. Resource Naming

Use names containing a shortened `testRunId` and a random suffix if the provider requires uniqueness. Avoid static names like `integration-test-db` that cause parallel CI jobs to collide.

Names must:
- Comply with provider constraints.
- Contain no PII.
- Stay within length limits.
- Avoid exposing sensitive branch/repo names.
- Map cleanly back to the run manifest.

### 14.2. Multi-Layer Cleanup Strategy

1. Teardown inside the test suite.
2. Cleanup job after the CI job.
3. TTL/lease on resources where supported by the provider.
4. Scheduled janitor scanning expired resources by tag/owner.
5. Reconciliation reports for orphaned resources.
6. Approved manual runbook for resources that cannot self-clean.

Never rely solely on process exit/`finally` blocks because runners can be killed or lose network connectivity.

### 14.3. Cleanup Authorization

The cleanup identity should only delete:
- Resources owned by the test run.
- Resources whose IDs are recorded in the manifest.
- Resources without retention/holds.
- Resources with no remaining valid consumers.

Before deleting, verify account, region, owner, and resource ID. Never delete by name prefix or wildcard without verifying the target set.

### 14.4. Cleanup Failure Is a Test Failure

Functional assertions may pass while resources remain alive incurring charges. Reports should record two outcomes:
- Functional assertions: PASS/FAIL.
- Cleanup/reconciliation: PASS/FAIL.

## 15. Test Matrix for Adapter and Provider Capabilities

An adapter may support multiple providers, regions, resource classes, and API versions. The test matrix must reflect **the combinations actually committed for support**.

### 15.1. Testing Matrix Dimensions

| Dimension | Example Values | Purpose |
|---|---|---|
| Provider | Cloud A, Cloud B, Kubernetes | Verify adapter implementations |
| Account class | Sandbox, shared integration | Policy/quota differences |
| Region | Permitted, disallowed regions | Capabilities and policies |
| Resource type | Small VM, sandbox DB, bucket | Resource-specific lifecycles |
| API/SDK version | Current, candidate | Compatibility |
| Identity | Valid, expired, read-only, restricted | AuthN/AuthZ |
| Network | Private endpoint, proxy, DNS failure | Connectivity |
| Operation | Create, get, list, update, delete | CRUD/lifecycle |
| Failure | `429`, `5xx`, timeout, partial success | Resilience |
| Concurrency | Single, bounded parallel, quota edge | Races/fairness |
| Consistency | Immediate, delayed visibility | Polling/reconciliation |
| Cleanup | Success, timeout, partial failure | Resource hygiene |

### 15.2. Risk-Based Test Selection

Full Cartesian products across every dimension are unnecessary. Use:
- Smoke matrix for one happy path per provider/resource class.
- Pairwise for interactions across regions, identities, resource types, and operations.
- Risk-based for quotas, IAM, destructive actions, and data retention.
- Negative matrix for permission denials, unsupported capabilities, and invalid inputs.
- Release matrix for candidate SDK/API versions.
- Nightly matrix for eventual consistency and bounded concurrency.

Critical interactions require explicit scenarios. Pairwise coverage does not guarantee catching defects triggered only when several conditions coincide.

### 15.3. Capability-Driven Test Selection

Adapters can expose a capability descriptor:
- Supported resource types.
- Supported regions.
- Supported API operations.
- Max size/class.
- Encryption modes.
- Network modes.
- Async/sync operation behavior.
- Idempotency support.
- Tag/label support.
- Delete/retention semantics.

The test harness reads capabilities and runs only matching scenarios. If a capability is declared as supported yet fails to test, that is a contract or environment bug. If a capability is unsupported, the adapter must return an explanatory `UnsupportedCapability` error.

### 15.4. Do Not Ignore Provider-Specific Behavior

A common interface simplifies the domain, but must not conceal critical differences. For example, provider A supports atomic resize while provider B requires recreation; provider A completes delete synchronously while provider B requires polling. The capability matrix and test evidence must reflect these differences.

## 16. CI/CD for Provider Integration Tests

### 16.1. Tiered Pipeline

~~~mermaid
flowchart TD
    PR["Adapter pull request"] --> Unit["Unit + fake adapter tests"]
    Unit --> Contract["SDK stub / HTTP contract tests"]
    Contract --> Static["Policy and config validation"]
    Static --> Sandbox["Provider sandbox smoke"]
    Sandbox --> Lifecycle["Create / describe / delete lifecycle"]
    Lifecycle --> Evidence["Collect logs, IDs, cost and cleanup evidence"]
    Evidence --> Gate["Compatibility and cleanup gates"]
    Gate --> Merge["Merge / release candidate"]
    Merge --> Nightly["Nightly matrix and resilience scenarios"]
~~~

### 16.2. Recommended Cadence

| Test Suite | Frequency | Rationale |
|---|---|---|
| Unit/fake | Every commit/PR | Fast, no provider dependency |
| SDK serialization/stub | Every PR | Catches request/response mapping bugs |
| Provider smoke | Critical PRs or bounded pre-merge | Verifies real API |
| Full lifecycle | Nightly or release candidate | Incurs cost and time |
| Region/capability matrix | Nightly/weekly | Broad coverage |
| Quota/concurrency | Scheduled with dedicated quota | Avoids disrupting other suites |
| Credential rotation/expiry | Scheduled | Verifies identity lifecycle |
| SDK upgrade | Release candidate | Detects behavior shifts |
| Cleanup reconciliation | After every run and scheduled | Finds orphaned resources |

### 16.3. PR Gates and Unstable Environments

Provider sandboxes can undergo maintenance or run out of temporary quota. Gates must distinguish:
- Adapter defects.
- Sandbox outages.
- Quota/capacity issues.
- Credential/policy misconfigurations.
- Test harness failures.

Do not turn every sandbox outage into an adapter failure, yet do not silently ignore failures either. Use required fast checks plus a bounded provider smoke test with clear retry/triage rules; release candidates must have recent provider test evidence within a defined freshness window.

### 16.4. Prevent CI Concurrency from Exceeding Quota

Use concurrency groups or lease controllers per provider account/region. Cap concurrent runs and total resource budgets. If no lease is available, queue the test instead of launching resources simultaneously and failing on quota.

### 16.5. CI Identities and Secrets

- Use workload identity/OIDC where supported by the provider.
- Separate roles for PR, nightly, cleanup, and release.
- Never grant production permissions to provider tests.
- Never print credentials into debug logs.
- Never embed secrets in generated artifacts.
- Record principal/role aliases and `testRunId` in evidence.
- Rotation must have an owner and emergency procedure.

## 17. Cost Guardrails and Controlling Sandbox Impact

Integration tests can provision billable resources. Cost must be treated as part of test design.

### 17.1. Cost Sources

| Resource/Meter | Cost Risk |
|---|---|
| VM/compute | Instances left running post-test |
| Managed database | Minimum billing periods, storage, and backups |
| Block/object storage | Volumes, snapshots, orphaned objects |
| NAT/egress | Data transfer and hourly gateway charges |
| Load balancer/IP | Resources lingering after delete workflows |
| Logs/metrics | Ingest and retention from test noise |
| Managed Kubernetes | Clusters/nodes/control planes |
| Secrets/KMS | Requests, keys, and rotation operations |
| Provider API | Per-rate/operation charges depending on service |

### 17.2. Budgets and Cost Attribution

Every test resource should carry owner, `testRunId`, cost center/budget tag, `createdAt`, `expiresAt`, provider account, and region. Dashboards should aggregate costs by suite, adapter, resource type, and test run.

If the provider does not support tags for every resource, store the mapping in the test inventory. Never let unowned resources get split evenly or vanish from cost reports.

### 17.3. Guardrails

- Max resources per run.
- Max concurrent runs per account/region.
- Max test duration.
- Max lifetime/TTL.
- Budget alerts and hard stops.
- Resource type allowlist.
- Region allowlist.
- Egress/network restrictions.
- Cleanup verification.
- Manual approval for special scenarios.

Budget alerts can lag; quotas and leases enforce runtime limits. Never rely solely on billing invoices to halt tests.

### 17.4. Optimizing Cost While Keeping Coverage

- Unit/fake tests cover broad logic.
- Reuse one sandbox resource for multiple sequential assertions if state resets safely.
- Reuse an ephemeral environment within one leased test run, but never share mutable data across test runs.
- Run expensive scenarios only when adapter/resource semantics change.
- Run region matrices on a schedule.
- Use TTLs and janitors.
- Track cost per successful provider test.

Never reuse expired or unowned resources just to save money.

## 18. Evidence, Logs, and Observability for Provider Tests

A test result is only useful if it is explainable and reproducible.

### 18.1. Minimum Test Evidence

Each run saves:
- `TestRunId` and CI workflow/run URL.
- Adapter source revision.
- SDK/API version.
- Provider/account alias and region.
- Capability snapshot.
- Principal/role alias.
- Resource IDs and operation IDs.
- Test scenario/fixture.
- Start/end timestamps.
- Provider request IDs.
- Normalized error category.
- Retry attempts/delays.
- Functional assertions.
- Cleanup/reconciliation result.
- Cost estimate or budget meter if available.

Never store access tokens, secrets, private keys, raw credential responses, or payloads containing PII.

### 18.2. Structured Logs

A log event might contain:
~~~json
{
  "timestamp": "2026-12-01T10:15:00Z",
  "testRunId": "run-7f32",
  "adapter": "database-provider",
  "operation": "CreateDatabase",
  "provider": "example-cloud",
  "region": "dev-region-a",
  "resourceRef": "sandbox-db-123",
  "providerRequestId": "req-provider-891",
  "attempt": 2,
  "durationMs": 820,
  "result": "THROTTLED",
  "errorCategory": "RATE_LIMITED"
}
~~~

This is an illustrative record. Resource IDs may be sensitive depending on the environment; apply access controls and retention.

### 18.3. Correlation

Maintain a correlation chain:
- Developer request ID.
- Platform operation ID.
- Adapter request ID.
- Provider request ID.
- `TestRunId`.
- Resource ID.

When a create times out, correlation helps determine whether the provider already created the resource. Without this chain, retries easily cause duplicates or misdirected cleanup.

### 18.4. Dashboards and Alerts

Track:
- Success rate by operation/provider/region.
- P50/P95 operation latency.
- `429`/`5xx`/timeout rates.
- Retry attempts per logical operation.
- Unknown provider states.
- Partial failures.
- Orphaned resources and cleanup age.
- Quota/capacity denials.
- Test cost by adapter/suite.
- Sandbox lease utilization.

Alert when cleanup fails, resources exceed TTL, error rates spike after an SDK upgrade, credentials near expiration, or provider smoke tests lack evidence within the release window. Alerts need owners and runbooks.

## 19. Testing Resilience and Recovery After Process Restarts

Adapters do not always run uninterrupted. Pods/workers can restart mid-operation. Tests must verify state is persisted durably and can resume.

### 19.1. Restart Scenarios

- Provider accepted create, adapter crashed before saving response.
- Operation ID saved, worker restarts before the next poll.
- Resource creation finished, platform state not yet updated.
- Delete accepted, adapter restarts before cleanup verification.
- Credential refresh fails mid-poll.
- Event callback arrives while consumer is restarting.

### 19.2. Recovery Behavior

1. Persist operation intent before side effects if required by architecture.
2. Use a stable idempotency key across retries.
3. Save provider operation/resource IDs as soon as received.
4. When uncertain if create succeeded, reconcile using idempotency key/provider metadata.
5. Continue polling within the deadline.
6. Never create a new resource merely because the prior response timed out.
7. Record operation state and cleanup obligations.
8. Enable operators to trace and remediate.

### 19.3. Exactly-Once Is Not an Assumption

Networks and provider APIs rarely offer end-to-end exactly-once guarantees. Design for at-least-once delivery and idempotent side effects where appropriate; use deduplication, idempotency keys, durable state, and reconciliation.

## 20. Provider Adapter Contracts and Compatibility Testing

### 20.1. Shared Adapter Contract Suite

A common contract suite can run against each adapter:
- Create valid spec.
- Reject invalid spec.
- Get created resource.
- List with pagination.
- Update supported property.
- Delete resource.
- Verify deleted state.
- Map provider errors.
- Respect idempotency.
- Preserve ownership tags.
- Enforce timeout and retry budgets.
- Report capabilities.

Each provider has extension tests for unique behaviors. Never force an adapter to fake a capability the provider does not support.

### 20.2. Golden Fixtures for Provider Responses

Store sanitized response fixtures:
- Create accepted.
- Resource ready.
- Resource pending.
- Resource failed.
- Quota exceeded.
- Throttled.
- Permission denied.
- Not found.
- Unknown enum/state.
- Partial operation.

Fixtures require a version/API source and sanitized fields. Never extract fixtures from production if they contain account IDs, user data, or secrets.

### 20.3. SDK/API Upgrades

When upgrading an SDK:
1. Review release notes and breaking changes.
2. Run unit/stub tests.
3. Diff serialized requests/responses.
4. Run provider smoke tests.
5. Run lifecycle and error mapping tests.
6. Verify retry defaults and timeouts.
7. Compare operation latency and retry counts.
8. Promote via canary or staged rollout.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Only mocking the SDK | Misses real IAM, quota, consistency | Provider sandbox tests |
| Using admin credentials | Tests pass, production role lacks permission | Least-privilege roles |
| Running the full suite in parallel | Exceeds quota and fights over resources | Lease/concurrency caps |
| Retrying every error | Throttling and duplicate resources | Error taxonomy + idempotency |
| Treating HTTP `202` as `READY` | Developers use unready resources | Poll state and data-plane smoke tests |
| Fetching only page 1 on `list` | Misses resources, incomplete cleanup | Pagination contract tests |
| Cleaning up only in `finally` | Killed runners leave resources behind | TTL janitor and reconciliation |
| Deleting by name prefix | Deletes wrong resources | Exact IDs + ownership verification |
| Treating emulators as sole proof | Misses IAM/region/provider semantics | Document coverage and sandbox evidence |
| Omitting provider request IDs | Hard to investigate timeouts/duplicates | Correlation chain |
| Testing quota by exhausting accounts | Disrupts other teams and costs money | Dedicated quota or simulator |
| Not testing restart/recovery | Orphaned operations after worker restarts | Durable operation/reconciliation tests |

## 22. KPIs for Adapter Quality

| KPI | Suggested Definition | Meaning |
|---|---|---|
| **Provider smoke pass rate** | Passing provider smoke scenarios / executed scenarios | Basic adapter compatibility |
| **Operation success rate** | Successful logical provider operations / valid operations | Reliability |
| **Create-to-ready latency P50/P95** | From create request to data-plane ready | Provisioning experience |
| **Retry amplification** | Provider API attempts / logical operations | Do retries create excess load? |
| **Throttling rate** | Throttled requests / provider API requests | Rate-limit/capacity pressure |
| **Quota denial rate** | Quota-rejected operations / valid requests | Sandbox sizing/quota |
| **Unknown state rate** | Unmapped provider states / observed states | Contract drift |
| **Partial failure rate** | Partially completed operations / total operations | Orchestration resilience |
| **Cleanup success rate** | Verified cleaned resources / resources needing cleanup | Resource hygiene |
| **Orphaned resource age** | Duration resources exist without valid owner/lease | Cost/risk exposure |
| **Credential refresh success** | Successful refreshes / refresh attempts | Identity reliability |
| **Cost per successful integration run** | Sandbox cost / successful provider test runs | Test efficiency |
| **Provider test flakiness** | Unstable scenario runs with identical inputs / executions | Test reliability |
| **Developer task completion** | Completed provisioning workflows / attempted workflows | Adapter value to DX |

### 22.1. Example Retry Amplification

In one test window:
- 100 logical operations.
- The adapter sends 145 provider API attempts due to polling and retries.

~~~text
API attempts per logical operation = 145 / 100 = 1.45
Retry/poll overhead = 45 extra attempts
~~~

This example combines polling and retries for illustration. Real dashboards should separate normal polling attempts from retry attempts; normal polling is not retry amplification.

### 22.2. Reading KPIs in Context

Group by provider, region, operation type, SDK version, account class, resource size, and test suite. Success rates can drop due to sandbox outages rather than adapter regressions. High cleanup rates paired with multi-hour deletion times still generate costs; watch cleanup latency and orphan age.

## 23. Runbook for Provider Integration Failures

### 23.1. Create Times Out and Resource Creation Is Uncertain

1. Retrieve `testRunId`, idempotency key, platform operation ID, and provider request ID.
2. Query provider operation/resource inventory in the right account/region.
3. Locate resources by exact tags/metadata and idempotency reference if supported by the provider.
4. If already created, reconcile platform state and continue polling.
5. If not created and retrying is safe, reuse the same idempotency key.
6. If indeterminate, halt automated retries and route the operation to the reconciliation queue.
7. Once ownership is established, clean up any excess duplicate resources.

Never issue a new create with a different key solely because the previous request timed out.

### 23.2. Increasing 429s or Throttling

1. Identify the API, account, region, and operation causing throttling.
2. Inspect `Retry-After`/provider error metadata.
3. Review concurrency, polling intervals, and retry amplification.
4. Reduce concurrency or queue according to provider budget.
5. Use backoff+jitter within a total deadline.
6. Never retry validation/authorization errors.
7. Monitor rates after adjustments.

### 23.3. Quota Exceeded

1. Identify the quota dimension and account/region scope.
2. Distinguish quota from capacity.
3. Inspect active resources and unreleased leases.
4. Run reconciliation for orphaned resources.
5. Reclaim resources belonging to expired test runs.
6. If higher quota is needed, request it via the owner/provider process.
7. Adjust test concurrency/budget after approval.

Never delete another team's resources to free up space.

### 23.4. Create Succeeds but Data Endpoint Is Unreachable

1. Verify provider operation state and resource describe output.
2. Inspect returned endpoint/port.
3. Check DNS, routes, and security groups/network policies.
4. Verify TLS hostname/certificate.
5. Verify workload identity/credential binding.
6. Run a smoke query/action with least privilege.
7. Classify control-plane readiness separately from data-plane readiness.
8. Clean up or retain the resource per runbook if unrecoverable.

### 23.5. Cleanup Fails to Complete

1. Verify exact resource IDs and `testRunId`.
2. Check dependent resources and retention settings.
3. Verify the cleanup identity's permissions.
4. Poll the delete operation within a bounded deadline.
5. Reconcile provider inventory.
6. Escalate if the resource remains billable/past TTL.
7. Log an incident and fix the janitor/adapter if recurring.

### 23.6. Sandbox Outage

1. Check provider status and health endpoints.
2. Verify credentials/network from the runner.
3. Run read-only smoke checks first.
4. Pause expensive/destructive tests.
5. Mark the suite as environment-blocked rather than blaming the adapter without evidence.
6. Re-run after provider recovery within the retry window.
7. Record the outage interval in test evidence.

## 24. Implementation Roadmap for Provider Adapter Testing

1. **Inventory adapters:** list providers, resource types, accounts/regions, owners, and critical workflows.
2. **Define port contracts:** create/get/list/update/delete, capabilities, states, errors, idempotency.
3. **Unit/fake suite:** test mapping, state machines, retry classification, and domain invariants.
4. **HTTP/SDK contract suite:** serialization, auth headers, pagination, error mapping, and SDK behavior.
5. **Sandbox environment contract:** account, region, quota, IAM, networking, TTL, budget, and cleanup.
6. **Harness/leases:** `testRunId`, unique resource tags, concurrency slots, and TTLs.
7. **Provider smoke:** create/describe/list/delete one small resource.
8. **Lifecycle/negative tests:** async states, permissions, unsupported capabilities, bounded quota/rate behavior.
9. **Recovery/cleanup:** restarts, timeouts, partial failures, janitors, and reconciliation.
10. **CI schedule:** fast PR checks, bounded sandbox smoke, nightly matrix, and release candidate suite.
11. **Observability/cost:** evidence, provider request IDs, cost attribution, cleanup dashboards.
12. **Release governance:** SDK/API compatibility, capability changes, runbooks, and owner sign-off.

### 24.1. A Useful MVP

An MVP can start with one adapter and one low-risk resource type:
- Unit tests for request/error mapping.
- Stub tests for `429`, timeout, `5xx`, and malformed responses.
- Least-privilege sandbox identity.
- Test lease with concurrency = 1.
- Create → describe → data-plane smoke → delete → verify cleanup.
- Idempotency test on create timeout.
- `TestRunId` tags and resource inventory.
- CI reports containing operation IDs, provider request IDs, and cleanup results.
- TTL janitor with alerts.

Once the MVP stabilizes, add quota boundaries, multi-region, parallelism, credential rotation, partial failures, and SDK upgrade matrices.

## 25. Case Study: Testing a Sandbox Database Provisioning Adapter

**Context:** The IDP has a Database Adapter connecting to a managed database provider. The Developer Portal calls the self-service API to create a workspace database. The sandbox account has one region, a maximum quota of two small databases, low rate limits, and a 60-minute TTL. The provider handles creates asynchronously; databases may appear in `list` with a delay. CI uses workload identity permitted to create/describe/delete databases in the sandbox.

Current state:
- Unit tests mock the provider SDK and pass.
- Integration tests occasionally create duplicate databases after timeouts.
- Some runs fail due to `429`.
- The cleanup job fetches only the first page of the `list` API.
- Resource deletion returns accepted yet remains active for several minutes.
- CI runs up to 10 parallel jobs.
- The adapter reports `READY` immediately upon create `202`.
- Database endpoints sometimes fail DNS resolution when the platform marks them `READY`.
- No cost attribution exists per test run.

### Practical Requirements

1. **Adapter contract:** describe create/get/list/delete, operation states, idempotency, and capabilities.
2. **Sandbox contract:** define quota, rate limit, region, TTL, identity, budget, and concurrency.
3. **Test layers:** select unit, stub, emulator, and real-provider tests for each behavior.
4. **Idempotency:** simulate a timeout after the provider accepted create; verify retries do not create a second database.
5. **Async lifecycle:** test `202`, polling, pending, ready, failed, and unknown states.
6. **Data plane:** verify DNS, TLS, credentials, and a smoke query before `READY`.
7. **Rate limits:** design backoff/jitter, max attempts, total deadline, and concurrency leases.
8. **Pagination:** test multiple pages, expired tokens, and cleaning up all run-owned resources.
9. **Delete:** distinguish accepted from completed and verify the resource disappears within the consistency deadline.
10. **Authorization:** prove the CI role cannot delete databases outside the test run.
11. **Cleanup recovery:** runner is killed mid-test; the TTL janitor detects and cleans up resources.
12. **Cost:** attach `testRunId`/cost center and calculate cost per successful run.
13. **CI:** throttle concurrency from 10 down to match quota, queuing when no lease is available.
14. **Observability:** design correlation from portal request to provider request/resource ID.
15. **KPIs:** select operation success, create-to-ready P95, retry amplification, cleanup success, and orphan age.

### Solution Guidance

With a quota of two databases and 10 CI jobs, do not let every job create resources in parallel. Use a lease controller/concurrency cap, potentially allowing at most one or two active databases per actual quota. Separate unit/stub tests running on every PR from the bounded provider sandbox suite.

On create timeouts, reuse the same idempotency key and locate the operation/resource via metadata; never send a new request with a different key. Upon receiving `202`, store the operation ID and poll. Report `READY` only after the provider state is reached and a data-plane smoke test succeeds from the target network. Handle `429` with `Retry-After`/backoff/jitter within the total deadline.

Cleanup must use exact resource IDs or full pagination, verify owner/`testRunId` before deletion, poll to completion, and reconcile. A TTL janitor acts as a safety net when runners crash. Evidence must attach cost attribution, operation IDs, and provider request IDs.

### Evaluation Criteria

| Criterion | Passing Standard |
|---|---|
| **Provider semantics** | Understands `202`, eventual consistency, and delete completion |
| **Idempotency** | Timeout retries do not create duplicates |
| **Quota/fairness** | Leases/concurrency stay within sandbox limits |
| **Data-plane readiness** | DNS/TLS/auth/smoke checks are verified |
| **Pagination/cleanup** | All run resources are reconciled |
| **Security** | Least privilege and exact ownership |
| **Resilience** | Bounded retries, restart recovery, and janitor |
| **Cost** | Attribution, TTL, and budget controls |
| **Evidence** | Correlation IDs, resource IDs, and reports |
| **DX** | Portal receives clear states, errors, and remediation |

## 26. Self-Check Questions

1. What boundary does a provider adapter represent in IDP architecture?
2. What do SDK-mocking unit tests prove, and what do they not prove?
3. How do fakes, emulators, and provider sandboxes differ?
4. Why must IAM and quotas be tested against a real provider?
5. What dimensions should a provider capability matrix cover?
6. How does quota differ from capacity, rate limit, and test budget?
7. Why does each provider test run need its own identity and resource ownership?
8. How does workload identity reduce credential risks?
9. How does control-plane `READY` differ from data-plane `READY`?
10. Why cannot HTTP `202` be mapped directly to `READY`?
11. How does eventual consistency affect create/list/delete tests?
12. When a create times out, how do you avoid creating duplicate resources?
13. When are retries safe, and when are they not?
14. How can retry amplification worsen a provider outage?
15. Why must concurrency be capped according to sandbox quota?
16. How can a pagination bug break cleanup?
17. How does delete accepted differ from delete completed?
18. Why is `finally`/teardown insufficient as a cleanup strategy?
19. How do test leases and TTL janitors complement each other?
20. How should partial failures between database creation and network binding be handled?
21. How do you safely test unknown provider states?
22. Why can default SDK retries conflict with an adapter's retry loop?
23. Which tests should run on every PR vs. nightly?
24. Which correlation IDs are needed in evidence to investigate provider timeouts?
25. Which KPI shows strong adapter reliability while cleanup still has issues?

## Reference Glossary

| Term | Meaning |
|---|---|
| **Provider adapter** | Component translating domain operations into API/provider-specific calls |
| **Provider port** | Interface the domain uses to request capabilities from providers |
| **Fake** | Simplified implementation replacing a provider to test logic |
| **Emulator** | Environment simulating a subset of API/provider behavior |
| **Sandbox** | Constrained account/project/provider environment designated for testing |
| **Capability matrix** | Table of capabilities and constraints by provider/region/resource |
| **Workload identity** | Identity used by a workload to obtain environment-scoped credentials |
| **Idempotency key** | Key ensuring retrying an operation produces no duplicate side effects |
| **Eventual consistency** | Data becomes consistent after a propagation window |
| **Rate limit** | Cap on request velocity |
| **Quota** | Allocated resource/usage limit |
| **Test lease** | Time-bounded permission to use a sandbox/test resource |
| **TestRunId** | Unique identifier for a single test execution |
| **Reconciliation** | Comparing platform state against provider resource inventory |
| **Retry amplification** | Extra provider requests generated by retries/polling |
| **Orphaned resource** | Resource remaining alive without a valid owner/lease |
| **Data-plane readiness** | Ability to actually connect to and use a resource |
| **Provider request ID** | Provider-issued ID for tracing an API call |
| **Compensating action** | Action offsetting a partially failed workflow |

## Conclusion

**Testing adapter integration with constrained provider environments** requires combining unit/fake tests, SDK/HTTP contract tests, emulators, and provider sandbox tests. Each layer serves a distinct purpose. Provider sandboxes verify semantics that mocks cannot prove: IAM, quotas, rate limits, regions, networking, eventual consistency, asynchronous lifecycles, and cleanup.

In an **Internal Developer Platform**, adapters must turn domain intent into traceable, idempotent provider operations that remain safe under failure. Test harnesses require least-privilege identities, capability matrices, test leases, resource tags, TTLs, budgets, cleanup janitors, and reconciliation. CI should stratify fast checks, bounded provider smoke tests, and scheduled matrices; evidence must trace from developer requests to provider request/resource IDs. Measuring **operation success, create-to-ready latency, retry amplification, cleanup success, orphan age, and cost per successful run** helps platform teams keep adapters reliable, contain sandbox impact, and deliver a predictable self-service experience.
