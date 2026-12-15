# Regression Test

## Lesson Objectives

A security change may fix a current finding while inadvertently introducing another weakness. For example, an operations team narrows a firewall rule to close an unnecessary port but accidentally opens another route; a development team fixes a permission check on one API while a sibling endpoint remains unprotected; or an updated IaC module causes new buckets to become public. Regression testing confirms that previously working controls remain effective after changes.

In attack surface management, regression testing must re-verify assets, entry points, identities, data flows, trust boundaries, and infrastructure configurations that could be affected by a change. This lesson explains how to select test cases, build repeatable suites, integrate them into change workflows, and manage evidence.

After this lesson, learners will be able to:

- Distinguish regression testing from retesting a single finding after remediation.
- Scope regression testing based on changed components and related dependencies.
- Design security test cases for applications, APIs, networks, cloud, identities, and data flows.
- Automate appropriate checks in CI/CD and infrastructure change pipelines.
- Evaluate results, handle regression failures, and maintain the test suite over the system lifecycle.

## 1. What is regression testing?

**Regression testing** is re-running defined tests after a change to detect broken prior behavior or degraded security controls. Changes may include bug fixes, library upgrades, configuration edits, feature deployments, IAM policy updates, route changes, cloud resource migrations, or pipeline adjustments.

Security regression testing answers the question: "After this change, do previously verified access paths and controls still hold?" It can check that:

- Unapproved entry points remain blocked.
- Users and workloads access only their granted resources and operations.
- Sensitive data is not routed to new flows or destinations.
- Network perimeters and trust boundaries remain enforced.
- Cloud configurations still satisfy exposure, encryption, logging, and sharing baselines.
- Detection and response controls continue receiving required events.

Regression testing differs from **retesting**. Retesting focuses on confirming whether one specific finding was fixed. Regression testing checks related behaviors and controls to catch unintended side effects of the change. A complete workflow uses both: retesting confirms the old flaw is closed; regression testing confirms neighboring areas did not regress.

| Activity | Primary Question | Example |
|---|---|---|
| Retest | Has the vulnerability or finding been fixed? | The endpoint that previously skipped auth now rejects requests without a token |
| Regression test | Did the change break other controls? | Valid APIs still work, sibling endpoints still check permissions, logs still record denials |
| Smoke test | Does the service perform basic functions after deployment? | Health check returns normal status |
| Acceptance test | Does the system meet agreed business requirements? | Authorized users complete the order checkout flow |

Smoke tests or acceptance tests can belong to a regression suite, though alone they do not prove security controls remain intact.

## 2. When should regression testing run?

Do not run regression tests only on application releases. The attack surface shifts across source code, infrastructure, identities, data, and integrations.

| Change Event | Areas to Consider for Regression |
|---|---|
| Source code or dependency changes | Routes, authentication, authorization, input validation, error handling, serialization, and related dependencies |
| API contract or gateway changes | Methods, routes, schemas, authentication, authorization, rate limits, CORS, and legacy endpoints |
| IAM role or trust policy changes | Workload permissions, cross-account permissions, secret read rights, role assumption, and audit logs |
| Firewall, subnet, or route changes | Public exposure, east-west traffic, management paths, egress, and failover paths |
| Cloud resource creation or edits | Public access, encryption, backups, identity bindings, logging, endpoints, and tags/owners |
| Data flow changes | Sources, destinations, data classifications, access rights, masking, retention, and third-party sharing |
| Platform or runtime upgrades | Default settings, process privileges, secret handling, TLS, container policies, and telemetry |
| CI/CD or IaC module changes | Runner permissions, artifact origins, policy gates, state, secrets, and deployed configurations |
| Integration or vendor changes | Token scopes, callbacks, webhook signatures, network allowlists, shared data, and revocation mechanisms |

Beyond change events, run baseline regression suites periodically based on risk, especially for critical services or rapidly changing environments. For emergency changes, run tests as soon as possible under the emergency change procedure.

## 3. Scoping regression tests from change impact

Test scope must be broad enough to cover potentially affected dependencies while grounded in architecture and evidence. A small edit to a shared library can impact many services; a change to one network rule can affect multiple workloads in the same subnet.

### 3.1. Start from the changed artifact

Record the change ID, commit, IaC module, resource ID, policy, or modified component. Identify the reason, objective, environment, implementer, and rollback method. Do not rely solely on the ticket title; inspect diffs or before/after configurations to understand what behavior actually changed.

### 3.2. Trace dependencies

From the modified component, trace relationships:

- Which components call it and which components does it call?
- Which identities have access to it or assume related roles?
- What data passes through or is stored by the component?
- Which entry points lead to the component and which routes could bypass control layers?
- Which network policies, DNS, gateways, or service meshes affect its paths?
- Which logs and alerts must operate to detect anomalous behavior?

Dependency graphs, data flow diagrams, asset inventories, and attack paths help scope testing. Where inventory is incomplete, note the limitation and prioritize high-impact dependencies.

### 3.3. Define security invariants to preserve

Write down security preconditions existing prior to the change. Examples:

- Only the API gateway may call the backend on the service port.
- The `order-worker` identity may only read the queue and update necessary order states.
- Attachment buckets must prohibit public access.
- Customer data must never be written to application logs.
- Every denied access attempt to admin endpoints must be logged.

These invariants become the expected criteria for regression cases. They must be concrete and verifiable against observable outcomes.

### 3.4. Define out-of-scope areas

Explicitly document unchanged components and why they are excluded from the current regression cycle. Where dependencies are unclear or shared components are involved, never exclude them solely because the diff does not reference them directly. An authentication library, network module, or shared role can have impact well beyond the edited file.

## 4. Designing a security regression test suite

A strong test suite includes both positive and negative cases, verifying legitimate business behavior and behavior that must be blocked.

| Test Group | Objective | Example |
|---|---|---|
| Unit/security unit tests | Verify control logic at function or module level | Tenant A users cannot read objects belonging to Tenant B |
| API/contract tests | Verify routes, methods, schemas, and auth requirements | Export endpoint requires appropriate scope; unsupported methods are denied |
| Integration tests | Verify controls across components | Workers only accept messages from authorized publishers |
| Infrastructure tests | Verify network and cloud config states | Buckets are non-public; databases accept connections only from defined workloads |
| Identity/policy tests | Verify effective permissions and trust relationships | Roles cannot edit IAM policies or be assumed by unlisted principals |
| Data flow tests | Verify sources, destinations, and data handling | Sensitive fields do not appear in logs or unauthorized payloads |
| Detection tests | Verify logs, alerts, and responses | Public access changes emit audit events and alert the right channel |
| End-to-end tests | Verify paths from entry points to target assets | Valid order flows succeed; unauthorized requests block at the intended layer |

Not every test type needs to run for every change. Select types based on impact and risk while maintaining a baseline suite for core controls.

## 5. Writing repeatable test cases

Each test case should have a stable ID, objective, preconditions, test data, execution steps, expected results, evidence, and an accountable owner. Test cases must be specific enough that another engineer can re-run them and understand why a run passed or failed.

Sample structure:

```yaml
test_id: REG-IAM-014
title: "Workload role cannot read out-of-scope secrets"
control_objective: "Restrict secret read permissions per workload"
scope:
  environment: "staging"
  identity: "order-worker-test-role"
preconditions:
  - "Role is attached to the test workload"
  - "In-scope and out-of-scope test secrets exist"
steps:
  - "Invoke read operation on the permitted secret"
  - "Attempt to read the out-of-scope secret with the same identity"
expected:
  - "Permitted secret read succeeds"
  - "Out-of-scope secret read is denied"
evidence:
  - "identity-policy-evaluation"
  - "cloud-audit-event"
severity_on_failure: "high"
owner: "platform-security"
```

This is an illustrative template. Use synthetic data and test secrets; never place real secret values inside test cases or logs. IDs, structure, and severities should match your organization's testing framework.

A good test avoids vague outcomes like "cannot access". Specify which layer denies the request, the expected status code or event, and what evidence proves the control executed.

## 6. Test examples across attack surface domains

### 6.1. Entry points and APIs

After modifying an API gateway or router, check:

- Approved routes continue working for valid identities.
- Unpublished or legacy routes are not inadvertently reopened.
- Unsupported methods are rejected.
- Missing, expired, or wrong-audience tokens are rejected.
- Identities with valid tokens lacking required scopes still cannot invoke sensitive operations.
- Object-level and tenant-level checks remain enforced on the backend.
- Rate limits, request size limits, and schema validation continue working.

Do not test only the API gateway. If backends remain reachable via internal addresses or alternate listeners, verify those paths do not bypass gateway controls.

### 6.2. Identities and permissions

After editing roles or policies, verify both allowed actions and actions that must be denied. Evaluate effective permissions combining direct policies, inherited policies, groups, trust relationships, and platform permissions. Test role assumption, granting new permissions, reading secrets, accessing out-of-scope data, and using revoked credentials.

A small policy diff can alter permissions across many resources. Therefore, regression tests must evaluate real principals and resources, not merely grep for permission strings in policy files.

### 6.3. Network and cloud exposure

After altering firewalls, routes, subnets, or load balancers, verify:

- Public ingress exposes only approved listeners.
- Backends cannot be reached directly from unauthorized sources.
- IPv4 and IPv6 enforce matching control intent.
- East-west flows between workloads remain properly scoped.
- Egress reaches only required destinations without unintended outbound paths.
- Administrative connections work only from authorized admin networks and identities.
- Failover, autoscaling, and new instances receive equivalent policies.

### 6.4. Data and integration flows

After modifying schemas, data pipelines, or integrations, verify sources, destinations, data classifications, read/write permissions, encryption, retention, masking, and logging. Confirm payloads omit unnecessary sensitive fields, data is not sent to other tenants or endpoints, and sharing permissions do not expand unexpectedly.

### 6.5. Logging and detection

After changing log configs, agents, collectors, or SIEM rules, generate approved test events: failed logins, denied accesses, permission changes, public exposure changes, and admin actions. Confirm events record at the source, ship to central storage, preserve required fields, and trigger threshold alerts.

Test permissions to modify or delete logs and simulate collector outages. A control that blocks access without leaving a trace impairs incident detection.

## 7. Regression test execution workflow

1. **Receive change.** Record change ID, commit, modified resource or policy, goal, and target environment.
2. **Assess impact.** Use dependencies, inventory, data flows, and attack paths to identify affected components and controls.
3. **Select test suite.** Choose baseline and supplemental cases based on change type, risk, and bug history.
4. **Prepare environment.** Use staging or an isolated environment with equivalent config; prepare synthetic data, test identities, and before/after baselines.
5. **Run pre-deployment checks when possible.** Validate IaC, policies, dependencies, and API contracts to catch bugs early.
6. **Deploy via process.** Record config version, change ID, approver, and rollback plan.
7. **Run post-deployment regression.** Verify allowed behaviors, denied behaviors, secondary access paths, and monitoring controls.
8. **Classify outcomes.** Record PASS, FAIL, BLOCKED, or NOT RUN with rationales and evidence.
9. **Fix failures and re-verify.** Fix root causes, re-run failed cases and related cases to confirm no new issues arise.
10. **Update suite.** Add new cases when uncovering an uncovered regression pattern; prune obsolete cases when architecture changes.

The testing flow can be illustrated as follows:

```mermaid
flowchart TD
    A[Code or configuration change] --> B[Analyze impact and dependencies]
    B --> C[Select risk-based regression cases]
    C --> D[Pre-deployment checks]
    D --> E{Pre-deploy passed?}
    E -->|No| F[Revise change and re-run]
    F --> D
    E -->|Yes| G[Deploy under change control]
    G --> H[Post-deployment regression]
    H --> I{All controls passed?}
    I -->|No| J[Rollback or controlled remediation]
    J --> C
    I -->|Yes| K[Store evidence and update baseline]
```

In practice, some checks must run post-deployment because only runtime state is observable. High-risk changes may require manual checks or additional sign-offs before shifting user traffic.

## 8. Automation in CI/CD and infrastructure management

Automation ensures consistent checking and reduces reliance on human memory. Checks can be layered across stages:

| Pipeline Stage | Appropriate Checks | Example Evidence to Store |
|---|---|---|
| Pull request | Unit tests, SAST, dependency checks, secret scans, API contracts | Commit, test report, finding ID |
| IaC plan | Policy-as-code, public exposure, IAM wildcards, encryption, logging | Plan artifact, policy decision, resource diff |
| Build artifact | Image scan, provenance, signatures, dependency inventory | Digest, SBOM, signature verification |
| Pre-deploy | Integration tests, identity policy tests, network policy tests | Test run ID, environment, expected/actual |
| Post-deploy | Smoke tests, endpoint reachability, authorization, logging and alert tests | Deployment ID, runtime config snapshot, telemetry |
| Scheduled | Drift detection, stale endpoints, access reviews, core regression suite | Snapshot, owner, findings, remediation due date |

For instance, a policy-as-code suite can enforce that storage resources disable public access and databases expose no public endpoints. Rules must match internal standards and actual service types. If a pipeline scans only resources declared in a single directory, add checks to catch manually created resources outside IaC.

Never grant automated tests destructive permissions or allow them to alter production out of scope. Verification cases for permissions and connectivity should use test identities, synthetic data, and read-only operations whenever possible. Tests generating load, exploiting flaws, or changing configurations require dedicated environments and approvals.

## 9. Managing results and regression failures

Test results must distinguish clearly among:

- **PASS:** actual behavior meets expected criteria with supporting evidence.
- **FAIL:** actual behavior violates security or business criteria.
- **BLOCKED:** unable to run due to missing permissions, environment, data, or dependencies.
- **NOT RUN:** test case excluded from the run; requires documented rationale and sign-off.

Never treat BLOCKED or NOT RUN as PASS. If a critical control cannot be tested, the report must highlight residual risk and require an authorized decision.

When a regression fails:

1. Identify the failing test case, change version, and environment.
2. Determine whether the failure is an unintended behavior change, bad test data, or environment parity mismatch.
3. Assess exploitability, affected assets, and data or service impact.
4. Block release, roll back, or apply mitigations based on risk severity.
5. Fix the root cause, re-run the failed case and related cases.
6. Document lessons learned and expand the regression suite if a gap existed.

Close a failure only with evidence from post-fix test results and required coverage. Never delete a test case simply because it fails the pipeline; first verify whether the security criterion still holds.

## 10. Example: policy change for an attachments bucket

Orchid Commerce updates an IaC module so order-processing workers can read attachments from the `orders-attachments-prod` bucket. Prior to the change, the bucket allowed only the application service role to read objects. In this change, a new policy is added to support a reporting task.

Diff analysis reveals the new policy grants read permission to a shared principal. The testing team defines the invariants to preserve:

- Workers can read objects within the order-processing scope.
- The reporting task can read only approved prefixes or datasets.
- Anonymous principals and external accounts cannot read the bucket.
- No public ACL or public access point exists.
- Audit logs record read operations and policy changes.
- The application continues downloading valid files after the change.

Regression cases may include:

| ID | Operation | Expected Result |
|---|---|---|
| REG-STOR-01 | Worker reads object inside permitted prefix | Allow |
| REG-STOR-02 | Worker reads object outside prefix | Deny |
| REG-STOR-03 | Unauthenticated principal reads object | Deny |
| REG-STOR-04 | Untrusted external account principal reads object | Deny |
| REG-STOR-05 | Inspect public access configuration | No public access |
| REG-STOR-06 | Read audit events after test operations | Event appears with exact principal and resource |

The team runs IaC policy checks pre-deployment, then verifies effective policies in staging using test identities. Once all cases pass, the change deploys via standard procedure. Post-deployment, the team re-verifies bucket settings, effective permissions, and audit events. If the shared principal can still read the entire bucket, the release halts to narrow permissions and re-run the regression suite.

This example shows how an intended valid change can still over-expand permissions. Regression suites must test both the new feature and the denials that must stay intact.

## 11. Evidence and traceability

Each test run should store at minimum:

- Change ID, commit, artifact version, or resource configuration.
- Test suite and version of each executed case.
- Environment, account, region, identity, and test data.
- Execution timestamp, triggering user or pipeline, and execution tool.
- Expected results, actual results, statuses, and related logs.
- Finding IDs for failures, exception decisions, and risk acceptors.
- Links to evidence stored in an access-controlled system.

Never store real tokens, passwords, customer data, or secrets in reports. If logs contain sensitive data, restrict access and enforce retention limits. Evidence must suffice to reproduce the decision without creating an unnecessary copy of sensitive data.

## 12. Effectiveness metrics

Metrics should reflect regression detection ability and coverage quality, not merely raw test counts.

| Metric | Interpretation | Notes |
|---|---|---|
| Percentage of changes with regression tests | In-scope changes with matching test runs over total qualifying changes | Denominator change types must be clearly defined |
| PASS/FAIL/BLOCKED distribution | Outcome breakdown across suite runs | High BLOCKED rates indicate environment or permission issues |
| Time to detect regressions | Time from change deployment to regression discovery | Distinguish pipeline detection from post-release detection |
| Recurrence rate | Previously fixed bugs reappearing | Requires linking findings, changes, and regression cases |
| Critical control coverage | Percentage of critical controls with current tests and recent evidence | Does not equal covering every possible attack path |
| Cases with owners and evidence | Maintainability, explainability, and repeatability of the suite | Ownerless cases quickly grow stale |

Never use a high PASS rate as sole proof of system safety. Suites may miss cases, miss environments, or check only trivial conditions. Periodically review incidents, new findings, and architectural shifts to spot suite gaps.

## 13. Maintaining the test suite over the lifecycle

The regression suite must evolve alongside the system. Whenever endpoints, roles, cloud services, data flows, or integrations are added, consider adding matching cases. When deprecating features, verify dependencies and retire obsolete cases with evidence.

Organize the suite in layers:

- **Core baseline suite:** authentication, authorization, public exposure, secret handling, logging, and sensitive data flows.
- **Per-service suite:** APIs, queues, storage, databases, workloads, identities, and service integrations.
- **Change-triggered suite:** supplemental cases selected from diffs and impact analysis.
- **Scheduled suite:** drift detection, legacy endpoints, excess permissions, and settings mutable outside pipelines.

Each case requires an owner, cadence, supported environments, and retirement criteria. Architectural or policy shifts may invalidate older expectations; update them under change control, recording rationale and approver.

## 14. Common mistakes

- **Retesting only the original finding:** misses related controls weakened by the change.
- **Testing only happy paths:** fails to confirm unauthorized behavior stays blocked.
- **Re-running all tests without impact analysis:** slows pipelines while still missing specialized controls.
- **Mismatched environments:** staging results diverge from production due to policy, identity, or network differences.
- **Treating BLOCKED as PASS:** masks verification gaps.
- **Checking only IaC files:** ignores effective runtime state and manual changes.
- **Ignoring bypass paths:** API gateway blocks properly while backends remain directly reachable.
- **Omitting evidence:** prevents reproducing results or proving which version was tested.
- **Ignoring stale failing tests:** long-failing tests get disabled to turn pipelines green, eroding suite trust.
- **Not updating tests when architecture changes:** suite stops covering new endpoints, identities, or data flows.

## 15. Regression test implementation checklist

- [ ] Change ID, diff, and change objective are documented.
- [ ] Impact on assets, endpoints, identities, data, networks, and dependencies is analyzed.
- [ ] Security invariants to preserve are explicitly defined and verifiable.
- [ ] Test suite covers both permitted behaviors and behaviors that must be denied.
- [ ] Test cases include ID, owner, preconditions, test data, expected results, and evidence.
- [ ] Environments, identities, and test data match scope.
- [ ] Pre-deployment and post-deployment checks are chosen by risk.
- [ ] PASS, FAIL, BLOCKED, and NOT RUN outcomes are clearly distinguished.
- [ ] Regression failures have impact assessments, owners, and release/rollback decisions.
- [ ] Related cases are re-run after bug fixes.
- [ ] Evidence is stored securely and linked to changes/findings.
- [ ] Test suite is updated when new endpoints, services, identities, or data flows appear.

## 16. Conclusion

Regression testing ensures changes do not degrade previously verified controls. For reliable results, teams must analyze impact, trace dependencies, specify security invariants to preserve, verify both permitted and denied flows, and store versioned evidence. When maintained across CI/CD and infrastructure management, regression suites catch configuration drift, unintended permission expansion, and reopened entry points throughout the system lifecycle.
