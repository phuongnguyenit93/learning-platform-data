# End-to-End Testing with an OSB-Compatible Platform

A service broker may pass unit tests yet still malfunction when registered with Cloud Foundry or an Open Service Broker API (OSB API)–compatible platform. Real-world bugs often live at boundaries between components: a catalog violates the schema, the platform sends a field differently from what the broker assumes, an async response lacks an operation ID, `last_operation` returns an inconsistent state, binding credentials are not delivered to the app, or deprovisioning leaves behind provider resources.

End-to-end (E2E) testing verifies real flows from the platform to the broker, from the broker to the backing service, and back. A complete scenario does more than check HTTP status codes; it proves the platform receives the right outcomes, the broker persists accurate state, and the provider actually creates, updates, binds, or revokes resources on demand.

In the `SPRING_CLOUD_SERVICE_BROKER` module, the objective is building an OSB API service broker with Spring Cloud supporting catalogs, service plans, provision, update, bind, unbind, deprovision, async processing, idempotency, and security. This lesson covers organizing the test environment, registering the broker with the platform, running real lifecycles, verifying outcomes across multiple layers, and cleaning up data afterward.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish unit tests, component/contract tests, integration tests, and end-to-end tests.
- Prepare an OSB-compatible platform, broker, provider sandbox, and isolated test data.
- Verify the catalog and register the broker with Cloud Foundry or an equivalent platform.
- Execute full provision, update, bind, fetch binding, unbind, and deprovision flows.
- Test both synchronous and asynchronous operations along with `last_operation` polling.
- Test idempotency, validation errors, timeouts, retries, and tenant permissions.
- Verify state across the platform, broker database, and backing service.
- Collect logs/metrics by correlation ID and safely clean up resources.

## 1. How Is End-to-End Testing Different from Handler Testing?

Unit tests typically call a class or service directly while mocking the provider. Integration tests verify multiple real components working together, such as the broker HTTP endpoints, database, and provider adapter. End-to-end tests drive requests through an OSB-compatible platform so the platform exercises the protocol just like a real consumer.

| Test Type | Scope | Question to Answer |
|---|---|---|
| Unit test | Single function/class, dependencies usually mocked | Are validation, mapping, and state transition logic accurate? |
| Component test | Single broker module or provider adapter | Do handlers and repositories collaborate properly? |
| Contract test | Requests/responses checked against OSB API and provider contracts | Do schemas, status codes, headers, and fields conform to the protocol? |
| Integration test | Broker + database + provider sandbox/fake server | Do transactions, credentials, and side effects work properly? |
| End-to-end test | OSB platform + broker + provider + consumer application | Can operators consume the service from the platform and does the app actually connect? |

Do not replace all other test layers with E2E. E2E is slower, environment-dependent, and harder to pinpoint failures in. Use unit/contract tests to catch bugs early, then run a selective E2E suite to confirm critical flows on a real platform.

### 1.1. What an E2E Test Must Prove

For a service instance, verify at least three perspectives:

1. **Platform:** the platform receives accurate responses, displays the service instance/binding in the right state, and allows applications to use it.
2. **Broker:** the broker persists instances, operations, bindings, revisions, and ownership accurately; OSB API responses remain consistent.
3. **Provider:** real resources were created/updated/deleted; credentials work and permissions match.

Merely checking `cf services` to see that an instance exists does not prove a database was created. Checking only that the database exists does not prove the platform recorded the operation as succeeded or that the app received credentials.

## 2. Test Environment Architecture

A minimal E2E environment consists of:

| Component | Role | Required Test Configuration |
|---|---|---|
| OSB-compatible platform | Consumer sending catalog/lifecycle requests to broker | Dedicated org/space or project; permissions to register brokers and create services. |
| Spring Cloud Service Broker | Implements the OSB API | Build under test, HTTPS endpoint, authentication, and logging. |
| Broker database | Stores instances, operations, bindings, and idempotency | Dedicated database, resettable per test run. |
| Provider sandbox | Provisions real or stateful simulated resources | Dedicated account/project/namespace, bounded quotas, and test API credentials. |
| Test application | Consumer receiving binding credentials | Lightweight app with a health endpoint and backing-service connection check. |
| Test runner | Initializes, orchestrates, and asserts scenarios | Records run IDs, resource IDs, and assertion outcomes. |

```mermaid
flowchart LR
    T[Test runner / Operator] -->|CLI or API| P[OSB-compatible platform]
    P -->|OSB API + auth| B[Spring Cloud Service Broker]
    B --> DB[(Broker database)]
    B -->|Provider API| S[Provider sandbox]
    P -->|Binding configuration| A[Test application]
    A -->|Credentials| S
    T -->|Assertions / cleanup| P
    T -->|Verify resource state| S
    T -->|Read operation/audit| DB
```

### 2.1. Separating Test Environments from Production

Never run E2E against production service instances, databases, namespaces, or credentials. A test may deprovision resources or intentionally send invalid parameters; targeting production by mistake can have severe consequences.

Maintain:

- Dedicated test platform foundation or org/space.
- Dedicated broker registration and database.
- Dedicated provider project/account/namespace with capped quotas.
- Least-privilege credentials scoped strictly to test resources.
- Test domains/routes receiving no live user traffic.
- TTL/cleanup policies for abandoned test resources.

Tag provider resources with a test run label, such as `e2e-run-2026-11-27-01`, if supported. Prefix instance/binding names so they are easy to locate and clean up.

### 2.2. Recording Versions and Configuration

Every E2E run should record:

- The OSB API version sent by the platform in `X-Broker-API-Version`.
- Broker application version and Spring Cloud Open Service Broker version.
- Platform/foundation and CLI versions.
- Service ID, plan ID, and catalog snapshot.
- Provider endpoint/region or sandbox identifier, without recording secrets.
- Test run ID, start time, and final outcome.

When a test fails on only one platform version, this metadata helps reproduce the issue and separate compatibility bugs from broker logic bugs.

## 3. Preparing the Broker Before Registration

Before connecting the platform to the broker, verify the broker starts cleanly and exposes stable endpoints.

Preparation checklist:

1. Configure the broker database and schema migrations.
2. Configure provider sandbox credentials via a secret manager or secure environment variables.
3. Enable HTTPS with a certificate trusted by the platform.
4. Configure platform authentication, such as HTTP Basic or mTLS as supported by the platform.
5. Verify `/v2/catalog` returns a valid response.
6. Confirm logs never record passwords, tokens, or raw credential responses.
7. Confirm health/readiness endpoints expose no internal details.
8. Ensure callback/egress connectivity to the provider sandbox works.

The broker must handle `X-Broker-API-Version` per supported OSB API versions. Do not rely solely on returning `200 OK`; verify the catalog has stable service/plan IDs, accurate capabilities, and valid response schemas.

## 4. Registering the Broker with the Platform

With Cloud Foundry, an operator can register a service broker using the CLI. Basic syntax:

```bash
cf create-service-broker e2e-broker broker-user broker-password https://broker-e2e.example.test
```

Where:

- `e2e-broker` is the broker registration name in Cloud Foundry.
- `broker-user` and `broker-password` are credentials the platform uses to call the broker.
- The URL is the broker endpoint reachable over HTTPS.

Never type production passwords or leave passwords in shell history. In automated environments, retrieve secrets from a secret store and mask command output per CI policy.

After registration, inspect the broker:

```bash
cf service-brokers
```

Grant orgs/spaces access to the service offering if the platform requires enabling access:

```bash
cf enable-service-access postgresql
```

The service name here must match `name` in the catalog. Some platforms or Cloud Foundry versions manage access differently; use the exact command/mechanism for your E2E environment.

### 4.1. Inspecting the Catalog from the Platform's Perspective

The platform calls `GET /v2/catalog` and uses the catalog to display offerings/plans. Verify:

- `service_id` and `plan_id` are stable IDs that do not change across broker restarts.
- `name`, `description`, and metadata fit the offering.
- `bindable` reflects actual binding capability.
- `plans` contains the exact plans supported by the broker.
- `requires` and `dashboard_client` appear only when appropriate.
- `instances_retrievable`, `bindings_retrievable`, `allow_context_updates`, and other capabilities reflect actual implementation.
- Unsupported fields/features are never falsely advertised.

Simplified catalog example:

```json
{
  "services": [
    {
      "id": "postgres-service-id",
      "name": "postgresql",
      "description": "PostgreSQL for test applications",
      "bindable": true,
      "plans": [
        {
          "id": "postgres-standard-plan-id",
          "name": "standard",
          "description": "Standard test plan"
        }
      ]
    }
  ]
}
```

IDs in the example are illustrative. In E2E, use real IDs from the broker's catalog and assert the platform displays the right services/plans.

### 4.2. Verifying Authentication

Send requests to the broker with both valid and invalid credentials. The platform must be able to access catalog/lifecycle endpoints per configured permissions; unauthenticated requests must be rejected. Do not verify authentication with only a catalog request, because mutation endpoints and polling endpoints must also enforce the right security policies.

## 5. End-to-End Provisioning Scenarios

Provisioning starts the service instance lifecycle. With Cloud Foundry, the basic CLI command is:

```bash
cf create-service postgresql standard orders-db-e2e
```

Cloud Controller calls the broker per the OSB API. The broker validates service/plan/parameters, provisions the resource at the provider, and returns a response.

### 5.1. Synchronous Provisioning

If the broker finishes within the request and the platform accepts synchronous handling, the success response is typically `201 Created`. E2E must verify:

1. The CLI/platform reports service creation succeeded.
2. `cf service orders-db-e2e` shows a ready status.
3. The broker database contains exactly one instance record linked to the platform instance ID.
4. The provider sandbox contains exactly one corresponding resource.
5. The resource carries accurate tenant/ownership/run ID labels.
6. No secrets were written to logs or unrelated responses.

### 5.2. Asynchronous Provisioning

If the request carries `accepts_incomplete=true` and the broker needs processing time, the broker returns `202 Accepted` optionally accompanied by `operation`. The platform then polls `last_operation`.

E2E must verify:

- The broker persists the operation before returning `202`.
- Response includes an operation ID if the implementation uses that field.
- `last_operation` returns `in progress` while the worker is running.
- `Retry-After` is reasonable if provided by the broker.
- When the provider completes, the operation transitions to `succeeded`.
- On permanent failure, the operation finishes as `failed` with a safe description.
- Polling does not trigger extra provider create calls.
- Instance state and provider state match the final operation.

`in progress`, `succeeded`, and `failed` are OSB API values; internal states such as `QUEUED`, `RUNNING`, `RETRY_WAIT`, or `RECONCILING` must map appropriately.

### 5.3. Verifying Provisioning Idempotency

Resend the exact same request/instance identity the way a platform retries—for instance, simulating a dropped response after the broker committed. The broker must not create a second database or instance record.

Verify:

- Same `instance_id` and same intent return consistent results.
- Same ID with conflicting parameters/service/plan is handled per contract, typically returning conflict.
- Provider resources are created only once or reconciled to a single resource.
- The existing operation is looked up accurately; never return another operation's state.

Do not launch two parallel requests on the same instance just to "try idempotency" if the broker lacks locking; run in a test environment that can observe and clean up outcomes.

## 6. Testing Updates

If a service/plan advertises update support, test update commands through the platform. With the Cloud Foundry CLI, syntax typically looks like:

```bash
cf update-service orders-db-e2e -p large
```

Parameter options depend on the CLI and service offering. Consult `cf help update-service` and the service's documentation in the test environment.

Scenarios should include:

1. Valid update within the same service, changing plans or supported parameters.
2. Invalid update, such as a non-existent plan or out-of-bounds parameters.
3. Update while the instance has another active operation.
4. Asynchronous update and polling `last_operation`.
5. Provider timeout after receiving the request; broker must reconcile before retrying.
6. Repeated update with identical intent; side effects are not applied twice.
7. Mid-flight update failure; verify the instance remains active, degraded, or needing reconciliation matching reality.

After updating, verify simultaneously:

- The platform displays the new plan/configuration or an appropriate error status.
- The broker saves the confirmed target revision and parameters.
- The provider actually has the updated configuration.
- Applications using the service stay operational if the update type promises zero downtime.

If the offering does not support updates, tests must confirm the platform/broker rejects updates properly rather than silently mutating resources.

## 7. Testing Binding and Credential Delivery

Binding proves applications can consume provisioned resources. With Cloud Foundry:

```bash
cf bind-service orders-api orders-db-e2e
cf restage orders-api
```

Cloud Controller sends a create-binding request to the broker. The broker generates credentials and returns the response; the platform injects the data into the application, typically via `VCAP_SERVICES`.

### 7.1. Verifying Binding Responses

Verify:

- Binding ID is unique and linked to the right instance.
- Response includes `credentials` matching the documented broker schema.
- `binding_existed`/response status matches a new vs. pre-existing binding per framework model.
- Binding carries the right consumer context and parameters.
- Credentials grant no excessive privileges beyond the app's needs.
- Broker persists the binding record and corresponding provider principal/permissions.

### 7.2. Verifying the Application Receives Credentials

The test app should expose a health check or internal endpoint returning only connection status—never credentials. After restaging, confirm the app reads the right binding and connects to the backing service.

Example CLI steps:

```bash
cf app orders-api
cf env orders-api
cf logs orders-api --recent
```

`cf env` can display secrets. Use it only in controlled environments; never store raw output in CI artifacts or tickets. Applications must never log full `VCAP_SERVICES`.

### 7.3. Repeated Bindings and Conflicting Bindings

Verify that retrying the same `binding_id`/intent creates no duplicate users or secrets. If the same binding ID arrives with differing parameters, the broker must detect the conflict instead of silently overwriting the old binding.

If the catalog advertises `bindings_retrievable: true`, test the fetch binding endpoint and confirm the response contains the right binding data per contract. If the capability is unadvertised, the platform should not assume fetch is supported.

## 8. Testing Unbind and Deprovision

Unbinding removes the binding relationship and credentials tied to a consumer; deprovisioning deletes the service instance and its underlying resources. The two operations must never be confused.

### 8.1. Unbind

```bash
cf unbind-service orders-api orders-db-e2e
cf restage orders-api
```

Verify:

- The platform no longer shows the binding on the app.
- The broker marks the binding revoked or deletes the record per retention policy.
- The binding's provider credential/principal is revoked if no longer used by any consumer.
- The service instance still exists.
- After restaging, the app no longer receives the old binding.
- Other bindings on the same service instance continue working.

### 8.2. Deprovision

```bash
cf delete-service orders-db-e2e
```

Cloud Controller calls deprovision per the OSB API. Verify:

- The platform shows the service instance has been deleted.
- The broker operation finishes as `succeeded` or an appropriate error state.
- The provider confirms the resource no longer exists.
- Remaining bindings are handled per policy; no unexpected active credentials remain.
- The broker retains enough tombstone/audit state to handle repeated requests if needed.
- Other tenants'/instances' resources are not deleted by mistake.

### 8.3. Repeated Deprovision

Re-send a deprovision request in a controlled scenario. The broker must handle it according to OSB API and provider semantics without dangerous side effects. If the provider returns `NotFound`, verify resource identity and desired state before treating the operation as complete.

## 9. Testing Catalog and Capabilities

The catalog is the contract telling the platform what a service can do. E2E tests should verify both catalog data and real behavior.

| Capability/Field | Verification |
|---|---|
| `bindable` | Platform allows binding only when the service/plan supports it. |
| `plans` | Platform displays the right plans; IDs do not shift unexpectedly. |
| `requires` | Capabilities like `syslog_drain`, `route_forwarding` are published matching handlers. |
| `instances_retrievable` | Published only when the fetch instance endpoint is properly implemented. |
| `bindings_retrievable` | Published only when the fetch binding endpoint is supported. |
| `allow_context_updates` | Enabled only when the broker handles context updates per contract. |
| `plan_updateable` | Enabled only when plan updates are supported per OSB semantics. |
| `maintenance_info` | Maintenance metadata reflects valid versions/descriptions when used. |

Never enable a capability merely to make the platform render an action button. A false capability can cause the platform to call unimplemented endpoints or create inconsistent state.

## 10. Testing Errors, Security, and Tenant Permissions

E2E suites need negative paths, not just happy paths.

| Scenario | Expected Outcome |
|---|---|
| Missing/invalid broker credentials | Request rejected; zero side effects. |
| Tenant unauthorized for instance | Cannot read or modify another tenant's resources. |
| Invalid `service_id`/`plan_id` | Appropriate protocol error; provider not called. |
| Parameters violate schema | Request rejected before side effects. |
| Provider returns `429`/`503` | Bounded retries, backoff, and `Retry-After` respected. |
| Provider times out after receiving command | Reconcile before retry; no duplicate resources created. |
| Worker restarts mid-operation | Operation resumes from durable state. |
| Platform sends repeated request | Idempotency returns consistent results. |
| Continuous `last_operation` polling | Triggers no new provider side effects. |
| Revoked credentials | Consumer can no longer connect with old secrets. |
| Unauthorized request | Audited; leaks no other tenant's data. |

Never include real secrets in test reports. For negative tests, inspect the HTTP response, broker audit logs, and provider state to prove the request was rejected before creating resources.

## 11. Verifying State Across All Three Layers

An E2E assertion should combine evidence from all three layers:

| Flow | Platform | Broker | Provider |
|---|---|---|---|
| Provision | Instance appears and is ready | Instance + operation accurate | Database/resource exists |
| Update | Platform shows new plan/config | Revision and operation accurate | Actual resource has new config |
| Bind | App receives binding | Binding record accurate | Principal/permissions work |
| Fetch binding | Platform retrieves data if capability enabled | Response mapping accurate | Credentials/resource remain valid |
| Unbind | Binding disappears from app | Binding revoked | Binding-specific credentials revoked |
| Deprovision | Instance disappears | Operation/tombstone accurate | Resource deleted |

If one layer cannot be queried directly, use a reliable proxy signal such as a provider audit API or a consumer health check. Never rely on a single `"success"` log line as proof of end-to-end state.

## 12. Designing Test Data and Cleanup

E2E tests create billable resources that can outlive an aborted test runner. Each test run should track its own resource inventory.

An internal test manifest might record:

```json
{
  "run_id": "e2e-2026-11-27-01",
  "platform_org": "broker-e2e-org",
  "platform_space": "lifecycle-tests",
  "service_instance_names": ["orders-db-e2e"],
  "application_names": ["orders-api-e2e"],
  "created_at": "2026-11-27T10:00:00Z",
  "cleanup_required": true
}
```

This is test orchestration metadata, not an OSB payload. You can include instance IDs, binding IDs, and provider resource IDs, but never store credentials.

### 12.1. Ordered Cleanup

1. Stop or scale down test applications if needed.
2. Unbind every created binding.
3. Verify dedicated credentials have been revoked.
4. Deprovision the service instance.
5. Verify the provider resource has been deleted.
6. Delete test apps, routes, and platform test data if no longer needed.
7. Retain sanitized test reports and audits; wipe sensitive secrets/test artifacts.

Never wipe the broker database before completing provider cleanup; deleting operation/instance records too early strips the broker of the information needed to revoke resources. On failed tests, cleanup should look up provider resources by run ID or ownership tags before deleting.

### 12.2. Cleanup Must Be Idempotent

A test runner may invoke cleanup multiple times. Each step must check whether the resource exists and belongs to the right run ID before deleting. Never delete resources solely by a broad prefix if that could collide with another user's data.

## 13. Automating E2E in CI/CD

Running full E2E on every commit is unnecessary. Tier your suites:

| When | Test Suite |
|---|---|
| Every commit | Fast unit, component, and contract tests. |
| Pull request or merge | Integration tests with database/fake providers and selected lifecycle tests. |
| Nightly or pre-release | E2E on a sandbox platform with a real provider sandbox. |
| OSB/Spring/platform version upgrade | Compatibility suite focused on catalog, request/response, async, and lifecycle. |

CI should:

- Provision platform/broker test environments reproducibly.
- Fetch credentials from a secret store, never storing them in the repository.
- Register the broker and enable service access.
- Run tests with a unique run ID.
- Collect sanitized logs/traces on failure.
- Always run cleanup as a final step, even when tests fail or time out.
- Report platform version, broker build, test cases, and any leftover resources.

If sharing a platform environment, avoid parallel tests targeting the same service instance ID or resource name. Use isolated namespaces/orgs/spaces per worker or test run.

## 14. Observability and Diagnostics When E2E Fails

A lifecycle request traverses the platform, broker, workers, and provider. Preserve correlation identifiers across them:

- Platform instance ID and binding ID.
- Broker operation ID.
- Provider request/resource ID.
- Test run ID and correlation ID.
- Verified tenant/org/space.

Metrics should track provision/update/bind/unbind/deprovision success rates, operation durations, poll counts, retry counts, provider latencies, stalled operations, and failed resource cleanups.

When a test fails, triage by failure point:

1. Platform never calls the broker: check registration, URL, TLS, authentication, and networking.
2. Broker receives the request but returns an error: check schema/version, validation, authorization, and catalog capabilities.
3. Broker returns `202` but never completes: check outbox, queue, workers, leases, and `last_operation`.
4. Broker reports success but provider lacks the resource: check the provider adapter and transaction boundaries.
5. Binding succeeds but app cannot connect: check credentials schema, environment injection, networking, and TLS.
6. Deprovision succeeds but resources remain: check provider delete semantics, async workers, and reconciliation.

Never log raw requests/responses containing credentials. Test reports should describe errors using standardized codes and correlation metadata without passwords or tokens.

## 15. Minimal E2E Matrix

| Group | Scenario | Key Assertions |
|---|---|---|
| Registration | Broker registration, auth, catalog | Platform reads catalog with accurate capabilities. |
| Provision | Synchronous success | Platform, broker, and provider all confirm the instance. |
| Provision | Asynchronous success | `202`, operation ID, polling, and terminal state accurate. |
| Provision | Repeated request | Creates no duplicate resources/instances. |
| Update | Success and failure | Revisions/provider state match operation outcome. |
| Binding | Create binding and app connect | Accurate credentials, app reaches provider. |
| Binding | Fetch when capability enabled | Fetch response matches binding. |
| Binding | Repeated/conflicting requests | Idempotency or conflict follows semantics. |
| Unbind | Revoke one binding | Corresponding binding/credentials revoked, instance remains. |
| Deprovision | Delete instance | Platform, broker, and provider reflect deletion. |
| Errors | Auth, validation, quota, provider 429/timeout | No bad side effects; proper retry/reconciliation. |
| Isolation | Tenant A accesses Tenant B instance | Request rejected, audit recorded. |
| Recovery | Broker/worker restart | Operation resumes or reconciles without duplicates. |
| Cleanup | Aborted mid-run test | Resources matching run ID found and safely reclaimed. |

## 16. Example End-to-End Test Scenario

A test run exercises a PostgreSQL offering from broker registration through deprovisioning:

1. Start the broker with a test database and provider sandbox.
2. Register the broker with the platform and verify the catalog lists `postgresql/standard`.
3. Create service instance `orders-db-e2e`.
4. Wait for the platform to report ready; verify the provider database and broker instance record.
5. Create app `orders-api-e2e` and bind it to `orders-db-e2e`.
6. Restage the app and run a health check executing a simple database query.
7. If the plan supports updates, apply a valid configuration change and verify provider state/revision.
8. Unbind the app; restage and confirm binding credentials are no longer injected.
9. Deprovision the service instance and verify the provider resource is deleted.
10. Save sanitized test reports and run a final verification cleanup.

Illustrative Cloud Foundry commands:

```bash
cf create-service postgresql standard orders-db-e2e
cf create-app orders-api-e2e
cf push orders-api-e2e -p ./test-app
cf bind-service orders-api-e2e orders-db-e2e
cf restage orders-api-e2e
cf app orders-api-e2e
cf unbind-service orders-api-e2e orders-db-e2e
cf restage orders-api-e2e
cf delete-service orders-db-e2e
cf delete orders-api-e2e -f
```

Push commands and flags depend on buildpacks, runtimes, and CLI versions. In a real pipeline, the test runner must await each command's completion and check errors before proceeding. Never run blind cleanup if resource names are not confirmed to belong to the current test run.

## 17. Common Testing Pitfalls

- **Testing the broker only directly via curl:** skips how the platform builds requests and processes responses.
- **Checking only HTTP 2xx:** fails to verify provider resources or application connectivity.
- **Skipping async tests:** operations can stall even when sync tests pass.
- **Polling triggering side effects:** `last_operation` stops being a read-only status endpoint.
- **Skipping duplicate request tests:** platform retries can spawn duplicate resources.
- **Using mocked providers for all E2E:** misses network, auth, quota, and real provider semantic differences.
- **Using production credentials:** tests can mutate or delete real resources.
- **Skipping fetch binding capability checks:** platforms might call unsupported endpoints.
- **Confusing unbind and deprovision:** tests accidentally delete service instances when intending only to remove a binding.
- **Skipping cleanup on test failure:** incurs costs and pollutes subsequent runs.
- **Omitting correlation IDs:** makes tracing requests across platform, broker, and provider difficult.
- **Archiving logs containing secrets:** test artifacts become credential leak sources.

## 18. Checklist Before Concluding E2E PASS

- [ ] Broker registered on the right test platform and authenticated successfully.
- [ ] Catalog, service IDs, plan IDs, and capabilities match implementation.
- [ ] Sync/async provisioning tested per offering capabilities.
- [ ] `last_operation` returns accurate states without side effects.
- [ ] Updates tested or properly rejected if unsupported.
- [ ] Binding generates valid credentials and consumer app connects successfully.
- [ ] Fetch binding tested when `bindings_retrievable` is enabled.
- [ ] Binding retries/conflicts handled idempotently.
- [ ] Unbinding never accidentally deprovisions the service instance.
- [ ] Deprovisioning deletes the exact provider resource.
- [ ] Negative tests verify authentication, authorization, and tenant isolation.
- [ ] Provider timeouts/retries/reconciliation and worker restarts are tested.
- [ ] Platform, broker database, and provider states align.
- [ ] Logs/traces/reports contain zero credentials.
- [ ] Cleanup is complete or any remaining resources are explicitly listed.
- [ ] Test reports record platform/broker/provider versions and the test run ID.

## Conclusion

End-to-end testing with an OSB-compatible platform verifies a service broker operates properly in real usage flows—from catalog and broker registration to provision, update, bind, unbind, and deprovision. A trustworthy E2E suite inspects platform responses, broker state, and real provider resources while covering async polling, idempotency, errors, security, and cleanup. When environments are isolated, test runs carry identifiers, credentials are protected, and outcomes are cross-checked across all three layers, teams catch protocol compatibility bugs early and reduce risk when deploying brokers to real platforms.
