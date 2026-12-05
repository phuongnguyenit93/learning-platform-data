# Mapping Context, Organizations, Spaces, and Service Access Permissions

When integrating a service broker with Cloud Foundry, Open Service Broker API (OSB API) requests carry information about the organization, space, service instance, and consumer application. The broker uses this data to determine resource scope, store provider mappings, and decide which bindings are permitted to access which resources.

However, three concepts are often confused:

1. **Context** describes the Cloud Foundry environment where a service instance or binding is used.
2. **Service plan access** determines which organizations or users are permitted to see and provision a plan in the marketplace.
3. **Service instance sharing** allows applications in another space or organization to bind to an already existing instance.

These are three separate layers. `context` does not grant permission to use a plan; a plan appearing in the marketplace does not prove which space an instance belongs to; and sharing an instance does not mean every app receives the same access rights. The broker must match each layer accurately to avoid granting the wrong resources or credentials.

## 1. Organization, Space, and Service Model in Cloud Foundry

Cloud Foundry organizes resources in an organization and space hierarchy:

- **Organization (org):** a top-level development account where collaborators share quotas, applications, service availability, and domains.
- **Space:** a workspace within an org. Every app, service instance, and route belongs to a space. Roles assigned at space level apply only within that space.
- **Service broker:** integrates external services with Cloud Controller via the Service Broker API.
- **Service offering:** a service type published by a broker, such as PostgreSQL or Redis.
- **Service plan:** a configuration or tier of an offering, such as `small`, `standard`, or `high-availability`.
- **Service instance:** an actual resource provisioned under a plan within a space.
- **Service binding:** links a service instance to an app or other consumer to deliver credentials or connection details.

```mermaid
flowchart TD
    ORG[Organization: payments]
    SPACE1[Space: development]
    SPACE2[Space: production]
    APP1[App: orders-api]
    APP2[App: reports-worker]
    SI[Service instance: orders-db]
    B1[Binding: orders-api]
    B2[Binding: reports-worker]

    ORG --> SPACE1
    ORG --> SPACE2
    SPACE1 --> APP1
    SPACE1 --> SI
    SPACE1 --> B1
    SPACE2 --> APP2
    SPACE2 --> B2
    SI --> B1
    SI -. shared instance .-> B2
```

An org can contain many spaces. Apps and service instances normally belong to a specific space. If the broker supports service instance sharing, an instance created in one space can be bound by apps in another space or org. Therefore, the broker must persist both the instance's origin scope and each binding's consumer scope.

## 2. `context` in the OSB API and Cloud Foundry

OSB defines `context` as a JSON object containing platform or application environment information. It is an open-structured object; platforms and brokers must agree on fields according to a platform profile.

The Cloud Foundry profile is a platform-specific extension guideline and is optional in the generic OSB API. When a broker integrates with the Cloud Foundry profile, both sides should follow the fields and semantics described in the profile so org/space data is interpreted consistently.

In the Cloud Foundry profile, the required common field in `context` is:

```json
"platform": "cloudfoundry"
```

Key Cloud Foundry fields:

| Field | Meaning | Profile Version Introduced | How to Use |
|---|---|---|---|
| `organization_guid` | GUID of the org associated with the service instance | OSB 2.11 | Org scope key; store as stable identifier |
| `organization_name` | Org name | OSB 2.15 | Display, auditing, and operational support |
| `space_guid` | GUID of the space associated with the service instance | OSB 2.11 | Origin space scope key |
| `space_name` | Space name | OSB 2.15 | Display; names can change |
| `instance_name` | Service instance name in Cloud Foundry | OSB 2.15 | Display; do not use as primary key |
| `organization_annotations` | Org annotations | OSB 2.16 | Additional metadata; mutable |
| `space_annotations` | Space annotations | OSB 2.16 | Additional metadata; mutable |
| `instance_annotations` | Service instance annotations | OSB 2.16 | Additional metadata; mutable |

The Cloud Foundry profile specifies which fields are sent per endpoint:

| OSB Request | Cloud Foundry Context Fields |
|---|---|
| `PUT /v2/service_instances/{instance_id}` | `organization_guid`, `organization_name`, `space_guid`, `space_name`, `instance_name` |
| `PATCH /v2/service_instances/{instance_id}` | `organization_guid`, `organization_name`, `space_guid`, `space_name`, `instance_name` |
| `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | `organization_guid`, `organization_name`, `space_guid`, `space_name` |

Example `context` during provisioning:

```json
{
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-8f12",
    "organization_name": "payments",
    "space_guid": "space-91ab",
    "space_name": "production",
    "instance_name": "orders-db",
    "organization_annotations": {
      "example.com/cost-center": "CC-410"
    },
    "space_annotations": {
      "example.com/environment": "production"
    },
    "instance_annotations": {
      "example.com/data-classification": "internal"
    }
  }
}
```

Annotations are optional metadata. Cloud Foundry sends these annotations to brokers on installations running Cloud Controller API v1.108.0 or higher; do not assume every Cloud Foundry version sends all annotation fields.

### 2.1. GUIDs and Names Have Different Roles

GUIDs are the identifiers brokers use to store mappings. Org, space, and instance names can change, so use them only for display or auditing.

For example, the `payments` org is renamed to `finance-platform`. The org's GUID remains `org-8f12`; the broker must not create a new tenant or move resources to another provider account merely because the name changed.

A broker record can store:

| Internal Field | Source | Role |
|---|---|---|
| `platform_id` | Determined by broker from Cloud Foundry foundation config/credentials | Distinguishes foundations when broker serves multiple foundations |
| `organization_guid` | `context.organization_guid` | Tenant/org key |
| `organization_name` | `context.organization_name` | Latest display name |
| `space_guid` | `context.space_guid` | Instance's origin space key |
| `space_name` | `context.space_name` | Latest display name |
| `service_instance_id` | ID in the OSB request path | Platform-assigned service instance key |
| `instance_name` | `context.instance_name` | Display name; may be renamed |

Do not use org names, space names, or instance names to form unique keys. Two different orgs might have similar names over time, and an org can be renamed.

### 2.2. Compatibility with Legacy `organization_guid` and `space_guid` Fields

In the OSB API, top-level `organization_guid` and `space_guid` fields on provision requests have been deprecated in favor of `context`. The specification recommends platforms send both legacy fields and `context` during transition to maintain compatibility with old and new implementations.

Brokers should apply these rules:

1. Prefer `context.organization_guid` and `context.space_guid` when handling the Cloud Foundry profile.
2. Optionally read legacy top-level fields for compatibility with older platform/client versions.
3. If both forms appear, verify they match.
4. If the two values conflict, reject the request or route it to explicit error handling; never silently pick one value.
5. Never store the two copies as two different tenants.

A compatible request example might contain:

```json
{
  "service_id": "postgresql",
  "plan_id": "standard",
  "organization_guid": "org-8f12",
  "space_guid": "space-91ab",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-8f12",
    "organization_name": "payments",
    "space_guid": "space-91ab",
    "space_name": "production",
    "instance_name": "orders-db"
  }
}
```

## 3. Distinguishing Context, Request Identity, and Access Rights

`context` tells the broker which Cloud Foundry environment a request belongs to and which org/space owns the resource. It is not a credential and does not prove the caller has permissions in that org or space.

| Component | Purpose | Must Not Be Used To |
|---|---|---|
| `context.platform` | Identifies platform profile, e.g. `cloudfoundry` | Authenticate Cloud Controller |
| `context.organization_guid` | Identifies org tied to instance | Prove caller is an Org Manager |
| `context.space_guid` | Identifies space tied to instance | Prove caller is a Space Developer |
| `X-Broker-API-Originating-Identity` | Forwards identity of the user initiating the request | Replace platform authentication or role checks |
| HTTP Basic credentials or configured broker auth mechanism | Authenticates Cloud Controller/platform calling the broker | Automatically grant access to arbitrary resource IDs |
| `service_id`, `plan_id` | Identifies requested offering and plan | Prove the plan is enabled for the org |

When registering a standard broker, Cloud Controller stores the supplied username/password in encrypted form and uses them to authenticate API calls to the broker. The broker must still verify credentials on every request; otherwise, external callers could invoke endpoints directly to delete instances or create resources.

If a broker serves multiple Cloud Foundry foundations, `context.platform` is still just the string `cloudfoundry`, insufficient to distinguish foundations. Use separate URLs or separate credentials per foundation. Cloud Foundry also sends the `X-Api-Info-Location` header containing the `/v2/info` URL of the originating foundation; brokers may use this mechanism if designed with appropriate mappings and protections.

### 3.1. Cloud Foundry Originating Identity

The Cloud Foundry profile defines `X-Broker-API-Originating-Identity` with platform value `cloudfoundry`. The value part is serialized and Base64-encoded JSON; the required field is `user_id` taken from the Cloud Foundry JWT token. The platform may send additional attributes.

Example JSON before encoding:

```json
{
  "user_id": "683ea748-3092-4ff4-b656-39cacc4d5360"
}
```

Header format:

```http
X-Broker-API-Originating-Identity: cloudfoundry <base64-encoded-json>
```

This is the identity of the user initiating the operation, distinct from Cloud Controller's identity used to authenticate the request to the broker. The broker should use this header only after authenticating the Cloud Foundry channel and validating its format. Base64 is merely encoding, not a signature or encryption. If both the header and `context` appear, `platform` in both places must match.

Not every broker business flow needs to know the end user. If the broker only manages resources per org/space, it can store `user_id` in audit logs when the header is present. If making per-user authorization decisions, establish a clear contract on trust and identity verification; never infer roles from `user_id` alone.

## 4. Organizations and Spaces Determine Resource Scope

Cloud Foundry uses RBAC to manage permissions. An org is the sharing unit for quotas, service availability, and domains. A space holds apps, service instances, and routes; space roles apply only within their respective space.

Important roles:

| Role | Scope | Service-Related Permissions |
|---|---|---|
| Admin | Entire foundation | Manages global service brokers and service plan access |
| Org Manager | Single org | Administers org, quotas, and spaces; cannot by default bind services or manage apps in spaces |
| Space Manager | Single space | Manages the space and members/settings within allowed scope |
| Space Developer | Single space | Manages apps and services; can provision instances and bind services to apps in the space |
| Space Auditor | Single space | Read-only visibility in the space |
| Space Supporter | Single space, CAPI-dependent | Assists troubleshooting apps and service bindings |

A user can hold multiple roles. An Org Manager does not automatically have permission to push apps or bind services; those actions require appropriate space roles such as Space Developer. A UAA client can also act as a non-human principal assigned org/space roles for automation or CI/CD.

This matters to service brokers because OSB requests are not a full mirror of Cloud Foundry RBAC. Cloud Controller performs user authorization checks before accepting operations. The broker must authenticate Cloud Controller and verify its own resource mappings and tenant scope; do not assume that merely having `space_guid` in a request proves the caller holds the Space Developer role.

## 5. Service Plan Access: Who Can Provision a Plan?

Service plan access is the right to see and create instances of a plan in the marketplace. It is a policy managed by Cloud Foundry, independent of whether the broker defines the service/plan in its catalog.

### 5.1. Standard Broker

For a standard broker:

- Admin creates and manages the broker with `cf create-service-broker`.
- Cloud Controller loads the catalog from the broker, validates it, and stores it in its database.
- New service plans default to private (`none`).
- Admin must enable access for all orgs or specific orgs/plans before users can use them.

Example broker registration:

```bash
cf create-service-broker orders-broker broker-user broker-password https://broker.example.com
```

Cloud Controller calls the catalog and saves the broker configuration. When the broker URL uses HTTPS, Cloud Controller calls the broker over HTTPS. The broker must authenticate the username/password sent by Cloud Controller on requests.

### 5.2. Checking Plan Access

Admins can view access state with:

```bash
cf service-access
```

The command displays access states:

| Value | Meaning |
|---|---|
| `all` | Plan is public to all orgs/users |
| `none` | Plan is private; no org can use it |
| `limited` | Plan is available only in the listed orgs |

To enable the `standard` plan for the `payments` org:

```bash
cf enable-service-access postgresql -p standard -o payments
```

Flag usage patterns:

| Command | Outcome |
|---|---|
| `cf enable-service-access SERVICE` | Enables all plans of the service for all orgs |
| `cf enable-service-access SERVICE -p PLAN` | Enables one plan for all orgs |
| `cf enable-service-access SERVICE -o ORG` | Enables all plans of the service for one org |
| `cf enable-service-access SERVICE -p PLAN -o ORG` | Enables one plan for one org |

Disable access for a plan in an org:

```bash
cf disable-service-access postgresql -p standard -o payments
```

`enable-service-access` and `disable-service-access` require admin privileges. Once a plan is enabled for an org, users in that org see the plan via `cf marketplace`; Space Developers in spaces of that org can provision instances of that plan.

If multiple brokers publish the same service name, add `-b BROKER` to specify the target broker.

### 5.3. Space-Scoped Broker

Cloud Foundry supports space-scoped brokers. This broker type is registered within a space by a Space Developer using the `--space-scoped` option:

```bash
cf create-service-broker local-orders-broker broker-user broker-password https://broker.example.com --space-scoped
```

Plans of a space-scoped broker are visible only to users in the space where the broker was created. Visibility is not managed separately via `cf enable-service-access`; new plans are published to users in that space.

Do not confuse standard brokers with space-scoped brokers. Standard brokers suit services managed by admins and distributed to multiple orgs; space-scoped brokers suit brokers managed by Space Developers within a single space.

### 5.4. Service Plan Access Is Not Service Instance Sharing

These two features serve different purposes:

| Mechanism | Question Answered | Scope |
|---|---|---|
| Service plan access | Which orgs can see and create new instances from a plan? | Marketplace/plan access |
| Service instance sharing | Apps in which spaces/orgs can bind to an existing instance? | A specific service instance |

Enabling a plan for an org does not automatically share an existing instance. Sharing an instance also does not make every plan of the service appear in the target org's marketplace.

## 6. Provisioning Flow from Marketplace to Broker

A typical flow:

```mermaid
sequenceDiagram
    participant U as Space Developer
    participant CF as Cloud Controller
    participant B as Service broker
    participant DB as Broker repository
    participant P as Resource provider

    U->>CF: cf marketplace / create-service
    CF->>CF: Check org, space role, and plan access
    CF->>B: PUT /v2/service_instances/{instance_id}
    Note over CF,B: context: platform, organization_guid, space_guid, names
    B->>B: Authenticate Cloud Controller and validate context
    B->>DB: Save platform/org/space/resource mapping
    B->>P: Provision resource in provider scope
    P-->>B: Provider resource ID
    B->>DB: Save state and operation result
    B-->>CF: 200 OK or 202 Accepted
    CF-->>U: Service instance created / in progress
```

Cloud Controller verifies whether the user can use the plan in the org/space before calling the broker. The broker must still validate:

- Is `service_id` an offering managed by the broker?
- Does `plan_id` belong to that service definition and remain supported by the broker?
- Are `organization_guid` and `space_guid` valid per the profile?
- Does the instance ID already exist, and does it belong to the same platform/org/space?
- Are parameters valid against the plan's schema/policy?
- Which provider account/region/namespace will be used for that org/space?

CLI example:

```bash
cf target -o payments -s production
cf marketplace
cf create-service postgresql standard orders-db
cf services
```

`cf marketplace` displays only services/plans that the current org is permitted to access. `cf create-service` submits the provision request and Cloud Controller forwards the appropriate `context` to the broker.

## 7. Binding and Service Instance Sharing

When an app binds to an instance, Cloud Foundry sends a binding creation request. The binding's `context` describes the org/space associated with the service instance; `bind_resource` describes the consumer/platform resource being bound.

Example binding within the same space:

```json
{
  "service_id": "postgresql",
  "plan_id": "standard",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-8f12",
    "organization_name": "payments",
    "space_guid": "space-91ab",
    "space_name": "production"
  },
  "bind_resource": {
    "app_guid": "app-10aa",
    "space_guid": "space-91ab",
    "app_annotations": {
      "example.com/team": "orders"
    }
  }
}
```

In the Cloud Foundry profile:

- `bind_resource.app_guid` is the GUID of the app involved in the binding, unique within the platform.
- `bind_resource.space_guid` is the space containing the bound app, if sent by the platform.
- `bind_resource.app_annotations` is the app's metadata annotations, sent by supported Cloud Controller versions.
- `context.space_guid` is the space where the service instance was created.

`app_annotations` is optional application metadata, not proof of access rights. The broker can use it for routing, policy metadata, or auditing after authenticating the request; do not use annotations to replace platform role checks.

If both space GUIDs match, the app resides in the instance's origin space. If they differ, this may be a binding to a shared instance.

### 7.1. Enabling Service Instance Sharing

The broker must explicitly advertise that a service offering is shareable using Cloud Foundry-specific metadata:

```json
{
  "services": [
    {
      "id": "postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "metadata": {
        "shareable": true
      },
      "plans": [
        {
          "id": "standard",
          "name": "standard",
          "description": "Standard PostgreSQL plan"
        }
      ]
    }
  ]
}
```

`metadata.shareable` is a Cloud Foundry extension. If the value is `false` or omitted, service instance sharing is disabled. This is not a mandatory field in the generic OSB API.

When an instance is created in `development` and shared to `production`, apps in both spaces can bind to the same instance if permitted by the platform. The broker should distinguish origin from consumer:

```text
context.space_guid      = space-development
bind_resource.space_guid = space-production
```

### 7.2. Granting Binding Permissions by Space

The broker can issue different credentials depending on whether an app binds from the origin space or a shared space.

Example for a messaging service:

| Binding From | Permissions That Can Be Granted |
|---|---|
| Origin space `development` | Read and write |
| Shared space `production` | Read-only |
| Consumer space unknown | Do not guess permissions; handle per policy or reject if field is required |

This ensures apps in a shared space do not gain write or admin rights over data owned by apps in the origin space. The broker can use `app_guid` to create dedicated credentials per binding and persist the relationship between binding, instance, and consumer.

Do not simply issue a shared database admin user for every binding. When each binding has separate credentials, the broker can revoke one app's access without disrupting other apps.

### 7.3. Service Keys and CredHub

Cloud Foundry can create service keys without attaching to an app. When the request is for a service key, `bind_resource` may contain:

```json
{
  "credential_client_id": "cc_service_key_client"
}
```

`credential_client_id` is the CredHub client ID to which the broker must grant read access if the broker chooses to store credentials in CredHub and return a reference instead of plaintext credentials. The broker must be configured with CredHub permissions out-of-band and grant read access to the exact client ID. Do not confuse `credential_client_id` with `app_guid`: one serves the service key/CredHub flow, while the other identifies an app binding.

### 7.4. Behavior on Unshare

Cloud Foundry may delete bindings and revoke corresponding credential access when unsharing a service instance. However, service keys follow a different rule: only developers with permissions in the origin space can create service keys, and unsharing does not automatically delete existing service keys. The broker must design credential lifecycles and cleanup appropriately rather than assuming unsharing always removes every form of credential.

## 8. Handling Context in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides request models for OSB operations. The broker should isolate context extraction into a dedicated adapter and convert it into a stable internal model. Do not scatter raw JSON map lookups across service implementations.

### 8.1. Internal Cloud Foundry Context Model

Example application model:

```java
public record CloudFoundryScope(
        String organizationGuid,
        String organizationName,
        String spaceGuid,
        String spaceName,
        String instanceName) {
}
```

`CloudFoundryScope` is an application-defined model, not a mandatory OSB class. The adapter reads `context` from the framework's request model and converts it into a `Map<String, Object>` or equivalent DTO.

### 8.2. Validating and Normalizing Context

Example resolver using `Map` to illustrate validation rules. `legacyOrganizationGuid` and `legacySpaceGuid` are legacy top-level fields if provided by the request model:

```java
import java.util.Map;
import java.util.Objects;

public final class CloudFoundryContextResolver {

    public CloudFoundryScope resolve(
            Map<String, Object> context,
            String legacyOrganizationGuid,
            String legacySpaceGuid) {

        if (context == null || !"cloudfoundry".equals(context.get("platform"))) {
            throw new IllegalArgumentException("Unsupported or missing platform context");
        }

        String organizationGuid = consistentValue(
                text(context, "organization_guid"),
                legacyOrganizationGuid,
                "organization_guid");

        String spaceGuid = consistentValue(
                text(context, "space_guid"),
                legacySpaceGuid,
                "space_guid");

        return new CloudFoundryScope(
                required(organizationGuid, "organization_guid"),
                required(text(context, "organization_name"), "organization_name"),
                required(spaceGuid, "space_guid"),
                required(text(context, "space_name"), "space_name"),
                required(text(context, "instance_name"), "instance_name"));
    }

    private static String text(Map<String, Object> source, String key) {
        Object value = source.get(key);
        return value instanceof String string ? string : null;
    }

    private static String consistentValue(String contextValue,
                                          String legacyValue,
                                          String field) {
        if (contextValue != null && legacyValue != null
                && !Objects.equals(contextValue, legacyValue)) {
            throw new IllegalArgumentException("Conflicting " + field + " values");
        }
        return contextValue != null ? contextValue : legacyValue;
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value;
    }
}
```

This is an illustrative resolver for the Cloud Foundry profile. In a real application, use appropriate validation/domain exceptions so the framework maps them to OSB errors. If the broker must support older Cloud Foundry clients that omit some context fields, establish an explicit compatibility policy permitting only well-defined fallbacks; never silently accept missing or conflicting context.

### 8.3. Attaching Scope to Provisioning

The service implementation can call the resolver through an adapter:

```java
@Service
public class CloudFoundryInstanceService implements ServiceInstanceService {

    private final CloudFoundryRequestContextMapper contextMapper;
    private final CloudFoundryContextResolver contextResolver;
    private final InstanceProvisioner provisioner;

    public CloudFoundryInstanceService(
            CloudFoundryRequestContextMapper contextMapper,
            CloudFoundryContextResolver contextResolver,
            InstanceProvisioner provisioner) {
        this.contextMapper = contextMapper;
        this.contextResolver = contextResolver;
        this.provisioner = provisioner;
    }

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {

        return Mono.fromSupplier(() -> contextResolver.resolve(
                        contextMapper.toMap(request),
                        contextMapper.legacyOrganizationGuid(request),
                        contextMapper.legacySpaceGuid(request)))
                .flatMap(scope -> provisioner.provision(
                        request.getServiceInstanceId(),
                        request.getServiceDefinitionId(),
                        request.getPlanId(),
                        scope,
                        request.getParameters()));
    }
}
```

`CloudFoundryRequestContextMapper` and `InstanceProvisioner` are application-defined abstractions. The mapper translates the context model of the active Spring Cloud Open Service Broker version into a `Map`, keeping business logic independent of how the framework represents context. The code above illustrates only the create flow; production classes must implement the other `ServiceInstanceService` methods according to the published catalog and capabilities.

In the repository, store GUIDs as keys and store names/annotations as updatable metadata. When receiving an update request that changes only names or annotations, the broker can update internal metadata without creating a new provider resource.

### 8.4. Handling Context When Binding a Shared Service Instance

Create a dedicated binding model:

```java
public enum BindingLocation {
    ORIGIN_SPACE,
    SHARED_SPACE,
    UNKNOWN
}

public record CloudFoundryBindingScope(
        String instanceOrganizationGuid,
        String instanceSpaceGuid,
        String consumerSpaceGuid,
        String appGuid,
        BindingLocation location) {
}
```

The resolver must distinguish `context.space_guid` and `bind_resource.space_guid`:

```java
public CloudFoundryBindingScope resolveBinding(
        CloudFoundryScope instanceScope,
        String consumerSpaceGuid,
        String appGuid) {

    BindingLocation location = consumerSpaceGuid == null
            ? BindingLocation.UNKNOWN
            : instanceScope.spaceGuid().equals(consumerSpaceGuid)
                    ? BindingLocation.ORIGIN_SPACE
                    : BindingLocation.SHARED_SPACE;

    return new CloudFoundryBindingScope(
            instanceScope.organizationGuid(),
            instanceScope.spaceGuid(),
            consumerSpaceGuid,
            appGuid,
            location);
}
```

If `consumerSpaceGuid` is omitted, the result is `UNKNOWN`; never treat it as `SHARED_SPACE` or `ORIGIN_SPACE`. If policy requires knowing the consumer space, reject the request or require the platform to supply that field.

Once scope is determined, the binding use case selects roles/permissions for credentials. For example, apps in the origin space receive read-write permissions, whereas apps in a shared space receive read-only permissions. Do not infer permissions solely from space name or `app_guid`.

## 9. Context Can Change Over Time

Cloud Foundry allows renaming orgs, spaces, and service instances. Annotations can also be added, edited, or deleted. Therefore, `context` is not an immutable snapshot of all display attributes.

The broker should classify fields as:

| Field | Mutable? | How to Store |
|---|---|---|
| `organization_guid` | Should not change on rename | Stable org identity |
| `space_guid` | Should not change on rename | Stable space identity |
| `organization_name` | Yes | Update display metadata |
| `space_name` | Yes | Update display metadata |
| `instance_name` | Yes | Update display metadata |
| `organization_annotations` | Yes | Replace metadata snapshot per policy |
| `space_annotations` | Yes | Replace metadata snapshot per policy |
| `instance_annotations` | Yes | Replace metadata snapshot per policy |

If the broker supports platforms sending updates solely to change context, it must advertise `allow_context_updates: true` in the catalog endpoint per the OSB profile. Upon receiving a context-only update, update only permitted metadata; never interpret an org or space name change as a request to migrate provider resources.

If a GUID changes unexpectedly, that is not a normal rename. The broker must verify the request, mappings, and the platform's move/share policy before updating tenant scope. Never transfer resource ownership merely because a new request carries a different GUID.

## 10. Protecting Context and Tenant Boundaries

`context` is sent by the platform in the request body. The broker should trust it only after authenticating Cloud Controller using registered credentials or an equivalent mechanism. Key measures:

1. Authenticate every request to broker endpoints; do not protect only provision while skipping bind, update, or delete.
2. Tie the platform/foundation ID to authenticated credentials or endpoints; do not use `platform: cloudfoundry` to distinguish multiple foundations.
3. Query repositories by platform ID + org GUID + instance ID, not solely by instance ID.
4. For bindings, check instance owner scope and consumer scope separately.
5. Never use org/space names as authorization keys.
6. Never trust annotations as roles or permissions. Annotations are platform-managed metadata, not credentials.
7. Never log raw parameters, credentials, or originating identity unnecessarily.
8. When `context` and legacy fields conflict, reject the request and record a redacted audit log.

If the broker needs to call the Cloud Controller API to read additional data, use a dedicated UAA client with least-privilege roles. Cloud Foundry supports non-user UAA clients with client credentials; org/space roles can be assigned to the client. Never use a foundation-wide admin token merely to look up one org or space.

## 11. Testing Context, Org, Space, and Service Access Alignment

Test both OSB requests and Cloud Foundry marketplace configuration:

| Scenario | Expected Result |
|---|---|
| Provision with `platform=cloudfoundry` context and valid GUIDs | Broker persists exact platform/org/space scope |
| Missing `organization_guid` or `space_guid` per profile | Request is explicitly rejected |
| `context` and legacy top-level GUIDs match | Request is normalized into a single scope |
| `context` and legacy GUIDs differ | Request is rejected; provider is not called |
| Org or space renamed, GUID unchanged | Display metadata updated; no new tenant/resource created |
| Annotations omitted by older CAPI | Broker still succeeds since annotations are optional |
| Standard broker plan not enabled | Plan does not appear to org users and cannot be provisioned from marketplace |
| Admin enables plan for an org | Space Developers in the org see the plan and can provision in spaces |
| Org Manager without Space Developer role | Not permitted by default to bind or instantiate services in a space |
| Space-scoped broker | Plan appears only in the space where the broker was registered |
| Shareable instance, app binds from origin space | Broker recognizes consumer in the origin space |
| Shareable instance, app binds from another space | Broker compares `context.space_guid` with `bind_resource.space_guid` and enforces shared-space policy |
| Service key has `credential_client_id` | Broker grants CredHub permission to that exact client if using credential references |
| Another foundation calls same broker URL/credentials without isolation | Architecture must add dedicated URLs or credentials before multi-foundation use |

Example resolver test:

```java
class CloudFoundryContextResolverTests {

    private final CloudFoundryContextResolver resolver =
            new CloudFoundryContextResolver();

    @Test
    void rejectsConflictingLegacyAndContextGuids() {
        Map<String, Object> context = Map.of(
                "platform", "cloudfoundry",
                "organization_guid", "org-a",
                "organization_name", "payments",
                "space_guid", "space-a",
                "space_name", "production",
                "instance_name", "orders-db");

        assertThatThrownBy(() -> resolver.resolve(context, "org-b", "space-a"))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("organization_guid");
    }
}
```

The test above uses JUnit and AssertJ; imports and test fixtures can be added per project setup. Beyond unit tests, run integration tests with Cloud Controller or a test environment to verify service access, roles, and sharing are enforced properly by the platform.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `organization_name` as tenant ID | Org renames create new tenants or break mappings | Use `organization_guid` |
| Using `space_name` as resource scope | Space renames break ownership | Use `space_guid` |
| Treating `context` as authentication | Callers spoof org/space in JSON | Authenticate Cloud Controller and verify resource ownership |
| Treating `context.platform` as foundation ID | Multiple Cloud Foundry foundations collide | Use dedicated URLs or credentials per foundation |
| Confusing service plan access with instance sharing | Opens plans to wrong orgs or grants overly broad binding access | Manage the two mechanisms separately |
| Assuming Org Managers automatically have bind rights | Users get rejected when operating in spaces | Check Space Developer or appropriate role |
| Storing only instance context while ignoring consumer space | Cannot distinguish origin-space vs. shared-space bindings | Store `bind_resource.space_guid` and app GUID per binding |
| Treating annotations as permissions | Metadata can change and is not proof of role | Use annotations only for verified policy metadata |
| Sharing credentials across all bindings | Unbinding one app breaks other apps | Separate credentials per binding when appropriate |
| Treating `credential_client_id` as app GUID | Grants CredHub access to the wrong principal | Distinguish service keys from app bindings |
| Assuming disabling a plan deletes old instances | Can cause accidental cleanup or unexpected outage | Separate new provisioning access from existing instance lifecycles |

## 13. Implementation Checklist

- [ ] Authenticate Cloud Controller before processing any OSB request.
- [ ] Read `context.platform` and verify it is `cloudfoundry` when applying the Cloud Foundry profile.
- [ ] Persist org/space GUIDs as identifiers; use names only for display.
- [ ] Cross-check `context` GUIDs against top-level legacy GUIDs when both are present.
- [ ] Treat annotations as optional metadata, never as access permissions.
- [ ] Bind platform/foundation ID to authenticated credentials or URLs.
- [ ] Check service plan access in Cloud Foundry before provisioning.
- [ ] Distinguish standard brokers from space-scoped brokers.
- [ ] Understand Space Developer, Space Manager, Org Manager, and Admin roles.
- [ ] If supporting sharing, advertise `metadata.shareable: true` and verify consumer space on bind.
- [ ] Persist origin space and consumer space separately for bindings.
- [ ] Issue per-binding credentials and revoke the exact scope on unbind/unshare.
- [ ] Use `credential_client_id` only for corresponding service key/CredHub flows.
- [ ] If supporting context-only updates, advertise `allow_context_updates: true`.
- [ ] Test renames, plan access, roles, sharing, multi-foundation isolation, and context conflicts.

## 14. References

- [Open Service Broker API v2.17 Specification](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md)
- [Open Service Broker API Profile — Cloud Foundry Context Object](https://github.com/cloudfoundry/servicebroker/blob/master/profile.md#cloud-foundry-context-object)
- [Cloud Foundry — Managing Service Brokers](https://docs.cloudfoundry.org/services/managing-service-brokers.html)
- [Cloud Foundry — Managing access to Service Plans](https://docs.cloudfoundry.org/services/access-control.html)
- [Cloud Foundry — Orgs, spaces, roles, and permissions](https://docs.cloudfoundry.org/concepts/roles.html)
- [Cloud Foundry — Service Instance sharing](https://docs.cloudfoundry.org/services/enable-sharing.html)
- [Cloud Foundry — Using metadata](https://docs.cloudfoundry.org/adminguide/metadata.html)
- [Cloud Foundry — Managing service instances with the cf CLI](https://docs.cloudfoundry.org/devguide/services/managing-services.html)

The `context`, `bind_resource`, and `X-Broker-API-Originating-Identity` fields in this lesson are based on the Open Service Broker API Profile for Cloud Foundry. Marketplace permissions, service plan access, roles, and sharing are based on Cloud Foundry documentation; exact behavior may vary depending on the Cloud Controller and `cf` CLI versions operated by the foundation.
