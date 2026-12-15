# Impact level decision

In the **Security Impact** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, an **impact level decision** is the determination of how severe potential consequences would be if the **confidentiality (C)**, **integrity (I)**, or **availability (A)** of a data asset is compromised. Results drive classification labeling, protection requirements, and prioritization of minimization, access control, masking, sharing, retention, deletion, and governance of logs, copies, and test data.

Unlike picking a label by gut feel, an impact level decision requires a **clear subject, consequence scenario, tiered criteria, evidence, accountable approver, and review triggers**. Table names, storage technologies, or whether encryption is enabled do not by themselves establish the impact level.

> **Core principle:** Impact level describes **consequences if a security property is lost**, not the probability of an attacker succeeding. Controls can reduce current risk, yet do not automatically shrink potential consequences.

This lesson progresses from assessment questions to decision tables, real examples, metadata, and operational workflows so classifications remain explainable and auditable.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish security impact from sensitivity, risk level, incident urgency, and data retention duration.
2. Independently assess consequences of losing **C**, **I**, and **A**, rather than picking a single generic label.
3. Build consistent impact criteria spanning impacts on people, operations, finances, obligations, and reputation.
4. Distinguish a single record, an accumulated dataset, copies, derived data, and dependent systems.
5. Explicitly record evidence, assumptions, uncertainty, and decisions when information is incomplete.
6. Run workflows for proposal, consultation, approval, resolving disagreements, and periodic reassessment.
7. Map outcomes to access permissions, masking, minimization, logs, backups, sharing, retention, and deletion.
8. Embed decisions into data inventories, data maps, and technical tests proving implementation.

## 2. What questions does an impact level decision answer?

A data asset can be a field, record, table, dataset, file, event, report, access key, copy, or entire datastore. For each subject, ask three hypothetical questions:

- **Loss of confidentiality:** What happens if an unauthorized party reads or receives this data?
- **Loss of integrity:** What happens if data is modified, forged, partially deleted, or becomes inaccurate without timely detection?
- **Loss of availability:** What happens if data or usability is unavailable at the exact moment needed?

Then clarify: **who** suffers consequences, in **which activity**, at **what scale**, over **what timeframe**, and under **which conditions**.

For example, a published price list may carry low confidentiality sensitivity since anyone can read it, yet high integrity impact if unauthorized price edits make the ordering system miscalculate totals. An integration token may carry huge confidentiality impact despite being a short string, because anyone holding it can call APIs or manipulate other data.

### 2.1. Concepts to keep distinct

| Concept | Primary question | What NOT to infer |
|---|---|---|
| **Impact level** | If C/I/A is compromised, how severe are the consequences? | Does not reveal how likely an incident is |
| **Likelihood** | How probable is an incident under the current threat landscape? | Does not make an incident's consequences lighter or heavier |
| **Risk level** | What risk tier results from combining impact, likelihood, and context? | Not another name for impact |
| **Data classification** | Which policy label and handling tier does the asset need? | Should not rely solely on a C criterion |
| **Regulatory obligation** | Which statutory, industry, or contractual conditions apply? | Does not mean all regulated data has identical impact |
| **Retention** | Why keep it, from when, until when, and how to dispose? | Cannot be derived automatically from a High or Critical label |
| **Incident severity** | What is a live incident actually impacting and what response tier is needed? | Not always equal to the asset's theoretical impact |

These decisions are **related yet independent**. A datastore may be tightly locked down so compromise likelihood is low, yet if all records leak, consequences remain high.

### 2.2. Impact is not solely a monetary figure

Financial losses matter yet cannot replace other harms. A personal data leak can harm privacy, safety, and user trust in ways that cannot be reliably converted into dollars. A wrong operational control record can endanger human safety despite holding no confidential secrets.

When making decisions, organizations should therefore maintain **consequence categories** and severity criteria rather than forcing every business team to invent revenue-loss numbers.

## 3. The three C, I, A impact dimensions

### 3.1. Confidentiality

Confidentiality is compromised when data is read, extracted, or shared with unauthorized actors.

Questions:

- Does data identify or allow inferring an individual?
- Are authentication secrets, keys, internal docs, or critical commercial info present?
- Can data facilitate phishing, impersonation, threats, or access to other systems?
- Is one person exposed or many? How long a history of granular data?
- Do recipients hold auxiliary data enabling joins and inference?
- Do confidentiality duties or release limits apply?

For instance, exposing one customer's phone number versus exposing millions of records with addresses and transaction history carries different consequence scales. **Dataset size and linkability** are essential inputs.

### 3.2. Integrity

Integrity is compromised when data is altered, forged, wrongly deleted, swapped, or untrustworthy, especially when discrepancies change decisions.

Questions:

- Does this field govern payments, delivery addresses, access rights, or business states?
- Can discrepancies cause wrong decisions, losses, breached obligations, or safety risks?
- Are modifications caught via reconciliation, signatures, logic checks, or verification steps?
- Can accurate copies be restored or reconciled against trusted sources?
- How much do consequences grow the longer bad data goes undetected?

For example, a published price list is public for confidentiality, yet unauthorized price changes cause heavy damage. Hence, **Public read never implies Public write**.

### 3.3. Availability

Availability is compromised when data cannot be accessed or used on time to serve business operations.

Questions:

- Does data sit on a critical service execution path?
- If unavailable for minutes, hours, or longer, how do consequences escalate?
- Are backups, manual workarounds, or recovery systems available?
- Which dependencies stall while data is missing?
- Do consequences affect safety, service outages, or user commitments?

For instance, active delivery schedules require high availability during operations; year-end archived vouchers rarely read may not need high daily availability, yet still require integrity and retrievability for valid requests.

### 3.4. Assess each dimension before aggregating

Suppose asset X scores:

~~~text
Confidentiality: High
Integrity:       Moderate
Availability:    Low
~~~

Do not write just “High” and discard the breakdown. The C/I/A vector drives targeted controls: restrict read/export for high C, tighten validation and write rights for significant I, and align recovery targets to A and business needs.

Convert a vector into a **single aggregate label** only via an organizationally approved rule. Taking the maximum level is a common illustrative rule, yet exceptions or contextual adjustments may apply; never treat it as a universal formula for every classification model.

## 4. Consequence categories as evidence

Responsible decisions examine **multiple angles of impact**. The categories below offer a rubric design template:

| Consequence group | Assessment questions | Example scenario |
|---|---|---|
| **People and privacy** | Does leaked or wrong data cause harm, discrimination, fraud, or safety risk? | Exposing travel history, addresses, contacts |
| **Service operations** | How badly are customers or core workflows disrupted? | Unable to deliver orders or process requests at peak |
| **Financial** | Does it trigger wrong transactions, losses, fraud, or major recovery costs? | Wrongly altering payout totals or beneficiaries |
| **Legal and commitments** | Risk of failing security, recordkeeping, contract, or data-rights duties? | Sharing data outside approved purposes |
| **Reputation and trust** | How severely does the event erode trust or partnership viability? | Unauthorized publication of a customer dataset |
| **Safety and health** | Could wrong/missing data directly harm human beings? | Operational params impacting safety systems |
| **Strategic information** | Does exposure/tampering forfeit competitive edge, know-how, or key plans? | Pre-release leak of business plans |
| **Cascading impact** | How many systems or decisions consume this asset as input? | Wrong account status skewing multiple services |

Each group requires **thresholds or descriptions accepted within the organization**. Never apply identical revenue thresholds to a small team and a national platform without calibration.

### 4.1. Different outcomes under different conditions

Consequences must rest on **sufficiently specific** scenarios. For example, all three are “loss of order table availability,” yet:

- Losing a non-essential report copy for one hour.
- Losing the primary orders database during peak shopping hours.
- Losing voucher records when needed to satisfy a time-bound request.

Three scenarios yield three distinct consequences. Record asset, context, and assumptions so reviewers never conflate situations.

### 4.2. Do not add or subtract factors by intuition

A point scorecard helps discussion yet never proves validity on its own. Assigning “legal = 3, financial = 2, reputation = 2” and summing to 7 requires sound scales, weights, and conversion rules.

This lesson prioritizes **qualitative rubrics with anchor examples**. If your organization uses an approved quantitative model, apply and validate that model rather than inventing an ad-hoc equation and calling it industry standard.

## 5. Building a consistent impact scale

An illustrative four-level model:

- **L1 — Low:** limited consequences manageable within routine operations; minimal effect beyond a narrow scope.
- **L2 — Moderate:** noticeable impact on a group of people or workflow; requires coordinated remediation with meaningful loss or disruption.
- **L3 — High:** serious consequences for many people, critical workflows, major obligations, or trust; requires substantial response and resources.
- **L4 — Very high / Critical:** exceptionally grave, widespread, or hard-to-reverse consequences, potentially touching safety, core operations, or lasting harm.

This is a **training scale**, not a mandatory standard. Organizations may use three levels (Low/Moderate/High) or different labels. Never invent fixed dollar amounts, headcounts, or outage durations per tier without approved organizational criteria.

### 5.1. Starter rubric table

| Criterion | L1 — Low | L2 — Moderate | L3 — High | L4 — Critical |
|---|---|---|---|---|
| **Impact on people** | Limited, manageable inconvenience | Noticeable disadvantage to a defined group | Serious harm or wide scope | Grave, hard-to-reverse consequences |
| **Operations** | Minor disruption, workarounds exist | A primary workflow noticeably degraded | Major halt to critical operations | Core service viability threatened |
| **Financial** | Loss within small approved threshold | Exceeds routine handling threshold | Large loss per org criteria | Exceptionally large loss |
| **Obligations/legal** | Limited impact, simple handling | Requires structured review and fix | Likely breach of major obligations | Grave legal/remediation consequences |
| **Reputation** | Narrowly scoped trust dip | Clear impact on direct stakeholders | Significant erosion of trust | Prolonged, widespread damage |
| **Recoverability** | Fixed via routine process | Requires notable coordination and time | Complex recovery, prolonged outage | Hard to reverse or unrecoverable at scale |

When applying a rubric, describe the **scenario**. An asset does not automatically land in L4 just because it contains keywords like “health,” “payment,” or “secret.” Equally, do not drop an asset to L1 merely because few people currently know about it.

### 5.2. Anchor levels with controlled examples

Each level should have approved internal anchors, such as:

- A publicly released record has low C impact on unauthorized reads because reading creates no added security fallout.
- A bounded set of contact details can cause clear harm on leak and warrants scoping by subject count.
- A key granting access across systems can cause severe harm even as a single value.
- A config file controlling a critical workflow can have higher I or A than C.

Anchor examples should be calibrated to the organization's sector, size, and risk appetite—never turned into rigid dogma.

## 6. Unit of decision: field, dataset, or system?

Impact levels depend on **the unit evaluated**. A single field, one record, the entire database, and an accumulated export produce different consequences.

| Unit | Points to check | Common mistake |
|---|---|---|
| **Field** | Is the value directly sensitive or decision-critical? | Inspecting a standalone reference ID while ignoring lookup tables |
| **Record** | What does the field combination reveal or control? | Labeling solely from obviously named fields |
| **Dataset/table** | Scale, historical span, bulk query capability? | Treating one million records like one record |
| **Export/report** | Which fields, which subset, still identifiable? | Assuming summary reports are always Public |
| **Log/event** | Payloads, tokens, identifiers, URLs, indirect details? | Treating all logs as “Internal” |
| **Backup/snapshot** | How many sets included, restore rights, data extraction? | Assuming encrypted backups have low impact |
| **System/service** | Dependency impact, disruption scope, joined data? | Giving the whole system one tier and skipping field controls |
| **Derived data** | Linkable, detokenizable, inferable, or identifying? | Downgrading labels just for hashing or dropping names |

You may label a **sufficiently homogeneous dataset** for governance, while explicitly noting components with different tiers to get permissions and retention right. For instance, an orders table holds delivery info needing early deletion alongside vouchers needing retention under another basis. Forcing one duration across all fields risks over-retention or under-retention.

### 6.1. Inheritance mechanism

A verbatim copy does not drop in impact level merely by sitting in test, archive, or backup. When creating derived datasets, reassess only if structure and inference potential change **substantively**, not merely on format conversion.

An organization may enforce a conservative rule—“aggregate tier is no lower than the most sensitive field”—to prevent casual downgrades. That **conservative default** helps many cases, yet never substitutes for reassessing reduced or transformed derived data whose real consequences changed.

### 6.2. Scale and linkage can elevate consequences

Example of a support event:

~~~text
record:     user_ref=U-207; status=REQUEST_RECEIVED
dataset:    millions of events + timestamps + locations + access history
linkage:    mapping table connecting user_ref to real accounts
~~~

One isolated event reveals little; an accumulated set joined with a mapping table reveals personal behavior. Consequently, **record volume, history depth, queryability, and auxiliary tables** are decisive inputs to impact level.

## 7. Gathering evidence before scoring

An assessment sheet should start with **verified facts**, separated from judgments and assumptions.

| Info group | Questions to answer | Usable evidence sources |
|---|---|---|
| Asset identity | Which dataset, owner, version? | Data inventory, schemas, catalog |
| Contents | Fields, data categories, relations, linkability? | Data dictionary, schema samples without real data |
| Purpose | Which business workflows/conditions use it? | Purpose decisions, business workflow docs |
| Scale | How many records/people, history length, growth rate? | Aggregate count metadata, non-identifying stats |
| Storage locations | Which DBs, caches, exports, logs, backups, tests, SaaS? | Data maps, lineage, pipeline configs |
| Access rights | Who can read, write, export, restore? | IAM/RBAC matrices, service accounts |
| Dependencies | Which decisions or services consume this data? | Architecture diagrams, ops runbooks |
| Obligations | Which laws, sector rules, contracts, or standards matter? | Legal/Privacy/Compliance records |
| Recoverability | Are there alternate sources, reconciliation, backups, restores? | Backup procedures, drill results |
| Consequence scenarios | If C/I/A is lost, who suffers and how? | Owner/SME discussions, logged past incidents |

Avoid pasting **real data samples** into sheets solely to prove sensitive fields exist. Use field names, schemas, aggregate counts, and links to permissioned docs.

### 7.1. Separating evidence from assumptions

Example:

- **Evidence:** table has an address field and roughly two million rows per catalog metadata on the check date.
- **Assumption:** every row belongs to a distinct individual and all are currently active.
- **Scenario:** unauthorized party downloads the full table and joins with identifiers from another source.
- **Conclusion:** C may be high due to affecting many people, though linkage conditions and actual scope need review.

Explicitly flag uncertainties. When a decision rests on a major assumption, assign a verification owner and review date rather than treating it as fact.

## 8. Impact level decision workflow

~~~mermaid
flowchart TD
    A["Identify asset and assessment scope"] --> B["Gather metadata, purpose, recipients, scale"]
    B --> C["Build separate C, I, A loss scenarios"]
    C --> D["Describe consequences to people, ops, obligations"]
    D --> E["Compare against rubric and anchor examples"]
    E --> F{"Evidence sufficient and consistent?"}
    F -->|No| G["Log assumptions, apply cautious interim protection, request info"]
    G --> B
    F -->|Yes| H["Propose C/I/A + rationale per tier"]
    H --> I["Cross-review and approve per authority"]
    I --> J{"Disagreement or exception?"}
    J -->|Yes| K["Escalate, log decision and review deadline"]
    K --> I
    J -->|No| L["Record labels, policy, data map, and evidence"]
    L --> M["Implement controls and test"]
    M --> N["Reassess when content, scale, or purpose changes"]
~~~

### Step 1 — Frame the scope

Document which asset is being decided, version, dataset field group, environment, and usage case. Assessing an API returning single orders cannot be applied directly to the full database or bulk exports.

### Step 2 — Pick clear scenarios

Example for a delivery dataset:

- **C:** unauthorized actor obtains names, phone numbers, and addresses.
- **I:** address or recipient is wrongly altered, causing misdelivery.
- **A:** couriers cannot access delivery details during operating hours.

Avoid vague phrases like “gets hacked” that obscure which property breaks and what consequences follow.

### Step 3 — Describe consequences in context

For each scenario, assess affected parties, recoverability, timing, scale, sensitivity, and system dependencies. Attacking one record, multiple records, or an accumulated store yields different consequences; state which scenario the decision covers.

### Step 4 — Assign levels per dimension

Check the organizational rubric and state why consequences fit L2 rather than L1, or L3 rather than L4. If two tiers seem plausible, record uncertainty, apply a conservative interim proposal per workflow, and seek verification.

### Step 5 — Cross-review and approve

Data owners bring business understanding and approve classification within authority; Security/Privacy and ops SMEs consult or co-approve depending on org model; custodians verify where data lives and feasibility of controls.

### Step 6 — Enforce and verify

Update catalogs, tags, IAM, APIs, pipelines, logging, backups, and lifecycle workflows. An approved classification record **does not by itself prove the system complies**.

### Step 7 — Reassess

When data volume grows, fields are added, recipients change, datasets join, exports open, environments shift, or new tasks use the data, check whether impact changed.

## 9. Rules for aggregating impact levels

An organization may need a single headline label like **Restricted** or **High**, yet should retain the C/I/A vector.

Example internal model using ordinal levels L1–L4:

~~~text
C = L3, I = L2, A = L1
aggregate_impact = L3   # if approved policy uses the high-watermark (max) rule
~~~

The **max rule** prevents burying a severe consequence under lower scores, though it does not describe full handling needs. A low-C, high-I asset needs tight write locks and integrity verification rather than banning everyone from reading.

Another model may apply **distinct control profiles** for C/I/A without collapsing to one tier. Whenever an aggregate label exists, record the **rollup rule version** so decisions across teams remain comparable.

### 9.1. Do not average ratings

If C = L4, I = L1, A = L1, an arithmetic mean dilutes a critical property. Unless a vetted quantitative model explicitly justifies otherwise, never average ordinal tiers to lower a rating.

### 9.2. Do not sum impacts from unrelated scenarios

If one portion of a dataset has high I due to business controls while another has high C due to identifiers, examine **who accesses each portion** and which policies govern. A dataset-level label protects the whole store, yet field-level APIs and retention still need separate rules to avoid over-retention or wrong permissions.

### 9.3. Conclusions need brief, concrete rationales

Instead of:

~~~text
classification = high
reason = sensitive data
~~~

Write:

~~~text
confidentiality = high
reason = contact profiles at large scale; linkage to identified accounts
integrity = moderate
reason = incorrect delivery details cause material operational harm
availability = moderate
reason = temporary outage disrupts delivery but manual fallback exists
decision_scope = full production delivery_contact dataset
~~~

Terms like high and moderate here are illustrative outputs, **not real findings for a named system**.

## 10. Decision example for an order system

Suppose a commerce platform holds these assets:

1. Published product catalog and prices.
2. Phone number and address of a single recipient.
3. Large long-term store of delivery histories for many people.
4. Integration token for partner APIs.
5. Daily sales total table by date and product.
6. Order service access logs.
7. Full database backups.

The table below is an **illustrative exercise** using the L1–L4 scale. Accuracy depends on live context and an approved rubric.

| Asset | C | I | A | Representative rationale |
|---|---|---|---|---|
| Public price list | L1 | L3 | L2 | Anyone can read; wrong price edits cause major harm |
| Contact info for one active order | L2 | L2 | L2 | Exposure, misdelivery, or delivery disruption |
| Large contact and delivery history store | L3 | L3 | L2–L3 by dependency | Scale, behavioral data, cross-service dependency |
| Token with bulk label edit/create rights | L3–L4 by scope | L3–L4 | L2 | Token exposure enables unauthorized operations |
| Total sales report checked for inference | L1–L2 | L2–L3 | L1–L2 | C depends on re-identifiability; I affects decisions |
| Logs recording reference IDs only | L1–L2 or higher by content | L2 | L1–L2 | IDs may link to people; reliability needs protection |
| Full database backups | Content/scale-dependent, potentially L3–L4 | L3 | Per recovery needs | Large copies, restore rights, risk of data resurrection |

Ranges like L2–L3 signal **more info is needed**, not a valid final classification when systems require one tier. After gathering evidence, authorized leads must pick a tier or apply interim safeguards per procedure.

### 10.1. Deep dive: integration tokens

A token only dozens of characters long is not low-impact. If it can read all orders or alter delivery addresses, losing confidentiality of the token equates to losing control over the data it reaches.

Evaluate:

- Effective permissions: read, write, create, delete, export?
- Scope: one partner/tenant or system-wide?
- Expiry, revocability, and privilege segmentation?
- Can abuse be monitored, detected, revoked, and undone?

**Least privilege** shrinks a token's blast radius, yet when deciding impact, state the scenario and scope evaluated—never just write “token encrypted.”

### 10.2. Deep dive: summary reports

A nameless report can still identify individuals when cells are tiny—for example, counting a health status where one rare location/time holds one person. C decisions must factor release context and recipients' auxiliary data.

Conversely, a properly aggregated report vetted against inference with negligible linkability can score lower C than the source. **That is an evidence-backed reassessment**, not an automatic property of every GROUP BY query.

## 11. When impact shifts with context

### 11.1. From one record to the full dataset

Leaking one shipping address causes noticeable harm; leaking millions of addresses with delivery history multiplies harm via scale and behavioral inference.

Yet never multiply impact mechanically by row count. Account for duplicates, true unique-subject count, relationship span, and exploitability of exposed data.

### 11.2. Adding new fields

A table initially holds only order ID and status. Later, phone numbers, free-text delivery notes, and drop-off coordinates are added. C may rise due to new contents; I may rise if new fields steer fulfillment decisions.

This event must trigger updating **data inventory, data map, permission matrices, masking, and retention**—not merely flipping a database tag.

### 11.3. Joining datasets

A customer-ID table and an activity-history table may seem weakly identifying alone. Joined with a mapping table, the combined set reveals individual behavior.

Decision records should document **which links exist or are reasonably feasible**, by whom, and on which systems. Never assume hashes or tokens always block linkage.

### 11.4. Changing environments or recipients

Copying production to test does not lower impact. Adding a partner with bulk download access shifts leak scale and sharing boundary reliability. Assess impact for the **concrete copy and flow**, and enforce matching controls.

### 11.5. Shifting purpose and retention

Keeping years of delivery history builds a far richer behavioral set than holding single-transaction data. Extending retention or opening new archives therefore warrants checking **accumulated scale, combinability, and copies**.

Never infer “High always deletes short” or “Low stays forever.” Retention depends on purpose and obligations, while impact level governs protection during that retention period.

## 12. Who decides and who is accountable?

Decisions can start in engineering yet must not rely solely on sysadmin judgment. Typical roles include:

| Role | Responsibility for impact level decision |
|---|---|
| **Data owner** | Defines purpose, business consequences, affected groups, and decides/approves within authority |
| **Data steward** | Completes metadata, field definitions, asset scope, lineage, and catalog evidence |
| **Data custodian** | Verifies where data lives, permissions, sharing points; implements controls per decision |
| **Security** | Guides rubrics, security scenarios, controls, and cross-checks consistency |
| **Privacy/Legal/Compliance** | Verifies applicable obligations, affected-party scope, usage and sharing rules |
| **Dependent service owner** | Describes integrity and availability fallout on workflows and recovery windows |
| **Data recipient** | Supplies info on storage, usage, copies, and controls within their responsibility |

Depending on the organization, the **Accountable** approver may be the Data Owner or a classification board. What matters is clear, consistent authority recorded in the decision record.

### 12.1. Illustrative RACI

| Activity | Owner | Steward | Custodian | Security | Privacy/Legal |
|---|---|---|---|---|---|
| Select asset and purpose | A/R | R metadata support | C | C | C |
| Gather content and scale evidence | A | R | R technical | C | C |
| Describe business consequences | A/R | C | C | C | C |
| Map against C/I/A rubric | A | C | C | R | C |
| Review special obligations | C | I | C | C | A/R per authority |
| Approve impact label | A per workflow | I | C | C or co-approve | C |
| Implement IAM/masking/logs/backups | I | C | A/R technical | C | C |
| Verify and reassess | A | R catalog | R operations | R review | C |

A = Accountable, R = Responsible, C = Consulted, I = Informed. This is an **example table**, not a legal rule or mandatory org chart. If two groups share A on one decision, split sub-tasks or clarify final sign-off.

## 13. When evidence is incomplete or stakeholders disagree

Parties frequently disagree:

- Data owner sees a table as Low because it is internal-only.
- Security rates it High because it carries keys linking to all customers.
- Custodian discovers an uninventoried automated export to a partner.
- Privacy/Legal identifies processing obligations requiring review.

Do not “vote and average.” Instead:

1. Record the **scenario** and scope each party is evaluating.
2. Separate verified facts from missing assumptions.
3. Compare against exact C/I/A definitions in the rubric.
4. Apply proportionate interim protections while evidence is missing per workflow.
5. Escalate to proper authority when disagreements touch policy.
6. Record decision, rationale, effective date, and mandatory reassessment trigger.

### 13.1. Do not use “pending” to leave data unprotected

If affected headcount is unknown yet the dataset holds identifiers and addresses, do not publish openly or omit controls. Apply a cautious interim label, restrict exports, and set a review deadline while gathering evidence.

However, interim labels must never pose as final decisions. Records should distinguish **recommended, approved, provisional, superseded**, or equivalent organization-defined statuses.

### 13.2. Exceptions are not impact downgrades

When a legacy system cannot enforce High protections yet, the answer is not lowering the label to Low so the system “passes compliance.” Log **control gaps, risks, compensating controls, exception approvers, and remediation deadlines** per procedure.

Impact reflects consequences; control implementation status is a separate matter.

## 14. From impact level to protective controls

Decisions matter when they place controls correctly. **Control mapping** should evaluate C/I/A individually:

| Situation | Suggested controls | Verification evidence |
|---|---|---|
| **High C** | Least privilege, field/record access control, masking, export limits, appropriate encryption | IAM, negative access tests, field allowlists, export logs |
| **High I** | Tight write permissions, validation, reconciliation, authoritative sources, tamper detection | Unauthorized-edit tests, version history, reconciliation logs |
| **High A** | Resilience, appropriate backups, drills, dependency monitoring | Restore test results, drill schedules, service uptime metrics |
| **Large scale** | Partitioning, bulk query caps, tenant isolation, anomaly monitoring | Anti-mass-export tests, quotas, audits |
| **Sensitive copies** | Restrict download/restore rights, protect keys, manage copy lifecycle | Backup/storage configs, restore drills |
| **Derived data** | Reduce granularity, check inference, reassess labels | Transformation docs and test outputs |
| **Multiple recipients** | Scoped access, purpose checks, role-based contracts, downstream purge | Data maps, client permissions, destination confirmations |

### 14.1. Do not bind each level to a rigid checklist

Although baselines for Low/Moderate/High help, tailor controls to **concrete consequences**. A low-C, high-I asset needs strict write protection; a confidentiality-centric baseline can miss key integrity needs.

Protection also weighs **implementation cost, residual risk, and mandatory duties**, without using those factors to alter assessed impact without substantive justification.

### 14.2. Pay special attention to APIs and exports

A UI may mask phone numbers while the API still returns raw values. To hide values from a role, enforce controls at the server/sharing boundary, not solely in UI code.

Example:

~~~text
Protected source:         phone=0901234567
Standard support response: phone=******4567
Privileged role response:  only with valid permission, purpose, and audit
Log:                      order_ref=ORD-2048; action=verify_contact
~~~

A reference ID can still link back to a person. Logs therefore need classification and retention matching their contents—not automatic Public status.

## 15. From impact to minimization and retention

**Minimization** cuts data at every stage: skip unneeded collection; process only needed fields/records; curb sharing; delete or coarsen when purpose ends.

**Retention** decides to keep data for a concrete purpose/obligation, from a clear trigger to a defined expiry action. Impact sets **protection rigor during that period**, never the day count itself.

### 15.1. Example of two purposes in one record

An order record contains:

- Delivery address and drop-off notes.
- Order ID and total amount.
- Support-handling details.
- Vouchers required to be retained under verified obligations.

If the entire record carries high C and the longest retention window, **delivery details get over-retained**. Better design splits fields by purpose, revokes usage rights as purposes end, and keeps only substantiated fields.

Long-retained fields do not get downgraded. Existing vouchers still warrant commensurate protection in archive state.

### 15.2. Changing retention warrants reassessing impact

Extending retention or merging stores increases **historical scale and linkability**. Re-evaluate whether potential consequences shifted alongside verifying retention justification—never just tweak a technical TTL.

### 15.3. Deletion is not masking

UI masking does not delete underlying values. Tokenization or pseudonymization can preserve linkability. Anonymization requires contextual re-identifiability evaluation. When retention expires with no remaining basis, execute appropriate disposition across managed copies.

## 16. Impact on logs, telemetry, caches, and test data

### 16.1. Logs and traces

A common bug is logging full request bodies for debugging. If requests contain contacts, tokens, or regulated info, logs inadvertently become **high-C assets**.

Principles:

- Filter unneeded fields **before writing logs**.
- Never log passwords, tokens, keys, or sensitive payloads unrelated to diagnostics.
- Classify logs by **actual content**, not the observability tool's name.
- Define clear read rights, retention, and log copies.
- When sensitive data leaks into logs, remediate log stores and generated copies.

Example:

~~~text
Inappropriate:
ERROR user_profile_update payload={full_name, phone, address, access_token}

Better:
ERROR user_profile_update request_ref=REQ-3172 error_code=VALIDATION_FAILED
~~~

**Request references** can still link to individuals inside the system, so govern log access, scale, and retention accordingly.

### 16.2. Caches and search indexes

An API restricting fields while a search index holds full records opens a bypass. Custodians must review index contents, query privileges, export modes, cache TTLs, and invalidation on revocation or deletion.

### 16.3. Backups and snapshots

Full database backups accumulate large data volumes, so impact can exceed a single record. Encryption and cross-region storage reduce risk yet do not shrink consequences on unauthorized decryption.

For high A, prioritize backups and recovery drills; for high C, restrict downloads, restores, and key access. **Post-restore**, reconcile deletion states to prevent resurrecting expired records.

### 16.4. Test data

Copying production to test never lowers sensitivity. Prefer synthetic data or appropriately transformed datasets. Whenever an exception requires real data, apply matching classification, permissions, expiry, log scrubbing, snapshot controls, and deletion workflows.

A copy swapping names while leaving phone numbers, addresses, or mapping tables intact still identifies real people.

## 17. Impact in internal and external sharing

A sharing boundary alters consequence scope because:

- Recipients may gain bulk download rights.
- Recipients may hold auxiliary tables enabling re-identification of seemingly anonymous data.
- Recipients may retain data longer or forward to subcontractors.
- APIs may allow writes/edits instead of read-only.
- Data crosses into different environments or jurisdictions.

Before approving sharing, maintain a **data map specifying source–destination, fields, records, purpose, permissions, retention, and copy handling**.

Verification questions:

1. Does the recipient need record-level data or only aggregates?
2. Can reference IDs replace raw values with auth-checked lookups where needed?
3. Can access be scoped solely to orders/customers/tenants the recipient handles?
4. How does the recipient handle logs and backups containing shared data?
5. What are workflows for data correction, access revocation, deletion, and incidents?
6. Do new sharing points alter the source dataset's or export's impact?

Cloud or SaaS providers are not automatically Data Owners. Real roles under business operations and law must be established; internal custodians must still monitor vendor execution within responsibility bounds.

## 18. Decision record template for a data catalog

The YAML below is an **illustrative template for storing impact decisions**, not a lesson metadata schema. The L1–L4 scale, system names, and tiers are examples, not mandatory requirements.

~~~yaml
decision_id: IMP-DELIVERY-CONTACT-2026-01
asset_id: orders.delivery_contact
decision_type: impact_level
scope:
  unit: production_dataset
  includes:
    - recipient_name
    - recipient_phone
    - shipping_address
    - approved_delivery_note
  excludes:
    - standalone_public_product_catalog
  approximate_record_count: large_dataset_requires_verification
context:
  business_purposes:
    - fulfill_delivery
    - handle_approved_delivery_support
  systems:
    - orders_database
    - delivery_search_index
    - approved_partner_api
  copies:
    - cache
    - service_logs_if_containing_data
    - backup
classification:
  scale: L1_to_L4_illustrative
  confidentiality:
    level: L3
    scenario: unauthorized_bulk_access_to_delivery_contacts
    rationale: many_identifiable_people_and_linkable_delivery_history
  integrity:
    level: L2
    scenario: unauthorized_modification_of_delivery_address
    rationale: wrong_delivery_and_operational_rework
  availability:
    level: L2
    scenario: data_unavailable_during_operating_hours
    rationale: delivery_delays_with_limited_fallback
  aggregate:
    rule: approved_max_of_C_I_A
    level: L3
decision:
  status: proposed_for_example_only
  proposed_by: data_steward
  accountable_role: order_data_owner
  review_roles:
    - security
    - privacy
    - delivery_operations
  approved_at: null
evidence:
  catalog_reference: controlled_inventory_record
  data_flow_reference: approved_data_map
  assumptions:
    - record_count_to_confirm
    - number_of_recipients_to_confirm
controls_to_validate:
  - least_privilege_by_role_and_record
  - outbound_field_allowlist
  - masking_for_support_view
  - no_sensitive_payload_in_logs
  - backup_access_and_restore_test
  - approved_retention_and_deletion
review_triggers:
  - new_personal_data_field
  - large_growth_in_record_count
  - new_data_recipient
  - export_scope_expansion
  - change_in_business_dependency
  - retention_or_location_change
~~~

Here **status: proposed_for_example_only** intentionally shows an unapproved exercise. In live governance, never mark approved merely because YAML exists. Governance tooling must verify proper approver authority, approval date, rubric version, and resolved key assumptions.

### 18.1. Metadata needed to compare decisions

A decision record should include:

- Asset ID and version.
- Concrete scope: field, record, dataset, or service.
- Rubric and version used.
- Scenarios, levels, and separate rationales for C/I/A.
- Consequence groups, scale, and key assumptions.
- Proposer, consulted parties, and authorized approver.
- Links to inventory, data map, retention, and controls.
- Effective date, review date, or reassessment triggers.
- Status: provisional, approved, superseded, or needs reassessment.

Avoid putting live personal data, tokens, or secrets directly into records merely to illustrate impact.

## 19. Pseudocode supporting decision consistency

Internal tooling can suggest tiers against a rubric, yet should not replace specialist contextual judgment or approval authority.

~~~text
function proposeImpactDecision(asset, context, rubric):
    assert asset.id is not empty
    assert context.scope is documented

    evidence = collectApprovedMetadata(asset, context)
    uncertainty = identifyUnknowns(evidence)

    scenarios = {
        C: describeUnauthorizedDisclosure(asset, context, evidence),
        I: describeUnauthorizedModification(asset, context, evidence),
        A: describeUnavailability(asset, context, evidence)
    }

    levels = {}
    rationales = {}

    for dimension in [C, I, A]:
        consequences = evaluateConsequences(scenarios[dimension], evidence)
        levels[dimension] = rubric.matchAnchoredLevel(consequences)
        rationales[dimension] = citeEvidenceAndAssumptions(consequences)

    aggregate = rubric.applyApprovedAggregation(levels)

    return {
        status: "proposed",
        levels: levels,
        aggregate: aggregate,
        reasons: rationales,
        unknowns: uncertainty,
        requiredReview: chooseReviewRoles(asset, context)
    }
~~~

Real workflows must handle disagreements, missing data, changes mid-review, metadata read permissions, evidence storage, and separating provisional from official labels. When key scenarios are missing, systems should prompt for completion rather than defaulting to Low.

### 19.1. Validation is more than schema syntax

A schema-valid YAML file does not prove the conclusion right. Verify:

- Is the rubric version currently in effect?
- Does the asset/field scope match live systems?
- Are there uninventoried copies?
- Do C/I/A scenarios reflect real business outcomes?
- Does an L3 rationale weigh against L2 and L4 thresholds?
- Does the aggregate tier follow official rules?
- Does the approver hold proper authority?
- Are technical policies actually deployed and tested?

## 20. Calibration across teams

A classification program fails when each team defines High by intuition. To achieve consistent decisions:

**Shared rubric.** Consequence descriptions must mean the same thing across teams; if scales vary by business unit, document scope and calibration.

**Anchor examples.** Maintain approved cases across domains: transactions, personal profiles, public reports, tokens, backups, and ops data, documenting why each tier was chosen.

**Horizontal reviews.** For high-impact or uncertain decisions, review across security and business teams. Catch similar scenarios scored differently due to reviewer turnover.

**Measure drift.** After incidents, schema shifts, or reassessments, check whether earlier impact ratings missed scenarios. Feed lessons into rubric updates rather than retroactively altering history arbitrarily.

**Versioning.** When rubrics change, track which version governed older decisions and which assets need reassessment.

### 20.1. Governance metrics

| Metric | Purpose |
|---|---|
| Share of assets with approved C/I/A and rationale | Spot unexplained blanket labels |
| Overdue pending decision records | Spot assets lacking evidence or sign-off |
| Share of scenarios backed by evidence sources | Reduce gut-feel ratings |
| Share of schema/flow changes triggering reviews | Keep decisions aligned with reality |
| Open control exceptions grouped by impact level | Prioritize remediation by consequence |
| Share of APIs/backups/logs/tests enforcing handling policies | Verify transition from paper decision to operations |
| Variance across teams on benchmark anchor cases | Calibrate rubrics and training |
| Incidents revealing assessment blind spots | Update scenarios and criteria |

Never adopt “fewer High assets is better” as a KPI; that incentivizes **under-rating to make dashboards look clean**. Quality lies in accurately describing consequences and enforcing matching controls.

## 21. Anti-patterns to avoid

| Anti-pattern | Why it fails | Better approach |
|---|---|---|
| Anything with personal data gets L4 across all C/I/A | Fails to evaluate each property's specific consequences | Assess content, scale, purpose, and separate scenarios |
| Lowering impact because encryption exists | Confuses a control with consequences if that control fails | Score impact by content/scenario; assess risk separately |
| Choosing impact by likelihood of attack | Confuses impact with likelihood | Separate both assessments; combine in risk assessment |
| Averaging C/I/A scores | Can erase a critical consequence dimension | Apply approved rollup rule and preserve vector |
| Assessing one record and applying it to the whole DB | Ignores accumulated scale and linkability | Scope each dataset/export/backup individually |
| Public data implies Public write rights | Ignores integrity | Separate read and write permissions |
| Auto-downgrading after hashing/masking | May stay identifiable or leave raw sources intact | Assess linkability and real outputs |
| High label always purges after 30 days | Confuses impact with retention | Base retention on purpose and obligations |
| Low label stays forever | Ignores purpose limits and hygiene | Enforce lifecycle policies for all data |
| Copying to test and labeling Internal | Switching environments never lowers consequences | Prefer synthetic data; keep commensurate controls |
| Protecting only the primary DB | Misses logs, exports, caches, backups | Inherit/assess impact for every copy |
| One team unilaterally labels every domain | Lacks business or obligation context | Use RACI, cross-reviews, escalation |
| Downgrading labels when implementation lags | Masks control gaps | Log exceptions, compensating controls, remediation plans |
| Having a catalog tag means work is done | Lacks IAM/API/retention operational evidence | Test and reconcile live configurations |

## 22. Case-study exercises

### Exercise 1 — Public price list

A platform publishes product prices openly. If outsiders download the price list, no new info is exposed. If they alter prices, orders can be misbilled.

**Task:** Assess relative C/I/A and the two most critical permission types.

**Hint:** C can be low since data is public, while I can be high due to billing impact; A depends on when customers and systems must access prices. Protect write permissions, version control, reconciliation, and publish authentication; never infer broad write rights from Public read.

### Exercise 2 — One phone number vs. historical warehouse

Support rates a standalone phone number as moderate C. Analytics applies that rating to a warehouse holding millions of profiles, addresses, and purchase histories.

**Task:** Identify the flaw and missing information.

**Hint:** Wrong assessment scope; must factor headcount, combined fields, history depth, exportability, and mapping tables. Create a separate decision record for the accumulated dataset instead of letting one field rating cover the warehouse.

### Exercise 3 — Encrypted token

An integration token can edit all shipping labels. Engineering rates C low because the token sits in a secret manager and transit uses TLS.

**Task:** Is the conclusion sound?

**Hint:** No. Secret managers/TLS reduce risk, not consequences if the token leaks. Evaluate scope, capabilities, reachable record volume, expiry, and revocability; assign appropriate C/I and handling rules.

### Exercise 4 — Small-group report

A dashboard aggregates counts of a health condition by location; some groups contain just one person.

**Task:** Can C drop to L1 automatically because names are omitted?

**Hint:** No. Check reverse-inference potential, auxiliary data joins, recipients, and group granularity. Consider merging cells, suppressing small cells, or changing publication methods; reassess transformed outputs.

### Exercise 5 — Production backup in test

A team clones an entire database into test and tags it Internal because it is “non-production.”

**Task:** Where does this go wrong?

**Hint:** Sensitivity does not vanish across environments. Assess backups/tests by real data contents, inventory copies, limit access and lifetimes; prefer synthetic data whenever sufficient for testing.

### Exercise 6 — Retention conflicting with impact

A reconciliation record contains personal data with high C; the app team wants to delete everything immediately due to the High label, yet part of the vouchers carries verified retention obligations.

**Task:** Design a suitable lifecycle.

**Hint:** Split field groups by purpose, delete unneeded fields early, keep only needed vouchers in restricted archives protected commensurate with impact. Never treat a High label as a retention day count.

### Exercise 7 — Security vs. owner disagreement

Data owner proposes Low due to few viewers. Security proposes High because the same asset exports weekly to a partner and joins with personal info.

**Task:** What should the decision workflow do?

**Hint:** Clarify real scope and scenarios, inspect export paths, recipients, linkability, and scale. Record evidence/assumptions, apply cautious interim protections, and escalate per authority; never average the two proposals.

### Exercise 8 — Short-window operational dependency

Distribution schedule data can be rebuilt, yet an app needs continuous access during delivery windows. One team argues A is always Low because backups exist.

**Task:** What must be checked?

**Hint:** Can backups restore fast enough, is downtime tolerable, and do dependent systems have fallbacks? Score A by consequences of unavailability, not merely backup existence.

## 23. Impact level decision checklist

Before approving an impact level, verify:

- [ ] Asset, version, environment, and exact scope identified.
- [ ] Appropriate Data Owner, steward, custodian, and consulted parties engaged.
- [ ] Data contents and linkability described without putting real sensitive values in the sheet.
- [ ] Purposes and using workflows documented.
- [ ] Scale, history depth, affected subjects, and storage/copy locations assessed.
- [ ] **Separate** C, I, and A loss scenarios documented.
- [ ] Consequences to people, ops, obligations, finances, reputation, and safety described where relevant.
- [ ] Rubric compared with clear rationale for each dimension's tier.
- [ ] Evidence, assumptions, and uncertainties recorded.
- [ ] Aggregate label follows organizationally approved rules.
- [ ] Accumulated datasets, exports, derived data, logs, and backups considered.
- [ ] Read/write permissions, sharing scope, and recipients examined.
- [ ] Encryption, masking, or existing controls not used to artificially lower consequences.
- [ ] Impact level not used to infer retention durations or legal obligations independently.
- [ ] Proper authority approval, disagreement handling, and clear status recorded.
- [ ] Decision mapped to IAM, APIs, masking, minimization, retention, deletion, and technical checks.
- [ ] Review schedule and triggers set for added fields, joins, scale, system, or recipient changes.
- [ ] Implementation evidence exists rather than merely catalog tags.

---

**Key takeaway:** An **impact level decision** is a **well-founded determination of potential consequences when losing C, I, or A** for a defined asset and context. Evaluate each dimension, describe consequences, benchmark against a rubric, record assumptions, approve via proper authority, and preserve the C/I/A vector. Governance value materializes only when translated into collection, sharing, masking, retention, deletion, and copy/log/test controls—and revisited whenever data or purposes change.
