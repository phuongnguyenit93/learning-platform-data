# Object identifier: controlling object identifiers in the access surface

## 1. Learning objectives

After this lesson, you can:

- Explain the role of object identifiers in APIs and applications.
- Distinguish object identifiers from authentication evidence and access permissions.
- Identify IDOR and Broken Object Level Authorization (BOLA) risks.
- Analyze object access paths via URLs, queries, request bodies, GraphQL, files, and asynchronous jobs.
- Design server-side permission checks based on actor, object, action, and context.
- Apply tenant, ownership, relationship, and property-level access controls.
- Choose appropriate identifiers without relying on unpredictability as an authorization mechanism.
- Build a test matrix and verification evidence for object-level authorization.

## 2. What is an object identifier?

### 2.1. Concept

An object identifier is a value used to reference an object within a system. Objects can include:

- User profiles.
- Orders or transactions.
- Payment accounts.
- Invoices.
- Files or documents.
- Support tickets.
- Medical records or customer records.
- Workspaces, projects, or tenants.
- Reports, exports, or background jobs.

Identifiers can appear in:

- URL paths, e.g., `/orders/12345`.
- Query parameters, e.g., `?accountId=abc`.
- Request bodies, e.g., `orderId` or `ownerId`.
- GraphQL arguments.
- Message queue payloads.
- Webhook events.
- File names or object storage keys.
- References in emails, notifications, or share links.

An identifier helps the system locate the right object. It does not by itself prove that the requester has permission to read, modify, or delete that object.

### 2.2. Identifier formats

| Format | Illustrative example | Characteristics |
|---|---|---|
| Sequential number | `1001`, `1002` | Easy to reference, can be predictable |
| UUID | `6f9619ff-8b86-d011-b42d-00cf4fc964ff` | Non-sequential, convenient for distributed systems |
| Opaque token | `obj_7Kx9...` | Does not directly expose internal structure |
| Natural key | Email, invoice number | Carries business meaning, may disclose information |
| Composite key | Tenant + object ID | Combines scope and identifier |
| Scoped reference | `workspace/project/object` | Represents hierarchical relationships |

Identifier format can affect enumeration, privacy, and operations. However, UUIDs or opaque IDs do not replace server-side permission checks.

### 2.3. Distinguishing identifier, authentication, and authorization

- **Identifier:** Which object is being referenced?
- **Authentication:** Who or which principal sent the request?
- **Authorization:** Is that principal permitted to perform the action on the object in the current context?

For example, user A is logged in and sends a request to `/orders/9001`. The system successfully authenticates user A. Afterward, the service must still verify that order 9001 belongs within the scope A is permitted to access.

### 2.4. IDOR and BOLA

**Insecure Direct Object Reference (IDOR)** occurs when an application uses a client-supplied identifier to access an object without the corresponding permission check.

**Broken Object Level Authorization (BOLA)** is an object-level authorization flaw in APIs: an authenticated user can access out-of-scope objects by changing or supplying a different object identifier.

Both terms often describe the same class of issue. BOLA emphasizes that APIs must verify permissions on every individual object, even when authentication and function-level access are already working.

## 3. Example scenario

### 3.1. Hypothetical backdrop

The company ShopFlow operates a multi-tenant e-commerce application. Each tenant has buyers, support staff, and administrators. The API provides:

- Order API to view and update orders.
- Customer API to manage profiles.
- Invoice API to download invoices.
- File API to access supporting documents.
- Admin API to process refunds.
- Export service to generate reports.
- Notification service sending order tracking links.

Objects are identified by sequential numbers. The API validates tokens and checks that the user is logged in, yet several routes query objects directly by ID without binding tenant or ownership.

### 3.2. Object access flow diagram

~~~mermaid
flowchart TD
    U[Authenticated user] --> API[API gateway]
    API --> AUTH[Identity validation]
    AUTH --> SVC[Application service]
    SVC --> ID[Resolve object identifier]
    ID --> POLICY[Object authorization policy]
    POLICY -->|Allow| DATA[(Object data)]
    POLICY -->|Deny| DENY[Access denied]
    DATA --> RESP[Filtered response]
    RESP --> U
~~~

Permission checks must occur after identifying the actor and object, and before reading or modifying data. For sensitive operations, both action and context—such as tenant, order state, or support relationship—must be evaluated.

### 3.3. Security objectives

- Users access only objects within their permitted scope.
- Tenant A cannot read or modify tenant B's objects.
- Support staff access only records tied to assigned duties.
- Identifiers cannot be used to bypass authorization.
- List, search, export, and download APIs follow the same policy.
- Responses do not disclose the existence or data of unauthorized objects.
- Logs capture sufficient forensic evidence without recording unnecessary sensitive payloads.

## 4. Step 1 — Inventory objects and identifiers

### 4.1. Build an object inventory

| Object type | Identifier | Owner or scope | Sensitive data |
|---|---|---|---|
| Order | `orderId` | `customerId`, `tenantId` | Address, items, payment status |
| Customer | `customerId` | `tenantId` | Name, email, phone number |
| Invoice | `invoiceId` | `orderId`, `tenantId` | Billing and tax information |
| Payment | `paymentId` | `orderId`, `merchantId` | Payment status and reference |
| File | `fileId` / object key | `ownerId`, `tenantId` | Supporting records and documents |
| Export job | `jobId` | `requesterId`, `tenantId` | Aggregated datasets |
| Support ticket | `ticketId` | `assignedTeam`, `tenantId` | Communication contents |
| Workspace | `workspaceId` | `organizationId` | Members and configuration |

The inventory should also record:

- Object type and identifier format.
- Ownership and tenant relationships.
- Supported actions.
- API routes or events referencing the object.
- Data classification.
- Related policies and roles.
- Service owner.
- Testing evidence.

### 4.2. Locate all places accepting identifiers

Inspect:

- Path parameters.
- Query parameters.
- JSON bodies.
- Custom headers.
- GraphQL variables and nested resolvers.
- WebSocket messages.
- Queue messages and scheduled jobs.
- Webhook payloads.
- File names, storage keys, and signed URLs.
- Export/download references.
- Email or notification links.

Do not inspect only object read routes. Update, delete, bulk action, or export endpoints can also accept identifiers.

### 4.3. Classify identifiers by source

| Source | Example | Controls to examine |
|---|---|---|
| Client supplied | `orderId` in request | Authorization and validation |
| Server generated | ID after object creation | Bind owner and tenant from trusted context |
| Token claim | `tenantId` or `subject` | Validate issuer, audience, and claims |
| Relationship derived | `customerId` from order | Verify relationship on the server |
| External reference | Vendor transaction ID | Dedicated mapping and scope |
| Temporary reference | Download token | Expiry, purpose, and binding |

Do not use a client-sent field to determine tenant or owner when the server can derive that relationship from verified identity and data.

## 5. Step 2 — Identify risks and attack paths

### 5.1. Reading objects outside ownership

1. User A logs in validly.
2. The API receives `orderId` from the URL.
3. The service queries the order solely by `orderId`.
4. The service does not verify `customerId` or `tenantId`.
5. The response may contain user B's order data.

The root cause is querying the object without binding it to the actor's permission scope. Checking only for a valid token does not resolve this flaw.

### 5.2. Swapping identifiers in update requests

1. A user has permission to update their own profile.
2. The API accepts `customerId` in the request body.
3. The service uses the client-sent ID to select the object.
4. Authorization checks only a generic role such as `authenticated-user`.
5. The request can modify another person's profile.

The actor must be derived from the security context and permissions verified against the object resolved from server-side data.

### 5.3. Accessing nested objects

An endpoint may have the form `/accounts/{accountId}/invoices/{invoiceId}`. Checking `accountId` without verifying that `invoiceId` belongs to that account can introduce a relationship authorization flaw.

Both conditions must be verified:

- The actor is permitted to access the account.
- The invoice is linked to that account and the action is allowed.

### 5.4. BOLA in list and search APIs

A list endpoint can return cross-tenant data if tenant filters are client-controlled or queries lack principal scoping. Checking permissions on detail endpoints while omitting list/search can still expose many objects.

### 5.5. Files and object storage

A file ID may point to an object storage key. If an API only checks that the file ID exists and then generates a signed URL, a user can download someone else's documents.

Authorization must occur before issuing a signed URL, restricting method, resource, duration, and relevant attributes.

### 5.6. Asynchronous jobs and exports

1. A user creates an export job with a list of object IDs.
2. The API authenticates the user but does not check each individual object.
3. The queue receives a payload containing the IDs.
4. A worker executes under a broadly privileged service identity.
5. The export file may contain data outside the requester's scope.

Authorization must be enforced both at job creation time and inside the worker when processing data. Never treat a message queue as an absolute trust zone.

## 6. Step 3 — Design object-level authorization

### 6.1. Decisions based on actor, action, object, and context

An authorization decision should evaluate:

- **Actor:** user, service identity, or support operator.
- **Action:** read, create, update, delete, approve, export, or share.
- **Object:** specific record and object type.
- **Context:** tenant, ownership, relationship, state, time, purpose, and device or session if needed.

Examples:

| Actor | Action | Object | Condition |
|---|---|---|---|
| Customer A | Read | Order 100 | Order belongs to customer A and tenant A |
| Customer A | Update address | Order 100 | Order belongs to customer A and address changes are still allowed |
| Customer A | Refund | Order 100 | Not permitted for regular role |
| Support agent | Read | Order 100 | Ticket is assigned and agent belongs to matching tenant |
| Tenant admin | Export | Orders | Only admin's tenant, per export policy |
| System worker | Process | Export job | Job has valid requester, scope, and policy |

### 6.2. Verifying ownership and tenant

An object may have multiple relationships:

- Direct owner.
- Tenant or organization.
- Parent resource.
- Assigned team.
- Delegated access.
- Shared workspace.
- Temporary access grant.

Do not assume the owner is always the object's creator. Permissions can change based on business state or approved relationships.

### 6.3. RBAC, ABAC, and relationship-based access

- **RBAC:** roles define groups of performable actions.
- **ABAC:** policies evaluate attributes of the actor, object, and context.
- **Relationship-based access:** permissions depend on relationships between actor and object such as owner, member, assignee, or collaborator.

In practice, these are often combined. A support role specifies which object types an agent can view; relationship policies determine whether the agent may view a particular ticket; contextual policies restrict by tenant and state.

### 6.4. Deny by default

- Object not found: deny.
- Tenant cannot be determined: deny.
- Invalid relationship: deny.
- Policy engine error: preserve safe behavior by design.
- Invalid or expired claims: deny.
- Undeclared action: deny.

Never fall back to broad permissions when the authorization service or ownership data is unavailable.

## 7. Step 4 — Resolve objects safely

### 7.1. Derive actor from security context

The actor must come from an authenticated and validated identity. Never trust client-sent `userId`, `role`, or `tenantId` as a substitute for the security context.

### 7.2. Scope queries to the actor

Conceptual example:

~~~sql
SELECT order_id, status, total_amount
FROM orders
WHERE order_id = :requested_order_id
  AND tenant_id = :authenticated_tenant_id
  AND customer_id = :authenticated_customer_id;
~~~

This query illustrates binding the object to the authenticated tenant and customer. The service must handle empty results per policy and avoid using client-sent IDs as proof of permission.

### 7.3. Verify nested relationships

For an invoice belonging to an order:

~~~sql
SELECT i.invoice_id, i.status, i.document_key
FROM invoices i
JOIN orders o ON o.order_id = i.order_id
WHERE i.invoice_id = :invoice_id
  AND o.order_id = :order_id
  AND o.tenant_id = :authenticated_tenant_id
  AND o.customer_id = :authenticated_customer_id;
~~~

The goal is to verify relationships among objects within the same verifiable query or policy.

### 7.4. Avoid query-then-forget-to-check

Risky pattern:

1. Fetch object by ID.
2. Return or update object immediately.
3. Skip ownership and relationship checks.

Safe pattern:

1. Validate request and actor.
2. Resolve object within permitted scope.
3. Evaluate action and context.
4. Execute operation.
5. Return response filtered by permissions.
6. Record appropriate audit logs.

## 8. Step 5 — Apply consistently across all operations

### 8.1. Read and detail

Verify permissions before returning any field. If certain sensitive fields require separate permissions, apply property-level authorization or response projections.

### 8.2. Update

- Verify permissions on the existing object.
- Check the specific action.
- Allow updates only to allowlisted fields.
- Reject arbitrary `ownerId` or `tenantId` from the client.
- Validate state transitions.
- Record audit logs for sensitive changes.

### 8.3. Delete

- Verify the actor has permission to delete the object.
- Consider retention, legal hold, and dependent relationships.
- Check deletions of child objects.
- Audit and handle cascades according to policy.

### 8.4. Create

- Bind owner and tenant from trusted context.
- Verify permission to create within the parent resource.
- Disallow clients from assigning another owner unless using a delegated workflow.
- Record actor and creation source.

### 8.5. List, search, and bulk operations

- Apply tenant scope at the query level.
- Restrict filter and sort fields.
- Check each object in bulk operations or use provably scoped queries.
- Restrict exports by permissions and data scope.
- Ensure counts or pagination metadata do not leak out-of-scope objects.

## 9. Step 6 — Hard-to-guess identifiers and opaque references

### 9.1. How do random identifiers help?

UUIDs or opaque IDs can reduce simple enumeration and avoid exposing sequential record counts. They help with distributed generation, collision avoidance, and reducing structural leakage.

However:

- Identifiers can leak through logs, URLs, referrers, or notifications.
- Users may obtain identifiers from another source.
- Tokens or links may be shared.
- An authorization bug still permits access if the ID is valid.

Therefore, hard-to-guess identifiers are only a layer to hinder guessing, not authorization.

### 9.2. Natural keys and sensitive data

Avoid using email addresses, phone numbers, or personal data as public identifiers unnecessarily. Natural keys can change, collide, or disclose data.

### 9.3. Composite and scoped identifiers

An API may represent objects under a parent:

- `/tenants/{tenantId}/orders/{orderId}`
- `/workspaces/{workspaceId}/documents/{documentId}`

This structure expresses relationships, yet the service must still verify that the object actually belongs to the parent and that the actor has permission on both.

## 10. Step 7 — Special API surfaces

### 10.1. GraphQL

- Check authorization in resolvers or the service layer.
- Do not protect only the root query.
- Inspect nested resolvers and relationships.
- Apply depth, complexity, and batch limits.
- Ensure DataLoader caches do not mix data across principals or tenants.
- Check mutations and subscriptions.

### 10.2. WebSocket and realtime

Once a connection is authenticated, each subscription or message still needs appropriate object scoping. Do not assume a single authentication step grants access to every channel.

### 10.3. Webhooks and events

- Verify signature and sender source.
- Check tenant and object relationships.
- Prevent replay with an appropriate mechanism.
- Do not trust an object ID merely because it sits in a signed payload if the event does not belong to an authorized integration.

### 10.4. Signed URLs and download tokens

- Generate URLs only after authorization.
- Bind resource, method, and duration.
- Do not grant permissions broader than the required action.
- Include revocation mechanisms or time limits.
- Do not write URLs containing bearer tokens into public logs.
- Verify object keys cannot be arbitrarily substituted.

### 10.5. Caching and search indexes

Cache keys must include the appropriate permission scope or tenant. If responses are cached by object ID without considering principal or policy, data can be served to someone else. Search indexes must also filter by tenant and permissions at query time.

## 11. Step 8 — Property-level authorization and mass assignment

Object-level authorization decides whether an actor can access an object. Property-level authorization decides which fields an actor can view or modify.

For example, a customer can view order status but must not modify:

- `tenantId`.
- `customerId`.
- `paymentStatus`.
- `refundApprovedBy`.
- `internalRiskScore`.

Required controls:

- Role-specific response DTOs or projections.
- Allowlists for updatable fields.
- State transition validation.
- Never bind entire request bodies directly into persistence models.
- Test sensitive and internal fields.

## 12. Step 9 — Testing object authorization

### 12.1. Test matrix

| Actor | Object scope | Action | Expected result |
|---|---|---|---|
| Customer A | A's Order | Read | Allow |
| Customer A | B's Order (same tenant) | Read | Deny |
| Customer A | Other tenant's Order | Read | Deny |
| Customer A | A's Order | Update permitted field | Allow |
| Customer A | A's Order | Update `paymentStatus` | Deny |
| Support agent | Assigned ticket | Read | Allow |
| Support agent | Unassigned ticket | Read | Deny |
| Tenant admin A | Tenant A export | Export | Allow per policy |
| Tenant admin A | Tenant B export | Export | Deny |
| Anonymous | Any private object | Read | Deny |

### 12.2. Negative tests

For each endpoint, test:

- Valid ID belonging to another actor.
- ID belonging to another tenant.
- Valid parent ID with a child ID not belonging to that parent.
- Non-existent ID.
- ID modified between request and processing under concurrency.
- Deleted object or transferred ownership.
- Action valid on the object type, but invalid in its current state.
- Bulk requests containing a mix of permitted and unauthorized objects.

### 12.3. Avoiding leaks through responses

Depending on policy, return 403 or 404 for unauthorized objects. What matters is returning no unnecessary content, metadata, or existence signals. Handling must be consistent to avoid side channels via status, body, timing, or counts.

### 12.4. Layered testing

- Unit tests for policy functions.
- Service tests for ownership and relationships.
- API integration tests for request paths/queries/bodies.
- Multi-tenant tests for data isolation.
- Regression tests for previously discovered flaws.
- Query and cache scope reviews.

## 13. Step 10 — Monitoring and auditing

### 13.1. Events to record

- Authenticated actor and tenant.
- Object type and identifier in policy-compliant format.
- Action.
- Allow or deny outcome.
- Applied policy or rule.
- Correlation ID and timestamp.
- Source service and route.

Do not record full payloads or personal data unnecessarily. Identifiers in logs can also be sensitive data; apply masking or access controls where appropriate.

### 13.2. Anomaly indicators

- One principal accessing many unrelated objects.
- Sequential requests probing identifiers.
- Abnormal spikes in denial rates.
- One tenant accessing another tenant's objects.
- Export jobs with unusually large scopes.
- Signed URLs generated at abnormal frequencies.
- Ownership or tenant mapping changes outside standard workflows.

Alerts need context to avoid misclassifying legitimate activities such as batch processing or support investigations.

## 14. Case study: fixing BOLA in ShopFlow

### 14.1. Current state

The Order API has a route `GET /orders/{orderId}`. The service verifies JWTs but queries the database solely by `orderId`. An update endpoint accepts `customerId` from the request body. The Invoice API accepts both `orderId` and `invoiceId` without checking the relationship between them.

### 14.2. Root cause analysis

- Authentication is performed, but object authorization is missing.
- Queries lack tenant and owner scoping.
- Clients are permitted to supply owner-identifying attributes.
- Parent-child relationships are not verified.
- Tests cover only authorized users and their valid objects.

### 14.3. Remediation design

- Derive subject and tenant from the validated identity context.
- Resolve orders within the customer's or support relationship's scope.
- Reject `customerId` for determining the actor.
- Verify the invoice belongs to the order and tenant.
- Apply property allowlists for updates.
- Scope list, search, and export operations by tenant.
- Check permissions before generating signed URLs.
- Add cross-user and cross-tenant negative tests.

### 14.4. Acceptance matrix

| Check | Result |
|---|---|
| Customer A reads A's order | Allow |
| Customer A reads B's order | Deny |
| Customer A modifies `customerId` in body | Owner unchanged |
| Customer A updates `paymentStatus` | Deny |
| Invoice not belonging to requested order | Deny |
| Export containing another tenant's object | Deny |
| Signed URL for unauthorized file | Not issued |
| List and search | Returns only in-scope objects |
| Audit | Records actor, object, action, and decision |

### 14.5. Remaining risks

Legacy services may still query directly by ID. Caches, export workers, and notification links may use policies different from the main API. Expand inventory and regression tests to cover secondary access paths.

## 15. Object identifier control checklist

- [ ] Object types and identifiers are inventoried.
- [ ] Ownership, tenant, and parent-child relationships are identified.
- [ ] Identifiers are located across paths, queries, bodies, GraphQL, events, and files.
- [ ] Identifiers are not treated as authorization proof.
- [ ] Actor is derived from verified identity.
- [ ] Objects are resolved within permitted scope.
- [ ] Action and context are verified.
- [ ] List, search, export, download, and bulk actions enforce the same policy.
- [ ] Updates use field allowlists and validate state transitions.
- [ ] Signed URLs restrict resource, method, and expiry.
- [ ] Caches and search indexes respect tenant boundaries.
- [ ] GraphQL nested resolvers and subscriptions are protected.
- [ ] Cross-user, cross-tenant, and parent-child negative tests exist.
- [ ] Audits record actor, object, action, and decision.
- [ ] Responses do not leak out-of-policy data or existence signals.

## 16. Self-check exercises

**Exercise 1 — Sequential identifiers**

An API uses sequential `orderId`s. Analyze the risks of this identification approach and explain why switching to UUIDs is insufficient to fix BOLA.

Hint: sequential identifiers aid enumeration, but the core flaw is missing object authorization. UUIDs reduce guessability yet can still leak and still require permission checks.

**Exercise 2 — Parent and child**

An endpoint accepts `accountId` and `invoiceId`. Identify the conditions that must be verified before returning the invoice.

Hint: actor is permitted to access the account; invoice genuinely belongs to the account; tenant is valid; read action is allowed; response contains only appropriate fields.

**Exercise 3 — Bulk export**

An export job receives a list of 500 object IDs. Design authorization checks at both the API and the worker.

Hint: validate each object or use a provably scoped query; bind requester and tenant to the job; the worker re-verifies permissions and records audit logs; the export file has an access policy and expiry.

**Exercise 4 — Cache**

An API caches responses by `objectId`. Identify the risk when two different users hold different permissions on the same object.

Hint: cache keys and cache policies must consider tenant/principal or policy scope; verify authorization before serving cached entries; never use caches to bypass policy.

## 17. Conclusion

Object identifiers allow applications to reference the right data, yet access permissions must be decided from a verified actor, action, object, and context. BOLA flaws commonly arise when services query by ID without ownership, tenant, or relationship checks. Controls must be applied consistently across detail, list, update, delete, export, file, GraphQL, event, and background job flows. Hard-to-guess identifiers can hinder enumeration but do not replace authorization. Inventories, negative tests, auditing, and query reviews help demonstrate that every access path respects data boundaries and user permissions.
