# Identity Proofing Privacy: Protecting Data During Identity Verification

## 1. Identity Proofing Creates a Sensitive Data Zone

Identity proofing is the process of establishing confidence that a subject has an appropriate association with the identity or attributes they claim. Depending on the service, this process may rely on documents, authoritative data sources, a verification provider, or a combination of methods.

In IAM, identity proofing can support account creation, linking to an existing profile, access recovery, or performing a business action requiring higher assurance. It does not necessarily occur at every sign-in.

This process may collect document images, facial photos, videos, contact info, or personal attributes. Those data elements can be copied, correlated, or used outside their intended purpose if the design focuses only on the "verification succeeded" outcome.

Identity proofing privacy is controlling data and privacy impact across the entire process: deciding whether verification is needed, what evidence is required, who may view it, which parties receive the data, and when the data ends its lifecycle.

Running example: An Binh provides a contract management portal. Certain operations require confirming that a user is associated with an existing partner record. The IAM team must achieve that goal without turning every account into a complete archive of personal identity documents.

## 2. Distinguishing Proofing, Authentication, and Authorization

These three activities are related but do not substitute for one another:

| Activity | Question Answered | Example |
| --- | --- | --- |
| Identity proofing | Is there basis to trust the subject is bound to the claimed identity or attributes? | Checking evidence and verifying the applicant has an appropriate association |
| Authentication | Does the current subject prove control over the authenticator bound to the account? | Signing in with a security key or registered factors |
| Authorization | What is the subject permitted to do in the current context? | Allowed to view or approve a specific contract |

An identity-proofed account is not automatically granted administrative privileges. A login session with MFA also does not prove every attribute in the profile is accurate.

Similarly, verifying one attribute does not mean every aspect of a person has been verified. You might only need to confirm the person belongs to an organization, exceeds an age threshold, or is linked to a specific record.

Name outcomes according to the scope actually checked. A generic flag like `verified user` is easily interpreted by services more broadly than the original evidence warrants.

## 3. Starting with Whether Collecting Real-World Identity Is Necessary

Not every account requires documents or a real-world legal name. Verification strength should serve the flow's needs and the impact of misidentification.

Design questions include:

- Does the business process need to know exactly who this person is, or only a single attribute?
- Can an organizational account or an existing trusted source be used?
- Can association with a record be verified without receiving a copy of the entire document?
- Does data already residing elsewhere genuinely need to be copied into IAM?
- Is the chosen method suitable for the actual user populations?
- If verification cannot complete, is there an alternative path with a clear scope?

For example, an internal forum that only needs to check whether a member still belongs to the organization may not need personal ID photos. Another flow needing to match a representative against a partner record may require different evidence.

Do not use "more documents equals more security" as a default rule. Collecting extra data increases the volume of information needing protection without necessarily increasing confidence proportional to the risk being addressed.

If verification needs to be stepped up at a specific point, a dedicated flow can be arranged for that operation. It is not necessary to require every user to submit the same evidence bundle immediately upon account creation.

## 4. Examining Privacy Step by Step Across the Workflow

An illustrative workflow:

~~~mermaid
flowchart TD
    A[Define goal and scope] --> B[Choose required method and evidence]
    B --> C[Controlled collection]
    C --> D[Check evidence and source]
    D --> E[Verify association with subject]
    E --> F[Make scoped decision]
    F --> G[Bind outcome to right account]
    G --> H[End temporary data lifecycle and retain needed parts]
~~~

Each step carries distinct risks:

| Step | Privacy Issue to Control |
| --- | --- |
| Choosing evidence | Collecting too much information relative to the goal |
| Collection | Wrongful upload, transmission over unsuitable channel, or exposure in logs |
| Checking evidence | Extracting additional unnecessary fields |
| Verifying association with subject | Collecting photos or biometrics beyond need |
| Decision-making | Turning a localized assessment into an overly broad inferred profile |
| Binding outcome | Mis-linking accounts or creating unintended shared identifiers |
| Retention and termination | Temporary copies, recipient data, or backups persisting longer than designed |

Checking that a document appears valid and verifying that the applicant is associated with that document are different tasks. If only one step was checked, do not record the outcome as completing the entire process.

An indeterminate result must also be represented separately from a rejected result. Network errors, unreadable images, and failing evidence conditions are not the same cause.

## 5. Minimizing Evidence and Processed Attributes

For each data field, identify the question that field helps answer.

| Need | Data Reduction Approach to Consider |
| --- | --- |
| Checking an age threshold | Receive a threshold-met outcome where appropriate, instead of forwarding date of birth to all apps |
| Verifying organizational affiliation | Use attributes or confirmation from an authoritative org source |
| Matching an existing record | Use fields needed for matching; do not copy the entire record |
| Explaining a decision | Keep the outcome and necessary references instead of retaining evidence images by default |
| Preventing improper repeated use | Define dedicated matching mechanism and scope; avoid creating an uncontrolled shared identity store |

This table lists design options; it does not claim source data can always be eliminated. A verification step may need access to detailed data during processing. In that case, restrict processing locations, viewers, and data lifetime.

Masking or redacting fields on a document is appropriate only if the verification method can still achieve its goal. Do not instruct users to redact parts that the process actually needs to evaluate evidence.

OCR text is also a copy requiring management. Deleting the image while keeping all extracted text in another table has not reduced retained information as intended.

Derived data—such as match scores, suspicion flags, or relationships between records—can also be sensitive. Do not inventory only input images while ignoring outputs generated during processing.

## 6. Collecting and Temporarily Storing Bound to the Verification Session

Submitted data must be bound to the right subject and the right proofing session. A successfully uploaded file does not mean it already belongs to the right account.

Technical controls to consider include:

- Authenticate or confirm appropriate context before permitting evidence submission.
- Bind uploads to a server-side verification session.
- Enforce file type, size, and retry limits per design.
- Use storage identifiers containing no document numbers or personal information.
- Control object read permissions and access expirations.
- Protect data in transit and at rest.
- Separate temporary staging areas from longer-term result storage.

If using upload URLs that grant access capability, protect those URLs as sensitive information. Do not put them into general logs, page analytics tools, or support notifications with broad viewer scopes.

Do not store document images at public paths solely because filenames are hard to guess. Unpredictable filenames do not substitute for permission checks.

Processing flows must also manage intermediate copies: temporary files from image processors, OCR text, document-viewer caches, queues, and inputs sent to verification providers.

For canceled or expired attempts, establish mechanisms to terminate temporary data. Do not leave files merely "unlinked from the session" and sitting indefinitely in storage.

## 7. Biometrics Must Be Evaluated Against Specific Needs

Some workflows may use facial photos, matching against document photos, or liveness checks. Those methods create additional data and risks that require evaluation.

Distinguish input photos, videos, derived biometric features or templates, and match outcomes. They are not the same data type and may reside in different systems.

Questions to clarify:

| Question | Design Implication |
| --- | --- |
| Why is this method needed? | Avoid collecting biometrics merely because an integration offers it |
| What does the method actually check? | Do not interpret a match score as an absolute guarantee |
| Where are raw data and templates stored? | Define protection scope and lifecycle termination |
| Is it transferred to other parties? | Control copies and subsequent usage |
| What fallback exists for users who cannot complete it? | Avoid forcing users to repeat an unsuitable method |
| Is the data used to develop models? | Identify a separate activity that must be established independently |

Facial images or features cannot be changed simply like changing a password. Therefore, the consequences of data exposure must be weighed right from architectural selection.

Liveness and matching checks are not guarantees against spoofing. Systems can also falsely reject or fail to process due to devices, lighting, or other conditions. Workflows must distinguish these cases and provide appropriate support paths.

A proofing outcome should not become the basis for automatically attaching unnecessary inferences about a user. Data submitted for identity verification is not implicitly training or analytics data for other goals.

## 8. Constraining External Providers and Manual Reviewers

Using an external provider does not eliminate responsibility for designing the data path. Know which data is sent, who actually processes it, and what portion is retained after completion.

Items to clarify for each integration:

- Input dataset and output results.
- Usage purpose of each data category.
- Temporary copies, backups, and derived data.
- Access permissions of operators or reviewers.
- Retention, termination conditions, and confirmation methods.
- Whether data is used for other activities.
- Handling of errors, disputed outcomes, and data incidents.

Do not send the entire IAM profile just to call a document verification service. A recipient should receive only the data needed for its assigned function.

Manual review may be necessary in some flows, but it creates access to sensitive data. Reviewers can be restricted by role, case, time window, and visible field types.

Opening full details, unmasking info, downloading, or bulk exporting require separate appropriate permissions. Account support staff do not inherently need permission to download all evidence images.

Avoid passing documents via personal chat or attaching them to shared tickets just to resolve a case quickly. Provide a controlled support channel with traceability of who viewed the data and why.

## 9. Storing Scoped Outcomes Instead of Distributing Evidence

Many applications need only the outcome of a verification, not the document images or biometric data used to produce it.

An illustrative outcome record:

~~~json
{
  "proofing_reference": "proof-example-42",
  "subject_reference": "subject-example-18",
  "workflow": "partner_account_linking",
  "outcome": "verified",
  "verified_attributes": [
    "association_with_existing_partner_record"
  ],
  "policy_version": "partner-linking-v3",
  "completed_at": "2026-01-15T08:30:00Z",
  "evidence_reference": "restricted-evidence-example-7",
  "retention_policy_reference": "partner-proofing-lifecycle"
}
~~~

Values are mock data. An evidence reference must not by itself grant permission to read the evidence.

The record above describes a specific relationship within a specific workflow. It does not claim the user has had all attributes verified, is eligible for every business action, or has permission to access every partner record.

Applications consuming the result need to know:

| Item | Reason |
| --- | --- |
| Who issued the result | Determine whether the source is trusted for this goal |
| Which account the result binds to | Avoid applying it to another subject |
| Which attributes or relationships were checked | Avoid interpreting beyond scope |
| When the result was generated | Assess freshness per policy |
| Which workflow and version were used | Understand the evaluation basis |
| Which parties may receive and use it | Restrict forwarding or reuse |
| Current status of the result | Handle cases where the result is superseded or no longer accepted |

If results are passed via messages or assertions, check integrity, issuer, recipient, subject binding, and timestamps per the chosen mechanism.

Reusing a suitable result can reduce resubmitting evidence, but it should not become a shared global identifier enabling all parties to track the same individual. Consider scoped references and limit linkability.

## 10. Binding Outcomes to Accounts Without Creating Takeover Paths

Proofing can succeed at evidence evaluation yet fail at account binding.

For example, one person's document is verified, yet the outcome gets attached to a session controlled by someone else. Or an operation links two accounts using matching emails without proper proof of control and association.

Control the handoff points from proofing to the account:

- Which session and subject the outcome binds to from the start.
- When confirming a link is permitted.
- Who has permission to change the link target.
- How retries, expirations, and late-arriving results are handled.
- What evidence is required when merging or splitting accounts.
- Which notifications help account owners notice unwanted changes.

Do not rely solely on a mutable or reassignable identifier field to bind evidence to an account long-term.

Notifications must also exercise data restraint. A notification of a verification or account-linking event does not need attached document copies, full document numbers, or facial images.

Recovery workflows after losing authenticators must be evaluated as a separate flow. Do not automatically accept document photos sent to support as sufficient proof to replace credentials or take over account control.

## 11. Lifecycle of Evidence, Derived Data, and Audits

Not every data type in proofing needs to be kept for the same duration.

| Data | Lifecycle Question |
| --- | --- |
| Input photos or video | Still needed after the decision is made? |
| OCR text | Which fields remain needed, and how is the full text handled? |
| Biometric templates or features | Need storage or only ephemeral processing? |
| Decision scores and reasons | What granularity is kept for explanation and reconciliation? |
| Proofing result | Which flows may still use it and until what condition? |
| Evidence access audit | What is retained to govern viewing and handling of data? |
| Copies at provider | Who executes termination and with what confirmation? |

Distinguish invalidating an evidence record, prohibiting use of a result, and deleting stored data. Flipping a status flag does not prove data was deleted from copies.

Conversely, deleting evidence does not necessarily mean erasing every minimal trace that a decision occurred. Retained portions need clear purposes, scopes, permissions, and termination schedules.

Do not invoke anti-fraud as a default reason to retain all documents indefinitely. If data is needed for that activity, specify exactly what must be kept, who may use it, and review conditions.

Manage canceled, rejected, and incomplete sessions as well. Those sessions can still hold real user documents.

For backups and restoration, account for the possibility that lifecycle-expired data reappears. Restore procedures must apply current restrictions before returning data to active usage flows.

## 12. Providing Meaningful Information and Support Paths

Users should understand what they are being asked to do before submitting data, rather than seeing only a generic accept button.

Points to articulate clearly include:

- The purpose of the verification attempt.
- Types of evidence or attributes to provide.
- Which parties participate in processing.
- Which data is retained and how its lifecycle is managed.
- What happens when the process does not complete.
- Support paths or alternative methods where appropriate.

Clear explanations do not substitute for technical controls. A screen stating data is used solely for verification must align with actual system and provider configurations.

Do not keep asking users to upload more documents without specifying what information is missing. Repeated retries can multiply stored data without resolving the failure cause.

Provide a way to handle indeterminate or mis-evaluated outcomes, with restricted data access for support staff. Fixing an error should not force users to send evidence over a less controlled channel.

## 13. Scenario at An Binh

An Binh initially accepted document photos via support tickets to link users with partner records. Photos were saved in tickets, OCR text in a separate table, and full results were written to logs.

This design created multiple copies operators could scarcely track. Each time an error was handled, additional staff could view the documents.

The IAM team shifted to a clearly scoped flow:

| Component | Handling Approach |
| --- | --- |
| Initiation step | Clearly identify session and partner record to link |
| Collection | Receive evidence through a controlled flow |
| Processing | Send only needed fields to the verification component |
| Support | Allow staff assigned to the case to view only necessary portions |
| Result for application | Return verified association and appropriate reference |
| Logs | Record processing milestones, outcome, and reference—no images or full OCR |
| Completion | Clean up temporary data and apply lifecycle to retained parts |

Another application later wanted to use submitted photos to personalize UI avatars. The team did not treat the photos' existence as sufficient reason to transfer them. The proposed new use was reviewed before any data flow change.

When the provider returns an indeterminate error, the system records the accurate status and directs the user to an appropriate support step. It does not assume the user is fraudulent or demand infinite retries of the same method.

The contracts application receives only the outcome needed to link the record. Permissions to view or approve contracts are still evaluated separately under access policy.

## 14. Design Checkpoints

| Scenario | What to Ensure |
| --- | --- |
| Flow does not require real-world identity | Do not collect documents automatically just because capability exists |
| User submits evidence | File binds to the right session and is non-public |
| Document contains many fields | Process and forward only necessary portions |
| OCR or image processing creates intermediate files | Intermediate copies have permissions and lifecycles |
| Facial matching is used | Distinguish raw data, features, and match results |
| Support staff opens a case | Permissions and audit match the case |
| Provider completes processing | Know where data remains and how it is used |
| Outcome is sent to application | Scope, source, subject, and freshness are verified |
| Session is canceled or expires | Temporary data is not left behind indefinitely |
| Data reuse is proposed | Review before copying or distributing |
| Restoring data from backup | Current limits and lifecycles continue to apply |
| Inspecting logs and telemetry | No credentials, photos, or redundant profiles appear |

Protecting privacy in identity proofing starts with verifying only what is truly needed and ends with controlling what data remains after the decision. A trustworthy, properly scoped result bound to the right account is usually more useful to IAM than broadly distributing all evidence used to produce it.
