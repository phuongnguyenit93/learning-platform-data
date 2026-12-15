# Public knowledge risk — Risks from Personal Information That Can Be Known

A recovery flow asking for date of birth, former school, and hometown can create the impression that the requester is proving their identity. However, correct answers only show that the person knows the corresponding facts. If the facts have been made public, can be inferred, or have reached someone else, an attacker can answer correctly as well.

**Public knowledge risk** in this lesson is the risk when a system treats information that others can know as if it were an authentication secret. The scope is not limited to data on a public web page. Information known by family members, colleagues, partners, invoice recipients, or someone who has previously accessed the account can also break the assumption that "only the account holder can answer".

In the account recovery module, the critical consequence is that a user loses their password, MFA, passkey, or authenticator device, and the system lets those factors be replaced by a few biographical facts. Such a recovery path can become an account takeover route even when normal sign-in mechanisms are very strong.

## 1. Knowing facts differs from proving ownership

Three processing purposes must be distinguished:

| Purpose | Example | What can be concluded |
| --- | --- | --- |
| Look up record | Use a customer ID to locate a support request | A record matching the entered value was found |
| Match attributes | Compare the full name on the record with an authorized source | The compared data items may be consistent |
| Prove recovery authority | Verify evidence that satisfies the account's recovery policy | There is a basis to decide whether the requester may proceed within the permitted scope |

An attribute can be useful for finding a record without being suitable as recovery evidence. Even if checking against an accurate source shows the requester knows the correct date of birth, the system still does not know whether the participant is the account holder.

NIST SP 800-63A-4 distinguishes verifying the person who holds an identity from checking attributes and does not allow KBV/KBA to perform identity verification within the scope of that guidance. Matching facts must not be interpreted as "identity verified under NIST". [NIST SP 800-63A-4, Section 2.5.1](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-verification-methods)

In the lesson's design, biographical facts can help route cases when genuinely needed. They must not on their own create permission to change a password, remove MFA, add a passkey, or change a recovery address.

## 2. "Personal information" does not mean "secret"

A fact relating to a person is not automatically known only to that person. There are at least five ways the secrecy assumption breaks down:

1. **Disclosed by the subject:** professional profiles, shared posts, or bios may contain information matching the questions.
2. **Disclosed by others:** a relative or organization may mention a fact that the account holder did not directly post.
3. **Inferred from other information:** a fact that has not appeared verbatim may still have very few plausible answers.
4. **Shared in daily activities:** household members, colleagues, or document handlers may know the answer.
5. **Exposed unintentionally:** data may reside in photos, misplaced documents, forwarded emails, or a data breach.

Not finding a fact on a search engine only shows that that search process did not find it. That outcome does not prove the fact has never been shared or is not already in an attacker's hands.

Secrecy also changes over time. An answer chosen at registration may appear in a post years later. A system cannot revoke all copies of a date of birth or former school by asking the user to change a password.

### The adversary only needs to know the answers for one account

It is unnecessary to assume everyone on the Internet knows the answer. For a targeted account, a single actor with sufficient information already creates risk.

For example, a question about a pet's name may be hard for a stranger but easy for someone who used to live with the account holder. A question about a first employer may be hard for an outsider but easy for a longtime colleague.

Therefore, risk assessment should not rely solely on the profile of "a complete stranger who knows nothing about the victim".

## 3. Question groups that easily create a false sense of security

The table below illustrates common assumptions; it is not a list of questions to deploy:

| Fact type | Common assumption | Why the assumption is insufficient |
| --- | --- | --- |
| Date of birth, hometown | This is personal data, so it is secret | May have been shared, inferred, or known by acquaintances |
| School, graduation year | Asking about the past will be hard for outsiders to remember | Education history can appear across multiple sources simultaneously |
| Relatives' names | Strangers cannot know family relationships | Actors with close ties actually have an advantage |
| Pet name, favorite sports team | Chosen by the account holder, so hard to guess | Answers may be common or have appeared in shared content |
| Former address | Not the current address, so it is safe | Former addresses can still remain in records or documents |
| Order ID, transaction amount | This is internal service data | Shared invoice recipients or someone with email access may know |
| Last four digits of an identifier | Identifiers are unique, so the answer is strong | Part of an identifier has few possibilities and may have been displayed elsewhere |

**Uniqueness in a database is not unpredictability.** A customer ID may uniquely locate a single record while still being printed on every invoice. Conversely, a random secret does not need to describe a person to have security value.

Non-public transaction information does not automatically become a recovery secret either. Consider who is already allowed to know it, where it appears, and whether someone who has compromised another channel can read it.

## 4. Dynamic questions do not automatically eliminate public-knowledge risk

Two common types exist:

- **Static questions:** the user pre-registers questions and answers.
- **Dynamic questions:** the system selects questions from existing data about the user or from another data source.

Dynamic questions vary what is asked, yet may still use the same knowable facts. If a system randomly picks among five exposed data fields, random selection does not restore secrecy to those fields.

A reliable data provider can help confirm a fact is accurate. It does not prove that only the account holder knows that fact.

For example, a source confirming that address X genuinely belongs to the user's history helps reduce data errors. When a requester types X correctly, the conclusion is still only that they know X, unless the workflow also has other evidence of control or identity binding.

Do not rename a biographical Q&A mechanism to "smart verification" or add a predictive model and treat the mechanism as having achieved a new assurance level. Actual evidence and adversary capability must be evaluated.

## 5. Evaluating according to adversary knowledge

### 5.1. The number of possible answers alone is insufficient

Suppose a question has ten plausible answers. Only when those answers are equally probable to the adversary is the probability of guessing right on one try 1/10.

In another hypothetical example, after learning background information about the account, the adversary estimates:

| Candidate answer | Assumed probability |
| --- | --- |
| A | 0.70 |
| B | 0.20 |
| C | 0.10 |

Guessing A has a 70% chance of success, even though the UI does not directly reveal that A is right. If the system allows trying three different answers in sequence without additional controls, this example already covers the entire answer space.

These numbers are only to explain the model, not metrics measured from a real service.

The best-guess probability given known context can be expressed as:

```text
E = information the adversary already knows
A = answer accepted by the system

p_guess(E) = max_a P(A = a | E)
```

The key point is the conditioning on E. A fact that seems hard for someone knowing nothing can be very easy for someone who already holds a dossier of information about the victim.

### 5.2. Multiple attempts are not always independent

If the adversary tries answers in priority order, the probability of being right after r attempts is the sum of the probabilities of the distinct answers tried in this model. Do not assume each attempt is like an independent coin flip.

If the answer is already known for certain beforehand, allowing even a single attempt can be enough for a successful attack. Rate limiting reduces bulk guessing, but does not make a known or public answer secret.

### 5.3. Multiple questions can depend on one another

Suppose the system asks where the user grew up, their school, and their graduation year. Knowing part of their educational history can make all three answers easier simultaneously.

For three answers A, B, C and background information E:

```text
P(A, B, C | E)
  = P(A | E)
    × P(B | A, E)
    × P(C | A, B, E)
```

Conditional probabilities may only be replaced with the product of individual probabilities when there is a sound basis for independence. "Three questions" does not automatically mean "three independent layers of protection".

Another design flaw is adding points for multiple facts from the same source. If a single document contains name, address, and customer ID, answering all three correctly may merely reflect read access to one document.

## 6. Why some common mitigations do not fix the root cause

| Mitigation | What it can help with | What it does not solve |
| --- | --- | --- |
| CAPTCHA | Reduces some forms of automation | A human or adversary who already has the answer can still answer |
| Attempt limits | Reduces online guessing budget | Does not stop a single attempt when the answer is already known |
| Hashing answers | Reduces direct exposure if storage is accessed | Does not change that the adversary knows the answer from another source |
| Data encryption | Protects in transit or at rest under a key model | Does not turn a public fact into a secret |
| Requiring long answers | Can avoid some overly short values | A long school name can still be known verbatim |
| Adding more questions | Forces entering more data | Related facts can be known together |
| Rotating questions periodically | Changes which data field is asked | The new question can still rely on already exposed info |
| Waiting before granting authority | Creates time to detect or contest | Does not itself prove the waiting person is the account holder |

Defenses remain useful when serving the right goal. The issue is not using them to claim that biographical questions have become sufficiently strong evidence.

OWASP warns against relying on security questions as the sole mechanism to reset a password because answers are often easy to guess or obtain. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#security-questions)

If a user enters a dedicated random string for "pet's name", that string is effectively being operated as an additional secret. This requires managing, storing, and using secrets; it does not show that natural biographical facts are a good choice. A service can design purpose-built recovery codes instead of asking users to memorize fake answers.

## 7. Special impact when accounts have MFA or passkeys

An account with a passkey can resist many forms of password theft. However, if an endpoint allows switching to the requester's passkey after answering date of birth and school name correctly, an attacker can go through the recovery endpoint instead of bypassing the login mechanism.

A dangerous privilege-transfer chain looks like:

```mermaid
flowchart LR
    A[Knowable personal facts] --> B[Questions answered correctly]
    B --> C[System treats as verified]
    C --> D[Old factor removed or recovery channel changed]
    D --> E[Requester's factor registered]
    E --> F[Account accessed]
```

The mistake lies in step B to C: the system elevates knowledge about the record into permission to replace authentication factors.

Pay particular attention to these operations:

- Sending a confirmation code to an email or phone number just declared in the same request.
- Allowing MFA to be disabled via matching answers.
- Allowing a new passkey to be added before recovery evidence satisfies policy.
- Granting a support session permission to read account data to "find more questions".
- Leaving old sessions intact after an incident without evaluating takeover risk.

A code sent to a new address proves the ability to receive at the new address. It does not itself prove that address belonged to the account holder before the incident. Combining that step with public facts still needs to be evaluated against the actual binding each piece of evidence creates.

Passwords and security questions also do not create two factor types simply because they appear on two screens. OWASP explicitly states both belong to the knowledge category and do not constitute MFA. [OWASP Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html#when-to-use-security-questions)

## 8. The recovery UI itself can leak more data

A service does not merely receive facts; it can inadvertently become a source of facts.

For example:

| UI behavior | Risk |
| --- | --- |
| Showing the user's custom question title immediately after entering email | Reveals whether the account exists or what type of fact the user chose |
| Showing a list of former addresses and asking to pick one | Supplies historical information to someone not authorized to view it |
| Returning "two out of three questions are correct" | Helps the tester know which part to adjust |
| Pointing out a specific value is wrong | Turns each question into a data confirmation oracle |
| Showing hints or part of the answer | Narrows the candidate answer set |
| Returning noticeably different results between existing and non-existing accounts | Can assist account enumeration |

Information disclosure can occur through JSON responses, error codes, browser logs, or data collected by analytics tools, even when the UI does not display it directly.

The illustrative design uses narrow public responses and does not return per-field outcomes. Authorized staff may view necessary operational status in internal tools, but must not disclose answers to the requester.

Generic messages and restricted responses only reduce leakage; they do not turn weak facts into strong evidence. When users need help correcting mistakes, use channels and workflows suited to the data type rather than forcing endless guessing.

## 9. Setting boundaries in the data model and authorization decisions

All kinds of information should not be fed into a single `verificationScore` field and summed until crossing a threshold. That approach can let many public facts compensate for missing mandatory evidence.

An illustrative model separates two groups:

| Group | Example fields | Authority affected |
| --- | --- | --- |
| Support context | `caseRoutingContext`, `reportedProfileFacts` | Locate or categorize records within permitted scope |
| Verified recovery evidence | `verifiedRecoveryEvidence` | Evaluated by policy for type, source, binding, and validity |

Server confirmation that a field matches must not automatically promote that field into the evidence group. Nor must the user be trusted when self-asserting `evidenceType=STRONG` or `identityVerified=true` in the payload.

Illustrative business rule:

```text
evaluateRecoveryCase(case):
    context = readRoutingContext(case)

    evidence = loadServerVerifiedRecoveryEvidence(case)
    policy = loadPolicyForAccountAndRequestedAction(case)

    require case is still active
    require evidence belongs to this account and this recovery case
    require evidence is current and has not been consumed

    # Biographical facts do not satisfy mandatory evidence conditions.
    decision = policy.evaluateRequiredEvidence(evidence)

    if decision lacks required evidence:
        return NEED_APPROVED_RECOVERY_METHOD

    return READY_FOR_AUTHORIZED_RECOVERY_STEP
```

This is pseudocode illustrating a boundary, not a complete recovery criteria set. The `context` variable must not be used to bypass `require` checks, change the target account, or satisfy evidence conditions.

Even the `READY_FOR_AUTHORIZED_RECOVERY_STEP` state is not yet a login access token. Subsequent execution still needs to check current account state, action limits, replay protection, and apply session policies.

### Evidence must be viewed under potential compromise context

If email is suspected of compromise, data read from email and a fresh code sent to that same email may both depend on one compromised point. Do not count them as two independent sources just because one is a code and the other is an invoice.

Similarly, a device that "was previously used" must be distinguished from a device still able to prove control of a registered authenticator. A familiar browser fingerprint or IP does not itself replace that proof.

## 10. Manual support must not become a biography memory contest

Support agents can be persuaded by someone recounting many details accurately. The more coherent the story, the easier it is to feel the teller is the account holder, even when details come from a shared data source.

A manual process needs to define in advance:

- Which facts staff may use to look up a record and why those facts are needed.
- Which types of evidence allow a recovery request to progress.
- Who may approve exceptions and the limits of exceptions.
- How to proceed when the user has no eligible recovery method left.
- How to notify and accept objections when sensitive changes occur.

Do not permit a rule like "if the agent finds them credible, bypass MFA". If exceptions exist, an exception must be a workflow with specific evidence and authority—not an opportunity to ask more biographical questions until the requester gets some right.

A good operational guideline could be: "Account history information is only for locating records; do not grant permission to change authentication factors from these answers."

Users must also be protected from unnecessary additional data collection. When evidence is lacking, asking for more relatives' names or multiple former addresses increases sensitive data exposure without creating the needed authentication binding.

## 11. Distinguishing wrong answers from attack signals

A legitimate account holder might not remember:

- Whether they used a school's name before or after a rename.
- Whether they typed the name with diacritics, without diacritics, or abbreviated.
- At what point in time they declared an address.
- Which value another service automatically synced into the profile.

Real people can also change names, family relationships, residences, or phrasing. Therefore:

- Answering correctly does not by itself prove ownership.
- Answering wrongly does not by itself prove fraud.
- Absence of a fact in one source does not mean the user does not exist.
- People with a small public footprint must not be forced to create more footprint to receive support.

For facts used solely for routing, suitable error-correction mechanisms can be designed. However, adding fuzzy matching to an authorization mechanism based on biographical questions can widen the accepted answer set. Abandon the assumption that those facts are strong enough evidence instead of trying to make answers match more easily.

A responsible service needs a support path for people who forget old data, while not lowering account protection policies simply because the ordinary workflow is hard to complete.

## 12. Handling systems that currently have security questions

The goal is to move away from authorization decisions based on knowable facts, not merely rotating the list of questions.

An illustrative roadmap:

1. **Block new dependencies:** do not build new recovery features that require only biographical answers.
2. **Identify where facts currently grant authority:** including APIs, support tools, email-change flows, MFA resets, and passkey additions.
3. **Configure alternative methods while users can still authenticate:** allow registering appropriate backup options inside a sufficiently verified session.
4. **Remove the authorization role of old answers:** do not leave a rarely mentioned endpoint still resetting accounts with the same facts.
5. **Handle users without a new option yet:** apply an approved support workflow with clear communication rather than letting them register a new channel solely via old questions.
6. **Clean up data per policy:** review answers, copies, logs, and processor data once no longer needed for their purpose.

Do not use the weak questions themselves to let requesters register new recovery codes or passkeys. Doing so merely shifts the takeover consequence to a different screen.

Alternative options may include pre-issued recovery codes, another registered authenticator, or an identity re-proofing workflow appropriate for identity-bound accounts. Not every option is valid for every account type or assurance level. Under NIST guidance, recovery has specific requirements according to account context and the method used. [NIST SP 800-63B-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

## 13. Illustrative scenario: knowing accurate history is still insufficient

Suppose Linh loses the phone containing her MFA factor and no longer has a passkey on her old device. The account has information about her school, employer name, and an old contact address.

### Design vulnerable to abuse

The service asks those three facts. If all three are right, it lets the user enter a new email, sends a code to that email, and then allows removing the old factor.

Someone who once received Linh's resume and documents can know all three answers. The code sent to the new email only confirms that person controls the new email. Neither step restores binding to the account holder.

### Design that preserves evidence boundaries

The service uses necessary information to open the right support record, without allowing credential changes yet. The server evaluates recovery methods permitted by policy and still applicable to the account.

If a valid pre-issued recovery code exists, the service verifies the code under the corresponding workflow. If other support is needed, the case follows the approved path. Without sufficient evidence, MFA must not be removed, even if the story and facts all match.

Only when recovery is genuinely approved and executed does the system apply the factor-replacement plan, notifications, and session management. Do not use a single shared "verified" label for both locating the right record and permitting access-control changes.

## 14. Core principles

- Facts about a person do not automatically become secrets of that person.
- Matching attributes, locating a record, and proving recovery authority are different conclusions.
- Difficulty must be assessed against information an adversary may already know, not just the theoretical number of answers.
- Multiple questions drawing from the same information source do not create multiple independent layers of protection.
- Rate limits, CAPTCHAs, hashing, and encryption do not fix the fact that an answer is already known.
- A recovery flow must not turn public facts into permission to change passwords, MFA, passkeys, or contact channels.
- Manual support paths must preserve the same evidence boundaries while offering a way to handle legitimate users who forget old data.

Recovery design needs to prove an appropriate binding between the requester and the account. Knowing many things about the account holder is only a fact about the requester's knowledge.
