# Notifying When Data Is Shared

> **Chapter:** Transparency and Explainability  
> **Scope:** Explaining to data subjects when personal information is transferred, made accessible, published, or used by other organizations/recipients; determining appropriate content, timing, and notification channels; connecting with purpose limitation, minimization, processing grounds, Privacy by Design, consent and choices, retention, deletion, subject rights, and PIA/DPIA.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **data sharing** from internal access, processing by service vendors, transfers to independent recipients, public disclosure, and cross-border data transfers.
2. Determine **who needs notification, what content, at what timing, and through which channels**, without assuming every API call warrants a separate notification.
3. Build a **recipient map** and **data sharing register** linking purposes, data fields, recipient roles, legal bases, retention periods, and responsibilities.
4. Design brief point-of-sharing notices alongside detailed reference pages aligned with changes to purposes or recipients.
5. Pair notices with enforcement controls such as field allowlists, access control, data contracts, consent where needed, access logs, and asynchronous notification mechanisms.
6. Distinguish routine sharing notices from **data breach notifications**, rights-request responses, and differing statutory obligations under applicable law.
7. Propose tests and metrics proving notices match **actual live data flows**, not merely written text.

## 1. Why Is Sharing Notification an Essential Part of Transparency?

An online shopper enters an address for delivery. During fulfillment, the platform may send the address to a shipping carrier, use an email partner for status updates, pass details to a payment processor, and aggregate figures for reporting.

Users reasonably expect a shipping carrier needs the **delivery address**. Yet they may be surprised if their full purchase history, phone number, identifiers, and browsing behavior also flow to an ad network for marketing profiling.

Both activities might loosely be called "data sharing," yet they differ in:

- **Purpose:** completing delivery vs. building advertising profiles.
- **Necessity:** does the partner need address, email, order ID, or the entire profile?
- **Role and authority:** does the recipient process under instruction or decide purposes independently?
- **Subject expectations:** where and when was this clearly explained to them?
- **Legal conditions:** are processing, sharing, and transfer grounds genuinely satisfied?
- **Lifecycle:** how long does the recipient retain data, can they reuse it, and do they support deletion/correction?

**Notifying when data is shared** helps data subjects understand significant data movements beyond what they directly see. However, notification is only **one transparency measure**; merely notifying **does not grant permission to share** if purposes, processing bases, or other requirements remain unmet.

### 1.1. Central Question

> "Which of my data is sent to whom, why, when or under what circumstances, may they reuse it, how long do they keep it, and how can I inspect details or exercise rights?"

A useful notice answers these questions at an appropriate level rather than merely claiming "we may share information with trusted partners."

## 2. "Sharing" Is More Than Sending a File to Another Company

In privacy governance, consider both **transmitting data** and **granting another party access or use**, even if data never leaves your servers.

| Form | Example | Issues to Assess |
| --- | --- | --- |
| **Internal access** | Support agent opens customer profile | Role-based access, purpose, visible fields; not automatically external sharing |
| **Service-processing vendor** | Email service receives address and message body | Recipient role, instruction/contract limits, necessary data |
| **Independent recipient** | Another entity decides to use data for its own purposes | Basis, purpose, role, transparency, and subject rights |
| **Inter-organizational / partner sharing** | Sales system sends order details to delivery carrier | Needed fields, task scope, access and retention policies |
| **API access** | Partner queries profiles using scoped tokens | Even without file export, can still constitute disclosure |
| **SDK / analytics sync** | SDK transmits device IDs, URLs, and events to vendor | Auto-collected fields, purpose, client-side tech, onward recipients |
| **Publication / public disclosure** | List of individuals posted on a website | Broad reach, indexing, scraping, and reuse risks |
| **Cross-border transfer** | Systems or vendors process in another jurisdiction | Transfer requirements, locations, roles, and measures under applicable law |
| **Onward sharing** | Vendor uses subprocessors or transfers further | Onward transfer, purpose, authority, contracts, and recipient catalogs |

**A cloud provider may store data for an organization without deciding independent purposes**, yet still warrants examination as a link in the processing chain and corresponding transparency duties. Conversely, two systems inside one corporate group can hold **independent purposes** requiring access review.

**Never infer legal roles from words like "vendor," "partner," or "data owner."** Across legal frameworks, controller, processor, joint controller, or equivalent roles depend on actual decision-making and processing facts.

## 3. Three Timings to Consider for Notification

A common misconception is that every API call to a carrier must trigger a standalone email to the buyer. That is **not a universal rule**. In many situations, transparency duties are met via clear disclosures of recipient categories or specific recipients at appropriate moments under applicable law.

### 3.1. Before or at Data Collection

A user enters a shipping address. Directly on the checkout form, explain:

> "We use your address and necessary contact details to deliver your order. Relevant details are shared with the assigned delivery carrier; view recipients, retention, and your rights in our Privacy Notice."

The detail page then supplies remaining mandatory disclosures under the applicable framework. Early notice helps users understand **anticipated sharing flows** before submitting data.

### 3.2. Before Opening New Sharing or Making Significant Changes

If a business wants to reuse order addresses for location-based ad services, that is not merely swapping a courier name. Re-evaluate purpose, processing basis, necessity, recipients, rights, and **whether supplemental notice or fresh choices are needed**.

Example UI for an optional activity:

> "If you turn on this feature, the app sends your approximate location to our map provider to display nearby pickup points. Details on data and recipients appear under 'How maps use location.'"

**Evaluate processing conditions before transmitting.** A popup shown after an SDK already sent coordinates cannot retroactively fix prior actions.

### 3.3. After Data Is Shared, When Required

Certain activities, regulations, or contexts require **post-processing notices, confirmations, or histories**—via in-app alerts, emails, receipts, or rights-request responses.

Never assume **every** share warrants real-time notifications. Emailing users whenever logs ship to a monitoring vendor creates noise and masks genuinely notable sharing. Determine obligations and transparency depth by activity type.

### 3.4. Selecting an Appropriate Mechanism

| Activity Type | Notification Mechanism Worth Considering | What Must Not Be Inferred |
| --- | --- | --- |
| Expected sharing for delivery | Checkout summary + detail page | No need for a standalone email per API call just because data moved |
| Sending emails via vendor | Notice describing recipient category/party and purpose | Never assume all vendors gain email reuse rights |
| Adding an advertising SDK | Prominent info and pre-activation choice controls where applicable | Installing an SDK creates no processing rights |
| Shifting to an independent new purpose | Check compatibility/basis, new notice, and choices when needed | Notice alone never replaces legal basis |
| Disclosing data to competent authorities | Assess mandate, law, limits, and disclosure restrictions | Neither assume immediate notification is always required if law restricts it, nor assume blanket exemption |
| Changing vendor within an already-explained category | Review accuracy/completeness of notice and change risks | New vendor name isn't automatically a purpose change, nor can assessment be skipped |
| Subject asks who data was shared with | Access/information rights workflow under applicable law | Never promise raw technical logs or out-of-scope identities |

## 4. What Needs to Be Explained?

Useful sharing notices connect **recipients** with **data** and **purposes**, rather than merely listing partner logos.

| Component | Questions to Answer | Example |
| --- | --- | --- |
| Accountable entity | Who organizes sharing and where to contact them? | E-commerce platform and Privacy contact |
| Recipients | Names or categories per applicable requirements | Assigned delivery carrier; ticket-delivery provider |
| Role | Processing under instruction or independent purpose? | Contracted email delivery service |
| Data categories | Which fields are transferred/accessed? | Delivery address, order ID, needed contact number |
| Purpose | Why does the recipient need the data? | Fulfill delivery and handle order status |
| Basis and conditions | Which ground/conditions support the activity? | Legal/Privacy-assessed verdict under applicable law |
| Timing/conditions | When does sharing occur? | When order is handed off to carrier |
| Retention/criteria | How long does recipient retain it, per which policy? | During fulfillment and related obligations |
| Onward sharing | Can recipient use subprocessors or share further? | Per contracts, policies, and relevant obligations |
| Processing locations | Is data transferred or accessed remotely elsewhere? | Describe only when verified and required |
| Rights and choices | How do users view, fix, delete, object/withdraw? | Privacy center, request support |
| Notable risks | Is there tracking, inference, or unexpected disclosure? | Ad SDK receives device ID for measurement/ad delivery |

You do not need to cram everything into one modal. Use **layered notices**: a first layer summarizing key facts when users need them, a complete detail layer per rules, and contextual alerts for notable new processing.

### 4.1. Avoid Overly Vague Language

| Unclear Statement | More Verifiable Phrasing |
| --- | --- |
| "We share data with trusted partners." | "We transfer recipient name, address, and needed contact phone to the assigned delivery carrier to fulfill orders." |
| "All data may be transferred to improve service." | "We send interaction metrics described under Analytics to measure feature effectiveness; recipients and choices are detailed there." |
| "Never shared with third parties." | If vendors actually process data, accurately describe roles and recipient categories per rules instead of absolute claims |
| "Read policy for more." | Deep-link directly to "Data Shared with Delivery Carriers" |
| "Shared as long as needed." | State verified retention criteria/milestones for the relevant data type and purpose |

**Never publish recipient names, retention periods, or legal claims unverified.** Real notices must match contracts, live system configs, and current data flows.

## 5. Distinguishing Recipient Disclosures from Data Breaches

Three distinct things exist:

1. **Privacy notice on planned sharing:** explains routine transfers to valid recipients/purposes as part of normal operations.
2. **Sharing change notice:** updates users when an activity, purpose, or recipient changes enough to require extra info or choices.
3. **Data breach/incident notification:** handles unauthorized access, loss, disclosure, or misuse and corresponding reporting/notification duties.

**An email saying "we switched delivery carriers" is not a breach notice**, and a routine privacy notice never replaces breach response procedures. Incident notification thresholds, deadlines, and recipients depend on applicable law, risk assessment, and organizational role.

When competent authorities request data under valid procedures, still assess scope, necessity, confidentiality duties, and **statutory disclosure restrictions**. Never automatically publicize requests that could compromise investigations, nor stamp "required by law" to skip evaluation.

## 6. Every Sharing Activity Needs an Owner and Approved Purpose

An export file containing customer data might pass across teams. If nobody knows **who proposed, who approved, and who received it**, systems cannot explain to data subjects or fulfill rights requests.

Before sending data outward:

1. **Purpose owner** confirms what data needs transfer and why.
2. **Privacy/Legal** assesses processing basis, party roles, notices, and other duties where needed.
3. **Technical custodian** defines fields, endpoints, destinations, access rights, transmission, and deletion.
4. **Security** evaluates security controls, permissions, monitoring, and risks.
5. **Vendor Management** verifies contracts, subprocessors, processing scope, and relevant transfers.
6. **Data Steward** maintains recipient catalogs, purposes, notice/version links, and review states.

### 6.1. Sharing Register Template

| Metadata Field | Meaning |
| --- | --- |
| `sharing_activity_id` | Stable ID for one sharing flow |
| `data_categories` | Personal data categories/fields transmitted or accessed |
| `purpose_id` | Specific approved purpose |
| `source_system` | Origin and potential replica sources |
| `recipient_id` | Actual recipient or category |
| `recipient_role` | Assessed legal role, never inferred from labels |
| `lawful_basis_reference` | Pointer to basis and conditions verdict |
| `permitted_operations` | Scoped reading, receiving, storing, transforming, or reusing |
| `transfer_location` | Relevant processing/transfer jurisdictions if needed |
| `recipient_retention` | Retention periods/criteria and deletion/return duties |
| `subprocessor_policy` | Subprocessor/onward-sharing rules and controls where applicable |
| `accountable_owner` | Accountable business owner |
| `notice_id` and `notice_version` | Which notice explains this sharing |
| `choice_requirement` | Separate consent/choice mechanism if needed |
| `approval_status` | `DRAFT`/`APPROVED`/`SUSPENDED`/`RETIRED` |
| `last_reviewed_at` | Evidence and timestamp of review |
| `rights_handling` | How correction/erasure/suspension requests coordinate where applicable |

A sharing register does not replace contracts, impact assessments, or records of processing activities where required. It serves as the **bridge between governance decisions, live data flows, and published notices**.

### 6.2. Illustrative YAML Template

```yaml
sharing_activity_id: order-to-delivery-provider
purpose_id: complete_assigned_delivery
source_system: order-service
recipient_id: approved-delivery-provider
recipient_role: reviewed-role-required
data_categories:
  - delivery_address
  - recipient_contact_phone_if_needed
  - order_delivery_reference
permitted_operations:
  - receive_assigned_delivery
  - contact_recipient_for_delivery
lawful_basis_reference: privacy-legal-review-required
recipient_retention: approved-delivery-retention-policy
onward_transfer: governed-by-reviewed-contract
accountable_owner: fulfillment-operations
technical_custodian: order-platform
notice_id: order-fulfillment-privacy
notice_version: reviewed-published-version
choice_requirement: determined-per-activity
approval_status: DRAFT
```

This is an **unapproved simulation structure**. Placeholders `reviewed-role-required` and `privacy-legal-review-required` intentionally mark items needing evaluation; never treat `approved-delivery-provider` as a real vendor or assume example files satisfy legal conditions.

## 7. Flow Mapping: Transparency Must Exist Wherever Sharing Occurs

```mermaid
flowchart TD
    CUSTOMER[Customer] --> CHECKOUT[Order Form]
    CHECKOUT --> ORDER[Order API]
    ORDER --> DB[(Order DB)]
    ORDER --> DELIVERY[Delivery Carrier API]
    ORDER --> EMAIL[Transactional Email Partner]
    ORDER --> ANALYTICS[Internal Reporting Pipeline]
    ORDER -.-> LOG[(Logs / Tracing)]
    DB -.-> BACKUP[(Backup)]
    DELIVERY --> SUB[Subprocessors if permitted]
    INVENTORY[Sharing Register] -.-> DELIVERY
    INVENTORY -.-> EMAIL
    INVENTORY -.-> ANALYTICS
    INVENTORY -.-> SUB
    NOTICE[Privacy Notice / Layered Notice] -.-> INVENTORY
    RIGHTS[Data Subject Rights Workflow] -.-> INVENTORY
```

Solid lines represent sample flows; dashed lines link metadata/governance. Questions to verify:

- **Which fields** does the carrier receive; do they truly need the full address and phone?
- Does the email partner **also receive behavioral data or purchase history**, or solely notification content?
- Does the analytics pipeline need only regional order counts, or personal identifiers?
- Do logs/backups contain partner payloads; what are access controls, retention, and deletion?
- Are there subprocessors or onward recipients missing from the sharing register?
- Do published notices match **actual** recipients, including client-side SDKs?

**An internal API transmitting data omitted from the sharing diagram can render a privacy notice inaccurate**, even without a security breach.

## 8. Example: Order Delivery and Switching Carriers

### 8.1. Planned Sharing at Checkout

When a buyer needs an address for delivery, a brief notice can state:

> "Recipient name, delivery address, and needed contact number are transferred to the assigned delivery carrier to fulfill your order. View recipients, data uses, retention, and rights under 'Delivery and Data Sharing.'"

Reconcile this text against **what is actually transferred**. If the partner also receives payment details or advertising data, evaluate and explain that scope separately—never assume stretching the word "necessary" suffices.

### 8.2. Switching from Carrier A to Carrier B

Questions to ask:

- Does B perform the same disclosed delivery function or pursue an independent purpose?
- Does B store data in another region, use different subprocessors, retain longer, or request more fields?
- How specifically did the notice describe carrier categories versus exact names?
- Are there transparency obligations or user benefits warranting an update notice?
- Does operational transparency require naming the assigned carrier on the order tracking screen?
- How will A's records be handled upon contract termination?

**Swapping vendors does not automatically mandate re-consent**, nor can review be skipped simply because job titles match. Conclusions depend on purpose, legal conditions, substantive changes, and published notice scope.

### 8.3. Tracking UI Disclosures

An order-tracking screen may display the carrier's name so customers know who handles delivery; that is **task-level transparency**. Avoid exposing driver phone numbers, staff HR records, or internal access tokens unnecessarily.

Not every B2B exchange field needs dumping into buyer API responses; instead, **explain which buyer personal data is shared and their rights**, without leaking others' confidential info.

## 9. Sharing with Analytics Providers or SDKs

Suppose an app integrates an analytics SDK transmitting `deviceId`, screen paths, timestamps, and purchase events to a vendor.

Product teams may call an SDK a "technical library," yet in reality:

- SDKs can **autonomously transmit data to external servers**.
- URL paths may leak emails or profile IDs if carelessly designed.
- Device IDs and event sequences can link back to individuals.
- Vendors may hold **independent roles and usage rights** needing scrutiny.
- Such tech may carry consent/choice rules or distinct transparency duties by law.

**Proper disclosure is not merely adding the SDK's name to a partner list.** Define exact measurement purposes, minimal data, activation timing, legal basis, opt-out/choice rights, and backend enforcement after choices change.

### 9.1. Do Not Send Entire User Entities

**Anti-pattern:**

```java
// Never push an entity containing all PII to analytics.
analyticsClient.track("ORDER_COMPLETED", orderEntity);
```

An aggregated event may suffice:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

public record DailyOrderMetric(
    String cityCode,
    LocalDate day,
    long orderCount,
    BigDecimal totalAmount
) {}
```

Using aggregates reduces identifier sharing yet **does not guarantee anonymity in every circumstance**, especially where small cohorts permit inference. Purposes and recipients still require review.

## 10. Inter-Agency Sharing, Sensitive Data, and Legal Demands

Sectors like healthcare, education, public services, and finance require data coordination while carrying high risks of losing control or generating sensitive inferences.

For example, patient data transfers from a hospital to a diagnostic lab. Users need to understand who receives data, for which care service, and how health data is controlled. Yet notices and legal bases may follow sector-specific rules/exceptions—never copy-paste one "sharing consent" pattern everywhere.

### 10.1. Demands from Competent Authorities

Workflows must distinguish:

1. **Authoritative, justified request:** check validity, scope, subjects, procedure, and exceptions.
2. **Data actually required/permitted to disclose:** avoid over-exporting beyond scope.
3. **Rights and notices:** determine obligations, timing, and statutory disclosure restrictions.
4. **Security and evidence:** transmit securely, verify recipient, keep minimal audit logs.
5. **Periodic review:** ongoing disclosures require boundaries and re-evaluation.

Never assert "every demand must immediately be reported to the subject" or "official demands never require notice." Answers depend on governing law, procedure nature, and valid restrictions.

### 10.2. Sensitive Data or Children's Data

If shared data includes health, biometrics, children's data, or special categories under applicable law, evaluate:

- Additional processing conditions and recipient limits.
- Age/representative-appropriate notice language where applicable.
- Field-level necessity, lower granularity, or returning verification flags instead of raw documents.
- Potential harms from public exposure, profiling, or misuse.
- Whether a PIA/DPIA or equivalent review is required.

A lengthy notice never replaces heightened safeguards.

## 11. Cross-Border Sharing: Transparency Alongside Transfer Controls

A vendor using a `.com` domain does not prove data leaves the country; conversely, domestic servers do not exclude remote access or processing by foreign staff/entities.

Map:

- Storage sites, live processing sites, and recipient/subprocessor jurisdictions.
- Party roles and who determines purposes.
- Transfer conditions, contracts, and safeguards under applicable law.
- Target countries/territories or other items required in subject disclosures.
- Change processes when recipients open new regions or add subprocessors.
- Return/deletion flows and handling of subject rights requests.

Never write generic statements like "Your data may be sent to any country" to dodge inventorying real flows and obligations. Equally, never promise "Data never leaves Vietnam" without verifying support, backups, logging, and remote access.

**Legal note:** Transfer regulations vary by country, time, role, and sector; this lesson teaches engineering methods without claiming any one transfer mechanism is always sufficient or mandatory.

## 12. Designing Layered Notices for Sharing

Layered notices explain sharing at appropriate depth without stuffing contracts and system catalogs into checkout screens.

### 12.1. First Layer in Context

On screen:

> "When you place a delivery order, we share recipient name, delivery address, and needed contact info with the assigned carrier."

Right beside it:

> "See recipients and how we protect delivery data."

If an independent ad purpose or background location tracking exists, it may require a distinct prominent notice before processing—never buried inside a shipping paragraph.

### 12.2. Detail Layer

Detail pages should feature easy-to-find sections:

- **Who do we share with?** Recipient categories and names where required or helpful.
- **Which data?** Field types per purpose, not vague "info you provide."
- **Why and under what conditions?** Purpose, basis, and processing limits.
- **Where can data be processed?** Jurisdictions, subprocessors, and transfer conditions.
- **How long is it kept?** Criteria/periods, deletion methods, and valid exceptions.
- **Your rights?** Channels to access, fix, delete, manage choices, and object where applicable.
- **Recipient changes?** Update policy and notification channels.

Headings must lead to real content—never placeholders or dead links.

### 12.3. Timely Notice When Enabling New Features

Example when introducing "Find stores near you" requiring location:

> "If turned on, the app sends your approximate location to our map provider to locate nearby points. You can continue without enabling location; see details on how location data is handled."

If precise location is actually **mandatory** or users cannot proceed without it, describe accurately; never promise nonexistent choices. For consent-based or device-permission flows, provide **real enforcement controls**, not just text.

## 13. Java/Spring Boot: Blocking Sharing Without Approved Rules

An engineer cannot prove a legal basis via code annotations alone. Yet applications can **bind purposes and recipients into data contracts**, check approval state, and transmit only assessed fields.

### 13.1. Policy Model for a Sharing Flow

```java
import java.time.Instant;
import java.util.Set;

public record SharingPolicy(
    String sharingActivityId,
    String purposeId,
    String recipientId,
    Set<String> allowedFieldNames,
    String noticeId,
    String publishedNoticeVersion,
    String lawfulBasisReviewReference,
    Instant approvedAt,
    boolean active
) {}
```

`lawfulBasisReviewReference` is a **pointer to an existing assessment**, not an optional field for developers to hardcode "OK." `approvedAt` likewise fails to prove compliance if metadata or circumstances have changed.

`allowedFieldNames` is only one defense layer; backends still need dedicated DTOs or projections, authentication/authorization, order-ownership checks, contract enforcement, and processing conditions.

### 13.2. DTO Containing Strictly Approved Delivery Fields

```java
public record DeliveryRecipient(
    String fullName,
    String deliveryAddress,
    String contactPhone
) {}

public record DeliveryHandoff(
    String deliveryReference,
    DeliveryRecipient recipient
) {}
```

This illustrates a payload where full contact details **are genuinely needed** for delivery. If carriers offer masked phone relays or need only zone codes, consider reducing fields further. Never include `customerEmail`, `paymentCard`, `riskScore`, or `supportNotes` in DTOs out of habit.

### 13.3. Guard Verifying an Activity Has an Approved Rule

```java
public final class SharingPolicyGuard {
    private final SharingPolicyCatalog catalog;

    public SharingPolicyGuard(SharingPolicyCatalog catalog) {
        this.catalog = catalog;
    }

    public SharingPolicy requireApproved(
            String sharingActivityId,
            String expectedPurpose,
            String expectedRecipient
    ) {
        SharingPolicy rule = catalog.current(sharingActivityId)
            .orElseThrow(() -> new IllegalStateException(
                "No approved sharing policy"));

        if (!rule.active()
                || rule.approvedAt() == null
                || !rule.purposeId().equals(expectedPurpose)
                || !rule.recipientId().equals(expectedRecipient)
                || rule.lawfulBasisReviewReference().isBlank()) {
            throw new IllegalStateException(
                "Sharing activity is not approved for this scope");
        }

        return rule;
    }
}
```

`SharingPolicyCatalog` is an illustrative application interface; the guard cannot verify legal validity, whether recipients respect purposes, or whether notices displayed properly. Update policies whenever laws, contracts, purposes, or data schemas shift.

### 13.4. Service Passing Only Approved Fields to Partners

```java
public final class DeliverySharingService {
    private final SharingPolicyGuard guard;
    private final DeliveryReadRepository repository;
    private final DeliveryProviderClient provider;
    private final SharingAuditWriter audit;

    public DeliverySharingService(
            SharingPolicyGuard guard,
            DeliveryReadRepository repository,
            DeliveryProviderClient provider,
            SharingAuditWriter audit) {
        this.guard = guard;
        this.repository = repository;
        this.provider = provider;
        this.audit = audit;
    }

    public void handoffAssignedDelivery(
            String deliveryReference,
            String authenticatedTenantId,
            String providerId) {

        var policy = guard.requireApproved(
            "order-to-delivery-provider",
            "complete_assigned_delivery",
            providerId);

        var delivery = repository.findAuthorizedForHandoff(
                deliveryReference, authenticatedTenantId)
            .orElseThrow(DeliveryNotFoundException::new);

        DeliveryHandoff payload = new DeliveryHandoff(
            delivery.reference(),
            new DeliveryRecipient(
                delivery.recipientName(),
                delivery.address(),
                delivery.contactPhone()));

        provider.send(providerId, payload);
        audit.recordMinimalEvent(policy.sharingActivityId(),
                delivery.reference(), providerId, "HANDED_OFF");
    }
}
```

Repository/client/audit/exception types are illustrative for learning. Production apps must also handle:

- Binding **the carrier assigned to that exact order**; never blindly trust client-supplied `providerId`.
- Tenant permissions, object ownership, order states, and purpose checks, including repeated shares.
- Mutual authentication or suitable transport security, timeouts/retries.
- Avoiding logging full payloads, tokens, or unneeded PII.
- Durable outboxes/jobs if delivery guarantees are needed upon failures, avoiding status skew or risky duplicate sends.
- Ensuring `allowedFieldNames` matches DTOs, schemas, and tests; this example guard does not dynamically inspect every field.
- Checking vendor onward transfers and retention via processes and contracts.

**API call success neither proves users were adequately informed** nor proves vendors obey all terms. Coordinate notice registries, sharing registers, data contracts, and runtime reality.

## 14. Must a Separate Notification Be Sent Every Time Sharing Occurs?

The answer is neither "always" nor "never." Assess **activity type, governing law, change materiality, user expectations, sensitivity, and prior disclosures**.

Operational grouping:

| Tier | Example | Information Measures Worth Considering |
| --- | --- | --- |
| **Routine, clearly disclosed sharing** | Delivery API to approved carrier | Checkout privacy notice + recipient details; optional carrier name in order tracker |
| **Swapping vendor within same function** | Switching email platforms | Review notice/recipient, contracts, processing sites; update per materiality and law |
| **Opening major new recipients/purposes** | Sharing purchase history with ad networks | Assess purpose/basis; prominent info and suitable choices before processing |
| **High-risk or unexpected sharing** | Sending health records externally for independent analytics | Check special conditions, impacts, rights, notices, and PIA/DPIA |
| **Public disclosure** | Posting identifiable profiles publicly | Verify duty/basis, minimize fields, impact warnings, required notices |
| **Notice-restricted demands** | Official authority requests under statutory rules | Legal defines scope, conditions, timing, and exceptions |
| **Leakage incident** | Customer docs exposed to unauthorized party | Dedicated incident response and breach notice duties, separate from routine sharing |

Systems may offer an **in-account sharing history** where helpful, while controlling sensitive details and data overhead. Avoid spamming repetitive alerts that cause fatigue and drown out notable changes.

## 15. Designing a Notification Workflow When Sharing Changes

Never let a commit adding an SDK or endpoint transmit data live while waiting until audit day to update notices.

```mermaid
flowchart TD
    CHANGE[Propose sharing / recipient / purpose change] --> DISCOVER[Inventory fields, sources, recipients, regions]
    DISCOVER --> ASSESS[Owner + Privacy/Legal assess basis and necessity]
    ASSESS --> DECIDE{Processing & sharing conditions satisfied?}
    DECIDE -->|No / unclear| STOP[Halt flow, redesign, or complete assessment]
    DECIDE -->|Yes| NOTICE{Need notice edit / specific alert / choice?}
    NOTICE -->|Yes| UPDATE[Draft, approve, publish via right channel/timing]
    NOTICE -->|No| RECORD[Log rationale and existing notice scope]
    UPDATE --> CONTROL[Verify choice conditions where applicable]
    RECORD --> CONTROL
    CONTROL --> CONTRACT[Lock sharing policy, contract, and allowlist]
    CONTRACT --> TEST[Test network/API and live recipients]
    TEST --> ENABLE[Enable controlled sharing flow]
    ENABLE --> MONITOR[Monitor, review changes and rights]
```

This flowchart depicts a **general control path**. In real projects, disclosures may be needed prior to collection or under distinct deadlines. Never use a "notified" branch to replace a valid **lawful basis** verdict.

### 15.1. When Email/In-App Alerts About Changes Are Needed

If a change genuinely demands individual notification per rules or risk verdicts:

1. Identify **who is affected** from data flows/recipient maps—avoid arbitrarily emailing everyone.
2. Draft truthful copy: what changed, which data, which parties, when, which rights/choices.
3. Approve **content version, locale, channel, and timing**.
4. Enqueue notification jobs via **transactional outbox** or durable pipelines if appropriate.
5. Deliver to right recipients without exposing PII in email subjects/URLs/logs; never CC recipient lists.
6. Monitor delivery status, errors, support inquiries, and unreachable users.
7. Enable the sharing flow **only after processing conditions are actually satisfied**, not merely when notice jobs queue.

**Reporting "notified" upon job creation** can mislead. Separate approved, published, queued, technically confirmed delivered, and user-chosen where needed.

### 15.2. Notification Job Payload Example

```json
{
  "noticeEventId": "55555555-5555-4555-8555-555555555555",
  "subjectReference": "opaque-subject-ref",
  "sharingActivityId": "delivery-recipient-change",
  "noticeVersion": "sharing-update-2026-11",
  "locale": "en",
  "deliveryChannel": "IN_APP",
  "effectiveAt": "2026-12-10T00:00:00Z"
}
```

This is synthetic data. Opaque subject references may still be personal data. Payloads carry metadata only; **never attach entire user profiles** to broker messages. Effective dates must reflect real decisions and statutory notice duties, not sample dates.

## 16. Sharing Evidence Differs from Notification Evidence

Systems may record both, yet must not conflate them:

**Notification evidence** may include: `notice_id`, `version`, channel, publish/send status, timestamp, purpose, and subject reference when strictly necessary.

**Sharing evidence** may include: `sharing_activity_id`, recipient ID, operation/order ID, field set or contract version, timestamp, transmission outcome, and audit reference.

Storing **entire raw payloads** is rarely needed. If law or business requires retaining evidence data, approve scope, access controls, retention limits, and deletion paths.

### 16.1. Illustrative SQL Schema

```sql
CREATE TABLE sharing_activity (
    sharing_activity_id TEXT PRIMARY KEY,
    purpose_id TEXT NOT NULL,
    recipient_id TEXT NOT NULL,
    accountable_owner TEXT NOT NULL,
    notice_id TEXT NOT NULL,
    notice_version TEXT NOT NULL,
    approval_status TEXT NOT NULL CHECK (
        approval_status IN ('DRAFT','APPROVED','SUSPENDED','RETIRED')
    )
);

CREATE TABLE sharing_event (
    sharing_event_id UUID PRIMARY KEY,
    sharing_activity_id TEXT NOT NULL
        REFERENCES sharing_activity(sharing_activity_id),
    subject_reference TEXT,
    recipient_id TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    delivery_status TEXT NOT NULL
);

CREATE TABLE notice_delivery_event (
    notice_event_id UUID PRIMARY KEY,
    notice_id TEXT NOT NULL,
    notice_version TEXT NOT NULL,
    subject_reference TEXT,
    delivery_channel TEXT NOT NULL,
    delivery_status TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
);
```

This schema is simplified. Production needs:

- **Idempotency keys** and concurrency safety on retries.
- Avoiding placing sensitive details inside `subject_reference` unnecessarily.
- Audit access control, multi-tenant isolation, indexing, encryption, and bulk-export guards.
- Distinct retention schedules for **sharing events**, **notice events**, and **business data**.
- Links to source data and copies sufficient to fulfill rights requests.
- Consistency checks when notices/contracts update, never assuming a `notice_version` column guarantees display.

### 16.2. Query Checking Flows Lacking an Approved Notice

Example if governance tracks notice status in a separate table:

```sql
-- Illustrative query; notice_registry is a hypothetical governance table.
SELECT s.sharing_activity_id, s.purpose_id, s.recipient_id
FROM sharing_activity s
LEFT JOIN notice_registry n
  ON n.notice_id = s.notice_id
 AND n.version = s.notice_version
 AND n.status = 'PUBLISHED'
WHERE s.approval_status = 'APPROVED'
  AND n.notice_id IS NULL;
```

Results highlight **metadata discrepancies**, not automatic legal violations. A notice might not need refreshing if subjects were informed via another appropriate channel; check reality and catalog rules. Conversely, a published registry entry **does not prove** timely delivery to subjects.

## 17. Fulfilling Subject Rights Across Multiple Recipients

When users ask who received their information or request correction/erasure, organizations must **trace flows and coordinate recipients** per applicable rules.

Typical workflow:

1. Receive request via published channel; verify identity proportionately.
2. Using `subject_id`/profile and data inventory, identify relevant activities and recipients.
3. Determine specific right scope: access/info, rectification, erasure, objection, restriction, withdrawal where applicable.
4. Separate data kept for valid purposes, legal obligations, or exceptions; never demand partners delete records legally required to be preserved.
5. Dispatch suitable instructions/requests to custodians, processors, and recipients per roles and duties; track confirmations.
6. Check caches, queues, logs, analytics, replicas, subprocessors, and backups within necessary scope.
7. Respond truthfully with outcomes and exceptions per actual deadlines and rules.

Never answer "we do not share data" simply because the main CRM shows no export logs; data may have flowed via SDKs, API gateways, or delivery carriers.

### 17.1. When Rights Include Knowing Recipients

Under frameworks like the GDPR, access rights may cover **recipients or categories of recipients** per regulations; exact detail requirements depend on law and practice. Never promise users always receive raw technical logs, individual staff names, internal keys, or others' data.

Prepare **intelligible answers** covering purposes, recipients, and timeframes while safeguarding confidential info and others' rights per rules.

### 17.2. Rectification and Erasure After Data Has Transferred

A shipping address corrected mid-order may require notifying the assigned carrier. If newsletter data transferred to an email vendor, consent withdrawals or erasure requests must propagate accurately to their systems.

**Notifying recipients of corrections/erasures** and **notifying subjects about sharing** are distinct though linked flows. Party roles and exact duties vary by law and contract; never assume one webhook HTTP 200 completes all obligations.

## 18. Purpose Limitation and Minimization Before Sharing

Transparency does not override the rule to **share only necessary data**.

For instance, measuring city-level delivery performance needs only `cityCode`, `month`, `deliveryCount`, and `lateDeliveryCount`. Sending a BI partner full names, emails, phones, addresses, and purchase histories exceeds the stated need.

### 18.1. Data Reduction Measures

| Measure | When Helpful | Limits to Understand |
| --- | --- | --- |
| **Projection / DTO** | Recipient API needs only a few fields | Must still enforce row/resource authorization |
| **Allowlist** | Multiple consumers or evolving schemas | Enforce server-side; never trust client-sent `fields` |
| **Aggregation** | Group counts and rates | Small groups still carry inference risks |
| **Coarsening precision** | District/city instead of GPS or street address | May still link to individuals when joined |
| **Tokenization / pseudonymization** | Recipient does not need direct identifiers | Pseudonymized data is not automatically anonymous |
| **On-demand lookup** | Partner only verifies one status | Needs authz, rate limits, and audits to block scraping |
| **Purpose-scoped TTL/retention** | Recipient needs data only until task completion | Requires real deletion/verification procedures |
| **Per-order access scoping** | Carrier handles only assigned orders | Broad role checks aren't enough; check object and state |

**Privacy by Design prioritizes eliminating unnecessary sharing before relying on encryption, NDAs, or lengthy notices.**

## 19. How Long Do Recipients Keep Data and Who Do They Share With Next?

Once data reaches another party, subjects care whether transferred data remains in use after the primary service finishes.

Controls to establish:

- **Purpose and reuse limits:** may the recipient train models, market, or resell data? If barred, reflect in permissions, contracts, and controls.
- **Retention periods:** tie limits to tasks, obligations, and policies; avoid "as needed" where concrete criteria exist.
- **Subprocessors:** rules on permitted engagement, locations, scope, liability, and change updates.
- **Contract termination:** return/deletion or lawful preservation, backed by evidence.
- **Rights and incidents:** coordination timelines, points of contact, and response scope.
- **Backups/archives:** lifecycle rules and safeguards preventing restoring and reusing expired data.

Never promise recipient data is deleted simply because a request was sent without suitable confirmation.

**Onward transfer** is not solely a legal contract problem. It can alter disclosures owed to subjects, processing scope, and assessed risks.

## 20. When Purposes or Technologies Change

Changes prone to invalidating notices:

- Integrating a behavioral SDK that automatically grabs `deviceId`, `emailHash`, or token-bearing URLs.
- Adding a bulk-export API for partners.
- Forwarding delivery data to ad-optimization vendors.
- Adding subprocessors accessing data from another country.
- Joining support data with payment history for customer risk scoring.
- Feeding support tickets into external model training.
- Publishing lists of individuals for activity reporting.

**Not every change demands the same notice**, yet every change must pass review for impacts on legal basis, purpose, fields, recipients, timing, rights, and explanations.

### 20.1. Acceptance Criteria in PRs / Designs

- Does `sharing_activity_id` exist and remain approved?
- Have owners and Privacy/Legal confirmed prerequisite conditions?
- Are new data/fields justified with lower-granularity options explored?
- Were recipient roles, purposes, and onward transfers checked?
- Do privacy notices/contextual layers reflect live processing?
- Where choice/consent is needed, is the new flow blocked until satisfied?
- Are data contracts, authz, rate limits, audit logs, and retention tested?
- Do high-risk impacts require PIA/DPIA or further review?
- When a recipient/flow turns off, is there a plan for remaining data?

## 21. Testing: What Notices Claim vs. What Systems Actually Send

### 21.1. Scenario-Based Reconciliation

| Scenario | Expected Outcome |
| --- | --- |
| Place order and hand off to approved carrier | Only needed order fields move; notice accurately describes purpose/recipient group |
| Another customer guesses `orderId` | Cannot access someone else's delivery details |
| New vendor configured | Does not auto-enable without prerequisite reviews/conditions |
| `internalRiskScore` field added to entity | Shipping payload never accidentally leaks that field |
| User opts out of optional marketing | Consent-dependent SDKs/pipelines transmit zero data |
| Vendor adds new subprocessor | Contract review, required notice updates, and rights flows trigger |
| Storage/access region changes | Data transfer conditions and disclosures assessed |
| User asks where data went | Lookups via catalogs/flows respond per applicable rights |
| User edits address before delivery | Sync flow to recipient verified within scope |
| Account deleted while mandatory receipts exist | Appropriate types deleted/restricted; valid exceptions explained |
| Notification job fails | Retries/alerts run; never equate "queued" with "sent" |
| Unauthorized disclosure incident | Separate breach process triggers rather than routine notices |

### 21.2. Exact-Field Testing with Java/JUnit

To guard against accidental payload expansion, test exact JSON field names:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

class DeliveryHandoffTest {

    @Test
    void containsOnlyApprovedFields() throws Exception {
        var handoff = new DeliveryHandoff(
            "delivery-001",
            new DeliveryRecipient(
                "Recipient Name", "Delivery Address", "+84xxxxxxxxx"));

        var root = new ObjectMapper().readTree(
            new ObjectMapper().writeValueAsString(handoff));

        Set<String> topFields = new HashSet<>();
        root.fieldNames().forEachRemaining(topFields::add);
        assertEquals(Set.of("deliveryReference", "recipient"),
                     topFields);

        Set<String> recipientFields = new HashSet<>();
        root.get("recipient").fieldNames()
            .forEachRemaining(recipientFields::add);
        assertEquals(Set.of("fullName", "deliveryAddress", "contactPhone"),
                     recipientFields);
    }
}
```

This unit test checks **exact DTO field counts**, yet does not prove necessity, legal approval, sender authorization, or correct partner delivery. Add integration tests across HTTP, contracts, object-level permissions, event buses, logs, and privacy notices/consent where applicable.

### 21.3. Controlled Runtime Inspection

An end-to-end test using synthetic data can:

1. Run checkout.
2. Inspect outbound requests to the delivery partner via a mock server.
3. Compare fields/recipients/purposes against the approved sharing register.
4. Check notice text on web/mobile/API against live versions.
5. Confirm blocked requests to disabled auxiliary SDKs.
6. Verify logs, traces, caches, and retries do not copy out-of-scope payloads.
7. Test switching vendors or disabling flows to inspect policy and notice behavior.

Avoid using real data or production accounts unnecessarily in tests; network monitoring itself must be governed by purpose and permissions.

## 22. Measuring and Managing Transparency Quality

A useful dashboard does more than count sent notice emails.

| Metric | What It Seeks to Know | Where It Is Easily Misread |
| --- | --- | --- |
| Share of flows with approved owner/purpose | Clear accountability and purpose | Labels alone don't prove lawful conditions |
| Share of live recipients listed in register | Does catalog match real data flows? | SDKs or subprocessors are easily missed |
| Share of flows with valid, current notices | Transparency tied to processing | Notice existing doesn't prove timely user exposure |
| Unreviewed recipient changes | Spots purpose creep and vendor drift | Not every vendor swap is a breach |
| Timely release/delivery of change notices | How notification channels perform | Queued jobs don't mean users read them |
| Rights requests coordinated cleanly with recipients | Is post-sharing data resolved? | Never report complete while partners lag |
| Excess fields caught by tests | Allowlist and contract effectiveness | Few test cases don't prove all flows safe |
| Rights requests failing recipient traceability | Inventory and lineage gaps | Prioritize by risk, not raw counts |

**Never optimize email open rates or notice clicks to justify nagging alerts.** Success means users **have adequate, accurate, accessible info when needed**, and systems honor explained limits.

## 23. PIA/DPIA for Data Sharing

A sharing change can escalate risk even when JSON payloads stay identical—for example, transferring to a party able to merge multiple datasets or make impactful user decisions.

When performing a **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** due to law or risk, cover:

1. **Data and subject groups:** info types, inferred data, vulnerable individuals or children.
2. **Purpose and legal basis:** why share; can sharing be avoided or minimized?
3. **Recipients:** legal roles, access rights, further processing, subprocessors, locations.
4. **Harms:** loss of control, surveillance, discrimination, re-identification, broad exposure, inaccurate data.
5. **Notices and expectations:** what subjects understand and control; need for supplemental notices or choices?
6. **Safeguards:** DTOs, suitable pseudonymization, authz, retention, contracts, minimal logs, audits.
7. **Rights and exit:** correction/deletion paths, data return, incident handling, or contract termination.
8. **Decision makers:** owner, Privacy, Legal, Security, and residual-risk approvers.
9. **Reassessment triggers:** changing fields, tech, purposes, recipients, regions, or scale.

Not every sharing flow requires the exact same DPIA template. Specific obligations depend on law, context, and risk. Still, **every sharing flow needs decisions and controls proportionate to risk** rather than waiting for an incident.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "We have a privacy policy so we can share freely" | Confuses notice with processing basis | Independently assess purpose, conditions, and limits |
| Grouping all recipients as "partners" | Users cannot tell who uses data or why | Describe suitable recipient categories/names and roles |
| Mapping only primary DB storage | Misses SDKs, queues, APIs, subprocessors, backups | Data lineage and sharing register |
| Notifying after an SDK already sent data | Bad transparency timing; ineffective choices | Gate processing before enabling SDKs or flows |
| Assuming vendor swaps always require re-consent | May misstate duties and annoy users | Assess change materiality, law, and real basis |
| Assuming vendor swaps need zero review | Misses regions, subprocessors, retention, purposes | Change control, vendor review, notice review |
| Using broad consent for undefined sharing | Lacks valid scope and evidence | Separate purposes and choice mechanisms where applicable |
| Exposing raw JPA entities to all partners | Leaks internal fields/excess PII | Per-consumer DTOs/allowlists/projections |
| Logging full outbound payloads in audits | Spawns extra personal data store | Minimal metadata logs, permissions, and retention |
| Promising data stays in-country unchecked | Notices contradict remote access/subprocessors | Inventory actual storage/access locations |
| Conflating routine sharing with data breaches | Skips incident response procedures | Classify activities; trigger breach duties when needed |
| Reporting notified upon message queuing | Inaccurate real-world status | Separate approved/published/queued/sent/delivered |
| Ignoring recipients after erasure requests | Data persists externally | Coordination workflows, confirmations, valid exceptions |
| Updating notices while still sharing out of purpose | Editing prose won't fix out-of-scope processing | Block/redesign flows; assess before transmitting |
| Retaining sharing logs indefinitely | Creates new risks and obligations | Retention and minimization for evidence |

## 25. Applied Exercises

### Exercise 1 — Delivery Notice

**Context:** A site collects address, name, and phone for delivery. At checkout, the form states only "Your information may be shared with partners." The carrier genuinely receives name, address, and contact phone, needing no purchase history.

**Tasks:** Draft a short layer near the Place Order button and list details needed on the detail page. Name at least two technical controls.

*Hint:* State delivery purpose, data types, and assigned carrier; detail page covers role, retention, rights, contacts; API DTOs carry only needed fields and check assigned-order scope.

### Exercise 2 — Adding an External Analytics SDK

**Context:** A new SDK sends `deviceId`, screen URLs, and click history upon app launch. The privacy notice states only "analyzing user counts" with no choice controls, even though this activity may trigger extra conditions.

**Tasks:** Identify pre-activation steps and appropriate contextual notice wording.

*Hint:* Inventory live payloads; establish purpose/law, recipient role, basis/choice, minimization, and aggregation options; update notice; gate transmission; test network traffic pre- and post-choice.

### Exercise 3 — Switching Delivery Partners

**Context:** A company switches from carrier A to B. B retains data longer, uses subprocessors in another region, and requests customer emails.

**Tasks:** Which changes must be assessed? Is re-consent required by default? When is specific notification needed?

*Hint:* Do not judge solely from vendor name change. Assess email necessity, retention, onward transfers, transfer rules, contracts, purposes, and old notice scope; update info and choices per legal verdict.

### Exercise 4 — Publishing Attendee Lists

**Context:** Event organizers want to post attendee names, phones, and emails publicly to "help networking," even though registration explained only ticket delivery.

**Tasks:** Analyze the new purpose, necessity, scraping/search risks, and less-intrusive designs.

*Hint:* Do not reuse ticket-delivery consent for public posting; check basis, expectations, and rights; consider opt-in profiles, shortened display names, relay messaging, viewer restrictions, and removal paths.

### Exercise 5 — Request to Know Who Received Data

**Context:** A customer asks which parties received their data over the last six months. The company has only a current vendor list—missing API maps and retired subprocessors.

**Tasks:** Outline a recovery/reconciliation plan separating confirmed facts from unverified items, and draft a compliant response.

*Hint:* Query sharing registers, contracts, configs, controlled logs, source data, and integration history; avoid guessing names; document gaps, prioritize verification, and respond accurately within legal scope.

### Exercise 6 — Deleting After Data Transferred

**Context:** A user withdraws marketing preferences and asks to delete unneeded data. Systems already sent their email to a newsletter vendor, while orders have invoices carrying separate valid retention periods.

**Tasks:** Diagram handling flows and status updates returned to the user.

*Hint:* Halt scoped marketing, handle jobs/queues, contact vendor and verify, assess transaction receipts independently, distinguish "request sent" from "deletion confirmed," and clearly explain retained grounds.

### Exercise 7 — Health Data Sent to Analytics Partner

**Context:** A healthcare app wants to send granular profiles to a modeling partner to predict disease risk. The recipient can join data with other sources.

**Tasks:** Identify why this cannot follow a routine email-vendor contract, required transparency items, and PIA/DPIA questions.

*Hint:* Special-category data, inference impacts, independent purpose, added legal conditions, anonymization/local-computation options, recipient role, reuse limits, subject rights, and pre-run risk review.

## 26. Implementation Checklist

- [ ] Sharing forms classified: internal, processing vendor, independent recipient, public, cross-border, or onward transfer.
- [ ] Every flow holds `sharing_activity_id`, purpose, owner, data fields, and specific recipients.
- [ ] Recipient roles, basis/conditions, and sharing scope reviewed by authorized teams.
- [ ] Explored **not sharing**, reducing fields, lowering granularity, or returning verification flags instead of raw data.
- [ ] Privacy notices accurately explain recipients/categories and purposes per applicable obligations.
- [ ] Point-of-collection summaries and contextual alerts for notable new sharing designed ahead of time.
- [ ] Informing never confused with consent; separate choice controls work end-to-end when needed.
- [ ] Vendor, subprocessor, region, field, and purpose changes follow review workflows.
- [ ] When standalone notices are needed, content, versions, channels, timing, affected cohorts, and delivery states are managed.
- [ ] Never report notified merely from queued jobs, nor equate opening a notice with consent.
- [ ] Data contracts and DTOs restrict payloads per consumer; object, tenant, and purpose permissions verified.
- [ ] Tests catch new fields/SDKs/APIs transmitting outside the sharing register.
- [ ] Logs, queues, caches, analytics, backups, subprocessors, and partners inventoried against live flows.
- [ ] Retention, reuse limits, and deletion/return at recipients backed by policies, tools, and evidence.
- [ ] Subject rights workflows locate recipients, coordinate corrections/deletions, and address valid exceptions.
- [ ] Breach notices kept separate from routine sharing notices; triggered when applicable conditions occur.
- [ ] High-risk sharing undergoes PIA/DPIA or equivalent review when required.
- [ ] Accountable owners step in to fix or pause flows whenever notices mismatch live processing.

## 27. Summary

1. **Sharing notifications let users understand where their data goes and why**; they are not processing licenses replacing grounds and purpose limits.
2. **There is no universal rule requiring a standalone notice per API call.** Weigh statutory duties, prior disclosures, substantive changes, data types, and subject expectations.
3. **Data maps and sharing registers bridge transparency prose and engineering.** Without knowing live flows, recipient descriptions cannot stay truthful.
4. **Minimize data before sharing**: send only fields needed for the purpose, to the right recipient, at the right time, scope, and retention.
5. **Responsibility does not end at API 200.** Address reuse, retention, subject rights, subprocessors, and deletion/return upon exit.
6. **Evaluate purpose, recipient, or tech changes before activation**, alongside notices, choices, and PIA/DPIA where required.
7. **Transparency must be verifiable:** approved content, timely release, accessible UX, and aligned with live transmitted data.

> **Core code-review question:** "If a data subject asks why *this field* went to *this recipient* at *this time*, how long it stays, and where it was disclosed, can the product team answer using flow maps, approved verdicts, active notices, and appropriate execution evidence?"
