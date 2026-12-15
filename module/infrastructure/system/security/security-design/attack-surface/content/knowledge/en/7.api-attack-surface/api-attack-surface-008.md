# Undocumented parameter

## Learning Objectives

After this lesson, you will be able to:

- Explain what undocumented parameters in an API are and why they appear.
- Distinguish between documented parameters, internal parameters, deprecated parameters, and unverified parameters.
- Discover traces of parameters from OpenAPI, source code, SDKs, logs, gateway configurations, and observable authorized traffic.
- Verify parameter behavior in approved environments and scope.
- Assess risks regarding authorization, data leakage, state modification, resource abuse, and compatibility.
- Build a parameter catalog with owner, data type, usage permissions, defaults, and evidence.
- Propose controls to reduce hidden behaviors, redundant parameters, and drift between documentation and implementation.

## 1. What is an undocumented parameter?

An **undocumented parameter** is a parameter that an API or service can accept, process, or respond to in a specific way, yet is not fully described in the applicable official API documentation.

Parameters can reside in:

- URL query strings.
- Path parameters within the route.
- HTTP headers.
- Cookies or session metadata.
- Request bodies, commonly in JSON, form, or multipart format.
- Messages sent via webhooks, queues, or integration protocols.

For example, API documentation may describe a search endpoint with only parameters **q** and **page**, while the implementation also accepts **sort**, **includeArchived**, or **debug**. These extra parameters could be valid features awaiting documentation updates, internal options, remnants from older versions, or a design flaw.

The fact that an API accepts an undocumented parameter does not automatically prove a vulnerability exists. You must determine whether the parameter actually affects processing or is simply ignored, who is permitted to use it, what its impact is, and whether the behavior is approved by the owner.

## 2. Why do undocumented parameters appear?

### 2.1. Documentation and implementation out of sync

APIs may be updated repeatedly while OpenAPI specifications, developer docs, or developer portals are not updated at the same time. A new parameter added to support a feature can exist in production without appearing in documentation.

### 2.2. Parameters serving internal purposes

Development teams may add parameters for testing, operations, or support—such as enabling diagnostic details, selecting a tenant, adjusting log levels, or toggling a test mode.

If internal parameters remain callable from public clients, the organization must re-evaluate trust boundaries and controls. Never rely on users not knowing a parameter name to protect sensitive functions.

### 2.3. Backward compatibility and deprecated parameters

An API may continue supporting parameters from older versions to avoid breaking existing clients. Such parameters may no longer be mentioned in newer docs yet still affect processing logic.

Deprecated parameters require an owner, a support sunset deadline, and a migration plan. Otherwise, the organization struggles to know which clients still depend on them and cannot safely remove legacy behavior.

### 2.4. Differences across clients

Web frontends, mobile apps, SDKs, partner applications, and internal jobs may send different sets of parameters. Public documentation often covers only a primary flow, whereas internal clients use extra fields or headers for dedicated functions.

Distinguish parameters sent by clients from values injected by gateways or backends. An internal header is trustworthy only when generated or validated across an appropriate trust boundary.

### 2.5. Frameworks and libraries automatically binding fields

Some frameworks automatically bind data, filters, pagination, sorting, or serialization. Undescribed fields may still be bound into objects or influence queries if configured too permissively.

Understand framework behavior and explicitly control which fields can be accepted from clients.

### 2.6. Lack of API lifecycle governance

APIs may be deployed rapidly, copied from another service, or opened as test endpoints and forgotten. Missing schema review, versioning, and contract testing workflows allows hidden parameters to persist long-term.

## 3. Parameter classification and verification states

Do not lump all undocumented parameters into one bucket. Classify them by origin, behavior, and management state.

| Type | Meaning | Handling |
|---|---|---|
| Documented parameter | Described in current schemas or documentation | Verify types, permissions, bounds, and behavior |
| Undocumented but supported | Supported by implementation while documentation lags | Confirm owner, purpose, and update documentation |
| Internal parameter | Intended solely for authenticated internal services or clients | Verify trust boundaries and invocation permissions |
| Deprecated parameter | Retained for compatibility with a removal plan | Record deadline and monitor remaining active clients |
| Ignored parameter | Request includes the field, but the system ignores it | Record to avoid confusion; consider rejecting unknown fields |
| Unknown parameter | Unclear whether processed or who owns it | Keep in pending state; verify under controlled conditions |
| Unsafe parameter | Exhibits behavior causing unintended impact or privilege bypass | Handle through finding and remediation workflows |

A parameter can transition between states over time. For instance, an unverified parameter may be confirmed as a valid internal feature, then either published in the schema or removed.

## 4. Where can parameters appear?

### 4.1. Query parameters

Query parameters appear after the question mark in a URL and are commonly used for searching, filtering, pagination, or display options.

Illustrative example:

~~~http
GET /v1/orders?q=invoice&page=2 HTTP/1.1
Host: api.example.test
~~~

An endpoint might accept extra options such as `sort`, `fields`, or `include`. Verify allowlists, data types, limits, and access permissions on returned data.

### 4.2. Path parameters

Path parameters identify resources or objects within the URL path.

~~~http
GET /v1/accounts/12345/orders HTTP/1.1
Host: api.example.test
~~~

Distinguish resource IDs from access rights. Knowing or changing an identifier must never allow a user to access another tenant's data.

### 4.3. Header parameters

Headers can carry version, format, language, tenant, or request tracing metadata. Some headers are injected by gateways when forwarding requests to backends.

For instance, a header like **X-Request-ID** supports request tracking. Headers carrying tenant or internal identity must be generated, overwritten, or verified at a trust boundary; never directly trust values sent by untrusted clients.

### 4.4. Body parameters

JSON bodies or form data can contain more fields than declared in the public schema.

~~~http
POST /v1/profile HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "displayName": "An",
  "locale": "vi-VN"
}
~~~

Extra fields may be ignored, auto-bound, or modify object properties. Pay special attention to fields related to roles, owners, tenants, account status, pricing, permissions, and internal metadata.

### 4.5. Cookies and session metadata

Cookies are commonly used for sessions, UI preferences, or client state. Never use client-controlled cookies as authorization proof without proper signatures or verification mechanisms.

### 4.6. Parameters in webhooks and integration messages

Webhooks, message queues, and event payloads can also contain undocumented fields. These fields can influence consumers, workflows, or downstream systems. Enforce schema controls and sender authentication.

## 5. Why do undocumented parameters matter for the API attack surface?

### 5.1. Expanding callable behavior

An undisclosed parameter can trigger functionality omitted from threat modeling or contract testing. If that functionality is sensitive, it adds attack surface that must be governed.

### 5.2. Drift between expectations and execution

Clients, testers, and owners rely on documentation to understand an API. If the backend processes extra fields outside the schema, runtime behavior diverges from the published contract. This divergence complicates reviews, monitoring, and incident response.

### 5.3. Insufficient authorization risk

Fields like **ownerId**, **tenantId**, **role**, or **isPrivileged** may get bound into objects without proper permission checks. This is a common risk pattern associated with mass assignment or broken object property level authorization.

### 5.4. Unintended data exposure

Parameters such as **include**, **fields**, **expand**, or debug options can cause responses to return extra internal data, metadata, or unnecessary attributes. Enforce field- and data-level permissions.

### 5.5. Resource abuse

Parameters controlling page size, depth, record counts, sorting, filtering, or data expansion can turn queries resource-intensive. Defaults and upper bounds must be explicitly enforced.

### 5.6. Uncontrolled compatibility and operations

Hidden parameters may be used by legacy clients without the API team's knowledge. Removing or changing them abruptly can break integrations; keeping them forever can preserve unsafe behavior.

## 6. Discovery sources for undocumented parameters

Discovery should combine documentation, source code, configurations, clients, and authorized operational data.

| Source | Discoverable Information | Limitations |
|---|---|---|
| OpenAPI/Swagger | Schemas, query, path, header, and body fields | May be stale or miss endpoints |
| API gateway configuration | Routes, policies, rewrites, and headers | May reflect only the gateway layer |
| Source code and DTOs | Bound fields, validation, and handling logic | Must match the exact deployed version |
| SDKs and client libraries | Parameters clients actually send | May retain parameters from older versions |
| Web/mobile applications | Requests generated by official apps | Reflects only observed flows |
| Test and contract suites | Payloads, edge cases, and expectations | May not cover every function |
| Application logs | Parameters appearing in requests | Must protect sensitive data and log access |
| API analytics/APM | Frequencies, clients, and endpoints | May strip or redact values |
| Webhook/event schemas | Fields in integration messages | Must inspect each producer and consumer |
| Tickets and change history | Reasons for adding parameters and owners | Records may be incomplete |

No single source guarantees completeness. Reconcile schemas, code from the running version, and authorized observed requests.

## 7. Controlled discovery process

### Step 1: Confirm scope and version

Record the approved APIs, hostnames, environments, versions, test tenants, accounts, request sources, and methods.

Never extrapolate testing authorization from one endpoint to an entire hostname, API gateway, or backend system.

### Step 2: Gather current schemas

Collect OpenAPI specifications, API catalogs, endpoint docs, and deployed versions. Record timestamps, sources, and relevant commits or releases.

### Step 3: Collect parameters from official clients

Inspect SDKs, frontends, mobile apps, integration clients, and test suites. For traffic, use only data you are authorized to access and processed in line with privacy policies.

### Step 4: Reconcile with implementation

Inspect route handlers, DTOs, validation, serializers, query builders, middleware, and gateway policies in the corresponding version. Identify which fields are accepted, which are used, and which are ignored.

### Step 5: Build a candidate parameter list

For each parameter, record location, type, discovery source, endpoint, version, intended purpose, and confidence level. Do not label a parameter a vulnerability merely because it is absent from documentation.

### Step 6: Safely verify behavior

Prefer test or staging environments with mock data. Use valid, benign values and provisioned accounts. Observe responses, logs, and before/after states without accessing others' data or making unauthorized changes.

### Step 7: Confirm with owner

The development team or API owner confirms purpose, usage permissions, dependent clients, and plans to document or remove the parameter.

### Step 8: Record outcomes and assign actions

Classify the parameter, assess risk, assign an owner, set deadlines, and define post-remediation verification.

## 8. Verifying parameters without unnecessary impact

Verification must answer: is the parameter accepted, does it affect processing, who is permitted to use it, and does its impact match design?

### 8.1. Compare against a baseline request

In an approved environment, construct a baseline request using only documented parameters. Record the response code, response schema, processing time, and test data state.

Then vary each candidate parameter independently. This isolates which parameter creates a difference and avoids confusion from changing multiple variables simultaneously.

### 8.2. Use benign values

Prefer valid, bounded values free of sensitive data. Never use error-inducing payloads, OS commands, data-access expressions, or privilege-altering values in production.

If sensitive fields like roles or tenants must be verified, use owner-prepared fixtures and test accounts.

### 8.3. Observe behavior and side effects

Observe:

- Does the API accept or reject the field?
- Does the response change in an expected way?
- Does the field appear in the stored object or persisted data?
- Does it trigger side effects or background jobs?
- Are corresponding logs or audit events generated?
- Are server-side permission checks enforced?

Do not conclude a field is supported solely from an HTTP `200`. Inspect the response, state, and actual behavior.

### 8.4. Avoid bulk parameter guessing

Do not brute-force parameter names or send high-volume payloads to production. That can cause load, noisy logs, unintended triggers, or data impact.

To check coverage, rely on schemas, source code, test suites, and authorized telemetry, designing bounded tests in safe environments.

## 9. Signals requiring attention

A parameter merits closer inspection if it exhibits one or more of these traits:

- Absent from current schemas yet processed by the backend.
- Appears only in internal clients or legacy versions.
- Names suggesting privileges, tenant, owner, role, or elevated state.
- Alters result sets, returned fields, or record scope.
- Enables debug, verbose output, or test modes.
- Controls URLs, hosts, callbacks, or external data sources.
- Increases query limits, depth, or record counts.
- Can overwrite server-managed values.
- Lacks clear validation, auditing, or ownership.
- Behaves differently between gateway and backend.

A parameter name is only a clue. Verify actual behavior and usage permissions before classifying.

## 10. Commonly associated security risks

### 10.1. Mass assignment

Mass assignment occurs when an application binds multiple fields directly from a request into an object or model without restricting allowed fields.

For example, a profile update endpoint only needs **displayName**, yet permissive object binding may accept administrative fields like **accountStatus** or **role**. If the backend does not restrict modifiable fields, users can alter attributes outside their scope.

Controls:

- Use dedicated DTOs per operation.
- Allowlist writable fields.
- Separate client-managed fields from server-managed fields.
- Enforce object-level and property-level authorization.
- Write tests confirming disallowed fields are rejected or safely ignored.

### 10.2. Broken object property level authorization

An API may allow a user to read or modify an attribute they are unauthorized to access, even if they are permitted to invoke the endpoint generally.

Enforce permissions at both field and object levels, covering response serialization and update operations. Do not check only endpoint access.

### 10.3. Excessive data exposure

Data-expansion or field-selection parameters can leak internal attributes. The backend must construct responses according to schemas and caller permissions rather than returning full objects and relying on the frontend to hide fields.

### 10.4. Broken function level authorization

Undisclosed parameters or routes can trigger administrative functions. Every function requires server-side permission checks; never rely on the official client omitting a button or field.

### 10.5. Server-side request forgery and URL fetching

Parameters accepting URLs or hostnames for backend resource retrieval require strict controls. Allow only business-valid destinations, verify DNS and resolved IP addresses, restrict redirects, block internal networks and cloud metadata per architecture, and enforce timeouts and response size limits.

Never use an unverified URL parameter to probe internal systems. Evaluation must use owner-provided fixtures and test targets.

### 10.6. Resource exhaustion

Page size, depth, filter, sort, or export parameters can make queries expensive. Enforce defaults, maximum limits, timeouts, quotas, and monitoring.

### 10.7. Parameter pollution and inconsistent interpretation

If the same parameter appears multiple times or in multiple locations, the gateway and backend may select different values. This can cause mismatches in validation, caching, or authorization.

Explicitly define behavior for duplicate parameters, invalid data types, and fields appearing simultaneously in query and body. Reject ambiguous cases unless required.

## 11. Parameter controls in API design

### 11.1. Clear, versioned schemas

Each endpoint should have a schema specifying:

- Parameter name and location.
- Data type and format.
- Required vs. optional.
- Default value.
- Allowed value set or bounds.
- Business meaning.
- Permitted roles or scopes.
- Read, write, or side-effect impact.
- Current, deprecated, or internal status.

Schemas must match the running version and be reviewed alongside source changes.

### 11.2. Allowlisting instead of accepting all fields

Backends should accept only fields necessary for the operation. Undefined fields should be rejected or handled under a consistent policy; for sensitive endpoints, explicit rejection catches schema mismatches early.

### 11.3. Server-side validation

Validate types, lengths, formats, value ranges, element counts, and cross-field relationships. Frontend validation only improves UX; the backend must validate independently.

### 11.4. Separating input data from internal attributes

Never bind requests directly into entities or models containing sensitive fields. Use DTOs and explicit mappings to define what clients can change.

### 11.5. Field-level authorization

Permissions must apply to both reads and writes. Someone may be allowed to view an account's name and status but not authentication details, financial data, or admin attributes.

### 11.6. Resource limits

Enforce default and maximum page sizes, nesting depth limits, filter counts, string lengths, expanded field counts, processing timeouts, and per-caller quotas.

### 11.7. Never trust internal headers from clients

Gateways should strip or overwrite client-supplied internal headers before injecting verified values. Backends should trust headers only from authenticated proxies or service identities per design.

## 12. Managing internal and deprecated parameters

### 12.1. Internal parameters

Internal parameters need a documented purpose, permitted callers, network or service-identity boundaries, logging, and an owner. If callable from the Internet, they must enforce corresponding authentication and authorization.

Never use obscure names or secret documentation as a protection mechanism.

### 12.2. Deprecated parameters

For deprecated parameters:

1. Record the version where deprecation begins.
2. Identify remaining active clients and owners.
3. Announce the end-of-support date.
4. Track request frequency per client without storing unnecessary sensitive data.
5. Provide a migration alternative.
6. Disable in test environments first.
7. Confirm no dependencies remain before removal.
8. Update schemas, documentation, and changelogs.

### 12.3. Ignored parameters

If an API ignores undefined fields, document that behavior and consider returning explicit validation errors. Silent ignoring can mislead clients into thinking a request took effect when the server never processed the field.

## 13. Contract testing and automation

### 13.1. Contract tests

Contract tests compare live requests/responses against published schemas. Testing should cover required fields, optional fields, wrong types, out-of-bounds values, unknown fields, and error behavior.

### 13.2. Schema drift detection

In pipelines, compare reviewed OpenAPI specs or schemas against routes and DTOs of the build artifact. Detect newly added, removed, or type-changed parameters prior to deployment.

### 13.3. Negative tests

Use test fixtures to confirm:

- Disallowed fields do not modify internal attributes.
- Under-privileged callers cannot read or write sensitive fields.
- Out-of-bounds parameters are rejected.
- Duplicate parameters are handled consistently.
- URL or filter values cannot expand access scope beyond design.
- Responses contain no unauthorized attributes.

### 13.4. Testing across versions

Newer API versions may retain older behaviors. Test both currently operating versions and upcoming releases, especially when deprecating or changing parameters.

## 14. Logging and monitoring parameter usage

Logs help detect clients sending undocumented parameters or abnormal behavior shifts. However, full request logs can capture personal data, tokens, or secrets.

Log minimal metadata:

- Endpoint and API version.
- Parameter or schema field name.
- Verified client/application ID.
- Validation outcome.
- Count or type of unknown fields.
- Request ID, timestamp, and processing outcome.
- Owner and environment where identifiable.

Never log secret values, tokens, passwords, or full sensitive data. Apply masking, sampling, and appropriate log access controls.

Alerts may include:

- Internal parameters arriving from unauthorized clients.
- Sensitive fields submitted in regular requests.
- Spikes in unknown fields following a deployment.
- Legacy clients continuing to send deprecated parameters.
- Requests with duplicate parameters or anomalous data types.
- Data- or resource-controlling parameters exceeding thresholds.

A request containing an unknown field is not automatically an attack. It may come from a stale client, integration bug, or undocumented update. Analyze by caller, version, and context.

## 15. Managing the undocumented parameter catalog

A record should help owners and reviewers understand what the parameter does, who may use it, and how to verify it.

| Field | Content |
|---|---|
| Parameter ID | Identifier |
| API endpoint | Relevant endpoint and version |
| Name/location | Parameter name, query/path/header/body/cookie |
| Data type | String, integer, boolean, array, or object |
| Purpose | Business or operational function |
| Discovery source | Schema, code, SDK, logs, or client |
| Status | Documented, internal, deprecated, ignored, unknown |
| Allowed callers | Client, service identity, or role |
| Default/constraints | Default value and bounds |
| Data sensitivity | Sensitivity level if data-related |
| Side effect | Read, write, background job, or state change |
| Owner | Responsible team |
| Evidence | Request ID, commit, test, or reference document |
| Review date | Review date |
| Remediation | Document, restrict, deprecate, or remove |

Illustrative record example:

~~~yaml
parameter_id: API-PARAM-017
endpoint: /v2/orders
location: query
name: includeArchived
type: boolean
purpose: "Allows displaying archived orders in reports"
discovery_source:
  - backend_request_dto
  - approved_test_client
status: undocumented_supported
allowed_callers:
  - reporting-service
constraints:
  default: false
  authorization: reporting_scope_required
side_effect: read_only
owner: order-platform
evidence:
  reference: contract-test-184
  observed_at: "2026-11-20"
review_date: "2027-02-20"
remediation: update_openapi_and_public_docs
~~~

Values in the example are purely illustrative. Actual owners, callers, and evidence references must come from the organization's management systems.

## 16. Practical example: undocumented field in a profile update API

A user profile update API is documented with fields **displayName** and **locale**. During code review and contract testing, the team discovers an older DTO still includes **accountStatus**. This field binds into the model yet is absent from the current OpenAPI spec.

Handling workflow:

1. **Record:** log a finding with endpoint, body location, field name, API version, and discovery source.
2. **Confirm with owner:** the API team confirms the field remained from an old administrative feature.
3. **Verify behavior:** using fixtures and test accounts in staging, check whether the field persists into the model.
4. **Assess permissions:** check whether regular callers can alter account status or only admin roles are permitted.
5. **Remediate:** split DTOs for profile updates, allowlist **displayName** and **locale**, and enforce backend authorization.
6. **Test:** add negative tests confirming **accountStatus** cannot be modified through the regular profile endpoint.
7. **Update documentation:** update OpenAPI, changelog, and parameter catalog.
8. **Monitor:** monitor requests from legacy clients and remove obsolete mappings per plan.

This example shows an undisclosed field may simply be a remnant of an older design, yet if it binds and writes to the model, it must be controlled as part of the API surface.

## 17. Finding remediation workflow

Once an undocumented parameter is confirmed, remediation depends on purpose and risk:

- **Document:** if the parameter is valid, intended to be supported, and has clear permissions.
- **Restrict callers:** if intended solely for internal clients or services.
- **Add validation:** if types, value ranges, or limits are unclear.
- **Separate DTOs and allowlist:** if the parameter can affect internal fields.
- **Add authorization:** if the parameter controls sensitive data or functions.
- **Minimize response data:** if the parameter expands returned fields beyond authorization.
- **Bound resources:** if the parameter affects queries, depth, or exports.
- **Deprecate and remove:** if no longer needed or lacking dependent clients.
- **Incident response:** if evidence shows the parameter was abused or unauthorized data was accessed.

Every change requires an owner, ticket, version, test plan, rollback path, and post-deployment verification evidence.

## 18. Undocumented parameter review checklist

- [ ] API, version, endpoint, and environment are within authorized scope.
- [ ] Current OpenAPI/schemas are collected.
- [ ] Parameters from code, DTOs, SDKs, clients, and logs are reconciled.
- [ ] Query, path, header, cookie, and body locations are distinguished.
- [ ] Candidate parameters record source, timestamp, and confidence level.
- [ ] Functionality and owner are confirmed.
- [ ] Internal parameters have authorized callers and service identities.
- [ ] Data types, defaults, value ranges, and bounds are defined.
- [ ] Read/write permissions are checked at function, object, and field levels.
- [ ] Mass assignment and excessive data exposure are reviewed.
- [ ] URL, filter, sort, and pagination parameters have appropriate bounds.
- [ ] Duplicate parameters and gateway/backend interpretation are defined.
- [ ] Verification uses approved accounts, data, and environments.
- [ ] No destructive operations or out-of-scope data access occurred.
- [ ] Contract tests and negative tests cover unknown fields.
- [ ] Logs do not store secrets or full sensitive data.
- [ ] Deprecated parameters have owners and removal deadlines.
- [ ] Documentation and schemas are updated with the deployed release.
- [ ] Post-remediation verification and dependent-client tracking are in place.

## 19. Common mistakes

**Treating every unknown parameter as a vulnerability:** a parameter may be valid with lagging documentation. Verify behavior and purpose.

**Checking only OpenAPI:** schemas may diverge from source code or production versions. Reconcile implementations and observable clients.

**Believing frontend field hiding is sufficient:** requests can be sent directly. Backends must validate fields and permissions independently.

**Binding entire requests onto entities:** this easily lets internal fields be modified unexpectedly. Use DTOs and allowlists.

**Using HTTP `200` as proof:** a success response does not prove a parameter took effect or is permitted.

**Bulk-guessing parameter names in production:** can cause load, side effects, and noisy logs. Use schemas, code, tests, and approved environments.

**Ignoring internal parameters:** internal features can leak via public APIs without authentication and authorization.

**Failing to track legacy clients:** removing parameters can break integrations. Measure dependencies and plan deprecations.

**Logging full requests:** can leak tokens, personal data, or secrets. Log only necessary metadata and mask values.

**Not assigning an owner:** parameters without someone accountable persist indefinitely without clear decisions.

## 20. Conclusion

Undocumented parameters are an easily overlooked part of the API attack surface because actual behavior can diverge from published schemas and docs. Hidden parameters can be valid features, legacy compatibility hooks, or weaknesses in authorization, data exposure, and resource limits.

Effective management requires reconciling schemas, code, SDKs, clients, and logs; verifying within authorized scope; classifying by purpose and caller; and then documenting, restricting, controlling, or removing them. Contract tests, allowlists, explicit DTOs, server-side authorization, and change monitoring keep the API contract aligned with actual implementation behavior.

## Key Terms to Remember

- **Undocumented parameter:** a parameter accepted or processed by an API that is not fully described in current documentation.
- **API contract:** a specification describing endpoints, requests, responses, data types, and supported behavior.
- **OpenAPI:** a machine-readable specification for describing HTTP APIs.
- **Mass assignment:** binding request fields onto an object/model without restricting permitted fields.
- **DTO:** Data Transfer Object used to define request or response structures.
- **Authorization:** checking which actions a caller is allowed to perform on which resources.
- **Schema drift:** divergence between schemas/documentation and actual implementation.
- **Contract test:** testing that verifies requests/responses conform to the API contract.
- **Deprecation:** a status announcing that a parameter or feature will lose support.
- **Parameter pollution:** situations where repeated parameters or parameters in multiple locations cause processing layers to interpret them differently.
- **Excessive data exposure:** an API returning more data than the caller is authorized for or needs.
- **Least privilege:** granting only the minimum permissions required for a task.
