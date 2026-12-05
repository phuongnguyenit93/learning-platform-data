# Catalog Does Not Appear or Plans Are Not Visible in the Marketplace

In a Spring Cloud service broker compliant with the Open Service Broker API (OSB API), the catalog is the list of services and plans that the platform can discover. The platform reads the catalog from the broker's endpoint and then decides which services and plans can be displayed in the marketplace. As a result, a service may exist in code and the broker may run normally, yet not appear in the marketplace; or the service may appear while certain plans are not visible.

The issue usually lies at one of the boundaries: the broker returns an incorrect or incomplete catalog; the platform cannot reach the endpoint; broker registration or authentication is misconfigured; the catalog is cached; the service/plan has not been granted access; or the marketplace layer applies additional visibility rules of its own. Each layer must be checked to determine where the data is being lost.

This lesson guides diagnostics starting from the HTTP endpoint `GET /v2/catalog`, service and plan JSON structure, display metadata, Spring Cloud Open Service Broker configuration, broker registration on Cloud Foundry, and catalog integration with Kubernetes. It also covers checking access permissions, caching, versions, serialization errors, and testing to prevent catalogs from disappearing after deployments.

## 1. Understanding the Catalog Flow

The OSB API defines the catalog endpoint for the platform to fetch the list of service offerings provided by the broker. The broker returns a list of services along with each service's plans. The platform can store the catalog, synchronize it into an internal registry, and use that data to build the marketplace.

General flow:

~~~mermaid
sequenceDiagram
    participant U as Operator
    participant M as Marketplace
    participant P as Platform service manager
    participant B as Spring Cloud broker
    participant C as Catalog configuration
    U->>P: Register/update broker
    M->>P: Request available services
    P->>B: GET /v2/catalog
    B->>C: Build service and plan list
    C-->>B: Catalog model
    B-->>P: 200 + JSON catalog
    P->>P: Validate, cache and apply access policy
    P-->>M: Visible services and plans
~~~

The catalog can be lost at several steps:

- The platform cannot connect to the broker or authentication fails.
- The broker returns JSON that does not match the OSB schema.
- A service or plan is excluded from the catalog due to configuration.
- The platform receives the catalog but fails to sync or caches an older version.
- The service is synced but not yet enabled for the organization/tenant.
- The marketplace applies filters based on permissions, tags, visibility, or policy.
- The user is viewing the wrong marketplace, organization, region, or cluster.

Do not start by modifying the marketplace UI. First verify whether the platform is actually receiving the services and plans from the catalog endpoint.

## 2. Directly Inspecting the GET /v2/catalog Endpoint

The first step is to call the catalog endpoint using the exact URL registered with the platform. The OSB API normally uses the `/v2/catalog` path; the broker may be deployed behind a reverse proxy or context path, so verify the actual URL.

Example using curl:

~~~bash
curl --fail-with-body \
  --user "$BROKER_USERNAME:$BROKER_PASSWORD" \
  --header "X-Broker-API-Version: 2.14" \
  --header "Accept: application/json" \
  "https://broker.example.com/v2/catalog"
~~~

This is an illustrative example. Use the API version supported by your platform and the credentials provisioned for the environment under inspection. Do not put real passwords directly into shell history or tickets. On Windows, you can use PowerShell `Invoke-RestMethod` or an HTTP client tool approved by your organization.

Basic checks to verify:

| Item | Expected Result |
|---|---|
| DNS/TLS | Hostname resolves and certificate is valid |
| HTTP status | 200 OK |
| Content-Type | application/json |
| Authentication | Broker accepts the platform's credentials |
| JSON syntax | Parses cleanly without errors |
| Catalog schema | Contains the `services` field with valid structure |
| Service count | Contains expected services |
| Plan count | Each service contains expected plans |
| API version | Compatible with the platform |

If the request fails, save the status, response headers, correlation ID, and a redacted excerpt of the body. If the request succeeds, save a sanitized copy of the catalog to compare against what the platform displays.

## 3. Distinguishing Endpoint Errors from Display Errors

The following symptoms help narrow down the problem quickly:

| Observation | Area to Check |
|---|---|
| DNS does not resolve | DNS, service discovery, or hostname |
| TLS handshake fails | Certificate, trust store, ingress, or proxy |
| Connection refused/timeout | Service, port, network policy, load balancer |
| 401 Unauthorized | Broker credentials or authentication configuration |
| 403 Forbidden | Authorization, ingress policy, or account scope |
| 404 Not Found | Base URL, context path, route, or endpoint mapping |
| 406/415 | Accept or Content-Type headers and HTTP configuration |
| 5xx | Broker startup, catalog builder, dependencies, or exception handler |
| 200 but `services` is empty | Catalog configuration or filtering inside the broker |
| 200 with service present but plans missing | Plan registration, filtering, or serialization |
| Endpoint complete but marketplace missing items | Platform sync, cache, access policy, or marketplace filter |

An HTTP 200 only proves the endpoint returned a successful response. It does not prove the platform accepted the schema, synced the catalog, or granted visibility permissions for the service.

## 4. Inspecting the Catalog JSON Structure

The catalog response contains a `services` field holding the list of service offerings. Each service must include the identifiers and descriptions required by the OSB API.

Minimal example:

~~~json
{
  "services": [
    {
      "id": "8f8d9c3a-6f8a-4d9d-a24d-2f30a1f71d10",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "f4c9c64a-1e2d-4f2a-bd45-3e9b2a1c8a10",
          "name": "small",
          "description": "Small PostgreSQL instance",
          "free": false
        }
      ]
    }
  ]
}
~~~

This is an illustrative example, not a complete catalog for all brokers. Optional fields may appear depending on capabilities and the OSB version. Verify the schema supported by your platform.

Key fields:

| Field | Meaning | What to Verify |
|---|---|---|
| services | List of service offerings | Contains the expected services to publish |
| service.id | Stable identifier for the service | Does not change across deployments |
| service.name | Service name in the catalog | Does not collide with another service in the platform scope |
| service.description | Functional description | Meaningful and clear |
| service.bindable | Whether the service supports binding | Matches the implementation |
| service.plans | List of plans | Not null or accidentally filtered out |
| plan.id | Stable identifier for the plan | Does not change when only editing the display name |
| plan.name | Plan name | Unique within the service per policy |
| plan.description | Plan description | Accurately reflects limits and features |
| plan.free | Whether the plan is free if declared | Cost is not mislabeled |

Do not check only the service name. Platforms typically identify services and plans by ID. If an ID changes after a release, the platform may treat it as a new service or plan, affecting previously created instances.

## 5. Checking Service IDs and Plan IDs

IDs must remain stable across restarts and deployments. Do not generate random UUIDs every time the catalog is built at runtime.

Bad configuration example:

~~~java
ServiceDefinition.builder()
        .id(UUID.randomUUID().toString())
        .name("managed-postgresql")
        .description("Managed PostgreSQL")
        .build();
~~~

Every time the broker starts, the service gets a different ID. The platform may see a new offering, lose links to existing data, or reject the catalog due to changed identifiers.

Use fixed configured IDs instead:

~~~java
ServiceDefinition.builder()
        .id("8f8d9c3a-6f8a-4d9d-a24d-2f30a1f71d10")
        .name("managed-postgresql")
        .description("Managed PostgreSQL")
        .bindable(true)
        .plan(postgresSmallPlan())
        .plan(postgresProductionPlan())
        .build();
~~~

This example uses a builder for illustration. Method names and builder APIs must be checked against your version of Spring Cloud Open Service Broker.

When updating the catalog:

- Keep the service ID if it is still the same offering.
- Keep the plan ID if it is still the same business plan.
- Only change name or description when display labels need updating.
- Do not reuse the ID of a retired plan for a different plan.
- Check the impact on existing service instances before retiring a plan.

## 6. Checking Whether Services and Plans Are Registered in the Catalog Builder

In Spring Cloud Open Service Broker, the catalog is typically constructed from service definitions configured as builders or beans according to the library version's API. A service may be missing if its bean is not created, its profile is not active, or a conditional configuration is not satisfied.

Conceptual configuration structure example:

~~~java
@Configuration
public class BrokerCatalogConfiguration {

    @Bean
    public ServiceDefinition postgresService() {
        return ServiceDefinition.builder()
                .id("8f8d9c3a-6f8a-4d9d-a24d-2f30a1f71d10")
                .name("managed-postgresql")
                .description("Managed PostgreSQL database")
                .bindable(true)
                .plan(postgresSmallPlan())
                .plan(postgresProductionPlan())
                .build();
    }

    private Plan postgresSmallPlan() {
        return Plan.builder()
                .id("f4c9c64a-1e2d-4f2a-bd45-3e9b2a1c8a10")
                .name("small")
                .description("Small database")
                .free(false)
                .build();
    }

    private Plan postgresProductionPlan() {
        return Plan.builder()
                .id("c1b2d3e4-5f60-4789-8123-456789abcdef")
                .name("production")
                .description("Production database")
                .free(false)
                .build();
    }
}
~~~

This example demonstrates how configuration is organized; builder signatures are not guaranteed to be identical across all releases. Check the exact dependencies and API of your project version.

Common causes:

- Configuration class is outside component scanning.
- Bean is restricted to a profile such as dev or local.
- A conditional property evaluates to false.
- Bean is excluded by auto-configuration settings.
- Plan was created but not added to `ServiceDefinition`.
- An exception occurred while building the catalog.
- Multiple competing beans or catalog sources exist.

Inspect startup logs and application context tests to verify the catalog builder receives the expected number of services and plans.

## 7. Checking Profiles and Environment Configuration

The catalog may differ across local, staging, and production if profiles or properties are used to toggle offerings.

Example:

~~~yaml
broker:
  catalog:
    services:
      postgresql:
        enabled: true
      redis:
        enabled: false
~~~

This illustrative configuration uses application-specific properties, not standard OSB properties. If a service is hidden in production due to `enabled=false`, the endpoint may still return 200 while the `services` list omits that offering.

Check:

- Which profiles are actually active.
- Whether ConfigMaps/Secrets or environment variables are mounted properly.
- Which property source overrides another.
- Whether boolean values are parsed properly.
- Whether the new deployment is using the intended image/tag.
- Whether all replicas share the same catalog configuration.
- Whether old replicas are still serving a different catalog after rollout.

If the catalog is constructed differently across replicas, the platform may receive inconsistent responses depending on the load balancer. Log a safe catalog version or hash at startup and test the same request against individual replicas.

## 8. Checking Capabilities and Consistency Between Service and Implementation

A service may be rejected by the platform or displayed incorrectly if capabilities in the catalog do not match broker behavior.

Fields and capabilities to review:

- `bindable`: whether the service supports binding.
- `instances_retrievable`: whether the broker supports retrieving instance details per the OSB contract.
- `bindings_retrievable`: whether the broker supports retrieving binding details.
- `plan_updateable`: whether the service supports updating plans.
- `requires`: which platform capabilities or features the service requires.
- `plans`: the list of plans published by the broker.

Do not declare capabilities just to make the marketplace look complete. If a service advertises `bindable` but the bind handler is not implemented, the platform may allow users to create bindings and then fail at runtime.

Some optional fields and capabilities depend on the OSB version. Verify the schema and semantics of the platform version you support. The catalog must accurately reflect the real capabilities of the broker, provider adapter, and target platform.

## 9. Checking Marketplace Display Metadata

Catalog metadata can affect display name, description, icon, documentation, support info, and how the marketplace renders plans. However, metadata does not replace required OSB fields.

Illustrative example:

~~~json
{
  "metadata": {
    "displayName": "Managed PostgreSQL",
    "imageUrl": "https://assets.example.com/postgresql.png",
    "longDescription": "Managed relational database service",
    "providerDisplayName": "Platform Database Team",
    "documentationUrl": "https://docs.example.com/postgresql",
    "supportUrl": "https://support.example.com"
  }
}
~~~

Keys and how platforms consume metadata may vary. The marketplace may ignore unrecognized keys, restrict URLs, or render only a subset of fields.

Verify:

- Metadata is placed at the right level (service vs. plan).
- Keys are supported by the platform and spelled accurately.
- URLs use HTTPS and are reachable from the user's browser.
- Images are not blocked by authentication or content policies.
- Descriptions are non-empty and free of sensitive data.
- Metadata JSON values have the expected data types.
- Whether the platform requires a catalog re-sync after metadata changes.

If a service appears but its icon or description is wrong, it is usually a metadata/rendering issue. If the service does not appear at all, check the service ID, catalog sync, and access policies first.

## 10. Distinguishing a Plan Present in the Catalog from a Plan Permitted for Display

A plan present in the `GET /v2/catalog` response is not automatically visible to every organization or tenant. The platform may apply service access policies after syncing the catalog.

Distinguish between:

1. Catalog publication: the broker publishes services and plans.
2. Broker registration: the platform knows the broker's URL and credentials.
3. Service access: an administrator allows an organization/tenant to use the service or plan.
4. Marketplace visibility: the UI only displays offerings the caller has permission to see.

If the catalog endpoint includes a production plan but users cannot see it in the marketplace, inspect platform access policies. Do not modify the broker catalog to solve an access permission problem.

## 11. Troubleshooting on Cloud Foundry

With Cloud Foundry, the broker must be registered with the platform. After registration, the platform reads the catalog and can apply service access per organization or plan.

Typical verification steps include:

~~~bash
cf service-brokers
cf service-access
cf marketplace
cf marketplace -s managed-postgresql
~~~

Exact syntax may vary by `cf` CLI version and platform distribution. Use the installed CLI's help to verify options.

Common administrative operations:

- Register the broker with the appropriate URL and credentials.
- Update the broker after the URL or credentials change.
- Verify the broker is registered and check sync status.
- Check service access by organization.
- Enable the service or plan for the required scope.
- View the marketplace in the right foundation and organization.

Examples of commonly used commands:

~~~bash
cf create-service-broker my-broker BROKER_USERNAME BROKER_PASSWORD https://broker.example.com
cf update-service-broker my-broker BROKER_USERNAME BROKER_PASSWORD https://broker.example.com
cf enable-service-access managed-postgresql
cf enable-service-access managed-postgresql -o engineering
cf enable-service-access managed-postgresql -p production -o engineering
~~~

These commands may require administrator or service-access management privileges. Do not run commands that modify access in production before confirming the target organization and plan. During diagnosis, prefer read-only commands such as `service-brokers`, `service-access`, and `marketplace`.

If a service exists in the catalog but does not show in the marketplace:

1. Check whether the service broker is registered with the right URL.
2. Check whether the platform called `GET /v2/catalog` successfully.
3. Check the service name and ID in the catalog.
4. Check whether service access is disabled.
5. Check whether the currently logged-in organization has permission.
6. Check whether the specific plan has been enabled.
7. Review platform or service manager logs for sync errors.

## 12. Troubleshooting on Kubernetes

Kubernetes does not provide a single unified OSB marketplace across all clusters by default. Some platforms use the Service Catalog API or an OSB integration controller; others have a custom portal/operator to sync service offerings.

Therefore, identify which component reads the catalog:

- An operator or controller calling the OSB broker.
- A service catalog component syncing service classes/plans.
- A platform portal reading CRDs or internal APIs.
- An integration service translating the OSB catalog into Kubernetes resources.

Diagnostic steps:

1. Identify the controller/adapter responsible for syncing the catalog.
2. Check the broker URL and secret reference used by the controller.
3. Check the controller logs when calling `GET /v2/catalog`.
4. Check the condition/status of the broker registration resource if defined by the integration.
5. Check whether service class/plan objects have been created or updated.
6. Check namespace, cluster scope, and portal visibility policies.
7. Check RBAC so the controller can read the catalog and write synced resources.
8. Check the controller's resync interval and cache.

Read-only status commands you can use:

~~~bash
kubectl get pods -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl logs -n service-catalog deployment/catalog-controller
kubectl get crd
~~~

Namespace, Deployment, and CRD names are only examples. Replace them with the actual resources of your installed integration. Do not assume every Kubernetes cluster has the same deployments or ServiceCatalog APIs.

If the controller cannot reach the broker due to TLS or authentication, editing Kubernetes Service/Plan objects will not fix the root cause. Verify requests to the broker first, then check the catalog translation step.

## 13. Checking API Version and Headers

The platform may send the `X-Broker-API-Version` header to specify the OSB API version it supports. The broker must handle compatibility according to the configured version and library in use.

Potential issues:

- The platform sends a version lower or higher than the range supported by the broker.
- The broker or reverse proxy strips the header.
- A custom filter processes the header incorrectly.
- The catalog includes a field supported only in another version.
- The broker uses a dependency version incompatible with the platform.
- The response has fields or enum serialization violating the schema.

During investigation, capture the actual header values at both the broker and the platform. Do not rely solely on client configuration or deployment documentation.

Do not arbitrarily rewrite the header to a newer version just to let the request pass. Check the compatibility matrix and confirm the broker genuinely supports that version's semantics.

## 14. Checking Authentication, Authorization, and Reverse Proxies

The catalog endpoint is usually called by the platform using registered broker credentials. If credentials are rotated in the broker while the platform still holds old values, requests may return 401.

Check:

- Username/password or token in the broker registration.
- Secret version being used by the platform.
- Spring Security filter chain.
- Configured Basic Auth or authentication mechanism.
- Whether the reverse proxy strips the `Authorization` header.
- TLS termination and forwarded headers.
- Network policies between the platform and the broker.
- Whether any IP allowlist or mTLS policy is blocking the platform.

Some proxies do not forward the `Authorization` header if misconfigured. A proxy might also rewrite the path so `/v2/catalog` becomes a different path.

Do not log raw `Authorization` headers for debugging. You can log authentication outcomes, the verified principal, request ID, and source component without recording credentials.

## 15. Checking Caching and Catalog Synchronization

Platforms often cache the catalog to reduce calls to the broker. Service or plan changes in the broker may not appear immediately in the marketplace.

Determine:

- Does the platform cache the catalog?
- Is the cache refreshed on a schedule or only when an operator triggers a sync?
- Is there an admin endpoint or command to refresh it?
- Does the broker have multiple replicas serving different catalogs?
- Is the load balancer routing to old replicas?
- Does the portal maintain its own cache separate from the service manager?
- Is service access updated after a catalog refresh?

A comparison workflow:

1. Call each broker replica directly if possible.
2. Compare the JSON catalog across replicas.
3. Compare the broker catalog with the version synced by the platform.
4. Compare the platform catalog with marketplace data.
5. Identify the first layer where the service or plan disappears.
6. Refresh caches only after verifying the source catalog is correct.

Do not clear caches arbitrarily if the platform has active operations or service instances depending on current offerings. Use the platform-supported refresh mechanism and assess the impact.

## 16. Checking Catalog Consistency Across Replicas

If the catalog is built from dynamic configuration or a database, replicas may return different contents during a rollout.

Example:

- Replica A runs the new image and includes the production plan.
- Replica B runs the old image and only has the small plan.
- The load balancer distributes requests in round-robin fashion.
- The platform receives different catalogs on successive syncs.

Recommendations:

- Use immutable images/versions and controlled rollouts.
- Ensure every replica uses the same catalog configuration.
- Do not cache divergent catalogs in memory if the config source can differ across replicas.
- Log a safe catalog version or hash at startup.
- Have a readiness check verifying the catalog loaded successfully.
- Drain old replicas after rollout.
- Test catalog consistency before finalizing deployment.

The catalog hash should be computed from canonicalized JSON or normalized configuration without secrets. There is no need to log the entire catalog in production if metadata may be sensitive.

## 17. Checking Serialization and Schema Validation

A catalog object may be built properly in Java yet serialize incorrectly due to Jackson configuration, custom serializers, or dependency mismatches.

Common errors:

- Null fields being omitted or improperly represented in JSON.
- Enums serializing to names not accepted by the platform.
- Booleans or numbers serializing as strings.
- Plans list is empty because the builder did not attach plans.
- Metadata has incorrect data types.
- Duplicate service IDs or plan IDs.
- Invalid JSON caused by a custom response wrapper.
- Response wrapped an extra level deep, e.g., `services` nested under `data` instead of at the root.

Do not test only Java objects in unit tests. Call the actual HTTP endpoint, capture the raw response, and validate the schema.

Conceptual test example:

~~~java
webTestClient.get()
        .uri("/v2/catalog")
        .headers(headers ->
                headers.setBasicAuth("broker-user", "test-password"))
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON)
        .expectBody()
        .jsonPath("$.services").isArray()
        .jsonPath("$.services[0].id").isNotEmpty()
        .jsonPath("$.services[0].plans").isArray();
~~~

This is an illustrative test structure. Configure the API version, security, and route according to your actual broker. If the catalog has multiple services, do not rely on index 0; look up the service by ID or name in the parsed JSON.

## 18. Checking Duplicate IDs and Duplicate Names

The catalog may be rejected by the platform or displayed confusingly if IDs are duplicated. Names must also be managed so users can distinguish offerings.

Check:

- Service ID is unique within the catalog.
- Plan ID is unique within its service per contract.
- Deleted service/plan IDs are not reused for other products.
- Names do not accidentally collide with other services in the marketplace.
- Display names may differ from technical names but must remain consistent.
- IDs are not generated from random UUIDs on each startup.
- Catalog migrations preserve mappings to existing instances.

You can add a uniqueness test:

~~~java
assertThat(serviceDefinitions)
        .extracting(ServiceDefinition::getId)
        .doesNotHaveDuplicates();
~~~

Adjust accessor names to match your actual model. In addition to uniqueness, test ID stability across two catalog initializations with the same configuration.

## 19. Metadata with Unreachable URLs or Images

Some marketplaces display a service even if its icon or documentation fails to load. This is a presentation error, not necessarily a catalog error.

Check:

- Image URL returns HTTP 200.
- HTTPS certificate is valid.
- URL does not require cookies or separate authentication.
- Image `Content-Type` is appropriate.
- File size is reasonable.
- The marketplace browser can reach the domain.
- CSP or proxies do not block the resource.
- Documentation/support URLs do not redirect to internal addresses.

If metadata contains URLs with signed tokens or query credentials, remove them because the catalog may be cached and broadly visible. Only publish public URLs or endpoints designed for access per policy.

## 20. Catalog Changed but Marketplace Still Shows Stale Data

When changing names, descriptions, or plans, the broker may already be returning the new catalog while the marketplace still uses the old version.

Verification workflow:

1. Confirm the commit/deployment containing the new catalog.
2. Call `GET /v2/catalog` directly.
3. Compare service IDs, plan IDs, and metadata with the expected version.
4. Determine whether platform sync is automatic or requires a manual trigger.
5. Check whether the sync job succeeded.
6. Check the service manager's cache.
7. Check the portal/browser's own cache.
8. Verify the user is viewing the right foundation, organization, region, or cluster.

If the platform does not support immediate refresh, you may need to wait for the sync cycle. Do not unregister and re-register the broker as a default refresh method; that operation can affect existing service instances and access configurations.

## 21. Observing the Catalog Endpoint

The broker should have sufficient logs and metrics to determine whether the platform is calling the catalog.

Useful metrics:

- Number of `GET /v2/catalog` requests by status.
- p50/p95/p99 latency.
- Number of authentication failures.
- Number of services and plans in the response.
- Catalog version/hash.
- Number of serialization errors.
- Request count by platform client or broker registration, if permitted.
- Catalog reload count and timestamp of the latest reload.

Logs should include:

- Correlation ID.
- Request path and method.
- API version header.
- Verified principal or client reference.
- HTTP status.
- Catalog version/hash.
- Processing duration.
- Standardized error code.

Do not log passwords, `Authorization` headers, or full responses unnecessarily. The catalog normally does not contain secrets, but it may include internal metadata, so access permissions still need evaluation.

## 22. Distinguishing Catalog Errors from Provisioning Errors

A service may appear in the marketplace yet fail when creating an instance. That is a post-catalog stage error.

| Symptom | Stage to Check |
|---|---|
| Service does not appear | Catalog, registration, sync, access |
| Service appears but plan is missing | Plan list, access policy, plan filtering |
| Both service and plan appear, but provision fails | Provision handler, quota, provider adapter |
| Provision succeeds but bind fails | Bindability, binding handler, provider credentials |
| Binding succeeds but workload cannot connect | Credential mapping, network, Secret/configuration |
| Service disappears after broker update | Catalog ID, rollout, cache, registration |

Do not edit the provision handler when the service has not even appeared yet. Conversely, do not keep tweaking catalog metadata if the service is already visible but provider creation fails.

## 23. Ordered Troubleshooting Workflow

You can follow this sequence to shorten resolution time:

1. Scope the issue: did the service disappear completely or only one plan? Does it affect all organizations or one user?
2. Call the endpoint: hit the broker's exact URL and capture the `GET /v2/catalog` response.
3. Check HTTP: DNS, TLS, status, authentication, content type, and API version.
4. Check JSON: `services` array, service ID/name, `plans` array, and schema.
5. Check broker config: beans, profiles, properties, catalog builder, and replica versions.
6. Check platform registration: URL, credentials, sync status, and API compatibility.
7. Check access policies: whether organization, tenant, service, and plan are enabled.
8. Check caches: catalog cache, portal cache, and resync interval.
9. Check metadata: display name, icon, documentation URL, and platform-supported fields.
10. Check audit/logs: when the platform called the catalog and the first layer that dropped the offering.
11. Apply the minimal fix: update the exact misconfiguration or access policy.
12. Re-verify: call the catalog, refresh sync via the platform mechanism, and check the marketplace in the right scope.

## 24. Common Errors and Resolutions

| Symptom | Common Cause | Resolution |
|---|---|---|
| GET /v2/catalog returns 404 | Wrong base URL or context path | Check broker URL and proxy rewrite |
| GET /v2/catalog returns 401 | Credentials changed or proxy strips Authorization | Sync secrets and check security chain |
| Catalog returns 200 but services is empty | Bean not created or profile excludes service | Check catalog configuration and active profiles |
| Service exists but plans is empty | Plan not added to service definition | Check builder and catalog serialization |
| Plan is in JSON but missing from marketplace | Plan not enabled for organization | Check platform service access |
| Service disappears after deployment | ID changed or replicas have divergent catalogs | Keep IDs stable and synchronize rollout |
| Metadata not displayed | Key unsupported by platform or URL unreachable | Check metadata schema and browser access |
| Platform sync fails | Incompatible API version, JSON schema, or TLS | Check actual requests and platform logs |
| Only one organization cannot see the service | Access policy or scope | Check organization permissions |
| Portal shows stale data | Cache not refreshed | Use supported resync mechanism |
| Some calls show the plan, others do not | Replicas configured inconsistently | Compare catalog across each replica |
| Service displays but provision fails | Error is in lifecycle handler/provider | Switch to provisioning diagnostics |

## 25. Pre-Release Catalog Verification Checklist

**Broker endpoint and registration**

- [ ] Platform calls the exact `GET /v2/catalog` URL.
- [ ] DNS, TLS, and network path work.
- [ ] Broker credentials are synchronized with the platform.
- [ ] `X-Broker-API-Version` is handled properly.
- [ ] Response returns 200 and `application/json`.
- [ ] No serialization errors or custom response wrapper issues.

**Catalog payload**

- [ ] `services` array contains expected offerings.
- [ ] Service IDs are stable and unique.
- [ ] Service names and descriptions are valid.
- [ ] `plans` array contains expected plans.
- [ ] Plan IDs are stable and unique within each service.
- [ ] Capabilities match implemented handlers.
- [ ] Metadata uses platform-supported keys and data types.
- [ ] No secrets or sensitive URLs in metadata.

**Platform and marketplace**

- [ ] Broker is registered on the right platform.
- [ ] Catalog sync completed.
- [ ] Service access is enabled for the right organizations/tenants.
- [ ] Plan access is granted per policy.
- [ ] Users are viewing the right organization, region, or cluster.
- [ ] Caches have been refreshed using the supported mechanism.
- [ ] Portal/browser can load metadata URLs if needed.

**Operations**

- [ ] Replicas return consistent catalogs.
- [ ] Metrics exist for catalog requests, latency, and status.
- [ ] Logs include correlation ID and catalog version/hash.
- [ ] Tests validate JSON schema and uniqueness of service/plan IDs.
- [ ] Integration tests call the endpoint with the real security configuration.
- [ ] Rollback procedure exists if a catalog release drops offerings.

The catalog is the starting point for the platform to discover the services offered by a broker. When a service or plan does not appear, trace the data from the `GET /v2/catalog` endpoint through registration, schema validation, access policy, caching, and the marketplace layer. Keeping IDs stable, maintaining consistent catalog configuration across replicas, advertising accurate capabilities, and testing the actual HTTP response will prevent offerings from disappearing after deployments or showing up for only a subset of users.
