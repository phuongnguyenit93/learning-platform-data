# UI-Only Checks: Authorization Flaws When the Server Fails to Protect APIs

## 1. Lesson Objectives

**UI-only checks** are a design flaw where an application merely hides buttons, hides pages, disables forms, or blocks actions in JavaScript, while the server-side endpoint continues to process requests without independently verifying permissions. Users can bypass the interface and send requests directly, tamper with parameters, or call the API using a completely different client. When this happens, limits displayed in the interface fail to protect data or functionality.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access must be decided based on **subject, action, resource, and context**. After this lesson, learners will be able to:

- Recognize why hiding buttons, disabling controls, route guards, or JavaScript role checks do not constitute a security boundary.
- Distinguish UI-level permission checks for improving user experience from mandatory server-side enforcement.
- Analyze exploitation paths involving direct API calls, ID tampering, method switching, body tampering, and forged client attributes.
- Design per-request RBAC, ABAC, object-level, and tenant checks on the backend.
- Write negative and positive tests proving users cannot escalate privileges by bypassing the UI.

**Core principle:** The UI may decide which controls to display to the user, but the server must independently decide whether to execute the requested action. Every request to a protected resource must pass through a trustworthy server-side policy enforcement point.

## 2. Why are UI-only checks insecure?

Browsers and mobile apps are under the user's control. Users can open Developer Tools, alter JavaScript/runtime state, modify the DOM, call APIs with `fetch`, use `curl` or Postman, write custom scripts, alter URLs/bodies/headers, replay observed requests, or build an entirely different client.

For example, the UI has:

~~~tsx
function DocumentActions({ user, document }) {
  if (user.role !== "editor" && user.role !== "tenant_admin") {
    return null;
  }

  return (
    <button onClick={() => updateDocument(document.id)}>
      Edit
    </button>
  );
}
~~~

A user with the `viewer` role will not see the button. However, not rendering the button only affects the interface. If the `PATCH /documents/doc_91` API only checks that the caller is logged in without checking permission to edit `doc_91`, the viewer can still send a direct request:

~~~http
PATCH /api/documents/doc_91
Authorization: Bearer <access-token>
Content-Type: application/json

{ "title": "Unauthorized modification" }
~~~

The server receives this request regardless of whether the button is displayed. If the endpoint updates the data, a vulnerability has occurred.

### 2.1. What users can alter on the client

| UI Mechanism | How to bypass or alter | Consequence if server trusts client |
| --- | --- | --- |
| Hide buttons by role | Modify DOM or call endpoint directly | Invoking functions outside one's role |
| Disable button | Invoke handler/API via console or custom request | Executing UI-locked actions |
| Route guard | Open URL directly or call API bypassing router | Reading unauthorized pages/data |
| `isAdmin` check in JavaScript | Modify state, local storage, or runtime bundle | Forging administrative privileges |
| Dropdown listing only allowed tenants | Alter `tenantId` in URL/body/query | Accessing other tenants |
| Hide sensitive fields | Send manual update request for fields | Modifying data beyond permissions |
| Client-side feature flags | Enable flag in local storage or alter config response | Activating unauthorized UI/features |
| Permission check before page load | Call data API directly | Bypassing navigation checks |

Modifying minified source code is not even necessary. Simply observing a valid request from a user and altering the ID, method, or body suffices to test whether an endpoint enforces permissions independently.

### 2.2. The client is not an authoritative source of permissions

The following values sent or stored by the client must not be used as proof of authorization:

- `role`, `isAdmin`, `permissions`, `tenantId`, `ownerId` self-asserted in body/query/headers.
- JavaScript variables such as `currentUser.isAdmin`.
- Data in local storage, session storage, improperly protected cookies, or framework state.
- Disabled button states, hidden menus, or routes allowed by the frontend.
- A feature flag controlling visibility only.

If JWTs are used, the client can read the payload and modify a local copy. The API may trust claims only after verifying signature, issuer, audience, expiration, token type, and required constraints. Even verified claims can be stale; permissions may need validation against current server-side membership or state.

## 3. Authentication, UI, and authorization are three different things

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is sending the request? | Valid token identifies `sub=user_42` |
| **UI gating** | Which actions should be shown? | Hide delete button from viewer |
| **Authorization enforcement** | Is the subject allowed to do this on this resource? | Server checks whether `user_42` has `documents:delete` on `doc_91` |

UI gating is useful: it makes the interface clearer, reduces failed actions, and avoids showing inappropriate controls. Yet it is strictly a **presentation layer**. Authentication establishes identity; authorization must be enforced on the server before reading or modifying protected data.

~~~mermaid
flowchart TD
    U[User / client] --> V[UI: show/hide buttons, route guard]
    U -->|Can call directly| API[API endpoint]
    V -->|Normal request| API
    API --> AUTH[Server verifies token / session]
    AUTH --> PRINCIPAL[Trusted principal]
    PRINCIPAL --> POLICY[Policy: subject + action + resource + context]
    POLICY -->|DENY| REJECT[Reject, do not run business logic]
    POLICY -->|ALLOW| SERVICE[Service / repository]
    SERVICE --> DB[(Data)]
~~~

Direct request paths bypass the UI yet must still pass through authentication and authorization on the server. If an API can be invoked without passing through this check, the UI is not a security boundary.

## 4. Example flaw in a multi-tenant application

Suppose a document management system has:

- `tenant_A` and `tenant_B`.
- `alice` is an editor in `tenant_A`.
- `bob` is a viewer in `tenant_A`.
- `mallory` is an editor in `tenant_B`.
- `doc_A1` belongs to `tenant_A`, owned by Alice.
- `doc_A2` belongs to `tenant_A`, owned by Bob.
- `doc_B1` belongs to `tenant_B`, owned by Mallory.

Business rules:

1. Members may only access documents in tenants where they hold an active membership.
2. Viewers may read; editors may read and edit documents they own; tenant admins may perform administrative actions within the tenant.
3. Every operation requires the appropriate scope and must satisfy resource attributes, such as `locked` status or `restricted` classification.
4. Real document IDs and tenants are retrieved/verified on the server; never trust `ownerId` or `tenantId` sent by the client.

### 4.1. Incorrect implementation: hiding buttons only

Frontend:

~~~tsx
const canEdit = user.role === "editor" || user.role === "tenant_admin";

return (
  <>
    <DocumentView document={document} />
    {canEdit && (
      <button onClick={() => saveDocument(document.id, formValues)}>
        Save
      </button>
    )}
  </>
);
~~~

Flawed backend:

~~~ts
app.patch("/api/documents/:id", requireLogin, async (req, res) => {
  // Flaw: only knows the user is logged in.
  // Does not check role, tenant, owner, or resource policy.
  const updated = await db.documents.update(req.params.id, req.body);
  return res.json(updated);
});
~~~

Bob does not see the edit button yet can send `PATCH /api/documents/doc_A1`. Mallory can try `PATCH /api/documents/doc_B1` or tamper with the ID in the URL. The endpoint still performs the update if it relies solely on authentication. This can lead to **Broken Object Level Authorization (BOLA/IDOR)** or **Broken Function Level Authorization (BFLA)** depending on how privileges are bypassed.

### 4.2. Correct implementation: server resolves principal and resource

The backend must verify identity, load the resource from a trusted source, load current membership, and evaluate policy for the specific action:

~~~ts
app.patch(
  "/api/tenants/:tenantId/documents/:documentId",
  requireVerifiedAccessToken,
  async (req, res) => {
    const principal = req.auth; // Derived from server-verified token
    const action = "documents:update";

    const document = await db.documents.findById(req.params.documentId);
    if (!document) return res.sendStatus(404);

    // Tenant in URL must match the object's actual tenant.
    if (document.tenantId !== req.params.tenantId) {
      return res.sendStatus(404);
    }

    const membership = await db.memberships.findActive({
      issuer: principal.issuer,
      subjectId: principal.subjectId,
      tenantId: document.tenantId
    });

    const allowed = await policy.can({
      subject: { ...principal, membership },
      action,
      resource: document,
      context: {
        requestId: req.id,
        tenantId: document.tenantId
      }
    });

    if (!allowed) return res.sendStatus(403);

    // Only allow updating permitted fields.
    const input = validateDocumentUpdate(req.body);
    const updated = await documentService.update(document, input);
    return res.json(updated);
  }
);
~~~

This is architectural pseudocode. `requireVerifiedAccessToken` must validate tokens against trusted configuration; `policy.can` must enforce scopes, roles, ownership, and business attributes per specification; `validateDocumentUpdate` must accept only valid fields. Never take `role`, `ownerId`, or `tenantId` from the request body to override server data.

Some applications place authorization inside the service layer rather than route handlers. That works well if every service caller is forced through the same policy and no internal path skips checks. Route-level checks guard the HTTP boundary; service/domain checks prevent another handler or background job from invoking the same logic without authorization. Choose placement so **every execution path** is protected without duplicating fragmented policy conditions.

### 4.3. Checking permissions on returned data

For lists, searches, or exports, checking only that the caller has broad endpoint permission is insufficient. Queries must restrict the resource set by tenant, membership, and policy:

~~~ts
const visibleDocuments = await documentRepository.findVisibleTo({
  subjectId: principal.subjectId,
  tenantId: activeMembership.tenantId,
  action: "documents:read",
  filters: validatedFilters
});
~~~

Do not fetch all documents and trust frontend-supplied filters. Counts, pagination, aggregates, autocomplete, previews, and downloadable files can also leak resource existence or content. Ensure permission filters are applied before returning data or metadata.

## 5. Proper server-side authorization workflow

A request is processed safely in the following sequence:

1. **Authenticate:** verify token/session, issuer, audience, signature, expiration, and credential type. Reject if no valid principal exists.
2. **Normalize principal:** construct the subject from verified identity; retrieve current membership/roles from an authoritative source for the current time and tenant.
3. **Determine action:** the server maps method and route to an internal action such as `documents:update`; never let the client specify and self-authorize an action.
4. **Load resource:** retrieve the actual object from the database or a trusted service; check tenant and state. Never rely on an object copy sent by the client.
5. **Gather context:** account status, membership, classification, MFA timestamp, ownership relation, or environmental attributes required by policy.
6. **Evaluate policy:** decide over `(subject, action, resource, context)`; enforce RBAC/ABAC and object-level checks; deny by default if attributes are missing or no rule grants access.
7. **Execute:** read/write or trigger business side effects only when policy allows; ensure write operations include proper preconditions to prevent TOCTOU.
8. **Audit:** log allow/deny outcome, action, resource/tenant, policy version, and request ID per logging policy; never log raw tokens.

### 5.1. RBAC does not replace object and tenant checks

Roles specify what types of permissions a user group holds. They do not necessarily grant operations across every object or tenant.

| Check | Example | Vulnerability if omitted |
| --- | --- | --- |
| RBAC | `viewer` cannot perform `documents:update` | BFLA |
| Scope | Token lacks `documents:write` | Using token beyond granted scope |
| Object-level | Editor only edits documents they own | Intra-tenant BOLA/IDOR |
| Tenant membership | Alice belongs to tenant A, not B | Cross-tenant access |
| ABAC | `restricted` document requires matching clearance | Classification-based data leak |
| Status | Account suspended, document locked | Using revoked or invalid privileges |

A `tenant_admin` can still be constrained by data classification, account state, or strong authentication requirements. Policies must state exceptions explicitly; do not let privileged role branches bypass mandatory constraints.

### 5.2. Distinguishing HTTP errors

| Case | Typical response | Meaning |
| --- | --- | --- |
| Missing, invalid, or expired token | `401 Unauthorized` | Principal unauthenticated |
| Valid token but insufficient permission | `403 Forbidden` | Authenticated, but denied by policy |
| Resource does not exist or hidden from caller | `404 Not Found` | Conceals existence per API contract |

HTTP status codes are only part of the evidence. If a server returns `403` after already updating the database, a security flaw still exists. If it returns `404` while the response body includes the document title or owner, data still leaks.

## 6. Commonly misunderstood UI "protections"

**Hiding menus or buttons:** good for UX; users can still call APIs directly. Endpoints must verify permissions independently.

**Disabling controls:** the `disabled` attribute only affects HTML element behavior; it does not block requests made with other tools.

**Route guards:** prevent normal navigation in SPAs, but do not protect endpoints, GraphQL resolvers, or other API versions. The server must protect the data loaded by routes.

**Checking roles from local storage:** users can alter stored contents. Never read these values to make server-side authorization decisions.

**Feature flag checks:** feature flags toggle UX or rollouts. They do not replace authorization policies; APIs must still verify permissions even when a flag is enabled.

**Obfuscation/minification:** makes code harder to read, does not turn the client into a trusted environment.

**CORS:** controls certain browser cross-origin behaviors. CORS is not an API authorization mechanism and does not stop users from calling endpoints with non-browser clients.

**Unpredictable URLs:** UUIDs or random IDs reduce guessability, but do not replace permission checks. If a user obtains an ID from logs, shared links, or history, the API must still verify authorization.

## 7. Using UI gating for its proper purpose

Once the server defines the policy, the frontend may use a subset of permission information to tailor the experience:

~~~tsx
function DocumentActions({ document, capabilities, onEdit }) {
  // capabilities only control the interface.
  // The API still re-checks permissions on every request.
  return (
    <div>
      {capabilities.canEdit && document.status !== "locked" && (
        <button onClick={onEdit}>Edit</button>
      )}
      {capabilities.canDelete && (
        <button className="danger">Delete</button>
      )}
    </div>
  );
}
~~~

`capabilities` may be returned by the server after evaluating policy for the resource, or inferred by the frontend from received data. Either way, it can become stale when roles/memberships change, and it is not a credential. When an actual request arrives, the server must evaluate permissions at processing time. If the API rejects due to changed permissions, the UI should notify appropriately and refresh data/capabilities.

Do not send entire policy structures or sensitive details to the client merely to decide rendering. Return only the capabilities needed for UX; keep authoritative permission logic on the server.

## 8. Testing to detect UI-only check flaws

### 8.1. Testing principles

Tests must demonstrate the same security outcome when a user:

- Uses the UI normally.
- Bypasses the UI and calls the endpoint with an HTTP client.
- Tampers with `documentId`, `tenantId`, HTTP method, query, body, or headers.
- Modifies roles/permissions in local storage or frontend state.
- Uses a still-valid token after membership has been revoked (per the system's permission-effective SLA).

Do not test only whether a button is hidden. That test only verifies UI gating. Crucial evidence is that the API rejects unauthorized requests and produces no business side effects.

### 8.2. Example test matrix

| Principal / request | Expectation | What to prove |
| --- | --- | --- |
| Alice, `GET doc_A1` | `200` | Valid read case |
| Bob viewer, `PATCH doc_A1` | `403`, DB unchanged | Bypassing UI does not bypass RBAC |
| Alice editor, `PATCH` Bob's `doc_A2` | `403`, DB unchanged | Ownership verification |
| Alice tenant A, `GET doc_B1` | `403` or `404` per contract | Tenant isolation |
| Alice sends body `{"role":"tenant_admin"}` | No privilege escalation | Not trusting role from body |
| Alice sends `tenantId=tenant_B` | No access to B | Not trusting tenant from client |
| Token lacks `documents:write` | `403` | Action-level scope |
| Token has invalid signature or audience | `401` | Independent authentication |
| UI hides button, direct `DELETE` called | Rejected if unauthorized | API protects individual methods |
| Membership deactivated after token issued | Rejected per SLA | No stale privilege usage beyond limit |
| Calling list/search/export | Only authorized data | No leakage via secondary paths |

### 8.3. Direct API test example

Illustrative snippet using Supertest and Vitest; `app`, `tokenFor`, and `db` are project fixtures. The test does not need to open a browser or click buttons:

~~~ts
it("viewer cannot update a document by calling the API directly", async () => {
  const token = await tokenFor("bob", {
    scopes: ["documents:read", "documents:write"]
  });
  const before = await db.documents.findById("doc_A1");

  const response = await request(app)
    .patch("/api/tenants/tenant_A/documents/doc_A1")
    .set("Authorization", "Bearer " + token)
    .send({ title: "changed without permission" });

  expect(response.status).toBe(403);
  expect(await db.documents.findById("doc_A1")).toEqual(before);
});
~~~

The token in the example even includes the write scope, yet Bob remains a viewer. This verifies that token scopes do not replace RBAC. If the test sent a token without the scope, the API might return `403` due to scope alone and fail to prove the viewer is blocked by role.

### 8.4. Positive and negative testing

- **Positive:** authorized user executes valid operation; assert response, data, and allow audit.
- **Negative:** unauthorized user sends the exact same request; assert rejection response, unchanged DB, and no unauthorized domain events/jobs.
- **Controlled comparison:** hold resource and action constant, varying only subject or a single attribute under test to verify which condition flips the decision.
- **Alternative paths:** test `GET` by ID, list, search, export, batch, download, GraphQL, and other API versions accessing the same resource.
- **Privilege changes:** alter roles or memberships on the server after token issuance; verify stale cache/claim handling against the published freshness policy.

`DENY` audits can and generally should be recorded. Tests must distinguish audit logs from business side effects: a blocked request must not update the document, enqueue an export job, send notifications, or emit a success event.

## 9. Remediation steps and recurrence prevention

1. **Inventory endpoints and actions:** map method/route → action → resource; include internal APIs, background jobs, and export/download endpoints.
2. **Move policy to the server:** build an authorization function/service using verified subject, server-determined action, authoritative resource, and trusted context.
3. **Protect every access path:** every handler/service executing a protected operation must pass through PEP/policy. For list queries, apply permission filters at the data layer.
4. **Stop trusting client permission data:** never accept `role`, `owner`, or `membership` from body/query. Validate updatable fields against an allowlist.
5. **Handle missing attributes safely:** if membership, tenant, or resource cannot be loaded, deny access; avoid falling back to admin or allow.
6. **Keep UI gating strictly for UX:** hide/disable controls per known capabilities, while handling server rejections gracefully when permissions change.
7. **Write HTTP regression tests:** send direct requests bypassing the UI for both authorized and unauthorized roles; assert response, DB, events, and tenant isolation.
8. **Monitor decisions:** audit allow/deny events with policy version, action, resource/tenant, and request ID; detect anomalies such as a user repeatedly probing other tenants' IDs.

### Endpoint review checklist

- [ ] Endpoint verifies authentication and token/session type.
- [ ] Server determines subject independently; never trusts client-supplied `role`/`isAdmin`.
- [ ] Server determines action from route/operation.
- [ ] Resource is loaded from an authoritative source and verified against tenant.
- [ ] Current membership/roles and account status are checked.
- [ ] Scopes and RBAC/ABAC/object-level policies are enforced.
- [ ] Updatable fields match an allowlist; clients cannot arbitrarily change owner/tenant.
- [ ] All error branches fail safely; no side effects before authorization.
- [ ] List/search/count/export/download do not leak out-of-scope resources.
- [ ] Integration tests call APIs directly, bypassing UI, and verify database state.

## 10. Hands-on exercise

**Context:** a document management app has `tenant_A` and `tenant_B`; Alice is an editor in `tenant_A`, Bob is a viewer in `tenant_A`, and Mallory is an editor in `tenant_B`. Alice owns `doc_A1`; Bob owns `doc_A2`; Mallory owns `doc_B1`.

**Tasks:**

1. Build a UI that shows the edit button only to editors and tenant admins. Note this as UX-oriented UI gating.
2. Create `PATCH /api/tenants/:tenantId/documents/:documentId`. Initially experiment with a handler that only checks login and observe what happens when Bob sends a direct request.
3. Fix the backend to verify the token, load current membership, fetch the resource from the DB, and evaluate `documents:update` against role, ownership, and tenant.
4. Write HTTP tests for Bob editing `doc_A1`, Alice editing `doc_A2`, Alice editing `doc_B1`, and Alice editing `doc_A1`. Assert exact status codes, DB state, and audits.
5. Send a forged body `{"role":"tenant_admin","tenantId":"tenant_B","ownerId":"alice"}`. Prove these fields do not escalate privileges or alter tenant/owner.
6. Temporarily remove the policy check in a local change and re-run tests. At least one test must fail when the backend has only UI or authentication checks.

**Acceptance criteria:** valid requests succeed; requests exceeding role, ownership, or tenant are rejected; no DB/domain event changes occur upon rejection; button visibility has no effect on API security outcomes; tests run independently of browser state.

### Self-check questions

**1. A viewer does not see the edit button. Can we conclude the endpoint is secure?** No. You must call the endpoint directly with a viewer token and verify the server rejects it and data remains unchanged.

**2. If the frontend sends `isAdmin: true` in the body, can the server use it?** No. That is client-controlled data. Roles must be determined from a verified principal and authoritative membership/policy sources.

**3. Is a validly signed access token claiming `role=editor` sufficient for all edits?** No. The API must still check audience, scope, current permission state, tenant, resource, ownership, and policy context.

**4. Does CORS prevent users from calling an API with `curl`?** No. CORS is a browser mechanism; it does not replace server-side authorization and does not stop non-browser HTTP clients from calling endpoints.

**5. Is an API secure if it returns `403` after updating the database?** No. Decisions must be enforced before business side effects; tests must verify database state and events/jobs as well.

## 11. Takeaways

Hiding buttons, disabling controls, route guards, feature flags, and JavaScript role checks only control the client experience. Users can bypass all of them by calling APIs directly or tampering with requests. **Every endpoint and every data execution path must be protected on the server** using a verified principal, server-determined action, authoritative resource, trusted context, and explicit policy. RBAC, ABAC, object-level, and tenant checks must run before reading/writing; tests must prove unauthorized requests create no business side effects. UI gating remains helpful, but never replaces server-side enforcement.

### References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — principles of server-side permission checks, least privilege, and deny by default.
- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — unauthorized object access flaws.
- [OWASP API Security Top 10 — API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/) — function-level privilege bypass flaws.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — web application security testing methodology.
