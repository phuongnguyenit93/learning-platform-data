# Confirming Ownership and Handling Responsibility When Multiple Providers Are Involved

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** Users cannot complete payments. The app runs on cloud provider A, DNS is managed by provider B, CDN/edge is supplied by provider C, the payment gateway is operated by provider D, and an integration partner sits between your organization and D. Every party watches its own dashboard. A sees normal compute; B reports no DNS outage; C sees clean edge responses; D says the API is Operational; the integration partner is investigating. While teams debate service boundaries, the Incident Commander must decide on traffic throttling, preserving UNKNOWN transactions, updating customers, and organizing a joint investigation.

In multi-provider incidents, “who is responsible?” carries several meanings: **who commands the response, who owns each component, who investigates, who approves changes, who bears contractual liability, and who accounts for the customer's end-to-end experience**. Failing to separate these meanings traps teams in blame cycles, duplicate requests, or waiting on another vendor to confess fault before acting.

Under DEVOPS_INCIDENT_MANAGEMENT, the consuming organization must retain **incident command and end-to-end accountability for the service it provides**, while establishing each vendor's technical responsibilities from evidence and active agreements. Dividing tasks drives coordination; it never automatically decides fault or legal liability.

**Learning outcomes:** After this lesson, learners will be able to:

1. Distinguish service accountability, component ownership, incident command, technical responsibility, and contractual liability.
2. Draw dependency graphs showing direct, transitive, and shared dependencies.
3. Identify service owners, ICs, technical leads, vendor liaisons, workstream leads, and approvers.
4. Build RACI matrices across response, recovery, data, communications, and postmortems.
5. Distinguish direct vendors, resellers, prime contractors, subprocessors, and underlying infrastructure providers.
6. Run parallel investigation workstreams under one Incident Command.
7. Join timelines, request IDs, traces, change records, and provider evidence across organizations.
8. Evaluate hypotheses by confidence levels without concluding beyond evidence.
9. Escalate via proper routes and ask each party for verifiable checks.
10. Decide mitigations based on blast radius, authority, data integrity, and risk.
11. Communicate with customers and stakeholders without shifting blame around.
12. Capture lessons and owned, dated, evidenced, retested action items.

## 1. “Responsibility” has multiple layers

In an incident, answer each question separately:

| Responsibility layer | Question | Example |
| --- | --- | --- |
| **Service accountability** | Who is accountable for delivering the final service to customers? | Checkout platform Service Owner |
| **Incident command** | Who coordinates priorities, response decisions, and checkpoints? | Internal Incident Commander |
| **Component ownership** | Who operates the specific component? | Cloud provider, DNS provider, PSP |
| **Technical investigation** | Who holds data/access to test a hypothesis? | Network lead, vendor engineer, integration team |
| **Change authority** | Who approves changes in which environment? | Internal change approver or vendor change owner |
| **Business/data ownership** | Who decides business states, reconciliation, and customer remedies? | Payments/Data/Business Owner |
| **Contractual responsibility** | What obligations sit in contracts/SLAs/DPAs? | Verified by Procurement/Legal and contract owner |
| **Customer communication** | Who issues official messages to customers? | Communications Lead under internal approval |

One person or organization may hold several hats, yet never assume holding one role grants all others.

### 1.1. The organization retains end-to-end accountability

Customers use your checkout service; they do not coordinate cloud, DNS, CDN, PSP, and integration partners themselves. Therefore your organization must:

- Keep an accountable Service Owner for the journey;
- Have an Incident Commander coordinating internal response;
- Assign owners per dependency/workstream;
- Maintain mitigation and recovery plans;
- Watch business outcomes, data integrity, and communications;
- Work with vendors through contracts and evidence.

Outsourcing operation of a component to a vendor never eliminates your need to manage end-to-end customer impact.

### 1.2. Never confuse accountability with blame

A Service Owner accountable for service quality did not necessarily cause a technical bug. A vendor owning a component is not automatically the root cause. RACI assigns who executes and decides tasks; **it is neither a root-cause verdict nor a legal liability ruling**.

## 2. Four questions to keep separate

When multiple parties are involved, record four distinct questions in the incident record:

1. **Who is commanding?** One Incident Commander leads internal coordination.
2. **Who is investigating what?** Each workstream has a technical owner and target evidence.
3. **Who holds change authority?** Authorized owners in each respective system/contract approve changes.
4. **What is verified on cause/obligations?** Recorded strictly from evidence and contract/legal workflows.

Never wait for question 4 to settle before executing questions 1–3.

## 3. Dependency map: from service to providers

A dependency graph must depict direct components alongside providers behind them:

~~~mermaid
flowchart TD
    U["Customer journey: checkout"] --> APP["Checkout service"]
    APP --> CLOUD["Cloud compute / network — Vendor A"]
    APP --> DNS["DNS resolution — Vendor B"]
    CLOUD --> EDGE["CDN / WAF / edge — Vendor C"]
    EDGE --> INT["Payment integration partner"]
    INT --> PSP["Payment provider — Vendor D"]
    PSP --> BANK["Acquirer / issuer / network"]
    APP --> DB["Order / payment ledger"]
    INT --> OBS["Logs / traces / request mapping"]
    CLOUD -.-> SHARED["Shared identity / KMS / certificate service"]
    DNS -.-> SHARED
    EDGE -.-> SHARED
~~~

This is a conceptual diagram. Real dependencies must be verified against your organization's architecture, contracts, configs, and telemetry.

### 3.1. Direct dependencies

Components your service calls or uses directly, such as checkout calling an integration API or querying a DNS resolver.

### 3.2. Transitive dependencies

Components behind direct dependencies—for instance, a PSP relying on cloud, DNS, identity, or acquiring networks. Your organization may lack direct contracts or telemetry access into these layers.

### 3.3. Shared dependencies

Services shared across multiple vendors or internal apps: DNS, certificate authorities, identity, cloud regions, network egress, KMS, observability, or message brokers. Shared dependencies can trigger concurrent symptoms across multiple branches.

### 3.4. Dependency graphs need owners and criticality

Each node should capture:

- Service/component name and environment;
- Vendor/legal entity or internal owner;
- Verified technical contacts and support routes;
- Contract/account/service tier references;
- Dependent critical journeys and operation types;
- Region/tenant/account scope;
- Failure modes and fallbacks;
- Data classification and evidence-sharing rules;
- Verified RTO/RPO/SLOs or related commitments if confirmed;
- Last reviewed date and update owner.

Never store secrets, private keys, tokens, or PII inside dependency maps.

## 4. Identifying the vendor relationship type

Commercial brand names on dashboards do not always match legal entities or contracting parties. Knowing the exact relationship reveals **who receives tickets, who holds investigation access, and who owes contractual duties**.

| Relationship | Common role | What to clarify |
| --- | --- | --- |
| **Direct vendor** | Organization contracts straight with provider | Product, account, SLA, support entitlement, data terms |
| **Reseller** | Resells another provider's service | Who operates, who opens upstream cases, escalation, response duties |
| **Prime contractor / integrator** | Delivers integrated solution and manages subcontractors | Single point of contact, subcontractor visibility, flow-down duties |
| **Subprocessor** | Processes data on behalf of processor/controller under agreement | DPA, notifications, security/privacy escalation |
| **Cloud marketplace service** | Purchased via marketplace yet operated by a third party | Billing/support boundaries and technical support ownership |
| **Managed service provider** | Operates systems on the organization's behalf | Access boundaries, change authority, incident notifications |

### 4.1. Resellers are not necessarily operators

A reseller may handle commercial contracts while lacking deep telemetry access at the upstream provider. Ask:

- Does the reseller coordinate upstream cases or merely forward tickets?
- Is there one shared case ID across both systems or two linked cases?
- Who updates priority, severity, and next checkpoints?
- Who holds authority to approve mitigations?
- Which technical details may pass through the reseller?

### 4.2. Prime contractors do not erase consumer accountability

A prime contractor may manage multiple subcontractors, yet your organization still owns user impact, business decisions, and customer communications. Determine exact duties from signed contracts—never guess from the label “prime.”

### 4.3. Never self-determine legal liability

Assessing SLA breaches, credits, indemnities, data-breach notifications, or legal liability belongs to contract/legal workflows. Incident bridges focus on facts, containment, recovery, and evidence preservation; Legal/Procurement interpret obligations under active contracts.

## 5. Ownership map for a multi-vendor service

Ahead of incidents, Service Owners should maintain an ownership table:

| Component | Operator | Internal owner | Support route | Who approves changes? |
| --- | --- | --- | --- | --- |
| Checkout application | Organization | Checkout Service Owner | Internal on-call | Internal change authority |
| Cloud compute/network | Vendor A or managed provider | Platform Owner | Contract support route | Vendor and internal approver per scope |
| DNS | Vendor B | Network/DNS Owner | DNS support | DNS owner/vendor per rights |
| CDN/WAF | Vendor C | Edge Security Owner | Edge support | Security/Edge owner and vendor |
| Payment integration | Partner | Payments Integration Owner | Partner support | Internal payments approver/partner per contract |
| PSP | Vendor D | Payments Vendor Owner | PSP support | PSP on platform; internal owner for client/routing |
| Payment ledger | Organization | Data/Payments Owner | Internal on-call | Internal data/change authority |

This table is illustrative; populate with real ownership. **Operator** and **internal accountable owner** are frequently different.

### 5.1. Every node needs a primary and alternate

Record primary owners, backups, after-hours routes, support tiers, and decision authorities. Never let one personal vendor contact act as a single point of failure during incidents.

### 5.2. Verify ownership periodically

Contacts, tiers, reseller agreements, account mappings, and escalation routes drift over time. Service Owners or Vendor Managers should schedule periodic reviews with confirmation records—never trust old unverified emails as primary routes.

## 6. Incident Command when multiple vendors participate

~~~mermaid
flowchart TD
    IC["Internal Incident Commander"] --> TL["Technical Lead"]
    IC --> VL["Vendor Liaison / Coordinator"]
    IC --> DL["Data / Business Lead"]
    IC --> CL["Communications Lead"]
    IC --> SC["Scribe"]
    TL --> WA["Workstream A: Cloud / Network"]
    TL --> WB["Workstream B: DNS / CDN"]
    TL --> WC["Workstream C: Integration / PSP"]
    DL --> WD["Workstream D: Ledger / Reconciliation"]
    VL --> VA["Vendor A case"]
    VL --> VB["Vendor B case"]
    VL --> VC["Vendor C case"]
    VL --> VD["Vendor D / Partner cases"]
    WA --> IC
    WB --> IC
    WC --> IC
    WD --> IC
    VA --> VL
    VB --> VL
    VC --> VL
    VD --> VL
~~~

### 6.1. One internal Incident Commander

The IC coordinates:

- Severity and customer/business impact;
- Response and recovery goals;
- Priorities and resource allocation;
- HOLD/ABORT/mitigation decisions within authority;
- Update cadence and escalations;
- Handoffs and incident closeout.

Each vendor may run its own incident manager for their teams; your internal IC still commands your service's incident.

### 6.2. Technical Lead coordinates technical hypotheses

Technical Lead defines workstreams, required evidence, cross-dependency links, and check sequences. Prevent vendors from pursuing disconnected hypotheses unlinked to the shared timeline.

### 6.3. Vendor Liaison maintains one support picture

Vendor Liaison:

- Tracks case IDs and priorities;
- Verifies support routes and owners;
- Transmits approved evidence packs;
- Tracks open questions, actions, ETAs/checkpoints;
- Synthesizes vendor updates into the incident record;
- Escalates per contracts/support tiers.

### 6.4. Data/Business Lead protects business states

Especially for payments, bookings, inventory, and messaging, assign an owner tracking pending/UNKNOWNs, duplicates, ordering, callbacks, and reconciliation. Vendor technical recovery rarely resolves all business states on its own.

## 7. RACI for multi-vendor operations

RACI clarifies who is **Responsible** (executes), **Accountable** (holds final accountability), **Consulted**, and **Informed**.

Usage rules:

- Each activity needs one clear internal Accountable;
- Multiple parties can be Responsible across split workstreams;
- Consulted parties join on time to prevent under-informed choices;
- Informed parties receive updates on cadence;
- RACI is an internal coordination model—it never alters vendor contracts.

### 7.1. Sample RACI

| Activity | IC | Technical Lead | Vendor Liaison | Service/Data Owner | Security/Legal | Vendor engineer |
| --- | --- | --- | --- | --- | --- | --- |
| Declare internal incident/severity | A | R | I | C | I | I |
| Map dependencies/workstreams | A | R | C | C | I | C |
| Gather internal evidence | I | A/R | C | R | C | I |
| Send evidence to vendor | I | C | A/R | C | C | I |
| Investigate vendor component | I | C | R coordinating | I | I | A/R vendor-side |
| Internal technical mitigation | A per policy | R | C | C | C | I |
| Decide business/data state | I | C | C | A/R | C | C if needed |
| Change on vendor platform | I | C | R coordinating | I | I | A/R vendor-side |
| Business reconciliation | I | C | C | A/R | C | C if needed |
| Publish customer communications | A per policy | C | C | C | C | I |
| Assess SLA/contract claims | I | C | C | C | A/R | C |
| Internal postmortem | A | R | R | R | C | C |

“A/R vendor-side” covers work strictly within the vendor's boundary; it never replaces internal Accountability for customer outcomes. Tailor the table to real organizational structure and authorities.

### 7.2. RACI is insufficient for every decision

Decisions touching money, data, security, legal, or safety may need separate approval matrices. Never use RACI to grant production change rights to unauthorized personnel.

## 8. Splitting workstreams by failure domain

Across many vendors, split workstreams by **technical boundaries and gatherable evidence**, not automatically one workstream per company.

| Workstream | Core questions | Evidence | Internal lead |
| --- | --- | --- | --- |
| Client/application | Were requests formed properly; how do deadlines/retries behave? | App logs, traces, releases/configs | Service team |
| Cloud/network | Are compute, NAT, egress, routes, or LBs failing? | Flow logs, socket metrics, cloud events | Platform/Network |
| DNS | Are resolvers/records/caches right? | Query logs, TTLs, resolution timings | DNS owner |
| CDN/WAF | Are edge, POPs, TLS, caches, or WAFs impacting flow? | Edge request IDs, POP metrics, policy events | Edge/Security |
| Integration partner | Are mapping, retries, queues, or transforms broken? | Partner case, correlation IDs, delivery logs | Integration owner |
| PSP/payment | Receipt, quotas, processing/final state? | Provider request refs, portal, status lookups | Payments owner |
| Data/ledger | Commits, duplicates, pending states, reconciliation? | Ledger, DB logs, transaction states | Data owner |
| Customer impact | Journeys, cohorts, support contacts? | SLIs, RUM, CS cases | Service/Comms |

### 8.1. Workstreams need explicit questions and outputs

Every workstream must state:

- Hypothesis under test;
- Evidence to gather;
- Sources and limitations;
- Owner/backup;
- Checkpoint time;
- Finding: confirmed, ruled out within scope, consistent with, or unknown;
- Action/decision requested from IC.

### 8.2. Avoid fragmented evidence

Teams may inspect separate dashboards, yet the Scribe maintains one canonical timeline and evidence index. When parties use differing timestamps, log timezones, clock sources, and skew.

## 9. Separating symptoms, failure domains, and causes

One symptom can appear across many layers. HTTP 504 can come from client deadlines, gateways, CDNs, integration partners, provider edges, or upstream processing. Never assign ownership off an error code alone.

### 9.1. Classification by phase

| Phase | Symptom examples | Teams able to investigate |
| --- | --- | --- |
| User/client | Timeouts, UI retries, requests never issued | Product/client team |
| DNS | NXDOMAIN, SERVFAIL, slow resolution | DNS/network owner, resolver provider |
| Connect/TLS | SYN timeouts, resets, handshake/cert errors | Network, edge, cloud, certificate owner |
| Edge/WAF | 403/429/5xx, cache misses, POP latency | CDN/WAF vendor and internal security |
| Gateway/integration | 502/504, transforms, retries, mapping | Platform/integration partner |
| Provider ingress | Requests missing or rate-limited | Vendor/provider support |
| Provider processing | Queue/processing lag, internal errors | Vendor engineering |
| Response path | Provider finished yet reply lost/slow | Network/edge/client/vendor |
| Persistence/business | Provider succeeded while ledger/order stayed pending | Internal data/service owner and provider queries |
| Callback/event | Missing, duplicate, out-of-order webhooks | Provider, partner, broker, consumer |

### 9.2. One failure often involves multiple contributing factors

For example: rising provider latency triggers; nested client retries multiply load; small pools cause pool waits; missing idempotency complicates reconciliation; availability-only alerts detect late. There is rarely one isolated culprit.

### 9.3. Use competing hypotheses

Formulate multiple testable hypotheses:

- H1: DNS resolver returns stale endpoint;
- H2: CDN POP A resets connections;
- H3: Integration partner retries amplify traffic;
- H4: PSP throttles by merchant account;
- H5: Ledger DB slows, blowing response deadlines.

Each hypothesis tracks supporting evidence, refuting evidence, confidence, owner, and next check. Never fixate on H4 simply because PSP is the most prominent vendor in the chain.

## 10. Cross-organization evidence and correlation

To investigate jointly, link identifiers across every boundary:

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Service
    participant E as Edge/CDN
    participant I as Integrator
    participant P as Payment Provider
    participant L as Ledger
    U->>S: Logical operation op-123
    S->>E: Request corr-a / trace-t1
    E->>I: Edge request edge-77
    I->>P: Partner request int-88
    P-->>I: Provider reference psp-99
    I-->>S: Response / timeout
    S->>L: Persist business state
    Note over S,L: Operation may remain UNKNOWN until reconciliation
~~~

IDs in this diagram are examples. Real systems may generate multiple attempts per request, each layer minting its own ID.

### 10.1. Minimum mapping

| Internal operation | Attempt | Trace/span | Edge reference | Partner reference | Provider reference | Business state |
| --- | --- | --- | --- | --- | --- | --- |
| `op-123` | 1 | `trace-1/span-4` | `edge-77` | `int-88` | `psp-99` | UNKNOWN |
| `op-123` | 2 | `trace-2/span-2` | `edge-82` | `int-91` | `psp-105` | AUTHORIZED |

Keep mappings in access-controlled incident records. Never use emails, card numbers, tokens, or raw payloads as correlation keys when opaque IDs work.

### 10.2. Unified timestamps

Every evidence record needs:

- Event timestamp;
- Source timezone/offset;
- Ingest/retrieval timestamp;
- Clock source and precision if known;
- Time window;
- Sample count and aggregation method.

Never compare two vendors' timestamps to infer causal order without checking clock skew and pipeline lag.

### 10.3. Requests missing a provider reference

If the client timed out before any reply, the consumer holds no provider reference. Record `NOT_RECEIVED` or `UNKNOWN`, store internal correlation/attempt IDs, and ask the partner/vendor to trace via agreed fields. Never fabricate IDs.

### 10.4. Shareable evidence tiers

Separate:

- Full internal evidence (restricted access);
- Redacted evidence for vendors;
- Aggregated evidence for stakeholders;
- Restricted evidence held for Security/Legal if needed.

Never forward vendor A's raw ticket straight to vendor B if it contains account data, confidential terms, or unapproved info. Assemble a minimal shared pack approved per policy.

## 11. Shared timeline and decision log

Scribe maintains one unified internal timeline linked to every vendor case ID.

### 11.1. Sample timeline

| Time UTC | Event | Source | Scope | Confidence |
| --- | --- | --- | --- | --- |
| 02:00 | Timely checkout completion fell | Internal SLI | Region A / prepaid | Confirmed |
| 02:03 | TLS resets rose at edge | Edge telemetry | POP A | Observed |
| 02:05 | PSP p99 latency climbed | Payment adapter traces | Merchant M1 | Observed |
| 02:08 | Vendor C posted incident notice | Status page | Edge component | Confirmed notice |
| 02:11 | Partner opened upstream case with PSP | Partner support | Account M1 | Confirmed by partner |
| 02:17 | Cloud A confirmed normal egress metrics | Vendor support | Cloud region A | Scope-limited |
| 02:22 | Internal rate cap curbed retry pressure | Change log | Payment adapter | Confirmed |

Timings are illustrative. Record actual event times, retrieval times, and timezones.

### 11.2. Decision log

| Decision ID | Decision | Accountable/approver | Operator | Stop condition |
| --- | --- | --- | --- | --- |
| DEC-01 | Cap traffic through integration partner | IC/Payments approver per policy | Payments on-call | Data integrity risk |
| DEC-02 | Do not fail over UNKNOWN ops to alternate PSP | Data/Business Owner | Payment service | Switch only after reconciliation |
| DEC-03 | Ask CDN vendor to trace edge references | IC via Vendor Liaison | Vendor Liaison | Escalate if unowned |
| DEC-04 | Update customers on pending payments | Communications approver | CS/Comms | Update when status changes |

Record rationale, evidence, alternatives, scope, expiry/review times, and linked change/case IDs—never merely “agreed on call.”

## 12. Handling vendor finger-pointing

Finger-pointing happens often when boundary metrics use mismatched definitions.

### 12.1. Classic dispute example

- CDN says requests forwarded cleanly to origin;
- Integration partner says zero requests arrived at ingress;
- PSP says API is Operational with no global outage;
- Cloud provider says network metrics show zero errors.

All four claims can be simultaneously true if each party measures a different hop or scope.

### 12.2. Turning disputes into a joint check

1. Pick 3–10 representative request references per failure pattern;
2. Align time windows and timezones;
3. List IDs minted at each boundary;
4. Confirm where requests were sent vs. received;
5. Compare statuses, bytes, timings, and error origins;
6. Verify exact accounts/regions/endpoints;
7. Explicitly note each side's blind spots;
8. Lock next check owners and checkpoints.

### 12.3. Never demand confessions on a bridge

Ask what each party observes, exact logs/requests, scope, and actions. Avoid accusatory language. Bridges exist to restore service and preserve evidence; liability and contract enforcement run through post-incident workflows.

### 12.4. When telemetry cannot be joined

A vendor may not log request IDs, retention may have expired, or privacy/contracts may block raw log sharing. Document the limitation. Use alternate sources—gateway logs, partner mappings, synthetic tests, or business ledgers—and never equate “missing logs” with “requests never occurred.”

## 13. Confidence levels and attribution wording

A simple scale distinguishes levels of certainty:

| Level | Meaning | Example phrasing |
| --- | --- | --- |
| **Confirmed** | Direct evidence with clear scope and time | Provider ref P confirmed received and returned 429 by vendor |
| **High confidence** | Multiple independent sources align, few alternatives | Edge resets and request failures match exact POP/window |
| **Credible** | Consistent evidence yet gaps remain | Partner retries likely amplified provider latency |
| **Investigating** | Insufficient evidence yet | Unclear whether requests dropped at edge or partner |
| **Ruled out within scope** | Disproved within tested bounds | DNS lookups succeeded on resolver A in window X |
| **Unknown** | Insufficient telemetry/access | Missing provider request references |

### 13.1. “Ruled out” is always scoped

Saying “DNS is not the cause” is too broad. Saying “no DNS resolution failures seen on resolver A, region B, 02:00–02:15 UTC; other resolvers unchecked” is verifiable.

### 13.2. Separate triggers, amplifiers, and recovery gaps

- **Trigger:** initiating event, e.g., PSP latency spike;
- **Amplifier:** magnifying factor, e.g., nested retries, pool saturation;
- **Latent weakness:** missing idempotency, dependency maps, or observability;
- **Recovery gap:** missing escalation authority, runbooks, or backlog owners.

One incident often spans contributing factors across multiple organizations. Postmortems must examine systems and conditions rather than slapping “vendor fault” across everything prematurely.

## 14. Roles and actions in a multi-vendor bridge

### 14.1. Agenda

1. Internal IC states severity, customer impact, and goals.
2. Scribe reads timeline and confirmed milestones.
3. Technical Lead presents dependency graph and competing hypotheses.
4. Each vendor confirms observed components/scope/request IDs.
5. Workstream leads report evidence, unknowns, and next checks.
6. Data/Business Owner flags pending/UNKNOWN/duplicate risks.
7. IC assigns mitigations and escalations per authority.
8. Lock owners, decisions, checkpoints, and update channels.

### 14.2. Vendor leads never replace the internal IC

Vendor incident managers direct vendor teams and vendor-owned changes. They never unilaterally decide:

- Your organization's customer-facing severity;
- Whether to halt checkout;
- Whether to fail over PSPs;
- How to handle UNKNOWN transactions;
- Your customer messaging;
- When your internal incident closes.

Those choices belong strictly to corresponding internal roles.

### 14.3. Bridges with multiple vendors

Not every vendor needs to hear every other vendor's internal details. Use a main bridge to coordinate while transmitting sensitive per-vendor evidence privately per permissions and contracts. Scribe logs shared decisions and case links; never cross-share confidential vendor data without permission.

## 15. Multi-tier escalation across layered contracts

With resellers or prime contractors, escalation chains diverge from technical paths:

~~~mermaid
flowchart TD
    C["Consumer organization"] --> L["Contracted provider / reseller"]
    L --> P["Prime contractor / integrator"]
    P --> S1["Subcontractor A"]
    P --> S2["Subcontractor B"]
    S1 --> O1["Underlying platform operator"]
    S2 --> O2["Underlying network / service operator"]
    C --> IC["Internal Incident Command"]
    IC --> L
    IC --> C
~~~

This depicts one supply-chain model; organizations may hold direct contracts with individual vendors as well.

### 15.1. Maintain one point of contact without losing visibility

When contracts designate a reseller as single contact, require them to:

- Open/route the upstream case;
- Share upstream case references where permitted;
- Name owners and live status;
- Route technical questions to the true operator;
- Provide checkpoints and escalations;
- Preserve timeline fidelity across tiers.

Never bypass contracts to contact subcontractors directly without authorization.

### 15.2. When escalation stalls at a middle tier

Log submission time, acknowledgements, unanswered questions, and contractual support targets. Escalate via verified account/support managers, procurement, or legal contacts while keeping internal mitigation moving.

### 15.3. Never assume direct upstream telemetry access

Prime contractors may be barred by contract, privacy, or security from sharing raw upstream logs. Ask for minimum verification outputs and confirmation methods; document limitations where unavailable.

## 16. Authority and change rights

An incident may demand changes across DNS routes, WAF rules, cloud security groups, partner configs, PSP endpoints, consumer retries, or database writers.

### 16.1. Authority boundaries

| System | Who can mutate it? | Who must approve/be notified? |
| --- | --- | --- |
| Internal application | Internal on-call/operator per policy | Service Owner/IC/change approver |
| Internal cloud account | Platform owner/operator | Security/IC/change authority |
| Vendor-managed CDN/WAF | Vendor operator | Internal Edge/Security owner via support/change flow |
| DNS zones | DNS owner/provider per contract | Network owner, IC |
| Partner integration | Partner operator and internal integration owner on each side | IC/Payments owner |
| PSP platform | PSP operator | Vendor Liaison/Payments owner |
| Ledger/database | Internal Data owner/operator | Data approver/IC |

### 16.2. Every mitigation needs scope

Specify component, account, region, endpoint, traffic cohort, duration, owner, approver, rollback, and verification. Never ask a vendor to modify “the whole platform” when evidence points to one endpoint/account.

### 16.3. Vendor recommendations are not internal approvals

If a vendor suggests raising timeouts, swapping DNS, disabling WAF rules, or failing over, Technical/Security/Data owners must review under internal policy. A workaround fixing one hop can introduce security or data corruption at another.

## 17. Deciding mitigations with multiple parties

### 17.1. Evaluate by blast radius

Ask:

- How many journeys/tenants/regions does the mitigation touch?
- Will it impact shared dependencies or unrelated services?
- Could it drop data, create duplicates, or orphan callbacks?
- Does the target provider have quota/capacity?
- Can it roll back rapidly and safely?
- Who holds approval authority?

### 17.2. Choosing actions from evidence

| Evidence | Actions to evaluate | Risks to weigh |
| --- | --- | --- |
| DNS returns stale endpoint on specific resolver | Fix/refresh by cohort | DNS query storms, stale sockets |
| CDN POP failing in scoped region | Route/disable POP via vendor process | Cache/TLS/regional blast radius |
| Partner retries amplifying load | Cap retries/concurrency at right boundary | Pending work, deadlines |
| PSP throttling by merchant | Curb admission, obey `Retry-After` | Checkout degradation |
| Ledger DB overloaded | Keep safe mode, curb background jobs | Backlogs, consistency |
| Multiple dependencies unclear | Load shed/hold risky operations | Prolonged customer impact |

Never pick an action solely because one vendor pushed it or because it is easiest to click.

### 17.3. Never blindly fail over stateful operations

Sent payment/booking/write calls with unclear outcomes require status queries/reconciliation before hitting another vendor. Keep idempotency and operation states intact; blind failover causes duplicate side effects.

## 18. Managing data and evidence shared across vendors

### 18.1. Minimization rules

- Share strictly the data needed for the technical question;
- Substitute opaque request references for PII;
- Redact secrets/tokens/private keys;
- Check recipients, portal visibility, and retention;
- Never forward one vendor's raw logs to another vendor without permission;
- Track evidence versions, reviewers, and channels;
- Retain originals internally per retention policy.

### 18.2. Sharing a neutral timeline

Shared timelines should carry only:

- UTC timestamps;
- Neutral event descriptions;
- Components/scope;
- Approved reference IDs;
- Sources and confidence;
- Actions/owners.

Keep liability claims, confidential contract terms, and PII out of multi-vendor timelines.

### 18.3. When one vendor demands another vendor's data

Clarify the exact purpose and minimum fields needed; check sharing permissions. Supply aggregate timings or redacted correlation maps rather than raw requests/contracts. Have Security/Privacy/Legal review first where appropriate.

## 19. Support priority, SLAs, and contractual obligations

Contracts bundle distinct commitments: service availability, support response targets, incident notification duties, cooperation obligations, data-processing/security notices, and service credits. Never flatten them into one word “SLA.”

### 19.1. Separating obligations

| Term | Typical scope | Verify |
| --- | --- | --- |
| Service SLA | Availability/service level commitment | Covered service, metric, exclusions, period |
| Support response target | Initial reply time per tier/priority | Priority criteria, coverage hours, clock start/stop |
| Support coverage | Supported channels and hours | After-hours rules, authorized contacts |
| Incident notification | Vendor duty to notify on incidents | Triggers, deadlines, recipients, required details |
| Cooperation obligation | Joint investigation/remediation duties | Scope, escalation, evidence handling |
| Data/security terms | DPA, security incidents, subprocessors | Notification paths, time limits, data access |
| Service credits | Contractual credit remedies | Eligibility, claim windows, proof |

### 19.2. Internal severity does not dictate vendor priority

Vendors enforce their own P1/P2 or Sev 1/2 definitions. Supply customer impact, production scope, workarounds, operation types, and evidence for accurate classification. Never claim top priority if contract criteria fail; if priority mismatches impact, escalate via verified routes.

### 19.3. Never let SLA debates block recovery

During live incidents, prioritize facts, mitigation, data safety, and customer outcomes. Vendor Liaison logs case timestamps and reply history. Procurement/Legal handle SLA interpretation, credits, or breach claims separately post-incident—unless contracts require immediate notice to preserve rights.

### 19.4. Which contract actually governs?

When multiple contracts intersect, check:

- Signing legal entities;
- Active order forms/service schedules and versions;
- Covered products/accounts;
- Support tiers/entitlements;
- Subcontractor/subprocessor schedules;
- DPAs/security addenda;
- Incident notification/escalation contacts;
- Renewals/expiries and amendments.

Never cite marketing pages or status pages as proof of contractual obligations.

## 20. Vendor-specific escalation paths

Each vendor has its own escalation ladder; keep them current in your ownership map.

### 20.1. Common routes

| Tier | When needed |
| --- | --- |
| Frontline support | Open cases, verify request refs, confirm initial scope |
| Product/technical specialist | Debug endpoints, quotas, regions, protocols |
| Vendor incident manager | Major impact needing multi-team vendor coordination |
| Vendor engineering/on-call | Fix components, deploy mitigations, inspect deep logs |
| Account/support manager | Slow responses, wrong priority, unclear entitlements |
| Security/privacy contact | Suspected security/data exposure |
| Contract/procurement/legal contact | Notification obligations, disputes, SLAs, evidence access rights |

Exact names and contacts depend on contracts; use verified contacts only.

### 20.2. Delta-based escalation messages

Include:

- Internal incident ID and vendor case ID;
- Current impact and change since last update;
- Scope/window/request references;
- Unanswered questions;
- Concrete action requested from the vendor;
- Support target/checkpoint;
- Approved point of contact and bridge/channel.

Never blast generic emails to an entire contact list without assigning an owner.

### 20.3. When one vendor says it is waiting on another

Ask them to state:

- Exactly what data/action they are waiting on;
- Which party must supply it;
- Related case/reference IDs;
- Independent checks runnable in parallel;
- Who owns bringing back updates;
- Next checkpoint.

The IC keeps internal investigation and authorized mitigations moving meanwhile.

## 21. Tracking cross-vendor actions

One shared action table stops vendors and internal teams from waiting passively on each other without owners.

| Action ID | Action | Owner | Dependency | Due/checkpoint | Outcome |
| --- | --- | --- | --- | --- | --- |
| ACT-01 | Trace edge request references | Vendor C engineer | Evidence E-01 | 02:40 UTC | Pending |
| ACT-02 | Confirm partner ingress/egress mapping | Integration partner | IDs E-02 | 02:35 UTC | Pending |
| ACT-03 | Check PSP merchant quota | Vendor D support | Account alias M1 | 02:45 UTC | Pending |
| ACT-04 | Inspect egress/NAT path | Internal Platform | Cloud flow logs | 02:30 UTC | In progress |
| ACT-05 | Reconcile UNKNOWN payments | Internal Data Owner | PSP status refs | 03:00 UTC | In progress |

Timings are illustrative. Assign concrete on-call roles/individuals rather than company names alone.

### 21.1. Actions with dependencies need fallbacks

If ACT-02 depends on a partner returning mappings yet the partner lags, define an alternate check: internal gateway IDs, edge logs, or provider lookups. Avoid serial chains where everything stalls if one vendor drags.

### 21.2. Actions need expected outputs

“Investigate” is not an output. Specify “confirm whether request ID X reached ingress; if yes, return timestamp and processing state; if no, state checked log scope.” That gives the IC actionable results.

## 22. Multi-vendor incident coordination workflow

### 22.1. Detection and command

1. Declare incident based on user/business impact.
2. Assign IC, Technical Lead, Vendor Liaison, Data/Business Owner, Communications, and Scribe.
3. Lock initial goals: protect customers, prevent data harm, reduce load.
4. Sketch initial dependency graph and spot shared failure domains.

### 22.2. Parallel investigation

1. Split workstreams by failure domain.
2. Give every workstream a hypothesis, evidence target, owner, and checkpoint.
3. Open/update vendor cases via right routes and priorities.
4. Join request references and timelines.
5. Tag findings confirmed/credible/investigating/unknown.
6. Mitigate safely without waiting on final attribution.

### 22.3. Mitigation and recovery

1. IC evaluates blast radius, risks, and authority.
2. Authorized owners execute changes at respective boundaries.
3. Scribe logs decisions, scope, rollbacks, and verification.
4. Vendor Liaison gathers mitigation updates and support evidence.
5. Data Owner verifies transaction states/reconciliation.
6. Communications publishes fact-based updates.

### 22.4. Closeout

1. Verify user outcomes, data integrity, and backlogs.
2. Record vendor mitigated, internal recovered, and case resolved separately.
3. Finalize customer notices and pending-work handoffs.
4. Archive evidence/case links per retention policy.
5. Schedule postmortem with action owners and retests.

## 23. Multi-vendor incident record YAML template

~~~yaml
multi_vendor_incident:
  version: "example-1.0"
  incident_id: "<internal-incident-id>"
  service: checkout
  journey: prepaid-payment
  severity: "<internal-severity>"
  incident_commander: "<role-or-oncall>"
  technical_lead: "<role-or-oncall>"
  vendor_liaison: "<role-or-oncall>"
  data_business_owner: "<role-or-oncall>"

  impact:
    first_observed_at: "<ISO-8601-UTC>"
    current_window: "<start/end UTC>"
    eligible_logical_operations: "<measured-count>"
    timely_valid_completion: "<current-vs-baseline>"
    affected_scope:
      - "<region>"
      - "<operation-type>"
    unknown_business_operations: "<count-and-owner>"

  dependency_graph:
    - id: cloud-network
      provider: "<vendor-legal-or-service-name>"
      relationship: direct
      internal_owner: platform-oncall
      support_case_id: "<case-reference>"
      scope: "<account-region-component>"
      state: INVESTIGATING
    - id: dns
      provider: "<vendor-name>"
      relationship: direct
      internal_owner: dns-oncall
      support_case_id: "<case-reference>"
      scope: "<zone-resolver-region>"
      state: UNKNOWN
    - id: payment-processor
      provider: "<vendor-or-integrator>"
      relationship: through-integrator
      internal_owner: payments-oncall
      support_case_id: "<case-reference>"
      upstream_case_id: "<if-shared-and-permitted>"
      scope: "<merchant-endpoint-region>"
      state: INVESTIGATING

  workstreams:
    - id: ws-network
      lead: platform-oncall
      hypothesis: "<testable-hypothesis>"
      evidence_refs:
        - "<evidence-id>"
      next_action: "<specific-output>"
      checkpoint: "<timestamp>"
      confidence: INVESTIGATING
    - id: ws-payment
      lead: payments-oncall
      hypothesis: "<testable-hypothesis>"
      evidence_refs:
        - "<evidence-id>"
      next_action: "<specific-output>"
      checkpoint: "<timestamp>"
      confidence: CREDIBLE

  responsibility:
    internal_service_accountable: "<service-owner>"
    internal_incident_command: "<incident-commander>"
    vendor_component_owners:
      - "<provider-and-component>"
    change_approvers:
      - "<role>"
    contract_review_owner: "<procurement-legal-role>"

  decisions:
    - id: DEC-01
      decision: "<decision>"
      evidence: "<evidence-reference>"
      approver: "<authorized-role>"
      operator: "<role>"
      scope: "<bounded-scope>"
      rollback: "<rollback-plan>"
      stop_conditions:
        - "<guardrail>"

  communication:
    customer_update_owner: "<communications-role>"
    next_update_at: "<timestamp>"
    approved_message_reference: "<reference>"

  evidence_governance:
    internal_record: "<restricted-reference>"
    vendor_shared_pack: "<approved-reference>"
    security_privacy_review: "<approval-reference>"
    retention_policy: "<policy-reference>"
~~~

This is a training record template, not a mandatory schema. Never put secrets, PII, raw payloads, or confidential contract clauses in shared files. Populate placeholders with verified data under proper access controls.

## 24. RACI/ownership YAML sample

~~~yaml
responsibility_map:
  service_accountability:
    service_owner: "<internal-role>"
    accountable_for_customer_outcome: true

  incident_command:
    incident_commander: "<internal-role>"
    technical_lead: "<internal-role>"
    vendor_liaison: "<internal-role>"
    scribe: "<internal-role>"

  vendors:
    - provider: "<vendor-A>"
      relationship: direct
      component: cloud-network
      internal_owner: platform-oncall
      vendor_support_route: "<verified-route-reference>"
      change_authority: vendor-operator
      internal_approver: platform-change-approver
    - provider: "<vendor-B>"
      relationship: reseller
      component: payment-integration
      internal_owner: payments-integration
      upstream_visibility: "<contract-confirmed>"
      escalation_route: "<verified-route-reference>"

  activities:
    incident_severity:
      accountable: incident-commander
      responsible:
        - service-oncall
      consulted:
        - service-owner
        - data-business-owner
      informed:
        - vendor-liaison
    vendor_case_coordination:
      accountable: vendor-liaison
      responsible:
        - vendor-liaison
      consulted:
        - technical-lead
      informed:
        - incident-commander
    business_reconciliation:
      accountable: data-business-owner
      responsible:
        - payments-data-oncall
      consulted:
        - vendor-liaison
        - technical-lead
      informed:
        - incident-commander
~~~

This illustrative YAML captures ownership, while real authority still flows from role policies and contracts. Verify owners/contacts before every use.

## 25. Multi-vendor shared update template

~~~text
MULTI-VENDOR INCIDENT UPDATE
Internal incident: <INC-ID>
As of: <ISO 8601 UTC>
Incident Commander: <role>
Customer impact: <measured scope and user outcome>

DEPENDENCIES / CASES:
- <Vendor A / component / case ID / current state / next checkpoint>
- <Vendor B / component / case ID / current state / next checkpoint>
- <Vendor C / component / case ID / current state / next checkpoint>

CONFIRMED FACTS:
- <fact, source, time window, scope>

HYPOTHESES:
- <hypothesis, confidence, owner, next test>

UNKNOWN:
- <question, missing evidence, owner>

WORKSTREAM ACTIONS:
- <action ID / owner / expected output / checkpoint>

DECISIONS:
- <decision / approver / scope / stop condition>

BUSINESS AND DATA:
- <pending/UNKNOWN/duplicate/backlog and owner>

NEXT UPDATE:
- <timestamp, timezone, channel, owner>
~~~

### 25.1. Keep updates neutral

Avoid “Vendor A blames Vendor B.” Write “Vendor A confirms requests left edge; Vendor B has not located requests at ingress within checked log scope. Both sides are matching correlation IDs and clock windows; drop boundary remains undetermined.”

## 26. Customer and stakeholder communications

### 26.1. What customers need to know

- Affected journeys/features;
- Verified scope;
- What to do or avoid doing;
- Pending operation statuses if any;
- Lookup channels and next update time;
- How to reach support.

Avoid naming vendors or debating internal blame unless helpful to users and explicitly approved.

### 26.2. What internal stakeholders need to know

- Incident severity and customer/business impact;
- Workstreams and owners;
- Vendor cases and support status;
- Facts/hypotheses/unknowns;
- Mitigations, decisions, risks, next checkpoints;
- Pending/data integrity and customer messaging.

### 26.3. Avoid blame in communications

Never publish “incident caused by provider X” unless verified and cleared through communications governance. Say “an external dependency is under joint investigation with relevant teams; we are safeguarding transactions and will share verified updates.”

## 27. Shift handoffs

Incoming responders need full context without rebuilding the incident from zero.

### 27.1. Handoff checklist

1. Internal incident ID, severity, current IC, and service owner;
2. Dependency graph, vendor/legal relationships, and component owners;
3. Vendor case IDs, priorities, support owners, escalation routes;
4. Shared timeline and timestamps/timezones;
5. Evidence index, request mappings, and sharing rules;
6. Workstream hypotheses, confidence, findings, and next tests;
7. Decisions, approvals, changes, rollbacks, and stop conditions;
8. Pending/UNKNOWN/duplicate/backlog status and Data Owner;
9. Published customer/stakeholder messages;
10. Next checkpoint, escalation triggers, and decision authorities.

### 27.2. Highlight disagreements in handoffs

If Vendors A and B report conflicting findings, record exactly what each confirmed, in which scope and timeframe. Never smooth away technical disagreements that still need verification.

## 28. Closing operational incidents before root cause is known

An incident can recover via workarounds while root cause remains open. You neither have to keep operational response open forever nor invent a final cause.

### 28.1. Closing with managed unknowns

Close the operational incident when:

- User outcomes and data states meet criteria;
- Mitigations are stable;
- Workarounds and residual risks have named owners;
- Unknowns are documented with follow-up investigations;
- Vendor cases and evidence are linked;
- Stakeholders are briefed.

### 28.2. Keep investigation follow-ups open

Open a problem/RCA work item capturing:

- Unanswered questions;
- Missing evidence;
- Vendor contacts/cases;
- Owners and due dates;
- Recurrence risk;
- Required verification checks or retests.

### 28.3. Root causes are often multi-factor

Never force a postmortem onto a single vendor. Document triggers, amplifiers, latent conditions, and recovery gaps from evidence, keeping confirmed facts separate from hypothesized contributors.

## 29. Case study A — Cloud egress, CDN, and integration partner

### 29.1. Context

Checkout runs in cloud region A. Egress passes through NAT to CDN/WAF and onward to an integration partner. During one window, some requests reset and others time out at the partner. Cloud dashboards show no compute saturation; CDN says requests forwarded; partner does not see several request IDs.

### 29.2. Assignments

- IC: owns user impact, severity, and mitigation;
- Platform workstream: NAT/egress flow logs, connection resets;
- Edge workstream: POP, WAF, edge request IDs;
- Partner workstream: ingress/egress mappings and upstream PSP case;
- Payments Data: UNKNOWN operations and reconciliation;
- Vendor Liaison: case IDs, evidence packs, checkpoints.

### 29.3. Checks

1. Sample requests from the same time window;
2. Join internal traces with edge IDs and partner IDs;
3. Verify whether requests exited edge or dropped ahead of partner ingress;
4. Compare source/destination, regions, connection phases;
5. Inspect retry attempts and client deadlines;
6. Flag requests lacking sufficient correlation data.

### 29.4. Lesson

Never use “cloud healthy” to rule out egress/NAT paths. Never use “CDN forwarded” to prove partner ingress received requests. Every boundary needs its own IDs and evidence.

## 30. Case study B — Reseller and upstream PSP

### 30.1. Context

The organization buys payment integration through a reseller. Reseller says the PSP is investigating; PSP status page reads Operational; merchant account gets 429s. Reseller declines to share the upstream case ID under internal rules.

### 30.2. Actions

- Confirm reseller as contracted provider and check support obligations;
- Ask reseller for case owner, priority, upstream status, and checkpoint per entitlements;
- Send merchant alias, endpoint, 429 references, and `Retry-After` evidence via secure route;
- Keep internal retry/concurrency caps active;
- Never create new keys/accounts to bypass quotas;
- Log clearly which upstream details the reseller cannot provide.

### 30.3. Lesson

The reseller may own the commercial contract while the PSP operates the platform—and your organization retains end-to-end accountability for checkout. Escalate within agreement boundaries rather than assuming upstream access rights.

## 31. Case study C — Shared DNS affecting multiple vendors

### 31.1. Context

Logins, payments, and notifications hit connect timeouts together. Three separate vendors all report Operational. Workloads share a managed recursive DNS resolver where several lookups return SERVFAIL.

### 31.2. Analysis

Symptoms likely share a common failure domain, yet still check:

- Resolver query/error rates;
- Affected zones/records;
- Which workloads/regions hit that resolver;
- Caching and negative caching;
- Whether connection reuse pins old endpoints;
- Whether failure timestamps match across journeys.

### 31.3. Actions

DNS workstream checks resolver; each service owner checks user impact; Vendor Liaison opens a case with the managed DNS provider; IC coordinates scoped mitigation. Never spawn three isolated incidents letting each team blame its respective vendor.

## 32. Case study D — Payment provider committed while internal ledger stayed uncommitted

### 32.1. Context

PSP confirms several authorize calls succeeded. The integration partner returned responses slowly; checkout timed out and ledger DB hit lock contention. Users see pending.

### 32.2. Ownership

- PSP confirms provider-side transaction states by reference;
- Partner confirms request/response mappings and callback delivery;
- Internal Payments/Data Owner owns ledger/order state;
- IC coordinates incident and customer impact;
- Vendor Liaison manages linked cases.

### 32.3. Actions

Hold operations UNKNOWN pending status queries/reconciliation; never retry with fresh idempotency keys; process ledger updates safely along transaction boundaries; match provider references to internal operations. Never assign final blame solely from the fact PSP authorized first.

## 33. Case study E — Multiple vendors propose conflicting mitigations

### 33.1. Context

CDN proposes shifting traffic to another POP; cloud provider proposes swapping egress routes; integration partner proposes raising timeouts and concurrency. Applying all three at once hides which worked and risks flooding the PSP.

### 33.2. Handling

1. IC asks every proposal for scope, expected effect, risk, and rollback.
2. Technical Lead checks dependency graph for interacting changes.
3. Security/Network/Data owners review within authority.
4. Sequence steps that discriminate hypotheses cleanly.
5. Change one variable group at a time whenever possible.
6. Set stop conditions and observe after each step.
7. Log decisions and notify all workstreams.

## 34. Case study F — Zero vendors admit fault while user impact is clear

### 34.1. Context

Checkout completion drops while multiple vendor statuses stay green. Available evidence shows rising latency across boundaries, yet request correlation is sampled and some vendor log retention expired.

### 34.2. Handling

- Anchor the incident on customer impact;
- State evidence and sampling gaps transparently;
- Lean on independent telemetry: gateway counters, business ledgers, RUM, synthetics;
- Collect fresh samples in the live window;
- Ask each vendor to confirm the exact scope they checked;
- Mitigate by risk and blast radius;
- Open follow-up investigations for unresolved unknowns.

The IC never needs a vendor confession to shed load, switch to degraded mode, or communicate with customers.

## 35. Multi-vendor incident drill

### 35.1. Objectives

Tabletops test whether learners can:

1. Draw dependency graphs and spot shared failure domains;
2. Separate service accountability, component ownership, and contractual liability;
3. Assign IC, Technical Lead, Vendor Liaison, and Data/Business Owner;
4. Split workstreams and build RACI;
5. Link request IDs/timestamps across boundaries;
6. Manage vendor cases and escalations;
7. Resolve conflicting statements between two vendors;
8. Decide mitigations by authority and blast radius;
9. Communicate neutrally within verified scope;
10. Hand off and close out with owned unknowns.

### 35.2. 60-minute tabletop scenario

| Time | Inject | Expected response |
| --- | --- | --- |
| 00:00 | Checkout completion drops in region A | IC declares incident by impact |
| 00:05 | Cloud A reports normal compute | Do not rule out egress/network |
| 00:10 | CDN C says requests forwarded | Ask for edge IDs/time window |
| 00:15 | Partner cannot find several request IDs | Join boundary IDs, check clocks |
| 00:20 | PSP D reports Operational yet merchant gets 429s | Inspect account quotas/scope |
| 00:25 | Reseller refuses to share upstream case ID | Check contract route, ask for minimum status updates |
| 00:30 | Each vendor recommends a different mitigation | IC/Technical Lead sequence and gate approvals |
| 00:35 | UNKNOWN payments found | Data Owner blocks blind retries/failover |
| 00:40 | Customers ask who caused the outage | Communications uses facts/unknowns |
| 00:45 | One vendor marks Resolved while SLIs stay degraded | Keep incident open and continue verification |
| 00:50 | IC handoff with three open vendor actions | Hand off case IDs, owners, checkpoints |
| 00:55 | Recovery stable while root cause stays incomplete | Close operational incident; open RCA follow-up |

Numbers and scenarios are training assumptions. Never feed real production data into tabletops; live game days need approvals, test accounts, scope, and stop conditions.

### 35.3. Evaluation criteria

| Criterion | PASS when | Needs improvement when |
| --- | --- | --- |
| Accountability | Maintains end-to-end internal IC/service owner | Waits on vendors to command internal incident |
| Dependency graph | Maps direct/transitive/shared nodes | Lists only vendor names |
| RACI | Clear single Accountable and approvers per task | Multiple As or zero As |
| Evidence | Joins IDs/time/scope across boundaries | Relies on bare dashboard screenshots |
| Attribution | Tracks confidence and unknowns | Jumps to fault conclusions prematurely |
| Vendor process | Tracks cases/priorities/routes/checkpoints cleanly | Duplicate tickets without owners |
| Change authority | Mitigations have approvals/scope/rollbacks | Executes unreviewed vendor email tips |
| Data safety | Protects UNKNOWNs and privacy | Blind retries/failovers, shares raw PII |
| Communications | Clear facts, impact, next updates | Blames vendors or guesses causes |
| Handoff | Complete cases, actions, evidence, owners | Next shift rebuilds state from scratch |

## 36. Postmortems on multi-vendor accountability

### 36.1. Learning questions

- Did the dependency graph reflect direct/transitive/shared dependencies?
- Did ownership maps list accurate operators, resellers, primes, and subcontractors?
- Were one internal IC and one accountable Service Owner clearly active?
- Did workstreams hold hypotheses, evidence, owners, and checkpoints?
- Did RACI assign one clear Accountable per activity?
- Did all vendors get matching time windows and request references?
- Did anyone mistake a status code at one boundary for a whole-system cause?
- Was correlation lost from sampling, short retention, or missing ID mappings?
- Did any vendor lack verified support routes or after-hours contacts?
- Were mitigations properly authorized with rollback plans?
- Were customer communications neutral and accurately scoped?
- Were contract/SLA reviews kept off technical recovery bridges?
- Did pending/UNKNOWN/backlog tasks keep clear owners after vendor cases closed?

### 36.2. Verifiable action items

| Action | Owner | Acceptance criteria |
| --- | --- | --- |
| Update dependency graphs and shared failure domains | Architecture/Service Owner | Tabletop traces upstream paths accurately |
| Build vendor ownership/escalation matrix | Vendor Manager | Primary/alternate routes verified |
| Add cross-boundary request ID mapping | Observability/Integration Owner | Drill joins operations to provider references |
| Standardize RACI and change authority | Incident Management Owner | Tabletop assigns accurate A/R/approvers |
| Establish secure evidence-sharing workflow | Security/Privacy | Cross-vendor sample pack audit passes |
| Drill multi-vendor bridges and handoffs | SRE/Incident Manager | Incoming shift retains all actions/owners |
| Review contractual support obligations | Procurement/Legal | Tiers, notifications, and escalations confirmed |

Actions need owners, due dates, completion evidence, and retests—never vague asks like “vendors should coordinate better.”

## 37. Competency acceptance checklist for multi-vendor responsibility

- [ ] Distinguished service accountability, incident command, component ownership, technical responsibility, and contractual liability.
- [ ] Maintained one accountable Service Owner for end-to-end customer outcomes.
- [ ] Kept one internal Incident Commander throughout incidents.
- [ ] Dependency graphs capture direct, transitive, and shared dependencies.
- [ ] Ownership maps list operators, internal owners, support routes, contractual relationships, and change authorities.
- [ ] Separated direct vendors, resellers, prime contractors, integrators, and subprocessors.
- [ ] Verified primary/alternate contacts and after-hours escalations.
- [ ] Divided workstreams by failure domain with leads, hypotheses, evidence, and checkpoints.
- [ ] RACI gives one clear Accountable per task; never uses RACI to rule on legal liability.
- [ ] Vendor Liaison maintains case IDs, priorities, support owners, updates, and escalations.
- [ ] Evidence mappings join logical operations, attempts, traces/spans, edge/partner/provider refs, and business states.
- [ ] Timestamps carry timezones, clock sources, windows, and freshness.
- [ ] Separated facts, hypotheses, unknowns, confidence, and scope.
- [ ] “Ruled out” always states verified bounds.
- [ ] Maintained one canonical timeline and decision log.
- [ ] Multi-vendor bridges enforce agendas, roles, action owners, and checkpoints.
- [ ] Vendor claims never override internal telemetry or user impact.
- [ ] Mitigations verify authority, blast radius, scope, approvals, rollbacks, and post-change checks.
- [ ] Never blindly fail over or retry stateful UNKNOWN operations.
- [ ] Shared evidence is redacted and cleared for permissions/contracts.
- [ ] Separated and verified SLAs, support targets, and notification duties per contract.
- [ ] Converted vendor disputes into joint checks rather than demanding bridge confessions.
- [ ] Kept customer communications focused on journeys and impact without blame.
- [ ] Handoffs include dependency graphs, case IDs, actions, decisions, evidence, owners, and next checkpoints.
- [ ] Closed operational incidents cleanly while retaining tracked unknowns and follow-up owners.
- [ ] Postmortems assign owned, dated, evidenced, retested actions.
- [ ] Tabletops drilled resellers, upstream vendors, shared dependencies, and conflicting mitigations.

**Key takeaway:** In multi-provider incidents, **one internal Incident Commander directs service response; each workstream investigates a failure domain; each vendor owns its component and contractual scope; the Service Owner remains accountable end-to-end to customers**. Use dependency graphs, RACI, timelines, and request references to connect teams. Keep facts separate from hypotheses, change rights separate from legal liability, and technical recovery separate from business outcomes. You never need a vendor admission of fault before protecting users, shedding load, or restoring service.
