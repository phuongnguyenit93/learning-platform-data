# Reading the OSB API Specification: Required, Optional, and Platform Capabilities

In the **SPRING_CLOUD_SERVICE_BROKER** module, a service broker is built according to the Open Service Broker API (OSB API) using Spring Cloud. For the broker to integrate properly with Cloud Foundry, Kubernetes, or another compatible platform, the development team needs to read the OSB API specification as a communication contract with clear rules. This contract defines endpoints, HTTP methods, headers, JSON structures, status codes, retry behavior, and how the broker coordinates with the platform.

An integration error often does not stem from the database or cache provisioning algorithm, but from misunderstanding what is mandatory, what is merely optional, and what depends on platform capabilities. For example, a broker may support asynchronous provisioning, but the platform must indicate that it accepts asynchronous operations. A service may be bindable, but the platform only calls the binding endpoint when the catalog advertises that capability. A broker may provide an instance retrieval endpoint, but only when it declares the corresponding capability.

This lesson walks through how to read the specification layer by layer: from normative terminology, API versions, and headers, to the catalog, lifecycle endpoints, capabilities, error handling, and how to translate that contract into a testable Spring Cloud design.

## 1. The OSB API Specification Is a Two-Sided Contract

The OSB API defines communication between the **platform** and the **service broker**. The platform orchestrates the service lifecycle. The broker receives requests, authenticates them, validates against the catalog, and executes or orchestrates operations on the resource provisioning system. The end application consumes the provisioned service endpoint via binding information.

Three roles must be distinguished:

| Role | Primary Responsibility |
|---|---|
| Platform | Displays the catalog, selects a service plan, sends provision/bind/update/unbind/deprovision requests, tracks operations, and provides bindings to applications |
| Service broker | Publishes the catalog, validates requests, orchestrates the lifecycle, returns binding credentials, persists state, and responds per the OSB contract |
| Service provider | Provisions and operates the actual resources such as databases, caches, message brokers, or service endpoints |

The OSB API does not standardize how a broker creates a database on each provider. It standardizes how the platform asks the broker to create a service instance, bind that instance, modify, or reclaim resources. The broker can use a cloud provider's REST API, SDK, Kubernetes API, or internal tools behind its own adapter.

Therefore, when reading a section in the specification, identify whether it constrains the platform, the broker, or both. A requirement that the platform must send a header does not imply the broker must return that header. Likewise, a capability advertised by the broker in the catalog does not automatically mean every platform supports that capability.

## 2. Understanding MUST, SHOULD, and MAY Correctly

Protocol specifications often use uppercase keywords to express requirement levels. These are normative terms, not ordinary stylistic emphasis.

| Keyword | Implementation Meaning |
|---|---|
| **MUST** / **MUST NOT** | Mandatory requirement. Violating it makes communication non-compliant with the contract. |
| **SHOULD** / **SHOULD NOT** | Strong recommendation. Exceptions may exist, but their impact and rationale must be clearly understood. |
| **MAY** | Permitted option. Implement only when the product requires it and both sides can coordinate. |

For example, if the platform MUST send the API version header, the broker can validate that header at the boundary layer before executing business logic. If an endpoint is only required when a service advertises **bindable: true**, the broker does not need to pretend to support binding for a non-bindable service. If the specification MAY allow a metadata field, the broker can omit that field when no appropriate data is available.

Do not interpret MAY as "should implement just to be complete." Every optional capability carries a cost: additional state to store, additional endpoints to secure, additional retry scenarios, and additional compatibility tests. Only advertise a capability when the implementation genuinely fulfills the specified behavior.

Nor should you interpret SHOULD as an arbitrary option. If you do not follow a recommendation, document the technical reason clearly and check whether platforms assume that behavior.

## 3. Starting with API Version and Headers

### 3.1. The API Version Header

The platform sends the **X-Broker-API-Version** header in requests to the broker to indicate which OSB API version the platform is using. The value has a major/minor version format, for example:

~~~http
X-Broker-API-Version: 2.17
~~~

The number above only illustrates the header format. During implementation, the broker must clearly identify the versions that the library and business logic actually support. Compatibility should not be inferred merely from endpoints sharing the **/v2** path prefix.

The broker needs to validate this header before running any use case. If the version is unsupported, return an error per OSB API versioning rules, typically **412 Precondition Failed**, along with a description clear enough for the platform to know the request cannot be processed under the selected version. Do not silently interpret the request under a different version, because the same payload may have different semantics or validation rules.

A practical implementation strategy is:

1. Parse the header value into major and minor components.
2. Check whether the major version is in the group supported by the broker.
3. Check minor-version-dependent behaviors, especially fields or operations added in later versions.
4. Select the appropriate validator set and serializer.
5. Log the received version with a correlation ID to aid diagnostics.

The version header is part of the contract on every request. Do not check it only on the catalog endpoint and skip it on provision, binding, or deprovision endpoints.

### 3.2. The Originating Identity Header

**X-Broker-API-Originating-Identity** is an optional header that the platform may send to convey the identity of the user or actor initiating the operation. This header typically consists of a platform identifier and a Base64-encoded JSON payload per the OSB API format.

Example of the header format:

~~~http
X-Broker-API-Originating-Identity: cloudfoundry eyJ1c2VyX2lkIjoiLi4uIn0=
~~~

The decoded payload depends on the platform. With Cloud Foundry, it may contain a user ID or identity information following a structure defined by the platform. The broker should parse the header using a controlled parser, enforce size limits, validate the JSON, and preserve the platform context for auditing.

This header supports auditing and authorization by initiator, but it does not replace caller authentication. The broker must still authenticate the platform calling the API via the configured endpoint protection mechanism, such as HTTP Basic Auth over TLS or an equivalent environment authentication mechanism. Never trust the originating identity payload merely because it can be Base64-decoded; Base64 is neither security encryption nor a digital signature.

### 3.3. Headers and Payloads Must Be Validated at the Boundary

OSB requests typically use JSON. The broker should check **Content-Type** for requests with a body, decode JSON, validate required fields, and reject malformed data with appropriate error codes. Headers with security or compatibility significance must be processed before invoking a provider adapter.

A request processing layer can follow this order:

1. Authenticate the platform client.
2. Enforce TLS and network policies at the deployment layer.
3. Validate **X-Broker-API-Version**.
4. Parse originating identity if the header is sent.
5. Validate path parameters and query parameters.
6. Parse JSON and validate the payload according to the operation.
7. Check permissions on the service instance or binding.
8. Invoke the corresponding application service.

This ordering ensures protocol errors are returned consistently and prevents calling the provider when the request does not yet satisfy the contract.

## 4. Reading the Catalog to Know What the Broker Actually Advertises

The catalog endpoint is:

~~~http
GET /v2/catalog
~~~

The broker returns the list of service offerings and plans that the platform can offer to users. The catalog is the contract advertising the broker's capabilities; the platform relies on it to decide which services, plans, and operations are displayed and permitted.

A minimal catalog might look like this:

~~~json
{
  "services": [
    {
      "id": "service-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plan_updateable": false,
      "instances_retrievable": false,
      "bindings_retrievable": false,
      "plans": [
        {
          "id": "plan-small",
          "name": "small",
          "description": "Small database instance",
          "free": false
        }
      ]
    }
  ]
}
~~~

The IDs in the example are illustrative values. In a real system, service IDs and plan IDs must be stable so the platform can recognize the same offering across multiple catalog fetches.

### 4.1. Service Offerings and Service Plans

A service offering describes a type of service, such as PostgreSQL, Redis, or RabbitMQ. A service plan describes a specific configuration or service tier of that offering, such as capacity, connection count, deployment region, or backup policy.

Common fields in a service object include:

| Field | Role |
|---|---|
| **id** | Stable identifier of the service offering |
| **name** | Technical name of the offering |
| **description** | Display description |
| **bindable** | Indicates whether instances of the offering can be bound |
| **plans** | List of plans belonging to the offering |
| **metadata** | Additional metadata, typically for display or integration |
| **tags** | Labels for the platform to categorize or search |
| **requires** | Declares requirements for platform features, if any |
| **dashboard_client** | Dashboard integration details if provided by the broker |
| **plan_updateable** | Indicates whether changing an instance's plan is supported |
| **instances_retrievable** | Indicates whether the broker supports retrieving service instance details |
| **bindings_retrievable** | Indicates whether the broker supports retrieving binding details |

Plans have their own identifiers, names, descriptions, and metadata. Attributes such as **free**, **schemas**, or **maintenance_info** may be used depending on capabilities and API version. Do not add custom fields outside the contract simply because a Spring application can serialize that object.

### 4.2. Capabilities Must Reflect the Implementation

Certain catalog fields are declarations of broker capabilities. For example:

- **bindable: true** means the broker supports the binding flow for that offering.
- **plan_updateable: true** means the broker allows the platform to request plan changes following the API's update rules.
- **instances_retrievable: true** means the broker provides the specified instance retrieval behavior.
- **bindings_retrievable: true** means the broker provides the specified binding retrieval behavior.

Do not declare **true** just so the platform displays more features. If a capability is advertised but the actual endpoint or behavior does not meet it, the platform may invoke an incomplete code path and create inconsistent state.

### 4.3. Optional Fields in the Catalog

**metadata**, **tags**, **dashboard_client**, **schemas**, and **maintenance_info** can help the platform render UI or validate user selections. **requires** can declare that the service needs a platform feature such as syslog drain, route forwarding, or volume mount, depending on the feature set defined by the OSB API.

These fields do not replace validation in the broker. For example, a JSON Schema in the catalog can help the platform render a parameter input form, but the broker must still validate **parameters** when receiving provision or update requests because requests may come from other clients or data may be modified.

## 5. Distinguishing Mandatory and Conditional Endpoints

The OSB API specification defines a core set of lifecycle endpoints. Some endpoints are used by every broker, while others are only needed when an offering advertises the corresponding capability.

| Endpoint | Purpose | When Support Is Needed |
|---|---|---|
| **GET /v2/catalog** | Advertise offerings and plans | Core catalog flow |
| **PUT /v2/service_instances/{instance_id}** | Provision a service instance | Instance provisioning flow |
| **DELETE /v2/service_instances/{instance_id}** | Deprovision an instance | Instance deprovisioning flow |
| **PATCH /v2/service_instances/{instance_id}** | Update an instance or plan | When the broker advertises update support per catalog and API version |
| **PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}** | Create a binding | When the service offering is bindable |
| **DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}** | Revoke a binding | When the service offering is bindable |
| **GET /v2/service_instances/{instance_id}/last_operation** | Query operation progress | When the broker processes asynchronously |
| **GET /v2/service_instances/{instance_id}** | Retrieve an instance | When **instances_retrievable** is advertised |
| **GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}** | Retrieve a binding | When **bindings_retrievable** is advertised |

This table helps orient your reading of the spec; each endpoint must still be cross-checked against the OSB API version the broker claims to support. Some capabilities are conditional per service offering, while others depend on whether the platform sends specific parameters or headers.

### 5.1. Provision

The platform sends a request to create an instance using **PUT**:

~~~http
PUT /v2/service_instances/{instance_id}
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

The payload typically contains **service_id**, **plan_id**, the platform context, and user-provided parameters. The identifier fields tell the broker which offering and plan were selected; context indicates the organization or environment scope the instance belongs to.

Example payload:

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-small",
  "context": {
    "platform": "kubernetes",
    "namespace": "payments"
  },
  "parameters": {
    "storage_gb": 20
  }
}
~~~

The broker needs to check whether the service ID and plan ID exist in the catalog, whether the parameters are valid for the plan, and whether the caller has permission to create resources in that context. The instance ID in the URL is the identifier the platform uses for the resource; the broker should persist the mapping between this ID and the actual resource ID at the provider.

### 5.2. Update

Updating a service instance uses **PATCH /v2/service_instances/{instance_id}**. The payload can describe the new plan, changed parameters, and previous values per the API version's contract.

An update can change capacity, configuration, version, or service tier. The broker must verify the advertised capability, compatibility limits, and the provider's ability to perform the change. A change may complete synchronously or require asynchronous processing.

Do not treat every field in the payload as a request to overwrite the entire configuration. PATCH carries partial update semantics per the contract; the application service must distinguish omitted fields from fields sent with empty or default values.

### 5.3. Deprovision

The platform sends **DELETE /v2/service_instances/{instance_id}** when an instance is no longer needed. The broker verifies the instance belongs to the caller's scope, checks its state, and orchestrates resource release at the provider.

Deprovision should be designed to be idempotent. A repeated request caused by platform retries must not cause additional destructive side effects. If the resource has already been released, the broker needs to return a result consistent with OSB API rules and the persisted state.

### 5.4. Binding and Unbinding

When an offering has **bindable: true**, the platform can send:

~~~http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
~~~

The broker creates an identity or credential for the consumer, stores binding metadata, and returns connection details. For example:

~~~json
{
  "credentials": {
    "hostname": "db.internal",
    "port": 5432,
    "database": "app",
    "username": "app_user",
    "password": "example-secret"
  }
}
~~~

The password value above is illustrative only. Never write real credentials to logs, traces, exceptions, or documentation. When unbinding, the platform calls **DELETE** on the same resource path. The broker revokes the exact credentials for that binding and updates state.

Bindings may need to distinguish consumers by app GUID, namespace, workload, or context. A single service instance can have multiple independent bindings. Therefore, a single shared administrative credential should not be used for all applications.

## 6. Asynchrony Is an Agreement Between Platform and Broker

Provision, update, or deprovision operations can take considerable time because they must wait for the provider to create resources, configure networking, provision DNS, or run migrations. The OSB API allows brokers to process these operations asynchronously.

The platform signals its ability to accept asynchronous processing via a query parameter:

~~~http
PUT /v2/service_instances/{instance_id}?accepts_incomplete=true
~~~

If the broker needs to execute asynchronously while the request does not permit it, the broker must reject the request per API rules rather than silently returning success. When the platform permits it, the broker may return **202 Accepted** along with an operation identifier:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "provision-001"
}
~~~

The platform uses the operation identifier to poll:

~~~http
GET /v2/service_instances/{instance_id}/last_operation?operation=provision-001
~~~

The broker returns a state such as **in progress**, **succeeded**, or **failed**, along with a description if needed. The platform continues polling per its policy until the operation finishes.

Two points must be distinguished:

- **accepts_incomplete=true** is the platform's signal that it accepts an asynchronous operation for that request.
- Whether the broker actually returns **202 Accepted** is a decision based on the operation's execution capability and state.

Asynchrony in the OSB API is a contract at the service instance lifecycle level. It does not mean the Spring application must use reactive programming. WebFlux, Reactor, or queues are internal implementation choices inside the broker; the platform only observes HTTP responses and operation state per the OSB API.

Not every operation can be turned into a background operation. The specification defines specific async scopes; binding/unbinding operations are typically processed synchronously. During implementation, check the exact spec version and do not arbitrarily extend async behavior to endpoints where the platform has no corresponding tracking workflow.

## 7. Platform Capabilities and How the Broker Advertises Them

The OSB API is designed so multiple platforms can integrate with the same broker, though that does not mean every platform supports every feature identically.

| Capability | How Expressed in the Contract | How the Broker Should Handle It |
|---|---|---|
| Catalog provision | **GET /v2/catalog** | Return consistent offerings and plans |
| Binding | **bindable** in service | Only accept bindings when the offering supports it |
| Plan update | **plan_updateable** | Validate plan changes and compatibility limits |
| Instance retrieval | **instances_retrievable** | Provide the corresponding retrieval endpoint |
| Binding retrieval | **bindings_retrievable** | Provide the corresponding retrieval endpoint |
| Asynchronous operations | **accepts_incomplete=true** per request | Only return async responses when both request and broker allow it |
| Platform context | **context** in request | Persist and properly use tenant/platform context |
| Platform-dependent features | **requires** in service metadata | Advertise requirements matching the capabilities the service needs |
| Configuration parameters | **parameters** and schemas if advertised | Validate independently at the broker |
| Maintenance | **maintenance_info** when supported | Validate maintenance changes and upgrade conditions |

### 7.1. context and Ownership Scope

The platform may send **context** so the broker understands the environment in which the service instance or binding is created. For example, Cloud Foundry may pass organization and space information; Kubernetes integration may pass cluster, namespace, or tenant information depending on the chosen integration.

The broker should store the necessary context alongside the service instance. When receiving update, bind, or deprovision requests, the broker checks whether the caller has permission to operate on the stored context. Do not simply trust the new context in the request while ignoring comparison against original ownership.

Legacy fields such as **organization_guid** and **space_guid** may appear in some older integrations. When supporting multiple platforms, an adapter layer is needed to convert platform-specific structures into a unified internal context model.

### 7.2. requires and Platform Features

A service may depend on capabilities provided by the platform, such as syslog drain, route forwarding, or volume mount. The broker declares these requirements in the catalog so the platform knows whether it can support the offering.

This must be read from both sides: the broker describes the requirements, and the platform decides whether it can satisfy them. Do not advertise a service requiring volume mounts and assume every platform has an equivalent mount mechanism.

### 7.3. Schemas and Parameters

A plan may advertise schemas for provision, update, or binding parameters so the platform can build forms or validate input. However, advertised schemas do not replace server-side validation. The broker must verify:

- Whether required fields are present.
- Whether data types are correct.
- Whether values fall within plan limits.
- Whether a parameter is disallowed for the current plan or version.
- Whether sensitive parameters are handled and stored securely.

If the broker does not support a parameter, it should return an error with a clear description per the contract rather than silently ignoring it and creating a configuration different from what the user requested.

## 8. HTTP Codes and Error Structure

HTTP status codes are part of the protocol. Platforms typically use the status code to decide whether to retry, poll, report an error to the user, or continue the workflow.

| Status Code | Common Meaning in Broker Communication |
|---|---|
| **200 OK** | Synchronous operation completed or read request succeeded |
| **201 Created** | Resource such as a service instance or binding was created |
| **202 Accepted** | Operation was accepted for asynchronous processing |
| **400 Bad Request** | Request is malformed or missing valid data |
| **401 Unauthorized** | Caller has not provided valid authentication |
| **403 Forbidden** | Caller lacks permission to perform the operation |
| **404 Not Found** | Resource with the requested identifier was not found |
| **409 Conflict** | State or identifier conflicts with an existing resource |
| **412 Precondition Failed** | Version condition or precondition was not met |
| **422 Unprocessable Entity** | Payload is structurally valid, but the request cannot be processed under current conditions/capabilities |
| **5xx** | Error on the broker side or downstream dependencies |

Specific status codes must follow the endpoint and OSB API version; do not apply this table as a blanket replacement for the entire specification. For example, **202** is only appropriate when the operation is genuinely accepted asynchronously; do not use it as a generic response for every request written to the database.

Error responses typically include a **description** field to help the platform or operator understand the issue. Error descriptions must be helpful enough without leaking passwords, tokens, connection strings, sensitive request contents, or exploitable internal details.

For example:

~~~json
{
  "description": "The requested service plan is not available for this instance."
}
~~~

The broker should normalize errors from the provider adapter into business errors and HTTP responses per OSB. Provider timeout errors can be retried internally; non-existent plan errors are typically request errors that the user must fix. Do not convert every exception into **500**, because the platform will struggle to distinguish retryable errors from permanent errors.

## 9. Reading the Specification as a Process Rather Than Just Reading Endpoints

A systematic reading approach helps uncover constraints scattered across endpoint definitions, headers, catalog entries, and responses.

### Step 1: Lock Down the Version

Record the OSB API versions the broker claims to support and validate the version header on every request. Mark endpoints or fields that only exist in specific minor versions.

### Step 2: Read the Data Model

Locate the definitions of service, plan, service instance, service binding, context, and operation. For each field, note:

- Is it required?
- What is its data type?
- Who generates the value?
- Is the value stable across retries?
- Does it contain sensitive data?
- Does it depend on a capability or version?

### Step 3: Build an Endpoint Matrix

For each endpoint, record the HTTP method, path, query parameters, headers, request body, response body, status codes, and invocation conditions. Do not record just the path; **accepts_incomplete**, the operation key, and capabilities can completely change how it is processed.

### Step 4: Mark Capabilities

Separate capabilities into three groups:

1. Always supported by the broker as baseline.
2. Supported by the broker only when the offering or plan advertises the corresponding condition.
3. Requires the platform to send a signal or support a feature for the workflow to execute.

### Step 5: Read Error Cases as Well

For each endpoint, read success responses, asynchronous responses, and error codes. Determine which cases the platform may retry, which cases require fixing the request, and which cases require checking operation state before resending.

### Step 6: Write Contract Tests

Translate each MUST requirement into at least one test. For SHOULD, document the chosen behavior and the rationale if omitted. For MAY, only create tests if the broker declares support for that capability.

## 10. Mapping the OSB Contract to Spring Cloud Service Broker

Spring Cloud Open Service Broker provides abstractions for a Spring application to implement the broker API. When applying the library, maintain clear boundaries:

- The OSB integration layer receives requests, maps payloads, and returns responses per the contract.
- The application service handles business rules for catalog, instances, bindings, and operations.
- The repository persists durable state.
- The provider adapter calls the API or SDK of the actual provisioning system.
- The security layer authenticates the platform, checks permissions, and protects credentials.

Do not put all database creation logic inside controllers or HTTP handlers. If the provider's API changes, only the relevant adapter should change; the OSB contract and application services remain stable.

A responsibility mapping table you can use during design:

| OSB Behavior | Recommended Spring Component |
|---|---|
| **GET /v2/catalog** | Catalog service |
| Provision instance | Service instance service and lifecycle coordinator |
| Update instance | Update use case and provider adapter |
| Deprovision instance | Deprovision use case |
| Create binding | Binding service and credential provider |
| Delete binding | Unbind use case |
| Last operation | Operation query service and operation repository |
| Version/header validation | API filter or security/interceptor layer |
| Originating identity | Identity parser and audit context |

An example of a version header check at the boundary layer can be modeled as follows:

~~~java
public record OsbApiVersion(int major, int minor) {
    public static OsbApiVersion parse(String value) {
        if (value == null || !value.matches("\\d+\\.\\d+")) {
            throw new IllegalArgumentException("Invalid OSB API version");
        }

        String[] parts = value.split("\\.");
        return new OsbApiVersion(
            Integer.parseInt(parts[0]),
            Integer.parseInt(parts[1])
        );
    }
}

public void validateSupportedVersion(String headerValue) {
    OsbApiVersion requested = OsbApiVersion.parse(headerValue);

    if (requested.major() != 2 || requested.minor() > MAX_SUPPORTED_MINOR) {
        throw new UnsupportedOsbApiVersionException(headerValue);
    }
}
~~~

This is an illustrative example of parsing and checking version policy, not a complete implementation of the library. Version support policy must be based on the actual compatibility matrix; if supporting multiple minor versions, compatibility must be checked per field and operation rather than just comparing a single number.

Another example is checking capability before accepting a binding:

~~~java
public BindingDetails bind(BindCommand command) {
    ServiceDefinition service = catalog.requireService(command.serviceId());

    if (!service.bindable()) {
        throw new ServiceNotBindableException(command.serviceId());
    }

    ServiceInstance instance =
        instanceRepository.requireOwnedInstance(command.instanceId(), command.context());

    return bindingCoordinator.createBinding(instance, command);
}
~~~

In production code, exceptions need to be mapped to the status codes and error bodies required by the OSB API. Checking catalog capability and checking permissions on an instance are two separate steps: bindable indicates whether the service supports binding; authorization determines whether the caller has permission to create a binding on a specific instance.

## 11. End-to-End Walkthrough of Reading a Provision Request

Suppose the platform wants to create a PostgreSQL instance using the small plan.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Spring Cloud Broker
    participant C as Catalog/Policy
    participant S as State Store
    participant Q as Worker Queue
    participant R as Resource Provider

    P->>B: PUT /v2/service_instances/{id}
    Note over P,B: X-Broker-API-Version and accepts_incomplete
    B->>B: Authenticate and validate protocol
    B->>C: Check service_id, plan_id, context
    C-->>B: Catalog capabilities and policy
    B->>S: Create instance/operation idempotently
    B->>Q: Send provision command
    B-->>P: 202 Accepted + operation
    Q->>R: Create PostgreSQL resource
    R-->>Q: Resource endpoint and result
    Q->>S: Update status to succeeded
    P->>B: GET last_operation
    B->>S: Read operation state
    S-->>B: succeeded
    B-->>P: 200 OK + state
~~~

At each step, there is a set of protocol requirements to verify:

1. Does the request have a valid version header and a query parameter allowing async?
2. Do the service ID and plan ID exist in the catalog?
3. Is the platform context valid, and does the caller have permission to create the instance?
4. Does a repeated request return the same operation or an appropriate result?
5. If returning **202**, does the broker have an operation ID for the platform to poll?
6. Can the worker retry after a timeout without creating duplicate resources?
7. Does last operation accurately reflect the actual state?
8. Does the error body provide enough diagnostic information without exposing secrets?

If the platform does not accept async, the broker must complete synchronously within an appropriate limit or return an error per the contract. If the provider has already created the resource but the broker failed to persist the result, reconciliation and idempotency must allow the broker to locate the existing resource instead of provisioning another copy.

## 12. Common Mistakes When Reading and Implementing the OSB API

| Misconception | Consequence | Remediation |
|---|---|---|
| Treating MUST, SHOULD, and MAY identically | Missing mandatory requirements or over-implementing | Categorize normative keywords in a checklist |
| Checking version only on the catalog endpoint | Other endpoints process requests under an incompatible version | Validate the header on every request |
| Advertising **bindable: true** without a binding flow | Platform calls bind and receives runtime errors | Only advertise a capability after it is complete and tested |
| Advertising retrieval capabilities without endpoints | Platform cannot synchronize state | Synchronize catalog capabilities with actual endpoints |
| Returning **202** upon queuing a job without persistent operation state | Platform polls indefinitely or gets wrong state | Persist the operation before returning the response |
| Using Base64 originating identity as proof of authentication | Risk of trusting forged data | Authenticate the platform independently and treat the header as untrusted input to validate |
| Returning **500** for all errors | Platform retries incorrectly or cannot guide users | Map validation, authorization, conflict, and provider errors distinctly |
| Ignoring repeated requests | Creating duplicate resources or credentials | Use instance ID, binding ID, and idempotency |
| Relying solely on catalog schemas | Out-of-platform requests may bypass validation | Re-validate at the broker |
| Mixing the API contract with provider SDKs | Changing providers alters OSB handlers | Keep the provider adapter behind the application service |

## 13. Compliance Checklist Before Platform Integration

Before registering the broker with Cloud Foundry, Kubernetes integration, or another platform, verify:

- [ ] The broker declares supported OSB API versions and validates **X-Broker-API-Version** on every request.
- [ ] The catalog returns stable, non-duplicate service IDs and plan IDs and accurately describes capabilities.
- [ ] Every declared capability has a corresponding implementation and contract test.
- [ ] **bindable** accurately reflects support for creating bindings and unbinding.
- [ ] Plan updates are advertised only when the broker can handle changes per API rules.
- [ ] Retrieval endpoints are advertised only when the broker can return consistent data.
- [ ] Async responses are returned only when the request allows it and operation state is queryable.
- [ ] Binding credentials follow least-privilege scope and are protected throughout their lifecycle.
- [ ] Originating identity is safely parsed, attached to audit logs, and never used instead of authentication.
- [ ] Context is persisted alongside resources and verified during update, bind, or deprovision.
- [ ] HTTP codes and error bodies match the error category and endpoint.
- [ ] Retries do not create duplicate resources or credentials.
- [ ] Logs and traces include a correlation ID and contain no secrets.
- [ ] Contract tests cover success, async, retry, conflict, and authentication error cases.

Reading the OSB API specification properly helps the development team establish a clear boundary between mandatory baseline requirements and optional capabilities. When the catalog advertises only what the broker genuinely supports, headers and versions are checked consistently, operations adhere to the response contract, and errors are mapped accurately, a Spring Cloud broker can integrate reliably with multiple platforms without letting provider-specific logic leak into the standard protocol.
