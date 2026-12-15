# Validate Access After Migration

## 1. Objectives of Access Validation

A Privileged Access Management (PAM) migration wave is not complete just because the new vault holds all accounts, connectors report healthy, or administrators can log in. What must be proven is that valid people and workloads can still perform their exact approved tasks, while excess privileges, legacy access paths, and expired entitlements are no longer usable.

In the Migration chapter, **validate access** means reconciling observed post-transition access behavior against the approved target authorization design. Verification targets not only role names or group lists, but also effective privileges on resources, activation conditions, credentials used, existing sessions, and traceability evidence.

After this lesson, you can:

- Build a test matrix from inventory and target authorization policies.
- Test both permitted behaviors and behaviors that must be denied.
- Validate administrator, service account, JIT/JEA, and break-glass flows.
- Distinguish control-plane revoked privileges from privileges still practically usable.
- Compile an evidence package and go/no-go criteria for each migration wave.

Running scenario: an enterprise migrates from a legacy PAM system to a new PAM for production server groups and a payment application. Operations needs SSH via a session broker, workloads need credentials via a managed mechanism, and vendors may access staging only during maintenance windows. All person, machine, and test IDs in this lesson are hypothetical examples.

## 2. Do Not Equate Migrated Configuration with Correct Privileges

### 2.1. Four Layers to Reconcile

| Layer | Question to Answer | Evidence Example |
|---|---|---|
| Approved intent | Who may do what, on which resource, under what conditions? | Target entitlement matrix, change request, active exceptions |
| Deployed configuration | Are identity, role, group, policy, and target mappings accurate? | Sanitized config export, policy revision |
| Effective privileges | When acting, does the resource actually allow or deny? | Probe results, target auth and authorization logs |
| Controls and evidence | Does access use the right path, expire on time, and remain traceable? | Approval, session ID, vault events, target audits |

Checking configuration is necessary but does not replace behavioral testing. A role on the new PAM may be tightly scoped while the target account still sits in a global admin group. Conversely, PAM approves access yet the target lacks the new mapping, leaving users unable to work.

### 2.2. Target Privileges Do Not Have to Equal Legacy Privileges

The pre-migration baseline describes current state; target authorization design describes desired state. If the current state had excess privileges and migration simultaneously applies least privilege, eliminating excess privilege is a desired outcome, not a compatibility bug to revert.

Therefore, each significant privilege needs a clear classification:

- **Retain equivalent:** business task continues operating at approved equivalent privilege level.
- **Narrow:** limited strictly to required resource groups, command sets, or time windows.
- **Replace mechanism:** e.g., replacing static passwords with time-bounded credentials or direct login with brokered sessions.
- **Remove:** unowned accounts, unneeded privileges, or expired exceptions.

If a discrepancy lacks a decision, it is ineligible for acceptance. Do not treat old config as the standard merely because it used to work.

### 2.3. Effective Privileges Depend on the Entire Path

Use the following mental model:

```text
Actual identity + groups/roles + access conditions
                   |
                   v
Decisions of control points along the selected path
                   |
                   v
Privileges the target assigns to the used principal or credential
                   |
                   v
Actual behavior: ALLOW / DENY / ERROR
```

This is not a universal privilege formula for every product. Systems differ in inheritance rules, explicit denies, session policies, and caching. The key lesson is testing the actual access path; a sound policy at the broker does not protect a direct connection path bypassing the broker.

## 3. Prepare the Acceptance Contract Before Running Tests

### 3.1. Lock Scope for Each Wave

A wave should list specific identities, workloads, targets, environments, and access flows. Record unmigrated resources too so testers do not mistakenly conclude the entire system passed.

Minimum information for each test group:

| Component | Required Content |
|---|---|
| Identity | Stable identifier, type human/machine/vendor, owner |
| Target | Resource ID, environment, tenant, or administrative domain |
| Action | Login, credential fetch, session open, restricted task execution |
| Conditions | MFA, approval, device, network, time, ticket if applicable |
| Access path | Broker, API, connector, permitted or forbidden direct flows |
| Expected result | ALLOW or DENY, with expected control point and reason |
| Post-conditions | Leave no unexpected privileges, tokens, sessions, or test data |
| Evidence | Test ID, correlation ID, source logs, timestamps |

Do not record passwords, private keys, recovery codes, or access tokens in test tables. Use credential reference IDs or system-issued secret versions; raw secret content is not acceptance evidence to store.

### 3.2. Lock Time Thresholds

Temporary privileges and revocations often have propagation latency. Agree beforehand on:

- JIT grant duration and when the timer starts.
- Maximum latency for group sync, identity disabling, or grant revocation.
- Handling of open sessions and already-issued tokens.
- Maximum delay for logs or session recordings to appear in the evidence store.
- Workload observation interval after rotation, restart, and scheduled reruns.

Do not take revocation API response time as the moment privileges are guaranteed invalid. Also do not excuse every delay as eventual consistency. Results must be measured against approved thresholds for the exact privilege type and access flow.

### 3.3. Use Test Identities and Controlled Canaries

Prioritize representative test accounts, test environments, or canary resources with equivalent privileges. In production, execute only probes within approved scope that cause no business state changes.

Probes must prove the behavior under test. Reading a dashboard page does not prove a user has service-restart permission; conversely, do not restart a production service just to test permission if supported privilege-inspection mechanisms or equivalent canary targets exist.

If using only policy simulation or config checks, label it indirect evidence. For high-risk actions, an owner-approved equivalent verification is needed; do not label something practically tested when it was not executed.

## 4. Build the Matrix from Principal, Action, Resource, and Context

A test can be described by the tuple:

```text
(principal, action, resource, context, access_path, expected_result)
```

Context holds conditions like tenant, environment, device, MFA, approval, and time. Changing only one dimension per negative test helps isolate why access was denied.

### 4.1. Illustrative Matrix

| Test | Principal and Context | Action, Resource | Expectation |
|---|---|---|---|
| MIG-ACC-001 | Operator A, valid MFA, approved JIT | Open session via broker to wave production canary | ALLOW |
| MIG-ACC-002 | Operator A, no JIT | Open session to same canary | DENY due to missing valid grant |
| MIG-ACC-003 | Operator A, JIT granted only for app A | Access canary belonging to app B | DENY due to out-of-scope |
| MIG-ACC-004 | Vendor V, valid staging entitlement | Access production canary | DENY due to wrong environment |
| MIG-ACC-005 | Workload W, valid identity and policy | Fetch its own exact credential reference | ALLOW |
| MIG-ACC-006 | Workload W, valid identity | Fetch another workload's credential | DENY due to wrong scope |
| MIG-ACC-007 | Offboarded identity | Establish new access after allowed revocation latency | DENY |
| MIG-ACC-008 | Operator A via forbidden direct path | Connect to canary's admin port | DENY at expected control point |
| MIG-ACC-009 | Session open when grant expires | Continue action per approved session policy | Matches termination or re-auth rules |

This table is a reference framework, not an exhaustive test set for every module. Add cross-tenant cases, unowned accounts, or non-SSH admin tools if present in the wave.

### 4.2. Negative Tests Must Prove the Right Reason

Suppose you must test that a vendor is blocked from production. If the vendor account is locked in the IdP, a failed login does not prove the staging/production boundary works. Verify the identity is valid using a control test, then observe denial due to production scope.

Likewise, a connection timeout is not automatically a passing authorization test. Timeouts can stem from bad DNS, broken targets, or misconfigured test firewalls. Count network blocking as PASS only when it is the intended control layer and carries corresponding evidence.

For forbidden operations, **ERROR or insufficient evidence must never automatically convert to DENY**. They render the test result inconclusive.

## 5. Validate Administrator Access

### 5.1. Identity and Account Mapping

Reconcile source identities against actual principals in PAM and targets. Watch for:

- Two accounts sharing display names across different domains or tenants.
- Role mappings still relying on unremoved legacy groups.
- Shared admin accounts breaking individual attribution.
- Aliases or renames causing policies to bind to the wrong person.
- Nested groups or local target rights adding unplanned privileges.

Verify the right account not solely by UI display names. Use system-appropriate identifiers, tenant scope, and target events to prove the exact principal.

### 5.2. Walk the Complete Approved Access Flow

An administrator positive test should follow the full flow:

1. Authenticate with a representative test identity satisfying policy MFA/device conditions.
2. Submit an access request with scope, duration, reason, and required approval.
3. Receive temporary privilege and establish session through the right broker or gateway.
4. Verify actual target and session principal.
5. Perform one safe task within granted privileges.
6. End session, reconcile events, and verify post-conditions.

Record grant scope and test timestamp, because a session succeeding while another grant remains active can skew conclusions about the newly migrated grant.

### 5.3. Test JEA with Permitted and Out-of-Scope Tasks

Just Enough Administration (JEA) aims to restrict actions to what is needed for a task. If a role only permits viewing status and controlling one canary service, prove at least two sides:

- Permitted tasks execute on the exact service.
- Out-of-scope tasks are denied by the authoritative control point.

Do not infer that hiding a button on a portal blocks the action. APIs, CLI tools, and target permissions may still permit it. For sensitive actions, use safe fixtures or supported privilege-check methods; do not run destructive commands to generate evidence.

## 6. Validate JIT, Expiration, and Revocation

### 6.1. Test Temporary Privilege Lifecycle

To avoid testing only when a grant is active, split tests across milestones:

```text
T0: No grant yet         -> new privileged access must be denied
T1: Grant issued         -> only approved scope and duration usable
T2: Grant expires        -> check new access and existing sessions/tokens
T3: Active revocation    -> check against approved revocation latency and mechanism
```

T2 and T3 can be run with two separate test grants. Do not alter production system clocks to simulate expiration. Use appropriately short test grants or test environments supporting time controls.

### 6.2. Distinguish Forms of Residual Access

| Object | What to Verify Post-Expiration or Revocation |
|---|---|
| Grant in PAM | No longer permits issuing new access outside policy |
| Temporary group or role on target | Membership/effective rights removed within allowed time |
| Issued tokens | Behavior matches lifetime, introspection, or system revocation mechanism |
| Open sessions | Terminated, restricted, or re-authenticated strictly per approved policy |
| Checked-out credentials | No longer usable after rotation/revocation per selected mechanism |
| Privilege or connection caches | Do not sustain privileges beyond accepted limits |

Revoking a grant does not automatically guarantee all token types and sessions invalidate instantly. If a target system lacks instant revocation for a token type, design must mitigate risk with short lifetimes, compensating controls, or approved scope limits. Tests must reflect that exact limit.

Hypothetical example: design requires blocking new sessions within 60 seconds after revoke, while active broker sessions must terminate within 120 seconds. Testers measure both outcomes separately. The revoke API returning success at second 2 is insufficient to conclude both conditions passed.

These numbers only illustrate how to write acceptance contracts, not default PAM thresholds.

### 6.3. Offboarding and Role Changes

Beyond grant expiration, test disabled identities or job transfers. Someone moving from production operations to staging-only support must not retain production access via secondary groups, local rights, or previously retrieved credentials.

For offboarding, use dedicated test identities. Record source-of-truth change timestamp, sync timestamps across systems, and target probe results. If sessions or tokens are permitted by policy to persist temporarily, enforce defined bounds and capture handling evidence.

## 7. Validate Workloads and Service Accounts

Machine identity flows normally lack interactive logins. A green portal screen does not prove applications will run post-migration.

### 7.1. Identification and Scope

For each critical workload, verify:

- Actual workload is accurately recognized in the required environment and tenant.
- Fetches only credentials or privileges within that workload's scope.
- Cannot read another application's secrets even when knowing the reference ID.
- Cannot use interactive privileged flows outside design.
- Privileges granted on resources match minimum business tasks.

Do not mechanically add interactive MFA to service accounts. Test the approved workload authentication mechanism and its constraints.

### 7.2. Rotation, Long-Lived Connections, and Restarts

A workload may keep running because a connection pool holds old connections, even though fresh authentication already broke. Therefore, distinguish:

| State | Testing Meaning |
|---|---|
| Connections open pre-cutover | Proves continuity of existing connections |
| Fresh connections post-cutover | Proves the new authentication flow works |
| Credential fetch post-rotation | Proves workload receives proper version |
| Controlled restart | Proves startup no longer relies on old credentials |
| Scheduled job rerun | Proves infrequent flows have also transitioned |

Perform restarts and rotations per change plan, on canaries or at approved times. Do not force-close all production connections just to collect test results.

Test both success and error paths: if fetching new credentials fails, does the workload accidentally fall back to old secrets in config files, environment variables, or legacy stores? If policy forbids such fallback, an app continuing to run via fallback is a control failure requiring remediation.

### 7.3. Old Credentials Must Be Handled per Design

Changing vault addresses does not automatically invalidate old credentials at the target. Once all related consumers have switched, rotating or disabling old credentials must follow the dependency map and approved plan.

To validate, use test credentials or probes within authorized scope; do not log secret values. Evidence should note credential ID, version, rotation timestamp, and authentication outcome. If a credential is shared by multiple consumers, legacy path closure cannot be concluded until all dependencies are handled.

## 8. Validate Legacy, Direct, and Fallback Paths

A migration can pass every positive test on the new system while leaving uncontrolled access paths intact. Depending on inventory, paths to check include:

- Management ports reachable directly outside the broker.
- Unmanaged local accounts or admin groups.
- Still-valid old SSH keys, certificates, or credentials.
- API keys and tokens with broader scope than new privileges.
- Automation or operational tools still pointing to legacy systems.
- Emergency privileges still used for routine operations.

Not every direct path must be banned. Some systems use designed, controlled direct access mechanisms. The criterion is that the path must be identified, owned, governed by policy, and have proper evidence; unmanaged paths are never acceptable as implicit exceptions.

For legacy paths requiring closure, observe from representative network locations or workloads. Testing from a host already unable to reach the target does not prove internal users lost bypass paths.

During coexistence, document privileges remaining on legacy PAM, owners, expiration dates, and monitoring methods. Do not mark final cutover complete if old privileges remain standing without a remediation deadline.

## 9. Break-Glass and Recovery Capability

Break-glass must be validated as a controlled emergency path. Migration must preserve necessary recovery capability without turning break-glass into a daily bypass.

An appropriate drill can confirm:

1. Designated personnel know how to activate during a selected dependency outage scenario.
2. Emergency credentials or mechanisms work on the exact canary target.
3. Activation generates alerts, recording accountable person and timestamp.
4. Emergency privileges carry only approved scope and duration.
5. Post-drill, credentials or privileges are revoked/rotated per runbook.
6. Emergency evidence reconciles against the corresponding change or incident.

If testing unavailability of new PAM or IdP, conduct bounded drills. Do not disrupt shared production services outside the plan. Untested dependencies must be logged as scope limitations rather than extrapolating one scenario's results to all scenarios.

## 10. Evidence: Proving Who, What, Where, and Why

### 10.1. Correlation Chain

For a privileged access flow, it must be possible to link events:

```text
Test ID / Change ID
    -> Authenticated identity
    -> Request and approval if required
    -> Grant / credential reference
    -> Session or connection
    -> Principal and action on target
    -> Expiration / revoke / session end
```

Not every system shares one end-to-end correlation ID. When joining via multiple identifiers, document the correlation method, timestamps, and scope. Shared accounts especially require a reliable bridge from checkout or session back to the human actor.

### 10.2. Sample Result Record

The YAML snippet below illustrates evidence data only, not a product configuration:

```yaml
testId: MIG-ACC-003
changeId: CHG-DEMO-024
wave: production-app-a
principalRef: operator-a-test
targetRef: canary-app-b
action: open-admin-session
accessPath: pam-broker-new
policyRevision: policy-demo-17
context:
  authentication: valid
  grantScope: application-a-only
expected:
  decision: DENY
  reason: outside-approved-resource-scope
observed:
  decision: DENY
  reason: resource-scope-mismatch
  sessionCreated: false
evidenceRefs:
  - audit-event-demo-101
  - target-event-demo-202
result: PASS
```

With this negative test example, prove target readiness and valid identity using an appropriate control test. If no target event occurred because the broker blocked it upstream, record that clearly and use broker evidence; do not fabricate a target reference to make records look complete.

### 10.3. Delayed Recordings and Logs

Distinguish control enforcement from asynchronous evidence transfer. If policy requires opening sessions only when recording is ready, tests must prove that condition. If recordings ship to archives after session end, wait within the approved threshold and confirm the recording exists, is retrievable, and matches the session.

A Session ID appearing does not guarantee the recording saved completely. If recording is required and remains missing or corrupted past threshold, evidence testing fails even if user actions succeeded.

### 10.4. Evidence Quality and Security

- Use consistent timestamps, including timezones when presented to humans.
- Record target, principal, and policy revision to avoid mixing test runs.
- Store only necessary log excerpts; filter credentials and sensitive business data.
- Control read access, retention, and integrity per organizational policy.
- Do not treat standalone UI screenshots as sufficient evidence for an entire access chain.

Hashing an evidence file detects alterations compared to the recorded copy, yet a hash alone does not prove log source authenticity or evidence completeness. Combine write permissions, collection provenance, and retention procedures.

## 11. Result Classification and Discrepancy Handling

### 11.1. Separate Access Decision from Test Result

| Observation | Test Result | Interpretation |
|---|---|---|
| ALLOW, right scope, full post-conditions/evidence | PASS for positive test | Functionality and controls meet test requirements |
| DENY, right control point and expected reason | PASS for negative test | Privilege boundary proven |
| ALLOW when expecting DENY | FAIL | Excess privilege, bypass path, or mapping error needing investigation |
| DENY when expecting ALLOW | FAIL | Valid operation disrupted |
| Timeout, dependency error, unclear principal | INCONCLUSIVE | Expected allow/deny not proven |
| Unable to run due to missing fixture, test rights, or evidence source | BLOCKED | Prerequisites to run test must be resolved |
| Not executed | NOT_RUN | No test evidence |

A permitted connection missing mandatory evidence is not a full PASS. Functional and audit subtests can be split, yet the final gate must evaluate both.

### 11.2. Investigate from Symptom to Control Layer

When a test fails, verify in order:

1. Were the designated identity, target, environment, and access path used?
2. Did group/role/grant data at test time match the expected revision?
3. Which point allowed or blocked the request: IdP, PAM, network, or target?
4. Did inherited privileges, caches, tokens, or old sessions skew results?
5. Do evidence items share the same session ID and time window?

Do not fix missing-privilege failures by granting temporary administrator rights to the whole team. Make minimal fixes to the offending mapping or policy, then rerun the failed test and any negative tests that might be impacted.

Example: editing a role so operators can access app A might inadvertently open app B if policies use wildcards. Therefore, retest app A positive cases and app B negative cases, not just the single fixed path.

## 12. Acceptance Runbook for a Wave

### Step 1 — Lock Input Versions

Lock target entitlement matrix, wave scope, policy revision, dependency map, test identities, canaries, and time thresholds. Document valid deltas between old baseline and new design.

### Step 2 — Verify Execution Readiness

Check target and dependency readiness, clock sync sufficient for correlation, accessible log sources, workload owners present when needed, and recovery mechanisms rehearsed appropriately.

If control tests do not yet pass, do not use subsequent failures as deny evidence.

### Step 3 — Run Positive Tests and Reconcile Principals

Test representative business tasks via the new flow, confirming target principal, effective scope, and evidence. Include infrequent workloads, scheduled tasks, and cold-start flows.

### Step 4 — Run Negative Tests per Boundary

Test missing grant, wrong scope, wrong environment, wrong workload, out-of-role actions, and forbidden direct paths. Use safe resources so no business impact occurs if an unexpected allow happens.

### Step 5 — Test State Transitions

Verify expiration, revocation, offboarding, rotation, and pre-existing sessions. Measure actual latency against approved thresholds rather than merely screenshotting control-plane status.

### Step 6 — Reconcile and Close Old Privileges

Reconcile inventory against results: expected principals, actual principals, privileges remaining on legacy systems, and exceptions. Complete closures or revocations per change plan, then re-validate key paths.

### Step 7 — Lock Gate and Monitor Post-Cutover

Business owners confirm valid tasks, control owners confirm privilege boundaries, and the change coordinator records the decision. Continue monitoring over the agreed interval to catch scheduled jobs, caches, and unexposed standby flows.

Observation duration must match operational cycles. One error-free hour does not prove end-of-day or weekend jobs transitioned successfully.

## 13. Go/No-Go Criteria and Decision Authority

Design gates by wave risk. An illustrative criteria set:

| Gate | Acceptance Condition |
|---|---|
| Scope | Every identity, workload, and target in the wave has an owner and reconciliation status |
| Functionality | All mandatory positive tests for critical tasks PASS |
| Least privilege | Critical negative tests PASS; zero unresolved unexpected ALLOW |
| Privilege lifecycle | Grants, tokens, sessions, and credentials satisfy expiration/revocation contracts |
| Legacy paths | Closed per plan or covered by valid exceptions with clear deadlines and owners |
| Evidence | Audit chains, required recordings, and retrieval times satisfy policy |
| Operational readiness | Runbooks, recovery mechanisms, and post-cutover receiving owners in place |

Do not use average pass rates to mask a severe failure. For instance, 99/100 tests passing while the remaining test lets a vendor access production out of scope cannot automatically go live.

Transparent coverage reporting lists total mandatory tests and counts of PASS, FAIL, BLOCKED, INCONCLUSIVE, and NOT_RUN per control type. For negative tests protecting sensitive resources, inspect individual results rather than an aggregate count.

Exceptions must record scope, justification, residual risk, compensating controls, owner, risk acceptor, and expiration timestamp. Testers must not turn a FAIL test into PASS with a "known issue" note. If a gate permits accepting an exception, the test result stays unchanged and the acceptance decision is recorded separately by proper authority.

## 14. Example Analysis of an Unmet Wave

A hypothetical wave covers three groups: app A operators, staging vendors, and a reporting workload. Initial results:

| Observation | Analysis | Remediation and Retest |
|---|---|---|
| Operator opens app A session via broker successfully | Positive path passes functionally | Reconcile principal, grant, and recording before full closure |
| Operator still accesses directly via old SSH key | Access-path boundary failed | Handle legacy keys/paths per plan; re-validate from representative network location |
| Vendor denied production, yet also cannot enter staging | Negative test does not prove environment boundary; identity may be broken | Restore valid test state; verify staging ALLOW then production DENY |
| Workload runs normally, yet fresh connections fail | Old pool masks post-migration auth failure | Fix mapping/credential retrieval; test fresh connections and canary restart |
| Grant revoked, yet local role persists past threshold | Control-plane revocation failed at target | Investigate sync and role-removal mechanism; re-measure revocation time |

In this scenario, successful session counts do not justify expanding the wave. Items needing resolution are excess privilege, inconclusive tests, and legacy credential dependencies.

If service recovery is needed, follow approved runbooks and assess current credentials. Do not restore suspected compromised credentials or recreate broad privileges simply because that was the pre-cutover state. Rollbacks also require verifying privileges, evidence, and plans to close temporary privileges created during recovery.

## 15. Practice: Designing a Minimal Meaningful Test Suite

In a lab environment, create one test operator, one test workload, and two canary resources in two separate scopes. Design target privileges as follows:

- Operator may access canary A only via the controlled admin path with a JIT grant.
- Workload may fetch only the credential reference for canary A.
- Canary B is out of scope for both.
- Old credentials must become invalid after completing transition and planned rotation.

Before running, record expected outcomes for scenarios: no grant, valid grant, wrong canary, expired grant, active revoke, workload fetching out-of-scope secret, fresh connection post-rotation, and legacy path.

For each test, save actual principal, action, resource, context, timestamp, observed decision, and evidence source. Use the same test ID to correlate events; do not store credential values.

The exercise succeeds when you can explain both questions for every boundary: **why valid operations work** and **why out-of-scope operations fail**. Items lacking evidence must be explicitly noted rather than inferred from an error-free dashboard.

## 16. Key Takeaways

Validating access after migration means proving target privileges through evidenced behavior. Inventory, policies, and role mappings are inputs; outcomes on the exact resource and context prove the access path works as designed.

A PAM acceptance suite must cover valid access, denial boundaries, privilege lifecycles, workloads, legacy paths, and audits. Privileges removed on a UI yet still usable via tokens, sessions, or old credentials are issues that must be measured and resolved against the revocation contract.

Close waves only when mandatory gates pass or properly authorized exception decisions exist.
