# Identity Claims and Resource Access Authorization Decisions

## 1. Why Does Verifying a JWT Not Equal Granting Authorization?

In a system using JSON Web Tokens (JWT), an access token can help an API identify **who or which application is calling**, **who issued the token**, **which API it is intended for**, **whether it is still valid**, and **what permissions are declared in the token**. However, a JWT that is valid in terms of signature and timestamps **does not automatically allow** every operation on every resource.

Three questions must be distinguished:

1. **Authentication:** Is the presented credential valid, and who is the verified principal?
2. **Authorization:** Is that principal allowed to perform a specific action on a specific resource in the current context?
3. **Policy enforcement:** Where and how does the API check the authorization decision before reading, modifying, deleting, or exposing a resource?

For example, a signed-in employee has a valid access token and permission to read invoices. That still does not prove they are allowed to read **another company's invoice**, **an invoice belonging to a restricted department**, or **an invoice locked by a business rule**.

Foundational rule:

> **A JWT provides verified statements (claims) within a trust boundary; access decisions must combine those claims with current policies and resource data.**

The principles in this article apply to APIs, web applications, internal services, and distributed architectures in general; they do not depend on a specific programming language or framework.

## 2. What Are Claims and What Should Be Trusted?

A claim is an attribute declared in the JWT payload. Claims can describe:

- **Issuer:** which system makes this statement.
- **Subject:** the user, service account, or entity represented by the token.
- **Intended target:** which API or service is allowed to accept the token.
- **Time:** the interval during which the token is valid.
- **Granted permission scope:** for example, permission to read invoices.
- **Identity context:** for example, the active organization, client application, or login session.

A JWT may be protected by a signature or encryption depending on the configuration used. In the case of a **signed** JWT access token, the signature helps the recipient verify integrity and the signing source against a trusted key. A signature **does not turn every claim value into an always-true business decision**. For example, an employee's permissions may have been revoked after the token was issued.

### 2.1. Example Access Token for an Invoice API

Suppose an authentication system issues an access token for an invoice management API. The following example shows a **decoded header and payload**, not a complete token, and contains no usable signature.

Example header for a system using a typed JWT access token profile:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "signing-key-01"
}
~~~

Example payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-8472",
  "aud": "https://api.example.test/invoices",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893456000,
  "jti": "token-6f8d9a",
  "client_id": "billing-portal",
  "scope": "invoice:read invoice:create",
  "tenant_id": "company-a",
  "roles": ["billing_reader"]
}
~~~

The values, URLs, timestamps, and claim names above are for illustration only. Specifically, claims such as **tenant_id** and **roles** are conventions of the example system, **not standard authorization claims present in every JWT**.

| Claim | Meaning and Proper Usage |
| --- | --- |
| **iss** (issuer) | The token issuer. The API must match this against a configured trusted issuer. |
| **sub** (subject) | The principal identifier within the issuer's context. The **(iss, sub)** pair is usually a safer identification basis than using **sub** alone. Do not assume **sub** is always a human user; it may be a service account. |
| **aud** (audience) | The intended recipient. The API must only accept tokens whose audience matches that API; the value may be a string or an array according to JWT rules. |
| **iat** (issued at) | Issuance timestamp; helps check token age and session policies, and does not by itself prove the token is still valid. |
| **nbf** (not before) | The token must not be used before this time. |
| **exp** (expiration time) | Expiration timestamp. Expired tokens must be rejected, optionally allowing a small clock skew per policy. |
| **jti** (JWT ID) | Token identifier if provided by the issuer; can support tracing or revocation lists. Does not replace signature and authorization checks. |
| **client_id** | The client application associated with the token under the issuance contract; not synonymous with user identity. |
| **scope** | List of granted permission scopes. In some OAuth profiles, this is a space-delimited string; the API must check each item **exactly**. |
| **roles** | Application-defined roles, such as invoice viewer. Specific permissions must be derived according to policies controlled by the API or authorization system. |
| **tenant_id** | The token's organization/tenant context by custom convention; must be cross-checked against the resource and current membership. |

**Registered claims in JWT** (such as **iss**, **sub**, **aud**, **exp**, **nbf**, **iat**, **jti**) have meanings defined in the JWT standard. Claims such as **roles**, **permissions**, **tenant_id**, **groups**, **scp**, or other business fields only have meaning when the system agrees on a data contract, value types, and interpretation rules. Never assume that two issuers using the same claim name share the same semantics.

### 2.2. Three Levels of Trust to Separate

| Level | Question | Conclusion That Can Be Drawn |
| --- | --- | --- |
| **Received input** | What payload is in the JWT string sent by the client? | Not yet trustworthy; anyone can craft or modify a JWT string. |
| **Verified token** | Do the signature, issuer, audience, timestamps, algorithm, and token type meet requirements? | You can trust that the statements in the token came from a valid issuer for the checked purpose. |
| **Evaluated access policy** | Does the principal have permission for this action and resource right now? | Only now is there a basis to decide **ALLOW** or **DENY**. |

Simply **Base64URL-decoding to read the payload** is not JWT verification. Claim data must only be used **after** the token has passed all required verification steps.

## 3. How Do Identity Claims Differ from Authorization Claims?

**Identity claims** answer the question "who is this principal according to the issuer?". **Authorization-related claims** describe "what capabilities or roles were granted at issuance time?". They serve two different purposes.

### 3.1. Identifying a Principal Does Not Grant Permissions

Suppose an API has verified:

~~~text
iss = https://identity.example.test
sub = user-8472
~~~

The API can use this pair to map to an internal account. However, it must not infer that "being signed in means permission to read all invoices." A signed-in user can still be denied access to individual resources.

In a service-to-service call, **sub** may represent a service identity or non-human entity. When an operation requires a specific human user, the API must verify that the token actually represents an allowed principal type; merely checking that the **sub** field exists is not enough.

### 3.2. Scope, Role, and Permission Have Different Meanings

| Concept | Example | How to Interpret |
| --- | --- | --- |
| **Scope** | **invoice:read** | Capability granted to the token for a given API/context. A scope does not implicitly grant access to every individual object. |
| **Role** | **billing_reader** | A group of responsibilities within an organization; the API or authorization service maps roles to specific permissions. |
| **Permission** | **invoice.read** | Granular capability defined by the system, typically tied to an action. |
| **Resource attributes** | **invoice.tenant_id**, **invoice.owner_id** | Data used to evaluate policy at access time; must be fetched from a trusted resource source. |
| **Context attributes** | Timestamp, session type, account status | Additional conditions determining whether the operation is allowed. |

For example, the scope **invoice:read** states that the token is allowed to *request* an invoice-reading operation within the granted scope. To read invoice **INV-100**, the API still needs to determine which organization the invoice belongs to, whether the caller is an active member of that organization, and whether policy allows viewing that specific invoice.

**Do not check scopes using substring matching.** For instance, checking whether the scope string contains **read** may falsely match another permission. Split according to the format committed by the issuer and match scope names exactly. Similarly, role names must be mapped according to internal policy rather than inferring permissions just because a role string sounds powerful.

### 3.3. Claims Are a Snapshot at Issuance Time

Suppose employee **user-8472** is granted the **billing_reader** role at 09:00 and removed from the company at 09:10, while the token expires at 09:30. If the API only looks at the role packed inside the JWT, the employee could continue accessing data until the token expires.

Therefore, for rapidly changing permissions or sensitive resources, consider checking **current membership status and permissions** at a trusted authorization service or database. Short-lived JWTs narrow the exposure window, but **they do not provide immediate revocation**.

## 4. Decision Flow for Accessing a Resource

A secure API typically needs to execute the following steps in order:

1. **Extract access credentials:** read the access token from the designated channel, typically the HTTP **Authorization: Bearer** header; do not trust user identifiers arbitrarily sent by the client in the body or query.
2. **Verify the token:** check the signature using a key belonging to a trusted issuer, allowed algorithms, issuer, audience, token type/profile, timestamps, and additional system requirements.
3. **Construct the internal principal:** extract identity and context from **verified claims**; map the subject to the appropriate account model.
4. **Check action request permission:** does the scope or permission allow this type of operation?
5. **Locate and verify the resource:** fetch the resource from a trusted data source; check owner, organization, status, and related constraints.
6. **Evaluate policy at request time:** combine principal, current permissions, action, resource, and context; default to **DENY** if required facts are missing.
7. **Enforce the result:** only read, modify, delete, or return data after the policy returns **ALLOW**.

~~~mermaid
flowchart TD
    A["API request with access token"] --> B{"Valid JWT for this API?"}
    B -- "No" --> C["401 Unauthorized"]
    B -- "Yes" --> D["Construct principal from verified claims"]
    D --> E["Fetch resource and current permission data"]
    E --> F{"Policy allows this action?"}
    F -- "No" --> G["403 Forbidden or 404 per hiding policy"]
    F -- "Yes" --> H["Execute action, return result"]
~~~

In HTTP, **401 Unauthorized** typically indicates that the request lacks valid authentication credentials or the token was rejected; **403 Forbidden** typically indicates the caller is identified but lacks sufficient permissions. Some APIs intentionally return **404 Not Found** to avoid disclosing the existence of resources the caller is not allowed to know about. Response codes must be consistent with the API's contract and security policy.

## 5. Building Policies: Principal, Action, Resource, Context

A common way to express a decision is based on four components:

**ALLOW/DENY = Policy(Principal, Action, Resource, Context)**

Where:

- **Principal:** the subject identified by **iss + sub**, principal type, active organization, and associated permissions.
- **Action:** a specific operation such as **invoice.read**, **invoice.create**, or **invoice.approve**.
- **Resource:** which invoice, which organization it belongs to, who owns it, and what state it is in.
- **Context:** current membership status, session assurance level, business conditions, or additional restrictions.

Example policy for reading an invoice:

~~~text
ALLOW invoice.read IF AND ONLY IF:
    token is valid for the invoice API
    AND token has scope "invoice:read"
    AND account is still an active member of the tenant
    AND invoice.tenant_id = verified tenant for the request
    AND (
        invoice.owner_id = principal's internal account
        OR member holds active "invoice_auditor" role
    )
    AND invoice.state != "SEALED"

All other cases: DENY
~~~

Here, **owner_id** comes from the invoice record, the active role comes from a system-controlled authorization source, and the token's tenant is used only under a trusted issuance contract. If multiple sources provide conflicting information, the policy must define how to resolve it; the safest behavior is to deny when authorization cannot be determined.

### 5.1. Distinguishing Authorization Models

- **RBAC (Role-Based Access Control):** decisions based on roles, e.g., an auditor can read invoices within their organization. Suitable for grouping duties, but single roles are often too coarse-grained for per-resource permissions.
- **ABAC (Attribute-Based Access Control):** combines attributes of principal, action, resource, and context, e.g., viewing only invoices in the same tenant that are not sealed.
- **Relationship/ACL:** checks ownership, membership, sharing relationships, or a resource's access control list.

These models can be combined. A JWT can carry some input attributes, while **policies and resource state may live outside the token**. You should not stuff an entire complex permission graph into a long-lived JWT and treat it as the sole source of decisions.

### 5.2. Multi-Tenant Example

An invoice management system has two organizations, **company-a** and **company-b**. The API receives a request:

~~~http
GET /tenants/company-b/invoices/INV-100 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

Suppose the token is valid, but the claim has **tenant_id = company-a**. The API must block access to **company-b**'s invoice, even if the token has the **invoice:read** scope or the **billing_reader** role. Never take the tenant solely from a client-controlled URL path to override the verified tenant scope.

Conversely, if the token specifies **company-a** and the URL is also **company-a**, that is **still not sufficient**: the resource might not belong to that tenant, membership might have been revoked, or the invoice might be restricted by status or ownership.

If a user has permissions in multiple tenants, the system must define an explicit tenant-context selection mechanism, trusted sources for membership, and cross-checking rules. Do not assume that permissions in one tenant automatically apply to another tenant.

## 6. Pseudocode: Checking Invoice Read Permission in an API

The following example expresses a language-independent algorithm. The **validateAccessToken** function is assumed to have performed **full** checks on signature, issuer, audience, algorithm, timestamps, and access token profile per configuration—not merely decoding the payload.

~~~text
function readInvoice(request):
    token = extractBearerToken(request.headers.Authorization)

    verified = validateAccessToken(
        token,
        trustedIssuer = "https://identity.example.test",
        expectedAudience = "https://api.example.test/invoices",
        allowedAlgorithms = ["RS256"],
        requiredTokenProfile = "at+jwt"
    )

    if verified.failed:
        return HTTP 401

    claims = verified.claims
    principal = resolvePrincipal(claims.iss, claims.sub)
    if principal is null:
        return HTTP 403

    if not containsExactScope(claims.scope, "invoice:read"):
        return HTTP 403

    requestedTenant = request.path.tenantId
    if requestedTenant != claims.tenant_id:
        return HTTP 404

    invoice = loadInvoice(requestedTenant, request.path.invoiceId)
    if invoice is null:
        return HTTP 404

    membership = loadCurrentMembership(principal, requestedTenant)
    if membership is null or not membership.active:
        return HTTP 403

    if not policyCanReadInvoice(principal, membership, invoice):
        return HTTP 403

    return HTTP 200 with invoice
~~~

**Limitations of this example:** the **requiredTokenProfile = "at+jwt"** check is only appropriate when the issuing system commits to using that profile. Other systems must enforce access-token distinguishing markers according to their own contract. Returning **404** on a tenant mismatch is a resource-hiding choice; another API might return **403** if policy requires. The pseudocode also omits infrastructure error handling, auditing, and data transactions.

In particular, **write or modify** operations must apply equivalent checks directly at the point where data is mutated. Do not protect only the UI page, the resource listing, or a separate "check permission" endpoint while skipping authorization on the execution endpoint.

## 7. Validating Tokens Properly Before Using Claims

A token with plausible-looking authorization claims must still be rejected if it fails verification requirements. Critical checks include:

| Check | Reason |
| --- | --- |
| **Trusted key source and signature** | Accept only keys securely bound to a trusted issuer; never use arbitrary keys specified by the token or client. |
| **Allowed algorithm list** | Block tokens using unconfigured algorithms, insecure algorithm choices, or key-type confusion. Never accept unsigned tokens when the API requires signed JWTs. |
| **iss** | Tokens not issued by an issuer designated for this system must be rejected. |
| **aud** | Access tokens issued for another service must not be replayed against this API, even from the same issuer. |
| **exp, nbf, and time limits** | Expired, not-yet-valid, or time-policy-violating tokens must be rejected; clock skew must be bounded. |
| **Token purpose and type** | Client login tokens, refresh tokens, or other credential types must not be automatically accepted as API access tokens. |
| **Contract-required claims** | Validate types, formats, and valid value sets for tenant, scope, client, or any claim the API actually relies on. |

**ID tokens and access tokens serve different purposes.** In OpenID Connect, an ID token is intended for the client application to confirm login information; resource APIs must require an access token issued specifically for that API under the corresponding contract. Do not assume that "both are JWTs with valid signatures" makes them interchangeable.

**Signed JWT payloads are usually readable.** Signing does not mean encryption. Avoid putting passwords, secrets, sensitive data, or unnecessary information into claims; use HTTPS and avoid logging tokens in logs, URLs, or analytics tools.

For signing keys published via a public key set, the **kid** field should only select a key **within an already-trusted set**. Never fetch and trust a key URL from inside an untrusted token. Key rotation must also maintain key-source controls and algorithm policies.

## 8. Decision Scenarios: One Token, Multiple Outcomes

Suppose an API has the following rules: the user must have scope **invoice:read** and be an active member of the tenant; owners may read their own invoices, holders of the active **invoice_auditor** role may read other invoices in the same tenant, and **SEALED** invoices may not be read via normal operations.

| Request | Decisive Facts | Example Outcome |
| --- | --- | --- |
| Employee reads their own invoice in **company-a** | Valid token, matching audience, matching scope; active membership; resource in same tenant and unsealed. | **ALLOW** |
| Employee reads someone else's invoice in **company-a** | Valid token, matching scope, but not the owner and no active auditor role. | **DENY (403)** |
| Admin of **company-a** reads a **company-b** invoice | Role may be powerful, but the resource is outside the allowed tenant. | **DENY (403 or 404)** |
| Owner reads a **SEALED** invoice | Identity and scope match, but resource-state rules forbid access. | **DENY (403)** |
| Authorized user reads with an expired access token | Token fails timestamp verification. | **Authentication rejected (401)** |
| Client sends a token intended for another API | **aud** does not match the invoice API. | **Authentication rejected (401)** |
| Employee's membership was revoked after token issuance | Old role claim remains, but current membership data disallows access. | **DENY (403)** |
| Service account calls an employee-only API | Token may be valid, but principal type does not satisfy business policy. | **DENY (403)** |

The HTTP status codes are typical choices, not a mandatory mapping for every system. What is invariant is **never executing an operation without proper authorization evidence**.

## 9. Common Authorization Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Decoding payload and immediately using **sub**, **roles** | Callers can forge claims if the token is unverified. | Fully verify the token before building the principal. |
| Checking signature only, skipping **aud** or **iss** | Tokens issued for other apps/services can be misused. | Bind issuer and audience per API. |
| Treating **authenticated = authorized** | Signed-in users can access unauthorized resources. | Check action and resource at every sensitive operation. |
| Treating **scope = permission on all objects** | Reading/modifying resources belonging to other users or organizations. | Combine scope with ownership, tenant, and resource policy checks. |
| Trusting arbitrary **tenant_id** or **user_id** in URL/body | Cross-tenant bypass or principal impersonation. | Use verified identity and cross-check resource data from a trusted source. |
| Trusting JWT-embedded roles until expiration | Users with revoked permissions can keep operating. | Limit token lifetime; check current permissions or revocation mechanisms as needed. |
| Checking permissions in the UI while forgetting the API | Direct API calls bypass access controls. | Enforce authorization in the backend at data access and mutation points. |
| Accepting ID tokens as access tokens | Wrong-purpose tokens used to access APIs. | Distinguish token profile, audience, and purpose. |
| Allowing by default when role, scope, or permission data is missing | Data/infrastructure errors escalate privileges. | **Deny by default**, log errors, and handle missing data explicitly. |
| Embedding overly sensitive data in claims | Information exposure because signed JWTs are not encrypted. | Include minimal claims and protect transport/storage. |

### 9.1. How Should Permission Changes Be Handled?

Techniques can be combined depending on business needs:

- **Short-lived access tokens:** reduce how long stale claims remain accepted; do not provide immediate revocation.
- **Centralized status checks at request time:** query current permission data/decisions for critical operations.
- **Token revocation or blocking:** use token IDs or session state per system mechanism, weighing storage cost and latency.
- **Policy/permission versions:** compare the permission version in the token against a server-controlled version when detecting changes.
- **Introspection or reference tokens:** suitable when centralized token status checks are required; not every access token needs or supports this.

There is no single option for every product. Financial APIs or administrative operations may require near-real-time permission updates, whereas accessing less sensitive content may tolerate a short delay matching the access token lifetime.

## 10. Designing a Claims Contract and Testing Decisions

When building systems that issue and consume JWTs, clearly define:

1. **Which issuers and audiences are accepted?** Which APIs use the token, and how are access tokens distinguished from other token types?
2. **What type of entity is the principal?** User, service account, or delegated actor; how **(iss, sub)** maps to an internal account.
3. **Which claims are guaranteed by the issuer?** Data types, value sets, scope formatting, required claims, and handling of unrecognized values.
4. **Which source determines current permissions?** Token roles, authorization database, policy service, ownership relations, or a combination.
5. **What are the resource boundaries?** Owner, tenant, resource state, and business constraints that can alter the outcome.
6. **What are the denial and logging rules?** When to return 401/403/404; log decisions with the minimum necessary identifiers without exposing full JWTs.

A meaningful authorization test suite must cover **both allowed and denied cases**:

~~~text
Valid token + valid scope + valid resource        -> ALLOW (if policy permits)
Valid token + missing scope                       -> DENY
Valid token + wrong tenant                        -> DENY
Valid token + another user's resource             -> DENY unless special permission exists
Valid token + revoked membership                  -> DENY per current policy
Valid token + forbidden resource state            -> DENY
Expired token / wrong issuer / wrong audience     -> reject token
Missing required token                            -> reject authentication
~~~

Tests should target the **actual endpoints that read or mutate resources**, not just role-checking helpers, to catch missing object-level authorization.

## 11. Key Takeaways

- **sub** answers who the issuer declares the principal to be; **scope**, **roles**, or **permissions** only provide inputs to policy.
- **iss**, **aud**, signature, timestamps, and token purpose must be valid **before** the API trusts any claims.
- **Valid JWT ≠ valid access permission**: authorization depends on action, resource, tenant, and current context.
- Authorization must be evaluated **per resource** in the API, especially across user and organization boundaries.
- Claims can become stale; token lifetime, revocation, and live permission checks must match the sensitivity level.
- When sufficient evidence to permit access is lacking, **deny by default** and execute only when the policy returns **ALLOW**.

**Standards references:** RFC 7519 (JSON Web Token, defining registered claims); RFC 8725 (JWT Best Current Practices, secure validation principles); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens, for systems adopting this profile); RFC 6750 (OAuth 2.0 Bearer Token Usage, carrying bearer tokens and related error responses). Always verify against the token issuance contract and authorization policy of the actual system.
