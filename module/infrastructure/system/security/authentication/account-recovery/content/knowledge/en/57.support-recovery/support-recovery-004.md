# Support evidence checklist

## 1. What does an evidence checklist decide?

When handling an account recovery request, support staff may receive ID photos, emails, screenshots, descriptions of lost devices, or verification results from systems. If one merely counts received documents, multiple weak pieces of information can be mistaken for sufficient proof of account ownership.

A support evidence checklist is a list of conditions that must be cross-checked against the evidence for a support case. Each item must state clearly what must be proved, which sources are acceptable, who checks it, and within what scope the result remains valid.

The checklist has three jobs:

- Help handlers avoid missing mandatory process conditions.
- Separate claims, received documents, and verified results.
- Produce a decision record that can be handed off and reconciled.

A completed checklist does not by itself grant recovery authority. Approval and execution must still check permissions, request status, and current account conditions.

[OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) notes that support for regaining access when MFA is lost must avoid creating an MFA bypass path for attackers. The evidence list must serve that condition rather than becoming a box-ticking formality.

## 2. Selecting policy before selecting evidence

There is no single set of "any three documents" suitable for every account and every recovery type.

Before collecting, determine:

| Context | Question to answer |
| --- | --- |
| Account scope | Which exact service, tenant, and account? |
| Requested action | Password reset, MFA change, passkey binding, or recovery info change? |
| Access status | Which methods can still authenticate under policy? |
| Identity foundation | Does the account have an established identity proofing record? |
| Current risk | Is there suspected takeover or compromised methods? |
| Permitted process | Which evidence combinations and exception paths are approved? |
| Applicable version | Which policy and checklist version is being used? |

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery-methods) distinguishes recovery methods and states differing requirements based on identity foundation and assurance level. Application-specific methods must rely on documented risk analysis. Support staff should not replace mandatory combinations with easier-to-collect data on their own.

The checklist in this article is an illustrative design model. It does not substitute for mandatory NIST evidence combinations or a specific product's own policy.

If the action changes from password reset to MFA replacement or changing the recovery address as well, re-evaluate scope. Do not assume results sufficient for the first action are also sufficient for the new action.

## 3. Classifying evidence and the limits of each type

| Information or evidence type | What it can help prove | Limits to check |
| --- | --- | --- |
| Recovery code presented via verifier | Satisfies system-defined recovery condition | Correct account, purpose, request, expiration, and single-use rule |
| Authentication result using a usable method | Control of a bound credential via auth mechanism | Method still valid and assurance level sufficient for action |
| Control of a registered channel | Ability to receive info at a permitted channel | Channel may be compromised, recently changed, or insufficient alone |
| Pre-established recovery contact | Satisfies backup contact process | Do not turn a newly declared acquaintance into a trusted contact |
| Identity proofing or reproofing result | Verification under applied identity workflow | Must bind properly to established identity and account |
| Transaction or behavioral history | Supports cross-checking and risk assessment | May be known, stolen, or insufficient as decisive proof |
| Screenshots or email contents | Helps understand timeline or locate record | Does not by itself prove authenticity or account ownership |
| Declared name, date of birth, address | Helps search or cross-check | May be public or previously leaked data |

Do not treat a screenshot saying "verified" as an authoritative verification result. Results must come from a system, source, or reviewer permitted by the process.

A new email address can be confirmed for case communication. That does not by itself prove account ownership or authority to receive recovery codes for the account.

Nor should evidence count be the sole measure. Three screenshots from the same email do not create three independent sources.

## 4. Evaluating evidence quality across multiple dimensions

A piece of evidence that looks appropriate may still be unusable for the current decision.

### Source and authenticity

Where did the evidence come from, who issued it, who collected it, and how is it confirmed not to have been altered or forged? A file uploaded by the requester and a check result from a trusted system are two different sources.

### Binding to account and action

The result must relate to the right account, tenant, request, and purpose. Confirming a contact email must not be relabeled as confirming authority to change MFA.

### Timing and validity

Know when the evidence was checked, whether it has expired or been revoked, and what conditions render the result no longer suitable.

### Independence and compromised sources

Two pieces of evidence depending on the same mailbox can both be affected if that mailbox is compromised. Do not treat having two different file formats as meeting independence requirements.

### Contradictions and scope of conclusion

If evidence only proves control of a communication channel, record that exact conclusion. If conflicting information exists, evaluate or escalate it rather than ignoring it because other boxes are checked.

For identity documents, [NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a/proofing/) distinguishes resolution, validation, and verification: resolving the claimed identity, checking evidence authenticity, and confirming the presenter is the person bound to the evidence. Receiving an ID photo does not mean all three tasks are done.

## 5. Working checklist template

The table below is a question template for a case, not a check result for a specific user.

| Item | What to verify | Source or result to store |
| --- | --- | --- |
| C1. Policy | Correct recovery type and policy version? | Policy reference, version, requested action |
| C2. Subject | Correct account, tenant, and request? | Server-matched references |
| C3. Applicability | Is the evidence of a type permitted for this case? | Policy requirement served by the evidence |
| C4. Source | Is there an authoritative checking source? | Verifier reference or checker principal |
| C5. Content validation | Has validity or authenticity been evaluated per process? | Check result and controlled reason |
| C6. Claimant binding | How does the result link to the current requester? | Interaction, verification transaction, or binding mechanism |
| C7. Validity | Within validity window and not invalidated per policy? | Check timestamp, expiration, or invalidation conditions |
| C8. Single-use | Are consumption or anti-replay rules satisfied? | State reference and verifier result |
| C9. Combination | Are required combinations and independence satisfied? | Per-requirement results, not just total document count |
| C10. Contradictions | Any signs of takeover or inconsistent results? | Assessment and appropriate handling path |
| C11. Handler authority | Do reviewer and approver hold proper permissions? | Principal, assignment record, approval if needed |
| C12. Trail | Can who checked what, when, and on what basis be reconstructed? | Evidence reference, audit event, and safe remarks |

One piece of evidence does not necessarily satisfy every item. For example, a credential auth result does not undergo the same validation as an ID document. The checklist must define applicability conditions per evidence type rather than forcing mechanical ticking.

"N/A" is valid only when policy specifies that the item does not apply, accompanied by a reason. Do not use N/A in place of "not yet checked" or "customer could not provide".

## 6. Collecting and checking through designed channels

Staff should ask users to perform verification steps via the official interface where the verifier can check bindings and state. Do not collect recovery codes or OTPs in ticket notes for someone else to check later.

The support case usually only needs to keep:

- Evidence type and the policy requirement it serves.
- Reference to the transaction or protected evidence store.
- Result, scope, and check timestamp.
- Principal or component that performed the check.
- Conditions that invalidate the result.

Do not copy passwords, OTPs, backup codes, tokens, MFA seeds, or private keys into the checklist. Do not put raw ID photos into operational logs merely for handoff convenience.

If the process requires identity documents, use an appropriate collection and storage location with defined access permissions and retention periods. Someone permitted to view checklist status does not implicitly have permission to download all evidence.

If a user sends secrets via an inappropriate channel on their own, apply the defined handling procedure. Do not continue forwarding secrets to multiple staff or treat that as a reason to skip official checks.

Do not collect extra data just "in case". Each field needs a purpose tied to an actual requirement.

## 7. Recording per-item status clearly

A single "received" column easily confuses received with verified.

| Illustrative status | Meaning |
| --- | --- |
| MISSING | Required information or evidence not yet provided |
| RECEIVED | Received, but no check result yet |
| PENDING | Awaiting check or authoritative result |
| ACCEPTED_FOR_REQUIREMENT | Satisfies a specific requirement within the recorded scope |
| REJECTED | Does not satisfy the evaluated requirement |
| STALE | Result is no longer fresh or valid |
| OUT_OF_SCOPE | Evidence does not serve the current action or subject |
| CONFLICT | Contradiction exists requiring assessment before decision |
| NOT_APPLICABLE | Does not apply under defined policy |

One item marked `ACCEPTED_FOR_REQUIREMENT` does not mean the whole case is approved. It is valid only for the stated requirement.

Example internal item structure:

```json
{
  "checkRef": "check_example_17",
  "caseRef": "case_example_84",
  "recoveryRequestRef": "rr_example_52",
  "policyRef": "support-mfa-recovery",
  "policyVersion": "3-example",
  "requirementRef": "RECOVERY_EVIDENCE_A",
  "evidenceRef": "evidence_example_91",
  "evidenceKind": "RECOVERY_VERIFICATION_RESULT",
  "status": "ACCEPTED_FOR_REQUIREMENT",
  "checkedAt": "2026-11-24T12:00:00Z",
  "checkedBy": {
    "kind": "SERVICE",
    "principalRef": "svc_recovery_verifier"
  },
  "subjectRef": "acct_example_24",
  "allowedAction": "REPLACE_MFA",
  "verificationTransactionRef": "verify_example_38",
  "invalidatedBy": [
    "REQUEST_CLOSED",
    "RELEVANT_SECURITY_STATE_CHANGED",
    "POLICY_VALIDITY_WINDOW_EXCEEDED"
  ]
}
```

Values are illustrative only; no secrets or raw identity documents are present. References must point to authoritative, access-controlled data, not strings self-declared by the requester.

Free-form remarks should explain necessary reasons in a controlled way. Do not write content like "saw code 123456" or copy full document details.

## 8. Single-use rules and verified results

A recovery code may be consumed immediately upon successful presentation, before an agent finishes reviewing the case. In that case, the checklist must reference the bound and properly recorded check result, without asking the user to re-present the consumed code.

Distinguish between:

- The source code being presented for the first time.
- The verification result recorded for the exact request and purpose.
- The bounded recovery authority created after eligibility is met.
- Using that authority to execute a specific change.

Evidence properly consumed in a verification step does not become "invalid" simply because it cannot be presented again. Conversely, an old result must not be reused to grant new authority outside the original scope.

The checklist must obtain status from the authoritative handler, not from a screenshot showing the code was "unused". If multiple requests race, single-use enforcement must be protected at an appropriate shared source.

Do not make a consumed code valid again just because an agent needs to finish the case or a subsequent step failed. Retry and reconciliation must uphold the single-use contract.

## 9. Deciding by requirements, not arbitrary point totals

An illustrative decision flow:

```text
Identify policy and requested action
  -> find applicable permitted evidence
  -> check each mandatory condition
  -> check combinations and dependencies
  -> handle contradictions, suspected takeover, and expired results
  -> request additions or escalate authority if needed
  -> transition to eligible decision only when all mandatory gates pass
```

Do not use "passed 8/12 items" to compensate for a missing mandatory condition. A risk score can be a policy input, but does not by itself replace evidence required by the process.

Someone may have extensive accurate historical information yet lack the permitted combination to replace MFA. Conversely, a case with few documents but the right kind of verification result can satisfy policy. Decisions must follow the meaning of the evidence.

If fraud indicators appear, do not automatically conclude the requester is an attacker because of a single mismatch. There may be a name change, data error, or accessibility need. Route to an evaluation path or permitted exception without lowering assurance levels.

Two-person approval, if policy requires it, is an accountability control. Two people looking at the same weak evidence does not make it stronger or more independent.

## 10. Re-checking at approval and execution points

A case can span multiple days. A result eligible during initial review may no longer be appropriate when the operation actually runs.

Changes that may require re-evaluation include:

- Request was closed, expired, or revoked.
- Action scope or target account changed.
- Related credential was revoked or identified as exposed.
- Recovery address was recently changed.
- Another recovery altered the account's security state.
- Staff permissions or approval validity no longer satisfy policy.
- Policy version changed and transition rules require re-evaluation.

Do not assume every policy update invalidates all cases; the organization needs clear versioning and transition rules. But also do not assume a case gets to use an old policy indefinitely.

At execution time, the server must re-check mandatory current conditions. A checklist screenshot or an "approved" status sent by the UI does not replace that check.

If granting recovery authority occurs after review, the authority must have its own scope and validity period. It should not become a full sign-in link just because the checklist is complete.

## 11. Handoff, data protection, and reconcilability

A handoff should tell the next recipient:

| Content | What to keep clear |
| --- | --- |
| Decision under review | Action, account, tenant, and request |
| Applicable policy | Version and selected recovery path |
| Checked evidence | Reference, source, timestamp, and specific result |
| Limitations | What is unproven, expired results, or contradictions |
| Accountability | Who checked, who approved if applicable, who has execution authority |
| Next step | Supplement, review exception, deny, or mark eligible |

Do not use the phrase "customer verified" if the case only confirmed they received mail at a new contact address. Do not let an agent transfer turn a `PENDING` result into `ACCEPTED` without a new check.

Logs must separate requester, reviewing agent, and target account. Modifying a result must include source, reason, and audit trail; never silently alter history to legitimize an action already taken.

Permission to view the checklist, permission to read raw evidence, and permission to execute recovery should be separated. Monitor sensitive access and manage exports or copies according to purpose.

Set retention periods for each data category. When only results and references need to be kept, do not retain full documents or conversations forever by default.

## 12. Illustrative scenarios

### Multiple screenshots from a single source

The requester sends an inbox screenshot, a notification screenshot, and a PDF downloaded from the same mailbox. The checklist records that they share the same control source. Do not automatically count them as three independent pieces of evidence when the mailbox itself is suspected of compromise.

### Valid document not yet bound to the account

A document may pass authenticity checks, yet the case still fails to prove the presenter is associated with the account needing recovery. Do not turn a validation result into authority to replace MFA.

### Recovery code already verified in a prior step

The agent views the result from the verifier, matching the request and scope. Do not ask to resend the code in chat, do not restore the consumed code, and do not reuse that result for a new request.

### Case eligible but account state just changed

Before execution, the system detects a relevant security change. The checklist and decision are re-evaluated under policy; do not push through completion just because an agent checked all boxes yesterday.

### User cannot provide standard document types

The agent routes to a support workflow or exception permitted by the organization, recording missing evidence and required authority. Do not substitute easily guessable questions or a verbal confirmation on one's own.

A support evidence checklist is valuable when each result accurately reflects the satisfied requirement, checking source, and validity scope. That enables consistent handling and clear handoffs without turning document counts or agent checkmarks into account takeover authority.