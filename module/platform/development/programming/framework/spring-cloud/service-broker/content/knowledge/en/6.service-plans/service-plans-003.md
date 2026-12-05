# Plan-Level `bindable` Inheritance and Override Rules

## 1. Why Is `bindable` Needed at Two Levels?

In the Open Service Broker API (OSB API), `bindable` indicates whether a service instance can be bound to an application or consumer. When binding is supported, the broker typically issues credentials, connection endpoints, or configuration needed for the consumer to use the instance.

A service can offer multiple plans with different usage modes. For example, a PostgreSQL service might have an `application` plan that lets applications receive dedicated credentials, while a `dashboard-only` plan only allows users to operate through an admin UI. If there were only a single `bindable` flag at the service level, the broker would struggle to accurately describe the difference between plans.

The OSB API solves this with two configuration levels:

- `service.bindable` is the default value applied to all plans belonging to the service.
- `plan.bindable` is an optional plan-level value. When declared, it overrides the service-level value for that plan.

This rule allows a single service to have both bindable and non-bindable plans while keeping configuration concise for plans sharing the same policy.

## 2. Inheritance and Override Rules

### 2.1. Service-Level `bindable` Is the Default

In the catalog's Service Offering Object, the `bindable` field is required. It specifies by default whether Service Instances of the service can be bound. This value applies to every plan that does not declare its own `bindable`.

Example of a service allowing binding by default:

```json
{
  "id": "managed-database",
  "name": "Managed Database",
  "description": "Managed database",
  "bindable": true,
  "plans": [
    {
      "id": "standard",
      "name": "Standard",
      "description": "Standard database plan"
    },
    {
      "id": "premium",
      "name": "Premium",
      "description": "High-performance database plan"
    }
  ]
}
```

Neither plan declares `bindable`, so both inherit `true` from the service. The broker does not need to repeat the same value on every plan.

### 2.2. Plan-Level `bindable` Is the Override

The `bindable` field on a Service Plan Object is optional. If present, its value takes precedence over `service.bindable` for the plan in question. Both `true` and `false` are valid override values.

Example of a service allowing binding by default, while the `dashboard-only` plan disables binding:

```json
{
  "id": "managed-database",
  "name": "Managed Database",
  "description": "Managed database",
  "bindable": true,
  "plans": [
    {
      "id": "application",
      "name": "Application",
      "description": "Allows applications to connect",
      "free": false
    },
    {
      "id": "dashboard-only",
      "name": "Dashboard Only",
      "description": "Use only via management dashboard",
      "free": false,
      "bindable": false
    }
  ]
}
```

Result:

- The `application` plan has no `bindable` field, so it inherits `true` from the service.
- The `dashboard-only` plan declares `bindable: false`, so it does not allow binding even though the service defaults to `true`.

The reverse override direction is also supported. A service can disallow binding by default while a specific plan enables binding:

```json
{
  "id": "analytics-service",
  "name": "Analytics Service",
  "description": "Data analytics service",
  "bindable": false,
  "plans": [
    {
      "id": "managed-dashboard",
      "name": "Managed Dashboard",
      "description": "Access via dashboard"
    },
    {
      "id": "application-api",
      "name": "Application API",
      "description": "Allows applications to connect via API",
      "bindable": true
    }
  ]
}
```

In this example, `managed-dashboard` inherits `false`, while `application-api` overrides it to `true`. If at least one plan is effectively bindable, the broker must implement service binding handling for that plan.

### 2.3. Formula for Determining the Effective Value

The rule can be expressed as a formula:

\[
\text{effectiveBindable}(service, plan) =
\begin{cases}
plan.bindable, & \text{if plan.bindable is declared} \\
service.bindable, & \text{if plan.bindable is omitted}
\end{cases}
\]

The key point is distinguishing `false` from omitting the field:

- `bindable: false` is an explicit decision: the plan does not support binding.
- Omitting `bindable` on a plan means using the service's default value.

Do not treat `false` as an empty or default value. If the internal configuration system uses a nullable boolean type, preserve all three states: `true`, `false`, and `null`.

### 2.4. Decision Table

| `service.bindable` | `plan.bindable` | Effective Value | Meaning |
|---|---|---|---|
| `true` | Omitted | `true` | Plan inherits binding permission. |
| `false` | Omitted | `false` | Plan inherits non-bindable state. |
| `true` | `true` | `true` | Plan explicitly declares itself bindable. |
| `true` | `false` | `false` | Plan disables binding despite service default enabled. |
| `false` | `true` | `true` | Plan enables binding despite service default disabled. |
| `false` | `false` | `false` | Plan remains non-bindable. |

When reading the catalog, compute the effective value per plan. You cannot conclude every plan is bindable just by looking at `service.bindable` if some plans define their own overrides.

## 3. Consequences for Platform Behavior

The platform reads the catalog to know which plans can be bound. Under the OSB API, if `bindable: true` is declared at the service or plan level, the platform may send binding creation requests for instances of that service/plan. If the effective value is `false`, the platform must not send binding requests for instances using that plan.

This affects both user experience and platform automation behavior:

- A bindable plan can supply connection details to applications via binding operations.
- A non-bindable plan can still be provisioned and used in other ways, such as via a dashboard, a separate admin workflow, or capabilities that do not issue application credentials.
- The platform should not display or perform binding operations for a plan whose effective value is `false`.

`bindable` only describes a plan's binding capability. It does not determine whether the service can be provisioned, whether it supports updates, whether it is free, or whether it can be deprovisioned. Those capabilities are governed by other fields and endpoints.

### 3.1. Binding Still Requires Broker-Side Authorization Checks

When `effectiveBindable` is `true`, it permits the platform to request a binding; it does not mean every consumer is automatically authorized. The broker still must verify:

- Whether the instance exists and is in a state that permits binding.
- Whether the service ID and plan ID in the request match the provisioned instance.
- Whether the consumer, organization, space, or namespace is allowed to use the instance.
- Whether binding parameters are valid and within plan limits.
- Whether the request is a retry of an existing binding.

If a plan is not bindable yet the broker still receives a binding request due to an old client, cached catalog, or misbehaving client, the broker must reject it following the OSB API error model and not create credentials. Never rely solely on the platform UI to protect resources.

## 4. Relationship with Service Binding in Spring Cloud

In Spring Cloud Open Service Broker, the catalog is represented by models such as `ServiceDefinition`, `Plan`, and `Catalog`. In current library versions, `ServiceDefinition` has a boolean `bindable` property; `Plan` has a `Boolean` `bindable` property to represent both overridden and undeclared cases.

The difference between the two data types is important:

- `ServiceDefinition.bindable` always has a boolean value serving as the service default.
- `Plan.bindable` can be `true`, `false`, or `null`.
- When `Plan.bindable` is `null`, the serializer can omit the field from JSON so the platform applies the inheritance rule.
- When `Plan.bindable` is `false`, the JSON must contain `"bindable": false` to express the override disabling binding.

Example building a catalog with builders:

```java
Plan inheritedPlan = Plan.builder()
        .id("standard")
        .name("Standard")
        .description("Inherits binding policy from service")
        // Do not call bindable(): plan-level field is not declared
        .build();

Plan nonBindablePlan = Plan.builder()
        .id("dashboard-only")
        .name("Dashboard Only")
        .description("Does not issue bindings to applications")
        .bindable(false)
        .build();

Plan explicitlyBindablePlan = Plan.builder()
        .id("application")
        .name("Application")
        .description("Allows applications to receive credentials")
        .bindable(true)
        .build();

ServiceDefinition service = ServiceDefinition.builder()
        .id("managed-database")
        .name("Managed Database")
        .description("Managed database")
        .bindable(true)
        .plans(inheritedPlan, nonBindablePlan, explicitlyBindablePlan)
        .build();
```

Using a service default of `true`: `inheritedPlan` has effective value `true`, `nonBindablePlan` has effective value `false`, and `explicitlyBindablePlan` has effective value `true`.

If you want the service default to be `false` while still having one bindable plan, set `.bindable(false)` on `ServiceDefinition` and `.bindable(true)` on the plan to enable. Always verify builder signatures against the version of Spring Cloud Open Service Broker the application uses; the examples above illustrate the API model and do not substitute for checking the actual dependency.

### 4.1. Implementing ServiceInstanceBindingService

If any plan has `effectiveBindable = true`, the broker must implement a binding service, typically `ServiceInstanceBindingService`, with create and delete binding operations according to the contract. In Spring Cloud Open Service Broker, the framework routes OSB requests to the implementation provided by the application.

If all plans have effective value `false`, the platform must not send binding requests for those plans. When a broker provides no bindings at all, the application does not need to advertise bindable capability and can use the framework's default configuration for service bindings according to the library version.

In the implementation, use the same policy source to generate the catalog and validate binding requests. If the catalog shows a plan is non-bindable while the request handler allows it, the broker could issue credentials contrary to the published contract. If the catalog shows a plan is bindable while the handler rejects all requests, the platform will expose an unusable capability.

## 5. Practical Design Scenarios

### 5.1. Service with Some Dashboard-Only Plans

Suppose the broker provides an analytics service:

| Plan | `service.bindable` | `plan.bindable` | Result |
|---|---:|---:|---|
| `dashboard-basic` | `true` | `false` | Dashboard only, no binding. |
| `application-standard` | `true` | Omitted | Binding allowed by default. |
| `application-premium` | `true` | Omitted | Binding allowed by default. |

This design fits when most plans allow application connections, while one plan is reserved for admin UI usage. Only the exception plan needs to declare `false`.

### 5.2. Service Non-Bindable by Default, Only One Plan Allows Binding

A backup service might allow application integration only in the enterprise tier:

| Plan | `service.bindable` | `plan.bindable` | Result |
|---|---:|---:|---|
| `managed-console` | `false` | Omitted | No binding. |
| `enterprise-api` | `false` | `true` | Binding allowed. |
| `archive-only` | `false` | Omitted | No binding. |

A service default of `false` prevents new plans from accidentally becoming bindable if developers forget to declare a dedicated policy. The enterprise plan must explicitly enable `true` and the broker must implement the corresponding binding handler.

### 5.3. Separating Credentials by Plan

Two plans can both be bindable while having different credential policies. For example, a `read-only` plan issues a read-only account, whereas a `read-write` plan grants write permissions. The `bindable` field does not describe these permission details; it only determines whether the plan supports binding. Actual permission scopes must be enforced by binding logic and the credential issuance system.

```mermaid
flowchart TD
    Service[Service: analytics]
    Default[service.bindable = true]
    PlanA[Plan: dashboard-only\nplan.bindable = false]
    PlanB[Plan: read-only\nplan.bindable omitted]
    PlanC[Plan: read-write\nplan.bindable omitted]
    NoBind[Do not create binding]
    Read[Binding with read-only permissions]
    Write[Binding with read/write permissions]
    Service --> Default
    Default --> PlanA --> NoBind
    Default --> PlanB --> Read
    Default --> PlanC --> Write
```

## 6. OSB API Version Compatibility

The plan-level `bindable` field was added in OSB API v2.11. Prior to this version, the catalog only had the service-level bindable flag, so older clients may not understand or apply plan-level overrides.

When a broker supports multiple platforms or client versions, compatibility must be considered:

- Clients that understand plan-level `bindable` can apply the exact override per plan.
- Older clients may rely solely on `service.bindable`, causing all plans to be seen with the service-level default.
- If the service defaults to `true` and a plan overrides to `false`, older clients may still display or attempt binding for that plan.
- If the service defaults to `false` and a plan overrides to `true`, older clients may not offer binding operations for the specifically enabled plan.

Therefore, determine the minimum OSB API version of target platforms. If legacy clients must be supported, the broker should pick a service-level value compatible with fallback behavior, validate binding requests on the server, and test against each platform. Never assume every platform handles plan-level overrides identically if they do not yet support the version introducing this field.

## 7. Changing `bindable` While a Service Is Already in Use

Catalog changes can affect already-provisioned instances. For example, a currently bindable plan is switched to non-bindable to stop issuing new credentials. The broker needs a transition plan so it does not lose the ability to manage existing bindings.

A safe process may include:

1. Identify which plan will stop allowing new bindings and audit existing bindings.
2. Update the catalog to publish `bindable: false` for that plan.
3. Preserve the ability to handle unbind and revoke credentials for old bindings.
4. Track active consumers and notify or execute migration workflows if needed.
5. Remove legacy binding logic or resources only after no bindings remain to be revoked.

Conversely, when switching a plan from non-bindable to bindable, fully implement and test create/delete binding handlers, credential issuance, and authorization checks before publishing `bindable: true`. If the catalog is cached on the platform, account for the window during which the platform has not yet received the change.

Never ignore unbind just because the current catalog sets the plan to `false`. The catalog value governs creating new bindings; the broker still needs to properly revoke previously issued bindings and handle instance lifecycle according to actual state.

## 8. Testing `bindable` Rules

Tests should verify both the published JSON values and the broker's behavior when receiving binding requests.

| Case | Expected Result |
|---|---|
| Service `true`, plan omitted | Plan JSON omits `bindable`; effective value is `true`. |
| Service `false`, plan omitted | Plan JSON omits `bindable`; effective value is `false`. |
| Service `true`, plan `false` | Plan JSON contains `"bindable": false`; platform does not request binding for this plan. |
| Service `false`, plan `true` | Plan JSON contains `"bindable": true`; plan is bindable if client supports override. |
| At least one plan effectively `true` | Broker has an implementation handling create and delete binding. |
| Effectively `false` plan receives binding request | Broker rejects and does not create credentials or binding resources. |
| Plan changes from `true` to `false` | Existing bindings can still unbind and old credentials are revoked. |
| Plan changes from `false` to `true` | Handlers and credential policies are ready before catalog publishes the change. |
| Old client does not support v2.11 | Service-level fallback behavior is tested and accounted for in compatibility policy. |

Inheritance logic can be tested with a small helper:

```java
boolean isEffectivelyBindable(ServiceDefinition service, Plan plan) {
    Boolean planBindable = plan.isBindable();
    return planBindable != null ? planBindable : service.isBindable();
}
```

This function accurately reflects the difference between `null` and `false`. Tests must cover all four service/plan combinations in the decision table, plus integration tests verifying catalog JSON serialization: inherited plans must omit the `bindable` field, while `false` overrides must appear explicitly.

## 9. Common Mistakes

- **Treating an undeclared plan as `false`:** breaks inheritance from the service. Use a data type capable of representing an undeclared state.
- **Treating `false` as absent:** the serializer drops `bindable: false`, causing the platform to apply the service's default `true`.
- **Reading only service-level:** binding validation ignores plan overrides and issues bindings for disallowed plans.
- **Setting service-level `false` and forgetting to enable the plan:** a plan meant to be bindable is still treated as non-bindable by the platform.
- **Publishing bindable before handlers exist:** the platform sends requests before the broker can create or revoke bindings.
- **Disabling unbind when a plan flips to false:** old credentials are never revoked and can continue accessing resources.
- **Ignoring legacy clients:** platforms without plan-level field support may interpret the catalog differently than the broker expects.
- **Confusing `bindable` with access permissions:** a bindable plan does not mean every consumer receives the same credential type or privileges.

## 10. Principles to Remember

1. `service.bindable` is a required field and serves as the default for the service's plans.
2. `plan.bindable` is an optional field; when declared, it overrides the service-level value.
3. Omitting `plan.bindable` differs from declaring `plan.bindable: false`.
4. The effective value is `plan.bindable` if non-null; otherwise `service.bindable`.
5. The platform may request bindings only when the effective value is `true`.
6. If any plan is bindable, the broker must support service binding handling for that plan.
7. In Spring Cloud Open Service Broker, `Plan.bindable` is nullable; keep `null` to inherit and use `false` to override off.
8. When changing policies, continue managing and revoking existing bindings properly across their lifecycle.
9. Check compatibility with older clients since plan-level `bindable` was introduced in OSB API v2.11.

## References

- [Open Service Broker API – Catalog Management](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#catalog-management): defines Service Offering, Service Plan, and `bindable` precedence rules.
- [Open Service Broker API – Release Notes](https://github.com/cloudfoundry/servicebroker/blob/master/release-notes.md): notes that plan-level `bindable` was added in v2.11.
- [Spring Cloud Open Service Broker – Plan API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/catalog/Plan.html): describes `Plan.isBindable()` and the builder for the nullable bindable field.
- [Spring Cloud Open Service Broker – ServiceDefinition API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/catalog/ServiceDefinition.html): describes `ServiceDefinition.isBindable()` at the service level.
- [Spring Cloud Open Service Broker – Service Bindings](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#service-bindings): requirement to implement `ServiceInstanceBindingService` when bindable plans exist, along with create/delete binding operations.
