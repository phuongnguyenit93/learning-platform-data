# Untrusted client

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Data Flows and Trust** chapter. It focuses on how to design applications when browsers, mobile apps, IoT devices, or partner systems send data to an API. This is part of identifying and reducing the attack surface: recognizing entry points, data flows, and trust boundaries to protect assets, identities, and critical operations.

## 1. Why Must Clients Be Treated as Untrusted?

A client is a component running on a device or environment outside the server's direct control. Users can open developer tools, modify JavaScript, alter data in memory, call APIs from another program, replay requests, or use a tampered client. Mobile apps can also be reverse-engineered, hooked, or run on compromised devices. A partner integration may send malformed, outdated, or intentionally over-privileged requests.

Therefore, all data and assertions originating from a client must be verified server-side. This includes:

- Self-asserted identities in requests, such as `userId`, `accountId`, or role names.
- Resource ownership, tenant, group, and access scope.
- Prices, balances, discounts, limits, payment statuses, and business values.
- UI states such as disabled buttons, hidden fields, or completed workflow steps.
- Input data, uploaded files, headers, query parameters, and request contents.

Hiding a button in the UI only improves user experience. It does not prevent a user from calling the corresponding endpoint. Validating data in JavaScript can provide early feedback, but it does not replace API-side validation. HTTPS protects data in transit; it does not prove the sending device is secure or that request contents are legitimate.

## 2. Identifying Trust Boundaries in the Data Flow

Mark the boundary where data leaves the client and enters organization-controlled systems. An API gateway, WAF, or reverse proxy can filter some requests, but each service must still authenticate identity, authorize access, and validate data before executing business logic.

```mermaid
flowchart LR
    subgraph U[Untrusted domain]
        C[Browser / Mobile / IoT / Partner]
    end
    subgraph S[Managed system domain]
        G[Gateway / WAF]
        A[API: authentication and input validation]
        Z[Resource-level authorization]
        B[Business service]
        D[(Database)]
        G --> A --> Z --> B --> D
    end
    C -->|HTTPS request: untrusted data| G
    D -->|Controlled result| B
```

When diagramming, record at least the data source, destination, protocol, data type, identity used, required permissions, and checks at each boundary. Never mark an entire request as safe simply because it passed through a gateway or came from an official app. An attacker can invoke the exact same API without running the official UI.

## 3. Common Attack Patterns

| Attack Pattern | How It Is Exploited | Required Server-Side Controls |
|---|---|---|
| Identity spoofing or tampering | Altering `userId`, `role`, or `tenantId` in body/headers | Derive principal from verified credentials; ignore self-asserted identity |
| Direct resource access (IDOR) | Changing IDs in URLs to read or modify others' data | Enforce authorization per object and per operation |
| Business value tampering | Sending a price of 0, inflating discounts, or setting arbitrary balances | Compute prices, limits, and states from authoritative server-side data |
| Mass assignment | Submitting extra fields such as `isAdmin`, `ownerId`, or `approved` | Use schemas/DTOs explicitly allowlisting updatable fields |
| Request replay | Resending payment, transfer, or order-creation requests | Use idempotency keys, nonces, or business-appropriate replay protection |
| Injection and malformed data | Injecting payloads into filters, queries, filenames, or text fields | Validate schemas, canonicalize data, use parameterized queries, and encode output by context |
| Resource abuse | Sending high-rate requests, oversized payloads, or expensive operations | Apply rate limits, size limits, timeouts, quotas, and cost controls |
| Session or token theft | Extracting tokens from devices, logs, memory, or weak storage | Use short-lived tokens, proper revocation/rotation, and secure secret storage |

Controls must match the specific data flow. For example, replay protection is critical for transaction-creating operations; size limits and content checks are critical for file-upload endpoints.

## 4. Secure Design Principles

### The Server Is the Authoritative Decision Maker

The server must identify the user from a verified access token or session. Never take `userId`, roles, or permissions from the request body to decide who the caller is. When updating a resource, the server retrieves ownership and current state from a trusted data store.

Values affecting money, privileges, or state must be calculated or verified server-side. For example, when creating an order, the client sends only product IDs and quantities; the server looks up current prices, applies promotion rules, checks inventory, and computes the total. A client-sent total may be used for display or cross-checking, but never as the payment authority.

### Authenticate Every Request and Restrict Permissions

For every protected request, verify credential signatures or validity, issuer, audience, expiration, and related claims. After authentication, apply authorization on a default-deny basis. Verify permissions on the exact resource, tenant, and action; successfully logging in does not grant access to every object.

For instance, the `order:read` permission does not automatically grant `order:cancel`. Nor may a user in tenant A access an order in tenant B merely by guessing its ID. Perform permission checks in the service layer or filter queries by principal rather than relying on UI checks.

### Validate Inputs Using Allowlists

Define a schema for each endpoint: allowed fields, data types, lengths, value ranges, formats, and cross-field relationships. Reject unsupported fields on sensitive operations. Canonicalize data before comparison or processing, while avoiding canonicalization that alters business meaning. Use parameterized queries and context-appropriate output encoding to mitigate injection and XSS.

### Protect Sessions, Tokens, and Sensitive Operations

Never embed shared secrets or high-privilege credentials in client code. For web apps, session cookies should carry appropriate attributes such as `HttpOnly`, `Secure`, and `SameSite`; if cookies are automatically sent with requests, evaluate and implement CSRF defenses. For mobile apps, prefer OS secure storage and limit credential lifetimes. Never log tokens, passwords, or sensitive data.

For operations with financial impact or irreversible effects, consider re-authentication, step-up authentication, rate limiting, and duplicate-submission protection. Idempotency keys must be bound to the appropriate principal and operation; reusing the same key must not generate unintended duplicate transactions.

### Distinguish CORS from Access Control

CORS is a browser policy governing which web origins are allowed to read cross-origin responses. CORS does not authenticate users and does not replace API authorization. A non-browser program can still call the endpoint. Therefore, APIs must verify credentials and permissions regardless of request origin. Allow only necessary origins; never combine wildcard origin allowances with credentials loosely.

## 5. Example: Canceling an Order

Suppose a client sends an order cancellation request. A weak design trusts `userId` or `role` in the body, or merely hides the cancel button when the user is not the order owner. An attacker can bypass the UI and send the request directly.

A minimal request may contain only the order identifier:

```http
POST /api/orders/ord-482/cancel
Authorization: Bearer <access-token>
Idempotency-Key: 2b6f2c8e-...
Content-Type: application/json

{
  "reason": "Ordered wrong item"
}
```

The server-side flow must verify the credential, extract the principal, look up the order within the tenant the principal is permitted to access, verify ownership or appropriate admin rights, check the order's status, and execute the state transition atomically. Condensed logic example:

```text
principal = verify_access_token(request.authorization)
input = validate_cancel_request(request.body)

order = load_order_for_tenant(
    order_id = request.path.order_id,
    tenant_id = principal.tenant_id
)

if order does not exist:
    return 404

if not can_cancel(principal, order):
    return 403

if order.status != "PENDING":
    return 409

result = cancel_once(order, principal, request.idempotency_key, input.reason)
return result
```

This is pseudocode illustrating control order, not a directly runnable library. In real implementations, permission checks and status updates must avoid race conditions—for example, using transactions or conditional updates keyed on current state. Never return sensitive order details when the caller is unauthorized.

## 6. How to Verify the Design

Test APIs directly, even without opening the official application. For each critical endpoint, test these scenarios:

1. Send a request without credentials, or with a bad signature, expired token, or wrong audience; the system must reject it.
2. Log in as user A and replace resource IDs with user B's IDs; user A must not read or modify user B's data.
3. Modify `userId`, `tenantId`, `role`, `ownerId`, `price`, or `isApproved` in the body; the server must ignore or reject disallowed fields.
4. Send extra fields, wrong data types, oversized strings, negative numbers, or out-of-range values; the endpoint must enforce the defined schema.
5. Replay transaction-creation or order-cancellation requests; no duplicate side effects may occur outside idempotency policy.
6. Send high-rate requests, oversized payloads, or expensive operations; limits and error responses must be enforced cleanly.
7. Test web flows using session cookies to confirm CSRF defenses, CORS settings, and cookie attributes work properly.
8. Inspect logs and error messages to ensure no tokens, personal data, or unnecessary internal details are leaked.

Record results by endpoint, asset, principal, test condition, expected response, and evidence. When an endpoint fails, identify the missing control layer in the data flow and update both the design and regression tests.

## 7. Checklist for Designing Client-Facing Endpoints

- [ ] All client sources and the data they can submit are identified.
- [ ] Trust boundaries and input validation points are marked.
- [ ] Identity is derived from verified credentials, never from self-asserted client fields.
- [ ] Permissions are checked per resource, tenant, and action on the server side.
- [ ] Critical business values are computed or verified from authoritative data sources.
- [ ] Schemas allow only necessary fields; data is bounded in size and range.
- [ ] Sessions/tokens are protected; sensitive operations have appropriate replay and deduplication controls.
- [ ] Rate limits, timeouts, quotas, and safe logging are applied according to risk.
- [ ] CORS is not confused with authentication or authorization.
- [ ] Direct API calls, ID tampering, and data forgery cases have been tested.

## Conclusion

Design every API under the assumption that the client can be modified or controlled. The trust boundary lies where external data enters the system; there, the server must authenticate credentials, enforce per-resource authorization, validate inputs, and protect impactful operations. This approach narrows the attack surface and keeps security decisions within components you can control.
