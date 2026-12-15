# Knowledge-Based Verification

## 1. What is Knowledge-Based Verification?

**Knowledge-based verification (KBV)** is a method of checking whether a person knows information presumed to be known only by someone associated with an identity. In a remote identity proofing workflow, the system can ask questions based on a record previously gathered by a trusted data source, then compare the answers against that record.

For example, a service provider wants to verify that a person requesting to open an account is connected to the claimed identity profile. The system may ask them to select a piece of information among options generated from verified historical data. If the answer matches, it serves as a supporting signal in the verification process.

However, **knowing personal information is not equivalent to definitively proving identity**. Data may have been leaked, shared within a family, published online, or guessed. KBV only indicates the respondent likely knows the queried information; it does not by itself prove the person is the lawful subject of the profile.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, KBV must be understood within the context of identity proofing: the system must assess data sources, question reliability, information disclosure risks, record discrepancies, and the consequences of false acceptance.

## 2. Distinguishing Identity Proofing, Authentication, and KBV

Three concepts are frequently conflated:

| Concept | Objective | Example |
| --- | --- | --- |
| **Identity proofing** | Collect and evaluate evidence to establish an identity at a specific assurance level. | Checking documents, matching data with authoritative sources, verifying the person present. |
| **Authentication** | Verify the current user controls the credential registered to the account. | Passkey signing a challenge, password and MFA. |
| **Knowledge-based verification** | Check whether the respondent knows certain information linked to a profile. | Answering questions generated from existing historical data. |

KBV can serve as one signal in identity proofing or in certain account-support workflows. It does not replace document verification, data-source verification, credential-control checks, or login session authentication.

Someone may know an old address or transaction details of another person because they are a relative, coworker, support agent, or purchased leaked data. That does not prove they are the rightful owner. Conversely, the real subject may not accurately remember old data or the source data may be wrong, causing a mismatch.

## 3. Types of Knowledge-Based Verification

### 3.1. Static KBA

**Static knowledge-based authentication/verification** uses pre-established questions and answers, typically chosen or declared by the user during account creation.

Typical examples in legacy systems involve birthplace, school name, relative's name, or a personal event. Such information often appears on social media, in public records, in data breaches, or is known by acquaintances.

Key risks:

- Answers often have low entropy or can be guessed.
- Users tend to choose answers that are easy to remember and also easy to find.
- The same answer may be reused across multiple services.
- Answers become inaccurate over time or users forget them.
- If the database stores answers in readable form, a data breach exposes an additional store of weak secrets.

Static KBA should not be treated as a strong authentication factor or the sole means to recover a sensitive account.

### 3.2. Dynamic KBA

**Dynamic knowledge-based verification** generates questions at verification time from data existing in one or more sources, such as historical records, financial records, or authoritative provider records.

The system typically presents multiple choices, where only one choice matches the record. The respondent must pick the accurate item they are expected to know.

Dynamic KBA avoids having users pick weak answers upfront, but does not solve the fundamental problem: source data can be leaked, wrong, stale, or shared. Multiple-choice options also reduce the guessing space compared to open-ended answers.

### 3.3. Comparison

| Criterion | Static KBA | Dynamic KBA |
| --- | --- | --- |
| Question source | Pre-declared or chosen by the user. | Generated from existing data records. |
| Experience | May feel familiar but easy to forget. | Can feel surprising and confusing if data is stale. |
| Guessing risk | Answers are often easy to guess or look up. | Depends on quality, secrecy, and coverage of the data source. |
| Exposure risk | Answers can leak from the storing service. | Source data can leak from providers or public records. |
| Accuracy | Depends on registered answers and recall. | Depends on freshness, accuracy, and profile linkage. |
| Appropriate role | Low-risk secondary signal; never use as the sole strong control. | Secondary signal in a risk-assessed proofing workflow. |

## 4. Dynamic KBV Flow

An illustrative flow:

~~~mermaid
sequenceDiagram
    participant U as Claimant
    participant P as Proofing service
    participant D as Data source
    participant R as Risk / policy engine
    U->>P: Provide identity info to check
    P->>D: Query data for permitted purpose
    D-->>P: Record and data-quality metadata
    P->>R: Assess suitability of data for question generation
    R-->>P: Allow, require supplement, or reject KBV
    P-->>U: Questions with options
    U->>P: Submit answers
    P->>R: Evaluate result with other signals
    R-->>P: Policy-based decision
    P-->>U: Proceed, require another method, or stop
~~~

This flow must not reveal correct answers or disclose too much about the underlying data being checked. The system must also limit attempt counts and challenge validity windows.

Key steps:

1. Define the purpose and assurance level of the proofing workflow.
2. Verify the data source is permitted for this purpose.
3. Evaluate freshness, accuracy, and linkage of the record to the identity being verified.
4. Generate questions only if data quality is sufficient and no risk indicators render KBV inappropriate.
5. Present questions clearly without excessive data exposure.
6. Check answers, cap attempts, and record the minimum required outcome.
7. Combine with other evidence and signals to decide the next step.

## 5. Data Source Quality Determines KBV Quality

Dynamic KBA is often marketed as grounded in historical data, yet historical data is not automatically trustworthy. Before using a source, evaluate:

| Attribute | Evaluation Question |
| --- | --- |
| **Authority** | Is the source authoritative or legitimately connected to the information being verified? |
| **Provenance** | Where did the data come from, and through what process was it collected and updated? |
| **Accuracy** | What is the rate of erroneous, missing, or mis-attributed records? |
| **Freshness** | When was the data last updated? |
| **Coverage** | Does the source have sufficient data for the target user population? |
| **Uniqueness** | Can the record distinguish people with the same name or similar details? |
| **Security** | How does the provider protect data, APIs, accounts, and logs? |
| **Permitted use** | Do contracts, laws, and privacy notices allow using the data for proofing? |

Do not generate questions from data lacking provenance, stale records, or conflicting records. If profile quality is insufficient, the system should fall back to another proofing method rather than generating questions even the real subject struggles to answer.

## 6. Good Questions vs. Weak Questions

A KBV question is only useful if the answer:

- Ties tightly enough to the subject's record.
- Cannot easily be searched publicly or inferred from common data.
- Has a large enough answer space to resist guessing.
- Has one unambiguous answer according to the data source.
- Does not require users to disclose extra sensitive info beyond the purpose.
- Does not systematically disadvantage people with varied residential, family, or living histories.

Examples of weak questions:

- Details commonly visible on social media profiles.
- Names of relatives or pets.
- Publicly listed current addresses.
- Information easily inferred from date of birth, name, or workplace.

Even seemingly private questions can be known by relatives, housemates, staff with access, or attackers buying leaked data. Never equate "not public on Google" with "known only by the subject."

### 6.1. Do Not Confuse Choice Count with True Entropy

A four-choice question does not offer four equally likely options if one answer is far more common. Attackers can pick the highest-probability answer or use auxiliary data to eliminate options.

If an answer has only a few plausible possibilities, multiple attempts raise guessing success rates. Therefore, limit attempts, prevent endless regeneration of fresh questions, and ensure error responses never leak near-matches.

### 6.2. Avoid Discriminatory or Exclusionary Questions

Users may:

- Move frequently or never have had a credit address.
- Use different legal names over time.
- Have thin financial histories or lack records in a data source.
- Live in multigenerational households or share addresses.
- Have misrecorded, missing, or mis-linked data.

These situations do not prove a user is fraudulent. The workflow must offer alternative methods and support when data is insufficient or mismatched.

## 7. Threats to KBV

### 7.1. Leaked Personal Data

Attackers can gather answers from data breaches, data brokers, public records, or compromised accounts. Once exposed, information assumed secret is no longer secret.

### 7.2. OSINT and Inference

Details about education, employment, family, addresses, or activities can appear across multiple sources. Attackers piece together scattered facts to deduce answers without directly accessing the original file.

### 7.3. Insiders or Close Associates

Relatives, colleagues, support staff, or former housemates may know details the system assumes only the account holder knows. KBV does not prove the respondent is authorized to represent that identity.

### 7.4. Brute Force and Enumeration

If the system allows many attempts, attackers can guess answers. If error messages vary by answer or data source, responses can leak details about the profile.

### 7.5. Synthetic Identity and Mixed Profiles

Attackers can combine real data from multiple people to fabricate a synthetic profile. Conversely, data providers can accidentally merge multiple people's records into one file. A matching answer does not rule out a mixed file or impersonated identity.

### 7.6. Support Process Attacks

If support staff are permitted to bypass KBV or reset outcomes with a single phone call, attackers will target the human workflow rather than breaking the questions. Exception procedures require commensurate verification, authorization, and auditing.

## 8. Mitigations

KBV should not be the sole line of defense. When still used, apply the following controls:

1. **Data minimization:** query and retain only data needed for proofing.
2. **Trusted sources:** evaluate source, provenance, freshness, accuracy, and permitted use.
3. **Short-lived challenges:** bind questions to a single proofing flow, with expiration and no reuse.
4. **Attempt limits:** cap answer attempts and rate-limit by session, identity, device, and risk signals.
5. **Generic failures:** never disclose correct answers, count of matched fields, or detailed clues to attackers.
6. **Risk-based fallback:** when data is missing, answers mismatch, or risk signals appear, transition to another approved method.
7. **Independent evidence:** combine evidence from independent sources; do not count multiple questions from the same database as multiple independent factors.
8. **Secure processing:** encrypt data in transit/at rest, enforce access controls, audit, and govern vendors.
9. **Abuse monitoring:** detect probing across multiple identities, devices, IPs, or anomalous question patterns; do not rely on a single signal.
10. **Human review:** provide controlled exception handling and second-level checks when decisions have high impact.

Do not use KBV to recover a privileged account solely because the requester answered a few questions correctly. High-risk operations require registered credentials, independent proofing, or an approval workflow with appropriate assurance.

## 9. KBV and Authentication Factors

Information a user knows may be labeled a knowledge factor in authentication models. Yet KBV based on personal data typically lacks the properties of a good authentication secret:

- The user does not have exclusive control over the information.
- Information can leak without the subject knowing.
- Certain historical facts like birthplace or school name cannot easily be changed.
- The same information can be known by multiple people.

Therefore, answering KBV questions should not be considered strong MFA. Nor is it equivalent to a passkey, security key, or OTP generated from a registered secret.

| Method | Source of Evidence | Phishing / Replay Resistance |
| --- | --- | --- |
| KBV | Knowledge of profile information | Low if information can be collected or guessed; no natural origin binding. |
| Password | User-registered secret | Vulnerable to phishing, credential stuffing, and replay if protocol is weak. |
| TOTP | Shared secret and time | Vulnerable to real-time relay/phishing within code window. |
| Passkey/WebAuthn | Private key held by authenticator signing challenge | RP ID/origin binding provides phishing resistance by design. |
| Security key | Public-key credential on hardware device | Strong phishing resistance when used with proper protocol and policy. |

If remote identity verification is required, evaluate identity evidence and check credential control according to target standards/assurance levels. KBV should only play a supporting role when a risk model demonstrates its value.

## 10. Deciding on Correct or Incorrect Answers

Do not build a policy like "one right answer accepts, one wrong answer flags fraud." KBV results must be interpreted alongside data-source quality and independent signals.

A decision model:

| Outcome | Handling |
| --- | --- |
| Sufficient data quality, answers match, and no other risk signals | Continue proofing workflow per policy; do not auto-elevate assurance beyond the evidence. |
| Missing/stale data or no suitable questions | Switch to another evidence/method; do not treat as user failure. |
| Mismatched answers where source data may be wrong | Allow re-verification option or controlled support path. |
| Attempt limit exceeded or automation indicators | Pause, rate-limit, and evaluate risk. |
| Multiple independent signals indicate impersonation | Route to human review or reject per policy with proper justification. |

User-facing messages should avoid leaking source data. For instance, saying "We couldn't verify you using this method" is safer than specifying which data field mismatched.

## 11. Privacy and Data Governance

KBV often requires querying personal data from third parties. This is a data-processing activity needing clear purpose and controls:

- Collect only the data fields needed for the questions.
- Do not store raw answers longer than necessary.
- Keep questions, answers, and source data out of application logs, analytics, and support tickets.
- Encrypt data in transit and at rest; restrict access by role and purpose.
- Define retention, deletion, and handling of data-subject requests.
- Assess vendors, subprocessors, storage locations, and data sharing.
- Record enough source and data version info for investigation without copying full dossiers unnecessarily.
- Assess bias and exclusion risks for user groups lacking records in the data source.

Storing an answer for reuse as a secret creates a new credential store. That increases risk and is usually unnecessary. When recording proofing outcomes, prefer storing the decision, timestamp, method, source, and minimal correlation ID rather than plaintext answers.

## 12. Design Example: Opening an Online Service Account

A financial service is building a remote onboarding workflow. They consider using dynamic KBV to supplement document checks and identity matching.

**Controlled design:**

1. The user supplies required data and acknowledges the disclosed processing purpose.
2. The service checks data from an authoritative source under contract and policy.
3. The risk engine evaluates whether the record is fresh, accurate, and unique enough to generate questions.
4. If suitable, the system creates a random challenge bound to the flow, with short expiration and attempt limits.
5. Questions do not display excessive personal data; wrong-answer responses do not reveal which fields matched.
6. The outcome acts solely as one signal in the overall decision, alongside document checks, consistency checks, and other independent evidence.
7. If data is insufficient or the user cannot answer, the service provides alternatives such as manual review or other evidence.
8. Minimal outcome, source, and decision reason are audited; raw answers are purged per retention policy.

**Discrepancy scenario:** a legitimate user recently moved, so the source record is outdated. The system must not conclude they are an impersonator simply because the old address mismatches their newly entered info. The workflow must allow verification via another source and log data quality issues.

## 13. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using KBV as sole identity evidence | Anyone who knows or buys the data can pass. | Combine independent evidence and proofing appropriate to assurance level. |
| Treating personal questions as secrets | Info can be leaked, shared, or guessed. | Evaluate threat model; avoid public/easy-to-find data. |
| No attempt limits | Attackers can brute-force answers. | Rate-limit, cap attempts, and detect abuse. |
| Error messages reveal which field failed | Attackers harvest more facts about the profile. | Use generic messages and avoid information oracles. |
| Using stale or inaccurate data | Wrongly rejects the real subject. | Assess freshness/accuracy and provide fallback. |
| Treating multiple questions from one source as independent evidence | Overestimates confidence. | Account for source dependence and combine genuinely independent evidence. |
| Storing raw answers in logs/databases | Creates an exploitable PII store. | Data minimization, encryption, access restrictions, and early deletion. |
| Ignoring users with thin/no data files | Excludes legitimate users. | Provide accessible alternative methods and support workflows. |
| Allowing unmonitored support overrides | Attackers pivot to social engineering. | Access control, independent verification, approvals, and auditing. |
| Treating KBV as phishing-resistant MFA | Misjudges assurance level. | Distinguish knowledge checks from credential authentication and phishing resistance. |

## 14. KBV Evaluation Checklist

Before using KBV in an identity proofing workflow, verify:

1. What is the intended use, and does the required assurance level fit KBV?
2. Is KBV static or dynamic? Why was that type chosen?
3. Does the data source have authority, provenance, accuracy, freshness, and valid permitted use?
4. Could questions be searched, purchased, inferred, or known by relatives/insiders?
5. Do answers have enough unpredictability space, and are attempt limits/rate limits enforced?
6. Are challenges short-lived, bound to the exact flow, and non-reusable?
7. Do error notices avoid leaking answers or profile attributes?
8. Are there alternatives for missing, stale, or wrong data, or users without records?
9. Is KBV combined with independent evidence and a risk policy?
10. Do support/override workflows require verification, authorization, approval, and audit?
11. Are question/answer data minimized, encrypted, access-restricted, and deleted on time?
12. Have vendors, privacy impacts, bias, and accessibility been evaluated?
13. Have brute force, enumeration, leaked data, mixed files, replay, and data-source failures been tested?

**Conclusion:** Knowledge-based verification tests whether someone knows information related to a profile, but personal data is not an exclusive secret and can be leaked, guessed, or shared. Both static KBA and dynamic KBA have limitations; dynamic KBA further depends heavily on data-source quality and permitted use. If used, KBV should serve only as a secondary signal with attempt caps, short-lived challenges, privacy protections, and fallback paths. Never rely on KBV answers alone to definitively establish identity or replace phishing-resistant credential authentication.
