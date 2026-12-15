# GraphQL endpoint

## Lesson Objectives

After this lesson, you will be able to describe GraphQL endpoints within the API attack surface, identify schemas, operations, resolvers, and related data flows, and evaluate risks involving authentication, authorization, query complexity, batching, introspection, subscriptions, and federation integrations. You will also know how to inventory endpoints, test within approved scope, prioritize controls at the right layers, and track schema changes across the application lifecycle.

## 1. What is a GraphQL endpoint?

**GraphQL** is a query language and API runtime that allows clients to request specific data fields from a defined schema. Instead of having many separate URLs for individual resources as in a typical REST API, a GraphQL application usually exposes one or a few endpoints that handle multiple operations.

A common endpoint looks like `/graphql`, though the path name varies by application. Clients send operations such as queries, mutations, or subscriptions. The server parses the operation against the schema, identifies the corresponding resolvers, executes the required steps, and returns data in the structure requested by the client.

Example of a query reading user information and several orders:

```graphql
query CustomerOverview {
  me {
    id
    displayName
    orders(first: 5) {
      id
      status
      total
    }
  }
}
```

The client requests only the fields needed for display. However, the presence of a field in the schema does not mean every caller is permitted to read it. The server must authenticate the identity and verify permissions on sensitive objects, data fields, and operations.

GraphQL is typically transported over HTTP POST; some implementations support GET for queries or use WebSocket/SSE for subscriptions. An application may have multiple endpoints for public APIs, internal APIs, federation gateways, or different environments. Therefore, inventorying must inspect protocols, schemas, operations, and resolvers—not merely count URLs.

## 2. Components forming the GraphQL attack surface

To understand the attack surface, distinguish the following components:

| Component | Role | Security Questions |
|---|---|---|
| Endpoint | Entry point receiving GraphQL requests | Who can connect, over which protocol, and in which environment? |
| Schema | Defines types, fields, arguments, inputs, and operations | Do any fields or relationships expose sensitive data or functions? |
| Query | Reads data according to the schema | Which objects and fields can the caller read? |
| Mutation | Modifies state or data | Are permissions, validity, and duplicate-action prevention enforced? |
| Subscription | Receives real-time updates | Who can subscribe, which events are received, and when are permissions re-checked? |
| Resolver | Function handling a field or operation | Does it enforce authentication, authorization, input validation, and resource limits? |
| Context | Information used during execution, typically identity and services | Is the context built from a trusted source and passed securely? |
| Data source | Databases, services, or APIs called by resolvers | Are service permissions overly broad or missing per-object checks? |
| Gateway/federation | Component routing and unifying multiple schemas/services | Are permissions, limits, and logs enforced consistently across subgraphs? |

A single endpoint can expose hundreds of fields and many relationships between objects. One query can invoke numerous resolvers, access multiple services, and return data from different trust domains. Therefore, simply checking reachability of `/graphql` is insufficient to understand the endpoint's impact.

## 3. Queries, mutations, subscriptions, and schemas

### 3.1. Query

Queries are used to read data. They can return nested objects and allow clients to select fields. For example, querying an order can request order details, customer details, line items, and shipping status.

Risks emerge when callers can access unauthorized objects or fields, nested queries cause heavy load, or resolvers call dependent services excessively. The server must verify per-object permissions and limit execution cost.

### 3.2. Mutation

Mutations modify state, such as creating an order, updating an address, or canceling a transaction. Mutations require authentication, authorization, business rule validation, and consistency handling. For operations that can be retried, design idempotency or duplicate-processing protection appropriately.

Do not rely on the client displaying a mutation only to a certain role group. Users can craft requests directly; resolvers or the business layer must verify permissions and preconditions before applying changes.

### 3.3. Subscription

Subscriptions allow clients to receive events when data changes, typically over WebSocket or another streaming mechanism. Because this is a long-lived stream, verify identity when establishing the connection, check permissions for each subscription, and ensure events are delivered only to authorized recipients.

If user permissions or tenant state change while a connection remains open, the system must have a way to update or terminate the subscription. Limit connection counts, subscription counts, event rates, and lifetimes to prevent excessive resource consumption.

### 3.4. Schema and type system

The schema describes the types, fields, arguments, inputs, enums, interfaces, unions, and operations supported by the API. It serves as the functional and data map of GraphQL. Publishing a schema can be useful for developers, but it also helps outsiders understand which fields, relationships, and operations exist.

The schema is not an authorization mechanism. Hiding a field from documentation or disabling introspection does not replace permission checks inside resolvers. If a sensitive field remains callable via the active schema, the server must reject callers lacking sufficient permissions.

## 4. GraphQL endpoints in the attack surface inventory

Each GraphQL endpoint should be recorded as an API asset, along with its schema and key operations. An inventory record may include:

| Field | Purpose |
|---|---|
| API ID | Stable identifier of the endpoint or GraphQL service |
| URL and hostname | Serving address and domain |
| Environment | Development, staging, production, or internal |
| Exposure | Internet, partner, internal, private, or restricted |
| Protocol | HTTP, HTTPS, WebSocket, or other transport |
| Authentication | Session, OAuth/OIDC token, service identity, mTLS, or intentional public access |
| Schema/version | Schema version, commit, or corresponding artifact |
| Root operations | Supported queries, mutations, and subscriptions |
| Sensitive types/fields | Objects and fields handling sensitive data or actions |
| Resolvers/data sources | Services, databases, and systems invoked |
| Authorization model | Permissions by role, scope, object, field, and tenant |
| Query controls | Depth, cost, timeout, rate limit, batch, and concurrency limits |
| Owner | Team responsible for the API and data |
| Evidence/last verified | Discovery source, evidence, and verification timestamp |

Illustrative record example:

```yaml
api_id: GQL-COMMERCE-PROD-01
endpoint: https://api.example.com/graphql
environment: production
exposure: internet
protocol:
  - https
authentication: oidc_access_token
schema_version: commerce-api-2026.11
root_operations:
  query: enabled
  mutation: enabled
  subscription: disabled
sensitive_types:
  - Customer
  - Order
  - PaymentMethod
authorization:
  - object_level
  - field_level
  - tenant_isolation
query_controls:
  max_depth: configured
  query_cost: enabled
  rate_limit: enabled
owner: commerce-api-team
last_verified: 2026-11-15
```

These values are purely illustrative of how to record metadata. Do not store tokens, cookies, or customer data in the inventory. For large schemas, store a reference to a controlled schema artifact and record a hash to compare changes.

## 5. Controlled discovery of GraphQL endpoints and schemas

### 5.1. Discovery sources

GraphQL endpoints can be discovered from:

- HTML, JavaScript bundles, and web application runtime configurations.
- The network panel while exercising application features.
- Mobile application configurations and authorized integration documentation.
- API gateways, ingress, reverse proxies, and service catalogs.
- OpenAPI or internal documentation referencing GraphQL.
- Repositories, schema definitions, code-first schemas, or generated clients.
- Gateway or application logs and telemetry.
- Federation gateway configurations and subgraph catalogs.

One hostname may serve multiple endpoints for different environments or clients. Verify active routes and owners before performing runtime checks. Do not extend testing to vendor or third-party endpoints simply because a client references them.

### 5.2. Introspection

GraphQL introspection allows clients to query schema metadata such as types, fields, and operations. Developer tools use introspection to generate documentation and power explorers.

Introspection is not automatically a vulnerability. For public APIs, schemas may be published intentionally to support integrations. For internal APIs or schemas containing sensitive functions, organizations may restrict introspection by environment, identity, or permitted tooling.

Avoid treating disabled introspection as a primary defense. Schemas can still be obtained from repositories, generated clients, docs, bundles, or observed traffic. More importantly, unauthorized callers must still be rejected even if they know the exact field and mutation names.

### 5.3. Schema registries and documentation

A schema registry or internal schema repository helps track versions, changes, and client compatibility. During reviews, determine whether the deployed schema matches the approved schema, which fields were newly added, which are deprecated, and which operations are permitted.

If the schema is code-generated, reconcile code, build configurations, and deployment artifacts. If a gateway composes multiple subgraphs, inventory both the supergraph schema and each individual service schema so permissions or data in downstream domains are not missed.

## 6. Authentication and authorization in resolvers

GraphQL usually has a single endpoint but many resolvers. Authentication in HTTP middleware can identify the caller, but it does not automatically decide whether the caller can read or modify every object and field.

### 6.1. Authentication

Authentication identifies who is calling the API. Depending on the client type, this may use sessions, OAuth/OIDC access tokens, service identities, or mTLS. Verify signatures, issuer, audience, expiration, and required token attributes. Never trust a `userId` or `role` sent by the client in an argument.

The execution context typically carries the authenticated identity and required services. Context must be constructed by trusted middleware or mechanisms and never overwritten by arbitrary data from the query. If a request supports multiple operations or batching, ensure context and identity are applied consistently to each operation.

### 6.2. Object-level authorization

Object-level authorization checks whether the caller has permission to access the specific requested record or resource. For instance, users may only read orders belonging to their account or tenant. Knowing an order ID does not imply permission to read that order.

Resolvers should obtain the tenant scope and identity from the authenticated context and apply authorization conditions in the business layer or data query. Avoid loading an object by ID and returning it before verifying ownership or tenant.

### 6.3. Field-level authorization

An object can contain fields of differing sensitivity. For example, `Customer` might contain a display name, address, contact details, and internal data. A caller might be permitted to view the object but not read all fields.

Identify sensitive fields and apply appropriate policies. Check nested fields accessed through relationships, aliases, and fragments. Never assume permission to read a parent object automatically grants permission to read all child objects.

### 6.4. Mutation authorization

Mutations must check permissions on both the action and the target object before performing changes. Beyond roles, business conditions such as current state, ownership, tenant, limits, or approvals may apply. Check alternative call paths to ensure the same action cannot be performed via another mutation with weaker policies.

### 6.5. Subscription authorization

When creating a subscription, verify the caller is allowed to receive the corresponding event types and object scopes. When emitting events, check recipients and tenants; avoid broadcasting events containing sensitive data to all connected clients. Handle permission changes, logouts, token expiration, and connection closures.

## 7. Risks from query depth and complexity

GraphQL allows querying nested objects. If a schema has recursive relationships or multiple collections, a single query can generate massive amounts of work from just one HTTP request.

For example, a query can traverse from user to orders, from each order to items, and from each item to product and reviews. If each level returns many records, the number of resolvers and data operations can grow rapidly.

### 7.1. Depth limit

Depth limits restrict the nesting depth of a query. They help block overly deep queries, though they are insufficient to bound all costs. A shallow query can still request huge numbers of objects on a field backed by a large collection.

### 7.2. Query cost or complexity analysis

Cost analysis assigns weights to fields or operations based on record counts, nested relationships, database operations, or service calls. The server calculates total cost before execution and rejects queries exceeding thresholds.

For paginated fields, enforce `first`/`last` limits or maximum page sizes. Do not allow clients to request arbitrary record counts. Costs should reflect actual resolver behavior: a field calling an external service or running a heavy query should carry an appropriate weight.

### 7.3. Timeouts and resource limits

Set request deadlines, concurrency limits, maximum resolvers or downstream calls, and request/response size limits. Cancel work when the client disconnects if supported by the runtime. Enforce limits at both the gateway and services so internal call paths cannot bypass external policies.

### 7.4. Identity- and cost-based rate limiting

IP-only rate limiting may be unsuitable for enterprise clients or NAT networks. Combine IP, identity, API key, tenant, and query cost. One GraphQL request can be far more expensive than another, so counting raw HTTP requests alone may fail to reflect actual resource consumption.

## 8. Batching, aliases, and amplification risks

GraphQL may permit multiple operations or multiple field invocations within one request, depending on the server and transport. Aliases allow calling the same field repeatedly with different arguments; batching allows sending multiple operations in one HTTP request in some implementations.

While useful for performance, these features can multiply the number of operations executed per request, complicate rate limiting that counts only HTTP requests, or enable multiple authentication attempts in a single turn.

Appropriate controls include:

- Capping the number of operations in a batch.
- Calculating aggregate cost across all operations and aliases in a request.
- Applying rate limits by caller and execution cost.
- Limiting concurrency and resolver/downstream call counts.
- Monitoring mutations that may be repeated or cause high impact.
- Isolating permissions and business checks for each operation in a batch.

Not every GraphQL server supports batching or handles aliases identically. Verify actual runtime and transport configuration rather than inferring from generic specifications.

## 9. Other API risks to review

### 9.1. Injection and data queries

Resolvers may call SQL, NoSQL, search engines, shells, or external services. Concatenating arguments directly into commands or queries can introduce injection. Use parameterized query APIs, validate inputs against schemas and business rules, and apply least privilege to database or service accounts.

The GraphQL type system checks data types, but it does not replace value, length, range, and permission validation. An argument of type `ID` can still reference an object the caller is unauthorized to access.

### 9.2. Errors and internal information

Error messages can disclose stack traces, resolver names, queries, hostnames, database structures, or sensitive data. Production should return errors sufficient for client handling while logging diagnostic details securely with a correlation ID. Never log raw tokens, passwords, or personal data.

### 9.3. CORS and CSRF

CORS governs whether browsers allow JavaScript from another origin to read responses; it does not replace authentication or authorization. Allow only necessary origins and handle credentials explicitly.

If the API relies on cookies automatically sent by the browser, evaluate CSRF for state-changing operations. Apply appropriate defenses such as SameSite, CSRF tokens, or Origin/Referer validation based on the threat model. Do not allow mutations over GET; handle methods and content types consistently.

### 9.4. Uploads and large payloads

If GraphQL supports file uploads or large payloads, limit file size, file count, content types, processing time, and access permissions. Process files in isolated environments, validate content as needed, and avoid saving files using client-controlled names or paths without validation.

### 9.5. Federation and subgraphs

In a federated architecture, a gateway composes schemas from multiple subgraphs. A field may be resolved by another service across network, identity, or tenant boundaries. Determine how the gateway forwards identity and context, whether subgraphs authenticate callers themselves or fully trust the gateway, and how permissions are consistently enforced across services.

Subgraphs should not be exposed directly if the design requires gateway-only access. At the same time, do not rely solely on the gateway to protect every service if subgraphs can be reached via another path. Network restrictions, service identities, and authorization checks near data processing reduce risk.

## 10. Controls and hardening for GraphQL endpoints

A GraphQL defense baseline should combine multiple layers:

- **Endpoint exposure:** expose only necessary endpoints; separate public and internal APIs with clear rationale; protect both gateways and subgraphs.
- **Authentication:** verify sessions, tokens, or service identities; validate issuer, audience, expiration, and session state.
- **Authorization:** enforce permissions by operation, object, field, and tenant in resolvers or the business layer.
- **Schema governance:** review schema changes, sensitive fields, new operations, and deprecations before release.
- **Introspection policy:** enable only as needed; restrict by environment or identity if the schema should not be broadly public.
- **Query limits:** depth, cost, page size, timeout, request size, concurrency, and resolver limits.
- **Batch controls:** limit operations, aliases, and total request cost.
- **Persisted/allowlisted queries:** for suitable clients, accept only registered or approved operations; maintain an update and exception workflow.
- **Input validation:** validate values, lengths, formats, enums, and business rules in resolvers/services.
- **Downstream least privilege:** grant database and service accounts only necessary permissions.
- **Transport security:** HTTPS, mTLS where appropriate, and CORS/CSRF configured according to authentication method.
- **Error handling:** strip stack traces and sensitive data from client responses.
- **Logging and monitoring:** log operation name, caller, tenant, cost, latency, errors, and correlation ID; limit logging query variables that may hold sensitive data.

Persisted queries or allowlists can reduce the permitted operation surface, especially for organization-controlled clients. They do not replace authorization: registered operations still require caller and object checks. For APIs serving flexible clients, combine allowlists for specific operation groups with query cost controls for the remainder.

## 11. Controlled GraphQL testing

Testing requires clear scope: endpoints, environments, schema/version, test accounts, permitted operations, request limits, and timeframes. Do not test external subgraphs or vendors without authorization.

A safe verification process:

1. **Confirm endpoint:** reconcile URL, hostname, environment, and owner with the inventory.
2. **Gather authorized schema:** use internal documentation, schema registry, or introspection if enabled and in scope.
3. **Catalog operations:** classify queries, mutations, subscriptions, and sensitive fields.
4. **Test authentication:** verify behavior with unauthenticated requests, expired tokens, and test accounts.
5. **Test authorization:** use two test accounts or tenants to verify object, field, and mutation isolation.
6. **Test limits:** use sample queries with known costs and scale gradually within approved limits; monitor latency, CPU, and downstream services.
7. **Test errors and logging:** confirm responses do not leak stack traces, tokens, or out-of-scope data.
8. **Test subscriptions/federation if present:** verify event permissions and gateway-to-subgraph boundaries.
9. **Document and retest:** record operations with sensitive variables redacted, outcomes, owners, and post-fix verification.

Do not generate heavy load queries just to prove limits are missing. Verify cost/depth configurations, test in non-production environments, or use operations crafted with gradually increasing cost. Stop upon hitting agreed thresholds or observing service degradation.

## 12. Documenting findings and prioritizing remediation

A GraphQL finding should specify endpoint, schema version, operation, field/resolver, test identity, preconditions, evidence, and impact. Distinguish observations from conclusions: a sensitive field appearing in the schema does not prove anyone can read it; actual permissions must be verified.

| Finding | Potential Impact | Remediation Approach |
|---|---|---|
| Resolver returns cross-tenant objects | Cross-tenant data exposure | Enforce tenant and owner checks at server/data layer |
| Sensitive field lacks policy | Personal or internal information leakage | Field-level authorization and data minimization |
| Unbounded query cost | Resource exhaustion or increased latency | Cost analysis, depth/page limits, and timeouts |
| Unbounded batching | Request and operation amplification | Limit operation count and aggregate cost |
| Mutation lacks state checks | Unauthorized or duplicate business changes | Enforce permissions, state validation, and idempotency |
| Subscription delivers events to wrong recipients | Real-time data leakage | Verify subscriber and recipient permissions by tenant |
| Errors return stack traces | Internal information disclosure | Standardize errors and log securely server-side |
| Subgraph unexpectedly accessible directly | Bypasses gateway policies | Network restrictions, service identity, and service-level auth |

Prioritize by data sensitivity, accessibility, permissions, exploitability, resource cost, and blast radius. An authorization flaw on a field shared across tenants typically warrants higher priority than a non-sensitive documentation issue.

## 13. Example: protecting an e-commerce platform GraphQL API

Suppose an application has a public GraphQL endpoint for web and mobile. The schema contains `Customer`, `Order`, `Product`, and `PaymentMethod`. The Orders service and Payments service are two subgraphs behind the gateway.

The security team defines these requirements:

- Customers may only read orders belonging to their own tenant/account.
- The `PaymentMethod.lastFour` field is visible only to the owner or authorized roles; full payment data is never returned.
- The cancel-order mutation may only execute when the order is in an appropriate state and the caller has permission.
- Paginated queries enforce a maximum page size, and cost is calculated across nested relationships.
- Order-update subscriptions emit events only to authorized subscribers.
- The gateway authenticates tokens, while subgraphs accept traffic only from the gateway and verify service identities per architecture.

A query requesting a list of orders may be schema-valid yet still require tenant checks in the resolver. If the client alters an ID in the argument, the backend must continue binding data to the caller. If the query requests nested items and products, cost analysis must account for record counts and downstream calls.

During review, the team uses two test tenants and dummy orders. They test read queries, cancel-order mutations on test states, page size limits, and subscriptions in a controlled session. Findings are linked to the schema version and owner of each subgraph. After remediation, the team re-verifies both the gateway and downstream services rather than checking only the client UI.

## 14. Tracking schema and endpoint changes

GraphQL schemas evolve as types, fields, arguments, mutations, subscriptions, or resolvers change. Each change can expose additional data, permissions, or execution cost.

Track:

- Newly added endpoints or subgraphs.
- New sensitive fields, mutations, or subscriptions.
- Changes to nullability, arguments, pagination, or object relationships.
- Deprecated fields being removed or still used by legacy clients.
- Changes to resolvers, data sources, database permissions, or service identities.
- Changes to introspection, persisted queries, depth/cost policies, or rate limits.
- Changes to federation composition, routing, and inter-subgraph permissions.
- Changes to CORS, CSRF, WebSocket, or subscription transport configurations.

Schema diffs can be integrated into CI/CD to require review when sensitive fields or operations are added, check client compatibility, and verify policies. Schema registries track deployed versions; logs and telemetry show which operations are actually used.

Useful metrics:

- Number of unowned or uninventoried endpoints/subgraphs.
- Percentage of sensitive resolvers with verified authorization policies.
- Number of queries rejected for exceeding cost, depth, or rate limits.
- Number of new operations or fields released without security review.
- Percentage of sensitive mutations with verified permission and business-rule checks.
- Number of subscriptions or long-lived connections exceeding thresholds.
- Number of authorization failures, cross-tenant accesses, or anomalous downstream errors.
- Time from schema change to inventory and policy update.

Logging should balance investigability and privacy. Record operation name, normalized caller ID, tenant reference, cost, and result; avoid storing full query variables if they may contain personal data, tokens, or payment details.

## 15. Common misconceptions

- **"One endpoint means one simple risk point."** A GraphQL endpoint can expose numerous operations, resolvers, and data sources.
- **"Disabling introspection protects the schema."** Schemas can still be inferred from clients or documentation; permissions must be checked inside resolvers.
- **"Once authenticated, all fields can be read."** Identity authentication is distinct from authorization across objects, fields, and tenants.
- **"Depth limits are enough against heavy queries."** Shallow queries can still request many records or invoke expensive resolvers; cost and page-size limits are needed.
- **"HTTP request rate limits are sufficient."** A single request can contain multiple operations, aliases, or heavy downstream work.
- **"The gateway already authenticates, so subgraphs need no controls."** Subgraphs may have alternative access paths or need to verify service identities and permissions where data is processed.
- **"Schema types guarantee safe input."** Type checking does not replace value validation, size limits, and business rules.
- **"Subscriptions are just long-running queries."** Subscriptions maintain persistent connections, distribute events, and require ongoing permission management.
- **"GraphQL errors are harmless because they only return JSON."** Error responses can expose stack traces, schemas, resolvers, and internal details.

## 16. GraphQL endpoint review checklist

- [ ] Are the endpoint, hostname, transport, environment, and owner inventoried?
- [ ] Are schema version, root operations, types, fields, and sensitive resolvers identified?
- [ ] Do introspection and schema documentation follow policies appropriate to the environment?
- [ ] Does authentication verify issuer, audience, expiration, and caller identity?
- [ ] Is authorization enforced by operation, object, field, and tenant?
- [ ] Do mutations verify permissions, business state, and appropriate idempotency?
- [ ] Do subscriptions verify subscribers and restrict recipients by permission?
- [ ] Are query depth, cost, page size, timeout, concurrency, and request size bounded?
- [ ] Do batching and aliases cap operation counts and aggregate cost?
- [ ] Do resolvers use parameterized queries and downstream least privilege?
- [ ] Do error responses strip stack traces and sensitive data?
- [ ] Are CORS, CSRF, uploads, and transport configured consistently with the authentication method?
- [ ] Do federation gateways and subgraphs have clear network boundaries, service identities, and authorization?
- [ ] Do logs capture operation, caller, cost, and correlation ID without storing secrets?
- [ ] Are schema diffs, new endpoints, and policy changes reviewed in CI/CD?
- [ ] Does testing use test accounts/data within approved scope?

## Conclusion

A GraphQL endpoint can concentrate many operations and data flows behind a single access point, yet the real attack surface resides across schemas, resolvers, data sources, subscriptions, and downstream subgraphs. By inventorying endpoints alongside schemas, enforcing authentication and authorization by object/field/tenant, bounding query costs, controlling batching, and tracking changes, teams can reduce the risk of data exposure, functional abuse, and resource exhaustion in GraphQL APIs.
