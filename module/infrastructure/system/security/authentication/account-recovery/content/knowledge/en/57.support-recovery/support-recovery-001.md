# Support recovery intake

## 1. Where does support intake sit in the recovery flow?

Support recovery intake is the step of receiving a help request when a user cannot regain access using their existing methods. The situation may involve a lost password, a lost MFA phone, an unusable passkey, a lost security key, or a suspected account takeover.

The output of this step is a case record clear enough to be routed to the proper handling process. Creating a case record does not prove the submitter is the account owner and does not by itself authorize resetting a password, removing MFA, or changing a recovery address.

Three states need to be separated:

| Achieved state | Meaning |
| --- | --- |
| Request received | The system has stored the information needed for processing |
| Eligibility verified | Evidence has been checked against the appropriate policy |
| Access recovered | Permitted changes have been completed under the business contract |

If the UI or an agent says "recovery approved" right after creating a ticket, the requester may understand that access has been granted even before verification.

[OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) emphasizes that mechanisms supporting access recovery when MFA is lost must not become an account takeover bypass. Intake must therefore assist users in difficulty while preserving authorization conditions.

## 2. Defining the goals and limits of intake

An intake step can perform the following tasks:

- Record the type of difficulty and the method reported as lost or unusable.
- Collect the identifier needed to locate the record according to policy.
- Record the communication channel and the verification level of that channel.
- Distinguish between a lost method and a suspected takeover.
- Guide the user to a self-service path that is still applicable.
- Generate a case reference and route it to the appropriate specialist queue.
- Record an audit trail of who handled the intake, from which channel, and when.

Sensitive changes must belong to a process with separate permissions and conditions. Intake staff should not have a "bypass MFA" button merely because they spoke with the caller.

Do not treat urgency, the caller's confidence, or their knowledge of many personal details as proof of account ownership. Any of these can be elements of a social engineering attack.

A useful design principle is:

> Intake enables case handling; verification and approval create the conditions for a permitted recovery action.

## 3. Selecting intake channels and recording the right trust level

Requests may arrive from a public form, an application, chat, email, or a phone call. Channels do not carry the same level of authentication.

| Intake channel | What can be known | What must not be assumed |
| --- | --- | --- |
| Unauthenticated form | Someone submitted self-declared data | That person is the account owner |
| Email sent to support | A message exists along with sending-related metadata | The sender address is sufficient to grant recovery |
| Phone call | A voice interaction occurred | Caller ID or voice proves identity |
| Logged-in session | A principal exists in the current authentication context | The session has not been hijacked or holds enough authority to change MFA |
| Organization internal channel | The caller came through an internal system | Every internal employee is permitted to recover every account |

The identity of the handling agent must also be clear. Use a controlled staff principal, avoiding storing only a display name or shared account when accountability is needed.

If a customer is transferred between channels, preserve the case link and sourced verification history. Do not let each agent assume a previous agent already verified the user just because the case status is "in progress".

A call transfer or a message from a new chat account does not automatically inherit the authority of the previous session. Linking conditions between interactions must be defined.

## 4. Collecting minimal and purposeful data

Intake should ask for information that helps classify and route the case. Do not ask the user to dump all personal data into a ticket.

| Information | Purpose | Limit |
| --- | --- | --- |
| Related service or tenant | Route to the right system | Do not disclose information about other tenants |
| Declared account identifier | Support internal lookup | Not yet proof of ownership |
| Incident type | Lost password, MFA, passkey, or device | Use clear categories, with a short description if needed |
| Remaining usable methods | Find an appropriate self-service or verification path | Ask only about status, never ask for method secrets |
| Anomaly indicators | Classify suspected takeover | Record as reported if not yet verified |
| Proposed contact channel | Communicate about the case | Do not automatically turn it into a new recovery address |
| Time of discovery | Help assess the timeline | Distinguish declared time from server receipt time |
| Accessibility support needs | Choose an appropriate guidance format | Do not lower security requirements |

Examples of appropriate questions: "Which registered authentication methods can you still use?" or "Do you suspect someone else is currently using the account?".

Do not ask users to send passwords, login OTPs, recovery codes, or MFA seeds in chat, email, or ticket descriptions. If a valid process requires presenting a recovery code, the user must enter it at an official verification interface designed for that purpose, not send secrets to an agent to note down.

Do not request photos of identity documents by default merely because the user called support. If an authorized identity verification step exists, that step requires its own purpose, collection conditions, storage location, and access controls.

## 5. Looking up accounts without disclosing information

Identifiers entered by the user help the system look up records, but public responses must not become an account enumeration tool.

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request) recommends consistent messaging for existing and non-existing accounts, along with controls on response timing and abuse. For public intake, both automated messages and how agents reply must be considered to avoid leaking the same information through another channel.

An intake acknowledgment can look like:

```text
We have received the information you submitted.

Your case will be reviewed under the access support process.
Receiving this request does not confirm account ownership
and has not changed any sign-in methods.

Do not send passwords, OTPs, or recovery codes in correspondence.
Only follow the steps instructed on official channels.
```

Do not read back the account's full email address, phone number, or list of MFA methods just to ask "is this yours?". An unverified caller can harvest information from that kind of confirmation.

If the account cannot be found or cannot be uniquely identified, record an appropriate internal status and route it according to policy. Do not automatically create an account link just because a name or address looks similar.

Internal information indicating that a case has been linked to an account still requires access control. It should not appear on an uncontrolled public status-lookup endpoint.

## 6. Separating the communication channel from account control

Someone who lost their old email often asks support to contact them at a new email. Such a channel may be needed to exchange instructions, but it is a claim that must be managed.

Distinguish between:

- The address used to communicate about the case.
- The address registered to receive security notifications.
- The address permitted to receive recovery evidence or codes.
- The sign-in address or contact information of the account.

Confirming that the submitter can receive email at a new address only proves a degree of control over that address under the confirmation mechanism; it does not prove they own the account requesting recovery.

Do not change the account's recovery address immediately at intake "to send the link conveniently". Doing so lets an attacker choose where the next recovery step is delivered.

If a callback is needed, the source of the callback number and the call's purpose must be defined. A number just provided by the caller does not automatically become a verified number for the account. Existing numbers on file must also be evaluated for compromise or disuse.

Do not automatically restore an old address when the user says the new address does not work. The old address may have been changed because it was exposed, lost control, or reassigned to someone else.

## 7. Classifying risk for routing, not granting access

An illustrative classification flow:

```text
Receive request
  -> verify data is sufficient for intake
  -> record status of remaining usable methods
  -> record suspected takeover if reported
  -> find a policy-permitted handling path
     -> guide to self-service
     -> route to support review
     -> escalate to incident response team per criteria
     -> request minimal additional information
```

Do not automatically disable the entire account just because an unverified person flagged "account was hacked". Receiving a suspicion report and applying protective measures must be separated to avoid creating a denial-of-service tool.

This also does not mean ignoring warning signs. Appropriate suspension, revocation, or restriction actions must go through a handling mechanism with defined conditions, authority, and risk assessment.

Cases requiring attention may include losing both email and MFA, requesting an immediate contact address change, high-privilege accounts, multiple similar cases, or a caller pressuring staff to skip the process.

"Urgent" is classification metadata, not authority to bypass controls. Do not promise to skip verification steps because the caller is an executive, a major customer, or under time pressure.

## 8. Choosing a verification path aligned with account foundation

Intake needs to know which handling paths are supported by policy, but must not invent verification methods when the user cannot satisfy existing paths.

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery-methods) describes categories of recovery methods and allows application-specific methods based on documented risk analysis. Having a support agent involved does not by itself create an exception to bypass all requirements.

If the account previously underwent identity verification under an appropriate process, a re-verification path tied to the established record may exist. Without such prior binding, a new photo of an identity document does not by itself prove the holder owns the existing account.

Within NIST's scope, the document also distinguishes accounts without prior identity proofing from cases where reproofing can be used. The same promise of "just send an ID to get it back" should not be applied to all accounts. [NIST SP 800-63B-4, recovery requirements](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery-without-identity-proofing)

Name, date of birth, public information, or screenshots may be useful for locating a record, but should not be treated as sufficient evidence merely because the caller knows them.

If no permitted recovery path exists, report the limitation accurately and route to an exception process if the organization defines one. Do not grant access using a weaker method chosen ad hoc by an agent to close the ticket.

## 9. Managing intake state independently from verification

An illustrative intake state model:

| State | What is confirmed |
| --- | --- |
| RECEIVED | Minimal information has been received and stored |
| NEEDS_INFORMATION | Data required for routing is missing |
| ROUTED_TO_SELF_SERVICE | An appropriate self-service path has been provided |
| READY_FOR_REVIEW | The case is sufficient to forward to a responsible reviewer |
| CLOSED | Intake work has ended for a defined reason |

These states are not identity verification results or credential change results.

Example of a redacted internal case record:

```json
{
  "caseRef": "case_example_901",
  "intakeState": "READY_FOR_REVIEW",
  "receivedAt": "2026-11-24T11:00:00Z",
  "channel": "PUBLIC_SUPPORT_FORM",
  "actor": {
    "kind": "RECOVERY_CLAIMANT",
    "principalRef": null
  },
  "accountLocatorRef": "sensitive_input_example_31",
  "accountBindingState": "UNCONFIRMED",
  "reportedProblem": "LOST_MFA_DEVICE",
  "reportedRemainingMethods": [
    "PASSWORD"
  ],
  "reportedCompromise": false,
  "contact": {
    "valueRef": "sensitive_contact_example_12",
    "verificationState": "UNVERIFIED",
    "purpose": "CASE_COMMUNICATION"
  },
  "assignedQueue": "RECOVERY_REVIEW",
  "recoveryAuthority": "NONE"
}
```

Values are examples only. Identifier and contact data are stored in protected storage; a reference is not authority to load that data.

`reportedRemainingMethods` and `reportedCompromise` are claims, not server-proven account state. `READY_FOR_REVIEW` only states that the case is ready to review, while `recoveryAuthority=NONE` expresses that intake has not granted recovery authority.

If a case is routed out and returns needing additions, preserve the source and timestamps of changes. Do not use a single generic "verified" label for both confirming a contact email and verifying account ownership.

## 10. Preventing abuse and preserving the handoff chain

Public support channels can be used to create bulk cases, cause overload, exhaust staff, or approach multiple agents to find someone willing to skip the process.

A design can combine:

- Rate and volume limits across appropriate scopes.
- Limits on data size, free-form text, and attachments.
- Duplicate case detection without revealing that someone else opened a case.
- Recording handler transfer history to avoid re-verifying under lower standards.
- Separating intake, evaluation, and execution permissions for sensitive changes.
- Monitoring repeated requests to switch channels, alter information, or skip steps.

Do not lock a victim's account merely because too many unverified tickets exist. Abuse controls must protect the account owner's usability and the support team's processing capacity.

Do not merge two cases solely based on matching declared name, IP, or phone number. Linking requires sufficient grounds and proper access controls to avoid exposing someone else's correspondence.

Each handoff should preserve: what was declared, what was checked, who checked it, under which process, and what remains unmet. A single sentence saying "customer previously contacted support" is not enough.

A case reference is for reference, not implicit permission to read the full ticket. If there is a status-tracking page for unauthenticated users, design separate access controls rather than relying solely on knowing `caseRef`.

## 11. Responses, staff permissions, and data protection

Intake staff need clear guidance templates, but should not publish anti-fraud thresholds or internal verification details that help callers tailor their story.

A response may include:

```text
Your case has been received with the provided reference code.

The next step is to review the information under the access support process.
We have not changed your password or authentication methods.

Do not send passwords, OTPs, recovery codes, or ID photos in reply to this message.
If additional verification steps are needed, complete them on the instructed official channel.

Having a case code does not replace account recovery requirements.
```

Do not promise a completion time or access-grant outcome while verification is pending. Estimated review times based on realistic operational commitments may be stated, while distinguishing case review time from successful recovery time.

Intake staff permissions should suffice to view and update assigned cases, without implicitly including authority to remove MFA, modify passkeys, read all evidence, or bulk-export data.

Audit case creation, contact data changes, queue transfers, and sensitive access. Separate the requester actor, handling agent, and target account; do not record the account owner as the initiator when only self-declared data exists.

Set retention policies for tickets, call recordings, and attachments. Do not copy sensitive data into operational logs or uncontrolled communication channels merely for convenient handoff.

If a user sends secrets or identity documents outside the process on their own, handle them according to defined data-protection procedures, avoiding forwarding the raw contents to multiple people.

## 12. Illustrative scenarios

### Lost MFA phone but another method remains

The intake agent records the lost method type and the status of the remaining method declared by the user. If a suitable self-service path exists, guide the user to complete it on the official interface. Do not ask them to read an OTP to the agent or disable MFA to shorten the steps.

### No longer has access to email and security key

The case is routed to a policy-permitted review path. The new email is recorded as a proposed communication channel with an explicit status; it does not automatically become a destination for recovery authority.

### Caller claims to be a manager and needs immediate handling

The agent notes the urgency level, while maintaining verification requirements and permission boundaries. Titles, job positions, or pressure do not replace evidence.

### User reports the account was just compromised

Intake records the suspicion and routes it to the proper incident-handling mechanism. Protective measures are evaluated according to policy; submitting an unverified report does not automatically authorize changing credentials or locking the entire account.

### Previous case unfinished and caller opens a new case

The system correlates and hands off the case under appropriate access controls. Do not let a new case erase the history of unmet conditions or create an opportunity to pick another agent to evade verification.

Support recovery intake is effective when users facing an incident receive clear guidance and the handling team receives a structured record with transparent trust levels. Keeping boundaries between intake, verification, and authorization helps users without turning support into an account takeover method.