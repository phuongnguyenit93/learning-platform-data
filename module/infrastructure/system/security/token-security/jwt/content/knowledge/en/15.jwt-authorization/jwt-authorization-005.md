# Binding Authorization to Audience, Tenant, and Target Resource

## 1. A Token Must Match the Right API, Right Organization, and Right Resource

In systems using JSON Web Tokens (JWT) as access tokens, a request should only be accepted when the token was issued for the right API, the principal holds permissions in the right organization context, and the action is permitted on the right target resource.

These three questions are related but non-interchangeable:

1. **Audience:** Which API or resource server is permitted to accept the token?
2. **Tenant:** In which organization, workspace, or data scope is the principal operating?
3. **Target resource:** Which specific object is being read, modified, approved, downloaded, or deleted?

Suppose an employee holds a valid access token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "exp": 1900003600,
  "scope": "invoice:read",
  "tenant_id": "company-a"
}
~~~

This is an illustrative decoded payload, not a complete token with a real signature. The **tenant_id** and **scope** claims follow the example application contract.

The token has an audience for the Billing API, an invoice-read scope, and tenant company-a. That still does not mean the employee can read every invoice in company-a, let alone read invoices in company-b or reuse this token at a different API.

Core rule:

> **Audience binds where the token may be used; tenant binds the organizational scope; resource policy decides which specific objects the principal may act upon.**

This article falls under general Security for JSON Web Tokens (JWT), applying to APIs, resource servers, and multi-tenant systems. The principles are independent of any specific programming language or framework.

## 2. Distinguishing the Three Binding Layers

| Component | Question | Example | Source of Meaning |
| --- | --- | --- | --- |
| **Audience (aud)** | Which API/resource server is the token intended for? | https://api.example.test/billing | JWT registered claim; value agreed upon by issuer and API. |
| **Tenant context** | In which organization are the privileges being applied? | company-a | Usually a custom claim or context verified from an authorization source. |
| **Target resource** | Which object may the principal act upon? | INV-100 | Resource ID and attributes from a trusted data source, evaluated with policy. |

These three layers protect distinct boundaries:

- Checking **audience** prevents a token meant for API A from being accepted as a token for API B.
- Checking **tenant** prevents privileges from one organization from leaking into another organization.
- Checking **target resource** prevents valid users from accessing unauthorized objects, even within the same tenant.

One layer cannot substitute for another. A token with the right audience can still have the wrong tenant; the right tenant can still target the wrong object; a valid object ID does not prove the token was issued for the API receiving the request.

## 3. Audience: Who Is the Token Issued For?

### 3.1. Meaning of the aud Claim

In JWT, the registered **aud** (audience) claim identifies the recipients the JWT is intended for. Its value can be a single string or an array of strings per JWT structure. Each recipient must identify itself and verify that the token carries a matching audience.

Example token intended for the Billing API:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "exp": 1900003600
}
~~~

The Billing API is configured with the expected audience:

~~~text
https://api.example.test/billing
~~~

The API accepts the token only if the audience value satisfies that API's own contract. Never skip **aud** validation merely because the signature is valid or the issuer is trusted.

### 3.2. One Issuer Can Issue Tokens for Multiple APIs

A system with multiple resource servers:

~~~text
Identity Provider
    |
    +---- token for Billing API
    |
    +---- token for Reporting API
    |
    +---- token for Document API
~~~

Each API should have its own distinct audience identifier, for example:

| Resource Server | Example Audience |
| --- | --- |
| Billing API | https://api.example.test/billing |
| Reporting API | https://api.example.test/reporting |
| Document API | https://api.example.test/documents |

If a client takes a token issued for the Billing API and sends it to the Document API, the Document API must reject it because the audience does not match, even though issuer and signature are valid.

### 3.3. Array Audiences

JWT permits **aud** to be a string or an array of strings. Example:

~~~json
{
  "aud": [
    "https://api.example.test/billing",
    "https://api.example.test/reporting"
  ]
}
~~~

The API must enforce its published audience policy:

- If the contract requires a single audience, reject tokens containing unexpected extra audiences.
- If the contract permits multiple audiences, explicitly specify which APIs may accept it and which privileges apply at each API.
- Never treat appearing in the array as a reason to skip scope, tenant, or resource checks.

In many architectures, issuing dedicated tokens per resource server bounds scope and lowers the risk of cross-service token misuse. If one token is accepted by multiple audiences, every recipient must enforce the exact same contract and privilege boundaries.

### 3.4. Audience Is Not client_id

**aud** answers which resource server the token is intended for. **client_id** (in profiles or contracts carrying that claim) identifies the client application involved in requesting or using the token. The two values serve different roles:

~~~text
client_id = billing-portal
aud       = https://api.example.test/billing
sub       = user-514
~~~

- **client_id:** the client application.
- **aud:** the API receiving the token.
- **sub:** the principal represented by the token per the issuer.

Do not use client_id in place of audience, and do not assume client_id is the end user.

### 3.5. ID Tokens and Access Tokens Are Not Interchangeable

In OpenID Connect, ID tokens are issued for the client application to receive user authentication information; access tokens are used to access resource servers within granted scopes. A validly signed ID token does not thereby become a valid API access token.

APIs must verify token type/profile, issuer, audience, timestamps, and required claims. Never accept a token solely because it is a JWT with a valid signature.

For systems adopting the JWT Profile for OAuth 2.0 Access Tokens (RFC 9068), that profile defines how access tokens are represented, including token type indicators and associated claims. Systems using other profiles must follow their own contracts.

## 4. Audience in OAuth and Resource Indicators

In OAuth 2.0, client applications need to request tokens targeted at a specific resource server. **OAuth 2.0 Resource Indicators** (RFC 8707) defines the **resource** request parameter so clients can indicate the intended target resource for the token.

An example token request might carry:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
resource=https%3A%2F%2Fapi.example.test%2Fbilling
~~~

The authorization server uses the resource parameter per policy to decide whether to issue a token for that resource. The issued token must then carry an audience matching the resource server according to the applied profile and contract.

Notes:

- The **resource** request parameter from RFC 8707 is not a mandatory registered claim inside every JWT.
- A client requesting a resource does not obligate the authorization server to approve it; the server must verify client, grant, user, policy, and allowed privileges.
- Resource identifiers should be stable and managed; never accept arbitrary client-supplied URLs and trust them as authorized APIs.
- Resource servers still verify **aud** on received tokens.

Resource Indicators help bind tokens to their intended target, reducing scenarios where a single broad token works everywhere.

## 5. Tenant: In Which Organization Are Privileges Applied?

Audience identifies the receiving API, yet is usually insufficient to isolate data across customers sharing that API. A single Billing API may serve thousands of companies; each company is a tenant.

### 5.1. Tenant Is an Authorization Context

Example:

~~~json
{
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "tenant_id": "company-a",
  "scope": "invoice:read invoice:create"
}
~~~

Under this application contract, **tenant_id** identifies the organizational context in which associated privileges apply. This is a custom claim, not a registered JWT claim with universal mandatory semantics.

The API must know:

- Who has authority to assert tenant_id?
- Does that tenant belong to the principal's live membership?
- Does the token represent a single tenant or multiple tenants?
- Which privileges apply within that tenant?
- Does the actual resource belong to the verified tenant?

Do not treat tenant_id from the token as sole proof if membership can change or needs prompt revocation. Depending on risk, the API may query current membership or check an authorization version.

### 5.2. One Tenant per Access Token

A pattern that is straightforward to verify is carrying only a single tenant context per token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "tenant_id": "company-a",
  "scope": "invoice:read",
  "exp": 1900003600
}
~~~

When the user switches to company-b, the application obtains a token carrying the matching tenant context via the authorization workflow. The resource server does not switch tenants merely because the client edited the URL.

Advantages:

- Concise and unambiguous claims.
- Minimal ambiguity when checking tenant boundaries.
- Straightforward privilege scoping and per-context auditing.
- Low risk of merging privileges across tenants.

The trade-off is that clients may need to acquire a new token when switching tenants, which must be weighed against UX and token-issuance policies.

### 5.3. Multiple Tenants in One Token

A system may design a custom claim for multiple tenants:

~~~json
{
  "tenant_permissions": {
    "company-a": ["invoice.read", "invoice.approve"],
    "company-b": ["invoice.read"]
  }
}
~~~

This is not a JWT standard format. If chosen, the contract must specify:

- How the active tenant for a request is selected.
- How the selected tenant is matched against the actual resource.
- How roles, scopes, and permissions are represented per tenant.
- Token size limits and maximum tenant count.
- How privileges for a single tenant are updated or revoked.
- Behavior when the claim is missing, mistyped, or contains unsupported tenants.

Never flatten company-a and company-b permissions into one global list:

~~~text
company-a: invoice.read, invoice.approve
company-b: invoice.read

Incorrect if flattened to:
invoice.read, invoice.approve
~~~

Flattening strips context and could allow approving company-b invoices even though approval rights were only granted in company-a.

### 5.4. Tenant in URL Is Not an Authorized Tenant

Request:

~~~http
GET /tenants/company-b/invoices/INV-200 HTTP/1.1
Authorization: Bearer <token-for-company-a>
~~~

The path only expresses which tenant the client wants to access. The API must verify whether the principal has active membership and matching permissions in company-b. If the token is scoped solely to company-a and the contract disallows context switching, the request must be denied.

The selected tenant may arrive via path, header, query, or body. Transport location does not make it trustworthy. The server must verify that tenant against the token and authoritative membership sources.

## 6. Target Resource: The Specific Object the Request Acts Upon

Even when both audience and tenant match, the API must still check the specific object.

Example:

~~~text
Audience: Billing API
Tenant: company-a
Principal: user-514
Scope: invoice:read

INV-100: company-a, owner=user-514
INV-101: company-a, owner=user-999
INV-200: company-b, owner=user-514
~~~

Outcomes may be:

| Request | Audience | Tenant | Object Permission | Decision |
| --- | --- | --- | --- | --- |
| Read INV-100 | Valid | Valid | Is owner and other conditions pass | **ALLOW** |
| Read INV-101 | Valid | Valid | Not owner, no share/audit permission | **DENY** |
| Read INV-200 | Valid | Mismatch | Object belongs to another tenant | **DENY** |
| Send Billing token to Document API | Wrong | No need to proceed | Audience not meant for this API | **Reject token** |

### 6.1. Resources Must Be Loaded from a Trusted Source

An ID in the URL, query, or body is merely a lookup key:

~~~http
GET /invoices/INV-101
~~~

The API must load the invoice record and read attributes such as:

~~~text
invoice.id
invoice.tenant_id
invoice.owner_id
invoice.state
invoice.classification
invoice.created_by
~~~

These attributes must come from an authoritative data store or resource service. Never trust client-submitted owner_id, tenant_id, or state values to self-prove authorization.

### 6.2. Permissions Depend on the Action

A principal may be allowed to read without being allowed to edit or approve:

| Action | Example Authorization Check |
| --- | --- |
| invoice.read | Read scope and owner/auditor relationship within tenant. |
| invoice.update | Update permission, owner or manager relationship, editable state. |
| invoice.approve | Approve permission, active role, approval limits, and separation-of-duties rules. |
| invoice.delete | Delete permission, state, retention, and appropriate admin rights. |

Never infer permissions from generic role names or from a token holding a similar-sounding scope. The API must map each specific action to its policy.

### 6.3. Permissions Depend on Relationships

Not every permission is ownership-based. A document may be shared with users or groups. Policies must verify active relationships:

~~~text
ALLOW document.read if:
    principal is owner
    OR active direct share exists
    OR principal belongs to shared group
    OR principal holds audit role in tenant
~~~

When a share is revoked, the API must observe the change per system revocation requirements. A role claim inside a token does not automatically update with sharing state.

## 7. Combining Audience, Tenant, and Resource Into One Decision

An access decision can be expressed as:

~~~text
ALLOW when:
    token is valid
    AND expected_audience is in token.aud
    AND token purpose/profile matches the API
    AND principal is resolved from issuer + subject
    AND tenant context is authorized and active
    AND resource belongs to verified tenant context
    AND scope/permission allows the action
    AND policy allows principal to perform action on resource
    AND business context matches

Any required condition fails: DENY
~~~

Exact evaluation order may vary by implementation, but the API must never execute the action before having sufficient authorization evidence.

### 7.1. Decision Flow Diagram

~~~mermaid
flowchart TD
    A["Request to resource server"] --> B{"Valid JWT and matching token type?"}
    B -- "No" --> X["Reject authentication"]
    B -- "Yes" --> C{"aud targets current API?"}
    C -- "No" --> X
    C -- "Yes" --> D["Resolve principal and tenant context"]
    D --> E{"Principal authorized for tenant?"}
    E -- "No" --> Y["DENY"]
    E -- "Yes" --> F["Load resource from trusted source"]
    F --> G{"Resource belongs to verified tenant?"}
    G -- "No" --> Y
    G -- "Yes" --> H{"Scope/permission allows action?"}
    H -- "No" --> Y
    H -- "Yes" --> I{"Object policy allows?"}
    I -- "No" --> Y
    I -- "Yes" --> J["Execute action"]
~~~

### 7.2. Why Check Audience Before Consuming Authorization Claims?

Suppose the Reporting API receives a token containing:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "scope": "invoice:read",
  "tenant_id": "company-a"
}
~~~

The Reporting API must not read the scope claim and decide the user can read reports. The token was issued for the Billing API. Even though both APIs share the same issuer, subject, and tenant, the audience is wrong.

Checking audience early prevents one service from acting on claims intended under another service's contract.

## 8. Token Substitution and Confused Deputy

### 8.1. Token Substitution

Token substitution occurs when a token valid for one purpose or resource server is used in another unintended place.

Example:

~~~text
1. Client obtains an access token meant for the Billing API.
2. Client sends that token to the Document API.
3. Document API only verifies signature and exp.
4. Document API accepts the token even though aud is not for it.
~~~

This is a missing audience-binding vulnerability. An attacker can leverage a token valid at one service to probe or access another service.

Prevention:

- Every resource server verifies its own audience.
- Tokens carry explicit purpose and profile indicators.
- Never use ID tokens as access tokens.
- Never use a shared trusted key/issuer as an excuse to skip audience checks.
- Scope scopes/permissions per resource server.

### 8.2. Confused Deputy

A **confused deputy** occurs when a high-privilege component is tricked into exercising its privileges on behalf of an under-privileged caller.

For example, the Billing API has permission to call the Document API to fetch attachments. User A may only read company-a invoices, yet sends a request causing the Billing API to fetch a company-b document. If the Billing API uses its broad service credential without checking User A's permissions on the target document, the Document API sees a valid service principal and returns the data.

Internal call paths must preserve authorization context:

- Check the caller's permissions on the resource before calling downstream services.
- Use a token issued for the exact downstream audience.
- Narrow downstream token privileges to the required action and resource.
- When using service identity, distinguish service privileges from privileges delegated by the caller.
- Never let a broad-privilege service act as an open proxy bypassing user controls.

### 8.3. Token Forwarding and Token Exchange

Never forward API A's raw access token to API B if that token's audience is solely API A. One option is asking the authorization server to issue a new token for API B with narrower privileges under a designed delegation flow.

OAuth 2.0 Token Exchange (RFC 8693) describes a mechanism for exchanging tokens. A system can present an input token representing subject/actor and request an output token targeted at the next resource server per authorization server policy.

Conceptual illustration:

~~~text
Incoming token:
    aud = Billing API
    scope = invoice:read invoice:approve

Downstream token:
    aud = Document API
    scope = document:read
    resource/tenant constraints = only the required attachment
~~~

This illustrates the concept, not full token-exchange request syntax. The authorization server must verify caller, subject, actor, audience/resource, grant, and allowed delegation. The new token must not automatically inherit all broad privileges of the input token.

## 9. Designing Claims and Contracts for Audience and Tenant

A token contract for the Billing API might specify:

~~~yaml
contract_id: billing-access/v1
token_purpose: access_token
trusted_issuer: https://identity.example.test
expected_audience: https://api.example.test/billing
allowed_algorithms:
  - RS256

claims:
  iss:
    type: string
    required: true
  sub:
    type: string
    required: true
  aud:
    type: string_or_array_of_strings
    required: true
    policy: billing_api_must_be_an_intended_recipient
  exp:
    type: numeric_date
    required: true
  tenant_id:
    type: string
    required: true
    meaning: selected_tenant_context
  scope:
    type: string
    format: space_delimited_exact_tokens
    required: true

authorization:
  tenant_membership_check: required
  resource_tenant_match: required
  object_level_policy: required
  missing_or_invalid_required_claim: deny
  unsupported_audience: reject_token
~~~

This is an illustrative application specification, not a mandatory JWT standard schema. The tenant_id field and authorization section are conventions of the example system.

The contract should further specify:

- Whether audience is a URI or another identifier form; exact normalization and matching rules.
- Whether the API accepts multiple audiences.
- Whether a token carries one tenant or multiple tenants.
- Who selects tenant context and which source verifies it.
- Which scopes are valid for this audience.
- Whether the resource server checks live membership.
- Which attributes and relationships object policy requires.
- Behavior when claims are missing, mistyped, or from unsupported issuers.

Never auto-normalize audience URLs by stripping paths, changing schemes, or substring matching. Audiences must match agreed-upon identifiers exactly. For example, https://api.example.test/billing is not equivalent to https://api.example.test/documents.

## 10. Avoiding Confusion Between Resource Server and Resource Object

The word "resource" is commonly used at two levels:

1. **OAuth resource server / API resource:** where the client presents an access token, such as the Billing API. This relates to audience and Resource Indicators.
2. **Business resource / object:** domain data managed by the API, such as invoice INV-100, document DOC-200, or account ACC-300.

One audience can represent an API managing millions of objects. Thus, aud = Billing API cannot enumerate every invoice a principal is allowed to read.

Likewise, an object ID is not an audience. Setting aud = INV-100 is normally not how object authorization is modeled in a general API. The API needs an audience for the resource server, followed by object-level authorization on the requested object.

Example:

~~~text
aud = https://api.example.test/billing
tenant_id = company-a
request resource = invoice INV-100

API:
    verify aud
    verify tenant context
    load INV-100
    verify INV-100 belongs to company-a
    verify user has invoice.read on INV-100
~~~

Do not collapse all three layers into a generic claim like resource_access = true without explicit scope and semantics.

## 11. Common API and Architecture Scenarios

### 11.1. One API Serving Multiple Tenants

For example, the Billing API shared across company-a and company-b:

~~~text
Audience: Billing API
Tenant: company-a
Object: INV-100 (company-a)
~~~

The audience is identical across tenants because it is the same resource server. Tenant provides the organizational boundary. The API must verify tenant membership and object tenant on every request.

### 11.2. Multiple APIs Serving the Same Tenant

A company-a user may access both the Billing API and the Document API:

~~~text
Billing token:
    aud = Billing API
    tenant_id = company-a
    scope = invoice:read

Document token:
    aud = Document API
    tenant_id = company-a
    scope = document:read
~~~

The tenant may be identical, while audience and scope differ. Never send the Billing token to the Document API.

### 11.3. One Resource Referenced Across Multiple APIs

An invoice may appear in both the Billing API and the Reporting API. That does not mean the two APIs share an audience or policy:

- Billing API may allow updates and approvals.
- Reporting API may only allow reading aggregated data.
- Document API may allow downloading attachments linked to invoices.

Each API verifies tokens issued for itself and enforces its own policy for the data it serves. When an operation spans multiple services, delegated permissions must remain bounded throughout the call chain.

### 11.4. Service-to-Service

A service principal may be authorized to call the Billing API to process reports. Its token must carry a matching audience and narrow scope. If the service acts on behalf of a user, the architecture must distinguish:

- The identity of the calling service.
- The identity of the delegated user.
- The actions and resources permitted within that delegation.

Never infer user permissions from service permissions or vice versa. A service may hold broader technical rights, but must never use them to bypass user policies when acting on a user's behalf.

## 12. Pseudocode: Verifying Audience, Tenant, and Resource

The example below shows an invoice read request. validateAccessToken must fully verify signature, algorithm, issuer, audience, timestamps, and token profile.

~~~text
function readInvoice(request):
    token = extractBearerToken(request.headers.Authorization)

    verified = validateAccessToken(
        token,
        trustedIssuer = "https://identity.example.test",
        expectedAudience = "https://api.example.test/billing",
        allowedAlgorithms = ["RS256"],
        tokenPurpose = "access_token"
    )
    if verified.failed:
        return HTTP 401

    claims = verified.claims
    principal = resolvePrincipal(claims.iss, claims.sub)
    if principal is null:
        return HTTP 403

    tenant = resolveTenantContext(
        principal,
        claims.tenant_id,
        request.selectedTenant
    )
    if tenant is null:
        return HTTP 403

    membership = loadCurrentMembership(principal, tenant.id)
    if membership is null or not membership.active:
        return HTTP 403

    if not exactScopeContains(claims.scope, "invoice:read"):
        return HTTP 403

    invoice = loadInvoiceByIdAndTenant(
        request.path.invoiceId,
        tenant.id
    )
    if invoice is null:
        return HTTP 404

    if invoice.tenant_id != tenant.id:
        return HTTP 404

    decision = policy.evaluate(
        principal = principal,
        action = "invoice.read",
        resource = invoice,
        context = {
            tenant: tenant,
            membership: membership
        }
    )
    if decision != ALLOW:
        return HTTP 404

    return HTTP 200 with permittedInvoiceFields(invoice, principal)
~~~

Key points to note:

- expectedAudience identifies the Billing API, not a tenant or invoice ID.
- tenant_id is interpreted under the custom claim contract and verified against membership.
- loadInvoiceByIdAndTenant scopes the query at the data source.
- Policy still evaluates the principal's relationship to the specific object.
- 404 is used in this example to conceal out-of-scope objects; an API may return 403 if its contract specifies.

## 13. Common Mistakes When Binding Audience, Tenant, and Resource

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Skipping aud checks | Tokens meant for other APIs are accepted. | Each resource server verifies its own audience. |
| Accepting any token from the same issuer | Valid-issuer tokens with wrong purpose/audience slip through. | Check issuer, audience, profile, timestamps, and token type. |
| Using client_id as audience | Confuses the client app with the receiving API. | Separate client, subject, and audience. |
| Using ID tokens as access tokens | Wrong-purpose tokens used to call APIs. | Accept only access tokens matching profile/contract. |
| Merging multiple tenants into one permission list | Tenant A privileges bleed into Tenant B. | Bind every privilege to its tenant context. |
| Trusting tenant_id from URL or body | Clients pick unauthorized tenants. | Verify tenant from token and live membership. |
| Treating matching tenant as sufficient | Objects owned by others or restricted remain accessible. | Enforce object-level policy. |
| Treating audience as resource object | One API token gets treated as permission on all objects. | Separate API audience from object authorization. |
| Forwarding raw tokens to downstream APIs | Wrong audience or overly broad scope downstream. | Obtain downstream-targeted tokens via token exchange/downscoping. |
| Using service credentials in place of user permissions | Confused deputy exercises broad rights for caller. | Preserve delegation context and check permissions end-to-end. |
| Matching audience via substrings | Similar-looking audiences get accepted falsely. | Match exact agreed-upon identifiers. |
| Allowing multi-audience without policy | Multiple APIs interpret token scope/meaning differently. | Restrict audiences or define per-recipient privileges explicitly. |

## 14. Testing Audience, Tenant, and Resource Boundaries

A test suite should verify each layer independently as well as their combinations.

### 14.1. Audience Tests

~~~text
Token aud = Billing API, sent to Billing API
    -> may proceed to permission layer checks

Token aud = Billing API, sent to Document API
    -> reject token

Token missing aud
    -> reject if contract requires audience

Token aud is array containing Billing API and another API
    -> handle per published multi-audience policy

Validly signed ID token that is not an access token
    -> reject
~~~

### 14.2. Tenant Tests

~~~text
Principal is member of company-a, token tenant company-a
    -> proceed only within company-a

Principal is not a member of company-b
    -> company-b request denied

Client edits URL from company-a to company-b
    -> does not alter authorized tenant

company-a membership revoked after token issuance
    -> API handles per designed live-permission/revocation mechanism

Multi-tenant token with action granted in only one tenant
    -> must not apply action to the other tenant
~~~

### 14.3. Resource Tests

~~~text
Valid audience + valid tenant + object owned by principal
    -> ALLOW if other conditions pass

Valid audience + valid tenant + object owned by someone else
    -> DENY unless additional relationship/permission exists

Valid audience + mismatched object tenant
    -> DENY

Valid audience + valid tenant + locked object state
    -> DENY

Valid audience + read scope + approve action request
    -> DENY
~~~

### 14.4. Service-to-Service Chain Tests

- Billing tokens must not work directly on the Document API.
- Token exchange only issues approved downstream audiences.
- Downstream token scope is narrower than or equal to delegated privileges.
- Services cannot use broad technical privileges to bypass user limits.
- Tenant and resource context are preserved or re-verified at each service.
- Audit logs record both actor/service and represented subject per contract.

### 14.5. Configuration and Failure Tests

- Misconfigured expected audience must reject tokens rather than falling back to accepting any audience.
- Missing or mistyped tenant claims must follow contract handling, typically deny.
- Unavailable membership service must follow defined fail-open/fail-closed policy.
- Caches must never serve ALLOW decisions across different tenants or resources.
- Responses must not leak out-of-scope objects via messages, metadata, or pagination.

## 15. Design Checklist

Before deploying an API, answer:

1. **Audience:** Does the API have a stable audience identifier? Are multiple audiences accepted?
2. **Token purpose:** How does the API distinguish access tokens from ID tokens or other token types?
3. **Issuer and algorithms:** Which issuers/algorithms are trusted; where are keys retrieved?
4. **Client and subject:** Which client requests tokens; does the token represent a user or service?
5. **Tenant:** Does the token represent one or multiple tenants? What are the membership source and revocation method?
6. **Scope/permission:** Which privileges apply to this audience; are they tenant-scoped?
7. **Resource:** Where are objects loaded from; where do tenant, owner, relationship, and state originate?
8. **Action:** Do read, update, approve, delete, export, and download have distinct policies?
9. **Downstream:** Are tokens forwarded? If so, are audience and privileges exchanged/narrowed properly?
10. **Service identity:** Are service privileges distinguished from delegated user privileges?
11. **Cache and state:** Do access decisions depend on live membership or live state?
12. **Audit:** Are audience, subject, tenant, action, resource, and outcome logged without logging tokens?
13. **Testing:** Have you tested wrong audience, cross-tenant, cross-owner, and service-to-service chains?

## 16. Key Takeaways

- **Audience** identifies the intended resource server; every API must validate its own audience.
- **Tenant** identifies the organizational context of privileges; it is typically a custom claim and must be cross-checked against membership and actual resources.
- **Target resource** is the concrete object; the API must load it from a trusted source and evaluate authorization over principal, action, resource, and context.
- Valid audience does not imply valid tenant; valid tenant does not imply access to every object.
- Never substitute client_id for aud, never accept ID tokens as access tokens, and never forward wrong-audience tokens downstream.
- Token exchange/downscoping can issue narrowly scoped tokens for downstream APIs, while the authorization server must still verify delegation rights.
- When evidence for any mandatory binding is missing, deny by default and avoid leaking out-of-scope data.

**Technical references:** RFC 7519 (JSON Web Token, aud claim); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); OpenID Connect Core (ID Tokens and audience). Standards specify tokens, resource servers, and delegation flows; concrete tenant boundaries and object policies remain application-defined.
