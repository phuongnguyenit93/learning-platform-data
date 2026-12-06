# Coordinating with Providers Using Evidence and Support Case IDs

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** Checkout starts timing out when calling the payment gateway. Internal dashboards show p99 spiking in one region while provider HTTP 2xx rates remain fairly high. On-call opens a ticket saying “payment API is down” without providing timestamps, endpoints, merchant accounts, request references, or affected transaction counts. Provider support replies that the status page is green and asks for more details. Meanwhile, responders must keep managing the incident, safeguard unknown-state transactions, and update customers.

An effective support request is not just an email describing an error. It is a **verifiable evidence pack** enabling the vendor to pinpoint the exact service, account, region, requests, and timeframe—while helping Incident Command track accountability, decisions, and impact throughout the incident. The goal is bringing both organizations to the same picture of events without leaking sensitive data or presenting hypotheses as conclusions.

In **DEVOPS_INCIDENT_MANAGEMENT**, vendor coordination is part of incident coordination: detecting and classifying impact severity, establishing Incident Command, running parallel investigations, mitigating safely, verifying recovery, communicating, and capturing lessons in postmortems/runbooks. Vendors may operate a critical component, yet **the organization using the service remains accountable for understanding and managing impact on its own user journeys**.

**Learning outcomes:** After this lesson, learners will be able to:

1. Distinguish **Incident Commander, Technical Lead, Vendor Liaison, Service Owner, Communications, and Scribe** roles.
2. Assemble an evidence pack containing incident ID, endpoint/method, account/tenant, region, timestamps, request IDs, metrics, and business impact.
3. Link **logical operation → attempt → trace/span → provider request reference → business outcome**.
4. Record timestamps with timezones, clock sync checks, observation windows, sample counts, and data sources.
5. Separate **facts, hypotheses, unknowns, impact, and requests for action** in tickets.
6. Provide redacted logs/traces compliant with privacy, security, contracts, and access rules.
7. Quantify impact by percentages, counts, cohorts, regions, durations, and data fallout.
8. Open, prioritize, track, and escalate support cases per contractual workflows.
9. Coordinate vendor investigation/mitigation while internal teams respond independently in parallel.
10. Verify mitigation via user outcomes and data integrity rather than status pages or “resolved” replies alone.
11. Hand off vendor cases, evidence, decisions, and pending tasks across shift rotations.
12. Conduct blameless postmortems and improve two-way support quality.

## 1. Why coordinate with vendors using structured evidence?

External dependencies can impact logins, payments, SMS/email, DNS, CDNs, cloud control planes, identity, databases, or event delivery. During incidents, the two sides typically see **different slices**:

- Consumer sees user journeys, timeouts, retries, queues, and business outcomes.
- Vendor sees internal infrastructure telemetry, accounts, endpoints, regions, quotas, and requests reaching their ingress.
- Network/Platform sees DNS, TLS, egress, routing, and packet behavior.
- Business/Data owners know final order, transaction, or booking states.

Neither party holds enough data alone to infer the whole path. Vague tickets force round-trip clarifications, delay diagnosis, and invite blame debates.

### 1.1. Evidence shortens back-and-forth cycles

A strong support request answers upfront:

1. **What is affected?** API, method, product, account, region, tenant.
2. **When?** Start time, worst window, current time, timezone.
3. **How bad?** Counts, rates, p95/p99, timeouts, 429/5xx, affected operations.
4. **Which requests?** Shareable provider request IDs.
5. **Which journeys?** What users cannot complete; what data is pending/UNKNOWN.
6. **What was already checked?** DNS/connect/TLS/pool/upstream, releases/configs, competing hypotheses.
7. **What do we need from the vendor?** Confirm receipt, trace request IDs, check quotas/regions, propose mitigation, commit to an update time.

### 1.2. A ticket does not replace Incident Command

A vendor ticket is **one workstream**. The Incident Commander still must:

- Manage severity and overall impact;
- Assign the vendor point of contact;
- Maintain a shared timeline/decision log;
- Coordinate internal mitigations;
- Update stakeholders and customers;
- Verify recovery using internal measurements.

Never let multiple engineers file separate tickets or ask the vendor for conflicting config changes.

## 2. Roles when coordinating with providers

| Role | Responsibilities | Should NOT substitute for |
| --- | --- | --- |
| **Incident Commander (IC)** | Severity, response goals, priorities, escalation, update cadence | Never infer root cause from a ticket alone |
| **Vendor Liaison** | Open/maintain case, send evidence, track support owner/ETA/checkpoints | Never unilaterally accept technical/business risks |
| **Technical Lead** | Analyze request path, logs/traces, hypotheses, mitigation plans | Never halt internal investigation waiting on vendor cases |
| **Service Owner / On-call** | User impact, SLIs, affected cohorts, service state | Never send dashboard screenshots missing definitions |
| **Data/Business Owner** | Transaction states, consistency, financial/booking risks | Never assume client timeouts equal failed transactions |
| **Security/Privacy** | Shareable data scope, redaction, approved transfer channels | Never let secrets/tokens leak into public tickets |
| **Communications Lead** | Internal, customer, and partner messaging | Never publish hypotheses as confirmed facts |
| **Scribe** | Timeline, ticket IDs, request IDs, decisions, handoffs | Never retain unnecessary sensitive data |

### 2.1. One primary liaison, parallel technical depth

Vendor Liaison is the **primary coordination point**, not the sole technical analyst. Technical Lead can speak directly with vendor engineers on a bridge with Liaison/IC visibility, provided all requests, replies, changes, and decisions flow back into the shared incident record.

### 2.2. Authority and accountability

- The vendor decides changes inside vendor-managed infrastructure.
- The consuming organization decides consumer, traffic, data, fallback, and customer-messaging changes under internal policy.
- IC coordinates and escalates; IC does not automatically accept financial, security, or data risks.
- Security/Legal/Procurement may join when data-sharing rules, contract duties, or support tiers come into play.

## 3. Evidence chain from user to vendor

A failure can traverse many layers before hitting a provider:

~~~mermaid
flowchart LR
    U["User journey"] --> E["Edge / Gateway"]
    E --> S["Service"]
    S --> A["SDK / Adapter"]
    A --> N["DNS / Network / TLS"]
    N --> V["Vendor endpoint"]
    V --> R["Provider processing"]
    R --> B["Business outcome"]
    E -.-> L["Logs / metrics / traces"]
    S -.-> L
    A -.-> L
    N -.-> L
    V -.-> P["Provider request reference"]
    P -.-> L
    B -.-> D["Business ledger / state"]
~~~

Each layer generates distinct identifiers:

- `incident_id`: internal incident identifier;
- `business_operation_id`: identifier for one business intent;
- `request_id`/`correlation_id`: request ID across services;
- `trace_id`/`span_id`: distributed trace and segment IDs;
- `provider_request_id`: vendor-side lookup ID;
- `transaction_id`/`payment_reference`: business transaction ID;
- `support_case_id`: vendor support ticket/case ID.

**Never treat these IDs as interchangeable.** Internal `trace_id`s may not exist in vendor systems; provider request IDs may appear only in headers or bodies. Store explicit mappings between IDs instead of pasting unexplained strings.

## 4. Separating facts, hypotheses, unknowns, and requests

Tickets should separate four buckets:

| Group | Meaning | Example |
| --- | --- | --- |
| **Fact** | Observed with verified source | 37 calls to endpoint X returned 504 at gateway in stated window |
| **Hypothesis** | Explanation under investigation | Provider responses may be slow in region A |
| **Unknown** | Insufficient data yet | Uncertain whether requests committed at provider |
| **Request** | Action needed from vendor | Look up provider reference IDs and confirm receive/process status |

### 4.1. Expressing confidence accurately

Prefer:

- **Confirmed:** Direct source and clear definition.
- **Observed:** Seen in telemetry, causation unproven.
- **Consistent with:** Fits one hypothesis without ruling out others.
- **Not observed:** Absent in specific telemetry/path—not proof it never happened.
- **Unknown / not verified:** Cannot currently confirm.

Avoid writing “vendor caused an outage” when evidence shows only client timeouts. Write “client recorded response timeouts after sending requests; we need the vendor to confirm whether requests were received/processed”—that is accurate and drives a concrete check.

### 4.2. Every key claim needs source and scope

Attach to every important statement:

**claim → source → time window → scope → sample/count → limitation**.

For instance, “authorize p99 rose” must state where measured (client adapter vs. provider), endpoint/method, region/account, window, sample count, and timeout/sampling handling. Never paste a bare chart screenshot without context.

## 5. Minimum evidence pack

A well-structured evidence pack covers:

| Section | Contents | Purpose |
| --- | --- | --- |
| **Incident identity** | Internal incident ID, severity, service owner, Vendor Liaison | Links cross-team channels |
| **Vendor scope** | Product/API, endpoint/method, account/tenant, region, environment | Locates exact vendor system |
| **Time** | First observed, last observed, windows, timezone, clock source | Scopes telemetry queries |
| **Impact** | Journey, eligible operations, failed/slow/pending, customer scope | Prioritizes by consequence |
| **Identifiers** | Redacted provider request IDs, correlation IDs, trace refs, transaction refs | Traces specific requests |
| **Latency/errors** | p50/p95/p99, histogram/thresholds, 429/5xx/timeouts, sample counts | Describes degradation profile |
| **Client path** | DNS/connect/TLS/pool/queue/upstream timings, SDK/config version | Separates local from upstream |
| **Data safety** | UNKNOWNs, duplicate risk, callbacks/backlogs, reconciliation owner | Prevents harmful side effects |
| **Changes** | Nearby release/config/secret/cert/routing changes | Spots correlated changes |
| **Tests** | Synthetics/canaries, regional comparisons, reproduction steps | Tests hypotheses |
| **Actions requested** | Specific questions and tasks for the vendor | Avoids symptom-only tickets |

### 5.1. Separate summary from appendices

Put a **one-page summary** at the top of the ticket: impact, time, scope, top metrics, representative request IDs, and concrete questions. Place long logs/traces, CSVs, charts, and full reference tables in appendices via approved channels. Support engineers should grasp key signals within minutes rather than wading through thousands of log lines.

### 5.2. Do not dump all data you have

Share only what is **necessary for vendor verification**. More logs are not automatically better; excess data risks leaking PII, secrets, or payment payloads and buries high-signal references.

## 6. Request IDs and correlation IDs

### 6.1. Who generates which ID?

| ID | Typically generated by | Scope |
| --- | --- | --- |
| Internal incident ID | Incident tooling / organization | One incident |
| Business operation ID | Business application | One intent |
| Client request/correlation ID | Gateway/service/client | One request or chain per contract |
| Trace ID | Tracing instrumentation | One distributed trace |
| Span ID | Tracing instrumentation | One span in a trace |
| Provider request ID | Vendor/provider | One request they recognize |
| Transaction/reference ID | Vendor or business ledger | One business transaction |
| Support case/ticket ID | Vendor support | One support request |

### 6.2. Capturing provider references

Depending on contract, provider references live in:

- HTTP response headers;
- JSON response bodies;
- Webhook events;
- Transaction lookup portals/APIs;
- Vendor gateway/proxy responses.

Record **field name, source, timestamp, and mapping to internal operation ID**. If requests time out before any reply arrives, no provider reference may exist; mark `NOT_RECEIVED` or `UNKNOWN` rather than inventing fake IDs.

### 6.3. Never substitute personal data for IDs

Never send emails, phone numbers, names, card numbers, bearer tokens, or full payloads just to help a vendor find requests. Ask the vendor **which minimal opaque reference suffices for lookup** and transmit via secure channels.

### 6.4. Sample mapping table

| Internal operation | Attempt | Internal trace | Provider reference | Outcome |
| --- | --- | --- | --- | --- |
| `op-7f2a` | 1 | `trace-a91` | `req-v-102` | 504 at gateway; provider state unknown |
| `op-7f2a` | 2 | `trace-b14` | `req-v-118` | 200 / authorized |
| `op-91c0` | 1 | `trace-c77` | Not received | Connect timeout before send, per client evidence |

IDs here are **illustrative placeholders**, not real identifiers. In live incidents, share only approved IDs while storing the full map inside access-controlled incident records.

## 7. Timestamps, timezones, and observation windows

Wrong timestamps or missing timezones send vendors searching the wrong logs, especially across UTC, local time, and client clocks.

### 7.1. Formatting time

Prefer ISO 8601 with explicit offset or UTC, e.g.:

~~~text
2026-12-01T03:14:25.482Z
2026-12-01T10:14:25.482+07:00
~~~

Both lines denote the exact same instant in UTC and UTC+07:00. Always state **timezone and precision** in tickets—never write “10:14” without date or timezone.

### 7.2. Multiple milestones needed

- **First observed:** Earliest evidence of degradation.
- **Last observed:** Most recent evidence.
- **Peak window:** Worst interval or window rich in request references.
- **Change window:** Nearby deploy/config/rotation timestamps.
- **Recovery window:** When signals improved and user journeys verified.
- **Sample interval:** Metrics aggregation window.

### 7.3. Clock synchronization

Clients, gateways, containers, hosts, and vendors can experience clock skew. Record timestamp source (app, proxy, browser, provider portal), precision if known, and clock-sync health. Account for skew when comparing logs across systems. **Never infer causal order from two close timestamps without checking clock sync.**

### 7.4. Keep windows tight yet contextual

Give the peak window for fast log queries, plus a pre-incident baseline and post-change window to highlight shifts. “Since this morning” is too broad; one isolated second may be too narrow. Anchor windows with representative request IDs.

## 8. Pinpointing the exact vendor scope

A vendor often runs multiple products, endpoints, regions, tenants, accounts, API versions, and tiers. “Vendor API is broken” fails to route to the right team.

| Field | Example description | Notes |
| --- | --- | --- |
| Product/service | Payment authorization API | Product name per contract/portal |
| Environment | Production / sandbox | Never mix test with production |
| API version | v2 / specific contract version | Version header/path |
| Endpoint/method | `POST /authorizations` | Mask internal hostnames if unneeded |
| Account/merchant/tenant | Shareable account alias or ID | Never send secrets/keys |
| Region/zone/POP | Affected region/POP | Use exact vendor region names |
| Operation type | authorize, capture, refund, query | Operations carry distinct SLAs/semantics |
| Client/SDK version | Adapter build/config version | Helps spot regressions |
| Network egress | NAT/source region or egress identity | Share per policy and need-to-know |

### 8.1. One account may share quotas

If multiple services/tenants share one merchant account or API key, vendor rate limits apply at account scope. State **verified or suspected scope** and ask the vendor to confirm—without ever sending secret keys to identify the account.

### 8.2. Distinguish user region from provider region

Users in region A do not guarantee requests processed in provider region A. Record **client origin, egress region, and provider endpoint/region/POP** separately when observable. If unknown, write `UNKNOWN` rather than guessing from IP addresses or hostnames.

## 9. Measuring latency and errors at the right phase

Vendors need to see whether requests slowed **before reaching them, inside their processing, or on the return path**.

### 9.1. Phase decomposition

~~~mermaid
flowchart LR
    A["Logical operation"] --> B["Pool / queue wait"]
    B --> C["DNS"]
    C --> D["Connect / TLS"]
    D --> E["Request upload"]
    E --> F["Provider processing"]
    F --> G["Response transfer"]
    G --> H["Local persistence"]
    H --> I["Business outcome"]
~~~

This depicts a simplified sequential path. Real traces may reuse connections, overlap phases, and run steps concurrently. Sum durations only when span boundaries are non-overlapping and measure the same operation.

### 9.2. Measurements to include

| Metric | Measured where | Meaning |
| --- | --- | --- |
| Pool acquisition wait | Client/adapter | Waiting on internal pool before sending |
| DNS duration | Resolver/client | Hostname resolution |
| Connect/TLS duration | Client/network | Transport establishment |
| Time to first byte (TTFB) | Client | Wait until first response byte (spans multiple phases) |
| Upstream service duration | Vendor if supplied | Vendor processing under their definition |
| Total client duration | Client | Total end-to-end client observation |
| Business completion time | Application/data | When business outcome confirmed |
| Queue age | Broker/consumer | Age of uncompleted async work |

**Client total duration does not equal provider processing time.** Ask the vendor where their timing metrics start and stop, and whether queueing/network/edge times are excluded.

### 9.3. Pair percentiles with sample counts and windows

Supply p50/p95/p99, histogram buckets/thresholds, sample counts, aggregation windows, and cohorts. Never sum hop p99s or average regional p99s. When volume is low, note statistical limits and add representative request samples or approved synthetics.

### 9.4. Timeouts and error origins

Separate:

- Client deadline expired locally;
- Gateway/proxy emitted 504;
- Provider returned HTTP 504;
- Load balancer reset;
- DNS/connect/TLS failed before send;
- Request sent yet response unobserved.

Record **`status source/origin`** wherever determinable. A 504 in client access logs does not prove the provider backend returned 504.

## 10. Measuring impact via business journeys

A vendor may see high API uptime while your users fail due to deadlines or uncommitted results.

### 10.1. From API to user outcome

Payment example:

1. User clicks pay.
2. Checkout creates a logical operation.
3. Adapter sends authorize request.
4. Provider approves, declines, or pends.
5. System persists payment/order state.
6. User sees outcome and guidance.

HTTP 200 at step 4 does not guarantee steps 5/6 finished. Client timeout at step 3/4 does not prove the provider skipped committing.

### 10.2. Quantifying impact

Include:

- Count of eligible **logical operations** in the window;
- Count and share completed accurately on time;
- Counts of timeouts/slow/pending/UNKNOWN/duplicates;
- p50/p95/p99 and sample counts;
- Affected tenants/regions/methods/operation types;
- Comparable pre-incident baseline;
- Estimated affected customers/transactions and calculation method;
- Financial, data, permission, booking, or contractual consequences.

Never treat attempts as customer counts. Never compute lost revenue by multiplying raw timeouts by average order value without accounting for retries, delayed completions, and traffic mix.

### 10.3. Short impact summary example

~~~text
Observed impact (internal measurement):
- Journey: prepaid checkout authorization
- Window: 2026-12-01T03:00:00Z to 2026-12-01T03:15:00Z
- Eligible logical operations: 8,420
- Timely valid completions: 6,930 (82.3%); baseline 98.7%
- Gateway timeouts: 740; pending/unknown outcomes: 126
- Provider request references available: 510
- Scope: production, region-a egress, prepaid card method
- Not included: COD checkout and subscription renewals
- Data risk: no duplicate confirmed at this checkpoint; reconciliation ongoing
~~~

Numbers above are **illustrative only**. In practice, derive from verified sources with explicit denominators, timezones, and cohorts.

## 11. Logs, traces, and sensitive data

Vendors often need context to locate requests, yet logs may hold PII, auth secrets, payment details, or sensitive business payloads. Before sending, determine **what is strictly necessary**, who may view it, and which channel is approved.

### 11.1. Fields to scrub

| Data category | Handling before sharing |
| --- | --- |
| Bearer tokens, API keys, client secrets, private keys | Never send; strip completely, never merely partially mask |
| Cookies/session IDs | Remove or swap with safe references |
| Card numbers, CVVs, account credentials | Never send via tickets; use approved provider references |
| Emails, phone numbers, names, addresses | Mask/pseudonymize unless required for investigation |
| Message/payload contents | Send only approved minimal fields; strip PII |
| Internal hostnames/IPs/topology | Share only when strictly needed and within policy |
| Database queries/records | Strip sensitive values; use approved query fingerprints/samples |
| Trace baggage/custom attributes | Audit against accidental tokens, user IDs, or payloads |
| Screenshots | Check tabs, URLs, tooltips, clipboards, notifications, and off-focus regions |

### 11.2. Redaction must preserve diagnostic utility

Good redaction replaces sensitive values with consistent per-sample placeholders like `CUSTOMER_A` or `TOKEN_REDACTED` so the vendor still sees correlations without real values. When linking the same entity across logs, use **pseudonymous references** generated per internal policy—never weak ad-hoc hashes of PII.

### 11.3. Pre-upload verification

1. Scan for secrets using organization-approved secret scanners.
2. Manually inspect sensitive fields and attachments.
3. Verify recipients, support portal, case visibility, and access lists.
4. Confirm retention, data residency, and transfer channel per contract.
5. Record who approved, evidence pack version, and share timestamp.
6. If a secret leak is detected, treat it as a security event per policy—never just delete a comment and move on.

### 11.4. Public vs. private tickets

A vendor may operate **public community forums, standard support portals, and secure support cases** with distinct visibility. Never post provider request IDs, account details, traces/logs, or customer data to public forums. If case confidentiality is unclear, ask the vendor before attaching granular evidence.

## 12. Transfer channels and attachment controls

| Channel | When appropriate | Verify |
| --- | --- | --- |
| Authenticated support portal | Standard tickets and attachments per contract | Case visibility, MFA, authorized contacts |
| Vendor-designated secure file transfer | Approved large or sensitive logs/traces | Expiry, access list, encryption, download audits |
| Policy-compliant encrypted email | Limited exchanges when portal is down | Recipient identity, key handling, retention |
| Authenticated incident bridge | Real-time coordination | Never paste secrets into chat/recordings |
| Public status/community page | Non-sensitive public notices | Never post private evidence here |

**Never use open public file-sharing links** for quick log uploads. If a vendor requests uploads outside familiar portals, verify the channel and recipient via known contractual contacts. Watch out for requests asking for credentials, MFA codes, or full production payloads via email/chat.

## 13. Creating safe reproductions

Vendors may need a reproduction to separate regressions, quotas, endpoints, and regions. Reproductions must have **controlled scope, data, load, and side effects**.

### 13.1. What a reproduction recipe should specify

- Environment: production observation vs. sandbox reproduction;
- Endpoint/method/API version and operation type;
- Client/SDK/build/config version;
- Region/egress path and approved account alias;
- Sanitized request shape;
- Timestamps/windows and attempt counts;
- Expected vs. observed results;
- Correlation/provider references if available;
- Stop conditions, load caps, and observer.

### 13.2. Never reproduce by adding load during an incident

Never run load tests, bulk-replay payments, send real SMS, delete data, or break production DNS just to prove a fault without authorization. When probing, use bounded **synthetic/read-only requests**, test accounts, or sandboxes per contract, explicitly noting whether probes traverse the exact same path as user traffic.

### 13.3. Failed reproduction does not refute an incident

A vendor may fail to reproduce if the bug triggers only on specific accounts, POPs, tenants, time windows, or peak traffic. Document tested conditions and gaps relative to production. “Could not reproduce” is a scoped result, not proof the impact never happened.

## 14. Structuring a strong support case

Write tickets so support engineers can **route, locate requests, grasp impact, and know exactly what to answer**.

### 14.1. Subject line

Template:

**[PROD][SEV-2][Payment Authorization][region-a/account-alias] Elevated latency and gateway timeouts since 03:00 UTC**

Include environment, internal severity, product/operation, scope, and symptom. Never put PII, secrets, or unproven root-cause claims in subject lines.

### 14.2. Opening summary

In 3–5 sentences, state:

1. Affected service/journey;
2. Start time and region/account/endpoint;
3. Impact magnitude and current status;
4. Representative request IDs;
5. Concrete actions requested from the vendor.

### 14.3. Detailed sections

1. Environment, product, API version, method;
2. Time window, timezone, clock source;
3. Baseline vs. current metrics, sample counts;
4. Error/status origin and phase timings;
5. Provider request references, correlation mapping;
6. Customer/business impact, pending/UNKNOWNs;
7. Client version, release/config changes;
8. Tests/hypotheses and results;
9. Internal steps already taken;
10. Specific questions and support asks;
11. Point of contact and update cadence;
12. Approved appendices and secure channel references.

## 15. Incident severity vs. vendor support priority

Internal incident severity and vendor support priority **need not match**. Each organization defines its own criteria, contracts, support hours, and entitlements.

### 15.1. Internal severity

Your organization assesses based on:

- Whether critical journeys are blocked;
- User and tenant counts/percentages;
- Financial, data, security, safety, or compliance impact;
- Propagation speed, self-healing likelihood, and mitigations;
- Risk of UNKNOWN/duplicate transactions or expiring backlogs.

### 15.2. Vendor support priority

The vendor may ask for:

- Product/service and tier;
- Production vs. sandbox;
- Scope and customer impact;
- Degradation vs. outage under contract definitions;
- Availability of workarounds;
- Authorized contacts and bridge phone numbers if required by terms.

Never inflate to the highest priority tier just for faster replies if contractual criteria are unmet. Supply evidence for accurate triage and **escalate via your account/support manager** if true impact is under-classified.

### 15.3. Describing impact without exaggeration

Instead of “all customers cannot pay,” write:

“Over a 15-minute window, 17.7% of logical prepaid checkout operations in region A missed their deadline; COD and subscription renewals were not observed to be affected. 126 operations are UNKNOWN requiring provider status checks.”

Numbers are examples; this phrasing conveys exact scope without misclaiming a total outage.

## 16. Support entitlement, SLAs, and response targets

SLAs, internal SLOs, support response targets, and time to restore are distinct concepts.

| Concept | Typically describes | Never infer |
| --- | --- | --- |
| **Service SLA** | Contractual service commitments and measurement terms | That every incident triggers compensation |
| **Support response target** | Initial vendor reply time by tier/priority | Time to complete fix |
| **Support coverage** | Hours/days/channels and purchased scope | 24/7 handling for every contact |
| **Internal SLO** | Consumer's experience target | That the vendor agreed to that target |
| **RTO/RPO** | Recovery/data-loss targets per design/contract | That they were met in the live incident |
| **Incident ETA** | Situational estimate if vendor offers one | Guaranteed commitment unless confirmed |

### 16.1. Know your support tier before incidents strike

Runbooks should document portals/contacts, service plans, shareable account IDs, priority definitions, after-hours routes, escalation managers, and renewal/entitlement status. Contract owners/Procurement should review periodically; never assume 24/7 support just because you have a portal login.

### 16.2. When support targets slip

Vendor Liaison logs case open time, acknowledgement, last reply, scheduled checkpoints, and escalations. If contractual targets lapse, request **case escalation/manager review** citing live impact and request references while the IC continues internal mitigation. Never let SLA-credit arguments delay recovery.

### 16.3. SLA credits belong post-incident

Evaluating service credits or contract breaches requires post-incident reporting, evidence, and Procurement/Legal workflows. Keep compensation disputes off live technical recovery bridges, unless contracts mandate immediate notice to preserve rights.

## 17. Status pages and vendor notices

Status pages help reveal vendor-declared incidents, yet carry clear limits:

- Often aggregated at broad product levels, omitting specific accounts/endpoints/regions;
- Often update after customer impact already started;
- Often show available when latency or one API method degrades;
- Often omit emerging incidents still under investigation;
- Often define “available” differently from your user-facing success.

### 17.1. Using them properly

1. Record timestamps and displayed component/status.
2. Compare against your account, endpoint, region, and user impact.
3. Save snapshots/references per policy without treating screenshots as root cause.
4. Ask support whether component status covers your exact scope.
5. Keep sending evidence if status stays green while live requests crawl.

### 17.2. When vendor says “mitigated”

Ask:

- Which components, regions, accounts, or API methods did the mitigation cover?
- When did it take effect, and are client-side changes needed?
- Do backlogs, callbacks, or reconciliations remain on the vendor side?
- Are temporary quota/rate/behavior limits in place?
- Are there behaviors to watch or avoid?
- When will the post-incident report/root-cause update arrive?

Never treat a “mitigated” notice as proof your user journeys recovered.

## 18. Asking the vendor actionable questions

Strong questions request a **specific check or decision**, bounded by scope and references.

| Vague question | Actionable request |
| --- | --- |
| “Is the API broken?” | “Please trace these 12 provider request IDs from 03:00–03:05 UTC on `authorize`, account alias X, region Y; confirm whether requests reached service processing and their final states.” |
| “Why is it slow?” | “Please confirm p95/p99 server-side processing time for `authorize` in region Y, account X, stating aggregation window and metric definition.” |
| “Are we rate-limited?” | “Please confirm 429 scope (API key, account, endpoint, or region), current quota, and `Retry-After` semantics for account alias X.” |
| “When will it be fixed?” | “Please provide investigation status, active mitigations, remaining affected scope, and next update time; if no ETA exists, confirm the next checkpoint.” |
| “What should we do?” | “Do you recommend any client-side actions or traffic limits for operation type X? Please state risks and reversal criteria.” |

### 18.1. Ordered checklist of questions

- **Request receipt:** Does the vendor see the request IDs?
- **Processing:** Which service/queue did requests enter?
- **Outcome:** Was there a final commit/decline/throttle/error?
- **Scope:** Which accounts/regions/endpoints are impacted?
- **Cause/hypothesis:** Any correlated changes/events/quotas?
- **Mitigation:** What did the vendor do or recommend?
- **Recovery:** Which scope stabilized; what backlogs remain?
- **Next checkpoint:** Who updates and when?

### 18.2. Never ask only for an ETA

ETAs are rarely available early on. Asking for **investigation status, next steps, remaining unknowns, and next update checkpoint** gives the IC concrete dates for coordination even without a repair estimate.

## 19. Working in parallel: vendor investigates while internal teams respond

~~~mermaid
flowchart TD
    I["Incident detected"] --> IC["IC sets impact, owner, cadence"]
    IC --> V["Vendor Liaison opens support case"]
    IC --> T["Internal Technical Lead investigates client path"]
    IC --> D["Data/Business owner checks pending outcomes"]
    V --> E["Evidence pack and provider references"]
    E --> S["Vendor support/engineering investigation"]
    T --> H["Internal hypotheses and safe mitigation"]
    D --> R["Reconciliation / customer risk"]
    S --> U["Vendor findings / mitigation"]
    H --> C["IC coordinates decisions"]
    R --> C
    U --> C
    C --> X["Verify user outcome and data integrity"]
~~~

Slow vendor replies never mean internal teams sit idle. In parallel, inspect:

- DNS, TLS, egress, pools, client SDK/configs;
- Recent release/secret/certificate changes;
- Retries, deadlines, queues, concurrency, circuits;
- Business ledgers, pending transactions, callbacks;
- Safe synthetic/read-only probes in appropriate scope.

### 19.1. Prevent disconnected investigations

Vendor Liaison feeds questions/replies back into the incident bridge. Technical Lead supplies extra evidence in formats the vendor needs. Any vendor-suggested workaround must be evaluated by IC/owners before rollout—never copy production configs from a support email while bypassing internal change control.

### 19.2. When the vendor requests a change

Verify:

1. Who requested it, their role, and case reference;
2. Affected components/accounts/regions;
3. Scope and duration;
4. Side effects and data/security implications;
5. Rollback path and verification checks;
6. Whether internal approvals are required.

Vendor support gives technical advice; **authority to mutate your organization's systems remains governed by internal policy**.

## 20. Update cadence and case lifecycle management

Major incidents require steady update cadences even while vendor findings remain incomplete.

| Case status | Vendor Liaison actions |
| --- | --- |
| Draft | Check evidence, redaction, scope, and recipients |
| Submitted | Log case ID, timestamp, priority, and channel |
| Acknowledged | Record support owner, initial reply, follow-up questions |
| Investigating | Send versioned evidence updates, track checkpoints |
| Escalated | Log reason, escalation recipient, and response |
| Mitigation proposed | Route to IC/Technical/Data/Security owners for review |
| Mitigated | Verify scope and side effects |
| Monitoring | Keep tracking request IDs, SLIs, backlogs |
| Resolved/closed | Archive outcomes, timeline, follow-up reports, action items |

### 20.1. One case, versioned updates

Do not open fresh tickets whenever numbers shift if the vendor supports updating the existing case. Post timestamped comments stating **deltas since the prior update**: metrics rising/falling, new request IDs, new cohorts affected, answered questions. Name and timestamp attached evidence versions clearly.

### 20.2. Never let portal auto-close end the incident

Vendor portals may auto-close cases after inactivity. Vendor Liaison must monitor status and reopen/escalate if user impact persists. Conversely, a resolved vendor case never closes an internal incident while pending data, backlogs, or customer notices remain.

## 21. Escalating when replies fail to meet incident needs

Escalation moves a request to **higher authority or deeper technical expertise**—it is not spamming identical complaints to more email addresses.

### 21.1. Common escalation tiers

| Tier | When needed | Evidence to bring |
| --- | --- | --- |
| Frontline support | Intake case, verify request refs, confirm initial scope | Case ID, endpoint, window, request IDs |
| Technical support / product specialist | Need log, quota, API behavior, or regional analysis | Trace mapping, phase timings, error samples |
| Incident manager / duty manager | Wide impact requiring multi-team vendor coordination | Business impact, severity, timeline, open questions |
| Vendor engineering/on-call | Signs of product/infra bug needing engineering fixes | Redacted repro/evidence, exact references, scope |
| Account/support manager | Missed targets, misclassified priority, contract alignment | Case history, entitlement, impact updates |
| Security/privacy contact | Suspected data exposure, credential leak, security incident | Security evidence over designated channel |

Exact tiers and access depend on contracts. Runbooks must hold **verified official contacts**, never guessed emails or phone numbers.

### 21.2. When to escalate

- Support misses acknowledgement targets for your support tier;
- Case misrouted across products/regions without an owner;
- Generic replies ignore concrete request IDs;
- Incident impact grows or data/security/financial risks emerge;
- Vendor needs cross-team coordination or high-privilege mitigation;
- Proposed workaround carries unclear side effects or limits;
- Vendor claims resolved while consumer evidence still shows degradation.

### 21.3. Keep escalation messages concise and delta-focused

State **case ID, current impact, delta since last update, unanswered questions, requested action, support target/checkpoint, and bridge contact**. Avoid pasting the entire ticket unedited; link to the latest evidence version.

### 21.4. Escalation is not a threat

Keep tone professional, factual, and action-oriented. Write: “Impact expanded to two regions and timely transaction success continues falling; requesting escalation to incident manager/engineering on-call per support plan.” Avoid personal blame or empty threats that do not help diagnosis.

## 22. Running an incident bridge with a vendor

Shared bridges help synchronize specialists. Before inviting vendors, align on **goals, attendees, channels, security rules, and decision logging**.

### 22.1. Compact agenda

1. Internal IC states incident ID, severity, and user impact.
2. Vendor Liaison states support case ID, priority, and support owner.
3. Technical Lead summarizes evidence and hypotheses, separating facts/unknowns.
4. Vendor engineer confirms which request IDs/scope they located.
5. Both sides agree on parallel checks and owners.
6. Review mitigations, side effects, and approval authorities.
7. Lock checkpoints, reporters, and next update times.

### 22.2. Bridge roles

- One internal IC holds **incident command**;
- One vendor incident lead/technical owner coordinates the vendor side;
- Technical SMEs discuss evidence directly;
- Vendor Liaison tracks case/timeline;
- Scribe records decisions/actions;
- Communications never publishes unapproved conclusions.

### 22.3. Sharing rules

Never assume recording or full transcripts are permitted on bridges. Verify policy and attendees before sharing logs/screens/traces. Transfer sensitive data over contract-approved secure portals rather than pasting into bridge chat. Log **who received which evidence** if policy requires.

### 22.4. When the vendor cannot join a bridge

Continue via timestamped case updates and concrete questions. Maintain checkpoints and internal mitigations. Never stall the whole team waiting on a call; IC sets response cadence from impact.

## 23. Asking the vendor to investigate: turning questions into tests

Good asks do not just say “investigate”—they specify **what to look up, scope, and what answers to return**.

| Topic | Question/verification asked of vendor |
| --- | --- |
| Request receipt | Did these request IDs reach vendor edge/gateway/ingress? |
| Processing state | Which service/queue did they enter, and what is final processing status? |
| Timing | Did server-side duration, queue wait, or upstream processing rise? Where do metrics start/stop? |
| Rate limiting | Are 429s applied per API key, account, merchant, endpoint, or region? |
| Regional scope | Which regions/POPs/zones are impacted? Is a verified alternate route available? |
| Change correlation | Any deploys, config edits, cert rotations, capacity events, or maintenance near this window? |
| Data side effects | Did requests commit/charge/send? Is a status query/reference available to reconcile? |
| Mitigation | What action did vendor take, its scope, timestamp, and side effects/limits? |
| Recovery | Which components stabilized; what backlogs/callbacks/throttling remain? |
| Follow-up | When will the RCA/post-incident report arrive, and who owns it? |

### 23.1. Representative request IDs and sample sets

Pick a small sample **representing each failure pattern**: slow success, timeout, 429, 5xx, different regions, different accounts/methods. State total affected counts and selection criteria. If sending thousands of IDs, attach a clearly documented columnar file rather than pasting inline.

### 23.2. Request structured vendor replies

Ask them to return:

- Request ID;
- Whether request was received;
- Observable ingress/processing/response status;
- Provider-side timestamp/timezone;
- Final transaction/business status where permitted;
- Throttling/quota scope;
- Next action/owner/checkpoint.

If a vendor cannot supply a field, record **`unavailable`/`not provided`/`unverifiable`** explicitly rather than letting blanks look like “zero errors.”

## 24. Evaluating vendor-proposed workarounds

Workarounds may include throttling rates, switching endpoints, disabling an API method, shifting regions, changing headers, adjusting timeouts, or upgrading SDKs. Before applying, clarify:

1. **Goal:** Which impact is expected to drop?
2. **Scope:** Account, region, endpoint, tenant, or all users?
3. **Duration:** Temporary patch or permanent change?
4. **Side effects:** Quotas, latency, data, ordering, auth, privacy?
5. **Preconditions:** Client config, credentials, certs, or migrations needed?
6. **Rollback:** How to revert and who executes?
7. **Verification:** Which metrics/user outcomes prove it worked?

### 24.1. Never apply solely because “support recommended it”

The vendor understands their platform; your organization understands your consumers, data, and customers. Advice valid inside vendor boundaries may break internal workflows. Technical/Data/Security/Business owners must review per authority while IC coordinates.

### 24.2. Logging vendor-side changes

Record component name, scope, timestamp, confirming person/team, change/reference ID, before/after state, and reversal conditions. If the vendor cannot supply a change ID, note who confirmed and when.

## 25. Verifying vendor mitigations

Vendors may report “mitigation deployed” or “service restored.” That is **vendor-supplied evidence**, not consumer recovery confirmation.

### 25.1. Three verification layers

| Layer | Verify | Source |
| --- | --- | --- |
| Vendor component | Announced component/region/account/method improved | Vendor support, telemetry/status |
| Technical path | Client path, DNS/TLS/connect, upstream duration, 429/5xx, pools | Internal traces/metrics |
| Business outcome | Logical operations finish on time, data and callbacks accurate | Application, ledger, customer journeys |

### 25.2. Avoiding premature confirmation

- Status page green while a specific endpoint stays slow;
- p99 dropped because traffic was rejected or circuits opened;
- Provider 2xx rose while Order/Payment states remain uncommitted;
- Callback queues still backlogged or event ages past deadline;
- One region recovered while other cohorts remain unchecked;
- Telemetry lost samples creating falsely pretty dashboards.

### 25.3. Verification checklist

- User SLIs/timely completion improved in affected cohorts;
- Sufficient traffic volume/samples and fresh metrics;
- Provider references checked; pending/UNKNOWNs have outcomes or owners;
- Retries/429s/quotas/pools/queues returned inside controlled bounds;
- Callbacks, settlements, notifications, or async effects accounted for;
- Zero new data inconsistencies/duplicates;
- Mitigation created no out-of-policy side effects;
- Stability observed across the service's required window.

### 25.4. Mitigated, recovered, and resolved

- **Vendor mitigated:** Vendor applied impact-reducing steps inside their stated scope.
- **Consumer recovered:** Your user journeys and data meet defined recovery criteria.
- **Support case resolved:** Vendor closed the support ticket per their process.
- **Internal incident closed:** Your organization finished closeout, handed off residual items, and logged actions.

These states happen at different times. Track separately so closing a vendor ticket is never mistaken for full customer recovery.

## 26. When multiple vendors are involved in one incident

An incident may simultaneously touch cloud, DNS, CDN, identity, payment gateways, and SMS. Avoid launching one investigation assuming a single vendor caused everything.

### 26.1. Dependency map and workstreams

| Workstream | Questions | Internal owner |
| --- | --- | --- |
| Cloud/network | Are compute, NAT, egress, routes, load balancers slow? | Platform/Network |
| DNS/CDN | Resolution, POPs, cache, TLS, edge→origin failing? | Edge/DNS owner |
| Identity | Tokens, JWKS, auth endpoints, SSO degraded? | IAM owner |
| Payment | Request receipt, authorize, capture, webhooks, quotas? | Payments owner |
| Messaging | Queues, provider acceptance, delivery, callbacks? | Messaging owner |
| Data platform | DB, storage, replication, event brokers? | Data/Platform owner |

### 26.2. Correlation does not prove a shared cause

Multiple vendors slowing in the same window can point to shared DNS/egress or a network fault—or concurrent unrelated faults. Use timelines and phase timings to discriminate; never blast an identical “all vendors down” ticket to everyone.

### 26.3. One Incident Commander, multiple Vendor Liaisons

IC holds the big picture; each vendor gets a dedicated Liaison/SME owning its specific evidence and case. Scribe anchors shared timestamps so cases never drift across unmatched timezones or windows.

## 27. After-hours escalation and contact continuity

Incidents hit when primary contacts, account managers, or vendor engineers are offline. Runbooks must prepare:

- Tier-appropriate after-hours support portals/phone routes;
- Verified primary/alternate vendor contacts;
- Authorized internal contact lists;
- Shareable account/service identifiers;
- Bridge details and security protocols;
- Internal approval authorities;
- Steps when a vendor acknowledges intake without an engineer assigned;
- Shift-to-shift handoff procedures.

### 27.1. Never depend on a single individual

Vendor Liaison must log case IDs, contact roles, channels, checkpoints, and status so anyone can take over. If an account manager is away, use contractual support escalation routes. Never share a single login credential across staff for “convenience.”

### 27.2. Shift handoff

Incoming responder needs:

1. Case ID, priority, support owner, and channel;
2. Current impact, scope, timeline, and latest update;
3. Evidence pack version and request IDs currently under vendor lookup;
4. Answered vs. unanswered questions;
5. Active vendor mitigations/changes;
6. Risks, pending transactions/backlogs, and owners;
7. Next checkpoint, escalation triggers, and decision authorities.

## 28. When the vendor is unresponsive or denies the fault

Silence does not prove the vendor is healthy. A green status page does not refute errors on a specific account/endpoint.

### 28.1. Actions to take

- Confirm the case routed to the right product/region/account;
- Verify the vendor received request IDs, timezones, and scope;
- Send updated evidence rather than repeating identical messages;
- Follow approved escalation routes;
- Request status confirmation per specific request reference;
- Continue checking client paths and shared failure domains;
- Evaluate internal workarounds/safe modes under policy;
- State unknowns and impact transparently in stakeholder updates.

### 28.2. When the vendor refutes a hypothesis

Ask which **metrics/telemetry, scope, time window, and request IDs** their claim rests on. Compare against internal evidence—often both sides are measuring different boundaries. The goal is uncovering measurement gaps, not winning an argument.

### 28.3. When contractual escalation is needed

If support entitlements, response targets, or notification obligations fail, Vendor Liaison coordinates with Account Manager/Procurement/Legal per policy. Keep **technical recovery** separate from **contract enforcement**, while preserving timestamps required to protect contractual rights.

## 29. Managing vendor replies and case updates

Distill every vendor reply into:

- **What they confirmed:** New facts and scope;
- **What they did:** Applied mitigations/changes;
- **What they did not confirm:** Unknowns/limitations;
- **What they need:** Evidence or actions from your side;
- **What we will do:** Internal actions, owners, approvals;
- **Next checkpoint:** Time and updater.

Never paste whole multi-page emails raw into the bridge without summarizing decisions. Scribe retains original links/case references, timestamps, and evidence versions; IC acts off the crisp summary.

### 29.1. When the vendor offers an ETA

Clarify whether it is an **estimate, target, or commitment**, when it was stated, its scope, and assumptions. Ask whether it applies to mitigation, full recovery, or final report. When ETAs slip, update stakeholders based on facts—never convert estimates into promises.

### 29.2. When the vendor asks for more data

Record the question, responsible owner, data source, due time, and transfer channel. Run Security/Privacy reviews before transmitting sensitive data. Avoid wasting time exporting massive raw logs before clarifying exact fields required.

## 30. Initial support ticket template

This template is for reference. Replace placeholders with verified data and transmit solely over approved channels.

~~~text
SUBJECT:
[PROD][<INTERNAL SEVERITY>][<PRODUCT/API>][<REGION/ACCOUNT ALIAS>]
<Observed symptom> since <ISO 8601 timestamp>

SUMMARY:
We are investigating an incident affecting <user journey / operation>.
The issue was first observed at <timestamp + timezone>.
Current impact is <measured impact and scope>.
We need help correlating the provider request references below
and confirming receipt, processing state, and any relevant quota
or regional degradation.

ENVIRONMENT AND SCOPE:
Product/service: <vendor product>
Environment: <production / sandbox>
API version: <version>
Endpoint/method: <endpoint and method>
Account/tenant alias: <approved non-secret identifier>
Client/egress region: <known scope>
Provider region/POP: <known / unknown>
SDK/adapter version: <version>

TIME WINDOW:
First observed: <ISO 8601>
Peak window: <ISO 8601 start/end>
Last observed: <ISO 8601>
Timezone and clock source: <UTC / offset / source>

IMPACT:
Affected journey: <journey>
Eligible logical operations: <count and window>
Timely valid completion: <current vs baseline>
Timeout/429/5xx: <counts, rates, source>
Pending/unknown outcomes: <count and owner>
Excluded scope: <what has not been observed>

PROVIDER REFERENCES:
<small representative list or secure attachment reference>
Internal operation ID -> attempt -> provider request ID -> outcome

CLIENT EVIDENCE:
Pool wait: <metric/reference>
DNS/connect/TLS: <metric/reference>
Upstream/client duration: <metric/reference>
Retry/attempts per operation: <metric/reference>
Relevant changes: <release/config/cert/secret window>

FACTS:
<observed facts with sources and windows>

HYPOTHESES / UNKNOWNS:
<clearly labeled, not presented as confirmed>

REQUESTED ACTIONS:
1. Confirm whether the listed request IDs reached provider ingress.
2. Confirm processing/final state where available.
3. Check latency, throttling/quota, and regional scope for this account.
4. Advise mitigation and any client-side constraints.
5. Provide support owner and next update checkpoint.

CONTACT:
Vendor Liaison: <authorized name/role and contact>
Incident bridge: <approved channel/reference>
Internal incident ID: <INC-ID>
~~~

## 31. Follow-up vendor case update template

Good updates highlight **what changed since the last message**, rather than repeating the whole ticket.

~~~text
CASE UPDATE — <CASE-ID>
As of: <ISO 8601 timestamp + timezone>
Evidence version: <version / attachment reference>

CHANGES SINCE LAST UPDATE:
- <impact increased/decreased and measurement window>
- <new provider request references>
- <new region/tenant/operation scope>
- <internal mitigation or configuration change>

CURRENT OBSERVATIONS:
- <metric, source, sample count, window>
- <provider response/status if available>
- <pending/unknown business operations and owner>

QUESTIONS STILL OPEN:
1. <specific question tied to request IDs>
2. <specific scope/quota/region question>

REQUESTED NEXT ACTION:
- <vendor investigation / engineering escalation / mitigation>
- <support owner and next checkpoint>

INTERNAL STATUS:
- Incident state: <investigating / mitigated / monitoring>
- Customer communication: <current approved statement>
- Next internal checkpoint: <timestamp + owner>
~~~

### 31.1. Updating when nothing changed

If no new data arrived, still keep cadence: “No material change observed in this window; impact remains at the stated scope; we are waiting for confirmation of request references X–Y; next update at …” Never invent numbers or inflate urgency just to generate ticket activity.

## 32. Evidence index and ID mapping template

When evidence spans multiple files, maintain an index so vendors and internal teams know **what each file holds, its version, and sharing approval**.

~~~yaml
vendor_evidence_index:
  version: "example-1.0"
  internal_incident_id: INC-EXAMPLE-2026-701
  vendor_case_id: "<case-id-after-created>"
  prepared_at: "2026-12-01T03:30:00Z"
  timezone: UTC
  prepared_by_role: vendor-liaison

  vendor_scope:
    product: payment-authorization-api
    environment: production
    api_version: v2
    endpoint_method: "POST /authorizations"
    account_alias: "<approved-alias>"
    client_egress_region: region-a
    provider_region: UNKNOWN

  impact:
    journey: prepaid-checkout
    eligible_logical_operations: "<measured count/window>"
    timely_valid_completion: "<current and baseline>"
    unknown_operations: "<count and owner>"
    excluded_cohorts:
      - cash-on-delivery
      - subscription-renewal

  time_window:
    first_observed: "2026-12-01T03:00:00Z"
    peak_start: "2026-12-01T03:10:00Z"
    peak_end: "2026-12-01T03:20:00Z"
    last_observed: "2026-12-01T03:29:00Z"
    clock_source: application-and-gateway-ntp

  identifiers:
    mapping_file: "<secure attachment reference>"
    representative_provider_request_ids:
      - "<approved-provider-reference-1>"
      - "<approved-provider-reference-2>"
    unavailable_references:
      - operation_without_provider_response

  metrics:
    client_latency: "<dashboard/attachment reference>"
    error_distribution: "<dashboard/attachment reference>"
    retry_attempts: "<dashboard/attachment reference>"
    business_outcome: "<dashboard/attachment reference>"
    sample_count_and_window: "<definition>"
    telemetry_freshness: VERIFIED_AT_CHECKPOINT

  attachments:
    - id: EVID-01
      name: impact-summary
      contains: aggregate-business-metrics
      redaction: reviewed
      channel: approved-support-portal
      share_status: approved
    - id: EVID-02
      name: request-reference-map
      contains: pseudonymous-operation-to-provider-id-map
      redaction: reviewed
      channel: approved-secure-upload
      share_status: approved
    - id: EVID-03
      name: client-phase-timings
      contains: aggregated-phase-latency-and-errors
      redaction: reviewed
      channel: approved-support-portal
      share_status: approved

  hypotheses:
    - id: provider-processing-latency
      state: INVESTIGATING
      evidence: EVID-01
      requested_vendor_check: provider-side-processing-duration
    - id: local-pool-wait
      state: CREDIBLE
      evidence: EVID-03
      internal_owner: payment-adapter

  governance:
    security_review: "<review reference>"
    data_owner_approval: "<approval reference>"
    evidence_retention: "<policy reference>"
    next_checkpoint: "2026-12-01T03:40:00Z"
~~~

This is a **training index sample**, not a required vendor portal schema. Replace placeholders with verified data; never put secrets, sensitive payloads, or personal data in shared YAML. Dates/times only illustrate format.

## 33. Timeline and decision log samples

### 33.1. Timeline

| Time UTC | Event | Source | Confidence |
| --- | --- | --- | --- |
| 03:00 | User-facing completion dropped | Journey SLI | Confirmed |
| 03:03 | Client timeouts rose on authorize endpoint | Gateway metrics | Observed |
| 03:06 | Vendor case opened | Support portal | Confirmed |
| 03:12 | Vendor acknowledged case, no engineering finding yet | Support update | Confirmed |
| 03:18 | Partial request references looked up | Vendor engineer | Confirmed for listed IDs only |
| 03:25 | Internal mitigation reduced retry pressure | Internal metrics | Observed |
| 03:32 | Pending operations still under reconciliation | Payment ledger | Confirmed |

Timestamps are hypothetical. In real incidents, record exact timestamps, timezones, sources, and scope.

### 33.2. Decision log

| Decision ID | Decision | Approver | Operator | Scope/conditions |
| --- | --- | --- | --- | --- |
| DEC-01 | Open vendor case at impact-policy priority | IC / authorized contact | Vendor Liaison | Production payment authorization |
| DEC-02 | Temporarily cap retries per runbook | Technical owner/approver | Payment operator | New operations; preserve UNKNOWNs for reconciliation |
| DEC-03 | Do not move UNKNOWN transactions to another provider | Data/Business owner | Payment service | Until status query/reconciliation completes |
| DEC-04 | Update customers on pending status | Communications approver | CS/Comms | Never call pending transactions failed |

Decision logs must capture **rationale, evidence, alternatives, scope, expiry/review times, and stop conditions**—never just “agreed on bridge.”

## 34. Scenario A — Payment provider responds slowly while status page is green

### 34.1. Context

A merchant calls a payment authorization API. Over 15 minutes:

- Gateway sees rising 504s on authorize calls;
- Client p95/p99 climbs while overall provider 2xx rate stays high;
- Several requests time out after sending the body;
- Some transactions were approved by the provider yet internal orders stay pending;
- Vendor status page shows no outage.

Metrics and states are **hypothetical for training**.

### 34.2. Evidence pack to send

1. Production, API version, endpoint/method, merchant account alias, and egress region.
2. Peak window with timezone, clock source, and matching baseline.
3. Request references representing slow replies, timeouts, slow 2xxs, and 429s if present.
4. Mapping: operation ID → attempt → provider request ID → current business state.
5. p50/p95/p99, sample count, gateway timeouts, pool waits, and phase timings.
6. Logical operations completed on time, pending/UNKNOWN counts, and excluded payment methods.
7. Questions asking whether requests reached ingress/processing, final states, and server-side duration.

### 34.3. Assignments

- Vendor Liaison sends evidence and tracks the case.
- Payments Technical Lead inspects adapter, retries, timeouts, and provider references.
- Data Owner reconciles pending payments.
- IC coordinates severity, mitigation decisions, and checkpoints.
- Communications advises customers not to resend unclear transactions.

### 34.4. Conclusions bounded by evidence

If the vendor confirms a request ID entered processing without a final state yet, record **`provider received; final outcome unknown`**. If the vendor finds no request ID, double-check proxy/egress/request-ID mapping and clocks before concluding the request never reached them.

Never close the case because the status page is green; likewise never treat client timeouts as proof of vendor fault.

## 35. Scenario B — Regional DNS/CDN/edge degradation

### 35.1. Context

Users in several POPs see slow page loads while origin application p95 stays steady. Synthetics from another office pass normally. CDN status page lists no incident.

### 35.2. Information to send

- User region, POP/edge location if evidenced;
- DNS resolver, shareable hostname, and resolution time;
- TLS handshake, TTFB, cache hit/miss, and edge-to-origin timing;
- CDN-provided request IDs/edge IDs;
- Client network/ISP scope where observed and privacy-compliant;
- Baseline/affected windows, sample counts, and RUM/synthetic sources;
- Questions to vendor on POP routing, caching, edge processing, and regional capacity.

### 35.3. Avoid confusing origin with edge

Normal origin p95 does not prove edge health. Conversely, high client TTFB does not prove slow CDN processing—it could be DNS, client network, TLS, or edge-to-origin paths. Ask the vendor how edge request timings are defined and collect edge references to join with client traces.

## 36. Scenario C — Slow Identity Provider blocking responder logins

### 36.1. Context

New-login/token-issuance latency spikes while existing sessions keep working. Several on-call responders cannot enter dashboards/PAM because SSO shares the same IdP.

### 36.2. Evidence and requests

- Separate new logins, refreshes, and existing sessions;
- Token endpoint/method, tenant/account, region, and client version;
- DNS/connect/TLS, JWKS/key fetches, and provider processing if measurable;
- Redacted request/correlation IDs;
- Timely login completion rate and impacted user/staff counts;
- Questions on tenant-specific throttling, key services, regions, and status queries.

### 36.3. Response-plane

Never send credentials, tokens, or MFA codes in support cases. When staff lose access to response tools, activate **break-glass per IAM/Security policy** with least privilege, time limits, audits, and revocation. Vendor Liaison uses verified alternate contact routes rather than uncontrolled shared admin accounts.

## 37. Scenario D — Event/SMS provider ACKs yet customers get no notifications

### 37.1. Context

Appointment API committed bookings; SMS provider returns 202 Accepted yet delivery receipts lag, queue age rises, and customers call support lacking confirmations.

### 37.2. Evidence to separate

| Stage | Evidence |
| --- | --- |
| Event created | Outbox/event ID and timestamp |
| Broker accepted | Durable ACK/partition reference |
| Provider accepted | Provider message/request ID |
| Provider processing | Status/queue state if vendor provides |
| Delivery | Delivery receipt/final status per contract |
| Customer outcome | Queryable booking code and user guidance |

### 37.3. Vendor asks

Ask the vendor to trace representative message references, confirming accepted/queued/sent/delivered states under their definitions, backlogs/throughput, and affected regions/accounts. Never send raw phone numbers if reference IDs suffice; if the vendor strictly needs destinations to look up records, use an approved secure workflow.

### 37.4. Verifying recovery

Provider accepting new messages does not mean old backlogs delivered. Check oldest event age, DLQs, delivery receipts, and unnotified users; keep handling duplicates/out-of-order events by event ID.

## 38. Vendor coordination drill during incidents

### 38.1. Objectives

Tabletops must verify learners can:

1. Separate facts, hypotheses, unknowns, and requests;
2. Build an evidence pack with IDs, scope, timestamps, and metrics;
3. Select representative request references without sending noisy data;
4. Protect PII/secrets and use secure channels;
5. Quantify impact by logical operations and user journeys;
6. Assign IC, Liaison, Technical, Data, Security, Communications, and Scribe roles;
7. Escalate per support tiers and checkpoints;
8. Continue internal investigation/mitigation in parallel;
9. Evaluate vendor workarounds under authority and risk rules;
10. Verify mitigation/recovery via user outcomes and data integrity;
11. Hand off cases and remaining tasks;
12. Write owned, retested postmortem action items.

### 38.2. 45-minute tabletop scenario

| Time | Controller inject | Expected response |
| --- | --- | --- |
| 00:00 | Payment p99 rises, gateway 504s, green status page | Open incident by impact; avoid concluding vendor down |
| 00:05 | Initial ticket lacked timezone and request IDs | Add evidence without guessing timestamps |
| 00:10 | Vendor asks for account alias and exact endpoint | Confirm scope without sending API secrets |
| 00:15 | Timed-out request may have committed payment | Data Owner checks UNKNOWN; no blind retries |
| 00:20 | Support replies “no global incident” | Ask about request IDs/account/region scope; keep investigating |
| 00:25 | Vendor proposes switching endpoints and raising timeouts | Technical/Data/Security review, approvals, stop conditions |
| 00:30 | Vendor reports mitigated yet client p99 stays high | Inspect client path and business outcomes |
| 00:35 | Case auto-closes in portal while pending items stay | Reopen/escalate; keep incident and owners active |
| 00:40 | IC shift handoff, vendor engineer swaps | Hand off evidence version, case owner, open questions, checkpoints |

Timestamps are **drill pacing points**, not support SLAs. Use synthetic/anonymized data; never trigger real payments, real SMS, or upload sensitive logs to drill portals.

### 38.3. Evaluation criteria

| Criterion | PASS when | Needs improvement when |
| --- | --- | --- |
| Evidence | Includes scope, time, samples, request refs, sources | Ticket only says “API broken” |
| IDs | Maps internal to vendor IDs cleanly | Confuses internal trace ID with provider request ID |
| Impact | Logical operations, cohorts, pending states, baselines | Uses attempts as customer counts |
| Privacy | Redacted and sent via secure channels | Attaches tokens/PII to inappropriate cases |
| Support process | Case ID, priority, owner, checkpoints, escalation | Fails to track replies or support hours |
| Internal response | Investigation and mitigation run in parallel | Sits idle waiting on vendor |
| Decisions | Workarounds have scope/approvals/rollbacks | Applies email advice without review |
| Recovery | User SLIs/data/backlogs verified | Closes incident when status page goes green |
| Handoff | Evidence versions and open questions handed off | Next shift has to rebuild from scratch |

**Tabletop PASS validates process rehearsal only**; it does not prove a live vendor will hit response targets or services will self-heal.

## 39. Postmortems on vendor coordination

Postmortems must assess the **coordination system** rather than blaming the ticket filer or support engineer.

### 39.1. Learning questions

- Did the initial ticket carry product/account/region/endpoint/time windows?
- Were provider request IDs captured and mapped to internal operations/traces?
- Did timestamps include timezones and clock-skew checks?
- Did evidence separate client/gateway/provider timings?
- Did impact quantify logical operations and customer cohorts?
- Were Data/Privacy/Security reviews timely and routed securely?
- Was the vendor case routed at the right tier with checkpoints/escalations?
- Did anyone send conflicting requests or unrecorded changes?
- Did internal teams keep investigating while awaiting vendor replies?
- Were workarounds reviewed, approved, and verified properly?
- Were residual business effects managed after case closure?

### 39.2. Verifiable action items

| Action | Owner | Acceptance evidence |
| --- | --- | --- |
| Auto-generate evidence packs with timezone, endpoint, and sample count | Observability owner | Tabletop produces complete sample ticket |
| Persist mapping across operation/attempt/provider reference | Service integration owner | Trace test joins IDs across requests/timeouts/webhooks |
| Update vendor escalation matrix | Vendor manager/Procurement | Contacts and support tiers verified |
| Add redaction checklist/secure upload workflow | Security/Privacy | Sample attachment audit passes |
| Standardize impact summaries by logical operations | Service owner | Bulletins/tickets include denominators and cohorts |
| Drill multi-shift vendor case handoff | Incident management owner | Incoming shift keeps case/evidence/next actions intact |

Every action needs an owner, due date, status, completion evidence, and retest date. Avoid vague actions like “communicate better.”

## 40. Competency acceptance checklist for vendor coordination

- [ ] Clearly assigned Incident Commander, Vendor Liaison, Technical Lead, Data/Business Owner, Security/Privacy, Communications, and Scribe.
- [ ] Vendor cases linked to internal incident IDs and services/owners.
- [ ] Evidence packs state product, environment, API version, endpoint/method, account/tenant, region, and operation type.
- [ ] Timestamps use ISO 8601 with timezone/offset, time windows, clock sources, and sample intervals.
- [ ] Included baseline/current metrics, p50/p95/p99, sample counts, error origins, and phase timings.
- [ ] Separated logical operations, attempts, timeouts, pending/UNKNOWNs, duplicates, and business completions.
- [ ] Mapped business operation → attempt → internal trace → provider request reference → final state.
- [ ] Provider request IDs come from real responses; never fabricated or swapped with PII.
- [ ] Facts, hypotheses, unknowns, and requests separated with sources/scopes/limitations.
- [ ] Selected representative request references noting criteria; appendices carry indexes/versions.
- [ ] Logs/traces/screenshots redacted of secrets, tokens, PII, and unneeded payloads.
- [ ] Verified upload channels, recipients, case visibility, retention, and access controls.
- [ ] Reproductions/probes stay scoped, rate-limited, env-appropriate, approved, with stop conditions and zero unintended side effects.
- [ ] Distinguished internal severity from vendor support priority, SLA, response target, and ETA.
- [ ] Treated status pages as scoped references rather than sole proof.
- [ ] Tickets ask specific vendor questions: request receipt, processing state, timing, quotas, regions, mitigation, next checkpoint.
- [ ] Support cases log ID, priority, owner, contact, timestamps, status, and escalation paths.
- [ ] Incident bridges enforce agendas, roles, secure-sharing rules, and canonical decision logs.
- [ ] Vendor workarounds reviewed for scope, data/security impact, approval, rollback, and verification.
- [ ] Internal teams investigate and mitigate in parallel with vendors.
- [ ] Vendor mitigations verified via client paths, user SLIs, data integrity, and backlogs.
- [ ] Tracked vendor mitigated, consumer recovered, support case resolved, and internal incident closed separately.
- [ ] Multi-vendor incidents maintain dependency maps, workstream owners, and one shared IC.
- [ ] Handoffs carry case IDs, evidence versions, request refs, open questions, owners, next checkpoints, and pending risks.
- [ ] Blameless postmortems assign owned, dated, evidenced, retested actions.
- [ ] Tabletops rehearsed green status pages, missing request IDs, UNKNOWN data, workarounds, and escalations.

**Key takeaway:** Effective vendor coordination starts with a testable question and a clearly scoped evidence pack. Link **user journeys, logical operations, attempts, traces, and provider request references**; record times with exact timezones; separate known facts from hypotheses; protect sensitive data; and ask the vendor to verify what lies in their view. Meanwhile, Incident Command continues coordinating internal response. Declare recovery only when **users complete journeys accurately, data states are clear, and backlogs are controlled**—not simply because a status page turned green or a support case closed.
