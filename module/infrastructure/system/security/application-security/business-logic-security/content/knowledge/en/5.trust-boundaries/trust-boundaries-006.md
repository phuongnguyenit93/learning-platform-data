# Support to customer boundary

## 1. What does this boundary protect?

The **support to customer boundary** is the boundary between the permissions of support staff or support tools and the data, assets, and decisions within a customer's scope. This boundary defines which staff member may do what, on which object, based on what grounds, and for how long.

Support staff may need to view order status, submit refund requests, or guide account recovery. Those needs do not automatically create permission to read all data, alter arbitrary information, or act as the customer themselves.

Typical violation scenarios include:

- A staff member permitted to view orders calls the API directly to edit prices or issue refunds.
- A support ticket from customer A is used to open customer B's data.
- A "view as customer" tool also grants rights to change email, disable MFA, or withdraw funds.
- A compromised support account is used to bypass business checks.
- The system records staff operations as if the customer themselves requested or performed them.
- Two clicks or two jobs concurrently execute the same refund decision.

A secure system must enable effective customer support while preserving object-level authorization, approval workflows, financial invariants, and accountability.

This lesson belongs to the **Trust Boundaries** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. After this lesson, you will be able to:

- Identify the authorization basis and permission scope when staff work on customer resources.
- Distinguish support actions, delegation, and erasing the actual actor's identity.
- Design grants bounded by customer, organization, object, action, and time.
- Preserve invariants across refunds, profile changes, and access recovery.
- Test privilege escalation, step skipping, duplicate actions, and permission revocation handling.

## 2. Subjects and grounds that must be distinguished

### 2.1. Multiple subjects in a single request

| Subject or role | Example | Meaning |
|---|---|---|
| Contact person | Person emailing or opening a ticket | May not yet be verified as the account owner |
| Affected customer | Account owning the order | Subject linked to the asset or data |
| Acting staff member | Logged-in support agent | Person actually clicking the button or sending the command |
| Approver | Separate authorized personnel | Approves content when policy requires |
| Executing service | Refund worker | Component performing side effects |
| Granting authority | Policy service or accepted workflow | Defines valid support scope |

One person may fill multiple roles, yet distinctions between them must not be erased in data models or audits.

The "affected customer account" is not necessarily the identity used to authenticate the request. Staff must still be identified by their staff identity.

### 2.2. Three common grounds for authority

**Service rights per organizational policy:** staff may view portions of information or perform certain tasks within their assigned scope. Not every order-status view requires fresh confirmation from the customer if policy already allows it.

**Delegation for a specific request:** the customer or an authorized party approves specific content, such as editing the address on an unshipped order. Evidence must bind to content and a workflow accepted by the system.

**Exception authority:** a separate workflow granting bounded authority for special situations. This authority requires its own grounds, expiration, and checks.

Do not use grounds of one type to infer rights of another. For instance, viewing info to handle a ticket does not permit altering authentication factors.

### 2.3. Things that do not by themselves prove authority

- Having a staff account or being on the internal network.
- Knowing a customer ID, order ID, phone number, or address.
- Having an open ticket without verifying its link to the customer and staff member.
- Chat messages saying "the customer agreed."
- Holding a generic role named `SUPPORT`.
- Caller sending `customerConfirmed=true` or `skipApproval=true`.
- The UI hiding inappropriate buttons.
- An internal service having an authenticated connection.

Login authenticates identity per the system's mechanism. Authorization must still evaluate the specific action and resource. This principle is presented in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 3. Two boundaries appearing together in support workflows

```mermaid
flowchart LR
    C["Contact person"] --> T["Ticket and request details"]
    A["Authenticated staff"] --> UI["Support tool"]
    T --> UI
    UI --> API["Support API"]
    API --> P["Policy, grant, and evidence"]
    P --> U["Business use case"]
    U --> D[("Customer data and assets")]
    U --> E["Payment or external service"]
```

The first boundary lies between the contact person and the request verification process. Someone claiming to be the customer may supply accurate information yet still fail to prove authority to alter the account.

The second boundary lies between staff permissions and authority to act on customer resources. Even when the contact person is verified, staff may act only within their granted scope.

Support tools are clients capable of sending wrong or tampered data. The backend must validate independently of UI buttons, checkboxes, and display state.

An anti-pattern is:

```text
Caller has role SUPPORT
→ allow loading any customerId
→ run customer APIs using that customerId.
```

This pattern can turn a high-privilege service into a proxy performing unauthorized requests. Check relationships among staff, grant, customer, organization, and object before exercising service privileges.

## 4. Representing scoped support permissions

### 4.1. What is a support grant?

In this lesson, a **support grant** is a system-accepted record or evidence describing a support scope. It may stem from organizational policy, task assignment, or a specific approval workflow.

A grant does not have to be a JWT, nor does it automatically mean the customer signed a delegation document. Its meaning depends on the issuer and granting basis.

A grant typically needs:

| Group | Illustrative data |
|---|---|
| Identity | Grant ID, issuer, version |
| Permitted bearer | Clearly identified staff member or group |
| Customer scope | Customer ID and resource tenant |
| Object scope | Order, ticket, record, or permitted object set |
| Actions | View status, create refund request, edit specific address |
| Content limits | Monetary limit, currency, editable fields, or accepted destinations |
| Basis | Service policy, assignment, verification/approval reference |
| Lifecycle | Start time, expiration, revocation status |
| Traceability | Grantor, reason, and business contact info |

A grant ID in a request is only a lookup hint. The backend must verify that the caller is actually permitted to use that grant.

### 4.2. Staff organization differs from supported customer scope

Staff may belong to the platform operator organization, while data sits in the customer's tenant. One cannot simply compare "staff's tenant equals customer's tenant" and use that as a full permission model.

Identify the **target tenant the grant allows acting upon**, then verify the resource truly belongs to that tenant. Staff may be assigned to support multiple tenants, yet must not freely pick any tenant via a header.

This scope must carry through queries, caches, file exports, and asynchronous jobs. See the [OWASP Multi-Tenant Application Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

### 4.3. Tickets are business relationships requiring verification

A ticket is useful when the system can verify:

- Which customer and resources it truly relates to.
- Whether the staff member is assigned or holds permissions in the corresponding group.
- Which verification/approval steps the request type has passed.
- Whether ticket state allows starting a new action.
- Whether ticket-granted permissions were revoked or modified.

Free-form text entered by a contact person in a ticket does not grant authority. Staff must also not edit a ticket's customer ID themselves and then use that very change as proof unlocking access.

If reassigning tickets or moving a ticket to another customer is permitted, define the impact on existing grants. Do not assume previously issued permissions automatically adjust accurately just because the UI displays updated info.

## 5. Distinguishing support operation levels

| Operation level | Example | Appropriate guardrail |
|---|---|---|
| Restricted read | Delivery status | Customer/order scope and permitted projection |
| Unmask sensitive data | Reveal a masked field | Dedicated permission, reason, and access logging |
| Propose change | Create refund request | Object-scoped grant and content limits |
| Approve | Approve refund amount | Separate authority and separation of duties when required |
| Execute | Send refund command | Approved content, state, and duplicate prevention |
| Access recovery | Change authentication factor | Dedicated verification workflow per risk level |
| Exception | Controlled emergency intervention | Granted exception authority, limits, and post-audit |

Support permissions are not necessarily a copy of customer self-service permissions. For example, internal business rules might allow staff to propose a refund while forbidding both staff and the customer from self-approving that amount.

Therefore, decisions must rest on policy for support actions, granting grounds, and domain rules rather than merely "borrowing all customer permissions."

## 6. Acting on behalf of customers and actor identity

### 6.1. Preserve both the acting person and the affected customer

If the system merely swaps the principal to the customer ID, lower layers may lose sight that a staff member performed the action. This weakens functional controls, audit trails, and the ability to distinguish self-service from support actions.

An explicit context can retain:

```text
actualActor       = support-agent-42
affectedCustomer  = customer-17
targetTenant      = tenant-08
supportGrant      = grant-91
action            = REQUEST_REFUND
executor          = support-api
```

Authoritative values must be determined or verified by the server. Do not accept this entire context directly from the request body and treat it as authenticated data.

### 6.2. Delegation and impersonation

In delegation semantics, the acting party retains its own identity while acting on behalf of another. In impersonation within a permission context, the receiver may see only the impersonated subject.

This distinction is described in [RFC 8693, Section 1.1: Delegation vs. Impersonation Semantics](https://datatracker.ietf.org/doc/html/rfc8693#section-1.1). When using tokens with delegation semantics, the `act` claim can describe the acting party; issuing and accepting tokens still depends on trust policy.

Merely adding an `act` field to JSON does not establish delegation. The receiver must verify issuer, token audience, validity, and corresponding permissions; do not use actor history as a way to accumulate privileges.

### 6.3. "View as customer" tools

If the product includes this feature, clearly define:

- View-only or editable, and which data is visible.
- Which staff may open sessions for which customers.
- Session expiration and revocation mechanics.
- How support context is identified in APIs and audits.
- Which actions always require separate workflows.

A "view only" label in the UI does not stop staff from calling write APIs directly. The backend must enforce that restriction.

Never grab the customer's real password, cookies, or access tokens for convenience. Support context must use the system's authorization mechanisms and preserve staff provenance.

## 7. Running example: creating a refund request on a customer's behalf

### 7.1. Business assumptions

The illustrative system has these policies:

- Support staff may **create refund requests**, not self-approve and disburse funds.
- A grant applies to only one customer, one tenant, and one order.
- Orders use VND; each grant has a per-request limit.
- Refunds return to the original payment transaction via a server-managed reference.
- Another authorized person must approve the content before execution.
- Refund budget is reserved when the request is accepted, and released per appropriate terminal states.
- Total completed refunds plus reserved budget must not exceed the refundable amount.

This example excludes currency conversion and all payment-system exceptions. Rules on returns, disputes, or refund windows must be added per actual business needs.

### 7.2. Input contract states intent only

A support API may accept:

```http
POST /support/grants/grant-91/orders/order-73/refund-requests
Content-Type: application/json
Idempotency-Key: support-refund-operation-27

{
  "amountVnd": 1000000,
  "reasonCode": "ACCEPTED_RETURN"
}
```

The backend obtains the staff member from authenticated context, loads the grant and order, and checks scope. A `/support` route prefix does not create privileges; every client must still pass policy.

Do not accept the following fields as authoritative basis:

```json
{
  "actorId": "another-agent",
  "customerConfirmed": true,
  "approvalRequired": false,
  "approvedBy": "finance-manager",
  "refundDestination": "arbitrary-new-account"
}
```

Reason codes and ticket IDs also do not replace precondition checks. They are data for reconciliation and audit trails.

### 7.3. Refund request states

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL: Support creates valid request
    PENDING_APPROVAL --> APPROVED: Another authorized person approves
    PENDING_APPROVAL --> REJECTED: Reject and release budget
    APPROVED --> EXECUTION_PENDING: Claim single execution right
    EXECUTION_PENDING --> SUCCEEDED: Verified completion
    EXECUTION_PENDING --> FAILED: Confirmed failure
    EXECUTION_PENDING --> UNKNOWN: Uncertain outcome
    UNKNOWN --> SUCCEEDED: Reconciliation confirms
    UNKNOWN --> FAILED: Reconciliation confirms
```

This is an illustrative flow and does not list every cancellation or expiration branch. Each transition requires permissions, state preconditions, and consistent updates.

A request-creation grant must not be used to directly invoke transitions to `APPROVED` or `SUCCEEDED`. Approval operations must bind to amount, currency, order, original transaction, and content version.

If material content is edited, prior approvals must be invalidated per policy. Principles of sequencing control and protecting approved transaction data are presented in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 8. Java illustration: checking grant and target object

The following Java code illustrates part of the policy. `Agent` is constructed from verified staff identity; the grant is loaded from an authoritative source without taking active status directly from the body. The order snapshot comes from a similar source.

The example assumes required fields are non-null and uses a server-side `Clock`. It checks scope and limits on a snapshot; return eligibility, order state, and transactions are handled in the use case.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;

public final class SupportRefundPolicy {
    private SupportRefundPolicy() {
    }

    public enum Action {
        VIEW_ORDER, REQUEST_REFUND
    }

    public enum GrantState {
        ACTIVE, REVOKED
    }

    public record Agent(
            UUID agentId,
            Set<Action> permissions) {

        public Agent {
            permissions = Set.copyOf(permissions);
        }
    }

    public record SupportGrant(
            UUID grantId,
            UUID agentId,
            UUID targetTenantId,
            UUID customerId,
            UUID orderId,
            Set<Action> actions,
            long maxRequestVnd,
            Instant validFrom,
            Instant expiresAt,
            GrantState state) {

        public SupportGrant {
            actions = Set.copyOf(actions);
        }
    }

    public record OrderSnapshot(
            UUID orderId,
            UUID tenantId,
            UUID customerId,
            long availableForRefundVnd,
            long version) {
    }

    public static void checkCanRequestRefund(
            Agent agent,
            SupportGrant grant,
            OrderSnapshot order,
            long amountVnd,
            Clock serverClock) {

        Instant now = serverClock.instant();

        if (!agent.permissions().contains(Action.REQUEST_REFUND)) {
            throw new SecurityException("AGENT_ACTION_NOT_ALLOWED");
        }

        if (!agent.agentId().equals(grant.agentId())) {
            throw new SecurityException("GRANT_ACTOR_MISMATCH");
        }

        if (grant.state() != GrantState.ACTIVE
                || now.isBefore(grant.validFrom())
                || !now.isBefore(grant.expiresAt())) {
            throw new SecurityException("GRANT_NOT_ACTIVE");
        }

        if (!grant.actions().contains(Action.REQUEST_REFUND)) {
            throw new SecurityException("GRANT_ACTION_NOT_ALLOWED");
        }

        if (!grant.targetTenantId().equals(order.tenantId())
                || !grant.customerId().equals(order.customerId())
                || !grant.orderId().equals(order.orderId())) {
            throw new SecurityException("TARGET_OUTSIDE_GRANT");
        }

        if (amountVnd <= 0
                || amountVnd > grant.maxRequestVnd()
                || amountVnd > order.availableForRefundVnd()) {
            throw new IllegalArgumentException(
                    "REFUND_AMOUNT_OUTSIDE_POLICY");
        }
    }
}
```

`maxRequestVnd` is a **per-request** limit in this example. If policy also caps the cumulative total across multiple requests, a dedicated counter or budget mechanism is required; multiple requests each under the per-request cap can still exceed the total.

`availableForRefundVnd` must reflect both completed refunds and still-reserved budget. Clients must not submit that value as basis.

Both the agent's permission set and the grant's action set must allow the operation. A properly scoped grant does not compensate for the staff member having had their functional permission revoked.

This function does not disburse money, create an approval, or prove customer consent. Those grounds are verified separately by the grant-issuance process and the use case.

### The gap between checking and writing data

If two requests concurrently read 1,000,000 VND remaining for refund, both can pass the function above. Budget reservation must use an atomic update or corresponding concurrency mechanism.

Similarly, a grant may be revoked after the policy reads it. If revocation must take effect immediately for new decisions, revocation and command acceptance must coordinate at one consistency point via locking, versioning, or an appropriate mechanism.

The order version does not automatically protect the grant version or ticket reassignment. Protect the exact data on which the decision depends.

## 9. Transactions, idempotency, and asynchronous work

### 9.1. Accepting a request consistently

A local transaction may include:

1. Identify the staff member and accepted functional permissions.
2. Load grant, ticket relationship, and object within the appropriate scope.
3. Claim idempotency processing rights for the operation.
4. Check order state, content, limits, and grant conditions at the decision point.
5. Reserve refund budget using an appropriate concurrency mechanism.
6. Create the `PENDING_APPROVAL` request with actual actor and content version.
7. Save mandatory audit, idempotency result, and outbox if applicable.
8. Commit or roll back all local data together.

Do not commit the budget reservation and ignore a request-creation failure. If the request is later rejected, releasing must also transition state once to avoid crediting available balance multiple times.

If policy requires a durable audit record for the decision, an audit-write failure must be handled alongside decision validity. Do not equate it with an optional diagnostic log.

### 9.2. Key scope must prevent cross-customer and cross-action confusion

Idempotency keys should bind to a scope such as staff member, action, grant, and corresponding object/context. Normalized content must be compared to detect reusing the same key while changing customer, order, or amount.

Reading back an old result still requires checking read permissions; knowing a key is not permission to view a customer's record.

A new key or new grant must not allow re-running the same approved decision. Each execution decision needs a stable business identifier and dedicated duplicate-prevention constraints.

Do not impose a "one refund per order" rule if the business permits partial refunds. Distinguish repeating the same execution from multiple permitted requests while preserving total amount caps.

### 9.3. Permission to propose differs from permission to execute later

In the example, the support grant is used to accept the request at creation time. Once approved, the execution service acts on a valid approval decision and execution preconditions.

Grant expiration does not automatically mean every already-accepted request is deleted or reversed. If policy requires grant revocation to also cancel pending requests, define the corresponding state transitions and budget releases.

Conversely, a worker must not treat `grantValid=true` in an old message as eternal authority. It must know the current basis of the task: an active grant, an approved decision, or an accepted command under a specific policy.

Document which conditions are checked at creation, at approval, and immediately before side effects. If conditions change, provide a way to halt or handle exceptions appropriately.

### 9.4. Preserve provenance across queues

Workers must authenticate with service identity while retaining references to actual actor, affected customer, tenant, grant, request, and approval decision.

A service permitted to call the payment gateway must not use that permission to execute arbitrary queue payloads. Verify message source, business record, amount, destination, and state.

Messages may duplicate or arrive out of order. Consumers must execute based on identifiers and state rather than event names alone.

### 9.5. Timeouts do not grant permission to refund again

If the provider executed the refund yet the response was lost, do not create a new refund with a different identifier to retry. Keep the uncertain status, query or retry via an accepted deduplication mechanism, and reconcile.

Database transactions cannot roll back money in an external system. Once side effects may have occurred, recovery must rely on evidence and actual state.

## 10. Operations that easily puncture the boundary

### 10.1. Changing email or phone number

If support can both change recovery channels and immediately use the new channel for verification, an impersonating caller can construct a "verification" chain under their own control.

Verify grounds for changes via an appropriate independent process, considering risk, staff permissions, and impact on recovery methods. When notifying, use channels policy still considers trustworthy for that purpose.

Do not use info support just read from the profile as sole proof that the caller is the account owner.

### 10.2. Resetting MFA and access recovery

Support processes must help legitimate customers regain access without becoming a bypass around MFA for attackers.

There should not be a generic "customer requested" button disabling MFA without dedicated checks. Verification evidence, execution authority, approval steps when required, and session-revocation effects must be defined.

In a well-designed support function, staff never need to know customer passwords, MFA seeds, or OTPs. If the workflow uses a challenge, the customer completes it via accepted UI and channels; the server verifies the outcome within scope.

OWASP emphasizes that MFA reset mechanisms must be evaluated in context and must not become an account-takeover path. See the [OWASP Multifactor Authentication Cheat Sheet, section Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

### 10.3. Changing shipping address, price, and payout destination

Editing an address may be invalid once an order has shipped. Editing a price may require a separate approval tier. Changing a refund destination can alter the nature of an accepted transaction.

A generic `EDIT_CUSTOMER` permission should not cover all of these actions. Splitting by business operation and sensitive field enables enforcing the corresponding preconditions.

In this lesson's refund example, the destination comes from the original payment reference. If the system allows an alternative destination, that must be a dedicated policy and workflow, not a free-form field in a support API.

## 11. Permission lifecycle, displayed data, and exceptions

### 11.1. Permissions must terminate under defined conditions

Events affecting permissions include staff changing teams, account suspension, ticket reassignment, customer withdrawing consent, or grant expiration.

Define which events:

- Block new actions.
- Revoke active support sessions.
- Cancel unapproved requests.
- Require re-evaluating approved decisions.
- Only leave an audit trail without retroactively undoing completed tasks.

A token with a valid signature may hold stale permission state. If the system needs revocation sooner than token expiration, a lookup, versioning, or revocation event mechanism with explicit consistency guarantees is required.

A `revoked=false` flag in an old payload does not prove the grant is currently unrevoked. Permission caches also need appropriate scoping and refresh policies.

### 11.2. Read permissions can vary by field and action

A staff member viewing order status is not necessarily allowed to read full addresses, download invoices, or export transaction histories.

If only masked data is allowed, the backend must return the corresponding projection. Sending the full phone number and using CSS to hide part of it still leaks data to anyone reading the response.

Permission to unmask full info, download files, and create exports must be checked separately by scope. Files produced by background jobs must not become public URLs usable for other customers.

Viewing data necessary to provide support also does not grant permission to alter or disclose that data over another channel.

### 11.3. Exception authority requires a dedicated workflow

A *break-glass* mechanism may serve emergencies, yet must not be an arbitrary parameter like:

```http
X-Skip-Authorization: true
```

Designs must specify who may activate it, grounds, customer and action scope, duration, pre-approval or emergency activation mechanics per policy, notifications, and post-audit.

Do not use an exception role to unconditionally disable object, provenance, and amount checks. When permitting a business exception, the exception itself must have explicit conditions and evidence.

Temporary permissions must actually expire at the backend. Hiding a button after expiration does not revoke a token or a job still holding execution rights.

## 12. Audits must preserve accountability and content

### 12.1. Record the actual actor faithfully

An event may have the structure:

```json
{
  "eventType": "SUPPORT_REFUND_REQUEST_ACCEPTED",
  "actualActor": {
    "type": "SUPPORT_AGENT",
    "id": "support-agent-42"
  },
  "affectedCustomerId": "customer-17",
  "targetTenantId": "tenant-08",
  "resource": {
    "type": "ORDER",
    "id": "order-73"
  },
  "supportGrantId": "grant-91",
  "supportCaseId": "case-56",
  "authorityBasis": "ASSIGNED_CASE_POLICY",
  "action": "REQUEST_REFUND",
  "amountVnd": "1000000",
  "reasonCode": "ACCEPTED_RETURN",
  "operationId": "support-refund-operation-27",
  "requestId": "request-814",
  "outcome": "PENDING_APPROVAL",
  "recordedAt": "2026-11-21T04:20:00Z"
}
```

This is a formatting example, not an authorization token. The event only states a request was accepted and is awaiting approval; it does not say money was refunded or that the customer acted themselves.

If the basis is customer consent, store an appropriate evidence reference and the approved content. Never assign `actualActor = customer` merely to make logs look like a self-service flow.

If tasks run via workers, store both the proposal source and the actual executor. Each event must accurately reflect the stage: request, approval, command dispatch, or outcome.

### 12.2. Protect audits and limit logged data

Log significant changes, allow/deny decisions, and unmasking of sensitive info per policy. Audit data must be protected from unauthorized modification/deletion, with appropriate read access and retention limits.

Do not log passwords, raw access tokens, OTPs, session cookies, or unnecessary sensitive verification details. Free-form ticket content must be treated as untrusted data when placed into logs or exports.

Log design and protection principles are covered in the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

A signature from an audit service, if present, attests the record per the signer; it does not turn a support action into the customer's signature or intent.

### 12.3. Signals worth observing

- Staff accessing many customers unrelated to assignments.
- Repeated attempts to swap tenant, customer, or order IDs outside the grant.
- Attempts to call write APIs inside a view-only session.
- Sequences of changing email, resetting MFA, then performing sensitive transactions.
- Multiple requests near the per-request limit or split to evade aggregate thresholds.
- Spikes in unmasking hidden data or exporting datasets.
- Rejected commands followed nonetheless by financial or account changes.
- Using a grant or session after a revocation event took effect.
- Pending requests, held budgets, or payment outcomes remaining unreconciled.

Alerts aid detection and investigation. They do not replace barriers preventing erroneous operations before side effects occur.

## 13. Support–customer boundary test matrix

| Scenario | Business expectation |
|---|---|
| Staff with valid permissions, grant, customer, tenant, and order | Performs only actions within the granted scope |
| Holds support role but lacks grounds for the object | Cannot access or act outside policy |
| Staff A's grant used by staff B | Rejected unless the grant permits that relationship |
| View-only grant used to create refund request | No request created or budget reserved |
| Swap customer ID within the same tenant | Does not expand scope |
| Swap order ID of the same customer | Blocked when grant covers only a single order |
| Swap tenant via header or parameter | Does not exceed grant and resource scope |
| Request at exact `expiresAt` or before `validFrom` | Rejected per the example's validity interval |
| Grant or staff permission revoked | Matches revocation promise at decision point; does not trust stale payload alone |
| Ticket reassigned or closed | New permissions and pending tasks follow lifecycle policy |
| Support attempts direct transition to APPROVED/SUCCEEDED | Does not skip approval or outcome verification |
| Creator self-approves when policy forbids | Blocked regardless of holding multiple roles |
| Negative, zero, or over-limit amount | No request created and budget unchanged |
| Two concurrent requests exceed remaining refundable amount | Accepted only within available portion, never over-reserves budget |
| Two requests with same idempotency key | Does not create two requests or two reservations |
| Same key while changing customer, order, or amount | Conflict detected, does not return out-of-scope private data |
| Swap grant to re-execute old decision | Decision/execution constraints still block duplicate execution |
| Content edited after approval | Old approval cannot apply to new content |
| Worker receives duplicate or out-of-order message | Does not duplicate refunds or release budget twice |
| Provider finishes processing yet response is lost | Keeps uncertain outcome and reconciles, never refunds again automatically |
| View-only UI yet calls write API directly | Backend still blocks |
| Permission to view masked data only | Response omits forbidden data portions |
| Uses "skip check" flag or header | Does not grant exception authority |
| Inspect records after a support action | Retains exact actual actor, affected customer, basis, and content |

Tests must observe object state, request counts, budgets, outbound commands, and audits. An error response does not prove safety if side effects occurred anyway.

Unit tests fit scope, time, and limit policies. Integration tests must check context creation paths, grant sources, transactions, and conditional updates. End-to-end tests must include support sessions, workers, duplicate messages, and permission changes mid-processing.

Also test valid permitted cases. A mechanism blocking all access does not prove the support feature fulfills its business purpose.

## 14. Specification template for a support action

Before adding a button to a support tool, answer:

1. **Exact action:** view, unmask data, propose, approve, or execute?
2. **Actor:** where does staff identity come from, and which functional permissions are needed?
3. **Target scope:** which customer, tenant, order, fields, and resource counts?
4. **Basis:** service policy, assignment, specific consent, or exception authority?
5. **Limits:** expiration, state, amount, aggregate budget, and no-self-approval conditions.
6. **Data sources:** which fields come from client, and which must come from authoritative systems?
7. **Atomicity:** which data must commit together and which races must be prevented?
8. **Deduplication:** which stable identifiers cover request, decision, and side effects?
9. **Revocation and async:** at which stage are permissions checked, and how are already-accepted tasks handled?
10. **Evidence:** who acted, which customer was affected, what content was approved, and what was the outcome?

Condensed specification example:

```text
Action:
- Support creates a refund request for one order specified in a grant.

Permitted when:
- Staff has functional permission and is allowed to use the grant.
- Grant is active for the exact customer, tenant, and order.
- Order is eligible, amount is within limit, and budget remains.

Outcome:
- One PENDING_APPROVAL request.
- Budget reserved and audit saved within the same local transaction.
- Actual actor is the staff member, not the customer.

Must not be inferred:
- Approval, execution, or payout-destination change rights.
- That the customer acted themselves or approved arbitrary content.

Retries:
- Same business intent does not create extra requests or side effects.
- An already-used execution decision cannot be re-run via another grant.
```

From this specification, decide how to organize APIs, Java policies, grant stores, and workflows. Role names, network location, or UI labels do not replace those permission relationships.

## 15. References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — authentication, authorization, and per-request/resource permission checks.
- [OWASP Multi-Tenant Application Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) — tenant scoping in queries, caches, and jobs.
- [RFC 8693: OAuth 2.0 Token Exchange](https://datatracker.ietf.org/doc/html/rfc8693) — distinguishing delegation vs. impersonation, and actor semantics.
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) — approval sequencing and transaction data binding.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — securing reset and authentication-factor change workflows.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — event data, log protection, and limiting sensitive information.

The grants, states, Java classes, and refund rules in this lesson are illustrative. When applying them, substitute the support scopes, granting grounds, and defined business policies of your specific system.
