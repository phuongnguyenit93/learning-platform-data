# Approving Security Requirements for New Endpoints

Before a new endpoint is deployed or promoted to production, the development team needs to agree on how that endpoint must protect its data and business flows. This alignment is achieved by defining, reviewing, and approving verifiable *security requirements*.

Security requirement approval is a gate in the API lifecycle. The output of this gate must state whom the endpoint serves, what data it operates on, which abuse scenarios must be prevented, what controls the system must enforce, and what evidence proves those controls work. A generic statement such as "the endpoint is secure" is not sufficient for deployment or acceptance.

## 1. Where Does Security Requirement Approval Sit in the API Lifecycle?

Security requirements should be reviewed while the API is still in the design phase, when changes are still easy and inexpensive. Waiting until code is complete to ask whether an endpoint needs object-level authorization or data limits may force the team to change the API contract, data model, or entire business flow.

```mermaid
flowchart TD
    A[Propose endpoint or API change] --> B[Gather scope and data]
    B --> C[Analyze actors, trust boundaries, and abuse cases]
    C --> D[Write verifiable security requirements]
    D --> E[Review with relevant owners and reviewers]
    E --> F{Decision}
    F -->|Approved| G[Design and implement]
    F -->|Conditional| H[Close conditions or document exception]
    F -->|Rejected| I[Revise design and re-submit for review]
    H --> G
    G --> J[Test and collect evidence]
    J --> K[Release gate]
    K --> L[Monitor and review on changes]
```

Approving requirements means agreeing on what the endpoint must satisfy. It does not yet prove that the implementation satisfies them. After implementation, the team still has to test, review code, and verify configuration before release.

## 2. When Should a Security Requirement Review Be Opened?

Security requirements should be created or updated whenever there is a new endpoint or a change that alters the attack surface or access permissions. Common cases include:

- Adding a new method or operation, such as moving from read-only to update, delete, refund, or data export.
- Adding a new caller type, client, role, scope, service account, or authentication mechanism.
- Changing request/response data, especially when adding personal data, financial information, identifiers, or internal fields.
- Changing how an object's owner, tenant, delegation relationship, or access scope is determined.
- Adding upload/download, import/export, webhook, callback, or functionality where the service calls a user-supplied URL.
- Adding integrations with external services, providers, or storage systems.
- Changing rate limits, payload sizes, batching, pagination, or resource-intensive tasks.
- Exposing an endpoint to the Internet, partners, or new clients; changing gateways, network routes, or trust boundaries.
- Modifying business flows that affect payments, approvals, account status, or administrative privileges.

A change that only fixes typos in descriptions and does not affect the contract, data, permissions, or behavior can be handled through the standard change process. If it is unclear whether a change has security impact, the API owner should document the change scope and ask a security reviewer to classify it, rather than concluding on their own that a review is unnecessary.

## 3. Gathering Input Information Before Writing Requirements

An endpoint cannot be approved based solely on its name and URL. The proposer needs to provide enough context for reviewers to understand the functionality, data, and risks. The minimum input set should include:

| Information group | Details to provide | Example |
|---|---|---|
| API identifier | Service, method, path, version, environment | `POST /api/orders/{orderId}/cancel`, v1 |
| Business purpose | What need the endpoint solves, who initiates it | Customer requests order cancellation before delivery |
| Caller | User, application, partner, or service account | Authenticated mobile app and web app |
| Data objects | Records, tenants, data fields read or written | Order, status, cancellation reason |
| Access scope | Owner, tenant, role, delegation | Order owner or support staff with appropriate permission |
| Processing flow | Steps before and after the endpoint, related states | Check status, record cancellation request, notify payment service |
| Dependencies | Database, message broker, external service, target URL | Order Service, Payment Service |
| Exposure level | Internet, internal network, partner, client types | Public API behind gateway |
| Impact of abuse | Data loss, financial loss, availability, or operational impact | Unauthorized cancellation, improper refund, order probing |

The API contract, such as OpenAPI, should be attached or referenced. The contract needs to show request/response schemas, status codes, authentication mechanisms, limits, and descriptions of security-relevant fields. Unknown information must be recorded as open questions or assumptions to confirm; do not turn assumptions into facts in approval decisions.

## 4. Classifying Data and Determining Impact Level

Before selecting controls, identify what data the endpoint can read, create, update, delete, or forward. You can use the organization's classification scheme; if none exists, agree on a minimal classification, such as:

- **Public:** data permitted to be publicly available.
- **Internal:** internal operational data, not intended for the public.
- **Confidential:** business data or personal data requiring restricted access.
- **Restricted:** authentication secrets, sensitive financial data, or data with severe consequences if exposed or altered.

Label names matter less than determining real-world consequences. For each type of data, examine three aspects:

1. **Confidentiality:** what is the consequence if an unauthorized party reads the data?
2. **Integrity:** what is the consequence if the data is altered or state is transitioned unlawfully?
3. **Availability:** what operations are disrupted if the endpoint is called excessively or dependencies are overloaded?

At the same time, identify requirements for retention, deletion, data masking, storage location, and access rights under applicable policies. If the endpoint returns aggregated data, check whether results could reveal personal data when combined with filters or repeated queries.

Data classification directly affects the required level of authentication, authorization, encryption, logging, testing, and approval. The same set of requirements should not be applied to an endpoint reading a public content list and an endpoint exporting customer profiles or issuing refunds.

## 5. Identifying Actors, Trust Boundaries, and Abuse Scenarios

Make a list of principals that can call the endpoint and components participating in the data flow. For each actor, answer what they need to do, on which objects, and within what scope. Include both legitimate actors and call sources that could be compromised or spoofed.

Draw a simple data flow to identify boundaries between clients, API gateway, services, databases, message brokers, and external systems. Mark data crossing each boundary, the credentials used, and where authorization decisions are enforced. A service located on an internal network still needs to authenticate callers and restrict permissions.

Next, write concrete *abuse cases*. For the order cancellation endpoint, examples include:

- User A changes `orderId` to cancel User B's order.
- A user sends the request directly even though the UI hides the cancel button.
- A user adds `refundAmount` or `status` to the body to decide the amount and status themselves.
- A user sends repeated or concurrent requests to trigger multiple refund requests.
- A compromised service account is used to call the endpoint with broader permissions than needed.
- An attacker probes multiple IDs to discover existing orders or infer customer activity.

There is no need to write a long list of unrelated threats. Prioritize scenarios with a realistic path from input to sensitive data or critical actions, then define controls to prevent or detect those scenarios.

## 6. Turning Risks into Verifiable Security Requirements

A good security requirement describes mandatory behavior, applicable scope, and how to verify it. Avoid vague statements like "must be secure," "must validate thoroughly," or "only authorized people can access." Write so that developers can implement it and testers can create pass/fail tests.

Each requirement should have a stable identifier, such as `SEC-ORD-CAN-01`, along with these fields:

- **Requirement:** what the system must do.
- **Rationale:** the risk or business rule the requirement addresses.
- **Scope:** applicable endpoints, actors, data, and flows.
- **Verification:** test, review, or configuration evidence used to verify compliance.
- **Owner:** the person responsible for implementing and maintaining it.
- **Status:** proposed, approved, implemented, verified, or exception.

Common requirement categories to consider:

| Category | Question to turn into a requirement | Example verification criteria |
|---|---|---|
| Authentication | By what mechanism must callers be authenticated? | Missing, invalid-signature, expired, or wrong-audience tokens are all rejected |
| Function authorization | Who is allowed to invoke this function? | Callers lacking the required scope/authority cannot invoke the cancel operation |
| Object authorization | Which objects can the caller operate on? | Order owner A cannot cancel B's order; check is enforced in the service or query |
| Tenant isolation | How is data scoped by tenant? | Changing tenant ID in the request does not expand access scope |
| Input validation | What are valid fields, types, limits, and states? | Out-of-schema bodies or out-of-range reasons are handled per contract |
| Property authorization | Which fields may the caller modify? | Server-managed `status`, `ownerId`, and `refundAmount` cannot be overwritten via request |
| Data exposure | Which fields are allowed in the response? | Response does not return tokens, payment details, or unnecessary internal fields |
| Abuse/resource control | What are limits and replay protections? | Rate limits, timeouts, and idempotency exist for operations with side effects |
| Outbound calls | Which destinations and permissions may the service use? | Connections go only to approved dependencies; input URLs cannot reach internal networks |
| Logging/monitoring | What must be recorded and alerted on? | Audit events exist for sensitive operations; tokens or sensitive payloads are not logged |
| Error handling | How are errors returned and logged? | Responses do not expose stack traces, SQL, or configuration secrets |

Not every endpoint needs every control at the same level. Reviewers should document which requirements apply, which do not apply, and why. "Not applicable" must be justified by design or data, not simply because the team has not implemented it yet.

## 7. Building an Endpoint Permission Matrix

For endpoints operating on objects, express permissions by actor, action, and object. Below is an initial matrix for `POST /api/orders/{orderId}/cancel`; actual permissions must match the product's business policy:

| Actor | Object | Condition | Decision |
|---|---|---|---|
| Customer | Their own order | Order is in a cancellable state and within the cancellation deadline | Allow |
| Customer | Another person's order | Any state | Deny |
| Support staff | Order within assigned scope | Has support permission and action reason is recorded | Allow per policy |
| Payment service account | Order processed in payment flow | Valid workload identity and granted service permission | Allow only operations defined in the service contract |
| Unauthenticated caller | Any order | No valid principal | Deny |

This matrix helps uncover unspecified cases such as support staff permissions, delegated access, or service-to-service actions. Do not use a generic role like `USER` to replace checking ownership and state for each individual order.

## 8. Example Requirement Set for the Order Cancellation Endpoint

Suppose the product wants to provide:

```http
POST /api/orders/{orderId}/cancel
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7a9d...

{
  "reason": "CUSTOMER_REQUEST"
}
```

The endpoint allows customers to request cancellation of their order while the business state still permits it. The service may emit an event for the Payment Service to process a refund per policy. The body does not allow the client to decide `customerId`, `status`, or `refundAmount`.

A set of requirements can be written as follows:

| ID | Security requirement | Verification evidence |
|---|---|---|
| SEC-ORD-CAN-01 | Request must include a valid access token issued by a trusted issuer, matching audience, and not expired | Tests for missing, invalid-signature, wrong-audience, and expired tokens |
| SEC-ORD-CAN-02 | Caller must have `orders:cancel` authority or equivalent permission defined in policy | Tests for callers lacking authority and valid callers |
| SEC-ORD-CAN-03 | Customers may only cancel orders belonging to their account; ownership check must be enforced server-side | Test User A canceling User B's order and verify no data changes |
| SEC-ORD-CAN-04 | Cancellation is allowed only when order status and current time satisfy business rules | Tests for delivered, already canceled, or past-deadline orders |
| SEC-ORD-CAN-05 | Request accepts only `reason` within the allowed enum; server ignores or rejects server-managed fields like `status`, `customerId`, `refundAmount` per published contract | Test adding extra out-of-schema fields and verify sensitive data does not change |
| SEC-ORD-CAN-06 | Repeated operations with the same idempotency key and payload do not create additional cancellation or refund requests | Tests for retries and concurrent requests |
| SEC-ORD-CAN-07 | Response contains only order ID, appropriate status, and necessary info; does not return payment data or internal fields | Contract tests and response inspection |
| SEC-ORD-CAN-08 | Every successful cancellation or authorization-denied attempt emits an audit event with actor, order reference, timestamp, and correlation ID; no tokens or sensitive payloads logged | Audit event tests and log content inspection |
| SEC-ORD-CAN-09 | Calls to Payment Service use an authenticated service identity and least privilege; clients cannot specify target URLs | Integration tests and outbound configuration checks |
| SEC-ORD-CAN-10 | Endpoint has appropriate rate limits and timeouts; threshold breaches are handled in a controlled manner | Request limit tests and behavior tests when dependencies are slow |

Requirement IDs are kept stable to link with tickets, test cases, pull requests, and test results. If a requirement changes, update its content and decision history instead of reusing the same ID for a different meaning.

## 9. Review and Approval Decision-Making

Participants depend on the endpoint's impact level. A common responsibility model includes:

- **API/product owner:** confirms purpose, actors, business rules, and data scope.
- **Engineering/API owner:** confirms design feasibility, where controls are enforced, and who is responsible for implementation.
- **Security reviewer:** reviews threat model, security requirements, completeness of controls, and verification methods.
- **Data owner or privacy reviewer:** participates when the endpoint handles regulated data or sensitive personal data.
- **Platform/operations owner:** participates when the design depends on gateway, network egress, secrets, logging, rate limits, or operability.

One person may hold multiple roles in small teams, but approval responsibility and risk acceptance authority must be clearly documented. The proposer of a change should not self-approve risk exceptions for that same change if the organization requires an independent authority.

During the review session, check sequentially:

1. Are the endpoint scope, actors, objects, and data flows clear and consistent with the API contract?
2. Have data and consequences of disclosure, tampering, or disruption been classified?
3. Do significant abuse cases have corresponding controls?
4. Are requirements specific enough for developers to implement and testers to verify?
5. Are permissions on objects, tenants, and properties described according to business policy?
6. Have dependencies, service-to-service permissions, outbound connections, and resource limits been reviewed?
7. Are there owners, test plans, logs/metrics, and release conditions for every critical requirement?
8. Are assumptions, unresolved items, and residual risks documented?

Review outcomes should fall into one of the following statuses:

| Status | Meaning | Next step |
|---|---|---|
| Approved | Scope and requirements are clear; residual risk is within policy-acceptable levels | Proceed to design/implementation and keep requirements as acceptance criteria |
| Conditional approval | Part of the work can proceed, but mandatory conditions remain before release | Document conditions, owners, deadlines, and verifiers; do not release until conditions are closed |
| Rejected / Needs redesign | Uncontrolled material risk exists or design lacks sufficient information | Revise design or add information and re-review |
| Exception accepted | An unmeetable requirement is granted a scoped acceptance by an authorized person | Document scope, rationale, compensating controls, expiration date, and remediation plan |

Do not use conditional approval as a way to bypass the release gate. Any condition directly affecting access to sensitive data, financial transactions, or the ability to execute unauthorized actions must be closed before the endpoint is opened to real callers.

## 10. Documenting Exceptions and Residual Risk

It is not always possible to satisfy every requirement immediately. When an exception is needed, the record must clearly specify:

- Which requirement is granted an exception and which endpoints/versions/scopes are affected.
- Business and technical rationale; why the current requirement cannot be met.
- Residual risk scenario and potential consequences.
- Compensating controls in place, such as caller restrictions, network restrictions, enhanced monitoring, or manual handling procedures.
- The authorized person accepting the risk and the person responsible for remediation.
- Expiration date or re-review date, along with criteria to close the exception.

An exception should not be recorded as a vague sentence like "agreed by Security." An exception without an owner or deadline easily becomes permanent. Upon expiration, the exception must be closed, renewed through a new review, or have the related functionality retired as decided by the owner.

## 11. Storing Evidence and Linking Requirements to Implementation

Once approved, each requirement needs to be linked to implementation work and verification methods. An evidence package can include:

- Reviewed API contract and data flow diagram.
- Data classification table, actor/object matrix, and abuse cases.
- Security requirements with IDs, owners, and statuses.
- Pull requests or configuration changes showing where controls are enforced.
- Unit/integration/contract tests for both allowed and denied cases.
- Dependency, secret, gateway configuration, and outbound policy check results where appropriate.
- Audit events, dashboards, or alerts demonstrating monitoring capability for sensitive behavior.
- Approval decisions, open conditions, and exception records if any.

Traceability link example:

```text
SEC-ORD-CAN-03
  -> Ticket: check order ownership
  -> Implementation: OrderService.cancelForCustomer(...)
  -> Test: user A cannot cancel user B's order
  -> Evidence: CI integration test results
  -> Release gate: mandatory PASS
```

Store requirement versions alongside the corresponding API version or change set. If only a single overwritten document is kept, the team will struggle to know under which requirements an older release was approved and why decisions were made.

## 12. Release Gate and Post-Release Review

Before release, the API owner needs to verify that approved requirements are implemented and verified. At a minimum:

- All mandatory requirements have implemented and verified status.
- Function-level, object-level, tenant isolation, and denial test cases pass.
- Validation, resource limits, idempotency, and outbound controls are verified if applicable.
- Authentication, gateway, secret, and service-to-service permission configurations match the reviewed design.
- Required logs/audits/metrics operate and do not record sensitive data outside policy.
- Conditional approval conditions are closed; active exceptions have clear approvers and review dates.
- A rollback or endpoint disable plan exists if dangerous behavior is detected post-release.

Post-release, monitor relevant signals such as denied access counts, authorization errors, rate-limit breaches, dependency errors, and unusual sensitive actions. An incident, business change, or data change can invalidate initial assumptions. When that happens, reopen the review.

The following changes typically require re-evaluating security requirements:

- Adding callers, roles, scopes, or credential types.
- Adding response fields or writable fields, especially sensitive ones.
- Changing owner, tenant, delegation rules, or allowed operating states.
- Adding dependencies, webhooks, callbacks, URL inputs, or new network access permissions.
- Changing rate limits, request sizes, batch sizes, or asynchronous task handling.
- Changing business purpose, exposure level, or data classification.
- Discovering new vulnerabilities, incidents, or abuse cases related to the endpoint.

## 13. Short Review Record Template

You can use the following template to start a review. Items that do not apply must include a reason; do not leave them blank and force reviewers to guess.

```text
API / Version:
Service owner:
Business purpose:
Method / Path:
Caller and authentication:
Objects and data classification:
Tenant / ownership rule:
Read / write fields:
Dependencies and trust boundaries:
Abuse cases:
Security requirements (IDs):
Verification plan and evidence:
Logging / monitoring:
Open assumptions and risks:
Decision: Approved / Conditional / Rejected / Exception
Conditions, owners and due dates:
Risk approver (if exception):
Review date / API version:
```

## 14. Pre-Approval Checklist

- [ ] Endpoint, version, caller, and business purpose have been identified.
- [ ] Objects, tenants, data fields, and sensitivity levels have been classified.
- [ ] Data flows, trust boundaries, and dependencies have been described.
- [ ] Abuse cases matching functionality and consequences have been analyzed.
- [ ] Authentication, function-level, object-level, and property-level permissions have been clarified.
- [ ] Validation, resource limits, outbound calls, and error handling have been reviewed.
- [ ] Each requirement has scope, an owner, and a verification method.
- [ ] Reviewers and authorized risk approvers have been identified.
- [ ] Decisions, conditions, exceptions, and deadlines are stored alongside the API version.
- [ ] The release gate has corresponding tests and evidence; a post-release monitoring plan exists.

## Conclusion

Security requirement approval is the step that turns an endpoint's risks into verifiable technical and business conditions. Teams need to start from callers, data, objects, and processing flows; analyze abuse scenarios; write specific requirements; review with the right owners; and link decisions to implementation, tests, and release gates. When the endpoint or usage context changes, requirements and approval decisions must also be revisited. As a result, API security becomes a traceable part of the endpoint development and operations lifecycle.
