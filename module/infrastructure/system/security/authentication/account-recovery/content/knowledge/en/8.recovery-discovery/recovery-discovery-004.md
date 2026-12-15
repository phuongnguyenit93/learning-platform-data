# Discovering Account Recovery Contacts

## 1. What Does "Discovering Recovery Contacts" Mean?

**Discovering recovery contacts is the step where the system identifies which contact channels or entities have been established for an account, evaluates which options remain eligible for use, and decides what information is permitted to be disclosed in the current recovery context.**

In the Recovery Discovery chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this step assists users when they lose a password, MFA, passkey, or authentication device. It helps answer "which contact options are still available?" before performing subsequent verification or approval steps.

Discovery does not mean immediate permission to use. A stored address may be unverified, recently changed, revoked, or not permitted to support the requested recovery type.

It must also be distinguished from searching for contact info outside the system. Addresses pulled from social networks, a device address book, or a new self-declaration do not automatically become trusted recovery contacts. Discovery must rely on data sources and relationships recognized by policy.

For example, a user loses their MFA phone but still has a registered backup email. The system may identify that email as a candidate. From there, it must still evaluate whether the email is eligible for the current purpose, who is permitted to see an address hint, and how far evidence received via that email allows proceeding.

**Knowing a contact exists, seeing a contact hint, and proving recovery authority are three different things.**

## 2. Distinguishing Contact Roles

The term "recovery contact" can refer to a message-receiving address or a designated person who assists. Design documents must specify which meaning is in use.

| Role | What Can It Do Under Policy? | What Authority Must Not Be Assumed? |
| --- | --- | --- |
| Recovery evidence channel | Receive codes, links, or challenges for a specific purpose | Authorize every security change simply by receiving a message |
| Delegated recovery contact | Confirm or approve part of a request within established scope | Read passwords, MFA secrets, or choose new passkeys on behalf of the owner |
| Security alert recipient or channel | Be notified of a change to help detect fraud | Grant recovery authority merely by not objecting |
| Support point of contact | Receive tickets and guide according to process | Bypass verification just because staff were contacted |
| New contact address declared by requester | Used for communication if workflow permits | Automatically become a verified channel of the account needing recovery |

An email may hold multiple roles if policy permits, yet those roles still need to be recorded separately. Not every address receiving transactional notifications should automatically have the right to receive password-reset tokens.

An organization administrator is also not automatically a recovery contact for every associated account. Evaluate administrative relationships, organization scope, account type, and delegated authority.

If designated contacts are used, that relationship must be established and lifecycle-managed per policy. Claiming "this is my friend, send them recovery authority" after losing all factors does not create a trustworthy delegation relationship.

## 3. Three Independent Questions: Stored, Usable, Permitted to Disclose

### 3.1. Is a Contact Stored for the Exact Account?

The system must look up using authoritative account identifiers and scope. Do not search by an email string and merge all seemingly related accounts automatically.

In multi-organization systems, the same person may hold multiple roles or accounts. A contact belonging to organization A cannot automatically be used to recover administrative privileges in organization B.

Lookup data must distinguish contact type, role, status, and establishment source. A plain string field like `backup_contact` is insufficient to describe the full security semantics.

### 3.2. Is the Contact Eligible for the Current Request?

Attributes that may need evaluation include:

| Attribute | Question to Answer |
| --- | --- |
| Establishment source | Was the contact added within an authoritative context? |
| Verification state | Has the required verification completed? |
| Role | Permitted to receive evidence, approve, or only receive alerts? |
| Allowed purposes | Permitted for the type of recovery currently requested? |
| Add or change timestamp | Is it under a post-change cooling-off restriction? |
| Revocation or disablement | Has use of the contact been terminated? |
| Risk signals | Are there signs of compromise, recycling, or unauthorized change? |
| Scope | Does the contact belong to the exact account, organization, and delegation? |

`verified_at` records a past event. It does not prove the current recipient is still the same person or that the channel has not been compromised.

A recently added contact that has not completed verification should not be used to verify the very privilege of adding it. That creates a trust loop: the requester enters an address, receives a code at that address, and is then treated as authorized over the old account.

### 3.3. What Information Is the Caller Authorized to Know?

A contact eligible for use is not necessarily permitted to be displayed publicly. The system may send instructions under an internal rule without exposing the channel list to whoever enters an identifier.

Disclosure decisions must consider context: does the viewer have a valid session, limited evidence, or only know the account's email? Permission to view a hint also does not automatically grant permission to view the full address.

Separate these two decisions:

```text
contact_is_eligible_for_purpose
    is different from
contact_may_be_disclosed_to_current_viewer
```

Conflating these two conditions risks leaking an eligible option to an outsider, or causing an undisclosed option to be misinterpreted as nonexistent.

## 4. Data Sources and Contact Lifecycle

### 4.1. Authoritative Sources

Lookup sources may be a recovery-options store, an identity service's factor store, or separately managed delegation relationships. Regardless of architecture, an authoritative owner must be responsible for state and lifecycle.

Reference fields:

```text
contact_reference
target_account_reference
organization_scope
contact_kind
contact_role
allowed_purposes
establishment_reference
verification_status
verified_at
changed_at
revoked_at
contact_revision
```

These fields are illustrative only. The full address may be needed by the delivery component, but does not need to appear in every discovery API response or log.

Address normalization aids lookup and accurate delivery, yet does not prove control. Follow the system's rules for each channel type; never transform addresses in ways that could conflate two distinct destinations.

### 4.2. States to Distinguish

| Conceptual State | Usage During Discovery |
| --- | --- |
| Declared, unverified | Do not include in trusted channels |
| Pending setup completion | Guide toward setup workflow if viewer has authority |
| Verified and eligible | Candidate for permitted purposes |
| Under post-change restriction | Not yet treated as a stable channel if policy requires waiting |
| Revoked | Do not issue new authority via this contact |
| Suspected compromise or stale | Handle per risk policy; do not rely solely on old verification status |
| Data undetermined | Do not conclude definitively that no options exist |

When a data service is unresponsive, do not return "account has no recovery contacts" and route to a branch that skips verification. Failure to read data and absence of valid data are two different outcomes.

### 4.3. Channel and Recipient Stability

Phone numbers can be reassigned to someone else; mailboxes can be compromised or abandoned by the account owner. Delegated contacts can leave an organization, have privileges revoked, or lose access themselves.

Therefore, maintaining and updating recovery options is part of a secure lifecycle. Discovery must use current policy-accepted state rather than merely copying a list from an old cache.

Long-standing accounts can also have newly added contacts. Account age does not replace checking the timestamp and source of a contact change.

## 5. Discovery Without Creating an Account Enumeration Tool

### 5.1. Public Initiation Model with Generic Responses

A design may accept an identifier, decide internally whether an appropriate channel exists to send guidance, and return a consistent response:

> If the information meets recovery conditions, instructions will be sent through a supported channel.

In this model, the submitter does not receive a list of addresses. Acceptance does not mean the account exists, a message arrived, or the requester is allowed to modify the account.

Consider response codes, data structure, timing, and rate-limit behavior as well. A generic sentence cannot hide fields like `recovery_contacts_count` or `has_backup_phone` if the API still returns them.

### 5.2. Selection Model After a Bounded Context

Another design permits selecting among hints once the user has established a policy-permitted context. This context may come from an appropriate session or an accepted initial evidence step.

Full recovery does not have to finish before hints are shown. However, the threshold to view hints and the threshold to replace factors must be defined separately.

Merely knowing an account identifier or a `flow_id` does not create viewing permission. If a secret-bearing value is used to represent bounded access, it must be designed and managed as an access capability with explicit scope, lifetime, and preconditions.

### 5.3. Partial Masking Does Not Mean Zero Leakage

Hints like `n***@h***.invalid` or a phone number's last few digits can still help infer details. Contact counts, channel types, and names of delegated approvers can also reveal a user's relationships.

Visibility levels must be determined by purpose and context. Do not assume all partially masked lists are safe to show before verification.

In particular, never send full addresses down to the browser and mask them only with CSS or JavaScript. The granularity returned by the API must match the viewer's authorization.

### 5.4. Do Not Alter Account State During Discovery

Reading or selecting options must not automatically remove MFA, change emails, revoke all sessions, or register passkeys.

An outsider can trigger discovery requests. If doing so automatically disables the account owner's factors, the feature becomes a denial-of-service vector.

Sending a challenge is also a side effect that must be controlled separately. Reloading a list must not automatically blast codes to every contact.

## 6. Turning a Displayed Option into an Actionable Request

### 6.1. Return References Instead of Editable Addresses

Within a permitted context, an illustrative response might look like:

```json
{
  "view": "RECOVERY_CONTACT_OPTIONS",
  "options": [
    {
      "option_id": "opt-opaque-1",
      "kind": "REGISTERED_EMAIL",
      "display_hint": "n***@h***.invalid",
      "purpose": "RECOVERY_CHALLENGE"
    },
    {
      "option_id": "opt-opaque-2",
      "kind": "DELEGATED_APPROVER",
      "display_hint": "Designated contact",
      "purpose": "RECOVERY_REVIEW"
    }
  ]
}
```

Values are illustrative only, not real data. The two option types do not carry identical authority: a channel receiving challenges differs from a person participating in review.

`option_id` must be bound server-side to the exact account, context, contact, version, purpose, and expiration. Reference unpredictability does not replace authorization checks.

When selecting, the client only needs to send the reference within the granted context:

```json
{
  "option_id": "opt-opaque-1"
}
```

Do not use a client-supplied field such as `destination_email` to override the address the option represents. If a contact needs updating, that is a separate operation with its own authority requirements.

### 6.2. Re-Check Before Issuing a Challenge

The executing component must confirm:

1. The current context is still valid and has the right purpose.
2. The option belongs to the right account, organization, and case.
3. The contact still holds a permitted role and has not been revoked.
4. The contact version matches the issued option.
5. Current policy and sending limits permit the action.
6. The delivery destination is fetched from an authoritative source, not modified by client input.

Having displayed an option on screen does not mean it remains valid forever. When conditions change, the system must handle it safely and explain the next step within permitted disclosure limits.

### 6.3. Bind Evidence to the Exact Contact and Purpose

Issued tokens or challenges must bind to the appropriate account, contact, and purpose. Never use a code sent to confirm a new channel as automatic proof authorizing MFA removal on the old account.

Single-use privileges must be consumed atomically and have an expiration. The same piece of evidence must not produce multiple independent changes simply because the user resubmitted or opened two tabs.

The channel used to receive evidence does not determine the assurance level of post-recovery authentication. Receiving an email neither proves passkey authentication nor automatically grants a full-privilege session.

## 7. When Contact Data Changes Between Steps

### 7.1. The Discovery List Is a Bounded Snapshot

A user opens the list at time T1, yet an email may be changed or a delegated contact revoked before time T2 when they click select.

The system must know which version an option represents. If an old reference pointed to email A, do not silently switch it to the latest email B and continue sending. That causes the user's intent and prior authorization decision to diverge from the actual side effect.

One approach is to reject the stale option, re-check state, and re-run discovery within a valid context. You do not need to disclose both old and new addresses in full to explain the change.

### 7.2. Check Both at Send Time and When Consuming Evidence

A contact can be revoked after a challenge has already been issued. Policy must specify which events invalidate issued privileges and enforce that check at consumption time.

If a channel is determined to be untrusted, unexpired tokens should not continue granting authority merely because they were issued before revocation. Binding tokens to relevant versions and states helps the system check the exact conditions.

If using queues, record the authorized destination and reference explicitly, and check appropriate conditions before sending. Never re-read a different address and swap the destination simply because the account record changed.

A message already handed to a provider may be impossible to recall from a mailbox. Therefore, a key guarantee also lies in the backend rejecting invalidated privileges, rather than solely trying to cancel delivery tasks.

### 7.3. Sent Notifications Do Not Prove the Right Recipient

Distinguish these milestones:

| Milestone | What Is Known |
| --- | --- |
| Send request recorded | There is work to be performed |
| Provider accepted | The delivery component accepted the request under its contract |
| Delivery receipt (if channel supports) | Message was delivered per channel signal |
| Challenge validly answered | Evidence exists per the challenge's rules |
| Recovery request approved | Corresponding authorization conditions have been met |

Even answering a challenge must be understood accurately: it may prove control of a channel at that moment, not full identity or authority for every operation.

If a mailbox has been compromised by an adversary, a valid link can be opened by someone unauthorized to control the account. Policy must weigh risk and required evidence strength for the requested change.

## 8. Discovering Delegated Contacts

### 8.1. Relationships Must Be Pre-Established Through Valid Workflows

In a recovery-helper model, the system must know who designated the person, for which account, in what role, and whether the relationship remains active.

A sent invitation does not mean the relationship has been accepted. Accepting a role as an alert recipient also does not automatically mean agreeing to serve as a recovery approver.

Handle events for changes, revocation, loss of privilege, or the designated person losing access to their own account. A list of names saved years ago is not automatically a set of currently eligible contacts.

### 8.2. Contacts Do Not Choose New Secrets on the Owner's Behalf

If permitted by policy, a contact can provide a scoped confirmation. That decision must tie to the exact request, purpose, and expiration.

They do not need to know the owner's new password, MFA setup secrets, private keys, or backup codes. Never route those secrets through contacts and treat them as trusted relays.

Once recovery eligibility is met, the user still needs to set up new factors in an appropriate context. For passkeys, the backend must verify registration for the right account; a contact's approval does not automatically validate any arbitrary public key submitted.

### 8.3. Multiple Contacts Are Not Automatically Independent Sources

If a product requires multiple approvals, define the count, roles, and independence conditions. Two addresses controlled by the same person do not necessarily yield two independent evidence sources.

The system must also handle one person holding multiple roles, two accounts belonging to the same subject, or a delegated approver being compromised. Counting acceptance messages alone may not accurately reflect policy.

Never automatically reduce approval requirements when someone does not respond. Switching to another branch requires proper policy, evidence, and authority.

### 8.4. Minimize Relationship Exposure and Prevent Harassment

A delegated contact's identity can reveal personal relationships or organizational structure. Display only necessary information to authorized viewers and avoid exposing a directory of helpers via a public form.

Messages sent to contacts should help them understand the request without leaking excessive data. They need a way to act if they do not recognize the request or suspect abuse.

Rate limits and pending-request management must prevent repeated notifications. An outsider should not be able to spam numerous contacts with requests simply by entering an account identifier.

## 9. Option Discovery and Usage Flow

A conceptual architecture can divide responsibilities as follows:

| Component | Responsibility |
| --- | --- |
| Intake endpoint | Receive intent, limit abuse, and return appropriate messages |
| Context manager | Fix account, scope, and viewing or usage rights |
| Contact store | Provide authoritative data, roles, states, and versions |
| Policy evaluator | Decide eligible candidates and disclosure level |
| Option issuer | Create bounded references for permitted choices |
| Delivery or approval coordinator | Re-verify and contact the exact destination |
| Evidence verifier | Evaluate outcomes and grant next privilege if eligible |

Responsibilities may live in one service or multiple services. What matters is never letting the client decide the target account, delivery address, or privilege level.

```mermaid
flowchart TD
    A[Receive recovery intent] --> B{Allowed to provide contact options?}
    B -->|Not yet| C[Consistent public response]
    C --> D[Handle internal guidance per policy if appropriate]
    B -->|Yes| E[Read contacts for exact account and scope]
    E --> F[Evaluate role, state, version, and purpose]
    F --> G{Eligible option available to provide?}
    G -->|No| H[Supported fallback path or handle unclear data]
    G -->|Yes| I[Display minimal hint and bounded reference]
    I --> J[User selects option]
    J --> K[Re-check authority, state, and send limits]
    K --> L{Still permitted?}
    L -->|No| H
    L -->|Yes| M[Send challenge or approval request matching role]
    M --> N[Evaluate evidence per policy]
    N --> O[Consider next privilege within permitted scope]
```

The public-response branch is not a loophole for sending privileges to any address the requester chooses. If policy allows automatically sending guidance, the destination must still be resolved by the system from an authoritative source.

The model also does not require showing all stored options. Undisclosed or ineligible options can be handled differently, but must never be turned into public information that leaks profile state.

## 10. When No Usable Options Exist

### 10.1. "No Options Shown" Does Not Necessarily Mean "No Contacts Exist"

A list may be empty because:

- No contacts have been set up.
- Contacts exist but are ineligible for the current purpose.
- The viewer lacks permission to know the options.
- Contacts are under restriction or have been revoked.
- Data could not be loaded or remains undetermined.
- Delegation relationships require further checks.

Internal systems must distinguish causes to handle them properly. Messages to users should only state the detail they are authorized to know.

Never use a lookup failure as justification to open a weaker "contactless recovery" branch. Never show "no backup phone number" to anyone who merely typed an email.

### 10.2. User Lost All Old Channels

If the user cannot access registered emails or phone numbers, consider other valid factors, backup codes, suitable sessions, delegated contacts, or designed support workflows.

These choices apply only if the product supports them and the user meets conditions. Never promise that entering a new address will always obtain recovery privileges.

A new address may serve for case correspondence if the workflow allows, but cannot by itself serve as independent evidence for the old account. Changing a recovery channel is an operation carrying its own risk.

If no reliable verification route remains, the system may have to withhold recovery. Protecting account control must not be replaced by the goal of always producing a successful outcome.

### 10.3. Messaging and Continuation Directions

| Context | Potentially Appropriate Message |
| --- | --- |
| Public initiation | Instructions will be sent if the details meet requirements |
| Not permitted to provide options | Cannot proceed this way yet; provide official help path |
| Permitted to view, no suitable options | No usable options are currently available for this step |
| Contact changed when user selects | This option is no longer usable; please refresh your choices |
| User cannot access selected channel | Offer other supported options; do not swap with a new address |
| Data or service temporarily undetermined | Unable to confirm options; guide appropriate retry or follow-up |

Messages must not assert successful delivery when only a send request was recorded. Nor should they direct users to a social media account or unverified contact point to exchange secrets.

## 11. Example: Lost MFA Phone but Still Have Backup Email

Ngoc remembers her password but lost her MFA phone. In this illustrative product, after checking an appropriate initial context, policy allows showing certain recovery option hints. This step does not yet authorize removing MFA.

1. Ngoc selects "Cannot use this method" at the MFA step.
2. The backend fixes the exact account and permitted context; it does not trust client-modified account identifiers.
3. The system finds a validly established backup email, a revoked phone number, and an alert-only channel.
4. The policy engine surfaces only options permitted for the current purpose. The revoked phone number receives no challenge; the alert channel does not become a recovery channel.
5. Ngoc sees the email hint along with a bounded reference and selects it.
6. The backend re-checks version, state, and limits before sending to the stored address.
7. Evidence received via the channel is evaluated alongside other conditions. Only if sufficient does the system grant factor-replacement authority within appropriate scope.
8. Ngoc sets up and confirms the new factor. The system handles old factors, sessions, and temporary recovery privileges per policy.

If the email changed between step 4 and step 6, the old option must not silently send to the new email. The system must re-read and evaluate within an authorized context.

If Ngoc can no longer access the email, entering a different address only states her need; it does not prove authority to receive account tokens. A separate branch must provide independent grounds if supported.

If the goal is recovery to register a new passkey, the contact discovery logic keeps the exact same boundaries. Email or approval only contributes evidence under policy; the backend must still verify passkey registration for the exact account and properly terminate temporary privileges.

This example shows that a discovery list is not merely display data. It is a temporary result of reconciling contact sources, viewing rights, purpose, state, and policy.

## 12. Logging, Anti-Abuse, and Specification Criteria

### 12.1. Observe Outcomes Without Copying Directories

You can record case ID, purpose, contact category, eligibility decision, contact version, policy version, and option usage outcome. This data must be access-controlled according to sensitivity.

Do not place tokens, OTPs, full addresses, or entire delegation graphs into routine logs solely for diagnostics. Errors from delivery components and request bodies must also be scrubbed to avoid copying sensitive data.

If matching a destination is needed to detect mass sending, use a reference or transformation aligned with the access model. Transformed data can still carry linkage risk and does not automatically become harmless.

Useful metrics include rate of eligible options found, stale options rejected, throttled send requests, and fallback transitions. Keep undetermined data separate from having no options.

Found option counts are not successful recovery counts. Sent notifications also do not prove account control was recovered.

### 12.2. Prevent Enumeration, Mass Sending, and Insider Abuse

Controls may consider request source, target account, contact option, and overall behavior. Limiting by a single IP address may be insufficient, yet avoid overly blocking users sharing networks.

Read-only views, option selection, and resends should have distinct impacts. Do not allow a page refresh to message every contact or repeatedly open approval requests.

Support staff must not be able to add their own address, mark it verified, and use it to recover within the same unchecked sequence. Privileges to edit contacts, approve, and issue authority must be separated by risk.

Audit trails of contact changes and usage decisions must help trace such behavior. User guidance must stay consistent: staff never need OTPs, tokens, or new passwords shared during support exchanges.

### 12.3. Scenarios Requiring Explicit Specification

| Scenario | Behavior to Preserve |
| --- | --- |
| Outsider enters an account identifier | Does not automatically receive contact lists or delegation relationships |
| API returns masked hints | Does not contain full addresses hidden by the UI |
| Selecting an option belonging to another case | Rejected by account, context, and scope bindings |
| Client sends a different contact destination | Does not override the destination of the issued option |
| Unverified contact | Not automatically treated as a trusted channel |
| Alert-only contact | Does not automatically issue recovery authority through that role |
| Channel recently changed or revoked | Re-check state and invalidate related privileges per policy |
| Option version changes while queued | Do not silently swap destinations; check conditions before side effects |
| Old message still delivered after revocation | Backend rejects invalidated privileges |
| Data store unreachable | Do not conclude no contacts exist and lower verification requirements |
| Lost all old channels, provides new address | Do not treat receiving a code at the new address as self-sufficient proof for old account |
| Multiple designated persons respond | Count by subject and policy conditions, not merely message count |
| User reloads or resends | Does not trigger mass sending or grant extra out-of-scope privileges |
| Still has email but needs MFA or passkey replacement | Keep authorization conditions and verify the new factor accordingly |

When specifying the discovery step, explicitly document contact sources, roles, eligibility criteria, disclosure granularity, and option-usage bindings. Those elements help users find a path forward while protecting contact details and account control.
