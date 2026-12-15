# Tenant identifier

## Lesson objectives

After this lesson, you can identify tenant identifiers in SaaS architectures and multi-organization systems; distinguish tenant identifiers from authentication evidence or access permissions; identify the source of truth for mapping principals to tenants; design how to receive, normalize, verify, and propagate tenant context; and protect tenant boundaries across APIs, databases, caches, queues, object storage, search, logs, and service-to-service calls. You will also learn how to handle tenant switching, provisioning, offboarding, migration, cross-tenant access testing, and monitoring of tenant identifier usage.

## 1. What is a tenant identifier?

A **tenant identifier** is a value identifying a tenant in a multi-tenant system. A tenant typically represents a customer, organization, workspace, business unit, or data domain with its own administrative boundary.

Examples of tenant identifiers:

- `tenant_id` in UUID format in a database.
- Organization ID issued by an identity provider or SaaS provider.
- Workspace slug in a URL such as `/workspaces/acme`.
- Customer/account ID managed by a billing system.
- Tenant key bound to a hostname such as `acme.example.com`.
- Internal tenant reference generated when onboarding a customer.

A tenant identifier helps the system select the right data, policies, configuration, quotas, and billing context. However, the identifier itself does not prove the caller is a member of the tenant and does not grant access permissions on its own. Users may know or guess a tenant ID; they are permitted to access that tenant only if their authenticated identity holds active membership and appropriate permissions.

Tenant identifiers are part of the access-control surface because they are used across many layers. If clients can arbitrarily select a tenant, if a service omits a tenant filter, or if cache/queue/storage keys lack tenant scoping, data can be read or written across tenants.

## 2. Tenant, user, organization, and resource

Systems may use the terms "tenant", "organization", "account", "workspace", or "customer" with different meanings. Define the model within your domain rather than assuming these names are always interchangeable.

- **Tenant:** isolation boundary for data, policies, configurations, or administration.
- **Organization:** group of users or business unit; an organization may be a tenant or contain multiple workspaces.
- **User/subject:** human identity or workload calling the system.
- **Membership:** relationship indicating which tenants a subject belongs to and which roles/permissions they hold.
- **Resource:** object such as a project, invoice, document, or job; a resource typically belongs to one tenant.
- **Platform operator:** platform operational identity, which may have separately controlled cross-tenant support privileges.

One user may belong to multiple tenants with different roles. One tenant may have multiple domains, subscriptions, or environments. One organization may contain multiple workspaces with distinct permissions. If the model is ambiguous, APIs easily confuse organization IDs with tenant IDs or apply one tenant's roles to another.

Document cardinality, ownership, and lifecycle relationships clearly. For instance: users belong to many tenants; projects belong to exactly one tenant; support agents are not members of every tenant by default; platform operators require audited delegated access mechanisms.

## 3. Tenant identifiers are not credentials

Tenant IDs commonly appear in URLs, logs, database rows, or request metadata. They may not be secret and should not be used as bearer tokens.

Distinctions to keep clear:

- Knowing a tenant ID does not mean permission to access the tenant.
- Hard-to-guess UUIDs do not replace authorization.
- Subdomains or workspace slugs do not prove the user is a member.
- Client-sent `X-Tenant-ID` is merely untrusted input.
- A tenant ID inside a JWT claim is valid only once the token is verified and claim semantics are defined by the IdP/API contract.
- A tenant ID in an event or queue message must be bound to producer identity and resource ownership.

Do not design a tenant ID as an unguessable secret serving as the sole layer of defense. Use authentication, membership lookups, and authorization policies to determine permissions. Identifiers can be public while data remains safe if every access path enforces the tenant boundary.

## 4. Tenant boundaries and the attack surface

A tenant boundary defines which data, operations, and configurations are accessible from a given tenant context. It spans many components:

- DNS, hostnames, subdomains, and custom domains.
- Web frontend, API gateway, routes, and request headers.
- Authentication, identity providers, and membership stores.
- Authorization policies and tenant resolvers.
- Database schemas, rows, tables, views, and stored procedures.
- Caches, search indexes, object storage, and CDNs.
- Message queues, event buses, background workers, and schedulers.
- Service-to-service APIs, integrations, webhooks, and exports.
- Audit logs, tracing, analytics, backups, and support tooling.

A system may enforce tenant isolation at the API yet fail in an export worker; or a database may have row-level security while cache keys are shared across tenants. Inspect the entire data flow, not just the initial HTTP route.

## 5. Tenant identifier inventory

Building an inventory clarifies which tenant ID is canonical, where it is received, and how it is propagated.

| Field | Information to record |
|---|---|
| Tenant ID | Canonical identifier and format |
| Tenant type | Customer, organization, workspace, environment, or other domain |
| Source of truth | Tenant registry, identity provider, or master data service |
| External identifiers | Provider account ID, slug, domain, or billing reference |
| Mapping | Rules mapping external IDs to canonical tenant IDs |
| Lifecycle | Pending, active, suspended, deleting, or retired |
| Membership source | User/service memberships and roles/permissions |
| Resource ownership | How resources bind to tenants |
| Request sources | Host, path, header, token claim, or server-side context |
| Propagation | Gateway, service calls, queues, caches, and storage |
| Isolation controls | DB policies, cache namespaces, bucket prefixes, index/filters |
| Privileged access | Support/admin delegation and approvals |
| Owner | Team accountable for tenant registry and isolation |
| Audit/last review | Verification evidence and most recent timestamp |

Discovery sources include database schemas, API routes, gateway configs, IdP claims, membership services, event schemas, cache key builders, object storage policies, search mappings, background workers, and audit logs. Compare canonical tenant IDs in the registry against all external IDs to detect duplicate or stale mappings.

## 6. Source of truth and canonical tenant IDs

A system may receive multiple identifiers from different sources. For example, a billing provider sends a customer ID; an identity provider sends an organization ID; a hostname contains a workspace slug; the database uses an internal UUID. A single source of truth is needed to map those values to a canonical tenant ID.

Principles:

- Choose a stable canonical tenant ID within the internal data domain.
- Assign IDs via a controlled provisioning process.
- Store external ID mappings with provider, namespace, and status.
- Never assume two providers sharing the same ID string represent the same tenant.
- Never reuse retired tenant IDs for new tenants.
- Enforce uniqueness within the appropriate namespace/provider.
- Audit when mappings are created, modified, or revoked.
- When external identifiers change, update mappings with transactions/versioning and a migration plan.

### 6.1. Unambiguous mapping

If a customer ID can exist across multiple providers, mappings must include the provider namespace. For example, `billingA:cus_123` differs from `billingB:cus_123`. Do not look up solely by the string `cus_123`.

### 6.2. Slugs and display names

Slugs like `acme` work well for URLs or display, but can change, collide across scopes, or have normalization rules. Do not use display names as primary keys. Map slugs to canonical IDs after checking domain/tenant state.

### 6.3. Tenant ID stability

Tenant IDs should remain stable across their lifecycle. Changing an ID can impact foreign keys, object storage paths, queues, audits, caches, and external integrations. If a change is unavoidable, plan a comprehensive migration with bounded dual-read/dual-write, reconciliation, and a rollback plan.

## 7. Receiving tenant context from requests

Tenant context can arrive from several locations:

- Hostname/subdomain such as `tenant.example.com`.
- Path such as `/tenants/{tenantId}/projects`.
- Header such as `X-Tenant-ID`.
- Query/body parameters.
- Claims in a verified access token.
- Server-side sessions or membership selection.
- API keys/service identities bound to a tenant.

Not all sources carry equal trust. Request inputs indicate only which tenant the caller wants to select; the server must verify the caller has permissions in that tenant.

A secure flow typically includes:

1. Authenticate credentials to construct the principal.
2. Identify the tenant selector from host/path/header per API contract.
3. Map the selector to a canonical tenant ID via a trusted registry.
4. Check that the tenant is active and permitted to use this service/environment.
5. Verify the principal holds active membership or delegated permission in the tenant.
6. Create an immutable tenant context for the request.
7. Propagate the context through data access, caches, queues, and downstream calls.
8. Record audit references and enforce policy across all relevant layers.

Never pull a tenant ID from the body and assign it straight into an ORM context. Do not treat hostname as proof of membership. Never let a request switch tenants simply by editing a header.

## 8. Tenant switching and active tenant

A user may belong to multiple tenants and need to choose an active tenant. Tenant switching is a security-sensitive operation because it changes the data domain accessible to requests.

Workflow:

- Authenticated user requests switching to a target tenant.
- Server looks up current membership and tenant state.
- Server verifies switch permissions or delegated access.
- Server builds a new tenant context bound to the principal/session.
- Session or token context is updated per design.
- Old caches and client state are partitioned or invalidated.
- Audits record subject, source tenant, target tenant, timestamp, and outcome.

Never trust a `tenant_id` stored by the client in local storage as a source of truth. The UI may display the selected tenant, but the API must verify membership server-side. For browser sessions, consider rotating session IDs or updating the session version after significant privilege/context changes.

### 8.1. Tenant switching in tokens

If tokens contain a tenant claim, clarify whether the claim represents a default tenant, selected tenant, or membership list. Resource servers must validate claims per issuer/audience and policy; never accept claims from ID tokens or tokens of the wrong purpose. When a user switches tenants, a fresh token or separate server-side context may be required.

### 8.2. Preventing confused deputy

A broadly privileged service might receive a tenant switch request from a user and use service credentials to access the target tenant. The service must verify the user's delegated authority and never infer that service permissions equal user permissions. Explicitly bind on-behalf-of context and audience.

## 9. Validation, parsing, and normalization

Tenant identifiers can be UUIDs, integers, slugs, domains, or provider-specific IDs. Validation must follow formal format rules, not merely non-empty checks.

Check:

- Maximum length and encoding.
- Allowed character sets.
- UUID/version format if using UUIDs.
- Case sensitivity and Unicode normalization.
- Leading/trailing whitespace.
- URL decoding and path separators.
- Null bytes/control characters.
- Reserved words or namespace collisions.
- Provider namespace when mapping external IDs.
- Tenant status and canonical mapping.

Do not arbitrarily lowercase identifiers if the source system is case-sensitive. For domain names, normalize per DNS/IDNA rules and compare canonical hostnames. For path parameters, decode strictly once per contract; avoid differing double-decoding between gateway and application.

### 9.1. Canonicalization mismatch

If a gateway inspects the slug `acme%2Fadmin` as a string while the backend decodes it into a different path segment, the tenant resolver may pick the wrong context. Synchronize parsing/normalization across proxies, frameworks, and resolvers; reject ambiguous inputs.

### 9.2. Avoid string interpolation in queries

Tenant IDs must be bound as parameters when querying databases. Never concatenate tenant selectors into SQL, search DSLs, or shell commands. For identifiers used in schema/table names, use allowlists and proper API identifier quoting.

## 10. Membership and tenant authorization

Tenant context identifies only the active domain; membership and policy determine what the principal may do inside that domain.

A membership record may include:

- Subject/user/service ID.
- Canonical tenant ID.
- Role or permission set.
- Membership state: invited, active, suspended, removed.
- Effective/expiry times.
- Grant source and approver.
- Delegation/relationship, if applicable.
- Version or revocation epoch.

Authorization must check:

- Does the principal hold an active membership?
- Does the role/permission allow the action?
- Does the resource belong to the current tenant context?
- Does the resource have additional owner/team/field-level restrictions?
- Is the membership or tenant suspended/revoked?
- Is MFA, approval, or a support case required?

Do not treat a tenant's existence as proof of user permission. Do not treat an `admin` role in tenant A as admin rights for tenant B or the platform.

## 11. Database isolation

The database is where tenant boundaries must be consistently enforced. Common models include:

- **Shared tables:** multiple tenants share tables, with each row carrying `tenant_id`.
- **Schema per tenant:** each tenant has its own schema inside the same database.
- **Database per tenant:** each tenant has its own database.
- **Hybrid:** large tenants or special requirements receive dedicated databases while others use shared tables.

Each model carries trade-offs in isolation, operations, migrations, backups, cost, and query complexity. Even with dedicated databases, connection routing and credential mapping must be protected.

### 11.1. Shared-table model

With shared tables, queries must scope tenants inside the server-side data access layer. Example:

```sql
SELECT id, status, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND id = :order_id;
```

`:tenant_id` must come from the verified tenant context, never directly from untrusted body/header inputs. Combine with composite keys/unique constraints such as `(tenant_id, external_id)` when domain uniqueness is per tenant.

### 11.2. Row-level security

Database RLS can provide an extra protective layer by restricting rows based on session context or database principal. Inspect which roles can bypass RLS, owner/superuser behavior, connection pool session resets, and how tenant context is set. RLS does not replace business authorization in the application.

### 11.3. Schema/database per tenant

If schemas/databases are chosen from a tenant identifier, never assemble SQL identifiers from arbitrary inputs. Map canonical tenant IDs to registered, allowlisted schema/database names; use appropriately separated connection pools; never allow callers to choose database hosts or schemas.

### 11.4. Background queries and migrations

Batch jobs, migrations, and admin scripts can bypass HTTP middleware. Pass tenant context explicitly, limit scope, and audit. Cross-tenant migrations require review and reconcilable execution procedures.

## 12. Caches and tenant identifiers

Tenants must appear in cache keys whenever data or decisions depend on the tenant. Keys containing only resource IDs or user IDs can collide across tenants.

Example key:

```text
tenant:{tenant-id}:project:{project-id}:summary:v2
```

Controls:

- Use verified canonical tenant IDs.
- Separate cache namespaces by environment and tenant where appropriate.
- Include tenant in authorization decision keys, data cache keys, and DataLoader keys.
- Invalidate by tenant when memberships, resources, or policies change.
- Never allow clients to write cache entries or select arbitrary namespaces.
- Check whether CDNs/reverse proxies cache responses containing tenant data.
- Never store sensitive responses in shared public caches.
- When a tenant is suspended, ensure cached entries cannot continue permitting access.

A correct cache key is insufficient if the handler skips checking resource ownership. Enforce tenant boundaries at both cache lookup and data access.

## 13. Queues, events, and background workers

Tenant context is frequently passed through message queues or event buses for asynchronous processing. Messages can be retried, replayed, or produced by different publishers.

Controls:

- Event schemas include canonical tenant ID and version.
- Producer identity is authenticated; tenant ID is bound to resource/producer permissions.
- Workers verify tenant state and resource ownership before side effects.
- Do not trust a tenant ID in a message if the producer is not permitted to select tenants.
- Queue partitions, routing keys, or topics may use tenant IDs but do not replace authorization.
- Deduplication/idempotency keys include tenant scope where needed.
- Retries and DLQs preserve tenant context without losing or overwriting it.
- Redrives must verify current tenant state and policy, not rely on old permissions indefinitely.
- Audit events carry tenant references and correlation IDs.

If a worker uses a system-wide service credential, the tenant ID in the message is an input to verify. Workers must never perform operations solely because a message contains a syntactically valid `tenant_id`.

## 14. Object storage, files, and CDNs

File uploads/downloads can leak data cross-tenant if object keys, bucket policies, or signed URLs are not bound to tenants.

Principles:

- Map resource IDs to object keys on the server side.
- Use tenant prefixes or dedicated buckets per isolation model.
- Prevent clients from choosing arbitrary buckets/keys.
- Check ownership before generating signed URLs.
- Signed URLs require minimal expiry, method, and object scope.
- Do not rely on secret object paths as the sole authorization mechanism.
- Bucket policies/IAM must restrict service identities by prefix/resource.
- Check CDN cache keys and authorization before serving private objects.
- Upon tenant offboarding, define object retention, backups, and deletion.

A valid signed URL can be used by anyone holding the URL while it remains valid. Therefore, URLs need narrow scope, short lifetime, and issuance only after verifying permissions on the tenant's object.

## 15. Search, analytics, and data warehouses

Search indexes or analytics pipelines can aggregate data across many tenants. UI filters are insufficient if backend queries do not enforce tenant scope.

Controls:

- Tenant fields are written into documents from server-side sources.
- Search queries always enforce mandatory tenant filters.
- Aggregations, facets, counts, and suggestions do not leak other tenants' data.
- Export/report jobs preserve tenant context from creation through file download.
- Per-tenant index aliases or collections are managed via trusted mappings.
- Analytics warehouses use appropriate row/column policies and access roles.
- Debug queries and admin consoles must not bypass filters in regular access paths.
- Data pipelines verify that tenant fields are not nulled, altered, or dropped across transforms.

Record counts or aggregate counts can themselves be sensitive data. Inspect not only returned rows, but also metadata and statistics.

## 16. Tenant context in service-to-service calls

A request may traverse an API gateway, order service, billing service, and notification worker. Tenant context must propagate without becoming a spoofable header.

Principles:

- Authenticate workload identity at every service boundary.
- Callers pass verified tenant context or protocol-protected signed context references.
- Receivers verify that the tenant lies within the scope the caller is permitted to process.
- Never trust `X-Tenant-ID` merely because a request comes from the internal network.
- Do not forward end-user tokens to every downstream service unnecessarily.
- Use dedicated audiences and scopes for service-to-service tokens.
- When using delegated user context, bind user, tenant, action, and resource.
- Audit both service identity and end-user/delegated identity when present.

### 16.1. Confused deputy

A service with access to multiple tenants can be tricked into acting on behalf of an unauthorized caller. This is a confused deputy risk. Services must verify that the caller is permitted to request actions on the tenant/resource, not merely that their own service identity has technical access.

### 16.2. mTLS does not replace tenant authorization

mTLS authenticates peer workloads by certificate/identity; it does not prove that the workload is authorized to access every tenant. Combine workload identity with tenant/action/resource policies.

## 17. Privileged support and cross-tenant access

Support agents or platform operators occasionally need to assist multiple tenants. This is a special privilege requiring dedicated controls.

Controls:

- Separate platform roles from tenant admin roles.
- Allow delegated access only with a recorded ticket/case or justification.
- Require approval or step-up authentication for sensitive data.
- Limit duration and tenant scope.
- Clearly display which tenant is currently assisted to prevent accidental changes.
- Audit actor, target tenant, action, reason, approver, and duration.
- Automatically revoke privileges upon expiration; do not retain indefinite temporary memberships.
- Restrict exports and bulk access.
- Periodically review support and break-glass permissions.

Do not create a shared `super_admin` role used across all support workflows without auditing and scoping. Emergency access requires clear accountability and post-review.

## 18. Provisioning, suspension, and offboarding

The tenant lifecycle affects every component holding tenant references.

### 18.1. Provisioning

When creating a tenant:

1. Verify the request and customer/account identity.
2. Generate a unique canonical tenant ID.
3. Create verified external ID and domain/slug mappings.
4. Create the tenant record in a pending/provisioning state.
5. Initialize databases/schemas, buckets, namespaces, quotas, and policies.
6. Assign the initial owner/admin via a verified workflow.
7. Verify isolation and resource mappings.
8. Transition the tenant to active once all mandatory steps succeed.
9. Record audit logs and update the inventory.

Do not allow requests to access a provisioning tenant before all mandatory controls are ready.

### 18.2. Suspension

When a tenant is suspended, define which routes are blocked, which tokens/sessions are revoked, which queues pause, which caches invalidate, and which integrations are disabled. Do not merely flip a UI flag.

### 18.3. Offboarding and deletion

Offboarding must address memberships, tokens, service identities, domains, webhooks, API keys, object storage, database rows, caches, queues, search indexes, backups, and retention. Distinguish suspend, soft delete, and hard delete. Retired tenant IDs must not be reused if doing so could confuse data or audit history.

## 19. Migrations and changing tenant identifiers

Changing a tenant ID or mapping can affect foreign keys, caches, object keys, events, audits, and external integrations. Migration procedures require:

- Identifying old/new canonical IDs and one-to-one mappings.
- Listing consumers and storage locations holding tenant references.
- Selecting a migration window and compatibility strategy.
- Using versioned schemas/events to distinguish old/new IDs.
- Blocking clients from sending old IDs to bypass mappings.
- Migrating data via checkpointed transactions/batches with reconciliation.
- Updating caches, search indexes, object storage, and queues/DLQs.
- Verifying tenant ownership before and after migration.
- Having a rollback or forward-fix plan.
- Revoking old mappings once no valid consumers remain.

Do not keep a tenant alias permanently if that alias might later be reassigned to a new tenant. Slugs/domains may change, while canonical IDs should remain stable.

## 20. Logging, auditing, and privacy

Tenant IDs aid correlation and auditing, yet logs also require access control. Tenant references can reveal customer relationships or organizational structures.

Log appropriately:

- Canonical tenant reference.
- Verified subject/service identity.
- Route/action/resource type and authorization outcome.
- Source selector and mapping version if needed for investigation.
- Tenant switching events and delegated access references.
- Provision/suspend/offboard/migration events.
- Correlation/request ID and timestamp.
- Policy/membership version for sensitive decisions.

Do not log access tokens, session cookies, secrets, or entire payloads containing personal data. Use internal tenant IDs or pseudonymous references in broadly shared logging systems where appropriate; restrict who can query cross-tenant audits.

## 21. Monitoring tenant identifiers and detecting anomalies

Signals to monitor:

- A principal repeatedly probing multiple tenant IDs outside their memberships.
- Tenant selectors in headers/paths differing from the verified tenant context.
- Requests using unmapped or retired external IDs.
- Missing/null tenant IDs in database writes or queue messages.
- Cache hits belonging to a tenant different from the request context.
- Search/export queries missing tenant filters.
- Workers accepting tenant IDs from payloads whose producers are unauthorized to choose tenants.
- Support access occurring outside cases or after expiration.
- Suspended tenants still producing successful requests.
- External ID mappings modified outside provisioning workflows.
- Tenant context lost or altered across service boundaries.

Correlate API gateways, membership services, database audits, queue telemetry, storage access logs, and identity provider events to investigate. Do not infer a compromise from a single wrong tenant ID; it could result from an outdated client or mapping migration. However, record and verify the source.

## 22. Controlled testing of tenant isolation

Testing requires two test tenants, separate user/service identities, synthetic resources, and explicit scope. Never use real customer data or alter production tenant mappings without approval.

Reference procedure:

1. **Confirm scope:** list APIs, services, databases, caches, queues, storage, search, and environments.
2. **Inventory identifiers:** identify canonical IDs, external IDs, slugs/domains, and sources of truth.
3. **Test request selectors:** send valid/invalid tenant IDs using test identities and verify server-side membership checks.
4. **Test tenant switching:** verify users switch only to tenants where they are members or delegates.
5. **Test object ownership:** use matching resource IDs across two tenants and verify no cross-reads/writes.
6. **Test databases:** verify query scoping, composite constraints, and RLS/session contexts.
7. **Test caches:** warm cache in tenant A then request from tenant B; verify keys/namespaces do not share decisions or data.
8. **Test queues:** send test events and verify workers check producer, tenant, and resource ownership.
9. **Test files/CDN:** verify signed URLs and object keys access only the proper tenant.
10. **Test search/exports:** verify tenant filters across rows, aggregations, reports, and downloads.
11. **Test service-to-service:** verify workload identity and tenant scoping in downstream services.
12. **Test privileged support:** verify approval, expiry, and auditing of delegated access.
13. **Test lifecycle:** suspend a test tenant and verify tokens, caches, queues, integrations, and routes behave per policy.
14. **Test logs:** verify tenant references are traceable without leaking secrets/PII.
15. **Retest:** verify remediation across all relevant data paths.

Prefer synthetic data, test tenants, test identities, and staging. Never guess other customers' tenant IDs, access production buckets, or replay real messages. If testing migrations, use data copies sanitized per policy with a rollback plan.

## 23. Recording findings and prioritizing remediation

A tenant identifier finding should document the identifier source, canonical mapping, request path, service/data store, principal, expected/actual tenant context, evidence, and owner. Do not include personal data or secrets in reports.

| Finding | Potential impact | Remediation direction |
|---|---|---|
| Trusting client-sent `X-Tenant-ID` | Arbitrary tenant selection | Resolve from principal/membership and verify selector |
| Treating tenant ID as a secret | False sense of security, easy bypass | Authorization independent of identifier |
| Unnamespaced external ID mapping | Tenant mix-up across providers | Map per provider/namespace |
| Missing tenant in cache key | Cross-tenant leakage | Canonical tenant-scoped keys |
| Queries missing tenant predicate | Reading/writing another tenant's data | Data access layer, RLS, and regression tests |
| Workers trusting tenant in messages | Cross-tenant side effects | Producer auth and ownership validation |
| Signed URL issued before owner check | Downloading another tenant's files | Authorize object before signing URL |
| Search aggregations lacking tenant filter | Metadata/count disclosure | Mandatory server-side tenant filters |
| Unaudited cross-tenant support role | Untracked privileged access | JIT delegation, approval, expiry, and auditing |
| Suspended tenant still active in cache | Access persists | System-wide revocation/invalidation |
| Slug used as primary key | Mapping drift on rename | Canonical immutable tenant IDs |

Prioritize based on affected data, cross-tenant reachability, service privileges, tenant count, exposure level, and potential side effects. A shared query flaw can affect all tenants and therefore demands a broad blast-radius assessment.

## 24. Example: tenant context in a SaaS platform

A SaaS platform receives requests at `acme.example.com`. Users log in via OIDC and hold memberships across two tenants. The database uses shared tables with `tenant_id`; caches and queues share infrastructure; files reside in object storage by prefix.

Design:

- Hostname `acme` resolves via a registry to a canonical tenant UUID.
- The API verifies the access token, subject, and active membership in that tenant.
- Tenant context is constructed server-side and attached to an immutable request context.
- Repository queries always bind tenant ID from context; database RLS adds an extra layer.
- Authorization decision and data cache keys both include the canonical tenant ID.
- Queue producers attach tenant ID from verified context; workers verify producer/resource ownership before side effects.
- Object keys are generated server-side with tenant prefixes; signed URLs are issued only after object-level authorization.
- Search and exports mandate server-side tenant filters.
- Tenant switches require membership checks, session context updates, and auditing.
- Support agents use delegated access with a case, approval, expiry, and auditing.

During review, the team found that an export endpoint took the tenant ID from a query parameter without checking membership. They updated the resolver to validate the tenant against the principal and pass the canonical ID into export jobs. They also discovered cache keys held only the report ID; after adding the tenant ID, tests across two tenants with identical report IDs confirmed cache entries were no longer shared. Workers verify tenant and resource ownership before generating files.

## 25. Common misconceptions

- **"Tenant IDs are hard to guess so that's safe enough."** Identifiers are not credentials; membership and authorization are required.
- **"Host/subdomain determines the user belongs to the tenant."** Host selects only the tenant context; the server must still check membership.
- **"One user belongs to only one tenant."** Users can belong to multiple tenants with different roles.
- **"Tenant IDs in JWTs are always trustworthy."** Use claims only after verifying token, issuer, audience, and semantics.
- **"The API filters tenants so workers don't need to."** Background workers have separate data paths and trust boundaries.
- **"Dedicated databases eliminate all cross-tenant risk."** Connection routing, credentials, and admin tooling can still mix up tenants.
- **"RLS replaces business authorization."** RLS protects row scope but does not decide all action/field policies.
- **"Cache keys with resource IDs are enough."** Resource IDs may overlap across tenants or carry different permissions.
- **"Private buckets and secret object paths are authorization."** Object-level checks and scoped/expiring signed URLs are required.
- **"Support admins need all-tenant access at all times."** Use scoped, audited JIT/delegated access.
- **"Changing a slug means changing the tenant ID."** Slugs are aliases; canonical IDs should remain stable.
- **"Suspending a tenant only requires blocking login."** Tokens, caches, queues, storage, and integrations must also be handled.

## 26. Tenant identifier review checklist

- [ ] Are tenant, organization, workspace, and account clearly defined in the domain?
- [ ] Is there a stable canonical tenant ID and a single source of truth?
- [ ] Do external ID mappings include namespace/provider and uniqueness constraints?
- [ ] Are slugs/domains/display names separated from the primary tenant ID?
- [ ] Are tenant selectors from hosts/paths/headers/bodies treated as untrusted input?
- [ ] Does the verified principal have active membership/delegated permission in the tenant?
- [ ] Does tenant switching include checks, session/token updates, and auditing?
- [ ] Is parsing/canonicalization consistent between gateway and application?
- [ ] Do all database queries/writes enforce tenant scope, with appropriate RLS/composite constraints?
- [ ] Does schema/database routing use allowlisted mappings instead of string interpolation?
- [ ] Are cache keys, namespaces, and invalidation tenant-scoped?
- [ ] Do queue/event producers and workers verify tenant/resource ownership?
- [ ] Do object storage, signed URLs, and CDNs enforce object/tenant authorization?
- [ ] Do search, aggregations, reports, and exports enforce server-side tenant filters?
- [ ] Is service-to-service context protected by workload identity and scope?
- [ ] Does support/cross-tenant access enforce JIT, approval, expiry, and auditing?
- [ ] Do provisioning/suspension/offboarding handle all tokens, caches, queues, storage, and integrations?
- [ ] Do tenant ID migrations have mappings, reconciliation, and rollback plans?
- [ ] Do audits/telemetry record tenant references without leaking unnecessary credentials/PII?
- [ ] Do tests cover cross-tenant reads/writes, caches, queues, files, search, and support access?

## Conclusion

Tenant identifiers allow systems to select the right data domain and policies, yet do not themselves prove a caller holds permissions within that domain. Protecting tenant boundaries requires stable canonical IDs, trustworthy mappings, server-side membership/authorization, and secure propagation of tenant context across every data path. When databases, caches, queues, storage, search, service identities, support workflows, and lifecycles all enforce the same tenant scope, organizations reduce the risks of IDOR/BOLA, confused deputy, and cross-tenant data leakage.
