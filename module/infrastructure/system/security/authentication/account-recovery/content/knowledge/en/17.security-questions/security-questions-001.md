# Weaknesses of Security Questions in Account Recovery

## Objectives and Scope

In the **Security Questions** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson explains why security questions can weaken account recovery mechanisms. The context includes users forgetting passwords, losing MFA methods, losing passkeys, or losing authentication devices.

A system may use passkeys to resist login page phishing while still allowing a passkey to be replaced after answering a pet's name. In that case, an attacker does not need to break the cryptographic mechanism of the passkey; they seek to be granted permission by the system to register a new authentication method through the recovery branch.

After this lesson, learners should be able to:

- Distinguish information about a person from evidence that the requester actually controls the account.
- Explain weaknesses regarding guessability, public availability, correlation, memorability, and privacy.
- Identify bypass paths via security questions in password reset, MFA, and passkey flows.
- Propose how to migrate legacy systems to a recovery process with appropriate evidence, narrow permissions, single-use tokens, and session controls.

The scenarios, probability figures, and policies in this lesson are illustrative examples constructed for educational purposes, not measurement results from an actual system.

## 1. What Do Security Questions Actually Prove?

Security questions typically ask for a fact that the user is expected to remember:

| Question | What the system wants to infer | What a correct answer actually indicates |
| --- | --- | --- |
| What is the name of your first pet? | This is the account owner | The requester knows a name associated with the user |
| What elementary school did you attend? | This is the person who registered | The requester knows a piece of biography |
| In what city were you born? | Identity has been verified | The requester knows or guessed a place name |
| What is your favorite food? | The requester has a private secret | The requester knows a previously stored value |

The difference lies in **control**. A signature from a registered key proves control of that key in that transaction. An answer about a school does not prove control of any device, key, mailbox, or recovery code.

Mechanisms based on knowledge of biographical facts are commonly called **knowledge-based authentication**, abbreviated as KBA. An answer may be secret at registration time, but life events are not created to serve as authentication secrets.

It is also necessary to separate KBA from information used for investigation. Support staff may need an incident description to locate a record, but finding the right record is not sufficient to grant permission to change authentication methods.

### Guidance from Reference Documents

OWASP warns against using security questions in new secure software designs; the detailed guidance in that document is intended for legacy systems. Therefore, optimizing how answers are stored is only a transitional measure. See [OWASP Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html).

NIST SP 800-63B-4, section 3.1.1.2, prohibits requiring KBA or security questions when choosing a password. Section 4.2 describes recovery mechanisms such as recovery codes, recovery contacts, and identity re-verification. These are requirements with specific scopes; a sentence about passwords should not be interpreted as covering every compliance requirement for every type of system. See [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html).

For this module, the design principle is: **biographical answers are not sufficient to allow resetting credentials or changing authentication methods**.

## 2. Threat Model: Who Might Know the Answer?

Evaluating only a stranger who knows nothing about the victim misses several important actors.

| Actor | Knowledge or capabilities they may have | Why security questions are weak against that actor |
| --- | --- | --- |
| Stranger collecting public profiles | Posts, photos, professional profiles, school pages | Answers can be found without accessing the account |
| Acquaintances, colleagues, relatives | Hometown, school, hobbies, relatives' names | Have a major advantage over a random guesser |
| Former close associates | Personal history, family details, familiar spelling habits | A secret to a stranger may not be secret to them at all |
| Adversary with leaked data from another service | Reused answers or profile information | Secrets may be reused across systems |
| Adversary who stole the database | Answer hashes, salts, question IDs | Can test candidates offline |
| Adversary controlling multiple request sources | Multiple IPs, browsers, or automated accounts | Can distribute attempts if limited only by IP |
| Adversary deceiving support staff | Partial biography and a plausible story | Can turn a support call into a weaker recovery branch |

Assets that need protection are not limited to the current password. They also include permission to change recovery email, disable MFA, add a passkey, reissue recovery codes, and terminate or maintain sessions.

A correct answer can lead to very different consequences depending on the permissions granted afterward. Therefore, both the question and the final action allowed by the system must be examined.

## 3. First Weakness: Personal Facts Are Not Durable Secrets

### 3.1. Information Can Be Public or Inferred

A captioned pet photo, a post about the first day of school, or a profile introducing a hometown can all provide facts to answer a question. The fact that a user does not intentionally publish their "security answer" does not mean the corresponding fact has never appeared elsewhere.

A question can also narrow the search space. If the system displays "What high school did you graduate from?", the attacker knows what type of information to look for, rather than having to guess an arbitrary secret string.

### 3.2. Acquaintances Can Answer Better Than Strangers

Questions about a mother's name, an anniversary date, or an old address are often especially weak against relatives or people who lived together. This is why a feeling that "this information is fairly private" cannot be used to evaluate resistance to account takeover.

The design must protect both when the requester is the real user and when the requester knows the user's life well.

### 3.3. Facts Are Difficult to Revoke After Exposure

A password can be replaced with a new string. An exposed authentication key can be revoked and replaced. A user cannot change where they went to school or what city they were born in.

Switching to different questions also does not guarantee solving the problem if the new questions continue to rely on the same exposed profile. A data incident can degrade the value of an entire group of questions for a long time.

## 4. Second Weakness: Guessability Is Overestimated

### 4.1. Many Possible Answers May Exist, Yet Not Be Chosen Uniformly

Suppose a question has 100 plausible answers. If each answer has equal probability of being correct, the ideal uncertainty is:

~~~text
log2(100) ≈ 6.64 bits
~~~

This is only a uniform distribution model. The reality of each system must be evaluated separately. For example, in a hypothetical distribution, if the most common answer accounts for 30%, then a single attempt with that answer already has a 30% probability of success.

A metric that describes the best single-guess probability is min-entropy:

~~~text
H_min(A) = -log2(max_a P(A = a))

If the most common answer has probability 0.30:
H_min(A) ≈ 1.74 bits
~~~

This number is not the average number of attempts needed to guess all answers. It only emphasizes that counting possible answers is not enough to infer resistance to guessing.

### 4.2. Must Account for Information the Attacker Already Knows

Let C be the context the attacker has, such as residential area, age group, or school attended. If they select the g candidates with the highest probability given C, the probability of guessing correctly is:

~~~text
P_success(g | C)
    = sum of probabilities of the g chosen answers, conditioned on C
~~~

Hypothetical example: the top five answers cover 65% of users in a specific group. Allowing five attempts does not provide protection equivalent to a random secret just because the system allows hundreds of other possible entries.

In targeted attacks against an individual, information C can make the answer nearly certain. In broad attacks, trying a few common candidates across many accounts presents a different risk.

### 4.3. Length Does Not Equal Unpredictability

"Full name of the university" may be longer than 30 characters, yet still be the name of a public institution. Requiring uppercase letters, digits, or special characters in answers may cause users to append a familiar suffix without making the underlying fact a good secret.

If a user generates a random string to answer, unpredictability can increase. However, in that case the system is effectively managing a secondary password that must be stored safely. It lacks the single-use lifecycle of a recovery code and does not solve the need for "recovering because the secret can no longer be remembered or retained."

## 5. Third Weakness: Multiple Questions Do Not Automatically Form MFA

MFA requires different categories of authentication factors. Passwords and security answers both belong to the knowledge factor; using both does not automatically turn a transaction into multifactor authentication.

Similarly, three questions are not three independent factors. They can all be inferred from a single profile:

- Hometown and elementary school are geographically related.
- A pet's name and a nickname may appear together in a group of posts.
- Parents' names and a mother's maiden name may appear together in family records.

For two answers A and B, given context C:

~~~text
P(correct A and correct B | C)
    = P(correct A | C) × P(correct B | correct A, C)
~~~

Only when an appropriate independence assumption holds can the second term be replaced by P(correct B | C). One must not arbitrarily multiply two individual guess rates and claim the system is correspondingly stronger.

How questions are organized also affects the outcome:

| Rule | Consequence to analyze |
| --- | --- |
| Any one of three correct | The attacker chooses the easiest question |
| Two of three correct | Pairs from the same data source can reduce added value |
| All three correct | May increase legitimate user failures without eliminating correlation |
| Allow changing the question set on each attempt | May open opportunities to find easier questions and evade per-challenge limits |
| Show which questions are right and which are wrong | Provides feedback to piece together an answer set incrementally |

Adding a step to the interface can lengthen the flow without adding commensurate independent evidence.

## 6. Fourth Weakness: Hashing Answers Does Not Fix a Weak Secret Source

Two attack paths must be distinguished.

**Online guessing:** the attacker submits answers to the service. Rate limiting and attempt limits are effective here.

**Offline guessing:** the attacker obtains verification data, such as hashes after a breach. API rate limits no longer control testing against that dataset.

If a legacy system still stores answers, they must be protected like secrets: do not store in plaintext, do not log, and use a password hashing mechanism with a unique salt and appropriate cost. OWASP also discusses handling answers similarly to passwords in its section for legacy systems. See [OWASP on storing answers](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html#storing-answers).

However:

- A unique salt reduces precomputation reuse across multiple records; salt does not turn a school name into a random string.
- A costly hash function makes each guess more expensive; it does not increase the number of candidates that actually need to be tested.
- Encryption can protect against some data-copy loss scenarios, but a system holding the decryption key still has the ability to read answers.
- No storage method prevents an acquaintance from typing the exact answer directly into the interface.

Evaluating "it is hashed so it is safe" looks at only one layer of defense. The permissions granted after an answer matches determine whether that answer can become an account takeover path.

## 7. Fifth Weakness: Hard to Be Both Memorable and Unpredictable

Recovery often occurs after a long time and under stress. Users may remember the fact but not remember how they typed it:

| Issue | Example | Design risk |
| --- | --- | --- |
| Diacritics and spelling | "Hòa" vs. "Hoa" | Legitimate users may be rejected if conventions differ |
| Nicknames and formal names | Home nickname vs. name on record | One question has multiple plausible answers |
| Place name formats | Old name, new name, abbreviation | Fact is remembered, but representation has changed |
| Changing preferences | Favorite food or sports team | Current answer differs from the answer at registration |
| Inapplicable questions | Never had a pet or does not know family details | User invents a forgettable answer or has to give up |

Input normalization can reduce some errors, but it can also cause different values to be treated as the same:

- Unicode NFC normalization handles some canonical equivalences; this is different from stripping diacritics.
- Lowercasing and trimming leading/trailing whitespace require consistent rules at storage and verification time.
- Stripping diacritics can cause "Hoa" and "Hòa" to collide.
- Approximate matching expands the accepted answer set and can make guessing easier.

For legacy data, normalization rules must also be versioned. Changing verification rules without being able to regenerate the original hashes can render previously valid answers unusable.

Notably, there is a tension in the design itself: natural answers that are easy to remember are usually easy to associate with the user; random answers that are hard to guess must be stored like a separate secret. Security questions do not resolve that tension on their own.

## 8. Sixth Weakness: Leakage Through UI, API, and Support

### 8.1. Account Enumeration

If entering a valid email displays a question set while a nonexistent email receives a different error, the service has provided an account enumeration signal. Differences may lie in message content, HTTP status codes, page redirects, or processing time.

Response design must consider the entire pre-verification journey. Using a generic message alone while the API still returns different data structures is not enough. Adding random delays also does not replace eliminating observable differences.

### 8.2. Partial Feedback Aids Guessing

Messages like "Question 1 is right, Question 2 is wrong" turn the service into a partial confirmation oracle. Similarly, hints about length, initial characters, or echoing back part of the answer can disclose information.

For legacy branches that cannot be removed immediately, the interface should not return stored answers, even to support staff. The verification mechanism should also not provide feedback that helps assemble correct answers one by one.

### 8.3. Limiting by IP or Session May Be Insufficient

Limiting only by IP does not handle distributed request sources well. Limiting only by recovery session can be bypassed if the attacker creates a new session.

An anti-abuse design needs to coordinate attempt budgets on the server side per account or normalized identifier, per recovery case, per source, and service-wide. Creating a new challenge must not automatically refresh the attempt budget of the same account.

Conversely, locking the entire account solely because of many unverified recovery requests can allow an attacker to cause denial of service. The recovery branch can be blocked or delayed while still allowing the user to sign in with an existing valid method.

These measures limit abuse; they do not turn personal answers into strong evidence.

### 8.4. Manual Support Can Reopen Closed Paths

If the self-service UI no longer uses questions, yet the call center still allows changing a phone number after reading an old address correctly, the risk remains.

Support playbooks must clearly distinguish information used to locate a record, information used for investigation, and evidence sufficient to approve changes. Urgency or a persuasive story must not automatically elevate a biographical fact into permission to change MFA.

## 9. Seventh Weakness: Collecting Additional Sensitive Data

Relatives' names, old addresses, schools, and personal history can affect both users and non-users outside the system.

A security question form can:

- Collect data unnecessary for the primary function.
- Expose family relationships or information distressing to the user.
- Create data that can aid recovery attacks on other services.
- Appear in logs, behavioral analytics systems, call recordings, or support tickets.

Therefore, replacing security questions is also an opportunity to reduce data that must be protected. One should not switch from asking biographical questions to demanding arbitrary ID document photos. Identity re-verification processes need a clear purpose, a basis for binding to the account, access controls, and appropriate retention periods.

The fact that a requester holds a document bearing a certain name does not by itself prove they own an anonymous account that was never reliably bound to that identity.

## 10. Dangerous Bypass Paths in Password, MFA, and Passkey Recovery

Consider the following hypothetical design:

~~~mermaid
flowchart TD
    A["Enter account identifier"] --> B["Answer security questions"]
    B --> C{"Answers match?"}
    C -- "No" --> D["Deny or allow retry"]
    C -- "Yes" --> E["Grant permission to change credentials"]
    E --> F["Set new password or add authentication method"]
    F --> G["Sign in with the newly granted method"]
~~~

The flaw lies in the transition edge from "knows the answer" to "allowed to change credentials." An attacker only needs to defeat this recovery mechanism if it has enough authority to replace the normal sign-in mechanism.

Specific manifestations include:

| Action after a correct answer | Risk |
| --- | --- |
| Allow password reset | Gains control over the password factor |
| Allow changing recovery email | Redirects subsequent verifications to the attacker's address |
| Allow disabling MFA | Removes the requirement to possess an additional factor |
| Allow adding a passkey | Registers a key controlled by the attacker |
| Grant a full session | Accesses data before required checks are completed |
| Allow reissuing recovery codes | Creates new secrets to maintain persistent access |

Losing a passkey on a device does not mean the system can regenerate the private key from a security answer. What the recovery branch typically does is allow attaching a new method. That permission to attach a new method is what must be protected.

Similarly, restoring sign-in access does not automatically guarantee restoring end-to-end encrypted data. If the decryption key or corresponding backup mechanism is gone, security questions cannot recreate lost cryptographic keys.

OWASP explicitly states that security questions must not serve as the sole mechanism for resetting a password because answers are often easy to guess or find. This is an important constraint, not a guarantee that simply adding questions to any flow achieves the desired assurance level. See [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#security-questions).

## 11. Alternative Design: Separating Evidence, Risk Assessment, and Recovery Authority

### 11.1. Choosing Options Based on What the User Still Controls

| Condition | Design direction to consider | Constraints to preserve |
| --- | --- | --- |
| Still has another registered authentication method | Re-authenticate with that method before binding a new one | An old session or cookie alone may not suffice for sensitive operations |
| Still has a previously issued recovery code | Verify code per policy, consume single-use | Codes must be bound to account and purpose; do not treat one code as sufficient for every assurance level |
| Still has a verified recovery channel | Send challenge to the pre-registered channel | Never send approval secrets to a new address solely claimed by the requester |
| Lost MFA but still has password | Combine additional evidence per MFA replacement policy | Password plus security questions does not constitute MFA |
| Lost all methods | Pre-designed support or re-verification process | Do not fall back to asking biography out of convenience |
| Insufficient evidence bound to the account | Keep request unapproved and provide appropriate handling guidance | Does not imply the system can always recover safely |

Email or SMS channels have their own threat models, such as mailbox compromise or loss of phone number control. They are not automatically equivalent to passkeys and do not automatically satisfy every MFA recovery requirement. Both how the channel was established, the requester's ability to control the channel, and the assurance level required by the account must be evaluated.

### 11.2. Risk Signals Are Not Proof of Possession

A familiar device, familiar network address, or usage history can help decide whether extra checks, a hold, or support escalation are needed. They should not automatically compensate for missing mandatory evidence.

For systems in transition, if security answers still appear in investigation records, they must not increase recovery authority, lower evidence requirements, or become a mandatory condition blocking legitimate users from proceeding. Answering an easily confused question incorrectly does not by itself prove fraud.

A clear policy should distinguish:

- **Evidence:** verified by the server and bound to the account, request, and specific purpose.
- **Risk signals:** information used to increase controls or route to review.
- **Authorization decision:** the result of applying policy to a specific recovery operation.

### 11.3. Illustrating Boundaries in Server Logic

The following is pseudocode in Java syntax, not a complete implementation. Evidence objects and policy results must be created by trusted services; they are not boolean flags taken directly from a browser request.

~~~java
// Weak design: biographical facts decide permission to change MFA.
if (answersMatch(request.answers())) {
    disableMfa(account);
    issueFullSession(account);
}
~~~

A more appropriate boundary:

~~~java
RecoveryDecision evaluate(
        RecoveryCase recoveryCase,
        VerifiedEvidence evidence,
        RiskAssessment risk) {

    // Use only server-verified evidence.
    var admissible = evidence.excludingSecurityQuestions();

    if (!admissible.isBoundTo(
            recoveryCase.accountId(),
            recoveryCase.id(),
            recoveryCase.purpose())) {
        return RecoveryDecision.requireMoreEvidence();
    }

    // Policy depends on action: password reset differs from MFA replacement.
    if (!policy.meetsRequiredEvidence(recoveryCase, admissible)) {
        return RecoveryDecision.requireMoreEvidence();
    }

    if (risk.requiresReview()) {
        return RecoveryDecision.pendingReview();
    }

    // This is an authorization decision, not a login session.
    return RecoveryDecision.allowScopedRecovery();
}
~~~

The snippet only illustrates that security questions are not counted toward sufficient evidence for granting authority. Conditions regarding recency, expiration, independence of evidence, and account state still need to be enforced by their respective components.

Do not add a branch such as "if no methods remain, accept security answers" at the end of the function. That branch would restore the very bypass path that needs to be eliminated.

## 12. Single-Use Tokens and Sessions Must Hold Boundaries After Verification

A flow that no longer uses security questions can still be flawed if it grants overly broad authority after the verification step. In the module's illustrative design, when evidence meets requirements, the system grants authority only for the approved action.

For example, permission to set a new password does not implicitly include permission to change email, disable MFA, or add a passkey.

A recovery grant should be checked against at least the following attributes:

| Attribute | Purpose |
| --- | --- |
| Account and recovery case | Prevent using verification results from another account or case |
| Purpose and allowed action | Prevent using password reset authority to change MFA |
| Issued-at and expiration timestamps | Limit the time window for using the grant |
| Unconsumed state | Reject replay |
| Policy version or relevant security state | Invalidate old grants when account conditions change |

If a grant is represented by a random secret token, the token must be sufficiently unpredictable and protected in storage, transit, and logs. Consuming the grant and updating credentials require an atomic mechanism or equivalent concurrency control; two parallel requests must not use the same grant together.

Principles of secure random tokens, expiration, and single use are also listed by OWASP for password reset flows. See [OWASP Forgot Password: General Security Practices](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

For recovery after suspected compromise, the design must also handle sessions and remaining grants:

- Revoke sessions, refresh tokens, and old grants within the invalidation scope.
- Evaluate and revoke lost or suspected-compromised authentication methods; do not mechanically delete all methods.
- Force sign-in per policy after changes, rather than automatically issuing a full session from the legacy question branch.
- Notify via an appropriate registered channel, with a way to report unauthorized requests.
- Log the event, verification method, and decision; do not log answers, tokens, or recovery codes.

With self-contained access tokens, deleting the browser-side session does not automatically invalidate already-issued tokens. A mechanism to enforce revocation or limit validity duration appropriate to the architecture and operation risk is required.

## 13. End-to-End Example: Lost Phone with MFA

Lan signs in using a password and an OTP authenticator app on her phone. She has posted several pet photos and school details on her personal profile.

In the legacy design, a requester only needed to answer two questions correctly to change the password and disable MFA. Someone who knew enough of Lan's biography could bypass this branch without possessing her phone or recovery codes.

Hashing answers does not prevent that scenario: the requester is entering correct facts into a legitimate interface.

The alternative design handles the situation based on remaining evidence:

1. Lan reports a lost phone to open a recovery case; reporting does not yet alter MFA or lock the account.
2. The system requests the evidence combination defined by policy for MFA replacement, such as a valid recovery code alongside a remaining authentication method.
3. If requirements are not met, the case transitions to a controlled support process. Correct biographical facts do not substitute for missing evidence.
4. Once approved, the issued grant serves only to replace the MFA method within that case.
5. Upon completion, the system consumes the grant, handles the old method and sessions per policy, and sends appropriate notifications.

If Lan only remembers her pet's name and school, the system lacks sufficient basis to conclude she is the account owner. Inconvenience here reflects missing evidence, not a reason to create a weaker authentication branch.

## 14. Migrating Legacy Systems Without Opening New Bypasses

Retiring security questions requires looking at product, APIs, and operations together.

1. **Inventory every place that consumes answer results.** Include web, mobile apps, legacy APIs, admin tools, call centers, and support unit workflows.
2. **Stop new security question enrollments.** When users have a sufficiently trusted session, guide them to set up alternative recovery options. Adding or changing options must require appropriate re-authentication.
3. **Prepare paths for users who only have legacy questions.** Establish a support process with clear evidence criteria; do not require them to reuse biographical facts to validate a new option.
4. **Remove permissions granted from answers.** This must happen on the server side, including legacy API paths and support staff override privileges.
5. **Handle leftover data.** Delete answers and related data per retention policy, addressing logs and backups within their lifecycles; do not copy old values into support note fields.
6. **Monitor migration outcomes.** Observe users unable to complete flows, support requests, abuse signals, and takeover events. High completion rate alone does not prove the flow is secure.

Do not automatically remove MFA or change recovery channels for groups of users who find migration difficult. Those changes must be approved based on appropriate evidence just like other sensitive operations.

## 15. Scenarios to Verify the Design

This table describes expected outcomes for learners to evaluate a design; it is not a report of a system that has been implemented or tested.

| Scenario | Expected outcome |
| --- | --- |
| Requester knows all answers but lacks acceptable evidence | Cannot reset password, change MFA, add passkey, or obtain full session |
| Acquaintance knows extensive biography of account owner | Does not receive a support branch with lower evidence requirements |
| Creating multiple cases to retry the same account | Does not refresh the server-side attempt budget |
| Sending many failed requests targeting someone else | Does not automatically lock all valid sign-in methods of the victim |
| Has a password reset grant but submits an MFA change request | Rejected due to purpose mismatch |
| Sending two concurrent requests using one grant | Only one operation successfully consumes the grant |
| Reading support records or application logs | No answers, tokens, or recovery codes appear |
| Completing recovery after a compromise incident | Old sessions and grants within revocation scope no longer help the attacker return |
| Legitimate user forgets how an old answer was typed but has valid evidence | Not blocked solely because of security questions |
| Account never bound to a real-world identity | Does not arbitrarily accept new ID documents as proof of account ownership |

The key takeaway when evaluating any variant is: knowing information about the account owner does not mean controlling the account. A secure recovery flow must verify evidence commensurate with the action about to be authorized, while controlling abuse, single-use recovery grants, and post-change sessions.
