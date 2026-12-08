# Identifying Workflows with Financial or Reputational Impact

Not all endpoints carry the same level of risk. An API that reads a product catalog typically has a different impact than an API that issues refunds, transfers money, modifies prices, broadcasts bulk notifications, or publishes content under an organization's name. To design API security commensurate with risk, the team must identify workflows that can cause financial loss, damage reputation, affect customer rights, or create hard-to-reverse consequences.

A workflow is a sequence of business steps leading from an initiating event to a final outcome. This sequence may traverse multiple endpoints, services, message queues, background tasks, and third-party systems. Therefore, looking at individual controllers or HTTP routes in isolation often fails to reveal the full impact. A request that appears to merely update a status might trigger a payment, send an email, grant permissions, publish content, or sync data to another system.

The goal of identification is to know which workflows require tighter controls, who can initiate and approve them, which data determines the outcome, what side effects occur, and how to detect or recover when malicious behavior happens.

## 1. Understanding financial impact and reputational impact

Financial impact is a consequence that alters money, payment obligations, asset values, revenue, costs, or economic benefits. Reputational impact is a consequence that erodes the trust of customers, partners, regulators, or the public toward an individual or organization.

Both types of impact can occur simultaneously. An unauthorized refund both causes monetary loss and makes customers doubt account protection capabilities. An inaccurate notice about a data incident can damage reputation, incur support costs, and create legal liabilities.

| Impact category | Examples | Possible consequences |
|---|---|---|
| Money and assets | Payments, refunds, transfers, withdrawals, balance adjustments | Monetary loss, ledger discrepancies, disputes, or fraud |
| Pricing and commerce | Editing prices, creating coupons, applying discounts, changing credit limits | Revenue leakage, selling below cost, promotion abuse |
| Obligations and entitlements | Issuing invoices, recording receivables, granting perks or service tiers | Incorrect obligations, unauthorized entitlements, contract breaches |
| Public content | Publishing posts, issuing announcements, editing product pages or policies | Misinformation, loss of trust, brand damage |
| Customer communications | Sending bulk email/SMS/push, incident notices, transaction confirmations | Causing panic, spam, information disclosure, or reputational harm |
| Identity and accounts | Account recovery, changing email/phone, changing owner, locking accounts | Account takeover, loss of access, or loss of trust |
| Data and privacy | Exporting data, sharing records, issuing download links, or changing access rights | Data leaks, complaints, penalties, and reputational damage |
| Moderation and ratings | Removing content, hiding reviews, banning users, or altering ranking results | Unfair decisions, public backlash, disputes |

When assessing, do not look only at the monetary amount or the number of people directly affected. A flaw in a permission-granting workflow can pave the way for future financial loss; an internal data edit can corrupt reports, invoices, or public information.

## 2. Identifying workflows across the entire system surface

Do not start with just a list of endpoints. Combine API documentation with UI flows, services, events, and operational tasks to find actual workflows.

Sources to review:

- API contracts/OpenAPI: methods, paths, requests/responses, actions, and admin endpoints.
- Web/mobile UI: user actions, confirmation steps, bulk features, and display permissions.
- Services/domains: places that change state, balance, price, owner, permissions, or public data.
- Events and messages: events emitted after payment, approval, publishing, account locking, or contract changes.
- Background jobs: exports, imports, settlements, retries, reconciliation, sending notifications, and syncing.
- Webhooks/callbacks: notifications from payment gateways, shipping partners, identity providers, or other platforms.
- Internal tools: admin portals, support consoles, batch scripts, and operational actions that can affect production data.

An endpoint is not necessarily the end of a workflow. For example, POST /orders may create an order, reserve inventory, create a payment intent, emit an event, and send an email. A payment webhook may update status, write to the ledger, trigger shipping, and notify the customer. You must trace the entire chain of side effects after the initial request.

### 2.1. Building a workflow inventory

Each workflow should have a short record with the following information:

| Field | Question to answer |
|---|---|
| Workflow name | What do users or the business call this flow? |
| Trigger | Who or what system initiates it? Via endpoint, event, schedule, or callback? |
| Actor | Customer, employee, manager, service account, or partner? |
| Object/data | Which order, payment, account, content, profile, or data is affected? |
| Action | Create, edit, approve, transfer, delete, publish, refund, or grant permissions? |
| Side effect | Does it modify the ledger, call providers, send notifications, or enqueue jobs? |
| Approval | Does it require a second person, thresholds, or tiered approval? |
| Failure/compensation | If a step fails or is sent repeatedly, how is it recovered? |
| Evidence | Which logs, audit events, traces, and reconciliation data prove the outcome? |
| Owner | Which business team and engineering team are responsible? |

This inventory must be updated when adding new endpoints, events, states, or integrations. If a workflow lacks an owner or has undefined side effects, that is a sign requiring clarification before release.

### 2.2. Tracing both synchronous and asynchronous paths

A workflow can continue after an API returns a response. For example, an API returns 202 Accepted when creating a refund request; a worker processes it later and calls the payment gateway. If you only inspect the controller, the team might overlook worker permissions, retries, intermediate states, and callback handling.

For each workflow, identify:

- Which requests create or change state.
- Which events are emitted and which consumers receive them.
- Which retry tasks or schedulers may re-run.
- Which external systems can confirm or reject the outcome.
- Where the final outcome is recorded and where side effects could occur again.

## 3. Identifying commonly high-impact workflows

The following examples are a starting point for review. Actual risk depends on data, scale, access permissions, reversibility, and each product's processes.

| Workflow | Primary impact | Key points to watch |
|---|---|---|
| Order creation and payment | Financial, inventory, customer entitlements | Price, quantity, payer, payment intent, and status |
| Refunds or chargebacks | Financial, reputation, and disputes | Amount, reason, original payment, limits, and idempotency |
| Money transfer or balance adjustment | Direct financial | Source/destination accounts, atomicity, and reconciliation |
| Coupon creation or price adjustment | Revenue and fairness | Validity period, eligibility, usage count, and stacking |
| Issuing invoices or recording receivables | Financial, accounting, and obligations | Amount, tax, customer identity, and uniqueness |
| Granting or revoking service tiers | Entitlements and revenue | Entitlements, duration, renewal, and system sync |
| Publishing content/policies | Reputation and information obligations | Approver, version, publication timing, and visibility scope |
| Sending bulk notifications | Reputation, privacy, and cost | Audience, content, consent, rate, and ability to halt |
| Account recovery/changing auth info | Identity, assets, and trust | Subject verification, old sessions, MFA, and recovery channels |
| Locking accounts or removing content | Access rights and reputation | Basis, decision-maker, appeals, and restorability |
| Exporting or sharing data | Privacy, legal, and reputation | Data scope, recipients, download links, and expiration |
| Approving suppliers or changing payout accounts | Financial and fraud | Partner verification, bank detail changes, and dual control |

### 3.1. Direct impact and cascading impact

Direct impact occurs immediately in the current step, such as a refund command reducing collected revenue. Cascading impact occurs when state or data changes trigger other systems.

For example, changing a shipping address can lead to:

1. Updating the address on the order.
2. Sending a modification request to the shipping partner.
3. Recalculating shipping fees or taxes.
4. Sending a confirmation notification to the customer.
5. Updating delivery schedules and operational reports.

If an attacker changes the address of someone else's order, the consequences do not stop at a single database field. Goods can be diverted, costs incurred, and disputes triggered. When mapping a workflow, document both cascading impacts and dependent systems.

## 4. Diagramming workflows from trigger to final outcome

A workflow diagram should show actors, trust boundaries, security decisions, state changes, and side effects. Example payment flow:

~~~mermaid
flowchart TD
    A[Customer submits order] --> B[Authenticate and resolve tenant]
    B --> C[Check function and object permissions]
    C --> D[Recalculate price and validate inventory]
    D --> E[Create pending order and payment intent]
    E --> F[Payment provider processes payment]
    F --> G[Verify signed callback and correlate transaction]
    G --> H[Update payment and ledger atomically]
    H --> I[Publish order-paid event]
    I --> J[Reserve or release fulfillment]
    J --> K[Notify customer and record audit]
~~~

At each step, determine where data comes from and who can modify it. Client-sent prices are not a trusted source for billing. Callbacks from providers must have their signatures or equivalent authentication mechanisms verified. Events should not be processed as valid commands merely because they appear in a queue.

### 4.1. Marking trust boundaries

Common boundaries:

- Client or browser to API gateway.
- API gateway to internal services.
- Service to database or cache.
- Service to message broker and workers.
- Internal system to payment provider, email provider, or partner.
- Admin/support console to business APIs.

For each boundary, document the authentication method, to what extent data is trusted, which permissions are propagated, and how messages/callbacks are verified. Do not let a client-controlled header or field serve as proof of actor, tenant, price, or transaction result.

### 4.2. Documenting state transitions

High-impact workflows typically have multiple states. For example, a payment may be CREATED, REQUIRES_ACTION, AUTHORIZED, CAPTURED, REFUND_PENDING, REFUNDED, or FAILED. Clients should not be allowed to arbitrarily submit a new state.

For each transition, document:

- Allowed source states.
- Action initiating the transition.
- Allowed principal or service identity.
- Data conditions and limits.
- Target state.
- Emitted side effects.
- Handling of errors, retries, and indeterminate states.

A state machine helps detect invalid steps, such as refunding before capture, approving a canceled request, or publishing an unapproved draft.

## 5. Assessing impact level and priority

Not every workflow involving money or public content needs the same level of control. Evaluate across multiple dimensions rather than relying solely on an endpoint name or a single severity score.

| Evaluation dimension | Guiding questions |
|---|---|
| Financial value | How much money can a single execution lose or what obligation can it create? |
| Scale | Can an actor affect one object or thousands of objects? |
| Blast radius | Is only one user, one tenant, multiple tenants, or the entire public affected? |
| Reputation | Is the information public, brand-associated, or hard to retract? |
| Reversibility | Can it be fully undone, or only partially compensated/corrected? |
| Abusability | Can it be automated, replayed, input-manipulated, or chained across endpoints? |
| Source trust | Does the trigger come from a user, employee, partner, webhook, or service account? |
| Detectability | Are auditing, reconciliation, and alerting timely enough? |
| Legal obligations | Are personal data, accounting, contracts, or breach notification duties involved? |

### 5.1. Prioritization tiers

Three tiers can be used as a starting point:

| Tier | Indicators | Minimum controls to consider |
|---|---|---|
| High | Can transfer money, change balances/entitlements, alter payout accounts, publish critical information, or affect multiple tenants | Function and object authorization, state validation, confirmation/dual control where appropriate, idempotency, auditing, and alerting |
| Medium | Can alter commercial info, customer-facing content, order states, or important data within a limited scope | Clear permissions, validation, object scope, rate limiting, and proportional auditing |
| Low | Minor impact, easily reversible, does not expose sensitive data, and unlikely to cause cascading effects | Authentication, basic authorization, validation, and appropriate operational logging |

This is an initial classification, not a rigid rule. A read endpoint can be high risk if it returns sensitive data or allows bulk export. An internal update endpoint can have major impact if that data determines pricing, entitlements, or public information.

### 5.2. Considering repeatability and bulk scope

A single operation may have minor impact, yet become severe when repeated automatically or executed in bulk. Ask:

- How many times can the action be called within a given period?
- Can a large list of objects or batch be submitted?
- Can a user create multiple API keys or service accounts to split the load?
- Do retries or duplicate callbacks create multiple side effects?
- Can amounts, quantities, discount rates, or audiences be manipulated?

Bulk scope, speed, and repeatability must be captured in the risk assessment. This is why workflows with financial impact often require idempotency, quotas, rate limits, and concurrency limits.

## 6. Identifying control points in financial workflows

For workflows that create or modify money, identify where values are determined, where transactions are confirmed, and where outcomes are recorded.

### 6.1. Calculating values server-side

Do not trust financial values sent by the client such as:

- Unit price, discount, tax, shipping fee, or total amount.
- Currency or exchange rate.
- Account owner, beneficiary, or merchant.
- Refund amount, fee, or balance.
- Payment, invoice, or settlement status.

The server must compute or fetch these values from trusted sources and re-verify them at execution time. If the business allows the client to propose an amount, the server must still validate limits, permissions, and rounding rules.

### 6.2. Separating request from transaction confirmation

Creating a payment intent does not mean money has been collected. Submitting a refund request does not mean the provider has refunded the money. Distinguish between request state, external processing state, and the state recorded internally.

A secure flow typically:

1. Authenticates the caller and checks permissions on the order/payment.
2. Validates amount, currency, status, and limits.
3. Creates an operation with a unique ID and idempotency key.
4. Calls the provider using server credentials.
5. Verifies the callback or queries provider status.
6. Updates state and ledger according to consistency rules.
7. Emits events after internal changes are committed.
8. Reconciles when provider results and internal state mismatch.

Do not rely on browser redirect responses or client-returned query parameters to conclude that a payment succeeded.

### 6.3. Idempotency and anti-replay

A request may be resent due to timeouts, flaky networks, client retries, or webhooks delivered multiple times. For operations with financial side effects, an idempotency key or unique operation code bound to the actor, tenant, and business type is needed.

The system must:

- Store the result of the processed operation.
- Check that the same key is not reused with a different payload.
- Ensure state updates and idempotency recording are consistent.
- Set key retention aligned with retry and reconciliation cycles.
- Handle duplicate callbacks without creating a second transaction or ledger entry.

Idempotency does not replace authorization. The caller must still be authorized to perform the operation; the key only controls duplicate execution.

### 6.4. Ledger, transactions, and reconciliation

For systems with a ledger, recording debits/credits must adhere to business principles and consistency. Do not merely update a single balance field if the business requires transaction history and reconciliation.

Determine:

- Which accounting entries are created for each transition.
- Which unique reference code each operation has.
- How partial transactions or indeterminate results are handled.
- How to reconcile with providers, banks, or accounting systems.
- Adjustment and approval procedures when data diverges.

Do not assume a single database transaction can span external services. For distributed side effects, design a state machine, outbox/inbox, controlled retries, and a reconciliation step.

### 6.5. Dual control and separation of duties

Some high-impact operations should require two independent people or roles. For example, the person creating a transfer request must not self-approve it; the person updating a payout account must not self-confirm that change.

Dual control must ensure:

- Creator and approver are independent principals per policy.
- The approver views the exact data locked in the request.
- Changing the payload after approval invalidates the approval or requires re-approval.
- Approvals have an expiration and are bound to a data version.
- Every decision and change is audited.

Do not use a client-sent `isApproved` flag in place of a server-side approval process.

## 7. Identifying workflows with reputational impact

Reputational impact is often harder to quantify and harder to reverse than internal data changes. False information can be copied or shared before the organization can issue a correction.

### 7.1. Public content and official information

Workflows to review:

- Publishing articles, announcements, policies, pricing tables, or product content.
- Editing already-public content or changing publication schedules.
- Sending emergency notices or incident notifications.
- Modifying content on support pages, service status, or status pages.
- Releasing documents, reports, or information tied to the organization.

Controls to consider:

- Separate permissions for draft, review, approve, and publish.
- Previewing and version verification before going public.
- Independent approval for high-impact content.
- Storing before/after versions and publication timestamps.
- Rapid unpublish or correction mechanisms.
- Limits on audience, channels, and send timing.

### 7.2. Email, SMS, and bulk notifications

Notification endpoints can cause reputational harm, costs, and privacy risks if sent to the wrong people or with wrong content. Check:

- From which data source the audience is resolved.
- Whether the sender is permitted to contact that group of recipients.
- Whether consent, unsubscribe, and preferences are enforced.
- Whether the content contains data belonging to another tenant or user.
- Whether previews, test recipients, approvals, and volume limits exist.
- Whether a campaign can be paused or canceled if an error is detected.

Do not let a client send an arbitrary email list and use one tenant's permissions to send on behalf of the entire system. Restrict tenant, sender identity, templates, and recipient scope.

### 7.3. Identity, account recovery, and access changes

Account recovery, changing email, changing phone number, resetting MFA, changing trusted devices, and transferring ownership can create account takeover risks. Consequences are not limited to loss of access, but can also lead to unauthorized payments, data leaks, and loss of trust.

Workflows must verify the subject using factors commensurate with risk, notify via an independent channel, revoke old sessions/tokens when necessary, and provide a support mechanism when users are falsely locked out. Do not allow an endpoint authenticated solely by the current session to alter all recovery factors without additional checks.

### 7.4. Moderation, account locking, and handling appeals

Removing content, hiding reviews, locking accounts, or suspending organizations can directly affect rights and reputation. Determine:

- Who has the authority to make the decision?
- What criteria or evidence are applied?
- Is a second review or escalation required?
- Does the affected person receive notification and an appeals channel?
- Can the state be restored if a decision was wrong?
- Are reasons and actors audited?

Moderation operations must separate review, approval, and execution permissions when impact requires it. Avoid having a single generic endpoint that lets any employee delete content or lock accounts without a reason and audit trail.

## 8. Identifying abuse-prone points in workflows

After diagramming the flow, look for points where untrusted data can alter the outcome or bypass a decision.

| Risk point | Verification question | Control example |
|---|---|---|
| Value-determining inputs | Can the client set amount, discount, owner, or recipient? | Server-side calculation, field allowlist, and validation |
| Authorization | Does each step check function and object scope? | Policy by principal, action, object, and tenant |
| Approval | Can the creator self-approve? Is approval bound to the exact payload? | Dual control and version-bound approval |
| State transition | Can steps be skipped or actions called out of order? | State machine and transition guards |
| Replay/retry | Does resending a request or callback create repeated side effects? | Idempotency and deduplication |
| Race condition | Can two concurrent requests exceed limits or double-approve? | Transactions, locks, or optimistic versioning |
| Batch/bulk | Can one request affect thousands of objects? | Per-item authorization, quotas, and batch limits |
| External callback | Does the system trust unverified callbacks? | Signature verification, correlation, and replay protection |
| Async processing | Do workers preserve the right tenant, actor, and permission context? | Trusted job metadata and service identity |
| Notification | Can it send to the wrong audience or leak data via templates? | Recipient scope, preview, approval, and send limits |
| Recovery | Can it be restored or corrected when wrong? | Compensation, rollback, or manual recovery |

A workflow may have multiple combined weaknesses. For instance, an attacker modifies the amount, resends requests, and exploits a race condition to create multiple refunds. Therefore, do not test endpoints only in isolation; simulate the entire sequence of operations.

## 9. Aligning security controls with impact level

After classifying workflows, select corresponding controls. Not every flow needs dual control, but every high-impact flow needs appropriate authorization, validation, state control, and operational evidence.

| Control | When to pay special attention |
|---|---|
| Function authorization | Admin, financial, publish, export, or permission-changing actions |
| Object/tenant authorization | Any workflow operating on data owned by a user, organization, or merchant |
| Field allowlist | Updating prices, balances, owners, roles, states, or payout details |
| State machine | Payments, refunds, approvals, publishing, locking/unlocking accounts |
| Idempotency | Payments, refunds, transfers, webhooks, jobs, and retryable actions |
| Dual control | Large transfers, changing payout accounts, publishing critical information |
| Rate limit/quota | Sending notifications, exports, batches, payment attempts, or automatable actions |
| Audit | All financial changes, access rights, and high-impact decisions |
| Reconciliation | Transactions with external providers or accounting systems |
| Alert/kill switch | Fraud indicators, accidental bulk sends, or state discrepancies |

### 9.1. Verifying data at every step

Validation at the start of a workflow does not guarantee data remains valid at execution time. Prices, permissions, limits, states, or object relationships can change while awaiting approval or during asynchronous processing.

For sensitive actions, re-verify critical conditions right before side effects. If an approved payload changed, the request may need to return to review. If permissions were revoked while waiting, the worker must follow the defined validity policy.

### 9.2. Service-to-service authorization

Workflows often transition from a user request to a service account or worker. Preserve information on who initiated and which service executes:

- Original user or actor is recorded in audit metadata.
- Service identity only holds permissions needed for its task.
- Tenant context is passed over a trusted channel.
- Consumers verify events originate from a valid producer.
- Do not use system-wide admin credentials for every worker.

If a worker performs an action on behalf of a user, define whether policy is evaluated at enqueue time, execution time, or both. For financial or high-entitlement actions, conditions that can change typically need re-checking before performing side effects.

## 10. Designing error handling and recovery

High-impact workflows need clearly defined states when one step succeeds but the next fails. You cannot assume an entire multi-service chain commits or rolls back like a single database transaction.

Common strategies:

- **Database transaction:** keep related internal changes in the same transaction.
- **Transactional outbox:** write events to emit in the same transaction as data changes, then a publisher dispatches events.
- **Inbox/deduplication:** record processed events to prevent duplicate callbacks or messages.
- **Saga/compensation:** define compensating actions when a distributed step fails.
- **Reconciliation:** compare internal state with providers or accounting systems to detect discrepancies.
- **Manual review:** transition to a pending human-handling state when the outcome is indeterminate or exceeds risk thresholds.

For example, a payment provider captured funds, but the internal service timed out before recording it. Do not automatically create a new payment or immediately tell the customer the payment failed. The system must look up the operation by reference code, reconcile state, and complete or compensate per procedure.

For content publishing or notification workflows, rollback capability is limited. You can unpublish, issue corrections, or send retractions, but you cannot guarantee everyone who saw the old content will forget it. Therefore, pre-publication review steps and early-stop capabilities are especially critical.

## 11. Testing high-impact workflows

Testing must follow business sequences and failure variants, not just check the status code of the first endpoint.

### 11.1. Testing valid and rejected flows

For each workflow, include:

- Actor with proper permissions, proper object scope, and valid state.
- Actor lacking function permission.
- Actor with function permission but lacking permission on the object.
- Different tenant or out-of-scope nested objects.
- Added sensitive fields or altered financial values.
- Out-of-order state transitions.
- Self-approval by the creator when policy prohibits it.
- Callbacks without valid signatures or with mismatched correlation.

### 11.2. Testing retries, concurrency, and failures

Test:

- Sending the same request multiple times with the same idempotency key.
- Using the same key with a different payload.
- Sending duplicate callbacks or messages.
- Sending two concurrent requests when a limit is nearly exhausted.
- Timeout after the provider has executed the side effect.
- Worker crashing after writing data but before acknowledging the message.
- Dependency unavailable or returning an indeterminate result.
- Revoking or changing permissions while a job is queued.

Results must ensure no duplicate payments/refunds, no exceeded limits, no bypassed approvals, and no undetected internal data discrepancies.

### 11.3. Testing reputational impact

For publishing or notification workflows, test:

- User without publish permission but with draft permission.
- Content modified after approval.
- Audience containing recipients outside the tenant.
- Templates rendering sensitive data or wrong recipients.
- Bulk send paused mid-way.
- Published content needing unpublishing or correction.
- An employee self-approving content they created when policy requires an independent approver.

### 11.4. End-to-end testing and evidence

End-to-end tests should verify final state, ledger/audit events, notifications, jobs, and data in dependent systems. Seeing an API return 200 or 202 alone does not prove the workflow completed correctly.

Retain request IDs, operation IDs, trace IDs, before/after states, and audit events in test environments. Test data should not use real credentials or real personal information.

## 12. Workflow-level monitoring and alerting

Endpoint-level logs are useful, but insufficient to understand a business process spanning multiple services. Attach an operation ID or workflow ID across requests, events, jobs, and callbacks.

Signals to monitor:

- Volume of payments, refunds, transfers, or adjustments by tenant and time.
- Rate of rejected actions, limit breaches, or escalations to manual review.
- Count of duplicate callbacks, invalid signatures, or correlation mismatches.
- Rate of mismatched payments/refunds during reconciliation.
- Frequency of changes to payout accounts, roles, or recovery details.
- Volume of published, unpublished, or post-publish edited content.
- Recipient count, send rate, and error rate of notification campaigns.
- Jobs running too long, retrying repeatedly, or stuck in intermediate states.

Audits must record actor, action, object, tenant, timestamp, outcome, and reason per data policy. Do not log tokens, secrets, full card details, or entire sensitive payloads. Metric labels should use endpoint templates, actions, and risk categories rather than arbitrary high-cardinality IDs.

For critical workflows, alert on anomalies relative to baselines and business thresholds. For example, a sudden spike in refunds, multiple payout account changes, notification volume exceeding expectations, or a service account calling functions outside its normal scope.

## 13. Example: mapping a payout account change workflow

Suppose an organization allows merchants to change the bank account receiving settlements. This workflow has direct financial impact and can be exploited to divert funds to an attacker's account.

| Step | Action | Required controls |
|---|---|---|
| 1 | Merchant requests account change | Strong authentication, function permission, and tenant/object scope |
| 2 | Enter new account details | Validation, normalization, and format checks |
| 3 | Verify account control | Verification process independent of client-sent data |
| 4 | Submit approval request | Separation between creator and approver when policy requires |
| 5 | Authorized person approves | Approval bound to specific payload/version |
| 6 | Update settlement details | Transaction, audit, and concurrency control |
| 7 | Sync with provider | Least-privilege service identity, idempotency, and correlation ID |
| 8 | Notify and monitor | Send alerts via registered channels, monitor abnormal changes |

Key tests:

- Users not belonging to the merchant cannot initiate changes.
- Employees without permission cannot approve.
- Creators cannot self-approve if policy prohibits it.
- Changing the payload after approval invalidates the approval.
- Retries do not update the provider multiple times.
- Forged callbacks or another merchant's callbacks are rejected.
- If the provider updates successfully but the internal system fails, reconciliation can restore state.

This example shows that a critical workflow often needs multiple layers of defense. Merely checking login or validating bank account number format is not enough to ensure money reaches the right recipient.

## 14. Pre-release workflow identification checklist

- [ ] Inventoried workflows from endpoints, events, jobs, webhooks, and internal tools.
- [ ] Each workflow has a business owner and technical owner.
- [ ] Identified triggers, actors, tenants, objects, data, and side effects.
- [ ] Classified financial, reputational, entitlement, privacy, and legal impacts.
- [ ] Assessed scale, repeatability, blast radius, and reversibility.
- [ ] Diagrammed the flow from request to events, workers, providers, and final outcome.
- [ ] Trust boundaries and trusted data sources are clearly marked.
- [ ] State transitions and allowed conditions per action are defined.
- [ ] Financial values and entitlements are calculated/verified server-side.
- [ ] Function, object, tenant, and field authorization are enforced at the right steps.
- [ ] Workflows with side effects support idempotency, safe retries, and deduplication.
- [ ] High-risk operations have appropriate approvals, dual control, or thresholds.
- [ ] Compensation, reconciliation, or manual review plans exist for failures.
- [ ] Workflow-level auditing, operation IDs, metrics, and alerts are defined.
- [ ] End-to-end tests cover valid flows, missing permissions, replay, concurrency, and dependency failures.
- [ ] Public or notification workflows have previews, approvals, audience limits, and stop/correction capabilities.

Identifying workflows with financial or reputational impact is the foundational step to placing security controls in the right spots. When a team sees the entire chain from trigger to side effects and final consequences, they can prioritize authorization, approvals, idempotency, auditing, reconciliation, and recovery capabilities according to real business risk.
