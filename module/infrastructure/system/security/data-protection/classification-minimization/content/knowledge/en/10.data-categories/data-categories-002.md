# Contact data

**Contact data** is information used to **reach a specific person, organization, or point of contact** through channels such as email, phone, postal address, messaging apps, or registered communication channels. In business systems, this data category often includes the **contact point**, **contact role**, channel verification status, and **communication preferences**. A field should only be collected if there is a clear processing purpose and a demonstrable basis of necessity.

For example, an e-commerce app needs to notify customers about delivery status. It can use the communication channel chosen by the user; if physical delivery is required, the delivery address and sometimes the recipient's phone number may be needed for the courier. However, having an email, phone number, and address on file **does not mean** every system, employee, or partner needs all three.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, accurately identifying contact data enables **asset inventory, sensitivity labeling, defining purpose and sharing scope, and minimizing** collected fields. Those decisions directly govern masking, retention, deletion, and how logs, copies, backups, and test data are protected across the entire lifecycle.

## 1. Scope of Contact Data

Contact data is a **functional category**: information that enables one party to reach or route communications to another party. It may belong to an individual, a business representative, a package recipient, an emergency contact, or an operational account.

| Category | Examples | Common Purposes | Key Considerations |
| --- | --- | --- | --- |
| **Email** | Personal email, work email, support group email | Notifications, transaction confirmations, ticket replies | Emails can often identify or link to an individual; group emails can also contain personal names. |
| **Phone number** | Mobile, landline, call center number | Delivery coordination, support, channel verification | Mobile numbers can be used to search or link multiple accounts. |
| **Contact address** | Shipping address, mailing address, billing address | Delivery, postal notices, certain transaction obligations | Required granularity varies by operation; home addresses can carry high privacy risk. |
| **Messaging channel account** | Messaging platform ID, business contact account | Sending updates via chosen channel | Account IDs can link identities; using third-party APIs is a sharing flow requiring assessment. |
| **Contact preference** | Preferred channel, language, contact hours, marketing opt-out | Selecting how and when to communicate | May reflect user choices or rights; must be synchronized and respected per purpose. |
| **Channel status** | Verified email, changed phone number, undeliverable address | Choosing active channels, avoiding misdelivery | Verification status does not prove every communication activity is permitted. |
| **Third-party contact** | Proxy recipient's phone, guardian's email, emergency contact | Supporting special-purpose scenarios | Data belongs to someone not directly using the service; review basis, notice, and usage limits. |

Not every field containing the word "contact" is a reachable address. Conversely, a profile URL, messaging app identifier, or business account can serve as contact data even though it is neither an email nor a phone number.

### Distinguishing Contact Data from Other Data Categories

| Other Category | Relationship to Contact Data | Key Distinction |
| --- | --- | --- |
| **Identity data** | Email or phone number may also act as a login identifier | Using it as an identifier does not automatically permit sending ads or sharing with partners. |
| **Authentication data** | Phone/email may receive verification codes | Passwords, OTP codes, session tokens, and recovery keys are authentication secrets, **not** ordinary contact data. |
| **Location data** | Addresses can indicate location; GPS coordinates may aid delivery | Precise coordinates and movement history should not be bundled by default into a "contact" purpose. |
| **Transaction data** | Contact details attached to an order or invoice | You do not need the entire order history just to send an update for one specific order. |
| **Preference/consent records** | Storing channel choices, opt-in status, or notification opt-outs | Proof of choice and processing basis must be governed separately, not merely as a flag on a profile. |
| **Organization directory** | Work email, extension number, job title, and point of contact | Employee data may still fall under protection scope, even if users call it an "internal directory." |

A single field can belong to **multiple functional categories**. For instance, an email is both contact data and potentially an account identifier. A data catalog should record those usage roles rather than forcing each field into one category and overlooking related flows.

## 2. Sensitivity of Contact Data

There is no rule stating all contact data shares a single fixed sensitivity level. You must evaluate **content, data subject, linkability, purpose, sharing scope, and impact if misused or disclosed**.

| Scenario | Illustrative Risk Assessment | Control Direction |
| --- | --- | --- |
| Published general support email | Can be PUBLIC for the published address itself | Protect directory modification rights and prevent contact spoofing. |
| Work email tied to an employee | May be INTERNAL or CONFIDENTIAL depending on context and policy | Share on a need-to-know basis; do not automatically add to out-of-scope campaigns. |
| Customer personal email and phone number | Usually requires protection, e.g., CONFIDENTIAL in a reference matrix | Restrict readers, data exports, search, logging, and sharing. |
| Full delivery address tied to recipient name | Can pose high risk upon disclosure | Transmit only to parties needing it for delivery and only for the required timeframe. |
| Emergency contact or third party | Contains information about people other than the primary user | Restrict purpose, roles, recipients, and usage. |
| Dataset of millions of phone numbers | Volume and linkability amplify breach consequences | Govern bulk query/export rights, monitor access, and restrict copying. |
| Email accompanied by password recovery token in URL/log | Contains a secret enabling account takeover | Treat as highly sensitive content; do not treat merely as a "contact email." |

Labels like PUBLIC, INTERNAL, CONFIDENTIAL, and RESTRICTED are only a **reference model**, not a mandatory classification scheme. A phone number might be published for customer service yet also be private personal information for another individual. Decide based on the **actual asset and context**.

### Risks Emerging When Data Is Combined

An email alone can already link to an identity. When combined with delivery timestamps, phone numbers, home addresses, purchase histories, or support tickets, the dataset can allow reconstructing a person's behavior and relationships. Therefore:

1. Assess the **combined dataset**, not just individual column labels.
2. Restrict bulk lookup permissions and full contact-list download rights.
3. Do not treat hashed emails or partially masked phone numbers as guaranteed anonymous.
4. Assess inference/re-identification risk when exporting contact lists alongside region, age, or transaction history attributes.

## 3. Defining Processing Purpose Before Collection

A purpose must be specific enough to answer **why each contact point is used**. Describing it as "for communication" is insufficient when the system has multiple communication types and recipients.

| Specific Purpose | Data Potentially Needed | Data Typically Unnecessary |
| --- | --- | --- |
| **Sending order status** | Order ID, chosen or registered contact channel, status to notify | Date of birth, ID document photos, list of all old phone numbers |
| **Physical delivery** | Delivery address with sufficient detail; recipient name/phone when genuinely needed for delivery | Login email, ticket contents, full purchase history |
| **Replying to support tickets** | Ticket ID, appropriate reply channel, and content requiring handling | Home address or ID documents if unrelated to the ticket |
| **Verifying email control** | Email address being verified and securely managed verification challenge | Entire customer profile or other contact lists |
| **Reporting failed contact attempts** | Timestamp, channel type, aggregated success/failure counts | Full emails, phone numbers, and message bodies if unnecessary |
| **Sending marketing communications** | Permitted channel under applicable basis and preference, target recipient scope | Full address book, sensitive ticket data, unrelated third-party contacts |

**Transactional messaging** and **marketing** should not be merged into a single purpose. A user providing a phone number for delivery does not automatically mean that number is permitted for marketing campaigns.

For legal requirements regarding notices, consent, opt-out rights, or retention obligations, the organization must consult the **actual applicable framework**. No universal list of legal bases or retention periods fits every country and data type.

### Checklist Before Adding a Contact Field to a Form

- Can an **existing channel** be used instead of asking the user to re-enter it?
- Does this purpose require **email, phone, or both**? If both, why?
- Is the contact field needed only in **one business branch**, or immediately at registration?
- Can a **reference ID, channel preference, or verified status** be used instead of the raw value?
- Who is allowed to view the full value, and who needs only a masked version?
- Is the contact the **account owner, proxy recipient, or third party**?
- Are there rules for changing, verifying, expiring, and deleting the channel?

If a specific need for a field cannot be demonstrated, consider removing it rather than marking it required by default.

## 4. Example: From Over-Collecting Forms to Just Enough

Suppose an app has a "Report delayed delivery" feature. The user is logged in and the system knows the account associated with the order ID.

**Initial design – excessive data collection:**

~~~json
{
  "orderId": "ORD-1024",
  "issueType": "DELIVERY_DELAY",
  "fullName": "Khach Hang A",
  "personalEmail": "customer@example.test",
  "mobilePhone": "+84xxxxxxxxx",
  "homeAddress": "<full-address>",
  "emergencyContactPhone": "+84yyyyyyyyy",
  "preferredChannel": "EMAIL"
}
~~~

If the task only requires linking the ticket to the order and replying through an existing channel, this form duplicates far too much contact data—especially the home address and emergency contact phone number.

**Design for the standard flow:**

~~~json
{
  "orderId": "ORD-1024",
  "issueType": "DELIVERY_DELAY",
  "replyChannel": "IN_APP"
}
~~~

The system can retrieve stored contact information **only when needed to send an off-app notification**, after verifying authorization on the order and that the channel remains appropriate. If the user wants to specify a different email, ask for the new email only in that branch; if redelivery is needed, only then evaluate the delivery address.

Deciding **not to expose email in the request** does not mean any service may freely read the email. Every read must still be tied to purpose, authorization, required fields, and usage duration.

## 5. System of Record and Contact Data Inventory

Contact data often appears in many places: accounts, customer profiles, orders, notification platforms, CRMs, support services, analytics stores, and messaging providers. Therefore, clearly designate the **System of Record (SoR)** for each attribute and which copies are permitted for each purpose.

| Attribute | Illustrative SoR | Reasonable Consumers | Lifecycle Questions |
| --- | --- | --- | --- |
| Default contact email | Customer profile service | Notification service, support service per purpose | When a user changes email, which consumers need updates? |
| Login/verification email | Identity service | Authentication service | Is it permitted for marketing notifications? Do not assume by default. |
| Recipient phone number for an order | Order/fulfilment service or business-designated source | Assigned delivery partner | Is this an order snapshot or a profile copy? |
| Active shipping address | Ordering/fulfilment system within authoritative scope | Delivery and incident-handling services | When the profile address changes, should addresses on past orders change? |
| Channel communication preference | Preference service | Notification router | Are opt-outs or channel changes synchronized? |
| Marketing opt-out list | Consent/preference management per policy | Marketing delivery systems | In what scope and duration must suppression proof be retained? |

An SoR cannot be determined solely from a **database name**. You must know which system has authority to validate values, who may modify them, which fields are transaction snapshots, and how conflicts are resolved.

### Reference Inventory Metadata

~~~yaml
assetId: customer-contact-profile
logicalCategory: CONTACT_DATA
sourceSystem: customer-profile-service
dataOwner: customer_operations
technicalOwner: customer_platform
environment: production
classification: CONFIDENTIAL
fields:
  - name: contactEmail
    purposeRefs: [ACCOUNT_COMMUNICATION, SUPPORT_RESPONSE]
    classification: CONFIDENTIAL
    verifiedStateSource: email_verification_service
  - name: contactPhone
    purposeRefs: [DELIVERY_CONTACT]
    classification: CONFIDENTIAL
  - name: preferredChannel
    purposeRefs: [NOTIFICATION_ROUTING]
    classification: INTERNAL
consumers:
  - system: notification-service
    allowedFields: [contactEmail, preferredChannel]
    purposeRef: ACCOUNT_COMMUNICATION
  - system: delivery-service
    allowedFields: [contactPhone]
    purposeRef: DELIVERY_CONTACT
retentionPolicyRef: CONTACT_PROFILE_RETENTION
deletePropagationRef: CONTACT_DATA_DELETE_FLOW
reviewTriggers:
  - new_contact_channel
  - new_consumer
  - new_processing_purpose
  - retention_change
~~~

This example is purely **descriptive metadata**, not a configuration automatically understood by a product. A field like `preferredChannel` may seem low-sensitivity in isolation, but the overall record level still depends on identifiers and accompanying data. Verification status must be tied to a **specific channel**, never inferred to mean the entire account or all phone numbers are verified.

## 6. Data Map: Where Does Contact Data Travel?

An email address may travel from a form to the SoR and then flow through queues, notification providers, audit logs, caches, and export files. The diagram must capture error branches, temporary copies, and partner storage.

~~~mermaid
flowchart TD
    U["User updates contact channel"] --> API["Profile API: auth and validation"]
    API --> SOR["Contact profile SoR"]
    SOR --> PREF["Preference / notification routing"]
    PREF --> QUEUE["Notification delivery queue"]
    QUEUE --> PROVIDER["Approved messaging provider"]
    QUEUE --> DLQ["Retry / dead-letter queue"]
    API --> AUDIT["Minimal audit event"]
    SOR --> BACKUP["Policy-based backup"]
    SOR --> SUPPORT["Masked support view"]
    PROVIDER --> DELIVERY["Delivery result / status"]
    DELIVERY --> PREF
~~~

For each node and flow, the data map must describe:

1. **Fields transmitted:** email values, phone numbers, reference IDs, verification statuses, message content, or delivery result metadata.
2. **Purpose and recipients:** transactional notifications, support, marketing, or channel verification; specific services and partners.
3. **Sensitivity and protection requirements:** storage, read access, APIs, controls in transit and at export.
4. **Generated copies:** queues, retries/DLQ, caches, rendered templates, logs, backups, attachments, and test environments.
5. **Retention/deletion:** duration by purpose, expiration mechanisms, updates on channel change or preference withdrawal.
6. **Governance owners:** data owner, technical owner, consumer owner, and receiving vendors where applicable.

**Deleting an email from a profile** does not guarantee the email disappears from pending queue messages, logs, export files, or mailing platforms. Likewise, updating a phone number in a profile does not automatically alter the recipient number stored as a snapshot on a past order. Those distinctions must be codified as business and lifecycle rules.

## 7. Validating, Normalizing, and Verifying Contact Data

Incorrect contact details can cause the system to **send information to the wrong person** or fail to complete business workflows. Distinguish three concepts:

- **Validation:** checking that a value has the proper type/format, sufficient length, and conforms to syntax or business rules.
- **Normalization:** storing in a consistent format for querying, display, and avoiding discrepancies (e.g., international phone number format).
- **Verification:** confirming that the user controls or is authorized to use a contact point at the time of verification, via a specific method and assurance level.

**Syntactic validity does not mean an address exists**, and an email verified yesterday does not prove permanent control. Channels can be changed, reassigned, or no longer belong to the user.

### Email

- Validate syntax using an appropriate library and enforce size/character limits; do not treat simple regexes as proof that an email exists.
- Verify through an appropriate flow when the purpose requires proving email receipt capability; enforce retry limits and challenge expiration.
- Avoid over-normalization: do not arbitrarily strip dots, plus-addressing suffixes, or alter the local-part across all email providers.
- Separate **contact addresses** from authentication secrets or tokens sent via email.
- When changing a login email, consider verification mechanisms, security alerts, and updating downstream consumers per policy.

### Phone Numbers

- Use a regional/context-aware phone handling library; normalized formats like E.164 aid storage and exchange, though reachability still requires verification.
- Do not treat phone numbers as immutable identifiers: numbers can change owners or be recycled.
- If using OTP to verify a number, limit validity window, retry attempts, and send rate; never write OTPs or authentication info to logs.
- Avoid placing phone numbers in cache keys, URLs, filenames, or public IDs when unnecessary.

### Postal Addresses

- Distinguish **shipping address**, **billing address**, and **mailing address**; they are not always identical.
- Request only the granularity required for the task: regional reports do not need street numbers or recipient names.
- Normalize formatting per region, but avoid automatically overwriting user-entered data with guesses that might cause misdelivery.
- If using external address verification/geocoding services, assess transmitted fields, recipients, purpose, and vendor retention duration.
- For third-party recipients, define conditions permitting address use and restrict communication outside delivery purposes.

## 8. Contact Data and Purpose-Based Communication Rights

**Having a contact address, having verified it, and being permitted to send a given message type** are three distinct states. Designs must explicitly capture applicable policies and preferences for each purpose.

| Scenario | Data to Consider | Risk if Conflated |
| --- | --- | --- |
| Sending order notifications | Transactional channel and appropriate contact status | Misdelivery or failure to notify |
| Sending promotional messages | Processing conditions and marketing preference per applicable policy | Using delivery data for unapproved marketing purposes |
| Verifying email/phone | Specific channel, verification session, time-limited challenge | Treating one-time verification as permission to use every channel |
| User requests stopping marketing | Suppression state and update evidence | Legacy systems continue sending due to missed updates |
| Contacting a proxy recipient | Defined delivery channel and purpose | Using a proxy recipient's number for account creation/marketing |
| Handling emergency contacts | Clear activation conditions, usage rights, and necessary scope | Misusing third-party data for unrelated activities |

An **opt-out request** does not necessarily mean deleting all traces of the choice; depending on regulations and policy, the system may need to retain **minimal suppression evidence** for an appropriate duration to avoid mistakenly re-contacting the person. Conversely, do not use retaining opt-out status as an excuse to keep full interaction histories or sensitive content indefinitely.

### Contact Preference Metadata Model

~~~json
{
  "contactPointRef": "cp-481",
  "channel": "EMAIL",
  "verificationStatus": "VERIFIED",
  "verifiedAt": "2026-11-30T09:30:00Z",
  "preferences": {
    "transactional": "ENABLED_WHEN_APPLICABLE",
    "marketing": "DISABLED"
  },
  "policyVersionRef": "CONTACT_PREF_POLICY_V1"
}
~~~

This example contains no raw email. In practice, the meaning and basis of each status must be defined, linked to evidence, and tied to enforcement rules. Do not infer from `marketing=DISABLED` that all communications—including notifications necessary for transactions—follow the exact same rule.

## 9. Returning Only Necessary Contact Data in APIs and UIs

Suppose a support screen needs to show which channel is selected and allow an agent to send a ticket-related notification. It may not need the full email address or phone number if sending is executed via a controlled service.

**Overly broad response:**

~~~json
{
  "customerId": "C-42",
  "fullName": "Khach Hang A",
  "primaryEmail": "customer@example.test",
  "allPhones": ["+84xxxxxxxxx", "+84yyyyyyyyy"],
  "shippingAddresses": ["<address-1>", "<address-2>"],
  "marketingPreference": "DISABLED",
  "ticketStatus": "OPEN"
}
~~~

**Restricted response for a ticket dispatch screen:**

~~~json
{
  "ticketRef": "T-42",
  "ticketStatus": "OPEN",
  "replyChannel": "EMAIL",
  "contactDisplay": "c***@example.test",
  "canSendTicketReply": true
}
~~~

Masked values support display only; **the original remains in the authoritative store** and must be protected. If an agent needs to correct a contact channel, that action should go through an authorized and appropriately verified workflow rather than arbitrarily editing a ticket copy.

### Boundary Control Pseudocode

~~~text
function sendSupportReply(actor, ticketRef, message):
    ticket = supportService.findAuthorizedTicket(actor, ticketRef)
    if ticket is null:
        deny()

    purpose = "SUPPORT_RESPONSE"
    contact = contactService.resolveAllowedChannel(
        accountRef = ticket.accountRef,
        purpose = purpose
    )
    if contact is null:
        return "NO_ALLOWED_CHANNEL"

    notificationService.sendToContactReference(
        contactRef = contact.reference,
        template = "SUPPORT_TICKET_REPLY",
        content = validateReplyContent(message)
    )

    auditEvent(
        actorRef = actor.reference,
        purposeRef = purpose,
        ticketRef = ticketRef,
        result = "SEND_REQUESTED"
    )
    return "ACCEPTED"
~~~

This pseudocode emphasizes having services **send via a contact reference** instead of passing raw email/phone values through every layer. Real applications must authenticate and authorize on the ticket, enforce rate limits and communication policies, sanitize notification content, handle errors, and assess messaging providers.

## 10. Masking, Tokenization, and Secure Contact Data Storage

| Measure | Suitable When | Limitations |
| --- | --- | --- |
| **Do not collect or copy** | The task does not require contact values | Preferred option whenever the purpose can be fulfilled without the data. |
| **Masking** | Partial display is needed for users/staff to recognize a channel | Still potentially linkable; does not eliminate the original data. |
| **Redaction** | Logs, exports, or notifications do not need raw details | Must accurately identify fields and apply before transmission. |
| **Contact reference/token** | Services only need to reference a channel without viewing raw values | Mapping system must be protected; if re-linkable, it is not anonymous. |
| **Encryption** | Storing/transmitting contact values requiring protection | Requires key and decryption access management; does not replace authorization or purpose limitation. |
| **Aggregation** | Reporting contact counts or delivery success rates | Small groups or combined datasets can still cause inference. |

**Do not use simple hashing as the sole measure to anonymize emails or phone numbers.** The space of phone numbers and common email addresses can be guessed; even keyed hashes or tokens require assessing linkage risk, key management, and usage purpose.

For example, when a dashboard only needs daily failed email delivery rates, it generally does not need raw email lists. Aggregate inside an authorized processing zone and export counts instead of partially masked emails.

## 11. Contact Data in Logs, Caches, Queues, and Copies

Contact fields easily leak into auxiliary systems because they are transmitted across many services. Contact data classification is meaningful only when protections follow all copies.

| Origin Point | Leakage Example | Controls to Apply |
| --- | --- | --- |
| **HTTP access logs** | Email address or token in URL/query string | Use route templates, keep secrets/emails out of URLs; redact sensitive fields. |
| **Application logs** | Printing full profiles or contact requests | Log only event, correlation ID, channel type, and necessary outcome. |
| **Notification provider logs** | Recipient address, message body, and delivery metadata | Assess provider permissions, retention, and data scope. |
| **Queues/retry/DLQ** | Messages containing entire contact profiles, retained long after errors | Minimal payload, restricted read permissions, age limits, retry/purge procedures. |
| **Cache** | Email used as cache key or full profile in cached objects | Use reference IDs, TTL and invalidation, consider snapshots/persistence. |
| **File exports** | CSVs containing bulk emails/phone numbers | Restrict fields, recipients, download rights, expiration, and track shared files. |
| **Backups** | Snapshots retaining modified or deleted contact records | Protect per content, retention, restore controls, and prevent restoring expired data. |
| **Dev/test** | Copying production contact lists to test messaging | Use synthetic data and block real sends; exceptions must be assessed, protected, and purged. |

### A Better Log Event

~~~json
{
  "event": "notification_delivery_attempt",
  "correlationId": "req-9b73",
  "channel": "EMAIL",
  "templateRef": "ORDER_UPDATE",
  "providerResult": "ACCEPTED",
  "durationMs": 58
}
~~~

This log contains neither raw contact addresses nor message content. Even so, `correlationId` can link back to a user via another system, so it still requires classification, restricted access, and appropriate retention. Never log OTPs, passwords, recovery links, `Authorization` headers, or verification codes merely to diagnose a delivery request.

### Do Not Overlook Errors and Retries

When a messaging provider fails, messages may loop in retry queues or move to a DLQ. If messages retain raw contact values, copies can outlive expectations, DLQ readers may see raw data, and outdated contacts may keep receiving messages from stale messages.

Designs must decide when to use a **transaction-time snapshot** versus **looking up the currently active channel at send time**. That choice depends on purpose, obligations, and ensuring the right recipient; do not apply one blanket rule to all notifications.

## 12. Retention, Updates, and Deletion of Contact Data

Contact data changes frequently. Some historical records must be retained for transactions or specific obligations, while copies created for sending notifications may reach end-of-purpose much sooner. Policies should distinguish:

- **Active contact profile:** contact points still valid for the account and defined purposes.
- **Change history:** retain only when needed for audit, disputes, or specific obligations, with restricted readers.
- **Transaction-level details:** may be a snapshot needed for receipts/fulfilment or dispute resolution; distinct from the current profile.
- **Communication preference evidence:** may be needed within a sufficient scope to honor opt-outs or prove an action, per applicable regulations.
- **Messages/logs and copies:** have distinct lifecycles across notifications, queues, providers, backups, and test data.

### When a User Changes Email or Phone Number

1. Identify the **SoR and subject** authorized to modify the channel.
2. Perform verification at an assurance level suited to the purpose.
3. Record the change and update/revoke the old channel per policy.
4. Notify consumers via protected APIs/events; inspect status of pending messages.
5. Check caches, search indexes, messaging providers, and related exports.
6. Avoid logging full old and new values when references and action types suffice.

### Upon a Valid Deletion Request or End of Purpose

1. Identify the processing basis and requested data scope.
2. Consult the inventory/data map to locate SoR, queues, caches, notification providers, file exports, logs, backups, and tests.
3. Apply deletion, invalidation, granularity reduction, or obligation-based retention at each target per procedure.
4. Handle contact copies in secondary environments and document justified exceptions.
5. Verify data is not improperly resurrected via backups or replaying stale messages.
6. Retain minimal evidence of the request and outcome within appropriate retention limits.

**There is no universal retention period for all emails, phone numbers, or addresses.** Retention must align with purpose, obligations, and policy. Deleting from a profile does not mean invoice, transaction, log, or backup data are handled identically; state the actual outcome at each scope clearly.

## 13. Special Scenarios: Third-Party Contacts and Business Contacts

### Proxy Recipient Phone Number

A buyer places an order for a relative and provides the recipient's phone number. This is **third-party contact data**. Fulfilment systems may need to contact the recipient during order execution, but should not automatically add this number to marketing lists, new customer profiles, or unrelated analytics.

You must consider how the buyer provided the data, the valid processing scope, data recipients, and how related correction/deletion requests are resolved. Exact conditions depend on applicable regulations.

### Emergency Contacts

An HR form may collect an emergency point of contact. This narrow purpose does not automatically allow using that number for surveys, advertising, or account creation. Contact should only be initiated in scenarios matching defined policy, with profile safeguards in place.

### Work Directories

Work emails and desk extensions may be shared within an organization for coordination. However, do not assume every employee's mobile number is public. Directories must distinguish approved published fields, internal-only fields, and fields with specific restrictions.

### Contacts No Longer Owned by the Previous Holder

Emails can be deactivated and phone numbers recycled. Sending sensitive information to an old channel can expose data to whoever now controls it. For high-impact actions, redesign verification steps and minimize notification content rather than relying indefinitely on past verification status.

## 14. Testing and Monitoring Contact Data Policies

| Test Case | Expected Result |
| --- | --- |
| Logged-in user creates a ticket | Do not force entering email, phone, or address unless required by the branch. |
| User submits extra contact fields outside schema | API rejects or handles per policy without storing excess fields. |
| Unassigned staff reads customer email | Access denied; cannot bypass via another endpoint. |
| Screen only needs channel confirmation | Displays masked value or appropriate status only. |
| User changes email/phone | New channel verified when required; consumers receive updates per workflow. |
| Old channel becomes invalid | Pending and retry messages do not continue sending sensitive data unchecked. |
| User opts out of marketing | Marketing systems honor applicable status without wrongly blocking other notification types. |
| Operational report export | Does not export email/phone lists when only counts are required. |
| Trigger notification delivery failure | Logs/traces contain no OTPs, tokens, full emails, or unnecessary content. |
| Message enters DLQ | Has proper read permissions, retention, and cleanup. |
| Run tests with synthetic data | Does not send real emails/SMS outside authorized test scope. |
| Expiration or deletion request | Copies are processed and reconciled against the data map. |

Monitor indicators such as misrouted message rates, unverified contact points used in verification-required flows, expired queues/DLQs, exports containing excessive fields, denied access counts, and unsynchronized update/deletion requests. Measuring these **must not inadvertently generate new logs containing full contact data**.

## 15. Case Study: Delivery and Customer Support App

An e-commerce platform has these systems:

~~~text
customer-profile: accountId, email, mobilePhone, preferredChannel
orders: orderId, accountId, recipientName, recipientPhone, deliveryAddress
support: ticketId, accountId, customerMessage, replyEmail
notification-queue: orderId, email, mobilePhone, messageBody
marketing-export: accountId, email, mobilePhone, purchaseHistory
analytics: orderId, deliveryStatus, city, email
test-db: copy of customer-profile with partially masked email
~~~

The product team proposes three tasks:

1. Notify the buyer of a delayed order via the appropriate channel.
2. Count delayed orders by city and week.
3. Run a promotional campaign across all phone numbers in the system, including proxy recipient numbers.

**Task:** identify contact data across systems, propose required fields per task, choose contextual classification levels, list where copies are created, and design update/deletion mechanisms.

### Suggested Solution

**Task 1 – Delay notification.** Use the order ID and selected channel via an authorized notification service. Do not send both email and phone number or the full address if only one channel is used. Verify recipient, channel status, non-excessive message content, and queue/retry handling.

**Task 2 – Weekly/city report.** Source data may need status, timestamp, and city at appropriate granularity; the output only needs week, city, total orders, and delayed orders. Emails, phone numbers, and full addresses do not serve this purpose. Assess small-order-count groups and export permissions.

**Task 3 – Marketing.** You cannot assume proxy recipient numbers may be used for promotions just because they appeared on orders. Evaluate purpose, legal basis, communication conditions under applicable rules, opt-in/opt-out rights, and recipient scope. A sound design is excluding proxy recipient numbers from marketing systems and considering permitted outreach only within specific scope after assessment.

**Data map and classification.** Copies in `notification-queue`, `marketing-export`, `analytics`, and `test-db` must be evaluated by content and linkability. A test database with partially masked emails **is not guaranteed anonymous**; assess whether `accountId` and auxiliary data still allow re-identification.

**Lifecycle.** Upon email or phone updates, the SoR executes the update and consumers handle stale channel states. Upon end-of-purpose or valid requests, address data across profiles, order snapshots, support, queues, exports, messaging providers, logs, backups, and tests per respective policies.

### Self-Assessment Checklist

- Did I distinguish **contact data, identity data, and authentication secrets**?
- Is every email, phone number, address, or messaging channel collected with a **clear purpose**?
- Did I identify whether data belongs to the **account owner or a third party**?
- Did I distinguish **validation, normalization, and verification**, without mistaking one-time verification for permanent usage rights?
- Are transactional and marketing communication rights **evaluated separately**?
- Can messaging use a **contact reference** or masked display instead of copying raw values?
- Do APIs, logs, queues, DLQs, caches, exports, backups, and tests have proper **field allowlists, access controls, and retention**?
- When a contact point changes or expires, are there mechanisms to **update, revoke, process copies, and reconcile**?
- Are retention and deletion decisions based on **purpose, obligations, and real evidence**, rather than an arbitrary universal timeframe?

**Expected learning outcome:** learners can identify and categorize contact data, explain contextual sensitivity, select necessary contact fields for a purpose, control access and sharing by role, apply masking and data-reduction measures, and design and verify update, retention, and deletion workflows spanning SoRs, logs, copies, vendors, and test environments.
