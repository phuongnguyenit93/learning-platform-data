# Inventory, owner, contract, and version checklist

## 1. Pre-deployment API goals

An API should only be promoted to production when the organization can answer four questions:

1. **Inventory:** Which APIs, operations, and access paths actually exist?
2. **Owner:** Who is responsible for functionality, contract, security, and operations?
3. **Contract:** Have the client and server agreed on structure, semantics, authentication, authorization, and errors?
4. **Version:** Which versions are supported, which clients are using them, and what is the plan for retiring old versions?

Missing any of these four parts increases deployment risk. A route absent from the inventory can bypass review; an unowned endpoint can go unpatched; an unmanaged contract can drift between gateway and service; an old version can remain public even after being considered retired.

This checklist applies to REST/HTTP APIs, GraphQL, gRPC, webhooks, and asynchronous APIs. You must inventory public, partner, internal, admin, mobile/backend, service-to-service APIs, as well as gateway- or framework-generated endpoints.

## 2. Inventory is not just a list of URLs

An API inventory is a queryable record of the API surface being developed, deployed, and consumed. A URL alone is not enough to describe a function. The same path can have multiple HTTP methods, permissions, request schemas, side effects, and versions.

For example:

| Operation | Method/path | Function | Permission |
|---|---|---|---|
| getUser | GET /api/users/{id} | Read user profile | users:read |
| updateUser | PATCH /api/users/{id} | Update user profile | users:update |
| disableUser | POST /api/users/{id}/disable | Disable user | users:disable |
| exportUsers | POST /api/users/export | Export data | users:export |

The inventory must record resolved operations/routes, not just controllers or base paths. For GraphQL, record sensitive queries/mutations or resolvers; for gRPC, record service/method; for webhooks, record sender, event type, and receiver; for event APIs, record topic, schema, and producer/consumer.

## 3. Distinguish inventory layers

At a minimum, maintain the following layers:

| Layer | Contents | Control question |
|---|---|---|
| Service inventory | Service, workload, owner, environment | Who operates the service? |
| API surface inventory | Host, route, method, protocol, exposure | Which paths can be called? |
| Operation inventory | Function, permission, side effect | What can the caller do? |
| Data inventory | Object, tenant scope, classification | What data is returned or modified? |
| Contract inventory | OpenAPI, protobuf, AsyncAPI, schema | What are the approved shape and semantics? |
| Version inventory | API version, contract version, lifecycle | Which versions are supported? |
| Consumer inventory | Client, partner, service, SDK | Who depends on the API? |
| Runtime inventory | Routes and versions receiving traffic | What is actually running in production? |

Link these layers using stable IDs. Do not use display names or raw URLs as unique keys because names can change, routes can be rewritten, and paths can contain object IDs.

## 4. Minimum API inventory fields

Each API or operation should include the following fields:

| Group | Recommended fields |
|---|---|
| Identity | API ID, service ID, operation ID, display name |
| Protocol | REST/HTTP, GraphQL, gRPC, webhook, event/message |
| Route | Host, base path, method, route template, protocol |
| Exposure | Public, partner, internal, admin, private network |
| Environment | Dev, test, staging, production |
| Owner | Business owner, technical owner, security contact, on-call |
| Contract | Artifact URI/version, format, canonical hash |
| API version | Exposed version and version negotiation rules |
| Lifecycle | Draft, active, deprecated, sunset scheduled, retired |
| Authentication | Scheme, issuer, audience, client identity |
| Authorization | Required permission/scope, object/tenant policy |
| Data | Data classification, PII/sensitive fields, retention |
| Dependencies | Upstream, downstream, database, queue, external provider |
| Consumer | Client/partner/service ID and owner |
| Operations | Rate limit, quota, timeout, payload/page limit |
| Reliability | SLO, availability tier, retry/idempotency semantics |
| Deployment | Build, gateway route version, policy version |
| Review | Last reviewed, next review, approval/evidence links |

Not every field applies to every protocol. When a field does not apply, explicitly mark it `not-applicable` or leave it blank according to the defined schema; do not fill in guessed data.

## 5. Discover actual APIs

Initial inventories are usually incomplete. Combine multiple sources:

- OpenAPI/Swagger, protobuf, AsyncAPI, and schema registries.
- Source code routes/controllers/resolvers/interceptors.
- API Gateway, ingress, load balancer, and service mesh configurations.
- DNS, certificate, and public hostname inventories.
- Deployment manifests, service discovery, and runtime metadata.
- Access logs, metrics, traces, and API discovery tooling.
- Client SDKs, mobile apps, partner registries, and integration documents.
- Security scans, DAST, penetration tests, and incident history.

Do not treat any single source as the absolute truth. OpenAPI may miss legacy routes; source code may contain unexposed controllers; gateways may route to different services; runtime may still expose an endpoint from an old configuration.

### 5.1 Compare declared vs. observed APIs

Cross-check:

| Declared | Observed | Signal requiring action |
|---|---|---|
| In contract | Receiving traffic | Published and active API |
| In contract | No traffic | Possibly unused, dormant client, or stale spec |
| Not in contract | Receiving traffic | Shadow/undocumented API, route drift, or scanning |
| In gateway | Upstream missing | Stale route or broken deployment |
| Not in gateway | Service still exposed | Direct upstream/bypass surface |

Traffic does not prove an API is legitimate. Requests may be scans or abuse. Verify the owner, route, and caller before adding an observed endpoint to the supported catalog.

## 6. Classify exposure and risk level

Explicitly record which category each API belongs to:

- **Public:** any Internet client can connect.
- **Partner:** only registered clients/partners.
- **Internal:** only workloads or users within the organization.
- **Admin/management:** modifies configuration, permissions, secrets, or operations.
- **Webhook receiver:** receives events from external systems.
- **Async/event:** consumes or publishes messages via a broker.

Exposure is not authorization. An API on a private network still requires workload authentication and permission checks. A public API does not necessarily permit anonymous operations.

Assess risk based on data and actions:

| Impact level | Example | Controls requiring attention |
|---|---|---|
| Low | Public metadata, minimal health summary | Abuse control, caching, availability |
| Medium | User profile, internal search | Authentication, object/tenant authorization, privacy |
| High | Export, billing, approval, account disable | Dedicated permissions, audit, rate/quota, idempotency |
| Critical | Secret rotation, role assignment, payment/refund, security config | Strong authentication, least privilege, approval, alerting, and rollback |

Classification must reflect actual impact, not just endpoint names or network location.

## 7. Owners must be clearly identified

Every API needs an accountable individual or group. A generic team name is insufficient without contact details and an escalation path.

Distinguish the following roles:

| Role | Responsibilities |
|---|---|
| Business owner | Purpose, consumers, SLA, and lifecycle |
| API/product owner | Contract, usability, versioning, and deprecation |
| Technical/service owner | Code, deployment, runtime, dependencies, and reliability |
| Security owner/contact | Threat model, authz, data handling, findings, and exceptions |
| Data owner/steward | Classification, purpose, retention, and sharing |
| Consumer owner | Client-side migration and compatibility |
| On-call/operations | Monitoring, incidents, and rollback |

One person may hold multiple roles in a small team, but each responsibility must still be recorded separately so nothing is overlooked.

## 8. RACI for API changes

Before releasing a breaking or security-sensitive change, determine who is Responsible, Accountable, Consulted, and Informed:

| Activity | Business/API owner | Service owner | Security | Consumer owner | Operations |
|---|---|---|---|---|---|
| Define function/contract | A/R | R | C | C | I |
| Approve auth/data policy | C | R | A/R | I | C |
| Contract compatibility review | A | R | C | R/C | I |
| Rollout/rollback | I | A/R | C | I | R |
| Deprecation/sunset | A/R | R | C | R | C |
| API incident handling | C | R | R/C | I | A/R per procedure |

This matrix is a template. Organizations must adapt it to their actual governance and ensure each activity has exactly one Accountable owner.

## 9. Check ownership before deployment

- Primary and backup owners are active.
- Contact/on-call channels match the criticality level.
- Owners have access to required dashboards, logs, and deployment controls.
- Security contact knows what data the API processes and what public surface it exposes.
- Data owner has confirmed purpose of use/sharing if the API handles sensitive data.
- Consumer owner is registered if clients/partners depend on the API.
- An escalation path exists when an owner is unavailable or a team is dissolved.
- A next review date and ownership handover process are defined.

Do not set a production API to active without an accountable owner. If ownership is undetermined, keep the deployment unapproved or grant a time-bound exception with a temporary accountable owner.

## 10. Contract as the approved source of truth

The API contract describes how consumers interact with the provider. Depending on the protocol, the artifact may be:

- OpenAPI for HTTP/REST.
- GraphQL schema for queries, mutations, and subscriptions.
- Protobuf/service definitions for gRPC.
- AsyncAPI and schema formats for messages/events.
- Webhook event catalog and signature/retry contract.

Contracts must be version-controlled, reviewed, and linked to source/builds. Do not leave contracts solely in wikis or unversioned documents.

Contracts do not consist only of fields and types. For API security, they must describe:

- Authentication scheme and token audience/issuer.
- Required scopes/permissions per operation.
- Object/tenant access assumptions.
- Validation constraints and maximum sizes.
- Error statuses/codes and retry behavior.
- Idempotency and side effects.
- Rate/quota limits and pagination.
- Data classification and allowed response fields.
- Deprecation/versioning policy.

OpenAPI security requirements describe security schemes at the contract level, but they do not prove the implementation enforces object-level authorization. Additional policy review and testing are required.

## 11. Version control and contract artifacts

Every contract change requires:

1. A pull request or change request with an owner.
2. A readable diff against the released version.
3. Compatibility classification.
4. Security/data impact review.
5. Appropriate provider tests and consumer contract tests.
6. Contract artifact stored alongside build/release metadata.
7. Approval and timestamp.

Example metadata attached to an artifact:

~~~yaml
serviceId: customer-api
operationGroup: customer-profile
apiVersion: v2
contract:
  format: openapi
  artifact: contracts/customer-api-v2.yaml
  artifactVersion: 2.4.1
  sha256: 7f2c...
ownership:
  business: customer-platform
  technical: customer-api-team
  security: security-engineering
lifecycle: active
~~~

This is an illustrative structure, not a mandatory registry schema. Hashes must be computed from the canonicalized artifact or actual release file; never enter fake hashes into production inventory.

## 12. Distinguish API version, contract version, and build version

Three concepts are frequently confused:

| Version | Description | Example |
|---|---|---|
| API version | Version selected by the consumer or exposed by the route | /v2/customers |
| Contract version | Reviewed artifact/schema version | OpenAPI 2.4.1 |
| Build/release version | Deployed code/artifact version | 2026.11.18.3 or commit SHA |

OpenAPI `info.version` is typically the team's documentation/API version by convention; it does not automatically mean the route path must contain the same string. Define a clear mapping between API version, contract artifact, and deployed build.

For example, a single build may serve both `/v1` and `/v2` simultaneously, with each route mapping to its own contract and policy. One contract version may span multiple non-breaking bug-fix builds. Do not use a build number as an API version if clients have no stable semantics to rely on.

## 13. Versioning strategy

Common approaches:

| Approach | Example | What must be managed |
|---|---|---|
| URI path | /api/v2/orders | Clear; routes and gateway must map accurately |
| Header | API-Version: 2 | Client/gateway must resolve the header consistently |
| Media type | Accept: application/vnd.example.v2+json | Content negotiation and cache keys |
| Schema/message version | Event schema version | Producer/consumer compatibility and replay |

Choose one consistent strategy per API family. Do not allow clients to pass arbitrary versions to trigger older code paths or weaker policies.

Versions must be resolved at a trusted boundary and recorded in telemetry. If a version is unsupported, return an error per the contract—do not silently fall back to the nearest version if doing so alters semantics or security policy.

## 14. Classify contract changes

Every change should be evaluated for consumer compatibility:

| Change | Typical impact | Handling |
|---|---|---|
| Add optional request field | May be compatible if server/client handle unknown fields properly | Test parser and validation |
| Add required request field | Breaking for older clients | New version or migration |
| Remove/rename request field | Breaking if clients still send it | Measure usage, deprecate, and migrate |
| Add response field | Can break strict deserializers | Test client behavior |
| Remove response field | Breaking for clients reading it | Migration/new version |
| Change type/format | Usually breaking | New version or adapter |
| Add enum value | Older clients may not recognize it | Define unknown-value handling |
| Narrow enum | Can break clients | Measure consumers and migrate |
| Change validation rule | May reject previously valid requests | Compatibility test |
| Change status/error semantics | Can cause incorrect client retries | Contract review |
| Change auth scope/audience | Security and compatibility impact | Security approval |
| Change tenant/object semantics | Risk of unauthorized data access | Mandatory security/domain review |

Additive does not always mean backward-compatible. Clients using strict schemas, exhaustive enum switches, or custom validators can fail when new fields or values appear.

## 15. Security contract checks

Before deployment, review each operation:

- Is authentication mandatory or is anonymous access allowed?
- Are issuer, audience, signature algorithm, and token lifetime correct?
- What are the required permissions/scopes?
- Are object ownership and tenant isolation checked?
- Which fields are client-writable and which are server-writable only?
- Is there any mass assignment or property-level exposure risk?
- Are request size, page size, filter depth, and batch size bounded?
- Can the endpoint call external URLs or create an SSRF risk?
- Do file uploads, webhooks, exports, and async jobs have dedicated policies?
- Do error responses leak stack traces, SQL, paths, or secrets?
- Do audit events include principal, action, object, and outcome?

Do not compare schemas alone. A field can keep the same type while its semantics shift from a display label to a permission flag; that is a security-sensitive change even if the OpenAPI diff is tiny.

## 16. Check consumers and dependencies

Every active API should track which consumers use it:

| Consumer | Type | Required information |
|---|---|---|
| Web frontend | First-party | Owner, release, API version |
| Mobile app | First-party | App version, minimum supported version |
| Partner | External | Organization, technical contact, credential/client ID |
| Internal service | Workload | Service identity, owner, deployed version |
| Batch/worker | Async | Schedule, queue/topic, schema version |
| Third-party integration | External | Contract, data sharing, retry behavior |

Do not treat `User-Agent` or self-reported headers as verified consumer identity. Use OAuth client IDs, mTLS identities, registered API key IDs, or workload identities; client version metadata is only a supplementary signal.

Record upstream/downstream dependencies: which upstreams the API calls, which events it publishes, which databases it uses, and which secret/external providers it relies on. When changing a contract, know both producers and downstream consumers.

## 17. Pre-deployment client compatibility checks

- Consumers are listed and have owners.
- Client SDK/app versions are known where applicable.
- Contract diff has been classified.
- Consumer contract tests or compatibility tests have run.
- Do clients handle unknown response fields and enum values per contract?
- Are retry/backoff and idempotency compatible?
- Are clients still sending deprecated fields?
- Are there unidentified consumers or traffic on old versions?
- Have partners been notified if changes affect integrations?
- Are a migration guide and transition timeline available?

If every consumer cannot be tested, explicitly document unverified scope, risk scope, and owner sign-off. Do not mark as compatible simply because provider unit tests pass.

## 18. Deprecation and sunset

Deprecation announces that a version/operation will no longer be recommended or supported. Sunset is the scheduled date when serving stops. Manage these two milestones separately.

The inventory should record:

- Deprecated version/operation.
- Announcement date.
- Sunset date/time and timezone.
- Replacement version/operation.
- Affected consumers/owners.
- Migration guide.
- Rationale and security impact.
- Approved exceptions, approver, and expiration date.

Use the `deprecated` field in OpenAPI and the `Sunset` header per RFC 8594 where appropriate. Metadata only works if clients/partners are notified and gateways/services enforce the lifecycle as planned.

Do not retire a version merely because deprecation was announced. Measure traffic and confirm critical consumers have migrated. Conversely, do not extend an old version indefinitely if it lacks security fixes or retains a weak auth policy.

## 19. Old versions are a security surface

Old versions may:

- Lack newer object-level authorization checks.
- Use overly broad scopes or legacy issuers/audiences.
- Return sensitive fields removed from newer versions.
- Bypass validation, rate limits, or tenant context.
- Route to unpatched legacy upstreams.
- Lack current audit logging or security headers.

Therefore, version inventory must include security posture:

| Version | Lifecycle | Security posture | Decision |
|---|---|---|---|
| v3 | Active | Current policy | Continue support |
| v2 | Deprecated | Has migration path, still patched | Monitor consumers and sunset |
| v1 | Sunset scheduled | Missing some newer controls | Block new consumers, enforce migration deadline |
| v0/internal-old | Retired | No longer supported | Route must be closed |

The table above is illustrative. Never leave a retired version exposed via direct upstream or legacy gateway routes. Any exception requires an owner, risk acceptance, expiry, and compensating controls.

## 20. Inventory for asynchronous and event APIs

Do not inventory HTTP endpoints alone. For message/event APIs, record:

- Topic/queue/subject and exposure.
- Producer service/operation.
- Consumer group/service and owner.
- Event name, schema format/version, and compatibility mode.
- Tenant/security context inside messages.
- Producer authentication/integrity.
- Retention, replay, and dead-letter policies.
- Retry, idempotency, and ordering semantics.
- Data classification and retention.

Consumers may replay old messages days or months later. When retiring a schema version, check broker retention, archives, DLQs, and backfill workflows. A new schema compatible with current messages can still break replay of historical data.

For webhooks, also inventory signing key/secret references, signature algorithms, timestamp tolerance, retry schedules, event IDs, and receiver owners. Never store actual secrets in the inventory.

## 21. Contract diff and CI/CD gate

Every pull request modifying an API should pass through a pipeline:

~~~text
Contract change
      |
      v
Parse and normalize artifact
      |
      v
Compare with released contract
      |
      v
Classify compatibility and semantic changes
      |
      v
Check inventory, owner and lifecycle
      |
      v
Check auth/data/security policy
      |
      v
Provider + consumer contract tests
      |
      v
Approval for breaking/high-risk change
      |
      v
Deploy canary and verify runtime mapping
~~~

CI gates should block or require approval when:

- A new operation lacks an owner or permission.
- A public/admin route is not registered in the inventory.
- The contract hash is not linked to the build.
- A breaking change lacks a version/migration plan.
- A security scheme is removed or scopes are broadened without approval.
- A response schema adds a field classified as sensitive.
- A retired API still has an active route.
- Consumer contract tests fail.
- Version negotiation has an ambiguous fallback.

Do not rely solely on a diff tool. Tools can detect field/type changes, but struggle to understand semantics, tenant isolation, or permission shifts. Security-sensitive changes require owner and security review.

## 22. Post-deployment runtime verification

After deployment, verify alignment between:

- Gateway routes/versions and the API inventory.
- Service build and the contract artifact hash.
- Runtime policy and permission/security metadata.
- Upstream targets and service owners/environments.
- Client traffic and supported/deprecated versions.
- Error/validation rates and the baseline.
- Response schema sampling and the contract.
- Consumer/schema registry and the producer version.

Every request should carry route/operation ID, API version, deployed build, and request ID in telemetry. Never log tokens, raw payloads, or PII solely to prove version usage.

If gateway and service are running mismatched contract hashes unintentionally, halt rollout or investigate before expanding traffic. If a retired version still receives requests, identify callers and access paths; do not automatically allow them just because traffic originates from a private network.

## 23. Inventory update lifecycle

Keep the inventory updated throughout the lifecycle:

1. **Design:** create API/operation IDs, owner, exposure, contract draft, and permissions.
2. **Review:** security/data owners confirm policy, classification, and consumer impact.
3. **Build:** attach contract hash and test evidence to the artifact.
4. **Deploy:** register deployed route/version/build/policy.
5. **Operate:** collect observed traffic, consumer data, and drift signals.
6. **Change:** update contract/version/lifecycle through review.
7. **Deprecate:** record sunset date, migration guide, and consumer owners.
8. **Retire:** remove unused routes, credentials, DNS/certificates, or subscriptions.
9. **Archive:** retain contracts and required evidence per retention policy.

Do not delete historical version records from the inventory. History aids incident investigation, identifies which consumers called which versions, and proves routes were retired.

## 24. Sample inventory record

Condensed example for a REST API:

~~~yaml
apiId: customer-profile-api
serviceId: customer-service
protocol: https-rest
exposure: partner
environment: production
owners:
  business: customer-platform
  technical: customer-service-team
  securityContact: api-security
contract:
  format: openapi
  artifact: contracts/customer-profile-v2.yaml
  version: 2.1.0
  hash: sha256:<computed-at-build>
versions:
  - value: v2
    lifecycle: active
  - value: v1
    lifecycle: deprecated
    sunsetAt: 2027-03-31T17:00:00Z
operations:
  - operationId: getCustomer
    method: GET
    path: /api/v2/customers/{customerId}
    permission: customers:read
    dataClassification: confidential
    objectPolicy: tenant-scoped
    ratePolicy: partner-and-tenant
consumers:
  - clientId: partner-client-42
    owner: partner-integration-team
    supportedVersions: [v1, v2]
deployment:
  build: <build-id>
  gatewayRouteVersion: <gateway-config-id>
  policyVersion: <authorization-policy-id>
~~~

This is an illustrative example. `sunsetAt` and `hash` must be real approved/computed values; placeholders must never be treated as production values. Protect the inventory itself because it can expose internal hostnames, admin routes, owners, data classifications, and dependencies.

## 25. Protect the inventory itself

An API inventory is a sensitive asset because it centralizes attack surface details. Apply:

- Authentication and role-based access for viewers/editors.
- Only owners/governance roles may modify lifecycle and contract metadata.
- Audit changes to owners, exposure, versions, permissions, and sunset dates.
- Never store credentials, private keys, tokens, or secret values.
- Use secret references/identifiers if linking to a secret manager is required.
- Classify internal routes and management endpoints.
- Restrict exporting or making the full inventory public.
- Appropriate retention/version history and backups.
- Control automated integrations writing to the inventory to prevent forged data.

Do not use the API inventory as a runtime authorization source without proper synchronization, validation, and availability guarantees. Runtime policies require separately built/released and verified artifacts.

## 26. Required evidence in deployment review

Before go/no-go, store evidence:

- Inventory record and owner approval.
- Released contract artifact/hash.
- Contract diff and compatibility classification.
- Security review covering authentication, permissions, object/tenant scope, and data fields.
- Provider/consumer test results.
- Version/lifecycle and migration plan.
- Consumer list and partner notifications if required.
- Gateway route/policy diff.
- Deployment build, environment, and rollback target.
- Canary/runtime verification.
- Monitoring dashboards, alerts, and runbooks.
- Exceptions/risk acceptances with owner and expiry.

Evidence must be tied to the specific release. An old review document does not prove the current deployment still matches the contract or policy.

## 27. Go/no-go checklist

### Inventory and exposure

- [ ] Services, APIs, and operations have stable IDs.
- [ ] Routes/methods/protocols and all aliases/versions are inventoried.
- [ ] Contract/source/gateway have been reconciled against the observed runtime surface.
- [ ] Public, partner, internal, admin, and async exposures are classified.
- [ ] Direct upstream and shadow/undocumented APIs have been checked.
- [ ] Data classification and object/tenant scope are documented.

### Ownership and accountability

- [ ] Business owner and technical owner are confirmed.
- [ ] Security contact and data owner are assigned where needed.
- [ ] On-call/escalation path is active.
- [ ] Consumer/partner owners are registered.
- [ ] RACI and approval paths for breaking/security changes are clear.
- [ ] Next review date and ownership transfer process exist.

### Contract and security policy

- [ ] Contract artifact is version-controlled and approved.
- [ ] API version, contract version, and build version are clearly distinguished.
- [ ] Contract describes auth schemes, scopes/permissions, validation, errors, and limits.
- [ ] Object authorization, tenant isolation, and writable/readable fields have been reviewed.
- [ ] Contract diff classifies breaking, additive, and semantic/security changes.
- [ ] Provider/consumer tests pass or any gaps have owner acceptance.
- [ ] Contract hash is linked to build/deployment evidence.

### Version and consumer

- [ ] Version negotiation allows only supported versions.
- [ ] Dependent consumers/clients/partners are identified per version.
- [ ] Unknown consumer traffic has been analyzed.
- [ ] Deprecated versions have sunset dates and migration guides.
- [ ] Retired versions have no active routes at the gateway or direct upstream.
- [ ] Exceptions have an approver, rationale, compensating controls, and expiry.

### Runtime and operations

- [ ] Gateway routes, upstreams, builds, and policies match the inventory.
- [ ] Runtime telemetry includes route ID, API version, build, and request ID.
- [ ] Detection is in place for contract hash/policy/version drift.
- [ ] Dashboards, alerts, and runbooks have owners.
- [ ] Rollback target and contract recovery method are verified.
- [ ] Inventory changes have an audit trail and access control.

## 28. Anti-patterns to avoid

1. **URL-only inventory:** misses methods, functions, permissions, and data scopes.
2. **Trusting OpenAPI alone:** misses legacy, internal, or gateway-generated routes.
3. **No specific owner:** nobody is accountable for patching and deprecation.
4. **Single owner for all APIs without consumer owners:** nobody executes client migrations.
5. **Contract outside version control:** impossible to tell which changes were approved.
6. **Confusing contract version with build version:** clients depend on unstable versions.
7. **Assuming every additive change is safe:** strict clients or semantic shifts can break.
8. **Deprecated without sunset:** old versions linger indefinitely.
9. **Retiring only in docs:** routes remain public at the gateway/upstream.
10. **Trusting client-declared version/identity headers:** easily spoofed.
11. **Ignoring async/webhooks in inventory:** producers/consumers and replay go unmanaged.
12. **Storing real secrets in inventory:** turns the registry into a credential store.
13. **Not reconciling against runtime:** declared surface diverges from actual production.
14. **Not retaining history:** hinders incident investigation and tracking legacy consumers.

## 29. Process when missing inventory or contract drift is detected

When discovering a route without an owner, contract, or version:

1. Identify the actual route/operation from gateway and runtime evidence.
2. Inspect callers, exposure, data classification, and side effects.
3. Assign a temporary owner authorized to handle it.
4. Determine the enforced contract from code/build and client behavior.
5. Evaluate auth/authz, tenant isolation, validation, and data exposure.
6. If the route is unapproved or high-risk, throttle traffic/disable it per the incident/change process.
7. Create an inventory record and reviewed contract artifact.
8. Identify version/lifecycle and affected consumers.
9. Add contract tests, runtime telemetry, and CI gates.
10. Monitor until declared and observed state are synchronized.

Do not automatically delete a route just because it is missing from the inventory; it might be an undocumented production dependency. Determine ownership and impact before retiring.

## 30. Periodic review cycle

An inventory is not a one-time pre-release document. Review periodically and on triggers:

- Before each public/partner API release.
- When adding routes, methods, permissions, sensitive fields, or new consumers.
- When changing auth issuer/audience, gateway, network paths, or tenant semantics.
- After an incident, security finding, or contract drift.
- When owners/teams/services change.
- Before deprecation, sunset, and retirement.
- Periodically based on criticality; admin/high-impact APIs require more frequent reviews.

During reviews, compare declared inventory, deployed configs, and observed traffic; verify owners remain accountable; check consumers on old versions; review expired exceptions; and confirm security policies remain appropriate.

A deployment can only be properly governed when the API surface is discoverable, every function has an accountable owner, contracts are versioned, and consumers know which version they are using. Inventory, ownership, contracts, and versions must link to build/runtime evidence to catch forgotten routes, breaking changes, and legacy APIs left open after support ends.
