# Privacy request handling: handling privacy requests during account recovery

## 1. Privacy requests can arise during an access incident

A user who loses their password, phone, or passkey may simultaneously request to view data, rectify contact details, or delete their account. The system must accept these requests without turning them into a bypass to obtain data or hijack access.

**Privacy request handling** is the workflow of identifying, verifying, evaluating, executing, and responding to a request related to personal data. In account recovery, this workflow must address two goals at the same time:

- Legitimate users have a way to exercise their rights even when unable to sign in.
- Unauthorized parties cannot use requests to view, modify, or delete data to harm the account owner.

For example, Mai lost the phone with the MFA app. Mai writes from a new email: "I cannot sign in, please send all account data and change the recovery email to this address." These are multiple requests with different impacts. Receiving the email is not enough to approve all of them.

It is also necessary to distinguish a user exercising rights from an impersonating attacker. When the system does not yet know which party is reaching out, it should manage an unverified state rather than assuming every request is valid or every request is fraudulent.

## 2. Classifying actions before granting permissions

Free-form text may contain both access support requests and data-related requests. Agents or classifiers need to separate actions to apply the appropriate scope.

| Request content | Task to classify | Risk if handled improperly |
| --- | --- | --- |
| "Give me a copy of my data" | Personal data access or export | Sending data to an impersonator |
| "This phone number is no longer right" | Review data rectification and impact on recovery channel | Redirecting code delivery to an attacker's number |
| "Delete my account and data" | Assess deletion scope and retention decisions | Deleting someone else's data or overstating actual deletion |
| "I don't want marketing emails" | Manage communication preferences by purpose | Confusing with a request to stop all security notifications |
| "I lost MFA, reopen my account" | Authenticator recovery | Bypassing conditions for recovering authentication methods |
| "I represent the account owner" | Verify requester and representative authority | Granting permissions to an unauthorized party |

The types above do not automatically share the same processing basis, deadlines, or conditions. The system needs a policy profile matching applicable rights, region, and data type, rather than a single "privacy approved" button for every action.

In design, each action can be represented as a separate item such as ACCESS_DATA, RECTIFY_CONTACT, ERASE_DATA, or RECOVER_AUTHENTICATOR. A single request case can contain multiple items, each with its own decision and progress.

A rectification request should not automatically become permission to register a new authentication method. If a field is both contact information and a recovery secret delivery point, both impacts must be evaluated.

## 3. Separating intake, identification, verification, and execution authorization

These four steps answer different questions:

1. **Intake:** what has the system recorded that someone is requesting?
2. **Data identification:** which data may relate to the person named in the request?
3. **Verification:** is there sufficient basis to believe the contact is that person or a valid representative?
4. **Execution authorization:** which specific action is executed, on which data, and how?

Knowing an email address once associated with an account can help locate data. That does not prove the person currently using that address has the right to receive a copy of historical data.

Similarly, having sufficient basis to fulfill a data access request does not automatically grant a full sign-in session. Permission to download a data package is not permission to remove MFA, change a password, or register a passkey.

EDPB guidance on the right of access under GDPR distinguishes data identification from requester authentication and emphasizes proportionality when additional verification information is needed. This serves as a reference for separating steps while avoiding collecting excessive information. [EDPB Guidelines 01/2022, sections 3.2–3.3](https://www.edpb.europa.eu/system/files/documents/2023-04/edpb_guidelines_202201_data_subject_rights_access_v2_en.pdf)

A status record can use independent fields:

~~~text
PrivacyRequest
  requestId
  receivedAt
  requestItems[]
  requesterIdentityState
  subjectMappingState
  representativeAuthorityState
  applicablePolicyProfile
  assignedOwner
  deadlineTracking
  deliveryPlan
  executionState
~~~

Do not use a single verified=true field to replace all of those dimensions.

## 4. Intake when the user cannot sign in

A post-login self-service portal is a convenient path, but users who have lost authentication methods need an alternative. For example, the system can have a secure contact form or a support workflow assigned to a dedicated team.

In UK guidance on the right of access, the ICO notes that providing information requires an alternative method if the requester cannot or does not want to use a secure online platform. When applied to recovery architecture, this suggests not making signing back in the sole path to initiate a request. [ICO, A guide to subject access — providing information](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/subject-access-requests/a-guide-to-subject-access/)

At the unverified intake step, only minimal data is needed to understand the request and establish communication:

- What the user wants to do.
- An identifier or reference to help locate the record.
- A contact channel usable during processing.
- Information on whether the request is made on behalf of someone else.

Do not require uploading identity documents, facial photos, full statements, or email history by default. Verification data should be selected after evaluating what is genuinely missing.

An initial response can be:

> Your request has been received. The handling team will guide you through necessary steps before providing data or making changes.

This message does not need to confirm account existence, list backup emails, or indicate how many MFA methods the user has.

requestId should be hard to guess, but should not be the sole condition to view case contents. Permission to view detailed status and documents must be checked separately. A case code appearing in a forwarded email must not automatically unlock downloading all data.

## 5. Verification proportionate to data and action

The level of scrutiny needs to reflect the consequences of misverification while leveraging existing evidence to reduce user burden.

Considerations can include:

- An appropriately authenticated session for the task, if the user can still use it.
- Another registered authentication method, such as a retained security key.
- Historical evidence suited to the service model and hard for an outsider to gather.
- An alternative verification workflow conducted by an authorized team.
- Proof of representative authority, when the request is submitted on someone else's behalf.

Do not use public information like date of birth or street address as reliable secrets. Do not treat providing a new email and receiving an OTP there as proof of owning the old account.

If the old mailbox shows signs of compromise, sending confirmation to that same mailbox may not solve the problem. If the old channel is no longer usable, the system needs to consider an alternative rather than looping indefinitely on an uncompletable step.

Within UK right-of-access guidance, the ICO emphasizes that verification requests must be reasonable, proportionate, and only require formal ID when necessary. Uploading ID documents should not be turned into a default for every requester. [ICO, A guide to subject access — Can we ask for ID?](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/subject-access-requests/a-guide-to-subject-access/#can-we-ask-for-id)

If additional documents must be collected, the design should clearly specify:

1. Attributes needing verification and why those attributes are needed.
2. Fields the user may redact before submitting.
3. Upload location, who has access, and retention duration.
4. Outcome recorded after review.
5. How unneeded copies are disposed of per retention decisions.

Do not send ID documents through public tickets or copy documents across multiple internal chat channels. Do not use data collected to verify a request to automatically enrich marketing profiles or unrelated purposes.

## 6. Tracking time and status without resetting progress

A technical workflow can use a state sequence:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> TRIAGED
    TRIAGED --> VERIFICATION_NEEDED
    VERIFICATION_NEEDED --> IDENTITY_CONFIRMED
    TRIAGED --> IDENTITY_CONFIRMED
    IDENTITY_CONFIRMED --> SCOPE_REVIEW
    SCOPE_REVIEW --> EXECUTION_READY
    SCOPE_REVIEW --> DECISION_RESPONSE
    EXECUTION_READY --> EXECUTING
    EXECUTING --> RESPONSE_READY
    EXECUTING --> EXECUTION_ISSUE
    EXECUTION_ISSUE --> EXECUTING
    RESPONSE_READY --> DELIVERED
    DECISION_RESPONSE --> DELIVERED
    DELIVERED --> CLOSED
~~~

These are illustrative workflow states, not a way to automatically determine every legal deadline.

receivedAt should be preserved when changing owning teams, splitting request items, or resending verification instructions. Deadline tracking must rely on a policy profile defined by authorized personnel, with events and reasons for each timeline change.

Do not assume every transition to VERIFICATION_NEEDED pauses the entire clock. Do not set a single blanket rule like "30 days from the user's latest reply" across all request types and regions.

Requests for additional information should be made early, explained clearly, and avoid repeating already sufficient data. If a user's response fails to resolve what is missing, the handling team needs to point out what needs clarification rather than silently sending the case back to the start of the queue.

A system error or slow background job must be recorded as an execution issue. Do not flip the state to "responded" merely because a progress update email was sent.

## 7. Locating and preparing data for the right subject

Once verification criteria are met, the system needs to map the request to the right person's data. One person may have multiple old identifiers, while an email address may be reassigned to someone else over time.

Do not search solely by current email string and merge all matches. Consider accountId, binding history, tenant, timestamps, and relationships across relevant systems.

In the recovery module, relevant data may reside in:

- Contact profile and recovery method change history.
- Password reset or MFA recovery request history.
- Support tickets and previously received verification info.
- Sign-in events, sessions, or risk decisions related to the requester.
- Notification delivery systems, document stores, and related processing services.

Do not assume a single user profile table represents all data. Nor should every record sharing an IP be placed into one person's file, because IPs can be shared.

The data package must be prepared so the recipient understands its contents. Status codes, timestamps, or event types need appropriate explanations. Providing data should be reviewed alongside information about processing within the request scope and applicable policies.

For data containing information about multiple people or information requiring protection, authorized teams must specifically assess what is provided and how it is presented. Do not automatically exclude all logs simply because they sit in a "security system". EDPB guidance on right of access addresses log data as well as balancing the rights of others within the response scope. [EDPB Guidelines 01/2022, scope and limitations of the right of access](https://www.edpb.europa.eu/system/files/documents/2023-04/edpb_guidelines_202201_data_subject_rights_access_v2_en.pdf)

The response package should not become a venue for issuing active secrets such as recovery tokens, private keys, or codes usable to hijack access. Distinguish data describing an event from secrets permitting an action. Every decision to redact or withhold a portion of data needs a rationale and an accountable owner.

An internal manifest can record the search scope and results:

~~~text
DataScopeManifest
  requestId
  subjectReference
  scopeRevision
  systemsReviewed[]
  recordsIncluded[]
  transformationsApplied[]
  portionsRequiringDecision[]
  approvedBy
  preparedAt
~~~

The manifest requires authorization because it may itself describe sensitive data.

## 8. Rectifying data does not mean bypassing account protection

Requests to rectify an email or phone number can directly affect recovery paths. Therefore, the handling team must understand what purpose that field serves before executing.

For example, an incorrect phone number may appear simultaneously in the contact profile, notification delivery system, and MFA recovery mechanism. Updating one table while missing other copies can leave notifications still going to the old party.

A change plan can include:

1. Identify the subject, data field, and value to rectify.
2. Record the decision authorizing processing of the rectification request.
3. Determine the impact on authentication and recovery methods.
4. Execute the change within the approved scope.
5. Handle grants, channel selections, or delivery tasks referencing the old version.
6. Notify through appropriate paths without disclosing extra data to unauthorized parties.

If rectifying data can confer the ability to receive recovery secrets, controls are needed for that impact. An agent should not use a profile edit button to disable the entire MFA recovery policy.

Conversely, do not automatically reply "recover sign-in first" to every data rectification request. The system needs an alternative decision path after appropriate verification, with an explicitly recorded action scope.

In grant design, RECTIFY_PROFILE_CONTACT can be separated from BIND_RECOVERY_CHANNEL. Technical separation must reflect actual policy and must not be used to overlook places still storing inaccurate data.

## 9. Deleting data requires a plan, not just a single statement

An erasure request must be assessed regarding subject, scope, data category, and applicable retention decisions. Outcomes can differ across account profile, delivery copies, verification documents, and incident evidence.

Do not hardcode a rule to "delete all logs whenever a request arrives". Nor should everything be kept indefinitely under an "anti-fraud" label. If a portion of data must continue to be retained under a valid decision, the decision record needs a purpose, scope, accountable owner, and review or end milestone.

An execution plan can classify:

| Data group | Questions to resolve | Execution evidence to record |
| --- | --- | --- |
| Active profile | Which fields are deleted or modified, across which services? | Outcome per plan scope and revision |
| Sessions and recovery grants | Are there pending grants that could reactivate access? | Revocation outcome within permitted scope |
| Prepared data packages | Are there remaining download paths or temp copies? | Download revocation and temp copy deletion status |
| Verification documents | Where do originals and copies reside? | Handling outcome per retention policy |
| Related processors | Which processing requests are needed and confirmed? | Request status and received confirmation |
| Backups | Can they be handled now or via backup lifecycle mechanisms? | Actual status and restore-time measures |
| Retained data | Which scope and reason were approved? | Retention decision and restricted access rights |

Backups need a way to avoid resurfacing deleted data after a system restore. A design can use a protected deletion request list and a re-application workflow during restore. This list also needs minimization, authorization, and lifecycle management.

Do not report "deleted from everywhere" when only a primary table was deleted. The system should distinguish completed work, pending work, and data continuing to be retained under an applicable decision.

If a user simultaneously requests a copy and then deletion, clarify the execution order and scope. Do not let the deletion task run automatically before the data package to be provided is prepared or before resolving conflicts between the two request items.

## 10. Delivering results to the right person

A properly prepared data package can still leak at the delivery step. In account recovery, the old channel may be lost or compromised, while the new channel is not yet bound to the account owner.

Two concepts need separation:

- **Progress communication channel:** used to exchange instructions without disclosing private data before conditions are met.
- **Data delivery channel:** approved after verifying the recipient and reviewing sensitivity.

A new email may be a useful communication channel. Receiving messages at that address is not automatically sufficient to receive the entire data copy or become the new recovery email.

A delivery portal design can use a separate download grant:

~~~text
PrivacyDeliveryGrant
  requestId
  requestItemId
  recipientReference
  artifactId
  artifactRevision
  allowedAction = DOWNLOAD_APPROVED_ARTIFACT
  expiresAt
  state
~~~

This permission does not grant VIEW_ALL_ACCOUNT_DATA, CHANGE_PASSWORD, or REMOVE_MFA. Each access needs to check the grant, the recipient per the chosen delivery mechanism, the data package, and current state.

Do not treat an unguessable link as the sole answer for every sensitivity level. Links can be forwarded or exposed via mailboxes. Delivery mechanisms need to match the risk, while offering alternatives for users unable to use an online portal.

Before delivery, check whether there are new compromise reports, revocation requests, representative changes, or scope adjustments rendering the old package no longer appropriate. When revoking download rights, also handle issued URLs or access mechanisms according to the architecture's actual capabilities.

If the recipient has already downloaded the data, revoking the link does not retrieve that copy. The system should accurately record the delivery timestamp and outcome rather than creating the impression that any disclosure can be reversed.

## 11. Scoped execution and resumability after failure

Support teams, privacy teams, and recovery services may collaborate yet need clear responsibilities:

- The intake team identifies request types and guides users.
- The verification team records outcomes within its assigned scope.
- Authorized personnel determine processing scope and related decisions.
- Technical services execute the approved plan.
- The delivery mechanism checks the recipient and result access rights.

Do not grant a support account an all-in-one permission to view documents, export all data, and remove MFA without case scoping.

An execution command can bind to the request item and plan revision:

~~~text
executeApprovedRequestItem(requestId, itemId, expectedRevision):
    request = loadRequestForAuthorizedOperator(requestId)
    item = request.findItem(itemId)

    require item.identityDecision is sufficient for this action
    require representative authority is sufficient when applicable
    require item.executionPlan.revision == expectedRevision
    require item.executionPlan is approved and current

    operationKey = deriveOperationKey(
        requestId,
        itemId,
        expectedRevision,
        item.action
    )

    if completedResultExists(operationKey):
        return recordedResult(operationKey)

    execute only the approved subject and data scope
    record per-system outcomes durably
    schedule retry for eligible incomplete work
    report actual completion and unresolved parts
~~~

This is orchestration pseudocode. In distributed systems, you cannot rely solely on an "already ran?" check at the top of a function to guarantee no duplicate execution when multiple workers exist. Appropriate idempotency or coordination mechanisms are needed where mutations occur.

Subject identifiers and data scope must come from the approved plan, not directly from arbitrary parameters in a user's HTTP request.

When a task fails in one service, preserve the outcomes of completed parts and resume the remaining parts per policy. Do not blindly re-execute a destructive data operation simply because the first attempt's response was not received.

Minimal logs can record requestId, action type, reference scope, decision revision, executing user or service, timestamp, and outcome. Do not copy full documents, tokens, or data packages into logs.

The request handling workflow also creates new data. Tickets, verification photos, export packages, delivery URLs, and decision records need their own lifecycles. Closing a case does not mean every temporary copy has been handled; cleanup outcomes must be tracked against the defined scope.

## 12. Practice scenario

Mai lost access to her phone and old email. From a new email, Mai submits three requests:

1. Receive a copy of personal data.
2. Delete documents previously submitted for account verification.
3. Change the recovery email and remove MFA to sign back in.

The support team finds the corresponding account name and an old ticket. An agent suggests sending all data to the new email, then deleting logs to "protect privacy".

Analyze:

- Did finding the account resolve the identification step or the verification step?
- Which actions need to be separated into distinct request items?
- For what communication can the new email be used before being approved as a delivery channel?
- Which additional documents or evidence are truly necessary, and which data can be avoided?
- Does permission to receive a data copy allow changing the recovery email or removing MFA?
- Which copies and retention decisions must deleting verification documents account for?
- If one service deleted successfully while another failed, how must the system respond and resume?
- Which minimal record helps prove the request was processed without retaining full sensitive data?
- If the new email is reported compromised right before delivery, how must the pending download grant be re-evaluated?

An appropriate plan needs to specify the verified person, permitted actions, data in scope, delivery method, and actual outcomes. Successfully processing a privacy request does not automatically mean the account is recovered, and successfully recovering sign-in does not automatically fulfill data requests.
