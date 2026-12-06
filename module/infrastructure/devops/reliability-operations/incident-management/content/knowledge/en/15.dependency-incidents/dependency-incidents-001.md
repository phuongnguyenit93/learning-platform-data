# Identifying External, Internal, and Shared Dependencies

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** At 10:08, the order completion rate drops while users of three different products report being unable to log in. Checkout API is still running, CPU is low, and health checks return success. The Checkout team suspects the payment provider; the Identity team suspects a recent change; the Platform team sees intermittent query errors on internal DNS. The status pages of two external providers report no incidents, yet staff logins to the dashboard are also starting to fail.

In this situation, asking “which service is broken?” is not enough. Responders must know **which service depends on which service**, **whose sphere of control each dependency falls under**, **which dependencies are used by multiple journeys**, and **how many other services a failure at one point can propagate to**. Failing to identify dependencies can cause multiple teams to roll back the wrong changes simultaneously, continuously retry against an already overloaded system, shift traffic to a region with insufficient data, or declare recovery while background jobs are still failing.

This lesson builds the capability to **identify and verify dependency relationships** for detection, severity classification, Incident Command organization, investigation, mitigation, recovery verification, and communication during incidents. The focus is on **external, internal, and shared dependencies**; specific technical remediation actions must still follow the runbooks, decision authorities, and change policies of the actual system.

**After this lesson, learners will be able to:**

1. Classify a dependency relationship by **organizational boundary** and **sharing scope** without mistaking them for three mutually exclusive categories.
2. Draw a dependency graph with **call direction**, synchronous/asynchronous mode, data/control paths, and fallback branches.
3. Build a dependency catalog from **user journeys** down to services, platform, network, identity, databases, vendors, and response tooling.
4. Identify **direct, indirect, hidden, conditional, critical, and degradable dependencies**, along with common points of failure.
5. Use multiple sources of evidence to verify diagrams instead of relying solely on outdated architecture diagrams.
6. Assess **blast radius**, fault propagation speed, and business/data impact when a dependency degrades.
7. Distinguish “the provider is failing” from “our integration is failing” based on verifiable evidence.
8. Prepare profiles for owners, on-call, vendor escalation, measurement signals, limits, and conditional degradation plans.
9. Practice cross-team incident coordination, recovery verification, and updating catalogs after a blameless postmortem.

## 1. What is a dependency in service operations?

A **dependency** is a component, service, capability, data source, or process that **a specific system behavior relies on** to complete as expected. Dependency relationships must be described by **journey or operation**, not merely by whether two components have a network connection.

Examples:

- Checkout needs Payment Adapter for **prepaid payment**.
- Checkout needs Order Database to **persist orders**.
- Checkout may not need Notification Worker to respond immediately during order creation, yet **customers are still impacted** if confirmation emails arrive late.
- On-call needs Identity Provider or an approved backup authentication path to **log in to administrative tools**.
- Depending on the architecture, the system needs KMS to **decrypt secrets or sign data**, even when the service has already deployed successfully.

A network connection seen in a trace **does not prove** it is a critical dependency: it could be telemetry, prefetch, an optional task, or a deprecated call path. Conversely, a dependency not appearing in traces at the time of observation **does not mean it does not exist**: failover, certificate renewal, instance startup, lease renewal, and end-of-day processing may run only conditionally.

### 1.1. Naming the dependency edge direction correctly

This lesson uses the convention:

**A → B means “A depends on B to complete a described capability.”**

If Checkout calls Payment Adapter, the edge is **Checkout → Payment Adapter**. When Payment Adapter fails, Checkout can be affected in the direction opposite to the dependency arrow. Explicitly stating the convention prevents reading graphs backward and misanalyzing blast radius.

An edge should also carry labels: **what it depends on for**, **when**, **criticality**, **how it fails**, and **owner**. Simply writing “Checkout → DB” does not tell you whether it is for reading products, writing orders, or checking payment status.

## 2. Three terms are two classification axes, not three mutually exclusive buckets

The easiest mistake to make: **internal/external** answers “who owns, operates, or controls the component?”, whereas **shared** answers “how many services/journeys simultaneously need that component?”. Therefore, **a dependency can be both external and shared**, or **both internal and shared**.

### 2.1. Axis A — Control boundary

| Group | Signs | Examples | What to prepare |
| --- | --- | --- | --- |
| **Internal dependency** | Component directly managed by the organization or changeable operationally under policy | Company Order Database, self-operated Identity service, Platform message broker | Service owner, on-call, access runbook, configuration, and recovery path |
| **External dependency** | Component/capability provided or operated by another organization; you can configure the integration but do not own the provider's control plane | PSP, SMS provider, SaaS authentication service, partner API, managed DNS/CDN | Internal integration owner, vendor contact/SLA, quota limits, independent telemetry, plan for vendor degradation |
| **Shared/mixed responsibility** | One party operates the platform, your team is responsible for config, data, or integration | Managed database, cloud IAM, payment gateway via a custom-written adapter | Separate vendor service errors from your own config, account, permission, and application errors |

**This boundary is operational**, not just where servers are located. A managed database residing in the company's cloud account may have its infrastructure operated by the cloud provider, while the organization remains responsible for schema, backup policy, IAM, and queries. Ownership must be **described by layer** rather than forcing everything into “the vendor's” or “ours”.

### 2.2. Axis B — Sharing scope

| Group | Signs | Examples | Risks |
| --- | --- | --- | --- |
| **Dedicated to one service/journey** | Only one consumer or verified isolated scope | Dedicated cache for Recommendation | Impact can be isolated relatively well |
| **Shared** | Needed simultaneously by multiple consumers, services, tenants, teams, or journeys | Identity/SSO, DNS, payment gateway, event bus, cloud region, shared cluster | Large **blast radius**; multiple teams reporting errors simultaneously; resource contention |
| **Conditionally shared** | Used by multiple systems only in a certain mode or at a specific time | DR region, certificate issuance service, KMS used at startup, end-of-day batch system | Failures can remain hidden until scaling, deployment, failover, or rotation |

**Shared** does not necessarily mean multi-tenant. A singleton database serving two different journeys can also be a shared dependency. Conversely, using the same cloud vendor across **genuinely independent failure domains** can yield a different blast radius; you must verify the architecture rather than inferring from the vendor logo.

### 2.3. Two-axis combination matrix

|  | Dedicated | Shared |
| --- | --- | --- |
| **Internal** | Product cache serving only Recommendation | Internal DNS, shared event bus, internal Identity service |
| **External** | Partner verification API used by only one product | Shared PSP across multiple apps, shared CDN, shared SaaS IdP |
| **Mixed** | Managed DB used for a single system | Shared managed message broker; shared cloud network/account |

**Mandatory takeaway:** The three labels in the lesson title are not a “pick one of three” choice. When building a catalog, maintain **two independent fields**: `ownership_boundary` and `sharing_scope`, alongside owner and failure domain.

## 3. Additional axes for predicting real impact

Classifying internal/external/shared is the first step; incident triage also needs to understand:

| Axis | Common states | Significance during an incident |
| --- | --- | --- |
| **Relationship level** | Direct / indirect / transitive | Deep dependencies can still break user outcomes |
| **Call style** | Synchronous / asynchronous / batch / event-driven | Immediate impact vs. delayed appearance as lag and backlog |
| **Required vs. optional** | Hard dependency / soft dependency / degradable path | Can the journey complete when the component fails? |
| **When used** | Runtime / deploy-time / startup-time / failover-time / maintenance-time | Normal-runtime health checks may miss failures |
| **System layer** | Data plane / control plane / identity / observability / communication | Losing ability to fix/observe can prolong an incident even if traffic still flows |
| **Impact direction** | Read / write / authenticate / sign / orchestrate / audit | Which invariants are threatened? |
| **Scope** | Region / AZ / account / tenant / cluster / global | Error propagation level and containment capability |
| **Relationship confidence** | Verified / inferred / untested / stale | Do not use untested assumptions as the basis for risky failover |
| **Redundancy** | None / active-active / manual switch / conditional fallback | Is it truly independent and does it preserve data integrity? |

### 3.1. Synchronous dependencies

Checkout calls Payment Adapter and waits for an answer before confirming a prepaid order. If Payment Adapter times out, the request may be slow, exceed the deadline, fail, or enter a state where it is **uncertain whether the transaction was approved**. Unbounded retries can amplify load. **Deadlines, timeouts, retry policies, idempotency, and business outcomes** must be explicitly documented.

### 3.2. Asynchronous dependencies

Order Service writes the order and then emits an event for Notification Worker to send an email. If the worker fails, **the order may still be created correctly** while the email is delayed. Conversely, if event publishing fails and the outbox mechanism is not controlled, the system might return success while dropping critical work. Distinguish the **primary commit point**, **event delivery**, **consumer processing**, and **final outcome**.

### 3.3. Time-conditional hidden dependencies

A service can run for days on existing tokens; only when tokens expire or instances restart does it need IdP/KMS/DNS. Thus, a control-plane outage may surface only during autoscaling or deployment. The catalog must record relationships that **do not appear in everyday traffic** yet determine recoverability.

## 4. Start from user journeys, not from a microservice list

An inventory of hundreds of services tells you nothing about the consequences of an outage unless it is linked to **user and business outcomes**.

### 4.1. Journey decomposition tree

For example, an e-commerce platform has three journeys:

| Journey | Outcome considered successful | Prominent dependencies |
| --- | --- | --- |
| **Login** | User creates a valid session and accesses permitted functions | Edge/CDN, Identity, token signing key, session store |
| **Prepaid order placement** | Order is validly persisted and payment state is clear, without duplicates | Checkout, Order DB, Payment Adapter, PSP, fraud/risk service if mandatory |
| **Confirmation delivery** | User receives email/SMS within the committed timeframe | Event Bus, Notification Worker, external provider, template config |

Each journey should have:

1. **Measurable start and end points:** Do not use “API 200” if the business requires a final data state.
2. **Required steps:** Failure if that step fails.
3. **Optional or post-processing steps:** Can degrade while still causing customer impact.
4. **User segments/partitions:** Region, tenant, product tier, payment method.
5. **Source of truth:** Which database/ledger/provider determines a valid outcome?
6. **Tested fallback paths:** Do not confuse “having two endpoints in config” with the ability to switch safely.

### 4.2. Critical path and cut points

If prepaid ordering must traverse **Checkout → Payment Adapter → PSP**, a failure in any component on this path can block the outcome. However, if the application supports cash-on-delivery, PSP may not lie on the critical path for **every** order. Map **by method**, rather than unconditionally claiming “all checkout depends on PSP.”

A **cut point** is a component whose loss can block all or a large set of success paths. Shared Identity, DNS, or token-signing mechanisms can be cut points for multiple journeys. Marking cut points helps prioritize investigation and prepare game days.

## 5. Drawing a directed, labeled dependency graph

### 5.1. Graph for an illustrative system

~~~mermaid
flowchart LR
    USER["Buyer"] --> EDGE["CDN / Edge (external, shared)"]
    EDGE --> WEB["Web / Mobile API (internal)"]
    WEB --> ID["Identity (internal, shared)"]
    WEB --> CHECKOUT["Checkout (internal)"]
    CHECKOUT --> ORDER["Order DB (internal)"]
    CHECKOUT --> PAY["Payment Adapter (internal)"]
    PAY --> PSP["Payment Provider (external, shared)"]
    PAY --> RISK["Risk API (external)"]
    ORDER --> BUS["Event Bus (internal, shared)"]
    BUS --> NOTIFY["Notification Worker (internal)"]
    NOTIFY --> SMS["SMS Provider (external)"]
    ID --> KMS["Managed KMS (external/managed, shared)"]
    CHECKOUT --> DNS["DNS / Service Discovery (shared)"]
    ID --> DNS
    PAY --> DNS
~~~

In this diagram, arrows from the buyer to Edge and Edge to API represent the **request path**, while edges between services and downstream resources represent **consumption/dependency relationships**. When using a graph for automated dependency calculation, **standardize on a single edge type** and label it clearly; do not mix request paths with ownership relationships without distinction.

**Immediate takeaway:** Checkout and Identity both use DNS, so a DNS failure can produce symptoms in both payments and logins. PSP is external and may be shared across multiple apps; Event Bus is internal and shared; Managed KMS carries mixed responsibility between the provider and the company's IAM/key configuration.

### 5.2. Pure dependency graph for blast radius analysis

~~~mermaid
flowchart TD
    J1["Journey: Login"] --> ID["Identity"]
    J2["Journey: Paid checkout"] --> C["Checkout"]
    J3["Journey: Email confirmation"] --> N["Notification"]
    C --> P["Payment Adapter"]
    P --> V["External PSP"]
    C --> D["Order DB"]
    D --> B["Shared Event Bus"]
    N --> B
    ID --> S["Shared DNS"]
    C --> S
    P --> S
    N --> S
~~~

In this graph, **every arrow means A depends on B**. When Shared DNS degrades, you can trace backward to consumers **Identity, Checkout, Payment Adapter, Notification**, and from there infer the journeys at risk. This is the **candidate blast radius**, not automatic proof that every journey has failed: caches, deadlines, fail-open/fail-closed behavior, and fallback branches can alter the actual impact.

### 5.3. Recording edge relationship types and conditions

For each critical edge, record:

- **consumer → dependency** and purpose;
- **call_type:** synchronous, asynchronous, periodic, startup, deployment;
- **criticality:** required, conditional, optional; and conditions;
- **failure_behavior:** timeout, queue, reject, fallback, stale cache, retry;
- **scoping:** region, tenant, endpoint, environment;
- **control/data boundary:** what sensitive data or permissions cross the edge;
- **observability:** metrics, traces/spans, error codes, and user measurements;
- **owner/reviewer** and verification timestamp.

Looking only at boxes and lines makes it very hard to make safe decisions during incidents involving data-loss risk.

## 6. Finding internal dependencies

Internal dependencies can usually be investigated more deeply and acted on directly, but **that does not mean every on-call engineer has access rights**. The owner of a shared platform may differ from the owner of the calling service.

### 6.1. Discovery sources

| Source | Commonly uncovers | Limitations |
| --- | --- | --- |
| **Service catalog/CMDB** | Owner, service ID, declared dependencies | Can be outdated or miss dynamic call paths |
| **Repository/config/IaC** | Endpoints, SDKs, DNS, databases, queues, secrets references | Runtime-initialized dependency paths may not be fully visible |
| **Distributed tracing** | Actual inter-service calls within a request | Misses async, batch, startup health paths, or sampled-out traces |
| **Network/service mesh telemetry** | Traffic between workloads and endpoints | Insufficient to explain semantics or business outcomes |
| **Metrics/logs** | Timeouts, error classes, queue age, consumer lag, DB saturation | Can be missing when primary observability fails |
| **Deployment/incident history** | Components that frequently fail together after rollouts | Correlation does not prove causation |
| **Owner interviews/tabletops** | Hidden relationships, manual steps, failover scenarios | Relies on memory; needs technical evidence where possible |
| **Synthetic/end-to-end tests** | Journey outcomes under a failure condition | Requires proper segmentation; tests may not cover all traffic |

**Do not simply scan code and treat package imports as runtime dependencies.** Build-time packages, non-network libraries, dead endpoints, and control-plane dependencies must be classified separately. The goal is **which capability is lost when component B is unavailable**.

### 6.2. Structure of shared internal platforms

An enterprise may centrally operate:

- Authentication/Authorization;
- DNS/service discovery;
- message/event broker;
- self-hosted secret manager or key broker;
- CI/CD and artifact registry;
- network gateway, ingress, or service mesh control plane;
- observability, alerting, and incident tracker;
- database cluster or object storage;
- feature flag service;
- quota/rate-limit gateway.

Each component can be a **runtime dependency** of the product, a **deploy/recovery dependency**, or both. A shared CI/CD outage does not necessarily cut user service immediately, but it can **prevent rollback when truly needed**; therefore it still belongs on Incident Management's risk map.

## 7. Finding external dependencies

External dependencies include partner APIs, SaaS, managed DNS/CDN, cloud services, payments, email/SMS, anti-fraud, third-party identity, market data, and many other platforms outside direct operational control.

### 7.1. Separating vendor capability from integration configuration

| Layer | Who can affect it? | Example failure causes | Useful evidence |
| --- | --- | --- | --- |
| **Service provider** | Vendor operating the platform | Upstream 5xx endpoints, regional outage, platform-side quota | Provider incident/status, request IDs, external probes |
| **Network/connectivity path** | ISP, DNS, cloud network, our config | Bad DNS, TLS handshake fail, broken route | DNS/TLS timing, network telemetry by source and region |
| **Our account configuration** | Internal integration/IAM owner | Expired key, quota plan, API permissions, wrong callback URL | Config/change history, auth error codes |
| **Our adapter/client library** | Service owner | Retry storm, parser bug, overly short timeout, bad idempotency | Deploy history, traces, sanitized request/response samples |
| **Business outcome** | Multiple cooperating parties | PSP returns approved but order not committed | Reconciliation ID, authoritative source of the transaction |

**Do not conclude “vendor down” just because the client receives a timeout.** Timeouts can stem from DNS, network, certificate configuration, connection pools, rate limits, response-handling errors, or upstream. Compare across multiple sources and record confidence levels.

### 7.2. Information needed for each vendor

- **Vendor ID and integrated product**, endpoint/region, or tenant/account.
- **Dependent business capabilities**, customer segments, and criticality.
- **Contract/SLA/SLO** if any, along with measurement limits; do not infer SLA from status page state.
- **Quota/rate limits** and 429/throttling behavior when exceeded.
- **Timeouts, retries, idempotency, webhook semantics** of the client and API contract.
- **Verified status page and support channels**; priority escalation if available.
- **Internal integration owner**, vendor relationship owner, and relevant on-call.
- **Degradation/fallback plan** and safety conditions, especially for financial writes or sensitive data.
- **Independent operational evidence** such as synthetic journeys and business outcomes.
- **Data/privacy boundaries** and restrictions on sharing data externally.

The vendor relationship owner is not always the person who can roll back the adapter. Record **business/vendor liaison** and **technical integration owner** separately where appropriate.

### 7.3. Indirect dependencies through a vendor

For example, the system calls an external identity API; that API in turn depends on DNS or another data provider. You may not see the vendor's internal graph, yet you still need to record **observable operational dependencies**, multi-region status, quotas, and vendor-disclosed details.

Do not invent internal vendor edges as though verified. Use the label **unknown/provider-managed** and document knowledge boundaries. Unobserved failure domains can still exist.

## 8. Shared dependencies and common-mode failure

**Common-mode failure** is a single cause or failure domain that can degrade multiple components simultaneously, even if they appear superficially to be separate incidents.

Examples:

- Internal DNS fails, causing Login, Checkout, Billing, and monitoring tools to time out together.
- A cloud region loses networking, making Order DB, queues, and CI runners unavailable simultaneously.
- A shared Identity Provider for customers and staff fails, blocking both the product and response paths.
- A shared external API quota is exhausted, causing multiple apps to receive 429s.
- A shared Managed KMS becomes unavailable when workloads need to decrypt secrets at startup.
- A shared Event Bus fills up, causing consumer lag to climb across many consumers and delaying notifications.

### 8.1. Easily overlooked sources of “sharing”

| Shared layer | Examples | Symptoms on failure |
| --- | --- | --- |
| **Infra** | Region, cluster, shared ingress, NAT, egress gateway | Multiple services fail in the same region or egress path |
| **Identity** | SSO, IAM policy, certificate authority, token signing service | 401/403 or inability to create sessions across multiple apps |
| **Data** | DB cluster, storage pool, KMS, shared cache | Concurrent latency/transaction failures, consistency issues |
| **Messaging** | Broker, topic namespace, consumer quota | Backlogs across multiple queues, cascading event lag |
| **Vendor** | PSP, SMS, anti-fraud, CDN, shared API quota | Errors sharing the same code/vendor/tenant, potentially by cohort |
| **Operations** | Pager, chat, CI/CD, runbook wiki, observability | On-call teams lose ability to coordinate, view metrics, or apply fixes |
| **Human/process** | One on-call covering many services, one approver, one credential custodian | Slow response or lack of appropriately authorized responders |

**Shared does not mean every consumer is affected equally.** When a shared queue broker overloads, high-priority consumers may still retain quota while low-priority flows lag; a shared cluster may affect only namespaces sharing node affinity. Analysis must account for **partitions and resource limits**.

### 8.2. Same vendor does not automatically prove independence or shared failure

Two systems running on the same cloud can have accounts, regions, and networks separated enough to be independent for some incidents, yet still share IAM/control plane or provider-wide failures. Conversely, two different vendors may rent the same DNS/CDN infrastructure or share a data source. When designing a “backup vendor,” ask **what shared points of failure still exist**.

What matters is **measuring failure domains by scenario**, rather than treating “multi-vendor” as an automatic fix for every outage type.

## 9. Distinguishing blast radius from verified scope

A graph answers “**where might be affected**,” while telemetry and user reports answer “**where is actually affected right now**.”

### 9.1. Three scope layers

1. **Theoretical blast radius:** All consumers with a dependency path to the suspected component, including conditional dependencies.
2. **Observed impact:** Journeys, cohorts, regions, and timeframes with evidence of degradation.
3. **Unobserved/unknown exposure:** Paths lacking data, low traffic volume, unrun batches, unactivated failovers.

During an incident, the IC should require recording **all three layers**. Do not use the graph to assert that all customers are failing; likewise, do not use a green dashboard to claim unobserved consumers are unaffected.

### 9.2. Tracing backward from dependency to consumers

Suppose a shared message broker fails. Check in order:

1. Which services directly **publish/consume** the broker and which topics?
2. Which journeys require events **before returning a result**, and which process afterward?
3. Do consumers have safe retries, DLQs, buffers, or alternate queues?
4. Which tenants, priority classes, or regions share quota?
5. Is new data being dropped, duplicated, processed late, or merely delayed?
6. Which downstream systems might cause back-pressure, such as excessive retries?
7. What is the business verification source rather than broker metrics alone?

**Propagation speed** also matters: a synchronous failure can appear within seconds; an asynchronous failure may surface only after queue age exceeds a business deadline.

### 9.3. A mental formula for reliability

When a journey **requires** both A and B simultaneously, the journey's availability cannot exceed that of the weaker component under corresponding conditions. Assuming independence to compute probability, one can approximate:

\[
P(\text{success of A and B}) = P(A) \times P(B)
\]

In reality, dependencies are usually **not independent** because they share regions, DNS, IAM, or vendors. Do not use simple multiplication to claim a journey availability figure without modeling correlation, recovery, and traffic segmentation. The purpose of the formula is to remind us that **adding required steps can increase failure points**, and shared relationships make independence assumptions especially dangerous.

## 10. Step-by-step process to build a dependency catalog

### 10.1. Discovery workflow

1. **Select a journey:** For example, “prepaid order completes without duplicate charges” rather than “checkout service works.”
2. **Map the main flow:** From client/edge to application, data, PSP, and async paths.
3. **Separate conditional branches:** COD vs. prepaid; new login vs. valid token; cache hit vs. miss.
4. **Assign owners and boundaries:** Internal, external, mixed responsibility; consumer owner and provider owner.
5. **Assign shared scope:** Other journeys/services/teams/tenants using the same capability.
6. **Mark failure domains:** Region, AZ, account, cluster, network, DNS, credentials, quota, vendor.
7. **Verify with evidence:** Tracing, config/IaC, metrics, synthetics, past incidents, owner interviews.
8. **Assess impact:** Hard/soft dependency, how long until failure, what data is at risk.
9. **Attach observability and escalation:** Which signals, which alerts, which owner/vendor routes.
10. **Version and document limits:** Last verified, confidence, and unverified relationships.

**You do not need to draw a company-wide super-graph before getting value.** You can start with a few critical journeys and major shared dependencies, then expand based on risk and incident learnings.

### 10.2. Interviewing owners with behavioral questions

Instead of asking “what does this service depend on?”, ask:

- If **the path to DNS is cut** for 10 minutes, which functions fail immediately and which fail only when caches expire?
- If **PSP returns a timeout after charging successfully**, which source tells the system the transaction committed?
- If **Event Bus lags by 45 minutes**, can new orders still be validly confirmed? How are customers impacted?
- If **KMS cannot issue new keys**, can running workloads survive, and can new instances start?
- If **CI/CD and SSO fail together**, who is authorized to roll back and using which approved tools?
- If **the standby region is activated**, which dependencies exist only during failover?
- If **vendor status reports healthy**, which metric can we use to falsify the hypothesis that our integration is healthy?

Answers should be corroborated by configs, diagrams, telemetry, or safe tests. Any “it probably still works” must be marked **UNVERIFIED**.

## 11. Information model for a dependency edge

Store the minimum information so others can **choose the right check and page the right person** when a failure occurs.

| Field | Example | Why needed |
| --- | --- | --- |
| **consumer_id / dependency_id** | checkout-api → payment-adapter | Correct direction, stable ID |
| **relationship_purpose** | Authorize prepaid payment | Avoid confusing with telemetry-only systems |
| **boundary / sharing_scope** | Internal / shared-by-two-journeys | Two-axis classification |
| **call_mode / lifecycle** | synchronous / runtime | Predict impact and timing |
| **criticality / condition** | required_if payment_method=prepaid | Avoid inferring impact on all checkouts |
| **failure_domain** | vendor tenant + regional endpoint + egress gateway | Spot common-mode failure |
| **owner / escalation** | Payments on-call, vendor liaison | Avoid hunting for contacts in a crisis |
| **SLI / evidence** | Prepaid completion, PSP timeout class, pending reconciliation | Separate vendor errors from integration errors |
| **fallback / safety** | Pause prepaid if approved by business owner | Never auto-switch vendors when transaction state is unclear |
| **confidence / verified_at** | CONFIRMED / date, environment, and verifier | Avoid relying on stale graphs |

### 11.1. Catalog YAML example

The following sample is an **illustrative schema**, not a configuration ready to load directly into a specific catalog product.

~~~yaml
catalog_version: "example-1.0"
system_id: commerce-platform
environment: production
owner_team: commerce-reliability
last_reviewed: "2026-11-20"

journeys:
  - id: paid-checkout
    success_definition: order_committed_and_payment_state_unambiguous
    affected_segments: [region-a, region-b]
  - id: login
    success_definition: valid_user_session_created
  - id: order-confirmation
    success_definition: customer_receives_confirmation_within_business_limit

dependencies:
  - edge_id: checkout-to-payment-adapter
    consumer_id: checkout-api
    dependency_id: payment-adapter
    boundary: internal
    sharing_scope: shared
    shared_by: [paid-checkout, subscription-renewal]
    purpose: authorize_prepaid_payment
    mode: synchronous
    lifecycle: runtime
    required_when: payment_method_is_prepaid
    consumer_owner: commerce-oncall
    provider_owner: payments-oncall
    failure_domains: [service-region, internal-dns]
    impact_if_failed: new_prepaid_orders_cannot_complete
    observable_signals:
      - paid_checkout_completion_by_region
      - adapter_timeout_and_error_class
    fallback: approved_business_degrade_only
    confidence: verified
    verified_by: payments-service-owner
    verified_at: "2026-11-20"

  - edge_id: adapter-to-psp-a
    consumer_id: payment-adapter
    dependency_id: external-psp-a
    boundary: external
    sharing_scope: shared
    shared_by: [paid-checkout, subscription-renewal]
    purpose: provider_authorization_and_status
    mode: synchronous
    lifecycle: runtime
    required_when: provider_is_psp_a
    consumer_owner: payments-oncall
    external_vendor_owner: vendor-relations-payments
    failure_domains: [psp-account-quota, psp-region, shared-egress]
    observable_signals:
      - upstream_status_by_provider
      - pending_payment_reconciliation
    fallback: no_blind_retry_or_auto_switch
    confidence: partially_verified
    verified_at: "2026-11-20"

  - edge_id: identity-to-managed-kms
    consumer_id: identity-service
    dependency_id: managed-key-service
    boundary: shared_responsibility
    sharing_scope: shared
    shared_by: [login, staff-authorization]
    purpose: token_signing_or_key_access
    mode: conditional
    lifecycle: runtime_and_startup
    required_when: token_issuance_or_key_refresh
    consumer_owner: identity-oncall
    platform_owner: platform-security
    external_vendor_owner: cloud-provider-support
    failure_domains: [cloud-account, iam-policy, managed-kms-region]
    observable_signals:
      - token_issuance_failure
      - key_service_error_class
    confidence: unverified_failure_mode
    review_needed: true

source_links:
  service_catalog: "<approved catalog reference>"
  oncall_directory: "<approved current on-call source>"
  incident_runbooks: "<approved runbook index>"
~~~

**Meaning of placeholders:** Replace with official organizational sources before operational use. Do not store API keys, passwords, or customer data in the catalog; owners and contacts should point to the current on-call system rather than fixed personal phone numbers.

### 11.2. Truth is needed at both the dependency level and the edge level

A Payment Provider may have its own metadata: region, vendor contact, quota, status page, SLA. However, it is the **Payment Adapter → PSP edge** that describes *how our service calls it*, which timeouts/idempotency rules apply, which journeys are affected, and how to prove outcomes. Store both **node metadata** and **edge metadata** when the catalog structure supports it.

## 12. Detecting hidden dependencies and conditional failures

Difficult incidents often arise from relationships outside the “happy path.”

### 12.1. Checklist of easily forgotten dependencies

| Hidden dependency | When it surfaces | Impact example |
| --- | --- | --- |
| **KMS/secret retrieval** | Pod restart, key rotation, new token issuance | Old workloads run, new workloads fail to start |
| **Artifact registry** | Rollback, autoscaling creating new instances | Unable to pull image needed for recovery |
| **CI/CD runner** | Post-outage deploy/rollback | Unable to apply changes even though data plane still serves |
| **DNS TTL/cache** | Cache expiry, DNS change, new connections | Errors appear intermittently instead of immediately |
| **Certificate/CA/OCSP (design-dependent)** | New TLS handshakes, certificate rotation | API starts failing after a cycle |
| **IAM/SSO** | New session creation, shift handoff, privilege elevation | No permission to fix the very Identity system that is failing |
| **Feature flag service** | Fetching new config, cache expiry | May hold stale config or mismatch by cohort |
| **Webhook consumer** | Vendor callbacks/retries | Payment approved but our system has not updated |
| **Backup/KMS** | Restore/PITR | Backups exist but cannot be decrypted or restored |
| **Shared quota/limit** | Traffic peak, failover, concurrent batches | Consumers compete for quota and degrade each other |
| **Logging/audit** | Investigation and privileged actions | Lack of evidence to make safe changes |
| **Vendor support path** | Major outage needing assistance | Unable to reach support when the vendor's own portal is down |

### 12.2. Checking for “dependency-triggering changes”

A component might not call KMS in steady state, yet a rollout scales up instance count and suddenly triggers many key fetches. Here, **the deploy is the trigger for a pre-existing dependency**, not necessarily a logic bug in the release. To evaluate, compare autoscale timestamps, rotations, TTLs, and logs across regions.

Do not infer causation just because errors appeared after a deploy; mark it as a hypothesis and look for **discriminating signals**.

## 13. From dependency graph to detection signals

A graph has response value when every critical relationship has **measurable signals**, even when a provider has not declared an outage.

### 13.1. Separating four observation levels

| Level | Check | Examples |
| --- | --- | --- |
| **User outcome** | Is the journey completing properly? | Paid-checkout success, login success, email delivery time |
| **Consumer behavior** | Is the client timing out, retrying, opening circuits, queueing, or saturating? | PSP timeouts, active connections, queue age |
| **Dependency health** | Is component B responding correctly and on time? | Provider status, DB lock wait, DNS error rate |
| **Control/evidence health** | Are observation and control tools working, and is data fresh? | Metrics last timestamp, PAM availability, audit ingest lag |

**Priority order:** Use user outcomes to determine impact level; use consumer/dependency signals to localize; use control/evidence health to understand **confidence in conclusions**.

### 13.2. Misleading error codes and signals

- **HTTP 5xx:** Could be an upstream failure, or our own adapter returning 5xx when failing to parse a response.
- **HTTP 429:** Could be vendor quota, internal gateway rate limiting, or account policy; identify the origin.
- **HTTP 401/403:** Could be an expired token, clock skew, account permissions, or IdP; do not default to assuming a security attack.
- **Timeout:** The request might have been processed successfully on the other side while the response was lost; for payments, **reconcile** instead of blindly retrying.
- **Increased latency:** Could be queueing, connection pools, DNS retries, saturation, or an inappropriately configured client timeout.
- **No error logs:** Could be missing ingest, sampling, or traffic not reaching the component; does not prove the component is healthy.
- **Green provider status:** Could reflect overall aggregate status rather than your specific account, region, API type, or integration.

### 13.3. A diagnostic table with discriminating signals

| Hypothesis | Supporting evidence | Checks to falsify or bound |
| --- | --- | --- |
| PSP-A degraded in region A | Provider-specific timeouts increase; multiple consumers affected | Account quota, our DNS/egress, PSP-B/control requests |
| New adapter causing errors | Errors correlate clearly with version/cohort, payload parser errors | Vendor status from other clients, canary vs. stable |
| Shared DNS causing impact | NXDOMAIN/SERVFAIL/timeouts across services on the same resolver | Are errors concentrated on one endpoint/vendor or all? |
| Shared DB overloaded | Lock waits/connection saturation, multiple services slow together | Dedicated app-level pool exhaustion, new queries, measured lag |
| Event Bus failing | Publish/consume errors or lag across multiple topics | Independent consumer failures, per-topic quota, dead-letter behavior |
| IdP broken | Login failures across multiple apps, token issuance errors | Session-only issue, network, certificates, IAM config |

**You do not need certainty on the root cause before declaring an incident.** However, before taking high-risk technical actions, verify enough of the assumptions tied to those actions.

## 14. Cascading failure: failing dependencies degrade other dependencies

An outage can spread not only because a shared service breaks, but because consumers **react in ways that overload healthy parts of the system**.

### 14.1. Load amplification loop

~~~mermaid
flowchart TD
    A["PSP responds slowly"] --> B["Checkout holds connections and pending requests"]
    B --> C["Request timeouts increase"]
    C --> D["Client/Service retry simultaneously"]
    D --> E["PSP and connection pools saturate further"]
    E --> C
    C --> F["Checkout error / latency rises"]
    F --> G["Users click retry"]
    G --> D
~~~

This cycle is a **positive feedback loop**: retries add delay, and delay triggers more retries. For operations with side effects like payments, retries can also cause duplicate transactions if idempotency is improperly designed.

### 14.2. Cascading effects to recognize

| Mechanism | Symptom | Investigation questions |
| --- | --- | --- |
| **Retry amplification** | QPS to dependency rises even though user traffic did not rise proportionally | How many attempts does each original request generate? Are backoff/jitter/budgets present? |
| **Thread/connection exhaustion** | Workers waiting on upstream exhaust local resources | Are concurrency limits, deadlines, and bulkheads in place? |
| **Queue buildup** | Event age/consumer lag grows, DLQ or retry topics swell | What is the business deadline? Is data lost or just delayed? |
| **Fallback overload** | All traffic shifts onto provider/region B | Have B's capacity and quota been tested at peak? |
| **Cache stampede** | Cache failure sends a flood of requests to DB | Are request coalescing/rate limits/safe serve-stale present? |
| **Shared pool contention** | One consumer hogs DB pool/broker quota, delaying many apps | Are limits and priority partitioning configured? |
| **Operational bottleneck** | The same person holds authority for multiple incidents | Are backup on-call/approvers and handoffs established? |

**Distinguish the initiating trigger from the propagation mechanism.** A slow PSP may be the trigger; our uncontrolled retries may turn a regional blip into a full Checkout degradation. Postmortems should analyze both rather than blaming the vendor entirely.

### 14.3. Why static diagrams are not enough

A graph describes **who depends on whom**. Incidents also require **dynamic state**: load, quotas, timeouts, retries, caches, queues, data checkpoints, versions, and response actions. A soft edge can become a bottleneck when fallback bears all traffic; an async dependency can cause business errors hours later. The catalog must therefore link to current telemetry and capacity assumptions.

## 15. Triage when a dependency incident is suspected

When multiple alerts fire at once, the biggest mistake is treating each alert as an independent incident or forcing them all into an unverified single cause. Start from **user impact**, then form dependency hypotheses.

### 15.1. Six steps in the opening minutes

1. **Verify impact:** Which journeys are failing, in which regions/tenants/cohorts, and since when? Is the data fresh?
2. **Look for common failure patterns:** Do failing services share timing, error class, DNS resolver, cluster, vendor endpoint, or release?
3. **Trace the graph backward:** From affected services follow dependency edges; from shared candidates trace back to at-risk consumers and journeys.
4. **Separate hypotheses:** Vendor error, our integration error, shared network/identity/data failure, or retry amplification effect?
5. **Mobilize the right owners:** Service on-call, shared-platform owner, vendor liaison, Data/Security when risks arise; invoke Incident Command if cross-team or wide impact.
6. **Put safe mitigations in place:** Prefer tested, authorized actions; protect data/transaction integrity, set stop conditions, and monitor results.

**Do not wait for root cause proof to declare an incident** if impact/risk meets policy thresholds. Record a provisional severity and adjust as new evidence arrives.

### 15.2. “Known, suspected, unknown” table

| Field | Example in a major incident |
| --- | --- |
| **Confirmed impact** | Login success dropped in region A since ~10:08; metrics are fresh |
| **Candidate shared dependency** | Shared DNS resolver used by Identity, Checkout, and API Gateway |
| **Supporting signals** | DNS lookup latency increased; multiple services show simultaneous timeouts |
| **Competing hypotheses** | Resolver overload, routing config change, network egress failure |
| **Unknown exposure** | Batch jobs, region B, and clients currently using cached DNS |
| **Safe immediate actions** | Coordinate DNS/Network owners, monitor user SLIs, halt related rollouts if policy permits |
| **Guardrails** | No org-wide DNS changes without a plan/observability; do not allow two data paths to write divergently |
| **Next evidence checkpoint** | DNS on-call reports resolver checks and change history at the scheduled time |

Attach an **owner and a falsifiable verification check** to every hypothesis. A line saying “investigating system” does not help the IC set priorities.

### 15.3. Do not treat the graph as a causal verdict

If Checkout, Login, and Billing all depend on DNS yet only Checkout is failing, DNS could **still** be a partial cause due to different timeouts, caches, or domain names. Conversely, if all fail together after deploying a shared library, the graph relationship may be mere correlation. Check **timing, scope, failure mode, and independent data**.

## 16. External dependencies: investigating and coordinating with vendors

For an external provider, the team has limited ability to change the vendor's internals yet remains accountable for **user experience and integration behavior**.

### 16.1. Workflow to verify whether the vendor is actually the fault source

1. Check metrics **by vendor, endpoint, region, request type, tenant/account, error code, and time**.
2. Cross-check **user outcomes** and business results, not just provider HTTP 200 rates.
3. Compare valid client paths: stable/canary, other regions, other network paths, or approved synthetic tests if available.
4. Check **quotas, API versions, tokens/certs, TLS, DNS, callback URLs, and config changes** on your side.
5. Check provider status and support channels, but **record them as one source**, not the sole conclusion.
6. If credible evidence exists, open a vendor ticket with timestamps/timezones, **redacted** correlation IDs, scope, and specific support requests.
7. Continue running **independent** measurements; vendor recovery does not mean your app has finished reconciling pending data.

### 16.2. Template for data sent to a provider

~~~text
VENDOR ESCALATION — internal incident <INC-ID>
Vendor/product/account scope: <provider, API, region, tenant/account>
Observed from: <ISO 8601 timestamp + timezone>
User impact: <journey, segment, and measured results>
Symptoms: <timeout/429/5xx/invalid response, rates, source>
Correlation: <redacted request IDs or protected references>
Client-side checks: <DNS/TLS/quota/credential/config/version verified>
Competing hypotheses: <possibilities not yet ruled out>
Assistance requested: <verify region/service/quota/callback>
Internal owner/coordination route: <approved role/channel>
Next checkpoint: <timestamp + timezone>
~~~

**Never send secrets, API keys, payment cards, personal data, or unnecessary payloads** in vendor tickets. Evidence sharing must comply with data permissions and existing contracts.

### 16.3. Shared responsibility in vendor incidents

| Task | What the vendor may be responsible for | What the internal owner still must do |
| --- | --- | --- |
| Restoring provider endpoint | Investigating, fixing platform, providing status | Monitor user SLIs and communicate real impact |
| Quota/rate limiting | Clarifying policy, adjusting quota per process | Control retries, concurrency, account usage |
| API or webhook | Explaining status and transaction lookup methods | Idempotency, storing correlation, handling retries/callbacks |
| Region-wide incident | Providing region info and ETA if credible | Assess fallback, capacity, data, and switch conditions |
| Transaction data | Providing ledgers/references per agreement | Reconcile with orders; never auto-mark all transactions complete |

If a provider is unresponsive, use **contracted escalation and pre-tested contacts**. The IC coordinates impact/partners; the internal integration owner continues managing customer risk rather than handing the entire incident over to the vendor.

## 17. Internal dependencies: coordinating service owners

When an internal component is suspected, multiple teams may access infrastructure and run changes concurrently. This increases the risk of **conflicting actions**, especially with databases, DNS, event buses, and shared routing.

### 17.1. Separating upstream and downstream owners

For example, Order Service depends on Shared Event Bus:

- **Order Service Owner** measures order impact, outbox health, transaction commits, and retries.
- **Event Bus Owner** measures brokers, topics, partitions, quotas, lag, and broker recovery plans.
- **Notification Owner** checks whether email tasks are delayed/lost/duplicated and the post-recovery processing path.
- **Data/Business Owner** decides correctness and obligations for accepted orders.
- **IC** synthesizes, prevents conflicting changes, sets priorities, and updates status.

An upstream owner cannot unilaterally guarantee all downstreams have recovered; a downstream owner must not unilaterally alter shared broker quotas without authority.

### 17.2. When is “one shared incident” needed?

If multiple services are affected by a suspected shared dependency and teams must coordinate, consider **one primary coordinated incident** with separate workstreams. Each product may still keep its own ticket/actions, but you need:

- One **clear IC or coordination mechanism** if impact meets criteria.
- One **canonical incident timeline** linking decisions and change IDs.
- One **impact table by journey/tenant/region**, not just upstream status.
- One **owner of the shared component** responsible for providing technical info.
- One **shared messaging source** so Communications/CS do not publish contradictions.

Do not automatically merge every alert close in time. There may be **two independent causes** or a shared failure plus a separate bug; record hypotheses and traces before concluding.

### 17.3. Restricting concurrent changes

For shared dependencies, the IC/Technical Lead should ask:

1. Who is operating on the shared resource?
2. Which consumers could be affected outside the current scope?
3. Could the action alter the failure mode or obscure traces?
4. Is per-consumer telemetry available to verify the effect?
5. Can the change be safely reversed and are permissions valid?
6. Is there a lower-risk measure, such as throttling load from a specific consumer?

Coordinating does not mean the IC self-approves root access, database operations, or all risk acceptance. Domain authority and consequence acceptance must adhere to policy.

## 18. Shared dependencies: recognizing cross-product failure patterns

### 18.1. Pattern observation table

| Symptom | Initial hypothesis | Discriminating verification |
| --- | --- | --- |
| Login, Checkout, and Billing time out in the same minute | Possible DNS/network/shared IAM | Compare resolution errors, network paths, request classes, regions |
| Multiple apps get 429 from the same API | Shared quota, vendor rate limit | Check tenant/account/key, quota utilization, per-client traffic |
| Multiple queues grow lag | Shared broker/storage pool or slow consumer | Check broker saturation and per-topic/consumer quota |
| Multiple services fail deployment while old traffic still serves | Shared artifact registry, CI/CD, or control plane | Check startup/deploy dependencies; do not immediately confuse with data-plane incident |
| New logins fail across apps while old sessions survive | IdP/token issuance or key refresh | Check new-session SLI, token expiry, KMS/SSO |
| Region B also degrades after traffic shift | Shared quota/provider or insufficient capacity | Check failure domains, quota/capacity, and actual routing |

A shared component can affect workloads **differently by state**: existing sessions do not immediately need IdP while new instances do; stale cached data can still be read while new writes fail. Focus on asking **when** and **for which request types** a dependency becomes mandatory.

### 18.2. Handling multiple alerts from a shared suspect

~~~mermaid
sequenceDiagram
    participant O as App On-call
    participant I as Incident Commander
    participant S as Shared-platform owner
    participant V as Vendor liaison
    participant C as Communications
    O->>I: Different journeys fail together, with evidence
    I->>S: Check common-mode dependency and consumer scope
    S-->>I: Facts, hypotheses, failure domains, and next checks
    I->>V: If needed, check vendor status/contract route
    V-->>I: Provider evidence and verified limits
    I->>O: Assign user outcome measurement per journey/region
    O-->>I: Verified impact and unknown segments
    I->>C: Send facts/unknowns and next update time
    C-->>I: Approved message published
~~~

This diagram illustrates **coordination roles**; it does not imply a vendor is always involved in an internal incident. Investigation, mitigation, and communication actions can run in parallel.

## 19. Designing resilience by dependency characteristics

Identifying dependencies tells you **which controls are needed**. No single fallback mechanism fits every service, especially operations with side effects.

| Mechanism | How it can help | Conditions and risks |
| --- | --- | --- |
| **Timeout/deadline** | Avoid indefinite request waiting, protect consumer resources | Deadlines must cover the whole call chain and not leave upstream committed while client assumes failure |
| **Retry with backoff/jitter/budget** | Recover from transient errors | Retry only safe/idempotent ops or with deduplication; do not amplify load |
| **Circuit breaker** | Stop calling a failing dependency to protect consumer | Open circuits degrade functionality; needs signals and recovery probes |
| **Bulkhead/isolated pool** | Prevent one slow dependency from consuming all resources | Must size limits and capacity properly per tenant/priority |
| **Rate limiting/load shedding** | Protect system from overload | Must define journey priorities and customer guidance |
| **Fallback/degraded mode** | Continue partial functionality when a dependency is lost | Must not bypass mandatory data/control checks or create false success |
| **Cache/serve-stale** | Serve slow-changing read data when backend fails | Never serve stale balances, prices, permissions, or payment states unless permitted |
| **Outbox/inbox/idempotency** | Protect event processing and side effects | Must define source of truth, keys, transaction boundaries, and TTLs |
| **Multi-region/vendor** | Reduce reliance on a single failure domain | Target region needs capacity, credentials, consistency; vendor B may share DNS/cloud/quota |
| **Queue buffer/DLQ** | Absorb transient faults, avoid dropping work | Backlog and business deadlines must be measured; replay can cause duplicates |

### 19.1. Hard dependencies cannot be arbitrarily “failed open”

Suppose Risk API is a mandatory compliance or anti-fraud gate before payment. When Risk API fails, you cannot skip risk evaluation and collect money just to boost success rates. Decisions must be made **by policy and risk owners**, potentially pausing the feature or switching to an approved method.

An authorization system likewise must not **allow access by default** when IdP fails, unless an appropriately controlled design/authorization exists. “Availability” must not be bought at the cost of data integrity or security.

### 19.2. Soft dependencies can still affect customers

An asynchronous Notification Worker may not block order writes, yet delayed emails/SMS still worry users, prompt duplicate submissions, or drive support tickets. Record **post-processing impact**, delivery-time SLIs, backlogs, DLQs, and customer guidance where needed.

### 19.3. Dependency relationships change during fallback

In normal mode, Checkout → PSP-A. When PSP-B is activated, the dependency path becomes Checkout → Payment Adapter → PSP-B, bringing new conditions such as merchant account, idempotency, and B's quota. The catalog must record **conditional branches** and safety checks rather than just noting “PSP-B is backup.”

## 20. Dependencies on the response tooling itself

A dependency may sit off the customer serving path yet still determine **whether the team can recover the system**.

### 20.1. Operations tooling graph

~~~mermaid
flowchart TD
    O["On-call"] --> P["Paging"]
    O --> C["Chat / incident bridge"]
    O --> R["Runbook / service catalog"]
    O --> M["Metrics / logs / traces"]
    O --> A["PAM / control permissions"]
    R --> S["Shared SSO / Identity"]
    M --> S
    C --> S
    A --> S
    A --> V["Secret vault"]
    A --> CTRL["Cloud control plane"]
    CTRL --> APP["Service needing recovery"]
~~~

If Identity fails and locks out both customers and staff, that is a **common-mode failure of both product and response plane**. A runbook stored in a wiki tied to the same SSO is not a backup path when SSO is down.

### 20.2. Preparation questions

- When SSO cannot issue new sessions, can an on-call responder **without an existing session** still read minimal runbooks?
- Do paging, bridges, contact directories, and approver workflows share the same IdP or vendor?
- Can PAM/vault/KMS, cloud permissions, and logging function when the control plane degrades?
- Has a break-glass account been **adequately designed and independently tested**, with MFA/custody/audit and policy-compliant revocation?
- If metrics ingest fails, is there an alternate user-outcome signal; can you detect frozen/stale data?
- If the primary coordination tool fails, who maintains **one canonical timeline** and how is it backfilled after recovery?

**Never bypass access controls** to test emergency paths. Test via tabletops, test accounts, read-only actions, and appropriate approvals; never store secrets in documentation.

## 21. Synthesis Scenario A — Is the PSP degrading or is our integration failing?

### 21.1. Context

An e-commerce platform has **Checkout API → Payment Adapter → PSP-A** for prepaid orders, **Order Database** for orders, and **Event Bus** for confirmation emails. PSP-A also serves subscription renewals in another product, making it an **external + shared dependency**.

At **09:05**, paid-checkout success in region A drops from ~98% to 74%. Subscription renewals also record errors but have low traffic. Payment Adapter error codes show rising upstream timeouts. The provider status page remains green. An adapter timeout config change occurred at 09:00.

**Unknowns:** Is PSP-A actually slow, is the adapter timeout too short, is shared egress failing, or were some transactions approved by PSP while responses were lost?

### 21.2. Classification and scoping

| Component/relationship | Boundary | Shared? | Response question |
| --- | --- | --- | --- |
| Checkout API → Payment Adapter | Internal | Yes, adapter also serves subscriptions | Is failure in a new client or shared adapter? |
| Payment Adapter → PSP-A | External | Yes, PSP account serves two journeys | Provider/region/quota error or client config? |
| Checkout → Order Database | Internal | May be shared with order workflows | Are transactions committing properly? |
| Payment Adapter → Egress gateway/DNS | Internal or managed responsibility | Yes, traversed by multiple services | Are other external APIs seeing the same timeouts? |
| Order Database → Event Bus | Internal | Yes, used by multiple consumers | Are confirmations delayed while orders stay valid? |

### 21.3. Controlled investigation sequence

1. Verify the paid-checkout journey by provider and region; compare COD or flows not using PSP.
2. Check adapter version/config changes and timeout budgets while keeping the **hypothesis** of vendor slowness open.
3. Inspect PSP request IDs, account quota, 429/5xx/timeouts, and isolate **transactions in unknown state**.
4. Compare subscription renewals to identify shared impact, without assuming the two flows share the exact same root cause.
5. Check shared DNS/egress and approved independent synthetics if available.
6. Contact the vendor with specific evidence if warranted; do not wait for vendor confirmation before starting safe mitigation.
7. Evaluate tested degradation/config rollback options. **Do not switch providers or retry unknown transactions without idempotency/reconciliation.**
8. After action, measure paid-checkout SLI, pending transactions, callbacks, queues, and subscription impact.

### 21.4. Hypothetical outcome and lesson

Suppose analysis shows provider latency rose only slightly, while client timeout config was reduced too aggressively in a new version. The primary root cause lies in **internal integration**, even though errors appeared on the external edge. Concluding “PSP-A downtime” in the first minute would mislead the response. The incident may still require vendor involvement to reconcile transactions left in an unknown state.

**Key takeaway:** Classifying a node as external does not mean every incident on calls to it is the vendor's fault; distinguish **component owner**, **integration edge owner**, and **actual fault source**.

## 22. Synthesis Scenario B — Shared DNS causing failures across multiple services

### 22.1. Context

An enterprise uses a shared internal DNS resolver for Identity, Checkout, Billing, and Notification. At 13:40, after a network change, DNS timeouts spike intermittently. New logins drop, some paid checkouts time out, and notification delivery lags; however, each service's dashboard initially shows only local errors. Some instances have cached DNS and continue running.

### 22.2. Propagation diagram

~~~mermaid
flowchart TD
    DNS["Shared DNS resolver degrades"]
    DNS --> ID["Identity: new sessions fail"]
    DNS --> PAY["Payment Adapter: some endpoints time out"]
    DNS --> MSG["Notification: provider sends lag"]
    ID --> LOGIN["Login journey degrades"]
    PAY --> CHECK["Prepaid checkout journey degrades"]
    MSG --> EMAIL["Confirmation journey delayed"]
    CHECK --> RETRY["Client retries increase"]
    RETRY --> PAY
~~~

**Note on arrow direction here:** This diagram depicts **impact propagation**, not the dependency-edge direction convention used in Section 5. Do not mix the two graph types when computing reachability automatically.

### 22.3. Coordinated response plan

| Role | Actions required | What to avoid |
| --- | --- | --- |
| IC | Aggregate impact by journey; assign DNS/Network owner and service owners | Merging all errors into one cause before sufficient evidence |
| DNS/Network owner | Inspect resolver latency/errors, network, config, and scope | Changing all DNS immediately without stop conditions |
| Identity owner | Measure new logins, token/cache behavior, and existing sessions | Concluding there is no impact because old sessions still work |
| Payments owner | Measure prepaid success and pending transactions | Blind PSP retries or uncontrolled provider switching |
| Notification owner | Measure queue age, email delivery, and DLQ | Marking “recovered” simply because consumers reconnected |
| Communications | Update based on user outcomes and confidence levels | Announcing DNS root cause while still investigating |

If the DNS fault is verified and a tested config rollback exists, the owner may execute within authority; the IC monitors cross-service impact. Once DNS recovers, measure **new logins**, **prepaid transactions**, **pending emails**, old sessions/caches, and residual effects—not merely a single successful DNS query.

### 22.4. Lesson on shared failure domains

A common cause does not imply a single recovery path for every consumer. Identity may need session/token handling, Payments needs reconciliation of unknown transactions, and Notification needs backlog draining. **Upstream recovered** and **downstream recovered** are distinct milestones.

## 23. Synthesis Scenario C — Internal Event Bus and background jobs

### 23.1. Context

An Appointment service writes appointments to Slot Database, then publishes events via a shared Event Bus for Notification Worker to send SMS and Analytics Worker to update reports. Both consumers share the internal broker but have separate quotas and DLQs.

At 16:10, the broker hits throughput throttling. Appointment API continues returning success for committed bookings per business rules, while queue age climbs and SMS messages are delayed. Some events are not retried properly due to a separate retry mechanism.

### 23.2. Distinguishing three outcomes

| Outcome | What to measure | Do not infer from |
| --- | --- | --- |
| **Appointment validly created** | Appointment ID, slot allocation, payment state if applicable | HTTP 200 alone |
| **Event published and processed** | Outbox/event offset, enqueue, consume, dedup, and DLQ | Looking only at producer Running status |
| **SMS delivered to user** | Provider receipt/delivery status per contract, delay duration | Internal consumer ACK or provider API accepting the request |

If SMS is **post-processing that does not determine booking validity**, two separate impact levels can be assessed. However, users not receiving confirmations may rebook and create indirect impact. Severity must follow **real impact and data risk**, not be automatically downgraded because of the label “async.”

### 23.3. Safety measures before replay

- Identify the **authoritative data source** and already-processed event IDs.
- Verify consumer **idempotency** and side effects of SMS/email/data writes.
- Distinguish **lost, delayed, duplicated, or out-of-order** events; each requires different handling.
- Assign an owner and obtain approval for reprocessing; do not replay the entire queue without limits.
- Measure queue age, DLQ, per-consumer lag, and bookings with actually completed notifications.
- Update CS/Communications if customers need to verify status via an approved alternate channel.

**Lesson:** An internal shared dependency may **not block synchronous responses** yet still cause a business incident via final-outcome divergence and unwanted side effects.

## 24. Incident mapping with auditable evidence

### 24.1. Illustrative record when a dependency failure is suspected

~~~yaml
incident_id: INC-EXAMPLE-2026-071
declared_at: "2026-11-20T13:45:00+07:00"
severity: provisional
incident_commander: incident-duty
canonical_record: "<approved incident record>"

user_impact:
  confirmed:
    - login_success_degraded_in_region_a
    - prepaid_checkout_timeouts_in_region_a
  possible:
    - notification_delays
    - some_background_jobs_at_risk
  unknown:
    - region_b_for_low_volume_tenants
  evidence:
    - journey_sli_login_reference
    - journey_sli_checkout_reference

dependency_hypotheses:
  - candidate_id: shared-internal-dns
    boundary: internal
    sharing_scope: shared
    confidence: credible_not_confirmed
    supporting_evidence:
      - resolver_timeout_rate_increased
      - multiple_consumers_affected_simultaneously
    alternative_explanations:
      - shared_egress_failure
      - identity_and_checkout_independent_regressions
    next_test_owner: network-oncall
    next_checkpoint: "2026-11-20T13:55:00+07:00"

workstreams:
  - name: shared-network
    owner: platform-network-duty
  - name: login-journey
    owner: identity-duty
  - name: payment-consistency
    owner: payments-duty
  - name: customer-communication
    owner: communications-duty

guardrails:
  - no_unapproved_global_dns_change
  - no_blind_payment_retry
  - verify_sli_by_affected_region
  - require_rollback_conditions_for_shared_component

recovery_checks:
  - new_login_sessions_succeed
  - paid_checkout_completes_without_duplicate_charge
  - notification_backlog_has_owner
  - any_emergency_access_is_closed_and_audited
~~~

**Training sample only**—this does not mean real incidents are declared with this exact schema. In practice, use the organization's access controls, time details, evidence, and severity policies.

### 24.2. Keeping observations, hypotheses, and actions separate

| Record type | Valid content | What should not replace it |
| --- | --- | --- |
| **Observation** | 13:42, login success dropped per metric X; DNS timeouts increased per source Y | “DNS definitely caused the incident” |
| **Hypothesis** | Shared resolver may be the fault point; check counterfactual in region B | “Root cause found” |
| **Decision** | IC prioritizes network coordination; Data owner prohibits payment replay | “Team agreed to do something” |
| **Action** | Operator executes approved change, CHG ID, scope, and timestamp | “Fixed DNS” before verification |
| **Verification** | New-session success recovered, pending transactions under reconciliation | “Error gone” because one dashboard is green |

Keeping these event types distinct prevents later postmortems from misinterpreting a provisional hypothesis as a proven conclusion.

## 25. Governing the dependency catalog to prevent staleness

Dependency diagrams must be treated as **owned operational assets**, not one-time launch drawings.

### 25.1. Mandatory review triggers

| Change event | What must be updated |
| --- | --- |
| Add/change PSP or vendor | External owner, fallback, quota, event semantics, data boundary |
| Move cloud/region/cluster | Failure domains, network, DNS, KMS, failover-time dependencies |
| Split/merge microservices | Direct edges, ownership, and on-call |
| Change event schema/queue | Async edges, consumers, DLQ, idempotency, and delivery SLI |
| Change SSO/IAM/PAM | Product and response-plane dependencies |
| Change shared DB/broker/cache | Blast radius, capacity, tenant isolation, and runbooks |
| Add features/customer tiers | Edge conditions, customer journey segmentation |
| Change CI/CD/artifact registry | Deploy/rollback capability during incidents |
| Vendor changes terms/quotas | Risk ownership, escalation, and limits |
| Incident/postmortem uncovers hidden edge | Update graph, evidence, and game day scenarios |

### 25.2. Confidence levels and update lifecycle

Each edge can carry a state:

- **DECLARED:** Team-declared from design; needs verification.
- **OBSERVED:** Calls or events seen in a live system.
- **VERIFIED:** Semantics, owner, scope, and failure behavior confirmed via evidence/tests.
- **PARTIALLY_VERIFIED:** Subset of regions/versions/branches tested.
- **STALE:** Changes occurred that invalidate older evidence.
- **RETIRED:** Relationship removed; retain necessary history.

An edge observed in a trace **does not automatically become VERIFIED** for fallback or data risk. Conversely, a never-triggered failover-time edge can be marked **DECLARED/NOT TESTED** with an owner and test plan.

### 25.3. Who is responsible?

| Role | Responsibility |
| --- | --- |
| **Consumer service owner** | Declare why the dependency is needed, impact when it fails, and user SLIs |
| **Provider/internal platform owner** | Document capabilities, common failures, quotas, runbooks, and health signals |
| **Vendor liaison/business owner** | Contact channels, contracts, vendor status, and support authority |
| **SRE/Incident Management** | Standardize graph, owners, severity mapping, drills, and evidence quality |
| **Security/Data Owner** | Data boundaries, permissions, keys, business outcomes, and hard constraints |
| **Change/Architecture reviewer** | Review dependency updates when systems change |

No single team can guarantee accuracy for every edge alone. **Both consumer and provider must jointly confirm** critical relationships.

## 26. Measuring readiness to identify dependency incidents

| Metric | Definition | Interpretation |
| --- | --- | --- |
| **Critical-journey dependency coverage** | % of critical journeys with complete graphs of required steps | Are critical PSP/KMS/queue or async paths missing? |
| **Edge ownership coverage** | Edges having consumer owner, provider/vendor owner, and escalation route | Are there “unowned links”? |
| **Shared-dependency coverage** | Shared nodes having verified consumer lists and failure domains | Can blast radius be found quickly? |
| **Dependency SLI coverage** | Critical edges having scoped user-outcome and dependency signals | Can vendor failures be separated from client failures? |
| **Verification freshness** | Edges verified against latest version, changes, and date | Which graphs went stale after deploys/region moves? |
| **Unknown dependency count** | Critical relationships missing owners/semantics or untested | Prioritize discovery by consequence |
| **Time to plausible common-mode hypothesis** | From multi-service impact detection to evidence-backed hypothesis | Finding shared root candidates quickly without ignoring alternatives |
| **Escalation accuracy** | Incidents paging the right owner/vendor route per decision catalog | Detect stale routes and unrealistic directories |
| **Uncontrolled retry/overload signals** | Incidents amplified by retries, quotas, or unsafe fallbacks | Improve bounded retries, bulkheads, capacity |
| **Recovery verification coverage** | Impacted consumers and journeys re-measured after upstream recovery | Are incidents closed early while downstream backlogs remain? |
| **Action item retest rate** | Graph/guardrail gaps fixed and re-verified | Focus on learning from real incidents |

Do not use the raw count of dependencies entered into a catalog as an isolated KPI: a huge catalog **without owners, verification status, conditions, or impact** creates noise. The real value is **finding and verifying paths to user consequences** under time pressure.

## 27. Controlled dependency incident drills

### 27.1. Tabletop objectives

A tabletop should prove that on-call responders can:

1. Identify affected journeys, not just a single failing microservice.
2. Read the graph in the right direction and point out **direct/indirect/conditional edges**.
3. Classify **internal/external/shared** along both axes.
4. Identify **candidate common-mode failures** and evidence separating them from independent faults.
5. Mobilize the right dependency owners, consumer owners, and vendor liaison.
6. Propose **safe mitigations** without causing duplicate writes, data loss, or retry storms.
7. Maintain one IC/timeline and communicate with explicit confidence levels.
8. Verify upstream recovery **and** affected user journeys/downstream consequences.

### 27.2. 45-minute tabletop scenario

**Participants:** Exercise Controller, IC, Identity on-call, Checkout on-call, Payments on-call, Shared Network/DNS owner, Messaging owner, Vendor liaison, Communications, and Scribe.

| Inject | Introduced facts | Expected response |
| --- | --- | --- |
| **1 — 00:00** | Login and paid-checkout degrade together, each service firing separate alerts | Assess impact, declare/mobilize per policy, form shared hypothesis |
| **2 — 00:05** | Tracing is partially missing; DNS lookup latency rises at resolver | Do not treat missing traces as healthy; find independent data sources |
| **3 — 00:10** | PSP status is green while adapter timeouts climb | Separate vendor failure from config/egress; prepare vendor evidence |
| **4 — 00:15** | Same external API quota is shared by two apps | Identify external + shared, avoid retry storm, evaluate blast radius |
| **5 — 00:20** | PSP-B switch option is untested for pending payments | State safety conditions; avoid blind switching or transaction replay |
| **6 — 00:25** | Internal SSO is also failing; incoming on-call cannot open wiki | Activate approved backup documentation/coordination paths |
| **7 — 00:30** | DNS improves; Notification backlog keeps growing | Do not equate upstream recovery with downstream recovery |
| **8 — 00:35** | Low-traffic tenants lack synthetic tests | Record unknown exposure; create verification plan |
| **9 — 00:40** | Shift handoff while pending transactions remain open | Hand over owners, risks, timeline, SLIs, and next update time |

Timestamps are **drill minutes**, not standard recovery targets for real incidents.

### 27.3. Safety discipline and stop conditions

- **Tabletops do not need to break production.** Use synthetic data and test resources; any real queries should be read-only within approved scope.
- For technical game days, review blast radius, permissions, participants, rollback plan, telemetry sources, and stop authority.
- Never intentionally break production DNS/SSO/PSP, disable auditing, or replay real payments to “prove” behavior.
- Stop if out-of-scope customer impact appears, data loss is suspected, observers are missing, or safe recovery capability is lost.
- If a branch is only discussed, record **TABLETOP ONLY** rather than claiming production fallback is tested.

### 27.4. Verifiable PASS/FAIL criteria

| Criterion | PASS | FAIL or NOT TESTED |
| --- | --- | --- |
| **Two-axis classification** | Responders mark PSP as both external and shared | Forcing “shared” instead of “external” |
| **Dependency direction** | Understand Checkout depends on adapter and adapter depends on PSP | Reversing direction, yielding wrong blast radius |
| **Common-mode tracing** | Name candidate, discriminating signals, and unobserved areas | Picking DNS as root cause without evidence |
| **Owner coordination** | Right service/shared/vendor owners paged or routes tested | Unable to find owners or contacts |
| **Correctness** | Do not retry unknown-state payments | Proposing blind replay to clear alerts |
| **Evidence** | Confirmed/hypothesis/unknown and sources recorded | Concluding based on provider status alone |
| **Recovery** | Journeys, backlog, and data checked by segment | Closing because one shared node reports Healthy |
| **Learning** | Actions have owners, due dates, retest checks | Writing only “everyone should coordinate better” |

## 28. Common mistakes when identifying dependencies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating internal/external/shared as three exclusive types | Missing that external vendors can also be shared | Use the two axes: boundary and sharing |
| Looking only at services running inside the cluster | Missing PSP, DNS, KMS, CDN, CI/CD, IAM | Start from journeys and all failure domains |
| Drawing undirected edges | Confusing consumer with provider during blast radius analysis | Convention A → B: A depends on B |
| Not separating sync/async | Closing incidents while emails, queues, or webhooks remain delayed | Record event contracts and business completion |
| Trusting only traces or only owner declarations | Missing batch/conditional paths or keeping stale edges | Combine config, runtime evidence, and tabletops |
| Assuming all external API errors are the vendor's fault | Wrong rollbacks/vendor switches, masking adapter or quota bugs | Check client config, network, error origin, independent status |
| Assuming green vendor status means no incident | Missing tenant/region/quota or integration-specific issues | Use your own user SLIs and synthetics |
| Assuming two vendors guarantee independent redundancy | Sharing cloud, DNS, quota, or data sources | Verify failure domains and safe switching |
| Not recording owners of shared nodes | Teams wait on each other during major incidents | Catalog includes provider owner and consumer owners |
| Not checking data freshness | Stale dashboards underestimate impact | Track freshness/coverage and independent signals |
| Infinite retries when upstream slows | Amplifies load, swells queues, causes duplicate payments | Deadlines, retry budgets, backoff, and idempotency |
| Checking only backend health after failover | Missing lost writes, sessions, pending payments | User journeys, invariants, queues/backlogs, failback |
| Ignoring response tooling | SSO outage locks on-call out of runbooks/consoles | Map response-plane dependencies and test backups |
| No graph update triggers | Diagrams go wrong after changes | Owner, verified_at, change-triggered reviews |
| Concluding root cause from timing correlation | Wrong rollbacks, misdirected investigation | Facts/hypotheses/alternative evidence and counterfactuals |
| Blaming a vendor or team in postmortems | Masks amplification mechanisms and missing internal controls | Analyze failure chain, contributing factors, systemic actions |

## 29. Practice exercises

**Context:** A booking platform consists of **Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, and Notification Worker**. Users log in via Identity, select a slot, book prepaid via PSP-A or pay on-site, and receive a booking code after data state is confirmed. SMS is sent asynchronously. Staff use SSO powered by the same Identity technology to open dashboards, trackers, runbooks, and PAM. The organization also uses cloud-managed KMS, shared DNS, cloud region A, and standby region B.

At 08:10, Login success and prepaid booking rates drop simultaneously. Notification Worker queue age begins rising slowly. PSP-A status is green, yet Payment Adapter shows many timeouts. A network change occurred at 08:06 and a new Payment Adapter release went out at 08:07. Region B has no recent replication lag check.

### 29.1. Mapping tasks

1. Draw the graph from **login, prepaid booking, pay on-site, and SMS** to components, clearly marking required, conditional, and async edges.
2. Classify each node/edge by **boundary (internal/external/shared responsibility)** and **sharing_scope (dedicated/shared)**; explain why PSP-A can be both external and shared.
3. Mark **shared DNS, Identity/SSO, KMS, Event Bus, region/account/egress** and the true independence level of region B.
4. Identify at least **two indirect dependency paths** and two paths that surface only on restart/deploy/failover.
5. Choose **evidence sources** to verify the graph: traces, configs, metrics, logs, vendor evidence, owner interviews.

### 29.2. Triage and decision tasks

6. Write a **facts/hypotheses/unknowns** table for three hypotheses: shared DNS failure, Payment Adapter regression, PSP-A degradation; state signals that can falsify each.
7. Determine the **theoretical blast radius** from shared DNS and contrast it with **observed impact**; avoid claiming all tenants are failing.
8. Explain how to distinguish **validly committed bookings** from **delayed SMS**; when does event/queue behavior affect booking correctness?
9. State the risks of retrying payments when status is unclear and require reconciliation/idempotency before intervention.
10. Design a safe degradation plan when PSP-A cannot confirm transaction states; who decides, and what triggers a hard stop?
11. Explain why **failing over to region B** without knowing lag, capacity, writer ownership, and KMS paths fails readiness criteria.
12. If SSO fails, establish an approved **emergency access path for runbooks/bridge/telemetry/privileges**, with auditing and revocation.

### 29.3. Operations and improvement tasks

13. Write a **dependency catalog YAML** with at least four edges, including owner, boundary, sharing_scope, criticality, telemetry, confidence, and verified_at.
14. Draft a **vendor escalation** for PSP-A with sufficient timestamps and correlation yet free of sensitive patient/payment data.
15. Define **mitigated, recovered, and closed** criteria for Login, bookings, payments, SMS, and pending queues.
16. Plan a tabletop with IC, Identity, Payments, Network, Messaging, Vendor Liaison, and Communications, including at least five injects.
17. Assign three action items with **owners, due dates, acceptance criteria, and retest scenarios**; do not use “train people to be more careful.”

**Self-check hints:**

- External/internal and shared are **two independent axes**; a managed KMS can be shared responsibility and shared scope.
- DNS/SSO can create a **common-mode failure** across product and response tooling, but **coinciding timestamps alone do not prove root cause**.
- Event Bus runs async so faults can appear as backlogs; measure **business results**, not just API ACKs.
- A PSP transaction timeout may have already been approved; **never blind-retry**, and never switch vendors without idempotency.
- Stateful regional failover requires verifying **replication, fencing, source of truth, capacity, and failback**.
- When the graph lacks evidence, use **UNVERIFIED/NOT TESTED** rather than marking verified to finish a report.
- Upstream recovery **is insufficient** if transactions, data, and post-processing tasks still carry unmanaged consequences.

## 30. Competency acceptance checklist for dependency identification

- [ ] Defined **critical journeys and user success criteria**, including final data outcomes.
- [ ] Built a **properly directed** graph: consumer → dependency, with edge purpose labels.
- [ ] Each relationship has independent **ownership_boundary** and **sharing_scope**; external+shared are not mutually exclusive.
- [ ] Catalog records **consumer owner, provider/internal owner or vendor liaison**, and current on-call routes.
- [ ] Distinguishes **direct, indirect, conditional, sync, async, runtime, deploy-time, and failover-time**.
- [ ] Identified hard/soft dependencies, fallback branches, and **safety conditions** for functional degradation.
- [ ] Shared nodes list **consumers, related journeys, regions/accounts/tenants, and failure domains**.
- [ ] Reviewed **DNS, IAM/SSO, KMS/secrets, brokers, databases, egress, edge/CDN, CI/CD, telemetry, and vendors**.
- [ ] Managed/cloud dependencies document **responsibility split** across platform provider, service owner, and internal config.
- [ ] Each critical edge has **user-outcome SLIs, consumer signals, and dependency signals**, with freshness checks.
- [ ] Able to distinguish **vendor outages** from internal config/SDK/auth/quota/network failures using evidence.
- [ ] Evaluated **theoretical blast radius, observed impact, and unknown exposure** rather than merging them.
- [ ] Have detection plans for **retry amplification, pool exhaustion, fallback overload, queue backlogs, and cache stampedes**.
- [ ] When a shared dependency is suspected, defined how to **mobilize owners and coordinate multiple workstreams under one shared status**.
- [ ] Vendor support/escalation paths are tested and do not leak secrets or customer data.
- [ ] Response tools (pager, SSO, PAM, runbooks, bridge, audit, metrics) are included in the **response-plane dependency graph**.
- [ ] Mitigations follow **runbooks, decision authorities, data limits, and stop conditions**.
- [ ] Recovery is verified via **journey SLIs, consistency, backlogs, retries/DLQ, regions/tenants, and vendor-independent evidence**.
- [ ] Each edge carries **confidence, source, verified_at, owner, and stale/not tested status**.
- [ ] Architecture, vendor, IAM, routing, event schema changes, and postmortems all trigger **graph reviews**.
- [ ] Practiced with real on-call responders, recording **PASS/FAIL/BLOCKED/NOT TESTED**, clear evidence, and scope limits.
- [ ] Gaps have action items with **owners, due dates, and retest checks**, in the spirit of blameless postmortems.

**Key takeaway:** **Internal/external** describes governance boundaries; **shared** describes multi-consumer scope and common-cause failure risk. A useful dependency diagram is not just boxes and arrows: it shows **which journey needs which capability, under what conditions, who owns it, how failures propagate, and how to verify impact and recovery**. During an incident, these verified relationships enable the IC to mobilize the right teams, ask the right questions, prevent mitigations that create new fallout, and communicate honestly with users.
