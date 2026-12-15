# Tenant contact configuration for account recovery

## 1. The right tenant contact is part of the security boundary

In a multi-tenant system, users may belong to multiple organizations, and each organization has its own support team, security point of contact, or identity provider. When they lose a password, MFA, passkey, or authentication device, the system must route requests and notifications to the responsible party.

Tenant contact configuration describes a tenant's points of contact, their intended purposes, verification status, and conditions of use. In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this configuration supports request intake, alert delivery, and escalation when users cannot self-recover.

A misconfiguration can leak profile information to another tenant or direct users to an attacker-controlled channel. The risk is even greater if the product treats whoever controls a contact mailbox as authorized to reset every credential in the tenant.

Therefore, a clear boundary must be maintained:

> Being able to receive notifications or being displayed as a support contact does not automatically grant authority to approve, execute recovery, or own user identities.

Contact configuration solves the problem of finding the right person or system to contact. Authority to modify accounts must still be determined separately by authentication policy, authorization, evidence, and administrative scope.

## 2. Distinguish contact types

A generic field like `recoveryEmail` is easily overloaded for conflicting purposes. Each contact type should explicitly state what it is used for.

| Contact type | Purpose | Must not be inferred |
|---|---|---|
| Public support contact | Guide users to intake channels or support pages | Permission to read all profiles or reset accounts |
| Security alert contact | Receive appropriate information on tenant events and risks | Receiving users' recovery tokens |
| Escalation contact | Handle cases when standard routes do not work | Bypassing evidence or self-approving |
| Approver person or group reference | Locate subjects whose approval rights can be evaluated in the admin portal | An email address automatically creating an approval role |
| Identity provider contact | Direct users or support teams to the system authoritative for credentials | Local app having permission to modify MFA in an external system |
| Personal recovery channel | Authorized means for a subject to regain access | Replaceable by the tenant's shared support mailbox |

One address may be used for multiple purposes if policy permits, yet permissions and outbound contents must remain separate. For instance, the same group receiving both alerts and escalation requests does not mean every member of that group may execute recovery.

A public contact must never be automatically added to every user's personal recovery channels. Doing so turns support mailbox management into a mass account-takeover path.

## 3. Determining authority in a multi-tenant model

### 3.1. Accounts and memberships may have different scopes

A global identity can be a member of tenant A and tenant B. An administrator of A typically has authority to handle assigned tasks in A, and does not automatically hold authority to alter global credentials affecting B as well.

Contact configuration must align with this model. Contact A may receive requests regarding A's membership, whereas global password-change requests must be routed to an entity with authority over the global identity.

If credentials are managed by the organization's identity provider, the recovery flow must point to that system. Do not create a new local password or fallback channel merely so a support contact can process things faster.

### 3.2. Do not treat caller-declared tenant as authority

URLs, hostnames, or UI tenant selections can help with initial routing. The server must still cross-check them against permitted configuration and request context before reading, modifying, or using tenant-private data.

For administrative operations, the effective tenant must be determined from the authoritative context and the operator's current permissions. A `tenantId` field in JSON does not grant the caller permission to modify that tenant's contacts.

For unauthenticated flows, display only publicly permitted support information within the resolved context. Do not use differing contact responses to disclose whether a specific email exists or belongs to a particular tenant.

### 3.3. Fallback routes must also be scoped

If contact A is unavailable, do not fall back to contact B because of "the same administrator" or "the same domain." Fallback routes must be pre-established and pre-authorized, such as a platform operations contact with a defined support scope.

Even platform routes need limits on viewable information and actionable permissions. An escalation-intake role is not authority to unilaterally decide account ownership.

## 4. Versioned configuration model

A configuration can separate display information from controlled notification endpoints. For example:

```json
{
  "tenantId": "tenant-A",
  "revision": 12,
  "support": {
    "displayName": "Organization A Support",
    "publicUrl": "https://support.tenant-a.example/recovery"
  },
  "contacts": [
    {
      "contactId": "contact-71",
      "purpose": "SECURITY_NOTIFICATION",
      "channel": "EMAIL",
      "destination": "security@tenant-a.example",
      "verificationState": "VERIFIED",
      "lifecycleState": "ACTIVE"
    },
    {
      "contactId": "contact-72",
      "purpose": "RECOVERY_ESCALATION",
      "channel": "EMAIL",
      "destination": "recovery-team@tenant-a.example",
      "verificationState": "VERIFIED",
      "lifecycleState": "ACTIVE"
    }
  ]
}
```

This is an example of server-stored data, not a payload where the browser is allowed to self-set the `VERIFIED` or `ACTIVE` flags.

In practice, the record may also require verification timestamp, endpoint version, modifier, approver if applicable, effective time, history, and permission references. These attributes must be updated by authoritative workflows.

Separating `verificationState` and `lifecycleState` prevents confusion: a previously verified address may have been deactivated; a newly proposed address may already have a record yet not be permitted to receive sensitive information.

Do not infer permissions from the domain string in `destination`. A mailbox on the same domain may be a shared group or an account that is no longer appropriate. Conversely, an external support provider may use a different domain yet still be explicitly authorized by the organization through workflow.

## 5. Contact registration and endpoint verification

Two questions must be separated: who has the right to propose configuration for a tenant, and who controls the proposed endpoint. Mailbox verification only answers the second question to the extent supported by that mechanism.

A registration flow may include:

1. An authenticated operator with permission to configure contacts in the exact tenant.
2. The server creates a proposed revision with a specific purpose and endpoint.
3. The system sends a verification challenge to the endpoint via the appropriate channel.
4. The result is checked against the tenant, contact, revision, purpose, expiration, and unused state.
5. Policy evaluates activation conditions, including independent approval or a waiting period if needed.
6. The system activates the exact revision and records an audit trail.

Challenges need an expiration, attempt limit, and proper one-time-use enforcement. If the endpoint changes while pending, an old verification result must not activate the new endpoint.

An address verification link must not simultaneously create an administrative session or assign a recovery role. Someone forwarded the email could open the link; that does not prove they hold authority to manage the tenant.

For a shared mailbox, the organization needs to manage who has access and how membership changes. Sensitive approval decisions should be tied to a traceable authenticated subject in the admin system, rather than merely recording "received email from support group."

## 6. Changing a contact is a sensitive change

An attacker who compromises an administrative session could change the contact to receive information about subsequent recoveries or direct users to a phishing page. Therefore, contact changes must be evaluated by impact, not treated like editing UI text.

Policy may require re-authentication, role restrictions, independent approval, or a waiting period for high-risk changes. Specific requirements depend on the operational model and should not be replaced solely by a code sent to the new address.

A new revision should progress through proposed, verified, and active states. Do not overwrite the active endpoint and try to verify later while the system has already started sending sensitive cases to that address.

Change notifications may need to be sent to established contacts per policy. However, do not blindly send all details to the old channel if there is reason to believe that channel is compromised. The workflow must decide content, recipients, and urgency appropriate to the situation.

If a change is rejected or expires, keep the proposal history without using the unactivated endpoint. Resending a verification email must not silently grant new permissions or revive a revoked proposal.

## 7. Sent content must match the purpose

A valid contact does not mean it should receive all data from every case. A content policy is needed for each notification type.

| Purpose | Content that may be appropriate | Content that should not be sent merely because a contact address exists |
|---|---|---|
| Public support guidance | Contact methods, service hours, controlled support URL | Existence of accounts or private profile details |
| Security alert | Event type, priority level, reference ID, and protected portal URL | Password reset tokens, recovery codes, MFA seeds |
| Escalation | Case ID and minimal info for the authorized unit to pick up | Full identity documents or sensitive evidence over standard email |
| Notification to potential approvers | Instruction to sign in to the portal to view permitted tasks | Unconditional approval authority merely by possessing the link |

Links to the admin portal do not replace authorization checks when opening the case. If a recipient loses their role after sending, they must not continue viewing or approving merely because the old email remains.

Notification templates should avoid leaking additional tenants or out-of-scope accounts. When an identity participates in multiple organizations, information intended for A should not list their membership in B without authorization.

## 8. Routing at configuration usage time

A request may be created before the contact changes and processed only afterward. The system must decide which revision to use and which conditions to check before sending.

No single "always use old" or "always use new" rule fits all notification types. A notice about the contact change itself may need to reference different endpoints than an alert raised after the new revision has taken effect.

Nevertheless, invariants to preserve are:

- The tenant of the event, case, and selected configuration must match under authority.
- The contact's purpose must match the notification type.
- The endpoint must be in a policy-permitted state at the send step.
- Do not switch to an unverified address merely because a new configuration was just proposed.
- Do not send to an endpoint prohibited from use based solely on an old snapshot in the queue.
- Recipient-selection decisions must have an adequate trail for reconciliation.

A contact selection flow can be described as follows:

```text
Read event from authoritative internal source
  → determine tenant and notification type
  → load case in exact tenant if needed
  → apply configuration revision selection rules
  → select contact with matching purpose and permitted state
  → re-check information disclosure limits
  → create delivery job with idempotency identifier
```

Do not allow an event payload from an untrusted source to arbitrarily specify the recipient address. If external integrations exist, event-creation permissions and allowed data must be verified before entering this flow.

When caching configuration, the cache key must include the tenant and dimensions affecting the result, such as purpose and revision. A cache keyed only by `recovery-contact` could return the previous tenant's contact to another tenant.

Cache TTL does not replace a mechanism to deactivate a dangerous endpoint. The design must provide a way to refresh or check status appropriately when a contact is revoked urgently.

## 9. Example lookup key model in Java

The example below illustrates how to express scope in lookup keys. It does not implement caller authentication or decide notification content.

```java
enum ContactPurpose {
    SECURITY_NOTIFICATION,
    RECOVERY_ESCALATION
}

record ContactLookupKey(
        String tenantId,
        ContactPurpose purpose,
        long configurationRevision) {
}

record DeliveryReference(
        String eventId,
        String tenantId,
        String contactId,
        long contactRevision,
        ContactPurpose purpose) {
}
```

`tenantId` in these objects must come from a server-established context, not a value the browser chooses to bypass scope. The storage layer must also query the exact tenant when loading contacts, rather than filtering data only after returning a multi-tenant list to the caller.

`DeliveryReference` helps record which contact and revision were selected without copying full sensitive content into logs. Before resending a failed job, the system must re-apply endpoint validity rules; a job ID is not a license to send to a revoked address.

If multiple contacts share the same purpose, policy must specify whether to send to all, use a priority order, or escalate after failure. Do not pick the first element of an unordered query merely because the code is easier to write.

## 10. Protecting addresses, URLs, and notification integrations

### 10.1. Email addresses and display content

Addresses must be syntax-checked and handled via an appropriate mail-sending mechanism, without concatenating unchecked input directly into headers or command structures. Display names and support text must also be rendered safely to avoid interpretation as code or unintended content.

Normalization for lookups must follow explicit rules and not treat every similar-looking address as the same mailbox. Modifying or truncating an endpoint can change its meaning.

### 10.2. Support URLs

A misconfigured URL can become a phishing vector when users are anxious about losing an account. Allowed protocols and attributes must be restricted, change authority governed, and appropriate destination checks maintained.

Links inside notifications should be constructed from authorized server configuration. Do not take a host or URL directly from an untrusted request to construct an official-looking recovery link.

If a tenant is allowed an external support page, distinguish verifying configuration authority from whether that page is permitted to handle credentials. Do not ask users to enter their current password, MFA seed, or recovery code on a page registered only as a support contact.

### 10.3. Webhooks or automated endpoints

If the product supports webhooks, that is a separate channel with its own policy, not just a URL substituting for email. Destinations the server is allowed to connect to, redirects, and internal networks must be controlled to prevent turning contact configuration into arbitrary outbound calls from infrastructure.

Notification authentication, secret management, and deduplication must be designed accordingly. Do not store webhook signing secrets in publicly viewable fields or log raw values in support logs.

Automatically accessing a URL to validate configuration must also obey those connection limits. Do not trigger broad-privilege calls merely because an administrator just clicked save on an address.

## 11. Handling delivery failures and preserving assurance

Delivery states should distinguish job created, provider accepted, error reported, or outcome unknown. Provider acceptance of an email does not prove an authorized person read it, agreed, or took action.

If delivery fails, retry according to policy with appropriate limits, record the result, and escalate when needed. Do not substitute the address with a value from the current request just to make the notification go through.

States and handling may include:

| Situation | Appropriate handling |
|---|---|
| Temporary provider error | Controlled retry, preserving event ID and scope |
| Endpoint no longer exists | Flag for update by authorized administrator, use pre-authorized fallback route if available |
| Endpoint revoked due to suspected compromise | Stop using per policy, do not blindly resend old jobs |
| Configuration lacks a valid contact for a required purpose | Record missing-configuration state and apply corresponding limits or escalation |
| Unknown whether notification was sent | Reconcile using job ID, avoid claiming the recipient has processed it |

The absence of a contact should not create an approval-bypass path. If a workflow requires an authorized person who cannot currently be reached, it must route according to established procedures rather than allowing self-approval.

Service hours or time zones can help route support. They do not automatically extend token expirations, approval deadlines, or allow delaying alerts contrary to the event's policy.

## 12. When a tenant loses all usable administrators

A special situation occurs when all administrators lose their authentication methods or the last account with configuration privileges becomes unusable. It cannot be safely solved by sending a code to whatever email the requester declares.

A pre-established escalation contact may help start the workflow. However, that person being able to read email still does not prove they own the organization or are allowed to appoint replacement administrators.

Authority recovery workflows must be designed separately: evidence suited to the organization, an authorized reviewing person or group, separation of duties, permitted actions, and audit trails. Contact configuration is only a routing input in that workflow.

If an emergency access mechanism is needed, its activation authority and impact must be predefined. Do not hide a full-privilege admin account behind an ordinary support mailbox.

Once a valid administrative principal is recovered, updating new contacts must still go through the corresponding activation conditions. Do not keep an inadequately controlled temporary address as a long-term contact merely because it was used during an incident.

## 13. End-to-end example: changing tenant A's escalation mailbox

Tenant A is using `recovery-team@tenant-a.example` to receive escalations. An authorized administrator proposes switching to a new mailbox. The server creates proposed revision 13 and keeps revision 12 active within policy-permitted bounds.

The new mailbox receives a challenge bound to tenant A, escalation purpose, and revision 13. Completing the challenge only records control of the endpoint. The operator must still satisfy configuration-change conditions, such as re-authentication and independent approval if policy requires.

Meanwhile, user Lan opens an MFA-loss case for an identity holding memberships in both A and B. A's flow generates escalation data strictly within A's scope; it does not notify B or allow A's contact to change global credentials if A lacks that authority.

After revision 13 takes effect, an old notification job is dequeued. The service does not arbitrarily send to whatever the latest address is. It applies the rules for that event type, checks whether the endpoint is still permitted, and records the revision used.

If the old mailbox is found to be compromised, unsent jobs must be handled under the revocation decision and permitted fallback route. Do not send case details to that mailbox merely because it appeared in the snapshot when the event was created.

The recipient at the new mailbox clicks the link to open the case. The admin portal still requires authentication and checks current permissions. Receiving the email does not automatically grant an approval role or authority to disable Lan's MFA.

## 14. Audit trails, configuration maintenance, and mistakes to avoid

Logs must link the tenant, contact, purpose, revision, proposer, verification result, activation authorizer if any, and effective time. For notifications, it must be traceable which event selected which endpoint and what the delivery result was.

Contact addresses and case details are data requiring restricted read access. Operational reports can use identifiers or masked values when full addresses are unnecessary. Do not put verification codes, recovery tokens, or integration secrets into logs.

Configurations must be maintained when staff leave, support teams change, integration contracts end, or the tenant switches identity providers. Re-confirmation frequency and ways to detect stale endpoints should align with risk, rather than assuming one verification suffices forever.

| Mistake | Consequence |
|---|---|
| Using one generic email for all purposes | Confusing notifications with recovery authority or over-disclosing data |
| Trusting caller-declared `tenantId` | Reading or modifying another tenant's configuration |
| Verifying an address then automatically granting admin rights | Mailbox controller can gain unintended authority |
| Activating a new address before conditions are met | Sending cases to an unauthorized endpoint |
| Configuration cache missing tenant key | Mixing contacts across organizations |
| Resending old jobs without checking endpoint revocation | Leaking info to a prohibited channel |
| Sending personal recovery tokens to a shared support mailbox | Turning a contact group into a path to user accounts |
| Using an unauthorized fallback route | Crossing tenant boundaries or losing accountability |
| Treating email delivery success as approval | Bypassing authentication, authorization, and decision of the authoritative subject |

Reliable tenant contact configuration must maintain the exact tenant, purpose, and revision both at management time and at usage time. When contacts carry only authorized communication capabilities while account-modification authority is checked separately, the system can support users effectively without creating another bypass around recovery workflows.
