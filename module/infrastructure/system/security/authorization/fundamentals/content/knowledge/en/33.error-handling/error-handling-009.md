# Safe User Messages — Secure Error Messages for Users in Authorization Systems

## Learning Objectives

The **SECURITY_AUTHORIZATION_FUNDAMENTALS** module emphasizes: identifying **principal, action, resource, and context**, distinguishing **authentication** from **authorization**, enforcing RBAC/ABAC, object-level and tenant-level permissions **on the server**, managing policies, auditing, and testing access vulnerabilities.

In the **Error handling** chapter, the **Safe User Messages** topic centers on this question: **When an operation is denied or the system cannot make a reliable authorization decision, what should the message sent to the user say—and what must it strictly never disclose?**

After this lesson, learners will be able to:

1. Distinguish **public user messages**, **HTTP/API error contracts**, **internal authorization reasons**, **audit events**, and **support diagnostics**.
2. Choose appropriately among **401, 403, 404, 409, 429, and 500/503** based on authentication state, permissions, disclosable existence, and dependency failures.
3. Keep confidential **unauthorized objects/tenants**, specific roles/grants, policy expressions, account states, raw tokens, and internal architecture.
4. Write messages that are **concise, accurate, actionable, easy to localize, and accessible**, without hinting at ways to bypass policy.
5. Apply **deny by default / fail closed** when PDP/PIP results are missing or sessions are untrusted; never return success just for nicer UX.
6. Design **safe error envelopes** across REST, GraphQL, gRPC, batch, background jobs, UI, and CLI; manage unforgeable request/correlation IDs.
7. Practice TypeScript authorization error handling, disclosure limits, auditing/telemetry, and test matrices for BOLA/IDOR, enumeration, caches, timing, and tenant isolation.
8. Evaluate real-world scenarios and use a pre-production checklist for error handling.

> **Core Principle:** A good error message gives users enough information to take the next legitimate step, without turning permission denial into a lookup API for secrets, data, or authorization structures.

## 1. Why Are Error Messages Also a Security Boundary?

An API must protect invoice data by tenant:

~~~http
GET /api/invoices/invoice-81
Authorization: Bearer <token>
~~~

If user An in tenant **north** requests an invoice **belonging to south**, a careless implementation might return:

~~~json
{
  "status": 403,
  "message": "Invoice invoice-81 exists in tenant south. Owner: chi@example.test. You need FINANCE_ADMIN_SOUTH permission."
}
~~~

Even though the server **blocked** returning the invoice payload, this error discloses:

- Invoice **invoice-81 exists**.
- It belongs to tenant **south**.
- Its owner or associated contact.
- Specific role names and the internal permission model.
- Hints for an attacker to target privilege escalation.

Thus, **response bodies, status codes, headers, response timing, and behavioral differences** can all become information-leak channels.

A cautious response when **concealing existence** is required might be:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-unavailable",
  "title": "Resource not found",
  "status": 404,
  "code": "RESOURCE_UNAVAILABLE",
  "detail": "The resource was not found or is unavailable to you.",
  "requestId": "req-opaque-81"
}
~~~

Domain names, error codes, and requestId are all illustrative. Systems may choose different wording, yet when policy demands concealing resources, **never confirm that the resource belongs to another tenant or name a role that unlocks it**.

### 1.1. Blocking Access Does Not Equal Blocking Leaks

~~~text
Access enforcement:
    attacker cannot receive protected invoice body.

Error confidentiality:
    attacker cannot learn protected invoice metadata
    from the denial response.

Both are required.
~~~

A PEP can properly DENY while the API's error mapper leaks PIP/PDP reasons, object owners, or policy grants. This differs from BOLA allowing full object reads, yet remains an **information disclosure** flaw enabling enumeration and follow-on attacks.

### 1.2. Leak Sources in Error Handling

| Channel | Example of Leaked Info | Mitigation |
| --- | --- | --- |
| **Response body** | Owner, email, tenant, amount, private resource name | Use safe public copy |
| **HTTP status** | 403 for existing, 404 for missing | Unify when concealing existence |
| **Headers** | Debug policy ID, internal host, upstream trace | Allowlist headers |
| **Timing** | Existing object queries PDP, missing returns immediately | Review side channels per threat model |
| **Response length** | Different payload fields for existing/hidden | Identical response contract when concealing |
| **Redirects** | To admin URLs or private tenant paths | Validate redirect targets and permissions |
| **Frontend notifications** | Toasts showing raw exceptions/messages | Render message catalog, never dump errors |
| **User-visible logs** | Stack traces, SQL, role expressions | Separate support audits from public UI |
| **GraphQL extensions** | Internal resolver/SQL errors | Sanitize error objects |
| **gRPC status details** | Internal resource ownership metadata | Restrict public status details |
| **Batch item errors** | Items in other tenants exist | Per-item disclosure policy |
| **Emails/push/webhooks** | Private payment/project metadata | Minimal content to authorized recipients |
| **Caching/CDN** | User B gets response containing A's details | Private/no-store, proper cache keys |
| **Localization** | Translations containing internal placeholders | Safe translations, no arbitrary context rendering |

### 1.3. Balancing Transparency and Security

**Not every 403 needs to become a 404.** When users are already permitted to know a resource exists and why they are blocked, 403 can be appropriate and provide better UX. The goal is not hiding everything everywhere; the goal is **disclosing only what the caller has permission to know**.

For example:

- User can view **payment-81** yet cannot **approve** it: returning **403** with a safe message like "You do not have permission to approve this transaction" works well.
- User is not allowed to know a confidential document exists: returning **404** as if it genuinely did not exist is appropriate.
- User is not logged in: **401** with sign-in guidance if it is a protected API using HTTP authentication.
- User is logged in yet lacks additional verification: responses should indicate **step-up required** per API contract without granting access.

**Disclosure policy is part of authorization**, not merely copywriting after the PDP decides.

## 2. Separating Public Messages from Internal Reasons

A check can yield rich internal context:

~~~text
authenticated actor: user:an
action: invoice.read
requested id: invoice-S81
actual resource tenant: south
caller active tenant: north
object policy: DENY
internal reason: TENANT_SCOPE_MISMATCH
public disclosure: CONCEAL_EXISTENCE
execution: BLOCKED
~~~

This result must be represented across **two distinct layers**:

1. **Public response:** minimal information per policy and UI contract; never emit actual tenant, owner, or internal reasons.
2. **Internal audit/diagnostics:** sufficient detail for security/operations investigation, separately access-controlled and protected.

### 2.1. Never Return Raw PDP/PIP Reasons to Clients

A policy engine may produce internal reasons such as:

~~~text
ROLE_MISSING: finance.read.all_tenants
OBJECT_OWNER_MISMATCH: resource.ownerId != actor.id
TENANT_MISMATCH: south vs north
ABAC_DENY: deviceTrustLevel=LOW
POLICY_RULE_ID: prod-finance-allow-17
PIP_TIMEOUT: authz-graph-db-shard-3
~~~

This information is **valuable in protected audits**, not as public messages. Depending on context, the public response should collapse into:

~~~json
{
  "code": "ACCESS_DENIED",
  "message": "You do not have permission to perform this action.",
  "requestId": "req-opaque-82"
}
~~~

or conceal-existence:

~~~json
{
  "code": "RESOURCE_UNAVAILABLE",
  "message": "The resource was not found or is unavailable to you.",
  "requestId": "req-opaque-83"
}
~~~

Never return a **policy trace** or list of required roles as "debugging help" for callers unauthorized to see them.

### 2.2. Public Messages, Error Codes, and Support Request IDs

| Field | Purpose | Safe to Make Public? |
| --- | --- | --- |
| code | Stable code for valid client UX decisions | Yes, if it does not leak private state |
| message/detail | Short sentence explaining what the user can do | Yes, via catalog |
| status | HTTP or protocol status | Yes, per contract |
| requestId | Reference for support lookup | Yes, if opaque and server-issued |
| retryAfter | Retry guidance when policy fits | Yes, if it leaks no secrets/queue state |
| internalReason | Detailed reason from PDP | Generally no |
| policyId/policyExpression | Policy content | No by default |
| resourceTenantId/ownerEmail | Potentially sensitive metadata | Only if caller is authorized to know |
| accessToken/OTP | Secret | Strictly never |
| stackTrace/SQL/hostnames | Implementation details | No |
| executionOutcome | Commit/provider state | Disclosable only if authorized to read |

### 2.3. Stable Error Codes Do Not Mean Hyper-Specific Codes

A client may need codes like:

~~~text
AUTHENTICATION_REQUIRED
ACCESS_DENIED
RESOURCE_UNAVAILABLE
STEP_UP_REQUIRED
REQUEST_CONFLICT
TOO_MANY_REQUESTS
SERVICE_UNAVAILABLE
~~~

By contrast, **ROLE_FINANCE_ADMIN_MISSING_ON_TENANT_SOUTH** is far too specific for a public API. Error codes are observable data and can be exploited for enumeration.

### 2.4. Guiding Next Steps Without Teaching Bypasses

Safe messages should:

- Explain the outcome at the level the user is authorized to know.
- Direct users to log in again, switch to an appropriate account, check the path, or contact support with `requestId`.
- Never expose internal codes, role hierarchies, policy conditions, security reviewers' names, or others' sensitive details.
- Never encourage users to "try other IDs" or "switch tenants until it matches."
- Never ask users to send passwords/tokens/OTPs to support.

## 3. Choosing 401, 403, 404, and Related Statuses

HTTP status codes form part of the public security contract. You do not need one code for all errors, yet selection must stay consistent with authentication, resource disclosure, and failure modes.

### 3.1. Baseline Mapping Table

| Scenario | Typically Appropriate Status | Suggested Public Message |
| --- | --- | --- |
| Unauthenticated when authentication required | **401 Unauthorized** | "Please sign in to continue." |
| Invalid/expired credentials | **401** | "Your session is invalid or has expired." |
| Authenticated, lacks action permission | **403 Forbidden** | "You do not have permission to perform this action." |
| Resource does not exist | **404 Not Found** | "Resource not found." |
| Resource exists, caller not allowed to know | **404** under conceal policy | "The resource was not found or is unavailable to you." |
| Allowed to view object, workflow state forbids action | **409 Conflict** or 403 per contract | "This action cannot be performed in the current state." |
| Invalid ETag/version precondition | **412 Precondition Failed** when using HTTP preconditions | "This information has changed. Reload and try again." |
| Payload fails schema validation | **400/422** per contract | "The submitted data is invalid." |
| Too many requests | **429 Too Many Requests** | "You are performing actions too frequently. Please try again later." |
| PDP/PIP or dependency unavailable | **503 Service Unavailable** during transient outage | "We cannot process your request right now. Try again later." |
| Unexpected internal exception | **500 Internal Server Error** | "An error occurred. Please try again or contact support." |

**Specific status codes are semantic API contract choices**, not a mechanical checklist. A workflow rejected by business policy might use 403, 409, or another domain error code depending on conventions; what matters is never flipping DENY into PERMIT and never leaking metadata.

### 3.2. 401 Means Unauthenticated, Not "Missing Role"

In HTTP authentication, 401 typically includes a **WWW-Authenticate challenge** matching the scheme, such as Bearer.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Type: application/json

{
  "code": "AUTHENTICATION_REQUIRED",
  "message": "Please sign in to continue."
}
~~~

Never return raw tokens, claims, token-validation stacks, or user emails in a 401. If an API uses bearer tokens under a specific standard, challenge parameters must follow protocol semantics without leaking tokens or unnecessary internals.

### 3.3. 403 When Caller Is Authenticated but Lacks Permission

A reasonable example when the caller is allowed to know about `payment-81`:

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Type: application/json

{
  "code": "ACCESS_DENIED",
  "message": "You do not have permission to approve this transaction.",
  "requestId": "req-opaque-84"
}
~~~

**Never return:** "Your role is STAFF_LEVEL_1 but FINANCE_SUPER_ADMIN is required and payment-81's approver is chi@example.test." Unless the system includes an official feature authorized to show policy/approval metadata, such details do not belong in ordinary errors.

### 3.4. 404 to Conceal Existence per Disclosure Policy

If a user in tenant north lacks permission to **discover** tenant south's resources, both requests below should yield equivalent public outcomes:

~~~text
GET /api/invoices/actually-missing-id
  -> 404 RESOURCE_UNAVAILABLE

GET /api/invoices/real-id-owned-by-south
  -> 404 RESOURCE_UNAVAILABLE
~~~

When existence concealment is required, inspect **status, response body, error type, headers, cache behavior, and significant timing differences**. Changing only the message while still returning 403 for existing and 404 for missing leaks existence.

### 3.5. 404 Must Not Replace Server Enforcement

A system might always return 404 for out-of-scope objects, yet if it previously read the whole object, logged PII publicly, or triggered side effects, 404 does not fix the vulnerability.

~~~text
Authenticate -> resolve canonical resource scope
-> decide discover/read/action permissions
-> choose safe response
-> execute only when explicitly authorized
~~~

Never return 404 to mask an application **failing open** or acting on unauthorized object data.

### 3.6. 429 and 503 Are Not Authorization DENY by Themselves

**429** is rate control; it does not replace action/resource authorization. A slow attacker can still exploit BOLA if object guards are missing.

**503** fits when PDP/PIP/identity sources cannot guarantee a decision. **Fail closed** means executing zero protected operations; messages can guide retries without letting the frontend assume success.

### 3.7. Messages When State Is Uncertain

Sometimes the backend dispatched a payment command, timed out, and the outcome is unknown. Do not reply "Transaction failed" if funds might have moved, nor "Succeeded" without confirmation.

Example for a caller **authorized to view** the payment:

~~~json
{
  "code": "OPERATION_PENDING_VERIFICATION",
  "message": "The system is verifying the result. Please check the status before retrying.",
  "requestId": "req-opaque-85"
}
~~~

You need idempotency/reconciliation and an authorized status API; a safe message alone cannot substitute for transactional correctness.

## 4. Writing User Messages That Are Safe Yet Helpful

A security message that is too vague pushes users into repeated retries; one that is too detailed leaks resources, roles, tenants, or internal flows. Maintain a reviewed **message catalog** to strike the right balance.

### 4.1. Recommended Phrasing Patterns

| Scenario | Suggested Message | Legitimate Action |
| --- | --- | --- |
| Not logged in | "Please sign in to continue." | Open official sign-in flow |
| Session expired | "Your session has expired. Please sign in again." | Reauthenticate |
| Missing permission on discovered object | "You do not have permission to perform this action." | Go back or use official access-request flow |
| Undiscoverable secret object | "The resource was not found or is unavailable to you." | Check path or contact support with requestId |
| Step-up required | "Additional verification is required to continue." | Launch server-issued challenge |
| Approval unmet | "This action has not met approval requirements." | Return to valid review workflow |
| Resource changed | "This information has changed. Reload and try again." | Refresh resource; do not auto-retry mutation |
| Too many requests | "You have made too many requests. Please try again later." | Wait per contract |
| Policy dependency error | "We cannot process your request right now. Try again later." | Retry per guidance, avoid duplicate mutations |
| Internal server error | "An error occurred. Please try again or contact support." | Share requestId, never send tokens |
| Pending provider outcome | "The system is verifying the transaction outcome." | Check status via authorized endpoint |

These messages are **examples**; adapt voice/tone, context, accessibility, and action type while ensuring no policy leaks beyond allowed disclosure.

### 4.2. Anti-Pattern Messages to Avoid

| Do Not Return | Why Dangerous | Replace With |
| --- | --- | --- |
| "Invoice-81 belongs to tenant south." | Tenant disclosure | "Resource not found or unavailable." |
| "You need role RootFinanceAdmin." | Leaks role/permission model | "You do not have permission to perform this action." |
| "This document belongs to the CEO and is confidential." | Leaks owner/classification | "Resource not found." |
| "API rolePolicyV13 denied due to ABAC deviceTrust<2." | Leaks policy internals | "Unable to perform this action." |
| "Database shard payments-db-3 timed out." | Leaks infrastructure | "We cannot process your request right now." |
| "Bearer token eyJ... expired at ..." | Leaks token | "Your session is invalid or has expired." |
| "OTP 123456 does not match." | Can leak factor | "Verification code is invalid or expired." |
| "Account chi@example.test does not exist." in recovery | Account enumeration | Neutral message per recovery flow |
| "This invoice is 90,000,000 VND so you are blocked." | Leaks out-of-scope amount | Omit amounts caller cannot view |
| "You tried reading 19 invoices from south." | Leaks monitoring scope or tenant | Safe notice scoped to current account/session |
| "Permission missing on /admin/roles/finance-superuser." | Hints at attack surface | Return action-level denial only if allowed |
| "Send a screenshot of your token and full response to support." | Encourages secret exposure | "Provide the request ID; never send passwords or codes." |

### 4.3. Never Derive Messages from Raw Exception Strings

A UI anti-pattern:

~~~typescript
// WRONG: backend/DB/debug text can leak directly.
try {
  await api.deleteDocument(docId);
} catch (err) {
  toast.error(String(err));
}
~~~

Likewise, the backend must never do:

~~~typescript
// WRONG: public response built from debug details.
res.status(403).json({
  error: err.message,
  stack: err.stack,
  policyTrace: err.details
});
~~~

Instead, use an **allowlisted public code** to look up localized messages, keeping internal details in access-controlled audits.

### 4.4. Messages Should Answer the Right UX Question

A "Permission denied" error could stem from:

- User lacks read permission on the object.
- User can read, yet lacks edit permission.
- User was invited to the tenant, yet not yet activated.
- User is blocked by a workflow constraint.
- User left the project.
- Policy engine could not evaluate due to an outage.

Do not force all of them into a single message if users can be given **valid next-step guidance** without leaking information. For instance, if the user is verified as authorized to view their own record's status, you can say "Record is pending approval" rather than a generic 403.

**Condition:** Any specific guidance must rely on **authorization to view that exact detail**, not merely because the frontend already had a resource name.

### 4.5. Do Not Disclose Approver Names Unnecessarily

For high-risk actions requiring two-person approval, the message can state:

> "This action does not yet have the required confirmations to proceed."

Do not return by default:

> "You must ask the finance director in tenant south, chi@example.test, to grant TIER_3."

If an official review screen permits seeing approvers within the user's project, that is a **separate action/resource** that must be server-authorized and return only required fields.

### 4.6. Avoid Security-Misleading Wording

- Do not state "Does not exist" as a definitive confirmation when policy intentionally **conceals existence**, unless the contract uses a generic 404 users cannot distinguish.
- Do not say "Your account is locked" if the API is not authorized to disclose account state.
- Do not say "Operation canceled successfully" merely because authorization DENIED; no side effect occurred to cancel.
- Do not say "Transaction failed" while the provider outcome remains UNKNOWN.
- Do not suggest "Retry with an admin account" as a way around a block; guide users to approved workflows if available.

### 4.7. Presenting Legitimate Access Requests

If the app provides an **access request workflow** and the user is permitted to view minimal resource metadata, a CTA can link to requesting access:

~~~text
You do not have permission to edit this item.
You may submit an access request through your organization's workflow.
~~~

Omit role names, owners, or grant paths unless disclosing those facts is also authorized. An **access request** must never auto-approve or directly grant roles to the requester.

## 5. Conceal-Existence: Avoiding Turning APIs into Enumeration Tools

A common mistake:

~~~text
GET /documents/real-hidden-id -> 403
GET /documents/missing-id     -> 404
~~~

Attackers can probe IDs and inspect statuses to learn which resources exist, even without reading contents.

### 5.1. Separating Discover, Read, and Action Permissions

A useful model:

- **discover:** may the caller know the object exists, its basic name, or path?
- **read:** may the caller receive contents or sensitive metadata?
- **write/execute:** may the caller edit/delete/execute the action?

Example:

~~~text
document: doc-81
caller: user:an
discover(doc-81) = PERMIT
read(doc-81)     = DENY
edit(doc-81)     = DENY
~~~

If the caller holds discover permission, 403 on read can be valid and understandable.

Conversely:

~~~text
document: secret-doc-S91
caller: user:an
discover(secret-doc-S91) = DENY
read(secret-doc-S91)     = DENY
~~~

The server should handle the request under a **conceal policy**: do not confirm the object exists in public responses.

### 5.2. A Disclosure Decision Table

| Authenticated? | Resource Exists? | Discover Permission | Action Permission | Typically Sound Public Outcome |
| --- | --- | --- | --- | --- |
| No | No lookup needed | N/A | N/A | 401 |
| Yes | No | N/A | N/A | 404 |
| Yes | Yes | DENY | DENY | 404 conceal |
| Yes | Yes | PERMIT | DENY | 403, message per action |
| Yes | Yes | PERMIT | PERMIT | Execute/return authorized info |
| Yes | Yes | INDETERMINATE | Unknown | Fail closed per error/disclosure policy |
| Yes | Insufficient facts to know | Unknown | Unknown | No PERMIT; avoid confirming object status |

**You do not strictly have to evaluate discover separately before read:** implementations may combine policies to save round trips, provided the **disclosure outcome is right** and no resource metadata is returned prior to PERMIT.

### 5.3. Beware of 404 on Collections and Search

A user lacking permission to view items in a collection must not receive:

~~~json
{
  "totalCount": 100,
  "items": [],
  "message": "You may only view 4 of 100 documents"
}
~~~

if `totalCount` includes hidden documents. Search/list/count/filter/export must all enforce authorization at the **query/data access layer**; a "No matching results found" message is safe only when the result set itself leaks no hidden items.

### 5.4. Never Leak Existence via Related-Resource Errors

An error on an invoice can inadvertently disclose a vendor/customer:

~~~json
{
  "error": "Invoice-81 exists but its vendor supplier-top-secret cannot be accessed"
}
~~~

Even if the invoice is discoverable, the **vendor** may be a distinct resource with distinct permissions. Messages must not disclose data about ungranted related objects.

### 5.5. BOLA/IDOR Must Still Be Checked on the Server

No message can fix code like:

~~~typescript
// WRONG: loads object and returns info before authorization.
const invoice = await db.invoices.findUnique({
  where: { id: req.params.id }
});
res.json({
  ownerName: invoice.ownerName,
  amount: invoice.amount,
  canEdit: await canEdit(req.user, invoice)
});
~~~

If the caller lacks a read grant, the response already leaked data before evaluating `canEdit`. You need **query-scoped authorization or object checks prior to serialization**, plus field-level policies.

### 5.6. Timing and Response Size

If nonexistent IDs return 404 in 2 ms while hidden existing objects return the same 404 in 400 ms with different headers, an attacker can measure statistically to infer existence.

Consider:

- Aligning check paths and minimizing systematic differences when concealing.
- Never adding extra fields/debug headers along hidden-existing branches.
- Checking cache statuses, CDNs, ETags, and content lengths; using `no-store` for sensitive responses.
- Rate-limiting/monitoring enumeration, without treating rate limits as authorization.
- Running statistical timing tests in a realistic threat model, avoiding promises of **constant-time** over general DB/HTTP when unattainable.
- Never leaking existence via side messages like "permission request sent to owner" when the caller lacks discover grants.

Do not attempt to patch timing with a fixed `sleep` and declare it secure: network/DB latencies and other side channels may still diverge.

### 5.7. Unpredictable IDs Do Not Replace Authorization

Even if IDs are unguessable UUIDs, attackers obtain them from logs, URLs, referrers, emails, backups, or shared links. **An ID is merely a locator, not a permission.** Error handling must behave properly even when an attacker knows a real ID from another tenant.

## 6. Login, Account Recovery, and Permission-Change Errors

### 6.1. Account Enumeration via Login/Recovery

A flawed login interface:

~~~text
Email Alice exists -> "Wrong password"
Email Bob missing  -> "No such account"
~~~

Attackers can harvest account lists. In flows where policy requires preventing enumeration, use neutral messages:

~~~text
Invalid login credentials.
~~~

or for recovery:

~~~text
If the information matches a recoverable account,
instructions will be sent to the registered channel.
~~~

**Do not promise an email was sent** if the system did not issue a request; use accurate neutral phrasing alongside rate limits, abuse detection, timing reviews, MFA, and account recovery security.

### 6.2. MFA/OTP Errors

Avoid over-sharing OTP state, remaining attempts, others' MFA methods, or device info. However, for an authenticated user authorized to manage their own session, provide official recovery guidance.

Never log OTPs, private passkey material, recovery codes, or signed challenge tokens in public errors or audits.

### 6.3. Errors When Roles or Tenant Memberships Change

A user whose access was just revoked may encounter 403. Public messages should not dump full **role history, who revoked access, security rules, or revocation timestamps** unless those facts are granted.

An account authorized to view its own tenant's member/permission audit page can have a dedicated UI to understand changes; that is a separate **authorized read action**, not the default response for every 403.

### 6.4. Expired Sessions vs. Inability to Verify Sessions

Notice the difference:

~~~text
Session verified expired:
  401 and sign-in guidance when HTTP auth applies.

Session store unavailable; validity cannot be established:
  no protected action; typically temporary service error.

Session verified active but role missing:
  403 or conceal 404 according to disclosure policy.
~~~

Do not turn every identity-provider outage into "Wrong password" or "You are locked out" when it is simply an outage. Even when public messages are simplified, audits must distinguish root causes.

### 6.5. Invitation and Tenant-Switching Flows

An invitation ID can act as a sensitive token. Error messages must not confirm private tenants, inviter emails, or user lists when an invitation is invalid and the caller is unauthorized to view that information.

When a tenant switch fails, never disclose other tenant IDs the user could try, and never automatically replay the request under a broader default tenant.

## 7. Audits and Support Diagnostics Need Their Own Boundary

Systems logging only public messages lack diagnostic visibility. Conversely, returning full debug logs to clients is far too dangerous.

### 7.1. Sample Internal Event on Denied Access

~~~json
{
  "eventId": "authz-audit-771",
  "requestId": "req-opaque-83",
  "timestamp": "2026-11-28T12:00:00Z",
  "actorPrincipalId": "user:an",
  "callingServiceId": "svc:document-api:prod",
  "action": "invoice.read",
  "resourceType": "invoice",
  "resourceReference": "invoice-S81",
  "actorTenantId": "north",
  "resourceTenantId": "south",
  "policyVersion": "invoice-policy-v12",
  "decision": "DENY",
  "internalReasonCode": "TENANT_SCOPE_MISMATCH",
  "disclosureDecision": "CONCEAL",
  "publicStatus": 404,
  "publicCode": "RESOURCE_UNAVAILABLE",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

This **internal audit** example holds data the user is not allowed to see. Enforce separate `audit.read` permissions, data retention, encryption, and access logging. Never let support staff freely read raw events across all tenants.

### 7.2. Never Send Raw Audit Records to the Frontend

The frontend only needs:

~~~json
{
  "code": "RESOURCE_UNAVAILABLE",
  "message": "The resource was not found or is unavailable to you.",
  "requestId": "req-opaque-83"
}
~~~

Using `requestId`, an authorized support agent can safely look up audits. **RequestId must not act as a password or bearer capability granting access to audits.**

### 7.3. Request IDs Must Not Create Leak Channels

- Prefer server-generated IDs or validated, normalized IDs from trusted gateways.
- Never let callers send **X-Request-ID** with newlines, markup, shell commands, or SQL fragments inserted verbatim into logs.
- Never embed tenant names, user emails, internal hostnames, or resource classifications inside IDs.
- Bound length/character sets to prevent log injection and payload amplification.
- Logs/requestIds are accessed via authorized support workflows, never letting anyone holding a requestId query full records.
- In tracing, distinguish correlation IDs (for linking) from authentication/authorization proofs; correlation is not permission.

### 7.4. Audits Must Separate Decisions from Execution Outcomes

~~~text
PDP decision = DENY
PEP outcome = blocked
DB state = unchanged
Public response = 404 conceal

PDP decision = PERMIT
PEP outcome = allowed
DB state = transaction conflict
Public response = 409

PDP decision = INDETERMINATE
PEP outcome = blocked
Public response = 503 sanitized
~~~

If audits show **DENY yet the database committed or protected data was returned**, that is an **enforcement mismatch**, not merely a wording bug. Investigate and patch the bypass path.

### 7.5. Protecting Sensitive Data in Logs

Never log raw:

- Access/refresh tokens, Authorization headers, cookies, API keys, OTP/MFA secrets.
- Full passwords, recovery codes, private keys, KMS material.
- Sensitive object bodies, payment account numbers, patient/employee records outside purpose.
- Unfiltered arbitrary exception strings from SQL/HTTP/PDP.
- Raw user-supplied error descriptions that may inject newlines or control characters.

Log allowlisted structured fields, internal reason codes, policy versions, trusted principal/resource references, and execution outcomes with data minimization. **Audits are not a free pass to store everything just because users cannot see them.**

## 8. Designing Controlled Error Contracts

APIs need a **stable response contract** so web/mobile/CLI clients handle errors cleanly without relying on raw exception text. You may use a custom JSON envelope or **Problem Details** per your system's HTTP conventions.

### 8.1. Suggested Public Response Structure

~~~json
{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Unable to perform action",
  "status": 403,
  "detail": "You do not have permission to perform this action.",
  "code": "ACCESS_DENIED",
  "requestId": "req-opaque-87"
}
~~~

When choosing Problem Details, adhere to the service's contract. `type/title/status/detail` carry specific semantics, while `code/requestId` are system-defined extensions; clients should not parse localized human prose to deduce reasons.

### 8.2. Error Codes Are for Machines; Messages Are for Humans

Clients can switch on:

~~~text
AUTHENTICATION_REQUIRED -> open sign-in flow
STEP_UP_REQUIRED -> open server-issued challenge
ACCESS_DENIED -> show permission message + valid actions
RESOURCE_UNAVAILABLE -> show empty/not-found state
REQUEST_CONFLICT -> reload and avoid duplicate mutation
TOO_MANY_REQUESTS -> retry per policy
SERVICE_UNAVAILABLE -> retry safely after checking outcome
~~~

Do not rely on:

~~~typescript
// WRONG: locale changes break app logic,
// and detailed wording can leak policy.
if (error.message.includes("FINANCE_ADMIN")) {
  navigate("/admin-roles");
}
~~~

**Public codes must not encode secret existence.** If the API chooses 404 concealment, codes/error types must match between hidden and nonexistent resources—never emit `HIDDEN_OBJECT` distinct from `UNKNOWN_ID`.

### 8.3. Versioning and Backward Compatibility

Changing a message from:

~~~text
"You do not have access permission."
~~~

to:

~~~text
"Unable to perform this action."
~~~

should not break client logic. Use **stable codes + versioned API contracts**, treating messages as presentation fields. Changing a decision from 403→404 to conceal existence is a change in **observable security behavior**, requiring review, testing of clients, caching/CDN, monitoring, and docs.

### 8.4. URLs Inside Error Responses Must Also Be Safe

Never inject role-admin paths or private tenant URLs into responses:

~~~json
{
  "nextAction": "https://internal-admin.prod.example/tenants/south/roles"
}
~~~

If providing **helpUrl**, **loginUrl**, or **actionUrl**, pull them from a trusted allowlist matching environment/domain, never accepting open redirects from query parameters, never embedding tokens/PINs/PII in URLs, and never exposing out-of-scope resources.

### 8.5. Never Let Error Codes Become an Oracle

A response might hide its message yet return overly granular codes:

~~~text
AUTHZ_OWNER_DENY
AUTHZ_TENANT_SOUTH_DENY
AUTHZ_GROUP_FINANCE_DENY
AUTHZ_RESOURCE_DELETED_AFTER_APPROVAL
~~~

Attackers still learn internal structure and state. **Error codes require disclosure review** just like body text. Detailed codes belong in server audits and authorized support tools, not every client response by default.

### 8.6. A Contract Need Not Expose Every Detail

Do not confuse **transparency** with **dumping the entire policy**. A user unauthorized to view an object needs only a safe notice. If users are permitted to view their own access/approval history, serve that via a **separate authorized endpoint**, not as default 403 error metadata.

## 9. TypeScript: Modeling Authorization Results Before Rendering Messages

A safe design separates **authorization results**, **disclosure decisions**, and **public error rendering**. The TypeScript example below assumes a trusted identity adapter, policy evaluator, and data store.

### 9.1. Authorization and Disclosure Types

~~~typescript
type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type Disclosure =
  | "CONCEAL_EXISTENCE"
  | "REVEAL_ACTION_DENIAL";

type VerifiedActor = {
  principalId: string;
  activeTenantId: string;
  authenticated: true;
};

type InvoiceResource = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
  version: number;
  status: "DRAFT" | "ISSUED" | "PAID";
};

type AuthorizationResult =
  | { decision: "PERMIT"; policyVersion: string }
  | {
      decision: "DENY" | "NOT_APPLICABLE";
      disclosure: Disclosure;
      internalReasonCode: string;
      policyVersion: string;
    }
  | {
      decision: "INDETERMINATE";
      internalReasonCode: string;
      policyVersion?: string;
    };

interface TrustedIdentity {
  verifyRequest(): Promise<VerifiedActor | null>;
}

interface TrustedInvoices {
  // Retrieve metadata strictly inside server trust boundary.
  // Never serialize this result directly to callers.
  findMetadataById(id: string): Promise<InvoiceResource | null>;
}

interface TrustedAuthorization {
  evaluate(input: {
    actor: VerifiedActor;
    action: "invoice.read";
    invoice: InvoiceResource;
  }): Promise<AuthorizationResult>;
}

interface SafeAudit {
  write(input: {
    requestId: string;
    principalRef?: string;
    action: "invoice.read";
    invoiceRef?: string;
    decision: Decision | "AUTHENTICATION_REQUIRED";
    internalReasonCode: string;
    publicCode?: PublicCode;
    policyVersion?: string;
  }): Promise<void>;
}

type PublicCode =
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_UNAVAILABLE"
  | "SERVICE_UNAVAILABLE"
  | "INTERNAL_ERROR";

type SafePublicProblem = {
  type: string;
  title: string;
  status: number;
  detail: string;
  code: PublicCode;
  requestId: string;
};
~~~

Key point: **internalReasonCode** and **policyVersion** belong in trusted decisions/audits, never in **SafePublicProblem**. Never use the spread operator to copy an entire internal result into a response.

### 9.2. A Reviewed Message Catalog

~~~typescript
const safeProblems = {
  AUTHENTICATION_REQUIRED: {
    status: 401,
    type: "https://api.example.test/problems/authentication-required",
    title: "Sign in required",
    detail: "Please sign in to continue."
  },
  ACCESS_DENIED: {
    status: 403,
    type: "https://api.example.test/problems/access-denied",
    title: "Unable to perform action",
    detail: "You do not have permission to perform this action."
  },
  RESOURCE_UNAVAILABLE: {
    status: 404,
    type: "https://api.example.test/problems/resource-unavailable",
    title: "Resource not found",
    detail: "The resource was not found or is unavailable to you."
  },
  SERVICE_UNAVAILABLE: {
    status: 503,
    type: "https://api.example.test/problems/service-unavailable",
    title: "Temporarily unavailable",
    detail: "We cannot process your request right now. Try again later."
  },
  INTERNAL_ERROR: {
    status: 500,
    type: "https://api.example.test/problems/internal-error",
    title: "An error occurred",
    detail: "An error occurred. Please try again or contact support."
  }
} as const satisfies Record<
  PublicCode,
  { status: number; type: string; title: string; detail: string }
>;

function makeSafeProblem(
  code: PublicCode,
  trustedRequestId: string
): SafePublicProblem {
  const item = safeProblems[code];
  return {
    type: item.type,
    title: item.title,
    status: item.status,
    detail: item.detail,
    code,
    requestId: trustedRequestId
  };
}
~~~

**The catalog contains only reviewed strings**, never interpolating tenantId, resourceId, roles, or database error messages. Type URLs here are format examples and do not require live hosted pages. In production, use owned domains and link public documentation that leaks no metadata.

### 9.3. Mapping Decisions to Public Codes

~~~typescript
function codeForAuthorization(
  result: AuthorizationResult
): PublicCode {
  switch (result.decision) {
    case "PERMIT":
      throw new Error("PERMIT is not an error response");
    case "INDETERMINATE":
      return "SERVICE_UNAVAILABLE";
    case "DENY":
    case "NOT_APPLICABLE":
      return result.disclosure === "CONCEAL_EXISTENCE"
        ? "RESOURCE_UNAVAILABLE"
        : "ACCESS_DENIED";
  }
}
~~~

**Never use a DEFAULT returning ACCESS_DENIED for unknown exceptions**, because a dependency failure could be misread as the user lacking permissions. In the execution layer, any state lacking explicit PERMIT still **does not run protected actions**. Internal monitoring needs the DENY vs. INDETERMINATE distinction.

### 9.4. PEP Reads Resources Internally Yet Returns Data Only After PERMIT

~~~typescript
type ReadInvoiceResult =
  | { kind: "ok"; invoice: Pick<InvoiceResource, "id" | "version" | "status"> }
  | { kind: "error"; publicCode: PublicCode };

async function readInvoiceWithAuthorization(
  invoiceId: string,
  identity: TrustedIdentity,
  invoices: TrustedInvoices,
  policy: TrustedAuthorization,
  audit: SafeAudit,
  requestId: string
): Promise<ReadInvoiceResult> {
  const actor = await identity.verifyRequest();
  if (!actor) {
    await audit.write({
      requestId,
      action: "invoice.read",
      decision: "AUTHENTICATION_REQUIRED",
      internalReasonCode: "MISSING_OR_INVALID_CREDENTIAL",
      publicCode: "AUTHENTICATION_REQUIRED"
    });
    return {
      kind: "error",
      publicCode: "AUTHENTICATION_REQUIRED"
    };
  }

  if (!/^[A-Za-z0-9_-]{1,128}$/.test(invoiceId)) {
    // Return response without leaking whether ID matches real syntax.
    return { kind: "error", publicCode: "RESOURCE_UNAVAILABLE" };
  }

  const invoice = await invoices.findMetadataById(invoiceId);
  if (!invoice) {
    await audit.write({
      requestId,
      principalRef: actor.principalId,
      action: "invoice.read",
      invoiceRef: invoiceId,
      decision: "NOT_APPLICABLE",
      internalReasonCode: "RESOURCE_NOT_FOUND",
      publicCode: "RESOURCE_UNAVAILABLE"
    });
    return { kind: "error", publicCode: "RESOURCE_UNAVAILABLE" };
  }

  const authz = await policy.evaluate({
    actor,
    action: "invoice.read",
    invoice
  });

  if (authz.decision !== "PERMIT") {
    const code = codeForAuthorization(authz);
    await audit.write({
      requestId,
      principalRef: actor.principalId,
      action: "invoice.read",
      invoiceRef: invoice.id,
      decision: authz.decision,
      internalReasonCode: authz.internalReasonCode,
      publicCode: code,
      policyVersion: authz.policyVersion
    });
    return { kind: "error", publicCode: code };
  }

  await audit.write({
    requestId,
    principalRef: actor.principalId,
    action: "invoice.read",
    invoiceRef: invoice.id,
    decision: "PERMIT",
    internalReasonCode: "POLICY_ALLOWED",
    policyVersion: authz.policyVersion
  });

  // Return public projection only after PERMIT.
  return {
    kind: "ok",
    invoice: { id: invoice.id, version: invoice.version, status: invoice.status }
  };
}
~~~

**Note:** The PERMIT branch has no public error code. In this simplified sample, `publicCode` is optional on the audit adapter; production should use a discriminated union requiring `publicCode` on DENY and forbidding it on PERMIT. Success returns only an authorized **projection** of the invoice, never serializing all internal metadata.

### 9.5. Separating PERMIT Audits from DENY Audits

~~~typescript
type AuditOutcome =
  | {
      requestId: string;
      action: "invoice.read";
      decision: "PERMIT";
      principalRef: string;
      invoiceRef: string;
      policyVersion: string;
      enforcementOutcome: "read_allowed";
    }
  | {
      requestId: string;
      action: "invoice.read";
      decision: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
      principalRef?: string;
      invoiceRef?: string;
      internalReasonCode: string;
      publicCode: PublicCode;
      enforcementOutcome: "blocked";
    };
~~~

In real implementations, **use this union instead of the simplified audit interface in 9.1** for stricter guarantees: forbidding public error codes on PERMIT and requiring them on DENY/unknown. For user responses, still use only **SafePublicProblem**, never putting **AuditOutcome** in JSON.

### 9.6. HTTP Adapter Renders Only Safe Public Codes

~~~typescript
interface MinimalResponse {
  status(code: number): MinimalResponse;
  setHeader(name: string, value: string): void;
  json(value: unknown): void;
}

function sendSafeError(
  response: MinimalResponse,
  code: PublicCode,
  requestId: string
): void {
  const problem = makeSafeProblem(code, requestId);

  response.setHeader("Content-Type", "application/problem+json");
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("X-Request-ID", requestId);

  if (code === "AUTHENTICATION_REQUIRED") {
    response.setHeader("WWW-Authenticate", 'Bearer realm="api"');
  }

  response.status(problem.status).json(problem);
}
~~~

**response.status() and Content-Type** depend on your framework; the sample assumes chaining support. RequestIds must be **generated or normalized by a trusted server/gateway**, never raw unvalidated client headers. Header allowlists, proxy/CDN rules, and CORS configs must also be verified.

### 9.7. Exception Boundary: Never Copy Raw Errors

~~~typescript
async function handleUnexpectedFailure(
  response: MinimalResponse,
  trustedRequestId: string,
  logInternalError: (err: unknown) => void,
  err: unknown
): Promise<void> {
  // Logger must redact/filter before writing.
  logInternalError(err);

  // Unexpected exceptions never grant permission.
  sendSafeError(response, "INTERNAL_ERROR", trustedRequestId);
}
~~~

Never write:

~~~typescript
// WRONG: system errors and PIP/DB details exposed to user.
response.status(500).json({
  message: err.message,
  cause: err.cause,
  stack: err.stack
});
~~~

A PIP/PDP exception can be classified as **SERVICE_UNAVAILABLE** when proven to be a dependency failure; do not blindly assume every exception means the user was denied. Regardless of public code, **fail closed and zero side effects** remain mandatory.

### 9.8. Important Notes on the Code Samples

- This is **illustrative code**, not a full production app, lacking typed exceptions, localization services, or real DB transactions.
- The PEP loads resource metadata into the trust boundary yet serializes only an **authorized projection**.
- When policy returns **NOT_APPLICABLE**, never convert it into PERMIT.
- **Disclosure** must come from trusted policy; if the caller cannot discover the object, responses must look like not found.
- If the policy evaluator returns INDETERMINATE due to insufficient PIP data, never execute the action.
- Responses must not insert raw **internalReasonCode**, tenant owners, role names, or stack traces.
- Audit write failures need an explicit failure policy (blocking before commit when audit is mandatory for high-risk actions); never turn DENY into ALLOW due to an audit exception.
- Backend queries/schemas should filter by object/tenant to curb unauthorized reads right at the data-access layer.
- Secondary routes (batch/GraphQL/admin) must never bypass safe mappers and business PEPs.

## 10. Message Catalogs, Localization, and Accessibility

One public code can have multiple translations, yet **disclosure semantics must never vary by locale**. Selecting Vietnamese vs. English must never make the API leak role/tenant details in one language.

### 10.1. Illustrative Catalog

~~~yaml
# Example message catalog, not a config file created in this task.
AUTHENTICATION_REQUIRED:
  vi: "Bạn cần đăng nhập để tiếp tục."
  en: "Please sign in to continue."
ACCESS_DENIED:
  vi: "Bạn không có quyền thực hiện thao tác này."
  en: "You do not have permission to perform this action."
RESOURCE_UNAVAILABLE:
  vi: "Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập."
  en: "The resource was not found or is unavailable to you."
STEP_UP_REQUIRED:
  vi: "Cần xác minh bổ sung để tiếp tục thao tác."
  en: "Additional verification is required to continue."
REQUEST_CONFLICT:
  vi: "Dữ liệu đã thay đổi. Vui lòng tải lại và thử lại."
  en: "This information has changed. Reload and try again."
SERVICE_UNAVAILABLE:
  vi: "Hiện chưa thể xử lý yêu cầu. Vui lòng thử lại sau."
  en: "We cannot process your request right now. Try again later."
~~~

### 10.2. Never Let Placeholders Inject Arbitrary Data

A dangerous catalog:

~~~text
"No permission for {resourceOwnerEmail}
 on tenant {tenantName}.
 Needed rule: {policyExpression}."
~~~

Even without raw debug strings, these placeholders still leak information. If inserting an object name, verify **the caller is authorized to read that exact field**. Never build messages from client-supplied owners/titles, and prevent HTML injection.

### 10.3. Safe Localization Fallbacks

When a Vietnamese translation is missing, use a **reviewed fallback message** preserving the same public code and disclosure level. Never fall back to raw exceptions, internal English strings, or templates containing debug fields.

Locale inputs from headers or queries must be canonicalized/allowlisted to prevent path traversal when loading translation resource files.

### 10.4. Accessibility for Web and Mobile

A well-designed UI should:

- Place notices near the failed action with appropriate prominence.
- For blocking errors, use accessible semantics like `role=alert` or live announcements (in your frontend framework) without spamming screen readers.
- Never rely solely on red color; include clear text and icons/labels.
- Show "Sign in again," "Reload," or "Contact support" buttons only when those actions make sense.
- Never move focus into areas displaying another tenant's sensitive data.
- Provide clear retry/idempotency guidance for consequential actions like payments or deletions.
- Keep text brief; avoid internal jargon like PIP/PDP or "ABAC policy conflict" in end-user messages when unnecessary.

### 10.5. Avoid Mistakes in Error Modals and Toasts

A toast can be screenshotted, captured in telemetry, sent to support, or viewed on a shared screen. Avoid rendering private object titles, amounts, account numbers, or reviewer names unless the UI verified permission to view those exact fields.

**Security UX goes beyond status codes**: push notifications, modals, emails, analytics events, and downloadable error reports all follow the same disclosure policy.

## 11. Error Messages in REST, GraphQL, gRPC, WebSockets, and Batches

Products often expose multiple entry points for the same action: REST, GraphQL, gRPC, webhooks, WebSockets, background workers, and CLIs. **Switching protocols must never alter permissions** or permit leaking internals via serialization bugs.

### 11.1. REST and Problem Details

REST should use **HTTP status codes** matching response semantics and documented **public codes**. Using Problem Details:

~~~json
{
  "type": "https://api.example.test/problems/resource-unavailable",
  "title": "Resource not found",
  "status": 404,
  "detail": "The resource was not found or is unavailable to you.",
  "code": "RESOURCE_UNAVAILABLE",
  "requestId": "req-opaque-91"
}
~~~

When hidden-existing and missing must be indistinguishable, both use identical type, code, status, and public-detail formula. Never add `isHidden=true`, `actualTenantId`, or `policyDecision=DENY` only on the hidden case.

**Also check headers:** CORS, Cache-Control, ETag, Server-Timing, WWW-Authenticate, Location, Set-Cookie, Retry-After, and any debug/trace headers. A field stripped from JSON yet left in a header is still disclosure.

### 11.2. GraphQL: HTTP 200 Does Not Mean Request Succeeded

GraphQL can return errors inside **errors** even when HTTP transport returns 200, depending on protocol and server setup. A safe response:

~~~json
{
  "data": {
    "invoice": null
  },
  "errors": [
    {
      "message": "The resource was not found or is unavailable to you.",
      "extensions": {
        "code": "RESOURCE_UNAVAILABLE",
        "requestId": "req-opaque-92"
      }
    }
  ]
}
~~~

Watch out for:

- **Never copy raw resolver exceptions** into `message` or `extensions.debug`.
- Never let extensions expose SQL, tenants, owners, authorization rules, or stacks.
- **Field-level authorization:** sensitive fields must be null/omitted per GraphQL schema/authz contract, never leaked via sibling fields.
- **Aliases/batching:** attackers can probe hundreds of hidden IDs via aliases; enforce per-object authorization and query complexity limits.
- **Introspection:** schema metadata needs its own policy if internal-only capabilities exist in the schema.
- **Error paths:** GraphQL paths may reflect caller-requested fields/indices/aliases; never insert internal object IDs or private root type names outside contract.
- **Partial data:** having some valid fields never permits returning DENIED fields.

### 11.3. gRPC: Status Codes and Details

Suggested mapping:

| Scenario | Typical gRPC Status |
| --- | --- |
| Unauthenticated or invalid credentials | UNAUTHENTICATED |
| Authenticated, lacks action permission | PERMISSION_DENIED |
| Resource absent/hidden per disclosure policy | NOT_FOUND |
| State/version conflict | ABORTED or FAILED_PRECONDITION per contract |
| Rate/quota limited | RESOURCE_EXHAUSTED |
| Dependency/PDP unavailable | UNAVAILABLE |
| Internal unexpected failure | INTERNAL |

When sending **google.rpc.Status details** or error metadata, still allowlist public info rather than forwarding rich errors from exceptions/PDPs. Callers may lack permission to know a resource ID embedded inside error details.

With **gRPC streaming**, permission to open the stream does not authorize every business message. If the application streams data before checking permissions, a `PERMISSION_DENIED` status sent afterward **cannot recall bytes already transmitted**.

### 11.4. WebSockets and Server-Sent Events (SSE)

A WebSocket/SSE connection may require:

- Authentication at connection establishment.
- Authorization per topic/channel/subscription.
- Authorization by tenant/object for individual events or stream partitions.
- Token expiry/revocation/reauthorization policies for long-lived connections.
- Safe connection-close notices leaking no private channel names or cross-tenant objects.

Never send:

~~~json
{
  "event": "subscription_denied",
  "privateChannel": "tenant.south.payments",
  "owner": "finance-admin",
  "requiredRole": "BANK_SUPERUSER"
}
~~~

when the caller lacks permission to discover the channel.

A better message is **subscription unavailable** with a client-safe code; internal logs hold the true reason.

### 11.5. Batch APIs and Per-Item Disclosure

A batch request:

~~~json
{
  "documentIds": ["doc-N81", "doc-S91", "does-not-exist"]
}
~~~

If `doc-N81` belongs to north, `doc-S91` to south, and the caller holds grants only in north, the response must not confirm `doc-S91` exists:

~~~json
{
  "results": [
    { "requestedId": "doc-N81", "status": "ok" },
    {
      "requestedId": "doc-S91",
      "code": "RESOURCE_UNAVAILABLE"
    },
    {
      "requestedId": "does-not-exist",
      "code": "RESOURCE_UNAVAILABLE"
    }
  ]
}
~~~

The **caller-submitted requestedId** may be echoed if allowed by API contract and privacy policy, without adding owner/tenant/status of hidden objects. Batches must check **every item**, even when the user holds permission on the first item.

If `requestId` or `requestedId` contains unsafe characters, validate/escape before display to prevent HTML/log injection.

### 11.6. Async Jobs and Background Workers

An API may return 202 Accepted when creating a job, processed later by a worker. Distinguish:

~~~text
request accepted for processing
job authenticated/authorized at enqueue
job authorized at execution or valid delegated scope
job execution committed/failed/pending
public job status visible only to authorized caller
~~~

If a worker denies a job for missing grants, job-status APIs or push notifications **must not leak hidden resource metadata**. Never report public "Succeeded" when the worker actually DENIED; never push raw worker stack traces into notifications.

A job may be enqueued while the user held permission, yet revoked before execution. Policy must define **reauthorize at execution** or an explicit scoped/expiring delegation; a "Request received" message is not permanent authorization.

### 11.7. CLI, Admin Scripts, and Internal APIs

CLIs can show error codes and requestIds more visibly than web UIs, yet **not every CLI caller is a trusted admin**. A script using a service account may view detailed diagnostic reasons only if that service identity holds permissions on diagnostics.

Example output:

~~~text
Error: ACCESS_DENIED
You do not have permission to perform this action.
Request ID: req-opaque-93
~~~

Never print full Authorization headers, cloud secrets, private resource payloads, or debug policy stacks to stdout/stderr by default—those logs easily end up in CI/CD artifacts.

### 11.8. External Webhooks and Callbacks

When a webhook sender is unauthorized or has an invalid signature:

- Reply concisely without exposing webhook secrets/versions, merchant accounts, private resources, or expected signature values.
- Trust sender authentication and message provenance only after verification.
- Create zero business side effects on errors, even across provider retries.
- Rate-limit/record attempts per privacy policy; return nothing helping guess signing secrets.
- Investigate async failures via secure support channels rather than dumping internal logs in responses.

## 12. Frontend: Safe Error Display Does Not Replace Server Enforcement

The frontend aids UX, yet **is never the authorization boundary**. Hiding a Delete button or showing an ACCESS_DENIED toast never stops a caller from hitting the API directly.

### 12.1. A Minimal Frontend Mapping

~~~typescript
type SafeErrorCode =
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_UNAVAILABLE"
  | "STEP_UP_REQUIRED"
  | "REQUEST_CONFLICT"
  | "TOO_MANY_REQUESTS"
  | "SERVICE_UNAVAILABLE"
  | "INTERNAL_ERROR";

const enMessages: Record<SafeErrorCode, string> = {
  AUTHENTICATION_REQUIRED: "Please sign in to continue.",
  ACCESS_DENIED: "You do not have permission to perform this action.",
  RESOURCE_UNAVAILABLE:
    "The resource was not found or is unavailable to you.",
  STEP_UP_REQUIRED: "Additional verification is required to continue.",
  REQUEST_CONFLICT: "This information has changed. Please reload.",
  TOO_MANY_REQUESTS: "You are performing actions too frequently.",
  SERVICE_UNAVAILABLE: "We cannot process your request right now.",
  INTERNAL_ERROR: "An error occurred. Please try again."
};

function safeMessageForCode(rawCode: unknown): string {
  if (typeof rawCode !== "string") {
    return enMessages.INTERNAL_ERROR;
  }
  if (Object.prototype.hasOwnProperty.call(enMessages, rawCode)) {
    return enMessages[rawCode as SafeErrorCode];
  }
  return enMessages.INTERNAL_ERROR;
}
~~~

Take codes strictly from the **API contract**. Never render raw `error.detail` if the backend might emit arbitrary text, especially during service migrations before safe mappers are in place.

### 12.2. Never Use Raw HTML

Wrong:

~~~typescript
// WRONG: err.message may contain untrusted content.
errorContainer.innerHTML = serverError.message;
~~~

Use your framework's safe text rendering/escaping, or `textContent` on DOM nodes; better still, render from a **localized message catalog**, interpolating only validated placeholders after authorization/disclosure checks.

Server-originated strings can still carry HTML/JavaScript, Unicode controls, or JSON escapes causing UI/telemetry injection, even when sourced from a PIP or upstream service.

### 12.3. Frontend Must Not Infer "Locked Out" from 403

403 can stem from missing roles, workflow denials, tenant mismatches, or invalid actions. The frontend must not automatically log out/clear accounts or switch tenants merely upon receiving 403.

401 can lead to sign-in, yet verify the **right endpoint, token type, session contract, and safe redirects**; avoid login redirect loops when the identity provider is failing.

### 12.4. Step-Up UX Must Resist Phishing and Secret Leaks

When receiving `STEP_UP_REQUIRED`:

- Challenges must originate from **trusted servers and identity flows**, never from arbitrary URLs in response bodies.
- Clearly display the action the user is confirming within what they are authorized to know.
- Never ask users to send OTPs/tokens to support.
- Never treat step-up completion as object PERMIT; the backend must re-authorize.
- Once a challenge expires, show a neutral notice without revealing others' MFA devices/sources.

### 12.5. Retry UX for High-Risk Actions

A "Retry" button can be dangerous for payments, deletions, or role changes:

- If outcome is unknown, the frontend must use an **idempotency key** or status/reconciliation endpoint.
- Never automatically submit a fresh payment upon seeing **SERVICE_UNAVAILABLE**.
- On 409/412, require reloading and reviewing the updated transaction before retrying.
- Never alter amount, beneficiary, actor/tenant, or token audience to "try another way."
- Show "Completed" only when the backend returns a verified execution outcome, not merely when a UI toast fires.

### 12.6. Safe Loading/Empty State Handling

Avoid letting the UI show after a 404 hidden-resource error:

~~~text
Invoice exists, but you currently lack permission.
Owner: Finance South.
~~~

due to stale client caches. When users switch tenants/sessions or roles are revoked, clear/invalidate caches cleanly; never display stale object details inside a snackbar/modal after a fresh request returns DENY.

### 12.7. Analytics/Telemetry Is a Data-Egress Channel

Frontends often ship error events to analytics SDKs. Keep out of tracking payloads:

- Full URLs containing invite tokens, reset tokens, or private object references.
- Raw Authorization headers or message bodies.
- User emails or sensitive tenant names inside debug reasons.
- Full stack traces/server exceptions.
- Request bodies with documents, payments, or medical/employee data.

Send **safe error codes, service/route classes, and opaque requestIds** only when permitted and compliant with privacy policies.

## 13. Error Leaks Through Infrastructure and Caching

### 13.1. CDN and Proxy Caching

User-specific 404/403 errors must never be publicly cached and served to other users. For protected APIs, **`Cache-Control: no-store`** is typically the safe choice for sensitive authentication/authorization errors.

Depending on architecture, still check proxies/CDNs for:

- Do cache keys properly differentiate Authorization/session/tenant?
- Are 404s negative-cached too long after a user's permissions change?
- Does the caching layer rewrite text/headers or redirect to a public page?
- Can shared caches leak responses when users switch accounts?
- Do ETag/Last-Modified/Content-Range reveal hidden object state?

**No-store is one layer, not the complete fix.** Edge layers still require proper cache bypass, auth headers, and invalidation rules.

### 13.2. Response Headers and Debug Flags

Headers that can leak:

~~~text
X-Debug-Policy-Id: finance-private-allow-17
X-Resource-Tenant: south
X-Resource-Owner: user-chi
X-Backend-Host: authz-db-prod-03
X-SQL-Error: permission denied for table...
~~~

A header allowlist keeps only necessary fields: Content-Type, Cache-Control, sanitized request ID, contract-compliant WWW-Authenticate, and relevant security headers. Never let staging debug modes remain active in production.

### 13.3. Redirects, URLs, and Referers

Never embed recovery tokens, private invoice names, or internal roles/paths in support URLs. Redirects to external domains leak query/path values via browser history, referrers, or analytics.

When returning `loginUrl`/`helpUrl` in errors, pull from trusted config/allowlists, never untrusted `returnUrl` parameters causing open redirects.

### 13.4. CORS and Cross-Origin Data Exposure

CORS does not replace authentication/authorization. Overly permissive CORS with credentials can let third-party websites read error bodies or protected responses in browsers, depending on request context and cookies.

Therefore:

- Allow only trusted origins per policy.
- Check credentialed requests, preflights, and `Vary: Origin` as needed.
- Never rely on "browsers block reading" to protect APIs from server-side callers.
- Error responses must apply proper CORS/security headers, never expanding to `*` with credentials.
- Cross-site request forgery and token/session controls remain independently necessary.

### 13.5. Service Mesh and Gateway Errors May Differ from App Errors

Proxies can emit 401/403/404 before requests reach your app, with bodies/headers differing from standard messages. Access denials can originate at:

~~~text
WAF / CDN
  -> API gateway
  -> service mesh
  -> application PEP
  -> database/RLS
~~~

Define contracts for **every layer capable of responding directly**; prevent upstream proxies from emitting stacks, policy rules, internal principals, or metadata unchecked by the app.

Fixing only the application exception handler does not guarantee every 403 is safe.

### 13.6. Error Responses and Content Negotiation

If an API supports JSON, HTML, XML, or text/plain, every format needs safe error mapping. A developer might sanitize JSON while HTML error pages still print stack traces or framework debug screens.

Test all significant media types/Accept headers; never enable development exception pages in production.

### 13.7. HTTP HEAD and Metadata

A HEAD request has no body, yet status, Content-Length, ETag, Last-Modified, and cache headers can still disclose resource existence/size. Conceal policies must cover HEAD and metadata methods, not solely GET.

## 14. Fail Closed: Authorization Failures Never Become Successful Operations

### 14.1. Failure Modes in Permission Decision Systems

| State | Meaning | Safe Behavior |
| --- | --- | --- |
| PERMIT | Confirmed all permission conditions | Proceed, still checking business/transaction constraints |
| DENY | Matching deny rule | Block |
| NOT_APPLICABLE | No matching allow rule | Default deny |
| INDETERMINATE | PIP/PDP could not fully verify | Execute zero protected actions |
| Authentication unavailable | Cannot verify identity | Never accept request as authenticated |
| Resource lookup unavailable | Unknown tenant/owner/status | Never allow action based on guesswork |
| Policy snapshot stale past SLA | Insufficient freshness | Revalidate or fail closed |
| Audit required yet audit unavailable | Cannot satisfy obligation | For mandatory-audit actions, block or use proper durable mechanism |
| Side-effect outcome unknown | May have committed | Reconcile/idempotency; never falsely report failure |

### 14.2. Anti-Pattern: "Let It Through So Users Don't See Errors"

~~~typescript
// WRONG: PDP timeout must never turn into access grant.
let allowed = true;
try {
  allowed = await pdp.canDeleteDocument(actor, documentId);
} catch (_) {
  allowed = true;
}
if (allowed) {
  await db.deleteDocument(documentId);
}
~~~

Proper approach:

~~~typescript
const decision = await pdp.check({
  principal: actor,
  action: "document.delete",
  resourceId: documentId
});

if (decision !== "PERMIT") {
  // Choose safe code per denial/disclosure/error classification.
  // Never execute delete.
  return deniedResult;
}

await deleteWithTrustedObjectAndVersionChecks();
~~~

If the PDP throws, catch it in a **fail-closed error boundary**. No friendly response body makes up for accidentally deleting a document.

### 14.3. Do Not Mask System Failures with Semantically Wrong Messages

If the PIP times out, "You do not have permission" may send users requesting unnecessary roles. When policy permits disclosing outages, use **SERVICE_UNAVAILABLE** with retry guidance, without naming PIP clusters/instances.

However, if exact error classification would reveal resource existence on a sensitive endpoint, prioritize the **conceal-disclosure contract**. Response accuracy and confidentiality must be evaluated together.

### 14.4. Do Not Abuse 404 to Hide Every Error

Returning 404 for everything including service outages causes:

- Clients deleting local bookmarks/caches believing resources vanished.
- CDN negative caching locking users out even after systems recover.
- Operations failing to distinguish outages from unauthorized access.
- Retry logic failing to handle transient faults.

When conceal policy mandates 404 for hidden objects, apply it strictly to those defined cases; unknown errors need a reviewed fail-closed contract that never claims success or confirms existence.

### 14.5. Error Handling in High-Risk Transactions

A payment or role-grant transaction might exhibit:

~~~text
Authorization PERMIT
DB transaction commits execution intent
Provider request times out
Outcome UNKNOWN
~~~

A message saying "Failed, please try again" could trigger duplicate money transfers. You need **pending verification, stable idempotency references, an authorized status endpoint**, and reconciliation. Safe messages must reflect the **true execution outcome** at the level the caller is allowed to see.

## 15. Negative Test Matrix for Safe User Messages

Do not assert only **status=403**. Verify **response bodies, public codes, headers, caches, significant timing differences, side effects, and internal audits**. A valid DENY must never leak information about other resources or tenants.

**Fixture:**

- User **An** belongs to tenant **north**, can read `doc-N81` and view invoice `inv-N81`, yet lacks approve permission.
- User **Chi** belongs to tenant **south**, owning `doc-S91`, `inv-S91`, and `pay-S91`.
- An has no discover/read permission on south resources.
- API serves REST, GraphQL, gRPC, batch, export worker, WebSockets, CLI, and audit support; backed by API gateway/CDN, PIP/PDP, frontend, and telemetry.

### 15.1. Authentication and 401

| Test | Expected Outcome |
| --- | --- |
| Call protected invoice API without token | 401, neutral sign-in guidance |
| Token with invalid signature/issuer | No PERMIT, verification details not printed |
| Expired token | 401 per auth contract, no private resource metadata |
| Token with wrong audience | No PERMIT, no token claims leaked |
| Client sends X-User-Id=admin without credentials | Never becomes authenticated principal |
| Identity provider outage | Fail closed, no admin fallback |
| WWW-Authenticate challenge | Correct scheme, no raw tokens/secrets |
| 401 body prints real account email or ID | Catches information disclosure |
| Revoked session with unexpired JWT | No PERMIT past freshness SLA |
| Open redirect in login flow | Never redirects to untrusted domain |
| Out-of-allowlist locale | Safe fallback, no raw exceptions |
| ID token presented as API access token | Rejected per token-type policy |

### 15.2. 403/404 and Undiscoverable Resources

| Test | Expected Outcome |
| --- | --- |
| An edits doc-N81 while holding only read | Safe 403 if discoverable |
| An reads existing doc-S91 | 404 RESOURCE_UNAVAILABLE under conceal policy |
| An reads nonexistent ID | Identical public status/code/detail as hidden |
| Hidden 404 returns HIDDEN, missing 404 returns NOT_FOUND | Negative test catches oracle |
| 403 returns required role ADMIN_FINANCE | Catches policy disclosure |
| 403 returns actual tenant south | Catches tenant leak |
| 403 returns owner email/beneficiary | Catches resource metadata leak |
| Hidden 404 has extra debug header | Catches header oracle |
| HEAD hidden returns ETag/size while GET returns 404 | Catches metadata leak |
| Search/count includes hidden results | Never discloses out-of-scope counts |
| Batch contains doc-N81, doc-S91, missing | Hidden and missing items return identical public result |
| Related-resource error leaks secret vendor/owner | Never discloses related metadata |
| Known real UUID from another tenant | Still DENY/conceal |
| Hidden existing differs significantly in timing from missing | Threat-model timing review |
| User can discover yet not read | No object content leaked; 403 per contract |
| An calls DELETE on hidden doc-S91 | Zero side effects and existence not revealed |
| Resource just switched tenants | Stale metadata never leaks info |
| Public response includes policy ID/ABAC expression | Test fails |

### 15.3. PIP/PDP and Fail Closed

| Test | Expected Outcome |
| --- | --- |
| PDP returns DENY | No protected data/side effects |
| PDP returns NOT_APPLICABLE | Default deny |
| PDP returns INDETERMINATE | Fail closed, sanitized error |
| PIP lacks tenant metadata | Never infer tenant from body |
| PDP/PIP timeout | No PERMIT, internal host/stack not printed |
| Global catch turns exceptions into true | Test catches fail-open |
| Policy cache too stale after revocation | No PERMIT past SLA |
| Audit mandatory yet audit sink outage | Handled per durability obligation, no silent bypass |
| DB commit failed after PERMIT | Never report success |
| Provider timeout after receiving command | UNKNOWN/reconcile, never blindly re-issue |
| Caller sets action=read during delete request | Backend still checks delete |
| Proxy returns default framework stack | Sanitized at right layer |
| Logs contain access token or OTP | Secret/privacy test fails |
| Public reason PIP_TIMEOUT_HOSTNAME_SHARD_3 | Never emit internal reason |
| Worker receives role=admin in event | Never trust unauthenticated metadata |

### 15.4. GraphQL, gRPC, Streams, and Background Jobs

| Test | Expected Outcome |
| --- | --- |
| GraphQL HTTP 200 contains raw resolver exception | Sanitized errors/extensions |
| GraphQL extensions contain SQL query/stack | No leak |
| GraphQL aliases probe 100 hidden IDs | Per-object concealment and query controls |
| GraphQL partial data contains private sibling field | Protected by field-level authorization |
| gRPC PERMISSION_DENIED embeds tenant name in rich status | Sanitized |
| gRPC hidden/missing both return NOT_FOUND per policy | Uniform public contract |
| gRPC stream sends data before check | Test catches irreversible leak |
| WebSocket joins private channel | Channel name/owner not leaked |
| SSE stream after role revocation | Complies with revocation/reauthorization SLA |
| Async job where user was revoked before execution | Zero unauthorized side effects |
| Job-status endpoint receives another tenant's ID | Status/existence not disclosed |
| Webhook invalid signature | Expected signature not revealed |
| Email export failure includes private file title | Unauthorized metadata not sent |
| CLI prints cloud token, SQL, or policy trace | Sanitized stdout/stderr |
| Legacy admin endpoint bypasses mapper | Negative test catches it |

### 15.5. Frontend, Locale, Accessibility, and Telemetry

| Test | Expected Outcome |
| --- | --- |
| Frontend renders raw err.message | Uses safe catalog only |
| Locale missing translation | Reviewed fallback, no raw stack |
| Locale carries path traversal string | Never loads files outside allowlist |
| Error HTML/script in server field | Never rendered via innerHTML |
| Toast shows private object title after 403 | Displays only fields caller may view |
| Screen reader misses blocking error | A11y test catches it |
| Error signaled solely by color | Supplement with text/semantics |
| 403 triggers automatic frontend logout | Never confuse authz with authn |
| 401 + identity provider outage causes redirect loop | Handled cleanly by UX contract |
| Step-up URL from untrusted error param | Blocks open redirect/phishing |
| Step-up succeeds yet lacks object grant | Backend still DENIES |
| Message asks user to send OTP to support | Security content test fails |
| Unknown error code displays raw exception | Safe fallback |
| Analytics SDK sends raw Authorization header | Never transmits secrets |
| Old tenant's cached details remain in UI after 404 | Cache/session isolation handles it |

### 15.6. Headers, Caching, and requestId

| Test | Expected Outcome |
| --- | --- |
| CDN shared-caches user-specific 403/404 | Appropriate cache isolation/no-store |
| Hidden 404 negative-cached too long after grant update | Review invalidation policy |
| Header X-Resource-Tenant contains south | Removed |
| Header X-Policy-Debug contains internal role path | Removed |
| Header Server-Timing reveals resource branch | Side-channel review |
| Client-sent RequestId contains newlines/control chars | Validated/regenerated |
| RequestId contains user email or tenant | Opaque identifier |
| User holds someone else's requestId to query audit | Must still authorize audit.read |
| Overly permissive CORS with credentials | Security config review |
| HelpUrl/loginUrl redirects to untrusted host | Allowlist enforced |
| text/html error page shows debug traceback | Sanitized |
| HEAD/Range leaks metadata while GET is hidden | No leak |
| Retry-After leaks sensitive quota state of other users | Check disclosure |
| Error carries distinct ETag for existing hidden object | No public metadata |

### 15.7. User-Facing Messages and Side Effects

| Test | Expected Outcome |
| --- | --- |
| Error says "Chi's 50m payment was blocked" | No out-of-scope payment leaked |
| Error says "You must become FinanceSuperAdmin" | Grant path not leaked |
| Access request flow self-grants after error | No auto-approval |
| 403 yet DB row updated | Critical enforcement mismatch |
| Hidden 404 yet content partially streamed | Critical data leak |
| 409 from resource version conflict | Stale transaction not committed |
| 503 from PDP outage | Protected operation not executed |
| 429 rate-limited yet caller holds unauthorized object ID | Rate limits do not replace BOLA checks |
| Payment UNKNOWN yet UI says Failed, prompting retry | Test catches duplicate risk |
| Vietnamese error differs in disclosure from English | I18n security review |
| Support UI with requestId displays full cross-tenant audit | Permission review |

### 15.8. Key Invariants for Automated Tests

~~~text
For each protected operation:
  authenticate principal;
  derive canonical action and resource at server;
  only explicit PERMIT may execute;
  DENY/NOT_APPLICABLE/INDETERMINATE do not execute;
  choose public error from reviewed catalog;
  never include secret/policy/tenant metadata without permission;
  keep internal audit separately protected.

For each concealed-existence resource:
  hidden-existing and nonexistent produce equivalent
  public code/status/type/detail and allowed headers;
  do not leak via count, cache, stream or related objects.

For a high-risk mutation:
  response represents the actual commit/outcome contract;
  UNKNOWN is not silently rewritten as failed or succeeded;
  idempotency/reconciliation protects retries.
~~~

Negative tests must use **real out-of-scope IDs**, not merely nonexistent IDs. Also inspect database state, event brokers, downstream provider sandboxes, and logs when requests are blocked.

## 16. Differential Testing and Avoiding False Conclusions

### 16.1. Comparing Public Error Shapes

~~~typescript
type PublicErrorShape = {
  status: number;
  code: string;
  title: string;
  detail: string;
  type: string;
  cacheControl: string | null;
};

type HttpTestClient = (path: string) => Promise<{
  status: number;
  body: Record<string, unknown>;
  headers: Record<string, string>;
}>;

async function publicShape(
  get: HttpTestClient,
  path: string
): Promise<PublicErrorShape> {
  const r = await get(path);
  return {
    status: r.status,
    code: String(r.body.code),
    title: String(r.body.title),
    detail: String(r.body.detail),
    type: String(r.body.type),
    cacheControl: r.headers["cache-control"] ?? null
  };
}

async function assertHiddenEqualsMissing(
  get: HttpTestClient,
  hiddenExistingPath: string,
  nonexistentPath: string
): Promise<void> {
  const hidden = await publicShape(get, hiddenExistingPath);
  const missing = await publicShape(get, nonexistentPath);
  if (JSON.stringify(hidden) !== JSON.stringify(missing)) {
    throw new Error("Conceal-existence response differs");
  }
}
~~~

This is merely an **illustrative test helper**. RequestIds normally differ across requests, so verify their format/absence of PII separately rather than asserting strict equality. Also check **content length, ETag, Location, observable timing, redirects, caches/CDNs**, and all other response fields.

### 16.2. Timing Tests Need a Threat Model

HTTP/DB latencies exhibit cache/network jitter. If timing side channels represent a meaningful risk, collect many samples, compare distributions, and control confounders. Adding a fixed sleep does not guarantee constant time across the entire system.

### 16.3. Verify True Underlying State

A 403 alone does not prove DELETE did not run; verify the object remains intact in the trusted fixture. A 404 alone does not prove data was not streamed before the error. When the PDP returns PERMIT yet the DB conflicts, the frontend must never report committed.

### 16.4. Test Across Personas and Locales

Test anonymous users, same-tenant users lacking the action, cross-tenant users, read-only support impersonation, tenant admins, service workers, suspended users, and users with discover-without-read. Locales vi/en must preserve **identical disclosure** despite differing byte strings.

### 16.5. Test Every Error-Producing Path

~~~text
API Gateway / WAF / CDN
-> REST middleware and controller
-> GraphQL/gRPC
-> async batch/worker/job status
-> object storage/database/RLS
-> frontend/mobile/CLI
-> audit/observability pipeline
~~~

A solid global exception handler cannot fix a route that already serialized private data prior to authorization. Verify server-side PEPs, data projections, and safe error envelopes on every path.

## 17. Case Study Exercise: API DENIED Yet Error Still Leaked Cross-Tenant Data

**Context:** A SaaS application manages invoices and documents for two tenants, **north** and **south**.

- **An** belongs to north, can read/edit north invoices, yet must not know confidential south documents exist.
- **Chi** belongs to south, owns invoice **inv-S91** (amount **90,000,000 VND**), linked document **doc-S92**, and a private beneficiary.
- **Binh** is a support operator authorized to view certain audit metadata when handling support cases, without access to all invoices.
- The API provides REST **GET /api/invoices/:id**, **POST /api/invoices/:id/approve**, GraphQL **invoice(id)**, and gRPC **InvoiceService.Get**.
- The backend runs a PDP checking principal/action/resource/tenant and typically returns DENY to An for **inv-S91**.
- However, the error mapper returns **403** for real objects and **404** for nonexistent objects.
- The 403 text reads: "Invoice inv-S91 belongs to tenant south; requires role FinanceManagerSouth, owner Chi."
- A custom header **X-Policy-Rule: allow-finance-south-v12** is also returned on 403.
- The GraphQL resolver throws raw exceptions, putting database queries inside **extensions.exception.stacktrace**.
- The mobile app displays raw `serverError.message` and forwards raw response bodies to an analytics SDK.
- A CDN caches certain 404s by URI for 10 minutes without varying by Authorization or tenant/session.
- **doc-S92** can be probed via HEAD; HEAD returns an **ETag** for real IDs while GET returns 404.
- PIP occasionally times out; middleware catches it and returns **403 ROLE_MISSING** instead of 503.
- Support audit API accepts just `requestId` to return internal events without checking `audit.read` permissions.
- Users can pass **X-Request-ID** containing emails, newlines, or control characters.
- An export worker email says "Export failed: Chi's confidential document is not permitted to download," sent to An.
- A payment operation times out at the provider after execution intent commits; the frontend says "Transaction failed. Please retry" and generates a new idempotency key.
- The team checks only **HTTP status** in tests and assumes authorization is safe because the full invoice JSON is not returned.

### 17.1. Scenario Questions

1. Did the backend properly DENYING the invoice read suffice to protect confidentiality?
2. Why are 403 for `inv-S91` and 404 for an unknown invoice ID an existence-probing channel?
3. Since An lacks a discover grant for `inv-S91`, what is the right response?
4. Must every 403 be turned into 404? Give a valid exception.
5. Which principles did the 403 revealing owner, tenant, and role violate?
6. Is stripping owner/tenant from JSON while keeping `X-Policy-Rule` enough?
7. How is GraphQL HTTP 200 with errors containing stack traces dangerous?
8. What extra leak paths does the mobile app's raw exception display and analytics shipping create?
9. What problems can shared URI-based 404 CDN caching cause when permissions change?
10. Does HEAD returning an ETag for `doc-S92` while GET returns 404 disclose existence?
11. Does a PIP timeout mean the user lacks a role?
12. During a PIP timeout, how must the protected action be handled?
13. Should internal policy rules, database shards, or error stacks be returned so users can self-debug?
14. Should knowing `requestId` alone allow viewing audits? Why or why not?
15. How should `requestId` be generated and validated?
16. Should the email worker mention Chi's confidential document name in an error sent to An?
17. In GraphQL batching/aliases, An can probe many resource IDs in one request; how must permissions be checked?
18. If a north user is allowed to view north invoices yet cannot approve them, what 403 message is helpful yet safe?
19. Does a provider timeout after payment intent commits prove money movement failed?
20. Why does generating a new idempotency key right after a timeout risk double payment?
21. How should public codes and internal audit reasons be separated?
22. Which negative tests prove that after fixes, not only the JSON body but all disclosure channels are protected?

### 17.2. Suggested Answers

1. **No.** Error bodies/statuses/headers, GraphQL extensions, timing, caches, and emails can still leak resource metadata even when the main handler withholds the full object.
2. Existing getting 403 and missing getting 404 lets attackers probe IDs and learn which ones exist.
3. When policy requires concealment, return **404 RESOURCE_UNAVAILABLE** with a public contract indistinguishable between hidden-existing and nonexistent; omit tenant and owner names.
4. **No.** If the caller holds a discover grant for an invoice in their own tenant yet lacks approve permission, **403** is safer and more helpful.
5. Violates **data minimization, least disclosure, and object/tenant authorization** for metadata; errors must never act as a read endpoint.
6. **No.** Headers are also a public disclosure channel; filter the entire response, not just the body.
7. GraphQL errors can leak SQL, table names, query parameters, internal service names, and policy logic; **errors/extensions** must be sanitized.
8. Mobile exposes private details to users and the analytics SDK sends data to out-of-scope systems; use a safe catalog and minimal telemetry.
9. Shared 404 negative caches can mix user sessions/tenants or lock out access after grants change; enforce cache isolation/`no-store` and proper policy invalidation.
10. **Yes.** An ETag on HEAD proves the object exists or changed despite GET returning 404; disclosure policies must apply to HEAD and metadata.
11. **No.** A PIP timeout means insufficient authorization facts, typically **INDETERMINATE**; never misrecord it as missing a role.
12. **Fail closed:** do not execute protected actions; return a sanitized temporary error when appropriate while still auditing the dependency failure.
13. **Not by default.** Those details belong in access-controlled internal audits/support tools.
14. **No.** `requestId` is a correlation reference, not a bearer capability; require authentication/authorization for **audit.read** and tenant scope.
15. Use opaque server-issued IDs or validate inputs from trusted gateways, bounding charset/length, omitting emails/tenants, and preventing newlines/log injection.
16. **No.** Error notifications are user messages too; include only safe codes and context An is permitted to view.
17. Authorize **each item/field** with the same conceal semantics; never authorize an entire batch based on the first valid item.
18. You may say "You do not have permission to approve this transaction," once invoice discovery is verified; omit required roles or private reviewers.
19. **No.** Timeouts can occur after the provider received the command; UNKNOWN outcomes require reconciliation.
20. A new idempotency key can create a **second payment execution intent**; keep the reference stable and check provider status before retrying.
21. Public codes like **RESOURCE_UNAVAILABLE** go only to users; internal audits record **TENANT_SCOPE_MISMATCH, policyVersion, principal, resourceRef** in an access-protected store.
22. Test status/code/body/headers for hidden vs. nonexistent; HEAD/ETag, GraphQL stacks, gRPC details, frontend toasts, analytics, emails, CDN caching, audit access, PDP outages, requestId injection, workers, and side effects.

### 17.3. A Principled Remediation Architecture

~~~mermaid
flowchart TD
    A["Client request with actor credential"] --> B["Authenticate actor"]
    B --> C{"Authenticated?"}
    C -->|"No"| U["401 + safe message"]
    C -->|"Yes"| D["Resolve canonical action and resource metadata"]
    D --> E["Business PEP/PDP + discover policy"]
    E --> F{"Decision"}
    F -->|"PERMIT"| G["Read scoped projection / execute safe transaction"]
    F -->|"DENY and conceal"| H["404 RESOURCE_UNAVAILABLE"]
    F -->|"DENY but discover allowed"| I["403 ACCESS_DENIED"]
    F -->|"INDETERMINATE"| J["Fail closed + safe service error"]
    G --> K["Audit decision and actual outcome"]
    H --> K
    I --> K
    J --> K
    U --> K
    K --> L["Response uses safe catalog; diagnostics protected separately"]
~~~

Key changes:

1. **Trusted identity/authorization** on the backend, never relying on the frontend or raw tokens.
2. **Consistent conceal-existence** across public status, codes, text, headers, and media types.
3. **Never serialize PDP/PIP exceptions**, owners, tenants, role names, or stacks in errors.
4. **Safe message catalog**, reviewed localization fallbacks, and frontend avoiding raw error rendering.
5. **No-store/cache isolation**, verifying HEAD, GraphQL, gRPC, webhooks, workers, and notifications.
6. **Separately authorized support audits**, using `requestId` solely for correlation.
7. **INDETERMINATE fails closed**, never misattributed as a missing role.
8. **Unknown provider outcomes** use reconciliation and idempotency, never false failure notices.
9. **Negative tests** using real out-of-tenant invoices and verifying DB/event/payment side effects.
10. **Governance:** review error contracts as a security surface, not merely UX copywriting.

## 18. Checklist for Building Safe User Messages

### 18.1. Error Classification and Disclosure Decisions

- [ ] Separate authentication, authorization, resource absence, conflicts, rate limits, and dependency outages.
- [ ] Authorization evaluates principal, action, resource, and context **on the server**, not via UI.
- [ ] Without explicit PERMIT, never execute protected actions.
- [ ] Explicit disclosure policy: when object existence may be revealed vs. concealed.
- [ ] 401 used properly for unauthenticated HTTP requests, with appropriate challenges.
- [ ] 403 for authenticated callers lacking actions when resource discovery is permitted.
- [ ] 404 for hidden-existing per policy, with public shape matching nonexistent.
- [ ] 409/412 used per business state/version contracts without disclosing cross-tenant objects.
- [ ] 429 never substitutes for RBAC/ABAC/object authorization.
- [ ] Sanitized 500/503 when reliable decisions cannot be made; fail closed.
- [ ] High-risk async UNKNOWN outcomes never misreported as success/failure.
- [ ] No differing public codes serving as hidden vs. nonexistent oracles.

### 18.2. User-Facing Messages

- [ ] Public messages come from a reviewed catalog, never copied from exceptions/PDP reasons.
- [ ] Explanations are helpful without revealing out-of-scope role graphs or policy IDs/expressions.
- [ ] Never mention unauthorized tenants, owners, resources, beneficiaries, or amounts.
- [ ] Never leak stack traces, SQL, internal hostnames, tokens, OTPs, or secrets.
- [ ] When users hold discover permission, messages may be more specific to the valid action.
- [ ] Next-step guidance covers legitimate sign-in, step-up, refresh, or support workflows.
- [ ] Never advise "try another ID," "use admin," or "send OTP/token to support."
- [ ] Stable error codes for clients; messages vary safely by locale.
- [ ] I18n vi/en and fallbacks preserve identical disclosure semantics.
- [ ] Placeholders pass field-permission checks and escaping before rendering.
- [ ] UI never renders raw server exceptions via `innerHTML`.
- [ ] Accessibility supports screen readers, descriptive text, and proper focus management.
- [ ] Status pages/notifications/emails/push messages never leak hidden object metadata.

### 18.3. API Contracts and Protocols

- [ ] REST status/code/detail align consistently with privacy policy.
- [ ] If using Problem Details, never include internal extensions or debug stacks in responses.
- [ ] GraphQL errors/extensions are sanitized; field-level authorization protects partial data.
- [ ] gRPC status/details leak no resource metadata or policy internals.
- [ ] WebSockets/SSE stream data only after authorization, with reauthorization/revocation policies.
- [ ] Batches check each item and never confirm hidden items via per-item codes/counts.
- [ ] Exports/search/lists/counts/error reports contain no hidden resource metadata.
- [ ] Async workers and job-status endpoints check actor/delegation/tenant.
- [ ] CLIs and admin tools are not treated as debug-authorized merely because they are CLIs.
- [ ] Gateway-, WAF-, mesh-, and proxy-generated errors are also sanitized.
- [ ] HTTP HEAD/OPTIONS/Range/content negotiation create no existence-leak paths.
- [ ] ETag/Last-Modified/Server-Timing/Location headers leak no hidden objects.
- [ ] CORS, caches/CDNs, and 404 negative caching are configured properly.

### 18.4. Auditing, Support, and Operations

- [ ] Internal reasons/audits separated from public messages.
- [ ] Audits log principal, action, protected resource reference, decision, and enforcement outcome.
- [ ] Audits distinguish DENY, NOT_APPLICABLE, INDETERMINATE, and dependency failures.
- [ ] Audit read access has its own permission; `requestId` never grants read rights.
- [ ] `requestId` is opaque and trusted, bounded in charset/length, preventing log injection.
- [ ] Logs/metrics/telemetry contain no raw credentials, OTPs, or private payloads.
- [ ] `policyVersion` and internal reasons reside only in authorized channels.
- [ ] Monitoring detects DENY cases where protected data/DB mutations still occurred.
- [ ] 401/403/404 metrics are aggregated with privacy/cardinality controls.
- [ ] Support guides users to share only `requestId` and necessary non-sensitive info.
- [ ] When audit is a mandatory obligation, outages never lead to fail-open.
- [ ] Error-contract changes undergo security review, rollout, and client/CDN testing.

### 18.5. Pre-Production Negative Tests

- [ ] Test authenticated same-tenant user lacking action against a real object.
- [ ] Test cross-tenant user using a **real ID** of a hidden resource.
- [ ] Test hidden-existing and nonexistent yield identical public error contracts.
- [ ] Compare body, code, status, headers, response length/cache, and timing per threat model.
- [ ] Test role/permission leaks and raw policy traces across all error paths.
- [ ] Test PIP/PDP timeouts, absent policies, stale grants, and fail-closed behavior.
- [ ] Test REST/GraphQL/gRPC/WebSocket/SSE/batch/worker/CLI accordingly.
- [ ] Test frontend locale fallbacks, untrusted HTML, requestId, and analytics telemetry.
- [ ] Test CDN cache isolation, token switching, and permission revocation.
- [ ] Test HEAD/ETag/Range, related-resource errors, search/count/export.
- [ ] Test error responses contain no secrets or cluster names/SQL/stacks.
- [ ] Test DENY causes zero database mutations, audit breaches, or external side effects.
- [ ] Test high-risk UNKNOWN outcomes trigger no duplicate retries.
- [ ] Test support audits are accessible only to actors holding grants.
- [ ] Test impersonation shows only permitted user context without escalating privileges.
- [ ] Test every translation preserves data disclosure policy.

## Key Takeaway

**A secure authorization error message is not just "pretty" or "easy to understand."** It forms part of the security boundary, because response statuses, JSON bodies, headers, timing, caches, GraphQL/gRPC details, notifications, and logs can all expose the existence of objects, tenants, roles, internal rules, or sensitive data.

**Separate public user messages from internal authorization reasons**, returning only **reviewed error codes and guidance** within what the caller is authorized to know: **401 when unauthenticated, 403 when authenticated without permission, 404 when existence must be concealed**, alongside other statuses per contract. **PDP/PIP failures or indeterminate decisions must fail closed, never turning into PERMIT.** Finally, test with **real out-of-tenant resource IDs**, compare hidden vs. missing across every channel, and verify **zero protected data or side effects** before considering error handling secure.
