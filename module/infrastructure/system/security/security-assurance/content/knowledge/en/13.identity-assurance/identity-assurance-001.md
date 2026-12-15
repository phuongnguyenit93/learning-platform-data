# Identity proofing

## Learning objectives

After this lesson, you will be able to:

- Explain what **identity proofing** is, along with its purpose and limits within an **identity assurance** program.
- Distinguish **identity resolution**, **evidence validation**, **identity verification**, and **enrollment/account binding** from **authentication**, **authorization**, and **account recovery**.
- Select verification levels based on **business risk and impact on individuals**, rather than requiring every user to submit identity documents by default.
- Identify scenarios involving **impersonation, synthetic identities, duplicate/misbound records, forged evidence, social engineering, and account takeover**, and design controls and remediation approaches.
- Define requirements for **privacy, data minimization, evidence protection, accessibility, human review, and vendor governance**.
- Design a proofing workflow for a Java/Spring Boot learning platform, binding verified outcomes to a **stable digital identifier** and testing business authorization.
- Build a **Claim – Argument – Evidence** dossier to evaluate proofing effectiveness across development, release, operations, and audit.

## 1. What is identity proofing?

**Identity proofing** is the process of collecting and evaluating information/evidence to establish an appropriate level of confidence that **a person requesting to establish or link a digital identity actually corresponds to the claimed identity**. Proofing typically occurs when registering an account that requires higher trust, linking an official record, granting sensitive permissions, or recovering an existing identity.

For example, a learner may create an account to view free courses using only an allowed registration method. However, to issue a **certificate tied to a real identity** or link exam results to an official school record, the organization may require **additional evidence that the person acting is indeed the person belonging to the corresponding learner record**.

Proofing is an **assessment of identity evidence**, not a guarantee against impersonation. The level of confidence depends on the method, data sources, evidence quality, threat model, exception handling, and freshness of the result. When the risk context changes, a past proofing conclusion may no longer be sufficient for a new purpose.

In the **SECURITY_SECURITY_ASSURANCE** module, the focus is not merely on whether "the workflow has an ID check step." We need to demonstrate that **identity objectives are properly defined, proofing measures match the risk, controls work on critical test cases, and decisions are traceable**.

### 1.1. A clear distinguishing example

A person accesses `/api/certificates/issue` using an account that has logged in successfully. That account may use a valid email, a strong password, and MFA. Those facts still **do not prove** that the person is the learner in the official academic record.

Three assertions must be distinguished:

1. **Authenticated:** the caller proves control over the login method associated with the digital account.
2. **Proofed as required:** there is appropriate evidence of the link between the caller and the claimed identity/record.
3. **Authorized to issue the certificate:** the caller has the business permission to perform this action for the specific learner, course, and result.

These three conditions complement each other. A successfully proofed account **is not automatically granted administrative privileges**; an account with the `ADMIN` role **cannot arbitrarily declare** that another user has been verified either.

## 2. Terms to distinguish

| Concept | Question addressed | Example in a learning platform |
| --- | --- | --- |
| **Identification** | With what identifier or attributes does the subject present themselves? | The user enters their full name, learner ID, and email. |
| **Identity resolution** | Is the information sufficient to distinguish the requested record from other records in scope? | Matching the learner ID against an existing record, handling multiple people with the same name. |
| **Evidence collection** | What evidence needs to be collected appropriately for the purpose? | Enrollment record controlled by the school or confirmation info from a trusted party. |
| **Evidence validation** | Is the evidence valid, appropriate, unexpired, and from a trustworthy source? | Checking record consistency and authenticating the issuing source. |
| **Identity verification** | Is the requester actually tied to the identity in the evidence? | Matching through an approved process or verifying via an independent trusted channel. |
| **Enrollment/binding** | To which digital account is the verified result securely bound? | Linking a learner record to an immutable digital identifier from the IdP. |
| **Authentication** | In this access session, does the user prove control over the authenticator/account? | Logging in with a passkey, password, or MFA per policy. |
| **Authorization** | What is the authenticated user allowed to do with a specific resource? | Only the learner or an authorized role may receive the certificate. |
| **Reproofing/recovery** | When information changes or an account is lost, how is trust legitimately restored? | Re-verifying when changing the learner's account link. |

**Validation** and **verification** are not the same. A document may show signs of validity without proving the person holding it is the rightful owner; someone controlling an email address is not automatically the person named on the school record. **Resolution** distinguishes records, yet finding a matching name record still does not verify who is requesting the link.

### 2.1. How proofing differs from authentication and authorization

```mermaid
flowchart TD
    A["Person declares identity or requests record link"]
    B["Resolution + evidence collection/validation"]
    C["Verification of requester against declared identity"]
    D{"Proofing result sufficient for purpose?"}
    E["Enrollment: bind to governed digital identifier"]
    F["Authentication for current access session"]
    G["Authorization by action and resource"]
    H["Allow business action within scope"]
    R["Additional review / reject / alternative channel"]
    A --> B --> C --> D
    D -->|Yes| E --> F --> G --> H
    D -->|No| R
```

In practice, an account may exist **before** proofing; a user can log in to complete the proofing workflow. The diagram illustrates **control function separation**, not necessarily a mandatory account creation order for every organization.

## 3. Selecting identity assurance levels by risk

**Not every digital interaction requires deep proofing.** Collecting too much evidence increases the risk of exposing personal data, creates friction, and excludes individuals without suitable documents or devices. Therefore, you must start from the **intended use of the identity** and the consequences of misbinding.

### 3.1. Assessment questions

1. Is the identity used to **grant sensitive privileges**, issue certificates, record official grades, or access personal data?
2. If an attacker **impersonates someone or misbinds an account**, who is harmed and to what extent?
3. Can **previously verified organizational records** be used instead of collecting new identity documents?
4. Is it necessary to verify **real-world legal identity**, or only to know that the account belongs to a valid member of an organization/group?
5. Do applicable regulations, contracts, or commitments impose additional requirements?
6. If proofing fails, is there an appropriate **human-assisted review**, appeal path, or alternative access?
7. Does the collected data need to be retained, for how long, and who is allowed to access it?

### 3.2. Analysis for three features

| Feature | Risk if identity is misbound | Illustrative approach |
| --- | --- | --- |
| Reading public lessons | Identity impact may be low. | Real-world identity verification may not be needed; use session/account per product needs. |
| Linking a student record with saved grades | Exposure of personal data or misbinding official progress. | Requires a trusted record source and a step verifying the requester has the right to link. |
| Issuing certificates or modifying official learner records | Possible identity fraud, falsified certificates, or harm to a real person. | Select a proofing workflow and additional checks with confidence aligned to consequences, keeping auditable decisions. |

These examples **do not mandate** that every certificate must check government ID documents. A school may have already verified the learner's identity at admission and allow using **trusted results from the registration system** if the transfer, binding, and freshness meet requirements. Avoid repeating intrusive steps just to "check a box."

### 3.3. IAL, AAL, and FAL do not replace each other

In digital identity guidance such as **NIST SP 800-63**, learners commonly encounter three assurance axes:

- **Identity Assurance Level (IAL):** confidence level that the claimed identity has been verified through a proofing process.
- **Authenticator Assurance Level (AAL):** confidence level in how the user authenticates control over an authenticator in a session.
- **Federation Assurance Level (FAL):** assurance level for how identity/authentication assertions are conveyed across a federated relationship between systems.

These concepts serve **different** aspects. Strong MFA can increase authentication assurance but does not automatically raise the proofing level. A good proofing outcome also cannot fix a misconfigured IdP federation, forged tokens, or bypassed business authorization.

Different editions and profiles of standards may specify different details regarding levels, evidence types, and execution methods. **Do not self-label a workflow as "IAL2/IAL3 compliant" merely because it collects document photos or selfies.** If a project needs to claim a specific compliance level, it must map against the **exact selected standard edition/profile**, all technical requirements, and verification evidence.

## 4. Identity proofing lifecycle

A workflow can be divided into the following functional phases, adapted for in-person/remote, human-assisted, or third-party-integrated models:

### Step 1 – Define purpose and subject

Define **why** proofing is needed, which record will be linked, and which assets and permissions depend on the result. Identify the requester, trusted systems, communication channels, and risk level. Document **success criteria and cases requiring review**.

For example: linking a digital account to a **school-managed learner record ID**, rather than proving every legal detail about that person for all activities on the platform.

### Step 2 – Identity resolution

Evaluate declared information to identify the **exact record within the organizational scope**, handling duplicates or inconsistencies. Names and dates of birth can collide; emails can change and be reassigned. Finding a unique record algorithmically **does not yet prove the requester owns the record**.

Outputs may be `RESOLVED`, `AMBIGUOUS`, or `NO_MATCH` per workflow, along with reasons. When two records are suspected duplicates, sensitive data should not be merged automatically without evidence.

### Step 3 – Collect appropriate evidence

Collect only the **exact type and amount of data needed**: enrollment records, verification details from an authoritative organization, permitted documents, or confirmation results from a trusted provider. Some purposes may require human-assisted methods, while many others can rely on records already confirmed by the school.

Prefer storing **result metadata** rather than raw document images when the business does not require keeping images. If documents must be retained, strictly control access permissions, retention periods, purposes, deletion mechanisms, and data subject request channels.

### Step 4 – Validation of evidence

Verify that evidence is **valid, intact, unexpired, and from a source trusted within scope**. Quality does not depend solely on image format, and may depend on confirmation against the issuing source or authoritative data where permitted.

For example, a syntactically valid student ID is not enough to confirm the record belongs to the requester. A realistic-looking document photo is also not guaranteed to be genuine or unaltered.

### Step 5 – Verification of the requester

Establish a basis that **the person requesting the link is the proper subject** corresponding to the validated information/evidence. Verification methods depend on the approach: staff-assisted interaction, confirmation via a trusted organizational channel, in-person verification, or a provider-controlled process.

If images/video/biometrics are used, threat modeling must address spoofing, replay, deepfakes, presentation attacks, and device quality; **liveness** checks can help but do not eliminate all spoofing by default. Biometrics are sensitive data with high risk because they cannot be revoked if leaked; privacy, necessity, accommodations for users unable to use that method, and corroborating evidence sources must be considered.

### Step 6 – Decision and enrollment

Produce outcomes such as `VERIFIED`, `REVIEW_REQUIRED`, `REJECTED`, or equivalent states per policy. The result must be securely bound to the **specific digital account** and **verified business record**. Ensure concurrent flows cannot misbind a record, and never allow clients to arbitrarily specify another person's identifier.

A valid proofing record **does not mean business privileges have been granted**: the authorization system must still verify that the requester has permission for the action/resource.

### Step 7 – Operations and re-verification

Define when results must be reviewed: changes to material record attributes, suspected fraud, account recovery, linking a new IdP, account lock/loss, discovery of duplicate records, or new sensitive tasks. Do not force all users to re-proof on an indefinite schedule without a risk basis.

```mermaid
flowchart TD
    A["Purpose + risk assessment"]
    B["Resolution within record set"]
    C["Collect minimal evidence"]
    D["Validation of evidence"]
    E["Verification of subject"]
    F{"Sufficient confidence?"}
    G["Enrollment: link record–digital subject"]
    H["Audit record + access control + monitoring"]
    I["Human-assisted review / reject"]
    J["Reproofing / account recovery on trigger"]
    A --> B --> C --> D --> E --> F
    F -->|Yes| G --> H --> J
    F -->|No| I
    J -->|Re-verification needed| C
```

## 5. Threat modeling for identity proofing

Risk sources do not reside solely in the form of the evidence. **Misbinding a record to an account** can cause consequences equal to or greater than failing to verify a document.

| Threat scenario | Exploitable condition/weakness | Consequence | Controls to consider |
| --- | --- | --- | --- |
| **Impersonating someone with a valid record** | Attacker knows full name, learner ID, and date of birth from public sources. | Links attacker's account to a real person's record. | Verify control via a trusted source/channel; do not rely on guessable attributes as sole evidence. |
| **Synthetic identity or fake record** | System relies entirely on unvalidated self-asserted data. | Creates untrusted records to obtain privileges/certificates. | Resolution, evidence validation, and risk-based review. |
| **Forged documents/images or digital signals** | Checking only format/image without source authentication or subject verification. | Accepting a false identity. | Integrity checks, tampering indicators, trusted verification channels, technology risk assessment. |
| **Replaying provider results** | Webhook fails to verify signature, freshness, event ID, or request binding. | Marks `VERIFIED` for the wrong person/session. | Source verification, anti-replay, transaction binding, idempotency, and auditable mapping. |
| **Account misbinding** | Client is allowed to send `learnerId` and system trusts it directly or merges by email. | Person A's account is bound to Person B's record. | Use identifiers from authenticated sources, server-controlled mapping, constraints, and conflict review. |
| **Insider override** | Reviewer can bulk-approve and bypass conditions without a trace. | Ineligible individuals receive trusted status. | Separation of duties, authority checks, rationale, audit trail, and sampling review. |
| **Post-proofing account takeover** | Weak recovery channel, no re-check when controller changes. | Attacker uses an account already marked as proofed. | Appropriate authentication, controlled recovery, trigger-based re-binding/reproofing. |
| **Proofing data breach** | Document photos stored publicly, logs record full details, unclear vendor retention. | Exposure of sensitive personal data usable for further impersonation. | Data minimization, encryption, RBAC/IAM, retention, secure logging, and third-party audits. |
| **False rejection or discrimination** | Image quality, device, language, or disability causes workflow failure. | Legitimate users cannot access services/learning. | Alternative channels, human-assisted review, error monitoring, and fair appeals. |

### 5.1. Prioritizing handling based on consequences

For official certificates, **false acceptance** can produce certificates under the wrong identity. However, **false rejection** also causes harm when legitimate learners are denied their rights. An assurance program must measure and govern **both failure types**, not just fraud catch rates.

An overly strict workflow without support channels can push users toward unofficial workarounds, increasing overall risk. Therefore, threat assessments must include user experience, accessibility, and privacy as factors affecting **workflow quality and trustworthiness**.

## 6. School-side proofing and third-party proofing

### 6.1. Using trusted organizational record sources

For a learner already verified at admission, the academic management system may serve as a **sufficiently trusted record source** for certain purposes. However, the following must be checked:

- **Provenance:** which system/school created the record, and who administers and modifies it?
- **Prior assessment level:** what did the admission step verify, and for what purpose?
- **Freshness:** are linkage details, learner status, and relationships still accurate?
- **Transfer mechanism:** through which channel are assertions/results sent, and are they signed, protected, and checked for replay?
- **Binding:** is the digital account linked to exactly one record and not hijacked by someone else?
- **Scope limits:** is organization A's proofing result suitable for a certificate issued by organization B?

Do not infer that an **email with a school domain** is official proof of identity. An address may be reassigned, transferred in control, or not uniquely tied to the learner.

### 6.2. Using an identity proofing provider

When contracting a document or identity verification service, the organization must still assess **shared responsibility** and cannot transfer all risk to the vendor:

| Component | Questions to ask |
| --- | --- |
| Service scope | Does the vendor verify legal identity, documents, channel control, or only analyze images? |
| Methods and limits | Does it support manual review, missing-document cases, low-quality devices, and sophisticated fraud? |
| Data and privacy | What does the vendor collect, share with whom, retain for how long, and what deletion/access mechanisms exist? |
| Returned result | Which issuer, subject, transaction, level/method, timestamp, and status are included in the assertion? |
| Integration protection | How are signatures, audience, freshness, TLS, replay, mapping, and key rotation verified? |
| Evidence and audit | Can proofing quality be verified without storing raw document copies? |
| Incidents and operations | Are there mechanisms to detect fraud, pause integration, correct erroneous results, and notify per agreement? |
| Contract termination | Is data/evidence handled properly, and how is traceability of past decisions maintained? |

**A `verified=true` flag returned by a vendor API** does not automatically guarantee fitness for purpose if the system does not know **who was verified, with what evidence, at what time, and in which transaction**, or if it accepts that flag from a client request.

## 7. Designing secure identity binding

One of the most dangerous flaws is **account misbinding**: the system proofs the right person but links that result to another person's account/record. Therefore, **binding** must be treated as a distinct security control.

### 7.1. Do not rely on mutable or reassignable fields

Do not treat full names, display emails, phone numbers, or self-declared IDs in requests as unique keys for long-term identity. For federated accounts, applications typically need an identifier pair from a **trusted issuer + stable subject identifier** (and tenant/organization constraints if applicable). Only trust the result after the authentication/token validation flow has passed.

Example internal binding data:

```text
Learning record: learner_id = 42         (Internal ID governed by school)
Digital account: issuer + subject        (Authenticated by trusted IdP)
Proofing transaction: provider + event  (Event with verified provenance)
Binding record: learner_id ↔ digital subject
Binding status: pending | verified | disputed | revoked
```

**An internal ID is not identity evidence by itself.** It is merely a record key; the verification process must conclude that the person requesting the link legitimately corresponds to that record.

### 7.2. Verifiable binding enforcement

Design conditions:

1. Proofing records are created from a **trusted backend channel**, not from user-supplied JSON.
2. Each event has an identifier and correlation to a prior **proofing request**; verify source, signature/transport, validity period, and replay according to the chosen protocol.
3. An actively bound record may require a **uniqueness constraint** and clear transfer/termination rules, enforced **atomically** in the database.
4. Do not automatically overwrite another binding during concurrent requests or when emails change; treat conflicts as requiring review.
5. Proofing results must be matched against the **authenticated account being linked**, not merely a `learnerId` in the URL.
6. Maintain an audit trail for creating/modifying/revoking links; staff performing manual handling must have proper authority and rationale.
7. Account recovery or IdP changes must enforce re-binding rules so initial assurance is not lost.

```mermaid
flowchart LR
    P["Registrant"] -->|"Login"| IDP["Trusted IdP"]
    P -->|"Request proofing"| APP["Enrollment service"]
    APP -->|"Correlated transaction"| PROVIDER["Proofing provider / school"]
    PROVIDER -->|"Source-authenticated result"| VERIFY["Verified result adapter"]
    IDP -->|"Authenticated issuer + subject"| APP
    VERIFY -->|"Transaction, result, proofing metadata"| APP
    APP -->|"Atomic bind, conflict check"| DB[("Learner identity links")]
    DB -->|"Scoped result"| SVC["Certificate/learning service"]
    ATK["User alters learnerId/email"] -.-> APP
```

The arrows represent the **data model and trust boundaries**; they do not mean the system may read `issuer + subject` directly from a frontend request. Assertions must be validated on the backend, tied to the initiated session, and checked against race/replay scenarios.

## 8. Java/Spring Boot example: gating functions that require identity proofing

### 8.1. Objectives and controls

Suppose a learning platform allows any valid account to view enrolled content, but only **learners with a record binding verified to the required level** may self-request issuance of a personal certificate.

Illustrative requirements:

| ID | Requirement | Scope |
| --- | --- | --- |
| `IDP-01` | Proofing results are accepted only from an identified source with verified transaction, timestamp, and integrity. | Backend proofing integration. |
| `IDP-02` | Record–account binding must check for conflicts and prevent callers from assigning another person's record to themselves. | Enrollment/binding. |
| `IDP-03` | Certificate issuance must verify both proofing status **and permissions on the record/results**. | Certificate issuance API. |
| `IDP-04` | Manual review decisions must have an accountable reviewer, rationale, authority, and audit log. | Operator/reviewer workflow. |
| `IDP-05` | Proofing records are collected and stored minimally for the intended purpose, with restricted access and retention limits. | Data governance/retention. |
| `IDP-06` | Account recovery, IdP changes, or fraud signals must trigger binding reviews when necessary. | Lifecycle/security operations. |

### 8.2. Service-layer check example

A service can block certificate issuance when identity proofing conditions are not met:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class CertificateIssuanceService {
    private final CertificateRepository certificates;

    CertificateIssuanceService(CertificateRepository certificates) {
        this.certificates = certificates;
    }

    @PreAuthorize("@certificatePolicy.canIssue(authentication, #learnerId)")
    public Certificate issue(long learnerId) {
        return certificates.issueForLearner(learnerId);
    }
}
```

`certificatePolicy`, `CertificateRepository`, and `Certificate` are **illustrative components** designed by the application. `canIssue` must thoroughly verify all conditions **from server-side sources**:

- Valid authenticated session identity with system-trusted issuer/subject; do not rely solely on client-declared email or username.
- Correct `learnerId ↔ issuer/subject` binding, not disputed/revoked, with proofing status appropriate for issuance.
- Record and course completion results permit this action under business rules; successful proofing does not automatically grant entitlement.
- Proofing status remains valid per policy, with no fraud signals or unresolved review requests.
- Fail-safe behavior if critical decision sources cannot be queried; never assume `VERIFIED` from an unmanaged stale cache.

**Do not** build a `POST /proofing/complete` endpoint that accepts `{"learnerId":42,"verified":true}` and directly sets the status just because the user is logged in. That is a proofing control bypass. The backend must verify result provenance, binding, expiration, and workflow approvals.

### 8.3. Handling results from a provider

An adapter receiving proofing results should execute checks **before invoking binding business logic**:

```text
1. Verify trusted sender and protocol signature/authentication.
2. Verify issuer, expected audience, transaction ID and event freshness.
3. Reject replay using an idempotent event ledger.
4. Look up the server-created pending enrollment transaction.
5. Verify subject/account correlation and result type.
6. Atomically bind the verified learner record to trusted digital subject.
7. Record scoped decision and audit event without raw ID document data.
8. If duplicate, disputed, stale or unexpected -> REVIEW_REQUIRED / deny.
```

This is a **pseudo-flow**, not an implementable signature-verification or proofing algorithm. Actual steps must follow the **chosen protocol/SDK**, transport/assertion protection standards, key rotation practices, and provider threat model. In particular, a valid signature alone is insufficient if the event is not bound to the **pending transaction of the right person**.

### 8.4. Testing the business gate with MockMvc

Assume server-side persistence fixtures are configured: `learner-a` has a `VERIFIED` binding to record 42, `learner-b` has a `PENDING` binding to record 43, and neither has cross-record access. The illustrative controller uses `POST /api/learners/{learnerId}/certificates`.

```java
@SpringBootTest
@AutoConfigureMockMvc
class CertificateProofingGateIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "learner-a", roles = "STUDENT")
    void verifiedOwnerMayRequestCertificate() throws Exception {
        mockMvc.perform(post("/api/learners/42/certificates")
                .with(csrf()))
            .andExpect(status().isCreated());
    }

    @Test
    @WithMockUser(username = "learner-b", roles = "STUDENT")
    void pendingProofingCannotIssueCertificate() throws Exception {
        mockMvc.perform(post("/api/learners/43/certificates")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "learner-b", roles = "STUDENT")
    void verifiedRecordCannotBeUsedByOtherAccount() throws Exception {
        mockMvc.perform(post("/api/learners/42/certificates")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

This code is a **structural test example**, assuming Spring Security/MockMvc is enabled, the endpoint exists, fixture data is valid, business criteria for certificate issuance are met, and the controller returns `201 Created` on success. `csrf()` is test support when CSRF applies; do not disable the security chain to pass tests. In an OIDC system, the username in `@WithMockUser` is merely a fixture; **tests with valid IdP principal/claims and real token validation must be added**.

Other critical test cases: unauthenticated requests, forged or replayed provider events, late-arriving events, account IdP changes, records already bound to another account, two concurrent requests, reviewer self-approval, disputed/revoked statuses, and IAM/proofing source errors. A test returning `403` is only meaningful when you know it was denied **by the expected policy** rather than a CSRF error or wrong route.

## 9. Designing auditable states and decisions

Identity proofing should not rely on a simple `isVerified` boolean because it fails to capture **confidence level, purpose limits, dispute states, and history**.

### 9.1. An illustrative state machine

| State | Meaning | Permitted actions |
| --- | --- | --- |
| `NOT_STARTED` | No valid proofing request yet. | May use functions not requiring proofing per policy. |
| `PENDING` | Request created, awaiting evidence/processing. | Do not automatically allow functions requiring `VERIFIED`. |
| `REVIEW_REQUIRED` | Conflict, inconclusive result, or human check needed. | Use review channel; do not auto-promote state. |
| `VERIFIED` | Proofing decision appropriate for scope/method at evaluation time. | May serve as **one condition** for evaluating business authorization. |
| `REJECTED` | Criteria not met or evidence invalid per workflow. | Do not use proofing for actions requiring trust; provide appropriate appeal path. |
| `DISPUTED` | Link is contested, with signs of misbinding or fraud. | Restrict sensitive actions and investigate. |
| `REVOKED` | Result/link no longer accepted due to authoritative decision. | Revoke dependent privileges per design; consider reproofing. |

Organizations may also need fields for **next review date**, policy version, method type, and usage scope. **Evidence expiration does not automatically mean every identity becomes invalid**; a policy must define how freshness is determined and when risk-based reproofing is required.

### 9.2. Sample proofing record without raw data

```yaml
proofing_record_id: "PROOF-EXAMPLE-001"
purpose: "Link learner to official academic record"
scope:
  system: "learning-platform"
  learner_record_ref: "<internal-record-reference>"
  digital_identity:
    trusted_issuer_ref: "<idp-issuer-reference>"
    subject_ref: "<stable-subject-reference>"
  environment: "production"
policy_revision: "<approved-proofing-policy-version>"
source:
  category: "trusted-academic-record-or-provider"
  transaction_ref: "<verified-transaction-reference>"
validation:
  evidence_types_checked: ["<approved-evidence-category>"]
  result: "PENDING"
verification:
  method: "<approved-method-category>"
  result: "PENDING"
decision:
  status: "REVIEW_REQUIRED"
  owner_role: "authorized-identity-reviewer"
  decided_at: "<decision-instant>"
  reason_code: "LINKAGE_NOT_YET_ESTABLISHED"
assurance:
  claim: "Learner record is linked to the rightful digital identity"
  evidence_refs: ["<protected-artifact-reference>"]
  verification_state: "INSUFFICIENT_EVIDENCE"
privacy:
  raw_document_stored_in_this_record: false
  retention_policy_ref: "<approved-retention-rule>"
audit:
  event_ref: "<protected-decision-log>"
reassess_on:
  - "Account recovery or identity provider migration"
  - "Binding dispute or credible fraud signal"
```

This template is **not an actual certification** or standard format. The `evidence_refs` field must link to **real, valid, and protected** evidence, not arbitrary strings. Records should avoid storing document photos, government ID numbers, and raw biometrics unless necessary; even metadata must be access-controlled and retained according to approved timelines.

## 10. Protecting privacy, accessibility, and user trust

Proofing is a **sensitive** process because it may ask users to provide identity evidence. Over-collection increases costs and creates a high-value data repository for attackers.

### 10.1. Privacy by design

- **Clear purpose:** state what needs to be verified and why; do not use data outside permitted purposes.
- **Minimization:** collect only the attributes/evidence sufficient for the chosen confidence level; prefer confirmation from trusted sources when appropriate.
- **Retention limits:** decide whether original documents must be kept; establish verifiable retention/deletion schedules.
- **Narrow access:** reviewers, support staff, vendors, and operators only see information needed for their tasks; logs must also be protected.
- **Protection in transit/at rest:** choose security controls appropriate for the data, secrets, and access permissions of processing systems.
- **Transparency:** describe data recipients, review options, and support channels; handle user requests per applicable obligations.
- **Do not assume consent alone suffices:** the legal basis for data processing depends on context and applicable law; an activity cannot be declared lawful merely because a form has a consent button.

### 10.2. Accessibility and fairness

A learner may lack a good camera, expected document types, a stable connection, or the ability to use biometrics. Design **support and appeal channels** so legitimate users are not unfairly excluded; monitor workflow failure rates, root causes, and resolution times.

If automated evaluation systems are used, examine accuracy across diverse operating conditions and the availability of **human review** when needed, while still respecting the principle of collecting sensitive data only when justified. Collecting additional user attributes to measure fairness must also undergo separate purpose, privacy, and legal evaluations.

### 10.3. Human review and insider fraud prevention

When reviewers are permitted to approve difficult records, ensure:

- Reviewer identity and **authority** are verified at the time of action.
- Separation of request creation, approval, and audit for high-risk cases.
- Decisions include a **structured rationale** and linked evidence sources; disallow unaccountable "Approve all" actions.
- Data is protected from being copied to personal devices or out-of-scope systems.
- Review quality checks, anomaly detection, and procedures for handling erroneous reviewer decisions exist.

**Human involvement does not automatically guarantee correct outcomes.** Data source quality, training, independence, time pressure, and execution evidence must all be evaluated.

## 11. Proofing, account recovery, and re-binding

An identity link may have been properly proofed at time T, but later the user changes email, loses a device, or requests migration to a new IdP. **Account recovery** is a risk vector: an attacker can hijack an account already holding `VERIFIED` status if recovery is weak.

### 11.1. Situations requiring reassessment

| Event | Risk | Control approach |
| --- | --- | --- |
| Changing email/phone number | New communication channel is controlled by someone else; wrong link. | Authenticate the change request and assess impact on binding. |
| Lost authenticator and recovery | Attacker may hijack a proofed account. | Recovery at the required confidence level, logged and re-reviewed if needed. |
| Switching IdP/SSO | Subject identifier changes; mapping data may collide/be wrong. | Traceable mapping migration, source verification, and no automatic merging by email. |
| Detecting two accounts requesting the same record | Potential misbinding, fraud, or duplicate records. | Halt automatic linking; review records and history. |
| Change in intended use | Prior proofing result is insufficient for a higher-risk business flow. | Evaluate new requirements; perform additional proofing when needed. |
| Vendor reports suspected fraud | Prior results may no longer be trustworthy. | Temporarily restrict sensitive actions, investigate, and issue a new decision. |

Do not treat an email OTP as sufficient recovery evidence for **all high-assurance accounts**; it primarily demonstrates channel control at the time of check. Recovery workflows must consider the threat model, assurance level to maintain, and applicable obligations.

### 11.2. Do not turn reproofing into unnecessary repetition

If a user only changes their profile picture, re-checking real-world identity is unlikely to be necessary. If transferring ownership of a learner record or requesting an identity correction on an official certificate, the workflow may need stronger evidence. Establish **risk-based triggers**, reuse still-valid evidence appropriate for the purpose where permitted, and avoid pointless re-collection of documents.

## 12. Evaluating proofing effectiveness in security assurance

In assurance, **design effectiveness** must be separated from **operating effectiveness**:

| Perspective | Question | Suggested evidence |
| --- | --- | --- |
| **Design effectiveness** | If the workflow is executed properly, does it prevent misbinding/fraud aligned with the threat model? | Threat model, risk assessment, data-flow, method and trust source decisions. |
| **Implementation** | Are checkpoints, bindings, data protections, and state transitions properly implemented? | Code review, integration config, reviewer permissions, DB constraints, API tests. |
| **Operating effectiveness** | Were real records in the period processed per requirements, with reviews/exceptions and audits handled properly? | Decision logs, case samples, provider attestations, records with provenance, operational test results. |
| **Continuous effectiveness** | When vendor, IdP, policy, threats, or business rules change, are conclusions updated? | Change-triggered reviews, findings, re-tests, incidents/postmortems, and metrics. |

### 12.1. Claim – Argument – Evidence

**Claim:** "For official learner record binding requests within the scope of release R, the system marks `VERIFIED` only when a fit-for-purpose proofing result from a trusted source is properly bound to the digital account and learner record; conflicting cases are never auto-approved."

**Argument:**

1. The proofing level was selected based on risk and business requirements, with an assigned owner and scope.
2. Evidence sources, validation/verification methods, and limitations are documented.
3. Integrations accept results only from trusted sources, checking freshness, transaction binding, event ID, replay, and conflicts.
4. The `VERIFIED` state is produced by a server-side workflow and cannot be arbitrarily set by clients.
5. Manual reviewers have proper authority and an audit trail; cases lacking data are not turned into `PASS`.
6. Tests covering fraud, duplicate binding, account recovery, and environment changes support the conclusion within the defined scope.

**Evidence:**

| Point to prove | Evidence | Limitations |
| --- | --- | --- |
| Appropriate proofing scope/level | Risk assessment and approved policy document. | Risk profile may shift when new permissions are added. |
| Trusted proofing source and results | Integration documentation, verified assertions, transaction metadata, and decision audits. | Raw personal documents should not/need not be extracted into general reports. |
| Anti-replay/anti-misbinding | Tests for invalid signature, audience, transaction, duplicate events, and concurrent binding. | Tests only prove the implemented and executed paths. |
| Valid reviewer decisions | Role mapping at approval time, case notes, state-change logs. | A signature does not automatically prove judgment quality. |
| Blocking functions prior to `VERIFIED` | Integration tests for pending/rejected/verified and valid/invalid permissions. | Runtime, secondary APIs, and other business permissions also need testing. |
| Operations and appeals handling | Case samples, turnaround times, dispute/revocation statuses. | Sampling is limited; low incident rates may reflect lack of detection. |

**Claim limitations:** proofing does not guarantee a person cannot be impersonated in the future, does not replace per-session authentication, and does not automatically grant access to all related data.

### 12.2. Population checking and sampling

If an audit samples `VERIFIED` records, it must first establish the **population** from a trusted source: all proofing decisions in scope during the period, including manual, rejected, retried, and recovery decisions if required by policy. Looking only at a list of "cases opened by reviewers" can miss unchecked automated cases.

For each sample, verify transaction provenance, evidence type, validation/verification result, linked account, reviewer authority, timestamps, and post-decision feature access. **A passing sample does not prove every untested session or case passes**; methods and limitations must be stated explicitly.

## 13. Monitoring metrics and escalation conditions

Proofing measurement must balance **fraud risk**, accessibility, source reliability, and privacy:

| KRI/KPI | Question | Note |
| --- | --- | --- |
| % of links with policy-compliant decisions/evidence | Are any records marked `VERIFIED` without a valid source or transaction? | Having metadata does not guarantee actual evidence passes. |
| Count of binding collisions or disputed records | Are there signs of misbinding/fraud or inconsistent source data? | A collision does not automatically prove fraud. |
| Count of proofing events rejected for replay/invalid signature | Is the integration blocking untrusted input? | Zero may indicate no attacks or missing logging. |
| Processing time for `REVIEW_REQUIRED` | Are legitimate cases supported within an appropriate timeframe? | Fast does not guarantee accuracy; outcomes must be reviewed. |
| Confirmed false rejection rate after appeals | Is the workflow harming legitimate users? | Depends on accessibility of appeal channels. |
| Count of proofing/recovery changes without re-test | Is assurance evidence stale when the system changes? | Triggers must be defined by scope and risk level. |
| % of raw document records past retention limit | Are privacy/retention controls enforced? | Checking only the primary DB can miss backups/logs/vendors. |
| Count of unauthorized reviewer overrides | Do manual controls have gaps or SoD violations? | Verify permission sources and audit logs at override time. |

### 13.1. When to escalate

Escalate to the security/risk owner/incident response per procedure upon detecting that **a user can self-mark verified, provider results were forged/replayed, records were misbound, proofing data was exposed, a reviewer abused privileges, or recovery enabled takeover of an official account**. If there are signs of an incident, preserve evidence and investigate before concluding impact scope.

When **evidence is missing**, do not assert fraud by default; use the `INSUFFICIENT_EVIDENCE` status and identify the owner and verification steps. When an actual test proves a sensitive function can be used by an unproofed or misbound account, rate the control as `FAIL` within the test scope, log a finding, and remediate appropriately.

## 14. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Having email OTP means real-world identity is proofed." | Email OTP primarily proves channel control at the time of check and is insufficient by default to prove identity/record ownership. |
| "Having MFA means high identity assurance in all aspects." | AAL addresses authentication; identity proofing is a separate dimension. |
| "Taking a photo of an ID proves ownership." | Evidence validation and requester verification are required, along with appropriate anti-spoofing measures. |
| "If the vendor returns verified=true, it must be trusted." | Must verify source, transaction, freshness, binding, scope, method, and limitations. |
| "Matching name or email on a record is enough to link." | Attributes can collide, change, or be reassigned; a secure binding process is needed. |
| "Once proofed, authentication is no longer needed." | Authentication is still required per session per design; recovery and linkage must be protected. |
| "Successful proofing grants all learner permissions." | Business authorization must be checked separately by action and resource. |
| "Collecting IDs from every user is the safest approach." | Over-collection increases privacy risks and exclusion; proofing levels must be purpose/risk-based. |
| "No complaints means no false rejections." | Rejected users may be unable to appeal; quality and support channels must be monitored. |
| "A signed review means the decision is right." | Reviews require trusted sources, authority, substance, and auditability; a signature is only part of the evidence. |
| "Accounts switching IdPs stay safe if the email is the same." | Mapping and identity binding verification are needed; email is insufficient for automatic merging. |
| "Storing full document photos improves audits." | Verifiability must be balanced with data minimization, retention, and repository security. |

## 15. Practical scenario: identity binding for certificate issuance

**Context:** a Java/Spring Boot learning platform lets learners log in via their school IdP and request certificates after completing courses. The product team just added learner record linking. Currently:

1. The client sends `learnerId` and `email` to `POST /api/identity/verify`, and the server sets `verified=true` if the email matches the record.
2. Results from a vendor arrive via webhook, but the service only reads `verified=true` without checking signatures, duplicate events, or transactions.
3. Users can use a recovery email to link to a new digital account without re-evaluating the binding.
4. Reviewers have an `Approve` button for all records; decisions do not store reasons and do not check whether reviewers are approving their own requests.
5. Document scans and biometric data are kept indefinitely in a bucket accessed by multiple service accounts.
6. CI passes because it only tests "a logged-in account can request a certificate," with no test where another person swaps `learnerId`.

### 15.1. Practice questions

1. Explain **six vulnerabilities or assurance gaps** in the scenario; distinguish identity proofing, authentication, account binding, and authorization.
2. Define proofing goals for two scopes: general learning accounts and certificates tied to official learner records. Do they need the same workflow? Why?
3. Redesign the **resolution → validation → verification → binding** flow; specify which system is the trusted source, conflict conditions, and how `REVIEW_REQUIRED` is handled.
4. Write **four testable requirements**: webhook provenance, anti-replay, record binding, and certificate issuance authorization.
5. Build a **positive/negative test** table for valid results, wrong source, duplicate event, wrong transaction, already-bound record, and unauthorized user.
6. Describe how to protect proofing data: minimal dataset, retention, access permissions, auditing, and handling data at the vendor. Is there a way to avoid storing raw images?
7. Write a **Claim – Argument – Evidence** statement proving the system does not mark `VERIFIED` from self-asserted data; list at least **five artifacts** and their limits.
8. After fixing and successfully re-testing on staging, can we conclude all production builds are safe? What deploy/runtime evidence is needed?
9. If a misbound record occurs, who is permitted to revoke the link, what evidence must be preserved, and is an incident investigation required?

### 15.2. Self-check hints

- **Matching email does not prove record ownership**; a trusted identity source and verification of the requester are required.
- **Webhooks must be authenticated** and bound to a server-created transaction; the event ledger must prevent replay and handle late or duplicate deliveries consistently.
- **Certificate issuance permission** still requires checking rights on the learner/course/result, even when proofing status is `VERIFIED`.
- Reviewers must not self-approve outside workflow rules; decisions need reasons, evidence, timestamps, and authority.
- Proofing stores holding sensitive data must be restricted by purpose, access, and retention; collecting more data does not automatically make the system safer.
- Staging test results only support claims for the evaluated build/environment; IdP mapping, call paths, configuration, and real linkage data must be checked in production.
- If evidence is missing, use `INSUFFICIENT_EVIDENCE`. If a test confirms client data can self-create a verified status, that is a `FAIL` for the proofing requirement.

## Summary

**Identity proofing** establishes a trusted basis that **the person requesting to establish or link a digital identity corresponds to the declared identity/record**, for a specific purpose and risk level. It is **distinct from** authentication and authorization, and is only trustworthy when it includes **resolution → evidence collection/validation → requester verification → secure enrollment/binding → monitoring and reassessment**. In **security assurance**, it is essential to connect **identity objectives and risks → requirements and security controls → tests and evidence → authoritative decisions → handling anomalies, recovery, and reproofing**. Workflow quality is measured not only by how many users become `VERIFIED`, but also by preventing misbinding, reducing fraud, protecting personal data, and maintaining accessibility for legitimate users.
