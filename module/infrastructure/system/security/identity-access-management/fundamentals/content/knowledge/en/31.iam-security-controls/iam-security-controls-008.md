# Authorization on every request

## 1. What does authorization on every request mean?

**Authorization on every request** means that every request accessing a protected resource must pass through an appropriate authorization decision and enforcement mechanism before data is disclosed or an action is performed.

One successful login does not grant permission to perform every action for the rest of the session. Each request may target a different resource, tenant, data field, or operation, while permissions and system state may also have changed.

For example, Lan is permitted to view document `doc-82` in tenant An. That alone does not answer whether Lan is allowed to:

- View `doc-99`.
- Delete `doc-82`.
- Read documents belonging to tenant Binh.
- Download the original file containing sensitive data rather than viewing metadata only.
- Continue access after membership is suspended.

Each action above is a request that must be evaluated in its corresponding context.

This principle does not require users to enter a password or perform MFA on every request. Nor does it mandate that every request call a remote authorization service or query the entire database. What is mandatory is that requests must not bypass permission controls, and the evidence used must have scope, validity, and freshness matching policy.

## 2. Authentication and authorization are two distinct steps

| Question | Corresponding control | Example |
|---|---|---|
| Who is sending the request, or whom does the credential represent? | Authentication | Valid session maps to subject `u-174` |
| What is that subject allowed to do on the requested resource? | Authorization | Allowed to read but not delete the document |
| Is the permitted action constrained properly? | Enforcement | Return only permitted fields |
| Can the decision and action be traced? | Audit | Record subject, tenant, action, resource, and outcome |

An unexpired token with a valid signature can help authenticate a request. It does not automatically prove the subject holds current permission on every resource.

Similarly, a valid session cookie does not make every endpoint in the application valid for the cookie holder. A signed-in user can still submit someone else's resource ID or call an administrative function hidden from the UI.

A common conceptual mistake:

```text
if session is logged in:
    perform action with client-sent resource ID
```

The "logged in" condition checks only part of the flow. Before acting, the system also needs to know what the subject is allowed to do with that exact resource.

Measures such as CSRF protection on cookie sessions, input validation, and injection protection remain necessary. Authorization on every request does not replace other targeted controls.

## 3. What must an authorization decision be bound to?

An authorization request can be represented by these components:

```text
subject
caller and delegation if any
tenant or organizational scope
action
resource
relevant attributes and state
```

For example:

```text
subject = u-174
tenant  = tenant-an
action  = document.read
resource = doc-82
```

A decision for this set of inputs must not automatically be reused for `document.delete`, for `doc-99`, or for another tenant.

### 3.1. Business actions

One route may serve multiple capabilities. Listing, viewing details, downloading raw files, bulk exporting, and external sharing may require separate permissions.

Do not equate "allowed to call the API" with "allowed to perform every operation the API can cause". Nor should HTTP method be used as the sole description of permission; evaluate actual business impact.

### 3.2. Resources and tenants

A client-supplied resource ID is input data, not proof of ownership. A tenant ID in a URL or header is likewise only a requested scope until the server checks it against identity and policy.

Critical attributes of existing resources, such as tenant, owner, or classification level, must be fetched from authoritative sources. Do not trust a request self-declaring `owner_id` to be the sender and then allow modifying the resource.

### 3.3. Current state

Beyond roles, it may be necessary to examine:

- Whether the account is locked.
- Whether membership is still `ACTIVE`.
- Whether the tenant is still active.
- Whether the grant or delegation remains valid.
- Whether the resource is in a state allowing the operation.
- Whether policy requires recent authentication or additional conditions.

Conditions depend on the action and system model. No single session-wide `authorized=true` flag can replace them.

## 4. Designing a request flow with permission control

A typical flow:

```text
Receive request
    |
    v
Authenticate and build identity context
    |
    v
Resolve action, tenant, and resource
    |
    v
Fetch required attributes and state
    |
    v
Evaluate permissions
    |
    +-- not permitted or insufficient basis --> stop
    |
    v
Enforce mandatory restrictions
    |
    v
Read/write the exact evaluated resource
    |
    v
Record outcome and return appropriate response
```

Pseudocode for reading a document:

```text
readDocument(request):
    identity = authenticate(request)
    tenant = resolveRequestedTenant(request)

    resource = findDocumentMetadata(
        tenantId = tenant.id,
        documentId = request.documentId
    )

    if resource is absent:
        rejectAccordingToApiPolicy()

    state = loadAuthorizationState(identity, tenant, resource)

    decision = evaluate(
        identity = identity,
        action = "document.read",
        resource = resource,
        state = state
    )

    if decision.effect != ALLOW:
        rejectAccordingToApiPolicy()

    if not canApplyAllRequiredRestrictions(decision):
        rejectWithoutReturningDocument()

    return readAndRenderSameResource(resource, decision)
```

This pseudocode describes responsibilities. `identity` must be constructed from a trusted authentication mechanism; the request body must not supply an already-trusted identity object.

The service may need to read internal metadata to evaluate permissions, but must not return that metadata to the caller before authorization succeeds. Sensitive content must not enter responses or logs on the denied branch either.

An `ALLOW` result may carry restrictions, such as viewing only metadata or a subset of fields. If the data-returning layer cannot enforce mandatory restrictions, it must not ignore them and return the entire entity.

## 5. Placing checks where they cannot be easily bypassed

### 5.1. The UI is not the final line of defense

Hiding a "Delete" button aligns the UI with permissions, yet callers can still send requests directly. The server must re-check the delete action.

Similarly, a document list showing only permitted documents does not make the detail endpoint safe. Clients can request another ID outside the list.

### 5.2. Gateways and services have distinct responsibilities

Gateways can authenticate, restrict routes, or check coarse scopes. The service owning the resource usually holds the data needed to check tenant, owner, groups, and object state.

Do not skip permission checks in the service simply because a request passed through the gateway. Ensure internal call paths or alternate routes to the service do not drop mandatory controls.

A gateway identity or familiar workload does not prove the caller can act on behalf of every user. Delegation flows must preserve subject, caller, delegation scope, and intended target appropriately.

### 5.3. Entry points beyond HTTP controllers

The same business operation may be invoked from:

- User APIs.
- Administrative APIs.
- Queue consumers.
- Schedulers.
- Operational CLIs.
- Another service.
- Automated workflows.

Checking only in an HTTP controller while a background job directly calls the data-writing function leaves the principle unfulfilled.

Enforcement can be placed at a shared service boundary, or an appropriate PEP can be designed for each path. What must be demonstrated is that every path executing side effects performs corresponding permission checks, not merely that a `checkPermission` function exists somewhere in the codebase.

## 6. Checks at object and field level

### 6.1. Object level

Lan being allowed to read one document does not mean Lan may read every document of that type.

For example, a tenant-scoped query:

```sql
SELECT document_id, tenant_id, owner_id, classification, version
FROM documents
WHERE tenant_id = :requested_and_checked_tenant_id
  AND document_id = :document_id;
```

The tenant condition helps scope resource resolution, yet document-level permission checks are still needed if policy requires them. Within the same tenant, a document may be readable only by a specific group.

Conversely, checking a role and then running a query without maintaining tenant scope can cause results to be applied to the wrong scope.

### 6.2. Field level

Profile editing permission might cover only display name and contact number. That must not allow updating `role`, `tenant_id`, or verification status via the same payload.

Define which fields are writable and which sensitive actions need separate permissions. Do not bind every request field directly onto an entity and hope endpoint-level permissions suffice.

On the read side, someone may view support ticket details without viewing confidential notes or attached credentials. Responses must reflect data-level permissions rather than serializing the entire internal object.

### 6.3. Resource relationships

With a URL such as:

```http
GET /projects/project-12/documents/doc-82
```

Verify that `doc-82` actually belongs to `project-12`, then evaluate permissions along the proper relationships. Do not check permission on an allowed project and subsequently load an unrelated document ID.

## 7. Every request does not necessarily re-read all data

Authorization mechanisms may use local policies, server-side sessions, scoped tokens, or decision caches. Still, optimizations must preserve the meaning and limits of the evidence.

### 7.1. Snapshots inside tokens

Roles or scopes in a token typically reflect state at issuance time. They may become stale after permissions change.

Scopes also typically limit which actions a credential may request, rather than serving as standalone proof that the subject is authorized for every resource ID.

Clearly define which conditions the API accepts from the token, which must come from current state, and what revocation mechanism applies.

### 7.2. Decision caching

A semantically safe cache must account for inputs affecting permissions, such as:

```text
subject + tenant + action + resource
+ caller/delegation if used by policy
+ permission version and relevant attributes
```

Versions or invalidation mechanisms can replace stuffing every attribute into the key. However, caching solely by user ID is insufficient when a user holds different permissions across tenants and resources.

An `ALLOW` to read a document must not be used to delete it. An `ALLOW` cached before a document became restricted must not persist indefinitely after that change.

### 7.3. Revocation latency

Suppose:

```text
T0: Lan is granted read permission.
T1: API allows a valid request.
T2: Lan's permission is revoked.
T3: Lan sends a new request with an unexpired token.
```

T3 must be handled per the system's defined revocation mechanism and latency bounds. If immediate revocation is required, the architecture needs sufficiently fresh state checks or corresponding invalidation; merely waiting for tokens to expire does not meet that requirement.

Do not claim "checked on every request so revocation is immediate" when every check still consults the same stale snapshot.

## 8. Races between checking and execution

Checking at the start of a request does not automatically guarantee conditions remain true at update time.

For example:

```text
1. Request is permitted to edit because Lan is the owner.
2. Another transaction transfers ownership.
3. The first request writes data based on the stale check.
```

Identify the consistency guarantees required by the business logic and which changes invalidate a decision.

Measures can include:

- Transactions with locking followed consistently by all relevant flows.
- Checking resource version upon write.
- Checking permission version or grant state through an appropriate mechanism.
- Conditional data operations.
- Re-evaluating before sensitive workflow stages.

Example checking object version:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :checked_tenant_id
  AND document_id = :checked_document_id
  AND version = :evaluated_version;
```

This statement detects if the document changed since the evaluated version. It does not by itself handle membership or policy changes stored elsewhere. Corresponding mechanisms are needed for each condition you intend to assure.

If zero rows match, the application must handle that outcome instead of reporting update success. Do not turn a mismatch branch into a retry that drops permission checks or tenant scope.

## 9. Lists, batches, exports, and repeated requests

### 9.1. Lists and search

Permission to call a search endpoint does not allow returning all results in the system.

Policies can be expressed as query filters or appropriate evaluations over the resource set. Calling a remote PDP separately per row is not mandatory, provided final results and related data remain strictly within permitted scope.

Total counts, facets, suggestions, previews, and page counts can also disclose out-of-scope data. Do not hide row contents while overlooking these aggregate fields.

### 9.2. Batches

A batch containing multiple IDs must check permissions for the relevant items, not just the first ID or the request's tenant.

The application must define its contract: all-or-nothing or partial results. If atomicity is required, pair permission evaluation with appropriate data execution; do not update several objects only to discover later that one object was forbidden.

### 9.3. Exports

Permission to view a page of data does not necessarily include permission to export everything. Exports must evaluate scope, volume, data types, and destination per policy.

Export jobs also need execution-time checks under the chosen grant or delegation model. The resulting file is a separate resource; downloading that file also requires appropriate permission.

### 9.4. Retries and idempotency

Idempotency prevents duplicate side effects; it does not replace authorization.

A repeated request with the same idempotency key must still be bound to the right subject, tenant, and operation. Do not let one user receive another user's sensitive response merely by guessing or reusing a key.

When permissions have changed, returning cached old results or continuing access must follow current policy and the operation's contract. Do not use "already ran last time" as a reason to skip checks on subsequent requests.

## 10. Async, long-lived connections, and direct access links

### 10.1. Queues and background tasks

A message containing `user_id` does not automatically prove the job may act on that user's behalf. Consumers must authenticate the source and check grants or delegations under the chosen model.

The initiator recorded for auditing and the subject holding execution rights may differ. A system job with its own grant must be evaluated as a workload; a job acting under user delegation must respect delegation limits and validity.

A tenant locked or grant expired before the consumer runs must be handled per policy, rather than defaulting to allow because the message was enqueued earlier.

### 10.2. WebSockets and streams

Authenticating on connection open does not automatically authorize every message and subscription over that connection.

Check permissions when subscribing to new resources or channels, when performing actions, and when triggers requiring re-evaluation occur. For server-pushed streams, there must be a mechanism to stop sending when permissions change per revocation requirements.

Checking every single byte is unnecessary. Define the unit of action, re-evaluation points, and acceptable latency so long-lived sessions do not turn into perpetual permissions.

### 10.3. Direct download links

A URL granting object download acts as an access capability under conditions enforced by the storage service. Issuing the URL must be authorized, and download scope appropriately bounded.

Once issued, locking the application session does not guarantee the URL stops working. If early revocation is required, the architecture must use a mechanism supported by the object store or a download gateway capable of checking permissions.

### 10.4. Response caching and request variants

Never let cached responses containing private data be reused across subjects or tenants merely because URLs match.

Metadata-only, `HEAD`, or conditional requests can still disclose resource existence, version, or attributes. They must pass through appropriate policies; do not skip checks merely because full content is not returned.

## 11. Handling missing evidence, errors, and public resources

Default deny means requests without a matching allow basis must not perform protected actions. A missing required field or evaluation error should not become an implicit grant.

Distinguish between:

| Situation | Meaning |
|---|---|
| Invalid credential or authentication requirement unmet | No accepted identity for the flow yet |
| Valid identity without permission | Policy-based denial decision |
| Unable to retrieve attributes or evaluate policy | Operational error or insufficient basis |
| Public resource under an explicit policy | Anonymous callers may perform the published action |

These situations may warrant different responses, yet none may disclose data before permissions are confirmed. Response conventions must also consider resource-existence disclosure.

When the authorization system fails, do not switch to "allow all logged-in users". If a degraded mode exists, it must be pre-designed with trusted policy sources, clear validity, and explicit action scope.

"On every request" does not mean forcing every public page to require a user account. It means public access is itself an explicit decision for that action and resource. Infrastructure endpoints or protocol-helper requests need dedicated policies; never use them as entry points to bypass business action checks.

Additional authentication may be a condition to allow a sensitive action. However, someone whose membership was revoked must not regain permissions merely by completing MFA.

## 12. Request-sequence verification examples

Suppose:

```text
Lan / tenant-an:
    doc-82: readable, not deletable
    doc-99: not readable

Lan / tenant-binh:
    no membership
```

Requests must be handled independently according to their inputs:

| Request or change | Expected result |
|---|---|
| Read doc-82 in tenant An | Return data within permitted scope |
| Read doc-99 using the same session | Deny |
| Delete doc-82 after a successful read | Deny |
| Switch tenant in URL to tenant Binh | Does not use tenant An permissions |
| Send self-declared owner or role in body | Not treated as authorization evidence |
| Call internal endpoint to read doc-99 | Still checks corresponding permissions |
| Batch containing doc-82 and doc-99 | Applies policy to each item and follows batch contract |
| Lan suspended then calls again with unexpired token | Applies revocation mechanism within defined latency |
| PDP fails to respond | Does not automatically open access |
| Repeated request uses another user's idempotency key | Does not return out-of-scope data |
| Subscribe to additional document on WebSocket | Checks permissions for the new subscription |
| Old job runs after tenant is locked | Handled per current state and valid grant |

Auditing is useful when linking subject, caller, tenant, action, resource, decision, and execution outcome. Never log tokens or secrets. Denials also need enough detail to distinguish configuration errors from out-of-scope attempts, within defined retention and access limits.

Authorization on every request keeps access rights tied to specific actions rather than a past login event. This control is effective when covering every side-effect path, using trusted context, and preserving proper scope and validity for reused decisions.
