# Temporary admin token

## 1. Where does a temporary admin privilege need to be temporary?

In Endpoint PAM, a **temporary admin token** is a design concept: issuing proof authorizing a subject to perform a privileged task on an endpoint within a defined scope and duration. It has no single universal format or enforcement mechanism across all operating systems and products.

A support engineer needs to update a monitoring agent on a user's machine. Granting standing administrative privileges opens permissions far broader than the task requires. A tighter design lets the engineer request updating a verified package, receive approval for that exact machine, and have a privileged broker on the machine perform the operation. The user continues working under their regular account.

However, a label saying "token valid for 10 minutes" does not prove administrative privilege exists for only 10 minutes. The token might only govern when an operation can start; an already-elevated process may keep running, spawn child processes, or create lasting changes.

Evaluating this mechanism requires answering four questions separately:

1. Until when is the grant proof accepted?
2. Until when can a new privileged action be created?
3. Until when can an already-running action continue?
4. Do changes already made persist afterward?

In a privileged access management module, the goal is not merely shortening grant durations. You must combine subject and endpoint inventory, least privilege, JIT/JEA, credential management, session or action monitoring, and evidence for auditing and incident response.

## 2. Learning objectives

After this lesson, learners can:

- Distinguish an authorization grant, authentication credentials, and an OS access token.
- Choose among executing one privileged operation, elevating one application, and granting broad administrative privileges for a short time.
- Design scope, device binding, anti-replay, and expiration for a temporary grant.
- Explain why token expiration or revocation does not automatically stop all resulting privileges.
- Identify evidence to retain to prove who did what, on which machine, with which privileges.

## 3. Distinguishing types of "tokens"

### 3.1. Grants issued by the PAM system

A grant is an authorization decision that can be represented as a server-side record, a random reference code, or a signed message. It is usually bound to requester, endpoint, operation, policy, and expiration.

A grant does not necessarily contain an administrative password. A broker can use its own service identity to perform the action without exposing credentials to the user.

A signature proves data came from a valid signer and was not altered after signing. A signature does not automatically prove the endpoint is still secure, the current user is truly the authorized recipient, or the grant has not been used previously.

### 3.2. OS access tokens or privilege contexts

On Windows, a process or thread's access token holds information used for access checks, such as identity and relevant privileges. This is the OS's privilege enforcement object, not the same object as a PAM-issued grant.

On Unix-like systems, processes have identities and privilege contexts according to OS mechanisms. Having a broker run a task under a privileged identity also does not mean there is a "PAM token TTL" automatically enforced by the kernel across the entire process lifecycle.

PAM must translate an authorization decision into a concrete enforcement mechanism. The gap between decision and enforcement is where many designs fail.

### 3.3. Login session tokens, auth caches, and credentials

A web session token can prove a user logged into the PAM portal. An admin password or key can grant access independently of the PAM portal. Authentication caching reduces re-entry of credentials, not least-privilege policy itself.

For example, `sudo`'s cache timeout relates to re-authentication prompts per configuration; do not treat it as a timer forcing all commands already run with elevated privileges to stop.

| Object | Primary role | What must not be assumed |
|---|---|---|
| PAM login session | Ties interaction to authenticated identity | Every administrative operation is already approved |
| PAM grant | Permits a defined action scope | Running processes auto-terminate on grant expiration |
| Process privilege context | Used by OS during access checks | Later group changes instantly edit all running processes |
| Admin credential | Permits authentication per account mechanism | Credential is only usable via PAM paths |

## 4. Three common execution models

### 4.1. Broker performs a defined operation

The user requests the `update-managed-agent` operation. The broker verifies package, endpoint, and approval, then updates that exact managed agent. The user receives neither an admin shell nor arbitrary command choice.

This is usually suitable when inputs, outcomes, and required privileges can be clearly defined. Narrow scope aids behavioral verification, though the broker must still safely handle inputs and installer behavior.

### 4.2. Elevating a specific application

The broker launches an application under a higher privilege context. Scope here depends heavily on the application's capabilities.

An editor, file manager, or tool capable of invoking other programs can become a privilege expansion path. Restricting only the executable filename is insufficient if the app supports plugins, scripts, dangerous parameters, or loads libraries from user-writable locations.

### 4.3. Permitting broad admin privileges for a time window

Some mechanisms grant privileges by temporarily adding an account to an admin group or permitting many elevation actions within a window. This model can serve non-standardized tasks but significantly widens control scope.

Revoking group membership does not automatically revert all privileges already established in prior sessions or processes. Someone with broad privileges can also create accounts, services, or scheduled tasks that persist after the window closes.

| Criterion | Brokered operation | Application elevation | Temporary broad admin |
|---|---|---|---|
| Scope to describe | One business action | Application plus actual capabilities | Multiple actions on endpoint |
| Input restriction capability | Usually clear if well designed | Depends on UI and features | Hard to restrict comprehensively |
| Persistence risk | Still exists via operation impact | Exists via app and child processes | High because system configuration can change |
| Suitable evidence | Request, decision, operation outcome | Plus application execution details | Requires broader activity monitoring |

The principle for choosing a model is granting just enough privilege to finish the job. "Temporary" does not substitute for "properly scoped."

## 5. Authorization and execution architecture

```mermaid
sequenceDiagram
    participant U as Standard user
    participant C as PAM Control plane
    participant A as Approver
    participant B as Endpoint broker
    participant O as Operating system
    participant E as Evidence store
    U->>C: Request operation, endpoint, reason
    C->>C: Check identity and policy
    C->>A: Request approval if required by policy
    A-->>C: Scoped and time-bound decision
    C-->>U: Grant or reference code
    U->>B: Execution request with grant
    B->>B: Verify subject, device, operation
    B->>C: Check revocation and consume grant
    C-->>B: Allow once within scope
    B->>O: Execute restricted operation
    O-->>B: Outcome and execution details
    B->>E: Evidence filtered of sensitive data
    B-->>U: Outcome or denial reason
```

This illustrates an online-connected system architecture. Real deployments can push grants directly to the broker or keep all grants server-side.

### 5.1. Control plane

The control plane decides who can request privileges, which policy applies, and whether approval or step-up authentication is required. An authenticated user can still be denied if the endpoint is out of scope, the task is outside allowed hours, or risk exceeds policy.

### 5.2. Privileged broker on the endpoint

The broker is the component capable of real impact. It must treat requests coming from user processes as untrusted data until all conditions are verified.

The broker must verify caller identity via OS mechanisms and controlled IPC channels; never trust a `user` field self-submitted by the client. When the threat model demands it, bind to interactive sessions or require additional authentication. These bindings do not offer absolute protection against malware already running in the same user context.

The broker should not expose APIs like "run arbitrary command string with high privileges." Interfaces should describe structured, verifiable actions with finite parameter sets.

### 5.3. Evidence channel

Logs must correlate requests, approvals, grants, execution actions, and outcomes. If an endpoint is compromised, logs kept solely on that machine can be altered or deleted. Design independent evidence shipping and access controls aligned to risk.

## 6. Scopes a grant must be able to express

A useful grant needs to answer: **who, on which machine, doing what operation, under what conditions, how many times, and until when**.

The example below is an illustrative data model, not a configuration for a specific product. Timing values are example choices for the lesson, not mandatory standards.

```yaml
grant_id: grant-demo-084
subject_id: support-engineer-demo
device_id: endpoint-demo-021
audience: endpoint-privilege-broker
action: update-managed-agent
resource_id: monitoring-agent-demo
artifact:
  catalog_entry: approved-release-demo
  sha256: "<digest of approved artifact>"
policy_revision: endpoint-policy-demo-r7
approval_id: approval-demo-418
not_before: "2026-11-27T02:00:00Z"
redeem_before: "2026-11-27T02:10:00Z"
max_uses: 1
execution_limit_seconds: 180
child_process_policy: managed-installer-tree
network_policy: managed-update-destination
revocation_check: required-online
```

In this model:

- `subject_id` and `device_id` are system-managed identifiers, not merely editable display names.
- `audience` restricts where the grant is accepted.
- `action` and `resource_id` restrict operation and target object.
- `artifact` forces the installer to match the approved build; the broker must also ensure the file is not swapped between check and use.
- `policy_revision` helps explain which policy drove the decision. The system must specify how old grants behave during emergency policy changes.
- `redeem_before` is the execution-redemption deadline, not an automatic promise that the process stops at that time.
- `execution_limit_seconds` needs separate monitoring and a safe termination policy.
- `max_uses` requires an atomic counter or consumption record; a payload field alone does not prevent replay.

If using signed tokens, format, algorithm, trust keys, audience, and revocation handling must all be defined. Do not assume a JWT-like string is automatically a secure grant.

## 7. Lifecycle and timing milestones

### 7.1. Minimum lifecycle

```text
REQUESTED -> APPROVED -> ISSUED -> REDEEMED -> EXECUTING -> FINISHED
     |           |          |
     v           v          v
   DENIED      REVOKED     EXPIRED
```

This diagram separates grant state from execution state, though it does not list every failure branch. Once a grant is consumed, revocation must act on the running action per policy; do not merely flip grant status to `REVOKED` and consider the job finished.

Each execution should have its own `execution_id`. When a broker restarts, the system uses durable records to determine whether execution was received, started, or left with an unclear outcome. Do not automatically rerun an impactful operation merely because the client missed a response.

### 7.2. Redemption window differs from run duration

Suppose a grant permits redemption before 09:10, while runtime limit is three minutes.

| Timestamp | Progression | Decision needed |
|---|---|---|
| 09:00 | Grant issued | No privileged process created yet |
| 09:08 | Broker receives valid request | Consume once and assign `execution_id` |
| 09:08:05 | Prepare launch | Check grant still valid at launch boundary |
| 09:10 | Redemption window closes | Deny new requests using this grant |
| ~09:11 | Runtime limit reached from start | Apply termination or overtime handling policy |

For tasks that must finish before an absolute clock time, add an absolute end deadline and rules combining it with duration limits. For instance, the actual run limit could be the earlier of the two bounds. Do not leave users and operators guessing what TTL means.

### 7.3. Clock reliability

Absolute time checks rely on trusted clocks and defined skew tolerances. Measuring duration during a single run should use monotonic time sources when appropriate to avoid system clock manipulation extending privileges.

Ordinary monotonic time sources do not automatically survive reboots, snapshot restores, or state rollbacks. If the endpoint cannot reliably determine expiration, the broker must apply an explicit policy, typically denying new issuance rather than silently extending.

## 8. Checks at the privilege boundary

### 8.1. Caller and device identity

A grant for Engineer A on Machine X must not work for Engineer B or on Machine Y. An endpoint sending hostname and username in JSON is insufficient to prove that binding.

Cross-check the caller against channel, session, or IPC authentication details; cross-check the device against registered identifiers and device keys when keys are used. Posture data, agent health, and check freshness must also sit inside acceptance policy.

With bearer grants, anyone obtaining the grant may try to use it. Key or channel binding reduces transferability elsewhere, though it does not eliminate the risk of malware controlling the authorized endpoint itself.

### 8.2. Actual operation and inputs

Do not verify just the operation name and forward all user-entered parameters into a privileged command. Validate the exact parameter set, data types, allowed values, and final resources the broker touches.

For instance, a request to update a fixed service must not let the user change the service's executable path to a personal folder. A validly signed installer also does not become safe across all command-line flags.

### 8.3. Files, paths, and the check-to-use gap

A broker that verifies a hash and then runs a file from a user-writable directory risks the file being swapped before execution. Paths can also be redirected via links, mount points, or similar platform mechanisms.

Measures must fit the platform: stage artifacts into protected areas, control write permissions, use safe file handles and open methods, re-verify as needed, and avoid re-resolving untrusted paths after verification.

A hash verifies only the inspected content. It does not guarantee execution will avoid loading extra scripts, plugins, libraries, or configs from other locations.

### 8.4. Replay and concurrent requests

Two requests using the same grant can arrive nearly simultaneously. A "read unused state, run task, then mark used" pattern lets both pass the initial check.

Transitioning a grant from `ISSUED` to `REDEEMED` must be an atomic operation at the authoritative state store. Also handle cases where the grant was consumed yet the network response was lost.

A retry with the same request identifier can return the status of the earlier execution rather than launching a second task. Do not promise "exactly once" solely via a `max_uses` field; design transactions, durable storage, and safe repeatability of actions.

### 8.5. Child processes and execution environment

Allowing a program high privileges can pull child processes along depending on launch mechanisms and platforms. The broker must know normal task behavior: which installers spawn which processes, whether interaction is needed, and which outcomes are acceptable.

Restrictions based solely on parent-child relationships can be insufficient because a task can hand work off to a service or another execution mechanism. Examine real execution channels and product observability.

Environment variables, working directory, library search paths, and config files are also inputs. Running the right executable while letting it read a user-editable config can still break the grant scope.

## 9. Why revoking a token does not equate to revoking all privileges

Revocation has multiple layers with different effects:

| Revocation layer | Desired effect | Limitation to check |
|---|---|---|
| Revoke unused grant | Blocks new redemption | Broker must learn of the revocation decision |
| Block new requests on endpoint | No new privileged actions created | Does not auto-stop already-running actions |
| Handle running processes | Terminate or drop privileges per actual capability | Not every platform lets a running process drop privileges safely |
| Remove temporary membership | Removes privilege from group/account config | Existing sessions and processes may retain old context |
| Handle exposed credentials | Revoke or rotate authentication material | Assess usage scope beyond the initial endpoint |
| Remediate persistent changes | Remove unauthorized configs, services, or tasks | Stopping a process does not undo written changes |

For example, an elevated process creates a new service and exits. TTL expiration does not delete that service. When abuse is suspected, incident handling must examine persistence, accessed data, and lateral movement to other systems.

Similarly, signed tokens verified offline can still pass signature checks after the control plane revokes privileges. To revoke earlier than token expiration requires an extra mechanism, such as online status checks or reliably distributed revocation data. Actual effectiveness depends on latency and connectivity.

## 10. Sample broker processing flow

The pseudocode below illustrates control ideas. It is not implementation code, nor does it fully describe distributed transactions or OS APIs.

```text
handle_privileged_request(channel, request):
    caller = authenticate_local_caller(channel)
    grant = resolve_and_validate_grant(request.grant_reference)

    require grant.audience == this_broker_audience
    require grant.subject_id == caller.managed_identity
    require grant.device_id == this_managed_device
    require trusted_time_is_within_redemption_window(grant)
    require current_policy_accepts(grant, caller, device_posture)
    require request.matches_exact_action_and_resources(grant)

    prepared_action = prepare_action_in_protected_context(request, grant)
    require prepared_action.matches_approved_artifact_and_inputs

    execution = atomically_redeem_or_get_existing_execution(
        grant.id, request.idempotency_key
    )

    if execution.is_existing:
        return execution.current_status

    require grant_still_permits_launch(execution)
    persist_launch_intent(execution, prepared_action)
    result = execute_with_supervision(prepared_action, execution)
    persist_result_and_evidence(execution, result)
    return result.public_summary
```

Functions like `grant_still_permits_launch` embody critical decisions: was the grant revoked during preparation, does the redemption deadline permit launching afterward, and what does the broker do if status cannot be checked?

Preparation steps must also avoid unapproved privileged side effects. If preparation itself requires high privileges, that step must fall within the granted scope and be logged.

Persisting launch intent helps investigate state after failures, though it does not magically merge the OS and database into a single transaction. After a crash, cases can exist where it is unclear whether the task began. Reconciliation and action-specific recovery rules are required.

## 11. Behavior during errors or connectivity loss

### 11.1. Control plane unreachable

For policies requiring online revocation checks, connectivity loss must lead to denying new redemptions. Never fall back to permitting all actions because "the user was approved before."

If an organization needs offline mode, design and approve it separately: pre-issued short-lived grants, narrow scope, device binding, protected usage counts, and evidence storage. Resistance to clock tampering, rollbacks, and device cloning determines this mode's reliability. If constraints cannot be supported, do not treat offline as equivalent to online.

### 11.2. Evidence store temporarily disrupted

Policy must decide whether running with a protected local queue is allowed or must be denied. Queues require capacity limits, access controls, and retry shipping.

Do not treat "called log function" as proof of durable receipt at storage. Equally, do not retry a privileged task merely because log shipping has not yet succeeded.

### 11.3. Expiration mid-update

Abruptly killing an installer or configuration change can break the endpoint. Therefore, duration limits must be tailored by task type: hard or soft timeouts, safe cancellation points, rollback mechanisms, and when operator intervention is needed.

If policy allows an already-started task to finish past the redemption deadline, state that explicitly and still bound execution duration. Do not call that behavior "instant revocation."

### 11.4. Agent or broker errors

Do not hand out standing admin passwords to replace the broker path on error. If a break-glass path exists, it is a separately governed flow with appropriate identity, approval, constraints, and post-event review.

A broker restart must not turn a single-use grant back into an unused grant. Recover consumption state and reconcile running actions from protected data.

## 12. Evidence and monitoring

An execution record should link the following information groups:

| Group | Example fields | Question answered |
|---|---|---|
| Subject | User ID, session, step-up auth outcome | Who requested and who actually sent the command? |
| Device | Endpoint ID, management status, broker version | Where were privileges used? |
| Decision | Grant ID, approval ID, policy version, reason | On what basis was it granted? |
| Execution | Execution ID, action, artifact digest, scrubbed parameters | What was done within what scope? |
| Timing | Redemption, start, end, grant expiry times | Was it used within the allowed window? |
| Outcome | Success, denied, overdue, error, revocation status | How did privileges and the task end? |

Do not log full bearer tokens, passwords, private keys, or parameters containing secrets. Use grant identifiers to link evidence; sensitive fields must be stripped or handled per data policy.

Authorization logs, process logs, session recordings, and outcome evidence are different sources. Having one source does not automatically mean having the others. For background tasks, operation outcomes and execution events are often more informative than a video showing little action.

Signals to observe include:

- Grants presented by mismatched users or devices.
- Multiple requests reusing an already-consumed grant.
- Elevated apps spawning shells or out-of-policy processes.
- Endpoints repeatedly asking for offline privileges or showing clock anomalies.
- Overdue tasks without a determined final state.
- Changes to admin membership, services, or scheduled tasks outside approved flows.

Metrics such as task completion rate via narrow operations, time from revocation to broker acknowledgment, expired grants with still-running actions, and break-glass frequency help evaluate control quality. Do not count only total grants issued.

## 13. Practical scenario: updating a monitoring agent

### 13.1. Context

The support team needs to update a monitoring agent on an employee's endpoint. Support staff use standard accounts. The update task needs high privileges, fetches the package from a managed release repository, and may restart that exact related service.

The business requirement is completing the update and keeping evidence for troubleshooting if the machine errors. That requirement does not include reading every user's data or altering arbitrary network configurations.

### 13.2. Illustrative policy

- Permit updating that exact agent on that exact registered endpoint.
- Accept only catalog-approved artifacts; the broker verifies and uses the artifact from a protected area.
- Grant is redeemable once within a ten-minute window.
- Separate runtime limit based on tested update behavior.
- Disallow requesters from choosing arbitrary service paths, script files, or command strings.
- Online revocation check before launch; retain links from ticket to outcome.

These values serve as examples. Before deployment, determine limits fitting package size, endpoint performance, rollback ability, and operational requirements.

### 13.3. Attempts to observe

| Attempt | Expected outcome |
|---|---|
| Right person, right machine, right artifact, within window | Executes once, produces outcome and evidence |
| Taking same grant to another machine | Denied due to device binding |
| Swapping installer file after approval | Denied due to artifact mismatch or failed integrity |
| Retrying when client missed first response | Returns old execution status, does not run twice |
| Adding parameter invoking personal script | Denied as out-of-scope input |
| Revoked before start | Launch blocked by revocation check |
| Redemption window closes while update runs | Rejects extra runs; handles active run per duration policy |
| Installer attempts creating unapproved scheduled task | Blocked or detected per verified enforcement capability |

The final case requires evidence from the platform's real control capability. Do not just add a policy line and assert all installer side effects are blocked.

### 13.4. Request closure conditions

A request is closed only when task status is known, outcome evidence exists, the grant can no longer create new actions, and no unexpected temporary privilege state remains. If outcome is unclear after disconnect or crash, record an undetermined state and reconcile.

Closing the ticket is not proof of privilege revocation. Conversely, revoking the grant is not proof the update succeeded.

## 14. Testing the design before wide rollout

These are control mechanism tests and should run in an authorized test environment with endpoint recovery options.

### 14.1. Identity and scope testing

Test grants with the wrong user, wrong device, wrong audience, wrong resource, wrong operation, and wrong parameters. Verify the broker uses the caller's authenticated identity rather than trusting client-supplied data.

Test allowed apps with different plugins, configs, and working directories. The goal is confirming task boundaries, not just checking that the right filename launches.

### 14.2. Timing, replay, and revocation testing

Test before start time, right at the redemption deadline, past deadline, two concurrent requests, retries after lost responses, and revocation during preparation. Observe both grant state and process state.

Test clock shifts or reboots in the test environment to see if the mechanism accidentally extends or allows reusing grants. For offline mode, additionally assess state protection against rollbacks.

### 14.3. Disruption and outcome testing

Disrupt connectivity to the control plane or evidence store, restart the broker, and simulate an installer failing to finish on time. Confirm the system yields a clear final state or handled undetermined state rather than defaulting to success.

Verify logs contain no grant secrets or credentials, and operators can link a request to the exact real action. Do not check only whether the UI displays `"approved"`.

## 15. Mistakes to avoid

**Equating grant expiry with process expiry.** Separate launch window, allowed run duration, and handling of persistent post-run effects.

**Granting machine-wide admin for a well-known operation.** Evaluate brokered operations or narrow elevation mechanisms before granting a broad admin window.

**Checking only token signatures.** Also check subject, device, audience, timing, revocation status, scope, and usage count.

**Allowlisting only filenames or publishers.** Consider actual artifacts, write permissions, parameters, configs, dynamic code loading, and child-process behavior.

**Believing group removal revokes all privileges instantly.** Check impact on existing sessions and processes on the actual platform.

**Allowing everything again when PAM services lose connectivity.** Define failure and offline modes as concrete policies with scope and evidence.

**Retrying privileged operations to fix log shipping failures.** Separate action state from evidence delivery and use correlation IDs to reconcile.

**Treating short-lived tokens as proof of a clean endpoint.** Strong privileges, even if brief, can create persistent changes. Monitoring and incident response must assess execution aftermath as well.

## 16. Self-assessment questions

1. A grant expires at 10:00, yet the process launched at 09:59. What information is needed to know whether the process can still run at 10:01?
2. Why is `max_uses: 1` inside a signed message insufficient to stop two concurrent executions?
3. A broker checks the right hash and then runs the installer from a user-writable folder. Where is the risk?
4. Does revoking a grant handle an unauthorized service created earlier? What additional action is needed?
5. When the control plane loses connectivity, what makes an offline design acceptable for a narrow operation yet unsuitable for broad admin privileges?
6. What evidence proves a user actually used privileges on the right endpoint, rather than merely proving the request was approved?

Answer hints: examine execution duration policy; atomic consumption records and retry handling; the check-to-use gap; persistent impact and incident response; offline constraints and revocation limits; and the correlation chain from request to execution events and outcomes.

## 17. Practical conclusion

A temporary admin token is meaningful only when authorization decisions translate into clear enforcement boundaries on endpoints. A good design identifies the exact subject, device, operation, inputs, redemption deadline, and run duration; prevents replay; specifies revocation; and captures evidence of actual outcomes.

When reviewing a mechanism, trace a request from grant issuance until new actions can no longer be created, and continue inspecting processes and changes left behind. That chain reveals whether administrative privilege is truly controlled temporarily in practice or merely labeled temporary in the UI.
