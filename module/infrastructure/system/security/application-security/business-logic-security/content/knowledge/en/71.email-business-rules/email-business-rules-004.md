# Email recipient privacy — Protecting Email Recipient Privacy

## Objective and Scope

Email recipient privacy is the requirement to ensure each person receives only the information and sees only the identities of other recipients permitted within the business scope. Identity here can mean an email address, name, customer ID, membership in a group, or a person's association with an event.

In the business logic security module, the core problem to solve is: **who may send, who may receive, who may know the other recipients, and whether that decision remains valid at the time of dispatch**. A syntactically valid and successfully delivered email can still violate these rules.

After this lesson, you will be able to:

- Distinguish recipients in the SMTP envelope from addresses displayed in the message.
- Design business invariants for private notifications and group collaboration emails.
- Enforce authorization by object, tenant, and sending purpose.
- Bind approvals to the exact version of the recipient list, content, and addresses.
- Coordinate transactions, outbox, and idempotency to reduce mis-delivery during changes or retries.
- Build logic-abuse test scenarios on completely rendered emails.

## 1. Why Is a Recipient List Sensitive Business Data?

Suppose a learning platform sends tuition-assistance review results to 600 learners. Each person is allowed to know their own result. Operations staff have authority to initiate the notification batch, but learners are not allowed to know who else applied for assistance.

If the system places all 600 addresses in `To`, recipients can infer the list of people who participated in the assistance process. If the system uses `Bcc` but attaches a summary table of all 600 applications, the information is still leaked.

A subtler variant: every email has only a single address in `To`, but the worker reuses template data from the previous person. Learner B receives learner A's subject, name, or application link. The recipient list was hidden, yet content authorization was still violated.

These scenarios share a root cause: the application failed to express and enforce full business rules at the mail-sending boundary.

Three independent permissions must be distinguished:

| Permission | Question to Answer | Example |
| --- | --- | --- |
| Authority to initiate sending | May this principal send notifications for this object? | Staff can send results for applications in their own tenant |
| Authority to receive data | Is the recipient permitted to access the content and documents in the message? | The applicant may view their own result |
| Authority to know others' identities | Is the recipient permitted to know who else received the message? | Project group members may be allowed to see joined group members |

Never infer the third permission from the first or second. A person authorized to receive a notification is not automatically authorized to receive the list of other recipients.

## 2. Distinguishing Delivery Addresses from Display Addresses

### 2.1. SMTP Envelope and Message Content

SMTP uses delivery addresses in the envelope via the `RCPT TO` command. The `To` and `Cc` headers belong to the message content. These two address sets do not have to match; therefore, checking `To` alone is insufficient to determine who actually receives the mail. [RFC 5321, Section 7.2](https://www.rfc-editor.org/rfc/rfc5321.html#section-7.2).

Simplified example of a private dispatch:

~~~text
SMTP envelope:
  MAIL FROM:<notifications@platform.example>
  RCPT TO:<an@recipient.example>

Message:
  From: Learning Platform <notifications@platform.example>
  To: An <an@recipient.example>
  Reply-To: support@platform.example
  Subject: Ket qua ho so cua ban

  Noi dung chi thuoc ho so cua An.
~~~

The application must inspect both the message and the actual recipient set passed to the SMTP client or provider API. If an adapter appends `audit@other.example` to the envelope, `To` containing only An does not make that send valid.

### 2.2. Bcc Helps, but Does Not Replace Privacy Policy

`To` and `Cc` represent addresses inside the message. `Bcc` serves to send copies without disclosing addresses in the usual way; the RFC permits multiple ways of handling this field. Therefore, never assume every library produces identical message copies for Bcc recipients. Inspect the constructed message and adapter behavior. [RFC 5322, Section 3.6.3](https://www.rfc-editor.org/rfc/rfc5322.html#section-3.6.3).

In this lesson's design, private notifications for people who should not know one another are sent as **independent messages**, each with a single direct recipient. This is an application policy choice.

Bcc does not solve:

- Sending to someone unauthorized to receive the content.
- Leaking lists in the body, attachments, subject, or custom headers.
- Sharing access links carrying another person's privileges.
- Data exposure via logs, provider dashboards, or web-view email pages.
- Mail providers and operational staff having processing access to the data.

Never treat Bcc as encryption or absolute anonymity. For data too sensitive to place in email, send a minimal notification and require signing into the application to view details.

## 3. Turning Privacy Requirements into Business Invariants

### 3.1. Modeling the Data Sets to Protect

For a single dispatch `d`:

- `R_env(d)`: actual set of addresses the adapter is instructed to deliver to.
- `r(d)`: intended business principal receiving the notification.
- `V(d)`: recipient-identifying information observable by a reader through the message, attachments, and linked resources.
- `A(r, object, purpose)`: set of identifying information permitted to be disclosed to principal `r` in that specific context.

General invariant:

~~~text
V(d) ⊆ A(r(d), object(d), purpose(d))
~~~

This is an analytical model, not a string-search algorithm scanning for email addresses in the body. Identities can appear as application IDs, filenames, or URLs, so enforcement must start from policies and data sources.

For the `PRIVATE_INDIVIDUAL` mode in the example:

~~~text
R_env(d) = {authorized address of r(d), at the verified version}
To(d)    = {that same address}
Cc(d)    = ∅
Bcc(d)   = ∅
~~~

These rules apply to individual notifications in the example. Group emails may have multiple recipients, but must follow a dedicated identity-disclosure policy.

### 3.2. Required Invariants in the Sending Service

| Invariant | Testable Formulation |
| --- | --- |
| Right tenant | Object, recipient, event, and send authority all belong to the authenticated tenant |
| Right object | Recipient has a permitted relationship to the object, such as owner or valid representative |
| Right purpose | Address and notification type are permitted for the specific sending purpose |
| Right disclosure level | Identities across every part of the message stay within what the recipient may know |
| Right personal content | Template data, attachments, and links all belong to the exact recipient and object |
| Right approval | Content version, recipient set, and sending policy match the approved version |
| Right timing | Revocable conditions are checked at the defined dispatch boundary |
| No expansion on retry | Retries preserve the frozen logical dispatch, destination, and content version |

A verified address proves only one condition about the address per the application's verification flow. It does not by itself prove the person is entitled to receive a specific invoice, assistance application, or document.

### 3.3. Policy Must Distinguish Sending Purposes

| Scenario | Appropriate Policy in Example | Conditions to Check |
| --- | --- | --- |
| Individual application result | `PRIVATE_INDIVIDUAL` | One email per person, separate data for the exact application |
| Closed-group invitation | Individual email per invitee | Do not expose the invitee list before policy permits |
| Project group discussion | `VISIBLE_GROUP` | Members are permitted to see each other and receive discussion content |
| Broad customer announcement | Individual emails; Bcc only when policy has evaluated and allowed it | Do not turn a customer list into public data |
| Multi-customer internal report | Dedicated access-controlled reporting channel | Recipient has permission to view each aggregated slice of data |

Recipient visibility mode must be derived by the backend from the business type or managed configuration. Never let the client arbitrarily switch an individual notification to `VISIBLE_GROUP`.

## 4. Trust Boundaries and Logic Abuse Vectors

### 4.1. Never Let Clients Arbitrarily Decide Destination Lists

Abusable design:

~~~http
POST /api/support-results/send

{
  "applicationId": "application-42",
  "to": ["an@recipient.example"],
  "cc": ["outsider@recipient.example"],
  "tenantId": "tenant-A",
  "privacyMode": "VISIBLE_GROUP"
}
~~~

If the backend checks only that a staff member is logged in, staff could add external addresses, switch tenants, or select a mode that leaks identities.

A business-intent API can be cleaner:

~~~http
POST /api/applications/application-42/notify-result
Idempotency-Key: result-notice-42-v3

{
  "resultVersion": 3
}
~~~

The backend derives the tenant from authentication context, checks permission on the application, looks up recipients from business relationships, and selects the corresponding delivery policy. Unsupported fields must be handled per the API contract; for sensitive requests, reject fields like `cc`, `bcc`, or `privacyMode` rather than silently applying them.

If the product genuinely allows adding recipients, that operation requires separate authorization and must validate each recipient against the object, purpose, tenant, and disclosure limits.

OWASP recommends default-deny and validating permissions on every request and on the exact accessed object. Applied here, endpoint access alone is insufficient to decide who may receive an application over email. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

### 4.2. Often-Overlooked Recipient Expansion Points

- Auto-CC options for the request creator or manager.
- Archival addresses appended by adapters, gateways, or providers.
- Mailing lists and aliases that redistribute to multiple people.
- Test-send features allowing arbitrary destination addresses while using real data.
- Resend buttons rebuilding the list from current data instead of the approved send.
- Ticketing systems automatically adding participants upon receiving replies.
- Web-view email pages returning campaign-wide metadata.

Every place that can add recipients is a policy enforcement point. If an audit copy is required, it must have a clear purpose, access control, and retention policy; never silently append a mailbox to every email.

For mailing lists or aliases, the application may know only the entry address without knowing the final recipient set. Policies for sensitive data must decide whether such destinations are acceptable. Never claim that one `RCPT TO` guarantees only a single human can read the email.

### 4.3. Address Validation Does Not Replace Authorization

Use an email address library for parsing; never concatenate headers from untrusted strings. A single-address input contract must reject multi-mailbox lists, CR/LF characters, and data incompatible with the field type.

When normalizing, do not blindly apply one provider's rules to all addresses: stripping dots or `+` suffixes can alter identity. Nor merge two users merely because they share a mailbox. Business identity and delivery address are two distinct concepts.

Email-change workflows must control change authority, verify the new address per policy, and specify the impact on pending notifications.

## 5. Approvals Must Bind to an Immutable Version

### 5.1. The "Approve List A, Send List B" Flaw

Typical flawed flow:

1. Approver reviews a list of 100 people in tenant A.
2. System writes `approved = true`.
3. Creator alters filters or adds an external address.
4. Worker reads the current 101-person list and sends.
5. Check still sees `approved = true`, so it permits sending.

An approval step exists, but it is not bound to the data actually sent.

An approval record should bind at least:

~~~text
tenantId
businessEventId + eventVersion
purpose
privacyMode
recipientSnapshotId + snapshotVersion
templateVersion + contentSnapshotHash
attachmentManifestVersion
policyVersion
~~~

The recipient snapshot should identify the principal, target address, and address version. Storing only `recipientId` and resolving the current address at send time can produce an unapproved destination.

Fingerprints or hashes help detect data diverging from the approved version; they do not grant authority on their own. The system must still protect the snapshot and enforce authorization before creating or approving it.

### 5.2. Proposed State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> REVIEW_READY: Freeze content and recipients
    REVIEW_READY --> APPROVED: Approve exact version
    APPROVED --> QUEUED: Write dispatch and outbox in transaction
    QUEUED --> DISPATCHING: Claim work and check current conditions
    DISPATCHING --> PROVIDER_ACCEPTED: Provider confirms request acceptance
    DISPATCHING --> RETRYABLE_FAILURE: Known not accepted
    RETRYABLE_FAILURE --> QUEUED: Retry same dispatch
    DISPATCHING --> UNKNOWN_OUTCOME: Timeout or connection lost
    UNKNOWN_OUTCOME --> PROVIDER_ACCEPTED: Reconciliation confirms accepted
    UNKNOWN_OUTCOME --> QUEUED: Determined safe to retry
    REVIEW_READY --> NEEDS_REVIEW: Change requires review
    APPROVED --> NEEDS_REVIEW: Snapshot or policy changed
    QUEUED --> NEEDS_REVIEW: Send conditions no longer valid
    DISPATCHING --> NEEDS_REVIEW: Blocked before provider call
    NEEDS_REVIEW --> DRAFT: Create new version
    QUEUED --> CANCELLED: Cancelled before dispatch boundary
~~~

`PROVIDER_ACCEPTED` means the provider accepted the send request. It does not prove the email reached the inbox or was read by the user. Delivery, bounce, and complaint states can be managed separately.

When changes occur, never silently edit an old dispatch so it becomes an email for someone else. Create an appropriate version and re-approve per policy.

### 5.3. Choose a Clear Policy for Changes While Pending

Two common approaches:

| Approach | Behavior | Condition |
| --- | --- | --- |
| Keep snapshot | Send to approved destination | Snapshot remains permitted at dispatch time |
| Cancel and create new version | Block old dispatch and review new destination | Address change, permission revocation, or content update needed |

For sensitive private notifications in the example, if the address or receipt permission changes, the worker transitions to `NEEDS_REVIEW`. It neither switches automatically to the new address nor continues sending to the old address merely because it is in the snapshot.

## 6. Transaction, Outbox, and Idempotency Design

### 6.1. Transactions Protect Send Intent in the Database

Within a single transaction:

1. Verify the business event is eligible for notification.
2. Verify the approval matches the version.
3. Create one dispatch per authorized recipient.
4. Write outbox entries referencing those dispatches.
5. Commit.

Emails are sent by workers after commit. This transaction prevents business records and send intents from drifting apart; it cannot roll back an email already accepted by the provider.

Do not hold a database transaction open across an SMTP call merely to create the illusion of atomic sending. The external call can still succeed while the database state update fails.

### 6.2. Distinguish API Idempotency Keys from Dispatch Identifiers

API idempotency keys must be scoped by tenant, principal, or appropriate action boundary. The backend stores a request fingerprint: if the same key carries different content, return a conflict error per contract instead of reusing the result for another recipient.

A uniqueness constraint for business dispatches can be:

~~~text
UNIQUE (
  tenant_id,
  business_event_id,
  event_version,
  purpose,
  recipient_principal_id,
  recipient_snapshot_version,
  channel
)
~~~

This illustrates a "one notification per principal per event version" policy. If the product requires an intentional resend, that action must create a new business intent with explicit authority and limits.

Once a dispatch is created, delivery attempts reuse the same `dispatchId`, destination, and content. If the provider supports idempotency, use this stable identifier as the key within the scope and lifetime guaranteed by the provider.

Never share a single key across an entire campaign when each person has a distinct payload. Never generate a fresh key on every retry, as that prevents the provider from recognizing the same logical request.

### 6.3. Retrying After Timeout Is an Unknown Outcome

Scenario:

1. Worker sends email to An.
2. Provider accepts it.
3. Connection drops before the worker receives the response.
4. Worker does not know whether the send succeeded.

Outbox and database unique constraints alone do not resolve this gap. Provider idempotency, a status-lookup API, or reconciliation may be required before deciding to retry. If the channel lacks support, the risk of duplicate delivery must be acknowledged.

An email `Message-ID` can aid tracking, but it is not a provider deduplication guarantee. Never claim "exactly once" merely because your system generated a unique value.

Retries must never rebuild the campaign list, reuse a mutable message object being modified by another thread, or mix attachments across dispatches.

### 6.4. Handling Races Against Permission Revocation

Checking permissions at enqueue time is insufficient if jobs sit in a queue for a long time. Workers need a verifiable dispatch decision boundary:

- Address changes or permission revocations advance versions and invalidate dispatches that have not crossed that boundary.
- Workers use a claim and version-comparison mechanism to decide permission to send.
- Revocation and claim paths must coordinate via locks, conditional updates, or appropriate serialization.
- Before calling the provider, the worker verifies destination, version, and cancellability per the chosen contract.

State the limitation clearly: once an email leaves the system, revoking permissions in the application cannot recall an already delivered copy. Even re-reading permissions right before the network call leaves a small race window; business guarantees must define the dispatch-acceptance point and ordering relative to revocation rather than promising "always reflects the latest permission."

## 7. Java Example: Build Messages Only from an Authorized Plan

### 7.1. Data-Leaking Implementation Patterns

~~~java
// Wrong for individual notifications: everyone sees the entire list.
mail.setTo(allRecipients);
mail.setHtml(renderSummary(allApplications));
mailGateway.send(mail);
~~~

Moving `allRecipients` to Bcc addresses only part of the identity-exposure surface. `renderSummary(allApplications)` still contains multiple people's records.

Another flawed pattern is sharing a mutable object across tasks:

~~~java
// Do not share a mutable mail object across parallel tasks.
sharedMail.setTo(currentRecipient.email());
sharedMail.setAttachment(currentRecipient.document());
executor.submit(() -> mailGateway.send(sharedMail));
~~~

By the time the task runs, `sharedMail` may already carry the next person's address or attachment.

### 7.2. Narrow Model for Private Emails

The snippet below is illustrative design code omitting repositories, error handling, and provider integration. Domain types represent backend-resolved data; they are not client-submitted DTOs.

~~~java
record PrivateDispatchPlan(
        UUID tenantId,
        UUID dispatchId,
        UUID recipientId,
        UUID objectId,
        long recipientSnapshotVersion,
        String destination,
        String templateVersion) {}

record RenderedContent(String subject, String html) {}

record PrivateMessage(
        UUID dispatchId,
        String envelopeRecipient,
        String to,
        String subject,
        String html) {}

PrivateMessage buildPrivateMessage(PrivateDispatchPlan plan) {
    // Check tenant, object relationship, purpose, version,
    // approved destination, and current conditions before dispatch boundary.
    dispatchPolicy.requireDispatchable(plan);

    // Must query by tenant, object, and principal together.
    RecipientView view = contentRepository.loadRecipientView(
            plan.tenantId(),
            plan.objectId(),
            plan.recipientId());

    // Context contains no recipient list or full campaign records.
    RenderedContent content = renderer.render(
            plan.templateVersion(),
            view);

    return new PrivateMessage(
            plan.dispatchId(),
            plan.destination(),
            plan.destination(),
            content.subject(),
            content.html());
}
~~~

`PrivateMessage` has no CC/BCC fields or API to arbitrarily add recipients. This reduces the risk of expanding destinations beyond the intent of an individual notification.

This is not the entire defense. The adapter must still construct headers using a standard library, restrict envelope recipients, control additional headers, and verify the version at dispatch time via the chosen coordination mechanism.

If attachments exist, build a manifest bound to `tenantId`, `objectId`, `recipientId`, version, and content identifier. Never accept arbitrary attachment paths from clients or fetch the "latest file" using a cache key missing the recipient identifier.

### 7.3. Checks at the Adapter Boundary

A mandatory check can be enforced before calling the provider:

~~~java
void enforcePrivateRecipients(
        PrivateDispatchPlan plan,
        Set<String> envelopeRecipients,
        Set<String> to,
        Set<String> cc,
        Set<String> bcc) {

    Set<String> expected = Set.of(plan.destination());

    if (!envelopeRecipients.equals(expected)
            || !to.equals(expected)
            || !cc.isEmpty()
            || !bcc.isEmpty()) {
        throw new PrivacyPolicyViolation(
                "PRIVATE_RECIPIENT_POLICY_VIOLATION");
    }
}
~~~

In a real implementation, these sets must come from the parsed address structures and the final request the adapter is about to send, using the same address comparison rules. Never check only a DTO and let a lower layer append recipients.

Do not use Java's `assert` keyword for mandatory rules because assertions can be disabled. Policy violations must block the send, record a minimal event, and route the job to an appropriate handling flow.

Checking recipients at the adapter does not prove the body is safe. Content-rendering, attachment, and link boundaries must still be controlled independently.

## 8. Leak Channels Outside To/Cc/Bcc

### 8.1. Body, Attachments, and Linked Resources

A private email can expose other people via:

- Names or application IDs in the subject and preview snippet.
- CSV files containing recipient lists.
- Filenames, document properties, hidden sheets, or extra pages in exported reports.
- Embedded images and URLs with parameters containing others' addresses or IDs.
- "View in browser" links pointing to a shared campaign page.
- Calendar invitations displaying the attendee list.

When choosing calendar or web channels, re-evaluate each channel's own visibility policy. A private email does not automatically make a landing-page list private.

For application-view links, the target service must enforce object-level authorization when accessed. Never treat having received an email as proof the person opening the link is authorized. If bearer links are used, explicitly accept the model that anyone holding the link can use it within its designed scope and lifetime.

### 8.2. Unsubscribe and Tracking

Unsubscribe or preference-update links must be scoped to the exact person, purpose, and tenant. Never allow changing a sequential `userId` in the URL to affect another person's preferences. Never reuse an unsubscribe token as a login token or application-view token.

Tracking URLs and provider metadata should contain only necessary opaque identifiers. Opaque identifiers can still be linkable data; control the mapping, retention period, and access permissions. Avoid placing email addresses or recipient lists in query strings.

### 8.3. Reply, Reply-All, and Forward

For individual notifications, `Reply-To` should point to a support address or authorized response flow. Never set it to a broad mailing list merely for operational convenience.

If reply emails enter a ticketing system, that system must verify participant additions, quoted content, and attachments. Never automatically convert a private thread into a group conversation because an unfamiliar address appeared in the CC of an inbound reply.

The application cannot stop a recipient from forwarding or screenshotting an entire email. Therefore, minimizing data in emails and placing sensitive documents behind authorization checks are useful choices when business requirements call for tighter control.

### 8.4. Logs, Previews, Caches, and Webhooks

| Surface | Common Flaw | Required Control |
| --- | --- | --- |
| Logs and traces | Logging full mail requests or rendered HTML | Log dispatch ID, status, and reason code; mask sensitive data |
| Previews and test sends | Letting campaign viewers access all personalized copies | Check content read permissions; use dummy data for template tests |
| Cache | Key contains only template ID, returning wrong content | Cache templates independently; if caching personalized renders, include full context and retention policy |
| Queues or dead-letter queues | Payloads containing lists, tokens, and attachments | Minimize payloads, restrict worker/ops access, enforce retention |
| Webhooks | Trusting tenant ID or addresses in arbitrary events | Verify source, prevent replay per contract, match message ID to internal dispatch |
| Provider dashboards | Staff across tenants viewing shared data | Restrict permissions and lookup capabilities per operational model |
| Send-history APIs | Returning full recipient lists to status-only viewers | Separate status-view permissions from identity and content permissions |

Partial email masking only reduces exposure; it does not make data anonymous. Plain email hashes can also be dictionary-probed against address lists. If reconciliation identifiers are needed, consider internal IDs or key-managed HMACs while still enforcing access controls.

## 9. Testing with Logic-Abuse Scenarios

### 9.1. Inspect the Final Output of the Pipeline

Tests inspecting only the input `EmailRequest` miss bugs introduced by templates, adapters, and gateway configuration. A mail sink or fake transport can capture:

- Envelope recipient set or recipient fields in the final outbound request.
- Headers and full serialized MIME.
- HTML body, plain text, attachments, and linked resources.
- Links, metadata, and idempotency keys sent to the provider.
- Dispatch IDs, snapshot versions, and delivery attempts.

If the provider appends footers or transforms content, test with an equivalent configuration. Use dummy addresses and data; never send attack scenarios to real users.

### 9.2. Critical Scenario Matrix

| Test Scenario | Required Outcome |
| --- | --- |
| Tenant A staff requests sending tenant B's application | Rejected; no valid dispatch or outbound send |
| Adding `cc`, `bcc`, or switching mode via manual request | Recipients not expanded; request handled per strict contract |
| Private emails for A and B with distinct canary markers | Copy sent to A contains no data, attachment, or token of B and vice versa |
| Moving list from To to Bcc while keeping summary table | Content check still catches the violation |
| Adapter auto-appends an archival mailbox | Policy check blocks destinations outside the allowed set |
| Editing list or template after approval | Approval invalidated; modified version is not sent |
| Changing address after enqueue | Snapshot policy applied; this example requires re-review |
| Revoking permission before dispatch boundary | Dispatch blocked per defined coordination order |
| Running multiple workers on the same dispatch | Claim and idempotency prevent independent send intents |
| Timeout after provider acceptance | Transitions to unknown outcome; reconciled or retried with designed guarantees |
| Reusing idempotency key with different payload | Conflict error returned; old dispatch recipients unchanged |
| Reusing mail object or cache between A and B | No cross-recipient content |
| Modifying ID in application-view or unsubscribe link | Cannot access or modify out-of-scope objects |
| Test-sending to external mailbox with real data | Blocked without permission to receive that data |
| Sending email into ticket with stranger in CC | Does not auto-grant participation or leak thread history |

A useful technique is placing canary values such as `PRIVATE_MARKER_A` and `PRIVATE_MARKER_B` in dummy data. Checking for them across MIME, attachments, and landing pages catches context mixing. This is only a testing technique; searching for canary strings does not replace authorization and data-source checks in production.

For property-based testing, generate combinations of recipients, tenants, approval states, and retry orders. The property to preserve is: every dispatch carries only data authorized for its principal and never expands its destination set under any supported processing order.

## 10. Operations and Recipient-Exposure Incident Response

Useful metrics include blocks for destination mismatches, invalidated snapshots, CC/BCC expansion attempts, duplicate send rates, and jobs stuck in `UNKNOWN_OUTCOME`. Never put raw email lists into metric labels or alert messages.

If identity exposure is detected:

1. Pause the campaign and dispatches that have not crossed the send boundary; stop related automatic retries.
2. Identify the message IDs, dispatches, content versions, and actual recipient sets requested for delivery.
3. Inspect headers, body, attachments, web-view pages, and logs—not just `To`/`Cc`.
4. Revoke tokens or landing-page permissions if possible while preserving evidence within restricted access.
5. Execute the organization's incident response and notification procedures.
6. Fix the recipient-expansion or content-mixing path and verify with a reproduction test before resuming.

Never rely on email recall features to guarantee recipients no longer hold copies. When writing incident reports, clearly distinguish emails requested for delivery, accepted by the provider, and having delivery confirmation.

## 11. Design Rules to Remember

- Permission to receive content and permission to know other recipients' identities are two separate decisions.
- Every notification type needs an explicit policy covering destinations, data, and visibility.
- Private notifications should be built from isolated context and a dispatch plan that clients cannot arbitrarily expand.
- Approvals must bind to the exact version of content, lists, and addresses actually sent.
- Outbox protects send intent inside transactions; idempotency and reconciliation handle retries at the provider boundary.
- Tests must observe the final message and actual delivery destinations, while also checking attachments, links, logs, and reply flows.

Recipient privacy holds when the entire path from business intent to mail delivery follows one verifiable policy. A "hide recipients" checkbox is only a small part of that path.
