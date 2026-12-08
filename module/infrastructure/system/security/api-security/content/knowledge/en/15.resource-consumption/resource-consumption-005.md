# Email, SMS, Storage, and Third-Party API Costs

In the **Resource consumption** chapter of the `SECURITY_API_SECURITY` module, controlling email, SMS, storage, and third-party API costs is part of API security. A syntactically valid request with a valid token can still cause damage if it triggers thousands of emails, sends OTPs repeatedly, uploads massive files, creates multiple copies, or invokes pay-per-use services. Attackers can exploit these flows to inflate bills, exhaust organizational quotas, or leave critical services without budget to serve real users.

The design goal is to cap consumption by **actor, tenant, endpoint, resource type, and provider**, while preserving observability and investigation capabilities. You cannot rely solely on IP-based rate limits: one tenant can have many users, many users can share one IP, and a single request can spawn numerous billable tasks. Combine quotas, budgets, size limits, deduplication, fan-out controls, retry policies, and provider-side caps.

## 1. Understanding costs and amplification paths

Before adding limits, map out which resources a single request can consume. A notification-campaign API might receive one request yet trigger tens of thousands of sends. A thumbnail API might store one file yet generate multiple derivatives. An aggregation endpoint might call three partner services per record.

### 1.1. Cost components

| Resource | Common billing unit | Typical consumption path | Risk |
|---|---|---|---|
| Email | Message count, recipients, volume, or sending tier | Invitations, password resets, invoices, bulk notifications | Spam, exhausted sending quotas, higher bills, and domain reputation damage |
| SMS | Segments, country/carrier, message type | OTPs, transaction confirmations, alerts | SMS pumping, resend abuse, cost variation by country |
| Object storage | GB-month, request count, retrieval volume, replication/versions | Uploads, backups, logs, attachments, thumbnails | Repeated uploads, oversized files, accumulating versions, indefinite retention |
| Storage egress | Bytes transferred out, download count, or CDN requests | Downloads, exports, media delivery | Hotlinking, repeated downloads, huge exports, unintended file distribution |
| Third-party API | Requests, tokens, records, runtime, or plan tier | Geocoding, AI, payments, fraud checks, shipping, search | Fan-out, retry storms, expensive queries, unbounded partner calls driven by input data |
| Queue/worker | CPU time, memory, concurrency, messages, or compute | Sending notifications, file processing, partner syncs | Queue backlogs, infinite retries, repeated worker runs |

Billing units vary by contract and provider. Never hardcode a single flat price into policy if pricing varies by region, service type, or time. The system must record usage metrics and reconcile against provider invoices/usage reports.

### 1.2. Identifying cost amplification

Cost amplification happens when a small API action generates far greater consumption in the backend or external systems. Examples:

- One request sends an email to a list of 5,000 addresses.
- Clicking "resend code" once triggers multiple SMS messages because the client retries on timeout.
- One uploaded file gets processed into many large thumbnails and previews.
- A search endpoint calls a partner API per result instead of using a batch call.
- A failing webhook gets retried indefinitely, spawning numerous downstream tasks.
- An export with no record cap causes workers to read data, build files, and transfer gigabytes.

For each flow, compute the amplification factor:

\[
\text{Amplification} = \frac{\text{Maximum downstream consumption units}}{\text{Input requests}}
\]

For example, a campaign request generating 2,000 emails has an amplification of 2,000 messages/request. This is not necessarily a bug if the feature is meant for bulk messaging, but it requires quotas and approvals commensurate with that scale.

### 1.3. Modeling cost for each use case

For each endpoint capable of triggering paid services, record:

- Maximum units a single request can generate.
- Estimated unit cost and pricing source.
- Number of downstream calls and maximum retries.
- Number of tenants/users able to call concurrently.
- Completion time and reserved resources.
- How cancellations, quota refunds, or uncertain outcomes are handled.
- Maximum hourly/daily/monthly consumption and budget owner.

Do not measure average cost alone. Designs must withstand reasonable worst cases: maximum payload sizes, high concurrency, slow providers, retries, and intentional repeated calls.

## 2. Building multi-dimensional quotas and budgets

Rate limits and quotas solve different problems. Rate limits cap request frequency over a time window; quotas cap total usage volume; budgets cap estimated cost or allowed monetary spend. A request can stay under the rate limit yet exceed quotas if it generates many messages or large files.

### 2.1. Choosing the right enforcement scopes

A policy typically needs to combine multiple dimensions:

| Limit dimension | Example | Purpose |
|---|---|---|
| IP / network | 20 requests/minute/IP | Curb simple bots and anomalous traffic |
| Principal / user | 5 OTP sends/hour/user | Restrict abuse by a single account |
| Tenant | 10,000 emails/day/tenant | Protect organizational budgets and quotas |
| Endpoint/action | 3 resends/10 minutes | Cap sensitive actions |
| Recipient / destination | 3 OTPs/hour/phone number | Prevent concentrating cost on one target |
| API key / client | 100 requests/minute/client | Limit integrations or workloads |
| Provider | 500 requests/minute to provider | Protect partner quotas and relationship |
| Global budget | Daily service spend ceiling | Cap system-wide financial exposure |

Never use one dimension as a catch-all. Overly low IP limits block legitimate users behind NAT; tenant-only limits allow a single user to drain the tenant's budget. Combining user, tenant, and destination limits contains blast radius across levels.

### 2.2. Distinguishing rate limits, quotas, and budgets

| Mechanism | Measures | Example | On breach |
|---|---|---|---|
| Rate limit | Requests or actions per time window | 10 OTP sends/hour | Temporary rejection, optionally `429` and `Retry-After` |
| Quota | Total usage units per cycle | 500 MB uploads/day | Reject or require quota increase workflow |
| Budget | Estimated cost per cycle | 50 USD/day for SMS | Halt, degrade service, or require approval |
| Concurrency limit | Active running tasks | Max 3 concurrent exports/tenant | Queue or reject cleanly |
| Size/complexity limit | Payload size or complexity | 20 MB/file, 100 recipients/request | `413` or validation error |

Enforce limits as early as possible before the cost-incurring point. For example, validate recipient count before enqueuing emails; verify file size before processing; reserve budget before calling the provider.

### 2.3. Using hard limits and soft limits

**Hard limits** block actions once reached. Use them for security caps, provider quotas, OTP counts, file sizes, or committed maximum budgets.

**Soft limits** emit alerts or require confirmation when approaching a threshold. Use them for budget warnings, abnormal usage spikes, or near-quota consumption.

For example, alert at 70% and 90% of budget, then stop at 100%. These percentages are illustrative; actual thresholds depend on burn rate, usage reporting lag, and acceptable loss.

Do not alert only after bills have spiked. Tracking burn rate and forecasting threshold breaches enables action before budgets are exceeded.

### 2.4. Reserving and settling usage

For actions with downstream costs, reserve an amount of quota or budget before execution. Upon completion, settle according to actual usage; upon confirmed failure prior to consumption, release the reservation.

General flow:

```mermaid
flowchart TD
    A[Authenticated request] --> B[Check policy and estimate usage]
    B --> C{Sufficient quota and budget?}
    C -->|No| D[Reject / alert]
    C -->|Yes| E[Atomically reserve usage]
    E --> F{Reservation succeeded?}
    F -->|No| D
    F -->|Yes| G[Execute task or call provider]
    G --> H{Usage outcome known?}
    H -->|Yes| I[Settle actual usage]
    H -->|Uncertain| J[Mark pending reconciliation]
    I --> K[Audit and update metrics]
    J --> K
```

Reservations need a unique ID, expiration time, and state so crashed workers do not hold quota forever. If a provider times out and may have processed the request, do not automatically release the reservation as if no cost occurred. Move the transaction to `UNKNOWN` or `PENDING_RECONCILIATION`, then reconcile via idempotency keys, provider status APIs, or usage reports.

### 2.5. Atomic quota updates

Two concurrent requests can both read "one unit remaining" and both proceed. Checking and reserving must be a single atomic operation at the quota store—for example, a database transaction with row locking, a conditional update, or an atomic Redis/Lua operation.

Illustrative SQL:

```sql
UPDATE tenant_usage
SET reserved_units = reserved_units + :units
WHERE tenant_id = :tenant_id
  AND period_start = :period_start
  AND consumed_units + reserved_units + :units <= quota_units;
```

The application proceeds only if the updated row count equals 1. Execute this in an appropriate transaction, handling periodic bucket creation, quota resets, and transaction retries. For monetary budgets, store minor units (such as cents) or exact decimals; never use floating-point math for money.

## 3. Email controls

Email can be abused to spam recipients, drain sending allowances, or damage domain reputation. Endpoints for invitations, password resets, email verification, invoices, and campaigns need distinct policies due to differing sensitivity and scale.

### 3.1. Limiting recipients and fan-out

- Cap maximum recipients per request and per tenant per period.
- Limit emails sent to the same address within a short window.
- Limit active campaigns and queued messages.
- For bulk emails, require dedicated feature permissions, volume confirmation, and appropriate approval workflows.
- Never allow arbitrary notification endpoints to act as open relays to arbitrary addresses if the business case does not require it.
- Cap attachments, total message size, and attached file count.

Bulk requests should validate recipient count after normalization and deduplication. Never trust a client-supplied `recipientCount`; the server counts the validated list itself. For large lists, create a quota-bound campaign/job instead of holding an HTTP request open for synchronous sending.

### 3.2. Controlling identity and recipient addresses

For transactional emails like password resets or address verification, the recipient must come from the account or a server-verified workflow. Never let callers pass arbitrary emails to a password reset endpoint and turn the service into a spam tool.

For marketing campaigns or bulk notifications, verify audience management permissions, consent status, suppression lists, unsubscribes, and tenant sending policies. Never bypass unsubscribes or bounce/complaint flags simply because a tenant has remaining budget.

### 3.3. Preventing duplicates and resend abuse

Email sends can duplicate due to repeated user clicks, client retries, or webhook redeliveries. Use idempotency keys bound to principal, tenant, and action; store delivery status and provider message IDs to recognize prior processing.

Idempotency should not rely solely on matching request bodies over a short window. Define key scope, retention duration, and handling when the same key is reused with a different payload. If the payload differs, return a conflict error instead of sending again.

### 3.4. Protecting queues and domain reputation

Monitor queue depth, bounce rates, complaint rates, rejections, suppressions, and sending rates per tenant/domain. If bounces or complaints exceed thresholds, pause campaigns or domains per policy to protect sender reputation. Enforce rate limits at workers and provider adapters, not solely at the API gateway.

Do not endlessly retry permanently rejected emails (e.g., invalid addresses). Separate transient errors from permanent errors; route permanent errors to a dead-letter queue or failed state for handling, and retry transient errors within strict bounds.

## 4. SMS and OTP controls

SMS pricing varies by country, carrier, and segment count. Long messages or Unicode characters can split one message into multiple segments and multiply costs. OTP flows are a common target for SMS pumping, where attackers repeatedly trigger codes to high-cost phone numbers or number ranges.

### 4.1. Multi-dimensional limits

For OTP-sending endpoints, consider simultaneously enforcing:

- Sends per user/account over short windows and daily cycles.
- Sends per E.164-normalized phone number.
- Sends per IP, device/session, and tenant.
- Sends per country, prefix, or risk tier.
- Cooldowns between sends and resend caps per challenge.
- Total SMS segments and budget per tenant/provider.

Never use IP as the sole key because attackers rotate IPs while legitimate users share IPs. Never use raw phone numbers as log keys; use HMAC with a securely managed secret to generate stable rate-limit bucket identifiers without logging real numbers.

### 4.2. Checking countries and allowed destinations

Enable only countries and route types required by the product. If the business does not support a country, reject before calling the provider. Require additional verification or CAPTCHA/risk checks when traffic originates from high-abuse regions, while avoiding blocking legitimate users.

Never let clients pick arbitrary providers, sender IDs, or premium routes. The server selects routes from managed configuration and policy. Cap message length and calculate estimated segments before reserving budget.

### 4.3. Binding OTPs to purpose and preventing replay

OTPs must be bound to a specific challenge, account, verified phone number or policy-allowed destination, tenant, and explicit purpose such as login or transaction confirmation. One code must not work across multiple purposes. Enforce short expirations, cap failed attempts, and allow each valid challenge to be used only once. An OTP-sending endpoint must not let callers freely specify any phone number if the business flow requires sending to the number bound to the account.

When resending a code, define clearly whether the previous challenge is invalidated or remains valid during an overlap window. Never generate a new challenge on every retry of the same request. Use idempotency and challenge state to keep resends disciplined.

Responses must not reveal whether an account or phone number exists. For example, return the same neutral message for both registered and unregistered destinations while the server enforces appropriate sending policies.

### 4.4. Tracking SMS costs

Record actual segment counts, country, provider route, unit price applied at send time, and provider message ID where permitted. Reconcile against provider usage reports to spot discrepancies between estimates and actual billing. If providers bill more segments than estimated, update the cost model and message limits.

## 5. Storage and data transfer cost controls

Storage incurs costs for capacity, requests, versioning, replication, processing, and egress. A single upload can generate ongoing costs after the API returns `200`: virus scanning, OCR, thumbnails, indexing, replication, and downloads. Control the entire file lifecycle.

### 5.1. Pre-processing upload limits

- Limit request size and individual file size at the gateway, application, and storage policy.
- Limit file count, total request volume, and concurrent uploads per tenant.
- Allow only needed content types; verify magic bytes instead of trusting `Content-Type` or extensions.
- Cap decompressed size, entry count, and archive depth against zip bombs.
- Stream data with bounded memory; never read entire large files into RAM.
- Cap upload duration and processing time.
- Never accept arbitrary object keys from clients; generate keys inside the tenant namespace server-side.

For direct-to-storage uploads via signed URLs, reserve quota before issuing the URL, and restrict object key, method, size, and expiration. After upload, verify the object actually exists with expected size and checksum before settling usage. If the URL expires with no object uploaded, release the reservation after a safe grace window.

### 5.2. Downstream processing limits

A 10 MB compressed file can expand into gigabytes; an image can have massive pixel dimensions despite a small file size. Cap:

- Post-decompression size and archive entry counts.
- Image pixels/dimensions and decode time.
- PDF page counts, OCR pages, and format conversions.
- Thumbnail/preview counts and total output size.
- Runtime for malware scans, OCR, indexing, and processing workers.
- Reprocessing attempts on failure and dead-letter queue size.

Scan for malware and validate content before files are shared or enter broad-access pipelines. Invalid files must be quarantined or deleted per policy; never loop expensive processing infinitely.

### 5.3. Managing retention, versions, and lifecycle

Set retention policies by data category and business obligations. Clean up temporary files, previews, incomplete multipart uploads, and expired objects. Audit versioning, soft deletes, and replication, as they can make actual billed storage higher than user-visible storage.

Never delete legally or contractually required records solely to cut bills. Retention policies must align with legal, contractual, and recovery obligations, with auditing and proper authorization on deletions.

### 5.4. Controlling downloads and egress

- Limit download counts and bandwidth per user/tenant where appropriate.
- Issue short-lived signed URLs scoped strictly to the exact object and method.
- Never make object storage public by default.
- Restrict hotlinking or external URL sharing when business rules require it.
- Limit export sizes and re-download counts.
- Cache public assets at the CDN; never accidentally cache private tenant data.
- Track egress bytes per tenant and content type.

Downloads can incur major costs even at low request counts. Add byte-volume quotas in addition to request-count limits.

## 6. Third-party API controls

Third-party APIs may charge per request, token, record, compute duration, or plan tier. Costs escalate rapidly when one internal request calls a provider repeatedly, retries continuously, or lets users drive input complexity.

### 6.1. Controlling fan-out and batching

Count provider calls per business request. If an API returns 100 results and calls a provider individually for each, one request generates 100 calls. Use batch APIs, bulkheads, or caps on processed items; if batching is impossible, enforce explicit fan-out limits.

Never let clients pick arbitrary provider endpoints, URLs, models, tiers, or high-cost parameters without an allowlist and policy. The server must determine the provider operation from the use case, validate parameters, and compute a cost estimate before calling.

### 6.2. Timeouts, retries, and backoff

Retries can inflate costs and trigger retry storms when a provider is failing. Retry only likely-transient errors, with capped attempts, exponential backoff, and jitter. Honor `Retry-After` if provided. Never retry authentication, validation, or permanent business errors.

Set connection timeouts and overall request timeouts. A timeout does not mean the provider definitely skipped processing; if a request has side effects or incurs charges, require idempotency keys and query status before resending.

### 6.3. Idempotency and deduplication

For billable operations like creating shipments, payments, sending messages, or calling AI APIs, pass an idempotency key if the provider supports it. Store mappings between the internal key, provider request ID, and result. Scope keys to tenant, principal, operation, and payload hash.

If the provider lacks idempotency support, build a server-side deduplication layer and define handling for uncertain states. Never automatically retry an operation that may have succeeded solely because the client missed the response.

### 6.4. Circuit breakers and bulkheads

Circuit breakers halt calls to a provider when error rates or latency cross thresholds; bulkheads cap concurrent requests so a slow provider cannot tie up all service threads/connections. When a circuit opens, return a controlled error, serve cached data if suitable, or queue according to policy.

Never use fallbacks that trigger another unbounded chain of providers. Fallbacks need their own cost budgets and must preserve all authorization checks.

### 6.5. Caching and result reuse

Caching reduces costs for reference data or reusable outputs. Cache keys must include all parameters affecting the output plus tenant/security scope when data is partitioned. Never share tenant A's private results with tenant B.

Set TTLs matching data freshness, implement invalidation, and prevent cache stampedes when many requests expire together. Use single-flight or short locks to coalesce concurrent requests for the same key. Never cache sensitive results if policy forbids it.

## 7. Designing a quota service and cost ledger

For systems with multiple resource types, establish a unified mechanism to check quotas and record usage. Not every workflow needs a single shared table or service, yet semantics for reserve, settle, release, and audit should remain consistent.

### 7.1. Suggested data model

A simple model may include:

| Record | Key fields | Purpose |
|---|---|---|
| Quota policy | `tenant_id`, `resource_type`, `period`, `limit_units`, `hard_limit` | Permitted usage level |
| Usage reservation | `reservation_id`, `tenant_id`, `actor_id`, `resource_type`, `reserved_units`, `status`, `expires_at` | Hold quota before execution |
| Usage ledger | `event_id`, `reservation_id`, `provider`, `actual_units`, `unit_cost`, `currency`, `occurred_at` | Record actual usage and reconcile |
| Idempotency record | `tenant_id`, `operation`, `key_hash`, `payload_hash`, `result_ref`, `expires_at` | Prevent duplicate processing |
| Budget alert | `tenant_id`, `resource_type`, `threshold`, `sent_at` | Track and suppress duplicate alerts |

Never store provider API keys or secrets in the ledger. `unit_cost` should capture the applied price and pricing source at recording time; if providers bill in small currency fractions, use exact numeric types and store the currency.

### 7.2. Reservation states

A suggested state machine:

```mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> SETTLED: Provider usage confirmed
    RESERVED --> RELEASED: Confirmed no consumption
    RESERVED --> EXPIRED: No execution before expiry
    RESERVED --> UNKNOWN: Timeout / outcome uncertain
    UNKNOWN --> SETTLED: Reconciliation found usage
    UNKNOWN --> RELEASED: Reconciliation confirmed no usage
    EXPIRED --> [*]
    RELEASED --> [*]
    SETTLED --> [*]
```

Never allow the same reservation to be settled or released multiple times. State transitions must be idempotent and audited. For `UNKNOWN`, do not immediately restore the full budget until reconciled or until a policy-defined processing window expires; otherwise, attackers can exploit timeouts to consume repeatedly without ledger accounting.

### 7.3. Separating usage by tenant and actor

Tenant ledgers support organizational quotas and chargebacks; actor ledgers detect individual users or API keys exhibiting abnormal consumption. Additional dimensions like endpoint, provider, country, model, or operation can be logged. Collect only needed dimensions and avoid putting sensitive personal data into high-cardinality metric labels.

If a tenant is contractually permitted overages, clearly record overage levels, approver, and alerts. Never allow limits to increase automatically via requests from that tenant itself.

## 8. Handling near-threshold and exceeded limits

When usage approaches budget, the system needs clear behavior so users and operators know what happens next.

Options:

- Reject new cost-incurring requests while preserving essential tasks by priority.
- Throttle processing or queue with bounded depth and wait times.
- Reduce output quality or size if business rules allow and the contract documents it.
- Serve cached or stale results within published freshness bounds.
- Require tenant admins to raise quotas or approve additional budget.
- Temporarily lock high-risk actions while keeping essential security flows like account reset/recovery under separate policies.

Never let a single global budget halt all tenant activity. Split budgets by resource type and priority—for example, halting marketing campaigns while keeping security emails on a reserve quota. Reserve quotas also need caps so they do not become a bypass path.

### 8.1. Error codes and response payloads

The contract should distinguish scenarios:

| Code | Potential meaning | Additional info |
|---|---|---|
| `413` | Payload or file too large | Size limit if safe to disclose |
| `429` | Rate limit or rate-based quota | `Retry-After` when retryable |
| `409` | Idempotency or task-state conflict | Stable error code for client handling |
| `422` | Parameters or counts violate business rules | Validate before calling providers |
| `503` | Provider or resource subsystem temporarily unavailable | Retry per guidance, avoiding retry storms |

Budget exhaustion is not always identical to a rate limit. You can use `429` for periodic quotas or a dedicated business error code in the error body; what matters is a stable contract that discloses no internals. Never return remaining budget balances or tenant billing details to unauthorized principals.

## 9. Java/Spring example: reserving before sending SMS

The example below illustrates key boundaries. Interfaces and repositories are conceptual to demonstrate design; adapt transactions, persistence, and provider clients to your application.

```java
public record SmsRequest(
        UUID challengeId,
        String idempotencyKey
) {}

public record OtpDispatch(
        String verifiedPhoneE164,
        String purpose,
        String otpCode
) {}

public record UsageReservation(
        UUID id,
        UUID tenantId,
        UUID actorId,
        long reservedSegments
) {}
```

The service verifies permissions and limits before calling the provider:

```java
@Service
public class SmsService {
    private final SmsPolicy policy;
    private final OtpChallengeService challenges;
    private final UsageQuotaService quota;
    private final SmsProvider provider;
    private final SmsRequestRepository requests;

    public SmsService(
            SmsPolicy policy,
            OtpChallengeService challenges,
            UsageQuotaService quota,
            SmsProvider provider,
            SmsRequestRepository requests) {
        this.policy = policy;
        this.challenges = challenges;
        this.quota = quota;
        this.provider = provider;
        this.requests = requests;
    }

    public SmsResult sendOtp(SmsRequest request, CurrentPrincipal principal) {
        OtpDispatch dispatch = challenges.prepareDispatch(request.challengeId(), principal);
        String normalizedPhone = PhoneNumbers.toE164(dispatch.verifiedPhoneE164());
        policy.requireOtpAllowed(principal, dispatch.purpose());
        policy.requireDestinationAllowed(principal, normalizedPhone);

        String payloadHash = SmsHashes.hash(request.challengeId(), dispatch.purpose());
        return requests.executeIdempotently(
                principal.tenantId(),
                principal.id(),
                request.idempotencyKey(),
                payloadHash,
                () -> sendReserved(normalizedPhone, dispatch, principal)
        );
    }

    private SmsResult sendReserved(
            String phone,
            OtpDispatch dispatch,
            CurrentPrincipal principal) {
        String message = SmsTemplates.otp(dispatch.otpCode());
        long estimatedSegments = SmsCostEstimator.estimateSegments(message);

        UsageReservation reservation = quota.reserve(
                principal.tenantId(),
                principal.id(),
                "SMS_SEGMENT",
                estimatedSegments);

        try {
            SmsProviderResult result = provider.send(phone, message);
            quota.settle(reservation.id(), result.actualSegments(), result.providerMessageId());
            return SmsResult.accepted(result.providerMessageId());
        } catch (ProviderOutcomeUnknownException ex) {
            quota.markUnknown(reservation.id(), ex.correlationId());
            throw new SmsPendingException("SMS outcome is being reconciled");
        } catch (ProviderRejectedException ex) {
            // Release only when the provider confirms the request was rejected with no charge.
            quota.release(reservation.id(), ex.code());
            throw ex;
        }
    }
}
```

Key takeaways:

- `CurrentPrincipal` holds verified tenant and actor; the request body must never choose the tenant.
- `OtpChallengeService` confirms the challenge belongs to the principal/tenant, is still valid, and retrieves the verified recipient number from server data.
- `requireOtpAllowed` enforces feature permissions and OTP flow policies.
- Normalize phone numbers server-side before evaluating rate limits and country rules.
- Idempotency records bind to tenant, actor, operation, and payload hash.
- Quota is reserved before calling the provider.
- Uncertain provider timeouts transition to `UNKNOWN` rather than releasing quota immediately.
- Release reservations only when the provider confirms a non-billable rejection; uncertain errors must go through reconciliation.
- `actualSegments` comes from provider responses or reconciliation, never from client claims.

In production code, never hold a database transaction open while waiting on provider network I/O. Split reservation/idempotency creation, provider calls, and settlement into short transactions using intermediate states and reconciliation workers. Provider calls must have timeouts, concurrency limits, and idempotency if supported.

## 10. Security testing and cost controls

Tests must verify valid requests, abusive requests, concurrency, and uncertain states. Mock providers help count calls and simulate timeouts, yet integration tests against a real quota store are still needed to verify atomicity.

### 10.1. Resource test matrix

| Scenario | Check | Expected result |
|---|---|---|
| User exceeds rate limit | Send many requests in window | Excess requests blocked, zero provider calls |
| Tenant out of quota | Remaining quota is 0 or insufficient | No reservation, no new usage incurred |
| Concurrent requests | Multiple requests reserve last units simultaneously | Only units within quota reserve successfully |
| Repeated idempotency | Same key, same payload | Returns stored result, no second send |
| Conflicting idempotency | Same key, different payload | Conflict rejected, zero provider calls |
| Uncertain provider timeout | Provider may have received request | Reservation transitions to `UNKNOWN`, handled by reconciliation |
| Confirmed provider rejection | Validation/reject before billing | Releases reservation per verified semantics |
| Retry storm | Provider fails continuously | Bounded retries, backoff, circuit breaker opens |
| Cross-tenant quota | User A submits request targeting tenant B | Does not consume B's quota or budget |
| Bulk fan-out | List exceeds maximum | Rejected before enqueue or provider call |
| Oversized storage upload | Content-Length or stream exceeds limit | Stops upload/processing, no excess output created |
| Archive bomb | Small compressed file expanding massively | Blocked by expanded size/entry/depth limits |
| Repeated downloads | Same file downloaded repeatedly | Egress quota and audit applied |
| Budget threshold | Usage hits alert/hard-stop thresholds | Alert fires once per policy; hard stop enforces |

### 10.2. Verifying side effects and provider calls

For every quota-rejected request, confirm:

- Zero provider calls.
- No unintended messages/jobs enqueued.
- No orphaned reservations or corrupted usage ledgers.
- No emails/SMS/files created.
- No deductions from another tenant's quota.
- No exposure of private billing or usage data of other tenants.

For failures after a provider receives a request, test `UNKNOWN` states and reconciliation. Confirm workers do not resend an already successful transaction simply because the first call timed out.

### 10.3. Concurrency testing

Spawn multiple threads sending concurrent requests when only a few quota units remain. Results must guarantee:

\[
\text{Consumed} + \text{Reserved} \leq \text{Quota}
\]

Test worker crashes after reservation, after provider call, and before settlement. Job re-execution must be idempotent without double-counting usage. Tests should run against real test databases/Redis rather than mocking atomic operations.

### 10.4. Storage and third-party testing

- Upload payloads exceeding `Content-Length` or chunked streams past the limit.
- Upload spoofed MIME types, corrupted files, deeply nested archives, and files expanding past quotas.
- Submit expired signed URLs, wrong methods, wrong objects, or URLs belonging to another tenant.
- Call endpoints triggering fan-out past maximums.
- Simulate providers returning `429`, `5xx`, timeouts, malformed schemas, or usage exceeding estimates.
- Verify retries follow `Retry-After`, backoff, and jitter; circuit breakers stop flooding the provider.
- Verify cache keys never share tenant-private results; validate invalidation and TTLs.

## 11. Monitoring usage and anomaly detection

Rate limits stop bursts immediately; monitoring catches trend shifts and discrepancies between internal usage and provider bills.

Monitor at a minimum:

- Email/SMS counts and segments by tenant, actor, endpoint, country, and provider.
- Estimated cost, actual usage, open reservations, and `UNKNOWN` reservations.
- Stored GB, object counts, version counts, upload/download bytes, and egress.
- Provider calls, average/max fan-out, latency, timeouts, retries, and circuit state.
- Queue depth, oldest message age, dead-letter count, and worker concurrency.
- SMS/email bounce/complaint rates, OTP resends, and unusual new destinations.
- Usage-to-budget ratio, burn rate, and provider reconciliation discrepancies.

Base alerts on both absolute thresholds and baselines. A small tenant jumping from 2 to 200 SMS may warrant attention despite low absolute volume; a 5% rise for a large tenant may be normal. Avoid unbounded-cardinality metric labels like email addresses, phone numbers, or user IDs. Use aggregate metrics alongside access-controlled logs for investigation.

### 11.1. Audit trail

For cost-incurring actions, audit events should record:

- Actor/service, tenant, and operation.
- Resource type, estimated units, and actual units.
- Reservation ID, idempotency key hash, and provider request ID.
- Policy decision: allowed, denied, throttled, or pending.
- Cost estimate, currency, pricing source, and timestamp.
- Correlation ID linking requests, workers, and provider callbacks.

Never record API keys, access tokens, OTPs, sensitive email/SMS bodies, or full signed URLs. Protect audit read access and set appropriate retention. Audit trails must enable reconciliation without becoming a secret store.

### 11.2. Reconciliation with providers

Periodically reconcile the internal usage ledger against provider usage reports or invoices. Investigate discrepancies caused by segment counts, retries, rounding, currency conversions, timezones, timed-out requests that succeeded, or providers billing in different units.

If providers send usage callbacks, verify signatures, prevent replays, and process idempotently. Never update tenant budgets based on unauthenticated webhooks. When detailed usage events are unavailable, reconcile periodic totals and retain source snapshots with capture timestamps.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rate limiting by IP only | Single user rotates IPs or many users share an IP | Combine actor, tenant, destination, and provider limits |
| Counting requests instead of billable units | One request generates thousands of messages or GB | Count recipients, segments, bytes, records, tokens, and fan-out |
| Checking quota and reserving separately | Concurrent requests exceed quota | Reserve atomically |
| Retrying all errors | Retry storms and duplicate billing | Classify errors, cap retries, use backoff and idempotency |
| Refunding quota immediately on timeout | Provider may have processed and billed | Use `UNKNOWN` state and reconciliation |
| Letting clients choose arbitrary providers/routes | Redirects to expensive or out-of-policy routes | Server-side allowlists and routing policies |
| Unbounded recipients/SMS destinations | Spam and SMS pumping | Limit by user, tenant, destination, and country |
| Limiting file uploads only | Costs occur during preview/OCR/egress | Cap downstream processing and downloads too |
| Infinite retention | Storage and versions grow indefinitely | Controlled lifecycle, cleanup, and retention |
| Not separating budgets by service type | One flow drains budget from essential flows | Budget by resource type and priority |
| Skipping provider reconciliation | Invoices diverge wildly from internal usage | Periodic reconciliation and discrepancy alerts |
| Logging full request/provider payloads | Leaks OTPs, emails, phone numbers, or secrets | Redaction, minimal audits, and access control |

## 13. Pre-release review checklist

- [ ] Every endpoint has a defined cost model and maximum fan-out factor.
- [ ] Rate limits, quotas, budgets, concurrency, and size limits are clearly distinguished.
- [ ] Limits apply by actor, tenant, endpoint, destination, and provider where appropriate.
- [ ] Quota checks and reservations execute atomically.
- [ ] Reservations have expiration, states, idempotent settle/release, and reconciliation.
- [ ] Emails enforce limits on recipients, bulk size, attachments, resends, and suppressions.
- [ ] SMS enforces limits by phone number, user, tenant, country, segments, and resends.
- [ ] OTPs bind to challenge, account, purpose, and expiration; replay is prevented.
- [ ] Uploads cap bytes, file count, expanded size, processing time, and output.
- [ ] Storage uses tenant namespaces, restricted signed URLs, retention, and lifecycle rules.
- [ ] Downloads/egress are metered by bytes and protected against unintended sharing.
- [ ] Third-party APIs enforce timeouts, concurrency limits, retries/backoff, idempotency, and circuit breakers.
- [ ] Cache keys reflect tenant/security scope with proper TTLs/invalidation.
- [ ] Provider secrets never appear in code, responses, metrics, or logs.
- [ ] Tests verify quota exhaustion, concurrency, idempotency, timeouts, side effects, and cross-tenant isolation.
- [ ] Dashboards/alerts monitor usage, budgets, queues, provider errors, and anomalies.
- [ ] Usage ledger is reconciled against provider reports/invoices.

## Conclusion

Email, SMS, storage, and third-party API costs must be treated as part of the API attack surface. Good design meters true consumption units, enforces multi-dimensional limits, reserves quota atomically before incurring costs, prevents duplicate processing, and controls retries/fan-out. Combining per-tenant budgets, provider caps, storage lifecycles, auditing, and reconciliation prevents abuse while keeping essential business flows operational.
