# API inventory

## 1. You cannot fully protect an unidentified attack surface

A service may already enforce authentication, authorization, and rate limiting on its official API yet still retain test hostnames, legacy versions, or direct paths to the backend. If those paths are absent from the catalog, development teams struggle to know where security requirements apply; operations teams also struggle to scope impact during incidents.

An **API inventory** is a governed catalog of APIs, operations, versions, deployment locations, access paths, and related data flows. In security requirements design, the catalog answers not only "which URLs exist," but also:

- Who owns the operation and data?
- In which environments and network boundaries is the API deployed?
- Who may call it, using which identity mechanism?
- Which data enters, leaves, or is shared with external parties?
- Which security requirements apply, and where is enforcement evidence?
- Which versions are supported, deprecating, or retired?

A catalog missing legacy versions, hosts, or sensitive data flows represents a gap highlighted in [OWASP API9:2023 Improper Inventory Management](https://api-security.owasp.org/editions/2023/en/0xa9-improper-inventory-management/). A neat list in documentation does not prove the deployed surface is fully governed.

This lesson's goal is turning "having an inventory" into measurable requirements: what scope must be included, which metadata is mandatory, how to reconcile against reality, and how to handle detected discrepancies. Inventories feed security controls; they do not replace those controls.

## 2. Distinguish logical APIs, deployments, and exposures

### 2.1. One operation can appear in multiple places

Suppose the reporting service provides an operation to read a report:

```text
GET /v1/reports/{reportId}
```

This operation might appear at:

```text
https://api.example.test/v1/reports/{reportId}
https://partner-api.example.test/v1/reports/{reportId}
https://beta-api.example.test/v1/reports/{reportId}
```

These addresses are hypothetical examples. Even when invoking the same handler, each path can traverse different gateways, network policies, or authentication configs. Collapsing them into a single row labeled "read report API" loses details needed for security assessment.

Conversely, a single HTTP endpoint can serve multiple business operations. One GraphQL path does not represent the permissions and data of every field; one WebSocket connection can carry many message types. Inventory granularity must fit the protocol and risk.

### 2.2. Three-layer model

A useful structure:

| Layer | Description | Example |
| --- | --- | --- |
| Logical API or contract | Capability, contract version, owner, data model | Reporting API v1 |
| Operation | Specific action and its security requirements | Read report; approve; create export job |
| Deployment and exposure | Environment, host, route, network path, enforcing components | Production via partner gateway |

The relationship is typically one logical operation having multiple deployments or exposures. Inventories must preserve this link to answer requirements like "has the authorization patch covered every path calling the report read operation?".

When a compact representation is preferred, layers can live in the same record or document. What matters is never losing the distinction between a capability and where it is exposed.

### 2.3. Identifiers must be stable and avoid leaking data

Each record should carry a stable internal ID. For HTTP, an exposure reconciliation key might include:

```text
Environment
+ protocol / listener or host
+ HTTP method
+ route template
+ version selection condition if applicable
```

Not every API places versions in the URL. Versions can be chosen via headers or media types; if two contracts share the same method and path, that selector info must sit in the reconciliation model.

Store route templates like `/reports/{reportId}`, rather than turning `/reports/123` and `/reports/456` into separate APIs. Normalization should rely on recognized router definitions rather than blindly replacing every numeric segment with a placeholder: a numeric segment could be a version or a fixed route name.

Never put tokens, query strings carrying personal data, or raw request bodies into inventory keys. Sanitize illustrative evidence and link it to access-controlled storage.

## 3. Define scope: not just public APIs

An inventory requirement should explicitly list in-scope categories:

| Category | Why record it |
| --- | --- |
| Internet-facing APIs | Exposed to access from outside network boundaries |
| Partner APIs | Carry dedicated identities, agreements, and data flows |
| Internal service-to-service APIs | Still require identity, authorization, owners, and limits |
| Administrative APIs | Carry configuration impact or high privileges |
| Health, debug, metrics, interactive docs | Can expose unexpected info or functionality |
| Trial, staging, preview APIs | Can accidentally link to real data or weaker configs |
| Running legacy versions | Remain active access paths until truly retired |
| Webhooks and callbacks | Create inbound data surfaces or outbound call paths |
| Integrated third-party APIs | Involve data-sharing flows and dependencies needing governance |

"Public" must be defined carefully. An Internet-reachable API may still require authentication; "allowing anonymous access" is a separate decision. Inventories should decouple network exposure from identity requirements to avoid false conclusions.

For management endpoints, catalogs must record purpose, allowed callers, and protective boundaries. Restricting management endpoint exposure is noted in [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html#management-endpoints).

Not every health probe needs the same authentication profile as business operations. If an unauthenticated probe is permitted, record the minimal returned data, allowed network paths, and who approved the exception. A scoped exception must not spill over onto other admin endpoints.

## 4. Minimum metadata to support security requirements

### 4.1. Fields that must answer key questions

Do not start with hundreds of fields nobody maintains. A meaningful baseline set:

| Metadata group | Required contents |
| --- | --- |
| Identification | API ID, internal operation ID, service, contract version |
| Purpose | Business function and impact category |
| Ownership | Accountable team, backup contact, or escalation route |
| Deployment | Environment, release or artifact, host, and route |
| Exposure | Public network, partner network, internal, or management |
| Consumers | Permitted principal types and integration groups |
| Identity | Authentication profile and verification point |
| Authorization | References to function, object, and field requirements |
| Data | Data classification and exchange direction |
| Resources | References to request limits, rate limits, and background jobs |
| Lifecycle | Support state, replacement plan, retirement conditions |
| Evidence | Declared source, observed source, timestamp, and scope |

Do not store secrets just to make records "complete." Reference credential profiles or secret managers, while keeping actual tokens, private keys, and passwords out of general inventory data.

### 4.2. Separate declared requirements from verified behavior

A field saying `authentication: required` may reflect only design intent. To prevent misunderstandings, separate layers:

```text
Declared: what do the contract or owners require?
Deployed: what do configurations or deployments declare?
Verified: what evidence verified which behavior?
```

For example, OpenAPI declaring bearer authentication does not prove the runtime route rejects unauthenticated requests. A gateway configured to validate tokens also does not prove tenant-scoped report authorization is accurate.

`verified` entries should carry scope, timestamp, release, and evidence references. Never use a single `secure: true` boolean to represent all security properties. An authentication test does not verify object permissions, quotas, or data protection.

### 4.3. Unknown states must be represented honestly

If an owner or data classification is unknown, record `unknown` or an action-needed state with an accountable tracker. Never fill in "internal", "non-sensitive", or "approved" just to pass completeness checks.

A record showing unverified fields remains valuable when it reflects real findings accurately. Danger arises from polishing dashboards by relabeling missing evidence as compliant.

## 5. Sample inventory record for design

The YAML snippet below illustrates data structure only; system names, identifiers, and evidence are hypothetical:

```yaml
apiId: reporting-api
operationId: report-read-v1
purpose: Read a report within granted scope
service: report-service
contractVersion: v1
owner:
  team: reporting-team
  escalationGroup: platform-oncall
data:
  classification: confidential
  tenantScoped: true
  categories:
    - business_report_content
    - report_author_identifier
requirements:
  identity: API-ID-01
  objectAuthorization: API-AZ-REPORT-01
  responseFields: API-DATA-REPORT-02
  requestLimits: API-SIZE-REPORT-01
  rateLimits: API-RATE-REPORT-01
exposures:
  - exposureId: report-read-prod-public-v1
    environment: production
    transport: HTTPS
    host: api.example.test
    method: GET
    routeTemplate: /v1/reports/{reportId}
    audience: internet_authenticated_clients
    networkBoundary: public_gateway
    release: report-release-example-A
    declaredAuthenticationProfile: customer-access-token
    deployedAuthenticationEvidence: gateway-snapshot-example-A
    behaviorEvidence:
      authentication: test-run-example-auth-A
      objectAuthorization: not_yet_verified
lifecycle:
  supportState: active
  approvalState: approved
  deploymentState: deployed
evidence:
  declaredSource: contract-example-A
  deploymentSource: deployment-snapshot-example-A
  snapshotState: complete_for_declared_scope
  collectedAt: '2026-11-27T09:00:00+07:00'
```

`objectAuthorization: not_yet_verified` does not negate the authorization requirement; it shows no evidence is linked yet for that property. This helps teams distinguish designed controls from verified controls.

If the same operation has a partner exposure, add a separate exposure record with its appropriate profile. Never infer all call paths are verified based on evidence from the public path alone.

Statuses must also stay separate. An operation can be approved yet undeployed; a route can be running yet unapproved; a deprecated version can remain active. A single status field struggles to express all three dimensions accurately.

## 6. Collect inventory from multiple sources with differing limits

### 6.1. Declared sources and runtime sources complement each other

| Source | Strengths | Gaps to remember |
| --- | --- | --- |
| OpenAPI contracts or equivalent docs | Purpose, schemas, operations, security declarations | May be undeployed or outdated |
| In-app routes | Shows handlers and code-supported operations | Does not know which network paths expose them |
| Gateways, ingress, load balancers | Shows hosts, routes, and edge policies | May miss internal service-to-service paths |
| Infrastructure & deployment manifests | Links environments, services, and releases | Desired config can drift from runtime |
| Organizational DNS and host catalogs | Helps find addresses and aliases to reconcile | Having a DNS name does not mean a running API exists |
| Runtime telemetry | Proves activity within an observation window | Zero traffic does not prove an endpoint disappeared |
| Owner and integration declarations | Captures purpose, consumers, and data sharing | Depends on maintenance discipline and verification |

No single source proves the inventory covers everything. A route in source code might never be built; a gateway route might point to a stopped backend; a direct access path might never appear in public contracts.

Collection must happen strictly within authorized system scope and operational procedures. Discovery does not authorize load testing, calling mutating operations, or probing external systems out of scope.

### 6.2. Observed URLs do not equal real operations

An access log recording a request to `/admin/delete-everything` does not prove the system hosts that endpoint. Clients can send arbitrary paths and receive 404. Automatically converting every observed URL into an API pollutes and bloats the inventory with external noise.

Prefer route IDs or templates identified by routers/gateways whenever possible. Unmatched observations should be logged as verification candidates with source and confidence, rather than turning directly into approved operations.

Similarly, an HTTP status code alone does not prove full behavior. `401` may come from a default catch-all guard; `200` may be a fallback page. Reconcile against deployments and configs to interpret observations accurately.

### 6.3. Collect minimal necessary data

Inventories typically need neither raw bodies, tokens, nor query values. Store normalized metadata and aggregate metrics; keep detailed evidence in suitably access-restricted storage if genuinely required.

When routes carry customer identifiers or sensitive data, normalization and inventory access control are part of design. Avoid building a central repository filled with URLs containing secrets solely for attack-surface management.

## 7. Reconcile declarations, deployments, and observations

### 7.1. Define datasets explicitly

Suppose within a specific scope:

```text
I = exposures recorded in the inventory
A = approved exposures
D = exposures determined as deployed via deployment sources
O = operations recognized in telemetry within the observation window
```

Sets must share consistent identification rules, environments, and timestamps or windows. Do not compare today's production snapshot against last week's staging catalog and call every difference a risk.

Common comparisons:

| Discrepancy | Initial interpretation |
| --- | --- |
| `D - I` | Deployment exists unrecorded in catalog |
| `D - A` | Deployment lacks corresponding approval |
| `O - I` | Recognized activity unmatched in catalog; verify source and route |
| `I - D` | Record absent from this deployment snapshot; may be planned, retired, or missing data |
| Same ID, differing metadata | Drift in host, version, auth profile, owner, or other attributes |

`I - D` does not automatically mean deleting the record. It may describe a planned API, a retired API kept for history, or a cluster a collector failed to read.

### 7.2. Snapshots must carry quality metadata

Each collection should record timestamp, source, scope, and completion status. If a collector fails, never overwrite the entire inventory with an empty list and conclude no APIs remain.

An illustrative requirement:

> When a gateway or deployment source collects incompletely, the system must retain the prior valid snapshot, flag staleness, and mark which scope remains unverified. Never automatically transition exposures missing during a failed collection to retired state.

Store both collection timestamp and evidence observation timestamp when they differ. A fresh import does not turn stale observation data into fresh runtime evidence.

### 7.3. Discrepancies need a remediation workflow

A finding needs an ID, risk-based priority, evidence source, accountable assignee, and response SLA. For example, an undocumented internal route does not carry the same urgency as an Internet-facing host exposing real data without an owner.

A workflow might be:

```text
Detect candidate
    -> verify source and scope
    -> identify owner / receiving team
    -> assess exposure and data
    -> approve, add controls, or shrink surface
    -> verify outcome and update evidence
```

Do not automatically delete an endpoint simply because it is absent from the catalog. Shutting down a route can break business operations and must follow change-control authority. Conversely, adding an entry to record a route in the inventory does not automatically approve that route.

## 8. OpenAPI aids inventories yet is not runtime evidence

OpenAPI describes HTTP APIs with servers, paths, operations, parameters, schemas, and security declarations. Specs serve as a valuable input, provided teams understand exact field semantics.

Example excerpt per OpenAPI 3.1.1:

```yaml
openapi: 3.1.1
info:
  title: Reporting API
  version: 1.0.0
servers:
  - url: https://api.example.test
security:
  - customerToken: []
paths:
  /v1/reports/{reportId}:
    get:
      operationId: readReport
      deprecated: false
      parameters:
        - name: reportId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Report within permitted scope
components:
  securitySchemes:
    customerToken:
      type: http
      scheme: bearer
```

This is an illustrative contract description. It implements neither authentication middleware nor tenant policies. Specifically:

- Operations can declare `security` to override root settings; an empty array removes root security declarations.
- Operations can override `servers`; do not read only the root server list and overlook lower levels.
- `deprecated: true` signals an operation is discouraged, not disabled at runtime.

These rules are specified in [OpenAPI Specification 3.1.1, Operation Object](https://spec.openapis.org/oas/v3.1.1.html#operation-object).

Hence, inventory extractors reading OpenAPI must handle inheritance, overrides, and references for the exact spec version in use. Checking merely whether the string `security` appears somewhere in the file is insufficient to conclude every operation is protected.

Document IDs must also be namespaced appropriately when ingesting into an enterprise catalog. Two different services can both name an operation `getStatus`; never merge them into one global operation just because names match.

## 9. Other protocols and outbound data flows

### 9.1. Choose inventory granularity by protocol

| Communication style | Helpful additional metadata |
| --- | --- |
| Resource-oriented HTTP | Method, path template, host, version condition |
| GraphQL | Endpoint, schema version, operation group or sensitive fields, matching policy |
| gRPC | Service, method, package/version, and deployment |
| WebSocket | Connection handshake endpoint, message types, per-message authz rules |
| Event-driven | Broker/server, channel, message, producer/consumer, send/receive permissions |
| Webhooks | Event, receiving endpoint, sender, authentication method, destination policy |

You do not need a separate record for every client-sent GraphQL query or dynamic topic string. Use a finite, structured model granular enough to attach security requirements; raw observed strings must not become unbounded catalog keys.

For event-driven systems, AsyncAPI can serve as a source describing sender–receiver contracts, messages, and communication components. See [AsyncAPI Document Introduction](https://www.asyncapi.com/docs/concepts/asyncapi-document). Inventories must still link those specs to real deployments, permissions, and consumers.

### 9.2. Inventory dependencies and data sharing too

A report-generation operation may invoke an external analytics service. The catalog should show integration role, exchanged data categories, permitted purpose, and incident response owners.

An example data-flow link might describe:

```text
report-export-v1
  -> calls partner rendering service
  -> sends report content selected per permissions
  -> receives artifact
  -> stores artifact in tenant storage area
```

Distinguish organization-provided APIs from externally provided APIs; they differ in technical owners, observability, and change authority. Having a vendor reference does not grant internal teams authority to actively probe arbitrary vendor endpoints.

During a partner incident, the inventory must help locate affected operations and data categories. Storing only integration URLs without knowing which data is shared leaves catalogs insufficient for impact scoping.

## 10. Lifecycle: deprecated is not retired

### 10.1. Maintain explicit states and transition rules

An illustrative lifecycle model:

```text
Proposed -> Approved -> Deployed / Active -> Deprecated
                                            |
                                            v
                                  Retirement planned -> Retired
```

In real data models, approval state and deployment state can be separated as shown earlier. The diagram highlights milestones requiring governance rather than forcing every product into one linear enum.

A deprecated version still needs protection while running. Never weaken authentication or skip patches merely because clients were advised to move to v2. New and old versions often share underlying data; vulnerabilities in legacy versions still expose live assets.

### 10.2. Retiring an API is an evidenced change

A retirement plan should specify:

- Owner, rationale, and scope of retiring versions or exposures.
- Known consumers and migration plan.
- Explicit retirement timestamp, including timezone where needed.
- Handling of routes, gateways, backends, and dedicated credentials.
- Public post-retirement behavior per contract.
- Evidence that no unintended access paths remain.
- Rollback conditions and how controls stay intact if restored.

Never merely delete an API from docs and mark it retired. Old hostnames, partner paths, or direct routes may remain active. Retirement must be verified across in-scope paths with retained evidence.

Conversely, do not purge historical records just to make dashboards look free of old APIs. Retain tombstones or historical states per retention policy to trace past deployments, consumers, and incidents.

### 10.3. Zero traffic is insufficient grounds for retirement

An annual reporting API may see rare calls; a recovery endpoint may execute only during incidents. Observing zero traffic for a week does not prove zero consumers exist.

Retirement decisions should combine telemetry, integration records, owner confirmation, and transition policies. Observation windows and data-source limits must be documented, especially when logs are sampled or miss certain entry paths.

## 11. Turn inventories into measurable requirements

The requirements below illustrate a hypothetical platform. Thresholds and SLAs must align with actual deployment cadences and system risk.

| ID | Sample requirement | Acceptance method |
| --- | --- | --- |
| INV-01 | Every approved production exposure has owner, environment, version, purpose, and classification | Reconcile mandatory metadata against in-scope deployment snapshots |
| INV-02 | Route or identity profile changes produce release-linked inventory updates | Deploy a controlled change and inspect catalog records |
| INV-03 | Deployments unmatched to approved records generate findings with assigned owners | Introduce a test route in a controlled test environment |
| INV-04 | Failed snapshots must never erase known exposures | Simulate collector failure or partial data return |
| INV-05 | Every running deprecated version has an owner and support or retirement plan | Review all deployed deprecated entries |
| INV-06 | Retired state requires evidence across known exposure paths | Verify routes, deployments, and shutoff confirmation results |
| INV-07 | Inventories contain no credentials or unnecessary sensitive payloads | Inspect schemas, ingestion sources, and access controls |
| INV-08 | `verified` attributes reference evidence with scope, release, and timestamp | Sample entries and inspect linked evidence contents |
| INV-09 | External data-sharing flows document purpose and owners | Trace an integration from operation to data and partner |

Example of a time-bounded requirement:

> After every production deployment, route changes must register in the inventory within 15 minutes. If collection sources are incomplete, the system must display an out-of-sync status instead of treating the partial snapshot as complete. Unapproved exposures must trigger findings with defined triage routing.

The 15-minute mark is not a universal standard. Systems with pre-deploy gates may require records prior to opening routes; periodic discovery platforms may set different windows. Specify behavior both before and after detection, not merely UI refresh latency.

## 12. Integrate into change and deployment workflows

### 12.1. Before exposing new APIs

Changes adding operations or exposures should supply minimal metadata and security requirement references. Key decisions include data, consumers, identity profile, permissions, limits, and owners.

Quality gates can block changes missing mandatory fields per approved policy. However, parsing metadata successfully does not prove runtime controls work. Doc gates and behavioral verification are complementary evidence.

For emergency bypasses, exceptions need scope, owner, expiration date, and compensating controls. Never fill in dummy owners or artificially downgrade classifications just to turn a gate green.

### 12.2. After deployment

Reconcile deployments against inventory to confirm expected routes, hosts, releases, and exposure states. During canary, blue/green, or multi-region rollouts, snapshots must recognize coexisting deployments; do not flag legacy rollout instances as zombie APIs mid-transition.

When one exposure switches backends during a release, the catalog needs enough history to tell which release test evidence belongs to. Never carry over all `verified` flags from a prior release to a new release without assessing changed attributes.

### 12.3. When changing owners or ending projects

Owners should be teams or functional groups with maintainable contact channels, rather than a single individual who may leave. Ownership transfers require explicit handover confirmation covering APIs, data, and open findings.

When a project ends, audit its hosts, routes, versions, webhooks, credentials, and integrations. Archiving a code repository does not prove every external deployment stopped.

## 13. Measure accurately to avoid false completeness

### 13.1. Define denominators explicitly

A useful metric might be:

```text
Metadata completeness rate
  = known deployed exposures with all mandatory metadata
    / total known deployed exposures in measurement scope
```

"Known" and scope matter deeply. A 100% score does not prove zero undiscovered APIs exist. It proves only that endpoints recognized by current data sources satisfy the metadata rules.

Similarly, documentation coverage does not equal authentication or authorization verification coverage. Do not combine those properties into one aggregate percentage and present it as proof of "API security."

### 13.2. Operationally meaningful metrics

| Metric | Meaning |
| --- | --- |
| Exposures unmatched to inventory | Gap between known deployments and catalog |
| Unapproved exposures | Governance gap, distinct from missing docs |
| Records lacking valid owners | Hinders incident response and change requests |
| Stale snapshots or failing collectors | Reliability and freshness of visibility |
| Deprecated versions past planned sunset | Lifecycle risk requiring action |
| Security metadata drift | Divergence between requirements and config or evidence |
| Findings unacknowledged on time | Quality of discrepancy-handling workflows |

When data sources drop out, dashboards must reflect degraded measurement quality. A sudden drop in endpoint counts must not be celebrated as shrinking attack surface when a collector is failing.

Never use record modification timestamps as evidence freshness. Updating an owner name today does not turn a six-month-old authorization test into fresh verification.

## 14. Acceptance plan for an inventory

The cases below form a verification plan for a hypothetical inventory system, not test results from a deployed product.

| Case | Test condition | Outcome to observe |
| --- | --- | --- |
| Valid new route | Add operation with metadata and approval | Record matches ID, owner, release, and exposure |
| Undocumented route | Deployment contains an unrecorded route | Discrepancy detected without auto-approval |
| Host alias | Same operation exposed on an added host | New exposure recorded, linked to same operation |
| New HTTP method | Add POST on a path already having GET | Operations not merged into one |
| Header-based versioning | Same host/path, differing contracts | Version selection condition retained in model |
| Contract overrides | Operation overrides root security or servers | Metadata extractor reads effective values accurately |
| Bogus URLs in logs | Client calls paths matching no handler | Recorded only as candidates per policy; never auto-approved |
| Collector failure | One source unreadable or partial snapshot | Retains prior data; marks stale or partial accurately |
| Zero traffic | Deployed operation absent in observation window | Not automatically transitioned to retired |
| Docs-only retirement | Operation deleted from docs while route runs | Live deployment remains detected |
| Auth profile drift | Runtime config diverges from declaration | Drift raised and linked to causing release |
| Partner flow | Add sharing of a sensitive data category | Purpose, owner, classification, and review ref present |
| Owner transfer | Outgoing team hands off to incoming team | New owner clear and change history retained |
| Sensitive data input | Ingestion source contains tokens or sensitive queries | Secrets excluded from general inventory data |

Acceptance must validate both output data and workflow execution. A system that flags an unknown route with nobody triaging findings still fails discrepancy-management requirements.

Active discovery or verification probes must stay strictly within authorized scope using safe methods that trigger no business side effects. Evidence showing a path blocked must record location and observation conditions; never infer from one failed connection that an API is absent everywhere.

## 15. Protect the API inventory itself

Inventories concentrate valuable details: internal hosts, versions, data types, admin paths, and control gaps. Enforce purpose-based read/write permissions, audit change history, and protect ingestion sources.

Flipping `authentication required` to `anonymous allowed` in a registry must not automatically count as valid approval simply because a user holds write permission on a descriptive field. Designs must separate metadata editing rights from risk acceptance or exposure approval rights.

Ingestion inputs also require validation and size caps. Route descriptions or labels can originate from external systems; prevent such content from becoming executable markup in the inventory UI. Output encoding and resource limits still apply to security management tools themselves.

If the inventory becomes unavailable, preserve operational continuity per designed policies. Never disable API controls simply because the catalog UI cannot be read. If deployment pipelines depend on the registry, publish fail behavior, emergency exceptions, and recovery procedures upfront so operations need not improvise during incidents.

## 16. From inventory to traceable security requirements

An effective chain using the inventory:

```text
Identified API / operation / exposure
    -> owners and data classified
    -> risks by function, consumer, and network boundary
    -> identity, authorization, data, resource, and audit requirements
    -> enforcement designed at exact components
    -> evidence linked to releases and call paths
    -> drift reconciliation and lifecycle governance
```

A strong inventory need not claim absolute knowledge of every API. It must honestly reflect observed scope, missing information, accountable owners, and change handling. When an inventory connects deployment surfaces to requirements and evidence, teams gain clear visibility into missing controls, paths needing patches, and APIs truly retired.
