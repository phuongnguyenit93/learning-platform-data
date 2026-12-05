# Service Keys and Binding Outside the Application Attachment Flow

Cloud Foundry lets applications consume services through service bindings, yet not every consumer is an application running on Cloud Foundry. A CI/CD pipeline, administrative tool, developer workstation, monitoring system, or workload running on another platform may also need credentials to access a service instance. For those cases, Cloud Foundry provides a **service key**: a set of access credentials created from a service instance that is not tied to the lifecycle of a specific Cloud Foundry application.

In the **SPRING_CLOUD_SERVICE_BROKER** module, a service key still goes through the Open Service Broker API (OSB API) binding lifecycle. Cloud Controller manages key names and associates keys with service instances; the broker receives binding creation requests, issues credentials, and handles revocation when keys are deleted. Spring Cloud Open Service Broker (SCOSB) provides service abstractions for bind/unbind operations, while the broker application must distinguish app bindings from bindings created for service keys.

This lesson explains what a service key is, how to create and manage it using the Cloud Foundry CLI, the processing flow over the OSB API, differences from app bindings, how to implement it in Spring Cloud Service Broker, credential management, and lifecycle testing.

## 1. What Is a Service Key?

A **service key** is a set of credentials created for a service instance so a consumer outside the application-binding workflow can access the service. A key does not require an app GUID as a consumer and is not automatically injected into any Cloud Foundry application's environment.

For example, a PostgreSQL service instance named **orders-db** is being used by a Cloud Foundry application. The operations team wants a migration pipeline running on a CI system outside Cloud Foundry to connect to that database. They can create a dedicated service key for the pipeline rather than binding the database to a dummy app just to extract credentials.

Characteristics of a service key:

- Belongs to a specific service instance.
- Has a name chosen by the operator or automation in Cloud Foundry.
- Is materialized by the broker as a service binding with its own binding ID.
- Contains credentials or connection details for a consumer outside the app lifecycle.
- Can be listed, read, and deleted via the Cloud Foundry CLI/API.
- Has a lifecycle independent of starting, stopping, restaging, or deleting an application.
- When deleted, the broker must revoke the exact access permissions granted for that key.

A service key is not a new service instance. It does not provision an extra database, queue, or bucket; it creates a way to access an already existing service instance.

## 2. Distinguishing App Binding from Service Key

Both app bindings and service keys rely on the OSB API bind operation. The difference lies in the consumer and how the platform manages credentials.

| Criterion | App Binding | Service Key |
|---|---|---|
| Consumer | Cloud Foundry application | Pipeline, developer, tool, or external workload |
| App association | Has an app association | Not attached to a specific app |
| Purpose | Provide credentials to app runtime | Provide credentials to an independent consumer |
| Where consumer receives credentials | Typically via **VCAP_SERVICES** | Does not automatically appear in an app's VCAP_SERVICES |
| Lifecycle | Tied to bind/unbind operations and app/platform lifecycle | Explicitly managed via create/delete service key |
| Usage | App reads credentials at runtime | Consumer retrieves the key and configures its own system |
| Example | `orders-api` connecting to PostgreSQL | Migration pipeline connecting to PostgreSQL |

### App Binding

When binding a service instance to an app, Cloud Foundry manages the link between app and service. Credentials are delivered to the application through the platform's environment mechanism, usually the **VCAP_SERVICES** variable. The application can read connection details at runtime without operators manually copying credentials into separate configuration.

Example:

~~~bash
cf bind-service orders-api orders-db
cf restage orders-api
~~~

After the app is restaged/restarted per platform workflow, the application can read service credentials from `VCAP_SERVICES`.

### Service Key

With a service key, there is no target app for Cloud Foundry to inject credentials into. A user or automation creates the key, reads the details via CLI, and configures the external consumer per security policy.

~~~bash
cf create-service-key orders-db ci-migration
cf service-key orders-db ci-migration
~~~

The output of **cf service-key** contains access details returned by the broker. Never put this output into public CI logs, uncontrolled tickets, or shared shell transcripts.

## 3. Creating and Managing Service Keys with Cloud Foundry CLI

Common commands:

| Command | Purpose |
|---|---|
| **cf create-service-key SERVICE_INSTANCE KEY_NAME** | Create a key for a service instance |
| **cf create-service-key SERVICE_INSTANCE KEY_NAME -c PARAMETERS** | Create a key with extra parameters if supported by the offering |
| **cf service-keys SERVICE_INSTANCE** | List keys of an instance |
| **cf service-key SERVICE_INSTANCE KEY_NAME** | Read credentials of a key |
| **cf delete-service-key SERVICE_INSTANCE KEY_NAME** | Delete a key and ask the broker to revoke the binding |

Example creating a key for a pipeline:

~~~bash
cf create-service-key orders-db ci-migration
~~~

If the broker supports binding parameters, you can pass parameters:

~~~bash
cf create-service-key orders-db reporting-tool -c '{"role":"read-only"}'
~~~

**role** in the example is a parameter specific to the illustrative offering. The broker must validate it against schema and policy; never assume every service supports the same parameter set.

List keys:

~~~bash
cf service-keys orders-db
~~~

Read a key:

~~~bash
cf service-key orders-db ci-migration
~~~

Delete a key:

~~~bash
cf delete-service-key orders-db ci-migration
~~~

Some commands may have confirmation or force flags depending on CLI version. Check **cf help create-service-key** and **cf help delete-service-key** in your target environment.

### Protecting Credential Output

The command to read a service key may print passwords, tokens, or private endpoints to the terminal. In pipelines:

- Grant key-read permissions only to jobs and people who need them.
- Mask output in CI logs; ideally avoid printing the full JSON to logs at all.
- Pass credentials via your CI secret store or protected environment variables.
- Never commit credential files to repositories.
- Never send output over chat or public tickets.
- Revoke keys promptly when a pipeline or integration no longer needs access.

A service key is an actual credential capable of accessing resources. The key name is not a secret, yet the response content must be protected like a password.

## 4. Service Key Flow from Cloud Foundry to Broker

Cloud Foundry manages a service key as a binding not attached to an app. When a user runs **cf create-service-key**, Cloud Controller authorizes permissions on the service instance, records the request, and calls the broker per the OSB API contract.

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant U as Operator / CI
    participant CLI as Cloud Foundry CLI
    participant CC as Cloud Controller
    participant B as Service broker
    participant DB as Broker database
    participant P as Service provider

    U->>CLI: create-service-key instance key-name
    CLI->>CC: Request create service key
    CC->>CC: Authorize access to instance
    CC->>B: OSB bind request
    B->>DB: Create binding record
    B->>P: Create key-specific principal/credential
    P-->>B: Credentials
    B->>DB: Store secret reference and binding state
    B-->>CC: Bind response with credentials
    CC-->>CLI: Key creation result
    U->>CLI: service-key instance key-name
    CLI->>CC: Read service key
    CC-->>CLI: Stored credentials
~~~

Cloud Controller manages the service key name and maps it to the binding created by the broker. The broker must use the **binding ID** sent by the platform as the binding identifier in its data store. Do not assume the CLI **KEY_NAME** is the **binding_id**; the two identifiers belong to different layers.

When deleting a service key, Cloud Controller invokes the corresponding unbind operation. The broker must revoke that exact binding's principal/credentials and update state before confirming completion per the platform contract.

## 5. Where Do Bind Requests Differ?

In the OSB API, the bind operation uses an endpoint of the form:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
~~~

The request may carry **bind_resource**, context, and parameters depending on the platform and offering. For an app binding, `bind_resource` may contain application details such as **app_guid**. For a service key, there is no Cloud Foundry application consumer, so the broker must not require `app_guid` to be present to permit binding.

Illustrative app binding request example:

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "bind_resource": {
    "app_guid": "app-guid-orders-api"
  }
}
~~~

Illustrative service key request example, without app association:

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "role": "read-only"
  }
}
~~~

Actual request shape depends on OSB API version and Cloud Foundry implementation. The broker should treat **bind_resource** according to the optionality of the contract, not inferring that a request missing an app GUID is invalid. At the same time, the broker must not fabricate a dummy app GUID to fill the gap.

### Do Not Confuse Service Keys with Binding Parameters

**parameters** are configuration data passed by the consumer/platform per offering. **bind_resource** describes resources related to the binding, such as app association. The Cloud Foundry-managed service key name is not necessarily passed as a standard OSB field in the bind request.

Therefore:

- Use **binding_id** as the stable key of the binding in the broker.
- Store consumer type such as `APP` or `KEY` when determinable from the platform-authenticated request/context.
- Store app GUID only when the request genuinely has an app association.
- Do not extract a key name from arbitrary parameters and treat it as a verified identifier.
- If the platform supplies dedicated metadata in `context`, use it only according to known contracts and policies.

## 6. Data Design to Distinguish APP and KEY Bindings

A single service instance can have multiple app bindings and multiple service keys. The broker should persist each binding as a separate record, along with consumer type and secret reference.

Example internal structure:

| Field | Meaning |
|---|---|
| **binding_id** | Binding ID sent by the platform |
| **instance_id** | Bound service instance |
| **binding_type** | `APP` or `KEY` if determinable |
| **app_guid** | App GUID, nullable for service keys |
| **consumer_reference** | Consumer reference if provided by the platform |
| **parameters** | Validated parameters, containing no secrets |
| **credentials_secret_ref** | Binding-specific secret reference |
| **state** | `CREATING`, `ACTIVE`, `REVOKING`, `REVOKED`, or `FAILED` |
| **created_at, revoked_at** | Timestamps |

Example record:

~~~json
{
  "binding_id": "binding-8f31",
  "instance_id": "instance-orders-db",
  "binding_type": "KEY",
  "app_guid": null,
  "consumer_reference": "ci-migration",
  "credentials_secret_ref": "secret://broker/bindings/binding-8f31",
  "state": "ACTIVE"
}
~~~

**consumer_reference** in the example is illustrative internal metadata. Never assume Cloud Foundry always sends the key name **ci-migration** in the OSB request. If the platform does not supply that name via a supported contract, the broker stores only the binding ID and the context fields actually received.

Do not share one credential across all bindings of an instance. When **ci-migration** is deleted, the broker must revoke the credential of **binding-8f31** without impacting the **orders-api** app binding or other service keys.

## 7. Implementing Bind in Spring Cloud Service Broker

SCOSB provides **ServiceInstanceBindingService** to implement creating, reading, and deleting bindings. For a service key, the broker still executes the create binding operation; the difference is that there is no mandatory app association.

Example business service component:

~~~java
import org.springframework.stereotype.Service;

import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceBindingResponse;

import reactor.core.publisher.Mono;

@Service
public class BrokerBindingService {

    private final BindingRepository bindingRepository;
    private final ProviderBindingClient providerBindingClient;
    private final BindingSecretStore secretStore;

    public BrokerBindingService(
            BindingRepository bindingRepository,
            ProviderBindingClient providerBindingClient,
            BindingSecretStore secretStore) {
        this.bindingRepository = bindingRepository;
        this.providerBindingClient = providerBindingClient;
        this.secretStore = secretStore;
    }

    public Mono<CreateServiceInstanceBindingResponse> create(
            CreateServiceInstanceBindingRequest request) {

        String instanceId = request.getServiceInstanceId();
        String bindingId = request.getBindingId();

        boolean hasAppAssociation =
                request.getBindResource() != null
                && request.getBindResource().getAppGuid() != null;

        BindingType type = hasAppAssociation
                ? BindingType.APP
                : BindingType.KEY;

        return bindingRepository.createPending(
                        instanceId, bindingId, type,
                        hasAppAssociation
                                ? request.getBindResource().getAppGuid()
                                : null)
                .then(providerBindingClient.createCredentials(
                        instanceId, bindingId, request.getParameters()))
                .flatMap(credentials -> secretStore
                        .write(bindingId, credentials)
                        .flatMap(secretRef -> bindingRepository.activate(
                                bindingId, secretRef)
                                .thenReturn(credentials)))
                .map(credentials -> CreateServiceInstanceBindingResponse.builder()
                        .credentials(credentials)
                        .build());
    }
}

enum BindingType {
    APP,
    KEY
}
~~~

This is a simplified architectural example. Accessor names, packages, and builders must be checked against the SCOSB version in use. Classifying `KEY` by the absence of an app GUID is appropriate only when the platform contract clearly defines this request pattern; if a platform has another binding type that also lacks an app GUID, rely on trustworthy context/metadata to distinguish them rather than guessing.

In a full implementation, the adapter implementing **ServiceInstanceBindingService** delegates to application services while also implementing the remaining lifecycle methods of the interface. Do not put all provider, secret storage, and persistence logic inside controllers.

### Why Persist the Binding Before Returning Credentials?

If the provider created a user yet the broker has not saved the secret reference, the platform may receive credentials the broker can no longer retrieve. The flow must coordinate principal creation, secret writing, binding commit, and error handling consistently.

If the provider succeeds in creating credentials but the secret manager or database fails:

- Keep the binding in a non-ACTIVE state.
- Retry steps that are safe to retry.
- If completion is impossible, revoke the created principal or schedule reconciliation.
- Never return a success response with credentials not persisted per design.
- Never log credentials during error handling.

## 8. Reading Service Keys and Supporting bindings_retrievable

The Cloud Foundry CLI has a command to read a created key:

~~~bash
cf service-key orders-db ci-migration
~~~

Cloud Controller fetches the stored credentials for the service key. The broker may be called via GET binding if the offering and platform use the corresponding retrieval capability.

In the OSB API catalog, **bindings_retrievable** indicates whether the broker supports retrieving service bindings. If advertising this capability, the broker must implement **getServiceInstanceBinding()** to return the binding's current valid credentials.

Principles:

- Look up by both instance ID and binding ID.
- Verify the binding belongs to the right tenant and service instance.
- Check binding state before reading the secret.
- Read the exact stored secret version.
- Do not generate new credentials on GET.
- Never return provider credentials or another binding's secret.
- Do not require an app GUID for service keys.
- If credentials cannot be safely recovered, do not advertise retrieval capability for that offering.

Illustrative response example:

~~~json
{
  "credentials": {
    "username": "ci_migration",
    "password": "<service-key-secret>",
    "host": "pg.internal.example",
    "port": 5432,
    "database": "orders"
  }
}
~~~

Service keys do not automatically appear in an app's **VCAP_SERVICES**. Consumers outside Cloud Foundry obtain credentials through an authorized key-reading workflow and store them in their own secret store.

## 9. Deleting Service Keys and Revoking Access

When a key is no longer needed, an operator deletes it:

~~~bash
cf delete-service-key orders-db ci-migration
~~~

Cloud Foundry asks the broker to unbind the corresponding binding. The broker must:

1. Identify the exact instance ID and binding ID.
2. Transition the binding to `REVOKING` or an equivalent state.
3. Revoke the user, role, token, or provider permissions created for the binding.
4. Confirm the credentials can no longer access the service.
5. Delete or mark the secret expired according to retention policy.
6. Mark the binding `REVOKED` and return a response per the OSB API contract.

Deleting a service key does not mean deprovisioning the service instance. The database or queue remains intact for app bindings and other keys. The broker must never delete the primary resource just because one key was deleted.

If provider revocation succeeds yet the database update fails, reconciliation is needed to finalize state. If the provider times out and it is unclear whether permissions were revoked, never falsely mark success; query provider state or retry according to idempotency policy.

## 10. Securing Service Keys

Because service keys are often used outside the app runtime, credentials may reside in pipelines, developer machines, or administrative systems. Protect them from creation to revocation.

- Create a separate key per consumer or purpose.
- Grant least privilege—for instance, read-only for a pipeline that only reads data.
- Do not share one key across unrelated systems.
- Store credentials in the CI or workload secret manager.
- Restrict permissions to run **cf service-key** and **cf delete-service-key**.
- Never write key-reading command output to logs.
- Rotate keys when ownership changes, exposure is suspected, or on a schedule.
- Delete keys when an integration is retired.
- Audit who creates, reads, and deletes keys if the platform emits suitable events.
- Do not store key names or binding IDs as though they were passwords.

Because service keys are not tied to an app lifecycle, the platform cannot rely on deleting an app to revoke an external tool's key. Operations teams must explicitly manage the key inventory and lifecycle.

## 11. Common Mistakes

**Creating a dummy app binding just to obtain credentials.** This introduces unnecessary app association and complicates the lifecycle. Use a service key for non-app consumers.

**Assuming a service key is a new service instance.** A key only creates a binding to an existing instance; do not call provision or recreate the primary resource.

**Requiring an app GUID on every bind request.** Service keys are not tied to apps. Handle app association according to request optionality and the platform contract.

**Sharing credentials between app bindings and service keys.** When deleting a key, the broker could accidentally revoke app access. Each binding needs its own principal/credentials and secret reference.

**Confusing the service key name with the binding ID.** Cloud Foundry manages the key name, whereas the OSB request carries the binding ID. Persist each identifier accurately without mapping by assumption.

**Assuming key credentials appear in VCAP_SERVICES.** Service keys are not injected into apps like app bindings. Consumers must read keys via authorized commands/APIs.

**Deprovisioning the entire instance after deleting a service key.** Unbind only revokes one binding. Only deprovision an instance when the platform requests deleting the service instance and lifecycle preconditions are satisfied.

**Leaving credentials in CI logs.** Output from **cf service-key** can contain passwords. Mask it or pipe directly into a protected secret store.

## 12. Testing Service Keys in the Broker

The test suite should prove the broker handles bindings without app association and accurately revokes a single key.

| Test Case | Expected Result |
|---|---|
| Bind request with app GUID | Creates `APP` binding |
| Bind request without app GUID per service-key flow | Creates `KEY` binding |
| Service key with valid parameters | Provider creates credentials per policy |
| Invalid parameters | Rejected before provider side effects |
| Two service keys on the same instance | Separate binding IDs and credentials |
| GET binding for KEY | Returns credentials for the right key if retrieval is supported |
| GET binding with wrong instance ID | Does not return credentials |
| Delete one KEY binding | Revokes only that key's principal |
| Delete key without app association | Does not require app GUID |
| Repeated key deletion | Handled idempotently per contract |
| Provider revoke timeout | Keeps inconclusive state and reconciles |
| Secret store fails after provider create | Does not mark binding `ACTIVE`; cleans up/reconciles |
| App binding continues working after deleting another key | App credentials remain unaffected |
| Service instance with multiple keys | Deleting one key does not affect remaining keys |
| Logs/traces | Contain no passwords or tokens |

Include unit tests for application services, repositories, and provider adapters; integration tests for OSB bind/unbind endpoints; and tests on a Cloud Foundry sandbox to confirm CLI, Cloud Controller, and broker work together properly.

## 13. Recommended Operational Procedure

A workflow for using a service key for a pipeline may include:

1. Administrator confirms which service instance the pipeline needs to access.
2. Select least-privilege permissions and parameters supported by the offering.
3. Create a dedicated key, such as **ci-migration**.
4. Read credentials with **cf service-key** in a protected execution session.
5. Store credentials in the CI secret store.
6. Configure the pipeline to fetch the secret at runtime.
7. Monitor usage and authentication errors.
8. Rotate the key when needed or when credential exposure is suspected.
9. Delete the key when the pipeline is decommissioned.
10. Verify the broker revoked the principal and the secret is no longer valid.

Use separate service keys for dev, staging, and production environments. Never copy a production key to a developer workstation or test environment.

## Conclusion

Cloud Foundry service keys provide credentials for consumers not tied to a specific Cloud Foundry application. The platform still uses the OSB API service binding lifecycle, yet the broker must not require an app GUID for the service-key flow and must issue dedicated credentials for that binding. The **cf create-service-key**, **cf service-key**, **cf service-keys**, and **cf delete-service-key** commands enable operators to create, read, list, and revoke keys. In Spring Cloud Service Broker, persist the binding ID, distinguish consumer types when the contract allows, manage separate secrets, implement GET binding if advertising **bindings_retrievable**, and ensure deleting a key revokes only that key's access without deprovisioning the service instance.

## References

- [Cloud Foundry Documentation — Managing Service Instances](https://docs.cloudfoundry.org/devguide/services/managing-services.html) — creating, binding, and managing service instances.
- [Cloud Foundry CLI Reference](https://cli.cloudfoundry.org/en-US/v8/) — `create-service-key`, `service-key`, `service-keys`, and `delete-service-key` commands.
- [Cloud Foundry Cloud Controller API](https://v3-apidocs.cloudfoundry.org/) — service instances, service credential bindings, and platform APIs.
- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — bind/unbind, `bind_resource`, and binding retrieval.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — `ServiceInstanceBindingService` and request/response models.
