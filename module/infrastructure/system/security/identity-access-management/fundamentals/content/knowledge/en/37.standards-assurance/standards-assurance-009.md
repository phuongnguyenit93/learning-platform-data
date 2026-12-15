# ASVS Access Control: Turning Authorization Requirements into Verifiable Controls

An API can validate a token properly, identify the right user, and still return someone else's data. A screen can hide an admin button while the corresponding endpoint still accepts direct requests. These scenarios show that successful login does not answer what a subject is permitted to do on which resource.

The OWASP Application Security Verification Standard (ASVS) helps turn that question into requirements traceable to design, source code, and test results. In IAM, access control bridges verified identity, granted permissions, and actual enforcement inside the application.

## 1. Lock the Version Before Using Requirement IDs

This lesson uses **ASVS 5.0.0**, the stable edition published by OWASP in May 2025. In this edition, the authorization section is **V8 Authorization**. ASVS 4.0.3 used **V4 Access Control**; do not keep old chapter numbers or requirement IDs when switching versions. [ASVS Overview and Versions](https://github.com/OWASP/ASVS), [V4 of ASVS 4.0.3](https://raw.githubusercontent.com/OWASP/ASVS/v4.0.3/4.0/en/0x12-V4-Access-Control.md).

When logging findings or defining acceptance criteria, use versioned IDs such as `v5.0.0-8.2.2`. This is what OWASP recommends to avoid confusion when content and numbering change. [How to Reference Requirements](https://github.com/OWASP/ASVS#how-to-reference-asvs-requirements).

ASVS has three levels: L1, L2, and L3. Higher levels include lower-level requirements plus applicable additional requirements. L1 does not mean black-box testing alone suffices; some requirements still require documentation or internal visibility to verify. [ASVS 5.0.0 Verification Levels and Scope](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x03-What-is-the-ASVS.md).

In this lesson, examples are self-constructed scenarios for learning how to implement controls and gather evidence. Completing these examples does not prove an entire application meets an ASVS level.

## 2. Authentication Supplies the Subject; Authorization Decides the Action

An authorization decision can be expressed as:

~~~text
decision = policy(
    subject,
    action,
    resource,
    trusted_context,
    current_state
)
~~~

Authentication and authorization serve different purposes. OWASP also recommends least privilege, deny by default, and checking permissions on every request. [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Consider the invoice management system at An Binh Company:

- Lan and Minh are both signed in.
- Both can access the view-invoice feature.
- Lan may only view invoices within Lan's scope.
- The accounting team may view additional tenant invoices per granted permissions.
- Identity administration privileges do not automatically include permission to view all financial data.

If an API only checks "logged in" or "has employee role," it has not enforced the rules above.

A permission should express a clear action such as `invoice.read.own`, `invoice.read.tenant`, or `invoice.approve`. Permission names are an application choice; what must be consistent is their meaning and scope, not a fixed naming convention from ASVS.

## 3. Reading Map for V8 Authorization

The table below is a navigation map and does not replace the full text of each requirement:

| ASVS 5.0.0 ID | Focus | Level |
| --- | --- | --- |
| 8.1.1–8.1.4 | Policy documentation | L1/L2/L3 depending on requirement |
| 8.2.1 | Function level | L1 |
| 8.2.2 | Record/resource level | L1 |
| 8.2.3 | Field level | L2 |
| 8.2.4 | Adaptive context | L3 |
| 8.3.1 | Trusted enforcement layer | L1 |
| 8.3.2 | Changes to decision basis | L3 |
| 8.3.3 | Initiating subject permissions | L3 |
| 8.4.1 | Tenant boundaries | L2 |
| 8.4.2 | Protecting administrative interfaces | L3 |

Reference source: [V8 Authorization, ASVS 5.0.0](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x17-V8-Authorization.md).

For example, in An Binh's system, checking only endpoint-access rights is insufficient: a single endpoint can handle multiple invoices, each belonging to a different user or tenant. Documenting these distinctions gives developers and testers a shared criterion.

## 4. Write the Policy Before Choosing Where to Place Checks

An illustrative policy table:

| Subject | Action | Resource | Conditions | Outcome |
| --- | --- | --- | --- | --- |
| Employee | Read invoice | Own invoice | Same tenant, holds read-own permission | Allow |
| Employee | Read invoice | Someone else's invoice | No additional permission | Deny |
| Accountant | Read invoice | Invoices in tenant | Holds tenant-read permission | Allow |
| Approver | Approve invoice | Pending invoice | Holds approve permission, not self-approval | Allow |
| Tenant A Admin | Modify membership | User in Tenant B | No matching scope | Deny |

These rules are business assumptions for the example. Another product might allow sharing invoices or administering multiple tenants, yet those allowances must be expressed explicitly.

The policy must also answer:

1. Which stable identifier defines "own"?
2. Where are tenant permissions granted, and when do they expire?
3. Can a locked resource still be modified?
4. Who may change a resource's owner or tenant?
5. How are failures handled when the policy or permission data cannot be retrieved?

Without these answers, developers tend to add varying conditions per endpoint, creating hard-to-spot exceptions.

## 5. Check Functions, Records, and Data Fields

These three layers do not substitute for one another:

| Layer | Example Question |
| --- | --- |
| Function | Is the subject allowed to invoke the approve-invoice operation? |
| Record | Is the subject allowed to approve this specific invoice? |
| Data field | Is the subject allowed to change the amount, recipient, or approval status? |

At the record level, merely knowing an ID is not access permission. IDOR can occur with sequential numbers, UUIDs, or other identifiers; the focus is checking whether the subject may perform the action on the chosen object. [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

Example request from Lan:

~~~http
GET /api/invoices/INV-2048
~~~

If Lan swaps the ID to Minh's invoice and still receives private contents, the flaw is not that the identifier was guessable. Switching to UUIDs reduces enumeration risk but does not supply the missing permission check.

At the field level, permission to read an object does not mean permission to read every attribute; permission to edit does not mean permission to write every attribute. OWASP emphasizes explicitly selecting fields returned and fields allowed for update. [OWASP API3:2023 — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

In the example, Lan may edit the invoice description yet must not be able to set:

~~~json
{
  "description": "Business travel expense",
  "approved": true,
  "ownerId": "another-user",
  "tenantId": "another-tenant"
}
~~~

One way to handle this is having the endpoint accept only a DTO containing editable fields while enforcing business rules before updating. Never rely on the client omitting input fields as protection for sensitive attributes.

For returned data, the API can use separate DTOs for employees and accountants. Never serialize the entire entity and hope the UI hides restricted fields.

## 6. Enforce at Trusted Execution Paths

At An Binh, hiding the "Approve" button improves UX, yet final decisions must still be enforced server-side. APIs can also be called from other clients or integration paths.

Diagram illustrating responsibilities:

~~~mermaid
flowchart LR
    C[Client] --> E[Entry point: authenticate and preliminary checks]
    E --> S[Service: verify action and resource]
    S --> D[Query and update within scope]
    S --> O[Select response data fields]
    O --> C
    S --> A[Record appropriate decision evidence]
~~~

Each layer must have clear responsibilities. For instance, gateway checks can reject unauthenticated requests, while the service still knows who owns an invoice and its current state.

The pseudocode below illustrates a read path, not a complete authorization framework or library:

~~~text
readInvoice(trustedIdentity, selectedTenantId, invoiceId):
    membership = loadCurrentMembership(
        trustedIdentity.subjectId,
        selectedTenantId
    )

    if membership is inactive:
        deny

    invoice = loadInvoiceWithinTenant(selectedTenantId, invoiceId)

    if invoice does not exist within scope:
        terminate per defined response policy

    canReadOwn =
        membership has invoice.read.own
        and invoice.ownerId == trustedIdentity.subjectId

    canReadTenant =
        membership has invoice.read.tenant

    if not canReadOwn and not canReadTenant:
        deny

    return employeeInvoiceProjection(invoice)
~~~

Key facts in the example:

- `trustedIdentity` comes from a verified authentication path, not a self-asserted `userId` field in the request body.
- The selected tenant must be verified against current membership.
- The resource is retrieved within tenant scope.
- The result contains only fields from the permitted projection.

If there is a feature to download invoice PDFs, that path must be analyzed separately. Correct checks in the JSON API do not prove object storage or download endpoints enforce equivalent controls.

## 7. Tenant Boundaries and Commonly Missed Places

Tenant context may appear in hostnames, URLs, or headers, yet client-supplied values must be verified before serving as a trusted scope. Tenant boundaries also extend to caches, storage, and background jobs. [Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

For example, a Tenant A admin sends:

~~~http
GET /api/tenants/B/invoices/INV-9001
X-Tenant-Id: A
~~~

The application must have consistent handling rules when path, header, and resource do not share the same scope. Never pick whichever value happens to make a query find a record.

An Binh's test set additionally covers:

| Access Path | Flaw to Look For |
| --- | --- |
| Search | Results or total counts include other tenants' data |
| File download | URLs generated for out-of-scope files |
| Cache | Cache keys contain only resource ID without required scope |
| Bulk update | Part of the list belongs to another tenant |
| Export | Job pulls data not belonging to the requester |
| WebSocket | Subscriptions continue pushing out-of-scope events |

Database constraints can provide an extra layer of defense, yet the team must still demonstrate that application paths use them properly. Do not assume simply adding a `tenant_id` column establishes tenant isolation.

## 8. Permission Changes Must Affect Ongoing Decisions

Requirement `v5.0.0-8.3.2` at L3 addresses immediate enforcement of changes to values used in authorization decisions. When immediate enforcement is infeasible, the standard requires compensating controls to detect unauthorized actions and roll them back; that approach cannot undo already-disclosed information. [Requirement 8.3.2 in V8](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x17-V8-Authorization.md).

For instance, Minh's invoice-read permission is revoked at 10:00 while his old token has one hour remaining. The team cannot merely say "the JWT signature is valid" and ignore changed permissions.

Design options in the example can include checking current permission state, permission versioning, cache invalidation, or revocation mechanisms suited to the architecture. Test real-world characteristics including propagation lag and disconnect scenarios; do not treat any single mechanism as automatic ASVS proof.

Illustrative test case:

~~~text
T0: Minh reads an invoice within granted scope.
T1: Admin revokes the active permission.
T2: Minh reuses the old session and token to read that invoice.
T3: Test across another instance, another cache, and the export path.
~~~

The report records outcomes on every path. If the old token can still read data after the change contrary to policy, logging and alerting cannot un-send the returned data.

Conversely, tests must ensure Minh does not retain another valid grant path. Removing a membership while leaving a direct permission grant intact may keep access alive by design.

## 9. Intermediary Services Must Not Elevate Caller Privileges

Consider application A calling invoice service B to fetch data for Lan. A's technical credentials may carry broad scopes to serve many users. That does not mean every request passing through A may exercise that full scope.

In the illustrative design, the team documents two pieces of information:

- Which service established the technical connection?
- Which business subject initiated the action, and what is their scope?

Do not pass an arbitrary `X-User-Id` header and let B trust it blindly. A protected context-propagation mechanism is needed that verifies origin and binds request scope.

One pattern uses downstream-scoped tokens or an engineered delegation mechanism; exact choices depend on architecture. Never forward raw tokens to a service outside their audience just to "keep user context." Token validation and access decisions must still occur at the receiving service. [REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).

System-initiated jobs differ from actions taken on behalf of a user. Documentation must distinguish them so test suites do not mistake workload privileges for evidence of Lan's permissions.

## 10. Fail Closed, TOCTOU, and Bulk Operations

In the An Binh example, if the service cannot load the policy needed to guard an invoice edit, it must not proceed with writing merely because the permission query timed out. The response may be a service error per API design; what must hold is disallowing actions when basis is missing.

For updates, there is also a gap between check time and write time. Suppose a user is allowed to edit a draft invoice, yet the invoice transitions to locked right after the check step.

A conditional update statement can help detect changes:

~~~sql
UPDATE invoice
SET description = :description,
    version = version + 1
WHERE id = :invoiceId
  AND tenant_id = :tenantId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

This is only one part of the example. The SQL query does not verify all caller permissions on its own; the service must still verify appropriate permissions and handle cases where the updated row count mismatches expectations.

For bulk updates, the team must choose one business contract upfront:

1. Reject the entire batch if any element is unauthorized.
2. Allow partial processing and report per-item results without leaking out-of-scope info.

Never check only the first ID and apply that result to the whole list. During testing, mix Lan's invoice with another invoice in the same request to verify the chosen contract.

## 11. Test Matrices Must Cover Both Allowed and Denied Cases

OWASP WSTG distinguishes horizontal access from vertical privilege escalation; testing must cover different subjects and resources rather than just one admin account. [WSTG — Privilege Escalation](https://wstg.owasp.org/stable/4-Web_Application_Security_Testing/05-Authorization_Testing/03-Testing_for_Privilege_Escalation/).

Matrix for An Binh's synthetic data:

| Subject / Condition | Operation | Expected Result per Example Policy |
| --- | --- | --- |
| Lan has read-own permission | Read Lan's invoice | Allow, approved fields only |
| Lan | Read Minh's invoice | Deny |
| Tenant A accountant | Read Tenant A invoice | Allow within scope |
| Tenant A accountant | Read Tenant B invoice | Deny |
| Regular employee | Call admin privilege-grant API | Deny |
| Approver | Approve invoice they created | Deny per separation of duties |
| Subject whose permission was just revoked | Retry using old session | Comply with stated revocation requirement |
| Policy service failure | Attempt invoice edit | Make no changes |
| User allowed only to edit description | Also submit `approved` field | Do not modify restricted field |

Each case requires knowing upfront who owns the resource and where permissions come from. If both accounts hold tenant-wide read permission, swapping IDs between them is not a valid negative test.

Checking HTTP responses alone is insufficient. An endpoint might return an error after already writing data or enqueueing a job. Observe side effects and output data as well.

Additionally, positive cases help catch controls that appear "secure" only by blocking all users. The goal is policy accuracy, not maximizing denials.

## 12. Cover Every Execution Path for the Same Business Action

A product may expose the same action across web, mobile, integration APIs, or background tasks. Test suites must verify authorization across all paths that actually exist. WSTG guides testing authorization across functions, resources, and roles. [WSTG — Bypassing Authorization Schema](https://wstg.owasp.org/v4.1/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema/).

For example, a "read own invoices only" policy can fail in multiple ways:

- The single-invoice endpoint checks properly while the search endpoint fails to filter.
- File downloads contain full data even though JSON masked fields.
- A GraphQL resolver returns an unchecked nested relation.
- Bulk endpoints or legacy API versions skip the check.
- An export job uses broad worker permissions instead of the requester's scope.
- Long-lived connections fail to reflect required permission changes.

There is no need to duplicate identical tests at every layer if they add no evidence. Unit tests can cover policy tables; integration tests verify data and services; end-to-end tests verify critical integration paths.

Mocking a policy to return `ALLOW` only tests post-decision handling under mock assumptions. It does not verify the real policy, attribute sources, or identity propagation.

## 13. Organizing ASVS Assessment Evidence

An example assessment record can use these columns:

| Field | Content to Record |
| --- | --- |
| Requirement | Versioned ID |
| Scope | APIs, functions, resources, and user populations |
| Policy | Business rule establishing expected behavior |
| Enforcement point | Responsible service, query, or component |
| Evidence | Corresponding docs, code snippets, and test results |
| Conclusion | Pass, fail, not tested, or justified N/A |
| Limitations | Uncovered areas and result assumptions |

An example finding could read:

~~~text
Scope: reading invoices via API in the tested build.
Policy: employees with only invoice.read.own cannot read others' invoices.
Observed: Lan used Minh's invoice ID and received its contents.
Evidence: redacted request/response, synthetic test data,
          permissions of both accounts, and before/after test state.
Conclusion: missing record-scope check on the tested path.
~~~

This report is more useful than "ASVS bug found" because developers know the exact action and violated condition.

"Not applicable" must be justified by scope, never used in place of "not done yet" or "unknown." A scanner reporting zero findings also does not verify all business authorization policies.

Do not store access tokens, session secrets, or real customer data in reports just to prove tests ran. Synthetic data and reference IDs usually make results clearer to reproduce.

## 14. Statements That Easily Mislead

| Statement | Follow-Up Check Needed |
| --- | --- |
| "We have SSO, so access control is handled" | How does the app enforce resource permissions? |
| "The JWT is valid, so it is allowed" | Do the token and current state grant permission for this action? |
| "We hid the admin button" | Does the server block direct requests? |
| "We used UUIDs" | Are object permissions checked? |
| "We have role-check annotations" | Do they cover records, fields, and other entry paths? |
| "We passed V8" | What are the exact scope, level, version, and evidence? |
| "We have audit logs, so stale permissions are fine" | Are unauthorized actions blocked, and can leaked data be recalled? |

These questions distinguish implemented features from verified behavior. A system can use a solid authorization library yet still miss a business branch or feed incorrect attributes into its policy.

## 15. Design and Verification Exercise

Build a policy for a multi-tenant customer support portal with three groups: customers, support agents, and tenant admins.

Each ticket has a creator, tenant, status, and internal notes. State clear business assumptions, then complete the following:

1. Specify who may view, edit, close, and export tickets.
2. Distinguish permission to read tickets from permission to read internal notes.
3. Identify trusted sources for tenant and membership.
4. Design test cases for swapping IDs, swapping tenants, and submitting extra update fields.
5. Determine the impact when support permissions are revoked while an export is pending.
6. Map each test group to appropriate ASVS 5.0.0 IDs after reading the verbatim requirements.

A strong solution explicitly states both allowed and denied paths, enforcement points, input facts, and required evidence. It also recognizes boundaries: testing one API does not prove all channels are covered, and testing access control does not replace a full ASVS assessment.

Requirement names and IDs in this lesson are referenced from the OWASP ASVS project, published under [CC BY-SA 4.0](https://github.com/OWASP/ASVS#license). The An Binh scenarios, policies, and illustrative code are pedagogical interpretations, not verbatim translations or OWASP certifications.
