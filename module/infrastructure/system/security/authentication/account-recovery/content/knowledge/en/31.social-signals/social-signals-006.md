# Contact abuse prevention

A service may use pre-registered contacts to assist with recovery when an account owner loses a password, MFA, passkey, or authentication device. This mechanism introduces another surface to protect: helpers may be spammed, tricked into forwarding codes, pressured to agree, or have their relationship with the account owner exposed.

**Contact abuse prevention** is limiting the ability to impact contacts and protecting the meaning of their responses. The goal is not merely reducing email or SMS counts. The system must prevent a recovery request from becoming a tool for harassment, relationship-graph enumeration, or unintended privilege grants.

## 1. Identifying roles and abuse patterns

In a recovery case, there are at least three roles:

- **Account owner:** the person who holds authority over the account needing recovery.
- **Requester:** the person executing the recovery flow; at the start of the flow they cannot be assumed to be the account owner.
- **Assisting contact:** the person participating in the recovery mechanism under service policy.

A requester who knows the account owner's name or email must not be permitted to send arbitrary notifications to everyone in their address book. Nor does a contact implicitly become authorized to change passwords or manage the account.

| Abuse pattern | Scenario | Consequence to prevent |
| --- | --- | --- |
| Notification flooding | Creating many cases and repeatedly clicking resend | Harassment, cost, eroding recipient vigilance |
| Approval fatigue | Continuous notifications with urgent prompts | Contact confirms just to stop being bothered |
| Contact enumeration | Probing account identifiers and reading API responses | Leaking email, phone number, or social relationships |
| Code-forwarding scam | Impersonating account owner or support staff | Code used for a case controlled by an attacker |
| Adding fake helper | Inserting a new address during recovery | Shifting the process to someone controlled by the attacker |
| Confirmation reuse | Using a response from an old case for a new request | Granting authority for an operation the contact did not approve |
| Collusion | One person controlling multiple addresses or multiple people defrauding together | Meeting confirmation count without independent evidence |

NIST SP 800-63B-4 describes recovery contacts as the addresses of trusted acquaintances set up to receive recovery codes, while also requiring ways to view and manage contacts. Someone found through a friend graph does not automatically become a recovery contact. [NIST SP 800-63B-4, Recovery Contacts](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery-contacts)

This lesson proposes design controls for both the flow of sending codes via contacts and the flow where contacts confirm assistance on the service. The two flows have different protocols; an arbitrary confirmation click must not be treated as equivalent to the recovery-code method described by the standard.

## 2. Protecting contact setup and changes

### 2.1. Choose contacts before an incident occurs

An assistance relationship must be established while the account owner can complete appropriate authentication requirements. A requester who has not proven authority over the account must not enter a new email and immediately use that email as recovery evidence.

An illustrative flow includes:

1. The account owner authenticates appropriately before proposing to add a contact.
2. The service sends a limited invitation, without flooding invitations while awaiting response.
3. Verify the contact destination per the designed protocol and record consent to participate.
4. Mark eligible only after setup requirements are completed.
5. Allow the account owner to manage the list and the contact to withdraw from the assistance role.

Consent to participate is a recipient-protection measure in this design. It does not mean that person automatically agrees to every future recovery attempt.

### 2.2. Changing contacts is a sensitive operation

An attacker could hijack a session and replace the entire list of helpers. Therefore, adding, replacing, or removing contacts must require appropriate authentication, notification via established channels, and risk assessment per policy.

A newly added contact should not immediately be usable to legitimize a recovery case already opened earlier. Waiting periods or other eligibility conditions may be applied, though a waiting period does not substitute for valid setup evidence.

Each relationship should have a version or stable identifier to distinguish before and after changes. When a contact is removed or withdraws, do not continue using an old snapshot to send notifications or accept confirmations.

## 3. Multi-dimensional notification rate limiting

Rate-limiting by IP alone does not stop senders distributing requests. Rate-limiting by a single case alone also does not stop creating new cases to start over.

| Limit dimension | Purpose | Gap if used alone |
| --- | --- | --- |
| Recovery session or case | Reduce resend clicks within the same flow | Creating new cases to evade limits |
| Account being recovered | Reduce concentrated impact on one account owner | A contact may be targeted across multiple accounts |
| Recipient | Protect one address from spam across multiple sources | Can be deliberately exhausted by a bad actor |
| Account–contact pair | Coalesce duplicate requests on the same relationship | Misses total notification volume reaching that person |
| Request source and device | Reduce automation from the same source | Insufficient against distributed sources |
| Service-wide and provider | Control cost, load, and mass-sending incidents | Does not replace per-recipient protection |

OWASP recommends preventing excessive automated forgot-password requests and avoiding responses that reveal account existence. That principle can be applied to recovery assistance requests; concrete limits must be designed for the service's risk level and channels. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request)

### 3.1. Coalesce requests instead of generating new notifications

In the illustrative design, an account–contact pair has only one pending assistance request for the same recovery purpose. Duplicate requests return the appropriate processing status without generating extra notifications.

A "resend" button must not indefinitely extend the case, reset counters, or create a new case ID to bypass limits. Switching from email to SMS should also not bypass the recipient's shared budget if both channels belong to the same established relationship.

Automatic reminders need a maximum count and stop conditions. Do not send reminders after the contact has declined, withdrawn from the role, blocked requests, or when the case has expired.

### 3.2. Avoid turning rate limits into a denial-of-service tool

Malicious actors may try to exhaust recipient budgets so real users cannot request help. The system needs to combine per-source limits, request coalescing, controlled queuing, and other eligible recovery paths.

Do not lock the owner's account simply because there are many unverified external requests. Throttling a spam source and altering a victim's access are two different actions.

CAPTCHA or delays can raise automation costs, but do not prove account ownership and do not replace notification-sending constraints.

## 4. Notification content must resist phishing and coercion

Notifications should be generated from service-controlled templates. Do not allow the requester to inject arbitrary paragraphs, support phone numbers, URLs, or urgent prompts into service-branded emails.

An initial notification only needs to state that there is an assistance request, how to open the official app or domain, and the right to decline. Details needed to identify the case are displayed only in an interface appropriate to the recipient's permissions.

Illustrative sample content:

> There is a recovery assistance request in the service. Please open the official app or site directly to view it. If you do not recognize the request, you can decline or report abuse. You do not need to confirm just to stop receiving reminders.

This is sample text, not a notification sent to an actual contact.

### 4.1. Clearly display what the recipient is assisting with

The confirmation UI needs to show the established account or relationship the contact is assisting, the case reference code, and the scope of the response. Do not use a generic "Agree" button if the response can contribute to re-granting access.

The principle of letting approvers recognize critical operation data appears in OWASP's transaction authorization guidance. Applying it to recovery is a design choice: contacts need to understand which case they are assisting and what effect their response has. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)

Details such as inferred device name or location are advisory only, may be inaccurate, and do not by themselves prove the requester is the account owner. Do not let requester-entered descriptions be displayed as verified facts.

### 4.2. Distinguish types of codes

Some recovery contact protocols intentionally let the helper receive and then pass a **dedicated recovery code** to the account owner. When supporting that model, clearly instruct which service the code belongs to, its purpose, and how to verify a legitimate request via an independent known channel.

Do not conflate this code with the contact's own sign-in OTP, password-change code, or verification code for a new address. Those codes must never be passed to the requester or support staff.

Dedicated codes can also be social-engineered. The protocol must still limit validity, attempt counts, account binding, and satisfy the overall recovery policy. A willing contact does not make every code or every request safe.

## 5. Bind responses to the right case and relationship

An assistance response must not be a client-sent `contactApproved=true` flag. The server must know which relationship, which case, and which operation scope the response belongs to.

Typical required constraints:

- Right account to recover and right tenant if the system is multi-tenant.
- Right `attemptId`, `contactRelationshipId`, and relationship version.
- Right purpose, such as recovery assistance, not enrollment invitation acceptance.
- Active validity window and open case state.
- Evidence that the responder controls the channel or authenticated per the method's protocol.
- Protections against reuse, transferring responses to another case, and double-recording.

Tokens or codes are generated by cryptographic randomness, narrowly scoped, and stored with a secure verifier. A token in a link should not automatically carry permission to change email, remove MFA, or open a sign-in session for the link holder.

### 5.1. Do not mutate state by merely opening a link

Mail readers, link scanners, and preview services may access URLs automatically. A `GET` request opening a page must not equate to agreeing to assist, declining, or blocking contact requests.

The view page needs an explicit next action. For flows using an authenticated session, protect state-changing actions against CSRF and verify permissions server-side. For capability-token flows, the token must bind to the right action, be checked, and be consumed under the designed protocol.

Do not log tokens or codes into access logs, analytics tools, or error messages. Do not use one long-lived token for all requests and all contact operations.

### 5.2. Assistance request lifecycle

```mermaid
stateDiagram-v2
    [*] --> ELIGIBILITY_CHECK
    ELIGIBILITY_CHECK --> SUPPRESSED: Ineligible or rate-limit exceeded
    ELIGIBILITY_CHECK --> PENDING: Allowed to send
    PENDING --> SUPPORTED: Valid response for the right case
    PENDING --> DECLINED: Recipient declines
    PENDING --> EXPIRED: Validity window ended
    PENDING --> REVOKED: Relationship or case revoked
    SUPPORTED --> REVOKED: Evidence no longer eligible
    SUPPRESSED --> [*]
    DECLINED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

`SUPPORTED` is only a contact evidence state in the example. It does not mean the account has been recovered. The recovery decision engine still has to enforce account requirements and other evidence if required by policy.

Provider reports that an email was sent, an SMS was delivered, or a link was opened are not valid assistance responses.

## 6. Preventing duplicate sends and handling changes while waiting

A common mistake is checking rate limits upfront, then multiple concurrent requests pass together and send multiple notifications. Budget reservation and send-job creation require proper concurrency control.

The following pseudocode describes the principle, not a complete implementation:

```text
requestContactHelp(attemptId, contactReference):
    load case and relationship from server data
    verify requester is permitted to reach the contact step

    in a concurrency-controlled transaction:
        verify case is still open and relationship is still eligible
        find pending request within the defined coalescing scope
        if already exists: return result without creating extra notification
        check and reserve send budget across applicable dimensions
        create request with relationship version and expiration
        create one outbox entry with deduplication key

    delivery worker:
        re-read state of case, request, and relationship
        if expired, blocked, or revoked: do not send
        send via provider with idempotency key if supported
        record delivery outcome, do not automatically record contact agreement
```

A client-rotatable idempotency key is insufficient to stop spam. The server needs a coalescing scope tied to the relationship, account, and purpose; generating additional UUIDs must not generate additional send budget.

An outbox helps control internal jobs but does not automatically guarantee the recipient sees only one notification. If the provider already received the request and the response was lost, retries can create duplicate sends. Provider deduplication capabilities, retry limits, and ambiguous-delivery handling are needed instead of infinite loops.

If a contact withdraws after a job is created, the worker must respect the new state before sending. If the relationship is revoked after responding, the grant issuer must check evidence validity at the time of use, per service policy.

## 7. Preventing collusion and duplicate-counting of social signals

Multiple addresses are not necessarily multiple independent people. One person may control multiple emails; multiple contacts may share a mailbox, device, or a compromised account.

The following should not be treated as independent evidence merely because a counter increases:

- Two addresses controlled by the same person.
- Two responses originating from a duplicated relationship.
- One contact responding multiple times for the same case.
- Multiple people repeating the same public information about the account owner.
- Number of friends, followers, or social media interactions.

The server can deduplicate responses by relationship identifier and verified destination. However, technical checks like two different emails do not prove two independent humans. That limitation must be noted in risk assessments.

If using a multi-contact threshold, policy must specify how eligible contacts are determined, how revoked evidence is handled, and the limits of the threshold. Do not automatically convert "two friends agreed" into MFA or permission to bypass other requirements.

Support staff must also not add a contact suggested by the requester on a call just to reach the required count. Exception branches require separate basis and audit trails, not altering counts so a case passes the decision gate.

## 8. Right to decline, block, and report abuse

Contacts must have a way to decline a case without agreeing first. If they have withdrawn, they should not continue receiving reminder chains merely because the account owner has not updated their list.

Choices must be distinguished:

| Choice | Impact in the illustrative design |
| --- | --- |
| Decline current case | Stops reminders for that case; does not automatically conclude the account owner is fraudulent |
| Withdraw from an assistance relationship | Relationship is no longer eligible for subsequent requests |
| Block invitations or requests from the service | Stops corresponding optional notifications to the confirmed destination |
| Report abuse | Generates a signal to handle abusive sources and behavior per policy |

Blocking privileges must bind to the recipient or an appropriately scoped capability. Someone who merely knows a contact's email must not be able to call an API to withdraw that person from all assistance relationships.

A narrowly scoped withdrawal via a secure link can be provided so recipients are not forced to create a new account just to stop being bothered. That link must not simultaneously grant recovery approval authority or affect other accounts.

Do not conflate blocking assistance requests with disabling all security notifications for the contact's own account. The two notification types have different purposes and policies.

An unverified abuse report should not automatically lock the victim's account or remove their factors. The system needs to handle false reports, rate-limit reporting sources, and give legitimate users an appropriate resolution path.

## 9. Protecting contact data and the relationship graph

Before the requester has sufficient privileges, do not return the full list of names, emails, phone numbers, or online statuses of contacts. Even partially masking addresses can reveal relationships; evaluate whether displaying anything at that step is genuinely necessary.

Do not return public results like "friend A declined while B hasn't read it yet". A general processing status is usually enough for the unverified stage and reduces the ability to pressure individuals.

In the datastore, use internal identifiers for relationships and control read access to real addresses. Plain hashes of emails or phone numbers do not provide reliable anonymity, because attackers can enumerate the value domain. If matching keys are needed for rate limits, HMAC with a protected key can be designed; that key remains sensitive linkable data.

Destination normalization must follow channel type and supported rules. Do not assume every email provider treats dots or address suffixes as equivalent, as mis-merging can affect other people.

Collect only relationships needed for recovery. Do not upload entire address books or scan public friends just to choose one helper. Define retention periods for invitations, responses, and abuse reports; do not keep personal conversation contents indefinitely.

## 10. Typical design scenarios

### 10.1. Multiple cases targeting the same contact

An attacker uses multiple access sources and creates many cases for one account. Each case sends only once, so per-case limits fail to detect the aggregate impact.

Limits by account, relationship pair, and recipient reveal this pattern. Duplicate requests are coalesced; the contact can block and report abuse. Do not respond by automatically locking the owner's account.

### 10.2. Recipient clicks agree to stop notifications

A contact continuously receives reminders and thinks confirming will make them go away. This is a failure of anti-coercion controls, even when tokens and signatures are all valid.

The UI needs clear decline and stop-reminder choices. The system must not be designed so agreeing is the easiest or only way to stop being harassed.

### 10.3. Moving a code to another case

A contact is asked to assist with an acquaintance's case, but the code or response is transferred to a different case. If the server only checks that the contact once confirmed without binding to `attemptId`, the attacker can reuse the evidence.

Binding purpose, account, case, relationship, and expiration prevents out-of-scope reuse. Each valid use must be handled consistently so two concurrent requests cannot consume one piece of evidence twice.

### 10.4. Contact no longer wants to participate

Someone withdraws from the relationship after the request is already queued. The worker ignores the new state and sends anyway, while the decision engine still counts the old confirmation.

The design must check eligibility both at send time and at evidence-use time. Account owners are guided to manage recovery options, but that inconvenience must not be used to force contacts to keep participating.

### 10.5. Two addresses controlled by the same person

A case meets the threshold of responding addresses, but the addresses are actually both controlled by the attacker. Meeting a technical threshold does not prove independence of principals.

The system must maintain social-signal limitations in policy and combine with eligible recovery methods. Do not automatically add MFA-removal authority merely because enough responses were received.

## 11. Operational signals and authorization boundaries

Useful signals include the number of assistance requests actually sent, deduplication rate, budget-blocked counts, recipient abuse reports, late callbacks, and evidence rejected for wrong scope. Separate provider-reported deliveries from valid responses.

Observe across multiple dimensions to detect both one source targeting many contacts and many sources targeting one contact. Avoid putting real addresses, tokens, or entire social graphs into metric labels and broadly readable logs.

A strong contact-protection flow simultaneously upholds these constraints:

1. Only eligible contacts receive rate-limited assistance requests.
2. Repeated requests do not automatically generate extra notifications or refresh budgets.
3. Recipients can decline, withdraw, and report abuse without approving recovery.
4. Responses are verified and bound to the exact account, case, relationship, and purpose.
5. Successful delivery, link opens, or abundant social signals do not automatically become recovery authority.
6. The final decision engine still enforces recovery policy, operation scope, and required session controls.

Contacts are a party needing protection in the protocol. Their willingness to help is only meaningful when responses are given deliberately, free from spam coercion, and never used beyond the understood scope.