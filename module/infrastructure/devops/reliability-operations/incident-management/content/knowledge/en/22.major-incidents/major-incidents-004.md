# Prioritizing Across Multiple Affected Services and Business Journeys

During an active sales campaign, users begin encountering login errors, some checkout payments time out, and confirmation emails slow down. Simultaneously, the data team observes the transaction reconciliation queue climbing rapidly; one engineer suspects transactions are being retried multiple times. Four services flash red alerts. Identity wants to fix login first; Checkout wants to reroute payment providers; Messaging wants to scale up workers; Business demands immediate order-placement recovery before the campaign window closes.

If you rank strictly by **alert count** or **services labeled "important,"** the team may pour all its capacity into the wrong screen while missing irreversible data corruption risk. If you optimize purely for **immediate revenue**, the organization might push order volume higher while an idempotency bug risks double-charging users. If you try to "fix everything at once," concurrent changes to shared dependencies may improve one flow while breaking another.

The coordination question is: **which actions will reduce total harm the most while protecting user safety, data integrity, and still-healthy services?** That is the challenge of prioritizing across *multiple services and multiple business journeys*, not a contest over which team has the reddest dashboard.

This lesson belongs to the **Major Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command through investigation, mitigation, and recovery verification; it also develops emergency communications, blameless postmortems, runbook improvement, and drills. Here, the focus is **evaluating multiple impacted journeys concurrently, sequencing and allocating scarce resources on evidence, resolving cross-team conflicts, and reprioritizing as new facts emerge**.

> **Principle:** Priority is not a permanent ranking of services. It is a **point-in-time decision** grounded in known impact, credible risk, time sensitivity, inter-journey dependencies, available capacity, and option safety. Severe data, security, or hard-to-reverse risks may require immediate containment even when that service shows few 5xx errors.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **service health**, **journey success**, **incident severity**, **task priority**, **risk level**, and **production change sequence**.
2. Map relationships between business journeys, services, dependencies, and shared resources to spot cascading impacts or common causes.
3. Evaluate multi-dimensionally across affected users, journey criticality, data, safety, breadth, spread velocity, business timing, and recoverability.
4. Prioritize actions that block irreversible harm before optimizing easily visible dashboard metrics.
5. Analyze technical and business signals with **explicit denominators, scopes, and timestamps**, never conflating failed request counts with unique users or failed transactions.
6. Use an *impact and priority board* to present options, dependencies, owners, safety gates, expected impact, and reassessment checkpoints.
7. Allocate engineers, change approvals, capacity quotas, and communications when teams compete for shared resources.
8. Decide between fixing a shared dependency versus mitigating individual journeys, controlling overlapping changes and *blast radius*.
9. Design priority reassessment triggers following rollbacks, failovers, traffic surges, or new evidence.
10. Apply the framework to a multi-service scenario spanning login, checkout, orders, notifications, and settlement through exercises, checklists, and runbooks.

## 2. Why "Multiple Red Services" Is a Different Problem

A technical service usually represents just **one link** in a user's journey. One journey can traverse many services; one service can also serve many journeys. Consequently, alert volume **does not equal** affected users, and a service's standalone criticality cannot dictate response order alone.

Example:

| Service or Component | Observed Metric | Related Journeys | Common Misconception |
| --- | --- | --- | --- |
| `identity-api` | 30% `/login` requests failing | Login, unauthenticated checkout, Support portal | "Identity only affects login" |
| `checkout-api` | 18% `/checkout` timeouts | Ordering and payment | "Checkout must be root cause because 5xx is high" |
| `payment-gateway` | p99 latency rising | Payment, refunds, saving payment methods | "Provider is slow—reroute immediately without checking idempotency" |
| `order-service` | Order-processing queue backlog growing | Order creation, status updates, returns | "If HTTP 200 returned, every order processed fine" |
| `notification-worker` | Email queue backed up 20 minutes | Order confirmations, OTPs, security alerts | "Notifications are always low priority since they don't directly generate revenue" |
| `settlement-job` | Reconciliation incomplete | Accurate billing, refunds, ledger | "No 5xx alerts means not urgent" |

An `identity-api` failure can block both login and new-user checkout. Yet if `notification-worker` delivers login OTPs, delayed OTP delivery blocks the login journey itself even though HTTP errors sit elsewhere. **Priority must be judged by journey-level consequences, not service names.**

### 2.1. Multi-Service Failure Patterns

- **Single shared dependency failing:** Identity, DNS, DB primary, message broker, network edge, or cloud control plane causes symptoms across services.
- **Cascading problem:** Checkout retry storms saturate the DB, slowing Order and Support too.
- **Independent concurrent faults:** Payment provider slows down while email worker hits quota—no shared root cause required.
- **Secondary mitigation side effects:** shifting traffic to a backup region overloads its queues and databases.
- **Shared telemetry loss:** dashboards turn red because a collector dropped data or mislabeled metrics; real user impact unverified.
- **Mixed journey criticality on one service:** delayed marketing emails differ drastically from expired login OTPs or security alerts.

Therefore, the IC and Technical Lead (TL) need a **cross-cutting journey–service–resource view**, not alerts grouped by hostname.

## 3. Concepts to Separate Before Ranking

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Service health** | Is this component operating within measured bounds? | `checkout-api` 5xx = 18% over 2,000 requests/5 min |
| **Business journey success** | Are users achieving their intended outcome? | Rate of confirmed orders and valid payments dropped |
| **Incident severity** | Overall incident impact/risk tier per policy? | SEV-1 under hypothetical internal matrix |
| **Workstream/task priority** | Which investigation/action runs first to inform decisions? | P0 verify duplicate writes; P1 investigate timeouts |
| **Change sequence** | Which production change goes first, next, or holds? | Cap retries conditionally before switching providers |
| **Business criticality** | How vital is the journey in current context? | Checkout during a flash sale; login during morning peak |
| **Blast radius** | How widely could a fault or change spread? | Edge route change can impact all transactions |
| **Reversibility** | Can consequences of an error/action be undone cleanly? | Flipping a feature flag reverses more easily than schema rollback with new writes |
| **Confidence** | Which sources support the finding and how broad is coverage? | 300/400 requests carry runtime version labels |
| **Root cause** | What mechanisms and conditions contributed to the fault? | Do not conclude from timeout–rollout correlation alone |

**Overall incident severity is not a per-service ranking.** You may declare a SEV-1 major incident for disrupted checkout, containing a P0 data-integrity track, a P1 checkout recovery track, and a P2 notification-delay track. A P0 task does not automatically make an incident SEV-0.

**Investigation order is not always production change order.** SREs can inspect login and checkout simultaneously while permitting only one major change on the shared identity dependency at a time so outcomes stay measurable.

### 3.1. Highest Risk Is Not Always the Ugliest Dashboard

A settlement batch running with 0% 5xx yet exhibiting potential double settlement poses a **higher** financial and data-integrity risk than delayed order confirmation emails that can replay later. When hard-to-reverse consequences exist, **authorized containment/risk controls** come first rather than blindly boosting throughput to turn dashboards green.

Conversely, if the email worker sends auth codes or critical security alerts, delays block user access or heighten security exposure—carrying a completely different priority from promotional emails. **Within the same service, priority shifts by message class and journey.**

## 4. Mapping Business Journeys and Dependencies

A **journey–service dependency map** reveals which services touch multiple journeys and where changing shared dependencies poses broad risk. Use existing topology graphs, service catalogs, or a quick sketch during the incident; you do not need a spotless CMDB before making urgent decisions.

### 4.1. Illustrative Flow Diagram

~~~mermaid
flowchart LR
    U["Users"] --> L["Login journey"]
    U --> C["Checkout journey"]
    U --> R["Order tracking"]
    U --> P["Password recovery"]
    L --> ID["Identity API"]
    C --> ID
    C --> CO["Checkout API"]
    CO --> ORD["Order Service"]
    CO --> PG["Payment Gateway"]
    ORD --> MQ["Message Broker"]
    MQ --> NOTI["Notification Worker"]
    NOTI --> P
    P --> ID
    PG --> DB["Transaction Ledger"]
    ORD --> DB
    ID --> CACHE["Shared Cache"]
    CO --> CACHE
~~~

This is an **illustrative architecture**. Arrows indicate direct or indirect dependencies, not necessarily synchronous calls or universal ordering. Real systems may decouple login from checkout for existing sessions, offer backup OTP channels, or isolate caches.

### 4.2. Translating Services to Journeys

| Journey | Required Services | Fallback / Workaround | Priority Questions |
| --- | --- | --- | --- |
| **New-user login** | Identity, session store, possibly OTP/notification | Approved alternate auth method | Do all cohorts require OTP? How many are blocked? |
| **Authenticated checkout** | Checkout, Order, Payment, Ledger | Safe degraded mode if business permits | Can we isolate from login errors? Are in-flight transactions consistent? |
| **Unpaid order placement** | Order, inventory, checkout | Queue orders and confirm later if contract/policy allows | Does this risk duplicate orders or stuck inventory holds? |
| **Order status lookup** | Order, cache/read model | Read-only recent snapshot with stale warning | Could stale status mislead users or support decisions? |
| **Confirmation email** | Broker, notification worker, email provider | Controlled retry and in-app notice | Is metadata sufficient for exactly-once replay? |
| **Transaction reconciliation** | Ledger, settlement processor, queue | Authorized pause on risky writes; batch drain | Is there financial error or data-loss risk? |

Before prioritizing "fixing service X," ask **how many impacted journeys traverse X** and **whether fixing X could break another path**.

### 4.3. Finding High-*Leverage* Common Bottlenecks

A shared dependency carries high *leverage* when restoring it heals multiple journeys simultaneously:

- Restoring Identity helps login, new checkout, and Support portal.
- Fixing edge routing can restore both checkout and order status.
- Unblocking the broker eases backlog across notifications, orders, and analytics.

Yet high leverage does not automatically grant top priority. Touching a shared dependency can carry **huge blast radius, data-loss risk, and long execution windows**. A narrow fallback may protect users right away while another team diagnoses the common cause.

### 4.4. Conflict Between "Fixing Root Dependency" and "Saving a User Journey"

Suppose Identity fails for one cohort; Platform wants to restart the shared cache for a clean fix, yet restarting drops active sessions for healthy users. Meanwhile Checkout could let authenticated sessions continue via an approved safe bypass for immediate relief. The IC compares:

| Option | Benefit Scope | Risks | Preconditions Before Action |
| --- | --- | --- | --- |
| Restart shared cache | May heal multiple journeys if root cause | Drops sessions, spikes DB load, wipes volatile evidence | Cache owner + scope + warm-up/rollback/verification plan |
| Temporarily bypass cache for checkout | Protects a critical journey | Auth/consistency/security policy risks | Identity/Security Owner approves fallback |
| Roll back Identity service | Restores login if release-related | Schema/session compatibility, cross-region impact | Deployment/Identity Owner validation |
| Wait for further investigation | Avoids risky changes under uncertainty | Prolonged user impact | Timebox, owner, sources, cost of waiting |

No single option fits every system. What is required is a **decision record stating assumptions, authorized approvers, scope, and verification**.

## 5. Prioritization Dimensions: Impact, Risk, Time, and Mitigability

To prevent "whoever shouts loudest wins," evaluate journeys and actions against consistent dimensions.

### 5.1. Criteria Table

| Dimension | Practical Question | Evidence to Seek | Watch-Out |
| --- | --- | --- | --- |
| **Safety/integrity** | Risk of lost/duplicate/corrupt data, privilege abuse, or hard-to-undo harm? | Ledger/reconciliation, security audit, owner assessment | Do not wait for high request counts if credible severe risk exists |
| **Functional loss** | Are users completely blocked or merely slowed down? | Business success, synthetics, SLIs | HTTP 200 does not guarantee transaction success |
| **Scope** | How many users, transactions, tenants, regions, and key cohorts? | Cohort metrics, authorized unique counts, support | Do not equate request count with unique users |
| **Spread velocity** | Are errors accelerating, cascading, or eroding redundancy? | Burn rate, queue growth, saturation, failover health | Aggregate numbers can mask failing cohorts |
| **Time sensitivity** | Transaction cutoffs, expiring sessions, sale end, non-replayable deadlines? | Business calendar, cutoffs, queue TTL | Never invent speculative deadlines in decisions |
| **Reversibility** | If deferred, can consequences still recover safely? | Replayability, backup/ledger, idempotency | "We have backups" does not guarantee full integrity |
| **Dependency leverage** | Does one action help multiple journeys or just one branch? | Journey map, topology, traffic | Watch blast radius of shared changes |
| **Feasibility/effectiveness** | Is there a fast mitigation with clear safety gates and owner? | Runbooks, access, approvals, telemetry | Easiest option is not automatically effective |
| **Resources** | Available leads, capacity, quotas, backup regions? | Rotas, quotas, load estimates, vendor limits | Shifting load may overload another region |
| **Data confidence** | What is fact, hypothesis, or unknown? | E IDs, queries, UTC, scope, sample | Never infer causality from correlation |
| **Commitments** | SLAs, contracts, vulnerable user groups? | Authorized Business/Legal/Support owners | Never trade away one group's safety for louder stakeholders |

Apply criteria together rather than **summing everything into a single magic score**. Data integrity, safety, and legal/contractual mandates act as **mandatory constraints**, not variables offset by revenue.

### 5.2. "Safety Gates → Journey Impact → Options" Model

A practical three-layer prioritization flow:

1. **Safety gates:** identify non-negotiable hazards (financial loss/bad transactions, data loss, security/privacy, user safety, legal compliance). Where credible risk exists, assign an owner and containment gate before running load-increasing changes.
2. **Journey impact:** identify which journeys are most blocked, their scope and urgency—especially where users have no workaround.
3. **Action options:** compare candidates against real resources and permissions: objective, benefit, blast radius, duration, reversibility, dependencies, and verification.

This order **does not freeze safe mitigations until data forensics finishes**. Safe mitigations run alongside reconciliation. Just never crank up retries blindly while double-settlement risk remains unmanaged.

### 5.3. Hard Gates Differ from Soft Criteria

**Hard gates** are safety requirements that cannot be skipped when policy and risk owners demand them:

- Owner verifies idempotency before rerouting in-flight payment transactions.
- Never roll back schemas/data without checking compatibility and recovery paths.
- Never paste raw tokens/PII into the war room; security access follows procedure.
- Never boost throughput on a path suspected of corrupt writes without risk controls.
- Never shift 100% traffic to a region without checking capacity and data locality limits.

**Soft criteria** help rank and re-rank options: error frequency, user count, grounded recovery estimate, business deadlines, staffing, and ease of rollout. Organizations weigh these differently; anchor every criterion to real policies and services.

### 5.4. Never Let a Composite Score Mask an Uncompensable Risk

A 1–5 rubric for "impact, confidence, ease" structures discussion, yet **must not auto-pick actions** if 5 points of revenue outweigh 1 point of data-loss risk. When scoring:

- State its purpose clearly (structuring debate, never replacing approvals).
- Enforce hard gates and domain-owner safety vetoes.
- Display individual dimensions and uncertainty, not just a sum.
- Refresh scores on new evidence; never treat scores as static truth.
- Record trade-offs accepted by IC/Business/Data/Security Owners.
- Check fairness for small cohorts facing severe harm.

**No universal formula fits all services:** priority policy must reflect each organization's real consequences and commitments.

## 6. Measuring Impact When Multiple Journeys Fail Together

### 6.1. Measure by Journey Before Aggregating

Dashboards should separate **technical SLIs** from **business journey outcomes**:

| Journey | Experience Signal | Supporting Technical Signal | Scope to Record |
| --- | --- | --- | --- |
| Login | Successful logins; sessions created/refreshed | Identity 5xx, token-issue latency | Region, auth method, cohort |
| Checkout | Confirmed orders & valid payments | 5xx, p95, gateway latency | Route, payment method, tenant, region |
| Order creation | Accurate orders created, zero duplicates | Order API errors, queue age | Channel, inventory, transaction window |
| Confirmation email | Critical notifications delivered/accepted | Queue lag, provider failures | Message class, TTL, priority |
| Reconciliation | Consistent ledger, owned pending items | Settlement jobs, mismatch count | Batch/cutoff, authorized account scope |

When one transaction crosses multiple services, **avoid double-counting impact**. For example, 100 failed checkouts may emit 100 Checkout errors and 100 Payment timeouts—not 200 failed transactions. Correlate with authorized transaction/session/journey IDs.

### 6.2. Error Rate Alone Fails When Denominators Shift

Suppose pre-mitigation `checkout-api` handles 1,000 req/min at 20% error (200 errors/min). Post-shift, the source receives 100 req/min at 2% error (2 errors/min). That shows **improvement at the source**, not proof the other 900 req/min succeeded. Verify where traffic went and whether it succeeded or dropped.

Similarly:

- A flat email queue may mean producers stopped publishing rather than workers recovering.
- Falling login attempts may mean users gave up rather than stability returning.
- A service SLO stays green if budget ignores edge-dropped requests.
- "No double charges seen" proves nothing if reconciliation hasn't run or logs are sampled.

### 6.3. Distinguish Requests, Transactions, and People

| Quantity | Meaning | Common Mistake |
| --- | --- | --- |
| HTTP requests | Requests matching query/filter & window | Calling them "customers" |
| Journey attempts | User tries to complete a flow | Equating with final transactions |
| Unique sessions/users | Distinct entities per identity method | Ignoring PII rules and multi-device users |
| Payment transactions | Transaction IDs/idempotency keys & outcomes | Counting retries as separate transactions |
| Orders | Real orders in source of record | Equating order API 200 with settled payment |
| Notifications | Message IDs & delivery/acceptance states | Assuming provider acceptance means user saw it |

User-level reconciliation requires proper methods and permissions. In shared incident docs, log **aggregates, scope, filter method, and Evidence IDs** rather than copying PII or credentials.

### 6.4. Role of SLOs and Error Budgets

SLO burn rate shows how quickly an indicator degrades across windows, guiding **urgency** and projected exhaustion. Never feed burn rates into a mechanical formula trading off revenue, data risk, and fairness. Services hold different SLOs and budgets; fast burn might stem from a tiny request slice.

Where user-journey SLOs exist, prefer them as closer to real impact. Otherwise combine business outcomes, synthetics, tickets, and technical SLIs while logging telemetry gaps for postmortem.

### 6.5. UTC Windows and Signal Lag

Payment stats lag behind batch settlements; Support tickets arrive late; metrics aggregate in buckets; vendor status pages lag reality. Every metric needs:

- Indicator name and source.
- Query/filter and numerator/denominator definitions.
- UTC window and report generation time.
- Region/route/cohort/version.
- Coverage/sampling/ingestion lag.
- Measurement caveats and remaining unknowns.

Stale values must not dictate priorities once **conditions shift or the source loses credibility**.

## 7. Building an *Impact & Priority Board* for Shared Visibility

Scribe/Business Lead can keep a journey summary board alongside the action board. Avoid stuffing too much detail into one table; **every row should show the IC what needs a decision**.

### 7.1. Sample Board

| Journey / ID | Scope and Impact | Primary Risk | Current Priority | Owner | Proposal / Blocker | Review |
| --- | --- | --- | --- | --- | --- | --- |
| **J1 Login** | 35% login attempts failing in sg, EU unknown | Users locked out; shared identity | High P1, verify cohorts | Identity Lead | P01 flag rollback, check session safety | 10:18Z |
| **J2 Checkout** | 22% attempts incomplete in sg | Revenue & retries; possibly tied to J1 | High P1, parallel with identity | Checkout Lead | P02 route fallback, needs Payments owner | 10:18Z |
| **J3 Settlement** | Double charge unconfirmed; retry queue growing | Transaction integrity, hard-to-reverse harm | **P0 safety investigation/containment** | Payments/Data Lead | Reconcile and place guards per policy | 10:13Z |
| **J4 Order status** | Some status updates delayed | Users see stale status | P2 if zero data harm | Order Lead | Read-only tracking, update Support | 10:30Z |
| **J5 Email confirmation** | Queue lag 20m, message classes unsorted | May include critical emails | P1 if OTP/security; P2 if routine confirmations | Messaging Lead | Classify queue by message class/TTL | 10:23Z |

Data and priority tags here are **hypothetical**. J3 being "P0" does not automatically shut down all settlement: Data/Business Owners assess the right control—such as pausing a faulty worker, capping retries, or conditional monitoring per runbook.

### 7.2. Adding Confidence and Expected Effect

Useful extra columns:

- `impact_confidence`: CONFIRMED/PARTIAL/REPORTED/UNKNOWN.
- `trend`: WORSENING/STABLE/IMPROVING/UNVERIFIED.
- `hard_gate`: data, security, approvals needed before production changes.
- `resource_conflict`: shared SRE, region/provider quota, or DB.
- `option_eta_confidence`: confidence in *execution duration* if known—never a recovery ETA promise.
- `expected_user_benefit`: which journeys/cohorts stand to improve.
- `next_decision_at_utc`: when IC locks or reviews next.

Timestamp every board refresh. A 30-minute-old board can mislead worse than explicitly writing UNKNOWN while impact evolves rapidly.

### 7.3. Rows Requiring Immediate Interrupt

If WS-DATA finds credible ongoing double settlement, the IC does not wait for J3's scheduled review—**data risk escalates immediately** via the proper track. If login recovers while checkout degrades in another region, recalculate priorities; never keep J1 pinned at the top simply because it was declared first.

### 7.4. Never Treat the Board as Auto-Approval

A `P0` or `APPROVED` cell is a **status record**, not an IAM grant, change-control bypass, or license to override Data/Security approvers. Cross-cutting actions require explicit D/A records with decision owners and prerequisite evidence.

## 8. Prioritizing Shared Dependency Recovery vs. Individual Service Mitigation

Multi-service major incidents typically pursue two parallel tracks:

1. **Stop amplification and stabilize shared foundations:** protect DB, broker, identity, network, shared providers.
2. **Rescue critical journeys safely:** bounded failover, degraded mode, queue buffering, feature-flag rollback, conditional traffic shifts.

The distinction lies in **separating harm-prevention actions from capacity-restoration actions**.

### 8.1. Example: Retry Storm from Checkout into Database

Checkout times out, so clients/apps retry. DB connections surge, slowing Order and Support. Different leads propose:

- Checkout Lead: raise retry attempts to "help checkouts succeed."
- DB Lead: enlarge connection pools across the board.
- Reliability Lead: curb retry amplification per runbook, cap concurrency, protect DB.
- Business Lead: if too risky, hold transactions under a clear pending state instead of double-writing.

Without knowing idempotency and DB saturation, **increasing retries and pools can amplify the cascade**. Usually **stopping behavior that degrades a shared dependency** comes first, though the exact control (backoff, circuit breaker, load shedding, queueing) must follow real architecture/runbooks and owner approval.

### 8.2. Do Not Fix One Service by Quietly Shifting Harm Elsewhere

| Measure | What It Helps | Where It May Harm | Mandatory Check |
| --- | --- | --- | --- |
| Shift Checkout to provider Q | Cuts provider P timeouts | Q capacity, fees, idempotency, regional limits | Actual split, success, duplicate risk, queue |
| Fail over Identity to another region | Restores login | DB/session replication lag, destination overload | Login success, session validity, region RPS |
| Scale notification workers | Drains backlog | Provider rate limits, DB load, duplicate sends | Message IDs, delivered outcomes, provider quota |
| Raise DB connections | Cuts pool waits if pool starved | Exhausts DB server connections, hits other services | DB utilization, errors, locks/queues |
| Disable a new feature | Removes risky code path | Loss of functionality or altered business flow | Effective variant, downstream outcomes |
| Read-only mode | Protects integrity when writes unsafe | Temporarily blocks write journeys | Fallback definition, user message, data state |
| Authorized pause of settlement job | Stops multiplying bad records | Delays settlement/capture | Risk owner, backlog, safe replay plan |

An option fits when **its risks are lower than ongoing harm**; never default to "whatever is easiest to click" as top priority.

### 8.3. Risk-Based Selection Diagram

~~~mermaid
flowchart TD
    A["Multiple journeys/services degrading"] --> B["Map shared dependencies and user impact"]
    B --> C{"Risk of data loss/corruption, security, or hard-to-undo harm?"}
    C -- "Yes" --> D["Domain owner assesses immediate containment/safety gate"]
    C -- "No / controlled" --> E["Compare impact, timing, leverage, and feasibility"]
    D --> E
    E --> F{"Safe, high-leverage shared dependency fix available?"}
    F -- "Yes" --> G["Propose scoped change + approvals + multi-journey verification"]
    F -- "Unclear" --> H["Protect critical journey via bounded fallback/degraded mode"]
    G --> I["Remeasure all journeys, traffic, and backlog"]
    H --> I
    I --> J{"Risks still high or impact spreading?"}
    J -- "Yes" --> B
    J -- "No" --> K["Handoff, monitor, de-escalate per policy"]
~~~

This diagram outlines discussion logic. **Assessing data risk never justifies stalling safe user-rescue steps**; tracks run in parallel when ownership and authority are clear.

## 9. Sequencing Actions with Dependencies and Resource Contention

Sound sequencing weighs **prerequisites, concurrent change hazards, and staffing contention**. If WS-IDENTITY and WS-CHECKOUT both need the same Platform SRE, the IC asks which action relieves more journeys, which can be delegated, and whether one change must land first to make the next safe.

### 9.1. From Priority Board to Action Sequence

| Step | Objective | Parallelizable Work | Actions Requiring Coordination |
| --- | --- | --- | --- |
| **0. Command/safety** | IC, timeline, P0 risks, and authority set | Read-only queries, impact segmentation, support updates | Containment/data integrity if major risk |
| **1. Stop amplification** | Prevent retries/saturation from compounding harm | Measure DB/queues, check versions/flags | Lock limits/circuit breakers/throttles per authority |
| **2. Restore critical paths** | Improve highest-impact user journeys | Identity/App/Network stream checks | One major change on shared resource with stop rule |
| **3. Verify side effects** | Confirm which flows healed vs. still fail | Synthetics, business reconciliation, Support feedback | Expand scope once conditions hold |
| **4. Drain backlog & secondary** | Clear delays, reconcile pending transactions | Notification workers, read-model repair | Never exceed recovering system quotas |
| **5. Postmortem/cleanup** | Return system to sustainable steady state | RCA, runbooks, telemetry fixes | Long-term changes via normal policy |

This is **not a rigid sequence for every outage**: some systems must restore identity before payments work, or a safety gate halts a batch ahead of everything else. Each step simply structures IC choices.

### 9.2. Actions with Before–After Dependencies

Example:

- P01: scale notification workers **only** after DB/broker headroom is verified safe.
- P02: shift payment traffic **only** after provider Q capacity and idempotency pass approval.
- P03: roll back Checkout **only** after schema/version compatibility is verified.
- P04: fail over Identity **only** after session/replica consistency and security controls are ready.

Write conditions onto the *dependency/action board*, never solely inside two leads' heads. Under severe time pressure, choose a smaller, reversible, pre-authorized step instead of waiting on a sweeping risky plan.

### 9.3. Do Not Confuse *Work in Progress* with *Progress*

Five streams "investigating" does not prove forward motion. Every stream needs a concrete question, evidence target, owner, and update timestamp. When stalled, report blockers and reallocate effort to current priorities rather than keeping streams busy out of inertia.

### 9.4. Action States to Prevent Overlapping Changes

| Action ID | Scope | State | Owner | Prerequisite | Verification |
| --- | --- | --- | --- | --- | --- |
| A01: cap checkout retries | checkout/prod/sg/cohort C1 | PROPOSED | Checkout Lead | SRE/Payments idempotency/availability check | Retry RPS, success, DB load |
| A02: shift 10% provider | checkout/prod/sg | BLOCKED | Network Lead | Q capacity and Payments approval | Route split, double settlement, SLIs |
| A03: roll back Identity | identity/prod/sg | ON_HOLD | Identity Lead | Session compatibility, security review | Login success, token/session health |
| A04: scale notification workers | notification/prod/sg | DEFERRED | Messaging Lead | Broker/DB headroom, OTP classification | Queue age by message class |
| A05: reconcile transactions | payment ledger/read-only | ACTIVE | Payments Lead | Data access, valid window and source | Accurate transaction & pending counts |

The IC assigns **one technical execution owner per action** and one verifier. Never change `ON_HOLD` to `APPROVED` simply because a team asked; require authorized approval and audit.

## 10. Allocating Scarce Resources Across Services

An org might have three on-call SREs while four workstreams want them. Only one Database Specialist knows safe failover; the backup provider has strict throughput caps. Thus "service priority" must translate into **assigning people, approvals, capacity, and execution windows**.

### 10.1. Identifying Shared Resources

| Resource | Common Contention | Coordination Rule |
| --- | --- | --- |
| **SRE/On-call** | Identity and Checkout both want SRE checks/fixes | Assign independent verifier, match tasks to skills; page backups |
| **DB/Data Owner** | Settlement needs reconciliation; Order wants bigger pools | Protect data correctness & shared DB ahead of load-adding tweaks |
| **Network/Edge Owner** | Login and Checkout both want failover | Sequence, scope, and monitor destination region |
| **Backup region** | Two services shift load into tight headroom | Capacity plan, staged traffic, stop conditions |
| **Payment provider quota** | Checkout retries compete with capture/settlement | Policy admission control rather than unbounded retries |
| **Message broker** | OTPs and confirmations share one queue | Classify messages, TTL, and priority instead of blind FIFO |
| **Approval authorities** | IC needs Data/Security/Change approvers | Escalate to right people; never treat shell access as policy approval |
| **Customer comms channel** | Multiple teams want separate notices | Comms consolidates status by journey and scope |

### 10.2. Allocating Around Non-Deferrable Work

Suppose only two SREs hold emergency production rights:

- **SRE A** acts as Verification Owner watching login/checkout and keeping independent evidence during rollouts.
- **SRE B** handles shared infra affecting multiple journeys; service owners execute team-specific tasks within their rights.
- **Payments/Data Lead** engages immediately to assess duplicate/lost transaction risk before widening retries or routing.
- **Identity and Checkout Leads** run parallel read-only checks and submit scoped proposals without waiting on IC per query.
- **Backup/Duty Manager** pulls extra responders as needed and protects coverage for unaffected services.

This allocation is dynamic. If evidence shows an action causes double settlement, the IC **reallocates immediately**, potentially pausing notification tuning to protect data.

### 10.3. Deferred Decisions Must Have Owners and Callback Triggers

Good example:

> "WS-NOTIFICATION is deferring worker scaling while WS-DATA controls ledger risk and broker shows saturation. Messaging Lead continues monitoring queue age by message class; if OTP or security alerts exceed TTL, interrupt IC immediately. Re-evaluate at 10:30 UTC. Cause of delay unconfirmed."

Never dismiss "email isn't critical" broadly; **delayed OTPs can directly break login**, whereas promo emails can wait. When deferring, log potential impact, monitoring owner, and review deadline.

### 10.4. Limiting WIP and Protecting Healthy Systems

When five workstreams want production changes, the IC can cap **concurrent major changes on shared resources** to preserve causal visibility and avoid doubling blast radius. You need not cap safe read-only checks. If emergency parallel changes are unavoidable, document rationale, owners, timing, scope, and attribution limits.

## 11. Resolving Priority Conflicts Between Service Owners and Business Owners

Identity Lead wants immediate rollback for login. Checkout Lead wants provider switch to save orders. Data Owner demands idempotency checks before raising throughput. Security Lead may need token revocation yet fears breaking login if configs drift.

**This is a conflict of sequencing, risk, and decision authority**, not a vote on which team is "right."

### 11.1. Roles and Authorities

| Role | Priority Responsibility |
| --- | --- |
| **Incident Commander** | Hold multi-journey view, sequence, owners, resources, reviews, update cadence |
| **Technical Lead** | Compare options/constraints, dependencies, feasibility, rollback, verification |
| **Business/Journey Owner** | Define business value/impact, deadlines, acceptability of degraded modes |
| **Service/Platform Owner** | Assess technical risk and execute within service authority |
| **Payments/Data Owner** | Enforce transaction integrity, reconciliation, and safety gates |
| **Security/Privacy Lead** | Enforce specialized security/privacy controls and coordinate availability |
| **Verification Owner** | Measure recovery on real journeys beyond health checks/deploy jobs |
| **Scribe/Communications** | Log decision rationale and issue audience-approved updates |

The IC **never substitutes** for Data, Security, Business, Change approvals, or IAM access. When an action touches multiple domains, the IC convenes the right approvers and locks order within IC authority.

### 11.2. Conflict Resolution Workflow

1. **Name the exact contention:** shared on-call, shared DB, shared traffic target, timing, or shared data risk.
2. **Require scoped data:** journey outcome, numerator/denominator, UTC, cohort, source, confidence.
3. **Clarify safety gates:** which actions cannot run before approvals/evidence?
4. **Compare options:** expected benefit, leverage, blast radius, reversibility, capacity, timing, risk owner.
5. **Choose a conditional sequence:** one narrow change first with others `ON_HOLD`, or tightly controlled parallel steps if essential.
6. **Log decision ID:** who locked it, why, unchosen options, owners, stop rules, review time.
7. **Update all streams:** unselected teams keep valuable work—measuring, prepping fallbacks, watching risks.
8. **Remeasure:** new evidence may flip priorities; never cling to an outdated ranking.

### 11.3. Auditable Decision Example

~~~yaml
incident_id: INC-20261014-226
decision_id: D07
decided_at_utc: "2026-10-14T10:25:00Z"
decided_by_role: Incident Commander
priority_order:
  - "Contain credible duplicate-payment risk under Payments/Data policy"
  - "Restore safe login for affected cohort via scoped mitigation"
  - "Improve checkout with provider fallback after capacity/idempotency gates"
on_hold:
  action_id: A04
  reason: "Notification scaling may increase load on recovering broker"
  re_evaluate_if: "OTP/security messages exceed delivery/expiry threshold"
resource_allocation:
  verification: "On-call SRE A"
  shared_platform: "On-call SRE B"
  data_integrity: "Payments Lead"
required_approvals:
  - "Payments/Data Owner before rerouting in-flight transactions"
  - "Identity Owner before auth rollback"
evidence_ids: [E03, E08, E12]
unknown_ids: [U01, U03, U06]
next_review_at_utc: "2026-10-14T10:35:00Z"
comms_owner_role: Communications Lead
state: DECIDED
~~~

All IDs, timestamps, and priorities are **hypothetical for learning**. This record documents coordination sequencing; it neither grants production permissions nor certifies prerequisites are met.

### 11.4. When Consensus Does Not Exist

- **Disagreement over facts:** assign a differentiating test—never vote on root cause.
- **Disagreement over authority:** escalate to the rightful approver—never use "IC said so" to override policy.
- **Disagreement over business value within safety bounds:** IC consults Business/Journey Owner and logs the trade-off.
- **Urgent risk with missing data:** choose containment or a narrow, reversible runbook option; log uncertainty and review early.

Dissenters retain a duty to bring new risk evidence to the IC. **Safety dissent is not defiance**, and initial priorities are never set in stone.

## 12. Never Let Small Cohorts or Non-Revenue Journeys Be Forgotten

A 2% system-wide error rate can conceal a small tenant suffering **100% failure**. Users relying on a specific auth method may lack any fallback. A journey generating zero direct revenue can govern critical security or data access.

### 12.1. Segment Before Comparing

| Segment | What to Check |
| --- | --- |
| Region/zone | Is any region totally down while global totals look healthy? |
| Tenant/contract | Is a heavily impacted cohort bound by special commitments? |
| Journey stage | Login, checkout, capture, settlement, refund, recovery—where does it fail? |
| Client/method | Mobile, web, API, OTP, old/new sessions, accessibility cohorts |
| Time window | Transaction cutoffs, notification schedules, expiring sessions, sale windows |
| Data integrity/security | High risks that revenue cannot quantify? |
| Shared resource | Does an option push errors onto another cohort or backup region? |

In shared reports, use safe aggregates; never paste PII or sensitive attributes into priority tables just to clarify cohorts.

### 12.2. Prioritize Beyond "How Much Money Is Lost"

Estimated revenue can inform business impact, yet **must never automatically offset** data loss, safety, security, user rights, or mandatory compliance. A small group locked out of critical accounts can outweigh slight latency on a high-traffic feature.

### 12.3. Degraded Mode Must Clearly State What Is Permitted and Prohibited

If policy permits accepting orders in "pending confirmation" during a gateway outage, verify: accurate UI status, no duplicate order creation, no improper funds capture/hold, clear backlog owner, timeout/retry limits, and proper policy approver. Never use "degraded mode" to bypass authorization, fake successful payments, or drop transaction audit trails.

## 13. One Incident with Multiple Symptoms vs. Two Independent Incidents

Not every service turning red together shares a root cause. Shared DNS/Identity can trigger cascades; equally, an email provider outage can coincide independently with a checkout bug.

### 13.1. When One Unified Incident Helps

- Shared user journeys or shared dependencies.
- Changes to service A directly affect service B.
- A unified recovery plan and stakeholder messaging need alignment.
- Credible evidence of cascade/interaction—or uncertainty where conflicting actions must be prevented.

A unified incident must still **maintain separate hypotheses and evidence refs per branch**; never claim a "shared root cause" solely from close timestamps.

### 13.2. When Multiple Incident IDs Plus Shared Resource Coordination Are Needed

- Two independent faults with separate service owners and user impacts.
- A security/privacy incident requiring segregated records and authorities.
- Distinct status/communications needs competing for shared SRE/Network Owners.

Here, run **one IC per incident** with a Duty Manager/Program Coordinator arbitraging shared staff and capacity. Single point of command applies **within an incident's scope**; never cram two unrelated outages together just to reduce war rooms.

### 13.3. Avoiding Correlation-Equals-Causation Errors

Suppose both `checkout-api` and `notification-worker` fail post-release, yet one hit a permission error and the other hit a provider rate limit. Without shared evidence, rolling back a shared module across both could break healthy paths. Have the Technical Lead record observations, hypotheses, and differentiating checks before proposing changes.

When merging incidents, preserve prior timelines and decisions and log command transfer time; never erase history. When splitting, assign liaisons between ICs to prevent conflicting commands on shared resources.

## 14. Communicating Status by Journey, Not Service Lists

Customers rarely know internal service names. They want to know **whether they can log in, place orders, pay, or receive notifications**, which transactions need monitoring, and when the next update arrives.

### 14.1. IC Command Brief

~~~text
[PRIORITY / IMPACT UPDATE]
Incident: INC-20261014-226
At UTC: 2026-10-14T10:30:00Z
Mode: MAJOR_ACTIVE (hypothetical policy)

J1 LOGIN:
  Elevated failures in sg cohort; actual recovery not yet verified.
J2 CHECKOUT:
  Completion degraded; provider fallback proposal on hold for safety.
J3 SETTLEMENT:
  Reconciliation U01 active; no conclusion on duplicate settlements.
J4 NOTIFICATIONS:
  Backlog high; Messaging Lead separating OTP from confirmations.

TOP RISK:
  Retry amplification / potential data inconsistency; Payments Owner engaged.

PRIORITIES:
  Safety containment, safe login recovery, scoped checkout mitigation.
  Noncritical notification scaling deferred; re-evaluate if OTP expiry.

DECISIONS / ACTIONS:
  D07 defines sequence; A02 pending approvals; E20 verification planned.

NEXT:
  IC review 10:35 UTC; stakeholder update 10:40 UTC.
~~~

Command briefs should link E/D/A/U IDs to authorized stores without copying ledger PII or secrets. If data conflicts, log the discrepancy and owner rather than picking a convenient story.

### 14.2. Sample Internal Update

> "10:30 UTC — Login and checkout in prod/sg remain degraded within observed scope. Payments is prioritizing checks for inconsistent retry transactions before widening backup payment routing; Identity Lead is preparing a conditional rollback to restore login. Notification queues are backlogged; Messaging Lead is assessing impact on OTPs and critical alerts while routine order confirmations track separately. No common root cause confirmed. IC will reassess priorities at 10:35 UTC or immediately upon new risk."

### 14.3. Customer-Facing Update

> "We are working on an issue where some users are experiencing difficulties logging in or completing checkout. We are reviewing transaction states generated during this window, and some confirmation messages may be delayed. Engineering is applying mitigation steps and will share verified updates on our official status channel."

This is **illustrative phrasing**—do not publish without verified scope and approvals. Never claim "no duplicate transactions" prior to reconciliation, or "email is only slightly delayed" if expiring OTPs sit inside that queue.

### 14.4. Avoiding One Blanket ETA Across All Services

Login may recover before Checkout; Settlement and Notifications may drain backlogs afterward. A **status update checkpoint** is not a **recovery ETA**. Communications Lead should report status per journey using policy terms like `MONITORING`, `RECOVERED_VERIFIED`, and open follow-ups rather than a premature "all systems operational."

## 15. Re-evaluating Priorities and Stepping Down Emergency Mode

Initial priorities reflect **evidence at that moment**. Post-rollout or post-failover, another service can become the bottleneck; discovering expiring OTPs inside the queue may force bumping notification priority from secondary to blocking.

### 15.1. Signals That Immediately Shift Order

| New Signal | Priority Implication |
| --- | --- |
| Credible double settlement or data corruption | Safety gate, immediate Data Owner containment/evaluation |
| New region degrading | Blast radius and shared-fix leverage change |
| Failover breaks another service | Review action sequence, stop/backout |
| Small cohort failing 100% hidden by aggregate | Initial scope/severity underestimated |
| Login recovers while checkout completion stays low | Shift effort to remaining bottleneck |
| OTP or security alerts exceeding useful TTL | Notifications become a blocking journey |
| Destination provider near quota or DB saturating | Stop scaling traffic/workers if cascade threatens |
| Metric used to rank had bad time/cohort filter | Re-evaluate entire rationale and comms |
| Essential evidence nearing retention expiry | Prioritize authorized snapshot/capture in scope |
| Approaching payment cutoff or business window | Time-based consequences shift |

### 15.2. Decision and Reprioritization Loop

~~~mermaid
flowchart TD
    A["Measure per-journey impact"] --> B["Assess safety gates, confidence, dependencies"]
    B --> C["Compare options and shared resources"]
    C --> D["IC + approvers lock sequence, owners, checkpoints"]
    D --> E["Execute within authority, scope, stop rules"]
    E --> F["Verify per journey and downstream effects"]
    F --> G{"Is impact/risk still changing?"}
    G -- "Yes" --> A
    G -- "Insufficient data" --> H["Owner gathers safe evidence"]
    H --> A
    G -- "Stable / controlled" --> I["Release streams, hand off, follow-ups"]
~~~

This does not require answering every question before saving the service. Read-only checks, comms, and safe mitigations run in parallel. Any new P0 event triggers an **immediate** review rather than waiting for the clock.

### 15.3. What to Log When Priorities Change

- Old/new priority and UTC timestamp.
- New Evidence IDs, limitations/sample sizes/scope.
- Reason for upgrade/downgrade, deferred options, unresolved risks.
- Decision owner and authorized approvers.
- Reassigned streams/resources and incoming ACKs.
- Running actions to pause/continue, verification plan, and stop conditions.
- Whether stakeholder messages require updates or corrections.
- Next review time or reopening trigger.

Never erase old priority history to make the postmortem look like the team "knew from the start." Judge decisions by **information available at that time**, free of hindsight.

### 15.4. De-escalation Does Not Mean All Consequences Have Vanished

Before ending major-response mode, the IC verifies:

1. **Critical journeys** in scope meet runbook recovery criteria—not just lower HTTP 5xx.
2. Source/destination traffic, counts, and denominators are valid; synthetics and business outcomes verified.
3. Retries/queues/backlog/settlement and data sit in a safe state or under an authorized tracking owner.
4. Shared dependencies/backup regions remain stable across the policy window.
5. Any Security/Privacy risks are actively managed inside their dedicated track.
6. Workstreams and incoming shift ACKed; evidence retention/ACLs valid; stakeholder updates clear.
7. Postmortem unknowns have owners, review dates, and closure criteria.

**De-escalating major mode** and **resolving the incident** can be separate timestamps. Never demand perfect root cause before safe restoration, yet never use `RESOLVED` to mask an uncontained data risk.

## 16. End-to-End Scenario: Login, Checkout, OTP, and Settlement Degrading Together

The scenario below is **purely hypothetical** to practice multi-service prioritization. Thresholds, counts, times, service names, and matrices are not standards for real production systems.

### 16.1. Context and Initial Signals

On 2026-10-14, an e-commerce platform runs a sales campaign ending at 11:30 UTC. New users must log in to pay; users with valid sessions can proceed directly to checkout. Some flows require OTPs sent via the notification provider. Checkout uses payment provider P with backup provider Q under separate quotas. Identity, Checkout, Order, Notification, and Settlement share a common database and message broker at certain steps.

| UTC | Observation | Evidence ID | What Is *Known* and Limits |
| --- | --- | --- | --- |
| 09:56 | CD job identity v4.2.1 reports complete | E01 | Job complete; actual serving unverified |
| 10:00 | New payment routing rule published for cohort C1 | E02 | Publishing does not prove which requests received rule |
| 10:03–10:08 | Login failures 30% of 1,200 attempts in sg/5m | E03 | 360 failed attempts in filter; not 360 unique users |
| 10:04–10:09 | Checkout noncompletion 24% of 800 attempts in sg/5m | E04 | 192 failed attempts per business def; may overlap J1 users |
| 10:06 | OTP queue age exceeds 8m on one message class; hypothetical TTL 5m | E05 | OTPs may arrive expired; must check real login path |
| 10:07 | Settlement retry queue climbs; Support reports possible repeat payment attempts | E06/E07 | Risk needs investigation; **double settlement unconfirmed** |
| 10:08 | Shared DB connections rise, broker backlog rises | E08 | Unclear if cause or retry consequence |
| 10:09 | IC declares major incident per hypothetical policy | D01 | Coordination decision, not RCA conclusion |
| 10:10 | Provider P latency elevated in sampled traces | E09 | Single-source signal; does not prove P caused all errors |
| 10:11 | Two streams propose Identity rollback and provider failover | P01/P02 | Both proposals unapproved |

Specifically, E03 and E04 **must not be summed** into "552 distinct failing customers," since one person may retry login and checkout repeatedly. Nor can E05 be dismissed as "regular emails 8 minutes slow": if those messages are OTPs with a 5-minute TTL, they directly block login.

### 16.2. First Step: Build an Impact Map Instead of Chasing Alerts

IC triggers parallel verification tracks:

| Workstream | Owner | Immediate Question | Deliverable |
| --- | --- | --- | --- |
| WS-IMPACT | SRE Verification Lead | Login/checkout success by cohort, RPS, target region, overlap? | E10 journey impact map |
| WS-IDENTITY | Identity Lead | Errors tied to runtime version/flag/session state? | E11 + P01 |
| WS-PAYMENT | Checkout/Network Lead | Where is Provider P slow, and does Q hold capacity? | E12 + P02 |
| WS-DATA | Payments/Data Lead | Are transactions duplicated/corrupted, are retries worsening harm? | E13 safety assessment |
| WS-MESSAGING | Messaging Lead | Which message classes are queued—expiring OTPs or confirmations? | E14 message-class breakdown |
| WS-COMMS | Communications Lead | Accurate impact statement and next update | C01 |
| WS-SCRIBE | Incident Scribe | Timeline, U/D/A/E refs, priority changes | Canonical record |

IC holds incident-wide state; leads own stream facts. Authorized read-only checks run in parallel without IC permission per query. Production changes touching shared DB/broker/traffic must coordinate.

### 16.3. Before Deciding: Hard Gates Over Gut Ranking

Board at 10:12 UTC:

| Journey | Impact | Risk and Confidence | Task Order |
| --- | --- | --- | --- |
| **J-SETTLEMENT** | Retries climbing; outcomes unverified | Credible transaction error risk; double charging unproven | **P0 immediate containment/assessment** by Payments/Data Owner |
| **J-LOGIN** | 30% attempts failing in sg | High impact; rollback carries session risk | **P1 controlled recovery**; prioritize once safe |
| **J-CHECKOUT** | 24% attempts incomplete, traffic high | Sales deadline; failover carries idempotency risk | **High P1**, prep P02 in parallel |
| **J-OTP** | Queue age 8m, hypothetical 5m TTL | Blocks OTP-dependent login cohorts; classify messages accurately | **P1 or P0 per consequence/policy**, never default last |
| **J-ORDER-STATUS** | Read model lagging, no bad data seen | Often deferrable with proper notice | P2 absent new consequences |

This table does not say "Settlement has the most errors" or shut down every service. It states **transaction risk must be contained** while journeys recover in parallel under clear authorities. P0/P1/P2 labels are illustrative; apply actual organizational policy.

### 16.4. Resources and Dependencies

Suppose only two SREs are available for shared production tasks, plus one Payments Lead and one Network Lead:

- SRE A measures impact/verification for login, checkout, target region, and business success.
- SRE B watches shared DB/broker/platform telemetry and capacity alerts.
- Payments Lead evaluates idempotency, retry safety, and pending/duplicate settlement in restricted ledger tooling.
- Identity Lead prepares rollback if compatible and checks sessions.
- Network Lead verifies Q capacity and route split, waiting on Payments safety gate.
- Messaging Lead separates OTPs/confirmations and designs backlog relief **without overloading the broker**.

*Dependency board*:

| ID | Condition | Needed For | Owner |
| --- | --- | --- | --- |
| DEP-01 | Ledger/idempotency safety check in scope | P02 provider shift | Payments Lead |
| DEP-02 | Session/version compatibility | P01 Identity rollback | Identity/Deployment Owner |
| DEP-03 | Q capacity and backout path to P | Scoped P02 | Network Lead |
| DEP-04 | Broker/DB headroom and classified message types | P03 scale OTP workers | Messaging + Platform Leads |
| DEP-05 | Pre-action traffic counts/success | Evaluating any change | SRE Verification Owner |

If DEP-01 is missing, the IC may still permit **pre-authorized data-protection steps** while refusing to force regional P02 prematurely. Approvals rest on domain authority, never IC wishing preconditions away.

### 16.5. First Sequencing Decision

**D02, 10:14 UTC (hypothetical):** IC prioritizes curbing retry amplification and containing settlement risk per authorized runbook under Payments Lead; Identity Lead verifies rollback path for login; Network Lead prepares 10% C1 fallback without shifting traffic prior to safety gate. Messaging Lead confirms OTPs are lagging and investigates rescuing login-impacting message classes.

This is a **coordination decision**; concrete containment actions (throttling retries, pausing workers, capping load) require authorized owners, stop rules, and impact verification. Never write "limit retries" assuming every system shares identical idempotency and retry semantics.

Command brief post-D02:

~~~text
10:14 UTC — Priority D02
P0: Payments/Data reviews credible transaction consistency risk, owner assigned.
P1: Identity rollback option pending compatibility checks.
P1: Checkout provider-Q fallback prepared, pending Payments approval + Q capacity.
P1: OTP delay affecting login under investigation, Messaging Lead assigned.
P2: Ordinary order confirmation delay tracked with Support.
No simultaneous provider shift + Identity rollback until action sequencing reviewed.
Next priority review 10:24 UTC or sooner on data/security risk.
Root cause not confirmed.
~~~

### 16.6. Distinguishing "Action Ran" from "Journey Recovered"

Suppose events continue:

| UTC | Event | Priority Impact |
| --- | --- | --- |
| 10:16 | Payments Lead defines scoped retry guard; action A01 runs per runbook | J-SETTLEMENT stays P0 until verified; do not declare risk gone |
| 10:18 | Identity Lead verifies rollback compatibility and executes approved A02 | Await actual runtime & session checks |
| 10:23 | Runtime confirms target version/variant; login success improves in measured cohort | Lower J-LOGIN urgency in scope; do not claim global recovery |
| 10:25 | J-CHECKOUT still at 23% noncompletion with high request volume | Shift effort to checkout bottleneck |
| 10:27 | Payments/Network Owners approve limited fallback for C1 | P02 becomes scoped D03/A03 |
| 10:31 | 10% C1 shifted to Q; Q capacity & checkout success measured | Do not expand immediately on tiny sample |
| 10:38 | E23 shows C1 success improving over test window; settlement still pending | J-CHECKOUT local impact drops; J-SETTLEMENT monitored |
| 10:45 | Payments reconciles most attempts in scope; 28 pending owned | Distinguish "no duplicates in checked set" from "zero remaining harm" |
| 10:52 | OTP backlog drains after approved quota/worker tuning | J-OTP still checks delivered-before-expiry |
| 11:10 | Login/checkout/synthetics stable in approved cohorts; backlog & pending plans active | IC weighs de-escalation without claiming root cause known |

All outcomes are **hypothetical**. Never conclude Identity rollback or Provider Q was sole root cause merely because metrics improved afterward; multiple conditions may have shifted together.

### 16.7. Dynamic Priorities: Why Order Changed

At 10:12 both login and checkout struggled while Settlement held a risk gate. By 10:25 login improved in scope, leaving Checkout as the primary bottleneck; IC shifted focus to Payment verification. By 10:38 checkout C1 improved while pending transactions and OTPs needed attention. That is **evidence-driven reallocation**, not treating Identity as "more important" than Payments or Messaging.

Short priority history:

| Time UTC | Priority Shift | Evidence/Decision | Notified |
| --- | --- | --- | --- |
| 10:12 | J-SETTLEMENT raised to P0 safety | E06/E07; IC assigns Data Owner | IC, Payments, Checkout, Scribe |
| 10:23 | J-LOGIN urgency lowered in measured cohort | E18 runtime/session check | TL, SRE, Comms |
| 10:25 | J-CHECKOUT becomes top recovery bottleneck | E19 checkout noncompletion | IC, Network, Payments, Verification |
| 10:38 | J-CHECKOUT monitored after limited fallback | E23 scoped journey outcomes | IC, Support, Comms |
| 10:52 | J-OTP prioritized for delivered-before-expiry | E24 message class/queue | Identity, Messaging, Support |

Lowering J-LOGIN urgency **does not auto-close the Identity workstream**: session correctness monitoring and reactivation triggers remain if other cohorts degrade.

### 16.8. Accurate Update Post-10:38

**Accurate:** "Login has improved across checked user cohorts. Checkout remains under observation as we test routing a portion of traffic via a backup payment path. Transaction reconciliation and delayed notification processing remain actively owned. No final conclusion on root cause yet."

**Wrong:** "System fully restored after fixing an Identity bug; zero transactions affected"—because E23 only verified C1 and Payments still has pending items.

### 16.9. Case Takeaways

- **Journeys and data safety** are the true units of priority; alert counts and service names are merely supporting signals.
- **High-leverage actions** can heal multiple journeys yet require blast-radius and safety checks.
- **People, destination regions, provider quotas, and approvals** are shared resources needing coordination.
- **Never sum service errors into unique affected users** across overlapping journeys.
- **Safe read-only checks run in parallel**, while overlapping production changes demand sequencing and verification.
- **Priorities evolve on evidence**, keeping history intact for fair postmortem review.
- **Recovering SLIs** do not clear downstream business debt; pending transactions and OTPs require dedicated owners and criteria.

## 17. Practice Exercises: Ordering Across Four Journeys

### 17.1. Exercise A — Beyond Error Percentages

A hypothetical system at 09:30 UTC shows:

| Journey | 5-Minute Data | Additional Context |
| --- | --- | --- |
| Login | 18% failed of 500 attempts | Users with existing sessions still work |
| Checkout | 30% failed of 1,200 attempts | 10 minutes before order cutoff |
| OTP delivery | Queue age 7 minutes | Hypothetical OTP TTL 5 minutes; message classes unseparated |
| Settlement | 40 pending transactions | No confirmed double settlement; retries continuing |
| Order-status view | p95 doubled | Unclear if data wrong or merely slow |

**Tasks:**

1. Compute failed attempts in each window. Do those equal unique affected customers?
2. Identify which safety gate needs an owner even with zero 5xx.
3. Build a hypothetical P0/P1/P2 priority board noting unknowns to check before locking.
4. Can OTP be labeled P2 as "just email"? Contrast OTPs vs. confirmation notices.
5. Pick three additional business journey checks to establish real impact.
6. Propose a sequenced decision and review timestamp without inventing a recovery ETA.

**Suggested Answer:** Login has `500 × 18% = 90` failed attempts; Checkout has `1,200 × 30% = 360` failed attempts in the filters shown. **Never conclude 450 distinct users failed**, as users retry and journeys overlap. Settlement requires Data/Payments Owner review of ongoing risk without claiming "40 confirmed duplicates." A 7-minute OTP queue against a 5-minute TTL likely expires codes, requiring classification and real login-rate checks. Checkout faces an approaching deadline and merits high mitigation priority **within transaction safety bounds**. Order-status view can rank lower if merely slow to read and data stays accurate, though that must be verified rather than assumed.

### 17.2. Exercise B — Two Services Competing for a Backup Region

Suppose the backup region has **1,500 req/s verified headroom**. Identity proposes shifting 900 req/s; Checkout proposes shifting 800 req/s. Ignore overhead in initial math, though real overhead must be assessed before changes.

**Tasks:**

- Sum proposed load and check whether it breaches headroom.
- Propose a narrow sequence, stop conditions, and verifier.
- Explain why neither team can unilaterally fail over 100%.
- List metrics to verify beyond average throughput.

**Suggested Answer:** `900 + 800 = 1,700 req/s`, exceeding 1,500 req/s headroom by **200 req/s** even before safety margins. Refuse simultaneous 100% failovers; inspect shared dependencies, DB/write capacity, p95/p99, regional routing, quotas, error budgets, destination availability, and session/transaction consistency. Use staged traffic or sequenced actions by impact/safety. IC coordinates, Network/Service Owners assess and execute within authority, Verification Owner validates. Never assert "50% is definitely safe" absent capacity testing and policy.

### 17.3. Exercise C — 5xx Green While Errors Moved Elsewhere

Pre-failover, Checkout in sg had 1,000 req/min at 20% error. Post-failover, source handles 100 req/min at 2% error. Destination provider has not yet returned outcome stats.

**Tasks:**

1. Compute source error counts before and after.
2. Is there sufficient basis to announce "Checkout recovered"?
3. Name three checks required on destination traffic.
4. If retry queues climb post-failover, how should priorities adjust?

**Suggested Answer:** Roughly **200 errors/min** at source before, **2 errors/min** at source after. Yet where the remaining requests went and whether they succeeded is unknown—cannot declare full journey recovery. Check destination RPS, destination success/latency, business checkout outcomes, queues/retries, and transaction consistency; if corruption or retry overload appears, raise the risk gate and evaluate stop/backout per runbook.

### 17.4. Exercise D — Writing a Decision When Teams Disagree

Suppose Business Owner pushes Checkout priority for a sales cutoff; Security Owner demands rotating a potentially exposed credential; Data Owner has not verified idempotency on the backup payment route; Identity Lead prepares a rollback.

Draft:

- **Known facts** with sources and timestamps; never assume token abuse absent audit.
- **Safety gates** preserved for credential/data changes.
- **Options** with benefits, risks, authorized approvers, and verification.
- **Priority decision** explaining selections/deferrals, action owners, and review triggers.
- **Internal update** free of blame or unsupported recovery ETAs.

A passing answer **never uses business urgency to drop security/data controls**, nor assumes all availability work halts during Security inquiry: both tracks align conditional plans to protect safety and recovery.

### 17.5. Exercise E — Distinguishing One Multi-Symptom Incident from Two Incidents

Two alerts fire at the same hour: Identity 5xx climbs regionally, while a marketing email provider slows globally. One team proposes merging both because "both went red post-deploy." Explain:

1. What evidence proves a shared dependency?
2. If unrelated, how do you sustain two Incident IDs and share SRE/Comms?
3. If login OTPs traverse that provider, does the decision change?
4. What risk arises if merged and broad raw-log access is granted to partners?
5. Which reporting path must never delay response to data risk?

**Suggested Answer:** Close timestamps never prove a common root cause. Inspect topology, runtime config, traffic, traces, provider/queue refs, and journey mappings. If independent, keep separate incident owners and coordinate shared staff. If OTPs use that provider and expire, notifications become part of the login journey and priorities shift. Raw logs/PII remain role-restricted, never shared broadly simply because incidents are linked.

### 17.6. Self-Evaluation Criteria

Strong responses:

- Distinguish technical service, business journey, severity, action priority, and root-cause hypothesis.
- Account for data safety, security, fallback-less user cohorts, and hard-to-reverse harms.
- Use valid numerators/denominators without summing error requests into unique users.
- Specify sources, scope, UTC, confidence, and unknowns.
- Identify shared dependencies/capacity and avoid "fixing one flow by breaking another."
- Maintain distinct owners/approvers, action sequences, and stop criteria.
- Explain why an option led and assign next reviews to deferred items.
- Measure end-to-end recovery and downstream effects, not merely completed actions.
- Include escalation paths and audience-appropriate comms.
- Feed observability/runbook gaps into blameless postmortems.

## 18. Common Prioritization Pitfalls and Postmortem Lessons

### 18.1. Common Pitfalls Table

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking service with most alerts | Misses truly blocked user journeys | Journey–service dependency map + business success |
| Picking by loudest team | Misallocated staff, eroded trust | Evidence/owner-backed priority board and logged decisions |
| Ranking by error % without denominator | Exaggerates low traffic, masks cohort outages | Counts, RPS, scope, per-cohort views |
| Summing login & checkout errors as distinct users | Double-counts impact | Unique entity methods, privacy-safe reconciliation |
| Prioritizing revenue over duplicate-charge risk | Hard-to-undo financial harm | Hard safety gates and Payments/Data Owner |
| Treating notifications as always secondary | OTPs/security alerts can expire | Classify messages by journey and TTL |
| Expanding retries to raise success | Retry storm or duplicate settlement | Backoff/admission/idempotency per runbook |
| Scaling DB pool, workers, and retries together | Saturation/cascade, muddied attribution | Change sequence + shared capacity monitoring |
| Shifting 100% traffic without checking destination | Destination region/provider overloads | Capacity gate, canary, stop conditions |
| Taking shared fix regardless of risk | Harms more journeys | Weigh leverage vs. blast radius; keep changes scoped |
| Treating lower 5xx during falling RPS as recovery | Impact merely shifted off source | Target RPS, synthetics, business outcomes |
| Waiting on root cause before rescuing service | Prolonged outage | Safe mitigation + RCA in postmortem |
| Inferring root cause from post-rollback improvement | Correlation bias | Log H/E and disconfirming evidence |
| Setting priority once without revisiting | Stays stuck on recovered path, misses new bottleneck | Event-driven reviews and checkpoints |
| Small tenant 100% down hidden by green global metrics | Severe cohort neglect | Segmented SLIs and SLA/contract context |
| IC holds everyone in war room forever | Fatigue, starved incident capacity elsewhere | Conditional stream release with owners |
| Leaving deferred teams uninformed | Uncoordinated action, conflicting updates | Decision rationale, P/A board, next review |
| Closing major mode while settlement stays risky | Unowned data debt | Recovery + data safety + handoff |
| Giving one blanket ETA across journeys | Broken promises, lost credibility | Per-journey status and update checkpoints |
| Postmortem blames "picking the wrong team" | Ignores systemic causes | Inspect telemetry, policy, authority, capacity, coordination |

### 18.2. Blameless Postmortem Questions

Postmortems should examine **conditions that made accurate decisions harder**:

1. Did the service catalog/journey map reflect actual runtime dependencies?
2. Were business SLIs missing, or could failures not be segmented by tenant/region/flow?
3. Which risk gates went unvoiced early because Data/Business Owners were absent from the war room?
4. Why did two services fight over one on-call responder—can backup rotas improve?
5. Did the action board highlight concurrent changes to shared DB/traffic/workers?
6. Was the backup provider's capacity and failover actually tested beforehand?
7. Did any stakeholder update assume "zero errors" when telemetry was actually missing?
8. Did priorities shift on new evidence, or freeze under departmental pressure?
9. Were message classes (OTP, confirmations, marketing) lumped into one queue distorting priority?
10. Did logs preserve priority history, evidence limits, approvers, and deferred options?

Never judge responders using information learned only after recovery. A choice reasonable given point-in-time evidence can still miss; the goal is **improving measurement, decision protocols, and runbooks**, not scapegoating individuals for vague prioritization models.

### 18.3. Action Items with Acceptance Criteria

| Gap | Potential Improvement | Owner Role | Acceptance Criteria |
| --- | --- | --- | --- |
| No reliable journey map | Map services/dependencies to critical user journeys | Reliability/Service Catalog Owner | Drill identifies shared components and fallbacks |
| Dashboards show aggregate 5xx only | Add business success by region/cohort/transaction class | Observability + Product Owners | Triage distinguishes source/target errors and attempt counts |
| OTPs buried in general queue | Separate message classes and alert on expiry | Messaging Owner | Drill detects OTP lag prior to expiry |
| Provider Q headroom unknown | Capacity/quota visibility and staged failover tests | Network/Integration Owner | Failover drill stays within quota |
| Parallel changes overloaded shared DB | Change dependency board and stop triggers | Incident Tooling Owner | Drill blocks conflicting approvals or logs explicit exceptions |
| Data Owner lacked on-call backup | Transaction-safety rota/escalation | Operations + Payments Owner | P0 data risk reaches authorized approver |
| Conflicting status across two services | Per-journey status + command brief template | Comms + IC Program | Stakeholders receive consistent scope/status in drill |
| Priority history overwritten | Decision log with rationale, UTC, old/new priority | Scribe/Incident Tool Owner | Decisions reconstructible at every checkpoint |
| Backlog forgotten post-recovery | Recovery checks include downstream outcomes | SRE + Business Owners | Drill never closes before pending items have owners/controls |

## 19. Sample Runbook and Final Checklists

### 19.1. "Multi-Service & Journey Prioritization" Runbook Template

~~~markdown
# Major incident: Cross-service and business-journey priorities

## A. Incident command and impact
- Incident ID / severity / mode / UTC declared:
- IC / Technical Lead / Scribe / Verification / Communications:
- Services involved and links to known shared dependencies:
- Critical user journeys, regions, cohorts and time windows:
- Data/Security/Business authority contacts:
- Current source-of-truth document and war room:

## B. Journey impact board
| Journey | Source + UTC | Failure/volume | Business outcome | Risk/unknown | Priority | Owner | Review |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Login | E... | ... | ... | ... | ... | ... | ... |
| Checkout | E... | ... | ... | ... | ... | ... | ... |
| Settlement | E... | ... | ... | ... | ... | ... | ... |
| Notifications | E... | ... | ... | ... | ... | ... | ... |

- Data quality: numerator/denominator, sampling, cohort and gaps:
- Avoided double-counting: request vs transaction vs unique user:
- Known hard safety gates and approver roles:
- Deadline/contract/fallback constraints:

## C. Dependency and mitigation options
- Journey-to-service dependency refs:
- Shared capacity: DB, broker, SRE, region/provider quota:
- Proposals (P IDs) and expected effect on each journey:
- Prerequisite/approval/dependency matrix:
- Conflicting production changes and actions ON_HOLD:
- Decision IDs (D), scope, rationale, ownership and review:

## D. Execution and verification
- Active action IDs (A), owner, started/completed UTC:
- Stop/backout conditions and status:
- Verification Owner and measured recovery per journey:
- Target/source traffic split, business success and backlog:
- Pending transaction/data-security risks and accountable owner:
- New evidence, hypothesis changes and priority revisions:

## E. Communication and handoff
- Internal command brief / stakeholder-safe status:
- Next review and stakeholder update (not unsupported recovery ETA):
- Workstreams released or awaiting approval:
- Handoff owners ACK and continued monitoring:
- De-escalation and incident closure criteria:
- Open unknowns, retention-sensitive evidence, postmortem actions:
~~~

This is a **decision-logging template**; it does not grant IAM permissions, enforce retention, or execute production changes. Populate real environments from approved policies and telemetry. Never place secrets/PII, signed URLs, or raw transaction dumps in broadly shared docs.

### 19.2. Checklist When Multiple Services Flash Red

- **Journeys:** What can users not complete, rather than merely which service errored?
- **Denominators:** Do error rates include counts/traffic/baseline and region/cohort splits?
- **Double counting:** Are repeated requests from one transaction kept distinct from unique users?
- **Data & security:** Are hard-to-reverse risks identified, with authorized containment approvers?
- **Dependencies:** Which services share Identity/DB/Broker/Network/Providers?
- **Blast radius:** Could saving journey A break journey B?
- **Authority:** Does IC coordinate while Data/Security/Service Owners keep domain approvals?
- **Resources:** Which SREs, regions, quotas, and approvals face contention, and who owns backups?
- **Timing:** Do deadlines/cutoffs/TTLs change priority by the minute?
- **Options:** Do candidates define scope, prerequisites, reversibility, stop/backout, and verification?
- **Action board:** Which production changes are running, approved, or on hold?
- **Updates:** Does the priority board include UTC, evidence IDs, confidence, and next review?
- **Communications:** Are updates per-journey rather than a premature "all systems operational"?
- **Aftermath:** Do backlog, retries, settlement, session correctness, and OTP delivery have owners?
- **Handoff:** Upon rotation or stand-down, do unknowns carry owners and ACKs?
- **Learning:** Are improvements captured for journey maps, telemetry, capacity, and runbooks?

**Takeaway:** Prioritizing in a major incident does not mean picking "the most important service" once and freezing it. Evaluate **user journeys, data/security risks, cohort impact, deadlines, and shared dependencies**, then weigh options across staffing, authority, benefits, and blast radius. Block hard-to-reverse harms while safely restoring critical paths; verify end-to-end outcomes, revise order on evidence, and log decisions cleanly for the next shift. Done right, Incident Command coordinates many services without turning urgency into colliding changes—making updates accurate, postmortems genuinely blameless, and runbooks/drills sharper every cycle.
