# Identifying Critical Services, User Journeys, and Dependencies

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

When a system reports 500 HTTP errors, 2,000 messages backed up in a queue, or a node at 95% CPU, the critical question for the Incident Commander is not "which component is red on the dashboard?" but **"what are users unable to do, how broad is the impact, and which services must work to restore that capability?"**

Identifying **critical services**, **user journeys**, and **system dependencies** is the preparation step that enables a DevOps/SRE team to detect incidents, triage impact, mobilize the right teams under Incident Commander (IC) coordination, prioritize mitigation, and verify recovery based on real outcomes. This map also supports consistent communication, blameless postmortems, runbook improvements, and meaningful drills.

**Learning outcomes:** After this lesson, learners will be able to:

1. Distinguish service criticality *as a property of the service* from severity *of an ongoing incident*.
2. Select high-impact user journeys and describe their starting point, success criteria, and mandatory steps.
3. Link journeys to services/components and build dependency maps at both business and technical layers.
4. Analyze critical paths, single points of failure, shared dependencies, cascading failures, and mitigation options.
5. Choose observability signals to detect issues, assess impact, and verify recovery from the user's perspective.
6. Maintain the map as a living operational tool, tested in drills and updated after incidents.

## 1. Three Complementary Perspectives

| Perspective | Unit of observation | Question to answer | Example |
| --- | --- | --- | --- |
| **Critical service** | Service / business capability | If disrupted, what are the consequences and preparation priority? | Payments, authentication, order processing |
| **User journey** | Sequence of actions to achieve an outcome | Can users complete important tasks? | Select items → confirm → pay → receive order ID |
| **Dependency** | Call, data, infrastructure, or third-party relationships | Where could a failure cause the journey to fail or degrade? | Checkout depends on Payment Adapter, Inventory, database |

The three perspectives must be connected. **Services** tell you who holds operational accountability; **journeys** tell you what matters to users; **dependencies** tell you investigation scope, failure propagation, and recovery order.

A dashboard showing "every pod is Running" can still coexist with a business failure: payment was captured by the bank, yet the system failed to create an order, or an order was created without the user seeing a confirmation notice. Conversely, a failing email worker might not block a customer from completing a purchase right away, but causes severe consequences if the email contains a mandatory verification code. **Criticality depends on a component's role in each journey and usage context.**

### Terms to Distinguish

- **Business capability:** What capability the organization needs, such as "collect payment" or "authenticate customers".
- **Service:** A system/operations team delivering a defined function, with health signals and an accountable owner.
- **User journey:** A sequence of steps a user group performs to achieve a valuable outcome; it may span multiple services.
- **Critical path:** The **mandatory** steps and dependencies required for a journey to meet its success criteria in the given context. Not synonymous with the "slowest path" in an algorithmic sense.
- **Dependency:** A relationship where one component's outcome or quality is affected by another component; it can be synchronous, asynchronous, data-based, control-plane, or organizational.
- **Blast radius:** The set of users, journeys, services, or deployment regions that may be affected by a failure or change.
- **SLI/SLO:** Measurable quality indicators and quality targets of a service/journey; used to detect degradation and evaluate recovery.

## 2. Identifying Critical Services from Real Impact

### 2.1. Start from Business and User Outcomes

Do not start with a server list and label things "critical" by gut feel. Work with product/business representatives, customer support, engineering, security, and operations to answer:

- What tasks **must users complete** for the product to deliver value? Login, order submission, payment, data access, approval results...?
- Which journeys have large user counts, high transaction values, or involve safety, access control, or legal obligations?
- What are the consequences of a disruption lasting **5 minutes, 30 minutes, 4 hours, or 1 day**? How does this vary by peak hours, holidays, and markets?
- If a journey fails, is there a **safe alternative path**? Can users retry? Is there risk of double charging, data loss, or inconsistent state?
- Which services are prerequisites for **multiple journeys** or act as shared dependencies across most of the platform?

Collect both quantitative data (traffic, transactions, affected revenue, user counts, past incidents) and qualitative data (contractual obligations, safety, reputation, data-loss consequences). Do not reduce all impact to revenue: password recovery, security alerting, or legal data ingestion services can be critical despite low traffic.

### 2.2. Building Evaluation Criteria

A simple review framework:

| Criterion | Evaluation prompt | High-risk indicator |
| --- | --- | --- |
| Direct user impact | How many people cannot complete an important task? | Core journey blocked or widespread transaction failures |
| Business impact | Revenue, orders, productivity, customer trust | Lost transactions or disruption to key operations |
| Data and compliance | Loss of data integrity, privacy, legal obligations | Corrupted records, data loss, serious security risk |
| Disruption tolerance | How quickly does the impact become unacceptable? | Requires very fast recovery, no manual workaround |
| Cascading dependencies | How many services/journeys rely on it? | Shared node impacting multiple regions or teams |
| Substitutability / mitigation | Are there fallbacks, feature degradation, safe retries? | No substitute, complex recovery |
| Timing and user segment | Peak hours, sales events, special customers | Impact escalates sharply over time |

Teams should define a shared classification scale, **with boundary examples and approvers**. Illustrative example:

| Criticality tier | Meaning by expected impact | Preparation guidance |
| --- | --- | --- |
| **C1 — Mission Critical** | Loss of core functionality, major data/safety risk, or wide propagation; very short tolerable downtime | User-perspective monitoring; appropriate on-call and escalation; runbooks, fallbacks, regular drills |
| **C2 — Critical** | Significant impact on users or operations, but workarounds/longer disruption windows exist | SLIs/alerts, responders, impact-mitigation plans, dependency testing |
| **C3 — Supporting** | Limited impact, can be deferred or handled manually within a defined timeframe | Point of contact, appropriate monitoring, support channel, and handling guide |

These are **example tiers** for preparation, not universal standard definitions. An organization may use Tier 0/1/2 or other labels; the policy must be explained clearly. **Do not auto-assign incident severity from C1/C2/C3.** A C1 service failing on a test account may be less severe than a C2 incident disrupting millions of users.

### 2.3. Making Decisions When Criteria Conflict

For example, a Notification Worker has low traffic but sends mandatory OTP codes for login. If OTP delivery fails, the login journey for new users may be completely blocked: it can be a **critical dependency of the login journey**, even though it is not a core transaction service.

Conversely, a product recommendation system has very high traffic, but if it fails, the recommendation module can be hidden and users can still purchase normally. This component may matter for long-term revenue, yet it is **not on the mandatory path to complete an order** if the fallback actually works.

When disagreements persist, hold an evidence-based review session and record **reasons and assumptions** rather than computing decimal scores that create false precision. If a scoring scale is used, specify weights, data sources, and override rules for exceptions (safety, data, legal).

### 2.4. How RTO/RPO, SLO, and Criticality Differ

- **SLO (Service Level Objective):** A quality target measured by an SLI over a time window, e.g., "at least 99.9% of valid checkout requests succeed over 30 days". It supports tracking quality and risk of breaching targets.
- **RTO (Recovery Time Objective):** The target recovery time after disruption under a defined scenario, commonly used in business continuity / disaster recovery planning.
- **RPO (Recovery Point Objective):** The acceptable level of data loss measured in time during a data recovery scenario, e.g., up to 5 minutes of data.
- **Criticality:** Importance level and investment priority for preparation; derived from impact, not a specific monitoring threshold.
- **Incident severity:** Urgency/impact tier classified **for an ongoing incident**, based on current impact, spread rate, and organizational rules.

For example, a C1 service has a 99.95% SLO, but an RTO of 1 hour and RPO of 5 minutes for a region-loss scenario; these three numbers answer different questions. Do not derive RTO solely from SLO or treat RPO as "acceptable user latency".

## 3. Mapping User Journeys

### 3.1. Selecting Journeys Based on Success Goals

A journey should specify **actor**, **starting point**, **completion point**, **success criteria**, and **consequences of failure**. Avoid describing it as "user calls API X" when the user actually cares about "the order is confirmed and I am not double-charged".

Some journey patterns:

| User / actor | Starting point | Externally visible success | Meaningful failure |
| --- | --- | --- | --- |
| Buyer | Click "Place Order" | Order has a valid ID and accurate confirmation status, no duplicate charge | Unable to order, money deducted without order, duplicate orders created |
| Logging-in user | Enter credentials or SSO auth | Receives valid session, can access permitted features | Cannot log in, wrong permissions granted, or stuck in auth loop |
| Data-sending partner | Send payload and receive ACK | Data ingested, processed, and queryable per commitment | Success ACK returned but data lost or processed out of order |
| Support agent | Look up an order | Sees accurate status and enough info to assist | Stale data leads to wrong guidance |

Distinguish **provisional success** (HTTP 202 Accepted, message enqueued) from **final success** (order persisted, payment reconciled, async job completed). Choose criteria matching user commitments: background workflows may require two SLIs for **acceptance** and **on-time completion**.

### 3.2. Decomposing a Journey into Observable Steps

Example journey "Buyer completes payment":

1. Buyer opens cart and clicks **Place Order**.
2. System validates session/permissions; buyer may follow a guest flow if policy allows.
3. Checkout checks pricing, limits, and inventory availability.
4. Payment Adapter requests transaction authorization from the payment provider.
5. Order service persists consistent state and returns an **order ID** to the buyer.
6. Order event is emitted, and notification service sends email/SMS; this may be a **non-blocking** step for purchase confirmation, though it has its own completion deadline.

**Quality checkpoint:** Step 4 succeeding while Step 5 fails can leave money deducted with no order visible. Therefore, design must define idempotency, reconciliation, and compensation scenarios; during incident response, never blindly retry charging before checking actual state.

### 3.3. Distinguishing Mandatory Steps from Degradable Steps

| Step | Mandatory to confirm purchase? | What can be done on failure? | Recovery verification |
| --- | --- | --- | --- |
| Auth per policy | Yes for logged-in users; may differ for guests | Switch to guest flow if product and policy allow | Valid session created, no wrong permissions granted |
| Inventory check | Yes for finite goods | Block order creation if inventory cannot be verified; do not guess stock | No overselling and consistent state |
| Payment capture / authorization | Yes for prepaid methods | Switch to an allowed valid method or halt transaction | Transaction recorded exactly once |
| Persist order | Yes | Do not return "success" without state commitment | Order ID queryable with correct status |
| Send confirmation email | May not block order creation | Enqueue for controlled retry, display confirmation on screen | Notifications complete within committed deadline |
| Product recommendations | No | Hide recommendations, use safe fallback data | Main page still allows purchasing |

Being "mandatory" is **per journey and policy**, not a fixed property of a service. Record conditional branches such as prepaid/postpaid, guest/logged-in, by region, or by payment method.

### 3.4. Journey Description Template

~~~yaml
# Illustrative example data, not a schema for any specific tool
journey_id: purchase-paid-order
name: Buyer creates a prepaid order
persona: buyer
entry_point: Place Order button on web and mobile app
success_criteria:
  - receives a valid order ID
  - payment and order states are consistent
  - not charged twice
outcome_sli:
  name: valid_paid_orders_completed
  description: ratio of valid transactions completed accurately without duplication
owner_group: commerce-product
criticality: C1
mandatory_steps:
  - validate-session
  - reserve-inventory
  - authorize-payment
  - persist-order
async_followup_steps:
  - dispatch-order-confirmation
important_variants:
  - guest-checkout
  - saved-card
  - regional-payment-provider
fallbacks:
  - type: disable-product-recommendations
    requires_approval: false
  - type: switch-payment-provider
    requires_approval: true
known_risks:
  - payment-approved-but-order-missing
  - duplicated-payment-on-retry
last_validated_on: "2026-11-20"
~~~

When using the template, link it to real services, SLIs, runbooks, and contact channels; do not put access tokens or personal data into documentation.

## 4. Connecting Journeys to Dependency Graphs

### 4.1. Reading Dependency Direction Correctly

If **A calls or needs B** to complete its function, say "**A depends on B**". When B fails, A is at risk of failing or degrading. In a directed graph A → B, the arrow points from consumer → provider.

- **Downstream of A:** Components that A uses, e.g., Checkout → Payment Adapter.
- **Upstream of B:** Components that use B, e.g., Checkout is upstream of Payment Adapter.
- **Experience layer:** Web/mobile, API gateway, edge, CDN, user flows.
- **Application and data layer:** APIs, jobs, queues, caches, databases, state-sync services.
- **Platform layer:** DNS, networking, container orchestration, secrets, identity/permissions, configuration control.
- **External dependencies:** PSPs, SMS providers, auth services, partner systems.

A "supporting" component at the technical layer can create a **large blast radius** if it is a shared dependency for multiple journeys. DNS, certificates, identity providers, or traffic control may require high preparation even when users do not call them directly.

### 4.2. Example Diagram for the Purchase Journey

~~~mermaid
flowchart LR
    BUYER["Buyer"] --> WEB["Web / Mobile"]
    WEB --> EDGE["Edge / API Gateway"]
    EDGE --> CHECKOUT["Checkout API"]
    CHECKOUT --> ID["Identity"]
    CHECKOUT --> INV["Inventory"]
    CHECKOUT --> PAY["Payment Adapter"]
    PAY --> PSP["Payment Provider"]
    CHECKOUT --> ORDER["Order Store"]
    CHECKOUT --> EVENT["Order Event Bus"]
    EVENT --> EMAIL["Notification Worker"]
    EMAIL --> MAIL["Email Provider"]
    CHECKOUT -. "optional" .-> REC["Recommendation"]
~~~

The diagram shows **logical dependencies**; it does not assert that all calls happen sequentially, nor does it specify event emission order relative to data commits. In practice, transaction/outbox constraints, retry behavior, and deduplication mechanisms must be specified. For guest users, the Identity branch may be optional; for postpaid orders, the Payment Provider may not lie on the order-confirmation path. Therefore, maintain diagrams **for meaningful journey variants**, rather than relying solely on a single trace snapshot.

### 4.3. Recording Dependency Types and Failure Modes

| Type | Example | Characteristic failure impact | Signals to observe |
| --- | --- | --- | --- |
| **Synchronous (sync)** | Checkout calls Inventory over HTTP | Timeouts/5xx can immediately block requests and raise latency | Error rate, latency, timeouts, retries, saturation |
| **Asynchronous (async)** | Order Event → Notification Worker | Main flow may succeed while queues grow and notifications are delayed/lost | Queue age, backlog, consumer lag, DLQ, completion rate |
| **Data** | Order Service uses Order DB | Commit errors, stale reads, or inability to query | DB transaction error rate, replication lag, data integrity |
| **Control plane** | DNS, config service, secret manager | Running instances may stay healthy while new instances fail to start; failures spike on deploy | DNS errors, config fetch errors, restarts/readiness |
| **Shared** | Gateway, cache, cluster, network | One change can affect multiple services simultaneously | Correlated errors across region/cluster and traffic |
| **Third-party** | Payment Provider | Failures outside internal team's direct control | Approval rate per provider, error codes, latency, partner status |
| **Organizational / operational** | Deploy permissions, approvers, on-call schedules, vendor support | Cannot roll back or mobilize responders despite technical options | Tested access permissions, active contact channels |

Relationships should record **criticality, environment/region, dependency direction, timeout/retry/fallback mechanisms, owning team, and verification evidence**. Specifically distinguish **traffic-serving dependencies** from **deployment/startup/recovery dependencies**: a control plane outage may only surface during autoscale or restart.

### 4.4. Journey Maps and Technical Graphs Are Not the Same

A service call graph may show Checkout calling Recommendation, without indicating whether Recommendation is required to **create an order**. Conversely, a journey may include a customer confirmation step depending on email or manual action that distributed traces cannot fully observe.

To prevent misinterpretation, maintain a linking table: **Journey → Step → Service → Dependency → Failure impact**. The graph shows technical propagation paths; the table supplies business semantics and user consequences.

## 5. Gathering and Verifying Dependencies

Do not fully trust a diagram written by an architecture team months ago. Use multiple sources and cross-verify:

1. **Top-down from journeys:** Walk through success/failure flows with the product owner, recording each step and conditional branch.
2. **From runtime and telemetry:** Inspect distributed tracing, service mesh, API gateway access logs, message brokers, metrics, and correlated logs to see actual calls.
3. **From config and source code:** Check API clients, environment variables, endpoints, job definitions, queue subscriptions, migrations, and provisioned cloud permissions.
4. **From platform and assets:** Link databases, DNS, certificates, load balancers, clusters, cloud regions, secrets/identity, and external providers.
5. **Confirm with owners:** Ask what happens if the dependency is slow, completely down, returns bad data, or fails in only one region.
6. **Safely test hypotheses:** Use staging, controlled fault injection, game days, or evidence from past incidents to verify fallbacks and blast radius.

Traces may **miss** dependencies via batch jobs, webhooks, DNS, shared databases, rare code paths, or failures occurring before a trace is started. Conversely, an edge appearing in a trace **does not prove it is a mandatory journey dependency**. Combine system data with impact analysis.

### 5.1. Evidence Matrix for a Dependency Relationship

| Field | Illustrative example | Verification question |
| --- | --- | --- |
| Consumer → provider | checkout-api → payment-adapter | Is the call direction accurate? |
| Related journey | purchase-paid-order | Are there branches that skip this call? |
| Type / timing | Sync, at authorize-payment step | What is the impact of a 3-second delay? |
| Mandatory level | Mandatory for prepaid payments | Is an approved fallback available? |
| Failure mode | Timeout, 429, payment decline, ambiguous response | How to distinguish technical failure from valid decline? |
| Application behavior | 2s timeout, max 1 retry per policy | Is retry idempotent? Does it amplify load? |
| Owning team | payments-reliability | Who has permission to change config and contact PSP? |
| Evidence source | Prod trace + runbook + owner confirmation | When was it last checked? |
| Mitigation direction | Switch PSP if permitted, disable failing method | Who decides and which metrics confirm safety? |

Label relationships as **verified / plausible inference / unknown** along with the verification date. Put high-consequence unknown edges on a research or drill backlog rather than assuming they are correct.

### 5.2. Multi-Region, Tenant, and Version Dependencies

A service may work fine in Region A while depending on a database in Region B; or 5% of users may use a different provider. When analyzing blast radius, examine these dimensions:

- **Regions and geography:** Region/AZ, network paths, DNS routing, and replication.
- **User segments:** Free/enterprise, country, device, app version.
- **Deployment mode:** Canary, percentage rollout, feature flags, API versions.
- **Data:** Partitions, shards, tenants, encryption key stores, and sync mechanisms.
- **Time:** Hourly batches, peak traffic, cache TTLs, backlog accumulation time.

Two charts with the same aggregate error rate can reflect vastly different impacts if a bug hits only paying customers or high-value payment orders. Use appropriate SLI segmentation, while avoiding personally identifiable data in dashboards or incident reports.

## 6. From Dependency Maps to Response Prioritization

### 6.1. Path and Blast-Radius Analysis

For a failure at node X:

1. Find **services that directly and indirectly depend on X**.
2. Check which journeys use those services, and whether X is **mandatory** in the failing branches.
3. Determine actual scope: failure rate, user segments, regions, duration, stuck transactions, or inconsistent data.
4. Check whether any fallback is active, side effects triggered after fallback activation, and its limitations.
5. Contact owners of affected services and owners of dependencies showing error signals; IC coordinates if it crosses team boundaries.

For example, a shared DNS resolver can break both Login and Checkout even though neither service calls the other. Seeing two teams page simultaneously is a **clue to look for a common cause**, not proof that Login broke Checkout.

### 6.2. Failure Amplification Mechanisms

| Mechanism | Progression | Reference prevention / mitigation |
| --- | --- | --- |
| **Retry storm** | Downstream slows, upstream retries simultaneously and overloads downstream further | Exponential backoff with jitter, retry limits, end-to-end deadlines |
| **Shared resource exhaustion** | Connection pools/workers fill up, unrelated services fail together | Bulkheads, concurrency limits, rate limits, quotas |
| **Cascade timeout** | One slow call ties up threads and makes other calls wait | Appropriate timeouts, circuit breakers, safe degradation |
| **Queue backlog** | Workers slow down, completion time rises even though API still returns 202 | Measure message age, bounded consumer scaling, DLQ, controlled replay |
| **Out-of-order events** | Retries/delays cause state writes out of expected sequence | Idempotency, versioning/sequence numbers, reconciliation |
| **Control plane failure** | Deploys/scales/restarts fail, errors surge during changes | Fallback configs, operating on last-known-good state when appropriate |
| **Vendor dependency** | PSP/SMS/SSO fails by region or provider | Per-provider monitoring, tested backup plans with approval authority |

A fallback plan is **not always safe**. Skipping inventory checks or authentication just to "keep the system running" can cause data corruption or severe security risks. Evaluate correctness, safety, and decision authority before putting a fallback into a runbook.

### 6.3. An Ongoing Incident May Not Match Expected Criticality

Suppose Checkout is C1, but only 0.1% of requests in a test region fail, while a C2 invoice extraction tool goes completely down on a financial close deadline, blocking many businesses from meeting obligations. Responders must **assess severity from current data and organizational rules**, updating the level as impact grows or shrinks.

Criticality guides **upfront investment in monitoring, on-call, recovery plans, and drills**; journey and dependency maps enable **accurate triage when an incident happens**.

## 7. Selecting Journey-Aligned SLIs and Alerts

Measuring only CPU and pod status can blind operations teams to real user failures. Combine:

- **Outcome SLIs:** Valid checkout completion rate, accurate orders created, valid login success rate.
- **Latency SLIs:** End-to-end journey latency at appropriate percentiles, async job/notification completion time.
- **Correctness SLIs:** Payment–order state mismatch rate, duplicate transactions, corrupted or lost data.
- **Segmented SLIs:** Region, tenant class, payment method, app version.
- **Dependency signals:** Per-downstream error/timeout rate, queue age, DB latency/replication lag, vendor status.
- **Active checks (synthetic):** Safe test transactions from a user vantage point, controlled to avoid real charges or unintended side effects.

### 7.1. Sample Metric Definition

Example SLI "valid prepaid order completion rate":

\[
\text{Journey success rate}
= \frac{\text{valid journeys completed accurately}}
{\text{total valid journeys started}}
\]

**Must agree upfront on**:

1. What counts as a journey "starting": user click, first request sent, or transaction ID? If someone clicks multiple times, how is it counted?
2. Criteria for "valid": Are requests failing due to invalid user input, legitimate fraud declines, or user cancellations excluded from the denominator?
3. "Completed accurately": Order committed, payment consistent, no duplicates, and proper status displayed.
4. Observation window: Async transactions may complete minutes later; measure by cohort and business deadline.
5. Measurability: Can events be dropped or duplicated? Can client and server data be reconciled?

**Measuring the wrong denominator leads to wrong conclusions.** Counting only HTTP 200 from Checkout could count a transaction that took money without creating an order as a "success". Measuring only requests reaching the backend misses CDN failures blocking users beforehand.

### 7.2. From Detection to Recovery Verification

| Phase | What to observe | How to use it |
| --- | --- | --- |
| Detection | Journey success rate drops, latency spikes, synthetic tests fail | Trigger incident review |
| Scoping | Segments by user/region/version, affected volume | Triage severity per policy and update IC |
| Isolation | Traces, error codes, saturation, queue age, external dependencies | Build evidence-based hypotheses and engage right owners |
| Mitigation | Error rate after rollback/circuit breaker, shifted region load, data correctness | Verify mitigation effectiveness and safety |
| Recovery verification | Journey succeeds again, old transactions reconciled, backlog returns to normal | Declare recovery only with end-to-end evidence |
| Post-incident | Is the map still accurate, which checks were missing, did alerts reach the right people | Update runbooks, SLIs, diagrams, and drills |

A green error-rate graph is not enough: check backlogs, pending transactions, data state, and every affected segment. If data or financial discrepancies occurred, reconciliation workflows may continue after traffic-serving paths stabilize.

## 8. Minimum Operational Documentation for Incidents

For each critical journey, create a concise **journey card** linking to service profiles and runbooks. It should contain:

| Information group | Minimum content |
| --- | --- |
| Goal | Which user, doing what, success criteria |
| Criticality | Criticality, rationale, failure consequences, sensitive timeframes |
| Mandatory path | Mandatory steps and accountable services per variant |
| Major dependencies | Shared systems, third parties, data, async events |
| Observability | Journey SLIs, dashboards, synthetic tests, dependency alerts |
| Response | On-call routes, owners, cross-team contacts, starting runbook |
| Mitigation | Tested fallbacks, constraints, decision-making authority |
| Recovery verification | End-to-end checks, remaining data/batch/backlog checks |
| Confidence | Evidence sources, verification date, recent architecture changes |

**Example abbreviated journey card:**

| Attribute | Journey "Pay for a prepaid order" |
| --- | --- |
| Success outcome | Buyer has one valid order ID and one consistent payment outcome |
| Affected group | Prepaid buyers across deployed regions |
| Mandatory path | Edge → Checkout → Inventory/Payment Adapter → Order Store |
| Supporting path | Order Event → Notification; optional Recommendation |
| Key metrics | Accurate order completion rate, end-to-end p95, payment–order mismatch count |
| Supporting alerts | PSP approval/timeout, DB commit errors, event backlog |
| Mitigation | Hide supporting features; switch provider when policy permits; reconcile before retrying transactions |
| Recovery | Sample transactions succeed; journey metrics return to target; pending items handled; no double charges |

Store the card somewhere easy to open from dashboards, alerts, and runbooks. If the organization already has a service catalog, link to the catalog for owners and on-call schedules; do not create a second owner source that easily drifts out of sync. Designate a group accountable for **maintaining the journey**, which may differ from individual service owners along the path.

## 9. Illustrative Response Scenario

### 9.1. Scenario

At 09:05 during a sales event, the overall dashboard shows normal CPU and pods, yet order completion rate drops from 98% to 67%. Traces show increasing timeouts calling Payment Adapter; simultaneously, the email queue backs up. One group concludes "Notification is causing the bottleneck" due to the large queue size; another claims "Payment Provider is down".

Applying the prepared map:

1. **Determine impact:** Measure journey success by payment method, region, customer segment, and start time. Check client-side errors, not just backend.
2. **Identify the mandatory path:** Payment Adapter is a mandatory step for prepaid orders in this scenario; Notification is asynchronous. The email backlog may be a shared symptom or a separate incident, not yet a proven root cause.
3. **Isolate:** Correlate payment traces with error codes and provider status; check saturation/retries, idempotency, and transactions approved by the provider where orders were not persisted.
4. **Coordinate:** Per severity policy, mobilize an IC if scope is large; the IC assigns someone to investigate payments, someone to measure customer impact, someone to track data integrity, and someone to handle communications.
5. **Safe mitigation:** Evaluate disabling the failing payment method or switching to a tested backup provider; do not bulk-retry transactions with unknown status.
6. **Communicate:** Clearly state which journey is affected, timeframe, and workarounds; do not assert root cause without sufficient evidence.
7. **Recover:** Run end-to-end prepaid order tests, monitor success by segment, verify no duplicate charges, and reconcile pending transactions; drain notification backlog per its own commitment.
8. **Improve:** In a blameless postmortem, document unclear dependency edges, observability gaps, load-amplifying retries, how runbooks helped or hindered, and assign owned action items.

### 9.2. Sample Status Statements

**Initial update:** "Since approximately 09:05, a portion of customers using prepaid payments have been unable to complete order placement. We are verifying the scope by payment method and checking the status of transactions with uncertain outcomes. The response team is applying impact-mitigation measures."

**Recovery update:** "Prepaid order completion rates have returned to target levels during the monitoring window, test transactions are working, and no new errors are observed in previously affected segments. Pending transactions are still being reconciled separately; we will continue updating affected cases."

This communication focuses on **user experience, certainty level, and remaining work**; there is no need to speculate on technical culprits or individuals.

## 10. Implementation Workflow in a DevOps/SRE Team

### Phase A — Scope High-Impact Areas

List critical journeys with the product/business owner. Pull data on recent errors and incidents, peak hours, sensitive customer groups, and legal obligations. Pick the **top 3–5 most critical journeys** first as a template rather than trying to map every corner upfront.

**Output:** Journey list with actors, completion criteria, failure consequences, and prioritization rationale.

### Phase B — Work Top-Down from Journey to Tech

In a workshop with product, developers, SRE, and support:

1. Draw business steps and key branches.
2. Assign deployed services/components to each step.
3. Mark mandatory steps, degradable steps, async states, and final outcomes.
4. Add platform, data, regional, and external vendor dependencies.
5. Gather relevant owners, runbooks, SLIs, and dashboards.

**Output:** Journey map, dependency graph, and journey-step-service matrix.

### Phase C — Cross-Check Against the Live System

Compare diagrams with traces, logs, queue subscriptions, deployment configs, and cloud diagrams. Inspect rarely used paths such as backup providers, guest login, region failover, retries, and replays. Flag unverified relationships with an owner and due date.

**Output:** Map annotated with confidence levels per edge, avoiding equating drawings with reality.

### Phase D — Connect to Response

Build journey-oriented dashboards, alerts on outcome SLIs and dependency signals, and link on-call schedules and runbooks. Define thresholds for paging an IC based on **incident impact**; compile approved mitigations and testable recovery steps.

**Output:** Journey cards openable directly from alerts/incident tickets.

### Phase E — Drill and Update

Run controlled tabletops or game days: simulate PSP timeouts, localized DNS failures, stalled consumers, database lag, or region loss. Participants must explain:

- Which journeys are affected immediately, and which after a delay?
- Which dependencies are mandatory, and which can degrade safely?
- Which signals determine actual user scope?
- When to activate Incident Command and pull in additional owners?
- What recovery criteria apply beyond alerts clearing?

**Output:** Documented gaps, updated runbooks/alerts/diagrams, and re-tested failed response paths.

### Phase F — Maintain Through Change

Add a journey/dependency review step when changing APIs, splitting services, switching providers, adding regions, toggling feature flags, modifying payment methods, or altering business flows. After an incident, compare what the team **expected** to happen with what **actually** happened. Record lifecycle and verification dates; avoid letting an old diagram stand as unchecked "truth".

## 11. Metrics for Measuring Readiness Map Quality

| Metric | Calculation or test method | Meaning |
| --- | --- | --- |
| Critical journey coverage | Priority journeys with success criteria and owners / total priority journeys | Have the experiences to protect been defined? |
| Mandatory path coverage | Journeys with confirmed mandatory steps, key branches, dependencies, and fallbacks / total priority journeys | Are value-delivery conditions understood? |
| Outcome SLI coverage | Critical journeys with measurable final outcomes / total critical journeys | Can user-facing failures be seen? |
| Verified dependency coverage | Critical edges with recent evidence and owners / total critical edges | How trustworthy is the graph? |
| Recovery check coverage | Priority journeys with end-to-end tests and data criteria / total priority journeys | Can recovery be declared with evidence? |
| Drill quality | Rate of simulated scenarios where teams find the right owners, mandatory paths, and mitigation channels on target | Is the map usable under real pressure? |
| Discrepancy rate in incidents | Incidents delayed by missing dependency edges or wrong branches / reviewed incidents | Where should improvements be prioritized? |

Set thresholds based on organizational reality and prioritize high-consequence gaps. "100% diagrams drawn" means little if they cannot route responders or detect failing user journeys.

## 12. Common Mistakes and How to Fix Them

1. **Tagging every production component "critical".** Result: lack of investment prioritization. Classify based on journeys, consequences, and substitutability, with rationale.
2. **Confusing criticality with severity.** C1 guides preparation; incident severity must be assessed from ongoing impact and triage policy.
3. **Drawing only API calls and ignoring data, queues, vendors, DNS, or manual steps.** Use multi-source verification and failure scenarios to expand the graph.
4. **Equating HTTP 200 with business completion.** Define SLIs from final outcomes, latency, and data correctness.
5. **Treating every edge in a trace as mandatory.** Label step types, conditions, and fallbacks per journey.
6. **Ignoring rarely used branches.** Paths like backup providers, guest flows, or region failovers often break when needed most; test them under control.
7. **Unbounded retries when downstream is slow.** Can amplify failures; use deadlines, backoff, load limits, and idempotency.
8. **Checking only green service status after rollback.** Check user experience, pending transactions, queues, and data state.
9. **Assigning no one to update journey maps.** Architecture changes while diagrams stay frozen; tie updates to change workflows and postmortems.
10. **Inferring causality from correlation.** Two simultaneous failures may stem from a shared dependency; use traces, metrics, timelines, and hypothesis testing.

## 13. Practical Exercise

**Context:** A medical appointment booking product has these components: Web, Identity, Appointment API, Slot Database, Payment Adapter, payment provider, Notification Worker, SMS Provider, and Recommendation. Users must log in to book; they can choose prepaid or pay-at-clinic. Once booked, the system displays an appointment code; SMS is sent asynchronously. Three events occur:

- **A:** Identity fails in one region; 35% of users cannot log in.
- **B:** SMS Provider rejects messages for 45 minutes, though the appointment code still displays after data is saved.
- **C:** Payment Adapter times out on one prepaid method; some transactions were approved by the provider, but it is unclear whether Appointment API saved the booking.

**Tasks:**

1. Draw two journeys: **prepaid booking** and **pay-at-clinic booking**. Identify final success, mandatory paths, async steps, and branches not needing Payment Adapter.
2. Provisionally classify the criticality of Identity, Appointment API, Slot Database, Payment Adapter, Notification Worker, and Recommendation; for each tier, state the rationale and conditions that could alter the rating.
3. Draw the dependency graph with arrow direction following **consumer → provider**. Add shared platform dependencies the team should inspect.
4. For events A/B/C, state affected journeys, user groups, data needed to assess severity, and safe mitigation options.
5. Propose at least three **user-outcome** SLIs, one SLI for async processing, and two **recovery** checks (including correctness).
6. Explain why **payments must not be automatically retried** in event C while transaction state is unclear; propose reconciliation and duplicate-prevention measures.
7. Write a blameless status update clearly distinguishing what is known, what is uncertain, and ongoing actions.

**Self-check hints:**

- Identity is a mandatory dependency in both journeys per the exercise policy. Payment Adapter is mandatory only for the prepaid branch. Recommendation is not on the mandatory path to book.
- SMS Provider does not block **booking at that moment** if the code is already saved/displayed, though SMS delivery time and communication obligations must be measured; consequences may grow over time.
- "Payment approved but booking status unclear" is a **data consistency and duplicate transaction** risk requiring reconciliation/idempotency before retrying.
- If Identity fails in one region, service criticality alone does not dictate severity; actual percentage of affected users, duration, and fallbacks are the inputs for assessment.

## 14. Readiness Checklist for a Critical Journey

- [ ] Has **persona, starting point, success outcome**, deadlines, and key journey variants.
- [ ] Has **prioritization/criticality rationale** based on user, data, business impact, and obligations.
- [ ] Every step distinguishes **mandatory, optional, async**, and approved fallbacks.
- [ ] Has a dependency graph with correct direction, covering key **services, data, platform, regions, and vendors**.
- [ ] Has evidence for critical edges; **unverified areas** are flagged.
- [ ] Links to owners, on-call routes, supporting teams, and runbooks for services along the path.
- [ ] Has **user-outcome** SLIs and technical signals sufficient for detection, scoping, and root-cause search.
- [ ] Has ways to verify **data correctness**, idempotency, backlogs, and pending transactions post-mitigation.
- [ ] Has **safe mitigation** plans, limits, and authorized decision-makers.
- [ ] Has guidance on when to activate **Incident Command** and how to communicate impact updates.
- [ ] Tested via drills/tabletops; has verification date, maintainer, and post-change update process.

**Key takeaway:** A critical journey is considered response-ready only when the team can trace from **user symptom → journey step → services and dependencies → capable responders → mitigation measures → recovery evidence**. This chain makes incident management evidence-based, avoids guesswork, and drives continuous improvement after every drill or incident.
