# Creating and Updating Services with cf create-service and cf update-service

Cloud Foundry provides a self-service experience for developers to create and manage services through the Cloud Foundry CLI. Two commonly used commands are `cf create-service` to create a new service instance and `cf update-service` to change the plan or parameters of an existing instance. When working with a service broker compliant with the Open Service Broker API (OSB API), Cloud Controller receives the command from the CLI, validates the service offering/plan, and calls the broker to provision or update the underlying resource.

In the Spring Cloud Service Broker model, the broker provides a catalog of services and plans; implements provision/update operations; manages operation state; and integrates with providers such as databases, message brokers, or Kubernetes. Users interact with service instance names in Cloud Foundry, while the broker receives identifiers and payloads per the OSB API. Understanding this flow helps distinguish CLI errors, Cloud Controller errors, broker errors, and provider errors.

## 1. Roles of Marketplace, Service, and Plan

Cloud Foundry Marketplace displays the service offerings registered with the platform. A service offering represents a type of service, such as PostgreSQL, Redis, or a message queue. Each offering can provide multiple plans with different resource levels and features.

| Concept | Meaning | Example |
|---|---|---|
| Service offering | Type of service published by a broker | postgresql |
| Service plan | Configuration tier of a service | small, standard, high-availability |
| Service instance | A service resource created for a space | orders-db |
| Service binding | Association between a service instance and an application | orders-api-binding |
| Parameters | Custom configuration when creating or updating an instance | storage_gb, backup_retention_days |
| Tags | Metadata labels for the platform or application to identify a service | production, finance |

Plans generally define the primary resource limits and capabilities: storage capacity, replica count, SLA level, backups, or security features. Parameters allow users to tune values permitted by the broker under that plan. Not every provider parameter is allowed through the CLI; the broker must validate against the service's schema and policy.

Developers can list available services:

    cf marketplace

View the plans of a service:

    cf marketplace -s postgresql

Marketplace output depends on the catalog published by the broker and the services/plans enabled by an administrator in Cloud Foundry. If a service does not appear, check broker registration, the catalog response, and organization/space access permissions before attempting to create an instance.

## 2. Preparing Before Creating a Service Instance

Before calling `create-service`, the developer must log in and select the right organization and space:

    cf login
    cf target
    cf target -o engineering -s development

The `target` command helps avoid creating a service in the wrong space. Service instance names are normally scoped to a space, so the same name can exist in two different spaces.

Inspect the service and plans:

    cf marketplace -s postgresql

Review the service description, plans, and parameter requirements. For a self-built broker, clearly publish:

- Which plans are permitted in each environment.
- Which parameters are supported and their data types.
- Default values and quota limits.
- Whether service creation is processed asynchronously.
- Whether updating parameters and changing plans are supported.
- Whether a service instance requires binding before an application can use it.

Do not guess plan names from display labels. Use the exact service and plan names returned by the marketplace.

## 3. Creating a Service Instance with cf create-service

### 3.1. Syntax

Common syntax in the Cloud Foundry CLI:

    cf create-service SERVICE PLAN SERVICE_INSTANCE [-c PARAMETERS_AS_JSON] [-t TAGS] [--wait]

Where:

- SERVICE is the service offering name in the marketplace.
- PLAN is a plan of the offering.
- SERVICE_INSTANCE is the user-assigned name for the instance in the current space.
- `-c` or `--config` passes parameters as JSON or a path to a JSON file, depending on CLI version.
- `-t` or `--tags` passes a list of tags for the service instance.
- `--wait` tells the CLI to wait for the operation to complete if the CLI version and platform support this option.

Example creating a database with the `standard` plan:

    cf create-service postgresql standard orders-db

Cloud Controller looks up the service offering and plan, creates a service instance record, and calls the service broker. The broker receives the OSB API provision request and creates the actual database on the provider.

### 3.2. Creating a Service with Parameters

Suppose the broker supports `storage_gb` and `backup_retention_days` parameters:

    cf create-service postgresql standard orders-db -c '{"storage_gb":100,"backup_retention_days":14}'

Parameters form a JSON object. Data types must match the schema published by the broker. For example, `storage_gb` may be an integer, while `backup_retention_days` may be an integer within an allowed range. If a string is passed instead of a number, the broker should validate and return a clear error.

You can extract parameters into a file for easier management:

    {
      "storage_gb": 100,
      "backup_retention_days": 14,
      "region": "ap-southeast"
    }

Then invoke:

    cf create-service postgresql standard orders-db -c ./orders-db-parameters.json

Support for reading JSON files and how files are specified can vary by CLI version; check `cf help create-service` in your specific environment. Parameter files may contain sensitive data, so restrict read permissions, avoid committing secrets to Git, and delete or store them per policy after use.

Do not pass production passwords or tokens directly on the command line where shell history, process inspection, or CI logs could record them. If the broker requires secrets, prefer secret management mechanisms and secure injection workflows supported by the platform.

### 3.3. Creating a Service with Tags

Tags are metadata describing a service instance:

    cf create-service postgresql standard orders-db -t "production,finance"

Tags do not replace a plan, do not grant access rights, and are not provider configuration parameters. A broker may receive tags via context or platform metadata depending on integration design; do not rely on tags to determine resource ownership.

## 4. Cloud Controller Translates create-service into OSB Provision

The CLI command does not call the broker endpoint directly. The Cloud Foundry CLI communicates with the Cloud Controller API; Cloud Controller manages the service instance and invokes the registered broker.

Conceptual flow:

    Developer
       |
       | cf create-service postgresql standard orders-db
       v
    Cloud Foundry CLI
       |
       | Cloud Controller API
       v
    Cloud Controller
       |
       | PUT /v2/service_instances/{instance_id}
       | accepts_incomplete=true when platform supports async
       v
    Spring Cloud Service Broker
       |
       | Provision request
       v
    Provider API / Kubernetes / Database

Cloud Controller maps the service instance name to an internal GUID and sends OSB identifiers such as `service_id`, `plan_id`, `context`, and `parameters`. The broker should not use the CLI name as a unique key; the service instance ID in the OSB request is the stable identifier managed by the platform.

Illustrative provision request:

    PUT /v2/service_instances/instance-guid-123?accepts_incomplete=true
    Content-Type: application/json
    X-Broker-API-Version: 2.17

    {
      "service_id": "postgresql-service-v1",
      "plan_id": "postgresql-standard-v1",
      "organization_guid": "org-guid-10",
      "space_guid": "space-guid-20",
      "parameters": {
        "storage_gb": 100,
        "backup_retention_days": 14
      }
    }

The broker validates service, plan, context, and parameters before creating resources. After provisioning succeeds, the broker stores the external resource ID, configuration, and instance state. If the provider takes time, the broker persistently stores the operation and returns 202 Accepted with an operation ID; Cloud Controller tracks the operation via the `last_operation` endpoint.

## 5. Asynchronous Service Creation and Checking Status

Provisioning a database or cluster often takes a long time. The broker can return a synchronous result if the resource becomes ready quickly, or return 202 when the platform permits incomplete operations.

Example async response:

    HTTP/1.1 202 Accepted
    Content-Type: application/json

    {
      "operation": "provision-2026-000891"
    }

The platform continues polling:

    GET /v2/service_instances/instance-guid-123/last_operation?service_id=postgresql-service-v1&plan_id=postgresql-standard-v1&operation=provision-2026-000891

The broker returns state `in progress`, `succeeded`, or `failed`. Internal states such as `QUEUED`, `RUNNING`, or `RETRY_WAIT` must be mapped to the corresponding OSB state.

On the developer side, you can list services:

    cf services

View details of a specific service instance:

    cf service orders-db

Displayed details and how the CLI presents operations depend on the Cloud Foundry CLI and platform versions. If `create-service` reports creation in progress, do not create another instance simply because you do not see the database immediately. Inspect the same instance with `cf service` and wait for the operation to finish.

Depending on the CLI version, the `--wait` option makes the command wait until the service instance is ready. Without this option, the command may return as soon as Cloud Controller accepts the request; the user continues tracking via `cf service`. Check the help output of your installed CLI for exact behavior.

## 6. Updating a Service Instance with cf update-service

After a service instance is created, a user can change its parameters or plan if the broker and plan support updates.

Common syntax:

    cf update-service SERVICE_INSTANCE [-p PLAN] [-c PARAMETERS_AS_JSON] [-t TAGS] [--wait]

Components:

- SERVICE_INSTANCE is the name of an existing instance in the targeted space.
- `-p` or `--plan` selects the target plan.
- `-c` or `--config` passes update parameters.
- `-t` or `--tags` updates tags if the platform/CLI supports it.
- `--wait` waits for the operation to finish when supported.

Example increasing database storage within the same plan:

    cf update-service orders-db -c '{"storage_gb":200}'

Example changing plan:

    cf update-service orders-db -p high-availability

Example changing plan and updating parameters simultaneously:

    cf update-service orders-db -p high-availability -c '{"storage_gb":200,"backup_retention_days":30}'

Do not resend all old parameters if the broker treats omitted fields as unchanged and sent fields as values to update; follow the exact semantics and schema published by the broker. Some brokers treat parameters as the complete target configuration, while others treat them as a patch set of fields to change. Service documentation must clarify the interpretation to avoid unintentionally resetting settings.

## 7. Cloud Controller Translates update-service into OSB Update

Cloud Controller translates `update-service` into a PATCH request to the broker:

    PATCH /v2/service_instances/{instance_id}?accepts_incomplete=true
    Content-Type: application/json
    X-Broker-API-Version: 2.17

    {
      "service_id": "postgresql-service-v1",
      "plan_id": "postgresql-high-availability-v1",
      "parameters": {
        "storage_gb": 200,
        "backup_retention_days": 30
      },
      "previous_values": {
        "service_id": "postgresql-service-v1",
        "plan_id": "postgresql-standard-v1",
        "organization_guid": "org-guid-10",
        "space_guid": "space-guid-20"
      }
    }

`previous_values` provides pre-update values, helpful for the broker to determine diffs. However, authoritative state must still be read from the broker database; do not use `previous_values` as the sole proof of current plan or ownership.

The broker must:

1. Look up the instance by platform scope and instance ID.
2. Verify `service_id` matches the instance.
3. Verify the target plan exists and belongs to the service.
4. Verify the service advertises plan update capability if the request changes the plan.
5. Validate parameters against the target plan and quota policies.
6. Check that no conflicting mutation operation is currently running.
7. Decide whether the update executes synchronously or asynchronously.
8. Commit the new plan/configuration only once the provider has applied it successfully or state has been verified.

## 8. Conditions for Changing a Plan Successfully

Not every service broker permits changing plans after provisioning. The service definition in the catalog can advertise `plan_updateable`. If this capability is not enabled, the platform may reject the request or the broker can return `PlanChangeNotSupported` per the OSB API contract.

Before changing plans, verify:

- Does the target plan belong to the right service offering?
- Is the target plan published and permitted in the organization/space?
- Does the service support plan updates?
- Does the broker support transitioning from the current plan to the specific target plan?
- Are existing data and configuration compatible with the target plan?
- Do quotas, capacity, and provider limits allow it?
- Is another update/deprovision operation currently in progress?

For example, moving from `standard` to `high-availability` may require provisioning replicas, synchronizing data, and shifting traffic. This is not merely updating `plan_id` in a database. The broker must execute the migration, track progress, and save the target plan only after the provider confirms completion.

If the update requires async execution and Cloud Controller accepts incomplete operations, the broker returns 202 and supplies an operation ID. If the broker requires async execution but the request disallows it, return 422 `AsyncRequired`. If the instance already has another mutation operation active, return 409 `ConcurrencyError` according to the broker's concurrency policy.

## 9. Updating Parameters Within the Same Plan

Updating parameters can change resource attributes without changing the plan. For example:

- Increasing storage from 100 GB to 200 GB.
- Increasing backup retention from 14 to 30 days.
- Enabling or disabling a feature allowed by the plan.
- Changing the maintenance window configuration.

The broker must distinguish updatable parameters from provision-only parameters. Values such as region, encryption mode, or topology may be immutable after resource creation.

Define the schema per plan:

| Parameter | Type | Example | Rule |
|---|---|---|---|
| storage_gb | integer | 200 | Only allows increases within plan limits |
| backup_retention_days | integer | 30 | Within the range supported by the plan |
| maintenance_window | string | Sun 02:00 UTC | Validate format and timezone |
| encryption_at_rest | boolean | true | May allow enabling only, not disabling after provision |

When receiving PATCH, the broker must validate both the values and the transition. A value valid on creation is not necessarily valid on update. For example, shrinking storage may be unsupported because current data exceeds the target size.

## 10. Tracking Operations from Cloud Foundry

For async operations, the platform needs to track status to know when subsequent binds or updates may proceed. The broker persists operations with fields such as:

| Field | Purpose |
|---|---|
| operation_id | ID returned by the broker to the platform |
| service_instance_id | Instance being modified |
| operation_type | PROVISION or UPDATE |
| target_plan_id | Target plan if applicable |
| target_parameters | Normalized parameters |
| state | Internal operation state |
| attempt_count | Number of worker attempts |
| next_retry_at | Scheduled retry timestamp |
| provider_operation_id | ID returned by provider if handling async separately |
| created_at/updated_at | Timestamps for auditing |

Workers may encounter provider timeouts or 503 responses. For transient errors, the broker keeps the operation waiting for retry and continues reporting `in progress` to the platform. For unrecoverable errors, the operation transitions to `failed`; the description sent to the platform must be safe and helpful.

The platform should not submit a new update on the same instance before the prior operation reaches a terminal state. The broker must check active operations and reject conflicting mutations with 409 `ConcurrencyError`. The CLI returning after submitting a request does not mean the provider operation has finished.

## 11. Combining create-service with bind-service

Creating a service instance does not automatically issue credentials to an application. Once the instance is ready, the developer can bind it:

    cf bind-service orders-api orders-db
    cf restage orders-api

Binding creates a dedicated service binding. The broker can create a database user or credential per binding ID and return connection details. Cloud Foundry injects credentials into the application environment according to platform mechanisms.

If a service instance is still provisioning or updating, binding may be rejected or require waiting depending on broker state. After a binding is created, restaging the application is usually necessary for the app to pick up new environment variables; exact behavior depends on the app type and how the platform updates environments.

When a service instance update changes endpoints or credentials, the broker must evaluate the impact on existing bindings. Never unilaterally rotate credentials without a coordinated workflow for applications and the platform to receive the new values.

## 12. Common Troubleshooting

| Error | Possible Cause | Resolution |
|---|---|---|
| Service not found in marketplace | Broker not registered, service not published, or marketplace access restricted | Check `cf marketplace`, broker catalog, and service availability |
| Plan does not exist | Misspelled plan name or plan does not belong to offering | Run `cf marketplace -s SERVICE` to list plans |
| Service instance name already exists | Name collision within space | Check `cf services` and choose a distinct name or handle the existing instance |
| Invalid parameters | Malformed JSON, wrong type, or schema violation | Check JSON and the schema published by the broker |
| Quota exceeded | Organization/space/provider out of quota | Check quota and plan; do not retry blindly |
| AsyncRequired | Broker requires async but request disallows incomplete operations | Use platform/CLI supporting async per configuration |
| ConcurrencyError | Instance has another active provision/update/deprovision | Wait for current operation and retry |
| PlanChangeNotSupported | Broker disallows changing plans | Keep current plan or use a supported migration process |
| Provider unavailable | Provider API failing or rate-limiting | Monitor operation, retry with backoff, or contact operations |
| CLI reports in progress for a long time | Slow provider, retrying operation, or stuck worker | Run `cf service` and inspect operation/broker logs |

Do not delete and recreate a service instance just to recover from a failed update if the data inside is valuable. Check the operation status, determine whether the provider already applied side effects, and use the broker's retry/reconciliation workflow.

## 13. End-to-End Practical Workflow

A sample workflow from inspecting the marketplace to updating a service:

1. Log in to Cloud Foundry and target the right organization/space.
2. Inspect service offerings and plans with `cf marketplace`.
3. Review the broker's parameter schema and plan policies.
4. Create a JSON parameters file if needed.
5. Run `cf create-service` to create the service instance.
6. Monitor with `cf service INSTANCE` until the operation completes.
7. Bind the service to an application if credentials are needed.
8. When storage increases or plan changes are needed, verify update capability.
9. Run `cf update-service` with `-c` and/or `-p`.
10. Monitor the operation until it reaches a terminal state.
11. Re-verify the service and application to confirm the new configuration works.

Sequential example commands:

    cf target -o engineering -s production
    cf marketplace -s postgresql
    cf create-service postgresql standard orders-db -c ./orders-db-parameters.json
    cf service orders-db
    cf bind-service orders-api orders-db
    cf restage orders-api
    cf update-service orders-db -p high-availability -c ./orders-db-upgrade.json
    cf service orders-db

The commands above are illustrative examples. Service names, plans, parameters, CLI flags, and update capabilities depend on the broker catalog, Cloud Foundry CLI version, and platform configuration.

## 14. Testing the CLI and Broker Flow

At the platform/broker level, test:

1. Marketplace displays accurate services and plans from the catalog.
2. `create-service` with valid service/plan creates the instance in the right organization/space.
3. Broker receives exact `service_id`, `plan_id`, `context`, and `parameters`.
4. Invalid schema parameters are rejected before causing side effects.
5. Sync provision returns completion; async provision returns 202 and an operation ID.
6. `last_operation` accurately reflects `in progress`, `succeeded`, and `failed`.
7. `update-service` changes only parameters when the request sends no target plan.
8. Plan changes are accepted when the service advertises plan updates and the transition is valid.
9. Unsupported plan changes are rejected without writing the target plan onto the instance.
10. Two concurrent updates on the same instance are coordinated; conflicting requests receive an appropriate error.
11. Request retries do not create duplicate service instances.
12. Provider timeouts are handled via idempotency and reconciliation.
13. Binding after provision returns valid credentials without leaking secrets into logs.
14. CLI targets the right organization/space and service instance name.

Integration tests with a mock/simulated provider can verify timeouts, quotas, plan transitions, async polling, and operation conflicts without provisioning real cloud resources for every case.

## 15. Common Broker Design Mistakes for Cloud Foundry

| Design Mistake | Impact | Fix |
|---|---|---|
| Using service instance name as a global key | Collisions across spaces/organizations | Use GUIDs and platform scope |
| Catalog lists a plan the broker cannot handle | `create-service` fails at runtime | Keep catalog aligned with real capabilities |
| Accepting all parameters without validation | Unsafe provider configuration or quota overruns | Schema validation per service/plan and operation |
| Treating parameter updates like plan updates | Wrongly rejects or changes plans improperly | Separate parameter-update logic from plan transitions |
| Over-advertising `plan_updateable` | Platform permits operations the broker does not support | Only advertise implemented capabilities |
| Returning 202 before saving the operation | Platform polling fails to find the job | Commit operation and outbox before responding |
| Not guarding concurrent operations | Updates/deprovisions corrupt each other | Atomically claim the instance and return conflict |
| Updating `plan_id` before provider succeeds | Broker state diverges from provider | Commit target config after confirmation |
| Not storing external resource IDs | Hard to update, deprovision, or reconcile | Persist provider resource references durably |
| Treating CLI command return as provider readiness | Apps bind before resources finish provisioning | Monitor the service instance operation |

## 16. Conclusion

`cf create-service` creates a service instance from a marketplace service offering and plan; `cf update-service` updates parameters or plans when supported by the broker. The Cloud Foundry CLI sends requests to Cloud Controller, which then calls Spring Cloud Service Broker via the OSB API. The broker validates requests, manages operations, and drives the provider. For asynchronous operations, the platform polls `last_operation`; users can check status via `cf service` and use `--wait` if supported by the CLI/platform. To make operations reliable, the broker must publish an accurate catalog, validate parameters, check plan update capabilities, enforce concurrency control, and update instance state only after the provider confirms the outcome.
