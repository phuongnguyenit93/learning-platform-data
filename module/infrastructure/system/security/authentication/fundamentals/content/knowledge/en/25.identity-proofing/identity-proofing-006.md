# Remote Proofing — Secure Remote Identity Verification

A person registers for an online financial account and claims to be a specific individual. The service cannot meet that person face-to-face, so it must evaluate documents, data sources, facial images, or an electronic identity method to determine whether the registrant matches the claimed identity. If the workflow is fooled by forged documents, replayed photos/videos, deepfakes, or stolen data, an attacker can create an account under someone else's identity and pass subsequent authentication checks.

**Remote identity proofing** is the process of collecting and evaluating evidence over electronic channels to determine whether an individual is who they claim to be. It is the step that establishes trust in an identity during registration, account opening, or high-risk recovery. It differs from login: authentication checks whether the user controls a registered credential; identity proofing assesses whether the claimed identity is substantiated with sufficient trustworthiness.

This lesson belongs to the **Identity proofing** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The content connects proofing with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Learners will model trust boundaries and defend against document forgery, deepfakes, replays, and abuse of remote registration workflows.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish identity proofing, identity verification, authentication, authorization, and account recovery.
- Describe the steps of identity resolution, evidence validation, and verifying the person present.
- Evaluate identity documents, trusted data sources, eID, NFC/chips, and biometric evidence.
- Explain selfie matching, liveness detection, and Presentation Attack Detection (PAD), as well as the limits of each technique.
- Model remote proofing flows featuring challenges, capture, validation, review, decision, and binding to accounts.
- Recognize document forgery, photo/video replay, deepfakes, camera injection, synthetic identities, coercion, and intermediary fraud.
- Design workflows grounded in risk, assurance levels, privacy, accessibility, and manual review mechanisms.
- Separate proofing assurance levels from the assurance levels of authenticators/MFA enrolled afterward.
- Write acceptance criteria and tests for anti-replay, anti-spoofing, exception handling, auditing, and proofing revocation.

## 2. How Does Identity Proofing Differ from Authentication?

These two activities answer two different questions:

- **Identity proofing:** Does the registrant have sufficient evidence to establish that they are the claimed individual?
- **Authentication:** Does the accessing user control the credential registered to that account?

For example, a bank can verify a customer's identity when opening an account remotely using documents and a live-person check. Afterward, the customer registers a passkey. Subsequent sign-ins use the passkey to authenticate control of the account. A strong passkey does not by itself prove the initial identity was properly proofed; conversely, strong proofing does not guarantee future login sessions remain secure if the credential is stolen.

| Activity | Question | Typical Evidence / Controls |
| --- | --- | --- |
| Identity resolution | Can the right individual be distinguished within the target dataset/identities? | Name, DOB, address, identifier, and policy-based matching data |
| Evidence validation | Is the evidence genuine, valid, and issued by an accepted source? | Document checks, digital signatures, chip, authoritative data sources |
| Identity verification | Is the participant the person bound to that evidence? | Facial comparison, presence check, eID verification, or other methods |
| Authentication | Does the accessing user control the registered authenticator? | Password, passkey, OTP, certificate, security key |
| Authorization | What is the authenticated subject allowed to do? | Role, scope, policy, tenant/resource permissions |
| Account recovery | Does the recovery requester have enough evidence to regain control? | Independent recovery method, risk-based re-proofing, controlled support |

One flow may execute several activities in sequence, yet outcomes should not be collapsed into a single generic flag like `verified=true`. The system must know precisely what was verified, by which source, when, and at what assurance level.

## 3. Stages of Remote Identity Proofing

A complete workflow typically includes these stages:

1. **Resolution:** collect information needed to distinguish an individual from others and identify the target record/subject to verify.
2. **Evidence collection:** receive documents, data from trusted sources, electronic identity credentials, or appropriate evidence.
3. **Evidence validation:** check issuing source, validity, integrity, expiration, and signs of tampering.
4. **Identity verification:** determine whether the participant matches the individual on the evidence.
5. **Decision:** evaluate outcomes, risk levels, exceptions, confidence, and business requirements.
6. **Binding/enrollment:** bind the proofing outcome to an internal principal, account, tenant, and enrolled authenticators.
7. **Lifecycle management:** retain minimal evidence, audit, update, expire, handle disputes, and revoke upon discovering fraud.

```mermaid
flowchart TD
    A[Claimant asserts identity] --> B[Resolution: distinguish individual]
    B --> C[Collect evidence remotely]
    C --> D[Validation: verify evidence]
    D --> E[Verification: verify person present]
    E --> F[Evaluate risk and make decision]
    F -->|Pass| G[Bind to principal/account]
    F -->|Insufficient| H[Review / supplemental evidence]
    H --> F
    F -->|Fail| I[Reject / route to fraud handling]
    G --> J[Enroll authenticator and manage lifecycle]
```

Not every service needs to collect every type of evidence. Proofing strength must match the impact of identity impersonation. Low-risk services can use minimal verification; accounts with financial privileges, sensitive data, or admin access require stronger evidence and controls.

## 4. Identity Evidence and Data Sources

### 4.1. Types of Evidence

| Evidence Type | Example | Questions to Evaluate |
| --- | --- | --- |
| Document issued by an authority | National ID, passport, driver's license | Is it genuine, valid, belonging to the right person, and accepted for the service's scope? |
| eID / digital credential | Government or trusted-organization digital identity | Is the issuer trusted? Are signature, status, and audience valid? |
| Authoritative data source | Civil registry, organizational records, statutory registry | Which attributes can the source attest to, how fresh is it, and under what lawful basis is it accessed? |
| Channel possession evidence | Email, phone number, registered identity account | Proves channel control at check time; does not by itself prove legal identity |
| Biometric evidence | Face photo/video, device-verified biometric sample | Does it match reference evidence and resist presentation/injection attacks? |
| Organizational evidence | Invitation letter, admin confirmation, HR data | Does the confirming party have authority and what is the confirmation scope? |

No single evidence type fits all countries, user groups, and purposes. Define accepted document types, lawful basis, verification sources, and exception cases before building the flow.

### 4.2. Validation and Verification Are Two Distinct Steps

- **Validation** asks whether the evidence is trustworthy and valid. For example: does the document show editing? Is the chip's digital signature valid? Is the document unexpired? Is the issuer accepted?
- **Verification** asks whether the participant is the person associated with the evidence. For example: does the live face match the reference photo? Does the user control the registered eID or identity channel?

OCR only extracts characters from a document photo. OCR reading a name and ID number does not prove the document is real. Likewise, a selfie matching a document photo does not by itself prove the document was not forged or that the person present is not a replayed photo/video.

### 4.3. Trusted Data Sources

When using third-party data or registries, identify:

- Who operates the source and which attributes it has authority to confirm.
- How connections are authenticated, and whether data carries signatures or integrity protection.
- Update timestamps, latency, accuracy, and error-correction mechanisms.
- Whether checks happen live per transaction or rely on cached data.
- Scope of use, consent/lawful basis, and retention requirements.
- Handling when the source errors, returns no match, or yields conflicting data.

A commercial lookup service does not automatically become an authoritative source. IP, device, address, or transaction history signals can assist risk assessment but do not replace identity evidence.

## 5. Remote Verification of Identity Documents

Document verification workflows commonly accept front/back photos, captures, or data read from an electronic chip. Steps may include:

1. Check document type, country/issuer, expiration, and acceptance scope.
2. Check image quality: sharpness, lighting, glare, cropping, and occluded zones.
3. Extract data via OCR and validate field structures.
4. Check consistency across fields, front/back sides, and machine-readable data (MRZ/barcode) where applicable.
5. Check security features, layout, fonts, portrait photo, overlays, tampering, or synthetic templates.
6. If chipped/eID, read data per protocol and verify signatures/certificates and status per profile.
7. Cross-check data with accepted sources and person verification outcomes.
8. Evaluate risk and route to review when evidence is insufficiently clear.

### 5.1. Document Photos Are Not Equivalent to Originals

Images can be edited, face-swapped, field-altered, or synthetically generated. Visual inspection searches for tampering signs but has limits; a high-resolution image does not guarantee a genuine document. For high-risk cases, require NFC/chip reading, signed eID, direct source verification, or an alternative proofing method.

### 5.2. NFC/Chip and Electronic Signatures

Some electronic documents store data and digital signatures in a chip. Chip reading helps check issuer-signed data and detect unauthorized edits. Systems must still:

- Verify certificate chains against accepted trust anchors.
- Verify signatures and protected data per the document's profile.
- Evaluate expiration, certificate status, and issuer policy.
- Compare the portrait inside the chip against the person undergoing proofing if required by the workflow.
- Protect the NFC channel and handle read errors/retries; never treat mere chip readability as sufficient without signature verification.

A valid chip proves the data was issued/protected under the issuer's mechanism; the person-verification step must still determine who is presenting that document.

### 5.3. Machine-Readable Data

MRZ or barcodes assist structured extraction and catch certain discrepancies. However, OCR/MRZ data can be copied from a real document onto a forged one. Checksum or format checks are only part of validation, never complete proof of authenticity.

## 6. Selfies, Face Matching, and Liveness/PAD

Some remote flows require users to capture a selfie or short video to compare against the document photo. Common techniques:

- **Face detection:** detecting whether a face appears in the frame.
- **Face comparison/matching:** computing similarity between two photos/biometric samples.
- **Liveness detection:** assessing indicators that a live person is present as required by the system.
- **Presentation Attack Detection (PAD):** detecting presentation attacks in front of a sensor, such as printed photos, screens playing video, or masks.
- **Injection attack detection:** detecting image/video data injected straight into the pipeline instead of captured live from a trusted sensor.

These concepts are not synonymous. A high face match does not prove the person is alive; liveness does not necessarily catch every video injection technique; PAD must be evaluated by sensor type, environment, and target attacks.

### 6.1. Challenge-Response

A workflow may ask the user to perform a random or guided action, such as turning their head, looking in a direction, or reading a sequence. Challenges must:

- Be freshly generated for each proofing transaction.
- Have an expiration and bind to the pending transaction/account.
- Be checked for proper sequence and result; reject stale videos.
- Avoid actions that are inaccessible or unsafe for users.
- Defend against attackers receiving a challenge and relaying it to a victim to perform.

Dynamic challenges make replaying pre-recorded videos harder, but are not a complete solution against real-time deepfakes, camera injection, device compromise, or coercion.

### 6.2. Presentation Attacks and Injection Attacks

A **presentation attack** places a fake artifact/display before a camera: printed photo, screen image, mask, or replayed video. An **injection attack** bypasses normal camera optics and feeds forged media straight into software processing, such as via a virtual camera, API hooking, or replacing the device video stream.

If you only evaluate PAD at the image layer without protecting the capture pipeline, attackers can bypass it by injecting prepared media. For high-risk proofing, consider:

- Camera capture path and app/device integrity.
- Detecting virtual cameras, emulators, tampering, or anomalous environments per policy.
- Random challenges, timestamps, and session binding.
- Independently tested PAD across relevant presentation attack categories.
- Manual checks or alternative methods when injection signals appear.

Device signals should not be the sole reason to reject a legitimate user; handle false positives and accessibility.

### 6.3. Biometric Limitations

Biometrics is sensitive data and is hard to rotate if exposed. Never retain raw photos/videos or templates longer than necessary; when processing is required, encrypt, restrict access, isolate keys, audit, and enforce deletion schedules. Never treat a face match result as a resettable secret like a password. Biometrics in remote proofing also does not automatically act as a biometric authenticator for future logins.

## 7. Assurance Levels and Risk-Based Decisions

Proofing requires assurance proportional to the consequences of impersonation. Frameworks such as NIST Digital Identity Guidelines classify proofing assurance (IAL) separately from authentication assurance (AAL). Reference the standard edition and legal requirements applicable to your organization; never assign IAL/AAL labels merely because a document and selfie were captured.

### Factors Determining Proofing Level

- Account value and accessible data.
- Potential financial, legal, safety, or privacy harm.
- Feasibility of opening accounts/gaining privileges with fake identities.
- Evidence types and issuer trustworthiness.
- Degree of in-person, automated, or supervised checking.
- Risks of deepfakes, synthetic identity, document fraud, and coercion.
- Accuracy, false acceptance/false rejection rates, and population coverage.
- Legal, geographic, accessibility requirements, and availability of alternatives.

### Tiered Example

| Business Risk Level | Examples | Potential Proofing Approach |
| --- | --- | --- |
| Low | Creating an account to read public content with minimal personal data | Minimal collection; verify needed attributes if any |
| Medium | Accounts storing personal profiles or booking services | Combine trusted data sources and appropriate evidence checks |
| High | Opening financial accounts, changing payment info, accessing sensitive records | Strong evidence, authenticity and live-person checks; review when signals conflict |
| Very high / privileged | Granting admin accounts or legal representative authority | Supervised workflow, authoritative sources, independent controls, and proper approvals |

This is an illustrative guide, not an official IAL mapping table. Organizations must define specific requirements based on standards, laws, and threat models.

### IAL and AAL Do Not Replace Each Other

- IAL describes the confidence level of the identity proofing process.
- AAL describes the confidence level of authentication using an authenticator.

An account proofed at a high level but logged into solely with a weak password remains vulnerable to takeover. A strong passkey bound to an account created via weak proofing does not raise the trustworthiness of the initial identity. Both layers must be designed according to risk.

## 8. Fraud Risks in Remote Proofing

| Threat | How It Is Executed | Mitigations |
| --- | --- | --- |
| Document forgery | Editing document photos, creating fake templates, or swapping portraits | Security feature checks, chip/issuer source, consistency checks, and review |
| Replay | Reusing old photos/videos or proofing sessions | Fresh challenges, nonces, timestamps, transaction binding, and replay detection |
| Deepfake | Generating synthetic video/faces resembling a real person | PAD, challenge-response, trusted capture, independent sources, and review |
| Camera injection | Injecting fake video directly into the capture pipeline | App/device integrity protection, capture-path checks, and emulator detection |
| Synthetic identity | Combining real/fake data to form an identity not matching a real person | Multi-source matching where appropriate, consistency checks, and anomaly detection |
| Stolen identity | Using a real stolen document with a fake photo | Face verification/PAD, source checks, notifications, and dispute handling |
| Coercion | Forcing a real person to complete proofing for an attacker | Detecting anomalous signals, confidential support channels, and alternative methods |
| Mule/recruitment | Paying a real person to finish proofing and hand over the account | Post-proofing behavioral analysis, credential binding, and transaction controls |
| Insider abuse | Staff altering outcomes, bypassing checks, or viewing photos | Separation of duties, auditing, dual control, and sample review |
| Vendor compromise | Proofing SDK/vendor breached or mishandling data | Due diligence, contracts, independent testing, audit rights, and contingency plans |
| Data-source compromise | Reference source spoofed or returning faulty data | Connection authentication, integrity, independent source checks, and monitoring |
| Account binding attack | Valid proofing result bound to the wrong account/tenant | Transaction binding, account-owner verification, unique constraints, and auditing |

No single checkpoint eliminates all risks. Signals must be combined, weighted, and evaluated by impact; never use a blind risk score to reject users without review/appeal options.

## 9. Architecture and Trust Boundaries

A remote proofing system may involve a browser/mobile app, capture SDK, proofing service, vendor, data sources, reviewers, identity store, and account service.

```mermaid
flowchart TD
    U[Registrant] --> C[Browser / Mobile app]
    C -->|Photos, video, challenge response| P[Proofing service]
    P --> D[Document validation]
    P --> B[Biometric / PAD / capture checks]
    P --> S[Trusted data sources / eID]
    D --> R[Risk and decision engine]
    B --> R
    S --> R
    R -->|Exceptions| H[Human review]
    H --> R
    R -->|Pass| I[Identity store / principal binding]
    I --> A[Account and authenticator enrollment]
    R -->|Fail| X[Reject / fraud case]
```

### Boundaries to Model

- **User device:** camera, microphone, OS, browser, extensions, virtual cameras, and malware.
- **Transport channel:** TLS, uploads, presigned URLs, proxies, and API gateways.
- **Proofing vendor/SDK:** capture code, OCR/face/PAD algorithms, telemetry, data handling, and access permissions.
- **Data sources:** issuers, eID, registries, or verification services; require authentication and integrity checks.
- **Reviewers:** permissions to view data, change outcomes, add notes, and approve exceptions.
- **Identity/account store:** where proofing outcomes bind to internal principals, tenants, and credentials.
- **Audit/analytics:** may contain biometric, document, or identifier data; require dedicated controls.

Never trust a client-side flag such as `livenessPassed=true` or `documentValid=true`. Decisions must be verified server-side from signed/authenticated results of trusted components, with explicit transaction IDs, timestamps, issuer/vendor, and policy version. If a vendor delivers results via webhook, verify signatures, prevent replay, and bind callbacks to initiated proofing transactions.

## 10. Binding Proofing Results to Accounts

Proofing only matters if the result binds to the right principal and registration transaction. A flawed flow can verify the right person yet create an account for an attacker or bind person A's evidence to account B.

### Principles

- Generate a random transaction ID and bind it to the registration/session, tenant, purpose, and expiration.
- Never accept a client-supplied user ID/tenant ID to determine the target principal without server-side validation.
- Proofing outcomes must record status, policy version, source, timestamp, and references to retained evidence.
- Only one completed transaction may bind; duplicate callbacks or stale results must be rejected.
- Check for duplicate identities using permitted data and policy; never auto-merge solely because names/emails match.
- Audit who/what created the account, who reviewed it, and decision reasons.
- Enroll authenticators after successful binding, under separate credential-protection flows.

### Proofing Does Not Automatically Grant Permissions

A proofing outcome can authorize creating a principal or continuing onboarding. Application privileges must still come from provisioning, membership, policy, and authorization. An identity-verified person is not automatically an employee, administrator, or legal representative of any organization.

## 11. Privacy, Data Protection, and Accessibility

Remote proofing can process documents, face photos, videos, biometrics, and identifying details. This is highly sensitive data; privacy must be built into the design from the beginning.

### 11.1. Data Minimization

- Collect only data fields needed for the proofing purpose.
- Do not require both sides of a document if the document type/purpose does not need them.
- Do not keep raw videos or document photos indefinitely simply because they might be useful later.
- Separate proofing data from analytics data and product profiles.
- Use internal references/tokens rather than forwarding document images across multiple services.

### 11.2. Protection and Retention

- Encrypt in transit and at rest; separate key management from data.
- Restrict reviewers and service accounts under least privilege.
- Audit viewing, downloading, editing, exporting, and deleting evidence.
- Define retention, legal hold, deletion of copies, backups, and vendor-held data.
- Do not write images, videos, ID numbers, or biometric templates into logs/traces.
- Maintain workflows for access, correction, deletion, and appeal requests under applicable law.

### 11.3. Consent and Lawful Basis

Clearly explain collection purpose, data types, processors, retention periods, transfers, and alternative methods. Consent is not always the sole or appropriate legal basis; organizations must determine lawful bases under jurisdictions where the service operates and never coerce consent nontransparently.

### 11.4. Accessibility and Alternative Methods

Not everyone has an NFC-capable smartphone, a good camera, modern documents, the ability to perform motion challenges, or suitable lighting. Workflows must:

- Support assistive technologies and common devices.
- Allow retries with clear instructions, without disclosing details that aid fraud.
- Provide an alternative proofing channel of equivalent or risk-assessed assurance.
- Provide human review for legitimate cases where algorithms are inconclusive.
- Monitor false rejections across device/condition groups and demographic groups; evaluate bias.

Never assume a user failing face match is fraudulent. Signals can stem from lighting, age, disabilities, camera quality, or algorithmic differences.

## 12. Human Review and Exception Management

Automation helps scale but should not turn every ambiguous case into a permanent rejection. Human review can handle:

- Glare, cropped, or low-quality document photos.
- Inconsistent source data with valid explanations.
- Borderline face matches or uncertain PAD signals.
- Users lacking compatible devices or needing accessibility support.
- Names with diacritics, transliteration, legal name changes, or alternative document formats.

### Reviewer Controls

- Role-based and case-type-based permissions.
- Never allow a single reviewer to create/alter evidence and approve sensitive exceptions unchecked.
- Record reasons, reviewed evidence, policy version, and decision-maker.
- Enforce dual control for high-impact accounts/actions.
- Train reviewers on document fraud, social engineering, deepfakes, and privacy.
- Monitor override rates, post-approval fraud discovery rates, and inter-reviewer variance.

Manual review is not automatically more trustworthy than automated models. Humans can also be fooled, biased, or pressured; workflows need consistent criteria and auditing.

## 13. Proofing Lifecycle and Credential Binding

Proofing is an event in the identity lifecycle, not a permanent state:

1. **Enrollment:** complete proofing, create a principal, or confirm an existing profile.
2. **Authenticator binding:** register passkeys, security keys, certificates, or MFA methods; verify the user is attaching credentials to the right account.
3. **Ongoing monitoring:** detect identity changes, fraud indicators, or anomalous behavior per policy.
4. **Re-proofing:** require re-proofing on critical info changes, high-risk recovery, or policy-mandated intervals.
5. **Recovery:** when authenticators are lost, use an appropriate recovery flow; never silently downgrade to weak email/SMS.
6. **Revocation/deprovisioning:** disable accounts/credentials and sessions when the identity becomes invalid or fraud is found.

### When Is Re-Proofing Needed?

- Changes to legal name or core identity attributes per business requirements.
- Discovery that a document or identity was used in fraud.
- Recovery of high-value accounts when old credentials/channels were compromised.
- Changes in delegation, admin privileges, or material organizational relationships.
- Specific regulatory/periodic verification mandates.

Do not require re-proofing solely because a user switches devices or signs in from a new IP without risk basis; that adds friction and creates social-engineering opportunities.

### Separating Proofing Results from Authenticators

A principal can have multiple authenticators. When one passkey is revoked, that does not necessarily invalidate the original proofing evidence. Conversely, if the original identity is discovered to be impersonated or proofing was fraudulent, you may need to disable the principal and all bound credentials/sessions. The data model must link proofing events, principals, authenticators, and sessions to act at the right scope.

## 14. Practical Scenario: Opening a Financial Account Remotely

A customer registers for a financial service on a phone. They need an account capable of holding funds and executing transactions. The service selects a stronger proofing workflow than a standard content-reading signup.

### Recommended Flow

1. The customer views disclosures on purpose, collected data, and alternative methods.
2. The app creates a proofing transaction with a random ID, tenant, purpose, TTL, and dedicated challenge.
3. The customer photographs an accepted document type.
4. The system checks quality, OCR, structure, consistency, and tampering indicators.
5. If chipped/eID, it reads data and verifies signatures/issuer per trust policy.
6. The customer completes a selfie/video challenge; the system evaluates face match, PAD, and capture integrity.
7. Required fields are checked against authoritative sources under permitted legal basis.
8. The decision engine evaluates signals; unclear cases route to a reviewer rather than auto-flagging fraud.
9. Upon passing, the backend binds the outcome to a new principal or verified record, checking for duplicates/collisions.
10. The customer enrolls a passkey/MFA in a separate transaction; the server verifies credential binding and creates an initial session per policy.
11. The system logs minimal audit metadata, applies retention to images/videos, and sends registration notifications.

### Cases to Handle

- **Clear document photo but selfie mismatch:** do not create account; route to review or alternative method.
- **OCR succeeds but authenticity checks fail:** never treat OCR as proof; reject or request different evidence.
- **Replayed video:** challenge/transaction binding and PAD must detect; do not issue principal.
- **Data source outage:** never assume pass; move to pending/retry/review per policy.
- **User has valid document but incompatible camera:** provide a controlled alternative channel.
- **Duplicate proofing result submission:** one-time transactions and idempotency prevent duplicate principals/credentials.

## 15. Acceptance Criteria and Testing

| Scenario | Expected Outcome |
| --- | --- |
| Valid document from accepted issuer | Validation passes per policy; still must complete person verification if required |
| OCR extracts data from forged photo | Do not auto-conclude document is real; authenticity checks/review decide |
| Expired or unsupported document | Reject or request different evidence per policy |
| Invalid chip/eID signature or untrusted issuer | Reject electronic evidence |
| Selfie matches but PAD fails | Do not mark proofing successful |
| Old video/challenge replayed | Rejected because challenge/transaction/nonce is expired or used |
| Video injected via fake capture path | Integrity/PAD signals handled per policy; never rely on client flags |
| Forged proofing vendor callback | Server rejects due to invalid signature/issuer/transaction binding |
| Duplicate proofing results sent concurrently | Only one transaction completes; never create two principals |
| Two profiles have conflicting identity data | Route to review or reject; never auto-merge accounts |
| Data source unresponsive | Pending/retry/review state; never assume success |
| Reviewer overrides result | Requires reason, actor, timestamp, policy, and audit; dual control if needed |
| User cannot perform standard liveness challenge | Alternative method and support workflow available |
| Biometric data exceeds retention period | Deleted per policy, including applicable replicas/vendors/backups |
| Proofing succeeds but credential enrollment fails | Never grant half-baked sessions/credentials; keep consistent transaction state |
| Account identified as fraudulently proofed | Disable principal, revoke scoped credentials/sessions/tokens, preserve needed audit |

### Operational Metrics

Track proofing completion rate, retry rate, estimated false acceptance/false rejection from reviews and appeals, human review escalation rate, turnaround time, replay/document fraud detection rate, vendor error rate, binding collision rate, and retention deletion timing. Disaggregate appropriately by device/conditions and user groups while minimizing sensitive data collection.

Do not optimize solely for automated acceptance rate. Boosting pass rates by lowering PAD thresholds or skipping verification invites fraud; cutting fraud by rejecting too many legitimate users is also a quality and accessibility failure.

## 16. Self-Check Exercise

A platform allows opening accounts to store health records and share documents with doctors. Users can register remotely using an ID document, selfie, and phone number. After registration, they sign in with a passkey.

Tasks:

1. Distinguish identity resolution, evidence validation, identity verification, and authentication in this flow.
2. List the required evidence and which sources can verify each attribute.
3. Explain why successful OCR and high face match are insufficient to conclude proofing passed.
4. Design controls against document forgery, replay, deepfakes, and camera injection.
5. Describe how to bind the proofing transaction to the principal, tenant, and passkey enrollment.
6. Define what data to store, retention, reviewer permissions, and handling of deletion requests.
7. Propose alternative methods for users without NFC/camera-capable devices or unable to perform challenges.
8. Write at least six test cases covering forged callbacks, replay, duplicate binding, false rejection, and deprovisioning.

**Evaluation hints:** A strong answer separates the proofed identity from the login credential, states sources and limits of each piece of evidence, defines clear trust boundaries, resists replay/injection, enforces privacy controls, and provides review/appeal paths. Never conclude a person is fraudulent solely from a low biometric score.

---

**Remember:** Remote identity proofing determines whether an individual is who they claim to be through evaluated evidence and sources. Separate **resolution, evidence validation, identity verification, decision, and account binding**; combine documents/trusted sources with risk-based person verification; treat PAD, liveness, and capture integrity as bounded layers; protect biometric data; and separate proofing assurance from subsequent login MFA/authenticators.
