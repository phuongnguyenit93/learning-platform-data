# Undocumented endpoint

An undocumented endpoint is an API endpoint that exists or is callable in an environment yet is not fully described in the organization's official documentation, catalog, or interface management processes. The endpoint may be legitimately deployed with outdated docs, used solely by an internal app, created for testing, left over from a migration, or operated by another team unknown to security.

In API attack surface management, undocumented endpoints create gaps in visibility and accountability. Teams may not know what data the endpoint receives, who is allowed to call it, which permissions apply, which backends are affected, or whether it is still needed. Therefore, an endpoint missing from OpenAPI or the API catalog is not automatically a vulnerability, but it is a finding that must be verified and managed.

The goal of finding undocumented endpoints is to uncover API interfaces outside the inventory, identify owners and purpose, inspect exposure and controls, update documentation, and remediate redundant or misexposed endpoints. This activity combines data from source code, gateways, runtime, logs, clients, cloud, and operations teams while keeping testing scope clear to avoid impacting unmanaged services.

## 1. What is an undocumented endpoint?

An API endpoint is a point where a client or another system can send requests to read data, modify state, or trigger an action. Endpoints are typically described by host, path, HTTP method, protocol, schema, authentication mechanism, and processing behavior.

An endpoint is considered undocumented when its descriptive information does not exist, is incomplete, no longer matches runtime, or is not stored where responsible teams can find it. This takes several forms:

- **Undocumented endpoint:** an active route missing from OpenAPI, the API catalog, or design documentation.
- **Shadow API:** an API created and used by a team, product, or vendor outside official API governance processes.
- **Zombie endpoint:** an old endpoint still deployed or receiving requests even though the application has migrated to a newer version.
- **Orphan endpoint:** an existing endpoint with no identifiable owner or accountable unit.
- **Debug/test endpoint:** a route meant for debugging, testing, migration, or operations deployed into an inappropriate environment or left unremoved.
- **Undocumented version:** an old API version or internal variant still active yet absent from the current catalog.

These concepts can overlap. An old route can be both a zombie endpoint and an orphan endpoint. When recording findings, describe the actual observed state and verified cause rather than relying solely on a broad label.

### Why do endpoints lack documentation?

Common causes include:

- Development teams add routes and forget to update OpenAPI or the service catalog.
- Gateways or reverse proxies retain routes after backends have changed.
- Mobile apps, desktop clients, or partners use private APIs that were never registered.
- Endpoints created for migration, operations, or incident troubleshooting were left behind.
- A product team independently deploys services or SaaS integrations outside central governance.
- Legacy API versions are kept alive because old clients still use them.
- Documentation exists, but sits in a separate repository, workspace, or system not yet collected by the inventory team.

## 2. Why do undocumented endpoints expand the attack surface?

An unrecorded endpoint may be excluded from threat modeling, security testing, permission reviews, or change management. This reduces the ability to catch misconfigurations and complicates incident response.

Potential risks include:

- **Unapproved exposure:** internal or debug endpoints may become public via gateways, load balancers, or route rewrites.
- **Inconsistent authentication:** legacy routes may bypass authentication middleware enforced on newer APIs.
- **Broken authorization:** endpoints may access objects or tenants not owned by the caller.
- **Excessive data:** responses may return sensitive extra fields or internal data.
- **Privileged functions:** routes may create users, change roles, export data, run jobs, or alter configurations.
- **Outdated versions:** older endpoints may rely on superseded libraries, token mechanisms, or security logic.
- **Lack of monitoring:** logs, alerts, and owners are unconfigured, delaying response to anomalous requests.
- **Orphan dependencies:** endpoints may continue invoking databases, queues, cloud APIs, or third-party services without business need.

Not every undocumented endpoint is dangerous. A route may be well-controlled and merely lack a documentation page. Risk must be assessed by reachability, functionality, data, identity, permissions, and consequences if abused.

## 3. Distinguishing missing documentation from unauthorized endpoints

When discovering a route absent from the catalog, do not immediately conclude it was created without authorization or must be deleted. First verify whether the endpoint belongs to a managed system, has an owner, serves legitimate callers, and holds corresponding approvals.

| Scenario | Indicators | Verification Direction |
|---|---|---|
| Missing documentation | Route exists in source code and deployments; owner confirms valid function | Add documentation, schema, owner, and controls |
| Shadow API | Deployed by a team or product outside the shared catalog | Identify owning unit, data, and onboarding path into governance |
| Zombie endpoint | Old route still served by gateway or backend | Check remaining callers, dependencies, and decommission plan |
| Orphan endpoint | No identifiable owner or purpose | Check deployment history, IaC, logs, and business units |
| Unauthorized endpoint | Lacks approval, disowned, or configuration violates policy | Escalate to incident/change-violation process per policy |
| Documented elsewhere | Documentation exists but is not synced into main catalog | Link authoritative source and update index |

An endpoint should be retired only after evaluating callers and dependencies, getting confirmation from an owner or authorized decision-maker, and following a proper change plan. If the endpoint poses critical risk, follow organizational authority for incident response or emergency exposure reduction.

## 4. Discovery sources for undocumented endpoints

No single source reveals every existing API. Reconcile declarative, configuration, and runtime sources.

| Source | Can Discover | Points to Note |
|---|---|---|
| API gateway and ingress | Hosts, routes, methods, backend mappings, auth policies | May miss routes accessed directly on backends |
| Reverse proxies / load balancers | Listeners, path rules, rewrites, upstreams | Frontend config may differ from backend routes |
| Routers/controllers in source code | Routes, methods, handlers, middleware | Routes may be undeployed or behind inactive feature flags |
| OpenAPI/Swagger and API catalogs | Published endpoints, schemas, owners | Docs may be stale, omit internal routes, or cover one version |
| Access logs / WAF logs | Actual requests, hosts, paths, methods, statuses, sources | Reflects only traffic traversing that log source in the window |
| APM / tracing | Services, route templates, callers, downstream dependencies | May normalize paths or omit uninstrumented requests |
| Mobile/desktop clients and SDKs | APIs actually called by clients, versions, hosts | Must validate legitimately in test apps and environments |
| IaC / deployment manifests | Ingress, gateways, service routes, hostnames, policies | Desired state may differ from runtime |
| DNS / certificate inventory | Hostnames and related endpoints | DNS does not prove API routes are active |
| Service mesh / service registry | Service-to-service routes, identities, policies | May miss traffic outside the mesh |
| Tickets / change records | Endpoints added for migration, support, or incidents | Info may reside in separate workflows or be expired |
| Operations / partner teams | Operational or integration APIs actually used | Must confirm with technical sources and owners |

### Combining declarative and runtime sources

Source code shows defined routes; gateways show routed paths; access logs show requests that passed through; APM shows observed handlers and dependencies; API catalogs show published interfaces. Comparing these datasets reveals:

- Runtime routes absent from documentation.
- Documented routes that no longer exist or are unreachable.
- Backend routes directly callable to bypass the gateway.
- Endpoints appearing only in one environment or one client version.
- Legacy routes still receiving requests after a replacement version shipped.

Logs are not an exhaustive list. Infrequently used endpoints, scheduled jobs, recovery procedures, or single-partner routes may not appear during the inspected log window. Document the timeframe, environment, and log source when stating coverage conclusions.

## 5. Controlled discovery process

Endpoint discovery must stay bounded to applications, domains, environments, gateways, accounts, and data sources the organization is authorized to inspect. Do not extrapolate scope from a hostname to all infrastructure on the same vendor.

Basic workflow:

1. **Define scope:** list applications, hosts, API gateways, environments, accounts, and excluded assets.
2. **Collect current inventory:** gather OpenAPI specs, API catalogs, routers, gateway routes, and service registries.
3. **Collect runtime evidence:** gather access logs, WAF logs, APM traces, and telemetry over an appropriate window.
4. **Normalize routes:** standardize hosts, path templates, methods, versions, and environments.
5. **Reconcile:** find routes with runtime evidence missing from docs or catalogs.
6. **Verify:** check routes in source/deployments and identify owners, callers, auth, data, and dependencies.
7. **Classify:** missing docs, shadow, zombie, orphan, debug/test, or unauthorized based on evidence.
8. **Assess risk:** evaluate exposure, functionality, permissions, data, and impact.
9. **Assign action:** add documentation, harden, restrict exposure, or decommission through proper workflows.
10. **Re-verify:** validate changes and update inventory, evidence, and status.

Prioritize analyzing existing data before sending active requests. If active discovery is needed to confirm an endpoint, call only authorized routes within defined request counts, test accounts, and test data. Never arbitrarily scan third-party systems or perform write/delete actions just to prove an endpoint exists.

## 6. Normalizing endpoints before comparison

Different sources often represent the same endpoint differently. For example, gateway logs might record `/api/v1/orders/1001`, APM might record `/api/v1/orders/{id}`, and OpenAPI might record `/orders/{orderId}` under server base path `/api/v1`. Without normalization, systems can double-count or miss discrepancies.

Fields to normalize:

- Host or virtual host, including scheme and port when relevant.
- Base path and route template.
- HTTP method, content type, and API version.
- Path parameters and significant query parameters.
- Backend service, handler, or operation.
- Environment, tenant boundary, and exposure.
- Route rewrites or prefixes added/stripped at the gateway.
- Status: active, deprecated, retired, unknown.

Do not use URLs containing concrete IDs as endpoint identifiers. For example, `/users/101` and `/users/202` usually belong to route template `/users/{userId}`. However, if two hosts or two methods differ, keep them as separate entries because callers, permissions, and exposure can differ.

A GraphQL endpoint may have a single URL yet serve many queries, mutations, and subscriptions. In that case, the inventory must supplement with key operations and resolvers; never conclude an entire API has only one behavior based on the `/graphql` path.

## 7. Verifying discovered endpoints

Once a route missing from docs is found, verify using low-impact sources first. The objective is to understand which application owns the route, where it is deployed, whether legitimate callers exist, and what actions it performs.

Verification questions:

- In which source code, gateway, ingress, or deployment does the route appear?
- What are the actual host, path, method, and version?
- Is the endpoint active in production, staging, or internal-only environments?
- Who calls the endpoint: browser, mobile app, job, workload, partner, or admin?
- How are authentication and authorization enforced at the gateway and backend?
- What data does the endpoint accept and return, and which resources does it affect?
- Are there downstream dependencies such as databases, queues, cloud APIs, or third-party services?
- Who are the business owner, technical owner, and operations team?
- Do change records, business requests, or docs exist in another source?
- Do clients or workflows still depend on the endpoint?

Prioritize reading configurations, source code, deployment manifests, and logs. If sending requests is necessary, use health endpoints or safe read operations approved by the owner, using test accounts and non-sensitive data. Do not attempt exploitation, credential guessing, or state mutation when the task is purely discovery.

## 8. Analyzing authentication and authorization

Undocumented endpoints may not follow standard policies. Check both gateway and backend layers because a route might be reachable via direct paths or multiple listeners.

### Authentication

Determine whether the endpoint accepts anonymous requests or requires sessions, OAuth/OIDC tokens, API keys, mTLS, or workload identities. Verify where tokens are validated, whether issuer/audience/scopes are appropriate, and how credentials can be revoked.

Pay special attention to endpoints handling:

- Login, password reset, account recovery, and MFA management.
- API key/token issuance or revocation.
- OAuth/OIDC/SAML callbacks.
- Internal endpoints relying on shared secrets or proxy-added headers.
- Debug or migration routes assumed to run only on internal networks.

### Authorization

Being logged in does not mean every action is allowed. Verify function-level, object-level, and tenant-level permissions server-side. A read endpoint `/users/{id}` must verify the caller can view that user; an export endpoint must verify data scope; an admin endpoint must verify roles and access context.

Never trust client-supplied user IDs, tenant IDs, roles, or admin flags. Even if the gateway validates tokens, the backend must still verify business permissions and specific resource rights. Document differences between newer APIs and legacy endpoints to detect policy drift.

## 9. Classifying data and dependencies

To evaluate impact, understand what data the endpoint processes and which systems it can trigger.

Data types to record:

- Public or internal data.
- Personal, customer, employee, or partner data.
- Financial, transactional, payment, or identity information.
- Tokens, secret references, password hashes, or data aiding access to other systems.
- Configurations, logs, infrastructure metadata, and operational data.

Do not inspect only responses. An endpoint might accept a small payload yet trigger batch record writes, send webhooks, generate exports, or invoke cloud APIs with high privileges. Trace data flows to databases, object storage, queues, caches, search indices, and third-party services.

Record dependencies as typed relationships such as `reads`, `writes`, `publishes`, `invokes`, `exports`, or `assumes-role`. This supports building attack paths and assessing blast radius if the endpoint is abused.

## 10. Prioritizing severity and action

Do not rank endpoints solely by whether they have documentation. Prioritize based on reachability, functionality, permissions, data, evidence confidence, and consequences.

| Factor | Assessment Questions |
|---|---|
| Exposure | Is the endpoint public, partner-facing, internal, or admin-only? Can the backend be called directly? |
| Authentication | Is there anonymous access or an outdated/weak auth mechanism? |
| Authorization | Can out-of-scope data be read/modified or privileged actions performed? |
| Function | Does it create users, alter roles, export data, migrate data, or control resources? |
| Data | Does it handle sensitive data or credentials? |
| Privilege | What broad privileges does the backend or service account hold? |
| Dependency | Do requests impact multiple systems or tenants? |
| Exploitability | Are there known flaws, weak configs, or viable abuse paths? |
| Monitoring | Are logs, alerts, and an owning team configured? |
| Confidence | Is the finding verified across multiple sources or only inferred from logs? |

Examples:

- A public, unauthenticated debug endpoint capable of reading environment/configuration data requires urgent action.
- A public legacy API handling customer data without permission checks warrants high priority.
- An internal route with a clear owner and least privilege that only lacks a doc page can follow standard catalog update workflows.
- A non-responsive route still present in gateway config requires caller verification and decommissioning before removing records.

## 11. Remediation direction by finding type

Actions must match the endpoint's root cause and purpose.

| Classification | Appropriate Action |
|---|---|
| Undocumented but valid | Add OpenAPI/schema, owner, exposure, auth, data, dependencies, and review workflow |
| Shadow API with real business need | Onboard into service catalog, assign owner, standardize authn/authz, and govern changes |
| Zombie endpoint | Identify remaining callers, announce deprecation, migrate callers, and retire route per plan |
| Orphan endpoint | Trace deployment history, business owner, dependencies, and authorized decision-maker |
| Debug/test endpoint in wrong environment | Restrict or remove route, confirm no valid callers, add deployment policy |
| Unexpected exposure | Restrict sources, close public mappings, or enforce auth via emergency workflow |
| Missing authentication/authorization | Add backend controls, enforce object/tenant checks, and re-verify |
| Unauthorized endpoint | Escalate to incident or policy-violation change workflow per org policy |

Never simply add a route to documentation and consider the issue resolved if it remains misexposed or lacks controls. Conversely, never delete a route before confirming dependent clients, jobs, partners, and operational processes.

## 12. Managing zombie and deprecated APIs

Older API versions often persist longer than planned because mobile apps, partners, or internal clients cannot upgrade simultaneously. Turning off endpoints abruptly causes outages; keeping legacy endpoints indefinitely increases maintenance costs and attack surface.

A deprecation workflow should include:

1. Identify owner, callers, client versions, and usage levels from logs/tracing.
2. Compare functions, schemas, permissions, and controls between old and replacement versions.
3. Set a support sunset date and notify callers/partners.
4. Support migration, such as via version headers or new routes per API design.
5. Monitor remaining requests hitting the old version and address unmigrated callers.
6. Confirm no critical dependencies remain before disabling the route.
7. Remove the route from gateway/backend, revoke credentials, and update the catalog.
8. Re-test from appropriate vantage points and store decommission evidence.

Do not rely on seeing zero requests over a few days as sole proof an endpoint is unneeded. An API might run only at period close, during disaster recovery, on rare events, or for an infrequent partner. Observation windows must align with business cycles.

## 13. Designing an undocumented endpoint record

Findings should be stored before final classification so source and evidence trails are preserved. A suitable schema:

| Field Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | Finding ID, endpoint ID, application ID | Link finding to assets |
| Endpoint | Host, path template, method, version, protocol | Identify interface |
| Discovery | Source, observed_at, log/trace ID, scan vantage point | Trace discovery origin |
| Runtime | Gateway, backend, handler, environment | Identify deployment location |
| Caller | Client, workload, partner, source zone | Understand who uses the endpoint |
| Security | Authentication, authorization, exposure, controls | Assess protection |
| Data | Input/output classification, downstream resources | Assess impact |
| Ownership | Business owner, technical owner, operations | Assign verification and remediation |
| Classification | Undocumented, shadow, zombie, orphan, unauthorized, unknown | Evidence-based categorization |
| Confidence | High, medium, low; limitations | Express certainty |
| Risk | Severity, impact, exploitability, priority | Prioritize remediation |
| Resolution | Action, ticket, due date, status, verification | Track outcome |

Example:

```yaml
finding_id: api-undocumented-2026-0042
endpoint:
  host: api.example.test
  route: /internal/v1/export
  method: POST
  environment: production
discovery:
  source: api-gateway-access-log
  observed_at: 2026-11-28T09:00:00Z
runtime:
  gateway: commerce-public-gateway
  backend: reporting-service
caller:
  type: unknown
  source_zone: internet
security:
  authentication: bearer_token
  authorization: pending_verification
  exposure: internet
classification: undocumented
confidence: medium
risk:
  priority: high_pending_owner_review
ownership:
  technical_owner: unknown
resolution:
  status: investigation
```

Values are illustrative only. Never store raw tokens, sensitive request bodies, or customer data verbatim. Use log references or evidence IDs pointing to access-controlled systems.

## 14. Integrating discovery into development workflows

To reduce unmanaged endpoints, embed inventory requirements into API design, development, and deployment workflows.

Practices:

- Every new API must define owner, purpose, exposure, authentication, authorization, and data classification.
- Update OpenAPI or schemas in the same change as routes/controllers.
- Pull requests check new routes, methods, middleware, and gateway policies.
- Pipelines compare API specifications against built or deployed routes to catch drift.
- Deployments require a service catalog ID or owner metadata for new services.
- API gateways and service meshes emit events when routes or backend mappings change.
- Debug/test endpoints are blocked in production via policy.
- API versions track review dates, deprecation status, and owners.
- Permission or exposure changes require change records and approval evidence.

Do not rely purely on developers remembering to update docs. Draft specs can be auto-generated from route declarations or API schemas, though owners must still confirm business purpose, data, and permissions that tooling cannot reliably infer.

## 15. Monitoring drift and periodic detection

Undocumented endpoints can emerge after any deployment or gateway change. Reconcile inventory with runtime on a schedule or upon events.

Events worth monitoring:

- New route, method, host, or API version added.
- Gateway route pointing to a backend missing from the service catalog.
- Requests arriving at paths absent from OpenAPI or the route registry.
- Backends accessed directly bypassing the intended gateway path.
- Debug, health, or admin endpoints changing exposure.
- Deprecated API versions continuing to receive requests.
- Endpoint owners or dependencies disappearing from the inventory.
- New endpoints receiving sensitive data or holding privileges to invoke privileged services.

A reconciliation pipeline can operate as follows:

```mermaid
flowchart TD
    A[OpenAPI / API catalog] --> C[Normalize host, route, method, version]
    B[Gateway / ingress config] --> C
    D[Access log / APM / runtime routes] --> C
    E[Source code / deployment manifest] --> C
    C --> F[Compare expected vs observed]
    F --> G{Known and documented?}
    G -->|Yes| H[Refresh evidence and last observed]
    G -->|No| I[Create undocumented endpoint finding]
    I --> J[Verify owner, caller, auth, data, dependency]
    J --> K[Prioritize and assign action]
    K --> L[Document, harden or decommission]
    L --> M[Reconcile and verify]
```

Never automatically open or close endpoints based solely on data discrepancies. Systems can create findings and assign owners to verify; actions altering exposure or decommissioning must follow change management and appropriate authority.

## 16. Scoped testing

Verifying undocumented endpoints requires limiting target and impact. Plans should specify:

- In-scope applications, hosts, gateways, environments, and routes.
- Log sources and timeframes used.
- Test accounts, tenants, roles, and mock data.
- Permitted requests or read operations.
- Request counts, rates, timeouts, and test windows.
- Excluded endpoints, partners, and actions.
- Contacts and stop conditions.
- Evidence to capture and data protection procedures.

Safe verification steps:

1. Check the route in source code, gateways, and deployment metadata.
2. Confirm whether the route is actually deployed in the target environment.
3. Use health endpoints or owner-approved safe read requests to verify responses.
4. Use test accounts to check authentication requirements and permission scope.
5. Inspect logs/tracing for callers and downstream dependencies.
6. Confirm test data is not returned across tenants or out of scope.
7. Record results and confidence levels; stop short of further exploitation if privilege escalation is observed.
8. After remediation, re-verify the exact route and vantage point tested.

Do not perform brute force, broad fuzzing, vulnerability exploitation, or write/delete operations when scope is restricted to discovery. If real data or excessive permissions are observed, stop at the minimal evidence needed and notify the owner per process.

## 17. Practical example: uncovering an uncatalogued export API

A security team reconciles OpenAPI with API gateway access logs in production. They notice `POST /internal/v1/export` regularly receives requests from a client using a service account. The endpoint is missing from the API catalog and has no assigned owner.

Checking routers and deployment manifests, the team traces the route to `reporting-service`. Logs show the endpoint invokes an export job and writes files to object storage. Consulting operations reveals this is a legacy integration built for an internal report. A scheduled job still calls it, yet documentation and the service account's permissions were never reviewed after a gateway migration.

| Observation | Meaning | Action |
|---|---|---|
| Route missing from catalog | Lacks owner and control visibility | Create finding and link to reporting-service |
| Client is a service account | Active machine-to-machine caller | Identify owner, scope, and credential lifecycle |
| Endpoint generates exports | Can access bulk records | Verify data classification, export scope, and caller permissions |
| Files written to object storage | Downstream dependency and data copies | Review bucket, retention, and download permissions |
| Scheduled job still uses it | Cannot disable immediately without migrating caller | Assess need, document, and plan migration |

The owner confirms the endpoint remains necessary in the short term. The team adds OpenAPI, owner, and data flow records; scopes the service account strictly to the export function; audits object storage permissions; adds audit events; and sets a review date. Once the job migrates to the new API, the old endpoint is decommissioned under a change record and re-verified from both gateway and backend.

This example illustrates that an undocumented endpoint can be a legitimate integration lacking governance. Verifying callers and dependencies before making changes reduces risk without causing business disruption.

## 18. Metrics for managing undocumented endpoints

Useful metrics reflect both inventory coverage and remediation effectiveness.

| Metric | Meaning |
|---|---|
| Number of runtime endpoints missing from API catalog | Measures gap between observation and documentation |
| Percentage of findings with confirmed owners | Measures accountability assignment |
| Percentage of endpoints with verified authn/authz | Measures control completeness |
| Number of unapproved public endpoints | Tracks unexpected exposure |
| Number of zombie/deprecated endpoints still receiving requests | Tracks unresolved legacy APIs |
| Number of endpoints with unknown downstream dependencies | Measures blind spots in blast radius |
| Time from discovery to owner confirmation | Measures coordination speed |
| Time to remediate high-risk endpoints | Measures remediation effectiveness |
| Percentage of new routes documented in the same release | Measures SDLC governance integration |
| Percentage of decommissions with verification evidence | Measures endpoint closure quality |

Every metric requires defined scope, denominators, data sources, and cadence. Do not aim to drive undocumented endpoints to zero by deleting unverified routes. The goal is for every active endpoint to have a clear owner, purpose, exposure, permissions, and lifecycle state.

## 19. Common mistakes

- **Treating every endpoint missing from OpenAPI as unauthorized:** documentation may live elsewhere or internal routes may be unsynced.
- **Searching access logs only:** misses rare routes, scheduled jobs, or endpoints with no traffic in the window.
- **Scanning the gateway only:** misses directly reachable backends or service mesh routes.
- **Skipping path and method normalization:** creates duplicate records or hides older versioned routes.
- **Shutting down endpoints immediately upon discovery:** can break legitimate clients, jobs, or integrations.
- **Only adding documentation:** ignores risky exposure, permissions, data, and dependencies.
- **Failing to assign an owner:** findings linger without anyone accountable.
- **Assuming gateway auth protects the backend:** overlooks handler authorization and object/tenant checks.
- **Omitting discovery timestamps and sources:** makes reproduction and confidence assessment difficult.
- **Saving raw requests/responses:** risks leaking tokens, secrets, or sensitive data.
- **Not verifying after decommission:** routes may linger in other proxies, gateways, or backends.

## 20. Undocumented endpoint management checklist

- [ ] In-scope applications, hosts, gateways, environments, and excluded assets are defined.
- [ ] API catalogs/OpenAPI are reconciled against source code, gateways, ingress, and runtime evidence.
- [ ] Access logs, APM, mobile/desktop clients, and service-to-service traffic are reviewed where appropriate.
- [ ] Routes, methods, hosts, versions, and environments are normalized.
- [ ] Discovered endpoints record sources, timestamps, and traceable evidence.
- [ ] Deployment status and active callers are verified.
- [ ] Business owner, technical owner, and operations team are identified.
- [ ] Classified as missing docs, shadow, zombie, orphan, debug/test, or unauthorized based on evidence.
- [ ] Authentication and authorization at both gateway and backend are reviewed.
- [ ] Data, classification levels, and downstream dependencies are identified.
- [ ] Exposure and direct backend reachability are checked.
- [ ] Risks are prioritized by exposure, permissions, data, impact, and confidence.
- [ ] Remediation path is selected: document, harden, restrict exposure, or decommission.
- [ ] Legacy endpoints are checked for callers and dependencies prior to retirement.
- [ ] Route and gateway changes are monitored for drift.
- [ ] Post-remediation or post-decommission states are verified and evidenced.

An undocumented endpoint signals that the inventory and actual deployments are out of sync. When findings are reconciled with source, gateways, runtime, and callers; linked to owners, permissions, data, and dependencies; and resolved through a verified lifecycle, organizations shrink their API attack surface while preserving essential business integrations.
