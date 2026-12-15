# User

## Lesson objectives

In the **Actors and roles** chapter, this lesson clarifies the position of a user in Identity and Access Management (IAM). After studying this lesson, you will be able to:

- Explain who a user is and distinguish a user from a real person, account, principal, role, and workload.
- Identify the data that must be managed so a user is identified, authenticated, and authorized within the right scope.
- Describe the relationship between a single user and multiple organizations, sign-in methods, sessions, and access rights.
- Analyze permission changes when a user joins, changes responsibilities, leaves an organization, or is suspected of account compromise.
- Recognize risks such as trusting a client-sent `userId`, accumulating permissions across organizations, sharing accounts, and linking accounts incorrectly.

## 1. Who is a user in IAM?

In this lesson, a **user** is an actor representing a human interacting with an application or requesting the system to perform work. A user may be an employee, customer, partner, contractor, or privileged operator.

Some products use the word `user` for service accounts or technical objects as well. Therefore, when reading a system’s model or API, you must check the product’s definition. Within the scope of this lesson, software subjects are distinguished as **workloads** or service accounts; the focus here is human identity and access.

For example, Lan uses an invoice application to view company A’s accounts payable. Lan is the initiator of the request. The application must identify Lan, verify login evidence, determine Lan’s permissions, and decide whether to allow viewing a specific invoice.

A user does not appear only on the login screen. A user is also an object in account provisioning, access recovery, permission assignment, approval, session termination, auditing, and revoking access when it is no longer needed.

### User is the actor; role is the assigned responsibility

“User” describes the participating party. “Accountant”, “approver”, or “administrator” describes responsibilities and permissions within a scope.

Lan may be an invoice entry clerk in company A and a report-only viewer in company B. You cannot rely solely on the fact that Lan is a user to know what Lan is allowed to do. The system must evaluate the account, membership relationships, assigned permissions, and the resource being accessed.

## 2. Distinguishing real person, identity, account, and principal

These concepts are related, but should not be used interchangeably at will.

| Concept | Question answered | Example |
| --- | --- | --- |
| Real person | Who is the human in the real world? | Employee Lan in the organization |
| Identity | With which identifiers and attributes does the system represent an entity? | Employee identity with internal code and department |
| Account | Which record enables interaction with a system? | Lan’s invoice application account |
| User in an application | What does the application call its user object? | Record `user-781`, linked to profile and access relationships |
| Principal | Which subject is the system evaluating in a security decision? | The principal identified from Lan’s valid session |
| Role | Which set of responsibilities or permissions is assigned to the subject? | Accountant of company A |
| Session | Which access context is maintained after authentication? | Lan’s session on a browser |

One person can have multiple accounts: a regular work account, a separate administrative account, and an account at a partner. Belonging to the same person does not mean all accounts automatically share permissions.

One account can have multiple sign-in methods, such as authenticating at a corporate IdP and a method linked according to policy. Conversely, two login responses from two sources do not automatically prove they belong to the same account.

In many applications, the user record also serves as the account and is the principal used for authenticated requests. That is a valid modeling choice if its meaning is clearly defined. It is not mandatory for every concept to be a separate table, but merging tables must not merge security responsibilities.

### A convention for examples in this lesson

The following sections use `UserAccount` to refer to a human account in the application, with a stable internal identifier. After authentication, the system uses this account as the principal to check permissions. Organizational membership, sign-in methods, and sessions are modeled separately in terms of responsibility.

This is an illustrative convention, not a mandatory entity name for every IAM product.

## 3. Common user groups

| Group | Characteristics to consider | Policy example |
| --- | --- | --- |
| Internal employees | May be tied to an HR source, department, and employment lifecycle | Permissions change when transferring departments or leaving |
| Individual customers | May self-register; require verification and account recovery management | Only view personal data or legitimately shared resources |
| Enterprise customers | Access within an organization scope; may use their own IdP | Roles and data restricted per company |
| Partners or contractors | Have a sponsor, engagement duration, and scope of work | Time-bound memberships or permissions requiring periodic review |
| Privileged operators | Capable of changing systems, data, or other people’s permissions | Separate administrative rights, appropriate authentication, and logging of sensitive activity |

These groups are not a fixed trust hierarchy. “Employee” does not mean allowed to read all internal data; “customer” does not mean only low privileges; “partner” does not mean having access to all resources shared with the partner organization.

User groups help design workflows and policies. Actual access decisions must still be based on specific identity, permissions, resources, and conditions.

### Unauthenticated guests

A person can use public parts of an application before logging in. The system may maintain a shopping cart or an anonymous session, but that state does not prove a real person’s identity or the permissions of a registered account.

If the application merges data from an anonymous session into an account after login, clear rules are needed for ownership and linking. You must not trust a client-declared `userId` just to turn an anonymous session into that account’s session.

## 4. What data describes a user?

A user model typically must manage multiple layers of information.

| Data layer | Example | Meaning in IAM |
| --- | --- | --- |
| Internal identifier | `user-781` | Stable reference across sessions, permissions, and auditing |
| Profile | Display name, language, contact address | Supports user experience and communication; does not prove permissions |
| Identity source | IdP, issuer, subject, or HR management source | Identifies which party has authority to confirm each piece of information |
| Account status | Pending activation, active, disabled | Limits the ability to establish or use access per policy |
| Organizational relationships | Member of company A, partner on project B | Determines scope and participation conditions |
| Roles, permissions, and attributes | Accountant, invoice read permission, approval limit | Inputs to authorization decisions |
| Authentication methods | Password, security key, enrolled MFA methods | Basis for verifying evidence and managing recovery |
| Sessions and access artifacts | Browser session, device, issued tokens | Manages lifetime, re-authentication, and revocation |
| Administrative and audit history | Who created the account, who changed roles, login events | Attribution and investigation |

### Stable identifiers and mutable information

Display names and emails can change. They should not be the sole basis for linking permission history and business data. A stable internal identifier preserves the connection to the account when the user changes their name or contact address.

For external OIDC identities, you must examine the pair of issuer and subject under trusted configuration, rather than treating every `sub` string or email as globally unique across the entire system. Some configurations also provide different subjects across applications; you should not assume the same person has the same value everywhere.

Not every user needs to provide the same amount of personal data. The system should collect information serving practical purposes and clearly define the source, who may modify it, retention policy, and read permissions for each type of data.

### Profiles are not stores for login secrets

Authentication credentials must be protected separately according to the corresponding mechanism. Do not put passwords, private keys, recovery codes, or valid tokens into a user profile API. Administrative interfaces may display metadata such as method type or enrollment time without exposing that method’s secret.

## 5. Relationship model between user, organization, permissions, and session

```mermaid
 erDiagram
    USER_ACCOUNT ||--o{ EXTERNAL_IDENTITY : links
    USER_ACCOUNT ||--o{ AUTHENTICATOR : registers
    USER_ACCOUNT ||--o{ SESSION : opens
    USER_ACCOUNT ||--o{ MEMBERSHIP : joins
    ORGANIZATION ||--o{ MEMBERSHIP : contains
    MEMBERSHIP ||--o{ ROLE_BINDING : receives
    ROLE ||--o{ ROLE_BINDING : assigned
    ROLE ||--o{ ROLE_PERMISSION : includes
    PERMISSION ||--o{ ROLE_PERMISSION : granted
```

The diagram illustrates logical relationships. A system can organize data differently, but must preserve the scope of permission assignments. In this example, roles are assigned through membership to avoid automatically applying to every company the user participates in.

Some applications add direct permissions or platform-wide roles. Those cases must be represented explicitly, with a rationale and separate lifecycle management; they should not appear implicitly via an unscoped `isAdmin` field.

### Example of Lan’s account

```text
UserAccount
    userId: user-781
    kind: HUMAN
    status: ACTIVE
    displayName: Lan

ExternalIdentity
    userId: user-781
    issuer: https://idp.company-a.example
    subject: employee-482

Membership
    membershipId: member-a-781
    userId: user-781
    organizationId: company-a
    status: ACTIVE

RoleBinding
    membershipId: member-a-781
    role: ACCOUNTANT
    scope: company-a

Session
    userId: user-781
    authenticationSource: company-a-idp
    status: ACTIVE
```

This is conceptual data, not a product’s configuration. There are no real passwords or tokens in the example. If Lan joins company B, the system needs a membership and appropriate role bindings for B, rather than copying all permissions from A.

### Separate administrative accounts

If an organization issues Lan a separate administrative account, that account has its own identifier, protection methods, and sessions. There may be a link for attributing accountability to the same person, but this link must not allow the regular account to inherit privileges.

Switching to an administrative context must be handled according to a clear policy. Being the same person does not mean every session of that person can perform every administrative action.

## 6. How does a user participate in an authentication flow?

### 6.1. Asserting identity and providing evidence

When Lan enters an email or username, the system has only received an identity claim. Authentication verifies evidence via an accepted mechanism, such as a password, ability to use a private key, or a result from a trusted IdP.

If MFA is used, the factors must belong to different categories according to the implementation mechanism. Two passwords do not become two factors just because they are entered on two screens. MFA increases confidence in the authentication process, but does not grant additional business permissions to the account.

A successful login also does not always prove the person is a fully verified real-world individual. The degree of linkage to real-world identity depends on the system’s enrollment and verification process. For self-registered accounts, the result may primarily prove control over the created account.

### 6.2. Logging in via IdP, SSO, and federation

An application can delegate authentication to an IdP instead of holding enterprise credentials itself. When using federation, the application verifies the result from a trusted source, then maps it to an internal user.

SSO can help users access multiple applications based on an existing authentication context. Each application still has its own account or principal representation, memberships, permissions, and sessions. A user logging in successfully at the IdP but being denied by the application due to an expired membership is a valid outcome.

OAuth 2.0 provides a framework for authorizing access to resources; OIDC adds an identity layer so applications receive authentication results. In the appropriate flow, ID tokens and access tokens have different purposes. A user does not become authorized on every API merely because an application received a login result.

### 6.3. Recovery and enrolling new methods

Account recovery, changing email, and adding authentication methods can change who controls the account. They must be treated as security operations, not mere profile edits.

If an account has strong MFA but the recovery flow allows someone without sufficient evidence to replace an authentication method, the effective protection can still be weakened. The system must define required evidence, notifications, administrative permissions, and handling of related sessions when sensitive changes occur.

## 7. A logged-in user does not necessarily have access rights

**Authentication** answers whether the system accepts the evidence about the subject. **Authorization** answers what the subject is allowed to do in the current request.

```text
Identity: which account is user-781?
Authentication: was this session validly established and maintained?
Authorization: is user-781 allowed to read invoice INV-104 belonging to company A?
```

An API should not accept `userId` from a browser and use that value as the caller’s identity. The principal must come from a verified session or access evidence. `userId` in parameters may be the target of an administrative operation, but does not thereby become the actor performing the operation.

### 7.1. Combining RBAC and attributes

RBAC organizes permissions into roles. ABAC evaluates attributes of the subject, resource, action, and context. In an invoice platform, the accountant role may allow reading, while membership and company attributes restrict which invoices can be read.

A conceptual policy:

```text
Allow user to read invoice when:
    account is allowed to operate
    AND membership in the target company is active
    AND has invoice:read permission within that scope
    AND invoice belongs to the assigned data scope
```

A job title “accountant” or a role name inside a token does not automatically replace all these conditions. Attributes used for permissions must come from trusted sources and have their updates managed per policy.

### 7.2. Ownership also needs to be defined

A user creating a resource does not always mean they can edit, delete, or share it forever. For example, an invoice creator may not be allowed to self-approve; once an invoice is finalized, both the creator and the accountant may be restricted from editing.

Therefore, `createdBy` is data that can serve policy, not a rule permitting all actions. Resource state and separation of duties must be considered when the business requires them.

## 8. From a user’s request to an access decision

Consider Lan viewing an invoice in company A. The application must use a verified principal and evaluate permissions on specific data.

```mermaid
sequenceDiagram
    actor Lan as Lan
    participant UI as User interface
    participant API as Invoice API
    participant Access as Account, membership, and permissions
    participant Data as Invoice store
    Lan->>UI: Open invoice INV-104 in company A
    UI->>API: Send request with session or token
    API->>API: Verify evidence and determine principal
    API->>Access: Fetch principal access context
    Access-->>API: Trusted status, scope, and permissions
    API->>API: Check read permission in company A
    API->>Data: Find invoice within permitted scope
    Data-->>API: Matching resource or no result
    API->>API: Apply resource conditions and record decision
    API-->>UI: Permitted data or denial response
    UI-->>Lan: Display result
```

Illustrative pseudocode:

```text
function readInvoice(request):
    actor = requireVerifiedPrincipal(request)
    access = loadTrustedUserAccess(actor.userId)
    require(access.accountStatus == "ACTIVE")

    requestedCompany = request.companyId
    membership = requireActiveMembership(access, requestedCompany)
    require(hasPermission(membership, "invoice:read"))

    invoice = findInvoice(request.invoiceId, membership.companyId)
    require(invoice exists)
    require(resourcePolicyAllows(actor, "read", invoice))

    recordDecision(actor, "invoice.read", invoice.id, "ALLOW")
    return permittedFields(invoice)
```

This is a responsibility model, not integration code for an IAM platform. Denial and error cases also need to be handled and recorded according to policy; the snippet shows only the main checks on the allow path.

`request.companyId` is the resource or scope the user wants to access. The system uses it only after checking the corresponding membership. The fact that the UI is displaying company A is not enough to allow the API to read A’s data.

If Lan changes the invoice ID to a resource belonging to company B, queries and policies must prevent out-of-scope data from being returned. List, search, file download, and report export features must also comply with this scope.

## 9. One user can have multiple sessions and devices

Account and session do not have a one-to-one relationship. Lan can simultaneously use a work computer and a phone. Each session may differ in authentication time, method used, lifetime, and accepted scope.

| Object | Typical change | What to avoid inferring automatically |
| --- | --- | --- |
| Account | Disabled, profile info changed, authentication method added | All sessions were terminated immediately |
| Membership | Changed company, collaboration period ended | All of the user’s permissions in other companies were also deleted |
| Application session | Expired or logged out of one application | The IdP session and all other applications have ended |
| Access token | Expired or rejected by a check mechanism | Refresh tokens, API keys, or other sessions are also unusable |
| Authentication method | Lost device, revoked key, or changed password | All previously issued access artifacts automatically became invalid |

### A session is a context, not a permanent snapshot of permissions

An application may store roles or attributes in a session to reduce lookups. If that data changes, the session may continue using old permissions until updated or expired.

The architecture needs to specify when permissions are reloaded, which data is allowed to be cached, and the mechanism to terminate or restrict sessions upon important changes. The contents of an already-issued token also do not automatically change after permissions in the database are revoked.

You should not solve every problem by forcing the user to log in again on every request. The system needs an appropriate balance between protection level, permission update latency, and usability, while still having a sound basis for current access decisions.

### Sensitive operations may require additional authentication

Changing MFA methods, granting administrative roles, or changing a payout account may require re-authentication or meeting a higher assurance level. However, additional authentication only strengthens evidence about who is operating; permission to perform the action still needs to be checked separately.

## 10. User lifecycle and permission lifecycle

For personnel, the access lifecycle is commonly viewed through three stages: **Joiner, Mover, Leaver**. For customers or partners, the terminology may differ, but there are still events when access needs start, change, and end.

### 10.1. Joining or registering

A user may arrive through hiring, a collaboration invitation, customer registration, or automated provisioning. The system needs to determine:

- Who is allowed to create an account or invite members to an organization.
- To what level identity and contact information are verified.
- When the account is activated and which authentication methods must be enrolled.
- On what basis initial permissions are granted, in which scope, and whether they are time-bound.

Verifying control of an email does not by itself prove that a person is an employee permitted to access all corporate data. With federation, successful authentication from a provider is also insufficient to create a membership in any organization.

### 10.2. Changing duties or organizational relationships

When Lan transfers from accounting to customer support, the system must review old permissions, not merely add new ones. Direct permissions, temporary roles, source groups, and target accounts may all be involved.

When Lan only leaves company A while retaining a valid membership in company B, it may be necessary to terminate access to A while keeping access to B. If the subject is suspected of system-wide account compromise, the remediation scope may be broader than one membership.

Therefore, you must distinguish events belonging to the account, to an organizational relationship, or to a specific permission. Merging all changes into one general flag easily causes under-revocation or over-revocation.

### 10.3. Ending access needs

When a user leaves the job or a contract ends, the account, permissions, sessions, and access artifacts must be handled within the required scope and timeframe. Outcomes must be tracked at target systems, not merely noting that a revocation request was sent.

Disabling access capability does not mean immediately deleting all related data. Invoices created by the user, approval history, and audit events may need to be retained per policy. The account record may be kept for reference while login capability is blocked.

### 10.4. Status is an intentional model

```mermaid
stateDiagram-v2
    [*] --> Pending: Create account or invite
    Pending --> Active: Complete activation conditions
    Active --> Suspended: Pause per policy
    Suspended --> Active: Restore after verification
    Active --> Disabled: End access
    Suspended --> Disabled: Terminate access rights
    Disabled --> Archived: Retain per policy
```

The diagram is an example of account statuses, not a mandatory list. Memberships, sessions, and authentication methods can have their own statuses. An `ACTIVE` account does not automatically make an expired membership valid again.

A temporary lock due to anomalous login can also differ from disabling due to termination. Unlocking should not inadvertently re-grant permissions that were revoked for business reasons.

## 11. Users when an application or workload acts on their behalf

Not every user-initiated request is processed directly in a single API call. Lan might click “export report”, after which the system queues a task for a workload to process.

At this point there are at least two pieces of information to distinguish:

- **Initiator or served party:** Lan, with her corresponding permission scope.
- **Party actually connecting and executing:** the report-export workload, with its own identity and technical permissions.

Authenticating the workload does not prove Lan has permission to read every invoice the workload can access. Conversely, knowing who Lan is does not allow an arbitrary service to use Lan’s permissions.

### 11.1. Avoid turning workloads into over-privileged proxies

Suppose a workload has system-wide read permission to perform certain operational tasks. If it accepts an arbitrary company code from the user and exports all data without checking authorization, the user can abuse the workload’s broad permissions.

You must determine who the job is being executed for, which scope was permitted, and which policy applies at runtime. User data in the job must come from a trusted flow, rather than trusting a client-sent `requestedBy` field.

### 11.2. Permissions can change while a job is queued

Lan has permission to request a report at 09:00, but has company A permissions revoked before the task runs. The system needs a clear policy: re-check current permissions, cancel the task, or proceed based on an independent business authorization approved with its own scope.

You should not let the decision depend accidentally on whether Lan’s token is still unexpired. Ability to download the report output also needs to be checked; being able to create a job does not mean being allowed to receive the data forever.

### 11.3. Consent and delegation do not grant unlimited permissions

In flows with user consent, the application may only use the access granted under the corresponding policy and scope. A user granting consent once does not give the application platform administration rights or permissions on data the user could not access in the first place.

Scopes can limit groups of actions, but the API still needs to check permissions on specific resources. Presenting a consent screen also does not replace protocol verification and permission enforcement at the resource holder.

## 12. Distinguishing actor and target account in administrative operations

Consider an administrator’s request to disable an account:

```text
POST /organizations/company-a/users/user-781/disable
```

In this request:

- The principal from the session or token is the **acting actor**.
- `user-781` is the **target account**.
- `company-a` is the **organizational scope targeted by the request**.

The backend must determine whether the actor is permitted to manage the target user within that scope. `user-781` in the URL must not be treated as the caller, nor may the actor be allowed to manage users in another company merely because they are an administrator in company A.

Changing roles, adding login methods, linking identities, and changing recovery information can all affect account control. A “profile manager” role should not implicitly include the ability to reset all authentication factors or self-grant sensitive permissions.

### Support access and controlled impersonation

Some applications allow support staff to view the user’s experience. If there is an ability to act on behalf of or impersonate, the scope, duration, approval, and prohibited actions must be clearly defined per product requirements.

Auditing should capture both the acting support staff and the represented user. If all events record only the target user, the system may misattribute a support staff action to the customer.

## 13. Responsibilities of the user and managing parties

Users participate in protecting accounts, but cannot replace system-side controls on their own.

| Participating party | Typical responsibilities |
| --- | --- |
| User | Use personal account per policy, protect authentication means, report loss or suspected compromise, request permissions according to duties |
| Manager or data owner | Confirm access needs, approve appropriate scope, and review permissions per responsibility |
| IAM team or delegated administrators | Manage accounts, identity sources, authentication methods, and provisioning/revocation per process |
| Resource-owning application | Verify access context and enforce permissions on actual data and actions |
| Operations and security teams | Monitor events, handle incidents, and verify access termination within assigned scope |

A user requesting a permission does not mean the system must grant it. An approving manager must also have authority matching the data or organization; an out-of-scope approval creates no valid basis.

### Why should shared accounts be avoided?

If multiple people use the same account, the system may only know that account operated, without knowing which specific individual performed it. Handling someone leaving the team is also difficult if the remaining people still need the same login secret.

Special accounts or emergency access, if they exist, need clear user management, scope, and auditing mechanisms. They should not become a regular access path outside the user lifecycle.

## 14. Auditing user actions

An event may need to distinguish:

```text
actor: user-admin-19
calling_workload: account-management-service
action: membership.disable
target_user: user-781
organization: company-a
result: SUCCESS
request_id: correlation identifier
```

This is an illustrative structure, not mandatory fields for every product. Depending on the action, the system needs to store timestamp, resource, outcome, authentication source, or administrative reason for investigation.

Notable events include account creation, login, recovery, identity linking, adding or removing authentication methods, granting permissions, revoking membership, ending sessions, and privileged operations.

Using stable identifiers helps correlate events even when the user changes email or name. Logs also need read access protection and integrity protection; do not log passwords, session cookies, secret keys, or full bearer tokens.

It is necessary to distinguish **a denied request** from **a successfully executed action**. A log line recording that a user sent a request is not enough to conclude data was modified. For important operations, events should reflect the actual outcome confirmed by the system.

## 15. Common mistakes

| Mistake | Consequence | Correct understanding |
| --- | --- | --- |
| Treating email as an immutable user identifier | Changing or reassigning email can break links or merge wrong accounts | Use stable internal identifiers and clear source-linking rules |
| Trusting client-sent `userId` or `role` | Caller can assume another person’s identity or permissions | Principal and permissions must be verified from trusted sources |
| Assigning a global role to a multi-organization user | Permissions in company A may be wrongly applied in company B | Bind permissions to the right membership and scope |
| Assuming MFA equals sufficient permissions | Authenticated user can still access wrong resources | Check authorization and business conditions separately |
| Only adding permissions when a user transfers jobs | Permissions accumulate beyond current needs | Review and revoke permissions that are no longer appropriate |
| Only locking the account at the IdP upon departure | Sessions, tokens, or target accounts may remain usable | Handle lifecycle across all relevant access paths |
| Treating recovery methods like ordinary profile info | Unauthorized party can take over account control | Protect credential and recovery changes as sensitive operations |
| Using workload permissions to fulfill any user request | Workload can be abused to read or edit data outside user permissions | Constrain job scope, requester, and delegation policy |
| Deleting a user means deleting all traces | Loss of business links and investigation capability | Separate access termination from data handling per retention policy |

## 16. Comprehensive example: Lan transfers duties

Initially Lan is an accountant at company A and has report-only viewing permission at company B. Lan logs in via the enterprise IdP, has a desktop session, and a pending report export job.

Later, Lan transfers to the support department of company A. The IAM model must accurately reflect each object:

1. **Account:** remains the same active human account, if there is no reason to terminate the account.
2. **Company A membership:** remains, but responsibilities and permissions change; old accountant permissions are reviewed and revoked per process.
3. **Company B membership:** changes only if the event or policy affects this relationship; support permissions from A must not be automatically added to B.
4. **Existing sessions:** old permissions cached in sessions, tokens, or caches are handled according to defined update and revocation mechanisms.
5. **Pending job:** evaluated under the policy for unexecuted tasks and permission to receive results, not solely by permissions at button-click time.
6. **Auditing:** records who or which source triggered the change, revoked permissions, new permissions, and outcomes across relevant systems.

This example shows a user’s lifecycle is not just creating and deleting one data row. It is necessary to manage access relationships and artifacts enabling the user to interact with the system.

## 17. Questions when modeling users in IAM

When encountering an object named `User`, determine:

- Does the object represent a person, an account, or a principal in a specific scope?
- Which identifier is stable, which source confirms identity, and who may modify each attribute?
- Can a user have multiple accounts, login sources, organizations, or sessions?
- At what scope are roles and permissions attached; what is the authoritative source when permissions change?
- How are authentication, recovery, and account linking controlled?
- When a workload or support staff acts on behalf of the user, does the system preserve the identities of all parties and the basis of delegation?
- When the user changes duties or access needs end, which permissions, sessions, and access artifacts must be handled?
- Can you trace who performed what action, on which object, and with what outcome?

Answering these questions helps connect the user model properly with authentication, MFA, sessions, RBAC, ABAC, SSO, OAuth/OIDC, permission lifecycle, privileges, and auditing in an IAM system.
