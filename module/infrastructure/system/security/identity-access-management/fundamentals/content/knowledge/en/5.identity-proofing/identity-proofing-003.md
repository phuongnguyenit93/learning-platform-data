# Identity Evidence

## 1. What Does Identity Evidence Help Prove?

A contractor registers an account to access an internal project. This person provides their full name, work email, and a photo of an identity document. The system already has plenty of data, yet it still cannot be sure of three things: whether the claimed identity exists, whether the evidence is trustworthy, and whether the registrant is truly the person described by the evidence.

**Identity evidence** is information or documentation that supports proving a claimed identity exists in the real world. Evidence can be in physical or digital form. In identity proofing, it is an input for checking and reasoning about identity—not the final conclusion that the right person has been verified. [NIST SP 800-63A-4: Identity Evidence and Attributes](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#identity-evidence-and-attributes).

For example, a genuine passport might belong to someone else. A clear image file might be a stolen copy. An electronic attestation with a valid signature might prove only an attribute unrelated to the access being requested. Therefore, the right question is not merely "have enough documents been received?" but also "which conclusion does this evidence support, in what way, and with what limitations?".

In the IAM module, identity evidence connects registration to account provisioning, authenticator binding, identity federation via SSO, and entitlement lifecycle management. If an account is bound to the wrong person from the beginning, strong MFA later may simply do a good job protecting the account of a misidentified person.

After this lesson, learners will be able to distinguish evidence from attributes and authenticators; evaluate the usability of different forms of evidence; separate evidence checking from verifying the presenter; and design traceable verification records while limiting unnecessary sensitive data storage.

## 2. Distinguishing Evidence, Attributes, Sources, and Entitlements

The following concepts are related but cannot substitute for one another:

| Concept | Meaning in This Lesson | Examples and Limitations |
| --- | --- | --- |
| Claimed identity | The identity the registrant is claiming | "I am the person named in this record"; this is what must be checked |
| Identity attribute | An attribute about a subject | Full name, date of birth, HR ID; knowing a value does not prove the value is true |
| Identity evidence | Information or documentation supporting the claimed identity | Identity document, digital evidence issued by an appropriate source; usability must be verified |
| Issuer or issuing source | The party issuing the evidence | Issuing agency or organization; must know what they attest to and under what process |
| Validation source | Source used to cross-check evidence or attributes | Issuing system, accepted cross-check service; not all APIs have the same trustworthiness |
| Authenticator | Means a user uses to prove control over an account | Password, security key, passkey; does not automatically prove legal name |
| Entitlement | Eligibility or permission to use a function | Permission to read a project or approve changes; requires a separate business decision |

In digital identity documentation, the word **credential** can refer to different objects depending on the standard and context. When saying "the credential has been verified", one must specify whether it is evidence containing identity attributes, information bound to an account, or an object used for authentication. Do not use a single broad word to obscure different verification steps.

A confirmed work email shows that the registrant controlled the mailbox at the time the confirmation check was performed. This does not automatically prove the person is a contractor with an active contract. Similarly, an identity document helps verify individual identity but does not automatically prove the individual represents an enterprise.

In this lesson's running example, the contractor portal needs to resolve two separate groups of information:

- Information about the person: who the account recipient is under the service's identity policy.
- Information about the work relationship: which projects that person is currently allowed to join, during what period, and in what role.

Not every account requires real-world identity verification. Before requesting documents, an organization needs to clarify the service's needs and the consequences of misidentifying a person. Saving UI preferences or reading public content generally does not create the same evidence requirements as accessing restricted project data.

## 3. Where Does Evidence Sit in Identity Proofing?

NIST distinguishes three parts: resolution to distinguish an identity within the served population, validation to check evidence and attributes, and verification to check the link between the registrant and the checked identity. This lesson uses that distinction when discussing proofing; terminology in another credential standard may carry a different meaning. [NIST SP 800-63A-4: Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#identity-proofing-and-enrollment).

```mermaid
flowchart TD
    A["Determine purpose and required attributes"] --> B["Accept appropriate evidence"]
    B --> C["Distinguish identity within service scope"]
    C --> D["Check evidence and cross-check attributes"]
    D --> E{"Sufficient basis to continue?"}
    E -->|"Insufficient"| F["Request supplement or handle exception"]
    E -->|"Unacceptable"| G["Stop application and record reason"]
    E -->|"Sufficient"| H["Verify link to registrant"]
    H --> I{"Completed per policy?"}
    I -->|"No"| F
    I -->|"Yes"| J["Record proofing result and bind to right account"]
    J --> K["Evaluate business eligibility and grant permissions separately"]
```

This is an illustrative design diagram, not a mandatory standard workflow or a claim of achieving an IAL level. Steps may interact multiple times; when mismatched information is detected, the system must return to the appropriate step rather than pushing forward just because a file was received.

Three conclusions must be kept separate in the record:

1. **Evidence accepted:** this evidence can be used in the applicable process.
2. **Proofing completed:** the identity and registrant have been verified per the process requirements.
3. **Entitlement granted:** the subject meets conditions to use a specific resource.

One conclusion does not automatically imply the other two.

## 4. Common Forms of Evidence and Their Limitations

| Input Form | What It Can Support | Limitations That Must Be Clarified |
| --- | --- | --- |
| Physical document presented in person | Checking content, physical features, and comparing with the presenter using an appropriate method | May be a stolen genuine document; checking capability depends on tools and the operator |
| Photo or scan of a document | Reading information and checking features still visible in the image | Does not preserve all security features of the original; may be edited or copied |
| Digital evidence issued by an issuer | Checking protected data and issuing source if an appropriate mechanism exists | Must identify trusted issuer, verification method, status, and how the presenter is bound |
| Cross-check result from an issuing system | Confirming certain information fields or statuses that the source can check | A "match" result does not automatically prove the person operating the session is the record's subject |
| Account verified by another organization | Can provide evidence or attributes through an established trust relationship | Must understand the initial process, attestation contents, and proof of account control |
| HR or contractor record | Supports cross-checking work relationship and internal reference ID | May be self-entered by the registrant or outdated; not by default personal identity evidence |
| Supporting document for address or relationship | Supports checking a predefined attribute | Does not automatically prove all other attributes or access eligibility |

This table does not assert that every service must accept all input forms. Each form requires a clear purpose and acceptance criteria.

### 4.1. Copies Do Not Preserve All Checking Capabilities

A photograph of a document does not have the same properties as inspecting the physical original. Photos may fail to capture color-shifting features or elements requiring direct inspection. Image compression and cropped framing can also lose necessary information.

If an intake path only accepts images, checks suited to images must be selected and their limitations recorded. Do not record "physical features verified" when the system only received a JPEG file.

### 4.2. OCR, QR Codes, and Format Checks Solve Different Tasks

OCR extracts text from an image. A tool can accurately read all text from a forged document. High OCR confidence reflects the tool's character recognition capability in that context, not the probability that the identity is genuine.

Similarly, a well-formatted string, a valid check digit, or a readable QR code supports only limited checks. A QR code may contain plain text, a URL, or cryptographically protected data; you must know the specific mechanism before inferring security meaning.

Reading data from a chip must also be distinguished from verifying the data and issuing source. Do not treat software being able to read content as proof that authenticity has been fully checked.

## 5. Evaluating Evidence by Practical Usability

NIST SP 800-63A-4 uses evidence strength groups FAIR, STRONG, and SUPERIOR with specific requirements. These labels cannot be assigned solely from document names or photo counts, and the strength of a piece of evidence does not equate to the IAL level of the entire process. [NIST: Evidence Strength Requirements](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#evidence-strength-requirements).

To design a process for the contractor portal, the team can build the following evaluation table. These are design questions, not a replacement for a standard's criteria.

| Aspect | Question to Answer | Signs of Insufficient Basis |
| --- | --- | --- |
| Issuing source | Who issued it and which attributes are they responsible for? | Only a name or logo without identifying the source |
| Issuance process | Prior to issuance, how did the source verify the recipient? | Evidence generated entirely from self-declared data without cross-checking |
| Tamper detection | Are there features or checking mechanisms suited to the received form? | Looking only at visual appearance or trusting file extensions |
| Cross-check capability | Is there a source or protected data to verify required attributes? | The service simply echoes back info the registrant just entered |
| Link to registrant | Which method does the evidence support for verifying the presenter? | Anyone holding a copy can submit successfully |
| Validity and freshness | Are the evidence, check results, and attributes still valid at decision time? | Knowing only upload date, without check date or data source |
| Intake provenance | Is it known where the file or message came from and which application it belongs to? | Staff receives photos via personal channels and manually attaches them to an application |
| Fitness for purpose | Does the evidence support the exact attribute needed? | Using a personal ID document to conclude authority to represent a project |

An acceptance policy must state both the **evidence type** and **how it is checked in the specific intake path**. For the same document type, inspecting it in person with proper tools versus glancing at a small photo in an email can produce vastly different grounds.

### 5.1. Multiple Documents Do Not Automatically Create Independent Evidence

Front image, back image, and a PDF generated from the same document are representations of the same source, not three independent sources. A confirmation letter generated from an ID number self-entered by the registrant may also just repeat the same initial error.

When adding evidence, ask which point of uncertainty it reduces. If the second document merely copies data from the first, file count increases yet the identity argument may not grow noticeably stronger.

### 5.2. Separate Document Validity from Freshness of Individual Attributes

An attribute such as address or work relationship can change while an identity document remains unexpired. Conversely, an expired document might still hold supporting value for a limited purpose if the acceptance policy allows; that does not mean the document can be used for every step or every service.

The process must state how to handle such situations beforehand. Staff must not arbitrarily ignore expiration dates, and the system must not automatically conclude identity fraud simply because a document does not meet current requirements.

## 6. Building a Trust Chain with Reference Sources

A cross-check is meaningful only when it is known what content the source is authorized to confirm. In the contractor portal, the document-issuing system can support checking document details; the contract management system can support checking whether the contractor is still participating in the project. Two sources hold authority in two different scopes.

The organization can document an attribute-by-source matrix:

| Attribute or Conclusion to Check | Intended Source in Example | What Must Be Clarified |
| --- | --- | --- |
| Information on identity evidence | Issuing source or organization-accepted cross-check service | Which fields are checked, which statuses are returned, how current the data is |
| Contractor relationship with project | Contract management system or designated management contact | Who updates the relationship, end date, role changes, and revocation process |
| Email control | Confirmation check sent to chosen address per policy | Which mailbox was confirmed, at what time; do not extrapolate to authority to represent |
| Source code repository access | Resource owner's policy and approval | Repository scope, permission duration, usage conditions, and revocation |

With external cross-check services, you must understand what returned results mean. `MATCH` may only state that certain fields exist in a database; it does not necessarily include checking whether the document was revoked, who the presenter is, or employment status.

A `NOT_FOUND` result must also be interpreted per source coverage. The database may not cover that evidence type, issuing region, or recent records. Lack of matching data does not equate to proof of fraud.

Do not use breached databases, randomly found online info, or screenshots supplied by the registrant as default cross-check sources. Those sources can be wrong, outdated, of unclear origin, or merely copying the same claim.

## 7. Checking Physical and Digital Evidence

### 7.1. For Document Photos or Scans

An illustrative processing pipeline includes:

1. **Input checks:** accept only supported document types, ensure required regions are visible, and verify sufficient quality for the checking method.
2. **Extraction:** read required fields while preserving each field's provenance and reading uncertainty.
3. **Document checks:** apply appropriate methods to establish grounds for authenticity and integrity.
4. **Attribute cross-checking:** compare required fields against accepted sources and categorize mismatches.
5. **Bounded result recording:** state which checks were run, which could not be performed, and whether the application qualifies for the registrant verification step.

A blurry photo may lead to a recapture request due to insufficient quality; signs of tampering require different handling. Do not lump both cases into the same message saying "you declared a false identity".

If face comparison is used, separate the question of whether the facial photo resembles the photo on the evidence from whether the input sample actually came from the person participating in the session. Presentation attack detection or liveness signals have their own scope; do not treat a "liveness passed" label as a conclusion that the document is real or the identity is correct.

Not every workflow needs biometrics. Choose methods based on purpose, assurance requirements, and viable options for users, rather than defaulting to collecting facial photos for every account.

### 7.2. For Digital Credentials or Attestations

W3C distinguishes the verifiability of a credential from the truthfulness of the assertions inside it. A verifier still needs to evaluate the issuer and content under its own policy; a holder is also not always the described subject. Therefore, a valid signature does not by itself complete registrant identification. [W3C Verifiable Credentials Data Model v2.0](https://www.w3.org/TR/vc-data-model-2.0/#introduction).

In a digital evidence intake path, the design may need to answer:

- Which formats and protection mechanisms does the system support, and with which verification libraries?
- From which trust configuration are keys or trust anchors determined?
- Is the issuer accepted to attest to the specific attribute type needed?
- Does the checked content actually reside within the protected portion?
- Are timestamps, status, and key info sufficiently fresh per policy?
- Does the presentation protocol prove appropriate control and bind to the active session?
- How is the subject in the evidence mapped to the application and target account?

These questions must be answered according to the specific format and protocol; not every credential type has the same fields or the same holder-binding mechanism.

If a message carries its own public key, verifying the signature with that key only shows the data aligns with the included key. To trust the issuing source, independent trust anchors for the key and its usage scope are still needed.

An intact copied credential can still pass integrity checks. Preventing out-of-session reuse requires controls in the presentation protocol, such as challenges and audience binding where supported by the protocol. Do not just add a nonce field to the data and assume you have a replay-safe protocol.

## 8. Handling Mismatched Information Without Guessing Identity

In the example, the registrant enters a name with diacritics, the contract record uses an unaccented name, and the document photo writes the name in a different order. The system should not automatically reject based solely on exact string comparison, nor should it automatically merge every record with similar-looking names.

A controlled handling approach is:

- Keep raw data and provenance for each field; use a separate normalized representation for comparison.
- Define permitted normalizations, such as handling whitespace or known date formatting conventions.
- Do not guess day and month order when the source convention is unclear.
- Distinguish image-reading errors, representation differences, legitimate information changes, and discrepancies needing further checks.
- Route cases with insufficient basis to a handling workflow with an accountable person, clear reasons, and supplemental evidence.

Full names are not unique identifier keys. Certain identifiers also need context on type, issuing source, and uniqueness scope; do not assume every number from every source belongs to the same identifier namespace.

Do not automatically merge two accounts just because email, name, or an unchecked reference ID collides. Mis-linking can hand a new registrant someone else's permissions and history.

For manual support paths, staff need to know what they are allowed to decide. They should not manually alter data from issuing sources to make a record "match", or skip a check simply because the requester says they need access urgently.

## 9. Modeling Records to Preserve Result Meaning

A column `identity_verified = true` struggles to explain the basis, timestamp, and scope. It is better to preserve step-by-step results and an aggregate decision with a policy reference.

This is an illustrative application-defined data structure, not a NIST or W3C schema. All reference IDs in the example are fictional:

```json
{
  "proofingCaseId": "case-demo-003",
  "applicantRef": "applicant-demo-021",
  "targetAccountRef": "account-demo-021",
  "purpose": "contractor-project-onboarding",
  "policyVersion": "contractor-proofing-v2",
  "evidence": [
    {
      "evidenceRef": "evidence-demo-017",
      "evidenceVersion": 1,
      "category": "identity-document",
      "receivedForm": "image-copy",
      "protectedObjectRef": "vault-object-demo-017",
      "validationStatus": "PASSED_FOR_POLICY",
      "validationMethodRef": "document-check-path-A",
      "attributeCheckRef": "check-demo-051",
      "applicantLinkageStatus": "PENDING"
    }
  ],
  "proofingDecision": "PENDING_APPLICANT_LINKAGE",
  "businessEligibility": "PENDING_PROJECT_SPONSOR",
  "accessDecision": "NOT_GRANTED"
}
```

In a real record, check timestamps, reference sources, structured results, deciding person or service, re-evaluation deadlines, and retention rules are also needed. Collect and store only fields needed for the defined purpose.

Statuses are defined per application policy, for instance:

| Status | Meaning to Keep Clear |
| --- | --- |
| RECEIVED | Input received, not yet concluded trustworthy |
| NEEDS_RESUBMISSION | Quality or completeness insufficient for the checking path |
| VALIDATION_PENDING | Awaiting evidence check or attribute cross-check |
| REVIEW_REQUIRED | Needs handling under the designated exception process |
| ACCEPTED_FOR_POLICY | Evidence accepted for a specific purpose and policy version |
| REJECTED_FOR_POLICY | Does not meet acceptance criteria of this path |
| RECHECK_REQUIRED | Result needs to be re-checked before continued use |

`ACCEPTED_FOR_POLICY` describes the evidence, not access permissions. `REJECTED_FOR_POLICY` also does not automatically mean the submitter is a fraudster. Recording fraud requires a separate, well-founded conclusion and workflow.

### 9.1. Do Not Bind Old Evidence Results to a New File

When a user resubmits an image, a new evidence version or new object must be created. Prior check results must bind to the exact version checked, not just a mutable filename.

If a checking provider returns results asynchronously, the server must verify the notification source and bind the result to the exact application, evidence, version, and requested job. Do not take a `passed` field from the browser and update the status.

Duplicate or delayed notifications must be handled. Results for version 1 must not overwrite the state of version 2. A cancelled or closed application must not automatically reopen simply because an external service re-sends an old result.

## 10. Applied Scenario: Provisioning a Contractor Account

Suppose a project contains restricted engineering designs and permits access only to contractors with active contracts. This is an illustrative context; specific evidence types and assurance levels must be selected by the organization according to the actual service.

### Step 1: Identify What Actually Needs to Be Known

The team needs to know the account recipient's identity per internal policy, an active contract relationship, and the approved project scope. The team does not by default need to keep every field on a document, full address history, or biometric recordings.

### Step 2: Receive Evidence via a Published Channel

The registrant uses a protected intake channel. The system explains supported input types, processing purposes, next steps, and how to receive support when standard evidence is unavailable.

Every file is bound to a server-side application ID. Others must not be able to read or replace files simply by guessing the application ID.

### Step 3: Check Evidence and Required Attributes

The application uses a checking path suited to the input form. If an image is unclear, it requests resubmission; if a reference source does not respond, it records an inconclusive status. Do not turn connection errors into acceptance results.

When attributes mismatch, store the mismatch type for handling. Do not overwrite the name on the evidence with the name in the contract and report that all details match.

### Step 4: Verify Registrant and Work Relationship

The process continues checking the link between the participant and the identity using the selected method. Simultaneously, the project owner or contract management source confirms the work relationship and access scope. Both results are stored separately.

A valid document photo without completed registrant verification is not enough to open access. A person whose identity is properly verified but who no longer holds a contract is also ineligible to access the project.

### Step 5: Bind the Right Account and Grant Least Privilege

After completing all conditions, the system binds the proofing result to the target account in a controlled manner, registers authenticators per authentication profile, and grants roles needed for the project. Permissions carry an end date or revocation condition matching the work relationship.

Do not place document images or full ID numbers into access tokens just so applications know the user has passed proofing. Applications receive necessary results or minimal attributes through the designed trust mechanism.

### Step 6: Handle Subsequent Changes

When the contract ends, revoke permissions and handle related sessions and credentials per policy. This event does not mean the prior personal identity became false; what changed is access eligibility.

When account recovery or identity re-linking is needed, do not assume the old image copy in storage suffices to prove the requester is the account owner. Recovery needs to check control and identity via a purpose-built path.

## 11. Common Risks When Using Identity Evidence

| Risk | Why Simply Collecting Evidence Is Not Enough | Control Direction to Evaluate |
| --- | --- | --- |
| Genuine document of another person | Document authenticity does not prove the submitter is the subject | Registrant verification method suited to the proofing path |
| Altered copy | Content may be readable and look plausible | Document checks, attribute cross-checking, and anomaly handling |
| Reused digital evidence | Signature may remain valid for copied data | Presentation protocol and binding to the right session and audience when applicable |
| Data injected into intake stream | Software may receive data not originating from intended capture | Intake path protection, tool evaluation, and threat-model testing |
| Identity stitched from unrelated sources | Individual attributes may be true yet not belong to the same person | Consistency and relationship checks; avoid merely counting matching fields |
| Over-trusted check source | A valid result at a source does not cover all application conclusions | Result-semantics contract, source scoping, and change tracking |
| Support staff pressured | Manual exceptions can bypass primary controls | Decision authorization, handling guidelines, reason logging, and monitoring |
| Evidence store breach | Data collected to protect accounts becomes a resource supporting impersonation | Data minimization, store protection, access restriction, and policy-compliant deletion |

No single universal "fraud score" explains all rows above on its own. If using scores from a tool, understand which checks the score reflects, its limitations, and how it translates into reasoned decisions.

Alternative paths for users facing difficulties must also satisfy the stated identity objective. If the primary path requires many steps while the support path asks only a few publicly findable facts, attackers can choose the support path.

## 12. Securely Collecting and Retaining Evidence

### 12.1. Protect the Upload Channel

Evidence files are untrusted inputs, even though they contain important data. Restrict file types and sizes, inspect actual content rather than trusting headers alone, use application-generated storage names, control upload permissions, and keep files outside public serving areas. File processors must be properly isolated and updated. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

For identity evidence stores, sending files to an external scanning service is also transferring data to another party. Use only services approved by the organization for that purpose and data type; never upload user documents to public checking tools on your own.

### 12.2. Separate Raw Data from Daily Operational Results

An illustrative architecture can separate:

- **Evidence store:** holds original objects when truly necessary, with encryption, key management, and separate access controls.
- **Proofing record:** holds object references, checks, sources, timestamps, policies, and decisions.
- **Account system:** holds internal identifiers and results needed to operate the account.
- **Authorization system:** holds roles, resource scopes, conditions, and usage durations.

Separating stores is not enough on its own to protect data; access permissions and links between systems must still be controlled. Routine support staff do not need to view entire documents just to see which step an application is waiting on.

Logs should use application IDs and reason codes rather than recording full ID numbers, image content, tokens, or biometric samples. Download links must have proper permission checks and expiration; do not turn an easily forwardable URL into long-term permission to read documents.

### 12.3. Have Retention Policies per Data Type

Determine which data must be kept to explain decisions, which is needed only during processing, and which should not be collected. Set expiration periods and deletion responsibilities for originals, temporary images, extracted data, provider results, and related operational copies.

Deleting original photos while leaving behind thumbnails, export files, or copies in error logs fails to fulfill data minimization goals. Deletion workflows must also consider backup lifecycles and the potential restoration of data past its deletion deadline.

Hashing an identifier number does not automatically anonymize the data: if the value space is guessable or the value is used to link records, lookup and correlation risks remain. Do not treat a simple hash as justification for storing data indefinitely.

## 13. Evidence and Results Must Be Managed Over Time

A check record must answer "what was concluded, on what basis, at what time?". Do not record "verified forever" for all attributes.

Events that may force re-evaluation include evidence reported revoked, compromised issuing sources or trust keys, discovery of mis-linked records, acceptance policy changes, or requests to expand privileges beyond previously evaluated scope.

Re-evaluation does not always mean forcing users to resubmit all documents. It may only require checking status, re-validating dynamic attributes, or confirming the work relationship. Choose the step that resolves the specific uncertainty with the minimal data needed.

In federation, applications must understand the scope of proofing results sent by an IdP or identity provider. A successful OIDC sign-in does not automatically prove real-world document checks occurred, nor can evidence types be inferred solely from MFA usage.

For workload identities, the concept of evidence applies in a different context: workload identity issuance sources, runtime environments, or pipeline trust relationships. Do not ask a service account to submit human documents or automatically treat a machine certificate as proof verifying an individual.

## 14. Key Points to Specify in an Evidence Acceptance Policy

Before deployment, an identity evidence usage policy must define:

1. Identity verification purpose and the attributes actually required.
2. Accepted evidence types, intake forms, and issuing source scopes.
3. Evidence checks, reference sources, and limitations of each result.
4. Methods for verifying the link between the registrant and the identity.
5. Handling of expired documents, mismatched data, uncovered sources, or service outages.
6. Who may decide exceptions, required bases to record, and decision control mechanisms.
7. How results bind to the right evidence version, application, and target account.
8. Data viewing permissions, retention periods, deletion methods, and re-check conditions.
9. Boundaries between evidence acceptance, proofing completion, account authentication, and authorization.

The value of identity evidence lies in an auditable chain of reasoning: which source supports which attribute, how the evidence was checked, how the registrant was linked to the evidence, and within what scope the result is used. Collecting more documents helps only when they resolve a specific uncertainty in that chain.
