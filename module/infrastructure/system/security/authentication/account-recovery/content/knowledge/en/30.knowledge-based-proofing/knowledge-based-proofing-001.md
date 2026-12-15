# Knowledge proofing scope — Scope of User-Known Information in Account Recovery

Someone requesting account recovery may know a date of birth, a former address, a school name, or details of a recent order. This information makes a conversation with support sound convincing. However, knowing something about an account holder does not by itself prove that the requester is the account holder.

**Knowledge proofing scope** is determining what purpose that information is used for, what conclusions it can support, and what privileges it must never grant. In a recovery flow after losing a password, MFA, passkey, or authenticator device, this boundary prevents a set of easy-to-answer questions from becoming a bypass for account takeover.

## 1. Understanding the naming and objectives correctly

In this lesson, knowledge-based proofing is the term used to discuss ways of asking and verifying information that the requester is assumed to know. The name does not mean those methods are all accepted identity verification methods.

Two common terms are:

- **Knowledge-based authentication — KBA:** using answers about personal or private information to attempt to authenticate a requester. Pre-registered security questions are a common example.
- **Knowledge-based verification — KBV:** checking knowledge about a person to attempt to verify a claimed identity, such as asking for previous residential addresses against an external data source.

Systems may use different names for the same mechanism. When designing, examine **what data is requested and what the result permits**, rather than relying on labels such as "verification", "trusted", or "advanced proofing".

Under NIST SP 800-63A-4, KBV/KBA must not be used for identity verification within the scope of that guidance. This is a constraint of the guideline, not a claim that every service worldwide is subject to the same legal regulation. [NIST SP 800-63A-4, Identity Verification Methods](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-verification-methods)

The learning objective here is to recognize the mechanism accurately, define the limits of the evidence, and place it into the recovery flow without lowering account protection requirements.

## 2. Distinguishing tasks that are often conflated

A recovery flow often has multiple questions to answer. They are not equivalent.

| Task | System question | Possible role of claimed information |
| --- | --- | --- |
| Locate record | Which account is this person trying to recover? | Provides a minimal identifier for internal processing |
| Gather context | Which authenticator did the requester lose and which do they still have? | Helps select an eligible recovery branch |
| Verify real identity | Is the participant the individual who holds the claimed identity? | Self-asserted personal information is insufficient for this conclusion |
| Prove account binding | Does this person have rights to this specific account? | A matching name or biography does not by itself create an ownership link |
| Grant recovery authority | Which action is permitted, and for how long? | Must rely on policy and accepted recovery evidence |

For example, entering an email to look up an internal record is a lookup step. The fact that the server finds a record does not mean the person entering it controls that email. Similarly, providing a date of birth to distinguish records with similar names does not turn the date of birth into an authentication secret.

NIST also distinguishes collecting attributes for identity resolution from KBV. Therefore, not every form asking for a full name or date of birth should be called a knowledge-based verification step. The intended use determines the meaning of the operation. [NIST SP 800-63A-4, KBV term](https://pages.nist.gov/800-63-4/sp800-63a.html#knowledge-based-verification-kbv)

### 2.1. Passwords are not synonymous with biographical questions

Passwords and passphrases are secrets established for authentication under a dedicated management mechanism. An answer like "the city where you were born" is a life fact that others may know or find.

The fact that both are typed on a keyboard does not give them the same security properties. At the same time, passwords can also be weak or exposed; this distinction is not a claim that every password is secure.

A pre-issued random recovery code also differs from a biographical answer. A user may read the code back from a secure storage location, but the evidence lies in the recovery secret issued and verified under a protocol, not in remembering a personal life event.

### 2.2. Multiple questions do not create MFA

Asking for date of birth, school name, and former address is three questions. They do not automatically become three independent authentication factors. A relative, a leaked record, or a compromised mailbox can provide all answers at once.

Do not interpret "password plus two security questions" as having replaced the requirement for a lost MFA factor. Presenting multiple input screens does not determine the assurance level of the flow.

## 3. Scoping must start from the privileges that could be granted

When evaluating a question-and-answer step, identify the final action it could unlock:

- Resetting the account password.
- Changing the recovery email or phone number.
- Removing an existing MFA factor.
- Registering a new passkey, security key, or authenticator device.
- Revoking or preserving existing sessions.
- Regaining access to account data, administrative privileges, or sensitive functions.

These are changes that can transfer account control to someone else. Therefore, a branch saying "no authenticators left, answer a few questions" must be evaluated as a branch that re-grants control, even if the UI merely calls it "sign-in assistance".

A scope specification should state at least four items:

1. **Purpose of collection:** choosing a contact option, routing a case, or another specific purpose.
2. **Source and limits of the data:** user-supplied, where else it may appear, and whether it can be wrong or outdated.
3. **Output meaning:** context only, a flag for review, or a supporting comparison result.
4. **Excluded privileges:** do not issue a recovery token, remove MFA, or modify a contact channel solely from Q&A results.

If the development team cannot describe a purpose beyond "asking just to be sure", reconsider the need to collect it instead of adding questions by default.

## 4. The source of answers determines the limit of evidence

"Not public" does not mean "known only to the account holder". Data can exist in emails, screenshots, family records, corporate documents, or a compromised system.

| Information type | Examples | Who else might know? | Conclusion to avoid |
| --- | --- | --- | --- |
| Easily discoverable biography | Date of birth, hometown, school | Friends, relatives, anyone viewing public profiles | A correct respondent is the account holder |
| Data common across many records | Former address, previous phone number | Delivery carriers, service providers, anyone holding leaked data | Private data is an authentication secret |
| Account information | Creation date, display name, group name | Group members, anyone who saw the profile or history | Knowing history means currently controlling the account |
| Activity history | Orders, amounts, service plan name | Shared users, support staff, anyone able to read emails | One accurate answer is strong independent evidence |
| Result from a Q&A provider | Match score against external data | Anyone possessing the same data source or able to guess | A "provider verified" label is sufficient on its own for recovery |

### 4.1. Static questions and dynamic questions

**Static questions** use content chosen or registered in advance, such as the name of a first pet. They rarely change and are hard to revoke in the way a recovery code can be replaced.

**Dynamic questions** are generated at request time from profile data or history. They can avoid repeating the exact same set of questions, but they do not fix the underlying problem that the data source may be known to others.

A question about last month's invoice remains weak if the threat scenario to defend against is an attacker who has taken over the mailbox containing invoices. The freshness of the question does not create independence from the compromised resource.

### 4.2. Checking old data vs. verifying current control

Asking "what was last month's transaction amount?" checks knowledge of a past event. A fresh protocol challenge sent over a linked, eligible channel can aim to verify current control of that channel.

The two mechanisms should not be lumped together merely because both ask the user to enter a value. The second mechanism still needs evaluation for account binding, channel security, and recovery policy; not every OTP or fresh challenge is sufficient on its own for every account.

## 5. Usage boundaries in a recovery design

For a new design in this module, a principle can be set: **do not use personal answers to replace accepted recovery evidence; keep only contextual information truly needed for the support process**.

This is a design choice for this example. OWASP warns against using security questions as the sole mechanism to reset a password because answers can often be guessed or gathered. This lesson chooses a narrower scope for Q&A information to avoid creating an additional privilege-granting path. [OWASP Forgot Password Cheat Sheet, Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#security-questions)

| Purpose | Scope that may be considered | Mandatory limit of the illustrative design |
| --- | --- | --- |
| Select recovery branch | Ask whether recovery codes, another device, or a registered authenticator is still available | Claiming "I still have a code" is not yet verifying the code |
| Gather circumstances | Record lost device, suspected email compromise, currently traveling | Do not turn an urgent reason into permission to bypass evidence |
| Assist record lookup | Collect minimal identifiers | Do not display the profile or contact info to confirm it for an unauthorized person |
| Route support | Record language assistance needs or alternative access channels | Do not require answering biography correctly as a prerequisite for receiving help |
| Review risk | Record meaningful inconsistencies along with source reliability | Do not lock a victim's account solely based on an outsider's claim |
| Issue recovery authority | Require dedicated evidence and policy | Q&A results must not satisfy that requirement instead |

If an answer does not serve an intended purpose, do not collect it merely because the system can store it. Do not ask for the current password, current OTP, full card details, or unnecessary sensitive data during an ordinary support interaction.

## 6. Separating support context from authorization evidence

A common architectural flaw is using the same `verified` flag for every type of check. A Q&A provider returns "match", an agent marks "reviewed", and then the token issuer assumes the user has completed recovery.

There should be two semantically distinct data domains:

- **Support context:** what the requester says, supporting comparison outcomes, source limitations, and assistance needs.
- **Recovery evidence:** verification results of policy-accepted methods, bound to the right account, the right case, and usage conditions.

Separating the two domains does not require two different databases. What must be ensured is that an outcome in the first domain does not automatically turn into valid evidence in the second domain.

```mermaid
flowchart TD
    A[Recovery request] --> B[Collect minimal identifier and context]
    B --> C[Select recovery method per server policy]
    C --> D{Eligible method available?}
    D -->|Yes| E[Verify evidence for that method]
    D -->|Not yet| F[Escalate to support or rule-governed exception path]
    F --> E
    E --> G{Meets requirements for the right account?}
    G -->|Yes| H[Grant scoped recovery authority]
    G -->|No| I[Continue processing or deny per policy]
    B -. Context does not grant authority directly .-> J[Record bounded support trail]
```

The exception branch in the diagram does not exist by default for every service. If present, it must have defined evidence requirements—not agent discretion to wave through someone who answers many questions correctly.

### 6.1. Example context data contract

The following example is an internal record using fictional identifiers. It describes scope of use, not an authorization token or grant message.

```json
{
  "attemptId": "recovery-demo-21",
  "contextId": "support-context-demo-08",
  "contextType": "CLAIMANT_REPORTED_INFORMATION",
  "purpose": "ROUTE_TO_RECOVERY_METHOD",
  "reportedSituation": "LOST_AUTHENTICATOR_DEVICE",
  "reportedAvailableMethods": ["SAVED_RECOVERY_CODE"],
  "sourceAssurance": "SELF_ASSERTED",
  "permittedUses": ["SUPPORT_ROUTING"],
  "authorizationEffect": "NONE",
  "policyVersion": "recovery-scope-demo-v1"
}
```

The server still has to verify the recovery code through a dedicated mechanism. Do not let the client submit `authorizationEffect`, `sourceAssurance`, or `policyVersion` and then treat those fields as trusted results. In this example, the server attaches them to interpret and govern internal data.

It is unnecessary to store full personal answers to produce the record above. This example retains only the situation category and the methods the user indicates they may still use.

### 6.2. Constraints at the authorization point

The recovery authorization component needs to check evidence from the right verification component, bound to the right record, and still valid under policy. Do not read a Q&A score field and infer that other requirements have been met.

The architectural constraint can be expressed as follows:

```text
Appropriate support information
    -> may help route or clarify the case

Appropriate support information + no eligible recovery evidence yet
    -> recovery authority not yet granted

Eligible recovery evidence
    -> continue checking policy, account/case state, and action scope
    -> only then may a scoped grant be issued
```

Do not use score addition to compensate for missing mandatory evidence. For instance, adding more points for "knows date of birth", "knows order", and "knows old email" does not replace verifying the recovery method required by the account.

## 7. Boundaries when no authenticators remain

A legitimate user may simultaneously lose their phone, recovery codes, and email access. This is a difficult situation, but its difficulty does not make biographical information a better secret.

A service needs to decide in advance which options fit its accounts and risks: another usable registered authenticator, a recovery code, an established recovery contact, or a re-proofing workflow when eligible. Each option requires its own criteria; listing them does not mean they are arbitrarily interchangeable.

NIST SP 800-63B-4 distinguishes recovery based on established methods from reproofing. For an account that has never been identity-proofed, there is no verified identity binding to simply re-run reproofing for recovery purposes. [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

In the illustrative design, an account with only a pseudonym must not be handed over to someone holding an ID document with a name matching the display name. If a service wants to support exceptions, it needs a process that proves binding to that specific account; asking for hometown or education history does not solve the missing binding.

If evidence is insufficient, the system can keep the case in an incomplete state and offer remaining valid options. Do not promise that "everyone who provides enough information gets their account back", because that promise can pressure support into crossing protection boundaries.

## 8. Applied scenarios

### 8.1. Lost password but registered authenticator remains

Binh forgets his password but can still use another linked authentication factor allowed by policy in this situation.

The system should evaluate that factor and the operation to register a new secret per policy. There is no need to add biographical questions just to make the flow look stricter. If support context is still collected, that outcome must not expand the privilege scope of the verified factor.

### 8.2. Lost MFA phone and compromised email

Chi knows the amounts and dates of her three most recent invoices. An attacker who controls her email can also read those exact invoices.

If recovery uses invoice questions to remove MFA, it depends on the same compromised data source. In this situation, invoice information does not create an independent layer of protection. The workflow must find a recovery method suitable for a suspected email-takeover scenario.

### 8.3. Accounts where multiple people share information

A family member knows the account holder's address, date of birth, and orders. A colleague can also know project names, join dates, and the service plan of a corporate account.

Knowing information does not mean being authorized to act on behalf of the account holder. For organizational accounts, administrator or delegate authority must be determined through organizational delegation mechanisms, not through the ability to answer questions about a colleague.

### 8.4. Legitimate account holder cannot remember old data

Dung does not remember the exact address entered years ago and cannot answer a question about past activity. This does not prove he is fraudulent.

A mandatory Q&A branch can falsely reject legitimate users, especially when old data is inaccurate, in a different language, or has changed. The illustrative design does not make remembering biography a condition for reaching support; it continues looking for an eligible recovery method.

### 8.5. Requester answers every question correctly

The requester provides complete profile information and billing history. An agent may record these if they serve a valid purpose, but must not conclude that the person has the right to register a new passkey.

The only conclusion that can be drawn at this step is that the stated details match certain records. It does not prove an authentication secret, current control, or the ownership binding that recovery policy still requires.

## 9. Limits of manual support and legacy systems

An older service may already have integrated a KBA provider or have a security-questions screen. Having existed for a long time does not make that result stronger, and renaming the `kbaPassed` field to `identityVerified` does not change the nature of the evidence.

When scoping such a system, clarify:

- Which components read Q&A results and can issue tokens or modify the account?
- Is there any branch that bypasses a mandatory recovery method when the Q&A score is high?
- Can support agents change an email, remove MFA, or mark a case complete solely from a phone call?
- When the provider has no data, is the user routed to another appropriate option?
- Are answers retained, exported in reports, or fed into support tools beyond their original purpose?

These are questions to define scope and design dependencies—not a claim that simply renaming a field fixes a legacy system. Practical migration needs to ensure users have appropriate recovery options and address existing integrations.

For manual support, "the caller sounds very convincing" or "knows many details" is not an exception right. Staff need the same boundaries around evidence and permitted actions; exceptional cases must follow a defined procedure with an audit trail.

## 10. Privacy, accessibility, and anti-abuse

Every additional personal question creates more data that needs protection. Collect only what is needed for the defined purpose, restrict who has read access, and set appropriate retention limits. Do not copy all answers into logs, tickets, or analytics tools by default.

Some personal information may be accurate yet outdated. Users may change names, move residences, or spell names differently across languages. Data mismatches should be interpreted according to source quality, not automatically flagged as fraud.

The UI must not reveal "which of the following addresses belongs to the account" alongside real addresses to an unauthorized viewer. Nor should it return account data to guide the requester into adjusting answers until they match. Messages before sufficient authorization must avoid unnecessarily confirming profile details.

Rate limits and processing budgets apply to recovery sessions, cases, and request sources according to service design. They reduce data probing or creation of excessive support requests, but they do not turn guessable answers into strong evidence.

Conversely, do not let outsiders submit many wrong answers and cause the victim's account to become permanently locked. Anti-abuse responses must distinguish restricting unverified requests from impairing the legitimate account holder's access.

## 11. A sample scope description

The engineering team can explicitly document the contract of the context-collection component as follows:

| Item | Scope in the example |
| --- | --- |
| Purpose | Identify which recovery authenticators the requester can still use and what assistance is needed |
| Input data | Minimal identifier, lost factor type, factor types claimed to remain available |
| Initial trust level | Unverified assertion |
| Output | Context and candidate options for subsequent verification |
| Conclusions not drawn | Verified identity, account ownership, or email control |
| Privileges not granted | Password reset, changing recovery channel, removing MFA, adding a passkey, issuing a login session |
| When data is missing | Route to an appropriate support option; do not fabricate answers and do not lower evidence requirements |
| Recovery decision point | Policy enforcement component based on eligible evidence for the right account |

A support question only has value when its purpose and limits are clear. The most important boundary of knowledge proofing is preventing what a requester knows from being treated as control they have not proved.
