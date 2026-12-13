# Regional rule variation

## 1. How do business rules vary by region?

**Regional rule variation** is the requirement for the same business operation to apply different sets of conditions depending on market scope, business entity, service delivery location, or other defined factors. In the **Compliance** chapter, the challenge is not merely supporting multiple configuration sets, but proving the system selects the right rule set and prevents users from switching themselves into a laxer one.

For example, a product may set different order-cancellation deadlines and refund-approval thresholds across markets. If the server selects rules from a client-supplied `X-Region` header, a user could change the header to gain a higher limit, skip approval, or reopen an expired action.

In business logic security, you must protect all of the following simultaneously:

- **Correctness of applicability scope:** decisions rely on trusted business context.
- **Correctness of rules:** use confirmed versions, timestamps, and combination rules.
- **Enforcement consistency:** APIs, workers, admin tools, and retry paths apply the exact matching decision.
- **Cross-regional invariants:** object-level authorization, monetary limits, state transitions, and deduplication still hold.

This lesson uses two hypothetical markets, `MKT-A` and `MKT-B`. All deadlines, monetary thresholds, and policy codes are **illustrative commercial policies of a product**, not descriptions of any country's laws. When implementing external requirements, organizations must confirm the source, version, scope, and interpretation before translating them into technical rules.

## 2. Distinguishing market, governing jurisdiction, and infrastructure region

A single `region` field rarely captures the full context required:

| Concept | Role | What must not be inferred automatically |
| --- | --- | --- |
| Business market | Market or sales channel where the transaction was established | Does not necessarily match where the user is currently accessing from |
| Merchant entity | Legal entity or selling unit responsible for the transaction | Must not change merely through language selection |
| Customer jurisdiction context | Customer details relevant to rule applicability | Cannot be determined reliably from IP alone |
| Delivery/service location | Where goods are delivered or services rendered per verified data | Does not always govern every rule of the transaction |
| Deployment region | Region where servers, databases, or workers run | Does not determine cancellation rights or refund approval limits |
| Locale | Language, date formatting, or number display | Not grounds for granting additional business permissions |
| Currency | Transaction currency unit | Insufficient to identify the market or applicable requirement set |

An order may be sold by one merchant entity, delivered elsewhere, and processed in a third server cluster. Business owners are responsible for defining which factors govern each rule group; engineering should not invent a universal precedence order for every situation.

### 2.1. Classifying data trustworthiness

Server-persisted context from order creation, configured merchant accounts, and verified information belong to a different trust class than query parameters, cookies, locales, or newly typed client addresses. Client data may be an input requiring verification, but never becomes the conclusion on applicability scope by itself.

For example, a client sends:

```http
POST /orders/O-731/refunds
X-Region: MKT-A
Accept-Language: vi-VN

{"amount": 1200000, "currency": "VND"}
```

If order `O-731` has verified context belonging to `MKT-B`, that header must not make the server switch to `MKT-A` policy. The server must still authenticate the actor, verify authorization on the order, and use stored transaction monetary data.

### 2.2. Context must preserve change history

A useful snapshot might include `merchant_entity_id`, `sales_market`, necessary location fields, product type, currency, contract milestones, and verification evidence references. Also store `context_version` and the provenance of critical attributes.

Not all attributes are permanently immutable. When delivery destination or merchant entity changes are permitted, enforce authentication, authorization, state checks, and re-evaluation of affected rules. Never silently overwrite context so an older order inherits a newer policy merely because a user edited their current profile.

## 3. Separating shared invariants from market-specific conditions

Suppose the product allows canceling paid but undelivered orders and refunding via an identified intent. The illustrative policy is:

| Attribute | `MKT-A` | `MKT-B` |
| --- | --- | --- |
| Cancellation intake window from `paid_at` | 60 minutes | 30 minutes |
| Refund threshold requiring independent manager approval | Above 2,000,000 VND | Above 1,000,000 VND |
| Supported currency in example | VND | VND |
| Order states eligible for cancellation | Paid, undelivered, uncanceled | Paid, undelivered, uncanceled |

Both markets intentionally use VND: currency is not a key to infer market. The time rule here uses elapsed duration with condition `request_received_at < paid_at + cancellation_duration`; a request arriving at the exact end boundary already falls outside this illustrative policy's window.

For a 1,200,000 VND refund, `MKT-A` does not require manager approval under this threshold, whereas `MKT-B` does. Regardless of location, these invariants cannot be skipped:

1. The actor holds authorization on the exact order, payment, and relevant tenant.
2. Amount comes from server sources, has a valid currency, and stays within refundable funds.
3. Business state permits the operation; callers cannot jump straight to the final step to bypass conditions.
4. Mandatory approval, if required, comes from an authorized person and binds to the exact payload/version.
5. The same intent does not create two refunds across retries, route changes, or worker restarts.
6. Unknown outcomes after timeouts are reconciled rather than treated as terminal failures to open competing refunds.

“No threshold-based manager approval required” does not mean no authorization or no monetary limit checks. Regional policy governs only the conditions within its scope.

## 4. Determining the applicable rule set

### 4.1. Resolve from business context, not network route

The resolver should accept a server-identified object, operation type, and versioned context. Outputs must state which policy applied, why, and what data if any is missing.

```text
Object + operation type + verified context
  -> scope-determining criteria
  -> applicable policy set and version
  -> decision and supplemental obligations
```

A request load-balanced to another cluster must not alter the order's market. If a shared policy-resolution service exists, protect both its API and its inputs; never let a downstream worker override the conclusion using an unverified header.

### 4.2. Do not mechanically apply a “strictest rule always wins” heuristic

Some conditions are limits, some are customer entitlements, and some are mandatory obligations. Shorter windows or more denials do not automatically ensure compliance. A policy may require offering a broader entitlement rather than tighter restrictions.

When multiple rule sets intersect, define a confirmed combination method: which rule governs which aspect, what precedence applies, and how conflicts are resolved. Never use `min(window)` or `max(approval_level)` as a default answer for all differences.

For instance, internal approval thresholds and cancellation eligibility criteria may be two separate decisions. An accepted cancellation entitlement does not remove internal refund execution controls; conversely, internal approval workflows must not erase the timestamp proving the customer submitted a valid request on time.

### 4.3. Missing or conflicting data must have explicit states

| Situation | Appropriate design behavior |
| --- | --- |
| Valid, consistent context and policy | Evaluate per resolved rule set |
| Client self-declares a market different from the order | Do not change scope based on self-declared data; log mismatch if needed |
| Required attribute missing to resolve policy | Transition to a clarification-needed state; do not fall back to a laxer default |
| Multiple policies conflict with no combination rule | Route to accountable review; never pick by arbitrary config order |
| Policy service unavailable | Use design-approved snapshot/cache or defer sensitive steps; never auto-relax conditions |

When deferring, store the request and trusted receipt timestamp, return a clear status, and set an internal SLA. Blocking an unready side effect does not mean dropping the request or pretending the customer never submitted it. Review branches must have accountable owners and completion paths.

## 5. Policy versions and applicable timestamps

### 5.1. Distinguish policy selection time from condition evaluation time

A decision often involves multiple milestones:

- `contract_at`: time the transaction formed per product definition.
- `paid_at`: trusted payment timestamp used for the cancellation window in this example.
- `request_received_at`: time the server received a valid request.
- `decision_at`: time the system rendered the decision.
- `execution_at`: time a worker executed or dispatched externally.

In the example, commercial policy may be selected based on the order's transaction milestone, whereas cancellation window eligibility compares `request_received_at` against `paid_at`. If a queue lags by ten minutes, evaluating against worker execution time instead of receipt time yields a different answer even though the customer submitted on time.

Do not assume every rule freezes at order creation. Nor assume every rule uses the latest version active when a worker runs. Define the time basis per requirement group, including transition rules for pending commands when urgent changes take effect immediately.

Persist the policy version or digest actually evaluated, context version, necessary input fields, and decision rationale. Preserve the ability to reproduce historical decisions using that exact version rather than merely reading current config.

### 5.2. Policy changes require transition rules

Suppose the `MKT-B` approval threshold changes while created refunds await execution. Design must answer:

- Which requests retain the old decision, and which require re-evaluation?
- Are old approvals still valid against payloads and new decision versions?
- How are committed yet unsent outbox items handled?
- Can an `UNKNOWN` refund possibly already sent be modified?

If re-evaluation is required, create a clear transition trail while keeping the operation link stable. Never turn a policy update into a new refund command. When the provider may already have executed, prioritize outcome verification; never dispatch a replacement command under the new rule set while the old outcome remains unknown.

### 5.3. Durations, local calendar days, and currencies

“Within 24 hours” and “by end of next business day” are two different rules. Local-calendar rules require configured timezones, business calendars if applicable, and ambiguity handling (e.g., DST). Never substitute a fixed UTC offset or blindly multiply days by 24 hours for all cases.

For the example's elapsed durations, store canonical timestamps and use a controlled server clock. Client-supplied timestamps must not replace receipt time. If users are permitted to submit supplemental timing evidence, that must be a separate verification workflow.

Monetary thresholds must specify currency and unit. Never compare VND minor units directly against numbers from another currency. If a product converts currencies for threshold evaluation, define the rate source, valuation timestamp, rounding mode, and data version; if information is incomplete, never assume two figures are equivalent.

## 6. Consistent enforcement architecture

### 6.1. Separate policy decisions from execution authority

A policy engine may return:

| Outcome | Meaning in illustrative design |
| --- | --- |
| `ALLOW` | Regional conditions satisfied within evaluation scope |
| `NEEDS_APPROVAL` | Appropriate approval required before accepting execution command |
| `DENY` | Confirmed conditions forbid this operation |
| `REVIEW` | Missing data, conflicting policies, or insufficient grounds to decide automatically |

An `ALLOW` from regional rules does not grant object access permission. Execute business actions only after authorization, state, budget, approvals, and global preconditions all pass. Workflow processing state must also remain distinct from policy outcome: a request awaiting approval is not an executed refund.

### 6.2. Controlling transaction boundaries

An execution flow can be structured as:

1. Authenticate actor and enforce tenant isolation; resolve object and check object-level authorization.
2. Determine versioned business context and applicable policy set. Policy snapshots may be prepared before the transaction to avoid network calls while holding locks.
3. Inside a short transaction, lock or version-check the order/payment. If data changed relative to the snapshot used for resolution, abort the stale decision and re-evaluate.
4. Compute monetary amounts server-side, check state, evaluate policies, verify required approvals, and process the request key.
5. Persist the decision alongside version and receipt timestamp. If conditions are not yet met, write an appropriate pending state. When accepting the refund execution command, reserve funds atomically and write the outbox in the same transaction.
6. Workers execute stored commands, call the provider outside the database transaction, and apply outcomes with deduplication.

New-version activation policies must align with the defined time basis. If a mandatory change affects new decisions, use strong version checks or activation milestones prior to commit rather than assuming caches across all instances update simultaneously.

Never hold a database transaction open across a provider call assuming a rollback cancels external refunds. After network errors or process crashes, recover using stored operations, provider identifiers, and reconciliation.

### 6.3. Decisions may reroute; business intents must stay stable

API idempotency keys need clear scope—such as tenant, principal, operation type, and request key. Fingerprints must bind to the object and meaningful fields. If a client reuses a key while changing the payload, detect the conflict instead of mutating the old operation.

Never use a client-selected region to partition deduplication namespaces in a way that lets the same intent recreate elsewhere. Changing `X-Region`, locale, or ingress endpoint must not become a way to spawn a second independent refund.

When calling providers, persist stable keys, accounts, environments, and required transaction identifiers. If a key is only deduplicated by the provider within one account, failing over to another account or provider after a timeout can create a new refund. Infrastructure rerouting does not widen a key's protection scope.

Monetary limits must also have a consistent decision authority per payment. If two regions maintain separate counters for the same capture, both could see sufficient balance and over-refund. Design an explicit authority or synchronization mechanism protecting the invariant; a lagged replica is insufficient to allocate budget independently.

## 7. Example configuration and policy governance

The YAML below only illustrates the structure of a hypothetical commercial rule set. It is not lesson metadata or a specification of real legal obligations.

```yaml
policy_id: cancellation-refund-demo
version: demo-v3
policy_kind: COMMERCIAL_DEMO
selection_basis: order_contract_time
unknown_context_action: REVIEW
markets:
  MKT-A:
    currency: VND
    cancellation:
      duration_seconds: 3600
      evaluation_time: server_request_received_at
      end_boundary: EXCLUSIVE
    refund:
      independent_approval_if_amount_greater_than_minor: 2000000
  MKT-B:
    currency: VND
    cancellation:
      duration_seconds: 1800
      evaluation_time: server_request_received_at
      end_boundary: EXCLUSIVE
    refund:
      independent_approval_if_amount_greater_than_minor: 1000000
```

This configuration holds only market-specific conditions. Authorization, state machines, budgets, and deduplication remain part of shared controls. Never infer that an attribute absent from this YAML means the corresponding control is disabled.

Policies must be governed as changes capable of impacting money and user rights:

- Validate schemas, types, supported markets, negative values, currencies, and mandatory fields.
- Detect overlapping effective windows, missing versions, or unmapped gaps.
- Conduct business and technical reviews per accountability; record proposer, approver, and change rationale.
- Link source requirements, scope, and relevant test suites; retain history of published versions.
- Control permissions to edit, activate, and roll back; monitor policy digests across running instances.

Signatures or hashes on policy bundles verify integrity within their design, but do not prove policy content was interpreted correctly. A validly signed wrong configuration still causes business errors.

## 8. Pseudocode evaluating part of regional conditions

The Java snippet below illustrates only the cancellation-window and approval-threshold evaluator for the example. Context, amount, and timestamps are prepared by the server from trusted data. Classes and methods are pseudocode, not a complete implementation.

```java
RegionalDecision evaluateRegionalConditions(
        PolicySnapshot policy,
        VerifiedOrderContext context,
        Money serverRefundAmount,
        Instant serverReceivedAt) {

    if (!context.isComplete() || !policy.matches(context)) {
        return RegionalDecision.review("CONTEXT_UNRESOLVED");
    }

    MarketRule rule = policy.ruleFor(context.salesMarket());
    if (rule == null || !rule.currency().equals(serverRefundAmount.currency())) {
        return RegionalDecision.review("RULE_OR_CURRENCY_UNSUPPORTED");
    }

    if (context.paidAt() == null || serverReceivedAt.isBefore(context.paidAt())) {
        return RegionalDecision.review("TIME_EVIDENCE_INCONSISTENT");
    }

    Instant deadline = context.paidAt().plus(rule.cancellationDuration());
    if (!serverReceivedAt.isBefore(deadline)) {
        return RegionalDecision.deny("CANCELLATION_WINDOW_CLOSED");
    }

    if (serverRefundAmount.minorUnits() > rule.approvalThresholdMinor()) {
        return RegionalDecision.needsIndependentApproval(policy.version());
    }

    return RegionalDecision.allow(policy.version());
}
```

The caller path must still verify positive amounts, refund budgets, object-level authorization, order state, and approval validity. When the result is `NEEDS_APPROVAL`, a client passing `approved=true` does not satisfy the obligation; the server must verify a server-managed approval record, approver, and matching payload/version.

This function serves a simple illustrative cancellation-window policy. Products with exceptions or complex rule sets need appropriate resolvers and decision models; never treat the `DENY` branch here as a universal answer for every cancellation request.

## 9. Common rule-bypass vectors

### 9.1. Selecting region from display attributes

If the backend uses locale, UI domain, or cookies to pick approval thresholds, an actor can switch UI views and resubmit. The right control resolves policies from the business object and verified data; display attributes serve presentation only within permitted scope.

### 9.2. Editing profile to switch rules on old orders

A user updates their account address right before requesting a refund. If the system reads the current address and ignores the order snapshot, the transaction may get evaluated under a different policy. Separate current contact info from effective transaction context, and route any context updates through proper verification.

### 9.3. Calling paths with stale or bypassed policies

The primary API may enforce the new policy while a legacy endpoint, support script, or reconciliation worker still embeds old constants. Attackers or uninformed operators can hit that path. Inventory all places producing the same effect and ensure they enforce valid, properly versioned, properly scoped decisions.

Sharing a library is insufficient if one path passes `skipRegionalChecks=true` or supplies a hardcoded default market. Exceptions must be defined, authorized, and verified separately.

### 9.4. Switching regions to evade deduplication

An operation sent to cluster A times out, then the request is sent to cluster B. If B cannot find the operation because data is partitioned by ingress region, it might create a new refund. Map requests to the object's authority or use an appropriate consistency mechanism; never treat “not found in local replica” as proof an operation does not exist.

Never fail over to another provider/account to retry an unknown monetary outcome simply because another region's provider is healthy. Resolve the status of the already-sent intent first.

### 9.5. Using policy to bypass shared controls

An implementation might write `if (region == MKT_A) allowRefund()` and skip all state guards, authorization, and monetary limits. Regional branches must return conditions or obligations within their scope; the final command handler still enforces shared invariants.

Similarly, regional approval does not authorize an approver to act on another tenant, nor legitimize refunds exceeding remaining funds. Every condition serves its own purpose and must be checked at the right enforcement point.

## 10. Boundary, abuse, and configuration-change testing

### 10.1. Minimal test matrix

| Test group | Scenario | What must be proven |
| --- | --- | --- |
| Anti-region-spoofing | Order belongs to `MKT-B`; client sends `MKT-A` header/locale | Policy still resolves from order context; 1,200,000 VND still requires approval |
| Object-level authorization | Actor knows another tenant's order ID | Cannot change context, create refund, or read out-of-scope data |
| Time boundary | Submit just before, exactly at, and just after deadline | Matches published boundary convention; uses trusted receipt timestamp |
| Slow queue | Request received in time; worker runs after deadline | Does not shift evaluation milestone to worker execution time; other state preconditions still checked |
| Amount boundary | Amount equal to threshold and one minor unit above | `>` condition applies accurately; no numeric-type or rounding errors |
| Alternate currency | Order or refund uses unconfigured currency | Does not blindly compare against VND thresholds; routes per design |
| Missing context | Insufficient data or unresolved policy | Never defaults to laxer rule; request held for clarification |
| Profile change | Edit account address then request refund on old order | Does not silently swap order's policy to current profile |
| Concurrent context race | Context version changes between resolve and commit | Stale-snapshot decision cannot commit as valid |
| Policy change | Pending-approval request crosses new activation milestone | Applies transition rules properly, preserves history, and checks related approvals |
| Cross-cluster retry | Resend same operation after timeout and reroute | No second independent refund; unknown item still reconciled |
| Admin and batch paths | Perform same operation via non-primary tools | Same invariants enforced; exceptions have clear scope and authz |
| Duplicate / out-of-order events | Provider sends duplicate outcomes or late pending | Never double-posts or reopens completed operations |
| Policy service outage | Lost connectivity or cache missing versions | Fallback behaves per design; never relaxes rules or drops requests |

Use controllable clocks for time tests. Use barriers or explicit synchronization for concurrency tests. Transaction, reservation, and constraint tests need evidence against an appropriate database; duplicate-refund tests must inspect both provider/fake-provider ledgers and internal data.

Never assert only HTTP codes. For blocked requests, confirm zero disallowed refunds or outbox entries. For requests under review, confirm intent and receipt time were saved without executing unready side effects.

### 10.2. Properties to hold across datasets

Beyond individual examples, test properties such as:

- Given the same canonical context and policy version, changing locale or infrastructure route does not change the business decision.
- All markets preserve object-level authorization, monetary limits, and deduplication.
- Redelivering the same operation still yields at most one permitted effect.
- Missing required data never fabricates an ungrounded `ALLOW` decision.
- Any persisted decision can be reproduced from its corresponding policy, context, and input snapshot.

Never use “newer policy is always stricter than older policy” as a universal rule. Valid policies may expand entitlements or alter evaluation criteria; inspect diffs against specific objectives and change sources.

### 10.3. Evaluating changes without double side effects

Before activation, run a representative dataset through old and new policies to see which decisions change. If using shadow evaluation, the shadow branch must only compute decisions—never issue refunds, trigger shipments, or send business notifications like the primary flow.

Analyze diffs by market, operation type, currency, timestamp, and reason. Every diff must have an expected explanation or be triaged as an issue. A high match rate does not by itself prove correctness if the differences land in high-risk cohorts.

## 11. Compliance evidence and decision explainability

A decision record should link at least:

| Info group | Contents to store or reference |
| --- | --- |
| Object and identity | Operation, order/payment, actor, tenant; never trust unresolved client-declared IDs |
| Applicable context | Market, merchant entity, necessary attributes, context version, and verification source |
| Policy | Policy ID/version/digest, selection basis, and relevant rules |
| Timing | Transaction, payment, receipt, decision, and execution milestones needed for reproduction |
| Conditions | Server-side amount/currency, state, approvals, or unresolved obligations |
| Outcome | `ALLOW`, `DENY`, `NEEDS_APPROVAL`, or `REVIEW`, with reason code and limitations |
| Effect | Outbox, provider reference, monetary state, reconciliation and recovery history |

Explainable example: “Operation R-92 belongs to an order with `MKT-B` context version 4; policy `demo-v3` requires manager approval because 1,200,000 VND exceeds 1,000,000 VND; request arrived within the cancellation window; no valid approval exists yet so no refund command was dispatched.” That conclusion is far more specific than a log saying `region=B, rejected` and cleanly separates timing preconditions from the missing approval obligation.

If a policy stems from external requirements, mapping records must connect the confirmed source to objectives, technical rules, tests, and operational evidence. A reason code or config existing does not by itself prove the product satisfies the full requirement.

Minimize logged data to what explainability needs. Store references to protected context rather than copying addresses, identity documents, or payment details into every event. Enforce access control, protect history, and apply retention periods aligned with confirmed data policies; never assume one retention period fits every market.

When assessing a period, record deployment scope, service versions, policy digests, and data coverage windows. Test results from one cluster do not prove another cluster ran the same policy; an end-of-period config snapshot cannot describe every version active throughout the period.

## 12. Operations, discrepancy handling, and hands-on exercise

### 12.1. Operating policies as part of the business system

Monitor decision counts by market and reason code, `REVIEW` rates, request-resolution latency, instances running mismatched digests, unknown-outcome operations, and reconciliation discrepancies. Sudden shifts may indicate misconfiguration, broken data sources, or abuse; analyze evidence rather than concluding from a single metric.

If a flawed policy is discovered, remediation must determine:

1. Affected versions, time windows, markets, and entry points.
2. Operations accepted, denied, awaiting approval, or awaiting clarification under that version.
3. Actual effects that occurred in the database and external systems.
4. Which requests require re-evaluation or remediation while keeping operation IDs stable.
5. Evidence and accountable owner for transition decisions.

Policy rollback does not undo already-executed refunds, restore wrongly denied entitlements, or prove in-flight operations stopped. Remediation must follow actual state, maintain deduplication, and include reconciliation.

Clearly assign accountability for confirming policy content, implementing enforcement, and operating exception branches. Permission to edit policies, approve refunds, and execute business actions must be scoped and governed rather than bundled into an all-powerful role by default.

### 12.2. Self-contained hands-on exercise

Suppose an order belonging to `MKT-B` was paid at 10:00 UTC. The server receives a cancellation and 1,200,000 VND refund request at 10:25 UTC; the worker processes it only at 10:35 UTC. The client sends header `X-Region: MKT-A`. The order is undelivered, the actor is authorized, refundable balance is sufficient, and no manager approval exists yet.

Under the lesson's illustrative policy:

- Use the order's `MKT-B` context and retain the appropriate policy version; the header does not change scope.
- Evaluate the window using receipt time 10:25, so the 30-minute condition still holds.
- 1,200,000 VND exceeds the `MKT-B` threshold, so the request requires independent approval before execution.
- Do not dispatch the refund while approval remains incomplete; preserve the request and saved timestamps.
- If the client resends the same intent at 10:45, return the progress of the original operation per the idempotency contract; do not create a new intent or replace the original receipt timestamp.

Add these variants: first request arrives at exactly 10:30; amount equals 1,000,000 VND; context version is missing; order gets delivered before execution acceptance; policy changes while awaiting approval; provider refunds then times out and the request reroutes to another cluster. For each case, specify the policy outcome, workflow state, and permitted side effects.

The exercise is complete when you can demonstrate the region-resolution source, applicable versions and timestamps, shared invariants, missing-data paths, cross-route deduplication, and decision-explanation evidence. All exceptions or unknowns must surface explicitly in outcomes rather than being masked behind a default configuration.
