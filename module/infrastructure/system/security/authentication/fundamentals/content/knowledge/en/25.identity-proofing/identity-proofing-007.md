# Proofing Risk — Assessing and Controlling Risk in Identity Proofing

A financial service allows customers to open accounts remotely. Registrants upload a document photo, capture their face, and complete a liveness check. The system may read the document, match the face, and verify a live operator before the camera. Yet fraudsters can still use stolen documents, synthetic identities, deepfake videos, compromised devices, or someone else's real information. Consequently, a technical "pass" does not automatically mean identity-impersonation risk has been eliminated.

**Proofing risk** is the risk that a system accepts a false identity claim, binds evidence to the wrong person, or creates an account with lower assurance than the service requires. Risk assessment must consider the protected assets, consequences of misidentifying a person, evidence types, collection methods, verification sources, fraud feasibility, recovery channels, and controls. This is part of identity proofing—the process of establishing that the registrant corresponds to the claimed identity.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, this lesson helps learners analyze risk in in-person and remote identity proofing, distinguish identity proofing from authentication, assess evidence and risk signals, design step-up/manual review, protect privacy, and handle insufficient evidence. The goal is to produce decisions that are explainable, auditable, and proportional to the consequences of misidentification.

## 1. Identity Proofing and Authentication Answer Two Different Questions

Identity proofing occurs when establishing or confirming the link between a person and a claimed identity. Authentication occurs when that person returns and proves they control a registered authenticator.

| Activity | Question | Example |
| --- | --- | --- |
| **Identity resolution** | Which identity is this person claiming? Can they be distinguished from others? | Collecting name, DOB, address, or identifier |
| **Evidence validation** | Is the evidence genuine, valid, current, and of the right type? | Checking documents, digital signatures, issuing sources, or verification data |
| **Identity verification** | Is the registrant the subject described by the evidence? | Matching the person to the document photo or verifying via a trusted source |
| **Proofing decision** | Are the evidence and controls sufficient at the required assurance? | Accept, request supplement, route to review, or reject |
| **Enrollment** | Bind an authenticator to the proofed account | Registering a passkey, security key, or MFA |
| **Authentication** | Does the returning user control the registered authenticator? | WebAuthn assertion, client certificate, password and MFA |
| **Authorization** | Does the authenticated subject have permission for this action? | Checking role, tenant, account status, and resource permissions |

A passkey can prove the user controls a private key registered to an RP; it does not by itself prove the user is the person named on a document. Conversely, strong identity proofing does not prove subsequent sign-ins are performed by that same person. The system must manage both lifecycles and never use one step's outcome in place of the other.

~~~mermaid
flowchart TD
    A[Registrant claims identity] --> B[Resolution: distinguish subject]
    B --> C[Collect evidence and attributes]
    C --> D[Validation: check evidence]
    D --> E[Verification: link person to identity]
    E --> F[Evaluate risk and assurance]
    F -->|Qualified| G[Proofing decision and audit]
    F -->|Need more evidence| H[Step-up or manual review]
    F -->|Unverifiable / fraud| I[Reject or hold pending]
    G --> J[Authenticator enrollment]
    J --> K[Authentication and lifecycle]
~~~

Steps can span multiple channels and need not be strictly linear. Each conclusion requires its evidence source, timestamp, trust level, scope, and recorded decision.

## 2. Modeling Proofing Risk

Before picking OCR, liveness, or database-lookup technologies, define the risks requiring control. A qualitative model can examine:

- **Impact:** consequences if the system accepts the wrong identity or wrongly rejects a legitimate person.
- **Likelihood:** probability of fraud within the specific user group, channel, and context.
- **Exposure:** value of the account, privileges, transactions, and data accessible post-proofing.
- **Detectability:** ability to spot errors before or after account provisioning.
- **Recovery cost:** damage and cost of remediation when an account is mis-issued or compromised.

A qualitative matrix is a good starting point, but avoid turning a simple score multiplication into an automated decision for every case. Low-probability, high-impact risks may still demand strong controls. Likewise, an anomalous signal does not mean the registrant is fraudulent.

### 2.1. Identifying Assets and Consequences

| Asset / Capability Post-Proofing | Consequences of Misidentification | Example Controls |
| --- | --- | --- |
| Account reading public content | Spam, service abuse, or minor personal-data impact | Email/phone verification, rate limiting, abuse detection |
| Personal profile with sensitive data | Data breach, account takeover, info tampering | Stronger proofing, phishing-resistant authenticators, tight recovery |
| Financial or payment account | Monetary fraud, legal liability, and major losses | Trusted evidence, independent checks, risk review, transaction controls |
| Administrative account | System takeover, broad permission and data changes | High proofing assurance, approvals, hardware-backed authenticators |
| Employee / workload identity | Internal, data, and infrastructure access | HR/device/workload sources, PKI, or governed identity lifecycle |
| Account used to issue credentials to others | Propagating bad identities across many accounts | Separation of duties, auditing, and approver verification |

Risk also depends on what the account can do once created. If proofing grants only a restricted account, initial controls may differ from an account permitted to transfer funds, change recovery, or grant privileges to others. Proofing decisions must tie to intended use and assurance levels, not merely a generic "verified" label.

### 2.2. Threat Actors and Capabilities

Threat models should articulate what attackers can do:

1. **Individual impersonators:** using forged documents, stolen info, or someone else's photos.
2. **Synthetic identity users:** combining real and fake data to build a plausible-looking profile that corresponds to no legitimate person.
3. **Leaked-data exploiters:** possessing a victim's name, DOB, address, ID number, or security answers.
4. **Remote-channel attackers:** tampering with cameras, emulating devices, replaying photos/videos, using deepfakes, or hijacking sessions.
5. **Insider abusers:** staff bypassing checks, altering results, or colluding with registrants.
6. **Recovery-channel hijackers:** abusing help desks, email, SIMs, or attribute-change workflows to take over accounts.
7. **Vendor-integration exploiters:** abusing third-party verification APIs/sources or forging responses across weak integrations.

Explicitly document which devices, documents, networks, emails, phones, data sources, or staff an attacker may control; from there, identify which controls genuinely raise the cost of attack.

## 3. Evidence: Identity Proofs and Their Limits

Identity evidence may be government-issued documents, digital certificates, data from trusted sources, existing account info, or physical evidence. Evidence value depends on issuer, forgery resistance, validity status, collection method, and independent verifiability.

| Evidence Group | Examples | Points to Evaluate |
| --- | --- | --- |
| Official documents | Passport, national ID, driver's license | Issuing authority, security template, expiry, status, photo, and attributes |
| Digital credentials | Digital certificates, signed credentials, verifiable QR | Chain, issuer, signature, revocation, audience/purpose, and binding |
| Authoritative sources | Registry designated by law or organization | Access rights, freshness, data coverage, quality, and audit |
| Channel possession proof | Email or phone receiving OTP/link | Proves channel control at that moment only; does not prove identity alone |
| Presence evidence | Live video, liveness, or in-person check | Resistance to replay/deepfakes, device, quality, and limitations |
| Account-linkage evidence | Managed corporate account, HR record, or sponsor | Source trustworthiness, issuance workflow, and conflicts of interest |
| Social/support evidence | Referrals, help desk, manager confirmation | Independence, social-engineering susceptibility, and auditing |

### 3.1. Evaluating Evidence by Properties

Each evidence type should be described by at least:

- **Issuer/source:** who created or attested to the evidence?
- **Authority:** does the source have authority for the attribute being verified?
- **Authenticity:** can genuineness and integrity be verified?
- **Validity:** is the evidence current, unrevoked, and un-superseded?
- **Binding:** how is the evidence bound to the registrant?
- **Freshness:** when was the data updated?
- **Purpose:** what was the evidence issued to prove, and is it valid for this proofing?
- **Fraud resistance:** how easily can an attacker forge, alter, replay, or trade the evidence?
- **Privacy:** which attributes are collected, and can data be minimized or verification results stored instead of copies?

A sharp document photo only proves the system can read the image. It does not by itself prove the document is genuine, valid, or belongs to the person holding the phone. A successful email OTP only proves the person received the code at check time; it cannot serve as independent proof of legal name.

### 3.2. Evidence Strength and Independence

More evidence does not automatically create higher assurance. If all evidence comes from one compromised source, it can fail simultaneously. For example, name, DOB, address, and phone number all come from one leaked dossier; checking all four attributes does not yield four independent pieces of evidence.

Examine:

- **Independence:** do the pieces of evidence have independent sources and verification mechanisms?
- **Correlation:** can a single attack forge all of them at once?
- **Coverage:** which attributes does the evidence prove and which remain missing?
- **Assurance ceiling:** is the overall strength capped by the weakest link or collection channel?

Do not linearly add points across correlated signals. One authoritative verification source can outweigh many self-asserted fields; conversely, an authoritative source that is stale or accessed without lawful authority is also insufficient.

## 4. Resolution, Validation, and Verification

These three activities must remain separated to avoid mistaking an OCR output for an identity conclusion.

### 4.1. Identity Resolution

Resolution locates or identifies the record the registrant claims. Depending on the service, attributes may include name, DOB, address, ID number, organization, or employee ID. Determine:

- Can this person be distinguished from others?
- Are attributes consistent across sources?
- Are there duplicate or conflicting records?
- Are there indicators of synthetic identity or recycled data?
- Is querying the source lawful and aligned with purpose?

Resolution does not prove the registrant is present or controls that identity. It merely identifies the record to verify.

### 4.2. Evidence Validation

Validation checks whether evidence is genuine, valid, current, and fit for purpose. For example:

- Reading the machine-readable zone (MRZ) and checking checksums for supported documents.
- Checking digital signatures and certificate chains of electronic credentials.
- Verifying QR or reference codes against issuer endpoints over configured channels.
- Checking document expiration, status, and security data from suitable sources.
- Detecting photo edits, abnormal fonts, spliced layers, or conflicting data.

OCR only extracts data; it is not full validation. Checksum verification only proves certain fields conform structurally; fake data can still be crafted with valid checksums. Digital signatures require verifying the right issuer, chain, purpose, validity period, and revocation status.

### 4.3. Identity Verification

Verification links the registrant to the claimed identity. Methods can include:

- In-person inspection of the document and holder by trained staff.
- Direct face matching against the evidence photo, with proper lawful basis and controls.
- Verification via an authoritative source or subject-bound credential.
- Verification via a trusted organizational process, such as an accountable HR/sponsor.

Biometric matching is a bounded method, not absolute truth. Results depend on camera quality, lighting, face angle, age, device, algorithm, and user group. Liveness can mitigate some replay presentation attacks, yet does not prove the document is real or the account is not a synthetic identity.

## 5. Risk Signals: Decision Support, Not Identity Evidence

Remote proofing systems frequently use multiple signals to decide whether extra checks are needed. These signals help fraud detection but are easily mistaken for identity evidence.

| Signal | May Suggest | Does Not Prove |
| --- | --- | --- |
| IP reputation / ASN / proxy indicator | Connection via unusual infrastructure or automation | User is an attacker; IP may be shared or a legitimate VPN |
| Device fingerprint / device integrity | Familiar device, environment changes, or emulation indicators | Real identity of the user |
| Geolocation / impossible travel | Location inconsistency over time | Definitive fraud; location can err due to VPNs, carriers, or positioning |
| Velocity / attempt rate | Multiple attempts or bulk account creation | Every attempt is malicious; user may be hitting errors |
| Email/phone tenure or reputation | Fresh channel, SIM/email risk, or unusual contact info | Person does not own the claimed identity |
| Document anomaly | Photo/document shows editing or template mismatch | Definite fake document; must check source and false-positive errors |
| Face match / liveness score | Model-estimated similarity or live presence | Legal identity, intent, or account ownership |
| Data consistency | Attributes match or conflict across sources | All sources are independent or data is definitely accurate |
| Account linkage / graph signal | Multiple accounts sharing devices, channels, or attributes | Accounts belong to the same person or are all fraudulent |

Risk signals should be evaluated in context with source, timestamp, reliability, and limits. Never auto-reject solely because an IP belongs to a VPN or a user changed devices. Nor is a familiar device sufficient to skip mandatory evidence checks.

### 5.1. Risk-Based Decisions

A policy can categorize outcomes:

- **Accept:** evidence and verification satisfy required assurance with no unresolved conflicts.
- **Step-up:** require an additional independent method or stronger evidence.
- **Manual review:** route to an authorized operator when signals conflict or automation lacks certainty.
- **Pending:** inconclusive; hold with restricted privileges until completed.
- **Reject:** evidence is invalid, unverifiable, or fraud signals are strong enough per policy.
- **Escalate:** require deep investigation, evidence preservation, and incident procedures when organized abuse is suspected.

Never rely on one risk score to auto-decide across all products. If scoring is used, document features, sources, weights, thresholds, model versions, calibration, drift, and appeals workflows. Model-driven decisions must carry bounded authority and commensurate explainability.

## 6. Risks in Remote Proofing

Remote proofing lets users register without meeting in person, yet expands the attack surface because the system does not directly control the device, camera, and capture environment.

### 6.1. Document Presentation Attacks

Attackers can use:

- Screen photos or printed photos instead of physical documents.
- Forged documents or genuine documents with altered attributes.
- Photos/scans of stolen documents.
- Video replay on screens or virtual cameras.
- Spliced images, face swaps, or AI-generated content.

Controls should combine security-template checks where appropriate, MRZ/barcode/QR validation, issuer checks, image forensics, and trusted-source matching. Do not rely solely on OCR or a single fake-image detector.

### 6.2. Face Presentation and Injection Attacks

Attack vectors include printed photos, video replay, masks, deepfakes, virtual cameras, video-stream tampering, or device control. Presentation attack detection and liveness help reduce some vectors, though not every technique.

Controls:

1. Use capture SDKs/devices with known provenance and appropriate integrity signals; never trust self-asserted client metadata.
2. Select liveness suited to the threat model and verify independent testing; understand false accept/false reject rates and operating conditions.
3. Use random challenges or suitable interaction to deter simple replays, without treating challenges as absolute deepfake immunity.
4. Combine document checks with independent verification sources.
5. Monitor virtual devices, automation, and anomalous stream changes without treating a single signal as conclusive.
6. Provide alternative channels for users unable to complete biometrics, avoiding exclusion of people with disabilities or low-end devices.

### 6.3. Synthetic Identities and Identity Farming

A synthetic identity can combine one person's real data, a virtual address, a new phone number, and gradually built credit/account history. Such a profile can pass per-attribute checks because each piece appears individually valid.

Controls must consider temporal consistency and relationships across attributes, authoritative sources, account history, velocity, and post-enrollment behavior. Graph/linkage signals can produce false positives for families, schools, companies, or shared networks; review in context and restrict use of sensitive attributes.

### 6.4. Social Engineering and Assisted Proofing

Attackers can coach victims into completing proofing themselves, hire mules to open accounts, impersonate support staff, or persuade employees to bypass checks. Controls include clear user notices, intent confirmation, staff training, callbacks via verified channels, separation of duties, and auditing of decision overrides.

## 7. Assurance and Risk-Aligned Proofing Levels

Proofing levels should reflect risk and intended use. A news-reading app does not need the same checks as an admin-provisioning service or high-value wire-transfer account.

| Purpose | Potentially Appropriate Controls | Risks to Consider |
| --- | --- | --- |
| Trial account, low privileges | Email/phone verification, abuse rate limits, feature caps | Account farming, spam; never claim legal identity was verified |
| Account with personal data | Suitable evidence and risk-based extra verification | Account takeover, PII exposure, wrong person linkage |
| Financial service or high-consequence transactions | Authoritative evidence, independent validation/verification, fraud review, step-up | Identity fraud, legal liability, financial loss |
| Internal employee system access | HR/sponsor sources, employment status checks, device/workforce lifecycle | Fake employees, lingering access post-termination |
| Administrators or credential issuers | Strong proofing, independent checks, multi-party approvals, phishing-resistant authenticators | Privilege escalation and broad blast radius |
| Workload / service identity | Workload/source verification, deployment identity, certificates, or workload attestation | Service spoofing and unauthorized credential issuance |

Do not assign an assurance level solely because the user completed many steps. Evaluate the full workflow: evidence, sources, binding, verification, enrollment, authenticators, recovery, and operations. Strong proofing paired with weak recovery can be bypassed afterward.

### 7.1. Assurance Is a Scoped Conclusion

When stating an account is proofed, record:

- Which attributes were verified?
- Which sources and timestamps supplied the evidence?
- Which account, organization, transaction, or privilege does the conclusion apply to?
- Which verification methods were used?
- Were there any limitations, exceptions, or review steps?
- When is re-proofing or re-verification required?

Never turn a "verified" outcome into a permanent badge. Addresses, employment status, documents, delegation authority, and account standing can all change.

## 8. Step-Up, Manual Review, and Conflict Handling

A good system need not force everyone through the strictest flow. It needs to know when current evidence is insufficient and pick the right next step.

### 8.1. Step-Up

Step-up requests additional evidence or higher-assurance checks. Examples:

- Verifying a document via the issuer source instead of OCR alone.
- Escalating from automated checks to video-assisted review.
- Requiring an enterprise credential or verified sponsor.
- Checking an attribute through an independent source.
- Requiring re-authentication with an existing authenticator before changing identity attributes.

Step-up must bind to subject, transaction, purpose, and expiration. Never let a user submit evidence for account A and apply the outcome to proof account B. If step-up fails, never silently downgrade assurance or fall back to a weaker channel without policy authorization.

### 8.2. Manual Review

Manual review helps when:

- Data sources conflict yet have a valid explanation.
- Automation does not support the user's document type or device.
- Fraud signals require contextual judgment.
- The account carries high privileges or high consequences.
- The user needs an assisted alternative workflow.

Reviewers need clear checklists, least-privilege access, training, and logging of reasons and viewed evidence. Sensitive cases should have dual control or independent approval. Reviewers should not be allowed to edit raw evidence directly or delete audit trails.

### 8.3. Inconclusive Outcomes

When verification cannot be completed, the proper outcome may be `PENDING` or `REVIEW_REQUIRED`, not necessarily `REJECTED`. Distinguish:

- **Invalid evidence:** evidence is invalid or forged under reliable criteria.
- **Insufficient evidence:** not enough evidence yet to conclude.
- **Technical failure:** source or system temporarily unavailable.
- **Inconsistent data:** conflicting sources needing investigation.
- **Policy ineligible:** service cannot support the case under policy.

Never equate technical faults or lack of accessibility with fraud. Provide appropriate explanations and bounded retry/appeal workflows.

## 9. Enrollment and Recovery Extend Proofing

After proofing, systems typically enroll passkeys, security keys, MFA, or recovery channels. If an attacker hijacks the enrollment session or help desk, they can attach their own authenticator to the proofed identity.

### Enrollment Controls

- Require a session of suitable assurance and bind authenticator additions to the right subject.
- Step-up before adding, removing, or changing credentials.
- Single-use challenges/transactions with short TTL and CSRF protection.
- Record authenticator type, timestamp, device, and actor as needed.
- Notify via verified channels when a new method is added.
- Never allow a reviewer to self-approve sensitive changes on their own account.

### Recovery Controls

Recovery must have assurance commensurate with the account and recovered privileges. Email or SMS can serve as notification/recovery channels in some products, but are not automatically strong enough proof for sensitive accounts.

A recovery workflow may include:

1. Receiving the request and identifying the account without leaking sensitive data.
2. Verifying the requester via backup credentials or an independent proofing/recovery flow.
3. Checking recent changes: email, phone, address, device, MFA, and recovery channels.
4. Applying approvals/cooldowns for privileged accounts or high-risk requests.
5. Revoking potentially compromised sessions/tokens and authenticators.
6. Enrolling new credentials via standard enrollment, auditing, and notifying.
7. Monitoring post-recovery activity and supporting users who report unauthorized actions.

If recovery allows support staff to bypass proofing via a phone call or public facts, attackers will target recovery instead of initial proofing.

## 10. Privacy, Fairness, and Accessibility

Identity proofing typically handles sensitive data: documents, faces, DOBs, addresses, biometrics, and organizational info. Risk controls must balance security with intended use, privacy, and accessibility.

### 10.1. Data Minimization

- Collect only attributes needed for the defined proofing purpose.
- If only a boolean condition is needed, consider storing the verification result instead of full document copies.
- Define retention for evidence, review records, photos, and videos; delete or anonymize once purpose ends.
- Encrypt in transit and at rest; restrict which people, services, and vendors can access data.
- Keep document images, face photos, tokens, and ID numbers out of logs/analytics.
- Record consent or appropriate lawful basis per applicable law and policy.

### 10.2. Biometric Fairness and False Rejection

Face match/liveness can perform differently across devices, lighting, age, skin tone, facial characteristics, disabilities, and environments. Evaluate models with representative datasets across relevant groups; measure false acceptance and false rejection separately. Never look only at average accuracy.

Users with visual/motor impairments, distinct facial features, or low-quality cameras may fail a given flow. Provide safe, accessible alternatives and avoid forcing biometrics when other suitable proofing methods exist.

### 10.3. Explainability and Appeals

When rejecting or routing to review, notices should clarify next steps without exposing fraud rules attackers could exploit. Maintain an appeals workflow, independent reviewers, and mechanisms to correct faulty data. Never turn an unexplainable automated decision into a permanent barrier.

## 11. Governing Third-Party Verification Vendors and Sources

Even when using vendor OCR, liveness, document verification, identity graphs, or database lookups, final accountability for decisions remains with the service-operating organization.

Before integrating, evaluate:

- Vendor data sources and access rights; is data authoritative or merely a commercial signal?
- Model/version, subgroup performance, false accepts/rejects, and supported document limits.
- Data transport, storage locations, retention, subprocessors, and deletion capabilities.
- API authentication, TLS, request signing, tenant isolation, and webhook protection.
- How the vendor notifies of model updates, outages, incidents, and policy changes.
- Auditability: are decision IDs, evidence references, reason codes, and versions retained?
- Portability or vendor-replacement options to prevent uncontrolled lock-in.

Never trust a JSON response solely because it arrives from an endpoint named "verified." Authenticate the source, TLS, webhook signatures if any, tenant/request correlation, and transaction state. During vendor outages, hold in pending or route to an alternative channel; never auto-accept all applications.

## 12. Pseudocode: Risk-Bound Proofing Decision

The snippet below illustrates separating evidence validation, verification, risk policy, and decision. This is pseudocode, not a legal scoring algorithm or production fraud model.

~~~java
ProofingDecision evaluateProofing(ProofingCase proofingCase) {
    if (proofingCase.isExpired() || proofingCase.isAlreadyConsumed()) {
        return ProofingDecision.reject("INVALID_TRANSACTION");
    }

    EvidenceBundle evidence = evidenceStore.loadForCase(proofingCase.id());
    if (evidence.isEmpty()) {
        return ProofingDecision.pending("EVIDENCE_REQUIRED");
    }

    ValidationResult validation = evidenceValidator.validate(
        evidence,
        proofingCase.allowedEvidenceTypes(),
        proofingCase.trustedIssuers(),
        proofingCase.purpose()
    );
    if (validation.hasKnownForgeryOrInvalidSignature()) {
        return ProofingDecision.reject("EVIDENCE_INVALID");
    }
    if (validation.hasUnavailableSource()) {
        return ProofingDecision.pending("SOURCE_UNAVAILABLE");
    }
    if (!validation.isSufficientForResolution()) {
        return ProofingDecision.stepUp("MORE_EVIDENCE_REQUIRED");
    }

    VerificationResult verification = identityVerifier.verifyBinding(
        proofingCase.claimedSubject(),
        evidence,
        proofingCase.verificationPolicy()
    );
    if (verification.isInconclusive()) {
        return ProofingDecision.manualReview("BINDING_INCONCLUSIVE");
    }
    if (!verification.matchesClaimedSubject()) {
        return ProofingDecision.reject("SUBJECT_MISMATCH");
    }

    RiskContext risk = riskEngine.evaluate(
        proofingCase.purpose(),
        validation,
        verification,
        proofingCase.contextSignals()
    );

    return proofingPolicy.decide(
        proofingCase.requiredAssurance(),
        validation.assurance(),
        verification.assurance(),
        risk
    );
}
~~~

When implementing:

- Claimed subject, evidence, and context must be server-bound to the case; never let the client switch subjects mid-proofing.
- Trusted issuers and allowed evidence types come from onboarded policy, not arbitrary input.
- OCR failures or timeouts must never be auto-classified as fraud.
- Risk engines need versioning, calibration, drift monitoring, and bias reviews; never treat a standalone score as truth.
- **ACCEPT** decisions must log policy version, evidence references, timestamps, reviewer/model, and assurance scope.
- Never retain raw biometrics/evidence longer than needed; enforce access control, encryption, and retention.
- Authenticator enrollment is a separate step after case acceptance; never issue credentials while the decision is **PENDING**.

## 13. Audit Trails and Operational Metrics

A proofing decision should be reconstructible without stuffing every sensitive datum into logs. Audit records should contain:

| Field | Purpose |
| --- | --- |
| **proofing_case_id** | Links steps of the same case |
| **subject_reference** | Internal subject reference; avoid unnecessary raw PII |
| **purpose / required_assurance** | Reason and required level for proofing |
| **evidence_type / issuer_reference** | Type and source of evidence |
| **validation_result** | Validity check outcome and reason code |
| **verification_method / result** | How the person was linked to the identity and outcome |
| **risk_policy_version** | Policy/model that produced the decision |
| **decision / decision_reason** | Accept, step-up, review, pending, or reject |
| **reviewer_id / approval_reference** | Reviewer/approver if any |
| **created_at / completed_at** | Processing timestamps and latency |
| **enrollment_reference** | Credential created post-proofing if any |

Never write raw documents, face photos/videos, private keys, passwords, OTPs, or recovery codes into logs. Audits require access control, integrity, retention, and investigative accessibility.

### Metrics to Monitor

- Proofing completion rate by channel, evidence type, device, and flow version.
- Step-up, manual review, pending, reject, and appeal rates.
- Estimated false accept/false reject rates from independent testing and incidents.
- Turnaround time, timeout rates, and verification source availability.
- Mismatch rates by issuer/document type and drift by model version.
- Post-proofing account takeover/fraud, time-to-detect, and losses.
- Recovery bypass rates, anomalous credential enrollments, and post-proofing account changes.
- Outcome disparities across user groups or device conditions within lawful data-collection boundaries.

Never optimize conversion by lowering assurance without evaluating fraud. Nor should you optimize low rejection rates by accepting every unclear case. Balance fraud loss, false rejection, user friction, privacy, and accessibility together.

## 14. Testing Proofing Risk

| Scenario | Expected Outcome |
| --- | --- |
| Document photo readable but issuer/source unverifiable | Never treat OCR as validation; pending or require another source |
| Expired document or invalid digital signature | Reject evidence per policy |
| Valid QR/credential belonging to another subject | Do not link to the registrant |
| User uses printed photo/video replay | Presentation attack controls detect or escalate to step-up/review per capability |
| Virtual camera or injected video stream | Do not trust client metadata; detect/restrict per threat model |
| High liveness score but invalid document | Do not accept; evidence validation remains mandatory |
| Multiple attributes from one leaked source | Do not count as multiple independent pieces of evidence |
| VPN IP alongside trustworthy evidence and verification | Never auto-reject solely for VPN |
| Repeated account creation attempts on one device | Rate-limit/risk review; do not assume all accounts belong to one person |
| Authoritative source timeout | Pending/retry or alternative channel; never fail-open |
| Conflicting data between two sources | Manual review or step-up; record reason code |
| User unable to complete face liveness | Provide safe, accessible alternative method |
| Reviewer self-approves own case | Reject per segregation-of-duties policy |
| Client swaps subject after evidence capture | Transaction binding detects; never apply evidence to another subject |
| Account accepted but enrollment incomplete | Never issue sessions/credentials beyond policy; remain waiting |
| Recovery relies only on weak email/phone for privileged account | Require higher assurance and review |
| Forged vendor webhook or wrong tenant/case ID | Reject response and audit event |
| Model version update spikes false rejects | Drift alert, controlled rollback, and review |
| Proofing decision replayed to create another account | One-time transaction/case prevents reuse |
| Audit trail contains document photos or raw biometrics | Privacy test catches it; redaction and retention controls applied |

### Practice Scenario

A platform allows opening financial accounts remotely. The current flow only asks for an ID card photo, OCR of name/DOB, and a selfie liveness check. If OCR reads successfully and liveness returns a score above threshold, the system marks **VERIFIED**. Afterward, users can transfer money and change their recovery email. Several fraudulent accounts used genuine stolen documents and virtual devices; operations also noticed a group of legitimate users being rejected due to low-quality cameras.

**Task:** Redesign the proofing risk and decision flow to protect both legitimate users and accounts.

**Analysis guide:**

1. Separate resolution, evidence validation, and identity verification. OCR only extracts data; liveness is only a presence signal, proving neither document authenticity nor lawful holder.
2. Add authenticity/validity checks and proper verification sources for documents; verify attributes through independent sources where legally grounded.
3. Assess risks of stolen identities, device injection, replay, velocity, and account linkage. Never use a single IP/device signal as the sole reason for rejection.
4. For conflicting or uncertain results, route to step-up/manual review; distinguish technical failures from invalid evidence and suspected fraud.
5. Restrict account privileges in pending/low-assurance states. Unlock financial features only after proofing achieves policy-required assurance and suitable authenticator enrollment completes.
6. Require step-up for email/recovery changes and risky transactions; notify via verified channels and apply cooldowns where appropriate.
7. Provide alternatives for users with weak cameras/unable to use liveness; track false rejections by group and device.
8. Establish auditing, retention, vendor controls, fraud monitoring, and appeals workflows; test both false accepts and false rejects.

## 15. Self-Check Questions

1. **How does identity proofing differ from authentication?** Proofing establishes the link between a person and a claimed identity; authentication verifies a returning person controls a registered authenticator.
2. **Does successful OCR prove a document is real?** No. OCR only extracts text; validation of issuer, integrity, validity, and sources is required.
3. **Does liveness prove the operator owns the document?** No. It helps mitigate certain presentation attacks, yet must be paired with evidence validation and identity verification.
4. **Why are multiple signals from one source not independent evidence?** Because a single compromised or wrong source can falsify all signals simultaneously.
5. **Are a VPN or poor IP reputation enough to reject proofing?** No. They are risk signals requiring context, not identity evidence.
6. **When is manual review used?** When evidence conflicts, automation lacks certainty, risk is high, or the user needs an alternative method; reviewers must have clear permissions and auditing.
7. **Why must recovery have commensurate assurance?** Because attackers can bypass initial proofing by hijacking recovery channels or deceiving the help desk.
8. **What metadata must accompany a VERIFIED label?** Attribute scope, evidence sources, methods, timestamps, policy/version, assurance, and limits of the conclusion.

**Takeaways:** Proofing risk is not solved by a single liveness, OCR, or fraud score. Define the consequences of misidentifying someone, evaluate **source and independence of evidence**, separate resolution/validation/verification, use risk signals in their proper role, and issue justified accept/step-up/review/pending/reject decisions. Protect enrollment, recovery, privacy, and accessibility so identity assurance endures beyond initial proofing.
