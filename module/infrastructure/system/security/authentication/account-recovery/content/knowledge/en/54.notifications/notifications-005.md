# Security contact notification

## 1. Who is a security contact in a recovery flow?

A **security contact notification** is a notice about a security event sent to a contact established to receive account-related alerts. In account recovery, notifications help the account owner or a designated person recognize activity when passwords, MFA, passkeys, or authentication devices may no longer be under control.

In this article, a **security contact** is understood as a registered alert-receiving relationship with a defined scope. It may be a secondary address of the account owner themselves or a designated person, if the product supports that. An organization's security team falls within this scope only when corresponding policies and data-access permissions exist; do not send personal account data to arbitrary administrators by default.

Distinguish the alert-receiving role from other roles:

| Role | Purpose | What it does not inherently grant |
| --- | --- | --- |
| Notification contact | Receive information about events within allowed scope | Permission to recover or change authentication factors |
| Recovery contact | Participate in a specifically designed recovery method | Permission to approve every kind of action |
| Recovery approver | Make decisions in a specific authoritative workflow | Access to all account data |
| New contact channel declared in request | Receive communications for permitted processing steps | Status as a registered security contact |
| Support team | Assist per workflow and job permissions | Permission to skip evidence solely because an email was received |

The same person may hold multiple roles, but each role must be established separately. Receiving an alert does not automatically activate privileges of another role.

[NIST SP 800-63B-4, Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#notification) describes independent notifications to users or designated persons to aid fraud detection. The standard also distinguishes recovery contacts from notification addresses. This article uses that distinction to build an illustrative model; the example fields and policies are not a claim of full standard compliance.

## 2. Goals and trust boundaries

An additional contact can help the account owner learn of events when the primary device is lost or the primary inbox is inaccessible. However, additional contacts also create extra data-receiving endpoints that may be outdated, compromised, or no longer appropriate.

The design must preserve three boundaries:

1. **Recipient selection boundary:** recipients come from relationships established through an authoritative process, not from arbitrary addresses in a recovery request.
2. **Disclosure boundary:** each recipient sees only the data needed for their role.
3. **Action boundary:** reading, acknowledging receipt, or reporting an alert does not mean authorizing recovery.

For example, a requester enters the victim's email and then supplies “a relative's email for confirmation.” That new address does not yet hold security contact status. If the system automatically sends the recovery dossier or an approval button there, the requester is choosing their own verifier.

A secure design must explicitly represent the origin of the contact relationship, granted permissions, and active version. Checking email syntax only validates format; confirming inbox control at one point in time also does not prove that person is the account owner or authorized to approve MFA changes.

## 3. Establishing contacts before incidents occur

Alert-receiving relationships should be established in an account management flow with appropriate authorization checks. For organizational accounts, an approved administrative workflow can be used. Do not treat having an existing session as sufficient for all sensitive changes to security channels.

An illustrative lifecycle:

~~~text
PROPOSED
   |
   v
PENDING_VERIFICATION
   |
   v
PENDING_ACCEPTANCE
   |
   v
ACTIVE
   |
   +--> REVOKED
   +--> SUSPENDED
   +--> EXPIRED
~~~

The meaning of each step must be specified:

- An authorized principal proposes the recipient and receiving scope.
- The system verifies the channel using an appropriate mechanism.
- If the recipient is another person, the product may require them to accept the role and know what kinds of information they will receive.
- Only eligible relationships transition to `ACTIVE`.
- Revocation, expiration, or suspension must take effect for pending send jobs per policy.

Verification and acceptance steps can be combined in one experience, yet data-wise the system still needs to know what has been proven. A confirmation email should not simultaneously grant recovery approval authority if the recipient only agreed to receive alerts.

Invitation messages before the relationship takes effect should disclose minimal information. They must not contain recovery request data, the owner's verification codes, or security history. The invitation feature must also prevent spam toward addresses that have not consented to receive messages.

In the management UI, the account owner should be able to view active contacts and receiving scopes. For third-party recipients, there must be a way to decline or withdraw from their own relationship. This action must not become a privilege to close the designating user's account.

## 4. Which events should be sent?

Not every mistyped email or code attempt needs to be sent to every contact. Events must be meaningful and mapped to appropriate policies.

| Event | Content that may be notified | What must be distinguished |
| --- | --- | --- |
| Recovery request accepted | A transaction started, with timestamp and action type | Does not prove the requester is the account owner |
| Review branch opened | A process requires the account owner's attention | Does not grant contacts permission to view the dossier |
| Permission to perform action granted | A specific authorization step occurred, if policy requires alerting | Action has not necessarily completed |
| Password or authentication factor changed | Specific change committed successfully | Do not describe as an event that only just started |
| Security contact added, changed, or revoked | Alert-receiving configuration changed | The new recipient is not the sole source to confirm the change |
| Anomalous request sequence detected | A signal requiring review per policy | Do not definitively assert who the attacker is |

The [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors) recommends notifying via another channel when MFA factors change. For this article, the key application is keeping alerts about completed changes as a distinct meaningful event, rather than treating an initiation email as substitute evidence.

Notifications should be based on confirmed events, not on whether a browser opened a screen. A rolled-back transaction must not emit an alert saying an authentication factor changed successfully.

Do not expose the list of security contacts through unauthenticated recovery endpoints. Responses like “sent to your relative with email a***@...” can leak personal relationships or aid account enumeration.

## 5. Selecting recipients and checking disclosure permissions

The sending decision can be viewed as the output of a policy function:

~~~text
resolveRecipients(
    trustedAccountContext,
    committedSecurityEvent,
    contactDesignationVersion,
    disclosurePolicy
)
~~~

Inputs must come from trusted server context. A client-sent account ID or tenant ID does not by itself prove access rights.

Illustrative selection flow:

1. Confirm the event belongs to the correct account and tenant.
2. Load alert-receiving relationships matching the event type.
3. Check role, status, version, and disclosure scope.
4. Persist the recipient decision alongside the policy version.
5. Create a separate send intent for each required recipient and channel.
6. Re-verify applicability before calling the provider.

Selecting recipients at event time helps explain who ought to be notified. Re-checking before sending handles cases where a recipient was revoked or lost permissions while the job was queued.

Do not resolve such changes by blindly replacing the address in an old job with the account's latest address. That alters the recipient of an existing decision. If policy requires re-selection, record the new decision and reason.

If applying a standard with specific requirements about the set of addresses that must be notified, the selection policy must satisfy those exact requirements. Do not use the example “pick a suitable contact” as a reason to drop mandatory destinations.

## 6. When adding or changing a security contact

Changing an alert contact is a sensitive operation: a session hijacker might try to redirect alerts to their own address before initiating recovery or changing MFA.

An update model can separate:

- The existing active relationship.
- The new relationship awaiting verification or acceptance.
- The change-request event.
- The effective change event.
- Notifications about the change sent per policy.

Verifying a new address does not prove the initiator has authority to replace the old contact. These two questions require two corresponding checks.

For sensitive changes, policy may require alerting via previously established channels and via the new channel once eligible. The goal is to avoid making the new recipient the only place aware of the change. Do not apply a rule to send to the old address blindly if that address has been identified as revoked or posing a data-disclosure risk; exceptions need clear scope and minimal content.

If there is a waiting period before a new contact can participate in recovery, distinguish that waiting period from permission to receive notifications. A newly verified address might be eligible to receive setup confirmation, yet not eligible to receive transaction data or provide recovery evidence.

When the system already shows signs of compromise, do not allow contact changes within the same flow to become a way to wipe out all old alert channels unchecked. Emergency paths must define who has decision authority, what evidence is used, and how history is preserved.

## 7. Content must fit each role

The account owner and a person designated solely to receive alerts do not necessarily need to see the exact same content. Sending the same full template to all recipients can disclose unnecessary information.

A template for a designated alert recipient might be:

~~~text
Subject: Security event requiring attention

An access recovery request has been recorded
for an account for which you agreed to receive security alerts.

Event time: 2026-11-24, 16:10 (UTC+07:00)
Event type: Access recovery initiated

This notification does not ask you to provide verification codes
and grants no authority to modify the account.

If you need to view information within your permitted scope,
please open the official app or website directly
and visit the security contacts section.

If you no longer wish to hold this role,
manage your alert-receiving relationship
through official channels.
~~~

The template above applies only to an `ACTIVE` relationship permitted to know about this event type. Do not send it as an invitation to an unaccepted address.

If one person receives alerts for multiple accounts, a pre-agreed distinguishing label may be needed. Labels must stay within permitted sharing scope; do not default to legal names, full emails, or sensitive business names. Avoid putting account details in subjects and lock-screen push notifications.

Data that should not appear in plain alert notifications:

- Recovery tokens, OTPs, backup codes, cookies, or session-creating links.
- ID dossiers, verification photos, identity-check answers.
- Detailed risk scores or criteria that could help bypass controls.
- Full lists of authentication factors and other contacts.
- Initiator-entered content presented as verified facts.

If the same person is also a recovery contact under another method, messages containing recovery codes must belong to that corresponding contract and flow. Do not add codes to an alert template simply because the recipient is “trusted.”

## 8. What value do contact responses have?

Some products allow contacts to report “do not recognize this activity,” acknowledge viewing, or suggest the account owner check. Each response's value must be represented accurately.

| Response | Meaning that can be recorded | What must not be inferred |
| --- | --- | --- |
| Viewed | An interaction signal occurred per the designed mechanism | Account owner read or consented |
| Reported suspicious activity | A report requires review | Attacker's identity has been determined |
| No response | No response recorded by the system yet | Event is approved |
| Declined continuing role | Recipient withdrew from the corresponding alert relationship | That person has authority to close the account |
| Approved in a separate flow | A valid decision if role and evidence satisfy requirements | All other recovery conditions have completed |

A successfully delivered email is not proof of consent. Provider-reported opens also do not merit being treated as identity verification; previewers or mail-protection software can interact with content.

If a report link exists, the link must have a narrow scope. It must not directly change passwords, revoke all sessions, or cancel all authentication methods via a single GET. Confirmation pages and follow-up actions must check permissions or purpose-scoped capabilities.

Reporting features also need anti-abuse controls. Someone who knows or obtains an alert link must not be able to use it to lock an account indefinitely. Signals from contacts can place the transaction into review under policy; concrete impacts must be designed separately.

Do not treat silence after a period of time as implicit approval just because a notification was sent. If a workflow has a waiting step, the completion conditions of that step must be explicitly stated and must not replace required evidence.

## 9. Contact and notification data model

Recipient relationships must be separated from individual send attempts. The relationship answers “who gets what”; the send job answers “where has this event been notified.”

An illustrative relationship structure:

~~~text
SecurityContactDesignation
  id
  tenantId
  subjectAccountId
  recipientPrincipalRef
  endpointRef
  version
  role = NOTIFICATION_ONLY
  allowedEventTypes
  disclosureProfile
  status
  endpointVerifiedAt
  acceptedAt
  activatedAt
  revokedAt
  establishedBy
  establishmentPolicyVersion
~~~

Where:

- `endpointRef` points to a managed receiving channel; not an address taken from the current recovery request.
- `version` distinguishes modifications to the relationship or destination.
- `role` and `disclosureProfile` restrict information-receiving privileges.
- `establishedBy` and policy version explain the origin of the designation.
- `acceptedAt` has meaning only for the product's acceptance workflow; it is not a recovery request approval timestamp.

A send job might contain:

~~~json
{
  "notificationId": "f31d678f-c151-43dd-8143-6cb8de6e6521",
  "sourceEventId": "49b89e80-d09b-4bdd-a8cc-06cbdb23b07d",
  "notificationType": "SECURITY_CONTACT_RECOVERY_NOTICE",
  "designationId": "a952dd64-2466-4fd7-84f1-5b0a28112098",
  "designationVersion": 4,
  "channel": "EMAIL",
  "disclosureProfile": "DELEGATE_MINIMAL",
  "templateVersion": "security-contact-notice-v1",
  "policyVersion": "contact-notification-v2",
  "eventOccurredAt": "2026-11-24T09:10:00Z"
}
~~~

The identifiers above are illustrative data only and are not bearer tokens. Permission to read a notification must be checked independently of knowing its ID.

A logical key consisting of source event, designation, designation version, channel, and notification type can identify the same send intent. Changing a translation or template during a retry should not create a new business notification.

If resending is needed upon a valid request, represent it as a separate resend action with its own justification and limits. Do not erase traces of the previous attempt to turn every retry into a “first send.”

## 10. Delivery and permission changes while pending

Events and send intents can be saved in one database transaction, then delivered by a worker after commit. The goal is to preserve pending work if the process stops while avoiding sending for rolled-back events.

An illustrative flow:

~~~mermaid
sequenceDiagram
    participant R as Recovery Service
    participant D as Database
    participant W as Notification Worker
    participant P as Provider
    participant C as Security Contact
    R->>D: Commit event and recipient decision
    W->>D: Claim committed send intent
    W->>D: Check relationship version and active scope
    alt Recipient still eligible
        W->>P: Send content per disclosure profile
        P-->>C: Deliver
        P-->>W: Result per provider contract
        W->>D: Save status and delivery reference
    else Relationship no longer eligible
        W->>D: Record suppression or re-evaluate
    end
~~~

The diagram does not guarantee the provider sends only once. If a timeout occurs after they accepted the request, the worker may not know the outcome. Use stable delivery identifiers and provider deduplication mechanisms if available; otherwise, policy must handle possible duplicates with bounded retries.

If the relationship is revoked while the job is pending, the worker must not continue sending sensitive dossiers merely because the recipient was once eligible. A minimal notice about the revocation itself, if policy requires it, must be a separate notification type and decision.

For organizational security teams, team membership can change. Define whether notifications go to an organization-managed endpoint or to individual authorized members at a specific version. Do not let a new team member automatically receive all pending historical notifications without scope checks.

Even after pre-send checks, concurrent changes can still occur. Therefore, content should contain minimal data, and detail pages must re-check permissions when opened. Data already sent externally cannot be protected merely by revoking database permissions afterward.

## 11. Abuse prevention and handling unavailable contacts

One security contact can receive alerts for multiple accounts. If limited solely by account ID, attackers can still flood the same inbox across different accounts or abuse the contact invitation feature.

Budgets can be combined across source, account, recipient, tenant, and event type. Deduplicating a single job must be kept separate from rate-reducing multiple distinct events.

Options must be clearly defined:

- Rate-limit invitations before a relationship is accepted.
- Coalesce initiation alerts of similar nature where appropriate.
- Maintain separate policies for completed factor changes or security contact changes.
- Do not let junk initiation traffic exhaust budgets and mask critical alerts.
- Record throttling decisions without disclosing the recipient list to the initiator.

When emails bounce, phone numbers become inactive, or push endpoints expire, the system needs to reflect channel reliability. Do not automatically switch to a new address provided by the person undergoing recovery.

If multiple registered suitable channels exist, policy can select a predefined failover or escalation path. Having no available channel does not mean “no alert needed,” nor does it permit dropping verification conditions of the recovery flow.

If the workflow requires a notification or review step before proceeding, clearly define the blocking state and exception handling. Do not let a provider failure implicitly turn recovery into approved.

## 12. History, privacy, and explainability

History must suffice to answer:

- Which event generated the notification?
- Under which relationship and version was the recipient selected?
- Which policy permitted disclosing that kind of data?
- Was the send intent saved, accepted by the provider, or reported delivered?
- Were there any suppress, replace, or throttle decisions?
- What responses were received and what impacts were actually permitted?

Avoid a single account-wide `notified = true` flag when there are actually multiple recipients. It cannot show who failed, who lost permissions, or the meaning of the success state.

There is no need to copy raw message text, full addresses, and all template variables into every log. References, template versions, delivery results, and minimal data can be kept under retention policies. If content must be stored for dispute resolution, enforce corresponding read access and retention limits.

Support agents do not inherently have permission to view every contact or open recipient dossiers. Access must be tied to appropriate duties, accounts, and tenants. Relationship history can also reveal personal relationships and therefore requires protection.

## 13. Applied scenario

A user loses a phone containing MFA and passkeys. The account already has a secondary security email of their own and a relative designated to receive minimal alerts only. In the recovery request, the user declares an additional new email for communication.

An appropriate handling model must show:

1. The new email does not automatically replace the two established alert-receiving relationships.
2. The relative receives content under `NOTIFICATION_ONLY` scope; the message contains no OTPs, verification dossiers, or MFA-change buttons.
3. The account owner may receive more detailed information if channels and policy allow; content still discloses no secrets.
4. The relative reporting unrecognized activity is a review signal, not automatically an account-lock command.
5. If the relative withdraws from the role before a pending job is sent, the system re-evaluates the job and explicitly records the decision.
6. When MFA replacement actually completes, the alert is driven by the corresponding completion event, not by having sent an initiation message.
7. Even if all notifications are accepted by providers, recovery privileges and session creation still depend on evidence and policy of the primary flow.

In the data and processing model, **permission to receive information**, **permission to make decisions**, and **permission to perform actions** must be checked separately. A security contact holds only the permissions that the established relationship actually grants them.
