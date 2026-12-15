# Defining Account Owner in Account Recovery

## 1. Who Is the Account Owner?

In this lesson, the **account owner is the subject recognized by the service as having control over an account based on a valid registration, administrative, or transfer relationship and the policies applicable to that account type**. This control may include setting up authentication mechanisms, managing recovery options, and deciding how the account is used within permitted boundaries.

This is an operational definition for security design. It does not by itself establish legal ownership over the data, content, or assets accessed through the account. Those rights may belong to different subjects and require separate rules.

Within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, accurately identifying the account owner is foundational to designing recovery flows when a user loses a password, MFA, passkey, or authentication device. Before deciding whether to send a token, verify an identity, or revoke sessions, the system must determine who it is trying to restore control to and on what basis.

Two important points in this definition:

- **Having the right to control** is different from **currently having control**. A user can lose a device and still remain the account owner. Someone who steals a device may be able to access the account, but that does not make them the account owner.
- **Being recognized by the service** must be based on a valid relationship and established policy. An email field or display name that was just modified without authorization does not automatically transfer valid control to the person who changed it.

For example, Mai registered a personal account and set up a backup option. After losing her phone, Mai can no longer use MFA. Whoever holds the phone might still have an active session. The difference between these two people is exactly what the term "account owner" needs to express: the right to recover is not determined solely by who currently has access.

## 2. Accounts, Identities, and Authenticators Are Distinct Entities

### 2.1. An Account Is a Record in a System

An account typically has an internal identifier, a status, profile information, linked authenticators, and granted permissions. The account is an object managed by the system, not the actual person or organization in the physical world.

One person can have multiple accounts. One organization can manage many employee accounts. One email address can be used as a contact point for multiple profiles. Therefore, you should not assume a one-to-one mapping between a person, an email address, and an account.

### 2.2. An Identity Is a Subject Represented in a Context

A personal account may represent a user under their real name or a pseudonym. An employee account may represent an employment relationship within an organization. Not every account has been matched against real-world identity documents.

Identifying the account owner must align with the type of relationship the service actually established. A service that has never collected or verified real names cannot simply infer that someone presenting a document matching a display name is the person who registered the account.

### 2.3. An Authenticator Is a Means of Proof in an Interaction

A password, backup code, or cryptographic key associated with a passkey helps the system evaluate a request according to policy. They are not the account owner themselves. Authenticators can be lost, shared without authorization, stolen, replaced, or revoked.

NIST distinguishes a *subscriber* as the individual who registered with an identity service, a *subscriber account* as the record established by that service, and a *claimant* as the subject being verified by an authentication protocol. These terms help separate the registered person, their record, and the party making a request. [Source: NIST SP 800-63-4, Glossary](https://pages.nist.gov/800-63-4/sp800-63/glossary/).

In this lesson, "account owner" is used more broadly in a product context, including the need to determine administrative authority over organizational accounts. One should not assume that every organization or service account maps directly to NIST's concept of an individual subscriber.

## 3. Distinguishing Account Owner from Related Roles

| Role | Meaning in the recovery flow | What must not be assumed |
| --- | --- | --- |
| Account owner | The subject with valid control under the service's model | Every request claiming to be the owner is valid |
| Recovery claimant | The party requesting to regain or re-establish access | Already a verified account owner |
| Current holder of an authenticator | The party currently able to use the corresponding password, code, or key | Authorized to make all account changes |
| Current session holder | The party currently using an access session accepted by the system | The original authenticated user or permitted to change recovery methods |
| Delegate | A party permitted to perform certain actions within a delegated scope | Transferred full control or allowed to recover on behalf of the account owner |
| Tenant administrator | A party with administrative privileges within a defined organization scope | Has rights over accounts in other organizations or personal accounts outside scope |
| Billing contact or payer | The party making or managing payments | Automatically entitled to change passwords, emails, or MFA |
| Support agent | The party executing handling procedures under granted permissions | Authorized to fabricate ownership grounds or bypass verification requirements |
| Recovery approver | The party making a decision within a delegated workflow | Becomes the account owner after approving |

One person may hold multiple roles simultaneously, but the definitions of those roles should not be merged. The payer might also be the account owner; the basis for recovery rights still needs to be established by policy, rather than relying solely on the fact that two roles often overlap.

Similarly, an `Owner` label in a workspace UI might simply be the name of an administrative role. It must be made explicit whether that refers to a workspace owner, a project owner, a subscription manager, or the owner of a login account. The same word in a UI can refer to different scopes of authority.

## 4. Three Questions That Must Be Separated When Handling a Request

### 4.1. Which Account Is the Claimant Referring To?

This is the **target identification** problem. An email address, username, or customer ID can help locate a record. Knowing the right identifier only points to the target record; it does not prove that the person providing the identifier has rights to that record.

For example, anyone might know the public account name of a celebrity. Public information helps route the request, but it does not grant recovery rights.

### 4.2. Is There Sufficient Evidence Linking the Claimant to That Account?

This is the **relationship verification** problem. The system needs to check evidence with an appropriate origin and state: a pre-configured backup method, an uncompromised authenticator, or a re-identification process capable of linking to the existing record.

What needs to be proven is not merely "this person is a real human being." It must be proven that this person has a valid relationship with **the specific account requesting recovery**. Documents identifying person A do not by themselves prove that pseudonymous account B belongs to A.

### 4.3. What Actions Does the Verified Relationship Permit?

This is the **authority and scope** problem. Even after authenticating the claimant, the system must still check whether they are allowed to change the password, replace an MFA factor, manage an organizational account, or transfer control to someone else.

```text
Locate the right account
    → Verify the claimant's relationship to the account
    → Check authority for the requested change
    → Grant only the ability to perform the approved change
```

For example, an employee authorized to view invoices can prove their identity with certainty. That does not grant them the right to change the recovery email of an organization-wide administrator account.

## 5. Immediate Control Does Not Equal Valid Control

### 5.1. Having a Password or Token Does Not Answer Every Question

Validating a correct password is a piece of authentication evidence under the designed mechanism. However, passwords can be leaked. A recovery code can also be stolen. The system uses this evidence within a policy that has clear scope and assumptions, rather than inferring that whoever holds a secret is always the account owner in all circumstances.

For example, a password reset token may allow changing the password according to an account's policy. That permission does not automatically extend to disabling MFA, transferring workspace ownership, or recovering another account that shares the same contact email.

### 5.2. Email Control Is a Separate Relationship

Someone receiving mail at a recovery address demonstrates control over the receiving channel at the time of the check. How much can be concluded about the account depends on whether that channel was validly linked, remains trustworthy, and is sufficient for the purpose under consideration.

Cases that must be distinguished:

- The personal email of the person who registered the account.
- A shared mailbox accessed by multiple people.
- A corporate address reassigned to a new employee.
- A compromised mailbox or an address recently modified during an incident.
- A new email provided by the claimant to receive recovery results.

All of the above cases can produce the result "received the code," but their meaning regarding account control is not the same. In particular, a new email without an established trust relationship must not by itself prove the right to change the recovery address to itself.

### 5.3. Losing an Authenticator Does Not Erase a Valid Relationship

If a user loses their phone, what is lost may be the ability to use an authenticator, not the recognized right of control over the account. The goal of recovery is to re-establish access for the rightful subject based on appropriate alternative evidence.

The reverse is also important: an attacker holding a session does not become the account owner just because the backend still accepts that session. When an incident is detected, there must be a way to review and terminate invalid access.

## 6. The Definition Must Fit the Account Model

### 6.1. Real-Name Personal Accounts

The account owner is typically the individual with a valid registration relationship with the service. If the service previously identified that person, a re-identification process can use the appropriate record to verify the continuity of the relationship.

However, matching a name is not enough to draw a conclusion. The system must determine what evidence was checked, which account ID it is linked to, and whether it is still usable for the current decision.

### 6.2. Pseudonymous Personal Accounts

The account owner may only be known to the service through an identifier and established proof of control. The absence of a real name does not make an account ownerless; it changes the types of evidence that can be used for recovery.

If a user loses all authenticators and has no sufficiently strong alternative basis, the service may be unable to verify the request. You should not manufacture certainty by asking for public information or collecting documents that cannot be linked to the account.

### 6.3. Organizational User Accounts

You must distinguish between user identity, membership status, and organizational administrative authority. An organization may have the authority to re-provision access to a work account under administrative policy, but the person executing it must still act under granted authority and within the proper scope.

When an employee leaves, transferring work, revoking permissions, or assigning a successor is an administrative change. It should not be framed as "recovering the departed person's personal account" to bypass authorization workflows.

### 6.4. Workspaces with Multiple Administrators

A workspace may have multiple people holding administrative roles or a role named `Owner`. Each person should use their own identity and authenticators, while administrative relationships with the workspace are represented through authorization roles.

Sharing a single password and calling everyone who knows it "co-owners of the account" makes verification and revocation ambiguous. Someone leaving the group might still retain the shared secret; action history also becomes hard to attribute to individuals.

### 6.5. Technical Accounts or Service Accounts

A technical account may be managed by a team or an organizational function. The person responsible for operations is not necessarily permitted to re-issue every secret for that account.

For this account type, you need to define the accountable unit, authorized requesters, approvers, and secret rotation procedures. Do not mechanically apply a "personal forgot password" flow to every machine identity.

| Model | Must clearly state who the authorized subject is | Confusion to avoid |
| --- | --- | --- |
| Personal | The individual with a valid registration or permitted transfer relationship | Anyone with an ID matching the display name is the owner |
| Pseudonymous personal | The subject linked through evidence appropriate to the pseudonymous model | No real name means no account ownership relationship |
| Work account | The user and the organization's administrative authority are separated | Whoever currently receives the work email is always the previous user |
| Workspace | The organization or workspace managing subject along with designated roles | Workspace `Owner` role equals owner of all member accounts |
| Technical account | The accountable unit and authorized operators | Whoever currently holds a deployment key has all recovery rights |

## 7. Bind to Stable Identifiers, Not Just Display Attributes

### 7.1. Email and Display Name Are Not the Account Itself

In an illustrative data model, you should distinguish:

```text
account_id       : the account being handled
owner_subject_id : the subject recorded as having control
tenant_id        : organizational scope if applicable
contact_address  : mutable contact address
display_name     : mutable display information
```

This is a conceptual model, not a requirement that every system create these exact columns. A simple product might have a one-to-one relationship between an account and a subject; another product might manage multiple delegation, membership, and administrative relationships.

What must be preserved is that changing a contact address must not implicitly change the subject, and changing a display name must not create a new relationship. Valid change history must also be distinguished from current data that may have been altered during an incident.

### 7.2. Federated Login Cases

When using OpenID Connect, the identifier from the identity provider must consider both the issuer `iss` and the subject `sub`. The OpenID Connect specification states that this pair is the stable identifier an application can rely on; attributes like email, name, and phone number do not carry the same guarantees of stability or uniqueness. [Source: OpenID Connect Core 1.0, Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

For example, two providers returning the same `sub` value are not necessarily referring to the same person. A recycled email also does not prove that a new account at the identity provider belongs to the person previously linked to the application account.

Therefore, recovery at the application and recovery at the identity provider may fall under two different authorities. Do not automatically bind a new federated identity to an old account simply because both return the same email string.

### 7.3. Relationships Have Scope and Time Bounds

A person can be an administrator in organization A and only a member in organization B. The right to request recovery must be tied to the exact organization and the specific type of operation.

Similarly, someone delegated last month may have had their permissions revoked today. Having been an administrator or a payer in the past may be historical data, but it does not by itself prove current authority.

## 8. Use Evidence to Verify Relationships Without Creating Self-Proving Loops

### 8.1. Evidence Must Answer What Needs to Be Verified

| Evidence or information | What it can support | What is not proven by that fact alone |
| --- | --- | --- |
| Pre-established, still-valid backup code | Control over a secret linked to the account | Right to transfer the account to another subject or rights outside approved scope |
| Uncompromised authenticator | Control relationship at the actual authentication assurance level achieved | Every change is permitted without checking scope |
| Verified document matched against a suitable record | Continuity of identity in an identified model | Rights over every account bearing the same name |
| Receiving mail in a shared mailbox | Access to the shared mailbox at the time of the check | Which specific individual is making the request and whose MFA they may change |
| Invoice or billing information | Billing relationship or supporting data for policy-based verification | Full control over the entire account |
| Name, date of birth, or public profile info | Locating a record or adding context | Recovery rights when no other appropriate evidence exists |
| New email provided in the request | Where the claimant wants to receive contact | Historical relationship with the account owner |

The sufficiency of evidence depends on the account type, purpose, and impact of the decision. This table does not establish that a single piece of evidence is always sufficient or always forbidden; it clarifies the limits of the conclusion that can be drawn.

### 8.2. Avoid Using the Disputed Change Itself as the Sole Basis

Suppose an adversary changes the recovery email to their own address and then opens a "recover account" request. If the system only checks who receives mail at the latest email field, it can legitimize the unauthorized change using the very outcome of that change.

You must examine the origin and timing of the relationship: when the address was set, through which flow, whether there are signs it was changed during an incident, and what independent basis remains trustworthy. Nor should you assume every old address is still safe; an old address may have been abandoned because it was compromised or lost.

### 8.3. A Claimant Remains a Claimant Until an Appropriate Decision Is Made

In forms, logs, and support tools, an unverified party should be called a "recovery claimant." This naming helps avoid a dangerous assumption: a ticket labeled "request from account owner" causes handlers to inadvertently treat ownership as already proven.

Once policy criteria are met, the conclusion also needs a defined scope. "Verified eligibility to replace MFA factor for account X" is more accurate than "verified account owner" if the process has not decided ownership transfer or other changes.

If two parties submit conflicting requests, do not pick the party who contacted first, pays more, or sounds more persuasive. The case must be handled under a dispute process with appropriate evidence; granting access must still adhere to established conditions.

## 9. Recovery, Delegation, and Ownership Transfer Are Three Different Things

```mermaid
flowchart TD
    A[Existing account] --> B[Access recovery]
    A --> C[Grant or modify delegation]
    A --> D[Ownership transfer if permitted by service]
    B --> B1[Re-establish access for a verified authorized subject]
    C --> C1[Grant another subject a scoped set of permissions]
    D --> D1[Change the controlling subject via a separate process]
```

**Recovery** aims to re-establish access or authenticators for a subject who already holds rights to the account. It may entail changing a password, enrolling a new passkey, or revoking sessions, but it does not implicitly change the subject of the relationship.

**Delegation** allows another subject to perform certain actions. A delegate may be able to view data or manage a project without being allowed to alter the account owner's recovery options.

**Ownership transfer** changes the control relationship according to the service's rules, if the service supports it. This process must identify the approving authority, the receiving subject, and the impact on related permissions. Do not turn an email-change button into an implicit ownership transfer mechanism.

For example, an administrator adding a successor for a workspace is an administrative change. A user changing their email because they switched mail providers is a contact channel change. A user losing MFA and re-registering a device is recovery or authenticator replacement according to policy. These three events may share some technical components, yet they do not carry the same meaning.

## 10. Two Scenarios to Help Identify the Right Subject

### 10.1. Pseudonymous Personal Account Loses Passkey

Minh uses the display name `may-troi`, never registered a real name, and lost the device containing the only usable passkey. Minh sends support a photo of an ID document and a screenshot of the public profile page.

From those facts, the system can tell that the sender is presenting a real-world identity and knows the target profile page. There is not yet sufficient basis to link the person on the ID document to the `may-troi` account.

If Minh still has a pre-established backup code or another method accepted by policy, that evidence can support verifying the relationship. If no suitable basis remains, support should not grant access merely because the sender tells a plausible story.

A lack of evidence does not assert that Minh is an impersonator. It means the service does not have sufficient basis to make an authorization decision under policy. This distinction enables accurate communication with the user without lowering security requirements.

### 10.2. Corporate Email Reassigned to a New Hire

Application account `U-582` was linked to a former employee in organization `T-42`. The address `ops@example.com` was later assigned to a new hire. The new hire receives a recovery email sent to that address.

Receiving the email proves the new hire controls the mailbox at the time of the check. It does not prove the new hire was the previous subject of `U-582` or is permitted to inherit all permissions of the former employee.

If the organization has appropriate administrative authority, a member management, handover, or recovery process executed by an authorized administrator must be used. The decision must specify who is being granted access, to which account or workspace, and under what administrative authority.

If the application uses federated login, the linked identity relationship must be checked rather than comparing email strings alone. Having the same contact address must not automatically connect the new hire to the former employee's history and permissions.

In both examples, the decisive question is the valid relationship between the claimant and the account. Real names, mailboxes, and the ability to receive codes are merely facts that have meaning within a specific verification model.

## 11. Expressing the Definition as a Contract for Design and Operations

A useful definition must be understood identically by product, security, backend, and support teams. For each account type, the design document should specify:

| Item to clarify | Example phrasing |
| --- | --- |
| Object being recovered | A specific internal account within a defined organizational scope |
| Subject with valid relationship | Registered individual, accountable unit, or subject receiving rights via permitted transfer |
| Who may submit a request | The user themselves or an authorized representative verified separately |
| Relationship to verify | Registration relationship, identity binding, administrative role, or active delegation |
| Accepted evidence | Type of evidence, origin, scope, and active validity status |
| Action granted | Password reset, replacing a specific factor, or approved administrative operation |
| What is not inferred | Receiving a code does not implicitly allow removing MFA or transferring ownership |
| Insufficient evidence handling | Escalate to appropriate review or deny access; do not conclude ownership from public info |

Field names in an illustrative record can help keep meanings clear:

```text
recovery_case_id          : record of this request
target_account_id        : target account
target_tenant_id         : organizational scope if applicable
claimant_reference       : claimant reference, if established
claimed_relationship     : relationship claimed by the requester
verified_relationship    : relationship verified according to policy
verification_decision    : check result with rationale and scope
authorized_action        : operation permitted after the decision
```

This is a conceptual expression, not a mandatory data schema. The crucial point is not overwriting what is claimed into what is verified, not relying on a client-side `isOwner=true` flag as backend truth, and not storing raw verification secrets in the case record just to prove handling occurred.

After deciding on the right subject, the flow still needs scoped tokens, abuse controls, and proper session handling. The account owner definition answers **who the rights to be recovered belong to**; the remaining controls ensure those rights are delivered properly and unauthorized access paths are addressed.

When using this term in design, always specify the account type, subject, valid relationship, and decision scope. That precision helps prevent equating someone who holds a secret, controls a mailbox, or has support privileges with the party truly authorized to regain control of the account.
