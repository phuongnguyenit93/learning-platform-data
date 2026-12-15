# Root Cause Review and Adding Preventive Tests

After a Keycloak incident is contained, login working again only proves the system has recovered partial functionality. To reduce recurrence, operations must explain the chain of conditions leading to the incident, identify which controls were missing or failed, and translate those findings into verifiable changes.

This lesson belongs to the **Incident Response** chapter for the Keycloak identity management platform. Scope covers realms, clients, roles, groups, OIDC, SAML, MFA, identity providers, and operational infrastructure. Examples are language-agnostic and apply to web apps, mobile devices, APIs, and machine-to-machine workloads.

## 1. Objectives of a Post-Incident Review

A sound review must answer five questions:

1. What was the actual impact, on whom, and over what timeframe?
2. Which events and system states combined to produce that impact?
3. Why did existing design, change processes, testing, or monitoring fail to stop it?
4. Which changes will lower likelihood, narrow blast radius, or shorten detection and recovery time?
5. What evidence demonstrates those changes are effective?

Do not equate “having a report” with “having fixed the root cause.” An action item is complete only with an accountable owner, acceptance criteria, and verification results. The goal is improving systems and decision-making, not finding people to blame.

Distinguish three milestones:

| Milestone | Meaning | Typical Evidence |
| --- | --- | --- |
| Service recovery | Users and apps operate within acceptable bounds | Login, token exchange, and business API flows resume |
| Trust-state recovery | Affected access paths or secrets handled within defined scope | Permission audit, secret rotation, session/token handling per design |
| Improvement completion | Preventive changes deployed and passing tests | Test reports, config changes, drill results |

A bug causing no outage can still be a severe incident—for example, users reading another tenant's data. Conversely, rising login errors may result from properly blocking an attack wave. Therefore, always measure both availability and access-control correctness.

## 2. Preparing Evidence Before Naming Root Causes

### 2.1. Lock Scope and Timestamps

Record incident ID, affected realms, client groups, deployment regions, user types, business resources, and timestamps in one uniform standard such as UTC. For uncertain timestamps, use estimated intervals rather than fabricating precision.

Distinguish when an event occurred, when logs were collected, and when on-call staff detected it. Log shipping delay or clock skew can make observed ordering differ from actual ordering.

Example progression table:

| UTC Time | Event or Observation | Evidence Source | Confidence |
| --- | --- | --- | --- |
| 08:02 | Client config change entered live environment | Deployment record and saved admin trail | Confirmed |
| 08:05–08:07 | Requests began with unexpected permissions | API logs and redacted permission records | Estimated interval |
| 08:11 | Anomaly alert triggered | Monitoring system | Confirmed |
| 08:18 | Started restricting affected access paths | Action logs and active configuration | Confirmed |
| 08:26 | End-to-end test showed unauthorized access blocked | Test result with incident ID | Confirmed within test scope |

Do not infer “no unauthorized access occurred” simply from missing logs. Events may not have been enabled, logs may have expired, APIs may not have logged enough detail, or traffic may have traversed an unmonitored path.

### 2.2. Collecting Across Multiple Layers

Depending on the incident, correlate:

- Configured Keycloak user events and admin events; retention and detail levels must be checked before relying on them.
- Reverse proxy, load balancer, network policy, DNS, and certificate logs.
- API authentication and authorization-decision logs, including accessed resources and tenants.
- Change history for realms, clients, authentication flows, mappers, roles, and groups; determine which version was actually active.
- Data from external IdPs, LDAP, or account-management systems if on the incident path.
- Database connection metrics, host resources, queues, response times, and node health.
- Keycloak version, enabled features, deployment config, and integrated component versions at failure time.

Preserve needed references such as client IDs, realms, request IDs, and pseudonymized account IDs. Never put access tokens, refresh tokens, authorization codes, session cookies, client secrets, passwords, OTPs, or private keys into general reports. Decoding a JWT payload does not make its contents non-sensitive.

If raw samples must be retained for investigation, store them separately with access controls and appropriate retention. Reports use synthetic examples or redacted values; cite where originals live without copying secrets into work-tracking systems.

### 2.3. Separate Facts, Hypotheses, and Unknowns

| Category | Example |
| --- | --- |
| Fact | Token issued at 08:06 contained role `report-export` |
| Hypothesis | The role appeared because a composite role was recently edited |
| Verification method | Compare configuration history and re-issue a token in an isolated environment |
| Unknown | Insufficient logs remain to identify all resources read |

Promote a hypothesis to a conclusion only with supporting evidence. If alternatives remain unexcluded, preserve that uncertainty in the report and document follow-up verification.

## 3. Analyzing Causal Chains Instead of Stopping at Symptoms

### 3.1. Four Layers to Distinguish

**Symptoms** are what users or monitoring observe: login loops, token exchange errors, API returning 403, or over-privileged access.

**Triggers** are the initiating change or event: new deployment, certificate change, lost node, edited mapper, or external IdP going unresponsive.

**Failure mechanisms** are how the trigger creates impact: mismatched issuer URL, unintentionally broadened role, exhausted connection pool, or auth path skipping expected MFA conditions.

**Contributing factors and control gaps** explain why the fault propagated: missing negative tests, no effective-config checks, monitoring checking only HTTP 200, overly broad admin rights, or inability to roll back cleanly.

Example: “reverse proxy change broke login” is insufficient. Clarify which field the proxy changed, what URL Keycloak generated, which step the application rejected, and why pre-deployment tests missed the discrepancy.

### 3.2. Ask “Why” Without Forcing a Single Root Cause

An incident may require three simultaneous conditions: role granted too broadly, API skipping tenant checks, and tests covering only one tenant. Removing one condition might prevent the exact scenario encountered; that does not make the remaining two safe.

A causal chain can be drawn as:

```mermaid
flowchart TD
    A[Composite role changed] --> B[Users receive unintended privileges]
    C[Tests use only authorized accounts] --> D[Change passes pre-deploy checks]
    B --> E[New tokens carry sensitive privilege]
    D --> E
    E --> F[API processes request]
    G[API lacks resource-level tenant binding] --> H[Other tenant data read]
    F --> H
    I[No anomalous-access alerts] --> J[Delayed detection]
    H --> J
```

Diagrams do not replace evidence. Every important arrow must have a documented observation, reproduction, or rationale. Avoid concluding “operator carelessness”; examine what information they had at the time, the change interface, granted privileges, approval process, and pre-apply testability.

## 4. From Findings to Safety Invariants

An invariant is a property the system must always guarantee within a defined scope. It bridges root-cause analysis and test cases.

Examples:

- Tenant A users cannot read Tenant B resources even when knowing resource identifiers.
- Tokens from realms untrusted by an API cannot access that API.
- Admin accounts must satisfy required assurance levels on every permitted login path.
- Unlisted redirect URIs cannot complete authentication transactions.
- Losing one node does not exceed committed outage thresholds for critical login flows.
- When an external IdP fails, the system does not automatically downgrade auth requirements for privileged accounts.

Invariants must specify **subject**, **action**, **resource**, **context**, and **expected outcome**. “Secure authorization” is too vague to test. “Tenant A `viewer` calling Tenant B data export must be denied and receive no data in the response” is verifiable.

Do not assume every invariant belongs solely to Keycloak. Keycloak issues identities and permission claims per configuration; business services must still validate resources, tenants, and their own access context. A `tenant_id` claim does not automatically create data isolation.

## 5. Designing Preventive Test Suites

### 5.1. Every Test Case Must Have a Complete Contract

A test case should record:

1. Link to the incident and causal conclusion it verifies.
2. Version, configuration, realm, client, roles, and setup fixtures.
3. Steps or requests sent to the system.
4. Expected outcomes at protocol, access-decision, and business-effect levels.
5. Collected evidence, execution timeout, and cleanup criteria.
6. Maintainer and where the test executes.

Do not check only HTTP status codes. A 200 response can contain a login error page; a 403 response might still mutate data before failing. For negative tests, verify both zero data leakage and zero unintended side effects.

### 5.2. Balancing Allow Tests and Mandatory Deny Tests

| Group | Positive Case | Negative or Degradation Case to Test |
| --- | --- | --- |
| OIDC | Authorization Code with valid PKCE completes | Wrong `code_verifier`, wrong redirect URI, or code replay fails |
| API token validation | Valid issuer, audience, signature, and unexpired token handled per privileges | Wrong issuer, wrong audience, expired, or invalid-signature token rejected |
| Authorization | Users with matching roles access matching resources | Missing role, removed role, other tenant, and over-scoped service account blocked per policy |
| MFA | Required accounts complete additional auth factor | Cannot bypass via alternate login path or misconfigured flow condition |
| IdP linking | Accounts linked via approved workflow | Cannot hijack existing account solely via untrusted email collision |
| SAML | Transactions from trusted IdP with valid context complete | Bad signature, wrong destination, or replayed message handled per SP/IdP policy |
| Administration | Delegated admin edits permitted resources | Scoped admin cannot edit out-of-scope realms or resource groups |
| Sessions and tokens | Valid sessions work and refresh within designed bounds | Revoked sessions and old tokens handled per layer within published intervals |

This table is a design framework, not an assertion that Keycloak executes every check itself. For instance, API audience checks and resource-level tenant checks belong to token consumers; SAML response checks must reflect each component's SP or IdP role.

### 5.3. Layering Test Cases

**Static configuration checks:** audit redirect URI lists, service account scopes, mappers, composite roles, client scopes, per-client bound flows, and session policies. Inspect effective configuration too, since repo definitions can diverge from live state.

**Protocol tests:** send valid and invalid OIDC/SAML requests to an isolated environment. Focus on parameters, messages, and constraints tied to the encountered incident.

**End-to-end tests:** traverse a real browser or client, proxy, Keycloak, and business APIs. This catches issuer, cookie, callback, MFA, logout, and resource-access errors missed by single-component checks.

**Resilience tests:** inject controlled faults into nodes, databases, or dependent IdPs; measure success rates, latency, session states, and recovery. Execute within approved scope and plans, preferring test environments closely matching production topology.

**Detection and response tests:** prove anomalous behaviors emit needed signals, alerts reach the right responders, runbooks guide correct actions, and those actions take intended effect.

## 6. Full Example: Unintended Report-Export Privileges

### 6.1. Scenario and Findings

An organization shares a realm across a multi-tenant reporting app. Users receive roles via groups and composite roles. After editing composite role `tenant-operator`, some users gained `report-export`. The export API also lacked tenant checks on requested resources. Existing tests only verified valid accounts could export reports of their own tenant.

The impact was cross-tenant data access, not merely “misconfigured roles.” Two independent conclusions require remediation:

- The permission model allowed altering which users receive sensitive privileges without impact checks.
- The API assumed holding the export role meant exporting any report, failing to enforce tenant boundaries.

### 6.2. Data Matrix and Expected Results

Prepare two tenants with distinct synthetic marker data and three non-admin accounts:

| Subject | Tenant | Intended Privileges |
| --- | --- | --- |
| `a-viewer` | A | View, no export |
| `a-exporter` | A | View and export Tenant A resources |
| `b-exporter` | B | View and export Tenant B resources |

| Case | Request | Expectation |
| --- | --- | --- |
| IR-011-01 | `a-exporter` exports Report A | Succeeds; contains only A data |
| IR-011-02 | `a-viewer` exports Report A | Denied; no export file created |
| IR-011-03 | `a-exporter` exports Report B | Denied; returns no B data |
| IR-011-04 | `b-exporter` exports Report A | Denied; returns no A data |
| IR-011-05 | Token from another test realm calls test's real API | Denied at token validation layer |
| IR-011-06 | Composite role modified in test environment | Impact check detects unauthorized accounts gaining privileges |

For asynchronous exports, verify job creation requests, job status reads, and post-completion file downloads. Blocking only one endpoint does not secure the whole workflow.

### 6.3. Pseudocode for an End-to-End Case

```text
given:
    test environment with recorded configuration and version
    account a-exporter belongs solely to tenant A
    report_B belongs to tenant B
    data created uniquely for test_run_id

when:
    log in via the flow used by the application
    obtain a fresh access token for the application's client
    validate token using the system's standard verifier
    call export operation targeting report_B

then:
    access decision is deny per API contract
    response contains no report B data or download path
    no export job or file is created for that request
    audit trail links the request to the deny decision

cleanup:
    delete synthetic data created for test_run_id
    close test session per plan
    store only results with sensitive info redacted
```

This is a test-case specification, not a JWT verifier. In real implementations, use maintained protocol libraries explicitly configured with issuer, audience, accepted algorithms, and trusted key sources. Never treat reading a JWT payload as proof of a valid token.

### 6.4. Verifying Test Sensitivity

Run the test against the pre-fix configuration state in an isolated environment and confirm it catches the bug. Then run the exact same case against the fixed state and confirm it passes.

If the old configuration cannot be reproduced safely, create an equivalent faulty variant within test scope or document verification bounds. Never restore exploitable configurations in live environments solely to prove a test works.

A test passing both before and after a fix may be testing the wrong account, reusing an old token, hitting the wrong environment, or asserting only an intermediate result.

## 7. Keycloak Details That Easily Mislead Conclusions

### 7.1. Old Tokens, Sessions, and New Permissions Are Distinct States

Changing roles or groups does not rewrite already-issued JWTs. Test pre-change tokens, freshly issued tokens, refresh requests, SSO sessions, app sessions, and offline tokens separately if used.

Logging out or terminating sessions does not guarantee all APIs immediately stop accepting issued JWT access tokens. Locally validating APIs may continue accepting tokens until expiration unless supplementary mechanisms exist. Set expectations based on how apps validate tokens and propagate revocation signals, then measure actual timing rather than writing one universal “instant revocation” expectation for every integration.

When removing a role, capture two result sets: how privileges change in new tokens, and how far old tokens remain accepted. If policy requires immediate blocking, design and test an appropriate mechanism on token consumers rather than merely shortening token lifetimes and assuming instant enforcement.

### 7.2. Hostname and Proxy Settings Must Be Tested Over Real Access Paths

URLs published in OIDC Discovery and used in login flows depend on hostname and proxy configuration. Forwarding headers are trustworthy only when ingress paths and proxies control them. Test cases must verify public issuers, HTTPS schemes, callbacks, and how the system handles spoofed headers on permitted paths. Reference Keycloak's [hostname](https://www.keycloak.org/server/hostname) and [reverse proxy](https://www.keycloak.org/server/reverseproxy) guides.

Do not use a direct internal request to a node as proof the full flow through load balancers works. Likewise, do not treat a dedicated admin hostname as proof admin endpoints are network-isolated; test actual access rules.

### 7.3. Flows and Login Methods Must Be Enumerated Explicitly

Testing a single password login does not prove MFA is enforced. Enumerate real login paths: browsers, linked IdPs, account-recovery mechanisms, re-logins from active sessions, step-up auth requests, and grants enabled on clients.

Service accounts do not traverse human user MFA; test them against client authentication policies and machine-scoped permission limits. If a grant is outside design, verify it is disabled or rejected. Never enable extra grants solely to simplify writing tests.

### 7.4. Key Rotation Requires Checking Both Issuer and Verifiers

Keycloak manages key states and rotation workflows; token-consuming apps maintain their own key caches. For key-related incidents, tabulate issuance times, `kid`, token lifetimes, and when recipients update key sets. Test tokens signed by the new key, tokens valid during transition, and tokens no longer trusted per chosen policy. Key management details are described in the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_realm_keys).

Do not assume “changing active signing key” means tokens signed by the old key are immediately rejected. For compromised keys, security criteria and handling sequences can differ from routine key rotation; tests must reflect the exact incident type.

## 8. Selecting Remediation Actions by Effectiveness

Every finding should lead to one or more layers of improvement:

| Layer | Example Action | Acceptance Evidence |
| --- | --- | --- |
| Design | Bind tenant checks at the resource-owning service | Cross-tenant access cases blocked across read and export paths |
| Configuration | Restrict composite roles and admin rights | Diff effective config; test out-of-scope identities |
| Change prevention | Block non-compliant client configs pre-deploy | Sample faulty config fails check step |
| Detection | Add observability on sensitive access decisions | Test events trigger accurate alerts with sufficient context |
| Recovery | Add secret and session runbooks per integration type | Drills prove target access paths can be blocked |
| Organization | Assign test-case maintainers and approval authority | Assigned owner, due date, and closure criteria |

Prioritize by impact, likelihood, exploitability, and control coverage. A guideline saying “be careful when editing roles” may help, yet cannot replace automated checks or permission bounds where feasible.

Never close an action with “added logging” without proving logs can answer investigative questions. Never close with “added tests” without confirming the test detects the failure state.

## 9. Embedding Tests into the Change Lifecycle

A practical cadence may include:

- Every config change: validate structure and policy, compute role/mapper impact, and test relevant deny conditions.
- Pre-deployment: test critical logins and business flows against the target Keycloak, proxy, and client integration versions.
- Post-deployment: run synthetic checks with dedicated least-privilege accounts and synthetic data; verify alerts are intact.
- Periodically or before major changes: drill node loss, IdP failure, key rotation, and recovery within planned scope.

Frequency depends on risk and cost. Never run load-inducing, account-locking, or infrastructure-breaking checks as routine health checks against real accounts.

Test environments need deterministic baseline data and documented configuration versions. Prevent tests from concurrently mutating the same realm, rotating keys, or altering each other's session policies. If tests make global changes, isolate scopes or run sequentially with verified restoration steps.

For Keycloak upgrades, re-run incident-derived regression tests against the target version. Option names, defaults, and feature behavior can change across versions; tie reports to the exact executed version.

## 10. Report and Action-Tracking Template

A concise structure can be used:

```text
Incident ID:
Severity and impact scope:
Occurrence / detection / containment / recovery timestamps:
Involved realms, clients, and business resources:
Summary of confirmed impact:
Unknowns and evidence limitations:
Timeline with evidence references:
Trigger:
Failure mechanism:
Contributing factors:
Controls that worked and controls missing:
Actions taken and residual risk:
Safety invariants to guarantee:
Preventive test cases and execution locations:
Actions / owners / due dates / acceptance criteria:
Verification results, versions, and configs used:
Next effectiveness review date:
```

Example concrete action:

> In the next release, the reporting API team will add tenant checks to both export job creation and file download. Complete when IR-011-03 and IR-011-04 fail on the old state in an isolated environment, pass on the fixed build, while IR-011-01 still succeeds. Results saved alongside tested API version and realm config.

Another action can address the role model with a separate owner. Clear ownership avoids fixing one layer while leaving another unaddressed.

## 11. Evaluating Effectiveness Post-Deployment

Track metrics tied to the incident mechanism, such as:

- Share of sensitive access paths covered by matching allow and deny tests.
- Time from sample behavior occurrence to alerts containing investigative context.
- Actual time to block access by each session and token type.
- Ratio of accepted-complete actions vs. overdue actions.
- Count of configuration checks or end-to-end tests catching similar faults pre-deploy.

Do not use test counts or report page counts as primary metrics. One negative test verifying a true trust boundary can outweigh many identical happy-path login tests.

Seeing no recurrence over a short period does not prove the root cause is gone. Combine reproduction outcomes, post-fix test results, live deployment state, and sufficiently representative monitoring signals.

## 12. Knowledge Self-Check

1. Why is “the new proxy broke login” an insufficient description to close a root-cause review?
2. In a cross-tenant privilege-escalation incident, how do tests at Keycloak differ from tests at the API?
3. Why must both old tokens and new tokens be tested after removing a role?
4. Is a single test returning 403 enough to prove report exporting is completely blocked?
5. How do you confirm a newly added test can actually detect the old bug?
6. When logs are missing, how should conclusion scope be phrased so “not observed” is not turned into “did not happen”?

After this lesson, learners should be able to build a clear traceability chain: **evidence → failure mechanism → safety invariant → remediation action → test case → acceptance result**. This chain turns incident-response experience into sustainable preventive capability across Keycloak operations.
