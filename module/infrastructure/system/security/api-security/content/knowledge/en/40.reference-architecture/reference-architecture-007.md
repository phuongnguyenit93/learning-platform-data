# Versioning, inventory, and incident response

API security does not stop at authenticating requests or enabling HTTPS. A system with many endpoints, contract versions, consumers, and dependencies needs to know precisely which APIs exist, who owns them, what data they process, which policies apply, and how to respond when an endpoint or credential is exploited. If the inventory is incomplete, operations teams can miss legacy APIs, shadow routes, or un-upgraded consumers. If versioning is disconnected from security policy, a new version can accidentally widen permissions or drop validation. If incident response lacks an endpoint and dependency map, containment can be slow and miss accessed data.

A reference architecture should link these three capabilities into a single lifecycle:

- **Inventory:** records APIs, endpoints, owners, consumers, data, permissions, dependencies, and lifecycle states.
- **Versioning:** manages versions of contracts, schemas, security policies, implementations, and dependencies; governs compatibility, deprecation, and migration.
- **Incident response:** uses inventory and version history to detect, scope, preserve evidence, contain, recover, and verify after an incident.

Security design must follow each endpoint, object, and business flow. A new API version cannot be considered secure merely because the route changed from `/v1` to `/v2`; authentication, function/object authorization, tenant isolation, validation, rate limits, returned data, and side effects must be verified for every operation.

## 1. Reference architecture model

An API platform should have a data plane handling requests and a control plane managing catalogs, policies, versions, rollouts, and incident metadata. Both planes must be linked via clear identifiers and versions.

~~~mermaid
flowchart TB
    subgraph CP[Control plane]
        CAT[API catalog and inventory]
        VER[Contract and policy versions]
        OWN[Owners and consumers]
        IR[Incident runbooks]
        CAT <--> VER
        CAT <--> OWN
        CAT <--> IR
    end
    subgraph DP[Data plane]
        C[Clients and partners] --> E[CDN / WAF / Edge]
        E --> G[API Gateway]
        G --> AU[Authentication]
        AU --> AZ[Function and object authorization]
        AZ --> V[Validation and abuse controls]
        V --> S[API services]
        S --> D[(Database)]
        S --> Q[Queue / Event bus]
        S --> U[Upstream providers]
    end
    CAT -. route and owner metadata .-> G
    VER -. contract and policy version .-> G
    VER -. schema and release version .-> S
    DP --> OBS[Logs / traces / audit / metrics]
    OBS --> IR
    IR --> OWN
~~~

The control plane does not need to live inside one product. The API catalog may be a service catalog, developer portal, or extended CMDB; contracts may reside in repositories; policies may be managed as code; incident runbooks may live in an operations system. What matters is that they link cleanly and have clear owners.

### 1.1. Design principles

1. Every API and endpoint has an accountable owner.
2. Every endpoint has testable contracts and security requirements.
3. Every active version has identified consumers, data, and dependencies.
4. Security policies are versioned and traceable to request time.
5. Legacy APIs, shadow APIs, and ownerless routes are detected.
6. Incident runbooks share the same identifiers as the inventory and telemetry.
7. Contract/security changes undergo review, testing, and auditing.
8. Deprecations have notices, deadlines, migration paths, and proof that consumers migrated.

## 2. What is an API inventory?

An API inventory is a structured catalog of APIs being developed, deployed, published, or still reachable. It is more than a list of URLs. A useful inventory describes who calls the API, what data passes through, which endpoints mutate state, which authentication and authorization mechanisms apply, and which dependencies can be impacted.

### 2.1. Distinguishing API, service, endpoint, and operation

| Entity | Meaning | Example |
|---|---|---|
| Product/API | Group of contracts serving a capability | Billing API |
| Service | Deployable component executing logic | billing-service |
| API version | Published contract version | v1, v2 |
| Endpoint | Specific route and HTTP method | GET /invoices/{id} |
| Operation | Business action performed | Read invoice, issue refund |
| Consumer | Client or service calling the API | Web app, mobile app, partner |
| Dependency | Component the API relies on | Database, payment provider, queue |

Do not collapse everything into a single "Billing API" record. One API can have multiple endpoints with different risks and permissions. For example, `GET /invoices/{id}` may be read-only; `POST /invoices/{id}/refund` creates financial side effects and requires dedicated permissions, idempotency, approvals, and audits.

### 2.2. Minimum information fields

An API catalog should include at least:

| Category | Fields |
|---|---|
| Identity | API ID, name, domain, service, environment |
| Ownership | Business owner, technical owner, security contact, support channel |
| Contract | OpenAPI/AsyncAPI reference, schema version, API version |
| Exposure | Public, partner, internal, private; hostname/gateway |
| Lifecycle | Draft, active, deprecated, sunset, retired |
| Consumer | Client ID, partner, calling service, contact, and active version |
| Endpoint | Method, route template, operation ID, sensitivity |
| Data | Classification, PII/financial/secrets, read/write/export behavior |
| Authentication | Scheme, issuer, audience, client/workload identity |
| Authorization | Function permission, scope, object policy, tenant boundary |
| Abuse controls | Rate limit, quota, payload size, concurrency, idempotency |
| Dependencies | Database, queue, provider, identity, secret manager |
| Operations | SLOs, dashboards, logs, traces, alerts, runbooks |
| Version history | Contract/policy/release versions, change ID, effective time |
| Incident | Incident contact, evidence source, containment action, recovery dependency |

Not all fields need public visibility in a developer portal. Catalogs can separate public metadata from internal metadata; access control must match information sensitivity.

## 3. Inventory by endpoint, object, and business flow

An API-level inventory is insufficient to control BOLA, function authorization, or business logic abuse. For each endpoint, document the operation, resources, and security boundaries.

### 3.1. Endpoint inventory

Illustrative inventory excerpt:

| Method/route | Operation | Data access | Permission | Risks to control |
|---|---|---|---|---|
| GET /v1/invoices | List invoices | Tenant-scoped read | invoice:read | Pagination, filter abuse, tenant scope |
| GET /v1/invoices/{id} | Read invoice | Object read | invoice:read + object policy | BOLA/IDOR, data minimization |
| POST /v1/invoices | Create invoice | Write | invoice:create | Validation, quotas, idempotency |
| POST /v1/invoices/{id}/refund | Refund invoice | Financial side effect | invoice:refund + workflow approval | Replay, fraud, state transitions, audit |
| GET /v1/reports/export | Export report | Bulk read | report:export | Data exfiltration, async jobs, quotas |

This is an illustrative example. Permission names and concealment policies must be defined in the real system. Never use the inventory as sole proof that code enforces permissions; verify through tests and telemetry.

### 3.2. Object inventory and tenant boundaries

For sensitive resources, establish:

- Object ID and where IDs are generated.
- Owner/tenant relationships.
- Roles allowed to read, modify, delete, export, or transfer ownership.
- Parent-child and nested object relationships.
- Field-level visibility and mass assignment restrictions.
- Soft-delete, archival, and retention behavior.
- Other endpoints able to access the same object.

An invoice might be read via a detail endpoint, list, export, search, webhook status, or admin endpoint. The inventory must link these access paths to verify consistent object authorization and data exposure.

### 3.3. Business flow inventory

A workflow can span multiple endpoints and services. Example payment flow:

1. Client creates a payment intent.
2. API authenticates the principal and checks tenant scope.
3. Service validates amount, currency, and merchant configuration.
4. Payment service calls the provider.
5. Provider sends a webhook.
6. Webhook verification validates signature and event.
7. Queue/worker processes the event idempotently.
8. Payment state transitions to succeeded or failed.
9. API returns status to the client.

The inventory should record operation IDs, state machines, involved endpoints, provider accounts, webhook endpoints, queues/topics, permissions, and evidence sources. During an incident, responders can trace the entire affected flow rather than looking only at the initial endpoint.

## 4. Discovering APIs and keeping the inventory accurate

Manually maintained catalogs go stale quickly. Combine metadata from source repositories, OpenAPI specs, gateways, service meshes, cloud discovery, DNS, deployment platforms, and telemetry.

### 4.1. Discovery sources

- OpenAPI/AsyncAPI specs in repositories.
- Gateway routes/configs and deployed API products.
- Service registries, Kubernetes ingresses/services, and service meshes.
- DNS records, load balancers, and public certificate inventories.
- Cloud API gateways, functions, load balancers, and serverless endpoints.
- Runtime access logs and distributed traces.
- CI/CD release/deployment metadata.
- Identity provider client registrations and OAuth audiences/scopes.
- Partner integration records and contract owners.

Every source can be incomplete. OpenAPI reflects intended contracts; the gateway shows published routes; telemetry shows actually invoked routes. Compare sources to detect drift.

### 4.2. Shadow, zombie, and undocumented APIs

- **Shadow API:** a running endpoint missing from the catalog or bypassing review processes.
- **Zombie API:** an old endpoint still reachable despite being declared retired or losing its owner.
- **Undocumented API:** an endpoint with active consumers whose contract, owner, or security requirements are unclear.
- **Orphan consumer:** a client or partner still calling an API without a valid contact/owner.

Do not automatically delete a route simply because the catalog lacks a record; it may be an endpoint requiring investigation. Place it under quarantine/review, identify owners and consumers, assess data/traffic, and decommission via change management.

### 4.3. Detecting drift

Periodically compare:

- Repository contracts against deployed contracts.
- API catalog against gateway routes.
- Gateway routes against runtime endpoints.
- Permission catalogs against active policies.
- Consumer inventories against access telemetry.
- Dependency catalogs against outbound network/trace data.
- Lifecycle states against live traffic.

Drift should produce findings with owners, risk ratings, and deadlines. For example, a newly exposed endpoint lacking an authentication requirement is a high-priority finding.

## 5. Versioning: more than changing a URL

Versioning applies across multiple layers. Always specify which version type is meant.

| Version type | Example | Meaning |
|---|---|---|
| API contract | /v1, /v2 or media type version | Published request/response structure and semantics |
| Schema/event | invoice.created.v2 | Message/event structure |
| Security policy | authz-policy-42 | Authentication/authorization rules |
| Implementation | service release 2026.11.18.3 | Running code |
| Dependency | payment-provider API v3 | Upstream contract |
| Key/certificate | signing-key-2026-04 | Key version used for signing/verification |
| Configuration | gateway-config-128 | Route, WAF, rate limit, and TLS config |

Never assume API contract v2 implies security policy v2 or implementation version v2. A `/v1` route may run a newer implementation; a security policy may update independently. Incident response must trace the exact combination of versions active at request time.

### 5.1. API versioning strategies

| Strategy | Example | Advantages | Security notes |
|---|---|---|---|
| URI path | /api/v2/invoices | Easy observability and routing | Avoid leaving unpatched v1 public |
| Header | API-Version: 2 | Stable URLs | Gateways/logs/caches must preserve and partition by header |
| Media type | Accept: application/vnd.example.v2+json | Version bound to representation | Content negotiation requires thorough testing |
| Query parameter | ?version=2 | Easy to test | Easily missed by caches/proxies and harder to govern |

Pick one consistent strategy per product. Never allow version selection simultaneously from multiple locations with unclear precedence. If a client sends path v1 alongside header v2, the server must follow explicit rules or reject ambiguous requests.

### 5.2. Compatibility rules

A change is generally considered compatible when existing consumers continue working within the published contract. Examples:

- Adding optional response fields that older clients can ignore.
- Adding new endpoints without altering existing endpoint behavior.
- Expanding enums may break clients using exhaustive switches.
- Changing default values can alter behavior even without schema changes.
- Tightening validation can reject previously accepted requests.
- Changing permissions or scopes can revoke client access.

Never judge compatibility by schema diffs alone. Evaluate semantics, authorization, data visibility, error statuses, rate limits, and side effects.

### 5.3. Breaking changes and security changes

A change may require a major version or dedicated migration if it:

- Removes/renames fields or endpoints.
- Changes field data types or meanings.
- Changes authentication schemes or issuers/audiences.
- Tightens scopes/permissions or object policies.
- Alters tenant resolution.
- Changes error semantics relied upon by SDKs.
- Alters idempotency or retry behavior.
- Changes validation such that previously valid requests fail.
- Narrows data exposure or removes sensitive fields.

Security fixes may need urgent rollout even when introducing breaking behavior. Never delay blocking BOLA or credential compromise merely to preserve backward compatibility. Assess consumers, communicate, and provide migration paths, while prioritizing security invariants.

## 6. Versioned contracts and OpenAPI

OpenAPI is a vital part of the inventory because it defines paths, methods, schemas, security schemes, responses, and operation IDs. Contracts should be reviewed like code.

### 6.1. Example contract with security requirements

~~~yaml
openapi: 3.1.0
info:
  title: Invoice API
  version: 2.1.0
servers:
  - url: https://api.example.test
paths:
  /v2/invoices/{invoiceId}:
    get:
      operationId: getInvoice
      security:
        - bearerAuth: []
      parameters:
        - name: invoiceId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Invoice returned
        "401":
          description: Authentication required
        "403":
          description: Action not permitted
        "404":
          description: Invoice not found or concealed
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

This is an abbreviated contract example. OpenAPI security requirements specify the authentication scheme, not object-level authorization checks in code. Document scopes, data classifications, rate limits, idempotency, and policy references using organization-governed conventions/extensions where needed.

### 6.2. Contract tests and security tests

CI can verify:

- OpenAPI parsing and schema validation.
- Unique operation IDs.
- New endpoints specify security requirements or an approved public exception.
- Request/response schemas do not accidentally expose sensitive fields.
- Error responses match the contract.
- Breaking changes are detected and approved.
- Security policy references carry versions.
- Deprecated endpoints include sunset metadata.
- Consumer contract tests against critical clients.

Contract tests prove requests/responses fit schemas; they do not prove callers cannot access another tenant's objects. Dedicated authorization tests are still required.

## 7. Versioning security policies

Authentication and authorization policies need versions or hashes to establish the decision in effect at request time. If policies change while logs record only endpoint versions, investigations cannot determine which rule permitted a request.

A policy record can include:

- Policy ID and version.
- Applicable API/operation ID.
- Authentication scheme and issuer/audience.
- Required scopes/function permissions.
- Object/tenant authorization rule reference.
- Field-level data visibility.
- Rate limit/quota profile.
- Validation profile.
- Effective-from/effective-to timestamps.
- Owner, reviewer, and change ticket.

### 7.1. Policy rollouts

Deploy policies in phases:

1. Review changes and threat models.
2. Run unit/integration/security tests.
3. Assess consumer impact and approved exceptions.
4. Deploy to a canary or subset of instances.
5. Monitor deny rates, error rates, and business outcomes.
6. Expand rollout.
7. Record policy version and effective time in audits.
8. Maintain a rollback plan if the policy causes operational failures.

Rollbacks must never reintroduce a known vulnerability. If the new policy is a security fix, the rollback plan must preserve the security invariant through an alternate mitigation.

### 7.2. Policy drift and emergency changes

Emergency policies may need rapid deployment to halt abuse or data leaks. Still record actor, incident ID, reason, scope, effective time, expiry/review time, and version. Post-incident, convert emergency changes into managed configuration and re-review.

## 8. Deprecation, sunset, and migration

Old API versions should not live forever. Every version needs lifecycle states and review/deprecation/sunset dates.

Reference lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Active: Approved and released
    Active --> Deprecated: Replacement available
    Deprecated --> Sunset: Migration window ends
    Sunset --> Retired: Traffic disabled
    Active --> Suspended: Security incident
    Deprecated --> Suspended: Security incident
    Suspended --> Active: Remediated and approved
    Suspended --> Retired: Decommission
    Retired --> [*]
~~~

### 8.1. Deprecation plan

A deprecation plan should state:

- Deprecated version/endpoint.
- Replacement version and migration guide.
- Impacted consumers/partners.
- Deprecation start and sunset dates.
- Parallel support duration.
- How remaining traffic is measured.
- Owner responsible for contacting consumers.
- Exception workflow and expiry dates.
- Security fixes or compatibility issues that can shorten timelines.

### 8.2. HTTP deprecation metadata

Use `Deprecation` and `Sunset` headers according to applicable conventions, along with links to migration documentation. Headers are only notifications; catalogs and consumer outreach must still be updated. Gateways can inject warnings without breaking response contracts.

Example:

~~~http
HTTP/1.1 200 OK
Deprecation: @1785542400
Sunset: Thu, 31 Dec 2026 00:00:00 GMT
Link: <https://developer.example.test/migrations/invoices-v2>; rel="deprecation"
~~~

Date values in this example illustrate formatting only; production must use actual dates and validate syntax against the applicable standard.

### 8.3. Turning off legacy versions

Before disabling:

1. Identify consumers still sending traffic.
2. Separate health checks, scanners, and real business requests.
3. Contact owners/partners.
4. Confirm consumers migrated or hold active exceptions.
5. Check data migrations and in-flight workflows.
6. Announce sunset and provide support.
7. Disable via canary first while monitoring errors.
8. Revoke unneeded credentials/routes/certificates.
9. Remove DNS, gateway routes, and backends once zero dependencies are confirmed.
10. Mark the catalog entry retired while retaining version history.

If an older version has a severe vulnerability, immediate suspension may be necessary. Document impact and provide emergency workarounds/migrations.

## 9. Linking inventory with consumers and dependencies

Knowing an endpoint exists is not enough; you must know who calls it and what it depends on. Consumer inventories quantify blast radius during changes or incidents.

### 9.1. Consumer registry

Each consumer should record:

- Client/service ID and owner.
- Consumer type: browser, mobile app, backend, partner, batch job.
- API versions and operations used.
- Environment and region.
- Authentication method, issuer, and credential reference.
- Contact and support escalation path.
- Last seen timestamp and traffic baseline.
- Permitted data classification.
- Migration status and exception expiry.

Never store secret values in the consumer registry. Store only traceable secret references/versions or credential identifiers.

### 9.2. Dependency map

Record relationships between endpoints and:

- Databases/tables/domain services.
- Queues/topics/event schemas.
- Payment, identity, email, or storage providers.
- DNS hostnames, egress routes, and TLS trust anchors.
- Secret paths/key version references.
- JWKS/issuer/introspection endpoints.
- KMS/HSM operations.

A dependency map answers: if a payment provider fails or a secret version leaks, which endpoints and tenants are impacted?

### 9.3. Blast radius

Assess blast radius by:

- Number of APIs/endpoints sharing a credential.
- Number of consumers and tenants.
- Types of data read or written.
- Workload privilege levels.
- Number of regions/clusters sharing a policy or key.
- Financial or workflow side effects.
- Lateral reach to other services.

Sharing one credential across many APIs enlarges blast radius and obscures accountability. Separating workload identities, secrets, and permissions per service enables targeted containment.

## 10. Incident response tied to the API inventory

Incident response triggers upon detecting signs of compromise, abuse, data exposure, anomalous authentication failures, or dependency compromise.

The catalog tells responders:

- Which endpoints are public or partner-facing.
- Owners and individuals authorized to modify routes/policies.
- Impacted consumers and tenants.
- Processed data and retention policies.
- Active authentication/key versions.
- Dependencies to inspect or contact.
- Where dashboards, logs, audits, and runbooks live.

### 10.1. Classifying API incidents

| Incident type | Example | Response priority |
|---|---|---|
| Authentication compromise | Leaked JWT signing key or API key | Revoke/rotate, inspect tokens/traffic |
| Authorization failure | BOLA, tenant isolation bypass | Block endpoint/action, identify accessed data |
| Data exposure | Responses leaking excess PII or unauthorized exports | Restrict access, preserve request/response evidence |
| API abuse | Credential stuffing, scraping, resource exhaustion | Rate-limit, challenge, enforce quotas, protect dependencies |
| SSRF/outbound abuse | API calling internal URLs or metadata endpoints | Block egress, preserve DNS/network evidence |
| Webhook compromise | Signature bypass, replay, queue poisoning | Controlled ingress/consumer shutdown, verify events |
| Gateway/config compromise | Unexpected public route or altered WAF | Restore config, verify origins and traffic |
| Dependency compromise | Compromised provider, database, broker, or KMS | Isolate integration and coordinate with owner/provider |

### 10.2. Incident severity

Severity should weigh:

- Whether sensitive data was read or exfiltrated.
- Whether irreversible data changes or transactions occurred.
- Whether credentials held broad privileges or single-operation scope.
- How many tenants/consumers/regions are impacted.
- Whether activity is ongoing.
- Signs of persistence or lateral movement.
- Contractual/regulatory notification requirements.

Do not judge solely by request volume. One successful request reading another tenant's financial data can be far more severe than thousands of requests blocked by the WAF.

## 11. Incident workflow: detect, triage, contain, recover

### 11.1. Detect and triage

Detection sources:

- Anomalous 401/403/404/429 rates.
- Access patterns exceeding baseline.
- Unusual cross-tenant authorization denials or successes.
- Tokens/keys/certificates used from unfamiliar environments/networks.
- WAF, gateway, service mesh, or egress alerts.
- Spikes in queue backlog, duplicate events, or DLQ volume.
- Unusual secret manager/KMS access.
- Provider reports of abuse or credential compromise.

Triage:

1. Open an incident ID and assign an incident commander.
2. Record detection time, alert source, and initial scope.
3. Look up API ID, endpoint, owner, and consumers in the inventory.
4. Identify running contract, implementation, policy, and key versions.
5. Identify affected tenants/objects/data classes.
6. Inspect ongoing traffic and impacted dependencies.
7. Set severity and choose containment actions.

### 11.2. Preserve evidence

Collect before retention expiration or runtime changes destroy data:

- Gateway/WAF access logs, routes, and rule versions.
- Application logs, traces, audits, and request/operation IDs.
- Authentication/authorization decisions, issuer, `kid`, policy version.
- Database transactions/audits and queue offset/retry/DLQ metadata.
- Secret manager/KMS access events and secret/key version references.
- DNS, TLS, network flows, and upstream provider request IDs.
- Deployment/image digests, configs, and feature flag versions.

Record source, query/filter, time range, collector, timestamp, hash, and storage location. Keep originals read-only; analyze working copies. Redact PII/secrets in working copies without altering restricted originals when evidentiary integrity is required.

### 11.3. Contain

Choose actions matching the incident type and blast radius:

- Disable the exploited route or method.
- Tighten WAF/gateway policies or rate limits.
- Revoke API keys, tokens, certificates, or signing keys.
- Revoke sessions/refresh-token families.
- Block egress destinations or isolate workloads.
- Pause consumers/queue subscriptions capable of producing side effects.
- Restrict affected tenants or operations.
- Block direct origin access if the gateway is the trust boundary.

Containment actions must log actor, timestamp, incident ID, change ID, policy/config version, and outcome. Never replay queues or retry financial operations before verifying operation states.

### 11.4. Eradicate and recover

- Patch the root cause and add regression tests.
- Rotate impacted credentials/keys at the issuer/provider.
- Verify every instance/region received new keys/policies.
- Restore routes via canary rollout.
- Reconcile databases, queues, providers, and business states.
- Verify tenant isolation, authorization, and validation.
- Monitor traffic, error rates, abuse signals, and dependency health.
- Reopen endpoints upon owner/security approval per severity.

### 11.5. Post-incident

- Reconstruct timelines from independent sources.
- Determine affected consumers, tenants, objects, and data.
- Separate verified facts from hypotheses.
- Assess credential, key, and policy exposure.
- Document evidence gaps and retention limits.
- Create action items with owners and deadlines.
- Update catalogs, runbooks, threat models, and version histories.
- Evaluate deprecating or retiring legacy APIs if they contributed to risk.

## 12. Linking evidence to versions and inventory

During an investigation, a request ID alone is insufficient. You must know which contract, implementation, policy, and dependency versions handled the request.

| Evidence field | Used to identify |
|---|---|
| API ID and operation ID | Called API/endpoint |
| Contract version | Published schema and semantics |
| Implementation release/image digest | Actual running code |
| Gateway route/config version | Routing, TLS, and edge policies |
| Authorization policy version | Allow/deny rules |
| Issuer, audience, `kid` | Trust source and verification key |
| Secret/key version reference | Credential/key metadata used |
| Schema/event version | Published/consumed messages |
| Dependency/provider API version | Upstream contract |
| Consumer/client ID | Caller or client group |
| Tenant/object reference | Data and object scope |
| Deployment/config change ID | Potentially related changes |

Versions must be recorded at request time or be deterministically reconstructible. Knowing only the current version post-incident is insufficient if deployments or policies changed in between.

## 13. Sample API inventory record

Abbreviated YAML example for an endpoint:

~~~yaml
api:
  id: billing-invoices
  service: billing-service
  owner:
    business: finance-platform
    technical: billing-oncall
    security: api-security
  lifecycle: active
  contract:
    version: v2
    openapi: contracts/billing-v2.yaml
    implementation: billing-service-2026.11.18.3
    policy: authz-billing-42
  exposure: partner
  consumers:
    - id: partner-portal
      owner: partner-integrations
      version: v2
  endpoints:
    - operationId: getInvoice
      method: GET
      route: /v2/invoices/{invoiceId}
      data:
        classification: confidential
        tenantScoped: true
        fields: [invoice-summary]
      authentication:
        scheme: oauth2-bearer
        issuer: trusted-issuer
        audience: billing-api
      authorization:
        function: invoice:read
        objectPolicy: invoice-tenant-owner
      controls:
        rateLimitProfile: partner-read
        maxResponseBytes: 1048576
      dependencies:
        - invoice-database
      operations:
        dashboard: billing-api-overview
        runbook: billing-api-incident
~~~

This is an illustrative structure, not a mandatory standard schema. Never put secret values in the catalog; issuer, audience, policy, and dependency references must point to managed configuration. Catalogs require validation and owner reviews to avoid becoming stale documentation.

## 14. Sample version lifecycle record

~~~yaml
apiId: billing-invoices
contractVersion: v1
lifecycle: deprecated
releasedAt: 2025-05-01
deprecatedAt: 2026-08-01
sunsetAt: 2027-01-31
replacement: billing-invoices/v2
owners:
  technical: billing-oncall
  consumer-migration: partner-integrations
consumers:
  active: 3
  migrated: 7
  exceptions:
    - consumer: legacy-batch
      owner: finance-operations
      expiresAt: 2026-12-15
security:
  policyVersion: authz-billing-42
  knownLimitations:
    - legacy-scope-model
~~~

This example shows that contract version and policy version are distinct metadata fields. If v1 has security limitations, the catalog must document them alongside a remediation plan; never use deprecation as an excuse to stop monitoring legacy endpoints.

## 15. CI/CD and governance

Versioning and inventory must be enforced within the development workflow, not updated only as an afterthought post-release.

### 15.1. Pull request checks

- OpenAPI/AsyncAPI linting and schema validation.
- Contract diffs and breaking-change detection.
- New endpoints declare an owner and API ID.
- Endpoints declare authentication requirements or an approved public exception.
- Function/object authorization references are present.
- Data classification and retention are declared.
- Rate limits, payload sizes, and idempotency are defined for relevant operations.
- Dependencies and consumers are updated.
- Security tests cover BOLA, tenant isolation, mass assignment, and error behavior.
- Version/deprecation metadata is valid.

### 15.2. Release gates

Before production:

1. Security review for new endpoints/actions or permission changes.
2. Contract compatibility tests with critical consumers.
3. Integration tests across gateway and application.
4. Authorization tests at function and object levels.
5. Abuse/resource limit tests.
6. Redaction verification on logging/audit/trace fields.
7. Runbooks, dashboards, and on-call owners exist.
8. API inventory is updated and linked to release/config versions.

### 15.3. Runtime governance

Post-release:

- Compare live routes against the catalog.
- Detect ownerless endpoints.
- Detect traffic on retired versions.
- Detect security policy drift.
- Track consumer migrations.
- Review credential/key rotations and dependency health.
- Alert when audit/telemetry pipelines are disrupted.

## 16. Testing the reference architecture

| Test category | Scenario | Expected outcome |
|---|---|---|
| Inventory completeness | Gateway exposes a route missing from catalog | Finding created with assigned owner |
| Ownership | Active API lacks technical/security owner | Release gate rejects or requires time-bound exception |
| Endpoint security | New endpoint lacks auth policy | Blocked from publishing absent approved public exception |
| Object authorization | Swapping object ID to another tenant | Cannot read/modify out-of-tenant data |
| Version compatibility | Removing a field in active consumer use | Breaking change detected |
| Security compatibility | v2 accidentally drops scope or object policy | Security tests fail |
| Deprecation | Deprecated version still receives traffic | Consumer/owner identified and alerted |
| Zombie API | Retired route still reachable | Detected and handled per decommission plan |
| Policy version | Policy changed between incident and investigation | Exact version at request time reconstructible |
| Incident evidence | Request traverses gateway/app/DB/queue | Correlation and evidence link cleanly |
| Containment | Key revoked or route disabled | Propagation verified across all instances/regions |
| Recovery | Endpoint reopened after remediation | Regression/security tests pass |
| Dependency failure | Provider/broker/KMS fails | Degraded behavior matches policy, no unintended fail-open |
| Audit integrity | Workload attempts to delete audits | Blocked or independent copy preserved |

### 16.1. Deprecation drill

Pick an API version with multiple consumers. Measure traffic, contact owners, emit deprecation warnings, track migration, and disable via canary. Verify unmigrated consumers are identified and exceptions carry expiries. Confirm the route is actually disabled at both edge and origin, not merely marked in the catalog.

### 16.2. Incident drill

Scenario: a partner uses an old API key to call an export endpoint; the key appears in a job log; endpoint v1 remains public with overly broad permissions.

The team must:

1. Query the API inventory to identify owner, consumer, data class, and dependencies.
2. Identify key ID, scopes, version, and endpoints/tenants used.
3. Preserve gateway, app, audit, and provider evidence.
4. Revoke the key at the issuing system and verify propagation.
5. Restrict the export endpoint or switch to a tighter policy.
6. Assess exported data and impacted tenants.
7. Migrate the consumer to the newer version with least-privilege permissions.
8. Decommission v1 after confirming zero valid consumers remain.
9. Add regression tests and update inventory/runbooks.

## 17. Operational metrics and security posture

Tracking metrics shows whether the inventory and version lifecycle are genuinely maintained:

- Percentage of APIs/endpoints with owners and security contacts.
- Percentage of endpoints with contracts and data classifications.
- Count of shadow/zombie APIs discovered.
- Count of deprecated versions still receiving traffic.
- Count of unmigrated consumers and expired exceptions.
- Percentage of endpoints with function/object authorization tests.
- Percentage of requests with correlation IDs and audits on sensitive actions.
- Time to detect route/policy drift.
- Time to revoke credentials and propagate to all regions.
- Time to determine blast radius after an incident.
- Percentage of incidents with evidence manifests and timelines.
- Count of dependencies lacking owners or runbooks.

Do not game metrics to make numbers look good. For instance, marking every endpoint retired does not reduce risk if routes still serve traffic. Pair catalogs with runtime discovery and real checks.

## 18. Common mistakes

- **Inventory lists only base URLs:** lacks methods, operations, data, permissions, and consumers.
- **Relying solely on OpenAPI:** contracts can diverge from deployed routes.
- **Missing owners:** during an incident, no one knows who has authority and responsibility to act.
- **Missing consumer inventory:** deprecations or security changes cause unexpected outages.
- **Conflating contract version with policy version:** impossible to reconstruct which rules applied.
- **Versioning only paths:** schemas, events, keys, configs, and dependencies go unmanaged.
- **Assuming all schema changes are compatible:** semantics or security behavior may have shifted.
- **Keeping legacy APIs indefinitely:** unowned endpoints remain active attack surface.
- **Disabling routes only in the catalog:** gateways or origins continue serving endpoints.
- **Not detecting shadow APIs:** unreviewed endpoints remain reachable.
- **Not recording versions in audits:** unable to determine which code/policy processed a request.
- **Containment without verifying propagation:** one region still accepts old keys or policies.
- **Replaying queues during investigation:** creates extra side effects and corrupts evidence.
- **Relying on aggregate metrics for conclusions:** lacks request-level evidence.
- **Failing to update inventory post-incident:** the same weakness can reappear.

## 19. Pre-release checklist

- [ ] APIs, services, endpoints, and operations have stable IDs.
- [ ] Every API has a business owner, technical owner, and security contact.
- [ ] Inventory documents consumers, environments, exposure, and lifecycle states.
- [ ] Endpoints record data classification, read/write/export behavior, and tenant boundaries.
- [ ] Authentication, function permissions, and object policies are declared separately.
- [ ] Dependency map covers relevant databases, queues, providers, identity, secret managers, and KMS.
- [ ] Contract, schema, policy, implementation, config, and key versions are distinguished.
- [ ] OpenAPI/AsyncAPI specs are linted, reviewed, and contract-tested in CI.
- [ ] Breaking changes and security changes undergo consumer impact assessment.
- [ ] Deprecations include replacements, migration guides, deadlines, and owners.
- [ ] Shadow/zombie/undocumented APIs are detected via runtime discovery.
- [ ] Retired routes are disabled at gateway and origin, not only updated in the catalog.
- [ ] Request/audit records capture API ID, operation ID, and active versions at processing time.
- [ ] Incident runbooks link endpoints, owners, consumers, dependencies, and evidence sources.
- [ ] Procedures cover evidence preservation, containment, revocation, recovery, and post-incident review.
- [ ] Key/policy revocations are verified across all instances/regions.
- [ ] CI includes security tests for authentication, BOLA, tenant isolation, abuse, and error behavior.
- [ ] Dashboards/alerts monitor version drift, consumer migration, and dependency health.
- [ ] Inventory is updated after releases, incidents, and decommissions.

Versioning, inventory, and incident response form a continuous API governance system. Inventory exposes the attack surface and accountable owners; versioning tracks which contracts, policies, and implementations are in force; incident response uses that data to contain and recover verifiably. When all three capabilities are linked at the endpoint, object, and business-flow levels, organizations can evolve APIs more safely and respond to incidents faster and more accurately.
