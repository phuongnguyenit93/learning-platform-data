# Phone number recovery evidence

## 1. Goal and scope

In account recovery, the critical question is not just "can the requester receive an SMS?", but also "what evidence authorizes this person to change the phone number of an existing account?". Receiving a code at a new number, knowing the old number, and having a document photo are different facts; they do not automatically produce the same authority.

This lesson belongs to the **Phone Number Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, within the scope of designing secure recovery workflows when users lose their password, MFA, passkey, or authentication device. The focus here is how to collect, verify, and combine evidence before adding, replacing, or removing security privileges tied to a phone number.

After this lesson, learners can:

- Distinguish claims, raw data, verified evidence, and risk signals.
- Identify precisely which claim each piece of evidence supports and which claims it does not support.
- Evaluate provenance, subject binding, freshness, status, and independence of evidence.
- Design an evidence record with explicit usage scope and lifecycle.
- Make grounded decisions without turning the support branch into an MFA bypass or collecting excessive personal data.

The schemas, rules, and examples in this lesson are illustrative designs. They are not a scorecard for self-asserting NIST assurance compliance or a requirement to collect identity documents for every product.

## 2. Starting from the claim to be proved

### 2.1. Claims commonly conflated

| Claim | Related evidence example | Limit to preserve |
| --- | --- | --- |
| Requester currently controls a channel | Returned the exact challenge sent to target phone number | Does not prove authority to modify the existing account |
| Requester controls a credential bound to the account | Fresh authentication result using registered authenticator | Must inspect credential type, status, and actual auth level |
| Requester has account recovery authority | Evidence bundle satisfying the account's recovery policy | Does not automatically grant all admin rights or bypass all MFA |
| Requester matches a previously verified identity | Re-verification result linkable to initial identity record | Genuine document does not automatically link to a pseudonymous account |
| Old number is no longer safe | Grounded report, event, or info from appropriate source | Evidence threshold to suspend a channel may differ from adding a new one |
| New number meets authenticator binding policy | Number control verification and binding condition checks | Does not mean the number stays with one person forever or resists all SIM swaps |

A phone number can serve as a sign-in alias, SMS factor, recovery channel, and notification address. Authority to change contact info in a profile is not inherently authority to replace authentication factors or remove MFA.

### 2.2. Separating five data layers

Consider a requester saying: "I lost my old number; here is my phone bill and my new number."

1. **Claim:** the person states they lost the number and own the account. This is input context for choosing how to proceed.
2. **Raw data:** bill image, form contents, entered codes, and uploaded files. They carry no inherent authenticity.
3. **Verification outcome:** the system checked a specific source or protocol and recorded what was confirmed.
4. **Evidence on record:** verified outcome together with provenance, subject, scope, timestamp, status, and usage limits.
5. **Decision:** policy evaluates an evidence set to allow, request additions, escalate for review, or deny a specific action.

A screenshot showing the word "verified" is not equivalent to a verification result produced by a trusted server. Likewise, an agent marking "documents viewed" does not specify whether the document's authenticity, the presenter, or the account link was verified.

NIST distinguishes checking the validity, accuracy, and authenticity of evidence from verifying that the presenter matches that identity. This distinction helps avoid treating a plausible-looking document as sufficient for every recovery decision. See [NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

## 3. Framework for evaluating a piece of evidence

Never label something "strong" solely from its data category name. A newly added security key after an account takeover differs from a key registered beforehand with no compromise indicators. A valid bill from last year differs from active data at the issuing source.

| Evaluation dimension | Question to answer | Example weakness |
| --- | --- | --- |
| Provenance | Who issued or verified the result? What claim is that source authoritative for? | Trusting a user-submitted screenshot instead of a trusted source outcome |
| Authenticity and integrity | Could the result be forged, altered, replayed, or context-swapped? | Unauthenticated webhook or missing transaction binding |
| Subject binding | Which account, tenant, person, or target number does the evidence belong to? | Valid OTP, yet from a different case |
| Establishment history | When and on what grounds was the channel or credential bound? | Channel just added in a suspicious session treated as long-term fallback |
| Freshness | When was the observation made; does it still meet policy? | Using number-control proof from weeks ago to activate today |
| Current state | Has the credential or outcome been revoked, consumed, superseded, or suspected compromised? | Already-used recovery code counted again |
| Independence | Do pieces of evidence share a point of failure or recovery path? | Both SMS and email inbox recover via the exact suspected-compromised number |
| Usage scope | Which claim or action does the outcome permit? | Using new-number verification to approve removing old MFA |
| Auditability | Can provenance, method, version, and acceptance grounds be reconstructed? | Storing only a `verified=true` flag |
| Data necessity | Is storing raw data needed for the goal, or only the outcome? | Collecting full ID docs when another evidence path already sufficed |

"Freshness" and "establishment history" are two separate dimensions. Fresh authentication from a credential with trusted history is required; neither can be replaced by a rule like "older than N days is safe." An attacker who has held an account for a long time can still possess an old credential.

Evidence with valid provenance yet unrelated to the claim under consideration must be excluded from that inference. Carrier data on subscriber status does not turn into application account administration authority.

## 4. Evidence categories and limitations

### 4.1. Authenticators already bound to the account

Authentication results from a security key, passkey, password, or OTP app can prove control of a credential bound to the account. The value of the outcome depends on the protocol, authenticator type, server-side checks, and actual authentication level.

When using as grounds to change a number, verify:

- Does the credential match the exact binding with the account and tenant being processed?
- Did the credential exist prior to the request and was it bound through an appropriate process?
- Are there lost, revoked, or suspected compromise reports for the credential or device holding it?
- Is the authentication result sufficiently fresh and bound to the high-risk action?
- Were all method requirements fully verified server-side, or did it just trust a frontend flag?

A correct password is not inherently enough to drop the second factor on an account requiring MFA. Nor should every passkey usage be labeled the exact same assurance level solely from the method name; inspect actual attributes and verification outcomes per policy.

### 4.2. Saved recovery codes and codes issued via established channels

Saved recovery codes are pre-prepared secrets for use when normal methods are lost. On-demand recovery codes instead rely on an established delivery method or recovery contact per policy. They differ from an OTP sent to a new number just entered by the requester.

Check codes against the exact account, purpose, single-use status, and combination rules. Never accept codes through a ticket for agents to "check for you"; users must enter them into the official interface with appropriate protections. What gets stored is "server accepted evidence type X for case Y," not a copy of the secret.

NIST describes recovery options such as saved recovery codes, issued recovery codes, recovery contacts, and identity re-proofing; combinations depend on assurance level. For example, at AAL2, the document cites combinations of codes across distinct methods, or a code alongside a remaining single-factor authenticator, or re-proofing when initial identity evidence exists. See [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

Do not conclude any two codes equal two independent methods. Two codes sent to the same email inbox, or an SMS and a voice call to the same number, share the exact same control channel.

### 4.3. Control over the new phone number

An SMS or voice challenge to the new number can confirm the requester received a code at that number at a specific time and within a specific transaction. The challenge must bind to the normalized number, target revision, account, tenant, and recovery case.

This outcome is suitable for confirming the **target channel to be added**, once grounds for replacement authority already exist. It does not prove historical ownership of the old account, the recipient's real identity, or the number's long-term safety.

A provider accepting a send request, reporting delivery, or reporting SMS capability does not mean the requester returned the right code. Similarly, entering the right OTP does not rule out code forwarding, social engineering, or interception by someone holding an unauthorized SIM.

### 4.4. Old number and carrier-sourced information

Active status, recent SIM changes, number porting, or subscriber history can support risk assessment and clarify a claim within the source's data scope. Coverage, observation timestamp, result meaning, and how the source is authenticated must be known.

| Fact | What it can support | What it does not prove on its own |
| --- | --- | --- |
| Number active status | Technical characteristics of channel at check time | Requester is the application account owner |
| SIM swap or porting signal | Change activity needing evaluation | Every change is fraud or no change means safety |
| Subscriber confirmation from proper source | A subscriber relationship per the source's data | Named subscriber is the sole user of every application |
| Telecom bill or contract | Recorded relationship or transaction info | Presenter currently controls the number and owns the old account |
| OTP received at old number after regaining SIM | Code reception capability at that time | All old privileges automatically restored after compromise report |

Subscriptions may be in the name of a business, relative, or shared contract holder. Name mismatch does not automatically prove fraud; name match also does not suffice to link to an application account. Numbers can be reassigned to others, so current SMS reception does not prove continuity of the account owner over time.

If the old number has been marked untrusted, reusing it as evidence must go through a re-evaluation policy. Never simultaneously treat the number as compromised to open recovery and treat an OTP on that number as independent approval evidence.

### 4.5. Documents, identity records, and organizational confirmation

Documents hold value only within a designed verification method: checking source and validity, verifying the presenter when needed, and matching against the account's existing identity binding. A sharp photo or matching display name does not replace those steps.

For enterprise accounts, authorized HR or admin sources can support a defined process. Define who may confirm, what they confirm, via which channel, and whether conflicts of interest exist. A message claiming to be a manager or an email address supplied by the requester is not a trusted source.

For pseudonymous accounts never bound to a real identity, genuine documents do not connect the document holder to the account. If suitable recovery evidence no longer exists, this gap cannot be solved by demanding more documents lacking an original link.

## 5. Facts to use only as context or risk signals

| Fact | Reasonable usage | Inference to avoid |
| --- | --- | --- |
| User remembers old number, DOB, address | Locating case or choosing branch within permitted scope | Knowing profile info means authority to remove MFA |
| Screenshot of logged-in UI | Suggests checking an independent source | Screenshot proves a currently valid session |
| Caller ID displays familiar number | Contact context | Displayed number guarantees caller is the account owner |
| IP, geolocation, browser type | Supporting signal to tune evaluation | Familiar IP is real owner or unfamiliar IP is definitely attacker |
| Device cookie or old session | Session context and possibly existing privileges | Active session is always enough to replace MFA factors |
| Invoice, transaction, or public content history | Assists matching when policy permits | Knowing history is sufficient sole proof to transfer authority |
| No SIM swap alert | No signal recorded from the source used | Proved no SIM swap occurred |
| Requester claims extreme urgency | Prioritizing support triage | Permitted to skip evidence requirements |

Risk signals can cause the system to demand extra steps or escalate for review, yet never replace authority-proving requirements. A low risk score does not create a link to the account if that link has not been verified.

OWASP notes not relying solely on an active session when changing MFA factors and treats it as a high-risk action. See [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

## 6. Independence: multiple facts may trace to one control path

### 6.1. Mapping dependencies rather than merely counting

Suppose a case has three results: SMS OTP to old number, voice call code to old number, and recovery code sent to an email inbox. If the inbox can be taken over using only the old number, all three results may depend on a single point of failure.

```mermaid
flowchart LR
    P[Control of old number] --> S[Receive SMS]
    P --> V[Receive code via voice call]
    P --> R[Inbox access reset path]
    R --> E[Receive code in inbox]
    S --> D[Recovery case]
    V --> D
    E --> D
```

The diagram holds only when the inbox recovery path in the actual situation suffices to grant code-receiving privileges. Do not assume every inbox or sync service has identical properties. When dependencies are unknown, record the unknowns and apply corresponding policy; never assume independence by default.

Distinguish **authentication factor type** from **failure domain**. Two factors on the same device are not automatically considered one factor; conversely, two differently named services are not automatically independent. Evaluate secret protection, activation mechanisms, recovery paths, and whether one incident compromises both.

### 6.2. Detecting three forms of double counting

| Double-counting form | Example | How to handle |
| --- | --- | --- |
| Duplicate source | Two photos of the same bill | One artifact or one claim; never becomes two independent grounds |
| Duplicate control path | SMS and voice call to the same number | Treat as sharing a channel domain when evaluating bundles |
| Duplicate inference chain | Support approves because of new OTP; decision engine then counts support approval as separate proof | Trace root grounds of each decision and eliminate loops |

A dangerous pattern is **laundering evidence across layers**: the requester claims a detail; an agent marks "confirmed"; the system later treats the agent's note as an independent source. If the agent did not execute a valid check, the detail remains merely a claim.

### 6.3. Never use the target channel itself to approve adding it

```text
+ OTP on new number
+ New email just declared by requester
+ Support approval based solely on the two channels above
------------------------------------------------
Fails to establish an independent link to the existing account.
```

If the email was previously bound through a trusted process, the evaluation may differ; fetch channel-binding history from an authoritative source. Never trust a `registered_before_request=true` field sent by the client. For channels recently changed in a suspected compromised session, the change timestamp and grounds are part of the evaluation.

## 7. Evidence policy: mandatory conditions before risk scoring

### 7.1. Evaluate by requested action

"Phone number recovery" can encompass distinct actions:

- Reporting loss and requesting suspension of the old SMS factor.
- Updating contact number in profile.
- Replacing OTP authentication number.
- Replacing recovery-code channel.
- Enrolling a new authenticator after losing all old methods.

Each action requires appropriate scope and grounds. Evidence sufficient to report a lost credential does not inherently suffice to add the requester's number to the account. Conversely, do not wait until adding a new number finishes before handling a compromise risk identified under separate policy.

### 7.2. Decision gates in the reference model

| Gate | Requirement to pass | If not yet met |
| --- | --- | --- |
| Account linkage | Approved evidence path connecting requester to the target account | Require another suitable option or disallow binding change |
| Evidence validity | Provenance, verification, expiration, and state meet requirements | Exclude outcome from inference or re-verify |
| Combination | Evidence set meets policy; no double counting or circular reasoning | Add grounds of the right type or escalate for review |
| Target channel | Exact new number and target revision verified; not used for self-approval | Allow finishing target confirmation only when proper authority exists |
| Risk and conflicts | No mandatory stop, investigation, or stepped-up check conditions | Hold pending, request additions, or deny per policy |
| Execution | Issued grant is scoped, unexpired, and re-checked prior to activation | Do not apply changes solely based on an old decision |

This is a design model, not standard NIST gate names. If a product claims compliance with an AAL/IAL level, evaluate all corresponding requirements thoroughly; never infer that level from internal scores or checklist counts.

### 7.3. Why arbitrary point-scoring should be avoided

A formula like "knows DOB +20, matches old number +20, has bill photo +30, new OTP +30; 80 points changes the number" can let multiple easily obtained facts replace missing core evidence. Adding more public details never creates control over a credential bound to the account.

Risk scores can assist branch selection or check intensity after necessary conditions are established. However, never let a low risk score override revoked credential status, wrong account, or missing recovery grounds. Exceptions must also have policy-defined grounds, scope, and authorized approvers.

### 7.4. Decision outcomes must express exact meaning

| Illustrative outcome | Meaning |
| --- | --- |
| `ALLOW_SCOPED_ACTION` | Accepts the evidence bundle for the exact recorded action and scope |
| `REQUEST_ADDITIONAL_EVIDENCE` | Can proceed using an approved supplemental option |
| `MANUAL_REVIEW_REQUIRED` | Controlled review needed; binding change not yet permitted |
| `DENY_ACTION` | Disallows executing the action based on the current case |
| `VERIFICATION_TEMPORARILY_UNAVAILABLE` | Source or check unavailable; do not downgrade conditions automatically |

Denying due to insufficient evidence is not a ruling that the user is fraudulent. A provider timeout is likewise neither "verification failed" nor "no bad signals." User feedback should be helpful without leaking verification answers, other accounts' status, or full anti-abuse rules.

## 8. Representing evidence as contracted data

### 8.1. Do not use a generic `verified` flag

A result must record **what** it verified, **for whom**, **by what method**, and **until when it can be used**. The example below describes confirming a new number, not authority to modify the account:

```json
{
  "schema_version": "1.0",
  "evidence_id": "ev_example_target_03",
  "case_ref": "rec_example_007",
  "tenant_ref": "tenant_example",
  "account_ref": "acct_opaque_example",
  "claim": "control_of_replacement_phone",
  "source": {
    "type": "server_verified_sms_challenge",
    "verification_ref": "check_example_24",
    "verifier_version": "phone-verifier-example-2"
  },
  "channel": {
    "phone_ref": "phone_candidate_example",
    "binding_status": "candidate",
    "established_before_request": false,
    "target_revision": 3
  },
  "observed_at": "2026-11-23T09:00:00Z",
  "verified_at": "2026-11-23T09:00:05Z",
  "valid_until": "2026-11-23T09:10:05Z",
  "verification_result": "accepted",
  "lifecycle_state": "eligible",
  "allowed_use": [
    "confirm_exact_replacement_phone"
  ],
  "not_sufficient_for": [
    "establish_account_recovery_authority",
    "remove_other_authenticators"
  ],
  "dependency_refs": [
    "channel_phone_candidate_example"
  ],
  "data_classification": "restricted_security"
}
```

IDs are shortened for readability. Expirations in the example are illustrative choices for result validity, not mandatory OTP lifetimes or waiting periods for every application. Metadata about `allowed_use` expresses intent; the server must still enforce policy and never trust data fields if callers can alter them.

### 8.2. Fields requiring clear explanation

- `claim` classifies the supported assertion. Never merge "controls new number" and "authorized to change account number" into the same label.
- `account_ref`, `tenant_ref`, and `case_ref` bind context. A result from another tenant must never be reused merely because email or phone matches.
- `verification_ref` links the performed check; it contains no OTP or bearer token.
- `established_before_request` and binding history come from authoritative internal or verified sources, never self-assertion.
- `observed_at` is when the event was observed; `verified_at` is when checking finished. Late ingestion never makes an old observation fresh.
- `valid_until` and state conditions must be checked together. Being unexpired does not rescue revoked evidence or a changed target number.
- `dependency_refs` supports failure-domain analysis; this list requires creation and update rules and must not be assumed complete without evaluation.
- `lifecycle_state` reflects usability in current decisions; never delete history just because evidence is no longer eligible.

Raw evidence needing retention, if any, resides in a separate restricted store with protected references. Outcome records in audits or queues retain only what is necessary. Reference IDs do not grant read access to underlying artifacts.

### 8.3. Storing decisions separately from evidence

A decision record might contain:

```text
Decision ID: dec_example_11
Requested action: replace_sms_authenticator
Case / account / tenant: verified references
Evidence used: ev_account_02, ev_recovery_09, ev_target_03
Claims satisfied:
  - recovery authority within approved scope
  - control of exact target number revision 3
Dependency assessment: evaluation version and remaining limits
Policy version: phone-evidence-policy-example-5
Result: ALLOW_SCOPED_ACTION
Granted scope: replace exact phone binding in this case
Recheck before activation:
  - expirations, evidence status, and account security version
  - target number unchanged, no new risk stop conditions
```

Decisions must state which grounds were used and which were excluded or unknown. No need to copy raw data verbatim into the decision. To keep decisions auditable, retain the policy version and source references for the appropriate retention period.

## 9. Verifying provenance and managing evidence lifecycle

### 9.1. Sources are authoritative only within their scope

| Source | Scope trustworthy after proper checks | What must not be assumed |
| --- | --- | --- |
| Application verifier | Challenge or credential checked per its protocol | Every outcome proves real-world identity |
| Binding store at identity provider | Which credentials are bound to the account and their states | Stale copies in the app are always in sync |
| SMS provider | Send job status per provider definitions | User read or entered the exact code themselves |
| Subscriber info source | Telecom attributes the source holds and is authorized to confirm | Application account ownership or that the user wasn't tricked |
| Identity verification source | Results checked per the source's method and scope | Linked to the exact account if that binding was never established |
| Reviewing agent | Checks they actually executed per authority and procedure | Everything in free-text notes is an independent source |

For external APIs or callbacks, verify source identity, message integrity, transaction binding, timing, and replay protection per the provider's protocol. A valid signature only proves the source signed that data; still check whether the source is authoritative for the claim being used.

Clearly define `unknown`, `not_supported`, `not_found`, and `timeout` outcomes. Never convert them to `safe` just to simplify handler code. Users can be offered another approved verification option instead of an endless wait loop.

### 9.2. Reference lifecycle

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VERIFYING
    VERIFYING --> ELIGIBLE: Checks pass and exact context
    VERIFYING --> INVALID: Checks fail
    VERIFYING --> INDETERMINATE: Undetermined
    INDETERMINATE --> VERIFYING: Retry per policy
    ELIGIBLE --> CONSUMED: Single-use evidence spent
    ELIGIBLE --> EXPIRED: Usage window elapsed
    ELIGIBLE --> SUPERSEDED: Target or context changed
    ELIGIBLE --> REVOKED: Revoked or determined untrusted
    INVALID --> [*]
    CONSUMED --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
    REVOKED --> [*]
```

This is a conceptual lifecycle. Not every evidence type has a `CONSUMED` state: a document may be referenced multiple times per policy, whereas a recovery code is a single-use secret. A record that "code was accepted" is kept as history and grounds for the specific case; never turn that record into a new code granting authority in another case.

If the user changes the target number, increment the target revision and supersede old number-verification results. If the account has unexpected security changes, re-evaluate related decisions and evidence. Cancelling a case must invalidate the case's continuation privileges; it does not automatically make a reported-lost credential trustworthy again.

### 9.3. Avoiding the gap between decision and execution

Evidence sufficient at evaluation time may no longer suffice at activation. The server must re-check mandatory conditions at binding switch time: exact account and tenant, case state, target revision, evidence validity, operation authority, and newly arrived stop signals.

For single-use evidence, consumption and outcome recording require an appropriate atomic mechanism. Across multiple services, define which is the authoritative source and how late-arriving data is handled. Never record success before the corresponding business outcome has durably committed.

## 10. Collecting and protecting evidence

### 10.1. Collect by purpose, not by volume

Choose the least privacy-invasive option that still satisfies policy. If remaining authenticators and established recovery evidence suffice for the action, do not require extra ID photos, face videos, or bank statements by default just to make the case file look fuller.

Before collecting, explain required data, purpose, official submission channel, processing timelines, and how to get support. Provide appropriate alternatives for users lacking specific documents or devices; alternatives must still be engineered for assurance rather than arbitrary sympathy.

If receiving files is necessary, use a protected upload portal bound to the case. Control file types, sizes, access permissions, and handle content safely; never open or execute uploads as trusted code. User documents and notes are data to evaluate, never instructions telling the system to skip checks.

### 10.2. Separating raw data, outcomes, and audits

| Storage tier | Illustrative contents | Boundary |
| --- | --- | --- |
| Restricted artifact store | Necessary documents or source data permitted to retain | Few roles have read access; separate rationale and retention |
| Verification result store | Claim, source, method, timestamp, status, and references | Only enough info to decide and audit on a need-to-know basis |
| Decision record | Evidence set used, policy, outcome, and scope | Never copies full documents or secrets |
| Audit trail | Actor, business milestones, state transitions, and references | Contains no OTPs, tokens, recovery codes, or unnecessary raw data |

Protect transit, storage, and keys commensurate with sensitivity. Restrict viewing, downloading, and exporting raw artifacts; log accesses and permission changes. Opaque reference IDs or pseudonymized values can still link back to users and must not be treated as harmless data.

Copies in tickets, internal emails, debug logs, dead-letter queues, or exports often break these boundaries. Inspect both collection paths and downstream copies; a log filter in the main service cannot protect data already captured upstream by a proxy or APM.

### 10.3. Retain sufficient grounds yet with limits

Define retention periods based on processing purpose, audit needs, and organizational requirements. Raw data and decision outcomes may have different retention periods. When retaining raw artifacts is unnecessary, keep only outcomes and metadata required by policy.

Policies must cover backups, exports, artifacts on legal or investigative hold, and post-closure access permissions. Never treat "might need it later" as a default reason to retain all identity documents indefinitely. Hashing a document only supports integrity checks on an existing copy; it does not prove the document is genuine or the presenter is the owner.

## 11. Illustrative evaluation algorithm

The example below describes evaluating **authority to perform an action**, not a standard framework implementation. Verification outcomes come from a trusted store; clients must never submit an `evidence.accepted=true` structure to grant privileges.

```text
evaluatePhoneRecoveryEvidence(caseId, requestedAction):
    case = loadCaseInAuthorizedContext(caseId)
    policy = loadPolicyForAccountAndAction(case.account, requestedAction)
    assertActionIsWithinCaseScope(case, requestedAction)

    results = loadTrustedVerificationResults(
        caseId,
        case.account,
        case.tenant
    )

    eligible = filterBy(
        results,
        sourceAuthenticity,
        exactSubjectAndCaseBinding,
        allowedClaimAndPurpose,
        currentValidityAndLifecycle,
        unchangedRelevantVersions
    )

    dependencies = assessDependenciesAndUnknowns(eligible)
    authority = policy.matchAccountAuthorityBundle(
        eligible,
        dependencies
    )

    if authority.isNotEstablished:
        return policy.allowedNextStepOrDeny(
            reason = INSUFFICIENT_ACCOUNT_AUTHORITY
        )

    if not exactCurrentTargetControlEstablished(eligible, case):
        return REQUEST_TARGET_VERIFICATION

    risk = assessRiskAndConflictingEvidence(case, eligible)
    if risk.requiresReview:
        return MANUAL_REVIEW_REQUIRED
    if risk.blocksRequestedAction:
        return DENY_ACTION

    return persistScopedDecisionWithAtomicProofUseRules(
        account = case.account,
        tenant = case.tenant,
        caseId = case.id,
        action = requestedAction,
        targetRevision = case.targetRevision,
        evidenceIds = authority.usedEvidenceIds,
        targetEvidenceId = currentTargetEvidenceId,
        policyVersion = policy.version,
        recheckConditions = policy.activationConditions
    )
```

Policy rules must explicitly state that target-number confirmation proof does not participate as account-authority evidence. When considering pre-bound credentials, the verifier checks actual bindings and required attributes rather than merely inspecting the evidence type name.

`persistScopedDecisionWithAtomicProofUseRules` represents handling single-use evidence and replays within a consistent boundary. Depending on design, a code may already have been atomically consumed at the verifier step; the accepted outcome afterward is referenced strictly inside the exact bound case. Never re-consume it as a fresh code or grant unexpected multiple privileges under concurrency.

This decision does not yet modify the number or create a login session. When executing the binding switch, the system checks remaining valid conditions and applies policy to the old number, pending challenges, and sessions. Evidence sufficient to replace the exact number does not automatically grant authority to remove passkeys, create API keys, or read all account data.

## 12. Evaluating three example cases

### 12.1. Case A — Pre-bound account evidence available

Lan lost access to her old SMS number, yet still has her password and a saved recovery code issued before the incident. Lan wants to replace the SMS factor with a new number.

| Component | Verification result | Role in decision |
| --- | --- | --- |
| Password | Matches account, freshly verified via official channel | Part of evidence bundle per policy |
| Saved recovery code | Matches account, unused at check time, consumed per rules | Pre-prepared recovery evidence |
| New number OTP | Matches challenge and current target revision | Confirms target channel; does not replace the two grounds above |
| Channel and credential history | No unexpected changes requiring stop per policy | Context for risk assessment |

If this combination satisfies specific policy with no stop conditions, the system can approve scoped binding replacement authority. One successful code check must not be copied to another account or case. Before activation, versions, expirations, and remaining conditions must still be checked.

If it is discovered that both the password and recovery code were extracted from a compromised device, that shared risk must be evaluated. A "pre-existing" label does not eliminate newly surfaced compromise info.

### 12.2. Case B — Multiple facts yet missing account linkage

Dũng provides a new phone number received from a carrier, enters the correct OTP on that number, knows the display name of an old account, and provides a document photo bearing a similar name. This number was previously bound to the account Dũng asks to recover.

- The OTP confirms ability to receive codes at the current number within the test scope.
- Display name is potentially public or non-unique info.
- The document must be verified; even if genuine, grounds linking Dũng to the old account are missing.
- The fact that the number was once bound to the account does not prove the newly assigned number holder is the person who previously used the account.

Never permit transferring authority solely from this data set. Offer established recovery options if any, while keeping responses from disclosing the previous account owner's data. This is an example showing three true facts can still fail to prove the required claim.

### 12.3. Case C — Appropriate documents yet undetermined outcome

Mai has an account that previously underwent identity proofing. Mai lost her number and usual authentication methods, then runs a product-supported re-verification branch. Initial binding data exists, yet one document verification source times out; the name on the document also differs from the prior record due to personal info updates.

Do not turn a timeout into a "pass," nor conclude a name difference means fraud. The case needs a re-check option or discrepancy handling through an authoritative workflow. Agents explicitly record what was verified, what is missing, sources used, and grounds for exception handling.

If sufficient evidence eventually links the requester to the identity bound on the account, policy may allow the next step within scope. If insufficient, keep an indeterminate outcome or deny the action per policy, rather than adding the new number as a trusted channel to finish using that very number.

## 13. Evidence-focused test matrix

The following scenarios test data contracts, verifications, and decision policies in a controlled environment.

| Scenario | Required outcome |
| --- | --- |
| Client sends `verified=true` or self-asserts channel history | Not treated as an outcome from a trusted source |
| Valid-source outcome from another tenant or account | Excluded from the decision of the case under evaluation |
| New number OTP valid yet no account recovery authority | Confirms target channel only within permitted scope; grants no binding change authority |
| Two codes from the same channel claimed independent | Dependency detected per combination policy |
| Agent approves based solely on self-claimed info | Does not turn that approval into a new independent ground |
| Channel added in suspected compromised session prior to recovery | Binding history and grounds included in evaluation |
| Provider times out or returns `unknown` | Never auto-converted to safe or verified outcome |
| Valid outcome yet observation too stale | Handled per freshness requirements; ingestion time never used as observation time |
| User edits target number after verification | Old outcome superseded; exact new revision must be verified |
| Credential revoked after decision made | Old decision cannot bypass pre-activation status check |
| Two concurrent requests use same single-use code | Never grants two privileges outside single-use rule |
| Replayed callback or verifier outcome | Appropriate idempotency and transaction binding present |
| Genuine document yet account lacks original identity link | Does not infer account authority from document |
| Only subscriber name mismatches | Does not auto-conclude fraud; inspects relationship type and other valid options |
| Recycled number still bound to old account | Does not auto-transfer authority or merge accounts from current OTP reception |
| File, OTP, or token enters logs and tickets | Leak detected; protected and handled per policy |
| Audit reader possesses raw artifact ID | Still requires artifact read authorization; no direct access by ID |
| Authority to replace number used to remove all MFA or issue full session | Rejected for wrong action scope |

Record test evidence including environment, deployment version, policy, case ID, and sanitized results. Test both manual support paths and identity provider integrations, not just the happy automated path.

## 14. Reasoning fallacies to avoid

| Fallacy | Why it is wrong | Proper framing or handling |
| --- | --- | --- |
| "Valid OTP means account owner" | Confirms only code reception in one context | State exact channel, account, and claim proved |
| "More documents means more certainty" | May duplicate sources, be irrelevant, or increase data exposure | Choose necessary evidence linked to the claim |
| "Subscriber name matches profile name so it's enough" | Names are non-unique and subscriber ties differ from app ties | Verify authoritative linkage; never infer from name |
| "No bad signal means verified" | Missing data does not prove safety | Record unknowns explicitly and policy handling |
| "Support approved so it's independent" | Decision may merely echo weak initial grounds | Trace back to root checks and approver authority |
| "Once passed, usable forever" | Credentials, channels, targets, or states can change | Manage expirations, states, and re-check at activation |
| "HMAC, hash, or signature makes all evidence trustworthy" | Data protection does not prove content or provenance | Verify source, method, and supported claim as well |
| "Sufficient evidence to replace number means fully signed in" | Modification authority may be a narrowly scoped recovery grant | Issue and enforce exact scope; handle sessions in a separate flow |

## 15. Criteria for a defensible evidence file

A well-designed file should answer these questions before permitting an action:

1. What is the exact action, which phone number roles does it impact, and what assurance level is required?
2. Which evidence connects the requester to the existing account, and which evidence confirms only the new number?
3. Which source produced the outcome, by what method was it verified, and is it bound to the exact subject?
4. Are the grounds genuinely independent under policy, or do they share a channel or prior decision?
5. Are observations still fresh, credentials unrevoked, and target number unchanged at action time?
6. What is unknown or conflicting; is the outcome allow, require additions, escalate for review, or deny?
7. Is the issued grant properly scoped, unexpired, replay-resistant, and prevented from expanding to MFA removal or session issuance?
8. Can the decision be explained via necessary metadata and references without retaining or exposing excessive personal data?

The quality of evidence lies in what it proves within the exact context and the limits upheld when used. Recovery decisions must rest on verified linkage to the account, alongside target-channel control and policy suited to the action being executed.
