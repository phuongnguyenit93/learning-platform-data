# Monitoring Operations, Unbinding, and Deleting Services with CF CLI

Cloud Foundry provides commands in `cf` CLI to manage the service instance lifecycle after an application has been deployed. Operators can list services, inspect the status of the latest operation, wait for asynchronous operations to complete, unbind from an application or route, and delete a service instance once no consumers remain.

These commands act on Cloud Controller. For managed services, Cloud Controller orchestrates requests to the service broker according to the Open Service Broker API (OSB API); the broker in turn interacts with the provider to create or reclaim resources and credentials. Consequently, the status displayed by the CLI reflects what the platform received from the broker, not a direct command acting on the provider's database or cluster.

In the **SPRING_CLOUD_SERVICE_BROKER** module, understanding this flow helps you inspect how the broker processes provision/deprovision operations, identify which bindings remain active, and avoid deleting a service while applications still depend on its credentials. This lesson focuses on the `cf` CLI, safe operational procedures, reading errors, and how CLI commands map to OSB API endpoints.

## 1. Roles of cf CLI, Cloud Controller, and Service Broker

When a user runs a command such as `create-service`, `bind-service`, or `delete-service`, `cf` CLI sends a request to Cloud Foundry's Cloud Controller. Cloud Controller authenticates permissions, checks resources within the organization/space, and orchestrates the service operation.

For managed service instances, Cloud Controller calls the registered broker. The broker handles the OSB API request, invokes the provider adapter, and persists operation state. If the operation is processed asynchronously, the broker returns an acceptance response per the contract; Cloud Controller continues polling operation status and updates the status visible to users.

Overall flow:

~~~mermaid
sequenceDiagram
    participant User as Operator
    participant CLI as cf CLI
    participant CC as Cloud Controller
    participant Broker as Service Broker
    participant Provider as Provider

    User->>CLI: cf service / unbind-service / delete-service
    CLI->>CC: Cloud Foundry API request
    CC->>Broker: OSB API request
    Broker->>Provider: Create, revoke or delete resource
    Provider-->>Broker: Result or provider operation
    Broker-->>CC: OSB response
    CC-->>CLI: Status and operation information
    CLI-->>User: Result
~~~

Each component has distinct responsibilities:

| Component | Responsibility |
|---|---|
| cf CLI | Sends commands, displays information, and waits for results when the wait option is passed |
| Cloud Controller | Manages service instances/bindings at platform scope and calls the broker |
| Service broker | Implements the OSB API contract, manages state, idempotency, and provider adapters |
| Provider | Creates, maintains, revokes, or deletes actual resources |
| Consumer application | Reads platform-supplied credentials and connects to the service |

A CLI command succeeding at acceptance time does not necessarily mean the provider has finished the work. Inspect `last_operation` or use the wait option before drawing conclusions.

## 2. Preparing Your Session and Targeting the Right Organization/Space

Before operating, confirm the targeted API endpoint, user, organization, and space. Service instances are normally listed within the current space; running commands in the wrong space can prevent operators from finding resources or affect the wrong resources.

Example:

~~~bash
cf api https://api.example.com
cf login
cf target -o commerce -s production
cf target
~~~

The final `target` command displays the current context. You can use:

~~~bash
cf orgs
cf spaces
cf apps
~~~

to inspect organizations, spaces, and applications before working with services.

In automation environments, use a service account with least-privilege permissions and a non-interactive login mechanism suited to the platform. Never put access tokens, passwords, or credential contents into scripts, command history, or CI logs.

## 3. Listing Service Instances with cf services

Command:

~~~bash
cf services
~~~

lists service instances in the targeted space. The output table usually contains columns:

| Column | Meaning |
|---|---|
| name | Service instance name |
| service | Service offering |
| plan | Active service plan |
| bound apps | Currently bound applications |
| last operation | Outcome of the latest operation |
| broker | Broker providing the service |
| upgrade available | Whether a plan/service upgrade exists, if supported by the platform |

Example:

~~~text
name       service   plan       bound apps   last operation       broker
orders-db  postgres  standard   orders-api   create succeeded     postgres-broker
reports-db postgres  small                   update in progress   postgres-broker
~~~

This table helps quickly spot services that still have bound apps and operations currently running. In a large space, fetching bound apps information may take time. You can omit that part when you only need the list:

~~~bash
cf services --no-apps
~~~

Do not conclude a service has no remaining consumers solely from the `bound apps` column if the service is shared to other spaces or has service keys for consumers outside Cloud Foundry. Also check sharing status and service keys when appropriate.

## 4. Viewing Details and Last Operation with cf service

To inspect a single service instance:

~~~bash
cf service orders-db
~~~

Displayed details may include name, GUID, service type, offering, plan, broker, dashboard URL, sharing status, and latest operation details.

The `last operation` section typically shows:

- `status`: state such as `create succeeded`, `update in progress`, or `delete failed`.
- `message`: description provided by the broker if available.
- `started`: operation start timestamp.
- `updated`: timestamp when Cloud Controller last updated the status.

Example:

~~~text
Showing status of last operation from service orders-db...

status:    create succeeded
message:
started:   2026-11-27T08:30:00Z
updated:   2026-11-27T08:31:12Z
~~~

This is the first place to check when `create-service`, `update-service`, or `delete-service` reports an incomplete operation. If `status` is `failed`, read `message` for remediation guidance. If the message is generic, use the operation reference/correlation ID supplied by the broker if available and inspect internal logs per operational procedures.

Never put credentials or customer data into `last_operation` messages. Messages should describe actionable outcomes without exposing provider URLs, passwords, SQL, or other tenant details.

## 5. Waiting for Asynchronous Operations to Complete

Provisioning and certain service operations can take time because the broker must call the provider or wait on provider operations. The `cf` CLI supports the `--wait` option for many service commands.

Example creating a service and waiting for completion:

~~~bash
cf create-service postgres standard orders-db --wait
~~~

With update:

~~~bash
cf update-service orders-db -p premium --wait
~~~

With unbind:

~~~bash
cf unbind-service orders-api orders-db --wait
~~~

With delete:

~~~bash
cf delete-service orders-db --wait
~~~

You can instruct `cf services` to wait for active operations in the space before returning:

~~~bash
cf services --wait
~~~

Differences to remember:

- `cf service NAME` inspects details of one instance and its latest operation status.
- `cf services` lists instances in the space.
- `cf services --wait` waits for asynchronous operations tracked in the list before exiting.
- `--wait` on a specific command waits for the operation initiated by that command to finish.

Not every service or broker completes in the same time. The provider may need time to create databases, allocate networking, or delete volumes. If an operation remains `in progress`, continue monitoring rather than issuing multiple create/delete commands for the same resource.

## 6. Understanding Operation States

In the Cloud Foundry interface, managed service operation states are typically displayed in the form:

| State | Meaning | Action |
|---|---|---|
| create in progress | Provisioning is running | Wait and monitor |
| create succeeded | Provisioning finished | Ready to test binding or use the service |
| create failed | Provisioning failed | Read message, resolve root cause, and reconcile resources |
| update in progress | Update is running | Avoid sending conflicting updates |
| update succeeded | Update finished | Verify new plan/configuration |
| update failed | Update failed | Read message and check provider state |
| delete in progress | Deprovisioning is running | Wait for outcome; do not assume the resource is already deleted |
| delete succeeded | Deprovisioning finished | Verify the instance disappeared from the list |
| delete failed | Deprovisioning failed | Check broker/provider and clean up leftovers |

Cloud Controller retrieves `last_operation` state from the broker per the corresponding protocol. Under OSB API v2, when the broker returns HTTP 202 Accepted for provision, update, or deprovision, the platform can poll the service instance's `last_operation` endpoint. The `cf` CLI presents that state via `service`/`services` commands.

A `failed` operation does not prove zero side effects occurred on the provider. If the broker timed out after the provider already created or deleted a resource, reconciliation by external resource ID or operation reference is required. Operators should not create a new service instance solely because the previous command timed out.

## 7. Checking Bindings Before Unbinding

A binding associates a service instance with an application or consumer. For application bindings, Cloud Foundry typically delivers credentials in `VCAP_SERVICES` or the configured credential delivery mechanism.

Before unbinding, inspect the service:

~~~bash
cf service orders-db
cf apps
~~~

Cross-check the `bound apps` column in `cf services` with actual applications. Confirm which applications still need the database, queue, or service being provided.

If the service instance is shared to other spaces, verify where it is used before changing sharing or deleting the instance. The service may have consumers outside the current space.

Unbinding impacts an application's ability to connect. Prepare replacement configuration or a maintenance schedule if the application currently uses those credentials for live traffic.

## 8. Removing an Application Binding with cf unbind-service

Syntax:

~~~bash
cf unbind-service APP-NAME SERVICE-INSTANCE-NAME
~~~

Example:

~~~bash
cf unbind-service orders-api orders-db --wait
~~~

This command removes the link between the `orders-api` application and the `orders-db` service instance. Cloud Foundry asks the broker to execute the OSB API delete binding operation; the broker typically revokes the user, token, or permissions issued for that binding.

Unbinding does not deprovision the service instance. After unbinding, the instance still exists and can be bound to other applications if the service supports it.

Cloud Foundry removes the binding's credentials from `VCAP_SERVICES` or the configured credential delivery mechanism. The application needs a restart—or in some cases a re-push—to receive changes in its runtime environment:

~~~bash
cf restart orders-api
~~~

Restart only after confirming the application can run without the removed binding or already has replacement configuration. If the application still attempts to connect using old credentials, unbinding can cause request failures.

### Verifying After Unbind

Run again:

~~~bash
cf service orders-db
cf services
~~~

Confirm `orders-api` no longer appears in the `bound apps` list. If the broker supports asynchronous binding operations in your integration version, use `--wait` and observe the command outcome.

## 9. Removing a Route Service Binding

Some services bind to a route to process requests/responses through a route service, such as a proxy or security inspection layer.

Syntax:

~~~bash
cf unbind-route-service DOMAIN --hostname APP-NAME SERVICE-INSTANCE-NAME
~~~

Example:

~~~bash
cf unbind-route-service apps.example.com --hostname orders-api edge-proxy
~~~

This command removes the route binding between the application's route and the `edge-proxy` service instance. You do not need to restage the application just to change a route binding.

Evaluate security implications before unbinding. If the route service provides authentication, authorization, filtering, or request inspection, removing it can leave the application without that protective layer. Confirm a replacement mechanism is in place before proceeding.

Application bindings and route service bindings are two distinct binding types. Use the right command for each type; `cf unbind-service` does not replace `cf unbind-route-service`.

## 10. Distinguishing Application Bindings from Service Keys

Service keys are credentials created for consumers outside Cloud Foundry applications, such as an administrative tool or an external system running off-platform. A service key is not an application binding.

You can list keys:

~~~bash
cf service-keys orders-db
~~~

View details of a key:

~~~bash
cf service-key orders-db reporting-key
~~~

Delete a key:

~~~bash
cf delete-service-key orders-db reporting-key --wait
~~~

When preparing to delete a service instance, check both application bindings and service keys. A service key still used by an external system can break integrations if deleted without notice.

Do not use `cf unbind-service` to delete a service key. Unbind handles bindings between apps and service instances; `delete-service-key` handles standalone keys.

## 11. Handling Service Instances Shared to Other Spaces

A service instance can be shared from a source space to one or more other spaces. Deleting or renaming an instance may be blocked while it remains shared.

Check sharing details via:

~~~bash
cf service orders-db
~~~

To unshare, specify the target space:

~~~bash
cf unshare-service orders-db -s reporting
~~~

If the target space belongs to another organization, you may need to specify the organization per CLI syntax:

~~~bash
cf unshare-service orders-db -s reporting -o analytics
~~~

Unsharing can delete bindings to applications in the shared space. This can cause applications in that space to lose credentials or connectivity. Before unsharing, inspect bound apps and coordinate with consumer owners.

Do not treat unsharing as an automatic cleanup step without knowing which applications depend on the service instance.

## 12. Deleting a Service Instance with cf delete-service

When no applications, routes, or consumers remain that need the service, you can deprovision the instance.

Syntax:

~~~bash
cf delete-service SERVICE-INSTANCE-NAME
~~~

Example waiting for completion:

~~~bash
cf delete-service orders-db --wait
~~~

The CLI may prompt for confirmation before deleting. The `-f` or `--force` option skips the confirmation prompt:

~~~bash
cf delete-service orders-db -f --wait
~~~

The force option here only skips the CLI confirmation prompt. It does not turn a provider error into success, does not bypass broker policies, and is not equivalent to purging metadata.

Deleting a managed service instance requests resource deprovisioning and deletes associated data according to the service contract. This is a potentially data-destructive operation. Before running it, confirm backups/exports are complete if required, and check retention policies, application bindings, route bindings, service keys, and shared spaces.

### Controlled Deletion Sequence

A typical procedure:

1. Identify the service instance and exact organization/space.
2. Verify any active operation has completed.
3. List bound apps and service keys.
4. Migrate applications to a replacement service or stop consumers according to plan.
5. Unbind each app with `cf unbind-service`.
6. Unbind route services if present.
7. Delete unused service keys.
8. Unshare from other spaces if the instance is shared and consumers there have been handled.
9. Run `cf delete-service` with `--wait`.
10. Confirm the service disappears from `cf services` and verify provider/broker state if needed.

Cloud Controller may clean up associated bindings during service instance deletion depending on API version and service type. Deliberately unbinding beforehand gives operators control over consumers, connection cutover timing, and credential revocation.

## 13. Verifying Outcomes After Deletion

After the command finishes:

~~~bash
cf services
cf service orders-db
~~~

If deletion succeeded, the instance no longer appears in the space's list. Running `cf service` with the deleted name will not find the instance.

If `delete-service` returns immediately before the operation completes, use `--wait` or re-check the operation status. Never infer that provider resources have been deleted solely because the CLI submitted the request.

If the service remains or `delete failed`:

- Read `last operation` and `message`.
- Record the operation/correlation reference.
- Verify whether the broker received the deprovision request.
- Check whether the provider resource still exists or has entered a deleting state.
- Check which bindings or service keys are blocking deletion.
- Reconcile any inconclusive operation before retrying the command.

Never manually delete resources directly on the provider while leaving the old instance record in Cloud Controller, unless executing a controlled recovery procedure.

## 14. Cleaning Up Orphaned Bindings When an Instance Was Deleted Outside Cloud Foundry

Bindings can become orphaned if a service instance was deleted directly outside Cloud Foundry—for example, if an operator deleted resources via the broker or infrastructure before Cloud Controller was updated. In that situation, Cloud Foundry may retain binding records without a matching service instance.

The Cloud Foundry CLI provides:

~~~bash
cf cleanup-outdated-service-bindings
~~~

This command finds and removes stale bindings that no longer have a corresponding service instance. According to Cloud Foundry documentation, this command is intended to clean up orphaned bindings without affecting active bindings. It was added in `cf` CLI v8.18.0; check your version before using it.

This is a platform data cleanup tool after a service instance has been deleted outside Cloud Foundry. It does not replace normal unbind workflows and should not be run as a substitute for `delete-service`.

### Distinguishing from purge-service-instance

`cf purge-service-instance` is a special administrative command that deletes a service instance and child records from Cloud Controller's database without calling the service broker. It is appropriate only when the broker is unavailable or unable to respond properly and provider resources have already been deleted/reconciled under a recovery procedure.

Purge does not call deprovision on the broker. Using it while provider resources still exist causes Cloud Foundry to lose metadata while real resources continue running and incurring cost. Never use purge as a routine way to delete services.

## 15. End-to-End Operational Example

Suppose the team is preparing to retire the `orders-db` PostgreSQL service instance from the `orders-api` application.

### Step 1: Target the Right Space and Inspect the Service

~~~bash
cf target -o commerce -s production
cf services
cf service orders-db
~~~

Confirm the offering, plan, broker, bound apps, and last operation. If a create or update is still `in progress`, wait for that operation to finish before starting deprovision.

### Step 2: Verify Consumers and Data Plan

Confirm `orders-api` has switched to the new database or stopped traffic. Inspect service keys and shared spaces. If data retention is required, complete exports/backups per service policy.

### Step 3: Unbind

~~~bash
cf unbind-service orders-api orders-db --wait
cf restart orders-api
~~~

Once the application receives the updated configuration, re-check:

~~~bash
cf service orders-db
~~~

Confirm `orders-api` no longer appears in `bound apps`.

### Step 4: Delete Remaining Service Keys or Route Bindings

If unused service keys exist:

~~~bash
cf delete-service-key orders-db reporting-key --wait
~~~

If the service is bound to a route, run `cf unbind-route-service` with the corresponding domain, hostname, and service instance. If the instance is shared, handle each receiving space before deleting.

### Step 5: Deprovision and Wait for Completion

~~~bash
cf delete-service orders-db --wait
~~~

If `--wait` was omitted, follow up with:

~~~bash
cf service orders-db
cf services
~~~

### Step 6: Verify

Confirm the instance is gone from Cloud Foundry and the broker has confirmed deprovisioning. If the provider performs asynchronous deletion tasks, continue tracking until the terminal state. Store the operation reference and outcome per operational audit procedures.

## 16. Mapping CF CLI Commands to OSB API Operations

The table below helps connect CLI commands with broker responsibilities:

| CLI Command | User-Facing Meaning | Typical Corresponding Broker Operation |
|---|---|---|
| cf services | List service instances | Cloud Controller reads metadata and operation states |
| cf service NAME | View details and last operation | Cloud Controller queries instance/broker state |
| cf create-service | Create a service instance | OSB provision |
| cf update-service | Update an instance | OSB update |
| cf bind-service | Grant a binding to an app | OSB create service binding |
| cf unbind-service | Revoke an app binding | OSB delete service binding |
| cf delete-service | Deprovision an instance | OSB deprovision |
| cf service-keys | List service keys | Cloud Controller manages corresponding bindings/keys |
| cf delete-service-key | Delete a service key | Revokes corresponding binding/key through platform and broker |

Exact endpoint paths depend on the OSB API version used by the platform. Under OSB API v2, core operations typically go through PUT/DELETE service instance and service binding endpoints. For supported async operations, the broker responds per contract and the platform polls `last_operation`.

`cf` CLI does not directly call Java methods inside the Spring broker. It calls Cloud Controller; Cloud Controller communicates with the broker. Therefore, when a CLI command reports an error, determine whether the fault originated in the CLI, Cloud Controller, the broker, or the provider.

## 17. Handling Common Errors

### Service Has Another Active Operation

If `cf service` shows `create/update/delete in progress`, wait for the operation to finish. Do not send multiple update or delete commands to the same instance while its state is unclear.

~~~bash
cf service orders-db
cf services --wait
~~~

If an operation hangs for too long, inspect broker logs and provider operations using the corresponding reference. Never manually delete instance records to erase an active state.

### Unbind Fails

Check:
- Do the app and service instance belong to the right space?
- Does the caller have permission to perform the operation?
- Does the binding exist?
- Can the provider revoke credentials?
- Is the broker experiencing timeouts or rate limits?

If the provider already revoked access but the broker failed to persist the result, the broker must reconcile before re-issuing side effects. Repeated unbind requests must be handled idempotently.

### Delete Service Fails

Check bound apps, route bindings, service keys, and sharing. Then read `last operation`. If the broker reports a provider error, use the operation reference to inspect the provider; do not run purge simply to remove the service row from `cf services`.

### CLI Cannot Find the Service

Verify the targeted organization/space, service name, and access permissions. If the instance is shared from another space, check the sharing source and target space.

### App Still Uses Old Credentials After Unbind

Restart or re-push the application according to the credential delivery method. Re-verify `VCAP_SERVICES` at runtime in a way that does not leak secrets. Never print the full environment or credentials to logs/tickets.

## 18. Access Control and Security During Operations

Service commands require appropriate roles in the organization/space. Never grant broad admin privileges merely so an application or user can unbind their own service.

Principles:

- Target the right API, organization, and space before running commands.
- Check consumers before unbinding or deleting.
- Do not pass credentials in command arguments if the CLI may store command history.
- Do not share output containing credentials or sensitive dashboard URLs.
- Do not use force to skip business validation checks.
- Do not use purge without verifying broker/provider resources have been handled.
- Record operation reference, timestamp, actor, and result in audit logs.
- Restrict access to broker/provider logs and redact credentials.
- Check backup/retention policies before deleting a service holding important data.

For automation, scripts should check the `cf` CLI exit code and verify post-command state. Do not treat a process exiting with code 0 as sole proof that the provider finished deletion if the command did not use `--wait`.

## 19. Testing the CF CLI Workflow with the Service Broker

In test or staging environments, verify both Cloud Controller state and provider side effects.

| Scenario | Expected Result |
|---|---|
| `cf services` when instance is provisioned | Displays service and `last operation` succeeded |
| `cf service NAME` | Shows exact broker, plan, operation state, and timestamps |
| Asynchronous provisioning | CLI shows `in progress` then `succeeded`/`failed` |
| `cf services --wait` | Waits for active operations within the listed scope |
| `cf unbind-service APP SERVICE` | Binding is removed and app no longer has binding metadata |
| Restart app after unbind | Runtime picks up updated binding environment |
| `cf delete-service SERVICE --wait` | Deprovisioning completes before command returns |
| Delete while bindings remain | Behavior matches Cloud Controller/API and broker policy |
| Provider timeout during deprovision | Broker preserves state and reconciles; never reports false deletion success |
| Service key still exists | Operator identifies and handles the key separately |
| Route binding still exists | Operator uses the appropriate route unbind command |
| Shared instance | Not deleted while sharing/consumers remain unhandled |
| Cleanup outdated bindings | Cleans up only orphaned bindings under supported conditions |
| Purge service instance | Does not call broker; used only under controlled recovery procedures |

Tests should verify provider principals, actual databases/resources, and broker state, not merely CLI text output. In particular, after unbinding, confirm the right credentials were revoked while other bindings on the same instance continue working.

## 20. Operational Principles in Spring Cloud Service Broker

When Cloud Foundry calls the broker, CLI commands are the platform's operational interface. The broker must accurately process provision, bind, unbind, and deprovision requests; durably persist operation state; return accurate `last_operation` responses; and ensure retries never create or delete duplicate resources.

For long-running tasks, the broker can execute asynchronously per the OSB API. Cloud Controller tracks the operation and `cf` CLI surfaces that state via `cf service` or `cf services`. The broker should provide short, safe, useful operation descriptions for operators; never include credentials or customer data in messages.

When unbinding, revoke only the consumer's permissions and preserve the service instance if other consumers still use it. When deleting, check bindings, routes, service keys, sharing, and data policies before deprovisioning. After commands finish, reconcile Cloud Controller with the broker and provider. This workflow lets operators manage service instances cleanly with CF CLI while the broker maintains consistent state across the entire resource lifecycle.

## References

- [Cloud Foundry Documentation – Managing service instances with the cf CLI](https://docs.cloudfoundry.org/devguide/services/managing-services.html)
- [Cloud Foundry Documentation – Delivering service credentials to an app](https://docs.cloudfoundry.org/devguide/services/application-binding.html)
- [Cloud Foundry CLI v8 Reference – unbind-service](https://cli.cloudfoundry.org/en-US/v8/unbind-service.html)
- [Cloud Foundry CLI v8 Reference – delete-service](https://cli.cloudfoundry.org/en-US/v8/delete-service.html)
- [Cloud Foundry CLI v8 Reference](https://cli.cloudfoundry.org/en-US/v8/)
