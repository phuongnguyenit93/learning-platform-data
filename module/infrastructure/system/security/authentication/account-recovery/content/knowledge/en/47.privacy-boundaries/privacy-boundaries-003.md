# Recovery evidence privacy — Protecting the privacy of recovery evidence

## 1. Recovery evidence creates a sensitive data boundary

When a user loses their password, MFA, passkey, or authentication device, the system needs evidence to decide whether to restore control of the account. Evidence can be the verification result of a registered method, a recovery code, security history, or documents provided in a separate verification workflow.

**Recovery evidence privacy** is limiting how this data is collected, used, accessed, shared, and retained for the purpose of account recovery.

A recovery flow can defend well against account takeover yet still leak information if:

- Support staff receive photos of ID documents via email and forward them to multiple people.
- Tokens or recovery codes appear in logs.
- An attachment link allows downloading documents without checking the accessor.
- Documents are retained indefinitely after the case has closed.
- Data collected solely for recovery is routed into behavioral analytics or other purposes.

The goal is to obtain evidence sufficient for a safe decision while minimizing sensitive data passing through and persisting in the system. You should not collect as much as possible just because a user needs to regain access to their account.

## 2. Distinguishing evidence, secrets, and verification results

These three concepts are often conflated:

| Data type | Example | Purpose-based handling |
| --- | --- | --- |
| Secret used to prove control | Recovery code, recovery token | Accept only via dedicated flows, verify, and manage secret lifecycle |
| Data or documents serving as evidence | Identity documents in a specific verification flow | Restrict content, readers, copies, and retention period |
| Verification result | Which eligible method was verified, when, and for which transaction | Store minimal results needed for decisions and traceability |

### 2.1. Do not turn secrets into support documents

Users may need to enter a recovery code into a dedicated interface for server verification. That does not mean they should send the code in a support chat, screenshot, or attachment.

Similarly:

- Passkeys are used through a proof-of-possession mechanism; the application does not need users to export or send private keys.
- An MFA challenge should be handled in its dedicated flow, rather than an agent asking the user to read the code aloud and writing it into notes.
- A recovery token is not an ordinary identifier to copy into an incident report.

In design, distinguish where the server is allowed to process secrets from where humans are allowed to view evidence. Those two permissions do not automatically go together.

### 2.2. Prefer sufficient results over full copies

If the decision only needs to know "the requester completed a challenge using a method registered before the incident", it is usually unnecessary to put the full exchange content or challenge secret into the review record.

A scoped result might include:

```text
recoveryCaseRef: case-123
evidenceKind: PREEXISTING_AUTHENTICATOR
verificationState: VERIFIED
verifiedAt: server timestamp
validUntil: result validity expiration
allowedPurpose: REPLACE_LOST_MFA
verificationRef: internal reference
```

This is an illustrative description, not a mandatory schema. The result is still sensitive data: it can reveal security configuration and the account's recoverability.

A `VERIFIED` flag is also insufficient without context. The result must be bound to the subject, purpose, expiration, and the evidence actually verified, avoiding reuse for another operation.

## 3. Minimal collection per recovery branch

### 3.1. Start from the decision that needs to be made

Before adding a field to a form, answer:

1. What does that field prove?
2. Is that needed for the requested action?
3. Can less sensitive evidence be used that still provides sufficient verification strength?
4. Who needs to read the data, and for how long?
5. If that field is not collected, which security decision cannot be made?

For example, when a user still has an eligible passkey to verify per policy, requiring a photo ID just because an upload workflow exists can create unnecessary sensitive data.

Conversely, data minimization does not mean skipping mandatory evidence or lowering verification assurance. The goal is to eliminate data that does not aid the decision while keeping sufficient security grounds.

### 3.2. Do not turn every method into a default requirement

A single form asking for email, phone number, home address, date of birth, ID document photo, and facial photo for every scenario may collect more than actually needed.

Design by branch:

- Eligible registered method available: verify via that method.
- Eligible recovery code available: use the dedicated code flow.
- No suitable method remaining: route to another designed verification workflow.
- Insufficient evidence: hold or reject the transaction per policy, rather than repeatedly asking the user to send arbitrary extra information.

A document containing a name and photo does not automatically prove account ownership. Collecting sensitive documents is only valuable when the workflow can explain how it supports verification and its limitations.

### 3.3. Clearly guide what is needed and what is not

If a branch genuinely requires documents, the interface should explain the purpose, required content, who may process it, and the expected lifecycle.

Allow redacting unnecessary parts when doing so does not invalidate verification. Do not instruct users to mask a field that the verifier silently requires reading, forcing users to resubmit multiple copies.

Photos can contain incidental data: other documents in the background, family member information, or unrelated metadata. Such data needs to be restricted by purpose. If a redacted derivative must be created, the original and derived copies need clear access rights, linkage, and expiration.

## 4. Partitioning data by role and access capability

Not everyone working on a recovery case needs to view the same amount of data.

| Component or role | Data that may be needed | Limits to reflect in design |
| --- | --- | --- |
| Automated verifier | Data needed for the designated challenge or check | Do not spread raw data to logs and analytics tools |
| Frontline support agent | Case status, next step, sufficient outcome | Not permitted by default to download original documents |
| Specialized verifier | Portion of evidence needed to handle assigned case | Scoped per case and task, time-limited |
| Risk decision engine | Required attributes or verification results | Do not receive entire files when only a few attributes are needed |
| Infrastructure operator | Metrics, error codes, service health | Do not use operational privileges as permission to read all evidence |
| External processor | Data portion needed for defined task | Do not self-expand purpose or receive entire cases |

### 4.1. Authorization must be enforced on the server

Hiding a download button in the UI does not protect a file if the endpoint still allows access using a guessable ID or one taken from another case.

Each evidence read needs to check relevant conditions, such as:

- The accessing user or service is authenticated.
- They belong to the right organization or account scope.
- They hold an active assignment for the corresponding case.
- They are authorized to read that specific evidence kind.
- The case and access permission are still valid.
- The file has not been deleted, revoked, or transitioned to an unservable state.

An unpredictable case ID is a layer to reduce enumeration, not a replacement for authorization checks.

### 4.2. Permission to initiate recovery is not permission to read the case

Someone who knows an account's email may be allowed to start a "forgot password" flow. They do not thereby gain the right to download previously submitted evidence, view backup emails, or know which authentication methods the account has.

Even a valid recovery token should only have its granted scope. A token permitting one step does not automatically grant permission to export the entire verification case.

This is especially important when a case contains data submitted by someone else during a suspicious attempt. The system needs to determine viewing permissions by purpose and relevant subject, avoiding assuming all data attached to an account ID can be exposed to any recovery session of that account.

## 5. Designing the evidence pathway

A pathway can be organized as follows:

```mermaid
flowchart TD
    A[Dedicated recovery interface] --> B[Intake gateway with authorization and limits]
    B --> C[Access-restricted evidence store]
    C --> D[Verifier or case assignee]
    D --> E[Scoped verification result]
    E --> F[Recovery decision engine]
    F --> G[Minimal decision log]
    C --> H[Retention expiration and deletion processing]
```

The diagram does not require every system to be split into separate services. The core point is that raw documents, verification results, and logs have different usage permissions.

### 5.1. Intake through a dedicated channel

An evidence upload flow needs to restrict file types, sizes, and counts; handle untrusted content with appropriate mechanisms; and prevent files from being served as executable content.

User-supplied filenames can contain personal data. Do not use that name as a public key or log it verbatim in all logs. Use an internal object identifier and keep the display name where corresponding access rights exist.

Transport security is a necessary condition, yet data can still be copied in downstream layers: gateways, error trackers, file scanning services, or support inboxes.

### 5.2. Controlling read access at storage and application layers

The evidence store should have its own access boundary, restricting which services can read and separating it from public content.

If time-limited download links are used, understand that anyone holding the link may have access according to the capability the link carries. Limit audience, duration, actions, and how links are issued; avoid placing them into logs, forwarded emails, or support notes.

Link expiration does not substitute for file retention expiration. An expired link also cannot revoke a copy that has already been downloaded.

### 5.3. Preventing data from spilling into observability systems

Clearly design which data is recorded at each layer:

- Do not write request bodies containing recovery codes or documents into general logs.
- Do not send sensitive form content to analytics or session replay mechanisms.
- Do not attach tokens, privileged download URLs, or document excerpts to error messages.
- Do not put evidence records onto dashboards where operators only need counts and statuses.
- Do not use real files in examples, documentation screenshots, or development data.

Filtering in the application is not enough if an intermediate layer still stores the full request. Data boundaries must be understood end-to-end across the path, even when a tool is only added for debugging.

## 6. Example: verifying total device loss without spreading the case

Suppose Ha lost the phone with MFA and has no other eligible method left. Product policy has a manual verification branch requiring a specific document.

### 6.1. Collection that causes excess

An agent asks Ha to send multiple photos via email, paste the recovery token into the message body, and answer unrelated questions. The email is forwarded to an engineering team, and the files are attached to a bug tracker.

Although the account is eventually recovered by the rightful owner, the process created multiple copies and multiple readers. Closing the ticket does not identify all places where the data still exists.

### 6.2. Purpose-aligned organization

A process with clear boundaries can:

1. Create a recovery case on the server with a defined purpose and expiration.
2. Guide Ha to provide only the necessary portion of the document via a dedicated interface.
3. Store the document in the evidence store with case-scoped permissions.
4. Allow only the assigned verifier to view the required portion.
5. Record a time-limited verification result and brief rationale.
6. Show support staff the result and next step instead of the original document.
7. Execute the decision within the exact scope, then apply separate retention lifecycles per data type.

Having a document does not automatically make verification succeed. If evidence is insufficient, the workflow still needs to hold or reject per policy. Privacy protection and verifying the rightful account owner must be preserved together.

## 7. Separating evidence usability expiration from data retention expiration

A document still being stored does not mean it is fresh enough to allow recovery. Conversely, an expired verification result does not automatically make all copies of the document disappear.

At least three milestones should be distinguished:

- **Transaction expiration:** until when the requester can continue the flow.
- **Verification validity expiration:** for which decision and until when the result can be used.
- **Data retention expiration:** until when each data copy is kept and for what purpose.

Example metadata description:

```text
artifactRef: evidence-789
caseRef: case-123
purpose: LOST_AUTHENTICATOR_REVIEW
receivedAt: intake timestamp
retentionPolicyRef: evidence-retention-v3
deleteAfter: timestamp determined by applicable policy
verificationResultRef: verification-456
accessState: RESTRICTED
```

A retention policy version helps explain why data is kept and which process manages it. Do not leave `deleteAfter` empty by default for all evidence simply because deletion mechanisms have not been built yet.

### 7.1. Different data groups can have different lifecycles

| Data group | Purpose that may require retention | What needs limiting |
| --- | --- | --- |
| Raw files | Completing verification or handling specific disputes | Do not default to the same retention period as logs |
| Extracted data | Providing attributes needed for verification | Do not keep full OCR text if only part is used |
| Verification results | Supporting decisions and explaining cases | Bind purpose, expiration, and version |
| Processing notes | Recording the verifier's rationale | Avoid copying documents and unnecessary details |
| Access logs | Tracing who read or acted | Do not turn into copies of evidence content |
| Temporary or preview copies | Serving processing in a single step | Have separate expiration and cleanup mechanisms |

Keeping a log that evidence was checked does not necessarily require keeping the original photo. The decision to retain each group needs a specific reason and corresponding duration.

### 7.2. Failed or canceled cases also need an end point

An incomplete flow can leave uploaded documents, temporary scans, or agent notes behind. Retention lifecycles should not run only for successful cases.

If data must be retained to handle an identified incident, there must be a scope, owner, read permissions, and review date. Do not use the label "anti-fraud" as a reason to keep all data indefinitely.

## 8. Data deletion must consider derivatives and copies

Deleting a database row does not necessarily delete the evidence.

A document may have generated:

- Original storage objects and previous versions.
- Previews, thumbnails, or transcoded versions.
- OCR text and extracted data.
- Temporary files from scanning or processing steps.
- Copies in support tools or external systems.
- Cached or backed-up content.

Sufficient linkage is needed to identify objects belonging to the same piece of evidence and apply the corresponding lifecycle. Revoking serving access, deleting active copies, and expiring backups are distinct operations.

### 8.1. Remove access capability before considering a case cleaned up

When evidence expires for serving, the application needs to stop issuing new read permissions. If issued links are used, account for the possibility that they remain valid until expiration or until the storage mechanism enforces revocation.

If immediate revocation is required whenever permissions change, a server-proxied read path that checks permissions at access time may be more suitable than issuing standalone bearer links. Architectural choices need to reflect actual revocation requirements.

A copy already downloaded by a reader cannot be revoked simply by changing case status. Therefore, restricting who can download and limiting exports are important upfront controls.

### 8.2. Restoring from backups should not resurface expired data

Backups have their own lifecycle and are usually not modified like active data. Design needs to specify how to restrict access, expiration terms, and how to handle deleted data if a restore is required.

A restore should not accidentally bring expired evidence back into support interfaces or re-issue download links. Deletion states and retention policies must be incorporated into appropriate restore procedures.

## 9. Sharing and reuse require purpose boundaries

### 9.1. Escalating a case does not mean transferring the whole file

When a verifier needs a second opinion, it may only be necessary to transfer:

- The kind of evidence viewed.
- Relevant check results.
- Inconclusive points.
- Case reference so an authorized person can access just the needed portion.

Re-attaching the entire document into a new chat thread creates another copy and a separate data lifecycle. Sharing scope should be decided by task, not merely because the recipient also works in the same organization.

### 9.2. Connecting external processors strictly for assigned tasks

If external OCR, content scanning, or verification services are used, define the data truly required to be sent, results to be received, access rights, and lifecycle at the recipient.

A new support tool or analytics service does not automatically gain the right to receive recovery documents just because it is connected to the system. Reusing evidence for training, product analytics, or another purpose must be treated as a separate data processing decision, rather than a default consequence of uploading a file.

Technical error records can also contain data: screenshots, sample payloads, and transcripts need minimization before being sent to other tools.

### 9.3. Masking and identifier substitution do not mean anonymization

A record replacing email with account ID can still be linked back to the user if the system retains a mapping table or multiple identifying attributes.

Directly hashing an email does not guarantee non-identifiability either: the value domain may be guessable, and records with the same value can be linked together.

If an identifier is needed for internal correlation, a random code or keyed identifier encryption mechanism appropriate to the architecture can be used. However, that data still requires access control and purpose limits; it should not be called anonymous data simply because real names are no longer displayed.

Similarly, a file hash can help verify integrity or detect duplicates. It does not replace protecting the content and does not remove the sensitivity of the case.

## 10. Example of checking evidence read permissions

The pseudocode below expresses the read permission boundary, not a full implementation:

```text
readRecoveryEvidence(principal, caseRef, artifactRef):
    require principal is authenticated

    case = loadCaseMetadata(caseRef)
    artifact = loadArtifactMetadata(artifactRef)

    require artifact.caseRef == case.ref
    require principal belongs to the allowed organization or scope
    require principal has an active assignment for this case
    require assignment allows reading this evidence kind
    require artifact is available under its access and retention policy

    recordAccessDecision(
        principalRef,
        caseRef,
        artifactRef,
        action = READ,
        outcome = ALLOWED
    )

    return deliverThroughControlledPath(artifact)
```

In a real design, situations such as permissions being revoked between check and read, storage errors, or closed cases also need handling. What must be preserved is that content is only served when read conditions hold at a meaningful boundary.

Other limitations:

- Do not trust `caseRef` or `organizationId` from the client to determine permissions without server-side verification.
- Do not grant permission to download all files simply because someone can view case metadata.
- Denial responses should not disclose the content or existence of an out-of-scope case.
- Record denied accesses when traceability is needed, without copying secrets or file contents into logs.
- Automated services also need scoped identities and permissions; do not apply checks only to humans.

Permission to read evidence and permission to approve recovery are two different capabilities. Depending on sensitivity, the system can separate duties so one person cannot by default both download all data and decide all changes.

## 11. Verification results also need usage limits

Even a minimized result can be misused.

For example, a verification result allowing MFA replacement in case A should not be copied into case B to change an email, or reused after account state has changed.

The decision engine needs to verify:

- The result belongs to the right account and transaction.
- The evidence kind matches the requested operation.
- The result source is trusted and not self-asserted by the client.
- The result is still within its validity window.
- There are no invalidating events, such as evidence revocation.
- The action scope has not expanded beyond the granted decision.

Do not pass raw data into decisions just "in case it is needed". If an internal reference and a scoped result are sufficient, copying documents only increases the places requiring protection.

Internal verification method details should also not be returned to an unverified party. The UI can guide the next step without revealing prior account documents, authentication configuration, or how to pass a check condition.

## 12. Logs and processing accountability

A case may need to explain who viewed evidence and why a decision was made. This does not require writing the entire evidence into logs.

A minimal access log might include:

```text
actorRef
serviceOrRole
caseRef
artifactRef
action
outcome
timestamp
assignmentOrPurposeRef
```

Verification notes should focus on relevant grounds, outcomes, and uncertainties. Avoid copying full document numbers, addresses, or personal life descriptions into free-form notes.

Distinguish between:

- Event "read a document".
- Event "verified a condition".
- Decision "permitted method replacement".
- Event "executed change".

Merging them into a single "approved" label loses semantics and easily leads to reusing permissions for the wrong purpose.

Operational metrics like pending cases, processing latency, and expired file counts can be aggregated without displaying personal evidence on dashboards. When aggregated data has groups that are too small or remains linkable to specific accounts, appropriate access controls still need consideration.

## 13. Common design mistakes

| Mistake | Consequence | Appropriate design direction |
| --- | --- | --- |
| Requiring everyone to submit a full document packet | Over-collection and creation of excessive sensitive data | Select evidence by branch and decision |
| Agents receiving OTPs or recovery codes in chat | Secrets are stored and known by more people | Use dedicated verification flows |
| Everyone handling tickets can download original files | Evidence viewing rights exceed task scope | Authorize by case, role, and data type |
| Recovery tokens also open the entire case | Single-step execution permission expands into data read access | Separate action scope and access rights |
| Encrypting storage only while letting apps read unrestricted | Encryption does not stop misuse through legitimate permissions | Control permissions, purpose, and serving paths |
| Saving entire requests to debug errors | Evidence and secrets spread to observability systems | Limit logged fields and exclude sensitive content |
| Closing cases without managing derivatives | Documents remain in OCR, previews, and temp files | Track lifecycles per object |
| Treating expired download links as deleted files | Confusing access validity with data retention | Manage the two lifecycles separately |
| Calling data with swapped account ID anonymous | Underestimating re-identifiability | Continue authorization and purpose limits |
| Reusing verification results for all actions | One piece of evidence grants rights beyond initial purpose | Bind account, transaction, expiration, and scope |

## 14. Key takeaways

Recovery evidence is often collected when users are in a vulnerable access situation. Systems must avoid turning the need to regain an account into a reason to over-collect or spread information.

Good design starts from the decision to be made, uses strong yet minimal evidence, separates raw documents from verification results, and grants read access strictly by task. Each piece of data needs a clear purpose and lifecycle; each result needs a usage scope. Thereby, restoring account control does not simultaneously create an uncontrollable repository of sensitive evidence.
