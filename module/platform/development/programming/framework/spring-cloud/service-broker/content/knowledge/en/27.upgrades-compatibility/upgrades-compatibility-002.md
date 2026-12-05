# Building a Feature Compatibility Matrix Across Broker, Spec, and Platform

A service broker may run reliably in a development environment yet still fail when upgrading Spring, changing the Open Service Broker API (OSB API), or connecting to a different platform version. The root cause usually does not lie in a single component, but in the relationship across multiple versions: the broker implementation, the Spring Cloud Open Service Broker library, the Java runtime, the OSB API contract, Cloud Foundry or a Kubernetes adapter, the provider API, and the deployment configuration.

A compatibility matrix tells the development team which combinations have been tested, which features are supported, what limitations exist, and what evidence backs up those conclusions. Rather than simply stating "the broker supports Cloud Foundry" or "compatible with OSB 2.x," the matrix should specify the exact broker release, OSB API range, platform version, capabilities, and corresponding test results.

In the `SPRING_CLOUD_SERVICE_BROKER` module, the broker provides catalog, service plans, provision, update, deprovision, binding, and asynchronous operations according to the OSB API. The broker can be called from Cloud Foundry or through a compatible controller/adapter on Kubernetes. This lesson explains how to build a layered matrix, define support levels, test version combinations, manage changes, and publish compatibility boundaries.

## Learning Objectives

After this lesson, you will be able to:

- Explain why compatibility is a relationship across multiple versions rather than a single label.
- Distinguish broker, OSB API, Spring framework, Java runtime, and platform API versions.
- Build a compatibility matrix by release and by feature.
- Distinguish Supported, Partial, Unsupported, Unverified, and Deprecated using clear criteria.
- Evaluate differences between Cloud Foundry integration and Kubernetes OSB adapters.
- Design contract, integration, and end-to-end tests for each critical combination.
- Plan upgrades for the broker, dependencies, platform, and database schema.
- Document evidence, limitations, deprecations, and support policies.

## 1. Compatibility Is a Multi-Component Relationship

A service broker deployment combination can be described across these dimensions:

| Component | Example information to record | Why does it affect compatibility? |
|---|---|---|
| Broker release | Application version, build ID, Git commit | Identifies the actual code and behavior running. |
| OSB API contract | Supported version headers and spec revisions | Defines requests, responses, statuses, capabilities, and semantics. |
| Spring Cloud Open Service Broker | Artifact version/BOM | Defines service interfaces, models, builders, and framework integration. |
| Spring Boot / Spring Framework | Release train and dependency versions | Affects auto-configuration, web stack, validation, and security. |
| Java runtime | JDK vendor and major version | Affects bytecode, TLS, runtime APIs, and libraries. |
| Platform | Cloud Foundry foundation/release or Kubernetes adapter/controller | Determines how the broker is called, polling, binding, and credential delivery. |
| Provider adapter | API version, region, or operator version | Determines resource creation, updates, binding, and teardown capabilities. |
| Database/schema | Schema version and migration level | Affects the operation store, binding records, and rollback capability. |
| Deployment environment | TLS, proxy, ingress, DNS, secrets, network policies | Can alter behavior even when code does not change. |

A broker release may be compatible with one OSB API version but incompatible with a different Spring Boot/JDK combination. Similarly, the same broker may work with Cloud Foundry while remaining unverified with a Kubernetes adapter because the adapter passes context or handles bindings differently.

### 1.1. Do Not Merge Different Version Types into One Number

The following versions serve independent purposes:

- **Broker version:** product version released by the development team.
- **OSB API version:** contract version sent by the platform via the `X-Broker-API-Version` header.
- **Spring Cloud Open Service Broker version:** library version providing models and service interfaces.
- **Spring Boot/Spring Framework version:** application foundation on which the broker is built.
- **Platform version:** Cloud Foundry foundation version or controller/adapter version connecting to the broker.
- **Provider API version:** API version of the database/cloud/Kubernetes operator used by the adapter.

Do not infer the OSB API version from the broker version. For example, broker release 2.4 does not mean it automatically implements OSB API 2.4. The two numbers may follow different versioning schemes.

### 1.2. Compatibility Requires Scope

A compatibility statement must clearly specify:

1. Specific components and versions.
2. Verified features or endpoints.
3. Required configuration conditions.
4. Known limitations.
5. Environment and test evidence.
6. Verification date and responsible person/team.

For example, "Broker 1.8 supports Cloud Foundry" is too broad. A more useful statement is "Broker 1.8 passed E2E against a foundation on release line X, OSB API version header Y, async provision, and credential binding; route services and context updates have not been verified."

## 2. Distinguishing Protocol, Behavioral, and Operational Compatibility

A combination may pass schema checks yet still behave incorrectly or fail to operate in a real environment.

| Compatibility layer | What needs verification | Failure example |
|---|---|---|
| Protocol compatibility | URLs, HTTP methods, headers, request/response schemas, status codes | Broker returns the wrong body for `last_operation`. |
| Semantic compatibility | Meaning of idempotency, async, binding, update, deprovision | Platform retries provision, but the broker creates two resources. |
| Capability compatibility | Catalog advertises capabilities matching actual endpoints | Catalog enables `bindings_retrievable`, but fetching a binding fails. |
| Runtime compatibility | JDK, Spring Boot, Spring Cloud, TLS, serialization | Broker fails to start after dependency upgrade or hits a handshake error. |
| Platform compatibility | Platform calls APIs, passes context, and delivers credentials properly | App does not receive binding after restage. |
| Provider compatibility | Provider API/operator executes the lifecycle properly | Broker reports provision succeeded, but the provider is not ready yet. |
| Operational compatibility | Upgrade, rollback, migration, monitoring, and recovery | Upgrading the broker leaves old workers unable to read operation records. |
| Security compatibility | Authentication, authorization, TLS, secret handling | Platform changes authentication mechanism, causing requests to be rejected. |

A "compatible" conclusion should only be made once the layers required for the support scope have been tested. A passing contract test does not replace E2E tests for credential delivery or provider state.

## 3. Defining the Baseline Version Matrix

Before building the feature matrix, the team needs a baseline version table. This table records which dependency and platform combinations are approved for testing.

### 3.1. Component Matrix

| Dimension | Values to manage | Verification source |
|---|---|---|
| Broker | Release tag, build number, commit | Artifact metadata and release record. |
| OSB API | Version headers accepted by the broker | Contract tests and sanitized request logs. |
| Spring Cloud Open Service Broker | Artifact version and BOM | Build dependency lock/report. |
| Spring Boot | Exact version | Dependency management and startup tests. |
| Spring Framework | Resolved version | Dependency tree. |
| Java | JDK vendor, major/minor/build where needed | Runtime image and CI toolchain. |
| Cloud Foundry | Foundation release/API behavior | Environment metadata and E2E tests. |
| Kubernetes integration | Adapter/controller version, Kubernetes version | Deployment manifests and integration tests. |
| Provider | Provider API/engine/operator version | Sandbox metadata and provider tests. |
| Database | Engine version and schema migration | Migration history and compatibility tests. |

Do not fill in a version merely because it looks common. Take values from actual artifacts, platform environments, and test results. Without evidence, mark it `Unverified`.

### 3.2. Illustrative Version Table Example

The table below only illustrates formatting; labels `Broker-A`, `Framework-B`, `CF-line-C`, and `Adapter-D` are not certifications for any specific product release. When used in a project, replace them with real versions and links to corresponding evidence.

| Profile | Broker | OSB API header | Spring stack | Java | Platform | Result |
|---|---|---|---|---|---|---|
| Profile A | Broker-A | Declared version range | Framework-B + Boot-C | JDK-LTS-1 | CF-line-C | Pending E2E certification |
| Profile B | Broker-A | Declared version range | Framework-B + Boot-C | JDK-LTS-1 | OSB Adapter-D on Kubernetes-E | Unverified |
| Profile C | Broker-next | New version range | Framework-next + Boot-next | JDK-LTS-2 | CF-line-C | Upgrade testing in progress |
| Profile D | Broker-next | New version range | Framework-next + Boot-next | JDK-LTS-2 | OSB Adapter-D on Kubernetes-E | Unverified |

Do not conclude that Profile B or D is compatible just because the same broker artifact ran on Cloud Foundry. Platform adapters and Kubernetes integrations must be verified separately.

## 4. OSB API Feature Compatibility Matrix

The feature matrix shows which endpoints/capabilities each broker release and platform combination supports. This is the most critical part when platforms rely on the catalog to decide which operations can be invoked.

### 4.1. Core Lifecycle Features

| Feature | Contract/endpoint to check | Required broker implementation | E2E evidence |
|---|---|---|---|
| Catalog | `GET /v2/catalog` | Stable service/plan IDs, accurate metadata and capabilities | Platform reads and displays offerings/plans properly. |
| Provision | `PUT /v2/service_instances/{instance_id}` | Validation, idempotency, provider create, state persistence | Instance exists on platform, broker, and provider. |
| Async provision | `accepts_incomplete=true`, `202`, `last_operation` | Operation store, worker, retry/reconciliation | Platform polls to the correct terminal state. |
| Fetch instance | `GET /v2/service_instances/{instance_id}` when capability enabled | Retrieve instance data per contract | Response matches the right instance and tenant. |
| Update | `PATCH /v2/service_instances/{instance_id}` | Validate plan/parameters, revision, provider update | Provider config and operation state match. |
| Deprovision | `DELETE /v2/service_instances/{instance_id}` | Provider delete, idempotency, cleanup | Actual resources are reclaimed. |
| Bind | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Create dedicated credentials/permissions for consumer | App receives credentials and connects successfully. |
| Fetch binding | `GET .../service_bindings/{binding_id}` when capability enabled | Retrieve binding accurately and securely | Platform retrieves the correct binding response. |
| Unbind | `DELETE .../service_bindings/{binding_id}` | Revoke credentials/permissions for the binding | Consumer can no longer access using old secrets. |
| Async update/deprovision | `accepts_incomplete=true`, `last_operation` | Operation lifecycle and status mapping | Polling reflects progress and outcome accurately. |

### 4.2. Catalog Capabilities

The catalog is not just a list of services. Capabilities/fields advertised to the platform must match the implementation:

| Field/capability | Meaning to verify |
|---|---|
| `bindable` | Whether the offering supports creating bindings. |
| `requires` | Binding capabilities required from the platform, such as route forwarding or syslog drain if applicable. |
| `instances_retrievable` | Broker supports fetching service instances. |
| `bindings_retrievable` | Broker supports fetching service bindings. |
| `plan_updateable` | Plan can be changed via update per contract. |
| `allow_context_updates` | Broker allows handling context changes per OSB semantics. |
| `maintenance_info` | Broker advertises maintenance metadata when needed. |
| `dashboard_client` | Appropriate dashboard URL/metadata when the offering supports it. |

Do not enable a capability just because the framework provides the corresponding model field. There must be handlers, persistence, security, and E2E tests confirming it. If the platform sees a capability whose actual endpoint is not implemented, users can trigger workflows that can never complete.

### 4.3. Distinguishing Unsupported vs. Unverified Capabilities

`Unsupported` means the release does not provide the feature by design or published contract. `Unverified` means there is insufficient evidence to conclude. Do not mark something `Unsupported` merely because the team has not run tests yet; likewise, do not mark it `Supported` merely because a handler exists in code.

## 5. Compatibility Matrix Between the Broker and Cloud Foundry

Cloud Foundry Cloud Controller is an OSB API consumer. The platform registers the broker, reads the catalog, calls lifecycle endpoints, and delivers binding credentials to applications.

Items to verify for each foundation release:

| Area | Check |
|---|---|
| Broker registration | URL, TLS trust, authentication credentials, and network reachability. |
| Catalog | Service/plan IDs, bindable, requires, and capabilities. |
| API version | `X-Broker-API-Version` header sent by the foundation and range accepted by the broker. |
| Provision | Sync/async behavior, `accepts_incomplete`, responses, and operation polling. |
| Update | Plan/parameter updates, capabilities, and unsupported errors. |
| Binding | `bind_resource`, app context, credentials response, and binding ID. |
| Environment delivery | `VCAP_SERVICES`, restage/restart, and credentials schema. |
| Unbind/deprovision | Cleanup order, retries, async, and provider resource deletion. |
| Authentication | Basic/mTLS or platform-configured mechanism; credential rotation. |
| Operations | Timeouts, polling intervals, Retry-After, logs, and auditing. |

### 5.1. Testing Cloud Foundry with the CLI

In a test environment, the workflow may include:

    cf create-service-broker broker-e2e USER PASSWORD https://broker.example.test
    cf service-brokers
    cf marketplace
    cf create-service postgresql standard orders-db-e2e
    cf bind-service orders-api-e2e orders-db-e2e
    cf restage orders-api-e2e
    cf env orders-api-e2e

These commands are examples and require substituting credentials/offerings for your environment. `cf env` can display secrets, so never store raw output in CI artifacts or tickets. Tests must verify that the application can connect to the backing service, not just that the environment variable exists.

### 5.2. Differences to Record

Two foundations may differ in timeout configuration, TLS, broker registration, permissions to enable service access, or how operators perform restages. Do not lump all differences under a single "Cloud Foundry supported" label. Record the foundation release and the result of each specific scenario.

## 6. Compatibility Matrix Between the Broker and Kubernetes OSB Adapters

The Kubernetes API itself is not automatically an OSB API consumer. To use a broker over the OSB API, a controller, service catalog component, or adapter is required to call the broker and map the OSB lifecycle to Kubernetes resources/workloads.

Therefore, the Kubernetes matrix must record the exact adapter/controller tested, not just the Kubernetes version.

| Area | Check |
|---|---|
| OSB client | Does the adapter call catalog/provision/update/bind/unbind/deprovision endpoints properly? |
| Version header | Does the adapter send an appropriate `X-Broker-API-Version`? |
| Context mapping | How are tenant, cluster, namespace, and consumer identity mapped/validated? |
| Async | How does the adapter track `last_operation`, retries, and timeouts? |
| Resource model | Which CRDs, Secrets, or objects represent service instances/bindings? |
| RBAC | Do the broker/adapter have permissions on the right namespaces and resources? |
| Credentials | How are binding credentials placed into Secrets/volumes/env and updated? |
| Unbind | Are Secrets and provider permissions revoked properly? |
| Deprovision | Does the operator/controller delete the right resources without deleting another namespace/tenant? |
| Recovery | How are controller restarts, queue redeliveries, and resource drift reconciled? |

### 6.1. Do Not Infer Kubernetes Compatibility from Cloud Foundry Compatibility

Cloud Foundry typically provides `VCAP_SERVICES` to applications. A Kubernetes adapter may create Secrets, custom resources, or update workloads through a different mechanism. Broker responses may look identical at the OSB layer, yet credential delivery and consumer context differ.

A broker may pass OSB contract tests on both platforms while only having E2E binding delivery verified on Cloud Foundry. In that case, the matrix must mark Kubernetes binding delivery as `Unverified` or `Partial`, depending on what was verified.

### 6.2. Kubernetes Version and Adapter Version Are Two Separate Dimensions

Record separately:

- Kubernetes server version.
- Adapter/controller release.
- CRD schema version.
- Operator/provider version.
- CNI/network policy behavior if relevant.
- RBAC policy bundle and namespace model.

An adapter version may run across two Kubernetes releases, yet a CRD upgrade or API deprecation can change the outcome. Both API resources and controller behavior must be tested.

## 7. Spring and Java Compatibility Matrix

Spring Cloud Open Service Broker is a library inside a Spring application. Upgrading the library can change models, builders, service interfaces, auto-configuration, or dependency constraints. A dedicated build/runtime matrix is therefore required.

| Component | Information to record |
|---|---|
| Java | Tested JDK major version and vendor/build. |
| Spring Boot | Exact version and release line. |
| Spring Framework | Version resolved by dependency management. |
| Spring Cloud Open Service Broker | Artifact version and APIs used in code. |
| Reactor/Web stack | Version and execution model if the broker uses reactive services. |
| Spring Security | Version, filter chain, and auth configuration. |
| Jackson/serialization | Version, naming strategy, date/time, and JSON compatibility. |
| Database driver | Version and TLS/auth compatibility. |
| Build tool | Maven/Gradle wrapper and plugin versions. |

### 7.1. Managing Dependencies with BOMs

Prefer the compatible dependency management/BOM chosen by the project rather than upgrading an individual foundational dependency manually. When changing Spring Boot or Spring Cloud Open Service Broker, inspect the dependency tree to catch overridden versions or incompatible transitive libraries.

Do not assume two artifacts with the same major version are guaranteed to be compatible. Use release notes, dependency metadata, and actual builds/tests of the exact combination.

### 7.2. Checking Framework APIs After an Upgrade

After upgrading the library, check:

- Service interfaces and method signatures for provision/update/deprovision/bind/unbind.
- Request/response models and builders.
- Last operation response/state mapping.
- Reactive return types and subscription/error propagation.
- Auto-configuration and endpoint mappings.
- Validation, exception mapping, and serialization.
- Spring Security filter chains, CSRF policy, and authentication.
- Actuator/metrics/tracing endpoints and tag conventions.

A source-compatible change can still alter runtime behavior, default configuration, or serialization. Successful compilation is therefore only the first step.

## 8. Defining Statuses in the Matrix

A clear taxonomy prevents confusion between "tried running it," "supported," and "unknown."

| Status | Definition | Criteria for use |
|---|---|---|
| `Supported` | The combination and feature fall within the published support scope. | Appropriate contract + integration/E2E tests PASS; limitations are documented. |
| `Partial` | Only part of the feature or certain conditions are supported. | Supported parts and limited parts are explicitly listed. |
| `Unsupported` | The combination/feature is not supported by the release by design or policy. | Clear engineering/product decision documented. |
| `Unverified` | Insufficient evidence to draw a conclusion. | Tests not yet run or environment/evidence is incomplete. |
| `Deprecated` | May still work, but end of support has been announced. | Announcement date, deadline, and upgrade path exist. |
| `Blocked` | Cannot verify due to external dependency/environment/bug out of scope. | Blocker, owner, and unblocking condition recorded. |

Do not mark `Supported` just because the feature exists in code. Test evidence is required on the exact platform/version combination. Nor should `Partial` be used vaguely; state the exact limit, such as "sync provision and deprovision supported; async polling unverified."

## 9. Structure of an Actionable Compatibility Matrix

The matrix must provide enough detail for developers, operators, and support teams to make decisions. Suggested structure:

| Field | Description |
|---|---|
| `matrix_id` | Version ID of the matrix. |
| `broker_release` | Broker release under evaluation. |
| `osb_api_range` | Verified version headers/contract range. |
| `framework_stack` | Spring Cloud Open Service Broker, Boot, Framework, and Java. |
| `platform` | Cloud Foundry or Kubernetes adapter/controller name. |
| `platform_version` | Exact release/foundation/server/adapter version. |
| `provider_profile` | Provider API/engine/operator and environment. |
| `feature` | Catalog, provision, async, update, bind, fetch, unbind, deprovision... |
| `status` | Supported/Partial/Unsupported/Unverified/Deprecated/Blocked. |
| `constraints` | Configuration or limitations to be aware of. |
| `evidence` | Link to test report, CI run, sanitized trace, or release note. |
| `verified_at` | Verification date. |
| `owner` | Responsible team. |

### 9.1. Example Feature Matrix

Versions in the following table are placeholders to illustrate structure; they are not compatibility claims for any real release.

| Broker profile | Platform profile | Feature | Status | Constraint/evidence |
|---|---|---|---|---|
| Broker-A | CF-line-C | Catalog | Supported | Contract test and marketplace discovery PASS. |
| Broker-A | CF-line-C | Sync provision | Supported | Provider sandbox and platform state reconciled. |
| Broker-A | CF-line-C | Async provision | Supported | `202`, operation polling, and terminal state PASS. |
| Broker-A | CF-line-C | Binding + VCAP delivery | Supported | App restage and database connection PASS. |
| Broker-A | CF-line-C | Route forwarding | Unverified | No platform route service E2E yet. |
| Broker-A | Kubernetes adapter-D | Provision CR | Partial | CR created; provider readiness reconciliation lacks tests. |
| Broker-A | Kubernetes adapter-D | Binding Secret delivery | Unverified | Consumer rollout after Secret update not tested yet. |
| Broker-A | Kubernetes adapter-D | Deprovision | Partial | CR resource deleted; provider cleanup needs verification. |

This matrix does not replace release notes. It indicates how thoroughly a feature has been verified in a specific combination.

### 9.2. Storing Re-Verifiable Evidence

Evidence should include:

- CI run/build URL or test report ID.
- Platform and broker versions.
- Test case ID.
- Assertion results across platform, broker, and provider.
- Sanitized logs/traces with correlation IDs.
- Related known issues.
- Verifier and timestamp.

Never include passwords, bearer tokens, Secret YAML data, or response credentials in evidence. Test report links must have appropriate access permissions and long enough retention for the support lifecycle.

## 10. Selecting Test Combinations: Full Matrix, Pairwise, and Critical Paths

With 4 broker releases, 3 OSB API versions, 3 Spring stacks, 2 JDK lines, 4 platform versions, and 3 provider profiles, the full Cartesian product has:

    4 × 3 × 3 × 2 × 4 × 3 = 864 combinations

Running every combination can be too time-consuming and costly. A tiered strategy can be used:

1. **Full tests for officially supported release combinations:** every critical lifecycle feature on primary platforms/providers.
2. **Pairwise or combinatorial tests:** cover interactions across version dimensions without running the entire Cartesian product.
3. **Critical path tests:** focus on async provision, binding, update, unbind, deprovision, security, and recovery.
4. **Compatibility smoke tests:** startup, health, catalog, authentication, and a minimal lifecycle on secondary combinations.
5. **Negative tests:** unsupported version headers, invalid capabilities, invalid requests, missing permissions, and provider errors.

Pairwise testing does not replace E2E for high-risk workflows. Certain bugs only appear when multiple factors combine, such as async operation + platform polling + provider timeout + broker restart.

### 10.1. Minimum Test Matrix per Release

| Test group | Suggested frequency | Goal |
|---|---|---|
| Compile/startup | Every build | Catch dependency/runtime incompatibilities. |
| Contract suite | Every pull request/release candidate | Verify OSB requests/responses and version headers. |
| Database migration tests | Every schema change | Verify data upgrade and rollback policy. |
| Provider integration | Every adapter change | Verify provider API/semantics. |
| Platform E2E | Release candidate and before production rollout | Verify lifecycle against a real consumer. |
| Security suite | Every release/security change | Authn/authz, tenant isolation, TLS, secret handling. |
| Upgrade/rollback rehearsal | Before major releases | Verify rolling upgrade, recovery, and data compatibility. |

## 11. Testing OSB API Version Negotiation

The platform sends the contract version via the `X-Broker-API-Version` header. The broker must define the supported version range and behavior when receiving an incompatible version.

Required tests:

- Supported version header: request is handled according to published semantics.
- Version header below minimum: broker rejects or handles per documented compatibility policy.
- Version header above maximum: broker does not assume it understands new semantics.
- Missing or malformed header: behavior aligns with contract and security policy.
- Version changes between requests in the same workflow: broker handles consistently per policy.

Never silently ignore the header and process every request using the latest model. A platform may send different fields or semantics depending on the API version. If the broker supports multiple versions, test each range and document limitations.

### 11.1. Request/Response Backward Compatibility

When upgrading the broker:

- Adding an optional response field is usually less breaking than changing a type or removing a field, but must still follow the contract.
- Do not change the meaning of a published field without a migration/version plan.
- Do not require the platform to send a new field if older versions do not require it.
- Do not return internal states outside the allowed OSB state set.
- Keep service/plan IDs stable across releases if platforms have stored them.
- Do not alter idempotency or async semantics without evaluating existing workflows.

## 12. Testing Catalog and Capability Compatibility

The catalog is metadata used by the platform to decide operations. Catalog changes can impact existing service instances.

Before each release, compare the new catalog against the previous release's catalog:

- Have any service IDs/plan IDs been changed or improperly reused?
- Have service names and plan names changed in a way that affects CLIs/operators?
- Has an offering/plan been removed while old instances still exist?
- Have `bindable`, `requires`, and capabilities changed?
- Have parameter schemas or defaults changed?
- Has plan updateability been added or revoked?
- Have dashboard/metadata URLs or contracts changed?

### 12.1. Do Not Remove Plans That Still Have Instances

A platform may still store service instances provisioned from an old plan. If the broker removes a plan from the catalog, there must be a policy for existing instances: continue supporting update/deprovision, keep legacy plans, or announce an end-of-life deadline. Never leave old instances unable to deprovision just because the plan was hidden from the catalog.

### 12.2. Capability Changes Require Testing Platform Behavior

When enabling `bindings_retrievable`, the platform may start calling fetch binding. When changing `bindable`, the platform may change whether binding is allowed. When enabling async, the platform must handle `202` and polling. Every new capability must be tested against an actual platform version, not just catalog serialization unit tests.

## 13. Data Compatibility and Database Migrations

Brokers commonly store service instances, bindings, operations, provider resource IDs, and idempotency keys. Upgrading the application version without checking the schema can cause old and new workers to read the same data differently.

### 13.1. Expand-and-Contract Migration

Impactful schema changes can be split into:

1. **Expand:** add new columns/tables/indexes in a way that old code still works.
2. **Deploy compatible code:** new code reads both old and new data and writes according to the transition policy.
3. **Backfill:** migrate old data to the new structure, with verification and resumability.
4. **Switch reads/writes:** switch fully to the new schema after verification.
5. **Contract:** remove old fields only in a later release once no code/worker needs them.

Do not run destructive migrations during a rolling deployment while old instances/workers are still running.

### 13.2. Worker and Message Compatibility

If the broker uses a queue/outbox:

- New events need a schema version.
- New consumers should handle old events during the rollout window.
- Producers must not send new required fields before consumers support them.
- Events already sitting in the queue must remain readable after deploy.
- Dead-letter replay must use an appropriate schema migration/compatibility handler.
- Old operation states must map to new states without losing terminal meaning.

A release may be HTTP API-compatible yet incompatible in event schemas or the operation database. Record these layers separately in the matrix.

## 14. Per-Component Upgrade Planning

You do not need to upgrade the broker, Spring, Java, platform, and provider all at once. Changing one dimension per phase helps isolate failures.

An upgrade process may include:

1. Select the target release and define the reason for upgrading.
2. Read release notes/security advisories for the framework, broker, and platform.
3. Update the target matrix and mark combinations requiring tests.
4. Upgrade dependencies/build on a separate branch.
5. Run compile, unit, contract, and integration tests.
6. Run a migration rehearsal on a copy of production-like data.
7. Deploy to a platform sandbox and run E2E.
8. Check active async operations before production rollout.
9. Perform canary/rolling deployment and monitor error rates, latency, and queue lag.
10. Complete rollout once health and lifecycle assertions meet thresholds.
11. Update the compatibility matrix, release notes, and support policy.

### 14.1. Upgrade the Platform First or the Broker First?

Order depends on backward compatibility:

- If the new platform still sends the old OSB contract already supported by the broker, you can upgrade the platform first after testing.
- If the new broker requires a new capability/API version, verify platform support before rolling out the broker.
- If the new broker changes catalog or binding behavior, test in a sandbox with test instances and consumer apps.
- If the platform retires an API/behavior, upgrade the broker first or coordinate rollouts under a maintenance plan.

Do not upgrade production merely because both releases carry a "stable" label. The matrix must prove the exact combination.

### 14.2. Upgrading Provider Adapters

Provider API/engine versions can change permissions, async behavior, error mapping, quotas, or deletion semantics. Test the adapter independently first, then run lifecycle E2E to verify the broker still maps results accurately to OSB.

## 15. Deprecation and Support Policy

The compatibility matrix must be paired with a support policy. A combination may once have been supported but will reach end of support when the platform or dependency reaches end of life.

A policy should state:

- Supported broker releases.
- Supported OSB API range.
- Supported Spring/Java runtimes.
- Certified platform/adapter releases.
- Certified provider profiles.
- Deprecation start date.
- End-of-support date or upgrade deadline.
- Migration path and limitations when running older versions.

### 15.1. Deprecation Process

1. Identify the combination/feature being retired and the reason.
2. Check actual usage to find tenants/platforms still using it.
3. Publish the deadline and replacement release.
4. Provide a migration guide and test checklist.
5. Retain deprovision/cleanup capability for existing resources per policy.
6. Track migration progress.
7. Remove support only after the deadline and once a plan exists for remaining instances.

Do not remove a service plan from the catalog without a plan for instances still running on that plan.

## 16. Managing the Matrix in CI/CD and Release Processes

The matrix should be a versioned artifact updated alongside each release. It can be stored as Markdown, YAML, or data in a release management system; what matters is a consistent schema and traceable evidence.

Illustrative YAML record:

    brokerRelease: 1.8.0
    osbApi:
      minimum: 2.x-supported-min
      maximum: 2.x-supported-max
    framework:
      springCloudOpenServiceBroker: framework-version-under-test
      springBoot: boot-version-under-test
      java: jdk-major-under-test
    platform:
      type: cloud-foundry
      version: foundation-release-under-test
    features:
      provision:
        status: Supported
        evidence: ci-run-1234
      asyncProvision:
        status: Supported
        evidence: ci-run-1235
      routeForwarding:
        status: Unverified
        evidence: null

The version values here are placeholders, not recommended release values. In real data, use exact version strings and accessible evidence URLs/IDs.

### 16.1. Release Gates

A release candidate should only be published for profiles meeting these criteria:

- Build/startup tests PASS on the target Java/Spring stack.
- Contract tests PASS for the published OSB API range.
- Migration tests PASS on representative data.
- Lifecycle E2E PASS for required platform/provider profiles.
- Security tests PASS.
- Known issues and unsupported features are documented.
- Upgrade/rollback rehearsal succeeds satisfactorily.
- Compatibility matrix and release notes are updated.

If a test is skipped because an environment is unavailable, the status should be `Unverified` or `Blocked`, never automatically turned into `Supported`.

## 17. Example Evaluation of a Release Change

Suppose the broker needs to upgrade Spring Cloud Open Service Broker and Spring Boot while adding fetch binding. An evaluation flow:

1. Record current and target releases in the matrix.
2. Check dependency constraints across Java, Boot, Framework, and the broker library.
3. Build and test models/service interfaces.
4. Run contract tests with both old and new OSB API version headers in the supported range.
5. Run platform E2E on Cloud Foundry to verify binding/fetch behavior.
6. Run adapter E2E on Kubernetes to verify Secret/resource mapping separately.
7. Verify operation/instance schemas have not changed unintentionally.
8. Test worker restarts and event replay if event schemas changed.
9. Verify `VCAP_SERVICES`/Secret delivery and consumer applications.
10. Update the matrix: fetch binding only becomes `Supported` on profiles with evidence.

If Cloud Foundry tests PASS while the Kubernetes adapter has not run yet, do not assign a blanket `Supported` status across all platforms. Split them into two platform profile rows.

## 18. Common Mistakes When Building Compatibility Matrices

- **Writing only "OSB 2.x":** fails to specify the tested version header range or semantics.
- **Equating broker version with OSB API version:** the two versions have independent lifecycles.
- **Checking only compilation:** misses behavior, serialization, async, and platform semantics.
- **Testing only one platform:** extrapolating a Cloud Foundry PASS to a Kubernetes PASS.
- **Marking Supported without evidence:** turns assumptions into support commitments.
- **Skipping capability checks:** catalog advertises a feature whose endpoint is not implemented.
- **Ignoring old plans/instances:** upgrade leaves the platform unable to update or deprovision existing resources.
- **Upgrading dependencies and schema together without rehearsal:** hard to roll back once data has mutated.
- **Skipping worker/queue compatibility checks:** old events cannot be read by new consumers.
- **Omitting platform/provider versions:** bugs cannot be reproduced.
- **No verification date/owner:** the matrix quickly goes stale.
- **Not publishing deprecations:** operators keep running end-of-life combinations.

## 19. Compatibility Matrix Checklist

- [ ] List broker release and build ID.
- [ ] Record the supported OSB API version header range.
- [ ] Record exact Spring Cloud Open Service Broker, Boot, Framework, and Java versions.
- [ ] Record the Cloud Foundry foundation or Kubernetes adapter/controller version.
- [ ] Record the provider API/engine/operator and database schema versions.
- [ ] Create a feature matrix covering catalog, provision, async, update, bind, fetch, unbind, and deprovision.
- [ ] Record catalog capabilities and verify corresponding behavior.
- [ ] Consistently use the Supported/Partial/Unsupported/Unverified/Deprecated/Blocked taxonomy.
- [ ] Attach traceable test evidence for every Supported conclusion.
- [ ] Test contract and version negotiation.
- [ ] Test platform-specific binding delivery.
- [ ] Test migrations, rolling upgrades, worker restarts, and rollbacks.
- [ ] Record known limitations, owner, and verification date.
- [ ] Maintain a support/deprecation policy and migration path.
- [ ] Update the matrix as an artifact of every release.

## 20. Practice Exercises

### Exercise 1: Identify Version Dimensions

A broker uses Spring Cloud Open Service Broker, Spring Boot, Java, Cloud Foundry, and a PostgreSQL provider. List all versions that must be recorded to reproduce an E2E test.

### Exercise 2: Classify Support Statuses

Provision and bind PASSED on Cloud Foundry; provision PASSED on the Kubernetes adapter, but binding Secret delivery has not been run. Assign separate statuses per feature/platform and explain why you cannot conclude everything is Supported.

### Exercise 3: Evaluate a Capability

A new release enables `bindings_retrievable` in the catalog. Design the tests needed across the broker, platform, and provider before publishing the capability.

### Exercise 4: Plan an Upgrade

The broker needs to upgrade Spring Boot and its Java major version while still serving active operations. Propose an upgrade order, migration approach, and rolling deployment checks.

### Exercise 5: Design a CI Matrix

There are three broker releases, two OSB API versions, two platform profiles, and two provider profiles. Choose critical path and pairwise combinations to reduce run count while still covering async, binding, and deprovision.

## Conclusion

A compatibility matrix must clearly describe the relationships among broker release, OSB API contract, Spring/Java stack, platform, provider, and database schema. Each feature needs a support status, conditions, limitations, and test evidence. Cloud Foundry and Kubernetes OSB adapters must be evaluated as separate platform profiles because binding delivery and resource management differ. When the matrix is updated alongside CI/CD, migration rehearsals, and support policies, teams can upgrade brokers under control, avoid overclaiming compatibility, and help operators choose verified combinations.
