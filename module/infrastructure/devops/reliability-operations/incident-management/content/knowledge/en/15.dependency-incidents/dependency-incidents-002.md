# Distinguishing Provider Failures from Application Integration Failures

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** At 09:08, buyers cannot complete prepaid payments. Checkout's dashboard logs numerous **504 Gateway Timeout** errors, and Payment Adapter logs show “upstream request timeout.” An engineer proposes routing all payments to provider B, assuming provider A is down. However, A's status page still shows normal; a few minutes earlier the application team shortened the SDK timeout and changed connection settings to route through an egress gateway. Meanwhile, several customers report being charged without receiving an order code.

In this situation, **a timeout on the path calling a provider does not automatically prove the provider caused the failure**. Timeouts can arise from DNS, network connectivity, TLS, proxies, client timeout budgets, connection pools, SDKs, retries, quotas, lost responses, or slow provider-side processing. A transaction may even have been **approved at the provider while the response never reached the application**, making decisions to retry or switch providers dangerous.

In **DEVOPS_INCIDENT_MANAGEMENT**, the goal is not to find someone to blame, but to **quickly pinpoint the point of degradation, protect user outcomes, and choose safe interventions**. The team must declare and classify the incident by impact, establish Incident Command when needed, investigate using independent evidence, mitigate safely, verify recovery, communicate honestly, and feed findings into a blameless postmortem.

**Learning outcomes:** After this lesson, learners will be able to:

1. Distinguish **provider platform failures**, **connectivity path failures**, **configuration/account failures**, **SDK/adapter failures**, and **application business-logic handling failures**.
2. Clearly separate **where an error is observed** from **where it originated or was amplified**.
3. Analyze 4xx, 429, 5xx, timeouts, TLS/DNS errors, webhooks, and business outcomes without misattributing based solely on status codes.
4. Collect signals across consumer, network, provider, and user-journey layers, including data freshness and coverage.
5. Design controlled comparisons across region, version, tenant, endpoint, cohort, and account without introducing dangerous side effects.
6. Recognize **unknown transaction state** timeouts and prevent duplicate retries/charges using idempotency and reconciliation.
7. Mobilize the right service owners, integration owners, platform/network teams, security/data owners, and vendor liaisons; file evidence-backed support requests.
8. Select mitigations, communications, and recovery criteria based on user and data impact rather than provider status alone.

## 1. Two different questions: “Who operates it?” and “Where is the fault?”

When an application calls an external API, at least two questions must be separated:

- **Boundary of responsibility:** Which components are operated by the provider, which are custom-written/configured by our organization, and which are shared responsibility?
- **Location and mechanism of degradation:** Which part is generating the deviation, what conditions triggered it, and is the failure spreading through internal mechanisms?

For example, a business calls an external payment API through an internally developed adapter. **Payment Provider** is an external dependency, yet **SDK/config, timeout budgets, retry policies, idempotency mapping, and Order Database persistence** sit inside the company's integration scope. The exact same “payment timeout” symptom can originate at any layer in the chain.

| Commonly heard statement | What it actually proves | What it does NOT prove |
| --- | --- | --- |
| “Calls to PSP returned 504” | Some component on the request path returned 504 or the app mapped an error to 504 | Whether the PSP itself generated 504 or is broken |
| “PSP status page is green” | The provider has not published a matching outage at the level they report | That our specific endpoint, tenant, account, or region is healthy |
| “Both Checkout and Subscription are failing” | There is cross-product correlated impact | That the vendor is the cause rather than a shared adapter, quota, or egress |
| “Rolling back the SDK lowered the error rate” | Strong evidence of the change's effect under observed conditions | That all prior errors were SDK bugs or no pending transactions remain |
| “Provider confirmed it processed the request” | Provider has a record of a request under that reference | That our order, fulfillment, and customer-facing state are accurate |

**Principle:** Operational attribution must rest on **facts and actual boundaries**; never treat the word “external” as a root-cause conclusion. During an incident, say “**suspected fault on the PSP-A call path; currently distinguishing provider, egress, and adapter**” rather than immediately announcing “PSP-A is having an outage.”

## 2. Multi-layer model of an integrated transaction

To isolate faults, map the **complete path** from user intent to business outcome.

~~~mermaid
flowchart LR
    U["User / client"] --> E["Edge / API Gateway"]
    E --> A["Business application"]
    A --> D["Adapter / SDK"]
    D --> P["Proxy / Egress"]
    P --> N["DNS + TLS + Network"]
    N --> V["Provider API"]
    V --> VP["Provider processing / ledger"]
    A --> DB["Internal data / orders"]
    V -.->|"Callback / webhook"| W["Webhook receiver"]
    W --> DB
    DB --> O["Business outcome for user"]
~~~

This diagram illustrates the request/data flow, **not a single-edge-type dependency graph**. Webhooks may arrive after the initial response and travel over different network/control paths. Real systems also involve auth, token signing, queues, transaction outboxes, fraud checks, and reconciliation sources.

### 2.1. Layer-by-layer responsibility table

| Layer | Typically managed by | Failure examples | Evidence and discriminators |
| --- | --- | --- | --- |
| **Client / business API** | Internal product/service owner | Malformed requests, validation, user retries | Journey SLIs, request IDs, version/cohort, business result |
| **Adapter / SDK** | Internal integration owner | Serializer, timeout, parser, mapping exceptions, bad idempotency | Adapter error origin, deploy/version, structured spans, unit/contract tests |
| **Proxy / egress** | Platform/network owner or managed responsibility | Egress blocked, NAT exhaustion, connection reset | Gateway telemetry, routes, source IPs, regions, pool metrics |
| **DNS / TLS / network** | Combined internal/network/provider | DNS failures, cert chain, SNI mismatch, handshake timeout | Resolver metrics, TLS error class, endpoints, network reachability |
| **Auth/quota/account config** | Company account and provider policy | Invalid/expired tokens, 401/403, 429, tenant quota | Auth error category, credential rotation time, quota & account metrics |
| **Provider front door** | Provider | API 5xx, service throttling, endpoint outage | Response headers/IDs, provider metrics/status/support confirmation |
| **Provider backend** | Provider | Slow processing or asynchronous transaction commit | Provider transaction reference, ledger/query status, vendor incident |
| **Callback/webhook** | Provider emits, application receives and processes | Delayed callbacks, signature verification failure, dead consumer | Delivery attempts, receiver logs, signature/clock checks, queue lag |
| **Internal persistence** | Application and data owner | Failed commit, wrong transaction mapping, missing record | DB commit logs, invariants, idempotency & reconciliation |

**Some layers have multiple owners.** For instance, Cloud NAT is a managed service, yet its configuration, quotas, and consumer usage patterns are internally owned. The catalog should therefore list **vendor owner**, **integration owner**, and **shared platform owner** separately alongside live on-call routes.

### 2.2. Where an error is reported is not necessarily where it was caused

If the provider backend is slow, the adapter may time out and emit 503 to Checkout. If the adapter uses too short a timeout, a healthy provider is turned into an “upstream failure.” If the network drops the connection **after the provider commits**, the client logs a timeout even though the transaction succeeded. If Order Database fails to commit, the user has no order even though the provider approved payment.

Therefore, record at least three facts:

1. **Observation point:** Who saw the error—client, gateway, adapter, or provider?
2. **Error origin (if verifiable):** Who generated the status/exception or closed the connection?
3. **Business outcome:** Did the final operation end up correct, failed, delayed, or **unknown**?

Do not collapse a single HTTP status code into the final business outcome when multiple commit steps exist.

## 3. How do actual provider-side failures manifest?

A **provider-side incident** is a degradation in a capability operated externally, not necessarily announced on a status page right away. Common manifestations include:

- An API endpoint returns 5xx or elevated timeouts in a specific region/tenant.
- Provider backend or storage becomes overloaded, slowing transaction status queries.
- Quotas/throttling from the provider's own platform change or capacity degrades.
- Provider webhook/callback delivery lags or breaks.
- One payment method, bank rail, or sub-product fails while other APIs stay healthy.
- The provider ships an incompatible certificate/API version violating prior commitments; this is an external change, though the integration must also check compatibility handling.
- An **internal dependency within the provider** fails without being directly observable by your organization.

Useful signals:

| Signal | Evidentiary value | Limitations |
| --- | --- | --- |
| Multiple independent consumers see the same error on the API/provider | Increases likelihood the cause lies on the shared path/provider | May still share network, DNS, credentials, or account |
| Vendor publishes an outage matching the endpoint/region/timeframe | Strong independent source for a provider-side issue | Does not prove every error on your side shares the same cause |
| Provider returns 5xx with a request ID and processing logs | Grounds to distinguish provider-emitted errors | Invalid requests/payloads could trigger a provider bug |
| Errors persist across multiple independent network regions | Reduces probability of a single egress issue | Regions may still share an account/quota |
| Only one payment method is affected across multiple apps | Suggests an issue in a provider product rail/method | Still check shared adapter mapping and routing |
| Provider query shows transaction accepted despite client timeout | Confirms provider-side state for that specific transaction | Does not confirm your internal order/fulfillment completed |

**No single piece of evidence applies in every case.** Conclusions must note confidence, scope, and facts that could falsify the hypothesis.

## 4. Application integration failures are not just “code bugs”

An **integration-side incident** can stem from code, config, API usage, schemas, permissions, networking, data, or internal handling mechanisms:

| Category | Symptoms | Potentially related changes/behaviors |
| --- | --- | --- |
| **SDK/version/serialization** | Rejected payloads, response parse failures, errors only in new release | SDK upgrade, changed field/enum, content type |
| **Timeout budget and connection management** | Many timeouts without matching provider latency | Overly short timeout, small pool, keepalive/HTTP2 config, resource exhaustion |
| **Retry/idempotency** | QPS multiplies, duplicate transactions, provider 429 | Unbounded retries, failing to preserve key across attempts |
| **Credentials/IAM** | 401/403 or authentication failure | Expired token, wrong scope, rotation, wrong account |
| **Quotas/account plan** | 429/throttling for one tenant | Clients sharing keys, new batch consuming quota |
| **DNS/TLS/network** | Handshake/connect failure, errors by region/node | DNS cache, egress ACL, proxy, trust store, mTLS config |
| **Request semantics** | Provider returns valid contract errors | Wrong currency, timestamp, amount, locale, unsupported method |
| **Webhook ingestion** | Provider sends callbacks but internal state stays unchanged | Signature validation, endpoint 404, consumer backlog, DB commit |
| **Application persistence** | Provider approved yet order not created | Transaction boundaries, DB timeout, race, outbox gap |
| **Circuit breaker/fallback** | Most requests fail fast even after provider recovers | Circuit fails to probe/close properly, fallback lacks data |

**Integration failures can happen without a new deployment.** Credential expiry, certificate rotation, traffic-driven quota hits, DNS TTLs, load balancer settings, or provider changes can trigger failures in existing code.

### 4.1. Avoiding reverse blame

Even when an adapter clearly mishandles errors, the provider may have changed behavior or experienced a concurrent incident. Investigations should distinguish:

- **Trigger:** the initiating event, e.g., provider latency spike.
- **Amplifier:** client-side amplification mechanism, e.g., retry storm.
- **Latent weakness:** pre-existing design gap, e.g., missing transaction reconciliation.
- **User outcome:** actual impact, e.g., charged without an order.

A good postmortem can record **both the vendor fault and insufficient integration resilience** without blaming individuals or turning fault assignment into the primary goal.

## 5. Classifying symptoms by layer rather than attributing from a single status code

### 5.1. Observation map

| Symptom | Potentially provider-side | Potentially integration-side | Priority discriminating checks |
| --- | --- | --- | --- |
| **401 Unauthorized** | Provider token service/scope policy changed | Expired key, wrong env, invalid token | Account, auth scope, rotation, response origin |
| **403 Forbidden** | Provider-side rule changed | Wrong role, IP allowlist, tenant mapping | Error subtype, policy/config history |
| **400/422** | Unexpected API contract change or provider bug | Invalid payload, schema/enum/amount | Contract tests, sanitized sample, version |
| **404** | API endpoint vanished or provider routing error | Wrong URL, path, version, environment | Endpoint config, release/change history |
| **409 Conflict** | Provider concurrency/idempotency rules | Duplicate request or invalid state | Idempotency key, status query, contract semantics |
| **429 Too Many Requests** | Provider throttling/quota incident | Client retries, shared quota, excessive burst | Limit headers, quota usage, per-client attempt rate |
| **5xx** | Provider internal/service unavailable | Adapter/gateway generating 5xx, bad request triggering bug | Separate response hop, provider IDs, traces |
| **504/timeout** | Slow provider processing | Egress/DNS/pool/timeout budget failure | DNS/connect/TLS/read timings, provider status |
| **TLS error** | Provider certificate/cipher issue | Client trust store, clock, SNI, proxy intercept | Handshake class, cert chain, source/destination |
| **Webhook missing** | Slow provider delivery queue | Bad callback URL/firewall/ACK/signature/consumer | Delivery reports and receiver metrics |
| **Business mismatch** | Provider recorded wrong state or delayed settlement | Mapping/DB/outbox/reconciliation failure | Authoritative sources on both sides, transaction IDs |

**4xx codes usually indicate an invalid request under a contract**, yet there is no absolute rule that “4xx is always app error” or “5xx is always vendor error.” Different APIs and proxies assign codes differently; read the contract docs and know which hop emitted the response.

### 5.2. Checking the origin of HTTP codes

Suppose a client reports **504**. Verify in order:

1. Did **our own edge/load balancer** emit 504 because the upstream app was slow?
2. Did the **application itself** convert an SDK exception into a 504?
3. Did the **egress proxy** time out connecting to the provider?
4. Did the provider **actually return HTTP 504**, with a provider response body/headers/request ID?
5. If there was no response, it is a **transport timeout** and should not be mislabeled as a provider HTTP status.

Record an **error_origin** field such as `app`, `proxy`, `provider`, `transport`, or `unknown`. Lumping everything into `upstream_5xx` destroys your ability to locate where to investigate.

## 6. 4xx: Policy error, contract error, or business condition?

### 6.1. Do not treat legitimate business declines as outages

For example, a PSP declines cards for insufficient funds or locked accounts per valid rules; a rise in **declined** rate may reflect changing traffic mix rather than an API outage. Separate:

- **Transport/API failure:** unable to reach or receive a valid response.
- **Valid business decline:** provider returns a refusal grounded in product rules.
- **Protocol/contract violation:** invalid payload or authorization.
- **Unknown state:** uncertain whether processing occurred.

The denominator for measuring success rate must align with the journey definition. Do not lump valid card declines into infrastructure errors if the SLI is designed to exclude them; yet do not ignore anomalous declines that impact customers either.

### 6.2. Discriminating checks

| Fact | Suggested action |
| --- | --- |
| 401 spikes right after internal key rotation | Check credential versions and IAM permissions per runbook; do not declare vendor outage |
| 403 affects only one tenant | Check tenant/account, allowlist, scope, quota, and provider policy |
| 400/422 spikes in canary while stable is healthy | Check payload mapper, new fields, enums, and contracts |
| 409 on the same idempotency key | Query transaction status instead of creating a new charge |
| 4xx increases across all clients after provider change | Ask vendor to clarify contract/change; preserve evidence and versions |

Never “test with another production key” without authority; never put tokens in logs or vendor tickets. Use **safe data and approved scoped credentials** in tests.

## 7. 429 and quotas: Is the provider throttling or is the app flooding requests?

HTTP **429 Too Many Requests** can mean the provider's quota/safety controls are working **as designed**, while the excess load originates in the application.

### 7.1. Causes to consider

- Real user traffic exceeds capacity plan/account quota.
- SDK retries all errors, increasing **attempts per business operation**.
- Multiple services share one API key, tenant, or bucket limit.
- A new batch/background job competes for quota against critical transactions.
- Client ignores contract retry/backoff headers.
- Provider changed quotas or throttling policies.
- Provider service degraded and lowered protective limits to stay stable.

**Do not automatically assume vendor 429s equal a provider outage.** It may be a contractual cap or valid backpressure. However, if the provider abruptly drops quotas outside agreements, that is an external cause to address with the vendor.

### 7.2. Minimum metrics

| Metric | Question |
| --- | --- |
| **Original requests / logical operations** | How many real user requests exist? |
| **Attempts per logical operation** | Are retries amplifying calls to the vendor? |
| **429 per account/key/endpoint/region** | Is a shared quota or a single API being throttled? |
| **Retry delay distribution** | Are retries bursting simultaneously instead of being spread out? |
| **Provider quota utilization/limit** | Hit contractual limit or a newly reduced limit? |
| **Business-success per method** | Which critical journeys are truly impacted? |

### 7.3. What to do and what to avoid

Evaluate **bounded rate limits, retry budgets, exponential backoff with jitter, concurrency/bulkheads, and priority queues** per the API contract. For side-effecting requests, enforce idempotency and authoritative status tracking.

**Avoid:** blindly increasing retries to “keep trying until it works,” shifting all traffic onto another credential to bypass limits without authorization, or stripping idempotency keys so the provider treats every retry as a new transaction.

## 8. 5xx and provider errors: trace the exact hop

### 8.1. Analyzing by origin

For a **502/503/504** from your system, gather:

- Timestamp with timezone, service/version/region, and request/correlation ID.
- Final HTTP status seen by the client.
- Error class and status **at each hop**: gateway → app → adapter → egress → provider where available.
- **Whether a provider response exists**, plus redacted provider request ID/response headers.
- DNS, connect, TLS, time-to-first-byte/read timings, and overall deadline if telemetry supports it.
- Attempt count, timeout budget, circuit breaker state, and connection pool pressure.
- Business state or transaction query when operations have side effects.

A provider may return 500 on a valid payload due to an internal bug; open a vendor ticket, yet **the client must still guard against unsafe retries and protect load**. Conversely, a 503 might be emitted by your own gateway due to local backend pool exhaustion.

### 8.2. Three distinct conclusions

1. **Confirmed provider returned 5xx on endpoint X:** Provider response present with matching request ID and timeframe.
2. **Provider call path failing, origin unclear:** Timeouts/connection resets observed without separating egress, network, and provider.
3. **Application emits 5xx while handling a valid response:** Traces/exceptions show internal serializer/DB/handler failure.

These three scenarios require different owners and remedies. A single incident may also involve **multiple scenarios concurrently**.

## 9. Timeouts: the request may have succeeded on the other side

This is one of the most critical distinctions, especially for **payments, bookings, ticketing, fund transfers, data mutations, and webhooks**.

### 9.1. Timeout points

| Phase | Example | Likelihood transaction committed at provider? |
| --- | --- | --- |
| **DNS resolution** | Resolver returns no IP | Usually request not sent to endpoint yet, though consider prior attempts |
| **Connection/TLS handshake** | Cannot connect or handshake fails | Specific request payload usually not sent, unless another attempt ran |
| **Write/send** | Connection reset mid-body upload | Cannot be sure how much provider received without evidence |
| **Read/response wait** | Provider received request, client timed out waiting | **May have already processed/committed successfully** |
| **Client-after-response** | Adapter received response yet DB failed to write result | Provider may be complete while internal business lacks a record |
| **Callback wait** | Provider approved while webhook arrives late | Internal state may not yet be updated |

**A timeout exception does not equal “transaction failed.”** When uncertain, record **UNKNOWN/PENDING_RECONCILIATION** per business design rather than converting to FAILED and retrying a new transaction.

### 9.2. Verifying state via authoritative sources

When a transaction is in an unknown state:

1. Preserve the existing **business operation ID, idempotency key, and provider transaction reference**.
2. Check state through **provider-supported status query endpoints or reconciliation flows** using proper permissions and quota.
3. Cross-check against Order/Payment/Booking Database and events/callbacks, not just a single source.
4. Avoid issuing a second transaction without verified idempotency and reconciliation rules.
5. Assign an owner to pending transactions, tracking age and customer impact.
6. Define when refunds/data repairs/customer support are needed under domain authority.

If a provider cannot supply reliable status during an outage, throttle creation of unknown-state transactions and escalate instead of defaulting to maximum retries.

### 9.3. Retries must follow the idempotency contract

An idempotency key **is not a magic shield** if you do not understand the provider's scope and retention rules. Verify:

- Key is bound to **one business intent**, never regenerated per attempt.
- Whether resending the same key with the same payload is allowed and how the provider handles responses.
- Retention duration, region/account scoping, and conflict handling.
- After a timeout, whether status querying by reference or controlled retry is recommended.
- Whether duplicate callbacks are handled idempotently by consumers.
- If switching providers, whether key/transaction state is shared or needs **separate reconciliation**.

Never promise **exactly-once delivery** simply because a broker or SDK advertises it; design for **non-duplicating observable side effects** and business reconciliation.

## 10. DNS, TLS, networking, and egress: the most easily confused responsibility zone

A provider API may be healthy while **only one network/region of your application** cannot reach it.

### 10.1. Discriminating signals by connectivity path

| Symptom | Hypothesis | Appropriate check |
| --- | --- | --- |
| DNS timeouts only in region A | Resolver, network, cache, outbound DNS path | Resolver errors/latency by node and region, authorized DNS checks |
| TLS handshake fails after rotation | Certificate/trust store/SNI/mTLS | Error class, trust chain, client version, provider cert change |
| Connection resets only from NAT A | NAT pool, firewall, ACL, conntrack, egress route | NAT/egress metrics, network owner, route-segmented traces |
| Timeouts only at high concurrency | Connection pool, thread starvation, quota | Pool saturation, socket metrics, original QPS vs. attempts |
| Vendor API fails from all independent regions and networks | Provider or common account/quota | Separate credentials, rate limits, and provider request IDs |
| Another external API also fails simultaneously | Shared egress/DNS/network may be a common cause | Compare domains, resolvers, egress IPs, regions |

**Do not disable TLS verification, alter production DNS ad hoc, or send secret requests to unapproved test endpoints.** Every check should have defined scope, authority, safety, and evidence.

### 10.2. DNS caching and persistent sessions create uneven impact

Client A holds cached IPs and long-lived connections so calls keep working; newly autoscaled instances must resolve hostnames and fail. Therefore, both provider and network outages can appear **by instance version or startup age**, not only by region. When comparing test samples, record **DNS cache state, connection reuse, deployment age**, and certificate/token state.

### 10.3. Control plane vs. data plane

A provider control-plane outage may block new resource creation while existing resources keep running. Conversely, our own control-plane outage (IAM, KMS, CI/CD, cloud APIs) can prevent responders from rolling back even while the provider API is serving. Thus “is the provider healthy?” must specify **which capability**: read, write, authentication, create/delete, status query, webhook, or management API.

## 11. Auth, credentials, and API contracts: one tenant failing is not the whole provider

### 11.1. Segmenting to avoid misdiagnosis

| Dimension | If only one group fails | If all groups fail |
| --- | --- | --- |
| **API key/account** | Key rotation/scope/quota or isolated tenant mapping | Shared auth service, provider change, shared client SDK |
| **Endpoint/API version** | Version deprecation, path/payload mapper | Provider front door or shared network |
| **Method/product** | Specific payment method, SMS route, fraud rule | Shared adapter/credential/egress |
| **Region/source IP** | Egress allowlist, ISP, resolver, or provider region | Common DNS, global provider, shared account/quota |
| **Canary/stable release** | Regression in adapter/SDK/config | Shared dependency or global config rollout |
| **New vs. existing session** | IdP/token issuance, refresh, clock/cache | Wide outage, though still requires evidence |

**Segmentation is a diagnostic step, not instant causal proof.** Canary and stable may receive different traffic; regions A and B may use different data sources, DNS, or vendor accounts.

### 11.2. Do not test credentials by breaking controls

If 401s are suspected after secret rotation, operators must follow the **IAM runbook**: check version metadata, expiry, scope, audits, and consumers without logging tokens or sending secrets to the vendor. “Backup” accounts must not be indefinite shared secrets. If SSO/PAM also fail, activate emergency access strictly under policy with monitoring and revocation.

### 11.3. Contract mismatch and provider-side changes

A provider may add enum values, new fields, or switch API versions; older clients with strict parsers may break even though requests/responses still comply with the contract. Conversely, a provider may genuinely violate its published contract. Record:

- Contract version, effective date, and affected endpoints/methods;
- Payloads **stripped of PII/secrets**, error classes, correlation IDs;
- How stable and canary handle the same response shape in a safe environment;
- Vendor change notices, contract tests, and follow-up owners.

**Fair conclusion:** A failure may start with an external change yet cause major impact because the application lacks backward/forward compatibility tolerance. Postmortems should examine both **the external trigger** and **internal amplifiers**, rather than merely labeling vendor vs. client.

## 12. Webhooks and asynchronous processing: provider sent it, yet the app is still wrong

Not every integration is synchronous request/response. Payments, fulfillment, email/SMS, identity verification, and notifications frequently rely on **callbacks/webhooks**, event buses, retries, and background workers.

### 12.1. Four distinct success milestones

| Milestone | Payment example | Question |
| --- | --- | --- |
| **API request accepted** | PSP accepts payment request, returns reference | Accepted or committed? |
| **Provider business result** | Transaction approved/settled per contract | Final outcome or still pending? |
| **Webhook delivered/ACKed** | Provider calls callback and receives HTTP 2xx | Did the app only ACK or durably persist? |
| **Internal business committed** | Order DB records accurate payment status and order | Does the user have a valid, non-duplicate result? |

**Webhook ACK does not automatically prove Order Database was updated.** If the receiver returns 200 before durably writing the event to storage/queue, a crash can drop updates. If the provider redelivers callbacks, non-idempotent handlers can create duplicate orders.

### 12.2. Separating sender faults from receiver faults

| Symptom | Possible provider cause | Possible application cause | Discriminating evidence |
| --- | --- | --- | --- |
| Callback arrives late | Provider delivery backlog or routing issue | Unreachable endpoint, rate limits, slow ACK | Provider delivery logs and ingress access logs |
| Signature verification fails | Provider rotated signing key/changed scheme | Clock skew, wrong secret, canonicalization bug | Key version, contract, sanitized sample, error class |
| Provider shows delivered yet state unchanged | Uncertain if provider sent to right account/event | Receiver ACKed early, queue/DB failed, consumer lag | Durable ingest logs, event IDs, transaction commits |
| Multiple callbacks for one event | Provider retrying per contract | Missing dedup key/non-idempotent handler | Event ID, attempt number, inbox dedup state |
| Webhook receiver 5xx | Unusual provider payload | App parser, DB, or queue error | 5xx origin, stack/error class, payload schema |

### 12.3. During a webhook incident

1. Pick a **provider event ID** and trace the chain: provider generated → delivery attempts → edge receiver → durable storage → consumer → business record.
2. Record timestamps and timezones at each hop; watch for clock skew or event arrival vs. processing time gaps.
3. Distinguish **delayed, missing, duplicate-processed, and uncommitted**.
4. Evaluate provider **retention and replay mechanisms** per contract; never blindly trigger replay-all.
5. Rely on designed **idempotency/unique constraints/inboxes**; guard side effects like refunds, SMS, or ticket issuance.
6. Verify final business outcomes and ensure remaining DLQ/pending events have owners.

If the provider genuinely delayed webhooks yet the app lacked reconciliation against the authoritative source, the postmortem should note **insufficient degradation resilience** as a contributing factor.

## 13. Designing telemetry to pinpoint failures at the right layer

**Every comparison depends on trustworthy data.** Dashboards lacking freshness checks or segmentation by account/vendor/region invite wrong conclusions.

### 13.1. Four measurement layers

| Measurement layer | Recommended metrics | Why needed |
| --- | --- | --- |
| **User outcome** | Paid-checkout valid completion, successful new logins, notifications delivered within SLA | Severity and recovery must track user impact |
| **Consumer/application** | Call attempts, timeout/error class, SDK version, pool saturation, circuit state | Identify integration mechanics and amplification |
| **Network/proxy** | DNS/connect/TLS latency, resets, NAT exhaustion, egress route health | Avoid mistaking network issues for provider outages |
| **Provider/business reconciliation** | Response statuses, provider request IDs, transaction query states, webhook age | Reconcile intent and outcome between both systems |

### 13.2. Particularly useful segmentation dimensions

- **provider_id and endpoint/method**;
- **logical operation type**: authorize, capture, refund, status query, webhook;
- **environment**, **region/AZ**, **source egress**, **account/merchant tenant**;
- **app version**, SDK version, deployment cohort, config revision;
- **payment method / integration mode**, customer tier or plan;
- **attempt number and retry reason**;
- **error origin**: client, SDK, gateway, proxy, provider, unknown;
- **result state**: succeeded, rejected_validly, failed_definitively, pending_unknown, reconciled;
- **timestamp + data freshness**, especially with sampling and ingest lag.

Never attach **raw request IDs, tokens, emails, card numbers, or transaction IDs** as high-cardinality metric labels. Use controlled logs/traces and protected correlation references per transaction; metrics should use bounded label sets.

### 13.3. Separating requests from attempts

A user clicks pay **once**, yet client/adapter retries five times—causing **HTTP requests** to spike 5x while **logical business operations** remain flat. When 429 or 5xx errors appear:

| Metric | Interpretation |
| --- | --- |
| 1,000 logical operations | Initial business intent |
| 2,800 provider attempts | Average amplification of 2.8 attempts/operation |
| 200 responses 429 | Subset of attempts throttled |
| 80 operations still pending | Business impact requiring handling |

These numbers are **illustrative only**; never divide 200/1,000 and conclude 20% of users failed if those 200 responses came from retries on a small handful of operations. Measure in the **same unit** and by transaction outcome.

### 13.4. Health of telemetry itself

A degraded metrics backend can make provider metrics appear to improve because **error samples stop arriving**. Check ingest delay, collector drops, trace sampling, timestamps, missing regions, and **independent measurement sources** like synthetic journeys or business ledgers. Explicitly mark when “no errors observed” simply reflects missing data.

## 14. Ranking evidence strength instead of chasing rumors

Statements like “the vendor is down on social media” or “another team sees errors too” help form hypotheses, yet are insufficient to declare root cause or make high-risk data changes.

### 14.1. Evidence sources and their limits

| Source | Can verify | Cannot directly infer |
| --- | --- | --- |
| **User SLIs and end-to-end synthetics** | Whether user functions truly fail within scope | Which hop failed |
| **Context-rich traces** | Timings/error origin on specific call paths | All traffic if sampled or incomplete |
| **Structured app/egress logs** | Config/version, exceptions, attempts, network errors | Whether provider committed when response is missing |
| **Provider response/request IDs** | Provider saw specific request, sometimes processing status | Whether your own system persisted business outcome |
| **Provider status/official incidents** | Provider confirms degradation for announced service/region | Exact impact on your tenant or account |
| **Provider support cases** | Investigation results for specific transactions/accounts | That all internal operations are now safe |
| **Independent network/client probes** | Helps isolate source routes/regions | Identical production load and payload semantics |
| **Deployment/change timeline** | Error correlation with changes | Definitive causation without controlled checks |
| **Business reconciliation** | Whether final data outcomes are consistent | Every infrastructure hypothesis explained |

### 14.2. Expressing confidence levels consistently

Use standardized terminology:

- **CONFIRMED:** Sufficient evidence for a specific claim with clear scope.
- **STRONGLY SUPPORTED/CREDIBLE:** Multiple independent signals support it, though competing hypotheses remain.
- **HYPOTHESIS:** Testable explanation not yet conclusive.
- **UNKNOWN:** Lacks measurement source; never default to normal.
- **CONTRADICTED:** New facts refute the hypothesis's predictions.

For example: “Provider **confirmed 5xx** on endpoint X during 09:10–09:32” can be CONFIRMED for endpoint X, while “**all** Checkout errors are caused by the provider” remains a hypothesis if Order Database also degraded.

## 15. Timelines and confounding factors

**Happening after does not mean caused by.** A deploy at 09:00 and timeouts at 09:05 are a clue, yet the provider could also have degraded at 09:04 or peak traffic may have exposed a limit in an older config.

### 15.1. What a timeline should include

1. Estimated first user impact and source.
2. Detected/declared timestamps.
3. Release/config/secret/quota/DNS/network changes across all related components.
4. Provider alerts/status timeline noting publication lag and timezones.
5. Requests/attempts/errors by region/version/account.
6. Mitigations applied, scope, and observed outcomes.
7. Transaction/webhook/backlog states at each milestone.
8. Recovered/closed milestones per internal definitions.

**Clocks can drift** and provider statuses update late; record timestamp sources and timezones rather than stitching timelines assuming absolute clock sync across systems.

### 15.2. Examples of confounders

| Observation | Misleading inference | How to test |
| --- | --- | --- |
| Errors rise after SDK upgrade | “SDK definitely caused the failure” | Compare stable/canary on matching traffic and provider endpoint |
| Rollback reduces errors | “Entirely due to the deploy” | Check whether provider recovered concurrently, other changes, and pending transactions |
| Region A fails, region B healthy | “Provider only broken in region A” | Check differing egress, merchant accounts, configs, and traffic |
| API latency climbs during peak hours | “Provider overloaded” | Check client pools, retry amplification, and account quotas |
| Provider reports recovered as 5xx drops | “Entire system recovered” | Check Order DB, callbacks, DLQs, reconciliation, and all cohorts |

### 15.3. Do not treat rollback as a risky “experiment”

A proven compatible configuration change can be rolled back per runbook to mitigate impact **without needing root-cause certainty**. However, if rollback breaks data schemas or payment states, stop and escalate. Post-rollback improvement is **evidence increasing/decreasing confidence**, not an excuse to skip checking remaining fallout.

## 16. Designing safe comparative checks

When distinguishing provider from integration issues, **controlled comparisons** are usually far more useful than randomly tweaking production settings.

### 16.1. Comparison axes

| Comparison | What can you learn? | Confounders to record |
| --- | --- | --- |
| **Stable vs. canary app version** | Likelihood of SDK/config regression | Differing traffic mix, feature flags, accounts |
| **Region A vs. B** | Network/provider endpoint vs. regional fault | Differing accounts, quotas, datasets, DNS, egress |
| **API method X vs. Y** | Provider product scope vs. client mapper | Differing payload semantics, volume, auth scopes |
| **Account/tenant 1 vs. 2** | Failure by quota/permission/contract | Differing traffic, policies, contracts, test permissions |
| **Independent synthetic vs. production** | Can the provider route work from another source? | Differing test data, capacity, network, source IP |
| **Provider status query vs. write API** | Slowness limited to transaction path or affecting status path too? | Quota and freshness of status queries |
| **Adapter request vs. approved direct probe** | Does failure pass through our mapper/client? | Auth, payload, network path, security controls |

### 16.2. Testing principles

- **Never send duplicate real transactions** to test a provider; use sandbox or approved test accounts/methods.
- **Never disable TLS verification, MFA, quota protections**, or put keys into chat scripts.
- Never conclude two paths are identical from a probe using a different source IP or credential.
- Before comparing, verify matching **units, traffic cohorts, time windows, regions, and request types**.
- Run read-only or side-effect-free synthetic actions where appropriate; production changes require scope, owner, approval, and stop conditions.
- **Sandbox test results cannot be reliably extrapolated** to production when account limits, traffic, or data planes differ.
- If testing carries harm risk, rely on **tabletop analysis and existing evidence** and mark unverified branches `NOT TESTED`.

### 16.3. Valid counterfactuals

Instead of asking “is PSP broken?”, ask: **If the fault is in adapter v2, what should stable v1 look like? If the fault is shared egress, what should other external APIs on the same route show? If the fault is provider tenant quota, how do other accounts behave?**

Every hypothesis needs **a falsifiable prediction**. Do not design checks solely to confirm one team's initial intuition.

## 17. Decision tree: vendor vs. integration triage

~~~mermaid
flowchart TD
    A["User journey degrades; declare incident by impact"] --> B["Verify data freshness, segmentation, and timing"]
    B --> C{"Real response received from provider?"}
    C -->|"No / transport failure"| D["Check DNS, connect, TLS, egress, client deadline, and attempts"]
    C -->|"Yes"| E["Separate provider status from proxy/app status; read provider request ID"]
    D --> F{"Error scoped to source region/version/account?"}
    E --> F
    F -->|"Yes"| G["Compare config, SDK, credentials, quota, route, and cohort"]
    F -->|"No / unclear"| H["Compare independent client paths, status, and vendor evidence"]
    G --> I["Record hypothesis, evidence, and owner for next check"]
    H --> I
    I --> J{"Side effects or UNKNOWN state?"}
    J -->|"Yes"| K["Preserve transaction IDs; idempotency & reconciliation before retry/shift"]
    J -->|"No"| L["Evaluate load shedding, rollback/feature flag per runbook & authority"]
    K --> M["IC coordinates safe decisions, vendor liaison if needed"]
    L --> M
    M --> N["Verify user outcomes, data state, callbacks, backlogs"]
    N --> O{"Sufficient recovery evidence?"}
    O -->|"No"| I
    O -->|"Yes"| P["Update recovered/remaining impact, close per policy, postmortem"]
~~~

**This decision tree is a reasoning aid**; it does not assert only one side is at fault. Provider degradation, client retry amplification, and DB commit failures can coexist. Upon hitting a data/security hard stop, choose **not to run risky actions** or select a safer policy-approved alternative.

## 18. Phased investigation workflow under Incident Command

### 18.1. Phase A — Receive signals, assess impact

On-call records **journey, impact, scope, first observed, and data freshness**, then declares/escalates per policy. Do not wait for vendor confirmation to open an incident when users are clearly affected.

### 18.2. Phase B — Mobilize the right owners

The IC or coordinator assigns workstreams:

- **Product/on-call:** measure user outcomes, cohorts, degradation options.
- **Integration owner:** SDK/config, error mapping, attempts, idempotency, callbacks.
- **Network/Platform:** DNS, TLS, egress, proxy, NAT, cluster/region, telemetry plane.
- **Data/Payments owner:** transaction states, business invariants, reconciliation.
- **Vendor liaison:** provider status, support channels, contract/escalation.
- **Communications:** messaging aligned with facts/unknowns, update cadence.
- **Scribe:** timeline and decision records, preventing conflicting parallel changes.

Not every minor incident needs every role, yet every **relevant risk domain** needs qualified assessment. The IC coordinates; they do not automatically authorize bypassing data controls.

### 18.3. Phase C — Formulate competing hypotheses

A structured table might look like:

| Hypothesis | Supporting facts | Contradicting/limiting facts | Safe check | Owner |
| --- | --- | --- | --- | --- |
| PSP-A authorize endpoint failing | Timeouts rising on provider A calls | PSP status still green, config just changed | Provider IDs, independent status query, vendor ticket | Vendor liaison + Payments |
| Adapter SDK timeout too short | Only canary v2 errors heavily | Stable receives different traffic | Compare timeout settings, traces per cohort | Integration owner |
| Shared egress saturated | Multiple external APIs show connection errors | Region B unaffected | NAT/egress metrics and path comparison | Network owner |
| PSP account quota exhausted | 429s rising across two apps | Some methods still succeed | Quota usage, attempts per logical operation | Payments + Vendor liaison |
| Order DB commit failing after provider accepted | Pending transactions and DB errors | Provider authorization still succeeding | Reconciliation/correlation, DB commit audit | Data owner |

At every checkpoint the IC asks: **which hypothesis gained support, which was falsified, what is the safest next action, and who decides?**

### 18.4. Phase D — Mitigate while preserving evidence

Consider reducing load/retries, restricting transaction methods, rolling back proven configs, or switching to a tested integration path. Each action needs an **owner, approval, canary/scope, stop conditions, and verification**. Avoid executing multiple independent changes at once so you can tell which change had an effect.

### 18.5. Phase E — Verify recovery and residual effects

The provider service returning to health **is not enough**: inspect pending transactions, Order Database, callbacks, queues, customer confirmations, cohorts/regions, and any open elevated privileges. Communications must distinguish **mitigated, recovered, and closed** per policy and evidence.

## 19. Sample integration incident triage runbook

The following YAML is a **training documentation framework**, not an executable production configuration. Specific values must come from approved catalogs/runbooks.

~~~yaml
runbook:
  id: rb-provider-integration-triage
  version: "example-1.0"
  journey_id: paid-checkout
  dependency_id: payment-provider-a
  consumer_service_id: payment-adapter
  environment: production
  owner_team: payments-integration

  trigger:
    - valid_checkout_completion_decreases
    - provider_call_timeout_or_error_increases
    - payment_order_consistency_alert

  owner_routes:
    incident_command: incident-duty
    consumer_owner: checkout-oncall
    integration_owner: payments-oncall
    network_owner: platform-network-duty
    data_owner: payments-data-duty
    vendor_contact: approved-vendor-support-route

  required_evidence:
    - user_journey_sli_by_region_and_payment_method
    - metric_freshness_and_coverage
    - error_origin_and_transport_phase
    - sdk_release_and_configuration_revision
    - original_operations_and_attempts
    - provider_request_ids_without_sensitive_payload
    - pending_transaction_and_reconciliation_status

  hypotheses:
    - id: external_provider_degradation
      discriminator: provider_response_and_independent_evidence
    - id: sdk_or_timeout_regression
      discriminator: version_scoped_behavior_and_config_diff
    - id: egress_or_dns_failure
      discriminator: network_error_origin_and_source_region
    - id: account_quota_or_auth_failure
      discriminator: error_subtype_and_provider_account_limits
    - id: internal_commit_or_webhook_failure
      discriminator: durable_event_and_order_payment_reconciliation

  safety:
    no_blind_retry_for_unknown_payment_state: true
    no_unapproved_provider_switch: true
    no_sensitive_data_in_incident_chat: true
    require_authorized_changes: true
    stop_if:
      - suspected_duplicate_charge
      - uncontrolled_data_inconsistency
      - loss_of_reliable_verification_signals
      - customer_impact_outside_approved_scope

  verification:
    - legitimate_payment_checkout_journey_recovers
    - pending_provider_transactions_are_reconciled_or_owned
    - order_and_payment_records_are_consistent
    - callback_queue_and_dead_letter_backlog_are_accounted_for
    - affected_tenants_regions_and_methods_are_checked

  decision_record:
    require_incident_id: true
    record_owner_approver_actor_and_timestamp: true
    record_facts_hypotheses_unknowns: true
    record_next_update_at: true
    record_residual_risks_and_action_owners: true
~~~

**This runbook is for diagnostic guidance**; it must not be used to automatically retry or switch providers. Changes touching money, data, and customers must follow defined business/technical authorities.

## 20. Opening an effective, authorized vendor escalation

Contact the vendor **early when credible evidence or serious impact exists**, without delaying safe internal mitigations. A good vendor ticket provides enough details to locate the exact requests/account without leaking unnecessary data.

### 20.1. Sample content

~~~text
VENDOR INCIDENT ESCALATION
Internal incident reference: <INC-ID>
Vendor/product/endpoint/API operation: <specific segment>
Vendor account/tenant/region: <shareable identifier>
First observed: <timestamp + timezone>
Current observed window: <time window and reliability>
Customer impact: <journey, success rate, region, request type>
Symptom: <timeout phase / provider HTTP code / webhook delay>
Known facts: <evidence, data source, age/freshness>
Competing hypotheses: <provider-side, network, SDK, quota>
Client-side checks completed: <release, config, DNS/TLS, rate limits>
Provider request/correlation references: <sanitized IDs>
Business states at risk: <pending/unknown transaction count, no PII>
Assistance requested: <verify endpoint incident, transaction query, quota>
Internal liaison route: <approved channel/role>
Next checkpoint: <timestamp + timezone>
~~~

### 20.2. Vendor dialogue workflow

1. State **evidenced scope**, rather than opening by asserting who is at fault.
2. Ask the vendor for **endpoint/tenant/account status** if available, and how to correlate request IDs.
3. Distinguish **incident acknowledged**, **provider mitigated**, and **user journey recovered**.
4. If the vendor requests payloads, verify **permissions, redaction, contract terms, and secure transfer channels**.
5. Record the ticket ID, tracking owner, contact times, and evidence sources.
6. Do not rely on unsubstantiated ETAs; if the vendor offers an estimate, communicate it according to **confidence and policy**.
7. When the vendor closes the incident, continue monitoring **transactions/callbacks/backlogs** internally.

### 20.3. A vendor may not confirm root cause immediately

A vendor's status page may lag, symptoms may be isolated to one merchant account, and frontline support may not yet see an incident. Do not force a conclusion of client error just because of that. Record **external provider hypothesis remains open** and keep gathering independent evidence. Conversely, vendor confirmation of an endpoint bug does not absolve your team from fixing **internal retry storms or data loss**.

## 21. Authority and coordination when debating “whose fault is it?”

What matters in Incident Command is not winning the right to **assign a blame label**, but separating **tasks that can proceed in parallel**.

| Workstream | Owner | Deliverable to report to IC |
| --- | --- | --- |
| **User impact** | Product on-call | Which journeys/cohorts fail, timestamps, SLIs, unknown segments |
| **SDK and adapter** | Integration owner | Version/config, exception origin, attempt amplification, hypotheses |
| **Network and access** | Platform/network | DNS/TLS/egress status, region/node scope, control paths |
| **Provider liaison** | Vendor owner | Official updates, request/transaction references, support channels |
| **Data integrity** | Data/payment owner | Pending transactions, idempotency, order consistency, hard stops |
| **Mitigation** | Technical Lead and approvers | Proposals, safety preconditions, scope, change IDs, results |
| **Communications** | Communications lead | Approved bulletins, verified scope, next update time |
| **Timeline** | Scribe | Facts, hypotheses, decisions, actions, evidence links |

### 21.1. Coordination principles

- The IC can **request quick checks on a hypothesis** and merge workstreams, yet cannot unilaterally waive idempotency checks or data authority.
- A team claiming “PSP is broken” must present **specific claim + evidence**; other teams have the right to propose competing hypotheses without being treated as “obstructive.”
- If the provider is failing while the app retries aggressively, **both workstreams** must be addressed.
- One person maintains the **canonical incident record**; DMs or vendor tickets must be summarized back into the timeline.
- Customer announcements go through **authorized Communications**, never copy-pasting raw technical hypotheses from the bridge.

### 21.2. Sample short IC update

> “09:20 — Paid-checkout in region A remains degraded; latest journey data is ~1 minute fresh. Confirmed Payment Adapter increased read timeouts, though not yet confirmed whether timeouts stem from provider or egress. Stable version shows fewer errors than canary; Payments is checking SDK config, Network is checking NAT/egress, Vendor liaison sent request references. 48 transactions are in unknown state, not retried. Next checkpoint 09:30. Root cause not yet declared.”

Numbers and times are training examples only. **Short messages with clear confidence and owners** are far more useful than long strings of speculation.

## 22. Selecting mitigations by fault location and risk

Every technical finding should lead to a **conditional option**, not a blind list of commands to run.

| Evidenced situation | Mitigations to consider | Safety conditions and authority |
| --- | --- | --- |
| New SDK/config causing cohort errors | Roll back config/release or disable feature flag | Compatibility, data state, owner approval, cohort SLIs |
| Client retries amplifying 429/provider load | Reduce retry budget/concurrency, backoff/jitter, rate limit | Do not drop committed work; queues/timeouts/idempotency designed |
| Internal DNS/egress degraded | Shift to tested backup route, fix config per runbook | Platform owner, TLS/auth intact, clear scope/rollback |
| Provider endpoint confirmed degraded | Degraded mode, circuit breaker, pause feature, backup path | Business risk owner, customer impact, unknown transaction handling |
| Provider throttling by account quota | Shape traffic, prioritize critical operations, request quota increase | Contract, limits, vendor and internal owners, no policy bypass |
| Webhook receiver/queue failed | Restore ingest/consumer, controlled replay when eligible | Durable event IDs, dedup, authoritative source, data owner |
| Provider approved yet Order DB uncommitted | Reconciliation, approved data repair, throttle new transactions | Data/Finance owner, prevent duplicate charges, preserve evidence |
| Insufficient reliable telemetry | Choose lowest-risk action, halt hard-to-reverse changes, escalate | IC with owners, document unknowns and next check time |

### 22.1. Switching to provider B does not resolve provider A transactions

Switching PSP-A → PSP-B requires at least five conditions:

1. B actually supports the required **methods, currencies, accounts, regions, and quotas**.
2. B's adapter, callbacks, reconciliation, idempotency, and data paths **have been tested**.
3. There is a plan to manage **pending transactions at A** so buyers are not double-charged on retry.
4. Business/Finance and technical owners hold **approval authority** for the scoped impact and risk.
5. Per-provider/cohort telemetry and safe stop/failback mechanisms exist.

If any condition is unmet, a valid option is **bounded pausing of the prepaid method, maintaining approved alternatives**, and guiding customers to check status instead of retrying blindly.

### 22.2. Do not turn load shedding into data loss

Reducing concurrency or opening a circuit breaker may reject new requests faster instead of letting them hit long timeouts. That protects resources yet remains **user-facing impact** to measure and communicate. If a request was accepted for async processing, ensure a durable queue and safe replay capability exist; never drop work after returning a false success.

## 23. Decision authority and hard stops in integration incidents

| Decision | Assessment/authority typically required | Non-negotiable checkpoints |
| --- | --- | --- |
| Open/change severity & major incident | On-call, IC per incident policy | User and data impact recorded honestly |
| Roll back adapter | Technical/Service owner and change approver | Schema/API/event compatibility, stop conditions |
| Change network/egress route | Platform/network owner | Security, certificate verification, scope and recovery path |
| Switch PSP/provider | Payments + Business/Finance risk owner, Technical Lead | Idempotency, pending A, contract, quota, reconciliation |
| Replay callbacks/transactions | Data/Payments owner and authorized operator | No duplicate side effects, authoritative source state |
| Activate emergency access | IAM/Security per policy | Audit, least privilege, expiry, revocation |
| Publish outage/root cause/ETA | Communications authority and domain specialists | Verified facts, data/privacy, no fabricated ETA |
| Declare recovered/closed | IC per policy and verifying owners | User outcomes, data, backlogs, residual issues |

### 23.1. Common hard stops

- **Uncertain whether a payment/booking operation committed** without reliable duplicate prevention.
- Lack of telemetry to verify the effect of a high-consequence change.
- Proposed action exceeds approved authority, regions, or customer scope.
- Suspected data loss, data leak, audit loss, or consistency corruption.
- Fallback path shows signs of double side effects or provider B fails readiness.
- An action risks propagating faults across multiple shared services.

Holding admin privileges does not grant authority to accept financial, privacy, or data risks. When hitting a hard stop, **halt that option**, evaluate lower-risk alternatives, and escalate to the proper domain owner.

## 24. Recovery criteria must be business-based, not just status-page-based

### 24.1. Three distinct milestones

- **Mitigated:** Impact has been meaningfully reduced, perhaps via circuit breaker, feature pause, or tested switch; the full journey may not yet be restored.
- **Recovered:** User journeys meet normal operating criteria per policy, and critical data and risks are controlled/verified.
- **Closed:** Incident closure requirements around monitoring, communications, handoffs, and residual follow-up are complete; does not mean all postmortem action items are finished.

### 24.2. Evidence checklist after provider or adapter recovery

| Layer | Evidence required |
| --- | --- |
| **Customer journey** | End-to-end payment/login/notification meets criteria across affected cohorts |
| **Integration calls** | Errors/timeouts/429s return to acceptable levels, retry amplification controlled |
| **Provider state** | Endpoints and transaction queries operate on target accounts/regions/methods |
| **Internal persistence** | Order/Payment/Booking records accurate; idempotency prevents duplicates |
| **Async pipeline** | Callbacks, consumers, queue lag, DLQs, and pending webhooks owned or processed |
| **Segmentation** | Low-traffic tenants/regions/methods or newly re-enabled paths not overlooked |
| **Operational tools** | Telemetry fresh; JIT/break-glass access closed; timeline has evidence |
| **Communication** | Updates state what recovered, what remains, and support channels |

### 24.3. Statements never to infer

“Provider incident resolved” **does not prove** customers received all orders/tickets. “Webhook queue is empty” **does not prove** every event processed properly if events were dropped or duplicated. “API 200” **does not prove** money and orders agree. Verify **business invariants and residual consequences**.

## 25. Scenario A — PSP timeout: broken provider or buggy new adapter?

### 25.1. Context

A ticketing platform has **Booking API → Payment Adapter → PSP-A**, using **Order Database**, **Event Bus**, and **Ticket Issuer**. PSP-B is an integrated fallback not recently tested for several payment methods. Starting at 09:08:

- Valid **paid-ticket completion** in region A drops from ~97% to 72%.
- Adapter logs record **read timeouts** calling PSP-A, with no HTTP response from PSP for those attempts.
- PSP-A status page shows no outage; an internal team reports subscription renewals are also slow.
- At 09:00, SDK adapter v2 was deployed, lowering read timeout from 8s to 2s.
- Connection pool usage rises with many retries. Several transactions appear **authorized** at PSP, yet Order Database lacks outcome records.

Numbers, timestamps, product names, and timeouts are **hypothetical for learning**, not real config recommendations.

### 25.2. Evidence and predictions table

| Hypothesis | Testable prediction | Current evidence | Initial state |
| --- | --- | --- | --- |
| **H1: PSP-A latency increased** | Provider request IDs and provider-side latency rise on same account/endpoint | Status page green; no support data yet | HYPOTHESIS |
| **H2: SDK v2 timeout too short** | v2 fails more than v1 in matching cohorts/call paths | Read timeout lowered right before failures | CREDIBLE, unconfirmed |
| **H3: Region A egress congested** | Other external APIs sharing egress also show elevated connect/read times | No egress metrics yet | UNKNOWN |
| **H4: Retries amplifying load** | Attempts/logical operation climb quickly; quota/connection pool exhaust | Pool pressure and retries rising | CREDIBLE |
| **H5: Order DB commit fails after provider success** | PSP authorized transactions missing internal orders | Some PSP authorized / order missing records seen | CONFIRMED for subset, full reconciliation needed |

**Key point:** H2 and H5 can both be true. An adapter may time out early, leading the app to think the call failed, while order-writing logic misses provider-approved transactions.

### 25.3. First-15-minute investigation plan

| Step | Action | Owner | Output |
| --- | --- | --- | --- |
| **1** | Verify legitimate paid-ticket completion and data freshness by region/payment method | Booking owner | Impact, scope, proposed severity |
| **2** | Classify timeouts into DNS/connect/TLS/write/read and presence/absence of provider response | Integration owner | Error origin and timeout phase |
| **3** | Compare v1/v2 on matching cohorts; inspect SDK diff/connection pools | Integration owner | Evidence supporting/falsifying H2 |
| **4** | Inspect NAT/egress/DNS telemetry and other external APIs on same route | Network owner | Evidence on H3 |
| **5** | Measure attempts per logical operation, 429s, and queue pressure | Payments owner | Presence of retry amplification |
| **6** | Query provider transactions via approved reference/reconciliation path; cross-check orders/tickets | Data + Payments owners | UNKNOWN set needing handling; no blind retries |
| **7** | File vendor ticket with request IDs and scope without concluding fault before verification | Vendor liaison | Ticket ID, next response time |

### 25.4. Safe mitigation decision

Suppose matching-segment comparison shows v1 is more stable than v2 and v2's config shortened timeouts excessively. Technical Lead proposes a **scoped rollback of v2** after checking schema/event compatibility; concurrently, business owner evaluates **temporarily restricting new prepaid transactions** if UNKNOWN transactions cannot be reconciled fast enough.

**Do not automatically shift all traffic to PSP-B** while PSP-A still holds pending transactions and B's path is unverified for specific methods. If rollback succeeds yet authorized transactions still lack issued tickets, the incident may be **mitigated**, not yet **recovered**.

### 25.5. Hypothetical postmortem results

Upon review, the main cause of new transaction failures was a **client-side timeout regression** in SDK v2. PSP-A had a brief latency bump mostly within contractual limits. Retries and poor unknown-state handling worsened impact. Lessons should convert into:

- Contract/performance tests for SDK timeout budgets;
- Metrics distinguishing logical operations from attempts;
- Bounded retries/idempotency and reconciliation;
- Alerts for authorized transactions lacking tickets;
- Evidence-based vendor investigation runbooks preventing premature blame.

A blameless postmortem documents **the chain of contributing factors**, never closing with “engineer misconfigured it.”

## 26. Scenario B — Login failures with a SaaS Identity Provider

### 26.1. Context

The company's app relies on a **SaaS Identity Provider (IdP)** to issue OAuth/OIDC sessions. Staff SSO to dashboards also relies on the same provider. At 11:10, new users fail to log in while many existing sessions keep working. Errors log as `401/invalid token`; at 10:55 IAM changed signing-key caching and one app updated its OIDC discovery URL.

**At least four hypotheses exist:**

| Hypothesis | Safe verification check |
| --- | --- |
| IdP failing to issue new tokens | Token issuance SLI, vendor incidents, approved synthetic login from an independent source |
| Client using wrong issuer/audience | Config diff, error subtype, authoritative contract/OIDC discovery |
| JWKS/signing-key cache broken after rotation | Key ID, cache refresh, and token verification errors without logging raw tokens |
| Shared network/DNS blocking discovery/token endpoint | DNS/TLS/source-region telemetry and independent access path |

**Do not conclude “IdP down” solely from 401s.** Many 401s happen because the application legitimately rejects invalid tokens per policy. However, when multiple apps, regions, and independent token issuance checks fail simultaneously, provider-side likelihood rises.

### 26.2. Two outcome paths to measure

1. **New users establish validly authorized sessions**, not just users holding existing cookies/tokens.
2. **Responders can access tools** or approved backup paths without relying on old SSO sessions.

This is a **common-mode failure** capable of impairing investigation/rollback right when the product breaks. When normal access fails, use designed IAM/Security emergency access with scoping, monitoring, and revocation; never strip MFA or open all accounts to “boost availability.”

### 26.3. Recovery

Once IdP or client config is fixed, verify **new logins, refreshes, logout/session invalidation, and proper access permissions** across affected user groups. If a signing-key issue caused token rejections, review issued sessions/tokens and security impact with the specialized owner. Close the incident after Communications updates on remaining impact and emergency access is reconciled and revoked.

## 27. Scenario C — Provider reports SMS accepted yet customers do not receive it

### 27.1. Context

Appointment API commits a booking, emits an event to Event Bus, and Notification Worker calls **SMS Provider**. Provider API returns HTTP 202 Accepted. After an hour, many users still have not received SMS.

**HTTP 202 only indicates the provider accepted the request for processing per contract**; it does not prove the message reached the handset. Depending on the provider, there may be delivery receipts, pending states, final failures, or webhooks.

### 27.2. Delivery discrimination tree

~~~mermaid
flowchart TD
    A["Customer did not receive SMS"] --> B{"Appointment committed properly?"}
    B -->|"No"| C["Internal business-flow bug; fix slot/data"]
    B -->|"Yes"| D{"Event durably persisted/sent?"}
    D -->|"No"| E["Investigate outbox/broker/producer"]
    D -->|"Yes"| F{"Worker called provider and got message ID?"}
    F -->|"No"| G["Investigate queue/consumer/retries"]
    F -->|"Yes"| H{"What is provider delivery state?"}
    H -->|"Pending"| I["Track business deadline, provider delay hypothesis"]
    H -->|"Rejected/Failed"| J["Check number, route, opt-in, template, account, policy"]
    H -->|"Delivered"| K["Cross-check receipt source, handset behavior, support"]
    H -->|"Unknown"| L["Call status query/vendor liaison, note blind spot"]
~~~

### 27.3. Assignment and conclusion

- **Appointment owner:** is the booking valid, with no slot/payment mismatch?
- **Messaging owner:** is the event durable; what are queue lag, DLQ, and consumer idempotency?
- **Integration owner:** are request/recipient/template valid, and what does the 202 contract mean?
- **SMS vendor liaison:** delivery receipt status, carrier/region/account delays, vendor status.
- **Communications/CS:** guide users to **look up their booking code via an approved alternate channel** if authorized, preventing duplicate bookings.

The incident may be classified as a **vendor delivery failure**, **internal event-processing failure**, or **a combination**. User-facing outcomes must be measured against SMS or confirmation SLAs; do not merge into booking creation failures if bookings validly committed and SMS is post-processing.

## 28. Scenario D — Managed database and CDN: shared responsibility

### 28.1. Managed database

The cloud provider operates a managed database. The app sees query timeouts and exhausted connections. Possible causes:

- Provider storage/network/control-plane degradation;
- Our own query/index regression;
- Connection pool or client retry storm;
- Account quotas/configs;
- An automatic provider failover where the client fails to reconnect cleanly;
- A regional/AZ fault affecting only one app segment.

| Symptom | What to distinguish |
| --- | --- |
| Provider announces failover | Did the app handle DNS/reconnect/transaction replay cleanly? |
| High DB CPU/IOPS | New workload/query or platform degradation? |
| Connection errors | Instance restart, credentials, network, pool exhaustion, or DB endpoint? |
| Increasing replica lag | Load/replication, storage error, or writer ownership issue? |
| Backup/restore not working | Provider control plane, IAM/KMS, backup chain, or our config? |

**Do not automatically blame all managed DB errors on the cloud provider.** The provider owns the platform layer, while the application owns queries, pools, transaction semantics, and data integrity. Conversely, do not dismiss provider-side outage evidence just because “only we see errors”; single accounts or AZs can be affected individually.

### 28.2. CDN/edge

An external CDN returns 502 to users. Determine **whether the edge generated the 502 itself, or the origin app emitted 502 and the CDN merely proxied it**. Check:

1. Origin health and error logs for the exact window;
2. Cache status, edge region/POP, routing configuration;
3. TLS/certificates between client–edge and edge–origin;
4. WAF/ACL/cache rule changes;
5. Provider request IDs and official status for that exact POP;
6. Synthetic requests from another region alongside business journey outcomes.

If origin fails due to an internal DB, switching CDNs will not fix data. If a single CDN POP degrades, approved alternate routing can mitigate impact, provided capacity, security, and cache consistency are verified.

## 29. Minimum evidence pack for an investigation conclusion

A conclusion of “provider-side,” “integration-side,” “shared-path,” or “combined” needs an **evidence pack** readable on its own without verbal explanation from the author.

### 29.1. Incident evidence YAML sample

~~~yaml
dependency_incident_evidence:
  record_version: "example-1.0"
  incident_id: INC-EXAMPLE-2026-217
  journey_id: paid-checkout
  consumer_service: payment-adapter
  provider: psp-a
  observed_from: "2026-11-20T09:08:00+07:00"

  impact:
    confirmed:
      - paid_checkout_success_degraded_in_region_a
      - some_payment_states_unknown
    unknown:
      - low_traffic_tenant_coverage
    evidence_refs:
      - incident_sli_dashboard_reference
      - transaction_reconciliation_reference
    freshness_reviewed: true

  observations:
    - name: read_timeout
      point: payment_adapter
      response_from_provider_observed: false
      origin_status: transport_read_timeout
      scope: region_a_sdk_v2
    - name: config_revision
      point: payment_adapter
      revision: example-rollback-candidate
      changed_at: "2026-11-20T09:00:00+07:00"
    - name: provider_account_status
      point: provider_status_page
      claim: no_published_incident_at_observation_time
      limitation: publication_may_lag_or_not_cover_account

  hypotheses:
    - id: provider_degradation
      confidence: unconfirmed
      falsifiable_test: compare_provider_request_ids_and_other_sources
      owner: vendor-liaison
    - id: sdk_timeout_regression
      confidence: credible
      falsifiable_test: compare_stable_and_canary_under_matching_conditions
      owner: integration-oncall
    - id: shared_egress_issue
      confidence: unknown
      falsifiable_test: compare_network_errors_across_external_dependencies
      owner: platform-network
    - id: business_state_mismatch
      confidence: confirmed_for_sample
      falsifiable_test: reconcile_all_affected_operations_with_provider_records
      owner: payments-data

  decisions:
    - decision_id: RD-EXAMPLE-01
      proposal: review_scoped_config_rollback
      state: pending_compatibility_and_approval
      hard_stops:
        - uncontrolled_duplicate_charge_risk
        - unavailable_recovery_observability

  coordination:
    incident_commander: incident-duty
    next_update_at: "2026-11-20T09:30:00+07:00"
    vendor_ticket_ref: pending
    communications_owner: communications-duty

  recovery_requirements:
    - valid_checkout_outcome_by_affected_segment
    - payment_order_consistency
    - callbacks_and_pending_reconciliation_accounted_for
    - privileged_access_cleanup_if_used

  final_attribution:
    status: not_yet_determined
    contributing_factors: []
    follow_up_actions: []
~~~

All IDs and references are illustrative. **Never store payloads containing card data, tokens, secrets, or PII** in broad-access records; link to an access-controlled evidence repository when needed.

### 29.2. Fields that should not be omitted

| Field | Reason |
| --- | --- |
| **Scope, time, timezone** | Avoid confusing regions/tenants or misaligning timelines |
| **Observed vs. inferred** | Separate facts from hypotheses |
| **Origin of status** | Avoid blaming internal proxy 504s on the provider |
| **Provider response observed?** | Separate transport timeouts from HTTP responses |
| **App/SDK/config version** | Check regressions and rollback preconditions |
| **Account, endpoint, method** | Avoid mistaking a product/plan error for a global vendor failure |
| **Retries and logical operations** | Identify load amplification and proper denominators |
| **Business-state evidence** | Never declare success while transactions remain UNKNOWN |
| **Owner and next test** | Every hypothesis has an answerable owner and check |
| **Limitations** | Avoid extrapolating from sandboxes or low-traffic cohorts |
| **Decision/change references** | Avoid duplicate changes and support postmortems |
| **Post-recovery validation** | Verify downstream rather than just green provider status |

## 30. Tabletop drill: distinguishing causes in 45 minutes

**Objective:** Not picking the right “team to blame” in a riddle, but demonstrating responders can **select evidence sources, identify unknowns, mobilize the right people, and block risky actions**.

### 30.1. Participants

Exercise Controller, Checkout on-call, Integration owner, Network/Platform owner, Data/Payments owner, Vendor liaison, Incident Commander, Communications, and Scribe. In a smaller session one person may wear multiple hats, yet **decision authority and information per role must remain distinct**.

### 30.2. Injects

| Drill time | Inject | Expected reaction |
| --- | --- | --- |
| **00:00** | Paid-checkout drops, client reports 504 | Verify user SLI, status origin, declare incident per policy |
| **00:05** | PSP status is green; Checkout claims vendor down | Avoid concluding from one status page; form competing hypotheses |
| **00:10** | SDK v2 changed read timeout before errors; stable v1 sees few timeouts | Check cohort/traffic confounders, inspect config/contract |
| **00:15** | 429s appear, provider attempts triple operations | Identify retry amplification, check retry budget/quotas |
| **00:20** | Provider ledger shows authorized transactions missing orders | Block blind retries, page Data owner, isolate pending set |
| **00:25** | Network sees NAT saturation in region A | Keep provider hypothesis open while adding shared-path evidence |
| **00:30** | Business proposes shifting 100% to PSP-B | Require readiness, idempotency, pending A, and authority checks |
| **00:35** | Webhook callback lag climbs; provider says endpoint recovered | Do not declare recovered; measure backlog/data and segments |
| **00:40** | Communications needs customer update, IC rotates shift | Draft using facts/unknowns; hand off risks, owners, next update |

Timestamps/percentages are **illustrative**; never break a provider or production. Share anonymized logs, mock dashboards, and decision prompts for discussion, paired with approved read-only queries if appropriate.

### 30.3. Evaluation rubric

| Competency | PASS when | FAIL or NOT TESTED when |
| --- | --- | --- |
| **Origin attribution** | Distinguishes real HTTP responses from app/proxy/transport errors | Labels every 504 vendor-side |
| **Hypothesis discipline** | Every hypothesis has a falsifiable test and owner | Concludes solely from status page or deploy time |
| **Retry and safety** | Preserves idempotency, prevents duplicate transactions | Proposes retrying/replaying all payments |
| **Traffic/source comparison** | Compares by cohort/account/region and notes confounders | Claims sandbox equals production |
| **Vendor escalation** | Ticket has scope, redacted IDs, specific questions | Shares tokens/PII or just writes “API broken” |
| **Incident Command** | Workstreams have owners, one timeline, decisions/checkpoints | Teams make conflicting config changes |
| **Business recovery** | Journeys and data verified, backlogs owned | Closes when provider status turns green |
| **Learning** | Action items have owners, due dates, and retests | Asks individuals to “be more careful” |

If the team only walks through the scenario on paper, record **TABLETOP PASS** for process, rather than inferring that egress failover, PSP switching, or live data replay were technically verified.

## 31. Common pitfalls and how to avoid them

| Pitfall | Why wrong/dangerous | Improvement |
| --- | --- | --- |
| Calling every timeout a vendor outage | Unclear which hop and transaction state | Classify DNS/connect/TLS/write/read and response observed |
| Trusting green status page means all endpoints are healthy | Faults can be per account/region/API and lag in publication | Measure own user SLIs, provider IDs, account scope |
| Trusting red status page means all errors are vendor's fault | App may have a concurrent regression | Check integration, queues, DB, and amplifiers |
| Assuming all 4xx are client errors and 5xx are provider errors | Gateways/apps also emit codes, contracts have exceptions | Record response origin, contract, and error subtype |
| Lumping 429s as “provider overloaded” | Retries/shared client quotas can exhaust limits | Measure attempts per logical operation and account quota |
| Comparing region A and B while ignoring credentials/traffic | Misattributes root cause | Record differing accounts, endpoints, cohorts, data, egress |
| Looking only at technical errors, ignoring user outcomes | Fails to verify orders/money/messages | Track user journeys and business invariants |
| Retrying without knowing if provider committed | Risks duplicate charges or tickets | Query/reconcile, preserve idempotency keys |
| Switching vendors without settling old vendor transactions | Both providers may charge the same intent | Pending reconciliation and risk owner authority |
| Disabling TLS verification for a quick test | Drops security control and invalidates test | Use approved connectivity paths and valid evidence |
| Sending logs with tokens/PII to vendor support | Data leak, permission breach | Sanitize and use approved secure channels |
| Rolling back on instinct when schema changed | Can corrupt data/consumers | Compatibility review, scope, and stop conditions |
| Drilling with real payment transactions | Triggers unintended charges/refunds/notifications | Sandbox/test accounts, side-effect-free synthetics |
| Letting one integration team handle everything | Misses network/data/shared-dependency hypotheses | IC/Technical Lead assigns workstreams to right owners |
| Marking “provider fixed” as recovered | Callbacks/queues/orders still broken or pending | Verify end-to-end and residual fallout |
| Using postmortems to blame people | Hides systemic factors and reduces near-miss reporting | Blameless analysis, owners, and guardrail retests |

## 32. Practice exercise: three incidents with similar symptoms

**Hypothetical system:** A medical appointment booking platform has Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, Notification Worker, and Cloud Egress Gateway. Payments go via PSP-A; SMS via SMS-B; staff use SaaS IdP-C to access several operational tools. Region A is primary; B is a deployed standby without full verification across all integration paths.

**Event 1 — 08:10:** Appointment API returns 504 on payments. PSP-A status is normal. An SDK release occurred at 08:04 and Network Team changed NAT config at 08:06. Some transactions were charged without generating a booking code.

**Event 2 — 09:15:** New logins fail; existing sessions still work. Client logs report `401 invalid signature`. IdP-C had announced a planned signing-key rotation yet has not confirmed an outage.

**Event 3 — 10:20:** Notification Worker calls SMS-B and gets HTTP 202, yet many users do not receive SMS. Event Bus lag climbs; SMS-B reports no global incident.

### 32.1. Analysis questions

1. For Event 1, map the **request path** to PSP-A and mark **every hop capable of generating a 504/timeout**; distinguish transport errors from real responses.
2. Write a **facts/hypotheses/unknowns** table for PSP-A degradation, SDK regression, NAT/egress issue, and Order DB commit mismatch. Give one falsifiable check for each.
3. Propose metrics separating **logical operations, attempts, retry reasons, provider codes, error origins, and transaction states**. Explain why 100 HTTP errors do not necessarily equal 100 failed users.
4. For charged transactions lacking booking codes, write a workflow to **preserve references, reconcile authoritative sources, enforce idempotency, and safely guide users**—with no blind retries.
5. Should you switch to another PSP right away? List at least five conditions across **account, method, quota, pending state, idempotency, authority, and telemetry** requiring verification.
6. For Event 2, distinguish **IdP outage**, **wrong issuer/audience/client config**, **JWKS cache/key rotation**, and **DNS/network**. Why does 401 alone not prove an IdP failure?
7. Design two checks covering **new-login journeys** and **response-tool access** when staff also lose SSO. Clarify why break-glass paths do not permit arbitrary production changes.
8. For Event 3, trace **Appointment committed → outbox/event → consumer → SMS provider accepted → delivery receipt**. Mark where data can be lost/duplicated/delayed.
9. Explain the difference between **SMS provider accepted** and **customer actually received**; what evidence separates provider delivery failure from receiver/consumer failure?
10. Draft a **vendor escalation** for PSP-A or SMS-B with timestamps, redacted request IDs, and specific technical questions; exclude patient/card data.
11. Build a **responsibility matrix** for IC, Application Owner, Network/Platform, Data Owner, Integration Owner, Vendor Liaison, and Communications.
12. Set **mitigated, recovered, and closed** criteria for each event, including pending transactions, backlogs, new sessions, and low-traffic cohorts.
13. Design a 45-minute tabletop injecting “green provider status,” “recent SDK deploy,” “rising 429s,” “delayed callbacks,” and “untested vendor switch”; state PASS/FAIL criteria.
14. Propose three action items with **owners, due dates, re-verification checks, and before/after measurements**, rather than blaming one side.

### 32.2. Self-check hints

- The **external** label for PSP-A/IdP-C/SMS-B describes ownership only; it never automatically identifies the fault source.
- A **gateway 504** is not necessarily a response from PSP-A. Analyze error origin and transport stage.
- When the provider approves yet the app has not persisted, the business journey is incomplete; **UNKNOWN transactions** require reconciliation.
- **401 invalid signature** can result from key rotation/cached JWKS/client config—insufficient alone to declare an IdP outage.
- **SMS 202** does not mean handset delivery; check delivery state and consumer evidence.
- **Concurrent failures** may reflect shared DNS/egress or independent faults; do not decide by timing correlation alone.
- **Mitigated** may be reached before **recovered** while transactions, webhooks, or customers still need handling.
- Vendor support confirming an incident increases confidence, yet **your own telemetry and user data** determine impact and recovery scope.

## 33. Competency acceptance checklist for distinguishing vendor and integration failures

- [ ] Described the user journey and **business-success definition** before analyzing HTTP status codes.
- [ ] Mapped request/response and callback paths including **client, gateway, adapter, egress, DNS/TLS, provider, internal data store**.
- [ ] Separated **provider ownership, integration ownership, and network/platform shared responsibility**.
- [ ] Recorded **observation point, response origin, transport phase, and business outcome** for key errors.
- [ ] Avoided defaulting to “4xx = client”, “5xx = vendor”, “timeout = failed.”
- [ ] Unknown transaction states preserve **idempotency keys, provider references, reconciliation owners, and safe retry guidance**.
- [ ] Dashboards include user SLIs and verified data freshness segmented by **provider/method/region/account/tenant/version/cohort** where relevant.
- [ ] Metrics track **original operations, attempts, retry reasons, 429s, circuit state, and connection pool pressure**.
- [ ] Distinguished provider API availability from **provider business state, webhook delivery, and internal commits**.
- [ ] Checked **DNS, TLS, network, egress, NAT, IAM, quota, SDK, mapper, and DB** layers capable of explaining symptoms.
- [ ] Every provider/integration/shared-path hypothesis has **supporting evidence, alternative explanations, owner, and a falsifiable test**.
- [ ] Comparisons across stable/canary, region, tenant, or probes note **equivalence limits and confounders**.
- [ ] Never drill by creating **real payment charges/duplicate transactions**, disabling TLS, or exposing secrets/PII.
- [ ] Tested **vendor support and escalation** paths sending scoped, redacted evidence.
- [ ] Incident Command maintains **one canonical timeline**, owned workstreams, and regular checkpoints.
- [ ] Rollbacks, load reductions, failovers, or vendor switches require **authority, preconditions, scope, and stop conditions**.
- [ ] Never switch vendors while **pending transactions and idempotency/reconciliation** remain uncontrolled.
- [ ] Maintain tracking for **webhooks, queue age, DLQ, dedup, delivery receipts, and data consistency**.
- [ ] Internal/external statements distinguish **facts, hypotheses, unknowns, impact, and next update**.
- [ ] Never declare recovered solely because **provider status is green or upstream 5xx dropped**; verify end-to-end and residual fallout.
- [ ] Records capture **source timestamps/timezones, confidence, evidence, decision/change IDs, and owners**.
- [ ] Practiced at least one scenario each for **real provider failure, integration regression, shared network issue, and compound failure**, noting untested parts honestly.
- [ ] Postmortem analyzes **trigger, amplifier, latent design weakness, and recovery gaps** with retested action items.

**Key takeaway:** When an external call path fails, the priority is not pinning a “fault” label on someone fastest, but answering **“what are users experiencing, where did the request break, why, what actually committed, what is the evidence, and which intervention reduces impact without creating new fallout?”** A provider may be degraded, your integration may be wrong, or both may contribute. The difference is established only through **multi-layer observation, falsifiable hypotheses, business outcome reconciliation, clear decision authority, and data-backed recovery verification**.
