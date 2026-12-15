# Dynamic application testing

## 1. Objectives and scope

Dynamic application testing is the activity of observing and interacting with a running application to evaluate security behavior from accessible interfaces. In security contexts, DAST generally refers to dynamic testing techniques and tools operating through application interfaces without relying entirely on source code analysis.

DAST can uncover issues that only manifest when the application, configuration, proxies, identities, and data work together. However, tools only evaluate behaviors they actually reach and test. A report with zero findings does not prove the entire application is secure.

In the **Secure development** chapter, this lesson focuses on translating information security objectives and threat models into concrete, measurable, verifiable DAST requirements. Scope covers authentication, authorization, data, logging, business state, availability, and recovery, while linking results to risks, architecture, and release decisions.

After this lesson, learners will be able to:

- Determine which requirements DAST should verify and which limitations must be disclosed.
- Define target scope, identities, data, and business flows.
- Distinguish discovered surface from controls actually tested.
- Design evidence sufficient to confirm findings without exposing sensitive data.
- Embed DAST into the development lifecycle with clear handling, retesting, and reporting criteria.

System names, thresholds, and scenarios in this lesson are learning examples. They must be adapted to actual risk, environment, and tool capabilities.

## 2. Which questions can DAST answer?

### 2.1. Position within verification activities

| Activity | Primary inputs | What can be evaluated | Limitations to recognize |
| --- | --- | --- | --- |
| Design review | Data flows, architecture, requirements | Decisions and trust boundaries | Does not prove runtime executes accurately |
| Static analysis | In-scope code and configs | Certain bug patterns and code data flows | May lack deployment context |
| DAST | Running application, requests, and responses | Observable behavior through interfaces | Depends on reachability and state control |
| Informed security testing | Architecture, accounts, and proper access | Deep risk-driven scenarios | Requires explicit scenarios and evidence |
| Deployment checks | Networking, proxies, permissions, and credentials | Effective environmental controls | Does not replace testing all app flows |
| Recovery drills | Systems, runbooks, and failure scenarios | Recoverability and invariant preservation | Not covered by an HTTP scan alone |

Teams may use different terms for manual or informed dynamic testing. What must be agreed is the method, scope, and verified requirements rather than merely writing "ran DAST."

### 2.2. Distinguishing automated detection from business-logic testing

A scanner can detect anomalous responses, reflected data, or improper communication settings. It usually cannot fully understand on its own:

- Which orders this specific user is permitted to read.
- Whether a refund action can be executed twice.
- Which tenant owns an exported file.
- Whether revoked permissions must halt a pending job.
- Whether a state transition violates business rules.

Therefore, DAST requirements should combine automated discovery with contextual scenarios, especially for authorization and multi-step behaviors.

### 2.3. Never treat tool completion as a security conclusion

A run can finish normally yet:

- Fail to log in successfully.
- Scan only the login page.
- Miss APIs unlinked in the UI.
- Fail to create prerequisite objects to reach sensitive steps.
- Get blocked by a proxy before reaching the app.
- Lack support for a protocol or interaction style.
- Run against a configuration differing from the planned release.

One must prove test paths reached the exact controls being evaluated and disclose uninspected areas.

## 3. From threat model to test contract

### 3.1. Starting from assets and invariants

Suppose a multi-tenant platform has an order management API, a refund request flow, and a data export feature. Invariants include:

- Users access only objects within their granted scope.
- Tenants cannot be self-asserted via client-declared attributes.
- Inputs must not alter query or command semantics outside design.
- Authentication or authorization failures produce no business side effects.
- Repeated requests do not create extra effects beyond rules.
- Secrets and sensitive data are not returned or logged outside policy.
- Tested flows continue obeying resource limits.

From there, select targets and testing methods. Never start by enabling every tool option and deriving requirements from whatever the tool happens to find.

### 3.2. Which fields does a DAST requirement need?

| Attribute | Content to specify |
| --- | --- |
| ID and risk | Which invariant needs verification; which scenario could violate it |
| Target | Application build, environment, endpoints, or flows |
| Identity | Caller, role, tenant, and session state |
| Initial conditions | Required data, job states, and feature flags |
| Action | Which requests or interaction sequences are executed |
| Expected outcome | Permitted responses, data state, and side effects |
| Limits | Scope, rate, duration, object count, and stop conditions |
| Evidence | Filtered requests, audits, markers, or state checks |
| Owner | Who designs, resolves findings, and re-verifies |

Example:

> **DAST-AUTHZ-01:** For a user belonging to Tenant A, replacing an order ID in a read or update request with a synthetic order ID from Tenant B must be rejected per API contract. No Tenant B data may be returned and no modifications may occur on that object. The test must confirm both the response and server-side state.

HTTP 403 or 404 may fit depending on the chosen contract, yet response status alone is insufficient. If the request created side effects before returning an error, the requirement is still violated.

### 3.3. Initial risk matrix

| Risk | Test scenario | Required evidence |
| --- | --- | --- |
| Cross-tenant access | Swap object IDs across two test tenants | Zero unauthorized data or modifications |
| Excessive functional privileges | Read-only role invokes write operations | Rejected at appropriate enforcement point |
| Input alters processing semantics | Send input variants tailored for test environment | Creates no queries or effects outside controlled data |
| XSS | Submit test markers through input and render paths | Display context handled safely; zero unexpected execution |
| SSRF | URL input points to test collector | Only policy-permitted targets are reachable |
| Duplicate requests or races | Repeat actions or execute concurrently at approved levels | State invariants and idempotency preserved |
| Data leakage | Induce controlled errors and inspect responses, logs | Zero secrets or out-of-contract data exposed |
| Resource abuse | Increase input within test bounds | Controlled limits and responses |

All scenarios must use authorized test assets, data, and infrastructure. SSRF tests do not need to access real cloud metadata endpoints or out-of-scope internal systems to produce evidence.

## 4. Defining run scope and boundaries

### 4.1. Scope must be enforceable

A hostname alone does not define scope. Specify:

- Allowed schemes, hostnames, ports, and paths.
- Supported APIs, protocols, or flows.
- Target environment and application revision.
- Test identities, tenants, and datasets.
- Endpoints or operations excluded from the run.
- Permitted callback, email, payment, and storage destinations.
- Budgets for requests, concurrency, data, and duration.
- Monitors, stop mechanisms, and data cleanup plans.

> **DAST-SCOPE-01:** Orchestrators must constrain interactions to defined targets and actions. Redirects, discovered links, or URLs inside content must not automatically expand test scope.

Do not constrain only the scanner. The target application itself may send emails, create transactions, or call external systems on request. Test environment networking and configuration must also limit outbound side effects.

### 4.2. Reference test environment architecture

```mermaid
flowchart LR
    T["Test orchestrator"] --> S["Scope and budget controls"]
    S --> R["Runner or test browser"]
    R --> P["In-scope proxy or gateway"]
    P --> A["Application at defined revision"]
    A --> D["Multi-tenant synthetic data"]
    A --> Q["Test queue and workers"]
    Q --> D
    A --> E["Mocked or sandboxed dependencies"]
    A --> C["Controlled callback collector"]
    A --> L["Filtered audit and logs"]
    T --> O["Side-effect monitor and stop conditions"]
    O --> L
```

The model must match the deployment path being verified. An environment whose proxy differs from production yields evidence only within that scope; it does not prove production policies are right.

### 4.3. Distinguishing perimeter controls from application controls

If a WAF blocks a request, you can conclude the tested path was blocked at that layer. Never conclude the application safely handles that input if the request never reached the application.

Depending on risk, you may need:

- Testing through an equivalent deployment perimeter path.
- Testing the application layer separately in a controlled isolated environment.
- Correlating results to identify which layer enforces the requirement.

Never disable real production protections just to raise finding counts. Every environment variant and test purpose must be clearly documented.

### 4.4. Controlling unintended side effects

Flows requiring care include initiating payments, sending emails/SMS, deleting accounts, changing passwords, revoking privileges, and background tasks. In test environments, use controlled accounts and sinks.

Never assume GET is always harmless or only POST mutates state. Actual behavior and endpoint contracts are the basis.

Before starting a run, confirm the ability to halt runners, cancel background tasks appropriately, and restore test data. Stopping HTTP requests does not automatically cancel queued jobs.

## 5. Identities, sessions, and initial conditions

### 5.1. Designing purposeful account sets

Example identity set:

| Identity | Role | Purpose |
| --- | --- | --- |
| Anonymous | Unauthenticated | Test public surface and authentication requirements |
| Tenant A reader | Read-only in Tenant A | Test functional and object permissions |
| Tenant A operator | Authorized within scope | Seed data and test legitimate paths |
| Tenant B operator | Different tenant | Test tenant isolation |
| Disabled or revoked user | No longer holds valid privileges | Test session lifecycle and revocation |
| Scoped ops account | Only granted functions | Test administrative surface within scope |

Never use a single admin account for the entire scan and claim authorization was tested. Over-privileged accounts hide boundaries that need evaluation.

### 5.2. Verifying login truly succeeded

> **DAST-SESSION-01:** Runners must verify authentication status and identity context before and during authenticated scenarios. Lost sessions or wrong roles/tenants must record as missing coverage or execution errors, never as zero findings.

An HTTP 200 might be the login page. Use a proper indicator, such as an allowed identity endpoint or test-environment evidence showing the exact principal is calling.

Different roles need isolated sessions, cookie jars, tokens, and browser data. Never let one account's cache make another test appear to succeed.

Automated login mechanisms must obey the test environment's identity model. Never build MFA bypasses or shared production secrets solely for scanner convenience.

### 5.3. Managing the tool's own credentials

Test credentials require least privilege, appropriate lifetimes, and controlled provisioning. Reports, command histories, config files, and traces must not retain raw tokens or cookies.

When producing reproducible requests, replace secrets with placeholders or references to valid provisioning sources. Finding handlers receive only needed data, not automatically every runner credential.

### 5.4. Preparing business state

A job completion endpoint cannot be meaningfully tested unless a job exists in the right state. Specify fixtures, ownership, and setup steps.

For multi-step flows, preserve:

- Object and tenant bindings.
- Anti-CSRF tokens if applicable.
- Idempotency keys or correlation IDs per contract.
- Pre- and post-operation object states.
- Cleanup or restoration mechanisms for test data.

If the tool cannot get past a step, report the flow as uncovered instead of repeatedly scanning the initial screen.

## 6. Coverage requires a denominator

### 6.1. Discovery does not equal testing

Distinguish:

- Paths listed in documentation.
- Paths discovered by the tool.
- Requests sent.
- Requests reaching the target handler or state to test.
- Specific controls evaluated with an appropriate oracle.

An oracle is the basis distinguishing right from wrong behavior, such as object state, an audit event, or a controlled test marker. It is not merely checking if a response contains a string.

### 6.2. Defining coverage units

A unit can be a combination of operation, identity, and state, such as:

```text
HTTP method + route pattern + role/tenant context + workflow state
```

For GraphQL, WebSockets, or other protocols, model operations appropriately. A single shared URL may multiplex many business capabilities, so URL counts do not reflect true coverage.

> **DAST-COVER-01:** Reports must reconcile a versioned operation inventory against validly executed scenarios, listing unreachable, unsupported, or data-blocked items. Request counts must never substitute for control coverage.

For example, calling 100% of routes does not prove 100% of authorization checks were exercised, as each route may require multiple roles and object states.

### 6.3. Targeting by risk

A project might require every export and refund operation in change scope to have authorized, unauthorized, cross-tenant, and dependency-failure scenarios. That is a clearer coverage requirement than "scan for at least one hour."

Testing every combination of every attribute is unnecessary. Identify combinations upholding security invariants, risky branches, and unverified areas.

When a disabled feature flag makes a flow unreachable, that is a limitation of the run. Do not infer the branch will be safe once enabled later.

## 7. Scenario design and conclusion basis

### 7.1. Testing functional and object permissions

A useful scenario set for an order update endpoint includes:

1. Authorized subject updates a permitted object.
2. Same-tenant subject with read-only permissions.
3. Different-tenant subject using an existing object ID in test data.
4. Missing or expired credentials.
5. Client adds unauthorized permission, owner, or tenant fields.
6. Retry after permissions are revoked per policy.

Expected outcomes must cover data and side effects, not just responses. Use verification queries from fixture services, audits, or controlled observability views in the test environment.

If updates flow via a queue, HTTP responses are inconclusive. Track the job to an appropriate state and verify effects within the design's defined observation window.

Seeing no change after a few milliseconds does not prove an async task will not execute later. Reports must state the observation scope and durable state evidence.

### 7.2. Input testing must distinguish signals from proof

Input variants can provoke errors, latency, or reflected content. Analyze those signals before concluding:

- HTTP 500 does not automatically prove injection.
- Reflected strings do not automatically prove XSS.
- Response-time shifts may stem from load or caches.
- Callbacks to a collector may be legitimate behavior of an allowed feature.

Define an oracle for each test type. For instance, an XSS test in a controlled browser can use a harmless signal confirming execution outside permitted context. No destructive data or actions are needed.

For query testing, use synthetic data and controlled observation to determine whether input altered processing semantics outside the contract. Never extract real data or corrupt structures to boost certainty.

### 7.3. Testing SSRF and out-of-band interactions

If the app processes URLs, a tester-controlled collector with per-scenario correlation IDs may be needed.

Requirements must specify permitted vs. blocked targets in the test environment. A collector receiving a request only yields meaningful evidence when tied to the exact test and target policy.

Restrict the target application's egress as well. Runner network limits do not prevent the app from taking input and calling another address.

Never use real cloud metadata endpoints or out-of-scope services as "test targets." Simulate restricted target zones inside authorized test infrastructure.

### 7.4. Browser flows, sessions, and CSRF

Some requirements depend on browser behavior and cannot be verified with a plain HTTP client:

- Are cookies sent in the relevant context?
- Can another origin read data under the effective policy?
- Are actions with auto-attached credentials protected against request forgery?
- How do logout or revocation affect new and existing sessions?
- In what context is data rendered?

CORS does not replace authorization; a missing protective header also needs context before determining impact. Auto-sent cookies vs. client-attached bearer tokens carry differences that scenarios must reflect.

If an external identity provider exists, scope may permit runners to execute login flows without allowing fuzzing or scanning of the identity system itself. Separate these two permissions.

### 7.5. State, idempotency, and concurrency

Example requirement:

> **DAST-STATE-01:** Under a scenario of two concurrent requests for the same logical operation per idempotency contract, the system must not create effects exceeding permitted counts. Evidence must reconcile durable state and calls to test dependent services.

Scenarios require specific request counts, concurrency, and data. Never turn race testing into unbounded load generation.

Identical or differing responses do not prove duplicate effects. Observe business outcomes and limits on dependent services.

## 8. Orchestrating runs and protecting test environments

### 8.1. A reference workflow

```text
runDynamicSecurityTests(plan):
    requireApprovedScopeAndTargetRevision(plan)
    verifyTestDataAndDependencyIsolation(plan)
    establishMonitoringAndStopConditions(plan)

    inventory = loadVersionedOperationInventory()
    identities = acquireScopedTestIdentities()
    validateIdentityContexts(identities)

    for scenario in prioritizedApplicableScenarios(plan):
        enforceScopeAndRequestBudget(scenario)
        prepareKnownBusinessState(scenario)
        verifyRequiredSessionIsStillValid(scenario)
        executeControlledInteractions(scenario)
        observeResponsesAndPermittedServerEvidence(scenario)
        classifyResultWithCoverageStatus(scenario)

    sanitizeAndStoreEvidence()
    cleanupOrQuarantineTestArtifactsAccordingToPlan()
    reportFindingsCoverageAndExecutionFailures()
```

Pseudocode describes responsibilities, not built-in scanner APIs. Having steps in a script does not prove they enforce properly; test out-of-scope blocking and stop conditions.

### 8.2. Budgets and stop conditions

An environment test plan might specify:

| Metric | Illustrative limit | Behavior on limit |
| --- | --- | --- |
| Runner throughput | Max 10 requests/second | Throttle or wait within budget |
| In-flight requests | Max 2 concurrent requests, unless scenario specifies | Do not auto-increase concurrency |
| Active interaction time | Max 45 minutes | Stop new probes and summarize unrun items |
| Job or object count | Per prepared data quota | Stop before exceeding scope |
| Environment health | Health metrics cross approved threshold | Pause or halt per plan |
| Out-of-scope call detected | Any confirmed interaction | Halt relevant branch and investigate |

Numbers are examples only. Actual limits depend on environment capacity and test types.

Health checks should use meaningful signals, such as normal baseline requests failing or latency spiking above bounds, rather than treating every 4xx from input fuzzing as an environment outage.

When hitting rate limits, runners must obey backoff, retry headers if present, and overall budgets. Never retry infinitely or multiply source IPs to evade limits.

### 8.3. Recovery and data cleanup

Use correlation IDs or test-data namespaces to locate created artifacts. Cleanup must avoid touching out-of-scope data.

For running jobs, stopping the scanner does not cancel them. Plans must state whether to retain, cancel, await completion, or quarantine results.

When a finding needs investigation, retain minimal evidence before cleanup. Never wipe the entire environment and lose the ability to verify an unresolved finding.

Snapshot restores can help, yet queues, storage, emails, and dependent services must be considered. Restoring a database alone does not undo all external effects.

## 9. Evidence, triage, and finding verification

### 9.1. Reproducible finding records

A record should contain:

- Finding ID, related requirements, and risks.
- Build, config revision, and environment.
- Tool, test suite, or scenario used.
- Logical identity, role, and tenant without exposing credentials.
- Data preconditions and setup steps.
- Filtered requests/responses and side-effect evidence.
- Expected result, observed result, and conclusion limits.
- Timestamp, correlation ID, confidence, and priority.
- Remediation owner and retest criteria.

Report data must be classified with restricted read access. Requests may contain PII, tokens, cookies, or credential values. Screenshots, browser traces, and attachments must be handled similarly.

> **DAST-EVID-01:** Evidence must suffice to verify the scenario within permitted scope without leaking credentials or sensitive data outside policy. Shared copies and reproduction requests must be suitably filtered.

### 9.2. Classifying a result

Distinguish:

- Confirmed finding.
- Signal needing verification.
- Evidenced false positive.
- Inconclusive due to missing data or environment errors.
- Scenario passed within tested scope.
- Scenario unrun or unreachable.

"Not reproducible" does not automatically mean false positive. Session, timing, data, delayed callback, or revision differences may explain it.

Similarly, a scanner stopping reporting after a rule change does not prove the application was fixed.

### 9.3. Verifying by impact and root cause

For example, a cross-tenant access finding must clarify:

- Did the object ID truly belong to another tenant in the fixture?
- Did the calling identity hold the exact restricted permissions?
- Was the returned data genuinely that object's content?
- Did another account's cache or session skew the test?
- Which decision layer did the request reach?
- Were there side effects or data outside the response?

These questions prevent both false positives and missed flaws. Severity must consider data, exploitation conditions, scope, and business impact; tool scores are only one input.

Multiple endpoints sharing a root cause can be grouped, yet fix and retest criteria must cover all affected targets. Never close an entire group just because one route was fixed.

### 9.4. Illustrative finding example

> **F-DAST-04 — Read-only role can create data export requests.** In the test environment on the recorded build, Tenant A's reader identity submits a create-export-job operation for Tenant A. The permission contract denies exports to this role. The API returns accepted status and a downloadable job appears later. Evidence must include identity context, filtered request, corresponding job, and state checks rather than a single success response.

This finding is a learning scenario. It shows a functional authorization flaw need not cross tenants to violate requirements.

Fix criteria are blocking unauthorized operations and side effects across relevant paths while keeping legitimate paths working.

## 10. Requirement, verification, and release decision matrix

### 10.1. Traceability matrix

| ID | Primary risk | Enforcement or test point | Typical acceptance criteria |
| --- | --- | --- | --- |
| DAST-SCOPE-01 | Out-of-scope interaction | Orchestrator, redirects, and target environment | Out-of-scope URLs not scanned; side effects bounded |
| DAST-SESSION-01 | Scanning as wrong identity yet reporting pass | Session management and identity oracle | Lost session records missing coverage, not zero findings |
| DAST-COVER-01 | Missed flows or roles | Operation inventory and reports | Every critical item has valid scenarios or explicit gaps |
| DAST-AUTHZ-01 | Cross-tenant object access | API and server-side evidence | No unauthorized data returned or object mutated |
| DAST-FUNC-01 | Role exceeds functional permissions | Permission matrix and functional scenarios | Read-only role creates no prohibited jobs, transactions, or effects |
| DAST-INPUT-01 | Input alters processing semantics | Input scenarios and contextual oracles | Zero out-of-contract behavior on controlled test data |
| DAST-STATE-01 | Duplicate effects or invalid transitions | Multi-step flows and durable checks | Repeated or concurrent requests preserve business invariants |
| DAST-DATA-01 | Data exposure via errors or observability | Responses, logs, and tracing | Zero sensitive data outside allowed fields |
| DAST-EVID-01 | Reports leak credentials | Evidence store and sharing workflow | Test tokens, cookies, and secrets omitted from shared copies |
| DAST-RETEST-01 | Closing findings without sufficient fix | Retesting on defined build | Original scenario and related paths pass; legitimate paths still work |

Additional IDs must be written as full project requirements with owners, scope, limits, and evidence. The table does not replace detailed behavioral specifications.

### 10.2. Release criteria must separate run quality

A verification gate may separately assess:

1. Was the run valid: right target, revision, identities, data, and controls?
2. Were mandatory scenarios executed with evidence?
3. Do findings violate release policy?
4. How are inconclusive items and residual risks handled?
5. Are exceptions within scope, authority, and expiration?

An infrastructure-failed run with zero findings must never pass. A technically complete report that skipped all sensitive flows also fails coverage requirements.

### 10.3. Old findings are not automatically exempted

Finding baselines can spot new issues, yet pre-existing issues may still violate current policy.

Never automatically ignore all old findings or all low-confidence findings. Potentially high-impact signals may require verification before deciding for the relevant scope.

Risk acceptance must specify target, impact, rationale, compensating controls, authorized approver, and review deadline. A tool having a suppress button does not constitute a risk-acceptance decision.

### 10.4. Retesting after fixes

> **DAST-RETEST-01:** Findings close per defined criteria only when retesting on the exact build shows the violating scenario no longer succeeds within relevant scope while legitimate behavior continues meeting the contract.

Test both the original scenario and variants sharing the root cause, such as alternate routes, methods, or equivalent roles. Record the retested build and policy.

If only a proxy block was added, reports must state the fixed layer and assurance scope. Do not describe it as an application authorization logic fix without that evidence.

## 11. Embedding DAST in the development lifecycle

### 11.1. Requirements and design phases

From the threat model, identify observable invariants and needed environments. Design synthetic data generation, correlation IDs, and suitable oracles without exposing extra sensitive data.

If a requirement cannot be verified via interfaces, pick alternate evidence instead of forcing DAST to answer. For example, key management, backups, or build provenance require separate reviews and tests.

### 11.2. During development and CI/CD

Run focused scenario suites on sensitive changes and broader suites at appropriate milestones. Scope should follow risk and changed surfaces, not just scan duration.

Keep plans, inventories, and fixture data versioned. Separate test configs from credentials; permission to run tools should not automatically grant permission to read all reports.

Quick checks aid early feedback. A small passing subset must not be presented as verification of the entire application.

### 11.3. Pre-release and operations

Before release, bind results to the exact artifact and configuration intended for deployment, noting test-environment discrepancies. Networking or effective-permission requirements need supplementary deployment evidence.

If testing against a serving environment is part of the plan, require dedicated scope, rate, data, and monitoring. Permission to test in isolation does not carry over to production.

After changing identity sources, proxies, business flows, roles, feature flags, or APIs, re-evaluate scenarios and tool reachability. A scanner still exiting cleanly may have lost coverage after a login change.

### 11.4. Measuring effectiveness

Useful metrics include:

- Rate of critical risk scenarios validly executed.
- Number of flows or identity combinations missing evidence.
- Verification and remediation times by impact tier.
- Rate of findings retested across proper scope.
- Runs with wrong session, wrong target, or missing data.
- Overdue exceptions.
- Traceability from requirements to evidence.

Payload counts, request counts, or run hours should not be sole quality metrics. One contextual authorization test can yield more vital evidence than thousands of requests never reaching protected flows.

## 12. Applied exercise

A platform has an invoice management API, an export job, and a notification feature. The dev team proposes scanning from the homepage with one admin account for one hour and approving release if there are no critical alerts.

Build an alternative plan covering:

1. Assets, invariants, and six critical risk scenarios.
2. Target scope, revision, data, and test dependent services.
3. Identity set covering at least two tenants and distinct roles.
4. Operation inventory by role and business state.
5. Eight requirements with IDs, oracles, acceptance criteria, and test limits.
6. How to verify sessions stayed valid and flows were genuinely reached.
7. Budgets, stop conditions, background task handling, and data cleanup.
8. Credential-filtered finding template and retesting plan.
9. Release criteria distinguishing findings, execution errors, and uncovered items.

The plan must explain what is being verified, what evidence separates right from wrong, and why conclusions apply only to tested scope. When answers tie to risks, architecture, and measurable behavior, dynamic application testing becomes a traceable part of security requirements in the development lifecycle.
