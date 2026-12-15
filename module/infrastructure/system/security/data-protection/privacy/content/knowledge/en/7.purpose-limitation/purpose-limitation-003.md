# Distinguishing primary and secondary purposes

> **Chapter:** Purpose Limitation  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Identifying the primary purpose of a personal data processing activity, distinguishing it from secondary or further-processing purposes, assessing data reuse conditions, and translating the purpose limitation principle into verifiable product, technical, and governance decisions.

An online store asks customers for their address to deliver an order. Later, the marketing team wants to use this address to segment customers by neighborhood and send location-based ads. The data has not changed; the system may have no security bug either. Yet **the reason for using the data has changed**: from order fulfillment to advertising. The fact that a customer provided an address for the first activity does not automatically permit any second activity.

That is the issue of the **purpose limitation principle**: determining for which purposes personal data is collected and processed, while controlling every proposal to reuse, combine, or share it for another purpose. To apply it properly, one must distinguish **primary purpose**, **secondary purpose**, **processing operations supporting a primary purpose**, and **new purposes arising after collection**.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this distinction governs the entire data lifecycle: specifying purpose before collection, minimizing data fields, transparent notice, Privacy by Design engineering, controlling sharing, retention and deletion, supporting data subject rights, and privacy impact assessment.

> **Scope limitation:** "Primary purpose" and "secondary purpose" in this lesson are **business and design analysis labels** to identify ways data is used. They are not uniform legal categories across all legal systems. Whether processing is permitted depends on the specific purpose, legal basis, notice requirements, further-processing rules, data categories, individual rights, and applicable law in the real context.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the **purpose limitation** principle and distinguish it from **data minimization**, **storage limitation**, and **data security**.
2. Identify primary and secondary purposes across product, business, and infrastructure flows, without relying solely on data field names.
3. Distinguish a technical task supporting a specified purpose from an **independent processing purpose**.
4. Detect instances of **further processing**, data reuse, linking multiple sources, or sharing to new recipients.
5. Conduct a preliminary assessment of relatedness and suitability of a new purpose; know when legal review, notices, choices, or a PIA/DPIA is needed.
6. Design a map of purpose – data – systems – recipients – retention periods, and practical Privacy by Design measures in source code, access permissions, and approval workflows.

## 2. Starting from the purpose limitation principle

### 2.1. Purpose is the reason for processing, not a technical operation

**Processing purpose** answers the question **"Why does the organization need to process this personal data?"**. For example:

- Verify logins and protect accounts.
- Deliver orders to the right recipient.
- Generate invoices for completed transactions.
- Detect fraudulent requests or system abuse.
- Count how often a feature is used to improve operations.
- Personalize recommendations or deliver behavioral advertising.

Meanwhile, **collecting, storing, sending via API, matching, hashing, labeling, exporting reports, or deleting** are **processing operations**. The same operation can serve many different purposes. For example, analyzing order history to detect fraud differs from analyzing the same history to build advertising profiles.

Do not record purposes as "store in database," "use API," "move to cloud," or "run AI." Those descriptions refer to **means**. Nor should you use overly broad phrases like "enhance quality," "serve business," or "improve experience" without stating outcomes and processing scope specific enough for affected individuals to understand.

### 2.2. Substance of purpose limitation

In many data protection frameworks, purposes must be explicitly specified, appropriate, and communicated as required before or at the time of relevant processing. Further use for other purposes must be examined separately under applicable rules.

One way to operationalize this principle involves four questions:

1. **Which purpose has been specified?** Is there a sufficiently concrete description of the activity and desired outcome?
2. **Which data is genuinely needed?** Does each field serve that purpose, and are there less intrusive options?
3. **How have relevant individuals been informed?** Do actual purposes and recipients align with notices and corresponding choices?
4. **Is there reuse or expansion?** When a new purpose arises, does the organization evaluate, determine the legal basis, controls, and appropriate conditions before deploying?

**Practical rule:** The fact that data already exists and is easy to access is **not** proof that every further-use purpose is appropriate.

### 2.3. Distinguishing from related principles

| Principle | Key question | Example when processing delivery address |
| --- | --- | --- |
| **Purpose limitation** | What is data used for; does it align with the specified purpose? | Used for delivery; using it further for ad segmentation is another purpose requiring assessment |
| **Data minimization** | How much data needs to be collected or sent to achieve the purpose? | Delivery needs an appropriate address and contact; not full search history |
| **Transparency** | What do relevant individuals know about how data is processed and recipients? | Clear notice on delivery, shipping partners, and other activities as required |
| **Storage limitation** | How long is data kept for that purpose? | Retention schedules for order records, export files, and logs; handle appropriately once purpose ends |
| **Security** | Who can access, alter, or expose the data? | Order-scoped authorization, securing connections and files sent to partners |
| **Accountability** | How are decisions and execution proven? | Purpose map, approval owners, testing, and change records |

A system can encrypt data very well yet still violate purpose limitation by reusing information inappropriately. Conversely, a properly described purpose does not replace security and deletion obligations.

## 3. What is a primary purpose?

A **primary purpose**, in this lesson's analytical approach, is the **direct, specific** business outcome for which data is collected and used—typically tied to the service, transaction, or relationship in which the individual participates.

Examples:

- A buyer enters an address so the store can **deliver the order**.
- A user creates an account so the service can **authenticate and manage access**.
- A candidate submits a resume so the company can **evaluate them for a job opening**.
- A patient provides symptoms so a healthcare facility can **conduct appropriate examination, consultation, or treatment**.

These are illustrative examples; specific purposes, party roles, and legal bases must still be determined per actual case.

### 3.1. Criteria for identifying a primary purpose

Examine concurrently:

1. **Initial relationship:** Which service is the individual using or which process are they participating in?
2. **Direct outcome:** Without processing this data group, can the announced task be accomplished?
3. **Necessity:** Are the data fields and level of detail proportionate to that task?
4. **Information at collection:** Which specific purpose did the organization explain?
5. **Controller decisions:** Who establishes the purpose, scope, and manner of data use in the activity?

One product may have **multiple independent primary purposes**, such as a banking service processing information for opening accounts, managing transactions, and fulfilling certain legal obligations. There is no need to force every activity into a "single company-wide primary purpose."

### 3.2. Primary purpose does not mean executing any arbitrary operation

To deliver goods, a store may need to:

- Confirm the order, look up the address, generate a shipping label.
- Send necessary fields to the shipping carrier.
- Record delivery status and handle support requests.
- Maintain certain transaction records under appropriate obligations.

These operations may **directly serve** one or more specified purposes. They do not necessarily constitute an independent secondary purpose just because they are executed by different software or performed by a vendor.

However, labeling a task "delivery support" does not automatically permit sending all data to every recipient. One must still check **necessary scope**, sharing conditions, rights, and retention periods.

## 4. What is a secondary purpose?

A **secondary purpose** is a practical term for a purpose distinct from the core purpose in a given journey or dataset under review. That purpose may be anticipated from the outset or proposed after data has already been collected.

For example, with order data:

- **Primary purpose in the purchase journey:** Process order and deliver goods.
- **Secondary purpose specified from the start:** Analyze checkout flow effectiveness or send promotional offers under appropriate methods and conditions.
- **New purpose proposed later:** Use purchase history and location to train a preference-prediction model for another product.

The adjective **"secondary" does not mean harmless, unimportant, devoid of individual rights, or automatically permitted**. Nor can one deduce that every secondary purpose is optional, or that every primary purpose must rely on the same legal basis. Legal or security obligations may arise from related activities, yet must be evaluated under applicable rules.

### 4.1. Secondary purposes planned upfront vs. new purposes arising later

Two situations must be distinguished:

**A. Multiple purposes planned from the start.** When designing the app, the product team knows it needs to process transactions, analyze performance, and run a loyalty program. Each purpose can be specified concretely, tied to its data group, processing conditions, and separate choices if needed.

**B. Further processing for a new purpose.** After a year of operation, a team wants to use collected data to analyze behavior on another service, share with a new partner, or train a model. This is a signal requiring **purpose-change evaluation**, even without collecting additional data from users.

Labeling both situations "secondary purpose" without distinguishing timing loses critical information: **what individuals knew at collection and whether the new purpose was vetted prior to reuse**.

### 4.2. Supporting tasks vs. independent purposes

Consider four activities after a customer places an order:

| Activity | Role in order context | Rationale |
| --- | --- | --- |
| Passing minimal address to shipping partner | Usually directly serves the delivery purpose | Needed to complete the specified service, though recipient and data must still be checked |
| Storing error logs to maintain and protect the system | May be a separate operational or security purpose linked to the main service | Must specify appropriate purpose and basis, limit log content and retention |
| Tallying total daily orders without keeping personal identifiers | Operational measurement supporting operations; evaluate extent data still relates to individuals | Can minimize personal data via aggregation if needs are met |
| Sharing purchase history for an ad partner to build customer profiles | Independent marketing purpose or new purpose | Not a technical requirement for delivery; requires separate assessment |

There is no single criterion like "runs in background," "internal only," or "unpaid" to distinguish purposes. One must identify the **actual outcome the activity aims for**.

## 5. Comparing primary and secondary purposes across dimensions

| Analytical dimension | Primary purpose in a journey | Secondary purpose or further processing |
| --- | --- | --- |
| **Origin** | Tied to a specified service/transaction/relationship | Another activity planned from the start or proposed later |
| **Desired outcome** | Complete direct, concrete task | Measure, improve, market, research, classify, or other objective |
| **Necessity** | Evaluate each field against the direct task | Must prove separate necessity; cannot borrow primary purpose's necessity |
| **Individual expectations** | Usually more clearly tied to the action they are taking | May be less obvious; must check provided info and context |
| **Transparency** | Must inform per applicable obligations | Must verify notices/choices accurately cover the other purpose |
| **Legal basis** | Determined per activity and relevant law | Does not automatically inherit basis established for another purpose |
| **Data used** | Fields serving the main task | May require a narrower dataset, aggregate data, or separate stream |
| **Recipients** | Parties needed to complete the task | May involve new recipients; must evaluate roles and sharing conditions |
| **Retention** | Aligns with the task and related obligations | Does not automatically extend to primary purpose's retention limit |
| **Individual rights** | Has support workflow per regulations | Must reflect rights, choices, and exceptions applicable to the respective purpose |

**Do not use this table as an automated legal classification chart.** For example, an anti-fraud program may be a necessary activity to protect the service or fulfill a specific obligation, even if users do not call it a primary feature. Processing must still have its purpose specified and its basis, scope, and retention properly assessed.

## 6. Evaluating further use of data for another purpose

When a team wants to reuse collected data, the accountable person must determine whether that falls within the already described purpose or constitutes **further processing**. If it is further processing, check whether legal requirements allow relying on compatibility with the original purpose, or require another legal basis, supplemental information, or distinct conditions.

No single test applies across every jurisdiction. However, the question model below helps prepare documentation and flag situations needing specialist review.

### 6.1. Factors to examine

1. **Link between the two purposes:** Is the new purpose close to the original task, or does it shift to an entirely different activity?
2. **Collection context:** What was the individual doing; what were they informed of; is there an imbalance of power or clear expectations?
3. **Nature of the data:** Are there direct identifiers, detailed locations, sensitive histories, children's data, or inferred data?
4. **Consequences for individuals:** Could it lead to tracking, profiling, adverse decisions, loss of control over information, unexpected marketing, or security risks?
5. **Safeguards:** Can identifiable data be replaced by aggregates, purposes separated, access restricted, retention shortened, or pseudonymized with controlled mapping?
6. **Specific processing conditions:** What do laws, industry rules, contracts, and published notices require; who holds authority to conclude and approve?

Points 1–5 form a **risk and compatibility assessment framework**; they do not by themselves prove an activity is lawful. Point 6 must be handled under applicable rules; in some cases, concluding "compatible purpose" alone is insufficient or not the appropriate legal test.

### 6.2. Reference matrix

| Proposed processing of order data | Purpose-relatedness indicator | Review direction |
| --- | --- | --- |
| Looking up status to answer customer about a recent order | Directly related to order fulfillment and support | Check data scope, access rights, notices, and workflow retention |
| Aggregating daily order counts to schedule warehouse staff | Business link; may not need identification | Prefer aggregate counts; avoid copying individual records if unneeded |
| Using purchase history to recommend products in the same app | Personalization purpose differs from order delivery | Specifically assess profiling, transparency, basis, choices, impact, and retention |
| Sharing email lists with another advertiser | Different recipient and marketing purpose | Separately evaluate sharing conditions, legal basis, and related info/choices |
| Training a shared model from customer support transcripts | New model-building purpose; data may contain sensitive info | Evaluate data sources, de-identification options, rights, and PIA/DPIA when needed |
| Accessing records to investigate fraud with concrete signals | May serve security and transaction protection | Specify purpose, necessary scope, permissions, evidence, and applicable duties; do not equate with marketing |

**A conditional conclusion** is more useful than a generic "allowed/not allowed" label: record the proposed purpose, data and recipients, measures to complete, approval owner, and questions lacking sufficient evidence.

### 6.3. Decision workflow

~~~mermaid
flowchart TD
    A[Proposal to use personal data] --> B[Identify recorded purpose of data]
    B --> C{Proposal within specified purpose?}
    C -- Yes --> D[Check necessity, permissions, notices, and retention]
    C -- No or unclear --> E[Record further-processing purpose]
    E --> F[Assess link, context, data types, and impact]
    F --> G[Assess legal conditions, transparency, and choice]
    G --> H{Can applicable conditions be met?}
    H -- No --> X[Stop or redesign processing]
    H -- Yes --> I[Minimize data, limit recipients and duration]
    D --> J[Approve and test controls]
    I --> J
    J --> K[Update purpose map and monitor post-deployment]
~~~

If signals of high-risk data processing appear, an impact assessment or specialist review must be performed per regulations before deciding to deploy. The model above is a design tool and **does not replace legal basis or mandatory legal procedures**.

## 7. End-to-end example: e-commerce application

Suppose an app collects recipient name, phone number, address, email, purchased item list, transaction timestamp, and product-view events. If the organization describes this generically as "customer data serving business," nearly any activity could be rationalized under a vague phrase.

### 7.1. Mapping purposes and data

| Purpose | Purpose type in example | Data likely needed | Should not be assumed needed |
| --- | --- | --- | --- |
| Authenticate and maintain account | Direct account purpose | Login identifier, credentials, and appropriate session state | Detailed location history |
| Process payment and orders | Direct transaction purpose | Order ID, items, amount, necessary transaction-processing info | Entire product-browsing history |
| Delivery | Direct order-delivery purpose | Recipient name, contact, address, order reference | Loyalty points, birth date, search queries |
| Customer support for an order | Activity directly tied to transaction/support | Order ID, status, and info needed to resolve request | Full long-term behavioral profile |
| Measure daily checkout completion rate | Operational measurement purpose | Likely only daily counts and statuses | Email, phone number, precise location |
| Personalize recommendations | Independent secondary purpose in purchase journey | Defined, controlled preference signals | Automatically joining all unrelated data sources |
| Area-based advertising | Ad purpose distinct from delivery | Evaluate whether broad area and appropriate choice can be used | Defaulting to exact delivery address |
| Fraud detection | Transaction/system protection purpose requiring separate review | Signals sufficient for risk evaluation within appropriate scope | Keeping everyone's actions indefinitely |

The data list represents **needs-analysis suggestions**, not a claim that those fields are always permitted for collection or that a specific legal basis always applies.

### 7.2. One dataset, multiple purposes and recipients

~~~mermaid
flowchart TD
    A[Customer places order] --> B[Order information]
    B --> C[Transaction processing]
    B --> D[Delivery]
    B --> E[Customer support]
    B -. Proposed reuse .-> F[Personalization]
    B -. Proposed reuse .-> G[Advertising]
    C --> H[Payment provider if needed]
    D --> I[Shipping partner]
    F --> J[Assess purpose and data boundaries]
    G --> J
    J --> K{Meets relevant processing conditions?}
    K -- Yes --> L[Design separate flow and controls]
    K -- No --> M[Do not deploy reuse flow]
~~~

Dashed arrows are **proposals**, not data already sent or permitted to be sent. The data map must distinguish actual flows, planned flows, and unapproved flows; every new recipient must be evaluated per specific activity.

### 7.3. Do not let secondary purposes swallow primary purposes

Users should not have to provide extra data to perform a basic feature merely because the marketing team wants to collect it for another purpose, unless appropriate conditions and legal basis apply in that specific context.

For example, an app finding nearby pickup points can support manual area entry. Requesting continuous precise location permission to serve marketing campaigns requires different evaluation from one-time approximate location to display suitable pickup points.

When a secondary purpose requires additional data, design a **separate information and choice flow** if required by law and context, rather than hiding it inside the transaction step.

## 8. Processing purposes evolve over time

### 8.1. Three forms of change to watch for

**Purpose expansion:** Shifting from "visit statistics" to "building personal profiles for ads"; from "customer support" to "training language models with conversations."

**Data scope expansion:** The named purpose stays unchanged, but precise location, date of birth, sensitive attributes, or data from other systems are added. Purpose and necessity must be re-evaluated.

**Recipient expansion:** Data continues serving the original outcome, yet is sent to a new vendor, affiliate, or additional SDKs. Roles, sharing conditions, transparency, and appropriate controls must be re-evaluated.

Changing a single SDK config line or adding one field to a shared event can send data to many systems. Therefore, **technical change management** must be tied to **purpose review**.

### 8.2. Commonly misjudged cases

- **"Data is only used internally."** Internal departments can introduce new purposes and new viewers; processing within the same legal entity does not automatically make an activity appropriate.
- **"Data is pseudonymized."** Stable IDs or lookup tables can still link back to individuals; purpose and access rights still need control.
- **"Partner only receives via API."** The protocol does not explain what purpose the recipient uses the data for or how long they retain it.
- **"It's research, so it's automatically allowed."** Some legal frameworks have specific rules for research or statistical purposes, yet scope and safeguards must be determined under applicable law; do not use the "research" label to legitimize arbitrary reuse.
- **"User agreed to use the service."** Agreeing to terms of service does not automatically equal valid consent for every data processing purpose.
- **"It's just product improvement."** Distinguish aggregate performance measurement from tracking individual behavior or training models on sensitive content.

### 8.3. Purpose-change request workflow

1. Business owner describes the **new purpose and desired outcome**.
2. Data owner / privacy contact identifies **data, sources, subject groups, linkages, and recipients**.
3. Relevant teams examine **necessity, lower-data options, processing basis and conditions, notices, and rights**.
4. Identify **risks to individuals** and impact assessment requirements where appropriate.
5. Build **flow separation, authorization, retention, deletion, testing, and monitoring mechanisms**.
6. Deploy only after completing the **applicable approval workflow**; archive conclusion evidence and update the data map.

If facts about sources or disclosed purposes are lacking, record status **unverified**; do not assume data can be reused until necessary issues are resolved.

## 9. Transparency, choice, and legal basis per purpose

**Primary/secondary status does not predetermine legal basis.** Each activity must be evaluated under applicable law. For instance, some activities are necessary for a transaction, some tie to legal obligations, and some may depend on consent or another basis; corresponding conditions and rights are not identical everywhere.

### 9.1. Transparency must be sufficiently specific

Instead of writing only:

> "We use data to provide services and improve experience."

Depending on the journey and rules, a more useful presentation distinguishes:

- Information needed to **confirm and deliver orders**.
- Information used for **customer support and transaction protection**.
- Events used to **measure feature stability and effectiveness**.
- Data used to **personalize recommendations or ads**, if any and under appropriate conditions.
- **Recipient categories and retention periods**, along with channels for individuals to exercise rights under applicable law.

Do not announce non-existent purposes merely to "cover every possibility." New purposes should be assessed and updated when actually proposed.

### 9.2. Design appropriately scoped choices

When an activity requires consent or a specific choice, the system must bind the choice to the **exact purpose, scope, and data flow**. An advertising toggle should not automatically disable order confirmation notices if the two activities have different processing conditions.

Similarly, withdrawing consent where applicable must affect relevant pipelines, SDKs, background jobs, partners, and copies per corresponding obligations. Changing a UI state without stopping the processing flow is insufficient.

### 9.3. Avoid misleading designs

Do not bundle distinct purposes into one description such that users do not know what they are choosing. Do not make opt-out choices confusing or technically ineffective in cases where a right of choice is required. Design choices and notice mechanisms should rely on law, service characteristics, and user groups.

## 10. Purpose limitation across the entire data lifecycle

| Stage | How purpose limitation is enforced | Evidence needed |
| --- | --- | --- |
| **Needs definition** | Describe business outcome; separate primary and independent purposes | Purpose register with owner and processing conditions |
| **Collection design** | Map each field to purpose; check for less intrusive alternatives | Field–purpose mapping table, review results |
| **Notice** | Explain purposes and related activities per regulations | Notice copy, UI journey, change log |
| **Transmission and ingestion** | Transfer only necessary fields to permitted recipients | Data contracts, allowlists, API auth, payload tests |
| **Storage and access** | Limit read permissions and linkability by task/purpose | Permission matrix, data partitioning, audits |
| **Analysis and inference** | Review model purpose, input data, and inferred results | Model/data lineage description, risk and rights review |
| **Sharing** | Purpose, role, and scope of each recipient must be clarified | Flow map, contractual terms, vendor list |
| **Retention** | Each purpose has an appropriate retention period or criterion | Retention schedule by data type and purpose |
| **Deletion and termination** | When purpose ends or valid request arrives, check all copies | Deletion procedure, backup/queue/log handling, confirmation |
| **Change** | Assess proposed new purposes prior to deployment | Change tickets, PIA/DPIA if needed, approvals |

### 10.1. Different purposes can have different retention periods

A transaction may require retaining certain records under specific obligations, whereas technical logs for investigation have their own duration and events for performance measurement only need short-lived or aggregate retention. Do not extend all behavioral data simply because part of a transaction record must be kept longer.

For example: when the recommendation purpose ends or a user exercises a relevant right, data for that purpose along with copies, inferred results, and recipients must be evaluated. Other records with independent retention obligations must be examined under applicable conditions and exceptions; do not blindly delete everything and lose mandatory records.

### 10.2. Data subject rights by purpose

Depending on law, individuals may have rights to be informed, access, rectify, erase, restrict or object to processing, withdraw consent where applicable, and other rights. Systems must be able to:

1. Look up which **processing purposes** an individual is associated with.
2. Identify **recipients and copies** related to each purpose.
3. Distinguish activities that must stop or delete from activities permitted to continue under applicable obligations/conditions.
4. Execute changes across pipelines, analytics systems, providers, and sync jobs.
5. Record execution evidence with the minimal necessary data.

If only a generic flag like "allow data usage" is stored without knowing which flows it governs, proving that user choices are enforced within proper scope is very difficult.

## 11. Privacy by Design: turning purpose into technical controls

### 11.1. Purpose-based data contracts

One implementation approach is defining event types, allowed fields, receiving systems, and retention limits **per purpose**, rather than creating a "user profile" event carrying every field to many parties.

Illustrative data flow description example:

~~~yaml
flow_id: "order-to-shipping"
purpose_id: "order_delivery"
purpose_description: "Thực hiện giao đơn đã được đặt"
purpose_role: "primary_for_checkout_journey"
source: "order-service"
destination: "approved-shipping-provider"
allowed_fields:
  - "orderReference"
  - "recipientName"
  - "recipientPhone"
  - "deliveryAddress"
excluded_fields:
  - "birthDate"
  - "loyaltyScore"
  - "browsingHistory"
recipient_role: "Cần đánh giá theo hoạt động và hợp đồng thực tế"
retention: "Theo lịch lưu đã được phê duyệt cho từng bên"
review_triggers:
  - "Thêm trường"
  - "Đổi mục đích"
  - "Đổi đối tác hoặc nơi xử lý"
  - "Thay thời hạn lưu"
~~~

This is illustrative data for flow governance, **not a legal schema or a configuration that automatically guarantees compliance**. Controls take effect only when technical systems accurately enforce field allowlists, permissions, and change-management mechanisms.

### 11.2. Separating measurement events from operational data

Suppose engineering needs to count completed checkouts per day. The metric payload might contain only event type, report day, and platform:

~~~ts
type CheckoutEventName = "checkout_completed" | "checkout_failed";
type Platform = "web" | "mobile";

type DailyCheckoutMetric = {
  eventName: CheckoutEventName;
  reportDay: string; // YYYY-MM-DD per reporting convention
  platform: Platform;
};

function toDailyMetric(
  eventName: CheckoutEventName,
  reportDay: string,
  platform: Platform
): DailyCheckoutMetric {
  return { eventName, reportDay, platform };
}

// This dataset does not need email, delivery address,
// user ID, session token, or full purchase history.
// Also check automatic metadata from SDKs, gateways, and logs.
~~~

This exemplifies **payload data minimization**. Receiving systems might still observe IP, detailed timestamps, headers, or auto-attached IDs; if only counts are needed, server-side aggregation can store daily totals. Omitting User ID in the TypeScript structure alone does not prove the entire pipeline avoids processing personal data.

### 11.3. Authorization by purpose and context

Instead of granting every team query access to the full profile store, one can:

- Separate operational tables from analytics tables; authorize by role and activity.
- Expose only a **view containing necessary fields** for each workgroup.
- Restrict the ability to join direct identifiers with behavioral data.
- Control service accounts, event subscription rights, and SDK scope.
- Set retention limits and deletion workflows per dataset or flow used for different purposes.
- Audit key actions within necessary bounds and protect the audit logs themselves.

A dashboard showing only aggregate fields while the platform sends full raw profiles to a vendor can still create risk. Controls must cover **data actually transmitted and stored**, not just what the user interface displays.

### 11.4. Review gate before reusing data

Proposals for new purposes should have a checkpoint in the product or system change process. Minimum information fields include:

| Field | Content |
| --- | --- |
| Current purpose | Specified description, purpose ID, and related notice |
| Proposed purpose | New outcome, affected user groups, and decisions changing |
| Data and sources | Fields used, identifiers, inferred info, and origin |
| Linking/transformation | Does it join other sources, build profiles, or make predictions? |
| Roles and recipients | Controller, processor, partners, and downstream processors |
| Processing conditions | Basis, transparency, choice, and regulatory limits |
| Less intrusive options | Aggregation, reduced granularity, local processing, short retention |
| Risks and safeguards | Risks to individuals, controls, PIA/DPIA when needed |
| Approval and verification | Accountable person, decision, tests, and review milestone |

Once approved, update the data map so everyone knows **where and from when the new purpose takes effect**.

## 12. Party roles and sharing for secondary purposes

A controller typically determines the purposes and essential means of a processing activity; a processor typically processes on behalf of the controller under instructions within a defined scope. An organization may hold different roles across different activities, depending on law and actual behavior.

Therefore, when data goes to a third party, ask:

- Is the recipient solely executing tasks under instructions for the specified purpose, or **independently using data for its own purposes**?
- Is any data used to improve their own product, train models, or build multi-customer profiles?
- Do contracts, notices, and legal bases accurately cover actual operations?
- Are there subprocessors or other forwarding paths, and what are these parties permitted to do?
- Can individual rights and data deletion be executed at the recipient when needed?

For example, a customer support platform receives conversation content so staff can answer requests. If the provider wants to use all content to train an AI product across multiple customers, that is a **proposal for additional use with a purpose needing separate review**. The phrase "improve services" in a generic contract does not resolve differences in data source, roles, transparency, and processing conditions.

When a new purpose arises at the recipient, the sending organization must coordinate with owners to determine sharing authority and actual processing; do not rely solely on a "processor" label in the contract.

## 13. When is a privacy impact assessment needed?

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)**, within relevant legal frameworks, helps evaluate necessity, proportionality, potential harm, and safeguards when designing or changing a processing activity.

Signals warranting deeper review include:

1. Shifting from transaction processing to **long-term behavioral tracking** or cross-service tracking.
2. Using location, health, financial, biometric, or other sensitive data for **new profiling**.
3. Combining data from multiple sources with different origins and usage expectations.
4. Generating inferences about personal traits or supporting automated decisions with significant impact.
5. Transferring data across multiple vendors or jurisdictions with differing purposes and roles.
6. Processing data of children or vulnerable groups in a context of significant risk.

An assessment record should describe at least: original purpose, new purpose, data categories, processing flows, affected people, party roles, necessity, less intrusive options, risks, mitigations, residual risk, and decision-maker. Whether a PIA/DPIA is **mandatory** and the corresponding procedures depend on applicable law; there is no single universal automatic trigger list for all organizations.

## 14. Practical scenarios

### Scenario A — Delivery address proposed for advertising

A store collects recipient addresses to deliver orders. Marketing wants to share exact addresses with an ad partner to segment customers by neighborhood and deliver marketing messages.

**Identification:**

- Primary purpose of the address in this journey is delivery.
- Ad segmentation is a different purpose involving a new recipient and location-profiling risk.
- Pre-existing data and an encrypted API connection do not prove reuse is appropriate.

**Handling:** Record the proposal; see if outcomes can be achieved using broad regions or aggregates; evaluate purpose, basis, transparency, choices, sharing conditions, retention, and rights under applicable law. Build the outbound flow only after completing required assessments and controls.

**Lesson:** Needing an address for delivery **does not self-prove** needing an exact address for advertising.

### Scenario B — Using operational logs to evaluate employee performance

A customer support system stores access logs to investigate errors and prevent unauthorized access. Later, management wants to mine detailed logs to score individual employee productivity and rank staff daily.

**Identification:**

- Original logging purpose relates to operations and security.
- Ranking workers by detailed behavior is a new purpose impacting individuals.
- The employment relationship can introduce sensitivities regarding power balance and expectations; data and decision-making must be assessed.

**Handling:** Separate security questions from performance questions; evaluate necessity of individual tracking, lower-data measurement alternatives, notices, legal basis, access rights, retention, risk of false inference, and relevant legal requirements prior to deployment.

**Lesson:** Having access to logs for security **does not mean** every HR management purpose from those logs is appropriate.

### Scenario C — Performance analytics or individual tracking?

A product team wants to improve the checkout page. Option 1 records total error counts by browser type per day. Option 2 permanently stores every click, device, IP, and journey per account to optimize the UI.

**Identification:**

- Under the same description "improve experience," the two approaches differ starkly in **data level, linkability, and retention period**.
- Technical data may be needed to fix bugs, yet that does not justify storing individual-level behavioral history indefinitely.

**Handling:** Specify the exact metric needed, try aggregate data and short durations; if specific session tracking is strictly required, define scope and access rights; inspect SDKs, logs, and notices. Each measurement purpose must have corresponding conditions and safeguards.

**Lesson:** Describing purposes identically **does not make every collection method necessary or proportionate**.

### Scenario D — Using customer support data to train AI

A company stores support conversations to resolve requests and check service quality. The AI team proposes feeding conversations—including names, emails, order IDs, and private information shared voluntarily by customers—into training data for a reply-suggestion model.

**Identification:**

- Model training is a processing activity with its own purpose, access scope, and lifecycle.
- Conversation content may hold sensitive info or third-party data.
- Voluntary submission for support does not automatically authorize any form of reuse.
- Even if names are masked, re-identification and retention within related systems must still be assessed.

**Handling:** Analyze necessity, check whether synthetic conversations or genuinely reduced/anonymized data can be used; identify sources, processing conditions, purpose, recipients, retention, and rights; assess risks/PIA where appropriate; separate pipelines and approval controls prior to training.

**Lesson:** **Customer support** and **model training** purposes must be evaluated explicitly, even when leveraging the same source data.

### Scenario E — Opting out of marketing while an SDK still sends data

An app provides an option not to participate in personalized advertising. The user toggles the option off, yet the SDK still transmits device IDs and product-view history for marketing segmentation.

**Identification:**

- The secondary advertising purpose is controlled by a UI choice, yet technical processing continues.
- There is a risk of failing to enforce the scope of choices or rights under applicable rules.

**Handling:** Trace actual outbound events, inspect choice-management logic, disable or constrain SDK flows as required, identify already-transmitted data and coordinate with recipients under relevant obligations; add tests for states before and after choice changes.

**Lesson:** Purpose controls must be enforced **in actual pipelines**, not just in policy UI screens.

## 15. Pre-release purpose assessment checklist

| Question | Expected evidence |
| --- | --- |
| Are primary purposes clearly documented for each journey and data category? | Purpose register, business descriptions, and owners |
| Are secondary purposes clearly separated, including ones emerging later? | Purpose map and data-reuse proposal records |
| Are purposes specific enough for users to understand? | Notice copy, UI experience |
| Is every field necessary for its corresponding purpose? | Field–purpose matrix, collection minimization options |
| Have applicable processing conditions and legal bases been assessed per purpose? | Review records, approval contacts |
| Do users have appropriate choices and rights channels? | Choice state tests and request handling |
| Are processing flows separated with recipients bounded to the right purpose? | Data contracts, API/SDK payloads, access permissions |
| Is there storage, combination, or inference beyond specified scope? | Data lineage, model and query reviews |
| Are purpose-based retention periods set and copies considered? | Retention schedule and deletion/backup procedures |
| When reusing data, have risks and less intrusive alternatives been assessed? | Assessment records, PIA/DPIA when needed |
| Do providers have their own processing purposes or forwarding paths? | Contracts, recipient map, and verification results |
| Were technical checks performed after purpose or SDK changes? | Traffic, log, and processing-halt flow test results |
| Have new purposes been updated across all governance records? | Data map, notices, retention schedule, and accountable owners |

## 16. Common misunderstandings

**"Secondary purposes always require consent; primary purposes do not."** This is an overgeneralization. Legal basis and processing conditions depend on the specific activity and applicable law, not merely primary/secondary labels.

**"Everything happening after collection is a secondary purpose."** Technical and business operations supporting a specified purpose do not automatically become independent purposes. Ask why the data is being used.

**"Secondary purposes are minor, low-risk things."** A secondary activity like location tracking or building ad profiles can have greater impact than the initial transaction processing.

**"Writing 'improve services' covers all analytics or AI."** Overly broad descriptions may fail to help individuals understand how data is used and do not replace assessing a new purpose.

**"Internal use is neither sharing nor further processing."** Another department using data for a different purpose still requires assessment even if data never leaves the organization.

**"Encryption alone is enough."** Encryption protects confidentiality; it does not resolve legal basis, purpose, necessity, transparency, or retention limits.

**"Pseudonymized or hashed data can be used for any purpose."** Pseudonymized data may still link to individuals. Concluding anonymization requires substantive evaluation of re-identification risk.

**"Because a partner has a contract, they can freely use data to improve their product."** The recipient's independent role and purpose must be examined under the activity and applicable rules.

**"Deleting primary-purpose data means secondary-purpose data vanishes too."** Pipelines, analytics warehouses, derived data, logs, backups, and recipients must be checked per appropriate obligations.

**"Giving the user a toggle switch is enough."** One must verify that the switch actually constrains collection, processing, sharing, and retention flows within the scope of rights/choices.

## 17. Self-check questions

1. A ride-hailing app collects pickup points to dispatch rides, then wants to sell per-user location statistics to marketing partners. Which is the primary purpose, which is the new purpose? What information must be checked before deciding?
2. A service records security logs to detect anomalous logins. The marketing team wants to use those logs to segment users. Can a decision rely on the label "internal logs"? Why?
3. A product team wants to count feature usage but proposes sending full user profiles to an analytics tool. What less intrusive alternatives exist?
4. A data recipient hired to process orders proposes using the data for its own model. What elements regarding purpose and role must be re-analyzed?
5. A customer opts out of an advertising purpose, while transaction records remain subject to retention. How do you separate stopping the ad purpose from other record-retention duties?

**Guided thinking:** For each question, trace **original purpose → proposed purpose → data fields → decision-maker and recipients → processing conditions → risks and less intrusive measures → retention, rights, and test evidence**. Avoid using "we already have the data" or "no security bugs" instead of purpose assessment.

## Conclusion

**Primary purpose** in a journey indicates data used directly to fulfill a specified service or task. **Secondary purpose** describes other activities, whether planned from the start or emerging later as further processing. These are labels to understand and govern data usage; **permissibility of processing must be determined separately per purpose and applicable law**.

Implementing purpose limitation requires more than one line in a privacy policy: it demands **sufficiently specific purposes, minimal data, transparency, appropriate legal basis, individual rights and choices, recipient controls, retention periods, deletion mechanisms, and impact assessments when needed**. By connecting these decisions to architecture, data contracts, authorization, testing, and change processes, organizations can apply **Privacy by Design** to protect privacy throughout the personal data lifecycle.
