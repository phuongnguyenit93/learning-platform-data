# Biometric Verification — Biometrics in Identity Proofing

> **Chapter:** Identity proofing  
> **Topic:** Biometric verification  
> **Scope:** This lesson belongs to the SECURITY_AUTHENTICATION_FUNDAMENTALS module, exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson focuses on the role of biometrics in identity proofing workflows, how biometric samples are captured and matched, spoofing detection, error-rate evaluation, sensitive data protection, and designing safe fallback paths.

## 1. What is Biometric Verification?

**Biometric verification** is the process of measuring one or more biological/behavioral characteristics of a person and comparing them against a reference template already linked to an identity or account. The system produces a result based on similarity and a configured decision threshold.

Usable characteristics include face, fingerprint, iris, voice, or certain behavioral traits. For example, a remote account-opening service asks the registrant to photograph an ID document and record a facial video. The system checks the document, evaluates whether the interacting person is genuinely present, and matches the face against the reference photo on the document or a suitable trusted source. That result forms one part of the identity proofing workflow.

Biometrics can help answer the question: "Does the newly captured sample resemble the reference sample of the claimed person?" It does not by itself prove all legal attributes, account ownership, the person's consent, or document validity. A high match result also does not replace verifying the provenance and authenticity of identity evidence.

### Learning Objectives

After this lesson, learners can:

1. Distinguish biometric verification, biometric identification, biometric authentication, and identity proofing.
2. Describe the lifecycle from sample capture, template generation, and identity binding to matching and storing results.
3. Explain liveness detection and Presentation Attack Detection (PAD).
4. Read and interpret FAR, FRR, FMR, FNMR, FTE, and FTA metrics.
5. Evaluate the effects of match thresholds, sample quality, environmental conditions, and demographic groups.
6. Design biometric template protection, privacy, retention, and data deletion.
7. Build fallback/recovery paths so users unable or unwilling to use biometrics have a suitable option.
8. Integrate biometrics with identity proofing, passkeys, MFA, sessions, and assurance policies without conflating mechanisms.

## 2. Distinguishing Verification, Identification, Authentication, and Proofing

These terms are related yet address different questions.

| Concept | Question | Example |
| --- | --- | --- |
| **Biometric verification (1:1)** | Does the newly captured sample match the reference template of the claimed identity? | A user claims to be Mai; the system compares the live face against Mai's reference photo. |
| **Biometric identification (1:N)** | Whom in a collection of templates might this sample belong to? | Searching a face across a large gallery. |
| **Biometric authentication** | Does the accessing user pass the biometric check enrolled for the credential/account? | Unlocking a device using an enrolled fingerprint. |
| **Identity proofing** | Do the evidence and registrant provide sufficient basis to establish an identity in the system? | Checking documents, issuing sources, live presence, and cross-checking data. |
| **Authorization** | Does the verified identity have permission to perform a specific action? | Which records an account is allowed to view. |

Verification is typically a one-to-one comparison against a claimed or established identity. Identification is a one-to-many search, carrying distinct risks regarding privacy, surveillance, and false matches. Never label every facial recognition activity "verification" if the system is actually searching for someone across a dataset.

**A biometric match is not synonymous with completed identity proofing.** A proofing workflow may require checking documents, issuer validity, attribute data, registrant presence, delegation authority, and exception-resolution steps.

## 3. Where Do Biometrics Fit in Identity Proofing?

Identity proofing establishes a link between a present person, identity evidence, and an identity the system will manage. Biometrics can support verifying whether the interacting person resembles the person on the evidence or a trusted reference template.

A remote workflow may include:

1. Collecting claimed attributes and defining the proofing purpose.
2. Capturing an ID document or appropriate identity evidence.
3. Checking authenticity, validity, and issuing source of the evidence.
4. Capturing a biometric sample within a protected session.
5. Checking sample quality and running presentation attack detection.
6. Matching the live sample against a permitted reference photo/template.
7. Evaluating the result alongside other signals, handling exceptions, and reviewing when needed.
8. Recording the proofing result, assurance, provenance, and timestamp.
9. Creating or linking the account only after policy requirements are satisfied.

~~~mermaid
flowchart TD
    A["Registrant claims an identity"] --> B["Collect identity evidence"]
    B --> C["Check source, validity, and attributes"]
    C --> D["Capture biometric sample"]
    D --> E["Quality check + PAD"]
    E --> F["1:1 match against reference template"]
    F --> G{"Results and policy satisfied?"}
    G -- "Unclear / high risk" --> H["Review or alternative method"]
    G -- "Failed" --> I["Reject or request recapture"]
    G -- "Passed" --> J["Overall identity proofing evaluation"]
    H --> J
    J --> K["Record provenance and assurance"]
    K --> L["Establish / link account"]
~~~

A successful match is only one signal. The RP or proofing system must know where the reference template came from, whether it is permitted for this purpose, how it was verified, and whether quality is sufficient.

## 4. Biometric Modalities

| Modality | Characteristics | Influencing Factors | Security / Operational Notes |
| --- | --- | --- | --- |
| **Face** | Geometric/embedding features from photo or video | Lighting, angle, camera, age, expression, occlusion | Needs PAD, anti-replay for photos/videos, and injection controls. |
| **Fingerprint** | Ridge patterns and minutiae features | Dry/wet skin, injuries, sensor, finger placement | Sensor quality and spoofing susceptibility must be evaluated. |
| **Iris** | Distinctive iris region patterns | Lighting, distance, glasses/occlusion, camera quality | Requires appropriate sensors and capture workflows. |
| **Voice** | Vocal and pronunciation characteristics | Noise, illness, emotion, microphone, codec | Easily affected by recordings, voice synthesis, and replay. |
| **Behavioral** | Keystroke cadence, device handling, gait, or interaction patterns | Device, activity, health, environment | Can vary over time; usually suitable as a supplementary signal. |

No modality is universally accurate or suitable for everyone. Selection must consider purpose, environment, user population, devices, spoofing risk, privacy, and availability of alternatives.

## 5. Enrollment: Capturing and Binding Reference Templates

**Enrollment** is the process of capturing initial data, checking quality, generating a template, and binding the template to an identity/account or credential. If enrollment is flawed, every subsequent match may be technically accurate yet bound to the wrong person.

Controlled enrollment requires:

- Identifying the identity and reference source before creating a binding.
- Verifying the enrolling user is authorized to enroll for that account.
- Capturing via a trusted device/channel with protected transport.
- Checking quality, completeness, and consistency across multiple captures when needed.
- Running PAD suited to the modality and threat model.
- Generating templates using a governed algorithm and version.
- Binding the template to the account/credential via an internal identifier, not just email.
- Recording source, timestamp, device/sensor, and workflow version needed for auditing.
- Notifying the subject and providing workflows to update, revoke, or delete per policy.

### Enrollment Quality

Poor-quality samples can raise false rejections or force repeated re-enrollment. Systems should enforce a quality gate before saving templates, offer clear guidance, and avoid forcing endless retries. If an acceptable sample cannot be captured, an alternative method must exist.

### Binding to the Right Account

Never let a client submit an arbitrary account ID and save a template to that account. The server must determine the principal from a sufficiently trusted session, verify enrollment authorization, and optionally require step-up. Adding a new biometric method is a sensitive credential change requiring auditing, notifications, and recovery controls.

## 6. Raw Samples vs. Biometric Templates

These two data categories must be distinguished:

- **Raw sample:** initial captured photo, video, audio, or sensor data.
- **Biometric template:** a feature representation generated by an algorithm for comparison; not necessarily the original image and not necessarily convertible back into an image, yet still sensitive data.

Templates are not always "irreversible." The degree to which an image can be reconstructed or an identity linked depends on the algorithm, format, auxiliary data, and attacker capabilities. Never treat templates as harmless data.

Design principles:
- Avoid storing raw samples unless needed for a disclosed purpose.
- If kept for review, strictly limit retention, encrypt, and enforce tight access controls.
- Use a governed template format with controlled versioning and algorithms.
- Separate templates from profile data and account tables where architecture allows.
- Never use biometric templates as passwords or tokens sent over the network.
- Never write images, videos, audio, or templates to logs/analytics.
- Assess risks of cross-service and cross-vendor template linkage.

## 7. Matching: How the System Makes a Decision

A matching system typically executes:

1. Receive a new sample from a sensor or capture channel.
2. Check format, quality, and completeness.
3. Run PAD/liveness if required by the flow.
4. Extract features using an algorithm.
5. Compare features against the reference template.
6. Compute a similarity score or distance score.
7. Compare the score against a selected threshold.
8. Return an outcome per policy while retaining quality metadata and inconclusive reasons.

Never interpret a score as an absolute probability that the person is the subject. Scores depend on the model, dataset, capture conditions, algorithm, threshold, and vendor calibration. A score of 0.82 in two different systems does not necessarily carry the same meaning.

### Thresholds

In a system using similarity scores where higher scores indicate greater similarity:
- a lower threshold generally accepts more cases, reducing false rejections while potentially increasing false acceptances;
- a higher threshold is stricter, reducing false acceptances while potentially increasing false rejections.

With distance scores, the direction may be reversed. Always read the algorithm documentation and vendor evaluation reports before configuring thresholds.

Never adjust thresholds solely to boost conversion rates without re-evaluating risk and error distributions. Thresholds must align with purpose, damage from false acceptance, and availability of review/fallback.

## 8. Biometric Evaluation Metrics and Errors

Biometrics is a probabilistic measurement; no real-world system should be described as "100% accurate."

| Metric | Meaning |
| --- | --- |
| **FAR — False Acceptance Rate** | Rate at which non-matching instances are accepted in a test setup. |
| **FRR — False Rejection Rate** | Rate at which legitimate matching instances are rejected. |
| **FMR — False Match Rate** | Rate at which comparing two samples from different people yields a match. |
| **FNMR — False Non-Match Rate** | Rate at which comparing two samples from the same person yields a non-match. |
| **FTE — Failure to Enroll** | Rate at which users cannot complete acceptable enrollment. |
| **FTA — Failure to Acquire** | Rate at which capture attempts fail to yield a processable sample. |
| **EER — Equal Error Rate** | Point where certain definitions of FMR and FNMR are equal; useful for comparison, not necessarily a suitable operating threshold. |

FAR/FRR and FMR/FNMR may be defined at different measurement layers across standards and vendor documents. When comparing products, verify definitions, datasets, attempt counts, thresholds, capture conditions, and formulas.

### Look Beyond a Single Number

Evaluation must include:
- performance at the actual deployment operating threshold;
- error distributions across demographic groups and usage conditions;
- FTA/FTE rates and user retry counts;
- performance on real-world cameras/microphones/devices;
- presentation attack detection capability;
- latency, timeout rates, and manual review rates;
- impact of model updates or sensor changes.

Lab test results do not automatically reflect real-world performance. Conduct monitored pilots, measure false accepts/rejects, and prepare remediation when errors exceed thresholds.

## 9. Liveness Detection and Presentation Attack Detection

**Liveness detection** generally assesses whether a sample originates from a live person present during capture. **Presentation Attack Detection (PAD)** is the broader term for mechanisms that detect artifacts presented to a sensor to deceive the system.

Examples of presentation attacks:
- Printed photos or photos displayed on a screen.
- Replayed videos/recordings.
- Masks or objects mimicking biometric traits.
- Recorded voice played through a speaker.
- Artificial fingerprints made from molding materials.
- Samples presented through intermediary devices or injected into camera/mic streams.

PAD may use active or passive signals, motion checks, depth, reflection, texture, challenge-response, sensor signals, or machine learning models. No single simple check stops every attack type.

### PAD Does Not Equal Identity Verification

A real person standing in front of a camera can pass liveness while using someone else's identity document. Conversely, a real person can be rejected by PAD due to lighting, hardware, or health conditions. Therefore, separate:
- checking whether the sample comes from a bona fide presentation;
- matching against the reference identity;
- validating identity evidence;
- overall identity proofing evaluation.

### Injection and Virtual Cameras

Image-layer PAD may fail to detect data injected before reaching the sensor or SDK. For remote proofing, evaluate the entire capture chain: application, browser, camera API, OS, SDK, transport, and backend. Device binding, attestation, or integrity checks can add signals, yet they also have limitations and should not be treated as absolute guarantees.

## 10. Deepfakes and Multimodal Attacks

Image/video/voice synthesis tools increase risks for remote verification systems. Attackers can:
- play deepfake videos in front of a camera;
- use real-time face swapping;
- synthesize voices to bypass voice verification;
- pair forged document photos with synthetic faces;
- hijack the capture flow or swap media streams;
- relay a real remote accomplice to pass presence checks while executing a transaction for the attacker.

Controls can include:
- independently evaluated PAD covering relevant attack presentations;
- capture-pipeline integrity checks;
- time-limited, session-bound, non-repeating random challenges;
- consistency checks across documents, biometric samples, and session data;
- device/channel signal and anomaly analysis;
- human review for high-risk or uncertain cases;
- step-up via an independent method when appropriate.

Never rely on asking the user to blink or turn their head as definitive proof. Challenges can be pre-recorded, puppeteered, or synthesized; evaluate PAD methods within a realistic threat model.

## 11. Decision Thresholds and Handling Uncertain Results

A sound system does not just have two states, "pass/fail." At minimum, these outcomes may be needed:

| Outcome | Meaning | Action |
| --- | --- | --- |
| **Match** | Score meets threshold and mandatory checks succeed | Continue proofing evaluation per policy. |
| **Non-match** | Score is below threshold | Allow bounded recapture or use an alternative method. |
| **Inconclusive** | Quality, score, or signals are insufficient to decide | Guide recapture or route to review. |
| **PAD failure** | Presentation attack detected or suspected | Halt flow, preserve required audit, and apply risk response. |
| **Capture failure** | No valid sample obtained for matching | Check device/conditions and provide an alternative. |
| **Service error** | Timeout, provider unavailable, or technical fault | Never treat technical faults as non-match or match; handle per availability policy. |

Never turn a provider timeout into a "successful match." Nor should you permanently lock an account after a few false rejections caused by capture conditions. Enforce rate limits, cooldowns, abuse monitoring, and support paths.

## 12. Bias, Fairness, and Accessibility

Biometric performance can vary by:
- age and appearance changes over time;
- skin tone, gender, facial traits, and demographic groups;
- disabilities, injuries, medical conditions, or biological changes;
- lighting, noise, cameras/microphones, and bandwidth;
- user interaction ability or comprehension of instructions.

A strong overall average can mask higher false-rejection rates for specific groups. Organizations must evaluate performance across relevant groups within legal and privacy boundaries, review vendor training/validation data, and measure real performance on the target population.

### Fair Design

- Provide alternative paths with appropriate assurance.
- Give clear capture guidance and reasons why a sample failed, avoiding vague messages.
- Do not force users into endless retries.
- Maintain human review and an appeals workflow.
- Test on common devices and realistic conditions.
- Track FMR/FNMR and FTA/FTE disparities across groups.
- Evaluate new models/versions before broad rollout.

Fallbacks should not become a weak backdoor for attackers. Ensure alternatives are trustworthy, accessible, and controlled proportionally to the proofing goal.

## 13. Template Protection and Privacy

Biometric data is uniquely sensitive: users cannot easily change their face, iris, or fingerprints like changing a password. If templates leak, impacts can be long-lasting and hard to remediate.

Protection principles:
- **Data minimization:** collect only required modalities and attributes.
- **Purpose limitation:** do not reuse samples for identification, advertising, or surveillance outside disclosed purposes.
- **Encryption in transit and at rest:** protect during transmission and storage.
- **Access control:** restrict services/operators permitted access; segregate roles and audit.
- **Template isolation:** separate template stores from profile/account databases where appropriate.
- **Retention:** delete raw samples and templates once purpose ends or upon valid request.
- **Key management:** manage encryption keys separately, with rotation and controlled access.
- **Vendor governance:** know where data is processed, who the processor is, any subcontractors, and deletion/incident procedures.

Encryption at rest does not solve all risks if applications hold broad decryption privileges. Restrict access paths, protect keys, monitor queries, and address insider threats.

### Cancelable Biometrics and Template Transformation

Some designs transform templates per application or secret to reduce cross-system linkage and enable representation replacement after a breach. This is no silver bullet: evaluate reversibility, linkability, collisions, and algorithmic protection strength. Never claim a template is "rotatable like a password" if the architecture only stores one fixed biometric template.

## 14. Consent, Notice, and Retention

Biometric collection requires clear purpose, understandable notice, and a lawful basis under applicable law. Depending on context, consent may be one basis or another basis may be needed; never assume a generic agreement checkbox automatically fulfills all legal obligations.

Information users need to understand:
- which data is collected (photos, video, audio, templates, metadata);
- purpose and processing steps;
- where data is stored and for how long;
- which service providers may process it;
- whether data is used for any other purpose;
- how to withdraw consent/request deletion where applicable;
- alternative methods if unwilling or unable to use biometrics;
- support and appeals channels.

Retention policies must distinguish raw samples, templates, match results, PAD results, audit metadata, and proofing records. Do not keep all data indefinitely simply because it might help future investigations.

## 15. Trust Boundaries in Biometric Architecture

A remote biometric proofing architecture spans multiple components:

~~~mermaid
flowchart LR
    U["Registrant"] --> C["App / Browser capture"]
    C --> S["Sensor: camera / fingerprint / mic"]
    S --> SDK["Capture SDK + PAD"]
    SDK --> T["Protected transport"]
    T --> V["Verification service"]
    V --> M["Matcher + reference template"]
    V --> P["Proofing policy engine"]
    P --> R["Review / decision record"]
    R --> A["Identity account service"]
~~~

Boundaries requiring control:
- Users can control the capture device and environment.
- Apps/SDKs can be modified or run in untrusted environments.
- Sensors can be emulated, replaced, or fed injected media.
- Networks need confidentiality/integrity protection and session binding.
- Vendor services require endpoint verification, data contracts, and auditability.
- Reference templates must be bound to the right identity.
- The policy engine must distinguish match results from the final proofing decision.
- The account service must create/link accounts only after receiving a decision from a trusted source.

Never trust a client-supplied boolean like `livenessPassed=true` or `faceMatch=true`. The server must receive authenticated results from the verification service, bound to the transaction ID, validity window, applicant/account, and purpose.

## 16. Integrating with Passkeys, MFA, and Authentication

Biometrics can appear at different layers:

1. **Remote identity proofing:** matching a present person against identity evidence.
2. **Local user verification:** a device uses biometrics to unlock a private key or credential.
3. **Biometric authentication:** a system matches against an enrolled template to verify the device user.
4. **Step-up:** a sensitive action requires additional user verification per policy.

These cases are not equivalent.

### Local Biometrics with Passkeys

When a user uses a passkey, the device may ask for a fingerprint, face, or PIN to authorize private-key usage. In WebAuthn, the RP typically receives a User Verification (UV) flag inside verified authenticator data; the RP receives no raw biometric data and does not know with certainty which specific modality the device used unless the protocol conveys such attested information.

Therefore:
- Do not describe WebAuthn UV as "the server received and matched a face."
- Do not send biometric templates to an RP just for normal passkey authentication.
- Do not infer modality or assurance beyond the semantics of the authenticator and policy.
- Separate initial identity proofing from per-login authentication.

### Is Biometrics MFA?

A standalone face match result is not automatically MFA. MFA depends on independent factors and how credentials/authenticators are protected. Biometrics can serve as an inherence factor inside an authenticator, but you must evaluate the device, possession, user verification, and policy. Two face captures or face plus voice do not inherently create two independent factors if both rely on one compromised device/channel.

## 17. Fallback and Recovery

Users may lack a suitable camera, be unable to provide the chosen modality, have an injury, experience appearance changes, hit hardware faults, or prefer not to process biometrics. A reliable system requires pre-designed alternative paths.

Options:
- document checks and manual review;
- verification via an authoritative source or competent organization;
- using another proofing method suited to the assurance level;
- scheduling in-person verification when needed;
- supporting multiple authenticators/alternative methods;
- requiring step-up via passkey, security key, or an appropriate workflow.

Never use easily searchable personal knowledge questions or plain email as fallback for high-risk proofing. Never let support staff bypass PAD or match failures without approval, evidence, and auditing.

### Re-Enrollment and Template Replacement

When changing devices or modalities:
1. Re-authenticate/verify the account/identity at an appropriate level.
2. Capture a new sample through a flow with PAD/quality gates.
3. Bind the new template to the right account.
4. Invalidate the old template per policy.
5. Audit and notify of the change.
6. Evaluate related sessions/credentials if compromise is suspected.

## 18. Common Design Flaws and Attacks

| Flaw / Attack | How It Occurs | Defense |
| --- | --- | --- |
| **Enrollment takeover** | Attacker binds their template to a victim's account | Reauthentication, account binding, and auditing before enrollment. |
| **Photo/video replay** | Using pre-recorded photos or videos | PAD, appropriate challenges, and capture-chain integrity. |
| **Deepfake/face swap** | Synthetic media mimicking a real person | Independently evaluated PAD, injection detection, and risk-based review. |
| **Virtual camera injection** | Injecting media before the analysis step | Capture-path protection, app/device integrity, and transaction binding. |
| **Template theft** | Compromise of the template store | Encryption, isolation, least privilege, key management, and incident plan. |
| **Cross-service linkage** | Using identical templates to correlate users across services | Template protection/transformations and prohibiting off-purpose reuse. |
| **False accept** | Unsuitable threshold or model | Evaluate FMR/FNMR at the operating point and apply risk policy. |
| **False reject** | Capture conditions or model wrongly reject legitimate users | Quality guidance, bounded retries, alternative path. |
| **Demographic performance gap** | Performance varies across groups | Subgroup evaluation, pilots, vendor governance, and remediation. |
| **Replaying vendor results** | Reusing an old match result for a new transaction | Transaction ID, nonce, expiry, and response signature. |
| **Client-side boolean trust** | Browser asserts PAD/match succeeded | Verify results from a trusted service on the server. |
| **Insider misuse** | Staff accessing samples outside purpose | RBAC, dual control, auditing, and alerts. |
| **Weak fallback** | Attacker bypasses biometrics via weak email/support | Commensurate recovery assurance and exception controls. |
| **Over-retention** | Raw video/templates kept indefinitely | Retention schedule, deletion workflow, and auditing. |

## 19. API and Server-Side Decision Example

A flow can use a server-generated transaction ID:

~~~http
POST /identity-proofing/biometric-sessions
Authorization: Bearer <authenticated-session>
Content-Type: application/json

{
  "evidenceId": "evidence-882",
  "modality": "FACE",
  "purpose": "REMOTE_IDENTITY_PROOFING"
}
~~~

The server verifies the account and proofing eligibility, creates a short-lived transaction, and returns policy-scoped capture parameters. The client submits samples directly over the designed channel or to a verified vendor endpoint.

Processing results from the service must be bound to the transaction:

~~~json
{
  "transactionId": "proof-2026-0042",
  "status": "MATCH",
  "padStatus": "PASS",
  "qualityStatus": "PASS",
  "referenceId": "evidence-882",
  "modelVersion": "biometric-model-v7",
  "evaluatedAt": "2026-11-22T10:15:00Z",
  "decisionReference": "decision-901"
}
~~~

This is an illustrative response; in production, require a signature or authenticated service-to-service channel, verify issuer/service identity, transaction binding, freshness, schema version, and one-time state so results cannot be replayed.

Decision pseudocode:

~~~java
ProofingDecision evaluateBiometricResult(
        VerifiedBiometricResult result,
        ProofingTransaction tx) {

    transactionStore.requireActive(tx.id());
    resultVerifier.verifyServiceSignature(result);
    resultVerifier.requireTransaction(result, tx.id());
    resultVerifier.requireFresh(result.evaluatedAt(), clock.instant());

    if (!result.padPassed()) {
        return ProofingDecision.reviewOrReject("PAD_FAILED");
    }
    if (!result.qualityPassed()) {
        return ProofingDecision.retryOrAlternative("QUALITY_INSUFFICIENT");
    }
    if (result.status() == MatchStatus.INCONCLUSIVE) {
        return ProofingDecision.manualReview("INCONCLUSIVE");
    }
    if (result.status() != MatchStatus.MATCH) {
        return ProofingDecision.retryOrAlternative("NON_MATCH");
    }

    // Match is one signal; policy also checks evidence and reference sources.
    return proofingPolicy.evaluateAllEvidence(tx, result);
}
~~~

This is pseudocode, not a biometric algorithm or PAD library. Never write your own image-matching algorithm for production based on this example. The policy engine must check reference source, identity evidence, transaction state, retry limits, and legal/business requirements.

## 20. Testing Biometrics and Identity Proofing

| Test Case | Expected Outcome |
| --- | --- |
| Valid sample matching verified reference | Record match result and continue proofing evaluation. |
| Sample from another person | Non-match; do not link account. |
| Poor-quality sample | Quality failure/inconclusive; guide recapture or fallback. |
| Printed photo in front of camera | PAD detects within evaluation scope; do not issue proofing pass. |
| Replayed video | PAD/challenge detects and rejects or routes to review. |
| Deepfake/face swap | Evaluated under PAD and injection controls; do not assume one test catches all cases. |
| Media injection via virtual camera | Capture integrity/transaction controls detect or route to review. |
| Client sends fake `padPassed=true` | Server ignores client assertion; trusts only verified service result. |
| Vendor result with wrong transaction ID | Reject. |
| Stale or already-used vendor result | Reject per freshness/one-time policy. |
| Invalid service response signature | Reject and audit. |
| Reference lacking provenance | Do not accept match as complete proofing. |
| User unable to enroll | Provide alternative path; do not lock out of service unnecessarily. |
| Repeated false rejections | Rate-limit, support, and review; do not lock indefinitely automatically. |
| Performance disparity across groups | Detect via subgroup analysis and remediate. |
| Template accessed by unauthorized role | Deny and audit. |
| Raw sample past retention | Delete on schedule and verify deletion. |
| User withdraws consent where applicable | Handle per policy/law and assess impact on account. |
| Template compromised | Incident response, revoke/replace representation if architecture supports, re-proof as needed. |
| Re-enrollment for existing account | Reauthenticate, verify binding, and audit. |
| Match succeeds but document is invalid | Proofing fails; biometric match does not override evidence failure. |
| Service timeout | Technical error state; never treat as a match. |

### Operating-Point Evaluation

Tests must measure at the intended deployment threshold and on the target population/devices. Specify:
- dataset and sampling method;
- modality, sensor, and capture conditions;
- threshold/model version;
- metric definitions;
- FMR/FNMR or FAR/FRR;
- FTA/FTE;
- PAD attack species tested;
- subgroup performance;
- latency and manual review rate.

Never report only an EER or a single average accuracy without stating the operating threshold and test context.

## 21. Operations, Auditing, and Incident Response

Audits can record:
- proofing transaction ID;
- internal account/applicant ID;
- reference/evidence ID and source;
- modality and model/version;
- quality/PAD/match status;
- timestamp, operator/service identity, and reason code;
- final decision and policy version;
- retries/reviews and approvers.

Do not log raw samples, templates, photos/video/audio, tokens, or unnecessary personal info. If investigative evidence is needed, store it in a separate protected store with explicit access controls, retention, and auditing.

When template or biometric data exposure is suspected:
1. Scope the affected systems, tenants, modalities, templates, and timeframe.
2. Block unauthorized access and preserve needed logs.
3. Revoke service/operator access and rotate related keys.
4. Assess whether raw samples/templates were accessed, exported, or cross-service linked.
5. Identify affected accounts/transactions and whether re-proofing or additional credentials are needed.
6. Execute notifications per applicable obligations.
7. Remediate the access path, test, and review similar data stores.

Never promise users they can "change their face" after a template breach. Depending on architecture, you can swap other credentials, apply template transformation, revoke enrollment, or execute re-proofing; clearly communicate the limitations.

## 22. Case Study Exercise

A financial service allows opening accounts remotely. Users photograph an ID document and record a selfie video. The system uses a vendor for PAD and face matching against the document photo. When the vendor returns `match=true`, the backend immediately creates the account. Video data and templates are stored indefinitely "for investigations." Some user groups experience high false-rejection rates, and support can bypass biometrics via email alone.

**Tasks:**

1. Explain why `match=true` is insufficient to complete identity proofing.
2. Design steps for document checks, reference source checks, PAD, quality, and matching.
3. Identify which data must be retained, which should be deleted early, and why.
4. Propose how to measure FMR/FNMR and FTA/FTE across groups and realistic thresholds.
5. Design fallback/review for users experiencing false rejections or unable to use a camera.
6. Protect vendor results against replay or spoofing.
7. Build a response procedure if templates are exposed.

**Analysis guide:** Validate document and sources first; bind transactions to applicant/evidence; verify service responses, PAD, quality, freshness, and reference provenance; then evaluate overall policy. Separate raw video, templates, and audit decisions with purpose-bound retention. Measure metrics at operating thresholds on the target population. Fallbacks need alternative evidence/review with commensurate assurance, not just email. Vendor results require service authentication, transaction ID, timestamp, and one-time handling. Template incidents require containment, access revocation, breach impact assessment, and proper remediation/notification.

## 23. Review Checklist

- [ ] Biometric purpose is clearly defined within identity proofing or authentication.
- [ ] 1:1 verification is distinguished from 1:N identification.
- [ ] Identity evidence and reference sources are independently verified.
- [ ] Enrollment binds to accounts via trusted sessions and authorization.
- [ ] Raw samples and templates are classified, protected, and given separate retention.
- [ ] Quality gates and PAD are evaluated against the threat model.
- [ ] Match thresholds are chosen by risk and operating point, not marketing scores.
- [ ] FMR/FNMR, FAR/FRR, and FTA/FTE are clearly defined and measured on a suitable population.
- [ ] Subgroup performance and accessibility are evaluated.
- [ ] Alternative paths, human review, and an appeals workflow exist.
- [ ] Templates are not treated as rotatable passwords or harmless data.
- [ ] Encryption, access control, key management, isolation, and auditing are implemented.
- [ ] Client-side PAD/match booleans are never trusted; service results are authenticated and transaction-bound.
- [ ] Anti-replay, freshness, and one-time handling exist for proofing results.
- [ ] Local passkey biometrics are distinguished from remote biometric proofing.
- [ ] Modality or MFA assurance is never inferred beyond protocol-verified signals.
- [ ] Recovery/re-enrollment does not create a weak bypass.
- [ ] Incident response exists for raw sample/template exposure and vendor compromise.

## 24. Takeaways

**Biometric verification compares a biometric sample against a reference template, typically in a 1:1 model; it is a probabilistic signal in identity proofing, not standalone proof of an entire identity.** Trustworthy design requires verifying reference sources, controlling enrollment, quality, and PAD, selecting thresholds by risk, measuring subgroup error rates, protecting templates, and offering fallbacks with appropriate assurance.

When reviewing a flow, ask: **Where does the reference template come from? Is the enrolling person authorized to bind a template to the account? What attacks does PAD test for? Was the threshold evaluated under real conditions? Who can access templates and when is data deleted? What path exists for users who cannot use biometrics? Is a match result being mistaken for authentication or authorization?**
