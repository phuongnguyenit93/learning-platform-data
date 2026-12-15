# Post-Onboarding Connection Testing

## Lesson Objectives

In the **Onboarding** chapter of **Privileged Access Management (PAM)**, connection testing is the step verifying that an authorized identity can traverse the right control flow to perform the right task on the target system.

The scope covers administrative accounts, service accounts, and access paths to sensitive infrastructure. Testing must tie into privilege inventory, least privilege, JIT/JEA, vaulting, credential rotation, session monitoring, and evidence for auditing and incident response.

**Being able to open a network port or log in successfully is not enough to accept onboarding.** You need to know where you connected, under which identity, under which policy, using which credential or version, and whether the exact permitted task actually works.

After this lesson, you can:

- Break connections down into layers for verification and diagnosis.
- Build a test matrix for operators, workloads, and credential management components.
- Distinguish fresh connections from pre-existing sessions or caches.
- Verify both permitted tasks and desired access boundaries.
- Test the impact of rotation, expiration, and revocation according to system mechanics.
- Record results and evidence sufficient to decide acceptance or continued remediation.

## 1. "Successful Connection" Must Be Specifically Defined

A PAM system may have multiple independent connection paths:

| Path | Objective to Verify |
| --- | --- |
| User to PAM portal | Authenticate identity and properly accept requests |
| PAM portal to identity source | Evaluate authentication conditions and identity information |
| Broker to vault | Permitted to retrieve or use the right credential for the session |
| Broker to target system | Establish session with right protocol, account, and resource |
| Workload to secret service | Authenticate workload and fetch right secret within scope |
| Workload to target system | Use new mechanism to execute legitimate functions |
| Rotation engine to target system | Manage assigned credentials and verify outcomes |
| Components to audit destination | Ship and correlate required evidence |

Success on one path does not prove other paths work.

For example, an administrator retrieving a password from the vault and logging in directly from a personal laptop does not prove the broker can open a session. Logging in from a personal laptop also does not prove an application in another network zone can connect.

### Three Questions That Must Be Answered Separately

1. **Reachability:** can the components reach the right counterparts?
2. **Authorization to use:** are the identity and action accepted under policy?
3. **Business or operational functionality:** does the legitimate task complete with the designed privileges?

One test may answer one or more questions, yet the report must clearly state the scope proven.

## 2. Identifying Actual Paths Before Testing

### 2.1. Operator Path

~~~mermaid
flowchart LR
    User[Operator] --> Portal[PAM Portal]
    IdP[Identity Source] --> Portal
    Portal --> Policy[Policies and Approvals]
    Policy --> Broker[Session Broker]
    Broker --> Vault[Vault]
    Broker --> Target[Target System]
    Portal --> Audit[Evidence]
    Broker --> Audit
    Target --> Audit
~~~

Users must be correlated with requests, decisions, and target-side accounts. If the target sees only a shared account, an appropriate evidence mechanism is needed to distinguish individual sessions.

### 2.2. Workload Path

~~~text
Workload identity
       |
       v
Authentication mechanism and secret-retrieval policy
       |
       v
Credential distributed per design
       |
       v
Application or job connects to target system
       |
       v
Legitimate task and evidence
~~~

Applications may connect directly to the target after receiving credentials. What needs verification is the exact approved mechanism, rather than forcing every application flow through a broker meant for interactive sessions.

### 2.3. Credential Management Path

The rotation engine has a different identity, network route, and privileges from users or workloads. Testing successful credential usage does not prove the ability to change, revoke, or reconcile that credential.

## 3. Establishing a Test Contract

Before starting, define what counts as success for each object.

A minimal test contract includes:

- Accounts, principals, or workloads in scope.
- Target system, environment, and endpoint.
- Starting point and mandatory access path.
- Policies, conditions, and approvers if any.
- Permitted tasks needing proof.
- Restrictions or denied behaviors needing confirmation.
- How fresh connections are created and sessions identified.
- Credential mechanism, version, or authentication source.
- Expected evidence and protected storage location.
- Stop criteria, handlers, and acceptable impact.

### Example of a Sufficiently Clear Criterion

> Workload A in the production environment authenticates using A's identity, receives the credential of runtime account A, opens a fresh connection to the exact data service, and completes the selected task within application A's scope.

This criterion is clearer than "application can connect," because it specifies identity, credential source, fresh connection, and functionality to preserve.

### Freezing Enough Context to Explain Results

Record relevant versions or states of policies, target mappings, and credentials. If configuration changes mid-test, earlier results may no longer prove the new state.

You do not need to freeze every organizational change, yet you must recognize relevant changes and re-test affected parts.

## 4. Test Matrix by Object and Usage Path

| Object | Path to Test | Permitted Task | Boundary to Confirm |
| --- | --- | --- | --- |
| Operator | PAM portal, approval, broker, target | Approved administrative task | Cannot enter out-of-scope resources or privileges |
| Runtime workload | Workload identity, secret retrieval, target | Required service function | Cannot fetch another workload's secrets |
| Deployment pipeline | Pipeline identity, run conditions, target | Permitted release or migration | Cannot be used from out-of-policy flows or environments |
| Rotation engine | Vault, connector, target | Managing assigned credentials | Holds no broad privileges outside its duty |
| Emergency path | Suitable break-glass workflow | Recovery in defined scenarios | Has accountability, evidence, and post-use handling |

Tests must be chosen according to onboarding scope. Not every case needs testing every failure mode or every component across the entire platform.

For impactful scenarios like failover or disconnecting a dependency, execute only under approved conditions. Use suitable environments to verify design, then confirm corresponding configurations in production.

## 5. Layer 1: Right Resource, Endpoint, and Environment

Before diagnosing passwords or policies, confirm you are not testing the wrong target.

Information to cross-check:

- Resource name and identifier.
- Test or production environment.
- Tenant, management domain, instance, or cluster.
- Target account and authentication source.
- Logical endpoint, nodes, and roles if any.
- Mapping between the PAM record and the actual system.

Two systems may both contain an account named "admin." A test endpoint may point to another environment yet still accept the same credential. A successful login in that case is a misleading result.

### Signals to Stop

If server identity, certificate, host key, or resource identifier does not match the accepted value, resolve the mismatch before transmitting credentials.

Do not disable target checks or arbitrarily accept a new identifier merely to make the next step succeed.

## 6. Layer 2: Name Resolution, Network Routes, and Protocols

Test from the exact starting point:

- The actually selected broker.
- The connector or rotation engine node.
- The workload's runtime environment.
- User access points when relevant.

### What to Verify

| Component | Question |
| --- | --- |
| Name resolution | Does the target name resolve to the expected resource? |
| Network route | Is there a route from the right source to the right destination? |
| Port and protocol | Does the target accept the designed protocol? |
| Intermediaries | Are proxies, gateways, or load balancers involved? |
| Transport protection | Do trust relationships and connection parameters meet policy? |
| Timeouts | Are timeouts at each hop suitable for the connection method? |

An open port result only indicates a certain level of reachability. It does not prove server identity, user authentication, target-side privileges, or evidence recording capability.

Timeouts also do not automatically prove a wrong credential. Errors can come from network routes, unresponsive services, or intermediate components.

### Do Not Broaden Scope to Troubleshoot

Test only assigned endpoints and protocols. When routes or network permissions need changes, fix the exact root cause; do not open broad access for all sources as a permanent configuration.

## 7. Layer 3: Authenticating the Requesting Identity

### 7.1. Operators

Verify:

- Right personal identity, group, and environment.
- Required authentication conditions are enforced.
- Request is tied to the right person, purpose, and resource.
- Old login sessions or contexts do not bypass conditions needing testing.

If the goal is verifying a new request with specific authentication conditions, reusing an old session may be insufficient. Create a test context via supported mechanisms and clearly note usage state.

### 7.2. Workloads

Check the actual workload identity, where authentication credentials are issued, and trust conditions.

An operation run under an administrator account on the same host does not prove the workload will receive the same privileges. Differences in environment, process identity, or token-acquisition conditions can produce different results.

### 7.3. Intermediary Components

Brokers and connectors must also authenticate to the vault or related services. A user logging into the PAM portal successfully does not mean the broker's identity has permission to fetch credentials.

Do not fix this error by granting the broker read access to the entire vault.

## 8. Layer 4: Policies and Grant Decisions

Authentication answers "who is requesting." Authorization answers "what can this identity do under current conditions."

Confirm:

- Exact resource and action evaluated.
- Environmental, time, or device conditions if any.
- Group rights, inherited rights, and other affecting policies.
- Approval flows enforced when required.
- Secret-viewing rights and session-initiation rights separated as intended.
- Requesters do not accidentally receive policy administration rights.

### Denial Tests Must Have the Right Cause

An out-of-scope test identity rejected because the authentication source is broken does not prove the policy blocked access properly.

Determine which layer the request reached and why it was denied. Expected results are policies restricting the exact action within a valid test context.

If using policy simulation or evaluation tools, explicitly record that as evidence of the evaluated model or configuration. Do not treat it as automatically proving all network hops and enforcement components work.

## 9. Layer 5: Retrieving the Right Credential or Authentication Mechanism

A secret retrieval must confirm the right record, scope, and recipient.

Usable evidence includes:

- Managed record ID.
- Credential ID or version per system capabilities.
- Receiving human or workload identity.
- Request ID and timestamp.
- Authorization check outcome.
- Issuance or usage state.

Do not print secret values to screens, logs, screenshots, or test records to prove the right one was fetched.

### Misleading Cases

| Case | Why It Is Insufficient |
| --- | --- |
| Administrator can read the secret | Does not prove workload or broker has right permissions |
| Workload still has password in old config | May be bypassing the new secret retrieval path |
| Vault returns a record with matching name | May confuse environments or principals |
| Cache still holds old version | Does not prove update mechanism works |
| Time-bound credential issued | Does not prove target privileges and sessions end on time |

If the platform uses federated identities, tokens, or certificates instead of static passwords, verify corresponding trust relationships, scopes, and lifecycles. Do not force every model into a "read password" operation.

## 10. Layer 6: Target Authentication via a Fresh Connection

Connections must be established along the exact chosen path and identity.

### Why Test a Fresh Connection?

An existing session may continue operating after a password has changed or secret-retrieval rights were revoked, depending on target mechanics.

Connection pools can also reuse old connections. An application still returning successful results does not prove it fetched and used the new credential.

There must be a way to identify:

- Timestamp and ID of the fresh connection.
- Account or principal received by the target.
- Actual endpoint.
- Credential version or link to issuance if provided by the system.
- Authentication outcome.

How fresh connections are created must suit the application and impact level. Do not mass-close production sessions just to get one test.

### For Brokers

Confirm users genuinely work through permitted sessions, without automatically falling back to other direct paths when the broker fails.

If using a shared target-side account, evidence must preserve correlation between the requester and the target session.

### For Applications

Run from the exact runtime environment and via the secret-retrieval method used in operations. A manual test tool is supplemental evidence, not a replacement for full application-path testing.

## 11. Layer 7: Legitimate Tasks and Least Privilege Boundaries

Being able to log in does not prove sufficient privileges for the job; having sufficient privileges for the job also does not prove there are no excess privileges.

### Testing Permitted Tasks

Choose tasks representative of onboarding goals:

- Operator reads diagnostic info within scope.
- Application executes assigned data functions.
- Pipeline deploys to the right resource.
- Connector verifies credentials for the right account.

If the job requires writing data, testing only a read operation may be insufficient. Pick a suitable write test, such as on an approved test resource or in a representative environment.

Do not use destructive production actions as evidence.

### Testing Boundaries

Boundaries to confirm may include:

- Cannot retrieve secrets of other services.
- Cannot access out-of-scope environments.
- Cannot self-grant roles or modify policies.
- Cannot execute actions outside JEA duties.
- Cannot activate JIT privileges when conditions are missing.

Use controlled test identities and resources or suitable privilege-assessment mechanisms. Do not guess credentials or randomly probe out-of-scope resources.

### Avoid Fixing Errors with Overly Broad Privileges

When a legitimate task is denied, identify the missing action, resource, and condition. Do not default to granting system-wide admin just to turn the test into a pass.

## 12. Post-Rotation and Lifecycle Change Checks

When rotation is within onboarding scope, verify end-to-end:

1. Change operation runs at the authoritative location.
2. Vault or issuing mechanism records exact state.
3. Dependencies receive the appropriate version.
4. Fresh connection using the new mechanism succeeds.
5. Legitimate tasks continue working.
6. Old credentials and old sessions are handled per defined objectives.
7. Evidence links the entire operation.

### Do Not Equate Timestamps

~~~text
Request permission in PAM expires
          |
          | does not automatically mean
          v
Credential at target becomes invalid
          |
          | does not automatically mean
          v
All open sessions terminate
~~~

For JIT, leases, or checkouts, determine where the system enforces expiration. An expired record is insufficient if the target still accepts the credential or sessions persist beyond goals.

If the platform has enforcement latency, criteria must state assurance levels and when completion must occur per actual mechanics. Do not set one generic threshold for every system.

### Unknown Outcomes

If connectivity drops after a password-change request and it is unknown whether the target changed, keep a state requiring reconciliation.

Do not repeatedly loop change operations to "retry to be sure." This can push the vault, target, and applications further out of sync or trigger account lockout mechanisms.

## 13. Checking Evidence and Observability

A request executed successfully without required evidence has not met full criteria.

Confirm the ability to correlate:

~~~text
Requesting identity
      |
      v
Decision and permitted scope
      |
      v
Credential retrieval / usage
      |
      v
Session or connection at target
      |
      v
Task and outcome to prove
~~~

Useful fields include request ID, resource ID, target account, session ID, timestamp, outcome, and credential reference.

### Checking Monitoring Limitations

Do not assume every protocol has session recordings or every action is visible.

For applications using connection pools and shared accounts, target login logs typically do not automatically distinguish individual business users. Concluding down to end users requires corresponding application-layer evidence.

Session recordings or action logs may contain sensitive data. Verify viewing permissions and protection methods rather than dumping entire datasets into acceptance reports.

### When Audits Fail to Arrive

Distinguish no activity, log not yet received, forwarding error, or correlation error. If this is a mandatory criterion, do not mark passed merely because connections still work.

## 14. Layered Diagnosis and Change Control

An effective diagnostic workflow starts from the observed point of failure.

| Symptom | Check First | Do Not Jump to Concluding |
| --- | --- | --- |
| Timeout from broker | Right node, DNS, route, port, target | Wrong password |
| Target has mismatched identity | Mapping, accepted certificate or host key | Just skip verification |
| PAM login works, session fails | Policy, broker, credential retrieval rights, target connectivity | User account needs full admin |
| Secret retrieval succeeds, target rejects | Right principal, version, auth source, target state | Vault is definitely broken |
| Login works, task denied | Effective privileges and task scope | Need system-wide admin grant |
| App runs, fresh connection fails | Pool, cache, secret-retrieval config, new version | Rotation succeeded |
| Only one network zone fails | Starting point, route, and that zone's configuration | Every account is broken |
| Session exists yet audit missing | Logging pipeline, collector, correlation ID | No activity needed recording |

### Changing One Evidence-Backed Cause at a Time

If policies, networking, and credentials are modified simultaneously, final results are hard to explain. Record hypotheses, related changes, and re-tested parts.

When a change may affect already-passed criteria, re-test the exact impacted parts. You do not need to repeat the entire matrix without new cause.

If there are signs of credential compromise or abuse, switch to appropriate incident response procedures rather than continuing repeated attempts on the same access path.

## 15. End-to-End Example: Workload A Connecting to a Database

### Desired Design

Workload A uses a dedicated identity to fetch runtime A credentials from the vault. The application connects directly to database A. Operators use the broker with a dedicated maintenance account.

### Initial Results

| Check | Observed Outcome | Proven Scope |
| --- | --- | --- |
| DBA opens broker session | Succeeded | DBA path works in tested context |
| Application serving requests | Succeeded | Existing connections still execute observed tasks |
| Workload A fetches new secret | Succeeded | Identity A is granted checked record |
| Application opens fresh connection | Failed | Error remains on application's fresh auth path |

You must not combine the first three results to conclude onboarding is complete.

### Analysis

The team discovers the application reads credentials at startup and still keeps the old copy. The current pool creates the impression the service switched to the new mechanism.

Remediation:

1. Confirm the right record, principal, and version.
2. Check the application's secret-reload configuration.
3. Perform cutover per approved plan.
4. Open a fresh connection in a controlled manner.
5. Verify legitimate functionality.
6. Confirm old credentials and old sessions per policy.
7. Save evidence and update results.

There is no need to grant extra database privileges if the actual cause is the application using an old credential.

### Testing Boundaries and Auditing

Use a controlled test identity to confirm secret A is not issued when out of policy. Verify the denial reason at the right layer, rather than just observing a generic error.

At the same time, correlate A's secret-retrieval request with the issued version and fresh connection at the target per integration capability. If full correlation is lacking, document evidence limitations.

## 16. Sample Test Record

Records should describe the plan, evidence, and outcomes without containing secret values.

The following example is **illustrative data, not a runnable configuration of a product**:

~~~yaml
verification:
  reference: onboarding-connection-example
  target_reference: production-service-a
  principal_reference: service-a-runtime
  owner: service-a-operations

context:
  requester: service-a-workload
  origin: approved-runtime-environment
  path: workload-to-secret-service-to-target
  policy_reference: protected-policy-version-reference

expectations:
  fresh_connection: required
  allowed_task: approved-service-a-operation
  forbidden_scope: service-b-secret
  evidence_correlation: required

credential:
  value_in_report: forbidden
  version_reference: protected-version-reference

results:
  requester_authentication: pass
  secret_authorization: pass
  target_fresh_authentication: pass
  allowed_task: pass
  forbidden_scope_check: pass
  evidence_correlation: pending

decision:
  acceptance: not-yet-complete
  remaining_action: complete-evidence-verification
~~~

"Pass" values only have meaning when backed by corresponding evidence. This example remains incomplete because evidence correlation is still pending.

Policy or credential references should point to protected locations, rather than copying tokens, keys, or entire sensitive configs into reports.

## 17. Classifying Outcomes and Acceptance Decisions

| Status | Meaning |
| --- | --- |
| PASS | Expected outcome observed with evidence within defined scope |
| FAIL | Observed outcome does not meet criterion |
| BLOCKED | Not executed or inconclusive due to missing prerequisites |
| INCONCLUSIVE | Observation made yet evidence is insufficient to distinguish cause or outcome |
| NOT_APPLICABLE | Criterion does not apply, with confirmed reason and scope |

In the matrix, "properly denied per policy" may be a PASS for a boundary check. Conversely, inability to execute because the target is unavailable must be recorded as blocked/insufficient conditions, not as proving proper denial.

### Decision Criteria

Acceptance can occur when mandatory criteria pass:

- Right resource, endpoint, and environment.
- Right identity, policy, and access path.
- Fresh authentication and legitimate tasks succeed.
- Key boundaries confirmed via appropriate methods.
- Credential lifecycle tested within required scope.
- Required evidence and handover recipients exist.
- Remaining parts clearly stated, not counted as complete.

If accepting an exception, record owner, justification, scope, compensating controls, and review deadline. An exception does not turn an unmet criterion into proof that the mechanism worked.

### Do Not Measure Completion by Login Counts

Ten logins using the same session or from the same starting point do not replace untested paths.

Reporting units should be criteria, accounts, and usage paths per matrix. Do not mix session counts with resource counts or workload counts to fabricate completion rates.

## 18. Handover and When to Re-Test

After acceptance, operators must know:

- Approved access paths and credential retrieval methods.
- Escalation contacts per layer.
- Expected behavior when the vault, broker, or target is unavailable.
- How to use emergency paths per procedure.
- Where to view evidence and rotation status.
- Remaining exceptions or limitations.

Re-test affected parts when changes occur:

- Endpoints, network routes, proxies, or cluster roles.
- Identities, groups, policies, or trust relationships.
- Credentials, authentication sources, or secret-loading methods.
- Connectors, brokers, protocols, or applications.
- Audit mechanisms and session correlation.
- Restoring PAM or target system data from backup.

After restoration, credential data in the vault may no longer match the target. Reconcile before considering old states verified.

When new errors occur, save context and sufficient evidence for the recipient to reproduce within permitted scope. Do not send passwords alongside support requests.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only network ports | Misses authentication, privileges, and functionality | Test each layer along actual paths |
| Testing from admin workstation | Not representative of broker or workload | Use exact starting point |
| Using old session after rotation | Mistakenly thinks new credential works | Verify fresh connections |
| Using only admin identity | Misses privilege errors of actual identity | Test with designed principal |
| Reporting complete once secret retrieved | Does not prove target accepts or task runs | Verify through to target system |
| Granting broad privileges to clear errors | Weakens least privilege | Identify missing permissions and conditions |
| Disabling server identity verification | May send credentials to wrong target | Fix trust relationships and mappings |
| Treating every error as proper denial | Confuses outage with policy enforcement | Check cause and failure layer |
| Logging secrets in test logs | Creates extra credential exposure points | Use IDs, versions, and references |
| Ignoring evidence or exceptions | Difficult acceptance and investigation | Record results, limitations, owners, and pending work |

## 20. Self-Assessment Exercise

A team onboarded a service account into the vault. Testing from a DBA machine opened the target port, retrieved the password, and logged in successfully. The application still runs on an old pool. An out-of-scope test identity hit a timeout when requesting the secret. Session logs are not yet correlated with PAM requests.

Identify:

1. Which parts have been proven and which remain unclear?
2. Why is the DBA connection insufficient to represent the application?
3. Does the timeout prove the policy denied access properly?
4. What needs checking after rotation?
5. Can acceptance occur while mandatory evidence remains uncorrelated?

### Analysis Hints

**Scope:** evidence exists for one manual path from a DBA machine. Insufficient to prove runtime path, new credential, task privileges, and session lifecycle.

**Application:** has its own starting point, identity, secret-retrieval config, and pool. Must test the right path and fresh connections.

**Timeout:** only indicates the request did not finish within the observation time. Determine the failure layer before concluding about policy.

**Rotation:** verify target, version, dependencies, fresh connections, legitimate tasks, and handling of old credentials or sessions.

**Acceptance:** if a mandatory evidence criterion is missing, cannot report complete on that criterion. If an exception is decided, document limitations and responsibilities clearly.

## 21. Key Takeaways

- Testing must follow exact accounts, starting points, usage paths, and real resources.
- Network reachability, authentication, authorization, functionality, and evidence are layers to distinguish.
- Existing sessions or caches can mask failures of a new credential.
- Confirm permitted tasks and critical boundaries of least privilege and JIT/JEA.
- Expiration in PAM does not automatically prove target credentials and sessions were revoked.
- A generic error does not prove policy blocked properly; know the cause and evidence scope.
- Acceptance rests on verified criteria, with exceptions and remaining work clearly described.
