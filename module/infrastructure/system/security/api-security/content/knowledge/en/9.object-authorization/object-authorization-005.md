# Sequential IDs Are Not a Security Mechanism

Many APIs use auto-incrementing IDs to identify records, such as `/api/invoices/1001`, `/api/invoices/1002`, or `/api/users/501`. Sequential IDs are convenient for databases, logs, and resource referencing. However, if a system relies on users struggling to guess the next ID to protect data, the endpoint can be exploited by probing adjacent IDs.

An ID is how you identify **which object** is being requested. Authorization is the decision of **whether the caller is allowed to perform a given action on that object**. These two concerns must be designed separately. An unpredictable ID can reduce resource discovery, but it does not prove access permission. Conversely, sequential IDs do not inherently create vulnerabilities if every endpoint properly checks object-level permissions.

In API Security, authorization must be designed per endpoint, per object, and per business flow. Auto-incrementing IDs, UUIDs, slugs, or hard-to-guess strings must never be treated as proof that the caller owns the resource.

## 1. Why Are Sequential IDs Easy to Enumerate?

Suppose an invoicing system provides these endpoints:

```http
GET /api/invoices/1001
GET /api/invoices/1002
GET /api/invoices/1003
```

A valid user can see ID `1002` in a URL or response. If the API does not check permissions on each invoice, they can swap the ID to `1001` or `1003` to try reading other people's invoices. A script can automatically send thousands of requests and harvest existing records.

Probing IDs in this way is commonly called *enumeration*. An attacker can exploit it to:

- Read profiles, invoices, orders, or files belonging to other users.
- Modify, delete, cancel, or approve objects outside their assigned scope.
- Estimate record counts, growth rates, or business activity.
- Locate high-value objects, such as large invoices, administrator accounts, or newly created documents.
- Combine discovered IDs with other endpoints to expand access scope.

Sequential IDs can also disclose creation order or data volume. This is an inference and data-harvesting risk; the actual impact depends on the data and the endpoint's permissions.

## 2. Enumeration Does Not Equal Authorization Failure

Using sequential IDs does not automatically make an API vulnerable. The problem arises when the server returns or modifies an object that the caller is not permitted to access.

| Scenario | Assessment |
|---|---|
| Sequential ID, endpoint verifies owner/tenant before returning data | Can be secure; the ID is guessable, yet permissions are still enforced |
| Random ID, endpoint only checks that the user is logged in | Still vulnerable to BOLA if a user uses a leaked ID to access someone else's object |
| Sequential ID, endpoint skips object-level permission checks | Risk of enumeration leading to Broken Object Level Authorization (BOLA) |
| UUID or opaque ID, endpoint verifies object and tenant permissions | Two layers of risk reduction: unpredictable IDs plus proper authorization |

*Broken Object Level Authorization* (BOLA), often associated with *Insecure Direct Object Reference* (IDOR), occurs when an API fails to enforce permissions on the object referenced by the caller. Swapping an ID in the path, query, body, or headers can expose this flaw.

Therefore, never conclude that changing `1002` to a UUID fixes BOLA. If a user can obtain the UUID from a link, response, log, email, or another endpoint, they can still submit that UUID. The server must still verify access rights.

## 3. An ID Is an Identifier, Not a Credential

A credential proves identity or granted authority. An ordinary ID merely helps locate an object. Never design a system around the rule "knowing the ID grants access."

For example, `invoiceId` might appear in a URL emailed to a customer. That does not mean everyone who receives the URL has permission to view the invoice. When a user opens the link, the server still needs to authenticate their identity or verify a deliberate, scoped, and revocable sharing mechanism.

Do not rely on the following values as sole proof of permission:

- IDs in path, query parameters, or request bodies.
- Client-sent `ownerId`, `userId`, or `tenantId`.
- UUIDs, ULIDs, Snowflake IDs, slugs, or long reference codes.
- IDs hidden in the UI or sent only by the official client application.
- Hard-to-guess URLs lacking appropriate authentication/authorization mechanisms.

If a product needs link-based resource sharing, issue a dedicated *share token* with high entropy, explicit scope, expiration, revocation capability, and action limits. A share token is an explicitly designed capability credential; it is distinct from the object's ID. Never reuse a database primary key as a share token.

## 4. Checking Permissions by Actor, Action, and Object

Every object-access request should be evaluated against at least these factors:

| Factor | Question | Example |
|---|---|---|
| Actor | Who is calling? | Authenticated principal with subject `user-123` |
| Action | What does the caller want to do? | Read, edit, delete, download, cancel, or approve |
| Object | Which object is affected? | The invoice whose ID is in the path |
| Scope/context | Within what boundary does permission apply? | Owner, tenant, delegated relationship, or assigned group |
| Business state | Does the current state allow the action? | An issued invoice may no longer be editable |

For example, the `invoices:read` permission only indicates the caller may invoke the invoice-reading function. It does not say the caller may read every invoice. The system must combine functional permissions with object relationships:

```text
Allow read when:
  principal is authenticated
  AND principal has invoices:read permission
  AND invoice belongs to an allowed tenant
  AND principal is the owner or holds a valid access relationship
```

For write operations, add property-level permissions and business conditions. A buyer may be allowed to change the shipping address, but must not edit `totalAmount`, `paidAt`, or `paymentStatus`.

## 5. Scoping Queries Directly to the Permitted Boundary

An effective implementation pushes permission conditions into the data query. Example endpoint for reading a customer's invoice:

```java
@RestController
@RequestMapping("/api/invoices")
@RequiredArgsConstructor
class InvoiceController {
    private final InvoiceService invoiceService;
    private final IdentityMapper identityMapper;

    @GetMapping("/{invoiceId}")
    @PreAuthorize("hasAuthority('SCOPE_invoices:read')")
    InvoiceResponse getInvoice(
            @PathVariable UUID invoiceId,
            @AuthenticationPrincipal Jwt jwt) {
        UUID customerId = identityMapper.customerId(jwt);
        return invoiceService.getForCustomer(invoiceId, customerId);
    }
}
```

The service queries only invoices belonging to the customer derived from the principal:

```java
@Service
@RequiredArgsConstructor
class InvoiceService {
    private final InvoiceRepository invoiceRepository;
    private final InvoiceMapper invoiceMapper;

    @Transactional(readOnly = true)
    InvoiceResponse getForCustomer(UUID invoiceId, UUID customerId) {
        Invoice invoice = invoiceRepository
                .findByIdAndCustomerId(invoiceId, customerId)
                .orElseThrow(InvoiceNotFoundException::new);

        return invoiceMapper.toResponse(invoice);
    }
}
```

The repository can define:

```java
Optional<Invoice> findByIdAndCustomerId(UUID id, UUID customerId);
```

`customerId` must be mapped from the verified identity or a trusted account relationship. Never take a `customerId` sent in the request and use it as the query scope. If the system supports employees, representatives, or shared access, express those relationships in the policy/query rather than arbitrarily removing the owner condition.

Querying by both `id` and owner prevents accidentally loading an object before checking permissions. An alternative is querying the object by ID and then calling an authorization service before returning data; that can still be safe provided no code path reads or returns data prior to the check. What matters is that every access path applies the same policy.

## 6. Controlling Tenants and Delegated Relationships

In multi-tenant systems, a single owner check may be insufficient. An object may belong to tenant A, while a caller has permission to manage multiple tenants or holds delegated authority within a defined scope.

For example, an invoice access condition might be:

```sql
SELECT i.*
FROM invoice i
WHERE i.public_id = :invoice_id
  AND i.tenant_id = :tenant_id
  AND (
      i.customer_id = :subject_id
      OR EXISTS (
          SELECT 1
          FROM invoice_access_grant g
          WHERE g.invoice_id = i.id
            AND g.subject_id = :subject_id
            AND g.permission = 'READ'
            AND g.revoked_at IS NULL
            AND g.expires_at > CURRENT_TIMESTAMP
      )
  );
```

This is an illustrative example; actual policies may differ. `tenant_id` and `subject_id` must come from the verified principal/context or be derived server-side from trusted relationships. Never allow clients to change `tenant_id` in the body to switch access scopes.

When delegated permissions exist, check at minimum:

- Does the grant apply to the exact object and exact tenant?
- Does the grant authorize the exact action, or only reading without modifying?
- Has the grant expired or been revoked?
- Does the grantor still hold permission to share the object?
- Is the permission allowed to be re-delegated to others?

Never assume administrator privileges in one tenant apply to another tenant. Cross-tenant permissions must be explicitly modeled and audited.

## 7. What Good Are UUIDs and Opaque IDs?

Random or opaque IDs make guessing the next object harder. They can reduce automated enumeration and avoid leaking record creation order. This is a defense-in-depth layer, not authorization.

| Identifier Type | Characteristics | Security Notes |
|---|---|---|
| Auto-incrementing integer | Easy to index, readable, and predictable | Never rely on unpredictability to protect data |
| UUID v4 | Large random component, does not reveal creation time order | Still requires permission checks; exposed UUIDs can still be used to call APIs |
| UUID v7 | Includes time component enabling sorting by creation time | Do not treat the whole value as secret unpredictability; timestamps can leak order/timing |
| ULID | Time-ordered with a random component | Creation time can be inferred; do not use as a credential |
| Snowflake-style ID | Usually encodes timestamp and worker/sequence info | Can expose operational info and is partially predictable |
| Opaque random ID | Random string carrying no business meaning | Reduces guessability, yet still requires authorization and leak management |

If you want public IDs to be hard to guess, generate them with a cryptographically secure random generator with sufficient entropy (e.g., at least 128 random bits), encode in a URL-safe format, and do not reuse them. Never generate IDs using timestamps, a counter plus a static salt, or an insecure `Random`.

A common design uses an internal primary key for the database and a separate public ID for the API:

```text
Database:
  id = 84721                 (internal primary key)
  public_id = "r8K...xQ"     (opaque external reference)

API:
  GET /api/invoices/r8K...xQ
```

Separating internal IDs from public IDs avoids exposing database structure, supports storage model changes, and reduces resource guessing. Still, a public ID remains just an identifier; queries must be scoped to the caller's permissions.

## 8. Do Not Let Secondary Endpoints Break Authorization

An API might check permissions on a detail endpoint while missing checks on other endpoints. Attackers frequently look for bypasses through lists, search, file downloads, bulk operations, or nested endpoints.

### Lists and Search

`GET /api/invoices` must apply tenant/owner filters on the server before pagination and total calculations. Never return the full list and filter in client-side JavaScript. Total record counts, facets, autocomplete, and exports can also disclose out-of-scope objects.

### Downloads and Attachments

`GET /api/invoices/{id}/pdf` must verify permissions on both the invoice and the associated file. Never assume knowing a storage path or object key is sufficient authorization to download. *Pre-signed URLs* must have narrow scope, short lifetimes, and read/write permissions limited to the exact object.

### Nested Objects

For `GET /api/orders/{orderId}/items/{itemId}`, the server must verify that the item actually belongs to the specified order and the caller has permission on that order. Do not check only whether `itemId` exists. Relationship conditions should be enforced in the query or service.

### Batch and Bulk Operations

For `POST /api/invoices/bulk-export` accepting a list of IDs, permissions must be checked on each object. An unauthorized ID must never cause the server to silently export that object's data. The contract must specify all-or-nothing or partial results, and responses must not reveal sensitive details about out-of-scope objects.

### Webhooks, Events, and Background Jobs

When processing asynchronous tasks, store the actor, tenant, permissions, and purpose verified at job creation time. Workers must check that permissions remain valid if business rules require it, or use a service identity with clearly bounded permissions. Never trust an ID in a message merely because it came from an internal queue.

## 9. Status Codes and Avoiding Object Existence Disclosure

When a caller accesses an unauthorized object, the API must choose how to respond in accordance with product policy:

- `403 Forbidden`: the caller is authenticated but lacks permission on the resource. This is semantically clear, though it can disclose that the object exists.
- `404 Not Found`: can be used uniformly for non-existent objects and objects outside the caller's scope to limit existence probing.
- `401 Unauthorized`: used when authentication info is missing or invalid, per the API's authentication rules.

No single status code fits every product. What matters is that responses do not leak sensitive data and do not create easily exploitable differences between an existing-but-forbidden ID and a non-existent ID if policy requires concealment.

Beyond status codes, evaluate:

- Do the response body and error code reveal whether the object exists?
- Does response time differ significantly between the two cases?
- Do pagination totals, headers, caches, or redirects leak information?
- Are logs returned via support or debug endpoints?

Do not try to make every response have strictly identical timing by adding arbitrary delays; that can introduce performance problems. Eliminate unnecessary discrepancies and ensure access policies are enforced before returning any information.

## 10. Rate Limiting and Detecting ID Enumeration

Authorization prevents unauthorized access; rate limiting and monitoring curb automation, detect anomalous behavior, and protect resources. You can monitor for:

- One principal attempting to access many distinct object IDs in a short time.
- Many consecutive denied requests following an incremental pattern.
- One client/API key querying multiple unrelated tenants or owners.
- Sudden spikes in `403`, `404`, or object lookup errors.
- Requests scanning multiple endpoints with the same ID range.
- Unusual download or export volume, size, or timing.

Rate limits can be applied per principal, client, tenant, IP, and operation type. Sensitive operations like exports, document downloads, or expensive search queries need dedicated quotas. IP addresses are not unique user identifiers because many users may share NAT and attackers can rotate IPs; combine multiple signals to avoid blocking legitimate users.

Logs should record the authenticated principal, action, suitably formatted object reference, allow/deny decision, tenant context, correlation ID, and internal policy reason. Never log tokens, full personal data, or invoice contents just to investigate enumeration.

## 11. Caches Must Not Bypass Object Permissions

An endpoint with proper authorization on the first request can still leak data if a cache keys responses solely by URL and shares them across users. For instance, cache key `/api/invoices/1002` can return user A's data to user B if the cache does not separate security contexts.

For private data:

- Enforce authorization before serving cached data, or partition caches by principal/tenant and applicable policy.
- Never use public caches for responses that depend on the caller's identity or permissions.
- Set appropriate cache headers; sensitive responses may use `Cache-Control: private` or `no-store` as required.
- When sharing permissions or owner state change, invalidate corresponding cache entries.
- Never treat an unpredictable cache key as data protection.

CDNs, reverse proxies, application caches, and client caches must all be reviewed. Tests must simulate two different principals accessing the same URL to verify there is no cross-leakage.

## 12. Testing Object Authorization with Sequential and Random IDs

Tests must prove permissions are enforced regardless of ID style. Prepare at least two users A and B, two tenants if the system is multi-tenant, and objects belonging to each scope.

| Scenario | Outcome to Verify |
|---|---|
| A reads A's object | Allowed if actor has function permission and valid state |
| A swaps sequential ID to B's object | Cannot read B's data |
| A uses B's known UUID/public ID | Still denied; unpredictability is not treated as permission |
| A sends B's `ownerId` or `tenantId` in body | Cannot transfer ownership or tenant scope |
| A modifies B's object with PUT/PATCH/DELETE | No data modifications or side effects |
| A accesses files/exports of object B | Cannot download content or generate unauthorized download links |
| A sends a batch with A's and B's IDs | Follows all-or-nothing or partial policy; does not leak object B |
| A accesses child ID not belonging to parent ID | Request denied by object relationship check |
| A searches or paginates | Results and totals include only objects within A's scope |
| Shared permission expires or is revoked | Access denied once policy takes effect |
| Shared URL cache between A and B | A's response is never served to B |
| Non-existent ID vs unauthorized ID | Responses adhere to anti-enumeration policy |

Tests must verify responses, database state, events, notifications, and downstream calls. A request that returns `404` while still emitting an event cancelling someone else's object is a severe authorization bug.

Have automated tests for all related methods and endpoints, not just detail `GET` endpoints. When adding a new endpoint, reuse the actor/object test matrix so secondary access paths are not missed.

## 13. ID and Object Authorization Design Checklist

- [ ] IDs are used strictly to identify objects, never as proof of permission.
- [ ] Every read, write, delete, export, or bulk endpoint checks permissions on the object.
- [ ] Actor, action, object, tenant, and business conditions are clearly defined.
- [ ] Identity and tenant context come from the security context or trusted sources, never trusting client-declared values.
- [ ] Queries are scoped by owner/tenant/ACL or the corresponding policy.
- [ ] UUIDs/opaque IDs are treated strictly as an additional anti-enumeration layer.
- [ ] If share links exist, share tokens are separate credentials with scope, expiration, and revocation.
- [ ] List, search, child resource, file, batch, export, and background job endpoints enforce the same policy.
- [ ] Status codes, responses, pagination, caches, and timing do not disclose information beyond policy.
- [ ] Rate limiting and monitoring for ID enumeration are in place.
- [ ] Cross-user/cross-tenant tests cover both sequential IDs and random IDs.
- [ ] Logs capture sufficient allow/deny events without exposing tokens or sensitive data.

## Conclusion

Sequential IDs help identify records, not control access. Replacing sequential IDs with UUIDs or opaque IDs can reduce enumeration, yet does not stop users from accessing objects whose IDs have leaked if the server lacks authorization. APIs must check permissions by actor, action, object, tenant, and business state across every read/write path, including lists, files, batches, and background jobs. When IDs serve purely as identifiers and policies are enforced on the server, the system does not depend on whether an attacker can guess resource codes.
