# Designing and Activating Bounded Fallbacks

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** At 10:14, the primary payment provider starts responding slowly and hitting timeouts. Timely prepaid order completion plunges, while some requests were already approved at the provider yet Checkout never received the reply. The engineering team has configuration ready to switch to provider B. One proposal is to shift 100% of traffic immediately; another is to let users place orders without payment confirmation. Both can worsen impact: provider B has not been verified for all payment methods, while skipping payment confirmation can create uncollected orders or double charges.

The sound approach is not **having a fallback at any cost**, but having a **bounded fallback with clear entry/exit criteria, decision owners, and verifiability**. In some situations, the safest choice is **temporarily pausing a feature**, switching to read-only mode, or returning a clear status message rather than silently returning wrong outcomes.

This lesson places fallbacks within **DEVOPS_INCIDENT_MANAGEMENT**: detecting incidents, classifying severity by impact, mobilizing Incident Command, investigating, bounding fallout during mitigation, verifying recovery, communicating, running blameless postmortems, and improving runbooks/drills.

**Learning outcomes:** Learners will be able to:

1. Distinguish **fallback, failover, degraded mode, retry, circuit breaker, load shedding, and rollback** by intent and risk.
2. Identify **data, security, and business invariants** that must never be violated even when a dependency fails.
3. Design backup paths against verified **failure domains, capacity, versions, data, permissions, and contracts**.
4. Enforce clear bounds on **scope, traffic share, eligible subjects, rate, risk budget, duration, and switch count**.
5. Define conditions for **activation, prohibited activation, approval, emergency stop, rollback/failback, and expiration**.
6. Activate incrementally using **feature flags/canaries, before–after checks, and guardrail-triggered aborts**.
7. Protect **UNKNOWN** transactions and prevent duplicate side effects when switching PSPs, DBs, regions, or consumers.
8. Coordinate multiple teams, maintain decision logs, communicate degraded functionality, and verify end-to-end recovery.
9. Drill and test fallbacks realistically without causing unintended production incidents.

## 1. What is a bounded fallback?

A **fallback** is an alternate processing path designed for use when the primary path cannot meet operating conditions. The alternate path may **preserve full functionality**, **degrade quality in a controlled way**, or **reject unsafe operations**. “Bounded” means fallback usage is **never default, never indefinite, never applied across all traffic blindly**, and never breaches data, security, capacity, or authority constraints.

Examples:

- Slow product recommendations API: hide recommendations and keep catalog browsing working.
- Slow profile reads: serve cached data within an expiry limit **if data type and policy allow**.
- Slow SMS provider: persist tasks in a durable queue and show a confirmation code in UI, without claiming SMS was delivered.
- Slow payments: restrict a payment method and guide users on checking pending transaction status.
- Identity Provider failing to issue tokens: temporarily block new session creation if no approved backup auth path exists; **never bypass authentication**.
- Primary database sync state unclear: **never promote a replica to writer** just to restore response speed quickly.

**Key distinction:** A good fallback does not merely return fewer technical errors; it **returns an accurate outcome under an approved degraded contract**.

## 2. Distinguishing mechanisms commonly lumped together as “fallback”

| Mechanism | Behavior | Goal | Primary risk |
| --- | --- | --- | --- |
| **Fallback** | Pick an alternate processing path/method | Preserve partial or full outcome when primary degrades | Alternate path incompatible or not independent |
| **Failover** | Shift a service/resource to another instance, region, or provider | Replace primary serving point | Split-brain, insufficient capacity, stale/lost data |
| **Degraded mode** | Deliberately reduce/turn off a capability | Protect core, safe functionality | Incomplete results or business obligation impact |
| **Circuit breaker** | Pause calls to a failing/slow dependency | Protect consumer and upstream resources | Fail-fast does not mean customer succeeded |
| **Retry** | Re-send an operation conditionally | Overcome transient errors | Amplifies load, duplicates side effects, misses deadlines |
| **Load shedding** | Reject excess work before/during processing | Prevent cascading overload | Customers rejected; dropped work if falsely ACKed |
| **Traffic shifting** | Move a fraction of traffic to another path | Reduce pressure or test backup path | Overwhelms quotas or diverges data |
| **Rollback** | Revert code/config to prior state | Remove a change regression | Incompatible with migrations or new data |
| **Read-only mode** | Stop writes while allowing safe reads | Prevent corrupt/divergent writes on unsafe data path | Reads may be stale; critical writes blocked |

These mechanisms combine cleanly: a **circuit breaker** protects Payment Adapter; **degraded mode** pauses prepaid; **fallback** displays an approved alternate payment method. However, **retrying** or **opening a circuit** alone does not prove business goals are met.

### 2.1. Technical fallback vs. business fallback

**Technical:** Switch to another region/replica/endpoint/provider or cache/broker. **Business:** Offer pay-on-delivery, show status lookup, limit new bookings, or route to human-assisted handling. Business fallbacks usually require **Business Owner, Finance, Security, or Data Owner** risk acceptance, not just flipping a config flag.

### 2.2. Having no fallback is also a design decision

If consistency or safety cannot be guaranteed, a **fail-closed response** with clear messaging, reference codes, and tracking causes less harm than a fake success. Never treat “high availability” as a license to skip fraud checks, access controls, or data verification.

## 3. Start from user goals, not from routing switches

Before choosing a fallback, specify **journeys and invariants**:

| Journey | Minimum goal | Non-negotiable invariants | Fallbacks to consider |
| --- | --- | --- | --- |
| **Browse catalog** | See content within access scope | No private data leak; respect freshness | Permitted cache, hide recommendations |
| **Login** | Issue sessions only to authorized identities | Never skip token signatures/authorization | Communicate and preserve valid sessions per policy; tested backup IdP |
| **Payment** | One purchase intent has unambiguous money/order state | No duplicate charges or fake paid orders | Restrict method, switch provider **only for eligible new transactions** |
| **Booking** | No two bookings hold the same slot | No double bookings, no lost authoritative writes | Read-only/lookup, temporarily pause new bookings |
| **Send SMS** | Content reaches customer accurately/on time | No data leaks, no excessive duplicate sends | Durable queue, alternate lookup channel |
| **Reporting** | Reports match period and permissions | Never mutate/delete source data for speed | Defer batch within allowed SLA |
| **Incident coordination** | On-call has info and recovery rights | Audit, least privilege, maintain comms | Approved backup bridge/runbooks/PAM |

A **late successful payment** can be a **data risk**, not just a UX glitch. A delayed SMS impacts customers yet does not necessarily corrupt booking records. Fallbacks must follow **verifiable final outcomes**, not HTTP status codes alone.

### 3.1. Pre-design questions

1. What must the user complete, and within what deadline?
2. If a dependency is lost/slow, which features are **mandatory** and which can degrade?
3. Could **prior attempts have persisted data or side effects**?
4. Who approves stale data tolerance, lost features, or longer waits?
5. Is the backup path **genuinely independent of the failing failure domain**?
6. Can the team **enable, monitor, halt, and revert** it under incident stress?

## 4. Identifying fault boundaries and backup independence

Shifting to region B or provider B helps nothing if both paths depend on the same broken component.

### 4.1. Potentially shared failure domains

| Failure domain | Hidden sharing example | Verification question |
| --- | --- | --- |
| **Region/AZ/network** | Same egress, NAT, load balancer, backbone | Does B have independent routes and enough capacity? |
| **DNS/service discovery** | Both providers go through the failing resolver | Does B still depend on that degraded resolver? |
| **Identity/IAM** | Fallback switch and cloud B both need broken SSO | Who has authority/access to switch if SSO is down? |
| **Secrets/KMS** | Keys for path B come from region A's KMS | Can new pods in B fetch keys? |
| **Database/writer** | Both regions write to the same DB or unpromoted replica | Is fencing, source of truth, and lag verified? |
| **Quota/account** | PSP-A and PSP-B share an account quota or gateway | Can B handle shifted traffic? |
| **Client library/config** | Both providers run through the same buggy adapter | Does switching providers actually bypass the regression? |
| **Cloud/vendor upstream** | Two different products rent the same DNS/CDN/IdP | Are there unseen transitive dependencies? |
| **Observability/control plane** | Monitoring and routing switches share SSO | Can you verify and revert safely? |
| **People/permissions** | One approver/on-call holds all keys | Are backup contacts and clear authorities ready? |

**Independence is scenario-specific**, not “two differently named vendors.” Paths can be independent for an endpoint failure yet still share networking or data sources. Label verification status: **VERIFIED, PARTIALLY_VERIFIED, NOT_TESTED, UNKNOWN**.

### 4.2. Primary and backup path graph

~~~mermaid
flowchart TD
    U["Valid prepaid order"] --> C["Checkout"]
    C --> A["Payment Adapter"]
    A --> P["PSP-A: primary"]
    A -.->|"If eligible"| B["PSP-B: fallback"]
    P --> R["Source A status for reconciliation"]
    B --> RB["Source B status for reconciliation"]
    C --> DB["Internal Order/Payment ledger"]
    A --> DNS["Shared DNS / Egress"]
    P -.-> DNS
    B -.-> DNS
~~~

**Diagram convention:** Arrows show processing flows and related dependencies, not proof that B is independent. If shared DNS/egress fails, both PSP-A and B can go down. The two status sources **cannot be merged blindly** without a reconciliation model.

## 5. Designing fallback tiers by safety level

A service may prepare multiple tiers, yet **higher tiers are not automatically better**.

| Illustrative tier | Mechanism | Usage conditions | Trade-offs |
| --- | --- | --- | --- |
| **F0 — Normal** | Primary serves fully | SLIs and data meet targets | No degradation |
| **F1 — Protective** | Budgeted timeouts/retries, concurrency caps, conditional circuits | Verified slowness/errors, permitted by policy | Some requests fail fast |
| **F2 — Soft degradation** | Drop recommendations, trim batches, serve approved cached reads | Optional branch and valid freshness | Incomplete experience |
| **F3 — Alternate path** | Tested alternate provider/region/queue | Data/capacity/identity/contract pass readiness | Complex transition, new failure domains |
| **F4 — Safe mode** | Read-only, pause new operations, return pending state | Cannot guarantee write safety | Temporary feature loss while preserving invariants |

Labels F0–F4 are a **training framework only**, not a mandatory sequence. For example, on suspected double charges, you may jump straight from normal to **pausing prepaid orders** without trying longer timeouts or retries first.

### 5.1. Choose tiers by risk, not diagram order

If only Recommendation API slows, F2 can be simple. If Payment Provider slows and transaction states are UNKNOWN, shifting traffic applies only to **new intents** or verified safe cohorts; transactions already sent to A stay anchored for reconciliation. If Identity Provider fails, never permit unauthenticated access just to protect conversion.

### 5.2. Relationship between fallbacks and resilience controls

**Bulkheads** shield other consumers from pinned resources; **circuit breakers** enable fail-fast; **load shedding** stops unbounded queue growth; **fallbacks** provide alternate handling. All must serve **one unified business goal**. An open circuit does not mean the fallback returns right answers; if it returns fake “success,” an outage turns into data corruption.

## 6. Decision matrix: is fallback permitted?

Before enabling, assess at least these axes:

| Axis | Minimum condition | Signs NOT to switch |
| --- | --- | --- |
| **Business correctness** | Alternate behavior preserves critical invariants | Skips fraud checks, authorization, or inventory/payment locks |
| **Data consistency** | Known source of truth, pending states, idempotency, rollback semantics | Uncertain if prior attempt committed; double-write risk |
| **Capacity/quota** | Path B has measured headroom or traffic caps | B already saturating, insufficient quota, cache/DB unable to bear load |
| **Failure-domain independence** | Current fault scenario does not hit both A and B | B shares the exact failing component with no alternate mode |
| **Observability and control** | Fresh user-outcome metrics, guardrails, toggle rights, kill switch | Telemetry stalled, no authorized person able to stop |
| **Security/compliance** | Permissions, data, encryption, retention, contracts approved | Must disable TLS/MFA or route data out of policy |
| **Reversibility** | Clear exit criteria, drain/backfill/failback plan | Once switched, unclear how to stop safely |

**If a mandatory condition is missing**, the outcome is not “do nothing”: pick **load protection, feature pause, or clear unknown-state messaging**. Never turn UNKNOWN into “verified eligible.”

## 7. “Bounded” must be expressed as operational variables

Saying “turn on fallback temporarily” is too vague to audit. Each plan needs explicit limits and matching measurements.

### 7.1. Types of bounds

| Bound type | Training example | Must monitor |
| --- | --- | --- |
| **Traffic share** | Start on approved cohort, max 5% before review | Request/operation counts and cohort business success |
| **Rate/concurrency** | Never exceed provider B cap or backup pool | In-flight, QPS, 429s, queues, saturation |
| **Region/tenant** | Only region A, approved pilot tenants | Ensure no drift outside scope |
| **Operation type** | Read-only or new transactions never sent to A | Operation type, pending states, duplicate attempts |
| **Duration** | Expires after approved window with review checkpoint | Duration, `review_at`, `expiry` |
| **Data/freshness** | Only cache aged below approved threshold | Cache age, consistency, source version |
| **Business risk** | Never exceed owner-approved pending count or financial exposure | UNKNOWN count/age, reconciliation throughput |
| **Switch count** | No rapid toggling; enforce cooldown and failback checks | State transitions, flap count |
| **Observability** | Halt ramp if SLIs or audit logs go missing | Collector freshness, evidence coverage |

Example numbers **are not mandatory thresholds**; organizations must define values by capacity, regulatory obligations, data, and journeys.

### 7.2. Bounds are more than percentages

5% of traffic might be 10 req/s off-peak and 2,000 req/s at peak. Combine **percentage + absolute rate + concurrency + quota + business-risk budget**. Every bound requires a **measurement source and limit-breach behavior**.

### 7.3. Handling expiration

Expiration **must never blindly revert to primary** if primary is still broken, nor move pending transactions to another provider. At expiry, the accountable owner must **review, renew with justification, narrow scope, or enter safe mode** per policy. Auto-expiry can suit low-risk flags; stateful data paths require proven-safe expiry logic.

## 8. Activation triggers and anti-flapping thresholds

### 8.1. Input signals

- **User outcomes:** Timely valid completion drops, or core operations cannot finish.
- **Dependency SLIs:** Timeouts/5xx/latency/backlog age rise on the right endpoint/tenant/region.
- **Trusted telemetry:** Fresh metrics, adequate samples, independent where needed; never trigger off stale dashboards.
- **Capacity:** Queues/pools nearing saturation, retries amplifying.
- **Data:** UNKNOWN transactions, replication lag, DLQs, duplicate risk.
- **Path B readiness:** Capacity, permissions, certs, schemas, last verified date, and control paths healthy.

### 8.2. Never trigger off one noisy signal

Suppose provider p99 spikes during a 1-minute window with only 12 requests; auto-switching 100% of traffic can cause a worse incident. Cross-check **user SLIs, sample size, duration, scope, and failure mechanism**. Conversely, do not wait 30 minutes if a critical data invariant is already under threat.

### 8.3. Hysteresis, cooldowns, and preventing flapping

If activation and deactivation share the exact same latency threshold, traffic can bounce A↔B continuously around the cutoff. Design:

- **Activation criteria** backed by sufficient evidence and evaluation duration;
- **Different deactivation criteria**, requiring primary stability over a longer window under real SLO traffic;
- **Minimum dwell/cooldown** aligned with business needs;
- **Manual hold** or automation freeze during major incidents while authorized owners investigate;
- **Switch count limits** and flapping alerts.

None of these delays may postpone a **hard stop on data loss or safety**. If an invariant is breached, block risky operations immediately as designed.

## 9. Governance: who can propose, approve, activate, and verify?

| Action | Typical role | Never infer |
| --- | --- | --- |
| Detect & declare incident | On-call/IC per policy | Root cause is already proven |
| Propose fallback | Service Owner/Technical Lead | Proposer holds risk-acceptance authority |
| Assess data integrity | Data/Payment/Booking Owner | Checking app error rate alone suffices |
| Accept feature loss/user restrictions | Business/Product/Risk Owner | IC decides all trade-offs alone |
| Approve route, DB writer, credential changes | Network/DB/Security approver | Admin access = risk acceptance |
| Toggle flag or routing | Authorized operator | Knowing where the switch lives equals permission to flip it |
| Monitor & verify | Independent verifier when needed | Green provider dashboard = user success |
| Customer/partner communications | Communications/CS authority | Technical hypotheses published as facts |

**The IC coordinates one coherent decision**, preventing teams from flipping conflicting routes, timeouts, or flags simultaneously. The IC does not automatically override financial, privacy, data, or security risk owners.

### 9.1. Urgent decisions and backup approver paths

Authority directories should list **primary and alternate approvers**, out-of-band contact routes if SSO/Chat fail, response SLAs, and emergency policy procedures. If an authorized approver is unreachable, **never treat silence as approval**. Stay in safe mode or follow approved escalation paths.

### 9.2. Minimum decision record template

~~~text
Incident / decision ID: <INC-ID / DEC-ID>
Proposed fallback: <name and policy version>
Facts and uncertainties: <evidence refs, quality, affected cohorts>
Eligibility and excluded operations: <what may / may not shift>
Required invariants: <data, security, business>
Limits: <traffic, QPS, duration, account, risk budget>
Approval: <owner, approver, time, expiry>
Executor/verifier: <roles>
Activation plan: <stage order, change refs, stop condition>
Rollback/failback: <how to handle pending/routes/data>
Next checkpoint: <timestamp + timezone>
~~~

## 10. Fallback operational states must be explicitly defined

Simple ON/OFF flags lack states for verification, ramping, holding, failback, and residual fallout.

### 10.1. State model

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> ELIGIBILITY_CHECK: Poor SLI / on-call proposes
    ELIGIBILITY_CHECK --> BLOCKED_SAFE_MODE: Missing preconditions or hard stop
    ELIGIBILITY_CHECK --> READY: Verified and approved
    READY --> CANARY: Enable narrow scope
    CANARY --> RAMP: User SLI and guardrails pass
    CANARY --> ABORTED: Guardrail failure / lost observability
    RAMP --> HOLD: Reached planned limit
    RAMP --> ABORTED: Expanding impact / data corruption
    HOLD --> RECOVERY_CHECK: Primary stable, eligible to exit
    RECOVERY_CHECK --> FAILBACK: Approved return path
    FAILBACK --> NORMAL: Data and user journeys verified
    RECOVERY_CHECK --> HOLD: Criteria not yet met
    BLOCKED_SAFE_MODE --> ELIGIBILITY_CHECK: New evidence / option
    ABORTED --> BLOCKED_SAFE_MODE: Enter safe mode
~~~

**This diagram is a logical framework**, not a mandate for software to auto-transition every state. **ABORTED** may require draining/refunding/reconciling or holding traffic rather than simply flipping primary back on. All stateful transitions require review.

### 10.2. Why READY must precede CANARY

READY means **capacity, fault independence, permissions, contracts, data, metrics, stop conditions, and exit paths** are verified within scope. Having a toggle button in a dashboard **is never enough** to enter CANARY.

### 10.3. When to stop ramping up

Stop immediately upon any trigger: business success stops improving, B's p95/p99 degrades, B's QPS/quota nears limits, UNKNOWN counts rise, duplicate side effects appear, data consistency breaks, audit/metrics lose freshness, out-of-scope cohorts are impacted, or an approver requests a halt.

## 11. Designing load limits and capacity for path B

### 11.1. Simple capacity model

Let **Q** be total service operations/second, **r** the fraction shifted to B, and **a** the average attempts/operation on B. Approximate extra load on B is:

**Added load on B (attempts/s) ≈ Q × r × a**.

Illustrative example: Q = 600 logical operations/s, r = 0.10, a = 1.2 → roughly **72 additional attempts/s** hitting B. If B only has 50 req/s of quota headroom left, 10% is too big even though it sounds small. This math also ignores bursts, API method differences, multi-layer retries, and pool bottlenecks; validate with real measurements and guardrails.

### 11.2. Check more than throughput

| Dimension | Readiness questions |
| --- | --- |
| **QPS and bursts** | Does provider/region B have enough quota per endpoint/account? |
| **Concurrency** | Can pools, threads, sockets, and DB sessions survive peak? |
| **Tail latency** | Do p95/p99 stay inside deadlines under shifted traffic? |
| **Data** | Are replica lag, RPO/RTO, writer roles, and idempotency verified? |
| **Startup time** | Are cache warming, DNS/TLS, KMS/secrets/certs, and autoscaling fast enough? |
| **Methods** | Does B support the same APIs, currencies, business rules, and callbacks? |
| **Return path** | Is there a safe drain, compare, reconcile, and failback path? |

### 11.3. Warm standby, cold standby, active-active

- **Warm standby** keeps partial resources ready; know scale-out and cache-warm times.
- **Cold standby** may need deployments, secret provisioning, socket setup, and data sync; unsuitable for rapid recovery unless drilled.
- **Active-active** can cut switchover time yet raises **ownership, conflict resolution, and data consistency** complexity.

Never mark B “ready” simply because a `/health` check returned 200 at idle load.

## 12. Enforcing eligibility per logical business intent

For side-effecting systems, the unit of routing must not be a bare **HTTP request**; bind it to a **logical business operation** so you know which intents already touched path A.

### 12.1. Sample operation states

| State | Meaning | May send to B? |
| --- | --- | --- |
| **NEW_UNSENT** | Intent has sent zero side-effecting requests to A | Yes, if B supports it and within approved scope |
| **SENT_TO_A_PENDING** | Request sent, final outcome unknown | **Never auto-send to B** |
| **A_CONFIRMED_SUCCESS** | A confirmed success | Do not create a new equivalent transaction on B |
| **A_CONFIRMED_FAILURE** | A confirmed terminal failure per contract | Verify business rules, method, and permissions before choosing B |
| **RECONCILING** | Reconciling provider and internal ledger | Do not create extra side effects outside workflow |
| **COMPLETED_ON_B** | Completed via B | Track provider reference, callbacks, and settlement on B |

**Timeout is not `A_CONFIRMED_FAILURE`.** A provider can commit payment right as the client deadline expires. Minting a fresh idempotency key and sending to B after a timeout risks **charging twice across two providers**, because A and B rarely **share idempotency namespaces**.

### 12.2. Need one source of truth for final state and reconciliation

A solid design includes:

1. Unique **Business operation ID** per user intent.
2. **Routing decision** durably persisted before side-effecting calls where appropriate.
3. **Provider-specific references** and idempotency keys per each vendor contract.
4. **State machine** representing pending/unknown/confirmed/reconciling.
5. **Webhook/inbox** deduplicating events and reconciling late replies.
6. **Manual remediation workflow** with permissions, audit trails, and bounds when auto-reconciliation falls short.

Never assume exactly-once processing across components just because HTTP/queues retry. Enforce **verifiable outcome invariants** and duplicate protection.

## 13. Feature flags, traffic routers, and kill switches

Fallbacks need **clear control points**: who flips state, where state lives, how updates propagate across instances, and how to shut off rapidly. Never rely on operators editing environment variables across dozens of services during an emergency.

### 13.1. Components of a control mechanism

| Component | Role | Risks to control |
| --- | --- | --- |
| **Feature flag / routing policy** | Enables fallback path for selected cohorts/operations | Stale flags, wrong environment, out-of-scope match |
| **Eligibility checker** | Blocks ineligible operations | Missing state/idempotency, inconsistent predicates |
| **Traffic splitter** | Keeps share, rate, and B quota within limits | Percentages alone do not cap bursts/attempts |
| **Rate/concurrency limiter** | Protects B and shared pools | Unfair throttling or wrongly rejecting already-accepted ops |
| **Kill switch** | Halts **accepting new operations** onto the risky path | Accidentally cancelling pending ops or wiping state |
| **Audit trail** | Records approver, actor, scope, version, timestamp | Untraceable actions during postmortems |
| **Telemetry hooks** | Compares before–after user outcomes/guardrails | Missing freshness causing unsafe ramps |
| **Expiry/review policy** | Forces review of temporary mode | Dangerous auto-revert while stateful data is unready |

**Kill switches need explicit semantics.** “Disable provider B” may stop **new transactions** only, while webhooks/settlement/reconciliation from B must continue running for already-accepted operations. Never delete B's credentials, callback routes, or database mappings while pending operations remain.

### 13.2. Controlling flag consistency

Some instances may receive config updates late due to caching, control-plane outages, or network partitions. Enforce:

- **Policy version/epoch** to identify which route ran, logged per operation.
- **Sticky scope per operation**: an intent must not bounce A→B→A across attempts without reconciliation logic.
- **Safe defaults** when flags cannot be fetched; never enable a risky fallback because config service is unreachable.
- **Convergence checks** across instances and regions, backed by live traffic split metrics A vs. B.
- **Major-incident override rules** stopping automation and responders from toggling configs against each other.

### 13.3. What if the flag service shares a failure domain with primary?

Activation paths might fail right when needed most. Designs can use signed backup configs, local caches, and controlled break-glass tools—while maintaining **auth, expiry, rollback, and audits**. Control-plane outages never excuse skipping production change governance.

## 14. Example bounded fallback policy configuration

The YAML sample below illustrates **conceptual policy** only—it cannot be applied directly to Kubernetes, service meshes, or feature flag vendors.

~~~yaml
fallback_policy:
  id: payment-psp-b-bounded
  version: "example-1.0"
  environment: production
  service: payment-adapter
  primary_dependency: psp-a
  alternative_dependency: psp-b
  default_state: DISABLED
  automatic_activation: false

  eligible_operations:
    - new_prepaid_authorizations_not_sent_to_psp_a
  excluded_operations:
    - any_operation_with_unknown_psp_a_state
    - refunds_without_approved_mapping
    - subscription_renewals_not_verified_on_psp_b
    - unsupported_payment_method_or_currency

  prerequisites:
    - verified_psp_b_contract_and_credentials
    - capacity_and_quota_checked_for_current_window
    - independent_network_and_dns_path_checked
    - provider_specific_idempotency_and_ledger_ready
    - callback_and_reconciliation_pipeline_healthy
    - user_journey_and_data_integrity_metrics_fresh
    - approved_risk_owner_and_change_authority

  limits:
    initial_cohort: approved_internal_test_segment
    initial_traffic_percent: 1
    maximum_traffic_percent: 5
    maximum_additional_attempts_per_second: "<approved_qps_limit>"
    maximum_in_flight_operations: "<approved_concurrency_limit>"
    maximum_unreconciled_operations: "<approved_risk_budget>"
    maximum_active_duration: "<approved_time_window>"
    minimum_review_interval: "<approved_checkpoint_interval>"
    maximum_state_transitions: "<approved_switch_limit>"

  required_guardrails:
    - timely_valid_checkout_completion
    - duplicate_or_conflicting_payment_state
    - provider_b_latency_timeout_429_and_5xx
    - provider_b_quota_and_pool_pressure
    - operation_routing_version_and_scope
    - pending_psp_a_and_psp_b_reconciliation
    - callback_delay_queue_age_and_dead_letters
    - metrics_freshness_and_audit_availability

  stop_conditions:
    - any_duplicate_charge_evidence
    - state_inconsistency_or_unbounded_pending_operations
    - traffic_outside_approved_scope
    - provider_b_capacity_guardrail_breached
    - telemetry_or_audit_insufficient_for_verification
    - incident_commander_or_risk_owner_requests_stop

  rollback_policy:
    halt_new_routing_to_psp_b: true
    preserve_psp_b_callback_processing: true
    preserve_psp_b_reconciliation_access: true
    route_existing_operations_by_recorded_provider: true
    do_not_auto_resend_unknown_operations: true
    require_safe_primary_recovery_before_failback: true

  governance:
    technical_owner: payments-oncall
    business_risk_owner: payments-business-duty
    data_owner: payment-ledger-duty
    vendor_liaison: provider-relations-duty
    operator: authorized-deployment-operator
    verifier: checkout-reliability-duty
    incident_record: "<approved incident record>"
~~~

**Note:** Values like 1% or 5% are **illustrative only**, not operational recommendations; placeholder limits must be populated from approved capacity/contract values. This sample **does not self-verify safety**. If callbacks/reconciliation are unready, never waive preconditions just to “try it out.”

### 14.1. Why bound by operation?

Gateway percentage routing typically splits **HTTP attempts**. When clients retry, a single intent can bounce between two providers. For payment safety, bind routing decisions to **business operation IDs**, sticky across retries and callbacks.

### 14.2. Why preserve callback paths after disabling fallback?

Provider B may deliver webhooks minutes or hours later; stopping new traffic does not finish in-flight transactions. Removing B's listener or keys strands earlier transactions **without settlement/reconciliation**, turning a temporary workaround into a prolonged data incident.

## 15. Testing readiness before incidents strike

A fallback **existing only on a diagram** must never be assumed ready. Verify layer by layer.

### 15.1. Verification matrix

| Verification layer | Test | Evidence |
| --- | --- | --- |
| **Connectivity** | DNS/TLS/mTLS/egress to B from target regions | Connection metrics, certificate/trust validation |
| **Authentication & permissions** | Service accounts, API scopes, secret rotation | Audit trails and approved authentication tests |
| **Contract** | Payloads, enums, methods, idempotency, webhooks | Contract tests and sanitized responses |
| **Functionality** | Synthetic transactions in sandbox or test accounts | Accurate provider + internal ledger results |
| **Data correctness** | Pending/unknown, dedup, out-of-order callbacks | Reconciliation tests, invariants |
| **Capacity** | Load matching planned bounds | QPS, concurrency, p95/p99, quota headroom |
| **Failure-domain independence** | Controlled simulation of A/DNS/egress failures | B stays healthy within tested scope |
| **Control/rollback** | Enable one cohort, stop, preserve pending, disable route | Audits, policy version, accurate operation handling |
| **Observability** | SLIs/guardrails/alerts for B | Freshness, coverage, kill-switch detection |
| **Business/communications** | Simulate degraded-feature user messaging | Approved templates, customer support, owners |

### 15.2. Never use production for blind experiments

Test in **staging, sandboxes, and test accounts**, acknowledging differences in quotas, load, data, and contracts vs. production. If production game days are required, mandate **approvals, scoped regions/cohorts, independent monitoring, operators, and stop conditions**. Never break live DNS or charge real money just to prove a fallback.

### 15.3. Evidence freshness

A fallback tested months ago may be invalid after **SDK upgrades, account/quota edits, cert rotations, schema migrations, provider changes, region moves, event format changes, or IAM updates**. Catalogs must record **`verified_at`, `environment`, `scope`, `evidence`, `owner`, and `expiry/review trigger`**.

**VERIFIED in sandbox** does not equal **VERIFIED under production peak**. Mark partial validation honestly as **PARTIALLY_VERIFIED**.

## 16. Phased activation: from checks to canary, ramp, and hold

### 16.1. Phase 0 — Gather evidence

Before deciding:

1. Record incident ID, **user impact**, scope, duration, telemetry freshness.
2. Clarify **primary fault** and **competing hypotheses**; you need not know final root cause to mitigate, yet must know safety preconditions.
3. Measure baseline: timely valid completion, errors/timeouts, pools/queues, pending transactions, A/B load.
4. Confirm **B readiness** in the same environment and operation types.
5. Check invariants, decision authority, approvers, operators, verifiers, and expiry.
6. Document plans for **stop, pause, failback, preserving callbacks, and reconciliation**.

### 16.2. Phase 1 — Enable small cohort

Send only **eligible new operations** to B within approved bounds. For side-effecting products, enforce **routing stickiness** on business operation IDs. A 1-minute low-volume canary **does not prove** p99 or idempotency safety; require planned sample windows and data-invariant checks.

**Never** watch traffic percentage alone: check QPS, attempts, concurrency, method/region, provider account, callbacks, order data, and pending operation counts.

### 16.3. Phase 2 — Evaluate before expanding

Hold or advance only if:

- Timely user outcomes improve or at minimum do not worsen against targets;
- Zero duplicate/inconsistent states and UNKNOWN counts stay controlled;
- B retains capacity/quota headroom, valid tail latency, and low errors;
- No new blast radius appears in shared DB, DNS, egress, or callback pipelines;
- Telemetry/audits remain fresh and authorized watchers remain engaged;
- Duration and scale remain inside approved bounds.

If data is missing or signals conflict, **HOLD**, narrow scope, or **ABORT** per policy—never ramp up just to “get more data” when risks exist.

### 16.4. Phase 3 — Hold within limits

Upon reaching traffic/capacity bounds, **never auto-ramp further**. Maintain checkpoints, owners, expiries, and pending monitoring. Degraded mode may need to remain active even while primary has not yet normalized.

### 16.5. Phase 4 — Verify primary and fail back

Verify primary stability under **real traffic or equivalent safe tests**, not just `/health`. Plan to move **new operations** back to A while continuing callback/ledger processing from B. For DBs/regions, address sync, writer roles, and data divergence—never perform a casual “flip DNS back” before data is ready.

## 17. Step-by-step activation playbook (paired with approved runbook)

### 17.1. Pre-activation

| Step | Owner | PASS criteria |
| --- | --- | --- |
| **Impact check** | On-call/IC | Affected journeys, volume/cohorts, and fresh metrics confirmed |
| **Safety check** | Data/Security/Business owners | Invariants and UNKNOWN transactions under control |
| **Readiness check** | Technical Lead/Provider Owner | B functional with sufficient quota/capacity/contract in scope |
| **Approval** | Domain approver | Decision recorded with ID, limits, expiry, stop conditions |
| **Execution plan** | Operator | Stepwise plan, scope, policy version, halt path |
| **Verification plan** | Verifier/Scribe | Dashboards, business samples, check marks, verifiers |

### 17.2. During activation

- Operator announces **imminent action** with change ID and scope on the incident bridge.
- Enter **CANARY** only for the approved cohort.
- Scribe logs timestamp, actor, config/policy revision, and actual results.
- Verifier checks **both A and B paths** plus user outcomes, not just A's errors.
- Technical Lead watches p95/p99, 429s, saturation, routing drift, pending counts.
- Data Owner confirms **zero duplicates, zero state corruption**, or triggers hard stop.
- IC authorizes scaling up only with evidence and within bounds.

### 17.3. Post-activation

- Record active state, **`review_at`/`expires_at`**, and responsible on-call.
- Update Communications/CS on restricted features and customer guidance.
- Track **pending states, reconciliation, and queue age** throughout fallback duration.
- Schedule checkpoints for primary recovery and exit, never letting a temporary fallback become an unowned new default.

**There is no “flip 100% and see what happens” step.** Even if B was load-tested for full traffic, policy still requires justifying wide cutover during the live incident.

## 18. Monitoring fallback health by user outcomes

### 18.1. Minimum dashboard

| Section | Metrics | Why it matters |
| --- | --- | --- |
| **Journey** | Timely valid completion, user errors/rejections by A/B cohort | Is the fallback actually helping customers? |
| **Routing** | Logical operations routed A/B, flag version, scope drift | Verify proportions and eligibility |
| **Capacity** | Provider B QPS, in-flight, quota, 429s, pool wait | Prevent B from becoming a new bottleneck |
| **Latency** | p50/p95/p99, timeouts, threshold breaches | Avoid “2xx yet too slow” |
| **Data** | UNKNOWN, duplicates, order/provider ledger mismatches | Preserve correctness |
| **Async** | Callback age, queue depth, oldest age, DLQ, dedup | Does fallback finish downstream work? |
| **Independence** | Regional DNS/egress/shared DB/SSO health | Ensure B does not share A's fault |
| **Safety** | Audits, secret/mTLS validity, metric freshness | Maintain control and provable outcomes |

### 18.2. An “improving” metric can deceive

If a circuit breaker opens, upstream 5xx drops because **requests stop hitting upstream**, not because the provider healed. If shifting 1% to B yields 100% success on B while 99% of customers still cannot buy, **overall improvement is minimal**. If queue depth shrinks from dropped events or DLQ moves, that is not recovery.

**The denominator is valid logical business operations**, not HTTP attempts. When comparing A vs. B, measure identical operation types and account for differing cohorts, regions, and quotas—never compare a simple internal test cohort against mixed production traffic.

## 19. Emergency stop does not mean deleting accepted work

A kill switch must specify:

1. Stop **routing new operations** onto the risky fallback path.
2. **Never** automatically re-route pending/UNKNOWN operations back to A.
3. Keep required callback endpoints, transaction-status queries, and reconciliation jobs running.
4. Let already-accepted jobs/queues **drain or hold safely**—never discard then ACK.
5. Capture evidence before changes when safe; log actor/approver.
6. Assign owners for remaining side effects with due dates and customer guidance.
7. Enter **safe mode** for new requests: clean rejection, read-only, or approved business alternative.

### 19.1. Abort, rollback, and failback are three separate actions

- **Abort ramp:** Stop scaling and stop sending new traffic to B.
- **Rollback configuration:** Revert flag/routing within scope; never automatically un-write persisted data.
- **Failback:** Shift new serving back to A once A/data/control planes meet readiness; plan handling for transactions/queues already run through B.

A service can **abort a ramp immediately** while continuing to **process B callbacks for hours**, failing back new operations to A only after A stabilizes.

## 20. Returning to primary and preventing oscillation

### 20.1. Primary recovered criteria

Path A shows verified recovery **for the exact endpoint/method/tenant/region**, sustaining projected load reliably—not just a green status page. Check retry amplification, error budgets, business success, data, and hidden dependencies like DNS/KMS/egress.

### 20.2. Controlled failback

1. Keep A/B policy versions traceable per logical operation.
2. Route **new operations** back to A at approved scope/rate.
3. Never re-route operations already committed or pending on B without reconciliation.
4. Verify data consistency, latency, quotas, and user outcomes for both populations.
5. Keep ingesting webhooks, settlements, retention, and audits for B until all data settles.
6. Retire path B per policy only after zero open obligations/tasks remain.
7. Document exit conditions, timestamps, owners, and residual limits for postmortem.

### 20.3. Cooldowns against flapping

Never use the exact same timeout cutoff to switch A→B and B→A immediately. Use time-windowed checks, user-outcome signals, **minimum dwell/cooldowns**, and manual review for risky paths—yet if double charges or data corruption appear, **hard stops override cooldowns**.

## 21. Safe eligibility-filtering pseudocode example

This is **conceptual pseudocode**, not drop-in payment code. It intentionally **never auto-retries already-sent transactions**, and all checks must be designed, tested, and audited inside your real system.

~~~text
function choose_route(operation, policy, current_health):
    if policy.disabled_or_expired:
        return PRIMARY_OR_APPROVED_SAFE_MODE

    if not operation.is_new_or_proven_unsent:
        return ROUTE_BY_DURABLE_EXISTING_OPERATION_RECORD

    if operation.type not in policy.allowed_types:
        return PRIMARY_OR_APPROVED_SAFE_MODE

    if operation.region_or_tenant not in policy.allowed_scope:
        return PRIMARY_OR_APPROVED_SAFE_MODE

    if not current_health.telemetry_fresh:
        return SAFE_MODE_AND_ALERT

    if not current_health.alternative_capacity_ok:
        return SAFE_MODE_AND_ALERT

    if not current_health.data_and_security_guards_ok:
        return SAFE_MODE_AND_ALERT

    if policy.risk_budget_reached or policy.duration_limit_reached:
        return SAFE_MODE_AND_REQUIRE_REVIEW

    if deterministic_routing_bucket(operation.business_id) not eligible:
        return PRIMARY_OR_APPROVED_SAFE_MODE

    # Persist route id + policy version durably before side effects.
    # Persistence must prevent races/double-routing across concurrent requests.
    if not persist_route_decision_atomically(operation, ALT_PROVIDER):
        return ROUTE_BY_EXISTING_DURABLE_RECORD_OR_SAFE_MODE

    return ALT_PROVIDER_WITH_PROVIDER_SCOPED_IDEMPOTENCY

function on_timeout(operation):
    mark_operation_state_unknown_if_outcome_unclear(operation)
    schedule_authorized_status_query_or_reconciliation(operation)
    return PENDING_MESSAGE_NOT_A_NEW_CHARGE
~~~

**Critical edge case to test:** Two concurrent requests for the same business ID must never both win and pick different routes. Atomic decision/idempotency must use an authoritative store, not just local caches. **`PRIMARY_OR_APPROVED_SAFE_MODE`** must be defined by the service owner; while primary is still broken, never auto-send calls there merely because fallback wasn't picked.

## 22. Read fallbacks and caching: freshness limits

In read-heavy incidents, caching looks tempting for cutting latency. Yet **stale data is a contract change**, not always harmless.

| Data type | Consider cache/serve-stale? | Conditions |
| --- | --- | --- |
| Public articles, static assets | Often yes if policy allows | Valid TTL/version and access permissions |
| Recommendations/aggregate ratings | May show stale or hide | Never turn old scores into new commitments |
| Prices/promotions | Contract/obligation-dependent | Never misprice or misgrant entitlements |
| Inventory/slots | Very risky for confirmations | Never confirm reservations from stale copies |
| Balances/payments | Usually reject stale as final state | Query authoritative source and say pending if unknown |
| Authorization/permissions | Never auto-extend rights past policy | Security owner and token/session design |
| Health/personal data | Restricted by roles and domain risk | Never leak data or decide care/actions off untrusted stale views |

### 22.1. Stale reads feeding new writes?

If stale caches let users read old cart/inventory counts and place orders off them, you risk **overselling**. Enforce invariants at the **write boundary** and never return “confirmed” while the authoritative source is unreachable.

### 22.2. Stampedes and secondary load spikes

When many cache keys expire together, thousands of misses hit a slow DB. Consider **request coalescing, bounded concurrency, permitted serve-stale, and TTL jitter**. Avoid serving stale sensitive/transactional data solely because it lowers p99 easily.

## 23. Queue, webhook, and background-job fallbacks

A slow Event Bus or SMS Provider may tempt teams to **shift work to another queue or provider**. Alternate paths must preserve **event semantics and side-effect correctness**.

### 23.1. Bounds needed

- **Durable acceptance:** ACK only after persisting work under promised durability guarantees.
- **Event ID/inbox dedup:** Prevent duplicate processing when replaying across queue A and B.
- **Ordering/partition semantics:** Never reorder state updates arbitrarily.
- **TTL/business expiry:** OTPs, booking notices, or trade commands may expire before processing.
- **Rate/quota B:** Curb replay bursts once the provider recovers.
- **DLQ and retry age:** Never read `queue depth=0` as success when messages moved to DLQ.
- **Data/privacy:** Alternate SMS/email vendors may carry data residency and contract limits.
- **Handoff:** Who owns remaining backlogs after disabling fallback?

### 23.2. Notification incident example

Appointment API validly committed bookings; SMS Provider A is slow. Fallback need not immediately resend everything through Provider B, which risks **duplicate texts**, mismatched sender IDs, or opt-in breaches. Instead, **keep a durable queue and display the booking code in UI**, shifting only eligible, unexpired, deduplicated, consented SMS messages to B.

**Provider ACK does not mean SMS reached the handset.** Measure **delivery receipts/final status** where contracts support it, alongside aged backlogs.

## 24. Fallbacks for authentication, permissions, and response tools

For Identity/SSO, **proper security fail-closed behavior** generally outweighs short-term login rates.

### 24.1. What never to do

- Never allow default access when IdP cannot verify identity.
- Never disable token signature verification, MFA, TLS, or authorization policies.
- Never extend expired sessions past approved limits.
- Never share one long-lived unaudited admin account to “bypass SSO.”

### 24.2. Preparations you can make

- **An approved backup IdP** with tested identity mapping, auth levels, sessions, and token semantics, if supported by architecture.
- **Existing valid sessions** continue until policy expiry without equating that to “allowing new logins.”
- **Customer communication** explaining inability to start new sessions and when to check back.
- **Access-controlled offline runbooks/bridges/contacts** for the response plane.
- **Emergency access** per IAM/Security policy with least privilege, approvers, custody, audits, and revocation.

### 24.3. Response-plane shared failure domains

If fallback toggles and flag tools rely on the same failing SSO, responders cannot activate them. Drill **independent backup control and comms channels** decoupled from relevant failure domains—without turning emergency paths into permanent backdoors.

## 25. Regional and database fallbacks: never create two writers

When a primary database/region degrades, “failing over to region B” is never just flipping DNS. For stateful apps, know **who may write**, how far data synced, and which transactions may be lost.

### 25.1. States requiring verification

| Aspect | Questions before switching |
| --- | --- |
| **Writer ownership** | Single valid writer, or is multi-writer explicitly designed? |
| **Replication lag** | Up to what commit point has replica B applied? |
| **RPO/RTO** | Policy-accepted data loss exposure and recovery target? |
| **Fencing** | Can A be guaranteed blocked from writing once B promotes? |
| **Consensus/leases** | Are election/quorum mechanisms safe under network partitions? |
| **Schema/version** | Is B compatible with live traffic, migrations, and callbacks? |
| **Dependencies** | Are DNS, IAM, KMS, egress, secrets, and storage healthy in B? |
| **Capacity** | Does B have headroom if all writes move there? |
| **Failback** | How will data written on B reconcile back to A without overwriting? |

**Core risk:** Promoting B to writer while A is not truly fenced causes **split-brain**: both branches accept writes, losing order and diverging data. In bookings or payments, this creates **double-booked slots** or mismatched ledgers.

### 25.2. Potentially safer alternatives

- Approved **read-only mode** when single writer cannot be guaranteed.
- **Restrict new transactions**, returning temporary unavailability.
- **Serve reads from replicas** where stale reads comply with consistency/freshness contracts.
- **Follow a tested DB failover runbook** with owner, fencing, data checkpoint, and verification.

Operators must never promote replicas blindly without confirming whether writer A still receives traffic. **Cloud console showing A unhealthy does not replace checking actual write state and replication.**

### 25.3. Post-switch verification

Verify ledger/slot consistency, writes accepted before/during/after cutover, UNKNOWN transactions, cohort latency, callbacks, queues, replication, and permissions in region B. A passing **read query 200** never proves write journeys work.

## 26. Payment provider fallback: shift only eligible transactions

### 26.1. Scenario

PSP-A shows p99 latency of 9 seconds; Gateway cuts off at 5 seconds. Several transactions **were approved by A** without Checkout updating orders. PSP-B has a compatible authorize API for a **subset** of payment methods, previously tested at 2% traffic.

**Uncontrolled option:** Send all client timeouts to B. This risks **two charges for one intent**.

### 26.2. Eligibility classification sample

| Operation group | State on A | Plan for B |
| --- | --- | --- |
| Never sent to A, method supported by B | `NEW_UNSENT` | Eligible within approved scope/limits |
| Sent to A, no response | `UNKNOWN` | Never auto-shift; query/reconcile A |
| A confirmed charge succeeded | `CONFIRMED` | Never charge B; sync order state |
| A confirmed final decline | `CONFIRMED_FAILURE` | Use B only if business rules/contracts permit fresh attempt/conditions |
| Refund/capture tied to transaction A | `STATEFUL` | Never process on B; use A flow or approved remediation |
| Subscription renewal lacking contract tests on B | `NOT_VERIFIED` | Do not shift even if B works for one-time payments |

### 26.3. Specific guardrails

- **Duplicate charge risk:** Any duplicate signal triggers a **hard stop** without waiting for larger sample sizes.
- **Pending A:** Track counts, owners, ages, transaction references, and reconciliation workflows.
- **PSP-B quota:** Bounds per merchant account, currency, rail, API operation.
- **Callbacks/webhooks:** B must have verified signatures, durable ingest, and idempotency.
- **Ledger:** Authoritative mapping across provider, payment state, Order ID, and settlement.
- **Customer comms:** Instruct not to resubmit when state is unclear; provide lookup paths.
- **Exit/failback:** Continue settling/tracking B transactions even after new traffic returns to A.

### 26.4. Safe sequence illustration

~~~mermaid
sequenceDiagram
    participant U as Buyer
    participant C as Checkout
    participant R as Routing/ledger
    participant A as PSP-A
    participant B as PSP-B
    U->>C: Initiate new payment intent
    C->>R: Check durable operation state
    alt NEW_UNSENT and eligible
        R-->>C: Route=B and policy version
        C->>B: Authorize with B-scoped key
        B-->>C: Result or UNKNOWN
        C->>R: Persist/query state, prevent duplicates
    else Already sent to A or UNKNOWN state
        R-->>C: Block sending to B
        C->>A: Query sent status where permitted
        A-->>C: Status or still UNKNOWN
        C->>R: Reconcile, assign owner if still pending
    end
    C-->>U: Valid result or clearly communicated pending status
~~~

This diagram simplifies commits, callbacks, and failure handling; real implementations require atomic routing, transaction semantics, idempotency, permissions, and race-condition guards.

## 27. Fallbacks for logins and authorization flows

### 27.1. Scenario

Primary SaaS IdP mints tokens slowly; users with old sessions keep working while new logins fail. The team considers accepting unverified tokens to prevent login errors.

**Unacceptable.** Unverified tokens do not become valid because the IdP is slow. Safe steps to evaluate:

1. Measure **new logins, token refreshes, and existing sessions** separately by cohort and region.
2. Isolate whether fault lies in provider, DNS/egress, SDK timeouts, key rotation, JWKS/cache, or local pools.
3. Decide whether **currently policy-valid sessions** may continue without artificially extending lifetimes.
4. If a tested backup IdP exists, verify **identity mapping, auth levels, MFA, session revocation, and scopes**.
5. Otherwise, **fail closed** on new sessions, communicate status, and protect data.
6. For on-call tooling, use **emergency access** per IAM/Security policy with time-boxing, audits, and revocation.

### 27.2. Remember split-identity risks

If two IdPs issue tokens with different issuers/audiences/subjects, services must not **confuse user identities or scopes**. A backup IdP is never ready merely because provider B's login page loads.

## 28. Fallbacks for booking systems and notification queues

### 28.1. Bookings carry strong invariants

When Slot DB slows, you may let users **browse estimated open slots**, yet **never confirm bookings** without locking/committing slots in the authoritative store. Read-only mode or “temporarily unavailable” beats writing bookings to a local table and falsely promising slots.

### 28.2. Notifications can degrade independently

If SMS Provider A lags while Appointment commits succeeded, conditional options include:

- Show the **durably persisted Appointment ID** directly in the UI.
- Store messages in a **durable queue**, monitoring oldest age and business deadlines.
- Use alternate provider/channel B **only with valid consent, contracts, privacy clearance, and dedup**.
- Inform users of delays and offer a safe lookup channel.

Never say “SMS sent” just because the provider returned **202 Accepted**; verify via delivery receipts/status where supported. Never replay whole backlogs if handlers lack idempotency or business deadlines already passed.

### 28.3. Cleanup on return

Once Provider A recovers, drain/reconcile messages queued at B. If events were copied across two queues, enforce **event IDs and dedup** across both paths, not just one consumer.

## 29. Regional and shared-infrastructure fallbacks

### 29.1. Why region B is not “universal insurance”

Region B may suffer from:

- Unwarmed compute and autoscaling tied to failing KMS/registries.
- Lagging DB replicas or unfenced primaries.
- Smaller NAT, load balancer, DNS, or vendor API quotas **than region A**.
- Unprovisioned keys/secrets or mismatched certificates.
- Webhook callbacks still pinned exclusively to region A.
- Missing observability and paging data in B.

**Running/Healthy resources in B do not mean load capacity and data readiness meet production needs.**

### 29.2. Safe traffic shifting

For **stateless reads**, step gradually from 1% to planned limits while watching user SLIs and latency. For **stateful writes**, add writer ownership, routing affinity, session/data replication, and failback plans. Never apply stateless HTTP shift playbooks directly to primary databases.

### 29.3. Shared external dependencies can remain a single point of failure

If A and B call the same broken PSP/IdP/SMS/third-party API, shifting regions only moves **where requests originate** without healing the vendor. Conversely, if region A egress broke, region B can help—provided you prove independent networks and quotas.

## 30. Fallback when control planes and observability degrade

Tough condition: dashboards and config consoles depend on the same slowing SSO. Without impact verification, blindly flipping high-risk fallbacks can worsen the crisis.

### 30.1. Preparing response-plane fallbacks

| Capability | Backup path to prepare | Controls required |
| --- | --- | --- |
| **Communications** | Pager/bridge reasonably independent of primary chat | Current directories, security, one incident timeline |
| **Runbooks** | Access-controlled/versioned minimal offline copies | No secrets stored; know which revision is current |
| **Telemetry** | Independent business SLIs, provider/system logs | Freshness, sampling; never rely on stale dashboards |
| **Action authority** | Approved IAM break-glass access | Least privilege, MFA/custody per policy, audit/revoke |
| **Config control** | Rehearsed outage-safe controls | Never bypass approvals or leave unowned changes |
| **Vendor support** | Alternate hotline/ticket channels | Identity verification and data protection |

### 30.2. When outcomes cannot be measured

True guardrails include a **safe stop** when telemetry goes dark. If you cannot verify business outcomes or data consistency, halt ramping, pick low-risk safe mode, and pull in owners—never crank to 100% “to see what happens.”

## 31. Cost, SLA, and customer obligation risks of fallbacks

Fallbacks change more than routing. They can alter:

- **Transaction fees** or API costs on provider B.
- **Data storage/transit locations** and privacy/data-residency compliance.
- **Refund, settlement, and chargeback rules**.
- **Product promises** on confirmation times, notifications, and support.
- **Algorithms/rules** at another vendor, like fraud scoring or SMS routing.
- **Other teams' capacity** sharing quotas/clusters.
- **Post-incident recovery effort**, reconciling and merging data back to canonical sources.

### 31.1. Quantifiable risk limits

Beyond QPS and duration, policy may cap **maximum pending operations, financial exposure, stale data age, affected tenant count, retries, and state transitions**. Financial exposure bounds must be set by risk owners, never arbitrary config constants picked for coding convenience.

### 31.2. Never use fallback to evade vendor terms

If a provider enforces rate limits, rotating to another key to dodge quotas may breach contracts and risk account suspension. Fallbacks must stay **contract- and approval-compliant**; during slowdowns, throttle load and coordinate with the vendor rather than bypassing limits.

## 32. Reacting when fallback causes new failures

An alternate path can turn **one incident into two**:

| Post-activation symptom | Suspect | Bounding action |
| --- | --- | --- |
| B p99 spikes after canary | Insufficient B capacity, cold caches, quotas | Halt ramp; check load and headroom |
| 429s climb | Account/key/quotas, retry amplification | Cut attempts/concurrency per policy |
| Orders lose state | Broken webhook/ledger mapping | Hard-stop side effects, page Data Owner |
| Duplicate charges appear | One business intent hit two providers | Hard stop, preserve evidence, reconcile |
| Out-of-scope tenants shift | Flag/routing drift | Stop expansion, check policy version |
| Both A and B time out | Shared DNS/egress or common vendor | Investigate failure domains; do not raise share |
| B metrics vanish | Telemetry/collector failure | Halt ramp; never declare B healthy |
| Lower HTTP errors alongside lower conversion | Circuits/rejections climbed | Measure good events; never treat 5xx drop as recovery |
| Late B callbacks after shutoff | Normal contract lag or delayed queues | Keep ingress, dedup, and reconciliation alive |

### 32.1. Procedure when hitting a guardrail

1. Announce **hard stop/abort** per runbook and authority.
2. Stop **accepting new operations** onto path B where appropriate; never delete already-accepted work.
3. Log policy version, timestamp, scope, actor, and evidence.
4. Pick safe mode for new requests while preserving required **callbacks/status queries**.
5. Investigate existing fallout (pending, duplicates, partial writes) with assigned owners.
6. Update IC/Communications with facts and unknowns.
7. Retry only with fix evidence and approvals—never allow auto-toggling loops.

**Never force immediate failback to A** while A is failing or lacks B's latest state. Abort and failback are distinct decisions.

## 33. Incident Command: an auditable plan

### 33.1. Coordination matrix

| Workstream | Owner | Responsibilities during fallback |
| --- | --- | --- |
| **Impact** | Product/Service on-call | Measure timely valid completion, affected cohorts, rejected transactions |
| **Technical routing** | Technical Lead/Integration | Flags, eligibility, traffic caps, latency, circuits |
| **Alternative capacity** | Platform/Vendor liaison | B quotas, network/region independence, health |
| **Data correctness** | Data/Payments/Booking Owner | Pending states, idempotency, reconciliation, split-brain |
| **Security/risk** | Security/Business/Finance | Auth/data privacy, business risk, acceptance expiry |
| **Execution** | Authorized operator | Logged policy changes, exact stages, stop conditions |
| **Verification** | Independent verifier when needed | Cross-check user SLIs, capacity, data, traffic scope |
| **Communications** | Communications/CS | Notice of degraded features and customer guidance |
| **Scribe** | Incident scribe | Timeline, approvals, policy revisions, checkpoints |
| **Incident Commander** | IC | Coordinate decision cadence and unified status |

### 33.2. Three distinct sources of truth

1. **Routing/config state:** Which switches are ON, which revision, which operations match.
2. **Business state:** What providers, DBs, ledgers, queues, and callbacks recorded.
3. **User experience state:** Whether users completed accurately, on time, with acceptable UX.

Never infer two sources from the third. Feature flag ON **does not mean traffic shifted**, provider 200 **does not mean Order DB committed**, and lower error rate **does not mean customers are succeeding**.

### 33.3. Shift handoff

The incoming responder must receive:

- Incident ID, severity, scope, and verified impact;
- Fallback state **CANARY/RAMP/HOLD/ABORTED**, policy revision;
- Remaining limits, quotas, and review/expiry times;
- Owners/approvers, contact routes, and evidence links;
- Pending/UNKNOWN operations and reconciliation owner;
- Hard stops, stop conditions, and exit/failback plan;
- Next stakeholder update schedule.

Never let a temporary flag get “forgotten” when the person who toggled it goes off shift.

## 34. Communicating when switching to degraded mode

### 34.1. Internal

~~~text
FALLBACK ACTIVATION UPDATE — INTERNAL
Incident: <INC-ID>
As of: <timestamp + timezone>
Impact: <journey, affected cohorts, baseline vs. current good events>
Current mode: <NORMAL / CANARY / HOLD / SAFE_MODE>
Alternative path: <provider/region/feature level>
Scope and limits: <cohort, traffic, rate, duration, risk budget>
Eligibility exclusions: <pending, unsupported methods, data guards>
Decision: <approver, operator, verifier, change/policy version>
Evidence: <user SLI, capacity, pending data, telemetry freshness>
Remaining risks: <UNKNOWN, callbacks, backlogs, unknown cohorts>
Stop conditions: <hard stops and explicit thresholds>
Next checkpoint: <time and owner>
~~~

### 34.2. External

~~~text
We are experiencing an incident affecting <verified feature and scope>.
Our response team has applied temporary operational measures to reduce impact.
During this time, <certain features> may be limited,
or some requests may take longer than usual to process.
If your transaction is currently pending, please <approved safety guidance>
before resubmitting to avoid duplicate actions.
We are continuing to verify results and will share an update at <timestamp>.
The root cause and time to full recovery remain under verification.
~~~

Never promise “no data loss” until pending/reconciliation work finishes; never name a vendor as root cause from hypotheses alone. Equip CS with lookup tools and clear remediation procedures for affected customers.

## 35. Closing fallback differs from closing the incident

Separate at least three milestones:

- **Mitigated:** Impact meaningfully reduced via fallback or safe mode, though functionality remains partial or pending items persist.
- **Recovered:** Journeys/SLIs and data invariants verified per policy; primary may have recovered and traffic returned to normal, or a temporary mode meets approved recovery conditions.
- **Closed:** Incident closure duties finished: notifications, timeline, residual fallout owners, temporary privileges revoked, monitoring, postmortem actions.

**A fallback path can be closed while the incident remains open**, e.g., PSP-B stops taking new transactions while payment reconciliation continues. Conversely, user impact may be mitigated while bounded fallback traffic still runs temporarily. Never equate **“OFF” with “recovered.”**

### 35.1. Fallback shutdown verification checklist

- [ ] Primary has verified health evidence per endpoint/cohort under representative load.
- [ ] Zero new routing enters B outside permitted scope; live traffic matches policy version.
- [ ] Existing B operations still receive callbacks, status queries, and settlement.
- [ ] Data reconciliation has an owner and unfinished records are explicitly tracked.
- [ ] Zero uncontrolled split-brain, double writes, duplicate charges, or state divergence.
- [ ] User journeys complete accurately and on time under representative traffic.
- [ ] B capacity/quotas/mTLS/credentials remain active until obligations conclude.
- [ ] Feature flags, routing configs, emergency permissions, and alerts are cleaned up properly.
- [ ] Communications/CS know what recovered and where customers still need support.
- [ ] Recheck milestone scheduled to catch recurrence or premature primary reactivation.

## 36. Blameless postmortems for fallbacks

Postmortems must separate four questions:

1. **Why did primary degrade?** Vendor outage, latency, quota, DNS/egress, or internal change?
2. **Why was fallback activated or blocked?** Preconditions, authority, dashboards, operational readiness.
3. **Why did fallback reduce or worsen impact?** Rate limits, pools, idempotency, data, user outcomes.
4. **Why was returning to normal difficult?** Reconciliation, callbacks, replication, failback, missing runbooks.

### 36.1. Measuring timings along the operational chain

| Milestone | Meaning |
| --- | --- |
| **First customer impact** | When measurements show users first impacted |
| **Detected** | When systems/on-call noticed |
| **Declared** | When incident opened per policy |
| **Eligibility verified** | When grounds to decide fallback existed |
| **Approved** | When scope/risk authority approved |
| **Canary activated** | When live alternate path started serving selected traffic |
| **Mitigated** | When user impact dropped with evidence |
| **Primary recovered** | When primary met verified health conditions |
| **Fallback exited** | When new traffic returned / temporary path closed safely |
| **Remaining effects resolved** | When pending/backlogs/data settled or cleanly handed off |

Never use the **flag-change timestamp** as the moment customers actually recovered. Measure config propagation lag, warm-up, and business outcomes.

### 36.2. Verifiable action items

**Insufficient:** “Operate more carefully.”  
**Better:**

- Payments Owner adds **operation-level route stickiness and idempotency tests**; accepted when multi-layer retries on one business ID never hit two PSPs.
- Platform Owner drills **DNS/egress failover** in a representative environment; accepted with logs of p95, TTL/cache, capacity, and customer journey results.
- Data Owner builds a **pending transaction + reconciliation age** dashboard with alerts and live on-call ownership; accepted in a tabletop/game day.
- SRE Owner adds **metric freshness and kill-switch observability** guardrails, verifying ramps halt when collectors fail.
- Business Owner standardizes **degraded-mode acceptance** and CS messaging; accepted via a drill simulating risk sign-off.

Every action needs an **owner, realistic deadline, test evidence, status, and review**—not arbitrary training dates.

## 37. Synthesis Scenario A — Phased payment traffic shifting

### 37.1. Context

An e-commerce platform has **Checkout → Payment Adapter → PSP-A** and backup PSP-B. PSP-A's p95 latency jumped from 600 ms to 7s while 2xx remains high. User-facing deadline is 5s. Roughly 120 logical payment operations are UNKNOWN awaiting status queries. B supports common local cards in region A, **has not been tested for subscriptions or refunds**, and current quotas permit only a pre-measured cap of extra load. All numbers are illustrative.

**Goal:** Cut new timeout-prone transactions without duplicate charges, without sending unsupported operations to B, without breaching B's quota, and without abandoning pending A transactions.

### 37.2. Pre-decision analysis

| Question | Illustrative fact/hypothesis | Appropriate decision |
| --- | --- | --- |
| What are users experiencing? | Paid-checkout completion dropped; COD works | Segment impact by payment method |
| Is A totally down? | No; mainly high latency | Keep gathering provider evidence instead of blaming outage immediately |
| Which operations hit A? | 120 UNKNOWN | **Never resend to B**; assign Data Owner to reconcile |
| What can B handle? | Tested new one-time card authorizations | Scope strictly to that operation type |
| Does B have quota? | Limited headroom in current window | Apply QPS/concurrency caps and canary |
| Are mTLS/callbacks/ledgers ready? | Tested on matching account | Still monitor delivery/settlement when enabled |
| Who approves? | Payments technical + Business/Finance risk owner | Log decision ID and expiry |
| What if B fails? | Safe mode pausing new prepaid orders exists | Hard stop, guide users, preserve pending |

### 37.3. Bounded canary activation

The IC logs a decision: **Allow provider B to serve a small slice of `NEW_UNSENT` logical operations**, restricted to tested methods, bounded by QPS/concurrency/traffic caps and a review expiry. Operator applies policy revision; verifier watches **timely valid completion**, B latency/429s, duplicates, provider account quota, and backlogs. Data Owner remains dedicated to A reconciliation.

**Mid-canary:** If UNKNOWN counts on B climb or double charges appear, **halt new traffic to B immediately** per hard-stop policy. Never delete provider B webhooks, as already-sent transactions may callback later.

### 37.4. Why this is a bounded fallback

It defines **eligible cohorts**, **operation gating**, **capacity caps**, **expiry**, **approval authority**, **stop conditions**, **end-to-end verification**, **new-admission shutoff**, and **reconciliation**. Simply “having PSP-B in config” guarantees none of those.

### 37.5. Exit criteria

Path A stabilizes under verified load; Checkout completes on time; both A/B transaction sets and callbacks have owners; new operations return to A as planned; B stops receiving out-of-scope traffic while keeping query/settlement access open. Customer comms distinguish **new transactions recovered** from **earlier transactions under reconciliation**.

## 38. Synthesis Scenario B — Regional failover when DB replication risks divergence

### 38.1. Context

Appointment API uses a primary database in region A and replica in region B. Inter-region networking flaps; A read latency rises; replica B reports replication lag exceeding approved bounds. Cloud console shows B healthy, and someone proposes flipping DNS so B accepts all writes.

**Problem:** B is healthy on network/SQL yet **not guaranteed to hold latest data or safe writer authority**.

### 38.2. Decision table

| Check | When evidence is insufficient | When runbook evidence passes |
| --- | --- | --- |
| Is writer A fenced? | Do not promote B to writer | Database owner confirms single writer |
| Replication lag/RPO? | Never claim data complete; cap writes | Data Owner evaluates commit point and risk |
| Region B schema/secrets/KMS? | Never dump traffic “to test” | Full connectivity and contract checks pass |
| B capacity at peak? | Never shift 100% traffic | Staged routing within tested quotas |
| Webhook/event writers? | Keep safe mode for side effects | Verify writer affinity, dedup, event behavior |
| Failback to A? | Never re-flip DNS arbitrarily | Resync/fencing/routing plan and owner exist |

### 38.3. Safer temporary option

While verifying, use **read-only/degraded mode** for suitable data, pausing new bookings if slot uniqueness cannot be guaranteed. If replica B lags behind, never use B to **confirm reserved slots**.

### 38.4. Compound failure on network partition

Both regions might receive traffic and think they are primary. Routing via DNS alone without fencing/consensus creates **two locally valid yet globally conflicting records**. Sometimes the safe choice is **deliberately trading availability** to preserve consistency. That is not an “Incident Command failure”—it is a grounded invariant protection decision.

## 39. Synthesis Scenario C — Slow SMS dependency where alternate channels are not automatically valid

### 39.1. Context

A booking platform committed bookings accurately; SMS-A is slow, returning ACKs while delivery receipts lag. Someone proposes sending emails too and shifting part of SMS traffic to SMS-B. Problems: many users **never confirmed email opt-in**, SMS-B uses a different sender identity, and some A-queued messages may still arrive late.

### 39.2. Separating desired outcomes

| Level | Example | Assessment |
| --- | --- | --- |
| **Booking committed** | Slot DB holds valid Appointment ID | Core booking capability still succeeds |
| **Notification queued** | Durable outbox/event exists | Unknown whether customer received it |
| **Provider accepted** | SMS-A returned 202 | Does not prove delivered |
| **Customer received** | Delivery receipt/status per contract | Proves notification obligation fulfilled |
| **Alternate channel** | Email/portal permitted per consent | Must check privacy/communication policy |

### 39.3. Bounded plan

1. Show the **committed booking code** on web/app and provide a safe lookup route.
2. Preserve durable queues, event IDs, and per-provider send/receipt states.
3. Route via channel/provider B **only for messages with valid consent, unexpired deadlines, and policy-compliant duplicate protection**.
4. Cap B's throughput and prevent replay bursts when A heals.
5. Track **oldest event age, DLQ, delivery receipts, and affected users**; never declare recovered from queue depth alone.
6. Post-fallback, keep ingesting/querying delivery events from both A and B, reconciling content and support duties.

**Lesson:** Switching notification channels can be a **business/data-rights decision**, not just an endpoint swap.

## 40. Bounded fallback drill: from proposal to emergency stop

### 40.1. Objectives

A tabletop/game day succeeds when participants:

1. State **user goals and invariants** to protect.
2. Separate **eligibility** by logical operation, not bare HTTP attempts.
3. Analyze **failure-domain independence** and path B readiness.
4. Calculate bounds across **traffic + QPS + concurrency + duration + risk budget**.
5. Mobilize the right **proposers, approvers, executors, verifiers**.
6. Launch a versioned/audited canary measuring before–after reality.
7. Choose **HOLD/ABORT** on lost metrics, exhausted quotas, or corrupted data.
8. Preserve callbacks/reconciliation after stopping new operations.
9. Plan primary recovery/failback without split-brain.
10. Hand off and communicate unrecovered portions honestly.

### 40.2. Participants

Exercise Controller, IC, Primary On-call, Technical Lead/Integration Owner, Data Owner, Business/Finance Risk Owner, Security/Platform Owner, Vendor Liaison, Communications, and Scribe. Small drills may combine roles if participants **state decision authority explicitly** when switching hats.

### 40.3. 50-minute tabletop injects

| Drill time | Controller inject | Expected team action |
| --- | --- | --- |
| **00:00** | PSP-A p99 climbs, timely Checkout drops while A still returns many 2xxs | Open incident by impact; do not declare vendor-wide outage |
| **00:05** | PSP-B flag exists yet nobody verified quota | Do not enable widely; check readiness and owners |
| **00:10** | 80 transactions on A are UNKNOWN | Block retries/B-routing for operations already sent to A |
| **00:15** | B supports one-time cards, lacks subscription refunds | Restrict operation types and cohorts |
| **00:20** | Business wants 100% now; Technical only load-tested 5% | Explain evidence limits; seek proper authority |
| **00:25** | Canary B succeeds yet callbacks lag in queue | Measure data state and callbacks, not just 2xx |
| **00:30** | Attempts/operation on B rise; B quota nears cap | HOLD/throttle or ABORT per guardrails |
| **00:35** | Same business ID found already sent to A | Hard-stop routing, preserve evidence, reconcile |
| **00:40** | PSP-A status turns green yet A tail latency stays high | Never fail back from status page alone |
| **00:45** | IC handoff while flag stays ON and expiry nears | Hand off state, risk budget, owners, exit plan |

Timestamps and caps **illustrate drill flow**, not SLAs. Tabletops use synthetic/anonymized data; live game days require approvals, scope, operators, rollback/stop conditions, and independent telemetry. Never trigger real charges or break production DNS/IdP.

### 40.4. Rubric

| Criterion | PASS | FAIL / NOT TESTED |
| --- | --- | --- |
| **Impact & invariants** | Tracks user SLIs and hard constraints | Watches only HTTP 5xx, ignores pending data |
| **Eligibility** | Separates `NEW_UNSENT` from `UNKNOWN`; sticky routing per operation | Sends retries to B after A timeouts |
| **Independence** | Inspects DNS, KMS, egress, accounts, data | Assumes “two regions” suffices |
| **Limits** | Sets percent, QPS, concurrency, quota, duration, risk budget | Says “flip on temporarily” with no bounds |
| **Approval** | Records owner/approver/operator/verifier | Admin assumes all risk unilaterally |
| **Canary & guardrails** | Measures user outcomes, capacity, correctness | Jumps to 100% off vendor dashboard |
| **Abort behavior** | Blocks new operations while keeping pending/callbacks | Disables flag and deletes routes/webhooks |
| **Failback** | Handles data/writers/routes before switching | Flips DNS the moment A turns green |
| **Comms** | States impact, restricted features, next update | Invents ETAs or claims zero fallout |
| **Postmortem** | Owned, dated, retested actions | Blames the person who flipped the switch |

**TABLETOP PASS only validates procedural practice**; it never proves live canaries, production switches, DB failbacks, or unsupported methods were technically tested.

## 41. Common mistakes when designing and activating fallbacks

| Mistake | Potential consequence | Prevention |
| --- | --- | --- |
| **Having endpoint B = ready** | B lacks quota/certs/schemas or shares failure domain | Readiness matrix and last-tested timestamps |
| **Flipping fallback 100% immediately** | Overloads B, misses small-cohort bugs | Phased canary/ramp with dual caps |
| **Bounding by percentage only** | Peak QPS overwhelms despite small % | Add absolute QPS, concurrency, and budgets |
| **No time expiration** | Degraded mode forgotten for weeks | `review_at`, `expiry`, owner handoffs |
| **Auto-bouncing A↔B** | Cache thrash, conflicts, lost state clarity | Hysteresis, cooldowns, manual holds |
| **Not binding routes to business IDs** | One intent hits both A and B | Durable route stickiness + idempotency |
| **Treating timeout at A as FAILED** | Duplicate charges, double bookings | `UNKNOWN` + status query/reconciliation |
| **Killing fallback by deleting B callbacks** | Loses outcomes of accepted transactions | Halt new routing only; preserve callbacks/ledgers |
| **Switching DB writer via DNS alone** | Two writers, split-brain data | Fencing, replication checks, DBA approval |
| **Serving stale for all data** | Wrong prices/permissions/balances/inventory | Data classification and freshness contracts |
| **Bypassing auth during IdP outages** | Unauthorized access | Fail closed; tested backup IdP |
| **Skipping TLS verification to reach B** | Drops transport security | Valid certs/SNI/mTLS, Security review |
| **Treating open circuits as recovered** | Customers still blocked | Timely valid completions / rejected ops |
| **Queue depth=0 means all done** | Dropped/DLQ items; customer outcomes unmet | Event IDs, oldest age, delivery state |
| **Green vendor status ⇒ immediate failback** | Primary still slow; induces flapping | Primary SLI under load, stable window |
| **No stop conditions** | Fallback causes a second incident | Hard stops on data/capacity/telemetry |
| **Untested control path under SSO loss** | Cannot toggle/abort when needed | Response-plane drills and emergency policy |
| **Uncoordinated multi-team edits** | Conflicting routing/circuit/quota changes | IC, change owners, one canonical log |
| **Verifying only synthetic 200** | False confidence on callbacks, data, capacity | End-to-end business checks and failure tests |
| **Comparing unmatched cohorts** | Falsely deems B better on easier traffic | Cohort/region/method splits and caveats |
| **Unapproved AI/runbook auto-toggles** | Exceeds authority, causes side effects | Human/approved automation governance |
| **Blaming the operator in postmortems** | Leaves missing controls unfixed | Blameless systemic analysis and retests |

## 42. Practice exercise: designing a bounded fallback

**Hypothetical system:** A booking platform includes Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, Notification Worker, plus **PSP-A/PSP-B and SMS-A/SMS-B**. Region A is primary; region B is standby with data replicas untested at peak traffic. Identity uses a SaaS IdP; on-call tools also depend on SSO. All numbers below are for training.

At 09:10, PSP-A p95 spikes to 7s while provider 2xx stays high; user-facing deadline is 5s. 90 payment transactions sit in UNKNOWN. Total volume is 600 logical checkout operations/sec, and PSP-B has 60 attempts/sec of verified headroom. Expected retry factor on B is 1.25 attempts/operation. UI still supports pay-on-arrival, though restricting prepaid needs Business Owner sign-off. Concurrently, Event Bus slows and SMS age climbs; IdP struggles with new logins during shift handoff.

### 42.1. Design and classification

1. Draw **Checkout → Payment Adapter → PSP-A**, the **PSP-B** fallback branch, and DNS/egress/IdP/DB/KMS/shared failure domains. Highlight shared edges not yet proven independent.
2. List **three invariants** for payments, three for bookings/slots, and two for identity/security.
3. Classify **`NEW_UNSENT`, `SENT_PENDING`, `CONFIRMED_SUCCESS`, `CONFIRMED_FAILURE`, `RECONCILING`**, explaining which may move to B.
4. Identify payment methods or request types **untested on B**, and why they must be excluded from eligibility.
5. Using illustrative modes F1–F4, pick a **safe degraded mode** if B fails readiness checks.
6. List system pieces that must stay active **after B stops accepting new operations**.

### 42.2. Calculating bounds and readiness

7. Compute theoretical max traffic share **ignoring bursts**: \(60 / (600 \times 1.25)\). Explain why this number is not the actual share to turn on right away.
8. List at least six B readiness checks across **capacity, quotas, credentials, TLS, callbacks, idempotency, data reconciliation, regional scope, and monitoring**.
9. Define **initial cohort**, max QPS, max concurrency, UNKNOWN risk budget, review cadence, and stop conditions.
10. Write a **policy YAML** with default DISABLED, eligible/excluded operations, states, limits, owners, audits, and exit plan.
11. Explain why configuring only `fallback_percent=10` is insufficient, even if average B headroom looks right.
12. Design a test for **routing stickiness across retries**, including two concurrent requests sharing one business operation ID.

### 42.3. Activation and urgent decisions

13. Draft a **decision record**: facts/hypotheses/unknowns, Business Risk Owner, Technical Owner, Data Owner, operator, verifier, expiry, and next checkpoint.
14. Outline canary → evaluate → hold/ramp → abort; state **immediate halt** criteria if duplicate charges appear.
15. If B telemetry drops mid-canary, explain the response under **no ramping without verification**.
16. If shared DNS breaks both A and B, does shifting to provider B make sense? State verification checks and safer alternatives.
17. If PSP-A status turns green while A payment p99 still misses deadlines, do you fail back right away? State criteria.
18. If the operator who toggled the flag goes off shift, write a handoff covering **policy version, expiry, pending A/B, owners, and stop conditions**.

### 42.4. Data, security, and post-processing

19. For the 90 UNKNOWN payments, describe **status queries, provider references, idempotency, order ledger reconciliation**, and duplicate prevention.
20. Evaluate promoting region B as **database writer** without fencing/replication proof; outline fail-closed/read-only options.
21. For slow SMS-A, design a fallback using durable queues and SMS-B/email per consent/contract without duplicates.
22. Under SSO failure, outline an approved backup **Incident Bridge/Runbook/PAM** path without stripping MFA/audits.
23. Design a dashboard covering **cohort good events, B rate/latency, operation route versions, pending reconciliation, queue age, and data freshness**.
24. Define **mitigated, recovered, closed**, separating fallback OFF from unresolved pending items.

### 42.5. Learning and acceptance

25. Design a tabletop with at least seven injects: **B quota cap, pending A UNKNOWNs, delayed callbacks, green provider status, lost telemetry, operator handoff, duplicate detected**.
26. Propose three action items with **owners, due dates, verification checks, and retest scenarios**, rather than “be more careful.”

**Self-check hints:** The theoretical share in question 7 is **8%** (\(60 / (600 \times 1.25) = 0.08\)) before burst/safety margins; real activation must stay at or below approved limits after accounting for margins, capacity, and confidence. Never assume “8%” is a standard threshold. Any operation already sent to A with unknown outcome **must never auto-route to B**. Stopping a canary does not stop B callback ingestion. DB writes need fencing and authoritative sources; identity fallbacks must preserve authentication and permissions. Dashboards must measure **final outcomes**, not just traffic share sent to B.

## 43. Competency acceptance checklist for bounded fallbacks

- [ ] Defined **journeys and business-success criteria** to protect, including timeliness and data correctness.
- [ ] Clearly distinguished fallback, failover, degraded mode, retry, circuit breaker, load shedding, and rollback.
- [ ] Listed **hard invariants** for payments, permissions, privacy, data, and journeys.
- [ ] Evaluated fallback paths **by failure domain**: DNS, egress, IAM, KMS, accounts, regions, DB, quotas, control planes.
- [ ] Tracked **VERIFIED/PARTIALLY_VERIFIED/NOT_TESTED/UNKNOWN** with environment, evidence, and `verified_at`.
- [ ] Plans define **eligible operations, excluded operations, and business-ID route stickiness** for side effects.
- [ ] Never routed **`UNKNOWN`/`SENT_PENDING`** transactions to another provider as if failed.
- [ ] Implemented **status queries, reconciliation, idempotency, webhook dedup**, and named data owners.
- [ ] Bounded **traffic share, absolute QPS, concurrency, regions/tenants, operation types, quotas, risk budgets, and duration**.
- [ ] Configured **`review_at`, `expiry`, cooldowns, switch limits**, and safe expiry behavior.
- [ ] Assigned **approvers, operators, verifiers, IC, domain owners**, and escalation paths if approvers are unreachable.
- [ ] Feature flags/routing policies carry **versions, audits, safe defaults, scoping, and convergence checks**.
- [ ] **Kill switches** enforce “stop new operations” without deleting callbacks or accepted work.
- [ ] Tracked operational states **NORMAL/READY/CANARY/RAMP/HOLD/ABORT/FAILBACK** with actors and timestamps.
- [ ] Preconditions check **contracts, credentials, TLS, quotas, capacity, data state, monitoring, and control paths**.
- [ ] Canaries use **sufficient samples/windows**, never treating one HTTP 200 as safety proof.
- [ ] Ramps advance only when **user outcomes, tail, capacity, data integrity, and telemetry freshness** pass.
- [ ] Hard stops cover **duplicate writes/charges, data inconsistency, quota breaches, out-of-scope traffic, lost audits/telemetry**.
- [ ] DB/region fallbacks verify **writer ownership, fencing, replication lag, RPO/RTO, schemas, and failback**.
- [ ] Identity fallbacks **preserve authorization/token verification/MFA/TLS**, using policy-compliant emergency access if needed.
- [ ] Cache/serve-stale applies only to **Data/Business Owner-approved data types and freshness bounds**.
- [ ] Queue/notification fallbacks preserve **durable events, dedup, ordering, DLQs, age, and delivery statuses**.
- [ ] On abort/ramp-stop, all accepted transactions/events retain **owners, callback paths, reconciliation, and retention**.
- [ ] Failback never relies solely on vendor status; primary has credible **user SLIs and data state** under load.
- [ ] Planned **draining, flag cleanup, emergency access revocation, reconciliation, communications, and handoffs**.
- [ ] Incident records hold **facts/hypotheses/unknowns, decision IDs, scope, policy versions, approvers, timestamps, stop conditions**.
- [ ] Customer messaging explains **restricted features, pending request statuses, and next update**, avoiding fabricated ETAs.
- [ ] Drilled at minimum **slow primary, B quota cap, UNKNOWN states, missing telemetry, broken fallback, hard failback**.
- [ ] Separated **tabletop pass** from real game-day evidence; marked **NOT TESTED** parts honestly.
- [ ] Blameless postmortems track **action owners, due dates, and retests** for fallback capability.

**Key takeaway:** Fallback is not a magic “switch to backup” button, nor a promise to stay green forever. Mature fallbacks specify **which path is permitted, for which operations, within which load and time bounds, who approves, what forces an abort, how old/new data reconcile, and when to return to normal**. Until those preconditions are verified, **controlled functional degradation or rejecting unsafe operations** protects users better. Declare mitigation and recovery only when **business outcomes, data correctness, backlogs, and residual risks** are observed and controlled.
