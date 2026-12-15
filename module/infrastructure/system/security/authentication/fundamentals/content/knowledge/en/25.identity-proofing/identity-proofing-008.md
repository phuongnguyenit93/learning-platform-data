# Evaluating Assurance Levels

> **Chapter:** Identity proofing  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Evaluating the assurance level of identity proofing workflows, evidence quality, linking the applicant to the claimed identity, assurance levels, fraud risks, and decisions to accept or require supplemental checks.

## 1. What Is Assurance Level in Identity Proofing?

**Identity proofing** is the process of collecting and evaluating evidence to determine whether an applicant is actually the individual they claim to be. The process can be performed when creating an account, issuing a credential, opening a financial service, granting access to sensitive data, or establishing a relationship with an organization.

**Assurance** describes the degree of confidence a system has grounds to place in the proofing outcome. This level depends on evidence source quality, how documents/attributes are checked, how strongly the applicant is linked to the claimed identity, resistance to forgery, and residual risk.

For example, a person applying for a remote bank account submits an ID photo and a selfie video. Simply receiving both files does not automatically prove identity. The system must still evaluate whether the document is real and current, whether data matches trusted sources, whether the person in the video connects reasonably to the document, whether there are signs of fake media, and whether the workflow is strong enough for the type of account being opened.

Assurance is not a number derived merely from document counts. Two copies of the same source do not form two independent pieces of evidence; an official-looking yet unverifiable document is not necessarily more trustworthy than an authoritative electronic source.

### Learning Outcomes

After this lesson, learners can:

- Distinguish identity proofing from authentication and authorization.
- Analyze evidence quality and issuing-source trustworthiness.
- Explain the resolution, validation, and verification steps.
- Distinguish IAL from AAL and FAL in assurance models.
- Select proofing workflows proportional to the consequences of mis-verification.
- Assess risks of remote proofing, biometrics, forgery detection, and manual review.
- Design auditable decisions for acceptance, rejection, escalation to supplemental checks, and appeals handling.

## 2. Distinguishing Proofing, Authentication, and Authorization

These three activities address three different questions:

| Activity | Question | Example |
|---|---|---|
| **Identity proofing** | Is the registrant who they claim to be? | Checking documents, data sources, and linking the real person to a profile |
| **Authentication** | Does the accessing user control the registered credential? | Signing in with a passkey, password, and MFA |
| **Authorization** | What is the authenticated identity allowed to do? | Checking permissions to view records or approve transactions |

A good proofing workflow does not guarantee all future logins are performed by the right person. Credentials can be stolen after proofing. Conversely, a phishing-resistant passkey proves strong credential control, yet by itself does not prove the registrant's legal name or address.

~~~mermaid
flowchart TD
    A["Applicant claims identity"] --> B["Identity proofing"]
    B --> C{"Sufficient evidence and linkage?"}
    C -->|"No"| D["Supplement / manual check / reject"]
    C -->|"Yes"| E["Create or confirm account"]
    E --> F["Enroll authenticator"]
    F --> G["Authentication on access"]
    G --> H["Authorization by resource and action"]
~~~

Proofing typically occurs early in the account lifecycle, though it may need repeating on material identity changes, high-risk account recovery, or fraud indicators. Never confuse re-authenticating with a passkey with re-proofing legal identity.

## 3. Core Steps: Resolution, Validation, and Verification

A proofing workflow can be modeled as three related activities:

| Step | Objective | Key Question |
|---|---|---|
| **Identity resolution** | Determine that the claimed profile/identity can be distinguished within the needed scope | Are attributes sufficient to locate the right record and distinguish from others? |
| **Evidence/attribute validation** | Check that evidence and attributes are real, valid, current, and from trusted sources | Is this document/attribute authentic and trustworthy? |
| **Identity verification** | Link the applicant to the checked identity or evidence | Is the person before the system the person represented in the evidence? |

### Identity Resolution

Resolution collects and matches attributes like name, DOB, address, or identifier to find the right record. The goal is avoiding mistaking two people with similar names or creating multiple profiles for one person when policy requires a single identity.

Resolution must handle spelling differences, name changes over time, diacritics vs. plain text, differing name structures, local date formats, and missing data. Never auto-reject solely because an entered name has different diacritics from a data source if it can be verified using other attributes.

### Evidence and Attribute Validation

Validation evaluates the authenticity and trustworthiness of documents or data:

- Was the document issued by an accepted agency/entity?
- Is the document still valid, unrevoked, and not reported lost?
- Is data on the document consistent and free of editing indicators?
- Is the electronic source authoritative, up-to-date, and accessed over an authenticated channel?
- Are attributes fit for the intended purpose and scope?

### Identity Verification

Verification checks whether the applicant has a sufficiently strong tie to the claimed identity. It can use in-person matching, supervised video, biometric checks, or another workflow depending on risk level.

A valid document does not prove its holder is the named subject. Conversely, successful facial recognition does not confirm the document submitted is genuine. Validation and verification must be evaluated separately and then combined.

## 4. Evaluating Evidence Quality

Not all evidence carries equal value. Evidence can be evaluated across dimensions:

| Dimension | Meaning | Indicators to Examine |
|---|---|---|
| **Issuing source** | Who created and takes responsibility for the evidence? | Competent authority, recognized organization, official data source |
| **Authenticity** | Can it be proven the evidence is un-forged and unaltered? | Digital signatures, chips, security checks, direct verification with source |
| **Currency** | Is the data still accurate at the time of use? | Expiration date, revocation status, sync timestamp |
| **Attribute accuracy** | Do attributes match the person and verification purpose? | Name, DOB, identifier, address |
| **Binding to applicant** | Does it prove the applicant is linked to the evidence? | In-person matching, presence check, source verification |
| **Forgery resistance** | How easily can fraudsters fabricate or alter the evidence? | Anti-counterfeit quality, verification channel, process controls |
| **Independence** | Is the evidence truly independent from other evidence? | Distinct sources, collection methods, and underlying secrets |
| **Scope of use** | Is the evidence suitable for the purpose and jurisdiction? | Service type, audience, validity window, applicable regulations |

### Authoritative Sources vs. Self-Asserted Sources

Data sources managed by competent authorities can provide higher confidence than a self-filled registration form, yet that depends on source verifiability, freshness, data coverage, and lawful access rights.

For example:

- An attribute confirmed directly via an issuing agency's API over a controlled channel and access rights.
- A document verifiable via security features or electronic data.
- An uploaded scan that cannot be checked against the issuing source.
- A self-asserted answer in a form.

Do not label something "trustworthy" merely based on clean formatting or an agency logo on an image. Verify the source and collection method.

### Multiple Pieces of Evidence Do Not Mean Independent Sources

Suppose an applicant submits a document photo, a PDF of the same document, and a screenshot from an app storing that PDF. That may be three files, yet only one source of information. If the origin is forged, all three fail together.

Assess independence by asking whether one error or fraudulent act could corrupt multiple pieces of evidence simultaneously. Two sources copying from one underlying database are not necessarily independent.

## 5. Identity Assurance Level: IAL

In assurance frameworks like NIST Digital Identity Guidelines, **Identity Assurance Level (IAL)** describes the assurance level of the proofing process and binding a person to a claimed identity. IAL focuses on the trustworthiness of the established identity.

IAL is not a blanket quality score for the entire system. It does not by itself describe password strength, passkey strength, or how an app signs assertions.

### Understanding IAL Levels by Goal

Standard editions and implementation profiles may specify different detailed requirements. Conceptually:

| Assurance Level | High-Level Objective | Considerations |
|---|---|---|
| **IAL1** | Risk of a false claimed identity is relatively low; proofing may be minimal per applicable profile | Low-sensitivity services needing no strong legal identity establishment |
| **IAL2** | Stronger evidence and identity binding required, with attribute/source checks per profile | Services needing clear confidence in the user's identity |
| **IAL3** | High proofing level, strict verification workflow, and tighter direct controls per applicable profile | Cases with severe impersonation consequences or specific legal mandates |

This table illustrates differences in goals; **it is not a complete list of implementation requirements or a substitute for standards**. When claiming compliance with an IAL, map against the exact NIST edition/profile, evidence types, procedures, staff controls, remote/in-person methods, and applicable audit mandates.

### IAL Is Neither AAL nor FAL

| Level | What Does It Measure? | Example Question |
|---|---|---|
| **IAL — Identity Assurance Level** | Confidence in the proofed identity | Is this person who they claim to be? |
| **AAL — Authenticator Assurance Level** | Assurance of the authentication process | Does the accessing user control a suitable authenticator? |
| **FAL — Federation Assurance Level** | Assurance of assertion/token transmission in federation | Is federation proof protected and delivered to the RP properly? |

An account can be proofed at a high level yet the user signs in with a weak password, making AAL low. Someone with a strong passkey may achieve good authentication while initial legal identity remains unproofed. A properly signed assertion where the RP fails to validate the audience can also weaken federation.

Never sum IAL, AAL, and FAL into a single number. They measure distinct risks within the same system.

## 6. Choosing Proofing Level Based on Risk

Not every service needs documents and biometrics. Proofing workflows should be proportional to the consequences of accepting a false identity.

Evaluate at minimum:

1. **Protected assets:** which data, funds, access, or benefits attach to the account?
2. **Consequences of impersonation:** what are the financial, privacy, safety, or legal damages?
3. **Attacker motivation and capability:** how much can fraudsters gain and how sophisticated can forged evidence be?
4. **Target users:** do users hold standard documents, modern devices, stable connectivity, and workflow accessibility?
5. **Post-proofing mitigations:** can transactions be capped, held pending extra verification, or accounts revoked?
6. **Legal obligations:** do industry and operating jurisdictions impose specific mandates?

### Illustrative Decision Matrix

| Service | Consequence of Mis-Verification | Potentially Appropriate Proofing Direction |
|---|---|---|
| Public content viewing account | Low | Minimal collection; document proofing likely unnecessary |
| Forum account with posting rights | Low to medium | Contact verification or signals aligned with abuse risk |
| Internal employee portal | Medium to high | Grounded in authoritative HR sources and onboarding workflows |
| E-wallet or financial account | High | Proofing per legal mandates, anti-forgery, and fraud controls |
| Critical infrastructure admin account | Very high | Strict identity establishment, independent approvals, strong credentials |

Examples do not replace legal analysis or organizational risk assessment. Never mechanically pick the highest proofing level for every service: over-collection heightens data risks and excludes legitimate users.

## 7. In-Person vs. Remote Proofing

### In-Person

The applicant presents evidence before staff or a controlled intake point. Staff can inspect documents, compare the live person, and follow guided procedures.

Strengths:

- Direct observation of documents and the applicant.
- Ability to use specialized document-inspection hardware.
- Opportunity to resolve discrepancies or questions on the spot.

Limitations:

- Staff can be deceived by forged documents or coerced.
- Quality depends on training, equipment, and procedures.
- Physical locations may be inaccessible to remote users or people with disabilities.
- Insider and collusion risks still exist.

### Remote

The applicant submits electronic data or verifies via an app/video. Workflows can combine document checks, data sources, selfies, presence checks, and device signals.

Strengths:

- Reaches users across many locations.
- Automated checks and auditable evidence recording are feasible.
- Reduces reliance on physical intake points.

Limitations:

- Photos/videos can be edited, replayed, or generated with spoofing tech.
- Devices, cameras, lighting, and connectivity affect quality.
- Malware or remote-control tools can interfere with the flow.
- IP/device signals can be inaccurate or introduce bias.
- Users lacking documents or compatible devices may be wrongly excluded.

Neither method is automatically trustworthy merely because it is in-person or remote. Assurance depends on the totality of evidence, controls, and procedures under the chosen profile.

## 8. Biometrics and Presence Checks

Biometrics such as face, fingerprint, or voice can assist linking an applicant to a document or confirming user presence. However, biometrics have limitations and should not be treated as standalone identity proof in all situations.

### Face Match and Liveness

- **Face match:** comparing facial features in a photo/video against a reference photo.
- **Liveness/presentation attack detection:** detecting printed photos, screen playbacks, masks, or fake sensor presentations.
- **Remote presence check:** evaluating live interaction in a remote session under a defined workflow.

A high face match score does not prove the document is real, nor guarantee the person appearing is free from coercion. Liveness detection can be bypassed and carries false-rejection rates. Performance must be evaluated under real usage conditions, across varied user groups, and against relevant attacks.

### Do Not Equate Biometric Verification with Proofing

A fingerprint unlocking a phone usually proves the user passed the device's local unlock mechanism. It does not by itself prove what legal name that person holds. A passkey may use local biometrics to authorize private-key usage; the RP receives cryptographic proof without needing raw biometric samples.

### Biometric Privacy and Safety

- Collect biometrics only with clear basis and necessity.
- Prefer local processing or disclosure-minimizing mechanisms where appropriate.
- Never retain raw photos/samples longer than needed.
- Protect templates, matching data, and liveness results as sensitive data.
- Maintain alternative methods for users unable to use biometrics.
- Never allow a standalone biometric outcome to automatically unlock all high-value privileges.

Biometrics is unlike passwords: users cannot easily change their face or fingerprints when data leaks.

## 9. Fraud Risks in Proofing

Attackers can target every stage of the workflow:

| Attack | Target | Example Controls |
|---|---|---|
| Forged or altered documents | Bypass validation | Security feature checks, issuing sources, and electronic data |
| Synthetic identity | Combine real and fake data to invent a nonexistent person | Cross-checking multiple independent sources, history, and consistency checks |
| Identity theft | Use another person's real identity | Verification binding the applicant to the evidence |
| Photo/video replay | Reuse previously captured media | Random challenges, session checks, and replay detection |
| Deepfake / injection | Replace or inject camera streams | Device controls, injection detection, and multi-signal evaluation |
| Social engineering | Trick staff or users into bypassing workflows | Standardized support scripts, approvals, and training |
| Insider fraud | Staff intentionally approving bad applications | Separation of duties, auditing, and sample inspections |
| Account farming | Creating many fake accounts | Duplicate analysis, rate limits, and abuse controls |
| Coercion | Real person forced to complete proofing | Safe support mechanisms and exception workflows |
| Data-source compromise | Exploiting tampered or compromised lookup sources | Channel authentication, source monitoring, and independent checks |

### Do Not Rely on a Single Risk Signal

IP address, location, device type, interaction speed, or anomalies can help detect fraud yet are not conclusive evidence of a fake identity. Legitimate users may use VPNs, older devices, public networks, or assistive tech.

Combine multiple signals with authoritative evidence and impact severity. When signals conflict, route to supplemental checks rather than automatically concluding fraud without basis.

## 10. Holistic Evaluation and Proofing Decisions

A proofing decision should explicitly record:

- Which identity/attributes were verified.
- Which evidence and sources were used.
- Which validation and verification steps completed.
- The applied assurance level/profile.
- Residual risks and accepted exceptions.
- Person or system accountable for the decision.
- Timestamp, workflow version, and required audit data.

### Possible Outcomes

| Outcome | When to Use | Action |
|---|---|---|
| **Accept** | Evidence meets requirements, residual risk within threshold | Finalize proofing and proceed to authenticator enrollment |
| **Step-up / additional evidence** | Partially missing evidence or signals needing extra checks | Request an additional independent source/step |
| **Manual review** | Automation lacks sufficient basis, data has exceptions, or specialist needed | Route case via controlled queue and review workflow |
| **Pending** | Waiting on verification source or applicant to complete a step | Hold in restricted state without excess privileges |
| **Reject** | Evidence fails or risk is unacceptable | Reject per procedure, explain appropriately, and allow appeals where needed |

Never turn a single vendor's score into the sole decision without understanding datasets, thresholds, error rates, and applicability conditions. Organizations must know which cases auto-reject, who can override, and how overrides are logged.

### False Accept vs. False Reject

- **False accept:** the system accepts someone who is not the rightful subject. Can lead to identity theft, fraud, or unauthorized access.
- **False reject:** the system rejects a legitimate user. Can deprive users of service access or force extra data disclosure.

Design must balance both error types by consequence while providing support and appeal paths. Never optimize an aggregate accuracy rate while ignoring groups disproportionately impacted.

## 11. Manual Review and Exception Governance

Manual review is helpful when documents are hard to read, names mismatch due to legal changes, data sources are temporarily unreachable, or automation spots anomalies. However, staff also form part of the trust boundary.

Required controls:

1. Consistent decision guidelines and scenario examples.
2. Training on documents, forgery, social engineering, and privacy.
3. Separation of duties for high-value profiles.
4. Second-person approval for overrides or special exceptions.
5. Auditing of viewers, editors, and decision-makers.
6. Restricting ability to download or copy sensitive data.
7. Appeals channels and workflows to correct faulty data.

Never let support staff bypass proofing simply because a caller knows a few personal details. Information may be found online or leaked from earlier data breaches.

## 12. Privacy, Fairness, and Accessibility

Proofing may require highly sensitive data: document images, addresses, DOBs, facial videos, biometrics, or government data. Collecting more does not equate to higher assurance.

### Data Minimization

- Collect only attributes needed for the verification purpose.
- Define which data must be stored versus checked and discarded.
- Set retention periods and copy-deletion rules.
- Encrypt in transit and at rest; limit access rights.
- Keep document photos, biometrics, or ID numbers out of routine logs.
- Restrict sharing proofing data with vendors; define processing roles and responsibilities.

### Fairness and Accessibility

A workflow supporting only documents from certain countries, newer cameras, or specific physical actions can exclude legitimate users. Cases to address:

- Older adults or people with disabilities.
- People with appearance changes, distinct facial traits, or unable to use a camera.
- People lacking standard documents or awaiting re-issuance.
- People in low-bandwidth areas or lacking compatible devices.
- Names with varied structure, diacritics, transliteration, or spelling.
- Users needing language support or assistive technology.

Provide alternative methods with commensurate control, in-person support, or audited exception workflows. Alternative methods must not become an easier path for attack.

### Evaluating Proofing Vendors

If using third-party services, understand:

- Vendor data sources and access rights.
- False accept/false reject rates and measurement methodology.
- Performance across diverse user groups and device conditions.
- Handling of photos/videos, biometric templates, and stored data.
- Decision explainability, auditing, and appeals support.
- Incident notification, data deletion, and vendor-transition mechanisms.

Never treat certifications or benchmark scores as proof a system fits every context. Evaluate against real use cases and operating conditions.

## 13. Proofing and the Identity Lifecycle

Initial proofing is a milestone in the identity lifecycle, not a permanent guarantee that every attribute remains accurate.

Events that may require re-checking:

- Legal name or identifier changes.
- Document expiration or revocation.
- Changes in employee, customer, or representative status.
- Account recovery via high-risk flows.
- Signs of synthetic identity or identity takeover.
- Organization/tenant changes or account ownership transfer.
- New legal mandates or policies.

### Re-Proofing Is Not Re-Login

Re-authenticating with a passkey confirms the user controls the registered authenticator. Re-proofing re-checks the underlying identity or foundational attributes. Both may be triggered by the same event, yet neither replaces the other.

For example, someone changing a recovery phone number does not necessarily need full document re-proofing if phone verification is strong enough. However, if signs indicate an account was created with a fake identity, the system may need to re-evaluate the original evidence.

### Separating Proofing Data from Login Data

Document photos and proofing outcomes typically have different storage/access requirements than session IDs or password verifiers. Separate data stores and permissions so a flaw in a login service does not automatically expose entire proofing dossiers.

## 14. Practical Scenario: Opening a Financial Account Remotely

**Context:** A financial app allows customers to open accounts from a phone. Consequences of misidentifying someone are high, yet the workflow must support users across diverse locations and devices.

### Proofing Design

1. Explain purpose and required data before starting.
2. Collect minimal attributes for resolution and select lawful matching sources.
3. Receive identity evidence matching policy-accepted types.
4. Validate documents via security features and suitable verification sources.
5. Verify the link between the applicant and evidence using an evaluated remote workflow.
6. Analyze fraud signals without making decisions solely on IP or a single face score.
7. Route unclear cases to manual review or an alternative channel.
8. Record decision, sources, workflow version, and timestamp.
9. Establish the account and enroll authenticators only after proofing passes.
10. Apply appropriate authentication and authorization for subsequent uses.

### Sample Evaluation Table

| Component | Question | Assumed Result |
|---|---|---|
| Resolution | Do attributes identify the right profile? | Matches one record in an accepted source |
| Validation | Is the document genuine and valid? | Mandatory checks pass |
| Verification | Is the applicant connected to the document? | Passes evaluated workflow |
| Fraud signals | Any replay or forgery signs? | No signals exceed threshold; residual risk recorded |
| Accessibility | Does the user need an alternative method? | Assisted option available when camera fails requirements |
| Decision | Does the flow satisfy the selected profile? | Accept or manual review per rules, not a single aggregate score |

### If the Document Is Valid but Face Does Not Match

Do not auto-conclude fraud from a single failed match. Causes may include lighting, camera, appearance changes, image quality, or technical faults. The system can allow bounded retries, request an alternative method, or route to manual review. If independent forgery evidence exists, follow incident procedures.

### If the User Lacks a Suitable Smartphone

Provide controlled alternatives such as intake points, supervised support-channel verification, or another approved document workflow. Never silently lower assurance requirements merely to raise completion rates.

## 15. Testing and Measuring Proofing Quality

Testing should evaluate both fraud detection capability and impact on legitimate users.

| Test | Expected Outcome |
|---|---|
| Expired document | Not accepted as a valid document |
| Document with tampering signs | Routed to extra checks or rejected per policy |
| Verification source unreachable | Never assumed passing; moved to pending/fallback |
| Attributes conflict between two sources | Handled per precedence rules and manual review |
| Two pieces of evidence from same origin | Not counted as two independent sources |
| Replayed photo/video | Anti-replay controls detect or require supplemental step |
| Low biometric score due to photo quality | Fair retry/fallback available, not auto-labeled fraud |
| Subject shares similar name with someone else | Resolution avoids mis-merging records |
| Staff overrides decision | Requires reason, approval, and audit |
| Data source faulty or stale | Pending status and alert, never blindly accepted |
| Unauthorized access to proofing data | Blocked and audited |
| User appeals decision | Re-review workflow by authorized personnel exists |
| Document or key attribute changed | Triggers re-check per policy |
| High-risk account recovery | Does not rely solely on a single easily spoofed factor |

### Metrics to Monitor

- Proofing completion rate by method and device group.
- False accept/false reject rates under suitable independent evaluation.
- Manual review escalation rate and turnaround time.
- Rate of appeals upheld upon review.
- Rate of fraud detected after accounts open.
- Error rate from data sources or vendors.
- Time to revoke/adjust accounts after mis-detection.
- Outcome disparities across user groups and accessibility conditions.

Metrics must be interpreted in context. Low rejection rates do not mean good proofing if the system accepts many fake identities; high fraud detection is also flawed if false rejections spike sharply.

## 16. Assurance Evaluation Checklist

- [ ] Proofing purpose, identity/attributes to verify, and error consequences are clear.
- [ ] Resolution, validation, and verification are separated.
- [ ] Authoritative evidence sources and verification channels are checked.
- [ ] Documents/attributes are evaluated for authenticity, currency, accuracy, and scope.
- [ ] The applicant is linked to evidence via a suitable workflow.
- [ ] Independence of multiple evidence items is evaluated; file counts are not treated as independent sources.
- [ ] IAL/profile is chosen by risk and applicable standard edition.
- [ ] IAL, AAL, and FAL are distinguished; never collapsed into one metric.
- [ ] Remote/in-person proofing has an appropriate threat model and controls.
- [ ] Biometrics/liveness are evaluated for false accept, false reject, spoofing, and accessibility.
- [ ] Risk signals do not automatically replace authoritative identity evidence.
- [ ] Clear accept, pending, step-up, manual review, and reject decisions exist.
- [ ] Separation of duties, auditing, and approvals exist for overrides.
- [ ] Appeals mechanisms and alternative methods exist for legitimate users.
- [ ] Minimal data collection/storage, restricted access, and retention limits are enforced.
- [ ] Re-proofing, attribute update, and offboarding workflows exist.
- [ ] Fraud detection, false rejects, privacy, and fairness impacts are tested.

## Takeaways

Evaluating assurance in identity proofing means assessing whether evidence and procedures provide sufficient grounds to link the applicant to their claimed identity. Separate **resolution** (finding the right profile), **validation** (checking evidence/attributes), and **verification** (linking the real person to the identity).

IAL addresses identity assurance; AAL addresses authentication assurance; FAL addresses federation assurance. Choose proofing levels based on consequences of mis-verification, quality and independence of evidence sources, fraud risks, privacy, and accessibility. Proofing outcomes do not replace subsequent authentication, and sound decisions must be explainable, auditable, and reviewable.
