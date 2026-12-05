# Deploying a Broker and Registering with cf create-service-broker

## Goals and Context

Cloud Foundry uses the Service Broker API to connect the platform with external service-providing systems. A broker publishes a catalog consisting of service offerings and plans; Cloud Controller reads the catalog, displays services in the marketplace, and calls the broker when users create service instances, bind applications, or reclaim services.

In the Spring Cloud Service Broker module, the Spring application implements endpoints compliant with the Open Service Broker API (OSB API). For Cloud Foundry to use the broker, an administrator must deploy the application with a route reachable from Cloud Controller, configure authentication, register the broker using the CLI command, and grant offering/plan access to organizations.

This lesson focuses on the process of deploying and registering a broker using `cf create-service-broker`. After this lesson, you will be able to:

- Prepare the broker application, HTTPS route, and credentials.
- Verify the catalog published by the broker.
- Register the broker with Cloud Controller.
- Distinguish broker registration from granting access to a service offering.
- Inspect the marketplace and create a service instance.
- Test bind/unbind and monitor asynchronous operations.
- Safely update credentials, routes, and the catalog.
- Diagnose connectivity, authentication, catalog, and lifecycle errors.

## 1. Cloud Foundry and Service Broker Integration Architecture

Cloud Foundry does not itself create databases, queues, or buckets managed by a broker. Cloud Controller orchestrates requests from users or applications to the registered broker.

~~~mermaid
flowchart TD
    U[Developer / Operator] --> CLI[Cloud Foundry CLI]
    CLI --> CC[Cloud Controller]
    CC -->|GET /v2/catalog| B[Spring Cloud Service Broker]
    B --> CAT[Catalog and Plans]
    CC -->|Provision / Bind / Update / Deprovision| B
    B --> DB[(Broker Database)]
    B --> AD[Backend Adapter]
    AD --> R[Database / Queue / Cloud Resources]
    CLI -->|Marketplace / Service commands| CC
~~~

Key components:

| Component | Responsibility |
|---|---|
| Cloud Foundry CLI | Sends administrative commands and service requests to Cloud Controller |
| Cloud Controller | Stores broker registration, reads catalog, manages service offering/plan access, and orchestrates lifecycle |
| Service broker | Implements the OSB API, authenticates the platform, manages instances/bindings, and calls backends |
| Broker database | Stores catalog identity, instances, bindings, operations, and resource references |
| Backend adapter | Integrates concrete systems such as PostgreSQL, Redis, RabbitMQ, or cloud providers |

The registration flow does not mean Cloud Foundry deploys the broker application for you. First the broker must be deployed and expose a URL reachable by Cloud Controller. Only then does the administrator register the URL and credentials with Cloud Controller.

## 2. Preparing the Broker Before Registration

Before running `cf create-service-broker`, satisfy the following prerequisites:

- The Spring Boot application is built and deployed.
- The broker has a stable route reachable from Cloud Controller's network.
- The OSB API catalog endpoint returns valid data.
- The broker enforces authentication as agreed with the platform.
- A valid TLS certificate is configured if using HTTPS.
- The backend adapter and database are configured.
- Service and plan IDs remain stable across deployments.
- Logging, health checks, and monitoring are in place for operations.

Example broker URL:

~~~text
https://service-broker.example.com
~~~

Cloud Controller calls OSB API endpoints relative to the registered URL, such as `/v2/catalog`. Therefore, verify that the base URL, route, and path mapping match the application. Do not register an admin page or health endpoint URL instead of the broker API.

### 2.1. Verifying the Catalog Endpoint

Before registering, use an HTTP client to call the catalog with the configured credentials:

~~~http
GET /v2/catalog HTTP/1.1
Host: service-broker.example.com
Authorization: Basic <broker-username-and-password>
X-Broker-API-Version: <supported-version>
Accept: application/json
~~~

An illustrative catalog:

~~~json
{
  "services": [
    {
      "id": "4d2c1d7a-0c52-4c42-9e33-18f6b38a2a11",
      "name": "managed-postgresql",
      "description": "PostgreSQL database service managed by the broker",
      "bindable": true,
      "plans": [
        {
          "id": "8c0e9f3d-7a8a-4b24-9d62-2d65e3c6f010",
          "name": "standard",
          "description": "Standard PostgreSQL plan"
        }
      ]
    }
  ]
}
~~~

The IDs in the example are illustrative identifiers. In a real deployment, service IDs and plan IDs must be unique, stable, and never generated as fresh UUIDs on every application startup. Cloud Controller stores and references these identifiers when managing service offerings and instances.

Check additionally:

- `name` is clear and stable.
- `description` accurately describes the service.
- `bindable` reflects whether the broker supports binding.
- Each plan has a stable ID and name.
- Plan metadata and capabilities accurately reflect actual functionality.
- The catalog contains no credentials or secret backend details.
- The endpoint returns proper JSON and status codes per the OSB API.

### 2.2. Verifying Authentication and TLS

If the broker uses HTTP Basic auth, Cloud Controller sends the credentials configured during registration on requests to the broker. The broker must verify them on every protected endpoint, not just the catalog.

Prefer HTTPS with a valid certificate. Avoid unencrypted HTTP over untrusted networks because broker credentials can be exposed. If the environment uses an internal CA, ensure Cloud Controller trusts the certificate chain according to platform configuration.

## 3. Preparing Credentials for the Broker

Cloud Foundry needs a credential pair to authenticate when calling the broker. These are credentials between the platform and the broker, not credentials that end applications use to connect to PostgreSQL or Redis.

Create a dedicated service account for Cloud Controller:

- A username dedicated to broker registration.
- A sufficiently strong random password.
- Permissions limited to accessing the broker's OSB API.
- Not shared with database admin accounts or user accounts.
- A rotation and credential update procedure in place.

Illustrative environment configuration example for a Spring application:

~~~yaml
broker:
  security:
    username: BROKER_API_USERNAME
    password: BROKER_API_PASSWORD
~~~

This is an application configuration defined by the development team, not a mandatory default property of Spring Cloud Open Service Broker. Wire it to the project's actual security configuration and supply values through a secret store or the deployment environment's security mechanism.

Never commit passwords into Git, Docker images, or shared manifest files. When credentials need updating, coordinate changes on both the broker and Cloud Controller so there is no window where the two sides use different values.

## 4. Logging In and Targeting the Cloud Foundry API Endpoint

Before registering the broker, the operator must log in to the right Cloud Foundry foundation and target an appropriate organization/space for verification steps.

~~~bash
cf api https://api.example-cf.com
cf login
cf target -o platform-ops -s broker-validation
~~~

Meaning:

- `cf api` selects the foundation's API endpoint.
- `cf login` authenticates the operator.
- `cf target` selects the organization and space for target-dependent CLI operations.

Registering a service broker is an administrative operation. The CLI account requires an appropriate role, typically foundation administrator privileges. Regular developers cannot register a global broker on their own.

Verify the target before running administrative commands to avoid operating on the wrong foundation or organization. The `cf create-service-broker` command registers the broker at platform scope; granting an organization permission to use an offering is performed in a separate step.

## 5. Registering the Broker with cf create-service-broker

CLI syntax:

~~~bash
cf create-service-broker BROKER USERNAME PASSWORD URL
~~~

Example:

~~~bash
cf create-service-broker spring-cloud-broker broker-cf-user "<broker-password>" https://service-broker.example.com
~~~

Parameters:

| Parameter | Meaning |
|---|---|
| BROKER | The broker's registration name in Cloud Foundry |
| USERNAME | Username Cloud Controller uses when calling the broker |
| PASSWORD | Corresponding password |
| URL | Base URL of the broker's OSB API |

The registration name `spring-cloud-broker` is an administrative name in Cloud Foundry. It differs from the service offering name in the catalog, such as `managed-postgresql`.

After the command succeeds, Cloud Controller saves the registration and can access the broker's catalog. The CLI may display a broker creation success message. However, you still need to check the catalog and service access in the subsequent steps.

Do not place real passwords in documentation, shared shell history, or CI logs. When running in a real environment, use secret management or secure credential entry mechanisms supported by the CLI and environment.

### 5.1. Verifying the Registered Broker

Use the command:

~~~bash
cf service-brokers
~~~

This command lists registered brokers and confirms the broker name appears in the list. This checks registration at platform level; it does not yet prove that users in an organization can see the service offering.

If the broker does not appear:

- Check that the CLI user has administrator privileges.
- Check that the command ran against the right foundation.
- Read error messages from Cloud Controller.
- Verify the broker URL and credentials.
- Check routing and TLS from Cloud Controller's network perspective.

## 6. Granting Access to Service Offerings and Plans

Registering a broker and exposing services to organizations are two separate actions. After the broker registers successfully, Cloud Controller reads the catalog to learn offerings and plans. An administrator still needs to enable service access for the desired organizations or scopes.

Check current access:

~~~bash
cf service-access
~~~

Enable access for a service offering:

~~~bash
cf enable-service-access managed-postgresql
~~~

To enable only a single plan:

~~~bash
cf enable-service-access managed-postgresql --plan standard
~~~

To enable only for a single organization:

~~~bash
cf enable-service-access managed-postgresql --org product-team
~~~

Options can be combined according to the syntax of the CF CLI version in use. Check `cf help enable-service-access` on the target CLI if versions differ.

After enabling, developers within the authorized scope can find the service in the marketplace. If an offering or plan has not been enabled, `cf marketplace` may not show that service for the current organization.

### 6.1. Inspecting the Marketplace

~~~bash
cf marketplace
~~~

This command shows the service offerings the current user is permitted to access. Verify:

- Service names match the catalog.
- Descriptions display properly.
- Enabled plans appear.
- Plans without granted access do not appear in that organization's scope.

If the broker is registered but the marketplace shows no service, check service access before concluding the catalog is broken.

## 7. Creating a Service Instance from the Marketplace

Once the offering and plan are enabled, developers can create an instance:

~~~bash
cf create-service managed-postgresql standard orders-db
~~~

Where:

- `managed-postgresql` is the service offering name.
- `standard` is the plan name.
- `orders-db` is the instance name in Cloud Foundry.

If the service supports parameters, you can pass a JSON file:

~~~bash
cf create-service managed-postgresql standard orders-db -c service-config.json
~~~

Example configuration file:

~~~json
{
  "storage_gb": 100,
  "backup_enabled": true,
  "region": "ap-southeast-1"
}
~~~

The broker must validate parameters against the service/plan schema and policy. Never trust configuration file data as valid simply because Cloud Foundry sent the request.

Cloud Controller sends the provision request to the broker. If the operation finishes synchronously, the broker returns a completion response per the OSB API. If the broker requires async processing and the client accepts incomplete operations, the broker can return 202 with an operation token; Cloud Controller will track state via `last_operation`.

### 7.1. Monitoring Instance Creation

~~~bash
cf service orders-db
~~~

This command shows the service instance status and operation details according to CLI/platform capabilities. If provisioning is asynchronous, wait until Cloud Foundry reports that the instance was created successfully.

If it fails:

- Read the message from the CLI.
- Inspect operation records and broker logs.
- Verify whether Cloud Controller can reach `last_operation`.
- Check whether backend resources were partially created.
- Use reconciliation or compensation to handle orphaned resources.

Do not repeatedly send `create-service` just because an operation is still running. Monitor the current operation first.

## 8. Binding the Service to an Application

If the catalog declares the service `bindable`, a developer can bind the instance to an application:

~~~bash
cf bind-service orders-api orders-db
~~~

Cloud Controller sends a bind request to the broker. The broker creates or issues dedicated credentials for the binding, such as a database username/password, URI, or token.

With Cloud Foundry, binding information is typically provided to the application via the `VCAP_SERVICES` environment variable after the application is restaged or restarted as required by the platform.

Inspect environment variables:

~~~bash
cf env orders-api
~~~

Illustrative example of an entry structure in `VCAP_SERVICES`:

~~~json
{
  "managed-postgresql": [
    {
      "name": "orders-db",
      "label": "managed-postgresql",
      "plan": "standard",
      "credentials": {
        "uri": "jdbc:postgresql://db.example.internal:5432/orders",
        "username": "<binding-user>",
        "password": "<binding-password>"
      }
    }
  ]
}
~~~

Do not put real credentials in logs or documentation. Applications should read binding credentials from `VCAP_SERVICES` or a platform-supported binding mechanism instead of hardcoding endpoints and passwords.

### 8.1. Testing Unbind and Deprovision

When the application no longer needs the binding:

~~~bash
cf unbind-service orders-api orders-db
~~~

The broker must revoke the principal or credentials for that exact binding. Unbind must not delete the service instance if other consumers remain.

When the instance is no longer needed:

~~~bash
cf delete-service orders-db
~~~

Cloud Controller sends a deprovision request to the broker. The broker reclaims instance resources per policy, handles async processing if supported, and keeps enough state for retries/reconciliation.

## 9. Updating Broker Details

When routes or credentials change, you can update the registration with:

~~~bash
cf update-service-broker BROKER USERNAME PASSWORD URL
~~~

Example:

~~~bash
cf update-service-broker spring-cloud-broker broker-cf-user "<new-broker-password>" https://service-broker.example.com
~~~

Safe credential rotation process:

1. Create or configure new credentials on the broker.
2. Allow the broker to authenticate the new values.
3. Update the Cloud Foundry registration using `cf update-service-broker`.
4. Verify the catalog and a safe request.
5. Revoke old credentials after confirming Cloud Controller is using the new configuration.

If changing the URL, deploy the new route and verify TLS/networking before updating the registration. Avoid deleting the old route before Cloud Controller switches to the new URL.

### 9.1. Changing the Catalog

When updating the catalog:

- Preserve service IDs and plan IDs of existing offerings/plans.
- Do not change IDs merely because a description changed or metadata was added.
- Only publish a new plan when the backend can provision and manage it.
- Do not remove a plan with active instances without a migration plan.
- Verify service access after the catalog changes.

The catalog is a contract between the broker and the platform. Changing IDs can cause Cloud Controller to treat an existing offering/plan as a different identifier and disrupt the lifecycle of existing instances.

## 10. Deleting or Decommissioning a Broker

When decommissioning a broker, identify all remaining managed service instances and bindings beforehand. Deleting a broker registration does not mean backend resources have been reclaimed.

A safe decommissioning process:

1. Disable new access grants for offerings/plans per policy.
2. Notify and handle active instances.
3. Unbind consumers according to procedure.
4. Deprovision instances via the OSB API or a migration process.
5. Confirm backend resources have been handled.
6. Only when no dependencies remain does the administrator delete the broker registration using the appropriate CLI command.

Administrative command:

~~~bash
cf delete-service-broker spring-cloud-broker
~~~

Exact behavior when service instances or offerings still exist depends on the Cloud Controller and CLI versions. Check platform preconditions before proceeding. Do not use a purge service offering operation as a quick cleanup without clearly assessing the impact on existing instances and data.

## 11. Security and Networking

The broker must be reachable by Cloud Controller, yet it should not expose backend administrative privileges across the entire platform network.

Principles:

- Use HTTPS with valid certificates.
- Use dedicated credentials per broker registration.
- Store passwords in a secret store or equivalent security mechanism.
- Allow only Cloud Controller and authorized components to call the OSB API.
- Do not expose internal admin endpoints on public routes.
- Authenticate every protected OSB request.
- Verify tenant/ownership before modifying instances or bindings.
- Restrict backend service account permissions.
- Write audit logs while masking sensitive credentials and parameters.

If the broker runs inside Cloud Foundry, verify network policies, security groups, and routing so Cloud Controller can reach the broker route. Do not test only by calling the URL from a developer's laptop; the network path from Cloud Controller may differ.

## 12. Diagnosing Broker Registration and Usage Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `cf create-service-broker` returns 401 | Wrong broker credentials or mismatched security config | Check username/password and Basic Auth |
| CLI reports inability to reach broker | Wrong route, DNS, TLS, or network | Check the URL from an environment Cloud Controller can reach |
| Broker registers but catalog fails | Invalid JSON or catalog endpoint error | Call `GET /v2/catalog` and inspect broker logs |
| `cf service-brokers` shows broker but marketplace has no service | Service access not enabled or catalog has no offerings | Check `cf service-access` and the catalog |
| Service appears but plan cannot be created | Plan metadata or backend provisioning error | Check plan ID, parameters, and provision logs |
| `cf create-service` stays pending too long | Worker/operation stuck or `last_operation` error | Check operation, queue, worker, and polling endpoint |
| Bind fails | Service is not `bindable` or backend credential creation error | Check `bindable`, binding handler, and backend adapter |
| App does not see credentials | Binding incomplete or app not restaged/restarted | Check `cf service`, `cf env`, and app status |
| Unbind succeeds but credentials still work | Backend principal not revoked | Check revoke logic and resource ownership |
| Update broker fails | New URL/credentials invalid | Check route and broker configuration before rotating |

### 12.1. Checking Logs and Operations

If the broker is a Cloud Foundry application, use the CLI to view logs by broker app name:

~~~bash
cf logs spring-cloud-broker --recent
~~~

If the broker runs on another platform, use that environment's logging/tracing system. Search by correlation ID, instance ID, or operation ID; never put passwords or tokens into log queries.

For asynchronous operations, verify:

- Has the operation been durably persisted?
- Was the outbox event published?
- Did a worker claim the operation?
- Did the backend create or delete the resource?
- Does `last_operation` return the right state?
- Are retries or compensations pending?

## 13. Testing Registration in a Non-Production Environment

Before exposing the broker to real organizations, test it in a sandbox foundation or org.

A checklist:

- [ ] Broker app is deployed and the HTTPS route works.
- [ ] `GET /v2/catalog` returns a valid catalog.
- [ ] Cloud Controller authenticates broker credentials.
- [ ] `cf create-service-broker` succeeds.
- [ ] `cf service-brokers` lists the broker.
- [ ] `cf service-access` displays appropriate permissions.
- [ ] `cf enable-service-access` enables the intended offering/plan.
- [ ] `cf marketplace` displays the expected service and plan.
- [ ] `cf create-service` creates an instance.
- [ ] `cf service` shows provisioning status.
- [ ] `cf bind-service` issues credentials to the right consumer.
- [ ] Application can read binding credentials.
- [ ] `cf unbind-service` revokes the exact principal.
- [ ] `cf delete-service` properly deprovisions the instance.
- [ ] Request retries do not create duplicate resources or bindings.
- [ ] Logs and audits contain no secrets.

Use test data and dedicated backend resources. Never test deprovisioning by pointing at a database serving production.

## 14. End-to-End Deployment Procedure

A repeatable procedure for every broker deployment:

1. Build and deploy the Spring Cloud Service Broker.
2. Configure the route, TLS, credentials, and backend connectivity.
3. Verify health and `GET /v2/catalog`.
4. Log in to the right Cloud Foundry foundation with an admin account.
5. Run `cf create-service-broker` with name, credentials, and base URL.
6. Confirm with `cf service-brokers`.
7. Inspect the catalog and service access.
8. Run `cf enable-service-access` for the required offering/plan and organization.
9. Confirm with `cf marketplace`.
10. Create a test service instance with `cf create-service`.
11. Monitor with `cf service`.
12. Bind an application and inspect `VCAP_SERVICES`.
13. Test unbind, deprovision, and request retries.
14. Inspect logs, operations, audits, and backend resources.
15. Only after verification open access to other organizations.

## Conclusion

Registering a service broker with Cloud Foundry is the process of connecting a deployed OSB API endpoint to Cloud Controller. `cf create-service-broker` stores the registration name, credentials, and base URL so the platform can call the broker; `cf enable-service-access` determines which organizations may use offerings and plans; `cf marketplace` confirms the service is visible.

In Spring Cloud Service Broker, ensure the catalog has stable IDs, the HTTPS endpoint is reachable from Cloud Controller, credentials are managed securely, and provision/bind/unbind/deprovision handlers work properly. After registration, test the entire lifecycle from marketplace to backend and prepare procedures for rotating credentials, updating the catalog, monitoring operations, and safely decommissioning the broker.
