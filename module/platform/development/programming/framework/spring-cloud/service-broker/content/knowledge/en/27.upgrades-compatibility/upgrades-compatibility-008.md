# Regression Testing, Phased Rollout, and Version Recovery Planning

Upgrading a service broker is more than swapping an image or bumping Spring libraries. The broker persists state for service instances, bindings, operations, and provider resources; meanwhile, platforms call the broker through the Open Service Broker API (OSB API) contract. A new version may work for fresh requests while breaking in-flight operations, misreading legacy data, changing the catalog incompatibly with the platform, or causing old and new workers to process the same message.

In the **SPRING_CLOUD_SERVICE_BROKER** module, upgrades must preserve multiple boundaries simultaneously: the OSB API, catalogs and plans, database schemas, message/outbox payloads, provider APIs, credentials, runtime configuration, and Cloud Foundry or Kubernetes behavior. Spring Cloud Open Service Broker (SCOSB) provides the service abstractions and communication models; the broker application is responsible for maintaining compatibility across deployed versions and business data.

This lesson explains how to plan regression testing, assess compatibility, execute rolling/canary/blue-green deployments, evolve databases via expand-contract, protect in-flight operations, decide between rollback and roll-forward, and rehearse recovery. The goal is to release incrementally while preserving provision, update, bind, unbind, deprovision, and operation polling.

## 1. Why Do Broker Upgrades Carry Unique Risks?

A typical web application can deploy a new version and check the home page. A broker also has external side effects: a request can create a database, provision a user, create a bucket, or delete a namespace. Those changes do not automatically vanish when the application is rolled back.

Example:

1. Broker version A receives a provision request and persists an operation.
2. Worker version A calls the provider to create a database.
3. The provider succeeds, but the response times out.
4. The broker is upgraded to version B.
5. Worker version B reads back the incomplete operation.
6. If B misinterprets the old payload or state, it may create a second database or mark the operation incorrectly.

Therefore, a safe upgrade must account for both state that existed before deployment and state created during rollout.

Primary risks:

- Platforms continue sending requests under an older OSB API version.
- The new catalog changes service IDs, plan IDs, or capabilities the platform uses.
- Database migrations are incompatible with old replicas still running.
- New workers cannot parse messages emitted by old versions.
- Old workers do not understand events emitted by new versions.
- In-flight operations get reprocessed or cannot continue.
- Provider APIs or credential formats change.
- Code rolls back while the database has changed in ways the old version cannot read backwards.
- Secret/key rotation causes old versions to lose the ability to decrypt data.
- Both versions run the same scheduled task or claim the same operation concurrently.

A deployment is only considered safe when the request path, worker path, data, and provider side effects all have compatibility plans.

## 2. Identify Compatibility Layers Before Planning

Break the upgrade scope into layers. Each layer needs its own test questions and rollback criteria.

| Layer | Components | Questions to answer |
|---|---|---|
| OSB contract | Endpoints, HTTP statuses, headers, requests/responses | Can the current platform keep calling successfully? |
| Catalog | Service IDs, plan IDs, capabilities, schemas | Do consumers and platforms understand the new catalog? |
| Database | Instances, bindings, operations, outbox, migrations | Can old and new code read/write the schema during rollout? |
| Message contract | Queue messages, events, outbox payloads | Can old and new workers process each other's payloads? |
| Provider adapter | Cloud/Kubernetes APIs, resource metadata | Can the new version continue managing old resources? |
| Security | Secret references, encryption keys, tokens, certificates | Can both versions read credentials during transition? |
| Runtime | JDK, Spring Boot, SCOSB, drivers, configuration | Are dependencies and runtime compatible? |
| Platform | Cloud Foundry, Kubernetes, ingress, health probes | Does the platform deploy, route, and monitor the broker properly? |

Build a change table for each release:

| Component | Current version | New version | Impact | Evidence |
|---|---|---|---|---|
| OSB API | Supported version | Keep or add | Request contract | Contract tests |
| Catalog | Current snapshot | New snapshot | Service/plan/capabilities | Catalog diff |
| Database | Schema N | Schema N+1 | Read/write compatibility | Migration tests |
| Outbox event | Schema 1 | Schema 1 or 2 | Worker compatibility | Consumer contract tests |
| Provider API | API version A | API version A/B | Resource operations | Provider contract tests |
| Spring/SCOSB | Current dependencies | New dependencies | Runtime and models | Integration tests |

Do not start a rollout without knowing which layers changed and which versions must coexist.

## 3. Classifying Compatible vs. Breaking Changes

A compatible change generally adds behavior older consumers can ignore. A breaking change prevents older consumers or older broker versions from functioning properly.

| Change | Typical assessment | Release approach |
|---|---|---|
| Adding an optional response field when clients ignore unknown fields | Usually compatible | Can release additively |
| Adding an optional request field with a safe default | Can be compatible | Test legacy clients and validation |
| Renaming a field or changing data type | Breaking | Transition phase or new API version |
| Removing an endpoint used by the platform | Breaking | Do not remove before verified retirement |
| Changing a service ID or plan ID | High impact | Retain old IDs for existing instances |
| Changing the meaning of an existing plan ID | Semantically breaking | Create a new plan ID |
| Enabling a new capability in the catalog | Can cause the platform to call a new endpoint | Implement and test the endpoint first |
| Disabling an active capability | Can impact platform/consumers | Planned deprecation and migration |
| Adding a nullable column | Usually compatible | Expand migration |
| Dropping/renaming a column immediately | Incompatible with old code | Expand-contract across multiple releases |
| Changing an unversioned event payload | High risk | Version or make additive changes |

Compatibility does not depend solely on syntax. A response can remain valid JSON yet break consumer applications by changing field semantics, quotas, or binding permissions.

Never reuse a service ID or plan ID for an offering with a different meaning. If substantial behavior changes are needed, create a new ID and keep a handling path for instances already provisioned under the old ID.

## 4. Keeping the OSB API Contract Stable

Platforms typically call the broker on OSB API endpoints and send the API version header. The broker must maintain its committed supported versions for as long as platforms require them.

Before upgrading:

- Record the API versions the broker currently supports.
- Inspect request headers from current platforms.
- Verify behavior when headers are missing or unsupported versions are sent per contract.
- Compare status codes, response bodies, and error bodies before and after.
- Test provision, update, deprovision, bind, unbind, and `last_operation` endpoints.
- Test retrieval endpoints if the catalog advertises the corresponding capabilities.
- Do not change operation semantics merely because Spring or SCOSB was upgraded.

Request example:

~~~http
PUT /v2/service_instances/instance-100?accepts_incomplete=true
Content-Type: application/json
X-Broker-API-Version: 2.17
~~~

Example contract test verifying headers and responses according to the version used by the platform:

~~~java
@Test
void provisionContractRemainsCompatible() {
    webTestClient.put()
            .uri("/v2/service_instances/instance-100?accepts_incomplete=true")
            .header("X-Broker-API-Version", "2.17")
            .bodyValue(provisionRequest())
            .exchange()
            .expectStatus().isAccepted()
            .expectBody()
            .jsonPath("$.operation").isNotEmpty();
}
~~~

This is an illustrative example; API versions, authentication, fixtures, and expected statuses must match the real contract. If provision completes synchronously in a fixture, the test should expect the corresponding synchronous response. Never force every request to return 202 just to simplify testing.

## 5. Checking Catalog and Plans Before Rollout

The catalog is the contract platforms use to discover services. Save catalog snapshots before and after the release and compare:

- Service IDs and plan IDs.
- Service names, descriptions, and metadata.
- `bindable` and `plan_updateable`.
- `instances_retrievable` and `bindings_retrievable`.
- `allow_context_updates` and optional capabilities.
- `requires` such as syslog drain, route forwarding, or volume mount.
- Parameter schemas for provision, update, and binding.
- Maintenance information and related plan attributes.

Catalog snapshot example:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "plan-standard",
          "name": "standard"
        }
      ]
    }
  ]
}
~~~

When a new release adds a capability, the corresponding endpoint and provider adapter must be ready before the platform sees that capability. For example, enable `bindings_retrievable` only after GET binding accurately reads secrets, checks permissions, and returns a contract-compliant response.

When retiring a plan, do not immediately delete logic handling old instances. The platform may disallow creating new instances on that plan, yet the broker must still manage existing instances, including bind, policy-permitted updates, and deprovision.

A useful rule: **the new catalog must never demand behavior the new code has not implemented, and the new code must continue understanding data from old instances**.

## 6. Business-Flow Regression Testing

The regression suite must verify both active behavior and bugs fixed in previous releases.

| Group | Flow to test | What to keep stable |
|---|---|---|
| Catalog | GET catalog | IDs, plans, and capabilities |
| Provision | Create new instance | Validation, state, provider mapping |
| Provision retry | Resend identical instance request | Idempotency, no duplicate resources |
| Update | Change parameters or plan | Policies and state transitions |
| Deprovision | Delete instance | Ownership and cleanup |
| Bind | Create credentials | Binding ID and secret reference |
| Get binding | Retrieve if supported | Authorization and response allowlist |
| Unbind | Revoke credentials | Does not affect other bindings |
| Async operation | Poll `last_operation` | Operation ID and states |
| Recovery | Worker restart/retry | Checkpoints and reconciliation |
| Security | Tenant isolation | No leaking secrets or other resources |
| Provider failure | Timeouts, throttling, 5xx | Retries and error classification |

Regression cases must run against data representative of prior versions, not solely newly created data. A passing test on a brand-new provision does not prove the new broker can read a service instance created three releases ago.

Every fixed production bug should have a regression test linked to its bug code or issue ID. Without a test, the same bug can return during the next refactor.

## 7. Testing Compatibility with Legacy Data and Instances

Build fixtures from schemas and data representative of previous versions:

- Instances in READY state.
- Instances currently PROVISIONING or UPDATING.
- Instances with operations waiting on the provider.
- ACTIVE bindings and REVOKED bindings.
- Secret references on older versions.
- Instances using plans closed to new requests.
- Operations written under older event payload versions.
- Provider resources with legacy metadata or labels.

Verify the new version:

1. Reads old records without dropping fields.
2. Accurately represents instance and binding states.
3. Continues in-flight operations.
4. Resolves the right provider resource ID.
5. Reads old secret versions while policy still permits.
6. Deprovisions old instances.
7. Does not automatically alter plans or permissions merely because new code has different defaults.

If data must be migrated, specify clearly which records are transformed, which remain untouched, and how to roll back. Migrations must be idempotent or carry version markers/tables so re-runs do not cause corrupt mutations.

## 8. Database Migrations Using the Expand-Contract Model

In rolling deployments, old and new versions run concurrently. Therefore, migrations must keep the schema compatible with both versions during the transition window.

The **expand-contract** model has three phases:

1. **Expand:** add new structures in a way that old code still runs.
2. **Migrate:** deploy code with compatible reads/writes, gradually migrate data, and verify.
3. **Contract:** drop old structures only after all replicas, workers, and jobs needing them have stopped using them.

Example changing a provider reference column:

~~~text
Release A:
  provider_resource_id

Release B - expand:
  provider_resource_id
  external_resource_ref

Release C - migrate:
  code writes both fields
  code reads external_resource_ref, falling back to old field
  backfill historical data

Release D - contract:
  code no longer reads old field
  verify every record has external_resource_ref
  drop provider_resource_id in a separate release
~~~

Never rename or drop a column in the same release that changes code. Old replicas may still access that column before rollout completes.

### Safe Migration Rules

- Migrations should add nullable columns or compatible defaults whenever possible.
- Avoid adding NOT NULL on large tables before backfilling and verifying.
- Separate heavy DDL from long transactions if the database requires it.
- Use locks or a migration job so multiple replicas do not run the same migration concurrently.
- Backfill in batches with rate limits and checkpoints.
- Verify converted record counts.
- Contract only after confirming no old code remains.
- Never edit a migration that has already run in production; create a new migration to adjust.

## 9. Compatibility with Operations, Outbox, and Queue Messages

The broker may be processing operations when a rollout begins. Old workers may receive new messages, new workers may receive old messages, and queues may redeliver messages after timeouts.

Payloads must be versioned:

~~~json
{
  "event_type": "ProvisionRequested",
  "event_version": 1,
  "event_id": "evt-100",
  "operation_id": "op-100",
  "instance_id": "instance-100",
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard"
}
~~~

Principles:

- Consumers ignore new fields if they do not affect behavior and the contract allows it.
- Never change the meaning of existing fields.
- New fields need defaults or migration logic for old messages.
- Event schemas have explicit versions.
- Producers must not emit new payload versions before every required consumer supports them.
- Dead-letter queues must retain enough payload to investigate without containing secrets.
- Worker retries of the same operation must keep the idempotency key stable.

If backward compatibility cannot be kept, deploy consumers supporting both old and new versions first; switch producers afterward; and finally drop old version support after the retention period and once queues have drained.

## 10. Protecting In-Flight Operations During Upgrades

Before rollout, pull operation counts by state:

- QUEUED.
- CLAIMED.
- IN_PROGRESS/PROVISIONING.
- WAITING_PROVIDER.
- RECONCILIATION_REQUIRED.
- SUCCEEDED or FAILED.

Queues do not necessarily have to drain completely, but you must know whether the new version can resume every state.

An appropriate workflow:

1. Pause accepting new operations if controlled maintenance is needed.
2. Let current workers finish or save checkpoints.
3. Instruct old workers to stop claiming new messages.
4. Deploy new workers that already support the old schema.
5. Allow new workers to pick up incomplete operations.
6. Monitor `last_operation` and provider state.
7. Shut down old workers only after their leases and tasks finish or safely expire.

Never kill a worker mid-provider-call without lease/reconciliation mechanisms. If a provider response is lost, the new worker must query the provider before retrying create/update/delete.

If API requests continue arriving during rollout, the operation store and outbox must be compatible with both versions.

## 11. Rolling Update Deployment

Rolling updates replace replicas gradually. On Kubernetes, Deployments can use `maxSurge` and `maxUnavailable` to control how many pods are added and how many may be unavailable during rollout.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: service-broker
  template:
    metadata:
      labels:
        app: service-broker
    spec:
      containers:
        - name: broker
          image: example/service-broker:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /livez
              port: http
~~~

This configuration illustrates a strategy for maintaining available replica count while replacing pods. Real values must consider cluster quotas, startup time, readiness, and database capacity for extra connections.

Rolling updates work well when:

- New and old code are compatible with the same schema.
- Queue payloads are compatible in both required directions.
- The provider adapter does not alter operation semantics.
- Multiple replicas can run concurrently without duplicating side effects.
- Readiness keeps new pods out of traffic until ready.
- Graceful shutdown gives old pods enough time to stop accepting requests and checkpoint workers.

If new code cannot run concurrently alongside old code, rolling updates are not a safe option for that release.

## 12. Canary Deployments and Blast-Radius Control

Canary deployments route a small slice of traffic to the new version before scaling out. For a broker, you can route a percentage of requests or a pilot platform/tenant group to the new version, depending on routing capabilities and data policies.

Workflow:

1. Deploy one replica or a canary deployment.
2. Check health and catalog.
3. Route test traffic or an internal consumer group.
4. Monitor OSB errors, latency, operation failures, and provider side effects.
5. Compare against the old version's baseline.
6. Expand traffic incrementally.
7. Halt rollout if error thresholds are exceeded or state drifts.

Do not monitor HTTP 5xx alone. A new version might return 2xx while recording the wrong plan, creating duplicate resources, or leaving operations stuck. Essential metrics:

- Error rate by endpoint and version.
- P95/P99 latency.
- Count of QUEUED/IN_PROGRESS operations and backlog age.
- Rate of FAILED/RECONCILIATION_REQUIRED operations.
- Provider AlreadyExists and timeouts.
- Outbox/queue backlog.
- Database pool exhaustion.
- Binding/revocation failure rate.
- Count of inconsistent instance states.

Canaries must use scoped test data and provider accounts. Never test destructive operations on production tenants without safeguards.

## 13. Blue-Green Deployment

Blue-green maintains two deployment environments:

- Blue is the currently serving version.
- Green is the new version deployed and verified before switching traffic.

Once green passes readiness and smoke tests, the router flips traffic to green. Blue can be kept briefly for rollback.

For a broker, watch out for:

- Both environments may access the same database.
- Never let both blue and green run breaking migrations.
- Never let two worker fleets claim operations concurrently without proper leases/locks.
- Never run scheduled reconciliation twice if the job is not idempotent.
- Never emit the same event twice from two concurrent outbox publishers.
- Never flip traffic before green understands current data and messages.

You can run workers on only one fleet at a time, or use distributed leases/consumer groups designed for multiple replicas. Switching HTTP traffic does not automatically transfer ownership of background jobs.

Blue-green helps when fast traffic switching is needed, yet it is not a full-system rollback if green has already mutated the database or created provider side effects.

## 14. Feature Flags for Risky Changes

Feature flags allow deploying new code while enabling new behavior incrementally. For a broker, flags can control:

- Using a new provider API adapter.
- Reading a new database field.
- Dual-writing during migration.
- Enabling a catalog capability once endpoints are ready.
- Shifting a tenant cohort to a new provider region.
- Enabling a new reconciliation workflow.
- Changing binding credential generation strategy.

Feature flags must have an owner, default, scope, and removal date. Do not leave old flags indefinitely because code-path complexity grows.

If a flag affects the catalog, remember the catalog is shared metadata for the platform. Never toggle capabilities per request if the platform consumes a single shared catalog without tenant isolation. When tenant-level rollout is needed, use separate broker registrations/catalogs or a platform-supported mechanism.

Flags do not replace schema compatibility. New code must remain safe even when the flag is OFF and the old version is still running.

## 15. Rollback Plans Must Account for Database and Provider State

Application rollback only reverts code/images to the previous version. It does not automatically:

- Undo database migrations.
- Delete created provider resources.
- Restore rotated credentials.
- Recall messages already published to queues.
- Reverse bindings issued to consumers.
- Revert operations that have already transitioned states.
- Refresh platform-side catalog caches.

Therefore, classify rollback feasibility:

| Layer | Rollback feasibility | Condition |
|---|---|---|
| Application image | Usually easy | Old code still runs on current schema |
| Configuration/feature flags | Usually easy | Old values remain valid |
| Database schema | Can be hard | Migration has a designed downgrade or schema stays compatible |
| Queue/event payload | Hard once new version is emitted | Old consumers can read payload or translator exists |
| Provider resources | Does not auto-rollback | Controlled compensation or retain resource |
| Credentials/keys | Depends on rotation | Old keys remain valid and recoverable |
| Catalog | May be cached by platform | Must check platform refresh and ID/plan semantics |

Never run downgrade SQL automatically just because a new deploy failed. If a migration added a column that old code ignores, you can roll back the application while keeping the expanded schema. If a migration dropped a column or performed lossy data conversions, rolling back code may fail to run.

## 16. When to Roll Back vs. When to Roll Forward?

**Rollback** fits when the new version causes severe errors, the old version remains compatible with the current schema and messages, and reverting loses no created side effects.

**Roll-forward** fits when a migration cannot be safely reversed, new events were already emitted, provider resources changed, or the old version cannot process new data. Fixing forward with a follow-up release is usually safer than forcing the system back to an earlier state.

Examples:

| Incident | Typically appropriate response |
|---|---|
| New HTTP handler returns 500; schema stays compatible | Roll back application |
| Readiness path misconfigured | Fix config or roll back deployment |
| Migration added nullable column; old code still runs | Can roll back application, keep schema |
| Migration already dropped a column old code needs | Roll forward or recover per data plan |
| New worker emitted event version 2 unreadable by old worker | Stop new producer, deploy compatible consumer; do not blindly roll back workers |
| Provider already created resources | Reconcile/adopt or run controlled compensation |
| Credentials rotated and old key revoked | Follow credential recovery process, not just image rollback |
| Catalog advertised a new plan already used by consumers | Retain management of those new instances or execute a migration plan |

Decisions must rest on operation, database, and provider evidence. Never roll back on instinct before knowing which side effects occurred.

## 17. Designing the Database to Support Rollback

The database must maintain compatibility for at least the window during which the old version could be restored.

Example renaming a field:

~~~text
Release 1:
  credentials_secret_ref

Release 2 - expand:
  credentials_secret_ref
  secret_reference

Release 3 - migrate:
  write both fields
  read secret_reference, fall back to credentials_secret_ref
  backfill old records

Release 4:
  all code switched to secret_reference
  verify no consumer reads old field

Release 5 - contract:
  drop credentials_secret_ref
~~~

If rolling back to Release 1 while Release 2 is running, Release 1 can still read the old field. This holds true only if Release 2 continues writing the old field until the rollback window ends.

Another strategy is a view or repository compatibility layer masking the schema transition. Whichever option you choose, test running the old code against the new schema in practice.

## 18. Managing Catalog and Plans During Rollback

Catalogs may be cached by platforms or polled periodically. After a deploy, platforms may continue using old metadata for a while; after a rollback, platforms may still hold new metadata.

Therefore:

- Never delete service IDs/plan IDs already assigned to existing instances.
- Never alter the meaning of published plan IDs.
- Never advertise a capability before its implementation is ready.
- Keep endpoints compatible during the window the platform may cache the catalog.
- When adding a new plan, the rolled-back old version must still handle instances of that plan, or rollout must be gated before consumers create new instances.
- When retiring a plan, continue supporting existing instance lifecycles per policy.
- Save each release's catalog snapshot for comparison and investigation.

If a platform created an instance with a new plan during canary, rolling back to code unaware of that plan can leave the instance impossible to update or deprovision. You may need to retain a compatibility handler or finish rolling forward instead of a full rollback.

## 19. Provider API and Credential Compatibility

Provider adapters are fragile when upgrading SDKs, changing API versions, or changing authentication methods.

Before upgrading:

- Check the provider API version currently in use.
- Check for new or retyped response fields.
- Check error codes and retry semantics.
- Check pagination, throttling, and timeouts.
- Check metadata/labels/tags used to locate existing resources.
- Check provider operation IDs and polling.
- Check credential formats, token audiences, and scopes.
- Keep the ability to read metadata written by prior versions.

Do not change the provider API version merely because a new SDK defaults to a newer version. Pin the API version where the provider supports it and test adapter contracts.

If secret formats change, use dual-read: read the new format first and fall back to the old format; dual-write during transition if needed. Drop old format support only after all secrets have migrated and backups/key recovery are verified.

## 20. Phased Rollout on Cloud Foundry and Kubernetes

Each platform has its own rollout mechanics, yet compatibility principles remain identical.

### Kubernetes

- Use a Deployment RollingUpdate with an accurate readiness probe.
- Control `maxSurge` and `maxUnavailable`.
- Use `startupProbe` for slow-starting applications.
- Use `preStop`/graceful shutdown to stop accepting requests and stop claiming jobs.
- Set `terminationGracePeriodSeconds` long enough for requests and checkpoints.
- Use a dedicated Job for migrations when needed.
- Separate worker deployments if API and worker rollouts should be independent.
- Use a canary controller or traffic routing when percentage-based traffic shifting is needed.

### Cloud Foundry

- Verify rolling deployment and health check behavior on your target platform.
- Verify new app instances pass health checks before routing traffic.
- Preserve compatibility with existing routes and service bindings.
- Use blue-green or a deployment plugin if appropriate for the environment.
- Never run two app fleets executing background jobs without coordination.
- Verify broker registrations and authentication do not change unintentionally.
- After rollout, verify the platform continues calling catalog and lifecycle endpoints.

Never assume a deploy command has identical semantics across every Cloud Foundry or Kubernetes version. Use manifests and release procedures tested on the target platform.

## 21. Canary Criteria and Rollout Halt Conditions

Set thresholds before deploying; avoid changing criteria after observing errors.

Example gate table:

| Metric | Proceed gate | Halt gate |
|---|---|---|
| Readiness | All canaries consistently ready | Pods/apps repeatedly unready |
| HTTP 5xx | Within baseline + allowed margin | Sudden spike or sustained elevation |
| OSB request latency | Within SLO | P95/P99 exceeds threshold |
| Provision failures | No abnormal increase | Unexplained spike in validation/provider errors |
| Stuck operations | No increase over baseline | Queue/operation age climbs continuously |
| Duplicate resources | Zero occurrences | Any duplicate or ownership mismatch |
| Database pool | Healthy headroom | Rising pending acquires/timeouts |
| Provider errors | Within budget | Throttling/timeouts exceed budget |
| Secret access | No unexpected denials | Widespread permission or decrypt errors |

Every gate must have a monitoring owner and concrete action. When halting a rollout, record the release ID, timestamp, metrics, and related operation IDs for investigation.

## 22. Step-by-Step Rollback Plan

A rollback runbook may include:

1. Halt canary expansion or rolling update.
2. Preserve logs, metrics, traces, and release artifacts.
3. Identify requests and operations that passed through the new version.
4. Check which version database migrations reached.
5. Check whether new event/outbox payloads were published.
6. Check whether provider resources and credentials changed.
7. Decide between image/config rollback and roll-forward.
8. If rolling back the image, confirm old code is compatible with current schema and messages.
9. Disable faulty feature flags if needed.
10. Route traffic back to the stable version.
11. Keep workers at a version capable of processing current operations.
12. Run reconciliation for operations with uncertain outcomes.
13. Verify catalog, provision, binding, and `last_operation`.
14. Communicate release state through the organization's operational channels.
15. Write a post-incident review and add regression tests.

Never delete queues, operations, or provider resources just to turn dashboards green. Preserve evidence and state so recovery can be accurate.

## 23. Backups and Data Recovery

Application rollback differs from database restore. Restore a backup only when data is corrupted or disaster recovery procedures require it.

Before release:

- Verify the latest backup and expected restore duration.
- Verify point-in-time recovery if supported by the database.
- Record migration versions and catalog snapshots.
- Ensure required encryption keys and secret versions remain accessible.
- Define RPO/RTO for broker state.
- Rehearse restores in an isolated environment.
- Reconcile the restored database against real provider resources before reopening traffic.

If restoring the database to a timestamp before a provider resource was created, the broker may lose the mapping while the resource still exists. Reconcile using ownership markers and provider IDs to reattach mappings. Never recreate a resource simply because the backup lacked its record.

## 24. Testing Upgrades and Rollbacks in CI/CD

A solid pipeline should include these stages:

~~~mermaid
flowchart TD
    A["Build candidate"] --> B["Unit and static checks"]
    B --> C["OSB contract and catalog diff"]
    C --> D["Database migration compatibility"]
    D --> E["Old/new worker message compatibility"]
    E --> F["Provider adapter contract"]
    F --> G["Regression on previous-version data"]
    G --> H["Deploy staging"]
    H --> I["Smoke and lifecycle tests"]
    I --> J["Rollback rehearsal"]
    J --> K["Canary production"]
    K --> L{"Release gates pass?"}
    L -->|Yes| M["Progressive rollout"]
    L -->|No| N["Stop rollout and rollback/roll-forward"]
    M --> O["Post-deploy verification"]
~~~

Required test types:

- Unit tests for validation, mapping, and state transitions.
- OSB contract tests for endpoints and API versions.
- Catalog snapshot/diff tests.
- Migration tests starting from the prior release's schema.
- Compatibility tests running old code on the new schema.
- Message compatibility tests between old and new workers.
- Integration tests with real databases and queues or Testcontainers.
- Provider contract tests with mock servers/sandboxes.
- Regression tests with legacy instance/binding/operation fixtures.
- Canary smoke tests for catalog and lifecycle.
- Rollback rehearsals in staging.
- Restore rehearsals when a release changes critical data.

A pipeline that only builds and runs unit tests does not prove rollback feasibility. You need evidence that the old version boots and reads the new schema in a production-like environment.

## 25. Example Catalog Snapshot Check in Spring

Use `WebTestClient` to fetch the catalog and assert key properties. Example:

~~~java
@SpringBootTest
@AutoConfigureWebTestClient
class CatalogCompatibilityTest {

    @Autowired
    WebTestClient client;

    @Test
    void existingServiceAndPlanIdsRemainAvailable() {
        client.get()
                .uri("/v2/catalog")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.services[?(@.id == 'svc-postgresql')].id")
                    .isNotEmpty()
                .jsonPath("$.services[?(@.id == 'svc-postgresql')].plans[?(@.id == 'plan-standard')].id")
                    .isNotEmpty();
    }
}
~~~

This is an illustrative example. In real tests, fixtures and service IDs/plan IDs must come from the broker's contract. You can deserialize the catalog into a model and compare by ID to avoid array-order sensitivity. Snapshot tests should permit intentional reviewed changes while catching accidental deletion of capabilities or plans.

## 26. Example Backward-Compatible Migration Check

A migration test should start from the old schema and old data:

1. Initialize the database at schema N.
2. Seed instance, binding, and operation fixtures from the previous release.
3. Run migrations up to schema N+1.
4. Boot the new application version and verify reads/writes.
5. Stop the new application.
6. Boot the old application version against schema N+1.
7. Verify legacy flows still work.
8. Run backfills if any and verify data.
9. Test contract migrations only in a separate test once old code is gone.

Not every release needs the full matrix on every commit. However, releases containing schema changes must have migration and rollback compatibility evidence before production rollout.

## 27. Example Checking an In-Flight Operation Across a New Version

Create an operation fixture from an old release:

~~~json
{
  "operation_id": "provision-op-legacy",
  "instance_id": "instance-legacy",
  "operation_type": "PROVISION",
  "state": "WAITING_PROVIDER",
  "provider_operation_id": "provider-op-77",
  "event_version": 1
}
~~~

After deploying the candidate:

- New workers must read the old record and event version.
- The provider adapter must query the old provider operation ID.
- Workers must not send a new create if the resource already exists.
- The operation continues polling or reconciliation.
- When the provider confirms completion, the broker persists resource mapping and state.
- `last_operation` returns the accurate outcome to the platform.

This test is especially critical when upgrading workers, Reactor, queue clients, or provider SDKs.

## 28. Common Mistakes

**Testing the new version only on an empty database.** This misses legacy instances, bindings, and operations. Use fixtures from prior releases.

**Dropping/renaming columns in the same deploy as new code.** Old replicas may still be running and require those fields. Use expand-contract.

**Changing plan IDs without retaining old instances.** The broker may lose the ability to update or deprovision existing instances.

**Enabling capabilities before endpoints are ready.** Platforms may call them immediately after refreshing the catalog.

**Rolling back images without checking queue payloads.** Old workers may fail to read new events.

**Running blue and green workers concurrently without coordination.** A single operation can be processed twice.

**Treating rollback as undoing provider side effects.** Databases and cloud resources do not share the same transaction.

**Restoring a database without reconciling the provider.** Resources may still exist while mappings are gone.

**Rotating keys without maintaining compatibility.** Old versions may lose access to new secrets or old keys may be revoked.

**Skipping canary gates.** Rollouts keep advancing even as operation failures and queue backlogs climb.

**Never rehearsing rollback.** A runbook may look solid on paper yet fail in execution.

## 29. Release Checklist

### Before Rollout

- Release version, commit, and image digest recorded.
- OSB API contract and catalog snapshot compared.
- Old service IDs and plan IDs still handled.
- New capabilities advertised only after implementation is ready.
- Regression tests passed on legacy data fixtures.
- Database migrations follow expand-contract.
- Old code runs against the expanded schema.
- Old and new workers are compatible with event payloads during transition.
- In-flight operations have checkpoints and recovery.
- Provider adapters and credential formats tested.
- Backups and restore points verified.
- Rollback/roll-forward decision tree and owners defined.
- Canary gates and halt thresholds agreed.

### During Rollout

- Monitor readiness, liveness, and startup.
- Verify the catalog endpoint.
- Monitor 5xx errors, latency, and OSB error responses.
- Monitor provision/update/bind/unbind/deprovision.
- Monitor operation age, retries, and reconciliation.
- Monitor provider timeouts/AlreadyExists.
- Monitor database pools and queue backlogs.
- Prevent two worker fleets from processing duplicates.
- Halt rollout if any critical gate fails.

### After Rollout

- Verify every replica runs the intended version.
- Verify catalog snapshots and platform refresh.
- Verify pre- and post-deploy operations progress normally.
- Verify legacy instances and bindings still work.
- Verify provider resource mappings.
- Verify secret access and auditing.
- Archive release evidence, migration versions, and test reports.
- Retain old schema structures through the rollback window.
- Contract/drop legacy structures only in a separate release once dependencies end.

## Conclusion

Regression testing, phased rollout, and recovery planning must be designed together. A service broker must maintain compatibility across the OSB API, catalogs, plans, databases, message payloads, provider resources, and credentials for as long as old and new versions coexist. Use contract tests and catalog diffs to protect the platform interface, expand-contract to protect the database, versioned events to protect workers, and rolling/canary/blue-green strategies with proper readiness and release gates. Application rollback does not reverse provider side effects or destructive migrations; once data state has moved forward, roll-forward and reconciliation may be safer. A release is ready only when regression evidence, data transition plans, halt criteria, rollback/roll-forward options, and post-deploy verification are all in place.

## References

- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — catalog and service instance/binding lifecycle contract.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — broker models and service abstractions.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — RollingUpdate, rollout status, and deployment rollback.
- [Kubernetes Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — startup, readiness, and liveness.
- [Cloud Foundry — App Manifest](https://docs.cloudfoundry.org/devguide/deploy-apps/manifest-attributes.html) — application configuration and deployment attributes.
- [Martin Fowler — Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html) — incremental system migration.
- [Martin Fowler — Feature Toggles](https://martinfowler.com/articles/feature-toggles.html) — managing feature flags.
- [Flyway Documentation](https://documentation.red-gate.com/flyway) — managing and versioning database migrations.
- [Liquibase Documentation](https://docs.liquibase.com/) — migrations and schema change management.
- [Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html) — coordinating database transactions and message publication.
- [Testcontainers for Java](https://java.testcontainers.org/) — integration testing with databases and message brokers.
