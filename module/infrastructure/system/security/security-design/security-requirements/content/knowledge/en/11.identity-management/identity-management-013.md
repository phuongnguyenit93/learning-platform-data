# Identity proofing

## 1. What problem does identity proofing solve?

**Identity proofing** is the process of collecting and evaluating evidence to establish confidence that a subject participating in a workflow genuinely corresponds to the identity they claim. This process commonly appears during account registration, verifying certificate recipients, employee onboarding, or establishing high-impact access.

For example, a learning platform lets anyone register to read free articles. When a learner requests a named certificate, the platform must decide how to verify the recipient. Logging in via email alone does not prove the declared name is genuinely their identity.

Identity proofing does not mean hoovering up excessive personal data. The goal is establishing confidence commensurate with business purpose using necessary evidence while limiting risks of spoofing, errors, and sensitive data processing.

In security requirements specifications, the question to answer is: **what must the system trust about the subject, based on what evidence, within what scope, and what must happen if evidence is insufficient?**

## 2. Distinguishing related concepts

| Concept | Primary question | What must not be inferred |
|---|---|---|
| Identity proofing | Is the participant bound to the claimed identity? | They may access every resource |
| Authentication | Does the current subject prove control of an auth factor? | The initial identity profile was always accurate |
| Authorization | Which actions on which resources may the subject take? | The subject's legal name has been verified |
| Email or phone verification | Does the subject control an address or phone number at check time? | The subject is the person named on the profile |
| Identity federation | Which assertions did the system receive from an identity provider? | Those assertions underwent proofing fitting the target purpose |

An MFA-protected account can still be created under a fake identity. Conversely, a well-proofed profile can still be taken over if login credentials are stolen. Thus proofing and authentication work together while keeping clear which distinct assurances each supplies.

"Identity" also does not always mean an individual's legal name. An app may only need to know a subject belongs to an organization, meets an eligibility attribute, or completed an earlier workflow. Identify the exact assertion to trust before demanding ID documents or biometrics.

## 3. Determining scope from business risk

Before picking technology, designers must identify which actions demand proofing and the consequences of false accepts or false rejects.

**False acceptance** occurs when an ineligible person is recognized as the identity subject. **False rejection** occurs when an eligible user fails to complete the workflow. Both carry impact: one enables fraud, while the other blocks legitimate users from services or forces them onto weaker support paths.

Examples in a learning platform:

| Activity | Required assertion | Risk-based approach |
|---|---|---|
| Reading public materials | No legal-name assertion needed | Do not require proofing merely to read public content |
| Saving personal progress | Current account controls login method | Appropriate account management and authentication |
| Issuing named certificates | Recipient binds to identity printed on certificate | Proofing per certificate type policy |
| Granting academic admin rights | Subject belongs to organization and holds duty | Verify org relationship, paired with approval and authorization |
| High-value account recovery | Requester holds sufficiently strong grounds to reclaim account | Dedicated recovery workflow, avoiding easily googled profile trivia |

Do not impose identical document collection across all actions merely because a verification tool is integrated. Internal trust levels must state explicit evidence and limits; never treat a `HIGH` label as equivalent to an external standard's assurance tier by name alone.

## 4. Core workflow steps

A helpful decomposition covers resolving the identity profile, validating evidence, and verifying the link between the participant and that identity. Afterward, bind the result to the exact managed account or subject.

```mermaid
flowchart TD
    A[Business action needing verification] --> B[Define assertion to trust]
    B --> C[Collect required attributes and evidence]
    C --> D[Resolve profile within relevant scope]
    D --> E[Evaluate evidence validity]
    E --> F[Verify participant binds to identity]
    F --> G{Meets policy conditions?}
    G -->|Yes| H[Bind outcome to exact subject]
    G -->|Unclear| I[Supplemental review or support]
    G -->|No| J[Reject request and log reason]
    H --> K[Permit approved purpose only]
```

### 4.1. Identity resolution

**Identity resolution** identifies the target profile within the system scope or relevant dataset. It may require attribute normalization, duplicate detection, and resolving cases where multiple people share similar info.

Matching names do not prove two profiles are the same person. Differing names do not always prove two distinct people, due to name changes, spelling variations, or data errors. Matching rules must handle these cases and never auto-merge accounts solely on name or email.

### 4.2. Evidence validation

**Evidence validation** assesses whether evidence is an accepted type, consistent, policy-compliant, and free of tampering or untrusted signals. When permitted reference sources exist, define which attributes each source has authority to confirm.

A legible document photo does not prove the document is authentic. Accurate OCR extraction also does not prove the sender is the subject on the document. Separate data extraction results from authenticity validation results.

### 4.3. Verifying the link between participant and identity

**Identity verification** in this workflow assesses the connection between the active participant and the presented identity. Depending on context, use live interaction, trusted confirming sources, proof of control over an already-bound channel, or other suitable cross-checks.

A code sent to a phone number just entered by the requester proves only control of that phone number. It does not become independent proof of identity. Independence and provenance of verification channels are part of design.

### 4.4. Binding to the target account

Outcomes must bind to the exact internal identity, transaction session, and purpose. If an attacker can swap the target account after a legitimate user verifies, the entire proofing can be hijacked to verify another account.

When workflows include registering a new auth factor, protect the step linking that factor to the account. Successful proofing does not make subsequently added credentials automatically trustworthy.

## 5. Designing evidence policies

An evidence policy must clearly define mandatory attributes, accepted evidence types, issuing or confirming sources, validity windows, and supplemental review triggers.

Do not lump everything into "uploaded an ID document." For example, a document photo might miss the side with needed info, the document type may be disallowed for that request, or attributes may have changed post-issuance.

Key questions include:

- Which source confirms which attribute, and what limitations does that source have?
- Under what workflow policy must evidence remain unexpired?
- Is information already verified by another organization accepted?
- Are multiple pieces of evidence truly independent, or do they derive from one forged profile?
- If one document type is missing, what approved fallback verification path exists?
- What triggers rejection, supplemental requests, or human review?

Submitting one document twice does not form two independent sources. Two databases copying from one upstream feed also do not supply two independent confirmations. Combining evidence must inspect provenance, not just count.

## 6. Remote, assisted, and in-person proofing

### 6.1. Remote workflows

Remote workflows often face low image quality, network drops, heterogeneous browsers/devices, and injection attacks into capture pipelines. Requirements must distinguish technical errors from fraud conclusions.

If using face matching or liveness checks, specify targets, bounds, and effectiveness evaluation. Liveness checks are anti-spoofing signals; they neither prove all identity attributes nor eliminate all risks from synthetic media or compromised devices.

False-accept and false-reject rates must tie to evaluation conditions, attack types, input quality, and user populations. A single headline number does not guarantee equal performance across every usage context.

### 6.2. Assisted workflows

Support staff need clear guidance on viewable evidence, decision rights, exception limits, and rationale logging. Never allow skipping all checks merely because a user contacted support.

For high-risk cases, separate reviewers from exception approvers. Systems must restrict editing outcomes, preserve decision history, and limit staff access to sensitive dossiers.

### 6.3. In-person workflows

In-person verification allows checking participant and evidence in one interaction, yet still carries risks of forged documents, deceived staff, or recording the wrong subject. Define examiner responsibilities, tools used, and how results bind to target accounts.

Accessibility fallback paths need defined trust policies rather than becoming easily exploited shortcuts. Users lacking compatible devices should be routed to usable workflows rather than flagged as fraudulent just for failing a technical step.

## 7. Outcome states and validity

Designs should separate proofing transaction state from account state. Someone may use general features while a certificate request remains under verification, if business policy allows.

Example transaction states:

| State | Meaning | Security implication |
|---|---|---|
| `PENDING` | Insufficient inputs or still processing | Do not grant capability requiring successful proofing yet |
| `NEEDS_REVIEW` | Requires supplemental inspection | Pending authoritative decision, never auto-treat as passed |
| `VERIFIED` | Meets policy for defined purpose | Usable within matching scope and timeframe |
| `REJECTED` | Fails policy | Deny requested capability; provide suitable next steps |
| `EXPIRED` | Transaction or outcome expired | Never use as a currently valid outcome |
| `CANCELLED` | Transaction cancelled | Reject late results attempting to complete transaction |

Never use a single `verified=true` flag for all purposes. Useful outcomes carry applied policy, policy version, verification timestamp, purpose, outcome origin, and link to internal subject.

Conceptual model example:

```yaml
proofingResult:
  transactionId: prf-8e21
  subjectId: learner-704
  purpose: named-certificate
  status: VERIFIED
  policyId: certificate-identity-v2
  policyVersion: '2.3'
  verifiedAt: '2026-01-15T09:00:00Z'
  validUntil: '2026-02-14T09:00:00Z'
  assuranceProfile: certificate-identity-internal
  evidenceReference: restricted-evidence-reference
```

Values are illustrative examples, not mandatory schemas or durations. `evidenceReference` is strictly a reference; state records should never store document photos, full ID numbers, or biometric data.

The 30-day window in the example represents a policy choice needing risk-based justification. Proofing expiration does not automatically lock all account features; systems must define which actions require re-verification.

## 8. Threat model and controls to specify

| Threat | Exploitable weakness | Control to turn into requirement |
|---|---|---|
| Stolen identity usage | Accepting document data without checking participant | Verify participant binding via fitting methods |
| Synthetic profiles | Combining real and fake attributes into a nonexistent person | Verify consistency and provenance of attributes |
| Image or interaction spoofing | Trusting a single visual signal | Anti-spoofing, attack-type evaluation, and supplemental review |
| Swapping target account | Outcomes loosely bound to initiated transaction | Immutable binding among transaction, subject, and purpose |
| Reusing old outcomes | Skipping expiration or transaction ID checks | Validity checks, anti-replay, and usage bounds |
| Spoofing vendor callbacks | Trusting HTTP payloads without authenticating origin | Verify message authenticity and match transaction server-side |
| Probing others' dossiers | Treating dossier IDs as access capability | Enforce object-level authorization per dossier access |
| Support abuse | Support staff arbitrarily bypassing all checks | Restrict privileges, exception workflows, and decision history |
| Evidence store theft | Over-collecting data or sharing across many services | Data minimization, isolated storage, and access controls |
| Brute-force / bulk attempts | Unbounded attempts, sources, or targets | Risk-based rate limits and behavioral monitoring |

Rate limits should not rely solely on IP addresses. Legitimate users often share networks while attackers rotate IPs. Combine multiple signals and provide support flows when legitimate users hit limits.

User-facing messages should help fix errors without disclosing detailed check rules enabling evasion or leaking other profiles. Internal reasons and external messages may carry different granularity.

## 9. Protecting data across the entire lifecycle

### 9.1. Minimization and purpose limitation

Collect only data needed for defined assertions. If the purpose needs only confirming a subject satisfies an attribute, evaluate receiving an attribute attestation instead of copying entire raw records.

Minimization must cover inputs, derived data, logs, support copies, and backups. Never feed evidence into analytics or model training merely because it was collected for proofing.

### 9.2. Storage and access

Evidence stores should isolate access from general application data. Staff needing only verification status must not inherently view document photos. Upload or download URLs need appropriate scope and expiration; hard-to-guess paths do not replace authorization checks.

Protect data in transit and at rest, scope key management to accountability boundaries, and audit dossier reads. File upload pipelines must restrict file types, sizes, and untrusted content handling so evidence files never execute malicious payloads inside support tools.

### 9.3. Retention and deletion

Requirements must specify which data stays for how long, retention start markers, approved legal holds, and copy handling. Never write "delete immediately" if backups follow an undescribed lifecycle.

After deleting raw evidence, retaining a minimal outcome record or decision history per defined policy may be necessary. Minimal records must not accidentally re-embed the very data slated for deletion. Masking ID numbers in the UI also does not mean data was deleted from storage.

## 10. Vendor integration and trust boundaries

When using external vendors, the app still decides which outcomes are trusted for which purposes. A vendor's `APPROVED` status label is insufficient; know which workflow ran, what checks occurred, and whether outcomes satisfy internal policy.

Integration requirements must cover:

- Server initiates transactions and binds to internal subjects, never trusting arbitrary target accounts returned by browsers.
- Outcomes authenticate via vendor-supported mechanisms with clear trust scopes and key management.
- Validate environment, transaction ID, purpose, and matching binding fields.
- Never treat `success=true` query params on browser redirect pages as verified outcomes.
- Duplicate callbacks handled idempotently; out-of-order messages never regress states or reopen cancelled transactions.
- Unknown outcomes, network errors, and timeouts never default to passing results.

During async processing, recheck mutable state before recording completion. If the user cancels or their account gets disabled while the vendor processes, late callbacks must honor those conditions.

Switching vendors, updating policy versions, or altering check types changes the meaning of trust tiers. Version policies and evaluate compatibility rather than mapping every state into a single verified flag.

## 11. Turning objectives into measurable requirements

Requirements below apply to a hypothetical platform needing proofing before issuing named certificates. Timing parameters are illustrative choices; real systems must finalize values against risk and operational capabilities.

| ID | Requirement | Verification evidence |
|---|---|---|
| IP-SCOPE-01 | Issue named certificates only when proofing for the exact subject meets certificate policy and remains valid at issuance decision time | Decision log referencing subject, policy, and validity |
| IP-BIND-01 | Transactions bind to internal subject and purpose at initiation; changing subject or purpose requires a new transaction | Edit requests denied or spawn new transactions; old outcomes never transferred |
| IP-EVID-01 | Accept only evidence types and conditions allowed by current policy version; missing mandatory checks cannot write `VERIFIED` | Decision record shows policy version and unmet conditions |
| IP-RESULT-01 | Never trust browser redirect data as outcomes; server verifies outcomes via approved integration mechanisms | Tampering browser status params leaves server trust state unchanged |
| IP-REPLAY-01 | Replaying an outcome message creates no extra verifications or permissions; stale callbacks never reopen `CANCELLED` transactions | Single consistent business outcome across duplicates and out-of-order deliveries |
| IP-ACCESS-01 | Subjects view only their own transaction progress; viewing evidence requires specialized support privileges and is audited | Cross-access checks denied, matching events logged |
| IP-REVIEW-01 | Only authorized reviewers decide `NEEDS_REVIEW` cases; exceptions require justification and accountable owner | Decision history and authorization tests |
| IP-TIME-01 | Transactions incomplete after 48 hours from initiation expire; late results never auto-complete expired transactions | Submit callback past limit and check status |
| IP-RET-01 | Raw evidence of closed transactions leaves active storage within 7 days unless under time-bound approved hold | Deletion reports, storage inspection, and exception list; backups per separate policy |
| IP-FAIL-01 | When reliable outcomes cannot be obtained, hold unverified state, show next steps, and never issue named certificates | Simulate dependency failures and inspect certificate issuance decisions |
| IP-LOG-01 | Application logs must not contain evidence photos, full document numbers, biometrics, or vendor credentials | Inspect logs from success and failure flows |

Deletion requirements must pair with backup, recovery, and vendor-copy retention policies. The 7-day mark in the table applies only to the example's active storage; never construe it as promising all copies everywhere vanished simultaneously.

## 12. Example flow: verifying before issuing a certificate

Learner `learner-704` completed a course and requests a named certificate. The system does not infer the name was proofed merely because the account holds a verified email.

1. Server validates the certificate request action, creates a proofing transaction with purpose `named-certificate`, bound to `learner-704`.
2. Learner is informed which attributes need verification, accepted evidence types, and data handling practices.
3. Evidence collection and checks run per applicable policy. Ambiguous cases route to supplemental review rather than auto-passing.
4. Server receives trusted outcome, validating transaction, subject, purpose, policy version, and validity.
5. System updates outcome in a controlled state transition. Duplicate callbacks cause no extra outcomes or business actions.
6. Certificate service rechecks conditions at issuance time, including certificate eligibility and proofing validity.
7. Evidence store runs retention/deletion policy; certificate service uses only attributes needed for the certificate.

If the user edits their display name after step 4, the system does not assume the new display name is a verified attribute. Distinguish self-declared attributes, verified attributes, and provenance of each. Changing attributes printed on a certificate may require re-verification or review per policy.

If a passing outcome applies only to certificate issuance, never reuse it to self-grant admin privileges or bypass account recovery workflows. Each purpose carries separate risks and acceptance conditions.

## 13. Acceptance criteria and boundary scenarios

Writing acceptance criteria directly into specs shows implementers what evidence to collect. Scenarios below describe intended verification approaches, not claims any system has been tested.

| Scenario | Verification action | Expected outcome |
|---|---|---|
| Happy path | Complete policy-compliant evidence for right account | Passing outcome bound to exact subject and purpose |
| Email-only verification | Use email-verified-only account to request named certificate | Not accepted as qualifying proofing |
| Swapping target account | Attempt switching subject in request or callback | Rejected; outcome never shifts to another account |
| Spoofing browser outcome | Edit status parameters in return URL | Server trust state stays unchanged |
| Invalid message | Send outcome with unverified origin or wrong environment | Not accepted as passing outcome |
| Callback replay | Send same valid outcome multiple times | Zero duplicate business side effects |
| Cancel then receive outcome | Cancel transaction before valid callback arrives | Transaction stays cancelled, certificate not issued |
| Expired transaction | Send outcome past the example's 48-hour cutoff | Does not auto-complete old transaction |
| Cross-dossier access | Use account A to access B's transaction or evidence | Denied by object authorization, zero data leak |
| Vendor unresponsive | Simulate timeout or unknown state | Keeps unverified state and provides next steps |
| Camera unavailable | Eligible user cannot meet device requirement | Policy-compliant support path without lowering trust |
| Attribute edited post-proofing | Change display name then request printing new name on certificate | Does not infer new name is verified |
| Retention window ends | Check records due for deletion in active store | Deleted per policy or covered by valid hold exception |

For manual review flows, test unauthorized users trying to edit decisions. For long-running verification flows, test state mutations during wait times so stale decisions are never applied.

## 14. Operations and decision quality

Proofing effectiveness is not measured solely by completion rates. An overly lenient flow finishes quickly while admitting spoofs; an overly strict flow rejects legitimate users and creates pressure to bypass controls via support.

Metrics to examine in context include completion rate by method, processing time, escalation-to-review rates, overturned appeal rates, and fraud discovered post-acceptance. Not all fraud is caught, so discovered incidents cannot represent the entire true false-acceptance rate.

Policy changes require an accountable owner, versioning, rationale, and impact assessment. Never lower requirements solely to boost completion rates without assessing risk. When changes alter trust tiers, specify whether old outcomes need re-evaluation or apply to new transactions only.

Incident response must also address suspect evidence or outcomes from a compromised source. Systems must identify subjects verified via the relevant source and policy version to scope impact, rather than holding a single sourceless verified flag.

## 15. Common requirement phrasings prone to misinterpretation

| Insufficient phrasing | What is missing | Clearer specification |
|---|---|---|
| "Users must have real identities" | Unclear attributes, evidence, and purpose | State required assertions alongside acceptance workflow |
| "Uploading an ID means verified" | Fails to separate submission, validation, and participant binding | Define distinct steps and pass conditions |
| "MFA removes need for proofing" | Confuses credential control with claimed identity | Specify both assurances aligned to respective risks |
| "If vendor passes, allow through" | Unbound to policy, subject, or result authenticity | Verify origin, transaction, purpose, and trust conditions |
| "Keep all dossiers just in case" | Lacks purpose bounds or retention limits | Define minimal data and per-type lifecycle |
| "If broken, support verifies manually" | Support path can bypass all controls | Define support privileges, evidence, and exceptions |
| "Verify once, valid forever" | Ignores attribute edits, purposes, and risk tiers | State validity, reuse scope, and re-verification triggers |

A sufficiently clear identity proofing requirement connects identity assertions to evidence provenance, controlled decisions, and permitted business actions. Outcomes require provenance, scope, and expiration; data is processed strictly for defined purposes; every error or support path upholds the system's committed trust tier.
