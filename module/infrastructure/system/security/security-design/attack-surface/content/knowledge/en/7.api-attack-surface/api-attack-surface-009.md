# API version

A product may expose APIs to web applications, mobile apps, partners, and internal systems. Over time, an API's data structures, business rules, and security mechanisms evolve. To support clients unable to upgrade simultaneously, organizations often maintain multiple API versions in parallel. While this preserves compatibility, it also multiplies the number of endpoints and processing paths that must be protected.

An **API version** identifies a set of communication contracts shared by client and server, including paths, methods, request/response structures, business rules, and error behavior. A version may be expressed in the URL, headers, media types, or another routing mechanism.

In attack surface management, every active API version is part of the exposure surface. Older versions may still be reachable from the Internet, use outdated authentication mechanisms, lack authorization checks added in newer versions, or return more data than needed. Therefore, versions must be inventoried, assigned owners, compared across security controls, and managed through a lifecycle from release to end-of-life.

## 1. Why does API versioning affect security?

An API is a contract between components. Whenever the contract changes, the attack surface can change too:

- A new endpoint can introduce additional entry points or sensitive functions.
- A new response field can leak data if access controls are not updated.
- An older version can retain obsolete authentication, authorization, or error handling.
- A gateway might route newer versions through security middleware while older versions take another processing path.
- Legacy clients may continue calling endpoints the team assumed were retired.
- Schema changes can expose internal fields or allow clients to write unauthorized attributes.

Consequently, the number of supported versions, how much they differ, and how routing works directly affect attack surface manageability.

### 1.1. What does an API contract cover?

An API contract is more than a list of URLs. It typically defines:

- Endpoints and HTTP methods.
- Path parameters, query parameters, headers, and request bodies.
- Data types, required fields, default values, and limits.
- Response structures and error codes.
- Authentication mechanisms and token requirements.
- Authorization rules across functions, objects, and tenants.
- Pagination, filtering, sorting, and request limit rules.
- Idempotency, retry behavior, and state handling.
- Compatibility conditions and support windows.

During security reviews, compare the entire contract and actual behavior across versions—not just URL strings.

## 2. Versioning and routing approaches

No single versioning scheme fits every system. What matters is that version selection is explicit, consistent, and observable.

### 2.1. Version in the URL path

Example:

~~~text
GET /api/v1/customers/123
GET /api/v2/customers/123
~~~

Advantages:

- Version is immediately visible in logs, documentation, and gateway configs.
- Easy to route and manage policies per version.
- Clients choose versions explicitly.

Points to watch:

- Routes for older versions may linger and remain directly accessible.
- Multiple routes can emerge with overlapping functionality but differing implementations.
- Ensure authentication, authorization, and request-limit middleware apply uniformly.

### 2.2. Version in headers

Clients send version metadata via a dedicated or contract-defined header.

Example:

~~~http
GET /api/customers/123 HTTP/1.1
Host: api.example.com
API-Version: 2
~~~

The advantage is URLs remain unchanged across version transitions. However, the version is not obvious in the URL; logs, caches, and gateways must account for this header. If cache keys or routing policies ignore the header, responses from one version may be served to clients using another.

### 2.3. Version via media type or content negotiation

Clients and servers can use `Accept` or `Content-Type` headers to express representation format and version.

Example:

~~~http
Accept: application/vnd.example.customer-v2+json
~~~

This fits cases where versions differ primarily in representation. Ensure the server performs negotiation properly, rejects unsupported media types, and logs the actual selected version.

### 2.4. Version via query parameter

Example:

~~~text
GET /api/customers/123?api_version=2
~~~

This is simple to add in some systems, yet requires close attention to caching, logging, and default behavior. If parameters are ignored or unexpected defaults apply, clients may receive a different contract than intended.

### 2.5. Comparing version representations

| Representation | Advantages | Risks to Manage |
|---|---|---|
| URL path | Clear, easy to route and observe | Old routes remain reachable; middleware must stay uniform |
| Header | Stable URLs, flexible | Caches and gateways must inspect header; version less visible in URLs |
| Media type | Suits representation changes | Complex negotiation; unsupported types must be handled clearly |
| Query parameter | Easy to attach to existing endpoints | Defaults, cache keys, and logs can become inconsistent |

Choose one primary convention for public APIs and document it clearly. If multiple selection mechanisms must be supported, define precedence order and behavior when clients send conflicting values.

## 3. Distinguishing API version from related concepts

- **API version:** the version of the contract or behavior consumed by clients.
- **Application release:** the release version of the backend application or service. One backend release may serve multiple API versions.
- **Schema version:** the version of a data or message structure. Schemas may evolve independently of the API contract.
- **Protocol version:** the underlying transport protocol version, such as HTTP or TLS.
- **Endpoint revision:** an isolated change to a single endpoint or group of functions; not necessarily a new API version.

Do not infer API version from backend release numbers. One backend can simultaneously serve `v1` and `v2`; conversely, one API version can span multiple backend releases.

## 4. What risk areas do multiple versions create?

### 4.1. Inconsistent security controls

Newer versions may gain stronger authentication, per-object authorization, request limits, or response field filtering. If older versions are not updated accordingly, they can serve as a bypass to the same data or functions.

For instance, `v2` verifies the user is authorized for each invoice, whereas `v1` only checks that the user is logged in. If both access the same data store, `v1` may allow unauthorized access.

### 4.2. Forgotten legacy versions

A version marked `deprecated` in docs may remain active on gateways, load balancers, or backends. Without usage metrics and an explicit shutdown workflow, old endpoints can linger for years.

### 4.3. Data leakage from legacy schemas

Older versions may return more fields, including internal attributes, operational metadata, or information no longer approved for sharing. Hiding fields in the frontend does not protect the API response.

### 4.4. Mass assignment and unintended property writes

When an older version's request schema allows direct JSON binding into internal objects, clients can submit extra attributes hidden from the UI. Without server-side writable field allowlists, clients may alter roles, owners, states, or admin attributes.

### 4.5. Inconsistent routing and caching

Gateways, reverse proxies, and backends may interpret versions differently if selection rules are inconsistent. Caches may serve mismatched-version responses if the version dimension is omitted from cache keys when needed.

### 4.6. Long-lived integrations and credentials

Partners may hold tokens or API keys issued specifically for an older version. If those tokens carry broad permissions and are not revoked at end-of-support, the legacy access path remains valid.

### 4.7. Differences in error handling and limits

Older versions may return more detailed errors, lack rate limits, accept larger payloads, or allow unbounded queries. These differences can aid resource enumeration, information disclosure, or resource exhaustion.

## 5. Building an API version inventory

The API inventory should show which versions are active, how versions are selected, and what functions each version provides.

### 5.1. Required information fields

| Field | Purpose |
|---|---|
| API name | API or product name |
| Version identifier | Version, such as `v1` or `v2` |
| Selection mechanism | URL, header, media type, or query |
| Base URL / route | Host and routes belonging to the version |
| Methods / operations | Published HTTP methods and operations |
| Contract / schema | Corresponding OpenAPI or schema document |
| Authentication | Auth mechanism, issuer, and credential type |
| Authorization | Roles, scopes, object-level, and tenant checks |
| Data classification | Types of data read or written |
| Exposure | Public, partner, internal, or admin |
| Consumers | Applications, partners, and client groups using it |
| Owner | Team responsible for the version |
| Lifecycle status | Active, deprecated, sunset, or retired |
| Rate / quota policy | Request limits and usage policies |
| Dependencies | Backends, services, databases, and related integrations |
| Last observed | Most recent observed traffic timestamp |
| Review evidence | Test results and review date |

### 5.2. API version inventory example

Illustrative YAML example:

~~~yaml
api_name: customer-api
version: v2
selection:
  type: url_path
  value: /api/v2
base_url: https://api.example.com
contract: openapi/customer-v2.yaml
exposure: public
authentication:
  type: oauth2
  issuer: approved-identity-provider
authorization:
  - customer:read
  - customer:update
  - object_level_check
data_classification:
  - confidential
owner: customer-platform-team
consumers:
  - web-app
  - mobile-app
lifecycle:
  status: active
  review_date: 2026-11-20
~~~

This example illustrates inventory structure only. Never put tokens, client secrets, private keys, or customer data into the record.

### 5.3. Linking inventory to endpoints and assets

Each API version should link to:

- Public hostnames and domains.
- Gateways, routes, and backend services.
- Lists of endpoints, methods, and schemas.
- Data assets read or written.
- Related tenant boundaries and trust boundaries.
- Machine identities, token scopes, and credentials.
- API owner and data owner.
- Active clients and dependent providers.

These links help trace attack paths and blast radius if a version or backend is compromised.

## 6. Comparing security across versions

When shipping a new version, do not test only the new version and assume old versions have equivalent protection. Compare them systematically.

### 6.1. Comparison matrix

| Category | Review Questions |
|---|---|
| Authentication | Do all versions enforce equivalent authentication? |
| Token validation | Are issuer, audience, expiry, signature, and algorithms verified consistently? |
| Authorization | Are permissions checked per operation and per object? |
| Tenant isolation | Are queries and responses scoped to the right tenant? |
| Input validation | Are types, lengths, value ranges, and schemas validated? |
| Output filtering | Are internal fields or unauthorized data returned? |
| Rate limiting | Are limits enforced by client, user, token, and resource? |
| Error handling | Do error responses leak stack traces or internal details? |
| Logging | Are version, actor, operation, and outcome logged safely? |
| Transport | Are TLS and gateway configs appropriate? |
| CORS | Are origin and credential policies properly restricted? |
| Lifecycle | Does the version have an owner, review date, and sunset plan? |

### 6.2. Shared controls vs. version-specific controls

Some controls belong centrally at the gateway or middleware—such as token validation, overall request limits, and request ID logging. Others must execute in the backend because they depend on resources and business rules, such as invoice permissions or tenant relationships.

Do not place all security solely at the gateway. Backends must still verify context and permissions appropriate to their responsibilities, especially when internal or service-to-service call paths exist.

### 6.3. Preventing old versions from becoming a bypass

Whenever new features or policy updates ship, review all active versions. If `v1` cannot satisfy security requirements, restrict its functions, block risky operations, or schedule retirement with a clear deadline.

## 7. Managing schemas and compatibility

API changes are typically divided into backward-compatible and breaking changes. However, a technically compatible change can still have security impact.

### 7.1. Changes generally considered compatible

- Adding a new endpoint without altering existing endpoints.
- Adding optional non-sensitive response fields that do not break clients.
- Adding enum values if clients handle unknown values safely.
- Adding optional headers or metadata per contract.

Every change still needs review to ensure newly added data is safe to expose, permissions cover the new endpoint, and clients handle new values safely.

### 7.2. Potentially breaking changes

- Removing or renaming endpoints, fields, or enums.
- Changing data types or field semantics.
- Changing required authentication, scopes, or permissions.
- Changing error formats or pagination rules.
- Changing defaults such that clients receive different data or behavior.

Breaking changes usually require a new version or a controlled migration plan. Decisions must weigh client impact against maintaining security controls.

### 7.3. Never let schemas implicitly dictate permissions

Schemas describe what data can be sent or received, not authorization. Backends should use DTOs or writable-field allowlists; never bind requests directly onto internal models if clients could alter privileged attributes.

Responses must also be constructed around permissions and purpose. Never return full objects and rely on clients to hide unnecessary fields.

## 8. API version lifecycle

Every version requires a clearly governed lifecycle:

| Status | Meaning | Responsibilities |
|---|---|---|
| Planned | Under design or preparation | Define owner, contract, threat model, and test plan |
| Preview / Beta | Limited testing permitted | Restrict clients, data, and environments; state support level |
| Active | Officially supported | Maintain security, compatibility, monitoring, and docs |
| Deprecated | End-of-support announced | Freeze new features, assist migration, track remaining clients |
| Sunset scheduled | Shutdown timestamp set | Notify, check usage, and prepare cutoff |
| Retired | No longer served | Block routes, revoke credentials, store retirement evidence |

State names vary across organizations, but meanings, decision-makers, and transition criteria must be defined.

### 8.1. Planning deprecation

When deciding to deprecate a version:

1. Confirm owner and rationale for retirement.
2. Catalog remaining clients, partners, and tokens using it.
3. Assess data, functions, and risk of continuing maintenance.
4. Choose the replacement version and confirm feature parity.
5. Announce deadlines, migration guides, and support channels.
6. Track traffic by version and consumer.
7. Confirm clients have migrated or hold approved exceptions.
8. Disable routes, remove obsolete configs, and revoke associated credentials.
9. Verify hostnames, gateways, and backends no longer serve the old version.
10. Update the inventory and store completion evidence.

### 8.2. Deprecation notification headers

HTTP supports headers to announce deprecation and sunset timestamps under system policy. Use appropriate headers to notify clients, recognizing that headers alone do not turn off a version or ensure all consumers noticed.

Organizations must combine documentation, direct partner outreach, usage dashboards, and log monitoring. Never rely solely on a header for lifecycle governance.

### 8.3. Safe shutdown

When reaching the sunset time:

- Block routes or version selectors at both gateway and backend.
- Return consistent error responses; never silently fall back to another version.
- Revoke or narrow credentials used exclusively for the legacy version.
- Remove obsolete configs, routes, and policies after verifying dependencies.
- Check caches, DNS, documentation, and internal endpoints for lingering references.
- Monitor blocked requests to spot straggler clients.

Never implicitly rewrite `v1` requests to `v2` if the two versions differ in semantics or permissions. Automatic translation can alter client behavior, data, or business outcomes.

## 9. Designing client migration

Good migration plans move clients across versions without creating mixed-usage gaps or bypassing controls.

### 9.1. Build a feature mapping table

For each operation in the legacy version, identify:

- The equivalent operation in the new version.
- Differences in request and response schemas.
- Differences in authentication, scopes, and permissions.
- Differences in pagination, filtering, errors, and retries.
- Data fields removed or tightened.
- Features no longer supported.

### 9.2. Test clients before cutover

Test critical business flows, boundary data, error handling, and expired-token behavior. For partners, provide test environments and obtain confirmation from the integration owner.

### 9.3. Phased rollout

Migrate a pilot group of clients first, observe errors and performance, then expand. Use feature flags or controlled routing where appropriate. Each phase needs stop criteria and rollback plans.

### 9.4. Avoid maintaining inconsistent dual write paths

If `v1` and `v2` both write data, define consistency rules, concurrency handling, idempotency, and update ordering. Never let clients using two versions produce states that one version cannot understand or protect properly.

## 10. Routing, gateways, and caching

API gateways typically select backends by host, path, header, or media type. These rules must be inspected alongside the backend.

Questions to review:

- Which component selects the version?
- If the version is missing, does the system error or apply a default?
- If a client sends conflicting version signals, which takes precedence?
- Do the gateway and backend parse versions identically?
- Can internal routes reach the backend directly, bypassing the gateway?
- Do cache keys include version selectors and response-affecting headers?
- Do CORS, rate limits, and WAF policies apply to every version?
- Do logs record the final version served?

For caching, if responses vary by version header or `Accept` media type, cache configurations must distinguish corresponding variants. Use `Vary` appropriately where needed while checking actual CDN and reverse proxy behavior.

## 11. Version-scoped authentication and credential security

API versions should never justify retaining weak credentials or bypassing authentication. Clarify:

- Which token types does the version accept?
- How are issuer and audience validated?
- Do tokens carry appropriate scopes and lifetimes?
- Which consumer owns each API key, and can it be revoked?
- Do older credentials carry broader permissions than newer ones?
- Does service-to-service communication verify workload identities?
- Do partner credentials remain valid after the version sunsets?

Avoid sharing one privileged token across multiple clients or versions if doing so complicates revocation and scoping. Bind credentials to consumers, environments, and needed permissions.

When upgrading authentication mechanisms, maintain a token migration and revocation plan. If an older version forces an unacceptable mechanism, restrict or retire that version via controlled workflows.

## 12. Security testing across API versions

Testing must cover all active versions, including deprecated versions still serving traffic.

### 12.1. Test matrix

| Category | Test Scenario | Expected Outcome |
|---|---|---|
| Version selection | Missing or invalid version | Explicit rejection or documented default |
| Conflicting selectors | URL and header specify different versions | Defined and consistent behavior |
| Authentication | Token with wrong issuer, audience, signature, or expired | Rejected |
| Authorization | User invokes unauthorized operation or object | Rejected |
| Tenant isolation | Client accesses another tenant's data | No data disclosed |
| Schema validation | Extra, missing, or wrong-typed fields | Handled per contract; no privileged attribute binding |
| Output filtering | Response includes internal fields | Returns only permitted fields |
| Rate limiting | Requests exceed quota | Consistently throttled |
| Cache separation | Same URL across different versions | No cross-version response leakage |
| CORS | Disallowed origin | No cross-policy grants |
| Deprecated version | Client continues calling legacy version | Alerted or blocked per published schedule |
| Retired version | Calling shut-down version | No longer served |

### 12.2. Cross-version testing

Using the same test identity and test resource, compare behavior between `v1` and `v2`:

1. Call the equivalent operation with a valid token.
2. Attempt to access an object belonging to another user or tenant.
3. Compare returned data fields.
4. Submit privileged attributes in the request body.
5. Check request and pagination limits.
6. Inspect errors, logs, and caching.
7. Verify routing and middleware execute as designed.

Differences across versions require documented justification. If the older version is weaker, assign remediation, an owner, and a deadline.

### 12.3. Post-retirement testing

Once retired, test approved paths to confirm gateways, backends, and internal routes all reject requests. Monitor logs for clients still hitting the old version without generating disruptive out-of-scope traffic.

## 13. Monitoring and lifecycle metrics

To govern versions effectively, log the served version in logs and telemetry. Useful fields include API name, version, operation ID, consumer ID, actor, authentication outcome, authorization outcome, response code, and latency. Avoid logging tokens or sensitive payloads.

Metrics to track:

- Count of active, deprecated, sunset-scheduled, and retired versions.
- Count of clients or partners calling each version.
- Traffic by endpoint, method, and consumer.
- Error rates and rejected requests per version.
- Versions overdue for periodic security review.
- Count of security findings differing between versions.
- Count of credentials or tokens still active after version retirement.
- Percentage of consumers migrated to replacement versions.

Do not measure total request counts alone. A low-traffic client may still call administrative operations or process sensitive data. Analyze by consumer, privileges, and target assets.

## 14. Practical example: migrating a Customer API from v1 to v2

Suppose a Customer API has two versions:

- `v1` uses `/api/v1/customers/{id}`, authenticates with legacy tokens, and returns an object with numerous fields.
- `v2` uses `/api/v2/customers/{id}`, requires explicit OAuth scopes, enforces per-customer authorization, and returns a restricted response schema.

Review and migration process:

1. Inventory `v1` and `v2`, including endpoints, methods, schemas, owners, and consumers.
2. Compare tokens, scopes, object authorization, and tenant isolation.
3. Inspect `v1` response fields to spot data no longer approved for sharing.
4. Identify which consumers still call `v1` via logs and API gateway metrics.
5. Publish endpoint, schema, and error mapping guides to `v2`.
6. Pilot migration with a subset of consumers in staging.
7. Monitor errors, permissions, and returned data post-cutover.
8. Announce deprecation and sunset dates, notifying each consumer's owner.
9. Track remaining `v1` traffic and address straggler exceptions.
10. Shut down `v1`, revoke associated credentials, and verify all routing paths are closed.
11. Update the inventory, version status, and completion evidence.

If a key partner still relies on `v1`, assess the risk and agree on a migration deadline. Never allow indefinite exceptions or permanent security control waivers.

## 15. Common mistakes

- **Testing only the newest version:** misses legacy endpoints still exposed publicly.
- **Treating `deprecated` as disabled:** routes and credentials can remain active.
- **Lacking a per-consumer inventory:** leaves teams blind to who still uses legacy versions.
- **Inconsistent version selectors:** gateways and backends can serve conflicting contracts.
- **Version-blind caching:** returns mismatched schemas or wrong data.
- **Keeping old credentials too long:** legacy tokens or API keys retain access.
- **Schemas implicitly granting permissions:** clients write privileged attributes via mass assignment.
- **Not comparing authorization:** `v1` and `v2` may enforce different permission models.
- **Lacking a sunset plan:** legacy versions linger because nobody owns turning them off.
- **Silently rewriting requests:** auto-translating `v1` to `v2` can alter behavior or business outcomes.
- **Measuring only aggregate traffic:** overlooks low-volume consumers with high privileges or sensitive data.

## 16. API version management checklist

Before releasing or continuing support for a version, verify:

- [ ] A documented versioning convention and version-selection rule exist.
- [ ] The API version has its own owner, contract, and inventory record.
- [ ] Endpoints, methods, schemas, and data are linked to corresponding assets.
- [ ] Authentication and token validation are applied consistently.
- [ ] Authorization, object-level, and tenant checks are tested across all versions.
- [ ] Request schemas prevent unintended mass assignment.
- [ ] Responses contain only data permitted by privilege and purpose.
- [ ] Rate limits, CORS, WAF, and logging follow explicit policies.
- [ ] Gateway, backend, and caches agree on version selection.
- [ ] Consumers and credentials are bound to owners and scoped permissions.
- [ ] Deprecated versions have notices, deadlines, and migration plans.
- [ ] Retired versions have all routes closed and related credentials revoked.
- [ ] Regression testing and cross-version testing are in place.
- [ ] Inventory and evidence are updated with every release.

## 17. Self-check

1. Why does an old API version remain part of the attack surface even after being marked deprecated?
2. How do URL, header, and media-type versioning differ in ways that affect gateways and caches?
3. Why must authentication and authorization be compared across versions?
4. What risks arise when request schemas bind directly onto internal models?
5. What data must be collected before deciding to sunset a version?
6. After retirement, which access paths and credentials must be verified?

Managing API versions means managing multiple contracts and exposure points coexisting over time. When each version has an inventory record, owner, consistent security controls, consumer metrics, and a clear deprecation plan, organizations can preserve compatibility while shrinking legacy access paths and controlling changes in the API attack surface.
