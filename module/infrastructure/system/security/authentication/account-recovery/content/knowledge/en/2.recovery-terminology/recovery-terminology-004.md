# Meaning of Proofing Evidence in Identity Verification

In the **Recovery Terminology** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, the term **proofing evidence** clarifies the basis a service uses to evaluate an identity claim. This is foundational for designing recovery when users lose a password, MFA, passkey, or authentication device without handing control to someone who merely knows information about the account.

An ID document file, a recovery code, and a familiar-device signal can all appear in a recovery case. However, they do not prove the same thing, do not share the same trust origin, and must not be substituted for one another by default. This lesson focuses on the meaning, scope, and expression of evidence to avoid inferring beyond what was actually verified.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what proofing evidence is and why provided data does not automatically become a trustworthy basis.
- Distinguish claims, identity evidence, proof of authenticator control, risk signals, and recovery authorization decisions.
- Ask questions about the origin, authenticity, relationship to the claimant, relationship to the account, and timing of evidence.
- Recognize shared-source evidence, evidence mismatched with the account type, and out-of-scope conclusions.
- Describe verification results clearly enough that systems, support agents, and investigators share the exact same understanding.

## 2. What Does Proofing Evidence Mean?

### 2.1. Evidence Is the Basis for a Specific Assertion

**Proofing evidence** can be understood as information, documents, or check results used as a basis during the verification of a claimed identity. The word "evidence" emphasizes that there must be an assertion to evaluate and an appropriate checking method.

For example, the assertion "I am the person whose identity is recorded on this document" differs from "I currently control the mailbox registered to this account." One type of evidence may relate to the first assertion, while another relates only to the second.

A useful way to read it is:

> After the checks performed, which assertion does this evidence support and what does it leave open?

Do not phrase broadly that "the user has been verified" if the system in fact only confirmed they opened an email link.

### 2.2. Narrow Meaning vs. Broad Usage in Recovery

**Identity proofing** typically refers to the process of establishing confidence in a person's claimed identity by collecting and verifying evidence. Evidence may include identity documents or data matched against an appropriate source, depending on service requirements.

In account recovery, product teams sometimes refer to every basis as "proofing evidence": backup codes, email, old sessions, ID documents, device signals. This broad usage easily blurs distinct types of grounds together.

In this lesson, when referring generally, we use **recovery-supporting evidence**. When speaking specifically about grounds verifying a claimed identity, we use **identity evidence**. Evidence of controlling an account or authenticator is named precisely according to what it proves.

This distinction is not just about neat naming. It prevents the bug of granting MFA replacement rights simply because an email access check was labeled "identity verified."

### 2.3. Not Every Account Requires a Legal Identity

One service may manage accounts tied to verified real names; another may only have nicknames and contact info. The recovery goals of these two systems differ.

If an account was never reliably bound to a legal identity in the first place, receiving a valid ID document from someone does not prove that person owns the account. The system still lacks the link between the identity on the document and the account needing recovery.

Do not turn every forgotten-password situation into a document upload request. The types of evidence collected must stem from the account model, established bindings, and the recovery action to be permitted.

## 3. Easily Confused Terms

| Term | Meaning in this lesson | Example | What must not be inferred |
| --- | --- | --- | --- |
| Claim | Assertion made by the claimant | "I am the owner of account A" | The claim is true because the person states it confidently |
| Attribute | Data describing a subject | Full name, date of birth, contact address | Knowing an attribute equals being that subject |
| Identity evidence | Basis related to a claimed identity | Document or data from an appropriate source that has been checked | Automatically linked to every account with the same name |
| Proof of control | Result showing current control over a channel, secret, or key | Correctly answering a challenge with a registered key | Legal identity proven or all compromise possibilities ruled out |
| Risk signal | Contextual data supporting anomaly evaluation | Network, device, request cadence | Automatically creates recovery rights when required evidence is missing |
| Binding | Established and verified relationship between entities | Public key attached to the account at registration | Two entities belong together just for appearing in the same request |
| Authorization decision | Conclusion of which action is allowed under policy | Allow resetting password in a specific transaction | Every action on the account is permitted |

A single piece of information can play different roles depending on how it is collected and verified. An email entered by the claimant is a claim or attribute. Completing a challenge sent to the registered address creates evidence of control over that channel at check time. A familiar email domain might only be a contextual signal.

In particular, **an identifier used to locate an account is not necessarily evidence to recover the account**. Knowing a username, customer ID, or email address usually only helps the server identify the object to examine.

## 4. Four Distinct Questions Behind the Word "Verification"

The word "verification" is used for many activities. When designing or writing logs, specify exactly what is being checked.

### 4.1. Is the Artifact or Data Trustworthy?

This is a question of origin, integrity, authenticity, and validity of the document or data. A clear photo does not prove a document is genuine. Being able to read data fields does not prove the issuer vouches for that data.

If the system checks a digital signature from an issuer, the result depends on identifying the right signer, trust chain, signature scope, and relevant status. Merely seeing a `signature` field in data is not enough to call it authenticated.

### 4.2. Does the Evidence Relate to the Person Making the Request?

A genuine document can still be stolen and uploaded by someone else. Therefore, checking the document and evaluating the link between the presenter and the subject described are two separate issues.

In some workflows, matching the presenter to the document can be part of the evaluation. That result still has limits depending on collection methods and conditions; a single operation should not be described as an absolute guarantee of identity.

### 4.3. Does That Identity or Factor Relate to the Target Account?

This is a question of binding. How and since when did the service establish this relationship? Did the relationship exist before the recovery request? Could it have been altered in an earlier takeover incident?

A valid document with a name matching the display name is not enough to form a reliable binding. A display name can be self-edited, is not unique, and was not verified at registration.

Similarly, a new email provided by the claimant only proves they control the new address after a challenge; it does not by itself prove rights over the old account.

### 4.4. Is the Evidence Sufficient for the Action Being Requested?

Evidence can be valid yet still insufficient for a certain action. A service might accept a certain basis to initiate support contact, but require a different basis to remove MFA on a privileged account.

Hence, separate the result "evidence passed check X" from the result "permitted to execute action Y." The second conclusion also depends on policy, impact level, and current security state.

## 5. Reading Evidence Along a Binding Chain

The reasoning chain can be described as follows:

```text
Claimant
    -> submits evidence or completes challenge
    -> checks specific properties of the evidence
    -> establishes link to the claimant
    -> establishes link to the target account
    -> evaluates whether sufficient for the requested action
```

Not every type of evidence goes through the same technique. With identity documents, inspect the origin and relationship between the document and the presenter. With a registered authentication key, a valid cryptographic challenge can directly support that the claimant controls the key bound to the account, within the verified protocol scope.

### Example with a Still-Usable Passkey

If a user loses one device yet still has another valid passkey, the system can check a fresh authentication response matching the challenge and service context. The result supports the assertion about using a credential bound to the account. Protocol and policy conditions must be enforced, including user verification requirements if the action demands it.

This result does not automatically provide a legal full name. Nor does it mean every other recovery method has trustworthiness equivalent to that passkey.

### Example with Identity Documents

Suppose a service verified identity at account opening and stored an appropriate binding reference. A recovery process can evaluate a new document, its relationship to the claimant, and its correspondence with the bound identity.

If you omit the condition that the account was reliably bound beforehand, the reasoning breaks: the system might know who the presenter is, yet not know which account they have rights to. The missing step must not be replaced by searching for accounts with similar names.

## 6. Common Types of Basis in Recovery

The table below distinguishes what can be concluded and the limits that must be preserved. A basis appearing in the table does not mean it is sufficient for every account or every action.

| Type of basis | Assertion supported after appropriate checks | Important limitations |
| --- | --- | --- |
| Identity document from an appropriate source | Certain identity attributes or relationship to issuer | Must verify authenticity, presenter, and link to the account |
| Match result from a trusted data source | Attribute confirmed by that source within the source's scope | Must know which attributes the source is authoritative for; matching data does not prove claimant is that subject |
| Response from an active authenticator | Ability to use a registered credential during the check | Must verify exact protocol, account, challenge, and usage conditions |
| Pre-issued recovery code | Ability to present a secret bound to the account | Code can be copied; must check expiration, revocation, and single-use design |
| Challenge sent to registered channel | Control over communication channel at challenge time | Channel might be compromised; not implicitly sufficient to replace all factors |
| Existing login session | Client holds a session credential accepted by the system | Session might be stolen, stale, or lack sufficient assurance for sensitive changes |
| Familiar device or network | Similarity to previously observed context | Can be spoofed, shared, or legitimately changed; usually a supporting signal |
| Transaction history or profile info | Knowledge of account-related data | Data might be public, leaked, or sitting in an email the adversary already read |

### Knowing a Secret Differs from Knowing Private Information

A randomly generated, pre-issued recovery code properly bound to an account has an explicit authentication purpose. A date of birth or relative's name may be private data, yet privacy alone does not turn it into an authentication secret of comparable quality.

Similarly, correctly answering questions about old transactions might only show the claimant read notification emails. Evaluate the adversary's ability to obtain the answers before treating them as independent evidence.

### An Old Session Is Not Always the Strongest Evidence

A session might have been created via a weak recovery mechanism or exist on a lost device. When using a session as a basis, you need to know how it was created, authentication timestamp, privilege level, and revocation state. A "logged in" label lacking this information easily leads to circular reasoning.

## 7. Evaluating Evidence Quality Across Multiple Dimensions

Do not ask in isolation "is this strong evidence?" Ask in which dimension it is strong, for which assertion, and under which assumptions.

### 7.1. Origin and Source Trustworthiness

Who created or issued the information? Did the server observe the result directly or receive a screenshot sent by the claimant? Is the source properly identified? Is it capable of confirming the attribute being used?

A screenshot showing "verified" from an app is not equivalent to a result received via an authenticated integration channel. Brand names displayed on a document also do not prove the actual issuer.

### 7.2. Authenticity and Integrity

Does the evidence show signs of forgery, alteration, or splicing from multiple sources? If there is a signature or integrity protection mechanism, did the system actually verify it properly?

Integrity only holds meaning within the protected scope. A signature protecting document contents does not automatically protect claims entered in a form outside that document.

### 7.3. Link to the Claimant

Does the evidence belong to, get used by, or accurately reflect the person making the request? Does the checking method distinguish a rightful owner from someone who obtained a copy or secret?

A proof-of-control check may not fully distinguish those two cases. Therefore, the conclusion should stay within bounds: "completed challenge with credential X," rather than "definitely the legitimate owner under all circumstances."

### 7.4. Binding to the Account

Was the link between the evidence and the account established before the incident, or just provided by the claimant? Who has permission to modify that link? If the email was changed during an earlier takeover, using the current email without examining context can further entrench the adversary's control.

This cannot be solved by string matching alone. Two fields containing the same name or address do not prove a trusted relationship was established.

### 7.5. Timing, Validity, and Reusability

You must distinguish:

- When the evidence was issued or bound.
- When the system collected the evidence.
- When the check was completed.
- When evaluation occurs to permit an action.

An unexpired document does not mean a recovery decision based on it can be used indefinitely. A successful email check yesterday also does not prove the channel or account state has not changed today.

For cryptographic challenges or tokens, freshness and replay resistance are critical. A correct response to an old challenge must not automatically count as evidence for a new request.

### 7.6. Scope and Fitness for the Action

Evidence must relate to the permission being requested. A basis sufficient to send instructions to a channel may be insufficient to replace all MFA. The service needs rules explaining the correspondence between basis and action, rather than merely assigning a "verified" label.

### 7.7. Independence from Other Evidence

Two apparently different bases may be compromised together if one component is breached. Do not add up counts of evidence while ignoring this dependency.

These dimensions do not necessarily collapse into a single score. Evidence with high authenticity that cannot be linked to the account still lacks an essential condition; a high score in another dimension does not compensate for that missing link.

## 8. Evidence Independence: Count Dependent Sources, Not Just Steps

Suppose a claimant completes an email link, provides an invoice, and answers a question about the purchase date. If the invoice and purchase date both reside inside that exact mailbox, all three steps can be bypassed by an adversary who only controls the email.

```mermaid
flowchart TD
    M[Compromised mailbox] --> E[Receive recovery link]
    M --> I[Read attached invoice]
    M --> H[Learn purchase timestamp]
    E --> A[Three results depend on a single source]
    I --> A
    H --> A
```

This diagram does not conclude that invoices are always useless. It shows that under this specific threat model, the invoice adds no independence compared to email.

Questions to ask include:

- If an adversary obtains the first basis, can they easily obtain the second as well?
- Do two factors reside on the same lost device or in the same synced vault?
- Was a session used as evidence just created by the very flow needing verification?
- Is supporting comparison data retrieved from a source independent of the claim, or is it just a copy of the claim?

Independence cannot be inferred simply from using two different UIs, two different messages, or two agents looking at the same dataset. Having two reviewers can reduce insider error, yet does not turn one wrong data source into two right sources.

## 9. From Raw Evidence to a Usable Conclusion

To avoid conflating inputs with conclusions, describe the process in distinct stages:

| Stage | Outcome to describe | What must not be assumed |
| --- | --- | --- |
| Intake | What document, data, or response type was received | Data is accurate or sender has rights |
| Artifact check | Which properties were verified and what the results are | Genuine document means presenter is the account owner |
| Relationship check | How the evidence links to the claimant and the account | Relationships based only on newly self-declared data are trustworthy |
| Record conclusion | Which assertion is supported, and what limits and expiration apply | Conclusion can be reused for every purpose |
| Policy evaluation | Whether conditions suffice for the specific recovery action | One successful check creates a full-privilege session |

Labels like "valid," "passed," and "failed" must be accompanied by the target of the check. "Document passed authenticity check" differs from "evidence sufficient to replace MFA."

An insufficient result can stem from several causes:

- Data unreadable or verification source temporarily unavailable.
- Authenticity of evidence could not be determined.
- Evidence shows contradictions against reference sources.
- Evidence is genuine but cannot be linked to the account.
- Check expired or the account had relevant security changes.
- Evidence supports one assertion, yet the requested action requires additional grounds.

These cases require different handling. A failing verification source does not mean the user is fraudulent; nor is it a reason for the system to automatically waive mandatory requirements. Retries can be offered, another type of basis requested, or the case escalated to review under established policy.

## 10. Describing Evidence Records Without Turning Them into Access Permissions

A useful data model must record the checked evidence, supported assertions, and usage limits. Do not just store a flag `identity_verified = true` and use that flag for all subsequent operations.

The example below is purely illustrative; field names and values do not represent a mandatory standard or configuration:

```json
{
  "evidence_ref": "ev_example_04",
  "recovery_transaction_ref": "rec_example_12",
  "account_ref": "acct_example_08",
  "kind": "PRE_ENROLLED_EMAIL_CONTROL",
  "binding_ref": "contact_binding_example_03",
  "checks_completed": [
    "CHALLENGE_MATCHED",
    "CHALLENGE_WITHIN_VALIDITY",
    "CHALLENGE_REDEEMED_ONCE"
  ],
  "supported_claims": [
    "CONTROL_OF_BOUND_MAILBOX_AT_CHECK_TIME"
  ],
  "dependency_group": "BOUND_MAILBOX",
  "checked_at": "SERVER_RECORDED_TIME",
  "usable_until": "POLICY_DERIVED_TIME",
  "account_security_version_at_check": 37
}
```

Timestamps in the example are placeholders; real data requires concrete timestamps managed by the server. `binding_ref` points to a system-established contact channel relationship, not a relationship arbitrarily claimed by the client.

This record indicates that a mailbox challenge completed within a transaction and account context. It contains no passwords, OTPs, or raw tokens. `evidence_ref` is an internal reference to the record, not a credential whose holder can use it to recover.

The authorization decision should live in a separately scoped policy layer, for instance:

```text
Requested action: REPLACE_ALL_AUTHENTICATORS
Available basis: control of bound mailbox
Result: ineligible under this account's policy
Next step: provide supplementary basis or proceed through appropriate review path
```

The same record might support a different action if policy allows, yet the system must explicitly evaluate that action. Never let the `supported_claims` label be rewritten into a broader permission on the browser side.

When an account changes factors, updates channels, or experiences a related incident, context versions and expiration help detect that old conclusions must be re-evaluated. Not every arbitrary change invalidates all evidence; determine which changes affect the active binding and decision.

## 11. Four Scenarios to Recognize Evidence Limits

### 11.1. Claimant Controls a New Email

Nam claims the old email is no longer usable and provides a new address. The system sends a code to the new email; Nam enters the correct code.

**Supported conclusion:** Nam or the party executing the request controls the new email during that check.

**Gap:** there is not yet a basis connecting the claimant to the account being recovered. Using this result to immediately replace the old email means the system created a binding and used that newly created binding to prove the right to change itself.

The handling path must rely on previously bound evidence or an alternative verification procedure approved by the service. Confirming a new email remains useful for communication after the right to change has been properly established.

### 11.2. Genuine ID Document but Pseudonymous Account

A forum allows registration by nickname. A claimant submits real identity documents and says they own account `nguoi_dung_08`. The forum profile was never reliably linked to the identity on the document.

**Conclusion supportable after appropriate checks:** certain assertions about the presenter's identity.

**Gap:** relationship to the pseudonymous account. Valid documents do not conjure up a binding history that never existed. The system needs grounds suitable for the account model, rather than treating anyone with an ID as eligible to claim an account of their choosing.

### 11.3. Three Correct Answers All Taken from the Mailbox

The claimant opens an email link, provides the exact invoice number, and knows the registration date. Support marks "three independent pieces of evidence." However, both the invoice and the welcome email sit inside that mailbox.

**Supported conclusion:** multiple results match related data, yet they may all stem from a single email access path.

**Gap:** independence under the assumption that the mailbox is compromised. Accurately recording dependency relationships prevents inflating confidence by counting steps.

### 11.4. Valid Recovery Code Yet Session Remains Compromised

A user presents a pre-issued code that is valid and verified as single-use. The system allows replacing the factor in compliance with policy. However, a session on the lost device remains active.

**Supported conclusion:** the request provided a recovery secret matching the account for that single use.

**Gap:** security of the post-change access state. Evidence sufficient for approval does not automatically revoke sessions or refresh tokens. The recovery flow must still apply corresponding session, notification, and replay-resistance policies.

## 12. Collecting Just Enough and Protecting Evidence

Identity evidence can contain far more sensitive data than an application normally needs. Collecting more does not automatically yield a better decision if the new data does not resolve gaps in origin or binding.

Before asking the user to provide an item, answer:

- Which specific assertion does it support?
- Does the system have an appropriate checking method?
- Does it help distinguish the account owner from an adversary under the threat model?
- Is there less sensitive evidence that still meets the objective?
- Who needs access to view it, how long is it retained, and under what process is it deleted?

For records that must be stored, separate raw data, check results, and decision logs. Protect data according to sensitivity, restrict access, and audit staff accesses. A record reference should not become a download path requiring only knowledge of an identifier.

Logs typically need only a reference ID, check type, outcome, timestamp, acting person or service, and decision rationale. Do not put document photos, recovery codes, OTPs, session cookies, or secret-bearing URLs into operational logs or support chats.

A file hash can help detect whether a file changed compared to the recorded version; it does not prove a document is genuine or that the uploader is the account owner. For data with a small value space, hashing also does not guarantee confidentiality against guessing. Thus, evaluate the exact purpose of each data-protection mechanism.

## 13. Using Clear Terminology in Product Requirements and Logs

Vague phrasing often obscures an important condition. Record what was checked alongside the scope of the conclusion.

| Vague phrasing | Clearer phrasing |
| --- | --- |
| "Email verified, allow recovery" | "Completed challenge against pre-request bound email; policy must separately evaluate password reset and MFA change permissions" |
| "ID document verified" | "Document passed recorded checks; link to presenter and account evaluated in corresponding steps" |
| "Trusted device so skip check" | "Device exhibits familiar signals; mandatory evidence conditions for the action must still be satisfied" |
| "Support confirmed this is the account owner" | "Case contains grounds, limits, reviewer, and permitted action within a specific time window" |
| "Recovery verified" | "Transaction has accepted evidence for action X under policy Y; completion permission has separate scope and expiration" |

If a UI needs a short label like "verified," the backend system must still store the exact subject, method, timestamp, and limits. UI labels do not replace authorization conditions at the API.

Similarly, error categorization should be specific enough for operations without leaking account info to unauthorized callers. A detailed rationale in an internal record does not necessarily need to be returned verbatim to everyone calling a public endpoint.

## 14. Applying This to a Real Request

Suppose Linh loses a TOTP device, still has a password and email access, and requests to replace TOTP. The engineering team needs to describe the request through the following sequence of questions:

1. **What assertion needs evaluation?** Does the claimant have sufficient grounds to replace the TOTP factor of this account?
2. **What grounds are currently available?** Correct password and successful email challenge, if checked by the system; the user stating they still have access does not count as a check result.
3. **Were those grounds bound to the account beforehand?** Pull relationships from server data and review relevant security changes, rather than relying only on client-sent fields.
4. **How independent are they?** If the password and mailbox could be compromised together, policy must evaluate that scenario; two successful results do not automatically rule out takeover.
5. **What other methods are registered to handle a lost factor?** There may be recovery codes or another authenticator; their existence must be checked in an authorized context.
6. **Which actions are permitted with current grounds?** Password reset permission, TOTP replacement permission, and full login permission must be separated. If grounds are insufficient, use an additional path or defined review.
7. **What must happen after the decision?** Scope the recovery permission, re-verify validity at completion, handle related sessions, and send notifications per policy.

This framing preserves the proper role of proofing evidence: it supplies the basis for reasoning without substituting for policy decisions or subsequent execution controls.

## 15. Key Principles to Remember

- Always tie evidence to a specific assertion; avoid concluding "everything verified."
- Checking the artifact, checking the link to the claimant, and checking the link to the account are distinct questions.
- Control over a channel or credential has its own scope; do not default to equating it with legal identity.
- Self-declared data, public data, and risk signals do not by themselves become proof of account ownership.
- The number of verification steps does not accurately reflect trustworthiness if they depend on a single compromisable source.
- Valid evidence can still be insufficient for the requested action or lose validity in a new context.
- Evidence records require usage limits, data protection, and decision explainability.

When saying "evidence has been verified," state clearly **what was checked, which assertion is supported, which account is linked, and what limits still apply**. That is how to turn the term proofing evidence into verifiable design grounds within a secure recovery flow.
