# Identity creation

## 1. Identity creation establishes an initial trust relationship

Tomorrow, a new employee starts work. The HR system sends an onboarding event, a manager submits another account provisioning request, and the user attempts their first SSO login. If each path creates a user independently, the organization may end up with three profiles for the same person, multiple different permission sets, and no clear knowledge of which accounts must be revoked when the work relationship ends.

**Identity creation** is the process of establishing an identity record within a management scope, binding it to a subject and an authoritative source, and preparing the necessary accounts or access relationships. This is the starting point of the identity lifecycle in IAM. The outcome must provide a stable identifier, clear provenance, controlled state, and an accountable party for that identity relationship.

This process typically involves multiple decisions: who is allowed to request creation, which sources are trusted, whether a suitable profile already exists, which attributes are accepted, whether identity proofing is required, where accounts are created, and when they are permitted to operate. A command inserting a record into a `users` table performs only a small part of the work.

In this lesson, the primary example is an enterprise project portal with employees, contractors, and invited guests. The data structures, state names, and workflows are illustrative designs, not mandatory models of a product or claims of compliance.

After this lesson, learners can:

1. Distinguish the creation of identity profiles, accounts, login bindings, and permissions.
2. Select initiation sources and stable identifiers according to the appropriate trust scope.
3. Design a workflow that prevents duplicates under concurrent requests or repeated events.
4. Control activation, authenticator binding, and initial entitlement assignment.
5. Explain the roles of SCIM, SSO, and JIT in the identity creation flow.

## 2. Distinguish the objects being created

In a small system, multiple objects may reside in the same table. However, their meanings must be distinguished to prevent a change from affecting the wrong scope.

| Object | Role | Example |
| --- | --- | --- |
| Subject | Person or workload managed by the system | An employee, a contractor, a deployment pipeline |
| Identity profile | Record representing the subject within a management scope | `identity-demo-042` in enterprise tenant A |
| Account | Record in a system enabling the subject to use a service | Directory account, project portal account, separate administrative account |
| External identity link | Mapping of results from a source or IdP to an internal profile | HR profile reference or IdP issuer and subject pair |
| Authenticator | Means of proving control over an account | Passkey, security key, or password per policy |
| Membership | Participation relationship in a tenant, group, or project | Member of project Alpha from start date to end date |
| Entitlement | Permission to perform actions on resources | Read repository Alpha, approve a request type |

One person may have a day-to-day work account and a separate administrative account. One person may also participate in multiple tenants. This does not mean all of their accounts should automatically be merged into a single global identity with the same permissions.

The scope must be chosen upfront: unique within a directory, a tenant, or an administrative domain. Links across scopes require separate trust bases and controls, especially when linking could expose data or transfer permissions.

NIST SP 800-63A-4 describes a subscriber account with a unique identifier and a record related to proofing, attributes, and authenticators. An account may also be created while not yet identity-proofed if the service supports that case and records the state accurately. Therefore, "having an account" does not automatically mean "having verified real-world identity." [NIST: Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).

Similarly, a verified email only provides evidence of address control within the verification context. It does not by itself prove an employment relationship, authority to represent an enterprise, or administrative privileges.

## 3. Identify sources authorized to initiate identities

Each creation path must define who is authorized to initiate it and which attributes are trusted from that path. The same API may serve multiple subject groups, but the same defaults should not be used for all of them.

| Group and initiation path | Possible source in example | Conditions to define |
| --- | --- | --- |
| Employee | Integrated HR system | Source record ID, start date, onboarding status, reporting relationship |
| Contractor | Contract management system or delegated point of contact | Sponsor, project scope, relationship duration, and revocation responsibility |
| Invited guest | Inviter with authority on the tenant or project | Invitation authority limits, target recipient, invitation expiration, and granted scope |
| Self-registered user | The registrant themselves | Self-asserted data properly marked; only baseline permissions appropriate for the service |
| User via JIT | Trusted IdP in tenant configuration | Valid login result, creation rules, and membership conditions |
| Workload | Accepted control plane or deployment pipeline | Owner, environment, purpose, credential issuance source, and lifetime |

A corporate email domain does not substitute for a work relationship record. A client-submitted `department` value does not prove the user belongs to that department. An identity creation API must also not allow self-registering users to choose `role = admin` or self-assert that MFA has been completed.

Provenance should be recorded per attribute group. For example, a user may edit their display name, while employee status is managed by HR and project roles are approved by the project owner. If every source can overwrite every field, a profile update can become a self-escalation path.

An initiation source can also malfunction or be compromised. Integration accounts need permissions scoped to the exact tenant, object type, and operation. A standard employee feed should not by default be able to create platform-wide administrators.

## 4. Design stable identifiers and uniqueness scopes

### 4.1. Use internal identifiers separated from mutable information

An identity profile should have a stable internal identifier, issued by the system using an appropriate mechanism and guaranteed unique at the storage layer. Random codes carrying no personal information typically help avoid technical coupling to emails or usernames.

Emails can change, names can collide, and usernames can be reassigned per policy. Therefore, they should not be the sole basis for deciding that two records represent the same subject. Do not use government ID numbers as technical keys merely for convenience in joining tables when an internal ID satisfies the need.

Unpredictable identifiers also do not replace authorization. The API must still verify that the subject has permission to read or modify the referenced record.

### 4.2. Source identifiers must be namespaced

`worker-042` in enterprise A's HR is not necessarily the same person as `worker-042` in another source. An illustrative mapping key could be:

```text
SourceBinding:
  tenant_id
  source_system
  source_subject_id
  identity_id

Unique constraint in the example design:
  (tenant_id, source_system, source_subject_id)
```

The source must define which reference is stable and whether it can be reused. If a contract ID changes with each renewal, it may represent a work relationship rather than a human being. Do not use a relationship ID as a person ID without clarifying that distinction.

When a former employee returns to work, the system needs rules to decide whether to create a new work relationship, reuse a confirmed identity profile, or route to reconciliation handling. Do not simply search for the old email and automatically restore all previous permissions.

### 4.3. For OIDC, do not use email as the linking key

OIDC defines the `iss` and `sub` pair as the stable identifier that an RP can rely on within the protocol context; email does not carry the same uniqueness and stability guarantees. Only use these values after validating the login result and the trusted IdP. [OpenID Connect Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Example mapping for an application within a tenant:

```text
LoginBinding:
  tenant_id
  trusted_connection_id
  issuer
  subject
  identity_id
```

`trusted_connection_id` references the server-managed IdP and application configuration. The tenant must not be inferred solely from an arbitrary parameter sent by the browser. With pairwise subjects, the same person may have different `sub` values across client contexts; do not automatically link across applications by guesswork.

## 5. Minimum attributes and data provenance

An identity creation record needs sufficient information to operate and manage the lifecycle, but should not become a full copy of the HR file.

| Information group | Example internal fields | Purpose |
| --- | --- | --- |
| Identity and scope | `identity_id`, `tenant_id`, subject type | Identify the object and management boundary |
| Source | Initiation source, source reference, data version | Reconciliation, duplicate event handling, and traceability |
| State | Profile state, missing conditions | Prevent use before conditions are met |
| Relationship | Sponsor, relationship type, start and end dates | Establish accountability and conditions to retain permissions |
| Contact channel | Required address and verification status | Notifications, invitations, and account operations |
| Assurance | Proofing status and related evidence when required | Avoid confusing self-asserted data with verified data |
| Governance | Creation timestamp, creating person or service, policy version | Investigation and explaining decisions |

Field names are application suggestions, not a mandatory list. If real-world identity is not needed for the service, do not automatically require ID document photos or biometrics simply because an account is being created.

Each attribute needs rules for write authority and changes. A system may retain both self-asserted and reconciled values, but must prevent self-asserted values from silently replacing evidence used for access decisions.

Statuses such as `email_verified`, `proofing_completed`, or `mfa_enrolled` must be established by an authoritative workflow. A public account creation endpoint must not accept these fields from the client and trust them as-is.

## 6. Separate pre-creation from permission to use

An enterprise may prepare directory and application accounts ahead of a start date to reduce waiting time. That does not mean the user is allowed to access business data as soon as the record is created.

Profile states can be separated from usage conditions:

| State component | Example | Question answered |
| --- | --- | --- |
| Initiation record | REQUESTED, APPROVED, CANCELLED | Is the creation request still valid? |
| Provisioning | NOT_STARTED, IN_PROGRESS, PARTIAL, COMPLETE | How far along is target account creation? |
| Activation | NOT_READY, INVITED, ENROLLMENT_PENDING, READY | Has the recipient completed the required setup steps? |
| Work relationship | NOT_STARTED, CURRENT, ENDED | Is the relationship authorizing access currently effective? |
| Access | DISABLED, ENABLED, SUSPENDED | Does the system allow use according to policy? |

Do not overload every meaning into a single `active` field. An account may have finished being created in the directory while application provisioning is still incomplete; or an invitation may have been accepted before the start date has arrived.

An illustrative activation condition is:

```text
Business access may be opened when:
  the request remains approved
  and the work relationship is currently effective
  and proofing is completed if required by policy
  and account binding and enrollment have been verified
  and mandatory target accounts are ready
  and the initial permission set has been determined
  and no current cancellation or hold state exists
```

This is a design condition, not a check performed only in the UI. APIs and applications protecting data must check the corresponding access state or conditions.

If there is a pre-start-date onboarding flow, a separate scope can be granted to complete formalities. Onboarding permissions must be clearly defined and must not automatically open access to project data repositories.

## 7. Controlled identity creation workflow

```mermaid
flowchart TD
    A["Receive request from authenticated source"] --> B["Check creation permission and tenant scope"]
    B --> C["Validate data and source rules"]
    C --> D{"Matching source mapping already exists?"}
    D -->|"Yes"| E["Reconcile and return result or handle conflict"]
    D -->|"No"| F["Create profile and mapping in transaction with unique constraint"]
    F --> G["Record provisioning intent and audit trail"]
    G --> H["Create target accounts in a safe state"]
    H --> I["Invite the right person and complete enrollment"]
    I --> J{"All activation conditions still satisfied?"}
    J -->|"No"| K["Keep restricted or handle missing items"]
    J -->|"Yes"| L["Grant approved permission set and allow use"]
```

### 7.1. Enforce creation permissions on the server

The caller must be authenticated, authorized to create the corresponding identity type, and restricted to the resource scope. If a manager is only allowed to invite guests to a single project, they must not be able to create tenant-wide members by modifying the request body.

Writable fields must be restricted. The server issues the internal identifier, selects the policy source, and establishes security state. The client only submits fields that its role is permitted to propose.

For self-registration APIs, abuse controls such as rate limiting mass creation and bulk invitations are required. Responses to unauthenticated users should also avoid disclosing internal profiles outside the scope they are permitted to know.

### 7.2. Deduplicate using authoritative keys

First, look up a mapping from an accepted stable source. If found, this may be a duplicate request or a relationship update, not a reason to create a new person.

If only a matching name or email is detected, handle it according to reconciliation policy. Do not automatically merge profiles because they share a name; do not automatically grant an old account's permissions to a new person just because a mailbox was reassigned.

Checking "does not exist yet" in application code does not prevent two concurrent requests. A unique constraint in the database or equivalent storage mechanism is required, along with deterministic conflict handling.

### 7.3. Use idempotency for repeated requests

Idempotency in this flow means that reprocessing the same valid request does not generate additional identities or unintended side effects.

An idempotency record should be scoped to attributes such as tenant, caller, operation type, and request ID. The same key with different content must report a conflict; it must not return success for new unprocessed data. Every call must still check permission to access the result.

A request's idempotency key and a source identity correlation key solve two different problems. A source may send the same employee in two requests with different request IDs; the source mapping and unique constraint must still prevent duplicate creation.

The following pseudocode illustrates an internal creation operation, not a complete production implementation:

```text
createIdentity(caller, tenant, request):
    authenticateAndAuthorize(caller, tenant, "identity:create")
    input = validateAllowedFieldsAndTrustedSource(request, caller)
    requestKey = scopeRequestKey(tenant, caller, input.requestId)

    begin transaction:
        lockOrCreateRequestRecord(requestKey)
        ensureSamePayloadOrReject(requestKey, input)

        if completedResultExists(requestKey):
            return authorizedStoredResult(requestKey)

        binding = findSourceBinding(tenant, input.source,
                                    input.sourceSubject)
        if binding exists:
            result = reconcileOrReportExisting(binding, input)
        else:
            identity = insertIdentityWithServerGeneratedId(input)
            insertUniqueSourceBinding(identity, input)
            insertProvisioningIntent(identity, input.policyVersion)
            insertAuditEvent(identity, caller, input.requestId)
            result = pendingResult(identity)

        storeRequestResult(requestKey, result)
    commit transaction

    return result
```

Abstract functions must be implemented with concrete rules, especially locking, compared data, and how unique constraint violations are handled. Do not hold a database transaction open long simply to wait on external APIs.

## 8. Distributed provisioning and partial failure handling

Identity creation often entails creating directories, application accounts, and memberships. These systems do not share a single database transaction. The directory may have finished creating while the project application is temporarily down.

One design pattern is to record the profile together with **provisioning intents** in the internal transaction, then process those intents after commit. The transactional outbox pattern is one option to avoid losing requests between saving data and publishing messages. It does not automatically provide exactly-once processing across all target systems; consumers still need idempotent handling and state reconciliation.

For each target system, store at least the target account reference, desired state, observed state, attempt count, and structured error. On retry, reconcile using the accepted mapping before calling create again.

Do not collapse partial failures into "user ready." The account can be kept in a restricted state until all mandatory components are complete. If an optional application is not yet ready, policy may allow other functions; this must be a deliberate decision.

### 8.1. Newer state must win over stale creation tasks

Suppose HR cancels onboarding after the provisioning request has already entered the queue. A slow worker must not rely purely on the stale payload and create and activate the account.

Current version or desired state must be checked before critical steps. If a stale command still created an account in an external system due to a race condition, reconciliation must detect it and bring the account to a safe state according to the current decision.

Message arrival order is not always business order. If using source versions, their scope and meaning must be understood; do not arbitrarily compare timestamps from systems with different clocks and assume the later-arriving data is more accurate.

### 8.2. SCIM is a provisioning protocol that requires dedicated mapping

SCIM provides schemas and protocols for exchanging user and group resources. In RFC 7643, `id` is assigned by the service provider and is a stable identifier that must not be reassigned; `externalId` is provided by the provisioning client, scoped to the provisioning domain, and is not guaranteed unique by the server by default. [RFC 7643, Section 3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

The user creation example below uses hypothetical data; this is only one part of the provisioning flow:

```http
POST /scim/v2/Users HTTP/1.1
Host: directory.example
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "hr-demo:person-042",
  "userName": "new.member@example.invalid",
  "displayName": "Demo Member",
  "active": false
}
```

The example omits authentication credentials; a real integration must authenticate and authorize the provisioning client. Never put real credentials in documentation or logs.

RFC 7644 specifies `201 Created` on successful creation and `409 Conflict` with error `uniqueness` for uniqueness conflicts. A conflict error is not proof that two profiles belong to the same person; the connector needs authoritative reconciliation. [RFC 7644, Section 3.3](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.3).

Do not treat `externalId` as an idempotency key automatically enforced by SCIM. It is also necessary to verify how the target system interprets `active: false`, particularly its impact on login, local account paths, and existing tokens. Storing a flag does not by itself prove all access paths are blocked.

SCIM does not replace user authentication. SSO handles the login flow and conveys identity results; provisioning prepares and maintains resources in target systems. An application may require both.

## 9. Secure activation and enrollment

Once an account is prepared, it is necessary to ensure the right person completes setup. An "account created" message should not contain a long-lived password or a shared administrative secret.

### 9.1. Invitations must have purpose and scope

An invitation design can use a sufficiently strong random token, stored in a securely verifiable form on the server, time-limited, and single-use. The invitation record is bound to the tenant, intended account, purpose, inviter, and acceptance conditions.

A token sent to a particular channel only provides evidence corresponding to that channel. If stronger verification of identity or work relationship is required, additional policy steps must be completed; do not automatically elevate the meaning of an email invitation.

Do not activate an account or consume an invitation solely on an HTTP GET to the link. Email scanners may open URLs automatically. State changes require a deliberate confirmation step and server-side checks.

When the recipient completes it, the server re-checks that the invitation is still valid, in the right tenant, unused, the inviter still holds authority, and the creation request has not been cancelled. Acceptance conditions must match the recipient's profile; do not allow an arbitrary logged-in user to claim an account simply by clicking a link.

Token consumption and related state updates must be handled consistently so two concurrent requests do not both succeed. If external side effects must be created, record retryable intents rather than assuming all steps share a single transaction.

### 9.2. Authenticator binding must be decided by the proper workflow

The passkey or MFA registration flow must be bound to the right account and enrollment session, with server-side result verification per the applicable protocol. Do not accept `mfa_enrolled = true` self-reported by the frontend.

If password authentication is used, password handling and setup must follow appropriate authentication policies. Avoid requiring administrators to know a user's long-term password or sending the same secret to multiple accounts.

In an SSO-only model, the application may not need to create a local password. If a local login path still exists, it must be managed as a separate authentication path; do not inadvertently allow this path to bypass SSO requirements.

### 9.3. Completing enrollment does not mean all permissions are granted

A user may have registered an authenticator but not yet reached their start date, lack project approval, or have had their contract cancelled. Before allowing business access, re-evaluate current conditions and grant only the approved scope.

## 10. JIT and the risk of mis-linking accounts

**Just-in-time provisioning**, or JIT, creates an application record when a user logs in validly for the first time according to policy. JIT is useful when accounts do not need to be pre-created in every application, but a single successful login does not automatically grant permission to join a tenant.

The application must define which IdPs are trusted in the tenant, who is eligible for new creation, and which claims are allowed to influence membership or roles. Claims and configuration must be verified on the server using an appropriate protocol library; do not merely decode the token and trust its contents.

An illustrative JIT flow:

1. Verify the authentication result and trust relationship with the IdP per the selected configuration.
2. Look up the login binding by issuer, subject, and appropriate application context.
3. If a binding exists, verify current status and membership before use.
4. If none exists, check policy allowing new creation and tenant conditions.
5. Create the profile or place it in a pending state per policy; grant only the defined baseline permission set.
6. If there are signs of overlap with an existing account, use an authoritative linking flow instead of auto-merging by email.

### 10.1. Do not auto-merge accounts solely on matching email

Suppose an account was pre-created using an unverified self-asserted email. Later, the real mailbox owner logs in via SSO. If the application automatically merges into the old record and retains authenticators or links registered by the earlier creator, it may leave an access path open to someone who is not the legitimate account owner.

Another scenario is when an enterprise reassigns a departed employee's email address to a new hire. Merging by email can erroneously transfer historical data and permissions.

A linking flow needs appropriate proof of control over the involved accounts, status checks, and handling of old login methods. For cases with insufficient evidence, route to an authorized recovery or support workflow; do not auto-merge just to let the user log in faster.

When migrating IdPs, also do not assume the new `sub` matches or can be derived from the old email. Migrating a binding must be a managed and auditable operation.

## 11. Initial entitlements and privileged identities

Default permissions are part of identity creation design. A new employee may need to view the onboarding portal; that does not mean reading every project or administering the application.

RBAC can be used to map a verified role to a permission group, and ABAC to add conditions such as tenant, project, or active relationship. Both require authoritative attribute sources. If the client can edit `department` and receive the corresponding role, the authorization model trusts the wrong data source.

Sensitive permissions require approval or a separate workflow, with appropriate scope and duration. Do not clone all permissions of a colleague simply because two people share a job title. The existing employee may have accumulated exceptions unnecessary for the new hire.

Administrative accounts should have a clear purpose, be linked to an accountable subject, and be created via an authorized path. If a person needs a separate administrative account, that account should not be generated automatically from every employee onboarding event.

Creating a tenant's first administrator is a bootstrap scenario that must be designed in advance. Do not expose a public API following a "first to register becomes tenant owner" rule without verifying ownership or authority over that tenant.

### 11.1. For workloads, establish owner and environment at creation

A workload does not have a lifecycle like an employee. The creation record must identify which service or pipeline, which environment, the accountable person or team, required resources, and termination conditions.

Prefer credential issuance mechanisms suited to the platform and lifetime, such as workload identities issued through a trusted execution environment. Do not manually create an indefinite shared password and put it into multiple repositories.

If the workload creator leaves the organization, workload ownership must be transferable and related credentials must be managed. Do not leave a critical service account existing with no one responsible for determining whether it is still needed.

## 12. End-to-end example: one employee and multiple creation requests

Suppose enterprise A creates project access for an employee with source reference `hr-demo:person-042`. This is hypothetical data; the timestamps only illustrate the business sequence.

| Event | Desired behavior | Control basis |
| --- | --- | --- |
| HR sends onboarding record before start date | Create one profile in tenant and prepare account in a state with business access not yet opened | Authorized HR source; stable source reference; start date kept separate |
| Manager submits request to add same person to project Alpha | Attach permission request to authoritative profile; do not create a new person just because of a different request | Source mapping and controlled reconciliation workflow |
| HR event is resent | Keep one profile and do not send duplicate side effects outside policy | Unique constraint, idempotency, and provisioning intent tracking |
| Directory finished creating, project app times out | Save incomplete state; reconcile before retrying | Target account mapping and distinguishing observed state from desired state |
| User logs in via SSO for the first time | Find matching binding or handle JIT creation per policy; do not auto-merge by email | Verified OIDC result, trusted IdP configuration, and linking rules |
| User completes enrollment before start date | Grant onboarding scope only if designed; project permissions remain pending conditions | Separate enrollment from relationship effectiveness and authorization |
| HR cancels onboarding while tasks are still pending | Block activation, handle created accounts, and prevent stale tasks from reopening | Current state, source version, and target system reconciliation |

If the system has only a `created = true` field, it is hard to know which step the account is waiting on and who needs to act. Meaningful state records help operators resolve incidents without having to grant overly broad temporary permissions.

## 13. Auditing, data, and accountability from creation

An identity creation audit event should indicate which person or service made the request, the target tenant and identity, source reference, outcome, reason code, policy version, and task correlation ID. Record separately the timestamps of request receipt, record creation, target account creation, and permission opening when these milestones differ.

Do not log passwords, invitation tokens, integration credentials, or full identity evidence. Internal references are usually sufficient for traceability; raw data should only be kept where there is an appropriate purpose and access control.

Accountabilities must be clear from creation:

- Source owners are responsible for data and events within the source's scope.
- Relationship owners or sponsors are responsible for confirming usage need.
- The IAM team is responsible for identity mapping, enrollment, and lifecycle management mechanisms within the deployment scope.
- Application owners are responsible for account mapping, permission sets, and enforcing access conditions in the application.
- Authorized operators handle failed records, with justification and change trails.

Useful operational indicators include detected duplicate creation rate, number of pending profiles without an owner, prolonged provisioning failures, accounts created but not activated, and accounts whose requests were cancelled yet still exist in target systems.

Measure time to properly scoped usability, not just time to insert a row in the database. A flow that returns HTTP success very quickly while leaving behind an account without MFA or with uncontrolled permissions has not fulfilled the goal of identity creation.

## 14. Essential requirements of an identity creation design

A complete design must be able to answer the following questions:

1. Who is authorized to initiate, for which subject types, and in which tenant?
2. What are the internal identifier, source reference, and login binding key?
3. Which source has write authority for each attribute, state, and relationship?
4. When two requests run concurrently or an event is resent, how does the system maintain one valid result?
5. What happens when one target system has created the account while another fails?
6. When a request is cancelled, can stale tasks and old invitations still trigger activation?
7. On what basis is the person completing enrollment bound to the right account?
8. How are initial permissions, sensitive permissions, and relationship durations decided separately?
9. Under what accountabilities are records audited, reconciled, revoked, and processed for data lifecycle?

Identity creation lays the foundation for the entire identity lifecycle. When identifiers, provenance, states, and initial permissions are clearly separated, subsequent steps such as role changes, SSO linking, recovery, and revocation have a consistent basis on which to operate.
