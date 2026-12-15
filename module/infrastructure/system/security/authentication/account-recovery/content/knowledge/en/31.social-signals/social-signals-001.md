# Trusted contact recovery

**Trusted contact recovery** is a mechanism that allows users to designate in advance one or more people who can assist when they lose the ability to sign in. A contact may receive a recovery code to pass back to the account owner, or perform a narrowly scoped confirmation action in another design.

The value of the mechanism lies in a support relationship established prior to an incident and managed by the system. Having many mutual friends, knowing family members' names, or appearing in an address book does not automatically grant someone the right to participate in recovery.

A secure design must answer three questions: who has been designated, which specific request they are confirming, and what that evidence allows the system to do. A contact assists with a recovery step; they do not implicitly become an administrator or co-owner of the account.

## 1. Distinguishing trusted contacts from social signals

| Concept | Meaning | Limitations |
| --- | --- | --- |
| Social signal | Mutual friends, public relationships, or facts about a relationship | Can be known, forged, or inferred |
| Registered recovery contact | A person or address designated by the account owner through a controlled process | Has only the recovery role granted by policy |
| Delegated administrator | A principal with administrative privileges under a separate authorization model | Should not arise from the recovery contact role |
| Data legacy contact | A principal participating in a process after the account owner's death | Different purpose and workflow |

NIST describes recovery contacts as trusted individuals whose addresses are designated by the user to receive issued recovery codes. This is a recovery method, not an automatic friend-recognition mechanism. [NIST SP 800-63B-4, Recovery Contacts](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery-contacts)

A product example is Apple's recovery contact: the contact can provide a code to help with recovery but is not granted access to the account solely by holding that role. [Apple Support: Set up a recovery contact](https://support.apple.com/en-us/102641)

This lesson uses illustrative models and APIs for an account recovery service. Choices regarding waiting periods, number of contacts, and evidence policies must be determined based on the service's risk; they do not by themselves certify compliance with an authentication assurance level.

## 2. Clearly choose the model before designing the flow

The three models below may all be referred to as "social recovery", but they do not provide the same type of evidence:

| Model | What does the contact do? | What does the system receive? |
| --- | --- | --- |
| Code via contact | Receives or retrieves a code issued for a recovery attempt, then passes it to the requester after appropriate verification | Proof of possession of the code belonging to that recovery attempt |
| In-app confirmation | Signs into their own account and confirms a contextualized request | A confirmation bound to the principal, case, and action |
| Key material sharing | Holds or uses a share of recovery material under a cryptographic protocol | Ability to recover the key when protocol conditions are met |

The code model does not necessarily prove that the contact has strongly authenticated in an application. The approval model should not simply be a forwarded bearer link treated as the signature of a signed-in person.

The key sharing model requires its own cryptographic design. Counting two "agree" buttons in a database is not threshold secret sharing. Conversely, a system with actual key shares must consider the lifecycle and revocation of key material, rather than merely changing the state of a database row.

It is also necessary to distinguish:

- **Account access recovery:** allows binding a new authentication factor according to policy.
- **Decryption key recovery:** requires material or a cryptographic mechanism that enables recovering the key.
- **Lost passkey recovery:** does not happen automatically when a contact provides a service code.

If the private key no longer exists anywhere and there is no suitable backup mechanism, a social confirmation vote cannot recreate it. The service can allow registering a new authenticator after recovery, but that is a different operation.

## 3. Establish the relationship before losing access

### 3.1. The account owner must be sufficiently verified when changing configuration

Adding or changing a recovery contact is a sensitive change. Someone who has hijacked a weak session should not be able to silently add themselves as a contact and then use that relationship to maintain long-term access.

In the illustrative design, the system requires re-authentication appropriate to the account and action before:

- Adding a contact.
- Changing the address or account that receives requests.
- Changing the approval threshold.
- Removing a contact in a way that alters the protection level.
- Enabling a new recovery method.

Incident signals must be evaluated and notifications sent via an appropriately established channel. A long-lived session is not implicitly sufficient to change recovery configuration.

OWASP emphasizes that MFA recovery mechanisms must avoid becoming a way to bypass MFA; the appropriate approach depends on the application context. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa)

### 3.2. Confirm the right destination and explain the role clearly

An illustrative enrollment flow:

1. The account owner selects a contact in an authenticated interface.
2. The server creates an invitation bound to the account, recipient, and limited role.
3. The recipient confirms their destination or account according to the chosen model.
4. The interface explains what they can assist with, what they are not permitted to do, and how to decline.
5. After activation conditions are completed, the relationship transitions to active.
6. Both parties have a way to review and terminate the role according to policy.

Verifying an email address only proves the ability to receive at that address in the verification context. It does not prove that the display name is the real identity of the acquaintance the account owner intended to choose.

Therefore, the account owner needs a way to recognize and verify the right person, rather than merely seeing a generic "verified" label.

### 3.3. Do not use a newly created relationship to rescue the currently open attempt

If someone requesting recovery can declare a new address as a "trusted friend" and have that address confirm immediately, the system does not have a relationship established prior to the incident.

The design may apply an eligibility timestamp or an activation waiting period based on policy. A new relationship that is not yet eligible must not count toward a recovery case that needs it.

Support staff must not be allowed to bypass this constraint merely because the requester recites accurate biographical details.

## 4. Choose contacts based on support capability and risk

A suitable person is typically someone the account owner can reach again, recognize in real life, and who understands the responsibility of assisting. A close relationship does not mean every situation is safe.

Considerations include:

- Could both people lose their devices or email access in the same incident?
- Does the contact have an appropriately protected account and device?
- Is there a risk of coercion, interpersonal abuse, or conflict of interest?
- Might that person become unreachable in the future?
- Do multiple contacts actually share the same mailbox, device, or manager?

Users should not be forced to declare "father", "wife", "husband", or legal relationships if the system only needs a helper. Relationship labels can create sensitive data without improving the evidence.

Do not infer contacts from the most frequent messaging partner or automatically promote mutual friends to recovery privileges. Selection suggestions, if any, must be distinguished from explicit designation by the user.

People without a suitable social network need an alternative recovery option designed in advance. Lacking a contact should not force them to choose an unsafe person.

## 5. Data model to avoid confusing principals and scope

An illustrative model may include:

| Entity | Key attributes |
| --- | --- |
| `RecoveryContact` | Internal ID, owner account, contact destination or account, status, relationship version, eligibility timestamp |
| `RecoveryCase` | Target account, action to perform, deadline, status, recovery generation |
| `ContactChallenge` | Case, contact, purpose, relationship version, expiration, status, and attempt count |
| `ContactEvidence` | Verified challenge, corresponding contact, acceptance timestamp, evidence type |
| `RecoveryGrant` | Narrow privilege to perform one recovery step, expiration, scope, usage status |

A relationship status may be `INVITED`, `PENDING_ACTIVATION`, `ACTIVE`, `SUSPENDED`, or `REVOKED`. Only relationships eligible under policy may be issued a challenge.

Constraints must reside on the server:

- A contact only assists the account with which the relationship was established.
- A challenge belongs strictly to one case and one specific purpose.
- Changing a contact's email, phone number, or account creates a controlled version change.
- Evidence from one case must not be applied to another case.
- A resend or duplicate callback must not be counted as two pieces of evidence.
- Contact privileges do not grant viewing account data or modifying the contact list.

Unpredictable IDs help reduce enumeration but do not replace authorization checks. The server does not trust `contactId`, `accountId`, or a "confirmed" status merely because they appear in client-sent JSON.

## 6. Recovery flow using codes via contacts

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Service
    participant C as Registered Contact
    U->>R: Open recovery case
    R->>R: Select policy and check eligible contacts
    R->>C: Send case instructions and challenge
    C->>C: Verify request via appropriate contact method
    C-->>U: Pass recovery code for this attempt
    U->>R: Submit code in current recovery session
    R->>R: Verify code, binding, expiration, and replay protection
    R->>R: Evaluate all required evidence
    R-->>U: Progress or narrowly scoped recovery grant
```

### 6.1. Opening a case must not leak the contact network

An unauthenticated person should not receive the full names, emails, and phone numbers of contacts after entering an account name.

The design may use references or partially masked hints when policy permits, but leakage and guessability must be assessed. Responses should also not become a tool for confirming whether an account exists.

The code destination address is retrieved from the stored relationship. Do not send to a new email or phone number entered by the person requesting recovery to replace an old contact.

### 6.2. The code must belong to the right case and purpose

For the illustrative model, each challenge is bound to:

```text
accountId
recoveryCaseId
recoveryGeneration
contactId
contactRelationshipVersion
purpose
requestedActionReference
expiresAt
challengeId
```

The code is the secret of the challenge. Using a valid code against a different `recoveryCaseId` must still fail.

The server generates the code using a cryptographic random source, enforcing expiration and attempt limits. For short codes, storing only a plain hash does not prevent someone who reads the database from brute-forcing the entire code space offline. A design may use HMAC with a separately managed key along with contextual data, alongside access protection and online attempt limits.

Code length and validity duration must be chosen according to policy alongside the delivery channel. Do not unconditionally extend expiration simply because the contact might respond slowly.

### 6.3. Resending and single-use must have clear rules

In an approach where each challenge has only one active code:

- Issuing a new code invalidates the old code.
- Send rate limits are tracked separately from code attempt limits.
- Creating a new case does not automatically clear all anti-abuse budgets for the account.
- Submitting the correct code must consume the code in an atomic operation.
- Valid duplicate requests may return the previous result, but must not create additional privileges.
- After cancellation or expiration, a code must not revive the case.

Limits must reduce spam and code guessing without allowing an outsider to easily lock out all legitimate sign-ins of the account owner.

## 7. Contacts need to know whom they are helping and with what

A recovery message should explain:

- The service name and how to open the official channel independently.
- The account or principal with the minimum information needed for recognition.
- What is being requested, such as assistance in regaining sign-in capability.
- The timestamp and a reference for both parties to cross-check.
- How to decline or report an unrecognized request.
- A warning that assisting may lead to replacing an authentication factor.

Do not use ambiguous labels like "standard verification code" if the code actually serves recovery.

### Do not equate a recovery contact code with a sign-in OTP

In this model, one type of code is designed for the contact to pass back to the person needing help. Therefore, guidance saying "never share any code" can contradict the product flow itself.

It must be stated clearly which type of code may be passed, to whom, for which case, and after what verification. Contacts must not pass on passwords, their own sign-in OTPs, or confirmation codes for another operation.

When receiving an unexpected message, the contact should verify via a previously known contact method rather than just replying to the account requesting the code. A familiar voice, profile picture, or biographical details are not conclusive proof of the person on the other end.

Cross-checking a reference code also only links both parties to the same case. If an adversary opened the case, they may know that reference code; it does not by itself prove they are the account owner.

Do not pressure contacts into approving through urgent notifications or repeated reminders. There must be an easy-to-find "I don't recognize this request" option that does not generate any recovery privilege.

## 8. If using in-app confirmation

Another model allows the contact to sign into their own account and approve. The system must control the contact's session, rather than merely trusting that they opened a link.

An illustrative flow:

1. The contact independently opens the official application or site.
2. The service authenticates them at a level appropriate for the action.
3. The server loads pending cases based on the contact's permissions.
4. The UI displays the action to be assisted and known context.
5. The contact actively confirms or declines.
6. The server records evidence for the exact case, challenge, and relationship version.

A GET request used to view a page must not simultaneously approve. Link previewers or email scanners may access URLs without the recipient taking deliberate action.

If a link itself carries approval authority, it must be evaluated as a forwardable bearer capability. Do not record such evidence as a strongly authenticated action from the contact's account.

When the requested action changes—for example, from registering a new factor to changing the email and disabling MFA—evidence must be re-evaluated and re-confirmation requested when the scope changes. Do not retain existing approvals for a modified intent.

## 9. Multiple contacts and approval thresholds

An application policy may require m of n eligible contacts to participate. This is a design choice that needs dedicated analysis, not a default assumption that "more is safer".

| Scenario | Counting mistake | What needs to be considered |
| --- | --- | --- |
| One person has two emails | Counted as two independent people | Two addresses may belong to the same principal |
| Two contacts share a mailbox or device | Treated as two separate sources | One incident can compromise both |
| Colluding contacts | Assuming meeting the threshold guarantees correctness | Thresholds only protect under the assumed adversary model |
| One contact is busy or lost their account | Automatically lowering the threshold | Creates a weaker path at the exact moment of recovery |
| Contact revoked mid-case | Still counting the old vote without evaluation | Requires validity policy and re-checking |
| One vote submitted multiple times | Each callback adds one point | Requires unique constraint per contact and case |

The server must have a clear definition of the contact principal and counting conditions. At the same time, limitations must be acknowledged: two accounts with different IDs do not prove two independent human beings.

Nor may "two contacts" be treated as "two different recovery methods". For AAL2 in NIST guidance, one option is two recovery codes from different methods; another option is one recovery code combined with a single-factor authenticator already bound to the account. Two codes of the same type from two contacts do not automatically satisfy the requirement for different methods. [NIST SP 800-63B-4, Recovery at AAL2](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery-at-aal2)

An application-designed threshold approval model must be evaluated against its own policy; do not treat vote count as automatic evidence of meeting an AAL.

## 10. Evidence state must be separated from access privilege

An illustrative state flow:

```text
REQUESTED
    -> CONTACT_EVIDENCE_PENDING
    -> REQUIRED_EVIDENCE_SATISFIED
    -> SAFETY_WAIT_OR_REVIEW       (if required by policy)
    -> READY_TO_EXECUTE
    -> COMPLETED

Any incomplete stage:
    -> CANCELLED / EXPIRED / REJECTED
```

`CONTACT_EVIDENCE_PENDING` may already contain some valid evidence. Having a valid code does not necessarily satisfy all policy conditions.

A waiting period creates an opportunity to detect or contest, but does not by itself verify identity. Reaching the end of the waiting period must also not automatically complete recovery if evidence has expired or the case was modified.

Conditions to re-check before creating a grant and before using a grant:

- The case is still valid and belongs to the right account.
- The recovery generation has not changed.
- The contact relationship remains eligible under the effective policy.
- The permitted action still matches the confirmed scope.
- Required evidence remains valid.
- There is no pending cancellation, revocation, or block to process.

A configuration change may make the new policy stricter. Do not allow the requester to pick an older, more lenient policy version to continue.

### Example of processing evidence verified by an internal verifier

```text
acceptVerifiedContactArtifact(internalArtifact):
    # Do not accept a verified=true flag from the client as evidence.
    artifact = loadArtifactVerifiedByServer(internalArtifact.id)

    begin transaction
        case = lockRecoveryCase(artifact.caseId)
        contact = lockRecoveryContact(artifact.contactId)
        challenge = lockChallenge(artifact.challengeId)

        require case is active and not expired
        require case.accountId == contact.ownerAccountId
        require case.generation == artifact.recoveryGeneration
        require contact is eligible for this case
        require challenge is current, unexpired and unconsumed
        require artifact matches challenge purpose and relationship version
        require artifact action reference matches the current requested action

        if evidence for this contact and case already exists:
            return previous result without adding another vote

        store contact evidence with a uniqueness constraint
        mark challenge consumed

        evaluate all required evidence under applicable server policy
        record the resulting recovery state
        append required notifications to transactional outbox
    commit
```

The pseudocode only illustrates applying the result. The step of checking the code or authenticating the contact must separately handle failed-attempt counting, secret management keys, and request authentication. Before consuming the grant, the system must also re-check state that may have changed after this transaction.

## 11. Issue only narrow grants to complete recovery

Contact evidence should not directly create a session with full account privileges.

An illustrative `RecoveryGrant` permits only the defined action, such as proceeding to register a replacement authenticator. The grant is bound to the case, account, recovery generation, continuation session, and purpose; it has an expiration and is consumed once.

For a new passkey, the requester must still complete the registration ceremony and prove control of the new key per the protocol. Do not simply store a self-declared public key because the contact agreed.

For accounts suspected of compromise, the recovery completion plan must handle potentially compromised factors and sessions, pending recovery tokens, and notifications. Do not invalidate all factors the moment an unauthenticated person opens a case, as that can create denial of service.

Notifications should go through established channels appropriate to the situation. Do not send notifications solely to a new email just entered by the person undergoing recovery. NIST requires recovery events to trigger a notification to the user or designated party. [NIST SP 800-63B-4, Account Recovery Notification](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery-notification)

Do not change the contact list in the same implicit operation as registering a new authenticator. Each change has its own scope and authority.

## 12. Abuse prevention and handling unavailable contacts

### 12.1. Risks to include in the threat model

| Risk | Example | Design control |
| --- | --- | --- |
| Account owner impersonation | A messenger knows many details but is not the account owner | Instructions to verify via known contact methods and enforce service evidence requirements |
| Contact account compromise | An attacker reads the code or confirms on behalf of the contact | Protect the contact channel, limit the role, and evaluate additional evidence |
| Planting an adversary's contact | A hijacked session is used to add a new contact | Re-authentication, notifications, and activation conditions |
| Request spam | Multiple cases fatigue the contact into agreeing | Rate-limit request issuance, coalesce notifications, and make declining easy |
| Collusion or coercion | Multiple contacts cooperate to take over the account | Threshold model with clear assumptions and alternative safety options |
| Case swapping | A code for one request is used for another request | Bind challenge, case, purpose, and action |
| Reuse after revocation | An old code arrives late after the relationship was deleted | Check version and current status |
| Support bypass | Staff manually lower requirements when a contact does not respond | Exception process with specific evidence and authority |

A request rejected by a contact is a signal to handle, but does not by itself prove the real user committed fraud. The contact may not recognize the request or may be experiencing an issue.

Similarly, non-response does not mean consent. Timing out should also not automatically reduce the required amount of evidence.

### 12.2. When a contact is no longer usable

A contact may change numbers, lose their account, end the relationship, or no longer be able to assist. The account owner needs a way to view, replace, and revoke relationships while still able to authenticate.

When recovery has started and a contact is unavailable, the system switches to an approved alternative method if available. Do not allow self-adding a new person via biographical claims, do not automatically lower the threshold, and do not treat a new helper as an existing contact.

Circular dependencies must also be avoided: A can only recover via B, while B can only recover via A. Independent fallback methods appropriate to the service should be encouraged.

If there is genuinely insufficient evidence under policy, the correct state is that recovery cannot yet be completed. Do not promise that support can always recover every account or every encryption key.

## 13. Privacy and data lifecycle

A contact list represents human relationships and can be sensitive. The design should store what is needed for the recovery role, not harvest the entire address book or communication history to "score closeness".

Contacts only need to see minimal context to perform their task. They do not need to read messages, view photos, see transaction history, or see the account owner's list of other contacts.

An audit log may record:

```json
{
  "event": "recovery.contact_evidence_accepted",
  "caseRef": "rc_example_opaque",
  "contactRef": "ct_example_opaque",
  "challengeRef": "cc_example_opaque",
  "method": "CONTACT_CODE",
  "result": "ACCEPTED"
}
```

Do not log codes, grant secrets, capability URLs, conversation contents, or full destination addresses in this event. References can still be linked to personal data, so appropriate read permissions and retention periods are needed.

When a relationship is revoked, the application layer must block challenges and evidence that are no longer eligible under policy. Physical deletion of records, audit data, and backups follows their respective retention purposes; do not describe a state change as having deleted all copies.

For people at risk of interpersonal coercion, sending notifications or displaying details to former contacts must be carefully designed. Do not broadcast sensitive support information merely because someone previously held a recovery role.

## 14. End-to-end example: losing a phone containing MFA

Suppose Mai signs in with a password and MFA on her phone. Mai still remembers her password but lost her phone. Prior to the incident, Mai registered An as a recovery contact and the relationship is already eligible.

The service's illustrative policy requires verifying the password still bound to the account together with valid contact evidence, then applying risk-based additional safeguards.

1. Mai opens a recovery case and verifies the still-usable method following the service flow.
2. The server creates a challenge for An using the registered address, not a new destination entered by Mai.
3. An independently verifies the request with Mai via an appropriate contact method and passes the case's recovery code.
4. Mai submits the code in the exact recovery continuation session.
5. The server consumes the challenge, evaluates all evidence, and checks current state.
6. If eligible, Mai receives a narrow grant to register a replacement factor.
7. The service completes the plan for handling the lost factor, sessions, and notifications.

If someone else knows An's name and submits Mai's accurate biographical information, that does not allow them to replace An with a new contact.

If An receives two notifications, submitting the same code twice does not create two pieces of evidence. If the relationship is revoked during processing, the grant issuance or consumption step must re-evaluate according to policy.

If Mai also forgot her password and has no remaining authenticators, the service must choose another option that satisfies policy. Do not retain the "sufficient evidence" conclusion from the single-factor-loss scenario.

## 15. Principles to uphold

- Contacts must be designated through a controlled process before they are needed.
- Recovery assistance privileges differ from data access or account administration privileges.
- Codes, approval votes, and key shares are different types of evidence.
- Challenges bind to the exact contact, case, purpose, relationship version, and action.
- A valid code or an approval vote does not necessarily satisfy the entire recovery policy.
- Multiple contacts do not automatically create independent sources or different methods.
- Revocation, expiration, duplicate submissions, and action changes must be enforced server-side.
- Completing recovery requires narrow grants, session controls, and appropriate notifications.

A social relationship only helps protect an account when translated into a clearly scoped role and evidence. The system remains responsible for deciding what evidence is sufficient to permit recovery.