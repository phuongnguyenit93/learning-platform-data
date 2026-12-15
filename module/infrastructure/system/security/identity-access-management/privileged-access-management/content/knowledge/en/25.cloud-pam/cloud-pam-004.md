# Assume-role workflow

Assume-role is a workflow in which an authenticated identity requests use of a role, then receives a session with temporary credentials to perform work within a permitted scope. In Cloud PAM, the goal is turning powerful privilege usage into a conditional, time-bound process traceable back to the accountable human or workload.

This lesson uses AWS IAM and AWS Security Token Service (STS) to illustrate assume-role terminology. Designs for work requests, approvals, JIT, evidence, and incident response are recommended PAM implementation models; not all of those steps are built into a single STS API call.

A temporary session is not automatically a safe session. If the role is overly broad, the request source is uncontrolled, or users bypass the approval gate, governance risk remains even when credentials live only briefly.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish source identity, target role, role session, and temporary credentials.
- Separate permission to assume a role from permission to act after assuming it.
- Design workflows for operators and workloads without sharing identities.
- Bind PAM requests to role, resource, purpose, and timeframe.
- Identify approval bypasses, role chaining, and indirect administrative rights.
- Verify effective identity, permitted actions, and cases that must be denied.
- Distinguish blocking new sessions, revoking active sessions' rights, and remediating prior impacts.

## 2. Components to Distinguish

### 2.1. Source Identity

The source identity is the principal used to initiate the request. It can be:

- An enterprise user signed in through an identity federation system.
- A source role currently used by a human or workload.
- A workload holding a platform-provided identity.
- A PAM broker executing calls on behalf of a verified request.

Know where the source identity comes from, who controls it, and how to prove the human or machine using it. A username in a description field does not replace authentication.

### 2.2. Target Role and Role Session

The target role is the object defining access capabilities. A role session is a single use of the role with specific context and duration.

Keep the two concepts separate:

| Component | Question to Answer |
| --- | --- |
| Source principal | Who or which workload is requesting? |
| Target role | Which set of capabilities can be used? |
| Trust policy | Which principals are permitted to enter the role, under what conditions? |
| Permissions policy | What is the role permitted to do? |
| Session | Which specific use instance, with what context and duration? |
| Temporary credentials | What is used to authenticate requests in the session? |
| PAM grant | Why is this usage permitted under organizational workflow? |

A PAM grant and a cloud session are not the same object. The system needs a way to link them instead of assuming that creating a session means valid approval exists.

### 2.3. Temporary Credentials Are Still Secrets

AWS STS AssumeRole returns a credential set consisting of an access key ID, secret access key, and session token, along with expiration details. These credentials authenticate requests within the role session context. The requested duration must fit API limits and role configuration. For role chaining via CLI or API, sessions are limited to a maximum of one hour. [AWS STS AssumeRole reference](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html).

Never place credentials into:

- Ticket contents.
- Approval records.
- Support chats.
- Application or pipeline logs.
- Screenshots.
- Artifacts or source code.

Anyone holding leaked credentials can use them without walking through the original sign-in flow. Therefore, restricting where credentials appear is just as important as limiting their lifetime.

## 3. Two Different Authorization Decisions

### 3.1. Can You Enter the Role?

The first decision evaluates the source principal and trust relationship to determine whether the assume-role request is accepted.

In AWS, accessing a role in another account requires configuring trust on the target side and appropriate AssumeRole call permissions on the source side. Within the same account, a trust policy granting directly to a principal can create a different allow path than trusting only the account and delegating via identity policies; do not apply one blanket formula to every case. [AssumeRole permission contract](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html).

During review, identify the actual grant path used. A role named production-readonly with overly broad trust can still be assumed by unintended principals.

### 3.2. Once in the Role, Can You Perform This Action?

The second decision occurs when the session calls a target service. Succeeding at assume-role does not prove the session can read an object, edit a setting, or administer a specific resource.

Permissions of the source identity and target role do not automatically add together into a combined permission set for requests using target credentials. When a session policy is passed, it limits the permissions the role's identity policy grants to the session, and is not used to grant permissions beyond that. [Using roles via AWS API](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-api.html).

A safe mental model is always asking two separate questions:

~~~text
Role entry gate:
    May this principal create a session for this role?

Resource entry gate:
    May this session perform this action on this resource?
~~~

### 3.3. Do Not Reduce All of IAM to One Intersection

Effective permissions also depend on policies applying to the request and how the principal is referenced. Resource policies, permissions boundaries, organization policies, and explicit denies play distinct roles; an applicable explicit deny can block an allow. Evaluate exact context rather than treating a role policy or session policy as the entire authorization system. [AWS IAM policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html).

In PAM design, this drives a practical requirement: test effective permissions against real resources in a test scope rather than just reading a role name or seeing one narrow policy.

## 4. From Work Need to a Clearly Scoped Role

### 4.1. Define Actions Before Selecting a Role

A good request does not just say "need production access." It clarifies:

- Work to be completed.
- Account and environment.
- Service and resource set.
- Actions to perform.
- Excluded actions.
- Expected duration.
- Approval or auto-approval conditions.
- Accountable owner.
- Evidence to store.

For example, an on-call engineer needs to read two report objects in a defined prefix to investigate a reconciliation error. That need does not require a role administering all storage or modifying bucket policies.

### 4.2. Separate Usage Rights from Rights to Alter Granting Mechanisms

Operational roles should not themselves be able to:

- Modify their own trust policy.
- Attach additional permissions policies.
- Create new principals to retain access.
- Disable or alter audit paths.
- Grant permissions to out-of-scope workloads.
- Modify the broker or policy engine checking grants.

These are capabilities to administer the granting mechanism itself. If the same role both performs work and modifies its own constraints, the initially described scope may not hold.

### 4.3. JIT and JEA Complement Each Other

Just-in-Time limits when access is used. Just Enough Administration limits which tasks can be performed.

A full-admin session for 15 minutes has a short duration yet can cause wide impact. Conversely, a narrow role granted permanently to everyone still creates standing access.

An appropriate design typically combines:

- A narrowly scoped base role.
- Task-based usage conditions.
- A session short enough for the work.
- Resource and action restrictions.
- Mechanisms to monitor and block continued usage when needed.

Do not pick a duration just to hit a neat number. Balance task time, refresh capability, and incident response speed if credentials leak.

## 5. Reference Workflow for Human Operators

### 5.1. Overview

~~~text
Operator
    |
    v
Enterprise sign-in and authentication condition check
    |
    v
Submit request: task + role + resource + timeframe
    |
    v
PAM checks policy, owner, and approval if required
    |
    v
Create grant with scope, duration, and correlation ID
    |
    v
Session issuance path verifies grant and calls token service
    |
    v
Receive temporary session within enforced scope
    |
    v
Verify effective identity, perform task, record audit
    |
    v
Close: block further issuance, manage credentials, reconcile
~~~

The diagram illustrates responsibilities. Depending on architecture, the PAM portal might not directly hold credentials. A broker, federation mechanism, or credential provider may handle session issuance.

### 5.2. Step 1: Authenticate Identity and Context

PAM must know the real human requesting, account status, and authentication conditions commensurate with the privilege level.

For humans, policy may require step-up authentication. However, understand how authentication proof is passed to the session issuance point. Never assume a claim or condition from direct sign-in automatically appears in every federation flow.

The goal is verifying conditions right where the authorization decision happens. A string `"mfa=true"` sent by the client is not reliable evidence.

### 5.3. Step 2: Evaluate Need and Create Grant

An illustrative grant:

~~~yaml
grantId: GRANT-2841
requester: operator-017
purpose: Investigate invoice reconciliation error
target:
  account: "444455556666"
  environment: production
  role: billing-evidence-reader
scope:
  actions:
    - read-approved-evidence
  resourceSet: billing-run-2026-11-26
validity:
  startsAt: "2026-11-26T14:00:00+07:00"
  endsAt: "2026-11-26T14:30:00+07:00"
approval:
  policy: production-evidence-read
  reference: CHG-2841
state: approved
~~~

This is an illustrative business schema of the PAM system, not an AWS policy sent directly to STS. Abstract action names must map to real permissions and real resources.

Grants must live in an access-controlled system. Clients must not modify requester, resourceSet, or state and use the edited record to obtain credentials.

### 5.4. Step 3: Issue Session Through a Controlled Path

The session issuance point must re-verify:

1. The grant still exists and is active.
2. The requester or workload matches the grant.
3. Role and account match the approved target.
4. Resource scope is mapped accurately.
5. The request does not ask for duration or capabilities exceeding scope.
6. No active revocation decision applies.
7. Correlation ID is attached per traceability rules.

Having a grant does not automatically constrain the session to every field of the grant. The architecture must translate necessary limits into real policies, roles, conditions, or enforcement points.

If the grant lists only two objects yet the target role still reads the entire bucket with no further constraints, the system is not enforcing the promised scope.

### 5.5. Step 4: Verify Effective Identity

Before sensitive operations, verify you are using the right:

- Account.
- Role.
- Session and task.
- Environment.
- Region or relevant service if applicable.

Tools with multiple profiles, environment variables, or caches easily pick the wrong credentials. Seeing the right role in the PAM UI does not guarantee the API-calling process uses that role.

Identity verification is only a context check. It does not replace testing specific actions and resources.

### 5.6. Step 5: Close and Reconcile

When the user clicks end:

- Issue no more sessions or refreshes outside conditions.
- Close interactive flows per system capability.
- Clean up credentials stored in system-managed locations.
- Determine whether the cloud session remains valid or has had permissions blocked.
- Reconcile actions against approved work.
- Store evidence and mark the grant closed.

Never record "all access revoked" solely because the browser window closed.

## 6. Approvals Must Sit on the Execution Path

### 6.1. Risk of UI-Only Approvals

Suppose the PAM portal forces users to request approval, yet the source principal can still call STS directly to enter the same role. Then the approval flow is merely a UI process; it does not control all session-issuance paths.

A crucial test is: with the same source principal and no valid grant, can a target session be created via CLI, SDK, or another API?

If yes, determine whether that is an intentionally permitted path or a gap in the PAM boundary.

### 6.2. Design Approaches

You can apply one or a combination of:

- Only the broker is permitted to enter operational roles; the broker checks grants before issuing sessions.
- Grant limited entitlements or source permissions through a controlled mechanism.
- Use task-specific roles with clear scopes rather than all requests entering one broad role.
- Place conditions at the resource point that protected context can satisfy.
- Restrict credential issuance paths and protect their configurations.

Each approach has risks. The broker can become a high-privilege asset; entitlements can lag in revocation; task-specific roles can increase management overhead.

Choose a boundary verifiable in real infrastructure, not just appending a ticket ID to the session name.

### 6.3. Avoid Turning the Broker into an Internal Confused Deputy

The broker must distinguish:

- Who may request.
- On whose behalf they may request.
- Which roles may be chosen.
- Which accounts may be chosen.
- Which resources may be mapped.
- Which context values may be set.

If a broker accepts any arbitrary role ARN from a request and uses its own broad permissions to assume it, users can borrow the broker to act outside their permissions.

Maintain a managed target catalog, verify owners, and validate every reference. Do not treat the broker's permissions as proof that the requester is also permitted.

## 7. Workloads Need Separate Workflows

### 7.1. Machine Identities Are Not Automated Human Accounts

Workloads can be:

- Deployment pipelines.
- Inventory jobs.
- Backup agents.
- Credential rotation services.
- Scheduled operational tools.

Never use a human account with personal credentials to keep automated work running. Machine identities need their own owners, purposes, runtime scopes, and lifecycles.

### 7.2. Grant Access Based on Workload and Run

A pipeline request should bind to appropriate attributes such as:

- Trusted repository or code source.
- Workflow or job type.
- Release environment.
- Approved version.
- Run ID.
- Target resources.
- Maximum duration.

Attributes have value when the issuing source is trusted and mappings are protected. A variable arbitrarily set by anyone editing code should not become grounds for granting production access.

### 7.3. Restrict Long-Lived Credentials and Unbounded Refresh

Prefer workload identity mechanisms appropriate for the platform. If source credentials stored in a vault are unavoidable, control who can retrieve them, purpose, duration, rotation, and revocation.

Short sessions do not reduce standing access if a workload can continually obtain new sessions using an overly broad standing source permission. Manage re-issuance capability too.

When a job finishes, the design must specify which credentials remain and who could reuse them. Avoid sharing caches across jobs that do not share a trust boundary.

## 8. Session Context and Traceability

### 8.1. Session Names Aid Correlation, Not Identity Proof

A name like `chg2841-operator017` can help searching. Yet if callers can choose any value freely, that name does not prove `operator017` was the caller or that `CHG-2841` was approved.

Naming rules must accompany:

- Authenticated identity.
- Permission checks on setting fields.
- Grant records.
- Session creation events.
- Session usage events.

Avoid putting personal data or unnecessary secrets into session names, as names may appear across many log systems.

### 8.2. Source Identity

AWS supports source identity to associate session activity with the source identity. Once set, the value is immutable within the session and persists across role chaining. Using this feature requires corresponding permissions and trust, including requirements related to `SetSourceIdentity`. The value still must be bound to a trustworthy source; a client-chosen string alone does not authenticate identity. [Monitor assumed role activity](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp_control-access_monitor.html).

In PAM design, specify who can set this value and how it maps to a human or workload. Do not rely on a rule checking only a valid prefix as full proof of identity.

### 8.3. Attributes Used for Authorization Must Be Protected

If session attributes or tags influence resource permissions, manage the ability to set them as a security permission.

For instance, if `environment=production` unlocks production access, requesters must not arbitrarily assign that attribute just because the API accepts a string parameter.

Likewise, `ticket=CHG-2841` does not replace looking up approval status. A field for traceability and a condition used to grant access carry different responsibilities.

### 8.4. External ID in Third-Party Access

External ID reduces confused-deputy risk when a vendor assumes roles for multiple customers. The vendor must supply the customer-specific value, and the customer requires that value in trust. AWS does not treat external ID as a secret; it does not replace credentials or principal authentication. [Third-party account access](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_common-scenarios_third-party.html).

A useful integration test is ensuring requests with a missing or wrong external ID are blocked when trust requires it. Never add external ID as a "secondary password" while leaving trust overly broad.

## 9. Role Chaining and Indirect Administrative Rights

### 9.1. Inventory the Path, Not Only the Final Role

An access path may look like:

~~~text
User -> base role -> operational role -> cross-account admin role
~~~

Each hop increases requirements on:

- Trust.
- Identity mapping.
- Session conditions.
- Correlated logs.
- Revocation capability.
- Time limits.
- Effective access review.

Do not add hops just to insert another role labeled "PAM." Every hop must serve a concrete boundary.

### 9.2. Do Not Assume Earlier-Hop Constraints Propagate

If the first session has a narrow scope yet is allowed to assume a broad target role, the later hop can create capabilities beyond the original goal.

Check permissions and conditions of the target role separately. Grant constraints must continue to be enforced where impact happens; do not infer them from the caller having passed through an earlier session.

Designs should limit which roles can be chained further and the purpose of each path. Appropriate direct roles can be used instead of a long, hard-to-verify chain.

### 9.3. AssumeRole Differs from PassRole

AssumeRole creates a session for a principal to use a role. PassRole grants permission to pass a role to an AWS service to use within an appropriate resource configuration context. Someone who cannot assume a role themselves may still cause impact through a service if allowed to attach a strong role to a workload they control. [AWS IAM PassRole permissions](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_passrole.html).

Therefore, when inventorying privileges, inspect permissions to create or edit workloads, change code, and attach identities. Blocking only AssumeRole is insufficient if an equally powerful indirect execution path remains.

## 10. Profile Usage Example and Session Verification

### 10.1. Illustrative Configuration

With a validly configured credential source, AWS CLI can use a role profile to call AssumeRole and manage temporary credentials, including CLI caching and refreshing mechanisms. Caches and re-issuance capabilities must be protected and controlled. [Using an IAM role in AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-role.html).

~~~ini
[profile billing-evidence]
role_arn = arn:aws:iam::444455556666:role/billing-evidence-reader
source_profile = approved-source
role_session_name = chg2841-op017
duration_seconds = 900
~~~

This example only illustrates how a target profile references a source. It does not create a PAM grant and does not prove `approved-source` passed approval. Naming a profile `approved` confers no security properties.

The source must be established via an organizationally appropriate mechanism. Never put secret access keys in example files or ask users to share broker credentials.

### 10.2. Check Before Performing Work

In an authorized test environment, verify the profile's identity before testing resource permissions. Compare output against the expected account and role.

Then test two groups:

- Required actions on approved resources.
- Out-of-scope actions that must be denied.

Never use a production write or delete operation just to test a role. Choose lab resources and controlled-impact tests.

### 10.3. Avoid Mixing Up Source and Target

Common operational mistakes:

- Terminal still holds credential environment variables from another session.
- Child tools do not use the same profile.
- IDEs or SDKs have a different credential provider than CLI.
- A process keeps running after the user closes the UI.
- A job reads the cache or mount from a prior job.

Identify which tool actually holds credentials and its credential-selection order. Checking the account in another UI does not replace checking the process calling the API.

## 11. Evidence to Retain

### 11.1. Minimum Correlation Chain

~~~text
Business request
        |
        v
Policy decision or approval
        |
        v
PAM grant
        |
        v
Session creation event
        |
        v
Action on resource
        |
        v
Expiry / access block / reconciliation
~~~

A good record answers:

- Who requested and who approved?
- Which role, account, and scope?
- Was the grant active when the session was created?
- Which session performed which action?
- Did the action fall within the approved need?
- Upon closure or revocation, what did the system do?
- Are there signs of out-of-band usage or anomalous re-issuance?

### 11.2. Illustrative PAM Record

~~~json
{
  "event": "privileged_session_issued",
  "grantId": "GRANT-2841",
  "changeId": "CHG-2841",
  "requester": "operator-017",
  "issuer": "pam-session-service",
  "targetAccount": "444455556666",
  "targetRole": "billing-evidence-reader",
  "roleSessionName": "chg2841-op017",
  "scopeReference": "billing-run-2026-11-26",
  "decision": "allow",
  "correlationId": "pam-session-019"
}
~~~

This is a proposed business record, not a raw CloudTrail template. Avoid assuming illustrative field names always appear in cloud logs.

Never store credentials in evidence. Use appropriate metadata only when correlation is needed, and protect log read access.

### 11.3. Verify Log Coverage

Do not assume every action on every resource type appears automatically in the same log source.

During deployment, verify:

- Where session creation events are collected.
- Under which configuration target service activity is collected.
- Whether certain operations require separate logging enabled.
- Latency and retention duration.
- Which account holds the evidence.
- Which principals can modify audit settings.
- How missing events are detected.

If the business need is reading two objects, logs showing only AssumeRole do not prove which objects were accessed.

### 11.4. API Monitoring Is Not Session Recording

Assume-role often serves APIs or automated tools. Not every use has a terminal or screen to record.

You may need to combine API logs, PAM events, pipeline logs, and interactive session recording where appropriate. Screen recording does not replace resource logs; API logs also do not automatically provide full user interaction context.

## 12. Expiry, Blocking New Issuance, and Revocation

### 12.1. Three Independent States

| Action Needed | Expected Effect |
| --- | --- |
| Block new session issuance | Principal cannot obtain further credentials for the role |
| Block permissions of active sessions | Already-issued credentials can no longer perform blocked actions |
| Remediate prior impacts | Restore configs, assess data, and clean up spawned permissions |

Changing trust to prevent new assumptions should not be treated as proof that all old sessions lost access. Similarly, deleting credentials on one machine does not prove copies elsewhere cannot be used.

### 12.2. Revocation in AWS Must Follow the Right Mechanism

For standard IAM roles, AWS provides a mechanism attaching a policy that denies sessions created before a timestamp; this can affect multiple users of the same role. Roles from IAM Identity Center permission sets must follow Identity Center's corresponding revocation procedure. [Revoke temporary IAM role credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html).

Runbooks must identify role type, blast radius, and post-action verification. Do not run a broad revocation operation as if closing just one person's session.

### 12.3. Verify Blocking Effectiveness

After performing revocation measures:

1. Verify new sessions cannot be obtained via the blocked path.
2. Run controlled tests with old sessions to confirm permissions are denied.
3. Verify brokers, caches, and jobs do not recreate the access path.
4. Monitor events after the revocation timestamp.
5. Assess impact on legitimate users or workloads.
6. Record outcomes along with verification timestamps.

Account for system propagation delays and test boundaries. A network error does not prove credentials had permissions blocked.

### 12.4. Revocation Does Not Stop All Ongoing Effects

A session may already have:

- Created jobs.
- Altered configurations.
- Deployed workloads.
- Created other principals.
- Exported data.
- Granted permissions on other resources.

Those effects must be investigated and handled separately. A blocked session does not mean configurations reverted or data was recovered.

## 13. Incident Scenario: Leaked Session Credentials

### 13.1. Context

A diagnostic job accidentally writes temporary credentials into an artifact. The session holds permission to read a set of production reports.

The owner discovers this before the session expires. Merely deleting the artifact is insufficient because it is unknown whether anyone downloaded a copy.

### 13.2. Reference Handling Sequence

- Preserve required evidence and restrict further access to the artifact.
- Identify role, issuance timestamp, grant, and issuing source.
- Block re-issuance if the source or grant risks abuse.
- Use the appropriate mechanism to block permissions of affected sessions.
- Verify the blocking measure with controlled tests.
- Query session activity across suitably scoped log sources.
- Assess accessed data or spawned permissions.
- Fix the credential leak vector and check related copies.
- Restore legitimate access with a fresh session once conditions are met.

Revocation scope depends on platform capabilities. If all sessions of a shared role must be blocked, evaluate operational impact and coordinate per predefined incident procedures.

### 13.3. Design Lesson

Short-lived credentials limit the usage window, yet do not replace log and artifact controls. Narrow role permissions shrink blast radius; traceability establishes what occurred.

Never increase session duration or switch to long-lived credentials merely to avoid refresh errors before understanding the root cause.

## 14. Workflow Test Matrix

Testing must cover both session creation and session usage.

| Scenario | Expected Result |
| --- | --- |
| Valid user, active grant, matching role and resource | Session created under right conditions |
| No grant yet calling issuance via broker | Denied at grant check |
| User directly calling path meant only for broker | Denied |
| Changing role ARN to another role | Denied per catalog and permissions |
| Using staging grant to request production access | Denied by environment and account |
| Grant expired prior to issuance | No new session issued |
| Requesting duration exceeding allowed limit | Denied or capped per published contract |
| Spoofing requester in payload | Does not override authenticated identity |
| Session name contains valid ticket ID, ticket unapproved | Session name not treated as approval |
| Session reads exact approved object | Allowed and evidenced per log config |
| Session reads out-of-scope object | Denied |
| Session tries modifying policy, trust, or audit | Denied if outside task |
| Session tries assuming unauthorized role | Denied |
| User ends session in UI | System accurately reports credential validity or invalidation state |
| Performing revocation | Both new issuance and old session permissions checked |
| Refresh after grant closes | Does not keep issuing outside policy |
| Resource logs not properly enabled | Missing evidence detected before workflow passes |
| Session created a job before being blocked | Job handled per separate contract |

For third-party access using external ID, add missing, wrong, and valid external ID cases per designed trust. For workloads, add tests for invalid code sources, run IDs, and environments.

Reconcile every `AccessDenied` request with logs and actual conditions. Do not record every `AccessDenied` error as proof that the exact tested control succeeded.

## 15. Practice Exercise: Task-Based Production Report Reading

### 15.1. Context

The Billing team needs on-call engineers to read reports from a specific processing run to investigate discrepancies. Previously, all engineers could enter a role reading the entire report store, with no clear link between access and tickets.

New requirements:

- Only eligible members of the team may request access.
- Only read reports tied to the task.
- No modifying data or policies.
- Access used within approved timeframe.
- No session-issuance paths bypassing conditions.
- Evidence from request to action.
- Runbook when credentials leak.

### 15.2. Design Deliverables

1. Diagram of source principal, session issuance point, and target role.
2. Inventory of owners, trusts, and effective permissions.
3. Grant schema with resources and duration.
4. Mapping from grant to cloud controls.
5. How operational roles are separated from administrative roles.
6. Protection of credentials and caches.
7. Logging and reconciliation plan.
8. Negative test matrix.
9. Revocation procedure and blast radius.

### 15.3. Mandatory Questions to Answer

- If the PAM portal is down, do users still have a direct assume path?
- If the target role reads more broadly than the grant, where does the real constraint reside?
- Who can change the role's trust and policies?
- Can the broker arbitrarily select any account or role?
- Can one approved grant be reused to issue multiple sessions?
- When is refresh allowed?
- What can an old session still do after the grant closes?
- If the whole role must be revoked, who is impacted?
- Which log source proves an object was read?

There is no single architectural answer. The exercise passes when permission boundaries are described, enforced, and verifiable via out-of-scope test cases.

## 16. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| A role named `readonly` is definitely read-only | Inspect effective permissions and all indirect impact paths |
| Creating a session means resource access is granted | Each resource request still must be permitted |
| Short session equals least privilege | Duration and scope are two separate dimensions |
| Ticket ID in session name proves approval | Must check trusted records and enforcement bindings |
| MFA in one place secures all session flows | Understand and verify proof at the exact authentication path |
| Client-set source identity always reflects the real human | Protect how the value is set and mapped |
| External ID is a secret replacing credentials | It serves as a context condition, not authentication |
| Closing browser equals revoking credentials | Credentials or other processes may persist |
| Blocking new assumes blocks all old sessions | Two states must be verified separately |
| Rotating source key resolves all target sessions | Remediate issued credentials and active permissions |
| Revoking a session automatically undoes all actions | Created effects must be investigated and handled separately |

## 17. Metrics for Sustaining Control

Useful metrics include:

- Percentage of privileged roles with clear owner and purpose.
- Count of assume-role paths outside approved flows.
- Count of principals still able to assume broad roles permanently.
- Percentage of sessions linked to grants and resource actions.
- Percentage of closed grants still able to re-issue outside policy.
- Time from revocation decision until old-access test is blocked.
- Count of roles able to alter their own limiting mechanisms.
- Percentage of workloads using separate identities instead of human credentials.
- Count of credentials detected in logs, artifacts, or source code.
- Count of exceptions and role chaining lacking owner review.

Each metric must state account, role, and activity scope. Never use total STS event count as a proxy for control strength without knowing what sessions did after issuance.

## 18. Self-Check Questions

**Is assume-role sharing the password of an admin account?**

No. It creates a session context with temporary credentials. However, session credentials must still be protected as secrets.

**Why check both trust and operational permissions?**

Trust determines entry into the role; operational permissions determine actions on resources. The two decisions answer different questions.

**Why does a narrow earlier-hop session not guarantee a narrow later hop?**

Each target role has its own permissions and conditions. Enforce needed boundaries at the point creating permissions and causing impact.

**Can a trusted broker accept any role ARN from a user?**

It should not. The broker must verify the requester is allowed that exact target per grants and a managed catalog.

**Why can short-lived credentials still create standing access?**

If the source can continuously obtain new sessions using broad standing permissions, privileged access capability persists.

**Is assume-role evidence enough to audit which data was read?**

Not enough. You must correlate to resource-level activity with appropriately covered log configurations.

**When a user finishes a task, what status should be reported?**

Accurately report whether further issuance stopped, whether existing credentials retain access or are blocked, and how far reconciliation progressed.

An assume-role workflow achieves Cloud PAM goals when it controls session creation paths, permissions used in-session, and lifecycle after task completion. Temporary sessions are one component of that mechanism; permission scope, grant binding, monitoring, and revocation capability determine operational effectiveness.
