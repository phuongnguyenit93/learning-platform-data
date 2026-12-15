# Provider delivery rate — Measuring provider message delivery rate

## 1. What does “delivered” actually mean?

A user loses their phone and starts MFA recovery. The backend asks a provider to send an email or SMS containing a recovery challenge. The API returns success, yet the message may still be queued, rejected downstream, or arrive after the challenge has already expired.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the provider delivery rate helps evaluate one link in the recovery chain: **among messages accepted for processing by a provider, how many reach the delivery milestone defined for that channel?**

This is a delivery metric, not proof of identity verification. An SMS reported as delivered does not prove the person holding the phone is the account owner, nor does it grant authority to change a password, remove MFA, or bind a new passkey.

This lesson belongs to the Metrics chapter and focuses on choosing counting units, interpreting provider statuses, and handling uncertain data. Illustrative time windows, field names, and thresholds are not mandatory standards for every service.

## 2. Separate milestones in the message journey

| Milestone | What the system knows | What is not yet concluded |
| --- | --- | --- |
| Send decision | Policy permits creating the message | Provider has accepted it |
| API accepted request | Evidence exists that provider accepted processing | Message was delivered |
| Handed off downstream | An intermediary system received it | Final destination received it |
| Delivery confirmed | Met provider and channel delivery meaning | Legitimate user read it |
| Challenge verified | Backend verified evidence submitted by requester | Entire recovery completed |
| Recovery completed | Met business criteria and mandatory controls | Every other message was delivered |

These milestones require separate events. Using HTTP 200 from a send API as delivery can keep a dashboard green even when users never receive codes.

### 2.1. SMS example: `sent` differs from `delivered`

Twilio Programmable Messaging documentation describes `sent` as the upstream carrier having accepted the message, while `delivered` means Twilio received confirmation of delivery from the carrier and, where available, the destination device. This is a product- and channel-specific meaning, not confirmation of the reader’s identity. [Source: Twilio — Message Status values](https://www.twilio.com/docs/messaging/api/message-resource).

Therefore, an adapter must not map every status containing the word “sent” to `CONFIRMED_DELIVERED`.

Another product from the same provider may also have a different taxonomy. Do not apply one mapping table across all APIs just because they share a brand.

### 2.2. Email example: mail server acceptance does not mean inbox placement

Amazon SES distinguishes `SEND` from `DELIVERY`: the first indicates the send request succeeded and SES will attempt delivery; the second indicates delivery to the recipient’s mail server. SES also has delay, bounce, reject, and rendering failure events. [Source: Amazon SES — EventDestination](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_EventDestination.html).

Under that meaning, delivery to a mail server does not prove the message landed in the inbox, was opened, or that the reader is the account owner.

Do not substitute open or click for delivery. Interaction milestones answer different questions and are not proof that the backend verified the challenge.

### 2.3. Normalization contracts must preserve evidence boundaries

An internal mapping table might describe:

| Source fact | Illustrative normalized state | Evidence type |
| --- | --- | --- |
| API accepted and created resource | `ACCEPTED` | Processing acceptance |
| Handed off or retrying | `IN_PROGRESS` | Intermediate |
| Valid delivery receipt | `CONFIRMED_DELIVERED` | Per published delivery milestone |
| Terminal non-delivery outcome | `CONFIRMED_NON_DELIVERY` | Per provider taxonomy |
| No terminal outcome within window | `NO_FINAL_RECEIPT` | Undetermined |
| Unresolved conflicting facts | `CONFLICT` | Data quality unmet |

This table is an internal model, not a shared enum across all providers.

Each mapping must bind to the provider, product, channel, contract version, and route receipt capability. Never guess the meaning of an error code solely from a short description string.

## 3. One recovery request can generate multiple messages

### 3.1. Distinguish the identifiers

A useful relational model is:

```text
recovery_attempt_id
  └─ logical_notification_id
       ├─ provider_submission_id A
       │    └─ provider_message_ref A
       └─ provider_submission_id B
            └─ provider_message_ref B
```

`recovery_attempt_id` represents the recovery attempt. `logical_notification_id` represents a notification need, such as sending a challenge for that attempt.

A submission represents one logical dispatch to a provider. It links to the provider-created resource once acceptance evidence arrives.

If a fallback creates another message via provider B, that is a separate submission. Both can still serve the same logical notification.

In this lesson, each recovery message targets one recipient. If an API supports multiple recipients, normalize to the message–recipient unit; do not use multi-recipient resource counts as the denominator for per-recipient receipts.

### 3.2. HTTP retries are not always new messages

If a provider offers a proper idempotency mechanism and the system uses its contract correctly, multiple HTTP requests can point to one resource.

If the provider does not guarantee that, a timeout followed by a retry can create two real messages. Do not merge them into one just because they share the same content or recipient.

Persist the submission before calling the provider and retain the link evidence to the external resource. When multiple real resources are detected, the model must represent them for reconciliation, cost tracking, and duplicate-send risk management.

### 3.3. Separate provider metrics from logical notification metrics

Suppose one logical notification generates two messages:

```text
Provider A: accepted processing, then reported non-delivery
Provider B: accepted processing, then reported delivery
```

At the provider-message unit, there is one success out of two messages. At the logical-notification unit, one notification need was fulfilled.

Both results can be useful, but their denominators must never be mixed.

If a recovery attempt also requires a post-MFA-change notification, delivering the initial challenge does not mean every required message for the attempt was delivered.

## 4. Define a recomputable rate

### 4.1. Choose scope before outcomes are known

Example metric contract:

```text
metric_definition_id = provider_confirmed_delivery_v2
unit = canonical_provider_message_recipient
channel = SMS
provider_product = selected_product
receipt_contract = carrier_delivery_receipt_v1
cohort_timestamp = submission_started_at
delivery_window = 30 minutes
environment = production
scope_policy = recovery_challenge_messages_v3
```

The 30-minute window is a measurement assumption in this lesson. It is neither a recommended OTP TTL nor a provider delivery SLA.

`submission_started_at` is when the backend begins a durably persisted submission. The window starts at this boundary so wait time before acceptance confirmation is not omitted.

Acceptance evidence determines whether a message belongs to the provider denominator. Evidence may come from API responses or reconciled provider facts; do not infer acceptance merely because the application invoked a send function.

Receipt scope must be determined by known route configuration and contracts, not by whether an individual message had a successful callback.

### 4.2. The primary denominator is accepted messages

Select a cohort of submissions starting in `[a, b)` within the same scope.

Let `A` be the number of canonical message–recipients that:

1. Have evidence of provider acceptance.
2. Belong to the cohort and delivery contract being measured.
3. Have completed the observation horizon and data conditions for window H.

Within this set, let:

- `D`: confirmed delivery within H.
- `F`: confirmed non-delivery within H.
- `U`: no eligible terminal outcome at H.
- `Q`: unresolved conflicting delivery and non-delivery facts.

Under a mutually exclusive classification:

```text
A = D + F + U + Q
```

Primary rate:

```text
provider_confirmed_delivery_rate(H) = D / A
```

When `A = 0`, the result is no data, not 0% or 100%.

The word “confirmed” emphasizes that the metric counts delivery evidence per contract. It does not directly measure every message that physically reached a user.

### 4.3. Always display outcome completeness

To show how much decisive evidence the measurement rests on, also include:

```text
decisive_receipt_coverage = (D + F) / A

delivery_rate_among_resolved = D / (D + F)
```

The second division is only defined when `D + F > 0`. It is the rate within the decisively resolved subset and does not replace the primary rate.

If you drop `U` and `Q` from the denominator and publish only the resolved rate, a provider with heavy missing data can look better than actually observed.

Do not call `U` a failure. Missing receipts can stem from lack of support, pipeline bugs, delayed callbacks, or messages still in flight.

`Q` must also remain visible on dashboards. Never delete conflicting rows from the dataset to make the rate look cleaner.

### 4.4. Unsupported receipts require separate presentation

If a route group does not provide the measured receipt type, report `NOT_OBSERVABLE` for that group and publish its corresponding traffic volume.

Do not include this group in delivery quality comparisons as if it had identical observability. Likewise, never silently exclude it from aggregate reports without disclosing measurement scope coverage.

Distinguish two concepts:

```text
measurement_scope_coverage
  How much in-contract traffic is measurable?

decisive_receipt_coverage
  Within measurable scope, how many messages have a decisive outcome?
```

A provider showing high receipt coverage on a tiny sliver of traffic may not provide a complete picture for the whole system.

## 5. Numeric example: three ratios from the same send batch

Suppose a batch has 1,000 submissions with sufficient reconciliation time, each targeting one recipient:

| Acceptance outcome | Submissions |
| --- | ---: |
| Evidence of provider acceptance | 900 |
| Provider rejected; no accepted message created | 60 |
| Undetermined whether provider accepted | 40 |
| Total | 1,000 |

Among the 900 accepted messages within the same receipt scope:

| Outcome within H | Messages |
| --- | ---: |
| `D`: confirmed delivery | 810 |
| `F`: confirmed non-delivery | 45 |
| `U`: no terminal outcome | 45 |
| `Q`: unresolved conflict | 0 |
| Total `A` | 900 |

Results:

```text
Provider confirmed delivery = 810 / 900 = 90%

Decisive receipt coverage = (810 + 45) / 900 = 95%

Delivery among resolved = 810 / 855 ≈ 94.74%
```

Publishing only 94.74% hides the 45 messages lacking outcomes.

Across the full submission batch, there are 810 delivery proofs out of 1,000 submissions, or 81%. That is an end-to-end send-intake delivery coverage metric, not the same provider metric whose denominator is 900.

The 40 submissions with unknown acceptance must stay in a separate bucket for reconciliation. Do not treat them as rejected merely because the request timed out; the provider may have created the resource before the connection dropped.

If reconciliation later reveals a submission was accepted, the old cohort’s denominator may need adjustment. Reports must support versioned restatement and explain the source of change.

## 6. Delivery window differs from challenge useful lifetime

### 6.1. Late delivery can still be useless for recovery

Suppose:

```text
09:00:00  Challenge issued
09:00:10  Submission started
09:05:00  Challenge expired
09:12:00  Provider reports delivered
```

The message can qualify as delivered within a 30-minute measurement window yet arrive after the challenge expired.

Hence, keep two separate metrics:

```text
confirmed_delivery_within_H
timely_confirmed_delivery_before_challenge_invalid
```

For the second metric, beyond delivery within H, you must know the message was delivered before the challenge expired or was invalidated.

Never lengthen TTLs just to raise timely delivery rates. TTL belongs to security policy; delivery data helps diagnose issues, not replace security decisions.

### 6.2. Resending can invalidate the old challenge

In a design allowing only one active challenge, issuing a new challenge may invalidate the prior one.

If the old SMS arrives afterward, a provider `delivered` report does not bring the old challenge back to life.

An illustrative condition:

```text
delivery_time < valid_until

valid_until = min(expires_at, invalidated_at if present)
```

This lesson uses an exclusive expiration boundary: at `valid_until`, it is no longer valid. This rule must match the verifier.

Provider facts with coarse timestamp precision must be flagged. If you cannot determine whether a message arrived before or after invalidation, do not automatically classify it as timely.

### 6.3. Delivered before TTL still does not prove user completion

A message can arrive promptly while the user never reads it, no longer controls the destination address, or fails later steps.

Therefore, monitor together:

- Provider acceptance rate.
- Delivery rate and receipt coverage.
- Time from issuance to delivery.
- Challenge verification success rate.
- Policy-compliant recovery completion rate.

These metrics describe different segments of the journey; do not collapse them into one generic “success rate.”

## 7. Timestamps and cohorts must be preserved

### 7.1. Do not divide today’s deliveries by today’s sends

A message sent yesterday can receive its receipt today. Dividing today’s receipts by today’s submissions puts numerator and denominator in different cohorts.

Primary reporting should tie every receipt back to its canonical message and submission timestamp, then compute delivery within H for that send cohort.

Receipt counts by receipt-arrival time remain useful for pipeline monitoring, but need a distinct label.

### 7.2. Separate the timestamps

A record may hold:

```text
submission_started_at
acceptance_confirmed_at
provider_event_at
webhook_received_at
normalized_at
warehouse_ingested_at
```

These fields are not synonymous. A callback can arrive before the sending worker saves the API response; thus, do not treat local write order as the sole business order.

Even `provider_event_at` requires tracking source, precision, and clock-skew rules. Never mix provider clocks with backend clocks without assessing skew.

If only receipt-arrival time is available, you can measure “receipt received within H.” Do not name it “physically delivered within H” without delivery-time evidence.

### 7.3. Wait for full observation horizon and data latency

A message sent two minutes ago should not yet be judged undelivered in a 30-minute window.

To evaluate a complete cohort, submission time plus H must precede the data-completeness watermark across required sources.

A late-arriving receipt showing delivery actually occurred within H can update historical results. Conversely, delivery occurring after H stays outside the within-H numerator even if the callback arrived immediately.

Reports must retain `report_as_of`, `data_complete_through`, snapshot source, and mapping version. Storing a bare percentage is insufficient to reproduce the calculation.

## 8. Callback ingestion pipelines must protect metric integrity

### 8.1. Callbacks are external inputs requiring authentication

An endpoint receiving `message_ref` and `status=delivered` cannot trust a payload merely because it looks like a provider’s format.

Twilio recommends using signature-verification libraries in its SDKs, noting that webhook parameter sets can vary and validation depends on request format. Integrations must follow the provider’s current contract. [Source: Twilio — Secure webhooks](https://www.twilio.com/docs/usage/webhooks/webhooks-security).

In an illustrative architecture, the ingestion flow comprises:

1. Verify the request using the configured webhook authentication mechanism.
2. Resolve the provider account and integration config from a trusted backend source.
3. Persist the event into a durable inbox with a deduplication key.
4. Return the response per webhook contract only after durable persistence.
5. Normalize and link the event to the canonical message via a worker.

Do not re-implement a provider’s verification algorithm inside a business-logic example. Proxies, public URLs, raw bodies, and request encodings all affect validation; use documentation and tools matching the integrated product.

### 8.2. Never trust self-declared tenant fields in payloads

Linking keys should be scoped, for example:

```text
integration_id
provider_account_ref
provider_product
provider_message_ref
recipient_unit_ref if the API supports multiple recipients
```

Derive tenant, logical notification, and attempt strictly from the mapping stored by the backend at send time.

Do not look up a message using an unscoped provider ID alone, and never let a `tenantId` field inside a callback dictate where data is written.

If a message cannot be linked yet, put the event in a pending-reconciliation queue. Do not match by email, phone number, or closest timestamp: one recipient may have multiple distinct sends.

### 8.3. Callbacks can arrive before the send API response

A provider may process quickly while the sending worker is waiting on a response or timing out. When the callback arrives, the resource mapping may not yet be persisted.

An inbox pattern preserves the evidence until linking info is ready. Once the mapping completes, an idempotent job can reprocess the event.

Track the age and count of unlinked events. Never let them sit indefinitely while publishing delivery rates as if no data were missing.

Payload retention policies must account for personal data inside callbacks. Store essential fields and protected raw copies for an appropriate investigative window rather than duplicating full payloads across every log.

### 8.4. Delivery callbacks must never become authentication commands

Even when a callback is genuine and properly linked, it adds only delivery evidence.

Never use `CONFIRMED_DELIVERED` to automatically:

- Mark an OTP as correctly entered.
- Promote a claimant to verified account owner.
- Allow changing a recovery address.
- Remove MFA or create a full login session.

Recovery authorization must still pass through independent verifiers and control policies.

## 9. Handling duplicates, out-of-order events, and conflicting facts

### 9.1. Do not use callback arrival order to overwrite history

Twilio notes that callbacks may arrive out of send order due to varying network latencies; handlers must account for this. [Source: Twilio — Track outbound message status](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status).

Suppose arrival order is:

```text
10:00:03  delivered
10:00:05  sent
10:00:07  delivered, redelivery
```

If you blindly overwrite state with the latest callback, the message can regress from `delivered` back to `sent`. If you increment a counter on every `delivered` callback, one message gets counted twice.

In this design, persist source events and build projections using versioned state-transition rules. Late intermediate callbacks must not erase an accepted terminal outcome.

### 9.2. Two layers of deduplication

The inbox layer detects replayed provider events. If the provider gives a stable event ID, use it scoped to the integration.

If a product lacks a distinct event ID, the adapter must define deduplication key rules fitting the contract. Never use `message_ref` as the sole unique key for all callbacks, since one message has multiple valid events.

The projection layer ensures one canonical message contributes one unit to each measurement outcome.

An inbox constraint alone does not guarantee accurate business counters. If you increment a counter first and write the inbox afterward, a crash between the two still double-counts.

### 9.3. Do not resolve conflicts with arbitrary precedence

Sometimes source facts need reconciliation—for example, the same message normalized to both `delivered` and `terminal non-delivery` within the same window.

First inspect whether mapping merged different recipients, resources, or event types. A complaint event after delivery does not simply mean “the email was never delivered.”

Do not assume “delivered always wins” or “last callback wins” across all providers. You need explainable rules per product, source evidence, and revision history.

While unresolved, classify as `Q` and keep the message in the denominator. Raise data-quality alerts rather than forcing it into success or failure.

### 9.4. Projection corrections require an audit trail

If reconciliation or mapping fixes alter past outcomes, store:

```text
previous_outcome
new_outcome
source_event_refs
mapping_version
reconciliation_run_ref
changed_at
reason_category
```

Aggregate metrics can be recomputed from canonical projections. You should not need to manually patch scattered counters without knowing which messages caused the delta.

## 10. Java example aggregating normalized outcomes

The code below computes strictly over a snapshot already filtered to the right provider, channel, receipt scope, and mature cohort. Each row represents one canonical message–recipient with acceptance evidence.

`OutcomeAtDeadline` must be determined by the adapter and snapshot builder from trusted events. It is not an enum clients are permitted to send to update outcomes.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

enum OutcomeAtDeadline {
    CONFIRMED_DELIVERED,
    CONFIRMED_NON_DELIVERY,
    NO_FINAL_RECEIPT,
    CONFLICT
}

record DeliverySnapshot(
        String canonicalUnitRef,
        OutcomeAtDeadline outcome) {
}

record ProviderDeliveryMeasurement(
        long acceptedMature,
        long delivered,
        long nonDelivery,
        long unknown,
        long conflict) {

    OptionalDouble confirmedDeliveryRate() {
        if (acceptedMature == 0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(
                (double) delivered / acceptedMature);
    }

    OptionalDouble decisiveReceiptCoverage() {
        if (acceptedMature == 0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(
                (double) (delivered + nonDelivery) / acceptedMature);
    }

    OptionalDouble deliveryRateAmongResolved() {
        long resolved = delivered + nonDelivery;
        if (resolved == 0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(
                (double) delivered / resolved);
    }
}

final class ProviderDeliveryCalculator {

    ProviderDeliveryMeasurement calculate(
            List<DeliverySnapshot> canonicalRows) {

        Set<String> seen = new HashSet<>();
        long delivered = 0;
        long nonDelivery = 0;
        long unknown = 0;
        long conflict = 0;

        for (DeliverySnapshot row : canonicalRows) {
            String unitRef = Objects.requireNonNull(
                    row.canonicalUnitRef());

            if (unitRef.isBlank() || !seen.add(unitRef)) {
                throw new IllegalStateException(
                        "Invalid or duplicate canonical delivery unit");
            }

            OutcomeAtDeadline outcome =
                    Objects.requireNonNull(row.outcome());

            switch (outcome) {
                case CONFIRMED_DELIVERED -> delivered++;
                case CONFIRMED_NON_DELIVERY -> nonDelivery++;
                case NO_FINAL_RECEIPT -> unknown++;
                case CONFLICT -> conflict++;
            }
        }

        long acceptedMature =
                delivered + nonDelivery + unknown + conflict;

        return new ProviderDeliveryMeasurement(
                acceptedMature,
                delivered,
                nonDelivery,
                unknown,
                conflict);
    }
}
```

An aggregate input of 810 delivered, 45 non-delivery, 45 unknown, and zero conflicts yields a primary rate of 0.9 and coverage of 0.95.

Keep these limitations clear:

- The code does not verify webhooks or decide mapping tables.
- The code does not infer maturity from wall-clock time.
- The code does not know whether the provider supports receipts; scope was pre-filtered.
- The code does not process unknown acceptance; that group is reported at the send layer.
- `OptionalDouble.empty()` denotes a missing denominator.
- Canonical IDs must be fully scoped so they do not collide across tenants or provider accounts.

In large deployments, aggregate in the data warehouse rather than loading full snapshots into memory. This snippet is a lesson illustration, not evidence that a system has been built or tested.

## 11. Retries, fallbacks, and reconciling unknown acceptance

### 11.1. A timeout is not proof the provider did not accept

A send flow can unfold as follows:

```mermaid
sequenceDiagram
    participant R as Recovery service
    participant P as Provider
    participant I as Webhook inbox
    participant C as Reconciliation

    R->>P: Send request
    P->>P: Create message resource
    Note over R,P: Connection drops before response arrives
    R->>R: Record unknown acceptance
    P-->>I: Callback for resource
    I->>I: Authenticate and persist durably
    C->>I: Read unlinked evidence
    C->>R: Link submission and resource
    R->>R: Update acceptance with evidence
```

Retrying immediately with a non-idempotent creation request can send duplicates. Delivery metrics may show more messages while user experience worsens.

Reconciliation policies must reflect actual provider capabilities. Do not assume every send API supports querying by idempotency key or canceling messages.

### 11.2. Retries must be bounded and error-aware

Transient errors may be retried per policy, but never loop infinitely across all error codes.

An invalid address status, suppression, or policy block should not be treated the same as a network timeout.

Track submissions per logical notification, sending cost, and user-initiated resends. Provider delivery rate alone does not reveal whether the system is over-sending messages.

### 11.3. Fallbacks must not weaken recovery

If provider A has an outage, choosing provider B on the same channel may be a routing concern. Switching to a different verification channel can change assurance level and requires its own policy.

Never send challenges to a new address entered by a claimant simply because the existing route is failing. Never skip MFA or supplementary proof to achieve a better delivery rate.

Every fallback must preserve linkage to the logical notification, challenge version, and authorized recipient. If a new challenge is generated, enforce corresponding invalidation and token-checking rules.

### 11.4. Two providers both delivering do not grant two recovery rights

A delayed message from A arriving after B already delivered is a scenario to anticipate.

If both messages carry the same token, the verifier must still enforce validity and single-use guarantees. If they carry different tokens, policy must define which token stays valid and the overall attempt state.

Delivery callbacks must never grant a new recovery right. Once an attempt ends or is cancelled, late receipts update delivery records per rules without reopening the workflow.

## 12. Provider comparisons require a shared observation basis

### 12.1. Do not compare different delivery milestones as equal quality

An email rate to mail servers and a carrier-confirmed SMS rate do not measure the same technical milestone.

Even within one channel, routes can differ in receipt capability, latency, geography, and recipient mix.

Comparison reports must state at least:

| Attribute | Why keep consistent or disclose? |
| --- | --- |
| Provider product and channel | Same brand need not share semantics |
| Receipt scope | Avoid comparing observable against unobservable |
| Cohort and H | Avoid giving one side extra time |
| Window start boundary | Do not omit queue time on one side |
| Message type | Challenges and alerts behave differently |
| Routing policy | Hard routes may concentrate on one provider |
| Unknown acceptance | Do not let API timeouts vanish from send reports |
| Mapping version | Normalization changes can alter outcomes |

A provider with 99% among resolved yet only 20% decisive coverage cannot be rated equivalent to a provider with 99% coverage without analyzing missing data.

### 12.2. Beware non-randomly routed traffic

The system might send easy routes to A while B receives only fallbacks after failures. Comparing raw rates inherently penalizes B from the start.

Analyze sufficiently comparable groups and preserve `PRIMARY` or `FALLBACK` role labels at send time.

When evaluating a routing change, use an assignment design compatible with safety requirements and operational constraints. Do not switch providers based on the first few receipts and call it a conclusive experiment.

### 12.3. Aggregate rates must be summed from counts

When groups genuinely share the same definition, the pooled rate is:

```text
sum(delivered) / sum(accepted_mature)
```

Do not take the simple arithmetic mean of percentages with different denominators.

If a provider handles very few messages, publish counts alongside the rate. A 100% result across three messages is insufficient to infer reliability at high volume.

Cost, latency, and duplicate-send incidents also belong next to delivery. Picking a route solely on one ratio can raise costs or increase abuse risk.

## 13. Designing dashboards and alerts for recovery

### 13.1. A set of metrics that belong together

An internal dashboard can present:

```text
Scope and mapping version
Submissions started
Acceptance confirmed / rejected / unknown
Provider confirmed delivery within H
Decisive receipt coverage
Unknown and conflict
Timely confirmed delivery before challenge invalidation
Age of unlinked callbacks
Webhook and data-warehouse latency
Messages per logical notification
```

Do not turn every dimension into a time-series label. IDs such as attempt, notification, message, phone number, and email belong in access-controlled investigative stores, not public metric labels.

Provider, channel, route, and error-code groupings need controlled value sets. Per-message drill-down belongs in the event data layer.

### 13.2. Distinguish delivery failures from observability failures

| Symptom | Hypothesis to check |
| --- | --- |
| Acceptance drops, API errors rise | Provider call error, quota, or configuration |
| Acceptance steady, non-delivery rises | Route, recipient, or filtering policy issue |
| Acceptance steady, unknown spikes | Delayed callbacks, broken linking, or lost receipt support |
| Delivery steady, timely delivery drops | Queue or route delayed past challenge TTL |
| Provider reports high delivery, internal store low | Ingest, mapping, or projection bug |
| Good delivery yet recovery incomplete | Friction or denial in post-delivery steps |

Each row is a hypothesis, not a conclusion. Rising unknowns may coincide with an actual route outage or a webhook failure; evidence is needed to separate them.

Do not shift all traffic to a fallback merely because an internal callback endpoint broke, if switching does not address the root cause.

### 13.3. Alerts must consider volume and cohort age

You can use rapid alerts on API errors, backlogs, and callback lag for operational detection. Cohort delivery reports use window H to evaluate outcomes.

Do not wait for a long window to finish before detecting that a send API is down. Likewise, do not declare a newly created cohort failed before it has had time to collect receipts.

Thresholds must reflect channel, route, traffic volume, and operational baselines. This lesson does not prescribe 95% or 99% as a universal standard.

If mapping or reconciliation data suffers a severe outage, dashboards must signal degraded data quality rather than continuing to publish normal provider rankings.

## 14. Protecting account information and measurement data

### 14.1. Detailed dashboards do not mean detailed public APIs

An unverified caller must not learn which accounts have a recovery address, which addresses bounce, or to whom a provider successfully delivered a code.

Public responses must follow the service’s anti-enumeration policy. Internal investigative records can be more detailed, provided they sit behind proper access controls.

Never embed internal causes into public messages like “this email exists but is suppressed” when the caller lacks authority to know that fact.

### 14.2. Do not put secrets in events or callback URLs

OTPs, recovery codes, and reset tokens never need to appear in metric events.

Do not append recovery tokens to callback URLs for easy linking. Use non-privileged correlation identifiers and resolve them through backend mappings.

Provider payloads may contain recipient addresses or message content. Control logging, access, encryption, and data lifecycles; do not replicate raw payloads into every dashboard.

### 14.3. Delivery evidence aids investigation but does not replace proof

An address reported as delivered by a provider may no longer belong to the account owner. Conversely, a missing receipt does not prove the address does not exist.

In account recovery, channel-delivery evidence and evidence that the requester controls the challenge are two distinct layers. Preserve this boundary in both code and metric interpretation.

## 15. Conditions to verify before relying on the metric

| Condition | Skew if missing |
| --- | --- |
| Separate acceptance from delivery | HTTP success counted as successful delivery |
| One canonical unit per message–recipient | Multi-recipient or retries skew counts |
| Separate mapping per product and channel | `sent` misclassified as `delivered` |
| Receipt scope defined before outcomes | Missing callbacks dropped to inflate rates |
| Unknown and conflict remain published | Resolved rate presented as all traffic |
| Callbacks authenticated and bound to integration | Forged payloads or wrong tenant alter metrics |
| Inbox and projection are idempotent | Replayed callbacks create duplicate successes |
| Out-of-order events do not erase history | Stale callback overwrites newer outcome |
| Delivery tied back to submission cohort | Today’s receipts divided by today’s sends |
| Delivery time separated from callback arrival time | Pipeline lag mistaken for route latency |
| Receipt linked with challenge validity | Message arriving after token expiry treated as useful |
| Unknown acceptance has reconciliation | Timeouts misclassified as unsent |
| Fallbacks have policies and limits | Duplicate sends, higher cost, or weaker assurance |
| Snapshots and mapping versions stored | Historical results cannot be explained |

These are design and verification conditions for an implementation, not a report claiming an existing system has been tested.

When using provider delivery rate for decisions, know exactly **how far the provider confirms delivery, which unit is counted, and where undetermined data sits**. Only then should you connect delivery outcomes to challenge lifetimes, recovery completion, and anti-takeover safeguards.
