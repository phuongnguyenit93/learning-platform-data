# Data Transmission and Intake

> **Chapter:** Data Lifecycle  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Designing, operating, and controlling the **sending, transferring, receiving, and ingesting of personal data into systems** in accordance with defined purposes, necessary scope, security requirements, and privacy throughout the entire processing lifecycle.

When someone enters a phone number and address into a checkout form, that data may travel from the browser to the server, through a queue, into a database, be forwarded to a shipping carrier, and appear in logs across multiple systems. Data does not only need to be secure **while sitting in a database**. Every time data crosses a system boundary or reaches a new recipient, it creates decisions about **purpose, access permissions, minimal data, security, retention, and accountability**.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this lesson places data transmission and intake within the privacy protection chain: defining processing purpose, minimizing collection, transparent notice, Privacy by Design, managing sharing, retention, deletion, data subject rights, and privacy impact assessment. The goal is to be able to answer verifiably: **what data moved from where to where, why it was sent, who received it, who may use it, and what happens after intake**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data transmission**, **data intake/ingestion**, **data sharing**, **data synchronization**, and **inter-party data transfer** in a privacy context.
2. Draw data flow diagrams indicating starting points, endpoints, trust boundaries, controllers, and processors involved.
3. Identify mandatory questions before accepting personal data: purpose, source, appropriate processing basis, notice, field scope, and retention period.
4. Design technical controls for APIs, webhooks, file imports, queues, SDKs, and provider connections.
5. Recognize common incidents such as sending to the wrong recipient, transmitting excess fields, leaking data in logs, ingesting data without clear provenance, or duplicate transmissions.
6. Embed support for data subject rights, deletion, and impact assessments into the **design phase of transmission and intake flows**, rather than patching them in after data has proliferated.

## 2. What Are Data Transmission and Data Intake?

### 2.1. Distinguishing the Activities

**Data transmission** is sending or transporting information from one point to another—for example, a browser submitting a form to an API, a system pushing an event to a queue, a payment service sending a webhook, or an employee transferring a file to a partner.

**Data intake/ingestion** is the process by which a system or organization receives data and decides how to handle it next: identifying the source, checking intake permissions, validating structure, filtering unneeded fields, classifying, assigning purpose, storing, or rejecting. Receiving a packet over the network **does not mean the data has been validly accepted** for storage or use.

**Data sharing or disclosure** refers to making data accessible or receivable by another entity, system, or organization. This concerns **recipient scope and processing accountability**, even if technically it is just sending an API request.

**Data synchronization** is updating and reconciling state across multiple systems or copies, often repeatedly. This introduces distinct issues such as version conflicts, deleted data being recreated, duplicate transactions, or stale data continuing to be used.

| Activity | Example | Key Privacy Question |
| --- | --- | --- |
| Transmission | Sending shipping address from app to API | Is the channel protected? Are unnecessary fields placed in requests, URLs, or logs? |
| Intake | API receives profile and writes to order system | Are source, purpose, structure, intake permission, and data scope valid? |
| Sharing | Store forwards phone number to delivery partner | Who is the recipient, which fields are needed, what is it used for, and for how long? |
| Synchronization | CRM syncs customer info to support tool | Are updates, purpose limits, and deletion requests preserved across copies? |
| Bulk import | Staff uploads customer CSV into care tool | Are source, permitted scope, error records, and upload file deletion deadlines verified? |

A single activity can belong to multiple categories simultaneously. For example, a webhook from a partner is **transmission** on the sending side, **intake** on the receiving side, and potentially **sharing** between organizations.

### 2.2. Why Is This a High-Risk Point?

Transmission creates a **trust boundary**: data moves from one zone with specific access and governance rules to another. When crossing a boundary, both technical security and authorization to process the data must be verified.

Typical risks include:

- Sending data to the **wrong recipient**, wrong environment, or wrong provider account.
- Transmitting **too many fields**, including identifiers, locations, tokens, or form contents not serving the purpose.
- Recipients reusing data for **their own unreviewed purposes**.
- Data passing over inadequately protected channels, being spoofed, altered, or replayed.
- Personal data being written into **URLs, access logs, traces, error queues, dashboards**, or monitoring systems.
- Data arriving from unclear sources, lacking evidence of purpose or collection conditions.
- Deleted data being synchronized back from stale copies.

An encrypted connection can still transmit the wrong data to **the right server for the wrong purpose**. Therefore, **transport security** and **privacy suitability** are two requirements that must be assessed together.

## 3. Data Flow Map and Accountability Boundaries

Before designing endpoints or integrating providers, draw the **actual data flow**. The diagram should show where data originates, how it moves, temporary holding locations, receiving systems, copies, and parties capable of accessing it.

### 3.1. Illustrative Order Flow

~~~mermaid
flowchart TD
    A[Customer enters shipping info] --> B[Web or mobile app]
    B --> C[Order intake API]
    C --> D{Verify source, permissions, structure, and required fields}
    D -- Failed --> E[Reject or quarantine per policy]
    D -- Passed --> F[Order database]
    F --> G[Delivery request builder]
    G --> H[Send only required fields to shipping partner]
    H --> I[Delivery partner]
    I --> J[Status update webhook]
    J --> K[Authenticated webhook receiver]
    K --> F
    C -. Minimal operational metrics .-> L[Logs and monitoring with restricted access, retention limit]
    K -. Minimal operational metrics .-> L
~~~

This is a reference diagram. During implementation, actual flows from CDNs, proxies, WAFs, gateways, monitoring tools, queues, caches, and SDK providers must be added if they can receive personal data.

### 3.2. Minimum Description Table for Each Flow

| Information Field | What Must Be Recorded |
| --- | --- |
| **Sending source** | Which app, system, organization, department, or user generates the data? |
| **Receiving endpoint** | Which endpoint, system, recipient, and environment receives it? |
| **Purpose** | Why must it be sent; which business activity needs this data? |
| **Data types** | Field list; identifier types; sensitivity level; any tokens, financial info, or location? |
| **Roles of parties** | Who determines essential purposes and means; who processes on instruction; are there independent recipients? |
| **Processing conditions** | Appropriate processing basis, notice, choices, and constraints with the data source under applicable law |
| **Transmission/intake controls** | Authentication, authorization, encryption, integrity checks, schema, and field restrictions |
| **Post-intake data** | Where is it stored, in which table, who can access it, are copies or onward transfers created? |
| **Retention duration** | Retention limits for primary records, temp files, queues, logs, backups, and recipients |
| **Rights and incidents** | How to trace, rectify, restrict, delete, investigate incidents, and coordinate across parties |

**Role assignment per activity:** A provider may process data on a controller's instructions in one flow, yet hold a different role when independently deciding a separate processing purpose. Do not infer roles solely from contract titles or server locations.

## 4. Conditions to Define Before Sending or Receiving

### 4.1. Clear Purpose and Sufficient Scope

Before a system accepts additional data fields, ask:

1. Which **specific function or obligation** does this field serve?
2. Can the function be performed with **less data**, lower precision, or aggregated data?
3. Who needs access to this field in the sending and receiving systems?
4. Will the data be reused for other purposes after intake?
5. When is the data no longer needed, and from which copies can it be deleted?

For example, a delivery service needs the recipient's name, address, and appropriate contact info to deliver an order. Sending **entire purchase history**, date of birth, or advertising IDs by default to a shipping partner is usually hard to justify as necessary for this purpose.

### 4.2. Verifying Provenance and Intake Authorization

Not all data delivered to an API or upload folder should be treated as "data already cleared for use." One must examine:

- Does the data come from the **data subject**, employees, partners, or a third-party imported dataset?
- Who is responsible for prior collection, notice, and data transfer conditions?
- Is the intake scope within the defined purpose and permitted under applicable regulations?
- Are there restrictions for children's data, sensitive data, employment-related data, or data from another jurisdiction?
- Can the source demonstrate the contract, processing instructions, or sharing conditions it claims?

**The validity of a data source** cannot be inferred merely because a partner signed a general agreement or said "it's our data." If source and processing conditions are unclear, **pause ingestion into production purposes** and escalate to the responsible contact for clarification; do not forward arbitrarily.

### 4.3. Transparency and Data Subject Rights

Receiving data from another party does not automatically remove obligations regarding transparent information or individual rights. Depending on regulations and actual roles, determine who is responsible for providing information on purposes, data categories, recipients, retention periods, request channels, and related rights.

Rights such as being informed, access, rectification, erasure, restriction/objection to processing, or withdrawal of consent (where applicable) must be supported by traceable processes across the receiving system and shared parties. Specific conditions, exceptions, and deadlines depend on applicable law.

### 4.4. Transferring Data Across Organizations and Jurisdictions

When data is transferred to providers, group companies, or data centers in another region, distinguish:

- **Where data is stored and processed** in practice, including copies and administrative access locations.
- **Legal roles** of each party in the activity.
- **Transfer and processing conditions** under applicable laws, contracts, industry rules, and policies.
- **Ability to fulfill rights, audit, respond to incidents, and delete** at the recipient.

No single criterion or document applies to every cross-border data transfer scenario. Flow owners need to coordinate with legal/privacy contacts when jurisdictional scope is complex or changes.

## 5. Protecting Data in Transit

Technical measures help protect **confidentiality, integrity, and authenticity** as data traverses networks or moves between systems.

### 5.1. Channel Encryption and Endpoint Authentication

**TLS** protects network connections when configured and certificates are verified properly. For APIs carrying personal data, use HTTPS and configure protocols according to organizational security policy. For critical service-to-service connections, consider **mTLS** to authenticate both ends or equivalent service authentication mechanisms.

Keep in mind:

- TLS protects data **over a single connection hop**. If TLS terminates at a gateway, proxy, or load balancer, subsequent hops and temporary storage points still require separate evaluation.
- Never disable certificate verification just to "fix connection errors"; doing so can break server authentication.
- An encrypted channel does not guarantee the recipient is **permitted to use** the data for every purpose.
- A file sent over a secure channel but placed in a public folder upon receipt can still be exposed.

### 5.2. Authentication, Authorization, and Endpoint Restrictions

The server needs to know **who is sending** and **what actions the sender is allowed to perform**, not merely check for any arbitrary token. Common controls:

- Authenticate using appropriate mechanisms (short-lived tokens, service credentials, signing keys, or valid login sessions).
- Authorize by **action, resource, and resource owner**, especially for APIs ingesting or querying records of other accounts.
- Separate development, staging, production environments, and integration accounts per partner.
- Scope secrets tightly; support key rotation, permission revocation, and usage monitoring.
- Limit payload size, rate, connection count, and processing duration to reduce abuse and operational risk.

**Avoid placing secrets in URLs** whenever possible: query strings commonly appear in browser history, access logs, monitoring tools, or when copied. For auth tokens, protect both header values and logs capturing headers.

### 5.3. Integrity, Anti-Spoofing, and Anti-Replay

Transport encryption protects the connection hop, yet a webhook or event exchange flow also needs to verify that content **genuinely comes from a trusted partner**, **has not been altered**, and **is not replayed harmfully**.

Depending on the system, use signatures or MACs over request content, verify timestamps within an acceptable window, check nonces/event IDs, and enforce anti-replay rules. Use trusted libraries and secure key management rather than inventing custom signing algorithms.

**Note:** A valid signature only proves certain message properties per the signing mechanism. It does not replace checking whether the partner is authorized to send that data type, whether the data fits the purpose, or whether the sender has permission to create transactions for the associated account.

### 5.4. Files, Email, and Non-API Channels

Sending CSVs, spreadsheets, or documents via email, shared links, and SFTP remains personal data transmission.

- Verify the **exact recipient**, correct domain, correct environment, and permission scope of shared links.
- Extract only needed fields; do not include data from other customers.
- Choose organization-approved channels, protect files when needed, and control keys/passwords via appropriate channels.
- Set access expiration and delete intermediate files; review download, copy, or re-sharing settings.
- Retain minimal evidence of sending/receipt, avoiding screenshots or retaining full sensitive contents.

Password-protecting a file while sending the password in the same email, or creating an indefinite "anyone with the link" URL, often weakens control.

## 6. Controls at Data Intake Time

A good ingestion pipeline must **reject or isolate inappropriate data** before it blends into the main data store. This is where the Privacy by Design principle is enforced.

### 6.1. Sequential Control Steps

| Step | Check | Expected Outcome |
| --- | --- | --- |
| 1. Identify source | Sender, service, signature, sending permissions, and environment | Only approved sources may submit data |
| 2. Bound input data | Request/file size, format, content type, rate | Reduces overload risk and unexpected data intake |
| 3. Validate schema | Required fields, data types, valid values, schema version | Prevents malformed or ambiguous data causing processing errors |
| 4. Filter and minimize | Field allowlist; reject/strip unapproved fields | Prevents accidentally saving the entire input payload |
| 5. Check permissions and purpose | Account/partner permission to submit data, valid purpose | Prevents ingesting data beyond permitted scope |
| 6. Check consistency | Event ID, idempotency key, version order, timestamps | Prevents duplicate processing, backward updates, and recreating old data |
| 7. Classify, attach policy | Data category, access scope, retention limit, owning system | Governance rules exist from the moment of intake |
| 8. Controlled storage | Purpose-aligned store, authorization, appropriate encryption, audit | Protects data after acceptance |
| 9. Bounded error handling | Error codes, quarantine isolation, and purge deadlines | Avoids creating an unmanaged store of failed data |

**Schema validation alone does not solve every risk.** A structurally valid payload can still represent unnecessary collection or wrong-purpose transmission. Conversely, an invalid field should not be logged verbatim into error messages or logs.

### 6.2. Principles for Errors and Quarantine Zones

A system may need to keep some failed data for investigation or input correction. However, "quarantine" should not become an indefinite dumping ground for all rejected data.

The design must specify which error types permit saving raw records, who has access, whether reference codes or non-sensitive metadata can substitute, auto-deletion timelines, and how to prevent failed data from re-entering production unapproved. Error responses **must not disclose** other accounts' info or personal contents of existing records.

### 6.3. Preventing Duplicate Intake and Version Regressions

Webhooks, queues, and sync flows often redeliver messages when networks fail or systems retry. Design **idempotency** so processing the same event multiple times still yields the right business outcome.

For instance, a partner sends a "delivered" update twice. If the system uses an event ID and checks state, two deliveries should not create two payouts or two new recipient records.

With personal data, synchronization must also account for **deletions and updates**. An old record in a queue might arrive after a deletion request; if the system blindly "overwrites with latest arrival," deleted data risks reappearing. Versions, appropriate timestamps, tombstone/deleted-record policies, or state-respecting sync workflows are needed.

## 7. Common Transmission/Intake Flow Patterns and Controls

### 7.1. Web and Mobile Application APIs

At the API boundary, protect connections, authenticate users/apps, limit sizes, check object-level authorization, filter fields, classify data, and avoid logging sensitive payloads.

Example: an endpoint updating a shipping address must verify **the caller has permission to edit that specific order's address**. Having an order ID in the path does not grant access.

### 7.2. Partner Webhooks

Webhooks are typically **externally initiated pushes** into the receiving system. Verify messages per partner-supported methods, manage keys, prevent replay and duplicates, restrict fields, track contract versions, and verify data is used solely for the agreed purpose.

Example: a delivery status update only needs a properly mapped order reference, status, and timestamp. Do not ingest detailed driver profiles or other customers' lists from a partner's bloated payload by default.

### 7.3. Queues, Streaming, and Internal Events

An event bus typically replicates data to many consumers. Therefore, manage:

- **List of authorized consumers** and each consumer's usage purpose.
- Publish/subscribe permissions by topic, environment, and data type.
- Event schemas and versions; restrict adding personal fields to broad events.
- Retention limits, replay mechanisms, and dead-letter queues; govern failed records.
- Evidence of deletion-request handling, especially when consumers are paused or replaying historical data.

Broad business events like `user.updated` easily become a vehicle sending "the whole customer profile" to every system. It is usually better to define events and fields **tailored to recipient needs**, rather than broadcasting entire records.

### 7.4. Bulk File Imports and Manual Transfers

CSVs or spreadsheets risk containing hidden columns, malformed data, leftover records from other sources, or malware/dangerous files. Pipelines should verify sources, restrict file types, scan per policy, check schemas, sample under controlled access, detect out-of-scope data, log minimal errors, and delete raw files after a reasonable deadline.

Example: staff imports a newsletter subscriber list from a partner. Even if the file matches email/name structure, **conditions for receiving the data and using it for newsletter delivery** must still be clarified. A format-valid file does not prove privacy validity.

### 7.5. SDKs, Analytics Tools, and Telemetry

SDKs may automatically send IP, device ID, user-agent, location, or session attributes under default settings. Integrating an SDK is an **actual data transmission flow**, requiring inventorying just like team-written APIs.

Inspect traffic before login, after login, when users decline optional processing, and after SDK version upgrades. Reconcile actual payloads against purpose, notice, processing basis, and vendor contracts. Avoid sending tokens, emails, phone numbers, full URLs, or form inputs when unnecessary.

## 8. Technical Example: Minimal Data Intake Contract

Suppose a store receives a shipping status update webhook. The purpose is updating an existing order, so the system only needs an order reference key, event ID, timestamp, and valid status. Partners do not need to send full addresses, phone numbers, or purchase history in status messages.

### 8.1. Contract Description and Controls

~~~yaml
flow: "shipping_status_webhook"
purpose: "Update delivery status of an existing order"
sender: "Approved shipping partner"
receiver: "Shipping status intake API"
data_fields_allowed:
  - "eventId"
  - "orderRef"
  - "status"
  - "occurredAt"
data_fields_rejected:
  - "customerEmail"
  - "customerPhone"
  - "fullAddress"
technical_controls:
  - "HTTPS and sender verification via approved mechanism"
  - "Message signature verification and replay protection if supported by protocol"
  - "Request size limit"
  - "Verify partner authorization for orderRef"
  - "Schema, valid value, and idempotency checks"
  - "Do not write raw payloads to standard logs"
retention: "Per approved retention schedule for order status and logs"
subject_rights: "Link data requests to order records"
review_trigger:
  - "Adding data fields"
  - "Changing purpose"
  - "Changing partner or processing location"
~~~

The contract above is a **design example**, not a configuration that automatically activates security. Signature verification, authorization, and retention limits must be implemented and tested in real systems.

### 8.2. TypeScript Example for an Intake Allowlist

~~~ts
// Illustrative application-layer example, assuming middleware for
// sender authentication, anti-replay, request limits,
// and connection protection are already in place.

type Status = "created" | "in_transit" | "delivered" | "failed";
type ShippingEvent = {
  eventId: string;
  orderRef: string;
  status: Status;
  occurredAt: string;
};

const statuses = new Set<Status>([
  "created", "in_transit", "delivered", "failed"
]);
const allowedKeys = new Set([
  "eventId", "orderRef", "status", "occurredAt"
]);

function parseShippingEvent(input: unknown): ShippingEvent | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return null;
  }
  const x = input as Record<string, unknown>;

  // Reject unexpected fields outside the contract instead of silently storing them.
  if (Object.keys(x).some(key => !allowedKeys.has(key))) {
    return null;
  }
  if (typeof x.eventId !== "string" || x.eventId.length < 1 ||
      typeof x.orderRef !== "string" || x.orderRef.length < 1 ||
      typeof x.status !== "string" ||
      !statuses.has(x.status as Status) ||
      typeof x.occurredAt !== "string" ||
      !Number.isFinite(Date.parse(x.occurredAt))) {
    return null;
  }

  return {
    eventId: x.eventId,
    orderRef: x.orderRef,
    status: x.status as Status,
    occurredAt: x.occurredAt
  };
}

// Next, verify orderRef belongs to the partner's permitted scope,
// confirm eventId has not been processed, and update state with version checks.
// Log appropriate error codes/correlation IDs, avoiding full payload logging.
~~~

The snippet only demonstrates **basic field filtering and type checking**. Production systems also require length and format bounds per field, contract-based timestamp validation, message authentication over raw content, partner authorization, idempotency, business state controls, error protection, and adversarial testing.

### 8.3. What Should Not Go into Intake Logs

~~~text
Avoid:
  "Webhook invalid: " + JSON.stringify(rawRequestBody)
  "Auth failed for token=" + suppliedToken
  "Validation failed for email=" + submittedEmail

More appropriate:
  event="shipping_webhook_rejected"
  reason="schema_invalid"
  correlationId="<random trace ID, containing no personal data>"
  senderId="<authorized partner ID>"
~~~

Even reduced logs can still be personal data or allow behavioral linking in certain contexts. Set retention limits, access controls, log protections, and assess whether partner/correlation IDs can be reverse-linked.

## 9. Privacy After Data Has Been Ingested

### 9.1. Do Not Use Beyond Purpose Merely Because the System Has the Data

Once data enters a store, many teams may want to reuse it for analytics, ads, machine learning models, or product development. Controllers and parties with corresponding roles must evaluate the new purpose, necessity, processing basis, notice, sharing conditions, and risks to individuals before expanding processing.

For example, an API receiving an address for delivery does not mean the analytics team may send exact addresses to ad platforms. Purpose limits must be reflected in **authorization, data organization, and usage policies**, not just documentation.

### 9.2. Retention Limits and Deletion Across Multiple Copies

After intake, data may exist in:

- Primary databases, staging tables, caches, and search indexes.
- Queues, retry queues, dead-letter queues, and event stores.
- Access logs, traces, error trackers, and dashboards.
- Export files, analytics copies, backups, and provider systems.

**Deleting a record in the primary table does not equal deleting every transmitted trace.** Expiration milestones, deletion/restoration-blocking mechanisms, recipient obligations, and processing evidence must be designed per applicable obligations. For backups that do not support immediate single-record deletion, purge schedules, access restrictions, and post-restore deletion re-application mechanisms are needed within legal requirements.

### 9.3. Traceability to Fulfill Data Subject Rights

To support a valid access, rectification, or deletion request, the system must answer:

1. Where is the relevant data located and to which identifiers is it tied?
2. From which source did the data originate, and to which parties was it shared?
3. Which party must verify the request, and who has authority to decide exceptions or retention obligations?
4. Which systems, copies, and providers must receive execution requests?
5. How is execution verified without storing excessive additional personal data?

This is why data flow maps and intake contracts need **owners, points of contact, and traceability mechanisms**. One should not rely on staff manually remembering every system that received data.

## 10. Privacy by Design at Transmission and Intake Points

### 10.1. From Business Requirements to Technical Measures

| Privacy Principle | Verifiable Design Decision |
| --- | --- |
| Purpose limitation | Each flow has a name, owner, and purpose; changing purpose requires assessment |
| Data minimization | Schemas use allowlists; events include only needed fields; do not ingest "just-in-case" attributes |
| Transparency | List of flows and recipients matches notice content and actual user experience |
| Access limitation | Senders and consumers have permissions fitting the activity; no full access by default |
| Security | Appropriate TLS, authentication/authorization, secret protection, and integrity checks |
| Storage limitation | Retention applies to primary data, logs, temp files, queues, backups, and recipients |
| Accountability | Contract change history, flow approvals, and live data testing |
| Data subject rights | Mechanisms to locate data, update/delete appropriately, and coordinate with recipients |

### 10.2. Schema Changes Are Also Privacy Changes

Suppose an engineering team adds `dateOfBirth` to a shared `customer.updated` event. Even though it is a small code change, every subscribing system may begin receiving birth dates. Therefore, API/event schema reviews need:

- Business justification for the new field.
- Current consumer list and access permissions.
- Data classification and impact on data subjects.
- Updates to notices, contracts, processing bases, or retention periods if applicable.
- Tests confirming the field does not appear at unneeded recipients.

Review processes must cover **fields automatically added by SDKs or libraries**, not only fields explicitly declared by developers.

### 10.3. When Is a PIA/DPIA Needed?

**Privacy Impact Assessments (PIA)** and, under corresponding legal regimes, **Data Protection Impact Assessments (DPIA)** help evaluate purpose, necessity, proportionality, and risks to individuals before deploying high-risk processing activities.

Scenarios warranting deep assessment include: ingesting sensitive data, linking multiple sources for profiling, sharing detailed behavior with many partners, large-scale tracking, complex transfers across jurisdictions, or using data for automated decisions with significant impact.

Assessment records should contain data diagrams, party roles, processing sources and purposes, corresponding grounds and notices, minimal data, linkability, harm risks, mitigations, residual risks, decision makers, and review dates. **Whether a PIA/DPIA is mandatory and specific requirements depend on applicable law.**

## 11. Incident Response in Send/Receive Flows

### 11.1. Examples of Incident Signals

- A file containing customer data is mistakenly emailed outside the authorized list.
- An API sends full profiles to a partner needing only order IDs and statuses.
- Access logs or application errors contain tokens, emails, addresses, or form contents.
- A webhook accepts data from unapproved sources or processes replayed events.
- Old data tables are synchronized back after a deletion request.
- An SDK continues sending data to third parties despite a user changing related preferences.

### 11.2. Applicable Response Workflow

1. **Record and triage:** Which flow, sender/receiver, data fields, detection timestamp, and confirmed facts?
2. **Stop ongoing spread:** Pause the faulty flow, revoke permissions/links, adjust SDK configs, restrict consumers, or lock affected access as needed.
3. **Preserve evidence:** Save configuration traces, permission records, timestamps, message IDs, and access evidence within needed scope; do not wipe logs to "clean up."
4. **Assess impact:** How many people, how sensitive is the data, which parties could read it, was it accessed or exfiltrated, and what impacts could occur?
5. **Coordinate responsibilities:** Contact infosec, privacy leads, legal, business, and recipients; assess notification obligations and support for individuals under applicable law/contracts.
6. **Remediate root cause:** Fix schemas, permissions, approval processes, purge unneeded copies, add tests, and monitor effectiveness.

Distinguish between **"data could have been accessed,"** **"was accessed,"** and **"confirmed downloaded or used."** Missing access logs do not prove no one read the data. Reporting deadlines and notification thresholds must be determined by applicable law, data type, and specific context; do not apply one universal timeline to all incidents.

## 12. Practice Scenarios

### Scenario A — Delivery Service Receives Excess Customer Data

An integration team builds an API sending order info to a shipping carrier. To save mapping effort, the team sends the entire `CustomerProfile` object including name, phone number, address, date of birth, loyalty points, and purchase history. The partner only needs to contact and deliver the order.

**Analysis:**

- The delivery purpose does not justify transmitting all those fields.
- Excess data increases storage locations and risk if the provider suffers an incident.
- Using HTTPS only protects part of the transport; it does not solve sending surplus data.

**Resolution:**

1. Define a dedicated delivery contract containing only fields genuinely needed by business logic.
2. Use allowlist mapping, test output payloads, and have the API reject unapproved fields where appropriate.
3. Review excess data already transferred, retention limits, and handling coordination at the recipient.
4. Update flow maps, sharing conditions, tests, and schema change monitoring.

**Lesson:** Controllers and participating parties must control data right at the sharing boundary; do not expose whole internal objects merely for programming convenience.

### Scenario B — Receiving an Email File from a Partner for Newsletters

A partner sends a CSV with 50,000 emails stating these addresses "consented to receive news." The marketing system can import the file immediately, yet it is unclear whether affected individuals were informed about the recipient and specific newsletter purpose.

**Analysis:**

- A properly structured file does not mean source and usage conditions have been verified.
- Ingesting and storing the file before evaluation can create a personal data store lacking a confirmed purpose.
- Roles, processing grounds, sharing conditions, and the ability to fulfill individual rights must be clarified.

**Resolution:**

1. Pause import into production campaigns; secure the temporary file and restrict access during verification.
2. Request documentation proving source, purpose, processing conditions, shared scope, and related constraints.
3. Coordinate with responsible contacts to decide whether to accept or delete/return the file.
4. If permitted to process, import only necessary fields, attach retention limits, and establish preference/request management mechanisms.

**Lesson:** The validity of being **permitted to receive and use** is just as important as the ability to parse a CSV file.

### Scenario C — Data Deleted, Yet an Old Queue Recreates the Profile

A user submits a valid deletion request. The account system deletes the record and emits `account.deleted`. However, an offline consumer later restarts and replays an old `account.updated` event, causing the profile to reappear in the customer support system.

**Analysis:**

- This is a **lifecycle consistency failure**, not just a storage bug.
- Queues and retry mechanisms are part of the scope requiring control during data deletion.
- A sync flow relying solely on arrival time can reverse a newer deletion decision.

**Resolution:**

1. Isolate the consumer and stop replaying events that could recreate profiles.
2. Design version checks or deletion-precedence states, along with appropriate replay rules.
3. Check copies that received regenerated data, execute deletion, and verify results.
4. Add test scenarios for offline consumers, retries, out-of-order events, and backup restores.

**Lesson:** The right to erasure is only effectively supported if **transmission, intake, synchronization, and recovery** systems all respect data state together.

### Scenario D — Telemetry Tool Logs Full URLs Containing Personal Identifiers

An app puts emails and session tokens into the query string of confirmation links. Proxies log the full URL, analytics tools receive the referrer, and an operational dashboard is accessed by many teams.

**Analysis:**

- Personal data and secrets spread to systems outside the primary store.
- HTTPS encryption does not prevent legitimate systems from logging URLs after the connection is decrypted.
- Both log purposes and the scope of telemetry-receiving partners must be evaluated.

**Resolution:** Stop placing secrets and unnecessary identifiers in URLs, use secure session management, restrict logs by route/allowlist, review already-recorded copies, access permissions, and retention limits; re-test with live traffic.

**Lesson:** Intake points are not just business APIs; proxies, analytics, traces, and error-reporting systems may also be **ingesting personal data**.

## 13. Pre-Deployment Checklist for New Transmission/Intake Flows

| Question to Answer | Verification Evidence |
| --- | --- |
| Does the flow have a specific purpose and clear owner? | Flow diagram, business documentation, approval decision |
| Have the data source and usage conditions been verified? | Source record, processing basis, and related constraints |
| Are controllers, processors, and recipients accurately identified? | Role map, appropriate contracts or instructions |
| Is every field genuinely needed; are there sensitive data or tokens? | Data contract and field-list review results |
| Are users appropriately informed and given suitable choices? | Notice content, UI flow, and test results |
| Does the channel have proper protection and endpoint authentication? | TLS config, service credentials, and permission checks |
| Does the receiver have schemas, allowlists, and excess-data blocking? | Tests with out-of-contract fields and malformed inputs |
| Are spoofing, replay, duplicates, and out-of-order events controlled? | Webhook, queue, and sync test results |
| Do logs, URLs, traces, SDKs, and error zones leak data? | Live payload checks and redaction policies |
| Are access permissions, onward uses, and other recipients controlled? | Consumer list, access permissions, and schema change controls |
| Are retention limits set for primary data, queues, temp files, logs, and backups? | Retention schedule and verified deletion mechanisms |
| Are mechanisms in place for individual rights and preventing post-deletion recreation? | Lookup/deletion workflows, replay and restore tests |
| Is an impact assessment or special data transfer review needed? | PIA/DPIA records or justified review decisions |
| When an incident occurs, who isolates and coordinates notifications? | Runbook, contacts, drills, and investigation workflow |

## 14. Pitfalls to Avoid

**"HTTPS is used, so transmission meets all privacy requirements."** HTTPS protects part of the transport path. Purpose, recipients, fields, storage, and individual rights must still be governed.

**"Data was sent to the API, meaning it can be ingested immediately."** Source, sending authorization, structure, permitted scope, and purpose must be checked before acceptance.

**"The recipient is a contracted partner, so full profiles can be sent."** Contracts do not replace limiting data by purpose and checking processing roles/scope.

**"Valid schema means the data is privacy-compliant."** Schemas only verify format or certain business rules; they do not determine collection or sharing conditions.

**"Only databases need retention."** Queues, logs, temporary files, analytics, backups, and partner systems also need lifecycle management.

**"Hiding a field in the dashboard UI means it was never recorded."** Data may still exist in raw logs or recipient tools; inspect actual sources and copies.

**"Deleting the primary record is enough."** Old events, sync mechanisms, backups, or offline consumers can bring data back without anti-recreation design.

**"No data-download log proves the data was never accessed."** Logs can be missing or incomplete; separate confirmed evidence from assumptions.

## Conclusion

**Data transmission and intake** are critical handoff points in the personal data lifecycle. Protecting data here does not stop at encrypting connections: organizations must verify **provenance, purpose, send/receive authorization, minimal field lists, recipient accountability, and how data is used post-intake**.

A well-designed flow has **clear contracts, appropriate authentication and authorization, input validation, sharing limits, log and copy controls, retention deadlines, deletion mechanisms, and data subject rights traceability**. When these requirements are enforced from design to operations, Privacy by Design becomes a measurable and verifiable control every time personal data moves from one system to another.
