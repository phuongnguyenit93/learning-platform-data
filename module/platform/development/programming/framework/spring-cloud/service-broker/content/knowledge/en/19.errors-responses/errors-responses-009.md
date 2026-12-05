# Error Responses When an Operation Has Created Partial Side Effects

## Problem: Request Failed, but the Provider Already Modified Resources

A service broker operation typically comprises multiple steps across different systems. When provisioning PostgreSQL, the broker may create a database, create a role, grant permissions, configure networking, write a secret, and persist the `instance_id` mapping into its internal database. If the network configuration step fails after the database and role have already been created, the request is no longer in a "nothing happened" state. Partial resources now exist and may incur costs or expose access.

Similar situations occur during:

- **Provision:** the database was created, but the broker failed to save `provider_resource_id`.
- **Update:** storage capacity was increased, but configuration update or restart failed.
- **Bind:** role and credentials were created, but the broker failed while writing the binding record.
- **Unbind:** credentials were revoked, but the network policy was not removed.
- **Deprovision:** the database was deleted, but a volume or snapshot remains.

In these cases, the broker must answer two separate questions: whether the request succeeded or failed under the OSB API contract, and what state the actual resources are in after the failure. An HTTP error does not automatically undo side effects that already occurred at the provider.

The `SPRING_CLOUD_SERVICE_BROKER` module builds service brokers compliant with the Open Service Broker API using Spring Cloud Open Service Broker. To handle partial failures safely, the application must combine error classification, compensation, operation logging, idempotency, reconciliation, and contract-compliant responses. The goal is to keep platform and provider states reconcilable, avoid reporting success when resources are not ready, and avoid hiding orphaned resources.

## OSB API Principles for Errors and Side Effects

The OSB API specifies that the broker must return an appropriate HTTP status and an error response that may contain `error` and `description`. Two key rules govern partial failure handling:

- With **4xx** status codes, the broker's resources **MUST** remain semantically unchanged by that request, unless the specification explicitly states an exception.
- With **5xx** status codes, the broker's resources **SHOULD** remain semantically unchanged. The spec uses `SHOULD` because situations exist where the broker cannot guarantee reverting every side effect of a failed operation.

This leads to a practical rule: finish validation and precondition checks before creating side effects. If a request is invalid, return a 4xx error while resource state is still untouched. If a failure occurs after calling the provider, the broker must attempt compensation or recovery to restore the system to its initial semantic state. If that cannot be guaranteed, accurately record what occurred, return an appropriate server-side error, and prepare for reconciliation/orphan mitigation.

Do not return `400`, `409`, or `422` after creating a database, issuing credentials, or modifying resources and leaving them behind. 4xx codes signify the request was rejected; the platform may not run orphan mitigation for those errors because under the contract resources are expected to remain unchanged.

## Classifying Errors Before vs. After Side Effects

Before choosing an HTTP status, determine how far the operation progressed:

| Error group | Examples | Resource condition | Response approach |
|---|---|---|---|
| Input error before side effects | Malformed JSON, missing `service_id`, invalid plan, parameters exceed quota. | No changes made by request. | Return 4xx and appropriate error code. |
| Policy error before side effects | Plan does not support update, missing permissions, instance locked by another operation. | Current state preserved. | Return 4xx per contract, e.g., `ConcurrencyError` or `AsyncRequired` when conditions match. |
| Provider error with complete compensation | Creating database succeeded, creating user failed; broker successfully deletes the newly created database. | Can be restored to initial state. | Record compensation, then return appropriate error; do not claim success. |
| Provider error without complete compensation | Expanded volume cannot shrink; cluster created, but cleanup API also failed. | Residual side effects exist or state is indeterminate. | Persist partial state, return server error if synchronous, and run reconciliation. |
| Long operation accepted | Broker saved operation and job; provider is processing. | Operation not yet terminal. | If request has `accepts_incomplete=true`, return `202 Accepted`, then report outcome via `last_operation`. |
| Async operation ends in failure | Provision created partial resources, then worker failed. | Partial resources may remain. | Return `state: failed` via `last_operation`, keep audit trail, and handle orphan/cleanup. |

Classification must rely on evidence from the provider and operation logs. A timeout does not prove the provider did not execute the operation. If the broker does not know whether the provider created the resource, the accurate state is "indeterminate" and requires reconciliation, rather than automatically assuming "no side effects."

## Standard Error Response: `error` and `description`

OSB API error responses use JSON. `error` is a short camelCase code identifying the error condition; `description` is a message directed at the user or platform explaining the cause.

Example of a parameter error before provisioning:

```http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json
```

```json
{
  "error": "InvalidStorageSize",
  "description": "The standard plan only supports storage sizes between 10 and 100 GB."
}
```

Example of an internal error after the provider created partial resources and the broker could not confirm full compensation:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
```

```json
{
  "error": "ProviderProvisioningFailed",
  "description": "Unable to complete provisioning. The broker is reconciling created resources and will handle the remainder."
}
```

`ProviderProvisioningFailed` is a broker-defined custom code, not a mandatory standard OSB API code. When the specification defines a specific code for a scenario, use that exact code. For example:

| Error code | When used |
|---|---|
| `AsyncRequired` | Broker can only perform the operation asynchronously, but the request lacks `accepts_incomplete=true`. |
| `ConcurrencyError` | Broker cannot handle concurrent requests modifying the same resource. |
| `RequiresApp` | Broker requires `app_guid`, but the bind request lacks this field. |
| `MaintenanceInfoConflict` | Maintenance version in the request does not match the catalog. |

Do not reuse these standard codes to describe a different error merely because the name sounds similar. If an error falls outside defined scenarios, the broker can use a custom code following camelCase conventions.

## Why Should You Avoid Returning 4xx After Modifying the Provider?

The platform interprets 4xx as a rejected request. The OSB API requires broker resources to remain semantically unchanged when returning 4xx. The orphan mitigation table also classifies standard 4xx errors as request rejected and does not initiate orphan cleanup.

Incorrect example:

1. Broker creates database `orders` successfully.
2. Broker fails to create role due to a transient provider error.
3. Broker returns `422 InvalidParameters`.
4. Platform assumes the request was rejected and does not clean up the half-provisioned resource.
5. Database `orders` still exists, yet the platform does not manage that instance.

If the error is truly an invalid parameter, the broker must catch it during validation before creating the database. If an error occurs only after the provider executed side effects, the broker must compensate or classify it as a server-side failure while preserving traces for cleanup.

`422` remains valid for protocol conditions like `AsyncRequired` or `ConcurrencyError` when the broker made no modifications because the request was rejected. Do not use 422 as a generic way to signal "part of the workflow failed."

## Compensation: Undoing via a Compensating Business Operation

In a multi-step workflow, compensation is a new operation designed to reverse the effects of already-completed steps. It is not an automatic ACID rollback because steps typically span multiple systems.

Example PostgreSQL provision workflow:

| Step | Side effect | Corresponding compensation |
|---|---|---|
| 1 | Create database `orders`. | Delete database if verified to belong to this operation. |
| 2 | Create role `orders_app`. | Revoke role and its grants. |
| 3 | Create secret holding credentials. | Revoke secret or mark it invalid. |
| 4 | Configure network policy. | Remove created policy. |
| 5 | Persist instance mapping in broker. | Transition instance to failed/cleanup state; keep audit record. |

If step 4 fails, the broker can execute compensation in reverse order: revoke secret, revoke role, delete database. If all compensating steps succeed, resources created by the request are cleaned up, and the broker can conclude the operation as failed with a clear internal state.

If deleting the database or revoking the role also fails, do not mark compensation as complete. Keep the operation in `CLEANUP_REQUIRED` or `RECONCILIATION_REQUIRED` state, store remaining resource IDs, and schedule controlled retries.

```mermaid
flowchart TD
    A["Record operation and intent"] --> B["Create database"]
    B --> C["Create role and grants"]
    C --> D["Create secret"]
    D --> E["Configure network"]
    E --> F["Persist mapping, READY"]
    E -->|"Failed"| G["Start compensation"]
    G --> H["Revoke secret"]
    H --> I["Revoke role/grants"]
    I --> J["Delete database"]
    J --> K{"Full cleanup?"}
    K -->|"Yes"| L["Operation FAILED, cleanup complete"]
    K -->|"No"| M["RECONCILIATION_REQUIRED"]
    M --> N["Retry cleanup / reconcile provider"]
```

Compensation must be idempotent. If a worker retries the "delete database" step, the fact that the database was already deleted in a prior attempt must not cause an unrecoverable workflow failure. However, the broker must verify the database belongs to its own instance/operation before deleting; never delete resources solely based on a name match.

## Persisting Operation Logs and Checkpoints for Each Side Effect

The broker must record progress before and after each provider call. An operation record may include:

```text
operation_id
instance_id
binding_id
operation_type
request_fingerprint
state
current_step
completed_steps
provider_resource_ids
compensation_steps
last_provider_error
started_at
updated_at
completed_at
```

This is a suggested internal model. `completed_steps` and `provider_resource_ids` tell the worker which side effects already occurred; `compensation_steps` track which compensating steps finished. There is no need to store raw payloads containing secrets; store references to the secret store only.

Example operation log:

| Step | Status | Provider reference |
|---|---|---|
| `CREATE_DATABASE` | `SUCCEEDED` | `db-7781` |
| `CREATE_ROLE` | `SUCCEEDED` | `role-992` |
| `CREATE_SECRET` | `SUCCEEDED` | `secret-ref-51` |
| `CONFIGURE_NETWORK` | `FAILED` | `network-policy-creation-timeout` |
| `REVOKE_SECRET` | `SUCCEEDED` | `secret-ref-51` |
| `REVOKE_ROLE` | `PENDING` | `role-992` |
| `DELETE_DATABASE` | `PENDING` | `db-7781` |

With this data, a worker can resume cleanup from `REVOKE_ROLE` after a restart, rather than recreating the database or re-running completed compensation steps. Operation/checkpoint writes must be durably committed before acknowledging that a job step finished.

## Responding to Partially Failed Synchronous Operations

For synchronous operations, the broker returns a success response only after completing the work per contract. If the workflow fails:

1. Stop creating new side effects.
2. Record the failed step and provider response/reference.
3. Execute compensation for reversible steps.
4. Verify resource state after compensation.
5. If the system is restored to its initial semantic state, return the appropriate error response.
6. If side effects remain or state is indeterminate, return a server-side error and retain the operation for reconciliation.

For provision and bind, the platform may trigger orphan mitigation after certain failure responses or timeouts. Therefore, the broker must safely handle corresponding cleanup requests, even if the resources were already cleaned up internally beforehand.

Never return `201 Created` for provision or bind if the resource is not ready or credentials are not fully created. Never return `200 OK` for update/unbind/deprovision if mandatory steps remain incomplete.

## When to Switch to Asynchronous Processing?

If the broker cannot guarantee an operation finishes before responding, the OSB API recommends the asynchronous model. The request must carry `accepts_incomplete=true`; the broker durably persists the operation/job and returns `202 Accepted`. The platform then polls `last_operation`.

Provision example:

```http
PUT /v2/service_instances/inst-orders-001?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
```

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "storage_gb": 50
  }
}
```

Broker returns:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "provision-op-778"
}
```

If the provider executes part of the work and then the worker fails, the `last_operation` endpoint returns the terminal state:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "state": "failed",
  "description": "Provisioning failed during network configuration; the broker is cleaning up created resources."
}
```

For provision, the `last_operation` response must not use `instance_usable` or `update_repeatable`; those two fields do not apply to provision operations. The platform may need to run orphan mitigation when receiving `state: failed` for an asynchronous provision.

For async bind, the `202` response contains only the operation ID if applicable; never return binding credentials before bind completes. When `last_operation` reports `failed`, the platform may need orphan mitigation for the partially created binding.

## `instance_usable` and `update_repeatable` When Update/Deprovision Fails

The OSB API defines two additional properties for service instance update or deprovision errors. They help the platform understand residual impact after a failure.

### `instance_usable`

`instance_usable` indicates whether the service instance remains usable after an update or deprovision fails:

- `true`: the instance can still be used.
- `false`: the instance is no longer usable.

Example of a failed update where the old configuration still works:

```json
{
  "state": "failed",
  "description": "Could not apply new configuration; the previous configuration remains active.",
  "instance_usable": true,
  "update_repeatable": true
}
```

Example of an update that left the database unable to start:

```json
{
  "state": "failed",
  "description": "The new configuration was partially applied and the database cannot currently serve connections.",
  "instance_usable": false,
  "update_repeatable": false
}
```

If the instance is no longer usable, the platform SHOULD NOT allow creating new bindings for the instance until it is deleted or repaired by a subsequent update. If the broker omits `instance_usable`, the platform SHOULD assume the instance remains usable per the specification's default. Therefore, the broker should supply a value once actual state is verified, especially when the instance is broken.

### `update_repeatable`

`update_repeatable` applies only to failed updates:

- `true`: the same update request can be retried and may succeed.
- `false`: repeating the exact same update will fail again; the platform SHOULD NOT retry the same request.

For example, a transient failure due to provider overload may allow retrying after the provider recovers. Conversely, an unsupported plan transition or target parameters permanently violating policy must not be marked repeatable.

Do not confuse `update_repeatable` with idempotency. Idempotency ensures repeated requests do not create extra side effects; `update_repeatable` advises the platform on whether to retry a failed update.

These two fields can also appear in synchronous Error responses and asynchronous Last Operation responses, but only for the operation types allowed by the specification:

| Failed operation | `instance_usable` | `update_repeatable` |
|---|---|---|
| Provision | Must not be sent | Must not be sent |
| Update | May be sent | May be sent |
| Deprovision | May be sent | Must not be sent |
| Bind | Must not be sent | Must not be sent |
| Unbind | Must not be sent | Must not be sent |

If instance state is unknown due to a provider timeout, the broker should not guess `true` or `false`. Run reconciliation and return only evidence-backed values. When an error result must be returned before state is confirmed, follow OSB API defaults/semantics and retain the operation for ongoing reconciliation.

## Orphan Mitigation and Broker Responsibilities

The OSB API designates the platform as the source of truth for service instances and bindings. The platform expects the broker to manage only resources the platform has recorded. Orphaned resources can arise when:

- Synchronous provision or bind fails after the provider created partial resources.
- Request times out at the platform while the broker/provider continues processing.
- Asynchronous provision or bind finishes with `state: failed`.
- Platform suffers an internal error after the broker created resources but before the platform persisted its record.
- Asynchronous deprovision fails and resources remain.

In specified scenarios, the platform SHOULD attempt to delete resources it cannot confirm were successfully created and keep trying until the broker returns a success response. The broker MAY also proactively clean up resources it identifies as orphaned.

Key points to remember:

- For a failed provision, the platform may call deprovision to clean up a partially created instance.
- For a failed bind, the platform may call unbind to clean up a partially created binding.
- For a failed update, the platform does not perform orphan mitigation per the OSB API table; the broker must accurately manage instance state and usability/repeatability flags.
- For a failed deprovision, the platform may continue instance cleanup under orphan mitigation rules.
- For `ConcurrencyError`, the platform MUST NOT perform orphan mitigation because the request was rejected due to an operation conflict.

The broker must make deprovision/unbind idempotent and capable of handling partially cleaned-up resources. If the platform calls cleanup for an instance the broker already deleted internally beforehand, the broker must respond according to endpoint semantics—never recreating the resource or turning cleanup into an unrecoverable error.

## Handling Partial Failures by Operation Type

| Operation | Partial side effect example | Appropriate recovery | Error data to persist |
|---|---|---|---|
| Provision | Database created, role not created. | Continue creating if possible or delete database; if outcome unclear, query provider. | Resource ID, completed steps, cleanup state. |
| Update | Storage increased, config unchanged. | Resume update or compensate if provider supports it; verify instance usability. | Desired/previous state, provider revision, `instance_usable`, `update_repeatable`. |
| Bind | Role and secret created, binding record uncommitted. | Revoke role/secret or finish persisting mapping after verification. | Binding ID, credential reference, provider role ID. |
| Unbind | Secret revoked, role still exists. | Continue deleting role/policy; do not regenerate credentials. | Completed and pending cleanup steps. |
| Deprovision | Database deleted, volume still exists. | Continue volume cleanup or keep instance in incomplete state. | Remaining resource IDs, `instance_usable`, cleanup progress. |

### Example of an Update with Partial Side Effects

Suppose updating a PostgreSQL instance has three steps:

1. Expand storage from 20 GB to 100 GB.
2. Update database configuration.
3. Restart to apply configuration.

The provider completes steps 1 and 2, but restart fails. The broker must determine whether the database continues serving traffic:

- If the database still runs with the current configuration, the operation can finish `failed` with `instance_usable: true`. `update_repeatable` depends on whether the restart failure can be resolved by repeating the same update.
- If the database cannot start and the same update will always fail due to an unrecoverable condition, return `instance_usable: false`, `update_repeatable: false`.
- If the provider timed out and database state is unknown, keep the operation pending reconciliation; do not assume the instance is usable.

Example response:

```json
{
  "state": "failed",
  "description": "Storage was expanded, but the database has not restarted successfully.",
  "instance_usable": false,
  "update_repeatable": true
}
```

This example shows an update that can be retried after resolving the restart cause; it does not claim every provider can roll back storage or restart the same way.

## Error Mapping in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides exceptions and response models for applications to pass error codes and instance status when update/deprovision fails. Exact APIs vary by library version, so verify against the Javadoc of the exact dependency used by your project.

In supported versions, `ServiceBrokerException` has a constructor accepting `errorCode`, `message`, `instanceUsable`, and `updateRepeatable`. Illustrative example for a synchronous update failure:

```java
throw new ServiceBrokerException(
        "ProviderUpdateFailed",
        "The new configuration was only partially applied; the instance requires recovery.",
        false,
        true);
```

The boolean parameters must only be passed for update/deprovision failures. Do not use this constructor to attach `instanceUsable` or `updateRepeatable` to provision, bind, or unbind errors.

For asynchronous updates, `GetLastServiceOperationResponse` provides builder methods such as `operationState(...)`, `instanceUsable(...)`, and `updateRepeatable(...)` in supported versions:

```java
GetLastServiceOperationResponse.builder()
        .operationState(OperationState.FAILED)
        .description("The database failed to start after the update.")
        .instanceUsable(false)
        .updateRepeatable(true)
        .build();
```

This example follows the Spring Cloud Open Service Broker API model; verify imports, builder signatures, and framework version in use. For failed provisions or bindings, return only `operationState(FAILED)` and an appropriate description—do not add the two update/deprovision-specific properties.

Do not let exceptions from provider SDKs pass directly out into OSB responses. Use a mapper layer to classify errors:

```text
ProviderException
      |
      v
ProviderErrorClassifier
      |
      +--> Validation / policy error before side effect
      |       -> OSB 4xx with standard/custom error code
      |
      +--> Transient error with completed compensation
      |       -> OSB server error or async operation failed
      |
      +--> Partial side effect / unknown provider outcome
              -> Persist partial state
              -> Reconciliation / cleanup job
              -> OSB 5xx or last_operation state=failed
```

Classes like `ProviderErrorClassifier`, `CompensationCoordinator`, and `ReconciliationService` are domain components built by the application, not mandatory framework classes.

## Security When Describing Partial Errors

`description` may be displayed by the platform to users. Never include:

- Passwords, access tokens, private keys, or secret contents.
- Raw provider responses containing account IDs or sensitive internal data.
- Stack traces, SQL queries, internal hostnames, or network configurations.
- Authentication credentials used to call the provider.

Messages should describe what the user needs to know: that the operation failed, whether the resource remains usable if confirmed, and whether to retry or contact operations. Technical details belong in access-controlled logs linked to `instance_id`, `binding_id`, `operation_id`, provider request ID, and step name.

When writing operation logs, store only secret references or credential IDs. If payload comparison is needed, use fingerprints/HMAC rather than storing plaintext secrets. Audit records must show which side effects occurred, which compensations ran, and which actor/operation initiated the workflow.

## Failure Injection Testing

Testing partial failures must deliberately break each workflow step to prove the broker never returns misleading responses and can recover after restarts.

| Scenario | Expectation |
|---|---|
| Validation fails before provider call | Returns 4xx; zero provider side effects. |
| Step 2 of provision fails; compensation succeeds | Resources created by operation are cleaned up; operation records failure and completed cleanup. |
| Compensation fails | Operation stays in cleanup/reconciliation state; remaining resource IDs are not lost. |
| Provider succeeds, response times out | Broker looks up or retries idempotently; no duplicate resources created. |
| Update leaves instance unusable | Failed response includes `instance_usable: false` when confirmed. |
| Update cannot be retried with same request | `update_repeatable: false`; platform advised not to repeat the same update. |
| Deprovision deletes partial resources | Instance is not marked deprovisioned; cleanup resumes from checkpoint. |
| Async provision fails | `last_operation.state=failed`; broker retains trace so platform/orphan cleanup can proceed. |
| Async bind fails | No credentials returned; partial binding cleaned up or supports orphan mitigation. |
| Request rejected due to concurrency | Returns `422` with `ConcurrencyError`; no side effects and platform skips orphan mitigation. |
| Worker restarts between provider call and persist | Operation recovers via idempotency key, provider lookup, or reconciliation. |

Assertions to verify:

1. Every 4xx response leaves resources semantically unchanged.
2. Every success response is returned only once the operation finishes per contract.
3. Occurred side effects always have a provider reference or reconciliation-pending state.
4. Compensation can be re-run without creating unintended extra side effects.
5. Operation is never marked terminal success before mappings and state are persisted.
6. `instance_usable` and `update_repeatable` appear only in update/deprovision failures.
7. Orphan cleanup can be invoked repeatedly without breaking already-cleaned resources.
8. Logs and responses never leak secrets.

## Checklist for Handling Failures with Partial Side Effects

1. Fully validate requests and policies before calling providers.
2. Distinguish 4xx errors before side effects from provider/server errors after side effects.
3. Persist operation ID, request fingerprint, and resource mappings before executing long workflows.
4. Record checkpoints for every completed provider step.
5. Run compensation in reverse order when safely reversible.
6. If compensation fails, preserve cleanup/reconciliation state rather than erasing traces.
7. Return `202` only when `accepts_incomplete=true` is present and the operation/job is durably saved.
8. For async failures, return `last_operation.state=failed` and retain operation records long enough.
9. Set `instance_usable` for update/deprovision failures when substantiated.
10. Set `update_repeatable` only for update failures and accurately reflect retryability.
11. Never send those two fields in provision, bind, or unbind errors.
12. Support idempotent deprovision/unbind so platform orphan mitigation can safely retry.
13. Reconcile with the provider after timeouts or indeterminate outcomes.
14. Mask secrets in error descriptions, logs, and operation metadata.
15. Maintain failure-injection tests at every boundary between side effect and persistence.

## References

- [Open Service Broker API Specification – Service Broker Errors](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#service-broker-errors): error response structure, 4xx/5xx semantics, and standard error codes.
- [Open Service Broker API Specification – Polling Last Operation for Service Instances](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#polling-last-operation-for-service-instances): operation states, `instance_usable`, `update_repeatable`, and responses when async operations fail.
- [Open Service Broker API Specification – Orphan Mitigation](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#orphan-mitigation): platform role and scenarios requiring cleanup of orphaned service instances/bindings.
- [Spring Cloud Open Service Broker 5.0.0 – ServiceBrokerException](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/exception/ServiceBrokerException.html): constructors supporting error code, message, `instanceUsable`, and `updateRepeatable`.
- [Spring Cloud Open Service Broker 4.4.1 – GetLastServiceOperationResponse Builder](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/instance/GetLastServiceOperationResponse.GetLastServiceOperationResponseBuilder.html): builder for operation state, `instanceUsable`, and `updateRepeatable`.
