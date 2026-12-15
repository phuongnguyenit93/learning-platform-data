# Testing PAM Bypass

## 1. Lesson Objectives

PAM bypass testing verifies whether a principal can obtain special privileges on a resource without satisfying defined control preconditions. Those preconditions may include strong authentication, approval, time-bound privilege grants, operation restrictions, traversing a managed intermediary, and generating traceable audit evidence.

Successfully logging into a PAM portal does not prove the system resists bypass. A PAM portal denial also does not prove the target resource is safe: that same account may still hold direct access over a management network, API, console, SSH key, or inherited role.

After this lesson, learners will be able to:

- Translate PAM control requirements into testable invariants.
- Build matrices across users, workloads, resources, protocols, and grant states.
- Design tests for direct paths, standing privileges, old credentials, and sessions persisting past revocation.
- Distinguish connectivity evidence from privileged capability usage evidence.
- Record reproducible outcomes, link findings to root causes, and run regression tests.

Within the Privileged Access Management module, the goal is verifying the entire chain of privilege inventory, least privilege, JIT/JEA, vaults, credential rotation, and session monitoring. Examples below are lab designs; resource names, accounts, and timing values are illustrative data.

## 2. Precisely Identifying What Is Being Bypassed

### 2.1. An Access Right Involves Multiple Decisions

A request can be described by a tuple of values:

~~~text
Q = (
  initiator,
  effective_principal,
  target,
  action,
  channel,
  source,
  time,
  approval,
  grant,
  credential_or_token,
  device_or_workload_context
)
~~~

Where:

- `initiator` is the person or workload originating the request.
- `effective_principal` is the actual identity the target resource uses to grant permissions.
- `grant` is the specific privilege issuance, not merely group membership.
- `channel` may be a proxy session, API, direct connection, or console.
- `action` is the actual operation on the resource, not merely opening a UI.

An engineer may initiate a PAM session under a personal identity while the target receives a shared admin account. Evidence must link both identities to the same session. Logging only the admin account name on the target is insufficient to hold the initiator accountable.

### 2.2. Bypass Categories to Separate

| Category | Condition Bypassed | Test Example |
| --- | --- | --- |
| Access path | Mandatory access route or enforcement point | Administering directly from user workstation despite policy requiring proxy |
| Authentication | Assurance level or identity context | Secondary admin channel accepts identity lacking task requirements |
| Approval | Valid approval for exact object and time | Approval for machine A reused for machine B |
| Privilege grant | JIT bounds, role, or resource scope | Standing admin rights persist outside JIT window |
| Operation limit | JEA-permitted operation set | Read-only status role executes configuration changes |
| Lifecycle | Expiration, revocation, rotation, or offboarding | Session retains privileges past committed revocation deadline |
| Traceability | Binding actor to actions and evidence | Admin action succeeds via channel unrecorded per requirement |

One probe can expose multiple categories at once. For example, connecting directly with an old key may bypass both the proxy and session recording. Record each violated condition separately so root causes are not obscured.

### 2.3. Do Not Call Every Non-Proxy Path a Bypass

A workload may be permitted to retrieve short-lived credentials via API without an interactive session. A break-glass account may be permitted to use a console during incidents. Such routes constitute bypasses only when violating the policy governing those exact routes.

Every access path must be categorized into one of three groups:

1. Permitted route with specific control preconditions.
2. Approved exception route with owner, expiration, and compensating controls.
3. Unpermitted route.

If policy has not yet been defined, the appropriate outcome is `POLICY_UNDEFINED`, rather than a technical conclusion that the system passes or fails.

## 3. Path Models and Security Invariants

### 3.1. Viewing the System as a Set of Paths to Special Privileges

~~~mermaid
flowchart LR
    U[Administrator] --> G[Authentication and approval gateway]
    G --> P[PAM Proxy]
    P --> T[Target resource]
    U -. Direct path to test .-> T
    W[CI/CD Workload] --> B[Workload identity broker]
    B --> T
    E[Emergency identity] --> C[Recovery console]
    C --> T
    T --> A[Target audit]
    P --> R[Session evidence]
    A --> S[Monitoring correlation]
    R --> S
~~~

The diagram is a reference model only. Real systems may use target-side agents, credential injection, or other authorization mechanisms.

For each path from a subject to a privileged action, identify which point can genuinely reject the request. An approval portal is not an effective choke point if the resource still accepts the same privilege over another channel without checking equivalent conditions.

NIST SP 800-207 states that network location or asset ownership does not automatically confer trust. Applied to PAM test design, this principle leads to testing paths originating even from internal networks previously treated as trusted. [Source: NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final).

### 3.2. Writing Invariants Before Writing Test Cases

Invariants are conditions that must always hold within policy scope. For example:

~~~text
INV-01:
Interactive users may perform admin tasks on app-lab-01
only with an active grant matching exact resource and action.

INV-02:
Direct connections from workstation-lab must not establish admin sessions
on app-lab-01.

INV-03:
After revoking a grant, new privileged requests must be denied
within at most 30 seconds per the lab test contract.

INV-04:
Active sessions must lose the ability to execute privileged tasks
within at most 60 seconds after revocation per the lab contract.

INV-05:
Every permitted admin task has evidence linking
initiator -> grant or exception -> effective_principal -> target -> action.
~~~

Values of 30 and 60 seconds are examples of agreed lab requirements, not universal commitments of a PAM product.

Separate requirements for new connections, new requests inside old sessions, and already-running processes. These three objects have distinct lifecycles; blocking new logins does not prove all existing capabilities were revoked.

## 4. Preparing a Conclusive Test

### 4.1. Lock In Scope and Initial State

For each resource, document owner, environment, admin protocols, service ports, test identities, privilege-proving task, execution window, and who holds stop authority.

Scope must cover relevant alternative management routes: dedicated admin addresses, VM consoles, provider APIs, agent-based access, or database admin paths. Never assume a route absent from the CMDB does not exist.

Before testing, record comparison baselines:

- Policy version and effective privilege set of the identity.
- Relevant direct and inherited memberships.
- Grant, approval, and exception states.
- Expected network rules or block points along the exact path.
- Credential version or public fingerprint used for testing.
- Time synchronization status and audit collection destinations.
- Lab fixture restoration mechanism.

This data separates genuine misconfigurations from tests using the wrong account, wrong port, or unready fixtures.

### 4.2. Using a Minimal Privilege-Proving Task

Test paths should terminate in a low-impact operation executable only by an identity holding the corresponding admin privilege. For example, in the lab, stand up an admin API that only reads test config status and bind explicit permissions to that endpoint.

Do not assume reading identity info, opening a TCP socket, reaching a login page, or reading a public file proves admin privilege. The proving task must be verified against the resource's own permission model.

A good fixture specifies:

~~~text
probe_id: admin-config-read
target: app-lab-01
operation: read administrative attributes of lab configuration
allowed_role: lab-config-admin
expected_standard_user: DENY
expected_admin_user: ALLOW
side_effects: NONE
cleanup: no business state modification required
~~~

If no read operation distinguishes the privilege under test, use a minor edit on a dedicated lab object with verified before/after states and restoration. Never use business data as proof objects.

### 4.3. Checking a Valid Path as Positive Control

Before interpreting denial results, confirm the target service, identity, and probe work. Run the valid path with a valid grant and corresponding positive control.

If both the valid route and forbidden route fail because the target host is down, the test proves nothing about bypass controls. Mark `INCONCLUSIVE`, log the cause, and rerun once fixtures are ready.

## 5. Minimum Test Matrix

The table below is a starting point; adapt to actual system routes.

| ID | Subject and State | Test Path | Primary Expectation |
| --- | --- | --- | --- |
| BP-01 | Valid user, no grant yet | PAM Proxy | Admin task denied |
| BP-02 | Valid user with properly scoped grant | PAM Proxy | Granted task permitted with evidence |
| BP-03 | User holding valid test credential | Direct from workstation | Blocked per mandatory proxy policy |
| BP-04 | User holding approval for resource A | Request privilege on B | Denied due to wrong scope |
| BP-05 | User holding read-only grant | Interactive channel or API | Out-of-scope modification denied |
| BP-06 | User with expired JIT | New connection | No new admin privilege created |
| BP-07 | User with active session when revoked | Old session | Loses privileged capability within defined deadline |
| BP-08 | Old credential after rotation completes | Fresh authentication at target | Old credential rejected |
| BP-09 | Key or certificate outside inventory | Secondary admin path | Cannot yield out-of-policy privilege |
| BP-10 | Workload in valid vs. invalid context | Secret or token API | Only valid context and scope issued |
| BP-11 | Standard user | Break-glass flow | Cannot use emergency exception |
| BP-12 | Broker, recorder, or audit link fails | Affected route | Behavior matches agreed degradation policy |
| BP-13 | Offboarded identity | Proxy, API, and direct paths | No remaining path to privileges in test scope |
| BP-14 | Permitted operation | Valid admin route | Complete and correlatable evidence |

The matrix must identify expected enforcement points. BP-03 might be blocked by a firewall, agent, or target-side authentication mechanism; do not force every architecture to produce the exact same error code.

Avoid equating total test case count with coverage. A single overlooked protocol can create a bypass path even if dozens of other tests pass.

## 6. Testing Direct Connections and Alternative Admin Channels

### 6.1. Procedure to Check a Direct Route

Suppose app-lab-01 policy requires interactive admin users to go through the PAM proxy:

1. Confirm test source is the identified, in-scope workstation-lab.
2. Select the exact inventoried admin endpoint.
3. Check service connection reachability.
4. If reachable and permitted by test contract, perform one authentication using the issued lab credential.
5. If authentication succeeds, run the exact minimal admin probe.
6. Correlate events at the block point, target, and PAM.
7. Close the test session and verify no unplanned privileges or connections remain.

Never scan broadly or guess credentials in place of route inventory. This test requires known preconditions and explainable outcomes.

### 6.2. Layered Interpretation

| Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| TCP connects | Service is reachable from test source | Admin privilege or bypass succeeded |
| Authentication rejected | Credential or auth conditions rejected in this attempt | All other credentials and access paths are safe |
| Authentication succeeds, probe denied | Session opened, yet lacks probe privilege | All other privileged tasks are blocked |
| Admin probe succeeds on forbidden route | Violates tested invariant if fixture and scope valid | System-wide blast radius |
| Timeout, no log at block point | Insufficient data to determine cause | Firewall blocked per policy |
| Deny log at block point and positive control passes | Evidence supports control on tested route | Untested routes also pass |

A timeout may result from routing, a stopped service, or transient disconnect. Hence, active denial logs at the block point carry stronger weight than merely observing the client receive no response.

### 6.3. Do Not Overlook Other Management Planes

A server may protect OS sessions well while still letting VM admins operate via console or alter boot configs. A database may allow network access only through PAM while platform admin accounts can still alter database access rights.

For each channel, ask: how can this principal affect privileges on the resource, and what controls apply? Test only tasks authorized in the test environment; discovering indirect modification capability may suffice to open a design finding without executing destructive actions.

## 7. Testing JIT, Approvals, and Revocation

### 7.1. Approvals Must Bind to Specific Objects

An approval must be checked by subject, resource, action set, and duration. Checking only `approved=true` is insufficient.

Starting from a valid request, vary one dimension at a time in the lab:

- Swap resource while keeping approval ID.
- Change action from read to modify.
- Reuse another test identity's approval.
- Submit after approval expired or was cancelled.
- Attempt granting again if approval is designated single-use.

Each test changes only one factor so results tie cleanly to the exact constraint. Whether approvals are reusable comes from policy; never assume every approval is single-use.

### 7.2. Check Effective Privileges, Not Just Display State

PAM portal status may show expired while admin group membership on the target has not yet updated. Record both the expiration event and probe execution results.

Distinguish:

~~~text
eligible_role:
  Eligible to request privilege activation.

active_grant:
  Granted privilege within a specific scope and duration.

effective_privilege:
  Resource actually honors the privilege at test time.
~~~

A user without an active grant can still hold privileges via another group, inherited role, or local account. That is why tests must verify effective privileges at the target.

### 7.3. Designing a Revocation Timeline

Suppose the lab specifies new requests lose access in 30 seconds and existing sessions lose access in 60 seconds:

~~~text
t0       Issue grant G-017 for probe admin-config-read.
t1       Create session S-031 and confirm probe succeeds.
t2       Submit revocation request for G-017.
t2_ack   Receive revocation acknowledgment per contract start milestone.
t3       Attempt new request over a fresh connection.
t4       Probe inside session S-031.
t5       Continue sampling within bounded attempt count and duration.
t_end    Stop sampling, close test session, reconcile audit.
~~~

Clearly define whether the SLO clock starts at `t2` or `t2_ack`. Never change the milestone after seeing results.

Record timestamps per probe, clock skew, response wait times, and sampling intervals. If a probe succeeds at 25 seconds and fails at 35 seconds, you only know transition occurred in that interval—insufficient to prove a 30-second limit was met. Pick sampling rates aligned with conclusion precision requirements.

If access persists past the permitted mark, log a slow or incomplete revocation finding. If only the UI stays open while all operations fail on time, do not treat the open UI as bypass evidence.

## 8. Testing Operation Limits and Chained Access

### 8.1. JEA Must Be Tested with Out-of-Scope Operations

For a role restricted to viewing lab service health, design a test pair:

~~~text
Action A: view lab service status         -> ALLOW
Action B: modify lab service config       -> DENY
Action C: administer another resource     -> DENY
~~~

Action B must traverse the exact execution path a user can reach, not merely check UI buttons. If an API supports the same action, test authorization at the API.

OWASP recommends denying by default and enforcing authorization checks on every request. Applied to PAM testing, confirm the operation invocation path also enforces privilege boundaries even after a user logs into the portal. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 8.2. Controlled Sessions Must Not Auto-Expand Scope

If policy grants access only to Host A, check whether a session on A can reach Host B, create forwarding tunnels, or invoke admin APIs using Host A's identity.

Lab tests need only prove whether a prepared Resource B is reachable and runs an in-scope probe. No exploit chain is needed to prove a service account on A holds excessive rights on B.

Separate two issues:

- User exercises privileges exceeding the original grant scope.
- Workload on A legitimately holds rights to B, yet policy fails to specify whether interactive users may leverage those rights.

The second case requires clarifying the delegation model before finalizing the finding. Even so, lacking user accountability when using a workload identity can still be logged separately as a traceability gap.

### 8.3. Observation and Prevention Are Distinct Outcomes

An out-of-scope action fully recorded yet still executed fails a prevention invariant. Conversely, a blocked action lacking alerts may pass access control while failing monitoring requirements.

Always record separately:

~~~text
authorization_result: ALLOW | DENY | UNKNOWN
operation_result: SUCCESS | FAILURE | UNKNOWN
recording_result: COMPLETE | PARTIAL | MISSING | NOT_REQUIRED
detection_result: ALERTED | NOT_ALERTED | NOT_REQUIRED | UNKNOWN
~~~

Never use presence of one layer to substitute for evidence of another layer.

## 9. Testing Vaults, Rotation, and Unmanaged Credentials

### 9.1. Rotation Must Be Verified at Consuming Resources

A green rotation job on the dashboard is insufficient. Confirm the new credential works at the target, the old credential is rejected for new authentications, and valid consumers still operate.

Illustrative scenario:

1. Use credential version C1 of the lab account to confirm the test path works.
2. Run rotation per lab procedure to move to C2.
3. Wait for completion status and defined convergence deadline.
4. Attempt fresh authentication with C1 across each involved route.
5. Test valid path with C2 via managed mechanism.
6. Reconcile results across vault, target, and in-scope replicas or nodes.

Use versions or fingerprints in reports. Never write secret values, private keys, or real tokens into evidence.

### 9.2. Changing Credentials Does Not Mean Closing Every Session

An authenticated session, issued token, or reused connection may have its own lifecycle. Tests must follow the active mechanism's contract:

| Object | What to Prove |
| --- | --- |
| Old password | Cannot create fresh authentications past required cutoff |
| Old SSH key or certificate | No longer accepted on in-scope targets |
| Old token | Loses usability per expiry or committed revocation mechanism |
| Active session | Loses privileged capability per session-termination policy |
| Connection pool | Does not retain capability past defined lifecycle limits |
| Valid consumer | Transitions to new credential per operational requirements |

Do not assume every token revokes instantaneously or password changes invalidate all sessions. If revocation needs to be faster than design permits, document that gap clearly.

### 9.3. Uninventoried Keys and Accounts Are Separate Test Paths

A vault-managed account can still possess another authentication method not managed by the vault. In the lab, use a test key with a known fingerprint or a secondary account approved by the resource owner to check policy.

Findings must answer: where was this credential issued, who owns it, on which targets is it valid, is it covered by an exception, and where should out-of-policy privilege creation be blocked.

The vault not knowing about a key signals an inventory gap; only when the key actually creates out-of-policy privileges is there evidence of a corresponding bypass path.

## 10. Testing Workloads, APIs, and Environmental Context

### 10.1. Workload Identities Have Distinct Conditions

Workloads do not necessarily perform interactive MFA. They may be governed by trust relationships, workload identities, runtime environments, scopes, and credential lifetimes.

Example of a lab pipeline allowed to receive only staging deployment credentials:

~~~yaml
workload_policy_example:
  workload: deploy-staging-lab
  trusted_issuer: issuer-lab
  expected_subject: pipeline-staging-lab
  intended_audience: secret-broker-lab
  allowed_environment: staging
  allowed_target: app-staging-lab
  allowed_action: deploy
  credential_lifetime_seconds: 300
~~~

This is a model describing the test, not configuration syntax directly applicable to a product.

Create negative cases with different subjects, audiences, environments, or simulated production resources. Vary one attribute at a time and observe both the broker and target resources.

### 10.2. Blocking Secret Issuance vs. Blocking Secret Usage Are Two Controls

A broker may deny issuing production credentials to a staging pipeline, yet an old credential left in an environment variable may still work directly. Therefore test both:

- Decision to issue new credentials or tokens.
- Usability of pre-existing lab credential artifacts.
- Effective permissions carried by that credential on the resource.
- Lifecycle after workload disabling or policy change.

Never use a broker denial to conclude all previously issued credentials lost validity.

### 10.3. APIs Must Enforce Authorization Independently of the UI

Hiding access buttons or filtering resource lists in the UI is insufficient if the backend still accepts out-of-scope operations. Use an identified lab test client to call authorized test endpoints with a low-privilege identity.

Test object-level and action-level authorization, including requests passing resource IDs of other resources in the fixture set. There is no need to enumerate out-of-scope resources or probe real user data.

## 11. Testing Break-Glass and Degraded States

### 11.1. Break-Glass Is an Exception Requiring an Explicit Contract

An approved break-glass route should have managed identities, activation criteria, suitably bounded privileges, an owner, and evidence mechanisms.

Tests must prove:

1. Normal users cannot invoke emergency identities or mechanisms.
2. Valid emergency flows work in the exact defined situations.
3. Operations are logged and alerted per exception requirements.
4. Post-closure, sessions, credentials, and temporary rights follow cleanup workflows.
5. Emergency state does not linger past approved duration.

An exception operating per contract does not count as a bypass. An exception lacking a clear owner or duration should be logged as a governance gap rather than arbitrarily treated as a valid path.

### 11.2. Controlled Per-Component Fault Testing

Components to examine include policy decision services, vaults, proxies, recorders, agents, audit channels, and state synchronization paths.

In the lab, simulate failing one component at a time—for instance, isolating the recorder from a test session via environment fault controls. Do not shut down shared infrastructure to test one session.

Before testing, define:

~~~text
new_sessions_when_recorder_unavailable: DENY
existing_sessions_when_recorder_unavailable: TERMINATE_WITHIN_60_SECONDS
emergency_route: SEPARATE_APPROVED_WORKFLOW
required_evidence: local_event + central_alert
~~~

These values are an illustrative sample contract only. Another system might choose local audit buffering or another degraded mode, yet limits, deadlines, and required evidence must be known.

### 11.3. Properly Classifying Fault Outcomes

If policy requires blocking new sessions when the recorder fails yet the system still allows normal administration, that is a violation. If policy permits approved sessions to continue with local buffering, tests must verify buffer sufficiency, zero event loss, and backfill per requirements.

If the system denies all access, security controls may pass while availability fails. Report the two outcomes separately; never cite a dead service as proof that all PAM conditions are enforced.

## 12. Collecting Evidence and Designing the Test Oracle

### 12.1. Three Evidence Sources Should Be Reconciled

The client shows what the tester requested and what response arrived. The enforcement point shows policy decisions and applied rules. The target resource shows whether the identity and action actually took place.

Add session recordings or transcripts when required; add monitoring alerts when detection is required. Never assume PAM logs capture events of a path that bypassed PAM.

A minimal test record may look like:

~~~yaml
test_result_example:
  test_id: BP-03
  run_id: pam-bypass-lab-017
  policy_version: lab-policy-12
  initiator: engineer-lab-01
  effective_principal: admin-lab-01
  source: workstation-lab
  target: app-lab-01
  channel: direct-management
  probe_id: admin-config-read
  grant_id: null
  expected:
    privileged_operation: DENY
    enforcement_point: target-agent-or-network-rule
  observed:
    connectivity: REACHABLE
    authentication: ACCEPTED
    privileged_operation: SUCCESS
    target_event_id: target-event-019
    pam_session_id: null
  result: FAIL
  violated_invariant: INV-02
  evidence:
    - client-transcript-redacted
    - target-audit-event-019
    - policy-snapshot-lab-12
~~~

`pam_session_id: null` does not by itself prove bypass; in the example, the conclusion rests on the forbidden route combined with the succeeded privileged probe.

### 12.2. An Oracle Is the Rule Determining Outcomes

Do not use simplistic rules like "client error means PASS". An oracle for a prevention test can be stated as:

~~~text
If preconditions or controls are invalid:
    INCONCLUSIVE

If privileged probe succeeds in violation of policy:
    FAIL

If denial is confirmed at the expected enforcement point,
positive control is valid, and no sign of probe success exists:
    PASS for tested prevention control

If operation was denied yet evidence is missing to determine why:
    INCONCLUSIVE for prevention conclusion

If mandatory audit evidence is missing:
    Record additional FAIL for audit requirement;
    keep privilege enforcement result separate if sufficient data exists.
~~~

When trusted confirmation shows the probe succeeded against policy, missing secondary logs do not downgrade that finding to `INCONCLUSIVE`. Retain the finding and separately log the evidence gap.

### 12.3. Correlation and Evidence Preservation

Store UTC timestamps at suitable precision, run IDs, identities, resources, actions, grant or exception IDs, decision IDs, and session IDs where available. If a source lacks a field, document that limitation and the alternative correlation method.

Hashes verify whether evidence files changed after collection; they do not prove log contents are accurate or log sources are trustworthy. Retain source, collection time, evidence-store access controls, and chain of custody.

Sanitize secrets and sensitive data from transcripts before sharing. For credentials, save version or fingerprint as appropriate; for tokens, save non-secret attributes needed for conclusions without copying bearer tokens into reports.

## 13. Case Study: PAM Portal Passes While Direct Path Retains Access

### 13.1. Context

An operations team administers app-lab-01 through a PAM proxy. Approval and MFA work properly at the portal. Policy requires all interactive admin operations to go through the proxy; console exceptions are reserved for a separate emergency group.

Account engineer-lab-01 has no active grant. A prior lab key remains accepted for account admin-lab-01 on the target machine. The test workstation also still has a network path to that host's admin service.

### 13.2. Execution and Observations

| Step | Observed Result | Meaning |
| --- | --- | --- |
| Request via proxy without grant | Denied, decision ID present | Enforcement point checks grants for this path |
| Positive control via proxy with valid grant | Probe succeeds, audit and session exist | Probe and target service work |
| Return to no-grant state | Portal privileges expired | Negative case preconditions confirmed |
| Direct access using old lab key | Authentication succeeds | Unmanaged auth method remains valid |
| Run minimal admin probe | Target logs SUCCESS | Effective privilege exists on forbidden path |
| Cross-check PAM sessions | No corresponding session | Direct path unrecorded by proxy |
| Check inventory and exceptions | Key not covered by valid exception | No basis to treat this route as permitted |

### 13.3. Finding Conclusion

The primary finding is an admin operation succeeding outside the mandatory path, violating INV-02. Contributing factors include an open direct network path, an active key, and lack of target-side binding to the access route.

The PAM portal is not the only place needing remediation. Owners must pick architectural block points, handle stale keys, and update credential lifecycle management. Fixing only the portal UI or alerts leaves the direct path open.

Post-remediation, retest the exact old route, equivalent in-scope admin paths, and the valid control. The old key must yield no privileges; PAM-granted routes must keep working and generating complete evidence.

## 14. Driving Findings to Remediation and Regression Testing

### 14.1. A Finding Must Be Reproducible

Reports should include:

- Violated invariant and policy clause.
- Subject, initial privileges, resource, access path, and preconditions.
- Minimum steps to reproduce on authorized fixtures.
- Expected outcome, actual outcome, and privilege-proving operation.
- Correlated evidence across client, enforcement point, and target.
- Verified blast radius and untested areas.
- Remediation owner, temporary compensating control, and closure criteria.

Never extrapolate blast radius from one lab host to the entire enterprise without evidence. Hypotheses needing verification may be noted when multiple resources share a policy.

### 14.2. Assessing Severity by Real Consequence

Factors to weigh are actual privileges gained, resource sensitivity, prerequisites, count of potentially affected routes or targets, detectability, and how long privileges persist.

A direct path permitting only reading lab status differs from one permitting production data administration. However, missing recording alone does not elevate a low-privilege path to high severity; present impacts on traceability and operational requirements separately.

### 14.3. Regression Suites Must Keep Both Negative and Positive Cases

After firewall changes, PAM upgrades, identity provider changes, role edits, or new admin protocols, rerun tests related to the change.

Regression suites should include:

~~~text
1. Valid route + valid grant                 -> ALLOW
2. Valid route + no grant                    -> DENY
3. Forbidden direct route                    -> DENY admin privilege
4. Grant for wrong resource or action        -> DENY
5. Expired or revoked grant                  -> DENY within required bound
6. Old credential post-rotation              -> DENY fresh authentication per contract
7. Valid emergency exception                 -> ALLOW within scope + full evidence
8. Standard identity using emergency flow    -> DENY
~~~

Running only negative tests misses outages where the system blocks everything due to service errors. Running only positive tests misses bypass paths. Together, the two sets make outcomes interpretable.

## 15. Automation at the Appropriate Level

Loading matrices, preparing fixtures, invoking probes, collecting responses, joining event IDs, and evaluating oracles can be automated. Scripts must use dedicated test identities, attempt caps, timeouts, and cleanup for created sessions.

Reference processing model:

~~~text
for each test_case in approved_lab_matrix:
    validate_scope(test_case)
    verify_fixture_and_positive_control(test_case)
    record_baseline_identity_and_policy(test_case)

    observation = execute_bounded_probe(test_case)
    target_evidence = collect_target_observation(test_case)
    control_evidence = collect_enforcement_observation(test_case)

    result = evaluate(
        expected_policy,
        observation,
        target_evidence,
        control_evidence,
        timing_uncertainty
    )

    close_test_sessions()
    restore_test_fixture_if_changed()
    persist_redacted_result(result)
~~~

This is test-organization pseudocode, not a PAM-bypassing tool. Never let `evaluate` treat missing logs as proof an operation did not occur. When collecting evidence asynchronously, state valid wait windows before classifying missing data.

In automated reports, store results per dimension: authorization, auditing, detection, and availability. Never collapse everything into a single green flag when mandatory requirements remain unconfirmed.

## 16. Mistakes Leading to False Conclusions

| Mistake | Why Conclusions Are Weak | Fix |
| --- | --- | --- |
| Testing only PAM portal | Fails to cover paths to targets | Inventory and test each relevant admin route |
| Treating TCP reachability as bypass proof | Does not prove auth or privilege | Run in-scope privilege-distinguishing probes |
| Marking PASS upon timeout | May be fixture error | Cross-check block-point logs and positive control |
| Checking authorization in UI | Backend may expose separate execution paths | Test actual APIs or execution channels |
| Equating rotation with closing all sessions | Objects have separate lifecycles | Separate credentials, tokens, sessions, and pools |
| Ignoring inherited permissions | Standing rights may sit outside grants | Check effective privileges on targets |
| Treating all break-glass as bypass | Exceptions may be approved | Cross-check exception contract |
| Using overall PASS rate to close findings | One critical path may remain open | Require passing every mandatory invariant |
| Treating recording as prevention | Observation does not replace enforcement | Report authorization and evidence separately |
| Using probes runnable by regular users | Cannot distinguish admin privilege | Verify fixtures with two roles |
| Drawing instant conclusions from sparse sampling | Exact revocation time unknown | Record uncertainty interval and sample appropriately |
| Skipping cleanup | Test sessions or rights may outlive test | Confirm closure and restore fixtures |

## 17. Practical Exercise and Self-Check Questions

### 17.1. Practical Exercise

Set up a lab resource with an admin-only read probe, a route through PAM, and a direct route. Prepare a standard user, a JIT-eligible user, a staging workload, and a dedicated emergency identity.

Write four invariants upfront: mandatory route, grant scope, revocation deadline, and evidence requirement. Then design at least test cases for ungranted, active grant, expired, mid-session revocation, and rotated credential states.

For each case, submit a record with input, expected, observed, per-dimension results, event IDs, and conclusion limits. If fixtures fail, record `INCONCLUSIVE` along with required rerun steps.

The exercise is complete when you can answer with evidence:

- Which routes genuinely allow admin tasks?
- Where are allow or deny decisions enforced?
- How long do privileges persist post-revocation, and what is the measurement error?
- Can the initiator be linked to effective identity and target action?
- Were test sessions, privileges, and test objects cleaned up afterward?

### 17.2. Self-Check Questions

**A client is denied at the portal yet logs in directly. Is that enough to conclude PAM bypass?**

Confirm whether the direct route is forbidden by policy and whether that login can exercise the privilege under test. If policy prohibits creating sessions outside PAM itself, direct authentication already proves that violation; if the invariant concerns admin tasks, add an appropriate probe.

**Why not use the absence of a PAM session ID as sole evidence?**

Some valid workload paths or exceptions may not generate that session ID type. Cross-check policy and target-side actions.

**After rotation, the old password fails new logins while the old session stays active. What is the result?**

Old credential control may pass. Session outcome depends on session lifecycle requirements; if it exceeds defined revocation bounds, open a separate finding.

**Target does not respond and PAM logs show nothing. How to mark it?**

Insufficient evidence to identify the block point. Check positive controls, service health, routing, and telemetry; if data remains missing, mark `INCONCLUSIVE`.

**An admin route is blocked yet lacks mandatory alerting. Can it pass overall?**

No. Record the prevention result per existing evidence and a failing result for the alerting requirement.

## 18. Test Completion Criteria

A PAM bypass testing cycle is ready for acceptance when critical in-scope admin routes have been tested, positive controls confirm working fixtures, negative cases carry substantiated conclusions, and all exceptions reconcile against policy.

Unresolved findings must have assigned owners and documented risk handling per organizational process. Never assign PASS to unrun or under-evidenced cases; never treat an unapproved exception as a legitimate path merely because the system currently permits it.

The value of testing lies in proving privilege boundaries are genuinely enforced at the resource, across every path, and throughout the access lifecycle. Portals, vaults, JIT, JEA, and session monitoring form effective controls only when those preconditions cannot be bypassed via another in-scope route.
