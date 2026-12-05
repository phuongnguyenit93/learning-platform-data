# `maintenance_info` and Protocol-Version-Dependent Maintenance Requests

## Context

A service broker following the Open Service Broker API (OSB API) publishes services and service plans in its catalog. A plan describes a service tier that a Platform can provision for users, such as a standard database, a high-performance database, or a cache cluster of fixed capacity. After an instance is provisioned, the provider may need to release a new maintenance update: OS updates, vulnerability patches, engine version upgrades, or operational configuration changes.

The OSB API includes a `maintenance_info` field on the service plan object so the broker can publish the currently available maintenance version. The Platform can use that information to detect instances running an older maintenance version and orchestrate updates. When sending an update request, the Platform can provide the prior maintenance info in `previous_values`, helping the broker identify the state the instance is currently in.

This feature involves two independent version types:

- **The plan's maintenance version** in `maintenance_info.version`, describing the software or service configuration version currently offered by the broker.
- **The OSB API protocol version** in the `X-Broker-API-Version` header, describing the HTTP contract the Platform uses to call the broker.

The broker must handle both consistently. `maintenance_info.version` does not replace `X-Broker-API-Version`; one is a service version, while the other is the integration protocol version.

## 1. `maintenance_info` in Service Plans

`maintenance_info` is an optional metadata object inside a catalog service plan. When a broker provides maintenance information, this object describes the current maintenance version and may include an operator-friendly description.

Key attributes:

| Attribute | Meaning | Notes |
|---|---|---|
| `version` | Identifier of the plan's maintenance version | Key field for the Platform to detect a new maintenance release |
| `description` | Short description of the maintenance release's contents or purpose | Used for display or operator support; must not contain secrets |

Simplified catalog response example:

~~~json
{
  "services": [
    {
      "id": "postgres-service",
      "name": "postgres",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "postgres-standard",
          "name": "standard",
          "description": "PostgreSQL database for general workloads",
          "free": false,
          "maintenance_info": {
            "version": "14.8.2",
            "description": "Security and reliability maintenance release"
          }
        }
      ]
    }
  ]
}
~~~

In the example, `14.8.2` is the maintenance version published by the broker for the `postgres-standard` plan. It can represent an engine version, an image release, or a broker-managed maintenance version identifier. Its specific meaning must remain consistent across the entire lifecycle of the plan.

If the broker has no maintenance info to publish, do not fabricate a dummy value. You can omit `maintenance_info` per the OSB API schema the broker implements. When the field is published, `version` must hold a valid value per the contract; `description` can be used to explain the change.

### Rules for Managing Maintenance Versions

A `maintenance_info.version` value should uniquely identify a meaningful maintenance release. When a new release must be rolled out to running instances, the broker updates the value in the catalog. Use a clear, ordered versioning convention compliant with the format supported by the OSB API version in use; Semantic Versioning is an intuitive choice when releases follow a major/minor/patch structure.

Example change progression:

| Stage | `maintenance_info.version` | Description |
|---|---|---|
| Initial | `14.8.1` | Currently deployed engine and image release |
| Patch available | `14.8.2` | Security patches and certificate renewal |
| Compatible upgrade | `14.9.0` | Additional patches and updated default settings |

Do not change `version` merely because the description text was reworded or the catalog was redeployed. Conversely, when maintenance contents actually change and the broker wants the Platform to recognize a new release, increment the version according to the agreed convention. Avoid reusing an old version for different contents because the Platform might fail to detect the new release.

`description` should be short, meaningful to operators, and must not disclose sensitive details such as unpatched CVEs, internal addresses, credentials, or secret configuration data. If detailed notes are needed, use a change management system or access-controlled release notes.

## 2. How Does the Platform Detect a New Maintenance Release?

The Platform reads the catalog from `GET /v2/catalog`. When the catalog refreshes, the Platform can compare each plan's `maintenance_info.version` with the maintenance version it recorded for provisioned instances. If the plan's version is newer than the version the instance is running, the Platform can flag the instance as having maintenance available.

High-level flow:

~~~mermaid
sequenceDiagram
    participant B as Service Broker
    participant P as Platform
    participant O as Operator
    participant S as Service Instance

    B-->>P: GET /v2/catalog (new maintenance_info.version)
    P->>P: Compare plan version with instance
    P-->>O: Notify maintenance available
    O->>P: Request instance update
    P->>B: PATCH /v2/service_instances/{id}
    Note over P,B: previous_values.maintenance_info contains the prior version
    B->>S: Orchestrate update per broker policy
    S-->>B: Maintenance result
    B-->>P: 200 OK or 202 Accepted
~~~

The catalog only advertises the version status and plan capabilities. Whether the Platform automatically notifies users, asks for confirmation, or schedules maintenance depends on the platform and operational policy. The broker should not assume that updating the catalog automatically upgrades all instances right away.

For the broker, publishing a new version means a maintenance release is available to apply. It does not mean every instance has already been updated. The broker must store each instance's actual version and update that value after the maintenance operation succeeds.

## 3. `previous_values.maintenance_info` in Update Requests

When the Platform calls the service instance update endpoint, `previous_values` can carry pre-update state information. For maintenance, the Platform can send `previous_values.maintenance_info` to tell the broker which maintenance version the Platform recorded on the instance prior to the operation.

Request example:

~~~http
PATCH /v2/service_instances/db-instance-42?accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgres-service",
  "plan_id": "postgres-standard",
  "previous_values": {
    "service_id": "postgres-service",
    "plan_id": "postgres-standard",
    "organization_id": "org-123",
    "space_id": "space-456",
    "maintenance_info": {
      "version": "14.8.1",
      "description": "Previous maintenance release"
    }
  },
  "parameters": {}
}
~~~

This illustrates a same-plan update flow to apply a maintenance release. `previous_values.maintenance_info.version` is the prior version sent by the Platform; it is not the target version. The broker determines the target version from its current catalog state and maintenance policy.

The broker should perform the following steps:

1. Authenticate the request and validate the OSB API version.
2. Load the instance by `instance_id` along with tenant/platform scope; verify ownership.
3. Read the current service and plan from the broker's catalog model.
4. Reconcile `previous_values.maintenance_info` against the version stored by the broker for the instance.
5. Determine the target maintenance release currently published and applicable to the instance.
6. Check compatibility conditions, maintenance windows, backups, quotas, and downtime policies.
7. Create an operation and orchestrate synchronous or asynchronous updating.
8. Record the new maintenance version on the instance only after the update process succeeds.

`previous_values` describes prior state, not the sole authoritative data source. The broker must cross-check against its internal instance record to detect stale requests, retries, or out-of-sync data. Never trust the caller-supplied version alone to conclude that an instance is already running a given release.

## 4. Distinguishing Maintenance Updates from Plan Updates

A service instance can be updated for several reasons: switching plans, changing configuration parameters, or applying a new maintenance release within the same plan. These cases share the update endpoint yet carry different business meanings.

| Case | `plan_id` | `maintenance_info.version` | Goal |
|---|---|---|---|
| Plan change | May change | May change per target plan | Move instance to a different service tier |
| Parameter change | Usually unchanged | Usually unchanged | Modify instance configuration |
| Same-plan maintenance | Unchanged | Moves from old version to new version | Patch bugs or upgrade operational components |

The `plan_updateable` attribute in the catalog describes plan update support under the OSB API contract. It is not a maintenance version and should not be used to store an instance's maintenance state. When designing the broker, separate plan-change policy from maintenance-release application policy, even if both flow through the same service update.

For example, instance `db-instance-42` is on plan `postgres-standard`, maintenance version `14.8.1`. The broker publishes `14.8.2`. When the Platform requests maintenance, `plan_id` remains `postgres-standard`; the broker takes a backup, upgrades the image or engine, runs post-upgrade checks, and then records the new version `14.8.2`. This is not a switch to the `postgres-premium` plan.

## 5. OSB API Protocol Version Requirements

Not every Platform understands every field or behavior introduced across OSB API minor versions. Therefore, the broker must identify which protocol features it uses and the minimum version required by each feature.

The `X-Broker-API-Version` header indicates which API version the Platform is using. The broker must read and validate this header on OSB API requests before invoking business services. When implementing a feature that depends on a newer minor version, policy must verify the Platform declares a sufficiently recent version per the corresponding OSB API specification.

Important rules:

- Do not infer the OSB API version from the Spring Boot version or the `spring-cloud-open-service-broker` dependency version.
- Do not compare `maintenance_info.version` with `X-Broker-API-Version`; the two values belong to different semantic domains.
- Do not force the Platform to use an exact minor version if the request remains compatible with the contract implemented by the broker.
- Set a minimum version only when the broker truly requires a field or protocol behavior introduced in that version.
- Validate the version before persisting operations, updating instances, or calling providers.

### Determining the Minimum API Version

Each feature used should have an entry in an internal compatibility matrix:

| Feature | Contract Source | How to Verify |
|---|---|---|
| `maintenance_info` in catalog plan | OSB API catalog schema | Identify the first minor version defining the field and the schema supported by the broker version |
| `previous_values.maintenance_info` in update request | Service instance update schema | Identify the first minor version allowing the Platform to send this data |
| Async update and `last_operation` | Async operation contract | Verify the Platform accepts incomplete operations and the broker implements polling |
| Other additional fields or behaviors | Corresponding section of the OSB API specification | Explicitly document the minimum version and affected endpoints |

Minimum version values must be taken from the official OSB API revision chosen as the project's baseline. Do not guess version milestones from Java library version numbers. When upgrading libraries, check release notes and schemas to verify actual protocol capabilities.

If a request lacks `X-Broker-API-Version` or has a malformed value, the broker may return `400 Bad Request` per the contract. If the request is well-formed yet the Platform uses a version lower than the minimum required for a feature the broker needs, the broker may return `412 Precondition Failed` with an upgrade-required message. The response should help Platform operators identify the required version.

Version error example:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{
  "error": "UnsupportedApiVersion",
  "description": "This maintenance workflow requires a newer OSB API version. Upgrade the Platform API version and retry."
}
~~~

`UnsupportedApiVersion` is an illustrative error code defined by the broker. In production usage, the description should state the exact minimum version verified from the contract the broker implements.

### Feature-Based Version Checking

The broker can organize policy centrally instead of scattering header comparisons across individual services:

~~~java
record OsbApiVersion(int major, int minor)
        implements Comparable<OsbApiVersion> {

    @Override
    public int compareTo(OsbApiVersion other) {
        int majorResult = Integer.compare(major, other.major);
        return majorResult != 0
                ? majorResult
                : Integer.compare(minor, other.minor);
    }
}

enum OsbFeature {
    MAINTENANCE_INFO_IN_CATALOG,
    MAINTENANCE_INFO_IN_PREVIOUS_VALUES,
    ASYNC_UPDATE
}

void requireFeatureVersion(
        OsbApiVersion platformVersion,
        OsbApiVersion minimumVersion) {
    if (platformVersion.compareTo(minimumVersion) < 0) {
        throw new UnsupportedApiVersionException(minimumVersion);
    }
}
~~~

This is modeling code, not built-in classes from Spring Cloud Open Service Broker. The `OsbFeature` enum ties version requirements to features; `minimumVersion` values must come from the chosen OSB API specification. A real parser must validate `MAJOR.MINOR` syntax, integer bounds, and handle major versions separately.

## 6. Designing Maintenance Data in the Broker

To process updates reliably, the broker should store both the maintenance version currently published in the catalog and the actual version applied to each instance.

A simplified data model:

~~~text
ServicePlan
  serviceId
  planId
  maintenanceVersion
  maintenanceDescription

ServiceInstance
  platformInstanceId
  instanceId
  serviceId
  planId
  appliedMaintenanceVersion
  lifecycleState
  currentOperationId

ServiceOperation
  operationId
  instanceId
  operationType
  sourceMaintenanceVersion
  targetMaintenanceVersion
  state
  startedAt
  completedAt
  errorCode
~~~

`ServicePlan.maintenanceVersion` is the version the broker publishes in the catalog. `ServiceInstance.appliedMaintenanceVersion` is the version successfully applied to the instance. `ServiceOperation` stores source, target, and progress to support retries, polling, and auditing.

Do not update `appliedMaintenanceVersion` immediately upon receiving the request. If the broker records the new version before the provider finishes upgrading, both the Platform and broker may believe the instance has been maintained while the underlying resource remains on the old version. Update this field only after all mandatory steps finish and the outcome is verified.

### Legacy Instances Without a Maintenance Version

When introducing `maintenance_info` into a running broker, many instances may have been created before the broker tracked maintenance versions. A null value then means unknown or unrecorded, not necessarily `0.0.0`.

The broker needs a transition policy:

- Reconcile against provider data or stored metadata to determine the actual version.
- If it cannot be determined, mark the state as `UNKNOWN` or reconciliation-needed.
- Apply a maintenance update only after establishing a safe starting point.
- Optionally run a dedicated metadata sync pass if no resource changes are required.
- Write audit logs capturing the data source and reconciliation outcome.

Do not automatically assume every instance missing a version is running the oldest version. That could cause the broker to rerun unnecessary migrations or skip critical preparation steps.

## 7. Synchronous and Asynchronous Maintenance Workflows

A maintenance release may require restarts, backups, data migrations, or rolling updates. If the task completes quickly within request timeouts, the broker can process it synchronously. If the work takes longer, the broker should use an asynchronous operation when the Platform allows it.

### Synchronous Flow

1. Receive the update request and validate the API version.
2. Check authorization, instance state, and source version.
3. Resolve the target version from the current plan.
4. Perform backups or pre-checks.
5. Call the provider to upgrade resources.
6. Run health checks and compatibility verification.
7. Persist the new `appliedMaintenanceVersion` and close the operation.
8. Return a success response per the OSB API contract.

### Asynchronous Flow

If background processing is needed, the broker creates a durable operation and returns `202 Accepted` once the request is accepted. A worker executes backups, upgrades, checks, and state updates. The Platform polls the `last_operation` endpoint for progress until the operation finishes.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker API
    participant DB as Database
    participant Q as Outbox/Queue
    participant W as Maintenance Worker
    participant I as Infrastructure Provider

    P->>B: PATCH instance + previous_values.maintenance_info
    B->>B: Validate X-Broker-API-Version
    B->>DB: Check instance and source version
    B->>DB: Save operation and outbox event
    B-->>P: 202 Accepted + operation reference
    DB-->>Q: Publish maintenance command
    Q-->>W: Deliver command
    W->>I: Backup and apply target release
    I-->>W: Upgrade result
    W->>I: Run health checks
    I-->>W: Health status
    W->>DB: Save applied version and operation result
    P->>B: GET last_operation
    B->>DB: Read operation state
    B-->>P: in progress / succeeded / failed
~~~

When using a queue, write the operation and outbox event in the same transaction to avoid losing the maintenance command after the database commits. The worker must process messages idempotently under at-least-once delivery. If a worker stops mid-way, the broker must be able to identify the last completed step and safely resume or reconcile.

## 8. Idempotency, Retries, and Data Safety

The Platform may resend `PATCH` when it does not receive a response. A worker may also receive the same event again when the queue retries. The broker must recognize the same maintenance request so it does not rerun migrations or restarts that could corrupt data.

An internal idempotency key can combine:

- Platform scope and `instance_id`.
- Operation type (maintenance update).
- Source version and target version.
- Request identity or operation ID if present.

When receiving a duplicate request:

- If the same target version already succeeded, return the existing result per contract.
- If an operation with the same target is already running, return the existing operation info.
- If the instance is running a different operation, apply conflict policy or serialization.
- If the source version in `previous_values` mismatches the internal record, inspect state and return an appropriate error instead of overwriting data.
- If the provider already upgraded while the broker failed to save the result, reconcile before re-invoking side-effecting steps.

Before data-impacting maintenance, the broker should verify backups, recovery capability, and downtime limits. For non-rollbackable migrations, design forward recovery or a dedicated recovery procedure. Never mark an operation succeeded merely because the provider API returned HTTP 2xx; verify the actual resource reached the desired state.

## 9. Security and Operational Controls

`maintenance_info.description` may be shown to operators or end users, so it must not contain secrets. Update requests must be authenticated and checked for instance ownership. The broker must protect provider credentials, backup data, connection strings, and operation logs.

Recommended controls:

- Only authorized Platforms/callers may request maintenance updates.
- Verify tenant, service instance, and plan before execution.
- Use TLS between the Platform and broker, as well as between the broker and provider.
- Do not log tokens, passwords, connection strings, or backup contents.
- Enforce concurrency limits to avoid maintaining too many instances simultaneously.
- Support maintenance windows or peak-hour avoidance policies if required by the product.
- Audit who/which Platform requested the update, source version, target version, operation ID, and outcome.
- Monitor failure rates, upgrade durations, and the count of instances still on older versions.

A broker serving multiple Platforms must store instance scopes accurately. The same `instance_id` may exist across different Platforms; data keys and idempotency keys should include the Platform identifier so maintenance is never mistakenly applied to another tenant.

## 10. Integrating with Spring Cloud Open Service Broker

In a Spring Cloud Open Service Broker application, the framework provides the OSB API endpoints and request/response models. The application implements the service instance management service to handle updates. Catalog configuration must supply plans carrying `maintenance_info` using the model and API of the exact library version in use.

One way to structure application layers:

| Component | Responsibility |
|---|---|
| Catalog configuration/service | Publishes service plans and current `maintenance_info` |
| OSB protocol boundary | Validates `X-Broker-API-Version` and request schemas |
| Service instance update handler | Receives update requests, reads `previous_values`, checks policy |
| Maintenance application service | Orchestrates backups, migrations, version state, and operations |
| Repository | Stores plan versions, applied versions, and operation history |
| Infrastructure adapter | Executes upgrades on database engines, Kubernetes, or cloud providers |

Do not let the catalog service mutate instance state or let the Kubernetes adapter decide OSB compatibility policy. The catalog publishes the target version; the application service decides how to apply it; the adapter only executes infrastructure actions from normalized commands.

Builder or constructor names for attaching `maintenance_info` may vary across Spring Cloud Open Service Broker versions. Use the API documented by the installed dependency. The JSON examples and data models in this lesson illustrate the OSB contract and application architecture rather than exact Java signatures for every library version.

## 11. Testing

Testing should cover catalog output, protocol compatibility, and the maintenance update lifecycle:

| Scenario | Outcome to Verify |
|---|---|
| Catalog includes `maintenance_info` | Version and description serialize matching schema |
| No maintenance release | Broker does not publish a dummy version |
| Plan version increments | Platform can detect the new version after refreshing catalog |
| Update request has previous maintenance version | Broker reconciles source version against instance record |
| Missing or malformed API version | Request rejected before business logic |
| API version below feature requirement | Returns appropriate version error without creating operations or side effects |
| Synchronous update succeeds | Instance persists target version after provider verification |
| Asynchronous update | Returns `202`, polling reflects operation progress |
| Provider fails | Instance is not marked as having applied the new version |
| Duplicate request or queue message | Migration does not run twice |
| Instance missing historical version | Reconciles per policy rather than guessing source version |
| Two Platforms share an instance ID | State and operations never leak between scopes |

Include contract tests for OSB API request/response payloads, unit tests for version policies and state transitions, integration tests for repositories/outbox, and adapter tests for providers. For async workflows, test worker restarts between each step to confirm operations can resume or reconcile without corrupting instances.

## 12. Implementation Checklist

- [ ] Catalog plan publishes a valid `maintenance_info.version` when a maintenance release exists.
- [ ] `description` is clear and contains no secret information.
- [ ] Maintenance versions are managed consistently and never reused for different contents.
- [ ] Broker stores catalog versions separately from versions applied to individual instances.
- [ ] `previous_values.maintenance_info` is read as prior state data and reconciled against the repository.
- [ ] `X-Broker-API-Version` is validated before invoking update use cases.
- [ ] Minimum API version per feature is sourced from the selected OSB API specification.
- [ ] Maintenance updates are distinguished from plan changes and parameter changes.
- [ ] Synchronous/asynchronous updates track explicit state and operations.
- [ ] Workers and provider adapters handle retries idempotently and reconcile when outcomes are uncertain.
- [ ] New versions are persisted only after provider and health checks confirm success.
- [ ] Auditing, metrics, and maintenance window/concurrency policies are in place.

## Conclusion

`maintenance_info` enables a broker to publish the maintenance version of each service plan so the Platform can recognize when a new update is available. When the Platform requests an update, `previous_values.maintenance_info` helps the broker understand the prior version recorded by the Platform; the broker must reconcile this data with internal state, determine the target version, and execute maintenance under control. This flow must obey the OSB API version declared by the Platform via `X-Broker-API-Version`, while keeping protocol versions and maintenance versions distinct. With durable state tracking, idempotency, asynchronous operations, and post-upgrade verification, a broker can deliver safe maintenance updates across multiple platforms.
