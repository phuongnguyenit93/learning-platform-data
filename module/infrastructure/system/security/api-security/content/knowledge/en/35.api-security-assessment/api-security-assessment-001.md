# Endpoint Inventory Before Testing

An API security assessment is only trustworthy when the testing team knows precisely which endpoints the system has, which environments they run in, who owns them, what data they process, and what mechanisms protect them. If you simply take an OpenAPI file and start sending requests, the team may miss internal routes, admin endpoints, webhooks, old versions, GraphQL resolvers, or paths that bypass the API Gateway. Conversely, scanning every host and path found without confirming the authorized scope can impact third-party systems or unintended production workflows.

An **endpoint inventory** is a structured catalog of API operations that the assessment needs to review. It connects discovery with the test plan: each record identifies a specific operation, method, route, environment, owner, authentication, authorization, data, object/tenant, business flow, and testing status. The inventory must reflect both design and runtime, with evidence sources and confidence levels.

In API Security, endpoint-by-endpoint testing helps properly assess each entry point, data object, and business flow. An API may share JWT across an entire service, yet each endpoint has different permission requirements; a read route may be secure while an export or refund route still has a flaw. Therefore, the inventory needs sufficient detail to build a test matrix by endpoint, principal, object, property, and state.

After this lesson, readers will be able to:

- Define scope and rules of engagement before discovery or testing.
- Collect endpoints from OpenAPI, source code, gateway, cloud, and runtime traffic.
- Normalize route, method, version, host, and environment to avoid duplicates or omissions.
- Record authentication, function/object/property authorization, and tenant boundaries.
- Classify data, actions, business flows, dependencies, and risk levels.
- Reconcile documentation against running endpoints to find shadow, zombie, and undocumented APIs.
- Turn the inventory into a test matrix, prioritize testing, and manage evidence.

## 1. What Is an Endpoint Inventory and What Is It Used For?

An endpoint inventory is a catalog of API operations that can be invoked within a system scope. An operation is typically identified by the combination of:

- Owning API/service or product.
- Host/base URL and environment.
- HTTP method or RPC operation.
- Route template, for example `/api/orders/{orderId}`.
- API version and protocol.
- Access mechanism, for example public, partner, internal, or admin.

For example, the same path with different methods represents different operations:

| Method | Route | Business Action | Why a Separate Record Is Needed? |
|---|---|---|---|
| GET | /api/orders/{orderId} | order.read | Returns order data, requires object/property authorization |
| PATCH | /api/orders/{orderId} | order.update | Modifies fields and state, carries mass assignment risk |
| POST | /api/orders/{orderId}/refunds | payment.refund.request | Has financial impact and may require step-up approval |
| DELETE | /api/orders/{orderId} | order.cancel | Changes state, has business preconditions and audit |

Do not treat the entire `/api/orders` path as a single endpoint. Different methods can have different authentication, scopes, returned data, impacts, and risks.

### 1.1. Which Decisions Does the Inventory Support?

Before testing, the inventory helps answer:

1. Which endpoints fall within the approved assessment scope?
2. Which endpoints are public, partner-facing, internal, or admin-only?
3. What authentication does each endpoint require? Are any endpoints unintentionally public?
4. Who is allowed to call the function? Are object, property, and tenant checks enforced?
5. What does the endpoint read, create, modify, delete, export, or trigger?
6. What data enters, exits, or is sent downstream?
7. What state, workflow, or state transition conditions does the endpoint have?
8. Which roles, tenants, object states, and inputs are needed in the test matrix?
9. Who confirms results and remediates findings?

The inventory also serves as a baseline for comparison after fixes or before the next release. When new routes are deployed, old routes are retired, or authentication policies change, the inventory must be updated.

### 1.2. How an Inventory Differs from a URL List

A list of URLs does not indicate method, request schema, permissions, data, owner, or business purpose. For example, `/api/users/{id}` may support GET, PATCH, and DELETE; GET may return a profile, PATCH modifies email or role, and DELETE may lock an account. Each operation needs a record with enough context to be assessed independently.

The inventory does not have to be a single file either. It can be stored in an API management platform, a security assessment repository, a CMDB, or an API catalog system. What matters is having an authoritative data source, a stable schema, an owner, and a change history.

## 2. Defining Scope and Testing Authorization Before Discovery

Before collecting data or sending requests to the system, confirm the authorized scope. An endpoint inventory can uncover unexpected hosts and routes; discovering an asset does not mean you are authorized to test that asset.

The scope document should specify:

- Organizations, products, services, domains, and environments approved for assessment.
- In-scope hostnames, IP ranges, gateways, tenants, or test accounts.
- Excluded endpoints or data types.
- Permitted techniques: passive discovery, authenticated scan, fuzzing, load testing, or workflow testing.
- Prohibited actions, such as real payments, sending real emails/SMS, deleting data, or invoking external partner webhooks.
- Testing windows, rate limits, incident contacts, and stop conditions.
- Approval process if a newly discovered endpoint lies outside scope.

Do not probe production with destructive payloads or heavy load just to verify whether an endpoint exists. Prefer staging with equivalent configuration; if production validation is necessary, use safe requests, provisioned accounts, and agreed-upon limits.

### 2.1. Classifying Out-of-Scope Discoveries

If discovery finds a hostname or route not yet in scope:

1. Record the candidate, discovery source, and timestamp.
2. Do not send exploit payloads or perform actions with side effects.
3. Reconcile with the owner/inventory through an authorized channel.
4. Request scope expansion approval before active testing.
5. Keep the candidate in `OUT_OF_SCOPE` or `NEEDS_APPROVAL` status.

This prevents a legitimate assessment activity from turning into unauthorized testing against vendor, partner, or other environments' systems.

## 3. Collecting Endpoints from Multiple Sources

No single source reflects every endpoint completely. Combine design sources, source code, deployment infrastructure, and runtime.

| Source | What Can Be Discovered | Limitations |
|---|---|---|
| OpenAPI/Swagger | Path, method, schema, security scheme, response | May be stale, missing new routes, or mismatched with runtime |
| API Gateway/API management | Public routes, methods, upstreams, policies, quotas | May miss paths that bypass the gateway |
| Source code/controller | Actual mappings, annotations, handlers, validation | May contain undeployed code or inactive profiles |
| Ingress/reverse proxy/load balancer | Hosts, path routing, upstreams, and environments | Does not always show business operations or full methods |
| Cloud inventory/container/serverless | Services, public listeners, function URLs, ingress | Deployed resources do not by themselves prove an endpoint is in use |
| Service mesh/service registry | Internal services and service-to-service flows | May not expose inner HTTP routes/operations |
| Runtime access logs/tracing | Actually invoked endpoints and caller context | Sampling, retention, and missing paths can leave gaps |
| GraphQL schema | Types, queries, mutations, and fields | Schema does not indicate whether every resolver is exposed |
| gRPC proto/reflection | Services, RPC methods, and messages | Reflection may be disabled; proto may differ from running binary |
| Webhook/partner registry | Callbacks, event receivers, and integration endpoints | May miss custom-built or manually configured endpoints |
| Mobile app/SDK/client config | Base URLs, versions, and operations used by clients | Clients may be outdated or contain inactive endpoints |

### 3.1. OpenAPI Is a Starting Point, Not the Single Source of Truth

OpenAPI is useful because it describes paths, methods, parameters, request bodies, response schemas, and security schemes. However, you must verify:

- Does the spec match the deployed version?
- Does the spec include admin/internal endpoints?
- Are there routes generated by frameworks or plugin modules that the spec does not describe?
- Are there deprecated endpoints that runtime still serves?
- Are security schemes applied at the operation level or only declared at the top level?
- Do response schemas match actual data and sensitive fields?

An operation can override the security requirement at the operation level; therefore, do not only read the document-wide security configuration. The spec may also use an empty security requirement for public endpoints. Verify that intent against the implementation.

### 3.2. Discovery from Source Code

With Spring MVC/Spring Boot, you can look for mappings such as:

~~~java
@GetMapping("/api/orders/{orderId}")
@PostMapping("/api/orders/{orderId}/refunds")
@RequestMapping(path = "/api/users", method = RequestMethod.PATCH)
~~~

Also inspect:

- Controllers and functional route registrations.
- Security matchers, method security, and custom interceptors.
- Version prefixes or header-based versioning.
- Conditional mappings based on profile, feature flag, content type, or header.
- Management/actuator endpoints and custom admin handlers.
- Webhook receivers, file upload, callback, and export endpoints.

Source code shows what implementations may exist; you must verify which routes are enabled in the environment under assessment. Do not run code or enable profiles just to expose endpoints unless authorized by the owner.

### 3.3. Runtime Discovery

Access logs, gateway logs, and traces show which operations actually receive requests. Normalize route templates instead of storing every URL containing an ID. Inspect both successful and rejected requests; an endpoint requiring authentication can still surface through error responses or metadata.

Runtime traffic does not mean every endpoint has been discovered: rarely used endpoints such as account recovery, event-driven callbacks, or quarterly reports might not appear within the log window. Combine runtime data with specs, code, and owner confirmation.

## 4. Normalizing and Identifying Endpoints

Different sources can represent the same operation in different ways. Before merging them, perform controlled normalization.

### 4.1. Identifying Attributes

An endpoint record should minimally include:

- API/service ID.
- Environment.
- Scheme/host/base path.
- Protocol.
- API version.
- HTTP method or RPC operation.
- Route template.
- Content type or transport if it affects the contract.
- Source record and verification timestamp.

Do not merge two operations simply because their routes look alike. A GET on the production host and a GET on staging may have different data sets, credentials, and policies. Likewise, `/admin/users` on an internal host is not the same asset as a similar route on a public host.

### 4.2. Route Templates and Path Parameters

Normalize:

~~~text
/api/orders/ord-1001  -> /api/orders/{orderId}
/api/orders/ord-1002  -> /api/orders/{orderId}
/api/users/u-17/files/f-9 -> /api/users/{userId}/files/{fileId}
~~~

Preserve parameter names if they can be extracted from route definitions or OpenAPI. Do not automatically replace every numeric segment or UUID with a parameter without verification; a static path segment may contain numbers, such as `/api/v2/2025/reports`.

Query parameters must be recorded separately because they can alter actions or responses. For example, `/api/reports?format=csv` and `?format=pdf` may differ in content type, data exposure, and resource consumption. If a query parameter carries sensitive data, the inventory should store only its name/type and classification, not actual values.

### 4.3. Method Override and Alternate Transports

Record whether the application uses `X-HTTP-Method-Override`, tunneling over POST, content negotiation, or custom headers to select operations. You must determine the actual method used by the security layer and business handler. Do not rely solely on the method visible in access logs if middleware can override it.

For GraphQL, a single `/graphql` URL can serve many queries/mutations; the inventory should additionally capture operation names/types, sensitive resolvers/fields, and depth/cost limits. For gRPC, record the service/method, message types, and authentication metadata. For WebSocket, record the handshake route and message actions exposed after connection.

## 5. Required Metadata for Each Endpoint

The inventory should provide enough context to decide which tests to run and who can confirm results.

| Metadata Group | Suggested Fields | Purpose |
|---|---|---|
| Identity | API ID, endpoint ID, service, host, environment | Identify the asset |
| Operation | Method, route, version, protocol, content type | Determine how to invoke it |
| Ownership | Business owner, technical owner, contact, repository | Know who is accountable |
| Exposure | Public, partner, internal, admin, private | Understand the access surface |
| Authentication | JWT, session, API key, mTLS, anonymous | Determine how callers are verified |
| Authorization | Function, object, property, tenant, relationship | Identify permissions to test |
| Input | Path/query/header/body, schema, file, URL | Identify the input surface |
| Output | Response schema, data fields, download/export | Identify data exposure risks |
| Business | Action, state, precondition, side effect | Understand business impact |
| Resource controls | Rate limit, quota, pagination, timeout, size | Test for resource abuse |
| Dependencies | Downstream, database, provider, queue | Understand trust boundaries |
| Lifecycle | Active, deprecated, retired, version dates | Manage versions |
| Assessment | In-scope, test status, findings, evidence | Track testing progress |

Not every field is mandatory for every endpoint. However, sensitive endpoints must have clear owner, exposure, data classification, authentication/authorization, and business impact before deep testing.

### 5.1. Authentication Metadata

Explicitly record:

- Is authentication required?
- Which credential types are accepted?
- Which issuers, audiences, or client registrations are trusted?
- Does the endpoint support user sessions, service identities, or delegated tokens?
- Is MFA/step-up authentication required for sensitive actions?
- Do tokens/API keys have specific scopes or expiries?
- Is anonymous access intentional or a configuration needing verification?

Do not merely write "JWT protected." Two endpoints that both accept JWTs can differ in issuer, audience, scope, and policy. If tokens are forwarded from another service, record both the actor service and the final subject.

### 5.2. Authorization Metadata

Document each layer separately:

- **Function-level:** which principals/roles/scopes are allowed to invoke the operation?
- **Object-level:** objects belonging to which owner, tenant, or assignment may the caller access?
- **Property-level:** which fields are readable/writable by role and object state?
- **Tenant-level:** where is the tenant context obtained and how is it validated?
- **Relationship/workflow:** is the caller required to be the creator, approver, or assignee?

For example, a PATCH order endpoint may allow a customer to edit the address while in `DRAFT` state, but only staff may change the shipping status. The inventory should capture the relevant fields/actions and states so testing does not just send a single generic payload.

### 5.3. Input and Output Metadata

Record input locations:

- Path/query/header/cookie.
- JSON/XML/form/multipart body.
- File, archive, image, or document.
- Caller-supplied URL/hostname.
- Batch IDs, cursors, filters, sorts, and search expressions.
- GraphQL queries/variables or RPC messages.

For output, record data types and return channels:

- JSON fields, nested objects, and metadata.
- File downloads, previews, exports, or signed URLs.
- Error responses, headers, and redirects.
- Webhook/event payloads.
- Aggregate/count/search results.

This helps identify appropriate validation, SSRF, mass assignment, excessive data exposure, file inspection, and side-channel tests.

## 6. Data Classification and Sensitivity Levels

Each endpoint must describe the data it receives, reads, creates, modifies, returns, and forwards. Classification can use internal tiers such as:

| Classification | Examples | Suggested Testing Requirements |
|---|---|---|
| Public | Published catalog, public information | Verify integrity, abuse controls, and rate limits |
| Internal | Operational metadata, non-public info | Verify network boundaries and authentication |
| Confidential | Contracts, business data, internal reports | Verify object/tenant/property authorization |
| Personal data | Email, address, user profile | Verify owner scope, masking, export, and audit |
| Highly sensitive | Credentials, recovery codes, payment data, or specially protected records | Verify strict authorization, redaction, retention, and access audit |

Classification must follow organizational policy and applicable laws; do not assign legal labels based solely on field names. If an endpoint returns multiple data types, record the highest tier and list important field groups.

### 6.1. Data Flow and Downstream

An endpoint may receive data and forward it to another service, queue, or provider. Record:

- Which data is transmitted?
- Which downstream services/providers receive it?
- Which credentials are used and with what audience/scope?
- Is there transformation, masking, or enrichment?
- Where is the data stored and for what retention period?
- Where might retries, dead-letter queues, or exports create copies?

An endpoint might enforce strong authentication at ingress yet call downstream using an overly privileged service credential. The inventory needs to capture this flow to assess confused deputy risks and trust boundaries.

## 7. Mapping Business Flows and Object State

An endpoint inventory organized solely by HTTP route can miss business risks. Many APIs are only secure when invoked in the right sequence and state.

Example refund flow:

~~~text
GET /orders/{id}
  -> POST /orders/{id}/refund-requests
  -> POST /refund-requests/{requestId}/approve
  -> POST /refund-requests/{requestId}/execute
~~~

These operations may require:

- Only the order owner or support staff may create the request.
- The approver must differ from the creator if separation-of-duties policy applies.
- Only paid and not-yet-refunded orders may be processed.
- The amount must not exceed the remaining refundable amount.
- Execution may only run after valid approval.
- The request ID must be idempotent so retries do not issue duplicate refunds.

The inventory should link endpoints to workflow IDs, object types, before/after states, and actor roles. When building a test plan, test both individual endpoints and operation sequences: out-of-order calls, replays, swapping object IDs, modifying amounts, or skipping approval.

### 7.1. State/Action Matrix

| Object State | Action | Principal | Expectation |
|---|---|---|---|
| DRAFT | update | Owner | Allow editable fields |
| PENDING_REVIEW | update content | Submitter | Deny or require withdrawal per workflow |
| PENDING_REVIEW | approve | Assigned reviewer | Allow if reviewer is not submitter when policy requires |
| APPROVED | execute | Workflow service | Execute only once, idempotent |
| CANCELLED | execute | Any | Deny |

This state matrix serves as input for test cases, not an authorization conclusion inferred from endpoint names.

## 8. Detecting Undocumented, Shadow, and Zombie Endpoints

Compare design sources against runtime and source/deployment artifacts to uncover discrepancies:

- **Undocumented endpoint:** a route exists in code/runtime but is absent from specs/inventory.
- **Shadow API:** deployed or used outside governance processes.
- **Zombie API:** a version/route considered retired yet still active.
- **Unexpected exposure:** an internal service exposed via a public host or IP.
- **Unowned endpoint:** no owner can be identified.
- **Policy drift:** an endpoint's actual authentication, methods, or responses differ from its contract.

### 8.1. Multi-Dimensional Comparison

Cross-check:

1. OpenAPI operations against deployed routes/controllers.
2. Gateway/ingress routes against service listeners.
3. Runtime traffic against the endpoint inventory.
4. Versions and environments against deployment metadata.
5. Declared security policies against actual filter chain/gateway configs.
6. Response schemas against actual returned data fields.

An endpoint with no traffic over a short period is not necessarily a zombie; it may run on a monthly/quarterly schedule or rare events. Owner confirmation and an appropriate observation window are needed.

### 8.2. Endpoints Without an Owner

Assign `UNOWNED` or `NEEDS_REVIEW` status, recording discovery sources and confidence levels. If the endpoint is public or handles sensitive data, prioritize triage. Do not shut down an endpoint solely because an owner cannot be found; determine dependencies and impact before making changes.

## 9. From Inventory to Test Matrix

A good inventory should enable concrete test cases. One approach is combining these dimensions:

- Endpoint/method.
- Principal/role/client.
- Tenant/owner/relationship.
- Object state.
- Input class.
- Expected output/action.

You do not need to generate every Cartesian combination if the count is too large. Select combinations based on threat model, risk, and business rules; ensure negative tests cover critical boundaries.

### 9.1. Example Endpoint Test Matrix

| Endpoint | Principal | Object | Test Focus |
|---|---|---|---|
| GET /orders/{id} | Customer A | Order A | Reads accurate data and allowed fields |
| GET /orders/{id} | Customer A | Order B | BOLA/tenant isolation |
| PATCH /orders/{id} | Customer A | Order A, DRAFT | Field allowlist and state transition |
| PATCH /orders/{id} | Customer A | Order A, SHIPPED | Rejects edits to fields no longer allowed |
| POST /refunds | Customer A | Order A | Amount, ownership, idempotency, and business preconditions |
| POST /refunds/{id}/approve | Submitter | Refund A | Separation of duties |
| POST /refunds/{id}/approve | Assigned reviewer | Refund A | Permissions and approval state |
| GET /admin/audit | Customer A | Tenant data | Function-level authorization and data exposure |

### 9.2. Test Categories to Attach to Endpoints

| Category | Test Question |
|---|---|
| Authentication | Are missing credentials, invalid tokens, expired, or revoked tokens rejected? |
| Function authorization | Which roles/scopes are allowed to invoke this method? |
| Object authorization | Is changing an ID to another user's/tenant's object blocked? |
| Property authorization | Is reading or writing forbidden fields possible? |
| Input validation | Are types, ranges, enums, lengths, and nested objects validated? |
| Mass assignment | Can the client alter owner, role, price, or state? |
| SSRF | Can a client-supplied URL/host reach internal networks? |
| Resource consumption | Are pagination, batching, file size, query cost, and timeouts bounded? |
| Output filtering | Do errors, lists, exports, or nested resources leak fields? |
| Business flow | Can steps be skipped, replayed, or pushed into invalid states? |
| Logging/audit | Are actor, object, tenant, and decision logged safely? |
| Version/lifecycle | Do older APIs have weaker policies or remain public? |

Not every category applies to every endpoint. For instance, an endpoint that does not accept URLs may not need direct SSRF tests; a download endpoint needs file-state and cache tests; a GraphQL endpoint needs depth/cost tests.

## 10. Prioritizing Endpoints by Risk

Do not test every endpoint in the same order and depth. Prioritize by exploitation impact, reachability, and complexity.

Suggested factors:

- Exposure: Internet/public, partner, internal, or admin.
- Data sensitivity: personal, financial, confidential, credentials.
- Action impact: read, export, update, delete, approve, transfer, execute.
- Authentication strength and credential/delegation complexity.
- Authorization complexity: tenant, ownership, assignment, property, and state.
- Input risk: files, URLs, batches, query expressions, rich documents.
- Resource risk: expensive searches, reports, exports, fan-out, or streaming.
- Dependency risk: service credentials, third-party providers, and queues.
- Change history: new endpoints, deprecated, recently modified, or lacking owners.
- Threat signals: anomalous traffic, deny spikes, abuse reports, or prior incidents.

One grouping approach:

| Tier | Examples | Testing Approach |
|---|---|---|
| Critical | Admin privileges, payments/refunds, credential management, cross-tenant exports | Deep testing, multiple principals/states, workflows, and negative cases |
| High | PII, file upload/download, account management, partner webhooks | Test authn/authz, data exposure, input, and abuse |
| Medium | Internal data CRUD, bounded search | Test contracts, access boundaries, validation, and rate limits |
| Low | Public read-only catalog | Test integrity, availability, and data contract; still check for abuse |

This is a reference classification. Use your organization's risk model and do not downgrade risk merely because an endpoint sits on an internal network.

## 11. Example Inventory Record

A record can be stored as YAML or JSON. For example:

~~~yaml
apiId: order-api
endpointId: order-update-v2
environment: production
exposure: public
host: api.example.test
protocol: HTTPS
version: v2
operation:
  method: PATCH
  route: /api/v2/orders/{orderId}
  action: order.update
owner:
  team: commerce-platform
  contact: commerce-oncall
authentication:
  required: true
  mechanism: oauth2-jwt
  issuer: https://identity.example.test
  audience: order-api
authorization:
  function:
    - order:update
  object:
    rule: tenant-and-owner
  property:
    writable:
      - deliveryAddress
    forbidden:
      - tenantId
      - ownerId
      - total
      - status
data:
  input:
    - customer-delivery-address
  output:
    - order-summary
  classification: confidential
business:
  objectType: order
  allowedStates:
    - DRAFT
    - CONFIRMED
resourceControls:
  maxBodyBytes: 16384
  rateLimitProfile: customer-write
dependencies:
  - inventory-service
  - address-service
assessment:
  scope: in-scope
  priority: high
  status: not-tested
  evidenceSource:
    - openapi
    - gateway-config
    - runtime-traffic
~~~

This is an illustrative example. Do not store real secrets, tokens, or customer data in the inventory. Specific fields should align with the organization's API governance schema.

### 11.1. Do Not Record Only Desired Policies

Clearly separate:

- `declared`: policy in OpenAPI/design.
- `implemented`: policy found in source/config.
- `observed`: behavior verified at runtime.
- `verified_at`: verification timestamp and evidence.

If the spec says an endpoint requires JWT but runtime permits anonymous access, the inventory must not simply say "JWT protected." Record the discrepancy and create a finding for investigation.

## 12. Pre-Assessment Inventory Workflow

A workflow can proceed in the following order:

~~~mermaid
flowchart TD
    A[Approve scope and rules of engagement] --> B[Collect OpenAPI, code, and configs]
    B --> C[Discover from gateway, cloud, and runtime]
    C --> D[Normalize host, method, route, and version]
    D --> E[Merge records and save evidence sources]
    E --> F[Classify owner, exposure, and data]
    F --> G[Map authentication, authorization, and business flows]
    G --> H[Reconcile spec with implementation/runtime]
    H --> I[Prioritize risk and build test matrix]
    I --> J[Owner review and test readiness confirmation]
    J --> K[Execute in-scope assessment]
~~~

### Step 1: Confirm Scope

Record hosts, environments, test accounts/tenants, endpoint exclusions, rate limits, and prohibited actions. Identify contacts for incident reporting.

### Step 2: Collect Static Sources

Gather OpenAPI specs, GraphQL schemas, protos, gateway configs, route/controller mappings, deployment metadata, and client SDK inventories. Record the date/version of each source.

### Step 3: Controlled Runtime Discovery

Cross-check gateways, ingress, access logs, tracing, and service registries. If active discovery is needed, use only safe methods within scope. Do not fuzz or send data-mutating payloads during the inventory phase.

### Step 4: Normalize and Merge

Normalize methods, route templates, hosts, versions, and environments. Attach source records so it is clear whether an endpoint came from spec, code, gateway, or runtime. Keep separate records when policies or environments differ.

### Step 5: Classify Data and Permissions

Identify authentication, function/object/property authorization, tenant source, data classification, and state/workflow. If unknown, mark `UNKNOWN` instead of guessing.

### Step 6: Verify with Owners

Owners confirm active endpoints, consumers, purpose, test accounts, mock data, and side-effect boundaries. Endpoints without clear owners go into triage.

### Step 7: Build the Test Matrix and Prioritize

Select principals, tenants, object states, inputs, and expected outcomes for each endpoint. Prioritize high-risk endpoints and flows with major potential impact.

### Step 8: Baseline and Change Management

Freeze an inventory version for the assessment, storing timestamps and source hashes/revisions if applicable. When endpoints change during testing, update the record and re-evaluate affected test cases.

## 13. Inventory Quality Checks

An inventory can be long yet still lack quality. Verify:

- **Completeness:** have primary sources been collected? Were any hosts, environments, protocols, or endpoint families missed?
- **Accuracy:** do routes/methods/versions match runtime?
- **Ownership:** are business/technical owners and contacts identified?
- **Security context:** are authentication, authorization, and tenant boundaries verified or merely assumed?
- **Data context:** is input/output classification sufficient for prioritization?
- **Traceability:** do records contain sources, timestamps, confidence, and evidence references?
- **Lifecycle:** do active/deprecated/retired statuses reflect actual state?
- **Testability:** are test accounts, test data, safe workflows, and expected results available?

### 13.1. Confidence and Verification Status

The following statuses can be used:

| Status | Meaning |
|---|---|
| DISCOVERED | Found from one source, not yet verified |
| CORROBORATED | Supported by at least two sources or partially confirmed by owner |
| VERIFIED | Host/route/method/environment and owner/policy verified |
| NEEDS_REVIEW | Contradictions exist or critical information is missing |
| OUT_OF_SCOPE | Discovered outside authorized scope |
| RETIRED | Verified that the route is no longer served |

Do not use a single confidence score as a substitute for evidence. Record which source confirms what. For example, runtime logs prove a route is invoked, but do not prove ownership or data classification.

### 13.2. Coverage Metrics

Useful metrics include:

- Percentage of endpoints with assigned owners.
- Percentage of endpoints with verified method/route/version/environment.
- Percentage of endpoints with authn/authz metadata.
- Percentage of endpoints with data classification.
- Count of undocumented/shadow endpoints.
- Count of public endpoints lacking identified owners or authentication.
- Count of deprecated endpoints still receiving traffic.
- Percentage of critical/high endpoints with a test matrix and evidence.
- Count of discrepancies between spec, source, gateway, and runtime.

Do not use "number of collected endpoints" as the sole metric. A good inventory must be accurate enough to drive testing decisions.

## 14. Managing Test Accounts, Objects, and Test Data

The inventory should document which test accounts/tenants can test each endpoint and which object fixtures are permitted. Do not store passwords, tokens, or secrets in the inventory; store references to the test credential provisioning system if available.

Prepare representative principals and objects:

- Anonymous/unauthenticated.
- Standard user in tenant A.
- User in tenant B.
- Owner and non-owner.
- Staff/support.
- Reviewer/approver.
- Scoped admin.
- Service identity/delegated subject.

Prepare objects in states such as `DRAFT`, `PENDING`, `APPROVED`, `SUSPENDED`, `ARCHIVED`, or `DELETED` depending on the business domain. Use reproducible synthetic data; do not use real customer records unless explicitly approved with appropriate controls.

### 14.1. Safe Test Data and Cleanup

Each test case should record:

- Test tenant/account.
- Object fixture ID.
- Initial state and expected final state.
- Possible side effects.
- Rollback or cleanup method.
- Person responsible if the test fails.

For payments, email, SMS, webhooks, or file processing, use sandbox/mock destinations and synthetic data. If side effects cannot be avoided, a separate approved test plan is required. Do not let assessment tests create real transactions or send notifications to real users.

## 15. Evidence and Traceability of Assessment Results

Each test case should link to an endpoint record so results are reproducible:

- Endpoint ID and inventory version.
- Test case ID, timestamp, and tester/tool.
- Principal/client/tenant fixture used.
- Object reference and state.
- Redacted request/response.
- Observed authorization decision and business outcome.
- Associated log/trace/request IDs.
- Finding ID, severity, and remediation owner if applicable.

Do not store raw tokens, passwords, cookies, or sensitive payloads intact in evidence. Capture masked responses; keep raw artifacts only when truly necessary and under proper access control and retention.

### 15.1. Distinguishing Findings from Observations

Not every inventory discrepancy is a vulnerability:

- A route missing from the spec is an observation requiring verification.
- A public endpoint without authentication may be a valid design if the data is public; check scopes and abuse controls.
- An endpoint returning 403 to an unauthorized user is correct behavior, not a finding.
- An endpoint able to access another tenant's object is a finding requiring evidence and impact analysis.

Clearly state expected behavior, observed behavior, evidence, affected endpoint, preconditions, and impact. Avoid drawing conclusions solely from a route name or a single status code.

## 16. Example Inventory Assessment for an Endpoint Group

Suppose a document management system has the following operations:

| Endpoint | Primary Input | Data/Output | Permissions to Verify | Key Risks |
|---|---|---|---|---|
| POST /files | Multipart file, folder ID | Creates quarantine file | Upload permission, tenant/folder scope | Malware, parser abuse, quota |
| GET /files/{id} | File ID | Metadata | Object/property authorization | BOLA, metadata leakage |
| GET /files/{id}/download | File ID | Binary/signed URL | Owner/share, file state CLEAN | Unauthorized download, stale URL |
| POST /files/{id}/share | User/email, permission | Share relationship | Owner/admin, allowed permissions | Privilege escalation |
| GET /exports/{id} | Export ID | Report/file | Creator/tenant, export state | Cross-tenant data exposure |
| POST /webhooks | Event payload/signature | Event processing | Provider identity/signature | Spoofing, replay |

From this inventory, the testing team can construct tests to:

1. Upload files with mismatched MIME types, oversized archives, and test malware files in a sandbox.
2. Read metadata/download files belonging to another tenant.
3. Download files while still in `QUARANTINED` or `REVOKED` state.
4. Modify permissions in a share request to attempt privilege escalation.
5. Access export jobs created by another user.
6. Send invalid webhook signatures or replay valid events.

Each test must use safe fixtures, target in-scope endpoints, and have owner-confirmed expected results. The inventory guides testing; final conclusions must rest on actual requests/responses, state, and evidence.

## 17. Pre-Testing Checklist

- [ ] Scope, environments, hosts, tenants, test accounts, and rules of engagement have been approved.
- [ ] OpenAPI, source mappings, gateway/ingress, cloud, and runtime evidence have been collected.
- [ ] Endpoints are identified by service, host, environment, version, method, and route template.
- [ ] GraphQL, gRPC, WebSocket, webhook, file, admin, and internal APIs within scope have been reviewed.
- [ ] Specs have been reconciled against implementation and runtime.
- [ ] Out-of-scope endpoints are logged without active testing prior to approval.
- [ ] Each endpoint has an owner or `unowned`/`needs review` status.
- [ ] Authentication mechanisms and issuer/audience/client contexts are recorded.
- [ ] Function, object, property, and tenant authorizations are documented.
- [ ] Inputs, outputs, data classifications, and downstream flows are recorded.
- [ ] Key business actions, object states, and side effects are mapped.
- [ ] Rate limits, quotas, sizes, timeouts, and pagination are recorded where applicable.
- [ ] Endpoints are prioritized by exposure, data sensitivity, and business impact.
- [ ] Test matrix includes principals, tenants, objects, states, inputs, and expected outcomes.
- [ ] Test data is synthetic/sandbox; cleanup and rollback procedures are defined.
- [ ] Evidence format, redaction, request IDs, and finding owners are agreed upon.
- [ ] Inventory includes versions, evidence sources, timestamps, and verification statuses.

## Conclusion

An endpoint inventory is the foundation for an API security assessment with complete scope and traceable results. Confirm scope first, perform discovery from multiple sources, normalize each operation by host/environment/version/method/route, and then enrich with owner, authentication, authorization, object/tenant, data, and business flow details. Reconcile specs against source and runtime to uncover missed endpoints; convert each record into a test matrix and prioritize by risk. When the inventory has evidence sources, verification statuses, and safe test data, the assessment team can test the right endpoints, permissions, and business impacts without accidentally expanding beyond the authorized scope.
