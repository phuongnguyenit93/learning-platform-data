# Shared accounts in the IAM lifecycle

## 1. Lesson objectives

In Identity and Access Management (IAM), an account is more than a username and password. It also represents a principal, a set of permissions, authentication factors, active sessions, and an action history. When multiple people use the same account, these elements blur together and break the link between an action and the person who performed it.

This lesson belongs to the **Account lifecycle** chapter, focusing on managing shared accounts from proposal, access granting, operations, and membership changes through revocation and retirement. After this lesson, learners will be able to:

- Identify shared accounts and distinguish them from shared resources, roles, and workload identities.
- Explain risks to authentication, least privilege, auditing, and permission revocation.
- Choose alternatives or design compensating controls for systems not yet supporting individual accounts.
- Build joiner, mover, and leaver workflows and test revocation effectiveness across access paths.
- Evaluate log accountability rather than merely checking whether the system writes logs.

Configurations, deadlines, and records in this lesson are design examples for a hypothetical organization, not mandatory policies for every system.

## 2. What is a shared account?

A **shared account** is an account that multiple people can use to access a system under the same identity on the target system.

For example, three operations staff sign into a legacy application using the `legacy-operator` account. Even though they use three different machines, the application may only log:

```text
time=2026-11-26T02:15:00Z
actor=legacy-operator
action=change_shipping_address
resource=order-481
result=success
```

The record shows which account acted, but does not identify which person controlled the account at that moment. IP addresses or hostnames may aid investigation; they do not substitute for individual identity, especially behind NAT, VPNs, or shared workstations.

Shared accounts can exist in many forms:

| Form | Example | Issue to recognize |
| --- | --- | --- |
| Shared business account | `sales-team` logging into a vendor portal | Employees appear under a single identity |
| Shared admin account | Multiple admins using one local admin account | Broad privileges and weak accountability on changes |
| Collectively used default account | Many people using an appliance's built-in admin account | Credentials spread easily; may expose unmanaged access paths |
| Multi-activator emergency account | App recovery account used when primary login fails | Needs tracking of activator, authenticators, and post-review |
| Departed user's account reused by team | New hires sign into the old account to continue work | Broken link among identity, owner, and actual user |

Naming does not determine nature. An account named `nguyen.van.a` becomes a shared account if others are allowed to use it. Conversely, a group named `operations` is not a shared account if each member still signs in with an individual identity.

## 3. Distinguishing easily confused concepts

### 3.1. Shared resources vs. shared accounts

Multiple people collaborating on a resource do not need to share login credentials.

For example, the mailbox `support@example.com` can grant delegated permissions to Lan and Minh. Lan logs in with Lan's account, Minh logs in with Minh's account; both can work with the support mailbox.

In Microsoft 365, the account tied to a shared mailbox is not designed for direct sign-in; Microsoft documentation instructs blocking sign-in on that account. This illustrates sharing resources via authorization rather than distributing the mailbox account's password. [Source: Microsoft Learn — About shared mailboxes](https://learn.microsoft.com/en-us/microsoft-365/admin/email/about-shared-mailboxes?view=o365-worldwide).

### 3.2. Shared accounts vs. RBAC

**RBAC** (role-based access control) lets multiple people receive the same role while retaining separate identities:

```text
lan  -> role InvoiceReviewer
minh -> role InvoiceReviewer
```

On the target system, logs can still record `lan` and `minh`. In a shared model:

```text
lan  -> account invoice-admin
minh -> account invoice-admin
```

If the application sees only `invoice-admin`, assigning external groups does not automatically create the ability to tell the two people apart inside the application.

### 3.3. Shared accounts vs. workload identities

A workload identity is an identity for processes, services, or automated jobs. For instance, an invoice-export service uses its own identity to read data.

A platform deploying the same service across multiple instances does not turn the service identity into a human shared account. However, if staff grab the service's credentials to log in administratively or run manual steps, the boundary between human and workload is broken.

Separate:

- Individual identities for human actions.
- Workload identities scoped by service, environment, and purpose.
- Separately controlled emergency mechanisms for recovery needs.

Do not use one account for both scheduled jobs and interactive team logins. That usage causes credential rotation and individual privilege revocation to disrupt jobs.

### 3.4. Shared accounts vs. shared devices

A service-counter computer may be used by several people while still requiring each person to sign in or re-authenticate for transactions. That is a shared device with individual identities.

If the machine stays open under one shared account and every business action carries that identity, the organization must solve accountability at the application layer or redesign the workflow. A paper shift-handoff logbook alone is insufficient to prove who performed each action.

## 4. Why do shared accounts challenge IAM?

### 4.1. Losing attribution of actions to individuals

In IAM, **authentication** answers who is accessing, while **authorization** decides what that principal may do. With a shared account, the target system's answer may be only the shared account name.

During an incident, the organization needs to trace the chain:

```text
Actor
  -> personal authentication event
  -> access request and approval
  -> session using target account
  -> action on resource
```

Without a link between personal sessions and target sessions, app logs only prove the shared account operated. They cannot conclude a specific member caused the incident.

### 4.2. Privileges tend to accumulate

Suppose Lan only needs to view orders, Minh needs to update delivery addresses, and Huy needs to cancel orders. When all three share one account, admins tend to grant that account the union of all rights:

```text
view_order + update_address + cancel_order
```

As a result, Lan can also cancel orders. An intermediate portal only letting Lan open the app does not mean the app restricts Lan to view rights. Achieving granular authorization through an intermediary requires that layer to genuinely control actions and block bypass paths.

### 4.3. Revoking permissions is no longer deleting one user account

If Minh already knew the shared account's password, removing Minh from the HR group does not make Minh forget it. Minh might also retain session cookies, tokens, API keys, or recovery methods.

Therefore, offboarding must address both new access and previously issued access artifacts.

### 4.4. MFA easily becomes a shared factor

MFA is multi-factor authentication. If an entire team uses one password and shares copies of one TOTP seed, entering an OTP code does not distinguish who in the team is signing in.

Practices like posting OTP codes in a group chat or asking one person to tap approve for an entire shift weaken control and accountability. An MFA device kept in an office still needs tracking of custody, usage time, and recovery; device location alone does not prove who acted.

### 4.5. Larger blast radius and individual dependencies

One person may know the password, another holds the MFA phone, and the recovery email belongs to a departed employee. The organization faces both unauthorized access risk and the risk of losing legitimate access.

Separate three responsibilities:

| Responsibility | Meaning |
| --- | --- |
| Business owner | Confirms reason for existence, permission set, and list of allowed users |
| Technical custodian | Manages credentials, integrations, sessions, and recovery mechanisms |
| Authorized user | Individual granted usage within a defined scope and timeframe |

Knowing the password does not automatically confer authority to approve adding members.

## 5. Choosing solutions in order of priority

Before building credential-sharing mechanisms, identify the actual need: sharing work, sharing resources, or truly being forced into a single target identity?

| Need | Option to consider first | What to verify |
| --- | --- | --- |
| Multiple people doing the same business task | Individual accounts and RBAC/ABAC | App logs the actor and enforces exact permissions |
| Sharing a mailbox or calendar | Delegated resource permissions | Users sign in with individual identities |
| App supporting identity federation | SSO with personal identities | Mapping each person to the right app account or principal |
| Server or device administration | Individual admin identities; elevation mechanisms recording original user | Distinguish initial login user from effective account |
| Automated tasks | Dedicated workload identity or service account | Do not share credentials with interactive users |
| Legacy app supporting only one account | Vault, PAM, or broker with compensating controls | Limit secret exposure, manage sessions, block bypass paths |
| Recovery during identity outages | Monitored emergency access design | Available when primary components fail, with post-review |

**SSO does not automatically guarantee individual identities on the target system.** SSO can map each person to a separate account, or route multiple people into one legacy account. Inspect the specific integration flow.

Similarly, ABAC—attribute-based access control—can restrict who opens sessions by device, time, or risk level at an access gateway. It does not make a legacy app understand those attributes if the app only receives one shared account.

## 6. When can a shared-account exception be accepted?

A legacy app lacking individual identity support, or an appliance requiring a built-in recovery account, can create an exception need. Exceptions must be assessed by risk and controllability rather than treated as default provisioning.

An exception record should answer:

1. For which system and purpose is the account used?
2. Why is migrating to individual identities or delegation not yet feasible?
3. Who is the owner and who may use it?
4. Which permissions does the account hold, on which data and environments?
5. How are users authenticated and approved?
6. Where are credentials, MFA, and recovery methods protected?
7. How are target sessions tied to individuals and out-of-band logins detected?
8. How are rights revoked, exposed credentials rotated, and sessions terminated?
9. When is it re-reviewed, who accepts residual risk, and what is the replacement plan?

If the account can perform sensitive transactions without identifying the acting individual or controlling access paths, restrict functionality, add approval gates in an appropriate system, or discontinue that usage. Storing the password in a vault does not by itself resolve this business risk.

## 7. Control model when a shared account cannot yet be eliminated

A **vault** stores and controls access to secrets. **PAM** is privileged access management; depending on the product, it may add approvals, time-bound grants, session brokering, and activity recording. A **broker** is an intermediary executing or mediating access to the target system.

A reference design:

```mermaid
flowchart LR
    U["User with personal identity"] --> I["Personal IdP and MFA"]
    I --> P["Policy, approval, duration"]
    P --> B["PAM or session broker"]
    V["Vault holding target credential"] --> B
    B --> T["Legacy app with shared account"]
    I --> L["Centralized logs"]
    P --> L
    B --> L
    T --> L
```

This design has specific control points:

- **Entry identity:** everyone logs into the vault with a personal account, never another shared account.
- **Grant decision:** check roles, attributes, purpose, approval, and duration for each request.
- **Target credential:** prefer not revealing secrets to users; the broker uses the secret to open sessions when integration permits.
- **Target session:** bind a session ID to the requester and enforce feasible technical limits.
- **Access paths:** restrict direct logins bypassing the broker using controls supported by the app, network, or devices.
- **Auditing:** correlate events from IdP, approvals, broker, and app; alert when logins occur without matching broker sessions.

Product example: Microsoft Entra supports password-based SSO for compatible apps, where users sign in with organizational accounts and the intermediary fills shared credentials. This is password-based login brokering, not equivalent to the app implementing OIDC identity federation. [Source: Microsoft Learn — Share accounts with Microsoft Entra ID](https://learn.microsoft.com/en-us/entra/identity/users/users-sharing-accounts).

### 7.1. What does hiding the password mean?

Not displaying the password reduces copying and secret sprawl. However, it does not prove a user cannot extract cookies, tokens, or sensitive data from sessions on devices they control.

Define the threat model and solution capabilities. A broker creating sessions inside a managed environment provides different controls than a browser extension auto-filling passwords on personal browsers.

### 7.2. Time limits must attach to session termination mechanisms

Session-opening permission may expire after 30 minutes, yet an app session may live for hours. Enforcing time-bound access requires terminating target sessions or constraining sessions inside an intermediary environment.

If the app does not support session revocation, document this limit and design compensating controls. Never treat vault request expiration as proof the target session ended.

### 7.3. Concurrent access must preserve personal attribution

If multiple people use the target account simultaneously and logs cannot distinguish sessions, attribution weakens.

Exclusive checkout per time slot can be applied when suitable, yet exclusive checkout is only meaningful if no stale sessions remain and no out-of-band logins exist. For concurrent access, require session IDs or equivalent proof tying each action to a user; logging only password retrieval timestamps is insufficient.

## 8. Managing the account and user rights across two lifecycles

A shared account has two objects to manage:

1. **Target account:** reason for existence, permission set, credentials, recovery methods, state, and retirement plan.
2. **Per-person usage rights:** who may use it, scope, duration, approvals, and related session states.

Lan leaving does not necessarily mean deleting the target account if the team still needs it. Conversely, when the target account retires, all related rights and sessions must be handled.

### 8.1. Proposing and creating the account

Before creating or onboarding an existing account under governance:

- Check feasibility of personal identities, delegated authorization, or workload identities.
- Designate a business owner and technical custodian.
- Document exception justification, required permissions, environment, and review date.
- Separate accounts by purpose and risk level; avoid one account for both testing and production.
- Set up secret management, MFA, recovery, and logging before granting usage rights.
- Remove or rotate changeable default credentials; check preconfigured access methods.
- Identify dependencies before rotating credentials or disabling an active account.

Every account needs an accountable owner; avoid vague group names like "IT" unless approval and review contacts are clearly identified.

### 8.2. Joiner — adding users

A new joiner requires a separate access-grant decision:

1. Verify the person's identity and employment status.
2. Owner approves purpose, scope, and duration.
3. Grant rights via managed groups or policies, preferring time-bound grants.
4. Require personal MFA and device conditions if appropriate.
5. Verify access paths and store grant evidence.

Do not send passwords via email or chat as a default onboarding step. If a solution must disclose secrets, govern disclosure and ensure secrets can be rotated upon revocation. You need not automatically rotate passwords every time a member joins if the model never discloses secrets and policy does not require it; the decision depends on risk and integration style.

### 8.3. Mover — role or responsibility changes

When someone switches teams, re-evaluate usage need instead of keeping all old rights.

For example, Minh moves from operations to data analytics. Minh no longer needs permission to open `legacy-operator` sessions. The workflow must revoke previously granted groups, handle open sessions, and inspect temporary rights or approvals.

If Minh previously knew the secret, handle that secret under the same principle as someone removed from the authorized user set. Department transfer can still be a privilege-revocation event for this account.

### 8.4. Leaver — terminating usage rights

Revocation must traverse every path capable of providing access:

| Layer to handle | Typical action | Required evidence |
| --- | --- | --- |
| Personal identity | Disable or restrict account on HR event | Status change event at identity source |
| Group/policy rights | Remove memberships and temporary rights | New access requests denied |
| Access requests | Cancel pending requests, unused approvals, scheduled sessions | No requests remain triggerable post-revocation |
| Vault/PAM/broker | Revoke secret read, checkout, and session open rights | Cannot retrieve secrets or open new sessions |
| Active sessions | Terminate broker and target sessions where supported | Evidence sessions can no longer act |
| Potentially known secrets | Rotate passwords or related credentials | Old credentials no longer accepted |
| Tokens and keys | Revoke issued or user-created tokens/keys | Old tokens/keys rejected per system mechanism |
| Recovery and MFA | Remove invalid devices, recovery channels, backup codes | Departed person cannot reset passwords or re-enroll |
| Out-of-band rights | Handle sub-accounts, delegations, direct access paths | No equivalent leftover access paths remain |

Not every system supports per-session or per-token revocation. Where unsupported, determine remaining lifetime, app/network blocking options, and impact on legitimate users. Never mark revocation complete without understanding this gap.

### 8.5. Periodic review

Owners must confirm:

- The account remains necessary and no better alternative exists yet.
- Each granted user still needs that access.
- Permission set and environments remain appropriate.
- Secrets, MFA, and recovery remain controlled.
- Brokered access paths and attribution remain effective.
- Exceptions have not expired or were properly re-authorized.

"Nobody complained" and "the account still gets logins" do not prove the user list is accurate.

### 8.6. Retirement

When a system is replaced or need ends:

1. Inventory dependencies and finish handing off work, data, and integrations.
2. Revoke all usage rights and block new grants.
3. End sessions, disable credentials, and handle related tokens/keys.
4. Disable then delete the account per organizational policy and system capability.
5. Retain approval evidence, retirement timestamp, and logs per defined retention.

Retaining account records for audit does not mean keeping credentials usable.

## 9. MFA, recovery, and emergency access

### 9.1. Prefer MFA bound to individuals

Each person should authenticate individually before using a shared account. Session-opening decisions must tie to personal authentication and appropriate assurance.

If the target system has its own MFA, still design how to satisfy and govern that factor. IdP MFA does not automatically replace target MFA, nor should it blindly justify turning off target MFA.

Avoid copying one TOTP seed across many people as a long-term governance pattern. Copied seeds keep generating codes until rotated; removing someone from a chat channel does not revoke their copy.

### 9.2. Recovery is an access path

Password reset emails, phone numbers, backup codes, and MFA re-enrollment rights can enable re-taking the account even after the primary password rotates.

Define who controls each recovery channel, how changes are approved, and corresponding logs. Recovery secrets must be protected like high-value credentials, never pasted into tickets or team-wide docs.

### 9.3. Emergency accounts have their own lifecycle

Emergency access must support resilience while keeping accountability clear. Where platforms allow, use distinct personal emergency identities to improve attribution.

If a shared emergency account is unavoidable, define who may activate it, who holds authenticators, monitoring mechanisms, and post-use checks. Availability tests must be planned so they do not create uncontrolled admin activity.

Do not design emergency mechanisms depending completely on the exact component they must replace during an outage. After each use, review actions, end sessions, and handle exposed secrets or factors per policy.

## 10. Credential rotation and session revocation are distinct

**Credential rotation** is replacing a secret or authentication factor. **Session revocation** is invalidating continued use of already-granted post-authentication state.

Changing a password can prevent new logins with the old password, yet does not necessarily invalidate:

- Existing session cookies.
- Access tokens or refresh tokens.
- Separate API keys or SSH keys.
- Sessions in other integrated applications.
- New credentials created by the user before revocation.

Exact effects depend on the system. Verify actual behavior rather than inferring from a "password changed successfully" notice.

An operational credential rotation workflow should include:

1. Identify target account, consumers, and other auth paths.
2. Block issuing new rights or opening new sessions if the situation warrants.
3. Rotate credentials via a system-supported mechanism.
4. Update the vault and legitimate consumers over secure channels.
5. Confirm legitimate access works and old credentials are rejected.
6. Revoke sessions, tokens, and other artifacts per event scope.
7. Record results, failures, and remediation steps.

If the system and vault fall out of sync after a password change, resolve that state before reopening access. Never restore a compromised secret simply to make login tests pass.

In suspected account compromises, immediate locking or isolation per incident response may be needed alongside evidence preservation. Incident cadence need not mirror routine maintenance changes.

## 11. Example governance records and log chains

The examples below illustrate data to manage; they are not schemas or configs for a specific product.

### 11.1. Account record

```json
{
  "accountId": "legacy-operator",
  "targetSystem": "legacy-order-console",
  "environment": "production",
  "accountType": "shared-human-access",
  "businessOwner": "order-operations-owner",
  "technicalCustodian": "iam-operations",
  "purpose": "Handle approved delivery-address corrections",
  "credentialRef": "vault://legacy-order/legacy-operator",
  "accessPath": "managed-session-broker",
  "eligibleGroup": "legacy-order-operators",
  "approvalRequired": true,
  "requestValidityMinutes": 30,
  "targetSessionTermination": "broker-enforced-and-verified",
  "exceptionReviewDue": "2026-12-15",
  "replacementPlan": "Migrate to individual application identities"
}
```

`credentialRef` is a hypothetical reference to a vault, not a secret. Records must also include actual permissions, per-token revocation capabilities, and integration limits.

The 30-minute limit in the record only matters when enforced. If the broker cannot terminate target sessions as described, fix the design or document the limit; never keep an "enforced" label merely to fill out a form.

### 11.2. User-to-session correlation record

```json
{
  "eventType": "shared_account_session_started",
  "eventTime": "2026-11-26T02:00:00Z",
  "requestId": "req-481",
  "actorId": "employee-lan",
  "targetAccount": "legacy-operator",
  "targetSystem": "legacy-order-console",
  "brokerSessionId": "broker-session-173",
  "targetSessionRef": "target-correlation-628",
  "approvalRef": "approval-204",
  "authenticationRef": "auth-event-910",
  "expiresAt": "2026-11-26T02:30:00Z",
  "result": "success"
}
```

`targetSessionRef` must be a non-authenticating correlation ID. Never put session cookies, bearer tokens, passwords, TOTP seeds, or recovery codes into logs.

### 11.3. Evaluating evidence strength

An event sequence might look like:

```text
02:00:00Z  employee-lan passes personal MFA
02:00:05Z  req-481 approved for address correction
02:00:08Z  broker-session-173 opens session target-correlation-628
02:15:00Z  app logs edit on order-481 within target-correlation-628
02:25:00Z  session ends; app confirms session is no longer valid
```

This chain supports attributing the action to Lan if session IDs map reliably and access paths are controlled. If the app logs no session ID and multiple people operate concurrently, timestamp overlap alone is insufficient to conclude attribution.

Logs must be protected against unauthorized alteration/deletion, time-synchronized, and access-restricted. Screen or session recording also requires minimizing captured data, restricting access, and setting suitable retention; never record authentication secrets for observability.

## 12. Scenario: someone leaves the operations team

An operations team has Lan, Minh, and Huy. A legacy delivery app supports only one account `legacy-operator`. Initially, everyone knew the password, OTPs went to Minh's phone, and app logs recorded only the shared account name.

Minh transfers departments. Simply removing Minh from the IdP group leaves gaps:

- Minh can log in directly using the known password.
- Minh's phone can still receive OTPs or trigger recovery.
- Old session cookies may remain active.
- Keys Minh created inside the app may still be valid.

An appropriate handling plan for this scenario:

| Action needed | Purpose |
| --- | --- |
| Revoke Minh's rights on IdP, vault, and broker | Block new grants via managed flows |
| Cancel pending requests and end related sessions | Prevent reusing approvals or continuing old sessions |
| Rotate the shared password since Minh knew it | Invalidate the disclosed secret |
| Replace MFA factors and recovery channels Minh controlled | Prevent authenticating or reclaiming the account via other paths |
| Inventory and revoke related tokens/keys | Handle credentials independent of passwords |
| Enforce brokered access if feasible | Reduce further secret sprawl and out-of-band logins |
| Re-verify with Lan and Huy | Confirm authorized users can still work |
| Store revocation evidence and remaining limits | Enable realistic outcome assessment |

If the system cannot separate Minh's sessions from the other two, all shared-account sessions may need termination before authorized users reopen sessions. Coordinate operational impact; never assume per-user selective revocation is always possible.

After the change, Lan and Huy use personal identities to open brokered sessions. The app still has only one shared account, so this remains a compensating control. A plan to migrate to individual app accounts still requires tracking.

## 13. Verifying governance via actual behavior

Closing a ticket does not prove an account is properly governed. When deploying or rehearsing workflows, confirm observable outcomes:

| Scenario | Expected outcome |
| --- | --- |
| Unauthorized person requests a session | Denied with an audit event |
| Authorized user fails MFA or device conditions | Session denied per designed policy |
| Revoked person tries opening a new session | Denied across every remaining provisioned path |
| Session whose access grant expired | Cannot keep acting past committed limit |
| Using old password after mandatory rotation | Rejected by target system |
| Using old token after revocation handling | Rejected per defined mechanism and validity window |
| Direct login outside the broker | Blocked, or detected and handled within accepted limits |
| Tracing a sensitive change | Links person, request, session, and action with declared confidence |

Testing old credentials must happen within authorized scope via safe procedures, avoiding lockouts or unintended outages. When an outcome cannot be tested directly, record status and alternative verification clearly.

Useful measurements include shared accounts with owners, overdue exceptions, share of sessions attributable to individuals, out-of-band logins, and time from revocation event to invalidation across related paths.

Never use reduced account counts as a sole metric. Merging multiple low-privilege accounts into one high-privilege shared account lowers counts while increasing risk.

## 14. Common poor practices

| Practice | Why it fails to solve the problem | Remediation |
| --- | --- | --- |
| Storing passwords in internal docs | Hard to control copies and readers | Access-controlled secret management; prefer session brokering |
| Enabling MFA yet sharing one seed | Cannot identify individuals; copies hard to revoke | Personal MFA at entry and separate target-factor management |
| Removing user from group and marking done | Known secrets, sessions, and issued tokens may still work | Revoke across all related access paths |
| Changing password and assuming all sessions ended | Session state may be independent of password | Verify and execute session/token revocation |
| Using one person's account as a shared account | Wrong owner; personal dependency and hard offboarding | Switch to personal identities or managed exceptions |
| Having humans and batch jobs share an account | Hard to rotate secrets without breaking workloads | Separate identities and permission sets |
| Assuming a vault solves all auditing | Vault may only log who checked out a secret | Add session/action correlation and block bypass paths |
| Relying solely on IP for attribution | Multiple people can share network sources | Use personal identities and reliable session correlation |
| Keeping exceptions forever because the system runs | No incentive to fix limitations | Assign owners, review milestones, and replacement plans |

## 15. Principles to remember

A shared account is a decision about identity models and accountability, not merely how to store a password for a team.

Prefer giving each person an individual identity granted permissions on shared resources. When a system forces a shared target account, manage the account lifecycle and per-person access lifecycle separately; protect credentials, MFA, and recovery; control sessions; and keep evidence sufficient to understand who did what.

Claims like "revoked," "expired," or "traceable" must align with actual system enforcement capabilities. Unresolved limitations need an owner, review deadline, and migration path.
