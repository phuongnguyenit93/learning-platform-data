# Distinguishing Released Features from Version-Dependent Extensions

When implementing a service broker according to the Open Service Broker API (OSB API), a feature described in the documentation is not necessarily usable immediately on every platform. That feature might belong to a released protocol version, be an optional capability that the broker must advertise, appear only in a newer OSB API version, or be a vendor-specific extension. Spring Cloud Open Service Broker also has its own release lifecycle, so the fact that the protocol defines a feature does not mean the framework version in use already supports it completely.

In the **SPRING_CLOUD_SERVICE_BROKER** module, distinguishing these categories helps design catalogs accurately, choose the right library version, avoid sending requests the broker cannot process, and maintain compatibility with Cloud Foundry, Kubernetes, or other platforms. This lesson focuses on identifying support levels and verifying them before introducing a feature into production.

## 1. Four Concepts to Separate

**Released specification feature** is behavior defined in an official OSB API release. The specification describes endpoints, data fields, applicability conditions, and how clients and brokers exchange messages. When stating which protocol version a feature belongs to, rely on the documentation or release notes of that exact version.

**Optional capability** is a feature standardized in the specification but not mandatory for every broker to provide. A broker should only advertise a capability once it has implemented the contract properly and can sustain that behavior. For example, one broker may support updating service instances or retrieving instance info, while another supports only provision, bind, and deprovision.

**Version-dependent feature** is a feature available only at a specific protocol, framework, or platform version level. An older component may not recognize new fields, new endpoints, or new processing rules. Upgrading one component does not automatically upgrade the remaining components.

**Vendor-specific extension** is behavior or data outside the standard OSB API contract that is meaningful only to a specific broker, provider, or platform. Extensions can be useful, yet clients must not assume other brokers understand them.

These four concepts are not mutually exclusive. A feature can already be released in the specification while remaining optional for brokers. A broker can also provide vendor-specific extensions alongside standard features.

## 2. The Released OSB API Baseline Layer

The OSB API standardizes the contract between a platform and a service broker. A service provisioning workflow typically includes these operation groups:

| Operation Group | Purpose | Role in the Lifecycle |
|---|---|---|
| Catalog | Return the list of services and plans | Tells the platform what the broker can provide |
| Provision | Request creation of a service instance | Initiates resource allocation |
| Last operation | Query the status of an asynchronous operation | Tracks progress of provision, update, or deprovision |
| Bind | Request access details for a consumer | Enables applications to use the service instance |
| Unbind | Revoke a binding | Revokes a consumer's permissions or credentials |
| Deprovision | Request reclamation of a service instance | Ends the resource lifecycle |
| Update | Request changes to a service instance | Adjusts plan or configuration when supported |

API v2 endpoints have familiar shapes such as:

~~~http
GET /v2/catalog
PUT /v2/service_instances/{instance_id}
GET /v2/service_instances/{instance_id}/last_operation
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}
DELETE /v2/service_instances/{instance_id}
PATCH /v2/service_instances/{instance_id}
~~~

These are general shapes for identifying operation groups. Exact HTTP methods, query parameters, request bodies, response codes, and applicability conditions must be cross-checked against the OSB API version jointly supported by the platform and broker. For instance, update does not mean every service allows changing plans or arbitrary parameters.

A broker must implement the mandatory operations of the contract it advertises. For optional operations or capabilities, the broker advertises and accepts requests only after implementing support. Clients must rely on the advertised contract and capabilities rather than inferring support simply because an endpoint exists in documentation.

### Protocol Version and Library Version Are Two Different Things

API v2 is the major version line of the protocol. Across releases within that line, the specification can add fields, capabilities, or processing rules. Consequently, merely seeing the `/v2` path is insufficient to conclude every subsequently added feature is supported.

In exchanges between platform and broker, check the version signaling mechanism used by the OSB API version in force, including the protocol version header when present in the deployment contract. A version header does not automatically turn an old broker into a new one; it merely lets both sides establish protocol context and apply matching rules.

Spring Cloud Open Service Broker is the server-side implementation library. A library version may support a specific subset of OSB API features, add support after the spec is published, or not yet expose convenience APIs for a newer case. Therefore, inspect the documentation for the exact Spring Cloud Open Service Broker version in your project rather than inferring support from the library name or desired OSB API version.

## 3. Identifying Optional Capabilities in the Catalog

The catalog is where the platform learns which capabilities a service or plan supports. Capability flags in the catalog are commitments about behavior provided by the broker.

For example, a service might declare:

~~~json
{
  "services": [
    {
      "id": "managed-database",
      "name": "managed-database",
      "description": "Managed database",
      "bindable": true,
      "plan_updateable": true,
      "instances_retrievable": true,
      "bindings_retrievable": false,
      "plans": [
        {
          "id": "standard-plan",
          "name": "standard",
          "description": "Standard plan",
          "free": false
        }
      ]
    }
  ]
}
~~~

This example illustrates the meaning of several capabilities, not a default configuration for every broker:

- **bindable** indicates whether the service supports creating bindings.
- **plan_updateable** indicates whether the broker supports changing a service instance's plan per the contract.
- **instances_retrievable** indicates whether the broker supports retrieving service instance info.
- **bindings_retrievable** indicates whether the broker supports retrieving binding info.

These capabilities must be verified against the exact schema and OSB API version. Field names may look familiar, yet you should not copy them from an online example and assume every platform sends the corresponding requests.

For example, if the broker declares it does not support binding retrieval, the platform must not rely on the binding retrieval endpoint to recover state. If the broker advertises plan update support, update operations must still obey the conditions, schemas, and policies of the service plan. Capabilities do not replace request validation.

### Schema Fields and Plan-Specific Parameters

The OSB API provides a mechanism to describe schemas for service instance creation, instance updates, and binding creation parameters. This enables the platform to understand the parameter structure expected by the broker.

A concise illustration of the schema concept:

~~~json
{
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "type": "object",
          "properties": {
            "database_name": {
              "type": "string"
            },
            "storage_gb": {
              "type": "integer",
              "minimum": 1
            }
          },
          "required": ["database_name"]
        }
      }
    }
  }
}
~~~

A schema describes valid data for an operation. It does not automatically create a new endpoint, nor does it guarantee every platform version renders or validates schemas identically. The broker must still validate parameters server-side, because clients can send requests directly or bypass the platform's UI.

## 4. Examples of Standardized Features Applied Only When Supported

Several features clearly illustrate the difference between the released contract and actual implementation capability.

### Updating Service Instances

The OSB API defines an update operation for service instances. However, not every service permits plan changes or configuration updates after provisioning.

The broker must declare appropriate update capabilities, describe update parameter schemas if applicable, and reject unsupported changes according to protocol rules. If a plan cannot be changed, clients should not present a plan-switching option as though that operation were always available.

### Retrieving Service Instances and Bindings

Some platforms need to read back instance or binding info to reconcile state. This is a distinct capability that the broker must advertise and implement per the corresponding contract. Do not confuse the broker storing internal data with the broker supporting the public OSB API retrieval endpoints.

### Asynchronous Processing

Provisioning or deprovisioning can take significant time because the broker must call provider APIs, wait for resource creation, or execute multiple steps. The OSB API provides a mechanism allowing the platform to accept an operation that does not finish immediately, then poll status via last operation.

Example:

~~~http
PUT /v2/service_instances/instance-123?accepts_incomplete=true
Content-Type: application/json
~~~

If the broker accepts asynchronous processing, the response informs the platform that the operation was accepted and provides the details needed for tracking. The platform continues polling the last operation endpoint per the contract. If the client does not permit asynchronous operations and the broker cannot complete synchronously, the broker must return an appropriate error rather than pretending provisioning succeeded.

Supporting asynchrony is not just returning HTTP 202. The broker must also persist the operation, maintain consistent state, handle retries, and return an observable terminal result.

### Integration Requirements at the Binding Layer

A service may need to provide additional capabilities such as syslog drain, route forwarding, or volume mount. These capabilities are tied to specified binding requirements and data. They are meaningful only when the broker, platform, and runtime environment jointly support the matching contract.

For example, a broker returning volume mount details does not mean every platform knows how to mount that volume into a workload. Similarly, declaring a capability does not replace checking permissions, configuration, and deployment environment conditions.

### Maintenance Info and Plan Updates

Some OSB API versions add ways to describe plan maintenance info, such as maintenance version details or changes required during updates. This is a classic example of a version-dependent field: a broker should emit that field only when the protocol version and participating components understand its semantics.

Never treat a new field as decorative data. Platforms may use it to decide when, how, or under what conditions to execute resource updates.

## 5. Distinguishing Standard Features from Broker-Specific Extensions

The OSB API allows brokers to receive custom parameters in request sections designated for service-specific configuration. For example, a PostgreSQL broker might accept database name, collation, or connection limits. A Redis broker might accept persistence or quota settings.

These business parameters do not automatically become standard OSB API features. They are the service's configuration contract provided by the broker. The broker must document schemas, default values, limits, and effects of each parameter.

Example:

~~~json
{
  "parameters": {
    "database_name": "orders",
    "storage_gb": 50,
    "backup_window": "02:00-03:00"
  }
}
~~~

Here, the OSB API standardizes the placement and transmission of the `parameters` object in requests. The meaning of `database_name`, `storage_gb`, and `backup_window` is defined by the broker. Another broker might not accept these fields or might use different names and rules.

A vendor-specific extension may appear as:

- Provider-specific configuration parameters.
- Headers or metadata meaningful only in one environment.
- Supplementary administrative endpoints outside the OSB API.
- Custom response fields that specific clients know how to process.
- Custom operational rules such as maintenance schedules, quotas, or backup policies.

Do not place a custom field into a slot reserved by the specification for standard fields and expect other platforms to understand it. When extending, use extension mechanisms permitted by the contract and clearly document scope, versioning, and fallback behavior when clients do not support it.

## 6. Three-Layer Compatibility Matrix

A feature works reliably only when all three participating layers are compatible:

| Layer | What to Verify | Example Questions |
|---|---|---|
| OSB API | Specification version and relevant capability | Does this field or operation belong to the protocol version in use? |
| Spring Cloud Open Service Broker | Library version and programming API | Does the library include the models, handlers, and serializers to support this feature? |
| Deployment platform | Version and integration mode of Cloud Foundry, Kubernetes, or other platform | Does the platform send this request, read this capability, and handle this response? |

For example, the OSB API specification may describe a new field. Yet if the application's Spring Cloud Open Service Broker version has not mapped that field, the broker may fail to read or emit data properly. Conversely, the framework may offer a new programming API while an older platform neither sends the request nor understands the corresponding response.

With Kubernetes, clearly identify the integration mechanism in use. Kubernetes Services and DNS serve discovery; operators, controllers, or service binding mechanisms may manage resources under their own models. Never assume an arbitrary Kubernetes cluster includes an OSB API client out of the box or supports every capability advertised by the broker.

With Cloud Foundry, verify the platform version, broker registration workflow, and the set of OSB API features the platform actually supports. A platform name alone is insufficient to determine compatibility without knowing its version and deployment configuration.

## 7. How to Verify a Feature Before Implementation

When receiving a request to add a feature, verify in this order:

1. **Identify exact name and semantics.** Specify the endpoint, field, capability, or behavior to support. Avoid vague labels like "support update" before knowing which plan, parameters, or metadata updates apply.
2. **Locate the first official specification release defining the feature.** Check that version's release notes and schemas. Determine whether the feature is mandatory, optional, or recommended.
3. **Check the platform's protocol version.** Identify the version header, sample requests, and responses the platform sends or expects.
4. **Check the Spring Cloud Open Service Broker version.** Read documentation for the exact version in use to verify models, handlers, and serialization/deserialization behavior.
5. **Verify capabilities in the catalog.** Advertise a capability only once the broker implements it completely and can sustain behavior across the entire lifecycle.
6. **Check vendor-specific extensions.** Determine which clients understand the data, how it is versioned, how unrecognized fields are handled, and how to avoid colliding with standard fields.
7. **Write contract tests.** Test request/response payloads, HTTP statuses, headers, synchronous or asynchronous states, retries, and cases where the broker does not support the feature.
8. **Deploy backward-compatibly.** When adding fields or capabilities, ensure older clients still receive valid behavior; never silently alter the semantics of existing fields.

A feature tracking matrix helps the development team avoid confusion:

| Feature | OSB API Version | Framework Support | Platform Support | Project Status |
|---|---|---|---|---|
| Catalog and provision | Confirmed per project baseline | Verified | Verified | Confirmed |
| Async provision | Confirmed version and rules | Verified handlers/state | Verified polling | Confirmed |
| Plan update | Confirmed capability and schema | Verified | Verified | Per-service |
| Retrieve binding | Confirmed capability | Verified endpoint | Verified | May be unsupported |
| New maintenance fields | Check introducing version | Check models/serialization | Check usage | Disabled if compatibility missing |
| Broker-specific parameters | Per broker contract | Verify data binding | Requires client understanding parameters | Documented separately |

Statuses in the table are examples of how to track work. The project team must fill in actual versions and test evidence rather than copying illustrative statuses as verified results.

## 8. Example: Safely Adding a Plan Update Capability

Suppose a broker currently offers a standard database plan. The development team wants to allow the platform to upgrade instances to a larger plan.

First, confirm whether the OSB API version supported by the platform defines the exact update behavior needed. Next, check whether the Spring Cloud Open Service Broker version supports handling updates and associated data. Finally, verify whether the platform reads the plan update capability from the catalog and sends properly formatted update requests.

Only when all three layers are compatible should the broker advertise the corresponding capability. Upon receiving a request, the broker must:

- Verify the instance exists and belongs to the right service.
- Verify the target plan belongs to that service and the transition is allowed.
- Validate update parameters against schemas and policies.
- Determine whether the operation can complete synchronously or requires asynchronous processing.
- Persist the operation and state before calling external management systems if needed.
- Handle idempotent retries so resources are not upgraded multiple times.
- Report success only after the provider confirms the desired state.
- Return actionable errors when the target plan is invalid or the provider rejects the change.

If any of the three layers lacks support, the broker should not advertise the capability as though the feature were ready. It can be implemented behind a feature flag or in a staging environment, but clearly control which clients are allowed to use it and never break the public contract.

## 9. Common Mistakes When Managing Versions

**Using new-version docs to write code on an older library.** Newer documentation may mention classes or fields that do not exist in current dependencies. Open the documentation matching your project's exact framework version and verify actual APIs before implementing.

**Assuming a feature in the spec must be supported by every broker.** Many capabilities are optional. Brokers must advertise capabilities accurately, and platforms must respect that information.

**Treating custom parameters as standard fields.** A broker-defined parameter has meaning only within that broker's contract. Clients should not send that parameter to other brokers without a compatibility agreement.

**Enabling a capability before implementation is complete.** Advertising a capability creates expectations for the platform. If handlers, persistence, retries, or provider integration are not ready, operations can fail mid-flight and leave resource state inconsistent.

**Testing only the broker without testing the platform.** A response valid from the broker's perspective does not guarantee the platform will understand or use it. Integration tests must verify both requests sent by the platform and how the platform processes responses.

**Upgrading library versions without checking compatibility changes.** Newer versions may alter programming APIs, dependencies, or data mappings. Read release notes, run contract tests, and validate configuration before upgrading production.

## 10. Implementation Principles in a Spring Cloud Service Broker Project

For applications built with Spring Cloud Open Service Broker, manage the protocol version and library version as two separate pieces of information. Record the specification version the broker commits to supporting, the framework version in use, and the platform versions tested.

The catalog must accurately reflect what handlers can execute. When adding a capability, update catalog descriptions, business logic, state persistence, security, integration docs, and contract tests in sync. If a feature requires custom parameters, document schemas and limits clearly.

For asynchronous operations, persist operation state durably and ensure the last operation endpoint reflects accurate progress. For bindings, protect credentials and verify revocation permissions. For updates, validate plan transitions and handle provider errors. For vendor-specific extensions, version the contract and ensure unsupported clients still receive compliant handling per published rules.

Feature compatibility does not depend solely on having a name in the specification. It depends on the protocol version, framework support level, platform capabilities, and the broker faithfully implementing the contract. Checking all these layers before advertising a capability keeps the service broker operating reliably and avoids making commitments the system cannot yet fulfill.
