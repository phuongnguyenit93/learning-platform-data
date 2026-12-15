# Authenticated Subject: Authenticated Subjects in Authorization Decisions

In a multi-user system, resources requiring login can only be authorized properly when the system knows **who is making the request**. Once the system verifies the identity of a user or service, that entity is considered an **authenticated subject**. This serves as a critical input for evaluating permissions by role, attributes, ownership relationships, and tenant boundaries.

An essential distinction from the start: **being authenticated does not mean being authorized**. A user who logs in successfully may still be prohibited from reading a colleague's document; a service holding a valid token is not automatically allowed to access data across every tenant. The system must feed the verified identity into an **authorization decision for each specific action and resource**.

The **Authenticated Subject** lesson belongs to the **Subjects and Principals** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its content establishes the foundation for the **subject – action – resource – context** model, connecting with RBAC, ABAC, object-level permissions, tenant-level authorization, server-side enforcement, policies, auditing, and testing for access vulnerabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **subject**, **authenticated subject**, **principal**, and the difference between authentication and authorization.
2. Describe how the server constructs a trusted identity context from a verified login session or token.
3. Distinguish identity attributes, roles, permissions, tenant memberships, and **object-level** permissions.
4. Design server-side permission checks based on the authenticated subject, avoiding trust in user-supplied fields.
5. Build test cases for invalid identities, revoked permissions, IDOR/BOLA, and cross-tenant access.

## 2. What Are Subject, Authenticated Subject, and Principal?

### 2.1. Subject: The Party Requesting an Action

A **subject** is an entity seeking to perform an action on a resource. Depending on the system, a subject may be:

- **A user:** employee, customer, tenant administrator.
- **A service/machine:** backend API, worker, service account, automated task.
- **An unauthenticated (anonymous) subject:** an unauthenticated visitor viewing a public page.

Thus, every authenticated subject is a subject, but **not every subject is authenticated**. A public endpoint may intentionally allow an anonymous subject to read public information; an administrative endpoint typically requires an authenticated identity and satisfied authorization conditions.

### 2.2. Authenticated Subject: Proven Identity for the Request

A subject becomes an **authenticated subject** when the system's authentication mechanism verifies appropriate identity proof, such as:

- A login session still valid in the server-side session store.
- An access token whose signature, issuer, audience, expiration, and required bindings have been verified.
- A workload mTLS certificate verified and mapped to a trusted service identity.

After verification, the server can represent the identity as an internal object containing `subjectId`, identity source, subject kind, session identifier, and verified attributes. **This is the output of the authentication step**, not data accepted verbatim from a request body.

### 2.3. Principal: Identity Representation Used by Code

In many frameworks, a **principal** is the object or context representing the subject currently being processed by the system. An authenticated principal typically holds the identity and verified claims; some frameworks also support anonymous principals. Therefore, the terms **authenticated subject** and **authenticated principal** are closely related in usage, though you should never assume *every* principal is logged in.

Example of a server-constructed principal:

```json
{
  "kind": "user",
  "localUserId": "usr_1024",
  "issuer": "https://identity.example.org",
  "issuerSubject": "idp-user-729",
  "sessionId": "sess_abc",
  "authenticationMethods": ["password", "mfa"],
  "authenticatedAt": "2026-11-28T02:00:00Z"
}
```

The object above is an **illustrative internal structure**, not a universal standard format for all systems. Fields are trustworthy only when constructed by the server from verified sources. Information such as roles, tenant memberships, and permissions can be enriched afterward by querying the current authorization source; they are not automatically guaranteed merely because a principal exists.

| Term | Key Question | Example |
| --- | --- | --- |
| **Subject** | Who or what entity wants to act? | User An, reporting service, anonymous guest |
| **Authentication** | Is the identity proof valid? | Verifying a session or token |
| **Authenticated subject** | Which identity has been verified? | `usr_1024`, valid session |
| **Principal** | What identity representation does code receive to process? | Trusted `request.principal` object created by middleware |
| **Authorization** | Is this subject allowed to perform that action on the current resource? | Is An allowed to update `DOC-42` in tenant `T1`? |

## 3. How Does an Authenticated Subject Appear in the Processing Flow?

Suppose An calls `GET /tenants/T1/documents/DOC-42`. A sound processing flow is:

```mermaid
flowchart TD
    A[Client sends request with auth proof] --> B[Authentication middleware]
    B --> C{Valid session or token?}
    C -->|No| D[401: unauthenticated]
    C -->|Yes| E[Create authenticated principal from verified data]
    E --> F[Look up current account and memberships]
    F --> G[Load resource within tenant scope]
    G --> H[Authorization: subject + action + resource + context]
    H --> I{Policy permits?}
    I -->|No| J[403 or 404 per resource disclosure policy]
    I -->|Yes| K[Server executes and returns permitted data]
```

In the **authentication** step, the server verifies identity. In the **authorization** step, the server uses that identity along with current account, tenant, and resource data to decide allow or deny. The two steps may be implemented in separate components, but together they must form **a complete chain of trust**.

### Example: Same Person, Three Different Outcomes

| Request | Identity State | Permission/Resource Data | Outcome |
| --- | --- | --- | --- |
| An has no valid session, requests to read `DOC-42` | **Unauthenticated** | Detailed permission evaluation not needed | Typically `401 Unauthorized` |
| An has a valid session, reads someone else's private document | **Authenticated** | Lacks object permission | **DENY**, typically `403` or `404` |
| An has a valid session, reads a document shared with An within An's tenant | **Authenticated** | Satisfies policy | **ALLOW** |

HTTP `401` is named *Unauthorized* but is widely used to indicate a request requires valid authentication; `403 Forbidden` typically indicates access is denied after the identity has been authenticated. An API may choose `404` to limit disclosing whether a resource exists. Status codes must never replace permission-checking logic.

## 4. Possible Attributes of an Authenticated Subject

The quality of authorization decisions depends on the **quality of data about the subject**. Not every attribute appearing on a principal has the same trustworthiness or freshness.

| Attribute | Meaning | Source/Properties to Verify |
| --- | --- | --- |
| `subjectId` / `sub` | Identifier of the authenticated party | Data from a verified token/session issuer; often must be paired with `issuer` |
| `kind` | User, service, or other subject type | Authentication mechanism and identity mapping policy |
| `localUserId` | Internal account ID | Mapped from external identity to an account inside the system |
| `sessionId` / token ID | Session or credential identifier | Session store or verified token; not all tokens carry a session ID |
| `authenticatedAt` | Time authentication completed | Trusted claim/session and semantics per IdP contract |
| `authenticationMethods` | Authentication methods performed | Confirmed semantic claims, such as `amr`/`acr`; may be absent |
| `tenantMemberships` | Tenants the user currently belongs to | Authorization database or trusted membership management source |
| `roles` / `permissions` | Action capabilities granted | RBAC/ACL/policy source, matching current scope and version |
| `accountStatus` | Is the account active or locked? | Server-controlled account source |

**Do not confuse verified claims with permanently active permissions.** A validly signed token may contain stale roles after a user's permissions have been revoked. Data inside a token is an **assertion by the issuer at a specific point in time**, which must be evaluated for scope, freshness, and revocation according to application policy.

### `sub` Is Not Always the User Identifier in the Database

In OpenID Connect/OAuth 2.0, an access token or ID token may carry a `sub` identifier, whose exact meaning depends on the issuer and token type. Never take `sub` from **an arbitrary token** and use it directly as the primary key of the `users` table:

```text
Identity from IdP: (issuer, subject) = (https://identity.example.org, idp-user-729)
                                     |
                                     v
Map to internal account: localUserId = usr_1024
                                     |
                                     v
Look up current membership: usr_1024 belongs to tenant T1 with role editor
```

Combining **issuer + subject** prevents conflating two subjects that share the same `sub` string from two different identity providers. Display identifiers such as email or username can change; use them as identity keys only when the system has a clear contract guaranteeing uniqueness and stability.

## 5. How Do We Know a Subject Was Trustworthily Authenticated?

An application may use **session cookies**, **bearer tokens**, **mTLS**, or other mechanisms. Verification details depend on the protocol, yet you must always protect the **trust boundary between client-sent data and data the server may use for authorization**.

### 5.1. Server-Side Sessions

With server-managed sessions, the client sends a cookie containing a session identifier/key. The server uses that key to look up the session, verify expiration, revocation, login status, and map the identity; the cookie alone **does not prove** that every permission in the system is valid. For cookie-based web applications, account for **CSRF** protection on state-changing operations, along with appropriate cookie attributes such as `Secure`, `HttpOnly`, and `SameSite` depending on design.

### 5.2. Verified Access Tokens

For APIs using access tokens, a trusted library/middleware must verify appropriate constraints, typically including:

1. **Signature** or validation mechanism defined for the token type; accept only algorithms configured for the trusted issuer.
2. **Issuer (`iss`)**: whether it belongs to the list of accepted issuers.
3. **Audience (`aud`)**: whether it matches this receiving API/service; never arbitrarily accept a client-intended ID token as an API access token.
4. **Lifetime** (`exp`, `nbf` when applicable), allowed clock skew, required token type, and mandatory claims per contract.
5. **Revocation/invalidation status**, sender-constrained token bindings, or session confirmation mechanisms if required by the architecture.

Decoding the JWT payload **is not the same as verifying the signature**. Never run `JSON.parse` on a base64-decoded string from a token and treat its claims as a trusted principal. `kid` values and key URLs suggested by a token must also be resolved strictly against trusted issuer configuration, never used to expand key sources arbitrarily.

### 5.3. Identities of Services and Automated Tasks

An authenticated subject is not limited to human users. A worker using client credentials or a workload identity can be a **service principal**:

```json
{
  "kind": "service",
  "serviceId": "billing-report-worker",
  "workloadIdentity": "workload/billing/reporting",
  "allowedScopes": ["invoice:summary:read"]
}
```

A service principal may perform actions only within its **granted scope**, and may be further constrained by tenant, environment, resource, or time. **Do not turn a service identity into an administrative user** to bypass business checks. If a service acts **on behalf of a user**, separate the *actor* identity (executing service) from the *subject/on-behalf-of* identity (represented user) with a valid delegation mechanism to avoid **confused deputy** vulnerabilities.

## 6. Combining Authenticated Subject with RBAC, ABAC, Objects, and Tenants

Suppose An holds authenticated account `usr_1024`. In tenant `T1`, An is an `editor`; in `T2`, An is only a `viewer`. A document has attributes `tenantId`, `ownerId`, `visibility`, and `status`.

**RBAC** supplies permissions by role—for example, `editor` has `document:read` and `document:update`, while `viewer` has only `document:read`. **ABAC** adds conditions on user, document, and environment attributes. **Object-level authorization** determines **which documents** An may read or edit. **Tenant authorization** prevents a role in `T1` from being applied in `T2`.

| An's Scenario | Authentication | RBAC / Tenant / Object | Outcome |
| --- | --- | --- | --- |
| Edit own document in `T1`, unlocked | Valid | `editor` in `T1`, matching object | **ALLOW** |
| Edit someone else's document in `T1` | Valid | Has `document:update` but fails ownership policy | **DENY** |
| Edit own document in `T2` | Valid | Only has `viewer` role in `T2` | **DENY** |
| Read document in `T3` where An has no membership | Valid | Not a tenant member | **DENY** |
| Read colleague's private document in `T1` | Valid | Insufficient object-level permission | **DENY** |

Key takeaway: an authenticated subject is **stable at the identity level**, while roles and permissions can **vary by tenant, resource, and time**. If a user belongs to multiple tenants, determine the active tenant from the route or trusted context source, then look up the corresponding membership. A tenant in the URL is only the **requested target**, not proof that the user belongs to that tenant.

### Policy Example Across Four Components

```text
ALLOW document:update WHEN
    subject.kind = user
    AND subject.accountActive = true
    AND subject.membership(resource.tenantId).active = true
    AND subject.membership(resource.tenantId).role = editor
    AND resource.ownerId = subject.localUserId
    AND resource.locked = false
    AND environment.sessionValid = true

OTHERWISE DENY
```

Here, `subject.localUserId` is the authenticated and internally mapped identity; membership/role come from the current authorization source; the resource is fetched from a server-controlled data store; `environment.sessionValid` is a contextual condition. This is an **authorization decision**, not merely token parsing.

## 7. TypeScript Example: From Verified Identity to Authorization Decision

The following example separates three concerns: **verified identity**, **tenant membership**, and **document policy**. `Authenticator` is an abstract interface over an actual authentication library/adapter; its implementation must fully verify tokens or sessions as described in Section 5. This snippet illustrates how the components compose and **does not implement cryptographic verification**.

```ts
type VerifiedUserIdentity = Readonly<{
  kind: "user";
  issuer: string;
  subject: string;
  sessionId: string | null;
}>;

type AuthenticatedSubject = Readonly<{
  kind: "user";
  localUserId: string;
  issuer: string;
  issuerSubject: string;
  sessionId: string | null;
}>;

type Role = "viewer" | "editor" | "tenant_admin";
type TenantMembership = Readonly<{
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  locked: boolean;
}>;

type UserAccount = Readonly<{ id: string; active: boolean }>;

// The authentication layer has verified the session/token before returning this.
interface Authenticator<Request> {
  verifyRequest(request: Request): Promise<VerifiedUserIdentity | null>;
}

interface UserDirectory {
  findByVerifiedIdentity(
    issuer: string,
    subject: string,
  ): Promise<UserAccount | null>;
}

async function resolveAuthenticatedSubject<Request>(
  request: Request,
  authenticator: Authenticator<Request>,
  users: UserDirectory,
): Promise<AuthenticatedSubject | null> {
  const identity = await authenticator.verifyRequest(request);
  if (!identity || identity.kind !== "user") return null;

  const account = await users.findByVerifiedIdentity(
    identity.issuer,
    identity.subject,
  );
  if (!account || !account.active) return null;

  return {
    kind: "user",
    localUserId: account.id,
    issuer: identity.issuer,
    issuerSubject: identity.subject,
    sessionId: identity.sessionId,
  };
}

function canReadDocument(
  subject: AuthenticatedSubject,
  membership: TenantMembership | null,
  document: Document,
): boolean {
  if (!membership || !membership.active) return false;
  if (membership.userId !== subject.localUserId) return false;
  if (membership.tenantId !== document.tenantId) return false;

  const roleCanRead = ["viewer", "editor", "tenant_admin"].includes(
    membership.role,
  );
  if (!roleCanRead) return false;

  return (
    document.visibility === "tenant" ||
    document.ownerId === subject.localUserId ||
    membership.role === "tenant_admin"
  );
}
```

`resolveAuthenticatedSubject` never uses client-supplied `userId`, `role`, or `tenantId` to assert identity. Instead, it uses the verified `(issuer, subject)` pair to look up the internal account. `canReadDocument` verifies that the membership **matches the user and the resource's tenant** before deciding object read permission.

### Using It in an API Server

The snippet below is **pseudocode** based on web framework and application repository interfaces; it is not a standalone runnable Express endpoint without providing the referenced dependencies:

```ts
app.get("/tenants/:tenantId/documents/:documentId", async (req, res) => {
  const subject = await resolveAuthenticatedSubject(
    req, authenticator, userDirectory,
  );
  if (!subject) return res.sendStatus(401);

  const requestedTenantId = req.params.tenantId;
  const membership = await memberships.findActive(
    subject.localUserId, requestedTenantId,
  );
  if (!membership) return res.sendStatus(403);

  // Query strictly within the tenant the user is confirmed to belong to.
  const document = await documents.findByTenantAndId(
    requestedTenantId, req.params.documentId,
  );
  if (!document) return res.sendStatus(404);

  if (!canReadDocument(subject, membership, document)) {
    return res.sendStatus(403);
  }

  return res.json(toAuthorizedDocumentView(document));
});
```

In a real implementation, middleware can attach the subject to `request.auth`/`request.principal` to avoid recomputing it repeatedly. **Only trusted middleware may create or overwrite the principal**; proxies/gateways must protect identity-carrying headers and reject spoofed headers from the Internet. Decisions requiring up-to-date permissions must check the membership/role source with clear caching and invalidation strategies.

> **Distinguishing identity errors from authorization errors:** The example maps a disabled or nonexistent account to `401` when an authenticated subject cannot be constructed for the application. Another system might treat a valid session with a locked account as `403`. What is mandatory is **not executing the action**, controlling information disclosure, and logging the appropriate internal reason.

## 8. Common Mistakes and Related Vulnerabilities

| Mistake | Attack / Bug Scenario | Prevention |
| --- | --- | --- |
| Trusting `userId` in request body | Caller swaps `userId` to someone else's ID | Derive subject from verified session/token |
| Only `decode` JWT and trust claims | Attacker forges token or exploits wrong audience | Fully verify token against issuer/API configuration |
| Treating `email` as an immutable ID | Email change or reuse leads to account misbinding | Map from stable `(issuer, subject)` identifier |
| Tenantless `admin` role | `T1` administrator accesses `T2` data | Scope roles/memberships explicitly to tenants |
| Taking membership from frontend | Client self-asserts `tenant_admin` | Look up membership from trusted server source |
| Checking only “logged in” before reading by ID | **IDOR/BOLA**: change document ID to read others' records | Enforce object-level checks and tenant boundaries |
| Trusting roles inside non-expiring tokens | Revoked permissions keep working until token expires | Design TTL, revocation, current permission checks, and invalidation |
| Equating service accounts with users | Service bypasses user or tenant limits | Use dedicated service principals, least-privilege scopes, and delegation policies |
| Overwriting principal from public headers | Attacker sends `X-User-Id: admin` | Trust headers only from authenticated gateways; strip client headers |

### Distinguishing True Identity from “Acting on Behalf Of”

In a `User → API A → API B` flow, API B might see API A's own token, a delegation token representing the user, or both actor and subject information depending on design. Never assume that a `userId` placed in a header by API A is a user identity authenticated by API B. A **delegation/on-behalf-of** mechanism with a valid token or delegation proof specifying the actor, scope, and audience is required if policy demands cross-service user authorization.

### Revoking Permissions While a Session Remains Valid

An leaving tenant `T1` **does not necessarily** invalidate An's global login session. `AuthenticatedSubject` may remain valid, while `membership(T1)` must become invalid. Therefore, **revoking tenant access** and **revoking an authentication session** are two distinct operations; depending on sensitivity, a system may apply both.

## 9. Auditing Without Leaking Authentication Secrets

A useful audit event distinguishes **who was authenticated** from **what was decided**:

```json
{
  "requestId": "req_8d24",
  "subjectKind": "user",
  "localUserId": "usr_1024",
  "tenantId": "T1",
  "action": "document:read",
  "resourceId": "DOC-42",
  "authenticationResult": "AUTHENTICATED",
  "authorizationDecision": "DENY",
  "reason": "NOT_OBJECT_OWNER",
  "policyVersion": "documents-v3"
}
```

Log appropriate identifiers for traceability, subject kind, tenant, action, resource, outcome, and policy version as needed for investigations. Never log raw access tokens, session cookies, passwords, or secret credentials. Audit data must have read-access controls, retention policies, and integrity protections commensurate with its sensitivity.

## 10. Testing Authenticated Subjects and Authorization Boundaries

Tests must verify both **constructing the identity** and **using that identity for authorization**. Minimum cases include:

| Test Case | Data / Condition | Expected Result |
| --- | --- | --- |
| Missing session/token | Request to login-required endpoint | Rejected, typically `401` |
| Forged token or bad signature | Token fails verification | No authenticated subject created; rejected |
| Expired token or wrong audience | Syntactically valid claims but wrong API/window | No authenticated subject created |
| Valid identity | Valid token/session, active account | Subject created with correct internal ID |
| Same `sub`, different issuer | Two IdPs issue the same `sub` string | Accounts are not conflated |
| Client spoofs `userId` | Body/URL declares someone else's ID | Principal remains the verified identity |
| Client spoofs role | Body sends `role: tenant_admin` | Role is not altered |
| Locked account | Valid session but inactive account | Denied access to protected resources |
| Revoked membership | User still logged in but removed from `T1` | Deny all `T1` resource requests requiring membership |
| Different roles per tenant | Editor in `T1`, viewer in `T2` | Permissions follow the resource's tenant |
| Swap `documentId` | Access another user's private document | **DENY**; no object data leaked |
| Swap tenant in URL | User belongs only to `T1`, request specifies `T2` | **DENY**, never trust self-declared tenant |
| Service token calling user API | Subject is `service`, endpoint accepts only `user` | Rejected unless a matching service policy exists |
| Valid access | User belongs to tenant, has role and object permission | **ALLOW** |

Unit tests can evaluate `resolveAuthenticatedSubject` with a mocked authenticator returning verified identities and test `canReadDocument` across membership/resource combinations. Integration tests must call real endpoints and authentication mechanisms to ensure **middleware always runs**, requests cannot inject principals, and the API genuinely enforces authorization per ID. Never treat policy unit test results as proof that all endpoints are secure.

### Scenario Exercise

Lan logs in validly. Lan holds `editor` in `T1`, `viewer` in `T2`, and has no membership in `T3`. Lan sends three requests:

1. `GET /tenants/T1/documents/D1`, where `D1` is shared internally within `T1`.
2. `PATCH /tenants/T2/documents/D2`, where `D2` is owned by Lan but requires `document:update`.
3. `GET /tenants/T3/documents/D3`, even though Lan adds `role=tenant_admin` in the body.

Assuming the account is active and no special policies apply, what are the correct decisions?

**Answer:** (1) **ALLOW** if `editor` grants read permission and the document is shared within the tenant; (2) **DENY** because `viewer` in `T2` lacks `document:update`, even though Lan owns the document; (3) **DENY** because Lan has no membership in `T3` and the role in the body is untrusted. All three requests come from **the same authenticated subject**, yet result in **different authorization decisions**.

## 11. Key Takeaways

- An **authenticated subject** is a subject whose **identity has been verified** by a trusted authentication mechanism; a principal is how the system represents that identity in code, which may be anonymous or authenticated depending on the framework.
- **Authenticated ≠ Authorized**: successfully logging in does not prove permission for a specific action, resource, or tenant.
- Identity must come from a **verified session/token/certificate**, then map to an active account and current server-controlled attributes.
- Roles, permissions, memberships, and object-level rights are **authorization data/decisions** that can change while a subject remains logged in.
- APIs must enforce permissions **server-side** for every object and tenant following **deny by default**, while testing for IDOR/BOLA, permission revocation, claim/header spoofing, and tenant boundary errors.
- Subjects can be **users or services**. When a service acts on behalf of a user, clearly separate the actor identity, represented subject, and valid delegation scope.
