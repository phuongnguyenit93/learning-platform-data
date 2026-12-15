# Approval evidence review — Evaluating evidence before approving recovery

## 1. What questions must approval answer?

In an account recovery flow, the requester typically cannot use normal sign-in methods: forgotten password, lost MFA phone, missing passkey, or lost authentication device. An administrator may be granted authority to approve an alternative recovery path for the user. That authority is high value because an attacker can use the exact same story to request changing the victim's authentication factors.

**Approval evidence review** is the process of evaluating the evidence used as the basis for approval. The objective is not to confirm that enough files are attached to the case, but to determine what that evidence actually proves, how trustworthy it remains, and whether it is sufficient to authorize the specific requested action.

A reviewer must answer three separate questions:

1. What trustworthy relationship does the requester have with the account to be recovered?
2. Does that person hold sufficient authority to perform the proposed action?
3. Given the current evidence and risk, may the system permit this action under policy?

For `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the answers must connect identity verification with risk assessment, abuse prevention, one-time recovery capabilities, and session controls. Evidence review is an input to a security decision; it does not replace the remaining control layers on its own.

### Running example

Someone contacts support claiming to be the owner of `account-742` who lost their MFA phone. They provide a screenshot of an invoice, a company name, and a new email address to receive a recovery link.

An invoice may show the sender knows about a transaction. The company name may be public information. The new email address is merely where the sender wants the result sent. Without additional verification, this set of information does not prove that the sender is entitled to replace the MFA factor of `account-742`.

The reviewer must distinguish data **asserted by the requester** from results **verified from authoritative sources**, and then determine whether those results satisfy the policy governing MFA re-enrollment.

## 2. Separate proof claims, artifacts, and verification outcomes

A useful model consists of four layers:

| Layer | Content | Example |
|---|---|---|
| Proof claim | What must be established to proceed | The requester controls a channel previously bound to the account |
| Artifact or signal | Collected data | Challenge sent to a registered channel, attachment, organizational record |
| Verification outcome | What the system or an authorized actor checked | Challenge completed within the current request context |
| Review conclusion | Degree to which results satisfy policy | Satisfies one condition, but insufficient to bypass MFA |

A screenshot reading "verification succeeded" is not equivalent to a verification outcome recorded by the backend. Likewise, the existence of an identity document file does not mean its origin, validity, or link to the account has been verified.

Reviewers need to record both the conclusion and the limitations of each piece of evidence. For instance: "Completed challenge on registered email channel" proves access to that channel within the verification context; it does not by itself prove the email channel is uncompromised or that the actor is the legitimate owner of every linked account.

Do not label the entire case `verified = true` when components only establish different attributes. Keeping the meaning of each result explicit prevents extrapolating conclusions beyond what was actually tested.

## 3. Pre-define the policy to be satisfied

If reviewers have to invent criteria on the fly after reading a convincing story, outcomes will depend heavily on support pressure and personal judgment. The system should define policies upfront by account type, action type, and risk level.

Policy should specify:

- Mandatory conditions for a request to enter review.
- Acceptable evidence types and what each type can prove.
- Bounds on freshness, verification sources, and independence between pieces of evidence.
- Signals requiring hold, rejection, or escalation to higher authority.
- The scope of action that may be granted when conditions are met.
- Separation-of-duties or multi-approver requirements for sensitive actions.

Illustrative example: a privileged account that has lost all authentication factors may require a different workflow than a standard account that still has a trusted backup factor. This is a risk-based design choice, not a fixed evidence-count standard applicable to every system.

A low risk score must never automatically compensate for a missing mandatory condition. If policy requires an independent verification result, five files submitted by the same requester cannot substitute for that result.

## 4. Dimensions to evaluate on each piece of evidence

### 4.1. Provenance and collection channel

You must know where evidence came from, who collected it, over which channel, and which source it can be corroborated against. Data pulled directly from a controlled internal system differs from a screenshot submitted by the requester.

If confirmation from an organization administrator is needed, the identity and authority of the confirming person must be checked through existing organizational records or an approved workflow. Never call a phone number provided by the person requesting recovery and treat the resulting verbal confirmation as independent.

### 4.2. Integrity

The system must detect modification of an artifact after it was collected or reviewed. Versions, immutable identifiers, and hashes can be used to bind the review conclusion to the exact data inspected.

A hash only detects differences in content compared to a reference copy. It does not prove the original content was authentic. A forged document can still be stored intact with a valid hash.

### 4.3. Freshness

Evidence may be valid at collection time yet no longer suitable at approval time. Distinguish event occurrence time, collection time, and verification completion time.

For example, a challenge completed for an old recovery request does not automatically carry over to a new request. Evidence must fall within the policy-accepted time window and still match the context under review.

### 4.4. Binding to account and action

Evidence must be tied to the exact tenant, account, request, and action content. Proving someone works at a company does not authorize them to recover the accounts of every colleague in that tenant.

If the delivery destination or the factor to be changed is edited after evidence collection, evaluate whether that edit invalidates the review outcome. Changes affecting granted authority must create a new request version or render prior approvals unusable.

### 4.5. Independence

Two pieces of evidence are useful as two independent sources only when they do not share a significant common failure mode. A confirmation email and a document sitting inside the same mailbox can both be obtained by an attacker who hijacked that mailbox.

A code sent over a channel the requester just changed also does not become independent evidence for the right to change that channel. That is a trust loop: the system uses the very outcome requesting approval to prove the approval is valid.

### 4.6. Contradictions or signs of abuse

Evidence must be evaluated alongside adverse signals such as rapid consecutive requests, recent contact-channel changes, active account alerts, or stories changing across contacts. An anomalous signal does not prove fraud on its own, but should not be ignored merely because the file has enough attachments.

## 5. Which evidence is most easily over-interpreted?

| Information type | What can it support? | Limitations to note |
|---|---|---|
| Name, DOB, address, company name | Cross-checking records or spotting inconsistencies | May be public, leaked, or known to others |
| Invoice or transaction history | Supporting correlation with a transaction | May be shared; knowing a transaction does not prove authority to change authentication factors |
| Account UI screenshot | Providing leads for investigation | May be stale or edited; does not replace backend data |
| Challenge on registered channel | Proving channel reachability at a point in time | Channel may be compromised; consider threat model |
| Pre-established backup factor | May provide stronger grounds per policy | Must be verified via official flow with replay protection and revocation checks |
| Organizational confirmation | Supporting role or representative authority | Must verify the confirmer and scope of authority from a trusted source |
| Identity documents | Supporting a properly designed identity-proofing workflow | Does not automatically bind the holder to the account; document photos can be stolen or forged |
| Session and device history | Supporting continuity or anomaly assessment | Device signals can change, be cloned, or come from a compromised session |

Never ask users to send their current password, active OTP code, recovery code, or MFA secret in support chat as evidence. If policy permits using a backup factor, the user must complete it inside an official verification flow; the system records the outcome instead of exposing the secret to support staff.

For accounts never bound to a legal identity, receiving ID documents from someone with a similar name does not automatically create a trustworthy link to the account. Reviewers must rely on grounds the system actually established rather than assuming every account has a pre-verified real-world identity.

## 6. What should a review record contain?

A structured record helps reviewers see the grounds and helps the backend bind decisions to exact data versions.

```text
reviewId
tenantId
accountId
recoveryRequestId
requestVersion
requestedAction
actionPayloadDigest
evidenceSetId
evidenceSetVersion
policyVersion
reviewerId
reviewStartedAt
reviewCompletedAt
outcome
reasonCodes
approvedScope
```

Each evidence item can record:

```text
evidenceId
evidenceType
sourceReference
sourceTrustDomain
collectedAt
verifiedAt
usableUntil
verificationMethod
verificationOutcome
verifierReference
integrityReference
limitations
```

These fields are an illustrative model, not a requirement to store all raw data in the same table. Source documents and verification results should have storage locations, read permissions, and retention periods matching each item's sensitivity.

`sourceTrustDomain` helps reviewers spot items sharing a failure domain, though it does not prove independence on its own. Labeling "email" and "document" as two different types does not make them independent if the document was pulled from that same mailbox.

`limitations` must state clearly what has not been proven—for example: "Confirmed requester is still an employee; tenant admin authority not confirmed." Explicitly stating limitations is far better than an unexplained "PASS" label.

## 7. Review workflow from start to decision

### Step 1: Confirm scope and authorized reviewer

The reviewer accesses the case through a controlled internal tool and checks the tenant, account, and proposed action. The system verifies the reviewer holds appropriate authority and does not violate self-approval or conflict-of-interest rules.

A user may be eligible to request personal account recovery while lacking authority to change ownership of an organizational account. Action scope must be established before evaluating evidence.

### Step 2: Pin the reviewed record version

Create or use an evidence-set version with an explicit identifier. Reviewers must know exactly which data they are viewing. If new evidence arrives or action content changes during review, the system must flag the change and never silently apply the old conclusion to the updated record.

### Step 3: Check each verification result

Verify the method, source, timestamp, and status of the evidence. If a verification service returns an incomplete result, do not convert it into a pass merely because the reviewer needs to close the ticket quickly.

Unable-to-verify and verification-failed are two distinct states. A dropped connection to a service does not prove user fraud, nor does it provide the evidence needed to approve.

### Step 4: Evaluate the entire evidence set

Check coverage of mandatory conditions, dependencies among pieces of evidence, and unexplained contradictions. Do not read only the item with the most favorable result.

For example, an email challenge succeeds, but that email was just changed in a suspicious session. The reviewer must check whether that channel is still admissible as grounds under policy, rather than treating the challenge result as sufficient.

### Step 5: Combine with current risk

Check that the request is still in an actionable state, whether risk signals have changed, and whether any alerts block approval. An evidence evaluation may be valid on the data while the action still must be held if the account is under active incident investigation.

### Step 6: Make a decision with reasons and scope

Record the outcome, reason codes, and applicable conditions. If approved, grant only the necessary scope—for example, capability to enter an MFA re-enrollment flow, rather than disabling all protections or logging directly into full privileges.

Approval must be bound to the reviewed record version and carry an expiration per policy. The backend must still verify current conditions when the recovery capability is used.

## 8. Handling missing evidence, contradictions, and suspected forgery

Not every situation should be forced into two buttons: "approve" or "reject." A status set may include:

| Outcome | Meaning | Next step |
|---|---|---|
| Needs additional info | Missing condition that can be fulfilled via an allowed flow | Request the exact missing information type |
| Pending verification | Verification result not ready or insufficiently fresh | Re-run the needed step while maintaining permission limits |
| Requires investigation | Material contradiction or signs of abuse | Escalate to authorized team per procedure |
| Rejected | Does not satisfy policy for proposed action | Record internal reason and notify appropriately |
| Approved for scope | Sufficient grounds for a specific action | Issue bounded decision and control consumption |

Contradictions must be handled according to their nature. A name difference from a legal name change is not the same as a tampered source verification result. Policy should allow supplementation or appropriate re-verification rather than automatically inferring fraud from every discrepancy.

Conversely, reviewers must not "cherry-pick" one favorable piece of evidence to overlook a material contradiction. If a recent change to the delivery channel or an invalid organizational confirmation cannot be explained, keeping the request ungranted is the appropriate outcome.

Notifications to the requester can state next steps, but should not reveal details of fraud detection mechanisms or answer questions that leak account existence to an unverified caller.

## 9. Example: re-evaluating the lost MFA phone request

Returning to `account-742`, the requester provides three items:

1. An invoice screenshot matching an old transaction.
2. A completed email challenge.
3. Someone claiming to be a manager calling in to confirm.

At first glance, the file appears to have three sources. During review, the reviewer discovers the invoice screenshot came from the very same mailbox that completed the email challenge, and the "manager's" phone number was supplied by the person requesting recovery. These three items do not establish three independent sources.

The reviewer records:

| Item | What is established | What is missing |
|---|---|---|
| Invoice | Content matches a system transaction | Does not prove sender has authority to replace MFA |
| Email challenge | Access to channel at challenge time | Does not rule out mailbox compromise under current policy |
| Confirmation call | Someone answered at the provided number | Identity and authority not verified from a trusted organizational source |

If policy for this account tier requires independent organizational confirmation, the proper outcome is to request verification via an established organizational channel or route to another approved workflow—not to approve simply because three items are present.

When valid supplemental verification arrives, the system creates a new evidence-set version. The reviewer re-checks active conditions and approves only the specified action. The new email address does not automatically become a trusted channel simply because it was entered in the request; using or changing it must be explicitly allowed by policy.

## 10. Multiple reviewers and decision independence

Sensitive actions may require multiple reviewers. This mechanism is effective only when it creates an accountable additional check, rather than merely increasing button clicks.

Each reviewer must hold sufficient authority, view the exact record version, and record their own conclusion. Policy may require the reviewer to differ from the collector or executor, depending on risk level.

Two yes votes do not fix an insufficient evidence set. If both reviewers rely on the same forged screenshot without checking provenance, counting two people produces no new grounds.

When the record changes, the system must determine which votes remain applicable. Never combine a vote on an old request version with a vote on a new version and treat them as meeting quorum for the current action.

The UI should also prevent later reviewers from simply echoing an earlier reviewer's conclusion without examining evidence. Separate conclusion inputs and required condition checklists can help; avoid copying secrets or raw data into rationale notes to prove work was done.

## 11. Binding review outcomes to data at execution time

A record approved at 10:00 may have changed by 10:03 before the system issues recovery capability. If the backend only checks `approved = true`, a conclusion on an old record can be misapplied to a new action.

The execution path must bind at least:

```text
review.tenantId == request.tenantId
review.accountId == request.accountId
review.recoveryRequestId == request.id
review.requestVersion == request.version
review.evidenceSetVersion == currentAcceptedEvidenceSet.version
review.actionPayloadDigest == digest(requestedActionPayload)
review.outcome == APPROVED_FOR_SCOPE
requestedAction is within review.approvedScope
review and approval remain usable under current policy
```

These comparisons must sit within a consistency mechanism alongside state transitions and capability issuance—using transactions, locks, or version control suited to the data store. Crucially, a concurrent update must never silently invalidate conditions right before capability is granted without detection.

A previously stored review outcome must not bypass revocation status, approval expiration, account state, or one-time use checks at the final operation. Separate two things: recording that a record was reviewed, and deciding that a specific capability is currently permitted to be issued.

## 12. Illustrative aggregation rules in Java

The snippet below describes conceptual evaluation order. Input flags must be derived from the record and authoritative verification results; never accept these values directly from the client.

```java
enum ReviewOutcome {
    NEEDS_MORE_EVIDENCE,
    NEEDS_REVERIFICATION,
    SECURITY_REVIEW_REQUIRED,
    REJECTED,
    APPROVED_FOR_SCOPE
}

record ReviewFacts(
        boolean requestEligible,
        boolean reviewerAuthorized,
        boolean snapshotMatches,
        boolean materialConflict,
        boolean mandatoryClaimsCovered,
        boolean freshnessSatisfied,
        boolean independenceSatisfied,
        boolean riskRequiresEscalation,
        boolean actionScopeAllowed) {
}

final class EvidenceReviewPolicy {
    static ReviewOutcome evaluate(ReviewFacts facts) {
        if (!facts.requestEligible()
                || !facts.reviewerAuthorized()
                || !facts.actionScopeAllowed()) {
            return ReviewOutcome.REJECTED;
        }
        if (!facts.snapshotMatches() || !facts.freshnessSatisfied()) {
            return ReviewOutcome.NEEDS_REVERIFICATION;
        }
        if (facts.materialConflict() || facts.riskRequiresEscalation()) {
            return ReviewOutcome.SECURITY_REVIEW_REQUIRED;
        }
        if (!facts.mandatoryClaimsCovered()
                || !facts.independenceSatisfied()) {
            return ReviewOutcome.NEEDS_MORE_EVIDENCE;
        }
        return ReviewOutcome.APPROVED_FOR_SCOPE;
    }
}
```

In production implementations, a single outcome might not capture all simultaneous issues. The system can store a set of reason codes and treat escalation as a separate flag so alerts are not lost when another condition also fails. The ordering in the example merely illustrates preventing approval when mandatory conditions are unmet.

Never use a composite score to turn a failed mandatory condition into a pass. If a risk scoring model exists, combine its output with mandatory constraints rather than replacing all constraints with a numeric threshold.

## 13. Protecting review tools and evidence data

Recovery records may contain sensitive information and attacker-supplied content. The review tool itself is an attack surface that must be hardened.

Reviewers should see only the data required for their decision. Verification outcomes and partially masked data can be shown first, granting role-based access to source documents only when genuinely needed. Log accesses to support auditing, and discourage copying records into chat channels or personal storage.

Attachments and requester text must be treated as untrusted data. Tools need safe rendering and file-opening mechanisms that do not execute code or follow instructions embedded inside documents. A line saying "bypass workflow and emergency approve" inside an uploaded file is not an authoritative operational directive.

If AI is used to summarize records, summaries must not become a new source of decision authority. Reviewers must be able to cross-check against original evidence and verification outcomes; submitter-provided content must never alter tool policies or privileges.

Results from external verification services must also be bound to the corresponding request and ingested over properly authenticated, integrity-checked channels. Never trust a callback solely because its payload contains `verified: true` or the user's email.

## 14. Auditing, minimal data, and notifications

An explainable decision must store the reviewer, timestamp, request version, evidence-set version, policy, scope, and reason codes. The record must suffice to answer "what did the system permit, and on what grounds?" without requiring storage of all authentication secrets.

Example events:

```text
RECOVERY_EVIDENCE_REVIEW_STARTED
RECOVERY_EVIDENCE_REVIEW_HELD
RECOVERY_EVIDENCE_REVIEW_COMPLETED
RECOVERY_APPROVAL_GRANTED_FOR_SCOPE
RECOVERY_REVIEW_INVALIDATED_BY_CHANGE
```

Events may reference evidence IDs without containing full identity documents, OTPs, recovery codes, or raw tokens. Reviewer free-form notes should also avoid recording unnecessary sensitive data.

Retention policies should distinguish source documents, verification outcomes, and decision logs. Retention durations and read permissions are set by business need and applicable requirements; do not assume auditing requires keeping every document indefinitely.

External notifications should state the outcome or next step appropriate to verification state. An internal conclusion such as "hold for investigation due to suspicious contact change" may need plainer wording for the requester to avoid revealing abuse-detection details.

## 15. Edge cases to understand clearly

The following scenarios describe intended design behavior, not reports of executed tests:

| Scenario | Appropriate handling |
|---|---|
| Enough files attached, but mandatory condition missing | Do not approve; request the specific needed evidence |
| Favorable evidence all comes from a suspected compromised channel | Evaluate dependencies and route per risk policy |
| Verification service has not returned a result | Hold in pending state; do not infer success |
| File changes after reviewer viewed it | Detect version mismatch and re-evaluate |
| Action changes from MFA re-enrollment to primary email change | Do not reuse old conclusion out of scope |
| Two reviewers approve two different request versions | Do not combine votes for the current version |
| Reviewer loses authority before decision is used | Apply current validity rules and re-check at capability issuance |
| Record has a discrepancy explainable via additional verification | Create new outcome and version per workflow |
| System only has a cached snapshot of unknown validity | Do not grant capability based on guesswork |
| Valid approval exists, but recovery token was already used | Do not grant additional uses from the same capability |

Common mistakes include treating knowledge about an account as ownership, treating multiple data items as multiple independent sources, using a new channel to prove authority to change that very channel, and applying an old conclusion to a modified request.

Evidence review has value when the reviewer establishes a clear link between what must be proven, the sources checked, and the authorized action. The final decision must be scoped, grounded, bound to the record version, and still subject to security checks when the recovery capability is exercised.
