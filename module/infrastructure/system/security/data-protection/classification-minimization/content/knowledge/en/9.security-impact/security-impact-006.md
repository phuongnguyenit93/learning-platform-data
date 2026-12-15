# Financial impact

## Learning objectives

After this lesson, learners will be able to:

- Explain **financial impact** of a data security risk or incident and distinguish it from the **commercial value of data**, **security implementation costs**, or **regulatory fines** alone.
- Analyze financial impact from scenarios affecting **confidentiality, integrity, and availability**, including direct, indirect, immediate, and long-term costs.
- Connect financial impact to **data category, classification level, record volume, recipient scope, copy count, processing purpose, and retention duration**.
- Construct risk scenarios, identify loss components, estimate using ranges, and explicitly state assumptions, uncertainty, and double-counting risks.
- Apply classification, collection minimization, masking, sharing limits, retention, deletion, log controls, backups, and test data controls to reduce likelihood or loss magnitude.
- Present a reviewable impact assessment including owner, evidence, data limitations, and treatment plan.

## 1. What is financial impact in data protection?

**Financial impact** refers to **consequences expressible in monetary terms** for the organization or affected parties when a data-related risk or incident materializes. Such consequences can stem from unauthorized access, disclosure, modification, destruction, loss, out-of-purpose use, unavailability, or failure to process data in line with applicable obligations and procedures.

For example, a sales system stores names, phone numbers, and shipping addresses. A CSV file holding many customers' details is shared with an unauthorized party. Impacts can include investigation costs, data containment, access remediation, customer support, handling complaints, partner coordination, and demonstrable business losses. **Total impact is not necessarily just the market value of the CSV file, a record count, or an assumed fine**.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, financial impact assessment informs decisions on:

1. Which data or flows need priority for **inventory and classification**.
2. Which fields, records, or copies should **not be collected or created**.
3. Where **masking, access restrictions, and export/sharing controls** are needed.
4. How to structure **retention and deletion** to limit lingering data while meeting purposes and retention duties.
5. Which control investments are proportionate to assessed risk.

**Financial impact is one dimension of risk assessment, not the entirety of severity.** Harm to privacy, personal safety, trust, and data subjects' rights and interests can be huge even when hard to price. Never rank an incident as low severity merely because a dollar figure has not been calculated yet.

### 1.1. Three concepts to keep distinct

| Concept | Core question | Example |
|---|---|---|
| **Financial impact** | If a specific incident occurs, what losses or costs could arise? | Order fulfillment outage, investigation and recovery costs, complaints |
| **Likelihood / frequency** | How likely or frequent is the scenario over a time horizon? | Estimated number of occurrences of a scenario per year |
| **Financial risk / expected loss** | What risk distribution emerges when combining likelihood with loss magnitude? | Annualized expected loss of a scenario with stated assumptions |

An incident with **very high potential loss** yet low likelihood still warrants attention, especially when consequences are severe or hard to reverse. A risk with low per-event impact occurring frequently can also accumulate substantial total losses.

## 2. Where does financial impact come from?

Analysis must stay anchored to a **concrete scenario**. Not every incident incurs every line item below; include only items with a plausible causal path and reasonable basis.

| Category | Potential impact items | Check to avoid misestimation |
|---|---|---|
| **Response and investigation** | Log analysis, forensics, staff mobilization, external IR retainers | Incremental extra cost vs. already budgeted baseline ops cost? |
| **Remediation and recovery** | Bug fixes, key rotation, system patching, data restore, integrity verification, retesting | Do repair costs improperly bundle planned long-term upgrades? |
| **Operational disruption** | Lost contribution margin from unfulfilled orders, delayed delivery, reduced productivity | Separate **gross revenue** from **actual lost economic benefit** |
| **Support and claims handling** | Call centers, customer care, complaint verification, remediation support for affected people | Include only costs plausibly triggered by the scenario |
| **Legal and contractual duties** | Advisory fees, dispute resolution, compensation, penalties where applicable | Never hardcode a fixed fine or assume every scenario triggers penalties |
| **Partners and vendors** | Joint investigations, integration changes, contractual inquiries, fallback services | Avoid double-counting reimbursements, vendor fees, and internal costs |
| **Lost customers or opportunities** | Churn, lower repeat purchase rates, canceled contracts, delayed deals | Needs modeled assumptions and evidence; very easy to exaggerate |
| **Fraud and asset loss** | Fraudulent transactions, refunds, lost goods, verification expenses | Count only loss tied to the scenario, net of recoveries |
| **Corrupted or destroyed data** | Misshipments, wrong payouts, reprocessing, reconciliation, rebuilding reports | Check integrity impact risks, not only leaks |
| **Long-term costs** | Re-audits, heightened monitoring, vendor replacement, trust rebuilding | Separate incident-forced spend from previously planned roadmap investments |

**Harm to individuals must also be considered.** Exposed individuals may spend time, incur fraud-handling expenses, or suffer financial loss; organizations may bear support or compensation duties depending on circumstances. Never treat organizational costs as the totality of harm to affected people.

### 2.1. Direct and indirect costs

**Direct costs** tie immediately to response/recovery activities: external IR fees, overtime, system reconfiguration, backup restoration, staffing a helpline. These are typically easier to document.

**Indirect costs** include downtime, lost orders, lost productivity, delayed deliveries, or customer churn. They typically require explicit assumptions: observation window, order recovery rate, contribution margin, and customer behavior.

The two categories are not always cleanly disjoint. Manual workaround labor during downtime can be both added operational cost and related to lost productivity. **Count the same economic effect only once.**

### 2.2. Short-term and long-term

A data risk can generate costs across multiple phases:

- **Upon detection:** isolating flows, scoping exposure, disabling exports, inspecting logs and backups.
- **Subsequently:** restoring systems, locating affected copies, coordinating with partners, handling user requests, updating controls.
- **Prolonged:** resolving disputes, fixing lingering bad data, customer retention/churn effects, maintaining new monitoring controls.

Assessments should specify a **time horizon** such as 30 days, 12 months, or full incident lifecycle; do not add amounts across different horizons without stating so.

## 3. Impacts across confidentiality, integrity, and availability

Financial impact does not come solely from “leaking” data. The same dataset creates different risks when read, altered, or rendered unusable.

| Affected dimension | Example scenario | Pathway to financial consequence |
|---|---|---|
| **Confidentiality** | Buyer info file sent out of scope; logs contain tokens or contacts | Investigation, support, request handling, disputes, and lost trust |
| **Integrity** | Shipping address wrongly altered; transaction amount modified; reconciliation report poisoned | Misshipments, re-reconciliation, refunds, rework, fraud exposure |
| **Availability** | Order DB inaccessible; corrupted cache/backups prolong recovery | Orders uncompleted, halted ops, manual processing fees, recovery spend |
| **Purpose limitation** | Delivery data used for an unassessed campaign | Process rework costs, handling complaints, misuse consequences |
| **Data lifecycle** | CSVs, logs, or staging keep unneeded copies; deleted data returns post-restore | Discovering, purging copies, investigating, re-verifying, handling requests |

To evaluate, specify **asset + flow + incident event + affected party**. Saying “customer database has high impact” is too vague to budget costs or select right-sized controls.

### 3.1. One data type, multiple distinct scenarios

Consider `recipient_phone`:

- **Disclosure:** phone numbers in an export file are shared wrongly → individual consequences and incident-response costs.
- **Tampering/corruption:** phone number altered to an invalid value → courier cannot contact recipient, causing redelivery and manual handling.
- **Unavailability:** phone-lookup service goes down → delays active pending deliveries.
- **Over-retention:** old exports linger in a shared folder → widens scope and exposure duration in future incidents.

Each scenario has **distinct likelihood, data scope, cost, and controls**. Never copy one scenario's estimate across all of them.

## 4. How data, copies, and context alter financial impact

There is no rule that “one personal record equals a fixed dollar amount.” Impact depends on data characteristics, scale, usage, and circumstances.

### 4.1. Factors that can amplify impact

| Factor | Why it matters | Questions to verify |
|---|---|---|
| **Data type** | Some categories cause graver harm if leaked or altered | Are contact details, financial info, very private data, or trade secrets present? |
| **Identifiability** | Data can link to a person or account | Do mapping tables, join keys, or recipient datasets enable re-identification? |
| **Record/subject count** | Scope of affected parties and handling workload changes | How many records are truly affected, how many unique individuals? |
| **Copy volume** | Each copy adds exposure surface and investigation/deletion work | Do logs, caches, queues, exports, backups, tests, or partners hold the same data? |
| **Persistence duration** | Long-lived copies extend the window for incidents | Is the purpose still active, and do retention and expiry mechanisms work? |
| **Permissions and sharing scope** | More readers/systems mean harder control and containment | Who can read or download, and can they forward? |
| **Recoverability** | Bad data or prolonged downtime drives up remediation cost | What are real RPO/RTO, restore capability, and detection speed? |
| **Business dependency** | An asset may sit on critical revenue or operational paths | How many transactions depend on it, and do workarounds exist? |
| **Evidence reliability** | Missing asset, owner, or flow knowledge obscures loss scope | Are inventory and data maps complete and current? |

**Copy count does not multiply dollar losses linearly.** Several copies may fail in the same event, and affected people often overlap. Still, each copy alters incident probability and investigation/remediation effort.

### 4.2. Field-level and dataset-level classification

Standalone `order_status` may be far less sensitive than the combined set `customer_name + phone + delivery_address + purchase_history`. Exporting combined fields can produce a very different potential impact from single columns alone.

Therefore, when assessing financial impact, check:

1. Do **field-level** labels reflect data traits?
2. Does the dataset/export increase linkability or leak risk?
3. Is a copy placed in an environment with **broader privileges** than the source?
4. Do receiving partners have verified purpose, responsibilities, and retention bounds?

Do not automatically apply the highest tier to all personal data, nor downgrade protections when hashed or masked data remains linkable.

## 5. Scenario-based financial impact assessment process

Start from a verifiable **risk scenario** rather than assigning dollar tags to tables. The workflow below works for a small system or feeds enterprise risk assessments.

### Step 1 — Describe the complete scenario

A scenario should state:

- **Asset/flow:** which data and through which systems.
- **Event:** disclosure, corruption, accidental deletion, loss of access, or purpose misuse.
- **Origin point:** export, API, queue, log, backup, staging, or third party.
- **Impact scope:** record count, duration, affected people/systems, and spread potential.
- **Existing controls:** access controls, masking, retention, monitoring, backups, response workflows.
- **Loss pathway:** which business activities or subjects are affected and how costs arise.

Example: “During a misconfigured permission change, a CSV export from the delivery flow holding names, phone numbers, and addresses for the week's orders becomes downloadable by unauthorized parties; the organization must trace copies and handle requests from affected individuals.”

### Step 2 — Locate assets, copies, and evidence sources

Use the **data inventory** and **data map** to trace source tables, export jobs, CSV storage, action logs, downloads, backups, and recipients. Where destinations are unknown, mark `needs_review` and assign an owner; never quietly assume scope is “just one file.”

Suitable evidence can include:

- Schemas and API contracts proving which field types are processed.
- Access policies and sharing configuration change history.
- Record counts or safe period statistics, without extracting real data.
- Job run reports, downtime metrics, and affected order volumes.
- IR vendor quotes, labor rates, and complaint-handling workflows.
- Agreements, obligations, and assessments from legal/policy teams.

Inventory and assessment evidence **should not create a fresh copy of raw personal data** merely to calculate losses.

### Step 3 — Categorize financial consequences

For each cost component, document **mechanism, measurement unit, assumptions, data source, and estimation owner**.

| Component | Unit and suggested formula | Verification source |
|---|---|---|
| Response hours | Actual incremental hours × appropriate hourly rate | Incident tickets, timesheets, internal rates |
| External services | Actual fees or scenario quotes | Contracts, quotes, invoices |
| Operational recovery | Reworked tasks × incremental cost per task | Ops reports, processing logs |
| Lost orders | Permanently lost orders × **contribution margin** per order | Orders, recovery rate, financial figures |
| Complaints/support | Expected cases × incremental cost per case | Customer care statistics |
| Long-term costs | Well-founded shift per scenario and time horizon | Business analysis, governance decisions |

For example, never use **total gross revenue** of interrupted orders as “loss” when orders can be fulfilled later or variable costs are saved. Distinguish delayed revenue, permanently lost revenue, contribution margin, incremental costs, and items already counted elsewhere.

### Step 4 — Estimate by ranges or scenario tiers

Evidence rarely supports a single point estimate. Use **low / typical / high** or explained ranges:

- **Low:** early detection, limited copies, minimal disruption.
- **Typical:** moderate scope per known facts, routine investigation and remediation.
- **High:** wider spread, lengthy scoping, prolonged outage, or greater resulting liability.

Three tiers are **analytical assumptions**, not three equally likely probabilities or an exact forecast. Document the conditions leading to each tier.

### Step 5 — Check for double-counting, uncertainty, and non-financial factors

Avoid:

- Adding **lost revenue** and **lost contribution margin** for the same orders.
- Adding full fixed salaries plus overtime without explanation.
- Counting one complaint under both “support” and “compensation” if one already subsumes the other.
- Summing correlated incidents as if independent.
- Hardcoding fines, obligations, or legal damages without substantiation.
- Treating privacy or personal safety impacts as zero merely because they are unpriced.

Where critical data is unknown, list it under **uncertainty / open questions**, pick appropriately cautious measures, and assign verification owners.

### Step 6 — Select controls and reassess

Controls can lower **likelihood**, **affected data scope**, **detection time**, **recovery time**, or **loss per occurrence**. After proposing controls, re-evaluate the same scenario on a consistent baseline.

Never claim “risk reduced” merely because a policy document was published. Configs, permissions, code, tests, and operational evidence must back the conclusion.

## 6. Illustrative calculation methods

The formulas below are **estimation frameworks**, not mandatory standards or direct figures for every enterprise.

### 6.1. Single-event loss

Can be expressed as:

```text
Loss_per_event
  = incident_response
  + restoration
  + business_interruption
  + customer_support
  + contractual_or_legal_costs_when_applicable
  + other_non_overlapping_costs
```

Every item must share the same **currency**, horizon, and scope without overlap. Some items may be 0 in a scenario; others are unknown and must be given as ranges or “needs further evaluation.”

**Purely hypothetical example** of a transaction data outage and recovery:

| Item | Exercise assumption | Illustrative value |
|---|---|---:|
| Investigation and response | Incremental effort and external support | 120 million VND |
| Recovery and retesting | Restore, integrity checks, and data repair | 180 million VND |
| Business loss | Contribution margin from permanently lost orders | 260 million VND |
| Extra support/reconciliation | Manual ops and customer care | 90 million VND |
| Other related costs | Only non-overlapping, well-founded items | 50 million VND |
| **Hypothetical total** | | **700 million VND** |

No real incident data was used above. This is neither an average loss nor an implication that legal fees or penalties always arise. In real projects, each line needs **justification, source, owner, and estimation bounds**.

### 6.2. Expected annual loss

A simple calculation often used in risk assessment:

```text
Expected_Annual_Loss = Annual_Event_Frequency × Average_Loss_Per_Event
```

If a hypothetical scenario has an **expected frequency of 0.2 events/year** and **conditional expected loss of 1.5 billion VND/event**, we get:

```text
0.2 × 1.5 billion VND = 0.3 billion VND/year
```

**300 million VND/year** is a model output from assumptions; **it does not mean 300 million is definitely lost every year** or that an incident happens precisely every 5 years. Nor does it capture rare catastrophic tail events, correlated risks, or environmental shifts over time.

The math is meaningful only when scenario, frequency, costs, and horizon are defined consistently. Lacking quantitative backing, use **evidence-backed qualitative assessment** instead of spurious precision.

### 6.3. Downtime estimation

For transaction-driven operations, start from:

```text
Potential_Lost_Contribution
  = Transactions_Permanently_Lost
    × Contribution_Per_Transaction
```

**Delayed** transactions processed afterward do not automatically count as lost. Add recovery costs, manual workaround costs, or contractual fees where genuinely applicable.

For instance, if 1,000 orders are impacted yet 800 are successfully reprocessed, the initial baseline is **200 lost orders**, verifying which orders truly dropped and their real contribution margin. Never multiply 1,000 orders by gross revenue as a default loss.

## 7. Assessing impact levels when data is insufficient to monetize

Many organizations use **Low – Medium – High – Critical** or equivalent scales for triage. These are **internal scales requiring definition and approval**, with no universal dollar thresholds across organizations.

| Illustrative level | Typical financial characteristics | Illustrative condition |
|---|---|---|
| **Low** | Handling cost within routine ops capacity, limited business impact | Rapidly contained, no significant transaction loss |
| **Medium** | Multi-team coordination needed, meaningful remediation or disruption cost | Must recover a job and manually handle multiple orders |
| **High** | Major loss relative to unit tolerance, multiple assets or partners affected | Core revenue process disrupted at length, multiple copies to investigate |
| **Critical** | Could threaten operational continuity or trigger grave consequences | Loss of critical data integrity, complex recovery, widespread impact |

Specific thresholds must align with **enterprise size, budget, risk appetite, and service criticality**. When only qualitative impact exists, document rationale and evidence; never stamp “Critical” merely due to the keyword “personal data.”

### 7.1. Why non-financial dimensions must still be evaluated

Investigation costs might be low while exposed data creates severe safety risks or disproportionate harm to a group. A purely monetary matrix misses those impacts.

Classification and treatment decisions must examine **multiple impact dimensions**: financial, operational, legal/policy, reputational, individual rights and interests, safety, and recoverability. Overall ratings need clear rules so a low financial score never erases a high non-financial impact.

## 8. End-to-end example: delivery data export

A commerce platform holds `order_id`, recipient name, phone number, address, and delivery status. A scheduled integration job produces CSV files for a shipping partner; internal staff can also download exports. Files lack clear TTLs and old copies sit in a shared directory.

### 8.1. Risk scenario

**Event:** An old CSV file is shared with the wrong recipient or sits in a folder with overly broad read permissions.

**Affected assets:** Delivery data, CSV copies, download logs, and any forwarded copies.

**Loss pathway:** Investigating source and recipients, halting sharing, reviewing permissions, supporting affected individuals per workflow, checking incident-handling obligations, cleaning lingering data, and addressing substantiated business consequences.

**Uncertainties:** Exact download count, unique individuals across files, whether the partner retained copies, exact contractual liabilities. These gaps require owner verification—never backfill guesses as verified facts.

### 8.2. Using inventory and data map to bound scope

```mermaid
flowchart LR
    O[(Order DB)] -->|Delivery info| J[Export Job]
    J -->|Batch CSV| S[(Object Storage)]
    S -->|Download| U[Authorized Staff]
    S -->|Delivery file| P[Shipping Partner]
    J -->|Error metadata| L[(Log Collector)]
    S -->|Backup / Version| B[(Backups)]
```

Verify whether temp files on servers, browser caches, employee downloads, partner dropboxes, object versions, or backups exist. **Every newly discovered path can change investigation scope and cost**, though do not assume every path was breached without evidence.

### 8.3. Actions to reduce financial impact

| Finding | Proposed control | Consequence-reduction mechanism |
|---|---|---|
| Files hold all orders and excess fields | Export only active deliveries and needed fields; prefer scoped APIs where suitable | Shrinks data exposed per event |
| Overly broad download access | Role-, order-, and scope-based permissions; log necessary access events | Cuts out-of-need access and aids containment |
| Exports persist indefinitely | Purpose-based retention, TTLs, and verified expiration jobs | Shrinks lingering copies and exposure duration |
| Logs record raw export contents | Redaction/no payload logging, check collectors and retries | Avoids extra personal data copies in observability |
| Staging uses real CSV files | Synthetic test data or reviewed transformed fixtures | Limits incidents spreading across differently permissioned envs |
| Unknown recipients and copies | Update inventory/lineage, owners, sharing rules, and contacts | Cuts investigation time, effort, and uncertainty |
| No expiry deletion workflow | Track deletion across source, exports, caches, and recipients per policy | Prevents copy accumulation and future cleanup costs |

Note: **minimization lowers potential loss but does not replace protecting remaining data**. A ten-row file containing highly private information can still cause severe impact. Consider both sensitivity and affected people's rights.

## 9. Comparing pre-control and post-control risk

A scenario can be evaluated using **explicitly labeled hypothetical parameters**. The internal example below is not based on real incident data:

| Parameter | Before controls | After controls |
|---|---:|---:|
| Expected scenario frequency | 0.25 /year | 0.08 /year |
| Conditional expected loss per event | 2.0 billion VND | 0.8 billion VND |
| **Expected annual loss** | **500 million VND** | **64 million VND** |
| **Expected difference** | | **436 million VND/year** |

In this table, both frequencies and losses **are hypothetical** to illustrate comparison. The 436 million VND/year difference is not guaranteed cash savings and cannot be cited as proven real-world control effectiveness until parameters are verified.

Comparing control costs to economic impact requires counting **implementation, operation, maintenance, reassessment, performance impact, and side-effect costs** over the same horizon. Even an expected-loss-reducing option must account for tail losses, mandatory obligations, and non-financial impacts.

### 9.1. Which parameters do controls affect?

- **Field and record limits:** primarily shrink scope and loss magnitude upon leak/misuse.
- **Permissions and authentication:** can lower unauthorized-access likelihood; require tests and monitoring.
- **Shorter retention and fewer copies:** shrink exposure window/points, simplifying deletion and containment.
- **Display masking:** curbs casual shoulder-surfing/UI exposure; effective only when APIs and exports are also properly designed.
- **Log redaction:** avoids creating extra sensitive copies and post-incident log scrubbing.
- **Backups and restore testing:** can cut downtime and losses from unavailability or corruption; keep only needed copies.
- **Incident response and data maps:** can cut detection, investigation, and recovery time.

One safeguard can influence multiple parameters; avoid summing overlapping “benefits” as if completely independent.

## 10. Limitations and pitfalls in estimation

### 10.1. Financial loss cannot be derived directly from record count

Suppose 100,000 records sit in a misconfigured bucket. You cannot apply a fixed “cost per record” to declare damages. Check data category, unique individuals, exposure duration, download evidence, recipients, exploitation level, applicable obligations, and actual or substantiated costs.

Losses do not always scale linearly: IR setups carry fixed overheads, while support and investigation costs can scale with volume. When copies overlap, summing rows across every copy **double-counts individuals**.

### 10.2. Do not use “maximum statutory fine” as default loss

Fines, damages, or contractual liabilities depend on jurisdiction, context, conduct, authority, and concrete events. In general knowledge docs, mark only **items requiring evaluation**; if quantified, back with valid sources and qualified reviewers. Never assume every personal data event triggers the same fine.

### 10.3. Avoid false precision

A hand-picked probability like `0.000137` is usually **less credible than explained assessment ranges**. When historical or comparable incident data is scarce, use ranges and sensitivity analysis: which variable shifts the outcome most, and which assumption needs priority verification?

### 10.4. Do not merge incident risk with security budgets

Recurring spend to maintain backups or run masking is a **control cost**. Losses from wrong or exposed data are **incident impacts**. The two belong side-by-side in investment decisions, never lumped into `Loss_per_event` when reporting incident loss.

### 10.5. Do not ignore affected parties

A financial view from the enterprise's perspective understates consequences to customers, employees, or partners. Consider impacts on data subjects and rights/interests that cannot be reliably monetized, per applicable policies and obligations.

## 11. Financial impact assessment records and accountability

Assessments can live in a risk register or data catalog, linked to asset IDs, flows, and purposes. Separate **assumed values** from **verified evidence**.

### 11.1. Illustrative YAML example

```yaml
assessment_id: RISK-SHIPPING-EXPORT-001
scenario: unauthorized_access_to_shipping_export
business_process: shipment_fulfillment

assets:
  - orders.shipping_details
  - shipping.csv_export
  - logs.export_audit
related_flows:
  - flow.orders.export
  - flow.export.partner_delivery

data_categories:
  - recipient_contact
  - delivery_address
classification_reference: data-classification-policy
purpose_reference: shipment-fulfillment-purpose

impact_dimensions:
  confidentiality: high
  integrity: needs_review
  availability: low
  financial: needs_quantitative_validation
  privacy_rights: separate_assessment_required

financial_estimate:
  currency: VND
  horizon: 12_months
  method: scenario_range
  low_amount: null
  most_likely_amount: null
  high_amount: null
  evidence_status: insufficient

existing_controls:
  - approved_partner_access
proposed_controls:
  - minimize_export_fields
  - add_export_expiry
  - review_download_permissions
  - verify_log_redaction

assessment_owner: security-risk
business_owner: logistics-operations
verification_state: pending
open_questions:
  - actual_download_scope
  - recipient_copy_retention
  - affected_unique_recipients
review_triggers:
  - new_export_field
  - new_partner
  - access_policy_change
  - retention_policy_change
```

The record above **is not an executable configuration**, does not claim an incident happened, assigns no unsubstantiated probabilities or amounts, and determines no legal duties. Terms like `high`/`low` only describe the sample rating; official scales must reference organizationally approved criteria.

### 11.2. Evidence and owners

| Area needing confirmation | Typical lead | Example evidence |
|---|---|---|
| Purpose and data scope | Data/Business Owner | Purpose statement, business requirements, field list |
| Assets and copies | Engineering/Data Governance | Inventory, data map, schemas, job/export configs |
| Access surface | Security/Engineering | IAM/ACLs, permission tests, audit metadata |
| Operational impact | Operations/Finance | Downtime duration, rework counts, permanently lost orders |
| Remediation costs | SRE/Incident Response | IR logs, labor hours, vendor quotes |
| Legal & contractual obligations | Privacy/Legal/Vendor Management | Reviews under applicable rules and agreements |
| Retention and deletion | Data Owner/SRE/Engineering | Expiry schedules, job outcomes, exception statuses |
| Risk acceptance or treatment | Authorized decision-maker per workflow | Risk decision, plan, deadline, and verification results |

Where a parameter lacks backing, mark **pending** and assign clarification duties. A polished spreadsheet or YAML file never replaces evidence.

## 12. Practical exercise: assessing financial impact of a PII-logging bug

**Scenario:** An ordering application sends `order_id`, recipient name, phone number, and address to Shipping Worker. After a config change, the error handler writes raw payloads into centralized logs. Logs have longer retention than error diagnostics require and are readable by several unrelated internal teams. Operations spots the bug and proposes enabling redaction, trimming event fields, shortening log retention to match approved purpose, and adding tests.

### 12.1. Requirements

1. Write **one risk scenario** specifying asset, event, log storage, data categories, accessible parties, and uncertainties.
2. Break **financial impact** into components: investigation/containment, code and config fixes, retesting, policy-aligned data cleanup, support, or other substantiated consequences.
3. Explain why **a loss cannot be computed immediately by multiplying log record count by a fixed unit price**.
4. Analyze impacts on confidentiality, integrity, availability, and privacy, keeping them distinct from unquantified monetary figures.
5. List places where copies could linger: log collectors, archives, backups, log exports, and recipient systems if any.
6. Propose controls reducing **likelihood** or **loss magnitude**; specify owners and verification evidence.
7. Using the **hypothetical** figures below, compute pre-/post-control expected loss and state limitations of the conclusion.

**Assumptions for calculation practice only:** pre-control expected frequency 0.3 events/year, conditional expected loss 900 million VND/event; post-control 0.1 events/year and 400 million VND/event.

### 12.2. Reference solution

**Scenario:** “The app sends delivery payloads containing contact info to centralized logging on error; a team unrelated to delivery operations can read those logs, triggering investigation, permission tightening, and cleanup of out-of-purpose copies.”

**Items to evaluate:** staff hours scoping logs, removing or restricting data per procedure; code/config fixes, testing log paths; coordinating responsible teams and partners if data actually went external; support or obligation costs where substantiated. Do not tack on “fines” without knowing the facts and applicable law.

**Calculation under assumptions:**

```text
Before: 0.3 × 900 million = 270 million VND/year
After:  0.1 × 400 million =  40 million VND/year
Expected difference:        230 million VND/year
```

The result **does not prove** controls save 230 million in cash annually. All four inputs are hypothetical; verify conditions, control operating costs, rare tail risks, and non-financial impacts.

| Control | Impact-reduction mechanism | Evidence to gather |
|---|---|---|
| Redaction at log emission | Prevents adding contact copies to collector | Normal/error/retry log tests, deployed version config check |
| Purpose-scoped event payloads | Reduces data available to leak into logs accidentally | Event schemas and contract tests |
| Log store access controls | Curbs out-of-role reading | IAM/ACL review and permission tests |
| Verified retention/expiry | Cuts persistence of unneeded logs | Lifecycle configs and execution reports |
| Current inventory and data map | Speeds locating logs/archives/backups and owners | Asset/flow mapping, latest review |
| Test copy controls | Prevents reproducing leaks in weaker environments | Synthetic test fixtures and access policy |

### 12.3. Self-check criteria

A submission meets expectations when it identifies a **clear scenario**, **financial loss pathways**, **uncertainties**, **non-financial factors**, **concrete controls with evidence**, and **distinguishes hypothetical numbers from real data**.

## 13. Financial impact assessment checklist

- [ ] Clear scenario: asset, event, origin, destination, and affected parties.
- [ ] Examined confidentiality, integrity, availability, purpose limitation, and lifecycle impacts.
- [ ] Examined data at field, dataset, and combined levels alongside classification labels.
- [ ] Inventoried databases, APIs, events, caches, logs, exports, BI, backups, tests, and third parties.
- [ ] Loss items state causal mechanism, units, time horizon, owner, and data source.
- [ ] Distinguished response costs, lost economic benefit, control costs, and long-term consequences.
- [ ] Avoided double-counting affected people, copies, revenue, and contribution margin.
- [ ] Avoided hardcoding fines or legal duties without assessment under applicable law.
- [ ] Included assumption ranges or uncertainty expressions, especially where data is sparse.
- [ ] Identified impacts on individual rights and interests even when hard to monetize.
- [ ] Analyzed how minimization, masking, permissions, retention, deletion, log redaction, and backups affect risk.
- [ ] Assigned approval accountability, treatment decisions, control evidence, and reassessment schedules.

**Remember:** Financial impact translates data security consequences into monetizable evaluation items, yet is valuable only when **scenarios, scope, assumptions, and evidence are clearly stated**. Inventory, classification, and data minimization shrink what can be affected; access controls, masking, retention, deletion, and copy protection curb both incident likelihood and loss magnitude across the entire lifecycle.
