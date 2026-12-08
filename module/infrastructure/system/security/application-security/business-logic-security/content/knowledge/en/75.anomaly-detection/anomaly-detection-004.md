# Anomalous location pattern — Unusual location patterns

## 1. Objectives and scope

An account just used the application over a network in region A, and a few minutes later sends a sensitive request from a network point very far away. This may be a sign of account takeover, yet it can also come from a VPN, corporate network, mobile roaming, or inaccurate IP geolocation data.

An **anomalous location pattern** is a location or location-change pattern that deviates from the expected context of a subject and action. The goal of detection is to produce explainable risk evidence and then choose an appropriate response. A location signal alone does not prove identity, object-level authorization, or fraud.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, in the **Anomaly Detection** chapter. It connects location analysis with business invariants, state machines, object-level authorization, transactions, idempotency, and testing logic abuse scenarios.

After this lesson, you should be able to:

- Distinguish the estimated location of a network endpoint from a user's physical location.
- Design events and baselines with clear provenance, timing, freshness, and quality levels.
- Understand patterns such as impossible travel, sudden region changes, and distributed active sessions.
- Bind verification or review decisions to the specific action and object version.
- Prevent location signals from being used to bypass limits, alter authorization scope, or poison baselines.

Locations, distances, and decisions in this lesson are design examples. No single fixed distance or speed threshold fits every product.

## 2. Which location is being observed?

### 2.1. Data sources and limitations

| Source | What can be observed | Boundaries to maintain |
| --- | --- | --- |
| IP address at trusted network edge | Network source point received by the system per deployment architecture | May be a VPN, proxy, NAT, or corporate network |
| IP geolocation data | Estimated region/country/coordinates associated with an IP | Not implicitly the coordinates of the person holding the device |
| Client-reported device location | A measurement or assertion from the device, if supplied | May be missing, stale, wrong, or spoofed; self-reported accuracy is not a guarantee |
| Timezone, language, locale | Client settings | Easily changed; does not prove physical location |
| Shipping/billing address | Address serving a business workflow | May differ from where the user is located |
| Profile/account country | Attribute declared or verified under a separate process | Does not indicate where the user is currently accessing from |

Do not merge sources into a single `location` field that loses provenance. Comparing IP coordinates from one event against device location from the next as though they have equal accuracy easily creates false alerts.

Missing location data should be represented as `UNKNOWN` or a corresponding quality status. Never convert missing coordinates to `(0, 0)`, because `(0, 0)` is a valid geographic coordinate and will generate bogus distances.

### 2.2. Trust boundaries for IPs and headers

If the application sits behind a reverse proxy or load balancer, the source IP used for analysis must be extracted according to the trusted proxy configuration. Clients can send their own `X-Forwarded-For` or similar headers; accepting that header unconditionally allows attackers to choose their own location input.

Define which proxies are trusted, how proxies overwrite or append headers, and how to parse the hop chain to match the actual topology. No single "first element" or "last element" rule fits every architecture. Direct paths that bypass the proxy must also be handled under the same trust boundary.

Even when extracted accurately, an IP address remains only a network source. It does not become proof that the user is physically in a given city. ASN or network-type data can add context, but datacenter networks or VPNs do not automatically mean fraud.

## 3. Events and baselines require sufficient context

### 3.1. Minimum observation model

```text
LocationObservation
  eventId
  tenantId
  subjectId
  sessionReference
  deviceReference
  operationId
  eventType
  occurredAt
  ingestedAt
  networkSourceReference
  locationSource
  geoDatasetVersion
  countryOrRegionCode
  estimatedCoordinates
  uncertaintyMetadata
  qualityStatus
  verificationContext
```

Fields without data must explicitly represent unknown status. `uncertaintyMetadata` should preserve the meaning provided by its source; do not invent an exact probability or radius if the source has no basis for it.

`occurredAt` used to compare activity must come from a trusted server-side event or an appropriately verified source. Client-asserted timestamps are insufficient to prove ordering. `ingestedAt` indicates collection lag and does not replace when the event was actually observed.

Do not store raw session tokens in analytics data. Use appropriate references and protect read access. For principals representing a team, shared account, or distributed service, the assumption that "all events belong to one moving person" may be false. Scope baselines to match the actual identity model.

### 3.2. Selecting reference activity

A useful baseline may consider network region history, verified devices/sessions, and related actions. However, the most recent observation is not automatically the most trustworthy reference.

For example, if a suspicious login in region B has not yet been verified, do not immediately adopt B as a new normal location and use it to evaluate a payout account change right afterward.

Separate:

- Observation history: what the system saw.
- Trusted baseline history: what met the criteria to update the baseline.
- Decision history: how the system allowed, challenged, held, or denied.

New users or those with sparse history need a missing-baseline status rather than being automatically labeled anomalous or safe. Device and action context can guide verification steps, but do not fabricate nonexistent history.

Every baseline query must preserve tenant and subject boundaries. Do not merge two accounts simply because they share an email, IP, or address if the system lacks a trusted identity relationship.

## 4. Detecting impossible travel patterns

### 4.1. Distance and time

A common heuristic compares the estimated distance between two observations against the elapsed time between them. The name "impossible travel" describes a suspicious signal; the result does not prove a human actually traveled that way.

With latitude and longitude in radians, the Haversine formula can approximate great-circle distance on a spherical Earth model:

```text
a = sin²((lat2 - lat1) / 2)
    + cos(lat1) × cos(lat2) × sin²((lon2 - lon1) / 2)

d = 2 × R × atan2(sqrt(a), sqrt(1 - a))

v_estimated = d / deltaTimeHours
```

`R` can be approximated as 6,371 km for illustrative calculations. This distance is not actual route length and does not make input coordinates more accurate.

A Java function computing distance only:

```java
static double haversineKm(double lat1, double lon1, double lat2, double lon2) {
    requireCoordinate(lat1, lon1);
    requireCoordinate(lat2, lon2);

    double phi1 = Math.toRadians(lat1);
    double phi2 = Math.toRadians(lat2);
    double deltaPhi = Math.toRadians(lat2 - lat1);
    double deltaLambda = Math.toRadians(lon2 - lon1);
    double sinHalfPhi = Math.sin(deltaPhi / 2.0);
    double sinHalfLambda = Math.sin(deltaLambda / 2.0);

    double a = sinHalfPhi * sinHalfPhi
        + Math.cos(phi1) * Math.cos(phi2) * sinHalfLambda * sinHalfLambda;
    a = Math.max(0.0, Math.min(1.0, a));
    return 2.0 * 6371.0 * Math.atan2(Math.sqrt(a), Math.sqrt(1.0 - a));
}

static void requireCoordinate(double latitude, double longitude) {
    if (!Double.isFinite(latitude) || !Double.isFinite(longitude)
        || latitude < -90.0 || latitude > 90.0
        || longitude < -180.0 || longitude > 180.0) {
        throw new IllegalArgumentException("Invalid coordinates");
    }
}
```

The function does not accept `null`; missing data must be handled beforehand in the observation model. Nor does the function decide whether to block or grant access. Clamping `a` to `[0, 1]` handles floating-point rounding error, not corrupted coordinates.

### 4.2. Accounting for uncertainty and event ordering

If the source provides meaningful uncertainty radii, a heuristic can use:

```text
d_adjusted = max(0, d - radius1 - radius2)
v_adjusted = d_adjusted / deltaTimeHours
```

For example, suppose two estimated points are 6,000 km apart, with radii of 100 and 200 km respectively, separated by 15 minutes. Then `d_adjusted = 5,700 km` and `v_adjusted = 22,800 km/h`.

These numbers only illustrate the math. The formula is only meaningful under the uncertainty region's assumptions; if the radius does not guarantee the true position lies inside it, do not call the result a strict lower bound on distance. When quality is low or the two uncertainty regions overlap significantly, reduce signal confidence rather than applying the result mechanically.

If the time delta is zero or negative, do not divide to produce an infinite speed and conclude fraud. There may be two concurrent sessions, out-of-order events, or clock skew. Record the condition type, sort/recompute within the appropriate window, and combine with other evidence.

Two observations from the same VPN using different exit nodes can still produce a very high estimated speed. Conversely, two nearby activities do not prove safety: an account hijacker might connect from a network close to the victim. Therefore, distance is a risk feature, not an authorization condition.

## 5. Patterns to watch beyond two-point distance

| Pattern | Example signal | Context to cross-check |
| --- | --- | --- |
| Sudden new region | Sensitive activity from a region absent from baseline | Device/session, recent verification, known travel history |
| Multiple regions in short window | One subject active across distant network points | VPN, corporate gateway, session count, event types |
| Distributed concurrent sessions | Two sessions acting in regions hard to reconcile | Does principal represent one person or many; signs of session theft |
| Location shift then sensitive info change | New network region followed by changing contact or payout destination | Event sequence, account age, verification, action authorization |
| Mismatch across location attributes | Network endpoint, profile, and shipping address in different regions | Travel, gift purchase, business address, meaning of each field |
| Rotating network endpoints with retries | Multiple sensitive requests across many IPs/regions | Count by subject/operation, not solely per IP |

Patterns should produce explainable reason codes, such as `NEW_NETWORK_REGION` or `GEO_TEMPORAL_INCONSISTENCY`, along with evidence of timeframe, source, and quality. Do not name outcomes like `USER_IS_ABROAD` if the system only knows the network endpoint's location.

Combined signals are usually more useful than a single condition. For example, a new network region combined with an unverified device and a payout-destination change request may warrant verification or review. However, a client-asserted device ID does not prove it is a known device; understand the assurance level of each factor.

### 5.1. Time windows, late events, and deduplication

For event sequences, settle the window scope and how late-arriving events are handled. Sort by trusted event timestamp, record ingestion lag, and recompute affected results when policy requires. Do not take message arrival order as a reliable travel history.

Deduplicating by `eventId` prevents a relayed event from inflating region counts or activity counts. However, two real requests from two different networks can still be two distinct security observations worth keeping even if they relate to one operation.

For business metrics or limits, retrying the same operation must not count as multiple purchases or refunds. Separate network observation counting from business effect counting to avoid both false alarms and duplicate execution.

Update analytical state by processed version/timestamp; an old event must not accidentally overwrite a newer baseline. Retaining late events for investigation also does not permit them to alter the current trusted baseline.

## 6. Invariants and responses for sensitive actions

### 6.1. What location signals must never replace

| Code | Invariant | Scenario that must be blocked |
| --- | --- | --- |
| L1 | Authorization checked on the right tenant, subject, and object | An IP in a familiar region used to view someone else's order |
| L2 | Location relies on sources with clear trust boundaries | Client spoofs headers or country code to gain preferential treatment |
| L3 | Risk decisions bound to specific action, payload, version, and expiration | Verification completed for a low-value order, then swapped for a high-value order |
| L4 | Missing or low-quality data represented honestly | `UNKNOWN` converted into a default safe country |
| L5 | Business change, command outcome, and mandatory audit consistent on commit | Order confirmed without decision basis |
| L6 | Cumulative limits cannot be reset by changing IP/region | Splitting operations across countries to evade account limits |
| L7 | Baselines updated only under appropriate criteria and authority | A suspicious access sequence automatically establishes a new familiar region |
| L8 | Decisions based on past signals never treated as permanent truth | One verification exempts all future location checks |

If the business genuinely enforces region-based policies, clarify which region matters: contract region, resource region, delivery destination, or network source. A new IP must not automatically move an account to different limits or another tenant. Authoritative business attributes must be governed by their own workflows.

### 6.2. State machine of a risk decision

An illustrative model:

```mermaid
stateDiagram-v2
    [*] --> UNASSESSED
    UNASSESSED --> ASSESSED: Context sufficient for evaluation
    ASSESSED --> ALLOW: Meets risk policy
    ASSESSED --> STEP_UP: Additional verification required
    ASSESSED --> REVIEW: Authorized review required
    ASSESSED --> DENY: Does not meet allow conditions
    STEP_UP --> REASSESS: Valid verification outcome
    REVIEW --> REASSESS: Valid review decision
    ALLOW --> STALE: Related payload or context changed
    STALE --> REASSESS: Re-collect/re-check context
    REASSESS --> ASSESSED: Re-evaluate per policy
```

`ALLOW` means the corresponding risk conditions were satisfied within the decision's scope. It does not transition the order to paid or grant action authorization. The business state machine still verifies state, funds, inventory, approvals, and permissions for that specific action.

Responses should match the action type. A low-sensitivity read might only require monitoring; changing a payout destination or executing a critical transaction may need fresh verification or review. These choices are determined by versioned policy, never by a client sending `locationVerified = true`.

Challenges must be bound to the subject, operation, and critical parameters, with an expiration and replay protection. If there are signs that a contact channel was changed or the account was compromised, sending a code to the newly modified channel may lack sufficient verification assurance.

## 7. Binding decisions to the action version

A decision may contain:

```text
LocationRiskDecision
  decisionId
  tenantId
  subjectId
  operationType
  operationReference
  reviewedPayloadDigest
  expectedObjectVersion
  riskContextVersion
  observationReferences
  sourceQualitySummary
  ruleOrModelVersion
  policyVersion
  outcome
  challengeOrReviewReference
  decidedAt
  expiresAt
```

The digest must cover the data determining the action's semantics. For order confirmation, this may include the order, server-determined amount/currency, shipping address version, and related fields. Do not hash only a "verified" flag while leaving target or amount unbound.

The server constructs or verifies this content from authoritative sources. `subjectId`, country code, or decision ID in the request are merely input references requiring permission and relationship checks, not self-sufficient authorization.

`riskContextVersion` protects the decision against known relevant changes, such as new session events or account updates. Define clearly which sources increment the version and how concurrent write paths coordinate.

If evaluation/enrichment runs outside the transaction, save the snapshot version and re-check it at the execution boundary. Freshness policies must account for data age, ingestion lag, and source quality. A snapshot whose version matches can still be too stale for a sensitive action.

Define when expiration is evaluated—for example, right after acquiring required locks and before accepting execution. Record that timestamp. A decision that was valid when queued is not necessarily valid when a worker runs.

## 8. Transactions, idempotency, and pre-commit re-checks

### 8.1. Order confirmation pseudocode

The following is Java-like pseudocode. `TrustedRequestContext` is built by server infrastructure according to configured proxy boundaries; it is not a client-populated DTO.

```java
ConfirmReceipt confirmOrder(Principal actor, ConfirmOrderCommand cmd,
                            TrustedRequestContext requestContext) {
    Tenant tenant = tenantAccess.requireAuthorizedTenant(actor, cmd.tenantId());
    validateRequest(cmd);

    // Preparation must enforce read scope and return a snapshot with provenance/version.
    // Network enrichment runs outside the business-locking transaction.
    PreparedLocationAssessment prepared = riskPreparation.prepareForOrder(
        actor, tenant.id(), cmd.orderId(), requestContext
    );

    return transaction.execute(() -> {
        LockedOrderContext ctx = orderLocks.loadAndLock(tenant.id(), cmd.orderId());
        orderPolicy.requireVisible(actor, ctx.order());

        CommandEntry command = idempotency.reserveOrLoad(
            tenant.id(), actor.id(), "CONFIRM_ORDER", ctx.order().id(),
            cmd.idempotencyKey(), canonicalFingerprint(cmd)
        );
        if (command.isCompleted()) {
            orderPolicy.requireCanReadReceipt(actor, ctx.order(), command);
            return command.savedReceipt();
        }

        orderPolicy.requireCanConfirm(actor, ctx.order());
        ctx.order().requireVersion(cmd.expectedOrderVersion());
        riskPolicy.requireBoundAndFreshSnapshot(actor, ctx, prepared, requestContext);
        RiskDecision decision = riskPolicy.requireUsableDecision(
            actor, ctx, prepared, cmd.challengeOrReviewReference(), clock.instant()
        );

        ctx.order().requireConfirmableState();
        pricing.requireCurrentServerQuote(ctx);
        payment.requireStateNeededForConfirmation(ctx);
        inventory.requireValidReservation(ctx);
        limits.reserveForOperationWithinTransaction(ctx, command.operationId());

        riskDecisions.consumeForOperation(decision, command.operationId());
        ctx.order().confirmBy(actor.id());
        orders.saveWithVersionCheck(ctx.order());
        AuditEvent event = auditFactory.orderConfirmed(actor, ctx, decision, command.operationId());
        auditRepository.append(event);
        outbox.append(event);

        ConfirmReceipt receipt = ConfirmReceipt.from(ctx.order(), command.operationId());
        idempotency.complete(command, receipt);
        return receipt;
    });
}
```

`requireUsableDecision` must verify the matching subject/operation, digest, version, quality, policy, challenge/review outcome, expiration, and whether it has already been consumed or revoked. It must not call a slow enrichment service while holding locks and then treat an unpinned result as sufficient.

Payment/inventory checks in the example depend on the product's state machine. Authoritative states must be read and related local updates/reservations protected by appropriate concurrency controls. Never assume a local transaction covers capturing funds at an external provider.

### 8.2. Closing concurrency gaps

Locking an order does not automatically lock the risk context, challenge, or limits. Mutating paths must coordinate via a lock/version protocol with consistent ordering. If the order or risk context changed, reject the old decision and re-evaluate; never grab the new version and apply the old conclusion.

Evaluation reflects only data available at the defined boundary. Signals arriving after commit can trigger new evaluations and actions suitable for the current state, but cannot make a completed transaction un-happen.

The same idempotency key and payload within the published scope must return the saved receipt if the caller still has read permission; the same key with a different payload must be rejected. If a client sends two different keys to confirm the same order, the state machine and business constraints must still prevent duplicate execution.

Order changes, decision consumption, internal reservations, mandatory audits, outbox records, and idempotency results must commit or roll back together in this design. If audit/outbox writing fails, do not return success after skipping mandatory trails. Consumers receiving events multiple times must also deduplicate independently.

Location signals may still be recorded as security events when a request is rejected. This write path must align with rollback semantics so the full trail is not lost merely because the business transaction did not commit; nor should a logging failure turn into allowing the action.

## 9. Reducing false alerts and protecting baselines

### 9.1. Legitimate scenarios easily mistaken

| Scenario | Why it can look anomalous | How to handle |
| --- | --- | --- |
| VPN or corporate network | Exit point shifts far from user's location | Consider network type, session continuity, and appropriate verification |
| Switching Wi-Fi to cellular | IP routing/geolocation shifts even if user barely moved | Account for source quality and timing; do not infer physical travel |
| Traveling user | New region yet legitimate activity | Combine device, session, and verification for sensitive actions |
| Activity near regional borders | Region code flips despite short distance | Consider distance/uncertainty, not country code alone |
| Geolocation dataset update | Same IP mapped differently after dataset refresh | Track source versions and dataset rollouts |
| Organizational/distributed service account | Multiple actors or nodes using one principal | Design baselines for the actual identity model |
| Late events or clock skew | Observation order reversed or time compressed | Process by event time and timestamp quality |

Do not treat VPN or corporate network lists as an exemption from all checks. They only inform how location signals are interpreted; authorization, verification, and action controls still apply.

When data is insufficient, responses can include step-up verification or review proportional to sensitivity. A low-quality location source should not be interpreted as conclusive fraud evidence; nor should it default to safe simply because speed cannot be computed.

If the product accepts user-submitted travel notices, treat them as contextual input per policy. A self-service declaration never grants permission to skip verification, open another tenant, or alter business limits.

### 9.2. Avoiding self-learning from suspicious activity

A design flaw is updating the "familiar region" after every successful HTTP request. HTTP-level success may merely mean a task was accepted, not that the caller is the legitimate principal.

Baseline update criteria should examine event type, verification level, investigation status, and source reliability. Update velocity can be capped, version history retained, and corroborating evidence required before a new region is deemed trusted.

Repeated access from a new region does not automatically make it safe. If the sequence originates from a hijacked session, learning immediately from it helps the attacker normalize their activity.

Conversely, keeping a baseline permanently immutable forces legitimate users into constant verification. Conditional updates, revocation, and quality evaluation are required. Review decisions add evidence, while still preserving provenance and the ability to revise conclusions when new information emerges.

### 9.3. Separating data changes from behavioral changes

Store the geolocation version and original interpretation so decisions can be reconstructed. If re-enriching with a new dataset, save the re-evaluation under the new version rather than silently rewriting coordinates in old events.

A spike in alerts right after a dataset or proxy configuration update may come from the data source. Cross-check stable IPs/network groups, missing fields, and quality distributions before concluding a new attack or broadly loosening thresholds.

When adjusting baselines or algorithms, maintain rollout criteria and rollback capability. Rolling back detection configuration does not automatically undo orders already held, verified, or executed; those effects must follow their respective business lifecycles.

## 10. Protecting location data and decision evidence

### 10.1. Collecting proportionally to purpose

Location data and session linkages can expose user behavior. Choose granularity suited to the defined purpose: if coarse regions suffice for evaluation, do not store exact device coordinates for every operation by default.

Separate sensitive source data from analytical metadata where appropriate. Store references to protected sources alongside provenance/version/quality instead of copying raw IPs or coordinates into every log, event, and dashboard.

Retention periods must align with detection windows, investigations, and organizational data policies. Restrict read, search, and export permissions by tenant, job scope, and need-to-know. Caches, search indexes, and exports must enforce those same boundaries.

Simple IP hashing does not guarantee non-identifiability or prevent re-linkage, especially when the input space is enumerable. If keyed hashing or tokenization is used for controlled linkage, keys, access, and purpose must still be managed properly.

Do not place session tokens, verification codes, or full customer records into analytical data. When displaying externally supplied reasons/evidence, apply safe formatting and output encoding—never render input strings as trusted HTML.

### 10.2. Audits must reflect the actual evidence level

An evaluation event may take the form:

```json
{
  "eventId": "event-7504",
  "eventType": "LOCATION_RISK_EVALUATED",
  "tenantId": "tenant-01",
  "subjectId": "customer-81",
  "operationReference": "order-310-confirm",
  "decisionId": "decision-614",
  "riskContextVersion": 19,
  "locationSource": "TRUSTED_EDGE_IP_GEOLOCATION",
  "geoDatasetVersion": "dataset-revision-12",
  "sourceQuality": "LIMITED",
  "reasonCodes": ["GEO_TEMPORAL_INCONSISTENCY", "SENSITIVE_ACTION"],
  "outcome": "STEP_UP_REQUIRED",
  "policyVersion": "location-policy-v3",
  "occurredAt": "2026-11-22T04:15:00Z"
}
```

Version names are illustrative. The event does not assert the customer physically traveled between two places. `STEP_UP_REQUIRED` is a risk evaluation outcome, not an authorized business change.

For effective actions, a separate audit must link the decision, real principal, target, before/after versions, verification/review outcome, and operation ID. Keep event IDs for consumer deduplication; correlation IDs assist tracing sequences and must not substitute for authorization evidence or idempotency keys.

A decision containing all fields does not prove it was correct. Cross-check observation sources, proxy configurations, policy versions, and business states. Audited accounts must not be able to freely alter or delete evidence relating to themselves.

## 11. Evaluating detection quality and operational impact

Track multiple metric groups instead of just counting alerts:

| Group | Illustrative metrics | Question to answer |
| --- | --- | --- |
| Data quality | `UNKNOWN` rate, low-quality source rate, snapshot age, late events | Does the system have enough information to evaluate? |
| Detection patterns | Alerts by rule, version, network type, and action | Is an increase driven by behavior or source changes? |
| Responses | Step-up/review/deny rates, hold duration, abandonment rate | How are legitimate users affected? |
| Observed outcomes | Confirmed hijack/fraud cases or false alerts | Is there sufficiently reliable evidence for conclusions? |
| Execution safety | Expired decisions used, version conflicts, audit/outbox errors | Is the control flow preserving invariants? |
| Baseline | Rate of adding new regions, revocations/updates, evidence source | Are there signs of learning from untrusted data? |

When measuring precision or false positive rate, clearly define whether the unit is event, session, account, or operation, what counts as a confirmed label, and label coverage. The rate of unblocks after review does not automatically equal FPR across all legitimate activity.

An absence of complaints or undetected fraud does not prove decisions were correct. Labeled cases are often a biased subset; record unknown portions and observation lag rather than forcing them into legitimate labels to inflate metrics.

Break down analysis by source quality, network type, action type, and rollout stage. In small-sample groups, rates can swing widely. Never infer that an entire country or user group is untrustworthy from a few alerts, nor use location outputs to infer nationality or identity.

Changes can be evaluated via versioned data replay or shadow mode. Replay must preserve the distinction between data available at decision time and data learned later. Accidentally feeding future information into past evaluations makes quality appear better than real-world performance.

Shadow mode compares prospective decisions without changing enforcement, yet does not fully capture effects when a new policy causes users or attackers to adapt their behavior. Rollouts need bounded scope, stop criteria, and monitoring of business impact.

## 12. Testing edge cases and logic abuse

The following scenarios are suggestions for systems implementing anomalous location detection. Test both signal quality and decision enforcement.

| Scenario | What to verify |
| --- | --- |
| Client sends country code or forges `X-Forwarded-For` | Cannot manipulate what is treated as trusted location source |
| Request goes directly to app instead of expected proxy | IP extraction boundary remains sound or direct path handled per config |
| Missing, NaN, infinite, or out-of-range coordinates | Does not generate fake distance/speed; surfaces data error/quality |
| Observation has valid `(0, 0)` coordinates | Not confused with missing values; still checks provenance and quality |
| Two nearby points across the International Date Line | Great-circle calculation does not treat longitude diff as nearly circling Earth |
| Identical or near-antipodal points | Numerically stable computation, no NaN from rounding errors |
| Zero/negative interval, clock skew, or out-of-order events | Does not divide blindly to draw conclusions; handles concurrency/lateness |
| One event delivered twice | Deduplicated properly; does not inflate region count or business effects |
| Multiple retries of same operation across different networks | Distinguishes security observations from effective operations |
| VPN switches exit nodes while session stays valid | Does not conclude physical travel or fraud automatically; responds per combined policy |
| Subject is a distributed service/org account | Does not mechanically apply single-person travel assumptions |
| Missing uncertainty radius or very poor source | Does not assume zero error and assign high precision |
| Geolocation dataset changes mapping of same IP | Preserves versions, detects source impact, does not silently rewrite history |
| Rotates IP/region to run many small operations | Subject/object limits still hold, not reset per region |
| Familiar location yet target belongs to another user/tenant | Object-level authorization still blocks |
| Valid challenge yet bound to a different order or payload | Cannot be used to authorize the new action |
| Order, shipping destination, or risk context changes after evaluation | Stale version/digest detected before execution |
| New signal and confirmation command run concurrently | Lock/version protocol preserves defined decision boundary |
| Two different keys or post-timeout retry confirming same order | State machine and idempotency prevent duplicate effects |
| Audit/outbox fails before commit | Transaction rolls back; no unsubstantiated success result |
| Repeated suspicious access sequence from new region | Does not poison baseline into a trusted region |
| Reviewer or worker uses out-of-scope/expired override | Does not bypass controls; leaves appropriate decision trail |
| Reading another tenant's baseline, dashboard, or audit export | All query paths enforce data boundaries |

Concurrency tests must create genuinely overlapping transactions. Tests for transactions, locks, uniqueness, and rollback should use the corresponding database engine during implementation rather than relying solely on mocked repositories.

After each scenario, inspect observations, baselines, decisions, object versions, business effect counts, idempotency, audits, and outbox records. A right HTTP status code or alert label alone does not prove the entire flow is safe.

Mathematical examples, pseudocode, and test tables in this lesson describe design concepts; they are not test results of a deployed system.

## 13. Design checklist

1. Every location datum retains provenance, timestamps, version, and meaningful quality level.
2. Proxies/headers have clear trust boundaries; client-asserted data is never a self-sufficient basis for authorization.
3. Distance/speed is interpreted alongside uncertainty, principal type, and event ordering.
4. Baselines are separated from raw observation history, with update criteria and defenses against learning from suspicious activity.
5. Location responses bind to sensitive actions and never replace authorization, limits, or business state machines.
6. Decisions bind payload/version/expiration and are re-verified at the execution boundary.
7. Transactions, idempotency, audits, and consumers maintain consistency under failures or retries.
8. Location data is minimized; detection quality and user impact are measured together.

An anomalous location pattern should initiate an evidence-based evaluation. Its value comes from combining trusted sources, action context, and business controls, rather than treating a coordinate or country code as self-sufficient proof.
