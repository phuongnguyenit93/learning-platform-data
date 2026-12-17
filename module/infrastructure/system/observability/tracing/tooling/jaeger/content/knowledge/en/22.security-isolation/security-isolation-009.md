# Distinguishing Tenant Selection from Tenant Access Authorization

In a Jaeger v2 platform serving multiple teams or customers, a request typically carries tenant information so the system knows which scope to query or write data against. However, a client-supplied tenant value only selects the processing context. It does not prove the client is authorized to access that tenant.

Tenant selection identifies the data scope on which the request wants to operate. Tenant authorization checks whether an authenticated identity is permitted to perform a specific action within that scope. Both steps must be performed independently and in the proper order. If a system simply reads a header such as `X-Tenant-ID` and uses that value to filter data, users can swap the tenant ID and read another tenant's traces.

In Jaeger v2, OTLP ingests traces and the Query API serves queries over stored data. Multi-tenancy implementation may reside at a gateway, authentication proxy, query layer, storage adapter, or the platform surrounding Jaeger. Do not assume every Jaeger v2 distribution ships with the same built-in tenant isolation mechanism. Identify where tenant context and authorization are enforced in the actual deployment.

## 1. Tenant Selection and Tenant Authorization Are Different

The two concepts serve distinct purposes:

| Concept | Question | Typical Input | Result |
|---|---|---|---|
| Tenant selection | Which tenant does the request want to operate in? | Path, host, request header, or UI selection | Proposed tenant context for the request |
| Authentication | Who is sending the request? | Session, JWT, mTLS certificate, or service identity | Authenticated principal |
| Tenant authorization | Is the principal allowed into the selected tenant? | Principal, membership, role, action, and resource | Allow or deny |
| Data isolation | How does the backend ensure only authorized tenant data is read/written? | Verified tenant context and policy | Queries/writes data within the proper scope |

For example, a user logs in successfully and sends a request with header `X-Tenant-ID: team-a`. Authentication identifies the user as principal `user-42`. Tenant selection proposes `team-a`. Authorization must check whether `user-42` has membership or appropriate permissions for `team-a` and the `search-traces` action.

If `user-42` belongs only to `team-b`, the request must be rejected even though `team-a` is a valid tenant value in the header. The fact that a tenant exists in the system also does not imply every principal is permitted to access that tenant.

## 2. Proper Processing Flow for Tenant-Scoped Requests

A secure flow must authenticate the principal first, then resolve the tenant context and check permissions before touching storage:

~~~text
Client
  |
  | Request + tenant selector
  v
Authentication gateway
  |
  | Verify session/JWT/mTLS
  v
Authenticated principal
  |
  | Resolve requested tenant
  v
Tenant authorization policy
  |
  +---- Deny ---> 403 / audit event
  |
  v
Trusted tenant context
  |
  v
Jaeger Query / ingest gateway
  |
  v
Tenant-aware storage boundary
  |
  v
Trace data for authorized tenant
~~~

Recommended steps:

1. Authenticate credentials and establish a trusted principal.
2. Read the tenant selector from the designed source, such as path or header.
3. Normalize the tenant ID and verify the tenant exists and is active.
4. Check whether the principal has permission to perform the action within that tenant.
5. Construct a verified internal tenant context.
6. Pass the context to the query/storage boundary over a trusted internal channel.
7. Apply tenant filters or backend authorization across all read/write operations.
8. Record appropriate audit events without exposing sensitive trace payloads.

Never allow step 5 to happen simply because the client sent a tenant ID. Tenant context becomes a trusted context only after authorization succeeds.

## 3. Common Ways to Select a Tenant

A system can select a tenant from several sources. Each approach has pros and cons:

| Selector Source | Example | Notes |
|---|---|---|
| HTTP header | `X-Tenant-ID: team-a` | Easy to integrate, but clients can modify it themselves |
| URL path | `/tenants/team-a/traces` | Visible in logs and URLs; still requires authorization |
| Host/subdomain | `team-a.observe.example.com` | Requires controlling domain mapping and proxy |
| Token claim | `tenant_id` in JWT | Claim is signed, yet still requires verifying semantics and membership |
| Session selection | Tenant chosen by user in UI | Server must verify selection against current membership |
| Service configuration | Fixed tenant for a workload | Suits dedicated workloads, yet requires protecting configs and credentials |

No selector automatically replaces authorization. Headers can be spoofed. Paths can be edited. Hosts can be manipulated if proxies do not verify routing. Token claims may represent only a default tenant or a list of memberships, without necessarily permitting every action. Sessions can become stale after permissions are revoked.

Some systems use a tenant claim in a token as the default tenant. If a user can switch among multiple tenants, the server must still verify that the chosen tenant belongs to the set of tenants the principal is authorized to access at request time.

## 4. Why Must `X-Tenant-ID` Never Be Trusted Directly?

An HTTP header is caller-controlled data unless stripped and recreated by a trusted component after authentication. If a gateway accepts `X-Tenant-ID` from the Internet and passes it unchanged into Jaeger Query, clients can probe arbitrary tenant IDs.

A common design flaw:

~~~text
tenant = request.header["X-Tenant-ID"]
query = storage.search(tenant_id = tenant, filters = request.filters)
return query
~~~

This logic merely selects the tenant based on input. It fails to verify whether the principal is authorized for that tenant. An attacker can replace `team-a` with `team-b` and attempt to read `team-b`'s data.

The proper flow must bind the tenant to the authenticated principal:

~~~text
principal = authenticate(request.credentials)
requested_tenant = normalize(request.header["X-Tenant-ID"])

if not authorization.allows(principal, requested_tenant, "search-traces"):
    deny()

trusted_context = create_trusted_tenant_context(
    principal,
    requested_tenant
)

return query_service.search(trusted_context, request.filters)
~~~

This is illustrative pseudo-code, not a specific Jaeger API. The critical point is that authorization executes before the tenant context is trusted and before any storage query runs.

If the gateway can receive tenant headers from clients, strip those headers at the edge and attach a new internal header only after verification. A dedicated internal header name can be used, though the header name itself is not a security boundary; the boundary is that the proxy prevents clients from spoofing values and downstream trusts only the authenticated proxy.

## 5. Authentication Is Not Synonymous with Tenant Authorization

A valid JWT proves only that the token was issued by a trusted issuer and has not expired under validation checks. It does not prove the token bearer is allowed to read every tenant.

When validating JWT/OIDC, verify at least:

- Signature against valid issuer and keys.
- Issuer and audience matching the API.
- Expiration (`exp`) and related time constraints.
- Subject or principal identity.
- Token type and scope matching the API.
- Tenant claim if present, along with the semantics guaranteed by the issuer.

After authentication, authorization must verify the relationship between principal and tenant. For instance, an `operator` role might access only assigned tenants; a `viewer` role might search traces without modifying configuration; a service identity might ingest traces into only one fixed tenant.

Do not rely solely on role or tenant claims inside a token if rapid permission revocation is required. Tokens can remain valid after membership is revoked. Depending on requirements, use an authorization service, short-TTL membership caches, or an appropriate revocation mechanism.

## 6. Building Authorization Decisions by Principal, Tenant, and Action

Access decisions should consider at least four factors:

- Principal: authenticated user or workload.
- Tenant: selected data scope.
- Action: operation to perform.
- Resource: specific data type or resource.

Examples:

| Principal | Tenant | Action | Illustrative Outcome |
|---|---|---|---|
| `user-42`, role `viewer` | `team-a` | `search-traces` | Allow if membership is still active |
| `user-42`, role `viewer` | `team-a` | `delete-trace` | Deny |
| `user-42` | `team-b` | `search-traces` | Deny if lacking membership |
| `collector-prod-a` | `team-a` | `ingest-traces` | Allow if workload is assigned `tenant-a` |
| `collector-prod-a` | `team-b` | `ingest-traces` | Deny |
| `platform-admin` | `team-b` | `search-traces` | Per approved administrative policy |

RBAC can assign roles such as `viewer`, `investigator`, or `admin` within a tenant. ABAC can add conditions for environment, service, incident scope, or time. Regardless of the model used, decisions must verify the specific tenant and action.

Read and write permissions should be separated. Someone permitted to search traces is not necessarily permitted to ingest, archive, or delete traces. A Collector permitted to write traces into a tenant should not automatically gain permission to query that tenant's data.

## 7. Constructing a Trusted Tenant Context

Once authorization succeeds, the system needs a consistent representation of tenant context to pass across layers. The context can contain:

- Normalized tenant ID.
- Principal ID or workload identity.
- Permitted action.
- Request ID/correlation ID.
- Policy version or verification timestamp if needed for auditing.
- Additional scope such as environment or project.

Avoid placing raw credentials, access tokens, or sensitive data into the context if downstream does not need them. Tenant context should have a clear structure and be created exclusively by trusted components.

If context is passed via internal headers, ensure:

1. Edge proxies strip headers of the same name sent by clients.
2. Gateway authenticates the principal and authorizes the tenant.
3. Gateway constructs the verified internal value.
4. Network policies allow only the gateway to call the internal query service.
5. Query service trusts headers only from the gateway or verifies a signature on the context.
6. No direct access path bypasses the gateway.

Another option is passing context in internal gRPC metadata or in-process context objects. Regardless of mechanism, downstream must know the issuing source and how to verify it.

## 8. Tenant Selection in the OTLP Ingest Flow

Tenant isolation does not apply only to queries. Trace ingest must also be assigned to the right tenant, or data can be written into the wrong scope from the outset.

A Collector can be statically configured for one tenant, or receive tenant context from an authenticated gateway. For dedicated workloads, the tenant ID can be injected from deployment config rather than letting applications send headers themselves.

Never trust a span attribute like `tenant.id` or an application-set baggage value as an authorization basis. Those fields are useful for classification and observability, yet they are caller-controlled. If the tenant ID inside a trace payload disagrees with the verified tenant context, the gateway or processor must reject, overwrite, or handle it per defined policy.

Recommended ingest flow:

~~~text
Workload identity / mTLS
          |
          v
OTLP gateway
          |
    authenticate workload
          |
    resolve assigned tenant
          |
    authorize ingest-traces
          |
    stamp trusted tenant context
          |
          v
Jaeger v2 OTLP receiver
          |
       processors
          |
       storage writer
~~~

If Jaeger v2 lacks a tenant-aware receiver or storage exporter in the current distribution, place a gateway/adapter responsible for stamping and protecting tenant context. Do not assume the OTLP protocol carries tenant security semantics natively; OTLP defines telemetry data, whereas authentication and authorization depend on transport/deployment.

## 9. Tenant Authorization in the Query API

Every query operation must be checked against the verified tenant context. This includes:

- Searching traces by service, operation, time range, and attributes.
- Getting a trace by trace ID.
- Listing services and operations.
- Reading dependency information.
- Reading archived traces if archive is enabled.
- Additional query APIs per deployment.

Do not enforce tenant filters only on search. A common bug is filtering search by tenant while get-by-trace-ID queries storage solely by trace ID. If a trace ID leaks or is guessed, callers can access out-of-tenant traces.

Similarly, service lists or operation lists can leak other tenants' service names if endpoints lack tenant scope. Every RPC must verify action, tenant context, and resource scope before touching the backend.

A helpful rule: no query path is allowed to skip tenant authorization simply because a request lacks a tenant selector. If the API requires a tenant and the selector is missing, deny or apply a verified default tenant derived from the principal per explicit policy.

## 10. Storage Enforcement: Filtering Is Not the Only Authorization

The query layer can inject a tenant filter into every query, yet this should be viewed as one enforcement layer rather than the sole guarantee. If the query service has a bug and omits a filter on one endpoint, the storage backend could still return another tenant's data.

Common storage models:

| Model | Partitioning | What to Protect |
|---|---|---|
| Shared index, tenant field | Each document carries a tenant ID | Every query must filter the right tenant; control updates/deletes |
| Per-tenant index/alias | Each tenant has its own index or alias | Authorize tenant-to-index mapping and block access to other aliases |
| Dedicated backend database/schema | Resources separated per tenant | Credentials/roles must be restricted to the right database/schema |
| Dedicated cluster per tenant | Separate infrastructure | Network, credentials, and lifecycle per cluster |

Shared indices save resources yet depend heavily on strict filter enforcement. Separate indices provide clearer partitioning yet increase index counts, mappings, and operational overhead. Separate backends/schemas increase isolation yet require independent provisioning, backups, and migrations.

When using a shared index, the tenant field must be written from trusted context, never directly from untrusted attributes. Maintain tests verifying every query path adds the tenant filter and backend roles prevent the query service from accessing out-of-scope data where configurable.

## 11. Preventing IDOR and Cross-Tenant Access via Trace ID

Insecure Direct Object Reference (IDOR) occurs when an API lets a caller access an object by ID without verifying permissions on that object. A trace ID is an identifier, not a credential. Knowing a trace ID does not prove a user is allowed to view that trace.

Failure example:

- Search endpoint filters by tenant.
- A user obtains a trace ID from logs or a shared URL.
- The get-by-ID endpoint simply calls `storage.get(traceID)`.
- Storage returns the trace without checking tenant.
- The user views another tenant's data.

To prevent this flaw:

1. Verify the principal and tenant authorization for the request.
2. Obtain the tenant scope from the trusted context.
3. Fetch the trace by both trace ID and tenant scope.
4. Verify the result belongs to the right tenant before serializing the response.
5. Return the same appropriate error style for non-existent traces and out-of-scope traces if avoiding existence disclosure.
6. Audit denied accesses per policy.

Never rely on hard-to-guess trace IDs as protection. Trace IDs can appear in logs, URLs, tickets, or exemplars.

## 12. Caches, Pagination, and Streaming Must Also Be Tenant-Scoped

An authorized query can still leak data if cache keys omit the tenant. For example, a cache storing results by query string while dropping tenant ID may serve `tenant-a`'s cached response to `tenant-b`.

Cache keys must include the verified tenant context, principal scope if policy depends on user, and all filters affecting output. When membership or roles are revoked, account for invalidation or TTL so stale permissions do not linger.

Pagination tokens can also carry query state. Tokens must be bound to tenant, filters, and caller, or signed to prevent tampering. Never accept client-modified page tokens to switch to another tenant.

For streaming gRPC or large exports, authorization must be checked when opening the stream and potentially re-checked periodically if permissions can be revoked mid-stream. Limit response sizes and stream durations to reduce abuse risk.

## 13. Tenant Context Is Not Trace Context

OpenTelemetry trace context and tenant security context serve different purposes:

| Context | Purpose | Can It Grant Tenant Permissions? |
|---|---|---|
| Trace ID / Span ID | Correlate spans within a trace | No |
| W3C `traceparent` | Propagate trace identity and flags | No |
| `tracestate` | Propagate vendor-specific trace state | No |
| Baggage | Propagate key/value context across services | Should not be used directly as permission proof |
| Trusted tenant context | Identify tenant after authorization | Yes, within verified policy scope |

Baggage and span attributes can originate from applications or untrusted upstream callers. If a system copies a tenant ID from baggage to a storage partition without verification, callers can assign traces to arbitrary tenants.

You can record the verified tenant ID as a resource attribute to aid search and analytics, yet that value must be stamped or checked by a trusted gateway/collector. Even when stored as an attribute, authorization must still be enforced independently for queries and storage.

## 14. Tenant Lifecycle and Membership Changes

Tenants can be created, suspended, transferred in ownership, or deleted. User/workload memberships also change over time. Authorization must account for lifecycle rather than checking only whether a tenant ID exists.

Cases to handle:

- Suspended tenant: deny ingest/query per policy, even if old tokens remain unexpired.
- User removed from tenant: access must be revoked within a defined SLA.
- Workload changes tenant: update deployment identity and credentials; do not merely change headers.
- Deleted tenant: handle retention, backups, archives, and related data per procedure.
- Transferred tenant: update memberships and audit permission history.
- Token carrying multiple tenant claims: allow only the selected and still-authorized tenant.

Do not cache memberships indefinitely. Set appropriate TTLs, support invalidation, or check policies online for sensitive operations. For high-throughput ingest workloads, tenant-pinned credentials with rotation can reduce lookup overhead, provided clear revocation procedures exist.

## 15. Auditing and Logging for Tenant Access

Audit logs should answer who accessed which tenant, performed which action, and what decision occurred. Useful fields include:

- Principal or workload identity.
- Normalized tenant ID.
- Action such as `search-traces`, `get-trace`, or `ingest-traces`.
- Allow/deny outcome and policy reason code.
- Request/correlation ID.
- Timestamp and source service.
- Policy version or authorization decision ID if available.

Never log access tokens, private keys, or full trace payloads in audit logs. For requests denied due to a non-existent tenant or unauthorized caller, consider responses that do not disclose tenant existence, while keeping internal audits detailed enough for investigation.

Monitor anomalous patterns such as one principal repeatedly probing multiple tenant IDs, querying trace IDs outside the current tenant, or frequently switching selectors. These can indicate enumeration or cross-tenant access attempts.

## 16. Testing Tenant Isolation

Tests must verify both tenant selection and authorization. A minimal test suite can include:

| Scenario | Expected Result |
|---|---|
| User in `tenant-a` selects `tenant-a` | Allowed per role/action |
| User in `tenant-a` selects `tenant-b` | Deny |
| Missing tenant selector when required by API | Deny or use verified default tenant |
| Non-existent tenant ID sent | Deny with response that leaks no sensitive info |
| Modify `X-Tenant-ID` after login | Cannot switch outside authorized membership |
| JWT has `tenant-a` claim while selector requests `tenant-b` | Deny unless token/policy grants `tenant-b` |
| Get trace ID belonging to another tenant | Returns no data |
| Service list or dependency query | Returns only data in authorized tenant |
| Pagination token modified to another tenant | Reject token |
| Cached response for `tenant-a` requested from `tenant-b` | Does not serve `tenant-a` response |
| Workload `collector-a` sends trace tagged `tenant-b` | Rejected or overwritten per policy |
| Membership revoked | Subsequent request denied within revocation SLA |

Create two test tenants with distinct trace IDs and service names. Run search, get-by-ID, service list, dependency, and archive queries if applicable. Then attempt changing selectors, altering tokens, calling the query service directly around the gateway, and probing backend filters. Test both allow and deny flows.

## 17. Common Mistakes

| Symptom | Probable Cause | Remediation |
|---|---|---|
| Changing tenant header exposes other data | Header selector trusted directly | Authenticate principal and authorize membership before creating context |
| Search is filtered yet get-by-ID leaks traces | Get endpoint omits tenant scope | Enforce tenant across every RPC, including lookup by ID |
| Query service list leaks service names | Metadata endpoint lacks tenant authorization | Protect service/operation/dependency APIs like trace APIs |
| Tenant A receives Tenant B's cached response | Cache key omits tenant context | Include trusted tenant and authorization scope in cache keys |
| Collector writes traces to wrong tenant | Tenant taken from untrusted span attribute/baggage | Stamp tenant from workload identity or verified gateway |
| User still accesses data after removal | Token or membership cache still valid | Apply appropriate TTL/invalidation/revocation |
| Query returns cross-tenant data during pagination | Page token unbound to tenant/filters | Sign tokens and bind to tenant/query context |
| Internal headers can be spoofed | Gateway fails to strip client headers or backend exposed directly | Strip headers at edge, private network, and verify source |
| Query has tenant filter yet storage role is too broad | Relying solely on application-layer filter | Add storage isolation/roles and test every query path |
| Tenant exists yet caller lacks access | Confusing existence with authorization | Check principal, membership, action, and resource |

## 18. Best Practices

- Treat tenant selectors as routing inputs, not credentials.
- Authenticate the principal before resolving tenant context.
- Verify membership and specific action for every request.
- Construct trusted tenant context only after authorization succeeds.
- Default deny on missing selectors, conflicting claims, or undetermined policies.
- Strip client-sent tenant headers and accept context only from trusted gateways.
- Apply tenant scope to every query API, including get-by-ID, service list, dependency, and archive.
- Assign tenants for trace ingest from workload identity or gateway; never trust arbitrary baggage/attributes.
- Protect storage with appropriate tenant fields/indices/roles and test filters across every access path.
- Include tenant and authorization scope in cache keys, page tokens, and streaming contexts.
- Manage membership revocation, token TTLs, and tenant lifecycles.
- Audit allow/deny decisions without logging credentials or sensitive trace payloads.
- Test IDOR and cross-tenant access using two separate tenants.
- Verify which layer actually enforces tenant isolation in your Jaeger v2 distribution, gateway, and storage adapter; never assume a standard header is authorized automatically by Jaeger.

## 19. Summary

Tenant selection determines which tenant scope a request intends to work within; tenant authorization verifies whether the authenticated principal has permission to perform that action within that tenant. Headers, URL paths, hostnames, token claims, or UI selections can all supply a tenant selector, yet none proves access rights on its own.

In Jaeger v2, tenant context must be verified before ingest or queries reach storage. Every read API—including get-by-trace-ID, service lists, dependencies, and archives—must enforce the same tenant scope. Caches, pagination, streaming, and backends must be protected to prevent cross-tenant leaks. Treat trace IDs, baggage, and span attributes as observability data, not credentials; rely only on tenant context produced by trusted components after authorization. This approach prevents trivially changing a tenant selector to access another tenant's data.
