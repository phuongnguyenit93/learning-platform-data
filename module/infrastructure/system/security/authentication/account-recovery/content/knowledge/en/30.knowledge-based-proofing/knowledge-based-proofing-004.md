# Knowledge answer scoring

## 1. What does an answer score indicate in account recovery?

**Knowledge answer scoring** is the process of comparing answers against reference data and then expressing the degree of match according to a defined policy. In account recovery, the queried data may be information the user previously declared or past service-usage events.

Someone answering correctly is not necessarily the account holder. They may have read a compromised mailbox, an exposed invoice, or public profile data. Conversely, the account holder may misremember an old event. Therefore, a score describes **how well answers match reference data**, without itself proving identity or recovery authority.

For example, a user loses an MFA device and is asked a billing-history detail to help route handling. A weak system might reason "three out of four right allows registering a new MFA". A more cautious design keeps this result as a supplemental signal; replacing MFA still depends on independent recovery evidence and account policy.

Limits of the method must be established from the outset:

- NIST SP 800-63A-4 does not allow KBV or KBA for the **identity verification** step within the compliance scope of that document. [Source: NIST, Identity Verification Methods](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#identity-verification-methods).
- NIST still allows KBV as part of a fraud management program. This does not turn it into an accepted identity verification method. [Source: NIST, CSP Fraud Management](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#csp-fraud-management).
- OWASP recommends against using security questions as the sole mechanism to reset a password because answers can often be guessed or gathered. [Source: OWASP, Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#security-questions).

This lesson presents how to interpret and process knowledge scores in a system currently using that signal, including legacy systems. The weights, thresholds, and states below are illustrative design examples, not standard values prescribed by NIST or OWASP.

## 2. Separating three layers: comparison, aggregation, and decision

A controllable structure consists of three layers:

```mermaid
flowchart TD
    A[Answers in recovery attempt] --> B[Validate binding and input data]
    B --> C[Compare each answer on server]
    C --> D[Aggregate under fixed policy]
    D --> E[Scoped knowledge evidence]
    E --> F[Recovery decision engine]
    G[Independent recovery evidence] --> F
    H[Account state and risk] --> F
    F --> I[Permitted next step]
```

**The comparison layer** determines whether an answer matches a valid reference. It does not issue tokens or change MFA state on its own.

**The aggregation layer** applies weights, group caps, data completeness conditions, and policy version. It does not infer that a high score equals a verified identity.

**The decision layer** evaluates all required evidence and the authority of the requested operation. Changing a password, replacing MFA, and adding a passkey may have different requirements; do not use one general score to permit all of them by default.

Layer separation helps avoid a common bug: a function named `checkAnswers()` returning `true` and then being reused as the condition to grant a full login session.

## 3. Per-question comparison needs more states than right and wrong

A system storing only `correct = false` cannot distinguish a wrong answer from a case where the reference source failed.

| Per-question outcome | Meaning | How to treat during aggregation |
| --- | --- | --- |
| `MATCH` | Answer matches per defined rules | May earn points if the source is eligible |
| `NO_MATCH` | Valid reference exists, but answer does not match | Earns no points |
| `UNANSWERED` | User left blank or selected do not remember | Earns no points; do not shrink the denominator |
| `REFERENCE_UNAVAILABLE` | Needed reference could not be retrieved | No basis for comparison; do not attribute a wrong answer to the user |
| `INELIGIBLE_REFERENCE` | Reference does not meet trust or scope conditions | Do not use as supporting evidence |
| `INVALID_INPUT` | Input has wrong type or exceeds limits | Handle under input contract; do not count as a correct answer |

Technical failures such as a reference service timeout must be kept separate from user outcomes. If an attempt times out, do not record it as a wrong-answer event and feed it into a fraud-suspicion profile.

Conversely, do not turn `REFERENCE_UNAVAILABLE` into "drop this question and compute the percentage on remaining questions". That practice can give a weak answer set a higher score simply because the system lacked data.

Two points in time must be distinguished:

- **Before issuing the question set:** select only sources and questions that satisfy policy. If an eligible set cannot be built, route to another path.
- **After issuing the question set:** if a source becomes unavailable, retain version traces and return an inconclusive result or create a new attempt per procedure. Do not silently adjust the scoring scale.

## 4. Normalizing answers without overly expanding the accepted set

Normalization addresses representational differences, such as extra whitespace or equivalent Unicode forms. It should not arbitrarily turn a near-match answer into valid evidence.

| Data type | Rules that may fit when pre-defined | What to avoid |
| --- | --- | --- |
| Short text labels | Normalize Unicode and whitespace; explicitly define case sensitivity | Stripping all diacritics and special characters for every question type |
| Dates or months | Parse according to a clearly displayed format; match at the exact granularity asked | Guessing whether `03/04` means April 3 or March 4 |
| Historical amounts | Compare numeric value and currency unit with defined data types | Using binary floating point or loosely widening tolerance |
| Reference codes | Preserve characters and leading zeros if part of the identifier | Truncating to the last few characters while still awarding full points |
| List selections | Match the option ID belonging to the issued set | Trusting client-supplied labels or option indices |

If the question only asks for the **month** of an event, answering the month correctly is a full match under the question's contract. It is not partial credit for a question asking the full date.

In Vietnamese, stripping diacritics can collapse many distinct strings into one. For proper names or addresses, policy must specify accepted variants and their impact. Do not take a "text cleanup" function built for search and drop it straight into a verifier.

Fuzzy matching by character distance or using a language model to judge "the user's intent looks right" alters the accepted answer set. In account recovery, this flexibility can simultaneously increase guessability. If genuinely needed, define scope, version it, and review impact before use; do not enable it as a default UX enhancement.

The illustrative model in this lesson uses match or no-match after deterministic normalization, without partial credit.

## 5. Reference trustworthiness comes before point addition

An answer matching an untrustworthy reference perfectly is still weak evidence.

For example, someone holding a hijacked session might change the profile address and then initiate recovery. If the system immediately takes the new address as the ground-truth answer, that actor is being asked the exact information they just supplied.

Each reference should carry context for the decision:

- The data source and its relationship to the target account.
- When the event occurred and when the data was recorded.
- To what extent the requester or a suspected compromised session could alter the data.
- Why the source is accepted under the current policy version.
- Signs that the data was exposed or appeared in a suspected compromised channel.

Do not take answers or attachments just submitted in the request as the "reference answer" for that very request. Nor treat historical data as secret merely because it is old.

Questions can depend on one another: amount, invoice date, and plan name can all sit in the same email. Getting all three right may only prove the requester can read one email, not that they hold three independent sources of knowledge.

If the mailbox is suspected of compromise, questions drawing all answers from that mailbox should not be accumulated into strong evidence to recover MFA. Source trustworthiness needs to be able to block use of data rather than always translating into a small point deduction.

## 6. Group-capped scoring aggregation model

Counting correct answers is easy to understand but has drawbacks: guessable questions and less-exposed ones weigh equally; multiple questions about the same event can be double-counted.

An illustrative model can use weights and group caps.

Let:

- `m_i = 1` if question `i` matches an eligible reference; otherwise `m_i = 0`.
- `w_i` be the weight assigned by the server before receiving answers.
- `B_g` be the maximum points for group `g`.
- `S_g = min(B_g, sum of w_i × m_i in group g)`.
- `S = sum of S_g` and `W = sum of B_g` be the maximum points for the issued set.

When `W > 0`, the normalized score level can be expressed as `S / W`. Do not interpret it as the probability that the requester is the account holder.

Example of a hypothetical set:

| Group | Illustrative questions | Per-question weights | Group cap |
| --- | --- | --- | --- |
| A: a historical invoice | Amount and issue month | 20 and 10 | 20 |
| B: a historical shipping address | City and postal code | 5 and 5 | 10 |
| C: a historical subscription period | Start month and plan name | 15 and 5 | 20 |

The maximum score of the set is `W = 20 + 10 + 20 = 50`. Group A cannot receive 30 points simply because two fields of the same invoice both match.

This example illustrates the calculation; it does not recommend the facts above as strong enough secrets for account recovery. A real service may have to exclude an entire group if information is public, the source is exposed, or the requester can modify the data.

Group caps help limit accumulation, but do not prove groups are independent. If A, B, and C are all easy to retrieve from the same mailbox, placing them into three differently named groups does not create three authentication factors.

Constraints to uphold:

1. Never let the client submit weights, group caps, or total scores.
2. Never drop wrong questions and recompute the denominator.
3. Never change weights based on just-received answers to help that attempt pass a threshold.
4. Never use a large number of questions to infer entropy or identity assurance level.
5. If `W = 0` or the set is ineligible, do not compute a fallback ratio as passing.

## 7. Score, completeness, and threshold are three distinct quantities

Beyond `S`, the system needs to know whether enough reference data exists to interpret the score.

In the illustrative model, let `A` be the total potential points of still-valid and available references, applying the same group caps. Then `A / W` represents reference source completeness.

`A` is determined by source availability, not by whether the user answered. A user leaving a question blank does not make that question's reference source disappear.

Suppose an illustrative policy specifies:

- The question set has `W = 50` and does not change within the attempt.
- Only classify when all needed references remain eligible: `A = W`.
- Minimum supportive score is `S = 40`.
- At least two groups must earn points.
- The outcome is only a supplemental signal for routing; it does not grant recovery authority on its own.

| Scenario | Group scores A / B / C | Total S | Reference availability A | Interpretation |
| --- | --- | --- | --- | --- |
| All questions match | 20 / 10 / 20 | 50 | 50 | Supportive signal |
| Group B loses reference source | 20 / 0 / 20 | 40 | 40 | Inconclusive despite reaching 40 points |
| Only groups A and B have matching questions | 20 / 10 / 0 | 30 | 50 | Not enough supportive signal |
| Full sources, group B answered wrong | 20 / 0 / 20 | 40 | 50 | Supportive signal per illustrative threshold |

The symbol `A` for completeness is not the name of group A in the table. Clearer names can be used in code, such as `availableReferencePoints`.

Two rows share 40 points yet mean different things. One cannot be concluded because a source was missing; the other can be classified because all references were checked per policy.

An outcome of "not enough support" also does not mean "definitely an attacker". A legitimate user might misremember or lack corresponding data. Another recovery path suited to that case is needed.

## 8. Why 80% correct answers does not equal 80% trust

Percentage correct is a calculation over the question set. The probability that the requester is the account holder also depends at least on how questions were selected, the adversary's prior knowledge, exposed data, correlation among questions, and attack prevalence among requests.

A model returning `score = 0.8` may only mean "40 out of 50 points". Do not display or store it as `identityConfidence = 0.8` without a proper probability-calibration basis. Even a calibrated probabilistic model does not replace mandatory evidence requirements.

If tracking the signal's effectiveness, denominators must be clearly defined:

- **False support rate:** proportion of adversary-initiated requests classified as having a supportive signal.
- **Insufficient support rate for legitimate users:** proportion of legitimate requests classified as lacking sufficient support.
- **Inconclusive rate:** proportion unable to be classified due to sources, inputs, or technical conditions.
- **Final authorization risk:** depends on the rest of the recovery flow as well, and is not identical to the false support rate.

Looking solely at recovery completion count does not reveal scoring quality. A system may look very convenient because it accidentally lets many adversaries pass, or look low-incident because legitimate users cannot reach the end of the workflow.

Thresholds must also be tied to question and source versions. Changing a data source or normalization method can give the exact same number a different meaning than before. Do not carry over thresholds merely because the display scale remains 0 to 100.

## 9. Attempt budgets and feedback directly affect security

A sound per-attempt scoring rule can still be weak if unlimited tries are allowed or per-question correctness is disclosed.

Hypothetical math example: three independent multiple-choice questions, each with four equally likely options, requiring all three right. Random guessing on one attempt has probability `p = 1/64`. Allowing ten independent attempts with that same probability gives a chance of at least one hit equal to:

```text
1 - (1 - p)^10
= 1 - (63/64)^10
≈ 14.6%
```

This is only a simple model to show the effect of attempt count. In reality, answers are rarely uniform and adversaries can learn from feedback; do not treat 14.6% as a measurement of a real system.

To avoid building an answer-probing oracle:

- Do not return "question 1 right, question 2 wrong" or detailed scores to unverified users.
- Do not let a user repeatedly edit one question after knowing the remaining ones are right.
- Do not let creating a new case or switching devices automatically refresh the full attempt budget.
- Distinguish replaying the exact same request from submitting a new set of answers.
- Limit and record attempts by target account, case, and appropriate anti-abuse dimensions.

Response latency and error branches can also become signals. Avoid short-circuiting on the first wrong answer and returning noticeably faster than when multiple answers match. There is no need to claim the entire service runs in constant time; the goal is to avoid easily exploitable differences at the protocol and processing level.

Quotas must protect the recovery flow without creating an external account-lockout tool. An outsider guessing wrong should not by default invalidate all valid sessions of the account holder. The knowledge branch can be paused or routed to support instead of locking the entire account.

## 10. Server-side classification example

The server should bind the relationship among case, question set, and policy prior to scoring:

```json
{
  "caseId": "recovery_example",
  "attemptId": "knowledge_attempt_example",
  "questionSetId": "question_set_example",
  "policyVersion": "knowledge-scoring-v2",
  "referenceSnapshotId": "reference_snapshot_example",
  "purpose": "ACCOUNT_RECOVERY_SUPPLEMENTAL_SIGNAL",
  "maxPoints": 50
}
```

Answers are bound to server-generated identifiers. The client must not assert a different `referenceSnapshotId` to pick easier answers, or replay a score result from an earlier attempt onto a new case.

The snippet below is **Java-syntax pseudocode**, illustrating only classification after the server has verified submission authorization, binding, expiration, attempt budget, question set, and references. The data types are illustrative models, not a library API.

```java
enum KnowledgeSignal {
    SUPPORTIVE,
    NOT_SUPPORTIVE,
    INCONCLUSIVE
}

KnowledgeSignal classify(
        ServerScoredSummary summary,
        ScoringPolicy policy) {

    // Summary is produced by the server scorer, never accepted from a browser.
    if (!summary.policyVersion().equals(policy.version())
            || summary.maxPoints() != policy.maxPoints()
            || summary.maxPoints() <= 0
            || summary.points() < 0
            || summary.points() > summary.maxPoints()) {
        throw new IllegalStateException("Invalid scoring summary");
    }

    if (summary.hasTechnicalError()
            || summary.hasIneligibleReference()
            || summary.availableReferencePoints() != summary.maxPoints()) {
        return KnowledgeSignal.INCONCLUSIVE;
    }

    if (summary.points() < policy.minimumSupportingPoints()
            || summary.groupsWithCredit()
                < policy.minimumGroupsWithCredit()) {
        return KnowledgeSignal.NOT_SUPPORTIVE;
    }

    return KnowledgeSignal.SUPPORTIVE;
}
```

The classification function does not verify answers directly and does not issue access tokens. Another scoring layer must ensure each question appears only once, belongs to the issued set, has a valid comparison result, and is aggregated according to group caps. Incomplete or inconsistent summaries must be rejected before use.

When persisting an attempt outcome, attempt budget and state must be updated via a transaction or equivalent synchronization mechanism. Two concurrent requests must not both consume the "last attempt" and both proceed as if quota remained.

A resent request with the same idempotency key and the same payload may receive the stored result. If the same key carries different answers, do not treat it as a technical retry. Each genuinely new answer set must be processed against the current attempt budget.

For an already-applied attempt or closed case, do not re-score under a new policy version and inadvertently reopen privileges. Historical records must preserve the version used at decision time.

## 11. Protecting answers and explanation records

Knowledge answers often contain personal data or service-usage history. Logging full contents to "make scores easy to explain" can create a fresh stash of answers for future takeovers.

An audit/trace record may retain:

- Case, attempt, question-set, and policy-version IDs.
- Reference source or snapshot ID, rather than full personal data.
- Normalized per-question outcomes at the status-code level.
- Per-group points, total points, completeness level, and classification reason.
- Receipt timestamp, consumed attempt count, and related decision ID.

Do not place ground-truth answers, raw answers, or recovery tokens into URLs, analytics, error messages, or ordinary support logs.

Storing a simple hash does not on its own protect low-cardinality answers like city names or months. Anyone reading the data can test a small value set. On the other hand, systems that must compute amounts or dates from business data may need a different storage model than checking a user-set secret.

Therefore, storage design must distinguish business data, secret answers, and scoring results. Apply storage minimization, appropriate cryptographic protection, access separation, and purpose-bound retention limits. Do not call every answer "encrypted" merely because it was hashed.

Support staff may need to see routing reasons without necessarily seeing every ground-truth answer. Where classification overrides exist, scope of authority, reason, and decision trail must be explicit; do not turn support into a path that bypasses independent evidence.

## 12. Placing the scoring result in the right spot in the recovery flow

A `SUPPORTIVE` result in this model can help select the next step or supplement fraud handling. It does not mean `RECOVERY_APPROVED`.

When a user loses a password, MFA, or passkey, the overall decision engine still must determine permitted recovery methods and corresponding evidence. There may be pre-issued recovery codes, another usable authenticator, or another verification workflow appropriate to the service. The strength of each method must be evaluated relative to the operation to be authorized.

If both knowledge evidence and another step draw from the same compromised mailbox, do not treat them as two independent sources. Likewise, a password plus security questions still both rely on something the user knows; step count alone does not create multifactor authentication.

Authority issued to complete recovery should have narrow scope, expiration, and proper replay protection. Updating MFA or passkeys must also follow policies for notifications, handling old sessions, and sensitive actions. Do not issue a full login session merely because a scoring function returned a high score.

Three scenarios illustrate those limits:

**High score but exposed source:** check whether the source can still be used. Raising the threshold from 80 to 90 does not fix a question set where the adversary knows every answer.

**Low score from forgetting history:** do not conclude fraud for certain. Switch to another appropriate method rather than arbitrarily asking more personal facts.

**Sufficient score but missing mandatory recovery evidence:** hold the case at the step requiring additional evidence. Do not let knowledge points compensate for a policy-required condition.

Scoring is useful when it faithfully reflects data quality, preserves uncertainty, and produces a bounded signal. Account recovery safety depends on how that signal is used across the entire decision chain.
