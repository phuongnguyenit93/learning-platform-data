# Processing for Performance of a Contract

> **Chapter:** Lawful Basis for Processing  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Understanding when processing personal data is genuinely necessary to perform a contract with the data subject or take pre-contractual steps at their request; distinguishing it from secondary purposes, verifying necessity, and designing compliant data flows from collection to deletion.

A customer orders a shirt for home delivery. The store needs to know the item, delivery address, and a suitable contact method to fulfill the transaction. Yet can the store force the customer to provide their date of birth, full location history, and consent to behavioral advertising on the grounds that "these activities are written into the purchase terms"? **Such a conclusion cannot be drawn merely from the existence of a contract.**

In legal frameworks that recognize **necessity for the performance of a contract** as a lawful basis for processing personal data, the critical test is not *whether the business mentioned the activity in the contract*, but *whether that specific processing activity is genuinely necessary to fulfill a contractual objective with the individual*. Data may be collected for delivery, yet reusing it to build an advertising profile is a different purpose requiring separate evaluation.

This lesson belongs to the **SECURITY_DATA_PROTECTION_PRIVACY** module, connecting lawful basis with purpose specification, data minimization, transparent notices, Privacy by Design, sharing controls, retention and deletion limits, data subject rights, and privacy impact assessment.

> **Legal note:** The "performance of a contract" basis is presented here using standard analytical practice, including examples from **Article 6(1)(b) of the European Union's GDPR**. Countries may prescribe different bases, conditions, exceptions, special data categories, and procedures. In particular, do not assume GDPR provisions automatically apply in Vietnam or that all contractual relationships are processed under the same basis. In real-world implementation, one must verify currently effective legal texts, processing context, and guidance from the appropriate legal/privacy contact.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the meaning of the processing basis **necessary for the performance of a contract**, distinguishing it from unrestricted freedom to insert any clause into a contract.
2. Distinguish **contract performance** from **taking pre-contractual steps at the data subject's request** within legal frameworks having a corresponding mechanism.
3. Apply the **objective necessity** test to each purpose, data type, group of individuals, and processing operation.
4. Identify activities that may fall outside the contractual basis, such as behavioral advertising, exploiting data for other products, or retaining data indefinitely.
5. Distinguish the contractual basis from **consent**, **legal obligation**, **legitimate interests**, and other bases under a specific legal system.
6. Build a matrix of **purpose – lawful basis – data fields – recipients – retention limit – individual rights** and translate it into technical controls.
7. Handle contract modifications, service termination, transfers to processors, and data subject requests without making unfounded inferences about legal rights or obligations.

## 2. What Is the Contractual Basis?

### 2.1. Two Limbs in the GDPR Example

Within GDPR, Article 6(1)(b) refers to processing **necessary for the performance of a contract to which the data subject is party**, or **in order to take steps at the request of the data subject prior to entering into a contract**. These are two limbs that must be examined separately:

| Limb | Central Question | Illustrative Example |
| --- | --- | --- |
| **Performance of a contract** | Is this processing needed to fulfill a specific commitment in the contract with the individual concerned? | Using the provided address to deliver a product to the location chosen by the customer |
| **Pre-contractual steps at request** | Did the individual request a specific preparatory step prior to signing, and is processing needed for that step? | A user requests a service quote based on specifications they provided |

A **business proactively sending ads to someone who has not requested them** does not automatically become a pre-contractual step. Nor should one infer that any information collected prior to signing a contract can rely on the pre-contractual basis; one must examine the exact **individual request** and the **necessity of the data for the requested step**.

### 2.2. Purpose and Lawful Basis Are Two Separate Decisions

**Purpose** answers *"Why is the data being processed?"*. **Lawful basis** answers *"Which legal condition permits carrying out that activity?"*. A lawful basis must be assessed **for the defined activity/purpose**, rather than attached permanently to an individual or an entire database.

For example, a customer profile may be used for:

- Confirming and delivering an order: contractual basis may be considered if applicable conditions are met.
- Retaining records under a statutory obligation: may involve **legal obligation** rather than contractual basis, if the legal framework provides such a basis.
- Sending new offers: requires assessing marketing purpose and separate processing conditions.
- Investigating fraud: requires defining the activity, necessity, and appropriate lawful basis; do not assume all security processing is contract performance.

There is no rule stating "once a customer has signed a contract, all of the customer's data has a contractual basis."

### 2.3. A Service Contract with a User Differs from Vendor Contracts

A store may sign contracts with a shipping carrier, a SaaS platform, or a cloud provider. **A contract between two organizations does not automatically make all processing of customer data necessary under the contract with the data subject.**

To establish a contractual basis under a structure like GDPR Article 6(1)(b), one must check **whether the individual whose data is processed is a party to the cited contract** (or requested pre-contractual steps under the corresponding limb), and whether the processing activity is genuinely necessary for performance. Vendor relationships also require defining controller/processor roles, processing instructions, sharing conditions, safeguards, and other obligations.

## 3. Necessity Must Be Assessed Objectively

### 3.1. "Useful" Does Not Mean "Necessary"

An operation may increase revenue, reduce costs, or add convenience without being necessary to perform the committed contract. For instance, collecting continuous user location may help a store understand movement patterns; that does not prove continuous tracking is needed to deliver an order.

Necessity should be grounded in the **true nature of the service/contract**, the specific objective, and alternatives capable of achieving the objective with less data. Unilaterally writing an activity into terms of service **does not create objective necessity**.

### 3.2. The Six-Question Test

For **each specific processing activity**, answer:

1. **Contract and data subject:** Which contract is being examined? Is the individual a party to the contract under applicable legal conditions?
2. **Core commitment:** What specific service or outcome was agreed? What did the user request and what can they reasonably expect?
3. **Processing operation:** Which data is collected, read, matched, stored, transmitted, or analyzed? For what purpose?
4. **Necessity:** Without performing this processing, would the organization truly be unable to fulfill the commitment or requested pre-contractual step?
5. **Data-minimizing alternatives:** Can aggregated data, less granular fields, an alternative method, or processing only when a feature is selected be used?
6. **Remaining conditions:** Even if the necessity test passes, are transparency, purpose limitation, security, retention limits, individual rights, and specific rules for sensitive data/transfers met?

The outcome may be **justified to proceed with review**, **unsuitable for the contractual basis**, or **insufficient evidence**. One should not automatically assign "necessary" when the owner cannot explain questions 4 and 5.

### 3.3. Counterfactual Test: What If We Remove This Data?

Pose realistic counterfactuals:

- If **date of birth** is removed from the shirt purchase form, can the store still deliver the right shirt?
- If **continuous location permission** is not granted, can the app let the user enter a pickup point manually or provide a pickup point while booking a ride?
- If a **persistent advertising ID** is removed, can the service still log in and provide purchased content?
- If only an **order reference ID** instead of the full customer profile is sent to a partner, can delivery status still be received?

Alternatives are not always feasible or equivalent. Business and technical evidence is needed. Yet **failing to examine less intrusive options** often leads to marking data as mandatory simply because the current system was designed that way.

### 3.4. Contracts with Multiple Features

A platform may offer an account, storage, content recommendations, and newsletters. Not every feature needs the same data. One must distinguish the **core service the user actually contracted for** from independent, supplementary, or optionally enabled functions.

If the user does not select a secondary feature, the organization should evaluate **not collecting and not processing** fields serving only that feature. Bundling features into a lengthy terms document does not prove an activity's necessity under the contractual basis.

## 4. When Contract Performance Truly Needs Personal Data

### 4.1. Purchasing Physical Products

A customer orders a product and selects **home delivery**. To complete the transaction, the system may need:

- Order ID, items, quantities, and necessary payment status.
- Recipient name or delivery details appropriate to the delivery method.
- Delivery address and a contact channel when required by the delivery workflow.
- Shipping status updates for the customer and store to track fulfillment.

However, **not every field is always mandatory**. If the customer chooses in-store pickup, a delivery address may not be needed. If a secure and viable alternative contact method exists, not everyone necessarily needs to provide both email and phone number. Assess by actual product, location, and fulfillment method.

### 4.2. Account and Access Services

For a service requiring an account, processing login credentials and session state may be necessary to perform login/access management. However, this does not automatically justify collecting:

- Full date of birth purely for marketing segmentation.
- Contact list or personal photo permissions unrelated to the feature.
- Continuous browsing traces to build an advertising profile.
- Persistent device identifiers beyond what is needed for login.

Many systems can reduce collection through display names, appropriate authentication methods, and on-demand permissions rather than demanding a comprehensive personal profile right at registration.

### 4.3. Digital Content Services

A person purchases access to a course or digital content. Necessary data may relate to authenticating access rights, saving progress when that feature is part of the committed service, and executing the transaction. **Advertising profiling across every content-viewing action** requires separate review; do not assume it is a prerequisite for granting access to purchased content.

For services where personalization is a genuine component of the service, evaluation must be more specific: **personalization to what extent, which fields are genuinely needed, and whether less intrusive options exist**. One cannot conclude based solely on the label "personalized service."

## 5. Pre-Contractual Steps at the Individual's Request

In frameworks with a mechanism like GDPR Article 6(1)(b), certain activities may be necessary **before a contract is signed**, if carried out **at the request of the individual themselves**.

### 5.1. Examples Suitable for Analysis

- An individual requests a quote based on specifications they provide.
- A user requests a technical feasibility check to see whether a service can be installed at their chosen location.
- A customer asks the organization to prepare a specific service delivery plan before deciding to sign.

In each example, one must continue checking **which fields are genuinely needed for the requested step**. If only a postal code is needed for a quote, requesting a detailed street address, date of birth, and purchase history may be disproportionate.

### 5.2. Activities That Do Not Automatically Become Pre-Contractual

- The organization buys a list of leads on its own and sends solicitation letters.
- A user merely opens a website while the system automatically builds an advertising profile.
- A business analyzes long-term behavior to predict who might want to buy a product.
- An organization builds marketing audiences from people who once requested a quote whose need has ended.

These activities may need evaluation under **other purposes and bases if permitted by law**; the fact that the person *might become a customer in the future* does not satisfy the condition of "pre-contractual steps at request."

### 5.3. After the Quote Stage Ends, Where Does the Data Go?

If the person requesting a quote does not sign a contract, determine whether the data still serves any valid purpose, the appropriate retention limit, and conditions for further use. Do not automatically roll all details into an unlimited marketing campaign or retain them indefinitely simply because a pre-contractual exchange occurred.

## 6. Distinguishing Contractual Basis from Other Processing Bases

**Not all legal systems define bases identically.** The table below uses several concepts commonly discussed in GDPR and similar frameworks to help identify questions—not as an automated legal basis selector for every country.

| Basis / Condition Considered | Key Question | Do Not Confuse With |
| --- | --- | --- |
| **Necessary for contract performance** | Is it needed for a contract with the data subject or pre-contractual steps they requested? | "Written in the terms," "customer made a purchase" |
| **Consent** | Is the activity based on consent meeting legal conditions with an appropriate withdrawal method? | Merely having the user input data or accept general terms |
| **Legal obligation** | Is there a rule obligating the responsible party to process this data group? | Contractual clauses drafted by the business itself |
| **Legitimate interests** (if permitted by law) | Is there a specific interest, necessity, and balancing of rights/interests under applicable criteria? | Any commercial interest qualifying automatically |
| **Protecting vital interests** (if prescribed by law) | Are there appropriate emergency circumstances and conditions to protect vital interests? | Any health- or security-related convenience feature |
| **Public task / official authority** (if prescribed by law) | Is there a task or authority vested under legal conditions? | A business calling its own activity "serving the community" |

### 6.1. Do Not Treat "Contract" as "Consent"

**Agreeing to terms of service** and **consent as a lawful basis for processing personal data** are not always identical. A person may enter a purchase contract yet decline personalized advertising if that is a separate purpose governed by consent conditions.

Conversely, if processing is genuinely based on contract performance under a permitting legal framework, one should not misrepresent that all processing depends on a consent checkbox withdrawable at any time while the transaction needs to be fulfilled. **Acceptance conditions, rights to refuse or withdraw, and consequences for the service must be accurately presented according to the applicable basis.**

### 6.2. "Under Contractual Obligation" Differs from "Under Legal Obligation"

A contract may commit to issuing an invoice, while the law may independently require retaining certain transaction records. One must analyze **why each data type is kept**: to complete the transaction, to fulfill a statutory obligation, or for another purpose. Do not lump all record retention into the contractual basis merely because records originated from a contract.

### 6.3. Do Not Opportunistically Re-Select a Basis After Processing Has Occurred

A lawful basis should be properly determined **before** deploying the activity, reflected in notices and governance records. Do not switch to the "contract performance" label merely to continue an activity that relied on consent the user just withdrew, if the activity does not genuinely meet contractual criteria.

When purposes, context, or regulations change, reassess with justification and update notices/controls according to applicable obligations, rather than editing a table cell to legitimize an existing technical state.

## 7. Which Scenarios Are Difficult or Unsuitable for a Contractual Basis?

| Proposed Activity | Why Caution Is Needed | Appropriate Approach |
| --- | --- | --- |
| **Tracking behavior for personalized ads** when a user only buys a product | Not inherently needed to complete the transaction | Separate the purpose; assess basis, notice, choices, recipients, and risks independently |
| **Selling transaction data to another partner** | Typically an independent purpose and recipient | Do not use the existence of a transaction as automatic justification; review sharing scope and legal conditions |
| **Collecting phone contacts upon learning account registration** | Likely unrelated to delivering learning content | Remove unnecessary permission; consider only if the user selects a relevant feature |
| **Requiring continuous location to deliver one specific order** | Tracking level may exceed delivery needs | Check whether delivery address or bounded updates suffice |
| **Retaining detailed logs indefinitely because "the contract hasn't ended"** | Retention limits do not automatically extend with account lifespan | Define log purpose, necessity, rights, and dedicated retention period |
| **Training an AI model on all support conversations** | New purpose; data may contain sensitive information | Assess basis, sources, data minimization, recipients, impact, and rights |
| **Sharing profiles with a processor** under a SaaS contract | A vendor contract does not prove excess data is necessary for the customer contract | Assess data genuinely needed for the service, roles, instructions, and processing limits |

Do not conclude that activities in the table are *always prohibited* under all laws. The takeaway is **never infer a contractual basis merely from convenience, business benefit, or the presence of a clause**.

## 8. Mapping Purpose – Basis – Data per Journey

Reference example for an e-commerce platform:

| Activity | Specific Purpose | Potentially Needed Data | Basis to Review and Notes |
| --- | --- | --- | --- |
| User creates an account | Authenticate and manage access rights | Login identifier, auth method, session state | Contract may be reviewed if service/subject conditions are met; do not automatically demand full profile info |
| Customer orders home delivery | Create and fulfill order | Order ID, items, address, and necessary contact | Contractual basis may be reviewed for parts strictly needed to deliver the order |
| Customer chooses in-store pickup | Prepare goods for customer pickup | Order ID, appropriate pickup contact info | Home delivery address may not be needed in this branch |
| User requests pre-signing quote | Prepare requested quote | Service specs and needed quote delivery channel | Pre-contractual limb at request may be reviewed in frameworks with such provision |
| Retain records per statutory requirement | Fulfill record obligations | Record fields required by law | Must examine applicable legal obligation; do not default to contract |
| Send promotional offers | Marketing and customer engagement | Defined contact info or segment signals | Separate purpose; does not automatically satisfy contractual basis |
| Measure checkout completions | Evaluate purchase flow performance | Aggregate counts may suffice | Prioritize minimization; if personal data is processed, identify appropriate purpose and basis |
| Detect fraud signals | Protect transactions and systems | Specific signals bounded by risk | Must assess basis, necessity, and safeguards under applicable framework |

A **single dataset can support multiple activities**, yet one should not assign only the label "basis: contract" to the entire customer table. Each purpose and flow must be specified separately, even when sharing the same email or user ID.

### 8.1. One Data Table, Multiple Bases and Retention Periods

Suppose an order has email, amount, address, delivery status, and courier notes. After delivery completes:

- Some fields may still serve transaction support for an appropriate period.
- Some records may need to be retained under a statutory obligation.
- Delivery notes may no longer be needed for delivery once fulfilled.
- Any marketing preference must be governed under its own purpose and conditions.

This leads to **retention by data type and purpose**, rather than one blanket indefinite period for "the entire customer record."

## 9. Embedding Contract with Privacy at Design Time

### 9.1. Start from the Commitment to the User

Before writing forms, the product team should describe:

1. The core function or outcome the user receives.
2. Mandatory steps to deliver that function.
3. Data needed at each step and why it must be processed.
4. Secondary features or new purposes that can be decoupled.
5. Vendors required to participate, their tasks, and fields received.
6. Purpose termination point, retention schedule, and rights execution mechanisms.

Do not simply take **existing column names in the database** as input for necessity decisions; legacy architectures may collect far more than actually needed.

### 9.2. Contractual Basis Decision Flowchart

~~~mermaid
flowchart TD
    A[Proposed personal data processing] --> B[Describe specific purpose and data]
    B --> C{Is there a contract with the subject or pre-contractual step they requested?}
    C -- No --> X[Do not invoke contractual basis; assess another basis]
    C -- Yes --> D[Cross-check commitment and actual user journey]
    D --> E{Is processing objectively necessary to fulfill that purpose?}
    E -- No --> X
    E -- Unclear --> Y[Gather evidence or design a less intrusive option]
    E -- Yes --> F[Limit fields, granularity, timing, and recipients]
    F --> G[Check transparency, applicable law, special data, and rights]
    G --> H{Are relevant conditions met?}
    H -- No --> Z[Halt or adjust the activity]
    H -- Yes --> I[Document, approve, implement, and test]
    I --> J[Review when purpose, service, or recipients change]
~~~

The diagram is a **screening tool**, not an automated legal verdict. An activity may fall under exceptions or carry additional obligations by law, sector regulation, and data category.

### 9.3. Privacy by Design for the Contractual Basis

Commonly useful design choices:

- **Ask just in time:** Only request an address when the customer selects home delivery, not upfront at account creation.
- **Reduce granularity:** If a quote only needs a region or postal code, do not collect an exact street address.
- **Offer appropriate choices:** Let users choose in-store pickup, alternate contact channels, or skip optional fields where feasible.
- **Do not mix purposes:** Separate transactional data from marketing and behavioral analytics under corresponding processing conditions.
- **Minimize sharing:** Send processors/partners only the exact fields needed, not the entire profile.
- **Manage lifespans:** Delivery data, logs, and statutory records carry distinct retention/deletion rules.
- **Keep evidence:** Purpose matrices and test results prove the system actually does what was described.

## 10. Transparency Does Not Disappear Under a Contractual Basis

**Not needing consent for every processing activity** does not mean **not needing to give notice**. Individuals still must be provided information under applicable legal obligations, such as:

- The party responsible for processing and contact channels.
- Specific purposes and corresponding lawful bases.
- Categories of data collected, sources, and relevant recipients where needed.
- Retention period or criteria used to determine it.
- Rights, limitations, and how to exercise those rights.
- Practical consequences of not providing a field required for a service per applicable disclosure rules.
- Additional disclosures on data transfers, automated processing, or special categories of data when legally required.

### 10.1. Example Contextual Notice

Instead of merely stating "We use your data to operate the service," a checkout UI can explain:

> **Delivery address:** Only required when you choose home delivery. We use this address to ship your order and share necessary fields with the shipping carrier. Retention periods and related rights are described in the privacy notice.

The wording must match actual behavior: if the address is also used for regional analytics or advertising, those other purposes must be identified and disclosed under applicable conditions rather than leaving an inaccurate "used only for delivery" statement.

### 10.2. Mandatory Terms vs. Privacy Notices

A service contract defines commercial commitments and the parties' rights/obligations. A privacy notice explains data processing activities. The two documents are related, yet **do not replace each other**.

Inserting "by using the service, you agree to all forms of processing" into a contract does not establish an appropriate lawful basis for independent activities, especially when those activities are unnecessary to deliver the service the user requested.

## 11. Sharing with Processors, Partners, and Vendors

### 11.1. Technical Outsourcing Does Not Change the Purpose

A store may hire a shipping carrier, payment provider, cloud host, or customer support system. When evaluating each flow, distinguish:

- **Controller:** The entity determining essential purposes and means in the specific activity, per relevant legal definition.
- **Processor:** An entity processing on behalf of and under appropriate instructions, where that relationship genuinely exists.
- **Recipient with independent purposes:** May require assessing its own controller status and separate sharing/further processing conditions.

Using an external party does not automatically make sending **all data fields** necessary. A shipping partner delivering an order does not necessarily need to receive the customer's date of birth, loyalty points, product browsing history, or login credentials.

### 11.2. Questions Before Transferring Data

| Question | Evidence to Have |
| --- | --- |
| Which commitment to the individual does the recipient help fulfill? | Clear purpose, function requiring the vendor |
| Which fields are needed and which can be omitted? | Data contract and minimization decision |
| Does the recipient process on instructions or have independent purposes? | Analysis of actual roles and relevant agreements |
| Where is data stored/accessed? | System map, processing regions, subprocessors if any |
| Is the recipient permitted to use data for ads, model training, or general analytics? | Purpose restrictions, configuration, clauses, and testing |
| Are appropriate security, access controls, retention, and deletion in place? | Vendor assessment, technical measures, offboarding process |
| Do they coordinate on data subject rights requests? | Contact point, API/workflow for lookup, deletion, export, and confirmation |

For cross-border data flows or sensitive data, additional legal review under applicable law may be required. Never assume a processor agreement alone settles every obligation.

## 12. Retention, Deletion, and Contract Termination

### 12.1. When the Service Is Completed

Contract performance has a specific timeframe and scope. Once an order is completed, examine each data type:

- Is it still needed to resolve issues arising within an appropriate period?
- Must part of the record be kept under an independent legal obligation?
- Are delivery notes, session tokens, or temporary data still needed?
- Do vendors hold copies and have appropriate handling mechanisms?

**The contractual basis is not a license to retain all data forever.** Retention duration must be determined by still-valid purposes, applicable obligations, and the data actually needed.

### 12.2. When a Contract Is Canceled or Terminated Early

If a customer cancels an order before shipment, processing the delivery address in some flows may no longer be needed. Yet processing related to refunds, dispute resolution, or statutory records may remain. Each activity must be evaluated under its appropriate purpose/basis; do not blindly apply "cancellation means delete everything" or "cancellation still keeps everything."

If a user deletes their account, a process is needed to distinguish records to delete, records to retain under applicable conditions, data at vendors, and systems risking resurrection of old data via queues or backups.

### 12.3. One Record May Have Multiple Retention Purposes

It may be necessary to separate:

| Data Type | Potentially Related Purpose | Design Rule |
| --- | --- | --- |
| Address for active order | Fulfill delivery | Restrict access, send only to needed parties, define end point |
| Payment data needed for transaction | Payment / reconciliation per actual relationship | Keep exact needed fields; avoid storing raw payment secrets unnecessarily |
| Records with statutory retention obligation | Independent legal obligation | Dedicated retention schedule and usage restrictions |
| Behavioral analytics data | Separate measurement/analytics purpose | Minimize data and evaluate another basis if not needed for the contract |
| Access logs | Operations and security | Dedicated retention, access controls, do not log tokens or sensitive payloads |

Designs should support **retention by purpose**, avoiding a single `contract_active=true` flag that keeps all data about a person unboundedly.

## 13. Data Subject Rights When Processing Relies on a Contract

Specific rights depend on applicable law, processing basis, and exceptions. Depending on the legal system, they may include being informed, access, rectification, erasure, restriction of processing, objection under qualifying conditions, data portability, withdrawing consent for consent-based processing, and others.

### 13.1. Right to Withdraw Consent Does Not Mean Right to Cancel All Contractual Processing

If an activity genuinely relies on the contractual basis within a corresponding legal framework, one should not explain that the user can **withdraw consent for that activity** as though it were grounded in consent. Yet that does not remove other rights the law may grant them.

Conversely, if a customer opted into advertising under valid consent, withdrawing the advertising preference should not automatically block fulfilling an ongoing order processed under another basis, unless clearly defined conditions in law or service design dictate otherwise.

### 13.2. Erasure Is Not Always Absolute

When receiving an erasure request, the controller must:

1. Verify the requester at a proportionate level without demanding excessive ID documents.
2. Identify the active purposes and bases for the relevant datasets.
3. Review the right to erasure and any applicable exceptions/retention obligations.
4. Handle primary data, copies, derived data, and vendors per obligations.
5. Respond accurately on the scope executed, reasons for retention if applicable, and how to follow up.

An erasure request does not erase a valid statutory record retention obligation, and a record retention obligation **does not authorize using those records for arbitrary other purposes**.

### 13.3. Designing to Support Requests

Store enough metadata to know which data serves which purpose, which systems/recipients hold copies, for how long, and who is accountable. However, records of handling individual rights requests also require restricted access, content minimization, and retention limits.

## 14. Governance Template and Technical Example

### 14.1. YAML: Recording a Processing Activity

The template below illustrates how to store evidence of contractual purpose analysis, **not a mandatory legal form**:

~~~yaml
activity_id: "order-home-delivery"
service: "Sales and home delivery"
purpose: "Deliver an order placed by the customer"
proposed_legal_basis: "contract_necessity"
basis_assessment:
  contract_with_data_subject: "Requires verification against actual relationship"
  specific_commitment: "Deliver order to customer-selected address"
  objective_necessity: "Address details needed when home delivery is selected"
  less_intrusive_alternatives:
    - "Do not collect address when customer selects in-store pickup"
    - "Do not collect continuous location"
data_fields:
  required_if_home_delivery:
    - "recipientName"
    - "deliveryAddress"
  conditional_or_contextual:
    - "contactChannel"
  not_required_for_this_purpose:
    - "birthDate"
    - "advertisingId"
    - "browsingHistory"
recipients:
  - "Shipping partner, restricted to necessary fields"
retention: "Per approved retention schedule and obligations"
data_subject_rights: "Customer support workflow"
owner: "Order operations team"
review_triggers:
  - "Delivery model change"
  - "Field or recipient addition"
  - "Purpose or retention limit change"
  - "Service termination or data rights request"
~~~

The key elements are **evidence of necessity**, alternatives, accountability, and retention; the string value `contract_necessity` alone does not prove processing complies with law.

### 14.2. TypeScript: Accepting Only Fields Needed for Each Fulfillment Branch

Suppose the system has two fulfillment methods: **home delivery** and **in-store pickup**. Submitting an address is conditionally necessary, not mandatory for every order.

~~~ts
type Fulfillment = "delivery" | "pickup";
type RequestInput = {
  fulfillment: Fulfillment;
  recipientName?: string;
  deliveryAddress?: string;
  contactChannel?: string;
};

const allowedKeys = new Set([
  "fulfillment",
  "recipientName",
  "deliveryAddress",
  "contactChannel"
]);

function requiredText(value: unknown, max: number): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return normalized.length > 0 && normalized.length <= max
    ? normalized
    : null;
}

function optionalText(value: unknown, max: number):
  string | undefined | null {
  if (value === undefined || value === null || value === "") {
    return undefined;
  }
  return requiredText(value, max);
}

function parseFulfillment(input: unknown): RequestInput | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return null;
  }
  const raw = input as Record<string, unknown>;
  if (Object.keys(raw).some(k => !allowedKeys.has(k))) return null;
  if (raw.fulfillment !== "delivery" && raw.fulfillment !== "pickup") {
    return null;
  }

  const contactChannel = optionalText(raw.contactChannel, 120);
  if (contactChannel === null) return null;

  if (raw.fulfillment === "pickup") {
    // Delivery address does not belong in the in-store pickup branch.
    if (raw.deliveryAddress !== undefined ||
        raw.recipientName !== undefined) return null;
    return {
      fulfillment: "pickup",
      ...(contactChannel ? { contactChannel } : {})
    };
  }

  const recipientName = requiredText(raw.recipientName, 120);
  const deliveryAddress = requiredText(raw.deliveryAddress, 500);
  if (!recipientName || !deliveryAddress) return null;
  return {
    fulfillment: "delivery",
    recipientName,
    deliveryAddress,
    ...(contactChannel ? { contactChannel } : {})
  };
}

// This only validates data and field scope.
// A real endpoint still needs caller auth, order authorization,
// anti-abuse, rate limiting, proper retention/deletion,
// and data controls in logs, queues, SDKs, and partners.
~~~

The snippet **does not determine a legal basis** and does not represent a complete delivery workflow. It illustrates how a necessity decision must be enforced on the server, even when a client arbitrarily submits fields outside the UI.

### 14.3. Testing to Verify the Design

| Scenario | Expected Outcome |
| --- | --- |
| Customer selects home delivery and submits required info | Request succeeds; only approved fields are stored/shared |
| Customer selects in-store pickup without sending address | Workflow completes if other conditions are valid |
| Client sends date of birth or advertising ID to order API | Fields outside data contract are not automatically accepted/stored |
| Customer declines advertising program | Order still executes; optional marketing flow is not triggered |
| Order is canceled | Each data item and purpose is checked for continuation vs. stopping |
| Shipping partner receives payload | Does not contain purchase history, ad data, or auth secrets |
| System hits input validation error | Logs do not record full addresses, tokens, and raw personal data |
| User submits a data rights request | Copies, partners, and retention bases for each data category are locatable |

When testing, use synthetic data and inspect **actual payloads** of APIs, SDKs, logs, queues, webhooks, and recipients; a screen hiding a field does not prove the field vanished from the system.

## 15. Changes in Service, Purpose, or Contract

### 15.1. Adding a New Feature

For instance, a learning platform initially only provides courses and tracks progress. Later the organization wants to:

- Send personalized content recommendations using lesson viewing history.
- Build a competency profile to pitch to employers.
- Let a third party use learning data to train AI products.

These decisions require separate analysis of **purpose, data fields, recipients, rights, and lawful basis**. One cannot infer from a learner having a course usage contract that every new feature is necessary to perform the old contract.

### 15.2. Amending Terms of Service

A company can amend its contract, yet adding the sentence "data may be used for all analytics and advertising" does not eliminate the **objective necessity** requirement if relying on a contractual basis under a corresponding framework.

One must examine whether the change truly alters the core function/commitment or merely inserts an independent activity into text. If it is a new purpose, appropriate basis, notices, rights, and processing conditions must be determined before deployment.

### 15.3. When the User Switches Service Branches

A data field may be necessary for **home delivery** but unnecessary for **in-store pickup**. If the user switches branches, the application should stop requiring or transmitting data that is no longer needed, and handle temporarily entered info per appropriate design.

Necessity is a relationship between a **specific purpose and a processing activity**, not a permanent label attached to a field across the entire app.

## 16. Privacy Risks and Impact Assessment

Even with an appropriate lawful basis, an organization must assess risks arising from design and operations:

- **Over-collection:** Asking for sensitive data or long-term identifiers unnecessary for the contractual task.
- **Unexpected linking:** Combining history across multiple services to build profiles.
- **Out-of-purpose sharing:** Sending transaction details to marketing partners or vendors for their own purposes.
- **Sensitive inferences:** Combining contractual data to infer health, financial status, or private behavior.
- **Excessive retention:** Leaving data in logs, caches, copies, and analytics warehouses after the purpose ends.
- **Inability to fulfill rights:** Failing to locate transferred data or separate processing bases.
- **Erroneous decisions from data:** Using inaccurate data to automatically deny service or impose adverse terms.

A **Privacy Impact Assessment (PIA)** or, in corresponding frameworks, a **Data Protection Impact Assessment (DPIA)** may need consideration for high-risk activities such as processing sensitive info, large-scale tracking, data linking, or automated decisions with significant effect. Mandatory triggers, content, and procedures vary under applicable law.

A useful assessment record should document: proposed purpose and basis; contract description and necessity criteria; data, sources, affected persons, and recipients; less intrusive options; risks and mitigations; residual risk; owner; approval decision; and review date.

## 17. Five Practical Scenarios

### Scenario A — Online Purchase, Home Delivery, and Advertising

A store states in its purchase terms that customers must provide an address, phone number, date of birth, and agree to behavioral tracking to "ensure the shopping experience." If the customer declines personalized ads, checkout is blocked.

**Analysis:** Address and appropriate contact details may be necessary for the selected delivery method. Date of birth and behavioral tracking for advertising are not inherently necessary to deliver a shirt. Putting those fields in the terms does not prove necessity.

**Course of action:** Separate the transaction flow from the marketing purpose; identify genuinely required fields; consider alternative delivery options; assess processing conditions, notices, and marketing choices under applicable law; test to ensure ad SDKs do not fire outside defined scope.

**Lesson:** Contractual basis is not a way to turn advertising into a technical prerequisite for checkout.

### Scenario B — Pre-Signing Quote Upon Request

An individual requests a service installation quote in their neighborhood. The company wants to collect ID number, date of birth, household size, and exact GPS location to build a long-term lead profile.

**Analysis:** The pre-contractual limb in suitable frameworks covers only the step **requested by the individual** and data **needed for that step**. If a preliminary quote depends only on area and service specifications, other data may be unnecessary.

**Course of action:** Analyze parameters to prepare the quote; ask only for the address granularity needed for technical checks; limit retention of unclosed quote records; do not auto-enroll in marketing campaigns; review verification separately if and when actually needed.

**Lesson:** Before contract conclusion, necessity must tie even more closely to the **individual's specific request**.

### Scenario C — Food Delivery App Demanding Continuous Location Permission

A food delivery app forces users to grant background location permission at all times, even after the order is delivered. Engineering explains this is "necessary for delivery."

**Analysis:** Delivering an order may require knowing the address or drop-off point. Continuous post-delivery tracking is a different activity in duration and intrusiveness. One must prove why manual address entry or session-scoped permission is insufficient if any special requirement genuinely exists.

**Course of action:** Tie location permission to the needed feature and timeframe; allow manual entry where feasible; disable collection when unnecessary; audit SDKs and retention. Separately evaluate location-based behavioral analytics or advertising purposes.

**Lesson:** A data field may be necessary **within a very narrow window** yet unnecessary for unbounded tracking.

### Scenario D — SaaS Vendor Wants to Use Data for AI

A store uses a SaaS platform to process order information. The vendor proposes using purchase history, support messages, and customer details to train a general multi-tenant model, citing the SaaS contract signed with the store.

**Analysis:** A contract between the SaaS vendor and the store does not establish a contractual basis with individual customers. Training a general model can be an independent purpose from processing orders on instructions; roles, data, basis, transparency, rights, sharing, and risks must be assessed.

**Course of action:** Review terms and data usage behavior; forbid automatic reuse merely because the service has technical access; consider aggregated/synthetic options, limit recipients, and conduct an impact assessment where appropriate.

**Lesson:** A processor contract is not a license to process personal data for the vendor's own purposes.

### Scenario E — Contract Cancellation and Deletion Request

A customer cancels the service and requests deletion of their information. Engineering wants to delete all records immediately; Accounting wants to keep full profiles and behavioral history because "there was a contract previously."

**Analysis:** Both extremes require review. Records relating to refunds, disputes, or statutory obligations may remain; however, that does not justify keeping traces no longer needed. The right to erasure and its exceptions must be reviewed under applicable law.

**Course of action:** Classify by purpose/basis and retention period; act on portions no longer needed or subject to valid erasure requests; restrict use of retained data; coordinate with vendors and copies; inform the individual of the actual scope processed.

**Lesson:** When a contract terminates, the organization must review **each activity and obligation**, neither blindly keeping nor blindly deleting entire profiles.

## 18. Checklist for Product, Legal, Engineering, and Operations

| Verification Question | Expected Evidence |
| --- | --- |
| Have the relevant **contract and individuals** been accurately identified? | Description of relationship, journey, and data subjects |
| Is the purpose specific and tied to actual commitments? | Purpose inventory, feature spec, and contract |
| If pre-contractual, did the individual **request that step**? | Request flow and data scope needed to respond |
| Has **objective necessity** been analyzed? | Test results, less intrusive alternatives |
| Are advertising, analytics, AI, and statutory obligations separated? | Purpose–basis matrix and review records |
| Was the lawful basis selected under applicable law **before processing**? | Assessment record and accountable owner |
| Are required fields necessary for **each service branch**? | Field matrix, API schema, and UI/server tests |
| Do notices accurately reflect data, purposes, and recipients? | Notice text and data flow audit results |
| Do SDKs, logs, or other tools collect more than necessary? | Actual request tests, telemetry, and logs |
| Is data sent to processors/partners restricted to the exact purpose? | Agreements, data contracts, and access controls |
| Are there distinct retention/deletion rules for delivery, records, logs, and analytics? | Retention schedule and deletion test results |
| Are data subject rights supported per purpose/basis? | Request workflow, copy lookup, and evidence |
| Is reassessment triggered when terms, features, or partners change? | Change tickets and approvals |
| Do high-risk activities require PIA/DPIA or specialist review? | Risk screening record and reasoned conclusion |
| Who is accountable for maintaining lawful basis records? | Owner, review schedule, and governance workflow |

## 19. Common Misconceptions

**"With a contract, we can process any data we want."** False. One must assess whether each specific activity is genuinely necessary to perform the contract and meets other conditions.

**"Adding a clause to the contract makes advertising necessary."** No. Describing an activity in terms does not replace the objective necessity test.

**"All data collected at signup has a contractual basis."** No. One must examine which fields are truly needed for the requested function and at which stage.

**"Without a signed contract, this basis can never apply."** Incorrect in frameworks featuring a pre-contractual limb at the data subject's request, though its corresponding conditions must be met.

**"Every sales outreach before signing is pre-contractual."** Incorrect. Proactive outreach by the organization differs from a step genuinely requested by the individual.

**"A vendor contract is enough to use contractual basis for customer data."** Not automatic. Must distinguish relationships with data subjects, party roles, and processing purposes.

**"Data needed during delivery is needed forever afterward."** No. Purpose and retention limits must be evaluated by data type, obligation, and stage.

**"With a contractual basis, no notice or security is needed."** False. Transparency, minimization, rights, sharing, protection, and deletion remain independent requirements.

**"Withdrawing marketing consent cancels ongoing transactions."** Cannot be assumed. Must distinguish purposes, lawful bases, and conditions of each right under applicable law.

**"Encrypting information is enough."** Encryption protects one security aspect; it does not prove an activity is necessary for a contract.

**"One record can only have one lawful basis across all fields and purposes."** Not necessarily. Analyze each activity and obligation to avoid mixing transaction profiles with advertising or statutory record retention.

## 20. Self-Check Questions

1. An e-book store app asks for a physical shipping address when customers download e-books. Apply the necessity test to see if a contractual basis can be invoked for that field.
2. A user proactively asks for an installation quote, yet the system demands date of birth and contact list access. What must be substantiated before collecting them?
3. A SaaS vendor has a contract with Enterprise A and wants to use A's customer data to train a shared model. Why is the contract with A insufficient to conclude a contractual basis for the individuals?
4. A customer declines personalized ads yet still wants purchased orders delivered. Which processing flows must be separated?
5. A business retains payment data and activity logs for years after a customer cancels service. Under which purposes and conditions should they be classified?
6. Can one conclude "necessary for the contract" solely because a data field is marked `required` in a form? What evidence matters more?
7. When a system switches from home delivery to in-store pickup, what changes in the data matrix, necessity test, and API?

**Analysis guide:** For each scenario, follow the chain: **relationship with data subject → commitment or pre-contractual request → purpose → processing operations and data fields → objective necessity → less data alternative → legal basis/conditions → notice, sharing, retention, rights, and verification**.

## Conclusion

**Processing for the performance of a contract** is a conditional lawful basis in frameworks that recognize it; it is not a blanket right to process arbitrary data because a user registered or accepted terms. The core of the assessment is the **substantive link between the commitment to the individual, the processing purpose, and the objective necessity of each activity**. For pre-contractual steps, one must also verify that the step was requested by the individual concerned and is necessary to fulfill that request.

Good practice does not stop at labeling "basis: contract" in documentation. Organizations must **collect the minimum data needed to meet the purpose, ensure transparency, segregate secondary purposes, govern processors and recipients, bound retention durations, handle data subject requests, and assess impacts where appropriate**. When these decisions are embedded into forms, APIs, data contracts, access controls, testing, and change workflows, **Privacy by Design** protects privacy throughout the entire personal data lifecycle.
