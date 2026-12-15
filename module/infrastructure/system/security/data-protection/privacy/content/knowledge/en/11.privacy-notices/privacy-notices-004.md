# Data Recipients and Sharing Activities

> **Chapter:** Privacy Notices  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Identify parties that may receive personal data, clearly describe to whom data is shared, for what purposes, and under what conditions; translate privacy notice disclosures into verifiable sharing flows, contracts, and technical controls.

When placing an order, a customer provides a name, phone number, address, and transaction details to a store. The store may use a shipping carrier, payment platform, infrastructure provider, and email delivery service. Additionally, the website may embed analytics tools or advertising SDKs that automatically send events to another company. The customer’s question is very specific: **Who receives my data and what can they do with it?**

If a notice merely says “We may share information with trusted partners to improve our services,” readers cannot tell which recipient is needed to deliver the order, which analyzes behavior, whether data is passed onward to subcontractors, or what happens if the customer declines an optional purpose. Conversely, a long notice listing every technology without explaining **purposes, data categories, and roles** is not necessarily transparent either.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, this lesson connects recipient and sharing disclosures with **purpose specification, collection and sharing minimization, Privacy by Design, data subject choices and rights, vendor management, retention, deletion, and privacy impact assessments**.

> **Legal Scope Note:** Terms such as “recipient,” “controller,” “processor,” and “third party,” as well as mandatory notice content, rights to know recipients, and data transfer conditions, can vary across legal systems. This lesson uses familiar terminology from data protection frameworks, including GDPR, to guide thinking. **Do not assume GDPR applies in Vietnam or that one notice template satisfies every country.** In practice, check applicable laws, actual operations, organizational policies, and legal/privacy counsel assessments.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data recipients**, **processors acting under instructions**, **independent controllers**, **joint controllers**, and **subprocessors** for a specific activity.
2. Recognize activities involving **sharing, granting access, forwarding, publishing, or exposing data to other parties**, including via APIs, SDKs, SaaS, exports, and manual workflows.
3. Build a **data category – source – purpose – recipient – processing basis/conditions – location – retention – rights** matrix.
4. Draft understandable notice sections on **recipient categories and each sharing purpose**, avoiding overly broad or misleading wording.
5. Determine when to notify, review, or update disclosures upon adding vendors, purposes, data categories, or transfer flows.
6. Design technical and procedural controls so data **reaches only authorized recipients and includes only necessary fields**.
7. Use a recipient map to support data subject rights requests, data deletion, impact assessments, and misdirected-sharing incident response.

## 2. Understanding “Data Recipient” Correctly

### 2.1. Who Is a Recipient?

In practical terms, a **data recipient** is an individual, organization, system, or unit to which personal data is disclosed or that has the ability to access data in a specific activity. A recipient may:

- Be sent data directly via an API or file.
- Receive access to a system or dashboard.
- Receive an event via a queue, webhook, or SDK.
- Access data while providing infrastructure, technical support, or operational services.
- Receive information actively made public by users or the organization.

Under specific laws, the definition of “recipient” may encompass parties with varying roles and include certain exceptions. Therefore, **do not equate “recipient” with “third party” or “processor.”**

### 2.2. Distinguishing Common Roles

| Role | Criteria to Examine | Analysis Example | Notes |
| --- | --- | --- | --- |
| **Data controller** | Determines the essential purposes and means of processing under the relevant legal framework | Store decides to collect info to sell and deliver products | Role attaches to an activity, not just an organization name |
| **Data processor** | Processes data on behalf of and under appropriate instructions of the controller | Vendor operates a storage system under instructions | Must check actual behavior and service scope |
| **Independent controller** | Independently determines essential purposes/means for its own activity | A partner uses data for its own purposes under valid conditions | May carry separate transparency, rights, and legal basis duties |
| **Joint controllers** | Together determine essential purposes and means of an activity | Two organizations jointly define a program’s purpose and data processing | Do not infer solely from two parties cooperating |
| **Subprocessor** | Performs part of processing along the instruction chain through a processor | Infrastructure unit used by a processor to store data | Must verify usage conditions and chain of obligations |
| **Recipient** | Disclosed/supplied data or given access in an activity | Carrier receives delivery fields; analytics platform receives events | This is the “who receives” lens; legal role needs further determination |

For example, a shipping carrier may execute multiple stages under different conditions and may hold independent obligations or decisions. Do not automatically label **every carrier** a “processor,” nor call **every cloud provider** an independent controller.

### 2.3. Are Internal Employees “Recipients”?

An employee granted permission to read customer records within the same organization is not necessarily an independent “recipient” under the legal definition being examined. However, internal access must still be governed: **who accesses, why, to what scope, and whether data moves to a different purpose**.

A privacy notice may describe **authorized departments or personnel categories** when needed for transparency, yet should not replace legal role analysis with a list of every employee. Clearly distinguish **parties required to be disclosed by law** from **identities requiring access control in the system**.

### 2.4. “Third Party,” “Partner,” and “Vendor” Are Not Precise Enough

Words like “partner” or “vendor” reflect commercial relationships, without telling whether an organization receives data for which purpose. Two partners both called “technology services” can differ vastly:

- One sends order confirmation emails under instructions.
- One analyzes user behavior and uses data to deliver reports.
- One advertising party may combine signals under its own conditions.

Notice descriptions must help affected individuals **distinguish processing nature and recipient scope**, without hiding disparate purposes under one broad label.

## 3. Data Sharing Is Not Only Sending Files

### 3.1. Common Sharing Mechanisms

| Mechanism | Examples | Points to Verify |
| --- | --- | --- |
| **API or webhook** | Sending shipping details, receiving status updates | Endpoint, owner, field list, authentication, logs, and purpose |
| **SDK / tracker** | App sends usage events to analytics or ad platforms | Actual payload, auto-collected metadata, SDK load timing, user choices |
| **SaaS / cloud** | CRM, customer support, hosting, payment processing | Role, access rights, processing location, subprocessors, and further-use terms |
| **Queues and events** | Event bus broadcasting events to multiple consumers | Who subscribes, data in messages, retention period, and replay |
| **Exports / batch** | CSV sent to service providers or departments | Source, recipient list, excess fields, file deletion deadline |
| **Direct access** | Partner account viewing a dashboard or data warehouse | Granted permissions, purpose, access history, and download capability |
| **Email or share links** | Staff emailing customer lists to a provider | Correct recipient, link permissions, encryption, lingering copies |
| **Public disclosure** | User enables a public profile or leaderboard | Viewer scope, duration, search indexing, and resharing |
| **Requests from authorities** | Providing records per a valid request | Verify authority, scope, basis, and notice obligations/exceptions |

A flow can exist **without any exported file or long-term stored data**. For instance, an SDK accessing device information and sending requests to an external server is still an activity needing inventory.

### 3.2. “View-Only” Is Still Data Access

If a provider is granted read-only access to a customer dashboard, examine whether that access allows viewing, querying, screenshotting, downloading, or combining information. “No file was sent” cannot be treated as “no sharing occurred.”

Conversely, the fact that a system has a network connection to a vendor does not prove all personal data was shared. Verify **what information is actually accessed or transmitted** as well as what is reachable by configuration.

### 3.3. Sharing for the Initial Purpose Differs From Onward Sharing

Example: a store passes an address to a shipping carrier to deliver one order. That purpose differs from:

- The carrier using customer addresses to build its own marketing list.
- An analytics party combining addresses with identifiers across services.
- A vendor passing data to another company to train models.

Each onward use or transfer must have its own **purpose, party roles, and processing conditions** determined. Do not assume that receiving data to complete one job permits all subsequent purposes.

## 4. Why Notify About Recipients and Sharing?

### 4.1. What Do Affected Individuals Need to Understand?

Transparent information about recipients helps individuals:

1. Know **whether data leaves the organization they are interacting with**.
2. Understand which recipients or **recipient categories** relate to each purpose.
3. Assess which data is sent and whether it is excessive.
4. Understand choices or rights tied to the sharing activity.
5. Know who may need to coordinate when they request access, correction, deletion, or restriction.
6. Understand key elements of transfers to other processing regions when law requires.

A notice is a tool to **explain the truth about data processing**, not a broad license allowing an organization to freely use or sell data just because it wrote “may share.”

### 4.2. User Perspective Example

If a store says: “We share necessary name, address, and phone number with the shipping carrier to deliver your order,” users can connect that to the order they placed.

If the store says: “We also send product-view events and device identifiers to advertising providers to personalize messages, subject to applicable processing conditions and choices,” users see this is a **different purpose**.

This distinction matters even when both flows share the same data transport infrastructure and run through one SDK or API.

### 4.3. Categories or Specific Recipient Names?

Some legal frameworks permit disclosing **recipients or categories of recipients** in certain contexts. For example, GDPR includes obligations regarding recipients/categories of recipients in disclosures to data subjects; specific access rights may pose different requirements than the initial notice.

Therefore:

- There is no universal rule that **writing only “partners” suffices**.
- Nor can one assert **individual company names must always be published in every notice** across every country.
- Check mandatory content, specificity level, rights request workflows, exceptions, and ability to fulfill duties under applicable law.

Even where law allows recipient categories, those categories must be **clear enough for individuals to understand function and access scope**. Labels such as “shipping carriers for orders,” “transactional email providers,” or “ad measurement providers for the stated purpose” are more useful than unexplained “trusted partners.”

## 5. Components to Consider in a Sharing Notice Section

A strong notice section should tie to facts of the actual activity:

| Component | Design Question | Illustrative Example |
| --- | --- | --- |
| **Purpose** | What task does the recipient use the data to complete? | Deliver orders, process payments, send notices, ad analytics |
| **Recipient / category** | Who gets access, and in what role? | Shipping carrier selected for the order |
| **Data categories** | Which fields or data types are shared? | Order ID, recipient name, address, necessary contact channel |
| **Conditions / basis** | On what ground does the activity rest, and what choices exist? | Evaluated by service, purpose, and applicable law |
| **Usage scope** | Does the recipient use it only for the assigned task or its own purposes? | Only to process the delivery request within defined scope |
| **Onward transfers** | Are there subprocessors or other subsequent recipients? | Infrastructure providers supporting the recipient’s service |
| **Processing location / international transfer** | Is data transferred to or accessed from another region? | Verified processing locations/regions |
| **Retention and deletion** | How long does the recipient keep it; who requests deletion? | Per approved schedule and related obligations |
| **Rights and contact** | Where can individuals inquire or submit requests? | Data subject rights contact channel |
| **Timing of notice** | Is info provided timely under law? | At collection, prior to new sharing when needed, or per statutory terms |

Not all information must fit inside **one sentence or one screen**. Layered layouts, detail links, or recipient-category tables may be used, provided important content is not hidden and applicable mandatory requirements are met.

### 5.1. Stating “Which Data” Accurately

“Sharing account information” is too broad if a partner receives only recipient name and order ID. Conversely, “sharing email only” is false if an SDK simultaneously receives IP, device ID, URL, and behavioral events.

Check all of:

- Data **actively sent by the app** in payloads.
- **Metadata** generated when sending requests, such as IP address, device info, and timestamps.
- Data **self-collected by the provider** via SDK, cookies, or direct access.
- **Derived** data created from combining or analyzing.

Do not conclude data is anonymized merely because names were stripped or identifiers turned into codes. If codes can be linked back to an individual in real context, processing may still fall under personal data protection scope.

### 5.2. Stating “Who Receives” Accurately

A notice may use recipient categories, yet the internal catalog must know the **actual endpoints**: service name, organization, function, contract version, and related systems. If an affected person requests specifics provided for by law, the organization must be able to trace and answer accurately.

When changing a vendor, check whether the current recipient-category notice still accurately reflects operations and whether an update or supplemental notice requirement arises.

### 5.3. Stating “For What Purpose” Accurately

Purposes must be **specific**. For example:

- “The delivery carrier receives contact information and address to deliver the placed order.”
- “The transactional email provider receives the email address and required notification content to send order confirmations.”
- “The analytics platform receives the described usage events to measure feature effectiveness.”

A sentence like “We use information to provide and improve any current or future services” neither explains the purpose of each sharing flow nor validates further use.

## 6. Mapping Recipients From Real Data Flows

Notices should not be written solely by a content team bypassing technical architecture. To describe accurately, **discover systems and verify real recipients**.

### 6.1. Sample Diagram for an Order Journey

~~~~mermaid
flowchart TD
    A[Customer supplies data to store] --> B[Order app and API]
    B --> C[(Order database)]
    B --> D[Payment processing provider]
    C --> E[Minimal info for shipping carrier]
    C --> F[Transactional email service]
    B -. Measurement events under applicable conditions .-> G[Analytics platform]
    B -. Ad events if permitted .-> H[Advertising provider]
    C -. Recovery backups .-> I[Storage and backup infrastructure]
    E --> J[Delivery status feedback]
    J --> B
~~~~

The **dashed** arrows illustrate flows that may occur under separate purposes/conditions, not flows permitted to run by default. Nor does this diagram **claim** all payment platforms or infrastructure providers receive identical data; verify actual payloads, permissions, and configs.

### 6.2. Source – Data – Recipient – Purpose Matrix

| Source | Recipient / Category | Data to Verify | Intended Purpose | Transparency Checks |
| --- | --- | --- | --- | --- |
| Checkout | Payment system | Transaction ID, amount, payment info per integration | Process transaction | Recipient, role, data types, processing conditions |
| Order service | Shipping carrier | Order ID, necessary address and contact | Delivery | Field minimization, actual recipient, retention/deletion |
| Notification system | Transactional email provider | Email, relevant order status | Send confirmations and transaction updates | Separate transactional email from marketing |
| Web/app | Performance measurement tool | Error events or metadata per design | Operations/measurement | Verify SDK and actual data, corresponding basis |
| Web/app | Advertising platform | Identifiers/events per approved mechanism | Ad personalization or measurement | Independent purpose, choices, and sharing conditions |
| CRM | Support provider | Info needed to resolve support ticket | Handle customer requests | Access only relevant records; limit support scope |
| Database | Backup infrastructure | Protected data copies | Recovery and service continuity | Permissions, processing location, retention schedule, restoration |

The diagram and table reflect **examples to investigate**, not default behavior for every store. Unverified rows must be marked **unverified**, never put into a notice as confirmed fact.

### 6.3. Destinations Often Overlooked

- CDNs, reverse proxies, WAFs, and error-monitoring systems may receive URLs, IPs, headers, or request fragments.
- Analytics and advertising SDKs may automatically transmit device info immediately upon initialization.
- Log/trace stores may retain payloads or tokens unless configured for data minimization.
- Support providers may hold view permissions over records via admin accounts.
- Queues, dead-letter queues, CSV export jobs, and shared folders may store copies.
- Partners may use **subprocessors** or open operational access from other regions.
- Staff may manually send reports via email outside the primary integration flow.

Cross-check design docs, API/SDK configs, vendor lists, contracts, IAM permissions, export schedules, operator interviews, and **inspected traffic in authorized environments**. Do not treat a single scan showing no connections as absolute proof that no sharing occurs.

## 7. Notice Samples: From Vague to Concrete

### 7.1. Overly Broad Wording

> “We may share your personal data with business partners, affiliates, and trusted providers for business operations, service improvement, and other purposes.”

**Problems:** Readers cannot tell what functions the recipient groups perform, what data categories are shared, which purposes are independent, whether ad tools exist, or how to exercise related rights.

### 7.2. Clearer Structured Sample

> **Sharing information when fulfilling orders:** When you place an order, we provide the selected delivery carrier with information needed to deliver the order, such as reference code, recipient name, delivery address, and appropriate contact method. Providers supporting payment and transactional notifications may receive information necessary for each service.  
>
> **Analytics and advertising tools:** If we use these tools, a separate notice will describe purposes, data categories or events, recipients or recipient categories, choices, and corresponding processing conditions. Activities requiring prior consent will not be activated before a valid choice is made.  
>
> **Your rights:** You can view information about processing activities and submit requests via the channels provided in the privacy notice. Scope of rights, conditions, and exceptions depend on applicable law.

This is a **learning wording sample**, not an approved policy. Do not use it verbatim if the organization lacks corresponding sharing mechanisms, bases, rights, or channels. For example, if an ad platform operates under a mode other than consent, present the actual processing basis/conditions rather than assuming all use consent.

### 7.3. Recipient Category Table in a Notice

Another presentation format:

| Recipient Category | Sharing Purpose | Data Categories | Privacy Notes |
| --- | --- | --- | --- |
| Shipping carriers | Deliver orders per customer selection | Order ID, necessary delivery info | Only when delivery activity occurs |
| Payment providers | Complete transactions | Transaction and payment info per integration | Describe role and independent processing if any |
| Infrastructure providers | Hosting, backup, service continuity | Data processed in infrastructure within service scope | Access controls and subprocessors |
| Customer support services | Resolve customer inquiries | Records necessary for specific ticket | Case-scoped access limits |
| Measurement/analytics services | Evaluate described metrics or activities | Minimized events/metadata per purpose | Check actual collection sources and processing basis |
| Advertising partners, if any | Ad delivery/measurement for separate purpose | Specifically described data and identifiers | Requires separate evaluation of conditions and choices |

The table should **accompany** other notice sections: purposes, bases, retention, rights, data transfers, and contact methods. Do not treat a “data categories” column as sufficient to replace all other statutory disclosures.

## 8. Timing and Placement of Disclosures

### 8.1. Point-of-Collection Notice

When an individual enters a delivery address, a short note right at the shipping step helps them understand that details will be passed to the carrier. The detailed policy can supplement recipient categories and required disclosures.

For other activities like advertising, behavioral sharing, or sending data to external providers, check the **timing required to provide info or obtain consent/establish choices** under applicable law.

Notifying after the flow has started may fail to resolve compliance issues if law requires disclosure or meeting conditions prior to processing.

### 8.2. Indirectly Received Data

Not every organization collects information directly from data subjects. For instance, a service provider may receive records from partners, employers, or enterprise clients. Determine:

- Who is the controller for receiving and using the data?
- Where did the data come from, and what information have affected individuals already received?
- Who is responsible for supplemental notice, and when?
- Are there rules on exceptions or how obligations are fulfilled when data comes from another party?

Transparency requirements cannot be bypassed with the excuse “a partner sent the data.” Notice responsibility and deadlines **must be examined by role and applicable law**, not inferred from how data entered the system.

### 8.3. Layered Notices

A presentation flow may consist of:

1. **Short info at the relevant moment:** “This address will be provided to the carrier delivering your order.”
2. **Recipient-category table:** Purposes, data types, and recipient functions.
3. **Details on demand:** Additional info on providers, data transfers, durations, rights, and proper contacts.

Layering helps readability, yet **important information must not be made hard to find**, lack working links, or appear only after processing has begun.

### 8.4. Appropriate Language and Accessibility

Notices should use words understandable to real user groups, consistent layout and navigation, text readable by assistive technologies, and choices stated clearly in relevant places.

A long policy packed with legal or technical jargon does not automatically guarantee transparency. Test whether users can answer: **“Who receives my data and for what?”** after viewing the interface.

## 9. Internal, Intra-Group, and Public Sharing

### 9.1. Across Internal Departments

Support teams may need order status; shipping teams need addresses; accounting needs transaction records. There is no default reason for every department to view full personal profiles.

For governance, define **role-based access purposes, hierarchical permissions, and export limits**. For the notice, the level of detail on departments and activities depends on legal duties and contextual transparency, without necessarily listing every internal user.

### 9.2. Across Companies Within the Same Group

“Same corporate group” does not automatically mean “same controller” or “no sharing.” If multiple legal entities participate, assess roles, purposes, and transfer conditions among them.

For example, Company A processes orders for its customers while Company B wants to use purchase history to advertise different products. These may represent different purposes and recipients despite shared ownership; they must be analyzed and disclosed appropriately.

### 9.3. User-Initiated Public Data

A social network or learning platform may allow users to post profiles, comments, or results publicly. That must be described:

- Who can view: class group, anyone with a link, the entire Internet?
- Is data indexed by search engines or reshared?
- When switching from public to private, how does the system enforce it?
- Is information about other people included in content without an appropriate basis?

**Users posting content themselves does not grant the organization permission to make data public for every other purpose**, nor does it guarantee all copies saved by others can be completely deleted. Be transparent about technical limits and statutory duties.

## 10. Onward Sharing and Provider Chains

### 10.1. Why Look Beyond Direct Recipients?

Example: a store uses CRM A. CRM A uses infrastructure provider B and support service C. When data flows through that chain, understand:

- Each organization’s role and processing-instruction relationship.
- Which parties can access data and for what purposes.
- Whether any party has rights to use data for its own purposes.
- Whether bindings exist on security, subprocessors, provider-chain changes, retention, and deletion.
- Where data is stored or accessed administratively.

Not every subprocessor must be named in every notice under every law, yet **the organization must still govern the processing chain** and provide information aligned with applicable obligations.

### 10.2. Checking Recipients’ Own Purposes

Key questions before sharing:

1. Does the recipient use data **solely to perform the assigned task** or also to improve its own service, train models, advertise, or create aggregated data?
2. Do those separate activities rest on appropriate legal bases and notices?
3. Can data categories be minimized, separated, or omitted?
4. Can the organization know and control whether the recipient transfers data onward to others?
5. Are mechanisms in place for exercising rights, incident handling, and data deletion upon termination?

Contract clauses like “partner may use data to enhance services” **do not automatically make every reuse appropriate**. Clarify actual behavior and corresponding legal conditions.

### 10.3. Periodic Vendor Reviews

A recipient map needs an owner, related notice section, contract, system list, access method, data scope, and verification timestamp. When a vendor changes architecture or adds a subprocessor, review impacts on notices, rights, and safeguards.

Do not merely update an “approved vendor” list and assume every connection sends only the right data. **The approved list and actual payloads must match.**

## 11. Cross-Border Data Transfers

### 11.1. Storage Location Is Not the Whole Story

A service may store data in one region yet have support teams elsewhere accessing remotely, backup copies in another region, or subprocessors in a third country.

When reviewing, ask:

- Where is data stored or processed?
- Is there remote administrative, technical support, or analytics access from elsewhere?
- Are copies, logs, queues, or backups replicated to another region?
- What are sender and recipient roles, transfer conditions, and applicable safeguards?
- Is legally required international transfer information properly disclosed?

### 11.2. Do Not Equate “Transfers Occur” With “Transfers Are Permitted”

Writing in a notice “data may be transferred abroad” **does not automatically satisfy all legal conditions for data transfers**. Depending on law, assessments, safeguards, procedures, or other duties may be required. Conversely, one cannot conclude all cross-border transfers are prohibited.

Notices must reflect **actual data paths**; satisfying transfer conditions is a related workstream that cannot be replaced by a generic sentence.

### 11.3. Updating When Processing Locations Change

Switching vendors, adding storage regions, changing remote access, or swapping analytics tools can trigger re-review obligations. Include a location and processing-scope check in change management before systems automatically transmit data.

## 12. Limiting Sharing Through Privacy by Design

Writing an accurate notice is necessary but **insufficient**. The system must enforce the defined, permitted sharing scope.

### 12.1. Minimal Sharing

Before each API or export file, ask:

1. Does the recipient need personal data at this level of identifiability?
2. Can a **reference ID**, status, or aggregated data be passed instead of a full profile?
3. Can granularity of address, time, or location be reduced?
4. Does the recipient need continuous access or only for the duration of performing a task?
5. Will the system automatically send new fields when internal schemas change?

For instance, on a shipping update webhook, internal systems may only need **event ID, order reference, and delivery status**, without receiving the entire recipient profile back.

### 12.2. Specific Controls

| Measure | Effect | Must Test |
| --- | --- | --- |
| **Field allowlist** | Sends only data approved per purpose/recipient | Adding internal fields does not silently expand partner payloads |
| **Service authorization** | Limits accessible systems and specific resources | Partner tokens/roles cannot read other customers’ data |
| **Auth and channel protection** | Prevents unauthorized access, spoofing, or tampering in transit | TLS, certificate validation, endpoint auth, replay protection where appropriate |
| **SDK controls** | Limits automatically sent events and metadata | Requests before/after choice, after withdrawal, and after SDK updates |
| **Export limits** | Prevents downloading or sending large customer lists beyond need | Permissions, quotas, approvals, labels, and link expiration |
| **Preventing data in logs** | Reduces out-of-band copies | No tokens, sensitive content, or full payloads logged |
| **Per-recipient retention** | Prevents holding data beyond purpose or duty | Logs, caches, queues, backups, vendor-held data |
| **Audit and alerting** | Detects out-of-catalog sharing | New destinations, increased fields/volume, new permissions |

### 12.3. TypeScript Example: Do Not Send the Entire Customer Profile

~~~ts
type CustomerProfile = {
  customerId: string;
  email: string;
  phone?: string;
  deliveryAddress?: string;
  birthDate?: string;
  loyaltyScore?: number;
  browsingHistory?: string[];
};

type DeliveryDisclosure = {
  orderReference: string;
  recipientPhone: string;
  deliveryAddress: string;
};

function prepareDeliveryDisclosure(
  orderReference: string,
  customer: CustomerProfile
): DeliveryDisclosure | null {
  if (!customer.phone || !customer.deliveryAddress) {
    return null;
  }
  // Construct a new allowlisted object instead of sending CustomerProfile directly.
  return {
    orderReference,
    recipientPhone: customer.phone,
    deliveryAddress: customer.deliveryAddress
  };
}

// Only call the approved partner API after verifying the order,
// delivery method, and processing conditions.
// Do not log raw payloads and do not attach advertising
// or purchase history data to the request.
~~~

This is only a technical example of **minimization when sharing**, not a complete codebase or conclusion that those three fields are always required for every shipping service. Production systems must authenticate orders, authorize callers, protect connections, verify recipients, check fields per delivery method, and handle errors safely.

### 12.4. “Not Selling Data” Does Not Mean “Not Sharing”

An organization may not sell data yet still use SaaS, share via SDKs, publish certain info, or grant access to vendors. If a notice writes “we do not share data with any party” while such flows exist, review accuracy.

Conversely, “sell” or “share” carry **specific legal definitions in certain jurisdictions**; do not casually treat the two terms as identical in every context. Notices must express things according to law and reality, not use marketing messaging in place of a recipient inventory.

## 13. Data Model for Recipient Governance

To keep notice content updatable, maintain a structured catalog for each **data provisioning activity**. Real customer identifiers need not be placed inside that catalog.

### 13.1. Recommended Fields

| Governance Field | Meaning |
| --- | --- |
| `flow_id` | Unique ID of the sharing flow |
| `purpose` | Specific business purpose |
| `source_system` | Sending system |
| `recipient_name` / `recipient_category` | Actual recipient and category described in the notice |
| `recipient_role` | Analysis of recipient’s role in the activity |
| `data_categories` / `allowed_fields` | Data categories or fields actually transferred |
| `transfer_method` | API, SDK, file, access right, webhook |
| `processing_conditions` | Legal basis and processing conditions to satisfy |
| `purpose_notice_reference` | Notice version related to the purpose/flow |
| `locations` | Verified processing/storage/access locations |
| `onward_recipients` | Known subprocessors or onward sharing flows |
| `retention` / `deletion` | Retention schedule and deletion mechanism per party |
| `rights_contact` | Point of contact to coordinate individual requests |
| `evidence` | Reference to contract, schema, config, or test result |
| `owner`, `last_verified`, `status` | Maintainer, timestamp, and confidence state |

### 13.2. Illustrative YAML

~~~yaml
flow_id: "fulfillment-to-carrier"
purpose: "Deliver order to customer-chosen location"
source_system: "order-service"
recipient_name: "Order-approved shipping carrier"
recipient_category: "Shipping carriers"
recipient_role: "To be determined per activity and applicable law"
transfer_method: "HTTPS API"
data_origin: "Information provided by customer when ordering delivery"
allowed_fields:
  - "orderReference"
  - "recipientName"
  - "recipientPhone"
  - "deliveryAddress"
excluded_fields:
  - "birthDate"
  - "loyaltyScore"
  - "browsingHistory"
processing_conditions: "Per approved purpose record and processing basis"
purpose_notice_reference: "Delivery section in current notice version"
processing_locations: "Unverified in example"
onward_recipients: "Check subprocessors if any"
retention: "Per approved retention schedule and obligations"
deletion: "Per coordination workflow with recipient"
rights_contact: "Operator privacy contact"
evidence:
  - "Controlled data contract / API schema"
  - "Actual payload test results"
owner: "Order operations team"
status: "illustrative_not_verified"
last_verified: "Not yet technically verified"
~~~

This is a **learning template**, not real data and cannot be used verbatim as proof of compliance. Replace with actual recipients, roles, processing records, locations, and verification results of the real system. The `status` field inside the **catalog template within this lesson** merely describes the illustrative state of the flow, completely distinct from the completion status of this lesson file.

## 14. Syncing the Notice With System Reality

### 14.1. Evidence Sources

Do not only ask “who is named in the contract?” Cross-check:

- Vendor lists and vendor management records.
- API schemas, service accounts, endpoints, and webhook configs.
- Lists of SDKs, third-party scripts, tracking tags, and cookie configs.
- Event bus configs, consumers, ETLs, exports, and analytics tools.
- IAM roles, dashboard permissions, support user groups.
- Storage regions, backups, and declared subprocessor lists.
- Manual flows via files, emails, or share links.
- Network traffic in authorized environments and **data-minimized** sample events.

Policy docs may be outdated or overly broad while real systems change after one SDK update. Conversely, a vendor in a contract may not actually receive data in every environment. Distinguish **access capability, planned flows, and verified flows**.

### 14.2. Linking Notice Versioning to Technical Changes

When adding, changing, or removing a recipient, clarify:

1. Does the purpose change or does a new purpose emerge?
2. Do data categories or granularity change?
3. Does the recipient have an independent role, reuse rights, or new subprocessors?
4. Do processing locations and transfer conditions change?
5. Does the change trigger notice duties, new choices, or a PIA/DPIA?
6. Do retention limits, individual rights, and deletion workflows change?
7. Where must the notice be updated, from when, and do technical release gates block the flow before approval?

A notice should not list an **unverified** recipient as a definitive fact. When information is missing, record it internally and assign who must supply it before release.

### 14.3. Overall Change Process

~~~~mermaid
flowchart TD
    A[Proposal to add or change sharing flow] --> B[Define purpose and minimal data]
    B --> C[Analyze recipient, role, and onward processing]
    C --> D[Assess legal conditions, contracts, and risks]
    D --> E[Reconcile notice and rights/choices]
    E --> F{Relevant conditions met?}
    F -- No --> G[Adjust or halt proposal]
    F -- Yes --> H[Approve data contract and configuration]
    H --> I[Test payload and access permissions]
    I --> J[Update catalog, notice, and verification date]
    J --> K[Post-release monitoring and change review]
~~~~

The diagram illustrates a governance process. Mandatory notice or assessment steps must be sequenced **at the proper time under applicable law**, without assuming every change only needs publishing after deployment.

## 15. Recipients and Data Subject Rights

### 15.1. Right to Know About Sharing

In legal frameworks featuring the right to be informed and right of access, data subjects may learn or request information about **recipients or categories of recipients** under corresponding conditions. Content and specificity may differ between a general notice and an access request response.

The organization must be able to answer:

- Which processing activities relate to the requester?
- Which personal data categories were provided?
- Which recipients or recipient categories are involved, within legally required scope?
- What are the corresponding purposes, durations, and processing conditions?
- Was any data received indirectly or transferred to other regions?

To respond accurately, do not rely solely on one sentence in a policy; be able to look up **the flow catalog and applicable evidence per record when needed**.

### 15.2. Rights to Rectification, Deletion, Restriction, and Choice Withdrawal

When an individual makes a valid request, the organization must identify **which recipients received the relevant data**, and whether there is a duty to notify or coordinate with those parties.

For example, a customer updates their address before an order ships. The system may need to update the shipping carrier within business scope. When an individual withdraws consent for a marketing purpose, flows to the corresponding provider may need to stop and shared data handled per applicable conditions.

Do not assume every deletion request is absolute or every transferred copy can be deleted instantly. Recordkeeping obligations, technical limits in backups, or legal exceptions may exist. Be transparent about **what was done, not done, and valid reasons**.

### 15.3. Tracing Without Creating Excessive New Data Stores

To know which party received a person’s data, metadata may be needed on:

- Flow ID and corresponding recipient.
- Data categories transferred.
- Relevant timestamp or business event.
- Status of rights-handling requests.

It is not necessary to keep **full copies of personal payloads** inside sharing logs if reference IDs and minimal audit info suffice. Audit records also require appropriate access controls, retention limits, and protection.

## 16. Responding to Misdirected Sharing Incidents

### 16.1. Warning-Signal Scenarios

- Customer list emailed to the wrong external address.
- Employee shares a file with an overly broad “anyone with the link” setting.
- API integration sends birth date, tokens, and purchase history to a shipping carrier.
- SDK starts transmitting identifiers before processing conditions are met.
- Vendor grants access to unassessed personnel or subprocessors.
- Production data copied to testing outside controlled scope.

Improper sharing does not always carry identical risk levels. Investigate actual facts: **what data, where it went, who could access it, whether access occurred, and potential consequences**.

### 16.2. Response Workflow

1. **Contain:** Identify the flow, destination, data, timeframe, and involved systems.
2. **Stop continuation:** Pause problematic exports/SDKs/APIs, revoke affected links/permissions or secrets as needed.
3. **Preserve evidence:** Save configs, request IDs, access evidence, and necessary trails; do not indiscriminately purge logs.
4. **Assess impact:** Data categories, number of individuals, sensitivity, access/exploitation likelihood, and real risk.
5. **Coordinate:** Security, legal/privacy, business owners, recipient, and incident response team.
6. **Review notification duties:** Determine conditions, recipients, and deadlines under applicable law and contracts; do not apply one universal timeframe.
7. **Remediate:** Minimize fields, fix permissions, review contracts, handle copies, and test against recurrence.
8. **Update governance:** Correct the recipient map and notice if they failed to reflect reality; record lessons learned.

Distinguish **“could have been viewed”** from **“evidence of viewing or downloading.”** Missing logs do not prove zero access occurred; describe the certainty level of evidence accurately.

## 17. Privacy Impact Assessment of Sharing Activities

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** under frameworks with corresponding mechanisms may need consideration when planning data sharing in ways posing significant risk to individuals.

### 17.1. Signals Warranting Deep Review

| Sharing Scenario | Assessment Questions |
| --- | --- |
| Transferring sensitive data to multiple parties | Can recipients, field scope, or alternatives be reduced? |
| Sharing granular location/behavior | Could habits, health, or private relationships be inferred? |
| Recipient combines multiple sources | Could unexpected new profiles form or significantly affect individuals? |
| Recipient uses data to train models | What are purpose, source, data types, memorization/inference risks, and processing basis? |
| Sharing data of children or vulnerable groups | Are safeguards, rights, and disclosures contextually appropriate? |
| Transfers across multiple jurisdictions | Are there additional duties and differing rights enforcement risks? |
| Granting broad access to a data warehouse | Who can read, join, or export data; is monitoring in place? |
| Unclear subprocessors or retention | Can we demonstrate accountability and execute deletion or incident response? |

Assessment records should indicate **sharing purpose, data, recipient roles, necessity, processing conditions, origin, onward-use likelihood, impacts, minimization options, and safeguards**. Mandatory PIA/DPIA criteria and exact content depend on applicable law.

### 17.2. Assessing Transparency Too

An activity may be well protected technically yet have a notice that misleads users into thinking data never leaves externally. Conversely, a clear notice sentence does not replace limiting permissions or verifying necessity. Assessments must inspect **both descriptive wording and how data actually moves**.

## 18. Practice Scenarios

### Scenario A — Shipping Partner Receives Full Customer Profile

A store sends the `CustomerProfile` object to its carrier, including address, phone, birth date, loyalty points, and purchase history. The notice only says “share information necessary for delivery.”

**Analysis:**

- The recipient is real, yet the data sent **exceeds what can be needed for delivery**.
- The notice fails to reflect transfer of excess fields.
- Risk increases across privacy, access control, retention, and incident handling.

**Remediation:** Build a data contract per delivery method; send only genuinely needed fields; review excess data already transferred and its handling at the partner; update catalog/tests. Do not choose “edit the notice to legitimize all fields” instead of minimizing data.

**Lesson:** Transparency and minimization must go together; stating a valid purpose does not permit sending unnecessary data.

### Scenario B — New Analytics Tool Added via Script

Marketing adds an analytics SDK via a tag manager. The SDK sends IP, device ID, URL, and product-view events to a provider absent from the catalog. The policy still says “we use internal tools for measurement.”

**Analysis:** Recipient and data path have changed; “internal” can mislead. Inspect actual payloads, measurement purpose, recipient role, processing basis, and opt-in/opt-out conditions where applicable.

**Remediation:** Pause or restrict the flow until assessed; inventory scripts/SDKs, test traffic, update recipient map and appropriate notice text; institute review before adding new tags.

**Lesson:** Technical tooling changes can introduce **new recipients** without touching backend code.

### Scenario C — SaaS Vendor Uses Subprocessor in Another Region

A CRM processes customer information under contract. The vendor announces it will move part of its infrastructure and support operations to another region while adding a subprocessor.

**Analysis:** Evaluate **actual roles, data and permissions of the new party, processing location, subprocessor terms, rights, retention limits, and data transfer duties**. Do not assume simply changing servers has no effect on the notice.

**Remediation:** Review agreements, real data, safeguards, and legal conditions; update catalog, notice, and related procedures per requirements; ensure coordination remains intact for individual rights requests or incidents.

**Lesson:** Recipient disclosures must be managed across the **processing chain**, not just the first vendor.

### Scenario D — User Asks Who Received Their Data

A customer requests to know which parties received their personal data. Support sends only a policy link stating generically “trusted partners”; nobody holds an actual list of recipients for the transaction.

**Analysis:** A policy link may not suffice to answer a specific rights request, depending on applicable legal duties. Without a catalog and traceability, the organization struggles to respond accurately, especially when users ask for specifics.

**Remediation:** Verify the request as needed; check flow catalog, real data, and related recipients; determine obligation scope, exceptions, and deadlines under law; reply with grounded facts while fixing the lack of traceability.

**Lesson:** Transparent notices must be backed by **verifiable proof and lookup capability for recipient details**.

### Scenario E — Customer File Emailed to Wrong Address

An employee exports a customer list for support handling and emails it to the wrong external address. The file contains names, phone numbers, and inquiry descriptions. Operations thinks data had “transport encryption” so there is no issue.

**Analysis:** Encryption in transit does not guarantee the **right recipient**. Determine whether the file can be opened, whether the recipient accessed or downloaded it, impact scope, and response duties.

**Remediation:** Prevent further spread, contact the recipient securely per process, revoke links/permissions if possible, preserve evidence, assess impact and notice duties; add export controls and recipient verification.

**Lesson:** Misdirected sharing is a privacy risk even when the email platform works properly.

### Scenario F — Unexpected Public Disclosure of Learning Progress

A learning platform displays a default-public leaderboard showing real names and course completion progress to everyone visiting. The privacy notice describes saving progress only “to support learning.”

**Analysis:** Saving progress to support learning differs from **publishing to everyone**. Determine public-sharing purpose, viewer scope, privacy-protective defaults, processing conditions, and ability to change settings.

**Remediation:** Check whether display names or aggregated outcomes can be used; assess privacy defaults and appropriate choices; explain clearly when users enable sharing, alongside retrieval and retention limits.

**Lesson:** A “recipient” can be **the general public**, not necessarily a contracted vendor.

## 19. Review Checklist for Recipient and Sharing Notices

| Review Question | Expected Evidence / Outcome |
| --- | --- |
| Is there an inventory of real recipients and appropriate categories? | Catalog with owner, role, systems, and verification status |
| Does each flow have a clear, specific purpose? | Purpose – data – recipient matrix |
| Which fields are actually sent? | Data contract, API schema, and payload checks |
| Are there uncataloged SDKs, scripts, tags, or trackers? | Loaded resource and network traffic checks on web/mobile |
| Is there sharing via exports, email, dashboards, and direct access? | Operational survey, permissions, and scheduled job review |
| Are controller, processor, independent controller, and subprocessor distinguished? | Analysis based on actual activity/contracts |
| Does the recipient have secondary-use purposes or onward sharing? | Terms, configs, and evidence of actual usage |
| Is data transferred to or accessed from other jurisdictions? | Processing location diagram and transfer condition assessment |
| Does the notice sufficiently explain recipient categories and purposes under applicable law? | Reviewed current notice |
| Do data types in the notice match outgoing data? | Comparison of notice against contracts and traffic |
| Are choices/notice duties enforced at the right time? | Pre/post-choice testing and release workflow |
| Are outgoing fields and recipient access restricted? | Allowlists, IAM, export limits, authorization tests |
| Are retention limits and deletion mechanisms defined per party? | Retention schedule, contracts, and confirmation workflow |
| Can individual requests regarding recipients and related rights be supported? | Lookup and rights-request response workflow |
| Can misdirected-recipient incidents be handled? | Runbook, contacts, and drill results |
| Are there new changes to vendors, SDKs, purposes, or processing locations? | Change control and notice versioning workflow |
| Are high-risk activities screened for PIA/DPIA? | Assessment records and approvers |

## 20. Confusions to Avoid

**“Sharing only happens when sending files.”** False. APIs, SDKs, dashboard access, public display, webhooks, and many other methods can also provide data to recipients.

**“Every recipient is a processor.”** False. Roles must be determined by actual purposes, means of processing, and applicable regulations.

**“Just writing ‘trusted partners’ is enough.”** Overly generic phrasing usually fails to help readers understand who receives data and why; verify the specificity required by law.

**“To be transparent, just list every vendor name without purposes.”** A list of names does not replace explaining data types, purposes, conditions, and related rights.

**“Not selling data means not sharing.”** Sharing can happen without payment, e.g., via shipping services, SaaS, or analytics.

**“Data is encrypted, so recipients don’t need to be disclosed.”** Encryption helps security, yet does not replace transparency obligations or evaluating disclosure of data to other parties.

**“Using an overseas cloud provider means all data naturally stays in one single country.”** Inspect actual infrastructure, copies, remote access, and subprocessors.

**“Having a vendor contract means the vendor can use data for any purpose.”** No. Contracts do not automatically validate all onward uses.

**“Dropping full names makes it anonymous—no sharing notice needed.”** Data may remain re-identifiable via IDs, IPs, location, behavior, or lookup tables.

**“Publishing a website notice suffices without checking real data.”** If systems changed SDKs or added fields, the notice may no longer be accurate.

**“Users consented to newsletters, so we can pass data to advertisers.”** Consent/choices must be examined per **purpose, scope, and applicable conditions**, never automatically extended to other recipients.

**“Only need to delete from the source database upon request.”** Recipient copies, logs, derived data, and provider chains may require handling per relevant obligations.

**“Sent to the wrong person over HTTPS, so it’s still safe.”** Encrypted channels do not prevent wrong destinations; respond based on data scope and actual access likelihood.

## 21. Self-Check Questions

1. A store sends addresses to a shipping carrier and product-view events to an ad tool. Why must the two recipients be described under separate purposes?
2. A company only writes “partners and affiliates” in its notice. What information must be gathered to improve transparency?
3. If a SaaS has a subprocessor in another region, what information and conditions need review?
4. A user asks which parties received their information. Why might having only recipient category names in the policy be insufficient for the response workflow?
5. An SDK sends device ID, IP, and URL while the notice states only “collects aggregated data.” How should that discrepancy be verified and fixed?
6. Learning progress data is public by default. Who can access it, and how does that differ from storing it privately in an account?
7. Why does “not selling data” not mean “no sharing”?
8. When a vendor adds a field to a webhook payload, which governance, technical, and notice items must be checked?
9. If an employee emails a customer file externally by mistake, does transport encryption eliminate wrong-recipient risk?
10. If a recipient proposes using received data to train its own model, which factors must be re-analyzed?

**Analysis Hint:** Always determine step by step: **data source → initial purpose → specific recipient → provided field types → role and onward processing → legal conditions → transparency and rights → retention/deletion → verification evidence**. Distinguish verified flows from merely proposed ones.

## Conclusion

**Data recipients and sharing activities** are an indispensable part of an honest, understandable privacy notice. Affected individuals need to know which parties or recipient categories their personal data may reach, for **what specific purposes**, within what processing scope, and what related rights or choices exist.

An accurate notice is not formed from wording alone. It must rest on **actual data flow maps, recipient role analysis, minimal data controls, contracts and provider chains, transfer assessments, retention limits, deletion mechanisms, data subject rights support, and change-review processes**. When public disclosures stay synchronized with APIs, SDKs, permissions, and operations, **Privacy by Design** protects privacy across the entire personal data lifecycle—even after information leaves the initial collection system.
