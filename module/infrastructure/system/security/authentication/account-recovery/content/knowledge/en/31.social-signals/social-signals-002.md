# Social proof selection

## 1. Choosing the right social proof for the right question

In account recovery, **social proof** is information or confirmation based on the relationship between the requester and other people. For example: a pre-registered recovery contact confirms a request, or a person with an appropriate role provides information about the requester's identity.

**Social proof selection** is the process of choosing the type of evidence and providers that match policy. It must answer: who gets to confirm, what are they confirming, why does their confirmation carry value, and what conditions must still be met before recovery is permitted?

An account with many friends, many followers, or many tagged photos does not automatically possess strong proof of ownership. Those signals can be public, copied, or created by accounts controlled by the same person.

For example, a user loses a phone containing MFA. The system allows two previously established recovery contacts to participate in a request. If the submitter is allowed to enter two new email addresses and then receive confirmations from them, the mechanism no longer relies on an existing trust relationship. It only proves the submitter can find two accounts willing to reply.

OWASP mentions asking a trusted user to confirm as an option that may be considered for MFA recovery, while emphasizing that the right approach depends on the application context. This is not a guarantee that every confirmation from an acquaintance is sufficiently secure. [OWASP — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa)

This lesson focuses on selecting social proof sources when a user loses a password, MFA, passkey, or authentication device. The policies and examples below are illustrative designs, not a universal threshold applicable to every service.

## 2. Distinguishing relationship signals from recovery authority

Social proof can be viewed in three layers:

| Layer | Examples | Potential value | Limitations |
| --- | --- | --- | --- |
| Relationship signal | Social network connection, past message exchanges | Helps understand context | Does not prove the relationship remains trustworthy or that the account is uncompromised |
| Statement about the requester | An acquaintance confirms they know this person | Supports a specific assessment about identity or circumstances | Does not automatically grant account administrative authority |
| Established recovery role | A contact has accepted a recovery assistance role in advance | Can participate in the exact action permitted by policy | Still requires verifying the contact, confirmation content, and current context |

Layers must not automatically promote one another. Being present in an address book does not implicitly make someone a recovery contact. Nor is a recovery contact implicitly allowed to read data, receive passwords, or sign in on behalf of the account owner.

Further distinctions are needed:

- **Verifier authentication:** does the system know who is sending the response?
- **Verifier authority:** is that person permitted to participate in this request?
- **Value of the content:** do they have sufficient basis to confirm what is being asked?
- **Recovery decision:** is the set of evidence sufficient for the right action on the right account?

Someone successfully signing into their own account only resolves the first question. It does not automatically prove the remaining three.

## 3. Determine the model before selecting people

### 3.1. Pre-registered recovery contact

In this model, the account owner sets up a helper while still able to authenticate validly. The invited person understands and accepts the role. The system maintains that relationship with a clear scope.

A product example is a recovery contact in a Google Account: a trusted person can help when the account owner cannot sign in, and adding a contact involves an invitation, acceptance, or decline process. Specific conditions belong to that product's policy. [Google Account Help — Recovery contacts](https://support.google.com/accounts/answer/16590793?hl=en)

When designing a custom service, you must decide:

1. How must the account owner authenticate when adding or replacing a contact?
2. Does the contact need to accept and prove control of their account?
3. When does the role take effect?
4. Which actions does the role support?
5. When revoked, how are open requests handled?

A list newly modified right before an incident may require a waiting period or additional policy evaluation. An existing session is not enough to treat adding a new contact as safe in all situations.

### 3.2. Referee in an identity proofing process

A referee can provide information about the requester's identity, attributes, or circumstances. This is a different model from having been delegated by the account owner to assist with recovery.

NIST SP 800-63A-4 has specific requirements for applicant references, including usage policies, verifying the referee, and recording their role. Those requirements belong to the identity proofing process; they must not be interpreted as authority to reset any arbitrary account. [NIST — Requirements for Applicant References](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-applicant-references)

If a service accepts referees provided during recovery, they must go through an appropriate separate process. Do not insert them into a pre-delegated list and treat the two models as equivalent.

### 3.3. Organizational roles

In enterprise applications, delegated administrators may have authority to handle accounts belonging to the organization. That authority comes from the organization's policies and authorization, not merely from knowing the employee.

A manager confirming "this is my employee" does not necessarily have the right to remove MFA for that person. Work account administrative authority also does not extend to an employee's personal account.

Before selecting social proof sources, it is necessary to determine which model the account and action belong to.

## 4. Enforce mandatory conditions before ranking

A common mistake is choosing people by total score: known for a long time, frequent interaction, fast responses. A total score can obscure a mandatory condition, such as the contact never having accepted or lacking authority for the requested action.

It should be split into two steps:

```text
Candidate set
    ↓
Filter by mandatory conditions
    ↓
Eligible set
    ↓
Select combinations satisfying policy
    ↓
Prioritize reachability and experience among valid combinations
```

Conditions that may need checking:

| Condition group | Design question |
| --- | --- |
| Relationship origin | When and by what operation was the relationship established? |
| Role status | Accepted, pending, revoked, or expired? |
| Technical identity | Is there a stable internal identifier, or only a name and avatar? |
| Scope | Is the contact allowed to assist with this action and account type? |
| Authentication capability | Can the contact perform the required authentication step? |
| Compromise indicators | Is the contact's account currently restricted or presenting risk to address? |
| Independence | Do multiple contacts share a control source or common point of failure? |
| Consent and safety | Is the participant still willing and able to assist safely? |

Only after mandatory conditions are met should factors like expected response time be considered. Someone who replies quickly cannot compensate for lacking authority.

There is no need to collect unbounded relationship history to fill every cell in a table. Policy must define the minimum evidence required and how to handle unknowns.

## 5. Count independent sources, not just accounts

### 5.1. Multiple addresses do not guarantee multiple people

Cases that distort counting include:

- Two addresses are merely aliases of the same mailbox.
- One person controls multiple selected accounts.
- Multiple contact accounts share a single compromised recovery mailbox.
- Responses are forwarded to the same decision-maker.
- Two genuinely different contacts are under the same coercion or colluding together.

Accounts created by one person to impersonate multiple people are often called Sybil accounts. Having different identifiers is insufficient to prove independent parties.

### 5.2. Find common points of failure per threat model

Suppose A and B both have separate accounts but both recover through a shared family mailbox. If that mailbox is compromised, a single incident can affect both A and B.

Conversely, two contacts using the same major email provider is not enough to conclude they are controlled by one person. Selecting purely by email domain can create a false sense of independence or wrongly exclude candidates.

What matters is **relevant shared sources of control**, rather than using a convenient metric as an absolute conclusion.

An illustrative model can group contacts by known points of failure:

```text
Control group G1: A and B both depend on one recovery mailbox
Control group G2: C has a separate method, no known dependency on G1

Counting responses:
- A + B: two accounts, but the same known risk group.
- A + C: two accounts belonging to two groups based on available information.
```

"No known dependency" is not synonymous with proven complete independence. The system must record limitations and not claim assurance levels beyond the data it has.

### 5.3. Do not turn independence checks into relationship surveillance

Collecting entire address books, messages, or relationship graphs for scoring can harm privacy and still fail to detect all collusion.

Prefer bases with a clear purpose: established role, verified identifier, account status, and known dependency points. When there is insufficient basis for a required combination, another recovery path may be needed rather than collecting more private life details.

## 6. Choose thresholds and combinations according to risk

A policy may require `k` confirmations out of `n` eligible contacts. Two quantities must be understood separately:

- `n` is the number of contacts within the scope permitted by policy for consideration.
- `k` is the number of valid confirmations required, along with other constraints.
- The number of responses received does not automatically equal the number of valid confirmations.
- Conditions on role, independence, expiration, and risk must still hold.

Hypothetical example: a service allows **two out of three** registered contacts, with at least two control groups eligible under policy.

| Outcome | Interpretation |
| --- | --- |
| Two valid contacts from two suitable groups agree | May satisfy the social proof condition; does not automatically grant recovery privilege |
| Two contacts agree but belong to the same policy-restricted group | Does not satisfy combination requirement |
| One contact agrees, one contact does not respond | Insufficient confirmations; do not automatically lower the threshold |
| A revoked contact still sends a response | Do not use that response for the current decision |
| One contact reports a fraudulent request | Handle under dispute or risk rules; do not simply let "agree" votes outnumber it |
| No combination satisfies the conditions | Switch to another option or hold the request per policy |

A two-out-of-three threshold is not a recommended default configuration for every system. Nor does it protect against two contacts colluding or being jointly compromised. When choosing a threshold, adversary capabilities and action consequences must be considered.

Do not set thresholds based on the number of people currently online and call that an equivalent assurance level. If a contact cannot participate, another person in the already-eligible set may be chosen according to process, but do not automatically add a new person just introduced by the requester.

**Declining to confirm**, **being unable to confirm**, **not responding**, and **reporting suspected fraud** must be distinct outcomes. Policy must specify the impact of each outcome.

## 7. Selection algorithms must preserve constraints

The following pseudocode illustrates the contact selection step in a pre-registration model. It does not authenticate contacts, collect confirmations, or grant recovery authority yet.

```text
function selectSocialProofPlan(case, requestedAction):
    policy = loadSocialRecoveryPolicy(requestedAction)

    if not policy.allowsSocialRecovery(case.accountType):
        return NEED_ALTERNATIVE_PATH("METHOD_NOT_ALLOWED")

    roster = loadAuthoritativeContactRoster(case.accountRef)

    if roster.version != case.contactRosterVersion:
        return REPLAN_REQUIRED("ROSTER_CHANGED")

    candidates = roster.contacts.filter(contact =>
        contact.status == ACTIVE
        and contact.acceptedRole
        and contact.scopeIncludes(requestedAction)
        and policy.activationConditionsMet(contact)
        and policy.currentContactRiskAcceptable(contact)
    )

    candidateSets = buildSetsSatisfying(
        candidates,
        policy.allowedSetSizes,
        policy.roleConstraints,
        policy.independenceConstraints
    )

    if candidateSets.isEmpty:
        return NEED_ALTERNATIVE_PATH("NO_ELIGIBLE_SET")

    selected = chooseByAvailabilityAndUserPreference(candidateSets)

    return PROPOSED_PLAN(
        caseId = case.id,
        accountRef = case.accountRef,
        requestedAction = requestedAction,
        selectedContactRefs = selected.refs,
        rosterVersion = roster.version,
        policyVersion = policy.version
    )
```

Key points:

1. The authoritative list is loaded server-side; self-declared names or emails do not create roles.
2. Mandatory condition filtering occurs before optimizing for response likelihood.
3. Combinations are evaluated against constraints, rather than simply picking the highest-scoring individuals.
4. Failing to find a combination does not mean the user is a fraudster.
5. A proposed plan does not yet authorize sending requests or using responses without control.

Before activating the plan, the system must re-check versions and state to avoid concurrent modifications. If changing the combination during processing, the plan version and the validity of related invitations and responses must be managed. Do not silently mix confirmations across different plans.

## 8. Confirmations must have a specific scope

Choosing the right person is not enough if they do not know what they are confirming.

An invitation should let the participant understand at the minimum necessary level:

- The account or person for whom they accepted the assistance role.
- Whether the current request is a new event.
- The action under consideration, such as restoring the ability to set up an authentication factor.
- How to confirm, decline, report uncertainty, or report suspected fraud.
- Role limits: they do not receive permission to sign in or read the account owner's data.

Do not ask vaguely "Do you know this person?" and then use the answer to allow bypassing MFA. Knowing someone and confirming a specific request have different meanings.

In the illustrative design, the response is bound to:

```text
caseId
accountRef
requestedAction
contactRef
contactRoleVersion
selectionPlanVersion
challengeRef
expiresAt
decision
```

The result must come from a system-verified authentication and confirmation flow. A message screenshot or an `approved: true` field sent by the requester is not equivalent to a verified response.

Each contact is only counted according to their currently valid role and decision. Duplicate callbacks, resends, or page reloads do not increase the number of confirmers. Expired responses or those belonging to another request must not be carried over for use.

Participants should not be asked to send their own passwords, personal sign-in OTPs, or account recovery codes to the requester. If there is a code-matching step to recognize the right event, context codes must be clearly distinguished from privilege-granting secrets; do not teach users to forward every code they receive.

## 9. Example of selecting a combination

Suppose the account has pre-established contacts. The illustrative policy requires two valid confirmations belonging to two suitable control groups.

| Candidate | Status | What needs to be considered | Selection outcome |
| --- | --- | --- | --- |
| A | Accepted, right scope | Shares a dependency point with B | Can be selected if the combination satisfies policy |
| B | Accepted, right scope | Shares recovery mailbox dependency with A | Do not treat A and B as two independent groups |
| C | Accepted, right scope | Has a separate method per available information | Can join a combination with A or B |
| D | Added right before the request, activation conditions not met | Role not yet active for this recovery | Not eligible |
| E | User's work manager | Has no recovery role on the personal account | Not eligible in this model |

In the example, choosing A and B just because they reply quickly violates the group condition. Choosing A and C may be more appropriate **if all remaining conditions are met**.

If A cannot assist, the system may consider B and C if policy permits and the plan change is properly managed. Do not replace A with D just to meet the count, nor use E's job title to create authority never granted.

If C subsequently reports that their account may have been compromised, the combination and response validity must be re-evaluated. Previously counted results must not be retained merely because the system is close to completion.

The example shows that selection is a decision with a lifecycle. It depends on current data and must be re-checked at the point the result is used.

## 10. Abuse prevention while keeping a path for real users

### 10.1. Do not infer trusted people from popularity

Friend count, account age, engagement metrics, or verification badges on other platforms can be misinterpreted or irrelevant to recovery authority.

If used as supporting signals, their reliability and limitations must be clearly documented. Do not turn a high social score into permission to bypass role conditions or mandatory evidence.

### 10.2. Account for phishing, collusion, and coercion

A contact may be persuaded to confirm a fake request, or their account may be compromised. The interface must help them recognize the exact event and proactively report uncertainty.

Do not create pressure like "confirm immediately so your friend doesn't lose their account". Allow declining or stepping down, while limiting repeated sends that cause fatigue.

Regarding coercion risks, forcing users to pick family members or household members may be unsafe. Account owners must be allowed to choose appropriate relationships during setup, and the service should have alternative options for people without a safe support network.

Do not return visibly different responses to the point that the requester can infer specifically who reported suspected fraud if that information could harm the confirmer.

### 10.3. Limit roster enumeration and pestering contacts

Contact lists can reveal private relationships. Do not return the entire list and contact details to anyone who enters a valid username.

Invitations need rate limits, expiration, and scope. Sending requests repeatedly does not increase trustworthiness, and opening a new ticket should not automatically clear relevant abuse history.

Limiting recovery requests should also not automatically lock out the account owner's legitimate sign-ins. Otherwise, an outsider could deliberately trigger multiple requests to cause denial of service.

### 10.4. Insufficient contacts does not mean ineligible to use the service

People with few social ties, who recently relocated, or who are in unsafe relationships may lack suitable contacts.

The design should offer an acceptable alternative recovery path, if supported by the service, rather than forcing them to provide an untrustworthy person. Do not lower protection thresholds case-by-case just so every case can complete.

## 11. Selection output is not access privilege yet

The overall flow can be described as follows:

```mermaid
flowchart TD
    A[Determine recovery model and action] --> B[Filter eligible sources or contacts]
    B --> C{Combination satisfies policy?}
    C -->|No| D[Alternative path or hold request per policy]
    C -->|Yes| E[Activate plan and collect scoped responses]
    E --> F[Verify responses and current conditions]
    F --> G{Social proof conditions met?}
    G -->|Not met| D
    G -->|Met| H[Evaluate remaining recovery conditions]
    H --> I[Only when all conditions are met, issue limited grant]
```

After satisfying the social proof portion, the system still must ensure:

- The request belongs to the right account and has not been cancelled or expired.
- The permitted action is within policy scope.
- The role roster, selection plan, and responses remain valid.
- Risk checks or other evidence required by the recovery method have passed.
- The grant-issuance step resists replay and concurrent updates.

If using a recovery continuation token, the token must have a clear purpose, expiration, and consumption conditions. A password reset token does not automatically permit changing the email, removing all MFA, or arbitrarily registering a passkey.

Contacts do not receive the account owner's session. Nor does the requester automatically get a full session simply because enough responses were collected. Setting up new factors, handling old sessions, and sending security notifications proceed according to the policy of the action actually performed.

Do not revoke all sessions simply because of an unverified request or a contact not replying. Avoid turning protective mechanisms into tools for disrupting a genuine user's access.

## 12. Preserving decision rationale and minimizing sensitive data

To explain a selection, the system may need to retain:

```text
caseRef
requestedAction
contactRosterVersion
selectionPlanVersion
selectedContactRefs
policyVersion
eligibilityReasonCodes
independenceAssessmentRef
createdAt
expiresAt
```

Response records are a separate part, linked to the corresponding plan and contact. Data must be sufficient to know why someone was selected, why a response was counted, and which policy was applied.

There is no need to store full messages, address books, or personal stories to prove a relationship exists. Names, contact info, confirmations, and relationship references still require appropriate access controls and retention periods.

When replacing or revoking a contact, status must be updated and pending evidence handled according to policy. Do not let old invitations continue generating confirmations for a role that is no longer valid.

Secure social proof selection starts with scope and authority. The right person is someone eligible for the specific assessment in the designed recovery model, not simply someone known for a long time, quick to respond, or having many connections.

A valuable combination must preserve role provenance, limit common points of failure, and carry confirmations bound to the exact event. When no combination meets requirements, the system must use another approved process rather than weakening conditions just to get enough confirmers.