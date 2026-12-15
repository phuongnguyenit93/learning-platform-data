# Integrating an Email Delivery Service

## 1. Learning Objectives and Context

After this lesson, learners will be able to:

- Analyze email flows from when the product creates a send request through provider delivery, webhook intake, and status handling.
- Distinguish transactional emails, service notifications, marketing, and surveys by actual purpose.
- Define roles of the operating organization, email provider, recipients, and onward subprocessors.
- Design minimal payloads, safe templates, suppression mechanisms, and pre-send choice checks.
- Protect email addresses, message bodies, recipient lists, metadata, tracking pixels, links, logs, and webhooks.
- Establish retention, deletion, data subject rights workflows, and vendor governance.
- Design testing, monitoring, and incident response playbooks for email integrations.

In the `SECURITY_DATA_PROTECTION_PRIVACY` module, privacy must be protected throughout the personal data lifecycle: purpose specification, collection minimization, transparency, data subject rights, Privacy by Design, sharing management, retention, deletion, and impact assessments. Email integration is a classic example: email addresses are identifiers, message bodies may be sensitive, tracking builds behavioral profiles, and webhooks/logs can retain copies longer than expected.

**Scenario:** a booking platform wants to send confirmations, reminders, and newsletters using an external email service. Engineering proposes sharing a single API key, passing the entire customer profile so templates pick fields freely, enabling default tracking, and storing webhooks indefinitely. That design is convenient, yet expands shared data scope, complicates honoring choices, and makes deletion requests hard to fulfill.

> **Principle:** before every send, the system must establish purpose, recipient, minimal data, and authorization conditions. After sending, the organization must still manage copies, metadata, tracking, webhooks, and related rights requests.

## 2. Identifying Email Types and Purposes

Do not lump every email under "email notifications." Message type and purpose determine required data, sending conditions, content, opt-out rights, and state management.

| Email Type | Example Purpose | Minimal Data Potentially Needed | Points to Assess |
|---|---|---|---|
| Transactional confirmation | Booking confirmation, orders, account changes | Recipient address, reference ID, status | Transaction processing conditions; avoid adding unrelated promos. |
| Service notification | Security alerts, service changes, event reminders | Recipient address, event type, actionable info | Necessity, urgency, minimal content. |
| Marketing | Newsletters, offers, feature promos | Recipient address, choice status, approved segment | Marketing conditions, opt-in/opt-out, and anti-spam laws. |
| Survey | Collect experience feedback | Address or invite code, survey type | Is identification needed, or can surveys be anonymous? |
| Support | Reply to user inquiries | Address, ticket ID, needed response details | Avoid sending unnecessary sensitive profile records. |
| Verification | Email verification, password reset | Address, short-lived token, safe metadata | Never log tokens; links must expire and stay purpose-bound. |

### 2.1. Transactional Emails Do Not Automatically Permit Marketing

Providing an email to receive a booking confirmation does not mean the person opted into promotional newsletters. Systems must separate transactional, service notification, marketing, and survey purposes. Never inject promotional banners into transactional emails simply because templates have space. If combining content, assess purposes, processing conditions, transparency, and applicable anti-spam regulations.

### 2.2. Writing Purpose Statements

Example:

> Use the verified email address and appointment reference ID to send booking confirmations and schedule-change notifications for that appointment. Exclude diagnoses, counseling notes, or marketing data from the transactional send pipeline.

A clear purpose statement dictates which fields get sent, which templates apply, who can invoke the API, and what data the provider retains.

## 3. Determining Parties and Roles

The operating organization usually determines the purpose of sending mail. The email provider may process data on instructions, yet actual roles must be assessed per activity. A provider might process some data under instructions while conducting independent operations governed by separate terms.

| Party | Role to Assess | Control Points |
|---|---|---|
| Recipient | PII principal/recipient depending on data and relationship | Provided notices and enabled to exercise applicable rights. |
| Operating organization | Likely controller | Defines purpose, processing conditions, templates, recipients, and retention. |
| Email provider | Likely processor | Processes per instructions, security, access limits, retention, and incident support. |
| Cloud/queue provider | Likely processor or subprocessor | Protects messages, queues, logs, and backups. |
| Analytics/tracking vendor | Role depends on activity | Controls pixels, click tracking, identifiers, and secondary uses. |

Never assign roles based solely on product names or contract headers. Examine who sets purposes, who decides essential means, who strictly follows instructions, and whether the vendor uses data for its own purposes.

### 3.1. Verify Contracts and Real Operations

Before integrating, examine:
- Service scope and data categories received by the vendor.
- Processing instructions and vendor staff access permissions.
- Subprocessors, processing locations, and data transfers.
- Storage configs for message contents, metadata, suppression lists, and event logs.
- Retention periods, deletion/return procedures, and offboarding workflows.
- Incident notification/cooperation and assistance with subject rights.
- Any use of data for analytics, benchmarking, ads, or model training.

Contract terms must align with actual configurations and operations. A blanket "data security" pledge does not replace inspecting tracking, retention, and access rights.

## 4. Data Flow of an Email Integration

~~~mermaid
flowchart TD
    A["User performs action"] --> B["App / business API"]
    B --> C["Check purpose and choice state"]
    C --> D["Build minimal payload"]
    D --> E["Email queue"]
    E --> F["Email worker"]
    F --> G["Email provider API"]
    G --> H["Recipient mailbox"]
    G --> I["Provider events / webhook"]
    I --> J["Webhook gateway"]
    J --> K["Event processor"]
    K --> L["Suppression / delivery status"]
    K --> M["Audit metadata"]
    B --> N["Data inventory / rights workflow"]
    N --> O["Retention and deletion jobs"]
~~~

This diagram is a reference model. Production systems may add caches, dead-letter queues, provider dashboards, exports, backups, and tracking vendors.

| Hop | Data Potentially Stored | Risk |
|---|---|---|
| App database | Email, preferences, transaction details, reference IDs | Use beyond purpose or overly broad access. |
| Queue | Recipient, template, content variables, retry metadata | Stale messages linger after withdrawal or deletion. |
| Worker | Payload, API keys, provider errors | Raw payloads leak into logs/tracing. |
| Provider | Recipient, content, IP/metadata, delivery status | Subprocessors hold separate copies and retention. |
| Mailbox | Actual email, attachments, links | Recipients forward or archive externally. |
| Tracking | Open pixels, clicks, device/browser signals | Behavioral tracking and profile linkage. |
| Webhook | Event ID, event type, URL, timestamp | Replay, spoofing, duplicates, or over-retaining payloads. |
| Analytics | Send, open, click, bounce metrics | Behavioral profiling beyond stated purpose. |

## 5. Payload Data Minimization Design

Never send entire user profiles to an email provider. Build dedicated payloads per message type containing only required fields.

### 5.1. Minimal Payload

Appointment confirmation example:

~~~json
{
  "message_ref": "msg_demo_7f2a",
  "template_id": "appointment-confirmation-v2",
  "recipient": {
    "email": "test.person@example.invalid"
  },
  "variables": {
    "appointment_reference": "apt_demo_104",
    "scheduled_at": "2026-12-10T09:00:00+07:00",
    "service_name": "Online Consultation"
  },
  "purpose_code": "appointment_confirmation"
}
~~~

This data is synthetic. Even appointment IDs and service names must be checked to ensure they do not reveal sensitive service categories. Consider using an authenticated login link to view details rather than placing sensitive info in subjects or bodies.

Exclude the following unless strictly needed:
- Full names when a generic greeting suffices.
- Birth dates, home addresses, ID numbers.
- Diagnoses, clinical notes, health information.
- Purchase histories or browsing behavior.
- Full customer profiles.
- Session tokens, passwords, API keys, or secrets.
- Internal analytics/scoring attributes.

### 5.2. Projection and Allowlisting at the Producer

Never serialize full entities or use object spreads. Construct a new object containing strictly permitted fields.

~~~typescript
type AppointmentEmailPayload = {
  messageRef: string;
  templateId: "appointment-confirmation-v2";
  recipientEmail: string;
  appointmentReference: string;
  scheduledAt: string;
  purposeCode: "appointment_confirmation";
};

function toAppointmentEmailPayload(record: {
  id: string;
  email: string;
  scheduledAt: string;
  diagnosis?: string;
  privateNotes?: string;
  marketingSegment?: string;
}): AppointmentEmailPayload {
  return {
    messageRef: createOpaqueMessageReference(),
    templateId: "appointment-confirmation-v2",
    recipientEmail: record.email,
    appointmentReference: record.id,
    scheduledAt: record.scheduledAt,
    purposeCode: "appointment_confirmation"
  };
}
~~~

This is an illustrative example. Address validation, purpose checks, recipient state checks, and provider call authorization must happen in an authoritative service. `createOpaqueMessageReference()` is fictional, not a standard API.

## 6. Managing Email Addresses and Verification States

Email addresses are typically personal data and often login identifiers. Control accuracy and usage.

- Normalize formatting per policy without altering address semantics.
- Verify address control before appropriate sensitive operations.
- Avoid displaying full emails in dashboards, tickets, or logs unless needed.
- Restrict who can view, change, or export addresses.
- Record verification source and timestamp where needed.
- Handle bounces, invalid addresses, and address updates.
- Never treat past email receipt as proof the person consented to all purposes.

An address may be shared across a family, team, or organization. Emails sent there risk being read by others; weigh content carefully, especially for health, financial, legal, or children's data.

## 7. Preferences, Consent, and Suppression

**Preferences** reflect choices or states for receiving communications by purpose/channel. A **suppression list** blocks sending to an address/subject for defined reasons such as unsubscribes, complaints, or invalid addresses.

| Status | Meaning |
|---|---|
| Transactional eligibility | Conditions to send specific transactional emails under purpose and applicable rules. |
| Marketing preference | Marketing choice state by channel and purpose. |
| Unsubscribe | Recipient opted out of one or more marketing categories within defined scope. |
| Complaint suppression | Provider flagged a spam complaint; must block further sends per policy. |
| Hard bounce | Address cannot receive mail; do not retry indefinitely. |
| Invalid/unknown | Unverified or unclear state; never infer permission. |
| Legal/operational restriction | Restrictions under defined policy or obligations. |

Never use a single `subscribed` boolean for all emails. Do not treat marketing unsubscribes as rejecting essential security alerts; conversely, never abuse transactional labels to bypass marketing choices. Each send category needs dedicated rules and privacy/legal review when warranted.

### 7.1. Check Status Immediately Before Sending

States can change after a message enters a queue. Therefore:
1. When enqueueing a message, store the purpose code and preference version reference.
2. Right before calling the provider, check the latest delivery eligibility and suppression state.
3. If the choice for that purpose was withdrawn, cancel the unsent message.
4. Use idempotency keys so retries do not create duplicate emails.
5. When providers report complaints or unsubscribes, update the authoritative source system.
6. Define how to handle retrying, scheduled, or already provider-accepted messages.

~~~mermaid
flowchart TD
    A["Email send request"] --> B["Identify purpose and email type"]
    B --> C["Verify recipient and address"]
    C --> D{"Eligible to send?"}
    D -->|"No / unclear"| E["Do not send; log minimal reason"]
    D -->|"Yes"| F["Check suppression and preferences"]
    F --> G{"Permitted by policy?"}
    G -->|"No"| E
    G -->|"Yes"| H["Build allowlisted payload"]
    H --> I["Send via provider"]
    I --> J["Process status/webhooks"]
~~~

Checks must run server-side; never rely on unverified UI states or client-submitted checkboxes.

## 8. Templates, Subjects, and Email Content

Emails can appear on lock screens, shared devices, previews, or get forwarded. Subject lines and preview text can leak data.

Prioritize:
- Neutral subjects; avoid naming diagnoses, sensitive services, or inquiry contents.
- Include only enough detail for the recipient to recognize the event.
- Use authenticated secure links to view details when appropriate.
- Exclude long-lived tokens or sensitive data from query strings.
- Enforce tight expirations and strict purpose scoping on verification/reset links.
- Avoid attachments containing profiles; if essential, protect the channel and verify recipients.
- Test templates against missing values, special characters, and shared mailboxes.

Safer content example:

**Subject:** Update regarding your appointment

**Body:**

> We updated your appointment details as requested. Sign in to your account via the official app or website to view details. If you did not make this change, contact support through official channels.

Real messages require proper support contacts. Generic copy must never obscure critical security alerts.

### 8.1. Template Injection and Untrusted Data

- Context-aware HTML and URL escaping.
- Never allow users to inject raw HTML or scripts.
- Never pass unvalidated free text into headers, subjects, or recipient fields.
- Prevent CRLF/header injection.
- Never allow templates to query full profiles arbitrarily.
- Version templates and review changes before release.

## 9. Tracking Pixels, Open Tracking, and Click Tracking

Email providers may offer open tracking, click tracking, device detection, or approximate location. This can constitute personal data processing and behavioral profiling.

Risks include pixels logging open timestamps, IPs, or user agents; redirect links carrying recipient codes; clicks linking to accounts; combined signals revealing daily routines; and analytics outliving transactional data.

Before enabling tracking, ask:
1. Is it genuinely needed for a defined goal?
2. Can non-identifying aggregate counts suffice?
3. Is tracking necessary for transactional emails?
4. What are applicable processing conditions, notices, and choices?
5. Can it be disabled per message type or recipient group?
6. How long do identifiers persist and who accesses them?
7. Does the provider use tracking data for its own purposes?

Never leave open/click tracking on by default merely because an SDK provides it. Measuring technical delivery/bounces or campaign-level aggregates may be sufficient.

## 10. Securing API Keys and Provider Permissions

API keys can authorize sending mail, reading statuses, managing lists, editing templates, or exporting data. Not all keys carry equal risk.

- Use a secret manager or approved secret management system.
- Never commit keys into source code, shared config files, or logs.
- Separate keys by environment and function; apply least privilege.
- Restrict permissions to read recipient lists, message bodies, and exports.
- Rotate and revoke keys per procedure; verify old keys stop working.
- Secure provider dashboards with MFA where available.
- Monitor changes to templates, sender domains, suppression lists, and webhook endpoints.
- Never share production keys in local/test environments.

Placeholder config example:

~~~text
EMAIL_PROVIDER_API_KEY=<secret-from-secret-manager>
EMAIL_PROVIDER_ENDPOINT=<approved-provider-endpoint>
EMAIL_TEMPLATE_VERSION=appointment-confirmation-v2
EMAIL_WEBHOOK_SECRET=<secret-from-secret-manager>
~~~

These placeholders are not real secrets. Systems must load secrets at runtime from a secret manager without recording values in repositories, command histories, or logs.

## 11. Webhooks: Verification, Anti-Replay, and Idempotency

Providers may send webhooks for `delivered`, `bounced`, `deferred`, `complained`, `unsubscribed`, or `opened`/`clicked` if tracking is active.

### 11.1. Webhook Checks

- Verify signatures using the provider's official mechanism.
- Check timestamps and acceptance windows to mitigate replay attacks.
- Use event IDs or idempotency keys to prevent duplicate processing.
- Validate event types and schemas; reject unexpected fields.
- Never trust emails or statuses in payloads without verifying the origin.
- Never let webhooks trigger re-sends or alter purposes.
- Enforce rate, payload size, and content-type limits.
- Never write raw PII payloads into access logs or error trackers.

### 11.2. Simulated Handler Example

~~~typescript
type ProviderEvent = {
  eventId: string;
  type: "delivered" | "hard_bounce" | "complaint" | "unsubscribe";
  messageRef: string;
  occurredAt: string;
};

async function handleProviderEvent(
  request: SignedWebhookRequest
): Promise<void> {
  verifyProviderSignature(request);
  verifyTimestampWindow(request);

  const event = parseAndValidateMinimalEvent(request.body);

  if (await eventStore.hasProcessed(event.eventId)) {
    return;
  }

  await eventStore.markProcessing(event.eventId);

  switch (event.type) {
    case "hard_bounce":
    case "complaint":
    case "unsubscribe":
      await suppressionService.applyProviderSignal(event);
      break;
    case "delivered":
      await deliveryStatusService.record(event.messageRef);
      break;
  }

  await eventStore.markProcessed(event.eventId);
}
~~~

This is pseudocode. Recording processing/processed states requires transactions or equivalent atomicity. If a worker crashes mid-flight, safe retries and incomplete-state detection are required.

## 12. Queues, Retries, and Idempotency

Email queues often hold recipient addresses, templates, content variables, and metadata. Retaining messages too long or retrying improperly can send emails after choices change.

Required controls:
- Attach purpose codes and message references to each message.
- Never put raw PII into queue names, metric labels, or trace baggage.
- Enforce TTLs on pending messages.
- Re-check preferences/suppression prior to provider calls.
- Use a stable idempotency key scoped to one logical message.
- Backoff retries with max attempt caps and dead-letter handling.
- When canceling messages, verify queues, workers, and provider schedules do not proceed.
- Purge expired messages or messages tied to closed accounts where appropriate.

### 12.1. Race Condition Between Unsubscribe and Queue

Suppose a user withdraws consent at 10:00 while a marketing message entered the queue at 09:58. If workers check status only at enqueue time, the email still goes out at 10:05.

Mitigations:
1. Update state in the authoritative data store.
2. Emit cancellation signals or invalidate unsent messages.
3. Workers check latest state immediately before calling the provider.
4. Use appropriate concurrency controls for simultaneous updates.
5. Log cancellation evidence without storing message content.

Once accepted by the provider or delivered to a mailbox, removing the message from your queue cannot recall it.

## 13. Recipient Controls and Misdirected Sends

Major email risks include sending info to the wrong person or exposing other recipients' addresses.

- Never put independent recipients in `To`/`CC`; send individually or use appropriate mechanisms per use case.
- Derive recipients from verified account/transaction records; never trust client-supplied emails at send time.
- Check address changes and verification status.
- Avoid merging recipient lists across tenants or environments.
- Inspect attachments, template variables, and links before sending.
- Use synthetic data in staging; block staging from emailing real people outside an allowlist.
- Require extra approval for large campaigns or sensitive groups.
- Avoid putting recipient names/emails in public URLs or logs.

For bulk campaigns, separate eligible segments, suppression lists, bounces/complaints, unverified addresses, and test lists. Before sending, verify counts, list sources, purposes, templates, and error handling. Have a pause/kill switch ready if misdirected sends occur.

## 14. Logging, Auditing, and Observability

Never log raw email bodies, tokens, API keys, or full recipient lists for debugging.

Minimal metadata may include:
- Opaque message reference.
- Purpose code and template version.
- Provider request/event ID.
- Status (`accepted`, `delivered`, `bounced`, or `suppressed`).
- Timestamps and standardized error codes.
- Protected service/tenant codes if needed.
- Checked policy/preference version.
- Webhook verification outcome.

Restrict full emails in general logs, subjects/bodies, attachments, reset tokens, identifying tracking URLs, and raw provider responses containing PII.

Distinguish auditing from analytics. Auditing verifies actions, permissions, and decisions; analytics measures metrics for separate purposes. They differ in access permissions, retention, and granularity. Never copy audit logs into analytics simply for dashboard convenience.

## 15. Retention and Deletion Across the Email Lifecycle

| Asset | Retention/Deletion Questions |
|---|---|
| Source email address | Still needed for account/transactions? How is it updated or deleted? |
| Preferences/suppression | What minimal info must remain to honor choices and prevent re-sending? |
| Queue payloads | TTL and cleanup for canceled/expired messages? |
| Provider contents | How long does the provider keep bodies/recipients? Can they be deleted or restricted? |
| Delivery events | Need granular records or only aggregate statuses? |
| Tracking | Purpose, identifiers, and lifespan? |
| Raw webhook bodies | Can only standardized metadata be kept? |
| Logs/tracing | Separate retention and masking? |
| Exports/reports | Recipients, link expiration, and copies? |
| Backups | Upon restore, are deleted records handled properly? |
| Recipient mailbox | Organizations typically lack control over copies post-delivery. |

### 15.1. Suppression Lists and Erasure Requests

A nuance to evaluate: a user requests deleting their email address, yet the organization needs a minimal marker so it does not keep sending marketing against their withdrawn choice.

Determine the purpose and retention conditions for suppression; whether a state or hashed/tokenized form can replace plaintext emails; access limits; duration; applicable statutory/exception basis; isolating suppression from marketing profiles; and evidence proving suppression data is never used for sending or profiling.

Never delete suppression records only to accidentally re-import the address from an old source and email someone who opted out.

### 15.2. Recall Limitations

Organizations control databases, queues, and contracted providers. However, emails delivered to mailboxes can be saved, forwarded, or downloaded by recipients. Therefore:
- Identify what data the organization controls.
- Delete/restrict across in-scope systems.
- Request vendors handle copies per applicable terms.
- Never promise deleting emails from recipient mailboxes if technically impossible.
- Clearly note exceptions or unverifiable portions.

## 16. Handling Data Subject Rights

Email integrations must support access, rectification, erasure, objection, or choice withdrawal requests where applicable.

**Access:** identify sent emails, purposes, fields sent to providers, delivery/tracking/complaint statuses, and involved vendors. Respond within scope without disclosing others' data or unnecessary secrets.

**Rectification:** when users update emails, verify the new address; never auto-flip marketing preferences to opt-in; update source systems and providers/suppression per purpose; handle stale queues and in-scope copies.

**Choice withdrawal:** update preferences in the authoritative store; cancel unsent marketing messages; sync suppression; block marketing campaigns and API sends; inspect retries, scheduled campaigns, and old export lists.

Unsubscribing is not merely toggling a UI switch.

## 17. Cross-Region Vendors and Data Transfers

Email providers may store, analyze, or route data across multiple regions and subprocessors. Identify processing countries/regions, storage locations, support access locations, subprocessor lists, cross-border transfer conditions, contractual/technical safeguards, and mechanisms for rights, retention, deletion, and incident response.

Never assume TLS, encryption at rest, or signing a contract satisfies every data transfer requirement. Evaluate data types, roles, jurisdictions, and actual operations.

## 18. Protecting Sensitive Emails and Vulnerable Groups

Emails can leak via shared devices, previews, and forwarding. For health, financial, children's, or sensitive support content:
- Use neutral subjects; avoid mentioning medical conditions or sensitive details.
- Put minimal information inside message bodies.
- Prefer authenticated, expiring links to view details.
- Avoid sending sensitive attachments when safer alternatives exist.
- Verify representatives and authorized recipients in children's contexts.
- Never assume a parent's email is always appropriate for disclosing every detail about a child.
- Weigh risks when emailing corporate addresses or shared mailboxes.
- Offer alternative support channels when users cannot access email.

## 19. Privacy Testing for Email Integrations

Testing whether the provider returns `202 Accepted` is insufficient. Test purposes, data, permissions, recipients, queues, and lifecycles.

| ID | Scenario | Expected Result |
|---|---|---|
| E01 | Generate transactional confirmation | Payload contains only fields approved for transactional purpose. |
| E02 | User ineligible for marketing | API/worker refuses send and logs minimal reason. |
| E03 | Unsubscribe while message is queued | Worker cancels marketing message before provider call. |
| E04 | Provider returns hard bounce | Address handled per policy; no infinite retries. |
| E05 | Invalid webhook signature | Rejected; preference/status unchanged. |
| E06 | Duplicate webhook delivery | Processed idempotently; no duplicate tasks. |
| E07 | Payload includes unallowlisted `health_note` | Producer/collector rejects or strips per policy; test catches it. |
| E08 | Template receives HTML/script input | Safely escaped; content not executed. |
| E09 | Email address changed | Stale queues and verification states handled properly. |
| E10 | Valid erasure request | In-scope systems processed and evidence logged. |
| E11 | API key revoked | Sends stop safely; secret absent from logs. |
| E12 | Staging sends outside allowlist | Request blocked. |
| E13 | Sending to recipient group | Addresses not leaked via `To`/`CC` or attachments. |
| E14 | Template expanded | No extra fields emitted due to entity changes. |
| E15 | Retry after transient error | Idempotency prevents duplicates and re-checks latest preference. |

### 19.1. Testing with Synthetic Data

Use `.invalid` domains, fake reference IDs, and markers like `TEST_HEALTH_NOTE_DO_NOT_SEND`. Post-run, inspect requests to provider sandboxes/mocks, queues, dead-letter queues, app logs, tracing, error trackers, webhooks, and dashboards. Confirm markers appear only where intended and never reach providers if forbidden.

Never use real health records to test whether emails leak when synthetic fixtures can reproduce the flaw.

### 19.2. Pass Criteria

- No sends when purpose or eligibility is unclear.
- No out-of-allowlist fields in payloads.
- Preferences/suppression checked pre-send.
- Webhooks verified and protected against replay/duplicates.
- Secrets absent from code and logs.
- Retention/deletion covers queues, providers, events, and copies.
- Test evidence and exception owners documented.

## 20. CI/CD Integration and Release

~~~mermaid
flowchart TD
    A["Email integration pull request"] --> B["Review purposes and data-flow"]
    B --> C["Schema/payload allowlist tests"]
    C --> D["Preference/suppression tests"]
    D --> E["Webhook signature/idempotency tests"]
    E --> F["Template/XSS/header tests"]
    F --> G["Retention/deletion tests"]
    G --> H{"Critical tests pass?"}
    H -->|"No"| I["Block release and fix"]
    H -->|"Yes"| J["Deploy staging with provider sandbox"]
    J --> K["Canary and inspect outbound payloads"]
    K --> L{"Criteria met?"}
    L -->|"No"| M["Pause sends, investigate, remediate"]
    L -->|"Yes"| N["Roll out with monitoring"]
~~~

Before production:
- Verify sender domain and DNS per provider requirements.
- Verify environment-specific API keys and webhook secrets.
- Run tests against internal recipient lists.
- Check template versions, subjects, and tracking flags.
- Verify suppression sync and unsubscribe propagation.
- Check send limits and kill switch.
- Record approvers, deployed version, and evidence.

## 21. Production Monitoring

| Metric | Meaning | Notes |
|---|---|---|
| Accepted/delivered rate | Technical delivery state | Does not prove the user read it. |
| Bounce rate by type | List accuracy and deliverability | Avoid building unnecessary profiles. |
| Complaint rate | Signal mail is unwanted | Requires appropriate suppression. |
| Suppression enforcement failures | Attempts to send to blocked recipients | Priority investigation required. |
| Payload schema violations | Out-of-allowlist fields | Classify sensitivity and destinations. |
| Webhook signature failures | Spoofed requests or misconfiguration | Investigate before concluding. |
| Duplicate send rate | Idempotency/retry bugs | Assess recipient impact. |
| Deletion propagation status | Where requests remain pending | Never treat `UNKNOWN` as `PASS`. |
| Provider access changes | Role/API key modifications | Audit and review periodically. |

Never use open rates as a privacy quality metric. If tracking is unnecessary, disable it. If valid measurement purposes exist, define conditions, scope, and retention.

## 22. Email Incident Response

Common scenarios:
- Misdirected email or exposed recipient list.
- New template leaks sensitive data in subject/body.
- Leaked API key abused to send spam or export lists.
- Spoofed webhook corrupts suppression state.
- Compromised provider/subprocessor.
- Queues fail to cancel messages after choice withdrawal.
- Tracking pixels or links configured beyond purpose.

### 22.1. Initial Actions

1. Halt affected campaigns or message types using appropriate kill switches.
2. Revoke suspected compromised keys/secrets and verify related permissions.
3. Pause webhooks or isolate endpoints if spoofing is suspected.
4. Preserve minimal evidence under restricted access; never paste entire messages into tickets.
5. Identify message types, recipients, data fields, timeframe, and destinations.
6. Inspect queues, providers, tracking, exports, and copies.
7. Assess individual impact and notification obligations under applicable regulations.
8. Coordinate with the provider to block, investigate, and remediate within their control.

### 22.2. Wrong Recipient Example

A confirmation email naming a sensitive service goes to an old address. Stop further sends to that address; check accepted/delivered/bounce status; verify whether others' info or attachments were included; assess impact; check whether the provider supports recall without promising mailbox deletion; verify the correct address before resending; record decisions, certainty levels, and preventive measures.

`Delivered` is a technical delivery status, not proof the intended person read the message.

## 23. Integration Example: Appointment Confirmations and Newsletters

A platform sends two email types: appointment confirmations/reminders and product newsletters. They may share a provider while keeping purposes and states isolated.

Design:
- Separate transactional and marketing templates.
- Separate purpose codes and service invocation permissions.
- Distinct payload allowlists.
- Verify address and send eligibility per message.
- Enable tracking only for assessed message types with valid conditions.
- Use a suppression service as the authoritative source for unsubscribes/complaints.
- Re-check suppression immediately before sending.
- Use verified webhooks to update minimal statuses.
- Set separate retention for queues, provider events, logs, and suppression.
- Scope provider dashboard permissions by duty.

### 23.1. Pre-Send Check Pseudocode

~~~typescript
type EmailPurpose =
  | "appointment_confirmation"
  | "appointment_reminder"
  | "marketing_newsletter";

async function maySend(message: EmailMessage): Promise<boolean> {
  const purpose = message.purpose;
  const recipient = await recipientRepository.get(message.recipientRef);

  if (!recipient || !recipient.emailVerified) return false;

  const policy = await purposePolicy.get(purpose);
  if (!policy || !policy.isEnabled) return false;

  if (await suppressionService.blocks(recipient.ref, purpose)) {
    return false;
  }

  if (policy.requiresPreference) {
    const preference = await preferenceRepository.get(
      recipient.ref,
      purpose
    );
    if (!preference || preference.status !== "allowed") return false;
  }

  return true;
}
~~~

This is pseudocode. Verification states, purpose policies, and suppression services must follow real policies. For transactional emails, never default to marketing consent rules; define distinct conditions and apply appropriate laws.

### 23.2. Templates Cannot Freely Query Profiles

Workers receive only approved template IDs, purpose codes, verified recipient references/addresses, minimal schema variables, message references, and idempotency keys. Templates must not query databases arbitrarily or fetch full user objects. Adding fields requires review and payload testing.

## 24. Implementation Checklist

- [ ] Distinguished transactional, service, marketing, and survey emails by purpose.
- [ ] Documented purpose statements and owners per send type.
- [ ] Identified roles of organization, provider, recipients, and subprocessors per activity.
- [ ] Assessed contracts, processing regions, support access, and provider retention.
- [ ] Payloads contain minimal fields enforced via allowlists.
- [ ] Subjects/bodies/links exclude unnecessary sensitive data.
- [ ] Templates escape inputs, prevent header injection, and are versioned.
- [ ] Preferences/suppression separated by purpose.
- [ ] Workers check latest state right before sending.
- [ ] Queues enforce TTL, bounded retries, and idempotency.
- [ ] API keys/webhook secrets managed securely and separated by environment.
- [ ] Webhooks verify signatures, timestamps, schemas, and prevent duplicates/replays.
- [ ] Recipients, attachments, and headers never expose other people.
- [ ] Tracking evaluated for purpose, conditions, transparency, and retention.
- [ ] Logs/audits store only needed metadata, excluding bodies, tokens, or secrets.
- [ ] Access/rectification/erasure workflows and appropriate suppression handling exist.
- [ ] Retention/deletion covers queues, providers, webhooks, logs, reports, and backups.
- [ ] Synthetic data, negative, staging allowlist, and canary tests implemented.
- [ ] Kill switches, misdirected-send/key-leak playbooks, and provider coordination channels ready.
- [ ] Metrics, owners, evidence, and re-review triggers defined.

## 25. Self-Check Questions

**Question 1.** A user enters an email to get booking confirmations. Why can't they be automatically added to the newsletter list?

*Hint:* purposes differ; processing conditions and choices must be evaluated separately.

**Question 2.** A marketing message entered the queue before the user unsubscribed. Is checking at enqueue time sufficient?

*Hint:* workers must re-check status right before provider calls and handle retries/scheduled jobs.

**Question 3.** Why not send the full customer entity to the provider and let templates pick fields?

*Hint:* excess payloads, broad permissions, logging, retention, and unintended schema drift.

**Question 4.** A provider webhook reports an unsubscribe, yet the signature is invalid. What should the system do?

*Hint:* verify origin before updating state; log error at metadata level and investigate.

**Question 5.** A user requests deleting their email address. Why evaluate suppression records separately?

*Hint:* avoid emailing against their withdrawn choice; define purpose, minimal scope, retention, and valid retention basis.

**Question 6.** The provider reports `delivered`. Can we conclude the right person read the email?

*Hint:* `delivered` is a technical state; mailboxes can be shared or forwarded.

## 26. Case Exercise: Provider Integration for a Health Platform

A health consultation platform handles booking, confirmations, follow-up reminders, and newsletters. It stores emails, phone numbers, appointment IDs, health notes, and marketing statuses. Engineering proposes:
- API receives full `user` and `appointment` objects.
- Open/click tracking enabled by default.
- All webhooks logged with full raw payloads.
- Messages retry indefinitely on transient provider errors.
- Unsubscribe updates only in the frontend.
- Provider retains event logs under unreviewed default settings.

Complete the following:

1. Draw the data flow from app through queue, worker, provider, mailbox, webhook, analytics, and backups.
2. Classify PII and identify sensitive data to exclude from payloads.
3. Write separate purpose statements for confirmations, follow-up reminders, and newsletters.
4. Analyze controller/processor/recipient roles and subprocessors requiring verification.
5. Design payload allowlists per email type.
6. Write a state model for preferences, unsubscribes, complaints, bounces, and unverified addresses.
7. Describe the unsubscribe race condition and how to prevent continued sends.
8. Build webhook verification, idempotency, and retry strategies.
9. Propose retention/deletion across databases, queues, provider events, suppression, logs, tracking, and backups.
10. Write at least 12 pre-release test cases, including misdirected sends and subject-line data leaks.
11. Propose production metrics and alerts with owners.
12. Write a playbook for when an email containing health notes goes to the wrong recipient.
13. Identify items requiring privacy/legal review before enabling tracking or transferring data to other regions.

**Completion criteria:** solutions must demonstrate clear purposes, minimal data, enforced choices, governed recipients, copy lifecycles, and test evidence sufficient to prove the integration does not expand privacy risk.

## 27. Conclusion

Integrating an email delivery service is a multi-hop personal data processing flow: request creation, purpose checks, payload assembly, queues, workers, providers, mailboxes, tracking, webhooks, logs, and copies. Each point can expose addresses, contents, relationships, or personal behaviors if improperly designed.

Responsible integration requires **separating purposes, minimizing payloads, enforcing preferences/suppression, securing templates and secrets, verifying webhooks, bounding retries, governing providers, managing retention and deletion, supporting subject rights, testing, and incident readiness**. Sent emails may pass beyond the organization's recall reach; therefore, minimizing data pre-send and verifying exact recipients are critical decisions from initial design.
