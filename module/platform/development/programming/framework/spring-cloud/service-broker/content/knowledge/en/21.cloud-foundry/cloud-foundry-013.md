# Sharing Service Instances Across Spaces and Impact on Authorization

In Cloud Foundry, a service instance is typically created in one space and has its lifecycle managed within that space. When multiple applications in different spaces need to use the same service, the platform can share the service instance from the owning space to consuming spaces. This allows multiple teams to share a single provisioned resource while keeping one instance identity and one place for lifecycle management.

Sharing a service instance directly affects authorization. The owner space is responsible for managing the instance; a shared space (consumer/shared space) can view it and create bindings for applications according to granted permissions. Permission to use a binding is not synonymous with permission to update, unshare, or deprovision the instance. The service broker must understand the difference between where an instance is owned and where bindings originate so it issues credentials to the right consumer, revokes the exact permissions, and avoids mistakenly deleting a shared resource.

With `SPRING_CLOUD_SERVICE_BROKER`, Cloud Foundry coordinates sharing relationships at the control plane. The broker still manages a single service instance under the OSB API, yet can receive multiple bindings created from different spaces. Consequently, each binding's context data and consumer identity must be persisted separately.

## 1. What Problem Does Service Instance Sharing Solve?

Suppose an organization has two spaces:

- `platform-data`: the platform team's space, where the PostgreSQL service instance `orders-db` is created.
- `orders-prod`: the space running the production backend, which needs to connect to `orders-db`.

Without sharing, the backend team might have to request another database in `orders-prod`. This increases resource usage, cost, data synchronization complexity, and operational overhead. When service instance sharing is enabled, the owner space can share `orders-db` to `orders-prod`. Applications in `orders-prod` then bind to the shared instance.

```mermaid
flowchart TD
    subgraph Org[Cloud Foundry Organization]
        subgraph Owner[Owner space: platform-data]
            I[Service instance: orders-db]
            B1[Admin tool binding]
            I --> B1
        end
        subgraph Consumer[Shared space: orders-prod]
            A[Application: orders-api]
            B2[orders-api binding]
            A --> B2
        end
    end
    I -. shared relationship .-> Consumer
    B2 --> I
```

The key point is that `orders-db` remains a single instance. Sharing does not create another database, duplicate the service instance, or automatically replicate data. It expands the set of spaces permitted to use the instance according to foundation policies.

## 2. Distinguishing Owner Space from Consumer Space

The two space roles carry different responsibilities:

| Concept | Role | Example |
|---|---|---|
| Owner space | Space where the service instance is created and managed | `platform-data` |
| Shared/consumer space | Space granted permission to use the instance | `orders-prod` |
| Service instance | Single shared service resource | `orders-db` |
| Consumer application | Application binding to the instance in the consumer space | `orders-api` |
| Service binding | Relationship and credentials for a consumer | Binding of `orders-api` |

The owner space retains authority over the instance's lifecycle under Cloud Foundry's model. Consumer spaces use the instance within the shared scope and can create bindings for applications if properly authorized. Users in a consumer space do not automatically become owners and do not receive administrative privileges over provider resources.

For the broker, store the owner context at provision time and the consumer context per binding. Never overwrite the owner space with the space of an application that just bound.

## 3. Platform Prerequisites for Enabling Service Instance Sharing

Service instance sharing is a feature provided by the Cloud Foundry foundation. Actual behavior depends on Cloud Controller version, operator configuration, feature flags, and CF CLI/API version.

Before rolling out, platform administrators must confirm:

- Whether the foundation supports service instance sharing.
- Whether sharing has been enabled by the operator; some foundations control it with the `service_instance_sharing` feature flag.
- Whether the service instance type is permitted to be shared in that platform version.
- Whether the owner and consumer spaces lie within the organizational scope permitted by the foundation; the common Cloud Foundry mechanism is sharing across spaces within the same organization.
- Whether the operator holds appropriate roles in both source and target spaces.
- Whether the service broker and corresponding plan satisfy platform requirements for multiple consumers.

If sharing is disabled, `cf share-service` can be rejected even when the service instance and broker both work normally. This is the difference between control-plane capability and the broker's provision/bind capabilities.

## 4. Sharing a Service Instance with CF CLI

Suppose an operator has targeted the right foundation and organization. To share `orders-db` from the current space to `orders-prod`, run:

```bash
cf share-service orders-db -s orders-prod
```

This command creates a sharing relationship between the instance and the target space. It does not send a new provision command to the broker. Once sharing succeeds, authorized users in `orders-prod` can see the instance and bind applications according to platform policy.

To inspect:

```bash
cf target
cf services
cf service orders-db
```

Displayed output depends on the targeted space and CF CLI version. In the owner space, operators inspect the original instance and list of shared spaces as surfaced by the CLI/API. In the consumer space, the shared instance appears in the list of bindable service instances.

To unshare from the target space:

```bash
cf unshare-service orders-db -s orders-prod
```

Before unsharing, check for remaining bindings in the target space. Some platform versions or states reject unsharing while the instance is still bound; remove bindings following the application's workflow first and retry. Never assume unsharing automatically revokes all provider credentials if the control plane has not finished the binding lifecycle.

## 5. Sharing Differs from Service Access and Catalog Visibility

Cloud Foundry has multiple permission layers that are often confused:

| Mechanism | What Does It Decide? | Grants Access to a Specific Instance? |
|---|---|---|
| Catalog visibility/service access | Whether an org can see or use an offering/plan in the marketplace | No |
| Service instance sharing | Whether an already-created service instance is visible to another space within permitted scope | Yes, for that specific instance |
| Service binding | Which connection details and permissions an app/consumer receives | Yes, at consumer level |
| Organization/space RBAC | Which administrative actions a user may perform | Does not automatically create bindings or credentials |

For example, enabling service access for a PostgreSQL plan allows an organization to pick that plan when creating an instance. It does not share an existing `orders-db` to `orders-prod`. Conversely, sharing `orders-db` does not make every plan in the catalog visible or let a consumer space create arbitrary new instances.

The broker must separate these layers when investigating errors: missing offerings are a catalog/access issue; seeing an instance yet failing to bind may be sharing/RBAC/bindability; binding successfully yet failing to connect may be credentials, networking, or provider policy.

## 6. Impact on the OSB Service Instance

In the OSB API, a service instance has a single platform-managed `instance_id`. Sharing in Cloud Foundry must not be interpreted by the broker as a second provision with a different ID. The broker continues managing the same instance and provider resource.

This has several implications:

- Provisioning occurs in the owner space and creates one instance record.
- Shared-space relationships are managed by the Cloud Foundry control plane.
- Consumer spaces can send bind requests targeting the same service instance ID.
- The broker creates a separate binding record for each `binding_id` and consumer.
- Instance updates/deprovisioning remain subject to owner rights and lifecycle, not default permissions of every consumer.
- Unsharing changes a sharing relationship on the platform; it is not equivalent to deprovisioning.

The broker must never create a copy of the database or duplicate `service_instance_id` simply because it sees a binding arriving from another space. Duplication breaks sharing semantics and can cause unintended split data.

## 7. Owner and Consumer Context in Requests

The OSB API allows the platform to pass `context` in requests. For Cloud Foundry, `context` usually carries platform information such as organization and space; a binding request may carry the context of the consumer requesting the bind. Exact structure depends on Cloud Foundry version and integration setup.

The broker should distinguish:

- **Provision context:** the context where the instance was created; used to store verified owner organization/space.
- **Binding context:** the context of the consumer performing the bind; may be a shared space.
- **Bind resource:** consumer resource details, such as `app_guid` when binding an application.

Example internal models:

```java
public record CloudFoundrySpaceRef(
        String organizationGuid,
        String spaceGuid) {
}

public record ServiceInstanceOwnership(
        String instanceId,
        CloudFoundrySpaceRef ownerSpace) {
}

public record BindingConsumerContext(
        String bindingId,
        String instanceId,
        CloudFoundrySpaceRef consumerSpace,
        String applicationGuid) {
}
```

These are illustrative models. The adapter must read context from the appropriate Spring Cloud Open Service Broker request model and verify data origin across the trust boundary. Never use arbitrary client-supplied organization/space GUIDs as proof of ownership.

## 8. Binding from a Consumer Space

When an application in `orders-prod` binds to the shared `orders-db`, Cloud Foundry forwards the binding request to the broker via the OSB API. The broker must process it as a new binding on the same instance.

Illustrative flow:

```mermaid
sequenceDiagram
    participant U as Operator
    participant CF as Cloud Foundry
    participant B as Service Broker
    participant DB as Broker Store
    participant P as Database Provider
    U->>CF: cf share-service orders-db -s orders-prod
    CF-->>U: Shared successfully
    U->>CF: cf bind-service orders-api orders-db
    CF->>B: PUT service_bindings (instance_id, binding_id, consumer context)
    B->>DB: Verify instance and save binding intent
    B->>P: Create dedicated principal for consumer
    P-->>B: Principal/credential
    B->>DB: Save binding and secret reference
    B-->>CF: Binding response
    CF-->>U: Binding complete
```

The broker must check that the service instance exists, is in a bindable state, and its plan supports binding. Consumer context must be persisted alongside the binding for auditing, policy enforcement, and accurate revocation on unbind.

Not every service requires creating a new database user per binding; some providers use dedicated policy or token mechanisms. However, if credentials are shared among consumers, the broker must understand the impact when one consumer is revoked. Per-binding credentials generally make authorization and revocation far more precise.

## 9. Cloud Foundry User Permissions

Instance sharing does not replace Cloud Foundry RBAC. Users need appropriate roles to share or consume an instance. Exact permissions vary by foundation version and configuration, though the typical operational model is:

| Actor | Required Permission | Limitation |
|---|---|---|
| Operator/foundation admin | Enable sharing feature and administer platform config | Foundation-level administrative privileges |
| Space Developer in owner space | Manage the instance and initiate sharing per policy | Does not automatically gain org-wide admin rights |
| Space Developer in consumer space | Manage applications and bind shared instances | Does not become the instance owner |
| Space Auditor | Read information per audit permissions | Cannot by default bind, update, or unshare |
| Org Manager | Manage organization/roles per granted rights | Does not replace all broker ownership checks |

In practice, sharing operations may require the user to hold appropriate permissions in both source and target spaces. Verify the RBAC requirements of your active Cloud Foundry version before writing runbooks. Do not grant `OrgManager` or admin rights just to perform a share if lower roles suffice.

### Key Authorization Rules

- A user permitted to bind in the consumer space can create bindings only for applications they manage.
- Permission to bind does not automatically grant access to inspect secrets of other bindings.
- Permission to use a shared instance does not automatically grant permission to update plans or deprovision.
- Unshare permission belongs to users authorized to manage sharing relationships in the owner space.
- The broker must still authenticate the platform and verify instance/binding ownership from trustworthy data.

## 10. Credentials and Isolation Across Spaces

Sharing a service instance does not mean every consumer shares one credential. When `orders-api` and `reporting-job` in two different spaces both bind to `orders-db`, the broker should store two independent binding records.

Example:

| Binding | Consumer Space | Provider Principal | Permission |
|---|---|---|---|
| `binding-api` | `orders-prod` | `orders_api_user` | Read/write on `orders` schema |
| `binding-report` | `analytics` | `report_reader` | Read-only on reporting views |

When `orders-api` unbinds, the broker revokes only `orders_api_user`. Credentials for `report_reader` keep working. If one user/password is shared across all consumers, the broker cannot revoke a single binding without disrupting remaining consumers.

Credentials must be distributed through the platform's binding mechanism, store secret references safely, and avoid embedding consumer space into secret paths in ways that could confuse tenants. Consumer identity can be placed in metadata/audits while still enforcing data access checks.

## 11. Impact of Share and Unshare on the Lifecycle

Sharing and unsharing change relationships between an instance and spaces, rather than creating/deleting provider resources.

A typical lifecycle:

1. Owner creates the instance in `platform-data`.
2. Owner shares the instance to `orders-prod`.
3. Consumer binds the `orders-api` application.
4. Broker creates dedicated credentials and persists the binding.
5. Consumer unbinds when the application stops using the service.
6. Owner unshares from `orders-prod` when no consumer needs it.
7. Owner deprovisions the instance if the service is no longer needed in any space.

```mermaid
stateDiagram-v2
    [*] --> Owned
    Owned --> Shared: share to consumer space
    Shared --> Bound: consumer creates binding
    Bound --> Shared: all consumer bindings removed
    Shared --> Owned: unshare
    Owned --> Deprovisioned: owner deletes instance
    Deprovisioned --> [*]
```

This is a conceptual state model. One instance can be shared with multiple spaces simultaneously and have multiple bindings in each space. Therefore, real implementations should store a `shared_spaces` relationship and separate bindings rather than a boolean `is_shared` flag.

## 12. Unshare Is Not Unbind or Deprovision

These three operations have different effects:

| Operation | Effect | Who Typically Performs It? |
|---|---|---|
| Unbind | Revokes credentials/permissions of one consumer binding | Application manager in the consumer space |
| Unshare | Removes sharing relationship between an instance and a consumer space | User authorized to manage the instance in the owner space |
| Deprovision | Deletes the service instance and provider resources | Owner per platform RBAC and policy |

Unshare must not be interpreted as a command telling the broker to delete the database. Nor does it necessarily automatically call OSB `DELETE service_binding` for every binding. The platform may require bindings to be removed before unsharing or enforce version-specific rules. Therefore, runbooks should list and unbind consumer bindings first, confirm no dependencies remain, and only then unshare.

Deprovisioning must check all remaining sharing relationships and bindings. If an instance is still used by consumer spaces, deleting it can cause a multi-application outage. The broker should rely on valid platform requests and internal state, and handle provider errors if the resource still has binding/consumer dependencies.

## 13. Persisting Ownership and Shared-Space Mappings in the Broker

A data model should separate instance ownership, sharing relationships, and consumer bindings:

```mermaid
erDiagram
    SERVICE_INSTANCE ||--o{ SHARED_SPACE : shared_with
    SERVICE_INSTANCE ||--o{ SERVICE_BINDING : has
    SHARED_SPACE }o--|| CF_SPACE : references
    SERVICE_BINDING }o--|| CF_SPACE : consumed_from

    SERVICE_INSTANCE {
        string instance_id PK
        string owner_org_guid
        string owner_space_guid
        string provider_resource_id
        string status
    }
    SHARED_SPACE {
        string instance_id FK
        string consumer_space_guid
        string relationship_status
    }
    SERVICE_BINDING {
        string binding_id PK
        string instance_id FK
        string consumer_org_guid
        string consumer_space_guid
        string app_guid
        string provider_principal_id
        string secret_ref
        string status
    }
    CF_SPACE {
        string organization_guid
        string space_guid PK
    }
```

This is a suggested internal metadata schema, not tables that Cloud Foundry requires the broker to create. If Cloud Controller is the source of truth for shared-space relationships, the broker stores only snapshots needed for auditing/policy and must have a way to synchronize when share/unshare changes outside the broker.

Constraints to consider:

- `instance_id` has exactly one owner record.
- One instance can be shared to many consumer spaces; `(instance_id, consumer_space_guid)` pairs must be unique.
- Each `binding_id` belongs to one instance and one consumer context.
- Provider principal/secret reference must be tied to a specific binding.
- Unsharing does not delete owner mappings or provider resource mappings.
- Deprovisioning completes only after resources are genuinely reclaimed per policy.

## 14. Should the Broker Manage Share/Unshare Operations Directly?

In Cloud Foundry, share/unshare are normally control-plane operations performed through the CF CLI/API. Do not invent a non-standard OSB endpoint or create a new service instance to simulate sharing.

The broker must still prepare for the effects of sharing:

- Accept multiple bindings on the same instance from multiple consumer spaces if the service/plan supports it.
- Persist consumer context per binding.
- Verify binding requests reference a valid instance and authorized tenant.
- Issue credentials tailored to consumer and policy.
- Prevent consumer spaces from altering owner metadata.
- Handle unbinding for each consumer independently.
- Detect or reconcile shared-space relationships if platform integration supplies that data.

If a foundation offers an extension or broker-specific API to notify share/unshare events, implement a dedicated adapter per the agreed contract. Never treat that extension as a standard OSB API endpoint.

## 15. Catalog, Bindability, and Plan Policies

Service instance sharing does not automatically make a service offering bindable. The broker still advertises `bindable` in the catalog, and the platform enforces capabilities per service/plan.

Concepts to keep distinct:

- `bindable`: whether the service supports creating bindings.
- Plan: configuration and usage rights offered by the service.
- Service access: whether an organization can see/use the offering and plan.
- Instance sharing: whether an already-created instance can be used from another space.
- Binding policy: which permissions and credentials a consumer receives.

If a plan is not `bindable`, sharing an instance does not make it bindable. If an organization has not been granted service access, instance sharing should also not be used to bypass marketplace policies. Brokers and operators must keep these policy layers independent.

## 16. Context Updates and Changing Consumer Details

In a shared environment, owner context and consumer context can differ. Do not overwrite the instance's context every time a new binding arrives from a consumer space.

For example:

- Instance context at provision: owner organization `org-platform`, owner space `platform-data`.
- Binding A: consumer organization `org-platform`, space `orders-prod`, app `app-81`.
- Binding B: consumer organization `org-platform`, space `analytics`, app `app-92`.

The broker should preserve provision context as instance ownership metadata. Each binding stores its own consumer context. If a service supports instance context updates per the OSB API, updates must follow dedicated contracts and policies; never use binding context to overwrite owner context.

When a consumer app moves to another space or a binding is recreated, the broker must update binding mappings per the new request and revoke the old principal when the old binding is unbound. Do not assume app GUIDs or space GUIDs are immutable over the entire lifecycle.

## 17. Authorization Risks When Sharing

Sharing an instance increases the number of consumers able to reach a resource. Without clear policies, risks arise:

- Consumers bind and receive overly broad credentials.
- Users in target spaces view or manipulate owner data beyond what is needed.
- The broker confuses consumer space with owner space and allows unauthorized updates/deprovisioning.
- Deleting one binding revokes credentials shared by multiple spaces.
- Unsharing while bindings still exist causes sudden consumer connection loss.
- Deprovisioning an instance while shared-space dependencies remain causes widespread outages.
- Owner/consumer metadata gets overwritten due to indiscriminate context handling.

Mitigations:

- Verify owner and consumer from trustworthy context sources.
- Issue dedicated principals per binding or independently revocable scopes.
- Separate bind rights from update/deprovision/unshare rights.
- Audit share/unshare events if the platform provides event or API visibility.
- Check shared-space relationships and bindings before deleting an instance.
- Enforce tenant/space-aware authorization inside the broker.
- Never include credentials in logs, CLI transcripts, or support output.

## 18. Handling Errors and Inconsistent States

Several situations can occur:

| Situation | Possible Cause | Remediation |
|---|---|---|
| `cf share-service` rejected | Sharing disabled, missing roles, or invalid target space | Check feature flag, foundation version, and RBAC |
| Consumer cannot see instance | Share relationship not created or targeting wrong space/org | Check `cf target`, owner space, and sharing state |
| Bind from consumer space fails | Instance not bindable, incompatible plan/policy, invalid context | Check catalog, binding capability, and broker logs |
| Broker treats consumer as owner | Binding context overwrote provision context | Separate owner metadata and consumer metadata |
| Unshare fails | Bindings remain or control-plane precondition unmet | Inventory bindings and unbind first if needed |
| Owner deprovision fails | Instance still has dependencies or provider refuses deletion | Check shared spaces/bindings and provider state |
| One consumer loses connectivity after unbind | Credentials not revoked/distributed properly | Check binding records and corresponding principals |

When Cloud Controller has updated sharing relationships while the broker lacks fresh data, treat the control plane as the source of truth for sharing relationships. If the broker caches state, enforce TTL/synchronization and handle stale caches cleanly.

## 19. Testing Service Instance Sharing

Create an integration test with at least two spaces in the same organization:

1. Create an owner space and a consumer space.
2. Create a service instance in the owner space.
3. Share the instance to the consumer space.
4. Verify the consumer sees the shared instance.
5. Bind an application in the consumer space.
6. Verify the broker receives the right instance ID and consumer context.
7. Verify binding credentials are properly scoped and persisted separately.
8. Create a second binding from another consumer and verify principals are not shared outside policy.
9. Unbind the first consumer and verify the second consumer keeps working.
10. Attempt update/deprovision from the consumer space and verify RBAC/control plane blocks it.
11. Remove remaining bindings, unshare the instance, and verify the shared-space relationship is gone.
12. Deprovision from the owner space and verify provider resources are reclaimed.

Additional test matrix:

| Test | Expected Result |
|---|---|
| User lacks role in owner space | Cannot share instance |
| User lacks role in target space | Cannot perform share per policy |
| Target space outside permitted scope | Control plane rejects |
| Non-bindable instance | Does not allow binding merely because it is shared |
| Consumer context differs from owner context | Both contexts stored with exact roles |
| Two consumers bind | Two independent binding mappings exist |
| Unbind one consumer | Revokes only that binding's permissions |
| Unshare while bindings remain | Handled per platform rules without silently ignoring bindings |
| Deprovision while shared dependencies remain | Does not accidentally delete an instance in active use |
| Stale share relationship cache | Refresh/reconciliation mechanism exists |

## 20. Share and Unshare Operational Runbook

An operational workflow you can follow:

### Before Sharing

- Confirm the instance is healthy and in the right owner space.
- Confirm the target space is within the organizational scope supported by the foundation.
- Check plan bindability, network connectivity, and data policies.
- Confirm the operator holds roles in source and target spaces.
- Notify owner and consumer teams of operational responsibilities.

### When Sharing

- Target the right organization and owner space.
- Run `cf share-service SERVICE_INSTANCE -s TARGET_SPACE`.
- Verify the sharing relationship via foundation-supported CLI/API.
- Switch to the target space and confirm the instance is visible.
- Execute binding with an appropriately authorized account.
- Verify application connectivity and audit the binding.

### Before Unsharing

- List applications and bindings using the instance in the target space.
- Coordinate with consumers to stop usage and unbind.
- Confirm provider principals for those bindings were properly revoked.
- Run `cf unshare-service SERVICE_INSTANCE -s TARGET_SPACE`.
- Verify the target space no longer holds a sharing relationship.
- Keep the owner instance and other shared spaces intact.

### Before Deprovisioning

- Confirm no consumer spaces still need the instance.
- Remove all share relationships per policy.
- Check remaining bindings and in-flight operations.
- Deprovision from the owner space with valid permissions.
- Verify provider resources were reclaimed and broker mappings updated.

## 21. Example Binding Handling in a Spring Service Broker

The adapter can normalize binding requests into an internal command carrying instance ID and consumer context:

```java
public record BindConsumerCommand(
        String instanceId,
        String bindingId,
        String ownerOrganizationGuid,
        String ownerSpaceGuid,
        String consumerOrganizationGuid,
        String consumerSpaceGuid,
        String applicationGuid) {
}
```

When handling the command, the use case should:

```java
public Mono<BindingResult> bind(BindConsumerCommand command) {
    return instanceRepository.findById(command.instanceId())
            .switchIfEmpty(Mono.error(new InstanceNotFoundException()))
            .flatMap(instance -> authorizationPolicy
                    .assertConsumerCanBind(instance, command.consumerSpaceGuid())
                    .then(bindingRepository.createForConsumer(
                            instance, command.consumerSpaceGuid(),
                            command.applicationGuid(), command.bindingId())))
            .flatMap(binding -> credentialService.createForBinding(binding));
}
```

This is a structural example. In real implementations, owner space must be read from the instance record persisted during provisioning, never taken from the consumer's command. `authorizationPolicy` must rely on authenticated information from a Cloud Foundry adapter or appropriate API, not merely check whether a GUID string is non-empty.

If Cloud Foundry is the sole source managing sharing relationships, the broker can rely on the control plane having allowed the bind and enforce only the broker's own business policies. If the broker imposes additional isolation requirements, verify consumer space via a trustworthy source before issuing credentials.

## 22. Authorization Design Checklist

Before enabling sharing in production, verify:

- [ ] The service instance has one clear owner space.
- [ ] The list of shared spaces is managed by the control plane and reconcilable.
- [ ] Service access/catalog visibility is not confused with instance sharing.
- [ ] RBAC for share, bind, unshare, update, and deprovision is clearly separated.
- [ ] The broker persists owner context and consumer context separately.
- [ ] Each binding has consumer-appropriate mappings and credentials.
- [ ] Unbind revokes the exact principal without affecting other bindings.
- [ ] Unshare is not treated as deprovision.
- [ ] Deprovision checks shared-space dependencies and bindings.
- [ ] Audits record consumer space and actor per policy.
- [ ] Integration tests cover at least two spaces and multiple consumers.
- [ ] Runbooks handle missing roles, disabled sharing, unsharing, and orphaned resources.

## 23. Implementation Sequence for a Service Broker

When integrating Cloud Foundry service instance sharing, follow this sequence:

1. Confirm the foundation supports and has enabled service instance sharing.
2. Verify required RBAC in owner space and consumer space.
3. Create the instance in the owner space and persist owner context durably.
4. Share the instance using the foundation's CF CLI/API.
5. Bind applications from consumer spaces and inspect OSB request context.
6. Store consumer identity per binding without overwriting owner metadata.
7. Issue credentials following least privilege and binding isolation.
8. Test unbind, unshare, and deprovision in proper lifecycle order.
9. Reconcile share relationships, binding records, and provider principals.
10. Set up auditing, monitoring, and runbooks for RBAC or sharing errors.

Service instance sharing lets multiple spaces use one shared resource while keeping centralized ownership and management. To deploy it safely, the Cloud Foundry control plane must manage sharing relationships, the broker must separate owner context from consumer context, and each binding must have independent permissions and credentials. By clearly distinguishing catalog access, share, bind, unbind, and deprovision, platforms can reuse resources without over-granting permissions or disrupting other consumers.
