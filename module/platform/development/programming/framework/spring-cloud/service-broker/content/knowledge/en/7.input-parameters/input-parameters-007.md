# Validating relationships between parameters, service plans, and customer entitlements

When a platform sends a provision or update request to a service broker, the request typically contains a service ID, plan ID, and a set of user-selected parameters. Each value may be valid in isolation yet invalid when combined with the remaining values. For example, an advanced backup parameter only makes sense for a plan supporting backups; a requested deployment region may lie outside the tenant's entitlement; or requested storage may exceed the customer's remaining quota.

Therefore, broker request validation must evaluate three factors together:

1. **Parameters** describe the configuration the user wants to apply.
2. **Service plan** defines the capabilities, limits, and configurations the broker can provide.
3. **Customer entitlement** defines which services, plans, regions, and quotas the customer/tenant is permitted to use.

In the SPRING_CLOUD_SERVICE_BROKER module, this validation belongs in the application/domain layer after the OSB request has been mapped into internal models and the caller/tenant identity has been verified. Infrastructure adapters receive only validated commands and execute operations against the backend. This organization lets the broker reject invalid configurations before creating resources while preventing client-supplied data from determining the client's own permissions.

## 1. Three data sources and trust levels

Not all data in a request carries the same level of trust. The broker must distinguish user-supplied data, broker-managed catalog data, and data from a trusted entitlement system.

| Source | Examples | Role | How to use |
|---|---|---|---|
| OSB request | service ID, plan ID, parameters, context | Expresses the caller's request | Treat as input requiring authentication and validation |
| Broker's catalog/plan registry | plan ID, RAM limits, backup feature, supported regions | Defines capabilities published by the broker | Use as the authoritative source to interpret plans and parameters |
| Entitlement/quota service | plans permitted for tenant, quotas, allowed regions | Defines customer permissions and budgets | Fetch from an authenticated source with freshness controls |
| Broker state store | owner, current plan, used resources, active operation | Reflects instance state and reservations | Use to verify relationships with existing resources |

Never trust fields such as tenantId, customerId, owner, isAdmin, or quota solely because they appear in request parameters or context. Those fields can be fabricated by the sender. Tenant and principal must be derived from the configured authentication/authorization mechanism, or from platform context only when the broker has a trusted channel to verify its origin.

Similarly, never let a client send a value like maxStorageGb=1000 and treat it as a granted limit. Limits must come from the broker's verified plan registry and entitlement records.

## 2. Distinguishing single-layer validation from relational validation

Single-layer validation checks one object in isolation. Relational validation checks multiple objects together.

| Check type | Example | Question |
|---|---|---|
| Syntax/type | storageGb is a positive integer | Does the value have the right type and format? |
| Parameter schema | backupEnabled is boolean, region is a string in an allowed set | Is the parameter defined and validly typed? |
| Parameter constraints | storageGb lies within 10–500 | Does the value fall within declared bounds? |
| Plan constraints | Basic plan does not support advanced backup | Does this plan support that parameter/feature? |
| Customer constraints | Tenant A lacks entitlement for the HA plan | Is the customer allowed to use this option? |
| Cross-parameter constraints | HA plan requires a region with at least two availability zones | Are the selections mutually compatible? |
| State constraints | An instance in UPDATE state rejects another update | Is the operation valid in the current state? |

A request may pass schema validation and still fail at the relational step. Example:

    {
      "service_id": "postgres-service",
      "plan_id": "basic-plan",
      "parameters": {
        "storageGb": 200,
        "backupEnabled": true,
        "region": "region-a"
      }
    }

Suppose Basic allows up to 50 GB and does not support advanced backups. All values may have valid types, yet the request is invalid for the plan. The broker must return an appropriate validation error before calling the backend.

## 3. Modeling plan capabilities and customer entitlements

Do not base validation logic on display-name strings like Basic, Premium, or Enterprise. Use stable IDs and strongly typed models for limits and capabilities.

Example internal plan model:

    public record PlanDefinition(
            String serviceId,
            String planId,
            long minStorageGb,
            long maxStorageGb,
            Set<String> supportedRegions,
            Set<String> features,
            int maxConnections) {
    }

Customer entitlement can be modeled separately:

    public record CustomerEntitlement(
            String tenantId,
            Set<String> allowedServiceIds,
            Set<String> allowedPlanIds,
            Set<String> allowedRegions,
            Map<String, Long> quotas,
            Instant expiresAt,
            String status) {
    }

The two models serve different purposes. A plan definition describes what the broker can supply; an entitlement describes which portion of that capability a customer is allowed to use and how much quota remains. Do not embed entitlements into the public catalog, because each tenant's permissions may differ and should not be disclosed to other tenants.

If the catalog varies by tenant, the broker may filter the services/plans that a tenant is allowed to see. However, catalog filtering only improves user experience. Every provision or update request must still enforce entitlement checks on the server, because callers can directly submit IDs of plans absent from the catalog they previously viewed.

## 4. Request validation workflow

A sound sequence for a provision request:

1. Authenticate the caller of the OSB endpoint.
2. Identify the tenant/principal from a trusted source.
3. Parse the request and verify basic structure.
4. Look up the service definition and plan by ID in the broker's catalog/registry.
5. Confirm the service and plan belong to the same service and allow provisioning.
6. Load the tenant's current entitlement; check status, expiration, and permission scope.
7. Validate each parameter against the general schema.
8. Validate parameter–plan relationships: features, region, storage, replica count, and dependent constraints.
9. Validate plan–entitlement relationships: whether the tenant is allowed to use the plan and requested capabilities.
10. Check remaining quota and existing resource state.
11. Atomically create the reservation/operation, and only then invoke the infrastructure adapter.

This sequence lets the broker reject unauthorized requests early and avoid consuming resources on invalid configurations. Some steps may need to run within the same transaction or be rechecked right before commit to prevent concurrent requests from overdrawing quota.

General flow:

    OSB request
        -> Authenticate caller
        -> Resolve trusted tenant
        -> Look up service and plan by ID
        -> Load entitlement
        -> Validate parameter schema
        -> Validate parameters against plan
        -> Validate plan against entitlement
        -> Check quota and state
        -> Reservation + operation
        -> Infrastructure adapter

If the schema, plan relationship, entitlement, or quota is invalid, the broker returns an appropriate OSB error and does not invoke the infrastructure adapter.

## 5. Examples of parameter–plan relationships

Suppose a broker offers databases with three plans:

| Plan | Storage | Backup | Regions | Connections |
|---|---:|---|---|---:|
| Basic | 10–50 GB | Basic | region-a | 50 |
| Standard | 10–500 GB | Basic/advanced | region-a, region-b | 200 |
| High Availability | 50–2000 GB | Advanced | region-a, region-b | 1000 |

Some relational rules:

- storageGb must fall within the selected plan's range.
- backupEnabled=true is valid only if the plan includes the corresponding backup feature.
- region must be in the set of regions supported by the plan.
- If replicaCount exceeds 1, the plan must support replication and the region must support the required topology.
- connectionLimit must not exceed what the plan provides.
- A parameter that only makes sense when another parameter is enabled must be checked conditionally. For example, backupRetentionDays is allowed only when backupEnabled=true.

Never validate each parameter solely in isolation. For instance, backupRetentionDays=30 may be valid as a day count yet invalid when backupEnabled=false. This is a cross-parameter constraint.

## 6. Example plan-aware Java validator

One design is transforming raw parameters into a normalized command, then validating that command against the plan definition. The following example illustrates a domain validator independent of HTTP and infrastructure SDKs:

    public record DatabaseParameters(
            long storageGb,
            boolean backupEnabled,
            int backupRetentionDays,
            String region,
            int connectionLimit) {
    }

    public record ValidationIssue(
            String field,
            String code,
            String message) {
    }

    public final class DatabaseParameterValidator {

        public List<ValidationIssue> validate(
                DatabaseParameters parameters,
                PlanDefinition plan) {

            List<ValidationIssue> issues = new ArrayList<>();

            if (parameters.storageGb() < plan.minStorageGb()
                    || parameters.storageGb() > plan.maxStorageGb()) {
                issues.add(new ValidationIssue(
                        "storageGb",
                        "OUT_OF_PLAN_RANGE",
                        "Storage exceeds plan limits"));
            }

            if (!plan.supportedRegions().contains(parameters.region())) {
                issues.add(new ValidationIssue(
                        "region",
                        "REGION_NOT_SUPPORTED",
                        "Deployment region is not supported by the plan"));
            }

            if (parameters.backupEnabled()
                    && !plan.features().contains("backup")) {
                issues.add(new ValidationIssue(
                        "backupEnabled",
                        "FEATURE_NOT_INCLUDED",
                        "Plan does not support backup"));
            }

            if (!parameters.backupEnabled()
                    && parameters.backupRetentionDays() > 0) {
                issues.add(new ValidationIssue(
                        "backupRetentionDays",
                        "DEPENDENT_PARAMETER",
                        "Backup retention period applies only when backup is enabled"));
            }

            if (parameters.connectionLimit() > plan.maxConnections()) {
                issues.add(new ValidationIssue(
                        "connectionLimit",
                        "OUT_OF_PLAN_RANGE",
                        "Connection limit exceeds plan limits"));
            }

            return List.copyOf(issues);
        }
    }

The classes and exceptions in the example are application-defined models. In a real system, you must also handle nulls, negative numbers, default values, and type conversions from JSON. Never cast directly from `Map<String, Object>` to long or boolean without handling mismatched types, missing fields, or out-of-range numbers.

One advantage of returning a list of ValidationIssue is that the broker can report multiple configuration errors at once rather than forcing users to fix them one by one. However, errors must not leak another tenant's entitlement info or internal backend details.

## 7. Validating customer entitlements

Entitlement answers whether a customer is permitted to use a service/plan and its associated features. One tenant may be allowed to use the database service only on Basic and Standard plans; another tenant may hold entitlements for High Availability or dedicated deployment regions.

Example:

| Entitlement attribute | Tenant A value | Rule |
|---|---|---|
| Services | postgres-service | Requested service must belong to the list |
| Plans | basic-plan, standard-plan | HA plan is disallowed |
| Regions | region-a | Cannot select region-b |
| Storage quota | 500 GB total | New reservation must not exceed quota |
| Instance quota | 10 instances | Cannot create an 11th instance |
| Status | ACTIVE | Reject if entitlement is expired or suspended |
| Expiration | Timestamp in the future | Check against server clock and renewal policy |

Example entitlement validation service:

    public final class EntitlementValidator {

        public List<ValidationIssue> validate(
                CustomerEntitlement entitlement,
                String serviceId,
                String planId,
                String region,
                Instant now) {

            List<ValidationIssue> issues = new ArrayList<>();

            if (!"ACTIVE".equals(entitlement.status())) {
                issues.add(new ValidationIssue(
                        "entitlement",
                        "ENTITLEMENT_INACTIVE",
                        "Service entitlement is currently inactive"));
            }

            if (!entitlement.expiresAt().isAfter(now)) {
                issues.add(new ValidationIssue(
                        "entitlement",
                        "ENTITLEMENT_EXPIRED",
                        "Service entitlement has expired"));
            }

            if (!entitlement.allowedServiceIds().contains(serviceId)) {
                issues.add(new ValidationIssue(
                        "serviceId",
                        "SERVICE_NOT_ENTITLED",
                        "Customer is not entitled to use this service"));
            }

            if (!entitlement.allowedPlanIds().contains(planId)) {
                issues.add(new ValidationIssue(
                        "planId",
                        "PLAN_NOT_ENTITLED",
                        "Customer is not entitled to use this plan"));
            }

            if (!entitlement.allowedRegions().contains(region)) {
                issues.add(new ValidationIssue(
                        "region",
                        "REGION_NOT_ENTITLED",
                        "Customer is not entitled to deploy in this region"));
            }

            return List.copyOf(issues);
        }
    }

This illustrative snippet assumes the entitlement has already been fetched for the verified tenant. In a real application, handle missing entitlements, null expiration timestamps depending on schema, revoked states, and failures when the entitlement service is unreachable. Never default to allowing access when entitlement cannot be verified; a fail-open or fail-closed policy must be clearly defined, and cost-incurring resource creation generally requires rejecting requests when entitlement cannot be verified.

## 8. Checking quotas and preventing over-allocation under concurrent requests

A common bug is reading 100 GB of remaining quota, then two concurrent requests both check at the same time and each creates an 80 GB resource. Both see their own request as valid, yet the combined 160 GB exceeds the quota.

Therefore, quota checks and resource reservations must be atomic. One approach:

1. Read entitlement and current usage.
2. Start a transaction or use an atomic compare-and-set reservation mechanism.
3. Create a reservation tied to the tenant and operation ID, ensuring used + reserved + requested does not exceed quota.
4. Commit the reservation before dispatching the provisioning job.
5. When provisioning succeeds, convert the reservation into actual usage.
6. On total failure or operation cancellation, release the reservation idempotently.

With multiple broker replicas, an in-memory lock on a single instance is insufficient. Use database constraints, row-level locks, optimistic versioning, atomic updates, or a quota service with a consistent reservation API.

Reservations also need a TTL and a reconciliation process. If a worker crashes midway, a reservation should not remain held indefinitely; yet it also must not be released if the backend already created the resource. The reconciler must cross-check the operation, reservation, and actual backend state before deciding whether to release or convert to usage.

## 9. Validation when updating plans or parameters

Provisioning and updating have different contexts. During provisioning, the broker validates initial configuration. During an update, the broker must also compare the current state against the target state and determine whether the change can be performed safely.

For example, an instance is running on Standard with 120 GB of storage. A user sends an update to downgrade to Basic, which caps storage at 50 GB. The request may be schema-valid yet unapplicable because current storage exceeds the target plan's maximum.

During an update, verify:

- The instance exists, belongs to the right tenant, and is in an updatable state.
- The service ID in the request matches the persisted service of the instance.
- The target plan belongs to that service and the current entitlement permits using it.
- The source/target plan pair is allowed by the transition policy.
- New parameters are valid under the target plan.
- The change does not violate existing data, quotas, region, bindings, or other dependencies.
- No other lifecycle-changing operation is currently running on the same instance.

Do not overwrite the current plan in the state store immediately upon receiving the request. For asynchronous updates, persist currentPlanId, targetPlanId, and operation ID separately. Update the effective plan only after the backend confirms success. If the update partially fails, reconcile or roll back before releasing the reservation.

## 10. Integrating validation into the application service

The OSB handler should focus on translating framework requests into commands. The application service coordinates validators and repositories. A conceptual flow:

    public Mono<ProvisionResult> provision(ProvisionCommand command) {
        return tenantResolver.resolve(command.authenticatedCaller())
                .flatMap(tenant -> catalogRepository
                        .findPlan(command.serviceId(), command.planId())
                        .switchIfEmpty(Mono.error(new UnknownPlanException()))
                        .flatMap(plan -> entitlementRepository
                                .findCurrent(tenant.id())
                                .switchIfEmpty(Mono.error(
                                        new MissingEntitlementException()))
                                .flatMap(entitlement -> validateAndReserve(
                                        command, tenant, plan, entitlement))))
                .flatMap(reservation -> infrastructureProvisioner
                        .provision(reservation.command())
                        .flatMap(result -> completeReservation(reservation, result))
                        .onErrorResume(error ->
                                compensateReservation(reservation, error)));
    }

This is Reactor pseudocode illustrating dependency order, not a complete implementation. Clearly define transaction boundaries, error classification, and behavior when infrastructureProvisioner times out even though the backend may have partially executed. If validation must call blocking services, do not run them directly on the event loop.

Separate components for independent testing:

| Component | Responsibility |
|---|---|
| Parameter schema validator | Checks types, required fields, ranges, enums, and structure |
| Plan compatibility validator | Checks parameters and capabilities against the plan |
| Entitlement validator | Checks service, plan, feature, and region permissions |
| Quota reservation service | Atomically reserves and safely releases quota |
| Instance state validator | Checks state, owner, and active operations |
| Application service | Coordinates validation, reservation, and provisioning |
| OSB error mapper | Maps domain errors to OSB/framework-compliant responses |

## 11. Error responses and avoiding information leakage

When validation fails, the broker must distinguish request errors, authorization errors, and dependency errors:

| Error category | Example | Handling |
|---|---|---|
| Invalid parameter | Wrong type, out of range, missing required field | Return a request error per OSB contract |
| Plan incompatibility | Feature absent from plan or unsupported region | Reject configuration and safely identify the offending field |
| Entitlement denied | Tenant not permitted to use the plan or region | Reject per authorization policy |
| Quota exceeded | Storage quota or instance quota exhausted | Reject or guide the customer on handling quota |
| Entitlement unavailable | Cannot verify permissions due to dependency failure | Do not provision while permissions remain unverified |
| Concurrent modification | Instance has another active operation or version changed | Ask caller to re-read state or follow retry rules |

Specific HTTP status codes and error bodies must match the OSB and Spring Cloud Open Service Broker versions supported by the application. Do not invent out-of-contract responses solely to expose an internal error code. Error mappers should provide enough info for users to fix requests without leaking other tenants' quotas, anti-fraud rules, secrets, stack traces, or backend API internals.

Logs should include correlation ID, normalized tenant ID, service/plan ID, operation ID, and error code. Avoid logging full parameters if they may contain passwords, tokens, personal data, or sensitive settings. You can log invalid field names and validation types for diagnostics without storing sensitive values.

## 12. Testing parameter–plan–entitlement relationships

Unit tests should cover both valid cases and cases where individual components look valid in isolation yet the overall relationship is invalid.

| Test case | Expected outcome |
|---|---|
| Parameters within plan limits and tenant holds entitlement | Validation succeeds |
| Storage exceeds plan max while still below tenant quota | Rejected due to plan constraint |
| Plan valid yet tenant lacks entitlement for the plan | Rejected due to entitlement |
| Tenant holds plan entitlement yet region is unsupported by plan | Rejected due to plan compatibility |
| Region supported by plan yet tenant lacks entitlement for that region | Rejected due to entitlement |
| Backup retention greater than 0 when backup is disabled | Rejected due to inter-parameter dependency |
| Target plan valid yet instance is currently UPDATE | Rejected due to state conflict |
| Two concurrent requests competing for remaining quota | Only reservations fitting the quota are committed |
| Entitlement expired | Provision/update rejected per policy |
| Entitlement service unreachable | Never auto-grant access when entitlement cannot be verified |
| Worker retries after partial provision | Reservation and resource reconciled without duplicates |

Beyond unit tests, write integration tests for transactions/reservations and contract tests through OSB endpoints. Concurrency tests should run across multiple transactions or workers to prove quota cannot be exceeded under concurrent requests. Tests must also verify post-failure state, since verifying the HTTP response alone does not prove the broker released reservations or preserved accurate instance state.

## 13. Common mistakes

- Validating individual parameters without checking cross-parameter relationships.
- Trusting tenant IDs, quotas, or roles sent by the client in the request.
- Checking entitlements only when rendering the catalog while skipping checks during provision/update.
- Using display plan names to determine limits instead of stable IDs.
- Treating free=true or a metadata flag as proof that a customer is entitled.
- Reading quota and provisioning without atomic reservation.
- Releasing a reservation immediately on timeout even though the backend may have created the resource.
- Using the exact same validator for provision and update without considering current instance state.
- Returning entitlement details or backend configuration in public errors.

## Conclusion

Validating relationships between parameters, service plans, and customer entitlements is an essential safeguard before a service broker creates or modifies resources. The broker must interpret requests using a trusted catalog/plan registry, determine the tenant from the authenticated caller, validate parameters against plan capabilities, and check current entitlements and quotas. For quotas, atomic reservations are required to handle concurrent requests; for updates or asynchronous operations, state and operations must stay consistent across retries, partial failures, and reconciliation. When these checks are structured inside the application/domain layer, a Spring Cloud broker can offer flexible services while enforcing each customer's permissions and resource limits.
