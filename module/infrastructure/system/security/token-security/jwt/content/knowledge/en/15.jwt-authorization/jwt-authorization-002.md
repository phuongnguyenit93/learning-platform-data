# Representing Scope, Role, and Permission Under an Application Contract

## 1. The Problem: All Authorization Info, Yet Not the Same Meaning

A system using JSON Web Tokens (JWT) often needs to express what an access token is allowed to request. Three common concepts are **scope**, **role**, and **permission**. All three can appear in JWT claims, yet **they are not three interchangeable ways of writing the same privilege**.

Suppose an invoice management application has these requirements:

- The payment portal may only call APIs within the scope granted to the client application.
- Accounting staff hold roles suited to their job within an organization.
- Users may only view, edit, or approve specific invoices permitted by business policy.
- When a person's permissions are revoked, the API must handle the risk of still-valid tokens carrying stale permissions.

If the system collapses everything into a single claim **role = admin**, the API can barely answer: admin of **which organization**, allowed to perform **which actions**, on **which resources**, via **which client application**, and under **which policy**?

Therefore, a key part of **JWT and Authorization** in **Security - JSON Web Token (JWT)** is designing an **application contract**: the token issuer and consumer must agree on claim names, data types, semantics, applicability scope, sources of truth, decision logic, and how the contract evolves over time.

The examples in this article are independent of programming language, framework, identity provider, and deployment platform.

## 2. Distinguishing Scope, Role, and Permission

| Component | Primary Question | Example in Invoice System | Semantic Scope |
| --- | --- | --- | --- |
| **Scope** | **What categories of operations** is this token authorized to request from the API? | **invoice:read**, **invoice:approve** | Typically tied to privileges granted to the access token, client app, API/audience, and delegation flow. |
| **Role** | **What business responsibility** does the principal hold within a management boundary? | **billing_reader**, **invoice_approver** | Typically tied to a user/service account, organization, group, or business context. |
| **Permission** | **What specific actions** can a principal perform under the application's authorization model? | **invoice.read**, **invoice.approve** | Close to the business operations the API enforces; may be assigned directly or derived from roles. |

### 2.1. Scope: Boundary of Privileges Granted to the Token

**Scope** describes a set of capabilities granted to the token. In OAuth 2.0 flows, scope also relates to what the client requests and what the authorization server approves; the granted scope set may be narrower than what was requested.

Example:

~~~text
scope = "invoice:read invoice:approve"
~~~

Under the example contract, the token may be used to **request** reading or approving invoices via the corresponding API. However:

- The scope **invoice:read** does not say the user can read invoices for every company.
- The scope **invoice:approve** does not prove the user currently holds an approver position.
- A scope on a token meant for API A is not automatically valid at API B.
- A token with a matching scope can still be denied due to resource state, organization, owner, or current policy.

**Scope limits what the token may ask for; it does not replace resource-level authorization.**

### 2.2. Role: Bundling Responsibilities

**Roles** group responsibilities by job function. For example:

~~~text
billing_reader       -> read invoices
billing_editor       -> read, create, update invoices
invoice_approver     -> read, approve invoices
billing_auditor      -> inspect invoices under audit rules
~~~

A role must have an **applicability context**. One person can be **invoice_approver** at **company-a** while only **billing_reader** at **company-b**. A role name alone is insufficient to infer permissions without knowing which organization it belongs to, who defined it, and which permissions it maps to.

Roles may appear in a JWT as a snapshot of privileges at issuance time. However, role names **do not carry identical standard meanings across all systems**; the **admin** role in one application is not implicitly admin in another.

### 2.3. Permission: Application-Defined Operational Capability

**Permissions** typically describe an action on a resource type:

~~~text
invoice.read
invoice.create
invoice.update
invoice.approve
invoice.export
~~~

Permissions can be:

1. **Directly assigned:** an account is granted permission to approve invoices.
2. **Derived from roles:** the **invoice_approver** role maps to the **invoice.approve** permission.
3. **Computed by policy:** approval capability depends on invoice state, amount limits, invoice creator, organization, or time.

A permission such as **invoice.approve** is a necessary condition for approval in the example, but not sufficient if policy states "the invoice creator cannot self-approve" or "already-paid invoices cannot be re-approved."

### 2.4. Do Not Infer Permissions by String Rewriting

In this article, **invoice:approve** is a scope, while **invoice.approve** is a permission. The two names look similar but belong to **two distinct catalogs** defined by different parts of the contract. They are linked only when the contract declares an explicit mapping.

Example:

| Scope in Token | Minimum Permission Policy May Require |
| --- | --- |
| **invoice:read** | **invoice.read** |
| **invoice:create** | **invoice.create** |
| **invoice:approve** | **invoice.approve** |

Do not write rules like "replace the colon with a dot to get the permission." That causes the API to accidentally accept newly added permissions that have not been reviewed. Use a controlled, versioned mapping table.

## 3. Which Claims a JWT Contains Is Determined by the Contract

JWT defines several common registered claims such as **iss**, **sub**, **aud**, **exp**, **iat**, **nbf**, and **jti**. However, JWT in general **does not require every token to have roles, permissions, or tenant_id**, nor does it define a single authorization algorithm for them.

In the OAuth 2.0 ecosystem, **scope** follows its own conventions; in the RFC 9068 JWT access token profile, the **scope** claim is represented as a space-delimited string of scopes. Some other systems use **scp**, string arrays, or custom structures. Those variants **are not automatically equivalent**: the API must pick a concrete contract per token type and issuer.

Names such as **roles**, **permissions**, **tenant_id**, and **authz_contract_version** below are **claims defined by the example application**. Do not assume every issuer generates them with the same names or types.

### 3.1. Example Payload Under the Invoice API Contract

Example header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "billing-signing-key-1"
}
~~~

Example payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "iat": 1900000000,
  "exp": 1900003600,
  "jti": "access-a18e7",
  "client_id": "billing-portal",
  "scope": "invoice:read invoice:approve",
  "tenant_id": "company-a",
  "roles": ["billing_reader", "invoice_approver"],
  "permissions": ["invoice.read", "invoice.approve"],
  "authz_contract_version": 1
}
~~~

This is only an example of decoded fields, **not a complete JWT with a real signature**. Timestamps are chosen for illustration and do not represent a live token. The value **typ = at+jwt** illustrates an issuer applying the corresponding JWT access token profile; systems using another profile must follow their own contract. Never accept a token solely because its header self-declares that token type.

In this example:

- **iss** identifies the issuer configured as trusted by the API.
- **aud** binds the token to the billing API, preventing it from being forwarded to another service outside its issuance purpose.
- **sub** identifies the principal within the issuer's namespace; must be evaluated together with **iss**.
- **client_id** describes the associated client application under the contract and must not be conflated with **sub**.
- **scope** sets the action ceiling the issued access token is allowed to request.
- **tenant_id** sets the organization context for these authorization claims under this convention.
- **roles** is a snapshot of the principal's roles **within company-a** at issuance time.
- **permissions** is a snapshot of operational capabilities computed under the issuer's policy at issuance time.
- **authz_contract_version** specifies the interpretation rules for the custom claim set.

Key point: **roles and permissions in this example may carry the same information at two levels of abstraction**. The contract must state which field the API relies on for decisions, when current permissions must be re-checked, and what to do if they conflict. If both are not truly needed, issue fewer claims.

## 4. Sample Claims Contract for an API

A contract is more than JSON field names. It must specify **who is authorized to issue**, **who is allowed to accept**, **field meanings**, **decision sources**, **data types**, **validation rules**, **error policies**, and **how versions are upgraded**.

### 4.1. Illustrative Specification Version 1

~~~yaml
contract_id: billing-access/v1
token_purpose: access_token
trusted_issuer: https://identity.example.test
expected_audience: https://api.example.test/billing
accepted_signature_algorithms:
  - RS256

claims:
  scope:
    type: string
    format: space_delimited_exact_tokens
    required_for_protected_actions: true
  tenant_id:
    type: string
    required_for_tenant_resources: true
  roles:
    type: array_of_strings
    meaning: assigned_roles_at_issue_time
    required: false
  permissions:
    type: array_of_strings
    meaning: allowed_operations_snapshot_at_issue_time
    required_for_billing_operations: true
  authz_contract_version:
    type: integer
    accepted_values: [1]
    required: true

scope_to_action:
  invoice:read: invoice.read
  invoice:create: invoice.create
  invoice:approve: invoice.approve

authorization:
  permission_claim_mode: token_capability_ceiling
  live_membership_check: required
  live_permission_check: required
  resource_policy_check: required
  on_missing_or_invalid_required_claim: deny
  on_unsupported_contract_version: deny
~~~

This is an **illustrative contract document**, not a mandatory standard configuration syntax for JWT, OAuth, or any specific product. Under this contract, the **permissions** claim acts as the **upper bound of privileges granted to the token**. The API still verifies current permissions outside the token. Effective authorization is the **intersection** of multiple constraints; one field never widens the privileges of another.

### 4.2. Per-Field Rules

| Claim | Expected Type | Required Semantics in Example | If Missing or Wrong Type |
| --- | --- | --- | --- |
| **scope** | String | Exact scope list, space-delimited; do not interpret as an array. | Deny actions requiring a scope. |
| **tenant_id** | Non-empty string | Organization of the privileges in the token; API checks against actual organization and resource. | Deny all operations requiring a tenant. |
| **roles** | Array of strings | Role list at issuance time; scoped only to the declared tenant. | Do not assign default roles; policies requiring a role must deny. |
| **permissions** | Array of strings | Operation ceiling granted to the token at issuance time. | Deny operations requiring a permission. |
| **authz_contract_version** | Integer | Contract version the API knows how to interpret. | Deny unless another safe version-identification mechanism exists. |

**Distinguish "optional in payload" from "optional for an action."** For example, **roles** might be optional for an API that only checks permissions; however, if an operation requires an active approval role, omitting the role **must not** be interpreted as "any role is allowed."

The contract must also specify:

- Whether claim names are **case-sensitive**; exact matching is normally recommended.
- Which characters scope, role, and permission names may contain; whether leading/trailing whitespace is allowed.
- How empty array elements, wrong types, duplicates, or unsupported values are handled.
- Whether a token may hold multiple tenants or only one; if multi-tenant, how context is represented and selected.
- Whether privileges are issued for **users**, **service accounts**, or both; whether a claim identifying principal type is required.
- Whether **roles** and **permissions** must be treated as strictly consistent sources or roles are only for display and auditing.

To reduce ambiguity, the contract should clearly define custom claim names or place them inside an organization-managed namespace, especially when the API accepts tokens from multiple issuers.

## 5. Namespace Design and Naming Conventions

A **roles** claim could mean company-wide roles, per-tenant roles, client-declared roles, or roles for a single API. Without a contract, these fields are easily misunderstood.

### 5.1. Scope Convention

A readable convention is:

~~~text
<resource>:<action>

invoice:read
invoice:create
invoice:update
invoice:approve
payment:refund
~~~

This is an **illustrative convention**, not a mandatory OAuth format. Engineering teams should avoid overly broad scopes like **all**, **superuser**, or **admin** if different APIs might interpret them differently.

If a scope is only meaningful within one API, it must be bound to the corresponding **audience** and issuer. Identical scope names across two APIs do not guarantee both APIs grant identical privileges.

### 5.2. Role Convention

Choose role names that describe responsibilities:

~~~text
billing_reader
billing_editor
invoice_approver
billing_auditor
~~~

Roles are typically tied to an organization or group:

~~~text
Principal: (issuer, subject) = (identity.example.test, user-514)
Tenant: company-a
Roles: [billing_reader, invoice_approver]
~~~

Do not rely on global role strings such as **admin** or **user** without specifying the **domain, tenant, and issuer**. If the system allows multiple role sets, specify who assigns them and which resources they affect.

### 5.3. Permission Convention

One possible convention is:

~~~text
<resource>.<operation>

invoice.read
invoice.create
invoice.update
invoice.approve
invoice.export
~~~

Permissions should be stable with respect to **API behavior and business logic**, not UI button labels. For example, renaming a button from "Approve Invoice" to "Authorize" does not necessarily require a new permission; however, splitting **approve** into **approve_limit_under_10000** and **approve_limit_over_10000** may represent a real policy change requiring permission redesign.

### 5.4. Namespaces for Custom Claims

Names like **tenant_id**, **roles**, or **permissions** are typically private claims under a system contract. If multiple systems integrate, claims can be placed inside an organization-controlled namespace, for example:

~~~json
{
  "https://claims.example.test/billing": {
    "version": 1,
    "tenant_id": "company-a",
    "roles": ["billing_reader"],
    "permissions": ["invoice.read"]
  }
}
~~~

This is a **design option** to limit name collisions and define ownership boundaries. A URL in a claim name serves purely as an identifier; it does not imply the API may fetch that URL or trust data from it. The recipient must still verify signature, issuer, audience, and contract. If choosing this nested structure, update the schema validator accordingly; **do not** silently accept both flat and nested formats simultaneously.

## 6. How Do Roles Map to Permissions?

In **RBAC**, a role groups permissions. For example, the invoice application might define:

| Role | invoice.read | invoice.create | invoice.update | invoice.approve | invoice.export |
| --- | :---: | :---: | :---: | :---: | :---: |
| **billing_reader** | Yes | No | No | No | No |
| **billing_editor** | Yes | Yes | Yes | No | No |
| **invoice_approver** | Yes | No | No | Yes | No |
| **billing_auditor** | Yes | No | No | No | Yes |

This is only a sample matrix. Real behaviors must be approved by business owners and version-controlled. The matrix still does not decide **which objects** may be acted upon: a **billing_reader** may still only read invoices within the company and allowed policies.

### 6.1. Two Common Implementation Contracts

**Model A — Issue roles, API computes permissions**

~~~json
{
  "scope": "invoice:read invoice:approve",
  "tenant_id": "company-a",
  "roles": ["invoice_approver"],
  "authz_contract_version": 1
}
~~~

The API owns the role → permission mapping table, extracts verified roles, and computes the permission set. If roles can change during a token's lifetime, the API must limit staleness or check current permissions. The contract does not need a **permissions** claim, avoiding duplication.

**Model B — Issue permissions, API checks directly**

~~~json
{
  "scope": "invoice:read invoice:approve",
  "tenant_id": "company-a",
  "permissions": ["invoice.read", "invoice.approve"],
  "authz_contract_version": 1
}
~~~

The issuer is responsible for resolving roles and policies into a permission set when issuing the token. The API checks permissions under the contract while still evaluating conditions on the resource. If immediate revocation is needed, add live state checks or a suitable revocation mechanism.

Both models can be valid. What matters is **having a clear specification of who is responsible for computing permissions**. If both **roles** and **permissions** are issued simultaneously, choose one explicit interpretation:

- **permissions are the effective computed privileges**, while roles are only for display, auditing, or explicitly specified secondary policies; or
- **roles are inputs for the API to compute permissions**, while permissions are the ceiling granted to the token; the result must lie in the **intersection** of both sets; or
- **both are independent necessary conditions** under a published policy.

Never automatically take the **union** of role-derived permissions and token permissions. For instance, if a token carries a role allowing read and a permission allowing approve, a union could inadvertently grant both capabilities even though each source only intended one.

## 7. How Do Scope, Role, and Permission Participate in Access Decisions?

Suppose a user requests to approve invoice **INV-100**. Under a strict contract, the API might apply the formula:

**ALLOW** when:

~~~text
TokenValid
AND ScopeAllows(action)
AND TokenPermissionAllows(action)
AND CurrentRoleOrPermissionAllows(principal, action, tenant)
AND ResourcePolicyAllows(principal, action, invoice, context)
~~~

This formula is an **example policy with multiple layers of constraints**. If a system uses a different Model A or B, it must define equivalent conditions explicitly; no JWT rule forces all systems to use this exact formula.

### 7.1. Decision Flow Diagram

~~~mermaid
flowchart TD
    A["Action request on resource"] --> B{"Verify JWT, issuer, audience, timestamps, and token type?"}
    B -- "No" --> X["Reject authentication"]
    B -- "Yes" --> C["Read claims per supported contract"]
    C --> D{"Token scope allows requesting the action?"}
    D -- "No" --> Y["Deny access"]
    D -- "Yes" --> E{"Token permission allows it?"}
    E -- "No" --> Y
    E -- "Yes" --> F["Look up current permissions and resource"]
    F --> G{"Current permissions, tenant, and resource policy all match?"}
    G -- "No" --> Y
    G -- "Yes" --> H["Execute action"]
~~~

If the contract omits the **permissions** claim, that check is replaced by deriving permissions from roles per agreed rules; **never** treat a missing claim as a wildcard permission allowing everything.

### 7.2. Examples of Permissions Narrowed at Each Layer

The token contains:

~~~text
Scope:       invoice:read invoice:approve
Permission:  invoice.read invoice.approve
Role at issue time: invoice_approver
Tenant:      company-a
~~~

Cases:

| Current State | Why | Example Decision |
| --- | --- | --- |
| User still has approver role; invoice in same tenant, pending approval, not self-created | All conditions pass. | **ALLOW** |
| User lost **invoice_approver** role after token issuance | Token still has stale permission, but current permissions disallow it. | **DENY** |
| URL requests an invoice belonging to **company-b** | Resource tenant is outside the tenant to which granted privileges apply. | **DENY** |
| Invoice is already paid | Resource state forbids re-approval. | **DENY** |
| Invoice created by caller; policy requires approver ≠ creator | Violates *separation of duties*. | **DENY** |
| User has active role, but token only has **invoice:read** | Scope does not include requesting approval. | **DENY** |
| Token has approve scope, but **permissions** lacks **invoice.approve** | Token's permission ceiling does not allow approval. | **DENY** |

Actual resources, current memberships, and policies usually live **outside the JWT**. The contract must state whether claim staleness is acceptable. Short-lived access tokens reduce how long stale claims stay valid, but **do not provide immediate revocation**.

## 8. Pseudocode: An Explicit Verification Contract

This example uses the **billing-access/v1** contract from Section 4, where the token's **scope** and **permissions** act as ceilings, while current permissions and invoice data come from trusted sources.

~~~text
function authorizeInvoiceRequest(request, action):
    verified = validateAccessToken(
        request.bearerToken,
        trustedIssuer = "https://identity.example.test",
        expectedAudience = "https://api.example.test/billing",
        allowedAlgorithms = ["RS256"],
        tokenPurpose = "access_token"
    )
    if verified.failed:
        return DENY_UNAUTHENTICATED

    claims = verified.claims
    if claims.authz_contract_version != 1:
        return DENY_UNSUPPORTED_CONTRACT
    if not matchesBillingClaimSchema(claims):
        return DENY_INVALID_CLAIMS

    principal = resolvePrincipal(claims.iss, claims.sub)
    if principal is null:
        return DENY_FORBIDDEN

    requiredScope = {
        "invoice.read": "invoice:read",
        "invoice.create": "invoice:create",
        "invoice.approve": "invoice:approve"
    }[action]
    if requiredScope is null:
        return DENY_UNKNOWN_ACTION

    scopes = parseExactScopeTokens(claims.scope)
    if requiredScope not in scopes:
        return DENY_FORBIDDEN
    if action not in claims.permissions:
        return DENY_FORBIDDEN

    tenant = claims.tenant_id
    if request.tenantId != tenant:
        return DENY_FORBIDDEN

    membership = loadCurrentMembership(principal, tenant)
    if membership is null or not membership.active:
        return DENY_FORBIDDEN

    currentPermissions = permissionsFromCurrentRoles(membership.roles)
    if action not in currentPermissions:
        return DENY_FORBIDDEN

    invoice = loadInvoiceBoundToTenant(tenant, request.invoiceId)
    if invoice is null:
        return NOT_FOUND
    if not businessPolicyAllows(principal, action, invoice, membership):
        return DENY_FORBIDDEN

    return ALLOW
~~~

Notable points:

- **validateAccessToken** must perform cryptographic verification and full context binding; simply decoding the payload is insufficient.
- **matchesBillingClaimSchema** validates contract types and constraints **before** interpreting claims, preventing "wrong type yet still granted permission" bugs.
- **requiredScope** is an explicit lookup map, not constructed by string concatenation from input.
- **claims.permissions** is the token's permission ceiling; **currentPermissions** from live privileges is the second constraint layer.
- **loadInvoiceBoundToTenant** only loads resources inside the allowed tenant; policy may add ownership, state, and approver checks.
- **DENY_FORBIDDEN** is an internal decision. An HTTP API may map it to **403 Forbidden** or **404 Not Found** per its resource-hiding policy; missing or invalid tokens typically correspond to **401 Unauthorized**.

For **create invoice** operations, the API must handle the case where the resource does not yet exist: policy relies on tenant, creation payload, and business limits rather than invoking rules that load an existing invoice. The pseudocode focuses on operations over existing resources.

## 9. Normalizing Claim Data: Precision Before Permission

A good contract specifies which formats the parser accepts. "Flexibly guessing" the format of an authorization claim can introduce vulnerabilities.

### 9.1. A Scope String and a Scope Array Are Not the Same

In the illustrative profile:

~~~json
{
  "scope": "invoice:read invoice:approve"
}
~~~

This is a **string**. The parser splits it into scopes per the agreed rule and checks **whole tokens**:

~~~text
parse("invoice:read invoice:approve")
    -> {"invoice:read", "invoice:approve"}

containsExact("invoice:read")    -> true
containsExact("invoice:write")   -> false
~~~

Do not check via substrings like **read**, **admin**, or **invoice**; other values may contain those character sequences. Likewise, do not automatically accept a payload like:

~~~json
{
  "scope": ["invoice:read", "invoice:approve"]
}
~~~

...unless **that issuer's contract** defines an array as a valid type. If the system switches to an array or another claim such as **scp**, create a dedicated version or adapter and test it rather than guessing types at runtime.

### 9.2. Roles and Permissions Are Typically Arrays Under the Contract

~~~json
{
  "roles": ["billing_reader", "invoice_approver"],
  "permissions": ["invoice.read", "invoice.approve"]
}
~~~

Under this contract, every element is a **defined string**. The API must reject wrong types if they affect authorization decisions, for example:

~~~json
{
  "roles": "invoice_approver",
  "permissions": [true, 123, "invoice.approve"]
}
~~~

Several design decisions should be codified as validation checks:

- Accept only names belonging to the supported catalog; unknown privileges **must not** be automatically accepted.
- Use exact matching with explicit rules for case sensitivity and Unicode.
- Never coerce numbers, booleans, or objects into permission name strings.
- Never implicitly coerce a single role string into an array or vice versa if the schema forbids it.
- Do not interpret prefixes like **invoice.*** or **\*** as granting all actions unless a very explicit, tightly controlled wildcard policy exists; avoid by default.
- If duplicate elements exist, normalize into a set after validation; never let duplicates alter interpretation.
- Bound claim counts and sizes appropriately to prevent oversized tokens and abnormal processing costs.

If accepting JWTs from **multiple issuers**, apply **issuer → schema and separate mapping**. Never assume **roles: ["admin"]** from issuer A carries the same authority as **roles: ["admin"]** from issuer B.

## 10. Authorization Boundaries in Multi-Tenant Applications

Organization context is especially critical when representing roles and permissions.

Suppose **user-514** has two sets of privileges:

~~~text
company-a:
    roles = [invoice_approver]
    permissions = [invoice.read, invoice.approve]

company-b:
    roles = [billing_reader]
    permissions = [invoice.read]
~~~

An access token issued for **company-a** must not automatically be usable to approve invoices in **company-b**, even though it is the same person.

### 10.1. Two Ways to Represent Tenants

**Approach 1 — One tenant context per token**

~~~json
{
  "tenant_id": "company-a",
  "roles": ["invoice_approver"],
  "permissions": ["invoice.read", "invoice.approve"]
}
~~~

This is generally simpler to reason about and verify. When switching tenants, the application acquires a token for the new authorization context or uses a designed context-switching mechanism.

**Approach 2 — Multiple tenants in one token**

~~~json
{
  "tenant_permissions": {
    "company-a": ["invoice.read", "invoice.approve"],
    "company-b": ["invoice.read"]
  }
}
~~~

If this approach is chosen, the contract must define how the active tenant is selected, data formats and size limits, privilege assignment sources, and cross-tenant isolation rules. This is an **illustrative custom claim**, not a universal JWT standard format. Avoid merging permissions across tenants into a single global list and losing scope.

### 10.2. The API Must Verify the Actual Resource

A request:

~~~http
GET /tenants/company-b/invoices/INV-100 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

Does not mean the authorized tenant is **company-b** merely because the client put that name in the URL. The API must cross-check:

1. The verified tenant and privileges from the token/authorization system.
2. Active membership and allowed action types.
3. The tenant to which invoice **INV-100** actually belongs, from a trusted data source.

This remains true even when scope, role, and permission are all present and well-typed. **Object-level authorization** is a separate step that must not be skipped.

## 11. User Tokens, Application Tokens, and Delegated Privileges

Claims must make clear **who is acting** and **where permissions originate**.

### 11.1. User Accessing Through a Client Application

For example, the **billing-portal** app calls the billing API on behalf of **user-514**:

~~~text
Issuer: identity.example.test
Subject: user-514
Client: billing-portal
Audience: billing API
Scope: invoice:read
~~~

The token may represent a user-delegated authorization flow. The API must check both the **client/token** capabilities and the **user's** permissions on the resource. That the client was granted read scope does not mean every user of that client can read every invoice.

### 11.2. Service Account Calling an API

A background application may obtain a token via the **client credentials** flow. Depending on the issuer and profile, the token's subject may represent an application or service account with no end user.

~~~text
Principal type: service
Client: nightly-reporting
Scope: invoice:read
Business permission: report.generate
~~~

If an endpoint requires the approver to be an **assigned employee**, a service account token is not automatically suitable just because it carries the scope. The contract should specify allowed principal types and accepted flows per operation.

When **on-behalf-of / delegation** mechanisms exist, separately describe the subject identity, the acting agent, and the delegated limits. Do not assume **client_id** is the user or **sub** is always a human user. Claim details representing actors depend on the chosen token profile and contract.

## 12. Stale Permissions, Revocation, and Caching

Roles or permissions embedded in a JWT typically reflect state **at the time the token was issued**. Suppose:

~~~text
09:00  Token issued with permissions = [invoice.approve]
09:10  Administrator revokes the user's approval permission
09:30  Token expires
~~~

If the API only checks permissions from the JWT, the user may still be allowed to approve after 09:10 until the token is no longer accepted. This is authorization latency by design and must be evaluated against the action's sensitivity.

Mitigation patterns:

| Approach | Advantage | Limitation |
| --- | --- | --- |
| Short-lived tokens | Limits how long stale claims remain valid. | Not immediate revocation. |
| Backend live role/permission check | Detects permission changes promptly per data source. | Adds latency and dependency on authorization system. |
| Revocation list / token version / session version | Can block invalidated tokens or sessions. | Requires lookup mechanism and accurate state maintenance. |
| Dedicated policy decision service | Centralizes complex authorization rules. | Requires handling errors, latency, caching, and availability. |
| Reference tokens and centralized state check | Enables centralized validity management. | Changes token model and verification path compared to self-contained JWTs. |

A balanced policy may treat **scope** and **permissions** in the JWT as a **permission ceiling**: old tokens cannot gain new permissions automatically, while current permissions can be narrowed immediately. If caching authorization decisions, cache keys must include relevant factors such as principal, tenant, action, resource, and permission version; cache TTL and invalidation must satisfy revocation requirements. Never reuse an **ALLOW** decision from resource A for resource B simply because both requests carry the same token.

When the authorization system is temporarily unreachable, the safe default for sensitive operations is **do not grant new access without positive authorization evidence**. Fallback policies must be explicitly defined rather than implicitly allowing.

## 13. Versioning Contract Changes

Permission scopes and their semantics evolve with the product. Changes that can break behavior or unintentionally broaden privileges include:

- Renaming scope **invoice:read** to **billing:invoice:read**.
- Splitting permission **invoice.update** into **invoice.update_draft** and **invoice.update_final**.
- Changing **roles** from a global list to a per-tenant list.
- Changing **scope** format from string to array.
- Changing the meaning of role **billing_editor** to include approval rights.

### 13.1. When Is a New Version Needed?

If interpretation changes in **type, structure, privileges, or applicability**, that is usually a breaking contract change. Use explicit versioning and restrict APIs to accept only versions they understand.

Example upgrade from v1 to v2:

~~~text
v1:
    scope = "invoice:update"
    permission = "invoice.update"

v2:
    scope = "invoice:update-draft invoice:update-final"
    permissions = ["invoice.update_draft", "invoice.update_final"]
~~~

Do not silently treat v1's **invoice:update** as permission to update every invoice type in v2. If supporting two versions during migration, use an **explicit, time-bounded mapping table** and test both versions' behavior.

### 13.2. Safe Change Rollout Process

1. Identify changes in data and permission semantics; assess impacted APIs/audiences and issuers.
2. Update contract documentation, role → permission matrices, scope catalogs, and resource constraints.
3. Deploy **safe reading** of the new version in APIs before issuing tokens under that version, if the migration path requires it.
4. Use test fixtures to verify both permitted cases and denied cases.
5. Roll out new token issuance, monitor incompatibility errors, and gradually narrow support for the old version.
6. Decommission the old version after ensuring token lifetimes, revocation mechanisms, and dependencies are handled.

If an API encounters an unsupported **authz_contract_version**, it must not "guess" by falling back to a broader generic contract.

## 14. Common Contract Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating scope, role, and permission as the same thing | Token capabilities get confused with business permissions or resource boundaries. | Define all three layers and explicit combination rules. |
| Using a global **admin** role | A role from one tenant/app leaks into others. | Scope roles to issuer, domain, and tenant; map via policy. |
| Deriving permissions from scope strings via naming tricks | New scopes can accidentally synthesize new permissions. | Use an exact allowlisted mapping table. |
| Coercing mistyped claims into valid types | Untrusted values get interpreted as permissions. | Validate schema and fail closed on required claims. |
| Accepting both string and array **scope** undeclared | Identical data has multiple interpretations, complicating auditing. | Pin types by issuer, profile, and contract version. |
| Taking the union of **roles** and **permissions** without rules | Can over-grant privileges when two sources conflict. | Define source of truth and intersection/precedence rules. |
| Relying solely on stale role claims when immediate revocation is needed | Users with revoked rights keep executing actions. | Limit token age, check live permissions, or revoke tokens. |
| Checking permissions without checking the resource | Users access invoices belonging to other users/orgs. | Evaluate tenant, owner, and object-level policies. |
| Reading claims from an unverified token | Clients can modify payloads to self-grant permissions. | Fully verify the token before consuming claims. |
| Accepting valid signatures with wrong audience/token type | Tokens used outside intended purpose, e.g., ID token sent to API. | Verify issuer, audience, profile, token type, and time limits. |
| Embedding full org trees and sensitive data into tokens | Large, quickly stale tokens whose payloads can be read. | Minimize claims; query live data when needed. |
| Upgrading scope/role versions with ambiguous semantics | Old and new APIs grant inconsistent permissions. | Version contracts and test negative authorization cases during migration. |

## 15. Testing Contracts and Authorization Decisions

The test suite must prove both that **claims are parsed accurately** and that **resource-level permissions are enforced properly**.

### 15.1. Format Tests

~~~text
valid scope string                          -> accepted per schema
scope is an array when contract requires string -> rejected
roles is a string when schema requires array    -> rejected
permissions contains boolean element            -> rejected
permission not in catalog                       -> not granted automatically
unsupported contract_version                    -> rejected
missing tenant_id claim for tenant resource     -> rejected
~~~

### 15.2. Permission Combination Tests

~~~text
Valid scope + valid permission + live privilege + valid resource
    -> ALLOW

Valid scope + missing permission
    -> DENY

Missing scope + has permission
    -> DENY

Valid scope & permission + live role revoked
    -> DENY (under contracts with live permission check)

Valid permission + wrong tenant
    -> DENY

Valid permission + resource owned by someone else & policy disallows
    -> DENY

Valid permission + invoice not in approvable state
    -> DENY

Wrong issuer, audience, purpose, or expired token
    -> reject token before evaluating authorization claims
~~~

### 15.3. Change and Cross-Service Interaction Tests

Also test: v1 tokens against v2 APIs, two issuers with identical role names meaning different things, tokens issued for API A sent to API B, service-account tokens calling user-only endpoints, permissions changing between issuance and API call, and resource state changing right before a write operation.

For data-mutating endpoints, test authorization **at the time the operation is actually executed** to avoid checking permissions against stale records before data or policy changes prior to commit. Depending on sensitivity, transactions, conditional updates, locks, or appropriate re-verification mechanisms may be required.

## 16. Design Checklist for Token Issuers and API Teams

Before putting a contract into production, all parties should agree on:

1. **Token purpose:** which API is the token an access token for; what are the accepted issuer, audience, profile, and algorithms?
2. **Principal identity:** how does **(iss, sub)** map to a user or service; must client and user be distinguished?
3. **Scope:** catalog, naming, data type, syntax, action mappings, and maximum grantable privileges.
4. **Role:** who manages roles, whether roles bind to tenants or other scopes, and where the role → permission table is controlled.
5. **Permission:** operation names, computation source, computation time, and the role of the permission claim if issued.
6. **Source of truth:** which claims are issuance-time ceilings; which sources supply live privileges?
7. **Resource policy:** how are tenant, ownership, state, attribute conditions, and separation-of-duties rules checked?
8. **Anomaly handling:** what happens on missing/mistyped claims, conflicting privileges, unsupported versions, or unavailable authorization data?
9. **Lifecycle:** token TTL, revocation, caching, contract versioning, and permission migration path?
10. **Monitoring:** audit logging covering principal, action, resource, outcome, and necessary reason without logging raw access tokens or sensitive data.

## 17. Summary

**Scope**, **role**, and **permission** are related but play distinct roles:

- **Scope** bounds the capabilities an **access token** is authorized to request.
- **Role** groups responsibilities of a **principal** within a management boundary such as an organization or business domain.
- **Permission** describes the **operations** allowed by the application and may be assigned directly, derived from roles, or determined by policy.

A JWT is merely a vehicle carrying verified claims under a **contract**. To authorize properly, the system must define claim names and types, privilege sources, explicit mappings, audience, tenant context, versioning, live permission checks where needed, and per-resource constraints. An access token carrying scope, roles, and permissions still **does not produce an ALLOW decision** if the resource policy does not permit it.

**Technical references:** RFC 7519 (JSON Web Token); RFC 8725 (JWT Best Current Practices); RFC 6749 (OAuth 2.0 Authorization Framework, including the scope concept); RFC 6750 (Bearer Token Usage); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens). Standards specify tokens and protocols; **each application's business authorization contract must still be designed and documented separately**.
