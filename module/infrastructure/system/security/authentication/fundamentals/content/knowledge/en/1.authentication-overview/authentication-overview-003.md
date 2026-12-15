# Authentication and Authorization

> **Topic:** Big-picture view of identity authentication and access control (authorization). These are two related yet independent decisions: the system needs to know **who** a request comes from before deciding **what** that subject is allowed to do with a specific resource.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish authentication (AuthN) from authorization (AuthZ) in terms of questions asked, inputs, outcomes, and common bugs.
- Describe the relationship among identity, credential, authenticator, session/token, principal, permission, and resource.
- Trace a request from login to API access, identifying where trust boundaries are established and verified.
- Recognize why a successful login, MFA, or carrying a valid token is still insufficient to read/modify arbitrary data.
- Design and verify **deny by default**, **least privilege**, and object-level authorization checks.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, authentication is studied from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity linking, and account recovery. This lesson builds the overall model to understand how those mechanisms serve the AuthN step and connect safely to AuthZ decisions. Deeper mechanisms are explored separately; the focus here is separating responsibilities and avoiding confusion when building access flows.

## 2. Two Different Security Questions

**Authentication** answers: *"Which subject is interacting, and is the authentication evidence trustworthy enough?"* For example, the server checks a password, a WebAuthn/passkey response, an MFA code, a client certificate, or an established and still-valid session. After authentication, the system can construct an **authenticated principal**: a representation of the verified identity within the request's context.

**Authorization** answers: *"Is this known subject allowed to perform a specific action on a specific resource in the current context?"* For example, user A can view A's invoices but cannot modify B's invoices; a support agent can view details needed to resolve a ticket, but cannot export all customer data.

| Perspective | Authentication — AuthN | Authorization — AuthZ |
|---|---|---|
| Core question | Who is making the request? Is there valid authentication evidence? | Is this subject allowed to perform this action on this resource? |
| Typical inputs | Credential, authenticator, session cookie, access token, authentication result from IdP | Authenticated principal, action, resource, policy, ownership relationships, context |
| Outcome | Authentication success/failure; may establish a session or security context | Permit/deny and sometimes additional constraints |
| Scope | Binds a request to a trusted identity/subject at the request level | Restricts permissions over APIs, operations, data objects, or features |
| Example failures | Wrong password, wrong MFA code, expired session, invalid token | Valid account without edit permission, not the owner, exceeding delegated scope |
| Testing question | Can an attacker impersonate or hijack someone else's session? | Can a logged-in user access data/actions beyond their permissions? |

A user can **authenticate properly** yet still be **denied access**. Conversely, a rule permitting access to a public resource may allow an anonymous request; in that case AuthZ still makes a decision, without requiring AuthN.

**Further distinguishing three closely related concepts:**

1. **Identification:** the user enters the username "alice"; so far this is only the claim "I am Alice."
2. **Authentication:** the user proves they control the authenticator/credential bound to Alice's account.
3. **Identity proofing:** a separate process to verify legal information or a real-world human. A valid login account by itself does not prove the account holder is a verified real-world individual.

## 3. Components in an Access Decision

Consider an invoice-viewing API in a commercial application:

| Component | Role in the Example |
|---|---|
| **Subject / principal** | The authenticated user with a stable internal identifier, such as userId = U123 |
| **Credential / authenticator** | Password, passkey, security key, certificate, or other authentication evidence used at login |
| **Session / token** | How the server recognizes which session/identity subsequent requests belong to; validity checks must still be enforced |
| **Action** | read, create, update, delete, approve, export…; for this request, read |
| **Resource** | Invoice INV-42, with ownerId = U123, status, and its own attributes |
| **Policy** | For example, "owners can read their own invoices; finance staff can only read within their assigned scope" |
| **Context** | Currently selected organization/tenant, time, device, recent authentication level, or business state if required by policy |
| **Enforcement point** | The API/service/database layer enforcing permit/deny decisions, independent of whether the UI hides a button |

We can describe the AuthZ decision conceptually:

~~~text
decision = authorize(principal, action, resource, context, policy)
decision ∈ {PERMIT, DENY}
~~~

A policy may require additional conditions, such as forcing **re-authentication** or **step-up MFA** before a large transfer. In that case, AuthZ requires a higher authentication assurance level; merely having completed the initial AuthN step does not automatically satisfy the new condition.

**Trust boundary:** browsers, mobile apps, and client-sent values (userId in URL, ownerId field in JSON, self-asserted role, button states) all reside on the **untrusted** side. Only server components may validate sessions/tokens, attach the principal, and make permission decisions based on trusted data and policies.

## 4. Example: Logged In Yet Still Disallowed from Reading Someone Else's Invoice

Suppose the application has two users, An (U123) and Bình (U456). An logs in validly and sends a request:

~~~http
GET /api/invoices/INV-42
Cookie: session=<session-of-An>
~~~

The server validates the session and determines principal = U123. In the database, invoice INV-42 has ownerId = U123. Policy allows it: **AuthN succeeds, AuthZ succeeds**, and the API returns the data.

Now An changes the resource ID to INV-99, which belongs to Bình:

~~~http
GET /api/invoices/INV-99
Cookie: session=<session-of-An>
~~~

An's session **is still valid**, so AuthN continues to succeed. However, because INV-99's ownerId is U456, the AuthZ check must deny it. If the API only checks "is the user logged in?" and returns the invoice by ID, that is **Broken Object Level Authorization (BOLA)**, commonly referred to as **IDOR (Insecure Direct Object Reference)** in cases where object references lack permission checks.

Making IDs hard to guess, using UUIDs, renaming fields, hiding links, or setting role = USER does not replace **per-object** permission checks. The API must handle cases where a user alters URLs/IDs, calls endpoints directly, or bypasses the UI completely.

## 5. Complete Flow: From Login to Each API Request

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant Auth as Authentication service
    participant API as API
    participant Policy as Policy evaluator
    participant DB as Database

    User->>Browser: Enter credentials / use passkey
    Browser->>Auth: Send authentication evidence over TLS
    Auth->>Auth: Check credentials, MFA, and risk
    alt Authentication failed
        Auth-->>Browser: Reject login
    else Authentication succeeded
        Auth-->>Browser: Establish secure session
        Browser->>API: GET /invoices/INV-42 + session cookie
        API->>Auth: Validate session
        Auth-->>API: Principal U123
        API->>DB: Read invoice attributes and tenant
        DB-->>API: ownerId, tenantId, status...
        API->>Policy: Allowed to read(INV-42)?
        alt Insufficient permissions
            Policy-->>API: DENY
            API-->>Browser: 403 or 404 per policy
        else Authorized
            Policy-->>API: PERMIT
            API-->>Browser: 200 + authorized data
        end
    end
~~~

The diagram illustrates server-side sessions; when self-contained tokens are used, the API typically validates the token at the API itself or a shared security layer. Regardless of how identity is transported, two checks always exist:

1. **Verifying principal trustworthiness:** does the session cookie resolve to a valid session? Does the access token have a valid signature and required attributes? Is the session/token expired, revoked, or unsuitable for this API?
2. **Checking permission for the current request:** is the principal allowed to invoke this action on this resource under the current tenant, state, and conditions?

Permission check results from login time should not be treated as permanent permissions for all future requests: permissions, roles, ownership, and resource state can all change while a session remains active.

### Why Don't Sessions/Tokens Automatically Grant All Permissions?

- **Session cookies** are reference values or mechanisms tying a request to a session. They are only trustworthy when the server checks validity, expiration, and session status; stolen cookies can be abused like bearer secrets without appropriate protections.
- **Access tokens** typically represent delegated access granted to a client or principal within a defined scope. The API must verify that the token was issued by a trusted party, is intended for this specific API, is still valid, and meets security requirements. A valid token does not automatically grant access to every data object.
- **ID tokens in OpenID Connect (OIDC)** primarily convey information about the authentication event and user to the intended client; ID tokens should not be used instead of access tokens to call APIs.
- **OAuth 2.0** is an access delegation/authorization framework. When a standardized login authentication layer is needed on top of OAuth, OIDC is typically used. An OAuth scope can restrict what a client app may do, yet ownership and business-policy checks on resources are still required.

For JWT access tokens, typical validation includes trusted algorithm/signature verification, issuer (iss), audience (aud), expiration (exp), not-before (nbf) if present, as well as relevant application constraints. **Decoding** a JWT payload does not mean **verifying** the token; claims sent by a client cannot be trusted before full verification.

## 6. How Authorization Is Implemented

Not every system uses a single policy model. Models are often combined:

| Model | Based On | Example | Limitations to Watch |
|---|---|---|---|
| **RBAC** — Role-Based Access Control | Assigned roles and permissions | ADMIN manages users; ANALYST views summary reports | Having a role does not imply access to every invoice across every tenant |
| **ABAC** — Attribute-Based Access Control | Attributes of principal, resource, action, context | Only users in the same tenant can view reports while the project is open | Attributes must come from trusted sources and stay updated when changed |
| **ReBAC** — Relationship-Based Access Control | Relationships between subjects and objects | Owner, group member, document collaborator | Real relationships must be verified server-side; do not trust client-supplied IDs |
| **Explicit permissions** | Set of granted actions | invoice:read, invoice:approve, user:invite | General operation permissions may still require object-level data constraints |

In **multi-tenant** systems, you must evaluate both action permissions and **tenant boundaries**. For example, a support agent in tenant T1 may hold invoice:read, yet still must not read invoices belonging to tenant T2. Changing a tenantId header or parameter to T2 on the client must never be accepted as proof of T2 membership.

**Implementation principles:**

- **Deny by default:** if no explicit allow rule matches, the result is DENY.
- **Least privilege:** grant only the minimum permissions needed for the job; separate read, edit, approve, and export permissions when risk levels differ.
- **Server-side enforcement:** enforce checks at the server/API and appropriate data layers; hiding UI buttons is UX only, not a security mechanism.
- **Check per action and object:** verify at every endpoint/operation and each record or dataset; for list queries, filter by permissions directly in the query rather than fetching everything and returning it.
- **Never trust self-asserted metadata:** client-sent role, userId, or tenantId only describe the request; the server derives identity/permissions from the security context or controlled data sources.
- **Updates and revocation:** role changes, account lockouts, or permission revocations need a clear enforcement strategy for active sessions, permission caches, and unexpired tokens.

## 7. Java Example: Blocking Access at Both the API Route and Data Object

The Spring Security snippet below illustrates two layers of checks. Route configuration requires **authenticated** status; the business service further verifies **ownership**. Types like AccountPrincipal, Invoice, and InvoiceRepository are hypothetical application types.

~~~java
// Configuration: every request to invoices must have a valid principal.
@Bean
SecurityFilterChain security(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(registry -> registry
            .requestMatchers("/api/invoices/**").authenticated()
            .anyRequest().denyAll())
        .build();
}

@RestController
class InvoiceController {
    private final InvoiceService service;

    InvoiceController(InvoiceService service) {
        this.service = service;
    }

    @GetMapping("/api/invoices/{invoiceId}")
    InvoiceDto getInvoice(
            @AuthenticationPrincipal AccountPrincipal principal,
            @PathVariable UUID invoiceId) {
        return service.readInvoice(principal.accountId(), invoiceId);
    }
}

@Service
class InvoiceService {
    private final InvoiceRepository repository;

    InvoiceService(InvoiceRepository repository) {
        this.repository = repository;
    }

    InvoiceDto readInvoice(UUID authenticatedAccountId, UUID invoiceId) {
        Invoice invoice = repository.findById(invoiceId)
            .orElseThrow(ResourceNotFoundException::new);

        // Object-level AuthZ: do not infer permission solely from being logged in.
        if (!invoice.ownerAccountId().equals(authenticatedAccountId)) {
            throw new AccessDeniedException("Not allowed to read this invoice");
        }

        return InvoiceDto.from(invoice);
    }
}
~~~

In a real application, the AccountPrincipal object must be created from a trusted authentication mechanism; routes must be protected by the proper security chain configuration. You must securely handle remaining endpoints (POST, PATCH, DELETE, export), tenant permissions, business rules, and sensitive details in error messages. When using cookie-based authentication, you must account for **CSRF** and appropriate cookie settings (Secure, HttpOnly, SameSite per flow); when using tokens, protect storage, transport, and token lifecycle. Never disable default protections just to make an example snippet run quickly.

You can push checks down into the query to reduce the risk of fetching the wrong object and to support list queries as well:

~~~sql
-- authenticatedAccountId is taken by the server from the principal, not from body/URL.
SELECT id, amount, currency, issued_at
FROM invoices
WHERE id = :invoiceId AND owner_account_id = :authenticatedAccountId;
~~~

With complex policies (administrators, sharing, tenants, departments), queries and policy layers must fully express all permitted exceptions; never simplify to "if role is ADMIN, skip all tenant checks."

## 8. Distinguishing Response Codes and Error Handling

| Situation | Typically Appropriate Response | Reason |
|---|---|---|
| API requires login, but valid authentication info is missing or invalid | **401 Unauthorized** | Valid authentication is needed; HTTP authentication may include WWW-Authenticate |
| Valid principal, but lacks permission to perform the operation | **403 Forbidden** | AuthN succeeded; AuthZ denied |
| Resource does not exist | **404 Not Found** | Resource not found |
| Want to avoid revealing the existence of a resource the caller is not allowed to know about | May return **404** instead of **403** under a consistent policy | Reduces information leakage from distinguishing whether an ID exists |
| Only allowed to view rows from tenant A, yet list query also returns tenant B | **AuthZ bug despite HTTP 200** | Do not check only status codes; test the actual returned data |

The HTTP standard name "401 Unauthorized" is misleading because 401 typically reflects **unauthenticated / invalid authentication**, whereas 403 reflects **access denied**. In the UI, the system may redirect users to a login screen or show a friendly message, but the API still needs consistent error semantics.

## 9. Attack Patterns and Corresponding Protections

| Risk | Which Layer Does It Target? | Core Countermeasures |
|---|---|---|
| Credential stuffing, password guessing | AuthN | Rate limiting, anomaly detection, strong passwords stored with proper password hashing, MFA |
| Phishing, OTP or session theft | AuthN / session maintenance | Prefer phishing-resistant passkeys/WebAuthn for suitable contexts, session protection, login origin binding and verification |
| Replay of login evidence or stolen tokens | AuthN / session maintenance | Challenge/nonce when protocol requires, TLS, short-lived tokens, lifecycle control and session/token revocation |
| Using a token issued for another service | Identity verification at the API | Verify issuer, audience, signature, expiration, and protocol bindings |
| BOLA/IDOR: changing invoiceId to read others' data | Object-level AuthZ | Verify ownership/relationships/permissions on **every** object |
| Horizontal privilege escalation (user A gets user B's data) or vertical (USER performs ADMIN actions) | AuthZ | Check both data scope and operation permissions, deny by default |
| Cross-tenant access | AuthZ and data isolation | Verify tenant membership, enforce tenant binding in policies and queries |
| Confused deputy: a high-privilege service acts on behalf of an under-privileged request | Service-to-service AuthZ | Separate service identity from delegated user; bind permissions per object/action and never use service privileges to bypass caller checks |

**MFA does not fix AuthZ bugs.** Even if An used a passkey and multiple authentication factors, An still cannot read Bình's data without permission. Similarly, obscuring IDs or checking on the frontend does not replace backend identity verification and access decisions.

## 10. Testing Matrix for an API

For endpoint GET /api/invoices/{invoiceId}, suppose U123 owns INV-42, U456 owns INV-99, and no cross-sharing policy exists. When testing, vary **who calls**, **what action is called**, and **which object**:

| Caller | Resource / State | Expected Result |
|---|---|---|
| Anonymous | INV-42, endpoint requires authentication | 401 |
| U123, valid session | INV-42 owned by U123 | 200, only permitted fields |
| U123, valid session | INV-99 owned by U456 | 403 or 404 per policy |
| U123, expired/revoked session | INV-42 | 401 |
| U456, valid session | INV-42 owned by U123 | 403 or 404 per policy |
| Read-only user | PATCH /api/invoices/INV-42 | 403, no data modified |
| U123 in tenant T1 | Invoice in tenant T2 even with exact ID | Denied, no data leaked |

When expanding tests, also try: calling the API directly without the UI; altering path/query/body IDs; swapping tenantId; using an access token with a different audience; using an expired token; revoking permissions while a session is active; list queries, exports, and nested endpoints. Inspect **the actual data returned**, system side effects, and event logs—do not rely solely on HTTP status codes.

## 11. Thought Process When Designing a New Flow

Before building an endpoint or sensitive action, answer in order:

1. **Who is the principal?** A user identity, service account, or third-party app? Are anonymous requests allowed?
2. **What AuthN evidence is sufficient?** Are sessions/tokens validated for current validity? Does the operation require recent re-authentication or MFA?
3. **What are the resource and action?** "Allowed to use the invoices feature" is too broad; specify "allowed to read invoice X" or "allowed to approve invoice X."
4. **Where do permissions come from?** Which trusted source provides roles, permissions, ownership/sharing relationships, tenant, and business state?
5. **Where is the policy enforced?** Do direct paths, background jobs, export APIs, and secondary services produce the same check result?
6. **What happens when evidence or permission is missing?** Deny by default; return appropriate 401/403/404; avoid leaking resources or sensitive info in errors.
7. **What changes while a session is alive?** If an account is locked or permissions are revoked, how does the system update its decision?

## 12. Key Takeaways

- **Authentication verifies identity/request origin; authorization decides the scope of actions on resources.** They are linked but do not replace each other.
- **Credentials, MFA, passkeys, certificates, sessions, and tokens prove or carry authentication context**; assurance depends on verification mechanisms and their corresponding lifecycle.
- **A valid principal may still be unauthorized** to perform an operation, access an object, or cross a tenant boundary.
- **Protections must live in the backend and apply to every action and every protected object.** All client-supplied claims must be verified.
- **Design starts from trust boundaries and explicit permission policies**: deny by default, least privilege, timely revocation, and testing cross-access cases.

When these two decisions are properly separated, the system can upgrade authentication methods (such as moving from passwords to passkeys) while keeping authorization principles intact; likewise, it can change roles, ownership, or tenants without conflating them with login success or failure.
