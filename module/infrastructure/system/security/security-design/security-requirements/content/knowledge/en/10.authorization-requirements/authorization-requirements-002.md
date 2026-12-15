# Authentication vs. authorization

## 1. Two different questions in access control

**Authentication** is verifying identity: the system checks evidence to establish which subject is sending the request. The subject can be a user, application, or service. **Authorization** is access control: the system decides whether that subject is permitted to perform a specific action on a specific resource in the current context.

Someone who logs in successfully may still be denied permission to read someone else's invoice. A service with a valid certificate may still not be permitted to call an administrative API. Conversely, a public page may allow an unauthenticated user to read content under a guest policy.

The core difference lies in the **object of the decision**:

- Authentication evaluates evidence of identity or control over a registered method.
- Authorization evaluates permission to perform an action on a specific resource and context.

In security requirements design, these two questions cannot be replaced by “only logged-in users may use the system.” Requirements must specify who is identified by what evidence, and then who may do what, with which data, and under what conditions. This is the step from protection goals to implementable, measurable, and verifiable behavior.

### 1.1. A short example

Lan and Minh are both customers of an invoice portal. Lan completes login with a password and MFA (multi-factor authentication). The system issues Lan a valid session.

Lan sends a request:

```http
GET /api/invoices/inv-204
Cookie: session=<sample-session-token>
```

The session identifies the subject as Lan. However, invoice `inv-204` belongs to Minh. If the system returns the invoice merely because the session is valid, it has performed part of authentication properly while missing resource authorization.

A proper requirement must include two distinct conditions:

1. The request's evidence is verified and bound to Lan's account.
2. Lan holds `invoice.read` permission for the specific invoice `inv-204` under the applicable policy.

Without the second condition, changing an invoice ID in the URL becomes a way to read someone else's data. Unpredictable resource IDs only make finding targets harder; they do not replace permission checks.

## 2. Comparison table for writing accurate requirements

| Aspect | Authentication | Authorization |
| --- | --- | --- |
| Question | Does the subject have valid evidence for the claimed identity? | Is the subject permitted to perform this action on this resource? |
| Primary inputs | Credentials, challenges, identity provider results, session state. | Subject, action, resource, policy, and trusted context. |
| Outcome | Identity context and authentication attributes, or authentication rejection. | Permit, deny, or require additional conditions per design. |
| Example mechanisms | Passwords, WebAuthn, MFA, session checks, service authentication via certificates. | Permission checks, roles, ownership relationships, tenant, attributes, and business state. |
| Timing | At login, when checking request evidence, when re-authenticating. | At protected actions, even after the user has logged in. |
| Invalidating changes | Revoked credential, expired session, invalid evidence. | Removed role, resource owner changed, member left group, policy changed. |
| Common flaws | Accepting tokens from wrong issuer, forged sessions, or replayed evidence. | Checking only login, skipping object-level checks, or trusting client-supplied roles. |
| Test evidence | Wrong, expired, or wrong-purpose evidence is rejected. | Valid but unauthorized subject is still rejected without leaking data or causing side effects. |

A credential is information or a method used to prove authentication rights, such as a password, key, or session token. The post-authentication identity context is commonly called a **principal**; it represents the subject used by subsequent components to make access decisions.

Account authentication does not automatically verify real-world legal identity. Proving control over a mailbox also does not prove permission to view all data associated with that address. Every conclusion must be bounded within the system's evidence and policy.

## 3. Modeling an access request

An authorization decision can be described by:

```text
Decision = Policy(Subject, Action, Resource, Context)
```

Where:

- **Subject:** taken from the context established per policy; may be an account, workload, or unauthenticated guest.
- **Action:** business operation, such as `invoice.read`, `invoice.approve`, or `member.remove`.
- **Resource:** the resource and relevant attributes, such as owner, tenant, and invoice state.
- **Context:** current conditions, such as session, authentication strength, time, or whether the operation occurs within an approved workflow.

A workload is an executing software unit, such as a service or background task. A tenant is an isolated customer or organizational scope within a shared system.

### 3.1. Data sources must be trustworthy

The client may request which invoice to operate on, but must not decide who owns that invoice. The client may choose which tenant to work in, but that choice does not prove membership. A client sending `role=admin` also does not turn the principal into an administrator.

| Information | Safe usage in decisions |
| --- | --- |
| Account identity | Derived from a session or token verified per protocol and policy. |
| Roles, permissions | Retrieved from an approved source with freshness and revocation rules. |
| Resource owner | Read from the system's authoritative state; do not trust client-declared fields. |
| Requested tenant | Verify membership and operation scope; do not simply copy headers. |
| Authentication level and time | Obtained from verified evidence; do not accept self-declared UI flags. |
| Business state | Checked at a time appropriate to the transaction to avoid stale state. |

A valid signature may prove data came from a trusted signer, but it is still necessary to verify whether that party has authority to supply attributes for this decision. Accepting every field in a token without checking purpose, scope, and freshness is a dangerous leap of inference.

### 3.2. Authentication is reused, but authorization remains per action

Users do not need to re-enter passwords on every API call. The system can verify a session or token to reuse a still-valid authentication context. However, every protected action must go through its corresponding permission check; never infer permission from “already checked on the previous screen.”

For public content, policy may allow a guest subject to perform `article.read`. That is still an intentional access decision. Deny-by-default rules must coexist with explicitly declared public permissions rather than becoming an assumption that every feature requires login.

## 4. What risks result from confusing the two decisions?

### 4.1. Horizontal access: right account, wrong resource

Lan logs in validly and changes `invoiceId` to read Minh's invoice. Session verification catches no problem because the session truly belongs to Lan. What is missing is a permission check on the exact target object.

The requirement should state:

> The invoice read API may return data only when the principal has permission to read that invoice within the verified tenant. Checks must use ownership attributes and permission scopes from authoritative sources. Changing the invoice ID must not bypass access scope.

### 4.2. Vertical access: right user, wrong function

An employee sends a request directly to a permission management API even though their UI has no admin button. If the backend only checks “is logged in,” hiding the button fails to protect the function.

Requirements must specify the business permission for each privileged action. Having an API live under `/admin` or inside an admin app does not by itself enforce authorization.

### 4.3. Crossing tenant boundaries

Someone with invoice management permissions in organization A does not automatically have the same permissions in organization B. If roles lack scope, or the backend trusts a client-supplied `X-Tenant-Id`, a valid account can access across organizations.

Permissions must be modeled by tenant and checked against both membership identity and the resource. “Administrator” must have a defined scope; administering one tenant and operating the entire platform are two different permissions.

### 4.4. Modifying sensitive attributes outside permission

Being allowed to edit a profile does not mean being allowed to edit `role`, `tenantId`, verification status, or owner. If the backend binds the entire JSON body onto a data object, an ordinary profile-update API can become a privilege-escalation path.

Authorization requirements must cover attribute and action levels. For server-managed fields, specify explicitly whether sending them is forbidden, rejected, or controlled-ignored; do not let behavior depend on accidental framework object mapping.

### 4.5. Service with valid identity acting on behalf of the wrong user

A report-export service has permission to read broad data to do its job. A user submitting a report export request does not inherit all technical permissions of that service.

Distinguish the calling service identity from the user on whose behalf the operation runs. In this example's delegation flow, allow only when both the service is permitted to perform the task type and the user has permission on the exported data. Effective execution permissions must be constrained by delegation policy, not merely by the strongest service account on the path.

If a task is a system job independent of users, there must be a separate requirement for its scope and purpose. Do not invent a fake principal to avoid deciding the permission model.

## 5. Distributing controls across the architecture

### 5.1. Processing flow for a protected API

```text
Receive request
    -> Verify authentication evidence
    -> Establish principal and trusted context
    -> Determine action, tenant, and resource
    -> Evaluate authorization policy
    -> Execute within permitted scope
    -> Return permitted data and record appropriate events
```

This flow describes an API requiring login. Public APIs may establish a guest subject per policy rather than requiring credentials. Certain safety checks or rate limits may run earlier; what is mandatory is not returning data to the client or creating protected side effects before required permission checks pass.

A gateway can validate tokens and permissions to call an API group. A resource- and business-aware backend typically still must check object, tenant, and state permissions. If an internal channel, job, or another API bypasses the gateway, resource protection requirements must still hold at the responsible point.

### 5.2. Pseudocode example

The snippet below illustrates responsibilities without depending on a specific framework or library:

```text
principal = authentication.requireValidPrincipal(request.credentials)

tenant = membership.requireActiveMembership(
    principal,
    request.selectedTenantId
)

invoice = invoiceRepository.findByIdWithinTenant(
    request.invoiceId,
    tenant.id
)

if invoice is absent:
    return responseAccordingToDisclosurePolicy()

decision = authorization.evaluate(
    subject = principal,
    action = "invoice.read",
    resource = invoice,
    context = trustedContext(tenant)
)

if decision is not PERMIT:
    return responseAccordingToDisclosurePolicy()

return invoiceView.allowedFields(principal, invoice)
```

Membership does not replace invoice read permission. The name `requireActiveMembership` only represents an input condition. The `invoice.read` decision still requires an appropriate policy, such as for the owner or an employee holding read permission within granted scope.

Similarly, querying by tenant helps bound scope but does not by itself resolve per-object permissions inside the tenant. The response layer must also ensure it does not include fields the principal is not permitted to see.

### 5.3. Permission models supporting decisions

| Modeling approach | Role in authorization | Points to specify |
| --- | --- | --- |
| RBAC — Role-Based | Ties permission sets to roles, then assigns roles to subjects. | Role scope, constituent permissions, and who can grant/remove roles. |
| ABAC — Attribute-Based | Evaluates subject, resource, and context attributes. | Attribute sources, freshness, and handling missing or conflicting values. |
| Relationship-Based | Uses relationships like project member, owner, or shared recipient. | Which relationships may be created, how inheritance works, and when they are revoked. |

Models can be combined. With invoices, an employee has the accountant role, belongs to the right tenant, and may edit only while the invoice is in draft state. This remains an authorization decision; the modeling style does not change the distinction from authentication.

## 6. Tokens, OAuth, and MFA do not automatically grant business permissions

### 6.1. What a valid token still lacks

A validly signed token is not enough for an application to accept it. The recipient must also verify issuer, intended audience, expiration, usage type, and protocol constraints. After accepting the identity context, the system still must decide permissions for the requested operation.

JWT is a token format that can carry attributes, not an authorization model. A `role` field in a JWT must be interpreted by issuer, scope, issuance time, and revocation policy. If an account has permissions removed after token issuance, decisions based solely on the old token may continue allowing access during an inappropriate window.

Requirements must lock down acceptable latency for permission changes. Hypothetical example: removing approval permission takes effect across all approval APIs within at most 30 seconds after the change is confirmed. The architecture can use status lookup, permission versioning, or caching with suitable bounds; merely stating “JWT expires after one hour” does not meet a 30-second promise.

### 6.2. OAuth and federated login

OAuth is an access delegation framework; OpenID Connect adds an identity layer for appropriate login flows. One should not use “we have OAuth so the user is logged in and has full permissions” to skip both decisions.

Access tokens and scopes can limit the permissions a client was granted to call APIs. However, a scope like `invoice.read` does not by default permit reading all invoices. The API must still enforce user, tenant, resource limits, and policy-required conditions. If a system chooses to grant access to an entire resource scope, that must be an explicitly specified decision, not guessed from the scope name.

ID tokens provide information about an authentication event to the client under OIDC; do not by default use them instead of access tokens for all APIs. Using the right token type is a protocol requirement, while business permissions still require verification at the resource side.

### 6.3. MFA and re-authentication satisfy only one condition

A sensitive action may require fresh authentication or a stronger method. For example, an admin needs fresh MFA evidence no older than five minutes before changing permission policies.

In that case, both must hold simultaneously:

1. The principal has permission to change policies in the relevant scope.
2. The session satisfies authentication method and freshness conditions.

A user lacking admin permission must still be rejected even after completing MFA. Conversely, someone with permission whose authentication evidence is too old can be prompted for step-up authentication, after which the system must re-verify permission at execution time. A successful MFA step must not turn into a blanket admin permission for other operations.

## 7. From protection goals to permission matrices and API specifications

### 7.1. Multi-tenant invoice scenario

Suppose an invoice portal has three subject groups: customers, accounting staff, and tenant permission administrators. The permissions below are an illustrative policy for this product, not a universal rule for every invoicing system.

| Subject | Read invoice | Edit invoice | Approve invoice | Grant user permissions |
| --- | --- | --- | --- | --- |
| Unauthenticated guest | No. | No. | No. | No. |
| Customer | Own invoices in valid tenant. | No. | No. | No. |
| Employee with `invoice.read` | Invoices in tenant and granted work scope. | Only with `invoice.edit`, draft invoice, and within scope. | No if lacking `invoice.approve`. | No. |
| Employee with `invoice.approve` | Per separate granted read permission. | Per separate granted edit permission. | In-scope invoices meeting business conditions; cannot self-approve own created invoice. | No. |
| Tenant permission admin | Per separate granted data permission. | Per separate granted data permission. | Per separate granted business permission. | Only within tenant and permitted grantable set. |

The matrix separates account administration from business data reading. A product may choose a different policy, but must state it explicitly rather than letting an `admin` role cross all boundaries by default.

Conditions like “no self-approval” belong to business and authorization controls, and are not solved by asking the creator to re-enter their password. They remain the same principal after re-authentication.

### 7.2. Specification example for an approval API

**Requirement ID:** AZ-APPROVE-01.

**Goal:** prevent valid users from approving out-of-scope invoices or self-approving invoices they created.

**Scope:** every path capable of transitioning an invoice from pending approval to approved, including direct APIs, bulk operations, and tasks acting on behalf of users.

**Authentication condition:** the request must have a valid principal per session policy; wrong, expired, or wrong-audience evidence must not yield an accepted principal.

**Authorization conditions:**

1. Principal is an active member of the tenant containing the invoice.
2. Principal has `invoice.approve` permission within a scope covering that invoice.
3. Principal is not the creator of the invoice, per the separation-of-duties rule for this scenario.
4. Invoice is in pending-approval status and the data version matches the transaction being executed.
5. If the operation requires fresh authentication, evidence must match the policy's method and time window; this does not replace the four conditions above.

**Denial behavior:** if any mandatory condition fails or cannot be verified from a valid trusted source, the system must not change state, send a payment command, or emit an “approved” event. The client response follows the resource disclosure policy and includes no unauthorized invoice data.

**Consistency:** state, creator, and applicable scope checks must bind to the actual data version being approved. If the invoice changes during processing, the operation must re-check or fail per defined concurrency rules. Transactions, version checks, or conditional updates can be used; an earlier decoupled check does not guarantee state remains valid at write time.

**Permission revocation:** in this example, a removed `invoice.approve` permission must cease to be accepted at all enforcement points within at most 30 seconds of confirming the permission change. Any new request or job execution past that deadline must use state meeting the limit. A permission checked when enqueuing a job is not sufficient for the job to use indefinitely afterward.

The 30-second limit is an acceptable revocation window under the design assumption, not instantaneous revocation. If risk demands immediate blocking or covering in-flight operations, specify a stronger mechanism and effective timing, and verify feasibility.

**Evidence:** API tests, concurrent permission and data mutation tests, verification of invoice state, business events, and external side effects. Not just checking status codes.

### 7.3. Lists, attributes, exports, and bulk operations

Checking permissions on a detail read API does not automatically protect other paths:

- Lists and searches must restrict the resource set before returning data, paginating, and calculating totals visible to the client. Filtering after computing totals can expose counts of out-of-scope data.
- Responses must restrict sensitive fields; permission to view an invoice does not automatically allow viewing all internal notes or payment details.
- Bulk operations must have a clear policy: all-or-nothing or returning per-item results safe to disclose. Each resource still requires its corresponding permission conditions.
- Data export jobs must identify the represented subject and verify permissions at execution time per policy. Download permission for the results must also be evaluated or granted via an explicitly bounded mechanism.
- Signed download links are a form of bearer capability granted within a defined scope. They require limits on resource, action, duration, and handling of exposure or revocation; do not treat them as public merely because there is no login screen.

## 8. Linking requirements to risks and evidence

The IDs below illustrate a compact traceability chain. Time thresholds and scopes must be finalized in the actual design before acceptance.

| ID | Risk to mitigate | Verifiable requirement | Representative evidence |
| --- | --- | --- | --- |
| AN-01 | Principal spoofing via invalid session or token. | Every invoice API requires a principal established from valid evidence matching issuer, audience, expiration, and protocol policy. | Invalid signature, wrong audience, or expired session cannot access protected APIs. |
| AZ-01 | Reading others' invoices by swapping IDs. | API returns the object only when the principal holds `invoice.read` on that exact object in the verified tenant. | Two validly logged-in accounts cannot cross-read unauthorized invoices. |
| AZ-02 | Regular user directly calling admin functions. | Every permission-granting path must verify corresponding admin permission on the backend. | Calling API with an unauthorized principal is denied even bypassing the UI. |
| AZ-03 | Cross-tenant access. | Membership, permission scope, and resource tenant must align; clients do not self-assert tenant. | Changing headers, paths, or IDs across tenants leaks no data or causes no side effects. |
| AZ-04 | Privilege escalation via data fields. | Profile edit APIs do not accept changes to role, tenant, or server-managed attributes outside permitted flows. | Sending extra sensitive fields does not alter permission state. |
| AZ-05 | Removed permissions remain valid via old tokens. | Removing approval permission takes effect at enforcement points within at most 30 seconds per illustrative policy. | Unexpired tokens with removed permissions cannot approve past this window. |
| AZ-06 | Service acting on behalf of users with overly broad permissions. | Delegation flow must check service permission and represented subject's permission on the resource. | Valid service does not export data beyond the requester's permissions. |
| AZ-07 | Exploiting dependency failures to bypass permission checks. | Do not execute operations without an allow decision from a valid policy source. | Expired cache and unreachable permission source lead to defined denial behavior. |
| AZ-08 | Confusing MFA with admin permissions. | Privileged operations must simultaneously satisfy business permission and step-up authentication conditions. | Unauthorized users remain denied even after successful MFA. |

AN-01 and AZ-01 address two different risks. A bad-token test case does not prove AZ-01. To test authorization, use a valid principal that lacks permission for the target action or resource.

Requiring “no allow decision means no execution” does not force every request to make a remote call to a policy engine. Cached data or decisions may be used if the design specifies scope, freshness, and revocation limits; when those conditions are no longer met, the system must not auto-allow because a dependency failed.

## 9. Designing tests so two protection layers are not confused

### 9.1. Keep valid credentials when testing authorization

A test suite should intentionally vary one group of conditions at a time:

| Case | Authentication | Authorization conditions | Expected observation |
| --- | --- | --- | --- |
| No session | Missing evidence for login-required API. | No accepted principal yet. | No invoice data returned, no side effects performed. |
| Forged or expired session | Invalid. | Self-declared principal not used. | Rejected per authentication policy. |
| Correct owner | Valid. | Right tenant, right permission, right resource. | Returns exact permitted fields. |
| Wrong owner | Valid. | No permission on someone else's invoice. | Denied, no data from that object included. |
| Wrong tenant | Valid. | Has role in A, requests B's resource. | Cannot use role in A to access B. |
| Missing functional permission | Valid. | Lacks `invoice.approve`. | Invoice state does not change. |
| Self-approval | Valid. | Has approval permission but is the creator. | Denied per separation-of-duties rule. |
| Strong MFA but lacking permission | Valid, meets auth strength. | Lacks admin permission. | Admin operation is not executed. |
| Permission removed | Session still valid. | Approval permission removed and past effective window. | Cannot approve using old token. |
| Permission source unavailable | Auth evidence still valid. | No valid data or decision to allow. | Does not default to allow. |

Positive (allowed) cases are also essential. If all requests fail due to misconfiguration, negative cases will pass even though the product fails legitimate functional requirements.

### 9.2. Verify both data and side effects

Do not just verify HTTP error codes. For rejected requests, verify:

- Response body, headers, and error details contain no unauthorized data.
- The database was not modified by the protected operation.
- No jobs were created, success events emitted, notifications sent, or external systems called as if allowed.
- Counters, export files, and search results do not indirectly disclose restricted resources beyond published policy.

For bulk operations, mix permitted and non-permitted IDs to verify all-or-nothing vs. partial-result rules. For jobs, remove permissions after job creation but before execution time. For concurrent data changes, change invoice state between request start and update to verify constraints still hold at write time.

### 9.3. Measuring revocation limits

To verify the 30-second requirement, identify the start mark as the moment the system confirms permission removal, then send requests to relevant nodes and enforcement channels using the same still-valid session. After that deadline, no in-scope point may continue accepting the removed permission.

Test cached nodes, existing connections, and queued jobs reaching their turn to execute. A test that merely logs out and logs back in does not prove old tokens were restricted on time. If the committed limit cannot be met, fix the mechanism or bring the actual limit into an approved risk decision.

## 10. Responses and logging must accurately reflect decisions

### 10.1. Do not infer every case from a single HTTP code

In many HTTP APIs, `401` is used when valid authentication evidence is missing or invalid; `403` is commonly used when denying execution despite having sufficient context to evaluate permissions. A system may use a `404`-like response to limit disclosing resource existence under a chosen policy.

Specifications must state behavior for each flow, including requirements of the HTTP authentication scheme in use. Do not choose a status code and consider the control complete. A `403` response after data was already returned or a side effect already occurred still fails the protection requirement.

When hiding object existence is needed, examine body, error structure, pagination data, and exploitable differences. Changing the status code alone does not eliminate all inference channels.

### 10.2. Separating authentication events from access decisions

A valid session denied access to an unauthorized invoice should generate an appropriate authorization decision trace, not be mislogged as “wrong password.” Lumping all access denials into failed login counts can cause alerts and account lockouts to misfire.

Authorization events may include internal subject ID, action, policy-appropriate resource reference, tenant, outcome, reason code, policy version, and correlation ID. Authentication factor or time info can be linked when needed to explain decisions.

Do not log passwords, MFA codes, cookies, or access tokens. Do not copy unauthorized invoice content into logs merely to explain why it was denied. Log read access and retention must also be specified because these events can expose relationships between subjects and resources.

## 11. Requirement phrasing patterns to fix

| Insufficient phrasing | Problem | How to clarify |
| --- | --- | --- |
| “Only logged-in users can view invoices.” | Does not restrict which invoices, tenant, or fields. | State permission, resource, scope, and response conditions. |
| “We have JWT so the API is secure.” | Token format does not prove proper authentication or permission checks. | Separate evidence verification requirements from access decisions. |
| “Hide admin buttons for regular users.” | Users can still call the backend directly. | Specify permission checks on every execution path of the function. |
| “Admins can do anything.” | Unclear tenant scope, data access, and grant authority. | List exact permissions and bounds for each admin type. |
| “Re-enter password to approve.” | Raises identity assurance but grants no approval permission. | Require both business permission and necessary auth conditions. |
| “Permissions update immediately.” | No timeframe or limits for tokens, caches, and jobs. | Lock in effective timing, measurable bounds, and enforcement points. |
| “Internal services are already trusted.” | Service identity does not define full permissions and represented subject. | State specific actions, resources, and delegation rules. |

When maintaining requirements across the lifecycle, keep traceability from risks to requirement IDs, enforcement components, and test evidence. Adding a data export API, changing tenant models, or moving work to background processing can create uncontrolled access paths.

Requirement owners must identify points needing updates when roles, policies, or authentication protocols change. Evidence that “login still works” after a change does not prove data permissions remain right; conversely, a right permission matrix does not prove tokens are verified securely.

## 12. Applied exercise

A team proposes a requirement: “The reporting API is only for employees logged in with MFA; admin accounts can download all reports.”

Complete the requirement using these steps:

1. Separate requirements for identity, authentication method, and evidence freshness from requirements for report download permissions.
2. Determine which tenant, project, or owner a report belongs to; clarify admin scope.
3. Write permission conditions for viewing lists, viewing details, generating exports, and downloading generated files.
4. Lock in behavior when permissions are removed while a job is queued, when caches are stale, and when the policy source fails.
5. Create test cases for a valid principal with wrong resource, wrong tenant, missing permission, and MFA without admin permission.

Partial example answer: MFA is a session authentication condition, whereas `report.export` permission governs requesting exports within granted scope. Jobs must preserve requester context and check permissions at execution time per agreed revocation bounds. Results contain only permitted data and download paths must meet their own access policy. The export service having a valid identity does not allow it to bypass the represented user's scope.

A clear specification enables answering two questions independently: what evidence makes the system accept a principal, and what policy allows that principal to perform an action on a specific resource. When both are linked to risks and test criteria, the team can prove the system both accurately identifies subjects and properly bounds access.
