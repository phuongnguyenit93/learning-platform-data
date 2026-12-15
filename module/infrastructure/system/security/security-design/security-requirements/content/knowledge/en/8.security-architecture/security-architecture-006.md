# Tenant isolation

## 1. What is tenant isolation?

A **tenant** is a logical ownership and administration domain in a multi-tenant system, typically corresponding to an organization, customer, or workspace. **Tenant isolation** is the set of architectural conditions ensuring operations in one domain do not cross into another domain's data, permissions, or resources outside authorized sharing and governance mechanisms.

For example, a project management platform serves organizations A and B. A user in A may have logged in validly, know document ID B, and call the right API, yet still must not read document B without permission. This is an isolation requirement, not merely a login requirement.

One person may belong to multiple tenants with different roles. Having rights in A does not inherently grant similar rights in B. Switching tenants in the UI is a context-selection operation; the user's permissions in the chosen context must still be checked.

Isolation also does not concern only the database. Exports, caches, search indexes, messages, file stores, logs, support tools, and recovery backups can all create boundary-crossing paths.

In security requirements engineering, the goal is to determine where tenant boundaries are enforced, which scenarios they resist, and what evidence proves the boundaries hold across the entire flow.

## 2. Properties requiring isolation

| Property | What must stay accurate | Example violation |
|---|---|---|
| Confidentiality | Data reaches only the authorized subject and scope | API returns B's record to A; shared cache leaks private response |
| Integrity | Subjects cannot modify or link across domains | Attaching A's document to B's project; updating cross-tenant record |
| Permissions and admin | Roles, delegations, and configs do not spill to other tenants | A's admin grants rights on B or alters platform-wide policies |
| Availability | A tenant's resource usage is controlled per service targets | One tenant consumes all workers, blocking other tenants' jobs |
| Operations and lifecycle | Provisioning, support, migration, deletion, and recovery stay scoped | Exporting the entire store by mistake or restoring revoked rights |

Properties carry different protection levels depending on architecture and risk. Sharing resources does not automatically make isolation impossible, but we must identify which failures or compromise levels still cause shared impact.

Clarify valid sharing scope. If inter-organization collaborative projects exist, model separate sharing relationships and permissions. Do not use a blanket exception like "allowed to read other tenants" to solve every collaboration case.

## 3. Establishing trusted tenant context

### 3.1. Distinguishing tenant selection from proving permission

A request may carry the tenant in a path, header, domain name, or parameter. Those values can select the domain to operate on, but do not by themselves prove the sender is a member or holds permissions in that domain.

For example, `X-Tenant-ID: tenant-B` is a caller-sent selection. The server must authenticate the subject, check membership and permissions for B, and then establish a canonical context for downstream steps.

If tenant info inside identity assertions is used, verify provenance, expiration, and usage context per chosen mechanism. Also specify how permission changes or membership revocations are reflected; formerly valid claims do not remain valid indefinitely.

### 3.2. One canonical context for the entire request

Conceptual flow may look like:

```text
Receive identity proof and tenant selection from request
→ verify identity
→ resolve tenant per domain-selection rules
→ check membership, action, and relevant conditions
→ create canonical server-side tenant context
→ use that context at resource access points
```

Do not let each component pull tenant from a different source without reconciliation. The API might use header A while a query uses body field B and file writing uses domain C. Such inconsistency enables scope swapping.

Conflicting values must be rejected or handled per defined contract. Do not fall back to a default tenant to continue when context is missing for an operation requiring isolation.

### 3.3. Tenant does not replace object-level permissions

Belonging to the right tenant does not guarantee reading every document in that tenant. Roles, projects, ownership relationships, states, or sharing conditions may still apply.

An access decision typically needs:

```text
Subject + action + tenant + object + relationship + current conditions
```

Similarly, a globally unique object ID is not by itself an authorization mechanism. Knowing or guessing an ID must not open access. Hard-to-guess IDs reduce certain enumeration methods, but do not replace isolation conditions.

## 4. Isolation models and their limits

### 4.1. Comparing common choices

| Model | Primary boundary | What must be proven | Trade-offs to consider |
|---|---|---|---|
| Shared tables with tenant column | Policies and access conditions per record or dataset | All read/write paths, joins, tools, and jobs keep exact scope | High sharing efficiency; wrong conditions can have broad impact |
| Same DBMS, separate schemas or namespaces | Structure and access rights per domain | Connections, rights, and routing do not open across domains | Managing many structures and synchronized changes is harder |
| Separate database per tenant | Rights and connections to dedicated stores | Provisioning, store selection, credentials, backups, and recovery match tenant | More resources and operational work |
| Separate processing components per tenant or group | More dedicated execution and resource boundaries | Identities, data, network, and admin have no unintended shared paths | Higher cost and lifecycle management demands |
| Multi-level hybrid | Choose boundaries by data, function, or customer tier | Contracts between tiers are clear; shared paths remain controlled | Flexible, yet prone to many rules and transition states |

These levels do not form an automatic assurance ladder. Separate databases can still be misaccessed if one service holds credentials to read all stores and picks a store from self-asserted data.

A dedicated processing environment may also share control planes, deployment tools, or broad-permission backups. Those dependencies belong in the threat model.

### 4.2. Choosing by compromise model

Specify clearly whether the architecture defends against parameter-tampering users, compromised partner accounts, exposed service credentials, or full application process control.

Tenant filtering in code can block parameter-tampering requests when code is intact. If a process able to read all tenants is controlled, checks inside that very process may no longer act as an independent boundary.

To contain that case too, examine store permissions, scoped authorization services, execution boundaries, or appropriate domain separation. Choices need matching evidence; do not extrapolate from an API test to every compromise scenario.

### 4.3. Per-tenant encryption keys do not automatically create complete isolation

Per-tenant keys can aid decryption scoping and data lifecycle management in proper designs. However, if the same application can decrypt with every key and return plaintext to the wrong person, isolation still fails.

Control tenant–key mapping, usage rights, context sources, and backups. If one shared key covers multiple tenants' data, destroying the key to delete one tenant affects others; key granularity must match lifecycle goals.

## 5. Isolation at the data layer

### 5.1. Tenant conditions must appear in relevant operations

With shared data, control list queries, detail queries, updates, deletes, searches, exports, and background jobs. Checking one read path does not cover the rest.

The illustrative SQL below expresses relationships and parameters conceptually, not tied to a specific library or product:

```sql
SELECT d.document_id, d.title, p.project_name
FROM project_document AS d
JOIN project AS p
  ON p.tenant_id = d.tenant_id
 AND p.project_id = d.project_id
WHERE d.tenant_id = :resolved_tenant_id
  AND d.document_id = :requested_document_id;
```

`:resolved_tenant_id` must come from verified server context, not by treating raw self-asserted values as authority. Parameterization defends against certain injection paths, yet does not fix picking the wrong tenant.

Same-tenant join conditions prevent cross-domain relationship linking in the data design. For updates or deletes, scope conditions must also hold; do not read first with proper permissions and then update a different reference in a later step.

### 5.2. Protecting relationships, uniqueness, and batch operations

A document must attach to a project in the right tenant. Foreign-key constraints at the store can help enforce this when schemas and permissions are properly designed. For IDs unique only per tenant, relational keys and uniqueness constraints must reflect that scope.

Check error messages and conflict behavior as well. A global uniqueness constraint can leak the existence of a value belonging to another tenant if response contracts are unexamined.

Batch operations must verify each object or apply a query with sufficient scope basis. If a request mixes A and B IDs, define a clear rule: reject all or process only valid parts per contract. Never silently edit an out-of-scope item and then return an error.

### 5.3. Store policies and connection context

Row-level authorization or namespace mechanisms can add boundaries. Verify whether connection roles can bypass, alter, or arbitrarily set wrong contexts.

With pooled connections, tenant context must be set and cleared cleanly per lifecycle. A connection retaining A's state could be reused for B if flows lack control. Test failures, transaction aborts, and concurrent requests.

Do not conclude that turning on a database feature alone suffices. Context sources, effective permissions, admin flows, and compromised-process models still govern real limits.

## 6. Preserving boundaries in shared components

### 6.1. Caches and personalized responses

Cache keys must distinguish enough context determining content: tenant, resource, query, and permission scope when needed. Including only user ID may fail if the same person belongs to multiple tenants or permissions changed.

Conceptual illustrative example:

```text
cacheKey = encode(
    responseType,
    validatedTenantId,
    authorizedVisibilityScope,
    normalizedQuery,
    relevantPolicyOrDataVersion
)
```

`encode` must produce an unambiguous representation. Components in the key must follow canonical rules and trusted sources, not naive concatenation of arbitrary inputs.

Personalized content must not enter shared public caches. Truly public data may share caches per policy; never merge it with tenant-specific prices, notes, or states.

Cache expiration and invalidation must match permission-change requirements. Putting the tenant in the key does not stop serving a stale response beyond allowed windows to a member whose permissions were just revoked.

### 6.2. Search indexes and secondary results

Indexes must keep tenant relationships from verified sources. Query scopes must be enforced server-side, not relying solely on filters callers can drop or alter.

Check result contents, snippets, counts, suggestions, aggregations, and pagination. A document list may filter properly while counts or suggestions still leak out-of-scope data.

Pagination cursors or query continuation tokens must bind to appropriate scope. Never use a cursor created for A to continue reading B, or reuse after permission conditions changed without checking.

### 6.3. File stores and delivery paths

Object name prefixes like `tenant-A/...` organize data, not enforce permission policy. Control who can read, write, list, and alter metadata on those objects.

Download paths must verify file–resource–tenant relationships and downloader permissions per policy. Direct URLs, legacy APIs, or export outputs must not bypass chosen boundaries.

If bearer download links are used, specify clearly what the link holder can do, expiration, shareability, and revocation. Short-lived links do not automatically check current user permissions. Designs must match isolation goals and committed permission lifecycles.

### 6.4. Queues, workers, and events

Messages must carry scope from verified server context, with origin and integrity protected per design. Workers must check resource scope rather than trusting every queue field merely because the queue is internal.

Contexts need clear lifecycles per job. Never let shared variables or leftover state from job A leak into job B. Account for parallel execution, retries, messages missing fields, stale messages, and dead-letter queues.

Idempotency keys must also reflect scope. Identical request IDs in two tenants must not return the other tenant's result or mistake the other side's operation for completion.

Permissions at creation can change before execution or download. Policies must define re-check points and handling for queued, running, or completed jobs. Never assign a default tenant to proceed when basis is missing.

### 6.5. Logs, notifications, and support tools

Events need sufficient tenant metadata from trusted sources for traceability, without credentials or out-of-purpose plaintext. Central log stores may be platform-managed, yet role read permissions must stay separate from tenant data rights.

Notifications must bind to exact resources and recipients per sharing rules. Do not pull recipient addresses or datasets from one tenant context and merge with another tenant's content.

Support tools, data exports, and admin pages also lie in architectural scope. Platform-wide admin rights require dedicated identities, purposes, conditions, and evidence; never emulate them by tweaking a tenant header in normal user flows.

## 7. End-to-end tenant-context flow model

```mermaid
flowchart LR
    U[User and tenant selection] --> C[Verify identity, membership, and build context]
    C --> A[API checks action and resource]
    A --> D[(Tenant-bounded data)]
    A --> K[(Scoped caches and indexes)]
    A --> Q[(Jobs with established source and scope)]
    Q --> W[Worker manages per-job context]
    W --> D
    W --> O[(Results linked to tenant and owner)]
    A -->|Check on download| O
    A --> L[(Scoped events with separate read rights)]
    W --> L
```

Each point in the diagram must have corresponding mechanisms and evidence. Labels like "scoped" are merely intent if policies, service rights, or code still allow bypassing.

Invariants to keep end-to-end include:

1. An established context is not overwritten by self-asserted data downstream.
2. Every referenced resource relates appropriately to the context and current permissions per policy.
3. Outputs, caches, results, and events do not drop scope info needed for enforcement.
4. Errors or missing context never open broader default access.
5. Service identities hold permissions commensurate with isolation commitments under the examined compromise model.

## 8. Turning isolation goals into verifiable requirements

The timeframes and limits below belong to a **hypothetical project** to illustrate specification. Select them based on impact, capacity, and applicable policies in real deployments.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| TI-01 | For tenant-scoped operations, the server must verify identity and permissions in the selected tenant and establish canonical context; requests missing or having conflicting context must not proceed under a default tenant. | Test conflicting path, header, body, and identity-context values; no out-of-scope reads, writes, or jobs occur. |
| TI-02 | Every read, modify, delete, link, and export operation must check tenant and object permissions; project–document links must belong to authorized scope. | Swap references and create cross-domain links; check batch operations, returned content, and stored state. |
| TI-03 | Caches, search, aggregations, and pagination must preserve tenant scope and visibility levels; callers cannot drop filters to widen scope. | Alternate tenants, users, roles, and queries; test cross-tenant cursors and secondary results; no out-of-permission content. |
| TI-04 | File stores and delivery paths must enforce approved permission models; knowing object IDs or prefixes is insufficient to read, write, or list out of scope. | Test direct URLs, legacy APIs, metadata, identically named files, and links created in another tenant; no policy bypass. |
| TI-05 | Workers must verify job source and scope, establish isolated per-job context, and clear leftover state; messages lacking basis must not run with broad rights. | Interleave A/B, run concurrently, retry, send messages missing fields, and reuse idempotency keys; no data or result mixing. |
| TI-06 | Service, store, and context-issuance permissions must fit committed isolation models; multi-tenant or admin permissions must be inventoried and granted separately by task. | Inspect effective permissions and test under service identities; conclude clearly on user, credential-exposure, or process-compromise limits. |
| TI-07 | Special support access must be bounded by tenant, action, purpose, and at most 30 minutes in the illustrative flow; admin rights in A do not apply to B. | Test wrong tenant, wrong action, expiration, and self-expansion; events tie to authorized decisions. |
| TI-08 | After revoking membership or permissions, accesses relying on them at managed points must stop being accepted within 60 seconds, including caches, files, and jobs per policy. | Test before and after deadline across enforcement points and old references; measure actual enforcement, not UI state. |
| TI-09 | Illustrative export flow caps at 2 running jobs per tenant, 20 system-wide, and 60 seconds processing each; admission, queuing, and shedding follow defined rules. | Load test single and multiple tenants, timed-out jobs, and repeat failures; limits hold without dropping authz, checking other tenants' SLOs. |
| TI-10 | Logs, traces, notifications, and support tools must preserve trusted scope links; do not put credentials or out-of-purpose plaintext into operational outputs. | Use tagged test data, check recipients, event fields, read rights, and failure paths; no cross-tenant mixing. |
| TI-11 | Activate new tenants only after required mappings, identities, stores, and policies are verified; migration or termination must not reuse old links to expose another owner's data. | Test partial provisioning, confused IDs, retries, and transition states; no temporary permission-widening paths. |
| TI-12 | Single-tenant export or recovery must keep exact data, permission, and link scope; reapply revocations, expirations, and deletions effective after the backup before serving. | Restore old backups or extract from shared stores; no other tenant's data, no reviving revoked access. |

TI-08 must accurately account for capabilities of download links and grant mechanisms. Do not commit to 60-second revocation if an independent path continues accepting for a longer window without corresponding revocation.

TI-09 is a resource limit, not by itself a full availability commitment. Service targets must define load conditions, measurement points, latency/error thresholds, and allocation policies under multi-tenant contention.

TI-12 does not imply all backups are physically separated per tenant. If backups are shared, extraction and recovery procedures must prove only right-scoped data reaches authorized serving environments, with controlled temporary privileges.

## 9. Example: right query yet cache leaks data

Suppose the project-list API always queries with a verified tenant. For speed, the team caches responses under the key:

```text
projects:list:page=1
```

User A requests page 1; the system queries A properly and puts the list into cache. Next, user B requests page 1; the system hits the same key and returns A's list without re-running the scoped query path.

The bug was not in the first query's SQL condition. Scope was lost when data turned into a stored and reused response.

A traceability chain for this case:

| Element | Content |
|---|---|
| Asset | Project list and fields intended for reader roles |
| Actor | Legitimate user from another tenant or same user switching tenants |
| Weak condition | Cache key or policy fails to distinguish domain and visibility level |
| Scenario | A's response is served to B via the cache path |
| Consequence | Data disclosure despite the source query having a tenant filter |
| Requirements | TI-01, TI-03, and TI-08 when permissions change |
| Needed design | Establish context before cache lookup, partition keys by scope, and manage validity |
| Evidence | Alternate A/B, same user switching tenants, differing roles, and revoked permissions via same delivery layer |

Merely adding tenant to the key does not cover all cases. If admins and regular users in the same tenant see different field sets, caches must reflect appropriate visibility or hold only safe shared data for that scope.

After fixing, clean up stale cache entries and intermediate layers holding responses. Fixing key generation for new requests does not remove old entries still being served. Already-downloaded data also requires impact assessment rather than assuming cache clearing recalled it.

## 10. Designing cross-tenant verification

### 10.1. Preparing meaningful data and subjects

A test suite should have at least two tenants with easily distinguishable synthetic content. Include users belonging only to A, only to B, to both with differing roles, and a bounded support role.

Include related resources like projects, documents, files, jobs, and results. For IDs unique only per tenant, create identical local values in A and B to detect missing scope filters. For globally unique IDs, preserve that constraint and test with known cross-references.

Do not test only unauthenticated accounts. The core scenario is usually an authenticated user lacking permissions in the requested domain or object.

### 10.2. Surface matrix to test

| Surface | Cases to test | Expectation |
|---|---|---|
| Context establishment | Conflicting headers, paths, body, and identity info | Reject or follow approved selection rules; never treat arbitrary value as permission |
| Details and lists | Use B references in A context, switch users and roles | No out-of-permission content; valid content remains usable |
| Updates and links | Link A's document to B's project, edit tenant/owner fields | No unauthorized state or links |
| Batch | Mix valid and out-of-permission references | Match all-or-partial contract; no out-of-permission changes |
| Caches and search | Interleave tenants, roles, cursors, and aggregation queries | No leaked content or secondary results out of scope |
| Files and results | Call direct URLs, use same-named IDs, or cross-domain refs | No read/write/list paths outside policy |
| Workers | Interleave, run parallel, retry, and reuse similar idempotency keys | No context leakage or returning other tenant's results |
| Pooled connections | Switch A to B after success, error, and abort | No retained scope state from prior request |
| Admin and support | Right role yet wrong tenant, expired, or self-escalation | Execute only granted scope with evidence |
| Recovery and lifecycle | Old backups, migrating or terminated tenants | Do not serve wrong data or revive removed permissions |

Checking response codes is insufficient. Inspect content, hidden fields, metadata, counts, stored state, and events. A request returning an error after writing B's data still violates isolation.

### 10.3. Testing failures and resource limits

Test missing context, unavailable permission sources, mismatched metadata, and stale messages. Behavior must not switch to a default tenant, drop filters, or use broad accounts to proceed.

For availability, test defined load conditions: one tenant hitting quota, multiple tenants active together, long-running jobs, and retries. Measure other tenants' service targets per contract, not just that the noisy tenant receives errors.

Verify in environments and configurations with proper basis. Testing an app with a narrow account does not prove production is not running a broader admin account. Evidence must state version, permissions, configuration, and scope.

## 11. Isolation across the tenant lifecycle

### 11.1. Provisioning and membership changes

New tenants need corresponding identifiers, mappings, policies, service identities, or shared configs. Open required paths only once provisioning conditions complete. Half-created states must not open a default store or domain to serve temporarily.

Inviting members, changing roles, and leaving organizations are all permission changes. Verify exact subject, tenant, granted role, and expiration. One person in both A and B must receive separate decisions per domain.

Do not reuse an old identifier mapping in ways that make old owners' links, messages, or cached data point to new owners' resources. If identifier reuse exists in design, differentiate generations or lifecycles and verify accordingly.

### 11.2. Migration and parallel deployment

When moving a tenant to another store or processing group, data and configs may temporarily exist in two places. Define primary source, routing, read/write rights, synchronization, and conditions to retire the old path.

Rollback paths must also preserve scope. Flipping a routing flag off does not auto-cancel jobs, delete copies, or revoke issued links. Inspect both in-flight states and created data.

Update threat models when changing isolation methods, increasing shared service rights, or adding data recipients. Do not keep old conclusions merely because the tenant retains the same ID.

### 11.3. Termination, export, and deletion

Exporting data for one tenant must cover the exact authorized datasets and relationships without accidentally packaging other parties' tables or files. Export support paths also require authorization and auditing.

Upon termination, handle access, memberships, delegations, jobs, files, caches, indexes, and managed backups. Retention windows and exceptions must follow purpose and applicable policies.

Do not run an unchecked delete-by-tenant-ID and assume all data was handled properly. Verify other tenants are unaffected and recovery paths cannot bring expired data back into service.

### 11.4. Per-tenant backup and recovery

In shared stores, backups may contain multiple tenants. Single-tenant recovery or extraction needs a trusted process keeping relationships intact and bringing only right-scoped data to serving locations.

Restore or reconcile data, configurations, permissions, keys, and revocation decisions. Permissions after backup time may have changed; restoring old state as-is can unintentionally re-grant permissions.

Recovery identities may need special capabilities. They need dedicated purpose, scope, timeframe, and evidence—never becoming a standing full-data read path for all support staff.

## 12. Assessing protection levels and residual risk

State clearly which compromise model the architecture defends against: legitimate-account users tampering with parameters, holders of worker credentials, or parties controlling entire shared components. Each model has distinct boundaries and evidence.

Adding dedicated stores or processors narrows impact yet increases provisioning, patching, and recovery work. Sharing can work if limits are enforced and verified for relevant risks. Decisions should not rest solely on a model name or slogan.

Platform-wide admin permissions may be permitted by task, yet remain high-impact capabilities needing dedicated governance. They do not make cross-tenant access inherently valid and must not be hidden from risk assessment by calling them "internal".

Resource limits also have specific protection bounds. Per-tenant quotas do not eliminate all failures of shared components. Consider shared dependencies, allocation policies, load shedding, and recovery per committed targets.

Remaining risk needs an owner and proper-authority decision. Untested scenarios or unclear service rights must be documented as gaps, not assumed safe.

## 13. Common mistakes

| Mistake | Issue | Clarification |
|---|---|---|
| Caller-sent Tenant ID is enough | Domain selection mistaken for permission proof | Verify subject, relationship, and action before creating canonical context |
| Right tenant means reading all objects | Ignores roles, projects, owners, and sharing | Check permissions per action and resource |
| Adding `tenant_id` only to main query | Caches, search, files, and background jobs still leak data | Keep scope across full flow and secondary stores |
| File prefix is permission policy | Names do not block reading, writing, or listing | Check store permissions and delivery paths |
| Hard-to-guess IDs equal isolation | References may be known or shared | Test when out-of-permission references are known |
| Dedicated stores or keys guarantee all cases | Services or admins may still hold broad access | Evaluate effective permissions and compromise models |
| Missing context uses default tenant | Errors or compatibility widen scope unintentionally | Reject, isolate, or translate via trusted sources |
| Only testing two sequential requests | Misses leftover context in pools, workers, and concurrency | Test interleaved, parallel, errors, aborts, and retries |
| Data restored means isolation is right | Can revive expired permissions and data | Apply current decisions before serving |

## 14. Required deliverables of a tenant isolation design

Teams need to deliver:

1. **Domain definition:** what a tenant represents, who belongs, and what sharing or special admin mechanisms exist.
2. **Context source:** how scope is selected, verified, canonicalized, and propagated across steps.
3. **Isolation model:** boundaries for data, processing, permissions, resources, and shared dependencies.
4. **Resource and access-path matrix:** databases, caches, search, files, jobs, logs, support, and backups.
5. **Verifiable requirements:** object permissions, relational integrity, revocation, resource limits, and lifecycle.
6. **Evidence:** valid cases, cross-tenant, states, concurrency, failures, migrations, and recovery.
7. **Risk decisions:** examined compromise models, conclusion limits, gaps, owners, and review triggers.

Tenant isolation holds when boundaries are preserved across every relevant data and permission path under the states in which the system actually operates. When architecture connects to risk scenarios, requirements, and evidence, teams can verify committed isolation scope rather than trusting a tenant field or separation diagram alone.
