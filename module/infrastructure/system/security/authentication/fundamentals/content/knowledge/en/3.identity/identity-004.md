# Identity evidence

## 1. What question does identity evidence answer?

**Identity evidence** is a document, record, confirmation, or signal that can be used to support a claim about an identity. Examples include government-issued documents, records in a trusted database, digital identity attestations, or confirmation of control over an email address or domain name. The value of evidence depends on **exactly what it proves**, its issuing source, how it is checked, and how it is bound to the interacting subject.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, identity evidence bridges *Identity* with credentials, passwords, MFA, passkeys, certificates, sessions, and tokens. To design secure authentication flows, three questions must be separated:

| Question | Process | Desired outcome |
| --- | --- | --- |
| "Who is this person or organization, and what supports the claimed attributes?" | **Identity proofing**: establishing and verifying identity | Identity profile with appropriate attributes and trust level |
| "Does the logging-in subject control the credential already bound to that profile?" | **Authentication**: verifying via password, MFA, passkey, key, certificate… | Authentication event and recognized principal |
| "What is this principal permitted to do with a specific resource?" | **Authorization**: checking policies and permissions | Decision to permit or deny the operation |

A system can authenticate very strongly with passkeys yet **have no knowledge of the user's legal name** if the account was created pseudonymously. Conversely, a registration profile holding an ID photo does not prove that the person logging in **right now** is the subject shown on that document. The two cases require different kinds of verification.

> Principle: identity evidence is only meaningful within the **scope of the verified claim**. "Controlling a mailbox" does not mean "being the person named on a document"; "holding a valid certificate" does not mean "having all access permissions."

## 2. Distinguishing claim, evidence, credential, and principal

A system typically progresses from an initial statement to an identity used in the application:

1. **Claim:** "I am Nguyen A," "I own the domain `example.test`," or "I belong to organization X."
2. **Evidence:** documents, records, confirmations from trusted sources, or mechanisms proving control over a resource that supports the claim.
3. **Proofing/verification:** assessing whether the evidence is genuine, valid, still current, and connected to the requesting person/device.
4. **Identity record and principal:** the application establishes an internal identifier, such as a system-immutable subject ID; verified attributes are attached to this record.
5. **Credential:** password, passkey key, private key, MFA factor… registered and bound to the principal for future authentication.

| Term | Example | What NOT to infer |
| --- | --- | --- |
| Identifier | Internal user ID, email, account number, IdP subject ID | That the identifier itself proves the user owns the identity |
| Self-asserted attribute | Full name entered by the user | That the data has been confirmed by an authoritative party |
| Identity evidence | Valid ID document, registry confirmation, proof of domain control | That every attribute in the evidence remains true forever |
| Authenticator / credential | Passkey, password, private key bound to account | That the credential itself proves the legal name of the user |
| Authentication assertion | Confirmation from an IdP that a subject just logged in | That the app may skip checking issuer, audience, and context |
| Principal | Identifier used by the app after successful authentication | That the principal inherently has access to every resource |

**Example:** A user signs up with an email and clicks a verification link. The system has evidence that the user *could access the mailbox at the time of verification*. That does not prove their full name, age, residential address, or company representative status. If the app is just a forum, that level of trust may suffice; if it provides regulated financial services, evidence requirements will differ.

## 3. Common groups of evidence

There is no single "strongest" evidence type for all claims. Selection depends on the attributes to establish, trusted sources, and operation risk.

| Evidence group | Examples | Claims typically supported | Limits and checks required |
| --- | --- | --- | --- |
| Authoritative-issued documents | National ID, passport, appropriate license | Name, date of birth, certain legal attributes | Forgery/tampering; genuine document stolen; expiration; data mismatch |
| Records or confirmations from trusted sources | Registry databases, authoritative service providers | Current attributes, legal status | Access rights, freshness, confirmation scope, record accuracy |
| Communication channel control evidence | Email link, phone-delivered OTP | Ability to control email/phone at a point in time | Forwarding, mailbox takeover, SIM swap; does not prove legal identity |
| Digital resource control evidence | DNS challenge for domain, proof of source-account control | Protocol-defined control of a resource | Control can change; compromised account; must prevent replay |
| Digitally signed certificates / attestations | X.509 certificate, digital credential from trusted issuer | Issuer-attested attributes, control of corresponding key | Trust anchor, chain, revocation, expiration, subject mapping, and usage scope |
| Federated identity via IdP | Verified OIDC ID token, SAML assertion | IdP asserts subject and attributes under trust contract | Not all claims are proofed equally; must verify protocol and issuer |
| Fraud-prevention supporting signals | Device history, request velocity, IP, suspicious behavior | Context and risk scoring | Can be inaccurate; insufficient alone to assert a person's identity |

Two distinctions are frequently overlooked:

- **Issuing source vs. presenter:** an image of a "government-issued document" uploaded by a user still requires verifying document authenticity and its link to the submitter. Reading the agency name printed on an image is not enough.
- **Attribute evidence vs. ownership evidence:** proving control of an email confirms a communication channel; proving a human is the legal owner of an account may require a different workflow.

In modern systems, supporting signals can assist fraud assessment, yet should never silently turn into trusted legal identification.

## 4. Evaluating evidence quality across dimensions

"Having a document" does not mean "verified." Good design records **which claim** the evidence supports and which checks it has passed.

### 4.1. Provenance, authenticity, and integrity

- **Provenance:** who issued the evidence, through what channel, and why should the verifier trust that source?
- **Authenticity:** are there signs of forgery, alteration, cloning, or an invalid issuing source?
- **Integrity:** was the evidence modified after issuance? A valid digital signature can verify integrity and signer provenance, provided the public key and trust chain are properly verified.
- **Validity:** is the document unexpired, unrevoked, not superseded, and still fit for the intended purpose?

For example, a validly signed TLS certificate is only useful when the application also checks expected identity, validity period, trust chain, key usage fields, and revocation status if policy requires.

### 4.2. Binding evidence to the right subject

Whether a document **is genuine** and whether the person submitting it **is authorized to use it** are two different propositions. In human identity proofing, matching data, portrait photos, in-person checks, or well-designed remote flows can help evaluate this binding. However, biometric recognition has error rates; photos, videos, or liveness checks can also be attacked with spoofing and deepfakes.

For machine/service identities, binding typically means **proving control of the private key** paired with a certificate/credential, then mapping the key or subject to a managed service. Never treat a certificate appearing in a request without proof of key possession as authenticated.

### 4.3. Freshness, revocability, and fitness for purpose

Evidence can be accurate at issuance yet no longer true at time of use: a domain changed owners, an employee left an organization, a certificate was revoked, or a phone number was transferred to someone else. Therefore, distinguish:

- **Issued at:** when the evidence was issued.
- **Verified at:** when the system actually checked it.
- **Expires at / refresh by:** when the evidence, attribute, or verification result must be revisited.
- **Revocation status:** revocation state when supported by the mechanism.
- **Permitted use:** scope of relying parties and purposes for which the evidence is valid.

Do not set a blanket rule like "evidence older than N days is invalid" across all evidence types; age, risk, and regulatory requirements vary by attribute and system. Freshness of **identity proofing** is also distinct from the most recent authentication time of a session.

### 4.4. Independence and auditability

Two seemingly distinct sources may both copy the same flawed initial record. For instance, two websites reusing self-reported data from one individual do not constitute two independent pieces of evidence. When designing high-assurance workflows, examine true provenance, verification methods, and auditability of each conclusion while collecting only necessary data.

## 5. Workflow from evidence to identity profile

An identity proofing workflow commonly includes the following steps. The naming is a **reference design model**, not a requirement that every product implement it verbatim:

1. **Identify the claim to prove:** e.g., "user is at least 18 years old" or "service controls a specific hostname." Avoid collecting a whole dossier when only one attribute needs confirmation.
2. **Identity resolution:** resolve and match to prevent duplicate records or mis-attaching to the wrong person. Account for both **false match** (wrongly merging) and **false non-match** (wrongly splitting) risks.
3. **Collect evidence over a secure channel:** specify accepted evidence types, clearly state purpose, protect transit, and restrict copying.
4. **Evidence validation:** check authenticity, integrity, validity, and issuing source.
5. **Identity verification:** check that the evidence connects to the exact requesting subject and target claim.
6. **Make a decision:** accept, request additional evidence, escalate to manual review, or reject per policy and risk level.
7. **Create/update identity record:** attach attributes, status, and confirmation source to the internal identifier; record timestamp, outcome, and policy version.
8. **Credential registration and lifecycle management:** bind passkey, password/MFA, or suitable mechanism to the principal; re-verify on sensitive changes, detected risk, or trust expiration.

~~~mermaid
flowchart TD
    A[Identity claim to prove] --> B[Select evidence based on risk]
    B --> C[Collect and secure channel]
    C --> D[Validation: source, integrity, validity]
    D --> E{Evidence valid?}
    E -- No --> R[Reject or request more]
    E -- Yes --> F[Verification: bind to right subject]
    F --> G{Trusted enough for purpose?}
    G -- Not yet --> H[Further checks or manual review]
    G -- Yes --> I[Identity record + provenance]
    I --> J[Credential registration/binding]
    J --> K[Subsequent authentication via credential]
    K --> L[Session/token + authorization check]
~~~

**Critical decision point:** evidence can pass validation while verification still fails. A genuine passport stolen by someone else does not automatically make the bearer the subject of the profile.

## 6. Data model: storing conclusions and verification sources

A system should separate **raw evidence**, **verification results**, **verified attributes**, and **authentication credentials**. The TypeScript example below describes an **internal contract** only, not a standard API or format:

~~~ts
type EvidenceKind =
  | "government_document"
  | "trusted_registry"
  | "verified_email_control"
  | "domain_control"
  | "issuer_attestation";

type EvidenceResult = {
  evidenceId: string; // Reference ID, does not contain document data
  kind: EvidenceKind;
  claim: string; // Example: "control:domain:example.test"
  issuerOrSource: string;
  validatedAt: string;
  boundToSubjectAt?: string;
  expiresAt?: string;
  status: "verified" | "pending" | "rejected" | "revoked";
  policyVersion: string;
  verificationMethod: string;
};

type IdentityRecord = {
  subjectId: string; // Stable internal identifier within system scope
  verifiedAttributes: Record<string, unknown>;
  evidenceReferences: string[];
  identityProofingStatus: "unverified" | "partial" | "verified";
};
~~~

For example, concluded data might be stored as follows:

~~~json
{
  "subjectId": "usr_91af",
  "evidenceReferences": ["ev_02c1"],
  "verifiedAttributes": {
    "email": "member@example.test"
  },
  "identityProofingStatus": "partial"
}
~~~

In this example, **`partial`** merely indicates that the application verified a subset of attributes under **internal policy**. It is not a standardized assurance level and must never be interpreted as "legally identity-proofed."

Design notes:

- Store only **outcomes and references** in business profiles whenever possible; raw documents/images or biometric data require separate storage with strict access controls, retention periods, and deletion policies.
- Never store passwords, private keys, OTPs, or recovery codes as identity evidence; those belong to authentication and secret management.
- Records must indicate **which claim** was verified, **by which source**, **under which policy**, **at what time**, and **whether it remains valid**, instead of a bare boolean like `"verified"`.
- Verification status does not automatically grant administrative rights. Authorization must still evaluate principal, resource, action, and policy at request time.

## 7. Distinguishing identity assurance from authentication assurance

Frameworks such as **NIST SP 800-63** distinguish requirements for identity proofing (*identity assurance*) from requirements for authentication (*authentication assurance*). Implementers should consult the applicable standard version and regulations rather than arbitrarily assigning assurance labels to a protocol or document.

Several scenarios illustrate this independence:

| Scenario | What is known about identity | What is known about the login event |
| --- | --- | --- |
| Anonymous forum account using passkey | Only internal identifier known; legal name may be absent | Evidence of control over key bound to account; passkey aids phishing resistance |
| Thoroughly identity-proofed customer profile logging in with weak password | Set of identity attributes verified per policy | Current authentication event may fall short of account protection needs |
| User enters application via OIDC SSO | Assertion about subject and IdP-provided claims | Depends on method, auth time, and IdP policy; app must verify token |
| Service using mTLS with valid certificate | Workload/subject identity mapped via PKI | Peer proved control of corresponding key in handshake, if properly checked |

**Passkey:** WebAuthn lets a relying party verify that a device/authenticator controls a registered private key, along with bindings to RP ID, origin, challenge, and policy flags. This defends against phishing and challenge replay, yet **does not inherently prove name, date of birth, or legal status**.

**ID token:** an OIDC ID token is an assertion from issuer to client, requiring verification of signature, issuer, audience, expiration, and session/request bindings like nonce when applicable. An email claim marked verified in an IdP usually only reflects **how the IdP verified the email under its contract**. Do not elevate it into legal certification or use an ID token as an API access token.

**Certificates:** X.509 certificates can carry identity or attributes under PKI, yet only when the system trusts the right CA, checks the chain, key usage, validity period, revocation, and appropriate subject mapping. A certificate does not automatically grant access to a specific resource.

**MFA:** adding an OTP or biometric factor to login increases confidence in credential control per policy, yet does not retroactively increase trust in unverified identity attributes.

## 8. Three practical design scenarios

### 8.1. Learning account registration with email

**Goal:** establish a unique account with a controlled contact channel.

1. User enters email and requests registration.
2. Server generates a random, single-use, time-limited challenge; sends it via email with rate limiting applied.
3. User confirms the challenge within the bound flow context; server consumes the challenge to prevent replay.
4. System marks **email verified at time T**, issues an internal subject ID, and allows registering a passkey or login method.
5. If the user changes email, the system requires re-verifying the new email and may re-authenticate old sessions based on risk.

**Accurate conclusion:** the user proved control of the mailbox at verification time. Do not display "Legal identity verified" based solely on email.

### 8.2. Platform requiring legal attribute proofing

**Goal:** e.g., must verify name and age per business policy or applicable regulation.

- System selects suitable evidence sources: documents or accepted verification databases/providers.
- Validates the document and issuing source, while verifying the presenter has a legitimate link to that identity.
- Handles mismatches or suspected fraud with additional checks/manual review, alongside an auditable appeals process.
- Stores only required attributes (e.g., an "of age" result if that is what the business needs), provenance, verification time, and outcome; protects/deletes raw source data per applicable rules and retention limits.
- After proofing, the user still registers credentials and authenticates on subsequent visits.

**Notable risks:** forged documents, stolen genuine documents, face swapping, deepfakes, matching errors, and staff mistakes. No single signal eliminates all these risks.

### 8.3. Internal service identification with mTLS

**Goal:** service A accepts connections only from registered service B.

1. Infrastructure issues an appropriate certificate to workload B via an authenticated issuance flow.
2. A or its gateway verifies chain, validity, key usage, expected workload name, revocation per design, and proof of private key possession in TLS.
3. Verified Subject/SAN is mapped to an internal principal, e.g., `"inventory-reader"`.
4. Authorization checks whether that principal may call the specific endpoint and resource.
5. When B leaves the cluster or is replaced, the system must manage certificate lifecycle and associated permissions.

Here, the certificate is evidence of workload identity within a trusted PKI; it is not evidence of the legal identity of an engineer operating B.

## 9. Threat model: how can evidence be attacked?

| Threat | Scenario | Controls to consider |
| --- | --- | --- |
| Forging or altering evidence | Edited ID image; tampered metadata | Verify source and integrity; validate against issuing system when authorized |
| Using someone else's real evidence | Stolen documents, leaked data | Workflow binding the right person to the evidence; risk checks, mismatch handling |
| Replay | Reusing email link, OTP, WebAuthn response, or old video clip | Expiring nonce/challenge, session/transaction binding, single-use consumption |
| Phishing or channel hijack | Attacker controls mailbox/OTP or fake IdP page | Passkey/WebAuthn where suitable, verify origin/issuer, alert on info changes |
| Forging link confirmation | Attaching internal account to an IdP account with matching email | Bind by issuer + subject pair and require authenticated/consented linking flow |
| Self-asserting false attributes | User edits age or role in request | Trust only verified data from authoritative sources, never client-sent values |
| Deepfake or biometric spoofing | Fake video/photo bypassing recognition check | Layered checks, error-rate evaluation, manual review, updated defenses |
| Compromised or faulty trust source | IdP issues wrong claim, CA mis-issues certificate | Limit trust anchors, audit sources, revocation policies, and incident response |
| Abusing recovery flows | Using email reset or weak recovery to take over a proofed account | Commensurate recovery policy, step-up, alerts, and session revocation |

Attacks do not solely target stealing evidence. An adversary may exploit **bypasses**, such as re-registering a passkey, changing an email, self-attaching a federated identity, or recovering an account through a method weaker than standard login.

## 10. Identity linking and account recovery

In federation, an application may encounter two assertions with the same email yet **different issuers**. Those two assertions do not automatically refer to the same person. Safe linking keys typically require a verified **issuer + subject** pair; linking to an internal account must rely on a proper workflow, such as the user already being signed into the existing account and re-authenticating when needed.

Flawed reasoning example:

~~~text
if idp.email == existingAccount.email:
    attachNewIdentity(existingAccount)
~~~

Better reasoning:

~~~text
validateFederationAssertion()
resolveIdentityByTrustedIssuerAndSubject()

if linkingRequested:
    requireAuthorizedAccountLinkFlow()
    verifyControlOfExistingAccount()
    verifyNewExternalIdentity()
    applyRiskAndReauthenticationPolicy()
    recordAuditEvent()
~~~

This is **pseudocode**, not complete implementation code. Specific linking mechanisms and safeguards depend on the threat model.

For account recovery, a password reset email or recovery code proves **control of a recovery channel/method**, not necessarily the same level of certainty as initial identity proofing. Before allowing changes to critical credentials, the system must weigh account-takeover risk and protect accordingly: attempt limits, single-use challenges, short expiration, notifications via old channels where feasible, session/token rotation/revocation, and manual review for sensitive cases.

If suspected fraud occurs or key attributes change (legal name change, organizational status change), the application also needs **re-proofing** or claim re-verification rules. Proofing once at registration should not be assumed valid for the entire identity lifecycle.

## 11. Privacy and operational responsibility

Identity evidence may include sensitive data: document numbers, addresses, facial images, dates of birth. Sound identity proofing must simultaneously manage leakage and misuse risks.

1. **Minimization:** request only attributes required for the decision. If only `"over 18"` is needed, consider storing the confirmation result rather than full ID images when lawful and fit for purpose.
2. **Purpose and transparency:** clearly communicate why data is collected, who processes it, and how it is used; ensure an appropriate lawful processing basis.
3. **Data protection:** encrypt in transit and at rest, enforce access controls, audit access, and restrict staff and vendor retrieval.
4. **Data lifecycle:** set retention limits, deletion, or anonymization mechanisms as appropriate; do not extend raw data retention just for debugging convenience.
5. **Prevent operational leaks:** never place ID images, OTPs, passkey assertions, raw ID tokens, or sensitive attributes into logs, URLs, error messages, or analytics tools.
6. **Exception handling:** provide error correction, manual review, and false-match/false-rejection monitoring; mitigate discrimination arising from data quality or algorithmic bias.
7. **Avoid unnecessary third-party trust:** when engaging a proofing vendor, understand which claims they verify, their methods, and their limits; do not automatically treat their `"verified"` label as maximum assurance.

Mechanisms supporting **selective disclosure** in digital credentials can help prove an attribute without revealing an entire dossier. Even then, signatures, freshness, revocation status, holder binding, and verifier acceptance must still be checked; a `"verifiable"` format does not by itself guarantee truthful content or a trustworthy issuer.

## 12. Checklist for reviewing identity evidence design

| Review question | Sign of proper design |
| --- | --- |
| Which **specific claim** does the system want to verify? | Every evidence request ties to a purpose, with no over-collection |
| What exactly does the evidence support? | Does not infer "legal name verified" from "email verified" |
| Who issued it and why is that source trusted? | Issuer/provenance and trust scope are clearly documented |
| Is the evidence genuine, intact, and unexpired? | Validation covers validity, signature/source, and revocation status where needed |
| Is the evidence bound to the right subject? | Dedicated verification/holder-binding step exists |
| Can the evidence be reused or forged? | Flow-bound challenge with TTL and protocol-level anti-replay |
| How is the outcome stored? | Conclusion recorded per claim, source, time, policy; raw data restricted |
| What happens when IdP, email, or account changes? | Policies exist for account linking, re-proofing, recovery, and revocation |
| Is proofing level confused with authentication level? | Identity profile and session/MFA are evaluated via two separate mechanisms |
| Are false matches, false rejections, and fraud handled? | Safe review path, correction flow, and auditing exist |
| How far can a receiver trust assertions/tokens? | Verify issuer, audience, signature, expiration, context, and permissions |
| Is privacy properly controlled? | Minimization, protection, retention limits, access control, and processing basis |

### Three practice questions

**Scenario A:** A user logs in with a passkey and edits the "full name" field on their profile page. Can the system declare the full name verified? **No**, unless an independent identity proofing process confirms that attribute. A passkey only authenticates control of the account's key.

**Scenario B:** Two IdPs return the same email and both report the user logged in successfully. Should the two subjects be merged automatically? **No.** Each issuer's assertion must be verified, subjects checked, and an authorized identity-linking flow applied.

**Scenario C:** A valid client certificate is sent in a request, yet the application has not verified the private key or checked whether the subject belongs to the expected workload. Should an internal principal and read permissions be assigned? **No.** Neither binding evidence nor an authorization decision has been established.

## 13. Key takeaways

**Identity evidence** is the basis for evaluating a **claim about a subject or attribute**. To trust a conclusion, you must know the issuing source, scope, authenticity, validity, forgery resistance, and how the evidence binds to the right subject. A profile may be thoroughly proofed yet still require strong authentication on every access; conversely, strong authentication does not create unverified identity attributes.

When designing real-world flows, articulate precisely: **"Which claim was verified, by what evidence, from which source, when, for which subject, and for what purpose?"** Only then decide what credentials, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery must guarantee to defend against phishing, replay, and login abuse.
