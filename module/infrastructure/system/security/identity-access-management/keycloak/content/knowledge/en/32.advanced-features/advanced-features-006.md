# Event-Driven and Scheduled Workflows with Controlled Permission Scope

Keycloak Workflows help automate identity lifecycle administration tasks: granting permissions when someone is onboarded, reminding inactive accounts, or processing accounts approved for offboarding. When a business condition translates into a `grant-role`, `join-group`, or `disable-user` step, the workflow also becomes a security policy enforcement component.

In the **Advanced Features** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK` module, this lesson focuses on selecting events, scheduling, identifying targets, and bounding automation privileges. The designs apply to systems using OIDC, SAML, identity provider brokering, and various types of applications.

## 1. Learning Outcomes and Version Scope

After this lesson, you will be able to:

- Distinguish triggering events, resource scan schedules, and step wait durations.
- Write workflows with clear conditions, avoiding impacting the wrong users or tenants.
- Identify who can modify definitions, who can influence conditions, and who receives the impact.
- Design for retries, state changes while waiting, and recovery when a step fails.
- Evaluate permission revocation outcomes in both Keycloak and token-consuming applications.

You need to understand realms, users, roles, groups, user attributes, and realm administration permissions. Your lab should include a dedicated realm, several test accounts, and a test email receiver if using notification steps.

The examples below use hyphenated event and function names per Keycloak 26.8.1 documentation, such as `user-authenticated` and `has-user-attribute`. Always verify against the exact documentation for your deployed version before importing YAML. As of the reference date 2026-11-30, the features page lists `workflows:v1` as supported and enabled by default; older releases may have different statuses. See the [official feature list](https://www.keycloak.org/server/features).

## 2. Where Do Workflows Fit in an IAM Architecture?

A workflow describes the relationship among **signals**, **eligible targets**, and **sequences of actions**. For example: when a user is added to an approved group for partner Acme, grant the portal-reader role to that same user.

```mermaid
flowchart LR
    A[Realm event] --> C[Select resources and evaluate conditions]
    B[Periodic scan schedule] --> C
    C -->|Eligible| D[Create execution]
    D --> E[Administrative step]
    E --> F[Wait if after is set]
    F --> G[Next step]
    G --> H[Complete or require error handling]
```

Distinguish three decision layers in a system:

| Decision layer | Question to answer | Example |
|---|---|---|
| Authentication flow | How must the user prove their identity? | Require password and MFA on login |
| Administrative workflow | Following a signal, how should identity state change? | Grant role when onboarding is approved |
| Application authorization check | Is the current request allowed to access this resource? | Allow reading records belonging to the right tenant |

Workflows run asynchronously; a login result or source admin operation is not proof that the entire chain has completed. Therefore, if an application requires a permission before exposing functionality, the application must verify the actual permission. Do not take event emission as proof that the permission has been granted. The engine mechanism is described in the [Server Administration Guide](https://www.keycloak.org/docs/26.8.1/server_admin/#_workflows).

An operationally manageable design keeps each workflow focused on one small task: receive an onboarding signal, grant a predefined permission set, and finish. Processes involving multi-level approvals, financial processing, multi-system updates, and compensating transactions usually need an external business orchestrator. Keycloak remains the identity source and the enforcement point for approved IAM changes.

## 3. Three Timing Concepts Often Confused

| Component | Meaning in design | What to avoid |
|---|---|---|
| `on` | Reacts when a matching event occurs | Assuming past events will be replayed automatically |
| `schedule.after` | Interval between scans of eligible targets | Interpreting it as a cron expression or fixed time of day |
| `steps[].after` | Wait after the previous step; for the first step, wait after the execution is triggered | Measuring all delays from the same initial timestamp |

For example, a reminder step after `90d` followed by a disable step after `7d` yields an expected mark around day 97 if there are no restarts and the previous step completes on time. That is the sum of two sequential wait periods, not disabling on day 7.

`after` is the time when a step becomes eligible to run. Observed latency also depends on the due-step check interval, queues, system load, and prior errors. The 26.8.1 documentation notes that the due-step check task runs every 12 hours by default. Consequently, setting `after: 1h` is not enough to guarantee a permission vanishes in exactly one hour. Check and configure background tasks for your version, then measure empirically.

For sensitive permissions with strict expiration limits, also design expiration checks at the access decision point. A role-cleanup workflow is part of the process, while access time limits must be proven across the entire request path.

If a definition includes both `on` and `schedule`, understand them as two independent paths that can trigger the workflow. Do not combine them to mean "event A must happen first and then time B" without corresponding business state and conditions.

## 4. Reading a Definition in a Safe Order

Before looking at YAML, write down four sentences:

1. **Target:** Which users, in which realm, belonging to which tenant?
2. **Source of truth:** Who is allowed to emit the signal or modify condition data?
3. **Impact:** Exactly which permissions are granted or revoked?
4. **Exit:** What marks completion, cancellation, or need for intervention?

Then map them to configuration fields:

| Field | How to use during design |
|---|---|
| `name` | Clear business and scope name, easy to find during incidents |
| `on` | Event to capture, optionally narrowed with parameters |
| `if` | Condition selecting resource state |
| `schedule` | Scan interval and per-batch resource limit |
| `steps` | Ordered sequence of execution steps |
| `with` | Parameters for a specific step |
| `concurrency` | How to handle a new signal while an execution of the same workflow for that resource is still running |
| `enabled` | Toggle for the workflow definition |

Do not assume an `if` expression acts as a continuous guard across days of waiting. When an action depends on current state, specify a re-verification mechanism or cancel pending executions. For instance, an account moved to an exempt category after a timer was created needs its existing execution handled too.

## 5. Event-Driven Example: Approved Partner Onboarding

Suppose realm `partners-lab` has:

- Group `/tenants/acme` defining the partner boundary.
- Group `/approvals/acme-portal` containing users approved for the portal.
- Realm role `acme-portal-reader`, granting only minimal business read access.
- A trusted administrator or onboarding service managing both groups.

The definition below grants the role only when a membership-added event occurs on the approval group and the user belongs to the corresponding tenant group:

```yaml
name: Acme - approved portal onboarding
enabled: false
on: user-group-membership-added(/approvals/acme-portal)
if: is-member-of(/tenants/acme)
steps:
  - uses: grant-role
    with:
      role: acme-portal-reader
```

`enabled: false` saves a draft for review before activation. This is not a dry-run mode: a disabled workflow gives no evidence that steps ran successfully.

This design demands a clear business ordering: place the user into the tenant scope first, then add them to the approval group. If the approval group is added before the tenant condition holds, do not expect the engine to replay the event automatically later. Onboarding must re-emit signals in a controlled way or include a reconciliation step for missed records.

Also audit membership management permissions. If a helpdesk can add anyone to `/approvals/acme-portal`, that helpdesk can indirectly grant `acme-portal-reader` through the workflow. Permissions on the approval group must therefore be treated with the same sensitivity as role-granting rights.

Do not use the same group as both a user-self-declared label and proof of approval. Also avoid having another workflow automatically add users to the approval group from self-service data, as that chain undermines the original approval step.

## 6. Scheduled Example: Processing Approved Offboarding Records

Suppose HR sends approved results through a trusted integration. The integration writes attribute `termination-state=approved` onto the user. The workflow is required to disable accounts belonging to Acme, then update the attribute to `processed` so future sweeps do not re-select completed records.

```yaml
name: Acme - approved offboarding sweep
enabled: false
schedule:
  after: 1h
  batch-size: 50
if: is-member-of(/tenants/acme) and has-user-attribute(termination-state=approved)
steps:
  - uses: disable-user
  - uses: set-user-attribute
    with:
      termination-state: processed
```

The values of one hour and 50 accounts are illustrative choices. In production, choose them based on record volume, load, and processing-time SLAs. Without an appropriate scoping condition, a scheduled workflow can have broad impact. Never drop `if` just to process faster.

Marking completion in the final step is deliberate: if disabling the user has not succeeded, the record is not yet marked processed. However, this marker does not replace audit history. It only represents current state for reconciliation workflows.

Several questions must be answered before using this pattern:

- Who is permitted to change `termination-state` from `processed` back to `approved` or delete it?
- Does a rehired individual receive a new lifecycle record or reuse the old account?
- If an account leaves `/tenants/acme` before the sweep runs, which process handles it?
- If a termination is rescinded after an execution was already created, who cancels that execution?
- Is the account stored in an external federation source, and is disabling compatible with that source's mode?

This workflow illustrates only a Keycloak account state change. Complete offboarding also requires handling sessions, tokens, application accounts, and permissions in independent systems. Never treat the `processed` marker as proof that all downstream systems have revoked access.

## 7. Timed Wait Example: Inactive Accounts

To manage infrequently used partner accounts, you can capture authentication events, schedule a reminder after 90 days, and disable after another 7 days. When the user authenticates again while an execution is still running, the cycle restarts:

```yaml
name: Acme - inactivity lifecycle
enabled: false
on: user-authenticated
if: is-member-of(/tenants/acme) and not has-user-attribute(lifecycle-exempt=true)
concurrency:
  restart-in-progress: true
steps:
  - uses: notify-user
    after: 90d
    with:
      subject: Partner account approaching inactivity timeout
      message: Please sign in again or contact an administrator to confirm continued access.
  - uses: disable-user
    after: 7d
```

The official practical example uses the same restart mechanism to reset the inactivity clock each time the user authenticates. See [Workflows in Practice: Automating Identity Lifecycle](https://www.keycloak.org/2026/11/workflows-part-1-automating-identity-lifecycle).

To apply this properly, define "activity" in business terms. Someone using an application daily may not perform a fresh Keycloak authentication every day; application sessions and token usage can sustain activity without emitting the signal you expect. Observe actual architectural events before picking a 90-day mark.

This pattern also does not cover existing users who never authenticate after the workflow is enabled. Those users need an execution initialization plan or a separate reconciliation mechanism against a reliable last-activity source. Never equate "no execution exists" with "inactive."

`restart-in-progress` fits resetting an inactivity timer, yet can unintentionally extend temporary permissions if applied to every event that re-grants a role. Before selecting concurrency behavior, sketch a timeline covering the initial signal, repeated signals, wait periods, and expected revocation time. Use `cancel-in-progress` only when a new signal genuinely means canceling the process, because cancellation does not undo already-completed steps.

## 8. Controlling Permissions at Four Boundaries

### 8.1. Permission to Edit Workflows

Anyone who can edit a definition can turn a notification step into granting a role or disabling accounts. Treat workflow definitions as security configuration subject to change management.

In Keycloak 26.8.1's Workflows endpoint source code, realm management permissions are checked as soon as the Workflows resource is accessed. Therefore, do not assume a delegated administrator managing a few users via Fine-Grained Admin Permissions can also edit workflows. Verify supported permissions on your exact version and test with a restricted account. Reference the [official endpoint source code](https://raw.githubusercontent.com/keycloak/keycloak/26.8.1/services/src/main/java/org/keycloak/workflow/admin/resource/WorkflowsResource.java).

Deployment workflows should separate definition authors, impact reviewers, and deployment identities. If your version requires broad admin privileges to manage workflows, confine that identity to a controlled deployment tool; never embed its credentials in user-facing web applications.

### 8.2. Permission to Write Condition Data

An untrusted attribute can become a backdoor for gaining privileges. A dangerous design example is using `has-user-attribute(tier=premium)` to grant privileged roles while users can edit `tier` themselves during registration or in the Account Console.

For attributes like `termination-state` and `lifecycle-exempt`, configure User Profile to restrict editing to administrators, check unmanaged attribute policies, and audit write paths across registration, profile updates, identity brokers, federation sources, and the Admin API. Hiding a field in the UI does not prove users cannot submit it in a request.

### 8.3. Resource and Tenant Scope

A group condition is a selection filter; it does not create administrative isolation across tenants by itself. Evaluate all of the following together:

| Component | Required evidence |
|---|---|
| Realm | Workflow and deployment identity target the right realm |
| Tenant | Write paths for membership or tenant attributes are controlled |
| Role | Role names and effects are predefined, never taken arbitrarily from input |
| Targets | User accounts, service accounts, and admin accounts are clearly classified |
| External integrations | Realm/user/tenant mappings are never accepted directly from self-asserted fields |

If strong tenant isolation is required, evaluate separate realms rather than relying entirely on conditions duplicated across multiple workflows. In a shared realm, one user may relate to multiple tenants; disabling the whole user affects all those relationships. When the goal is only revoking Acme access, design revocation of the corresponding membership or entitlement instead of disabling the entire identity.

### 8.4. Impact Scope After Revocation

Direct roles, group-inherited roles, and composite roles must be considered together. Removing one direct mapping may not remove effective permission if it still arrives via another path.

Likewise, a role disappearing from Keycloak data does not prove a previously issued access token is no longer accepted by APIs. A revocation plan must address token lifetimes, session management, how APIs verify tokens, and permission propagation latency. For offboarded accounts, test both new logins and access using tokens issued prior to revocation.

## 9. Designing for Retries and Mid-Flight Changes

Assume steps may be re-executed. Actions that write an explicit target state are usually easier to reconcile than actions that increment a counter or create a new record on each invocation.

For example, if an integration creates an external ticket, choose a business key such as `realm + resourceId + lifecycleCaseId + action`. The receiving system stores this key and returns the same result on retries. Do not use the workflow name alone as the key, since one person may go through multiple onboarding or offboarding cycles.

Important design scenarios:

| Scenario | Handling to define |
|---|---|
| Email fails before the disable step | Should notification be allowed to block a security action? |
| External side effect succeeds but result is not recorded | Is there an idempotency key and reconciliation path? |
| HR cancels offboarding while execution is waiting | Who cancels the execution and handles actions already taken? |
| Account changes tenant | Does the pending execution still target the right business object? |
| One workflow grants a role, another revokes it | Is there a final authority for permissions and a conflict resolution rule? |
| Server restarts | Can pending data, completed actions, and errors be reconciled? |

Place mandatory security steps before optional notification steps when business rules allow. If the order must be reversed, define a procedure for email outages. Do not assume an entire multi-system chain forms an atomic transaction when building recovery procedures.

## 10. Managing via Console and REST API

In the Admin Console, select the right realm and open **Workflows** to create and save YAML. Prepare required roles, groups, attributes, and email configuration before enabling related examples.

The REST API includes operations to manage definitions, activate or cancel for a resource, inspect workflows with scheduled steps, and migrate resources between steps. Use the [Admin REST API for the exact version](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_workflows) for schemas and limits of each operation.

The following read-only example uses POSIX-compatible shell syntax and an admin token obtained through an organization-approved process:

```bash
curl --fail-with-body \
  --header "Authorization: Bearer ${KC_ADMIN_TOKEN}" \
  --header 'Accept: application/json' \
  "${KC_BASE_URL}/admin/realms/partners-lab/workflows?first=0&max=50"
```

Never write tokens into workflow definitions or audit snapshots. For multi-page lists, iterate through pagination rather than assuming only 50 definitions exist.

When handling errors, distinguish a disabled workflow, a canceled execution, and compensated side effects. These are three different states. Disabling the definition can stop further processing, but it does not unsend an email or automatically undo a previously granted role.

Never delete and recreate a workflow with pending executions just to rename it or test configuration. Before changing a step sequence, inventory running executions, decide whether to wait for completion or migrate using version-supported mechanisms, and reconcile resource counts before and after. Step migrations require explicit design because choosing the wrong target step can skip a critical revocation step.

## 11. Verification in the Lab

The scenarios below are verification criteria for operators before rollout, not claims that the examples were executed on a specific server:

| Verification group | Scenario | Expected outcome |
|---|---|---|
| Matching condition | Add Acme user to approval group | Only the predefined role is granted |
| Wrong tenant | Add non-Acme user to the same approval group | Acme role is not granted |
| Unauthorized data write | User submits `lifecycle-exempt=true` via self-service path | Protected attribute cannot be modified |
| Wrong admin privilege | Restricted account calls workflow management API | Rejected per version's permissions |
| Repeated schedule | Record with `termination-state=processed` is scanned again | Does not trigger a new offboarding run from `approved` |
| Concurrency | User logs in again before reminder time | Inactivity cycle resets as designed |
| Latency | Step becomes due under high system load | Latency measured and compared against target |
| Revocation | Old token used after account is processed | Behavior matches published revocation policy |
| Recovery | Restart while steps are pending | No missed or unintended side effects |
| Business change | Offboarding canceled after execution created | Cancellation and recovery workflow produces reconcilable state |

In a lab, `90d` and `7d` can be shortened for observation while adjusting the runner interval per version documentation. After testing, double-check every duration before promoting configuration to production. Never let multi-second test values become a mass-disable policy.

For operations, track at least successful executions, repeated errors, overdue steps, and pending resource counts. Store evidence where retention policy is appropriate: which workflow, configuration version, realm, resource, action, and outcome. A list of current workflows does not replace execution history.

## 12. Self-Review Checklist Before Enabling a Workflow

A workflow has a clear, controlled scope when reviewers can answer these questions from the definition and accompanying procedures:

1. Why is this exact target selected, and which targets are guaranteed to be excluded?
2. Who can change conditions or emit signals that cause permissions to be granted?
3. Could side effects cross tenant boundaries or disable a shared identity?
4. If a step re-runs, do final permissions and state remain accurate?
5. While waiting, what happens if the user logs in again or business status changes?
6. Is there a way to confirm results in applications and recover from partial side effects?

Even a short definition needs complete answers to these points. Workflow quality lies in permissions arising for the right reason, affecting the right resources, and remaining explainable when state changes or systems fail.