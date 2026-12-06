# Separating Platform Failures from Application Failures to Route Support Correctly

> **Chapter:** Operating Model  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product that enables developers to self-create services, provision resources, and deploy through standard paths. The IDP connects a service catalog, templates, self-service APIs, guardrails, shared infrastructure, deployment workflows, and developer support.  
> **Focus:** Classifying incidents by service boundary and technical evidence to distinguish platform, application, infrastructure/provider, integration, identity/security, and data failures; routing to the right owner, maintaining continuous incident ownership, and restoring developer/user journeys.  
> **Convention:** Service names, logs, error codes, diagrams, and scenarios in this lesson are hypothetical examples. Each organization must adapt the taxonomy, severities, and routing to its actual systems.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish platform failures from application failures based on the failing component and contract.
2. Identify infrastructure/provider, integration, identity/security, data, and configuration failure categories.
3. Distinguish symptom, trigger, contributing factor, and root cause.
4. Identify service boundaries, primary owners, resolvers, and incident commanders.
5. Collect evidence from operation IDs, logs, metrics, traces, events, deployment history, and provider status.
6. Use a decision tree for routing without forcing developers to guess the right team.
7. Distinguish portal/control-plane failures from workload/data-plane failures.
8. Identify when a platform failure induces an application failure requiring multi-team coordination.
9. Standardize error taxonomy, API responses, correlation IDs, and user-facing messages.
10. Design triage, escalation, handoff, and verification runbooks.
11. Prevent misrouting, ticket ping-pong, and closing incidents before user journeys recover.
12. Measure routing accuracy, time to assign, MTTR, recurrence, and developer effort.
13. Apply the model to portal, provisioning, deployment, identity, and runtime scenarios.
14. Build an operational checklist so incidents reach the right owner on the first assignment.

## 1. Why Separate Platform Failures from Application Failures?

A developer uses the IDP to create a service and deploy it to Kubernetes. The pipeline reports success, yet the application receives no traffic. The developer reports "the platform is broken" because they acted through the portal. The platform team checks the portal and sees healthy APIs. The application team suspects a cluster or network issue. Meanwhile, the infrastructure team sees a green cluster.

All three observations may be true within their own scopes, yet none answers the critical question: **which boundary first failed to uphold its contract, and who must act next?**

Without clear separation, organizations typically experience:
- Tickets bouncing back and forth between platform, infrastructure, and application teams.
- Incident commanders not being assigned because each team waits for another to accept ownership.
- Developers repeatedly supplying the same details to multiple teams.
- Symptoms patched temporarily while the root cause sits in an integration or template.
- Applications impacted by a platform change while the incident is misassigned to the app owner.
- The platform team pulled into debugging out-of-scope business logic.
- The infrastructure team receiving tickets lacking resource IDs, evidence, and scope.
- Incident reports miscategorized, skewing metrics and improvement efforts.

### 1.1. The Goal Is Evidence-Based Routing

Good triage answers:
1. What symptom does the user observe?
2. Which service or user journey is affected?
3. Which operation/component executed the failing step?
4. Which contract was violated?
5. What evidence confirms that boundary?
6. Who owns that boundary and has authority to remediate?
7. Are multiple layers failing simultaneously?
8. How do we verify the entire journey has recovered?

### 1.2. Where an Error Appears Is Not Necessarily Where It Originates

The portal may display an error returned by a cloud provider. The CI pipeline may fail due to an application test. An application may return HTTP 503 because of a shared database outage. An alert may fire from Kubernetes when the root cause is an image built by the application team.

**Detection channel, symptom location, and root-cause component can differ.** Routing based solely on where the developer clicked a button frequently leads to the wrong owner.

## 2. Identifying Service Boundaries in an IDP

An IDP typically consists of multiple independent yet interconnected layers.

| Layer | Typical components | Primary contract |
| --- | --- | --- |
| Developer experience | Portal, catalog, docs, search | UI/API and discoverability |
| Platform control plane | Provisioning workflows, orchestration, policy | Operation lifecycle and state |
| Platform capability | Templates, deployment, resource provisioning | Capability inputs/outputs and SLO |
| Integration | Provider adapters, webhooks, API clients | Protocol, schema, auth, retry |
| Infrastructure | Cloud accounts, networks, clusters, storage | Capacity, availability, network/runtime |
| Identity/security | IAM, secrets, certificates, policy engine | Authentication, authorization, trust |
| Application | Code, runtime, APIs, business logic | Application contract and user behavior |
| Data | Databases, queues, object storage, data pipelines | Data integrity, retention, delivery |

~~~mermaid
flowchart TB
    DEV["Developer / product team"] --> UX["Developer experience: portal and catalog"]
    UX --> CP["Platform control plane: workflow and policy"]
    CP --> INT["Integration: provider and system adapters"]
    INT --> INF["Infrastructure: network, cluster and storage"]
    INF --> APP["Application workload and data plane"]
    APP --> DATA["Business APIs and data behavior"]
    IAM["Identity and security controls"] -.-> UX
    IAM -.-> CP
    IAM -.-> INF
    IAM -.-> APP
~~~

### 2.1. Control Plane vs. Data Plane

- **Control plane:** receives requests, evaluates policies, orchestrates provisioning, records state, and manages lifecycle.
- **Data plane:** executes workloads, serves user requests, transmits data, and runs business logic.

For example:
- Portal and provisioning API belong to the control plane.
- Kubernetes workloads and application traffic belong to the data plane.
- The Kubernetes API/control plane may be an infrastructure/runtime service; application pods are workloads.
- A control-plane operation can succeed while data-plane readiness has not yet been achieved.

Do not equate "resource created" with "application working."

### 2.2. Boundaries Need Owners and Evidence

Each boundary requires:
- Service/capability ID.
- Owner and support route.
- Input/output contract.
- SLI/SLO.
- Dependency list.
- Logs/metrics/traces.
- Error taxonomy.
- Runbook.
- Change/version history.

Without these fields, routing depends on tribal knowledge.

## 3. Classifying Platform Failures

A platform failure occurs when a capability or control-plane component fails to uphold the contract consumed by developers.

### 3.1. Developer Portal and Catalog

Examples:
- Portal login fails despite a healthy identity provider.
- Catalog search returns wrong results or misses an existing service.
- Owner/dependency metadata appears stale.
- Portal calls the wrong API or fails to render operation state.
- Portal permission checks malfunction.
- UI reports success even though the backend operation failed.

The primary owner is usually the portal/catalog capability owner. If symptoms stem from upstream identity or catalog source systems, route in the corresponding integration/system owner as well.

### 3.2. Provisioning Workflows and Orchestration

Examples:
- Workflow fails to transition state after receiving a provider response.
- Retries create duplicate resources.
- Operation hangs in `WAITING` or `FAILED` with no reason.
- Compensation/cleanup fails to run.
- Idempotency keys are handled incorrectly.
- Resource is created, but bindings are not written.
- Policy evaluation uses stale or wrong metadata.
- Workflow reports `COMPLETE` before readiness checks pass.

The primary owner is the capability/workflow owner; provider adapter or infrastructure owners join when evidence points to their boundaries.

### 3.3. Templates and Paved Roads

Examples:
- Template generates invalid configurations or omits required files.
- Generated pipeline uses an unsupported action/version.
- Default resource requests violate policy.
- Health checks or observability instrumentation are missing.
- Template upgrade introduces breaking changes outside compatibility policy.

The template owner owns the artifact/template contract. The application owner still reviews generated code/configs and owns business logic; however, template-generated default errors must be addressed at the platform/template boundary.

### 3.4. Deployment Capability

Examples:
- Platform deployment workflow fails to submit manifests.
- Promotion state fails to update.
- Rollback action invokes the wrong revision.
- Environment approvals are not enforced.
- Workflow reports deploy success before rollout completes.
- Platform adapter passes the wrong namespace or service account.

If the workflow is correct but the application image crashes due to code, route to the app owner. If the cluster cannot schedule pods due to node/capacity failure, route to the infrastructure/runtime owner.

## 4. Classifying Application Failures

An application failure occurs when the workload or business service fails to deliver the behavior owned by the application team.

### 4.1. Code and Business Logic

Examples:
- Unhandled exceptions.
- Invalid business calculations.
- API returns responses violating schema.
- Request validation errors.
- Deadlocks or race conditions in the application.
- Feature flag enabled by mistake.
- Application returns HTTP 500 despite healthy dependencies.

Primary owner is the application/service owner.

### 4.2. Application Configuration

Examples:
- Wrong environment variable.
- Invalid connection string while resource/binding is valid.
- App points to the wrong database/schema.
- Unsuitable timeout/retry configuration.
- Wrong feature flag or route config.
- App references an outdated image tag or secret reference.

If the platform binding contract returned valid output and the app misconfigured its usage, the application owner handles it. If the platform generated invalid output or misleading docs/templates, the capability owner participates.

### 4.3. Application-Selected Dependencies

Examples:
- Library upgrade causes a regression.
- Driver incompatible with supported engine version.
- Application queries overload the database.
- Client-side retry storm.
- Memory leak in the application process.
- Consumer processes messages non-idempotently.

The application team is responsible for choosing, testing, and operating dependency usage within the supported contract. The infrastructure/data team assists if backend behavior violates the contract.

### 4.4. Business Data Correctness

Examples:
- Faulty schema migration.
- Duplicate transactions.
- Data mapping errors.
- Broken business invariants.
- Application writes to the wrong tenant.
- Restore completes, but the app fails to reconcile state.

Data/platform infrastructure can provide backup and restore capabilities; the application/data owner verifies business correctness.

## 5. Classifying Infrastructure and Provider Failures

An infrastructure failure occurs at the cloud/runtime/network/storage/compute layer or shared services owned by the infrastructure team.

### 5.1. Compute and Kubernetes Runtime

Examples:
- Node unavailable.
- Cluster API outage.
- Scheduler lacks capacity.
- CNI/plugin failure.
- CSI/storage mount failure.
- Node pressure or runtime daemon failure.
- Shared ingress/load balancer outage.
- Cluster upgrade causes disruption outside maintenance contract.

Primary owner is the runtime/infrastructure team. The application owner supplies workload context and validates after mitigation.

### 5.2. Network, DNS, and Connectivity

Examples:
- Route/firewall/security group blocks traffic.
- DNS resolver failure.
- Private endpoint unreachable.
- Load balancer backend health failures.
- Invalid certificate chain on network ingress.
- Egress/NAT quota exhausted.

The network owner handles the infrastructure boundary. If the application calls the wrong hostname/port or uses an unsupported protocol, the application owner handles it.

### 5.3. Storage and Shared Data Services

Examples:
- Persistent volume fails to attach.
- Shared PostgreSQL cluster failover.
- Broker cluster loses quorum.
- Object storage provider outage.
- Shared cache cluster unavailable.
- Backup service fails to create recovery points per contract.

Primary owner follows the service catalog. If the issue is isolated to schema/queries/client usage, the app/data owner joins.

### 5.4. Provider-Managed Services

Provider APIs may return 429/5xx or change behavior. The integration owner verifies adapter/retry/error mapping; the infrastructure/provider owner manages the provider relationship, support cases, and backend impact.

Do not automatically label a provider error as a platform bug when requests exceed quota or the provider has a published incident.

## 6. Classifying Integration Failures

An integration failure happens at the boundary connecting two systems, even when each individual system remains healthy.

### 6.1. API/Client Integration

- Endpoint or API version changed.
- Insufficient token scopes.
- Timeout too short.
- Retry policy creates duplicates.
- Error mapping strips provider details.
- Rate limiting/throttling.
- Pagination or schema parsing mismatch.
- TLS handshake/certificate mismatch.

The integration owner owns the adapter/client contract; system owners own their respective server APIs/services.

### 6.2. Event/Webhook Integration

- Webhook delivery fails.
- Signature verification fails.
- Incompatible event schema.
- Growing consumer lag.
- Messages routed to DLQ.
- Wrong ordering/partition assumptions.
- Retries/replays cause duplicate effects.
- Event published, but consumer never receives it.

Identify producer, broker/transport, and consumer boundaries. Publish success does not prove downstream business processing success.

### 6.3. CI/CD Integration

- Source control webhook does not reach the pipeline.
- Runner cannot fetch artifacts.
- Registry authentication fails.
- Deployment action calls the wrong API.
- Wrong artifact digest/tag mapping.
- Pipeline service healthy, but project-specific pipeline definition fails.

Platform CI integration owner handles shared integrations. Application team handles project-specific build/test scripts. Infrastructure team handles runners/registry/network backends per ownership.

## 7. Identity, Security, Policy, and Access Errors

### 7.1. Authentication Failure

Authentication answers "who is the principal?". Examples:
- Expired token or untrusted issuer.
- Misconfigured OIDC federation.
- Expired certificate.
- Service account not created.
- Identity provider outage.

Route to the identity integration/system owner; if the application mishandles tokens itself, involve the application owner.

### 7.2. Authorization Failure

Authorization answers "is the principal permitted to perform this action?". Examples:
- IAM role missing permissions.
- Wrong RBAC binding.
- Namespace policy blocks action.
- User not in an allowed group.
- Secret access policy denies access.

Distinguish valid policy denials from policy engine/config bugs. A valid denial is not a platform incident; faulty policy evaluation or broken identity mapping can be a platform/security incident.

### 7.3. Security Incidents

Credential compromise, unauthorized access, data exposure, or suspected exfiltration must use the security incident route. Never place raw secrets or forensic details in routine tickets.

The security authority coordinates containment; platform/infrastructure/application owners execute remediation within their respective layers.

## 8. Configuration and Ownership Mistakes

Some errors are hard to classify because configs may be generated by the platform yet edited by consumers.

| Config source | Example | Primary owner |
| --- | --- | --- |
| Platform default/template | Template generates wrong port or health path | Template/capability owner |
| Platform workflow output | Binding returns wrong endpoint | Capability/integration owner |
| Infrastructure baseline | Wrong default network policy | Infrastructure/security owner |
| Application manifest | App picks wrong port/replicas/env | Application owner |
| Consumer override | Team mis-edits template-generated config | Application owner |
| Shared policy | Rule applied to wrong tenant | Policy owner and affected system owner |

### 8.1. Configuration Provenance

To route accurately, determine:
- Who generated the config?
- What authoritative source exists?
- Which version generated it?
- Who modified it afterward?
- Is drift detected?
- What is the supported override boundary?

Without provenance, teams may argue over who changed a value.

### 8.2. Do Not Assume the Consumer Is Always Wrong

A developer may modify a config because a template lacks a needed capability. If the supported path cannot represent a valid use case, it may be a capability gap. Triage must determine whether the contract was clear and whether the implementation matched it.

## 9. Symptom, Trigger, Contributing Factor, and Root Cause

Never treat a single error message as the final root cause.

| Concept | Meaning | Example |
| --- | --- | --- |
| Symptom | What users/monitors observe | Application returns 503 |
| Trigger | Event that initiates the failure | Cluster node restart |
| Contributing factor | Condition worsening the incident | Misconfigured Pod Disruption Budget |
| Root cause | Systemic reason allowing failure to happen | Runtime upgrade incompatible with plugin |
| Detection gap | Why detection was delayed | Missing alert for provisioning readiness |
| Recovery gap | Why recovery was slow | Missing runbook or rollback path |

### 9.1. One Incident Can Have Multiple Root Causes

For example:
- Platform template generated an overly tight timeout.
- Application retried without backoff.
- Shared database capacity was near saturation.
- Alerts monitored database CPU, not queueing.

Do not force an incident into a single label when multiple failures contributed. Pick a primary cause for reporting while keeping links to all corrective actions.

### 9.2. Distinguish Root Cause from Owner

Root cause may sit in one component, yet owners must coordinate across multiple teams to recover. Ownership is not blaming individuals; it is the authority and responsibility to act within a boundary.

## 10. Evidence to Collect Before Routing

### 10.1. Request and Operation Context

- Service/resource ID.
- Operation/request ID.
- Environment, region, namespace.
- Timestamp and timezone.
- Actor/service identity.
- API endpoint/action.
- Operation state and last successful step.
- Error code and sanitized message.
- Recent deployment/configuration version.

### 10.2. Runtime Evidence

- Application logs.
- Platform workflow logs.
- Infrastructure/provider events.
- Metrics and SLIs.
- Distributed traces.
- Kubernetes events/pod status.
- Network flow/DNS logs.
- IAM audit events.
- Queue depth/consumer lag.
- Database connection/query metrics.
- CI/CD run and artifact IDs.

### 10.3. Change Correlation

Check changes near the start time:
- Platform release/template version.
- Infrastructure maintenance/cluster upgrade.
- Provider API/region incident.
- Application deployment/config change.
- IAM/secret/certificate rotation.
- Network/policy update.
- Schema/event contract change.

Temporal coincidence is a clue, not automatic proof of causation.

### 10.4. Evidence Hygiene

- Mask secrets/tokens.
- Do not attach raw customer data unnecessarily.
- Preserve timestamps and correlation IDs.
- Record source and collection time.
- Separate confirmed facts from hypotheses.
- Use restricted security channels for sensitive evidence.

## 11. Decision Tree for Classification and Routing

~~~mermaid
flowchart TD
    A["Report symptom and capture IDs"] --> B["Identify affected journey and scope"]
    B --> C{"Security or data exposure suspected?"}
    C -->|Yes| SEC["Security incident route"]
    C -->|No| D{"Which contract failed first?"}
    D -->|Portal/catalog/workflow| P["Platform capability owner"]
    D -->|API/webhook/provider adapter| I["Integration owner"]
    D -->|Cluster/network/storage/provider| INF["Infrastructure/provider owner"]
    D -->|Code/schema/business behavior| APP["Application owner"]
    D -->|Identity/access/policy| ID["Identity/security/policy owner"]
    D -->|Unknown| TRIAGE["Intake owner keeps incident and gathers evidence"]
    P --> E["Check dependent boundaries and recent changes"]
    I --> E
    INF --> E
    APP --> E
    ID --> E
    TRIAGE --> E
    SEC --> F["Contain, coordinate and preserve evidence"]
    E --> G{"Multiple layers or broad impact?"}
    G -->|Yes| IC["Assign incident commander"]
    G -->|No| H["Primary resolver continues"]
    IC --> J["Mitigate and verify end-to-end journey"]
    H --> J
    F --> J
~~~

### 11.1. First Question: Which Contract Failed First?

Examples:
- Portal API returns 500 before sending a provisioning request → platform portal boundary.
- Workflow calls provider API and gets 429 → provider/integration boundary; check quotas/retries.
- Database created, but binding API returns wrong endpoint → provisioning/binding capability or integration.
- Pod runs, but app returns business 500 → application boundary; check dependencies.
- Pod unschedulable due to node capacity → infrastructure/runtime.
- App receives 403 because IAM role lacks scope → identity/policy boundary or consumer config.

### 11.2. When the Boundary Is Still Unknown

Do not force developers to classify it themselves. The intake owner keeps the ticket, gathers evidence, and brings in the appropriate primary resolver. If P1/P2 or broad impact, appoint an incident commander early.

## 12. Symptom-to-Owner Routing Matrix

| Symptom | Initial evidence | Primary route |
| --- | --- | --- |
| Widespread portal 5xx | Portal logs, gateway metrics | Platform portal on-call |
| Catalog shows wrong owner/dependency | Catalog source, sync job | Catalog capability owner |
| Provisioning operation hangs | Operation state, workflow logs | Provisioning capability owner |
| Provider API 429/5xx | Provider response, quota, status | Integration/provider owner |
| DB created, app cannot connect | Binding, DNS, network, IAM | Capability + network/identity/app owners |
| Pod fails to schedule | Scheduler events, node capacity | Runtime/infrastructure |
| Pod runs, process crashes | Container logs, exit code | Application owner |
| App returns 500 with healthy DB | App traces/queries/errors | Application owner |
| Secret access denied | Principal, policy decision, audit | Identity/secrets owner |
| Valid policy denial | Policy rule, request metadata | Consumer owner if request invalid |
| Policy engine evaluates wrongly | Policy version, evaluation trace | Policy capability/security owner |
| Webhook misses pipeline | Delivery logs, signature, endpoint | Integration owner |
| CI test fails on assertion | Test output and commit | Application owner |
| Shared cluster loses quorum | Cluster/provider telemetry | Infrastructure owner |
| Single tenant broken by shared policy | Tenant metadata, policy evaluation | Policy/infrastructure owner |
| Data wrong after restore | Restore record, app invariants | Data owner + application owner |

### 12.1. Routing Is Not Transfer-and-Forget

The primary route takes triage responsibility and must:
- Acknowledge.
- Confirm impact/scope.
- Document evidence and hypotheses.
- Assign a resolver.
- Pull in other owners if related boundaries are involved.
- Update the reporter.
- Hold the incident until the receiving owner accepts handoff.

## 13. Layer-by-Layer Diagnostics

### 13.1. Portal/Catalog

Check:
- Portal availability and frontend errors.
- API gateway status.
- Auth/session/tokens.
- Catalog queries/source sync.
- Browser/client compatibility.
- Recent UI/API releases.
- Feature flags.
- Tenant/permission filters.

Do not conclude the portal is broken if a single user lacks valid permissions.

### 13.2. Platform Workflow

Check:
- Operation ID and state transitions.
- Queue/worker health.
- Idempotency keys.
- Last successful step.
- Retry counts/backoff.
- Compensation/cleanup.
- Provider responses.
- Workflow schema/version.
- Correlation across portal, orchestrator, and adapter.

### 13.3. Integration/Provider

Check:
- Endpoint/API version.
- Authentication scopes.
- Provider request IDs.
- Rate limits/quotas.
- Timeouts/retries.
- Schema responses.
- TLS/DNS/network.
- Provider status/support cases.
- Adapter releases and compatibility.

### 13.4. Infrastructure/Runtime

Check:
- Cluster/node health.
- Scheduler events.
- CNI/CSI/ingress.
- Capacity/quotas.
- Network flows.
- DNS resolvers.
- Storage backends.
- Shared service SLOs.
- Maintenance/change events.

### 13.5. Application

Check:
- Release/commit/image digest.
- App logs and stack traces.
- Config/feature flags.
- Health/readiness probes.
- Dependency calls.
- Resource limits.
- Query/transaction behavior.
- Business metrics.
- Application SLOs.

### 13.6. Identity/Security

Check:
- Principal/issuer/audience.
- Token expiry.
- Role bindings/scopes.
- Policy decisions and versions.
- Secret/certificate status.
- Audit events.
- Trust relationships.
- Recent rotations/changes.

## 14. Error Taxonomy and API Response Contract

### 14.1. Error Fields

A platform API response should include:
- Stable error code.
- Safe human-readable message.
- Category/layer.
- Retryability.
- Correlation/operation ID.
- Remediation hint.
- Documentation reference.
- Support route or owner ID if appropriate.

Never return stack traces, secrets, or provider credentials to developers.

### 14.2. Sample Error Taxonomy

| Code | Category | Meaning | Typical route |
| --- | --- | --- | --- |
| `PLATFORM_VALIDATION_FAILED` | Platform | Request metadata invalid | Consumer/platform docs |
| `PLATFORM_WORKFLOW_FAILED` | Platform | Orchestration step failed | Capability owner |
| `PLATFORM_STATE_CONFLICT` | Platform | Operation/resource state conflict | Capability owner |
| `PROVIDER_RATE_LIMITED` | Integration/provider | Provider throttling | Integration owner |
| `PROVIDER_UNAVAILABLE` | Integration/provider | Provider unavailable | Integration/provider owner |
| `NETWORK_UNREACHABLE` | Infrastructure | Endpoint/route unreachable | Network owner |
| `RUNTIME_CAPACITY_EXHAUSTED` | Infrastructure | No capacity available | Runtime owner |
| `IDENTITY_AUTHENTICATION_FAILED` | Identity | Principal/token invalid | Identity owner/consumer |
| `AUTHORIZATION_DENIED` | Security/policy | Policy denied action | Policy owner/consumer |
| `APPLICATION_HEALTH_FAILED` | Application | Workload unhealthy | Application owner |
| `APPLICATION_CONFIGURATION_INVALID` | Application | Runtime config invalid | Application owner |
| `DEPENDENCY_TIMEOUT` | Depends on evidence | App/integration/backend dependency timed out | Trace to boundary |
| `DATA_INTEGRITY_VIOLATION` | Data | Data invariant violated | Data/application owner |

An error code cannot replace evidence. For example, `DEPENDENCY_TIMEOUT` requires tracing to determine which dependency and boundary timed out.

### 14.3. HTTP Status Semantics

- 400: invalid request syntax/validation.
- 401: authentication required or invalid.
- 403: authenticated, but unauthorized.
- 404: resource does not exist or cannot be disclosed.
- 409: state conflict/idempotency conflict.
- 422: syntactically valid request failing business/policy validation.
- 429: rate limit/quota.
- 500: unexpected internal error.
- 502/503/504: upstream/service unavailable/gateway timeout per contract.

Do not return HTTP 500 for every error so developers can distinguish input, policy, provider, and internal failures.

### 14.4. Response Example

~~~json
{
  "error": {
    "code": "PROVIDER_RATE_LIMITED",
    "category": "integration",
    "message": "The database provider is temporarily throttling requests.",
    "retryable": true,
    "retryAfterSeconds": 30,
    "operationId": "op-2048",
    "correlationId": "corr-9f31",
    "remediation": "Wait for the retry window or contact the database platform support route if the operation remains pending."
  }
}
~~~

Messages must tell developers the next step without blaming the provider prematurely without evidence.

## 15. Cross-Boundary Observability and Correlation

### 15.1. Correlation IDs

Every workflow should carry:
- Request ID from portal.
- Operation ID from provisioning.
- Trace ID across service calls.
- Provider request ID.
- Deployment/run ID.
- Resource ID.
- Incident ID.

IDs must propagate through logs, events, and support tickets by convention. Never use tokens or user secrets as correlation identifiers.

### 15.2. Distributed Traces

Traces can reveal:
- Portal API latency.
- Orchestrator queue wait.
- Policy evaluation time.
- Provider API latency.
- Network/binding step.
- Readiness check.
- Application startup/health.

An error span is a boundary clue, but must be paired with metrics/logs and contract semantics.

### 15.3. Metrics by Layer

| Layer | Useful signals |
| --- | --- |
| Portal | Request rate, 4xx/5xx, latency, login failures |
| Workflow | Queue age, state duration, retries, stuck operations |
| Capability | Success rate, provisioning time, readiness failures |
| Integration | Provider errors, throttling, timeouts, schema failures |
| Infrastructure | Node/network/storage/database health, capacity |
| Identity/security | Auth failures, policy denies, token/cert expiry |
| Application | Error rate, latency, saturation, business success |

### 15.4. Alerts Must Identify the Action Owner

A good alert includes:
- Service/capability ID.
- Severity.
- Impact signal.
- Runbook.
- Primary owner/on-call.
- Relevant dashboard.
- Correlation/resource IDs.
- Escalation route.

An alert saying "CPU high" is insufficient if it does not specify which workload/service is affected and who must act.

## 16. Ownership, Triage, and Handoffs

### 16.1. Roles

- **Reporter:** describes symptoms, impact, and provides safe evidence.
- **Intake owner:** creates the record, acknowledges receipt, performs initial classification, and routes.
- **Primary resolver:** takes responsibility for investigating the first failing boundary.
- **Component owner:** fixes components within scope.
- **Incident commander:** coordinates multiple teams and communications.
- **Service owner:** verifies the user journey and declares the service restored.
- **Problem owner:** tracks root-cause corrective actions.

### 16.2. Reference RACI

| Activity | Intake | Platform | Infrastructure | Application | Security |
| --- | --- | --- | --- | --- | --- |
| Create incident record | A/R | I | I | I | I |
| Initial classification | R | C | C | C | C |
| Portal/workflow triage | C | A/R | C | I | C |
| Provider adapter triage | C | A/R or R per charter | R/C | I | C |
| Cluster/network triage | C | C | A/R | C | C |
| Application behavior triage | C | C | C | A/R | C |
| Security incident command | I | R/C | R/C | R/C | A |
| Cross-team coordination | R/C | R | R | R | C |
| End-to-end restoration verification | C | R/C | R/C | A/R per service | C |
| Post-incident actions | C | A/R per action | A/R per action | A/R per action | A/R per action |

RACI must be tailored so each decision has one accountable owner. The incident commander is a coordination role and does not replace component accountability.

### 16.3. Handoff Acceptance

A handoff is only complete when the receiving team:
- Confirms acceptance of ownership.
- Receives incident ID, severity, and impact.
- Receives timeline, evidence, and recent changes.
- Knows what actions have been tried.
- Knows workarounds and residual risks.
- Has a next update deadline.

Never transfer a ticket just because one team thinks the bug "looks like" another team's problem.

~~~mermaid
sequenceDiagram
    participant R as Reporter / intake
    participant P as Primary resolver
    participant I as Incident commander
    participant S as Supporting owner
    participant O as Service owner
    R->>P: Incident ID, impact and evidence
    P->>P: Confirm first failing boundary
    alt Single boundary
        P-->>R: Acknowledge ownership and next update
    else Multiple boundaries or broad impact
        P->>I: Request cross-team coordination
        I->>S: Assign supporting investigation
        S-->>I: Findings, mitigation and evidence
        I->>O: Coordinate end-to-end restoration check
        O-->>I: User journey verified
        I-->>R: Status and next update / resolution
    end
~~~

## 17. Shared Incidents and Platform-Induced Application Failures

### 17.1. The Platform Can Induce Failures in Applications

Examples:
- Template generates a faulty liveness probe causing continuous pod restarts.
- Deployment workflow passes the wrong environment variable.
- Secret binding supplies the wrong secret version reference.
- Network policy update blocks traffic.
- Runtime upgrade alters behavior.
- Provisioning creates an under-provisioned database tier.
- Policy engine applies to the wrong namespace.

The application is where the symptom surfaces, while the cause lies in platform/infrastructure. The app owner still plays a role in protecting users and supplying evidence; the platform/infrastructure owner fixes the source of failure.

### 17.2. Applications Can Overload the Platform

Examples:
- Retry storm overwhelms the provisioning API.
- One pipeline fires thousands of requests.
- Application provisions excessive resources.
- Log volume overwhelms the telemetry backend.
- Client polls too aggressively.

Shared responsibility applies: the app team fixes client behavior; the platform team adds rate limits, quotas, backpressure, and feedback.

### 17.3. One Incident, Multiple Component Owners

Assign one incident commander, but create actions by layer:
- Mitigate immediate user impact.
- Fix the platform/infrastructure boundary.
- Fix application usage.
- Add guardrails/observability.
- Update contracts/docs.
- Verify no recurrence.

Do not blame a team solely because their component sits in the trace path.

## 18. Practical Examples: Classifying Common Scenarios

### 18.1. Portal Login Fails

Evidence:
- Portal frontend returns 502.
- Identity provider health is normal.
- Portal backend cannot reach session store.

Route:
- Platform portal owner is the primary resolver.
- Infrastructure/session-store owner joins if the backend dependency is failing.
- Identity team joins only if token/issuer evidence points to an auth issue.

### 18.2. Database Provisioning Reports FAILED

Evidence:
- Workflow logs show provider returned 429.
- Provider request ID and quota response are present.
- Retry queue is growing.

Route:
- Database provisioning capability owner coordinates.
- Cloud DB integration owner handles throttling/retries/backoff.
- Provider/infrastructure owner checks quotas and support cases.
- Developers do not need to open separate tickets for each layer.

### 18.3. Database Created Successfully, Application Cannot Connect

Evidence to distinguish:
- Is the binding endpoint correct?
- Does DNS resolve from the workload?
- Is network flow denied?
- Does the IAM principal have grants?
- Is TLS certificate trust valid?
- Is the application using the right port/database name?

Route:
- Capability owner verifies output/binding contract.
- Network/identity owners handle their boundaries if failing.
- Application owner fixes client/config if platform output is valid.
- Incident commander coordinates if production impact is broad.

### 18.4. Deployment Succeeds, Pod Crashes

Evidence:
- Image pull succeeded.
- Pod scheduled.
- Container exit code 1.
- Stack trace shows missing application config.

Route: application owner. If the missing config was caused by a template or binding contract failing to supply a promised field, the platform owner joins.

### 18.5. Pod Pending Due to Cluster Capacity

Evidence:
- Scheduler events: insufficient CPU.
- Node pool out of capacity.
- Application request is within published quota.

Route: infrastructure/runtime owner. If the app request exceeds quota or is mis-sized, the application owner handles it. If the platform displayed wrong quotas, the capability owner joins.

### 18.6. Policy Denies Production Resource Creation

Evidence:
- Policy engine returns deny with rule ID.
- Request lacks owner or data classification.

Route: consumer/application owner adds metadata if the denial is valid. If metadata was present and engine mapping failed, the policy capability/security owner handles it. A valid denial is not a platform outage.

### 18.7. Webhook Fails to Trigger Pipeline

Evidence:
- Source control logs delivery 200.
- IDP webhook receiver has no event.
- Gateway logs show TLS failure.

Route: integration owner and network/certificate owner. The CI pipeline owner joins only if the event arrived and the pipeline failed to start.

## 19. Failure Routing Runbook

### 19.1. Intake Checklist

1. Create incident/ticket ID.
2. Record service/capability/resource ID.
3. Record environment, region, and timestamp.
4. Determine user/business impact.
5. Collect operation/request/trace IDs.
6. Ask about recent changes.
7. Check security/data risk.
8. Assign preliminary severity.
9. Look up owner and support tier in catalog.
10. Route to primary resolver.
11. Set next update time.
12. Retain ticket if no owner has accepted yet.

### 19.2. Resolver Checklist

- Which boundaries were checked?
- Which contract failed?
- What is the confirmed evidence?
- What hypotheses remain unconfirmed?
- Which recent changes are relevant?
- Are other consumers affected?
- Is there a safe workaround?
- Which owners need to join?
- Is a rollback/forward fix needed?
- What criteria verify restoration?

### 19.3. Runbook Template

~~~text
Incident ID:
Service / capability:
Primary owner:
Environment / region:
Severity:
User/business impact:
Symptom:
First failing boundary:
Evidence:
Recent changes:
Confirmed facts:
Open hypotheses:
Mitigation:
Supporting owners:
Next action and owner:
Next update time:
Restoration verification:
Follow-up actions:
~~~

### 19.4. Do Not Perform Destructive Actions Just to Triage

Never drop resources, revoke credentials, purge queues, restart shared clusters, or disable policies in production just to see if an error disappears. Use read-only diagnostics, policy simulation, staging, canary, or approved change processes.

## 20. Escalation When Owner Is Unclear

If the catalog lacks an owner or evidence is insufficient:
- Intake/service desk retains the incident.
- Platform service owner designates an interim coordinator.
- Query dependency graph and ownership registry.
- Bring in resolvers by symptom/evidence.
- If impact is large, appoint an incident commander.
- Escalate to engineering manager/domain owner.
- Update the registry once the boundary is identified.

Never close an incident as "wrong team" before a receiving team accepts it.

## 21. Anti-Patterns in Classification and Routing

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Error shown in portal is always platform | Misroutes app/provider issues | Route by failing contract |
| Runtime error is always application | Misses cluster/network/template causes | Check pods, nodes, config provenance |
| HTTP 500 is enough to route | Unknown layer and retryability | Error taxonomy + correlation |
| Developers must find the team themselves | Increased toil and delays | Catalog-driven routing |
| Transfer ticket on first suspicion | Ticket ping-pong | Intake keeps ownership until accepted handoff |
| Symptom treated as root cause | Fixes applied to wrong layer | Separate symptom/trigger/contributing/root cause |
| No operation ID | Cannot trace workflow | Cross-boundary correlation |
| Reading only app logs | Misses provider/network/policy | Multi-layer evidence |
| Provider 429 retried aggressively | Amplifies outage | Backoff, quotas, and circuit breakers |
| Policy denial treated as incident | Bypasses guardrails | Distinguish valid denials from evaluation bugs |
| Platform-induced app failure blamed on app | Source of error unfixed | Trace config/template provenance |
| App retry storm blamed as platform outage | Consumer behavior unaddressed | Shared remediation |
| No incident commander | Disconnected multi-team triage | Appoint command when multi-layer |
| Closing incident when pod is healthy | Business journey still broken | End-to-end verification |
| Alerts lack owners/runbooks | Unactionable pages | Alert ownership metadata |
| Unlinked change history | Loses critical clues | Change correlation |
| Sensitive evidence unprotected | Secret/data exposure | Sanitization and restricted channels |
| One incident split into unlinked tickets | Loses impact visibility | Canonical incident and child links |
| Metrics measure only MTTR | Ignores routing and recurrence | Measure assign time, misroutes, reopens |
| Catalog not updated post-incident | Repeated misrouting | Ownership/contract corrective actions |

## 22. Metrics for Evaluating Routing Quality

### 22.1. Routing Accuracy

- First assignment accuracy.
- Misrouted ticket rate.
- Reassignment count.
- Time to identify primary owner.
- Time to accepted handoff.
- Percentage of incidents with an owner at creation.
- Percentage of alerts with a runbook/owner.

### 22.2. Incident Effectiveness

- Time to acknowledge.
- Time to triage.
- Time to mitigation.
- Time to restore end-to-end journey.
- Reopen/recurrence rate.
- Cross-team incident duration.
- Provider-dependent waiting time.
- Post-incident action completion.

### 22.3. Developer Experience

- Number of contacts required per incident.
- Time spent collecting repeated evidence.
- Developer effort score.
- Support satisfaction.
- Percentage of incidents with useful status updates.
- Self-service diagnostics success.
- Time from report to actionable next step.

### 22.4. Platform/Infrastructure/Application Quality

- Platform workflow failure rate.
- Infrastructure SLO impact.
- Application SLO impact.
- Integration error/timeout rate.
- Policy false-positive/false-negative rate.
- Config drift incidents.
- Shared dependency incident count.
- Change-related incidents.

### 22.5. Do Not Optimize Routing Accuracy Alone

A ticket can be routed accurately on the first try yet still take hours to restore. Connect routing metrics with impact, mitigation, recovery, and recurrence.

## 23. Case Study: Production Deployment Fails After Platform Template Update

**Hypothetical context:** Binh Minh Company has 28 application teams using an IDP. The platform team just released template version 4.2. After deployment, 6 services receive no traffic; pods stay Running, yet readiness probes fail.

Evidence:
- Cluster/node health is normal.
- Image digests and application code are unchanged.
- All 6 services use template v4.2.
- Readiness path in generated manifests changed from `/healthz` to `/ready`.
- Some apps only expose `/healthz`.
- Rollouts began right after the template release.

### 23.1. Initial Classification

The symptom is application readiness failure. However, evidence shows template-generated configuration changed. This is a platform/template regression causing application impact.

### 23.2. Routing

- Platform template owner: primary resolver and rolls back the template.
- Application owners: confirm actual health endpoints and validate services.
- Runtime/infrastructure: verify readiness probe behavior and ingress if needed.
- Incident commander: coordinates because 6 production services are affected.

### 23.3. Mitigation

1. Confirm affected template version and rollout window.
2. Stop further rollouts.
3. Revert the template default or publish a compatible patch.
4. Re-roll out reviewed manifests.
5. Verify readiness and traffic for each service.
6. Verify no other application-specific configs were altered.
7. Notify impacted teams and set next update.

### 23.4. Corrective Actions

- Contract-test templates against representative application profiles.
- Versioned template releases and canary adoption.
- Breaking-change/deprecation notices.
- Generated config provenance in the catalog.
- Readiness validation before reporting deploy complete.
- Ownership and support routes on template entries.

Do not conclude the application team caused the failure merely because pod readiness is a runtime symptom.

## 24. Practical Exercise: Classifying and Routing Incidents

**Hypothetical context:** An IDP includes a portal, provisioning workflow, Kubernetes deployment, cloud database, secrets manager, networking, and observability. During a release window, the following reports arrive:

1. Portal returns 502 for all developers.
2. A provisioning operation stays in `RUNNING` for over 40 minutes.
3. Provider API returns 429.
4. A service deploys successfully, then pods crash due to a missing environment variable.
5. Another service cannot schedule due to insufficient CPU.
6. A workload receives 403 when reading a secret.
7. Policy engine denies a production request due to missing data classification.
8. A webhook was sent by source control, but the IDP never received it.
9. An app returns 500 due to a bad schema migration.
10. Shared database cluster fails over and multiple applications see latency spikes.

### 24.1. Tasks

1. Assign a layer/category to each symptom.
2. Identify the primary resolver and supporting owners.
3. Select the evidence to collect before routing.
4. Distinguish request/consumer errors from platform/backend errors.
5. Identify which incidents require an incident commander.
6. Write the initial status update for an incident affecting multiple services.
7. Propose error codes and retryability for each type.
8. Build an intake and handoff runbook.
9. Select end-to-end verification for each incident.
10. Propose 8 routing metrics.
11. Write post-incident actions to reduce misrouting and recurrence.

### 24.2. Suggested Solution Direction

| # | Primary route | Key evidence |
| --- | --- | --- |
| 1 | Platform portal | Gateway/backend logs, identity health |
| 2 | Provisioning capability | Operation state, worker queue, last step |
| 3 | Cloud integration/provider | Provider request ID, quota, retries |
| 4 | Application, unless template/binding omitted a promised variable | Manifest provenance, app logs |
| 5 | Infrastructure/runtime or app sizing | Scheduler events, node capacity, quota |
| 6 | Identity/secrets or consumer config | Principal, secret policy, audit |
| 7 | Consumer owner if denial valid; policy owner if evaluation wrong | Rule ID, request metadata |
| 8 | Integration/network/certificate | Webhook delivery, gateway/TLS logs |
| 9 | Application/data owner | Migration logs, schema diff, invariants |
| 10 | Infrastructure/database owner; incident commander | Failover events, DB/network metrics, app SLO |

Not every symptom needs a separate incident. When they share a root cause or failure domain, create one canonical incident and link affected services.

## 25. Checklist for Routing Platform and Application Failures

| Question | Required evidence |
| --- | --- |
| Which service/user journey is affected? | Service ID, environment, impact |
| What are the symptom and start time? | Timestamp/timezone |
| Are operation/request/trace IDs captured? | Correlation IDs |
| Which boundary failed first? | Traces, logs, state transitions |
| Is the portal/control plane healthy? | Portal/API/workflow SLI |
| Is the provider/integration failing? | Provider request ID, API response |
| Is infrastructure/runtime healthy? | Cluster/network/storage events |
| Did application code/config change? | Commit, image digest, config version |
| Is template/config provenance clear? | Template version, generated manifest |
| Are identity/authz/policy involved? | Principal, audit, rule ID |
| Is there data/security risk? | Safe evidence, restricted route |
| Which recent changes correlate? | Deployment/change/provider timeline |
| Does the error code have a stable category? | API error contract |
| Are primary owner and support route clear? | Catalog/ownership registry |
| Are severity/coverage confirmed? | Impact/urgency/tier |
| Is an incident commander needed? | Multi-layer/broad impact |
| Is handoff accepted by the receiving team? | Incident timeline/ack |
| Is there a safe workaround? | Runbook/change approval |
| Has the user journey recovered? | End-to-end smoke/SLI |
| Are root cause and contributing factors separated? | Post-incident review |
| Do corrective actions have owners/deadlines? | Action tracker |
| Do catalog/runbooks/error taxonomy need updates? | Ownership/contract changes |
| Have developers received status updates? | Communication record |

## 26. Key Takeaways

- **Route by the failing boundary and contract, not by where the developer observed the symptom.**
- Platform failures occur when the portal, catalog, templates, orchestration, or capabilities fail to meet their contracts.
- Application failures occur when workload code, configuration, schemas, dependency usage, or business behavior are wrong.
- Infrastructure/provider, integration, identity/security, and data are distinct boundaries; route by evidence and ownership.
- A platform failure can manifest as an application failure; an application can overload the platform. Keep multiple owners engaged when multiple layers are involved.
- Separate symptom, trigger, contributing factor, root cause, detection gap, and recovery gap.
- Collect operation/resource/request IDs, timestamps, traces, logs, metrics, provider events, and recent changes before concluding.
- Error taxonomy needs category, stable code, retryability, correlation ID, and remediation hint; never expose secrets/stack traces.
- The intake owner holds the ticket until a resolver accepts handoff. Multi-layer/broad incidents require an incident commander.
- Recovery must be verified through the end-to-end developer/user journey, not just a single component's health.
- Measure first assignment accuracy, misroutes, time to owner, handoff delay, restoration, recurrence, and developer effort.
- Incident reviews must update the service catalog, contracts, templates, runbooks, and alert ownership to reduce recurrence.

**Self-check question:** An application starts returning 503 immediately after a platform template version upgrade. Pods remain Running, the cluster is healthy, and the database is reachable, yet the readiness probe path in the manifest changed. What evidence would you collect, whom would you route the incident to, who holds incident ownership, and at what level would you verify recovery?
