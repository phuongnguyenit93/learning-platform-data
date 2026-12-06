# Evaluating Extensibility via APIs, Plugins, and Data Contracts

## 1. Extensibility determines whether an IDP can grow with the organization

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through standard pathways (*golden paths*). An IDP typically connects a service catalog, software templates, a self-service API, workflow orchestration, infrastructure provisioning, identity, secrets, policy, and observability. As the number of teams, services, clouds, toolchains, and governance requirements grows, the platform needs to absorb new capabilities without forcing the organization to rewrite the core or creating a brittle integration web that is hard to operate.

**Extensibility** is the ability to expand platform behavior and integrations through designed, controlled, and supported boundaries. Three key foundations for evaluating extensibility are:

- **API:** how users, automation, and external systems invoke IDP capabilities.
- **Plugin:** how behaviors, UIs, connectors, or workflows are added without directly modifying the core.
- **Data contract:** how components exchange metadata, events, and state while remaining compatible when schemas evolve.

A product with many endpoints or sample plugins is not necessarily easy to extend. You must verify whether APIs are stable and secured; whether plugins have sandboxing, permissions, and lifecycles; and whether data contracts have versioning, compatibility, and clear ownership. Extensibility must be proven through real behavior, documentation, tests, and operability.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish extensibility from customization, configurability, and integration coverage.
2. Evaluate APIs for coverage, consistency, versioning, security, and operability.
3. Evaluate plugin architectures, extension points, sandboxes, and permission models.
4. Design data contracts for entities, events, and workflow state.
5. Verify schema evolution, backward/forward compatibility, and consumer-driven contracts.
6. Define ownership, governance, and lifecycles for APIs/plugins/schemas.
7. Design a PoC demonstrating extensibility without forking the core.
8. Compare trade-offs among extensibility, complexity, security, and TCO.

## 2. Distinguishing extensibility from closely related concepts

These concepts are related yet measure different capabilities.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Configurability** | Changing behavior through supported configuration | Selecting fields, forms, or policy thresholds |
| **Customization** | Tailoring experience/behavior for the organization | Changing themes, labels, navigation, or workflow rules |
| **Integration** | Connecting and exchanging with other systems | Syncing repositories and deployment status |
| **Extensibility** | Adding capabilities via supported extension boundaries | Adding a database provisioning plugin or custom catalog processor |
| **Forking** | Copying and directly modifying the codebase | Maintaining a separate portal version |

A solution with extensive configuration but no extension API may fit simple needs yet struggle to support new use cases. A solution allowing arbitrary edits via forking may seem flexible while driving up upgrade and security maintenance costs.

### 2.1. Extensibility is not "can be modified in code"

Most software can be modified if you have source code or runtime access. What must be evaluated is whether the vendor/maintainer publishes extension points, contracts, compatibility policies, permission boundaries, and a support model. A change relying on unsupported internal APIs can break in the next upgrade.

### 2.2. Extensibility must serve use cases

Do not score high solely because an SDK or marketplace exists. Identify what types of capabilities the organization needs to add:

- Connector to an internal system.
- Custom action in the service catalog.
- Runtime-specific template processor.
- Policy evaluator.
- Workflow step or approval.
- Developer-facing UI component.
- Data ingestion processor.
- Event consumer/publisher.

Without a use case, a complex extension framework may only add attack surface and maintenance burden.

## 3. Start from capabilities that need extending

Before inspecting APIs or plugins, identify where the platform is expected to evolve. A capability map helps avoid evaluating a generic extension framework in the abstract.

### 3.1. IDP extension domains

| Domain | Extension example | User/owner |
| --- | --- | --- |
| Catalog | Entity type, relation, processor, action | Catalog/platform team |
| Template | Parameter, generator, validation, hook | Golden path owner |
| Workflow | Step, trigger, approval, compensation | Platform engineering |
| Provisioning | Resource provider, module, controller | Cloud/platform team |
| Identity | Group mapping, workload identity resolver | IAM/security |
| Policy | Rule, evaluator, policy bundle | Security/governance |
| Observability | Metadata enricher, dashboard/alert action | SRE |
| Portal UX | Page, card, form, navigation component | Developer experience |
| Analytics | Event processor, metric definition | Platform product/data |
| Lifecycle | Rotation, upgrade, decommission action | Service/platform owner |

### 3.2. Capability ownership

For each extension domain, record:

- Who requests and who uses it?
- Who develops and reviews it?
- Who approves permissions?
- Who operates and is on-call?
- Who handles upstream API changes?
- Who decides deprecation?

Plugins may be written by application teams, yet platform/security still need policy controls before installing them into production.

### 3.3. Prioritizing by value

Evaluate extension requests by:

- Frequency and number of teams affected.
- Outcome improvement in the journey.
- Degree of difference from built-in capabilities.
- Risk/security impact.
- Development and maintenance costs.
- Reusability across multiple golden paths.

A connector serving a one-time migration may belong in a short-lived script/workflow rather than becoming a core plugin.

## 4. Designing the API surface for an IDP

APIs are the contract by which portals, CLIs, automation, plugins, and external systems interact with the platform. Good APIs require consistency, versioning, authorization, clear error semantics, and lifecycle management.

### 4.1. API classification

- **Public platform API:** used by authorized developers and automation.
- **Admin API:** manages templates, plugins, policies, and platform configuration.
- **Internal service API:** communication between services inside the control plane.
- **Provider adapter API:** abstraction toward cloud, SCM, CI/CD, IAM, or observability.
- **Webhook/event API:** receives or emits lifecycle events.
- **Extension SDK/API:** interfaces dedicated to plugins.

Not every API needs to be public. Internal APIs can evolve faster yet still require contract tests and ownership.

### 4.2. Domain-resource-oriented APIs

Example resource model:

- Services.
- Components.
- Environments.
- Templates.
- Operations.
- Resources.
- Policies.
- Plugins.
- Events.

Endpoint names are only the surface. Lifecycle, state transitions, authorization, and data ownership must be defined for each resource.

### 4.3. Task-oriented API design

Developers may need to:

1. Find a suitable template.
2. Create a service from a template.
3. Track provisioning operations.
4. View environment/deployment status.
5. Request secret or certificate rotation.
6. Decommission a service.

APIs should reflect these domain actions instead of forcing clients to call a sequence of internal endpoints without an orchestration contract.

### 4.4. Asynchronous service creation API example

~~~http
POST /api/v1/services
Authorization: Bearer <access-token>
Idempotency-Key: 9c6e2c1f-...
Content-Type: application/json

{
  "name": "orders-api",
  "templateRef": "web-service@3.2",
  "owner": "team-orders",
  "environment": "staging"
}
~~~

The response can be 202 Accepted with an operation reference. The client tracks the operation until the workflow completes. Do not return secret values in the response; return only binding/resource references.

~~~json
{
  "serviceId": "svc-1042",
  "operationId": "op-8821",
  "status": "accepted",
  "statusUrl": "/api/v1/operations/op-8821"
}
~~~

This example illustrates a contract, not an existing API in a specific product.

## 5. Evaluating API coverage and consistency

An API may exist yet fail to cover the journey or have inconsistent semantics across resources.

### 5.1. Coverage

Verify the API supports lifecycle actions:

- Discover/list/get.
- Create/provision.
- Update/configure.
- Validate/preview.
- Approve/reject.
- Retry/cancel.
- Rotate/revoke.
- Decommission/delete.
- Export/import.
- Audit/history.

### 5.2. Consistency

Evaluate:

- Consistent naming and resource model.
- Pagination/filter/sort conventions.
- Error schemas and status codes.
- Authentication/authorization model.
- Idempotency and concurrency semantics.
- Timestamp, identifier, and correlation formats.
- Async operation model.
- API versioning and deprecation.

### 5.3. API usability

An API can be complete yet hard to use if it requires many round trips, lacks clear documentation, or provides error messages without next actions. Check:

- Whether OpenAPI/schemas stay updated with implementation.
- Whether maintained examples and SDKs exist.
- Whether a sandbox/test environment exists.
- Whether an appropriate CLI or generated client exists.
- Whether errors indicate fields, policies, and operation references.
- Whether tasks can be performed without calling undocumented endpoints.

### 5.4. API maturity

| Level | Characteristics |
| --- | --- |
| 1 — Experimental | Endpoints change freely, minimal contracts/tests |
| 2 — Documented | Has documentation and schema, yet compatibility is unclear |
| 3 — Supported | Has versioning, auth, error model, and support owner |
| 4 — Mature | Has contract tests, deprecation policy, telemetry, and SDK |
| 5 — Governed | Has lifecycle, SLO, security review, change notices, and migration process |

This is a reference rubric. Adjust based on API criticality and adoption.

## 6. API versioning and compatibility

APIs are long-term contracts. Incompatible changes can break CLIs, plugins, workflows, and automation across many teams.

### 6.1. Semantic versioning and API versions

Semantic versioning of an SDK/package and the version of an API endpoint do not have to match. Define:

- API major version or version in path/header.
- Backward-compatible additions.
- Breaking changes.
- Deprecation period.
- Sunset date.
- Migration guide.
- Support window per version.

### 6.2. Typically compatible changes

Usually compatible if:

- Adding optional fields.
- Adding new endpoints.
- Adding enum values when clients handle unknown values properly.
- Expanding responses without breaking strict client parsers.
- Adding filters without altering old semantics.

However, adding fields can still break clients if generated clients or parsers disallow unknown properties.

### 6.3. Potentially breaking changes

- Removing or renaming fields.
- Changing field types/formats.
- Changing field meaning without renaming.
- Changing authorization requirements.
- Changing state transitions or error semantics.
- Narrowing enum values.
- Changing pagination ordering.
- Changing default behavior or timeout semantics.

### 6.4. Expand-and-contract migration

A safe way to make changes:

1. Add the new field/endpoint while keeping the old field.
2. Have the producer write both or map compatibly.
3. Migrate consumers to the new field.
4. Monitor usage of the old field.
5. Announce deprecation and deadline.
6. Remove the old field after consumers have migrated.

Do not overlook external consumers or plugins maintained by other teams.

### 6.5. Deprecation policy

The policy should specify:

- How deprecation is marked.
- Advance notice window.
- Consumer inventory and usage telemetry.
- Migration guides and support.
- Exception process.
- Sunset enforcement.
- Accountable owner.

Do not deprecate an API with just a single line in release notes if the platform has many production consumers.

## 7. API security and authorization

IDP APIs can provision resources, issue identities, alter policies, and delete services. Security must be enforced at the API boundary and downstream providers.

### 7.1. Authentication

- OIDC/OAuth2 or enterprise identity.
- Service-to-service identity.
- Workload identity federation.
- mTLS where appropriate.
- Token audience and issuer validation.
- Token lifetime, refresh, and revocation.

### 7.2. Authorization

Control by:

- Actor/user/group.
- Service/team ownership.
- Environment.
- Resource/action.
- Tenant/account/project.
- Risk/criticality.
- Approval state.

Simple RBAC may suffice for some use cases; ABAC or policy-as-code is useful when permissions depend on service/environment/resource context.

### 7.3. Delegation and confused deputy

If the platform uses broad permissions to execute requests on behalf of developers, ensure the platform cannot be abused to access out-of-scope resources. Propagate actor, target, purpose, and authorization decision to provider actions; avoid checking only whether the user has permission to open the portal.

### 7.4. API abuse controls

- Rate limits by actor/team/tenant.
- Quotas for create/provision operations.
- Request size and validation.
- Replay protection/idempotency.
- Input allowlists and schema validation.
- Audits for privileged actions.
- Network boundaries and egress restrictions.

### 7.5. Secrets in APIs

- Do not accept secrets via query strings.
- Do not log sensitive tokens/headers/bodies.
- Do not echo secrets in errors.
- Prefer secret references or secure handoffs.
- Limit responses and permissions.
- Redact traces and workflow outputs.

### 7.6. API threat tests

Test:

- A Team A user cannot access a Team B service.
- A developer cannot provision production without approval.
- A plugin token cannot call admin APIs.
- Replayed requests do not create duplicate resources.
- Tokens with wrong audience/issuer are rejected.
- The API does not leak out-of-scope resource existence if required by policy.

## 8. Async APIs, operations, and workflow lifecycle

Provisioning and lifecycle actions often outlast a single HTTP request. APIs must represent durable operations instead of holding connections open or returning success prematurely.

### 8.1. Operation resource

An operation should include:

- Operation ID.
- Target service/resource and generation.
- Actor/requester.
- Requested action.
- Current state/phase.
- Created/updated timestamps.
- Correlation ID.
- Error/reason code.
- Evidence/provider references.

Must not contain secret values or raw provider responses.

### 8.2. State model

Example:

accepted → validating → waiting_approval → running → succeeded

Failure states may include:

rejected, failed, cancelled, partial, reconciling.

State transitions must be defined; clients should not infer succeeded merely because a request was accepted.

### 8.3. Idempotency

Clients may retry after timeouts and resend already-succeeded requests. Idempotency keys help servers identify duplicate requests, yet require:

- Scoping by actor/operation.
- Appropriate TTL and persistence.
- Payload mismatch behavior.
- Result returned for duplicate requests.
- Preventing key reuse for a different target.

### 8.4. Cancellation and compensation

Cancelling does not imply all actions have been rolled back. The API must represent:

- Cancellation accepted/requested.
- Completed steps.
- Partially created resources.
- Compensation in progress.
- Cleanup still pending.
- Final state and residual risk.

### 8.5. Pagination, filtering, and bulk operations

For large catalogs/APIs, evaluate cursor pagination, stable sorting, filter semantics, and rate limits. Bulk operations require partial results, per-item status, and idempotency; do not return a single success boolean for hundreds of resources.

## 9. API documentation, SDKs, and developer experience

Extensibility is only useful when developers and platform engineers can learn, use, and debug the API.

### 9.1. Documentation

- OpenAPI or equivalent schema.
- Authentication/authorization guide.
- Quickstarts and end-to-end examples.
- Error catalog.
- Version/deprecation policy.
- Rate limit and retry guidance.
- Sandbox/test fixtures.
- Security constraints.

### 9.2. SDKs and CLI

Evaluate:

- Supported languages.
- Generated vs hand-maintained.
- Version compatibility.
- Retry/timeout defaults.
- Token handling and credential storage.
- Error typing.
- Test coverage.
- Release cadence and support.

SDKs do not replace the API contract; verify the SDK accurately reflects API schemas and security behavior.

### 9.3. Developer portal API explorer

An API explorer needs to:

- Use narrow-scoped test identities.
- Hide tokens and sensitive headers.
- Not send destructive requests by default.
- Clearly display schema/version.
- Provide sample payloads and responses.
- Prevent accidental test runs against production.

### 9.4. Measuring API experience

Measure:

- Time to first successful API call.
- Task completion rate.
- Error rate by endpoint/client version.
- Retry/timeout rate.
- SDK adoption/version distribution.
- Support requests by API.
- Consumer migration completion.

Do not log sensitive payloads to generate analytics.

## 10. Plugin architecture and extension points

Plugins enable adding capabilities without altering core releases. A good plugin framework must define interfaces, runtime, permissions, lifecycle, compatibility, and support. Allowing arbitrary code to load into the main process can increase blast radius.

### 10.1. Common plugin types

- **Catalog plugin:** entity provider, processor, relation resolver, action.
- **Template plugin:** generator, validator, parameter resolver, post-generation hook.
- **Workflow plugin:** step, trigger, approval handler, compensation.
- **Provisioning plugin:** provider adapter or resource controller.
- **Policy plugin:** policy evaluator, rule bundle, or external decision point.
- **Portal plugin:** page, card, form, navigation, or frontend component.
- **Event plugin:** event publisher, subscriber, or transformation.
- **Analytics plugin:** event enrichment, aggregation, or metric exporter.

Not every plugin type needs to run in the same runtime. UI plugins, privileged backend plugins, and asynchronous event processors have different threat models.

### 10.2. Supported extension points

Evaluate:

- Are interfaces published and versioned?
- Are SDKs, examples, and test harnesses available?
- Are contracts/schemas clear?
- Can plugins be developed independently of core?
- Are permissions and resource access restricted?
- Can plugins be disabled/rolled back without full platform downtime?
- Is there a compatibility matrix between plugins and core?

### 10.3. Plugin registry

A registry should store:

- Plugin ID/name/version.
- Publisher/owner.
- Supported platform versions.
- Manifest and permission declarations.
- Artifact digest/signature.
- Source repository and release.
- Security scan/approval status.
- Runtime requirements.
- Support/lifecycle state.

The registry should not merely be a binary download location; it needs provenance and governance.

### 10.4. Sample manifest

~~~yaml
apiVersion: platform.example/v1
kind: Plugin
metadata:
  name: database-provisioner
  version: 2.1.0
  owner: platform-database-team
spec:
  type: workflow-step
  entrypoint: provision
  compatibility:
    platform: ">=3.4 <4.0"
  permissions:
    - resource: database.requests
      actions: [create, read]
  network:
    egress:
      - database-control-api.internal
  secrets:
    references:
      - database-provider-identity
~~~

This is an illustrative manifest. Real permission and runtime schemas must be defined and validated by the platform.

## 11. Plugin isolation, sandboxing, and permission models

Plugins can execute code in environments with permissions to call APIs, read metadata, or access the network. Blast radius must be bounded, and plugins written by internal teams should not be implicitly trusted.

### 11.1. Runtime isolation

Common models:

- In-process plugin: easy to call core APIs, yet weak isolation.
- Separate process: isolates crash/resource boundaries, still needs auth and OS isolation.
- Containerized plugin: can restrict filesystem, network, and resources.
- Serverless/remote plugin: isolates deployment, yet increases network/auth boundaries.
- Declarative extension: restricted to configuration or bounded expressions, reducing arbitrary code.

No model is automatically secure. Evaluate actual sandboxing, runtime privileges, and communication paths.

### 11.2. Least privilege

- Declare permissions prior to installation.
- Scope by resource/team/environment.
- Separate read and write.
- Do not grant admin by default.
- Restrict network egress.
- Do not mount host filesystems or container sockets unless required.
- Do not share platform master credentials.
- Allow revoking plugin identity independently.

### 11.3. Resource quotas

Restrict:

- CPU/memory.
- Execution time.
- Concurrency.
- Queue depth.
- API calls and rates.
- Output size.
- Storage/log volume.

A looping plugin or heavy data processor must not starve the entire portal/workflow engine.

### 11.4. Secrets and credentials for plugins

- Use workload identity or dedicated credentials per plugin.
- Grant only necessary secret references.
- Secret values do not enter manifests, logs, or plugin metadata.
- Credentials have TTL/rotation/revocation.
- Separate plugin identity from requester identity.
- Audit secret access.

### 11.5. Network egress

Plugins can exfiltrate data if given unrestricted internet access. Evaluate:

- Destination allowlists.
- DNS/HTTP proxy policies.
- TLS verification.
- Egress logs.
- Private endpoints.
- Data classification.
- Restrictions on metadata and secret stores.

### 11.6. UI plugins and backend plugins

UI plugins run in the browser, able to read displayed data and invoke actions via API. Backend plugins may hold provider or network privileges. Do not use the same permission model for both; separate token audiences, scopes, and trust boundaries.

## 12. Plugin lifecycle and compatibility

Plugins need a software product lifecycle: development, review, release, upgrade, deprecation, and retirement.

### 12.1. Lifecycle stages

~~~mermaid
stateDiagram-v2
    [*] --> proposed
    proposed --> reviewed
    reviewed --> approved
    approved --> installed
    installed --> active
    active --> upgrading
    upgrading --> active
    active --> deprecated
    deprecated --> retired
    active --> disabled
    disabled --> active
    retired --> [*]
~~~

### 12.2. Compatibility matrix

Each plugin release should specify:

- Platform core versions.
- API/SDK versions.
- Data contract versions.
- Runtime/OS/container requirements.
- Required permissions.
- External provider API versions.
- Migration/rollback notes.

### 12.3. Upgrade strategy

- Pin versions rather than pulling latest automatically.
- Test plugins in staging/canary.
- Check permission changes.
- Check schema migrations.
- Keep rollback artifacts.
- Monitor errors/resource consumption post-upgrade.
- Schedule maintenance windows if a plugin impacts production workflows.

### 12.4. Deprecation and retirement

Notify owners, consumers, support window, and retirement date. Identify:

- Which plugins are installed and at which versions.
- Which workflows/templates depend on them.
- What data/resources the plugin owns.
- Replacement path.
- How in-flight operations are handled.
- How plugin credentials are revoked.

### 12.5. Do not leave plugins orphaned

Production plugins must have an owner, repository, build pipeline, security contact, and on-call/support path. If an owner leaves the organization, transfer ownership or disable the plugin per process.

## 13. Plugin supply chain and trust

Plugins expand the supply chain surface. A malicious or hijacked package can impact every team using the extension.

### 13.1. Provenance

Verify:

- Source repository and maintainers.
- Build pipeline and artifact origin.
- Signed artifacts/digests.
- Dependency inventory/SBOM.
- Release tags and immutable versions.
- Vulnerability scans.
- Licenses and provenance.

### 13.2. Review and approval

Before installing a plugin:

- Review source/manifest and permissions.
- Identify data access/network egress.
- Check dependencies and vulnerabilities.
- Run appropriate static/dynamic tests.
- Verify compatibility and performance.
- Have an owner and rollback plan.
- Approve based on risk/criticality.

### 13.3. Plugin marketplace

A marketplace needs:

- Publisher identity.
- Verified/approved status.
- Version history.
- Permissions summary.
- Compatibility information.
- Security advisories.
- Install/update/disable controls.
- Deprecation notices.

Download counts or ratings are not proof that a plugin is secure.

### 13.4. Plugin signing and verification

The platform may require signatures or a trusted registry. Check signers, certificate chains, artifact digests, timestamps, and revocation. Signatures prove provenance/integrity within a trust model; they do not prove code is free of vulnerabilities.

### 13.5. Emergency disable

Platform operators need the ability to disable a compromised plugin, revoke plugin identity, and halt dependent workflows. Understand the impact on in-flight operations and provide fallbacks.

## 14. Data contracts in an IDP

A data contract is a verifiable agreement between producer and consumer covering schema, meaning, validation, ownership, security, compatibility, and delivery behavior. Contracts allow components to evolve independently without breaking each other's data or workflows.

### 14.1. What a contract covers

- Schema/field names and types.
- Meaning/semantics and allowed values.
- Required/optional/null behavior.
- Identifier and reference semantics.
- Validation constraints.
- Producer/consumer ownership.
- Versioning and compatibility.
- Security/classification.
- Delivery, ordering, and retry behavior if event-based.
- Retention and deletion semantics.

### 14.2. Entity contracts and event contracts

**Entity contracts** describe data that exists and is queried—such as Service, Component, Environment, Resource, and Owner.

**Event contracts** describe something that happened—such as ServiceCreated, ProvisioningCompleted, DeploymentFailed, or CredentialRotated.

Avoid using events as full entity dumps if consumers only need a subset of data. Events must define minimal payloads, references, and schema versions.

### 14.3. Data contracts are more than JSON Schema

JSON Schema/Protobuf/Avro can describe structure, yet cannot express:

- Owner and source of truth.
- Who may modify which fields.
- Valid state transitions.
- Data classification.
- Freshness and delivery guarantees.
- Retention/deletion.
- Consumer compatibility expectations.

### 14.4. Contract ownership

Each contract needs:

- Producer owner.
- Consumer list or discovery mechanism.
- Schema steward.
- Version/deprecation policy.
- Review/approval process.
- Test suite.
- Incident/support contact.

## 15. Designing a canonical data model for the service catalog

Catalogs often aggregate data from source control, cloud, CI/CD, observability, and CMDBs. A canonical model needs to be stable enough without erasing source-specific semantics.

### 15.1. Core entities

- **Service:** unit with an owner and lifecycle.
- **Component:** deployable or logical unit.
- **Team/Owner:** accountable group.
- **Environment:** deployment boundary.
- **Resource:** provider-managed resource.
- **Dependency:** dependency relationship.
- **Deployment:** a release or runtime state.
- **CredentialBinding:** reference to a secret/identity/certificate.
- **Operation:** lifecycle workflow.
- **PolicyDecision:** policy evaluation result.

### 15.2. Relationships

Examples:

- Team owns Service.
- Service contains Component.
- Component deployedTo Environment.
- Service dependsOn Database.
- Deployment targets Component.
- CredentialBinding usedBy Workload.
- Operation changes Resource.

Relationships need source/provenance and may include confidence/freshness.

### 15.3. Identifier strategy

- Use internal immutable IDs for entities.
- Store source-system references and namespaces.
- Do not use display names as primary keys.
- Handle renames and ownership transfers.
- Prevent collisions across cloud accounts/regions.
- Keep tombstones when entities are deleted if needed for audit.

### 15.4. Source of truth

Each field should have a single official write owner or clear merge rules. For example:

| Field | Possible source |
| --- | --- |
| Repository URL | Source control |
| Deployment status | CD/GitOps platform |
| Cloud resource state | Cloud provider/IaC controller |
| Secret value | Secret manager |
| Workload identity | Identity provider/cluster |
| Service owner | Catalog or approved ownership registry |
| Runtime telemetry | Observability platform |

The catalog may index or cache data, yet must preserve provenance and freshness to avoid turning stale copies into truth.

### 15.5. Unknown and stale values

Distinguish unknown, not applicable, not reported, and stale states. Do not use blank values for all cases. Consumers need to know whether data is missing because the source lacks support, synchronization failed, or the field does not apply.

## 16. Schema design and schema evolution

Schemas must represent current data while permitting growth. An overly rigid schema turns every change into a major migration; an overly loose schema makes it difficult for consumers to understand and validate.

### 16.1. Field design

For each field, define:

- Name and stable identifier.
- Type, format, and unit.
- Required/optional.
- What nullable or absent means.
- Default value if any.
- Allowed values/range.
- Owner and source.
- Classification/sensitivity.
- Update frequency and retention.

For instance, a `createdAt` field needs standardized timezone and format; a `cost` field needs currency/unit; a `status` field needs enum semantics and state transitions.

### 16.2. Optional, nullable, and absent

These three states are not identical:

- **Absent:** the producer did not send the field.
- **Null:** the producer explicitly indicates no value or an undefined value per contract.
- **Value:** concrete data exists.

Consumers need clear semantics to avoid silently filling wrong defaults. When adding new fields, optional is typically less breaking than required, though parsers and generated clients must still be verified.

### 16.3. Enum evolution

Consumers should handle unknown values safely. Do not assume an enum contains only the current set of values. For critical state machines, unknown states should display safely and never trigger destructive actions.

### 16.4. Schema versioning

Schemas can be versioned independently from API versions:

- Schema version for payloads/events.
- API version for endpoint behavior.
- Plugin version for artifacts/runtimes.
- Catalog model version for entity semantics.

Do not force a single version number across every contract if they have different lifecycles.

### 16.5. Compatibility modes

- **Backward compatibility:** old consumers can read new data.
- **Forward compatibility:** new consumers can process old data.
- **Full compatibility:** both directions are guaranteed within defined bounds.
- **Breaking change:** consumers must change to keep working.

Define compatibility clearly by reader/writer and serialization format; do not use terms without tests.

## 17. Data contracts for events and messages

Events allow systems to react to changes without continuous polling. However, event contracts must specify semantics, ordering, duplicate handling, and replay.

### 17.1. Event envelope

An event envelope may look like:

~~~json
{
  "eventId": "evt-7712",
  "eventType": "platform.service.created",
  "schemaVersion": "1.2",
  "occurredAt": "2026-11-01T10:15:00Z",
  "producer": "service-provisioner",
  "subject": "service/svc-1042",
  "correlationId": "op-8821",
  "data": {
    "serviceId": "svc-1042",
    "owner": "team-orders",
    "environment": "staging"
  }
}
~~~

This is an illustrative example. Do not place tokens, secrets, private keys, or raw provider responses into events.

### 17.2. Event semantics

Define:

- Whether the event expresses a fact that occurred or a command to execute.
- Event time vs processing time.
- Producer and subject.
- Ordering scope.
- Duplicate behavior.
- Delivery guarantee.
- Replay/recovery behavior.
- Retention and privacy.

Do not name an event like a command if it describes a fact. For example, ServiceCreated differs from CreateService.

### 17.3. At-least-once and idempotent consumers

If a broker delivers events at least once, consumers may receive duplicates. Consumers should use event IDs or business keys to guard against duplicate processing. Do not assume end-to-end exactly-once if downstream systems lack shared transactions.

### 17.4. Ordering and out-of-order events

Events may arrive out of order due to retries, partitions, or network delays. Consumers should:

- Use sequences/versions when needed.
- Check current entity state before applying transitions.
- Ignore older events per rules.
- Reconcile from the source of truth when gaps are detected.
- Never execute destructive actions from stale events.

### 17.5. Replay and schema evolution

Replaying old events into new consumers is an important test. Ensure old schemas remain readable or have migrations/adapters. Event retention and replay windows must align with data policies.

## 18. Data contracts for workflows and state transitions

IDP workflows often span multiple services. Contracts must describe the state machine and ownership, not just payloads.

### 18.1. State machine contract

For example, operations may transition:

~~~mermaid
stateDiagram-v2
    [*] --> accepted
    accepted --> validating
    validating --> waiting_approval
    validating --> running
    waiting_approval --> running
    running --> succeeded
    running --> failed
    running --> partial
    failed --> retrying
    partial --> reconciling
    retrying --> running
    reconciling --> succeeded
    reconciling --> failed
~~~

The contract must specify who may transition states, which transitions are valid, and which events are emitted.

### 18.2. Operation data

Should include:

- Operation ID and type.
- Target ID/generation.
- Actor/requester and approval reference.
- State/phase.
- Step status and retry count.
- Correlation/causation IDs.
- Resource/provider references.
- Error code and remediation hint.
- Evidence reference.

Do not store credential values in workflow state.

### 18.3. State ownership

One component must own operation state. Other components can cache or display it, yet must never alter the authoritative state directly. If the catalog displays workflow status, it should obtain it from the workflow service or an event projection with provenance.

### 18.4. Compensation contract

For each step with side effects, record:

- Side effect and resource owner.
- Compensation action.
- Whether rollback is possible or only forward-recovery.
- Timeout/unknown state handling.
- Idempotency key.
- Evidence when cleanup completes.

### 18.5. Lifecycle events

Events should reflect real transitions, such as ProvisioningRequested, ProvisioningStarted, ResourceCreated, ProvisioningPartiallyFailed, and ProvisioningCompleted. Do not emit a Completed event simply because the workflow called the provider API without verifying state.

## 19. Contract testing and compatibility testing

Contract testing verifies that producers and consumers share the same understanding of a contract. It reduces the risk of integration bugs only surfacing during end-to-end deployment.

### 19.1. Test layers

- Schema validation.
- Provider contract tests.
- Consumer-driven contract tests.
- API compatibility tests.
- Event compatibility tests.
- Plugin SDK conformance tests.
- Workflow state transition tests.
- Security/authorization tests.
- Performance and load tests.

### 19.2. Consumer-driven contracts

Consumers describe the subset of the contract they actually use. Producers run tests to ensure changes do not break registered consumers. This is useful when an API is used by multiple plugins, CLIs, and teams.

### 19.3. Provider verification

Producers must prove:

- Responses/events match schemas.
- Required semantics are preserved.
- Error mapping is stable.
- Authorization is enforced.
- Compatibility with supported consumer versions.

### 19.4. Negative contract tests

Verify:

- Missing required fields.
- Invalid enums.
- Non-existent references.
- Callers lacking permissions.
- Duplicate or out-of-order events.
- Unsupported schema versions.
- Oversized payloads.
- Retried requests reusing the same idempotency key with a different payload.

### 19.5. Testing in CI

CI should:

- Validate schemas.
- Run provider/consumer contracts.
- Check for breaking changes.
- Build and sign plugin artifacts.
- Scan dependencies.
- Check manifest permissions.
- Test migration/rollback.
- Publish compatibility reports.

Do not test plugins solely in a developer's local environment; verify against representative platform versions and provider sandboxes.

## 20. Governance for APIs, plugins, and data contracts

Extensibility needs clear governance to avoid ad-hoc plugins, schema drift, and ownerless APIs.

### 20.1. API governance

- API owner and lifecycle.
- Naming/resource conventions.
- Authentication/authorization baseline.
- Versioning/deprecation.
- OpenAPI validation.
- Error and pagination standards.
- Rate limits/SLOs.
- Security reviews.

### 20.2. Plugin governance

- Plugin publisher/owner.
- Allowlist/registry.
- Manifest/permission review.
- Artifact signing and scanning.
- Compatibility matrix.
- Runtime sandbox.
- Upgrade/deprecation/retirement.
- Emergency disable.

### 20.3. Data contract governance

- Producer/consumer ownership.
- Schema registry or catalog.
- Versioning rules.
- Compatibility checks.
- Data classification.
- Retention/deletion.
- Change reviews.
- Consumer notifications.

### 20.4. Lightweight governance

You do not need a committee approving every single change. Tier it:

- Low risk: backward-compatible optional field, automated checks.
- Medium risk: new plugin permission or event schema addition, owner review.
- High risk: breaking API, cross-tenant permission, destructive lifecycle change, security approval.

The goal is reducing risk without slowing down safe changes.

### 20.5. Exception process

Exceptions require:

- Unmet requirement.
- Rationale and scope.
- Owner and approver.
- Risk/impact.
- Expiry/review date.
- Mitigation and exit plan.

Do not leave plugins or APIs in an unsupported state indefinitely simply because no retirement date exists.

## 21. Integration extensibility and adapter patterns

IDPs often have to connect systems with differing APIs, auth models, and lifecycles. An adapter layer keeps the domain API stable while provider integrations change.

### 21.1. Adapter responsibilities

An adapter should:

- Map the canonical model to the provider model.
- Authenticate with a dedicated scoped identity.
- Validate inputs and policy context.
- Call the provider API.
- Normalize results/errors.
- Handle pagination/rate limits.
- Support retries/idempotency per provider semantics.
- Record correlation and audit metadata.
- Reconcile state after timeouts.

### 21.2. Do not hide important differences

Abstraction helps when providers share similar semantics. If a cloud provider has a substantially different lifecycle or permission model, express capability-specific behavior instead of forcing it into a generic abstraction that loses information.

### 21.3. Adapter contract

Each adapter must define:

- Supported operations.
- Provider API/version.
- Auth/permission requirements.
- Input/output schemas.
- Error mapping.
- Rate limits.
- Idempotency support.
- Reconciliation behavior.
- Test environment.
- Owner and support.

### 21.4. Connector health and circuit breakers

Monitor latency, error rates, throttling, authentication failures, and provider availability. Circuit breakers can prevent one failing provider from exhausting worker pools. However, distinguish provider outages from invalid requests; do not infinitely retry authorization errors.

### 21.5. Connector versioning

Version adapters independently of platform core. Maintain a compatibility matrix across adapters, provider APIs, plugin SDKs, and domain contracts. When a provider deprecates an API, the adapter owner needs a migration plan and consumer notice if semantics change.

## 22. Extensibility of templates and golden paths

Templates are a critical extension point because they generate service code, configuration, and workflows. Template engines need extensibility while protecting outputs from drift and insecure defaults.

### 22.1. Template contract

Define:

- Template ID and version.
- Supported service archetypes/runtimes.
- Input parameters and validation.
- Generated files/metadata.
- Hooks and external calls.
- Required permissions.
- Output schema and ownership.
- Compatibility with platform/toolchain.
- Upgrade/deprecation path.

### 22.2. Template composition

Templates can invoke reusable fragments:

- Language/runtime starters.
- Observability defaults.
- Security configuration.
- CI/CD workflows.
- Infrastructure modules.
- Documentation/runbooks.

Composition reduces duplication, yet versions must be pinned and dependency graphs checked so a single fragment change does not break dozens of templates.

### 22.3. Template hooks

Hooks may run validation or call other services. Evaluate:

- Where does the hook run and under what identity?
- What inputs are passed?
- What outputs are stored?
- Are there timeouts/quotas?
- Can it be retried safely?
- Does it access secrets or the network?
- Is there log redaction?

### 22.4. Generated code lifecycle

Creating a repository from a template is only the beginning. Support:

- Template version metadata inside the repo.
- Update/migration guidance.
- Conflict handling when developers have modified generated files.
- Deprecation notifications.
- Supported version matrix.
- Security patch propagation.

### 22.5. Evaluating through real changes

A PoC should test adding a new template, updating a shared fragment, and migrating an older service. Measure effort, risk, conflict rates, and rollback ability; do not just check whether a wizard creates a repo.

## 23. Extensibility of policy and governance

Policy is a sensitive extension domain because changes can affect access permissions or block provisioning.

### 23.1. Policy extension points

- Rule/policy bundles.
- Input attribute providers.
- External policy decision services.
- Admission/validation hooks.
- Exception workflows.
- Policy result renderers.
- Audit/evidence exporters.

### 23.2. Policy contract

A policy decision must specify:

- Subject/actor.
- Action.
- Resource/target.
- Context/environment.
- Policy version.
- Decision: allow/deny/require approval.
- Reason code.
- Obligations/constraints.
- Evaluation timestamp.

### 23.3. Fail-open and fail-closed

No single choice applies to every policy. For security-critical policies, inability to evaluate may require fail-closed; for non-critical metadata enrichment, processing might continue while marking pending. Classify risk and define behavior when the policy service is unavailable.

### 23.4. Policy rollout

- Unit tests and simulation.
- Shadow evaluation.
- Canary by team/environment.
- Observe deny/exception rates.
- Rollback bundle versions.
- Audit policy decisions.

### 23.5. Policy plugin security

Policy plugins must not elevate their own privileges or alter decisions outside the contract. Control publishers, permissions, versions, timeouts, and deterministic behavior where required.

## 24. Observability and operability of the extension ecosystem

With many plugins, adapters, and consumers, the platform must be able to pinpoint which component caused a failure and who owns it.

### 24.1. Metadata per extension

- Extension ID/version.
- Owner/team.
- Platform/API compatibility.
- Environment.
- Operation/correlation ID.
- Permission profile.
- Dependency versions.
- Release/build reference.

### 24.2. Metrics

- Plugin invocation count/error/latency.
- API request rate/error/latency.
- Workflow duration and queue age.
- Adapter throttling/provider errors.
- Contract test pass/fail.
- Deprecated API usage.
- Plugin version distribution.
- Schema validation failures.

### 24.3. Logs and traces

Logs/traces should carry correlation ID, extension ID, operation ID, and reason code. Do not log tokens, secret values, private keys, sensitive headers, or raw provider payloads. Redaction must happen before persistence.

### 24.4. Ownership and alerting

Alerts must route to the extension or integration owner. Sending a generic alert to the platform team for every plugin quickly turns into noise. Establish an escalation path if an owner does not respond.

### 24.5. Failure isolation

A failing plugin must not bring down the portal or workflow engine. Verify timeouts, circuit breakers, bulkheads, queue isolation, resource quotas, and graceful degradation.

## 25. Scoring model for extensibility

Extensibility should be scored on its ability to solve future use cases in a controlled manner, not simply by API/plugin count.

### 25.1. Criterion categories

| Category | Contents |
| --- | --- |
| API maturity | Coverage, consistency, versioning, docs, SDK |
| Plugin architecture | Extension points, isolation, permissions, lifecycle |
| Data contracts | Schema, ownership, evolution, compatibility |
| Integration model | Adapters, events, retries, reconciliation |
| Security | AuthN/AuthZ, sandbox, supply chain, audit |
| Developer experience | Learning curve, test harness, diagnostics |
| Operability | Metrics, logs, traces, support, upgrades |
| Governance | Registry, approvals, deprecation, ownership |

### 25.2. Scoring scale

| Score | Description |
| --- | --- |
| 1 | No supported extension path; requires modifying core/forking |
| 2 | Limited API/plugins; lacks contracts or lifecycle |
| 3 | Basic extension points and docs; some parts require custom work |
| 4 | Has versioning, isolation, tests, governance, and support |
| 5 | Mature ecosystem, compatibility automation, and operational evidence |

### 25.3. Mandatory gates

Do not let total scores offset serious gaps. Set mandatory gates such as:

- Appropriate API authentication/authorization.
- Plugins must not run with admin privileges by default.
- Extensions can be disabled/revoked.
- Secret values are not stored in metadata/events.
- Schema/version compatibility process exists.
- Privileged extension actions are audited.

### 25.4. Example weights

| Category | Weight |
| --- | ---: |
| API maturity | 20% |
| Plugin architecture | 20% |
| Data contracts | 20% |
| Integration model | 15% |
| Security | 10% |
| Operability/governance | 10% |
| Developer experience | 5% |
| **Total** | **100%** |

Weights must be adjusted according to consumer count, data sensitivity, and toolchain rate of change.

### 25.5. Evidence confidence

- **High:** contract/compatibility tests and independent PoC.
- **Medium:** reproducible demo or verified reference.
- **Low:** marketing materials, roadmaps, or unsupported endpoints.

A score of 5 with low evidence should not be treated as a proven capability.

## 26. Proof of Concept for APIs, plugins, and data contracts

The PoC must prove that a new extension can be added without modifying core, breaking existing consumers, or over-expanding privileges.

### 26.1. Selecting a representative use case

For example, adding a database provisioning plugin:

1. Plugin is registered and reviewed.
2. Manifest declares permissions and compatibility.
3. Platform verifies artifact/signature.
4. Plugin receives requests via the API contract.
5. Plugin invokes the provider using a scoped identity.
6. Operation state is updated via event/data contract.
7. Catalog receives the resource reference.
8. Decommission invokes plugin cleanup and verifies.

### 26.2. Testing APIs

- AuthN/AuthZ and tenant isolation.
- API version compatibility.
- Idempotency and duplicate requests.
- Async operation status.
- Error schemas and retries.
- Rate limiting.
- OpenAPI/SDK conformance.

### 26.3. Testing plugins

- Install/disable/upgrade/rollback.
- Permission enforcement.
- Sandbox and resource limits.
- Network egress restrictions.
- Plugin crashes/timeouts.
- Malicious/invalid manifests.
- Artifact signature/provenance.
- Secret redaction.

### 26.4. Testing data contracts

- Schema validation.
- Backward/forward compatibility.
- Unknown fields/enums.
- Duplicate/out-of-order events.
- Replaying old events.
- Producer/consumer contract tests.
- Migration/rollback.

### 26.5. Exit criteria

- Extension installs and runs through a supported extension point.
- No core modifications/forks required.
- Permissions are properly scoped.
- API/data contracts are validated.
- Failures do not impact the entire platform.
- Upgrade and rollback are proven.
- Owner, metrics, and runbook exist.
- Security review has no unaccepted blockers.

## 27. Scenario A: adding a connector for an internal system

### 27.1. Context

An organization has an internal database provisioning system without an existing IDP connector. Application teams want to self-request databases/schemas from the service catalog. The platform team is weighing modifying core workflows versus building a plugin/adapter.

### 27.2. Analysis

Determine:

- Supported domain actions are create, inspect, rotate credential, and decommission.
- The database control plane is the system of record for the resource.
- The IDP workflow owns operation state and approvals.
- The plugin uses its own workload identity rather than inheriting admin credentials from the requester.
- The catalog stores only resource references, owners, and status.

### 27.3. Extension contract

The plugin receives an authorized request containing service ID, environment, size/tier, and operation ID. The plugin calls the database API, returning a provider resource reference and normalized status. If the provider times out, the plugin queries status by operation/reference before retrying.

### 27.4. Testing

- Unauthorized users cannot create databases.
- The plugin only creates in authorized accounts/environments.
- Duplicate requests do not create a second database.
- Provider timeouts are reconciled.
- Secrets/passwords do not appear in plugin logs.
- Decommissioning does not delete shared databases.

### 27.5. Decision

If the plugin SDK and API are supported, using the extension point reduces core coupling. If it requires accessing the internal core database or calling undocumented APIs, re-evaluate boundaries before implementing.

## 28. Scenario B: changing catalog schema without breaking consumers

### 28.1. Context

The catalog currently uses an `owner` field of type string. The organization wants to transition to an owner reference containing team ID, contact, escalation, and source. Many plugins, dashboards, and automations read the old field.

### 28.2. Risk

Directly changing `owner` from a string to an object can break generated clients, filter queries, policy rules, and event consumers. Some consumers may be unknown or run only periodically.

### 28.3. Migration

1. Define the owner reference schema and semantics.
2. Add the new field as optional while keeping the old field.
3. Have producers write both using consistent mapping.
4. Migrate consumers to the new field.
5. Monitor old-field usage and contract tests.
6. Mark the old field deprecated and announce a deadline.
7. Remove it only after the consumer inventory meets criteria.

### 28.4. Testing

- Old consumers read new payloads.
- New consumers process old payloads.
- Absent/null fields have clear semantics.
- Event replay remains compatible.
- Policy evaluations use owner references accurately.
- Search/filters and dashboards do not break.

### 28.5. Completion criteria

No production consumers use the old field; schema migration and rollback are tested; catalog retains provenance; owner references are verified.

## 29. Scenario C: an over-privileged plugin

### 29.1. Context

A workflow plugin needs to create cloud resources. For a quick PoC, the platform granted the plugin a shared cloud admin credential. After the plugin was installed, security review found the plugin could read secrets and modify other teams' resources.

### 29.2. Analysis

The issue lies not only in plugin code, but in permission boundaries and the credential model. Even a signed or internally published plugin can contain bugs, compromised dependencies, or be abused.

### 29.3. Remediation

- Disable the plugin if containment is needed.
- Revoke the shared admin credential and review activity.
- Create a dedicated workload identity for the plugin.
- Scope by provider account/project/resource/action.
- Separate read/write and environment permissions.
- Block unnecessary network egress.
- Add resource quotas and execution timeouts.
- Re-verify manifest and audit.

### 29.4. Testing

- The plugin cannot read out-of-scope secret stores.
- The plugin cannot modify other teams' resources.
- The plugin cannot call admin APIs.
- Tokens/identities can be revoked independently.
- Plugin timeouts/crashes do not bring down the workflow engine.
- Upgrades do not automatically expand permissions.

## 30. Scenario D: event contracts and lagging consumers

### 30.1. Context

The workflow emits a `DeploymentCompleted` event so the catalog updates service status. An older consumer only understands event schema version 1. A newer consumer added an `environmentGeneration` field and handles event replay.

### 30.2. Risk

If the producer changes schemas without versioning or consumers fail on unknown fields, a deployment might succeed while the catalog fails to update. If events arrive duplicated/out-of-order, consumers could overwrite newer status with stale state.

### 30.3. Mitigation

- Version the event schema.
- Add optional fields while preserving old semantics.
- Consumers safely ignore unknown fields.
- Use sequences/versions to detect older events.
- Reconcile the catalog against the deployment system of record.
- Monitor consumer lag and schema validation failures.
- Run replay tests with historical events.

### 30.4. Completion criteria

Both old and new consumers process events within the support window; duplicate/out-of-order events cause no state regressions; the catalog can reconcile when events are missed.

## 31. Anti-patterns in extensibility

| Anti-pattern | Consequence | Correction |
| --- | --- | --- |
| Modifying core directly for every integration | Hard upgrades, increased coupling | Use supported extension points |
| Using undocumented internal APIs | Can break at any time | Contracts and support policies |
| Running plugins with admin credentials | Large blast radius | Per-plugin identity, least privilege |
| Unisolated in-process plugins | One extension crashes core | Sandboxing/process isolation |
| No plugin owner | Orphaned extensions | Ownership and support metadata |
| Marketplace without provenance checks | Supply chain risk | Signing, scanning, and review |
| Unversioned APIs | Consumers break on release | Versioning/deprecation policy |
| Directly adding required fields | Breaking schema change | Expand-and-contract |
| Events carrying full entities/secrets | Coupling and data exposure | Minimal payloads, references |
| Consumers assuming exactly-once events | Duplicate side effects | Idempotent consumers |
| Catalog overwriting systems of record | Data drift/conflicts | Data ownership and provenance |
| Using display names as IDs | Renames/collisions | Immutable IDs and namespaces |
| Infinite retries on provider errors | Queue saturation | Backoff, limits, and circuit breakers |
| Skipping rollback tests | Upgrades can cause outages | Compatibility and rollback tests |
| Extensibility untied to use cases | Complexity without value | Prioritize by journey/outcome |

## 32. Worksheet for evaluating APIs, plugins, and data contracts

### 32.1. API assessment

~~~yaml
api_assessment:
  api_name: platform-service-api
  owner: platform-api-team
  version: v1
  consumers:
    - developer-cli
    - service-catalog-plugin
  auth:
    model: oidc
    scopes: service.create,service.read
  lifecycle:
    async_operations: true
    idempotency: true
    cancellation: defined
  compatibility:
    policy: documented
    deprecation_window: to_be_agreed
  evidence:
    - openapi-validation
    - consumer-contract-tests
    - authorization-negative-tests
~~~

### 32.2. Plugin assessment

~~~yaml
plugin_assessment:
  plugin_id: database-provisioner
  owner: platform-database-team
  version: 2.1.0
  extension_point: workflow-step
  runtime: isolated-container
  permissions:
    - database.request.create
    - database.request.read
  network_egress:
    - database-control-api.internal
  lifecycle:
    upgrade: canary
    rollback: supported
    emergency_disable: supported
  evidence:
    - artifact-signature
    - dependency-scan
    - sandbox-test
    - permission-negative-test
~~~

### 32.3. Data contract assessment

~~~yaml
data_contract:
  name: platform.service.created
  version: 1.2
  producer: service-provisioner
  consumers:
    - catalog-projector
    - analytics-pipeline
  schema:
    required:
      - eventId
      - eventType
      - occurredAt
      - serviceId
    optional:
      - owner
      - environment
  delivery:
    guarantee: at_least_once
    ordering: per_service
    replay: supported
  compatibility:
    backward: tested
    forward: consumer_must_ignore_unknown_optional_fields
~~~

These templates are illustrative worksheets. Replace them with the platform's real schemas, permissions, and lifecycles.

### 32.4. How to use the worksheet

1. Select a specific extension use case.
2. Identify API callers, plugin runtimes, and data consumers.
3. Record owners, permissions, data classification, and lifecycle.
4. Define versioning/compatibility rules.
5. Write positive and negative acceptance tests.
6. Run a PoC in a representative environment.
7. Document gaps, risks, maintenance cost, and decision.

## 33. Self-check questions

1. How does extensibility differ from configurability and customization?
2. Why is having an SDK insufficient to prove API maturity?
3. Which lifecycle actions should a platform API include?
4. How do API versioning and SDK semantic versioning differ?
5. Why can adding an optional field still break consumers?
6. How can a confused deputy issue appear in a self-service API?
7. Why do async operations require a state resource and idempotency?
8. How do in-process plugins and isolated plugins differ in risk?
9. What information should a plugin manifest declare?
10. Why do plugins need an owner and emergency disable?
11. What does an artifact signature prove and what does it not prove?
12. How does a data contract differ from a JSON schema?
13. How does an entity contract differ from an event contract?
14. How do source of truth and data provenance prevent catalog drift?
15. How do absent, null, and unknown differ?
16. How does at-least-once delivery affect consumers?
17. Whom does consumer-driven contract testing help?
18. How does expand-and-contract migration work?
19. Why do plugins and connectors need compatibility matrices?
20. What PoC proves true extensibility without forking core?

## 34. Extensibility acceptance checklist

### 34.1. API

- [ ] API coverage meets journey lifecycle actions.
- [ ] Resource model, naming, and error semantics are consistent.
- [ ] OpenAPI/schemas and examples are maintained.
- [ ] Authentication/authorization are enforced server-side.
- [ ] Idempotency, async operations, and cancellation have clear semantics.
- [ ] Versioning, deprecation, and migration policies are published.
- [ ] Rate limits, audit, and observability have owners.
- [ ] SDK/CLI accurately reflect contract and security behavior.

### 34.2. Plugin

- [ ] Extension points are supported and versioned.
- [ ] Plugins have manifests, owners, and compatibility matrices.
- [ ] Runtime isolation/sandboxing matches risk.
- [ ] Permissions and network egress follow least privilege.
- [ ] Secrets are absent from manifests/logs.
- [ ] Artifact provenance/signatures/dependency scans are checked.
- [ ] Install/upgrade/rollback/disable are tested.
- [ ] Emergency disable and credential revocation exist.
- [ ] Support/on-call and deprecation lifecycle exist.

### 34.3. Data contracts

- [ ] Schemas, semantics, and field ownership are clear.
- [ ] Identifiers/references do not depend on display names.
- [ ] Source of truth and provenance are identified.
- [ ] Optional/null/unknown/stale semantics are defined.
- [ ] API/event/schema versions are managed.
- [ ] Backward/forward compatibility has tests.
- [ ] Event duplicates/ordering/replay are handled.
- [ ] Data classification, retention, and deletion are specified.
- [ ] Producer/consumer owners and change notifications are clear.

### 34.4. Operability and governance

- [ ] Extensions have safe metrics/logs/traces.
- [ ] Failure isolation, quotas, and circuit breakers are checked.
- [ ] Contract tests run in CI.
- [ ] Registry/allowlist and risk-based approvals exist.
- [ ] APIs/plugins/schemas have owners and lifecycles.
- [ ] Breaking changes have migration plans.
- [ ] TCO/maintenance burden is estimated.
- [ ] PoC proves real use cases, including failure tests.

## 35. Practical conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, extensibility must be evaluated through three interconnected contracts: APIs allow invoking capabilities safely; plugins allow adding behavior within clear runtime and permission boundaries; data contracts allow producers/consumers to evolve independently while staying compatible. Endpoint, plugin, or connector counts alone are insufficient to prove extensibility.

A platform scales sustainably when APIs are versioned and protected, plugins have sandboxing/provenance/owners/lifecycles, data schemas have sources of truth and compatibility tests, and integrations have retries, reconciliation, and observability. PoCs should add a real extension, test upgrades/rollbacks, verify negative permissions, and replay historical data. If every change requires modifying core or calling unsupported internal APIs, that signals coupling and maintenance risk.

**Select solutions with supported extension boundaries, clear contracts, and verified operability; extend only when the use case creates enough value to justify added complexity and maintenance accountability.**
