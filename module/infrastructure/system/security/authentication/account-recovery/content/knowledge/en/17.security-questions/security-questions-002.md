# Guessability Analysis of Security Question Answers

## 1. Why a Correct Answer Does Not Necessarily Prove the True Account Owner

In the **Security Questions** chapter, answer guessability is one of the risks that determines how far security questions can be used. Questions like "Where were you born?" or "What was the name of your first school?" typically rely on personal information. Users may remember them, but others can also know, find, or guess that information.

**An answer that is hard for a stranger to think of is not necessarily hard to guess for someone targeting a specific account.** Security level must be evaluated based on what the attacker knows, how the system accepts answers, and the actual number of attempt opportunities.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the consequence of concern is not merely one answer being guessed. One must examine whether answering correctly allows resetting a password, bypassing MFA, registering a new passkey, changing a recovery channel, or creating a login session. If an easily guessed answer can open the path to those operations, it becomes a weakness across the entire recovery flow.

This lesson explains how to:

- Distinguish the number of possible answers from the probability that an attacker guesses correctly.
- Evaluate answer distributions, public information, and correlations across multiple questions.
- Account for normalization rules, attempt limits, and different recovery channels.
- Design an explainable evaluation without collecting unnecessary personal data.
- Translate analysis results into security decisions for the account recovery flow.

All numbers in this lesson are **synthetic data to illustrate the methodology**, not actual user statistics or acceptance thresholds for a product.

## 2. Identifying Guessers and Their Objectives

### 2.1. Adversaries Have Different Amounts of Information

| Adversary | Information they may have | Impact on guessing |
|---|---|---|
| Mass attacker | Question type and common answers in a population | Prioritizes frequent answers rather than trying all answers uniformly |
| Targeted attacker on one account | Public profiles, locality, organizations, career traces | Narrows and re-ranks the candidate set suited to the victim |
| Acquaintance of account owner | Family relationships, schools, nicknames, or life events | May already know the answer without technical probing |
| Adversary with leaked data | Personal data or answers from another system | May reuse information or infer an equivalent answer |
| Adversary with partial access | Login session, email, or a recovery step | May see hints, questions, or use more attempt paths than expected |

Do not treat difficulty for a mass attacker as a guarantee for an account under targeted attack. Biographical answers also cannot easily be "revoked" the way a random recovery code is replaced: a user cannot change their actual birthplace just because data leaked.

### 2.2. Distinguishing Online Guessing and Offline Cracking

**Online guessing** occurs when an adversary submits answers to the service. Risk depends on actual attempt limits, server responses, ability to open multiple sessions, and whether channels share an attempt budget.

**Offline cracking** occurs when an adversary holds leaked verification data and can test candidates on their own resources. API rate limits do not stop this type of search. How the secret is stored and the inherent unpredictability of the answer both play a role.

Do not infer that a mechanism is safe offline just because the system allows few online attempts. Conversely, carefully hashing answers does not stop an acquaintance from entering the right answer on the first try.

### 2.3. Defining the Winning Condition

Before measuring, write down clearly what happens after a correct answer:

```text
Correct answer
    -> only completes one step insufficient for recovery?
    -> receives a password reset token?
    -> allowed to bypass MFA?
    -> allowed to replace a passkey or recovery channel?
    -> granted a session with authority to change credentials?
```

The probability of answering correctly is one component of risk, not directly synonymous with the probability of account takeover. However, if a correct answer is the sole condition for performing a sensitive operation, the two outcomes can sit very close together in business flow terms.

## 3. The Answer Space Is Not a Probability Distribution

A question may have thousands of linguistically valid answers, yet most users may concentrate on a small group. An attacker does not need to pick uniformly at random across that entire space.

The following signs are not enough to conclude an answer is strong:

- Having many characters or many words.
- Accepting diacritics, uppercase letters, and punctuation.
- There being many places, personal names, or events in the world.
- An answer appearing only once in a small data sample.
- The account owner assuming "surely nobody knows."

For example, a long place name might appear verbatim on a public profile. A short randomly generated answer can be far harder to guess. Length is only meaningful when tied to how the value is generated and its actual distribution.

If there are `N` answers and they truly have equal probability, the probability of guessing correctly in one try is `1/N`. But that is a **uniform distribution assumption**, not a consequence of counting `N` distinct strings.

Therefore, reporting "the question has 100 answers so it has about 6.64 bits" is only true in that uniform model. This figure must not be assigned to personal answer data without checking the distribution and the information an adversary holds.

## 4. Guessing Probability Model

### 4.1. Probability Must Be Conditioned on Adversary Information

Notation:

- `Q`: the question presented.
- `A`: the account owner's answer.
- `X`: information the adversary already knows, including hints provided by the system.
- `N(A)`: the answer after the system's official normalization rule.
- `c`: an accepted normalized value.

The distribution to evaluate is:

```text
p(c | Q, X) = P(N(A) = c | Q, X)
```

This is not just the distribution across all users. When `X` changes, the most likely answer and the guessing order can also change.

Suppose normalized values are ordered by decreasing probability:

```text
p1 >= p2 >= ... >= pm
```

For a fixed answer, with no additional hints during attempts and each attempt testing a distinct normalized value, the best probability after at most `k` attempts is:

```text
P_guess(k | Q, X) = p1 + p2 + ... + p_min(k,m)
```

This is the cumulative probability of the most guessable answers. Do not use the formula `1 - (1 - p1)^k` for this model: attempts are not independent trials with the same probability `p1` on freshly drawn random answers. The adversary is sequentially guessing a single fixed answer.

### 4.2. What Does Min-Entropy Tell Us?

A useful quantity to express the best single guess is:

```text
H_inf(Q, X) = -log2(max_c p(c | Q, X))
```

If the most guessable answer has probability `0.25`, min-entropy in that context is `2 bits`. This metric speaks to the risk of the optimal first guess, not that four tries guarantee success.

Min-entropy also does not replace the `P_guess(k)` curve. Two distributions with the same most common answer can still differ substantially at the second, third, or tenth attempt.

Shannon entropy describes a different property of a distribution. Do not take average entropy or character count as proof that attackers are stopped within the first few guesses. For account recovery, success probability within the actual attempt budget usually translates into decisions more readily.

## 5. Calculation Example on Synthetic Data

Suppose we have a synthetic set of 1,000 normalized answers for the same question. There are 100 distinct values, with the most common group as follows:

| Synthetic value | Occurrences | Probability | Cumulative probability |
|---|---:|---:|---:|
| Answer A | 260 | 26% | 26% |
| Answer B | 190 | 19% | 45% |
| Answer C | 120 | 12% | 57% |
| Answer D | 80 | 8% | 65% |
| Answer E | 50 | 5% | 70% |
| Remaining 95 values | 300 | 30% total | 100% when exhausted |

From this table:

```text
P_guess(1) = 260 / 1000 = 26%
P_guess(3) = (260 + 190 + 120) / 1000 = 57%
P_guess(5) = (260 + 190 + 120 + 80 + 50) / 1000 = 70%

H_inf = -log2(0.26) ≈ 1.94 bits
```

If an evaluator wrongly assumes the 100 values are equally likely, they will predict three attempts have only `3/100 = 3%` success probability. In the synthetic data, the result is `57%`. Limiting to three attempts still helps, but does not turn an overly guessable answer into a strong secret.

If this mechanism is a direct recovery gate, the 57% figure in the synthetic model is a warning about the design itself, not merely a reason to reduce from three attempts to two.

Also avoid the reverse misinterpretation that every security question has these exact rates. They merely illustrate how counting distinct values can severely skew an evaluation.

## 6. Public Information and Multiple Questions Can Increase Risk

### 6.1. System-Wide Distributions Can Mask an Easily Guessed Target

Suppose in a synthetic model, the top answer system-wide has a 26% probability. For an account whose relevant information has been made public, an adversary model might assign up to 85% to a specific answer.

Those two values do not contradict each other. They correspond to two different information sets `X`. One cannot use the system average to assert that the second account carries only a 26% risk.

Sources that shift the distribution can include published information, leaked data, acquaintance knowledge, and hints from the interface itself. Collecting real people's data is unnecessary to demonstrate that these types of information can break the assumption that "only the account owner knows."

The evaluation process should build adversary scenarios with varying information levels on synthetic data or data authorized for use. That a piece of information does not appear in an evaluator's search does not prove no adversary knows it.

### 6.2. Multiple Questions Are Not Automatically Independent

Suppose the system requires two answers to both be correct. Marginal probabilities may only be multiplied when there is justification for an appropriate independence assumption. The general formula is:

```text
P(A1 = a1, A2 = a2 | X)
    = P(A1 = a1 | X) * P(A2 = a2 | A1 = a1, X)
```

For example, place of residence and school attended may be related. Knowing the first answer can substantially narrow the second answer. An acquaintance or a public profile can also provide both simultaneously.

The "both correct" condition must be analyzed over answer pairs and the actual attempt protocol. If the interface reports individually which question is correct, the adversary can learn piece by piece and proceed; the outcome no longer resembles an opaque test returning only true or false for the whole pair.

### 6.3. OR Logic Can Open Weaker Paths

If answering **one of several questions** correctly is enough, the adversary can choose the easiest question or try multiple paths. Similarly, a system offering "MFA or security questions" does not force the adversary through MFA when the question path is easier.

Do not take the probability of the strongest path to represent the entire flow. Map out alternative paths and determine the minimum conditions under which an unauthorized person can still get through.

```mermaid
flowchart TD
    A[Account recovery request] --> B{What alternative paths exist?}
    B --> C[Verify with registered method]
    B --> D[Answer security questions]
    B --> E[Support or other verification process]
    C --> F{Sufficient evidence per policy?}
    D --> G{What permission does a correct answer grant?}
    E --> F
    G --> H[Assess risk of bypassing strong methods]
    F --> I[Grant only appropriately scoped recovery authority]
    H --> I
```

## 7. Normalization and Matching Directly Affect Guessability

### 7.1. One Guess Can Represent Many Input Strings

Suppose the system strips punctuation, collapses whitespace, and is case-insensitive. Many user input strings can become the same verification value. The probability of that equivalence class is the sum of probabilities of the merged forms:

```text
P(N(A) = c | Q, X)
    = sum of P(A = a | Q, X) over all a with N(a) = c
```

Counting variants before normalization makes the answer space look larger than what the system actually distinguishes. A many-to-one normalization rule creates no extra secret; it can allow one guess to cover multiple spellings.

For Vietnamese, distinguish among the following operations:

- Normalizing Unicode representations, such as to a consistent form.
- Being case-sensitive or case-insensitive.
- Handling leading and trailing whitespace.
- Stripping tone marks or replacing accented characters with unaccented ones.
- Mapping abbreviations, nicknames, and semantic variants.

They have different impacts. Unicode normalization is not synonymous with stripping Vietnamese diacritics. Do not merge strings by default merely because they look similar or to increase user success rates.

Rules must be explicitly designed and applied consistently during registration, verification, and analysis. Do not treat keeping normalization rules secret as a layer of defense.

### 7.2. Approximate Matching Requires a Different Model

If the system accepts approximate answers, one guess `g` may be accepted for a set of answers `B(g)`. These sets may overlap and are no longer disjoint equivalence classes.

Then the success probability of a sequence of guesses is:

```text
P_success(g1, ..., gk | Q, X)
    = P(A in union of B(g1), ..., B(gk) | Q, X)
```

Do not directly add the probabilities of individual sets if they overlap. Also do not assume picking the most common strings is the best strategy: a string accepted for many variants might cover a larger probability region.

For sensitive recovery flows, "approximate" matching mechanisms easily expand the range of successful guesses beyond expectations. Evaluate them separately rather than silently enabling them as a UI improvement.

## 8. Attempt Budgets Must Be Calculated Across the Entire Flow

### 8.1. Three Attempts on One Screen May Not Be Three Real Attempts

A limit placed only in the UI has no effect on clients sending requests directly. Even server-side limits can be misunderstood if the counting scope is too narrow.

Questions to clarify:

- Does opening a new recovery session reset the attempt count?
- Does changing browser, IP address, or device create a new budget?
- Do web, mobile apps, and support teams share the same policy?
- Can the user change questions to get more chances?
- How is a request containing multiple answers counted?
- Does restarting after token expiration create unlimited attempt chains?

The number `k` in calculations must reflect the number of attempts an adversary can perform within the stated time window and conditions. If limits apply only per session while sessions can be created arbitrarily, do not report `k = 3` for the entire account.

### 8.2. Rate Limiting Does Not Fix a Known Answer

If an adversary already knows the answer, one attempt may be enough. Attempt limits reduce brute-force guessing but do not turn biographical information into evidence possessed only by the account owner.

Attempt budgets must be enforced on the server side and coordinated per account, recovery workflow, and appropriate abuse signals. IP limiting can assist but is insufficient against multiple access sources, and shared networks must also be considered.

Do not design permanent lockouts solely because of failed requests that outsiders can deliberately trigger. Balance brute-force resistance with the account owner's ability to continue recovery through a controlled path.

### 8.3. Feedback Is Also Information

Do not return hints such as "right name but wrong spelling," "the first question was right," or part of a stored answer if those hints allow the adversary to narrow the search space. Response content, error codes, and processing time differences must be examined in protocol design.

If a token is issued after completing the check step, the token needs an appropriate expiration, action scope, and single-use mechanism. Do not let the client submit a `securityQuestionPassed = true` flag as evidence. Still, good token protection does not fix the fact that an easily guessed answer was enough to obtain that token.

## 9. Evaluation Process Without Turning Analysis Into Secret Harvesting

### 9.1. Start from Granted Authority, Not from Answer Lists

First, map the flow: at which step do questions appear, who selects the questions, what authority does a correct answer unlock, and what alternative paths exist. If a correct answer alone allows bypassing a strong factor, there is already reason to re-evaluate the design without collecting all real answers.

Next, define adversary assumptions and attempt budgets. A good conclusion takes the form "under this model, with this type of information, and at most this many attempts," rather than "this question is safe."

### 9.2. Use Appropriate and Minimal Data

Prefer synthetic data to test methodology, protocol, and normalization effects. If empirical evaluation is needed, use only data authorized for processing for that purpose, with clear scope, access controls, and retention limits.

Do not ask users or staff to submit active answers into spreadsheets, support tickets, or logs for analysis. Do not create an additional store of plaintext answers just to measure frequencies. Hashes of low-entropy answers do not automatically become harmless data either: they can still be searched with candidate sets.

If the system only has one-way verification data, do not try to "decrypt it for statistics." Question structure, threat models, and tests can be evaluated on synthetic data or other permitted datasets. Lack of metrics is neither a reason to assume safety nor a reason to collect additional sensitive information on your own.

### 9.3. Separate Strategy-Building Data from Evaluation Data

If you rank common answers and measure results on the same sample, the result only describes optimal coverage of that exact sample. It does not prove an adversary can achieve the same rate on unseen users.

To simulate generalization, build the guessing order from one set and evaluate on an appropriately separated set. Avoid letting data from the same person or information directly revealing evaluation answers leak into the model-building set beyond what the adversary scenario allows.

For targeted models, information `X` must be available prior to guessing. Do not use the target answer itself as a feature and then report high guessability.

### 9.4. Account for Uncertainty and High-Risk Groups

Reports should state sample size, timing, sampling method, missing-data rate, group sizes, and generalization limits. With empirical numbers, present appropriate uncertainty rather than just a percentage with many decimal places.

A small sample showing no repeated answers is not enough to prove high entropy. A sample consisting only of people who still remember their answers can also miss groups prone to lockout, skewing usability results.

Do not look only at the system-wide average. Consider groups with relevant information publicly available, targeted individuals, and contextually guessable questions. At the same time, avoid putting overly small group details into reports where personal information could be inferred.

## 10. Pseudocode for Computing Metrics on Synthetic Data

The snippet below illustrates in-sample computation for one question with exact matching after normalization. It sends no login requests, probes no real accounts, and reads no production data.

```text
analyzeSyntheticAnswers(syntheticAnswers, attemptBudgets):
    require(syntheticAnswers is not empty)
    counts = emptyMap()

    for answer in syntheticAnswers:
        canonical = normalizeExactlyAsDesigned(answer)
        counts[canonical] += 1

    frequencies = sortDescending(counts.values)
    total = size(syntheticAnswers)
    probabilities = [frequency / total for frequency in frequencies]

    report = emptyMap()
    report["distinctCanonicalAnswers"] = size(counts)
    report["topOneSuccess"] = probabilities[0]
    report["minEntropyInSample"] = -log2(probabilities[0])

    for k in attemptBudgets:
        require(k >= 0)
        covered = sum(first min(k, size(frequencies)) frequencies)
        report["topKSuccess", k] = covered / total

    return report without plaintextAnswers or answerLabels
```

The output of this snippet is a **property of the synthetic dataset**, not an estimate of effectiveness on an independent set. The normalization function must reflect the exact rule under evaluation, without merging extra answers to obtain convenient results.

A split-dataset evaluation has a different form:

```text
guessOrder = learnRanking(authorizedTrainingData, allowedAttackerContext)

for k in attemptBudgets:
    successes = 0
    for testCase in separateEvaluationData:
        guesses = chooseFirstKGuesses(guessOrder, testCase.allowedContext, k)
        if acceptedByDesignedMatcher(testCase.answer, guesses):
            successes += 1

    report successRate = successes / numberOfEvaluationCases
```

If the matcher allows approximate matching, `acceptedByDesignedMatcher` must simulate the exact acceptance set and overlap. Do not apply normalized-value frequency tables directly to a different mechanism.

Outputs should be aggregate figures sufficient for decision-making. Do not include real answers, account identifiers, or information enabling user re-identification in metric reports.

## 11. What Are the Limits of Secure Storage?

If a legacy system still needs to verify answers, protect the data like a sensitive secret. Do not store plaintext answers for support staff to read back. Use a verification mechanism suited to low-entropy secrets, unique salts, and carefully chosen computational cost; if using an additional server-side key, manage the key separately with a lifecycle plan.

Do not invent a new hashing algorithm. Verification cost must also be paired with resource limits so that wrong requests do not become a way to overload the service.

However, defense layers have different scopes:

| Measure | Which risk does it reduce? | What does it not solve? |
|---|---|---|
| Unique salt per record | Reduces precomputation advantage and direct cross-record comparison | An individual answer can still fall within a guessable set |
| Derivation mechanism with appropriate cost | Increases offline testing cost if verification data leaks | Someone who already knows the answer still answers right away |
| Separately managed additional secret key | Can add protection if only part of storage is exposed | Does not save cases where both key and data are compromised or online guessing paths are too weak |
| Server-side attempt limiting | Restricts online guessing within enforcement scope | Does not turn a public answer into a secret |
| Masking answers in the UI | Reduces direct on-screen exposure | Does not change information already known by others |

Do not interpret "hashed" as "unguessable." For inherently low-probability-space answers, good storage raises attack cost without creating additional entropy for the answer.

## 12. Turning Results Into Recovery Policy

### 12.1. Do Not Use Biographical Information as a Standalone Gate to Replace Strong Factors

If analysis shows answers can be easily known or guessed, do not allow answering correctly alone to permit resetting passwords, removing MFA, registering new methods, or issuing a session with authority to do those things.

In a modern system, prioritize mechanisms designed to prove possession, such as an available registered method, controlled single-use random recovery codes, or an appropriate recovery verification process when all factors are lost. Each option still needs protection under its own threat model; for example, a leaked recovery code can also be abused.

If only easily known information remains, no new biographical question can automatically fill that identity verification gap. Accept transitioning to a controlled recovery process or denying an action with insufficient evidence.

### 12.2. Measures to Increase Difficulty May Only Change How Failure Occurs

| Adjustment | Remaining issue to evaluate |
|---|---|
| Require longer answers | Long answers can still be public or common |
| Add a second question | Answers may be correlated or leaked together |
| Let users write their own questions | Questions may contain hints, obvious answers, or expose personal data |
| Block common answers at registration | Does not prevent acquaintances from knowing the answer or later leaks; may make chosen answers hard to remember |
| Reduce attempt count | Reduces brute force but does not stop a single high-probability guess |
| Allow approximate answers | May increase legitimate user success rate while simultaneously expanding successful guess coverage |
| Require fake answers | Loses biographical memorability, becoming an extra secret to store and manage |

If a user generates a random fake answer and saves it in a secrets vault, the unpredictability comes from that random secret, not from the question's meaning. Vault accessibility during recovery and circular dependency risks must be evaluated; do not treat this option as a reason to keep a weak recovery door open for all users.

### 12.3. Do Not Automatically Assign Risk Weight to a Correct Answer

A system might want to keep questions as an auxiliary signal. Do not assume a correct answer is always a positive signal: an attacker may know the answer, while the account owner may forget how it was typed.

Use a signal only when there is evidence of discriminative value in the specific context and privacy risks have been assessed. If there is no verified value, eliminating answer collection may be the more appropriate decision.

Even if used as a signal, do not let it silently cross thresholds and replace mandatory evidence for a sensitive operation.

## 13. Hypothetical Practical Scenario: Recovery Path Weakens MFA

A learning platform requires a password and MFA at sign-in. Users who lose their phone can choose "Answer security questions," with up to three attempts per recovery session. Answering correctly yields a token to disable MFA and reset the password.

The original design team assumed there were 100 distinct answers, so three attempts corresponded to roughly 3% success. Re-evaluation uncovered three independent issues:

1. Synthetic data used to test the distribution had the top three answers covering 57%, showing the uniform assumption could not be applied merely from the count of distinct values.
2. Creating a new recovery session reset the counter. Three attempts was a per-session limit, not an adversary's budget against the account.
3. For people whose relevant information is public, an adversary might not need many tries. The recovery path directly bypassed MFA's protective intent.

There is no need to combine the three issues into a single percentage to conclude the design must change. Each issue breaks an assumption that had been used to grant recovery authority.

Appropriate remediation includes:

- Removing the ability to use answers alone to receive permission to disable MFA or reset all credentials.
- Directing users who still have a registered method or valid recovery code to the corresponding flow.
- Using a controlled verification process for users who lost all factors, rather than opening additional biographical questions.
- Fixing counters and protocol protections at the actual scope during the transition period.
- Reviewing recovery tokens, sessions, and factor changes originating from the legacy flow based on risk; fixing questions alone does not automatically revoke already-issued grants.

During migration, prepare alternative access paths before disabling a mechanism users currently depend on. The need to avoid lockouts does not mean continuing to treat weak answers as sufficient evidence; it requires a clear migration plan.

## 14. Analysis and Design Verification Scenarios

| Scenario | Condition to confirm |
|---|---|
| 100 distinct values exist but distribution is skewed | Do not use `1/100` as first-guess probability without a uniform justification |
| Three common answers cover 57% in synthetic sample | Top-3 calculation reflects the sample's 57%, not replaced by 3% |
| An answer appears only once in a small sample | Do not immediately conclude the answer has high out-of-sample entropy |
| Relevant info is already public for an account | Conditional evaluation scenario exists, not only system-wide average |
| Two questions relate to the same life stage | Do not assume independence or multiply marginal probabilities |
| System reports individually which question was right | Model reflects adversary's ability to learn incrementally |
| Normalization merges multiple spellings | Distribution is computed over actual accepted classes |
| Approximate matching creates overlapping acceptance sets | Probability of the union of sets is computed without double counting |
| Opening new session, changing IP, or using another channel | No way to inadvertently obtain an unlimited attempt budget |
| Adversary already knows the exact answer | Do not treat a one-attempt limit as an identity verification solution |
| Answers are hashed and salted | Low-entropy and offline guessing risks are still assessed |
| Ranking evaluated on the same data used for training | Clearly reported as an in-sample result, not proving generalization |
| Lack of authorized real-world data | Do not arbitrarily collect more secrets or assume safety by default |
| User lost password, MFA, and all recovery codes | Do not use a weak biographical answer to fill the entire evidence gap |
| Tokens already issued from legacy flow | Separate revocation and authority-limiting policy exists, not just changing the question UI |

These scenarios are behavioral criteria for implementers to verify; they are not test results of a specific system.

## 15. Recording Conclusions for an Existing Question

A useful conclusion needs to tie guessability to the authority the system intends to grant. The following template can be used when evaluating a specific question:

```text
Question or question group:
Authority granted after answering correctly:
Alternative paths leading to that same authority:

Adversary model and assumed known information:
Normalization or matching rules:
Attempt budget and enforcement scope:
Authorized data sources:

P_guess(1), P_guess(k) in the stated model:
Conditional assessment for easily exposed targets:
Uncertainty and areas lacking evidence:

Decision to use, restrict, or remove:
Other mandatory evidence for sensitive operations:
Migration plan and handling of granted authority:
```

If an answer can be known by others or guessed with high probability, the conclusion must reflect that limitation in authorization decisions. The fact that a user remembers a piece of information about themselves does not mean only they have that information; recovery flows need evidence commensurate with the consequence of handing back control of an account.
