# Automated provisioning — Automated identity and access provisioning

## 1. What problem does automated provisioning solve?

A new employee needs accounts in the directory, learning platform, and collaboration system. If each team creates accounts manually, users may wait, receive wrong roles, or retain permissions that no longer fit after changing duties.

**Automated provisioning** is the use of rules, source data, and technical integrations to automatically create or update accounts, attributes, and access relationships in target systems.

A simple flow:

```text
HR source confirms newcomer meets eligibility
    -> identify required applications
    -> create or correlate target accounts
    -> update managed attributes
    -> grant authorized memberships and permissions
    -> verify outcomes
```

Automation is not just firing a user-creation request. It must preserve the right identity, right scope, right timing, and right grant basis.

For example, Linh starts as an instructor in tenant A. The system may automatically grant teaching-app access based on job role. Platform administration or payment approval rights must not appear simply because the same process created an account.

## 2. Distinguishing provisioning from related processes

| Process | Primary question |
| --- | --- |
| Identity creation | Which identity record needs to be created? |
| Provisioning | Which targets need which accounts, attributes, and permissions? |
| Authentication | Does the calling person or workload hold valid proof? |
| SSO | Which system do applications accept authentication results from? |
| Authorization | Which actions may the subject perform on which resources? |
| Deprovisioning | Which accounts or permissions need to be terminated? |
| Reconciliation | Does actual state still match authorized state? |

A user signing in via SSO successfully does not guarantee they have an account or membership in the application. Conversely, a provisioned account does not mean every request from that user is permitted.

### 2.1. Pre-provisioning vs. creation on first login

Accounts can be provisioned ahead of the usage date based on sources and policies. Some applications create profiles upon first sign-in, commonly called JIT provisioning.

JIT does not solve updating accounts that never log in again, revoking old access, or synchronizing groups. Neither should it grant all permissions by default simply because an issuer authenticated the user.

When a system supports both approaches, correlation rules must align so provisioning and first sign-in do not create two accounts for the same subject.

### 2.2. Automated execution differs from automated approval

A permission can be approved by an authorized person and then provisioned automatically. Not every access decision must be made by a fully automated rule.

For low-risk access, policy may allow job-group-based granting. For privileges, separate requests, approvals, separation of duties, and expirations may be required.

Automated systems must preserve grant bases rather than erasing access governance steps.

## 3. Components of a provisioning flow

```mermaid
flowchart TD
    A["Authoritative source"] --> B["Receive events or sync"]
    B --> C["Link right subject and tenant"]
    C --> D["Evaluate conditions and policies"]
    D --> E["Compute desired state"]
    E --> F["Plan changes"]
    F --> G["Connector to target application"]
    G --> H["Read back actual state"]
    H --> I{"Converged?"}
    I -- Yes --> J["Record completion evidence"]
    I -- No --> K["Retry, reconcile, or handle exception"]
    K --> E
```

Components can reside in one product or multiple services. Clear responsibilities and trust boundaries are what matter.

| Component | Responsibility |
| --- | --- |
| Identity source | Supplies attributes and events within authoritative scope |
| Correlator / linker | Matches source keys to internal subjects and target accounts |
| Policy engine | Determines conditions, apps, roles, and required approvals |
| Planner | Compares desired state against actual state |
| Connector | Calls target interfaces using scoped credentials |
| Job state store | Maintains progress, versions, and outcomes for safe resumption |
| Reconciliation | Detects drift or dropped tasks |
| Audit and monitoring | Explains granted access and detects operational errors |

One product example is Microsoft Entra provisioning, where connections, attribute mappings, and object scoping manage target accounts. Exact organization depends on apps and connectors, and not all targets share identical features. See [Microsoft — How application provisioning works](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/how-provisioning-works).

## 4. Starting from sources and eligibility conditions

### 4.1. Authoritative sources per attribute

In a hypothetical enterprise:

```text
HR:
    employment status, work unit, start date

Directory:
    policy-managed groups

Entitlement governance system:
    entitlement requests and approvals

Target application:
    account ID, status, and actual enforcement capabilities
```

Not every piece of HR data is an access decision. Department may be an input, while application roles require approved mappings.

A signed event or one arriving over an authenticated connection still requires proper source scope. Do not allow tenant A's connector to assert tenant B admin rights merely because the request is technically valid.

### 4.2. Checking conditions before creation or activation

An illustrative policy:

```text
User belongs to managed population
AND work relationship is active
AND start time has been reached
AND assigned to application
AND mandatory approvals are complete
```

There is no fixed condition set for all organizations. Contractors may have end dates; external users may need invitations; workloads may need separate owners and purposes.

Do not equate "event received" with "activate immediately." A change with a future effective time must be executed at the right moment.

### 4.3. Missing data must not produce broad permissions

If a department or grant basis cannot be determined, do not fall back to an administrative role as a default to avoid errors.

Distinguish invalid data, not-yet-available data, and unavailable sources. Those states require retries or business handling, never implicitly becoming permission to grant.

## 5. Correlating identity before mutating targets

Quickly automating a wrong correlation can update or grant access to the wrong person across many applications.

Maintain clearly scoped keys:

```text
(sourceConnectionId, sourceRecordId)
    -> internalSubjectId

(targetConnectionId, internalSubjectId)
    -> targetAccountId
```

If products isolate subjects per tenant or support multiple work relationships, keys must reflect that model as well. An ID `781` from two different systems is not automatically the same person.

### 5.1. Do not use email as an arbitrary merge rule

Emails can change, be shared, or be recycled. If a connector finds an account with a matching email, apply designed correlation rules and handle ambiguous cases.

Do not pick the first match when multiple accounts fit. Do not transfer an old account's data or permissions to a new subject just to finish a task.

### 5.2. Store IDs returned by the target application

Login names used for display or sign-in can change. Connectors should store the resource identifier issued by the target and stay within that connection's namespace.

In SCIM, `id` issued by the service provider is the stable resource identifier; `externalId` is supplied by the provisioning client and scoped to the provisioning domain. Do not assume providers enforce uniqueness for every `externalId`. See [RFC 7643, section 3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

### 5.3. Handling returning workers and address reuse

A returning employee may need linking to an old profile or a new relationship created per policy. This does not mean automatically restoring every prior role, authenticator, or recovery method.

Rehire flows must evaluate personnel keys, account lifecycles, and current grant bases. A matching email or name is insufficient to restore privileges.

## 6. Computing desired state before calling connectors

Instead of firing isolated "add role" commands per event, compute desired state from current data and policy:

```json
{
  "subjectId": "usr-1042",
  "tenantId": "tenant-a",
  "targetConnectionId": "teaching-app-a",
  "desiredRevision": 18,
  "accountRequired": true,
  "accountEnabled": true,
  "managedAttributes": {
    "displayName": "Linh Nguyen"
  },
  "managedEntitlements": [
    "course-editor"
  ],
  "policyVersion": "teaching-access-6",
  "grantBasis": "APPROVED_JOB_FUNCTION"
}
```

This is an illustrative internal model, not a standard SCIM payload.

The planner reads target state and determines needed changes. If the target is already right, no need to repeat all writes.

### 6.1. Manage only what falls within the process's scope

Suppose:

```text
Desired permissions managed by process:
    course-editor

Existing permissions:
    finance-reader
    approved-audit-exception

Permission set assigned to this process:
    finance-reader
    course-editor
```

The plan can add `course-editor` and remove `finance-reader`. Exception permissions with a separate basis should not be deleted solely because they sit outside this process's list.

Managed deltas can be expressed via sets:

```text
To add = desired - actual

To remove within managed scope =
    (actual ∩ managedScope) - desired
```

This formula assumes `desired` was already verified to sit within authorized scope. Out-of-scope permissions lacking a basis still need detection and resolution via access-control workflows; never assume them valid simply because the connector does not own them.

### 6.2. Duty transfers must evaluate old permissions too

When an employee switches departments, adding only new permissions causes privilege accumulation.

Policies must specify which permissions lose their basis, which stay during handover, and which need re-approval. Handover duration must be an explicit expirable condition.

Removal-versus-addition order must reflect business risk. There is no universal rule to always add before removing; overlap windows can violate separation of duties.

## 7. SCIM as a common provisioning interface

SCIM provides schemas and a protocol to manage identity resources like User or Group. Connectors still require authentication, scoped authorization, and verification of actual target capabilities.

Creating resources uses POST; modifications can use PUT or PATCH per contract and server capability. Distinguish full resource replacement from partial updates. See [RFC 7644](https://www.rfc-editor.org/rfc/rfc7644.html).

### 7.1. User creation example

Abbreviated request, assuming HTTPS and configured connector auth:

```http
POST /scim/v2/Users HTTP/1.1
Host: teaching.example.com
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "externalId": "hr-employee-781",
  "userName": "linh@example.com",
  "name": {
    "givenName": "Linh",
    "familyName": "Nguyen"
  },
  "active": true
}
```

Using an email as `userName` in the example does not turn email into an immutable correlation key. Clients do not assign `id` for new resources in place of the server.

After a successful creation response, the connector saves the target ID and reads back necessary fields. If the API requires custom fields or extensions, mappings must follow target schema and contracts.

In SCIM, `active` is an administrative status whose specific semantics are set by the service provider. Do not assume changing this flag finishes handling all sessions or tokens. See [RFC 7643](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1).

### 7.2. Group membership addition example

Assume target User ID is `target-user-2047` and authorized group ID is `group-course-editors`:

```http
PATCH /scim/v2/Groups/group-course-editors HTTP/1.1
Host: teaching.example.com
Content-Type: application/scim+json
If-Match: "group-version-12"

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        {
          "value": "target-user-2047"
        }
      ]
    }
  ]
}
```

The example assumes the server supports versioning, and `If-Match` holds the entity tag received from the target. Conditional version usage is described in [RFC 7644, section 3.14](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.14).

If the version no longer matches, read back and recompute changes; never drop the precondition just to overwrite the member list.

### 7.3. Protocols do not replace access policy

Target groups must be mapped to the right tenant and permissions. Identical group names across two connections do not imply the same group.

Creating a User successfully also does not prove the account has the right license, memberships, or access conditions. Required steps must be tracked separately and verified per application contract.

## 8. Tracking resumable job state

A task may span multiple apps and steps. Persist progress durably rather than keeping it only in process memory.

Example states:

```text
PENDING
    -> PLANNED
    -> APPLYING
    -> VERIFYING
    -> CONVERGED

May transition to:
    RETRYABLE_ERROR
    REVIEW_REQUIRED
    SUPERSEDED
```

State names are design choices. `CONVERGED` in the example means target state was observed matching the task's desired revision, not that every future login is guaranteed to succeed.

An illustrative journal:

```text
jobId
sourceConnectionId
sourceEventId
subjectId
tenantId
targetConnectionId
desiredRevision
policyVersion
steps and per-step outcomes
targetAccountId once available
lastObservedState
retryCount
lastErrorCode
nextAttemptAt
```

Do not store connector secrets or full tokens in journals and logs.

### 8.1. Persisting intent does not mean the target is updated

A message placed in a queue indicates only that work exists to process. A dispatched request indicates only that the caller sent it.

Distinguish:

```text
Event received
Job durably persisted
Change dispatched
Target reported acceptance or success
Required outcome observed
Access effectiveness verified where required
```

These milestones must not be collapsed into a single "done" flag.

### 8.2. Per-application completion

If application A is right while B fails, overall job state must reflect each target's status. Do not mark everything succeeded or unconditionally re-run all steps on A.

When new source changes arrive, old jobs may become obsolete. Mark them superseded or recompute against current state instead of continuing to grant stale access.

## 9. Idempotency and safe retries

A timeout after a User-creation POST can happen when the server created the user but the response was lost. Immediately resending the same POST may create duplicates or return conflicts.

HTTP distinguishes idempotent methods by intended effect when repeating requests; not all write operations share that property. See [RFC 9110, section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

### 9.1. Idempotency is needed across layers

| Layer | Issue to address |
| --- | --- |
| Event intake | Same event re-delivered |
| Job planning | Two runs generate identical intent |
| Task execution | Two workers mutate the same subject and target |
| Target API call | Response lost after operation took effect |
| Result recording | Target succeeded, but journal failed to record |
| Post-provisioning event emission | Consumers receive duplicates or out-of-order messages |

Deduplicating by `sourceEventId` does not fix a lost POST response. Conversely, a target API with idempotency keys does not fix mapping the wrong person.

### 9.2. Resuming after an unknown outcome

A flow can:

```text
1. Check journal and existing bindings.
2. If target ID is known, read that resource.
3. If unknown and prior create had unknown outcome,
   correlate using agreed keys.
4. Accept binding only when result is unique with sufficient evidence.
5. If ambiguous, halt creation for separate resolution.
6. Recompute remaining missing changes.
```

A pre-create search request alone does not prevent two concurrent tasks from creating simultaneously. Work coordination, unique constraints, or target mechanisms are needed.

If a target supports idempotency keys under its own contract, connectors can leverage them. Do not assume a custom header name is a standard built-in guarantee on every SCIM API.

### 9.3. Error classification

| Situation | Handling direction |
| --- | --- |
| Network or transient service error | Bounded retry and read back when outcome is unclear |
| Rate limited | Follow target guidance, backoff, and spread load |
| Expired credential | Restore connection per procedure; do not switch to a superuser account |
| Insufficient permissions | Check connector scope; do not retry infinitely |
| Invalid schema or values | Fix mapping or source; do not resend same bad data |
| Account correlation conflict | Check identity and bindings |
| Version conflict | Read back and re-plan against new state |
| Source data no longer eligible | Stop old task and recompute desired state |

Retries need appropriate backoff, jitter, and caps. After thresholds, route to an action queue or alert an accountable owner; moving to a dead-letter queue does not mean the job finished.

## 10. Event ordering and concurrent updates

One account receives two changes:

```text
revision 18: transfer to instructor
revision 19: work relationship ended
```

If revision 18 executes late after revision 19, it could unintendedly create or re-activate the account.

Check current revisions and conditions before impactful changes, maintain coordination for the same subject–target pair, and handle target versioning where available.

Versions can be ordered via greater/less-than only if the source commits to those semantics. Never compare revisions from two different systems as one counter.

### 10.1. Leases do not automatically prevent all stale operations

A stalled worker may resume running after its lease expires and another worker took over. If the target lacks mechanisms to block stale requests, locks in the orchestrator may not suffice.

Assess version checks, fencing tokens, or target readback-and-remediation options. Never claim exactly-once execution solely because queues usually deliver a message to one worker.

### 10.2. Source checkpoints require durable data

Event receipt can be acknowledged after durably persisting work, without necessarily waiting for all target apps within the same request.

However, do not advance checkpoints past unpersisted data, lest a restart lose pending changes.

For paginated syncs, ensure a snapshot is complete before inferring that "missing record" means delete or revoke.

## 11. Java example: planning permissions within the right scope

This Java 17+ example computes deltas without calling APIs or granting real access.

Input `desired` must reflect an approved policy outcome, `actual` is target state read within the right scope, and `managedScope` is the set of entitlements the process is permitted to manage.

```java
import java.util.HashSet;
import java.util.Set;

public final class ProvisioningPlanExample {

    record Changes(Set<String> toAdd, Set<String> toRemove) {
        Changes {
            toAdd = Set.copyOf(toAdd);
            toRemove = Set.copyOf(toRemove);
        }
    }

    static Changes plan(
            Set<String> desired,
            Set<String> actual,
            Set<String> managedScope) {

        desired = Set.copyOf(desired);
        actual = Set.copyOf(actual);
        managedScope = Set.copyOf(managedScope);

        if (!managedScope.containsAll(desired)) {
            throw new IllegalArgumentException(
                    "DESIRED_OUTSIDE_MANAGED_SCOPE");
        }

        var toAdd = new HashSet<>(desired);
        toAdd.removeAll(actual);

        var toRemove = new HashSet<>(actual);
        toRemove.retainAll(managedScope);
        toRemove.removeAll(desired);

        return new Changes(toAdd, toRemove);
    }

    public static void main(String[] args) {
        var changes = plan(
                Set.of("course-editor"),
                Set.of("finance-reader", "approved-audit-exception"),
                Set.of("finance-reader", "course-editor"));

        System.out.println(changes.toAdd());
        System.out.println(changes.toRemove());
        System.out.println(
                changes.toRemove().contains("approved-audit-exception"));
    }
}
```

Expected output:

```text
[course-editor]
[finance-reader]
false
```

The example shows the plan does not delete permissions outside managed scope. It does not prove the exception permission is currently valid; a separate process must still track the basis and duration of that exception.

### 11.1. A planner is not an authorization engine

Permission names in the example are internal strings already mapped to the right tenant and target. In real systems, the same role name across two applications or tenants can represent two different permissions.

The plan also does not yet check employment status, approvals, separation of duties, or time validity. Those conditions must be evaluated before producing desired state and re-checked when needed.

After execution, read back target state. A mathematically accurate `toAdd` set does not prove the connector added it successfully.

## 12. Handling partial success

Suppose a task requires:

```text
A. Create directory account
B. Create learning app account
C. Add instructor group
D. Assign license if policy requires
```

A, B, and C succeed; D fails. The system must know real status and what access the user currently holds.

Do not mark the entire task successful just because accounts exist. Nor should you automatically delete everything when D fails if doing so causes data loss or out-of-scope impact.

### 12.1. Deciding to proceed or compensate

You may choose to resume from the missing step, hold the account in an ineligible state, or execute designed compensating actions.

Compensating actions do not mean unconditionally restoring all old permissions. If policy changed mid-flight, restoring could grant permissions lacking a basis.

A plan should clarify:

| Question | Example of what to define |
| --- | --- |
| Which steps took effect? | Account and group present |
| Is that interim state allowed to persist temporarily? | No access to sensitive functions yet |
| Can the missing part be retried? | Per current bindings and revision |
| If stopping, what needs removal? | Only parts created by this task within scope |
| Who handles exceptions? | App owner or assigned admin group |
| What evidence closes the task? | State readback and required preconditions |

### 12.2. Do not assume transactions span all applications

Independent targets rarely share one database transaction. Writing a journal successfully does not commit all remote APIs together.

Design intermediate states, resumption mechanics, and blast-radius limits instead of pretending a universal "system-wide rollback" always works.

## 13. Reconciliation: keeping state accurate after initial provisioning

Accounts may be edited directly in apps, events may be dropped, or connectors may have failed. Thus, event processing alone is insufficient.

Reconciliation compares authorized state with observed state to surface drift:

```text
Needed account is missing
Unneeded account remains active
Managed attribute modified out-of-band
Membership not yet granted or not yet removed
Binding points to non-existent object
Permission lacking basis retained
```

### 13.1. Detection does not mean auto-fixing everything

For connector-managed fields, auto-remediation toward desired state may be permitted. For sensitive changes or ambiguous relationships, review may be required.

Maintain sources and ownership for fields or grants. If a valid exception is granted without entering the desired model, reconciliation may repeatedly remove it while support keeps re-adding it.

That is a governance contract issue and should not be solved by turning off all reconciliation.

### 13.2. Reconciliation must not turn source outages into mass revocation

If a source returns an empty list due to an error, do not immediately infer every account lost eligibility.

Verify sync session completeness, scope, pagination results, and appropriate safeguards. High-impact changes may need holding for review per designed policy.

This does not mean ignoring valid revocation events. Distinguish authoritative source information from unreliable read results.

## 14. Securing the automated provisioning system

### 14.1. Connector credentials are privileges to govern

Connectors can create accounts and grant permissions for many people. Their credentials must be scoped by environment, tenant, target, and function.

Do not use an administrator's personal account as a static credential across connections. Use managed workload identities, secret protection, and appropriate rotation workflows.

Do not log tokens or secrets in event payloads, error logs, or provisioning reports.

### 14.2. Mappings and rules are also grant paths

Someone allowed to edit mapping expressions can turn an ordinary attribute into a privileged role. Someone allowed to alter source groups can expand provisioning scope to many subjects.

Control who can modify connectors, scopes, mappings, approval criteria, and managed entitlement sets. Changes must be logged and tested commensurate with impact.

### 14.3. Minimize transmitted personal data

Target applications should receive only attributes needed for defined functions. Do not push full HR dossiers merely because the source holds them.

If a target needs only name and subject ID, do not automatically send birthdates, home addresses, or other sensitive data.

Exports for investigations or migrations also need dedicated read permissions, storage locations, and retention periods.

### 14.4. Provisioning does not itself establish authentication assurance

Creating a User and adding groups does not enroll MFA, prove email verification, or guarantee SSO is properly configured.

Distinguish activation conditions, login methods, and access rights. Where authenticator registration is required, it must follow corresponding trusted workflows.

## 15. Verifying outcomes and recording evidence

A useful verification hierarchy can be split as:

| Level | What is checked |
| --- | --- |
| Dispatch success | Request was sent |
| API response | Target reported status per protocol |
| Resource state | Actual account, attributes, and groups match |
| Business effectiveness | Subject can use needed functions and lacks unintended permissions |
| Temporal effectiveness | Change arrives at the right time within chosen latency bounds |

Not every task needs automated user impersonation to test. Select appropriate evidence and testing methods, avoiding collecting user credentials for ad-hoc testing.

Example outcome record:

```json
{
  "subjectId": "usr-1042",
  "tenantId": "tenant-a",
  "targetConnectionId": "teaching-app-a",
  "targetAccountId": "target-user-2047",
  "desiredRevision": 18,
  "policyVersion": "teaching-access-6",
  "accountObserved": true,
  "managedAttributesMatched": true,
  "managedEntitlementsMatched": true,
  "jobState": "CONVERGED",
  "correlationId": "provisioning-job-58"
}
```

This is evidence for the checked scope and revision. If the source advances to revision 19, the old result does not prove the target remains accurate.

### 15.1. Tracking metrics tied to experience and risk

| Metric | Meaning |
| --- | --- |
| Time to converge | From effective change timestamp until target reaches required state |
| Pending job age | Are requests stuck or unowned? |
| Errors by connector and step | Distinguishes creation, mapping, group, and verification errors |
| Unknown outcomes | Cases needing readback after lost responses |
| Duplicate accounts or bindings | Signs of faulty correlation or orchestration |
| Drift via reconciliation | Actual state mismatches grant basis |
| Excess permissions in managed scope | Old permissions unremoved on duty changes |
| Blast radius of mapping changes | Number of subjects and targets potentially affected |

A high request-success rate can still mask a small group of critical tasks stuck for days. Look at timing, scope, and sensitivity together.

## 16. Provisioning flow test matrix

| Scenario | Outcome to verify |
| --- | --- |
| Eligible newcomer | Creates or correlates right account, right least-privilege access |
| Before start date | Not activated early outside policy |
| Missing mandatory approval | No privilege granted merely because User was created |
| Email changes | Binding remains attached to the right subject |
| Multiple matching accounts | Not picked randomly or auto-merged |
| Concurrent creation for same subject–target | No conflicting dual bindings formed |
| POST succeeds, response lost | No duplicate created on retry |
| Event re-delivered | No extra permissions or unintended side effects |
| Stale grant event arrives post-termination | Does not reactivate under old revision |
| Target version conflict | Reads back and re-plans; no blind overwrite |
| One app succeeds, another fails | Accurate per-target progress and resumable |
| User transfers duties | Old in-scope permissions removed per policy |
| Valid exception from another source | Not arbitrarily deleted; lifecycle still monitored |
| Connector rate-limited | Regulated retries; no infinite load amplification |
| Expired credential or insufficient permissions | Reports true cause; does not fall back to superuser |
| Source returns incomplete snapshot | No mass revocation from unsubstantiated read |
| Returning worker | Does not auto-restore all old privileges or authenticators |
| Reconciliation detects drift | Remediates or routes to review within proper scope |

Unit testing the delta calculator is insufficient to validate connector behavior. Test API contracts, job orchestration, and real behavior in appropriate environments.

For permission changes, test both allowed and disallowed cases. Seeing a user enter an app does not prove they lack an unrequested capability.

## 17. Rolling out observable scopes incrementally

One way to bring automation into operation:

1. Catalog sources, targets, correlation keys, and ownership.
2. Specify conditions for granting, updating, and ceasing grants.
3. Define managed fields, entitlements, and connector permissions.
4. Run plan calculation or reconciliation in dry-run mode without side effects.
5. Inspect duplicates, gaps, and conflicts.
6. Apply to a clearly scoped set of subjects or applications.
7. Monitor outcomes, drift, and actionable errors.
8. Expand after validating workflows and recovery paths.

Observation mode produces evidence about plans; it does not prove target state changed. Conversely, succeeding once does not prove lifecycle integrity months later.

If a connector must be stopped, know what has already been granted and what is pending. Halting a process does not automatically revoke permissions it previously created.

## 18. Principles to apply

Automated provisioning turns authorized identity and access decisions into actual state in target applications.

A solid design keeps subject links stable, computes desired state from sources and policies, touches only managed scope, and recovers from errors without creating duplicates or reviving stale permissions.

Outcomes must be observed and reconciled over time. Being able to explain why an account holds a permission, whether it has taken effect, and when it must change is what lets automation serve least privilege in IAM.
