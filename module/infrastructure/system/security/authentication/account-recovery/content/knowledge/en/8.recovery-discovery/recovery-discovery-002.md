# Discovering Registered Recovery Channels

In the **Recovery Discovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, **discovering registered channels** is the process of helping users identify which contact channels have been configured for account recovery and select a route that is still usable.

When losing a password, MFA, passkey, or authentication device, users may not remember which email address or phone number was registered. The system must guide them without turning the recovery page into an account enumeration tool or a lookup service for other people's contact details.

The problem has two parts: finding the exact channels that policy permits using, and disclosing only the information appropriate to the requester's current authority. Finding or displaying a channel does not prove the requester controls that channel and does not grant authority to modify the account.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish channels that are stored, verified, effective, and eligible for a recovery action.
- Design channel discovery steps for unauthenticated users without exposing account configuration.
- Explain why partially masking an email address or phone number is not enough to protect information.
- Bind evidence selection and delivery to the server-side account, transaction, and channel.
- Handle channels that are pending change, revoked, no longer accessible, or modified during recovery.
- Determine what information users, support staff, and operational systems actually need to see.

## 2. Recovery Channels Are Not Synonymous with All Authentication Methods

In this lesson, a recovery channel primarily refers to an address or message-receiving endpoint that the service can use according to policy, such as a configured email address or phone number.

Distinguish channels from authenticators and handling paths:

| Component | Role | Relationship to Channel Discovery |
| --- | --- | --- |
| Recovery email | Can receive links or codes per policy | Can be selected to send evidence if eligible |
| Recovery phone number | Can receive information through product-supported mechanisms | Must check status and scope of use |
| TOTP app | Generates codes from a previously provisioned secret | Not an address for the server to resend the TOTP secret |
| Passkey or security key | Authenticates using a registered credential | Can be an alternative route; should not expose device lists via anonymous lookup |
| Backup codes | Recovery secrets issued in advance | User supplies a code; do not resend all codes just because they found the account |
| Support workflow | Processes according to defined evidence and authority | Not a new contact channel that by itself proves ownership |

An account may have multiple authentication methods but only one notification channel, or vice versa. Do not use a single flat list and give every item identical recovery privileges.

For example, an email used for newsletters does not automatically become eligible to receive MFA-removal links. Having a phone number in a shipping profile likewise does not automatically grant that number a security role.

## 3. Four States to Distinguish Before Display

A contact record must be evaluated across multiple conditions.

1. **Stored:** present in data, possibly from signup, profile entry, or integration.
2. **Verified:** completed the corresponding check at some point in time.
3. **Effective:** applied and active, not replaced or revoked, and not merely a candidate value.
4. **Eligible for the current action:** policy permits using that channel in the transaction and context under review.

A single field such as `verified=true` does not answer all four questions.

| Example | Evaluation Needed |
| --- | --- |
| New email just entered but not verified | Not yet considered an established recovery channel |
| Candidate email received a code, but email-change request is incomplete | Not automatically treated as an effective channel |
| Verified email reported as potentially compromised | Must be evaluated under incident policy, not assumed safe |
| Phone number revoked from the account | Do not reuse simply because a copy of the data still exists |
| Email effective for password reset | Not necessarily eligible to remove MFA or add a new passkey |

Past verification also does not guarantee the current requester still controls the channel. That is why the evidence delivery and verification steps still need to exist after channel discovery.

## 4. Information That Can Leak During Channel Discovery

An adversary does not necessarily need to see the full address. The following information can also be valuable:

- Whether the account exists.
- Presence or absence of an email, phone number, or specific method.
- Number of registered channels.
- Part of the mailbox name, email domain, or trailing phone digits.
- Which organization or identity provider the account belongs to.
- Whether a channel was recently changed, is restricted, or was revoked.

For example, returning "no phone number on account" after a user enters an email already discloses configuration. Displaying a masked email can still help an adversary correlate profiles across multiple services.

### Masking Content Is Only a Presentation Measure

There is no email or phone masking pattern that guarantees privacy in all scenarios. Exposed characters, length, email domain, and item count can all aid inference.

A UI that displays generic "registered channels" while the API returns the full address still leaks data. Likewise, data placed in hidden HTML or element attributes does not become safe merely because it is not rendered on screen.

Decide **who is allowed to know what** first, and then design presentation. Do not start from the assumption that "masking four characters is enough."

## 5. Two Ways to Organize the Channel Discovery Step

### 5.1. User Supplies the Channel They Remember

In the public area, the system may ask the user to try an email or phone number they previously configured. The server checks internally and only sends along a permitted route if there is a match.

The advantage is not needing to expose the account's channel list. The limitation is that the user must remember the details accurately enough.

If the user only remembers part of it, do not turn the form into a prefix-search API returning incremental hints for the account. You can guide them to try another route or a support workflow designed for that situation.

### 5.2. Limited Display After Meeting Conditions

After the requester has appropriate evidence, policy may allow displaying certain choices so they can recognize a still-usable channel.

Displayed information should be minimal for selection purposes. Do not default to exposing full addresses, channel counts, or change history.

Passing one verification step also does not automatically grant permission to view all security data. For example, authority to continue a password-reset transaction does not necessarily permit viewing all MFA methods and contact addresses on the account.

| Organization Approach | Suitable When | Boundaries to Maintain |
| --- | --- | --- |
| Self-enter established channel | User remembers contact details | Public response does not confirm whether it matched an account |
| Display options after suitable evidence | Need to help recognize channels and policy permits disclosure | Only return items and details needed for the transaction |
| Guide to another method | User lost channel access or does not remember enough | Do not turn into adding a new unauthorized channel |
| Escalate to support workflow | Product genuinely supports it and has appropriate verification grounds | Staff do not read back full contacts to someone who has not proven authority |

These approaches can coexist. What matters is that each step has clear disclosure boundaries and does not treat knowing an account identifier as authority to view the channel list.

## 6. Designing the Public Interface Without Confirming Account Configuration

An illustrative response after the user submits information is:

> If the information matches a supported account and recovery channel, instructions will be sent.

This wording can be used when the account does not exist, the channel does not match, or the request is accepted per policy. Internal outcomes must still be processed accurately, without returning all reasons at the public endpoint.

An example response contract:

~~~json
{
  "status": "REQUEST_ACCEPTED",
  "message": "If the information matches, instructions will be sent.",
  "requestRef": "opaque_reference"
}
~~~

This is an illustrative structure, not a mandatory API. If a reference ID is present, it must not directly encode the account identifier or act as account access authority.

The reference ID must also not lead to another API that discloses "account found" or the delivery destination. Protecting the initial response while leaking through a status query does not solve the problem.

### Differences Beyond Copy Text

Also examine:

- Response structure and codes.
- Redirects or the type of next form shown.
- Repeatedly observable processing time differences.
- Resend routes and how attempt limits are displayed.
- Information returned from auxiliary APIs or preloaded content.
- Publicly visible queue and delivery states.

You can decouple request intake from backend lookup and delivery. However, merely adding a random delay does not eliminate differences inferable across repeated observations.

Input format errors, such as a missing required field, can be guided under general rules. Do not tie format errors to confirming whether an account or channel is registered.

### Practical Limits of Anti-Enumeration

Generic responses protect information at the public endpoint; they do not erase all traces. Someone with mailbox access, channel providers, or operational systems can still observe part of the activity.

Design must limit notification contents and data access rights appropriately. Do not send fake notifications to arbitrary addresses just to mimic real account behavior, as that can enable harassment and abuse.

## 7. Server-Side Channel Lookup and Selection

A workflow can be organized as follows:

1. Pin the target account and organization scope in the internal context.
2. Identify the requested recovery action.
3. Load effective channels from the authoritative data source.
4. Apply policy by channel type, verification state, and incident context.
5. Determine what information the requester is permitted to see.
6. Allow selection within permitted scope or process a user-supplied channel.
7. Re-check preconditions before issuing evidence.
8. Deliver to the server-resolved address from the valid record.

The final point is especially critical: the client must never pick an arbitrary delivery address and ask the server to issue a token carrying authority over the target account.

If a form allows entering an email, the server must check that the email belongs to a permitted route. Entering a valid username must not be treated as sufficient to send a recovery link to whatever email they enter next.

### Use Scoped References for Displayed Options

When displaying a list is permitted, the server can return an opaque reference for each option. The reference should bind to the account, transaction, action, and appropriate expiration.

This avoids having the client directly pass real addresses during steps where it is unnecessary. However, "unpredictability" does not replace authorization checks. The server must still verify the reference belongs to the right transaction and the channel remains eligible.

Do not use a global sequence number or easily substitutable record ID to select another account's channel. Changing a value in a request must not switch the target account or organization scope.

## 8. Decision Model and Pseudocode

Channel discovery can be represented as two filters:

- **Usage filter:** may this channel be used for the current action?
- **Disclosure filter:** what is the requester currently permitted to know about the channel?

A channel may be used by the server to send information without exposing its address on the UI. Conversely, a user may know a profile address that is not eligible to grant recovery privileges.

~~~mermaid
flowchart TD
    A[Request to find recovery route] --> B[Determine account, scope, and internal action]
    B --> C[Load effective channels and apply usage policy]
    C --> D{Requester allowed to see account-specific options?}
    D -- Not yet --> E[General guidance or accept user-supplied channel]
    D -- Yes --> F[Display minimal permitted options]
    E --> G[Validate option or match on server]
    F --> G
    G --> H{Channel currently still eligible?}
    H -- Yes --> I[Issue transaction-scoped evidence and send via channel]
    H -- No --> J[Grant no privilege; guide continuation within permitted scope]
    I --> K[Verify evidence before granting modification authority]
~~~

The pseudocode below illustrates the send step after a user selects a channel that was permitted to be displayed:

~~~text
requestProofForSelectedChannel(context, channelReference):
    require context permits this recovery step
    require context.accountId and context.tenantId are fixed
    require context.action is fixed

    channel = resolveReference(
        reference = channelReference,
        transactionId = context.transactionId,
        accountId = context.accountId,
        action = context.action
    )

    require channel belongs to the same account and tenant
    require channel is effective and not revoked
    require current policy permits this channel for context.action
    require incident context does not disqualify this route
    require sending is allowed under abuse controls

    proof = issueLimitedProof(
        accountId = context.accountId,
        transactionId = context.transactionId,
        channelId = channel.id,
        action = context.action,
        expiry = policy.proofExpiry
    )

    scheduleDeliveryToServerResolvedDestination(channel, proof)
    return RESPONSE_ALLOWED_FOR_THIS_CONTEXT
~~~

This pseudocode does not grant a login session and does not confirm recovery completion. Nor does it replace error handling, timeouts, state conflicts, and single-use enforcement in a real implementation.

For public stages not yet authorized to view options, "not found" or "ineligible" outcomes must be translated into appropriate public responses. Never return all internal errors from the pseudocode directly.

## 9. Channel Changes Between Display and Delivery

A displayed list is only a point-in-time snapshot. Before the user clicks to select:

- An email may have been changed by another valid transaction.
- A phone number may have been revoked.
- A channel may have been marked unusable for recovery.
- The account may have been restricted or policy changed.
- The current transaction may have expired or been canceled.

Therefore, the server must re-check preconditions when issuing and consuming evidence. Do not trust a previously loaded list or a token solely because its signature is valid.

### Do Not Silently Redirect Authority to a New Address

Suppose a user selects a reference that previously corresponded to email A. While waiting, the configuration changes to B.

Do not automatically convert the action that selected A into issuing authority to B simply because the "current email" field changed. Clear rules are needed around channel versions, transaction contents, and re-evaluation.

If a selection is stale, you can ask to reload permitted options or continue via another route. Message detail depends on current authority; avoid using this error to leak change history to someone not authorized to know it.

### Candidate Channels Are Not in the Effective List

A new email that received a verification code but is awaiting approval does not automatically become a destination for recovery tokens. Separate candidate data from effective data across databases, caches, and delivery systems.

If the system uses replicas or queues, queued sends must preserve the exact accepted binding. Do not re-read a contact field that may have changed without checking its impact on authority.

## 10. When the User No Longer Has Access to Registered Channels

"Channel found" does not mean "loss of access resolved." A user may recognize the email but cannot sign in to it, or recognize a phone number tied to a lost device.

The journey needs realistic alternatives:

- Try another registered authenticator if policy permits.
- Use preserved backup codes via the designed route.
- Try another eligible channel that the user is permitted to select.
- Escalate to an all-factors-lost or suspected-compromise process if supported.
- Conclude with insufficient basis if no suitable route exists.

Do not force users to repeat receiving a code at the exact channel they just reported unusable.

### Two Different Channels Are Not Necessarily Independent

Email and SMS may both be accessible on the same lost device. Two emails may both depend on the same compromised account or environment.

Displaying two choices does not automatically create two independent verification layers. Policy must assess dependency relationships and incident context when combining evidence.

A new device also does not automatically indicate an invalid requester. The account owner may actively be using a different environment to avoid a lost or compromised device.

### Adding a New Channel Is a Separate Action

A new email may be used as a contact address for a support ticket if the workflow allows it. That does not turn the new email into a recovery channel for the account.

Authority to add or replace a channel must come from a qualifying recovery decision. Do not create a circular loop: cannot access old channel, enters a new channel, receives a code at the new channel, and uses that code as the sole basis to take over the account.

## 11. Normalization, Federated Accounts, and Multiple Scopes

User-entered details must be processed according to the product's identity rules. Incorrect normalization can send evidence to the wrong destination or merge accounts that do not share the same identity.

Do not automatically apply dot-removal, subaddress stripping, or address transformations across all email providers. For phone numbers, handle formatting and scope per designed rules rather than matching just the last few digits.

If a contact detail appears across multiple accounts or organizations, preserve the target account and permitted scope. Never return a list of all accounts associated with an email to anyone who just typed that email.

For accounts using federated sign-in, the application must know which recovery channels it manages and which belong to the external identity provider. Do not infer from an email domain and fabricate a local password-reset route.

Direct users only to management routes accepted by the product or organization. Route selection must also avoid unnecessarily disclosing relationships between accounts and organizations to unauthorized parties.

## 12. Abuse Prevention Without Creating New Disclosure Channels

Channel lookup and probing steps can be abused for identifier enumeration or mass messaging. Appropriate controls can limit by request source, destination, transaction, and usage context.

Verify impacts on both security and legitimate users:

- Sending limits should not exist only in the UI.
- Resending should not automatically invalidate every valid transaction the account owner is currently running.
- Rate-limit notices must not expose which channels actually exist.
- Blocking on a single signal should not by default lock out the account owner permanently.
- Delivery failures or provider rejections need appropriate internal handling without falling back to sending privileges to an unauthorized address.

Do not lower evidence requirements simply because the notification service is failing. Allow retrying, choosing another permitted route, or handling the operational incident.

An unverified channel discovery request also does not by itself justify revoking all sessions or altering account configuration. Initiating recovery, verifying, and incident response are distinct authorities that must remain separated.

## 13. Support, Data, and Operational Observability

Support staff may need to know the status of a delivery route or guide the next step. That does not mean they need to read full addresses and channel history for every case.

Access control should fit the role:

| Consumer | Information Potentially Needed | What Must Be Restricted |
| --- | --- | --- |
| Unverified user | General guidance, options they declared themselves | Account-specific channel list and status |
| User authorized for transaction | Minimal options permitted by policy | Data outside the action currently being handled |
| Support staff | Status and info required for assigned workflow | Unscoped lookups or purposeless contact disclosure |
| Delivery system | Destination and payload required for the send | Authority to modify accounts or access records beyond its task |
| Analytics system | Events, outcomes, and reason codes at needed granularity | Tokens, OTPs, backup codes, and unnecessary full contact info |

Do not treat a requester guessing trailing phone digits or part of an email read out by an agent as proof of ownership. That information may already be known or leaked during the conversation itself.

Hashing an email also does not automatically anonymize data, because emails can easily be guessed and matched. Choose appropriate protection and access controls while minimizing logged data from the start.

Useful metrics can include continuation rates per route, undelivered notification counts, send limits hit, stale selections, and cases with no usable channel remaining. Full contact addresses or secrets should not be placed in analytics events.

## 14. Illustrative Scenarios

### Scenario A: Masked List Still Leaks Configuration

A page accepts an email and returns two items: a masked personal email and a phone number with the last four digits.

Even without full addresses, anyone already knows the account exists and has those two corresponding channels. The fix is not merely masking more characters; move list display behind appropriate disclosure conditions or use a user-supplied input step.

### Scenario B: User Eligible to Select Channel Lost Their Phone

Binh completed a verification step where policy allows viewing certain options. Binh recognizes the phone number but no longer has the device.

The system must let Binh pick another permitted route, rather than treating the registered number as proof Binh can receive a code right away. Viewing an option and controlling that option remain two separate steps.

### Scenario C: New Email Pending Application

Chi is changing email from A to B. B has received a code, but the change is not complete. A recovery request arrives.

The system does not include B in the effective channel list just because B was verified in the email-change transaction. If A is suspected compromised, an appropriate handling route is needed instead of defaulting to A or activating B automatically.

### Scenario D: Stale Selection After Channel Revocation

Dung opens a permitted selection screen. Before Dung clicks send, that channel is revoked by a valid security transaction.

The server re-checks and does not issue evidence through the channel that lost eligibility. Nor does it automatically transfer authority to a new destination Dung did not select in a valid transaction.

## 15. Design Checklist for Channel Discovery

A clear design must answer:

- Which data is ordinary contact data, and which is an established recovery channel?
- Which channels are verified, effective, and eligible for which actions?
- At what point is a requester permitted to know the account, channel count, and contact details?
- Does the masking pattern still disclose unnecessary data?
- Do APIs, HTML, redirects, and status queries all uphold the same disclosure limits?
- Does the client select a scoped reference, or can it specify an arbitrary privilege destination?
- Does the server preserve the exact account, organization, transaction, and action when sending?
- How are recently changed, pending, revoked, or suspected-compromised channels handled?
- What realistic continuation path exists for someone who lost channel access?
- Do abuse limits, support tooling, and logs protect data while still explaining decisions?

Secure recovery channel discovery is about helping users recognize and use an appropriate route within their current privilege boundaries. Contact lists are not proof of ownership; sending a code does not grant modification authority; and every selection must be re-checked against actual account state.
