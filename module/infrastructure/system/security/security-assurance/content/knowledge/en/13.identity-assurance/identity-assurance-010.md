# Evaluating identity assurance in Security Assurance

## 1. What is identity assurance?

**Identity assurance** is the grounded level of confidence that a **digital identifier is accurately bound to the person, organization, or workload it represents**, and that establishing, verifying, attaching authentication factors to, and maintaining that link satisfy risk-selected requirements.

In the **Identity assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely asking "Can this person log in?". We must evaluate **with evidence** whether:

- Claimed identities belong to the right entity within business scope.
- Supporting data/records used for verification have appropriate provenance and trustworthiness.
- Authenticators are enrolled for the **right identity**, not attached by an impersonator.
- Every authentication event and assertion/token is checked per policies, protocols, and trust boundaries.
- Access permissions are decided by **principal, role, tenant, object, and time**, rather than just account names.
- Recovery, device changes, attribute edits, departures, and account deactivations do not break established trust.
- "Pass" declarations cite **methods, test outcomes, audits, scope, limits, and accountable owners**.

For example: a learner holds an LMS account and logs in using a passkey. That may support concluding the actor controls the registered authenticator; yet **it does not prove** the account binds to the right student record, the person is still enrolled, or they are allowed to view another learner's grades.

Identity assurance bridges **risk assessment → security requirements → controls → testing/audits → evidence → findings/remediation → residual risk decisions**.

### Learning objectives

After this lesson, learners will be able to: distinguish proofing/authentication/federation/authorization; understand IAL/AAL/FAL; evaluate evidence and workflows for identity resolution, verification, enrollment, and authenticator binding/recovery; design controls and tests in Java/Spring Boot; manage IdP/third-party responsibilities; build evidence-backed assurance cases; and organize continuous reassessment.

> **Accurate phrasing:** "Within the SSO learner scope of release R, record-binding controls and token validation passed the listed tests; provider-side recovery flows lack sufficient evidence and remain NOT VERIFIED." Never use a single `"Identity verified = true"` flag to conclude every stage is trustworthy.

## 2. Distinguishing identity, account, authenticator, session, and privileges

| Concept | Meaning | Learning platform example | What to evaluate |
| --- | --- | --- | --- |
| **Entity / subject** | Person, organization, or workload needing representation. | Learner, instructor, grade-sync job. | Which entities require identification? |
| **Identity** | Attributes and relationships distinguishing an entity in context. | Learner profile with stable student ID, courses, and status. | Provenance, accuracy, freshness, and scope. |
| **Identifier** | Identifying value within a namespace. | Student ID, IdP `sub`, service principal ID. | Can it change/be reused/collide across namespaces? |
| **Account** | Record provisioned and managed for system access. | LMS local account, IdP account, cloud identity. | Does it still match owner, business need, and state? |
| **Authenticator** | Method/credential used to authenticate control of a factor. | Password, passkey, security key, OTP, client key. | Binding, strength, phishing/replay resistance, recovery. |
| **Authentication event** | Act of verifying a credential per workflow. | IdP validates WebAuthn at time T. | Who/which proof was verified, and how fresh is it? |
| **Assertion/token** | Information issued to convey outcomes or rights per protocol. | OIDC ID token, OAuth access token. | Issuer, audience, type, signature, lifetime, claims. |
| **Session** | State preserving access post-authentication. | Session cookie or access token. | Expiry, revocation, step-up, and hijacking. |
| **Authorization** | Deciding who may do what on which object. | Instructor can edit grades only for assigned classes. | Role + object + tenant + policy + state. |

**Example:** verifying a user controls an email proves only one thing about **a contact channel at a point in time**. It does not prove the subject is the person named on the academic record. Conversely, thorough proofing does not prove today's login session hasn't been stolen.

## 3. Four distinct questions in an access flow

1. **Identity proofing:** "Whom does the account represent?" Is there sufficient basis linking the entity to the identity record?
2. **Authentication:** "Who currently controls the authenticator?" By what mechanism and conditions was the factor verified?
3. **Federation/session:** "How is authentication info conveyed and maintained?" Do assertions/tokens match provenance and purpose?
4. **Authorization:** "What may be done on which resource?" Authenticated identities do not implicitly hold rights over every record.

```mermaid
flowchart LR
    REAL["Real person or workload"] --> PROOF["Resolution + proofing"]
    PROOF --> ID[("Linked identity record")]
    ID --> BIND["Authenticator enrollment/binding"]
    BIND --> AUTHN["Authentication event"]
    AUTHN --> FED["Federation / token / session"]
    FED --> AUTHZ["Authorization by object and context"]
    AUTHZ --> ACCESS["Allow or deny"]
    ID --> LIFE["Lifecycle: attribute edits, reviews, revocation"]
    LIFE --> BIND
    LIFE --> FED
```

| Stage | Failure example | Why other stages fail to solve it automatically |
| --- | --- | --- |
| Proofing | Attacker registers an account using someone else's student ID. | Later MFA can end up protecting an **account misbound from day one**. |
| Binding | Support attaches attacker's passkey to a real account. | Documents checked at enrollment do not prove a rebinding step was legitimate. |
| Authentication | Attacker phishes passwords or hijacks sessions. | Accurate identity records cannot stop attackers wielding stolen credentials. |
| Federation | API accepts wrong-audience tokens or untrusted issuers. | A token validly signed somewhere does not justify accepting it at this API. |
| Authorization | Learner A uses B's `studentId` to fetch grades. | A logging in legitimately proves no right to view B's data. |

**Note:** A system self-defining "identity confidence" via a single `verified` column easily skips stages having completely distinct goals and evidence.

## 4. IAL, AAL, and FAL: three independent assurance dimensions

**NIST SP 800-63 – Digital Identity Guidelines** uses assurance dimensions to distinguish what a system attempts to prove. When applying formally, check the **exact effective edition, parts, and criteria** rather than assuming all versions match.

| Dimension | Primary question | Relevant evidence | Flawed inference to avoid |
| --- | --- | --- | --- |
| **IAL – Identity Assurance Level** | To what degree is the identity proofed and reliably linked to the subject? | Resolution, evidence validation/verification, enrollment decisions, anti-impersonation controls. | "Has MFA, so real identity is verified." |
| **AAL – Authenticator Assurance Level** | Does an authentication event provide sufficient proof the requester controls the right account's authenticator? | Authenticator type, protocol, binding, anti-replay/phishing traits, sessions/recovery. | "Checked ID documents, so login has high assurance." |
| **FAL – Federation Assurance Level** | Through which federation mechanisms and protections does the relying party rely on the IdP/assertions? | Trust agreements, protocol configs, assertion protection, token validation, binding where applicable. | "Uses OIDC and JWT, so achieves high FAL." |

NIST documents specify levels IAL1/IAL2/IAL3, AAL1/AAL2/AAL3, and FAL1/FAL2/FAL3 with **concrete conditions**. Never assign levels arbitrarily:

- **Having ID photos** is insufficient to claim an IAL level: provenance, validation, verification, matching, and standard-edition requirements must all be checked.
- **Having OTP or passkeys** does not prove full AAL if recovery, binding, legacy login paths, or session bypasses remain unverified.
- **Validly signed JWTs** do not automatically satisfy FAL: intended audience, trust models, and protocol requirements still apply.

These three dimensions **cannot be summed into one composite score** like "IAL2 + AAL2 + FAL1 = 5 points." Each dimension protects a different goal and requires distinct verification.

### Functional assurance profiles

A system may require different profiles for browsing public content, course enrollment, taking exams, editing grades, and production administration. When policy selects a specific NIST level, construct a **criteria matrix per the exact edition** and verify every condition rather than guessing from technology names.

## 5. Defining objectives, scope, and risk levels

No single identity assurance level fits all user groups and actions. Evaluate **consequences if the wrong person is accepted, if an attacker authenticates, or if roles/tenants misbind**.

| Function | Primary risk | Assurance objective |
| --- | --- | --- |
| Reading public course content | Little or no personal data. | May need no proofing/account; minimize PII collection. |
| Viewing personal submissions | Learner data exposure, record mix-ups. | Identity linked to student record, authentication, and object authorization. |
| Submitting exams | Impersonation/proxy test-taking, corrupted records, disputes. | Identity binding and authentication/sessions aligned with exam procedures. |
| Instructor entering grades | Unauthorized grade edits, integrity loss. | Teacher affiliation, step-up when needed, per-class policies, and audits. |
| Admin MFA reset | Attacker hijacks admin via helpdesk. | Strict recovery/reproofing, approvals, and audits. |
| Production deploy | Workload/CI impersonation, unauthorized releases. | Workload identity, credential provenance, and least privilege. |

### Sample scope statement

> **SCOPE-IDA-01:** Assess learner linking against academic records, SSO IdP, authenticator registration, account recovery, JWT access token validation at the Spring Boot API, and `studentId`-based authorization for production release R. Out of scope: billing, physical exam-room proctoring, and guest/vendor accounts; any legacy login paths capable of bypassing SSO must be inventoried and accounted for.

Scope explicitly states **claims and limitations**: without checking exam rooms, you cannot claim the system prevents all proxy test-taking. Without checking recovery, you cannot conclude the full identity lifecycle passes.

## 6. Threat modeling: where impersonation points emerge

| Threat ID | Scenario | Stage involved | Potential consequence |
| --- | --- | --- | --- |
| **THR-IDA-01** | Registering using another person's student ID. | Proofing, source binding. | Impersonation, reading/submitting under wrong subject. |
| **THR-IDA-02** | Merging two same-name records into one account. | Identity resolution. | PII, grades, and data exposed to wrong person. |
| **THR-IDA-03** | Forged or tampered identity evidence goes undetected. | Evidence validation. | Wrong-identity enrollment. |
| **THR-IDA-04** | Genuine document yet presenter is not the document owner. | Evidence verification. | Impersonation via stolen credentials/documents. |
| **THR-IDA-05** | Support lets new passkey bind via compromised email. | Recovery/rebinding. | Long-term account takeover. |
| **THR-IDA-06** | Phishing/password/session theft. | Authentication/sessions. | Performing actions under real account. |
| **THR-IDA-07** | Valid JWT for another client accepted by API. | Federation/token verification. | Token substitution, out-of-context access. |
| **THR-IDA-08** | Client-sent `verified` claim or `studentId` trusted by backend. | Trusted input / linking. | Forged identity state. |
| **THR-IDA-09** | Instructor leaves class yet role/assignment stays unrevoked. | Lifecycle/authorization. | Unauthorized grade viewing/editing. |
| **THR-IDA-10** | Old workload identity or CI secret exposed. | Machine identity. | Unauthorized data writes/deploys. |
| **THR-IDA-11** | Proofing provider/logs store unprotected biometrics or documents. | Privacy/evidence custody. | Sensitive data exposure. |
| **THR-IDA-12** | IdP drops logs, rotates keys, or alters token semantics without app updates. | Federation/assurance monitoring. | Evidence loss, flawed verification, or outages. |

**A threat scenario is not automatically a finding.** If merely identifying a possibility, record assumptions and an assessment plan; findings require evidence showing controls failed criteria within a defined scope.

## 7. Identity evidence quality: how trustworthy is each source?

**Identity evidence** can be records, info established by authoritative sources, identity documents, electronic data, sponsor verifications, or proofing provider results. No universal list says "document X is always trustworthy" across all countries and purposes.

| Source | Supports what? | Limits to evaluate |
| --- | --- | --- |
| Academic system | Learner status, record ID, class/course links. | Data entry errors, duplicate records, slow sync. |
| HR directory | Employment ties, personnel status. | Teaching assignments may live in another source. |
| Identity documents | Identity attributes per document type and check. | Forged/expired, stolen photos, source data. |
| Verifiable/electronic credentials | Issuer claims per appropriate trust framework. | Signatures, issuer, status, scope, and revocation. |
| Verified email | Mailbox control at verification time. | Does not prove legal identity or admin privileges. |
| Phone/OTP | Signal of phone-number control per protocol. | SIM swaps, number transfer, interception. |
| Biometric match/liveness | Assists one linking step per evaluated solution. | False match/non-match, spoofing, privacy/bias. |
| Sponsor/manager attestation | Confirms business need or relationship. | Does attester hold authority; is data current? |
| IdP assertion/token | Authentication/subject claims per trust agreement. | Issuer, audience, signature, freshness, semantics. |

### Nine evidence evaluation criteria

1. **Provenance:** issuing/collecting source, channel, person/tool?
2. **Authenticity:** basis that proof is genuine, unaltered/unforged?
3. **Validity:** unexpired and fit for intended use?
4. **Accuracy:** do attributes reflect the real entity in context?
5. **Binding:** is evidence tied to the **exact requester**?
6. **Freshness:** when collected, any invalidating events since?
7. **Independence:** are two sources truly independent or copying one root source?
8. **Integrity/confidentiality:** chain of custody, viewing rights, retention, and data protection?
9. **Limitations:** what does it prove, what does it fail to prove, and what uncertainty remains?

**Never tally arbitrary points by document count:** three uploaded image files from one self-asserted source may simply repeat one error. If the academic source misrecorded a person, matching email and name pulled from that same source adds no real confidence.

## 8. Identity resolution and preventing record misbinding

**Identity resolution** finds the right entity when systems have multiple identifiers, colliding names, changed emails, or multi-source data.

### Scenarios and controls

| Scenario | Common mistake | Appropriate control |
| --- | --- | --- |
| Two students share a full name | Using name as unique key. | Stable student ID from academic source and clear matching criteria. |
| Student changes email | Creating new identity or switching account to another record. | Stable identity key, verified attribute-change workflow. |
| Same `sub` value from two IdPs | Mapping to one person by storing `sub` alone. | Composite linking key with **issuer + subject** in valid namespace. |
| Duplicate records needing merge | Merging two different people's grades/submissions illicitly. | Manual review for ambiguous cases, audits, rollback, and data integrity checks. |
| One person is both instructor and learner | Merging roles without tenant/scope boundaries. | Multi-affiliation model with separate permissions, conflict reviews. |
| Representative/guardian | Equating authorized delegate with record subject. | Scoped, time-bound relationship/delegation model. |

Reference workflow: define stable IDs/namespaces → corroborate authoritative sources → apply tested matching rules → review ambiguous cases → create audited links → check linked permissions/records → monitor post-migration.

**Never use self-declared request email/username as sufficient proof for sensitive mappings.** An account at a trusted IdP can change email while `sub` stays stable; mapping by email can cause mislinking and data leaks despite valid JWTs and MFA.

## 9. Identity proofing: resolution, validation, verification, and enrollment

**Identity proofing** builds initial confidence that the requester is indeed the claimed subject. Depth and individual checks depend on the selected risk profile/standard.

```mermaid
flowchart TD
    START["Request to create or link identity"] --> SCOPE["Purpose, consent/notice, and scope"]
    SCOPE --> RESOLVE["Resolution: deduplicate, identify source"]
    RESOLVE --> COLLECT["Collect evidence per policy"]
    COLLECT --> VALIDATE["Validation: evidence genuine/valid?"]
    VALIDATE --> VERIFY["Verification: right requester?"]
    VERIFY --> DEC{"Approved criteria met?"}
    DEC -- "No/uncertain" --> REVIEW["Controlled review, retry/appeal"]
    DEC -- "Pass" --> ENROLL["Enrollment: create/link identity record"]
    ENROLL --> BIND["Bind authenticator to exact identity"]
    BIND --> AUD["Audit, evidence, lifecycle triggers"]
    REVIEW --> AUD
```

### Validation differs from verification

- **Validation:** is the identity evidence real, valid, unexpired, and from an appropriate source? E.g., document details pass accepted checks.
- **Verification:** is the person undergoing proofing linked **to that exact evidence/identity**? A real document can still be presented by someone else.
- **Enrollment/binding:** outcomes create/link identity records and register authenticators. If this step breaks, prior verification can be nullified.

### Failure behavior is part of the control

When verification sources go down, evidence is unclear, or matching is ambiguous, systems must not quietly grant "verified" status and critical privileges. Require **authorized review/appeals**, retry/fraud caps, telemetry, and proofing data protection. Simultaneously ensure fair access paths for users lacking default devices or documents; never create an unverified **support backdoor**.

## 10. Choosing assurance by subject group and action

| Subject group | Confidence needed | Suggested measures and assessment |
| --- | --- | --- |
| Public content visitor | No personal identification needed if data is public. | Avoid collecting unneeded PII. |
| Online learner | Accurate academic record and personal data rights. | Authoritative records, linking, risk-based MFA, object authorization. |
| High-stakes exam taker | Submitter is the rightful person per approved exam rules. | Risk-elevated assurance, anti-impersonation controls, audits, and reviews. |
| Instructor/grader | Identity and active status/assignments. | HR/academic source, suitable MFA, role/tenant/object tests. |
| Production admin | Right privileged person, unhijacked session, safe recovery. | Privileged onboarding, phishing-resistant methods where fit, PAM/JIT, reauthentication. |
| Guest/vendor | Identity and active sponsor/contract. | Sponsor attestation, guest expiry, SSO/tenant controls. |
| Service/workload | Request truly originates from approved workload. | Workload binding, secret/key lifecycles, least privilege, and logging. |

**Step-up authentication** may be needed for sensitive actions (granting admin roles, editing recovery email, changing grades) even when the current session suffices to view class schedules. **Never confuse step-up with re-proofing ID documents on every request**; identify which dimension needs heightened assurance.

## 11. Authenticator binding and changing authentication methods

Post-proofing, systems must ensure authenticators (passkeys, hardware keys, OTP factors, certificates, etc.) bind to the **exact account/identity** via approved flows. Major risks often sit in **adding or recovering authenticators**, not merely password checks.

Controls to inspect:

1. Who may add/remove authenticators and on which accounts?
2. Is reauthentication or step-up required before binding actions?
3. Via what protocol are authenticators created/proven controlled; are anti-replay/CSRF protections present where needed?
4. Are notifications sent via right channels and binding records audited without leaking secrets/private keys?
5. When devices are lost or compromised, how are authenticators and related sessions revoked?
6. Are two-factor/multi-device setups, recovery options, and users unable to use default devices addressed?
7. Were bypass paths via support, recovery, remembered devices, and legacy clients evaluated?

**Passkeys/WebAuthn** can resist phishing via origin/RP ID binding when implemented properly. Still, a passkey **does not prove legal identity** or academic affiliation; if helpdesk can bind an attacker's passkey using a lone email, recovery flows can still enable account takeover.

## 12. Recovery and re-proofing: attack paths rather than minor exceptions

Account recovery can be the **weakest authentication path** as attackers try attaching new authenticators without passing current MFA.

| Recovery scenario | Threat | Checks needed |
| --- | --- | --- |
| Forgot password | Mailbox hijacked, reset token reused. | Secure tokens, TTL/single-use, rate limits, anti-enumeration, audits. |
| Lost MFA device | Support social-engineered. | Risk-based verification, approvals, re-binding, notify/revoke. |
| Change recovery email/phone | Attacker hijacks recovery channel and later resets account. | Reauthentication, verify new channel, notify old channel where fit. |
| Account locked on suspected fraud | Fraudster uses fake evidence to self-unlock. | Fraud review, separation of duties, decision logs. |
| Returning leave-of-absence learner | Old account holds stale rights/records. | Re-resolution, proofing when needed, least-privilege reactivation. |
| Workload rotates keys/certificates | New credentials attached to unapproved jobs. | Owner approvals, workload binding, rotation, and effective revocation. |

### An assessable recovery flow

```text
REQ-REC-01: Rebind authenticator only after verifying rightful
identity and meeting approved risk-profile criteria.

1. Receive recovery request via permitted channel with anti-abuse.
2. Verify requester using fitting sources and steps.
3. Handle ambiguity/escalation; never auto-grant when basis lacks.
4. Once approved, bind new authenticator to right identity record.
5. Revoke old credentials/sessions per policy; verify effectiveness.
6. Record decision, method, timestamp, approver reference.
7. Monitor subsequent login or sensitive change events.
```

**Email OTP** may confirm a channel yet is insufficient by default to prove identities of admins or controllers of high-value assets. Procedural obligations and depth must follow risk and approved policies.

## 13. Authentication assurance of a login event

**Strong identity proofing** does not automatically make current authentication strong. Within a login event, inspect:

- **Authenticator type, protocol, and cryptographic properties** matching the profile.
- **Binding/enrollment** completed through trusted flows.
- **Replay/phishing resistance** within technology scope and applicable criteria.
- **Authenticator lifecycle:** lost/revoked/compromised/rotated and error handling.
- **Authentication context:** when, which method, is step-up fresh enough.
- **Legacy/bypass paths:** old APIs, app-specific passwords, remembered devices, recovery.
- **Session handling:** TTL, logout, refresh, invalidation, and account disabling.
- **Telemetry:** logins, add/remove factors, failed attempts, alerts, logging zero secrets.

A tenant reporting "MFA enabled" may still have out-of-policy admins, password-only legacy services, MFA-bypassing recovery, or stale tokens. Assessors must check **coverage and negative paths**, not just one config screenshot.

## 14. Federation and SSO: trust but verify

With IdPs, responsibilities split across **providers, IAM tenant owners, relying parties/resource servers, and application owners**. Having the IdP proof and authenticate does not authorize APIs to **blindly trust all request payloads**.

| Federation control | Check question | Verification example |
| --- | --- | --- |
| Trusted issuer | Token/assertion from right approved IdP/tenant? | Issuer mismatch test. |
| Signature, keys/algorithms | Valid signature, managed key rotation/metadata? | Invalid signature, unknown key, rotation drill. |
| Intended audience | Token meant for exact API/client? | Wrong-audience negative test. |
| Lifetime/replay | Expired/not-yet-valid tokens or replayed assertions rejected? | Expiry/nbf/replay tests per protocol. |
| Token type | ID tokens vs. access tokens used for exact purpose? | ID-token substitution negative test. |
| Subject namespace | `issuer + sub` isolated across tenants? | Same-sub different-issuer test. |
| Authn context | MFA/method claims interpreted per semantics/contract? | Missing/weak-context tests. |
| Provisioning/lifecycle | Disabled accounts/roles enforced in apps and sessions? | Revocation/SCIM tests, downstream reviews. |
| Authorization | Authenticated account holds right object/tenant permissions? | BOLA tests, state assertions. |

### ID tokens do not replace access tokens

In OIDC, **ID tokens** carry authentication details for clients/relying parties per protocol. **Access tokens** access resource servers per authorization-server audiences/scopes/formats. APIs must never accept "any JWT signed by the IdP." Check **token type, issuer, audience, and intended use** per concrete architecture.

**Never assume** all IdPs assign identical meanings to `acr`, `amr`, or `"verified"` claims. To use authentication context for sensitive actions, verify exact semantics, freshness, and negative tests against the real IdP.

## 15. Lifecycle: identities and rights constantly change over time

| Event | Affected data/trust | Actions to verify |
| --- | --- | --- |
| Student enrolls/graduates | Student affiliation and app entitlements. | Provision/deprovision; keep records per retention. |
| Instructor changes classes | Per-class assignments and roles. | Revoke old rights and negative authorization tests. |
| Name/email/phone changes | Identity attributes, recovery channels. | Prove edit belongs to right entity; safeguard account linking. |
| Adding/losing passkeys/MFA | Binding, takeover risks. | Recovery/step-up, alerts, revocations, and audits. |
| Personnel departs | Business relationship and access need. | Event-driven offboarding, session/key handling. |
| Switching IdP/tenant | Issuer, sub, token semantics, and trust boundaries. | Federation mapping migration and regression testing. |
| Inactive accounts | Owner/sponsor and access needs may expire. | Inactivity reviews and disabling per account type. |
| Credential compromise | Authentication or session control hijacked. | Containment, revocation, reproofing when needed, investigation. |

An instructor verified accurately at hiring **retains no right to edit grades for an old class** after reassignment. Long-lived proofing status cannot override access-control policies.

### Post-disable sessions/tokens

Disabling at the IdP may stop new logins, yet self-contained access tokens can remain valid until expiry or other service keys keep working. Controls and evidence must state **actual revocation effectiveness**, latency, downstream apps, and negative access measurements—never claim "immediate revoke" when technology lacks it.

## 16. Non-human identities: workloads, CI/CD, and service principals

Service principals are not humans, so do not assess them with ID documents or last interactive login timestamps. Better questions:

| Question | Evidence or control |
| --- | --- |
| Which workloads may use the identity? | Inventory, deployment namespace, runner/project owner, service-to-service trust. |
| Who creates/approves the identity? | Audited IAM provisioning and policy changes. |
| How do credentials bind to workloads? | Short-lived identities where feasible, mTLS/workload credentials, key provenance. |
| Can another workload steal credentials? | Workload binding, trust policies, admission, and negative tests. |
| What may the identity do? | Resource-scoped permissions, effective IAM, DB/storage grants. |
| When jobs or teams retire? | Access key/role revocation, staged validation, and owner handovers. |
| Could accounts be impersonated? | Secret exposure monitoring, credential rotation, workload authentication evidence. |

**Example:** a CI bot named `deploy-prod` holds tokens stored in workflow configs accepting untrusted pull requests. Account names do not guarantee requests come from approved runners. Assess **credential provenance, workload binding, IAM scope, expiry, and event provenance**.

An mTLS certificate proves clients hold private keys per configured rules; **it does not prove** services are authorized to alter whole gradebooks or that keys never leaked.

## 17. Privacy, fairness, and accessibility

**Raising identity assurance does not mean collecting as much sensitive data as possible.** Collecting and processing ID documents, facial images, biometrics, or authentication histories carries distinct risks.

| Principle | What to evaluate | Example |
| --- | --- | --- |
| **Data minimization** | Collect only attributes needed for purpose and approved assurance level. | Only need learner status confirmation—do not retain raw ID photos long-term by default. |
| **Purpose limitation** | Proofing data is not diverted to unapproved uses. | Do not use verification photos for marketing or arbitrary analytics. |
| **Retention/deletion** | Schedules to retain/delete/anonymize, separating audits from raw data. | Delete unneeded captures while retaining verification decisions per obligations. |
| **Encryption/access controls** | Who can view/edit evidence? Are transit and storage safe? | Restricted reviewer rights, access logs, and storage policies. |
| **Biometric performance** | False match, false non-match, spoofing, and bias evaluated? | Population/usage-fitting tests and human review handling. |
| **Accessibility/inclusion** | Do users lacking default devices/documents have valid alternatives? | Alternative proofing channels maintaining verification/risk approval. |
| **Appeal/recourse** | Can rejected users request fair reviews? | Audited review workflows avoiding automatic fraud accusations. |
| **Data transfer/third parties** | Where do providers process data, who has access, what contracts/laws apply? | Scope, retention, and shared-responsibility rules. |

**Scenario to weigh:** Learners browsing public docs should not upload government IDs merely because the platform has eKYC capabilities. Before adding assurance friction, weigh **risk reduction against privacy intrusion, user impact, and real obligations**.

### Fraud signals are not verdicts

Unfamiliar devices, low biometric scores, or mismatched names can stem from technical glitches, legitimate life changes, or fraud. Designs should log confidence, evidence, and review paths—never declaring "this user is fraudulent" solely from one score.

## 18. Third-party identity assurance and shared responsibility

Systems may use IdPs, document verification vendors, SMS/email providers, or record data providers. **Provider evidence is valid only within specific scopes/periods and controls.**

| Layer | Provider may handle | Organization/app still needs to execute |
| --- | --- | --- |
| **Proofing provider** | Collection/validation/verification per contracted service. | Selecting right profiles, integrating decisions, handling failures, privacy, and provider evidence. |
| **IdP/SSO** | Authentication, protocol token issuance, service logs. | Tenant configs, MFA coverage, identity mapping, token validation, sessions/recovery. |
| **Academic/HR systems** | Source-process records and relationship states. | Reconciling updates, handling duplicates, tenant/role mappings, revocation. |
| **Cloud/KMS/workload IdP** | Supplying credentials/IAM tech. | Designing trust policies, least privilege, workload binding, and rotation. |
| **Email/phone channels** | Operating delivery channels per SLA. | Never treating channel control as proof of identity or action rights. |

### Provider evidence checklist

1. Which **scope and period** do reports/certifications cover, with what exceptions?
2. Do workflows and evidence sources fit the organization's required profile?
3. Which **customer responsibilities / complementary controls** must we run ourselves?
4. How are provider method changes, region shifts, subcontractors, or incidents handled?
5. Is there sufficient data on results, decision reasons, timestamps, rule versions, and confidence?
6. Are identity data protections/retention and contractual audit rights enforced?
7. Are false positive/negative rates monitored with appeals where fit?

**A vendor's SOC 2 report or ISO/IEC 27001 certification** does not automatically prove every enrollment, token mapping, and permission inside your organization's tenant passes.

## 19. Evidence-based identity assurance assessment plan

Credible assessments never start with a lone question "Do we have KYC/MFA?". They require **verifiable statements**:

1. **Define claims:** identity records link to exact learners; API tokens come from exact issuers/audiences; users step-up when needed.
2. **Define scope:** use cases, identity sources, subjects, tenants, releases, environments, and exclusions.
3. **Select criteria:** business goals, risk scenarios, internal requirements, and IAL/AAL/FAL levels per selected edition if applicable.
4. **Map controls:** proofing, matching, binding, authentication, recovery, federation, authorization, and lifecycles.
5. **Choose assessment methods:** examine configs/records, test positive/negative/failure paths, interview/observe operations where needed.
6. **Gather evidence:** rule versions, builds, environments, provenance, timestamps, test reports, review samples, provider scopes.
7. **Determine states:** PASS, FAIL, NOT VERIFIED, N/A, EXCEPTION with limitations and risks.
8. **Act and reassess:** remediation/retests, risk decisions, monitoring, and claim-change triggers.

```mermaid
flowchart TD
    A["Business goals / risk profile"] --> B["Identity, authentication, federation criteria"]
    B --> C["Control inventory and ownership"]
    C --> D["Assessment: examine, test, observe"]
    D --> E{"Sufficient evidence?"}
    E -- "Criteria met" --> F["PASS in scope + monitor"]
    E -- "Failed" --> G["Finding + remediation + retest"]
    E -- "Missing data" --> H["NOT VERIFIED + supplement assessment"]
    G --> D
    H --> D
    F --> I["Events/edits to policy, IdP, identity, or rights"]
    I --> A
```

### Three assessment layers to distinguish

| Layer | Question | Evidence examples |
| --- | --- | --- |
| **Design adequacy** | Do planned workflows address threat scenarios and risk profiles? | Proofing designs, recovery policies, trust models, threat assessments. |
| **Implementation effectiveness** | Do code, IdP configs, matching, and IAM execute accurately without bypasses? | Token negative tests, mapping tests, implementation reviews, configs. |
| **Operating effectiveness** | During the period, did controls run consistently and were failures handled? | Enrollment samples, recovery cases, incident/appeal logs, drift monitoring. |

**Never substitute implementation PASS for operating effectiveness** if telemetry stopped flowing or reviewers skipped mandatory cases.

## 20. Control baseline and assurance matrix

IDs `IDA-01` through `IDA-16` are **illustrative internal examples**, not direct equivalents to NIST or ISO clauses.

| Control ID | Condition to achieve | Typical control owner and evidence |
| --- | --- | --- |
| **IDA-01** | Identity inventory exists with authoritative sources, account types, namespaces, and owners. | IAM/system owner; reconciliation and inventory reviews. |
| **IDA-02** | Identity resolution prevents misbinding/duplicates; ambiguities reviewed. | Proofing/app owner; matching tests, case records. |
| **IDA-03** | Evidence validation uses approved sources and methods. | Proofing/provider owner; validation procedures, provenance. |
| **IDA-04** | Verification links the exact requester to identity evidence. | Proofing owner; positive/negative tests, review samples. |
| **IDA-05** | Enrollment/authenticator binding happens only after conditions pass. | IAM/auth owner; binding flow tests and audits. |
| **IDA-06** | Authentication/MFA covers required paths without bypasses. | IAM/app owner; policy exports, legacy/recovery tests. |
| **IDA-07** | Federation validates exact issuer, audience, signature, lifetime, token type. | IdP integration owner; negative token tests. |
| **IDA-08** | Account mapping uses namespace-aware stable IDs, never lone emails for sensitive decisions. | App/identity owner; migration/mapping reviews. |
| **IDA-09** | Recovery/rebinding includes verification, approvals, revocation, and audits. | IAM/support owner; recovery abuse and race tests. |
| **IDA-10** | Sessions and step-up fit action risk. | Session owner; reauthentication/revocation tests. |
| **IDA-11** | HR/academic/vendor changes update identity attributes/entitlements accurately. | Business source + IAM; offboarding/role tests. |
| **IDA-12** | Workload identities hold owners, provenance, least privilege, and lifecycles. | Cloud/DevSecOps; workload trust/negative IAM tests. |
| **IDA-13** | Proofing data protected, minimized, with matching retention. | Privacy/security; inventories, access/retention tests. |
| **IDA-14** | Fraud/ambiguous cases get reviews and appeals per policy. | Fraud/proofing owner; case sampling and SLAs. |
| **IDA-15** | Evidence records provenance, build, timestamp, decisions, and finding workflows. | Security assurance owner; artifact reviews. |
| **IDA-16** | Changes to identity sources/IdPs/credentials/roles trigger reassessment. | Control owners; impact records, regression tests. |

**A control with an owner yet missing tests or evidence must be NOT VERIFIED**, never auto-marked PASS. An N/A control needs **rationale and reviewer sign-off**, never using N/A to mask gaps.

## 21. Spring Security example: valid tokens must still bind the right identity

Suppose `grade-service` is an **OAuth 2.0 Resource Server** receiving **JWT access tokens** from an approved IdP. Safeguards must include:

1. Resource server validates signature, issuer, expiry/timestamps, and **API-intended audience**.
2. `sub` is interpreted within the **issuer/tenant namespace**, never treating email as a stable identifier.
3. App maps the IdP principal to an internal identity record via links created during trusted enrollment.
4. Reading/editing data checks **object/class/tenant authorization**, not merely token presence.
5. Recovery/disable/role changes have update/revocation paths per policy, never letting caches keep privileges indefinitely.

### 21.1. Resource Server configuration with audience validation

This is an **illustrative Java/Spring Boot/Spring Security example**; APIs and versions must match your real project. `SecurityApiProperties` supplies issuer and audience via managed configuration without hardcoding real values into the lesson.

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@ConfigurationProperties(prefix = "security.api")
record SecurityApiProperties(String issuer, String audience) { }

@Configuration
@EnableConfigurationProperties(SecurityApiProperties.class)
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll());
        http.oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    JwtDecoder jwtDecoder(SecurityApiProperties props) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withIssuerLocation(props.issuer())
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(props.issuer());
        OAuth2TokenValidator<Jwt> audience = token ->
            token.getAudience().contains(props.audience())
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Incorrect API audience", null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, audience));
        return decoder;
    }
}
```

**Security limitations:** The Resource Server framework handles configured JWT verification, yet this code **does not prove** token type/intended use, full JWK/algorithm rules, key rotation, sessions, CSRF/CORS, or issuer availability. APIs must define and enforce **access token** policies per authorization server; **never accept OIDC ID tokens in place of access tokens** merely because both are signed JWTs. `SecurityApiProperties` must come from governed production config while checking for overrides/drift.

### 21.2. Separating IdP subject from studentId and authorization

```java
// Pseudocode: application-specific interfaces and types are illustrative.
@Service
public class GradeAccessService {
    private final IdentityLinkRepository identityLinks;
    private final GradeRepository grades;
    private final GradeAccessPolicy policy;

    public GradeDto readGrade(
            UUID gradeId, JwtAuthenticationToken authentication) {
        Jwt token = authentication.getToken();
        String trustedIssuer = token.getIssuer().toString();
        String trustedSubject = token.getSubject();

        AppIdentityLink link = identityLinks.requireActiveLink(
            trustedIssuer, trustedSubject);
        Grade grade = grades.findById(gradeId)
            .orElseThrow(() -> new NotFoundException("Grade not found"));

        // Authentication is not permission to read every grade.
        if (!policy.canRead(link.getPrincipalId(), grade)) {
            throw new AccessDeniedException("Grade access denied");
        }
        return GradeDto.from(grade);
    }
}
```

**Assurance points:**

- Principals must originate from the **framework-verified authentication context**, never arbitrary request bodies/queries/headers.
- Identity link tables must be created/updated via trusted-source enrollment enforcing uniqueness, write privileges, audits, and issuer/tenant switches.
- `GradeAccessPolicy` must check permissions by **class, learner, tenant, status, and specific object**; `isAuthenticated()` is insufficient.
- This illustrative snippet **omits** full error handling, transactions/races, sessions/refresh tokens, MFA/recovery, and batch/admin paths. Assessments must cover all in-scope components.

## 22. Identity assurance verification test suite

Good tests compare **expected behavior against actual behavior**, covering data state and policy outcomes—not just HTTP status codes.

| Test ID | Scenario | Outcome to prove |
| --- | --- | --- |
| **TC-IDA-01** | Valid learner receives identity link from academic source. | Accurate stable ID, audited decision, scoped enrollment. |
| **TC-IDA-02** | Two learners share a name yet have distinct IDs. | Records never merge/misbind. |
| **TC-IDA-03** | User changes email without changing primary identity. | Account stays bound to right record; zero leaks or illicit new identities. |
| **TC-IDA-04** | Simulated forged/expired/wrong-source evidence. | Validation rejects or routes to review; never auto-PASS. |
| **TC-IDA-05** | Genuine evidence yet requester mismatches. | Verification fails/routes to review per policy; zero unauthorized enrollment. |
| **TC-IDA-06** | Enrollment retried after timeout and duplicate requests. | Creates no duplicate accounts/wrong roles or pending bypasses. |
| **TC-IDA-07** | Adding passkey/MFA without mandatory step-up/approval. | Not bound; emits matching security event. |
| **TC-IDA-08** | Revoked authenticator reused. | Rejected; session/credential states remain sound. |
| **TC-IDA-09** | Recovery via insufficiently verified channel. | Grants no new authenticator or policy bypass. |
| **TC-IDA-10** | User lacking MFA tries legacy login. | Cannot bypass authentication requirements. |
| **TC-IDA-11** | JWT with wrong signature, issuer, expired, or not yet valid. | Resource server rejects; no privileged principal created. |
| **TC-IDA-12** | Validly signed JWT yet `aud` targets another API. | Token rejected. |
| **TC-IDA-13** | OIDC ID token sent instead of API access token. | Rejected per intended-use/token-type policy. |
| **TC-IDA-14** | Two issuers emit identical `sub` strings. | Never map to same AppIdentityLink without approved linking. |
| **TC-IDA-15** | Learner A uses valid token to read B's grades. | Denied; leaks no results or metadata for B. |
| **TC-IDA-16** | Instructor leaves class/staff departs while old token stays unexpired. | Matches approved revocation/authorization freshness policy. |
| **TC-IDA-17** | IdP/proofing source/policy lookup goes down. | Fitting failure mode; never blindly trusts unverified claims. |
| **TC-IDA-18** | Workload uses credentials from unauthorized runner/job. | Workload binding and IAM block scope escalation. |
| **TC-IDA-19** | Admin account edits recovery contact/authenticator. | Step-up, verification, notices/revocations, and audits per policy. |
| **TC-IDA-20** | Provider returns "PASS" without supplying adequate metadata/procedure. | NOT VERIFIED for claims exceeding evidence. |
| **TC-IDA-21** | Proofing logs capture unneeded documents/PII. | Redaction, retention, and access controls work properly. |
| **TC-IDA-22** | Issuer/IdP rules change between two releases. | Impact assessment and regression tests updated. |
| **TC-IDA-23** | Falsely rejected user needs review. | Fair appeal path exists without creating backdoors. |
| **TC-IDA-24** | Disabled account uses old refresh/access tokens. | Meets approved TTL/revocation limits with evidence. |

### What test quality requires

- **Positive cases** for valid users, valid sources, valid tokens, and right-object access.
- **Negative cases** for wrong identities, wrong tokens, unauthorized roles/tenants/objects, and recovery bypasses.
- **Failure cases** for provider timeouts, dropped logs, conflicting data sources, retries, and races.
- **Coverage** across batch jobs, legacy APIs, admin portals, mobile, SSO, and in-scope non-human identities.
- **Evidence** citing build/policy, environment, synthetic data, methods, expected/actual, and limitations.

**Never test identity fraud using real third-party documents or unauthorized live accounts.** Test data must be synthetic/authorized and avoid unplanned production impact.

## 23. Assurance evidence package and inference limits

| Artifact | What it can prove | Limitations to note |
| --- | --- | --- |
| Policy, risk profile | Objectives, scope, assurance criteria, and authority. | Policies do not prove execution. |
| Identity source inventory | Authoritative sources, namespaces, and owners. | Inventories can omit entries or drift out of date. |
| Proofing workflow/provider reports | Validation/verification methods and outcomes in scope. | Provider scope, exceptions, sampling, quality. |
| Identity-link mapping tests | Deduplication/anti-misbinding in tested cases. | May miss edge cases and migrated data lacking samples. |
| MFA/binding configs and negative tests | Authenticator and recovery controls on checked paths. | Bypasses may linger in legacy/guest/bot paths. |
| Token-validation tests | Issuer, signature, audience/type/lifetime on exact API build. | Does not prove proofing or authorization. |
| Object authorization tests | Whether principals access records appropriately. | Does not prove IAM tenant/provider setups. |
| Access/lifecycle reviews | Accounts, roles, sessions, and rights updated on events. | Async propagation lag and token lifetimes. |
| Provider independent assessments | Controls evaluated during provider's period and scope. | Customer/tenant controls and CUECs. |
| Findings/retests/risk decisions | Deviations, treatments, and residual risk levels. | Closed tickets do not guarantee retesting occurred. |

### Evidence needs provenance and timestamps

Every artifact should cite **control ID, scope, environment, identity source/tenant, build, IdP config version, date/time, executor/tool, test data, outcome, limits, and change refs**. A screenshot saying "verified=true" lacking provenance and verification procedures **is insufficient** to conclude users were proofed to required levels.

Evidence often contains highly sensitive data (documents, biometrics, identifiers, login histories). Separate **raw data** from **decision/audit records**, store via access-controlled references per approved retention, and never paste real auth info or live learner data into public tickets.

## 24. Illustrative control register YAML

The template below is **not an official NIST YAML standard or lesson metadata schema**, merely a governance example aiding traceability:

```yaml
controlId: IDA-CORE-01
title: "Identity proofing, linking and federation assurance"
version: "1.0-example"
service: learning-platform
environment: production

scope:
  identities:
    - students
    - teachers
  sources:
    - student-information-system
    - approved-idp
  functions:
    - enrollment
    - identity-linking
    - authenticator-recovery
    - api-token-validation
  exclusions:
    - billing

criteria:
  standardReference: "<approved-guideline-and-version>"
  identityProfile: "<IAL-related-requirements-approved-by-risk>"
  authenticationProfile: "<AAL-related-requirements-approved-by-risk>"
  federationProfile: "<FAL-related-requirements-approved-by-risk>"
  objective: >-
    Only the correctly linked principal may use credentials
    and assertions intended for the authorized service.

ownership:
  controlOwnerRole: identity-assurance-control-owner
  identitySourceOwnerRole: academic-data-owner
  idpOwnerRole: iam-platform-owner
  applicationOwnerRole: learning-platform-backend-owner
  riskOwnerRole: academic-identity-risk-owner
  assessorRole: application-security-assessor
  evidenceCustodianRole: security-evidence-custodian

controls:
  - id: IDA-02
    condition: "No ambiguous identity link is accepted silently"
  - id: IDA-07
    condition: "Token issuer, audience, type and lifetime validated"
  - id: IDA-09
    condition: "Recovery needs risk-appropriate verification"
  - id: IDA-11
    condition: "Identity and affiliation changes affect access"

assessment:
  requiredTests:
    - TC-IDA-02
    - TC-IDA-07
    - TC-IDA-12
    - TC-IDA-13
    - TC-IDA-15
    - TC-IDA-17
  evidenceReferences: []
  currentResult: NOT_VERIFIED
  lastAssessedAt: null
  limitations:
    - "Provider proofing evidence requires separate assessment"

findings: []
exceptions: []
reassessment:
  dueAt: "<ISO-8601-date>"
  triggers:
    - "IdP tenant or issuer changes"
    - "Recovery or authenticator binding changes"
    - "New matching rule or student identity source"
    - "Identity misbinding, impersonation or account takeover"
```

Specifically, `currentResult: NOT_VERIFIED` is the proper pre-assessment state. Having policies, owners, and test lists **is not evidence controls pass**.

## 25. PASS, FAIL, NOT VERIFIED, and uncertainty

| Status | Interpretation | Example |
| --- | --- | --- |
| **PASS** | Evidence shows control meets criteria within scope/time window. | API rejects wrong-audience JWT on build R. |
| **FAIL** | Evidence shows control fails requirements. | Support permits MFA rebinding without mandatory verification. |
| **NOT VERIFIED** | Missing data, untrusted sources, unrun tests, or incomplete coverage. | Provider returns PASS label without fitting claim evidence. |
| **N/A** | Control inapplicable to verified model; rationale documented. | Personal ID document process inapplicable to workload-only principals. |
| **EXCEPTION** | Control applies yet fails, under authorized risk treatment/acceptance. | Legacy feature temporarily restricted with verified expiry and compensating control. |

Never flip `FAIL` to `PASS` after an exception is signed. Never use "18/20 controls PASS" to approve release if the two failures are **recovery bypassing MFA** and **resource servers accepting wrong audiences**.

### Distinguishing four assessment types

- **Evidence confidence:** is evidence complete, well-sourced, fresh, and trustworthy?
- **Identity proofing outcome:** how was identity binding verified?
- **Authentication/federation assurance:** does a session or token satisfy its profile?
- **Risk severity:** what consequences and exploitability follow a failed control?

These results aid decision-making yet **cannot be added into a single "identity trust score"** carrying legal validity or official NIST levels.

## 26. Ownership, RACI, and separation of duties

An identity assurance chain spans multiple teams:

| Role | Responsibility |
| --- | --- |
| **Identity assurance control owner** | Maintains control objectives, scope, quality, evidence, and remediation. |
| **Business identity source owner** | Confirms academic/HR data, relationship states, and source accuracy. |
| **IAM/IdP owner** | Manages tenants, identity provisioning, MFA, recovery, and token trust. |
| **Application owner** | Maintains identity links, token verification, authorization, and session behavior. |
| **Proofing/third-party owner** | Manages provider evidence, privacy, contracts, exceptions, and risk dependencies. |
| **Security assessor/GRC** | Designs verification, analyzes evidence, concludes, and reports findings. |
| **Risk owner** | Decides residual risk and treatments within authority. |
| **Privacy/legal** | Reviews data protection, retention, transfers, and applicable obligations. |
| **SOC/incident responder** | Detects impersonation/compromises, containment, investigation, and post-reviews. |

### Illustrative RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed. This is an **internal organizational template**, not a mandatory matrix for every unit.

| Activity | IDA control owner | Business source owner | IAM/App engineering | Assessor | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Select risk-based proofing/assurance levels | **A/R** | C | C | C | C |
| Maintain authoritative source data | C | **A/R** | I | C | I |
| Implement identity links/authenticators/federation | **A** | C | **R** | C | I |
| Gather evidence and handle missing records | **A** | R | R | C | I |
| Design/assess controls with proper independence | C | C | C | **A/R** | I |
| Remediate token/recovery/mapping bypasses | **A** | C | **R** | C | C |
| Accept residual risk within authority | C | C | C | C | **A/R** |
| Monitor changes/drift and reassessment | **A** | R | R | C | C |

In high-risk systems, the control author should not be the **sole self-certifier** claiming criteria passed when governance demands independent assessment. Release/incident authority may be a separate role rather than equating to risk or control owners.

## 27. Case study: valid SSO yet student record misbound

### Context

An LMS uses `email` as the linking key between the IdP and academic system. Two people have nearly identical names; one record's email was mistyped, and later an email changed. A mapping job using email binds A's account to B's record.

**Outcome:** A logs in via SSO, passes MFA, and the API accepts the issuer-valid JWT, yet returns B's grades and submissions. Operations initially claims "authentication worked, so identity is trustworthy."

### Analysis

| Layer | Existing evidence | Assessment |
| --- | --- | --- |
| Proofing at IdP | A authenticated per IdP mechanism. | Does not prove LMS identity link matches B. |
| Authentication | A used registered authenticator. | Not the primary root of mapping failure. |
| Federation | Token signature/issuer/audience valid. | Only authenticates principal within IdP namespace. |
| Identity linking | Unstable email caused wrong record binding. | **Finding** in identity resolution/linking. |
| Authorization | API checked login then read data via mis-mapped `studentId`. | Lacks defense-in-depth on sensitive data/mappings. |
| Evidence coverage | SSO happy-path tests PASS; email edits/ID collisions untested. | Comprehensive claim **unproven**. |

### Remediation plan

1. **Containment:** block wrong-read paths; review potentially exposed sessions and data per incident/privacy workflows.
2. **Root-cause:** inspect source records, matching rules, email-change history, and privileges to edit identity links.
3. **Redesign:** use namespaced IdP keys (`issuer`, `subject`) bound to stable student IDs from academic sources via verification workflows.
4. **Migration:** audit existing links, routing ambiguous cases to manual review; avoid bulk merges/deletes without rollbacks.
5. **Assessment:** execute `TC-IDA-02/03/14/15` plus migration/negative tests on fixed builds, verifying no cross-record reads.
6. **Evidence:** data reconciliation, test reports, redacted audits, reviews, and change records.
7. **Risk reassessment:** quantify affected accounts, control failure roots, residual risk, and potential spread to instructors/admins.

**Lesson:** SSO, MFA, and JWTs can operate technically cleanly while identity–app binding remains wrong. Each layer needs separate owners, requirements, and evidence.

## 28. Findings, remediation, and exceptions

| Finding field | Example |
| --- | --- |
| Finding ID | `FIND-IDA-04` |
| Control/requirement | `IDA-08` – identity-to-account linking. |
| Scope | LMS SSO, production release R, email-change/matching workflow. |
| Expected | Linking cannot mismerge people upon email changes. |
| Actual | Test lets Account A read Record B. |
| Evidence | Synthetic identities, redacted traces and responses, build/timestamp. |
| Risk impact | Disclosure/record integrity breach; requires investigating real exposure scale. |
| Remediation owner | Identity integration/service owner. |
| Closure criteria | New rules and migration/negative tests PASS; data reconciliation verified. |
| Approval | Risk/release/incident authority per workflow. |

**Do not assume actual fraud occurred** solely from a linking bug; distinguish risk exposure, technical findings, and forensic access investigations.

### Exception records if permitted

Document unmet requirement, scope, root cause, risk scenario, evidence, verified compensating controls, owner, authorized approver, expiration date, remediation, and retests. A weak legacy support recovery flow **does not become secure** because a risk owner granted temporary acceptance. If mandatory obligations forbid exceptions, escalate and enforce compliance actions.

## 29. Continuous assurance and monitoring metrics

| Phase | Activity | Evidence |
| --- | --- | --- |
| **Design** | Risk scenarios, assurance profiles, identity sources, and privacy reviews. | Risk/proofing designs, control mappings. |
| **Implementation** | Matching, authenticator binding, recovery, token/session verification. | Code/config reviews, positive/negative tests. |
| **Release** | Check coverage, IdP trust, role mappings, findings, and decisions. | Build IDs, tests, policy versions, sign-offs. |
| **Production** | Monitor identity edits, login/recovery anomalies, drift/sensor health. | IAM/IdP/SIEM events, case reviews. |
| **Periodic review** | Proofing samples, access reviews, provider assessments, support drills. | Evidence, issue registers, outcomes. |
| **Post-incident/change** | Reassess impacted links, credentials, roles, assertions, and risks. | Incident timelines, remediation/retests. |

### KPIs/KRIs to track

- **Identity inventory coverage:** share of sources/tenants/accounts with owners and stable IDs.
- **Misbinding/duplicate findings:** counts and resolution times within known scope.
- **Proofing decision coverage:** ratio of decisions with evidence, reviewers, outcomes, and versions.
- **Authentication policy coverage:** paths enforcing required MFA/step-up vs. untested bypasses.
- **Recovery/rebinding anomalies:** events needing review and response times.
- **Federation negative-test coverage:** % of APIs/clients tested for issuer, audience, token type, expiry.
- **Stale roles/identities:** privileges lingering post-business events and verified revocation times.
- **Evidence freshness:** % of controls with artifacts matching current builds/IdP configs.
- **Provider shared-control coverage:** customer-side responsibilities reviewed and verified.
- **Incident/finding closure effectiveness:** remediations retested PASS, not just closed tickets.

Never publish `"100% verified identity"` without defining verified for **which stage, which source, and what timeframe**. Never use raw document counts as a proxy for assurance quality.

### Reassessment triggers

1. Changes to IdP, issuer, JWKS, OIDC client, audience, or token semantics.
2. Changes to student/HR sources, stable IDs, matching rules, or tenant/role relationships.
3. Adding proofing providers, biometric workflows, new ID data types, or data regions.
4. Changes to MFA/passkey enrollment, recovery/reauthentication, or session/token lifetimes.
5. Adding grade editing, admin roles, batch import/export, or account delegation features.
6. Incidents of impersonation, account takeover, misbinding, recovery fraud, or PII leaks.
7. Expiring provider reports, notable exceptions, or shifted shared responsibilities.
8. Changes to service/workload identities, CI secrets, role trust, or break-glass paths.

Each trigger requires an **impact assessment** to pinpoint which controls/tests/evidence need re-evaluation. Rerunning the entire program is not always needed, yet prior-release reports cannot serve as perpetual proof.

## 30. Common mistakes

| Error | Why wrong? | Fix |
| --- | --- | --- |
| "MFA exists, so we know who the real person is." | MFA proves an auth factor, not identity proofing. | Separate IAL and AAL; assess enrollment/binding. |
| "Email verified means student record verified." | Emails change/transfer and do not prove business identity. | Use authoritative stable identifiers. |
| "JWT signature passes, so API accepts it." | Wrong audience/type/issuer still makes tokens unfit. | Validate per protocol and intended use. |
| "Proofing provider PASS means everything passes." | Scope/recovery paths, app links, and customer controls may fail. | Review evidence/contracts and run integration tests. |
| "IAL, AAL, FAL sum into one trust score." | These are three dimensions with distinct goals. | Select risk profiles and per-dimension criteria. |
| "Verified once lasts forever." | Attributes, affiliations, and authenticators change or compromise. | Lifecycle/reproofing when needed and reassessment. |
| "Having an IdP removes app responsibility." | Apps must verify tokens, mappings, sessions, and object authz. | Shared responsibility matrix. |
| "TEACHER role suffices to edit any grade." | Rights depend on class/tenant/object. | Negative access tests. |
| "More documents collected means safer." | Can needlessly inflate privacy/biometric risks. | Data minimization and proportional methods. |
| "Biometric liveness PASS guarantees the right person." | False positives/negatives and spoofing occur. | Test methods, human reviews, and appeals. |
| "Email OTP suffices to recover admins." | Mailbox compromises and support social engineering. | Risk-based verification and authenticator rebinding controls. |
| "Tokens revoke instantly when IdP disables accounts." | Self-contained tokens work until expiration. | Inspect revocation/TTLs and effective access. |
| "JWT unit tests PASS means production passes." | Tenants/configs/keys/legacy paths and builds can differ. | Effective config tests and impact assessments. |
| "Zero fraud alerts means zero fraud." | Logs/connectors/alert rules may fail or miss coverage. | Telemetry health, synthetic tests, and investigations. |
| "Signed exception means control PASS." | Acceptance does not alter implementation status. | Track gaps separately; retest post-remediation. |

## 31. Case scenarios and solution hints

### A. Valid token yet meant for a different API

Spring Boot receives a validly signed, unexpired JWT whose audience targets another admin app.

**Question:** Threat and tests?

**Direction:** Federation/token substitution; run `TC-IDA-12/13`, checking token type, audience, issuer, and intended use. Do not misattribute this flaw to identity proofing.

### B. Two students sharing a name and one changes email

The app maps by email, returning Person B's submissions when A logs in legitimately.

**Question:** Does MFA solve this?

**Direction:** No. Identity resolution/linking and object authorization need stable IDs + namespaces, ambiguity reviews, and negative tests.

### C. Helpdesk resets MFA using student ID/birth date

A caller supplies publicly discoverable info and requests an authenticator reset.

**Question:** Is the evidence enough?

**Direction:** Not by default; require risk-based recovery verification, approvals, audits, anti-social-engineering, and checks on impacted sessions/credentials.

### D. Genuine document yet presenter is not the owner

Document validation passes yet fails to verify the sender.

**Question:** Which stage is missing?

**Direction:** Verification/binding of the requester to the evidence; document validity is only one component.

### E. eKYC provider changes methodology

The provider switches from supervised review to fully automated; the organization reuses last year's evidence.

**Question:** Can the old assurance conclusion stand?

**Direction:** Not automatically; requires change-impact assessment, provider scope, false decisions, privacy, fraud, and integration tests.

### F. Instructor still identity-verified yet stopped teaching

Grade-editing rights for Class A remain unrevoked.

**Question:** Does raising IAL fix this?

**Direction:** No. This is identity/attribute lifecycle and object authorization; requires assignment sources, revocation, and negative tests.

### G. Phishing-resistant passkey alongside weak support recovery

The app uses passkeys for login yet support allows adding authenticators via poorly verified email.

**Question:** Where does trust stand?

**Direction:** Binding/recovery is a takeover vector; assess requester verification, approvals, audits, revocations, and notifications.

### H. Ownerless CI token

An old bot retains production deploy tokens after its team disbanded.

**Question:** How to inspect?

**Direction:** Workload identity provenance, owner, effective IAM scope, key usage, staged revocation, and negative tests; never apply human proofing/last-interactive-login rules.

## 32. Practical checklist and references

Before declaring **identity assurance has been evaluated**, check:

1. **Scope:** defined user/workload groups, use cases, apps, tenants, environments, and releases?
2. **Claims:** separated proofing, authentication, federation, authorization, and sessions?
3. **Risk:** target levels grounded in consequences, threat models, and business needs?
4. **IAL/AAL/FAL:** if assigning levels, cited standard edition and verified every criterion?
5. **Inventory:** stable identity IDs, namespaces, owners, and authoritative data sources?
6. **Resolution:** tested duplicates, email edits, relinking, merges/splits, and ambiguous cases?
7. **Evidence:** provenance, validity, authenticity, freshness, independence, and privacy?
8. **Verification:** bound the right requester to identity evidence?
9. **Enrollment/binding:** authenticators bound only when qualified, preventing bypasses/CSRF?
10. **Recovery:** risk-based verification, revoked credentials, alerts, appeals, and audits?
11. **Authentication:** MFA/passkeys/legacy paths and step-up aligned with profiles?
12. **Federation:** issuer, audience, signature, expiry, token type, trust, and subject namespaces?
13. **Authorization:** roles/tenants/classes/objects verified per principal and actual state?
14. **Lifecycle:** academic/HR/contract events, stale accounts, session/key revocation?
15. **Workloads:** service/CI identities hold provenance, owners, least privilege, and rotation?
16. **Privacy:** minimization, access/retention/biometric risks, and alternative channels?
17. **Providers:** shared responsibilities, contract/assessment scope, and customer controls?
18. **Assessment:** positive/negative/failure tests, build/environment/time, assessors, and limits?
19. **Status/risks:** PASS, FAIL, NOT VERIFIED, N/A, EXCEPTION clearly separated?
20. **Continuous:** findings have remediation/retests; triggers and evidence freshness monitored?

**Remember:** Evaluating identity assurance means evaluating **the chain connecting real subjects, identity records, authenticators, authentication events, federation tokens, and access permissions**. Each link carries distinct controls and evidence. **Security assurance** is grounded only when claims are verified against **risks, scope, versions, evidence, limits, and authority**—and reassessed as users and systems evolve.

### Guiding reference materials

- **NIST SP 800-63 – Digital Identity Guidelines:** reference for assurance dimensions and identity models; verify selected edition before assigning IAL/AAL/FAL.
- **NIST SP 800-63A:** reference for identity proofing/enrollment, identity evidence, validation, and verification.
- **NIST SP 800-63B:** reference for authentication, authenticator lifecycles, security properties, recovery, and sessions.
- **NIST SP 800-63C:** reference for federation and assertion security.
- **NIST SP 800-53 and 800-53A:** security/privacy controls and assessment methods via examine, interview, test.
- **NIST Cybersecurity Framework:** risk governance goals, identity protection, and continuous improvement.
- **OWASP ASVS, Authentication Cheat Sheet, and Multifactor Authentication Cheat Sheet:** requirements and verification methods for authentication, recovery, and authorization.
- **OpenID Connect Core and OAuth 2.0 Security Best Current Practice:** protocol rules, token validation, and federation integration.
- **WebAuthn/FIDO2 specifications:** technical foundations for public-key authenticators and phishing resistance within technology scope.
- **ISO/IEC 27001 and ISO/IEC 27002:** governance frameworks, identity/access management, accountability, and scoped audits.

Code snippets, control IDs, matrices, scenarios, and YAML in this lesson are **educational samples**, not certification that a production system meets IAL/AAL/FAL or specific compliance mandates. In practice, establish **standards/editions, risks, real evidence, scope, and authorized approvers**.
