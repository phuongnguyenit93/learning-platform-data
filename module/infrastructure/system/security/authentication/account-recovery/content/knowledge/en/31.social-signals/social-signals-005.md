# Contact privacy boundaries

Contact privacy boundaries are the set of rules determining who gets to know a contact relationship exists, who can view contact details, when assistance requests may be sent, and what purposes responses may be used for. In account recovery, the data needing protection does not belong solely to the person who lost a password, MFA, passkey, or authentication device. The person asked to assist also has their own information, choices, and safety level.

For example, the system sending a message to Mai to assist Linh can disclose that Linh uses the service, Linh has lost access, and the two have a trust relationship. Allowing strangers to look up Linh's list of helpers can even turn the recovery feature into a social-graph mapping tool.

This lesson focuses on limiting collection, display, and use of contact information in the recovery flow. The states, APIs, data models, and authorization patterns below are illustrative designs; they are neither a standard recovery protocol nor an assertion that a single social confirmation suffices to re-grant account access.

## 1. Distinguishing social signals from established recovery privileges

All relationships should not be lumped into one concept of "trusted acquaintance".

| Type of relationship or action | What can be known | Privileges that do not automatically arise |
| --- | --- | --- |
| Two people publicly follow each other | There is a visible link on the platform | Permission to view private profiles or recover each other's accounts |
| An address appears in an address book | A device has saved that address | Consent to participate in recovery or permission to disclose the address to another party |
| Someone says they know the account owner | There is a claim about a relationship | Conclusive proof of identity or account ownership |
| Someone has accepted being a recovery contact | There is an established participation configuration and scope | Permission to read account data or set a new password themselves |
| A delegated administrator in an organization | There is an established administrative role and scope | Permission to cross tenants or view all social relationships of members |

In NIST SP 800-63B-4, a recovery contact is described via the address of a trusted person designated by the user to receive recovery codes. This is an established method, distinct from inferring privileges from address books or social networks. Recovery conditions also depend on context and assurance level. [NIST SP 800-63B-4 — Recovery Contacts](https://pages.nist.gov/800-63-4/sp800-63b.html).

If a product uses a mechanism where contacts confirm directly through a separate portal, that mechanism must be evaluated and described accurately. Do not assume it is completely equivalent to a standard's recovery-code method merely because a third party participates.

Social signals can support risk assessment within permitted scope. A public connection or a statement "I know this person" should not automatically turn into permission to remove MFA, replace a passkey, or read private account information.

## 2. Information that can leak from a contact request

A small data field can reveal more than its direct content:

- **Presence on the service:** the address receiving the assistance request can learn that someone uses a specific platform.
- **Relationship between two people:** a recovery contact list can reveal family, coworkers, or trusted individuals.
- **Account status:** notifications can reveal a lost device, authentication factor change, or suspected compromise.
- **Response behavior:** whether someone read, declined, or did not reply can create pressure in personal relationships.
- **Current contact details:** a new email, phone number, or active usage timing can help others track a person.
- **Indirect relationships:** knowing who else participates in a request can expose friend groups, organization members, or private circumstances.

It is impossible to promise that someone sent an assistance request will have zero awareness of the event. Some information is needed for them to understand what they are asked to do. The goal is to disclose only what is necessary, at the right time, to the right person, and consistent with what was explained during setup.

W3C Privacy Principles states the principle of limiting transmitted data and designing APIs to minimize the amount of data requested. Applied here, full profiles or address books should not be sent when a limited assistance request suffices. [W3C Privacy Principles — Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization).

## 3. Determining who gets to see which information

A validly authenticated account owner must be separated from someone claiming to be the owner in an access-loss flow. Entering the same email does not give these two roles the same privileges.

| Principal | Scope that may be needed | Parts to restrict |
| --- | --- | --- |
| Appropriately authenticated account owner | Manage recovery contacts of their own account | Other accounts that a contact is assisting |
| Recovery requester in a limited session | Next steps and progress permitted for disclosure by policy | Full list, full addresses, individual response reasons of each contact |
| Verified contact | Requests intended for themselves, info needed to understand subject and action | Account data, other contacts, detailed outcomes from others |
| Support staff | Info serving the exact case and task | Full relationship graph, recovery secrets, and out-of-scope data |
| Notification service | Recipient address, minimal content, and needed operational info | Sign-in history, identity documents, entire account contact list |
| Outsider or unauthorized session | Appropriate generic acknowledgment message | Whether the account exists, which contacts exist, or whether contacts are active |

Partially masking an email or phone number does not replace authorization. Even a few characters may suffice to deduce the recipient in a small group. The interface must decide whether displaying a hint is permitted before deciding how to mask it.

Random reference IDs reduce resource guessability but are not access control. APIs must still verify that the caller is permitted to view that specific request or relationship.

## 4. Establishing relationships pre-incident and limiting participation

A design can divide setup into the following steps:

1. The account owner authenticates at an appropriate level before adding or changing a recovery contact.
2. The system explains to the account owner what data will be disclosed on invitation and during an incident.
3. The invitation is sent with minimal content, rate limits, and a decline mechanism.
4. The recipient confirms control of the channel or account per the chosen mechanism, then receives an explanation of participation scope.
5. Only when conditions are met does the relationship move to a state usable for recovery.
6. Both sides have a way to manage their participation according to their respective permissions.

Illustrative states may be `PENDING`, `ACTIVE`, `SUSPENDED`, and `REVOKED`. A pending invitation is not an eligible recovery contact. A successfully delivered message also does not mean the recipient agreed.

### 4.1. Clearly state what the contact will learn

The setup explanation should answer:

- Which types of events can the contact receive notifications for?
- Will they learn the service name and which account needs assistance?
- Which actions can they take and what permissions do they lack?
- Must they provide or forward a specific type of code per protocol?
- Will their response be shown to the requester, and at what level of detail?
- How do they stop participating and what audit trail remains?

The account owner selecting someone does not grant the platform permission to use that person's address for advertising, friend-finding, or connection suggestions. The recovery purpose must be separated from other purposes.

### 4.2. Channel confirmation does not confirm every aspect of a relationship

Someone receiving an email only proves access to that address under the verification mechanism. This does not automatically confirm family relationships, voluntariness in all circumstances, or that the address will forever belong to the same person.

Phone numbers can be reassigned; a contact's mailbox or account can be compromised. The system needs ways to review old configurations, address changes, and indicators that a channel is no longer safe. Do not reactivate a revoked relationship merely because the address still receives messages.

## 5. Minimal collection and avoiding building relationship graphs beyond purpose

If the feature only needs one specific contact, let the account owner enter or select that person instead of uploading the entire address book to the server. Device contact access permission does not prove everyone in the address book wants to join the service.

There is no need to request chat history, group photos, frequent-call lists, or all friends to establish a clearly scoped assistance relationship. Such data can contain information about many people who have no role in the request.

If integrating with social platforms, evaluate what data is actually received, access permissions, retention periods, and revocation capability. Data publicly visible elsewhere can still become sensitive when combined with recovery information.

A plain hash of a phone number or email does not guarantee anonymity: the value space can be guessed or enumerated, and stable values can enable linking across datasets. If matching is needed for a specific purpose, appropriate technical design and lifecycle management must be evaluated; do not call an entire hashed address book anonymous data.

Nor should an API like "which accounts is this address currently a contact for" be provided to regular users. Contacts can manage their own relationships in an authorized context, but that response must not become a public lookup service.

## 6. Separating routing info from decision content

An illustrative data model:

```text
ContactBinding
  bindingId
  ownerAccountId
  contactPrincipalReference
  deliveryAddressReference
  purpose
  enrollmentState
  enrollmentVersion
  acceptedAt
  revokedAt

ContactChallenge
  challengeId
  recoveryRequestId
  recoveryAttemptVersion
  bindingId
  bindingVersion
  permittedAction
  createdAt
  expiresAt
  state

ContactResponseReceipt
  receiptId
  challengeId
  respondingPrincipalReference
  responseType
  verifiedAt
  policyVersion
```

Delivery addresses can reside in a separate store readable only by the routing service. Components that only need to evaluate outcomes can use opaque references rather than keeping extra copies of emails or phone numbers.

`contactPrincipalReference` represents the person or principal authorized to respond under the chosen mechanism. If the product does not require contacts to have a platform account, a mechanism to confirm the channel and authority for the specific challenge is still needed; do not assume they already have a fully authenticated account.

Versioned relationships help distinguish the current configuration from an old address. Challenges must bind to the exact request, attempt, relationship, and action. Replacing a contact should not let an old link automatically transfer authority to the new contact.

### 6.1. Each capability serves only one purpose

An invitation-acceptance token must not be used as a recovery-approval token. A token to view a request also does not automatically carry permission to view the profile or manage other contacts.

If using bearer-style permissions, anyone holding the token can exercise permissions within the token's scope. Therefore, scope, lifetime, reusability, and exposure risk must be minimized. Do not put contact addresses, account names, or sensitive data into URLs just for routing convenience.

A model requiring additional authentication for contacts can reduce the risk of forwarded links. The authentication level and relationship between the contact's session and the challenge must be clearly defined; it cannot be replaced by an `approved=true` flag from the client.

## 7. Response flow with limited information

The following diagram illustrates a mechanism where a contact responds via a dedicated portal. This mechanism requires an appropriate decision policy; the diagram does not claim that one response suffices to recover an account.

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Backend
    participant N as Notification Service
    participant C as Contact
    participant P as Decision Engine
    U->>R: Request to use contact option
    R->>R: Verify request and eligible bindings
    R->>N: Delivery target and minimal content
    N-->>C: Notification of a request to review
    C->>R: Verify authority for challenge
    R-->>C: Subject and action within permitted scope
    C->>R: Submit explicit choice
    R->>R: Check validity, version, and idempotency
    R->>P: Response receipt per policy
    R-->>U: Progress permitted for disclosure
```

The backend only selects pre-established and eligible bindings. Someone who lost access must not self-add a new email, send the challenge to the attacker themselves, and use that response as evidence.

Pseudocode for handling responses:

```text
respondToContactChallenge(challengeId, choice, contactSession):
    transaction:
        challenge = lock current challenge
        request = load current recovery request
        binding = load authoritative contact binding

        require contactSession is authorized for this challenge
        require contactSession matches the permitted contact principal
        require challenge, request and attempt are active
        require challenge has not expired
        require binding remains eligible under the current policy
        require binding version matches challenge binding version
        require choice is an allowed action

        record the response idempotently for this challenge
        create minimal receipt with its source and scope
        enqueue policy evaluation using a transactional outbox

    return only the contact's own action result
```

External verification steps are handled under an appropriate architecture, avoiding holding long transactions while waiting on network calls. When saving results, re-check state so late responses do not apply to cancelled requests or a superseded relationship.

Loading a page via `GET` must not automatically approve or deny a request. Email and app link scanners can open URLs automatically. Actions require an explicit choice, with appropriate request protection if using cookie sessions and server-side deduplication.

## 8. Designing notification content and confirmation pages

### 8.1. Initial notifications provide only necessary data

A sample notification might be:

> There is a recovery assistance request within the scope you agreed to participate in. Open the official app or portal to view details and choose. If you do not want to continue participating, you can manage your preferences there.

This template is only appropriate when the recipient already had context explained in advance. The post-authorization page still needs to provide enough information for them to know which account they are assisting and what the action means. A request that is too vague can cause accidental approval.

For a sensitive service, the sender name or link domain itself can disclose service usage. One cannot merely hide the account name in the body and claim the notification is completely discreet. Those limitations must be explained during setup and weighed when choosing channels.

### 8.2. The contact page is not a copy of the user profile

Information that may be needed includes an appropriately established recognition label, type of action requested, deadline, and meaning of each choice. There is no need to display identity documents, date of birth, address, transaction history, IP addresses, or detailed risk reasons of the account owner.

Names or text entered by the requester must not be presented as system confirmation messages. Displayed data must be handled safely, preventing the requester from injecting misleading instructions into notifications sent to contacts.

Sensitive pages should avoid unnecessary third-party components, session replay, and behavioral analytics that could capture tokens or content. Cache, referrer, and logs must be controlled so links do not leak beyond scope.

### 8.3. Distinguish code types and forwarding permissions

Some recovery contact mechanisms are designed for the contact to receive a recovery code and pass that code to the person needing assistance. If a product uses this approach, it must clearly explain which request the code is for, its purpose, validity, and how to use it safely per protocol.

Sign-in codes, MFA OTPs, passwords, or recovery codes of the contact's own account must not be treated as codes to pass to the requester. An intentional recovery-code forwarding mechanism does not grant permission to ask contacts to share all their own authentication secrets.

In the direct-response model in the previous section, the contact submits their choice to the backend; the requester does not need to collect the contact's sign-in codes or ask for screenshots of their entire notification.

## 9. Protecting private choices and avoiding pressuring contacts

A contact may not want to participate in a specific request or may want to stop the assistance role. The interface needs ways to decline, report suspicion, and manage their own participation per product policy.

By default, do not show the requester "Mai declined because she no longer trusts you" or the exact time Mai opened the notification. Progress status can be disclosed at a permitted level, such as the request has not met conditions yet or needs another method.

However, if there is only one contact, even an aggregate status may allow partially inferring the response. Do not promise that choices are always anonymous. Minimize disclosure, explain limitations, and avoid displaying details that do not serve completing the workflow.

Contacts also do not need to know who else agreed, is pending, or declined. Automatically creating a group chat containing all contacts both exposes relationships among them and can create pressure to reach the required confirmation count.

A decline response does not automatically prove the requester is a fraudster. Similarly, the count of agreeing responses does not implicitly equal independent evidence if addresses share control, belong to one person, or face shared social pressure.

For people without a safe support network, other recovery options appropriate to the account model are needed. Do not force them to invite relatives or upload address books just to use the service.

## 10. Limiting staff, messaging service, and analytics system privileges

Support staff typically need to know whether a challenge was sent, whether it is still valid, and what the next step is. They do not necessarily need to view full addresses or all relationships of a contact.

Permissions to view routing information, manage requests, and decide exceptions can be separated. Opening detailed data when genuinely needed should be tied to a case, justification, and access audit trail. Support accounts must not become arbitrary social-relationship search tools.

Notification delivery services should receive only data serving delivery and corresponding operations. Logs, webhooks, retention periods, and parties along the delivery path must be assessed. A successful message-delivery callback is not a contact's agreeing response.

Logs or metrics can use internal binding IDs and event IDs instead of addresses or names. Do not use emails, phone numbers, tokens, or personal explanations as metric labels. Even opaque IDs can be linked back to real people via mapping tables, so appropriate access controls are needed.

Do not use recovery contact data to run friend suggestions, ad segmentation, or relationship inference for other products merely because the data is already in the system. Each additional purpose must be evaluated separately, rather than automatically expanding the scope of a security assistance choice.

## 11. Revocation, expiration, and data retention

The account owner can change their configuration through a protected process. The contact can stop their participation. Neither action grants permission to delete someone else's relationships or alter authentication factors of the assisted account.

When a binding is revoked, pending challenges and existing receipts must be handled under clear policy. Before issuing recovery authority, the decision engine checks whether the evidence remains eligible. Historical confirmations must not be applied indefinitely.

Data should be partitioned by lifecycle:

| Data type | Management direction |
| --- | --- |
| Unaccepted invitations | Expire, limit reminders, and remove data no longer needed |
| Active bindings | Retain minimal info to fulfill purpose and let parties manage their part |
| Revoked bindings | Stop using for sending requests; retain only what is needed for defined period |
| Cancelled or expired challenges | Do not allow new responses to create privileges; minimize data per lifecycle |
| Decision receipts | Retain scope and source sufficient for accountability, not full conversations if unneeded |
| Anti-abuse data | Separate purpose, access, and retention; do not keep full graphs indefinitely |

Deleting a UI record does not guarantee the address disappears from queues, messaging providers, logs, or backups. Real scope must be determined and claims of deleting all copies avoided when parts remain unhandled.

The system cannot delete an email the recipient saved outside its control. OWASP emphasizes clearly explaining protection limits so users can make informed choices. In this context, do not promise that revoking a role makes all previously received notifications disappear. [OWASP User Privacy Protection — Honesty & Transparency](https://cheatsheetseries.owasp.org/cheatsheets/User_Privacy_Protection_Cheat_Sheet.html#honesty--transparency).

## 12. Preventing enumeration and harassment via contact requests

Contact features can be abused to send many messages, probe whether an address is registered, or pressure others to respond. Limits are needed across multiple dimensions: request, target account, sender, binding, and destination as appropriate to the design.

Switching browsers, creating a new request, or changing channels should not reset all limits. However, locking the target account solely because of many requests from outsiders can become a way to disrupt the victim. Restrictions must target the actual abusive behavior.

Contacts should have a way to stop unwanted invitations or requests without providing additional sensitive data. If a contact reports suspicion, the system can feed that info into an appropriate risk workflow, without disclosing the raw private report to the requester.

Pre-authorization APIs should avoid publicly distinguishing non-existent, unaccepted, revoked, or differently bound addresses. Response content, timing, and out-of-band notifications must all be considered because they can create state-inference signals.

Sending notifications is also an external side effect that can leak events. Therefore, do not automatically send to the entire contact list as soon as someone enters an account email. The backend only triggers notifications when the request and recovery branch meet defined conditions.

If the contact option cannot be used due to an insecure channel, contact withdrawal, or missing evidence, the system must switch to another permitted method or remain in an ineligible state. Do not compensate by disclosing more personal info or lowering account ownership requirements.

## 13. Example of information boundaries in a request

Linh set up Mai as a recovery contact before losing her MFA phone. Mai had the scope explained and accepted per product workflow. The account may have other contacts, but Mai does not need to see that list.

When a recovery request occurs, the illustrative flow proceeds as follows:

1. The backend identifies the request and eligible contact branch; the person requesting recovery does not receive the full list of addresses.
2. The notification service for Mai receives only routing info and minimal content. The message contains no profile, Mai's sign-in OTPs, or Linh's transaction data.
3. Mai confirms challenge access via the appropriate mechanism and views enough info to recognize the subject and action requested.
4. Mai submits a choice. The backend checks binding, attempt, and expiration; opening the link earlier is not counted as acceptance.
5. The decision engine uses the receipt per policy, together with other evidence if needed. Mai does not directly set a password or receive Linh's sign-in session.
6. The requester receives only permitted progress; they do not receive when Mai read it, private reasons, or individual results of other contacts.
7. If Mai stops participating before the decision is applied, the backend evaluates evidence validity under current policy. An old callback does not automatically restore a revoked binding.
8. After completion, the challenge, routing info, and receipt follow their own defined lifecycles; data is not repurposed for friend finding or advertising.

If an attacker only knows Linh's email, they cannot use the UI to look up whether Mai is a contact. If they enter another address during recovery, the new address does not become an eligible binding. If Mai no longer wants to assist, the system processes that choice without granting Mai authority to manage Linh's account or granting the requester permission to read more of Mai's private data.