# Evidence Validation: Checking the Validity of Identity Evidence

## 1. Submitted Evidence Is Not Yet Trustworthy Evidence

In an identity verification workflow, a person may provide a document photo, an electronic certificate, an organizational attestation, or data retrieved from another source. The system should not implicitly trust such data merely because it contains a full name, a photo, and an ID number.

**Evidence validation** is the process of evaluating whether identity evidence satisfies the acceptance policy: whether the evidence has a trustworthy issuing source, appropriate authenticity indicators, has not been altered outside permitted workflows, remains valid in the usage context, and contains information that can be verified to the required extent.

For example, a document photo showing the name "Nguyễn An" may be crisp yet altered. A genuine document may have passed the validity window allowed by policy. An accurate record might also belong to someone else. These three cases require different checks.

In an IAM platform, validation helps produce trustworthy inputs for binding an identity to an account. This result can subsequently serve account provisioning, identity federation, or access recovery. It does not by itself grant RBAC/ABAC permissions, replace MFA, or prove that the person submitting the evidence is the subject of the evidence.

After this lesson, learners should be able to:

- Distinguish validation from locating an identity record, verifying the submitter, and sign-in authentication.
- Identify trusted sources and the scope that each piece of evidence can prove.
- Design verification flows with clear outcomes, even when data is insufficient.
- Record decision trails without spreading documents and sensitive information.
- Transfer validation results to subsequent IAM steps in a controlled manner.

## 2. Where Does Validation Sit in Identity Proofing?

An identity proofing workflow can be separated into the following responsibilities. Systems may arrange or combine operations differently, but conceptual boundaries should remain clear.

| Responsibility | Primary Question | Example |
|---|---|---|
| Evidence collection | Which documents and attributes have been received? | Receiving a document photo through a protected upload channel |
| Identity resolution | Can the claimed identity be distinguished from other identities within the required scope? | Locating the corresponding record; checking for potential duplicates or identity mix-ups |
| Evidence validation | Are the evidence and related information valid under policy? | Checking issuing source, integrity, status, and cross-checking attributes |
| Identity verification | Does the person participating in the workflow bind to the checked identity? | Performing a subject verification method suited to policy |
| Enrollment and binding | Which account and authentication method is the accepted identity bound to? | Creating a controlled link between the identity record, account, and authentication factor |
| Authentication | Does the current access attempt prove control over the authentication method? | Authenticating with a passkey or system-accepted method |
| Authorization | Which actions is the subject allowed to perform? | Allowing access only to records within assigned job scope |

Two consequences to remember:

1. **Valid evidence does not mean the submitter is the valid subject.** A genuine document can still be used by someone else.
2. **Successful account authentication does not automatically prove real-world identity was verified.** A user controlling an account does not mean all information they declared in the profile is accurate.

Therefore, a `VALIDATION_PASSED` status should mean "eligible to proceed to the next step per policy", not "entire identity proofing completed".

## 3. Which Properties of Evidence Should Be Checked?

### 3.1. Issuing Source and Authority

The system needs to know who issued the evidence, through what mechanism, and whether that party has authority to attest to the attributes being requested.

For example, the HR department may be the organization-trusted source to confirm an employee's employment status. That does not automatically make that department an authoritative source for confirming all personal attributes outside its management scope.

An authoritative source is also useful only when the system actually reaches the right source. Logos, domain names displayed on an image, or links self-supplied by the submitter are insufficient to establish trust.

### 3.2. Authenticity of Evidence

This is the question of whether the evidence was genuinely issued via the mechanism it claims. Depending on the evidence type, checking may rely on document features, issuance data, digital signatures, or responses from a source determined to be trustworthy.

The same checking method cannot be applied to every document type. A document photograph does not provide the full checking capabilities that directly reading electronic evidence can provide; a document bearing a visible stamp or signature also does not necessarily carry a verifiable digital signature.

### 3.3. Integrity

Has the content been edited, replaced, or spliced in a way that falsifies information? For digitally signed electronic evidence, verify the signature over the exact data being used. For document photos, anomaly checks can be performed while keeping in mind the method's limitations.

Storing a hash value helps detect alterations to the recorded byte set. That hash value does not prove the original document is genuine or was issued by the proper authority.

### 3.4. Accuracy and Consistency of Attributes

Required information must be cross-checked within the scope permitted by sources: name, date of birth, document type, issue date, or other attributes genuinely required by policy.

Internal consistency is a useful signal but insufficient. A forged document can contain completely matching fields. Similarly, an identifier string passing format validation or a check-digit algorithm proves only that the string meets the corresponding structural rules.

### 3.5. Status and Applicability Window

Evidence may be expired, revoked, superseded, or no longer accurately attest to a mutable attribute. Policy must define handling for each type and usage purpose.

For instance, an employment attestation from several months ago is not enough to infer on its own that the person is still an employee today. An expired document may or may not hold supporting value depending on policy; one universal rule should not be applied to all evidence and all purposes.

Validation results must be tied to the check timestamp. "Valid at check time" does not mean "valid forever".

### 3.6. Suitability for Assurance Requirements

Evidence can be authentic yet still insufficient for the workflow being executed. Confirming control of a mailbox may suffice to verify a contact channel; it does not automatically prove legal name, date of birth, or employment relationship.

Higher assurance levels may require different evidence types, different validation sources, or additional controls. Submitting multiple weak documents does not automatically form a strong evidence set, especially when they copy data from the same original source.

## 4. Acceptance Policy Must Exist Before Receiving Applications

If documents are simply fed into a service to receive a "confidence score", the organization struggles to explain why an application was accepted or rejected. Before deployment, a policy must be defined for each request type.

| Policy Element | Question to Answer |
|---|---|
| Purpose | Which identity or attributes need to be proven, and for what? |
| Evidence types | Which types are accepted, from which issuing sources, under which conditions? |
| Mandatory checks | To what extent must authenticity, source cross-check, status, or signatures be verified? |
| Freshness | How old are evidence and status data allowed to be? |
| Attribute cross-check | Which fields must match, which allow variants, when is manual review required? |
| Inconclusive results | When image quality is poor, sources fail, or data conflicts, where does the application go? |
| Data | Which fields are collected, who may view them, how long are they kept, and how are they deleted? |
| Exceptions | Who may decide, what basis is required, and what must be recorded? |

Examples of proof scope:

| Evidence or Source | What Can It Support When Properly Checked? | What Should Not Be Automatically Inferred? |
|---|---|---|
| Identity document of an accepted type | Attributes that the document type and issuing source attest to | That the person uploading the image is definitely the person on the document |
| Digitally signed electronic evidence | Content attested by the trusted signer within signature and policy scope | That any data outside the signed portion is trustworthy |
| Organization-managed HR source | Employee ID, department, and employment status within source scope | That the person operating the session is definitely the employee in the record |
| Email or phone control check | Ability to receive a challenge on that channel at check time | That the channel automatically proves full real-world identity |
| Accepted utility bill or address confirmation | A relationship to an address per evidence type and policy | That everyone sharing that address is the same identity |

Policy must consider both fraud risk and legitimate user accessibility. People lacking a specific document type or unable to use automated channels need a controlled alternative, not a path that bypasses all requirements.

## 5. Validation Flow from Input to Decision

```mermaid
flowchart TD
    A[Receive evidence via protected channel] --> B[Check file safety and input quality]
    B --> C{Sufficient data to process?}
    C -- No --> D[Request supplement or route for handling]
    C -- Yes --> E[Classify evidence and select policy]
    E --> F[Check source, authenticity, and integrity]
    F --> G[Check attributes, status, and timestamp]
    G --> H{Are mandatory checks conclusive?}
    H -- Not yet --> I[INCONCLUSIVE: await source or review]
    H -- Yes --> J{Meets policy?}
    J -- No --> K[FAILED: record reason and next steps]
    J -- Yes --> L[PASSED: proceed to subject verification]
```

### Step 1: Secure Intake

Each submission must be linked to the right verification request, pending account, and transaction session. This linkage avoids mixing documents between two applications, though by itself it does not prove the submitter is the subject of the document.

Uploaded files must be treated as untrusted data: restrict file types, size, count, processing complexity, and access permissions. Processing should run in a properly isolated environment so parsers cannot execute content or access unintended external resources.

Do not place direct download paths into public logs or expose document photos via freely shareable URLs. Data transferred between components must be protected, and services should hold only the permissions needed to perform their job.

### Step 2: Quality Check and Classification

Blurry, cropped, glared, or truncated images may be insufficient for running checks. In such cases, the appropriate outcome is usually requesting a recapture or switching channels, rather than concluding the document is forged.

Misclassifying a document can also cause the checker to apply the wrong template, wrong date rule, or wrong identifier field. Cases where the document type cannot be determined must be detected instead of forcing every input into the nearest template.

### Step 3: Attribute Extraction

OCR converts images into text; it does not confirm that text is genuine. Extraction results should preserve the provenance of each field, appropriate certainty levels, and the ability to review when machine reading errs.

If the imaging system rotated, cropped, or boosted contrast to read it, distinguish the received original from derived versions. When evidence retention is required, it must be clear which version the decision was made on, under the chosen data policy.

### Step 4: Check Using Appropriate Methods

Run the checks defined for the evidence type: issuing source, authenticity markers, signatures, trusted source cross-checking, status, or field consistency. Do not treat one favorable check as sufficient to skip other mandatory checks.

### Step 5: Conclude and Record

The result must specify what was checked, what could not be checked, under which policy version, and at what timestamp. Only then can the application proceed to subject verification or appropriate exception handling.

## 6. Checking Document Photos and Copies

For photographed or scanned physical documents, the system can inspect layout, field formats, image quality, and signs of alteration. Some deployments use automated tools or trained staff to inspect additional features suited to the document type.

Three clear boundaries must be kept:

- A photograph does not permit inspecting every property of the physical original.
- Detecting no signs of alteration does not mean the document's authenticity is proven.
- Anomaly indicators do not automatically prove the submitter intends fraud; causes may be capture quality, a copy, or the extraction engine.

For example, a date of birth mismatch could come from OCR misreading a character, user input error, a document belonging to someone else, or an altered document. The handling flow must distinguish recapture needs, clarification requests, and cases requiring evidence rejection.

### QR Codes, Barcodes, and Chips Are Not Automatic Guarantees

Decoding a QR code or barcode only proves the decoder read content conforming to a format. If the data carries a signature or needs source cross-checking, the corresponding verification step must still run.

Do not automatically open every URL read from a document and treat the destination page as an authoritative source. If a workflow must access a service from document content, trust anchors, service authentication, and network access boundaries for the processing component must be predefined.

Similarly, reading data from a chip is not enough to conclude the whole process passed requirements. You must know what the data or chip authentication mechanism actually proves; binding the participant to that identity remains a separate responsibility.

## 7. Checking Electronic Evidence and Digital Signatures

Electronic evidence may carry structured data, digital signatures, or attestations from an issuing party. Its advantage is allowing technical verification of integrity and attesting source, but only when the trust chain is designed correctly.

Questions to answer include:

1. **Correct format and evidence type?** The processor should accept only formats and algorithms configured for this purpose.
2. **Which data does the signature cover?** Decisions must rely on verified content; do not use a separate display portion that could be substituted.
3. **Is the signer in the trusted source set?** A signature verifying against an arbitrary key does not prove the signer has authority.
4. **Is the key or certificate suited for signing that data type?** Must be checked per the trust model and applicable policy.
5. **How are timestamps and status evaluated?** Distinguish signing time, check time, certificate status, and the status of the evidence itself.
6. **Is the evidence intended for the right context?** When the protocol includes audience, nonce, expiration, or request binding, verify them to avoid accepting results for the wrong party or wrong transaction.

For certificate-based systems, handling of validity windows, timestamps, and revocation info depends on the signature verification policy. A simple date comparison should not be applied uniformly to all historical signature types. Likewise, a valid document signature does not mean the business status inside the document remains true today.

For example, a validly signed digital attestation may prove the organization confirmed an employment relationship at issuance time. If the current operation needs to know whether the person is still employed, the system may need a fresher status source.

An intermediary provider can perform these checks for the organization. Nevertheless, the organization must still understand which results the provider checked, which were merely extracted, and the reasons for rejection or inconclusive outcomes.

## 8. Cross-Checking Sources and Handling Attribute Mismatches

### 8.1. Trusted Sources Need Clear Scope and Provenance

When cross-checking an attribute, determine where the source is confirming that attribute from. A data aggregator service does not automatically become an original issuing source. Two services may pull data from the same source, so identical results are not necessarily two independent confirmations.

Do not use public data, purchased data, or breached data as a default substitute for accepted evidence. Someone knowing another person's address or ID number does not prove they are that person.

Source connections must be authenticated and used within permitted scope. The system needs to know which request a response belongs to and when it was retrieved, rather than trusting a screenshot of a response or a client-sent `verified=true` string.

### 8.2. Name and Date Cross-Checking Needs Explicit Rules

Common legitimate discrepancies include:

- Different name component ordering across systems.
- Accented names versus unaccented transliterations.
- Differences in whitespace, Unicode characters, or abbreviations.
- Name changes not yet updated in one source.
- Dates in day/month versus month/day order.

Data can be normalized for comparison, while keeping source values and the rules applied. Stripping diacritics or fuzzy matching can increase candidate matches, yet can also make two different people look identical. "Similar-looking name" should not be treated as a conclusion that identities match.

Date values must be parsed per known formats; ambiguous cases should ask for clarification. Missing fields must not be silently turned into default values and treated as matches.

### 8.3. Record Not Found Does Not Mean Forged Document

A source may be out of date, cover only a subset of subjects, return an error, or use different search rules. Outcomes must be separated:

| Cross-Check Result | Conclusion That Can Be Drawn | Illustrative Handling |
|---|---|---|
| Match per rules and source still valid | Corresponding attribute check passed | Continue remaining mandatory checks |
| Source confirms unacceptable status | Evidence does not meet defined status conditions | Reject evidence or request alternative evidence per policy |
| Not found | Record not matched yet; need to understand source coverage | Clarify input, use another suitable source, or review manually |
| Source unavailable | Check not finished | Wait, bounded retry, or route to controlled workflow |
| Attribute conflict | Discrepancy requiring root-cause check | Check extraction errors, request supplement, or route to reviewer |

Do not retry sources indefinitely or generate floods of duplicate requests. Retry limits, latency tracking, and protection against a repeatedly reloaded session producing inconsistent decisions are required.

## 9. Result Models and Decision Trails

A minimal model can have three outcomes for validation:

- **PASSED:** every mandatory check for this evidence passed under the chosen policy.
- **FAILED:** concluded that the evidence fails at least one mandatory condition.
- **INCONCLUSIVE:** a mandatory check remains undetermined, such as an unavailable source or insufficient image quality.

These are illustrative state names. Implementations may add states for in-progress, awaiting supplement, or awaiting review, but must not collapse "not yet checked" into "passed".

Do not turn a document's `FAILED` into a label saying "this person is committing fraud" without corresponding grounds. Systems must distinguish rejecting evidence, rejecting an application, suspending an account, and confirming a fraud event.

Simplified result example using dummy IDs for illustration:

```json
{
  "proofing_request_ref": "request-demo-004",
  "evidence_ref": "evidence-demo-A",
  "policy_version": "evidence-policy-example-v1",
  "validation": {
    "result": "INCONCLUSIVE",
    "checks": {
      "capture_quality": "PASSED",
      "issuer_source": "PASSED",
      "current_status": "UNAVAILABLE"
    },
    "reason_codes": ["REQUIRED_STATUS_CHECK_UNAVAILABLE"]
  },
  "holder_verification": "NOT_STARTED",
  "next_action": "RETRY_OR_REVIEW"
}
```

Real operational records need to add timestamps, check sources, and transaction references per system requirements. This data must bind to the exact evidence version and exact application. There is no need to copy full document images or every personal attribute into every decision record.

The pseudocode below illustrates result aggregation, not a forgery detection algorithm:

```text
validate_evidence(request, evidence, policy):
    if not policy.accepts_type_and_issuer(evidence):
        return FAILED("EVIDENCE_OUTSIDE_POLICY")

    if not safe_to_process(evidence):
        return FAILED("UNACCEPTABLE_INPUT")

    if not sufficient_capture_quality(evidence):
        return INCONCLUSIVE("RECAPTURE_REQUIRED")

    results = perform_required_checks(request, evidence, policy)

    if results.has_confirmed_mandatory_failure:
        return FAILED(results.reason_codes)

    if results.has_missing_or_uncertain_mandatory_check:
        return INCONCLUSIVE(results.reason_codes)

    return PASSED(
        evidence_ref=evidence.reference,
        request_ref=request.reference,
        policy_version=policy.version
    )
```

In real implementations, input safety checks must run before any potentially risky parsing step. Identifying the initial type or issuing source is also merely classification from untrusted input until checked by an appropriate method.

If using scores from models or providers, define their meaning, thresholds, and handling for uncertainty zones. A score of 0.9 does not automatically mean "90% certainty the identity is real". A high overall score must also never override a confirmed revocation result or an invalid signature on a mandatory check.

## 10. End-to-End Example: Provisioning an Account for a Partner

Suppose a company provisions project portal access accounts for partner personnel. Policy requires appropriate personal identity verification and confirmation that the person still belongs to the partner at account provisioning time. Access is granted only after completing both subject verification and business approval.

The registrant is Nguyễn An. All names and IDs in this scenario are illustrative only, not real records.

### Stage 1: Receive Evidence

An submits identity evidence of a type accepted by the company. The system creates a verification request, stores the evidence reference in a restricted-access zone, and runs file safety checks.

The first photo has glare over the field needing cross-checking. The system returns a recapture request without flagging An as fraudulent. The replacement photo is stored as a separate version to avoid confusing old decisions with new documents.

### Stage 2: Check Validity

The system checks evidence type, issuing source, and required attributes using prescribed methods. The name extracted from the photo is missing a diacritic due to OCR; the processor preserves source data, records the discrepancy, and applies defined comparison rules instead of silently altering the name.

If a mandatory check remains inconclusive, the application stays in a pending state. A clear photo and similar name must not be treated as enough to skip this step.

### Stage 3: Confirm Organizational Attributes

The HR management source agreed upon by the partner and company confirms An is currently assigned to the project. This is evidence of the work relationship within that source's scope; it does not replace checking personal identity evidence.

An email from an arbitrary address saying "An is our employee" is not automatically treated as valid confirmation. If policy accepts manual confirmation, the confirmer and confirmation channel must be verified per defined procedures.

### Stage 4: Verify Subject and Bind Account

After validation passes, the system executes the method verifying An is the subject corresponding to the checked identity. Only when the entire process passes and business approval completes does the system bind the identity to the account, register authentication methods, and grant permissions for the exact project.

MFA protects subsequent logins. RBAC/ABAC restricts data by job duties. Validation does not grant the account permission to view all company projects.

### Stage 5: Monitor Lifecycle

When An's assignment ends, the company must revoke project permissions based on the work relationship lifecycle. One must not assume that because personal identity evidence remains valid, project permissions should continue existing.

If a confirmation source is later discovered compromised, the organization needs to identify which applications relied on that source, re-evaluate impact, and handle account links or permissions per policy. Source trails help bound the exact scope needing review.

## 11. Integrating with SSO, Recovery, and Workload Identities

### 11.1. SSO Transfers Results Under a Trust Relationship

Signing in via SSO does not automatically indicate how far the IdP performed identity proofing. Applications need clear agreements on which attributes are provided, which sources were checked, what results mean, and when checks occurred.

A signed claim is trustworthy only within the scope of an accepted issuer and agreed semantics, after the response is validated per protocol. An `email_verified` claim or login authentication method info should not be extrapolated to "full document validation completed".

Document photos, full ID numbers, or entire dossiers should not be placed into tokens sent to many applications. If an application only needs to know a condition was met, transmit minimal appropriate result info with audience and usage restrictions.

### 11.2. Account Recovery Must Protect Established Links

Someone holding a document photo or knowing some attributes of the account owner is not necessarily the account owner. Recovery flows should not rely solely on easily known or copied data to restore control.

If identity re-verification is needed, perform both validation and the step binding the requester to the identity, alongside appropriate recovery risk controls. Changing email addresses or registering new authentication factors must also bind to the right record and an authorized decision.

### 11.3. Workloads Need Their Own Evidence Model

Workloads are typically proven via platform identity, certificates, deployment credentials, or attestations from a trusted runtime environment. An operator's document photo should not be used as direct evidence that a running process is a valid workload.

An authorized person may approve creating a workload. That workload's identity must still bind to its issuing source, environment, permission scope, and separate lifecycle. Checking workload signatures or certificates must also match the intended purpose and corresponding trust anchors.

## 12. Manual Review, Exceptions, and Accessibility

Manual review is a controlled process step. It does not mean support staff can arbitrarily waive mandatory requirements simply because an application looks plausible.

Reviewers need:

- Checklists and criteria for the evidence type being handled.
- Just-enough access scope; not default visibility into every application.
- Visibility into checks run, failed checks, and inconclusive parts.
- Escalation mechanisms to specialists or independent approval when impact requires.
- Reason codes, bases, and audit trails for final decisions.

Alternative paths need to support users with limited devices, non-standard document formats, or special accessibility needs. The goal is satisfying requirements through another appropriate method, not dropping conditions merely because automated tools failed to parse them.

If there is an appeal, the organization must review rejection causes and allow correcting valid errors. Do not instruct users to send documents through a support channel not designed to protect that data.

Notifications should tell users the next step, such as "Image is not clear enough to verify required information fields." Sensitive forgery-detection details are provided to appropriate operational roles while preserving internal accountability.

## 13. Data Protection and Operating Validation Systems

### 13.1. Minimal Collection and Retention

Documents and identity attributes can cause significant impact if exposed. Systems must clearly define collection purposes, genuinely needed fields, and retention periods matching applicable requirements.

Design measures include:

- Protecting data in transit and at rest; separating key management from routine access permissions.
- Separating evidence storage from application logs and general analytics data stores.
- Using application references in logs instead of document photos, full ID numbers, or full source responses.
- Restricting reviewer permissions and logging access to evidence.
- Controlling download links, bulk export capabilities, and data sent to providers.
- Defining data deletion or restriction in replicas, test environments, and related downstream systems.

Do not default to using collected evidence for model training, feature testing, or unrelated analytics. Additional uses must be evaluated under corresponding purposes, access permissions, and data requirements.

### 13.2. Service Errors Must Not Turn into Passing Results

If a status source fails to respond, a signature cannot be verified, or a validation provider suffers an outage, maintain an appropriate outcome such as pending or `INCONCLUSIVE`. An alternative method may be used only if policy has defined that it meets requirements.

Allowing users to continue filling out info while waiting does not mean granting permissions reserved for fully verified identities. Application status and access permission status must be enforced independently on the server.

For cached results, you must know which evidence, source, and policy they belong to, and how long they remain fresh. Known revocation events must be handled by design, preventing stale records from overwriting newer states.

### 13.3. Measure Quality Rather Than Only Acceptance Speed

Useful metrics include image resubmission rate, inconclusive rate, processing time, source availability, manual escalation rate, and number of decisions reversed upon appeal.

Both invalid evidence erroneously accepted and valid evidence erroneously rejected should be reviewed when suitable verification data exists. When reliable ground-truth labels are lacking, acknowledge measurement limits instead of treating every automated decision as correct.

A high acceptance rate may reflect a smooth flow, or rules that are too weak. A high rejection rate may reflect fraud, or issues with input images and recognizers. Reaching conclusions requires analyzing root causes and actual outcomes.

## 14. Common Mistakes and Self-Check Scenarios

| Design Mistake | Consequence | Handling Direction |
|---|---|---|
| Treating OCR success as validation success | Trusting content without verified source or authenticity | Separate data extraction from evidence checking |
| Treating readable QR or well-formatted string as genuine evidence | Accepting data that only passed structural checks | Verify signatures, sources, or statuses per policy |
| Trusting signing keys supplied by the document itself without a trust anchor | Failing to verify an authoritative issuer | Establish independent trust anchors and verify within scope |
| Treating passed validation as submitter verified | Risk of binding another person's genuine document to an account | Execute appropriate subject verification and binding steps |
| Treating missing source response as a match | Operational outages degrade assurance | Keep inconclusive status and use controlled fallback flows |
| Treating multiple copies of the same data as independent sources | Overestimating strength of the evidence set | Track provenance and dependencies across sources |
| Validation results persisting indefinitely | Continuing to rely on changed attributes or evidence | Attach timestamps, freshness, and update events to results |
| Logging documents or broadcasting them to apps | Expanding exposure scope of identity data | Store centrally under controls and transmit minimal needed results |

**Scenario 1: very crisp photo, all fields readable.** Can we conclude the document is valid?

Not yet. Image quality and extraction capability only enable running subsequent checks. Evidence must still be checked per policy, such as source, authenticity, integrity, and required status.

**Scenario 2: document confirmed valid yet someone else is using it.** Did validation fail?

Not necessarily. This illustrates the boundary between evidence checking and subject verification. The process must have an adequate step binding the participant to the checked identity before completing enrollment or recovery.

**Scenario 3: source returns "not found".** Should the submitter be flagged as fraudulent?

Not from that result alone. Check source coverage, input data, and other causes. Other evidence or manual review may be needed; concluding fraud requires separate grounds.

**Scenario 4: provider returns a high score, yet a mandatory status check reports the evidence was revoked.** May we accept based on the score?

Do not use aggregate scores to bypass mandatory status conditions. Handle the evidence according to the confirmed result and applicable policy, then guide appropriate next steps.

**Scenario 5: user passed proofing and signed in with MFA, yet requests viewing data outside the project.** Should it be allowed because the identity is trusted?

No. Evidence validation and verification steps build trust in identity; access permissions must still follow RBAC/ABAC, job scope, and the principle of least privilege.

A sound evidence validation design always shows which evidence was checked, by which source and method, within what scope the conclusion holds, and what steps remain before the account is granted permissions. That boundary prevents turning "plausible-looking" data into an overly trusted identity.
