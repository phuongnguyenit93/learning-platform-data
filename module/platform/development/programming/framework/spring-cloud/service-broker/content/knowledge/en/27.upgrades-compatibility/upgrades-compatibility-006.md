# Introducing Optional Features Based on Actual Platform Capabilities

## Objectives and Context

A service broker may implement many features: asynchronous provisioning, plan updates, binding, service instance retrieval, binding retrieval, dashboards, context updates, or specialized binding types such as route forwarding and volume mounts. However, not every platform supports all of these capabilities, and not every backend provider can execute them.

In Spring Cloud Service Broker, enabling a feature must be grounded in the actual capabilities across the entire integration chain: the platform, the OSB API protocol, the broker implementation, the provider backend, and operational procedures. If the broker advertises a feature in the catalog without being able to fulfill the corresponding request, the platform may present invalid choices or create unmanageable instances. Conversely, if the broker disables a feature the backend already supports, users miss out on available functionality.

This lesson explains how to introduce optional features according to actual platform capabilities. It focuses on building a capability matrix, advertising capabilities via the OSB catalog, managing feature flags, testing compatibility, rolling out consistently across broker replicas, and protecting existing resources when configuration changes.

After this lesson, you will be able to:

- Distinguish platform, broker, and provider capabilities.
- Identify which features are standardized in the OSB API and which are custom extensions.
- Publish `bindable`, `plan_updateable`, `requires`, and appropriate metadata/schemas.
- Enable or disable features by platform profile, service, or plan.
- Avoid advertising features when workers, persistence, security, or backend support are missing.
- Roll out feature flags safely and consistently across multiple replicas.
- Maintain compatibility with active instances and in-flight operations when capabilities change.
- Test the catalog, real requests, and behavior when a platform does not support a feature.

## 1. What Is an Optional Feature?

An optional feature is behavior a broker can offer that not every deployment or platform can use. Some capabilities are described directly by the OSB API; others depend on platform or provider integrations.

Examples:

- A broker may handle provisioning synchronously or asynchronously.
- A service may allow bindings or only standalone provisioning.
- A plan may allow updates to another plan.
- A platform may support route services or volume mount bindings.
- A broker may allow retrieving existing instance or binding details.
- A provider may support maintenance versions or a dashboard.
- One deployment may enable context updates, while another lacks a safe policy for them.

Do not treat a list of internal feature flags as proof of platform support. A flag only controls broker code; it does not automatically add support to Cloud Foundry, Kubernetes, OSB clients, or providers.

### 1.1. Capability Must Exist Across the Entire Chain

A feature should be advertised only when all participating components support it:

1. The platform can send and process the corresponding request or metadata.
2. The OSB API version in use defines that behavior.
3. The broker has proper handlers and state management.
4. The provider backend has an API or execution mechanism.
5. Security, retries, auditing, and operations are prepared.
6. Tests verify success, failure, and recovery flows.

~~~mermaid
flowchart TD
    P[Platform capability] --> G{Protocol compatible?}
    G -->|No| X[Do not advertise]
    G -->|Yes| B[Broker implementation]
    B --> H{Handler and state ready?}
    H -->|No| X
    H -->|Yes| R[Provider capability]
    R --> S{Backend operation supported?}
    S -->|No| X
    S -->|Yes| O{Security and operations ready?}
    O -->|No| X
    O -->|Yes| T[Contract and integration tests]
    T -->|Pass| E[Enable and advertise feature]
    T -->|Fail| X
~~~

For example, a broker may be able to create a database via a provider API, yet the provider does not support revoking credentials individually per binding. In that case, the broker can support provisioning, but should not declare the service bindable until a safe way to issue and revoke bindings exists.

### 1.2. Distinguishing Capability, Configuration, and Entitlement

Three concepts must be kept separate:

| Concept | Question |
|---|---|
| Capability | Is the system capable of performing this behavior? |
| Configuration/feature flag | Does the deployment or service enable this behavior? |
| Authorization/access | Is the caller or tenant allowed to use the enabled behavior? |

A platform may support binding and the broker may have an implementation, yet an administrator may disable binding for a plan. Conversely, a tenant lacking permission to use a plan does not mean the broker lost its binding capability.

## 2. Building a Capability Matrix

Before publishing a feature, build a capability table across platform, broker, and provider. This table serves as a configuration decision record, not just an implementation checklist.

Example:

| Feature | Platform | Broker | Provider | Activation condition |
|---|---|---|---|---|
| Catalog and plans | Reads OSB catalog | Has catalog endpoint | No direct dependency | Compatible OSB version |
| Provision | Sends provision request | Has handler and persistence | Has resource creation API | Create and recovery tested |
| Async operation | Supports accepts_incomplete and polling | Has operation store, worker, last_operation | Can handle long-running or async work | Durable retries/idempotency |
| Binding | Has bind flow | Has bind/unbind handlers | Issues/revokes credentials | Complete credential lifecycle |
| Plan update | Supports OSB update | Has validation/state transitions | Has config modification API | Migration/compensation exists |
| Route forwarding | Platform has route service integration | Has corresponding binding semantics | Has route registration backend | Route lifecycle tested |
| Volume mount | Platform supports required binding type | Has corresponding metadata and handlers | Has volume/export capability | Security and mount lifecycle tested |
| Binding retrieval | Platform uses retrieval endpoint | Stores binding data securely | Can reconstruct or fetch data | Proper persistence and authorization |
| Dashboard | Platform can use dashboard URL | Publishes URL and auth flow | Has working dashboard | Secure SSO/sessions |

The capability matrix should be managed per deployment profile or per service/plan if capabilities vary. Do not collapse all platforms into a single `supportsAllFeatures=true` flag.

### 2.1. Platform Capability

Platform capabilities can differ by product, version, configuration, and integration controller.

Examples:

- Cloud Foundry can call the OSB API and coordinate lifecycle requests according to the running Cloud Controller version.
- Kubernetes can use different controllers or adapters to call the broker and deliver binding data into workloads.
- An older Kubernetes integration may support only a subset of features or be incompatible with the current Kubernetes version.
- A platform may support OSB provision/bind while lacking support for a specialized binding type.

Do not infer capability solely from the User-Agent header, platform name, or a context value sent by the caller. Rely on verified platform registrations, validated versions, and integration tests against the exact deployed controller.

### 2.2. Broker Capability

Broker capability must be backed by actual implementation:

- Endpoints and handlers exist.
- The state machine permits the corresponding transitions.
- Persistence stores enough data for retries and recovery.
- Idempotency prevents duplicate side effects.
- Authorization checks the right owner.
- Error mapping conforms to the OSB API.
- Workers or schedulers are bounded and monitored.
- Tests cover success, failure, and restarts.

Adding a boolean to the catalog alone does not give the broker that capability.

### 2.3. Provider Capability

A provider may support an operation without supporting its inverse. For instance, a provider might create users without supporting non-disruptive password rotation, create databases without online resizing, or issue credentials without an API to revoke individual bindings.

Explicitly document:

- Which provider API executes the feature.
- Whether idempotency keys are supported.
- Whether resources can be looked up by request key.
- Whether rollback or compensation is supported.
- Execution duration and quotas.
- Behavior when a timeout occurs after a side effect.
- How permissions are revoked and resources cleaned up.

## 3. Publishing Capabilities via the OSB Catalog

The OSB catalog is the contract platforms use to know which services and plans are available. The broker must declare capabilities accurately on each service or plan rather than only describing them in prose.

Representative fields:

| Catalog field | Meaning |
|---|---|
| bindable | Whether the service supports creating bindings |
| plan_updateable | Whether the service supports changing an instance's plan |
| requires | Platform capabilities needed to support the corresponding binding type |
| schemas | Parameter schemas for create, update, or binding |
| dashboard_client | Dashboard client info if implemented |
| instances_retrievable | Ability to retrieve instance details when supported |
| bindings_retrievable | Ability to retrieve binding details when supported |
| allow_context_updates | Allows context updates per OSB API contract when supported |

Exact fields and semantics depend on the OSB API version. Verify against the specification the broker claims to support and the framework version in use. Do not invent arbitrary fields expecting platforms to treat them as standard capabilities.

### 3.1. Declaring bindable

If a service supports binding:

~~~json
{
  "id": "service-postgresql",
  "name": "managed-postgresql",
  "description": "Managed PostgreSQL service",
  "bindable": true,
  "plans": [
    {
      "id": "plan-standard",
      "name": "standard",
      "description": "Standard database plan"
    }
  ]
}
~~~

If the broker cannot yet create bindings safely, declare bindable as false or omit binding capability according to the catalog contract. Never let the platform allow bind only to discover later that the handler is unimplemented.

### 3.2. Declaring Plan Updates

When a service truly allows moving instances to another plan, the catalog can declare plan_updateable according to the supported OSB API version.

~~~json
{
  "id": "service-postgresql",
  "name": "managed-postgresql",
  "description": "Managed PostgreSQL service",
  "bindable": true,
  "plan_updateable": true,
  "plans": [
    {
      "id": "plan-standard",
      "name": "standard",
      "description": "Standard database plan"
    },
    {
      "id": "plan-premium",
      "name": "premium",
      "description": "Premium database plan"
    }
  ]
}
~~~

A `true` value must reflect that the broker can handle updates per contract, including validation, quotas, transitions, and backend operations. Never set it to `true` just because the catalog lists multiple plans.

### 3.3. Declaring Platform Requirements

The `requires` field can describe platform capabilities needed for the binding type requested by the service. Standard values are typically used for integrations such as `syslog_drain`, `route_forwarding`, or `volume_mount`, depending on the OSB API version.

~~~json
{
  "id": "service-route-logger",
  "name": "route-aware-logger",
  "description": "A logging service that receives routed application traffic",
  "bindable": true,
  "requires": [
    "route_forwarding"
  ],
  "plans": [
    {
      "id": "plan-basic",
      "name": "basic",
      "description": "Basic route logging"
    }
  ]
}
~~~

This example should only be published if the target platform supports route forwarding under the corresponding model and the broker/provider fully implements route registration, updates, and revocation. If the platform does not support that requirement, do not advertise the service as normally bindable.

### 3.4. Schemas Help Platforms and Callers Understand Parameters

Plans can publish parameter schemas for service instance create/update or service binding create when supported by the OSB API version and framework.

Schemas should reflect:

- Required and optional fields.
- Data types, value domains, and bounds.
- Defined defaults.
- Which fields apply only when a corresponding feature is enabled.
- Compatibility rules when schemas evolve.

Do not rely on schemas as the sole security control. The broker must still validate requests server-side because clients may bypass schemas or send stale payloads.

## 4. Classifying Features by Scope of Applicability

Not every feature is toggled at the same level.

| Scope | Example | Where decided |
|---|---|---|
| Deployment-wide | OSB API versions, async workers, provider integration | Deployment configuration |
| Platform profile | Context mapping, route services, platform-specific bindings | Registered platform profile |
| Service-level | bindable, retrieval capabilities, requires | Service catalog |
| Plan-level | Plan schemas, maintenance metadata, resource limits | Plan catalog and policy |
| Tenant-level | Allowing premium plans or dashboard access | Entitlement/authorization |
| Instance-level | Feature snapshot, applied operation capabilities | Instance record and lifecycle state |

For example, an async worker might be a deployment-wide capability because all replicas share one queue. Yet one plan might not support updates, and one tenant might not be entitled to the premium plan. These decisions must remain decoupled.

### 4.1. Never Let Callers Self-Enable Capabilities

Do not accept a request body field like `enableRouteForwarding=true` as proof that the platform supports route forwarding. Callers can send arbitrary fields.

The broker must resolve the platform profile from registration or authenticated identity, then enforce feature policy. Requests may use only capabilities published by the broker and allowed by the platform profile.

## 5. Designing a Capability Model in a Spring Application

Group capabilities into an explicit model rather than scattering boolean conditions across controllers and services.

Example:

~~~java
public record BrokerCapabilities(
        boolean asyncProvisioning,
        boolean planUpdate,
        boolean binding,
        boolean instanceRetrieval,
        boolean bindingRetrieval,
        boolean contextUpdates
) {}
~~~

A platform profile can hold the set of verified capabilities:

~~~java
public record PlatformProfile(
        String platformId,
        String osbApiVersion,
        Set<String> supportedRequirements,
        boolean acceptsAsyncOperations,
        boolean supportsContextUpdates
) {}
~~~

This is an illustrative internal model. Never place caller-declared profiles inside the trust boundary; profiles must come from registration, managed configuration, and compatibility tests.

### 5.1. Combining Capabilities

A feature is enabled when all relevant conditions hold true:

~~~java
public boolean canUseAsyncProvisioning(
        BrokerCapabilities broker,
        PlatformProfile platform,
        ProviderCapabilities provider) {

    return broker.asyncProvisioning()
            && platform.acceptsAsyncOperations()
            && provider.supportsLongRunningProvision();
}
~~~

In a real implementation, `ProviderCapabilities` may be a separate interface or policy. What matters is that the decision does not depend on a single flag.

### 5.2. Configuring Feature Flags

Configuration example:

~~~yaml
broker:
  features:
    async-provisioning: true
    plan-update: true
    binding: true
    instance-retrieval: false
    binding-retrieval: false
    context-updates: false
~~~

This configuration is application-defined. Spring Boot does not create these properties automatically; bind them with `ConfigurationProperties`, validate at startup, and expose an immutable capability object to services.

If `async-provisioning` is enabled while the queue, worker, or operation persistence is missing, the application should fail startup or refuse to advertise the capability. Never wait until a provision request arrives to discover an unconfigured worker.

### 5.3. Separating the Catalog Builder from Handlers

The catalog builder reads validated capabilities and constructs the service catalog. Handlers must still check feature policy before executing requests.

~~~java
public ServiceCatalog buildCatalog(BrokerCapabilities capabilities) {
    ServiceDefinition service = ServiceDefinition.builder()
            .id("service-postgresql")
            .name("managed-postgresql")
            .bindable(capabilities.binding())
            .planUpdateable(capabilities.planUpdate())
            .build();

    return new ServiceCatalog(List.of(service));
}
~~~

This is pseudocode, not fixed builder API names for every version of Spring Cloud Open Service Broker. Use the actual models and builders from your project's dependency.

Handler checks are essential because catalogs can be cached, clients may hold stale catalogs, or requests can be sent directly. The catalog assists discovery; server-side validation remains the final line of defense.

## 6. Enabling Asynchronous Features Under the Right Conditions

Async operations are useful when provision, update, or deprovision may take a long time. However, a broker should accept async requests only when it has:

- A durable operation store.
- A worker or background execution mechanism.
- A queue/outbox or lossless work handoff.
- Idempotency for requests and backend side effects.
- A `last_operation` endpoint.
- Retries, backoff, and reconciliation.
- Monitoring for operation age and stuck states.

In the OSB API, platforms can send `accepts_incomplete=true` to indicate they accept asynchronous execution. The broker must not assume every platform or request accepts async.

Illustrative flow:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant D as Broker DB
    participant W as Worker
    participant V as Provider
    P->>B: Provision + accepts_incomplete=true
    B->>D: Persist instance, operation and work item
    B-->>P: 202 Accepted + operation token
    W->>D: Claim operation
    W->>V: Provision resource
    V-->>W: Result
    W->>D: Update operation and instance
    P->>B: GET last_operation
    B-->>P: succeeded / in progress / failed
~~~

If the platform does not accept incomplete operations and the broker cannot finish synchronously, the broker must return the response mandated by the OSB API rules, typically `422 Unprocessable Entity` with the `AsyncRequired` error. Never return `202` when the request does not permit it.

### 6.1. Do Not Enable Async via Catalog Flag Alone

Async is runtime behavior, not mere metadata. If workers are not running or queues are not durable, the catalog and endpoints end up claiming a capability that does not exist.

Tests must verify that the operation is persisted before returning `202`, workers can resume after restarts, and `last_operation` returns accurate states.

## 7. Enabling Binding and Optional Binding Types

A service may be bindable, yet individual binding types still depend on the platform and provider. Clarify whether the broker issues regular credentials, route services, syslog drains, or volume mounts.

### 7.1. Regular Credential Bindings

To enable binding, the broker needs:

- Bind and unbind handlers.
- Distinct identities for bindings.
- Per-consumer or per-binding credential issuance.
- Secure storage of binding metadata.
- Permission revocation on unbind.
- Idempotency and recovery if the provider times out.

If the backend only has a single shared credential and cannot revoke per consumer, carefully evaluate the risk before advertising `bindable`.

### 7.2. Route Forwarding, Syslog Drain, and Volume Mount

Specialized binding types require matching platform capabilities and provider integrations. Add values to `requires` only when the broker genuinely requires the platform to support that type.

For instance, route forwarding requires a lifecycle for route registration; volume mount requires a secure mechanism to supply volume/mount data; syslog drain requires an appropriate log ingestion endpoint and process. These requirements vary by platform and integration version.

Do not infer platform support merely because the OSB API defines that requirement name. Run integration tests on the exact Cloud Foundry foundation or Kubernetes controller/adapter your system uses.

## 8. Update, Retrieval, and Context Update Features

### 8.1. Plan Updates

If a service advertises plan updates (`plan_updateable`), the broker must handle checks for:

- Source plan and target plan.
- Whether update parameters are valid.
- Tenant quotas and entitlements.
- Whether the provider supports plan transitions.
- Whether resource migration or restart is needed.
- Whether the operation must be async.
- Whether partial provider updates can be rolled back/compensated.

Do not set `plan_updateable` to `true` just to make a new plan appear. The catalog must reflect tested update capabilities.

### 8.2. Instance and Binding Retrieval

Retrieval capabilities should be advertised only when the broker persists enough data and can return results safely. Ensure:

- External ID and owner mappings still exist.
- Credentials are never returned to unauthorized callers.
- Responses are consistent with persisted data.
- Secrets are encrypted or referenced via a secret manager.
- Retrieval produces no side effects.

If the broker does not support retrieval, do not build a dummy endpoint returning incomplete data just so the platform sees a successful request.

### 8.3. Context Updates

Context can carry platform, organization, space, or consumer metadata per the OSB API. Allow context updates only when the broker has clear validation and data migration rules.

Never treat a new context as proof that the caller is authorized to change owners. Critical ownership fields must be verified against authenticated identity and broker policy.

## 9. Rolling Out Feature Flags Consistently Across Replicas

In a multi-pod deployment, catalog and runtime behavior must be consistent. If one replica advertises binding while another rejects bind requests, the platform will suffer intermittent errors depending on which replica receives the request.

Principles:

- Store capability configuration in a centralized source or release it together with one version.
- Validate configuration at startup.
- Create an immutable capability snapshot per release/profile.
- Synchronize catalog caches across replicas.
- Never enable a feature on one pod before dependencies are ready across the whole deployment.
- Maintain rollout stages and a rollback plan.
- Log configuration/capability versions in logs and operation metadata.

### 9.1. Catalog Revision

Manage an internal catalog revision or deployment configuration version to identify which catalog is currently published.

During rollout:

1. Deploy code with handlers and dependencies while the feature remains off.
2. Test internally in staging.
3. Enable the feature in a canary environment/tenant if the model permits.
4. Confirm every replica returns the identical catalog.
5. Run contract and lifecycle tests.
6. Expand rollout scope.
7. Monitor errors and roll back if needed.

Never randomize feature state per request or per pod.

### 9.2. Retaining Capability Snapshots for Existing Instances

An instance created while feature version A was enabled may need management after the deployment moves to version B.

Store required details:

- Service ID and plan ID at provision time.
- Catalog/schema revision.
- Feature/capability profile version.
- Operation type and normalized parameters.
- Provider resource ID and binding identity.

When a feature is turned off for new instances, the broker must still keep paths to handle deprovision, unbind, and reconciliation for old instances. Never delete handlers or metadata needed to reclaim existing resources.

## 10. Backward Compatibility When Capabilities Change

Capabilities are part of the contract with platforms and consumers. Changing what is advertised can affect catalog caches, marketplaces, and active instances.

### 10.1. Adding a Feature

When adding a feature:

1. Verify the OSB API version supports the field/behavior.
2. Deploy handlers and backend integration.
3. Add schemas and metadata.
4. Test platform capability.
5. Enable the feature flag.
6. Publish the updated catalog.
7. Monitor requests and operations.

If the feature requires schema changes, keep defaults compatible with older requests.

### 10.2. Disabling a Feature

Disabling a feature for new usage does not mean dropping support for managing resources already created with that feature.

For example, when disabling new bindings:

- Reject new bindings if policy turns them off.
- Still support unbinding existing bindings.
- Still revoke old credentials.
- Still allow deprovisioning the instance.
- Keep metadata showing which contract created the binding.

### 10.3. Removing Plans or Metadata

Do not delete a plan with active instances simply because you no longer want to sell it. You can stop granting access to new provisions or mark the plan unavailable using platform-supported mechanisms while preserving management of old instances.

Service IDs and plan IDs must stay stable. Changing IDs can leave the platform unable to recognize old offerings/plans and break lifecycle management.

## 11. Feature Flags and Entitlements Do Not Replace Security

Feature flags decide which code paths are enabled or advertised. Entitlements decide whether a tenant may use a feature/plan. Authorization decides whether a caller has permission to perform a specific action.

For example:

- `binding=true`: the broker implements binding.
- Tenant A is allowed to use the premium plan: entitlement.
- Platform caller is authorized to bind instance X: authorization.
- Platform profile supports `route_forwarding`: capability.

All four conditions may need to hold simultaneously. Never use a feature flag to replace ownership or role checks.

When a feature is off, direct requests must still be rejected safely. Never rely on the platform refraining from sending requests simply because the catalog hid the feature.

## 12. Testing Capabilities and Feature Rollouts

A solid test suite verifies that the catalog and runtime reflect the same capability profile.

| Scenario | Expected outcome |
|---|---|
| Broker supports binding and provider can revoke | Catalog `bindable` is accurate; bind/unbind work |
| Broker disables binding | Catalog does not advertise `bindable`; direct bind requests are rejected |
| Platform does not support requirement | Services with that requirement are excluded from that platform's scope |
| Async worker is ready and platform accepts incomplete | Broker returns 202 and `last_operation` can be tracked |
| Async is disabled or worker is missing | Async is not advertised/accepted as if supported |
| Plan update enabled | Catalog declares it accurately; update validation and provider transition run |
| Plan update disabled | Plan changes are blocked; old instances remain managed |
| Replicas have mismatched config | Tests catch catalog mismatch before rollout |
| Feature flag changes mid-operation | In-flight operations finish under stored snapshot/policy |
| Tenant lacks entitlement | Cannot use feature even though shared catalog advertises capability |
| Caller does not own instance | Request is rejected before provider side effects |
| OSB version out of range | Request is rejected per protocol contract |

### 12.1. Profile-Based Catalog Tests

For each profile:

- Fetch the catalog.
- Verify stable service/plan IDs.
- Verify `bindable`, `plan_updateable`, `requires`, and schemas.
- Verify disabled features do not appear as supported capabilities.
- Compare catalogs across multiple replicas.
- Test OSB API version negotiation.

### 12.2. Runtime Behavior Tests

Do not stop at comparing catalog JSON. Send real requests:

- Bind when `bindable` is true.
- Bind when `bindable` is false.
- Update when `plan_updateable` is true and false.
- Provision async with and without `accepts_incomplete=true`.
- Retrieval when capability is enabled/disabled.
- Deprovision an instance created under an old catalog revision.
- Unbind a binding created before the feature was disabled.

Verify database state, operation records, backend side effects, and error responses.

## 13. Common Design Mistakes

- **Enabling features by guessing platform support:** catalog advertises capabilities the controller does not support.
- **Flipping a flag in the broker alone:** provider lacks the API or permissions to execute.
- **Advertising `bindable` when revocation is impossible:** creates credentials without a safe lifecycle.
- **Advertising async without workers/outbox:** operations can be lost or get stuck.
- **Advertising `plan_updateable` when updates are not idempotent:** retries can mutate resources repeatedly.
- **Using User-Agent to infer capabilities:** header is not reliable proof.
- **Giving each replica independent config:** catalog and runtime become inconsistent.
- **Deleting handlers alongside disabling new features:** old instances cannot unbind/deprovision.
- **Changing service/plan IDs during rollout:** breaks mappings for existing instances.
- **Using the catalog as the only authorization layer:** direct requests can still hit endpoints.
- **Letting tenants self-enable capabilities:** bypasses platform and broker policies.
- **Not versioning schemas/capabilities:** old operations are interpreted under new rules.

## 14. Workflow for Introducing an Optional Feature

When adding a feature to Spring Cloud Service Broker, follow these steps:

1. Describe the behavior and why the feature is needed.
2. Identify the relevant OSB API version and catalog fields.
3. Verify the target platform supports that behavior.
4. Check provider APIs, quotas, and revocation capabilities.
5. Design handlers, state transitions, persistence, and idempotency.
6. Define the capability model and feature flag at the right scope.
7. Add schemas/metadata and update the catalog builder.
8. Add server-side validation and authorization.
9. Write contract, integration, failure, and rollback tests.
10. Deploy code with the feature turned off.
11. Enable on canary and confirm identical catalogs across replicas.
12. Expand rollout and monitor metrics.
13. Store capability/schema revisions for instances and operations.
14. Preserve lifecycle paths for existing resources if the feature is later disabled.

## Conclusion

Optional features should only be advertised when the platform, OSB API version, broker implementation, provider, and operational processes all support them. A capability matrix defines real boundaries; the catalog tells the platform whether a service is bindable, plan-updateable, or has binding requirements; feature flags control internal rollout; and entitlements and authorization decide who can use them.

In Spring Cloud Service Broker, combine verified capability profiles, catalog builders, server-side validation, and uniform configuration across replicas. When adding or disabling features, keep service/plan identities and metadata needed by old instances, while ensuring unbind, deprovision, and reconciliation keep working. This approach lets the broker advertise accurate capabilities, avoid overpromising, and upgrade incrementally without disrupting active service instances.
