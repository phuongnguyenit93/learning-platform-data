# Tenant identity resolution: identifying the tenant before business processing

## 1. Lesson objectives

In the **Tenant Isolation** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **tenant identity resolution** is the process of determining which tenant a request or job is requesting to operate on, and verifying that the calling source is permitted to act in that context.

A tenant can be an organization, store, or customer unit sharing the platform. If the tenant is resolved incorrectly, a seemingly valid business check may execute against another organization's data, permissions, or quotas.

For example, an employee with permission to approve refunds in tenant A must not be able to use that permission to approve a refund in tenant B simply by changing the path or a header.

After this lesson, you will be able to:

- Distinguish between a tenant selector, an identified tenant, and a verified tenant context.
- Determine which sources may provide a tenant hint and which sources have the authority to bind a tenant.
- Clearly resolve cases where the host, path, token, or message conflict.
- Create an immutable tenant context for each execution and preserve the correct context across layers.
- Prevent tenant mix-ups in thread pools, database connections, caches, workers, and retries.
- Test scenarios involving spoofed tenants, missing tenants, or inherited stale contexts.

## 2. Three questions that are often conflated

| Question | Example | What still must be checked |
|---|---|---|
| Which tenant is the caller selecting? | The path contains tenant-b | Is the caller allowed to select tenant-b? |
| Which internal tenant does that identifier map to? | Slug beta maps to tenant-id-42 | Is the mapping valid, and is the tenant still active? |
| Is the caller allowed to operate in that tenant? | The caller's membership in tenant-id-42 is active | Does the caller have permission to perform the action on the specific object? |

A value appearing in a URL, subdomain, or body is merely input data. It is not yet permission to operate in the tenant.

Conversely, resolving a valid tenant and having a membership still does not permit every action. Permissions by action, object scope, state, quotas, and business invariants must still be checked afterward.

### 2.1. Tenant selector

A selector is a way of indicating the desired tenant, for example:

~~~text
/tenants/acme/refunds
acme.example.test
X-Requested-Tenant: acme
tenantId in a command
~~~

Depending on the endpoint contract, some selectors are accepted, while others are rejected or not used for routing.

A user with multiple memberships may legitimately select a different tenant proactively. The security issue lies in the server verifying that choice, not in prohibiting every client-sent selector.

### 2.2. Canonical tenant identifier

The system should map the selector to a stable internal identifier:

~~~text
tenant slug / custom domain / external organization reference
    → authoritative tenant record
    → canonical tenantId
~~~

Display names or slugs may change. Internal identifiers and business relationships must retain their meaning across renames.

Do not infer a tenant simply by comparing company names, email domains, or slicing a substring from an objectId.

### 2.3. Verified tenant context

A context can contain:

~~~text
canonical tenantId
authenticated principal
tenant binding/selection source
membership or service authority used
relevant version/validity
requestId or operationId for correlation
~~~

This context is created by a trusted flow, not an object bound directly from JSON.

There should be a clear transition point from “requested tenant” data to “authorized tenant” context. Business processing layers receive the verified context and do not reinterpret headers on their own.

## 3. Threats from incorrect tenant resolution

| Flaw | Possible business consequence |
|---|---|
| Trusting tenantId from body | Writing objects or creating reservations in another tenant |
| Using tenant A's role after path changes to B | Approving, modifying prices, or granting permissions in the wrong organization |
| Not checking conflicting tenant sources | Different layers use different tenants for policy and data |
| Falling back to a default tenant when missing | Malformed requests get processed into an unintended organization |
| Stale context remaining in thread pool | B's request uses A's data or permissions |
| DB connection retaining previous schema/session tenant | Queries run in the wrong data space |
| Stale tenant mapping or membership cache | Changed aliases, domains, or permissions continue to apply |
| Worker trusting tenant in message without verification | Jobs affect data outside their authority |
| Scoping only the main table, omitting related objects | A refund belonging to A points to a payment or recipient belonging to B |

These flaws may not raise an exception. The data remains valid in type and state but is processed across the wrong organizational boundary.

## 4. Defining the tenant source contract for each endpoint type

Each controller should not arbitrarily try sources in a pattern like:

~~~text
If header has tenant, use header,
otherwise use path,
otherwise take from token,
otherwise take the user's first tenant.
~~~

Such a fallback order can allow caller-controlled data to override an authoritative binding.

Instead, the types of sources and their semantics must be specified.

| Source | Possible role | Required verification |
|---|---|---|
| Path or query | Tenant selector the caller wants to use | Mapping and permission check to operate |
| Host/subdomain | Route selector or binding | Supported host, authoritative mapping; still requires caller permission |
| Verified claim | Can bind tenant per token contract | Claim semantics, issuer, intended use, and appropriate mapping |
| Server session | Currently selected tenant or a session binding | Trusted session and still-valid permission |
| Header from gateway | Context confirmed by gateway | Authenticated gateway source, preventing caller injection |
| Body | Business data or selector by design | Does not automatically become tenant authority |
| Message/job | Stored target tenant | Message source, producer permission, operation binding |
| Provider registry | Mapping from integration account to tenant | Event source authentication and unique matching mapping |

### 4.1. Tenant in a token must have specific semantics

An organization claim can represent:

- The application tenant the token is permitted to access.
- The identity's home organization.
- The currently selected tenant in a multi-organization session.
- An identity provider's organization identifier requiring mapping.

These meanings are not equivalent.

For example, a user's home organization is not necessarily the only application tenant they are permitted to join. The server must correctly understand the identity source contract and map it to the internal tenant.

Do not simply read a claim whose name looks like tenant and use it as the application's canonical tenantId.

### 4.2. Selectors differ from bindings

Suppose a token is designed to operate only in tenant A. The caller selects B in the path. This conflicts with the token's binding and must be blocked per contract.

If the token only identifies the identity, and the caller holds memberships in A and B, path B can be a valid selection after the server verifies membership in B.

Therefore, the rule is not “every field containing the word tenant must be equal.” It is necessary to classify clearly which fields bind a tenant, which select a tenant, and which merely describe the origin of the identity.

### 4.3. No tenant is also a state requiring specification

Some endpoints such as login, listing organizations the caller belongs to, or platform administration may not use the same tenant contract as business endpoints.

Model them separately. Do not use `tenantId=null` to cause a business repository to drop the tenant condition and query all data.

For endpoints requiring a tenant, a missing or unresolvable tenant must terminate processing before any business side effects.

## 5. A verified tenant resolution pipeline

A flow for a business endpoint can consist of:

~~~text
Server-determined route contract
    → authenticate caller
    → read tenant sources allowed by the contract
    → normalize and map to canonical tenantId
    → verify authoritative bindings do not conflict
    → verify tenant is permitted to receive this operation class
    → verify membership or service authority
    → construct verified TenantContext
    → check action/object permissions and execute business logic
~~~

### 5.1. Choose the contract first; do not let input choose the trust mode

For example, the server can define:

~~~text
TenantPathApi:
  primary selector is path
  token bound-tenant, if present, must match
  tenant header from the Internet cannot override

TenantHostApi:
  host maps tenant via registry
  additional selector, if supported, must be consistent

InternalJobApi:
  authenticated service principal
  tenant and operation are bound via trusted job/delegation
~~~

Clients must not be able to send `mode=internal` to cause a request to enter a higher-trust branch.

### 5.2. Do not fall back after an invalid selector

If the path contains a nonexistent tenant, do not silently fall back to the session tenant or the first tenant in the membership list.

Similarly, if a token bound-tenant conflicts with the path, do not pick a “higher-priority” source and ignore the conflict. The request must satisfy a consistent contract before proceeding.

Fallback may only be used if the route policy explicitly defines the missing-source case and the alternative source has matching semantics. It is not a way to recover from malformed input or signs of spoofing.

### 5.3. Compare canonical tenantIds

The host may use a custom domain, the path a slug, and the token an external organization reference. Do not compare three differently formatted strings directly.

Map each accepted source according to its own namespace, then check the relationship between the canonical tenantIds.

If a slug is renamed or a domain is revoked, old mappings must not continue granting access beyond the defined grace period/policy.

### 5.4. Registry and membership are foundational data for tenant resolution

Some control plane data must be read before a full tenant context exists, such as domain → tenant mappings or the authenticated principal's memberships.

That does not mean every business repository should run in platform-wide mode. Scope these foundational lookups by purpose, data, and necessary permissions.

If an endpoint only has a resourceId, a scoped lookup or a join with tenants the caller is permitted to access is required. Do not load entire sensitive entities platform-wide, leak information externally, and only then infer the tenant to check.

## 6. Java illustration of the resolution step

The code below uses hypothetical interfaces and is not a standalone program.

The principal input is already authenticated; the contract comes from server-side route configuration. EdgeEvidence is only valid when the gateway source and attached information have been verified according to the deployment protocol.

~~~java
TenantContext resolveTenant(
        VerifiedPrincipal principal,
        RequestMetadata request,
        RouteTenantContract contract,
        VerifiedEdgeEvidence edgeEvidence) {

    var selection = selectors.readAccordingTo(
            contract, request, edgeEvidence);

    var tenant = tenantRegistry.requireUniqueCanonical(
            selection.namespace(), selection.value());

    bindings.requireConsistent(
            principal.tenantBindings(),
            selection,
            tenant.id(),
            contract);

    tenantStatus.requireOperationAllowed(
            tenant, contract.operationClass());

    var authority = tenantAccess.requireAuthority(
            principal,
            tenant.id(),
            contract.entryPointKind());

    return tenantContexts.verified(
            tenant.id(),
            principal.id(),
            selection.provenance(),
            authority.reference(),
            authority.version(),
            clock.instant());
}
~~~

Helpers must strictly uphold the contract:

- selectors does not trust arbitrary headers with tenant-related names.
- tenantRegistry does not pick an arbitrary tenant when a mapping is non-unique.
- bindings distinguishes tenant-binding claims from attributes merely describing a home organization.
- tenantStatus blocks operations not permitted in the tenant's current state.
- tenantAccess uses membership or service authority matching the caller type, not merely email domain comparison.
- tenantContexts creates an internal context type that cannot be bound directly from a payload.

For example, do not treat a private constructor or a `Verified` type name as sufficient authentication. The value must genuinely be produced through a controlled verification path.

If the membership or registry source is untrusted/unavailable, do not fabricate a valid context with default data. Depending on the contract, return a temporary error or block the operation.

### 6.1. What the resolver does not yet authorize

The resolver confirms the tenant context. The command handler must still verify:

~~~text
which action the actor is allowed to perform
whether the object belongs to this canonical tenantId
the actor's internal scope within the tenant
state, revision, and quotas
separation of duties if applicable
idempotency and write invariants
~~~

An active user in tenant A may still only be allowed to view branch-a and not approve.

### 6.2. Suspended or offboarding tenants

Policy must clarify which classes of operations remain permitted, such as read-only for data export, reconciliation of incurred obligations, or administering tenant closure.

Do not create a fallback allowing all business operations when a tenant is no longer active. Conversely, do not omit recording a financial outcome that already occurred simply because new business flows are locked; handling that requires dedicated authority and actions.

## 7. Handling conflicts between sources

The following table assumes sources have been classified by contract, rather than treating every field containing tenant as having the same meaning.

| Scenario | Appropriate outcome |
|---|---|
| Token may only be used in A, path selects B | Block due to binding conflict |
| Token only identifies user, user has membership B, path selects B | May create context B if other conditions hold |
| Host maps to A, path also maps to A via different slug | May be valid after canonical ID normalization |
| Host binds A, path selects B | Block per host-bound contract |
| Neutral API host, path selects B | Verify B per path-based contract |
| Path A is valid, body tries to write tenantId=B | Do not let body change context; reject invalid data per command |
| Unsupported tenant header from Internet | Ignore or reject per contract, do not use as authority |
| Missing selector in tenant-required endpoint | Do not use first tenant or stale context |
| Slug/domain lacks a valid unique mapping | Do not guess the tenant |
| Membership in A revoked while token still holds old claim | Handle per verification/revocation commitment, do not assume old claim is always sufficient |

Do not disclose to the caller whether another tenant exists. Responses and internal logs may have different levels of detail depending on viewing permissions.

## 8. Host, custom domains, and proxy headers

### 8.1. Host is an input requiring verification

A syntactically valid host does not prove the caller belongs to the corresponding tenant.

If routing by subdomain or custom domain:

- Only accept host formats supported by the application.
- Use appropriate host parsing/normalization mechanisms, not arbitrary string slicing.
- Look up in a system-managed registry.
- Have a verification and lifecycle management process for custom domains.
- Check membership/authority after resolving the tenant.
- Reject unknown hosts instead of using a default tenant.

DNS or the ability to put a hostname into a request does not automatically grant access to tenant data.

Unify the handling of equivalent representations, ports, and internationalized domain names if supported by the product. Do not let the gateway and application map the same request to two different tenants due to inconsistent normalization.

### 8.2. Custom domains have their own lifecycle

When a tenant removes a custom domain, a domain changes ownership, or a mapping changes, revoke/invalidate the mapping and related caches.

Do not let an old mapping continue routing to the previous tenant's data just because it was once valid.

Stable tenant identifiers should be independent of domain changes. Jobs, receipts, and data relationships should not rely solely on domain names that can change owners.

### 8.3. Headers are only trustworthy when the writer source is trusted

If the gateway passes canonical tenantId in a header, it is necessary to:

~~~text
Prevent callers from injecting trusted headers
    → gateway verifies per contract
    → gateway writes confirmed context
    → application authenticates gateway source/protocol
    → application applies required authority checks
~~~

Naming a header `X-Verified-Tenant` does not make it trustworthy. Direct paths to the application that bypass the gateway while sending that header must also be blocked.

Forwarded host information may only be used per trusted proxy policy. Do not implicitly trust every `X-Forwarded-*` sent from the Internet.

A shared internal network does not automatically prove every service on the network is authorized to impersonate the context of every tenant.

## 9. Keeping tenant context stable within an execution

### 9.1. Context should be immutable per request

After successful resolution, layers should use the same canonical tenantId. Do not let the repository read headers, the service read session, and policy read tokens in three different ways.

An internal context structure can look like:

~~~java
record TenantContext(
        TenantId tenantId,
        PrincipalId principalId,
        AuthorityReference authority,
        long authorityVersion,
        Instant resolvedAt) {
}
~~~

This is only an illustrative data model. In implementation, control where the context is constructed so payloads cannot fabricate a “verified” context.

If permissions change mid-request, apply the system's freshness and verification commitments. Context immutability does not mean every permission inside it remains valid indefinitely.

### 9.2. Switching tenants in the UI must not mutate an in-flight request

A user may open tab A for tenant A and tab B for tenant B. If the server only uses a single `activeTenant` variable in a shared session, switching tenants in tab B can cause an old form in tab A to submit data into B.

Bind the request to the target tenant per contract, such as a verified path/context. If the session holds an active tenant, check consistency rather than silently altering the request's meaning.

Once a request begins, do not re-read a mutable tenant selection variable to decide where each statement writes.

### 9.3. ThreadLocal does not automatically handle lifecycle and async

If using a thread-bound context, remove/restore it when processing finishes, even when an exception occurs.

An illustrative pattern:

~~~java
try (var scope = tenantScope.openVerified(tenantContext)) {
    return application.handle(command, tenantContext);
}
~~~

`tenantScope` in the example must close properly, restoring any prior context or clearing the current request's context per contract.

Do not let a worker thread finish processing tenant A and leave A set for request B. Nor assume `ThreadLocal` propagates properly across executors, callbacks, or asynchronous processing flows.

Passing context explicitly is an option that makes dependencies visible. If the framework manages context, propagation and cleanup must still be verified across async, error, and cancellation paths.

A missing context at a business repository must be detected; do not interpret it as platform-wide access.

## 10. Propagating canonical tenantId to the right data store

### 10.1. Different storage models still require a single decision source

| Model | What tenant context is used for |
|---|---|
| Shared table, with tenant_id | Constraining all row reads/writes and related relationships |
| Dedicated schema | Selecting schema from trusted registry/configuration |
| Dedicated database | Selecting connection from trusted registry/configuration |
| Hybrid models | Routing by canonical tenantId and data type |

Do not construct schema names, connection strings, or service addresses directly from client input. Infrastructure mappings are authoritative configuration data.

Database separation also does not prevent bugs if the resolver picks the wrong database. Shared tables also cannot be safe if a query path omits the tenant condition.

### 10.2. Both reads and writes must be constrained

Conceptual query example:

~~~sql
SELECT *
FROM refund
WHERE tenant_id = :verified_tenant_id
  AND id = :refund_id;
~~~

`verified_tenant_id` comes from the verified context, not from an `allowedTenant` field sent by the client.

For INSERT, the server sets `tenant_id` from context. For UPDATE/DELETE, write conditions must preserve the tenant boundary and check affected row counts per contract.

Do not load another tenant's data and only return an error after sending notifications, writing sensitive audits, or creating jobs.

### 10.3. Related objects must share the appropriate boundary

A refund with `tenant_id=A` whose `payment_id` points to B's payment is inconsistent data even if the refund query filtered by tenant properly.

Appropriate keys/constraints can be used, such as referential relationships on the `(tenant_id, payment_id)` pair, combined with business checks.

If the system allows a cross-tenant relationship, it must be an authoritative relationship type with dedicated rules; it must not arise from missing link checks.

Knowing the canonical tenantId solves the starting point. It does not automatically make all foreign keys and joins enforce tenant isolation.

### 10.4. Stateful connection pools must be controlled

If tenant is attached to a DB schema or session variable, a reused connection may retain the previous tenant's state.

Set the context properly and clear/restore it according to the database, connection library, and transaction mechanism in use. Even with a transaction-scoped mechanism, verify behavior across commit, rollback, exceptions, and connection reuse.

Do not rely on the assumption “every request opens a new connection” as the sole layer of protection.

### 10.5. Caches and idempotency must distinguish tenants

Objects with the same local ID in two tenants must not share a cache entry:

~~~text
Model-appropriate cache key:
  tenantId + resourceType + resourceId
~~~

Permission, version, or projection dimensions are also needed if cached content depends on them. Having tenant in the key does not replace checking the response recipient's permissions.

Receipts/idempotency must also preserve the tenant, caller, and action scope by design. The same key in A and B must not cause caller B to receive A's confidential result.

When the resolver caches alias/domain mappings or memberships, appropriate invalidation/freshness is required. Do not cache an “authorized in tenant” conclusion indefinitely.

## 11. Workers, messages, and retries

### 11.1. Record canonical tenant before enqueueing

When a command is accepted, the job/outbox should contain server-established identifiers:

~~~text
canonical tenantId
stable operationId
command/event type
resourceId and relevant revision
initiator and authority source to retain
message schema version
~~~

Creating the job intent must be consistent with the associated business transaction.

Do not store only a slug or domain and re-resolve it by current name when the worker runs. The name may have changed or been transferred to another organization.

If tenants are migrated/merged, there must be a separately managed process and transition mapping, rather than automatically reinterpreting all old jobs onto the new tenant.

### 11.2. Tenant in a message is insufficient as proof

Consumers must verify:

- The message originates from an authorized source/producer per protocol.
- The producer is permitted to create that job type in that tenant.
- The operation and resource genuinely belong to the declared tenant.
- The worker context matches the service permissions and job policy.
- The payload cannot alter the tenant/object outside the recorded intent.

An authenticated internal producer is not implicitly permitted to create jobs for every tenant.

If a message is redelivered, retries/dead-letters still retain canonical tenantId and operationId. Do not drop the tenant when moving to an error path or pick a default tenant to “keep the job running.”

### 11.3. Do not carry raw user tokens as long-lived state

Asynchronous jobs require a clear authority model: checks at acceptance, re-checks at execution, and delegated service permissions.

Do not store raw user credentials in messages merely so workers act like the original request.

If the initiator's membership changes, whether the job continues or is blocked depends on job policy. In no case may a worker switch to another tenant to work around a permission error.

## 12. Webhooks and tenant mapping from external systems

A payment callback typically carries no application user identity. The tenant must be resolved via a verified integration source.

A pipeline can be:

~~~text
Receive external account / operation hint
    → select verification context from trusted configuration
    → authenticate event source and integrity
    → match provider account, environment, and operation
    → map to canonical tenantId
    → construct restricted service context
    → load matching operation within tenant
    → verify amount, currency, status, and handle duplicates
~~~

### 12.1. Hints for locating verification keys are not yet confirmed tenants

An unverified `accountId` field may be used to look up a bounded set of verification configurations. Only after verification and matching per provider contract does it contribute to binding the tenant.

Do not accept `tenantId` from a callback and immediately use it to update a payment. A valid source signature must also be matched against the right account/operation; not merely prove “the event appears to come from the provider.”

If calling back to the provider to confirm, use managed endpoint/account configuration, not an arbitrary URL from the payload.

### 12.2. Namespaces and mapping relationships must be sufficiently distinct

An external account reference may need to be interpreted as the tuple:

~~~text
provider + environment + external account
~~~

Do not mix sandbox environments with production or two providers sharing the same accountId string.

If a provider account is shared across multiple tenants, `accountId` is insufficient to identify the tenant. A server-generated operation reference and stored relationship, or another appropriate verified basis, is required.

Ambiguous mappings must halt processing/route to reconciliation, not pick the first tenant.

### 12.3. Late-arriving events still belong to the original operation

If the domain, slug, or membership changed after sending a payment, the callback must still be matched against the stored canonical tenantId and operation.

A tenant no longer accepting new transactions does not mean ignoring an already-occurred financial outcome. The reconciliation flow must have appropriate authority to record and process the obligation without reopening all business permissions for the tenant.

## 13. Error handling and recording the resolution trail

### 13.1. Resolution failures must terminate before business side effects

For endpoints requiring a tenant, the following situations must not produce a usable context:

~~~text
missing selector per contract
invalid selector or ambiguous mapping
conflicting tenant bindings
invalid membership/authority
tenant disallows operation class
required verification source unavailable
~~~

Do not create refunds, reservations, outbox records, or jobs and only then discover the tenant is invalid.

If the membership source fails temporarily, do not use a default tenant or empty data to permit access. Internally distinguish dependency errors from unauthorized callers while keeping external responses consistent with disclosure policy.

### 13.2. Do not turn errors into tenant enumeration tools

Callers must not learn details about out-of-scope tenants or memberships.

Responses may use safe messages and reference codes. Staff authorized to investigate view reason codes such as:

~~~text
TENANT_SELECTOR_MISSING
TENANT_BINDING_CONFLICT
TENANT_MAPPING_UNRESOLVED
TENANT_AUTHORITY_NOT_ACTIVE
TENANT_OPERATION_NOT_ALLOWED
TENANT_AUTHORITY_SOURCE_UNAVAILABLE
~~~

These codes are design examples, not a mandatory standard.

Tenant listing endpoints must only return tenants the caller is permitted to see per policy, not become a platform-wide directory. Error differentiation and lookup rate limiting must be designed consistently.

### 13.3. Observability data must distinguish requested from resolved

A resolution record can contain:

~~~text
resolutionId, requestId, or operationId
authenticated principal
endpoint contract type
selector type and confirmed source
canonical tenantId if resolved
authority/membership reference and version
outcome, reason code, timestamp
~~~

Do not log raw tokens, webhook secrets, or entire headers just for tenant tracing.

Retaining the source helps investigate why policy and repository used that tenant. A line `tenant=A` does not explain whether A came from path, gateway, integration mapping, or leftover context.

Logging `tenantId` does not replace verification; a “verified” label is only meaningful if the processing path actually verified the source.

## 14. Testing tenant identity resolution

### 14.1. Input and trust source matrix

| Scenario | What must be verified |
|---|---|
| Token bound-tenant A, path B | Does not create context B or fall back to another tenant |
| User-identity token, valid membership B, path B | Can resolve B per multi-tenant contract |
| Caller has approval rights in A, read-only in B | Resolving B does not carry A's approval rights |
| Host and path are two valid aliases of same tenant | Compares canonical ID, does not reject solely on string difference |
| Host binds A, path B | Blocks conflict before business side effects |
| Caller sends header named verified tenant | Gains no extra trust solely from header name |
| Accessing application directly to bypass gateway | Unverified gateway context cannot be used |
| Unresolvable path/host | Does not pick first tenant or default tenant |
| User has multiple memberships but endpoint lacks required selector | Does not guess intent |
| Membership is pending invitation or revoked | Not treated as active operating authority |
| Membership source fails | Does not grant access via fallback |
| Body attempts to change tenantId after resolution | Does not alter context or written `tenant_id` |
| Object ID belongs to another tenant | Resolution does not replace object binding check; object is not processed |
| Tenant locked for new business | Does not open new transactions via normal flow |
| Missing context at business repository | Explicit error, does not query platform-wide |
| Alias/domain transferred or revoked | Cache/mapping does not continue opening old tenant data |
| Job retries after slug change | Preserves canonical tenantId and original operation |
| Producer/message lacks tenant authority | Does not execute solely because payload has tenantId |
| Webhook has mismatched account/operation | Does not pick tenant from an arbitrary field |
| Two tenants share the same local resourceId | Does not mix up queries, caches, or receipts |

### 14.2. Testing zero side effects after failed resolution

Prepare two tenants A and B, each with its own payments and refunds. Use a caller with authority only in A and request processing B using a spoofed/conflicting selector.

Read data back through a test path with appropriate observability permissions:

~~~text
A's refunds unchanged
B's refunds unchanged
no new reservations in either tenant
no new business decisions
no outbox/jobs executing the blocked request
no receipts leaking the other tenant's outcome
~~~

A security event for the attempt may be recorded by design.

Do not assert only the response code. A handler can return an error after already enqueueing a wrong-tenant job; the test case must catch that side effect.

### 14.3. Testing context leaks in thread pools

Use a single-worker pool to force thread reuse:

1. Process A's request and throw an exception after context is attached.
2. End the request via the framework's normal cleanup path.
3. Run a subsequent request missing tenant context, if the endpoint requires a tenant.
4. Confirm the second request is blocked and does not inherit A.
5. Run a valid request for B.
6. Confirm policy, repository, and audit all use B.

Also test callbacks or async tasks under the framework mechanism in use. A passing synchronous run does not prove context propagates properly across different executors.

### 14.4. Testing tenant-stateful connection pools

If the architecture uses DB schema/session context, restrict the pool to one connection in tests:

~~~text
Request A sets context A.
An error/rollback path occurs.
Connection returns to the pool.
Request B acquires the connection.
~~~

Confirm B only sees and writes to B, and requests missing context do not use A's state.

Test against the real mechanism. Mock repositories do not detect stale state remaining on a connection.

### 14.5. Testing caches and local identifiers

Create the same `resourceId=42` in A and B with distinguishable values. Read A first to warm the cache, then read B.

B's result must belong to B and obey the actor's permissions in B. Do not check only objectId since it is intentionally identical.

Repeat that idea with identical idempotency keys across two tenants to detect cross-used receipts or results.

### 14.6. Testing mapping changes

Create a job with canonical tenant A, then change A's slug/domain. If an old alias is transferred by policy to tenant B, the old job must still reference A or be blocked under an explicit migration workflow.

Never re-resolve the old alias and execute A's job into B.

For webhooks, test multi-tenant shared accounts to verify that the operation reference genuinely distinguishes tenants; do not only test a one-account-per-tenant model.

## 15. Practice scenario: two tabs, two tenants

Lan holds memberships in A and B. Lan can approve in A but only has READ permission in B. Both tenants have a local refundId of 42.

Action sequence:

~~~text
1. Tab A opens refund 42 of tenant A.
2. Tab B switches the tenant selection in session to B.
3. Tab A submits the old approve form.
~~~

A flawed design might:

~~~text
Read activeTenant from session → B.
Read Lan's role without keeping tenant scope → APPROVER.
Load refund 42 in B.
Approve the wrong object.
~~~

There are two independent flaws: failing to preserve the request's target tenant and using A's permission in B.

An appropriate design requires:

- The request expresses/binds the target tenant per contract, such as tenant A's path.
- The resolver verifies the selection and associated bindings.
- Context is not altered by actions in another tab during processing.
- Policy fetches Lan's authority in the exact resolved tenant.
- Queries load the refund by `(tenant, objectId)` pair.
- Commands verify version, state, and invariants before committing.

If the contract treats the session's selected B as a mandatory binding, the old request for A may be rejected so the user re-selects. If the path is a valid selector and the session is not a binding, the server may process A after verification. In either design, tab A's form contents must never be silently converted into an operation on B.

Also test adding a body with `tenantId=B` or a forged header pointing to B. Those fields must not alter the tenant determined by contract.

## 16. Resolver specification template

Before implementing, document:

~~~text
Endpoint and caller type:
Is tenant required:
Accepted selectors:
Authoritative binding source:
Namespace and mapping to canonical tenantId:
Normalization and ambiguity/conflict detection:

Required membership or service authority:
Tenant states permitting operation class:
Freshness and behavior when verification source fails:
TenantContext type and allowed creation points:

Context propagation across app/async/DB:
Cache, job, retry, and webhook rules:
Query/write data boundaries after resolution:
Cleanup on exception, rollback, cancellation, and resource reuse:
Safe logging and cross-tenant test cases:
~~~

## 17. Self-check questions

1. How does a tenant selector differ from authority to operate within a tenant?
2. Why does a home organization in an identity not automatically equal the application's current tenant?
3. When a bound-tenant token differs from the path, why is picking one source by priority insufficient?
4. When is a user legitimately permitted to select a different tenant?
5. Where can a request missing context accidentally become a platform-wide query?
6. How do your thread pool and connection pool clean up tenant state when an exception occurs?
7. Why should jobs store canonical tenantId rather than only slug/domain?
8. How must a valid webhook signature still be matched against account and operation?
9. Through which caches or role models can action permissions in tenant A be misused in B?

A trustworthy resolver must produce **one verified target tenant for the exact execution**, then preserve those semantics across layers. All subsequent object permissions, transactions, and deduplication mechanisms must operate inside that exact tenant boundary.
