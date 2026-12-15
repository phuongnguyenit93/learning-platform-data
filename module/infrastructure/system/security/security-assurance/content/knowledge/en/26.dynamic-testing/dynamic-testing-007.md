# Handling findings

A **finding** in **dynamic testing** is a security-relevant observation or potential issue generated when a tool or tester interacts with a **running application, API, service, device, or configuration**. Findings can originate from DAST (Dynamic Application Security Testing), authenticated API tests, controlled fuzzing, role/tenant authorization tests, TLS and service configuration scans, asynchronous workflow tests, or authorized manual assessments. A finding does not automatically equate to a confirmed vulnerability.

For example, DAST flags **Broken Object Level Authorization (BOLA)** when an instructor swaps a class ID in a URL and receives data from an unassigned class. Engineering should not merely tweak the HTTP status to **403** and close the ticket: the system might still enqueue an export job, have a worker write to object storage, and leave a signed URL downloadable. Confirming remediation requires verifying the **security decision, returned payload, side effects, deployed artifact version, and alternate execution paths**. Conversely, a scanner might flag SQL injection by misreading a response or lacking context; that requires evidence-backed classification rather than pointless code edits.

Within **SECURITY_SECURITY_ASSURANCE**, the goal is *building evidence-backed evaluations that systems meet security objectives—from risk analysis, requirements, and controls to testing, audits, and finding remediation—and organizing continuous security assurance across development and operations*. Accordingly, this **"Handling findings"** lesson in **Dynamic testing** focuses on **intake, safe reproduction, verification, prioritization, remediation, retesting, and assurance recordkeeping**, rather than merely clicking through a scanner UI.

**Reasoning chain:** *Observation → finding record → scope/evidence validation → technical triage → risk/exposure assessment → response owner → remediation/mitigation → independent verification → closure decision → continuous monitoring and reopening.*

> **Principle:** **"Scanner stopped alerting" does not mean "fixed," "failed to exploit once" does not mean "false positive," and "risk accepted" does not mean "the vulnerability disappeared."**

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain observation, candidate finding, confirmed finding, vulnerability, risk, mitigation, remediation, retest, risk acceptance, and evidence gaps.
2. Distinguish scanner outputs, actual target behavior, business impact, and workflow handling states.
3. Build a consistent workflow from DAST/API scans to verified and conditionally closed findings.
4. Define test preflight checks: authorization, rules of engagement, target identity, scanner health, authentication, coverage, and app versions.
5. Collect reproducible evidence without leaking learner data, credentials, sessions, or sensitive internals.
6. Classify true positive, false positive, duplicate, not applicable, insufficient evidence, partially fixed, and accepted risk.
7. Assess severity using exploit conditions, confidence, exposed assets, data classification, business impact, and compensating controls.
8. Design authorized, safe tests for APIs/business logic, authentication, authorization, SSRF, XSS, injection, sessions, file uploads, and cloud access.
9. Separate HTTP responses from business outcomes, especially across queues, workers, caches, storage, and async flows.
10. Write root-cause remediation requirements rather than blocking single requests/payloads.
11. Bind findings to source revisions, image/build digests, effective configs, deployment fleets, and owners.
12. Design positive, negative, regression, side-effect, and temporal tests to revalidate remediation.
13. Document Claim–Argument–Evidence packages for remediation outcomes and conclusion bounds.
14. Establish scan/retest failure behaviors, CI/CD gates, and re-evaluation triggers.
15. Track SLAs, backlogs, reopened findings, unknowns, and scanner operational health.
16. Analyze a multi-tenant data export case study in Java/Spring and propose evidence-backed responses.

## 2. What is a "finding" in dynamic testing?

### 2.1. An observation is not necessarily a vulnerability

An anomalous response such as **HTTP 500**, a missing security header, or elevated latency generates an **observation**. Calling it a vulnerability requires evaluating:
- Which security requirement is violated?
- Which conditions, inputs, actors, resources, and states triggered it?
- Is it reproducible or corroborated by independent technical evidence?
- Does it violate security policy or reflect intended functionality?
- Which inputs are attacker-controlled, and what privileges are required?
- What is the real exposure and impact across systems and data?
- Could another explanation apply (proxy error, WAF page, bad test fixture, rate limit, staging misconfiguration)?

For instance, DAST observing errors on special characters may indicate weak error handling, yet **does not prove SQL injection** without evidence that input altered SQL structure or bypassed policy.

### 2.2. Layers of information

| Layer | Question | Example |
|---|---|---|
| **Observation** | What did the tool/tester see? | One request returned another class's data |
| **Finding hypothesis** | Why might this be a defect? | Possible missing object-level authorization |
| **Validated weakness** | Which rule/security requirement failed? | Teacher A lacks relation to class B yet API returns grades |
| **Risk scenario** | Who exploits it, targeting what, with what consequence? | Cross-tenant learner grade disclosure |
| **Remediation** | What removes the root cause? | Enforce relation-aware policy in service/data-access layer |
| **Verification** | What proves the fix works in the right place and scope? | Negative tests, zero side effects, deployed digest match |
| **Closure/monitoring** | Who decides, and what must be watched? | Reviewer sign-off, reopen trigger on rollback |

A finding may resolve as **False Positive** or **Insufficient Evidence**, but must never be marked fixed when reality remains unverified.

### 2.3. Scope of dynamic testing

**Dynamic testing** observes running applications/systems: requests, responses, state changes, timings, browser behavior, network/TLS, storage access, and service interactions. Common mechanisms include:
- DAST browser/web application scanners.
- OpenAPI/GraphQL/gRPC contract-driven API scanners.
- Authenticated negative tests across actors, roles, tenants, and resources.
- Controlled fuzzing and protocol robustness tests.
- Manual exploratory security testing.
- Runtime cloud, network, and service configuration checks.
- End-to-end workflow tests spanning queues and storage.
- CI/staging security regression suites.
- Authorized synthetic attack simulations.

SAST inspects code and SCA checks component advisories; they **complement** rather than replace dynamic reproduction and behavioral evidence.

## 3. Finding states to keep distinct

| State | When used? | Meaning for assurance |
|---|---|---|
| **NEW / UNTRIAGED** | Fresh observation or scanner alert | Unverified |
| **NEEDS_VALIDATION** | Missing root cause, repro path, or scope | Not yet confirmed as a vulnerability |
| **CONFIRMED / TRUE_POSITIVE** | Evidence-backed violation of security requirement | Risk requires handling |
| **FALSE_POSITIVE** | Tool/test misfired against verified rule and scope | Record rationale; not a fix |
| **DUPLICATE** | Shares root cause/scope with existing tracked item | Link to primary finding; preserve visibility |
| **NOT_APPLICABLE** | Requirement/path absent from evaluated product/conditions | Document scope, source, and config |
| **REMEDIATION_IN_PROGRESS** | Fix/mitigation plan and owner assigned | Unverified |
| **FIX_DEPLOYED_PENDING_VERIFICATION** | Deployed, awaiting adequate retesting | Never counted as Verified Fixed |
| **PARTIALLY_FIXED** | Some affected paths/assets patched, others remain | Cannot fully close |
| **MITIGATED** | Compensating control reduces risk; weakness may persist | Carries residual risk and review triggers |
| **RISK_ACCEPTED** | Authorized risk owner grants time-bound risk acceptance | Not a technical fix |
| **INSUFFICIENT_EVIDENCE** | Scanner failed, coverage weak, or unverified | Never treated as Pass or FP |
| **VERIFIED_FIXED** | Patch passed acceptance criteria in explicit scope | Backed by evidence and reviewer |
| **CLOSED** | Workflow concluded with explicit reason code | Must separate fixed / FP / accepted |
| **REOPENED** | Regression, rollback, new finding, or broken assumption | Returns to investigation/remediation |

Organizations may name states differently, provided **technical validity** and **risk governance decisions** stay distinct. "Closed" in a ticket tracker **never means the flaw vanished** if the reason is risk acceptance.

## 4. End-to-end finding handling workflow

~~~mermaid
flowchart TD
    A["Scan / tester observation"] --> B["Log event + scan provenance"]
    B --> C{"Are target, tool, and test valid?"}
    C -->|"No"| U["Unknown / coverage gap / rerun"]
    C -->|"Yes"| D["Triage + safe reproduction"]
    D --> E{"Technical verdict"}
    E -->|"False positive"| FP["Rationale + reviewer + reassess trigger"]
    E -->|"Unclear"| U
    E -->|"Confirmed"| R["Threat/risk assessment + severity"]
    R --> O["Owner + action + deadline"]
    O --> M["Fix root cause / mitigate"]
    M --> V["Build/deploy identity + retest"]
    V --> X{"Acceptance criteria met?"}
    X -->|"No"| O
    X -->|"Insufficient evidence"| U
    X -->|"Met"| Z["Verified + closure review"]
    Z --> P["Continuous monitoring + reopen"]
    FP --> P
    U --> D
~~~

**Control checkpoints:**
1. **Intake:** finding records capture owner, source, and identity.
2. **Preflight:** scan/test valid and compliant with rules of engagement.
3. **Technical triage:** separate real flaws, tool errors, duplicates, FPs, and N/As.
4. **Risk prioritization:** business impact and exploitability in context.
5. **Remediation ownership:** patch root cause at the right layer; clear exception authority.
6. **Retest:** use proper test oracles, tools, and coverage.
7. **Release/runtime validation:** confirm the fix exists in the running artifact.
8. **Independent review:** evidence-backed verdict without overclaiming.
9. **Monitoring:** rollbacks, code/config edits, or incidents trigger reopening.

Never auto-close candidate findings simply because a later scan reports "0 findings."

## 5. Preflight: is the test valid and well-founded?

### 5.1. Check rules of engagement

Before reproducing, confirm:
- Which tests did the asset owner authorize, and on which hosts, IPs, tenants, and endpoints?
- Environment: lab, production-like staging, or approved production?
- Limits on rates, concurrency, payload sizes, time windows, and destructive actions?
- Synthetic vs. real data? Data minimization enforced?
- On-call contacts, stop conditions, and rollback plan ready?
- Any vendor APIs, emails, payments, export jobs, or external side effects?
- Could testing trip security alerts, lock out users, or flood queues?
- Are test-asset cleanup and secure evidence storage ready?

**Never launch disruptive scans or intrusive tests against unauthorized production.** For SSRF, file uploads, fuzzing, or concurrency, use synthetic targets and bounded resources.

### 5.2. Check scanner health

A trustworthy scan run records:
- Job/run ID, start/finish timestamps, and outcome.
- Scanner/engine/plugin/ruleset versions and advisory feed where applicable.
- Target identity, environment, host/URL, build/config.
- Network reachability, status code distribution, and redirect behavior.
- Crawl/API endpoint coverage; actually exercised requests, not merely discovered links.
- Authenticated identities, roles, tenants, and session validity.
- WAF blocks, rate limits (`429`/`503`), timeouts, and skipped endpoints.
- Scan policy, include/exclude rules, rate caps, and scope.
- Error summaries, partial results, and output artifact references.

A scanner reporting **"no vulnerabilities detected"** after every protected route returned `401` is a **coverage gap**, not proof of security.

### 5.3. Baseline and timestamps

Preserve a **pre-remediation** snapshot:
- Vulnerability/finding ID and initial observation.
- Actors, permissions, fixture states, and safely synthetic object IDs.
- Request sequence with redacted headers and cookies.
- Minimized response body snippets.
- Server/audit logs matched by request ID.
- Affected build/deployment identity.
- Initial scanner version and rules.
- Expected security behavior and observed deviation.
- Known incident or exposure window, if any.

Never store raw user access tokens or passwords inside finding tickets. Test identities and tokens belong solely in authorized environments with policy-enforced TTLs and revocation.

### 5.4. Context is required to evaluate

For instance, a dynamic scanner flags **403** on an endpoint without knowing what privileges the actor held. Status alone cannot judge correctness. Business logic requires **permission context**: `user–tenant–class–role–state` and expected policy at action time.

## 6. Standard evidence for a finding

### 6.1. What does "reproducible" mean?

A useful report lets a reviewer **re-run the test in an authorized environment** and understand the outcome clearly. Include at minimum:
- **Given:** actor/role/tenant, test data, preconditions, target build/config.
- **When:** request/action sequence, method/route, sanitized parameters.
- **Then:** expected policy vs. policy-violating observed behavior.
- **Also verify:** DB/cache/queue/storage/email/vendor side effects.
- **Trace:** request IDs, event/job IDs, timestamps, relevant logs.
- **Impact:** affected data/actions without exaggeration.
- **Limits:** untested areas and remaining uncertainty.

### 6.2. Good evidence does not require full exploitation

When response diffs, policy matrices, and data lineage already prove a flaw, avoid extracting bulk records or escalating damage. Deliberate **minimal proof** is safer than mass exports.

Reports should exclude:
- Raw session secrets and cookies.
- Real passwords and API keys.
- Full gradebooks or personal learner records.
- Unnecessary destructive payloads.
- Data from tenants outside authorized scope.
- Unexpired signed URLs.
- Full diagnostic dumps containing PII.

### 6.3. Evaluating evidence quality

| Dimension | Question |
|---|---|
| **Relevance** | Does the evidence directly support the finding/security requirement? |
| **Authenticity** | Which source/run produced it, and is it trustworthy? |
| **Integrity** | Was it protected from unauthorized alteration? |
| **Completeness** | Are responses, request sequences, side effects, or regions missing? |
| **Freshness** | Does it match the build, config, and period under review? |
| **Reproducibility** | Are fixtures, roles, policy versions, and steps sufficient to retest? |
| **Traceability** | Does it link to finding, test, asset, owner, and artifact? |
| **Confidentiality** | Is evidence protected according to data classification? |
| **Limitations** | Are unprovable boundaries stated explicitly? |

### 6.4. Originals vs. shared copies

Store original tool outputs/raw events in restricted policy-compliant repositories; share **redacted excerpts** with reviewers and engineering. Where chain of custody applies, track source/query/time/filters, handler, digest, transformations, and access/transfer logs. File hashes verify **file consistency**, **not that the scanner tested the right target**.

## 7. Technical triage: confirming findings and avoiding overclaims

### 7.1. Triage questions

1. What is the exact rule/weakness? Applicable CWE/advisory ID?
2. Did the request/test reach the actual vulnerable path?
3. Did the actor hold expected authentication, privileges, and state?
4. Which inputs are attacker-controlled?
5. Are exploitation preconditions met within scope?
6. Does observed behavior violate policy or reflect expected functionality?
7. Could caching, proxies, WAFs, or bad fixture data explain the response?
8. Is it reproducible in an authorized lab/staging environment?
9. Do code or config reviews support or refute it?
10. Were unauthorized side effects triggered beyond body/status differences?
11. Are other instances, regions, or services affected?
12. What evidence is still missing or uncertain?

### 7.2. True positive vs. false positive vs. unknown

**True positive:** tests and analysis prove a violation under valid conditions—for example, a user unrelated to class B retrieves class B's grade data.

**False positive:** the scanner inferred a flaw from heuristics/responses, yet technical analysis proves the rule's condition **does not exist in the tested target/scope**—for instance, a reflection heuristic misread output as SQL syntax control when parameters bound safely as constants, confirmed by negative tests and call-site review.

**Unknown / Insufficient evidence:** missing route access, scan errors, broken fixtures, unknown builds, non-reproducible flaws, or missing context. Never label FP merely because "one exploit attempt failed."

### 7.3. High-impact triage may require independence from the fix author

For high-impact findings, developers can supply code/context, while reviewers/Assurance independently verify behavior and closure per policy. Small teams lacking dedicated security teams should enforce peer review and decision trails rather than letting authors self-approve exceptions.

### 7.4. Duplicate vs. similar

Two scanner findings on `GET` grades and `POST` export may share the root cause "missing per-class authorization," yet represent **two distinct affected paths requiring verification**. If merged under one parent ticket, preserve every endpoint and test outcome rather than dropping coverage via `DUPLICATE`.

### 7.5. "Not applicable" requires proof

A flaw in an undeployed test harness may be `NOT_APPLICABLE` to **production runtime**, yet if build/test runners process untrusted inputs, **build environment** risk persists. Never use "test-only" to dismiss supply-chain exposure.

## 8. Risk assessment: severity goes beyond scanner labels

### 8.1. Primary factors

Evaluate across:
- Security impact: confidentiality, integrity, availability, accountability.
- Business/data impact: grades, learner records, certificates, admin accounts.
- Attacker preconditions: unauthenticated, standard user, privileged, internal.
- Exposure: Internet-facing, tenant boundary, worker/internal API, management plane.
- Exploitability, ease, reliability, and threat intelligence where available.
- Blast radius, data volume, and cross-tenant reach.
- Asset criticality and **verified** compensating controls.
- Uncertainty: scanner confidence and evidence limits.
- Remediation feasibility and operational trade-offs.
- Applicable security objectives and legal/contractual obligations.

**CVSS** captures technical severity vectors, not organizational priority alone. Use risk matrices or documented internal models.

### 8.2. Same weakness, different impact

| Finding | Context | Risk considerations |
|---|---|---|
| BOLA in grade export | Exposes cross-tenant learner grades | High confidentiality and business impact |
| XSS on internal test page | Isolated synthetic users, no prod route | Verify scope and actual exposure |
| API missing header | Browser context and resource sensitivity | Often lower risk than broken authZ logic |
| SSRF in worker | Egress reachability to metadata/control plane? | Inspect network and cloud workload identity |
| SQLi on read-only DB | Still reads unauthorized data | "Read-only" does not erase confidentiality risk |
| Dependency advisory | Component present, vulnerable path unclear | Gather SBOM/SCA/VEX/exposure evidence |
| Weak TLS protocol | Internet edge vs. isolated legacy segment | Assess scope and policy compliance |

### 8.3. Mitigation vs. remediation

- **Remediation:** eliminates the root cause (e.g., service-layer object policy, parameterized queries).
- **Mitigation:** reduces risk via interim/layered controls (WAF rules, network segmentation, feature toggles, rate limits, credential restrictions).
- **Containment:** emergency action limiting blast radius during active exploitation.
- **Risk acceptance:** formal approval of residual risk; does not remove the weakness.

A finding blocked by a WAF moves to `MITIGATED`, **never directly to `FALSE_POSITIVE` or `VERIFIED_FIXED`**.

### 8.4. Prioritizing under high uncertainty

If signals suggest cross-tenant grade exposure without full confirmation yet, never default to "Low" due to low confidence. Options include:
- Temporarily restricting the feature under proper authority.
- Increasing monitoring.
- Prioritizing evidence collection.
- Constraining data access during investigation.
- Tracking explicitly as `UNDER_INVESTIGATION` with a deadline.

## 9. Ownership, SLAs, and coordination

### 9.1. Responsibilities

- **Finder/tester:** documents observations, evidence, scope, and safe reproduction.
- **Triage owner / AppSec:** verifies technical validity, severity, and affected paths.
- **Product/Service Owner:** owns business risk context and component accountability.
- **Developer / Tech Lead:** investigates root cause and implements remediation.
- **Platform / SRE:** confirms builds, deployments, IAM, containers, regions, and runtime controls.
- **QA / Security Tester:** builds positive, negative, regression, and retest suites.
- **SOC / Incident Response:** investigates active exploitation, log impact, and containment.
- **Privacy / Legal:** engages when personal data, contracts, or breach notifications apply.
- **Authorized Risk Owner:** approves acceptances/exceptions within delegated authority.
- **Assurance Reviewer:** verifies Claim–Argument–Evidence and closure bounds.

In small teams one person may wear multiple hats, yet **separation of duties** and approvals should scale with risk.

### 9.2. SLA milestones

Defined by organizational policy:
- Time to acknowledge.
- Time to validate/triage.
- Time to contain (when needed).
- Time to fix ready.
- Time to deploy fixed artifact.
- Time to retest/verify.
- Time to closure review.
- Time to respond on reopen.
- Exception expiry/review deadline.

No single SLA fits every weakness. Document risk tiers, clock-start triggers, justified pause states, escalation paths, and owners.

### 9.3. Ownerless findings are governance findings

When ownership is unclear:
1. Assign temporarily to the asset/platform registry owner.
2. Escalate through the service inventory.
3. Log actions, timestamps, and risk.
4. Apply containment if high-impact.
5. Fix the asset inventory and ownership mapping.
6. Never close a finding simply because "nobody knows who owns it."

## 10. Turning observations into actionable tickets

### 10.1. Ticket structure

A well-structured ticket captures:
- Unique finding ID/fingerprint and source test run.
- Vulnerability/weakness class and affected assets/entry points.
- Redacted evidence, safe reproduction, expected vs. actual.
- Severity/priority and risk rationale.
- Affected build, config, environment, and tenant scope.
- Root-cause hypothesis (kept distinct from proven root cause).
- Owner, due date, and communication channel.
- Interim mitigation/containment if required.
- Verifiable remediation acceptance criteria.
- Verification plan and retest owner.
- Related/duplicate findings and sibling affected paths.
- Status, reviewer, approvals, and residual risk.
- Exclusions, evidence gaps, and timestamps.

### 10.2. Example finding for Learning API

> **ID:** DYN-FND-042 (illustrative)  
> **Type:** Broken Object Level Authorization – grade export  
> **Asset:** Learning API + report queue/worker; populate exact release/build  
> **Observation:** Teacher A outside class B successfully created an export job for class B in synthetic tenant fixtures.  
> **Expected:** Deny and create zero unauthorized jobs, files, or notifications.  
> **Actual:** Request accepted; job created for class B.  
> **Evidence:** redacted request IDs, authorization context, job/storage assertions, scan/test run, and timestamps.  
> **Risk:** student grade confidentiality / cross-tenant disclosure; verify affected live population.  
> **Owner:** Learning Backend and Report Worker owners.  
> **Remediation:** per-object/tenant policy in API and worker; scoped repository queries; automated tests.  
> **Verification:** cross-tenant negative tests, positive teacher flows, async side effects, deployed digests, and audits.

Actual **build/release** fields must be pulled from the evaluated environment, never fabricated to look verified.

### 10.3. Write testable remediation criteria instead of vague advice

Instead of "Fix BOLA," specify:
- Teachers may export reports only for verified assigned classes inside their tenant.
- Unauthenticated, learner, and out-of-scope teacher callers are denied per policy.
- Workers verify job authorization under the approved delegation/re-check model.
- Zero unauthorized DB, queue, file, or email side effects.
- Downloads enforce matching tenant and resource permissions.
- Positive authorized flows continue working.
- Audits log actor, resource, and decision without exposing raw grades.
- Affected production digests are updated and retested.

Clear criteria tell developers **when work is truly done** and give reviewers an objective test oracle.

## 11. Dynamic findings on authentication and sessions

### 11.1. Authentication is not authorization

Scanners commonly flag:
- Weak authentication or login bypasses.
- Expired or revoked session tokens still accepted.
- Cookies missing policy-mandated protective attributes.
- Sensitive state changes lacking step-up verification.
- Password resets or recovery flows failing to verify account ownership.
- Tokens accepted without enforcing issuer, audience, or signature checks.
- MFA flows permitting skipped steps.

**Authentication** answers "who is the actor and how were they verified," while **authorization** answers "what may this actor do to which resource." Passing login tests proves nothing about resource permissions.

### 11.2. Triaging a session finding

Steps:
1. Record cookie/token **type and attributes**, without copying raw secrets.
2. Map the full session lifecycle: login, refresh, revoke, logout, expiry.
3. Distinguish browser cookie sessions from bearer-token APIs.
4. Identify the real endpoint and trust boundary.
5. Test using synthetic identities and short-lived test sessions.
6. Inspect configurations across gateway, API, IdP, and downstreams.
7. Separate HTTP status codes from actual actions and side effects.
8. Check active deployment configs and feature flags.
9. Document scope bounds if external IdPs limit visibility.
10. Link incident or abuse signals if observed.

### 11.3. Dangerous assumptions

- "It uses JWTs so it's authenticated" — **decoding** is not **verifying**.
- "`Secure` cookie protects every session" — `HttpOnly`, `SameSite`, CSRF, session binding, and policy still apply.
- "Logout returned `200` so old tokens are dead" — check revocation semantics and token TTLs.
- "MFA is enabled at the IdP" — does not guarantee recovery or admin paths enforce MFA.
- "Role Teacher can read every class" — always test object-level authorization.

### 11.4. Test oracle for session revocation

Example:
- User logs in legitimately and reads an owned resource.
- Revoke privileges or session state per policy.
- Replay the prior session/token against a sensitive resource.
- Assert denial or scope/expiry behavior matching design (never force one revocation model onto every token architecture).
- Verify caches, gateways, and workers do not honor stale privileges beyond policy.
- Confirm audits and monitoring record events properly.
- Positive control: user can log back in cleanly when authorized.

If a system uses stateless short-lived JWTs without immediate per-token revocation, test against **approved architectural requirements** rather than blindly labeling valid-until-expiry behavior a bypass.

## 12. Authorization findings: BOLA/BFLA and tenant isolation

### 12.1. Common attack paths

- **BOLA/IDOR:** actor alters object IDs to access others' resources.
- **Broken Function Level Authorization:** unauthorized role invokes privileged/admin operations.
- **Property-level authorization:** actor may read an object yet should not see or write specific sensitive fields.
- **Workflow-level authorization:** actor skips steps or executes out-of-order state transitions without approval.
- **Cross-tenant authorization:** tenant A identity accesses tenant B objects.
- **Confused deputy:** privileged worker/service identity executes on an actor's behalf without checking scope.
- **Stale delegated authority:** queued job runs after privilege changes and grants out-of-policy access.

Black-box DAST tools typically lack **actor–object relationship context**. Many critical findings surface only with **domain-aware test fixtures**.

### 12.2. Role–resource test matrix

| Actor | Resource | Expected security outcome |
|---|---|---|
| Teacher A, assigned to class A | Grades A | Allow per policy |
| Teacher A | Grades B, same tenant, unassigned | Deny |
| Teacher A, tenant A | Grades tenant B | Deny / zero cross-tenant disclosure |
| Learner A | Teacher-only export endpoint | Deny |
| Unauthenticated client | Protected grade API | Authentication rejection |
| Revoked admin | Privileged report action | Enforced per revocation/session policy |
| Worker identity | Scoped job B | Allowed only if source, job, and authority are valid |
| External support actor | Bulk export | Bounded to approved support access |

Ensure fixtures **do not accidentally grant ADMIN to both test accounts**, which hides authorization boundaries behind passing tests.

### 12.3. Inspecting responses and side effects

Access denials may return **403** or **404** (to hide existence) depending on policy. Ensure:
- Zero unauthorized data returned.
- Zero DB state changes.
- Zero unauthorized queue messages, jobs, or files created.
- Zero unauthorized signed download URLs generated.
- Zero metadata leaked through caches, statuses, or errors.
- Zero disclosing external notifications dispatched.
- Audits record actions/decisions within permitted visibility.

A **`GET`** endpoint may share code paths with exports or cache writes; verify real side effects instead of assuming HTTP methods are safe.

## 13. Java/Spring: example finding and remediation

### 13.1. Vulnerable implementation: role-only check

~~~java
// Intentionally omits object-level authorization.
public GradeReport exportGrades(
        AuthenticatedPrincipal principal,
        long classId) {

    if (!principal.hasRole("TEACHER")) {
        throw new AccessDeniedException("Forbidden");
    }

    return gradeRepository.getAllGradesForClass(classId);
}
~~~

If any `TEACHER` can export any `classId`, the system violates the rule that **only the assigned instructor may export a class's grades**.

### 13.2. Relationship-aware service policy design

~~~java
public GradeReport exportGrades(
        AuthenticatedPrincipal principal,
        long classId) {

    CourseClass courseClass = classRepository.findById(classId)
            .orElseThrow(NotFoundException::new);

    if (!gradePolicy.canExport(
            principal.subjectId(),
            principal.tenantId(),
            courseClass.tenantId(),
            courseClass.id())) {
        audit.logDenied(
                principal.subjectId(),
                courseClass.id(),
                "GRADE_EXPORT_NOT_ALLOWED");
        throw new AccessDeniedException("Export not permitted");
    }

    return gradeRepository.findReportByTenantAndClass(
            principal.tenantId(), courseClass.id());
}
~~~

This is **conceptual code**, not production-ready copy-paste code. Also address:
- **Principal trust:** sourced from server-verified authentication context.
- **Policy source:** verified teacher–class assignments, never client request claims.
- **TOCTOU:** can privileges change between check and execution?
- **DB isolation:** queries preserve tenant scoping and field rules.
- **Async paths:** workers enforce separate permissions and validated job refs.
- **Audit reliability:** critical audit events cannot drop silently against policy.
- **Exceptions/error paths:** messages and logs disclose no sensitive data.
- **Caching:** cache keys include identity/tenant/scope where needed.
- **Deployment:** patch verified inside running images/runtimes.

### 13.3. Illustrative negative integration tests

~~~java
@Test
void teacherCannotReadGradesOfUnassignedClass() {
    AuthenticatedPrincipal teacherA =
            fixture.teacherForTenant("tenant-A");
    CourseClass classB =
            fixture.unassignedClassFor(teacherA);

    assertThrows(AccessDeniedException.class,
            () -> gradeService.exportGrades(teacherA, classB.id()));

    assertFalse(reportJobRepository.hasUnauthorizedJob(
            teacherA.subjectId(), classB.id()));
}

@Test
void assignedTeacherCanReadOwnClassGrades() {
    AuthenticatedPrincipal teacherA =
            fixture.teacherForTenant("tenant-A");
    CourseClass classA =
            fixture.assignedClass(teacherA);

    GradeReport report =
            gradeService.exportGrades(teacherA, classA.id());

    assertEquals(classA.id(), report.classId());
}
~~~

APIs and fixtures here are **assumed for learning**. Service-level unit tests do not replace HTTP/auth-filter, worker, cache, signed-download, and storage tests. Run them in authorized environments with clear fixtures and policies.

### 13.4. Verify legitimate functionality remains intact

A broken fix might deny every request because a policy failed to load. Negative tests would "pass," yet the product becomes unusable. Always include **positive controls**: authorized actors complete legitimate actions, dependencies stay healthy, and no 5xx errors masquerade as denials.

## 14. Handling SQL injection findings

### 14.1. HTTP 500 alone does not prove SQLi

A scanner may raise a SQLi warning when query inputs cause `500`s or latency shifts. Triage must distinguish:
- Input parsing or validation failures.
- Database timeouts under load.
- WAF/proxy interference.
- True query syntax manipulation.
- DB-level errors from unsafe concatenation.
- Inputs safely bound as data values.
- Timing jitter caused by network load.
- Endpoints that never execute the inferred query.

Prefer **safe synthetic inputs and non-destructive assertions** in lab/staging; never extract production data to prove a bug.

### 14.2. Anti-pattern in Java

~~~java
// Unsafe: user input constructs SQL syntax directly.
String query =
        "SELECT id, grade FROM grades WHERE class_id = "
        + request.getParameter("classId");

ResultSet results = connection.createStatement()
        .executeQuery(query);
~~~

Remediation favors **parameter binding** for values:

~~~java
String query = """
        SELECT id, grade
        FROM grades
        WHERE tenant_id = ? AND class_id = ?
        """;

try (PreparedStatement statement =
             connection.prepareStatement(query)) {

    statement.setString(1, principal.tenantId());
    statement.setLong(2, classId);

    try (ResultSet results = statement.executeQuery()) {
        // Map fields per purpose and authorization.
    }
}
~~~

**Warning:** even prepared statements become unsafe if raw SQL fragments like **`ORDER BY` + client sort field** are concatenated directly; identifiers require strict server-side allowlists. Queries must also enforce tenant/object authorization.

### 14.3. Verification checklist for SQLi findings

- Original source-to-sink path located and fixed.
- Dynamic SQL syntax no longer concatenates raw untrusted fragments.
- Positive data queries return expected results.
- Special characters and quotes are treated strictly as data values.
- Dynamic identifiers/column names enforce server-side allowlists.
- Sibling query builders and related paths reviewed.
- DB roles enforce least privilege and appropriate query timeouts.
- Errors never leak SQL, PII, or credentials.
- SAST/DAST re-scans pass with verified coverage and target.
- Deployed on target artifact with automated regression tests.

Never rely solely on **HTTP 200/500** as a test oracle.

## 15. Handling XSS, CSRF, and browser findings

### 15.1. XSS depends on output context

An input echoed in a response does not prove script execution. Check:
- Render context: HTML text, attributes, JavaScript, CSS, URLs, or DOM sinks.
- Auto-escaping behavior in the specific template engine and version.
- Stored vs. reflected vs. DOM-based execution paths.
- Browser constraints and full source-to-sink data flows.
- Context-appropriate output encoding or vetted sanitizers.
- CSP and browser isolation as defense-in-depth, never a replacement for encoding.
- Alternate views rendering the same data (emails, admin panels, previews).
- Sensitive session/data exposure impact.

A payload HTML-escaped inside text may be a **false positive**, while raw interpolation in inline JS remains a true positive. Review **each context individually** rather than suppressing an entire template.

### 15.2. CSRF: examine the authentication model

CSRF mainly threatens **browser-automatically-attached credentials** on state-changing requests. For cookie-authenticated browser sessions, test tokens, origin checks, `SameSite`, and framework policies. For APIs relying strictly on JS-attached bearer `Authorization` headers, preconditions differ. Never call every `POST` a "CSRF vulnerability" or every `SameSite` cookie "fully safe" without checking actual auth/session mechanics.

### 15.3. Regression tests

- Legitimate forms/APIs work with valid tokens and authorization.
- Cross-site/cross-origin requests cause zero out-of-policy mutations.
- Session cookies and CSRF rules apply across all relevant routes.
- No bypasses via content-type swaps, method overrides, error routes, or redirects.
- Synthetic XSS strings fail to execute across in-scope views.
- Positive controls confirm pages were not simply disabled to "pass."

## 16. Handling SSRF, URL fetch, and network-boundary findings

### 16.1. Distinguish user parameters from true destinations

SSRF alerts often stem from user-supplied URLs reaching HTTP clients. Assess:
- Does the client control host, scheme, port, path, DNS resolution, or only a server-mapped resource ID?
- Does the client follow redirects automatically outside allowlists?
- Are DNS rebinding, IPv4/IPv6, private, and link-local destinations handled?
- Do network egress policies actually restrict outbound connections?
- Does the client attach internal `Authorization` or metadata headers?
- Can the cloud workload identity access metadata or management planes?
- Are URL parsers and canonicalization consistent?
- Can proxies or gateways be bypassed?
- Could tenant/admin configs alter stored target URLs?
- Do asset scope and authorization fit the URL fetch feature?

### 16.2. Remediation at trust boundaries

Examples:
- Server selects targets from **approved mappings uneditable by users**.
- Restrict allowed protocols, destinations, and redirects.
- Validate resolved IPs/hostnames and policies at connection time.
- Layer network egress restrictions and least-privilege workload identities.
- Enforce resource caps, timeouts, and max response sizes.
- Never forward sensitive headers to untrusted destinations.
- Maintain network auditing and monitoring.

Allowlists missing redirect/DNS validation or lacking egress enforcement remain bypassable. "Blocking `localhost`" alone is not comprehensive SSRF defense.

### 16.3. Safe retesting

Stand up controlled lab endpoints and team-owned DNS/service fixtures while monitoring egress destinations and HTTP client calls. Never ask scanners to hit live internal metadata, real partner APIs, or unauthorized cloud tenants. Test both an allowed partner URL (positive) and a denied synthetic URL (negative) per policy.

## 17. Handling file upload, path traversal, and resource exhaustion

### 17.1. File upload findings

Risk classes:
- Accepting disallowed file types/policies.
- Raw filenames influencing storage paths.
- Decompression bombs (zip/file) exhausting resources.
- Uploaded files served publicly with dangerous `Content-Type`/`Content-Disposition`.
- Malware lacking quarantine or risk-appropriate scanning.
- Object retrieval missing tenant permissions.
- Path traversal, symlinks, and file races.
- Worker converters exposing vulnerable native libraries.
- Metadata/EXIF/filenames exposing PII or internal paths.

### 17.2. Triage verification checks

- Allowed file types, MIME types, and magic bytes per purpose.
- Size, file count, decompression-depth, and processing-time limits.
- Streaming ingestion and bounded memory.
- Unique opaque object IDs replacing raw client filenames.
- Private-by-default object storage with scoped download authorization.
- Isolated/sandboxed worker converters.
- Quarantine/scanning workflows if required by policy.
- Defined fail behavior when AV/scanners are unavailable.
- Retention, cleanup, and quotas.
- Auditing of allow/deny/failed uploads without logging raw file bytes.

### 17.3. Non-destructive negative tests

Use controlled oversized fixtures, malformed test files, benign marker strings, and synthetic IDs in a sandbox within resource budgets. Never upload live malware or exhaust shared/production services.

### 17.4. Path traversal is not cured by `normalize()` alone

Directory boundary checks may handle `..`, yet symlinks, TOCTOU races, and filesystem permissions still matter. After patching, inspect storage-layer semantics and run negative scenarios; never mark false positive merely upon seeing a `normalize()` call.

## 18. Handling async defects: queues, workers, and "denied yet processed"

### 18.1. Why dynamic tests must look beyond HTTP

Many architectures span:
- HTTP job-creation endpoints.
- Transactional outboxes or queues.
- Background report workers.
- Object storage.
- Notification vendors.
- CDNs and downloads.
- Retries and reconciliation.

An API returning **`202 Accepted`** does not prove an export succeeded securely. Even an API returning **`403`** does not prove no job/file was created if authorization fired too late.

### 18.2. End-to-end flow

~~~mermaid
flowchart LR
    U["Teacher / learner"] --> G["Gateway"]
    G --> A["Learning API"]
    A --> DB[("Classes/Grades DB")]
    A --> Q[["Export Queue"]]
    Q --> W["Report Worker"]
    W --> OS[("Private Object Storage")]
    OS --> DL["Authorized download"]
    A --> AU["Audit Pipeline"]
    W --> AU
    DL --> AU
~~~

### 18.3. Workflow-based finding triage

| Step | What to observe | Side-effect / permission concern |
|---|---|---|
| Request | Actor, class/tenant, action | Client inputs/claims never trusted as identity |
| Authorization | Policy decision and version | Object/tenant relation, deny-by-default |
| Job accepted | Job ID, trusted scoped context | Zero job records created on denial |
| Queue processing | Worker identity and job provenance | Users cannot self-publish privileged jobs |
| Worker authorization | Scope, re-checks, delegation TTL | Stale privileges, duplicates, replays |
| Storage write | Object key and tenant scope | No out-of-scope or public file writes |
| Download | Actor/resource/file authorization | Signed URL TTL and revocation per policy |
| Notification | Recipient and purpose | Notifications never leak grade data |
| Audit | Event correlation | Zero raw grades/tokens; pipeline health |

### 18.4. Temporal and replay tests

In an authorized test environment:
- User submits a valid request, then loses privileges before worker execution.
- Queue delivers duplicate messages under at-least-once semantics.
- Worker restarts after writing a file before acking the message.
- Job is cancelled or tenant status changes.
- File download attempted after actor loses access.
- Client spoofs job ID or `tenantId`.
- Load balancer routes to an instance holding an older policy.

Expected behavior follows the approved **delegated authority model**: some designs allow already-approved jobs to finish, while others require execution-time re-checks. Never force one assumption across all products; test against policy and document assumptions.

### 18.5. "No side effects" requires an observation window

Checking the jobs table immediately after the HTTP response may miss delayed worker execution. Use bounded timeouts or terminal-state assertions across DB, queues, storage, and notifications with cleanup. "No job seen within 50 ms" proves little in an eventually consistent async system.

## 19. False positives in dynamic testing

### 19.1. Common causes

- DAST misreads an HTTP `500` from a benign parser validation error as SQL injection.
- Scanner flags reflected values as XSS despite proper template encoding.
- Missing header on `302`/`404` when policy applies only to sensitive HTML responses (verify exact policy wording).
- Time-based response variance caused by network load.
- Dynamic login expired, leaving the tool unauthenticated.
- WAF/challenge page content misread as exploit output.
- Scanner hit an outdated route or wrong virtual host.
- Vulnerability already fixed in a newer build, making the report stale.
- Echoed test strings lacking unsafe browser execution.
- Rate limits altering status/body and confusing heuristics.

### 19.2. Evidence-backed FP rationale

A solid technical FP verdict states:
- **Rule/threat:** what the scanner alleged.
- **Observation:** payload and response triggering the alert.
- **Alternate cause:** why the signal does not prove the weakness.
- **Verified behavior:** code, config, or runtime test refuting the path.
- **Scope:** target build, endpoint, role, and config.
- **Known limitations:** paths left untested.
- **Reviewer and trigger:** who verified and when to reassess.

Example: "XSS marker reflects in HTML text but is entity-encoded by template version V; browser tests with synthetic payloads produce zero script execution in this context, and template review confirms no raw rendering at this call site. Other views remain outside this verdict."

### 19.3. Never conceal real vulnerabilities

A SQLi payload blocked by a WAF while backend code still concatenates strings is a **mitigated true positive**, not an FP. A service unreachable from the Internet yet exploitable by insiders per the threat model remains valid; **network isolation** alone does not turn a weakness into a false alarm.

## 20. Findings involving tool coverage and health

### 20.1. "No findings" when a scan failed

A scanner might:
- Time out or abort before testing APIs.
- Fail to load the OpenAPI schema.
- Lose login/session state.
- Crawl only the landing page.
- Get blocked by rate limits or WAFs.
- Target a deprecated host.
- Run a profile disabling key security rules.
- Fail to upload reports.
- Hit parser errors dropping events before dashboard ingestion.
- Run a rolled-back tool version or stale policy.

Report such runs as **`INSUFFICIENT_EVIDENCE` / `SCAN_FAILURE`**, never `ZERO FINDINGS`.

### 20.2. Minimum health metrics

- Scan runs started, completed, failed, and skipped.
- Target reachability and identity.
- Auth/login success and protected route coverage.
- Count of routes/operations actually attempted.
- Status code mix and `401`/`403`/`429`/`5xx` trends.
- Enabled rule/plugin counts and config versions.
- Expected test fixtures triggered.
- Tool engine and reporter ingestion errors.
- Scan freshness and next due date.
- Credential expirations and approvals.
- Evidence link availability.

### 20.3. Dashboards must separate security posture from telemetry health

**"No security findings"** means something only when tools ran cleanly on the right target with verified coverage. Otherwise display **`UNKNOWN` / `UNHEALTHY` / `NOT ASSESSED`**. Never paint "clean scan" and "scan never ran" with the same green indicator.

## 21. Root-cause analysis: fix the cause, not just the symptom

### 21.1. Tracing observed boundary behavior back to root cause

Dynamic tests observe **boundary symptoms**: leaked data, wrong access grants, malformed responses, slowdowns, or out-of-policy egress. Root causes may live in:
- Missing gateway/security filters.
- Services lacking object authorization.
- Repository queries missing tenant scope.
- Cache keys or routing mixing tenants.
- Queue workers trusting untrusted messages.
- Overly permissive network/IAM/cloud policies.
- Serializers or templates encoding for the wrong context.
- Query builders concatenating raw identifiers.
- File converters lacking resource bounds.
- Unimplemented identity/session invalidation lifecycles.
- Verbose error handlers and loggers leaking secrets.
- Shared library or framework configs spanning many services.

### 21.2. Symptom → root cause → fix → proof table

| Dynamic symptom | Root cause to inspect | Suggested remediation | Verification |
|---|---|---|---|
| User A reads class B grades | Role-only check, missing tenant/class relation | Object-level policy + scoped data access | Cross-tenant negatives, DB/queue side effects |
| SQLi-like behavior | Raw SQL concatenation | Bind parameters + allowlist identifiers | Code review, safe inputs, DAST/SAST |
| Stored XSS | Raw HTML/DOM sink | Context-aware encoding/sanitization | Browser rendering across all views |
| SSRF | Arbitrary destination/redirect | Approved mapping + egress policy | Controlled endpoints, redirect/egress checks |
| Public report object | Storage policy / signed URL scope | Private storage + authorized download | Anonymous and cross-tenant denials |
| Old token still executes privileged calls | Missing session/privilege revocation semantics | Enforce lifecycle policy | Pre/post-revocation workflow |
| API returns `403` yet worker exports | Authorization checked post-enqueue or worker trusts queue | Authorize pre-enqueue + worker policy | Job/storage/notification assertions |
| File upload spikes CPU/memory | Unbounded processing | Quotas, streaming, isolation, timeouts | Safe resilience fixtures |
| Diagnostic log leaks tokens | Raw request logging | Structured allowlist/redaction + rotate | Synthetic secret canaries, sink review |
| Missing audit event | Broken emission/delivery pipeline | Durable auditing and monitoring | Synthetic end-to-end event, outage tests |

Never close an entire defect class based on "changed one line." Map the **root-cause class** across every related code path and asset in scope.

### 21.3. Fixes can introduce new vulnerabilities

A rushed patch can:
- Disable authentication on health/admin endpoints.
- Block all valid traffic via broken deny-by-default logic.
- Introduce race conditions by separating authZ from mutation.
- Dump raw requests into audit logs.
- Overload databases with unindexed authZ lookups.
- Issue long-lived unrevocable signed URLs.
- Upgrade a dependency and pull in another vulnerable transitive package.
- Trigger a rollback to an older vulnerable image.

Every remediation therefore requires **functional regression + security regression + risk-aligned non-functional tests**.

### 21.4. Accurate status when only mitigated

If root cause remains open while a WAF blocks ingress exploits, mark **`MITIGATED`** with operational monitoring, an owner, expiry, and residual risk. Priority may drop, yet technical status never becomes `FP` or `Fixed`. Where laws or contracts mandate remediation, internal risk acceptance does not waive those obligations.

## 22. Change-controlled remediation workflow

### 22.1. Classifying change types

- **Code fix:** updates to services, controllers, templates, queries, parsers.
- **Configuration fix:** security headers, TLS, CORS, cloud IAM, storage.
- **Dependency fix:** version upgrades, backports, artifact rebuilds.
- **Architecture fix:** privilege separation, scoped queue workers, network segmentation.
- **Operational mitigation:** disabling features, key rotation, access revocation, rate limits.
- **Incident containment:** isolating compromised paths and preserving evidence.
- **Process fix:** adding regression rules, owners, change gates, or monitoring.

### 22.2. Minimum change record for a finding

Capture at minimum:
- Finding IDs, risk, and affected assets.
- Root-cause hypothesis vs. validated cause.
- Remediation design and reviewer.
- Source revision and PR/change ID.
- Pre-release expected tests.
- Migration, configuration, and feature-flag steps.
- Rollback plan and security impact of rolling back.
- Build artifact, version, and digest.
- Deployment plan and affected fleet population.
- Re-scan plan, acceptance criteria, and owner.
- Monitoring/alerting updates.
- Residual risk or exception if partially fixed.

### 22.3. Emergency fixes

During active exploitation, **containment may precede full verification**. Still enforce:
1. Proper approval for incident/feature shutdowns.
2. Impact/availability assessment.
3. Preserving initial evidence and scope safely before mutating state.
4. Applying mitigation and verifying quick negative controls.
5. Developing the root-cause fix.
6. Controlled deployment and testing.
7. Time-bound full-scope retesting.
8. Revoking temporary exceptions once fixed.
9. Post-incident review and tracking residual risk.

Never claim "verified fixed" when holding only mitigation evidence.

## 23. Re-testing post-remediation: four layers to prove

### 23.1. Layer 1: original finding

Restore preconditions that triggered the flaw, run the **minimal authorized test**, and compare expected vs. actual. If the scanner held stale cookies and received `401` everywhere, the original flaw **was never retested**. Restore equivalent authenticated context.

### 23.2. Layer 2: positive and negative controls

- **Positive:** authorized users still complete business workflows.
- **Negative:** unauthorized users are denied.
- **Boundary:** invalid inputs, extreme bounded inputs, expired sessions, tenant mismatches.
- **Sibling paths:** same weakness class across related endpoints.
- **Temporal:** revocation, delayed queues, rollbacks, expirations.
- **Side effects:** DB, queues, storage, emails, logs.

### 23.3. Layer 3: deployment identity

Passing in staging does not prove production runs the fix. Trace `source commit → build ID → artifact/image digest → release approval → deployed digest → runtime config`. Where intrusive production probes are unsafe, combine **production-equivalent tests + deployed config/digest evidence + bounded non-destructive checks**, stating limitations explicitly.

### 23.4. Layer 4: monitoring and operating period

For high-risk issues, closure may require post-rollout observation of:
- Any remaining older instances.
- Security denial and abuse telemetry.
- App and worker error rates.
- Queue lag and duplicate jobs.
- Audit event delivery.
- API response anomalies.
- Config drift or rollback events.

Never infer "zero incidents this week means the vulnerability is gone" without verified logging and detection coverage.

### 23.5. Test outcomes go beyond Pass/Fail

| Outcome | Definition |
|---|---|
| **PASS** | Test ran on right target; expected behavior met; sufficient evidence in scope |
| **FAIL** | Behavior violates acceptance criteria |
| **BLOCKED** | Unmet preconditions/dependencies prevented execution |
| **NOT_RUN** | Not executed |
| **ERROR** | Test tool, lab, or permission failure |
| **INCONCLUSIVE** | Insufficient proof due to noise or limits |
| **NOT_APPLICABLE** | Documented rationale proves check inapplicable |
| **EXCEPTION** | Approved deviation decision; never counts as PASS |

Never count `BLOCKED`, `NOT_RUN`, or `ERROR` as `PASS` to inflate verification metrics.

## 24. Is the fix actually running in production?

### 24.1. Build-to-runtime chain

~~~mermaid
flowchart LR
    C["Fix commit C"] --> B["CI build B"]
    B --> I["Image / artifact digest D"]
    I --> P["Approved release"]
    P --> K["Cluster / runtime digest D"]
    K --> T["Safe runtime retest + config"]
    T --> E["Closure evidence"]
~~~

Mutable image tags like `latest` or `prod` can shift silently. Verify **image digests** for containers and **artifact checksums / build IDs** for JARs or VMs—bound directly to the scanned target, never assumed from environment names.

### 24.2. Fleet-level coverage

Production fleets span:
- Multiple clusters and regions.
- Canary and blue/green deployments.
- Legacy pods or VM instances.
- Scheduled jobs and cronjobs.
- DR standby environments.
- Sidecars and agents.
- Workers running separate images from APIs.
- Rollback targets pointing to old releases.

Re-scanning one endpoint can hit an updated pod while another service or region remains vulnerable. **Affected population** and **live deployed versions** belong inside closure claims.

### 24.3. Rollbacks are security changes

When rolling back to an older image for availability:
- Identify which confirmed findings existed in that older image.
- Engage risk owner / incident commander for risk decisions.
- Apply interim controls if needed.
- Reopen reintroduced technical findings.
- Document the incident and change timeline.
- Redeploy a fixed stable image and retest.
- Update inventories and reports.

**Closing a finding never means the vulnerability cannot return.**

## 25. Re-scan policies, scanner updates, and coverage

### 25.1. Hold conditions comparable for before/after checks

Comparing runs requires knowing:
- Engine and rule changes between original and retest scanners.
- API spec and crawl scope.
- Auth roles and tenant fixtures.
- Request payload classes.
- Target environment and build.
- Browser, network, and proxy configs.
- Policy versions and include/exclude lists.
- Rate limits and WAF behavior.
- Tool errors and sampling.
- Start and end timestamps.

### 25.2. Pair baseline reproduction with current scans

Strong practice:
1. **Reproduce the original finding** under equivalent preconditions (or explain why infeasible).
2. **Run updated scans** to catch variants and new bugs under current rulesets.
3. **Review deltas:** original finding, new findings, removed rules, changed asset scope.
4. **Run manual/domain tests** for business logic missed by generic scanners.
5. **Report limitations** whenever scan coverage shifts.

If a finding ID vanishes after a rule rename, map stable fingerprints or retain evidence instead of auto-closing.

### 25.3. Pipeline failure modes

| Failure | Do not conclude | Required action |
|---|---|---|
| Scanner job timeout | "0 vulnerabilities" | Rerun and restore tool health |
| Session expired | "AuthZ fixed" | Re-authenticate and verify route coverage |
| API URL changed | "Finding disappeared" | Remap targets and inspect legacy/bypass routes |
| WAF blocked all payloads | "Source code fixed" | Separate mitigation from remediation |
| Scanner rule disabled | "No findings" | Restore controls/approvals |
| Stale SCA database | "No CVEs" | Refresh feed and record timestamp |
| Target `503` / unavailable | "Exploit prevented" | Flag availability regression / Unknown |
| Partial report upload | "Scan passed" | Fix ingestion and integrity checks |
| Old image missed in one region | "Fleet fixed" | Deploy/reconcile; mark partial |

### 25.4. Scan history and historical claims

Store original/retest report references, scan policy versions, and artifact IDs. When new advisories or rules land, re-evaluate **older active releases** rather than overwriting history with "latest scan."

## 26. Claim–Argument–Evidence (CAE) for finding closure

### 26.1. Claims must be narrow and conditional

**Illustrative claim:**

> Across inventoried export APIs, report workers, and download paths on release R, environment E, and period T, finding F regarding cross-tenant grade export no longer reproduces under defined negative, positive, and temporal tests. Fixed artifact digests are verified on in-scope targets with zero unauthorized DB/queue/storage/email side effects during testing. Unchecked legacy paths are tracked separately outside this claim.

This is a **writing template**, not real product test evidence.

### 26.2. Argument

1. Finding F was confirmed with an original reproduction.
2. Threats, security objectives, and actor–resource policies are clear.
3. Root-cause fix enforces controls at the right boundary.
4. Approved code, configs, and digests are deployed across affected targets.
5. Re-scans ran cleanly with valid tools, identities, and coverage.
6. Negative tests no longer reproduce unauthorized access.
7. Positive tests confirm valid business flows still operate.
8. Async side effects and alternate routes were checked per risk.
9. Evidence preserves provenance/time without exposing sensitive data.
10. Unknowns/exceptions remain separate; reviewer signed off per policy.

### 26.3. Evidence to attach

- Initial finding/run and redacted reproduction.
- Risk/asset classifications and approved policy requirements.
- Fix PR, commit, build, and deployment records.
- Authenticated API scan reports and coverage metadata.
- Synthetic test cases and execution outcomes.
- DB, queue, file, and audit event logs.
- IAM/config scope where relevant.
- Release, region, and image inventories.
- Independent reviewer decision and closure reason.
- Known limitations, linked findings, and residual risk.

### 26.4. Three levels of effectiveness

| Layer | Question | Evidence |
|---|---|---|
| **Design effectiveness** | Does the fix design eliminate the root cause under the threat model? | Requirements, architecture/policy reviews |
| **Implementation effectiveness** | Do code, configs, and tests on built artifacts implement the fix accurately? | PRs, unit/integration/DAST, scan/binary checks |
| **Operating effectiveness** | Is the fix running and sustained across the stated environment, window, and fleet? | Runtime digests, safe probes, monitoring/drift records |

Passing DAST in staging demonstrates **partial implementation effectiveness**, not production operating effectiveness across every region.

## 27. YAML template for a finding handling record

The template below uses **synthetic values and placeholders**; never use it as real evidence or imply verification occurred. It is an illustrative internal schema, not a standard DAST exchange format.

~~~yaml
finding_id: "DYN-FND-LEARNING-EXAMPLE-042"
title: "Cross-tenant grade export authorization"
source:
  testing_type: "authenticated-api-dynamic-test"
  scan_run: "populate-actual-run-id"
  scanner_name_version: "populate-tool-and-version"
  scan_policy_version: "populate-policy-version"
  api_spec_version: "populate-api-contract"
  observed_at: "populate-timestamp"
  tester: "authorized-security-tester"
target:
  service: "learning-api"
  environment: "production-equivalent-test"
  original_artifact_digest: "populate-original-sha256"
  fixed_artifact_digest: "populate-fixed-sha256"
  deployment_reference: "populate-deploy-record"
  affected_routes:
    - "POST /api/v1/classes/{classId}/export"
    - "GET /api/v1/classes/{classId}/grades"
  related_components:
    - "report-queue"
    - "report-worker"
    - "private-object-storage"
scope:
  actors: ["synthetic-teacher-A", "synthetic-teacher-B"]
  tenants: ["synthetic-tenant-A", "synthetic-tenant-B"]
  exclusions:
    - "Legacy batch export not yet verified"
finding:
  suspected_weakness: "Broken Object Level Authorization"
  technical_status: "CONFIRMED"
  original_evidence: "link-to-redacted-proof"
  expected: "Deny unassigned teacher without export side effects"
  actual: "Unauthorized export job accepted in initial test"
risk:
  data_class: "student-grade-data"
  priority: "populate-approved-risk-rating"
  owner: "Learning Backend service owner"
remediation:
  root_cause: "Role-only policy lacked actor-class relation"
  approved_fix_change: "populate-pr-or-change-id"
  test_plan: "link-to-targeted-tests"
verification:
  re_scan_status: "PENDING"
  authenticated_coverage: "PENDING"
  deployed_digest_reconciled: "PENDING"
  targeted_tests:
    - id: "DYN-T03"
      expected: "Cross-tenant denied, no data disclosed"
      actual: "PENDING"
    - id: "DYN-T14"
      expected: "No unauthorized job or file created"
      actual: "PENDING"
    - id: "DYN-T22"
      expected: "Positive assigned teacher export works"
      actual: "PENDING"
  evidence_locations: []
assessment:
  decision: "INSUFFICIENT_EVIDENCE"
  reviewer: "assign-authorized-reviewer"
  closure_approved: false
  limitations:
    - "Not verified against legacy batch entry point"
  residual_risk_approval: "PENDING"
reassessment_triggers:
  - "New API or worker path"
  - "Authorization policy change"
  - "Rollback or deployment drift"
  - "Scanner coverage failure"
  - "Incident or finding recurrence"
~~~

### 27.1. Keep technical and governance fields separate

`technical_status=CONFIRMED` records that the initial flaw was real; `verification.re_scan_status=PENDING` states the fix awaits verification; `assessment.decision=INSUFFICIENT_EVIDENCE` blocks closure until proven. Never collapse these distinctions into a single `fixed=true` boolean.

### 27.2. Managing linked findings and duplicates

One root cause can span multiple URLs, roles, or services. Even when consolidated into a parent ticket, track **all affected variants** and tests. If one variant remains unpatched, mark the parent `PARTIALLY_FIXED` or needs-review instead of deleting the variant to report full closure.

## 28. Verifiable finding handling requirements catalog

Codes **`DYN-REQ-001`…`DYN-REQ-030`** are **illustrative internal lesson conventions**, not official control IDs published by OWASP, NIST, or any DAST vendor.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| **DYN-REQ-001** | Every dynamic finding has a unique ID and scan/test source | Run ID, target, tool/timestamp, owner |
| **DYN-REQ-002** | Verify tool health prior to triage | Failed/partial runs never mark Pass |
| **DYN-REQ-003** | Dynamic scans hold explicit authorization/ROE | Approved targets, rate/stop/cleanup records |
| **DYN-REQ-004** | Target identity and build/config clearly captured | Service/env/digest/version links |
| **DYN-REQ-005** | Authenticated scans include coverage proof | Actors/sessions/roles/tenants and protected routes |
| **DYN-REQ-006** | Findings capture expected vs. actual behavior | Safe reproduction and technical rationale |
| **DYN-REQ-007** | Evidence is redacted and stored under access controls | Zero raw tokens/grades; provenance/ACLs |
| **DYN-REQ-008** | FPs and unknowns kept separate from verified items | Reviewer sign-off and taxonomy tests |
| **DYN-REQ-009** | Severity reflects contextual risk | Impact/exposure/preconditions/controls |
| **DYN-REQ-010** | Confirmed findings carry owners and timelines | SLAs, escalation/ack tracking |
| **DYN-REQ-011** | Affected paths and assets inventoried | Route/service/region/tenant population |
| **DYN-REQ-012** | Root-cause remediation reviewed | Requirement and code/config/change evidence |
| **DYN-REQ-013** | Retest plans include positive controls | Legitimate business actions continue working |
| **DYN-REQ-014** | Negative tests cover resource, tenant, and role boundaries | Unauthorized actors denied with zero disclosure |
| **DYN-REQ-015** | Side effects inspected where relevant | DB/queue/storage/vendor/audit outcomes |
| **DYN-REQ-016** | Async, replay, and revocation behaviors verified | Worker/job/TTL/re-check tests per policy |
| **DYN-REQ-017** | DAST/SAST/SCA/cloud methods matched to weakness class | Method selection rationale |
| **DYN-REQ-018** | Scanner policies, rulesets, and deltas carry provenance | Tool/config/current scan vs. baseline |
| **DYN-REQ-019** | Fixes bind to source, build, and deployment | Commit/build/image digest/runtime |
| **DYN-REQ-020** | Fleet rollout leaves zero affected instances | Actual inventory reconciliation |
| **DYN-REQ-021** | Scan timeouts, `401`s, and WAF blocks never yield zero-findings Pass | Unknown/error/coverage gates |
| **DYN-REQ-022** | Regression tests verify sibling paths | Root-cause class coverage |
| **DYN-REQ-023** | Mitigations/acceptances preserve underlying technical verdict | Risk approval/expiry/compensating controls |
| **DYN-REQ-024** | Closures require evidence and reviewer sign-off | Verified vs. accepted/FP reason codes |
| **DYN-REQ-025** | Findings reopen on rollbacks or regressions | Trigger/event tests |
| **DYN-REQ-026** | Exceptions and limits transparently reported | Ownership, scope, action/deadlines |
| **DYN-REQ-027** | Scan reports enforce retention and confidentiality | IAM/backup/evidence references |
| **DYN-REQ-028** | Scan platform health monitored continuously | Credentials, coverage, job errors, rule drift |
| **DYN-REQ-029** | Metrics use accurate populations and states | Reopened/partial/unknown never counted Fixed |
| **DYN-REQ-030** | Continuous assurance sustained over time | Change/advisory/incident reassessment records |

### 28.1. A concrete requirement example

**DYN-REQ-024 — Closure evidence and reviewer**

- **Risk:** technical defect unpatched while ticket closes because a tool reported zero findings.
- **Population:** confirmed high-impact findings in critical services.
- **Trigger:** owner requests `Verified Fixed` or closure.
- **Required:** root-cause fix/change, deployed artifact identity, valid re-scan/test coverage, positive/negative tests, finding-appropriate side effects/variants, and known limits.
- **Failure behavior:** missing/failed scan → `INSUFFICIENT_EVIDENCE`; retest reproduces → `STILL_PRESENT`; incomplete fleet → `PARTIALLY_FIXED`.
- **Approval:** independent/authorized reviewer; risk acceptance tracked separately.
- **Evidence:** immutable run refs, source/deploy versions, actual results, assessment date, owner.
- **Reopen:** rollback, newly discovered affected path, security regression, or incident.

### 28.2. Apply requirements by risk, not mechanically

Do not force every TLS header finding to test queue side effects, and never use SCA to verify object authZ. Select requirements according to **weakness class, threat model, relevant trust boundaries, and business criticality**.

## 29. Matrix of 40 tests for the finding lifecycle

Codes **`DYN-T01`…`DYN-T40`** form an illustrative catalog, not a mandatory suite for every finding. Several require synthetic fixtures, sandboxes, explicit authorization, or separate approvals. **Test oracles** must derive from requirements, business policies, and baseline evidence—never solely from scanner outputs.

| Test ID | Scenario | Expected / verification |
|---|---|---|
| **DYN-T01** | Scan API on right target/build | Report binds to service/environment/digest |
| **DYN-T02** | Scanner token expires | Coverage gap flagged; never Pass |
| **DYN-T03** | Cross-tenant read by actor A on resource B | Denied / zero data disclosure |
| **DYN-T04** | Assigned teacher reads own class | Positive control passes |
| **DYN-T05** | `TEACHER` role tries modifying admin permissions | BFLA negative test denies |
| **DYN-T06** | Unauthenticated caller hits protected API | Rejected per authN policy |
| **DYN-T07** | Token revoked before privileged action | Enforces lifecycle policy |
| **DYN-T08** | Spoofed tenant/role header | Server ignores unchecked client claims |
| **DYN-T09** | SQL input with special characters | Never alters SQL syntax; feature works |
| **DYN-T10** | Dynamic `ORDER BY` raw identifier | Rejected / mapped via server allowlist |
| **DYN-T11** | Stored text rendered in HTML context | No out-of-policy script execution |
| **DYN-T12** | Stored data displayed in admin/email views | Context-appropriate encoding/sanitization |
| **DYN-T13** | CSRF on cookie-authenticated mutation | Zero out-of-policy state change |
| **DYN-T14** | Denied export request | Zero unauthorized jobs, files, or notifications |
| **DYN-T15** | Worker receives out-of-scope job | Refuses execution under broad service IAM |
| **DYN-T16** | Queue message replay/duplicate | Enforces idempotency and authZ semantics |
| **DYN-T17** | Assignment revoked before worker executes | Outcome matches approved delegation/re-check model |
| **DYN-T18** | Private report downloaded by foreign tenant | Denied; leaks neither content nor metadata |
| **DYN-T19** | SSRF targeting disallowed synthetic host | Blocked by HTTP client / network policy |
| **DYN-T20** | SSRF redirect outside sandbox allowlist | Redirect/egress policy blocks |
| **DYN-T21** | Synthetic path traversal / file ID probe | Cannot reach out-of-scope files |
| **DYN-T22** | Valid report export | Positive flow and audit succeed |
| **DYN-T23** | Oversized / deeply nested file upload | Bounded rejection; zero lab DoS |
| **DYN-T24** | Synthetic secret canary on error paths | Never leaks into in-scope sinks |
| **DYN-T25** | Scanner times out or aborts | `FAILED`/`UNKNOWN`, never zero findings |
| **DYN-T26** | Scanner receives `401` on all protected routes | Auth/coverage alert and retest required |
| **DYN-T27** | API crawl misses sensitive route | Coverage gap surfaced |
| **DYN-T28** | Scanner rule disabled without approval | Policy deviation flagged |
| **DYN-T29** | Tool update renames finding ID | Stable mapping/review; no auto-close |
| **DYN-T30** | WAF blocks probe while source remains flawed | `MITIGATED` TP, not FP |
| **DYN-T31** | Patch committed in repo while runtime image stays old | Closure blocked |
| **DYN-T32** | One cluster/region still runs vulnerable image | `PARTIALLY_FIXED` / fleet gap |
| **DYN-T33** | Rollback to vulnerable version | Reopen/alert and risk review |
| **DYN-T34** | Negative tests pass while positives return `503` | Fail/inconclusive, not fixed |
| **DYN-T35** | Scanner report stores raw tokens/cookies | Redaction/access controls enforce hygiene |
| **DYN-T36** | Technical TP has accepted risk | Separate risk decision; never marked FP |
| **DYN-T37** | Report lacks build/role/test IDs | `INSUFFICIENT_EVIDENCE` |
| **DYN-T38** | One endpoint patched while sibling bypass remains | Partial remediation; retest |
| **DYN-T39** | Critical finding closed without independent review | Closure gate rejects |
| **DYN-T40** | New service/API alters access policy | Reassessment trigger/ticket generated |

### 29.1. Grouping tests by target

- **Tool QA:** DYN-T01, T02, T25–T29, T35, T37.
- **Security behavior:** T03–T24, T34, T38.
- **Fix/deployment:** T31–T33.
- **Governance/risk:** T30, T36, T39, T40.

A single test can serve multiple groups. Never report "40/40 passed" when unrelated tests never ran. Report **selected tests, N/A rationales, actual outcomes, and test populations**.

### 29.2. Check beyond response statuses

When findings affect data access or transactions, expected outcomes include:
- HTTP/API responses matching security semantics.
- Zero sensitive data in responses or errors.
- Zero unauthorized durable DB mutations.
- Zero unauthorized jobs, outbox rows, or files generated.
- Zero misdirected notifications.
- Compliant audit events free of secrets.
- Legitimate actions functioning normally.
- Known environment/runtime versions and observation windows.

### 29.3. Why scanner tests and business tests stay distinct

DAST may observe `403` while remaining blind to a worker running asynchronously. Domain tests track job states while ignoring HTTP security headers or TLS. Combine **scanner findings, behavioral tests, and runtime evidence**, as each proves a different claim.

## 30. Comprehensive case study: multi-tenant grade export

### 30.1. Architecture and objectives

A Java learning system includes:
- Instructor browser client.
- Authenticated API gateway.
- Learning API Spring service.
- PostgreSQL storing classes, learners, and grades.
- Export job queue.
- Report worker packaging files.
- Private object storage.
- Download endpoints or signed URLs.
- Security auditing and monitoring.

**Objective:** only instructors assigned to a class may export its grades; denials trigger zero side effects; downloads remain access-controlled.

### 30.2. Hypothetical finding timeline

| Time | Event | Evidence needed |
|---|---|---|
| T1 | DAST/API test sees teacher A submit a job for class B | Actor/context, request, job ID |
| T2 | Test owner confirms A lacks assignment to B | Business policy, DB fixture |
| T3 | AppSec confirms BOLA on export endpoint | Reproduction, trace, impact |
| T4 | API team adds per-class policy | Code/PR/change record |
| T5 | Staging API denies properly | Negative/positive tests |
| T6 | Worker still processes replayed job B | Queue/storage evidence |
| T7 | Worker-side policy and job signatures fixed | New build/config/digest |
| T8 | Re-scans and E2E tests pass in scope | Test outcomes, scanner metadata |
| T9 | All API/worker images rolled out | Live runtime digests |
| T10 | Reviewer evaluates evidence and residual gaps | Assessment and decision |

Timestamps and data are **hypothetical** and assert no breach of any real system.

### 30.3. Two findings or one?

Teams can track one parent **Cross-tenant grade export** covering API and worker paths, or split findings by technical root cause. Either works per tracker policy, provided you retain:
- API role-only flaw.
- Worker trusting unverified jobs/authority.
- Storage download authorization.
- Distinct evidence and tests.
- Distinct owners and fixes.
- Claims strictly bounded to verified scope.

If the API is fixed while the worker remains vulnerable, keep overall status at **`PARTIALLY_FIXED`**—never close globally because HTTP looks clean.

### 30.4. Negative test plan

| Actor / action | Expected API | Expected downstream |
|---|---|---|
| Teacher A exports unassigned class B | Deny | Zero jobs, files, or emails |
| Teacher A exports assigned class A | Allow/Accepted | Valid scoped job, private file |
| Tenant A actor downloads tenant B file | Deny | Zero data disclosure |
| Spoofed client tenant header | No privilege change | Worker ignores client scope |
| Unauthorized queue producer sends forged job | Rejected per service policy | Zero worker data access |
| Privileges revoked pre-execution | Matches approved delegation model | Zero out-of-policy behavior |
| Replay same valid job message | Idempotent outcome | Zero duplicate unauthorized effects |
| Old vs. new worker image | Mismatch detected | Closure blocked if old image remains |

### 30.5. Parallel incident/exposure assessment

If a flaw caused live data exposure, root-cause fixes and retests **do not complete the response**:
- Investigate prior unauthorized exports.
- Preserve audit logs and job/file access records.
- Identify affected users, tenants, and time windows.
- Contain or revoke leaked signed URLs where needed.
- Engage Privacy/Legal on applicable duties.
- Mitigate vendor notification or retrieval impact.
- Document residual uncertainty.

Never paste full gradebooks into evidence stores or issue trackers merely to prove a finding.

### 30.6. Sample assurance conclusion

> **Verified in scope:** Inventoried APIs, queue workers, and download paths running the inspected release digests no longer reproduce cross-tenant exports with synthetic actor–resource fixtures; denied requests produce zero unauthorized downstream side effects within the observation window; positive authorized export flows operate properly.  
> **Limitations:** Legacy batch exports and vendor-managed flows lack full evidence and remain tracked as separate gaps.  
> **Actions:** Complete testing on remaining paths, sustain runtime digest reconciliation, monitor role/policy drift, and reopen findings on regression.

This is a **conclusion template**, not live production evidence.

## 31. Case study 2: noisy scanner flags SQL injection

### 31.1. Observation

DAST suspects SQL injection on a query parameter after sporadic HTTP `500`s and timing variance. Engineering replies "SQLi is impossible because we use an ORM." AppSec lacks full code paths and DB logs.

### 31.2. Key questions

- Does the endpoint truly use parameterized ORM queries or raw native SQL?
- Do inputs enter SQL identifiers or sort fragments?
- Did `500`s originate from input parsers, connection pools, WAFs, or the DB?
- Did network load skew timings?
- Did the scanner use valid actors, targets, test data, and versions?
- Do other responses or behaviors corroborate injection?
- What are DB privileges and data classifications?
- Do sibling routes use raw query builders?
- Is safe reproduction with synthetic data feasible in the lab?

### 31.3. Reasonable next steps

1. Hold at **`NEEDS_VALIDATION`** until evidence suffices.
2. Gather redacted requests/responses and error correlation IDs.
3. Review source ORM/native query construction.
4. Run safe integration tests confirming inputs bind as values without altering syntax.
5. Run scoped generic scanner probes if needed.
6. Separate tool FPs from real error-handling bugs.
7. If raw concatenation exists, remediate and retest.
8. If queries parameterize safely and heuristics misfired, record FP with rationale/context.
9. Evaluate BOLA/tenant scoping separately; a SQLi FP never proves the endpoint is secure.

### 31.4. Avoid both extremes

- **Auto-FP:** dismissing alerts pre-verification due to scanner imprecision.
- **Auto-TP:** assuming attackers can dump the DB solely from a `500`.

Security assurance demands evidence proportional to the claim and risk.

## 32. Case study 3: finding "fixed" while production lags

### 32.1. Scenario

Staging scans confirm object storage is private, yet production retains a public-read bucket policy in a secondary region due to a manual override despite updated IaC on `main`.

### 32.2. Triage and closure

- **Design/code evidence:** updated IaC.
- **Implementation test:** staging policy and negative access tests pass.
- **Operating evidence:** live effective IAM/bucket policy remains public in one target.
- **Technical status:** `PARTIALLY_FIXED` or `STILL_PRESENT` per scope—never `VERIFIED_FIXED`.
- **Actions:** remediate drift/effective policy, audit alternate accounts/regions, verify anonymous and unauthorized access denials, log change/incident impact where warranted.
- **Residual risk:** evaluate based on data sensitivity and exposure window.

A green CI dashboard cannot override live cloud state.

## 33. Case study 4: secret removed from code yet still active

### 33.1. Scenario

Dynamic testing/error logs caught a bearer token in responses/logs. Engineering removed the debug log line, and re-running DAST found no token. Yet the old credential remained valid after sitting in logs for days.

### 33.2. Verification steps required

- Token/credential revoked or rotated per policy.
- All affected services updated securely to new credentials.
- Raw logging removed across source, gateways, and clients.
- Synthetic canary tests show zero leaks across in-scope sinks.
- Logs, artifacts, histories, and caches reviewed per retention/incident policy.
- Log readers and potential token abuse assessed.
- Incident impact and notification obligations evaluated where applicable.
- Positive/negative tests confirm zero service breakage.
- Closure and exposure uncertainty reported separately.

**Seeing no token in fresh responses does not eliminate risk from the exposed credential.**

## 34. Remediation outcomes and handling deviations

### 34.1. Classifying post-fix observations

| Post-fix observation | Technical state | Next action |
|---|---|---|
| Original weakness reproduces | `STILL_PRESENT` | Reopen root-cause fix |
| API patched yet worker bypasses | `PARTIALLY_FIXED` | Expand scope; patch worker |
| Scanner lost authentication | `INSUFFICIENT_EVIDENCE` | Repair credentials; retest |
| Tool error/timeout | `INSUFFICIENT_EVIDENCE` | Fix pipeline; rerun |
| New build passes while prod runs old digest | `DEPLOYMENT_GAP` / `PARTIAL` | Roll out and reconcile |
| WAF blocks while source stays vulnerable | `MITIGATED` | Review risk/controls; plan permanent fix |
| Finding hypothesis refuted by evidence | `FALSE_POSITIVE` | Record rationale, review/trigger |
| Requirement inapplicable in stated scope | `NOT_APPLICABLE` | Document scope |
| Root cause fixed; tests and deploy verified | `VERIFIED_FIXED` | Independent closure decision |
| Real violation formally accepted | `RISK_ACCEPTED` | Deadline, compensating controls, monitoring |
| Flaw recurs post-release | `REOPENED` | Incident/finding lifecycle |

### 34.2. Root-cause remediation beats "fixing the scanner"

A tool flags XSS in HTML text; a developer alters one response to suppress the marker so the scanner quiets down. If the UI still feeds `innerHTML` unsafely on another route, underlying XSS persists. Patch the **unsafe sink/encoding** and verify with context-specific tests instead of dodging scanner signatures.

### 34.3. Reviewer closure checklist

Reviewers should confirm:
1. Technical verdict and affected population are well-founded.
2. Remediation/mitigation aligns with security requirements.
3. Fix code, configs, and build identities are verified present.
4. Targeted re-scans and current scans are valid.
5. Positive, negative, and side-effect tests match risk.
6. Zero blockers or unknowns were counted as Pass.
7. Limitations and exceptions have assigned owners.
8. Business/incident impacts were handled or tracked separately.
9. Evidence is protected and traceable.
10. Reopen and monitoring triggers are recorded.

### 34.4. Closure does not erase historical exposure

Patching a bug today does not prove **nobody exploited it previously**. Data-exposure incidents require separate incident/privacy workflows and exposure investigations. Retain finding histories per policy for audits, incidents, and recurrence prevention.

## 35. Continuous dynamic testing and finding monitoring

### 35.1. Assurance loop

~~~mermaid
flowchart TD
    R["Threat / security requirement"] --> T["Dynamic test plan"]
    T --> S["Authorized scan + behavioral tests"]
    S --> F["Validated findings + evidence"]
    F --> M["Risk priority / remediation"]
    M --> V["Retest + deployed proof"]
    V --> C["Closure review"]
    C --> O["Monitor scanner health + controls"]
    O --> H{"System, threat, config changes?"}
    H -->|"Yes"| R
    H -->|"No"| O
~~~

### 35.2. Reassessment triggers

- New API endpoints, GraphQL/gRPC operations, or admin routes.
- Changes to identity providers, tokens, sessions, roles, or tenant models.
- Changes to gateways, WAFs, CORS, CSRF, or auth policies.
- Changes to cache keys, queues, workers, or file download paths.
- Dependency, framework, template, or serializer upgrades.
- Database permission, tenancy, or storage policy updates.
- Multi-region deployments, rollouts, or rollbacks.
- New data sensitivity classifications or business workflows.
- Fresh vulnerability advisories or penetration test findings.
- Security incidents, detection alerts, or bug bounty reports.
- Scanner tool, ruleset, credential, or API schema changes.
- Scope/asset-discovery shifts or growing unknown components.
- Approaching risk-acceptance deadlines, expired exceptions, or SLA breaches.

### 35.3. Role of automation

Automation can:
- Open findings from scanner reports.
- Deduplicate via stable fingerprints.
- Assign service owners from asset registries.
- Route tickets by severity.
- Trigger scans/retests on releases or changes.
- Flag missing evidence and expired exceptions.
- Detect image/config drift and reopen findings.
- Alert on scanner auth/crawl failures.
- Render coverage and SLA dashboards.

However, **automation cannot invent business authorization understanding**. It depends on accurate policy definitions and fixtures; high-impact findings still require human review and authorized risk decisions.

### 35.4. Running on a schedule is not full evidence

A daily scanner crawling only the landing page yields weak assurance. Measure **target population, authenticated route coverage, rule health, executed tests, evidence freshness, and fix deployments**—not scan job counts.

## 36. Metrics: measuring finding handling honestly

### 36.1. Useful metrics

| Metric | Purpose | Caution |
|---|---|---|
| **Valid scan coverage** | % of target/route population validly scanned | Running a scanner does not mean routes were tested |
| **Authenticated route coverage** | Protected operations reached under valid roles | HTTP `200` login pages do not count |
| **Time to triage** | Lag from finding to evidence-backed verdict | False positives may require deeper analysis |
| **Confirmed high-risk open findings** | Remaining active security exposure | Counts do not express blast radius |
| **Time to contain** | Lag from discovery to emergency impact reduction | Contained is not fixed |
| **Time to fix deployed** | Fixes running on affected live assets | Repo merge is insufficient |
| **Time to verified closure** | Deployed fix to retest/reviewer decision | Fast closure does not guarantee correctness |
| **% confirmed findings with targeted retest** | Behavioral verification breadth | Must span positive, negative, and side-effect checks |
| **% verified closures with runtime digest proof** | Build→deploy traceability | One digest may miss fleetwide drift |
| **% findings `PARTIALLY_FIXED`** | Remaining unpatched scope | Never fold into fixed |
| **% `INSUFFICIENT_EVIDENCE`** | Unknowns and evidence debt | Enforce consistent status definitions |
| **Reopened findings** | Regressions, rollbacks, drift | Increases may reflect sharper detection |
| **Scan tool error rate** | Evidence source reliability | Without error tracking, "0" is untrustworthy |
| **High-risk finding SLA breaches** | Policy responsiveness | Accepted exceptions differ from fixed |
| **Expired exceptions** | Governance debt | Accepted risk does not expire away the bug |
| **Missing asset/owner rate** | Inventory/ownership hygiene | Denominator requires an independent asset/fleet source |
| **False-positive reversal rate** | Triage accuracy | Preserve evidence justifying verdict flips |
| **Remediation regression rate** | Fix durability | Track by version and affected path |
| **% critical findings with redacted/protected evidence** | Privacy and evidence hygiene | Redaction does not replace provenance |
| **Mean time to verify scanner outage** | Assurance availability | Never confuse tool uptime with coverage |

### 36.2. Always publish the denominator

Saying "95% of findings resolved" means little unless you specify:
- Are you counting candidate alerts or confirmed vulnerabilities?
- Does one flaw across 100 hosts count as 1 finding or 100 instances?
- Does "resolved" mean fixed in code, deployed, retested, risk-accepted, or false positive?
- How many scans failed or remain unknown?
- Are tenants, regions, or services missing?
- Are SLAs or exceptions expired?
- Are reopened findings still counted closed on dashboards?

Metrics must state **time windows, sources, numerators, denominators, state definitions, and exclusions**.

### 36.3. Avoid KPIs that incentivize gaming

A "0 critical findings" target pushes teams to:
- Disable rules.
- Downgrade severities without rationale.
- Relabel TPs as FPs.
- Close tickets prior to retesting.
- Hide scanner errors from dashboards.
- Drop legacy systems from inventories.

Combine **risk-weighted open TPs, time-to-verify, coverage quality, scanner health, retriage/reopen counts, and exception governance**, auditing samples periodically.

## 37. RACI: dividing accountability and review

R = Responsible, A = Accountable, C = Consulted, I = Informed. This table is a **reference model** to adapt to your organization.

| Activity | Developer / Tech Lead | AppSec / Assurance | QA / Tester | Platform / SRE | Product / Risk Owner |
|---|---|---|---|---|---|
| Finding intake & source check | C | A/R | R | C | I |
| Safe repro / scan authorization | C | A | R | R (support) | C |
| Technical verdict (TP/FP/Unknown) | C | A/R | R | C | C |
| Business impact / priority | C | R | C | C | A |
| Incident containment | R | R | C | R | A (per authority) |
| Root-cause remediation | A/R | C | R (tests) | R (config/deploy) | C |
| Build/release artifact mapping | C | C | C | A/R | I |
| Positive/negative/async retest | R | A/R (review) | R | R (runtime verify) | C (policy) |
| Scan tooling/ruleset health | C | A (policy) | R | R (ops) | I |
| Closure evidence/approval | C | A/R | R | R | C |
| Risk acceptance/exception | C | C | C | C | A/R (per authority) |
| Continuous monitoring/reopen | R (code) | A/R (security) | R (tests) | R (runtime) | C |
| Privacy/legal incident handling | C | C | I | C | A (when delegated) |

### 37.1. Independent reviewers

For high-impact findings, reviewers should:
- Not rely solely on developer self-attestation.
- Understand business policies and attack preconditions.
- Hold access to inspect evidence and target identities.
- Review negative, positive, and side-effect tests.
- Confirm exclusions and remaining uncertainty.
- Know who holds authority to accept residual risk.

When one person serves as both developer and security reviewer in a small team, mitigate conflicts via peer approval, recorded rationale, and periodic independent risk reviews.

### 37.2. Vendor and third-party findings

For managed SaaS, buyers often lack permission for intrusive testing. Require:
- Supplier reports/attestations matching exact product, version, and period.
- Incident and advisory notification workflows.
- Testing across API boundaries you control.
- Contractual audit/access rights where applicable.
- Tenant/customer-side compensating controls.
- Explicit evidence gaps and residual-risk owners.
- Never claim a vendor bug is fixed solely because a "support ticket closed."

## 38. Common mistakes

**"Scanner reported a finding so a vulnerability definitely exists."** Verify rules, targets, reproduction, expected policy, and false-positive possibilities.

**"Scanner stopped alerting post-fix so it's fixed."** The scanner may have lost auth, dropped coverage, or hit a different target.

**"HTTP 403 proves zero data leaked."** Queues, files, caches, and notifications can still trigger side effects.

**"Testing only the original URL suffices."** Root causes often affect sibling paths, workers, and direct APIs.

**"One failed repro proves false positive."** Preconditions, roles, timings, WAFs, configs, and data states may differ.

**"A passing unit test proves production."** Require artifact, runtime config, and deployment/fleet verification.

**"WAF blocks attacks so the vulnerability is gone."** That is mitigation carrying residual risk.

**"PR merged means finding resolved."** Builds, rollouts, old images, and workers may lag behind.

**"Daily scans ensure high coverage."** Crawling only the landing page gives low confidence.

**"403/429/503 from the scanner mean proper denial."** They often reflect auth/crawl failures or availability problems.

**"No alerts means zero exploitation."** Logging, detection, and source coverage may have gaps.

**"Secret gone from fresh logs means safe."** Exposed credentials still valid may need revocation, rotation, and incident review.

**"A High scanner rating determines priority alone."** Factor in business impact, exposure, preconditions, and controls.

**"Duplicate findings can drop secondary paths."** Duplicates must still retain affected cases and verification.

**"False positive and not applicable are identical."** Invalid technical rules vs. out-of-scope targets require different proof.

**"Risk accepted means fixed."** Acceptance is a governance decision, not a technical state change.

**"One clean region means the whole fleet is clean."** Reconcile populations and live image/config versions.

**"Rollbacks do not affect closed findings."** Older versions can reintroduce patched flaws.

**"No positive control needed if negative tests deny."** A `503` service outage makes negative tests look clean.

**"DAST returning 0 findings means zero vulnerabilities."** DAST has blind spots across business logic, unvisited routes, native dependencies, and runtime layers.

**"More raw logs is always better."** Scans/reports capture PII and tokens; enforce data minimization and confidentiality.

**"Risk acceptance erases legal duties."** Regulatory and contractual obligations persist despite internal exceptions.

**"Remediate only after proving full exploitation."** Credible vulnerability evidence justifies triage and risk response without risky destructive exploits.

**"No monitoring needed after closure."** Code edits and rollbacks invalidate prior assumptions and controls.

## 39. Hands-on exercises

### Exercise A — Finding or mere observation?

DAST sends a special character, gets HTTP `500`, and flags Critical SQL injection. Design a triage plan separating parser errors, WAFs, DB errors, and query syntax manipulation. State TP/FP/Unknown criteria and data never to pull from production.

### Exercise B — Multi-tenant authorization

Teacher A can call `GET` grades for tenant B. Write the actor/resource matrix, expected policy, safe reproduction, affected assets, risk, and closure tests, including positive controls for the assigned instructor.

### Exercise C — API returns 403 yet worker creates files

Post-fix, the API returns `403` on unauthorized calls, yet a job record is inserted and the worker runs 3 seconds later. Document root cause, observation windows, DB/queue/storage/audit assertions, and closure criteria.

### Exercise D — Scanner loses session

A scanner finishes with "0 findings," yet 80% of protected routes returned `401` after its OAuth token expired mid-run. Classify the scan outcome, fix the profile, measure coverage, and define policies preventing a Pass mark.

### Exercise E — XSS contexts

An input renders safely in HTML text yet injects raw into inline JavaScript on an admin page. Classify both findings, design context-specific tests and remediation, and avoid suppressing the whole template.

### Exercise F — SQL injection via ORDER BY

An app uses `PreparedStatement` for `WHERE` clauses yet concatenates a `sort` query param into SQL syntax. Propose remediation via server-side allowlists, negative/positive tests, and SAST/DAST evidence.

### Exercise G — SSRF

An import API accepts only partner IDs, yet a partner endpoint issues HTTP redirects. Identify who controls destinations and trust boundaries; design allowed/disallowed synthetic endpoints, egress monitoring, and redirect policy tests without probing out-of-scope resources.

### Exercise H — Sessions and recovery

After logout, the API still accepts old tokens under certain conditions. Identify the approved token lifecycle (stateless vs. revocable), test expected expiry/revocation, gateway/backend parity, and evidence.

### Exercise I — Secrets in DAST reports

A scanner saved raw `Authorization` headers into a widely shared report while the token remained valid. Outline containment, revocation/rotation, evidence hygiene, scanner config fixes, retesting, and incident review.

### Exercise J — Rollback

A new release fixed BOLA, yet an outage forced a production rollback to the vulnerable image. Define reopen triggers, interim risk approvals/mitigations, monitoring, safe retests, deployment timelines, and subsequent closure.

### Exercise K — Public cloud storage access

DAST finds an anonymously readable object. IaC blocks public access, yet one region stays public via drift. Establish technical status, affected population, effective policy tests, containment, and evidence.

### Exercise L — File uploads and resource budgets

A scanner observes server slowdowns on large files. Design safe lab tests with size/depth/time bounds, CPU/memory telemetry, stop conditions, and positive/negative cases without causing out-of-scope DoS.

### Exercise M — SLAs and technical states

Across 20 confirmed findings: 8 are Fixed Deployed (only 5 retested), 4 mitigated by WAF, 3 risk accepted, 2 partially fixed, and 3 scanner jobs failed (categories may overlap). Design a non-double-counting dashboard that never conflates Fixed Deployed with Verified.

### Exercise N — Evidence record

Author a YAML finding record for an API issue capturing tool/version, route, actor/role/tenant, original observation, risk, owner, fix, tests, deployed image digest, reviewer, and limitations—using zero real PII or tokens.

### Exercise O — Claim–Argument–Evidence

A staging DAST report passes, yet production lacks a digest inventory and worker/download paths went untested. Draft the strongest defensible claim, argument/evidence, gaps, and next steps without claiming end-to-end remediation.

### Exercise P — 90-day program

Design a 90-day plan for a Java engineering team:
1. Standardize finding taxonomy and schemas.
2. Inventory critical endpoints, services, tenants, and owners.
3. Define rules of engagement for DAST/fuzzing.
4. Build synthetic actors and role matrices.
5. Integrate scan health and coverage dashboards.
6. Write targeted regression tests for BOLA/SQLi/XSS.
7. Bind retests and build/deploy identities into CI/release flows.
8. Establish reviewer, exception, and risk-acceptance governance.
9. Standardize evidence privacy and handling.
10. Drill rollbacks and finding reopening.
11. Track false positives, unknowns, verification time, and coverage.
12. Publish assurance reports with scope, limitations, and action owners.

### Exercise Q — Mixed case study

A platform reports:
- 500 dynamic scanner alerts, 150 confirmed TP.
- 130 FP alerts with reviewer rationale.
- 80 untriaged alerts, remainder duplicates/N/A/other.
- One "0 vulnerabilities" scan actually hit only the login page.
- 30 findings closed by developers on PR merge while 10 regions run old images.
- 4 findings WAF-mitigated without root-cause fixes.
- 6 expired exceptions.
- One legacy batch worker able to read all gradebooks.

Tasks:
1. Build a taxonomy/status report noting calculations blocked by missing data.
2. Identify the top 5 risk scenarios needing action.
3. Specify target/identity/coverage gates before trusting scanner output.
4. Write a remediation plan spanning APIs and workers.
5. Design positive, negative, and side-effect tests.
6. Define closure evidence per finding category.
7. Separate mitigations, accepted risks, FPs, and verified fixes.
8. Propose metrics and upcoming review triggers.

## 40. Finding handling checklist for dynamic testing

Checklists verify process discipline, **never claiming all vulnerabilities are eliminated**.

- [ ] Tests/scanners hold clear authorization and rules of engagement.
- [ ] Target assets, environments, endpoints, builds/configs/versions, and timestamps recorded.
- [ ] Tools, rulesets, scan policies, credentials, and coverage verified.
- [ ] Scanner errors, partial runs, auth failures, and timeouts surfaced distinctly.
- [ ] Findings carry unique IDs, root-cause hypotheses, affected assets, and owners.
- [ ] Original observations, expected/actual behaviors, and reproductions preserve redacted evidence.
- [ ] Business policies, trust boundaries, and actor/resource relations are clear.
- [ ] Technical validity separates TP, FP, Unknown, Not Applicable, and Duplicate.
- [ ] Failed exploitation or low risk is never automatically marked FP.
- [ ] Severity/priority weighs impact, exposure, preconditions, controls, and uncertainty.
- [ ] High-risk findings are triaged and escalated per policy.
- [ ] Mitigations/containment kept distinct from permanent root-cause fixes.
- [ ] Remediation acceptance criteria are testable rather than vague ("fix code").
- [ ] Fix commits, builds, artifact digests, and live deployed versions reconciled.
- [ ] Affected paths, services, roles, tenants, regions, and workers inventoried.
- [ ] Positive controls confirm legitimate actions keep working.
- [ ] Negative controls cover cross-role/tenant/object access, malformed inputs, and bypasses.
- [ ] Async DB, queue, cache, file, and vendor side effects verified where applicable.
- [ ] Temporal, replay, revocation, and rollback scenarios tested per risk.
- [ ] DAST/SAST/SCA/cloud/config methods matched to weakness classes.
- [ ] Original reproductions retested under accurate preconditions.
- [ ] Tool/ruleset upgrades and scanner drift tracked without auto-closing vanished IDs.
- [ ] "0 findings" accepted only when tools are healthy and coverage is proven.
- [ ] Re-scan reports record run IDs, actual results, warnings, and evidence refs.
- [ ] Reports/tickets omit raw session tokens, PII, and uncontrolled exports.
- [ ] Unverified legacy, vendor, and regional paths logged as exclusions with owners.
- [ ] `PARTIALLY_FIXED`, `MITIGATED`, and `ACCEPTED` never promoted to `VERIFIED_FIXED`.
- [ ] Appropriately authorized, independent reviewers approve high-risk closures.
- [ ] Exceptions capture scope, residual risk, compensating controls, and expiry.
- [ ] Incident/privacy impacts from live exposures handled in parallel when warranted.
- [ ] Reopen triggers track rollbacks and code/config/role/threat changes.
- [ ] Scan health, source coverage, tool errors, and SLAs monitored continuously.
- [ ] Dashboard metrics disclose time windows, populations, and state definitions.
- [ ] Claim–Argument–Evidence clearly states what is proven vs. unknown.
- [ ] "Closed" status never presented as proof the system has zero vulnerabilities.

## 41. Key takeaways

1. **A dynamic testing finding is an observation requiring verification** against security requirements, context, and evidence—never a final verdict from a scanner.
2. The workflow spans **intake → scan/target validation → technical triage → risk prioritization → ownership → remediation → retest → deployment verification → evidence review → monitoring**.
3. **True Positive, False Positive, Not Applicable, Duplicate, and Insufficient Evidence** are distinct; risk acceptance and mitigation are not technical fixes.
4. **Safe, authorized reproduction** validates real threats without harming live systems, accounts, or customer data.
5. **Authenticated DAST requires proven coverage**: know actors/roles, tenants, routes, scan rules, and tool health; "0 findings" from a broken scan carries zero weight.
6. **Root-cause remediation** must secure trust boundaries and sibling paths, not merely patch status codes or dodge scanner payloads.
7. For BOLA and business logic, **positive/negative tests and DB/queue/storage side-effect checks** matter far more than a single HTTP `403`.
8. **Fix commit → build/artifact digest → live deployed state → targeted retest** forms the evidence chain proving a patch truly operates.
9. **Mitigated or Risk Accepted** lowers exposure without equating to **Verified Fixed**; both require owners, controls, and review cadences.
10. **Scanner failures, missing assets, and incomplete evidence** must surface as Unknown/Unhealthy, never Pass.
11. **Claim–Argument–Evidence** bounds conclusions to tested targets, releases, policies, windows, tests, risks, and unassessed gaps.
12. Post-closure, **continuous assurance** sustains monitoring, regression tests, coverage tracking, deployment reconciliation, SLAs, reassessments, and reopening when assumptions shift.
