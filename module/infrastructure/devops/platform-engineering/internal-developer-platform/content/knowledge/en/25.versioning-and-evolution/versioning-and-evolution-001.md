# Managing Versions of APIs, Schemas, Templates, and Platform Capability Bundles

## 1. Why Does an IDP Need a Unified Versioning Strategy?

An **Internal Developer Platform (IDP)** enables developers to self-create services, provision resources, and deploy through standardized paths. As the number of services, teams, environments, and runtime providers grows, the platform does not only manage application source code versions. It must also manage **self-service APIs, data schemas, project templates, runtime profiles, policy bundles, provider adapters, and platform capability bundles**.

If these components change without a version contract, a new template may generate manifests that are no longer compatible with the cluster; the portal API may send fields that an older backend does not understand; an event producer may emit a schema that breaks running consumers; a platform capability bundle may upgrade a controller without updating CRDs or adapters; or an existing service may experience behavioral changes without ever releasing code.

Consider the Checkout team using template `service-http@2.3`, API `workload-provisioning/v1`, event schema `OrderCreated/v4`, and runtime profile `http-standard@3.2`. The Platform Team is preparing to release template 3.0, API v2, event schema v5, and a new capability bundle. Without knowing how these versions relate to one another, a developer might create a new service with template 3.0 while the provisioning backend only supports API v1; an older worker might receive event v5 that its parser cannot understand; or a production cluster might be on an older capability bundle and lack the required controller.

**Versioning is a contract governing structure, behavior, compatibility, and support lifecycle.** Some components can be upgraded independently; others must be released as a verified compatible set. An IDP must help consumers know which version they are using, where they can upgrade to, what migrations are required, and what happens when a version reaches end of support.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish versions of APIs, schemas, templates, runtime profiles, capability bundles, and provider adapters.
2. Apply semantic versioning and compatibility policies by artifact type.
3. Design API versioning, contract evolution, and backward/forward compatibility.
4. Safely evolve database schemas, event schemas, and configuration schemas.
5. Manage template versions, generated projects, and post-initialization upgrades.
6. Package runtime capabilities, policies, and adapters into bundles with explicit dependencies.
7. Build registries/catalogs, compatibility matrices, deprecation notices, and migration workflows.
8. Test, roll out, roll back, and measure adoption across versions.

## 2. A Version Is the Identifier of a Specific Contract

You should not use a single `platform-version` string to represent every component. Each artifact has a different **owner, lifecycle, compatibility rules, and consumers**.

| Artifact type | Example | Primary consumers | What needs to be controlled |
| --- | --- | --- | --- |
| Self-service API | `workload-api/v1` | Portal, CLI, automation | Request/response, auth, semantics |
| API schema | OpenAPI `3.1` contract | Client generator, validator | Fields, types, constraints, errors |
| Data schema | `OrderCreated/v4` | Producers, consumers | Field evolution, semantics, ordering |
| Database migration set | `orders-db/2026.12` | App, data platform | Schema state, migration order, rollback |
| Project template | `service-http@2.3.0` | Developers creating new repositories | Generated files, workflows, defaults |
| Runtime profile | `http-standard@3.2.0` | Workload controller | Resources, health, scaling, lifecycle |
| Policy bundle | `runtime-guardrails@5.1.0` | Admission/validation | Allow/deny behavior, exceptions |
| Capability bundle | `cluster-runtime@7.0.0` | Cluster operators, adapters | Controller/CRD/config dependencies |
| Provider adapter | `k8s-adapter@4.2.0` | IDP control plane | Mapping intent to provider APIs |
| SDK/CLI | `idp-cli@1.8.0` | Developers, pipelines | API compatibility, auth, UX |

An API can remain on v1 while a template moves from 2.x to 3.x. A runtime profile can keep a stable semantic contract while a provider adapter is upgraded to support a new Kubernetes version. **Do not force every artifact to increment the same version number** if they do not share the same compatibility boundary.

### Version Identity Should Include Metadata

Each version requires at least:

- Artifact ID and version.
- Owner and source repository.
- Immutable content digest or source revision.
- Release timestamp and changelog.
- Supported consumers/providers/environments.
- Dependencies and constraints.
- Compatibility classification.
- Support status, deprecation, and end-of-support.
- Migration guide and validation evidence.

The version string is for human readability; the digest/source revision enables exact reproduction of the released content.

## 3. Semantic Versioning and When to Use It

**Semantic Versioning (SemVer)** commonly represents a version in the form `MAJOR.MINOR.PATCH`:

- **MAJOR:** incompatible changes to the published contract.
- **MINOR:** backward-compatible functionality additions.
- **PATCH:** backward-compatible bug fixes that do not intentionally change the contract.

For example, `2.4.1` may be a patch for `2.4.0`; `2.5.0` adds an optional field; `3.0.0` removes an old field or changes semantics such that consumers must update.

### SemVer Is Only Useful When the Contract Is Defined

You cannot call a change a PATCH just because the code diff is small. A one-line change can alter a default timeout, access permissions, or event ordering and break consumers. Conversely, adding an independent endpoint can be a MINOR change if existing behavior remains unchanged.

| Change | Typical SemVer fit | Condition |
| --- | --- | --- |
| Fixing a parser bug that violated the spec | PATCH | Does not alter published valid behavior |
| Adding a new endpoint | MINOR | Existing endpoints retain their semantics |
| Adding an optional response field | MINOR | Old clients ignore unknown fields without error |
| Adding a required request field | MAJOR | Old consumers cannot send the new field |
| Removing a field/endpoint | MAJOR | Preceded by migration and deprecation |
| Changing default security policy | Potentially MAJOR | Consumer behavior/permissions change |
| Increasing default timeout | Potentially MINOR or MAJOR | Depends on contract, SLO, and compatibility |
| Upgrading implementation without changing contract | PATCH/MINOR | Tests prove behavior is preserved |

### Pre-Release and Build Metadata

SemVer can use pre-releases such as `3.0.0-beta.2` and build metadata such as `3.0.0+build.91827`. Pre-releases have lower precedence than the corresponding stable release. Build metadata does not give a version higher precedence. Do not use pre-releases in production unless there is an explicit policy/approval.

### Not Every Artifact Needs SemVer

A database schema may use a migration sequence or schema registry version; an image is identified by a digest; a cluster state has a revision. You can attach SemVer to a package, but you must keep an immutable digest and revision to identify the actual content.

## 4. Compatibility: Backward, Forward, and Full Compatibility

The word "compatible" must state clearly **who is compatible with whom and in which direction**.

- **Backward compatibility:** a new consumer still works with an old provider/schema within the contract scope.
- **Forward compatibility:** an old consumer can ignore or handle a new provider/schema according to the contract.
- **Full compatibility:** both directions satisfy the defined conditions.
- **Source compatibility:** old source code still compiles against the new interface.
- **Binary/runtime compatibility:** an old artifact still runs on a new runtime/dependency.
- **Behavioral compatibility:** outcomes and semantics remain unchanged outside what is explicitly published.
- **Operational compatibility:** a workload can still be deployed, scaled, and observed on a new platform capability.

For example, adding an optional JSON field is usually backward-compatible with old consumers if consumers ignore unknown fields. However, changing the `amount` field from VND to cents while keeping the same name and type is a **breaking behavioral change**, even though the JSON schema did not change.

### Compatibility Matrix

| New provider/schema | Old consumer | New consumer |
| --- | --- | --- |
| Optional field added | Usually compatible if unknown fields are ignored | Reads the field if needed |
| Required field added to request | May be incompatible | Compatible with the new schema |
| Field removed | Consumers still using the field will fail | Migrated consumers can run |
| New enum value | Consumers with exhaustive switches may fail | Consumers understand the new enum |
| Meaning/default changed | May silently cause business logic errors | Needs a new contract / explicit opt-in |
| Endpoint/route changed | Old clients may fail | New clients use the new route |

**Do not infer compatibility solely from JSON/YAML syntax.** You must consider semantics, auth, defaults, ordering, error handling, performance, and lifecycle.

## 5. API Versioning: Managing Contracts for Portal, CLI, and Automation

A self-service API has many consumers: portal frontend, CLI, GitOps controller, automation, templates, and internal integrations. An API breaking change can cause all workflows to fail simultaneously.

### Common Strategies

| Strategy | Example | Best suited for |
| --- | --- | --- |
| URI path | `/v1/workloads`, `/v2/workloads` | APIs needing easy observability |
| Header/media type | `Accept: application/vnd.idp.v2+json` | When keeping URIs stable |
| Query version | `?api-version=2026-01-01` | Some platform/cloud APIs |
| Schema evolution within an endpoint | Adding optional fields | Additive changes with a stable contract |

Choose one consistent approach and publish a policy. Do not create multiple versioning mechanisms for the same API without justification and tooling support.

### Example OpenAPI Fragment

~~~yaml
openapi: 3.1.0
info:
  title: IDP Workload API
  version: 1.4.0
paths:
  /v1/workloads:
    post:
      operationId: createWorkload
      summary: Create a workload from a supported intent
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/WorkloadIntentV1'
      responses:
        '202':
          description: Accepted for asynchronous reconciliation
        '400':
          description: Invalid intent
        '403':
          description: Caller is not authorized
        '409':
          description: Desired revision conflict
components:
  schemas:
    WorkloadIntentV1:
      type: object
      required: [name, ownerRef, environment, runtimeProfile]
      properties:
        name:
          type: string
        ownerRef:
          type: string
        environment:
          type: string
          enum: [dev, staging, production]
        runtimeProfile:
          type: string
~~~

This example illustrates a contract; the OpenAPI document version `1.4.0` is the version of the document/API package, while `/v1` is the major version of the endpoint. The two numbers can follow separate conventions and need to be explained clearly.

### API Responses Are Also Contracts

Standardize the error envelope to include a code, safe message, field violations, correlation ID, retryability, and remediation link. Do not force clients to parse free-form text or rely on HTTP status codes alone. When adding reason codes, ensure old consumers handle unknown codes safely.

## 6. When Should You Create a New API Major Version?

Create a new major version when changes cannot maintain compatibility within the current contract, such as:

- Removing a supported endpoint or request/response field.
- Changing the type or meaning of a field.
- Changing the auth model or permission semantics in a way that breaks consumers.
- Making incompatible changes to pagination, filtering, or error semantics.
- Changing the operation lifecycle or idempotency behavior.
- Changing resource identity or reference formats that cannot be converted within the same version.

Do not create v2 just to rename internal fields or refactor implementation. If you can add fields, aliases, optional behavior, or an adapter without breaking old consumers, consider additive evolution.

### Do Not Maintain Many Majors Indefinitely

Every API major version increases cost:
- Larger test matrix.
- Documentation and SDKs must support multiple contracts.
- Security fixes must be backported.
- Metrics and support need to distinguish versions.
- Consumer migration drags on.

Publish a support window, migration tooling, and sunset date as soon as a new major version is released. A compatibility facade/gateway can be used for gradual transition, but it requires an owner and an end date.

## 7. Contract-First and Consumer-Driven Contract Testing

An API/schema should not simply be inferred from the implementation. **Contract-first** defines requests/responses, validation, errors, and semantics upfront; code generators/servers/clients can then be built from the contract.

### Recommended Workflow

1. Describe the use cases and consumers.
2. Define the schema and behavior.
3. Review compatibility with currently supported versions.
4. Generate server/client types if appropriate.
5. Write provider contract tests.
6. Consumers write tests for critical assumptions.
7. CI verifies that the provider does not break consumer contracts.
8. Publish an immutable contract artifact and release notes.

### Provider Tests and Consumer Tests

- Provider tests prove the server implements the contract.
- Consumer-driven contract tests record actual client assumptions.
- Integration tests verify wiring, auth, and real dependencies in a test environment.
- End-to-end tests verify representative business journeys.

Do not use consumer-driven tests to replace all integration tests; they do not always test performance, networking, policies, or data migrations.

### Example Contract Test Intent

~~~text
Given: portal client uses workload API v1
And:   client sends a valid WorkloadIntentV1
When:  provider accepts the request
Then:  response contains operationId and status
And:   unknown additive response fields are ignored
And:   existing error codes retain their documented meaning
And:   authorization is evaluated against the authenticated caller
~~~

## 8. Schema Evolution: Schemas Are Data Contracts

Schemas appear at many layers:

- API requests/responses.
- Event/message payloads.
- Database tables/columns/indexes.
- Config files/environment variables.
- Service catalog entities/relations.
- Template inputs/outputs.
- Policy and capability descriptors.

A schema change can be **syntax-compatible yet semantics-breaking**. For instance, the `status` field remains a string, but the value `READY` is used with a different meaning; consumers may misprocess it without throwing a parser error.

### Questions to Ask When Changing a Schema

1. Which producers emit this schema?
2. Which consumers read it and which versions are running?
3. What are the field's required/optional/default/nullable semantics?
4. How are unknown fields/enums handled?
5. Are ordering, duplicates, retries, and idempotency affected?
6. Is data migration/backfill required?
7. Can old and new producers/consumers run at the same time?
8. Who owns the registry, compatibility mode, and deprecation?

**The schema owner must manage both syntax and meaning.** A schema registry cannot automatically know whether the `amount` field is gross or net if the business contract does not describe it.

## 9. Safely Evolving API Schemas

Additive changes are generally easier to keep compatible, but they still come with conditions.

| Change | Usually safe? | Conditions/risks |
| --- | --- | --- |
| Adding an optional response field | Possible | Consumers ignore unknown fields |
| Adding an optional request field | Possible | Server has a valid default |
| Adding an enum value | Conditional | Clients must handle unknown enums |
| Removing an optional field | Not always | Consumers may still use it |
| Changing string to number | Usually breaking | Client/parser/schema changes |
| Changing nullable to required | Breaking | Old data/requests lack the field |
| Changing a default | Potentially breaking | Behavior changes even when payload does not |
| Changing ordering/side effects | Potentially breaking | Consumer assumptions change |

### Field Deprecation

A deprecated field needs:
- A clearly stated replacement.
- Old behavior preserved throughout the support window.
- Appropriate warning/usage telemetry emitted without logging sensitive payloads.
- Notification sent to consumer owners.
- A migration guide.
- Confirmation that usage has dropped to 0 or an approved exception exists.
- Removal in a major version per policy.

Do not remove a field just because grepping the current repository finds no references; consumers may live in other repositories, external integrations, or old deployed artifacts.

## 10. Event Schemas: Producers and Consumers Do Not Deploy Simultaneously

In an event-driven system, producers and consumers typically have independent release cadences. A new event schema must remain compatible during the period when two versions coexist.

### Example Event v1

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ord-123",
  "amountMinor": 125000,
  "currency": "VND"
}
~~~

### Adding an Optional Field in v2

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 2,
  "orderId": "ord-123",
  "amountMinor": 125000,
  "currency": "VND",
  "salesChannel": "mobile"
}
~~~

If old consumers ignore unknown fields, adding `salesChannel` can be compatible. However, if the producer starts **changing the semantics** of `amountMinor` or using a new enum that consumers do not understand, merely incrementing `eventVersion` does not solve it on its own. You need a contract and compatibility policy.

### Envelope and Payload

An event envelope typically contains:
- Event ID and type.
- Schema/version reference.
- Producer identity.
- Occurred-at timestamp.
- Correlation/causation IDs.
- Payload.
- Optional tenant/partition metadata per policy.

Do not put secrets, raw customer data, or unnecessary payloads into envelopes/logs. Correlation IDs must have controlled retention and privacy.

### Consumer Strategy

- Ignore unknown optional fields.
- Reject/route unknown incompatible versions to quarantine per policy.
- Support multiple schemas during the migration window when needed.
- Use idempotency keys and handle redelivery.
- Monitor schema parse failures and DLQs.
- Never assume all consumers upgrade at the same time.

## 11. Database Schema Evolution: Expand-and-Contract

Database migrations are stateful changes and are usually not simple to roll back. A single migration can simultaneously impact the old app, new app, workers, and reports.

### The Expand-and-Contract Workflow

~~~mermaid
flowchart TD
    A[Current schema + old application] --> B[Expand: add compatible structure]
    B --> C[Deploy code compatible with old and new schema]
    C --> D[Backfill / dual-read or dual-write if needed]
    D --> E[Switch reads and verify correctness]
    E --> F[Stop old writers and consumers]
    F --> G[Contract: remove obsolete structure]
    G --> H[New schema + new application only]
~~~

### Example: Adding a Column

~~~sql
-- Expand: add a nullable column so old code continues to work
ALTER TABLE orders ADD COLUMN fulfillment_region VARCHAR(32);

-- Backfill in batches and track progress.
-- Only consider NOT NULL after all writers/consumers have switched over.
~~~

Do not run a massive backfill in a single transaction if it causes locks or replication lag. Use batching, checkpoints, throttling, observability, and resume capability.

### Delay the Contract Phase

Only drop old columns after:
- All old writers have stopped.
- All readers/reporting/ETL consumers have migrated.
- Backfill and data validation have passed.
- Retention/audit requirements have been reviewed.
- The rollback window no longer requires the old schema.
- Owners accept that simple rollback to old code is no longer possible.

**Rolling back the app and rolling back the database schema are two different decisions.** For destructive migrations, rolling forward is usually safer.

## 12. Configuration Schema and Default Evolution

A configuration schema is also a platform API. A field like `replicas`, `exposure`, `healthPath`, or `timeout` may appear in project templates, runtime profiles, and self-service APIs.

### Risks

- New defaults alter the behavior of previously created services.
- An optional field changed to required causes old pipelines to fail.
- Enum values are changed or removed.
- A field changes units while keeping the same name.
- Unknown fields are silently ignored by an adapter.
- Environment overlays have different precedence.

### Example Versioned Schema

~~~yaml
apiVersion: idp.example/v2
kind: WorkloadIntent
metadata:
  name: orders-api
spec:
  runtimeProfileRef: http-standard@3.2.0
  health:
    readiness:
      path: /readyz
      initialDelaySeconds: 5
  scaling:
    minReplicas: 2
    maxReplicas: 8
~~~

This is an illustrative IDP schema, not a default Kubernetes object. `apiVersion` identifies the contract of WorkloadIntent; `runtimeProfileRef` identifies an independent capability/profile. When API v2 changes, the adapter must know how to read v1 and convert it with verification if v1 is still supported.

### Defaults Must Be Versioned or Materialized

If a template only generates `replicas: 2` without recording a profile version, the runtime may later pick up new defaults and unexpectedly alter the workload. You can:
- Materialize meaningful values into the generated project.
- Pin the profile/version in the workload intent.
- Maintain a clear policy for dynamic defaults and notify when defaults change.
- Use explicit migrations for existing services.

Do not let a template update silently modify all previously generated services.

## 13. Project Template Versioning: Templates Generate Code, Not Runtime Controllers

A project template creates a repository and initial configuration: source skeleton, pipeline, manifests, docs, catalog metadata, and default configuration. Once the repository is generated, **it becomes an independent artifact owned by the team**, unless an explicit update mechanism exists.

### What Should a Template Version Record?

- Template ID/version and immutable revision.
- Input schema and validation rules.
- Generated file set, conditional logic, and hooks.
- Runtime profile/API version dependencies.
- CI/CD workflow version and security defaults.
- Documentation/changelog.
- Supported project types/languages.
- Upgrade path and migration notes.
- Owner/support channel.

### Example Template Metadata

~~~yaml
apiVersion: idp.example/v1
kind: ProjectTemplate
metadata:
  id: service-http
  version: 2.3.0
  ownerRef: group:default/developer-platform
spec:
  inputsSchema: schemas/service-http-inputs-v3.json
  generated:
    runtimeIntentApi: workload-api/v1
    runtimeProfile: http-standard@3.2.0
    catalogSchema: service-catalog/v2
  support:
    status: SUPPORTED
    minimumCliVersion: 1.7.0
~~~

The fields above are illustrative schema examples. A real template registry must pin source digests, validate input schemas, and verify that dependency references remain supported.

### Template Version Is Not the Generated Application Version

If a template creates project `orders-api`, version `service-http@2.3.0` describes the initialization source. Afterward, the Checkout team may release app `2.4.1` or other commits; the app version should not automatically track the template version.

## 14. Template Updates: Updating the Source and Upgrading Generated Projects Are Two Separate Tasks

Two types of changes are frequently confused:

1. **Template source update:** newly created projects use the new template content.
2. **Generated project upgrade:** existing generated repositories receive a controlled migration/update.

When a template moves from 2.3 to 3.0, existing repositories do not automatically inherit the new CI workflow, security defaults, or schema. A separate **upgrade mechanism** is required, such as generated patches, codemods, migration PRs, or explicit user actions.

### A Template Upgrade Workflow

1. Identify the current template version and file ownership within the project.
2. Compare the new template against the current generated project.
3. Clearly distinguish template-managed files, developer-managed files, and conflicts.
4. Run the migration/codemod in a separate branch or PR.
5. Validate build, tests, policies, and runtime compatibility.
6. Developers review the diff and merge.
7. Update template version metadata after the migration passes.
8. Track adoption and un-upgraded repositories.

### Do Not Overwrite Customizations

If a template update overwrites the entire `catalog-info.yaml`, workflow, or Dockerfile, it may wipe out valid team modifications. Generated projects should have:
- Markers/metadata identifying generated files.
- Ownership boundaries or merge strategies.
- Versioned and idempotent migration scripts.
- Conflict reports.
- Diff previews and Git-based rollback.
- Human review for files with customizations.

### Codemods Are Not Harmless Transformations

A codemod can modify hundreds of files. Run it first against representative repositories, test fixtures, and dry-runs. Do not auto-merge PRs that alter production behavior if policy requires owner review.

## 15. Runtime Profiles and Capability Packages

A runtime profile is a contract for how a workload runs: resources, health, scaling, networking bindings, lifecycle, and observability. A **capability bundle** has a broader scope and may include controllers, CRDs, policies, adapters, shared services, and supported profiles.

### Conceptual Relationships

~~~mermaid
flowchart TD
    T[Project Template] --> I[Workload Intent API]
    I --> R[Runtime Profile]
    R --> A[Provider Adapter]
    A --> K[Runtime Provider]
    C[Platform Capability Bundle] --> R
    C --> A
    C --> P[Policy Bundle]
    C --> S[Shared Services: DNS, gateway, telemetry]
    P --> I
~~~

A template can reference API v1, runtime profile v3, and catalog schema v2. The cluster capability bundle can support that combination; the provider adapter maps the intent to Kubernetes or a managed runtime. **Every component does not have to share version 3.**

### Bundle Metadata

A capability bundle should publish:
- Bundle ID/version/digest.
- Required control-plane/adapter versions.
- Provider and cluster compatibility.
- CRD/API dependencies.
- Runtime profiles and policy references.
- Upgrade order, health checks, and rollback/roll-forward.
- Consumer inventory and support window.
- Security review and release evidence.

### A Bundle Is a Verified Set

Do not simply group version strings into a YAML file. A bundle must have integration tests proving that the controllers, policies, adapters, and profiles work together in a specific provider/environment.

## 16. Provider Adapters and Capability Negotiation

An IDP can run on Kubernetes, VMs, managed containers, or serverless. Provider adapters translate a neutral intent into specific operations. However, different runtimes do not support the same features.

### Capability Negotiation

Before applying, the control plane needs to query/resolve:
- Provider/runtime type and version.
- Region/cluster/environment.
- Supported workload kinds.
- Scaling modes and bounds.
- Health/readiness semantics.
- Identity, networking, storage, and endpoint support.
- Resource limits and quotas.
- Unsupported fields or behavioral differences.

### Example Capability Matrix

| Feature | Kubernetes cluster A | Managed container B | Serverless C |
| --- | --- | --- | --- |
| HTTP service | Supported | Supported | Supported |
| Queue worker | Supported | Supported | Conditional |
| Scale-to-zero | Adapter/controller dependent | Provider dependent | Supported by selected mode |
| Custom node selector | Supported if pool exists | Unsupported | Unsupported |
| Stateful volume | CSI/storage policy dependent | Provider dependent | Limited/unsupported |
| Custom admission | Platform managed | Provider policy hooks only | Provider policy hooks only |
| Per-pod identity | Workload identity integration | Task/service identity | Invocation/runtime identity |

This is an illustrative table. **Do not hardcode assumptions** into templates; the capability registry must be updated from adapter/provider versions and tests.

### Fail Fast on Unsupported Fields

If a developer requests `nodeSelector` but the managed runtime does not expose node scheduling, the API must return `UNSUPPORTED_FIELD` or suggest an equivalent profile. Silently ignoring the field can lead developers to believe their workload is placed on the requested hardware/region when it actually is not.

## 17. Version Dependencies and Compatibility Matrices

Each artifact has dependencies and constraints. A template release may require a minimum CLI, API version, runtime profile, and capability bundle.

### Example Dependency Constraints

~~~yaml
artifact:
  id: service-http
  version: 3.0.0
requires:
  cli: ">=1.8.0 <3.0.0"
  workloadApi: ">=2.0.0 <3.0.0"
  runtimeProfile:
    id: http-standard
    range: ">=4.0.0 <5.0.0"
  catalogSchema: ">=2.0.0 <3.0.0"
~~~

Range examples are illustrative syntax; the resolver must define exact semantics, especially around pre-releases, upper bounds, and transitive dependencies.

### Compatibility Matrix Should Be Queryable Data

| Template | CLI | Workload API | Runtime profile | Capability bundle | Status |
| --- | --- | --- | --- | --- | --- |
| service-http 2.3 | 1.7+ | v1 | http-standard 3.x | cluster-runtime 6.x | Maintenance |
| service-http 3.0 | 1.8+ | v2 | http-standard 4.x | cluster-runtime 7.x | Supported |
| worker-queue 2.1 | 1.8+ | v2 | queue-worker 2.x | cluster-runtime 7.x | Supported |
| service-http 1.x | 1.4+ | v1 legacy | http-standard 2.x | cluster-runtime 5.x | Deprecated |

Illustrative data cannot be used as real policy. The registry must compute compatibility by **combination and environment**, rather than looking at each component's version in isolation.

### Do Not Build a Matrix Manually and Let It Go Stale

You can generate the matrix from package metadata, integration test results, provider capabilities, and release records. Each cell must have a source/evidence timestamp and a verified/unknown status.

## 18. Pinning, Ranges, and Lockfiles

A workload should know which profile/bundle it is using. There are three styles of dependency references:

- **Exact pin:** `http-standard@3.2.0`.
- **Compatible range:** `>=3.2.0 <4.0.0`.
- **Floating channel:** `stable`, `latest`, or `recommended`.

### When to Use Each?

| Approach | Advantages | Risks |
| --- | --- | --- |
| Exact pin | Good reproducibility and auditing | May miss patch/security updates |
| Range | Automatically receives compatible releases within bounds | Resolution results may vary over time |
| Floating channel | Easy to use, always tracks latest | Behavior changes without an explicit commit |
| Lockfile/resolved manifest | Records the actual resolved versions | Requires controlled refresh/upgrade |

### Recommendations

- Production workloads: pin or lock resolved versions/digests, with an update process.
- Dev/preview: can use a recommended channel if the risk is accepted and the version is materialized in the operation record.
- Security patches: may require an audited policy override and emergency rollout.
- Templates: pin minimum CLI/API/profile compatibility while publishing a lock/resolution upon generation.
- Capability bundles: pin all component versions to a tested set.

### Illustrative Lockfile

~~~yaml
# idp-lock.yaml - conceptual schema
lockVersion: 1
resolvedAt: "2026-12-01T09:00:00Z"
artifacts:
  workloadApi:
    version: 2.1.0
    digest: sha256:API_DIGEST
  runtimeProfile:
    version: 4.0.2
    digest: sha256:PROFILE_DIGEST
  capabilityBundle:
    version: 7.0.1
    digest: sha256:BUNDLE_DIGEST
  providerAdapter:
    version: 5.3.0
    digest: sha256:ADAPTER_DIGEST
~~~

Do not treat a lockfile as permission to bypass policy. Apply must still validate the artifact, signature, provider compatibility, and current policy.

## 19. Version Registry and Service Catalog

A registry stores artifact/version metadata; a service catalog links **which consumer is using which version** and its lifecycle status.

### What the Registry Should Provide

- Immutable version publishing.
- Signature/digest verification.
- Storage of schemas, changelogs, and dependencies.
- Support/deprecation tracking.
- Version constraint resolution.
- Compatibility querying.
- Artifact/evidence retention.
- Prevention of overwriting/reusing released versions.

### What the Catalog Should Provide

- Service owner and environment.
- Template version at initialization and last migration.
- Currently used API/schema/profile/bundle versions.
- Desired and observed runtime capability revisions.
- Consumer/dependency links.
- Support status, deprecation dates, and exceptions.
- Upgrade recommendations and migration status.

### Sources of Truth

| Metadata | Suggested source of truth |
| --- | --- |
| Template release version | Template registry |
| API schema version | API contract repository/registry |
| Event schema version | Schema registry |
| Artifact digest | Image/artifact registry |
| Runtime profile | Platform capability registry |
| Cluster bundle | Platform release repository + observed inventory |
| Service adoption | Catalog/runtime inventory |
| Approval/exception | Governance/change record |
| Migration completion | Upgrade operation/PR/provider readback |

Do not let each system overwrite the other's versions. The catalog should ingest references and verified observations with clear timestamps and ownership.

## 20. Deprecation: Announcing Before Ending Support

Deprecation is a status indicating that an artifact/capability **will stop being recommended or supported at a specific time**. It does not necessarily mean immediate shutdown.

### Version Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PREVIEW
    PREVIEW --> SUPPORTED
    SUPPORTED --> DEPRECATED
    DEPRECATED --> END_OF_SUPPORT
    END_OF_SUPPORT --> RETIRED
    PREVIEW --> RETIRED
    SUPPORTED --> RETIRED
~~~

### Milestones to Publish

| Status | Meaning | Policy |
| --- | --- | --- |
| Preview | Experimental, limited | No default production support |
| Supported | Has owner, tests, support | Approved for use within published scope |
| Deprecated | Has replacement or end-date schedule | Do not use for new projects once announced |
| End of support | No longer receives bug/security fixes per contract | Migration/exception mandatory based on risk |
| Retired | Artifact/capability no longer provided | Does not resolve for new operations |

### What a Deprecation Notice Needs

- Artifact ID/version and consumer inventory.
- Reason: security, EOL, compatibility, cost, or product direction.
- Replacement and migration guide.
- Announcement date, end-of-support date, and retirement date.
- Required actions and owners.
- Exception process and expiry.
- Dashboard tracking adoption/migration.
- Contact and escalation paths.

**Do not remove a version before knowing who is using it.** For public APIs or event schemas, consumers may sit outside the organization; appropriate usage telemetry and communication are required.

## 21. Migration Plan: Moving Consumers by Cohort

A large migration should be broken into cohorts to control risk.

1. **Inventory:** find all services/templates/repos/environments using the old version.
2. **Classify:** production criticality, owner, dependencies, and customizations.
3. **Validate target:** compatibility matrix, test evidence, and provider support.
4. **Pilot:** select representative services and run migration in dev/staging.
5. **Automate:** codemods, CLI migration, or PR generation where possible.
6. **Canary:** upgrade a small production cohort.
7. **Observe:** errors, deployment failures, policy denies, DX feedback.
8. **Expand:** proceed with remaining cohorts.
9. **Enforce:** block the old version by the published deadline, with controlled exceptions.
10. **Retire:** confirm zero remaining consumers and decommission artifacts/resources.

### Illustrative Migration Status

~~~text
DISCOVERED -> PLANNED -> PREVIEWED -> IN_PROGRESS
            -> VALIDATING -> COMPLETED
            -> BLOCKED -> EXCEPTION_REQUESTED
            -> ROLLED_BACK / RETRY
~~~

Each operation needs an owner, source version, target version, expected revision, diff, logs, tests, and rollback/recovery status. Do not mark a migration as complete simply when a PR is created; you must verify which environment is actually running the target version.

## 22. Migration Tooling and Generated Project Upgrades

Tooling can reduce toil, but it must be safe:

- **CLI upgrade command:** detects template/profile/API versions and proposes changes.
- **Codemod:** transforms code/config structures via tested rules.
- **Generated PR:** creates branches/PRs for owner review.
- **Schema converter:** reads old payloads and converts them to the new schema.
- **Compatibility shim:** supports the coexistence period of two versions.
- **Policy linter:** warns on deprecated fields/capabilities before apply.
- **Inventory scanner:** finds repos/services missing version declarations or running old versions.

### Requirements for Migration Tools

- Idempotent: re-running does not corrupt state.
- Dry-run and diff support.
- Never overwrite customizations outside template ownership.
- Defined preconditions and postconditions.
- Records operation ID and audit logs.
- Fails clearly on conflicts or unknown syntax.
- Includes test fixtures for real-world patterns.
- Provides recovery from partial failures.

### Do Not Auto-Merge Every Migration

If a migration alters security context, public endpoints, database schemas, or business behavior, it requires owner review and potentially Security/Data Owner review. The level of automation must match the blast radius.

## 23. Safe Rollout of Platform Package Versions

A capability bundle may upgrade API server add-ons, CRDs, controllers, policies, and adapters. Upgrade order matters.

### Upgrade Dependency Order

For example, a bundle may require:
1. Checking provider/Kubernetes compatibility.
2. Upgrading CRD/API definitions in a compatible manner.
3. Upgrading the controller/operator.
4. Upgrading the provider adapter.
5. Publishing new runtime profiles/policies.
6. Enabling the capability for a cohort.
7. Verifying observed status and consumers.

This is only an example order; some systems require the old controller to run before new CRDs or specific migrations. **You must follow each component's upgrade contract** rather than applying a generic order.

### Canary and Health Gates

- Controller reconcile success / queue age.
- Admission latency / deny rates.
- API error rate.
- DNS/gateway/network synthetic tests.
- Representative workloads.
- Resource usage / capacity.
- Consumer compatibility tests.
- Security/audit pipeline health.

If a bundle fails, halt cohort expansion and determine whether to roll back or roll forward. Do not blindly roll back CRD/storage/data migrations if objects are already using the new schema.

## 24. API Gateway and Compatibility Facades

When supporting multiple API versions, a facade can route or transform requests/responses. However, it cannot automatically fix all semantic differences.

### When a Facade Is Useful

- Adding aliases for new endpoints.
- Mapping old fields to new fields where a clear mapping exists.
- Converting auth token formats during migration.
- Recording usage telemetry by API version.
- Allowing consumers to migrate incrementally.

### When a Facade Is Not Enough

- Business meaning changes.
- Operation lifecycle differs.
- Data consistency semantics change.
- A new permission requires approval.
- Old API behavior cannot be safely simulated.

Do not keep a facade indefinitely. Assign an owner, tests, a sunset date, and usage-based removal. A facade is also a production dependency requiring SLOs and security reviews.

## 25. Policy Bundles and Versioning Security Controls

A policy version can change deployment behavior even if the API/schema has not changed. For example, `runtime-guardrails@5.0` blocks unsigned images; an older workload still uses syntactically valid images that fail the new trust policy.

### What a Policy Release Must Publish

- Policy ID/version/digest.
- Scope: org, cluster, environment, namespace, workload type.
- Rule changes and reason codes.
- Audit-only/warn/enforce modes.
- Exception/expiry semantics.
- False-positive tests and negative tests.
- Rollout plan and rollback/override authority.
- Impacted consumer inventory.

### Audit Before Enforcing

For new policies, run in audit-only or report mode to identify affected workloads, followed by a remediation window, canary enforcement, and cohort rollout. For severe vulnerabilities, emergency enforcement may be necessary; record the decision, risk, and communication.

**Do not treat policy versions as hidden details.** Developers need to know why a request was denied, which policy applied, and what valid remediation path exists.

## 26. Versioning CLI, SDK, and Portal

Developer tooling also has a compatibility lifecycle.

| Client | What needs versioning? | Notes |
| --- | --- | --- |
| CLI | Binary version, supported API versions | May require a minimum version |
| SDK | Package version and API model generation | Generated types can become stale |
| Portal frontend | Frontend release / API contract | Rollout spans multiple browser sessions |
| CI plugin/action | Plugin version, CLI/API compatibility | Old pipelines linger for a long time |
| Template generator | Template engine/schema version | Output reproducibility |
| GitOps controller | Controller version, CRDs, API compatibility | Reconcile behavior |
| Provider adapter | Provider/runtime version matrix | Feature negotiation |

### Client-Server Compatibility

A new portal frontend may call an API field supported only by a new backend. Use staged rollouts, backward-compatible API additions, or capability negotiation. For the CLI, the server can return `MINIMUM_CLIENT_VERSION` with upgrade instructions; do not abruptly reject old clients without a published support window, except for urgent security requirements.

### Generated SDKs

Pin the generator version and OpenAPI input digest for reproducibility. When regenerating, review diffs, unknown enums, nullable semantics, date/time formats, and retry behavior. Code generation does not guarantee correct client semantics.

## 27. Security and Supply Chain of Versioned Artifacts

A version registry is a supply-chain attack surface. Attackers may try to publish a new version, overwrite tags, hijack package names, or inject malicious dependencies into templates.

### Required Controls

- Publisher identity and role-based publish permissions.
- Immutable versions/digests; never overwrite a release.
- Signatures/attestations and trusted builders.
- Dependency scanning / SBOM.
- Review/approval for template hooks and scripts.
- Provenance of generated projects.
- Registry retention/backup and auditing.
- Namespace/name reservation to prevent dependency confusion.
- Consumer pinning / lockfiles.
- Revocation/yank processes when an artifact is compromised.

### Yank/Revoke vs. Deprecate

- **Deprecate:** advise consumers to move to another version on a schedule.
- **Yank:** stop offering a version for new resolutions due to issues, while retaining metadata.
- **Revoke:** mark an artifact/signature/identity as no longer trusted.
- **Retire:** end support and remove from distribution per lifecycle.

Do not delete evidence when revoking. Keep audit trails and consumer mappings to locate where the affected artifact is running.

## 28. API/Schema Registry and Governance

A good registry must support both publishing and consumer discovery.

### Registry Capabilities

- Namespaces and ownership.
- Immutable schema versions.
- Format-specific compatibility modes.
- Schema validation on publish/consume.
- References/dependencies.
- Deprecation and lifecycle metadata.
- Usage/consumer inventory.
- Audit and access controls.
- Documentation/examples.
- Migration and diff tooling.

### Governance Should Not Become a Bottleneck

Set automated rules for additive changes that pass tests; require expert review for semantic breaking changes, data classification, public APIs, or security changes. You can classify:
- Low risk: auto-validate and publish.
- Medium risk: owner review.
- High risk: consumer/security/data review and migration plan.

A schema registry does not replace product/API ownership. Teams remain responsible for semantics and consumer impact.

## 29. Compatibility Testing Strategy

A version should only be marked supported when backed by corresponding evidence.

### Test Layers

| Test | Scope | Goal |
| --- | --- | --- |
| Schema validation | Single artifact | Syntax/types/constraints |
| Compatibility diff | Old vs. new schema | Detect breaking changes |
| Provider contract | API/service | Behavior matches spec |
| Consumer contract | Client/consumer | Consumer assumptions |
| Golden fixtures | Template/config | Stable output and migration |
| Adapter conformance | Provider adapter | Accurate intent mapping |
| Bundle integration | Capability bundle | Components work together |
| Upgrade test | Old state to new | Migration and rollback/roll-forward |
| Security negative tests | Policy | Deny behavior and bypass resistance |
| End-to-end | Developer journey | Create, deploy, observe, and upgrade |

### The Test Matrix Must Be Representative

- Supported Kubernetes/provider versions.
- Dev/staging/production policies.
- Current and older template-generated projects.
- API clients/CLI versions within the support window.
- Workload kinds: HTTP, worker, job, stateful.
- Existing customizations and legacy schemas.
- Partial failures/rollbacks.

You do not need to test an infinite number of combinations. Choose a pairwise/representative matrix with risk-based coverage and publish unsupported combinations.

## 30. Observing Adoption, Compatibility, and Deprecation

Versioning requires data to know who is impacted.

### Suggested Metrics

- Consumer count by artifact/version.
- % of services on supported versions.
- % of production workloads with pinned digests/profiles.
- Deprecated version adoption and age.
- Migration completion/blocked/exception rates.
- Breaking change escape rate.
- API version usage and client distribution.
- Schema validation failures / DLQ parse failures.
- Template upgrade PR success/conflict rate.
- Capability bundle rollout failure rate.
- Time from release to adoption.
- Support tickets related to version incompatibility.

### What the Dashboard Should Answer

1. How many consumers are using old versions?
2. Which consumers are production-critical?
3. On which providers/environments has the new version been verified?
4. Who is blocked and why?
5. What is the nearest deprecation deadline?
6. Which exceptions are expiring soon?
7. Can the old version be retired yet?

Avoid measuring only "number of versions released." Many versions do not equal good evolution; what matters is safe consumer migration and reasonable maintenance cost.

## 31. Comprehensive Scenario: Upgrading Template, API, Schema, and Capability Bundle

**Context:** The IDP currently supports `service-http@2.3.0`, `workload-api/v1`, `OrderCreated/v4`, `http-standard@3.2.0`, and `cluster-runtime@6.4.0`. The platform wants to introduce template 3.0, API v2, event schema v5, runtime profile 4.0, and capability bundle 7.0.

### Step 1 — Inventory

The registry/catalog finds:
- Repositories created from template 2.3.
- CLI/portal clients calling API v1.
- Producers/consumers of event schema v4.
- Workloads pinning runtime profile 3.2.
- Clusters running bundle 6.4 and corresponding adapter versions.

### Step 2 — Compatibility Review

API v2 removes a legacy field; it needs a deprecation window and facade. Event v5 adds metadata while preserving consumer compatibility if unknown fields are ignored. Runtime profile 4.0 changes shutdown timeout semantics; app readiness/drain needs testing. Template 3.0 changes CI workflows and generated catalog schemas; existing repos need migration PRs. Bundle 7.0 upgrades controllers/CRDs; it requires a provider upgrade order and canary.

### Step 3 — Release According to Dependencies

- Publish API v2 alongside a support period for API v1.
- Upgrade adapters/backends to support both v1 and v2.
- Publish schema v5 with compatibility tests.
- Publish runtime profile 4.0 and capability bundle 7.0 after integration tests.
- Publish template 3.0 with dependency constraints and minimum CLI version.
- Build migration tooling for existing projects.

### Step 4 — Pilot

A representative API service, a worker, and a scheduled job are upgraded in dev/staging. Tests verify:
- Generated projects build and deploy.
- API v2 clients and the facade work.
- Event v4/v5 producers and consumers are compatible during coexistence.
- Runtime profile 4.0 does not break drain/health.
- Bundle 7.0 works across the provider matrix.
- Rollback/recovery has evidence.

### Step 5 — Canary and Adoption

Upgrade a small production cohort and monitor deployment failures, policy denies, latency, worker lag, schema parse errors, and support tickets. The catalog displays desired/observed versions and migration states. If errors occur, pause the cohort; do not force all teams to upgrade at once.

### Step 6 — Deprecate and Retire

After the migration window:
- Block new project creation from the old template.
- Stop accepting API v1 requests per the sunset plan.
- Ensure no schema v4 consumers remain before stopping publishing.
- Move workloads off the old profile.
- Upgrade cluster bundles/adapters per the support matrix.
- Handle time-bound exceptions.
- Retire old versions once consumer inventory and evidence pass.

**Each artifact has its own timeline**, but the dependency map ensures you do not remove an API/schema that a template or adapter still requires.

## 32. Versioning and Evolution Acceptance Checklist

### Identity and Compatibility

- [ ] Every API/schema/template/profile/bundle/adapter has an owner and version identity.
- [ ] Released artifacts are immutable, with digests/source revisions.
- [ ] SemVer is applied based on contract and semantics, not code diff size.
- [ ] Backward/forward compatibility is defined by consumer direction.
- [ ] Dependency constraints and compatibility matrices are queryable.
- [ ] Production pins/locks versions and records resolved state.

### Schemas and APIs

- [ ] API requests/responses/errors have schemas and contract tests.
- [ ] Major API changes have deprecation/sunset timelines and migration paths.
- [ ] Event schemas account for producer/consumer coexistence, ordering, and idempotency.
- [ ] Database changes follow expand-and-contract and backfill verification.
- [ ] Config defaults/units/enums are versioned and do not change silently.
- [ ] Unknown fields/enums have published semantics.

### Templates and Platform Packages

- [ ] Template versions are separated from generated app versions.
- [ ] Existing generated projects have migration/update paths.
- [ ] Template updates support dry-run/diff and do not overwrite customizations.
- [ ] Runtime profiles, policy bundles, capability bundles, and adapters have explicit dependencies.
- [ ] Provider capability negotiation rejects unsupported fields.
- [ ] Bundle integration/upgrade tests prove compatibility of the tested set.

### Lifecycle and Operations

- [ ] The registry enforces immutable publishing, signatures, provenance, and auditing.
- [ ] The catalog reports consumers, versions, environments, and observed state.
- [ ] Deprecations have owners, reasons, dates, replacements, and exception expiries.
- [ ] Migrations are split into cohorts, with status tracking and rollback/roll-forward.
- [ ] Security yanks/revocations/retirements include consumer inventories and evidence retention.
- [ ] Metrics track adoption, migration, incompatibility, and support cost.
- [ ] Compatibility, upgrade, partial-failure, and security negative tests are in place.

### Self-Check Questions

1. Why can a PATCH release still break behavior if a default changes?
2. How do an API document version and a URL major version differ?
3. When adding an enum value, how must old clients handle it to avoid errors?
4. Why must event producers and consumers remain compatible during staggered deployments?
5. Why do database schema migrations usually use expand-and-contract?
6. Does a template version automatically update already-generated repositories? What mechanism is needed?
7. When a capability bundle upgrades a controller and CRD, what dependencies and upgrade order must be checked?
8. What are the trade-offs between exact pinning and floating channels in production?
9. How do deprecate, yank, revoke, and retire differ?
10. How do you know when an old API/schema/template version can stop being supported?

**Conclusion:** Managing versions of APIs, schemas, templates, and platform capability bundles is how an IDP evolves safely as consumers and runtimes scale. Each artifact needs its own identity, owner, compatibility rules, dependency constraints, and lifecycle; registries/catalogs must show who is using what; migration tooling and tests must help consumers upgrade by cohort; and deprecation must provide clear notices, deadlines, and recovery paths. When versioning becomes a verifiable contract rather than just a numeric label, the platform can innovate rapidly while keeping running services stable, secure, and reproducible.
