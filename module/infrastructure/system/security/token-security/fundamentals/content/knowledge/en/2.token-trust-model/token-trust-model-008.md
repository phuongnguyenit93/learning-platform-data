# Confused Deputy in Token Systems

## 1. Learning Objectives

In the **Trust Model** chapter of **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, a critical issue is not only whether a token is valid, but also **under whose authority a service is performing an action, on whose behalf, and on which resource**. This lesson focuses on **confused deputy** vulnerabilities in systems using access tokens, JWTs, opaque tokens, OAuth 2.0, and OpenID Connect (OIDC).

After this lesson, you will be able to:

- Identify when a privileged service is manipulated by a less-privileged party into performing an action beyond the requester's permissions.
- Distinguish **caller**, **subject**, **client**, **actor/deputy**, **issuer**, and **resource server** as a request traverses multiple services.
- Understand why a validly signed JWT, an unexpired token, and a valid scope can still appear inside a confused deputy attack.
- Define the roles of **audience**, **scope**, **tenant**, resource ownership, and delegated tokens when designing API call flows.
- Select mitigations such as object-level permission checks, narrowing service privileges, issuing tokens for the right target, token exchange/on-behalf-of, managing trust boundaries, and defending against token theft or replay.

## 2. What Is a Confused Deputy?

A **deputy** is a component that has the capability or privilege to perform work on behalf of another component. A **confused deputy** occurs when a less-privileged requester tricks the deputy into using the deputy's own privileges to perform an action the requester is **not permitted** to perform.

For example, a user permitted only to read invoices of company A asks a reporting service to export an invoice belonging to company B. The reporting service holds a service account granted permission to read invoices across all companies for internal operations. If it uses that broad privilege to fulfill the request without verifying whether the user may read company B's invoice, the reporting service has become a **confused deputy**.

The vulnerability lies in **conflating two sources of authority**:

1. **The requester's permissions:** the user/client may perform only certain actions on certain resources.
2. **The deputy's permissions:** the service holds broader privileges to carry out operational tasks.

When the deputy decides to act based purely on its own technical capability rather than constraining itself to the requester's permissions, its privileges can be abused.

### 2.1. Components in an Attack

| Component | Role in the Example |
|---|---|
| **Attacker / caller** | Legitimate user or request sender with limited permissions who controls part of the input data |
| **Deputy** | Reporting service capable of calling the invoice API with a service account token |
| **Issuer / Authorization Server** | System issuing access tokens for users and services |
| **Target resource server** | Invoice API, where sensitive resources are stored |
| **Authority** | Privileges granted to the deputy by a service token or internal identity mechanism |
| **Target resource** | Invoice belonging to another tenant/organization that the caller is not allowed to view |

There need not be any forged token or stolen password. An attacker **may hold a completely valid access token** and simply find an API that causes the deputy to exercise privileges exceeding their own.

### 2.2. Distinguishing from Related Vulnerabilities

| Concept | Core Issue | Relationship to Confused Deputy |
|---|---|---|
| **Broken Object Level Authorization (BOLA/IDOR)** | API fails to check whether the caller has permission on the object specified by ID | A confused deputy can begin with missing ownership/tenant checks, though not every BOLA involves a separate deputy |
| **Privilege escalation** | A less-privileged party gains the ability to execute higher-privileged operations | Confused deputy is a mechanism leading to privilege escalation through an intermediary |
| **Token substitution / audience confusion** | A token issued for one purpose or service is accepted in another context | Can create or worsen a confused deputy when token boundaries are unchecked |
| **SSRF** | A server component sends requests to an address influenced by an attacker | Can turn a server into a deputy accessing internal networks/resources, though address controls differ from business authorization checks |
| **Token replay** | An attacker reuses a captured token or authentication proof | A different abuse pattern; sender-constrained tokens reduce replay but do not by themselves fix confused deputy |

Characteristic symptom: **the target resource sees the deputy's authority as valid**, while **the request's origin and the caller's true delegation bounds have been lost or misinterpreted**.

## 3. Real-World Scenario: `report-service` Is Abused

Suppose a multi-tenant SaaS system has:

- **Authorization Server:** https://login.example.com.
- **Frontend client:** report-web.
- **Report Service:** https://reports.example.com, receives report-generation requests.
- **Billing API:** https://billing.example.com, manages tenant invoices.
- **Alice:** a user in **tenant-A**, permitted only to view tenant-A invoices.
- **Invoice B-900:** an invoice belonging to **tenant-B**.

In an insufficiently controlled design, Report Service holds an application token granted **invoices:read:all** for internal business tasks. Alice logs in legitimately, receives an access token for Report Service, and submits a report request specifying tenant-B's `invoiceId`.

~~~mermaid
sequenceDiagram
    actor A as Alice (tenant-A)
    participant C as Client: report-web
    participant R as Report Service (deputy)
    participant I as Issuer / Authorization Server
    participant B as Billing API (resource server)
    A->>C: Selects invoiceId=B-900
    C->>R: Requests report + user access token
    Note over R: Checks token is unexpired and has scope reports:create
    Note over R: SKIPS checking invoice tenant/ownership
    R->>I: Obtains service access token
    I-->>R: Token for report-service, scope invoices:read:all
    R->>B: GET /invoices/B-900 using service token
    Note over B: Valid token with scope to read all invoices
    B-->>R: tenant-B invoice data
    R-->>C: Report containing tenant-B data
    C-->>A: Views unauthorized data
~~~

**Root failure:** Report Service accepts instructions from Alice yet uses Report Service's own read-all-invoices privilege without **binding that authority to Alice and tenant-A**.

### 3.1. Every Token Can Appear Valid

The access token Alice sends to Report Service may carry illustrative claims:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": "https://reports.example.com",
  "client_id": "report-web",
  "scope": "reports:create",
  "tenant_id": "tenant-A"
}
~~~

The service token Report Service uses when calling the Billing API:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "svc-report",
  "aud": "https://billing.example.com",
  "client_id": "report-service",
  "scope": "invoices:read:all"
}
~~~

These are **illustrative JWT payloads only, unsigned and not real tokens**. The **tenant_id** claim is a custom claim that must be defined and guaranteed by the issuer; whether **sub** exists for a service account depends on the token profile and issuer policy.

Evaluating each token individually:

1. Alice's token can be valid for Report Service, with the right issuer, audience, scope, and lifetime.
2. `report-service`'s token can be valid for Billing API, with the right issuer, audience, scope, and lifetime.
3. Billing API may allow reading B-900 because the service token was previously granted broad permissions.
4. **Alice's request remains invalid under business authorization** because Alice is not permitted to read B-900.

Thus, this is an **authorization failure across trust boundaries**, not necessarily a JWT signing algorithm or token validation bug.

### 3.2. Pinpointing the Exact Control Points

| Location | Condition That Must Hold |
|---|---|
| Frontend/client | Send tokens only to APIs matching the intended recipient; never decide permissions from self-asserted data |
| Report Service on receiving request | Validate Alice's token and **reports:create** permission; derive tenant/principal from trusted data |
| Report Service before using broad privileges | Prove Alice is authorized to request a report on invoice B-900, or pass verified delegation context to Billing via a supported mechanism |
| Authorization Server when issuing downstream tokens | Issue tokens only per allowed client, grant, resource/audience, scope, and policy; never automatically preserve all permissions from an input token |
| Billing API | Validate tokens meant for itself and invoice access policies, especially when receiving user-delegated tokens |

Checking at the API Gateway only that Alice is logged in is not enough: which invoices she may read must still be checked where sufficient context exists to decide.

## 4. Root Cause: Where Are Identity and Authority Confused?

### 4.1. Caller Is Not the Deputy

The **caller** is the party initiating an action; the **deputy** is the component executing the action. In distributed systems, a service can simultaneously be a **resource server** receiving requests from a frontend and an **OAuth client** calling another service.

~~~text
Alice ──(Alice's access token)──> Report Service
                                      |
                                      | (Report Service's service access token)
                                      v
                                  Billing API
~~~

At the second hop, Billing may see **only the service's identity**, with no evidence that Alice initiated the request. Even if Report Service adds an **X-User-Id: alice-123** header, Billing must not treat that as proof of authorization unless the header travels over an authenticated channel protected by an explicit trust contract. Arbitrary headers sent by external clients are even less trustworthy.

### 4.2. Technical Capability Does Not Mean Permission to Use It for Everyone

Suppose the **invoices:read:all** scope lets an internal job synchronize data. That scope **does not automatically authorize** Alice to access every invoice through the sync job.

A valid request must satisfy **at least two decision layers**:

~~~text
ALLOW(request) =
    current_caller_token_is_valid
    AND action_is_permitted
    AND caller_has_permission_on_specific_resource
    AND deputy_is_allowed_to_use_this_privilege_for_that_purpose
~~~

This is a conceptual policy representation. Specific implementations may also evaluate tenant, organizational policy, session context, device risk, data-processing purpose, and time limits.

### 4.3. Subject, Client, and Actor Are Not Always Identical

| Concept | Example | Key Point |
|---|---|---|
| **Subject (sub)** | alice-123 | User/principal described by the token per issuer rules |
| **Client (client_id)** | report-web | Application that requested or was issued the token |
| **Deputy / actor** | report-service | Service performing the downstream work |
| **Issuer (iss)** | https://login.example.com | Issuing authority trusted by the resource server |
| **Audience (aud)** | https://billing.example.com | Target designated to receive and use the token |
| **Resource owner** | Entity holding rights to invoice data per business model | Data ownership cannot be inferred simply because a token has `sub` |

A token with **sub=alice-123** does not mean every action executed by Report Service was authorized by Alice. Conversely, a token with **sub=svc-report** does not mean the request originated from a trusted internal job; it could stem from an action controlled by an external user.

### 4.4. Broken Authorization Context

Important context can be lost at a forwarding hop:

- **Who initiated?** Verified principal identifier and issuer.
- **Which application?** `client_id` and policies granted to the client.
- **On whose behalf?** User, service, or controlled delegation chain.
- **On which resource?** Invoice ID, owner, tenant, and target resource server.
- **What may be done?** Specific action, scope, and business permission.
- **For what purpose?** Task permitted to use the service's privilege.

If the deputy keeps only **invoiceId** and drops requester info, the downstream API sees only a high-privilege service token. Secure design must **preserve or re-establish verified authorization context before exercising privilege**.

## 5. Why Is Proper JWT Validation Still Not Enough?

A resource server can perform complete technical validation and still participate in a confused deputy flow. JWT validation settles **the token's provenance and validity**; business authorization settles **whether this request is allowed to do this job**.

### 5.1. Checks at Each Hop

When Report Service receives a user access token, it must check:

1. **iss** is in the configured list of trusted issuers.
2. For JWTs, signature is valid under an allowed algorithm and key; for opaque tokens, the introspection response or equivalent verification source is trusted.
3. **aud** targets Report Service; token has the right type—never accept an ID token as an access token.
4. **exp**, **nbf** (if present), token status, and applicable time bounds.
5. Scopes/permissions permit **creating reports**.
6. Permissions on the **requested invoice** and tenant, evaluated against trusted business data.

When Billing API receives a downstream access token, it checks similarly, except **audience must target Billing API** and the policy must match the token/service principal type. If the token represents a user, user restrictions must apply; if it is a broad-read service token, strict policies must govern who may call the endpoint, for what purpose, and where authorization evidence resides.

### 5.2. Claims That Are Commonly Misinterpreted

| Claim / Data | Usable Meaning | What Must Never Be Inferred |
|---|---|---|
| **iss** | Identifies the issuer after the token is verified | Trusted issuer means every request is permitted |
| **sub** | Identifies the subject within the issuer's scope | Subject owns all resource IDs in the request |
| **aud** | Intended service/token recipient | Matching audience means every operation on the service is valid |
| **scope** | Permission scope granted by issuer and understood by API | Read scope equals permission to read every object across every tenant |
| **client_id** | Client issued the token per profile or matching response | Client is the user or is free to act on the user's behalf |
| **azp** | Authorized party in OIDC contexts that support it | Same rules apply as `client_id` across every access token |
| **act** | Actor/delegation context in token exchange when supported by profile | Actor chain automatically proves all delegation is valid |
| **tenant_id** | Tenant per issuer claim contract, after verification | Client-supplied tenant in query/header is trustworthy |
| **jti** | Token identifier when provided by issuer | Having `jti` automatically makes a token replay-proof or properly revoked |

**Never fetch a JWKS URL from an unverified JWT to load trusted keys**, and never let clients choose issuers or audiences outside the allowlist. With multiple issuers/tenants, distinguish subjects by issuer and matching tenant context; identical `sub` strings across two issuers can be two different entities.

### 5.3. JWT, Opaque, Access, Refresh, and ID Tokens Have Distinct Roles

- **JWT** is a token format carrying claims; when properly verified, signatures protect integrity and provenance. It does not inherently express permissions on business records.
- **Opaque tokens** need not be decoded by client/API; the API uses introspection or a system-defined mechanism. An **active=true** response does not mean every operation is permitted.
- **Access tokens** are credentials clients present to resource servers with matching audience, scope, and policy.
- **ID tokens** in OIDC deliver authentication results to the **client**; never substitute them for access tokens when calling APIs.
- **Refresh tokens** are used at the token endpoint to obtain new access tokens, not sent to the Billing API. If stolen, they extend how long an attacker maintains access; protection/rotation/revocation are necessary, though they do not by themselves fix deputy bugs.

In all cases, a token must be treated as **an input to an access decision**, not a complete answer about business permissions.

## 6. Confused Deputy Patterns in Token Architectures

### 6.1. Service Uses an Over-Privileged Service Token

**Failure pattern:** a public-facing API accepts a caller-chosen resource ID, then uses its own broad client credentials to read/write resources. The caller can make the service read someone else's data or perform unauthorized modifications.

**Solution:** verify the caller's permissions on the resource before performing privileged operations; separate internal tasks from APIs taking external input; narrow service account scopes and data access; use user-delegated tokens when supported.

### 6.2. Forwarding Access Tokens to Another API Without Checking Audience

**Failure pattern:** a token issued for Report Service is forwarded straight to Billing API, and Billing API checks only signature/expiration without checking **aud**. A token issued for service A becomes an accepted credential at service B.

**Solution:** each resource server verifies tokens were issued for itself; obtain a new token with the right audience/resource for the downstream step via an Authorization Server-approved flow. Token exchange must be subject to authorization controls, not simply swapping the audience name.

Note: **rejecting wrong audiences is a baseline security requirement**, yet by itself does not stop Report Service from using a **valid, over-privileged service token** as in Section 3.

### 6.3. Confusing Application Permissions with User Permissions

**Failure pattern:** a service token issued via client credentials is used to handle user requests; the app treats service privileges as user privileges without binding checks. Conversely, an API sees a subject and assumes it is a user.

**Solution:** separate **application permissions** from **delegated/user permissions**; explicitly define principal types and grants/profiles supported by the API; use tokens/issuance flows matching the intended delegation model.

### 6.4. Tenant or Resource Owner Confusion

**Failure pattern:** a caller in tenant-A sends body:

~~~json
{
  "tenantId": "tenant-B",
  "invoiceId": "B-900"
}
~~~

The deputy trusts the caller-supplied `tenantId` and uses its broad token to read B-900. This remains a problem even if the caller's token includes a `tenant_id` claim: matching the claim against resource data must still be enforced per policy.

**Solution:** obtain the principal's tenant from the verified identity; obtain the resource's tenant/owner from trusted business data; verify the relationship before sensitive actions. For users authorized across multiple tenants, verify **the selected tenant and permission for that tenant**, rather than simply comparing a single string.

### 6.5. Trusting Unprotected Identity Headers or Verification Results

**Failure pattern:** an internal API accepts **X-User-Id**, **X-Tenant-Id**, **X-Role** from external requests or an unauthenticated proxy; the deputy uses those values to bypass permission checks.

**Solution:** strip/overwrite sensitive headers at the ingress boundary, authenticate service-to-service connections, and accept identity context only over an internal protocol with clear integrity, provenance, and policy. Being internal or on the same network does not make data automatically trustworthy.

### 6.6. Asynchronous Jobs and Queues Losing the Requester

**Failure pattern:** the frontend creates an export job; the queue stores only **jobId** and **resourceId**. Hours later, a worker runs with a service account allowed to read all data, unaware of who queued the job or whether permissions changed.

**Solution:** store **verified, protected authorization context** with the job; consider re-checking permissions at execution time per business needs; bind tenant, target, action, and requester; avoid carelessly storing long-lived bearer access tokens in job payloads. Distinguish user-initiated jobs from internally scheduled system jobs.

### 6.7. Callbacks or Third-Party Integrations Abusing System Privileges

**Failure pattern:** a webhook endpoint or integration action can trigger a highly privileged backend. An external party controls resource parameters while the backend skips checking what the webhook/client was authorized to access.

**Solution:** authenticate the caller's identity, verify webhook signatures when applicable, and check the client/integration's permissions on the specific target; scope access per integration/tenant and restrict delegable actions. A valid webhook signature only proves message origin under the designed mechanism; it does not implicitly authorize acting on all data.

## 7. Designing Defenses at Each Trust Boundary

### 7.1. Approach A: Preserve Caller Authority and Check Resource Permissions

If Report Service has enough trusted data to determine who owns an invoice, it can check before calling Billing. Pseudocode example:

~~~text
function createInvoiceReport(verifiedCallerToken, invoiceId):
    require verifiedCallerToken.audience contains "https://reports.example.com"
    require verifiedCallerToken.scopes contains "reports:create"

    caller = Principal(
        issuer = verifiedCallerToken.issuer,
        subject = verifiedCallerToken.subject,
        tenant = trustedTenantFor(verifiedCallerToken)
    )

    invoiceAccess = permissionService.authorize(
        principal = caller,
        action = "invoice:read",
        resource = invoiceId
    )
    require invoiceAccess.allowed

    return billingClient.fetchInvoiceForAuthorizedReport(
        invoiceId = invoiceId,
        verifiedContext = invoiceAccess.context
    )
~~~

Every **verifiedCallerToken** value in the example must come from a token validation layer. **permissionService.authorize** must rely on trusted permission/ownership data; passing **verifiedContext** to Billing is safe only if protected and Billing is configured to trust that mechanism.

Point to consider: if Report Service **has no way to check invoice permissions** and must call Billing first, fetching all invoices of tenant-B and filtering afterward is inappropriate. Design Billing endpoints so they check permissions and return **only data the caller is permitted to read**, or provide a permission-check API that does not leak sensitive data.

### 7.2. Approach B: Use Delegated Tokens / On-Behalf-Of When Supported

The Authorization Server may support **OAuth 2.0 Token Exchange (RFC 8693)** or an **on-behalf-of** mechanism with an explicit contract. Instead of always using a full-privilege service token, Report Service requests an access token for the **Billing API** scoped by subject, actor, resource, and policy.

~~~mermaid
sequenceDiagram
    actor U as User
    participant R as Report Service
    participant AS as Authorization Server
    participant B as Billing API
    U->>R: Requests report + access token for Report Service
    R->>R: Verifies caller, scope, and request
    R->>AS: Requests downstream token with subject_token, actor/client, resource, and matching scope
    AS->>AS: Evaluates delegation policy and issuance limits
    AS-->>R: Access token for Billing API reflecting permitted context
    R->>B: GET /invoices/{id} + downstream access token
    B->>B: Validates token, delegation, tenant, and invoice permissions
    B-->>R: Permitted data or 403
    R-->>U: Report or insufficient-permission notice
~~~

**Illustrative** payload of a downstream access token with actor context:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": "https://billing.example.com",
  "client_id": "report-service",
  "scope": "invoices:read",
  "tenant_id": "tenant-A",
  "act": {
    "sub": "svc-report"
  }
}
~~~

In this example, **sub** indicates the user principal and **act** indicates the service acting as actor. The **act** claim is defined in RFC 8693 for delegation contexts, yet **not every issuer/token exchange emits this structure**. Naming of `client_id`, `tenant_id`, actor representation, and how Billing interprets them must follow the specific profile/contract. Never trust an `act` field injected by a caller into an unverified payload.

**Token exchange does not automatically ensure least privilege.** The Authorization Server must validate the input token, which clients may perform exchange, target recipients, access scope, and delegation policies. Billing must still check permissions on the specific invoice; granting **invoices:read** alone does not tell whether Alice may read B-900.

### 7.3. Approach C: When a Service Token Must Be Used, Isolate Privileges Explicitly

Not every flow has a user for delegation; for example, a scheduled sync batch can legitimately use client credentials. When a deputy must use a service token:

- Separate **internal job** endpoints/flows from endpoints serving **external callers**.
- Use task-scoped service identities and narrow scopes instead of granting system-wide privileges by default.
- Where supported, constrain service permissions by tenant, resource type, operation, or workload.
- Force the deputy to fully validate the request and origin **before exercising elevated privileges**.
- Force the target resource server to restrict which operations/objects a service client may invoke, rather than trusting a service name alone.
- Log the link from original request to downstream action for investigation and auditing.

A high-privilege token may still be needed for certain administrative tasks, but **the ability to use it must sit behind purpose and origin policies**, never becoming the default path for every request.

### 7.4. Approach D: Issue Tokens for the Right Target and Limit Permissions

In OAuth 2.0, **resource indicators (RFC 8707)** allow clients to request tokens for a specific resource when supported by the Authorization Server. In token exchange, a client can also request an audience/resource and scope for the target system. Goal:

~~~text
Request to Report Service:
    token.aud = https://reports.example.com

Report Service calls Billing API:
    downstream_token.aud = https://billing.example.com
    downstream_token.scope = invoices:read
    downstream_token.subject/delegation = per granted caller permissions
~~~

The critical condition is that the **Authorization Server issues permissions for the right recipient and constrains them per policy**, and the resource server **validates audience itself**. Never hand-edit the `aud` claim in a JWT, never reuse a wrong-audience token, and never let an API choose keys/issuers from untrusted input.

### 7.5. Defending Against Theft and Replay: Complementary Controls

Confused deputy can happen when tokens are completely valid and held by the right principal. Even so, token protection still requires:

- Always use TLS/HTTPS; never place access or refresh tokens in URLs, logs, crash reports, or analytics.
- Limit lifetimes, audience, scopes, and enforce revocation policies; remember offline JWTs may remain usable until expiration without extra status checks.
- Use refresh token rotation/reuse detection if refresh token policy requires it.
- Consider **DPoP (RFC 9449)** or **mTLS sender-constrained tokens (RFC 8705)** to reduce reuse of stolen access tokens when supported by infrastructure and clients.
- For opaque tokens, use introspection from a trusted Authorization Server; account for consistency and status cache duration.

These measures protect credentials, yet **do not replace checking whether the caller has permission on the resource and whether the deputy may exercise that privilege**.

## 8. Side-by-Side API Implementation Comparison

Suppose Report Service exposes an endpoint:

~~~http
POST /api/reports/invoices HTTP/1.1
Host: reports.example.com
Authorization: Bearer <ALICE_ACCESS_TOKEN>
Content-Type: application/json

{"invoiceId": "B-900"}
~~~

### 8.1. Error-Prone Implementation

~~~java
// Java pseudocode to illustrate the flaw, not complete production code.
Report createReport(VerifiedPrincipal caller, String invoiceId) {
    requireScope(caller, "reports:create");

    // BUG: invoiceId is chosen by caller without checking permission on the invoice.
    // Service token was granted system-wide invoice read privileges.
    Invoice invoice = billingAdminClient.getInvoice(invoiceId);

    return renderReport(invoice);
}
~~~

The issue is not Java syntax, but **a missing access decision point before invoking a broadly privileged token**. The endpoint checked only Alice's **reports:create** scope; Billing saw only Report Service's **invoices:read:all** privilege.

### 8.2. Permission-Constrained Implementation

~~~java
// Conceptual pseudocode: every layer below must be properly designed and protected.
Report createReport(VerifiedPrincipal caller, String invoiceId) {
    requireScope(caller, "reports:create");

    // Verify caller's permission on the invoice using trusted data.
    AuthorizationDecision decision = invoicePolicy.authorize(
        caller.issuer(),
        caller.subject(),
        caller.tenant(),
        "invoice:read",
        invoiceId
    );
    if (!decision.allowed()) {
        throw new ForbiddenException();
    }

    // Obtain downstream token for Billing, bounded by delegation policy.
    AccessToken token = authorizationClient.getDelegatedBillingToken(
        caller,
        "invoices:read"
    );

    // Billing must also verify the token and permissions on the invoice.
    Invoice invoice = billingClient.getInvoice(invoiceId, token);
    return renderReport(invoice);
}
~~~

In Java/Spring Security, **OAuth2 Resource Server** can handle bearer token verification and convert verified claims into an Authentication/authorities. Annotations like **@PreAuthorize** are useful for endpoint-level checks, but **hasAuthority('SCOPE_reports:create')** is only a coarse-grained gate. Business logic must still verify invoice ownership/tenant/permissions, and the Billing API must enforce policy on tokens it receives.

The snippet uses hypothetical **VerifiedPrincipal**, **AuthorizationDecision**, and **getDelegatedBillingToken** types to highlight architecture; these are **not built-in Spring Security APIs**. Implementing token exchange/on-behalf-of depends on the Authorization Server, client type, and service contract. If delegated tokens are not yet supported, you must still enforce trusted permission checks before using a service token and constrain permissions inside Billing.

### 8.3. Why Checking Only `tenant` from the Request Body Is Wrong

Wrong:

~~~java
String tenant = request.getTenantId();
return billingAdminClient.getInvoice(tenant, request.getInvoiceId());
~~~

Better in principle:

~~~text
principalTenant = verified caller's tenant
resourceTenant  = actual invoice tenant from trusted business data
authorization   = policy(principal, action, invoice, tenant)

require authorization == ALLOW
perform operation strictly within permitted scope
~~~

Simply comparing two tenant strings is not sufficient for every model: some users are authorized across multiple tenants, shared data, or scoped administrative roles. Policies must understand **actual relationships and permission types**; clients must never gain privileges merely by changing `tenantId`.

## 9. Design and Testing Checklist

### 9.1. API Design Checklist

| Question | Desired Outcome |
|---|---|
| Who does this API receive requests from? | Identify whether caller is a user, client, internal job, or integration using trusted auth evidence |
| Does the deputy hold stronger permissions than the caller? | Inventory every credential/privilege the deputy can exercise |
| Which target does the request specify? | Policy verifies permissions on the specific resource ID, tenant, and action |
| Which token is used at each hop? | Each token has issuer, audience, token type, and scope matching the target resource server |
| Is user/delegation context preserved? | Context is verified by a trusted issuer/authority or re-checked, not based on arbitrary headers |
| When calling downstream with a service token, who enforces authorization? | Clear responsibility with checks at the deputy and/or downstream per contract |
| Are service account permissions overly broad? | Apply least privilege, separate task types, and scope by customer/resource where supported |
| What if a job re-runs or retries? | Authorization context, idempotency, and permission state are handled properly; no token misuse |
| What if a token expires, is revoked, or leaks? | Lifetime, refresh/revocation, and incident response policies limit credential abuse blast radius |

### 9.2. Negative Tests Often Missed by the Happy Path

| Test Case | Right Outcome |
|---|---|
| Alice in tenant-A requests an invoice in tenant-A and has permission | Allow, if all other conditions are met |
| Alice in tenant-A requests an invoice in tenant-B | **403 Forbidden** or non-disclosing response per API policy |
| Alice changes `tenantId` in the body to tenant-B | No privilege expansion; evaluated using real principal and resource |
| Token has valid signature but `aud` is another API | **401 Unauthorized** or protocol-appropriate invalid token error |
| Caller token lacks `reports:create` scope | Reject per policy; do not trigger actions using service credentials |
| Client sends `X-Role: admin` or another `X-User-Id` header | Headers grant no new privileges |
| Billing receives an ID token instead of an access token | Reject wrong-purpose token |
| Deputy uses a `client_credentials` token for a user-initiated action | Corresponding authorization checks must run before completion; do not expose resources beyond user rights |
| Invoice export job runs after user permissions changed | Behavior obeys defined permission re-check / lifecycle policy |
| Same `sub` across two different issuers | Never merge identities or permissions by `sub` alone |

In HTTP, **401** typically indicates missing or invalid credentials; **403** typically indicates authenticated credentials with insufficient permissions. Applications may return **404** to reduce disclosing resource existence if policy defines it, provided no sensitive data is returned.

### 9.3. Monitoring and Incident Investigation

When a service account performs an action, logs and traces should suffice to answer:

- Which principal/issuer/client originated the request, and what were the authentication and authorization results?
- Which deputy performed the action, under which service identity?
- What were the target resource, tenant, action, allow/deny result, correlation ID, and timestamp?
- Was token exchange or delegation used, and which policy constrained permissions?

Logs should store only **minimal, controlled metadata**, never raw bearer tokens or refresh tokens. To detect abuse, monitor administrative actions triggered from public endpoints, anomalous cross-tenant access, broad-scope usage outside internal jobs, and spikes in authorization errors.

## 10. Reasoning Questions

**Scenario 1.** User A holds an unexpired JWT from the right issuer. Report Service checks the report-creation scope, then calls Billing using a service token scoped to read all invoices. User A requests B's invoice. Who is the deputy?

**Answer:** Report Service is the deputy because it accepts instructions from A and uses its own privileges to access Billing. A's valid token proves only the endpoint-access condition that was checked; it does not prove permission to read B's invoice.

**Scenario 2.** If the Billing API properly checks the service token's audience and signature, does the attack above disappear?

**Answer:** No. In the example, the service token already has **aud=Billing API** and broad read scope. The flaw is using that privilege to fulfill Alice's unauthorized request. You must check invoice permissions and bind the task to the requester.

**Scenario 3.** Can this be fixed by adding a frontend-supplied **tenant_id** claim to the JSON payload?

**Answer:** No. Frontend-asserted data is untrusted. Tenant/principal must come from verified identity or a trusted authorization system, then be matched against the resource's real tenant per policy.

**Scenario 4.** Does token exchange completely solve confused deputy?

**Answer:** Not automatically. The Authorization Server must enforce exchange conditions, audience, and delegation permissions; the target API must still check resource permissions. Token exchange helps carry caller context to the right receiving service and limit permissions **if** configured, issued, and verified properly.

**Scenario 5.** What if we switch from JWTs to opaque tokens?

**Answer:** The resource server changes how it verifies tokens—such as via introspection—yet confused deputy bugs persist if a service uses its elevated privileges to perform actions outside the caller's permissions. Token format does not replace business authorization decisions.

## 11. Takeaways

To spot confused deputy bugs in a token flow, trace both the **request chain and the authority chain**:

1. **Who requested the action?** With what token was the caller authenticated, and what permissions do they hold?
2. **Who executes the action?** Does the deputy use its own credentials or delegated permissions?
3. **Do privileges expand across hops?** Are scopes, audience, subject, client, actor, and tenant properly constrained?
4. **Who actually owns the resource?** Has authorization been checked for the exact resource ID and action?
5. **Who is responsible for denying?** Does each service enforce its own share of checks rather than blindly trusting the preceding service?

**Core principle:** a component must never exercise its own privileges to satisfy another party's instructions without verifying that the party is authorized to request that specific action. **A token with a valid signature, right audience, and right scope is still only part of the security decision**. Protecting token systems requires combining token lifecycle management, issuer/claim controls, least privilege, and per-resource authorization across all service boundaries.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, authorization server, and resource server roles.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange, subject token, actor, and delegation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting access tokens for specific resources.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token claims, audience, and token typing.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): token verification, algorithms, issuer, and audience.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security recommendations.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking status of opaque/access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and replay protection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens and mTLS.
