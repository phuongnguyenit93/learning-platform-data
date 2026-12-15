# Identity lifecycle

In the **Identity assurance** chapter, **identity lifecycle** refers to the entire process by which a digital identity is **requested, established, bound to a subject, used, modified, reviewed, suspended, recovered, terminated, and handled after termination**. The lifecycle encompasses not only login accounts, but also identifying attributes, links between identities and individuals or workloads, authentication methods, associated relationships and privileges, change history, and the evidence used to verify the correctness of each decision.

A user may register an online learning platform account, verify an email, become a learner, be assigned as a teaching assistant, transfer schools, lose an authentication device, have the account suspended due to suspected compromise, and eventually request account closure. At every state transition, a discrepancy can cause the **wrong person to receive privileges**, a **legitimate user to lose access**, or **old privileges to remain active after conditions expire**.

Merely having an "Account disabled" screen is not enough to prove that every prior session, token, cloud permission, API key, shared access, or delegated job has lost its ability to have an impact. **Identity lifecycle assurance** answers the questions: what rules does the organization have for managing identities, are those rules accurately enforced across relevant systems, and what evidence is sufficient to trust that they continue operating properly over time?

This lesson belongs to the **SECURITY_SECURITY_ASSURANCE** module, focusing on evidence-based assessment that a system meets security objectives through risk analysis, requirements, security controls, testing, auditing, finding remediation, and continuous security assurance across development and operations. Therefore, we do not just study identity states—we also design a **traceability chain from risk → lifecycle requirement → control → test/evidence → assessment → remediation → residual risk**.

## 1. Learning outcomes

After completing this lesson, you will be able to:

1. Distinguish **identity**, **digital identity**, **account**, **principal**, **credential**, **authenticator**, **session**, **entitlement**, and **identity lifecycle**.
2. Describe the steps to create, verify, link, activate, modify, lock, recover, disable, and handle post-lifecycle identity data.
3. Identify *authoritative sources* and how IAM/IdP systems, Java applications, SaaS, HR, or academic systems must synchronize.
4. Understand the difference between **identity proofing assurance**, **authentication assurance**, and **federation assurance**, without equating identity verification with successful login.
5. Build security invariants for each state transition; design positive, negative, system-failure, duplicate-request, and out-of-order event tests.
6. Verify the lifecycles of **users, workforce, partners, privileged accounts, and non-human/workload identities**.
7. Assemble evidence dossiers for provisioning, role changes, revocation, recovery, and timely, scoped deletion.
8. Apply Claim–Argument–Evidence, distinguishing **control failure**, **evidence gap**, approved exceptions, and residual risk.
9. Establish metrics, reassessment triggers, and a continuous identity assurance program for distributed systems.

## 2. What is the identity lifecycle and why does it matter?

### 2.1. Identity is more than a username

A **digital identity** is a set of information, identifiers, and relationships a system uses to recognize a subject within a context. A subject may be a human or a workload/service. An individual may have multiple accounts, an account may receive various privileges over time, and an email address **is not necessarily a stable, unique identifier or proof of real-world identity**.

Examples:

- **Learner:** has an internal learnerId, contact email, course access privileges, login sessions, and class transfer history.
- **Instructor:** has a teacherId, class assignment relationships, authentication methods, and permissions to edit grades or export reports.
- **Operations staff:** has an employee ID, IdP account, cloud roles, and time-bound production privileges.
- **Workload:** has a service identity, namespace, API call permissions, credentials, and a technical owner.
- **Partner:** has a support account or OAuth client with specific data scopes and access terms.

A system must distinguish **the subject's identifier** from **granted privileges** and **the evidence allowing trust in that identifier**.

### 2.2. Easily confused concepts

| Term | Meaning | Examples and notes |
|---|---|---|
| **Identity** | Information/identifier representing a subject within a scope | Learner 1784 in the learning system |
| **Account** | Record or entity serving interaction with a system | An account in the IdP and an account in learning-api may differ |
| **Principal** | Identity used by the system in an authentication/authorization context | Principal derived from a verified token |
| **Identifier** | Value referencing a subject | A UUID is more immutable than a mutable email |
| **Identity proofing** | Process of collecting/verifying evidence to establish the link between a claimed identity and a subject | Real-world identity verification when required by objectives |
| **Credential** | Information/object used as a basis for authentication or asserting rights, depending on the system | Credential or identity confirmation in a workflow |
| **Authenticator** | Factor or means of proving control during authentication | Passkey, hardware key, suitable authenticator app |
| **Authentication** | Process of verifying that the subject attempting access controls a valid authentication factor | Successful login |
| **Session** | Interaction state maintained after authentication | Browser session or admin session |
| **Authorization/entitlement** | Permission to perform an action on an object in context | Instructor allowed to export class 42 data |
| **Directory/IdP** | System storing identity data or providing authentication | Corporate IdP, identity directory |
| **Lifecycle event** | Event changing identity/privilege status | Learner transfers schools, employee resigns |
| **Deprovisioning** | Removing access/accounts from in-scope systems | Revoking roles and invalidating sessions |
| **Deletion/retention** | Handling identity data after termination per obligations | Account disabled, but record retained with limits |

**Successful authentication** does not automatically prove initial identity details were verified to a high level, nor does it **prove the user has privileges** over all data. Identity lifecycle connects to access control, but the two concepts are not identical.

### 2.3. Three major risk groups

1. **Misbinding:** creating or linking an account to the wrong individual, or allowing an actor to hijack an account during registration/recovery.
2. **Incorrect state:** account is locked yet tokens remain valid, class transfer permissions are not updated, duplicate accounts receive different privileges.
3. **Improper authority:** granting privileges without approval, self-escalation, support/vendor accounts retaining access after an engagement ends.

An identity assurance program must examine all three groups rather than checking only password policies.

## 3. Conceptual identity lifecycle

An illustrative state model:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> ProofingPending: Collect/verify information
    ProofingPending --> Active: Verify/approve per policy
    ProofingPending --> Rejected: Criteria not met
    Active --> Active: Change attributes, roles, authenticators
    Active --> RecoveryPending: Loss of control over factor
    RecoveryPending --> Active: Verified recovery
    Active --> Suspended: Risk, inactivity, or by request
    Suspended --> Active: Authorized reactivation
    Active --> Deprovisioning: End of status/relationship
    Suspended --> Deprovisioning: Termination
    Deprovisioning --> Retained: Revoke and retain record per obligations
    Retained --> Deleted: Retention expired and deletion permitted
    Rejected --> Retained: Minimal retention if needed
    Deleted --> [*]
~~~

This model is **not a mandatory standard state machine**. Some systems do not require real-world identity proofing, some must suspend rather than delete, some accounts may only be archived, or a separate **Compromised/Locked** state may be needed. Steps and transitions must be selected based on identity type, risk, and obligations.

### 3.1. Event-driven model

| Phase/event | Trigger condition | Control decision needed | Outputs and evidence |
|---|---|---|---|
| **Request/enrollment** | User or system requests identity creation | Who is allowed to register, what data must be collected? | Request, source, and consent/approval where applicable |
| **Proofing/verification** | Need to verify identity or channel control | What evidence is sufficient for the risk? | Verification result, method, limitations |
| **Account binding** | Linking subject, account, and identifier | Is there risk of miscreation or duplicate linking? | Source mapping, uniqueness/linking decision |
| **Credential/authenticator enrollment** | Attaching authentication method | Who controls the factor, is takeover prevented? | Enrollment event, verified binding, method |
| **Activation/provisioning** | Activation criteria satisfied | What minimal privileges and scopes are granted? | Account state, entitlement grant, approval |
| **Use/monitoring** | Login, session refresh, using privileges | Are AuthN/AuthZ and logging working properly? | Login tests, events, reviews |
| **Change/mover** | Changing role/class/unit | Are old privileges removed before/after adding new ones? | Before/after access, effective permissions |
| **Suspension/lock** | Alert, loss of status, or temporary lock decision | Which access paths need blocking? | State change, session/token behavior, tests |
| **Recovery/rebinding** | Lost device/credential or account recovery | Is the rightful subject verified and fake actors blocked? | Recovery approval, proof, credential replacement |
| **Termination/deprovisioning** | End of relationship, contract expiry, account closure | Which accounts/privileges/sessions/tokens must be revoked? | Revocation events, downstream confirmation |
| **Retention/deletion** | End of active use or retention period | What data must be kept/deleted per obligations? | Retention rule, deletion/exception record |

Each phase does not necessarily happen only once. A subject may **change roles, add authenticators, change emails, or recover multiple times**. When an event fails, the system must know which state was reached and how to proceed safely.

## 4. Identity assurance vs. access control assurance

**Identity assurance** asks: *What basis do we have to trust that the subject's digital identity, bindings, and authentication methods are accurate in the request context?*

**Access control assurance** asks: *What basis do we have to trust that actions on resources are allowed or denied according to policy?*

They are connected but can fail independently:

| Scenario | Identity assurance | Authorization assurance |
|---|---|---|
| User is properly verified but mistakenly granted an admin role | Subject binding may be accurate | Privilege granting failed |
| User logs in with a strong factor, but account was hijacked during recovery | Binding/authentication lifecycle was weakened | Access decision may enforce policy accurately for an already-hijacked account |
| Legitimate instructor attempts to view another class | Identity may be trustworthy | Object-level authorization must deny |
| Account is disabled in IdP, yet application lets old sessions access | Lifecycle and session linkage failed | PEP may also lack a denial condition |
| Service account has no owner, with an active secret | Workload identity and governance missing | May also hold privileges beyond required scope |

A good assurance program does not conclude "identity is assured" simply because MFA is enabled. It must examine **subject provenance, account binding, credentials, change events, entitlements, sessions, and recovery channels**.

## 5. Proofing, authentication, and federation assurance

### 5.1. Identity proofing

**Identity proofing** establishes a confidence level that a claimed identity corresponds to a subject according to its intended use. Not every online learning app needs high-level legal verification for every user. An account that only views free lessons can have different requirements from someone issued professional certifications, signing documents, or operating production systems.

Control questions:

- Does the intended use require verifying real-world identity?
- Are the data/documents or confirmation sources used trustworthy and legally appropriate?
- Does the verification channel only prove **control over email/phone** or verify the actual **person**?
- Is proofing evidence protected and stored minimally?
- When fraud or duplicate identities are suspected, what is the handling and reassessment workflow?

Email confirmation verifies **control of a channel at a point in time**; it should not be interpreted as having fully proven a real name or real-world attributes.

### 5.2. Authentication assurance

Once an identity/account exists, a system needs to confirm that the person logging in controls a valid authenticator. Assurance depends on the method, phishing resistance, enrollment process, session rules, and business risk.

Questions to verify:

- Through what workflow is an authenticator linked to the right account?
- Can a new factor be added using privileges from a weaker session?
- Is there a recovery path that defeats MFA/step-up?
- Is the authentication method enforced across **all relevant paths**?
- Can sessions/refresh tokens still be used when the account is locked or privileges change?
- Is there log/test evidence for bypass paths or emergency scenarios?

### 5.3. Federation assurance

When an application trusts an IdP or federated partner, it must control the **trust relationship between parties**: who issues assertions/tokens, audience, issuer, lifetime, signatures/keys, subject identifiers, and account linking rules.

A validly signed token with the **wrong audience** or bound to the wrong user can cause unauthorized access. Merely "using SSO" does not automatically prove the right person is authorized inside the application.

### 5.4. Do not conflate the three assurance dimensions

Some systems reference **IAL** (identity assurance level), **AAL** (authenticator assurance level), and **FAL** (federation assurance level) in NIST digital identity guidelines. They reflect **different assurance dimensions** and depend on guideline edition, target objectives, and risk-based choices. Do not assign a single level across all users, or claim that using MFA automatically raises IAL.

If an organization chooses to reference a specific standard, it must document the **edition, scope, actual criteria, and assessment method**; this lesson does not set certification thresholds or mandatory levels on its own.

## 6. Authoritative data sources and account linking

### 6.1. What is an authoritative source?

An **authoritative source** is a source authorized by the organization to establish or confirm a specific type of information within a given scope. Examples:

| Attribute/event | Potential authoritative source | Points to note |
|---|---|---|
| Active employee status and termination date | HR/employee lifecycle system | Need policies for contractors and collaborators |
| Instructor belonging to a faculty/department | Academic/HR system | Do not infer per-class permissions solely from job title |
| Class teaching assignment | Approved class management system | Must consider effective dates and tenant scope |
| Linked login account | IdP/directory and identity mapping service | IdP does not inherently know academic relationships |
| User requests email change | Approved profile/verification workflow | New email must be verified according to purpose |
| Workload service and owner | Service registry/CI-CD/IAM governance | Repo owner is not necessarily the final owner of all credentials |
| Vendor still under contract | Vendor management/procurement | Must link to actual vendor accounts/access |

Authoritative sources may vary by field. **Do not use the nearest or easiest-to-query source instead of the approved source.**

### 6.2. Identity resolution and preventing misidentification

Common risks:

- Two people share the same full name.
- Emails are changed, recycled, or belong to a group mailbox.
- One person logs in through multiple IdPs, creating duplicate accounts.
- An old account gets linked to a new user via email matching.
- Personnel change IDs or move between organizations/tenants.
- Vendors use shared accounts, preventing attribution of who acted.

A solution should generally use an **internal immutable subject ID** within scope, retain account linking history, and control identity merges/splits. Identifiers like email/username can be used for contact/login but **should not be assumed to be immutable identification keys**.

### 6.3. Account linking is a sensitive action

Linking a new login or external identity to an account containing learner data can open a path for **account takeover**. Control over both sides must be verified per policy, automatic linking via untrusted data must be prevented, and an audit trail must be recorded.

**Negative test:** an actor attempts to register an external identity with an email address matching an existing account without proving legitimate control. Expected: unable to take over or transfer privileges of the old account.

## 7. Enrollment and creating new identities

### 7.1. General principles

Regardless of whether an account belongs to a learner, employee, or contractor, the creation workflow should specify:

1. **Who may request creation?** Self-registration, admin, or source system.
2. **What information is truly needed?** Use minimal data and explain the purpose.
3. **What verification conditions apply?** Email ownership, status proof, approval workflow.
4. **What identifier is issued?** How to avoid duplicates, ID changes, or misbinding.
5. **Are default privileges granted?** Default only to the level needed for the initial state.
6. **What happens when checks fail?** Do not grant broad activation; avoid half-completed records.
7. **What evidence is stored?** Request ID, method, outcome, timestamp, acting actor.
8. **What happens if a user abandons the flow?** Manage pending/invited accounts and delete/retain per policy.

### 7.2. Preventing duplicate account provisioning

An account creation flow may be retried due to network loss, workers receiving the same event twice, or staff clicking create multiple times. If processing is not **idempotent**, the organization may create two accounts with different privileges, leaving one unmanaged in HR/IdP.

A provisioning event should include a **source event ID**, an in-scope identifier key check, idempotency rules, and reconciliation mechanisms. Do not process solely by unverified email.

### 7.3. Illustrative scenario

**Valid use case:** a learner is enrolled by the school, receives an activation email, verifies channel control, and sets up a login method.

**Abuse cases:** a stranger attempts to intercept the activation email via an improperly controlled channel, an account is created with the `TEACHER` role via a client parameter, duplicate emails cause misbinding to a record, or an expired invitation account still retains privileges.

**Security invariants:**

- Only authoritative sources confirm learner or instructor status.
- Initial privileges are assigned **server-side** based on approved business state.
- Incomplete enrollments have no access to protected data outside scope.
- Activation links have appropriate usage constraints and lifetimes; test against replay and binding to the wrong account.
- Duplicate accounts and failed confirmations are handled in a controlled manner with appropriate trace logs.

Exposing personal details in logs is not required to prove enrollment: records with internal IDs, outcomes, sources, and timestamps are usually more useful.

## 8. Credential and authenticator lifecycle

### 8.1. Possible states

An authenticator may go through:

**Requested → Enrollment pending → Bound/active → Used → Changed/rotated → Suspended/compromised → Revoked/retired**.

Not all authenticators are alike. Passkeys/hardware keys, authenticator apps, passwords, certificates, recovery codes, and workload credentials have different technical requirements. Policy must describe **subjects, assurance levels, use cases, key/secret management, recovery, and revocation**.

### 8.2. Security requirements

- **Binding:** adding an authenticator must be authorized and have sufficient basis to bind to the right account.
- **Protection:** credentials/secrets are stored and transmitted using appropriate security design; never written to logs/tickets.
- **Use:** authentication properly checks policies, expiration, revocation status, and step-up conditions.
- **Replacement:** changing factors does not arbitrarily bypass critical security conditions.
- **Loss/compromise:** mechanisms exist to lock, revoke, replace, and investigate suspected exposure.
- **Recovery:** recovery does not become an easier bypass path than permitted by risk.
- **Evidence:** sensitive activities generate records with provenance and timestamps, auditable without exposing authentication secrets.

### 8.3. Authenticator enrollment is an attack surface

An actor who has compromised a weak session may try to **enroll a new authenticator** to maintain account control. Therefore, alongside login checks, assess policies for **adding/removing methods**, step-up under high risk, notifying the account owner via a trusted channel, and revocation capability.

**Evidence:** policy versions, tests for adding authenticators under varying privilege conditions, binding/rebinding logs, and periodic samples or audits of change events.

### 8.4. Recovery codes are not proof of real-world identity

A recovery code or backup email channel proves control over a **recovery mechanism** under defined conditions, and does not automatically prove the legal subject. The organization must analyze risks when recovery channels are compromised or changed. When additional proofing is required, apply it per design and obligations rather than inferring it from a valid recovery code.

## 9. Provisioning and separating identity from privileges

### 9.1. Activating an identity does not mean granting all privileges

A valid activated identity may only be allowed to log in and view basic info; access to courses, classes, admin systems, or sensitive data belongs to **separate entitlement decisions**.

Examples:

- Confirming a learner belongs to a school **does not automatically grant access to view every class**.
- Successfully authenticating an instructor **does not grant permission to edit every learner's grades**.
- An active contractor account **does not default to production access**.
- A workload with a valid service name **does not have permission to read every bucket**.

### 9.2. Access provisioning controls

| Condition | Verifiable requirement |
|---|---|
| Approval source | Sensitive privileges have requests and approvals matching authority |
| Scope | Accurate object, tenant, role, environment, and data |
| Least privilege | Do not grant privileges beyond the approved purpose |
| Start/end | Effective dates/expiration times present when required by policy |
| Segregation of duties | Privileges do not create unapproved conflicts |
| Identity binding | Privileges bind to the exact immutable subject ID/account mapping |
| Propagation | Entitlements are actually granted/revoked across downstream systems |
| Audit | Decisions can be reconciled with system actions |
| Review | Ongoing privileges are reviewed periodically and upon triggers |

### 9.3. Sufficiency cannot be inferred from a role field

An application table recording `TEACHER` is **an attribute**; permission to export class 42 data also depends on teaching assignments, class status, and tenant rules. Identity lifecycle assurance must supply **properly governed identity and relationship data** to access control; application authorization must still enforce decisions at request time.

## 10. Mover: changing roles, attributes, and relationships

### 10.1. Movers are often riskier than new creations

When staff transfer teams, instructors change classes, or vendors alter contract scope, systems may **grant new privileges while forgetting to revoke old ones**. This is **privilege accumulation** and is one of the most common sources of excessive permissions.

Example:

- Instructor A leaves class 42 and is assigned to class 43.
- The academic system updates class relationships.
- The Learning API cache still treats A as instructor of class 42.
- The export worker has already queued multiple jobs for class 42.
- Some old file download links remain accessible.

Assurance cannot stop at "the new role was granted." It is necessary to verify that **old privileges expire, new privileges are properly scoped, and previously issued access paths are handled per policy**.

### 10.2. Mandatory questions on change

1. Where does the **authoritative event** originate; which actors have authority to create changes?
2. When is the effective time; are backdated changes possible?
3. Is there an **old privilege list** for comparison, or only appending new privileges?
4. Which applications receive the event; are there systems lacking automation?
5. Do caches/sessions/tokens/jobs retain stale attribute data?
6. If a downstream service fails, are there retries, error alerts, and reconciliation?
7. Is there an access review for special privileges or SoD conflicts?
8. When a change occurs erroneously, are there safe rollback mechanisms and an audit trail?

### 10.3. Before/after effective permissions

| Point in time | Expected privileges | Observations to verify |
|---|---|---|
| Before class transfer date | A can access class 42, not class 43 | Policy and tests confirm |
| Effective date of transfer decision | A no longer has class 42 privileges per rules; class 43 privileges validly granted | Mapping, events, sync timing |
| Post-event at API | API rejects new requests to class 42 | Negative test |
| Post-event at worker/cache | Does not execute/create files outside privileges per lifecycle policy | Job trace, cache/revoke behavior |
| Post-review | No lingering old privileges from groups, local accounts, or batch roles | Effective permission diff |

Do not apply a single synchronization timeout across all systems; **maximum processing windows and access restrictions during sync must be defined by the organization based on risk**.

## 11. Suspension, lock, and reactivation

### 11.1. Suspension differs from termination

**Suspension/lock** can arise from signs of account takeover, policy violations, extended leave, missing documentation, or account inactivity. **Termination** is typically the end of status/relationship according to an authoritative source.

Suspensions may be lifted once conditions are met; termination usually entails revocation and different retention workflows. A single `disabled` boolean cannot express every reason and obligation.

### 11.2. Lock types to define clearly

- Blocking **new logins**.
- Invalidating **existing sessions** per policy.
- Revoking or blocking **refresh/access tokens** via feasible mechanisms.
- Restricting **credentials/API keys** and third-party access.
- Pausing **issued jobs/delegations** that could continue processing data.
- Blocking or reviewing **exception/break-glass privileges**.
- Preserving the **audit trail and evidence** for investigation without deleting source records.

Depending on design, self-contained access tokens may remain valid until expiration if the system lacks additional denial/revocation mechanisms. **Assurance must compare actual behavior against commitments and risks**, not merely inspect a "disabled" status.

### 11.3. Reactivation is a new decision

Reactivating an account after a lock requires verifying that **the lock reason has been resolved**, the subject remains eligible, authentication methods remain trustworthy, and checking whether entitlements need re-granting and approval in sensitive cases.

Do not automatically restore all prior admin privileges simply because the user regained login access; account recovery and entitlement restoration need separate policies.

## 12. Account recovery: a high-risk lifecycle point

### 12.1. Why is recovery easily abused?

A system with strong authenticators can still suffer account takeover if support workflows accept easily guessable info to reset login factors. Actors may impersonate staff, hijack backup emails, exploit phone-number change flows, or request account merges.

**Threat scenarios:**

- Another person attempts to recover an account using an already-compromised contact channel.
- An impersonator asks support to disable MFA.
- An actor changes the recovery email before the victim receives notification.
- Recovery links are reused, expired, or not bound to the exact account.
- An account is recovered yet compromised sessions persist.
- A terminated account is reactivated because the recovery workflow ignores source status.

### 12.2. Assurance requirements for recovery

| Objective | What must be verified |
|---|---|
| Verify rightful subject | Recovery mechanism proves identity sufficiently for the risk, not just public info |
| Bind to right account | Recovery artifact binds clearly to the specific account and purpose |
| Time/attempt limits | Recovery codes/links have expiration, anti-replay, and anti-abuse controls per policy |
| Support role separation | Sensitive support actions have controls/approvals commensurate with impact |
| Prevent old session abuse | Handle sessions/credentials per policy post-recovery |
| Notification and investigation | Account owner or owner receives alerts via trusted channel when appropriate |
| Logging/evidence | Record traces, decision-makers, outcomes without storing raw secrets or recovery codes |
| Restrict privilege restoration | Recovery does not auto-elevate privileges or override terminated status |

### 12.3. Recovery test cases

1. Legitimate user loses authenticator, completes verification, and resets method per policy.
2. Actor lacking sufficient evidence attempts to recover another account → cannot bind or change factors.
3. Single-use recovery token already used → cannot be reused.
4. Expired recovery token → rejected per defined mechanism.
5. Suspended/terminated account → recovery flow must respect status and reactivation authority.
6. Post-recovery, sessions/credentials suspected of exposure are handled per policy.
7. Logs do not contain full secret codes or unnecessary sensitive info.
8. When email/phone changes, decisions and notifications are verified.

Do not force every account through the same high level of proofing. Users only reading public lessons carry different risks than staff with data export capabilities and cloud admin accounts.

## 13. End-to-end termination and deprovisioning

### 13.1. Offboarding does not stop at the IdP

An employee who leaves may still retain:

- Cloud access keys or personal access tokens.
- Sessions in SaaS applications.
- SSH keys/VPN certificates.
- OAuth grants in third-party apps.
- Direct database or legacy system privileges.
- Service accounts whose secrets only that employee knows.
- Ability to download files via still-valid signed URLs or share links.
- Jobs running under identities/delegations created before departure.

Merely locking the primary IdP account **does not prove** these paths have been revoked. Some privileges may be indirectly controlled by the IdP, while others are completely decoupled.

### 13.2. Risk-based offboarding checklist

| Group | Action | Evidence/verification |
|---|---|---|
| Event source | Confirm termination date and authority | Timestamped HR/vendor/business event |
| Identity directory | Disable/deprovision user and sync downstream | IdP state, target acknowledgments |
| Sessions/tokens | Revoke or restrict per supported mechanisms and policy | Token/session tests, revoke logs |
| Privileged access | Remove groups/roles, direct cloud/database/IAM permissions | Effective permission diff, negative test |
| Third-party apps | Revoke OAuth consents, SaaS accounts, support access | App inventory, account status, audit record |
| Devices/certificates | Revoke certificates, VPN, SSH keys, and related credentials | Certificate/key inventory, revoke event |
| Workload ownership | Transfer owner or rotate secrets the departing person could know | Service registry, credential rotation evidence |
| Jobs/shares | Inspect scheduled tasks, queue authorizations, and share links | Job trace, share/URL review |
| Data/records | Retain/delete info per legal and business obligations | Retention decision, deletion evidence |
| Audit trail | Protect access and approval history | Evidence archive, access controls |

**Revocation speed** should be tiered by risk: production privileged access may require more urgent handling than a low-impact forum account. This lesson does not mandate fixed SLAs; organizations must select timeframes based on risk, contracts, and applicable obligations.

### 13.3. Offboarding a party does not mean deleting all business data

A departing instructor may lose access while **lectures, grade histories, exam records, or audit records** must continue to be retained and owned by the organization for a legitimate period. Distinguish:

- **Deactivation/deprovisioning:** halting use of accounts and privileges.
- **Data retention:** retaining records with valid basis, timeframe, and access controls.
- **Deletion/anonymization:** deleting or transforming data per purpose, law, contract, and technical feasibility.

Closing an account does not mean deleting educational data subject to retention obligations; retaining data does not mean allowing the old account to keep logging in.

## 14. Retention, deletion, and privacy in the identity lifecycle

### 14.1. Identity is data with its own lifecycle

Identity records may contain:

- Names, contacts, organizational relationships.
- Verification attributes and proofing evidence.
- History of authentication methods, registered devices/keys.
- IPs, access logs, profile change history.
- Roles, grants, approvals, account linkages, and audit logs.

This data can be sensitive. Identity assurance standards should define **processing purposes, applicable bases/conditions, accessors, retention, deletion mechanisms, and necessary exceptions** under relevant policies and laws.

### 14.2. Data minimization

Do not collect document photos, government ID numbers, or biometrics merely to create an account if the actual objective does not require them and lacks an appropriate basis. When proofing is executed through a provider, the system may only need **results and necessary metadata** rather than keeping full source images; decide according to obligations and risk.

### 14.3. Deletion and evidence preservation can coexist

An account may be deleted per policy, yet the organization may still need to retain **minimal, protected audit records** for specific obligations. Distinguish unneeded profile data, time-bound logs, transaction records, and forensic materials under valid legal holds.

Do not promise "immediate deletion of all copies" when backups/subprocessors and storage rules have not been assessed; maintain **documented timeframes and handling workflows**, and report exact limitations.

## 15. Non-human identity lifecycle

### 15.1. Workload identities also need owners and states

Not every identity belongs to a human. Java backends, report-workers, CI/CD runners, ETL jobs, bots, integrations, and cloud workloads may use **service accounts**, tokens, certificates, or workload identities.

Lifecycle milestones:

**Request/owner approval → Create identity → Bind workload → Grant scopes → Operate/monitor → Rotate/reissue → Review → Revoke/decommission**.

Do not mechanically apply the "employee resignation" model to service accounts; triggers may be **service deletion, owner change, repo transfer between teams, vendor integration termination, secret exposure, or privilege changes**.

### 15.2. Prominent risks

- A service account lacks an owner and outlives the deleted service.
- Non-expiring tokens or overly broad scopes.
- Secrets shared between staging and production.
- An account shared across multiple workloads, hindering traceability.
- Credentials embedded in source code, images, or logs.
- A new service inherits privileges from an obsolete old service.
- Vendor contract ends yet cron jobs continue sending data using old tokens.
- Workload identity federation has wrong audience/subject or overly broad trust policies.

### 15.3. Controls and evidence

| Control objective | Suggested control | Evidence to verify |
|---|---|---|
| Accountable party | Service identity registry, owner mapping | Inventory, service/owner approvals |
| Only legitimate workloads use identity | Bind workload to issuer, subject, audience, and trust policy per architecture | Policy runtime, negative tests |
| Least privilege | IAM scopes/roles per actual resource | Runtime policy export, out-of-scope tests |
| Secrets protected | Secret manager/identity-based access, no hardcoding | Config review, scan results, rotation records |
| Rotation/revocation | Credential replacement process, exposure handling | Rotate/revoke tests, audit log |
| No orphans | Reconciliation between service inventory and IAM | Orphan identity report, remediation |
| Logging and detection | Trace workload, caller source, and behavior | Workload audit events, alert tests |
| Decommission | Remove privileges, disable credentials, jobs, and integrations | Disable logs, negative use tests, exit checklist |

**Human MFA is not a directly applicable requirement for workloads**; verify the designed and implemented workload authentication mechanism instead. At the same time, lacking MFA does not exempt services from identity lifecycle checks.

## 16. Privileged and emergency identity lifecycle

### 16.1. Special privileges require tighter governance

Cloud administrators, database administrators, tenant superadmins, IAM policy editors, CI/CD deployers, and support accounts can affect many assets. They typically require:

- Request sources and approvers with proper authority.
- Segregation of duties, privilege boundaries, and risk-based scoping.
- Strong authentication per policy and session management.
- Temporary elevated privileges or dedicated approval mechanisms where appropriate.
- Reviews of privileges and actions taken.
- Handling conditions when personnel change or account compromise is suspected.
- Audit trails and alerts for sensitive operations.

### 16.2. Break-glass

Emergency accounts/mechanisms may be necessary when the IdP or authentication platform experiences an outage. However, they must never become a **permanent bypass path** without an accountable party.

An assurance plan must define:

- Why it exists and when it may be used.
- Who holds activation authority or emergency secrets?
- How it is protected, monitored, periodically tested, and handled post-use.
- Separation between emergency privileges and routine privileges.
- How credentials are revoked/rotated after an incident.
- How availability is ensured when actually needed.
- Dedicated review mechanisms when normal authentication conditions cannot be used.

A test merely confirming an emergency account "can log in" does not prove it is **restricted, properly used under defined conditions, and audited post-use**.

## 17. Identity lifecycle in federated and distributed systems

### 17.1. Event flows across multiple components

~~~mermaid
flowchart LR
    HR["User/academic/vendor source"] --> IAM["Identity lifecycle orchestration"]
    IAM --> IDP["Identity Provider"]
    IAM --> APP["Learning API / Directory"]
    IAM --> CLOUD["Cloud IAM / SaaS"]
    IDP --> TOK["Sessions / Tokens"]
    APP --> JOB["Queue / Worker"]
    IAM --> EVD["Event journal / Evidence store"]
    IDP --> EVD
    APP --> EVD
    CLOUD --> EVD
    JOB --> EVD
~~~

A single HR update marking a "leaver" status may require multiple **non-atomic** actions across the IdP, learning-app, cloud, SaaS, and workers. Therefore, the critical issue is not only dispatching events, but **knowing which targets succeeded, which failed, and whether access remains**.

### 17.2. Distributed failures to anticipate

| Issue | Potential consequence | Control to inspect |
|---|---|---|
| Delayed event | Old privileges persist longer than policy allows | Propagation SLA, alerts/reconciliation |
| Duplicate event | Creates duplicate accounts or re-grants privileges | Idempotency/event IDs |
| Out-of-order event | Old "Activate" event arrives after "Terminate" | Version/sequence and state transition guards |
| Partial failure | IdP disabled, yet SaaS remains active | Target acknowledgments, retries, reconciliation |
| Stale cache/token | Requests allowed even though attributes changed | TTL/revocation design and tests |
| Lost event | A downstream never receives updates | Periodic full reconciliation |
| Clock skew | Effective time misinterpreted | Timestamp semantics, clock sync |
| Manual override | Admin adds privileges directly outside workflow | Audits, drift detection, approval reviews |
| Identifier mismatch | Syncing event into wrong account | Stable IDs, mapping verification |
| Missing evidence | Unknown whether deprovisioning succeeded | Evidence quality checks, investigation |

### 17.3. Ordering and idempotency

A simple model to reduce risk:

- Each lifecycle event carries **eventId**, **subjectId**, a reliable **eventVersion** or equivalent marker, **source**, **type**, and **effectiveAt**.
- State transitions verify **valid ordering** and **current authoritative state**.
- Stale or duplicate events must not reactivate a terminated account.
- Privileges are updated toward a grounded **desired state**, not merely by appending new grants.
- Record processing status per target system, apply bounded retries, and alert on incomplete runs.
- Periodically compare **actual states** against the authoritative state; remediate drift in a controlled manner.

**Do not rely solely on client-supplied timestamps** or a reused email to determine which event is newer. Ordering mechanisms must rely on authoritative sources and an appropriate consistency model.

## 18. Java example: preventing stale lifecycle events from reactivating accounts

The Java snippet below illustrates the **concept of blocking replay/out-of-order** lifecycle events; it is not a complete runnable program. Production apps must add transactions, idempotency storage, event origin authentication, subject mapping, concurrency control, auditing, and downstream system handling.

~~~java
public void applyLifecycleEvent(LifecycleEvent event) {
    // Only accept events from authenticated, authorized sources.
    verifyTrustedSource(event.source(), event.signature());

    Identity identity = identityRepository.findByStableSubjectId(
            event.subjectId());

    // Version/sequence is issued by the authoritative source.
    // Do not use client-declared data to determine ordering.
    if (event.version() <= identity.lastAppliedVersion()) {
        audit.recordIgnoredDuplicateOrStale(event.id(), identity.id());
        return;
    }

    if (!transitionPolicy.isAllowed(
            identity.state(), event.type(), event.source())) {
        audit.recordRejectedTransition(event.id(), identity.id());
        throw new InvalidLifecycleTransitionException();
    }

    identity.applyAuthorizedTransition(
            event.type(), event.effectiveAt(), event.version());

    // In real implementations: persist state + outbox atomically.
    identityRepository.saveWithOutbox(identity, event.id());

    // Downstream grants, sessions, SaaS, and service access must be
    // synced/reconciled separately; save does not mean everything is revoked.
}
~~~

### 18.1. Points to verify beyond the snippet

1. **Event provenance** is properly authenticated so clients cannot spoof "terminated" or "active."
2. **Version ordering** is genuinely consistent per subject and cannot be reset to bypass guards.
3. **Identity lookup** handles duplicate accounts, nonexistent subjects, or altered mappings.
4. **Atomicity** of local state updates and outbox emission fits the designed system.
5. **Delivery semantics:** retries, duplicates, dead-letter queues, poison messages.
6. **Downstream state:** IdP, SaaS, cloud, and APIs are all observed and reconciled.
7. **Revocation behavior:** sessions/caches/tokens and exported data follow policy.
8. **Audit trail:** logs all actions sufficiently without storing unnecessary secrets or sensitive evidence.
9. **Race tests:** mover and terminate events arriving concurrently or in different orders.
10. **Recovery/rollback:** correcting erroneous states requires authorization, never automatic reversion to Active.

### 18.2. Illustrative tests

~~~java
@Test
void staleActivationCannotUndoTermination() {
    var subject = fixtures.activeTeacher("teacher-42");

    lifecycle.apply(event("terminated", subject.id(), 21));
    lifecycle.apply(event("activated", subject.id(), 20));

    assertEquals(
        IdentityState.TERMINATED,
        identities.find(subject.id()).state());

    // Effective access must also be verified across each downstream.
    assertFalse(accessPolicy.canExportClass(subject.id(), 42L));
}

@Test
void duplicateTerminationIsIdempotent() {
    var subject = fixtures.activeTeacher("teacher-42");

    lifecycle.apply(event("terminated", subject.id(), 21));
    lifecycle.apply(event("terminated", subject.id(), 21));

    assertEquals(IdentityState.TERMINATED,
        identities.find(subject.id()).state());
    // Verify no unexpected side effects are created.
}
~~~

These tests are **pedagogical pseudo-code**: method names, fixtures, and enums must be adapted to the project and are not complete production code. Two tests only support claims regarding part of the **state transition logic**, and do not prove SaaS/tokens/sessions were revoked.

## 19. Testing the identity lifecycle: test matrix

| ID | Actor/initial state | Event or request | Expected result | Evidence beyond response |
|---|---|---|---|---|
| IL-01 | New person without identity | Register from valid source | Pending/active under conditions, no self-granted sensitive roles | Source/request, account link |
| IL-02 | User with unverified channel | Invoke feature requiring activation | Denied until conditions met | Policy, token/session status |
| IL-03 | Existing account | Receive duplicate enrollment event | No duplicate account/privileges created | Event journal, identity mapping |
| IL-04 | Unauthorized actor | Send event granting TEACHER role | Privilege not granted | Approval check, audit |
| IL-05 | Instructor for class 42 | Transfer to class 43 | Old privileges revoked, new privileges properly scoped | Effective permissions, API/worker tests |
| IL-06 | Active account | Suspended per policy | No continued access through in-scope paths | Session/token, SaaS and API checks |
| IL-07 | Suspended account | Reactivation request without approval | Does not auto-activate | Workflow, audit record |
| IL-08 | User loses authenticator | Valid recovery | Rebinding per policy, old sessions handled appropriately | Binding record, notifications |
| IL-09 | Impersonating actor | Attempts to recover another's account | Cannot alter credentials/account link | Negative test, recovery log |
| IL-10 | Terminated account | Old activate event arrives late | Remains terminated | Event version/audit |
| IL-11 | Active account | Receives two identical termination events | Idempotent, no unintended side effects | Outbox/processing logs |
| IL-12 | IdP disabled | Downstream SaaS temporarily misses revoke | Retries/alerts, pending state and exposure assessed | Reconciliation, target acknowledgment |
| IL-13 | Vendor contract ended | Revocation of vendor identity | No remaining granted apps/tokens/scopes | OAuth/IAM exports, negative test |
| IL-14 | Service decommissioned | Delete workload identity | No active credentials/call paths remain | Registry, permission diff |
| IL-15 | Archived account | Retention expires per policy | Deleted/retained per rules and exceptions | Deletion record, legal hold |
| IL-16 | Privileged break-glass | Emergency access used | Follows procedure, logged and post-audited | Approval/incident, audit session |
| IL-17 | Two accounts with same email | Account linking requested | Does not mismerge subjects | Matching/linking proof |
| IL-18 | User changed email | Uses old channel for recovery | Behaves per policy, no account takeover | Contact history, negative test |

**The test matrix must specify environment, dataset, account fixtures, policy version, and scope.** Passing staging tests does not automatically prove production is accurate if deployments or permission data differ. Under high risk, end-to-end tests and appropriate runtime evidence are required.

### 19.1. Positive, negative, failure, and side-effect tests

- **Positive:** valid events produce proper changes; authorized users can still operate.
- **Negative:** unauthorized actors, stale codes, or wrong-account requests are denied.
- **Boundary:** effective dates, expired roles, active tokens, open sessions, pending accounts.
- **Concurrency:** simultaneous events, duplicates, retries, and out-of-order arrivals.
- **Failure:** unavailable IdP/SaaS/queues, single-target errors, timeouts, and rollbacks.
- **Side effects:** no unintended privileges, new jobs, emails leaking sensitive data, or post-denial access paths.
- **Audit:** events are traceable with source/timestamps and omit secrets.

Checking only that an API returns 200/403 **is insufficient** if downstreams still grant access, create files, or keep tokens alive.

## 20. Evidence standard for identity lifecycle assurance

### 20.1. Common evidence sources

| Claim | Design evidence | Implementation evidence | Operational evidence |
|---|---|---|---|
| Only permitted sources create identities | Enrollment policy, data flow | API/event source validation | Sample events/approvals and audit trail |
| Account linking prevents takeover | Linking rules, threat model | Code/config + negative test | Change/recovery records, incident reviews |
| Roles granted per status | Entitlement model/RACI | Provisioning logic, effective permissions | Grant/approval history and access reviews |
| Mover revokes old privileges | State transition requirements | Sync jobs, revocation tests | Before/after diffs, reconciliation |
| Suspended accounts cannot access against policy | Suspension/session rules | IdP/API/token config | Lock/revoke tests, activity records |
| Recovery binds to rightful subject | Recovery proofing/approval design | Token binding, policy tests | Recovery events, exception reviews |
| Leaver has no remaining access paths | Offboarding policy, system scope | Deprovision workflows and integrations | Target acknowledgments, negative tests |
| Workload identities have owners/least privilege | Service registry and control objectives | IAM trust/scope config | Rotation, usage reviews, orphan scans |
| Identity data stored/deleted on time | Retention rules, data map | Deletion/archival controls | Disposal records, access reviews, exceptions |

### 20.2. Evidence quality

Good evidence requires:

1. **Relevance:** which claim and control does it directly support?
2. **Scope:** are systems, tenants, account types, environments, and target systems complete?
3. **Population/completeness:** does it cover local accounts, emergency, vendor, and workload accounts per the claim?
4. **Period/freshness:** does it reflect the right period/version, or just a point-in-time screenshot?
5. **Provenance:** authoritative source, tools, queries, producers, and timestamps are clear.
6. **Integrity:** protected against unauthorized modification/deletion, maintaining reconciliation trails.
7. **Reliability:** do syncs, event pipelines, log collectors, and scripts work properly?
8. **Representativeness:** do samples cover necessary actors, risks, and system paths?
9. **Repeatability:** can another assessor re-verify under valid conditions?
10. **Confidentiality:** avoids exposing secrets, tokens, document photos, or excessive PII.

A report stating "100% of departed accounts disabled" is meaningful only when **the leaver population denominator, period, source systems, target coverage, and disable confirmation methods** are explained.

### 20.3. Illustrative YAML record

~~~yaml
evidence_id: EVD-IDENTITY-LEAVER-2026Q4-01
claim_id: CLAIM-ID-LEAVER-01
requirement_ids:
  - ID-REQ-TERMINATE-01
  - ID-REQ-SESSION-REVOCATION-02
scope:
  population: "Workforce identities with completed leaver events"
  authoritative_sources: ["workforce-system", "vendor-registry"]
  targets: ["corporate-idp", "learning-api", "cloud-iam", "approved-saas"]
  period: "Approved internal assessment period"
  exclusions: ["Workloads under separate lifecycle assessment"]
owner:
  risk: "Service business owner"
  control: "IAM Operations"
  evidence: "IAM Engineering"
  reviewer: "Security Assurance"
criteria:
  - "Every valid leaver event has source and subject mapping"
  - "Target account, grants and sessions meet approved revoke policy"
  - "Failed target synchronization is detected and remediated"
methods:
  - "Reconcile authoritative leaver population to target inventories"
  - "Sample high-risk accounts and test effective access"
  - "Review retry, stale events and exceptions"
artifacts:
  - "Authoritative event export with time and source metadata"
  - "Target disable/revoke acknowledgments"
  - "Effective access negative test and audit history"
  - "Exception, finding and retest records"
assumptions:
  - "Source identity mapping has been verified"
limitations:
  - "No conclusion for unregistered local accounts until inventoried"
result: "Pending evidence validation"
quality:
  source_integrity: "Needs reviewer verification"
  completeness: "Needs reviewer verification"
reassessment_triggers:
  - "New SaaS integration, identity provider or privileged path"
  - "Failed deprovision, account takeover or reconciliation drift"
~~~

This is strictly a **descriptive template** and contains no actual audit results. Source/Target fields must use real system inventories, and "Pending" must never be changed to "Pass" before the reviewer inspects it.

## 21. Claim–Argument–Evidence for a lifecycle claim

### 21.1. Defining the claim

> **Claim:** Within the scope of workforce identities and the listed production systems, when personnel have a valid termination event, corresponding privileges and access paths are revoked per policy within the assessment period; failures or out-of-scope cases are logged and handled separately.

### 21.2. Argument

1. Authoritative workforce/vendor sources determine **who** ended status and **when**.
2. Stable mapping ties the exact subject to accounts in the IdP and target systems.
3. Orchestration enforces ordering/idempotency of lifecycle events and logs execution state.
4. Target accounts/grants, sessions/tokens, and non-IdP privileges are handled per approved design.
5. Reconciliation identifies leftover privileges, failed targets, and manual/bypass cases.
6. Negative tests and operational records confirm the actor no longer has effective access per criteria.
7. Exceptions, unobserved systems, and changing conditions are reported to the risk owner.

### 21.3. Evidence

- List of leaver events from authoritative sources with timestamps and IDs.
- Identity mapping table between source subjects and target accounts.
- IdP/IAM/SaaS exports, permission groups, revoke/disable timestamps.
- Outbox/event journals, acknowledgments from each target, retry/dead-letter logs.
- Negative tests with controlled actors, covering cloud, API, and SaaS scopes.
- Session/token behavior verification, especially privileged paths.
- Access review/reconciliation reports, findings, and retests.
- Assessor review stating scope, period, methods, and limitations.

### 21.4. Valid limitations

If a legacy application has local admins not yet inventoried, the claim cannot cover it. If only current state exists without history, it is hard to conclude controls operated **throughout the period**. If logs could not be collected due to pipeline failure, that is an **evidence gap**, which neither proves leavers kept access nor proves they were blocked.

A quality conclusion always states **what was proven, what was not proven, and the residual risk**.

## 22. Case study: instructor lifecycle on a Java learning platform

### 22.1. Context

An online learning platform has:

- **Academic System:** manages instructors and class assignments.
- **Identity Provider:** authenticates logins, manages factors and sessions.
- **Java Learning API:** provides grade viewing, grade entry, and roster exports.
- **PostgreSQL:** stores users, class assignments, and business permissions.
- **Queue/Report Worker:** handles asynchronous exports.
- **Object Storage:** retains exported files.
- **Vendor SaaS:** provides analytics or notification tools.

Instructor A leaves the school. The Academic System emits a **TEACHER_TERMINATED** event. The product owner wants to prove that A **can no longer access learner data or perform related operations** after the effective time per policy.

### 22.2. Risk scenarios and controls

| Risk ID | Scenario | Control to inspect | Evidence |
|---|---|---|---|
| R-ID-01 | Academic System sends wrong subjectId or drops event | Source validation and reconciliation | Event source, subject mapping, population diff |
| R-ID-02 | Event duplicated/arrives out of order, account reactivated | Version guard, idempotency | Event journal, transition tests |
| R-ID-03 | IdP disabled yet API session remains active | Session/token policy | Revoke/expiry tests, runtime config |
| R-ID-04 | Old teaching rights remain in DB/cache | Entitlement revocation and cache invalidation | Before/after rights, negative tests |
| R-ID-05 | Worker processes old job after A loses access | Job authorization lifecycle | Queue/job/file trace, controlled tests |
| R-ID-06 | Exported files remain downloadable via issued links | Download access/URL lifecycle | Storage/URL tests, access logs |
| R-ID-07 | Vendor SaaS or admin support account unrevoked | Third-party identity offboarding | Vendor inventory, revoke evidence |
| R-ID-08 | Missing logs prevent knowing whether event succeeded | Evidence pipeline/monitoring | Source health, target acknowledgments |
| R-ID-09 | Academic data mistakenly deleted along with account | Separate identity deprovisioning and retention | Data retention policy, negative integrity test |

### 22.3. Timeline to consider

| Milestone | Expectation | Verification method |
|---|---|---|
| T0 – Academic System decides termination | Approved event exists with clear effectiveAt | Authoritative event and audit |
| T1 – IAM orchestration receives event | Right subject, right version, no unexpected duplicates | Event processing record |
| T2 – IdP and application update | Account/entitlements transition state properly | Runtime export, authorization test |
| T3 – Sessions/tokens and jobs handled | No further access granted outside policy | Revoke tests, queue/file inspection |
| T4 – SaaS/cloud integrations confirm | No lingering grants, privileges, or out-of-policy sessions | Target acknowledgments and negative checks |
| T5 – Reconciliation/review | No orphan privileges in scope; gaps reported | Diffs, exceptions, remediation |
| T6 – Retention | Academic records needing retention remain intact; old privileges gone | Data integrity check, retention review |

These milestones are an **illustrative sequence, not mandatory minute counts**. If a real system has specific SLAs/thresholds, they must be recorded in the requirements and evaluations.

### 22.4. Decisive negative tests

After applying the termination event and reaching the policy check time, use A's test account in a controlled environment to test:

1. New login via IdP and secondary local SSO paths.
2. Calling the grade-reading API with previously issued sessions/tokens.
3. Requesting a new export for classes A previously taught.
4. Downloading existing files via previously issued links.
5. Verifying queued or running jobs do not generate files outside authorized conditions.
6. Checking OAuth/SaaS grants and cloud privileges if A was involved.
7. Confirming other instructor accounts can still use legitimate functions.
8. Verifying grade histories/learner records were not erroneously deleted.

Not every test necessarily yields "denied within the exact same second." Expectations must **align with policies, session/download mechanisms, technical constraints, impact, and approved commitments**. If a path still permits access against requirements, open a finding with evidence.

### 22.5. When only a "Disabled" screenshot exists

The IAM team provides a screenshot of account A showing "Disabled." This supports the claim that **the IdP account was disabled at the time of capture**, but does not prove:

- All target systems received the event.
- Existing sessions/tokens were blocked per policy.
- App/workers stopped using old assignments.
- SaaS, cloud, or local account privileges were removed.
- Throughout the period, every leaver was properly processed.
- No other owned or shared privileges remained for A.

The assessor should request additional evidence, check scope, and report **insufficient evidence** for unproven areas rather than assuming the entire lifecycle passes.

## 23. Managing findings, exceptions, and residual risk

### 23.1. Honest outcome classification

| Conclusion | Condition | Response |
|---|---|---|
| **Pass/Supported** | Control meets criteria in scope/period, valid evidence | Record claim and limitations, continue monitoring |
| **Fail/Unsupported** | Evidence shows privilege/state changes violate policy | Finding, risk assessment, containment, fix, retest |
| **Insufficient evidence** | Missing population, logs, mapping, tests, or trusted source | Evidence request, expand checks, narrow claim |
| **Not applicable** | Grounded basis that control is outside scope | Record rationale and review triggers |
| **Approved exception** | Conditional, authorized deviation from internal policy | Track risks/conditions; never turn failed tests into pass |

These statuses are internal organizational examples. When assessing under a specific audit program or standard, follow that program's conclusion rules.

### 23.2. Example finding

**Finding:** In production, when instructor A was terminated, the IdP blocked new logins, yet an old refresh token still issued access tokens via a flow not integrated with account status; an actor could read class data under old privileges beyond policy limits.

**Evidence:** token/session tests with controlled data, IdP events and effective times, API logs, runtime policy, version, and privileges at request time. Without confirming real data was accessed, do not assert that a data breach occurred.

**Actions:**

1. Restrict affected access paths per authority/risk.
2. Assess actual impact and incident obligations if necessary.
3. Fix token validation/session revocation or authorization decision sources per policy.
4. Test with stale sessions, refresh paths, API permissions, and queues.
5. Deploy the proper artifact, retest runtime, and assess event history.
6. Update findings, residual risk, control register, and test suite.

### 23.3. Risk acceptance does not alter technical reality

A risk owner may consider accepting a **defined level of residual risk** within delegated authority and obligations—for example, a legacy system not yet integrated with full deprovisioning but temporarily restricted with verified compensating controls. However:

- Do not turn failed test results into pass.
- Do not waive mandatory legal/contractual obligations.
- Document scope, conditions, expiration, triggers, and remediation plans.
- If compensating controls fail, revisit the decision immediately.
- Acceptance signatures do not replace evidence of account status.

## 24. Continuous identity assurance program

### 24.1. Do not assess only during audit season

The identity lifecycle changes daily: new accounts, class transfers, email changes, credential enrollments, role grants, terminated staff, service deployments, and vendor exits. Assurance requires **monitoring high-risk events and conducting periodic assessments**, not merely taking an account snapshot at year-end.

| Activity | Automation or review | Trigger |
|---|---|---|
| Enrollment | Check sources, duplicate accounts, binding | Registration mechanism changes, new IdP added |
| HR/vendor reconciliation | Compare source vs. target accounts, disabled states | Leaver events, vendor changes, sync errors |
| Entitlement review | Compare effective permissions with approvals/owners | Movers, privileged grants, review deadlines |
| Authenticator changes | Inspect enrollment/recovery events | Anomaly detected, policy changed |
| Session/token controls | Test revocation and bypass paths | Session architecture changed, incident |
| Workload identities | Inventory, scope diffs, orphan detection | Service decommission, CI/CD/cloud changes |
| Privileged access | Review break-glass and JIT grants | Emergency use, unusual admin events |
| Recovery monitoring | Review account linking and method changes | Password/MFA reset spikes, support incidents |
| Evidence health | Pipeline completeness, source/target acknowledgments | Collector failure, missing population |
| Retention/deletion | Review obligations and data handling results | Retention expiry, termination, legal holds |

**Continuous assurance** does not mean testing every control every minute. Design cadence based on **impact, volatility, data reliability, and commitments**, while significant triggers invoke reassessment ahead of scheduled reviews.

### 24.2. Metrics should include denominators and limitations

| Metric | Governance question | Avoid over-concluding |
|---|---|---|
| % identities with clear owner/source | Are inventory and accountability sufficient? | Having an owner does not prove identity binding is correct |
| % leavers deprovisioned within approved SLA | Are revocation timeframes met? | Measuring only inventoried targets can miss local accounts |
| Time from authoritative event to target revoke | Is propagation timely? | Averages can mask critical outliers |
| Count of privileged grants without approval | Are sensitive permissions drifting? | Must verify approval paths and valid exceptions |
| % mover events with verified old privilege removal | Is privilege accumulation happening? | Event processed does not guarantee effective permissions changed |
| % high-risk identity-recovery events reviewed | Is recovery being abused? | High review counts do not prove proofing effectiveness |
| % service accounts with owner, scope, and review | Workload identity governance | Ownerless subjects may sit outside the list |
| Count of orphan/duplicate accounts | Mapping and backlog risk | A duplicate account may be valid; context is needed |
| % downstream targets with reliable acknowledgments | Orchestration coverage | An ack only means event processing, not that access was actually removed |
| Count of evidence gaps and overdue findings | Unaddressed uncertainty | "0 findings" may result from not testing |
| Pass rate on post-remediation retests | Quality of lifecycle flaw closure | Non-production-equivalent tests can yield falsely rosy metrics |

Leadership needs visibility into **material risks, trends, blind spots, overdue privileges, and decisions requiring authority**, rather than a "100% accounts processed" chart omitting scope and methodology.

## 25. Roles and responsibilities (RACI)

An identity lifecycle program involves multiple groups:

| Role | Responsibility |
|---|---|
| **Business/academic owner** | Defines learner/instructor status, assignment rules, and effective dates |
| **HR/vendor management** | Authoritative source for personnel/partners within scope |
| **Identity/IAM team** | Identities, IdP, policies, credentials, provisioning, revocation, and inventory |
| **Application owner/Backend** | Account mapping, business authorization, sessions, API/worker behavior |
| **Platform/Cloud/DevOps** | Workload identities, cloud access, secrets, CI/CD, and SaaS integrations |
| **Security Assurance/GRC/CISO** | Requirements framework, threat/risk reviews, evidence standards, control assessments, reporting |
| **SOC/Incident Response** | Detecting account takeover, exploitation, monitoring, containment, and investigation |
| **Legal/Privacy** | Identity data obligations, retention, rights handling, and notifications when applicable |
| **Risk owner** | Deciding treatment/residual risk within delegated authority |
| **Internal audit/assessor** | Independent verification per assigned scope, methods, and mandate |

Illustrative RACI:

| Activity | Source/business owner | IAM | App/Platform | Security Assurance | Risk owner |
|---|---|---|---|---|---|
| Define status and effective dates | A/R | C | C | C | I |
| Design lifecycle controls | C | A/R per mandate | R for relevant components | C | I |
| Implement sync, revocation, and tests | C | A/R for IAM | A/R for their systems | C | I |
| Collect evidence, reconcile population | C | R | R | A or reviewer per structure | I |
| Independent program assessment | C | C | C | A/R or with assessor | I |
| Decide residual risk | C | C | C | C/recommend | A/R |
| Remediate lifecycle findings | C | R | R | C/retest | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This table is merely an **assignment template**; a single IAM team does not necessarily own every component. When multiple rows share A/R depending on scope, the organization must designate **a specific accountable owner for each activity and target system**.

## 26. Common mistakes

**"Identity lifecycle is just creating and deleting users."** Insufficient. It encompasses proofing, linking, credentials, sessions, role changes, recovery, suspension, offboarding, and retention.

**"Verifying email means verifying real-world identity."** No. Email verification typically proves channel control under specific conditions.

**"An account with MFA has complete identity assurance."** MFA is part of authentication assurance; enrollment, recovery, account linking, and identity state can still fail.

**"Disabling at the IdP means all access is gone."** Not guaranteed. Sessions, local accounts, cloud tokens, SaaS grants, workloads, and jobs must be reviewed in scope.

**"New role granted; old privileges no longer matter."** Old privileges accumulate and lead to over-privilege.

**"Name/email is enough to bind every account."** Unreliable with name collisions, changed/reused emails, or linking across multiple IdPs. Stable subject mapping and linking policies are required.

**"Recovery only needs security questions or email."** Recovery mechanisms must have assurance commensurate with risk and avoid becoming takeover vectors.

**"Service accounts do not need lifecycle management."** Non-human identities have owners, scopes, credentials, rotation, monitoring, decommissioning, and distinct risks.

**"Simply having event processed = success."** Success at orchestration does not prove every target processed it or that effective access is gone.

**"One screenshot of a disabled account is enough evidence for the quarter."** It does not cover population, period, sessions, entitlements, or relevant targets.

**"Account deleted status means all business data must be erased."** Account deprovisioning and data retention must be handled distinctly per purpose and obligations.

**"Passing an authn test proves the person is allowed to view data."** Identity binding, AuthN, and AuthZ are separate dimensions; object/tenant authorization must still be tested.

**"Accepting residual risk turns a control failure into a Pass."** Acceptance does not fix technical facts or waive mandatory obligations.

**"Review only during audit season."** Identities and privileges change daily; risk-based triggers and reconciliation are necessary.

## 27. Practical exercises

### Exercise A — Designing a state machine

A learning platform has learner and teacher accounts. Learners can transfer schools; teachers can change classes, be temporarily suspended, and be reactivated after verification.

Tasks:

1. Draw a state machine for the identity lifecycle.
2. Separate identity states from roles/entitlements.
3. Specify authoritative sources for status, class, and email.
4. Write security invariants for Requested → Active, Active → Suspended, and Suspended → Active.
5. Define at least five invalid state transitions.
6. Propose tests/evidence for duplicate accounts and stale events.

**Hint:** Do not let a valid email link automatically grant the `TEACHER` role. Do not use a single `active` boolean as the sole source for all privilege decisions.

### Exercise B — Identity proofing vs. authentication

An application announces "learner identity verified" because the learner received an email OTP. Afterward, the user downloads a certificate bearing a real name.

Evaluate:

- What did email verification prove and what did it fail to prove?
- What are the risks if the email is shared, reused, or the account was created on someone else's behalf?
- When issuing certificates, is an additional verified academic source/status needed?
- Does the authentication method guarantee that academic source data is accurate?
- What evidence is needed for the certificate service's claims?

**Hint:** Controlling an email does not automatically confirm a name or status. Proofing requirements should be chosen based on purpose and risk, without imposing high verification levels on every activity indiscriminately.

### Exercise C — End-to-end deprovisioning

An operations staff member leaves at 17:00 per the HR source. The IdP reports disabled at 17:01, yet the following remain:

- A cloud access key.
- A SaaS account with separate login.
- An application refresh token.
- A scheduled job created by the staff member.
- A shared report link.
- A service account managed by the staff member.

Prepare:

1. An inventory of all continuing access paths.
2. Control owners and authoritative events.
3. Action sequence and measures to limit impact during synchronization.
4. Evidence for each target and negative tests.
5. Handling of duplicate/out-of-order events and failed retries.
6. Criteria for concluding Pass, Fail, or Insufficient evidence.
7. Distinction between revoking access and retaining audit/business records.

**Hint:** IdP disabled is one piece of evidence; it does not mean all credentials/rights have expired.

### Exercise D — Account recovery with takeover risk

Someone calls support saying they lost their phone and wants to remove MFA. The caller knows the email, display name, and class name.

Analyze:

- Which details may be public/easily known, and why are they insufficient?
- What should a risk-tier-appropriate recovery policy protect?
- When are step-up verification, approvals, or additional checks needed?
- How should old sessions, old authenticators, and notifications be handled?
- What negative tests prevent unauthorized MFA removal?
- What should audit logs record, and what must they strictly avoid storing?

**Hint:** Recovery requires sufficient basis proving account control; do not write recovery secrets to logs or ask users to share tokens over unprotected channels.

### Exercise E — Reviewing service identities

A Java system has 35 service accounts, of which 8 no longer have a clear owner, 4 tokens show no usage in logs for a long period, and 2 accounts have read access to all data.

Propose:

1. How to verify the inventory and determine purpose/owners.
2. Analysis of effective privileges, trust policies, and accessible data.
3. Workflow to close orphan accounts or transfer ownership.
4. Safe revocation/rotation tests and rollback for production.
5. Evidence to retain and a risk-based review schedule.
6. Why you cannot automatically delete every rarely used token based on a single metric.
7. How to prioritize high-impact accounts first.

### Exercise F — Assurance conclusion with limitations

An assessor has the following data: 100 leaver events in the period; 99 IdP accounts reported disabled; one record does not match a subject; only 80 accounts have target acknowledgments from SaaS; no logs exist for local admins; 10 negative tests with sample actors were all denied.

Write a short report covering:

- Initial claim and population.
- Which subclaims does the evidence already support?
- Which gaps are **proven control failures**, and which are only **insufficient evidence**?
- What must be done with the unmatched record and the 20 missing acknowledgments?
- Can it be concluded that "100% of leavers have no remaining privileges"?
- What owners, deadlines, remediation/retests, and residual risks should be proposed?

**Guidance:** 99/100 IdP disabled is insufficient to conclude the entire access lifecycle passes; the unmatched record must be investigated, and missing SaaS acknowledgments/logs require reconciliation and additional testing. The report must separate confirmed facts from unknowns.

## 28. Identity lifecycle assurance quality checklist

A checklist is a review tool; **checking all boxes does not by itself create evidence that controls pass**:

- [ ] Scope defined: relevant workforce, learner, instructor, contractor, vendor, and workload identities.
- [ ] Authoritative sources defined for each attribute and event type.
- [ ] Stable subject IDs and account linking/duplicate resolution workflows established.
- [ ] Risk- and purpose-based identity proofing/verification in place, not inferred from email.
- [ ] Requirements defined for credential/authenticator enrollment, change, recovery, and revocation.
- [ ] Identity states separated from authorization/entitlements.
- [ ] Transition rules defined for pending, active, suspended, terminated, and retained/deleted states.
- [ ] Lifecycle events carry source, ID, effective time, and idempotency/ordering mechanisms.
- [ ] JML/role change controls and effective permission reviews in place.
- [ ] Suspension and termination check sessions/tokens/caches and bypass paths.
- [ ] Reconciliation covers all critical targets and handles partial failures.
- [ ] Recovery and account linking are tested against impersonating/unauthorized actors.
- [ ] Privileged/break-glass governance and risk-based independent reviews exist.
- [ ] Non-human identity inventory, owners, purposes, scopes, and credential lifecycles exist.
- [ ] Vendor/SaaS access inventory and offboarding workflows exist.
- [ ] Retention and deletion are clearly defined, protecting identity data.
- [ ] Tests cover positive/negative cases, duplicate/out-of-order events, recovery, and downstream side effects.
- [ ] Evidence includes metadata on source, population, period, method, integrity, and limitations.
- [ ] Assessors/reviewers exist with separation of duties across evidence creation, assessment, and risk approval.
- [ ] Assessments distinguish Pass, Fail, Insufficient evidence, N/A, and exceptions.
- [ ] Findings have owners, impact, remediation, and retests on the right build/environment.
- [ ] Review triggers exist after changes to IdP, policies, recovery flows, SaaS, or incidents.
- [ ] Leadership conclusions state scope, period, unproven areas, and residual risk.

## 29. Key takeaways

- **Identity lifecycle** governs the entire process from creation, verification, linking, use, and state changes to revocation and handling of identity data.
- **Identity proofing, authentication, federation, and authorization are not the same**; each dimension requires appropriate requirements and evidence.
- **Authoritative sources and stable subject mapping** determine whether events/attributes apply to the right person or workload.
- Do not test only **new provisioning**: movers must remove old privileges, leavers must revoke real access paths, and recovery must not become an account takeover vector.
- **IdP disabled does not automatically prove sessions, tokens, cloud, SaaS, workers, or file shares have been revoked.**
- Workload, vendor, and break-glass identities have distinct lifecycles, owners, and risks; do not apply user checklists while ignoring their specifics.
- Distributed systems must control **duplicate/out-of-order events, partial failures, reconciliation, and effective access**.
- Assurance must distinguish **design, implementation, and operating effectiveness**; evidence must have provenance, scope, period, reliability, and limitations.
- When tests fail or evidence is missing, record **findings/evidence gaps, remediation, retests, and residual risk decisions** honestly; never use acceptance signatures to turn failures into passes.
- A mature program builds a loop of **risk → lifecycle requirement → identity control → test/evidence → assessment → response → monitoring/reassessment** across development and operations.

