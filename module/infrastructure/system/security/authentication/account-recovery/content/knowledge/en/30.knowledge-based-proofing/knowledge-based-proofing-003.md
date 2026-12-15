# Private knowledge risk

## 1. Private information is not necessarily an authentication secret

**Private knowledge** refers to personal information or information about account activity that a system assumes only the legitimate user knows. Examples include former addresses, relatives' names, a past order, registration time, or the amount of a recent payment.

In account recovery, the dangerous assumption lies in the word "only". Information that does not appear on a public profile may still be known by relatives, support staff, delivery carriers, or someone who has read the mailbox. The sender knowing that information does not by itself prove they have the right to reset a password, remove MFA, or register a new passkey.

For example, someone loses the phone holding an MFA app and requests recovery by answering a question about the most recent purchase. The system sees the answer is right. However, the invoice may also sit in a compromised email account or have been forwarded to someone else. A correct answer only proves the sender has transaction information; it does not prove legitimate control of the account.

NIST SP 800-63A-4 does not permit using KBV or KBA for the identity verification step within the scope of that document. This is a standard requirement, not a conclusion that every service everywhere is subject to the same legal obligation. [NIST SP 800-63A-4 — Identity Verification Methods](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#identity-verification-methods)

This lesson analyzes why private knowledge can lose its protective value and how to avoid turning it into a weak bypass when a user loses a password, MFA, passkey, or authenticator device.

## 2. Distinguishing personal facts from secrets generated for authentication

Not everything a user "knows" should be equated with biographical questions. Passwords and recovery codes differ in purpose, generation, and lifecycle from life facts.

| Information type | Characteristics | Limits when used in recovery |
| --- | --- | --- |
| Biographical facts | May be known by many people; hard to change | Knowing facts does not prove access rights |
| Account history | May reside in emails, invoices, screens, or partner systems | May be exposed together with a compromised resource |
| User-chosen security answers | Users may pick common answers or reuse them elsewhere | Secrecy and memorability are not guaranteed |
| Service-specific password | Established as a managed authentication secret | Can still be guessed, leaked, or phished; requires appropriate verification |
| Randomly generated recovery code | Pre-issued for an explicit recovery purpose | Only valuable when generated, stored, bound to the account, and consumed securely |
| Key-possession challenge | Proves ability to use a key bound to the account | Protocol, freshness, and challenge context must be verified |

A recovery code is not strong merely because it is called a "code". If it is actually constructed from a date of birth or a few digits of a phone number, predictability remains an issue.

Conversely, a completely random, unique answer stored in a secrets manager behaves closer to an additional password than personal knowledge. Yet the user might lose that very tool along with their device. Renaming data differently does not resolve dependencies across recovery methods.

The questions to ask are: what privilege was this data created to prove, who could possess it, and how can it be revoked or replaced?

## 3. Who can know information considered "private"?

### 3.1. Evaluating against specific adversaries

A random person might not know a user's former address. That is not enough to protect against a former housemate, colleague, or someone who had temporary access to the account.

| Adversary group or exposure source | Potential knowledge | Consequence for recovery questions |
| --- | --- | --- |
| Public information gatherer | School name, hometown, pet name from posts and photos | Seemingly private facts may be inferred |
| Relatives or former housemates | Former address, anniversaries, contacts | Questions hard for strangers can be very easy for them |
| Anyone with email read access | Invoices, order numbers, registration date, device alerts | Many answers exposed from a single source |
| Anyone who saw an account session | Purchase history, profile, configured questions | Temporary access can leave behind a recovery path |
| Staff or partners with data access | Shipping address, customer ID, support details | Cannot assume everyone who knows the data is the account holder |
| Data breached from other services | Reused answers, addresses, phone numbers | Old data can remain usable for many years |

This table defines the limits of evidence, not to assume relatives or employees are attackers by default. A protection mechanism must withstand cases where someone without access authorization knows extensive information about the user.

### 3.2. Secrecy can degrade over time

An answer may not be exposed at registration time yet be shared or appear in a data incident later.

```text
Information once known to few people
        ↓
Shared via email, invoices, or other records
        ↓
More people and systems hold copies
        ↓
Still used as a long-term recovery "secret"
```

School-era names or places of birth cannot be rotated conveniently like an exposed authentication key. Changing questions after an incident also does not recall facts that have already been disseminated.

Therefore, "not found on the Internet" is a point-in-time observation, not a guarantee that only the account holder knows the answer.

## 4. Easy to remember does not mean hard to guess

### 4.1. Answer length does not indicate resistance to guessing

A long school name can be a common answer within a group of users. A multi-character address already printed on an invoice creates little uncertainty for anyone holding the invoice.

When assessing guessing risk, what matters is the answer distribution **after conditioning on what the adversary knows**, not character count or the total number of imaginable answers.

A multiple-choice question also narrows the answer space by itself. Showing four choices does not create four pieces of evidence; it gives the sender a small candidate set to pick from.

### 4.2. Multiple questions may depend on the same source

Suppose a system requires answering three questions:

1. What was the most recent shipping address?
2. What was the amount of that order?
3. In which month was the order created?

All three can be answered from a single confirmation email. They cannot be treated as three independent layers of protection.

Probabilistically, with `I` being the information the adversary already has:

```text
P(all three right | I)
  = P(Q1 right | I)
  × P(Q2 right | Q1 right, I)
  × P(Q3 right | Q1 right, Q2 right, I)
```

Hypothetical numerical example, not metrics from a real system:

```text
If three questions are independent and each has 10% probability of being right:
    0.1 × 0.1 × 0.1 = 0.001 = 0.1%

If data helping answer the first also reveals the next two:
    0.1 × 0.8 × 0.9 = 0.072 = 7.2%
```

These numbers only illustrate that an independence assumption can severely skew risk assessment. In practice, examine data sources, correlation, and adversary access; do not assign these illustrative probabilities to real users.

### 4.3. Misremembering is a problem for legitimate users

School names may be written in full or abbreviated. A person may have multiple addresses, multiple phone numbers, or not remember a registration date from years ago. Users may also have entered a non-factual answer and later forgotten how they answered.

Google's research on personal knowledge questions documented both security limitations and recall difficulties; even user attempts to make answers "harder to guess" can follow predictable patterns. [Google Research — Secrets, Lies, and Account Recovery](https://research.google/pubs/secrets-lies-and-account-recovery-lessons-from-the-use-of-personal-knowledge-questions-at-google/)

A design that causes legitimate users to fail frequently easily pressures support into lowering standards. When that happens, mechanism weakness appears in both the questions and the exception-handling path.

## 5. Technical mitigations have clear limits

### 5.1. Hashing answers protects storage, not secrecy of the facts

For legacy data still storing answers, plaintext storage increases the impact of unauthorized data reads. Appropriate secret protection can reduce part of the risk from stored data.

However, if an adversary already knows the answer from an invoice or acquaintance, hashing does not prevent them from submitting the right answer through the recovery UI. If the answer space is small, hashed data also does not become a high-uncertainty secret on its own.

Two issues must be separated:

- **Protecting stored data:** limiting who can read or infer answers from the data store.
- **Proving recovery authority:** determining whether the interacting party holds sufficiently strong evidence for the requested action.

Solving the first issue does not automatically fulfill the second.

### 5.2. Retry limits slow down attempts, not improve evidence quality

Submission limits, automation detection, and related-request tracking can reduce bulk guessing. Yet someone who already has the answer can succeed on the first try.

Limiting solely by IP address also fails to characterize behavior on an account accurately. Conversely, locking an account's login after a few wrong answers can allow outsiders to cause denial of service.

Retry budgets should be bound to recovery requests and relevant signals per policy. They are not a reason to accept a weak form of evidence.

### 5.3. Soft matching can widen the accepted set

To reduce recall errors, legacy systems may strip diacritics, strip spaces, accept abbreviations, or allow partial mismatches.

The broader the rules, the larger the number of answers counted as correct can grow. A near-match answer does not create new evidence of account ownership.

Rules used must be explicitly documented, versioned, and their impact understood. Do not gradually loosen criteria simply because the sender is running out of attempts or has opened multiple tickets.

## 6. Questions and responses can leak more data

Risk does not lie solely in the answers. The questions, options, and hints themselves can disclose account information.

For example:

> Which of the following addresses have you used before?

If an option is drawn directly from the profile, the question places sensitive information onto a surface that may not be adequately protected. A bank, contact person, or store name appearing among options can also reveal private relationships.

Other response patterns to avoid:

- Returning exactly which question was right and which was wrong after each submission.
- Displaying part of the ground-truth answer as a "reminder".
- Clearly distinguishing accounts with or without security questions at an unverified step.
- Showing full transaction history for the sender to pick an answer.
- Putting answers into URLs, analytics tools, logs, or broadly accessible support records.

Neutral messages can limit data probing, but do not turn private knowledge into strong evidence. The system still needs an appropriate recovery workflow even without disclosing answers.

A usable message could be:

> We do not have enough evidence to allow security changes yet. Please continue with an established recovery method or the provided support workflow.

Messages do not need to assert that the sender is fraudulent just because they do not remember an old fact.

## 7. Keeping boundaries between support information and recovery authority

### 7.1. Accurate information can help processing without granting authority

In customer support, an order number can help locate the right transaction. The incident date can help narrow the time window to inspect.

That is value for investigation or routing; it does not mean they are authentication methods. If anyone who finds an invoice can obtain a reset token, lookup data has been elevated into access authority.

OWASP warns that security questions are no longer recognized as an acceptable authentication factor; the guidance on questions in their document serves legacy contexts. [OWASP — Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html)

An internal classification could be:

| Label | Purpose | Permitted effect in the illustrative design |
| --- | --- | --- |
| `CONTEXT_ONLY` | Locate record, understand situation | Assists processing; grants no recovery authority |
| `RISK_SIGNAL` | Record anomalies with clear provenance | Suggests further evaluation; does not conclude fraud alone |
| `RECOVERY_PROOF` | Verification result of a policy-accepted method | Considered for the specific action and context |

Do not classify biographical facts as `RECOVERY_PROOF` merely because multiple answers are right.

### 7.2. Do not sum multiple weak signals to bypass mandatory conditions

A scoring model easily produces bugs if the total private knowledge score can compensate for missing a valid recovery method.

```text
Knows former school name
+ knows shipping address
+ knows invoice amount
→ enough points to skip MFA
```

All three pieces of information could come from one exposed source. A sum of points does not create control over an authentication factor.

The design must keep mandatory conditions separate: what kind of evidence does this action require, is the evidence bound to the account, has freshness been checked, and does it fit the current factor-loss scenario?

Wrong information should also not automatically lock the user permanently. When source data may be old or inaccurate, a mismatch needs to be interpreted in context.

## 8. Boundary example at the decision layer

The pseudocode below illustrates keeping support facts separate from recovery-method verification outcomes. It does not implement a specific authentication protocol.

```text
function decideRecovery(case, requestedAction):
    if case.isClosed or case.isExpired:
        return DENY("CASE_NOT_ACTIVE")

    policy = loadPolicyFor(requestedAction)

    # Load server-verified outcomes.
    # Never accept client-asserted passed flags or proofType from a browser.
    proofs = loadVerifiedProofsFor(case.id, case.accountRef)

    eligible = proofs.filter(proof =>
        proof.isFresh
        and proof.isBoundTo(case.id, case.accountRef)
        and proof.covers(requestedAction)
        and policy.accepts(proof.method, case.threatContext)
    )

    # Private knowledge is not converted into proof in this step.
    context = loadMinimizedSupportContext(case.id)

    if not policy.requiredRecoveryConditionsMet(eligible):
        return NEED_APPROVED_RECOVERY_METHOD("INSUFFICIENT_PROOF")

    if policy.requiresAdditionalReview(case, eligible, context):
        return PENDING_REVIEW

    return READY_FOR_SCOPED_RECOVERY_GRANT
```

The conditions `isFresh`, `isBoundTo`, and `covers` need concrete meanings in an actual protocol. For instance, a code used for password reset does not automatically include permission to change email or remove MFA.

The `READY_FOR_SCOPED_RECOVERY_GRANT` output is also not yet a login session. When issuing the grant, the system must still re-check current state, handle concurrency, and consume single-use evidence according to the design.

Context data is collected only when there is a clear purpose. The snippet does not require building another personal-facts store or continuing to ask security questions in a new system.

## 9. Selecting recovery paths by evidence and factor-loss scenario

A service may design multiple recovery paths, but each path must explain what it proves.

| Option | What it can prove | What to examine |
| --- | --- | --- |
| Registered backup authentication factor | Ability to use a factor bound to the account | Is the factor still trustworthy and permitted by policy for this action? |
| Pre-issued random recovery code | Possession of a recovery secret bound to the account | Is the code still valid, unused, and could it have been exposed with the device? |
| Pre-verified recovery channel | Ability to receive and respond to a challenge via that channel | Is the channel compromised or sharing a dependency with the lost resource? |
| Proof of key possession from a bound device | Ability to perform an operation with the associated key | Is this cryptographic verification, or merely an easily copied browser fingerprint? |
| Controlled support or re-verification workflow | A set of evidence evaluated under policy | Does it prove binding to the right account and sufficient authority for the action? |

This table does not claim the options are equivalent or always appropriate. Selection depends on the account, action, threat model, and established methods.

If an account has never been bound to a real-world identity, a sender knowing many facts or holding a genuine ID document does not by itself prove account ownership. Do not manufacture the missing link out of the very claim being tested.

If all usable methods fail to meet requirements, the system may need to hold or deny the request according to published procedures. Do not replace that condition with a harder set of personal-life questions.

Once eligible, recovery authority should be scoped by account, purpose, and time. For single-use tokens, consumption must protect against concurrent use. Replacing lost factors, handling sessions, and sending security notifications must follow the policy of the action actually completed.

## 10. Three scenarios to recognize

### Scenario A — Knowing invoices because email is compromised

The sender answers purchase date, amount, and shipping address correctly. All three facts appear in a single invoice email.

**Analysis:** the answers are strongly correlated and not independent of the email channel at risk of compromise. Asking about another part of the same invoice adds no meaningful evidence.

**Handling:** keep the information in a support role if needed; do not allow removing MFA based on correct answers. The recovery path must satisfy policy for a scenario where the contact channel may no longer be trusted.

### Scenario B — An acquaintance knows extensive biography

The sender knows the former school, relatives' names, and childhood address. The account holder does not want this person to have access.

**Analysis:** a question that looks private to a stranger can still be common knowledge within a family or acquaintance group. Familiarity does not create authorization.

**Handling:** require an appropriate method proving recovery authority. Support agents must not waive conditions just because the story is detailed or matches many facts.

### Scenario C — Legitimate account holder forgets old answer

The user cannot remember which abbreviation of their school name they entered and has lost the device holding their passkey.

**Analysis:** failure does not automatically prove fraud. Mechanisms relying on memory from years ago can falsely reject legitimate users.

**Handling:** offer another accepted recovery path if available, or a bounded review workflow. Do not disclose old answers, gradually relax criteria, or encourage guessing until crossing a threshold.

Together, the three scenarios show two failure modes: unauthorized people can know the answers, and authorized people can forget the answers.

## 11. Data protection and handling legacy systems

### 11.1. Minimize retained data

Collecting more personal-life information for questions can create a sensitive data store with limited security benefit. That data can also be used to answer questions on other services if breached.

Keep only information with a clear purpose and retention limit. Restrict who can view it, protect data in transit and at rest, and avoid copying it into support or analytics tools unnecessarily.

A decision record typically needs references to the case, verified method, timestamp, policy version, and reason. It usually does not need to store verbatim biographical answers in logs.

### 11.2. Do not replace a legacy mechanism with a support backdoor

When removing security questions from recovery authority, provide suitable methods for users who can still authenticate validly. Adding or changing recovery methods is a sensitive action and requires corresponding controls.

A migration process can include:

1. Identifying actions currently permitted solely through private knowledge.
2. Stopping creation of new recovery paths based on those questions.
3. Letting users in sufficiently trusted sessions set up accepted recovery methods.
4. Handling users who can no longer sign in via an approved workflow rather than opening ad-hoc exceptions with biography.
5. Removing answer data from authorization purposes and deleting it per retention policy when eligible.

Sequencing must consider practical impact so users do not accidentally lose all recovery paths. However, preserving support capability does not mean continuing to grant authority with evidence that fails requirements.

### 11.3. Measure the right outcomes

A high correct-answer rate may reflect guessable questions, not just good user experience. Recovery completion rate also does not reveal how many requests came from the true account holder.

When evaluating workflow performance, distinguish legitimate users' ability to recover, risk of erroneous grants, and exposure of sensitive data. Monitoring data should be minimized and access-controlled; do not rebuild a personal-life dossier just to measure the effect of removing personal-life questions.

## 12. Principles to uphold

Knowledge about a person and access rights to that person's account are two different things. A correct answer only carries meaning within the bounds of the information source and who is capable of knowing it.

Multiple answers do not create multiple authentication factors if they come from the same invoice, mailbox, or relationship. Hashing, retry limits, and neutral messages help mitigate certain technical risks, but do not turn biographical facts into strong proof of ownership.

In a recovery flow, personal facts should have only a well-defined supporting role; they must not independently issue tokens, remove MFA, replace passkeys, or compensate for missing mandatory evidence. Authorization decisions must rest on verified methods bound to the right account, the right action, and the right factor-loss context.

Legitimate users need usable recovery paths. Those paths must be designed and controlled beforehand rather than improvised at support time by asking more things "surely only you know".
