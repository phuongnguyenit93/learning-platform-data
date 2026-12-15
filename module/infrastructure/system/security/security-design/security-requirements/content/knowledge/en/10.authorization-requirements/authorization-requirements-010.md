# Function-level authorization — Function-level permission requirements

## 1. What does function-level authorization protect?

**Function-level authorization** is checking whether a subject is permitted to perform a business function or action. Functions can include exporting reports, publishing documents, managing members, changing policies, or running an operational task. Endpoints, GraphQL resolvers, queue messages, and internal commands are entry paths to invoke those functions.

In the **Authorization requirements** chapter, the specification goal is turning “only authorized users may use the feature” into a concrete contract: which subject may call which action, within which scope, through which entry paths, where the system checks, and how it responds when permissions are insufficient.

For example, an author may edit a draft yet not publish it. If the app merely hides the “Publish” button, users can still call `POST /documents/{id}/publish` directly. If the server executes without checking publish permission, that is a function-level authorization flaw, commonly called **broken function-level authorization**.

A verifiable requirement:

> **FLA-PUB-01:** Every path performing document publication must require `document:publish` permission in the target tenant before changing state, emitting publication events, or calling the content distribution system. Users holding only read or edit permissions must not perform this function, even on documents they created themselves.

Permitted functions must still undergo object checks and business conditions. Holding publish permission does not automatically permit publishing another tenant's document or a document that has not completed review.

## 2. Distinguishing three layers of permission checks

| Check layer | Question to answer | Denied example |
|---|---|---|
| Function-level | Is the subject permitted to perform this action? | Author calls the membership management function |
| Object-level | Is the subject permitted to perform the action on this specific object? | Editor publishes a document outside their assigned project |
| Field- or attribute-level | Is the subject permitted to read or alter this slice of data? | Draft editor submits extra `approved_by` or sensitive classification field |

The three layers complement each other. Checking only document owner is insufficient if the owner lacks publish permission. Checking only publish permission is also insufficient if the document belongs to another tenant. Being allowed to edit a document does not mean writing every field in the payload.

In this lesson, the running example is a multi-tenant document management system. Illustrative roles are author, editor, tenant admin, support staff, and data export worker. Permissions and numbers provided are design choices for the example, not default requirements for every product.

## 3. Identify functions before attaching permissions to endpoints

### 3.1. Business actions differ from route names

One function can be invoked through multiple paths. Conversely, a generic endpoint can perform multiple distinct functions depending on request content.

| Call path | Actual action | What must be specified |
|---|---|---|
| `POST /documents/{id}/publish` | Publish document | Requires `document:publish` |
| `POST /v2/documents/{id}/publication` | Same publish function via another API version | Must not be weaker than the other call path |
| GraphQL mutation `publishDocument` | Publish document | Resolver must enforce identical permission conditions |
| `PATCH /documents/{id}` with new status | Might accidentally turn draft edit into publish | Forbid status transitions via edit path or check dedicated action |
| `POST /actions` with a command code | Multiple functions depending on command | Server maps command to trusted catalog and checks each action |
| `PublishDocument` message | Publish via asynchronous path | Consumer checks caller source and appropriate delegation rights |

Do not infer permissions solely from an `/admin` prefix. Privileged functions can sit outside that prefix, while an endpoint under an admin path might return only low-sensitivity metadata. URL names help organize APIs but do not replace a permission model.

### 3.2. An entry-path inventory is a mandatory input

The inventory must cover:

- HTTP endpoints by method and version, including aliases and legacy compatibility routes.
- GraphQL resolvers, RPC operations, and commands dispatched from generic endpoints.
- Queue consumers, background jobs, admin tools, and scheduled tasks.
- Internal inter-service APIs and direct backend access paths.
- Options that alter the action, such as bulk export, immediate publish, rerun, or skip-step.

Every entry must have an owner, business action, permission requirement, tenant scope, enforcement point, and test criteria. Public functions must also be explicitly classified; never let “no permission declared” implicitly mean public.

> **FLA-CAT-01:** Every registered entry path must map to an approved action or public classification. Entry paths executing business logic while lacking a mapping must not execute by default. Release pipelines must detect missing entries before deploying to production.

Requests like CORS preflight can be handled separately per protocol if they execute no business function. Never use a rule like “all OPTIONS are allowed” to let a handler perform a protected action.

## 4. From risks to verifiable requirements

| Risk ID | Threat scenario | Control objective |
|---|---|---|
| R-01 | Regular user calls privileged API directly | Server checks functional permission before executing |
| R-02 | Legacy API, alias, or resolver skips checks | Map and protect every path to the same action |
| R-03 | Document edit payload immediately transitions to published state | Separate state transitions from routine field updates |
| R-04 | Client spoofs role, scope, tenant, or admin flag | Use only trusted sources, verify current permissions |
| R-05 | Internal service executes commands with broad rights on caller's behalf | Check both workload and delegation scope |
| R-06 | Revoked role still usable via stale caches or old tokens | Measurable convergence time and invalidation mechanisms |
| R-07 | Policy service error causes system to auto-allow | Deny or request retry when permission cannot be determined |
| R-08 | Checks run after queuing or causing side effects | Block before business side effects and re-check at execution time |
| R-09 | Tenant staff grants or calls platform functions | Separate tenant admin and platform admin permissions |
| R-10 | API response looks like denial yet operation already ran | Verify state, messages, events, and downstream calls at acceptance |

A requirement must specify subject, action, scope, conditions, check point, and observable outcome. “API must have authorization” is insufficient because it neither states which permissions are checked nor whether denial actually prevents side effects.

## 5. Designing permission catalogs and functional matrices

### 5.1. Permissions describe actions; roles group permissions

Illustrative permissions:

```text
document:read          read documents within permitted scope
document:update        edit content per state and data-field conditions
document:publish       execute publication workflow
document:export        request data export within granted scope
membership:manage      manage tenant members and roles within limits
platform-policy:manage modify platform-level policies
export-job:execute     execute authorized export tasks
```

`document:update` does not include `document:publish`. `document:read` does not automatically include bulk export. Tenant membership management does not automatically include editing platform policies.

Sample matrix:

| Subject or role | Read | Edit draft | Publish | Request export | Manage members | Platform policies |
|---|---|---|---|---|---|---|
| Author | Within granted scope | Permitted drafts | No | No | No | No |
| Editor | Within assigned projects | Within assigned duties | Within assigned scope, eligible | Only with separate export right | No | No |
| Tenant admin | No automatic content rights | No automatic edit | No automatic publish | No automatic export | Within tenant and delegated role catalog | No |
| Operations support | Metadata or masked data per duty | No | No | No | No | No |
| Export worker | Only data of valid task | No | No | No permission to request on user's behalf | No | No |

Workers hold `export-job:execute` to run vetted tasks; that permission does not mean authority to create arbitrary export requests. If a system task runs independently of users, define a dedicated service policy for that purpose.

### 5.2. Separating roles from the final decision

The server can map roles to permissions, yet decisions still check tenant, current membership, and business constraints. When someone holds multiple roles, define combination semantics and non-bypassable conditions.

In the example profile, mandatory conditions are evaluated first; then a matching action permission must exist in the target scope. If tokens carry scopes limiting API usage, scopes act as an additional constraint per token profile rather than replacing current business permissions.

```text
Allow action when:
  identity is valid and subject is active
  AND action was mapped from the call path on the server
  AND subject holds action permission in the target scope
  AND credential or token limits, if applicable, are satisfied
  AND tenant and business constraints remain true
```

Client-supplied `role`, `permission`, `is_admin` fields, or headers are not authoritative permission sources. Validly signed tokens still need issuer, audience, expiration, and usage-profile verification before claims are trusted; roles inside tokens may also need reconciliation against current revocation state.

## 6. Enforcement points and check ordering

### 6.1. Checking before business side effects

The Policy Enforcement Point (PEP) must block the handler from proceeding when unauthorized. The decision component may sit in the same service or be a separate policy service. Know which component makes the decision and which ensures the decision is carried out.

```mermaid
flowchart TD
    A[Receive request and bound input] --> B[Authenticate identity]
    B --> C[Identify action from server configuration]
    C --> D[Check functional permission and scope]
    D -->|Deny or indeterminate| E[Do not execute function]
    D -->|Allow| F[Check object, fields, and state]
    F -->|Fail| E
    F -->|Pass| G[Execute permitted mutation or data read]
    G --> H[Record outcome and required events]
```

Bounded parsing and fetching minimal context may be needed before the decision. However, upon functional permission denial, the system must not mutate business data, enqueue tasks for execution, send publication emails, or call third parties to execute that action. Recording a denial event is a valid audit activity and must remain separate from the forbidden function's side effects.

> **FLA-ENF-01:** Functional permission denial must block all business side effects of the action. Acceptance must verify data, tasks, events, and downstream calls—not just HTTP status codes.

### 6.2. Gateways and resource-owning services

Gateways can verify credentials or coarse API scopes. The service executing the function still must verify permissions where sufficient context exists and cover internal paths. Never assume requests over a private network or mTLS are automatically permitted to call every function.

Shared protection mechanisms help prevent divergence across handlers. Whether using middleware, interceptors, annotations, or application-layer checks, prove they run on actual call paths. An annotation name or config line is not by itself proof of enforcement.

### 6.3. New functions are not permitted by default

A new handler, new HTTP method, or new resolver must not automatically inherit broad permissions just by sitting in the same controller. Require an explicit action mapping or an approved, testable coverage rule.

If runtime receives a nonexistent call path, the system can return not-found. If a call path exists yet lacks policy, never proceed into the handler. Applications can fail startup or block release upon detecting missing configurations, depending on deployment processes.

## 7. Preventing equivalent call paths from bypassing permissions

### 7.1. HTTP methods, aliases, and versions

Permission catalogs must use the actual method the application executes after allowed routing or method-override rules. Gateways and backends must agree on interpretation. If method override is unsupported, reject or ignore it consistently rather than letting it alter actions uncontrollably.

All active aliases and versions of a publish function must share identical security constraints. A rarely used legacy endpoint remains a live access path.

GET and HEAD must never silently mutate business state. If a parameter like `download=all` or `export=true` shifts from reading single documents to exporting data, the server must check the export action instead of relying solely on read permission.

### 7.2. Generic update endpoints

In the sample profile, `PATCH /documents/{id}` edits only allowed content fields and does not publish. Payloads with `status=PUBLISHED`, `published_by`, or workflow-bypass flags must be rejected. Publishing occurs via a dedicated command requiring `document:publish`.

If a product allows a generic API to transition states, that API must map state transitions to corresponding actions and check before writing. Never let the same business outcome have one path checking publish permission and another checking only edit permission.

### 7.3. Dispatching commands by input data

For endpoints accepting `action`, the server needs an allowlist of commands and a fixed mapping from command codes to functions. Caller-supplied values only select from the catalog; they must never determine authoritative permission names or arbitrary method names to execute.

Unknown commands, unsupported variants, or parameters escalating actions to higher privileges must be handled explicitly. Never use a default branch running an admin command when `action` is unrecognized.

## 8. GraphQL and bulk operations

### 8.1. One endpoint does not mean one permission

GraphQL typically hosts many functions behind one HTTP route. Checking only whether callers may use `/graphql` does not distinguish reading, publishing, or managing members.

> **FLA-GQL-01:** Every resolver performing a protected function must enforce its corresponding action permission before execution. Aliases, fragments, multiple fields, or multiple operations must not alter functional permission conditions.

Data fields require corresponding object- and field-level read checks. For queries permitting partial results, unauthorized fields must return no data; permitted fields can proceed per schema contract. Error messages must not disclose sensitive data or unnecessary policy details.

HTTP `200` can accompany errors inside a GraphQL response, so acceptance must verify data, errors, and whether resolvers executed side effects. Checking status codes alone does not prove authorization.

To reduce complexity for mutating commands, the illustrative product profile permits only one top-level mutation per operation. If supporting multiple mutations, specify check ordering, partial outcomes, and atomicity; never assume denying one mutation automatically rolls back prior mutations.

### 8.2. Batch and bulk require separate contracts

Multi-request batching must check each operation against its identity and action. Never use an allow decision for one request as permission for the entire batch.

A bulk function, such as publishing multiple documents, requires both function permission and per-document permissions. In the example, the bulk publish command uses all-or-nothing semantics: if any item lacks permission or state eligibility, no items are published. Checks and writes must be designed consistently with that commitment.

If a product chooses partial results, clearly specify each permitted effect and response format without disclosing out-of-scope objects. Quantity or batch-size limits are supplementary anti-abuse controls, never replacements for permission checks.

## 9. Internal services and asynchronous execution

### 9.1. Distinguishing initiator from executing workload

A worker having technical permission to read data does not mean anyone may ask the worker to read that data. If an API merely queues requests and the worker runs with a broad account, users can borrow service permissions to invoke forbidden functions.

Requirements must specify simultaneously:

1. Which workload is permitted to execute the task type.
2. Who initiated it and which functions they hold permission to call.
3. Which tenant, resources, and bounds are delegated.
4. Expiration and permission status required at runtime.
5. Access conditions for results after completion.

> **FLA-ASYNC-01:** Creating an export task must require `document:export` before recording an executable task. Workers execute tasks only from trusted sources, hold `export-job:execute`, and verify the initiator remains permitted to export within task scope. Without current permission, do not execute exports using stale permissions.

Runtime scope must not be broader than scope approved at creation. If a user later receives additional permissions, an old task must not automatically include newly accessible documents. If the user loses permissions, the worker must narrow or cancel per defined contract.

### 9.2. Delegation context must have a trusted source

Subject and tenant info in messages must be protected and verified architecturally, such as via authoritative task records and authenticated producers. Never trust a `requested_by_admin=true` field merely because the message sits in an internal queue.

For inter-service calls, workloads must hold separate identities and call only appropriate functions. On-behalf-of-user contexts must bind to recipient, purpose, scope, and expiration. Workload permissions and user permissions are simultaneous necessary conditions, never added together into a broader set.

### 9.3. Outputs also require authorization

Successfully generating a report file does not turn the file into public data. Download functions must check caller, tenant, current permissions, and result scope. Knowing a job ID or URL is not access permission.

If bearer download links are used, duration and revocability must match the data's permission contract. Never promise revocation within one minute while direct download paths accept old links for hours.

## 10. Changing permissions, caching, and consistency

### 10.1. Defining revocation timing

> **FLA-REV-01:** In the illustrative product profile, after a functional permission revocation commits at T0, all new requests starting at or after T0 + 60 seconds must be blocked across all in-scope enforcement points. Scope includes direct APIs, resolvers, internal paths, and checks when workers start executing.

Sixty seconds is an illustrative design value. Measure combined latency of synchronization, tokens, caches, replicas, and policy distribution. Tokens holding old roles must not retain permissions past contract merely because signatures and token expirations remain valid.

Decision caches must key on sufficient context: subject, tenant, action, relevant credential limits, and permission or policy version. If decisions depend on dynamic data, handle that data properly instead of reusing a no-longer-valid allow decision.

When disconnected from the permission source, cache usage must obey approved conditions and age limits. Never extend stale permissions indefinitely because the policy service failed. Negative caching also warrants attention so new permissions are not delayed beyond business targets.

### 10.2. In-flight operations need separate semantics

FLA-REV-01 addresses new requests; it does not automatically define what happens to operations already started before revocation. For publishing or changing policies, the sample profile requires relevant permission and state conditions to remain valid at the consistent write decision point.

An implementation can use transactions with permission versions or control records in the same data domain. Distributed architectures need matching coordination mechanisms, or must document guarantee bounds. Two independent calls—“check permission” then “write data”—do not automatically prevent intervening changes.

For long-running tasks, define subsequent check points or cancellation when permissions are lost. Never promise stopping every byte already in flight if the system lacks that capability. Data already validly downloaded outside the system also cannot be revoked by changing roles.

### 10.3. New policies and data restoration

Permission matrix changes require versioning, owners, and deployment tracking. When multiple app versions run concurrently, prevent older instances from leaving a function open past committed limits after a new policy revokes it.

Restoring old backups must not reactivate revoked roles or unsafe mappings. Restoration workflows must reconcile permission and policy state before opening access.

## 11. Error responses and audit evidence

### 11.1. Separating external outcome from internal cause

| Situation | Illustrative HTTP behavior | What must be ensured |
|---|---|---|
| No valid identity on login-required function | `401 Unauthorized` per auth contract | Function is not executed |
| Authenticated yet lacking functional permission | `403 Forbidden` | No business side effects; do not disclose unnecessary internal permission catalogs |
| Not permitted to know object exists | Response per disclosure policy, potentially `404` | Leaks no out-of-scope data or existence |
| Unable to determine permission due to dependency error | Possibly `503 Service Unavailable` with appropriate retry guidance | Never treat dependency failures as allow decisions |
| Unsupported method or command | Routing or method error per contract | Never fall through into a broader execution branch |

This is a sample response profile; other protocols have their own representations. The key security condition is that unauthorized functions never execute. Never return success with an `authorized=false` field while still creating tasks behind the scenes.

### 11.2. Events to log

Useful audit events include correlation ID, originating subject, executing workload if any, tenant, action, permitted resource ID, outcome, reason label, and policy version. Permission changes, privileged operations, and anomalous denial bursts need traceability.

Do not log tokens, cookies, client secrets, or full document contents. When a request is denied before reading an object, do not read extra sensitive data solely to enrich logs.

If a privileged function requires a durable trail, design writing audit intent or events alongside actual outcomes using transactions or recoverable mechanisms. Never silently drop that requirement when the logging system fails.

Metrics to monitor include denial rates per action, entry paths missing mappings, revocation latency, cache age, and decision divergence across versions. Define denominators and thresholds; annotation counts do not prove control coverage.

## 12. Specifying a function end to end

Example for the publish document command:

| Attribute | Illustrative contract |
|---|---|
| Action | `document:publish` |
| Entry paths | All registered APIs and mutations performing publication |
| Subject | Active account holding publish permission in target tenant |
| Object | Document belonging to tenant and assigned editorial scope |
| Business conditions | Document passed mandatory review, not archived, and matches version |
| Data sources | Verified identity; permissions, membership, and state from authoritative sources |
| Enforcement point | Before publication side effects; consistency check at write point per design |
| Success outcome | Transition state and emit trusted events per contract |
| Denial outcome | No state change, no publication jobs or events; log scrubbed denial label |
| Revocation | Per FLA-REV-01 for new requests; in-flight operations have separate rules |
| Owners | Content business team and executing service owners |

Pseudocode illustrating responsibilities, not ready-made implementation code:

```text
publishDocument(requestContext, documentId):
    principal = requireAuthenticatedIdentity(requestContext)
    tenantContext = resolveAndValidateTenantContext(requestContext)

    requireFunctionPermission(
        principal, DOCUMENT_PUBLISH, tenantContext
    )

    document = loadDocumentWithinTenant(documentId, tenantContext)
    requireObjectPermission(principal, DOCUMENT_PUBLISH, document)
    requirePublishConditions(document)

    commitPublicationWithConsistentChecks(
        principal,
        document,
        expectedDocumentVersion,
        currentAuthorizationVersion,
        durablePublicationAndAuditEvents
    )

    return publicationResult
```

`DOCUMENT_PUBLISH` is a server-determined action. Never replace it with a permission supplied by the caller in the payload. The commit function in the example must realize the committed consistency; a function name alone does not create transactional guarantees.

## 13. Requirement and test traceability matrix

| Risk | Requirement or control | Enforcement point | Acceptance evidence |
|---|---|---|---|
| R-01: direct call to privileged function | FLA-PUB-01 and permission matrix | Handlers, app layer, or resolvers | Author calling publish is denied even for self-created documents |
| R-02: missing equivalent paths | FLA-CAT-01, FLA-GQL-01 | Entry-path catalog and all enforcement sites | Legacy APIs, aliases, RPC, and mutations share identical limits |
| R-03: action escalation via payload | Update and dispatch rules | Command parser and update handlers | Draft edits cannot transition state to published |
| R-04: spoofing permission data | Trusted permission sources | Auth, policy loading, and tenant checks | Client-sent roles, scopes, or flags do not raise permissions |
| R-05: borrowing workload permissions | FLA-ASYNC-01 | Job creation API and workers | Spoofed messages or initiator losing permissions fail to execute |
| R-06: stale permissions | FLA-REV-01 | Tokens, caches, and all verifiers | Measure from revocation commit to denial across regions |
| R-07: allow on error | Dependency failure rules | PEP and policy service | Timeouts, missing data, and cache failures prevent handlers proceeding |
| R-08: side effects before check | FLA-ENF-01 | Handlers, transactions, and event producers | No mutations, messages, or downstream calls for forbidden functions |
| R-09: confusing admin scopes | Separate tenant and platform rights | Admin APIs | Tenant admins cannot edit platform policies |
| R-10: UI-only denial | Verifying actual side effects | Full processing path | Denial outcomes pair with unchanged business state |

### Behavioral acceptance scenarios

```gherkin
Scenario: Document owner does not automatically hold publish permission
  Given A has permission to edit drafts they created but lacks document:publish
  When A directly calls the publish function on that draft
  Then the request is denied function-level permission
  And document state remains unchanged
  And no publication event is emitted or publish job created

Scenario: Update payload cannot bypass function permissions
  Given A holds document:update within document scope
  When A sends PATCH with status set to PUBLISHED
  Then the state transition request is rejected per update contract
  And no publication happens via content editing paths

Scenario: Legacy APIs and GraphQL do not create bypasses
  Given A lacks document:publish
  When A calls a legacy API version or the publishDocument mutation
  Then every call path denies executing the function
  And GraphQL aliases do not change permission outcomes

Scenario: Tenant admins do not administer the platform
  Given A holds only membership:manage in tenant A
  When A calls a platform policy change function
  Then the request is denied
  And no new policy version is created

Scenario: Revocation blocks unexecuted tasks
  Given an export task was validly created by A
  When A's document:export permission is revoked
  And the worker starts after the committed convergence deadline
  Then the worker does not export data using lost permissions
  And does not expand task scope using workload technical permissions

Scenario: Policy failure does not become allow
  Given an operation requires a current permission decision
  And no usable cached data exists
  When the policy service times out
  Then the function is not executed
  And public response matches dependency-failure contract

Scenario: Valid functional permission still requires the right object
  Given A holds document:publish in tenant A
  When A attempts to publish a document in tenant B
  Then the request is denied for object or tenant scope
  And functional permission does not allow crossing that boundary
```

Success cases are also needed to prove authorized users can still do their jobs. Test matrices should vary each dimension: subject, role, tenant, credential, entry path, method, action, object state, and revocation timing.

For denied cases, verify final state, queues, events, and calls to external systems. For GraphQL, inspect returned data and resolvers. For background jobs, check creation, execution, and result download. Use test accounts and test data; never put real credentials in evidence.

## 14. Common specification mistakes

| Phrasing or decision | Why insufficient | How to clarify |
|---|---|---|
| “Hide buttons from non-admins” | Clients can call the server directly | Permissions checked across all execution paths |
| “Protect URLs starting with /admin” | Privileged functions may sit on other routes | Map business actions rather than relying solely on prefixes |
| “Owner gets all operations” | Object rights do not replace functional rights | Independently check action and object scope |
| “Edit permission includes all state changes” | Can turn updates into publishing or approval | Separate commands or require permissions for state transitions |
| “Internal traffic needs no authorization” | Workloads or callers can be compromised or misused | Verify service identity and delegation scope |
| “Returning 403 means blocked” | Handler might already have caused side effects | Verify data and downstream systems at acceptance |
| “Having an annotation is enough” | A call path might bypass the check mechanism | Test real execution paths and catalog coverage |
| “Valid token means roles are always valid” | Permissions may have been revoked | Use permission versions or convergence mechanisms meeting deadlines |
| “One permission for the GraphQL endpoint” | Many distinct functions share one endpoint | Protect each resolver and corresponding action |

## 15. Outputs needed before implementation

Function-level authorization specifications must provide a catalog of actions and all entry paths, a permission matrix by subject and tenant, mandatory conditions, and deny-by-default rules. Each action must have enforcement points, error behavior, and side-effect contracts for allow and deny outcomes.

Developers need to keep checks consistent across APIs, GraphQL, services, and workers. Testers need to link risks to allowed cases, denied cases, and evidence of zero unauthorized side effects. Operations need to track policy changes, revocation latency, and safe permission data restoration.

A good requirement answers concretely: who may invoke which function, through all which paths, within which scope, based on which authoritative data, and what evidence proves unauthorized callers cannot make that function happen.
