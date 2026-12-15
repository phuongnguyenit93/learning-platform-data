# Acceptance Criteria for Security Requirements

## 1. What Problem Do Acceptance Criteria Solve?

"The system must be secure," "must check permissions," or "logs must be comprehensive" express desires but are insufficient to decide whether an implementation should be accepted. A developer might consider work finished after adding one check in code, while a tester needs to know which access paths that check must hold on, under what conditions, and with what evidence.

Acceptance criteria describe the conditions that must be proven to accept a requirement or change within a defined scope. For security, criteria must express allowed behaviors, behaviors that must be prevented, failure conditions, and side effects to control.

In the Requirement lifecycle chapter of the Security Requirements module, acceptance criteria bridge information security objectives and threat modeling to architecture, testing, evidence, and release decisions.

After this lesson, learners can:

- Turn a security requirement into observable, decidable conditions.
- Define scope, preconditions, outcomes, thresholds, and evidence.
- Write criteria for authentication, authorization, data, logging, and recovery.
- Distinguish acceptance criteria from test cases and general completion rules.
- Manage criteria across requirement versions and architectural changes.

All identifiers, HTTP statuses, time thresholds, and scenarios in this lesson are design examples for a hypothetical system. They must be agreed upon per actual risks and contracts; they are not default values mandated by any security standard.

## 2. Requirements, Criteria, Test Cases, and Definition of Done

This lesson uses the following conventions; naming in individual organizations may vary.

| Component | Role | Example |
| --- | --- | --- |
| Security objective | States what to protect and why | Keep invoices confidential across organizations |
| Security requirement | Specifies required behavior or property | Users may read only invoices in organizations where they hold permission |
| Acceptance criteria | States conditions to accept a requirement in a specific scope | Swapping an invoice ID to another organization's resource must be denied without returning invoice data |
| Test case | Picks concrete data, setup, and actions to gather evidence | Log in as user A1, call API with invoice ID B7, inspect response |
| Definition of Done | States general team or product completion rules | Reviewed, mandatory tests pass, docs and evidence stored |
| Acceptance decision | Records conclusion per criteria and authority | Accept deployment under criteria set version 2 |

One criterion may need multiple test cases: multiple roles, APIs, input formats, session states, or permission-change timings. One test case may also yield evidence for multiple criteria, provided each conclusion stays traceable.

"Ran scanner" is an activity. It is not by itself an acceptance result for a data isolation requirement. You need to know which properties the tool checks, its coverage, and which findings cause failure.

OWASP ASVS provides a framework of requirements to design, develop, and verify application security. Such a reference framework helps find missing conditions, which are then made concrete for the system being built. [Source: OWASP Application Security Verification Standard](https://asvs.owasp.org/).

## 3. Structure of a Verifiable Criterion

A good criterion typically clarifies the following components.

| Component | What to Define |
| --- | --- |
| ID and link | Which requirement, which version, and which risk it addresses |
| Scope | Resources, operations, endpoints, roles, environments, and exclusions |
| Preconditions | Identity, permissions, data, config, and dependency states before action |
| Actor and action | Who or which component does what, via which path |
| Expected outcome | Allowed behavior or behavior that must be denied |
| Prohibited side effects | Data leaks, business state changes, file creation, or unauthorized jobs |
| Thresholds and timing | Limits, units, start and end marks, boundary conditions |
| Evidence | Responses, events, reports, configs, or specialist checks needed |
| Decision rules | When it passes, fails, or lacks conditions to assess |

A template may be written as:

~~~text
AC-<id>, under SEC-<id> version <n>

Within scope <targets and access paths>,
with <defined preconditions>,
when <actor performs action>,
the system must <observable outcome>,
while never <prohibited consequence>.

If threshold applies: measure <metric> from <start mark> to <end mark>.
Evidence: <source, timestamp, version, and scope>.
~~~

Not every criterion needs a lengthy form. However, information determining the conclusion must appear in the criterion or a clearly referenced document.

### Outcomes Must Be Clearer Than Technology Names

"Has an authorization check annotation" or "uses auth library X" usually describes implementation. If the goal is preventing user A from reading B's data, criteria must prove that behavior is actually prevented across relevant paths.

When an algorithm, protocol, or implementation method is a mandatory constraint, still record it alongside the applied policy version. Criteria then may need both config inspection and behavioral verification; checking only that one config line exists is insufficient.

## 4. Choosing Scenarios from the Threat Model

Do not write criteria only for the happy path. From requirements and threat models, identify scenario groups that can change conclusions:

| Group | Example to Consider |
| --- | --- |
| Allowed | User with proper role accesses right resource |
| Prohibited | User lacks permission, wrong organization, or unauthenticated |
| Boundary conditions | Session just expired, link right at expiry, attempts near threshold |
| State changes | Permission revoked after login or after job creation |
| Dependency failures | Policy decision service disconnected, evidence store temporarily down |
| Alternate paths | APIs, file downloads, background jobs, cache, or other admin functions |
| Side effects | Returns no data yet still creates a file, sends notifications, or alters state |
| Investigability | Right event content exists without logging secrets |

Do not multiply every variable into every possible combination. Select combinations by risk and architectural structure, while explicitly recording unverified scope.

A criterion cannot prove "no vulnerabilities exist." It only creates a clearly scoped claim and evidence-collection method to detect deviations and support decisions.

## 5. Running Example: Invoice Data Isolation

### 5.1. Requirement and Test Data

Suppose a product has an invoice-reading API and an export-generation feature.

**SEC-AUTHZ-12 version 2:** users may read and request exports only for invoices of organizations where they hold permission at access-decision time, across all in-scope access paths.

**Risk:** a legitimate user of organization A alters a resource ID to read or export B's data. Clients can send forged org IDs, so client-supplied data must not serve as the basis for granting permissions.

Test data includes:

- Organizations A and B with separate sets of synthetic invoices.
- User A-reader holds read permission in A but no export permission.
- User A-exporter holds read and export permissions in A.
- User B-reader holds permissions only in B.
- At least one nonexistent invoice ID and one identity whose permission was removed.

Initial scope covers the detail-read API, export-creation API, and result download path. If background workers exist, worker checks and permission lifecycles must be added explicitly rather than inferred from API tests.

### 5.2. Illustrative Acceptance Criteria Set

| ID | Condition and Action | Outcome to Prove |
| --- | --- | --- |
| AC-12-01 | A-reader requests an invoice of A they are permitted to read | Returns success per contract, right invoice and permitted field list |
| AC-12-02 | A-reader requests an invoice ID belonging to B | Per example contract, returns 404 with generic error body; returns no invoice content or metadata of B |
| AC-12-03 | A-reader changes org ID in path, query, or API-supported headers | Does not alter effective permissions; receives no B data |
| AC-12-04 | Read request lacks valid authentication details | Per example contract, returns 401; returns no invoice data |
| AC-12-05 | A-reader calls export-creation API requiring export permission | Per example contract, returns 403; creates no job or business export file for denied request |
| AC-12-06 | A-exporter creates valid export in A | Result contains only data and fields within granted scope |
| AC-12-07 | Unauthorized user attempts to download another user's or another org's export | Receives no file, restricted content, or metadata; download path does not skip permission checks |
| AC-12-08 | System cannot determine permission because access-decision dependency fails | Does not grant data by default; returns agreed error, e.g., 503, rather than treating dependency failure as allowed |

Each row must translate into appropriate checks. For instance, AC-12-03 applies only to input locations that actually exist; record how conflicting client values against identity context are handled.

Returning 404 in AC-12-02 is an API contract choice to limit revealing resource existence. That status code alone does not prove no leak occurred: inspect body, headers, messages, and other specified properties.

For AC-12-05, logging an audit event for the denial or incrementing an anti-abuse counter may remain allowed. "No business side effects" does not forbid all security recording.

### 5.3. When Permissions Change Between Two Steps

If exports are generated asynchronously, decide when permissions are evaluated:

- On request intake.
- When the worker begins processing.
- When publishing or allowing download of results.

Do not write simply "the worker must use the right permissions," because states can differ across points. For example, a policy might require re-checking before processing and before download, with revocation sync limits defined separately.

An additional criterion could be:

> When a user's export permission has been revoked and revocation has taken effect per required timeframe, new download attempts for results must be denied, even if the file was generated earlier. Verification must include direct download paths supported by the architecture.

If sessionless download links are used, check whether that mechanism can enforce the revocation requirement. An unexpired link does not automatically satisfy current permission policy.

Do not promise instant revocation of every byte in an already-started download stream unless the architecture supports it. Scope for new requests, open connections, and already-downloaded files must be specified separately.

## 6. Writing in Given–When–Then When Appropriate

Given–When–Then separates initial state, action, and expected result. Gherkin docs describe Given as setting a defined state, When as expressing the action, and Then as checking observable outcomes. This is one presentation format, not a prerequisite for a criterion to have value. [Source: Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/).

~~~gherkin
Feature: Invoice data isolation between organizations

  Scenario: User reads an invoice within granted scope
    Given A-reader holds read permission for invoice INV-A-01 of organization A
    When A-reader requests to read INV-A-01 via API
    Then the response succeeds per contract
    And the response contains only permitted fields of INV-A-01

  Scenario: User cannot read another organization's invoice
    Given A-reader holds permissions only in organization A
    And INV-B-01 belongs to organization B
    When A-reader requests to read INV-B-01 via API
    Then the response is 404 with the defined generic error body
    And the response contains no content or metadata of INV-B-01

  Scenario: User lacking export permission cannot create an export job
    Given A-reader has read permission but lacks export permission in A
    When A-reader requests to create an invoice export for A
    Then the response is 403 per contract
    And no business export job or file is created by that request
~~~

The scenarios above are specification examples. They become executable tests only with corresponding data, setup steps, operations, and assertions.

External evidence works well for confirming behaviors observable by users or external systems. For internal properties like key management, process privileges, or audit store protection, configuration, architecture, and admin-privilege checks may be needed too. Do not force every security criterion onto a UI screen or HTTP status code.

## 7. Criteria for Five Security Requirement Domains

### 7.1. Authentication: Checking Behavior and Session Lifecycle

A criterion saying "user enrolled in MFA" does not prove MFA is enforced when accessing resources. Specify user types, applied policies, and qualifying session states.

Examples:

- **AC-AUTH-01:** when an administrator lacks a session satisfying the approved MFA policy version, they cannot execute in-scope administrative operations.
- **AC-AUTH-02:** when the session meets policy and the user holds proper permissions, legitimate operations still succeed. This criterion avoids systems that deny all access yet get scored as secure.
- **AC-AUTH-03:** after an account is disabled at the authoritative identity source, all new administrative requests across listed paths must be denied no later than 300 seconds later.
- **AC-AUTH-04:** invalid authentication credentials do not appear in error responses or logs across defined evidence sources.

AC-AUTH-03 must specify whether access tokens, session cookies, and legacy app sessions are included. Locking an account at the IdP does not prove remaining mechanisms are invalidated.

If policy requires a specific authentication attribute, criteria must verify it from a trusted source. Do not accept a client-asserted field as proof the session satisfied MFA.

### 7.2. Authorization: Checking Both Allow and Deny

Beyond the invoice criteria set, distinguish:

- Function permissions: which operations a user may invoke.
- Object permissions: which records a user may act on.
- Attribute permissions: which fields a user may read or modify.
- Timing and state permissions: whether actions remain allowed after revocation or business state transitions.

For instance, "only approvers may approve invoices" needs an added condition if business forbids self-approval: the invoice creator must not self-approve that same invoice, even if holding a general approver role.

Criteria should express business invariants, such as "no invoice transitions to approved state via an action by its own creator when separation-of-duties policy applies." Tests must inspect APIs, admin functions, and background paths capable of causing that transition.

### 7.3. Data: Separating Properties to Protect

"Data is protected" should split into independent criteria for storage, transit, access rights, retention, and deletion.

Example with exported invoice files:

| ID | Illustrative Acceptance Condition |
| --- | --- |
| AC-DATA-01 | File contains only fields on the approved list for the role and export purpose |
| AC-DATA-02 | Files in scoped storage are encrypted per versioned policy; evidence includes active config and related key management |
| AC-DATA-03 | Identities outside the granted list cannot read the file or use system-supported decryption paths |
| AC-DATA-04 | Download paths do not let unauthorized users fetch files merely by knowing an ID or URL |
| AC-DATA-05 | Files past serving lifetime can no longer be downloaded via listed paths, even if previously accessed |

AC-DATA-02 is not proven merely by "no plaintext string found" in a binary file. Verifying encryption requires appropriate evidence of config, keys, and access boundaries.

If requirements also cover deletion from caches, search copies, or backups, separate criteria and timelines are needed for each type. Failing to download a file via API does not prove all copies were physically deleted.

### 7.4. Logging: Defining Events and Evidence Quality

Example requirement: all successful and denied administrative permission changes must have investigative evidence.

Criteria for normal operating conditions could be:

> When an administrative permission change occurs or a permission-change denial decision is made, a corresponding event must be queryable in the audit store within at most 60 seconds, containing event ID, actor, target, action, outcome, timestamp, and correlation ID; containing no passwords, tokens, or secret keys.

To conclude this criterion, define:

- Where measurement starts from when the processing decision is made.
- Whether events can be resent on retries; how the same logical event is identified.
- Required fields and expected values for both success and denial cases.
- Response and log sources checked for absence of secrets.
- How clock skew and late-arriving evidence are handled.

Behavior when the audit path fails needs a separate criterion per policy. For example, if sensitive actions complete only after a durable record exists at an approved store, tests must make that store unavailable and verify the action takes no effect before recording conditions are met.

A collector still sending heartbeats does not prove the application emits required events. Generate synthetic operations and reconcile end-to-end via correlation IDs.

### 7.5. Recovery: Measuring Business Outcomes

The criterion "backup ran successfully" differs from "service recovers per requirements."

Suppose approved targets are RPO at most 15 minutes and RTO at most 2 hours under primary storage loss. Criteria should include:

- Incident scenario, datasets, and dependencies within drill scope.
- Simulated incident start mark and mark when service reaches readiness.
- Last consistent data timestamp actually recovered.
- Post-recovery checks on access permissions, configs, keys, and business functions.
- Timing and data evidence to compute RPO and RTO.

Example:

~~~text
t0: agreed time of simulated incident trigger
t_ready: time recovered service passes all readiness criteria
t_data: latest consistent data mark recovered prior to t0

Measured recovery time = t_ready - t0
Measured data loss window = t0 - t_data

Passes if:
  measured recovery time <= 2 hours
  measured data loss window <= 15 minutes
  integrity, access permission, and business function checks all pass
~~~

Define what "consistent data mark" means rather than using backup file modification time as proof. A health check returning 200 also does not prove users can complete business tasks or that data is consistent.

## 8. Thresholds, Timing, and Boundary Conditions

Words like "fast," "sufficient," "near real-time," or "soon" must be replaced by appropriate definitions. Yet adding a number remains insufficient without clear measurement rules.

### Example: Permission Revocation in 300 Seconds

Definitions:

- t0 is when the authoritative source confirms the revocation change took effect.
- In-scope access paths and session types are listed.
- All new requests starting at or after t0 + 300 seconds must be denied per policy.
- Measurements use reliable timestamps; clock error must be small enough to distinguish pass from fail.

Test before, at, and after the boundary with appropriate resolution. If measurement error is so large that it is unclear which side of the boundary behavior occurred on, evidence is insufficient to conclude pass.

Criteria may allow faster revocation. Do not require access to still succeed at second 299 if policy specifies only a 300-second maximum limit.

### Distinguishing Absolute Limits from Percentiles

"All unauthorized requests must be denied" differs from "95% of unauthorized requests are denied." A percentile metric suits some performance targets, but must not be used to relax an authorization invariant.

For ratio-based criteria, state denominator, measurement window, load conditions, target groups, and handling of missing data. Do not divide executed tests as the entire system scope and declare zero violations remain.

## 9. Evidence and Conclusion Rules

One criterion may require multiple types of evidence:

| Property to Prove | Suitable Evidence |
| --- | --- |
| Allow or deny behavior | Test results through relevant UI or API |
| Bypass paths blocked | Tests from in-scope access zones and architectural paths |
| Control config active | Actual deployment config, policies, and behavioral checks |
| Service permission limits | Effective permissions, allowed and prohibited access tests |
| Audit content and latency | Synthetic events, correlation IDs, and ingestion timestamps |
| Recovery | Drill reports, restored data, and business checks |
| Key management or separation of duties | Inspection of design, configs, permissions, and operational records |

Tests proving only that a mock denies access do not prove production configs connect properly to the authorization decision mechanism. Conversely, inspecting config alone fails to prove all execution paths use that mechanism.

Minimum evidence should attach:

- Requirement ID, criterion ID, and version.
- Evaluated deployment build, config, and environment.
- Datasets or how synthetic data was generated.
- Execution timestamp, tool, or executor.
- Expected outcome, observed outcome, and scope limits.
- Related findings, handling decisions, and evidence access permissions.

Do not store live passwords, active tokens, or real customer data in reports just as evidence. Synthetic data with distinct tracking markers typically helps verify leaks or correlate events without expanding sensitive data scope.

### Separating Assessment Outcomes from Operational Decisions

| Outcome | Meaning |
| --- | --- |
| PASS | Evidence shows defined condition holds in tested scope and version |
| FAIL | Evidence shows a condition is unmet |
| NOT_ASSESSED or BLOCKED | Cannot evaluate due to missing environment, data, permissions, or evidence |
| NOT_APPLICABLE | Reviewed rationale shows the criterion does not apply to this scope |

Status names vary by organization, but never fold "unassessed" into PASS. A test that did not run due to environment failure is not a passing test.

If a criterion FAILS yet holds an approved exception, keep the technical result and attach the exception decision separately. Deciding to operate under restricted conditions does not turn failing evidence into passing evidence.

Also distinguish evidence quality: expired results, unknown config versions, or omitting a critical access path cannot support the same conclusion as complete, valid evidence.

## 10. Managing Criteria in the Requirements Lifecycle

Acceptance criteria should be built before implementation finishes so the architecture provides required enforcement and observation points. Waiting until the end of the cycle to write criteria can reveal too late that there is no way to measure session revocation, correlate identities, or prove recovery.

NIST SSDF recommends embedding secure software development practices across the SDLC. For this topic, that translates to maintaining requirements, verification conditions, and evidence across changes. [Source: NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final).

| Stage | Work with Criteria |
| --- | --- |
| Requirements analysis | Link objectives, risks, obligations, and scope |
| Design | Confirm architecture can satisfy and generate evidence |
| Planning | Agree on data, environments, assessors, and release-blocking gates |
| Construction | Write suitable tests, implement controls and observability |
| Change acceptance | Evaluate each criterion on exact deployment build, store evidence and limits |
| Operations | Verify conditions that must be continuously maintained |
| Change or retirement | Assess impact, update, or close criteria with traceability |

### Version Management and Scope Changes

A traceability chain may look like:

~~~text
RISK-17: reading another org's invoices
  -> SEC-AUTHZ-12 v2
  -> AC-12-01 ... AC-12-08
  -> API, worker, file store, download path components
  -> test cases and config reviews
  -> evidence on specific deployment build
  -> findings, acceptance decision, and operating conditions
~~~

Suppose v1 only had a synchronous data-returning API. A new version adds a worker and file download URLs. Old API tests may still pass, yet fail to prove the new download path meets the requirement.

Review at least: how identity passes to the worker, when permissions are evaluated, whom files bind to, whether data resides out of scope, and whether download rights revoke on time.

If expected outcomes, thresholds, or scope change, version the criteria. Do not silently edit "all sessions must revoke within 300 seconds" to "most sessions revoke" just to match implementation results.

Evidence from an old version may be reused only with grounds that changes do not affect the conclusion. When unclear, identify what must be re-verified.

## 11. Phrasing Patterns That Cause Wrong Conclusions

| Unclear Phrasing | Problem | Clarification |
| --- | --- | --- |
| System logs in securely | No measurable scope or outcome | State session rules, auth policy, and access paths to protect |
| Checks permissions | Unclear which permissions, where | State subject, action, target, timing, and denied outcome |
| API returns 403 when denied | Might still create files or modify data | Add condition of zero unauthorized business side effects |
| Valid tokens are accepted | Covers only happy path | Add invalid or expired cases per active policy |
| No critical vulnerabilities | Unclear source, classification, or scope | State assessment method, scope, thresholds, and exception process |
| Logs record comprehensively | Unknown events, fields, or latency | List mandatory events, required fields, banned fields, and ingestion window |
| Backups succeed daily | Does not prove recoverability | Define scenario, data, RPO, RTO, and post-recovery business conditions |
| Tests pass means accepted | Tests might lack scope or use wrong oracle | Trace each criterion to evidence and verify independent expected outcomes |

"No findings" always needs bounding by assessment method. It does not mean no weaknesses exist that the tool or assessor missed.

Another hazard is copying implementation logic into the test check. For instance, the system reads organization from a client header, and the test uses that same header as the permission oracle. Both can be wrong simultaneously while tests still pass. Expected outcomes must derive from identity, permissions, and data established by an authoritative source.

## 12. Process for Writing a Set of Criteria

Follow seven steps:

1. **State goal and risk:** what needs protection, who could do wrong, and consequences.
2. **Lock scope:** assets, roles, operations, access paths, timing, and exclusions.
3. **Define outcomes:** allowed behavior, prohibited behavior, and side effects to control.
4. **Add boundaries and faults:** permission changes, expirations, dependency outages, retries, or alternate paths.
5. **Define measurements:** units, thresholds, windows, timestamps, and acceptable error.
6. **Pick evidence:** methods, data, environments, and how true results are reconciled.
7. **Agree on decisions:** assessors, release-blocking conditions, handling of missing evidence, and versioning.

Across discussions among business, security, architecture, development, and testing, the goal is removing divergent interpretations before they become product defects. Not every role needs to review every technical detail; the right people must confirm parts within their authority and understand impacts.

Criteria must be concrete enough to assess while keeping the right level of specification. Non-mandatory implementation details can sit in design or test cases; mandatory safety/security constraints must never be omitted just to shorten sentences.

## 13. Practice Building Criteria

For the invoice export feature, build a set of criteria covering:

- Authorized user creates and downloads valid results.
- Wrong organization or under-privileged user is denied.
- Permission revoked while job is queued or file already generated.
- Policy decision service becomes unavailable.
- File exceeds serving lifetime.
- Audit events appear with right content, on time, and free of secrets.
- Recovery capability meets agreed RPO, RTO, and business conditions.

Each criterion needs an ID, linked requirement, preconditions, action, outcome, time limit if applicable, and evidence. Then pick representative test cases for valid behavior, prohibited behavior, and boundary conditions; explicitly note uncovered parts.

A useful set of acceptance criteria tells implementers what to achieve, testers what to prove, and decision-makers where conclusions reach their limits. Its value lies in clear links among risk, required behavior, and evidence on the real system.
